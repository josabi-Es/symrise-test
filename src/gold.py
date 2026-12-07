import logging
import re

import polars as pl

from src.utils.config import ROOT, read_config
from src.utils.error_log import track
from src.utils.postgresql import PostgresClient

logger = logging.getLogger(__name__)

UNKNOWN = "UNKNOWN"
QUERIES_SQL = ROOT / "sql" / "queries.sql"
# Title comment, then one query
QUERY_BLOCK = re.compile(
    r"/\*\s*([^*]+?)\s*\*/\s*((?:SELECT|WITH)\b.*?);", re.DOTALL | re.IGNORECASE
)


def read_silver(client: PostgresClient, table: str) -> pl.DataFrame:
    return pl.read_database_uri(
        f"SELECT * FROM silver.{table}", client.uri, engine="adbc"
    )


def add_missing_products(
    products: pl.DataFrame, sales: pl.DataFrame, feedback: pl.DataFrame
) -> pl.DataFrame:
    # Ids used but unknown
    used = pl.concat([sales.select("product_id"), feedback.select("product_id")])
    missing = used.unique().join(products, on="product_id", how="anti")
    if missing.height:
        logger.warning(
            "gold.dim_product: %s unknown products added, examples %s",
            missing.height,
            missing["product_id"].sort().head(10).to_list(),
            extra={"rows": missing.height},
        )
    missing = missing.with_columns(
        pl.lit("UNKNOWN: NOT IN PRODUCTS FILE").alias("product_name")
    )
    return pl.concat([products, missing], how="diagonal")


def add_ingredient_band(df: pl.DataFrame) -> pl.DataFrame:
    n = pl.col("num_ingredients")
    return df.with_columns(
        pl.when(n.is_null() | (n <= 0))
        .then(pl.lit(UNKNOWN))
        .when(n <= 8)
        .then(pl.lit("01 TO 08"))
        .when(n <= 13)
        .then(pl.lit("09 TO 13"))
        .otherwise(pl.lit("14 OR MORE"))
        .alias("ingredient_band")
    )


def build_dim_product(
    products: pl.DataFrame,
    ingredients: pl.DataFrame,
    sales: pl.DataFrame,
    feedback: pl.DataFrame,
) -> pl.DataFrame:
    products = add_missing_products(products, sales, feedback)
    # One cost per name
    ingredients = ingredients.sort("ingredient_id").unique(
        subset="ingredient_name", keep="first", maintain_order=True
    )
    dim = products.join(
        ingredients.select("ingredient_name", "cost_per_kg_usd"),
        left_on="primary_ingredient",
        right_on="ingredient_name",
        how="left",
    )
    dim = add_ingredient_band(dim)
    # No empty text values
    return dim.select(
        "product_id",
        pl.col("product_name").fill_null("UNKNOWN: NO NAME IN SOURCE"),
        pl.col("category").fill_null(UNKNOWN),
        pl.col("subcategory").fill_null(UNKNOWN),
        "num_ingredients",
        "ingredient_band",
        pl.col("region_developed").fill_null(UNKNOWN),
        pl.col("cost_per_kg_usd").alias("primary_ingredient_cost_per_kg_usd"),
    )


def build_fact_sales(sales: pl.DataFrame, dim_product: pl.DataFrame) -> pl.DataFrame:
    date = pl.col("transaction_date")
    return sales.join(
        dim_product.select("product_id", "primary_ingredient_cost_per_kg_usd"),
        on="product_id",
        how="left",
    ).select(
        "transaction_id",
        "product_id",
        date.alias("sale_date"),
        pl.format("{}-Q{}", date.dt.year(), date.dt.quarter())
        .fill_null(UNKNOWN)
        .alias("year_quarter"),
        pl.col("region").fill_null(UNKNOWN),
        "quantity_kg",
        "total_amount_usd",
        (pl.col("quantity_kg") * pl.col("primary_ingredient_cost_per_kg_usd")).alias(
            "estimated_cost_usd"
        ),
    )


def build_fact_feedback(feedback: pl.DataFrame) -> pl.DataFrame:
    return feedback.select("feedback_id", "product_id", "overall_satisfaction")


def parse_queries(text: str) -> dict[str, str]:
    # View name from title
    views = {}
    for title, sql in QUERY_BLOCK.findall(text):
        name = "view_" + re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")
        views[name] = sql.strip()
    return views


def create_views(client: PostgresClient) -> None:
    # Same SQL as queries.sql
    with client.connect() as conn:
        old = conn.execute(
            "SELECT table_name FROM information_schema.views WHERE table_schema = 'gold'"
        ).fetchall()
    for (name,) in old:
        client.execute(f"DROP VIEW IF EXISTS gold.{name}")
    for name, sql in parse_queries(QUERIES_SQL.read_text(encoding="utf-8")).items():
        # One bad query, others continue
        with track("gold", name, keep_going=True):
            client.execute(f"CREATE VIEW gold.{name} AS {sql}")
            logger.info("gold.%s: view created", name)


def save_gold(client: PostgresClient, table: str, df: pl.DataFrame, gold: dict) -> None:
    if gold[table]["load"] != "full":
        raise ValueError(f"gold.{table}: only load 'full' is supported")
    client.save_table(df, "gold", table, gold[table]["primary_key"])
    logger.info("gold.%s: %s rows saved", table, df.height)


def run_gold() -> None:
    client = PostgresClient()
    gold = read_config()["gold"]

    with track("gold", "dim_product") as step:
        # 1. Read silver tables
        products = read_silver(client, "products")
        ingredients = read_silver(client, "ingredient_costs")
        sales = read_silver(client, "sales_transactions")
        feedback = read_silver(client, "customer_feedback")
        # 2. Product dimension first
        dim_product = build_dim_product(products, ingredients, sales, feedback)
        save_gold(client, "dim_product", dim_product, gold)
        step["rows"] = dim_product.height

    # 3. Sales facts
    with track("gold", "fact_sales") as step:
        fact_sales = build_fact_sales(sales, dim_product)
        save_gold(client, "fact_sales", fact_sales, gold)
        step["rows"] = fact_sales.height

    # 4. Feedback facts
    with track("gold", "fact_feedback") as step:
        fact_feedback = build_fact_feedback(feedback)
        save_gold(client, "fact_feedback", fact_feedback, gold)
        step["rows"] = fact_feedback.height

    # 5. Views from queries.sql
    create_views(client)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run_gold()

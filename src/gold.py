import logging
from datetime import UTC, datetime

import polars as pl

from src.utils.config import read_config
from src.utils.error_log import save_error, save_run, save_warning
from src.utils.postgresql import PostgresClient

logger = logging.getLogger(__name__)

UNKNOWN = "UNKNOWN"


def read_silver(client: PostgresClient, table: str) -> pl.DataFrame:
    """Read one silver table."""
    return pl.read_database_uri(
        f"SELECT * FROM silver.{table}", client.uri, engine="adbc"
    )


def add_missing_products(
    products: pl.DataFrame, sales: pl.DataFrame, feedback: pl.DataFrame
) -> pl.DataFrame:
    """Add products that only appear in sales or feedback."""
    used = pl.concat([sales.select("product_id"), feedback.select("product_id")])
    missing = used.unique().join(products, on="product_id", how="anti")
    if missing.height:
        ids = missing["product_id"].sort().head(10).to_list()
        message = f"{missing.height} unknown products added, examples {ids}"
        save_warning("gold", "dim_product", message)
    missing = missing.with_columns(
        pl.lit("UNKNOWN: NOT IN PRODUCTS FILE").alias("product_name")
    )
    return pl.concat([products, missing], how="diagonal")


def add_ingredient_band(df: pl.DataFrame) -> pl.DataFrame:
    """Group products by number of ingredients."""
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
    """Build the product table with its ingredient cost."""
    products = add_missing_products(products, sales, feedback)
    # One cost per name
    ingredients = ingredients.sort("ingredient_id").unique(
        subset="ingredient_name", keep="first", maintain_order=True
    )
    # NEW: joined cost
    dim = products.join(
        ingredients.select("ingredient_name", "cost_per_kg_usd"),
        left_on="primary_ingredient",
        right_on="ingredient_name",
        how="left",
    )
    # NEW: calculation 1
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
    """Add quarter and estimated cost to each sale."""
    date = pl.col("transaction_date")
    return sales.join(
        dim_product.select("product_id", "primary_ingredient_cost_per_kg_usd"),
        on="product_id",
        how="left",
    ).select(
        "transaction_id",
        "product_id",
        date.alias("sale_date"),
        # NEW: calculation 2
        pl.format("{}-Q{}", date.dt.year(), date.dt.quarter())
        .fill_null(UNKNOWN)
        .alias("year_quarter"),
        pl.col("region").fill_null(UNKNOWN),
        "quantity_kg",
        "total_amount_usd",
        # NEW: calculation 3
        (pl.col("quantity_kg") * pl.col("primary_ingredient_cost_per_kg_usd")).alias(
            "estimated_cost_usd"
        ),
    )


def build_fact_feedback(feedback: pl.DataFrame) -> pl.DataFrame:
    """Keep the three feedback columns."""
    return feedback.select("feedback_id", "product_id", "overall_satisfaction")


def save_gold(client: PostgresClient, table: str, df: pl.DataFrame, gold: dict) -> None:
    """Replace one gold table."""
    if gold[table]["load"] != "full":
        raise ValueError(f"gold.{table}: only load 'full' is supported")
    client.save_table(df, "gold", table, gold[table]["primary_key"])
    logger.info("gold.%s: %s rows saved", table, df.height)


def run_gold() -> None:
    """Build dim_product first, then the two fact tables."""
    client = PostgresClient()
    gold = read_config()["gold"]
    started_at = datetime.now(UTC)
    # Table being built
    table = "dim_product"
    try:
        # 1. Read silver tables
        products = read_silver(client, "products")
        ingredients = read_silver(client, "ingredient_costs")
        sales = read_silver(client, "sales_transactions")
        feedback = read_silver(client, "customer_feedback")

        # 2. Product dimension first
        dim_product = build_dim_product(products, ingredients, sales, feedback)
        save_gold(client, table, dim_product, gold)
        save_run("gold", table, "ok", started_at, rows=dim_product.height)

        # 3. Sales facts
        table = "fact_sales"
        fact_sales = build_fact_sales(sales, dim_product)
        save_gold(client, table, fact_sales, gold)
        save_run("gold", table, "ok", started_at, rows=fact_sales.height)

        # 4. Feedback facts
        table = "fact_feedback"
        fact_feedback = build_fact_feedback(feedback)
        save_gold(client, table, fact_feedback, gold)
        save_run("gold", table, "ok", started_at, rows=fact_feedback.height)
    except Exception as error:
        # Gold stops here
        save_error("gold", table, error)
        save_run("gold", table, "failed", started_at, message=str(error))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run_gold()

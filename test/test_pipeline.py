from datetime import date

import polars as pl
import pytest

from src import bronze, gold, silver
from src.utils.config import read_config

# Fake CSV files, known problems
PRODUCTS = """product_id,product_name,category,subcategory,launch_date,status,num_ingredients,primary_ingredient,region_developed
P001, Vanilla ,Flavor,Sweet,2024-01-15,Active,5,Lemon Oil,EMEA
P001, Vanilla ,Flavor,Sweet,2024-01-15,Active,5,Lemon Oil,EMEA
P002,,Fragrance,Floral,2024-02-01,Active,NULL,Rose,APAC
"""

SALES = """transaction_id,product_id,customer_id,transaction_date,quantity_kg,unit_price_usd,total_amount_usd,region,sales_channel
T001,P001,C1,2024-05-10,2,10,20,EMEA,Direct
T002,P002,C2,7/15/2024,1,30,30,APAC,Direct
T003,P999,C3,15-12-2024,1,5,5,LATAM,Direct
"""

FEEDBACK = """feedback_id,product_id,customer_id,feedback_date,quality_rating,performance_rating,value_rating,overall_satisfaction,would_reorder,comments
F001,P001,C1,2024-05-20,5,4,4,4.5,Yes,Good
"""

INGREDIENTS = """ingredient_id,ingredient_name,cost_per_kg_usd,supplier,last_updated,category
I018,Lemon Oil,99,Other,2024-01-01,Oil
I001,Lemon Oil,10,Main,2024-01-01,Oil
I002,Rose,20,Main,2024-01-01,Oil
"""


def to_silver(tmp_path, table: str, text: str) -> pl.DataFrame:
    # Same steps as pipeline
    config = read_config()
    path = tmp_path / f"{table}.csv"
    path.write_text(text, encoding="utf-8")
    raw = bronze.read_csv_as_text(path)
    bronze.check_columns(table, raw, config["bronze"][table]["columns"])
    source = config["silver"][table]
    clean = silver.clean_text(raw)
    typed = silver.cast_types(clean, source["columns"])
    return silver.drop_repeated_keys(table, typed, source["primary_key"])


@pytest.fixture
def run(tmp_path):
    # Fake run, no database
    products = to_silver(tmp_path, "products", PRODUCTS)
    sales = to_silver(tmp_path, "sales_transactions", SALES)
    feedback = to_silver(tmp_path, "customer_feedback", FEEDBACK)
    ingredients = to_silver(tmp_path, "ingredient_costs", INGREDIENTS)
    dim = gold.build_dim_product(products, ingredients, sales, feedback)
    return {
        "products": products,
        "dim": dim,
        "sales": gold.build_fact_sales(sales, dim),
        "feedback": gold.build_fact_feedback(feedback),
    }


def by_key(df: pl.DataFrame, key: str) -> dict:
    return {row[key]: row for row in df.iter_rows(named=True)}


def test_silver_cleans_products(run):
    products = by_key(run["products"], "product_id")
    assert len(products) == 2
    assert products["P001"]["product_name"] == "VANILLA"
    assert products["P002"]["product_name"] is None
    assert products["P002"]["num_ingredients"] is None


def test_gold_dimension_has_no_empty_text(run):
    dim = by_key(run["dim"], "product_id")
    assert set(dim) == {"P001", "P002", "P999"}
    assert dim["P002"]["product_name"] == "UNKNOWN: NO NAME IN SOURCE"
    assert dim["P002"]["ingredient_band"] == "UNKNOWN"
    assert dim["P999"]["category"] == "UNKNOWN"
    text_columns = ["product_name", "category", "subcategory", "region_developed"]
    assert run["dim"].select(text_columns).null_count().sum_horizontal().item() == 0


def test_gold_cost_uses_lowest_ingredient_id(run):
    dim = by_key(run["dim"], "product_id")
    assert dim["P001"]["primary_ingredient_cost_per_kg_usd"] == 10


def test_gold_sales(run):
    sales = by_key(run["sales"], "transaction_id")
    assert sales["T001"]["year_quarter"] == "2024-Q2"
    assert sales["T001"]["estimated_cost_usd"] == 20
    assert sales["T002"]["sale_date"] == date(2024, 7, 15)
    assert sales["T003"]["sale_date"] is None
    assert sales["T003"]["year_quarter"] == "UNKNOWN"


# Broken files must fail
@pytest.mark.parametrize(
    ("content", "error"),
    [
        (b"", "empty"),
        (b"id;name\n1;a\n", "Invalid column names"),
        (b"id,name\n1,\xff\n", "invalid utf-8"),
        (b"id,name\n1,a,extra\n", "more fields"),
    ],
)
def test_broken_csv_fails(tmp_path, content, error):
    path = tmp_path / "t.csv"
    path.write_bytes(content)
    with pytest.raises(Exception, match=error):
        raw = bronze.read_csv_as_text(path)
        bronze.check_columns("t", raw, ["id", "name"])


# Odd files must load
@pytest.mark.parametrize(
    "content",
    [
        b'id,name\n1,"a, b"\n',
        b"\xef\xbb\xbfid,name\n1,a\n",
        b"id,name\r\n1,a\r\n",
    ],
)
def test_odd_csv_loads(tmp_path, content):
    path = tmp_path / "t.csv"
    path.write_bytes(content)
    raw = bronze.read_csv_as_text(path)
    bronze.check_columns("t", raw, ["id", "name"])
    assert raw.columns == ["id", "name"]

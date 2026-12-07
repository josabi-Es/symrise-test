from datetime import date

import polars as pl

from src import gold


def test_unknown_product_is_added():
    products = pl.DataFrame({"product_id": ["P1"]})
    sales = pl.DataFrame({"product_id": ["P1", "P999"]})
    feedback = pl.DataFrame({"product_id": ["P1"]})
    out = gold.add_missing_products(products, sales, feedback)
    assert out["product_id"].to_list() == ["P1", "P999"]


def test_ingredient_band():
    df = pl.DataFrame({"num_ingredients": [None, -5, 8, 13, 14]})
    assert gold.add_ingredient_band(df)["ingredient_band"].to_list() == [
        "UNKNOWN",
        "UNKNOWN",
        "01 TO 08",
        "09 TO 13",
        "14 OR MORE",
    ]


def test_fact_sales():
    sales = pl.DataFrame(
        {
            "transaction_id": ["T1", "T2"],
            "product_id": ["P1", "P1"],
            "transaction_date": [date(2024, 5, 10), None],
            "region": ["EMEA", None],
            "quantity_kg": [2.0, 1.0],
            "total_amount_usd": [100.0, 50.0],
        }
    )
    dim = pl.DataFrame(
        {"product_id": ["P1"], "primary_ingredient_cost_per_kg_usd": [10.0]}
    )
    out = gold.build_fact_sales(sales, dim)
    assert out["year_quarter"].to_list() == ["2024-Q2", "UNKNOWN"]
    assert out["region"].to_list() == ["EMEA", "UNKNOWN"]
    # 2 kg x 10 USD
    assert out["estimated_cost_usd"].to_list() == [20.0, 10.0]


def test_view_name_comes_from_title():
    text = "/* Q1. Revenue by category */\nSELECT 1;\n"
    assert gold.parse_queries(text) == {"view_q1_revenue_by_category": "SELECT 1"}

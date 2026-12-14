# Medallion decisions

## Load type per layer

| Layer | Load | What it means | Why |
|---|---|---|---|
| `bronze` | **Append** | A new or changed file is added complete, all its rows. Old loads stay. The same file is skipped (hash) | Keep history |
| `silver` | **Full refresh** | The table is replaced with the last bronze load | Small files, simple |
| `gold` | **Full refresh** | The tables are built again from silver | Small and always consistent |

No layer uses incremental or upsert. Each CSV is a full file, not only new rows.

## What each layer does

| | bronze | silver | gold |
|---|---|---|---|
| Tables | 4, copy of the source | The same 4, clean | 3, star schema |
| Columns | All, as text, plus `extracted_at` | The ones in the YAML, with types | Only the useful ones, plus calculations |
| Changes | None | Uppercase, no accents, real nulls, one row per key, warnings for odd values | Join, calculations, unknown values |

## From silver to gold

| Gold table | Columns added | Columns not used | Questions |
|---|---|---|---|
| `dim_product` | `ingredient_band` (calculated), `primary_ingredient_cost_per_kg_usd` (joined) | `launch_date`, `status`, `primary_ingredient` | All |
| `fact_sales` | `year_quarter` (calculated), `estimated_cost_usd` (calculated) | `customer_id`, `unit_price_usd`, `sales_channel` | 1, 4, 5 |
| `fact_feedback` | None | `customer_id`, `feedback_date`, the other ratings, `would_reorder`, `comments` | 2, 3 |

## The 3 calculations

| # | Column | How | Question |
|---|---|---|---|
| 1 | `ingredient_band` | Groups `num_ingredients`: 1 to 8, 9 to 13, 14 or more. Empty or negative is `UNKNOWN` | 3 |
| 2 | `year_quarter` | Year and quarter of the sale date, for example `2024-Q1` | 4 |
| 3 | `estimated_cost_usd` | `quantity_kg` x cost per kg of the primary ingredient | 5 |

All 3 are made with Polars in [`src/gold.py`](../src/gold.py).

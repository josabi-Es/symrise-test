# Symrise Data Engineering Challenge

## Overview

A Python pipeline that loads 4 CSV files into PostgreSQL, cleans them and builds a star schema to answer 5 business questions.

| Layer | What it does |
|---|---|
| `bronze` | Copy of each CSV, all columns as text |
| `silver` | Clean data: real types, real nulls, one row per key |
| `gold` | Star schema for the business questions |

For more details, read the files in [`output/`](output/):

- [`medallion.md`](output/medallion.md): decisions and columns per layer
- [`business_answers.md`](output/business_answers.md): answers to the 5 questions
- [`data_quality_report.md`](output/data_quality_report.md): data issues and questions for the client
- [`selected_tools.md`](output/selected_tools.md): tools used

## Prerequisites

| Technology | Version | Used for | Install |
|---|---|---|---|
| Python | 3.12 | The pipeline | [python.org](https://www.python.org/), or uv installs it |
| uv | latest | Virtual environment and packages | [docs.astral.sh/uv](https://docs.astral.sh/uv/) |
| Docker Desktop | latest | Runs the database | [docker.com](https://www.docker.com/products/docker-desktop/) |
| PostgreSQL | 18 | Database | Nothing to install, it runs in Docker |
| pgAdmin | latest | See the tables | Nothing to install, it runs in Docker |
| Git | any | Get the code | [git-scm.com](https://git-scm.com/) |

## Setup

**1. Get the code**

```bash
git clone https://github.com/josabi-Es/symrise-test.git
cd symrise-test
```

**2. Create the `.env` file**

```bash
cp .env.template .env
```

Open `.env` and fill in the empty values. Example:

```
POSTGRES_USER=symrise
POSTGRES_PASSWORD=change_me
POSTGRES_DB=symrise
POSTGRES_PORT=5432
POSTGRES_DATA_DIR=./postgres_data

PGADMIN_EMAIL=admin@example.com
PGADMIN_PASSWORD=change_me
PGADMIN_PORT=5051
```

`.env` is in [`.gitignore`](.gitignore), so your passwords stay on your computer.

**3. Start the database**

Open Docker Desktop first. Then:

```bash
docker compose up -d
docker compose ps
```

Both containers, `symrise_postgres` and `symrise_pgadmin`, must show `running`.

**4. Create the virtual environment**

```bash
uv venv
```

This creates the `.venv` folder with Python 3.12.

**5. Activate the environment**

```bash
# Windows, Git Bash
source .venv/Scripts/activate

# Windows, PowerShell
.venv\Scripts\activate

# Linux or macOS
source .venv/bin/activate
```

**6. Install the dependencies**

```bash
uv sync
```

This installs the exact versions from [`uv.lock`](uv.lock).

**7. Run the pipeline**

```bash
uv run python -m src.main
```

You see this in the terminal on the first run:

```text
(.venv) PS C:\projects\symrise-test> uv run python -m src.main
warning: `VIRTUAL_ENV=C:\projects\.venv` does not match the project environment path `.venv` and will be ignored; use `--active` to target the active environment instead
INFO bronze.products: 41 rows loaded
INFO bronze.sales_transactions: 90 rows loaded
INFO bronze.customer_feedback: 55 rows loaded
INFO bronze.ingredient_costs: 42 rows loaded
WARNING silver.products: status: spellings merged ['Active', 'active']
WARNING silver.products: 1 rows dropped, repeated ['product_id']: [('P002',)]
WARNING silver.products: num_ingredients: values outside 1 to 100, check [('P033', -5)]
INFO silver.products: 40 rows saved
WARNING silver.sales_transactions: 1 rows dropped, repeated ['transaction_id']: [('T011',)]
INFO silver.sales_transactions: 89 rows saved
WARNING silver.customer_feedback: would_reorder: spellings merged ['YES', 'Yes', 'yes']
WARNING silver.customer_feedback: quality_rating: values outside 1 to 5, check [('F052', 6.0)]
WARNING silver.customer_feedback: overall_satisfaction: values outside 1 to 5, check [('F052', 5.2)]
INFO silver.customer_feedback: 55 rows saved
INFO silver.ingredient_costs: 42 rows saved
WARNING gold.dim_product: 1 unknown products added, examples ['P999']
INFO gold.dim_product: 41 rows saved
INFO gold.fact_sales: 89 rows saved
INFO gold.fact_feedback: 55 rows saved
```

- `WARNING` lines show data issues. They do not stop the run.
- The first `warning:` line comes from uv. It appears only when another environment is active in your terminal. You can ignore it.

## What the first run records

Besides the terminal, everything is saved in the `infra` schema. This is a real first run on an empty database.

**1. `infra.ingestion_log`: which files were loaded (bronze only)**

| table_name | source_file | file_hash (start) | rows_loaded |
|---|---|---|---|
| `products` | [`products.csv`](data/products.csv) | `2851f5e168` | 41 |
| `sales_transactions` | [`sales_transactions.csv`](data/sales_transactions.csv) | `603e7a0b58` | 90 |
| `customer_feedback` | [`customer_feedback.csv`](data/customer_feedback.csv) | `48c6315506` | 55 |
| `ingredient_costs` | [`ingredient_costs.csv`](data/ingredient_costs.csv) | `ca880008a6` | 42 |

One row per file, because only bronze reads files. The next run uses the hash to skip a file that did not change.

**2. `infra.run_log`: what ran**

![run_log](output/images/run_log.png)

12 steps, all `ok`: 4 in bronze, 4 in silver, 3 in gold and 1 for the whole pipeline. You can follow the rows: sales go from 90 in bronze to 89 in silver.

**3. `infra.error_log`: what was found**

![error_log](output/images/error_log.png)

8 warnings and 0 errors:

| Layer | Warnings | What they say |
|---|---|---|
| bronze | 0 | It copies the files as they are. All expected columns are there |
| silver | 7 | 2 repeated keys, 3 values out of range, 2 spellings merged |
| gold | 1 | Product `P999` is used but it is not in the products file |

**Conclusion:** the pipeline runs end to end, and the data has issues that the client should review. Empty values, like the total of sale `T024`, are not logged. They are in the [data quality report](output/data_quality_report.md).

If one table fails in bronze or silver, the other tables still load, and the error is saved in `error_log`.

## How to use it

| Task | Command |
|---|---|
| Rebuild silver and gold when no CSV is new | `uv run python -m src.main --force` |
| Run one layer only | `uv run python -m src.bronze` (or `src.silver`, `src.gold`) |
| Check the database connection | `uv run pytest` |
| Check the code style | `uv run ruff check .` |
| Check the style before each commit | `uv run pre-commit install` |
| Stop the database | `docker compose down` |

**Notebooks**

The notebooks are for analysis, like an EDA (exploratory data analysis). Use them to look at the data and see the results. You can run them again at any time: they only read the database. Open them in VS Code, choose the `.venv` kernel and click `Run All`.

| Notebook | What it shows |
|---|---|
| [`notebook/bronze.ipynb`](notebook/bronze.ipynb) | Rows, nulls, repeated keys and odd values in the source |
| [`notebook/silver.ipynb`](notebook/silver.ipynb) | The same checks after cleaning |
| [`notebook/gold.ipynb`](notebook/gold.ipynb) | The same checks on the star schema |
| [`notebook/kpis.ipynb`](notebook/kpis.ipynb) | One chart per business question |

**pgAdmin:**

1. Open `http://localhost:5051` and log in with `PGADMIN_EMAIL` and `PGADMIN_PASSWORD`.
2. Add a server: host `postgres`, port `5432`, user and password from `.env`.
3. The tables are in the schemas `bronze`, `silver`, `gold` and `infra`.
4. The business queries are in [`sql/queries.sql`](sql/queries.sql).

## Database schema

Gold layer, star schema:

```mermaid
erDiagram
    dim_product ||..o{ fact_sales : "product_id"
    dim_product ||..o{ fact_feedback : "product_id"

    dim_product {
        text product_id PK
        text product_name
        text category
        text subcategory
        bigint num_ingredients
        text ingredient_band "CALCULATION 1"
        text region_developed
        float primary_ingredient_cost_per_kg_usd "JOIN ingredient_costs"
    }
    fact_sales {
        text transaction_id PK
        text product_id FK
        date sale_date
        text year_quarter "CALCULATION 2"
        text region
        float quantity_kg
        float total_amount_usd
        float estimated_cost_usd "CALCULATION 3"
    }
    fact_feedback {
        text feedback_id PK
        text product_id FK
        float overall_satisfaction
    }
```

**3 columns are calculated.** They are not in the CSV files:

| # | Column | How it is calculated | Question |
|---|---|---|---|
| 1 | **`ingredient_band`** | Groups `num_ingredients`: 1 to 8, 9 to 13, 14 or more, or `UNKNOWN` | 3 |
| 2 | **`year_quarter`** | Year and quarter of `sale_date`, for example `2024-Q1` | 4 |
| 3 | **`estimated_cost_usd`** | `quantity_kg` x `primary_ingredient_cost_per_kg_usd` | 5 |

The code is in [`src/gold.py`](src/gold.py), with Polars. The cost per kg is not calculated: it is joined from [`ingredient_costs.csv`](data/ingredient_costs.csv) by ingredient name.

Rows in bronze and silver:

| Source | bronze | silver |
|---|---|---|
| `products` | 41 | 40 |
| `sales_transactions` | 90 | 89 |
| `customer_feedback` | 55 | 55 |
| `ingredient_costs` | 42 | 42 |

Rows in gold:

| Gold table | Rows | Built from |
|---|---|---|
| `dim_product` | 41 | `products`, `ingredient_costs`. 40 products plus `P999`, which is only in sales and feedback |
| `fact_sales` | 89 | `sales_transactions` |
| `fact_feedback` | 55 | `customer_feedback` |

## Business answers

| # | Question | Answer |
|---|---|---|
| 1 | Top 5 categories by revenue | Only 2 categories exist. FLAVOR sells the most: 282,990 USD |
| 2 | Region with highest satisfaction | North America: 4.65 of 5 |
| 3 | Ingredients and satisfaction | More ingredients, a little lower satisfaction (weak link, -0.29) |
| 4 | Products with falling sales | No clear fall. Sales data ends on 20 August, so Q3 is not complete |
| 5 | Margin by category | FLAVOR 67.3 %, FRAGRANCE 49.8 % |

**Q1. Revenue by category**

![Question 1](output/images/q1_revenue_by_category.png)

**Q2. Satisfaction by region**

![Question 2](output/images/q2_satisfaction_by_region.png)

The other charts and the full answers are in [`output/business_answers.md`](output/business_answers.md).

## When the data changes

| Change | What happens |
|---|---|
| Same file again | Skipped (same hash) |
| New or changed rows | New load. Silver and gold use the last one |
| New column | Loaded in bronze, ignored until added to the YAML (warning) |
| Missing or renamed column, bad encoding, empty file | That table fails, the others still load (error) |
| Bad number or date | Becomes null in silver (warning) |
| Repeated key or unknown product | First row kept, or product as `UNKNOWN` (warning) |
| Row with too few fields | Loads with nulls, no warning (known gap) |
| Value out of range (YAML `ranges`) | Kept, with a warning |
| Unknown type in the YAML | That table fails (error) |
| Only the YAML changes | Run with `--force` |

## Assumptions

- Each CSV is a full file, with old and new rows. A file with only new rows would remove the old rows from silver and gold.
- The cost of a product is the cost of its primary ingredient. We only have that one, but a product can have more ingredients.
- Dates are `YYYY-MM-DD` or `M/D/YYYY`. `DD-MM-YYYY` and `MM-DD-YYYY` are read only when one of them is possible.
- When a key repeats, the first row is kept.

## Questions for the client

1. Is each CSV a full file, or only new rows? The pipeline expects a full file.
2. Which date format do you use? The data mixes 4 formats. A date like `05-06-2024` can be two days.
3. Will a complete Q3 come? Sales data ends on 20 August 2024.
4. Can you share the full recipe of each product? We need it for the real margin.

Questions about single rows (`P999`, `T024`, `T011`...) are in [`output/data_quality_report.md`](output/data_quality_report.md).

## Known limitations

- The margin is an estimate: only the primary ingredient cost is known.
- Sale `T024` has a cost but no total amount, so the FLAVOR margin is 67.3 % (68.1 % without it).
- Only full refresh in silver and gold. Delta files would need an incremental load.
- Values out of range (YAML `ranges`) only create a warning. They are not changed.
- Sales data ends on 20 August 2024, so Q3 is not complete.

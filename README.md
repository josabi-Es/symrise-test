# Symrise Data Engineering Challenge

## Overview

A Python pipeline that loads 4 CSV files into PostgreSQL, cleans them and builds a star schema to answer 5 business questions.

| Layer | What it does |
|---|---|
| `bronze` | Copy of each CSV, all columns as text |
| `silver` | Clean data: real types, real nulls, one row per key |
| `gold` | Star schema for the business questions |

For more details, read the files in `output/`:

- [`business_answers.md`](output/business_answers.md): answers to the 5 questions
- [`data_quality_report.md`](output/data_quality_report.md): data issues and questions for the client
- [`selected_tools.md`](output/selected_tools.md): why each tool

## Prerequisites

- Python 3.12
- [uv](https://docs.astral.sh/uv/) to manage Python and the dependencies
- Docker Desktop, for PostgreSQL 18 and pgAdmin
- Git

## Setup

**1. Get the code**

```bash
git clone https://github.com/josabi-Es/symrise-test.git
cd symrise-test
```

**2. Create the `.env` file**

Copy `.env.template` to `.env` and fill in the values. Example:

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

`.env` is in `.gitignore`, so your passwords stay on your computer.

**3. Start the database**

Open Docker Desktop first. Then:

```bash
docker compose up -d
docker compose ps
```

Both containers, `symrise_postgres` and `symrise_pgadmin`, must show `running`.

How Docker is used here:

- `docker-compose.yml` starts 2 containers: PostgreSQL 18 (the database) and pgAdmin (a web tool to see the tables).
- Both read their users, passwords and ports from `.env`.
- The database files are saved in `POSTGRES_DATA_DIR` on your computer, so the data stays after `docker compose down`.
- The pipeline runs on your computer, not in Docker. It connects to PostgreSQL at `localhost:POSTGRES_PORT`.

**4. Create the virtual environment**

```bash
uv venv
```

This creates the `.venv` folder with Python 3.12.

**5. Activate the environment**

```bash
# Windows
source .venv/Scripts/activate

# Linux or macOS
source .venv/bin/activate
```

**6. Install the dependencies**

```bash
uv sync
```

This installs the exact versions from `uv.lock`, including the dev tools (pytest, ruff).

## How to run

**Run the full pipeline** (bronze, silver and gold):

```bash
uv run python -m src.main
```

You see one line per table, for example `INFO silver.products: 40 rows saved`. Warnings show data issues, but they do not stop the run.

**Other commands:**

| Task | Command |
|---|---|
| Rebuild silver and gold when no CSV is new | `uv run python -m src.main --force` |
| Run one layer only | `uv run python -m src.bronze` (or `src.silver`, `src.gold`) |
| Run the tests (no database needed) | `uv run pytest` |
| Check the code style | `uv run ruff check .` |
| Stop the database | `docker compose down` |

**See the data in pgAdmin:**

1. Open `http://localhost:5051` and log in with `PGADMIN_EMAIL` and `PGADMIN_PASSWORD`.
2. Add a server: host `postgres`, port `5432`, user and password from `.env`.
3. The tables are in the database from `POSTGRES_DB`, in the schemas `bronze`, `silver` and `gold`.
4. The business queries are in `sql/queries.sql`. Each one is also a view in `gold`, for example `gold.view_q1_revenue_by_category`.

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
        text ingredient_band
        text region_developed
        float primary_ingredient_cost_per_kg_usd
    }
    fact_sales {
        text transaction_id PK
        text product_id FK
        date sale_date
        text year_quarter
        text region
        float quantity_kg
        float total_amount_usd
        float estimated_cost_usd
    }
    fact_feedback {
        text feedback_id PK
        text product_id FK
        float overall_satisfaction
    }
```

All schemas in pgAdmin, with rows per table:

![Layers in pgAdmin](output/images/db_layers.png)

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

## Errors and logs

Every run is saved in the `infra` schema:

- `infra.run_log`: one row per table and run, with status, rows and time.
- `infra.error_log`: every error and warning, with layer, table, file and line.
- If the database is down, the log goes to a `.jsonl` file in `logs/`.

If one table fails in bronze or silver, the other tables still load. The run ends with an error code, so a scheduler can see it.

```sql
SELECT * FROM infra.view_last_run;
```

![Last run in pgAdmin](output/images/db_last_run.png)

## When the data changes

| Change | What happens | Tested |
|---|---|---|
| Same file again | Skipped (same hash) | Yes |
| New or changed rows | New load. Silver and gold use the last one | Yes |
| New column | Loaded in bronze, ignored until added to the YAML (warning) | Yes |
| Missing or renamed column, bad encoding, empty file | That table fails, the others still load (error) | Yes |
| Bad number or date | Becomes null in silver (warning) | Yes |
| Repeated key or unknown product | First row kept, or product as `UNKNOWN` (warning) | Yes |
| Row with too few fields | Loads with nulls, no warning (known gap) | No |

## Tests

- `uv run pytest`: 29 tests, no database needed. They check each layer, a small run from CSV to gold, and broken CSV files (bad encoding, missing column, empty file).
- Forced failures with copies of the CSV files: each error was saved in `infra.error_log` and the other tables still loaded.
- Scale test: sales multiplied up to 900,000 rows.

| Sales rows | Full pipeline |
|---|---|
| 90 | about 4 s |
| 90,000 | 8.5 s |
| 900,000 | 76 s |
| 900,000, same files again | under 1 s (nothing new, so it skips) |

## Design decisions

- PostgreSQL in Docker: one command to start.
- Polars: fast and simple DataFrames.
- YAML config: tables, columns and types live in `config/pipeline_config.yaml`, not in the code.
- Bronze keeps every load. A file with the same hash is not loaded again.
- Silver and gold are rebuilt on each run (full refresh).
- Star schema with one dimension: each question needs only one join.

## Assumptions

- Each CSV is a full file, not only new rows.
- The cost of a product is the cost of its primary ingredient.
- Dates are `YYYY-MM-DD` or `M/D/YYYY`. Other formats become null.
- When a key repeats, the first row is kept.

## Questions for the client

1. Is each CSV a full file, or only new rows? The pipeline expects a full file.
2. Which date format do you use? The data mixes `YYYY-MM-DD`, `M/D/YYYY` and `DD-MM-YYYY`.
3. Will a complete Q3 come? Sales data ends on 20 August 2024.

Questions about single rows (`P999`, `T024`, `T011`...) are in [`output/data_quality_report.md`](output/data_quality_report.md).

## Known limitations

- The real margin is lower, because only the primary ingredient cost is known.
- Only full refresh. Delta files would need an incremental load.
- No value rules yet (for example, ratings from 1 to 5).
- Sales data ends on 20 August 2024, so Q3 is not complete.

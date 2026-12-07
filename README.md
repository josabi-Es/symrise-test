# Symrise Data Engineering Challenge

## Overview

A Python ETL pipeline that loads 4 CSV files into PostgreSQL, cleans them, and builds a small star schema to answer 5 business questions.

The pipeline uses a medallion design with 3 layers:

| Layer | What it does |
|---|---|
| `bronze` | Exact copy of each CSV. Every column is text. New files are added, old ones are kept |
| `silver` | Clean data: text in uppercase without accents or odd characters, real nulls, real types, one row per primary key |
| `gold` | Star schema for the business questions: `dim_product`, `fact_sales`, `fact_feedback` |

A fourth schema, `infra`, stores the pipeline log: loaded files, errors and warnings.

> [!IMPORTANT]
> **Short on time? Read the `output/` folder first.** This README explains how to run the project. The results are there:
>
> | File | What you find |
> |---|---|
> | [`output/business_answers.md`](output/business_answers.md) | The answers to the 5 business questions, with tables |
> | [`output/data_quality_report.md`](output/data_quality_report.md) | Every data issue, with file and line, and the questions for the client |
> | [`output/selected_tools.md`](output/selected_tools.md) | Why each tool, why a star schema, and measured speed |

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Segoe UI, Helvetica, Arial, sans-serif", "fontSize": "14px", "lineColor": "#8a94a6", "clusterBkg": "#fafbfc", "clusterBorder": "#d0d7de"}}}%%
flowchart LR
    csv[("data/*.csv<br/>4 source files")]

    subgraph pg ["PostgreSQL"]
        direction LR
        bronze["<b>bronze</b><br/>raw text<br/>append, hash check"]
        silver["<b>silver</b><br/>clean, typed<br/>one row per key"]
        gold["<b>gold</b><br/>star schema<br/>dim + facts"]
        infra[("<b>infra</b><br/>ingestion_log<br/>error_log")]
    end

    subgraph see ["Where to see the answers"]
        direction TB
        views["<b>gold views</b><br/>one per question"]
        nb["<b>notebook</b><br/>kpis.ipynb"]
        pbi["<b>Power BI</b><br/>one page per question"]
        md["<b>output/</b><br/>written answers"]
    end

    csv ==> bronze ==> silver ==> gold ==> see
    bronze -.->|loads, errors| infra
    silver -.->|warnings, errors| infra
    gold -.->|warnings, errors| infra

    classDef source fill:#ffffff,stroke:#57606a,color:#24292f
    classDef bronzeLayer fill:#f3e2d0,stroke:#a86b32,color:#4a2c0f
    classDef silverLayer fill:#eef1f4,stroke:#7d8794,color:#24292f
    classDef goldLayer fill:#fbf0c4,stroke:#c49a12,color:#4a3a05
    classDef infraLayer fill:#e6eefc,stroke:#3b6cb7,color:#16325c
    classDef output fill:#e9f6ec,stroke:#3c8d50,color:#173d22
    class csv source
    class bronze bronzeLayer
    class silver silverLayer
    class gold goldLayer
    class infra infraLayer
    class views,nb,pbi,md output
```

## Prerequisites

- Python 3.12
- [uv](https://docs.astral.sh/uv/) to install dependencies
- Docker Desktop, for PostgreSQL 18 and pgAdmin

## Step by step

Run all commands in the project folder.

**1. Get the code**
```
git clone <repository url>
cd data-engineering-challenge
```

**2. Create the `.env` file**

Copy `.env.template` to `.env`. Fill in `POSTGRES_USER`, `POSTGRES_PASSWORD`, `PGADMIN_EMAIL` and `PGADMIN_PASSWORD`. The email must be valid, for example `admin@example.com`.

**3. Start the database**
```
docker compose up -d
```
This starts PostgreSQL on port `5432` and pgAdmin on port `5051`. Docker Desktop must be running.

**4. Create the environment and install the dependencies**
```
uv venv
uv sync
```
uv installs Python 3.12 and all libraries in `.venv`.

**5. Run the pipeline**
```
uv run python -m src.main
```
`uv run` uses `.venv` for you. Or activate it first, and then use `python`:
```
source .venv/bin/activate      # Linux or macOS
.venv\Scripts\activate         # Windows
python -m src.main
```
You see one line per table, for example `INFO silver.products: 40 rows saved`. Warnings show data issues. They do not stop the run.

**6. Check the result**

Open `http://localhost:5051` and log in with `PGADMIN_EMAIL` and `PGADMIN_PASSWORD`. Register a server: host `postgres`, port `5432`, user and password from `.env`. The tables are in database `symrise`, schemas `bronze`, `silver`, `gold` and `infra`.

**7. See the answers**
- Open the views in pgAdmin: `gold` > `Views`, for example `SELECT * FROM gold.view_q1_revenue_by_category`, or
- Run the queries in `sql/queries.sql` with the pgAdmin Query Tool, or
- Open `notebook/kpis.ipynb` and run all cells.

Each query in `sql/queries.sql` becomes a view in `gold` on every gold run. The view name comes from the comment above the query: `/* Q1. Revenue by category */` gives `gold.view_q1_revenue_by_category`. So the views and the queries are always the same.

> [!TIP]
> The written answers, with the reasons behind each number, are in [`output/business_answers.md`](output/business_answers.md).

**8. Run the tests**
```
uv run pytest
```
No database is needed for the tests.

## Other commands

| Task | Command |
|---|---|
| One layer only | `uv run python -m src.bronze` (or `src.silver`, `src.gold`) |
| Lint | `uv run ruff check .` |
| Start again from zero | Run `sql/reset.sql` in pgAdmin, then run the pipeline |
| Rebuild silver and gold with no new file | `uv run python -m src.main --force` |

The pipeline skips a CSV file that is already loaded. If no file is new, silver and gold are skipped too. Use `--force` after a change in the code, in the YAML or in `sql/queries.sql`. `sql/reset.sql` clears the layers, so the next run loads all files again.

## Project structure

```
data-engineering-challenge/
├── config/
│   └── pipeline_config.yaml      Tables, columns, types, keys and load mode per layer
├── data/                         The 4 original CSV files (read only)
├── src/
│   ├── main.py                   Runs bronze, silver and gold in order
│   ├── bronze.py                 Loads CSV files as text
│   ├── silver.py                 Cleans, casts types, removes repeated keys
│   ├── gold.py                   Builds the star schema
│   └── utils/
│       ├── config.py             Paths and YAML reader
│       ├── postgresql.py         PostgreSQL client
│       └── error_log.py          Saves errors and warnings in infra
├── sql/
│   ├── infra.sql                 Creates the schemas and the infra tables
│   ├── queries.sql               One query per business question, also a view in gold
│   ├── view_gold.sql             Quick SELECT of each gold view, for pgAdmin
│   └── reset.sql                 Clears the layers, keeps infra.error_log
├── notebook/
│   ├── bronze.ipynb              Rows, nulls and repeated keys per layer
│   ├── silver.ipynb
│   ├── gold.ipynb
│   └── kpis.ipynb                KPI queries for the 5 questions
├── test/                         Unit tests and a small fake end to end run
├── output/
│   ├── data_quality_report.md    Every data issue, with file and line
│   ├── business_answers.md       Answers to the 5 questions
│   └── selected_tools.md         Why each tool, and why a star schema
├── docker-compose.yml            PostgreSQL 18 and pgAdmin
├── pyproject.toml                Dependencies, Ruff and pytest config
└── .env.template                 Variables to copy into .env
```

## Database schema

The 4 schemas in pgAdmin, with every table and view and its number of rows:

![Layers in pgAdmin](output/images/db_layers.png)

### Gold: star schema

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Segoe UI, Helvetica, Arial, sans-serif", "fontSize": "14px", "primaryColor": "#fbf0c4", "primaryBorderColor": "#c49a12", "primaryTextColor": "#24292f", "lineColor": "#8a94a6", "attributeBackgroundColorOdd": "#ffffff", "attributeBackgroundColorEven": "#fdf8e6"}}}%%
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

- `dim_product`: one row per product, with category, region, number of ingredients and the cost of the primary ingredient.
- `fact_sales`: one row per sale, with quarter, revenue and estimated cost.
- `fact_feedback`: one row per feedback, with overall satisfaction.

### Infra: pipeline log

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Segoe UI, Helvetica, Arial, sans-serif", "fontSize": "14px", "primaryColor": "#e6eefc", "primaryBorderColor": "#3b6cb7", "primaryTextColor": "#24292f", "attributeBackgroundColorOdd": "#ffffff", "attributeBackgroundColorEven": "#f2f6fd"}}}%%
erDiagram
    ingestion_log {
        text table_name
        text source_file
        text file_hash "SHA-256 of the file"
        integer rows_loaded
        timestamptz extracted_at
    }
    error_log {
        bigserial error_id PK
        text run_id "one id per run"
        timestamptz failed_at
        text level "error or warning"
        text layer
        text table_name
        text source_file
        text script
        text function
        integer line
        text error_type
        text message
        integer rows_affected
        text traceback
        text launched_by "user and machine"
    }
    run_log {
        text run_id "same id as error_log"
        text layer "bronze, silver, gold or pipeline"
        text table_name
        text source_file
        text status "ok, skipped or failed"
        integer row_count
        text message
        timestamptz started_at
        timestamptz finished_at
        text launched_by
    }
    run_log ||..o{ error_log : "run_id"
```

- `ingestion_log`: one row per CSV file loaded into bronze. The hash stops the same file from loading twice.
- `run_log`: one row per table per run, **also when it works**, with status, rows and time. One more row per run, with layer `pipeline`, says if the whole run was `ok` or `failed`.
- `error_log`: one row per error or warning, with where, when and why.
- `infra.view_last_run`: every step of the last run, with the number of warnings of each step.

`run_log` and `error_log` are never cleared, not even by `sql/reset.sql`.

### How to check a run

```sql
/* Did the last run work? One row per step */
SELECT * FROM infra.view_last_run;

/* History: one row per run */
SELECT run_id, status, message, started_at, launched_by
FROM infra.run_log WHERE layer = 'pipeline' ORDER BY started_at DESC;

/* Why did it fail? Errors and warnings of the last run */
SELECT level, layer, table_name, source_file, script, function, line, message, rows_affected
FROM infra.error_log
WHERE run_id = (SELECT run_id FROM infra.run_log ORDER BY started_at DESC LIMIT 1)
ORDER BY failed_at;
```

`infra.view_last_run` after a run with no new file and `--force`. Bronze skips the files that are already loaded, and silver and gold are rebuilt:

![Last run in pgAdmin](output/images/db_last_run.png)

Every table in `silver` and `gold` has a real primary key in PostgreSQL. If a key repeats, the load fails at once.

## Key design decisions

> [!NOTE]
> The full reasons, with measured times, the tools not used and why the gold layer is a star schema, are in [`output/selected_tools.md`](output/selected_tools.md).

- **PostgreSQL in Docker**: a real database that anyone can start with one command.
- **Polars**: fast DataFrames. It writes to PostgreSQL with ADBC, without pandas.
- **YAML config**: add a table or a column in `config/pipeline_config.yaml`, not in the code. Each layer has its own block and load mode.
- **Bronze keeps everything**: data is never lost. A file is skipped if its hash is already loaded.
- **Full refresh in silver and gold**: they are rebuilt from the layer below on each run. Simple and always consistent.
- **Star schema with one dimension**: each business question needs only one join.
- **Errors do not stop other tables**: in bronze and silver, if one table fails, the others still load. Gold stops, because its tables depend on each other. Every error goes to `infra.error_log`, and the run ends with an error at the end.

## Assumptions

- Each CSV is a full snapshot, not only new rows.
- A sale happens in the region where the product was developed. This is true for every row in the data.
- The cost of a product is only the cost of its primary ingredient. There is no full recipe.
- Dates are `YYYY-MM-DD` or `M/D/YYYY`. Other formats are unclear and become null.
- When a key repeats, the first row is kept.

## Data quality

> [!NOTE]
> This is a summary. The full list, with file and line for each issue, is in [`output/data_quality_report.md`](output/data_quality_report.md).

Main issues:

| Issue | Example | What the pipeline does |
|---|---|---|
| Same value, different case | `active` and `Active`, `yes` and `YES` | All text in uppercase, logs `spellings merged` |
| Repeated key | `P002`, `T011` | Keeps the first row, logs a warning |
| Unknown product | `P999` in sales and feedback | Added to `dim_product` as `UNKNOWN` |
| Unclear date | `15-12-2023`, `07-18-2024` | Set to null, logs a warning |
| Text `NULL` or empty cell | `num_ingredients` of `P024` | Real null in silver, `UNKNOWN` group in gold |
| Value out of range | Rating `6.0`, ingredients `-5` | Not used in the answers |
| Same ingredient twice | `Lemon Oil` (`I001`, `I018`) | Uses the lowest id |

Every warning is saved in `infra.error_log` with the run, layer, table and number of rows.

## Open questions for the client

The data exploration found issues that only the client can answer. They are listed here and, with file and line, in [`output/data_quality_report.md`](output/data_quality_report.md). They could also be a data quality page in Power BI.

> [!WARNING]
> Gold has clean data only, so these issues do not show in the gold tables: there they are just `UNKNOWN` or null. Read this list before you trust the numbers.

| # | Question | Why it matters |
|---|---|---|
| 1 | Product `P999` is in sales and feedback, but not in the products file. Which product is it? | 5,400 USD of revenue has category `UNKNOWN` |
| 2 | `T011` appears twice, with a different date and amount. Which row is right, or are they two sales? | Question 1 changes by 85 USD |
| 3 | `T024` has no `total_amount_usd`. Is it 44 kg x 175 USD = 7,700 USD? | Questions 1, 4 and 5 miss 7,700 USD |
| 4 | Is `07-18-2024` (`T077`) 18 July 2024? And is `15-12-2023` (`P040`) day first? | Question 4 misses 3,300 USD |
| 5 | `P033` has `-5` ingredients. What is the real value? | Not used in question 3 |
| 6 | `F052` has ratings `6.0` and `5.2`. Is it a typo for 5.0, or another scale? | Not used in questions 2 and 3 |
| 7 | `would_reorder` is `MAYBE` in `F031`. Is it yes, no or null? | No effect today |
| 8 | Is each CSV a full snapshot, or only new rows? | The pipeline expects a full snapshot |
| 9 | Sales data ends on 20 August 2024. Is a complete Q3 coming? | Question 4 needs a full quarter |

## Business answers

> [!TIP]
> This table is the short version. Full answers with tables are in [`output/business_answers.md`](output/business_answers.md).

| # | Question | Short answer |
|---|---|---|
| 1 | Top 5 categories by revenue | Only 2 categories exist. FLAVOR sells the most: 282,990 USD |
| 2 | Region with highest satisfaction | North America: 4.65 of 5 |
| 3 | Ingredients and satisfaction | More ingredients, a little lower satisfaction. Weak link (-0.29) |
| 4 | Products with falling sales | No clear fall. The last quarter ends on 20 August, so the data is not enough |
| 5 | Margin by category | FLAVOR 67.3 %, FRAGRANCE 49.8 % |

### Where to see each answer

| # | Chart | View in `gold` | Also in |
|---|---|---|---|
| 1 | [Revenue by category](output/images/q1_revenue_by_category.png) | `view_q1_revenue_by_category`, `view_q1_top_5_subcategories` | `notebook/kpis.ipynb`, Power BI page "Question 1" |
| 2 | [Satisfaction by region](output/images/q2_satisfaction_by_region.png) | `view_q2_satisfaction_by_region` | `notebook/kpis.ipynb`, Power BI page "Question 2" |
| 3 | [Ingredients vs satisfaction](output/images/q3_ingredients_vs_satisfaction.png) | `view_q3_satisfaction_by_ingredient_band`, `view_q3_ingredients_vs_satisfaction` | `notebook/kpis.ipynb`, Power BI page "Question 3" |
| 4 | [Sales trend](output/images/q4_sales_trend.png) | `view_q4_sales_by_quarter`, `view_q4_last_quarter_vs_previous_per_day` | `notebook/kpis.ipynb`, Power BI page "Question 4" |
| 5 | [Margin by category](output/images/q5_margin_by_category.png) | `view_q5_margin_by_category` | `notebook/kpis.ipynb`, Power BI page "Question 5" |

The sales trend (question 4), by quarter and per day:

![Sales trend](output/images/q4_sales_trend.png)

> [!CAUTION]
> Questions 1 and 4 cannot be fully answered with this data. Question 1 asks for a top 5, but only 2 categories exist. In question 4, the last quarter is not complete, and each product sells about once per quarter. [`output/business_answers.md`](output/business_answers.md) explains why, and what the client can still learn.

## What happens when the data changes

Each CSV is read as a **full snapshot**. A changed file is a new load: bronze keeps the old load, and silver and gold use only the last load.

| Someone does this | What the pipeline does | Saved in `infra.error_log` | How it was tested |
|---|---|---|---|
| Sends the same file again | Skips it (same hash). Silver and gold are skipped too | | Manual run |
| Adds rows | Loads the new snapshot. Warns if the rows double or fall by half | `warning`, with old and new row count | Unit test |
| Changes an old value | New hash, so a new load. Silver and gold show the new value. The old value stays in bronze | | Not tested now |
| Deletes rows | The rows leave silver and gold. They stay in bronze history | | By design |
| Adds a column | Bronze adds it, and old loads have null there. Silver and gold ignore it until it is added to the YAML | `warning`: "add them to the YAML" | Unit test |
| Removes a column | The table fails. The other tables still load | `error`: `Missing columns` | Unit test |
| Renames a header (`Product Name`) | The table fails | `error`: `Invalid column names` | Manual run |
| Uses `;` instead of `,` | The table fails | `error`: `Invalid column names` | Unit test |
| Saves the file in a non UTF-8 encoding | The table fails | `error`: `invalid utf-8 sequence` | Unit test |
| Sends an empty file | The table fails | `error`: `empty CSV` | Unit test |
| Writes a row with too many fields | The table fails | `error`: `more fields` | Unit test |
| Writes accents, symbols or an Excel BOM | Loads well | | Unit test |
| Writes a bad number or date (`12,5`, `2024/13/45`) | Value becomes null in silver | `warning`, with the bad values and row count | Unit test |
| Repeats a primary key | Keeps the first row | `warning`, with up to 10 example keys | Unit test |
| Uses a product that does not exist | Added to `dim_product` as `UNKNOWN` | `warning` | Unit test |
| Drops a new CSV in `data/` that is not in the YAML | Not loaded | `warning`, with the file names | Unit test |
| Writes a row with too few fields | Loads, and the missing values become null | **Nothing: known gap** | Not tested now |
| Stops the database | Nothing can load | Written to `logs/error_log.jsonl` instead | Not tested now |

> [!WARNING]
> The pipeline expects full snapshots. If the client sends **only new rows** (a delta file), silver would keep only those rows and lose the rest. That needs an incremental load (see next steps).

## How it was tested

| Test | What it shows |
|---|---|
| `uv run pytest` (29 tests, no database) | Each function in bronze, silver and gold, a small fake run from CSV to gold, and broken or odd CSV files (`test/test_pipeline.py`) |
| Forced failures, with copies of the CSV files (the files in `data/` were never changed) | A broken encoding, a missing column, a renamed header and a bug added to the code on purpose. Each error was saved with layer, table, file, script, function and line. The other tables still loaded, and the run ended with an error code |
| Scale test, sales multiplied up to 10,000 times | 900,000 sales rows (60 MB CSV) with no failure. See below |

## Scalability

| Sales rows | Whole pipeline |
|---|---|
| 90 to 9,000 | about 4 s |
| 90,000 | 8.5 s |
| 900,000 | 76 s |
| 900,000, same files again | under 1 s (nothing new, so silver and gold are skipped) |

Polars cleans 890,000 rows in 0.1 s. Most of the time is spent writing to PostgreSQL. Bronze has an index on `extracted_at`, so silver finds the last load fast even with a long history. More numbers are in [`output/selected_tools.md`](output/selected_tools.md).

## Orchestration and next steps

**Today**, `src/main.py` runs bronze, silver and gold in order. If a table fails, it ends with an error code, so any scheduler can detect the failure. The details are in `infra.error_log`.

**Recommended: Apache Airflow.** The layers are already separate modules (`src.bronze`, `src.silver`, `src.gold`), so each one becomes a task:

```
bronze  >>  silver  >>  gold
```

Airflow adds what the project does not have today:

- **Schedule**, for example every day at 06:00.
- **Retries**, for short problems like a lost database connection.
- **Alerts** by email or Teams when a task fails.
- **History** of every run in a web UI.
- **Skip logic**: a short circuit task can stop silver and gold when bronze loads nothing new, like `main.py` does now.

For one small daily job, cron or Windows Task Scheduler calling `uv run python -m src.main` is also enough.

**Other next steps:**

1. **Incremental load** (merge by primary key) in silver and gold, for delta files or tens of millions of rows.
2. **Value rules in the YAML**: ranges and allowed values (ratings from 1 to 5, no negative ingredients).
3. **Detect rows with too few fields** (the known gap above).
4. **CI with GitHub Actions**: run `pytest` and `ruff` on every push.
5. **More dimensions when the data allows**: `dim_customer` (today there is only an id) and `dim_date`.
6. **Managed PostgreSQL** in the cloud. Only `.env` changes.

## Known limitations

- Silver puts all text in uppercase, also free text like `comments`.
- Silver checks types and keys, but rules like ranges and allowed values are not in the YAML yet.
- Only full refresh is supported in silver and gold. Incremental load would need upsert by primary key.
- The last quarter in the data ends on 20 August 2024, so question 4 compares revenue per day.
- The margin is higher than the real one, because only the primary ingredient cost is known.

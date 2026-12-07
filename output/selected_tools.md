# Selected Tools and Design Decisions

This file explains which tools the project uses, why, and why the gold layer is a star schema. The numbers come from real runs on a laptop with Postgres in Docker. The scale test multiplied the sales data up to 900,000 rows.

## Tools

| Area | Tool | Why |
|---|---|---|
| Language | Python 3.12 and uv | uv installs Python and all libraries with one command (`uv sync`). `uv.lock` fixes the versions, so every machine gets the same setup. |
| Database | PostgreSQL 18 in Docker | The official image starts with one command (`docker compose up -d`). It is a real database server: schemas, primary keys, views and types. Power BI and pgAdmin connect to it directly. |
| Database UI | pgAdmin | To see schemas, tables and views without writing code. |
| Transformations | Polars | Fast engine written in Rust. It uses all CPU cores and the Arrow column format. It cleaned, cast and checked 890,000 rows in 0.1 seconds. |
| Polars to PostgreSQL | ADBC (`adbc-driver-postgresql`) | It moves Arrow data straight into Postgres, without pandas. The same driver reads and writes. |
| Plain SQL | psycopg | For SQL that is not a DataFrame: create schemas, add columns, write to `infra`. |
| Config | YAML (`config/pipeline_config.yaml`) | Tables, columns, types, keys and load mode per layer. A new column or table is a YAML change, not a code change. |
| Pipeline log | `infra.ingestion_log`, `infra.run_log` and `infra.error_log` | Every step is saved in the database, also when it works: status, rows and time. Errors and warnings are saved with where, when and why. When the pipeline runs on a schedule, nobody watches the terminal. |
| Tests | pytest | 44 tests. They use a fake client, so they run without a database. |
| Lint and format | Ruff | One fast tool for both. |
| Dashboards | Power BI | It reads the gold star schema directly. |

## Tools not used

| Tool | Why not |
|---|---|
| pandas | Slower and uses more memory than Polars. Not needed: ADBC writes Polars data directly. |
| SQLAlchemy | Polars writes through pandas when it uses SQLAlchemy. ADBC avoids both. |
| SQLite | Simpler, because it is just a file, but it is not a real server and its types are weaker. Postgres in Docker is almost as easy to start, and closer to production. |
| DuckDB | Very good for analytics on one machine, but it is an embedded file database. A server database fits better when Power BI and other users connect. It could be added later inside Postgres (`pg_duckdb`). |
| Spark or Databricks | Too big for 4 small CSV files. The medallion design is the same idea, without the cluster. |
| Airflow or Prefect | One `main.py` that runs bronze, silver and gold in order is enough today. A scheduler can call it later. |
| Pydantic or Patito | They would repeat the rules that are already in the YAML. |

## Is the engine fast enough?

Results from the scale test (sales multiplied by 10,000):

| Step | 890,000 rows |
|---|---|
| Read the last bronze load | 1.0 s |
| Clean, cast types, find bad values and repeated keys (Polars) | 0.1 s |
| Write to Postgres with ADBC | 11.1 s |
| Write to Postgres with `COPY` (psycopg), for comparison | 12.0 s |
| Add the primary key | 4.4 s |
| Whole pipeline, first run | 76 s |
| Whole pipeline, same files again | under 1 s, because nothing new is loaded |

Polars is not the slow part. Writing to the database is. Changing the write engine does not help, so ADBC stays.

## Architecture: medallion layers

| Layer | Load | Why |
|---|---|---|
| `bronze` | Append, skip a file if its hash is already loaded | Keeps every file exactly as it came. Silver and gold can always be rebuilt from here. |
| `silver` | Full refresh, real primary key | Clean data with real types and one row per key. If a key repeats, the load fails. |
| `gold` | Full refresh, real primary key | Star schema for the business questions. The views are built from `sql/queries.sql`. |
| `infra` | Never cleared | Loads, errors and warnings of every run. |

The 4 schemas in PostgreSQL, seen in pgAdmin. Each table and view, with its number of rows:

![Layers in pgAdmin](images/db_layers.png)

## Data model: why `dim` and `fact`

The 5 business questions all have the same shape: **a number grouped by an attribute**. Revenue by category, satisfaction by region, margin by category. This is what a star schema is made for:

- **Fact tables** store events with numbers: `fact_sales` has one row per sale (amount, kg, cost) and `fact_feedback` has one row per feedback (satisfaction).
- **Dimension tables** store the attributes used to group: `dim_product` has one row per product (category, region, number of ingredients, ingredient cost).

Why this design:

1. **One join per question.** Each query is the fact table plus `dim_product`. The SQL is short and easy to check.
2. **One dimension for both facts.** Product is the only link between sales and feedback. The same `category` or `region` filters both facts the same way.
3. **Sales and feedback stay in separate tables.** They have a different grain: one row per sale and one row per feedback. If you join them in one flat table, the rows multiply and the sums and averages are wrong.
4. **It is the model Power BI expects.** One to many relationships from the dimension to the facts, so a filter on a product attribute flows to both facts.
5. **No fact row loses its product.** `P999` is in sales and feedback, but not in the products file. It is added to `dim_product` as `UNKNOWN`. Every sale has a product, and the totals match the source.
6. **Only columns that a question needs.** Other columns, like `customer_id`, `sales_channel` and the other ratings, stay in silver. They can move to gold when a new question needs them.

Not built yet, on purpose:

- **`dim_customer`**: the data has only a customer id, without name or segment, so the dimension would be empty.
- **`dim_date`**: there is one date column, and `year_quarter` is calculated in `fact_sales`. Power BI can build its own date table.

## Deployment

**Today**, everything runs locally with two commands: `docker compose up -d` and `uv run python -m src.main`.

**Next steps** for production:

- **Run on a schedule:** cron, Windows Task Scheduler or Airflow. The pipeline ends with an error code when a table fails, so the scheduler can send an alert. The details are in `infra.error_log`.

  Every run is saved in `infra.run_log`. `infra.view_last_run` shows each step of the last run: status, rows, time and warnings.

  ![Last run in pgAdmin](images/db_last_run.png)

- **Use a managed database** (for example Azure Database for PostgreSQL or AWS RDS). Only the values in `.env` change.
- **Keep secrets in environment variables.** `.env` is never committed. `.env.template` lists the variables.
- **Use incremental loads** (merge by primary key) in silver and gold if the data grows to tens of millions of rows.

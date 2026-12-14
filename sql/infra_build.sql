/* Creates the medallion and infra schemas. Safe to run many times. */
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;
CREATE SCHEMA IF NOT EXISTS infra;

/* One row per file loaded into bronze */
CREATE TABLE IF NOT EXISTS infra.ingestion_log (
    table_name   text NOT NULL,
    source_file  text NOT NULL,
    file_hash    text NOT NULL,
    rows_loaded  integer NOT NULL,
    extracted_at timestamptz NOT NULL
);

/* One row per error or warning */
CREATE TABLE IF NOT EXISTS infra.error_log (
    run_id     text NOT NULL,
    failed_at  timestamptz NOT NULL,
    level      text NOT NULL,
    layer      text NOT NULL,
    table_name text,
    message    text
);

/* One row per table per run, plus one row for the whole run (layer pipeline) */
CREATE TABLE IF NOT EXISTS infra.run_log (
    run_id      text NOT NULL,
    layer       text NOT NULL,
    table_name  text,
    source_file text,
    status      text NOT NULL,
    row_count   integer,
    message     text,
    started_at  timestamptz NOT NULL,
    finished_at timestamptz NOT NULL,
    launched_by text NOT NULL
);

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
    error_id    bigserial PRIMARY KEY,
    run_id      text NOT NULL,
    failed_at   timestamptz NOT NULL,
    level       text NOT NULL,
    layer       text NOT NULL,
    table_name  text,
    source_file text,
    script      text,
    function    text,
    line        integer,
    error_type  text,
    message     text,
    rows_affected integer,
    traceback   text,
    launched_by text NOT NULL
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

/* Every step of the last run, with its warnings and errors */
CREATE OR REPLACE VIEW infra.view_last_run AS
WITH last_run AS (
    SELECT run_id FROM infra.run_log ORDER BY started_at DESC LIMIT 1
)
SELECT r.layer,
       r.table_name,
       r.status,
       r.row_count,
       ROUND(EXTRACT(EPOCH FROM r.finished_at - r.started_at)::numeric, 1) AS seconds,
       (SELECT COUNT(*) FROM infra.error_log e
        WHERE e.run_id = r.run_id AND e.layer = r.layer
          AND e.table_name IS NOT DISTINCT FROM r.table_name
          AND e.level = 'warning') AS warnings,
       r.message,
       r.started_at,
       r.launched_by
FROM infra.run_log r
JOIN last_run USING (run_id)
ORDER BY r.started_at;

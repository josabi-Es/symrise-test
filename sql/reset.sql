/* Blank database, keeps infra.run_log and infra.error_log. Next run reloads all CSV files. */
DROP SCHEMA IF EXISTS bronze CASCADE;
DROP SCHEMA IF EXISTS silver CASCADE;
DROP SCHEMA IF EXISTS gold CASCADE;
/* Without this, hash says loaded */
TRUNCATE infra.ingestion_log;

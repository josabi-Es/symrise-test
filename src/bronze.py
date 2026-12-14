import hashlib
import logging
import re
from datetime import UTC, datetime
from pathlib import Path

import polars as pl

from src.utils.config import DATA_DIR, read_config
from src.utils.error_log import save_error, save_run, save_warning
from src.utils.postgresql import PostgresClient

logger = logging.getLogger(__name__)

SAFE_NAME = re.compile(r"^[a-z_][a-z0-9_]*$")
# Warn if rows double or halve
VOLUME_RATIO = 2


def get_file_hash(path: Path) -> str:
    """Return a fingerprint of the file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv_as_text(path: Path) -> pl.DataFrame:
    """Read the CSV with every column as text."""
    return pl.read_csv(path, infer_schema=False, empty_string_is_null=False)


def find_unregistered_files(data_dir: Path, config: dict) -> list[str]:
    """Return CSV files that are not in the YAML."""
    known = {source["file"] for source in config["bronze"].values()}
    return sorted(p.name for p in data_dir.glob("*.csv") if p.name not in known)


def check_columns(table: str, df: pl.DataFrame, expected: list[str]) -> None:
    """Stop on bad or missing columns, warn on new ones."""
    bad = [c for c in df.columns if not SAFE_NAME.match(c)]
    if bad:
        raise ValueError(f"Invalid column names: {bad}")
    # Stop on missing columns
    missing = set(expected) - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    # Warn on new columns
    extra = set(df.columns) - set(expected)
    if extra:
        message = f"new columns {sorted(extra)}, add them to the YAML"
        save_warning("bronze", table, message)


def check_volume(client: PostgresClient, table: str, rows: int) -> None:
    """Warn if the row count jumps."""
    last = client.fetch_one(
        "SELECT rows_loaded FROM infra.ingestion_log WHERE table_name = %s "
        "ORDER BY extracted_at DESC LIMIT 1",
        (table,),
    )
    if last is None or last[0] == 0:
        return
    if rows >= last[0] * VOLUME_RATIO or rows <= last[0] / VOLUME_RATIO:
        message = f"rows changed from {last[0]} to {rows} in one load"
        save_warning("bronze", table, message)


def already_loaded(client: PostgresClient, table: str, file_hash: str) -> bool:
    """Tell if this file was loaded before."""
    row = client.fetch_one(
        "SELECT 1 FROM infra.ingestion_log WHERE table_name = %s AND file_hash = %s",
        (table, file_hash),
    )
    return row is not None


def create_bronze_table(client: PostgresClient, table: str, columns: list[str]) -> None:
    """Create the table with all columns as text."""
    column_list = ", ".join(f"{c} text" for c in columns)
    client.execute(
        f"CREATE TABLE IF NOT EXISTS bronze.{table} ({column_list}, extracted_at timestamptz)"
    )
    # Fast lookup of last load
    client.execute(
        f"CREATE INDEX IF NOT EXISTS {table}_extracted_at_idx "
        f"ON bronze.{table} (extracted_at)"
    )


def add_new_columns(client: PostgresClient, table: str, columns: list[str]) -> None:
    """Add columns that the table does not have yet."""
    existing = client.get_columns("bronze", table)
    for column in columns:
        if column not in existing:
            client.execute(f"ALTER TABLE bronze.{table} ADD COLUMN {column} text")


def save_bronze(client: PostgresClient, table: str, df: pl.DataFrame) -> datetime:
    """Append the rows and return the load time."""
    extracted_at = datetime.now(UTC)
    df.with_columns(pl.lit(extracted_at).alias("extracted_at")).write_database(
        f"bronze.{table}",
        connection=client.uri,
        engine="adbc",
        if_table_exists="append",
    )
    return extracted_at


def save_load_record(
    client: PostgresClient,
    table: str,
    source_file: str,
    file_hash: str,
    rows: int,
    extracted_at: datetime,
) -> None:
    """Remember which file was loaded."""
    client.execute(
        "INSERT INTO infra.ingestion_log "
        "(table_name, source_file, file_hash, rows_loaded, extracted_at) "
        "VALUES (%s, %s, %s, %s, %s)",
        (table, source_file, file_hash, rows, extracted_at),
    )


def load_bronze_table(client: PostgresClient, table: str, source: dict) -> int | None:
    """Load one CSV into bronze. Return rows, or None if skipped."""
    if source["load"] != "append":
        raise ValueError(f"bronze.{table}: only load 'append' is supported")
    path = DATA_DIR / source["file"]

    # 1. Skip if file loaded
    file_hash = get_file_hash(path)
    if already_loaded(client, table, file_hash):
        logger.info("bronze.%s: already loaded, skipped", table)
        return None
    # 2. Read CSV as text
    raw = read_csv_as_text(path)
    # 3. Compare columns with YAML
    check_columns(table, raw, source["columns"])
    check_volume(client, table, raw.height)
    # 4. Create or extend table
    create_bronze_table(client, table, raw.columns)
    add_new_columns(client, table, raw.columns)
    # 5. Save to bronze
    extracted_at = save_bronze(client, table, raw)
    # 6. Record load in infra
    save_load_record(client, table, source["file"], file_hash, raw.height, extracted_at)
    logger.info("bronze.%s: %s rows loaded", table, raw.height)
    return raw.height


def run_bronze() -> int:
    """Load every CSV. Return how many were new."""
    # 1. Schemas and YAML
    client = PostgresClient()
    client.init_schemas()
    config = read_config()

    # 2. CSV not in YAML
    extra_files = find_unregistered_files(DATA_DIR, config)
    if extra_files:
        message = f"CSV files not in YAML, not loaded: {extra_files}"
        save_warning("bronze", "data_folder", message)

    # 3. Load each CSV
    loaded = 0
    for table, source in config["bronze"].items():
        started_at = datetime.now(UTC)
        file = source.get("file")
        try:
            rows = load_bronze_table(client, table, source)
            if rows is None:
                message = "same file already loaded"
                save_run("bronze", table, "skipped", started_at, file, message=message)
            else:
                save_run("bronze", table, "ok", started_at, file, rows)
                loaded += 1
        except Exception as error:
            # Other tables continue
            save_error("bronze", table, error)
            save_run("bronze", table, "failed", started_at, file, message=str(error))
    return loaded


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run_bronze()

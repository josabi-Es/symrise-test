import logging
from datetime import UTC, datetime

import polars as pl

from src.utils.config import read_config
from src.utils.error_log import save_error, save_run, save_warning
from src.utils.postgresql import PostgresClient

logger = logging.getLogger(__name__)

NULL_TEXTS = ["", "NULL"]
# Max examples in warnings
SAMPLE = 10
DATE_FORMATS = ["%Y-%m-%d", "%m/%d/%Y"]
# Keep letters, digits, basic signs
ODD_CHARS = r"[^A-Z0-9 .,:;/_\-!?&'()%+]"


def read_latest_bronze(client: PostgresClient, table: str) -> pl.DataFrame:
    """Read only the last bronze load."""
    query = (
        f"SELECT * FROM bronze.{table} "
        f"WHERE extracted_at = (SELECT max(extracted_at) FROM bronze.{table})"
    )
    df = pl.read_database_uri(query, client.uri, engine="adbc")
    return df.drop("extracted_at")


def clean_text(df: pl.DataFrame) -> pl.DataFrame:
    """Same format for all text. Empty text becomes null."""
    text = (
        pl.all()
        # Remove accents
        .str.normalize("NFKD")
        .str.replace_all(r"\p{M}", "")
        .str.to_uppercase()
        # Remove odd characters
        .str.replace_all(ODD_CHARS, "")
        # Single spaces, trimmed
        .str.replace_all(r"\s+", " ")
        .str.strip_chars()
    )
    df = df.with_columns(text)
    # Empty and NULL to null
    return df.with_columns(pl.all().replace(NULL_TEXTS, None))


def report_merged_values(table: str, raw: pl.DataFrame, clean: pl.DataFrame) -> None:
    """Warn when different spellings become one value."""
    for c in raw.columns:
        pairs = pl.DataFrame({"raw": raw[c], "clean": clean[c]}).drop_nulls().unique()
        merged = pairs.filter(pl.col("clean").is_duplicated())
        if merged.height:
            spellings = sorted(merged["raw"].to_list())
            save_warning("silver", table, f"{c}: spellings merged {spellings}")


def cast_column(column: str, kind: str) -> pl.Expr:
    """Convert one column to its YAML type."""
    col = pl.col(column)
    if kind == "string":
        return col
    if kind == "integer":
        return col.cast(pl.Int64, strict=False)
    if kind == "decimal":
        return col.cast(pl.Float64, strict=False)
    if kind == "date":
        known = [col.str.to_date(f, strict=False) for f in DATE_FORMATS]
        day_first = col.str.to_date("%d-%m-%Y", strict=False)
        month_first = col.str.to_date("%m-%d-%Y", strict=False)
        # Only one reading works
        one_reading = pl.when(day_first.is_null() | month_first.is_null()).then(
            pl.coalesce(day_first, month_first)
        )
        return pl.coalesce(*known, one_reading)
    raise ValueError(f"Unknown type in YAML: {kind}")


def cast_types(df: pl.DataFrame, columns: dict) -> pl.DataFrame:
    """Keep the YAML columns and set their types."""
    df = df.select(list(columns))
    return df.with_columns(cast_column(c, kind).alias(c) for c, kind in columns.items())


def report_bad_values(table: str, before: pl.DataFrame, after: pl.DataFrame) -> None:
    """Warn about values that could not be converted."""
    for c in after.columns:
        bad = before.filter(pl.col(c).is_not_null() & after[c].is_null())
        if bad.height:
            values = bad[c].unique().sort().head(SAMPLE).to_list()
            message = f"{c}: {bad.height} bad values set to null, examples {values}"
            save_warning("silver", table, message)


def drop_repeated_keys(table: str, df: pl.DataFrame, key: list[str]) -> pl.DataFrame:
    """Keep one row per key and warn about the rest."""
    repeated = df.filter(pl.struct(key).is_duplicated()).select(key).unique()
    unique = df.sort(key).unique(subset=key, keep="first", maintain_order=True)
    if repeated.height:
        dropped = df.height - unique.height
        examples = repeated.sort(key).head(SAMPLE).rows()
        message = f"{dropped} rows dropped, repeated {key}: {examples}"
        save_warning("silver", table, message)
    return unique


def report_out_of_range(
    table: str, df: pl.DataFrame, ranges: dict, key: list[str]
) -> None:
    """Warn about unusual values. They are kept."""
    for column, (low, high) in ranges.items():
        unusual = df.filter((pl.col(column) < low) | (pl.col(column) > high))
        if unusual.height:
            examples = unusual.select(*key, column).head(SAMPLE).rows()
            message = f"{column}: values outside {low} to {high}, check {examples}"
            save_warning("silver", table, message)


def load_silver_table(client: PostgresClient, table: str, source: dict) -> int:
    """Clean one bronze table and save it in silver."""
    # Only full refresh yet
    if source["load"] != "full":
        raise ValueError(f"silver.{table}: only load 'full' is supported")
    # 1. Read last bronze load
    raw = read_latest_bronze(client, table)
    # 2. Same format, real nulls
    clean = clean_text(raw)
    report_merged_values(table, raw, clean)
    # 3. Types from YAML
    typed = cast_types(clean, source["columns"])
    # 4. Warn on bad values
    report_bad_values(table, clean, typed)
    # 5. One row per key
    unique = drop_repeated_keys(table, typed, source["primary_key"])
    # 6. Warn on unusual values
    ranges = source.get("ranges", {})
    report_out_of_range(table, unique, ranges, source["primary_key"])
    # 7. Save with primary key
    client.save_table(unique, "silver", table, source["primary_key"])
    logger.info("silver.%s: %s rows saved", table, unique.height)
    return unique.height


def run_silver() -> None:
    """Clean every table and log each one."""
    # 1. Read the YAML
    client = PostgresClient()
    config = read_config()

    # 2. Clean each table
    for table, source in config["silver"].items():
        started_at = datetime.now(UTC)
        try:
            rows = load_silver_table(client, table, source)
            save_run("silver", table, "ok", started_at, rows=rows)
        except Exception as error:
            # Other tables continue
            save_error("silver", table, error)
            save_run("silver", table, "failed", started_at, message=str(error))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run_silver()

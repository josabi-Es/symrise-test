import getpass
import logging
import socket
import uuid
from datetime import UTC, datetime

from src.utils.postgresql import PostgresClient

logger = logging.getLogger(__name__)

# One id per run
RUN_ID = uuid.uuid4().hex[:12]
# User and computer
LAUNCHED_BY = f"{getpass.getuser()}@{socket.gethostname()}"
# Tables with errors
FAILED_TABLES: list[str] = []


def insert_log(query: str, values: tuple) -> None:
    """Write one log row. A log error never stops the pipeline."""
    try:
        PostgresClient().execute(query, values)
    except Exception:
        # Pipeline must continue
        logger.exception("Could not write log")


def save_run(
    layer: str,
    table: str | None,
    status: str,
    started_at: datetime,
    source_file: str | None = None,
    rows: int | None = None,
    message: str | None = None,
) -> None:
    """Save the result of one step in run_log."""
    insert_log(
        "INSERT INTO infra.run_log (run_id, layer, table_name, source_file, "
        "status, row_count, message, started_at, finished_at, launched_by) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (
            RUN_ID,
            layer,
            table,
            source_file,
            status,
            rows,
            message,
            started_at,
            datetime.now(UTC),
            LAUNCHED_BY,
        ),
    )


def save_event(level: str, layer: str, table: str | None, message: str) -> None:
    """Save one warning or error row in error_log."""
    insert_log(
        "INSERT INTO infra.error_log "
        "(run_id, failed_at, level, layer, table_name, message) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (RUN_ID, datetime.now(UTC), level, layer, table, message),
    )


def save_warning(layer: str, table: str, message: str) -> None:
    """Data issue: print it, save it and keep running."""
    logger.warning("%s.%s: %s", layer, table, message)
    save_event("warning", layer, table, message)


def save_error(layer: str, table: str | None, error: Exception) -> None:
    """Failure: print it, save it and remember the table."""
    logger.exception("%s.%s failed", layer, table)
    save_event("error", layer, table, f"{type(error).__name__}: {error}")
    FAILED_TABLES.append(f"{layer}.{table}")

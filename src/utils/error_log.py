import getpass
import json
import logging
import socket
import traceback
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from src.utils.config import ROOT
from src.utils.postgresql import PostgresClient

logger = logging.getLogger(__name__)

SRC_DIR = ROOT / "src"
# Used when database fails
LOG_DIR = ROOT / "logs"
RUN_ID = uuid.uuid4().hex[:12]
LAUNCHED_BY = f"{getpass.getuser()}@{socket.gethostname()}"
LAYERS = {"bronze", "silver", "gold"}
# ponytail: process global, fine for one run per process
FAILURES: list[str] = []


def find_origin(error: Exception) -> tuple[str | None, str | None, int | None]:
    # Last frame inside src
    for frame in reversed(traceback.extract_tb(error.__traceback__)):
        path = Path(frame.filename)
        if path.is_relative_to(SRC_DIR) and path.name != "error_log.py":
            return path.relative_to(ROOT).as_posix(), frame.name, frame.lineno
    return None, None, None


def relative_script(path: str) -> str | None:
    path = Path(path)
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else None


def base_record(level, layer, table, source_file, script) -> dict:
    if layer is None:
        # Guess layer from script
        stem = Path(script).stem if script else ""
        layer = stem if stem in LAYERS else "main"
    return {
        "run_id": RUN_ID,
        "failed_at": datetime.now(UTC),
        "level": level,
        "layer": layer,
        "table_name": table,
        "source_file": source_file,
        "script": script,
        "launched_by": LAUNCHED_BY,
    }


def build_record(
    error: Exception,
    layer: str | None = None,
    table: str | None = None,
    source_file: str | None = None,
) -> dict:
    script, function, line = find_origin(error)
    return base_record("error", layer, table, source_file, script) | {
        "function": function,
        "line": line,
        "error_type": type(error).__name__,
        "message": str(error),
        "traceback": "".join(traceback.format_exception(error)),
    }


def build_warning(record: logging.LogRecord, layer, table, source_file) -> dict:
    script = relative_script(record.pathname)
    return base_record("warning", layer, table, source_file, script) | {
        "function": record.funcName,
        "line": record.lineno,
        "message": record.getMessage(),
        "rows_affected": getattr(record, "rows", None),
    }


def save_record(table: str, record: dict) -> None:
    try:
        columns = ", ".join(record)
        values = ", ".join(["%s"] * len(record))
        PostgresClient().execute(
            f"INSERT INTO infra.{table} ({columns}) VALUES ({values})",
            tuple(record.values()),
        )
    except Exception:
        # Database down, use file
        path = LOG_DIR / f"{table}.jsonl"
        logger.exception("Could not write infra.%s, using %s", table, path)
        LOG_DIR.mkdir(exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, default=str, ensure_ascii=False) + "\n")


def save_run(
    layer: str,
    table: str | None,
    status: str,
    started_at: datetime,
    source_file: str | None = None,
    row_count: int | None = None,
    message: str | None = None,
) -> None:
    # Success is logged too
    try:
        save_record(
            "run_log",
            {
                "run_id": RUN_ID,
                "layer": layer,
                "table_name": table,
                "source_file": source_file,
                "status": status,
                "row_count": row_count,
                "message": message,
                "started_at": started_at,
                "finished_at": datetime.now(UTC),
                "launched_by": LAUNCHED_BY,
            },
        )
    except Exception:
        logger.exception("Could not log run")


def log_error(error: Exception, **where) -> None:
    # Only once per error
    if getattr(error, "logged", False):
        return
    try:
        save_record("error_log", build_record(error, **where))
        error.logged = True
    except Exception:
        # Never hide original error
        logger.exception("Could not log error")


class _WarningSaver(logging.Handler):
    # Saves warnings to infra
    def __init__(self, layer, table, source_file):
        super().__init__(logging.WARNING)
        self.where = (layer, table, source_file)

    def emit(self, record):
        if record.name == __name__:
            return
        try:
            save_record("error_log", build_warning(record, *self.where))
        except Exception:
            logger.exception("Could not save warning")


@contextmanager
def track(
    layer: str, table: str, source_file: str | None = None, keep_going: bool = False
):
    # Caller can set rows, status
    step = {"status": "ok", "rows": None, "message": None}
    started_at = datetime.now(UTC)
    saver = _WarningSaver(layer, table, source_file)
    logging.getLogger().addHandler(saver)
    try:
        yield step
    except Exception as error:
        log_error(error, layer=layer, table=table, source_file=source_file)
        message = f"{type(error).__name__}: {error}"
        save_run(layer, table, "failed", started_at, source_file, message=message)
        if not keep_going:
            raise
        FAILURES.append(f"{layer}.{table}")
        logger.error("%s.%s failed, continuing: %s", layer, table, error)
    else:
        save_run(
            layer,
            table,
            step["status"],
            started_at,
            source_file,
            step["rows"],
            step["message"],
        )
    finally:
        logging.getLogger().removeHandler(saver)

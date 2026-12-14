import logging
import sys
from datetime import UTC, datetime

from src.bronze import run_bronze
from src.gold import run_gold
from src.silver import run_silver
from src.utils.error_log import FAILED_TABLES, save_error, save_run

logger = logging.getLogger(__name__)


def main(force: bool = False) -> None:
    """Run bronze, then silver and gold if there is new data."""
    started_at = datetime.now(UTC)
    try:
        # 1. Load the CSV files
        new_loads = run_bronze()
        # 2. Rebuild only when needed
        if new_loads > 0 or force:
            run_silver()
            run_gold()
        else:
            logger.info("No new bronze loads, silver and gold skipped")
    except Exception as error:
        save_error("pipeline", None, error)
        save_run("pipeline", None, "failed", started_at, message=str(error))
        raise

    # 3. Report the result
    if FAILED_TABLES:
        message = f"errors in {FAILED_TABLES}"
        save_run("pipeline", None, "failed", started_at, message=message)
        raise RuntimeError(message)

    message = f"{new_loads} new bronze loads"
    save_run("pipeline", None, "ok", started_at, message=message)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    # Typed in terminal
    force = "--force" in sys.argv
    main(force)

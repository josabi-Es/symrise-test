import logging
import sys
from datetime import UTC, datetime

from src.bronze import run_bronze
from src.gold import run_gold
from src.silver import run_silver
from src.utils.error_log import FAILURES, log_error, save_run

logger = logging.getLogger(__name__)


def main(force: bool = False) -> None:
    started_at = datetime.now(UTC)
    try:
        loaded = run_bronze()
        # Nothing new, skip rebuild
        if loaded or force:
            run_silver()
            run_gold()
            message = f"{loaded} new bronze loads" if loaded else "rebuild forced"
        else:
            message = "no new bronze loads, silver and gold skipped"
            logger.info("No new bronze loads, silver and gold skipped")
    except Exception as error:
        # Catch anything not logged
        log_error(error)
        save_run("pipeline", None, "failed", started_at, message=str(error))
        raise
    # Tables failed, run continued
    if FAILURES:
        message = f"errors in {FAILURES}"
        save_run("pipeline", None, "failed", started_at, message=message)
        raise RuntimeError(f"Pipeline finished with {message}")
    save_run("pipeline", None, "ok", started_at, message=message)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main(force="--force" in sys.argv)

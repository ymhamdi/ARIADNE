"""Placeholder async worker entrypoint (Owned by Member 6 — Phase 3).

Kept operational in Phase 2 so `docker compose up worker` starts cleanly without crashing
while Member 6 implements DocumentProcessingJob polling and embedding indexing.
"""

import time

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger

logger = get_logger(__name__)


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info(
        "WaselCare worker skeleton booted (Phase 2 idle loop). Provider=%s",
        settings.llm_provider,
    )
    while True:
        time.sleep(30)


if __name__ == "__main__":
    main()

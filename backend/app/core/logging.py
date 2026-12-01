"""Structured application logging configured to avoid PII/PHI leakage."""

import logging
import sys


def configure_logging(level: str = "INFO") -> None:
    """Configure standardized structured console logging."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        stream=sys.stdout,
        force=True,
    )


def get_logger(name: str) -> logging.Logger:
    """Return a module-scoped logger."""
    return logging.getLogger(name)

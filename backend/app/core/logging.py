"""Centralized logging configuration."""

import logging
import sys
from app.core.config import settings


def configure_logging() -> logging.Logger:
    """Configure root and application loggers."""
    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )
    logger = logging.getLogger("tumortwin")
    logger.setLevel(level)
    return logger


logger = configure_logging()

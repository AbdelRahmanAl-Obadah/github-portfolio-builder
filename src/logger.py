"""
Logging setup for GitHub Portfolio Builder.

Configures both file and console handlers with rich formatting.
"""

import logging
from pathlib import Path

from rich.logging import RichHandler


def setup_logger(log_file: Path, level: str = "INFO") -> logging.Logger:
    """Configure and return the application logger.

    Sets up a logger with both a rich console handler and a file handler.
    The console shows INFO+ in a human-friendly format; the file captures
    everything at the configured level.

    Args:
        log_file: Path where log file will be written.
        level: Log level string (DEBUG, INFO, WARNING, ERROR).

    Returns:
        Configured Logger instance.
    """
    log_file.parent.mkdir(parents=True, exist_ok=True)

    numeric_level = getattr(logging, level.upper(), logging.INFO)

    logger = logging.getLogger("portfolio_builder")
    logger.setLevel(numeric_level)

    # Avoid duplicate handlers if called multiple times
    if logger.handlers:
        return logger

    # Rich console handler
    console_handler = RichHandler(
        rich_tracebacks=True,
        show_time=False,
        show_path=False,
        markup=True,
    )
    console_handler.setLevel(logging.WARNING)  # Console shows warnings+; UI handles info
    logger.addHandler(console_handler)

    # File handler — full detail
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(numeric_level)
    file_formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    return logger

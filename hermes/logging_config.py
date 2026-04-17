"""Rotating-file + console logging setup."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from .config import HermesConfig

_FORMAT = "%(asctime)s %(levelname)-7s %(name)s | %(message)s"


def configure_logging(cfg: HermesConfig) -> None:
    root = logging.getLogger()
    if getattr(root, "_hermes_configured", False):
        return

    root.setLevel(cfg.log_level)

    file_handler = RotatingFileHandler(
        cfg.log_dir / "hermes.log",
        maxBytes=cfg.log_max_bytes,
        backupCount=cfg.log_backups,
        encoding="utf-8",
    )
    file_handler.setFormatter(logging.Formatter(_FORMAT))
    root.addHandler(file_handler)

    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter(_FORMAT))
    root.addHandler(console)

    root._hermes_configured = True  # type: ignore[attr-defined]

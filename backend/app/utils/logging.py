"""统一日志（loguru）。"""
from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger

from app.core.config import settings

LOG_DIR = Path(__file__).resolve().parents[3] / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)


def setup_logger() -> None:
    logger.remove()
    logger.add(
        sys.stderr,
        level=settings.LOG_LEVEL,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level:<7}</level> | <cyan>{name}</cyan>:<cyan>{line}</cyan> - {message}",
    )
    logger.add(
        LOG_DIR / "app.log",
        level=settings.LOG_LEVEL,
        rotation="10 MB",
        retention="14 days",
        encoding="utf-8",
        enqueue=True,
    )


__all__ = ["logger", "setup_logger"]

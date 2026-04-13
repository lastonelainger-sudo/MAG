# PURPOSE: Logging setup — standalone to avoid circular imports.
# AppLogger and logger are defined here directly (no infra dependency).
# core/infra.py re-exports them from here for backward compatibility.

import logging
import sys
from pathlib import Path


def _get_log_file_path() -> Path:
    """Get log file path, fallback to temp dir if Documents unavailable."""
    try:
        docs = Path.home() / "Documents" / "AI_Studio_Workspace" / "logs"
        docs.mkdir(parents=True, exist_ok=True)
        return docs / "app.log"
    except Exception:
        import tempfile
        return Path(tempfile.gettempdir()) / "darkstudio_ai.log"


# ── Logger instance ──────────────────────────────────────────────────────────
import os

# Allow DEBUG via env var: LOG_LEVEL=DEBUG — defaults to INFO for production
_env_level = os.environ.get("LOG_LEVEL", "INFO").upper()
_log_level = getattr(logging, _env_level, logging.INFO)

logger = logging.getLogger("DarkStudio_AI")
logger.setLevel(_log_level)

if not logger.handlers:
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S"
    )
    try:
        fh = logging.FileHandler(_get_log_file_path(), encoding="utf-8")
        fh.setFormatter(formatter)
        fh.setLevel(logging.DEBUG)  # File handler captures DEBUG always for diagnostics
        logger.addHandler(fh)
    except Exception as e:
        print(f"❌ Failed to setup file logging: {e}")

    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(formatter)
    ch.setLevel(_log_level)
    logger.addHandler(ch)


# ── AppLogger wrapper ────────────────────────────────────────────────────────
class AppLogger:
    """Static wrapper so legacy code using AppLogger.info() still works."""
    @staticmethod
    def info(msg): logger.info(msg)
    @staticmethod
    def warning(msg): logger.warning(msg)
    @staticmethod
    def error(msg): logger.error(msg)
    @staticmethod
    def debug(msg): logger.debug(msg)
    @staticmethod
    def get_logger(): return logger


def get_logger(name=None) -> logging.Logger:
    """Return the shared logger instance (name param kept for compatibility)."""
    return logger


__all__ = ["AppLogger", "logger", "get_logger"]
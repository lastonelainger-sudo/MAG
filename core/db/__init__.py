# 📅 VERSION: 3.0.0
#
# จุดเข้าเดียวสำหรับ database layer ทั้งหมด
# ทุก module ควร import จากที่นี่เท่านั้น:
#
#   from core.db import get_master_db
#   from core.db import MasterDB, build_master_db, TagsDatabase

from pathlib import Path
from typing import Optional

from ..logger import logger
from .schema import DDL, SCHEMA_VERSION, VALID_RATINGS, VALID_GENDERS, VALID_MODES
from .builder import build_master_db, needs_rebuild, _normalize_json_to_v2
from .queries import MasterDB
from .compat import TagsDatabase

# ─── Path Resolution ───────────────────────────────────────────────────────────

def _resolve_paths() -> tuple[Path, Path]:
    """
    ค้นหา JSON + DB path จากหลาย location
    Returns: (json_path, db_path)

    Priority:
      1. directory ที่มี master_database.json (ดีที่สุด — JSON + DB ครบ)
      2. directory ที่มี master_database.db และมีข้อมูล (DB-only fallback)
      3. canonical fallback (data/assets/db/)
    """
    import sqlite3 as _sqlite3

    _root = Path(__file__).parent.parent.parent  # workspace root

    _search_dirs = [
        _root / "data" / "assets" / "db",
        _root / "data",
        Path.cwd() / "data" / "assets" / "db",
        Path.cwd() / "data",
    ]

    # [1] ค้นหา directory ที่มี JSON ก่อน (preferred)
    for d in _search_dirs:
        j = d / "master_database.json"
        if j.exists():
            return j, j.parent / "master_database.db"

    # [2] ค้นหา directory ที่มีแค่ DB (ไม่มี JSON) — DB-only mode
    for d in _search_dirs:
        db_candidate = d / "master_database.db"
        if db_candidate.exists():
            try:
                with _sqlite3.connect(str(db_candidate)) as _c:
                    _cnt = _c.execute("SELECT COUNT(*) FROM tags WHERE deprecated=0").fetchone()[0]
                if _cnt > 0:
                    logger.info(f"[DB] 📦 DB-only mode: {db_candidate} ({_cnt} tags)")
                    return d / "master_database.json", db_candidate
            except Exception as _e:
                logger.debug(f"[db.__init__] DB candidate {db_candidate} failed, skipping: {_e}")

    # [3] canonical fallback
    canonical = _root / "data" / "assets" / "db"
    return canonical / "master_database.json", canonical / "master_database.db"


_JSON, _DB = _resolve_paths()

# ─── Singleton ─────────────────────────────────────────────────────────────────

_instance: Optional[MasterDB] = None


def get_master_db() -> MasterDB:
    """
    Get singleton MasterDB instance.

    Auto-builds SQLite จาก JSON ถ้าจำเป็น:
      - DB ไม่มี
      - JSON ใหม่กว่า DB
      - DB ว่างเปล่า
    """
    global _instance
    if _instance is None:
        _instance = MasterDB(_DB, _JSON)
    return _instance


def reset_master_db() -> None:
    """รีเซ็ต singleton (ใช้ใน testing หรือหลัง rebuild)"""
    global _instance
    _instance = None


# ─── Auto-build on import ──────────────────────────────────────────────────────
# ทำครั้งเดียวตอน package โหลด
if _JSON.exists() and needs_rebuild(_JSON, _DB):
    logger.info("[DB] 🔄 Auto-building database from JSON...")
    _ok = build_master_db(_JSON, _DB)
    if not _ok:
        logger.error("[DB] ❌ Auto-build failed")


# ─── Public API ────────────────────────────────────────────────────────────────

__all__ = [
    # Main interface
    "get_master_db",
    "reset_master_db",
    "MasterDB",
    # Build
    "build_master_db",
    "needs_rebuild",
    # Schema
    "DDL",
    "SCHEMA_VERSION",
    "VALID_RATINGS",
    "VALID_GENDERS",
    "VALID_MODES",
    # Legacy
    "TagsDatabase",
    # Internal (for tools)
    "_normalize_json_to_v2",
    "_JSON",
    "_DB",
]

# 📅 VERSION: 3.0.0
#
# หน้าที่: TagsDatabase class สำหรับ backward compatibility
#          ใช้ MasterDB เป็น backend แทนที่จะ query เอง
#
# ⚠️  DO NOT add new features here — ใช้ MasterDB โดยตรงแทน

import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..logger import logger
from .queries import MasterDB
from .builder import _normalize_json_to_v2


class TagsDatabase:
    """
    Legacy database interface — preserved for backward compatibility.

    ใน code ใหม่ให้ใช้ MasterDB โดยตรง (ผ่าน get_master_db())
    Class นี้ยังคงไว้เพื่อ support tags_manager.py และ code เก่าที่ยังไม่ได้ migrate
    """

    # schema detection results
    SCHEMA_FLAT   = "flat"    # tags table ใหม่ (v2)
    SCHEMA_LEGACY = "legacy"  # schema เก่า

    def __init__(
        self,
        db_path: Optional[Path] = None,
        read_only: bool = True,
        _master_db: Optional[MasterDB] = None,
    ):
        # ถ้าส่ง MasterDB มาให้ใช้เลย (injection สำหรับ test)
        if _master_db is not None:
            self._master = _master_db
            self.db_path  = _master_db.db_path
            self._schema  = self.SCHEMA_FLAT
            return

        self.db_path = db_path or self._find_database()
        self._schema = self._detect_schema()

        # สร้าง MasterDB wrapper ถ้าเป็น flat schema
        if self._schema == self.SCHEMA_FLAT:
            # JSON path อยู่ใน folder เดียวกัน
            json_path = self.db_path.parent / "master_database.json"
            self._master = MasterDB(self.db_path, json_path)
        else:
            self._master = None

        logger.info(
            f"[TagsDatabase] 📂 {self.db_path.name} "
            f"(schema={self._schema}, ro={read_only})"
        )

    def _find_database(self) -> Path:
        _here = Path(__file__).parent.parent.parent
        candidates = [
            _here / "data" / "assets" / "db" / "master_database.db",
            _here / "data" / "master_database.db",
        ]
        for p in candidates:
            if p.exists():
                return p
        return candidates[0]  # canonical path (สำหรับ error)

    def _detect_schema(self) -> str:
        if not self.db_path.exists():
            return self.SCHEMA_FLAT
        try:
            conn = sqlite3.connect(str(self.db_path))
            tables = {
                r[0] for r in
                conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            conn.close()
            if "tags" in tables:
                return self.SCHEMA_FLAT
            return self.SCHEMA_LEGACY
        except Exception:
            return self.SCHEMA_FLAT

    def export_as_dict(self) -> Dict[str, Any]:
        """Export database เป็น dict"""
        if self._schema == self.SCHEMA_FLAT:
            return self._export_flat()
        return self._export_legacy()

    def _export_flat(self) -> Dict[str, Any]:
        if self._master:
            # ใช้ MasterDB ได้โดยตรง
            cats = self._master.get_categories()
            result: Dict[str, Any] = {}
            for cat in cats:
                tags = self._master.get_tags(
                    category=cat["name"], include_deprecated=False
                )
                result[cat["name"]] = tags
            return result
        return {}

    def _export_legacy(self) -> Dict[str, Any]:
        """Export จาก legacy schema"""
        if not self.db_path.exists():
            return {}
        try:
            conn = sqlite3.connect(str(self.db_path))
            conn.row_factory = sqlite3.Row
            result: Dict[str, Any] = {}
            rows = conn.execute("SELECT DISTINCT category FROM tags").fetchall()
            for row in rows:
                cat = row["category"]
                tags = conn.execute(
                    "SELECT * FROM tags WHERE category = ?", (cat,)
                ).fetchall()
                result[cat] = [dict(t) for t in tags]
            conn.close()
            return result
        except Exception as e:
            logger.error(f"[TagsDatabase] _export_legacy error: {e}", exc_info=True)
            return {}

    def search_tags(self, query: str, limit: int = 50) -> List[Dict]:
        """ค้นหา tags (delegate ไป MasterDB ถ้ามี)"""
        if self._master:
            return self._master.search_tags(query, limit)
        return self._search_legacy(query, limit)

    def _search_legacy(self, query: str, limit: int) -> List[Dict]:
        if not self.db_path.exists():
            return []
        try:
            conn = sqlite3.connect(str(self.db_path))
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT id, ui AS label_th, '' AS group_name FROM tags "
                "WHERE ui LIKE ? LIMIT ?",
                (f"%{query}%", limit),
            ).fetchall()
            conn.close()
            return [dict(r) for r in rows]
        except Exception as e:
            logger.error(f"[TagsDatabase] _search_legacy error: {e}", exc_info=True)
            return []

    def get_stats(self) -> Dict[str, int]:
        """ดึงสถิติ"""
        if self._master:
            return self._master.get_stats()
        return {"tags_total": 0, "tags_active": 0, "categories": 0, "tokens": 0}

# 🚀 TYPE: MERGED MODULE
# 📑 VERSION: 4.0.0 - Merged from history_db.py + history_manager.py
# 📅 UPDATED: 2026-02-18
# 📌 REPLACES: core/history_db.py + core/history_manager.py

import sqlite3
import json
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any
from contextlib import contextmanager
import logging

logger = logging.getLogger(__name__)

# Import path helper
try:
    from core.paths import get_history_db
    _HAS_AUTO_PATH = True
except ImportError:
    _HAS_AUTO_PATH = False


# ════════════════════════════════════════════════════════════════
# 📊 HistoryDatabase — SQLite backend (เดิมคือ history_db.py)
# ════════════════════════════════════════════════════════════════

class HistoryDatabase:
    """
    📊 SQLite Database สำหรับเก็บประวัติการสร้างภาพ
    Version 4.0: ย้ายมาจาก history_db.py (merged)
    - Write: ~/.comfyui_tags_studio/history/history.db
    - Read: รองรับทั้งเก่า/ใหม่
    """

    def __init__(self, db_path: Optional[str] = None):
        if db_path:
            self.db_path = Path(db_path)
        elif _HAS_AUTO_PATH:
            self.db_path = get_history_db()
            logger.info(f"✅ [HistoryDatabase] Using get_history_db() path")
        else:
            current_file = Path(__file__).resolve()
            project_root = current_file.parents[1]
            self.db_path = project_root / "data" / "history.db"
            logger.warning(f"⚠️ [HistoryDatabase] AutoPath not found, using legacy path")

        logger.debug(f"📂 [HistoryDatabase] DB: {self.db_path}")
        self._ensure_database()
        self._ensure_hash_column()

    @contextmanager
    def _get_connection(self):
        """จัดการ Connection แบบปลอดภัย"""
        if not self.db_path.parent.exists():
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _ensure_database(self):
        """สร้าง Table generation_history ถ้ายังไม่มี"""
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS generation_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    image_path TEXT,
                    positive_prompt TEXT NOT NULL,
                    negative_prompt TEXT,
                    model TEXT,
                    lora_1 TEXT, lora_2 TEXT, lora_3 TEXT,
                    lora_strength_1 REAL, lora_strength_2 REAL, lora_strength_3 REAL,
                    steps INTEGER, cfg REAL,
                    width INTEGER, height INTEGER, seed INTEGER,
                    sampler TEXT, scheduler TEXT,
                    tags TEXT,
                    active_loras TEXT,
                    success BOOLEAN DEFAULT 1,
                    error_message TEXT,
                    settings_hash TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON generation_history(timestamp DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_model ON generation_history(model)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_settings_hash ON generation_history(settings_hash)")
            conn.commit()

    def _ensure_hash_column(self):
        """Migration: เพิ่มคอลัมน์ที่ขาดสำหรับ DB เวอร์ชั่นเก่า"""
        with self._get_connection() as conn:
            for col, type_ in [("settings_hash","TEXT"),("active_loras","TEXT"),("sampler","TEXT"),("scheduler","TEXT")]:
                try:
                    conn.execute(f"ALTER TABLE generation_history ADD COLUMN {col} {type_}")
                except sqlite3.OperationalError:
                    pass
            conn.commit()

    def add_generation(self, data: Dict[str, Any]) -> int:
        """บันทึกข้อมูล (รองรับทั้ง Format เก่าและใหม่)"""
        with self._get_connection() as conn:
            tags_json = json.dumps(data.get('tags', []), ensure_ascii=False)
            loras = data.get('active_loras', [])
            l1, l2, l3 = None, None, None
            s1, s2, s3 = 0.0, 0.0, 0.0
            if isinstance(loras, list):
                if len(loras) > 0: l1, s1 = loras[0].get('name'), loras[0].get('strength')
                if len(loras) > 1: l2, s2 = loras[1].get('name'), loras[1].get('strength')
                if len(loras) > 2: l3, s3 = loras[2].get('name'), loras[2].get('strength')
            active_loras_json = json.dumps(loras, ensure_ascii=False)
            cursor = conn.execute("""
                INSERT INTO generation_history (
                    timestamp, image_path, positive_prompt, negative_prompt,
                    model, lora_1, lora_2, lora_3,
                    lora_strength_1, lora_strength_2, lora_strength_3,
                    steps, cfg, width, height, seed,
                    sampler, scheduler, tags, active_loras,
                    success, error_message, settings_hash
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                data.get('timestamp', datetime.now().isoformat()),
                str(data.get('image_path', '')),
                data.get('positive_prompt', ''),
                data.get('negative_prompt', ''),
                data.get('model', ''),
                l1, l2, l3, s1, s2, s3,
                data.get('steps', 25), data.get('cfg', 7.0),
                data.get('width', 512), data.get('height', 768), data.get('seed', -1),
                data.get('sampler', 'euler_a'), data.get('scheduler', 'normal'),
                tags_json, active_loras_json,
                1 if data.get('success', True) else 0,
                data.get('error_message', ''),
                data.get('settings_hash', '')
            ))
            conn.commit()
            return cursor.lastrowid

    def check_existing_generation(self, settings_hash: str) -> Optional[Dict[str, Any]]:
        """ตรวจสอบว่ามีรูปที่ generate ด้วย settings เดิมในประวัติไหม"""
        if not settings_hash:
            return None
        try:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "SELECT * FROM generation_history WHERE settings_hash = ? AND success = 1 ORDER BY id DESC LIMIT 1",
                    (settings_hash,)
                )
                row = cursor.fetchone()
                if row:
                    record = self._row_to_dict(row)
                    if record.get("image_path") and Path(record["image_path"]).exists():
                        return record
                return None
        except Exception as e:
            logger.error(f"[history] check_existing_generation error: {e}")
            return None

    def get_recent_generations(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM generation_history ORDER BY id DESC LIMIT ?", (limit,)
            )
            return [self._row_to_dict(row) for row in cursor.fetchall()]

    def delete_generation(self, record_id: int) -> bool:
        """ลบข้อมูลและไฟล์รูป"""
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("SELECT image_path FROM generation_history WHERE id = ?", (record_id,))
                row = cursor.fetchone()
                if row and row['image_path']:
                    file_path = Path(row['image_path'])
                    if file_path.exists():
                        try:
                            os.remove(file_path)
                        except Exception as _e:
                            logger.debug(f"[history] os.remove suppressed: {_e}", exc_info=True)
                cursor = conn.execute("DELETE FROM generation_history WHERE id = ?", (record_id,))
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"Delete Error: {e}")
            return False

    def get_statistics(self) -> Dict[str, Any]:
        with self._get_connection() as conn:
            total = conn.execute("SELECT COUNT(*) FROM generation_history").fetchone()[0]
            success = conn.execute("SELECT COUNT(*) FROM generation_history WHERE success = 1").fetchone()[0]
            return {
                "total": total,
                "success": success,
                "failed": total - success,
                "success_rate": round((success / total * 100), 1) if total > 0 else 0
            }

    def _row_to_dict(self, row) -> Dict[str, Any]:
        if row is None:
            return None
        data = dict(row)
        for field in ['tags', 'active_loras']:
            if data.get(field):
                try:
                    data[field] = json.loads(data[field])
                except Exception as _e:
                    logger.debug(f"[history] json.loads field={field!r} suppressed: {_e}")
                    data[field] = []
            else:
                data[field] = []
        if not data['active_loras']:
            reconstructed = []
            if data.get('lora_1'):
                reconstructed.append({'name': data['lora_1'], 'strength': data.get('lora_strength_1', 1.0)})
            if data.get('lora_2'):
                reconstructed.append({'name': data['lora_2'], 'strength': data.get('lora_strength_2', 1.0)})
            if reconstructed:
                data['active_loras'] = reconstructed
        return data


# ════════════════════════════════════════════════════════════════
# 📁 HistoryManager — JSON log backend (เดิมคือ history_manager.py)
# ════════════════════════════════════════════════════════════════

class HistoryManager:
    """JSON-based history log สำหรับ file/action tracking"""
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(HistoryManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        try:
            current_file = Path(__file__).resolve()
            project_root = current_file.parents[1]
            if not (project_root / "data").exists():
                project_root = Path(os.path.expanduser("~")) / "Documents" / "AI_Studio_Workspace"
        except Exception as e:
            logger.error(f"⚠️ [HistoryManager] Path detection failed: {e}")
            project_root = Path(os.path.expanduser("~")) / "Documents" / "AI_Studio_Workspace"

        self.history_dir = project_root / "history"
        self.history_dir.mkdir(parents=True, exist_ok=True)
        self.history_file = self.history_dir / "history_log.json"
        self.entries = self._load_history()
        logger.info(f"✅ [HistoryManager] History dir: {self.history_dir}")
        self._initialized = True

    def _load_history(self) -> List[Dict]:
        if self.history_file.exists():
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return sorted(data, key=lambda x: x.get('timestamp', ''), reverse=True)
            except (json.JSONDecodeError, IOError) as e:
                logger.error(f"⚠️ [HistoryManager] Failed to load history: {e}")
                return []
        return []

    def _save_history(self):
        try:
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self.entries, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"❌ [HistoryManager] Save Error: {e}")

    def get_entries(self, limit: int = 50) -> List[Dict]:
        return self.entries[:limit]

    def add_entry(self, image_name: str, action_type: str, file_path: str, params: Dict[str, Any]):
        new_entry = {
            "id": datetime.now().strftime("%Y%m%d_%H%M%S_%f"),
            "timestamp": datetime.now().isoformat(),
            "image_name": str(image_name),
            "action": action_type,
            "file_path": str(file_path),
            "params": params
        }
        self.entries.insert(0, new_entry)
        if len(self.entries) > 1000:
            self.entries = self.entries[:1000]
        self._save_history()

    def clear_history(self):
        self.entries = []
        self._save_history()

    def delete_entry(self, entry_id: str):
        self.entries = [e for e in self.entries if e.get('id') != entry_id]
        self._save_history()


# ════════════════════════════════════════════════════════════════
# Helper functions
# ════════════════════════════════════════════════════════════════

def get_history_manager() -> HistoryManager:
    return HistoryManager()


_history_db_instance: Optional[HistoryDatabase] = None

def get_history_database(db_path: Optional[str] = None) -> HistoryDatabase:
    """Singleton HistoryDatabase"""
    global _history_db_instance
    if _history_db_instance is None:
        _history_db_instance = HistoryDatabase(db_path)
    return _history_db_instance

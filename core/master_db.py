# core/master_db.py — re-exports from core.db
# ไม่มี logic ที่นี่ — ทุกอย่างอยู่ใน core/db/
from core.db import (
    get_master_db,
    MasterDB,
    build_master_db,
    TagsDatabase,
    SCHEMA_VERSION,
)
# ลบ alias ซ้ำออก — TagsDatabase ถูก import จาก core.db แล้วข้างบน
# from core.db.queries import MasterDB as TagsDatabase  ← ลบออก (ทับซ้อนกัน)

__all__ = ["get_master_db", "MasterDB", "build_master_db", "TagsDatabase", "SCHEMA_VERSION"]

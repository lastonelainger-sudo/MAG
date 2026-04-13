# 📅 VERSION: 3.0.0
#
# หน้าที่:
#   - _normalize_json_to_v2()  → ทำให้ JSON format สม่ำเสมอ (flat หรือ v2)
#   - build_master_db()        → แปลง JSON → SQLite

import json
import sqlite3
from pathlib import Path
from typing import Optional

from ..logger import logger
from .schema import DDL, TOKEN_PRIMARY_WEIGHT, TOKEN_WEIGHT_STEP, TOKEN_MIN_WEIGHT


# ─── JSON Normalizer ──────────────────────────────────────────────────────────

def _normalize_json_to_v2(data: dict) -> Optional[dict]:
    """
    Normalize JSON ให้อยู่ในรูปแบบ v2 เสมอ

    รองรับ 2 format:
      - v2 hierarchical: {"categories": {"cat_name": {"subcategories": {...}}}}
      - flat (legacy):   {"cat_name": [list of tag dicts]}

    Returns:
        dict ที่มี "categories" key, หรือ None ถ้าไม่รู้จัก format
    """
    # v2 format — ส่งกลับตรงๆ
    if "categories" in data:
        return data

    # ตรวจว่าเป็น flat format หรือไม่
    first_vals = [v for v in list(data.values())[:3] if isinstance(v, list)]
    if not first_vals:
        return None

    # แปลง flat → v2
    categories: dict = {}
    for cat_name, tags in data.items():
        if not isinstance(tags, list):
            continue
        subcats: dict[str, list] = {}
        for tag in tags:
            if not isinstance(tag, dict):
                continue
            sc = tag.get("subcategory", "general")
            subcats.setdefault(sc, []).append(tag)

        ratings = {t.get("rating", "sfw").lower() for t in tags if isinstance(t, dict)}
        cat_rating = "mixed" if len(ratings) > 1 else (ratings.pop() if ratings else "sfw")

        categories[cat_name] = {
            "description": "",
            "rating": cat_rating,
            "subcategories": subcats,
        }

    logger.info(f"[DB/Builder] 🔄 แปลง flat JSON → v2: {len(categories)} categories")
    return {"categories": categories}


# ─── Builder ──────────────────────────────────────────────────────────────────

def build_master_db(json_path: Path, db_path: Path) -> bool:
    """
    อ่าน master_database.json แล้วสร้าง/อัพเดต SQLite database

    Args:
        json_path: path ของ JSON source
        db_path:   path ของ SQLite output

    Returns:
        True ถ้าสำเร็จ
    """
    try:
        if not json_path.exists():
            logger.error(f"[DB/Builder] ❌ ไม่พบ {json_path}")
            return False

        with open(json_path, encoding="utf-8") as f:
            raw = json.load(f)

        data = _normalize_json_to_v2(raw)
        if data is None:
            logger.error("[DB/Builder] ❌ JSON format ไม่รู้จัก — ไม่มี 'categories' key")
            return False

        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path))
        cur  = conn.cursor()

        # สร้าง schema
        cur.executescript(DDL)

        # ล้างข้อมูลเก่าก่อน rebuild
        cur.execute("DELETE FROM tags")
        cur.execute("DELETE FROM categories")
        cur.execute("DELETE FROM tag_tokens")

        # Insert categories
        cat_rows = []
        for cat_name, cat_data in data["categories"].items():
            cat_rows.append((
                cat_name,
                cat_data.get("description", ""),
                cat_data.get("rating", "mixed"),
            ))

        cur.executemany(
            "INSERT OR REPLACE INTO categories (name, description, rating) VALUES (?, ?, ?)",
            cat_rows,
        )

        # Insert tags
        tag_rows = []
        for cat_name, cat_data in data["categories"].items():
            for subcat_name, items in cat_data.get("subcategories", {}).items():
                if not isinstance(items, list):
                    continue
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    tag_rows.append((
                        item.get("id", ""),
                        item.get("ui", ""),
                        item.get("prompt", ""),
                        cat_name,
                        subcat_name,
                        item.get("rating", "sfw").lower(),
                        item.get("gender", "all").lower(),
                        item.get("mode", "all").lower(),
                        1 if item.get("deprecated") else 0,
                        item.get("conflict_group") or None,
                    ))

        cur.executemany(
            "INSERT OR REPLACE INTO tags "
            "(id, ui, prompt, category, subcategory, rating, gender, mode, deprecated, conflict_group) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            tag_rows,
        )

        # Build tag_tokens
        token_rows = []
        for tag_id, _, prompt, *_ in tag_rows:
            if not tag_id:
                continue
            tokens = [t.strip() for t in prompt.split(",") if t.strip()]
            for i, tok in enumerate(tokens):
                w = max(TOKEN_MIN_WEIGHT, round(TOKEN_PRIMARY_WEIGHT - i * TOKEN_WEIGHT_STEP, 2))
                token_rows.append((tag_id, tok, i, w))

        cur.executemany(
            "INSERT INTO tag_tokens (tag_id, token, token_order, weight) VALUES (?, ?, ?, ?)",
            token_rows,
        )

        conn.commit()
        conn.close()

        logger.info(
            f"[DB/Builder] ✅ Built {db_path.name}: "
            f"{len(cat_rows)} categories, {len(tag_rows):,} tags, {len(token_rows):,} tokens"
        )
        return True

    except Exception as e:
        logger.error(f"[DB/Builder] ❌ build error: {e}", exc_info=True)
        return False


def needs_rebuild(json_path: Path, db_path: Path) -> bool:
    """
    ตรวจสอบว่าต้อง rebuild หรือไม่

    Returns True ถ้า:
      - DB ไม่มี
      - JSON ใหม่กว่า DB
      - DB ว่างเปล่า
    """
    if not json_path.exists():
        return False  # ไม่มี source → ไม่ rebuild
    if not db_path.exists():
        return True
    if db_path.stat().st_mtime < json_path.stat().st_mtime:
        return True
    try:
        conn = sqlite3.connect(str(db_path))
        count = conn.execute("SELECT COUNT(*) FROM tags WHERE deprecated=0").fetchone()[0]
        conn.close()
        return count == 0
    except Exception:
        return True

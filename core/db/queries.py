# 📅 VERSION: 3.0.0
#
# หน้าที่: MasterDB class — interface หลักสำหรับ query tags
# ทุกหน้า/module ควรใช้ get_master_db() จาก __init__.py

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..logger import logger
from .builder import _normalize_json_to_v2


# ─── MasterDB ─────────────────────────────────────────────────────────────────

class MasterDB:
    """
    Unified interface สำหรับ query tags จาก master database

    ใช้งาน:
        db = get_master_db()
        cats = db.get_categories()
        tags = db.get_tags(category="pose", gender="female", mode="solo")
    """

    def __init__(self, db_path: Path, json_path: Path):
        self.db_path   = db_path
        self.json_path = json_path

        self.use_sqlite = self._validate_sqlite()
        self._json_data: Optional[Dict]   = None
        self._categories_cache: Optional[List[Dict]] = None
        # in-memory cache สำหรับ get_tag_by_id
        # tag_id → dict หรือ None (sentinel เพื่อไม่ query ซ้ำสำหรับ id ที่ไม่มีใน DB)
        self._id_cache: Dict[str, Optional[Dict[str, Any]]] = {}

        if not self.use_sqlite:
            logger.warning("[MasterDB] ⚠️  SQLite ไม่พร้อม — ใช้ JSON fallback")
            self._load_json()

    # ─── Connection Helper ─────────────────────────────────────────────────────

    @contextmanager
    def _conn(self):
        """Context manager ที่ปิด connection อัตโนมัติ"""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    # ─── Validation ────────────────────────────────────────────────────────────

    def _validate_sqlite(self) -> bool:
        """ตรวจสอบว่า SQLite DB มีอยู่และมีข้อมูลจริง"""
        if not self.db_path.exists():
            return False
        try:
            with sqlite3.connect(str(self.db_path)) as conn:
                count = conn.execute(
                    "SELECT COUNT(*) FROM tags WHERE deprecated = 0"
                ).fetchone()[0]
            if count == 0:
                logger.warning("[MasterDB] ⚠️  DB ว่างเปล่า (0 tags) — fallback JSON")
                return False
            logger.info(f"[MasterDB] ✅ SQLite OK: {count:,} tags")
            return True
        except Exception as e:
            logger.error(f"[MasterDB] ⚠️  SQLite error: {e} — fallback JSON")
            return False

    def _load_json(self) -> None:
        """โหลด JSON data สำหรับ fallback mode"""
        if not self.json_path.exists():
            logger.error(f"[MasterDB] ❌ ไม่พบ {self.json_path}")
            self._json_data = {"categories": {}}
            return
        try:
            import json
            with open(self.json_path, encoding="utf-8") as f:
                raw = json.load(f)
            normalized = _normalize_json_to_v2(raw)
            self._json_data = normalized or {"categories": {}}
        except Exception as e:
            logger.error(f"[MasterDB] ❌ JSON load error: {e}", exc_info=True)
            self._json_data = {"categories": {}}

    # ─── Public Query Methods ──────────────────────────────────────────────────

    def get_categories(self) -> List[Dict[str, Any]]:
        """
        ดึง categories ทั้งหมด พร้อมจำนวน tags

        Returns:
            [{"name": str, "description": str, "rating": str, "tag_count": int}, ...]
        """
        if self._categories_cache:
            return self._categories_cache

        if self.use_sqlite:
            try:
                with self._conn() as conn:
                    rows = conn.execute("""
                        SELECT c.name, c.description, c.rating,
                               COUNT(t.id) as tag_count
                        FROM categories c
                        LEFT JOIN tags t ON c.name = t.category AND t.deprecated = 0
                        GROUP BY c.name
                        ORDER BY c.name
                    """).fetchall()
                result = [dict(r) for r in rows]
            except Exception as e:
                logger.error(f"[MasterDB] get_categories error: {e}", exc_info=True)
                result = []
        else:
            result = []
            for cat_name, cat_data in self._json_data.get("categories", {}).items():
                count = sum(
                    len(items)
                    for items in cat_data.get("subcategories", {}).values()
                )
                result.append({
                    "name": cat_name,
                    "description": cat_data.get("description", ""),
                    "rating": cat_data.get("rating", "mixed"),
                    "tag_count": count,
                })
            result.sort(key=lambda x: x["name"])

        self._categories_cache = result
        return result

    def get_subcategories(self, category: str) -> List[Dict[str, Any]]:
        """
        ดึง subcategories ของ category ที่ระบุ

        Returns:
            [{"name": str, "count": int}, ...]
        """
        if self.use_sqlite:
            try:
                with self._conn() as conn:
                    rows = conn.execute("""
                        SELECT subcategory as name, COUNT(*) as count
                        FROM tags
                        WHERE category = ? AND deprecated = 0
                        GROUP BY subcategory
                        ORDER BY subcategory
                    """, (category,)).fetchall()
                return [dict(r) for r in rows]
            except Exception as e:
                logger.error(f"[MasterDB] get_subcategories error: {e}", exc_info=True)
                return []
        else:
            cat_data = self._json_data.get("categories", {}).get(category, {})
            return [
                {"name": name, "count": len(items)}
                for name, items in cat_data.get("subcategories", {}).items()
            ]

    def get_tags(
        self,
        category: Optional[str] = None,
        subcategory: Optional[str] = None,
        rating: Optional[str] = None,
        gender: Optional[str] = None,
        mode: Optional[str] = None,
        search: Optional[str] = None,
        include_deprecated: bool = False,
        limit: Optional[int] = None,
        dedup_by_prompt: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Query tags พร้อม filters หลายชั้น

        Args:
            category:          กรอง category
            subcategory:       กรอง subcategory
            rating:            'sfw' | 'nsfw' | 'mixed'
            gender:            'all' | 'female' | 'male' | 'futa'
            mode:              'solo' | 'couple' | 'group' | 'all'
                               (cumulative: couple เห็น solo+couple, group เห็นทุกอย่าง)
            search:            text search ใน ui/prompt/id
            include_deprecated: รวม tags ที่ deprecated ด้วย
            limit:             จำกัดจำนวน
            dedup_by_prompt:   ถ้า True → dedup tags ที่ prompt เหมือนกัน
                               เก็บ 1 ตัวต่อ prompt (all > female > male > futa)
        """
        if self.use_sqlite:
            tags = self._get_tags_sqlite(
                category, subcategory, rating, gender, mode,
                search, include_deprecated, limit,
            )
        else:
            tags = self._get_tags_json(
                category, subcategory, rating, gender, mode,
                search, include_deprecated, limit,
            )

        if dedup_by_prompt:
            _GENDER_RANK = {"all": 0, "female": 1, "male": 2, "futa": 3}
            seen: dict[str, Dict] = {}
            for tag in tags:
                p = tag.get("prompt", "")
                if not p:
                    continue
                if p not in seen:
                    seen[p] = tag
                else:
                    cur_rank = _GENDER_RANK.get(seen[p].get("gender", "all"), 99)
                    new_rank = _GENDER_RANK.get(tag.get("gender", "all"), 99)
                    if new_rank < cur_rank:
                        seen[p] = tag
            tags = list(seen.values())

        return tags

    # ─── SQLite Internals ──────────────────────────────────────────────────────

    def _get_tags_sqlite(
        self,
        category, subcategory, rating, gender, mode,
        search, include_deprecated, limit,
    ) -> List[Dict[str, Any]]:
        where: list[str] = []
        params: list     = []

        if category:
            where.append("category = ?")
            params.append(category)
        if subcategory:
            where.append("subcategory = ?")
            params.append(subcategory)
        if rating:
            where.append("rating = ?")
            params.append(rating.lower())
        if gender:
            where.append("(gender = ? OR gender = 'all')")
            params.append(gender.lower())
        if mode:
            m = mode.lower()
            if m == "solo":
                where.append("(mode = 'solo' OR mode = 'all')")
            elif m == "couple":
                where.append("(mode IN ('solo', 'couple', 'all'))")
            elif m == "group":
                where.append("(mode IN ('solo', 'couple', 'group', 'all'))")
            else:
                where.append("(mode = ? OR mode = 'all')")
                params.append(m)
        if not include_deprecated:
            where.append("deprecated = 0")
        if search:
            where.append("(ui LIKE ? OR prompt LIKE ? OR id LIKE ?)")
            p = f"%{search}%"
            params.extend([p, p, p])

        where_sql = " AND ".join(where) if where else "1=1"
        sql = (
            f"SELECT id, ui, prompt, category, subcategory, "
            f"rating, gender, mode, deprecated, conflict_group "
            f"FROM tags WHERE {where_sql} "
            f"ORDER BY category, subcategory, id"
        )
        if limit:
            sql += f" LIMIT {int(limit)}"

        try:
            with self._conn() as conn:
                rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
        except Exception as e:
            logger.error(f"[MasterDB] _get_tags_sqlite error: {e}", exc_info=True)
            return []

    # ─── JSON Fallback Internals ───────────────────────────────────────────────

    def _get_tags_json(
        self,
        category, subcategory, rating, gender, mode,
        search, include_deprecated, limit,
    ) -> List[Dict[str, Any]]:
        if not self._json_data:
            return []

        results: list[Dict] = []
        categories = self._json_data.get("categories", {})
        cat_dict = {category: categories[category]} if category else categories

        for cat_name, cat_data in cat_dict.items():
            subcats = cat_data.get("subcategories", {})
            subcat_dict = {subcategory: subcats[subcategory]} if subcategory else subcats

            for subcat_name, items in subcat_dict.items():
                for item in items:
                    if not include_deprecated and item.get("deprecated"):
                        continue
                    if rating and item.get("rating", "sfw").lower() != rating.lower():
                        continue
                    if gender:
                        ig = item.get("gender", "all").lower()
                        if ig != gender.lower() and ig != "all":
                            continue
                    if mode:
                        im = item.get("mode", "all").lower()
                        m  = mode.lower()
                        if im != "all":
                            if m == "solo"   and im != "solo":
                                continue
                            elif m == "couple" and im not in ("solo", "couple"):
                                continue
                            elif m == "group"  and im not in ("solo", "couple", "group"):
                                continue
                    if search:
                        s = search.lower()
                        haystack = (
                            item.get("ui", "").lower()
                            + item.get("prompt", "").lower()
                            + item.get("id", "").lower()
                        )
                        if s not in haystack:
                            continue

                    result_item = dict(item)
                    result_item["category"]   = cat_name
                    result_item["subcategory"] = subcat_name
                    results.append(result_item)

        if limit:
            results = results[:limit]
        return results

    # ─── Lookup Methods ────────────────────────────────────────────────────────

    def get_tag_by_id(self, tag_id: str) -> Optional[Dict[str, Any]]:
        """ค้นหา tag จาก ID (cached — ป้องกัน N+1 DB connections)"""
        # ตรวจ cache ก่อน — sentinel None หมายถึง "เคยหาแล้วไม่เจอ"
        _MISSING = object.__new__(object)  # unique sentinel per call
        cached = self._id_cache.get(tag_id, _MISSING)
        if cached is not _MISSING:
            return cached  # type: ignore[return-value]

        if self.use_sqlite:
            try:
                with self._conn() as conn:
                    row = conn.execute(
                        "SELECT * FROM tags WHERE id = ?", (tag_id,)
                    ).fetchone()
                result = dict(row) if row else None
            except Exception as e:
                logger.error(f"[MasterDB] get_tag_by_id error: {e}", exc_info=True)
                result = None
        else:
            tags = self.get_tags(search=tag_id)
            result = tags[0] if tags and tags[0]["id"] == tag_id else None

        self._id_cache[tag_id] = result
        return result

    def get_category_info(self, category: str) -> Optional[Dict[str, Any]]:
        """ดึงข้อมูล category"""
        if self.use_sqlite:
            try:
                with self._conn() as conn:
                    row = conn.execute(
                        "SELECT name, description, rating FROM categories WHERE name = ?",
                        (category,),
                    ).fetchone()
                return dict(row) if row else None
            except Exception as e:
                logger.error(f"[MasterDB] get_category_info error: {e}", exc_info=True)
                return None
        else:
            cat_data = self._json_data.get("categories", {}).get(category)
            if not cat_data:
                return None
            return {
                "name": category,
                "description": cat_data.get("description", ""),
                "rating": cat_data.get("rating", "mixed"),
            }

    # ─── Token Methods (v2) ────────────────────────────────────────────────────

    def search_by_token(
        self,
        token: str,
        rating: Optional[str] = None,
        gender: Optional[str] = None,
        mode: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        ค้นหา tags ผ่าน tag_tokens table (เร็วกว่า LIKE บน prompt)
        รองรับ exact match บน primary token หรือ aliases
        """
        if not self.use_sqlite:
            return self.get_tags(
                search=token, rating=rating, gender=gender, mode=mode, limit=limit
            )

        where_tags = ["t.deprecated = 0"]
        params: list = [token.lower()]

        if rating:
            where_tags.append("t.rating = ?")
            params.append(rating.lower())
        if gender:
            where_tags.append("(t.gender = ? OR t.gender = 'all')")
            params.append(gender.lower())
        if mode:
            m = mode.lower()
            if m == "solo":
                where_tags.append("(t.mode = 'solo' OR t.mode = 'all')")
            elif m == "couple":
                where_tags.append("(t.mode IN ('solo', 'couple', 'all'))")
            elif m == "group":
                where_tags.append("(t.mode IN ('solo', 'couple', 'group', 'all'))")
            else:
                where_tags.append("(t.mode = ? OR t.mode = 'all')")
                params.append(m)

        where_sql = " AND ".join(where_tags)
        params.append(limit)

        try:
            with self._conn() as conn:
                rows = conn.execute(f"""
                    SELECT DISTINCT
                        t.id, t.ui, t.prompt, t.category, t.subcategory,
                        t.rating, t.gender, t.mode, t.deprecated,
                        tt.token_order, tt.weight
                    FROM tag_tokens tt
                    JOIN tags t ON tt.tag_id = t.id
                    WHERE LOWER(tt.token) = ?
                      AND {where_sql}
                    ORDER BY tt.token_order ASC, t.id
                    LIMIT ?
                """, params).fetchall()
            return [dict(r) for r in rows]
        except Exception as e:
            logger.error(f"[MasterDB] search_by_token error: {e}", exc_info=True)
            return []

    def get_tag_tokens(self, tag_id: str) -> List[Dict[str, Any]]:
        """
        ดึง tokens ทั้งหมดของ tag เรียงตาม order

        Returns:
            [{"token": str, "token_order": int, "weight": float}, ...]
        """
        if not self.use_sqlite:
            tag = self.get_tag_by_id(tag_id)
            if not tag:
                return []
            tokens = [t.strip() for t in tag["prompt"].split(",") if t.strip()]
            return [
                {"token": t, "token_order": i, "weight": max(0.5, round(1.0 - i * 0.1, 2))}
                for i, t in enumerate(tokens)
            ]
        try:
            with self._conn() as conn:
                rows = conn.execute("""
                    SELECT token, token_order, weight
                    FROM tag_tokens
                    WHERE tag_id = ?
                    ORDER BY token_order
                """, (tag_id,)).fetchall()
            return [dict(r) for r in rows]
        except Exception as e:
            logger.error(f"[MasterDB] get_tag_tokens error: {e}", exc_info=True)
            return []

    # ─── Prompt Builder ────────────────────────────────────────────────────────

    def build_prompt_from_ids(
        self,
        tag_ids: List[str],
        use_weight: bool = False,
        weight_threshold: float = 0.0,
    ) -> str:
        """
        สร้าง prompt string จาก list ของ tag IDs

        Args:
            tag_ids:          list ของ tag ID
            use_weight:       True = ตัด tokens ที่ weight < threshold
            weight_threshold: minimum weight ที่จะรวม

        Returns:
            prompt string คั่นด้วย ", "
        """
        if not self.use_sqlite or not use_weight:
            # fast path
            seen: set[str] = set()
            result: list[str] = []
            for tid in tag_ids:
                tag = self.get_tag_by_id(tid)
                if not tag:
                    continue
                for tok in tag["prompt"].split(","):
                    t = tok.strip()
                    if t and t.lower() not in seen:
                        seen.add(t.lower())
                        result.append(t)
            return ", ".join(result)

        # weight path
        seen_w: set[str] = set()
        result_w: list[str] = []
        try:
            with self._conn() as conn:
                for tid in tag_ids:
                    rows = conn.execute("""
                        SELECT token, weight
                        FROM tag_tokens
                        WHERE tag_id = ? AND weight >= ?
                        ORDER BY token_order
                    """, (tid, weight_threshold)).fetchall()
                    for row in rows:
                        t = row["token"].strip()
                        if t and t.lower() not in seen_w:
                            seen_w.add(t.lower())
                            result_w.append(t)
        except Exception as e:
            logger.error(f"[MasterDB] build_prompt_from_ids error: {e}", exc_info=True)
        return ", ".join(result_w)

    # ─── Search (UI-friendly) ──────────────────────────────────────────────────

    def search_tags(self, query: str, limit: int = 50) -> List[Dict]:
        """
        ค้นหา tags แบบ full-text (ui, prompt, id, tokens)

        Returns:
            [{"id", "label_th", "group_name", "category", "prompt"}, ...]
        """
        if self.use_sqlite:
            try:
                with self._conn() as conn:
                    rows = conn.execute("""
                        SELECT t.id,
                               t.ui       AS label_th,
                               t.category AS group_name,
                               t.category AS category,
                               t.prompt   AS prompt
                        FROM tags t
                        WHERE t.deprecated = 0
                          AND (
                              t.ui LIKE ?
                              OR t.prompt LIKE ?
                              OR t.id IN (
                                  SELECT DISTINCT tag_id
                                  FROM tag_tokens
                                  WHERE token LIKE ?
                              )
                          )
                        LIMIT ?
                    """, (f"%{query}%", f"%{query}%", f"%{query}%", limit)).fetchall()
                return [dict(r) for r in rows]
            except Exception as e:
                logger.error(f"[MasterDB] search_tags error: {e}", exc_info=True)
                return []
        else:
            results: list[Dict] = []
            q = query.lower()
            for cat_name, cat_data in self._json_data.get("categories", {}).items():
                for subcat_name, items in cat_data.get("subcategories", {}).items():
                    for item in items:
                        ui     = item.get("ui", "").lower()
                        prompt = item.get("prompt", "").lower()
                        tag_id = item.get("id", "").lower()
                        if q in ui or q in prompt or q in tag_id:
                            results.append({
                                "id":         item.get("id", ""),
                                "label_th":   item.get("ui", ""),
                                "group_name": subcat_name,
                                "category":   cat_name,
                                "prompt":     item.get("prompt", ""),
                            })
                        if len(results) >= limit:
                            return results
            return results

    # ─── Misc ──────────────────────────────────────────────────────────────────

    def invalidate_cache(self) -> None:
        """ล้าง in-memory cache (เรียกหลัง rebuild)"""
        self._categories_cache = None
        self._id_cache = {}  # ล้าง tag id cache ด้วย

    def rebuild(self) -> bool:
        """Rebuild database from JSON — [v6] JSON ถูกลบแล้ว, method นี้ disabled"""
        if not self.json_path.exists():
            logger.warning("[MasterDB] ⚠️  ไม่พบ master_database.json — rebuild ไม่ได้ (ลบไปแล้ว)")
            return False
        from .builder import build_master_db
        ok = build_master_db(self.json_path, self.db_path)
        if ok:
            self.use_sqlite = self._validate_sqlite()
            self.invalidate_cache()
        return ok

    def get_stats(self) -> Dict[str, int]:
        """ดึงสถิติ database"""
        if self.use_sqlite:
            try:
                with self._conn() as conn:
                    tags_total = conn.execute(
                        "SELECT COUNT(*) FROM tags"
                    ).fetchone()[0]
                    tags_active = conn.execute(
                        "SELECT COUNT(*) FROM tags WHERE deprecated=0"
                    ).fetchone()[0]
                    cats = conn.execute(
                        "SELECT COUNT(*) FROM categories"
                    ).fetchone()[0]
                    tokens = conn.execute(
                        "SELECT COUNT(*) FROM tag_tokens"
                    ).fetchone()[0]
                return {
                    "tags_total": tags_total,
                    "tags_active": tags_active,
                    "categories": cats,
                    "tokens": tokens,
                }
            except Exception as e:
                logger.error(f"[MasterDB] get_stats error: {e}", exc_info=True)
        return {"tags_total": 0, "tags_active": 0, "categories": 0, "tokens": 0}

# หน้าที่: Toggle logic, Conflict detection, Single-select groups
# ที่มา: 01_Tags.py (extracted for size management)
from __future__ import annotations
import sqlite3
from pathlib import Path
import streamlit as st
from core.master_db import get_master_db


# ── Helpers (session state wrappers) ─────────────────────────────────
def _tags(i: int) -> list:
    return list(st.session_state.get(f"c{i}_tags", []))

def _set_tags(i: int, ids: list) -> None:
    st.session_state[f"c{i}_tags"] = ids


# ── Conflict group lookup (cached) ───────────────────────────────────
@st.cache_data(ttl=3600)
def _get_conflict_map() -> dict[str, str]:
    """tag_id → conflict_group_name, from SQLite conflict_group column"""
    try:
        db_file = Path("data/assets/db/master_database.db")
        if not db_file.exists():
            return {}
        conn = sqlite3.connect(str(db_file))
        cur  = conn.cursor()
        cur.execute("SELECT id, conflict_group FROM tags WHERE conflict_group IS NOT NULL")
        result = {row[0]: row[1] for row in cur.fetchall()}
        conn.close()
        return result
    except Exception:
        return {}


# ── Single-select groups (auto-deselect เมื่อกด tag ใหม่ใน group เดียวกัน) ──
_SINGLE_SELECT_GROUPS: frozenset[str] = frozenset({
    # ── รูปร่าง / ขนาด (Body)
    "body_build",           # รูปร่าง ผอม/อวบ (38 tags)
    "body_size_breast",     # ขนาดหน้าอก (9 tags)
    "body_size_butt",       # ขนาดก้น (11 tags)
    # ── ตัวละคร (Character)
    "character_age",        # อายุ (9 tags) — 1 ต่อตัวละคร
    "ethnicity",            # สัญชาติ (7 tags)
    # ── ผม & ตา (Hair & Eyes)
    "hair_color",           # สีผม (20 tags) — 1 สีต่อตัวละคร
    "eye_color",            # สีตา (16 tags) — 1 สีต่อตัวละคร
    # ── ท่าทาง (Poses)
    "general_pose",         # ท่าทั่วไป (34 tags)
    "couple_pose",          # ท่าคู่ (7 tags)
    "group_pose",           # ท่ากลุ่ม (6 tags)
    # ── ท่า 18+ (Sex)
    "sex_position",         # ท่าเซ็กส์ทุกประเภท (25 tags)
    "oral_type",            # ประเภทปาก (5 tags)
    # ── Solo actions (เลือกได้ 1 ต่อ gender)
    "solo_action_female",   # solo หญิง (4 tags)
    "solo_action_male",     # solo ชาย (15 tags)
    "solo_action_futa",     # solo futa (8 tags)
    "solo_explicit",        # solo 18+ (10 tags)
    # ── Group / Couple
    "group_type",           # รูปแบบกลุ่ม (18 tags)
    "couple_special",       # สถานการณ์คู่พิเศษ (5 tags)
    "couple_vibe",          # บรรยากาศคู่ (2 tags)
    "date_vibe",            # บรรยากาศเดท (1 tag)
    # ── Foreplay
    "foreplay_zone",        # โซน foreplay (32 tags)
    # ── สภาพร่างกาย (Physical state)
    "physical_state",       # สภาพร่างกาย (7 tags)
    # ── Roleplay
    "roleplay_scenario",    # บทบาทสมมุติ (4 tags)
    # ── กล้อง (Camera)
    "camera_composition",   # องค์ประกอบภาพ (8 tags)
    "camera_focus",         # จุดโฟกัส (6 tags)
    # ── เสื้อผ้า (Clothing state)
    "clothing_state",       # สถานะเสื้อผ้า/เปลือย (17 tags)
})


def _toggle(i: int, tag_id: str) -> None:
    """Toggle tag — auto-deselect ใน group เดียวกัน + sibling gender variants (dedup fix)"""
    db = get_master_db()
    lst   = list(st.session_state.get(f"c{i}_tags", []))
    _user = set(st.session_state.get(f"c{i}_user_tags", set()))

    # ตรวจ sibling IDs (same prompt, different gender)
    _this_tag_obj = db.get_tag_by_id(tag_id)
    _this_prompt  = (_this_tag_obj or {}).get("prompt", "")
    _sibling_ids: list[str] = []
    if _this_prompt:
        for _existing in lst:
            if _existing != tag_id:
                _ex_tag = db.get_tag_by_id(_existing)
                if _ex_tag and _ex_tag.get("prompt", "") == _this_prompt:
                    _sibling_ids.append(_existing)

    _effective_selected = (tag_id in lst) or bool(_sibling_ids)

    if _effective_selected:
        _to_remove = {tag_id} | set(_sibling_ids)
        lst   = [t for t in lst if t not in _to_remove]
        _user = _user - _to_remove
        cw = st.session_state.get("conflict_warnings", set())
        st.session_state["conflict_warnings"] = cw - _to_remove
    else:
        _user.add(tag_id)
        cmap = _get_conflict_map()
        my_group = cmap.get(tag_id)

        if my_group and my_group in _SINGLE_SELECT_GROUPS:
            lst = [t for t in lst if cmap.get(t) != my_group]

        lst.append(tag_id)

        _warn = set()
        my_group_check = cmap.get(tag_id)
        if my_group_check and my_group_check not in _SINGLE_SELECT_GROUPS:
            for existing_id in lst:
                if existing_id != tag_id and cmap.get(existing_id) == my_group_check:
                    _warn.add(tag_id)
                    _warn.add(existing_id)
        st.session_state["conflict_warnings"] = (
            st.session_state.get("conflict_warnings", set()) | _warn
        )

    _set_tags(i, lst)
    st.session_state[f"c{i}_user_tags"] = _user


def _do_auto_fix_conflicts(i: int) -> int:
    """
    ลบ tags ที่ขัดแย้งออกอัตโนมัติ (keep_last strategy)
    Returns: จำนวน tags ที่ถูกลบ
    """
    lst  = list(st.session_state.get(f"c{i}_tags", []))
    cmap = _get_conflict_map()

    groups: dict[str, list[str]] = {}
    for tid in lst:
        g = cmap.get(tid)
        if g and g in _SINGLE_SELECT_GROUPS:
            groups.setdefault(g, []).append(tid)

    to_remove: set[str] = set()
    for g, tids in groups.items():
        if len(tids) > 1:
            to_remove.update(tids[:-1])  # keep_last

    if to_remove:
        _set_tags(i, [t for t in lst if t not in to_remove])
        cw = st.session_state.get("conflict_warnings", set())
        st.session_state["conflict_warnings"] = cw - to_remove
        _user = set(st.session_state.get(f"c{i}_user_tags", set()))
        st.session_state[f"c{i}_user_tags"] = _user - to_remove

    return len(to_remove)


def _total_all() -> int:
    return sum(
        len(st.session_state.get(f"c{i}_tags", []))
        for i in range(st.session_state.get("sp_num_chars", 1))
    )


def _toggle_fav(tag_id: str) -> None:
    favs = list(st.session_state.get("sp_favorites", []))
    if tag_id in favs:
        favs.remove(tag_id)
    else:
        favs.insert(0, tag_id)
    st.session_state.sp_favorites = favs


__all__ = [
    "_tags", "_set_tags",
    "_get_conflict_map", "_SINGLE_SELECT_GROUPS",
    "_toggle", "_do_auto_fix_conflicts",
    "_total_all", "_toggle_fav",
]

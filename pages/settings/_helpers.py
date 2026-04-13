# pages/settings/_helpers.py — Settings shared helpers
# Extracted from pages/04_Settings.py
# Contains: auto_save, _purge_tags_above_rating, _init_defaults, _qcn_save

import streamlit as st
import core.persist as persist
from core.logger import logger
from pages.settings._constants import _WMAP


def auto_save() -> None:
    """ Sync widget keys → canonical keys แล้ว save"""
    for widget_key, (canonical_key, _default) in _WMAP.items():
        if widget_key in st.session_state:
            st.session_state[canonical_key] = st.session_state[widget_key]
    persist.save_settings()


def _purge_tags_above_rating(new_rating: str) -> None:
    """ ลบ tag IDs ที่เกิน rating ใหม่ออกจาก c{i}_tags, c{i}_style_tags,
    sp_scene_tags, sp_shared_action_tags รวมถึง c{i}_user_tags

    ต้องทำงานที่ tag ID level เพราะ selected_tags_enhanced ถูก rebuild ใหม่
    ทุกครั้งจาก c{i}_tags ผ่าน _sync() ดังนั้น purge แค่ enhanced list ไม่มีผล
    """
    _RATING_RANK = {"sfw": 0, "ecchi": 1, "nsfw": 2}
    new_rank = _RATING_RANK.get(new_rating, 0)
    if new_rank >= 2:
        return  # nsfw = ไม่ต้อง block อะไร

    try:
        from core.master_db import get_master_db
        db = get_master_db()

        _ratings_to_block = [r for r, rank in _RATING_RANK.items() if rank > new_rank]
        blocked_ids: set[str] = set()
        with db._conn() as conn:
            placeholders = ",".join("?" * len(_ratings_to_block))
            rows = conn.execute(
                f"SELECT id FROM tags WHERE rating IN ({placeholders}) AND deprecated=0",
                _ratings_to_block
            ).fetchall()
        for row in rows:
            blocked_ids.add(row[0])

        if not blocked_ids:
            return

        s = st.session_state
        num_chars = s.get("sp_num_chars", 1)
        total_removed = 0

        # ── กรอง c{i}_tags และ c{i}_style_tags และ c{i}_user_tags ──────
        for i in range(num_chars):
            for key in (f"c{i}_tags", f"c{i}_style_tags"):
                old = s.get(key, [])
                new = [tid for tid in old if tid not in blocked_ids]
                if len(new) != len(old):
                    s[key] = new
                    total_removed += len(old) - len(new)

            # user_tags เป็น set
            ut = s.get(f"c{i}_user_tags", set())
            ut_clean = ut - blocked_ids
            if len(ut_clean) != len(ut):
                s[f"c{i}_user_tags"] = ut_clean
                total_removed += len(ut) - len(ut_clean)

        # ── กรอง shared tags ──────────────────────────────────────────
        for key in ("sp_scene_tags", "sp_shared_action_tags"):
            old = s.get(key, [])
            new = [tid for tid in old if tid not in blocked_ids]
            if len(new) != len(old):
                s[key] = new
                total_removed += len(old) - len(new)

        # ── force rebuild enhanced list ───────────────────────────────
        s["selected_tags_enhanced"] = []
        s["_saved_tags"] = []

        if total_removed > 0:
            logger.info(f"[RatingPurge] ลบ {total_removed} tag IDs ที่เกิน rating '{new_rating}'")

    except Exception as e:
        logger.warning(f"[RatingPurge] ไม่สามารถกรอง tags: {e}")


def _init_defaults() -> None:
    """init session state ผ่าน SessionManager (รวม persist.load() ไว้ในนั้นแล้ว)"""
    try:
        from core.session_manager import SessionManager as _SM
        _SM.init_state()
    except Exception:
        pass


def _qcn_save() -> None:
    """rebuild negative prompt + save + force sync positive prompt"""
    from core.settings_model import build_neg_from_presets
    build_neg_from_presets()
    persist.save_tags_state()
    persist.save_settings()
    try:
        from core.tags_actions import _sync as _qcn_sync
        _prev_auto_qcn = st.session_state.get("sp_auto_send", True)
        st.session_state["sp_auto_send"] = True
        _qcn_sync()
        st.session_state["sp_auto_send"] = _prev_auto_qcn
        logger.debug("[_qcn_save] prompt rebuilt via _sync()")
    except Exception as _e:
        logger.warning(f"[_qcn_save] prompt rebuild skipped: {_e}")

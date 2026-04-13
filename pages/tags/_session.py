from __future__ import annotations
# pages/tags/_session.py
# Session state initialization helpers for Tags Studio
import streamlit as st
from core.tags_const import MAX_CHARS
from core.tags_page_config import DOMAIN_MAP as DOMAIN_MAP_FIXED

# ── Default values (module-level) ─────────────────────────────────────
GLOBALS_DEFAULTS: dict = {
    "sp_num_chars": 1, "sp_active_char": 0, "sp_main_char": 0, "sp_quality": "anime",
    "sp_custom_qual": "", "sp_camera": "auto", "sp_neg_presets": [],
    "sp_custom_neg": "", "sp_extra": "", "sp_neg": "", "sp_scene_tags": [],
    "sp_shared_action_tags": [],  # couple/group actions — shared pool (not per-char)
    "sp_interaction_map": None,   # legacy: {"source": int, "target": int} — backward compat only
    "sp_char_roles": {},          # v5: {str(char_idx): role} role = "active"|"passive"|"both"|"none"
    "sp_auto_send": False,
    "sp_search": "", "sp_favorites": [], "sp_presets": [],
    "sp_view_tab": "picker", "sp_privacy_mode": False,
    "sp_global_rating": "sfw",    # [v5] global rating — ตั้งได้จากหน้า Settings
}


def _init_char(i: int) -> None:
    """Initialize session state keys for character i (safe to call multiple times)."""
    # [BUG4 FIX] ใช้ sp_global_rating เป็น default ของ c{i}_rating
    _default_rating = st.session_state.get("sp_global_rating", "sfw")
    defs = {
        f"c{i}_tags": [], f"c{i}_domain": list(DOMAIN_MAP_FIXED.keys())[0],
        f"c{i}_category": "character_appearance", f"c{i}_rating": _default_rating,
        f"c{i}_gender": "all", f"c{i}_mode": "solo", f"c{i}_open_sub": set(),
    }
    for k, v in defs.items():
        if k not in st.session_state:
            st.session_state[k] = v


def init_session_state() -> None:
    """Run once at page load: init all chars + global defaults + handle pending_clear."""
    for i in range(MAX_CHARS):
        _init_char(i)

    for k, v in GLOBALS_DEFAULTS.items():
        if k not in st.session_state:
            st.session_state[k] = v

    # Handle pending clear (set from other pages)
    if st.session_state.pop("_pending_clear", False):
        for _k in ["sp_neg", "sp_extra", "sp_custom_neg"]:
            st.session_state[_k] = ""
        st.session_state["sp_camera"] = "auto"
        st.session_state["sp_neg_presets"] = []

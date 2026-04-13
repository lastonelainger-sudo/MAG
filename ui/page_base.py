#   SessionManager.init_state() → SessionManager.load() → persist.load() แล้ว
#   ไม่ต้องเรียก persist.load() ซ้ำอีกที่นี่
# ─────────────────────────────────────────────────────────────────────
# Common page initialisation shared by all Streamlit pages.
# ใช้แทนโค้ด boilerplate ที่ซ้ำกันทุกหน้า
# ─────────────────────────────────────────────────────────────────────
from __future__ import annotations
import streamlit as st


def setup_page(
    title: str = "AI Studio",
    icon: str = "🎨",
    sidebar: str = "expanded",
    hide_nav: bool = True,
) -> None:
    """
    ตั้งค่าหน้า Streamlit + inject ธีม + โหลด persist state

    ใช้งาน:
                setup_page("Tags Studio", "🏷️", sidebar="collapsed")

    Flow:
        1. st.set_page_config
        2. ซ่อน built-in nav
        3. render_sidebar()
        4. inject theme
        5. SessionManager.init_state()  ← รวม persist.load() ไว้ในนี้แล้ว
    """
    st.set_page_config(
        page_title=title,
        page_icon=icon,
        layout="wide",
        initial_sidebar_state=sidebar,
    )

    # ── ซ่อน built-in navigation ──────────────────────────────────────
    if hide_nav:
        st.markdown(
            '<style>'
            '[data-testid="stSidebarNav"]{display:none!important}'
            '[data-testid="stSidebar"]*{font-variant-ligatures:none!important}'
            '</style>',
            unsafe_allow_html=True,
        )

    import logging as _logging
    _log = _logging.getLogger("ui.page_base")

    # ── Sidebar ───────────────────────────────────────────────────────
    try:
        from ui.menu import render_sidebar
        render_sidebar()
    except Exception as _e:
        _log.warning(f"[page_base] Sidebar load failed: {_e}", exc_info=True)

    # ── Theme ─────────────────────────────────────────────────────────
    try:
        from core.theme import inject_styles, inject_theme_variables, get_theme_manager
        inject_styles(use_theme=True)
        tm = get_theme_manager()
        if tm:
            inject_theme_variables(tm.get_css_for_current_theme())
    except Exception as _e:
        _log.warning(f"[page_base] Theme inject failed: {_e}", exc_info=True)

    # ── Session state + persist (รวมอยู่ใน init_state แล้ว) ──────────
    # SessionManager.init_state() จะ:
    #   1. apply DEFAULTS สำหรับ key ที่ยังไม่มี
    #   2. เรียก SessionManager.load() → persist.load() (idempotent)
    try:
        from core.session_manager import SessionManager
        SessionManager.init_state()
    except Exception as _e:
        _log.warning(f"[page_base] SessionManager init failed: {_e}", exc_info=True)
    # [REMOVED] persist.load() ที่เคยเรียกซ้ำหลัง SessionManager.init_state()
    # เหตุผล: init_state() → load() → persist.load() ครอบคลุมแล้ว
    #          การเรียกซ้ำกัน 2 ครั้งในหน้าเดียวทำให้ logic ยากติดตาม

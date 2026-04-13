import logging
_logger = logging.getLogger("ui.menu")
# 📑 VERSION: 18.0 — ใช้ st.page_link() แทน <a href> (แก้ปัญหา nav ไม่ขึ้น Streamlit ใหม่)
# 📅 LAST MODIFIED: 2026-02-22

import streamlit as st
from pathlib import Path

_APP_ROOT = Path(__file__).parents[1]

_QUALITY_MAP = {
    "🐴 Pony XL":        "score_9, score_8_up, score_7_up, source_anime",
    "🔞 Pony ผู้ใหญ่":  "score_9, score_8_up, score_7_up, rating_explicit, uncensored",
    "🎌 อนิเมะ":         "masterpiece, best quality, highly detailed, anime style",
    "📷 สมจริง":         "photorealistic, realistic, 8k uhd, raw photo, high quality",
    "⭐ SDXL":           "ultra-detailed, best quality, masterpiece, absurdres",
}
_RATING_MAP = {
    "🟢 ทั่วไป":         "sfw",
    "🟡 18+ บางส่วน":   "ecchi",
    "🔴 ผู้ใหญ่":        "rating_explicit, uncensored",
}
_MODE_MAP = {
    "👤 คนเดียว":        "solo",
    "👫 สองคน":         "2people, couple",
    "\U0001f468\u200d\U0001f469\u200d\U0001f467 กลุ่ม": "multiple people",
}
_CAMERA_MAP = {
    "— ไม่ระบุ —":      "",
    "🧍 เต็มตัว":        "full body, full shot",
    "👕 ครึ่งตัวบน":     "upper body, waist up",
    "🤠 ระดับต้นขา":    "cowboy shot, thighs up",
    "🔍 ใบหน้า":         "close-up, face focus",
    "\U0001f441\ufe0f มุมมองผู้เล่น": "pov, point of view",
    "⬆️ จากด้านล่าง":   "from below, upward angle",
    "🔙 จากด้านหลัง":   "from behind, rear view",
    "🐦 จากด้านบน":     "bird's eye view, top down",
}

# Page map: label → path จาก root ของ app (relative)
_MAIN_PAGES = [
    ("🏠 หน้าแรก",         "Home.py"),
    ("🏷️ เลือก Tags",      "pages/01_Tags.py"),
    ("🎭 Style Studio",    "pages/03_Style.py"),
    ("⚙️ ตั้งค่า",         "pages/04_Settings.py"),
]
_TOOL_PAGES = [
    ("📊 แดชบอร์ด",        "pages/00_Dashboard.py"),
    ("🤖 Prompt Studio",   "pages/02_Prompt_Studio.py"),
    ("🎬 Script Studio",   "pages/09_Scripts.py"),
    ("📜 ประวัติ",          "pages/05_History.py"),
    ("👁️ ดูรูป",           "pages/06_Viewer.py"),
    ("✏️ Editor",           "pages/07_Editor.py"),
    ("🗂️ จัดการ LoRA",     "pages/08_LoRA.py"),
]
_DB_PAGES = []


def _add_tags(new_csv: str):
    tags: list = list(st.session_state.get("selected_tags_enhanced", []))
    changed = False
    for t in new_csv.split(","):
        t = t.strip()
        if t and t not in tags:
            tags.append(t)
            changed = True
    if changed:
        st.session_state["selected_tags_enhanced"] = tags
        st.rerun()


def _page_link_safe(page_path: str, label: str):
    """ใช้ st.page_link() ถ้าทำได้ ไม่งั้น fallback เป็น HTML link"""
    try:
        st.page_link(page_path, label=label, use_container_width=True)
    except Exception:
        # fallback สำหรับ Streamlit เวอร์ชันเก่า
        if page_path == "Home.py":
            href = "/"
        else:
            name = Path(page_path).stem.lstrip("0123456789").lstrip("_")
            href = f"/{name}"
        st.markdown(
            f'<a href="{href}" target="_self" class="nav-link">{label}</a>',
            unsafe_allow_html=True,
        )


_SIDEBAR_CSS = """
<style>
[data-testid="stSidebarNav"]  { display:none!important; }
[data-testid="stStatusWidget"]{ display:none!important; }
[data-testid="stDecoration"]  { display:none!important; }
[data-testid="stToolbar"]     { display:none!important; }

/* ── แก้ icon ligature text ── */
[data-testid="stSidebar"] *,
[data-testid="stSidebar"] *::before,
[data-testid="stSidebar"] *::after {
    font-variant-ligatures: none !important;
    font-feature-settings: "liga" 0, "clig" 0 !important;
}
[data-testid="stSidebar"] .material-icons,
[data-testid="stSidebar"] .material-symbols-rounded,
[data-testid="stSidebar"] .material-symbols-outlined,
[data-testid="stSidebar"] [class*="material"] {
    font-variant-ligatures: normal !important;
    font-feature-settings: "liga" 1 !important;
}

/* ── nav link (raw HTML fallback) ── */
.nav-link {
    display: block;
    padding: 7px 10px;
    margin: 2px 0;
    border-radius: 8px;
    color: #cbd5e1 !important;
    text-decoration: none !important;
    font-size: .92rem;
    font-weight: 500;
    transition: background .15s;
}
.nav-link:hover { background: rgba(124,106,247,.18); color: #a5b4fc !important; }

/* ── st.page_link styling ── */
[data-testid="stSidebar"] [data-testid="stPageLink"] {
    border-radius: 8px !important;
    margin: 1px 0 !important;
    padding: 2px 4px !important;
    transition: background .15s !important;
}
[data-testid="stSidebar"] [data-testid="stPageLink"]:hover {
    background: rgba(124,106,247,.18) !important;
}
[data-testid="stSidebar"] [data-testid="stPageLink"] p,
[data-testid="stSidebar"] [data-testid="stPageLink"] span {
    font-size: .92rem !important;
    font-weight: 500 !important;
    color: #cbd5e1 !important;
    font-variant-ligatures: none !important;
    font-feature-settings: "liga" 0 !important;
}
[data-testid="stSidebar"] [data-testid="stPageLink"][aria-current="page"] p,
[data-testid="stSidebar"] [data-testid="stPageLink"][aria-current="page"] span {
    color: #a5b4fc !important;
    font-weight: 700 !important;
}
[data-testid="stSidebar"] [data-testid="stPageLink"][aria-current="page"] {
    background: rgba(124,106,247,.22) !important;
}

/* ── expander styling ── */
[data-testid="stSidebar"] details {
    border: 1px solid rgba(71,85,105,.35) !important;
    border-radius: 10px !important;
    margin: 3px 0 !important;
    background: rgba(255,255,255,.03) !important;
    overflow: hidden;
}
[data-testid="stSidebar"] details > summary {
    padding: 8px 12px !important;
    font-size: .88rem !important;
    font-weight: 600 !important;
    color: #94a3b8 !important;
    cursor: pointer !important;
    user-select: none;
}
[data-testid="stSidebar"] details > summary:hover {
    background: rgba(124,106,247,.12) !important;
    color: #a5b4fc !important;
}
[data-testid="stSidebar"] details[open] > summary {
    color: #a5b4fc !important;
    border-bottom: 1px solid rgba(71,85,105,.3) !important;
}
[data-testid="stSidebar"] details > div {
    padding: 6px 4px 4px 4px !important;
}
</style>
"""


def render_sidebar():
    with st.sidebar:

        # ── CSS ───────────────────────────────────────────────────────
        st.markdown(_SIDEBAR_CSS, unsafe_allow_html=True)

        # ── โลโก้ ─────────────────────────────────────────────────────
        st.markdown(
            '<div style="padding:2px 0 10px 2px;font-size:1.05rem;'
            'font-weight:700;letter-spacing:.03em;color:#a5b4fc;">'
            '🎨 AI Studio</div>',
            unsafe_allow_html=True,
        )

        # ════════════════════════════════════════════════════════════
        # MAIN NAV — ใช้ st.page_link() (Streamlit 1.28+)
        # ════════════════════════════════════════════════════════════
        for label, page_path in _MAIN_PAGES:
            _page_link_safe(page_path, label)

        # ── tag counter ──────────────────────────────────────────────
        _pos = st.session_state.get("selected_tags_enhanced", [])
        _neg = st.session_state.get("negative_tags_enhanced", [])
        if _pos or _neg:
            st.markdown(
                f'<div style="font-size:.72rem;color:#64748b;padding:2px 4px 6px 4px;">'
                f'🏷️ <b>{len(_pos)}</b> tags · ❌ <b>{len(_neg)}</b> neg</div>',
                unsafe_allow_html=True,
            )

        st.divider()

        # ════════════════════════════════════════════════════════════
        # ⚡ แท็กด่วน — พับได้
        # ════════════════════════════════════════════════════════════
        with st.expander("⚡ แท็กด่วน", expanded=False):
            q = st.selectbox("✨ คุณภาพ", list(_QUALITY_MAP), key="sq_q",
                             label_visibility="visible")
            if st.button("➕ เพิ่ม", key="bq", use_container_width=True):
                # กรอง rating_explicit / uncensored ออกถ้า sp_global_rating ไม่ใช่ nsfw
                _cur_gr = st.session_state.get("sp_global_rating", "sfw")
                _tags_to_add = _QUALITY_MAP[q]
                if _cur_gr != "nsfw":
                    _tags_to_add = ", ".join(
                        t.strip() for t in _tags_to_add.split(",")
                        if t.strip().lower() not in ("rating_explicit", "uncensored")
                    )
                _add_tags(_tags_to_add)
                st.toast(f"✅ {q}")
            st.markdown("<hr style='margin:6px 0'>", unsafe_allow_html=True)
            cam = st.selectbox("🎥 มุมกล้อง", list(_CAMERA_MAP), key="sq_c",
                               label_visibility="visible")
            if _CAMERA_MAP[cam]:
                if st.button("➕ เพิ่ม", key="bc", use_container_width=True):
                    _add_tags(_CAMERA_MAP[cam])
                    st.toast(f"✅ {cam}")

        # ════════════════════════════════════════════════════════════
        # 🔧 เครื่องมือ — พับได้
        # ════════════════════════════════════════════════════════════
        with st.expander("🔧 เครื่องมือ", expanded=False):
            for label, page_path in _TOOL_PAGES:
                _page_link_safe(page_path, label)

        # ════════════════════════════════════════════════════════════
        # 🗄️ ฐานข้อมูล — พับได้
        # ════════════════════════════════════════════════════════════
        with st.expander("🗄️ ฐานข้อมูล", expanded=False):
            for label, page_path in _DB_PAGES:
                _page_link_safe(page_path, label)
            try:
                from core.master_db import get_master_db as _gmdb
                _cnt = len(_gmdb().get_categories())
                st.markdown(
                    f'<div style="font-size:.72rem;color:#34d399;padding:2px 4px 4px 8px;">'
                    f'✅ {_cnt} หมวดหมู่</div>',
                    unsafe_allow_html=True,
                )
            except Exception:
                _logger.debug(f"suppressed exception", exc_info=True)

        # ── footer ───────────────────────────────────────────────────
        st.markdown(
            '<div style="font-size:.65rem;color:#334155;text-align:center;'
            'padding-top:8px;">v1.5</div>',
            unsafe_allow_html=True,
        )
from __future__ import annotations
# pages/01_Tags.py — Tags Studio PRO (Shell)
# Business logic split into pages/tags/ submodules:
#   _session.py        — session state init
#   _arch_groups.py    — ARCH_GROUPS_BY_MODE build
#   section_header.py  — col_info: chips, draft notice, warnings
#   section_actions.py — col_actions: Send/Random/Privacy/Lock + popovers
#   section_chars.py   — gender/mode card + char tabs + add/remove
#   section_quickbar.py— quality/camera/neg badges + Settings/Home nav
#   section_archetype.py— archetype expander (used inside picker)
#   section_favorites.py— favorites tab
#   section_picker.py  — full picker tab: domain nav, cat nav, tag grid
import logging
_logger = logging.getLogger("pages.01_Tags")
import streamlit as st
from pathlib import Path
import sys

_APP = Path(__file__).parents[1]
if str(_APP) not in sys.path:
    sys.path.insert(0, str(_APP))

from core.master_db import get_master_db
from core.persist import load_tags_state as _load_tags_state
from core.tags_toggle import _total_all

st.set_page_config(
    page_title="🏷️ Tags Studio PRO", page_icon="🏷️",
    layout="wide", initial_sidebar_state="expanded",
)

try:
    import core.persist as persist; persist.load()
except Exception:
    _logger.debug("suppressed exception", exc_info=True)

try:
    from core.session_manager import SessionManager as _SM
    _SM.init_state()
except Exception:
    _logger.debug("suppressed exception", exc_info=True)

try:
    st.markdown(
        '<style>[data-testid="stSidebarNav"]{display:none!important}',
        unsafe_allow_html=True,
    )
    from ui.menu import render_sidebar; render_sidebar()
except ImportError:
    pass

from ui.styles import inject_tags_css
from ui.tags_styles import inject_tags_studio_css
inject_tags_css()
inject_tags_studio_css()

try:
    from core.theme import inject_styles, inject_theme_variables, get_theme_manager as _get_tm
    _tm = _get_tm()
    inject_styles(use_theme=True)
    inject_theme_variables(_tm.get_css_for_current_theme())
except Exception:
    _logger.debug("suppressed exception", exc_info=True)

# ── Session state init ────────────────────────────────────────────────
from pages.tags._session import init_session_state
init_session_state()
_load_tags_state()

@st.cache_resource
def _db():
    return get_master_db()
db    = _db()
ci    = st.session_state.get("sp_active_char", 0)
total = _total_all()

# ── Page header ───────────────────────────────────────────────────────
_num_chars    = st.session_state.get("sp_num_chars", 1)
_mode_now     = "group" if _num_chars >= 3 else "couple" if _num_chars == 2 else "solo"
_rating_now   = st.session_state.get("sp_global_rating", "sfw")
_mode_icon    = {"solo":"👤","couple":"👫","group":"👥"}.get(_mode_now,"👤")
_rating_color = {"sfw":"#4ade80","ecchi":"#f59e0b","nsfw":"#f43f5e"}.get(_rating_now,"#4ade80")
_rating_label = {"sfw":"🟢 Safe","ecchi":"🟡 15+","nsfw":"🔴 18+"}.get(_rating_now,"🟢 Safe")
_GENDER_ICONS_H = {"female":"♀","male":"♂","futa":"⚧","other":"○","all":"🌐"}
_explicit_hg = [st.session_state.get(f"c{_hgi}_gender","all") for _hgi in range(_num_chars)
                if st.session_state.get(f"c{_hgi}_gender","all") not in ("all","other",None)]
_fallback_hg = max(set(_explicit_hg), key=_explicit_hg.count) if _explicit_hg else "female"
_gcounts_hdr: dict[str,int] = {}
for _hgi in range(_num_chars):
    _hg = st.session_state.get(f"c{_hgi}_gender","all")
    if _hg in ("all","other"): _hg = _fallback_hg
    _gcounts_hdr[_hg] = _gcounts_hdr.get(_hg, 0) + 1
_gender_summary_hdr = " ".join(
    f'{_GENDER_ICONS_H.get(g,"?")}{"×"+str(c) if c>1 else ""}'
    for g, c in sorted(_gcounts_hdr.items())
)

st.markdown(f"""
<div class="ts-header">
  <div class="ts-logo">🏷️</div>
  <div>
    <div class="ts-title">Tags Studio <span style="font-size:.58rem;color:rgba(255,255,255,.28);font-weight:500;margin-left:4px;letter-spacing:.06em;">PRO</span></div>
    <div class="ts-subtitle">
      {_mode_icon} {_mode_now.upper()} &nbsp;·&nbsp;
      <span style="color:{_rating_color};font-weight:700;" title="เปลี่ยนได้ที่หน้า ⚙️ Settings">{_rating_label}</span> &nbsp;·&nbsp;
      <b style="color:rgba(255,255,255,.6);">{_num_chars}</b> ตัวละคร &nbsp;<span style="opacity:.6;font-size:.9em">{_gender_summary_hdr}</span>
    </div>
  </div>
  <div class="ts-stat">
    <span class="ts-stat-num">{total}</span>tags
  </div>
</div>
""", unsafe_allow_html=True)

# ── Two-column layout ────────────────────────────────────────────────
col_info, col_actions = st.columns([5, 2])
from pages.tags.section_header  import render as _render_header
from pages.tags.section_actions import render as _render_actions
with col_info:
    _render_header(ci, db)
with col_actions:
    _render_actions(ci, db)

# ── Char panel + tabs ────────────────────────────────────────────────
from pages.tags.section_chars import render_char_panel, render_char_tabs
render_char_panel(ci, db)
render_char_tabs(db)

# ── Quick settings bar ───────────────────────────────────────────────
from pages.tags.section_quickbar import render as _render_quickbar
_render_quickbar()

# ── Final CSS override ───────────────────────────────────────────────
st.markdown("""<style>
.element-container:has(.main-tab-zone) ~ .element-container button {
  border-radius:10px!important;font-size:.8rem!important;font-weight:700!important;
  padding:8px 6px!important;letter-spacing:.02em!important;
  border:1.5px solid rgba(51,65,85,.6)!important;background:rgba(15,23,42,.35)!important;
  color:color-mix(in srgb,var(--text-muted,#64748b) 85%,transparent)!important;
  box-shadow:none!important;transform:none!important;
}
.element-container:has(.main-tab-zone) ~ .element-container button[kind="primary"] {
  background:color-mix(in srgb,var(--accent-primary,#f97316) 14%,rgba(15,23,42,.7))!important;
  border-color:color-mix(in srgb,var(--accent-primary,#f97316) 55%,transparent)!important;
  color:var(--text-primary,#fff)!important;
  box-shadow:0 0 12px color-mix(in srgb,var(--accent-primary,#f97316) 18%,transparent)!important;
}
.element-container:has(.domain-nav-zone) ~ .element-container button,
.element-container:has(.domain-nav-zone) ~ .element-container ~ .element-container button {
  background:transparent!important;border-top:none!important;border-left:none!important;
  border-right:none!important;border-bottom:3px solid transparent!important;
  border-radius:0!important;font-size:.8rem!important;font-weight:700!important;
  color:color-mix(in srgb,var(--text-muted,#64748b) 80%,transparent)!important;
  padding:9px 6px 7px!important;box-shadow:none!important;transform:none!important;
}
.element-container:has(.domain-nav-zone) ~ .element-container button[kind="primary"],
.element-container:has(.domain-nav-zone) ~ .element-container ~ .element-container button[kind="primary"] {
  color:var(--text-primary,#fff)!important;
  border-bottom:3px solid var(--accent-primary,#f97316)!important;
  background:color-mix(in srgb,var(--accent-primary,#f97316) 5%,transparent)!important;
}
.element-container:has(.cat-picker-zone) ~ .element-container button {
  background:transparent!important;border:1px solid var(--border-color,#334155)!important;
  border-radius:20px!important;font-size:.65rem!important;font-weight:500!important;
  color:var(--text-muted,#64748b)!important;padding:3px 12px!important;
  box-shadow:none!important;transform:none!important;
}
.element-container:has(.cat-picker-zone) ~ .element-container button[kind="primary"] {
  background:color-mix(in srgb,var(--accent-primary,#667eea) 18%,transparent)!important;
  border:1px solid var(--accent-primary,#667eea)!important;
  color:var(--text-primary,#fff)!important;font-weight:700!important;
}
.subcat-tabbar-zone + div .stHorizontalBlock > div > div[data-testid="stButton"] > button {
  border-radius:0!important;font-size:.7rem!important;font-weight:600!important;
  padding:6px 8px 5px!important;border:none!important;
  border-bottom:2px solid transparent!important;background:transparent!important;
  color:color-mix(in srgb,var(--text-muted,#64748b) 65%,transparent)!important;
  box-shadow:none!important;transform:none!important;white-space:nowrap!important;
}
.subcat-tabbar-zone + div .stHorizontalBlock > div > div[data-testid="stButton"] > button[kind="primary"] {
  color:var(--info,#38bdf8)!important;border-bottom:2px solid var(--info,#38bdf8)!important;
  background:color-mix(in srgb,var(--info,#38bdf8) 6%,transparent)!important;
}
.element-container:has(.lv4-tags-area) ~ .element-container button,
.element-container:has(.lv4-tags-area) ~ .element-container ~ .element-container button {
  font-size:.67rem!important;min-height:26px!important;height:26px!important;
  padding:0 9px!important;border-radius:20px!important;
  border:1px solid color-mix(in srgb,var(--border-color,#334155) 80%,transparent)!important;
  background:color-mix(in srgb,var(--bg-card,#16213e) 60%,transparent)!important;
  color:color-mix(in srgb,var(--text-muted,#64748b) 90%,transparent)!important;
  box-shadow:none!important;transform:none!important;font-weight:500!important;
}
.element-container:has(.lv4-tags-area) ~ .element-container button[kind="primary"],
.element-container:has(.lv4-tags-area) ~ .element-container ~ .element-container button[kind="primary"] {
  background:color-mix(in srgb,var(--accent-primary,#f97316) 16%,transparent)!important;
  border:1px solid color-mix(in srgb,var(--accent-primary,#f97316) 50%,transparent)!important;
  color:color-mix(in srgb,var(--accent-primary,#f97316) 90%,#fff)!important;
  font-weight:700!important;
}
</style>""", unsafe_allow_html=True)

# ── View Tabs ────────────────────────────────────────────────────────
st.markdown('<div class="ts-divider"></div>', unsafe_allow_html=True)

_vtab_fav, _vtab_pick = st.tabs([
    "⭐  รายการโปรด",
    "🏷️  เลือก Tags",
])

from pages.tags.section_favorites import render as _render_favorites
from pages.tags.section_picker    import render as _render_picker

with _vtab_fav:
    _render_favorites(ci, db)

with _vtab_pick:
    _render_picker(ci, db)

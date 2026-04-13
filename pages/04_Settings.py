# pages/04_Settings.py — Settings Page  v8.0 Modular Shell
# Full logic → pages/settings/tab_*.py  |  constants → settings/_constants.py  |  helpers → settings/_helpers.py
import sys
from pathlib import Path

_APP_ROOT = Path(__file__).parents[1]
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))

import streamlit as st
from ui.page_base import setup_page
setup_page("ตั้งค่า", "⚙️")

# ── Init ─────────────────────────────────────────────────────────────
from pages.settings._constants import _WMAP
from pages.settings._helpers import _init_defaults

_init_defaults()

# Pending seed handler — ต้องรันก่อน widget render
if "_pending_seed" in st.session_state:
    st.session_state["seed"]       = st.session_state.pop("_pending_seed")
    st.session_state["seed_input"] = st.session_state["seed"]

# Sync canonical → widget keys ก่อน render
for _wk, (_ck, _def) in _WMAP.items():
    st.session_state[_wk] = st.session_state.get(_ck, _def)

# Model detection + quality sync
from core.settings_model import _sync_quality_from_model
_sync_quality_from_model()

# ── Page layout ───────────────────────────────────────────────────────
st.title("⚙️ ตั้งค่า")

tab_gen, tab_model, tab_qual, tab_neg, tab_theme = st.tabs(
    ["⚙️ การสร้าง", "🤖 โมเดล", "🎨 สไตล์+กล้อง", "🚫 Negative", "🎨 ธีม"]
)

# ── TAB 1: Generation ────────────────────────────────────────────────
with tab_gen:
    from pages.settings.tab_generation import render as _render_gen
    _render_gen()

# ── TAB 2: Model ─────────────────────────────────────────────────────
with tab_model:
    from pages.settings.tab_model import render as _render_model
    _render_model()

# ── TAB 3: Quality + Camera ──────────────────────────────────────────
with tab_qual:
    from pages.settings.tab_quality import render as _render_qual
    _render_qual()

# ── TAB 4: Negative ──────────────────────────────────────────────────
with tab_neg:
    from pages.settings.tab_negative import render as _render_neg
    _render_neg()

# ── TAB 5: Theme ─────────────────────────────────────────────────────
with tab_theme:
    from pages.settings.tab_theme import render_theme as _render_theme
    _render_theme()

# ── Preview Summary (bottom) ─────────────────────────────────────────
from pages.settings.tab_theme import render_preview_summary as _render_preview
_render_preview()

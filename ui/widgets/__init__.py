# (importlib approach replaced: exec_module runs all 1433 lines of widgets.py
#  at import time which is fragile. Copying the two lightweight functions here
#  is the correct, zero-risk fix.)

from .main_settings import render_main_settings
from .recipe_selector_simple import render_recipe_selector_simple, RecipeSelectorSimple
from .model_icon_grid import render_model_icon_grid

# ── Inline: inject_section_expander_css + section_expander ─────────────────
# These live in ../widgets.py but Python resolves `from .widgets import X`
# to THIS package (ui/widgets/) rather than the sibling file (ui/widgets.py).
# Solution: declare them here directly. They depend only on streamlit + stdlib.

import streamlit as st
from typing import Any, Dict, Optional

SECTION_EXPANDER_CSS = """
<style>
/*
 * ── Section Expander Styles ────────────────────────────────────────────────
 * SCOPED to .sec-exp-wrap only — does NOT touch any other expander globally.
 * Uses CSS variables so it respects the active theme from core/theme.py.
 * ──────────────────────────────────────────────────────────────────────────
 */

/* ── Wrapper that marks our styled expanders ── */
.sec-exp-wrap {
    position: relative;
    margin: 5px 0 !important;
}

/* ── Container: scoped border + bg ── */
.sec-exp-wrap > div[data-testid="stExpander"],
.sec-exp-wrap details[data-testid="stExpander"] {
    border: none !important;
    border-left: 3px solid rgba(99, 102, 241, 0.5) !important;
    border-radius: 0 6px 6px 0 !important;
    background: var(--bg-card, rgba(16, 16, 32, 0.55)) !important;
    margin: 0 !important;
    box-shadow: none !important;
    overflow: visible !important;
}

/* ── Summary / header ── */
.sec-exp-wrap > div[data-testid="stExpander"] summary,
.sec-exp-wrap details[data-testid="stExpander"] summary {
    background: linear-gradient(
        90deg,
        var(--bg-secondary, rgba(30,28,58,0.95)) 0%,
        var(--bg-card, rgba(20,20,40,0.85)) 100%
    ) !important;
    border-radius: 0 5px 0 0 !important;
    padding: 7px 13px !important;
    font-size: 0.8rem !important;
    font-weight: 700 !important;
    letter-spacing: 0.03em !important;
    color: var(--text-hi, #c7d2fe) !important;
    user-select: none !important;
    cursor: pointer !important;
    transition: background 0.15s ease !important;
}
.sec-exp-wrap > div[data-testid="stExpander"] summary:hover,
.sec-exp-wrap details[data-testid="stExpander"] summary:hover {
    background: linear-gradient(
        90deg,
        rgba(50,45,100,0.95) 0%,
        rgba(35,30,70,0.9) 100%
    ) !important;
    color: #e0e7ff !important;
}

/* ── Arrow SVG ── */
.sec-exp-wrap summary svg {
    width: 13px !important;
    height: 13px !important;
    color: rgba(129, 140, 248, 0.85) !important;
    flex-shrink: 0 !important;
}

/* ── Content area ── */
.sec-exp-wrap div[data-testid="stExpanderDetails"] {
    border-top: 1px solid rgba(99, 102, 241, 0.18) !important;
    overflow: visible !important;
}

/* ── Rating color variants ── */
.sec-exp-wrap.section-sfw > div[data-testid="stExpander"],
.sec-exp-wrap.section-sfw details[data-testid="stExpander"] {
    border-left-color: rgba(34, 197, 94, 0.6) !important;
}
.sec-exp-wrap.section-ecchi > div[data-testid="stExpander"],
.sec-exp-wrap.section-ecchi details[data-testid="stExpander"] {
    border-left-color: rgba(245, 158, 11, 0.6) !important;
}
.sec-exp-wrap.section-nsfw > div[data-testid="stExpander"],
.sec-exp-wrap.section-nsfw details[data-testid="stExpander"],
.sec-exp-wrap.section-explicit > div[data-testid="stExpander"],
.sec-exp-wrap.section-explicit details[data-testid="stExpander"] {
    border-left-color: rgba(244, 63, 94, 0.6) !important;
}

/* ── Section prefix marker ── */
.sec-exp-wrap summary p::before {
    content: "▸ ";
    font-size: 0.65rem;
    color: rgba(99, 102, 241, 0.7);
    vertical-align: middle;
}
.sec-exp-wrap details[open] summary p::before {
    content: "▾ ";
    color: rgba(129, 140, 248, 0.9);
}

/* ── Inner widgets: restore normal styles ── */
.sec-exp-wrap div[data-testid="stExpanderDetails"] label {
    font-size: 0.82rem !important;
    color: var(--text-secondary, #cbd5e1) !important;
    font-weight: 400 !important;
    text-transform: none !important;
    letter-spacing: 0 !important;
}

/* ── Nested sec-exp-wrap ── */
.sec-exp-wrap .sec-exp-wrap > div[data-testid="stExpander"],
.sec-exp-wrap .sec-exp-wrap details[data-testid="stExpander"] {
    border-left: 2px solid rgba(139, 92, 246, 0.35) !important;
}
.sec-exp-wrap .sec-exp-wrap summary {
    font-size: 0.75rem !important;
    padding: 5px 11px !important;
}
</style>
"""


def inject_section_expander_css() -> None:
    """ฉีด CSS สำหรับ styled section expanders — scoped ด้วย .sec-exp-wrap เท่านั้น."""
    st.markdown(SECTION_EXPANDER_CSS, unsafe_allow_html=True)


def section_expander(
    label: str,
    *,
    expanded: bool = False,
    icon: str = "📂",
    rating: str = "",
    key: Optional[str] = None,
) -> Any:
    """
    Wrapper รอบ st.expander ที่มี visual style ชัดเจนว่าเป็น 'หัวข้อ'

    Usage::

        with section_expander("Advanced Settings", icon="⚙️"):
            st.slider(...)

    Args:
        label:    ชื่อหัวข้อ
        expanded: เปิดค้างหรือเปล่า (default: False)
        icon:     emoji prefix (default: 📂)
        rating:   "sfw" | "ecchi" | "nsfw" | "explicit" — เปลี่ยนสี border
        key:      unique key (optional)
    """
    inject_section_expander_css()

    rating_class = f" section-{rating.lower()}" if rating else ""
    wrapper_class = f"sec-exp-wrap{rating_class}"

    st.markdown(f'<div class="{wrapper_class}">', unsafe_allow_html=True)

    prefix = f"{icon} " if icon else ""
    full_label = f"{prefix}{label}"
    kwargs: Dict[str, Any] = {"expanded": expanded}
    if key:
        kwargs["key"] = key

    return st.expander(full_label, **kwargs)


__all__ = [
    "render_main_settings",
    "render_recipe_selector_simple",
    "RecipeSelectorSimple",
    "inject_section_expander_css",
    "section_expander",
    "render_model_icon_grid",
]
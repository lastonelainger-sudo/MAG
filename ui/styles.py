# 📑 VERSION: 1.0.0 — Merged: styles/__init__.py + styles/tags_css.py
# 📅 UPDATED: 2026-02-18
"""
ui/styles.py — CSS loading and injection utilities.

Exports:
  load_css_file()       — โหลด .css จาก disk
  inject_css()          — ฉีด CSS เข้า Streamlit
  get_tag_pills_css()   — CSS สำหรับ tag pills (backward-compat)
  get_tags_css()        — alias ของ get_tag_pills_css
  inject_tags_css()     — ฉีด tag pills CSS ทันที
"""

import streamlit as st
from pathlib import Path
from core.logger import logger

# CSS directory (อยู่ข้างๆ ไฟล์นี้, หรือ fallback ไปที่ styles/ เดิม)
_CSS_DIR = Path(__file__).parent / "styles"
_CSS_FALLBACK = Path(__file__).parent / "styles"


def load_css_file(filename: str) -> str:
    """โหลด CSS จาก ui/styles/<filename>"""
    for css_dir in [_CSS_DIR, _CSS_FALLBACK]:
        p = css_dir / filename
        if p.exists():
            try:
                return p.read_text(encoding="utf-8")
            except Exception as e:
                logger.error(f"⚠️ CSS load error {filename}: {e}")
    return ""


def inject_css(css_content: str) -> None:
    """ฉีด raw CSS string เข้า Streamlit"""
    if css_content:
        st.markdown(f"<style>{css_content}</style>", unsafe_allow_html=True)


def load_and_inject_css(filename: str) -> None:
    """โหลดแล้วฉีด CSS ไฟล์เดียวกัน"""
    inject_css(load_css_file(filename))


def get_tag_pills_css() -> str:
    """คืน HTML <style> block สำหรับ tag pills"""
    css = load_css_file("tag_pills.css")
    return f"<style>\n{css}\n</style>" if css else ""


# Aliases
def get_tags_css() -> str:
    """Alias ของ get_tag_pills_css (backward-compat)"""
    return get_tag_pills_css()


def inject_tags_css() -> None:
    """ฉีด tag pills CSS ทันที"""
    st.markdown(get_tag_pills_css(), unsafe_allow_html=True)


__all__ = [
    "load_css_file", "inject_css", "load_and_inject_css",
    "get_tag_pills_css", "get_tags_css", "inject_tags_css",
]
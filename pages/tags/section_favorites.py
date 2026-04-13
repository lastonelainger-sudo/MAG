from __future__ import annotations
# pages/tags/section_favorites.py
# ⭐ Favorites tab content
import streamlit as st
from core.tags_actions import _sync
from core.tags_toggle import _toggle, _toggle_fav


def _mask(text: str, is_nsfw_context: bool) -> str:
    if st.session_state.get("sp_privacy_mode", False) and is_nsfw_context:
        return "🔒 ···"
    return text


def render(ci: int, db) -> None:
    """Render ⭐ Favorites tab."""
    fav_ids = list(st.session_state.sp_favorites)
    if not fav_ids:
        st.markdown(
            '<div style="padding:20px;text-align:center;color:#334155;font-size:.75rem;">'
            'ยังไม่มีรายการโปรด — กด ☆ ข้างๆ tag เพื่อเพิ่ม</div>',
            unsafe_allow_html=True,
        )
        return

    fav_search = st.text_input("🔍 ค้นหา", key="fav_search_box",
                               placeholder="ค้นหา...", label_visibility="collapsed")
    fsl = fav_search.strip().lower()
    cur_ids = list(st.session_state.get(f"c{ci}_tags", []))
    display_favs = [
        (tid, tag) for tid in fav_ids
        if (tag := db.get_tag_by_id(tid)) and
        (not fsl or fsl in tag.get("ui","").lower() or fsl in tag.get("prompt","").lower())
    ]
    if not display_favs:
        st.warning("ไม่พบ tag ที่ค้นหา")
        return

    st.markdown('<div class="tag-area">', unsafe_allow_html=True)
    FCOLS = 5
    for row_s in range(0, len(display_favs), FCOLS):
        row_items = display_favs[row_s:row_s + FCOLS]
        cols = st.columns(FCOLS)
        for ci2, (tid, tag) in enumerate(row_items):
            with cols[ci2]:
                is_sel = tid in cur_ids
                is_nsfw_t = tag.get("rating", "sfw") == "nsfw"
                lbl = ("✓ " if is_sel else "") + _mask(tag.get("ui", tid), is_nsfw_t)
                st.markdown('<div class="tag-wrap">', unsafe_allow_html=True)
                if st.button(lbl, key=f"fav_t_{tid}",
                             type="primary" if is_sel else "secondary",
                             use_container_width=True, help=tag.get("prompt","")):
                    _toggle(ci, tid); _sync(); st.rerun()
                st.markdown('<div class="fav-col">', unsafe_allow_html=True)
                if st.button("⭐", key=f"fav_rm_{tid}",
                             use_container_width=True, type="primary", help="ลบ"):
                    _toggle_fav(tid); st.rerun()
                st.markdown('</div></div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

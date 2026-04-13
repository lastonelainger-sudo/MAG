from __future__ import annotations
# pages/tags/section_archetype.py
# Archetype expander panel inside the Picker tab
# Uses ARCH_GROUPS_BY_MODE from _arch_groups.py
import streamlit as st
from core.tags_actions import _sync
from core.tags_archetype import _apply_archetype
from pages.tags._arch_groups import ARCH_GROUPS_BY_MODE


def render(ci: int) -> None:
    """Render ⚡ สูตรตัวละคร expander with archetype card grid."""
    _arch_active_list = st.session_state.get(f"c{ci}_active_archs", [])
    _arch_badge = f" ✅ {len(_arch_active_list)} ใช้งาน" if _arch_active_list else ""
    _arch_rating_now = st.session_state.get("sp_global_rating", "sfw")
    _arch_mode_now   = (
        "group"  if st.session_state.get("sp_num_chars", 1) >= 3 else
        "couple" if st.session_state.get("sp_num_chars", 1) == 2 else
        "solo"
    )
    _arch_expander_lbl = f"⚡ สูตรตัวละคร{_arch_badge} — กดเพื่อใส่ tags ชุดเดียว"

    with st.expander(_arch_expander_lbl, expanded=bool(_arch_active_list)):
        st.caption("เลือกสูตร → ใส่ tags ลักษณะตัวละครให้อัตโนมัติ  ·  กดซ้ำ = ยกเลิก")
        _arch_groups_now = ARCH_GROUPS_BY_MODE.get(_arch_mode_now, {})
        _rendered_any = False
        for _ag_lbl, _ag_items in _arch_groups_now.items():
            _real_items = [k for k in _ag_items if not k.startswith("---")]
            if not _real_items:
                continue
            # Filter by rating
            _visible_items = []
            for _ak in _real_items:
                _ak_lower = _ak.lower()
                if _arch_rating_now == "sfw" and any(
                    x in _ak_lower for x in ["nsfw","18+","nude","explicit","sex","bdsm","milf","gyaru_nsfw","🔞"]
                ):
                    continue
                if _arch_rating_now == "ecchi" and any(
                    x in _ak_lower for x in ["nsfw","18+","nude","explicit","sex","bdsm","🔞"]
                ):
                    continue
                _visible_items.append(_ak)
            if not _visible_items:
                continue
            st.markdown(
                f'<div style="font-size:.65rem;color:#64748b;margin:6px 0 3px;">{_ag_lbl}</div>',
                unsafe_allow_html=True,
            )
            _ARCH_PER_ROW = 4
            for _row_start in range(0, len(_visible_items), _ARCH_PER_ROW):
                _row = _visible_items[_row_start:_row_start + _ARCH_PER_ROW]
                _arc = st.columns(_ARCH_PER_ROW)
                for _aci, _ak in enumerate(_row):
                    with _arc[_aci]:
                        _is_active = _ak in _arch_active_list
                        _ak_display = _ak.replace("_", " ").replace("-", " ")
                        if st.button(
                            f"{'✅ ' if _is_active else ''}{_ak_display}",
                            key=f"arch_{_ak}_{ci}",
                            type="primary" if _is_active else "secondary",
                            use_container_width=True,
                            help=f"สูตร: {_ak_display}",
                        ):
                            _merge_mode = st.session_state.get(f"arch_merge_mode_{ci}", False)
                            _apply_archetype(ci, _ak, merge=(_is_active or _merge_mode))
                            _sync(); st.rerun()
            _rendered_any = True
        if not _rendered_any:
            st.caption("ไม่มีสูตรสำหรับ mode/rating นี้")

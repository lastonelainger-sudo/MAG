from __future__ import annotations
# pages/tags/section_quickbar.py
# Quick settings bar: Quality/Camera/Neg status badges + Settings + Home navigation
import streamlit as st


_Q_BADGE = {
    "pony_xl":"🐴 Pony XL","pony_nsfw":"🔞 Pony 18+",
    "pony_realistic":"📷 Pony สมจริง","pony_real_nsfw":"🔥 Pony สมจริง 18+",
    "pony_cartoon":"🎠 Pony Cartoon","pony_furry":"🦊 Pony Furry",
    "anime":"🎨 Anime",
    "realistic":"📷 Realistic","xl_base":"⚡ SDXL","illustrious":"🌟 Illustrious",
    "nai_v3":"🎀 NAI v3","flux":"⚗️ Flux","custom":"✏️ Custom","none":"⬜ ไม่ระบุ",
}
_NEG_LABELS = {
    "pony":"🐴 Pony","anime":"🎨 Anime","realistic":"📷 Realistic",
    "xl_base":"⚡ SDXL","solo_quality":"👤 Solo","couple_quality":"👫 Couple",
    "group_quality":"👥 Group","nsfw_quality":"🔞 NSFW","nsfw_couple":"🔞 NSFW Couple",
    "nsfw_group":"🔞 NSFW Group","anatomy":"🖐️ Anatomy","face":"😊 Face",
    "no_weird_angle":"📐 No Weird Angle","custom":"✏️ Custom",
}


def render() -> None:
    """Render quick settings status bar + Settings/Home nav buttons."""
    _extra_now   = st.session_state.get("sp_extra", "").strip()
    _neg_raw     = st.session_state.get("sp_neg_presets", [])
    if not isinstance(_neg_raw, list):
        _neg_raw = [_neg_raw] if _neg_raw and _neg_raw != "none" else []
    _neg_list_clean = [k for k in _neg_raw if k and k != "none" and k in _NEG_LABELS]

    # Extra badge
    _extra_badge_text   = f"✏️ Extra: {_extra_now[:28]}…" if len(_extra_now) > 30 else (f"✏️ Extra: {_extra_now}" if _extra_now else "✏️ Extra: —")
    _extra_badge_color  = "#a3e635" if _extra_now else "#475569"
    _extra_badge_bg     = "rgba(163,230,53,.08)" if _extra_now else "rgba(71,85,105,.08)"
    _extra_badge_border = "rgba(163,230,53,.25)" if _extra_now else "rgba(71,85,105,.25)"

    st.markdown(
        f'<div style="display:flex;gap:8px;align-items:center;padding:2px 0 6px;">'
        f'<span style="font-size:.72rem;padding:3px 12px;border-radius:10px;'
        f'background:{_extra_badge_bg};border:1px solid {_extra_badge_border};'
        f'color:{_extra_badge_color};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:420px;">'
        f'{_extra_badge_text}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    _qbar_cols = st.columns([1, 1])
    with _qbar_cols[0]:
        if st.button("⚙️ Settings", use_container_width=True,
                     help="ไปหน้า Settings เพื่อเปลี่ยน Quality / Camera / Negative / Extra"):
            st.switch_page("pages/04_Settings.py")
    with _qbar_cols[1]:
        if st.button("🏠 Home", use_container_width=True, help="กลับหน้าแรก"):
            st.switch_page("Home.py")

    st.markdown('<div class="ts-divider"></div>', unsafe_allow_html=True)

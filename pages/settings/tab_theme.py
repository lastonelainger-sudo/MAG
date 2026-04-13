# pages/settings/tab_theme.py — TAB 5 🎨 ธีม + Preview Summary
# Extracted from pages/04_Settings.py lines 1612–1752

import json
import streamlit as st
from pathlib import Path

import core.persist as persist
from core.logger import logger
from core.persist import count_prompt_tokens as _count_prompt_tokens

_TAGS_FILE = persist.TAGS_STATE_FILE

_Q_LABEL_MAP_FULL = {
    "none":           "⬜ ไม่ใช้ Quality",
    "pony_xl":        "🐴 Pony XL",
    "pony_nsfw":      "🔞 Pony 18+",
    "pony_realistic": "📷 Pony สมจริง",
    "pony_real_nsfw": "🔥 Pony สมจริง 18+",
    "pony_cartoon":   "🎠 Pony Cartoon",
    "pony_furry":     "🦊 Pony Furry",
    "anime":          "🎨 Anime",
    "realistic":      "📷 Realistic",
    "xl_base":        "⚡ SDXL",
    "illustrious":    "🌟 Illustrious XL",
    "nai_v3":         "🎀 NAI v3",
    "flux":           "⚗️ Flux",
    "custom":         "✏️ Custom",
}

_CAM_LABEL_MAP_FULL = {
    "auto":          "🎯 อัตโนมัติ",
    "full_body":     "🧍 ทั้งตัว",
    "upper_body":    "👕 ครึ่งบน",
    "cowboy_shot":   "🤠 ครึ่งล่าง",
    "portrait":      "🖼️ พอร์เทรต",
    "close_up":      "🔍 ระยะใกล้",
    "macro":         "🔬 ระยะชิดพิเศษ",
    "wide_shot":     "🌅 ภาพกว้าง",
    "eye_level":     "👀 ระดับสายตา",
    "front_view":    "⬜ หน้าตรง",
    "three_quarter": "🔷 สามส่วนสี่",
    "side_view":     "↔️ ด้านข้าง",
    "from_behind":   "↩️ ด้านหลัง",
    "from_below":    "⬆️ มุมต่ำ",
    "bird_eye":      "🐦 มุมสูง",
    "dutch_angle":   "📐 มุมเอียง",
    "over_shoulder": "🫱 ผ่านไหล่",
    "pov":           "👁️ POV",
    "cinematic":     "🎬 สไตล์หนัง",
    "eye_contact":   "👁️ มองกล้อง",
    "looking_away":  "↗️ มองออกข้าง",
    "looking_down":  "👇 มองลง",
    "looking_up":    "👆 มองขึ้น",
    "viewer_pov":    "🎭 มุมผู้ชม",
    "mirror":        "🪞 กระจก",
    "selfie":        "🤳 เซลฟี่",
    "focus_face":    "😊 เน้นหน้า",
    "focus_chest":   "👙 เน้นหน้าอก",
    "focus_ass":     "🍑 เน้นก้น",
    "focus_legs":    "🦵 เน้นขา",
    "focus_feet":    "🦶 เน้นเท้า",
    "focus_groin":   "🔞 เน้นจุดซ่อนเร้น",
}

_BODY_CAM_SET = {
    "side_view", "bird_eye", "from_below", "eye_level",
    "front_view", "from_behind", "three_quarter", "over_shoulder",
}


@st.cache_data(ttl=5)
def _load_tags_preview() -> dict:
    try:
        if _TAGS_FILE.exists():
            return json.loads(_TAGS_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        logger.warning(f"[Settings] Failed to load tags preview from {_TAGS_FILE}: {e}")
    return {}


def render_theme() -> None:
    """Render TAB 5 — Theme selector"""
    st.markdown("### 🎨 ธีม")
    try:
        from ui.theme_selector import render_theme_selector
        render_theme_selector()
    except Exception as e:
        st.info(f"Theme selector ไม่พร้อม: {e}")


def render_preview_summary() -> None:
    """Render bottom preview summary (outside tabs)"""
    st.markdown("---")
    st.markdown("### 📊 สรุปการตั้งค่าปัจจุบัน")

    _ts    = _load_tags_preview()
    _pv_q  = st.session_state.get("sp_quality",      _ts.get("sp_quality", "anime"))
    _pv_cam = st.session_state.get("sp_camera",      _ts.get("sp_camera", "auto"))
    _pv_neg = st.session_state.get("sp_neg_presets", _ts.get("sp_neg_presets", []))

    _pv_neg_disp = "🚫 ไม่ใช้" if not _pv_neg else ("✅ " + " + ".join(_pv_neg))

    st.markdown(
        f'<div style="display:flex;gap:8px;flex-wrap:wrap;padding:8px 0 12px;">'
        f'<span style="font-size:.75rem;padding:3px 10px;border-radius:12px;'
        f'background:rgba(99,102,241,.1);border:1px solid rgba(99,102,241,.3);color:#a5b4fc;">✨ {_Q_LABEL_MAP_FULL.get(_pv_q, _pv_q)}</span>'
        f'<span style="font-size:.75rem;padding:3px 10px;border-radius:12px;'
        f'background:rgba(6,182,212,.1);border:1px solid rgba(6,182,212,.3);color:#67e8f9;">📷 {_CAM_LABEL_MAP_FULL.get(_pv_cam, _pv_cam) + (" +body" if _pv_cam in _BODY_CAM_SET else "")}</span>'
        f'<span style="font-size:.75rem;padding:3px 10px;border-radius:12px;'
        f'background:rgba(239,68,68,.08);border:1px solid rgba(239,68,68,.2);color:#fca5a5;">{_pv_neg_disp}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # Live Preview via prompt_engine
    try:
        from core.tags_actions import _sync as _settings_sync
        from core.prompt_engine import build_prompt as _pe_build

        _prev_auto_settings = st.session_state.get("sp_auto_send", True)
        st.session_state["sp_auto_send"] = True
        _settings_sync()
        st.session_state["sp_auto_send"] = _prev_auto_settings

        _pony_now  = st.session_state.get("enable_pony_mode", False)
        _base_pos  = st.session_state.get("base_positive_prompt", "")
        _base_neg  = st.session_state.get("base_negative_prompt", "")

        _pe_result = _pe_build(
            _base_pos.replace("\n", ", "),
            _base_neg,
            _pony_now,
        )
        _pv_pos_raw = _pe_result.positive
        _pv_neg_raw = _pe_result.negative
        _is_live = True

    except Exception as _prev_err:
        logger.debug(f"[Settings summary] live build failed: {_prev_err}")
        _pv_pos_raw = st.session_state.get("base_positive_prompt", _ts.get("base_positive_prompt", ""))
        _pv_neg_raw = st.session_state.get("base_negative_prompt", _ts.get("base_negative_prompt", ""))
        _is_live = False

    _tok_pos = _count_prompt_tokens(_pv_pos_raw)
    _tok_neg = _count_prompt_tokens(_pv_neg_raw)

    _pv1, _pv2 = st.columns(2)
    with _pv1:
        st.text_area(
            f"✅ Positive ({_tok_pos} tokens)" + (" 🔴 live" if _is_live else ""),
            value=_pv_pos_raw, height=100, disabled=True,
            help="Prompt จริงที่จะส่ง ComfyUI — อัปเดตอัตโนมัติตาม toggle ที่เปิดอยู่",
        )
    with _pv2:
        st.text_area(
            f"🚫 Negative ({_tok_neg} tokens)" + (" 🔴 live" if _is_live else ""),
            value=_pv_neg_raw, height=100, disabled=True,
            help="Negative prompt จริงที่จะส่ง ComfyUI",
        )

    st.caption("⚙️ Settings v7.0")

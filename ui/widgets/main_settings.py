# ─────────────────────────────────────────────────────────────────────
# Main Settings panel — Steps, CFG, Sampler, Scheduler, Features
# แยกออกมาจาก ui/widgets.py เพื่อให้ import ได้โดยตรง
# ─────────────────────────────────────────────────────────────────────
from __future__ import annotations

import json
import os
import logging
import random
from pathlib import Path
from typing import Any, Dict, Optional

import streamlit as st

logger = logging.getLogger("ui.widgets.main_settings")

# ── Constants ─────────────────────────────────────────────────────────
SAMPLERS = [
    "euler_a", "euler", "dpmpp_2m", "dpmpp_2m_sde", "dpmpp_sde",
    "dpm_adaptive", "lms", "heun", "ddim", "uni_pc",
]
SCHEDULERS = ["normal", "karras", "exponential", "simple", "sgm_uniform", "ddim_uniform"]

STYLE_PRESETS: Dict[str, Optional[Dict[str, Any]]] = {
    "🖐️ ปรับเอง (Manual)": None,
    "🦄 Pony XL: Standard (มาตรฐาน)":       {"steps": 30, "cfg": 6.5, "sampler": "euler_a",      "scheduler": "normal",      "desc": "Pony XL ทั่วไป"},
    "🦄 Pony XL: High Quality (คุณภาพสูง)":  {"steps": 35, "cfg": 7.0, "sampler": "dpmpp_2m",     "scheduler": "karras",      "desc": "Pony XL Detail สูง"},
    "🦄 Pony XL: Fast (รวดเร็ว)":            {"steps": 20, "cfg": 6.0, "sampler": "euler_a",      "scheduler": "normal",      "desc": "Pony XL เร็ว"},
    "🎌 Anime: Standard (มาตรฐาน)":          {"steps": 28, "cfg": 7.0, "sampler": "euler_a",      "scheduler": "normal",      "desc": "อนิเมะทั่วไป"},
    "🎎 Anime: Flat 2D (ลายเส้นการ์ตูน)":    {"steps": 20, "cfg": 6.0, "sampler": "euler",        "scheduler": "normal",      "desc": "งาน 2D"},
    "🍡 Anime: Pastel (สีหวาน/นุ่ม)":        {"steps": 25, "cfg": 7.0, "sampler": "dpmpp_2m",     "scheduler": "karras",      "desc": "สีนุ่ม"},
    "📸 Realistic: Photo (เหมือนจริง)":       {"steps": 30, "cfg": 5.0, "sampler": "dpmpp_2m",     "scheduler": "karras",      "desc": "ภาพถ่าย"},
    "🎬 Realistic: Cinematic (ภาพยนตร์)":    {"steps": 35, "cfg": 4.0, "sampler": "dpmpp_3m_sde", "scheduler": "exponential", "desc": "งานหนัง"},
    "🧊 Realistic: 3D Render (งานปั้น 3D)":   {"steps": 28, "cfg": 6.0, "sampler": "euler_a",      "scheduler": "normal",      "desc": "งาน 3D"},
}

_SETTINGS_FILE = Path.home() / "Documents" / "AI_Studio_Workspace" / "user_settings.json"
MAX_SEED = 9007199254740991

_WMAP: Dict[str, tuple] = {
    "ms_steps":         ("steps",               25),
    "ms_cfg":           ("cfg",                 7.0),
    "ms_clip_skip":     ("clip_skip",           2),
    "ms_batch_size":    ("batch_size",          1),
    "ms_sampler":       ("sampler",             "euler_a"),
    "ms_scheduler":     ("scheduler",           "normal"),
    "ms_seed":          ("seed",                -1),
    "ms_pony":          ("enable_pony_mode",    False),
    "ms_gender_guard":  ("enable_gender_guard", True),
    "ms_anatomy_fix":   ("enable_anatomy_fix",  False),
    "ms_anti_defect":   ("enable_anti_defect",  True),
    "ms_upscale":       ("enable_upscale",      False),
    "ms_quality_boost": ("auto_quality_boost",  True),
}


def _auto_save() -> None:
    for wk, (sk, _) in _WMAP.items():
        if wk in st.session_state:
            st.session_state[sk] = st.session_state[wk]
    try:
        existing: Dict[str, Any] = {}
        if _SETTINGS_FILE.exists():
            with open(_SETTINGS_FILE, "r", encoding="utf-8") as f:
                existing = json.load(f)
        for _, (sk, _) in _WMAP.items():
            if sk in st.session_state:
                existing[sk] = st.session_state[sk]
        _SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(_SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(existing, f, indent=4, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
    except Exception as e:
        logger.warning(f"[main_settings] auto_save failed: {e}", exc_info=True)


def _apply_preset(preset_key: str) -> None:
    p = STYLE_PRESETS.get(preset_key)
    if not p:
        return
    for k in ("steps", "cfg", "sampler", "scheduler"):
        st.session_state[k] = p[k]
    for wk in ("ms_steps", "ms_cfg", "ms_sampler", "ms_scheduler"):
        st.session_state.pop(wk, None)
    st.toast(f"✅ โหลดค่า: {preset_key.split(':')[0]}")
    _auto_save()


def render_main_settings() -> None:
    """Render Main Settings panel — Steps, CFG, Sampler, Scheduler, Features, Seed"""

    # ── Pending seed handler — ต้องรันก่อน number_input render ──
    # Streamlit ห้ามแก้ widget key หลัง widget instantiate แล้วในรอบเดียวกัน
    # Pattern ถูกต้อง: เก็บใน _pending_seed → rerun → อ่านที่นี่ก่อน render
    if "_pending_seed" in st.session_state:
        st.session_state["seed"]    = st.session_state.pop("_pending_seed")
        st.session_state["ms_seed"] = st.session_state["seed"]

    # ── Style Preset ──────────────────────────────────────────────────
    st.markdown("### 🎨 Style Preset")
    preset_options = list(STYLE_PRESETS.keys())
    cur_preset = st.session_state.get("smart_config_preset", preset_options[0])
    if cur_preset not in preset_options:
        cur_preset = preset_options[0]

    selected = st.selectbox(
        "เลือก preset", options=preset_options,
        index=preset_options.index(cur_preset),
        key="ms_style_preset", label_visibility="collapsed",
        help="เลือก preset เพื่อตั้ง Steps/CFG/Sampler อัตโนมัติ",
    )
    if selected != st.session_state.get("smart_config_preset"):
        st.session_state["smart_config_preset"] = selected
        _apply_preset(selected)
        st.rerun()

    st.markdown("---")

    # ── Core Parameters ───────────────────────────────────────────────
    st.markdown("### 🎛️ พารามิเตอร์หลัก")
    _p1, _p2, _p3 = st.columns(3)

    with _p1:
        st.number_input("Steps", 1, 150,
            value=st.session_state.get("steps", 25),
            key="ms_steps", on_change=_auto_save,
            help="จำนวนรอบการสร้างภาพ (แนะนำ 20–30)")
        st.number_input("Clip Skip", 1, 4,
            value=st.session_state.get("clip_skip", 2),
            key="ms_clip_skip", on_change=_auto_save,
            help="Anime ใช้ 2, Realistic/Flux ใช้ 1")
    with _p2:
        st.number_input("CFG Scale", 1.0, 30.0, step=0.5,
            value=float(st.session_state.get("cfg", 7.0)),
            key="ms_cfg", on_change=_auto_save,
            help="ความเข้มของ prompt (แนะนำ 5–8)")
        st.number_input("Batch Size", 1, 8,
            value=st.session_state.get("batch_size", 1),
            key="ms_batch_size", on_change=_auto_save,
            help="จำนวนภาพต่อครั้ง")
    with _p3:
        _sampler_val = st.session_state.get("sampler", "euler_a")
        _sampler_idx = SAMPLERS.index(_sampler_val) if _sampler_val in SAMPLERS else 0
        st.selectbox("Sampler", SAMPLERS, index=_sampler_idx,
            key="ms_sampler", on_change=_auto_save,
            help="euler_a เร็วและสวย, dpmpp_2m คมชัดกว่า")

        _sched_val = st.session_state.get("scheduler", "normal")
        _sched_idx = SCHEDULERS.index(_sched_val) if _sched_val in SCHEDULERS else 0
        st.selectbox("Scheduler", SCHEDULERS, index=_sched_idx,
            key="ms_scheduler", on_change=_auto_save,
            help="karras นิยมที่สุด, simple ใช้กับ Flux")

    st.markdown("---")

    # ── Seed ──────────────────────────────────────────────────────────
    st.markdown("### 🎲 Seed")
    _sd1, _sd2, _sd3 = st.columns([3, 1, 1])
    with _sd1:
        st.number_input("Seed (-1 = random)", -1, MAX_SEED,
            value=int(st.session_state.get("seed", -1)),
            key="ms_seed", on_change=_auto_save,
            help="ใส่ -1 เพื่อสุ่ม, ใส่ตัวเลขเดิมเพื่อได้ภาพเดิม")
    with _sd2:
        st.markdown("&nbsp;", unsafe_allow_html=True)
        if st.button("🎲 Random", use_container_width=True, key="ms_rand_seed"):
            st.session_state["_pending_seed"] = random.randint(1, MAX_SEED)
            _auto_save(); st.rerun()
    with _sd3:
        st.markdown("&nbsp;", unsafe_allow_html=True)
        if st.button("♻️ Last", use_container_width=True, key="ms_last_seed"):
            last = st.session_state.get("last_used_seed", -1)
            if last > 0:
                st.session_state["_pending_seed"] = last
                _auto_save(); st.rerun()
            else:
                st.toast("ยังไม่มี seed ล่าสุด", icon="⚠️")

    st.markdown("---")

    # ── Feature Toggles ───────────────────────────────────────────────
    st.markdown("### 🛡️ Features")
    _f1, _f2, _f3 = st.columns(3)
    with _f1:
        st.toggle("🦄 Pony Mode",    value=st.session_state.get("enable_pony_mode",    False), key="ms_pony",         on_change=_auto_save, help="ปรับ quality tags อัตโนมัติสำหรับโมเดล Pony XL")
        st.toggle("👥 Gender Guard", value=st.session_state.get("enable_gender_guard", True),  key="ms_gender_guard", on_change=_auto_save, help="ป้องกันเพศตัวละครสลับกัน")
    with _f2:
        st.toggle("🩺 Anatomy Fix",  value=st.session_state.get("enable_anatomy_fix",  False), key="ms_anatomy_fix",  on_change=_auto_save, help="เพิ่ม negative tags สำหรับมือ/นิ้ว/ร่างกายผิดรูป")
        st.toggle("🛡️ Anti-Defect", value=st.session_state.get("enable_anti_defect",  True),  key="ms_anti_defect",  on_change=_auto_save, help="เพิ่ม negative tags ทั่วไปสำหรับภาพคุณภาพต่ำ")
    with _f3:
        st.toggle("📈 Upscale",       value=st.session_state.get("enable_upscale",      False), key="ms_upscale",      on_change=_auto_save, help="ขยายภาพหลังสร้าง")
        st.toggle("✨ Quality Boost", value=st.session_state.get("auto_quality_boost",  True),  key="ms_quality_boost",on_change=_auto_save, help="เพิ่ม quality tags อัตโนมัติ")

    st.markdown("---")

    # ── Reset ─────────────────────────────────────────────────────────
    if st.button("🔄 Reset ทั้งหมด", key="ms_reset_all"):
        defaults = {
            "steps": 25, "cfg": 7.0, "clip_skip": 2, "batch_size": 1,
            "seed": -1, "sampler": "euler_a", "scheduler": "normal",
            "enable_pony_mode": False, "enable_gender_guard": True,
            "enable_anatomy_fix": False, "enable_anti_defect": True,
            "enable_upscale": False, "auto_quality_boost": True,
        }
        for k, v in defaults.items():
            st.session_state[k] = v
        for wk in _WMAP:
            st.session_state.pop(wk, None)
        _auto_save()
        st.rerun()

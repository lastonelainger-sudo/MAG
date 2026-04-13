# pages/settings/tab_model.py — TAB 2 🤖 โมเดล
# Extracted from pages/04_Settings.py lines 682–801

import streamlit as st
from pages.settings._helpers import auto_save


def render() -> None:
    """Render TAB 2 — Model & LoRA selection"""
    from core.settings_model import (
        _TYPE_META, _detect_model_type, _apply_model_preset,
        _cb_model_changed, _check_comfy, _get_models, _get_loras,
    )

    # ── ComfyUI Connection ────────────────────────────────────────────
    st.markdown("### 🔌 ComfyUI Connection")

    _root_val = st.session_state.get("comfyui_root_path", "")
    _root_input = st.text_input(
        "📁 ComfyUI Path",
        value=_root_val,
        key="comfyui_root_path_input",
        placeholder=r"เช่น C:\ComfyUI_windows_portable\ComfyUI",
        help="Path หลักของ ComfyUI — ใช้สำหรับหารูป Preview ของโมเดลและ LoRA",
    )
    if _root_input != _root_val:
        st.session_state["comfyui_root_path"] = _root_input
        auto_save()

    _cc1, _cc2, _cc3 = st.columns([2, 1, 1])
    with _cc1:
        st.text_input(
            "Host", value=st.session_state.get("comfy_host", "127.0.0.1"),
            key="comfy_host_input",
            help="IP หรือ hostname ของ ComfyUI (ปกติ 127.0.0.1 ถ้าใช้เครื่องเดียวกัน)",
            on_change=lambda: (
                st.session_state.update({"comfy_host": st.session_state["comfy_host_input"]}),
                auto_save()
            ),
        )
    with _cc2:
        st.number_input(
            "Port", 1024, 65535, value=int(st.session_state.get("comfy_port", 8188)),
            key="comfy_port_input",
            help="พอร์ตของ ComfyUI (ค่าเริ่มต้น 8188)",
            on_change=lambda: (
                st.session_state.update({"comfy_port": st.session_state["comfy_port_input"]}),
                auto_save()
            ),
        )
    with _cc3:
        st.markdown("&nbsp;", unsafe_allow_html=True)
        if st.button("🔌 ทดสอบ", use_container_width=True, help="ทดสอบการเชื่อมต่อกับ ComfyUI — ต้องเปิด ComfyUI ก่อน"):
            ok, _ = _check_comfy()
            st.success("✅ เชื่อมต่อสำเร็จ!") if ok else st.error("❌ เชื่อมต่อไม่ได้")

    st.markdown("---")

    # ── Model Selection ───────────────────────────────────────────────
    st.markdown("### 🤖 เลือกโมเดล")

    _models    = _get_models()
    _cur_model = st.session_state.get("selected_model", "")

    if _models:
        _idx = _models.index(_cur_model) if _cur_model in _models else 0
        st.selectbox(
            "โมเดล (จาก ComfyUI)", _models, index=_idx, key="model_select_input",
            on_change=_cb_model_changed,
            help="เลือกโมเดล → Auto-detect ชนิดและปรับ Quality/Neg อัตโนมัติ",
        )
    else:
        st.info("⚠️ ไม่พบโมเดลจาก ComfyUI — พิมพ์ชื่อเองได้เลย หรือเชื่อมต่อ ComfyUI แล้วรีโหลด")
        _manual_model = st.text_input(
            "ชื่อโมเดล (พิมพ์เอง)", value=_cur_model, key="model_manual_input",
            placeholder="เช่น v1-5-pruned.safetensors",
        )
        if _manual_model != _cur_model:
            st.session_state["selected_model"] = _manual_model
            _apply_model_preset(_manual_model)

    # Auto-detect badge
    _show_model = st.session_state.get("model_select_input", _cur_model) or _cur_model
    if _show_model:
        _mtype = _detect_model_type(_show_model)
        _ico, _lbl, _bg, _fc = _TYPE_META.get(_mtype, _TYPE_META["unknown"])
        st.markdown(
            f'<div style="display:inline-block;margin:4px 0 8px;">'
            f'<span style="padding:3px 14px;border-radius:8px;background:{_bg};'
            f'color:{_fc};font-size:.82rem;">{_ico} {_lbl} </span></div>',
            unsafe_allow_html=True,
        )

    st.markdown("---")

    # ── LoRA Selection ────────────────────────────────────────────────
    st.markdown("### ✨ LoRA")
    st.caption("เลือกได้ 2 LoRA — ถ้าไม่มีรายการจาก ComfyUI ให้พิมพ์ชื่อไฟล์เองในช่อง")

    _loras_from_comfy = _get_loras()
    _lora_opts = ["None"] + _loras_from_comfy

    # ── LoRA 1 ───────────────────────────────────────────────────────
    st.markdown("**LoRA 1**")
    _la1, _lb1 = st.columns([3, 1])
    with _la1:
        if _loras_from_comfy:
            _cur1 = st.session_state.get("selected_lora", "None")
            _idx1 = _lora_opts.index(_cur1) if _cur1 in _lora_opts else 0
            def _cb_lora1():
                st.session_state["selected_lora"] = st.session_state.get("lora1_select", "None")
                auto_save()
            st.selectbox("LoRA 1", _lora_opts, index=_idx1,
                         key="lora1_select", on_change=_cb_lora1, label_visibility="collapsed")
        else:
            _m1 = st.text_input("LoRA 1 (พิมพ์เอง)", value=st.session_state.get("selected_lora", "None"),
                                 key="lora1_manual", placeholder="None หรือชื่อไฟล์ .safetensors",
                                 label_visibility="collapsed")
            if _m1 != st.session_state.get("selected_lora", "None"):
                st.session_state["selected_lora"] = _m1
                auto_save()
    with _lb1:
        st.number_input("Strength 1", 0.0, 2.0, step=0.05,
                        key="lora_strength_input", on_change=auto_save, label_visibility="collapsed",
                        help="ความแรงของ LoRA 1 — 0.8 เหมาะสม, >1.0 อาจทำให้ภาพผิดรูป")

    # ── LoRA 2 ───────────────────────────────────────────────────────
    st.markdown("**LoRA 2**")
    _la2, _lb2 = st.columns([3, 1])
    with _la2:
        if _loras_from_comfy:
            _cur2 = st.session_state.get("selected_lora2", "None")
            _idx2 = _lora_opts.index(_cur2) if _cur2 in _lora_opts else 0
            def _cb_lora2():
                st.session_state["selected_lora2"] = st.session_state.get("lora2_select", "None")
                auto_save()
            st.selectbox("LoRA 2", _lora_opts, index=_idx2,
                         key="lora2_select", on_change=_cb_lora2, label_visibility="collapsed")
        else:
            _m2 = st.text_input("LoRA 2 (พิมพ์เอง)", value=st.session_state.get("selected_lora2", "None"),
                                 key="lora2_manual", placeholder="None หรือชื่อไฟล์ .safetensors",
                                 label_visibility="collapsed")
            if _m2 != st.session_state.get("selected_lora2", "None"):
                st.session_state["selected_lora2"] = _m2
                auto_save()
    with _lb2:
        st.number_input("Strength 2", 0.0, 2.0, step=0.05,
                        key="lora_strength2_input", on_change=auto_save, label_visibility="collapsed",
                        help="ความแรงของ LoRA 2 — 0.8 เหมาะสม, >1.0 อาจทำให้ภาพผิดรูป")

    if not _loras_from_comfy:
        st.caption("💡 เปิด ComfyUI แล้วกด ทดสอบ ด้านบน เพื่อโหลดรายการ LoRA อัตโนมัติ")

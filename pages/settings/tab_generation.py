# pages/settings/tab_generation.py — TAB 1 ⚙️ การสร้าง
# Extracted from pages/04_Settings.py lines 283–681

import random
import streamlit as st

from pages.settings._constants import (
    SIZE_PRESETS, CONFIG_STYLES, _CONFIG_PRESET_SYNC,
    SAMPLERS, SCHEDULERS, LATENT_UPSCALE_METHODS, MAX_SEED,
)
from pages.settings._helpers import auto_save, _qcn_save


def render() -> None:
    """Render TAB 1 — Generation settings"""

    # ── Smart Config Preset ───────────────────────────────────────────
    st.markdown("### ⚡ Config Preset")
    _cs_now = st.session_state.get("smart_config_preset", "Manual")
    _cs_main   = [k for k in CONFIG_STYLES if k != "Manual"]
    _cs_manual = ["Manual"]

    for _cs_row in [_cs_main, _cs_manual]:
        _cs_cols = st.columns(len(_cs_row))
        for i, cs_name in enumerate(_cs_row):
            with _cs_cols[i]:
                _cs_info = CONFIG_STYLES[cs_name]
                _cs_q_now = st.session_state.get("sp_quality", "anime")
                _cs_sync  = _CONFIG_PRESET_SYNC.get(cs_name, {})
                _cs_q_target = _cs_sync.get("sp_quality", _cs_q_now)
                _cs_badge = " 🔄" if _cs_q_target != _cs_q_now else ""
                if st.button(
                    f"{cs_name}{_cs_badge}",
                    key=f"csp_{cs_name}",
                    type="primary" if _cs_now == cs_name else "secondary",
                    use_container_width=True,
                    help=f"{_cs_info['desc']}" + (f" → สไตล์: {_cs_q_target}" if _cs_badge else ""),
                ):
                    st.session_state["smart_config_preset"] = cs_name
                    if _cs_info["steps"] is not None:
                        st.session_state["steps"]     = _cs_info["steps"]
                        st.session_state["cfg"]       = _cs_info["cfg"]
                        st.session_state["sampler"]   = _cs_info["sampler"]
                        st.session_state["scheduler"] = _cs_info["scheduler"]
                        for _wk in ("steps_input", "cfg_input", "sampler_input", "scheduler_input"):
                            st.session_state.pop(_wk, None)
                    # sync sp_quality + neg preset อัตโนมัติ
                    if cs_name in _CONFIG_PRESET_SYNC:
                        from core.settings_model import build_neg_from_presets
                        _sync_q   = _CONFIG_PRESET_SYNC[cs_name]["sp_quality"]
                        _sync_neg = _CONFIG_PRESET_SYNC[cs_name]["sp_neg_preset"]
                        st.session_state["sp_quality"] = _sync_q
                        _base_keys = {"none","pony","anime","realistic","xl_base"}
                        _cur_neg = list(st.session_state.get("sp_neg_presets", []))
                        _cur_neg = [k for k in _cur_neg if k not in _base_keys]
                        if _sync_neg != "none":
                            _cur_neg.insert(0, _sync_neg)
                        st.session_state["sp_neg_presets"] = _cur_neg
                        build_neg_from_presets()
                    _qcn_save()
                    st.rerun()

    st.markdown("---")

    # ── Size Presets ───────────────────────────────────────────────────
    st.markdown("### 📐 ขนาดรูป")
    st.caption("⚡ Quick — 3 แบบยอดนิยม")

    _popular_presets = [
        next(p for p in SIZE_PRESETS if p["name"] == "จตุรัส M"),
        next(p for p in SIZE_PRESETS if p["name"] == "แนวตั้ง M"),
        next(p for p in SIZE_PRESETS if p["name"] == "แนวนอน M"),
    ]
    _pcols = st.columns(3)
    for _pi, _gp in enumerate(_popular_presets):
        with _pcols[_pi]:
            _sel = (st.session_state.get("width") == _gp["w"] and
                    st.session_state.get("height") == _gp["h"])
            _lbl = f"{_gp['icon']} {_gp['name']}  {_gp['w']}×{_gp['h']}"
            if st.button(_lbl, key=f"sz_pop_{_pi}",
                         type="primary" if _sel else "secondary",
                         use_container_width=True,
                         help=f"{_gp['desc']} [{_gp['vram']}]"):
                st.session_state["width"]  = _gp["w"]
                st.session_state["height"] = _gp["h"]
                st.session_state.pop("width_input", None)
                st.session_state.pop("height_input", None)
                auto_save()
                st.rerun()

    with st.expander("📦 ดู Presets ทั้งหมด (12 แบบ)"):
        _grp_defs = [
            ("🟢 S — เร็ว / VRAM ต่ำ",  [p for p in SIZE_PRESETS if p["vram"] == "LOW"]),
            ("🔵 M — สมดุล",             [p for p in SIZE_PRESETS if p["vram"] == "MED"]),
            ("🔴 L — HD / VRAM สูง",     [p for p in SIZE_PRESETS if p["vram"] == "HIGH"]),
            ("🦄 Pony",                  [p for p in SIZE_PRESETS if "PONY" in p["vram"]]),
        ]
        for _grp_label, _grp_presets in _grp_defs:
            if not _grp_presets:
                continue
            st.caption(f"**{_grp_label}**")
            _ncols = min(len(_grp_presets), 3)
            _gcols = st.columns(_ncols)
            for _gi, _gp in enumerate(_grp_presets):
                with _gcols[_gi % _ncols]:
                    _sel = (st.session_state.get("width") == _gp["w"] and
                            st.session_state.get("height") == _gp["h"])
                    _lbl = f"{_gp['icon']} {_gp['name']}  {_gp['w']}×{_gp['h']}"
                    if st.button(_lbl, key=f"sz_{_gp['vram']}_{_gi}",
                                 type="primary" if _sel else "secondary",
                                 use_container_width=True,
                                 help=f"{_gp['desc']} [{_gp['vram']}]"):
                        st.session_state["width"]  = _gp["w"]
                        st.session_state["height"] = _gp["h"]
                        st.session_state.pop("width_input", None)
                        st.session_state.pop("height_input", None)
                        auto_save()
                        st.rerun()

    st.caption("หรือตั้งเอง:")
    _sz1, _sz2 = st.columns(2)
    _sz1.number_input("กว้าง (px)", 64, 2048, step=64,
                      key="width_input", on_change=auto_save,
                      help="ความกว้างของภาพเป็น pixel — ต้องหารด้วย 64 ลงตัว")
    _sz2.number_input("สูง (px)", 64, 2048, step=64,
                      key="height_input", on_change=auto_save,
                      help="ความสูงของภาพเป็น pixel — ต้องหารด้วย 64 ลงตัว")

    st.markdown("---")

    # ── Core Params ───────────────────────────────────────────────────
    st.markdown("### 🎛️ พารามิเตอร์หลัก")
    _p1, _p2, _p3 = st.columns(3)
    with _p1:
        st.number_input("Steps", 1, 150,
                        key="steps_input", on_change=auto_save,
                        help="จำนวนรอบการสร้างภาพ — มากขึ้น = คมชัดขึ้น แต่ช้ากว่า (แนะนำ 20-30)")
        st.number_input("Clip Skip", 1, 4,
                        key="clip_skip_input", on_change=auto_save,
                        help="ข้าม layer สุดท้ายของ CLIP — Anime ใช้ 2, Realistic/Flux ใช้ 1")
    with _p2:
        st.number_input("CFG Scale", 1.0, 30.0, step=0.5,
                        key="cfg_input", on_change=auto_save,
                        help="ความเข้มของ prompt — สูง = ตรงกับ prompt แต่แข็ง, ต่ำ = อิสระกว่า (แนะนำ 5-8)")
        st.number_input("Batch Size", 1, 8,
                        key="batch_size_input", on_change=auto_save,
                        help="จำนวนภาพต่อครั้ง — มากขึ้นใช้ VRAM มากขึ้น")
    with _p3:
        st.selectbox("Sampler", SAMPLERS,
                     key="sampler_input", on_change=auto_save,
                     help="วิธีคำนวณภาพ — euler_a เร็วและสวย, dpmpp_2m คมชัดกว่า, ddim ใช้กับ inpaint")
        st.selectbox("Scheduler", SCHEDULERS,
                     key="scheduler_input", on_change=auto_save,
                     help="ตารางลด noise — karras นิยมที่สุด, normal ใช้ทั่วไป, simple ใช้กับ Flux")

    st.markdown("---")

    # ── Seed ──────────────────────────────────────────────────────────
    st.markdown("### 🎲 Seed")
    _sd1, _sd2, _sd3 = st.columns([3, 1, 1])
    with _sd1:
        st.number_input("Seed (-1 = random)", -1, MAX_SEED,
                        key="seed_input", on_change=auto_save,
                        help="ตัวเลขสุ่มภาพ — ใส่ -1 เพื่อสุ่มใหม่ทุกครั้ง, ใส่ตัวเลขเดิมเพื่อได้ภาพเดิม")
    with _sd2:
        st.markdown("&nbsp;", unsafe_allow_html=True)
        if st.button("🎲 Random", use_container_width=True, help="สุ่ม seed ใหม่แบบสุ่ม"):
            st.session_state["_pending_seed"] = random.randint(1, MAX_SEED)
            auto_save()
            st.rerun()
    with _sd3:
        st.markdown("&nbsp;", unsafe_allow_html=True)
        if st.button("♻️ Last", use_container_width=True, help="ใช้ seed ล่าสุดที่เคยสร้างภาพ"):
            last = st.session_state.get("last_used_seed", -1)
            if last > 0:
                st.session_state["_pending_seed"] = last
                auto_save()
                st.rerun()
            else:
                st.toast("ยังไม่มี seed ล่าสุด", icon="⚠️")

    st.markdown("---")

    # ── Feature Toggles ───────────────────────────────────────────────
    st.markdown("### 🛡️ Features")
    _f1, _f2, _f3 = st.columns(3)
    with _f1:
        st.toggle("🦄 Pony Mode",    value=st.session_state.get("enable_pony_mode", False),  key="pony_input",         on_change=auto_save, help="เปิด/ปิด Pony Mode — ปรับ quality tags สำหรับโมเดล Pony XL\n\n✅ เปิด → ใช้ score_9, score_8_up ใน prompt\n❌ ปิด → ใช้ quality tags ตามที่ตั้งค่าไว้ใน TAB สไตล์ภาพ")
        st.toggle("👥 Gender Guard", value=st.session_state.get("enable_gender_guard", True), key="gender_guard_input", on_change=auto_save, help="ป้องกันเพศตัวละครสลับกัน — ใส่ tag เพศชัดเจนอัตโนมัติ")
    with _f2:
        st.toggle("🩺 Anatomy Fix",  value=st.session_state.get("enable_anatomy_fix", False), key="anatomy_fix_input",  on_change=auto_save, help="แก้ปัญหากายวิภาค — เพิ่ม negative tags สำหรับมือ/นิ้ว/ร่างกายผิดรูป")
        st.toggle("🛡️ Anti-Defect", value=st.session_state.get("enable_anti_defect", False),  key="anti_defect_input",  on_change=auto_save, help="ป้องกันภาพเสีย — เพิ่ม negative tags ทั่วไปสำหรับภาพคุณภาพต่ำ")
    with _f3:
        st.toggle("📈 Upscale",      value=st.session_state.get("enable_upscale", False),     key="upscale_input",      on_change=auto_save, help="ขยายภาพหลังสร้าง — ต้องการ VRAM และเวลาเพิ่มขึ้น")
        if st.session_state.get("enable_upscale", False):
            _cur_method = st.session_state.get("upscale_method", "bislerp")
            _cur_idx    = LATENT_UPSCALE_METHODS.index(_cur_method) if _cur_method in LATENT_UPSCALE_METHODS else 0
            st.selectbox(
                "🔍 Upscale Method",
                options=LATENT_UPSCALE_METHODS,
                index=_cur_idx,
                key="upscale_method_input",
                on_change=auto_save,
                help=(
                    "**bislerp** — คุณภาพดีที่สุด (แนะนำ) \n"
                    "**bilinear** — เร็วกว่าเล็กน้อย คุณภาพใกล้เคียง bislerp \n"
                    "**nearest-exact** — เร็วที่สุด แต่ภาพ blocky \n"
                    "**area** — เหมาะ downscale มากกว่า upscale \n"
                    "**bicubic** — smooth แต่อาจ blur เล็กน้อย"
                ),
            )
        st.toggle("✨ Quality Boost", value=st.session_state.get("auto_quality_boost", False), key="quality_boost_input", on_change=auto_save, help="เพิ่ม quality tags อัตโนมัติ — เช่น masterpiece, best quality")

    st.markdown("---")

    # ── Auto Prompt Injection ─────────────────────────────────────────
    st.markdown("### 🚀 ออโต้เพิ่ม Prompt")
    st.caption(
        "ควบคุมว่า ระบบจะแอบเพิ่ม Tag/Prompt อะไรให้อัตโนมัติบ้าง — "
        "เปิดปิดได้ทีละตัว ไม่กระทบ tag ที่คุณพิมพ์เองโดยตรง"
    )

    # กลุ่ม 1 — ขึ้นกับ Quality Preset
    st.markdown("**🎨 ขึ้นกับ Quality Preset ใน Tab สไตล์ภาพ**")
    st.caption("⚠️ ต้องเลือก Quality Preset ใน 🎨 สไตล์ภาพก่อน — toggle นี้แค่ควบคุมว่าจะนำ preset ที่เลือกไปใส่ prompt หรือเปล่า ไม่ได้เพิ่ม tag เองลอยๆ")
    _ap1, _ap2 = st.columns(2)
    with _ap1:
        st.toggle(
            "✨ Quality Tags อัตโนมัติ",
            value=st.session_state.get("ai_inject_quality", False),
            key="ai_inject_quality_input",
            on_change=auto_save,
            help=(
                "📋 ต้องการ: เลือก Quality Preset ใน 🎨 สไตล์ภาพก่อน\n\n"
                "Toggle นี้ไม่ได้เพิ่ม tag เอง — แค่เปิด/ปิดการนำ Quality Preset\n"
                "ที่คุณเลือกไว้ (เช่น Pony XL / Anime / Realistic) ไปใส่ใน prompt\n\n"
                "✅ เปิด → ใส่ tokens จาก preset ที่เลือก (เช่น score_9, masterpiece)\n"
                "❌ ปิด → ไม่ใส่ quality tokens เลย แม้จะเลือก preset ไว้แล้ว\n\n"
                "💡 ปิดเมื่อต้องการพิมพ์ quality tags เองทั้งหมด"
            ),
        )
    with _ap2:
        st.toggle(
            "🏷️ Rating Marker อัตโนมัติ",
            value=st.session_state.get("ai_inject_rating", False),
            key="ai_inject_rating_input",
            on_change=auto_save,
            help=(
                "📋 ต้องการ: เลือก Quality Preset ใน 🎨 สไตล์ภาพก่อน\n\n"
                "ใส่ rating tag ลงใน prompt ตาม Rating ที่ตั้งค่าในหน้า Tags\n"
                "(เช่น rating_safe, rating_explicit, rating_questionable)\n\n"
                "✅ เปิด → ใส่ rating marker อัตโนมัติ\n"
                "❌ ปิด → ไม่ใส่ rating marker (เหมาะกับโมเดลที่ไม่ต้องการ rating tag)"
            ),
        )

    st.markdown("---")

    # กลุ่ม 2 — ขึ้นกับจำนวนตัวละคร
    st.markdown("**👥 ขึ้นกับจำนวนตัวละครใน Tags Studio**")
    st.caption("สองตัวนี้ทำงานตาม mode อัตโนมัติ — Solo Block ทำงานเฉพาะโหมด 1 คน, Body Separator ทำงานเฉพาะโหมด 2+ คน")
    _am1, _am2 = st.columns(2)
    with _am1:
        st.toggle(
            "🧍 Solo Block (คนเดียว)",
            value=st.session_state.get("ai_inject_solo_block", False),
            key="ai_inject_solo_block_input",
            on_change=auto_save,
            help=(
                "📋 ทำงานเฉพาะ: โหมด Solo (ตัวละคร 1 คน)\n\n"
                "ใส่ negative tags ป้องกันไม่ให้โมเดลวาดตัวละครเพิ่มโดยไม่ตั้งใจ\n"
                "(เช่น ขอ 1 คน แต่ได้ 2 คน)\n\n"
                "✅ เปิด → บล็อก extra character อัตโนมัติ (แนะนำ)\n"
                "❌ ปิด → ปิด (ใช้เมื่อต้องการให้โมเดลเพิ่มตัวละครเองได้)"
            ),
        )
    with _am2:
        st.toggle(
            "🎬 Body Separator (หลายคน)",
            value=st.session_state.get("ai_inject_body_sep", False),
            key="ai_inject_body_sep_input",
            on_change=auto_save,
            help=(
                "📋 ทำงานเฉพาะ: โหมด Couple / Group (2+ คน)\n\n"
                "ใส่ negative tags ป้องกันร่างกายตัวละครปนกัน\n"
                "(เช่น แขน/ขาของคนหนึ่งไปเป็นของอีกคน)\n\n"
                "✅ เปิด → ใส่ body separator อัตโนมัติ (แนะนำสำหรับ 2+ คน)\n"
                "❌ ปิด → ปิด (ใช้เมื่อเลือก Negative Preset ครอบคลุมอยู่แล้ว)"
            ),
        )

    st.markdown("---")

    # กลุ่ม 3 — ขึ้นกับ Negative Preset และ Tags
    st.markdown("**🚫 ขึ้นกับ Negative Preset และ Tags ที่เลือก**")
    st.caption("⚠️ Pony Score Negative ต้องเลือก Pony Negative Preset ก่อน — ถ้าไม่ได้เลือก Pony preset toggle นี้ไม่มีผลเลย")
    _an1, _an2 = st.columns(2)
    with _an1:
        st.toggle(
            "🎯 Pony Score Negative",
            value=st.session_state.get("ai_inject_pony_score_neg", False),
            key="ai_inject_pony_score_neg_input",
            on_change=auto_save,
            help=(
                "📋 ต้องการ: เลือก Pony Negative Preset ใน 🚫 Negative ก่อน\n\n"
                "กรอง score_6, score_5, score_4, score_3 ออกจาก Pony Preset\n"
                "Toggle นี้ไม่เพิ่มอะไรเอง — แค่กรองออกจาก preset ที่เลือกไว้\n\n"
                "✅ เปิด → กรอง score ต่ำออกจาก Pony Negative Preset\n"
                "❌ ปิด → ใช้ Pony Negative Preset ครบตามเดิม (default)"
            ),
        )
        st.toggle(
            "👩 Gender Softness Negative",
            value=st.session_state.get("ai_inject_gender_neg", False),
            key="ai_inject_gender_neg_input",
            on_change=auto_save,
            help=(
                "📋 ทำงานเฉพาะ: มีตัวละครหญิง + โหมด Couple/Group\n\n"
                "ใส่ negative tags ป้องกันตัวละครหญิงดู masculine เกินไป\n\n"
                "✅ เปิด → ป้องกันตัวละครหญิงดูแมนเกิน (แนะนำ)\n"
                "❌ ปิด → ปิด (ใช้เมื่อต้องการตัวละครหญิง strong/muscular)"
            ),
        )
        st.toggle(
            "🌸 Female Softness (ระดับ)",
            value=st.session_state.get("sp_female_softness_neg", False),
            key="sp_female_softness_neg_input",
            on_change=auto_save,
            help=(
                "📋 ทำงานร่วมกับ: Gender Softness Negative ต้องเปิดด้วย\n\n"
                "ปรับระดับ softness ของตัวละครหญิง\n"
                "ถ้าปิด — ยังใส่ gender neg ตามปกติแต่ไม่มี softness layer\n\n"
                "✅ เปิด → เพิ่ม softness layer (ผิวนุ่ม ท่าทางอ่อนหวาน)\n"
                "❌ ปิด → gender neg พื้นฐานเท่านั้น"
            ),
        )
    with _an2:
        st.toggle(
            "🤰 Belly/Pregnancy Guard",
            value=st.session_state.get("ai_inject_belly_neg", False),
            key="ai_inject_belly_neg_input",
            on_change=auto_save,
            help=(
                "📋 ทำงานเฉพาะ: มี cum-related tag อยู่ใน Tags Studio\n\n"
                "ถ้าเลือก tag ที่เกี่ยวกับ cum แต่ไม่ได้เลือก pregnancy tag —\n"
                "ระบบจะใส่ negative tags ป้องกันท้องโตที่ไม่ต้องการโดยอัตโนมัติ\n\n"
                "✅ เปิด → ป้องกันท้องโตอัตโนมัติ (แนะนำ)\n"
                "❌ ปิด → ปิด"
            ),
        )

    st.markdown("**⚡ พฤติกรรมการส่ง Prompt**")
    _as1, _as2 = st.columns(2)
    with _as1:
        st.toggle(
            "🔄 Auto-Send Prompt ทันที",
            value=st.session_state.get("sp_auto_send", True),
            key="sp_auto_send_input",
            on_change=auto_save,
            help=(
                "ควบคุมว่าเมื่อเลือก Tag ในหน้า Tags Studio แล้ว จะ push prompt ไปหน้า Home ทันทีหรือไม่\n\n"
                "✅ เปิด → เปลี่ยน tag แล้ว prompt อัปเดตทันทีทุกครั้ง\n"
                "❌ ปิด → ต้องกดปุ่ม 🚀 ส่ง เองด้วยตัวเอง (ควบคุมได้มากขึ้น)"
            ),
        )
    with _as2:
        _auto_on_count = sum([
            st.session_state.get("ai_inject_quality", False),
            st.session_state.get("ai_inject_rating", False),
            st.session_state.get("ai_inject_body_sep", False),
            st.session_state.get("ai_inject_solo_block", False),
            st.session_state.get("ai_inject_pony_score_neg", False),
            st.session_state.get("ai_inject_gender_neg", False),
            st.session_state.get("ai_inject_belly_neg", False),
            st.session_state.get("sp_female_softness_neg", False),
        ])
        st.info(
            f"🔢 ออโต้ที่เปิดอยู่: **{_auto_on_count} / 8 รายการ**\n\n"
            "💡 ทุกตัวเลือกนี้ทำงานเบื้องหลัง — ไม่มีผลต่อ tag ที่คุณพิมพ์เองโดยตรง"
        )

    st.markdown("---")

    # ── Reset ─────────────────────────────────────────────────────────
    if st.button("🔄 Reset ทั้งหมด", key="gen_reset", help="คืนค่า Steps, CFG, Sampler, Features และ Auto Prompt ทั้งหมดกลับเป็นค่าเริ่มต้น"):
        for sk, dv in [
            ("width", 512), ("height", 768), ("steps", 25), ("cfg", 7.0), ("seed", -1),
            ("clip_skip", 2), ("sampler", "euler_a"), ("scheduler", "normal"), ("batch_size", 1),
            ("enable_pony_mode", False), ("enable_gender_guard", True),
            ("enable_anatomy_fix", False), ("enable_anti_defect", False),
            ("enable_upscale", False), ("auto_quality_boost", False),
            ("ai_inject_quality", False), ("ai_inject_rating", False),
            ("ai_inject_body_sep", False), ("ai_inject_solo_block", False),
            ("ai_inject_pony_score_neg", False), ("ai_inject_gender_neg", False),
            ("ai_inject_belly_neg", False), ("sp_female_softness_neg", False), ("sp_auto_send", True),
        ]:
            st.session_state[sk] = dv
        for _wk in ("steps_input", "cfg_input", "sampler_input", "scheduler_input",
                    "clip_skip_input", "batch_size_input", "seed_input",
                    "width_input", "height_input"):
            st.session_state.pop(_wk, None)
        auto_save()
        st.rerun()

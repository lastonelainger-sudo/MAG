# pages/settings/tab_quality.py — TAB 3 🎨 สไตล์+กล้อง
# Extracted from pages/04_Settings.py lines 802–1081

import streamlit as st
import core.persist as persist
from pages.settings._helpers import _qcn_save, _purge_tags_above_rating

try:
    from core.tags_const import QUALITY_PRESETS
except ImportError:
    QUALITY_PRESETS = {}

# ── Camera label map ─────────────────────────────────────────────────
_CAM_LABEL_MAP = {
    "auto": "🎯 Auto", "full_body": "🧍 Full Body", "upper_body": "👕 ครึ่งบน",
    "cowboy_shot": "🤠 Cowboy", "portrait": "🖼️ Portrait", "close_up": "🔍 Close Up",
    "macro": "🔬 Macro", "wide_shot": "🌅 Wide Shot",
    "eye_level": "👀 Eye Level", "front_view": "⬜ หน้าตรง", "three_quarter": "🔷 3/4",
    "side_view": "↔️ Side", "from_behind": "↩️ From Behind", "from_below": "⬆️ From Below",
    "bird_eye": "🐦 Bird Eye", "dutch_angle": "📐 Dutch", "over_shoulder": "🫱 Over Shoulder",
    "pov": "👁️ POV", "cinematic": "🎬 Cinematic", "eye_contact": "👁️ Eye Contact",
    "looking_away": "↗️ Looking Away", "looking_down": "👇 Looking Down", "looking_up": "👆 Looking Up",
    "viewer_pov": "🎭 Viewer POV", "mirror": "🪞 Mirror", "selfie": "🤳 Selfie",
    "focus_face": "😊 เน้นหน้า", "focus_chest": "👙 เน้นหน้าอก", "focus_ass": "🍑 เน้นก้น",
    "focus_legs": "🦵 เน้นขา", "focus_feet": "🦶 เน้นเท้า", "focus_groin": "🔞 เน้นจุดซ่อน",
}

_Q_LABEL_MAP = {
    "pony_xl": "Pony XL", "anime": "Anime", "realistic": "Realistic",
    "xl_base": "SDXL", "flux": "Flux", "pony_nsfw": "Pony 18+",
    "pony_realistic": "Pony 3D", "pony_real_nsfw": "Pony 3D 18+",
    "pony_cartoon": "Pony Cartoon", "pony_furry": "Pony Furry",
    "nai_v3": "NAI v3", "illustrious": "Illustrious XL",
    "none": "ไม่ใช้", "custom": "Custom",
}
_Q_ICON_MAP = {
    "pony_xl": "🐴", "anime": "🎨", "realistic": "📷",
    "xl_base": "⚡", "flux": "⚗️", "pony_nsfw": "🔞",
    "pony_realistic": "📷", "pony_real_nsfw": "🔥",
    "pony_cartoon": "🎠", "pony_furry": "🦊",
    "nai_v3": "🎀", "illustrious": "🌟",
    "none": "⬜", "custom": "✏️",
}
_Q_COLOR_MAP = {
    "pony_xl": "#a855f7", "anime": "#ec4899", "realistic": "#3b82f6",
    "xl_base": "#f59e0b", "flux": "#10b981", "pony_nsfw": "#ef4444",
    "pony_realistic": "#06b6d4", "pony_real_nsfw": "#dc2626",
    "pony_cartoon": "#8b5cf6", "pony_furry": "#f97316",
    "nai_v3": "#ec4899", "illustrious": "#fbbf24",
    "none": "#6b7280", "custom": "#64748b",
}
_ALL_Q_KEYS = set(_Q_LABEL_MAP.keys())


def render() -> None:
    """Render TAB 3 — Quality style + camera settings"""
    _q_now       = st.session_state.get("sp_quality", "anime")
    _c_now       = st.session_state.get("sp_camera", "auto")
    _gr_now      = st.session_state.get("sp_global_rating", "sfw")
    _sel_label   = _Q_LABEL_MAP.get(_q_now, _q_now)
    _sel_icon    = _Q_ICON_MAP.get(_q_now, "❓")
    _sel_color   = _Q_COLOR_MAP.get(_q_now, "#6b7280")
    _is_q_sel    = _q_now in _ALL_Q_KEYS
    _cam_lbl_now = _CAM_LABEL_MAP.get(_c_now, f"📷 {_c_now}")

    # ── STATUS BAR + RATING ─────────────────────────────────────────
    _q_ok_color = _sel_color if _is_q_sel else "#475569"
    _rcols_top = st.columns([3, 1, 1, 1])
    with _rcols_top[0]:
        st.markdown(
            f'<div style="display:flex;align-items:center;gap:8px;padding:6px 10px;'
            f'background:#0f172a;border:1px solid rgba(255,255,255,.07);border-radius:8px;">'
            f'<span style="font-size:1.2rem;">{_sel_icon}</span>'
            f'<div>'
            f'<div style="font-size:.82rem;font-weight:700;color:{_q_ok_color};line-height:1.2;">'
            f'{"🎨 " + _sel_label if _is_q_sel else "⚠️ ยังไม่เลือกสไตล์"}'
            f'</div>'
            f'<div style="font-size:.68rem;color:#475569;">{_cam_lbl_now}</div>'
            f'</div></div>',
            unsafe_allow_html=True,
        )
    for _rv, _rlbl, _rhelp in [
        ("sfw",   "🟢 Safe", "เห็นเฉพาะ Safe (G-PG13)\\n❌ ห้าม: เปลือย, โป๊, เซ็กซ์"),
        ("ecchi", "🟡 15+",  "เซ็กซี่ไม่ถึงโป้\\n✅ อนุญาต: สยิว, ชุดโป๊\\n❌ ห้าม: เปลือย, เซ็กซ์"),
        ("nsfw",  "🔴 18+",  "จัดเต็มอิสระ\\n✅ อนุญาต: ทุกอย่างรวม explicit"),
    ]:
        with _rcols_top[["sfw", "ecchi", "nsfw"].index(_rv) + 1]:
            _rsel = _gr_now == _rv
            if st.button(_rlbl, key=f"gr_btn_{_rv}", type="primary" if _rsel else "secondary",
                         use_container_width=True, help=_rhelp):
                st.session_state["sp_global_rating"] = _rv
                _nc_gr = st.session_state.get("sp_num_chars", 1)
                for _i_gr in range(_nc_gr):
                    st.session_state[f"c{_i_gr}_rating"] = _rv
                _RATING_MARKER_MAP = {
                    "nsfw":  "__RATING:explicit__",
                    "ecchi": "__RATING:questionable__",
                    "sfw":   "__RATING:safe__",
                }
                _ALL_MARKERS = {"__RATING:explicit__", "__RATING:questionable__", "__RATING:safe__"}
                _new_marker = _RATING_MARKER_MAP.get(_rv, "__RATING:safe__")
                _sel_tags = [t for t in st.session_state.get("selected_tags", []) if t not in _ALL_MARKERS]
                _sel_tags.append(_new_marker)
                st.session_state["selected_tags"] = _sel_tags
                _enh = [t for t in st.session_state.get("selected_tags_enhanced", []) if t not in _ALL_MARKERS]
                _enh.append(_new_marker)
                st.session_state["selected_tags_enhanced"] = _enh
                _purge_tags_above_rating(_rv)
                persist.save_settings()
                st.rerun()

    # Rating guide
    _rating_guide = {
        "sfw":   "🟢 **Safe Mode** — ไม่มีเนื้อหาเซ็กซ์ หรือความรุนแรง เหมาะสำหรับทุกคน",
        "ecchi": "🟡 **15+ Mode** — มีเนื้อหาสยิว เซ็กซี่ แต่ไม่โป๊ (ชุดว่าง, โพสท่าเซ็กซี่) ไม่มีการเปลือยเต็มที่",
        "nsfw":  "🔴 **18+ Mode** — เปิดเนื้อหาทั้งหมด รวมถึง explicit content (เปลือย, เซ็กซ์)",
    }
    st.info(
        f"**📊 Rating ปัจจุบัน:** {_rating_guide.get(_gr_now, _gr_now)}\\n\\n"
        f"💡 **หมายเหตุ:** ระบบจะกรอง tags และ archetypes ตาม rating ที่เลือก "
        f"ถ้าตั้งเป็น Safe จะไม่มี explicit tags ปรากฏในผลลัพธ์"
    )

    st.markdown('<div style="height:1px;background:rgba(100,116,139,.1);margin:12px 0 10px;"></div>', unsafe_allow_html=True)

    # ── SECTION 1: สไตล์ภาพ ─────────────────────────────────────────
    st.markdown(
        '<div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">'
        '<div style="width:3px;height:14px;background:#818cf8;border-radius:2px;"></div>'
        '<span style="font-size:.75rem;font-weight:700;color:#c7d2fe;">🎨 สไตล์ภาพ</span>'
        '<span style="font-size:.65rem;color:#475569;margin-left:4px;">— เลือกให้ตรงโมเดล</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    # 5 โมเดลหลัก
    _q_main_modes = [
        ("pony_xl",   "🐴", "Pony XL",   "Pony Diffusion XL • EasyFluff • Hassaku\n\n📝 score_9, score_8_up"),
        ("anime",     "🎨", "Anime",     "SD1.5 Anime • Anything • MeinaMix\n\n📝 masterpiece, best quality"),
        ("realistic", "📷", "Realistic", "SD1.5 Realistic • RealisticVision\n\n📝 photorealistic, raw photo"),
        ("xl_base",   "⚡", "SDXL",      "SDXL Base • Animagine XL • NoobAI\n\n📝 ultra-detailed, absurdres"),
        ("flux",      "⚗️", "Flux",      "Flux.1 dev/schnell\n\n💡 ไม่ต้องใช้ negative • CFG 3-4"),
    ]
    _qmcols = st.columns(5)
    for _i, (_qk, _qi, _qn, _qhelp) in enumerate(_q_main_modes):
        with _qmcols[_i]:
            _sel = _q_now == _qk
            if st.button(
                f"{'✅ ' if _sel else ''}{_qi} {_qn}",
                key=f"qpanel_main_{_qk}",
                type="primary" if _sel else "secondary",
                use_container_width=True, help=_qhelp,
            ):
                st.session_state["sp_quality"] = _qk
                _qcn_save()
                st.rerun()

    # Variants in expander
    _cur_is_variant = _q_now in {"pony_nsfw","pony_realistic","pony_real_nsfw","pony_cartoon","pony_furry","nai_v3","illustrious","none","custom"}
    with st.expander(f"📦 โมเดลพิเศษ{' — ✅ ' + _sel_label if _cur_is_variant else ''}"):
        _q_variant_flat = [
            ("pony_nsfw",      "🔞", "Pony 18+",       "Pony XL uncensored"),
            ("pony_realistic", "📷", "Pony 3D",        "PonyRealism • CG/SFM ⚠️ ภาพจะเป็น 3D"),
            ("pony_real_nsfw", "🔥", "Pony 3D 18+",    "PonyRealism NSFW ⚠️"),
            ("pony_cartoon",   "🎠", "Pony Cartoon",   "Western cartoon style"),
            ("pony_furry",     "🦊", "Pony Furry",     "Furry/Anthro"),
            ("nai_v3",         "🎀", "NAI v3",         "NovelAI v3 • NoobAI"),
            ("illustrious",    "🌟", "Illustrious",    "Illustrious XL"),
            ("none",           "⬜", "ไม่ใช้",         "ไม่ใส่ quality tags"),
            ("custom",         "✏️", "Custom",         "พิมพ์ tags เอง"),
        ]
        _vfcols = st.columns(5)
        for _vi, (_qk, _qi, _qn, _qd) in enumerate(_q_variant_flat):
            with _vfcols[_vi % 5]:
                _sel = _q_now == _qk
                if st.button(
                    f"{'✅ ' if _sel else ''}{_qi} {_qn}",
                    key=f"qpanel_var_{_qk}",
                    type="primary" if _sel else "secondary",
                    use_container_width=True, help=_qd,
                ):
                    st.session_state["sp_quality"] = _qk
                    _qcn_save()
                    st.rerun()
        if _q_now == "custom":
            st.text_area("✏️ Custom Tags", key="sp_custom_qual", height=60,
                         placeholder="score_9, score_8_up, masterpiece, ...", on_change=_qcn_save)

    # Tags preview
    if _q_now not in ("none", "custom", None, ""):
        _tags_now = QUALITY_PRESETS.get(_q_now, "")
        if _tags_now:
            st.caption(f"📝 Tags: `{_tags_now}`")
    elif _q_now == "none":
        st.caption("⚠️ ไม่ใส่ quality tags — ภาพอาจคุณภาพต่ำ")

    st.markdown('<div style="height:1px;background:rgba(100,116,139,.1);margin:12px 0 10px;"></div>', unsafe_allow_html=True)

    # ── SECTION 2: มุมกล้อง ──────────────────────────────────────────
    st.markdown(
        '<div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">'
        '<div style="width:3px;height:14px;background:#06b6d4;border-radius:2px;"></div>'
        '<span style="font-size:.75rem;font-weight:700;color:#a5f3fc;">📷 มุมกล้อง</span>'
        '<span style="font-size:.65rem;color:#475569;margin-left:4px;">— กำหนดองค์ประกอบภาพ</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    _popular_cams = [
        ("auto",        "🎯", "Auto",     "ให้โมเดลเลือกเอง"),
        ("portrait",    "🖼️", "Portrait", "เน้นหน้า-หน้าอก"),
        ("full_body",   "🧍", "Full Body","หัวถึงเท้า"),
        ("cowboy_shot", "🤠", "Cowboy",   "หัว-ต้นขา • Ecchi นิยม"),
        ("from_behind", "↩️", "หลัง",     "มองจากด้านหลัง"),
    ]
    _ccols = st.columns(5)
    for _ci, (_ck, _cico, _clbl, _cth) in enumerate(_popular_cams):
        with _ccols[_ci]:
            _is_sel = _c_now == _ck
            if st.button(
                f"{'✅ ' if _is_sel else ''}{_cico} {_clbl}",
                key=f"cam_pop_{_ck}",
                type="primary" if _is_sel else "secondary",
                use_container_width=True, help=_cth,
            ):
                st.session_state["sp_camera"] = _ck
                _qcn_save()
                st.rerun()

    _cur_is_special_cam = _c_now not in {"auto","portrait","full_body","cowboy_shot","from_behind"}
    with st.expander(f"🔭 มุมพิเศษ{' — ✅ ' + _cam_lbl_now if _cur_is_special_cam else ''}"):
        _special_cam_groups = [
            ("📐 ระยะ", [
                ("upper_body",    "👕", "ครึ่งบน",   "หัว-เอว"),
                ("close_up",      "🔍", "Close Up",  "เน้นหน้า+ไหล่"),
                ("macro",         "🔬", "Macro",     "รายละเอียดสุดๆ"),
                ("wide_shot",     "🌅", "Wide",      "เห็นตัว+ฉากหลัง"),
                ("front_view",    "⬜", "หน้าตรง",  "กล้องตรงหน้า"),
            ]),
            ("🔄 มุม", [
                ("three_quarter", "🔷", "3/4",         "เฉียง 45° • สวยสุด"),
                ("side_view",     "↔️", "Side",         "Profile"),
                ("from_below",    "⬆️", "From Below",   "มองขึ้น"),
                ("bird_eye",      "🐦", "Bird Eye",     "มองลง"),
                ("dutch_angle",   "📐", "Dutch",        "ดราม่า"),
                ("over_shoulder", "🫱", "Over Shoulder","Couple scene"),
                ("cinematic",     "🎬", "Cinematic",    "Dynamic/Epic"),
                ("pov",           "👁️", "POV",          "มุมตัวละคร"),
                ("selfie",        "🤳", "Selfie",       "ถือมือถือถ่าย"),
                ("eye_contact",   "👁️", "Eye Contact",  "สบตา"),
            ]),
            ("🎯 โฟกัส", [
                ("focus_face",    "😊", "หน้า",     "Expression"),
                ("focus_chest",   "👙", "หน้าอก",   "Ecchi/NSFW"),
                ("focus_ass",     "🍑", "ก้น",      "จาก from_behind"),
                ("focus_legs",    "🦵", "ขา",       "ต้นขา"),
                ("focus_feet",    "🦶", "เท้า",     "Foot"),
                ("focus_groin",   "🔞", "จุดซ่อน",  "18+"),
            ]),
        ]
        for _grp_name, _grp_cams in _special_cam_groups:
            st.caption(_grp_name)
            _scols = st.columns(5)
            for _sci, (_sk, _sico, _slbl, _sth) in enumerate(_grp_cams):
                with _scols[_sci % 5]:
                    _is_sel = _c_now == _sk
                    if st.button(
                        f"{'✅ ' if _is_sel else ''}{_sico} {_slbl}",
                        key=f"cam_special_{_sk}",
                        type="primary" if _is_sel else "secondary",
                        use_container_width=True, help=_sth,
                    ):
                        st.session_state["sp_camera"] = _sk
                        _qcn_save()
                        st.rerun()
        st.caption("💡 มุม (angle) auto-inject full body • โฟกัส ใช้คู่กับมุมอื่นได้")

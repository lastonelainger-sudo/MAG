# pages/settings/tab_negative.py — TAB 4 🚫 Negative
# Extracted from pages/04_Settings.py lines 1082–1610

import streamlit as st
from core.persist import count_prompt_tokens as _count_prompt_tokens
from pages.settings._helpers import _qcn_save

try:
    from core.tags_const import QUALITY_PRESETS, NEG_PRESETS
except ImportError:
    QUALITY_PRESETS = NEG_PRESETS = {}


# ── Preset definitions ────────────────────────────────────────────────
_NEG_BASE_OPTIONS = [
    ("none",      "⬜", "ไม่ใช้",     "ไม่ใส่ negative เลย"),
    ("pony",      "🐴", "Pony XL",    "สำหรับโมเดล Pony เท่านั้น"),
    ("anime",     "🎨", "Anime / NAI","SD1.5, NoobAI, NAI v3, Illustrious"),
    ("realistic", "📷", "Realistic",  "โมเดลภาพสมจริง SD1.5"),
    ("xl_base",   "⚡", "SDXL / XL",  "SDXL, Animagine XL, Flux"),
]
_NEG_ADDON_OPTIONS = [
    ("anatomy", "🖐️", "มือ / นิ้ว",  f"+{_count_prompt_tokens(NEG_PRESETS.get('anatomy',''))} tokens — แก้นิ้วเกิน/ขาด/ผิดรูป"),
    ("face",    "😊", "หน้าผิดรูป", f"+{_count_prompt_tokens(NEG_PRESETS.get('face',''))} tokens — แก้ใบหน้าแปลก ตาไม่สมมาตร"),
]
_NEG_COUNT_SFW = [
    ("none_count",     "➖", "ไม่ระบุ", "➖ **ไม่ระบุจำนวน**\n\n💡 ใช้เมื่อ: ไม่แน่ใจกี่คน หรือไม่สำคัญ\n\n⚠️ อาจได้คนเกิน/ขาด"),
    ("solo_quality",   "👤", "1 คน",    "👤 **1 คนเท่านั้น**\n\n🛡️ ป้องกัน:\n• คนที่ 2 ผุดขึ้น\n• แขน/ขาพิเศษ\n• มือพิเศษ\n\n💡 เหมาะกับ: พอร์เทรต, เซลฟี่"),
    ("couple_quality", "👫", "2 คน",    "👫 **2 คน**\n\n🛡️ ป้องกัน:\n• ตัวติดกัน/merged\n• คนที่ 3 โผล่เข้ามา\n• มือปะปนกัน\n\n💡 เหมาะกับ: ภาพคู่รัก"),
    ("group_quality",  "👥", "3+ คน",   "👥 **3+ คน**\n\n🛡️ ป้องกัน:\n• จำนวนคนผิด\n• ร่างซ้อนกัน\n• มือ/ขาปนกัน\n\n💡 เหมาะกับ: ภาพกลุ่ม, ฉากหมู่"),
]
_NEG_COUNT_NSFW = [
    ("none_count",   "➖", "ไม่ระบุ", "➖ **ไม่ระบุจำนวน 18+**\n\n💡 ใช้เมื่อ: ไม่สำคัญ หรือใช้ Base เพียงพอ"),
    ("nsfw_quality", "🔞", "1 คน",    "🔞 **1 คน 18+**\n\n🛡️ ป้องกัน:\n• anatomy 18+ ผิดรูป\n• คนพิเศษ\n• ภาพคุณภาพต่ำ\n\n⚠️ ใช้ Pony score tags"),
    ("nsfw_couple",  "🔥", "2 คน",    "🔥 **2 คน 18+**\n\n🛡️ ป้องกัน:\n• ตัวติดกันผิด\n• อวัยวะปะปน\n• คนที่ 3\n\n⚠️ ใช้ Pony score tags"),
    ("nsfw_group",   "🔥", "3+ คน",   "🔥 **3+ คน 18+**\n\n🛡️ ป้องกัน:\n• จำนวนคนผิด\n• ฉากวุ่นวาย\n• body overlap\n\n⚠️ ใช้ Pony score tags"),
]
_QUICK_PRESETS_SFW = [
    {"key": "safe_solo",   "icon": "👤", "name": "Solo Safe",   "base": "anime", "addons": ["anatomy"], "count": "solo_quality",   "desc": "✅ **ภาพ 1 คน ธรรมดา**\n\n🛡️ ป้องกัน:\n• นิ้วมือผิดรูป\n• มือเพิ่ม/ขาด\n\n💡 เหมาะกับ: พอร์เทรต, ภาพเซลฟี่"},
    {"key": "safe_couple", "icon": "👫", "name": "Couple Safe", "base": "anime", "addons": ["anatomy"], "count": "couple_quality", "desc": "✅ **ภาพ 2 คน ธรรมดา**\n\n🛡️ ป้องกัน:\n• ตัวละครติดกัน\n• มือปะปนกัน\n\n💡 เหมาะกับ: ภาพคู่รัก"},
    {"key": "safe_group",  "icon": "👥", "name": "Group Safe",  "base": "anime", "addons": ["anatomy"], "count": "group_quality",  "desc": "✅ **ภาพ 3+ คน ธรรมดา**\n\n🛡️ ป้องกัน:\n• จำนวนคนผิด\n• ร่างกายซ้อนกัน\n\n💡 เหมาะกับ: ภาพกลุ่ม"},
]
_QUICK_PRESETS_NSFW = [
    {"key": "nsfw_solo",   "icon": "🔞", "name": "NSFW Solo",   "base": "pony", "addons": ["anatomy"], "count": "nsfw_quality", "desc": "🔞 **ภาพ 18+ 1 คน**\n\n🛡️ ป้องกัน:\n• อวัยวะผิดรูป\n\n⚠️ ใช้ Pony score tags"},
    {"key": "nsfw_couple", "icon": "🔥", "name": "NSFW Couple", "base": "pony", "addons": ["anatomy"], "count": "nsfw_couple",  "desc": "🔞 **ภาพ 18+ 2 คน**\n\n🛡️ ป้องกัน:\n• ตัวติดกันผิดธรรมชาติ\n\n⚠️ ใช้ Pony score tags"},
    {"key": "nsfw_group",  "icon": "🔥", "name": "NSFW Group",  "base": "pony", "addons": ["anatomy"], "count": "nsfw_group",   "desc": "🔞 **ภาพ 18+ หลายคน**\n\n🛡️ ป้องกัน:\n• จำนวนคนผิด\n\n⚠️ ใช้ Pony score tags"},
]
_QUICK_PRESET_OFF = {"key": "minimal", "icon": "⬜", "name": "ไม่ใช้", "base": "none", "addons": [], "count": "none_count",
                     "desc": "⬜ **ไม่ใส่ negative เลย**\n\n💡 ใช้เมื่อ:\n• ใช้โมเดล Flux\n\n⚠️ อาจได้ภาพคุณภาพต่ำ"}


# ── Helper functions ───────────────────────────────────────────────────
def _neg_get_base() -> str:
    cur = st.session_state.get("sp_neg_presets", [])
    base_keys = {o[0] for o in _NEG_BASE_OPTIONS}
    return next((k for k in cur if k in base_keys), "none")

def _neg_get_addons() -> list[str]:
    cur = st.session_state.get("sp_neg_presets", [])
    addon_keys = {o[0] for o in _NEG_ADDON_OPTIONS}
    return [k for k in cur if k in addon_keys]

def _neg_get_count() -> str:
    cur = st.session_state.get("sp_neg_presets", [])
    count_keys = {o[0] for o in _NEG_COUNT_SFW + _NEG_COUNT_NSFW} - {"none_count"}
    return next((k for k in cur if k in count_keys), "none_count")

def _neg_set_base(new_base: str) -> None:
    cur = list(st.session_state.get("sp_neg_presets", []))
    base_keys = {o[0] for o in _NEG_BASE_OPTIONS}
    cur = [k for k in cur if k not in base_keys]
    if new_base != "none":
        cur.insert(0, new_base)
    st.session_state["sp_neg_presets"] = cur

def _neg_toggle_addon(addon: str) -> None:
    cur = list(st.session_state.get("sp_neg_presets", []))
    if addon in cur:
        cur.remove(addon)
    else:
        cur.append(addon)
    st.session_state["sp_neg_presets"] = cur

def _neg_set_count(new_count: str) -> None:
    cur = list(st.session_state.get("sp_neg_presets", []))
    count_keys = {o[0] for o in _NEG_COUNT_SFW + _NEG_COUNT_NSFW} - {"none_count"}
    cur = [k for k in cur if k not in count_keys]
    if new_count != "none_count":
        cur.append(new_count)
    st.session_state["sp_neg_presets"] = cur

def _neg_merge_all() -> list[str]:
    cur = st.session_state.get("sp_neg_presets", [])
    seen, merged = set(), []
    for pk in cur:
        if pk in ("none", "none_count", "custom"):
            continue
        for tok in NEG_PRESETS.get(pk, "").split(","):
            t = tok.strip()
            if t and t.lower() not in seen:
                seen.add(t.lower())
                merged.append(t)
    for tok in st.session_state.get("sp_custom_neg", "").split(","):
        t = tok.strip()
        if t and t.lower() not in seen:
            seen.add(t.lower())
            merged.append(t)
    for tok in st.session_state.get("sp_neg", "").split(","):
        t = tok.strip()
        if t and t.lower() not in seen:
            seen.add(t.lower())
            merged.append(t)
    return merged


def render() -> None:
    """Render TAB 4 — Negative Shield"""
    _cur_base    = _neg_get_base()
    _cur_addons  = _neg_get_addons()
    _cur_count   = _neg_get_count()
    _sp_num_chars = st.session_state.get("sp_num_chars", 1)
    _sp_any_nsfw  = any(
        st.session_state.get(f"c{_ci}_rating", "sfw") == "nsfw"
        for _ci in range(max(_sp_num_chars, 1))
    )

    # Header
    _hdr_preset_map = {
        "safe_solo":   ("🛡 SOLO SAFE",   "#10b981", "#10b981"),
        "safe_couple": ("🛡 COUPLE",      "#10b981", "#10b981"),
        "safe_group":  ("🛡 GROUP",       "#10b981", "#10b981"),
        "nsfw_solo":   ("⚡ NSFW SOLO",   "#f43f5e", "#f43f5e"),
        "nsfw_couple": ("⚡ NSFW COUPLE", "#f43f5e", "#f43f5e"),
        "nsfw_group":  ("⚡ NSFW GROUP",  "#f43f5e", "#f43f5e"),
        "minimal":     ("○ NO SHIELD",   "#64748b", "#64748b"),
    }
    _all_presets_check = _QUICK_PRESETS_SFW + _QUICK_PRESETS_NSFW + [_QUICK_PRESET_OFF]
    _hdr_key = next(
        (p["key"] for p in _all_presets_check
         if _cur_base == p["base"] and set(_cur_addons) == set(p["addons"]) and _cur_count == p["count"]),
        "custom",
    )
    _hdr_label, _hdr_col, _hdr_dot = _hdr_preset_map.get(_hdr_key, ("◈ MANUAL", "#a78bfa", "#a78bfa"))

    st.markdown(
        f'<div style="display:flex;align-items:center;justify-content:space-between;'
        f'background:linear-gradient(135deg,rgba(239,68,68,.06) 0%,rgba(15,23,42,0) 60%);'
        f'border:1px solid rgba(239,68,68,.2);border-radius:12px;'
        f'padding:14px 20px;margin-bottom:16px;">'
        f'<div style="display:flex;align-items:center;gap:14px;">'
        f'<div style="width:3px;height:36px;background:linear-gradient(180deg,#ef4444,#7f1d1d);border-radius:2px;"></div>'
        f'<div>'
        f'<div style="font-size:1.1rem;font-weight:800;color:#f1f5f9;letter-spacing:.5px;">🚫 NEGATIVE SHIELD</div>'
        f'<div style="font-size:.72rem;color:#64748b;margin-top:2px;">ตัวกรองป้องกันภาพผิดรูป · ยิ่งเลือกตรง ยิ่งได้ภาพดี</div>'
        f'</div></div>'
        f'<div style="display:flex;align-items:center;gap:8px;">'
        f'<div style="width:8px;height:8px;border-radius:50%;background:{_hdr_dot};'
        f'box-shadow:0 0 8px {_hdr_dot};"></div>'
        f'<span style="font-size:.72rem;font-weight:700;letter-spacing:1.5px;color:{_hdr_col};">{_hdr_label}</span>'
        f'</div></div>',
        unsafe_allow_html=True,
    )

    # ── Active preset name for expander ─────────────────────────────
    _all_presets_flat = _QUICK_PRESETS_SFW + _QUICK_PRESETS_NSFW
    _off = _QUICK_PRESET_OFF
    _off_match = _cur_base == _off["base"] and not _cur_addons and _cur_count == _off["count"]
    _active_preset_name = "⬜ ไม่ใช้" if _off_match else next(
        (f"{p['icon']} {p['name']}" for p in _all_presets_flat
         if _cur_base == p["base"] and set(_cur_addons) == set(p["addons"]) and _cur_count == p["count"]),
        f"✏️ Custom ({_cur_base or 'none'})",
    )

    with st.expander(f"🎯 Negative Preset — ปัจจุบัน: {_active_preset_name}"):

        # BASE MODEL
        st.markdown(
            '<div style="display:flex;align-items:center;gap:8px;margin:0 0 6px;">'
            '<div style="width:2px;height:14px;background:#818cf8;border-radius:1px;"></div>'
            '<span style="font-size:.62rem;font-weight:800;letter-spacing:2px;color:#818cf8;">BASE MODEL</span>'
            '<div style="flex:1;height:1px;background:rgba(99,102,241,.15);"></div>'
            '<span style="font-size:.62rem;color:#374151;">เลือกตามโมเดลที่ใช้</span>'
            '</div>',
            unsafe_allow_html=True,
        )
        _BASE_OPTS = [
            ("anime",     "🎨", "Anime / NAI",  "SFW", "#6ee7b7", "🎨 SD1.5, NoobAI XL, NAI v3, Illustrious\n🛡️ low quality, bad anatomy ~35t"),
            ("pony",      "🐴", "Pony 18+",     "18+", "#f87171", "🐴 EasyFluff, Hassaku, AstraPony\n🛡️ score_6~1, bad quality ~40t"),
            ("realistic", "📷", "Realistic",    "SFW", "#6ee7b7", "📷 RealisticVision, ChilloutMix\n🛡️ bad photo, blur ~30t"),
            ("xl_base",   "⚡", "SDXL / Flux",  "SFW", "#6ee7b7", "⚡ SDXL base, Animagine XL, Flux.1\n🛡️ low quality, bad XL ~32t"),
            ("none",      "⬜", "ไม่ใช้",        "–",   "#374151", "⬜ ไม่ใส่ negative เลย\n💡 Flux หรือโมเดลตัดสินใจเอง"),
        ]
        _base_cols = st.columns(len(_BASE_OPTS))
        for _i, (_bk, _bico, _bn, _btag, _btagcol, _bdesc) in enumerate(_BASE_OPTS):
            with _base_cols[_i]:
                _b_active = _cur_base == _bk
                if st.button(
                    f"{'✅ ' if _b_active else ''}{_bico} {_bn}",
                    key=f"neg_base_{_bk}",
                    type="primary" if _b_active else "secondary",
                    use_container_width=True, help=_bdesc,
                ):
                    _neg_set_base(_bk)
                    if _bk == "none":
                        st.session_state["sp_neg_presets"] = []
                    _qcn_save()
                    st.rerun()

        _base_hint_map = {
            "anime":     "🎨 SD1.5, NoobAI XL, NAI v3, Illustrious, Anything",
            "pony":      "🐴 Pony XL, EasyFluff, AstraPony, Hassaku",
            "realistic": "📷 RealisticVision, ChilloutMix, MajicMix",
            "xl_base":   "⚡ SDXL, Animagine XL, Flux.1",
            "none":      "⬜ ไม่มี negative — โมเดลตัดสินใจเอง",
        }
        if _cur_base in _base_hint_map:
            st.caption(_base_hint_map[_cur_base])

        # COUNT
        if _cur_base != "none":
            _is_nsfw_base = _cur_base == "pony"
            _cnt_color    = "#f87171" if _is_nsfw_base else "#fbbf24"
            _cnt_tag      = "18+" if _is_nsfw_base else "SFW"
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:8px;margin:10px 0 6px;">'
                f'<div style="width:2px;height:14px;background:{_cnt_color};border-radius:1px;"></div>'
                f'<span style="font-size:.62rem;font-weight:800;letter-spacing:2px;color:{_cnt_color};">COUNT · {_cnt_tag}</span>'
                f'<div style="flex:1;height:1px;background:rgba(251,191,36,.15);"></div>'
                f'<span style="font-size:.62rem;color:#374151;">จำนวนคนในภาพ</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
            _count_opts = _NEG_COUNT_NSFW if _is_nsfw_base else _NEG_COUNT_SFW
            _cnt_cols = st.columns(len(_count_opts))
            for _ci2, (_ck, _cico, _cn, _cdesc) in enumerate(_count_opts):
                with _cnt_cols[_ci2]:
                    _c_active = _cur_count == _ck
                    _c_tok    = _count_prompt_tokens(NEG_PRESETS.get(_ck, ""))
                    _c_lbl    = f"{'✅ ' if _c_active else ''}{_cico} {_cn}" + (f"  {_c_tok}t" if _c_tok else "")
                    if st.button(_c_lbl, key=f"neg_count_smart_{_ck}",
                                 type="primary" if _c_active else "secondary",
                                 use_container_width=True, help=_cdesc):
                        _neg_set_count(_ck)
                        _qcn_save()
                        st.rerun()

        # ADD-ON
        if _cur_base not in ("none", ""):
            st.markdown(
                '<div style="display:flex;align-items:center;gap:8px;margin:10px 0 6px;">'
                '<div style="width:2px;height:14px;background:#34d399;border-radius:1px;"></div>'
                '<span style="font-size:.62rem;font-weight:800;letter-spacing:2px;color:#34d399;">ADD-ON</span>'
                '<div style="flex:1;height:1px;background:rgba(16,185,129,.15);"></div>'
                '<span style="font-size:.62rem;color:#374151;">เพิ่มตามปัญหา (เลือกได้หลายอัน)</span>'
                '</div>',
                unsafe_allow_html=True,
            )
            _ao_c1, _ao_c2 = st.columns(2)
            _anat_active = "anatomy" in _cur_addons
            _face_active  = "face"    in _cur_addons
            with _ao_c1:
                if st.button(f"{'✅ ' if _anat_active else ''}🖐️ มือ / นิ้ว  +15t",
                             key="neg_addon_anatomy_btn",
                             type="primary" if _anat_active else "secondary",
                             use_container_width=True, help="แก้นิ้วเกิน/ขาด/มือผิดรูป"):
                    _neg_toggle_addon("anatomy")
                    _qcn_save()
                    st.rerun()
            with _ao_c2:
                if st.button(f"{'✅ ' if _face_active else ''}😊 หน้าผิดรูป  +12t",
                             key="neg_addon_face_btn",
                             type="primary" if _face_active else "secondary",
                             use_container_width=True, help="แก้ใบหน้าแปลก ตาไม่สมมาตร"):
                    _neg_toggle_addon("face")
                    _qcn_save()
                    st.rerun()

        # Custom + Reset
        st.markdown('<div style="height:1px;background:rgba(100,116,139,.12);margin:14px 0 8px;"></div>', unsafe_allow_html=True)
        _cust_col, _reset_col = st.columns([4, 1])
        with _cust_col:
            _show_custom = st.toggle("✏️ Custom Negative",
                                     value="custom" in st.session_state.get("sp_neg_presets", []),
                                     key="neg_custom_toggle", help="พิมพ์ negative tokens เพิ่มเองได้เลย")
        with _reset_col:
            st.markdown("&nbsp;", unsafe_allow_html=True)
            if st.button("↺ Reset", key="reset_neg", use_container_width=True, help="ล้าง Negative ทั้งหมด"):
                st.session_state["sp_neg_presets"] = []
                st.session_state["sp_custom_neg"]  = ""
                st.session_state["sp_neg"]         = ""
                _qcn_save()
                st.rerun()
        if _show_custom:
            if "custom" not in st.session_state.get("sp_neg_presets", []):
                st.session_state["sp_neg_presets"] = list(st.session_state.get("sp_neg_presets", [])) + ["custom"]
            st.text_area("✏️ Custom Negative Tokens", key="sp_custom_neg", height=70,
                         placeholder="worst quality, bad anatomy, ...", on_change=_qcn_save)
        else:
            if "custom" in st.session_state.get("sp_neg_presets", []):
                _tmp = list(st.session_state["sp_neg_presets"])
                _tmp.remove("custom")
                st.session_state["sp_neg_presets"] = _tmp
        st.text_input("➕ Append tokens (ท้ายสุด)", key="sp_neg",
                      placeholder="watermark, text, signature ...",
                      on_change=_qcn_save, help="append ท้ายสุดหลัง merge")

    # ── LIVE PREVIEW ─────────────────────────────────────────────────
    _merged_tokens  = _neg_merge_all()
    _active_base    = _neg_get_base()
    _active_addons  = _neg_get_addons()
    _active_count   = _neg_get_count()

    _sp_mode_preview = (
        "group"  if _sp_num_chars >= 3 else
        "couple" if _sp_num_chars == 2 else "solo"
    )
    _has_female_preview = any(
        st.session_state.get(f"c{_pi}_gender", "all") == "female"
        for _pi in range(max(_sp_num_chars, 1))
    )
    _any_nsfw_preview = any(
        st.session_state.get(f"c{_pi}_rating", "sfw") in ("nsfw", "ecchi")
        for _pi in range(max(_sp_num_chars, 1))
    )
    _BODY_SEP_COVERED = {"couple_quality", "nsfw_couple", "group_quality", "nsfw_group"}
    _count_covered    = bool(set(st.session_state.get("sp_neg_presets", [])) & _BODY_SEP_COVERED)
    _softness_on      = st.session_state.get("sp_female_softness_neg", False)

    _auto_rows: list[tuple[str, str, str]] = []
    try:
        from core.tags_const import MODE_NEG_ADDONS as _MNA, GENDER_NEG_ADDONS as _GNA
        if _sp_mode_preview in ("couple", "group") and _has_female_preview:
            if _softness_on:
                _auto_rows.append(("✅", "บล็อกกล้ามหญิง", "auto-inject ~13 tokens"))
            else:
                _auto_rows.append(("⬜", "บล็อกกล้ามหญิง", "ปิดอยู่ (toggle ใน Tags > ⛔ Neg)"))
        if _sp_mode_preview in ("couple", "group"):
            if _count_covered:
                _auto_rows.append(("✅", "body-sep blocker", f"ครอบคลุมแล้วโดย count preset {_active_count}"))
            else:
                _sep_key = (
                    ("group_body_sep_nsfw" if _any_nsfw_preview else "group_body_sep")
                    if _sp_mode_preview == "group"
                    else ("couple_body_sep_nsfw" if _any_nsfw_preview else "couple_body_sep")
                )
                _sep_count = len([t for t in _MNA.get(_sep_key, "").split(",") if t.strip()])
                _auto_rows.append(("⚡", "body-sep blocker", f"auto-inject ~{_sep_count} tokens — เลือก count preset เพื่อแทนที่"))
        if _sp_mode_preview == "solo":
            _solo_gender = st.session_state.get("c0_gender", "all")
            _solo_key = {"female": "solo_multi_block_female", "male": "solo_multi_block_male"}.get(_solo_gender, "solo_multi_block")
            _solo_count = len([t for t in _GNA.get(_solo_key, "").split(",") if t.strip()])
            _auto_rows.append(("⚡", "solo multi-block", f"auto-inject ~{_solo_count} tokens ป้องกัน extra characters"))
    except Exception:
        pass

    # Token stats
    _badge_parts: list[str] = []
    if _active_base not in ("none", ""):
        _badge_parts.append(_active_base)
    _badge_parts.extend(_active_addons)
    if _active_count not in ("none_count", ""):
        _badge_parts.append(_active_count)

    _auto_extra = 0
    try:
        from core.tags_const import GENDER_NEG_ADDONS as _GNA2, MODE_NEG_ADDONS as _MNA2
        if _sp_mode_preview in ("couple", "group") and _has_female_preview and _softness_on:
            _auto_extra += len([t for t in _GNA2.get("female_softness", "").split(",") if t.strip()])
        if _sp_mode_preview in ("couple", "group") and not _count_covered:
            _sep_k2 = (
                ("group_body_sep_nsfw" if _any_nsfw_preview else "group_body_sep")
                if _sp_mode_preview == "group"
                else ("couple_body_sep_nsfw" if _any_nsfw_preview else "couple_body_sep")
            )
            _auto_extra += len([t for t in _MNA2.get(_sep_k2, "").split(",") if t.strip()])
        if _sp_mode_preview == "solo":
            _solo_g2 = st.session_state.get("c0_gender", "all")
            _solo_k2 = {"female": "solo_multi_block_female", "male": "solo_multi_block_male"}.get(_solo_g2, "solo_multi_block")
            _auto_extra += len([t for t in _GNA2.get(_solo_k2, "").split(",") if t.strip()])
    except Exception:
        pass

    _total_est     = len(_merged_tokens) + _auto_extra
    _tok_limit_neg = 225
    _tok_pct_neg   = int(_total_est / _tok_limit_neg * 100)
    _bar_color = (
        "linear-gradient(90deg,#ef4444,#dc2626)" if _tok_pct_neg > 90 else
        "linear-gradient(90deg,#f59e0b,#d97706)" if _tok_pct_neg > 70 else
        "linear-gradient(90deg,#10b981,#059669)"
    )
    _bar_glow  = (
        "rgba(239,68,68,.5)"  if _tok_pct_neg > 90 else
        "rgba(245,158,11,.4)" if _tok_pct_neg > 70 else
        "rgba(16,185,129,.4)"
    )
    _tok_txt_color = "#f87171" if _tok_pct_neg > 90 else "#fbbf24" if _tok_pct_neg > 70 else "#4ade80"

    if _merged_tokens:
        _merged_str_trunc = ", ".join(_merged_tokens)[:380] + ("…" if len(", ".join(_merged_tokens)) > 380 else "")
        _auto_badge = (
            f'<span style="background:rgba(99,102,241,.15);border:1px solid rgba(99,102,241,.3);'
            f'color:#818cf8;padding:1px 8px;border-radius:8px;font-size:.65rem;font-weight:600;">'
            f'+{_auto_extra} auto</span>'
        ) if _auto_extra else ""
        _preset_badges = "".join(
            f'<span style="background:rgba(239,68,68,.1);border:1px solid rgba(239,68,68,.2);'
            f'color:#fca5a5;padding:1px 7px;border-radius:6px;font-size:.62rem;margin-right:4px;">{b}</span>'
            for b in _badge_parts
        ) if _badge_parts else '<span style="color:#475569;font-size:.65rem;">–</span>'

        _auto_inject_rows = ""
        if _auto_rows:
            _auto_inject_rows = (
                '<div style="margin-top:8px;padding-top:8px;border-top:1px solid rgba(255,255,255,.05);">'
                '<div style="font-size:.62rem;font-weight:700;letter-spacing:1.5px;color:#6366f1;margin-bottom:4px;">⚡ AUTO-INJECT</div>'
            )
            for _aic, _ail, _aid in _auto_rows:
                _auto_inject_rows += (
                    f'<div style="display:flex;gap:8px;align-items:baseline;padding:2px 0;">'
                    f'<span style="font-size:.72rem;min-width:16px;">{_aic}</span>'
                    f'<span style="color:#c7d2fe;font-size:.72rem;min-width:120px;font-weight:600;">{_ail}</span>'
                    f'<span style="color:#475569;font-size:.67rem;">{_aid}</span></div>'
                )
            _auto_inject_rows += '</div>'

        st.markdown(
            f'<div style="background:rgba(8,12,24,.6);border:1px solid rgba(239,68,68,.2);'
            f'border-top:2px solid rgba(239,68,68,.5);border-radius:8px;padding:12px 16px;margin-top:10px;">'
            f'<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;">'
            f'<div style="display:flex;align-items:center;gap:6px;">'
            f'<div style="width:7px;height:7px;border-radius:50%;background:#ef4444;opacity:.7;"></div>'
            f'<div style="width:7px;height:7px;border-radius:50%;background:#f59e0b;opacity:.5;"></div>'
            f'<div style="width:7px;height:7px;border-radius:50%;background:#10b981;opacity:.5;"></div>'
            f'<span style="font-size:.62rem;font-weight:700;letter-spacing:2px;color:#374151;margin-left:6px;">NEGATIVE OUTPUT</span>'
            f'</div>'
            f'<div style="display:flex;align-items:center;gap:6px;">'
            f'{_auto_badge}'
            f'<span style="font-size:.75rem;font-weight:800;color:{_tok_txt_color};">{_total_est}<span style="font-weight:400;color:#475569;">/{_tok_limit_neg}t</span></span>'
            f'</div></div>'
            f'<div style="background:rgba(255,255,255,.05);border-radius:4px;height:4px;margin-bottom:10px;overflow:hidden;">'
            f'<div style="width:{min(_tok_pct_neg,100)}%;height:100%;background:{_bar_color};'
            f'border-radius:4px;box-shadow:0 0 6px {_bar_glow};transition:width .3s;"></div></div>'
            f'<div style="display:flex;flex-wrap:wrap;gap:4px;margin-bottom:8px;">{_preset_badges}</div>'
            f'<div style="font-family:\'Courier New\',monospace;font-size:.68rem;color:#6b7280;'
            f'line-height:1.7;word-break:break-all;background:rgba(0,0,0,.2);'
            f'border-radius:4px;padding:8px 10px;">'
            f'<span style="color:#4b5563;user-select:none;">$ </span>{_merged_str_trunc}</div>'
            f'{_auto_inject_rows}'
            f'</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div style="background:rgba(8,12,24,.4);border:1px solid rgba(100,116,139,.15);'
            'border-radius:8px;padding:12px 16px;margin-top:10px;display:flex;align-items:center;gap:10px;">'
            '<div style="width:6px;height:6px;border-radius:50%;background:#374151;"></div>'
            '<span style="color:#374151;font-size:.78rem;font-family:\'Courier New\',monospace;">'
            'NO SHIELD ACTIVE — ภาพจะสร้างโดยไม่มี negative prompt</span>'
            '</div>',
            unsafe_allow_html=True,
        )

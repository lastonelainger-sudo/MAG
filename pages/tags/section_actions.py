from __future__ import annotations
# pages/tags/section_actions.py
# col_actions content: Send, Random, Privacy, Lock buttons + Preset/Clear popovers
import streamlit as st
from core.persist import save_tags_state as _save_tags_state
from core.tags_actions import _do_clear, _sync
from core.tags_archetype import _save_preset, _load_preset
from core.tags_random import _random_tags, _random_tags_subset
from core.tags_toggle import _total_all


def render(ci: int, db) -> None:
    """Render col_actions: action buttons + preset + clear popovers."""
    from core.tags_actions import _commit_to_home

    privacy      = st.session_state.get("sp_privacy_mode", False)
    _nc_now      = st.session_state.get("sp_num_chars", 1)
    _ci_locked   = ci
    _lock_now    = st.session_state.get(f"c{_ci_locked}_tags_locked", False)
    _ps_list     = list(st.session_state.sp_presets)
    _ps_count    = len(_ps_list)
    _ps_btn_lbl  = f"💾 ({_ps_count})" if _ps_count else "💾"

    # ── แถว 1: [🚀 ส่ง] [🎲] [🫣] [🔒 lock] ─────────────────────────
    pa1, pa2, pa3, pa4 = st.columns(4)
    with pa1:
        _draft     = st.session_state.get("_draft_positive_prompt", "")
        _committed = st.session_state.get("base_positive_prompt", "")
        _has_change = bool(_draft) and (_draft != _committed)
        if st.button("🚀 ส่ง✨" if _has_change else "🚀 ส่ง",
                     use_container_width=True, type="primary",
                     help="ยืนยันและส่ง Prompt ไปสร้างภาพที่หน้า Home"):
            _commit_to_home()
            st.session_state["is_processing"] = False
            st.switch_page("Home.py")
    with pa2:
        if st.button("🎲 สุ่ม", use_container_width=True, help="สุ่ม tags อัตโนมัติ"):
            _random_tags(ci); _sync(); st.rerun()
    with pa3:
        priv_lbl = "🫣" if not privacy else "👁️"
        if st.button(priv_lbl, use_container_width=True,
                     type="primary" if privacy else "secondary",
                     help="ซ่อน/แสดง tag ที่เป็น 18+"):
            st.session_state.sp_privacy_mode = not privacy; st.rerun()
    with pa4:
        _new_lock = st.toggle(
            "🔒" if not _lock_now else "🔐",
            value=_lock_now,
            help="ล็อก tags ปัจจุบันของตัวละครนี้ — กดสุ่มจะไม่ล้าง tags ที่ล็อกไว้",
            key=f"toggle_lock_c{_ci_locked}",
        )
    st.session_state[f"c{_ci_locked}_tags_locked"] = _new_lock

    # ── แถว 2: [💾 Preset] [🗑️ ล้าง] ──────────────────────────────
    ua1, ua2 = st.columns(2)

    with ua1:
        with st.popover(_ps_btn_lbl, use_container_width=True):
            st.caption("บันทึก/โหลด setting ทั้งหน้า (ตัวละคร · tag · quality · neg)")
            _total_now = _total_all()
            _q_now     = st.session_state.get("sp_quality", "?")
            _nc_disp   = st.session_state.get("sp_num_chars", 1)
            _sv_c1, _sv_c2 = st.columns([5, 2])
            with _sv_c1:
                _qs_name = st.text_input(
                    "ชื่อ Preset", key="qs_preset_name",
                    placeholder="เช่น Pony SFW Solo...",
                    label_visibility="collapsed",
                )
            with _sv_c2:
                if st.button("💾 บันทึก", key="qs_save", use_container_width=True, type="primary"):
                    _n = _qs_name.strip() if _qs_name else ""
                    if _n:
                        _save_preset(_n); _save_tags_state()
                        st.toast(f"✅ บันทึก Preset '{_n}' แล้ว"); st.rerun()
                    else:
                        st.toast("⚠️ กรุณาตั้งชื่อ Preset ก่อน", icon="⚠️")
            st.caption(f"🏷️ {_total_now} tags · {_nc_disp} ตัวละคร · `{_q_now}`")
            if not _ps_list:
                st.caption("ยังไม่มี Preset — ตั้งค่าแล้วกด บันทึก")
            else:
                st.divider()
                for _preset in _ps_list:
                    _pn  = _preset.get("name", "?")
                    _nc  = len(_preset.get("chars", []))
                    _nt  = sum(len(c) for c in _preset.get("chars", []))
                    _char_data_ps = _preset.get("char_data", [])
                    if _char_data_ps:
                        _gender_icons = {"female": "♀", "male": "♂", "futa": "⚧", "other": "○"}
                        _gender_summary = " ".join(
                            _gender_icons.get(cd.get("gender", "female"), "?") for cd in _char_data_ps
                        )
                    else:
                        _gender_summary = ""
                    _pc1, _pc2, _pc3 = st.columns([5, 1, 1])
                    with _pc1:
                        _gd = f" · {_gender_summary}" if _gender_summary else ""
                        st.markdown(f"**{_pn}** — {_nc} คน{_gd} · {_nt} tags · `{_preset.get('quality','?')}`")
                    with _pc2:
                        if st.button("📂", key=f"lp_{_pn}", use_container_width=True,
                                     type="primary", help=f"โหลด {_pn}"):
                            _load_preset(_preset); _sync(); st.rerun()
                    with _pc3:
                        if st.button("🗑️", key=f"dp_{_pn}", use_container_width=True,
                                     help=f"ลบ {_pn}"):
                            st.session_state.sp_presets = [p for p in _ps_list if p["name"] != _pn]
                            _save_tags_state(); st.rerun()
                    st.divider()

    with ua2:
        with st.popover("🗑️ ล้าง", use_container_width=True):
            # ── ล้างอย่างเดียว ────────────────────────────────────
            st.markdown("**🧹 ล้างอย่างเดียว**")
            if st.button(f"👤 ล้าง Tags ตัวละครที่ {ci+1}", use_container_width=True, key="clr_char_cur"):
                _do_clear("char_cur")
                st.toast(f"🧹 ล้าง Tags ตัวละครที่ {ci+1} แล้ว", icon="✅"); st.rerun()
            if st.button(f"👥 ล้าง Tags ทุกตัวละคร ({_nc_now} คน)", use_container_width=True, key="clr_char_all"):
                _do_clear("char_all")
                st.toast(f"🧹 ล้าง Tags ทุกตัวละคร แล้ว", icon="✅"); st.rerun()
            if st.button("🎬 ล้าง Scene Tags", use_container_width=True, key="clr_scene"):
                _do_clear("scene")
                st.toast("🎬 ล้าง Scene Tags แล้ว", icon="✅"); st.rerun()
            if st.button("📝 ล้าง Extra/Neg (บนหน้านี้)", use_container_width=True, key="clr_settings",
                         help="ล้างเฉพาะ Extra Prompt และ Custom Neg ที่พิมพ์บนหน้า Tags นี้\n⚙️ Quality / Camera / Neg Presets ต้องแก้บนหน้าตั้งค่า"):
                _do_clear("settings")
                st.toast("📝 ล้าง Extra/Neg แล้ว", icon="✅"); st.rerun()
            st.divider()

            # ── ล้างแล้วสุ่มใหม่ ──────────────────────────────────
            st.markdown("**🎲 ล้างแล้วสุ่มใหม่**")
            _main_ci    = st.session_state.get("sp_main_char", 0)
            _sec_indices = [i for i in range(_nc_now) if i != _main_ci]
            _gi_icon    = {"female":"♀","male":"♂","futa":"⚧","other":"○","all":"🌐"}.get(
                st.session_state.get(f"c{_main_ci}_gender","female"), "♀"
            )
            _main_label = f"⭐ Char {_main_ci+1} {_gi_icon}"

            if st.button(f"🎲 สุ่ม{_main_label} (ตัวหลัก)", use_container_width=True,
                         key="clr_rand_main",
                         help=f"ล้างและสุ่มใหม่เฉพาะ {_main_label} — ตัวรองไม่เปลี่ยน"):
                s = st.session_state
                s[f"c{_main_ci}_tags"]         = []
                s[f"c{_main_ci}_active_archs"] = []
                s[f"c{_main_ci}_user_tags"]    = set()
                s[f"c{_main_ci}_arch_owned"]   = {}
                for k in list(s.keys()):
                    if k.startswith(f"c{_main_ci}_preset_") or k.startswith(f"c{_main_ci}_body_"):
                        del s[k]
                _random_tags_subset([_main_ci]); _sync()
                st.toast(f"🎲 สุ่มใหม่ {_main_label} แล้ว", icon="✅"); st.rerun()

            if _sec_indices:
                _sec_label = ", ".join(f"Char {i+1}" for i in _sec_indices)
                if st.button(f"🎲 สุ่มตัวรอง ({len(_sec_indices)} คน)",
                             use_container_width=True, key="clr_rand_sec",
                             help=f"ล้างและสุ่มใหม่เฉพาะ {_sec_label} — {_main_label} ไม่เปลี่ยน"):
                    s = st.session_state
                    for _si in _sec_indices:
                        s[f"c{_si}_tags"]         = []
                        s[f"c{_si}_active_archs"] = []
                        s[f"c{_si}_user_tags"]    = set()
                        s[f"c{_si}_arch_owned"]   = {}
                        for k in list(s.keys()):
                            if k.startswith(f"c{_si}_preset_") or k.startswith(f"c{_si}_body_"):
                                del s[k]
                    _random_tags_subset(_sec_indices); _sync()
                    st.toast(f"🎲 สุ่มใหม่ตัวรอง ({len(_sec_indices)} คน) แล้ว", icon="✅"); st.rerun()

            if st.button(f"🎲 สุ่มทุกตัวละคร ({_nc_now} คน)",
                         use_container_width=True, key="clr_rand_all",
                         help="ล้างและสุ่มใหม่ทุกตัวละครพร้อมกัน"):
                _do_clear("char_all"); _do_clear("scene"); _random_tags(0); _sync()
                st.toast(f"🎲 สุ่มใหม่ทุกตัวละคร ({_nc_now} คน) แล้ว", icon="✅"); st.rerun()
            st.divider()

            if st.button("💥 ล้างทุกอย่าง + Prompt (เริ่มใหม่)",
                         use_container_width=True, key="clr_full", type="primary"):
                _do_clear("full")
                st.toast("💥 ล้างทุกอย่างแล้ว เริ่มใหม่ได้เลย", icon="✅"); st.rerun()

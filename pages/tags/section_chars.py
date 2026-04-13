from __future__ import annotations
# pages/tags/section_chars.py
# Char Settings Card (gender/mode/rating info bar)
# + Character Tabs with ➕/➖ add/remove
# + Mode-change onboarding hint banner
import streamlit as st
from core.persist import save_tags_state as _save_tags_state
from core.tags_actions import _sync
from core.tags_const import MAX_CHARS
from core.tags_page_config import DOMAIN_MAP as DOMAIN_MAP_FIXED, SFW_HIDDEN_CATS, ECCHI_HIDDEN_CATS
from pages.tags._session import _init_char


def _tags(i: int) -> list:
    return list(st.session_state.get(f"c{i}_tags", []))


# ── Char settings card ────────────────────────────────────────────────
def render_char_panel(ci: int, db) -> None:
    """Render mode+rating info bar + gender selector + mode stepper."""

    # [v5] sync global rating → ทุก char ทันที
    _global_rating = st.session_state.get("sp_global_rating", "sfw")
    _num_chars = st.session_state.get("sp_num_chars", 1)
    for _i_sync in range(_num_chars):
        if st.session_state.get(f"c{_i_sync}_rating") != _global_rating:
            st.session_state[f"c{_i_sync}_rating"] = _global_rating

    _r_cur = _global_rating
    _g_cur = st.session_state.get(f"c{ci}_gender", "all")
    _num_chars_now = st.session_state.get("sp_num_chars", 1)
    _mode_auto = "group" if _num_chars_now >= 3 else "couple" if _num_chars_now == 2 else "solo"
    if st.session_state.get(f"c{ci}_mode") != _mode_auto:
        st.session_state[f"c{ci}_mode"] = _mode_auto
    _m_cur = _mode_auto

    _MODE_COLORS = {
        "solo":   ("#94a3b8", "rgba(51,65,85,.3)"),
        "couple": ("#60a5fa", "rgba(23,52,92,.35)"),
        "group":  ("#4ade80", "rgba(14,39,14,.3)"),
    }
    _MODE_ICONS  = {"solo": "👤", "couple": "👫", "group": "👥"}
    _mfc, _mbg = _MODE_COLORS[_m_cur]

    st.markdown('<div class="ts-divider"></div>', unsafe_allow_html=True)

    _G_COLOR = {"female":"#f472b6","male":"#60a5fa","futa":"#a78bfa","other":"#94a3b8","all":"#64748b"}
    _G_SYM   = {"female":"♀","male":"♂","futa":"⚧","other":"○","all":"—"}
    _nc_fb   = st.session_state.get("sp_num_chars", 1)

    # Gender summary row (couple/group)
    _gs_html = ""
    if _m_cur in ("couple", "group") and _nc_fb >= 2:
        _gs_parts = []
        for _fi in range(min(_nc_fb, 4)):
            _fg  = st.session_state.get(f"c{_fi}_gender", "all")
            _fc2 = _G_COLOR.get(_fg, "#64748b")
            _fs  = _G_SYM.get(_fg, "?") if _fg not in ("all", "other") else "?"
            _bold = "font-weight:800;" if _fi == ci else ""
            _gs_parts.append(f'<span style="color:{_fc2};{_bold}">{_fs}</span>')
        _gs_html = ' · '.join(_gs_parts)

    _MODE_DETAIL = {
        "solo":   ("1 ตัวละคร", "เห็นท่าเดี่ยวเท่านั้น", "เพิ่มตัวละครเพื่อเปลี่ยน mode", "#94a3b8"),
        "couple": ("2 ตัวละคร", "เห็นเฉพาะท่าคู่ (couple)", "ลดเหลือ 1 คน → Solo  |  เพิ่มเป็น 3 คน → Group", "#60a5fa"),
        "group":  ("3+ ตัวละคร", "เห็นเฉพาะท่าหมู่ (group)", "ลดเหลือ 2 คน → Couple", "#4ade80"),
    }
    _md_chars, _md_scope, _md_how, _md_col = _MODE_DETAIL[_m_cur]

    _RATING_STYLE = {
        "sfw":   ("🟢 SFW",   "#4ade80", "rgba(16,120,60,.18)"),
        "ecchi": ("🟡 Ecchi", "#f59e0b", "rgba(92,60,10,.25)"),
        "nsfw":  ("🔴 18+",   "#f43f5e", "rgba(92,10,30,.28)"),
    }
    _r_lbl, _r_col, _r_bg = _RATING_STYLE.get(_r_cur, _RATING_STYLE["nsfw"])

    st.markdown(f"""
<div style="display:flex;align-items:stretch;gap:8px;margin-bottom:4px;">
  <div style="flex:1;border:1.5px solid {_md_col};border-radius:10px;background:rgba(0,0,0,.25);
              padding:7px 12px;display:flex;flex-direction:column;gap:2px;">
    <div style="display:flex;align-items:center;gap:6px;">
      <span style="font-size:1.25rem;line-height:1;">{_MODE_ICONS[_m_cur]}</span>
      <span style="color:{_md_col};font-weight:800;font-size:.9rem;letter-spacing:.04em;">{_m_cur.upper()}</span>
      <span style="color:#475569;font-size:.62rem;margin-left:2px;">({_md_chars})</span>
      <span style="flex:1;"></span>
      <span style="font-size:.6rem;color:#64748b;font-style:italic;">{_md_how}</span>
    </div>
    <div style="font-size:.63rem;color:#64748b;padding-left:2px;">
      📋 <span style="color:#94a3b8;">{_md_scope}</span>
    </div>
    {"<div style='display:flex;gap:4px;margin-top:3px;'>" + _gs_html + "</div>" if _gs_html else ""}
  </div>
  <div style="border:1.5px solid {_r_col};border-radius:10px;background:{_r_bg};
              padding:6px 10px;display:flex;flex-direction:column;align-items:center;
              justify-content:center;gap:1px;min-width:64px;">
    <span style="font-size:.75rem;font-weight:800;color:{_r_col};">{_r_lbl}</span>
    <span style="font-size:.52rem;color:#64748b;">เรทติ้ง</span>
    <span style="font-size:.52rem;color:#475569;">ตั้งใน Settings</span>
  </div>
</div>
""", unsafe_allow_html=True)

    # Gender label
    st.markdown(
        f'<div style="font-size:.65rem;color:#64748b;margin-bottom:2px;">เพศ — ตัวละคร {ci+1}</div>',
        unsafe_allow_html=True,
    )

    _cs_cols = st.columns([5, 0.15, 2])
    with _cs_cols[0]:
        _gc = st.columns(4)
        for _gi, (_gv, _gl) in enumerate([("all","🌐"),("female","♀"),("male","♂"),("futa","⚧")]):
            with _gc[_gi]:
                if st.button(_gl, key=f"g_{_gv}_{ci}",
                             type="primary" if _g_cur == _gv else "secondary",
                             use_container_width=True):
                    st.session_state[f"c{ci}_gender"] = _gv
                    _sync()
                    st.rerun()

    with _cs_cols[1]:
        st.markdown('<div class="cs-vdiv"></div>', unsafe_allow_html=True)

    with _cs_cols[2]:
        _nc_disp = st.session_state.get("sp_num_chars", 1)
        _nc_hint_rows = [
            (1, "solo",   "👤", "#94a3b8"),
            (2, "couple", "👫", "#60a5fa"),
            (3, "group",  "👥", "#4ade80"),
        ]
        _nc_html_rows = ""
        for _nc_req, _nc_mode, _nc_ico, _nc_col in _nc_hint_rows:
            _is_active_nc = (_nc_req <= 2 and _nc_disp == _nc_req) or (_nc_req == 3 and _nc_disp >= 3)
            _nc_bg  = f"background:{_mbg if _is_active_nc else 'transparent'};"
            _nc_bdr = f"border:1.5px solid {_nc_col if _is_active_nc else '#334155'};"
            _nc_clr = f"color:{_nc_col if _is_active_nc else '#475569'};"
            _nc_fw  = "font-weight:800;" if _is_active_nc else "font-weight:500;"
            _nc_html_rows += (
                f'<div style="display:flex;align-items:center;gap:5px;border-radius:6px;padding:2px 6px;'
                f'{_nc_bg}{_nc_bdr}margin-bottom:2px;">'
                f'<span style="font-size:.8rem;">{_nc_ico}</span>'
                f'<span style="font-size:.62rem;{_nc_clr}{_nc_fw}">{_nc_mode.upper()}</span>'
                f'<span style="font-size:.55rem;color:#475569;margin-left:auto;">{_nc_req if _nc_req < 3 else "3+"} คน</span>'
                f'</div>'
            )
        st.markdown(f'<div style="display:flex;flex-direction:column;">{_nc_html_rows}</div>', unsafe_allow_html=True)

    st.markdown('<div class="ts-divider" style="margin:4px 0 2px;"></div>', unsafe_allow_html=True)


# ── Character Tabs + ➕/➖ ─────────────────────────────────────────────
def render_char_tabs(db) -> None:
    """Render character tab row + add/remove buttons + mode-change hint."""
    ci = st.session_state.get("sp_active_char", 0)
    char_count = st.session_state.sp_num_chars
    MAX_CHAR_COLS = 5
    _main_char_idx = st.session_state.get("sp_main_char", 0)

    _ctab_all = st.columns(MAX_CHAR_COLS + 2)
    for idx in range(char_count):
        with _ctab_all[idx % MAX_CHAR_COLS]:
            cnt = len(_tags(idx))
            _gi = {"female":"♀","male":"♂","futa":"⚧","other":"○","all":"🌐"}.get(
                st.session_state.get(f"c{idx}_gender", "female"), "♀"
            )
            is_active = (idx == ci)
            is_main   = (idx == _main_char_idx)
            _star    = "⭐ " if is_main else ""
            _arrow   = "▶ " if is_active else ""
            _tab_lbl = f"{_arrow}{_star}Char {idx+1} {_gi}({cnt})"
            if st.button(_tab_lbl, key=f"ch_tab_{idx}",
                         type="primary" if is_active else "secondary",
                         use_container_width=True):
                st.session_state.sp_active_char = idx
                _save_tags_state()
                st.rerun()

    # Set Main Character button
    if char_count >= 2:
        _ci_cur  = st.session_state.get("sp_active_char", 0)
        _main_now = st.session_state.get("sp_main_char", 0)
        if _ci_cur != _main_now:
            if st.button(f"⭐ ตั้ง Char {_ci_cur+1} เป็นตัวหลัก", key="set_main_char",
                         help=f"Char {_ci_cur+1} จะได้รับ weight boost ในการ generate"):
                st.session_state.sp_main_char = _ci_cur
                if st.session_state.sp_main_char >= st.session_state.sp_num_chars:
                    st.session_state.sp_main_char = 0
                st.rerun()
        else:
            st.caption(f"⭐ Char {_ci_cur+1} คือตัวหลักอยู่แล้ว")

    # ➕ Add char
    with _ctab_all[MAX_CHAR_COLS]:
        if char_count < MAX_CHARS:
            _next_mode = {1:"→ 👫 Couple",2:"→ 👥 Group",3:"→ 👥 4คน",4:"→ 👥 5คน"}.get(char_count,"➕")
            if st.button(_next_mode, key="ch_add",
                         help=f"เพิ่มตัวละคร: {char_count}→{char_count+1} คน",
                         use_container_width=True):
                st.session_state.sp_num_chars += 1
                st.session_state.sp_active_char = st.session_state.sp_num_chars - 1
                st.session_state["_prompt_is_break"] = False
                st.session_state["sp_char_roles"] = {}
                st.session_state["_mode_changed_hint"] = True
                # filter solo tags from shared pool
                _new_nc2 = st.session_state.sp_num_chars
                _new_mode2 = "couple" if _new_nc2 == 2 else "group"
                _ALLOWED_ADD: dict[str, frozenset] = {
                    "couple": frozenset({"solo","couple","all"}),
                    "group":  frozenset({"solo","couple","group","all"}),
                }
                _ok_modes2 = _ALLOWED_ADD[_new_mode2]
                _old_shared2 = list(st.session_state.get("sp_shared_action_tags",[]))
                if _old_shared2:
                    _filtered2 = [
                        _stid2 for _stid2 in _old_shared2
                        if (db.get_tag_by_id(_stid2) or {}).get("mode","all") in _ok_modes2
                    ]
                    _removed2 = len(_old_shared2) - len(_filtered2)
                    st.session_state["sp_shared_action_tags"] = _filtered2
                    if _removed2 > 0:
                        st.toast(f"🧹 ลบ {_removed2} solo tag ออกจาก pool (ไม่ใช้ใน {_new_mode2})", icon="ℹ️")
                _sync(); st.rerun()

    # ➖ Remove char
    with _ctab_all[MAX_CHAR_COLS + 1]:
        if char_count > 1:
            _prev_mode = {2:"👤 Solo ←",3:"👫 Couple ←",4:"→ 3คน ←",5:"→ 4คน ←"}.get(char_count,"➖")
            if st.button(_prev_mode, key="ch_del",
                         help=f"ลบตัวละครที่ {char_count}",
                         use_container_width=True):
                _del = char_count - 1
                _reset_keys = [
                    f"c{_del}_tags", f"c{_del}_domain", f"c{_del}_category",
                    f"c{_del}_rating", f"c{_del}_gender", f"c{_del}_mode",
                    f"c{_del}_mode_manual", f"c{_del}_active_archs",
                    f"c{_del}_last_arch", f"c{_del}_open_sub",
                    f"c{_del}_open_sub_single",
                    f"arch_merge_mode_{_del}", f"arch_rating_unlock_{_del}",
                    f"show_arch_panel_{_del}",
                ]
                for _rk in _reset_keys:
                    if _rk in st.session_state:
                        del st.session_state[_rk]
                st.session_state.sp_num_chars -= 1
                if st.session_state.sp_active_char >= st.session_state.sp_num_chars:
                    st.session_state.sp_active_char = st.session_state.sp_num_chars - 1
                if st.session_state.get("sp_main_char",0) >= st.session_state.sp_num_chars:
                    st.session_state.sp_main_char = 0
                _init_char(_del)
                st.session_state["_prompt_is_break"] = False
                st.session_state["sp_char_roles"] = {}
                # filter shared tags for new mode
                _new_nc   = st.session_state.sp_num_chars
                _new_mode = "solo" if _new_nc == 1 else "couple" if _new_nc == 2 else "group"
                _ALLOWED_MODES: dict[str, frozenset] = {
                    "solo":   frozenset({"solo","all"}),
                    "couple": frozenset({"solo","couple","all"}),
                    "group":  frozenset({"solo","couple","group","all"}),
                }
                _ok_modes = _ALLOWED_MODES[_new_mode]
                _old_shared = list(st.session_state.get("sp_shared_action_tags",[]))
                if _old_shared:
                    _filtered_shared = [
                        _stid for _stid in _old_shared
                        if (db.get_tag_by_id(_stid) or {}).get("mode","all") in _ok_modes
                    ]
                    _removed_cnt = len(_old_shared) - len(_filtered_shared)
                    st.session_state["sp_shared_action_tags"] = _filtered_shared
                    if _removed_cnt > 0:
                        st.toast(f"🧹 ลบ {_removed_cnt} tag ที่ใช้ไม่ได้ใน {_new_mode} mode ออกจาก pool", icon="ℹ️")
                _sync(); st.rerun()

    # ── Mode-change onboarding hint ───────────────────────────────────
    if st.session_state.get("_mode_changed_hint"):
        _hint_nc   = st.session_state.get("sp_num_chars", 1)
        _hint_mode = "Couple 👫" if _hint_nc == 2 else "Group 👥"
        _hint_col  = "#60a5fa" if _hint_nc == 2 else "#4ade80"
        _hint_c1, _hint_c2 = st.columns([8, 1])
        with _hint_c1:
            st.markdown(
                f'<div style="padding:8px 12px;border-radius:10px;margin:4px 0 6px;'
                f'background:rgba(0,0,0,.3);border:1.5px solid {_hint_col}55;">'
                f'<div style="font-size:.75rem;color:{_hint_col};font-weight:800;margin-bottom:4px;">'
                f'✨ ตอนนี้อยู่ใน {_hint_mode} mode</div>'
                f'<div style="font-size:.64rem;color:#94a3b8;line-height:1.6;">'
                f'<b style="color:#f472b6;">👤 ตัวละคร</b> — Tags ของแต่ละ Char tab แยกกัน<br>'
                f'<b style="color:{_hint_col};">🎬 ท่า + 🌍 ฉาก</b> — <b>ใช้ร่วมกันทุกตัวละคร</b> '
                f'เปลี่ยนใน Char ไหนก็เห็นทุก Char'
                f'</div></div>',
                unsafe_allow_html=True,
            )
        with _hint_c2:
            if st.button("✕", key="_dismiss_hint", help="ปิด"):
                del st.session_state["_mode_changed_hint"]
                st.rerun()

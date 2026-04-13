from __future__ import annotations
# pages/tags/section_picker.py
# 🏷️ Picker tab: search, domain nav, category nav, action/scene banners,
# archetype expander (imported), tag grid with Show More
import streamlit as st
from core.tags_const import (
    CAT_TH, SUBCAT_TH, SUBCAT_RATING, UI_HIDDEN_SUBCATS,
    RATING_POOL, MODE_SUBCAT_SHOW,
)
from core.tags_page_config import (
    DOMAIN_MAP as DOMAIN_MAP_FIXED,
    SFW_HIDDEN_DOMAINS, SFW_HIDDEN_CATS, ECCHI_HIDDEN_CATS,
    CAT_LABEL as _CAT_LABEL_OVERRIDE,
    DOMAIN_MODE_LABELS as _DOMAIN_MODE_LABELS_CFG,
)
from core.tags_actions import _sync
from core.tags_toggle import _toggle
from core.tags_random import _auto_expand_subs


def _tags(i: int) -> list:
    return list(st.session_state.get(f"c{i}_tags", []))


def _mask(text: str, is_nsfw_context: bool) -> str:
    if st.session_state.get("sp_privacy_mode", False) and is_nsfw_context:
        return "🔒 ···"
    return text


def render(ci: int, db) -> None:
    """Render the full 🏷️ Picker tab."""
    # ── DB guard ────────────────────────────────────────────────────
    _db_ok = db.use_sqlite or (db._json_data and db._json_data.get("categories"))
    if not _db_ok:
        st.warning(
            "⚠️ **ไม่พบฐานข้อมูล Tags** — ไม่พบ `master_database.json` ใน path ใดเลย\n\n"
            "📂 วางไฟล์ได้ที่ใดก็ได้ใน:\n"
            "- `data/master_database.json` ← **แนะนำ (สั้นที่สุด)**\n"
            "- `data/assets/db/master_database.json`\n"
            "- `data/db/master_database.json`\n\n"
            "หรือรัน: `python -c \"from core.master_db import build_master_db; build_master_db()\"`"
        )

    # ── Archetype expander ───────────────────────────────────────────
    from pages.tags.section_archetype import render as _render_arch
    _render_arch(ci)

    with st.container():
        # ── Search bar ────────────────────────────────────────────────
        s_col, c_col = st.columns([6, 1])
        with s_col:
            st.session_state.sp_search = st.text_input(
                "🔍", value=st.session_state.sp_search, key="picker_search_box",
                placeholder="ค้นหา tag... (ไทย / EN)", label_visibility="collapsed")
        with c_col:
            if st.button("✕", use_container_width=True, help="ล้างการค้นหา"):
                st.session_state.sp_search = ""; st.rerun()

        search = st.session_state.get("sp_search", "").strip().lower()
        _search_token_ids: set | None = None
        if search:
            try:
                _token_hits = db.search_by_token(search)
                _search_token_ids = {r["id"] for r in _token_hits} if _token_hits else None
            except Exception:
                _search_token_ids = None

        # ── Domain visibility + labels ───────────────────────────────
        _r_cur = st.session_state.get("sp_global_rating", "sfw")
        all_domains = list(DOMAIN_MAP_FIXED.keys())
        visible_domains = (
            [d for d in all_domains if d not in SFW_HIDDEN_DOMAINS]
            if _r_cur == "sfw" else list(all_domains)
        )
        if not visible_domains:
            visible_domains = all_domains[:1]

        _num_chars_dom = st.session_state.get("sp_num_chars", 1)
        _dom_mode = (
            "group"  if _num_chars_dom >= 3 else
            "couple" if _num_chars_dom == 2 else
            "solo"
        )
        _mode_label_map = _DOMAIN_MODE_LABELS_CFG.get(_dom_mode, {})
        privacy = st.session_state.get("sp_privacy_mode", False)

        # ── Domain keys ───────────────────────────────────────────────
        _CHAR_DOMAINS  = {"🎭 ตัวละคร", "💎 ร่างกาย", "👗 ชุด", "✨ พิเศษ"}
        _ACTION_DOMAIN = "🎬 การกระทำ"
        _SCENE_DOMAIN  = "🌍 ฉาก"

        # ── Per-domain selected-count ─────────────────────────────────
        _cat_to_dom: dict[str, str] = {}
        for _ddk, _ddk_cats in DOMAIN_MAP_FIXED.items():
            for _ddc in _ddk_cats:
                _cat_to_dom[_ddc] = _ddk
        _dom_sel_count: dict[str, int] = {d: 0 for d in visible_domains}
        _cur_tag_ids = st.session_state.get(f"c{ci}_tags", [])
        _all_arch_ids_dom: set[str] = set()
        for _a_ids in st.session_state.get(f"c{ci}_arch_owned", {}).values():
            _all_arch_ids_dom.update(_a_ids)
        _user_tags_dom = set(st.session_state.get(f"c{ci}_user_tags", set()))
        _display_ids_dom = _user_tags_dom | (set(_cur_tag_ids) - _all_arch_ids_dom)
        for _sel_tid in _display_ids_dom:
            _sel_tag = db.get_tag_by_id(_sel_tid)
            if _sel_tag:
                _sel_cat = _sel_tag.get("category", "")
                _sel_dom = _cat_to_dom.get(_sel_cat)
                if _sel_dom in _dom_sel_count:
                    _dom_sel_count[_sel_dom] += 1
        if _SCENE_DOMAIN in _dom_sel_count:
            _dom_sel_count[_SCENE_DOMAIN] += len(st.session_state.get("sp_scene_tags", []))
        _ac_dom_mode_now = (
            "group"  if st.session_state.get("sp_num_chars", 1) >= 3 else
            "couple" if st.session_state.get("sp_num_chars", 1) == 2 else
            "solo"
        )
        if _ac_dom_mode_now in ("couple", "group") and _ACTION_DOMAIN in _dom_sel_count:
            _dom_sel_count[_ACTION_DOMAIN] = len(st.session_state.get("sp_shared_action_tags", []))

        _action_count = _dom_sel_count.get(_ACTION_DOMAIN, 0) if _ACTION_DOMAIN in visible_domains else 0
        _scene_count  = _dom_sel_count.get(_SCENE_DOMAIN, 0)  if _SCENE_DOMAIN  in visible_domains else 0

        _is_multi_char = _ac_dom_mode_now in ("couple", "group")
        _own_col    = "#60a5fa" if _ac_dom_mode_now == "couple" else "#4ade80"
        _action_label = "🎬 ท่า"

        _char_visible_doms = [d for d in visible_domains if d in _CHAR_DOMAINS]
        _DOMAIN_TIPS = {
            "🎭 ตัวละคร": "เชื้อชาติ · ผม · ตา · สีหน้า",
            "💎 ร่างกาย": "สัดส่วน · รูปทรง · รายละเอียด",
            "👗 ชุด": "เสื้อผ้า · ชุดชั้นใน",
            "✨ พิเศษ": "สไตล์ศิลปะ",
            _ACTION_DOMAIN: ("🌐 ใช้ร่วมกันทุกตัวละคร — ท่าทาง · การกระทำ" if _is_multi_char else "ท่าทาง · การกระทำ"),
            _SCENE_DOMAIN:  ("🌐 ใช้ร่วมกันทุกตัวละคร — ฉาก · แสง · สถานที่" if _is_multi_char else "ฉาก · แสง · สถานที่"),
        }
        _shared_doms = [d for d in [_ACTION_DOMAIN, _SCENE_DOMAIN] if d in visible_domains]
        _all_flat_doms = _char_visible_doms + _shared_doms

        _cur_active_dom = st.session_state.get(f"c{ci}_domain", visible_domains[0])
        if _cur_active_dom not in visible_domains:
            _cur_active_dom = visible_domains[0]
            st.session_state[f"c{ci}_domain"] = _cur_active_dom

        if _is_multi_char:
            st.markdown(
                f'<div style="font-size:.6rem;color:#64748b;padding:2px 0 4px;">'
                f'<span style="color:#f472b6;">👤 ลักษณะ/ร่างกาย/ชุด</span> = เฉพาะตัวนี้'
                f' &nbsp;·&nbsp; '
                f'<span style="color:{_own_col};font-weight:700;">🌐 ท่า + ฉาก</span> = ใช้ร่วมทุกตัวละคร'
                f'</div>',
                unsafe_allow_html=True,
            )

        # ── Domain nav row ────────────────────────────────────────────
        st.markdown('<div class="domain-nav-zone"></div>', unsafe_allow_html=True)
        _flat_cols = st.columns(len(_all_flat_doms))
        for _fdi, _fdk in enumerate(_all_flat_doms):
            with _flat_cols[_fdi]:
                _fdk_lbl     = _mode_label_map.get(_fdk, _fdk)
                _fdk_cnt     = _dom_sel_count.get(_fdk, 0)
                _fdk_tip     = _DOMAIN_TIPS.get(_fdk, "")
                _is_shared   = _fdk in (_ACTION_DOMAIN, _SCENE_DOMAIN)
                _shared_badge = " 🌐" if _is_shared and _is_multi_char else ""
                _sel_badge    = f"  ✓{_fdk_cnt}" if _fdk_cnt else ""
                _btn_lbl      = f"{_fdk_lbl}{_shared_badge}{_sel_badge}"
                if st.button(_btn_lbl, key=f"flat_dom_{_fdk}_{ci}",
                             type="primary" if _cur_active_dom == _fdk else "secondary",
                             use_container_width=True, help=_fdk_tip):
                    st.session_state[f"c{ci}_domain"] = _fdk
                    if _fdk in _CHAR_DOMAINS:
                        st.session_state[f"c{ci}_last_char_domain"] = _fdk
                    _fc = DOMAIN_MAP_FIXED[_fdk]
                    if _r_cur == "sfw":   _fc = [c for c in _fc if c not in SFW_HIDDEN_CATS] or _fc
                    elif _r_cur == "ecchi": _fc = [c for c in _fc if c not in ECCHI_HIDDEN_CATS] or _fc
                    st.session_state[f"c{ci}_category"] = _fc[0]
                    st.rerun()

        active_dom = _cur_active_dom
        _main_tab = (
            "action" if active_dom == _ACTION_DOMAIN else
            "scene"  if active_dom == _SCENE_DOMAIN  else
            "char"
        )
        st.session_state[f"c{ci}_main_tab"] = _main_tab

        # ── Action + Scene summary strip ──────────────────────────────
        _ac_ids_summary = (
            st.session_state.get("sp_shared_action_tags", [])
            if _ac_dom_mode_now in ("couple", "group") else
            [t for t in _cur_tag_ids
             if (lambda _t: _t and _t.get("category","") in
                 {"actions_general","actions_intimate","actions_explicit","fluids_effects"}
                 )(db.get_tag_by_id(t))]
        )
        _sc_ids_summary = st.session_state.get("sp_scene_tags", [])
        _ac_names_sum = [db.get_tag_by_id(_aid).get("ui",_aid)
                         for _aid in _ac_ids_summary[:5] if db.get_tag_by_id(_aid)]
        _sc_names_sum = [db.get_tag_by_id(_sid).get("ui",_sid)
                         for _sid in _sc_ids_summary[:4] if db.get_tag_by_id(_sid)]
        _ac_more = f" +{len(_ac_ids_summary)-5}" if len(_ac_ids_summary) > 5 else ""
        _sc_more = f" +{len(_sc_ids_summary)-4}" if len(_sc_ids_summary) > 4 else ""
        _sum_ac_txt = (", ".join(_ac_names_sum) + _ac_more) if _ac_names_sum else "—"
        _sum_sc_txt = (", ".join(_sc_names_sum) + _sc_more) if _sc_names_sum else "—"
        _ac_col_sum = "#60a5fa" if _ac_dom_mode_now == "couple" else "#4ade80" if _ac_dom_mode_now == "group" else "#94a3b8"
        _sum_active_style = "background:rgba(0,0,0,.25);border-color:rgba(99,102,241,.45);"
        _ac_sum_style = _sum_active_style if _action_count else "background:rgba(0,0,0,.1);border-color:rgba(51,65,85,.4);"
        _sc_sum_style = _sum_active_style if _scene_count  else "background:rgba(0,0,0,.1);border-color:rgba(51,65,85,.4);"
        _shared_pill = (
            f'<span style="font-size:.52rem;color:{_ac_col_sum};background:rgba(96,165,250,.1);'
            f'border:1px solid rgba(96,165,250,.25);border-radius:4px;padding:1px 4px;'
            f'margin-right:3px;white-space:nowrap;font-weight:700;">🌐 ร่วมกัน</span>'
            if _is_multi_char else ""
        )
        _pill_ac = _shared_pill if _is_multi_char else ""
        _pill_sc = _shared_pill if _is_multi_char else ""
        _ab = f"({_action_count})" if _action_count else None
        _sb = f"({_scene_count})"  if _scene_count  else None
        st.markdown(
            f'<div style="display:flex;gap:6px;padding:4px 0 2px;font-size:.62rem;">'
            f'<div style="flex:1;border:1px solid;border-radius:7px;padding:4px 9px;{_ac_sum_style}display:flex;align-items:center;gap:5px;overflow:hidden;">'
            f'{_pill_ac}'
            f'<span style="color:{_ac_col_sum};font-weight:700;white-space:nowrap;">{_action_label} {_ab or "(0)"}</span>'
            f'<span style="color:#475569;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{_sum_ac_txt}</span>'
            f'</div>'
            f'<div style="flex:1;border:1px solid;border-radius:7px;padding:4px 9px;{_sc_sum_style}display:flex;align-items:center;gap:5px;overflow:hidden;">'
            f'{_pill_sc}'
            f'<span style="color:#38bdf8;font-weight:700;white-space:nowrap;">🌍 ฉาก {_sb or "(0)"}</span>'
            f'<span style="color:#475569;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{_sum_sc_txt}</span>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        # ── Breadcrumb ────────────────────────────────────────────────
        _active_cat_now = st.session_state.get(f"c{ci}_category", "")
        _bc_cat_lbl = _CAT_LABEL_OVERRIDE.get(_active_cat_now, CAT_TH.get(_active_cat_now, ""))
        _bc_dom_lbl = _mode_label_map.get(active_dom, active_dom)
        st.markdown(
            f'<div class="nav-breadcrumb"><span class="bc-domain">{_bc_dom_lbl}</span>'
            f'<span class="bc-sep">›</span><span class="bc-cat">{_bc_cat_lbl or "เลือกหมวด"}</span></div>',
            unsafe_allow_html=True,
        )

        # ── Render active domain ──────────────────────────────────────
        dom_key = active_dom
        dom_idx = visible_domains.index(dom_key) if dom_key in visible_domains else 0

        sub_cats_all = DOMAIN_MAP_FIXED[dom_key]
        if _r_cur == "sfw":
            sub_cats = [c for c in sub_cats_all if c not in SFW_HIDDEN_CATS]
        elif _r_cur == "ecchi":
            sub_cats = [c for c in sub_cats_all if c not in ECCHI_HIDDEN_CATS]
        else:
            sub_cats = sub_cats_all
        if not sub_cats:
            sub_cats = sub_cats_all

        # Gender guard: hide body_details not matching current gender
        _cur_gender = st.session_state.get(f"c{ci}_gender", "all")
        _BODY_DETAIL_CATS = {"body_details_female","body_details_male","body_details_futa"}
        _GENDER_TO_BODY_CAT = {"female":"body_details_female","male":"body_details_male","futa":"body_details_futa"}
        if _cur_gender in _GENDER_TO_BODY_CAT:
            _allowed_body_cat = _GENDER_TO_BODY_CAT[_cur_gender]
            sub_cats = [c for c in sub_cats if c not in _BODY_DETAIL_CATS or c == _allowed_body_cat]

        active_cat = st.session_state.get(f"c{ci}_category", sub_cats[0])
        if active_cat not in sub_cats:
            active_cat = sub_cats[0]

        # ── Category nav ──────────────────────────────────────────────
        if len(sub_cats) > 1:
            _AC_FLOW_CATS = ["actions_general","actions_intimate","actions_explicit","fluids_effects"]
            _is_action_flow = all(c in _AC_FLOW_CATS for c in sub_cats) and len(sub_cats) >= 2

            if _is_action_flow:
                # Step-flow progress bar for action domain
                _STEP_META = {
                    "actions_general":  {"n":1,"lbl":"ท่าทาง", "col":"#4ade80","icon":"🟢"},
                    "actions_intimate": {"n":2,"lbl":"เกริ่นนำ","col":"#f59e0b","icon":"🟡"},
                    "actions_explicit": {"n":3,"lbl":"ร่วมรัก", "col":"#f43f5e","icon":"🔴"},
                    "fluids_effects":   {"n":4,"lbl":"FX / จบ","col":"#a78bfa","icon":"✨"},
                }
                _active_step_idx = sub_cats.index(active_cat) if active_cat in sub_cats else 0
                _ac_pool = (
                    st.session_state.get("sp_shared_action_tags", [])
                    if _ac_dom_mode_now in ("couple","group") else _tags(ci)
                )
                _cat_counts: dict[str,int] = {}
                for _pt in _ac_pool:
                    _pt_cat = (db.get_tag_by_id(_pt) or {}).get("category","")
                    if _pt_cat in _AC_FLOW_CATS:
                        _cat_counts[_pt_cat] = _cat_counts.get(_pt_cat,0) + 1

                _NUM_WORDS = ["①","②","③","④"]
                _step_html = (
                    '<div style="display:flex;align-items:center;gap:0;'
                    'margin:4px 0 6px;width:100%;padding:0 1px;">'
                )
                for _si, _sc in enumerate(sub_cats):
                    _sm = _STEP_META.get(_sc, {"n":_si+1,"lbl":_sc,"col":"#94a3b8","icon":"●"})
                    _is_sel  = (_sc == active_cat)
                    _is_done = (_si < _active_step_idx)
                    _cnt     = _cat_counts.get(_sc, 0)
                    _privacy_lbl = "🔒" if (privacy and _sc in SFW_HIDDEN_CATS) else _sm["lbl"]
                    if _is_done:
                        _bg, _tcol, _bdr, _op = "rgba(74,222,128,.08)", "#4ade80", "1px solid rgba(74,222,128,.3)", "0.65"
                    elif _is_sel:
                        _bg, _tcol, _bdr, _op = "rgba(0,0,0,.35)", _sm["col"], f"2px solid {_sm['col']}", "1"
                    else:
                        _bg, _tcol, _bdr, _op = "transparent", "#475569", "1px solid #1e293b", "0.45"
                    _badge_html = (
                        f'<span style="display:inline-block;background:{_sm["col"]}33;color:{_sm["col"]};'
                        f'font-size:.48rem;padding:1px 5px;border-radius:8px;'
                        f'font-weight:700;margin-left:3px;vertical-align:middle;">{_cnt}</span>'
                        if _cnt > 0 else ""
                    )
                    _done_tick = ' <span style="font-size:.5rem;color:#4ade80;">✓</span>' if _is_done else ""
                    _step_html += (
                        f'<div style="flex:1;text-align:center;padding:5px 3px 6px;border-radius:8px;'
                        f'background:{_bg};border:{_bdr};opacity:{_op};'
                        f'transition:all .15s;box-sizing:border-box;">'
                        f'<div style="font-size:.5rem;color:{_tcol};opacity:.7;'
                        f'font-weight:600;letter-spacing:.04em;margin-bottom:2px;">'
                        f'{_NUM_WORDS[_si]} STEP{_done_tick}</div>'
                        f'<div style="font-size:.7rem;color:{_tcol};'
                        f'font-weight:{"800" if _is_sel else "500"};">'
                        f'{_sm["icon"]} {_privacy_lbl}{_badge_html}</div>'
                        f'</div>'
                    )
                    if _si < len(sub_cats) - 1:
                        _arr_col = "#4ade8055" if _is_done else "#1e293b"
                        _step_html += (
                            f'<div style="color:{_arr_col};font-size:.75rem;'
                            f'padding:0 1px;flex-shrink:0;line-height:1;">›</div>'
                        )
                _step_html += '</div>'
                st.markdown(_step_html, unsafe_allow_html=True)

                sc_cols = st.columns(len(sub_cats))
                for sc_idx, _sc_cat in enumerate(sub_cats):
                    _sc_lbl = _STEP_META.get(_sc_cat, {}).get("lbl", _sc_cat)
                    _btn_label = "🔒" if (privacy and _sc_cat in SFW_HIDDEN_CATS) else _sc_lbl
                    with sc_cols[sc_idx]:
                        if st.button(_btn_label, key=f"h_cat_{_sc_cat}_{dom_idx}_{ci}",
                                     type="primary" if active_cat == _sc_cat else "secondary",
                                     use_container_width=True):
                            st.session_state[f"c{ci}_domain"] = dom_key
                            st.session_state[f"c{ci}_category"] = _sc_cat
                            _auto_expand_subs(ci); st.rerun()
            else:
                # Standard category picker
                st.markdown('<div class="cat-picker-zone"></div>', unsafe_allow_html=True)
                sc_cols = st.columns(len(sub_cats))
                for sc_idx, _sc_cat in enumerate(sub_cats):
                    is_nsfw_cat = _sc_cat in SFW_HIDDEN_CATS
                    display_cat = (
                        "🔒" if privacy and is_nsfw_cat else
                        _CAT_LABEL_OVERRIDE.get(_sc_cat, CAT_TH.get(_sc_cat, _sc_cat))
                    )
                    with sc_cols[sc_idx]:
                        if st.button(display_cat, key=f"h_cat_{_sc_cat}_{dom_idx}_{ci}",
                                     type="primary" if active_cat == _sc_cat else "secondary",
                                     use_container_width=True):
                            st.session_state[f"c{ci}_domain"] = dom_key
                            st.session_state[f"c{ci}_category"] = _sc_cat
                            _auto_expand_subs(ci); st.rerun()

        # Resolve target category (search = all cats, normal = active_cat)
        cat = active_cat
        _search_cats_scope = sub_cats if search else [active_cat]

        # ── Scene domain banner ───────────────────────────────────────
        _is_scene_domain  = dom_key == "🌍 ฉาก"
        _is_action_domain = dom_key == "🎬 การกระทำ"

        if _is_scene_domain:
            _sc_tag_count = len(st.session_state.get("sp_scene_tags", []))
            _sc_badge = f" ({_sc_tag_count} เลือก)" if _sc_tag_count else ""
            _sc_hdr_col, _sc_clr_col = st.columns([5, 1])
            with _sc_hdr_col:
                st.markdown(
                    f'''<div style="padding:6px 12px;border-radius:8px;margin-bottom:6px;
background:rgba(14,39,60,.5);border:1px solid rgba(56,189,248,.35);">
<span style="font-size:.78rem;color:#38bdf8;font-weight:700;">🌍 ฉาก / มุมกล้อง{_sc_badge}</span>
<span style="font-size:.68rem;color:#64748b;margin-left:8px;">
⚙️ ใช้ร่วมกัน <b style="color:#94a3b8;">ทุกตัวละคร</b> — ไม่ผูกกับตัวใดตัวหนึ่ง
</span></div>''', unsafe_allow_html=True,
                )
            with _sc_clr_col:
                if _sc_tag_count and st.button("✕ ล้าง", key=f"scene_clr_inline_{ci}",
                                                use_container_width=True, help="ล้าง scene tags ทั้งหมด"):
                    st.session_state["sp_scene_tags"] = []; st.rerun()

        # ── Action domain banner ──────────────────────────────────────
        if _is_action_domain:
            _render_action_banner(ci, db, dom_key, dom_idx)

        # ── Build subcats list ────────────────────────────────────────
        r_pool = RATING_POOL[_r_cur]
        g_filter = st.session_state.get(f"c{ci}_gender", "all")
        _num_chars_pk = st.session_state.get("sp_num_chars", 1)
        mode_filter = (
            "group"  if _num_chars_pk >= 3 else
            "couple" if _num_chars_pk == 2 else
            "solo"
        )
        cur_ids = _tags(ci)
        _all_arch_ids: set[str] = set()
        for _a_ids in st.session_state.get(f"c{ci}_arch_owned", {}).values():
            _all_arch_ids.update(_a_ids)
        _user_tags_set = set(st.session_state.get(f"c{ci}_user_tags", set()))
        user_display_ids: set[str] = _user_tags_set | (set(cur_ids) - _all_arch_ids)

        if search and len(_search_cats_scope) > 1:
            _seen_sub_names_s: set = set()
            _all_subcats_search = []
            for _sc in _search_cats_scope:
                for _s in db.get_subcategories(_sc):
                    if _s["name"] not in _seen_sub_names_s:
                        _s_copy = dict(_s)
                        _s_copy["_parent_cat"] = _sc
                        _all_subcats_search.append(_s_copy)
                        _seen_sub_names_s.add(_s["name"])
            subcats = sorted(_all_subcats_search, key=lambda s: SUBCAT_RATING.get(s["name"],"sfw"))
        else:
            _raw_subcats = db.get_subcategories(cat)
            subcats = sorted([dict(s, _parent_cat=cat) for s in _raw_subcats],
                             key=lambda s: SUBCAT_RATING.get(s["name"],"sfw"))

        # ── PASS 1: filter visible subcats ───────────────────────────
        _visible_subcats: list[dict] = []
        _SOLO_NAMED_SUBS = frozenset({"solo","solo_female","solo_male","solo_futa"})
        _GROUP_NAMED_SUBS = frozenset({"group"})
        _SOLO_GENDER_MAP = {"solo_female":"female","solo_male":"male","solo_futa":"futa"}
        _STRICT_ACTION_MODES: dict[str,frozenset] = {
            "solo":   frozenset({"solo","all"}),
            "couple": frozenset({"couple","all"}),
            "group":  frozenset({"group","all"}),
        }
        _bypass_cats = {
            "character_appearance","character_body","character_hair","character_expression",
            "clothing_outer","clothing_inner",
            "body_details_female","body_details_male","body_details_futa","special_art",
        }
        from core.tags_toggle import _SINGLE_SELECT_GROUPS

        for sub in subcats:
            sub_name = sub["name"]
            if sub_name in UI_HIDDEN_SUBCATS:
                continue
            _eff_cat = sub.get("_parent_cat", cat)
            sub_rating = SUBCAT_RATING.get(sub_name, "sfw")
            is_nsfw_sub = sub_rating in ("nsfw","ecchi","explicit")

            # Gender arg
            if _eff_cat == "body_details_female":   g_arg = "female"
            elif _eff_cat == "body_details_male":   g_arg = "male"
            elif _eff_cat == "body_details_futa":   g_arg = "futa"
            elif sub_name == "build" and g_filter not in ("all","other",None): g_arg = g_filter
            else: g_arg = None if g_filter == "all" else g_filter

            _is_body_detail = _eff_cat in ("body_details_female","body_details_male","body_details_futa")
            _should_dedup = (g_arg is None) and not _is_body_detail
            tags = db.get_tags(category=_eff_cat, subcategory=sub_name, gender=g_arg,
                               include_deprecated=False, dedup_by_prompt=_should_dedup)
            if not tags and g_arg is not None and not _is_body_detail:
                tags = db.get_tags(category=_eff_cat, subcategory=sub_name, gender="all",
                                   include_deprecated=False, dedup_by_prompt=True)
            tags = [t for t in tags if t.get("rating","sfw") in r_pool]

            _bypass_mode_filter = _eff_cat in _bypass_cats
            if not _bypass_mode_filter:
                allowed_subs = MODE_SUBCAT_SHOW.get(mode_filter, set())
                if sub_name not in allowed_subs:
                    continue
                if _is_action_domain:
                    if sub_name in _SOLO_NAMED_SUBS and mode_filter != "solo":
                        continue
                    if sub_name in _GROUP_NAMED_SUBS and mode_filter != "group":
                        continue
                if sub_name in _SOLO_GENDER_MAP:
                    _required_gender = _SOLO_GENDER_MAP[sub_name]
                    if g_filter not in ("all", _required_gender):
                        continue
                if _is_action_domain:
                    _allowed_modes = _STRICT_ACTION_MODES.get(mode_filter, frozenset({"all"}))
                    tags = [t for t in tags if t.get("mode","solo") in _allowed_modes]
                else:
                    if mode_filter == "solo":
                        tags = [t for t in tags if t.get("mode","solo") in ("solo","all")]
                    elif mode_filter == "couple":
                        tags = [t for t in tags if t.get("mode","solo") in ("couple","solo","all")]
                    elif mode_filter == "group":
                        tags = [t for t in tags if t.get("mode","solo") in ("group","couple","solo","all")]
            if not tags:
                continue

            # Search filter
            if search:
                if _search_token_ids is not None:
                    tags = [t for t in tags if t["id"] in _search_token_ids]
                else:
                    tags = [t for t in tags if
                            search in t.get("ui","").lower() or
                            search in t.get("prompt","").lower()]
            if not tags:
                continue

            _is_scene_sub = _eff_cat in ["scene_environment"]
            _ac_cats_set  = {"actions_general","actions_intimate","actions_explicit","fluids_effects"}
            _is_shared_action_sub = _is_action_domain and _eff_cat in _ac_cats_set

            _pool_for_cnt = (
                set(st.session_state.sp_scene_tags)
                if _is_scene_sub else
                set(st.session_state.get("sp_shared_action_tags",[]))
                if _is_shared_action_sub else
                user_display_ids
            )
            if _should_dedup and not _is_scene_sub:
                _deduped_prompts = {t["prompt"] for t in tags}
                cnt_sel = sum(
                    1 for _stid in _pool_for_cnt
                    if (db.get_tag_by_id(_stid) or {}).get("prompt","") in _deduped_prompts
                )
            else:
                cnt_sel = sum(1 for t in tags if t["id"] in _pool_for_cnt)

            display_sub = (
                "🔒 (ซ่อน)" if privacy and is_nsfw_sub else
                SUBCAT_TH.get(sub_name, sub_name)
            )

            # Single-select dominant group detection
            _sub_cgroups = {t.get("conflict_group","") for t in tags if t.get("conflict_group")}
            _sub_single_groups = _sub_cgroups & _SINGLE_SELECT_GROUPS
            _dominant_single = None
            if _sub_single_groups:
                for _sg in _sub_single_groups:
                    _sg_cnt = sum(1 for t in tags if t.get("conflict_group") == _sg)
                    if _sg_cnt >= len(tags) * 0.5:
                        _dominant_single = _sg
                        break

            _visible_subcats.append({
                "sub_name": sub_name, "display_sub": display_sub,
                "sub_rating": sub_rating, "cnt_sel": cnt_sel, "tags": tags,
                "_eff_cat": _eff_cat, "_is_scene_sub": _is_scene_sub,
                "_is_shared_action_sub": _is_shared_action_sub,
                "_should_dedup": _should_dedup,
                "_dominant_single": _dominant_single,
            })

        # ── PASS 2: render tag grid ───────────────────────────────────
        if not _visible_subcats:
            _active_cat_name = _CAT_LABEL_OVERRIDE.get(active_cat, CAT_TH.get(active_cat, active_cat))
            if _r_cur == "sfw" and active_cat in SFW_HIDDEN_CATS:
                _reason = "🔒 ต้องการเรตติ้ง Ecchi หรือ 18+ เพื่อดูหมวดนี้"
            elif _r_cur == "ecchi" and active_cat in ECCHI_HIDDEN_CATS:
                _reason = "🔒 ต้องการเรตติ้ง 18+ เพื่อดูหมวดนี้"
            elif search:
                _reason = f'🔍 ไม่พบ tag ที่ตรงกับ "{search}"'
            else:
                _reason = "ℹ️ ไม่มี tag ใน gender/mode นี้ — ลองเปลี่ยนเพศหรือจำนวนตัวละคร"
            st.caption(f"{_active_cat_name} — {_reason}")
        else:
            _all_sel_prompts: set[str] = set()
            for _stid in user_display_ids:
                _stag = db.get_tag_by_id(_stid)
                if _stag: _all_sel_prompts.add(_stag.get("prompt",""))

            _TAGS_PER_SEC = 6
            COLS = 3
            st.markdown('<div class="lv4-tags-area"></div>', unsafe_allow_html=True)

            _RATING_TIER = {
                "sfw":      ("sfw",  "🟢 SFW",   "#4ade80", "rgba(16,120,60,.15)"),
                "ecchi":    ("ecchi","🟡 Ecchi",  "#f59e0b", "rgba(92,60,10,.20)"),
                "nsfw":     ("nsfw", "🔴 18+",    "#f43f5e", "rgba(92,10,30,.22)"),
                "explicit": ("nsfw", "🔴 18+",    "#f43f5e", "rgba(92,10,30,.22)"),
            }
            _last_tier_key = None

            for _vs in _visible_subcats:
                sub_name              = _vs["sub_name"]
                tags                  = _vs["tags"]
                _is_scene_sub         = _vs["_is_scene_sub"]
                _is_shared_action_sub = _vs.get("_is_shared_action_sub", False)
                _sub_dedup            = _vs.get("_should_dedup", False)
                _sub_rating           = _vs["sub_rating"]
                _display_sub          = _vs["display_sub"]
                _dominant_single      = _vs.get("_dominant_single")
                _pool_chk = (
                    set(st.session_state.sp_scene_tags) if _is_scene_sub else
                    set(st.session_state.get("sp_shared_action_tags",[])) if _is_shared_action_sub else
                    user_display_ids
                )

                if _sub_dedup and not _is_scene_sub:
                    _sel_in   = [t for t in tags if t["prompt"] in _all_sel_prompts]
                    _unsel_in = [t for t in tags if t["prompt"] not in _all_sel_prompts]
                else:
                    _sel_in   = [t for t in tags if t["id"] in _pool_chk]
                    _unsel_in = [t for t in tags if t["id"] not in _pool_chk]
                _ordered = _sel_in + _unsel_in
                if not _ordered: continue

                # Rating tier separator
                _tier_info = _RATING_TIER.get(_sub_rating, _RATING_TIER["sfw"])
                _tier_key, _tier_lbl, _tier_col, _tier_bg = _tier_info
                if _tier_key != _last_tier_key:
                    _last_tier_key = _tier_key
                    _rating_scope_hint = {
                        "sfw":   "ปลอดภัย ใช้ได้ทุกที่",
                        "ecchi": "ยั่วยวน — ต้องการ Ecchi หรือ 18+",
                        "nsfw":  "เนื้อหาผู้ใหญ่ — ต้องการเรทติ้ง 18+",
                    }.get(_tier_key, "")
                    st.markdown(
                        f'<div style="display:flex;align-items:center;gap:8px;'
                        f'margin:14px 0 6px;padding:5px 10px;border-radius:8px;'
                        f'background:{_tier_bg};border:1px solid {_tier_col}33;">'
                        f'<span style="font-size:.78rem;font-weight:800;color:{_tier_col};">{_tier_lbl}</span>'
                        f'<span style="font-size:.6rem;color:#64748b;flex:1;">{_rating_scope_hint}</span>'
                        f'<span style="font-size:.55rem;color:#334155;">───────</span>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

                # Section label
                _cnt_sel = len(_sel_in)
                _badge   = f" · ✓{_cnt_sel}" if _cnt_sel else f" · {len(_ordered)}"
                _sel_mode_badge = (
                    '<span style="margin-left:6px;font-size:.6rem;color:#60a5fa;'
                    'background:rgba(96,165,250,.12);border:1px solid rgba(96,165,250,.3);'
                    'border-radius:4px;padding:1px 5px;font-weight:700;">◉ เลือกได้ 1</span>'
                    if _dominant_single else
                    '<span style="margin-left:6px;font-size:.6rem;color:#475569;'
                    'background:rgba(71,85,105,.08);border:1px solid rgba(71,85,105,.2);'
                    'border-radius:4px;padding:1px 5px;">☑ เลือกได้หลาย</span>'
                )
                st.markdown(
                    f'<div style="margin:8px 0 4px;padding:3px 8px;border-left:3px solid {_tier_col};'
                    f'font-size:.72rem;color:#94a3b8;font-weight:600;letter-spacing:.04em;'
                    f'display:flex;align-items:center;gap:4px;">'
                    f'{_display_sub}{_badge}{_sel_mode_badge}</div>',
                    unsafe_allow_html=True,
                )

                # Show More state
                _show_key = f"sm_{sub_name}_{dom_idx}_{ci}"
                _show_all = st.session_state.get(_show_key, False) or bool(search)
                _display  = _ordered if _show_all else _ordered[:_TAGS_PER_SEC]
                _hidden   = len(_ordered) - len(_display)

                # Tag grid
                for _row_s in range(0, len(_display), COLS):
                    _row_slice = _display[_row_s:_row_s + COLS]
                    _tcols = st.columns(COLS)
                    for _ci2, tag in enumerate(_row_slice):
                        with _tcols[_ci2]:
                            tid = tag["id"]
                            pool_ref = (
                                st.session_state.sp_scene_tags if _is_scene_sub else
                                st.session_state.get("sp_shared_action_tags",[]) if _is_shared_action_sub else
                                user_display_ids
                            )
                            if _sub_dedup and not _is_scene_sub and not _is_shared_action_sub:
                                tag_prompt = tag.get("prompt","")
                                is_sel = (tid in pool_ref) or bool(tag_prompt and tag_prompt in _all_sel_prompts)
                            else:
                                is_sel = tid in pool_ref

                            is_tag_nsfw     = tag.get("rating","sfw") == "nsfw"
                            _conflict_warns = st.session_state.get("conflict_warnings", set())
                            is_conflict     = tid in _conflict_warns

                            if privacy and is_tag_nsfw:
                                display_label = "🔒 ···" if not is_sel else "🔓 ···"
                            else:
                                display_label = tag.get("ui", tid)

                            _tag_mode = tag.get("mode","solo") if _is_action_domain else None
                            _MODE_BADGE_TINY = {"couple":" 👫","group":" 👥"}
                            _mode_sfx = _MODE_BADGE_TINY.get(_tag_mode, "")
                            _pfx = "⚠️ " if is_conflict else ("✓ " if is_sel else "")
                            lbl  = _pfx + display_label + _mode_sfx
                            _base_tip = "" if (privacy and is_tag_nsfw) else tag.get("prompt","")
                            if _is_scene_sub:
                                tip = (_base_tip + " │ 🌍 shared") if _base_tip else "🌍 shared"
                            elif _is_shared_action_sub:
                                tip = (_base_tip + " │ 🎬 shared ทุกตัวละคร") if _base_tip else "🎬 shared ทุกตัวละคร"
                            else:
                                tip = _base_tip

                            if st.button(lbl, key=f"t_{tid}_{sub_name}_{dom_idx}_{ci}",
                                         type="primary" if is_sel else "secondary",
                                         use_container_width=True, help=tip):
                                if _is_scene_sub:
                                    sl = list(st.session_state.sp_scene_tags)
                                    if tid in sl: sl.remove(tid)
                                    else: sl.append(tid)
                                    st.session_state.sp_scene_tags = sl
                                elif _is_shared_action_sub:
                                    sl = list(st.session_state.get("sp_shared_action_tags",[]))
                                    if tid in sl: sl.remove(tid)
                                    else: sl.append(tid)
                                    st.session_state.sp_shared_action_tags = sl
                                else:
                                    _toggle(ci, tid)
                                _sync(); st.rerun()

                if _hidden > 0:
                    if st.button(f"▼ +{_hidden} tag",
                                 key=f"more_{sub_name}_{dom_idx}_{ci}",
                                 use_container_width=True):
                        st.session_state[_show_key] = True; st.rerun()
                elif _show_all and not search and len(_ordered) > _TAGS_PER_SEC:
                    if st.button("▲ ย่อ",
                                 key=f"less_{sub_name}_{dom_idx}_{ci}",
                                 use_container_width=True):
                        st.session_state[_show_key] = False; st.rerun()


def _render_action_banner(ci: int, db, dom_key: str, dom_idx: int) -> None:
    """Render action domain ownership banner + role selector."""
    from core.tags_actions import _sync

    _ac_mode_color = {"solo":"#94a3b8","couple":"#60a5fa","group":"#4ade80"}
    _ac_num = st.session_state.get("sp_num_chars", 1)
    _ac_mode_now = "group" if _ac_num >= 3 else "couple" if _ac_num == 2 else "solo"
    _ac_col = _ac_mode_color.get(_ac_mode_now, "#94a3b8")
    _ac_mode_icon = {"solo":"👤","couple":"👫","group":"👥"}.get(_ac_mode_now, "👤")
    _AC_CATS = {"actions_general","actions_intimate","actions_explicit","fluids_effects"}
    _ac_is_shared = _ac_mode_now in ("couple","group")
    _ac_shared_ids = st.session_state.get("sp_shared_action_tags",[]) if _ac_is_shared else []

    # Build cross-char summary
    _ac_char_summaries = []
    if _ac_is_shared:
        _ac_shared_names = []
        for _atid in _ac_shared_ids[:4]:
            _at = db.get_tag_by_id(_atid)
            if _at: _ac_shared_names.append(_at.get("ui", _atid))
        _shared_label = (
            ", ".join(_ac_shared_names) + (f" +{len(_ac_shared_ids)-4}" if len(_ac_shared_ids) > 4 else "")
            if _ac_shared_ids else "—"
        )
        _ac_char_summaries.append({
            "idx":-1,"active":False,"g_sym":"🔀","g_col":_ac_col,
            "count":len(_ac_shared_ids),"label":_shared_label,"is_shared":True,
        })
    else:
        for _aci in range(_ac_num):
            _aci_tags = _tags(_aci)
            _aci_action_ids = [
                _atid for _atid in _aci_tags
                if (db.get_tag_by_id(_atid) or {}).get("category","") in _AC_CATS
            ]
            _aci_g = st.session_state.get(f"c{_aci}_gender","all")
            _aci_g_sym = {"female":"♀","male":"♂","futa":"⚧","other":"○","all":"🌐"}.get(_aci_g,"?")
            _aci_g_col = {"female":"#f472b6","male":"#60a5fa","futa":"#a78bfa","other":"#94a3b8","all":"#64748b"}.get(_aci_g,"#64748b")
            _aci_names = []
            for _atid in _aci_action_ids[:3]:
                _at = db.get_tag_by_id(_atid)
                if _at: _aci_names.append(_at.get("ui",_atid))
            _aci_label = ", ".join(_aci_names) if _aci_names else "—"
            if len(_aci_action_ids) > 3:
                _aci_label += f" +{len(_aci_action_ids)-3}"
            _ac_char_summaries.append({
                "idx":_aci,"active":(_aci == ci),
                "g_sym":_aci_g_sym,"g_col":_aci_g_col,
                "count":len(_aci_action_ids),"label":_aci_label,
            })

    # Summary HTML
    _sum_rows = ""
    _ac_mode_now_str = _ac_mode_now
    for _cs in _ac_char_summaries:
        _cs_bold = "font-weight:800;" if _cs.get("active") else "font-weight:500;opacity:.8;"
        _cs_bdr  = f"border:1.5px solid {_ac_col};" if _cs.get("active") else "border:1px solid #1e293b;"
        _cs_bg   = "background:rgba(0,0,0,.25);" if _cs.get("active") else ""
        if _cs.get("is_shared"):
            _row_label   = f'ท่า{_ac_mode_now_str}'
            _count_badge = f'({_cs["count"]} tags)' if _cs["count"] else 'ยังไม่เลือก'
            _sum_rows += (
                f'<div style="display:flex;align-items:center;gap:6px;padding:3px 8px;border-radius:6px;margin:2px 0;border:1px solid {_ac_col}44;background:rgba(0,0,0,.2);">'
                f'<span style="color:{_ac_col};font-size:.85rem;">🔀</span>'
                f'<span style="font-size:.68rem;color:{_ac_col};font-weight:700;">{_row_label} — ใช้ร่วมกันทุกตัวละคร</span>'
                f'<span style="font-size:.6rem;color:#475569;margin-left:4px;">{_count_badge}</span>'
                f'<span style="font-size:.6rem;color:#64748b;flex:1;text-align:right;">{_cs["label"]}</span>'
                f'</div>'
            )
        else:
            _cs_arrow = " ◀ กำลังแก้" if _cs.get("active") else ""
            _sum_rows += (
                f'<div style="display:flex;align-items:center;gap:6px;padding:3px 8px;border-radius:6px;margin:2px 0;{_cs_bdr}{_cs_bg}">'
                f'<span style="color:{_cs["g_col"]};font-size:.8rem;min-width:14px;">{_cs["g_sym"]}</span>'
                f'<span style="font-size:.65rem;color:#94a3b8;{_cs_bold}">ตัวละคร {_cs["idx"]+1}</span>'
                f'<span style="font-size:.6rem;color:#475569;margin-left:2px;">({_cs["count"]} tags)</span>'
                f'<span style="font-size:.6rem;color:#64748b;flex:1;text-align:right;">{_cs["label"]}</span>'
                f'<span style="font-size:.55rem;color:{_ac_col};">{_cs_arrow}</span>'
                f'</div>'
            )

    _mode_scope_map = {
        "solo":   "🟢 เห็น: ท่าเดี่ยว (solo) เท่านั้น",
        "couple": "🔵 เห็น: เฉพาะท่าคู่ (couple)",
        "group":  "🟩 เห็น: เฉพาะท่าหมู่ (group)",
    }
    _mode_scope_txt = _mode_scope_map.get(_ac_mode_now, "")
    _ac_ownership_note = (
        f'<b style="color:{_ac_col};">ท่าคู่/หมู่ = shared ทุกตัวละคร</b> (เหมือน 🌍 ฉาก)'
        if _ac_mode_now in ("couple","group") else
        f'<b style="color:#94a3b8;">ท่าเดี่ยว = ผูกกับตัวละคร {ci+1}</b> เท่านั้น'
    )

    _ac_hdr_col, _ac_clr_col = st.columns([5, 1])
    with _ac_hdr_col:
        st.markdown(
            f'<div style="padding:6px 10px;border-radius:8px;margin-bottom:4px;'
            f'background:rgba(0,0,0,.3);border:1px solid {_ac_col}55;">'
            f'<div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">'
            f'<span style="color:{_ac_col};font-weight:800;font-size:.82rem;">{_ac_mode_icon} การกระทำ — MODE: {_ac_mode_now.upper()}</span>'
            f'<span style="font-size:.6rem;color:#475569;margin-left:auto;">{_mode_scope_txt}</span>'
            f'</div>'
            f'<div style="font-size:.6rem;color:#64748b;margin-bottom:4px;">'
            f'🔀 {_ac_ownership_note}'
            f'</div>'
            + _sum_rows
            + f'</div>',
            unsafe_allow_html=True,
        )
    with _ac_clr_col:
        if _ac_is_shared:
            _shared_action_count = len(st.session_state.get("sp_shared_action_tags",[]))
            if _shared_action_count > 0:
                if st.button(f"✕ ล้าง\n({_shared_action_count})", key=f"action_clr_{ci}",
                             use_container_width=True,
                             help=f"ล้าง shared action tags ทั้งหมด ({_shared_action_count} tags)"):
                    st.session_state["sp_shared_action_tags"] = []
                    _sync()
                    st.toast("🧹 ล้าง shared action tags แล้ว", icon="✅"); st.rerun()
        else:
            _ac_cur_action_count = sum(
                1 for _atid in _tags(ci)
                if (db.get_tag_by_id(_atid) or {}).get("category","") in _AC_CATS
            )
            if _ac_cur_action_count > 0:
                if st.button(f"✕ ล้าง\n({_ac_cur_action_count})", key=f"action_clr_{ci}",
                             use_container_width=True,
                             help=f"ล้าง solo action tags ของตัวละคร {ci+1}"):
                    _new_tags = [
                        t for t in _tags(ci)
                        if (db.get_tag_by_id(t) or {}).get("category","") not in _AC_CATS
                    ]
                    st.session_state[f"c{ci}_tags"] = _new_tags
                    _user_set = set(st.session_state.get(f"c{ci}_user_tags", set()))
                    st.session_state[f"c{ci}_user_tags"] = _user_set - (set(_tags(ci)) - set(_new_tags))
                    _sync()
                    st.toast(f"🧹 ล้าง solo action tags ตัวละคร {ci+1} แล้ว", icon="✅"); st.rerun()

    # ── Role-per-Character Selector (couple/group) ────────────────────
    if _ac_is_shared and len(st.session_state.get("sp_shared_action_tags",[])) > 0:
        _g_icons = {"female":"♀","male":"♂","futa":"⚧","other":"○","all":"🌐"}
        _ROLES = {
            "none":    ("—",  "ไม่ระบุ",    "#475569","rgba(51,65,85,.2)"),
            "active":  ("🔴","ผู้ทำ",       "#f87171","rgba(239,68,68,.15)"),
            "passive": ("🔵","ผู้รับ",      "#60a5fa","rgba(59,130,246,.15)"),
            "both":    ("🟡","ทั้งสองฝ่าย","#fbbf24","rgba(251,191,36,.12)"),
        }
        _ROLE_ORDER = ["none","active","passive","both"]

        st.markdown(
            '<div style="font-size:.65rem;color:#60a5fa;font-weight:700;'
            'margin:8px 0 4px;padding:3px 8px;border-left:2px solid #60a5fa44;">'
            '🎯 บทบาทของแต่ละตัวละคร '
            '<span style="color:#475569;font-weight:400;">(เสริม — ไม่บังคับ)</span>'
            '</div>',
            unsafe_allow_html=True,
        )

        _roles_now: dict[str,str] = dict(st.session_state.get("sp_char_roles") or {})
        _roles_new: dict[str,str] = {}

        for _ri in range(_ac_num):
            _rg = st.session_state.get(f"c{_ri}_gender","all")
            _rg_sym = _g_icons.get(_rg,"🌐")
            _is_main_r = (_ri == st.session_state.get("sp_main_char",0))
            _star_r    = "⭐ " if _is_main_r else ""
            _cur_role  = _roles_now.get(str(_ri),"none")
            _lbl_col, *_btn_cols = st.columns([2, 1, 1, 1, 1])
            with _lbl_col:
                st.markdown(
                    f'<div style="font-size:.65rem;color:#94a3b8;padding:6px 0;line-height:1;">'
                    f'{_star_r}Char {_ri+1} {_rg_sym}</div>',
                    unsafe_allow_html=True,
                )
            _selected_role = _cur_role
            for _btn_col, _role_key in zip(_btn_cols, _ROLE_ORDER):
                _icon, _label, _col, _bg = _ROLES[_role_key]
                _is_sel = (_cur_role == _role_key)
                with _btn_col:
                    if st.button(
                        f"{_icon} {_label}" if _role_key != "none" else "—",
                        key=f"role_{_ri}_{_role_key}",
                        use_container_width=True,
                        type="primary" if _is_sel else "secondary",
                        help=f"Char {_ri+1}: {_label}",
                    ):
                        _selected_role = _role_key
            _roles_new[str(_ri)] = _selected_role

        if _roles_new != _roles_now:
            st.session_state["sp_char_roles"] = _roles_new
            _act_list = [i for i, r in _roles_new.items() if r in ("active","both")]
            _pas_list = [i for i, r in _roles_new.items() if r in ("passive","both")]
            if _act_list and _pas_list and _act_list[0] != _pas_list[0]:
                st.session_state["sp_interaction_map"] = {
                    "source": int(_act_list[0]), "target": int(_pas_list[0])
                }
            else:
                st.session_state["sp_interaction_map"] = None
            st.rerun()

        _active_chars  = [i for i, r in _roles_new.items() if r in ("active","both")]
        _passive_chars = [i for i, r in _roles_new.items() if r in ("passive","both")]
        if _active_chars or _passive_chars:
            def _gender_anchor(idx: int) -> str:
                _GA = {"female":"1girl","male":"1boy","futa":"1futa"}
                return _GA.get(st.session_state.get(f"c{int(idx)}_gender","all"), "")
            _src_anchors = " + ".join(filter(None,[_gender_anchor(i) for i in _active_chars]))
            _tgt_anchors = " + ".join(filter(None,[_gender_anchor(i) for i in _passive_chars]))
            _preview = ""
            if _src_anchors and _tgt_anchors:  _preview = f"{_src_anchors} [action] with {_tgt_anchors}"
            elif _src_anchors:                  _preview = f"{_src_anchors} [action]"
            elif _tgt_anchors:                  _preview = f"[action] → {_tgt_anchors}"
            if _preview:
                st.markdown(
                    f'<div style="font-size:.6rem;color:#4ade80;padding:3px 8px;margin-top:2px;">'
                    f'✅ Output: <code style="color:#4ade80;background:rgba(74,222,128,.08);'
                    f'padding:1px 4px;border-radius:3px;">{_preview}</code></div>',
                    unsafe_allow_html=True,
                )

    # Clear roles when no shared actions or solo mode
    if not _ac_is_shared or not st.session_state.get("sp_shared_action_tags"):
        if st.session_state.get("sp_interaction_map") is not None:
            st.session_state["sp_interaction_map"] = None
        if st.session_state.get("sp_char_roles"):
            st.session_state["sp_char_roles"] = {}

    # Mode mismatch warning for action tags
    _mm_pool = (
        list(st.session_state.get("sp_shared_action_tags",[])) if _ac_is_shared else _tags(ci)
    )
    _mismatch_ids: list[str] = []
    _ac_mode_now_filt = _ac_mode_now
    for _mm_tid in _mm_pool:
        _mm_tag = db.get_tag_by_id(_mm_tid)
        if _mm_tag and _mm_tag.get("category","") in _AC_CATS:
            _mm_mode = _mm_tag.get("mode","solo")
            if _mm_mode not in (_ac_mode_now_filt,"all"):
                _mismatch_ids.append(_mm_tid)
    if _mismatch_ids:
        _mm_names = [(db.get_tag_by_id(t) or {}).get("ui",t) for t in _mismatch_ids[:4]]
        _mm_extra = f" +{len(_mismatch_ids)-4}" if len(_mismatch_ids) > 4 else ""
        _mm_col1, _mm_col2 = st.columns([5, 1])
        with _mm_col1:
            st.markdown(
                f'<div style="background:rgba(245,158,11,.07);border:1px solid rgba(245,158,11,.3);'
                f'border-left:3px solid #f59e0b;border-radius:6px;padding:5px 10px;'
                f'font-size:.67rem;color:#fcd34d;margin-bottom:4px;">'
                f'🟡 <b>Tags ไม่ตรงกับ mode {_ac_mode_now_filt.upper()}</b>: '
                f'{", ".join(_mm_names)}{_mm_extra}'
                f'<br><span style="color:#475569;font-size:.6rem;">'
                f'💡 เปลี่ยนจำนวนตัวละคร (➕/➖) เพื่อ unlock — หรือกด "ล้าง" เพื่อลบออก</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
        with _mm_col2:
            if st.button("🗑️ ล้าง", key=f"mm_clr_{ci}", use_container_width=True,
                         help="ลบ action tags ที่ไม่ตรงกับ mode ปัจจุบัน"):
                if _ac_is_shared:
                    st.session_state["sp_shared_action_tags"] = [
                        t for t in _mm_pool if t not in set(_mismatch_ids)
                    ]
                else:
                    st.session_state[f"c{ci}_tags"] = [
                        t for t in _tags(ci) if t not in set(_mismatch_ids)
                    ]
                _sync()
                st.toast(f"🧹 ลบ {len(_mismatch_ids)} tags ที่ไม่ตรง mode", icon="✅"); st.rerun()

from __future__ import annotations
# pages/tags/section_header.py
# col_info content: selected tag chips, draft/committed prompt notice,
# validation warnings, conflict warnings, mode-mismatch warnings
import streamlit as st
from core.tags_const import MODE_TAGS
from core.tags_page_config import SFW_HIDDEN_CATS
from core.tags_prompt import validate_prompt_config


def _mask(text: str, is_nsfw_context: bool) -> str:
    """Return masked text if privacy mode is on and context is NSFW."""
    if st.session_state.get("sp_privacy_mode", False) and is_nsfw_context:
        return "🔒 ···"
    return text


def render(ci: int, db) -> None:
    """Render col_info: chips + notices + validation + conflict + mismatch warnings."""
    privacy = st.session_state.get("sp_privacy_mode", False)
    ci_tags = list(st.session_state.get(f"c{ci}_tags", []))
    _mode_now = "group" if st.session_state.get("sp_num_chars", 1) >= 3 else (
        "couple" if st.session_state.get("sp_num_chars", 1) == 2 else "solo"
    )
    _cur_mode_rank = {"solo": 0, "couple": 1, "group": 2}.get(_mode_now, 0)

    # ── Selected tag chips ────────────────────────────────────────────
    if ci_tags:
        chips = ""
        for tid in ci_tags[:10]:
            tag = db.get_tag_by_id(tid)
            if tag:
                label = _mask(tag.get("ui", tid), tag.get("rating", "sfw") == "nsfw")
                chips += f"<span class='prompt-tag-chip'>✓ {label}</span>"
        if len(ci_tags) > 10:
            chips += f"<span class='prompt-tag-chip' style='opacity:.6'>+{len(ci_tags)-10}</span>"
        st.markdown(f"<div class='sel-bar'>{chips}</div>", unsafe_allow_html=True)
    else:
        st.markdown(
            "<div class='sel-bar'><span class='sel-bar-empty'>— ยังไม่ได้เลือก tag ใดเลย —</span></div>",
            unsafe_allow_html=True,
        )

    # ── Draft prompt notice ──────────────────────────────────────────
    _draft_now = st.session_state.get("_draft_positive_prompt", "")
    _committed_now = st.session_state.get("base_positive_prompt", "")
    if _draft_now and _draft_now != _committed_now:
        _draft_short = _draft_now[:80] + ("..." if len(_draft_now) > 80 else "")
        st.markdown(
            f'<div style="background:rgba(251,191,36,.07);border:1px solid rgba(251,191,36,.25);'
            f'border-left:3px solid #f59e0b;border-radius:6px;padding:4px 10px;margin-top:3px;'
            f'font-size:.67rem;color:#fcd34d;">'
            f'📝 Draft (ยังไม่ส่ง): <span style="color:#94a3b8;">{_draft_short}</span>'
            f'</div>', unsafe_allow_html=True
        )
        with st.expander("🔍 ดู Prompt แบบเต็ม"):
            st.code(_draft_now, language="markdown")
    elif _committed_now:
        _com_short = _committed_now[:60] + ("..." if len(_committed_now) > 60 else "")
        st.markdown(
            f'<div style="background:rgba(16,185,129,.07);border:1px solid rgba(16,185,129,.2);'
            f'border-left:3px solid #10b981;border-radius:6px;padding:4px 10px;margin-top:3px;'
            f'font-size:.67rem;color:#6ee7b7;">'
            f'✅ Prompt ที่ส่งแล้ว: <span style="color:#94a3b8;">{_com_short}</span>'
            f'</div>', unsafe_allow_html=True
        )
        with st.expander("🔍 ดู Prompt แบบเต็ม"):
            st.code(_committed_now, language="markdown")

    # ── Validation Warnings ──────────────────────────────────────────
    try:
        _vr = validate_prompt_config()
        for _ve in _vr.get("errors", []):
            st.markdown(
                f'<div style="background:rgba(239,68,68,.08);border:1px solid rgba(239,68,68,.3);'
                f'border-left:3px solid #ef4444;border-radius:6px;padding:4px 10px;margin-top:3px;'
                f'font-size:.67rem;color:#fca5a5;">{_ve}</div>',
                unsafe_allow_html=True,
            )
        for _vw in _vr.get("warnings", []):
            st.markdown(
                f'<div style="background:rgba(245,158,11,.06);border:1px solid rgba(245,158,11,.2);'
                f'border-left:3px solid #f59e0b;border-radius:6px;padding:4px 10px;margin-top:3px;'
                f'font-size:.67rem;color:#fcd34d;">{_vw}</div>',
                unsafe_allow_html=True,
            )
    except Exception:
        pass

    # ── Conflict warnings ────────────────────────────────────────────
    _cw = st.session_state.get("conflict_warnings", set())
    _cw_in_cur = [tid for tid in _cw if tid in set(ci_tags)]
    if _cw_in_cur:
        from core.tags_toggle import _get_conflict_map, _do_auto_fix_conflicts
        from core.tags_actions import _sync
        _cmap = _get_conflict_map()
        _GROUP_NAMES_TH: dict[str, str] = {
            "body_height": "ความสูง", "body_size_breast": "ขนาดหน้าอก",
            "body_size_butt": "ขนาดก้น", "body_shape_female": "รูปร่าง (หญิง)",
            "body_shape_male": "รูปร่าง (ชาย)", "body_shape_futa": "รูปร่าง (Futa)",
            "body_build": "ลักษณะร่างกาย", "hair_length": "ความยาวผม",
            "hair_color": "สีผม", "hair_style_form": "ทรงผม",
            "eye_color": "สีตา", "lighting_mood": "แสงสว่าง",
            "camera_composition": "มุมกล้อง", "camera_focus": "จุดโฟกัส",
            "sex_position": "ท่า", "sex_position_penetration": "ท่าร่วมรัก",
            "finish_stage": "Finish Stage", "clothing_state": "สถานะเสื้อผ้า",
            "clothing_nude_state": "ระดับเปลือย", "rating": "เรทติ้ง",
        }
        _conflict_groups_hit: dict[str, list[str]] = {}
        for tid in _cw_in_cur:
            g = _cmap.get(tid)
            if g:
                _conflict_groups_hit.setdefault(g, [])
                t = db.get_tag_by_id(tid)
                if t: _conflict_groups_hit[g].append(t.get("ui", tid))
        _warn_parts = []
        for g, names in _conflict_groups_hit.items():
            gname = _GROUP_NAMES_TH.get(g, g)
            _warn_parts.append(f"<b>{gname}</b>: {', '.join(names)}")

        _bc1, _bc2 = st.columns([5, 1])
        with _bc1:
            st.markdown(
                f'<div style="background:rgba(251,191,36,.08);border:1px solid rgba(251,191,36,.3);'
                f'border-left:3px solid #f59e0b;border-radius:6px;padding:5px 10px;font-size:.67rem;color:#fcd34d;">'
                f'⚠️ tag ขัดแย้งกัน — {" &nbsp;·&nbsp; ".join(_warn_parts)}'
                f'</div>', unsafe_allow_html=True
            )
        with _bc2:
            if st.button("🔧 แก้", key=f"auto_fix_{ci}", use_container_width=True,
                         type="primary",
                         help="ลบ tags ที่ขัดแย้ง อัตโนมัติ (เก็บตัวล่าสุดของแต่ละกลุ่ม)"):
                _n = _do_auto_fix_conflicts(ci)
                _sync()
                st.toast(f"🔧 แก้ conflict แล้ว — ลบ {_n} tags", icon="✅")
                st.rerun()

    # ── Mode-mismatch warnings ───────────────────────────────────────
    _MISMATCH_LABEL = {
        "solo":   ("👤 Solo",   "🔘", "#94a3b8"),
        "couple": ("👫 Couple", "🟦", "#60a5fa"),
        "group":  ("👥 Group",  "🟩", "#4ade80"),
    }
    _MODE_RANK = {"solo": 0, "couple": 1, "group": 2}
    _mm_higher: dict[str, list[str]] = {}
    _mm_lower:  dict[str, list[str]] = {}
    for _mm_tid in ci_tags:
        _mm_tag = db.get_tag_by_id(_mm_tid)
        if _mm_tag:
            _mm_mode = _mm_tag.get("mode", "solo")
            if _mm_mode in ("all", "any", _mode_now):
                continue
            _mm_rank = _MODE_RANK.get(_mm_mode, 0)
            if _mm_rank > _cur_mode_rank:
                _mm_higher.setdefault(_mm_mode, []).append(_mm_tag.get("ui", _mm_tid))
            else:
                _mm_lower.setdefault(_mm_mode, []).append(_mm_tag.get("ui", _mm_tid))

    if _mm_higher:
        _mm_parts = []
        for _mm_req_mode, _mm_names in _mm_higher.items():
            _mm_lbl, _mm_dot, _mm_col = _MISMATCH_LABEL.get(_mm_req_mode, (_mm_req_mode, "🟢", "#4ade80"))
            _mm_parts.append(
                f'<span style="color:{_mm_col};font-weight:700;">{_mm_dot} {_mm_lbl}</span>: '
                f'{", ".join(_mm_names[:4])}{"..." if len(_mm_names) > 4 else ""}'
            )
        _mm_how = "เพิ่มตัวละคร (➕) เพื่อเปลี่ยน mode" if _cur_mode_rank < 2 else ""
        st.markdown(
            f'<div style="background:rgba(59,130,246,.07);border:1px solid rgba(59,130,246,.3);'
            f'border-left:3px solid #3b82f6;border-radius:6px;padding:5px 10px;font-size:.67rem;'
            f'color:#93c5fd;margin-top:4px;">'
            f'🔵 <b>Tags ต้องการ mode สูงกว่า {_mode_now.upper()}</b> — '
            f'{" &nbsp;·&nbsp; ".join(_mm_parts)}'
            + (f'<br><span style="color:#475569;font-size:.6rem;">💡 {_mm_how}</span>' if _mm_how else '')
            + f'</div>', unsafe_allow_html=True
        )

    if _mm_lower:
        _mm_parts_low = []
        for _mm_req_mode, _mm_names in _mm_lower.items():
            _mm_lbl, _mm_dot, _mm_col = _MISMATCH_LABEL.get(_mm_req_mode, (_mm_req_mode, "🔘", "#94a3b8"))
            _mm_parts_low.append(
                f'<span style="color:{_mm_col};font-weight:700;">{_mm_dot} {_mm_lbl}-only</span>: '
                f'{", ".join(_mm_names[:4])}{"..." if len(_mm_names) > 4 else ""}'
            )
        st.markdown(
            f'<div style="background:rgba(148,163,184,.06);border:1px solid rgba(148,163,184,.25);'
            f'border-left:3px solid #94a3b8;border-radius:6px;padding:5px 10px;font-size:.67rem;'
            f'color:#94a3b8;margin-top:4px;">'
            f'⚠️ <b>Tags ต่อไปนี้ใช้ได้เฉพาะ mode ต่ำกว่า {_mode_now.upper()}</b> (อาจแสดงผลไม่ถูกต้อง) — '
            f'{" &nbsp;·&nbsp; ".join(_mm_parts_low)}'
            f'<br><span style="color:#475569;font-size:.6rem;">💡 ลบ tags เหล่านี้ หรือลดจำนวนตัวละครเพื่อ match mode</span>'
            f'</div>', unsafe_allow_html=True
        )

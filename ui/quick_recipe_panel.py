from __future__ import annotations
# ─────────────────────────────────────────────────────────────────────
# ⚡ Quick Recipe Panel — เลือกเพศ + เรท → โชว์สูตร → คลิกเดียวจบ
# ─────────────────────────────────────────────────────────────────────
import logging
_logger = logging.getLogger("ui.quick_recipe_panel")
import base64
from pathlib import Path
import streamlit as st
from typing import Callable

from core.quick_recipes import (
    get_all_presets, add_custom_recipe, delete_custom_recipe,
    update_custom_recipe, filter_presets, RATING_RANK, save_mode_override
)
from core.tags_actions import _sync
import core.persist as persist

_ROOT = Path(__file__).parents[1]

@st.cache_data(show_spinner=False)
def _load_preview_b64(rel_path: str) -> str | None:
    """โหลดรูป preview เป็น base64 — cached ไม่โหลดซ้ำ"""
    try:
        p = _ROOT / rel_path
        if p.exists():
            return base64.b64encode(p.read_bytes()).decode()
    except Exception:
        pass
    return None

# ── Typing alias ──────────────────────────────────────────────────────
SaveCharFn = Callable[[int, str, list[str]], None]
InitCharFn = Callable[[int], None]

# ── Color maps ────────────────────────────────────────────────────────
_RATING_COLOR = {"sfw": "#4ade80", "ecchi": "#fbbf24", "nsfw": "#f87171"}
_RATING_LABEL = {"sfw": "🌿 SFW", "ecchi": "🟡 Ecchi", "nsfw": "🔞 18+"}
_GENDER_ICON  = {"female": "♀️", "male": "♂️", "futa": "⚧", "couple": "👫", "group": "👥"}
_GENDER_COLOR = {"female": "#f472b6","male": "#60a5fa","futa": "#c084fc"}


def _header(text: str, sub: str = ""):
    st.markdown(
        f'<div style="font-size:.8rem;font-weight:800;color:#a5b4fc;margin-bottom:4px;">'
        f'{text}'
        f'<span style="font-size:.6rem;color:#64748b;font-weight:400;margin-left:8px;">{sub}</span>'
        f'</div>',
        unsafe_allow_html=True
    )


def _apply_preset(
    preset: dict,
    num_chars: int,
    save_char_fn: SaveCharFn,
    init_char_fn: InitCharFn,
):
    """Apply preset tags to session_state
    
    [BUG FIX v2.0]
    1. ต้อง set tag_source='style' ก่อน — ไม่งั้น _sync จะล้าง style_tags
    2. ต้อง commit style_tags ผ่าน c{ci}_style_tags เพื่อให้ _build_char_prompt เห็น
    3. ต้อง sync gender ทุก char ให้ตรงกับ preset chars definition
    """
    cdefs = preset["chars"]
    _preset_num = len(cdefs)

    # ประกาศ source=style ก่อน — ป้องกัน _sync ล้าง style_tags
    st.session_state["tag_source"] = "style"

    # ตั้ง num_chars ให้ตรง preset mode ก่อน apply
    mode_map = {"solo": 1, "couple": 2, "group": 3}
    wiz_mode = preset.get("mode", "any")
    if wiz_mode != "any":
        num_chars = mode_map.get(wiz_mode, num_chars)
        st.session_state["sp_num_chars"] = num_chars

    for ci in range(num_chars):
        init_char_fn(ci)
        cdef = cdefs[min(ci, _preset_num - 1)]

        # set gender ของแต่ละ char ให้ตรงกับ preset (ไม่ใช่ default female)
        char_gender = cdef["gender"]
        st.session_state[f"c{ci}_gender"] = char_gender

        # set rating ตาม preset สำหรับทุก char
        st.session_state[f"c{ci}_rating"] = preset["rating"]

        # save tags ผ่าน save_char_fn (→ wiz_tags pool)
        save_char_fn(ci, "char", cdef["tags"])
        st.session_state[f"c{ci}_char_done"] = True

    # commit wiz_tags → style_tags ทันที (แทนที่จะรอ _wiz_commit)
    # ดึง IDs จาก wiz_tags pool ของแต่ละ char แล้วเซ็ตลง c{ci}_style_tags
    for ci in range(num_chars):
        _pool = st.session_state.get(f"c{ci}_wiz_tags", {})
        _ids: list = []
        _seen_ids: set = set()
        for _step_ids in _pool.values():
            for _tid in _step_ids:
                if _tid not in _seen_ids:
                    _seen_ids.add(_tid)
                    _ids.append(_tid)
        st.session_state[f"c{ci}_style_tags"] = _ids
        st.session_state[f"c{ci}_tags"] = []  # ล้าง Tags Studio เพื่อไม่ให้ปน

    st.session_state["wiz_preset_id"] = preset["id"]
    st.session_state["qr_applied_preset"] = preset

    # ── scene_tags from preset (or clear previous scene_tags) ──────────────
    # quick_recipe_panel previously never touched sp_scene_tags, so old scene
    # tags from a prior OneClick/preset could leak into the new apply.
    _scene_list = preset.get("scene_tags", [])
    if _scene_list:
        st.session_state["sp_scene_tags"]  = [f"raw:{', '.join(_scene_list)}"]
    else:
        st.session_state["sp_scene_tags"]  = []
    st.session_state["_wiz_scene_ids"] = st.session_state["sp_scene_tags"]

    # sync rating + wizard state
    st.session_state["c0_rating"] = preset["rating"]
    _gsel = dict(st.session_state.get("wiz_global_sel", {}))
    _gsel["0"] = preset["rating"]
    _mode_key = {"solo": "solo", "couple": "couple", "group": "group"}.get(wiz_mode)
    if _mode_key:
        _gsel["1"] = _mode_key
    st.session_state["wiz_global_sel"] = _gsel

    # sync sp_active_char = 0 และ solo_gender ตาม char 0 gender
    st.session_state["sp_active_char"] = 0
    _c0_gender = st.session_state.get("c0_gender", "all")
    if _c0_gender not in ("all", "other"):
        st.session_state["solo_gender"] = _c0_gender

    # jump to step 3 (summary)
    st.session_state["wiz_step"] = 3


def _apply_and_go(
    preset: dict,
    num_chars: int,
    save_char_fn: SaveCharFn,
    init_char_fn: InitCharFn,
) -> None:
    """Apply preset แล้ว switch → Home.py ทันที (OneClick mode)

    เหมือน _apply_preset() แต่เพิ่ม flags สำหรับ auto-generate:
      - seed = -1         → random ใหม่ทุกครั้ง
      - sp_auto_send = True → Home.py สั่ง generate อัตโนมัติ
      - _oc_skip_cache = True → ข้าม smart cache ได้รูปใหม่เสมอ
      - _oc_forced_rating → บังคับ rating ให้ตรงกับ preset
    """
    # apply tags เหมือนเดิม (reuses all the FIX logic in _apply_preset)
    _apply_preset(preset, num_chars, save_char_fn, init_char_fn)

    # ── instant-generate flags ────────────────────────────────────────
    s = st.session_state
    s["seed"]           = -1
    s["sp_auto_send"]   = True
    s["_oc_skip_cache"] = True

    _RATING_MAP = {
        "nsfw":  "__RATING:explicit__",
        "ecchi": "__RATING:questionable__",
        "sfw":   "__RATING:safe__",
    }
    s["_oc_forced_rating"] = _RATING_MAP.get(preset.get("rating", "sfw"), "__RATING:safe__")

    if preset.get("rating") == "nsfw":
        s["sp_quality"] = "pony_nsfw"
    elif preset.get("rating") == "ecchi":
        s["sp_quality"] = "pony_xl"

    # ── final sync + persist ──────────────────────────────────────────
    try:
        _sync()
    except Exception as e:
        st.error(f"❌ sync error: {e}")
        return
    try:
        persist.save_tags_state()
    except Exception:
        _logger.debug(f"suppressed exception", exc_info=True)

    # ── ตรวจว่ากำลัง generate อยู่ไหม — ถ้าใช่ block ไม่ให้ยิงซ้ำ ────────
    if st.session_state.get("is_processing"):
        st.warning(
            "⏳ กำลังสร้างรูปอยู่ — กรุณารอให้เสร็จก่อน\n\n"
            "กด **🏠 Home** เพื่อดูความคืบหน้า หรือกด 🚫 ยกเลิก แล้วค่อยเลือกสูตรใหม่",
            icon="⚠️",
        )
        return

    st.switch_page("Home.py")


def _render_preset_card(
    p: dict,
    is_selected: bool,
    num_chars: int,
    save_char_fn: SaveCharFn,
    init_char_fn: InitCharFn,
    allow_delete: bool = False,
):
    pbg  = "rgba(167,139,250,.22)" if is_selected else "rgba(30,41,59,.5)"
    pbd  = "#a78bfa"               if is_selected else "rgba(71,85,105,.35)"
    rc   = _RATING_COLOR.get(p["rating"], "#94a3b8")
    rlbl = _RATING_LABEL.get(p["rating"], "")
    custom_badge = (
        '<span style="font-size:.45rem;background:rgba(250,204,21,.18);'
        'color:#facc15;border-radius:4px;padding:1px 4px;margin-left:4px;">✦ custom</span>'
        if p.get("custom") else ""
    )

    # ── Preview image (icon style) ───────────────────────────────────
    _b64 = None
    if p.get("preview_img"):
        _b64 = _load_preview_b64(p["preview_img"])

    if _b64:
        # มีรูป → วงกลม icon + emoji badge มุมขวาล่าง
        _icon_html = (
            f'<div style="position:relative;width:72px;height:72px;margin:0 auto 6px;">'
            f'<div style="width:72px;height:72px;border-radius:50%;overflow:hidden;'
            f'border:2px solid {pbd};box-shadow:0 0 0 3px rgba(167,139,250,.15);">'
            f'<img src="data:image/jpeg;base64,{_b64}" '
            f'style="width:100%;height:100%;object-fit:cover;display:block;" /></div>'
            f'<div style="position:absolute;bottom:-2px;right:-2px;'
            f'font-size:.9rem;line-height:1;background:#1e293b;'
            f'border-radius:50%;padding:2px;">{p["emoji"]}</div>'
            f'</div>'
        )
    else:
        # ไม่มีรูป → emoji ใหญ่ตรงกลาง
        _icon_html = (
            f'<div style="font-size:2rem;text-align:center;margin-bottom:4px;'
            f'filter:drop-shadow(0 0 6px rgba(167,139,250,.4));">{p["emoji"]}</div>'
        )

    st.markdown(
        f'<div style="padding:10px 8px 6px;border-radius:10px;'
        f'background:{pbg};border:2px solid {pbd};margin-bottom:6px;text-align:center;">'
        f'{_icon_html}'
        f'<div style="font-size:.8rem;font-weight:800;color:#e2e8f0;">{p["label"]}{custom_badge}</div>'
        f'<div style="font-size:.58rem;color:#64748b;margin-top:2px;">{p["desc"]}</div>'
        f'<div style="font-size:.52rem;color:{rc};margin-top:3px;">{rlbl}</div>'
        f'</div>',
        unsafe_allow_html=True
    )
    btn_lbl  = "✅ เลือกอยู่" if is_selected else "⚡ สร้างทันที"
    btn_type = "primary"

    # ── Dual action buttons ───────────────────────────────────────────
    # ⚡ สร้างทันที  → apply + switch Home.py (OneClick mode)
    # ⚙️ ตั้งค่าก่อน → apply + ไปหน้าสรุป step 3 (เดิม)
    _bc = st.columns([3, 2])
    with _bc[0]:
        if st.button(btn_lbl, key=f"qr_go_{p['id']}", use_container_width=True, type="primary"):
            _apply_and_go(p, num_chars, save_char_fn, init_char_fn)
    with _bc[1]:
        if st.button("⚙️ ดูก่อน", key=f"qr_ps_{p['id']}", use_container_width=True, type="secondary",
                     help="Apply สูตร แล้วไปหน้าสรุป — ปรับแก้ก่อนสร้างรูปได้"):
            _apply_preset(p, num_chars, save_char_fn, init_char_fn)
            try:
                persist.save_tags_state()
            except Exception:
                _logger.debug(f"suppressed exception", exc_info=True)
            st.rerun()

    if allow_delete:
        _is_custom = p.get("custom", False)
        if _is_custom:
            _del_col, _edit_col = st.columns(2)
            with _del_col:
                if st.button("🗑 ลบ", key=f"qr_del_{p['id']}", use_container_width=True):
                    delete_custom_recipe(p["id"])
                    st.rerun()
            with _edit_col:
                if st.button("✏️ แก้ไข", key=f"qr_edit_{p['id']}", use_container_width=True):
                    st.session_state["qr_edit_id"] = p["id"]
                    st.rerun()
        else:
            # built-in: แสดงเฉพาะปุ่มแก้ไข (จะบันทึกเป็น custom override)
            if st.button("✏️ แก้ไข", key=f"qr_edit_{p['id']}", use_container_width=True):
                st.session_state["qr_edit_id"] = p["id"]
                st.rerun()

    # ── ย้ายกลุ่ม ─────────────────────────────────────────────────────
    _cur_mode = p.get("mode", "solo")
    _mode_opts = ["solo", "couple", "group"]
    _mode_labels = {"solo": "👤 Solo", "couple": "👫 Couple", "group": "👥 Group"}
    _new_mode = st.selectbox(
        "กลุ่ม",
        _mode_opts,
        index=_mode_opts.index(_cur_mode) if _cur_mode in _mode_opts else 0,
        format_func=lambda x: _mode_labels[x],
        key=f"qr_mv_{p['id']}",
        label_visibility="collapsed",
    )
    if _new_mode != _cur_mode:
        save_mode_override(p["id"], _new_mode)
        st.rerun()


def _render_edit_recipe_form(p: dict):
    """Form แก้ไข custom recipe — pre-filled ด้วยข้อมูลเดิม"""
    _pid = p["id"]
    st.markdown(
        f'<div style="font-size:.65rem;color:#94a3b8;margin-bottom:8px;">'
        f'แก้ไขสูตร ID: <code>{_pid}</code> — ID ไม่สามารถเปลี่ยนได้</div>',
        unsafe_allow_html=True,
    )

    # ── ดึง chars เดิมเป็น text ─────────────────────────────────────
    def _chars_to_text(chars: list[dict], idx: int) -> str:
        if idx < len(chars):
            return ", ".join(chars[idx].get("tags", []))
        return ""

    _chars_old: list[dict] = p.get("chars", [])

    col1, col2 = st.columns(2)
    with col1:
        e_label  = st.text_input("ชื่อสูตร", value=p.get("label", ""), key=f"qre_label_{_pid}")
        e_emoji  = st.text_input("Emoji",    value=p.get("emoji", "⭐"), key=f"qre_emoji_{_pid}")
        e_cat    = st.text_input("Category tab", value=p.get("cat", "🌟 สูตรพิเศษ"), key=f"qre_cat_{_pid}")
    with col2:
        _gender_opts = ["female", "male", "futa", "couple", "group", "any"]
        _cur_gender  = p.get("gender", "female")
        e_gender = st.selectbox(
            "เพศ", _gender_opts,
            index=_gender_opts.index(_cur_gender) if _cur_gender in _gender_opts else 0,
            key=f"qre_gender_{_pid}",
        )
        _rating_cur = st.session_state.get("sp_global_rating", p.get("rating", "sfw"))
        _rr_label   = {"sfw": "🟢 SFW", "ecchi": "🟡 Ecchi", "nsfw": "🔴 18+"}.get(_rating_cur, _rating_cur)
        st.caption(f"🔞 Rating: **{_rr_label}** *(ตั้งค่าที่หน้า Settings)*")
        _mode_opts = ["any", "solo", "couple", "group"]
        _cur_mode  = p.get("mode", "solo")
        e_mode = st.selectbox(
            "Mode", _mode_opts,
            index=_mode_opts.index(_cur_mode) if _cur_mode in _mode_opts else 0,
            key=f"qre_mode_{_pid}",
        )
        e_desc = st.text_input("คำอธิบาย", value=p.get("desc", ""), key=f"qre_desc_{_pid}")

    st.markdown('<div style="font-size:.65rem;color:#a5b4fc;font-weight:700;margin-top:6px;">Tags (คั่นด้วย comma)</div>', unsafe_allow_html=True)
    e_char1 = st.text_area("ตัวละครที่ 1 tags", value=_chars_to_text(_chars_old, 0), key=f"qre_c1_{_pid}", height=60)
    e_char2 = st.text_area("ตัวละครที่ 2 tags (ถ้ามี)", value=_chars_to_text(_chars_old, 1), key=f"qre_c2_{_pid}", height=60)
    e_char3 = st.text_area("ตัวละครที่ 3 tags (ถ้ามี)", value=_chars_to_text(_chars_old, 2), key=f"qre_c3_{_pid}", height=60)

    # ── Preview image ─────────────────────────────────────────────────
    st.markdown('<div style="font-size:.65rem;color:#a5b4fc;font-weight:700;margin-top:6px;">🖼️ รูป Preview</div>', unsafe_allow_html=True)
    _cur_img = p.get("preview_img")
    if _cur_img:
        _b64 = _load_preview_b64(_cur_img)
        if _b64:
            st.image(f"data:image/jpeg;base64,{_b64}", width=150, caption="รูปปัจจุบัน")
    e_img = st.file_uploader(
        "อัปโหลดรูปใหม่ (ไม่บังคับ — ถ้าไม่เลือกจะใช้รูปเดิม)",
        type=["jpg", "jpeg", "png", "webp"],
        key=f"qre_img_{_pid}",
        label_visibility="collapsed",
    )
    if e_img:
        st.image(e_img, width=150, caption="รูปใหม่ที่จะใช้")

    # ── Action buttons ────────────────────────────────────────────────
    _bcol1, _bcol2 = st.columns(2)
    with _bcol1:
        if st.button("💾 บันทึกการแก้ไข", key=f"qre_save_{_pid}", type="primary", use_container_width=True):
            _errs = []
            if not e_label.strip():  _errs.append("ต้องใส่ชื่อสูตร")
            if not e_char1.strip():  _errs.append("ต้องใส่ tags ตัวละครที่ 1")
            if _errs:
                st.error(" · ".join(_errs))
            else:
                def _parse_tags(raw: str, gender: str) -> dict:
                    tgs = [t.strip() for t in raw.split(",") if t.strip()]
                    return {"gender": gender, "tags": tgs}

                _g1 = {"female": "female", "male": "male", "futa": "futa",
                        "couple": "female", "group": "female", "any": "female"}.get(e_gender, "female")
                _g2 = {"couple": "male", "group": "female"}.get(e_gender, _g1)
                _new_chars = []
                if e_char1.strip(): _new_chars.append(_parse_tags(e_char1, _g1))
                if e_char2.strip(): _new_chars.append(_parse_tags(e_char2, _g2))
                if e_char3.strip(): _new_chars.append(_parse_tags(e_char3, _g2))

                # ── บันทึกรูปใหม่ถ้ามี upload ──────────────────────
                _new_preview = _cur_img  # ค่าเดิม
                if e_img:
                    try:
                        _img_dir = _ROOT / "data" / "assets" / "previews" / "custom"
                        _img_dir.mkdir(parents=True, exist_ok=True)
                        _ext      = Path(e_img.name).suffix.lower() or ".jpeg"
                        _img_file = _img_dir / f"{_pid}{_ext}"
                        _img_file.write_bytes(e_img.getvalue())
                        _new_preview = f"data/assets/previews/custom/{_pid}{_ext}"
                        # clear cache เพื่อให้รูปใหม่แสดงทันที
                        _load_preview_b64.clear()
                    except Exception as ex:
                        st.warning(f"⚠️ บันทึกรูปไม่สำเร็จ: {ex}")

                _updates = {
                    "label":   e_label.strip(),
                    "emoji":   e_emoji.strip() or "⭐",
                    "cat":     e_cat.strip() or "🌟 สูตรพิเศษ",
                    "gender":  e_gender,
                    "rating":  _rating_cur,
                    "mode":    e_mode,
                    "desc":    e_desc.strip(),
                    "chars":   _new_chars,
                }
                if _new_preview:
                    _updates["preview_img"] = _new_preview

                ok = False
                if p.get("custom"):
                    # custom อยู่แล้ว → update ตรงๆ
                    ok = update_custom_recipe(_pid, _updates)
                else:
                    # built-in → สร้าง custom override (id เดิม → custom ชนะใน get_all_presets)
                    _updates["id"] = _pid
                    ok = add_custom_recipe(_updates)
                if ok:
                    st.success(f"✅ แก้ไขสูตร '{e_label}' สำเร็จ!")
                    st.session_state["qr_edit_id"] = None
                    st.rerun()
                else:
                    st.error("❌ แก้ไขไม่สำเร็จ")

    # ← กลับ button อยู่ที่ header bar แล้ว (render_quick_recipe_panel)


def render_quick_recipe_panel(
    save_char_fn: SaveCharFn,
    init_char_fn: InitCharFn,
):
    """
    Main entry point — วาง Quick Recipe panel เต็มรูปแบบ
    ต้องเรียกใช้จาก pages/03_Style.py ตอน wiz_step == 0 (mode = quick)
    """
    # ── Session state defaults ─────────────────────────────────────────
    for k, v in {
        "qr_show_add": False,
        "qr_applied_preset": None,
        "qr_edit_id": None,
    }.items():
        if k not in st.session_state:
            st.session_state[k] = v

    # ── Load presets ───────────────────────────────────────────────────
    all_presets = get_all_presets()

    # ══════════════════════════════════════════════════════════════════
    # MODE: กำลังแก้ไขสูตร → แสดง form เต็มหน้า ไม่แสดง card grid
    # ══════════════════════════════════════════════════════════════════
    _edit_id = st.session_state.get("qr_edit_id")
    if _edit_id:
        _edit_target = next((p for p in all_presets if p.get("id") == _edit_id), None)
        if _edit_target:
            # Header bar แสดง breadcrumb + ปุ่มกลับ
            _bc1, _bc2 = st.columns([5, 1])
            with _bc1:
                _badge = (
                    "&nbsp;<span style='font-size:.55rem;background:rgba(250,204,21,.18);"
                    "color:#facc15;border-radius:4px;padding:1px 5px;'>✦ custom</span>"
                    if _edit_target.get("custom") else
                    "&nbsp;<span style='font-size:.55rem;background:rgba(148,163,184,.12);"
                    "color:#94a3b8;border-radius:4px;padding:1px 5px;'>built-in</span>"
                )
                _header_html = (
                    f'<div style="font-size:.8rem;font-weight:800;color:#a5b4fc;padding:4px 0;">'
                    f'✏️ แก้ไขสูตร: {_edit_target["emoji"]} {_edit_target["label"]}'
                    f'{_badge}</div>'
                )
                st.markdown(_header_html, unsafe_allow_html=True)
            with _bc2:
                if st.button("← กลับ", key="qr_edit_back", use_container_width=True):
                    st.session_state["qr_edit_id"] = None
                    st.rerun()
            st.divider()
            _render_edit_recipe_form(_edit_target)
            return   # ← ออกจาก function ทันที ไม่แสดง card grid
        else:
            # id ไม่พบ → clear แล้ว render ปกติ
            st.session_state["qr_edit_id"] = None

    # ══════════════════════════════════════════════════════════════════
    # MODE: ปกติ — แสดง card grid
    # ══════════════════════════════════════════════════════════════════
    _sel_pid = st.session_state.get("wiz_preset_id")
    _n_total = len(all_presets)

    _header(
        f"⚡ สูตรสำเร็จ ({_n_total} สูตร)",
        "⚡ สร้างทันที = generate เลย · ⚙️ ดูก่อน = ไปหน้าสรุปก่อน"
    )

    # ── จัดกลุ่มตาม mode ──────────────────────────────────────────────
    def _effective_mode(p: dict) -> str:
        m = p.get("mode", "solo")
        g = p.get("gender", "any")
        if m in ("couple",):       return "couple"
        if m in ("group",):        return "group"
        if g in ("couple",):       return "couple"
        if g in ("group",):        return "group"
        return "solo"

    _TAB_DEFS = [
        ("solo",   "👤 Solo"),
        ("couple", "👫 Couple"),
        ("group",  "👥 Group"),
    ]

    _grouped = {k: [
        p for p in all_presets
        if _effective_mode(p) == k
        # กรอง preset ที่ rating เกิน sp_global_rating ออก ไม่แสดงในกริด
        and RATING_RANK.get(p.get("rating", "sfw"), 0) <= RATING_RANK.get(
            st.session_state.get("sp_global_rating", "sfw"), 0
        )
    ] for k, _ in _TAB_DEFS}
    _tab_labels = [f"{lbl} ({len(_grouped[k])})" for k, lbl in _TAB_DEFS]
    _tabs = st.tabs(_tab_labels)

    for ti, (mode_key, _) in enumerate(_TAB_DEFS):
        _mode_presets = _grouped[mode_key]
        with _tabs[ti]:
            if not _mode_presets:
                st.markdown('<div style="color:#64748b;font-size:.7rem;padding:12px;">ยังไม่มีสูตรในกลุ่มนี้</div>', unsafe_allow_html=True)
                continue
            cols = st.columns(3)
            for pi, p in enumerate(_mode_presets):
                _num_chars = {"couple": 2, "group": 3}.get(mode_key, 1)
                with cols[pi % 3]:
                    _render_preset_card(
                        p,
                        is_selected=(p["id"] == _sel_pid),
                        num_chars=_num_chars,
                        save_char_fn=save_char_fn,
                        init_char_fn=init_char_fn,
                        allow_delete=True,
                    )

    # ── Applied preview ────────────────────────────────────────────────
    _applied = st.session_state.get("qr_applied_preset")
    if _applied:
        _rc = _RATING_COLOR.get(_applied["rating"], "#94a3b8")
        st.markdown('<div style="height:6px;"></div>', unsafe_allow_html=True)
        st.markdown(
            f'<div style="padding:10px 12px;border-radius:10px;'
            f'background:rgba(74,222,128,.08);border:1px solid rgba(74,222,128,.3);">'
            f'<div style="font-size:.7rem;font-weight:800;color:#4ade80;">✅ ใช้สูตรแล้ว — ไปสรุปได้เลย</div>'
            f'<div style="font-size:.65rem;color:#94a3b8;margin-top:3px;">'
            f'{_applied["emoji"]} {_applied["label"]} · <span style="color:{_rc};">'
            f'{_RATING_LABEL.get(_applied["rating"],"")} </span>'
            f'</div></div>',
            unsafe_allow_html=True
        )

    # ── Add custom recipe UI ───────────────────────────────────────────
    st.markdown('<div style="height:10px;"></div>', unsafe_allow_html=True)
    with st.expander("➕ เพิ่มสูตร Custom", expanded=st.session_state.get("qr_show_add", False)):
        _render_add_recipe_form()


def _render_add_recipe_form():
    """Form เพิ่ม custom recipe"""
    st.markdown(
        '<div style="font-size:.65rem;color:#94a3b8;margin-bottom:8px;">'
        'สูตรที่เพิ่มจะบันทึกใน <code>data/system/quick_recipes_custom.json</code></div>',
        unsafe_allow_html=True
    )
    col1, col2 = st.columns(2)
    with col1:
        r_id    = st.text_input("ID (unique)", key="qra_id", placeholder="my_recipe_01")
        r_label = st.text_input("ชื่อสูตร", key="qra_label", placeholder="สูตรของฉัน")
        r_emoji = st.text_input("Emoji", key="qra_emoji", value="⭐")
        r_cat   = st.text_input("Category tab", key="qra_cat", value="🌟 สูตรพิเศษ")
    with col2:
        r_gender = st.selectbox("เพศ", ["female","male","futa","couple","group","any"], key="qra_gender")
        # ── Rating: อ่านจากหน้า Settings (sp_global_rating) ──────────
        r_rating = st.session_state.get("sp_global_rating", "sfw")
        _rr_label = {"sfw": "🟢 SFW", "ecchi": "🟡 Ecchi", "nsfw": "🔴 18+"}.get(r_rating, r_rating)
        st.caption(f"🔞 Rating: **{_rr_label}** *(ตั้งค่าที่หน้า Settings)*")
        r_mode   = st.selectbox("Mode", ["any","solo","couple","group"], key="qra_mode")
        r_desc   = st.text_input("คำอธิบาย", key="qra_desc", placeholder="สั้น ๆ")

    st.markdown('<div style="font-size:.65rem;color:#a5b4fc;font-weight:700;margin-top:6px;">Tags (1 บรรทัด = 1 ตัวละคร, คั่นด้วย comma)</div>', unsafe_allow_html=True)
    r_char1 = st.text_area("ตัวละครที่ 1 tags", key="qra_c1", height=60,
                            placeholder="cute face, slim, beautiful, sweet smile")
    r_char2 = st.text_area("ตัวละครที่ 2 tags (ถ้ามี)", key="qra_c2", height=60,
                            placeholder="handsome face, tall, elegant")
    r_char3 = st.text_area("ตัวละครที่ 3 tags (ถ้ามี)", key="qra_c3", height=60)

    # ── Preview image uploader ────────────────────────────────────────
    st.markdown('<div style="font-size:.65rem;color:#a5b4fc;font-weight:700;margin-top:6px;">🖼️ รูป Preview (ไม่บังคับ)</div>', unsafe_allow_html=True)
    r_img = st.file_uploader("เลือกรูปจากคอมพิวเตอร์", type=["jpg","jpeg","png","webp"],
                              key="qra_img", label_visibility="collapsed")
    if r_img:
        st.image(r_img, width=180)

    if st.button("💾 บันทึกสูตร Custom", key="qra_save", type="primary", use_container_width=True):
        _errs = []
        if not r_id.strip():    _errs.append("ต้องใส่ ID")
        if not r_label.strip(): _errs.append("ต้องใส่ชื่อสูตร")
        if not r_char1.strip(): _errs.append("ต้องใส่ tags ตัวละครที่ 1 อย่างน้อย")
        if _errs:
            st.error(" · ".join(_errs))
        else:
            def _parse_tags(raw: str, gender: str) -> dict:
                tgs = [t.strip() for t in raw.split(",") if t.strip()]
                return {"gender": gender, "tags": tgs}

            _chars = []
            _g1 = {"female":"female","male":"male","futa":"futa","couple":"female","group":"female","any":"female"}.get(r_gender,"female")
            _g2 = {"couple":"male","group":"female"}.get(r_gender, _g1)
            if r_char1.strip(): _chars.append(_parse_tags(r_char1, _g1))
            if r_char2.strip(): _chars.append(_parse_tags(r_char2, _g2))
            if r_char3.strip(): _chars.append(_parse_tags(r_char3, _g2))

            # ── บันทึกรูป preview ──────────────────────────────────────
            _preview_path = None
            if r_img:
                try:
                    _img_dir = _ROOT / "data" / "assets" / "previews" / "custom"
                    _img_dir.mkdir(parents=True, exist_ok=True)
                    _ext = Path(r_img.name).suffix.lower() or ".jpeg"
                    _img_file = _img_dir / f"{r_id.strip()}{_ext}"
                    _img_file.write_bytes(r_img.getvalue())
                    _preview_path = f"data/assets/previews/custom/{r_id.strip()}{_ext}"
                except Exception as e:
                    st.warning(f"⚠️ บันทึกรูปไม่สำเร็จ: {e}")

            recipe = {
                "id":     r_id.strip(),
                "cat":    r_cat.strip() or "🌟 สูตรพิเศษ",
                "gender": r_gender,
                "rating": r_rating,
                "mode":   r_mode,
                "emoji":  r_emoji.strip() or "⭐",
                "label":  r_label.strip(),
                "desc":   r_desc.strip(),
                "chars":  _chars,
            }
            if _preview_path:
                recipe["preview_img"] = _preview_path

            ok = add_custom_recipe(recipe)
            if ok:
                st.success(f"✅ บันทึกสูตร '{r_label}' สำเร็จ!")
                st.session_state["qr_show_add"] = False
                st.rerun()
            else:
                st.error("❌ บันทึกไม่สำเร็จ — ตรวจสอบ ID ซ้ำหรือไม่")
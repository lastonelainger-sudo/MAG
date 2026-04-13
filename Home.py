# Home.py — AI Studio Entry Point  v15.0
import sys, os, json, random, time, hashlib, base64
from pathlib import Path

if sys.platform == "win32":
    try: sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass  # stdout/stderr reconfigure not critical on non-Windows

_APP_ROOT = Path(__file__).parent
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))

import streamlit as st
from core.session_manager import SessionManager
from ui.menu import render_sidebar
from ui.widgets import section_expander
from core.theme import inject_styles, inject_theme_variables, get_theme_manager
from core.comfy_client import ComfyClient
from core.workflow import WorkflowBuilder
from core.history import HistoryDatabase
from core.tags_const import get_mode_base_tags
from core.tags_random import _random_tags_subset, RandomLayers
import core.persist as persist
from core.logger import logger
from core.persist import count_prompt_tokens as _count_prompt_tokens

def _resolve_lora_name(raw: str) -> str:
    """
    แปลงชื่อ LoRA ที่เก็บใน session_state ให้ตรงกับที่ ComfyUI รู้จัก
    โดย match stem (ชื่อไฟล์ไม่มี extension) กับ list จาก /object_info

    ตัวอย่าง:
      "[pony]ken-1.safetensors"  →  "1_Character/[pony]ken-1.safetensors"
      "1_Character/[pony]ken-1.safetensors"  →  คืนค่าตรงถ้า match แล้ว
    """
    if not raw or raw in ("None", ""):
        return raw
    try:
        from core.settings_model import _get_loras
        comfy_list = _get_loras()
        if not comfy_list:
            return raw  # ComfyUI offline — คืนค่าเดิม
        # สร้าง lookup: stem → full comfy name
        from pathlib import Path as _Path
        stem_map = {_Path(_cn.replace("\\", "/")).stem: _cn for _cn in comfy_list}
        # stem ของ raw value
        raw_stem = _Path(raw.replace("\\", "/")).stem
        if raw_stem in stem_map:
            return stem_map[raw_stem]   # ✔ found — ใช้ชื่อที่ ComfyUI รู้จัก
        # ลอง exact match ก่อน fallback
        if raw in comfy_list:
            return raw
    except Exception as e:
        logger.debug(f"[Home] _resolve_lora_name error: {e}")
    return raw  # fallback คืนค่าเดิม
# ── Page config ────────────────────────────────────────────────────────
st.set_page_config(page_title="AI Studio", page_icon="🎨", layout="wide",
                   initial_sidebar_state="expanded")

SessionManager.init_state()

# ── Settings file path ─────────────────────────────────────────────────
_WS = Path.home() / "Documents" / "AI_Studio_Workspace"
SETTINGS_FILE = (_WS / "user_settings.json") if _WS.exists() else (Path(__file__).parent / "data" / "user_settings.json")

# ── Removed redundant inline session init — SessionManager.init_state()
# ครอบคลุม is_processing, processing_step, _gen_prompt_id, seed, input_mode,
# last_input_mode แล้วทั้งหมด (ดู core/session_manager.py SessionManager.DEFAULTS)

# ═══════════════════════════════════════════════════════════════════════
# PROMPT ENGINE — ใช้ core/prompt_engine.py
# ═══════════════════════════════════════════════════════════════════════
from core.prompt_engine import build_prompt as _engine_build_prompt


def _build_break_prompt(pos_text, neg_text, pony_mode, current_rating, enhanced):
    # Kept for backward compat — delegates to prompt_engine
    import streamlit as _st
    _st.session_state["_prompt_is_break"] = True
    _st.session_state["base_positive_prompt"] = pos_text
    result = _engine_build_prompt(pos_text, neg_text, pony_mode)
    return result.positive, result.negative, result.warnings


def build_prompt(pos_text: str, neg_text: str, pony_mode: bool):
    """Thin wrapper → core/prompt_engine.py — returns (pos_str, neg_str, warnings)"""
    result = _engine_build_prompt(pos_text, neg_text, pony_mode)
    return result.positive, result.negative, result.warnings


# ═══════════════════════════════════════════════════════════════════════
def _hash_settings(s, pos, neg):
    # รวม seed + width + height ป้องกัน false-positive cache hit
    # (seed ต่างกัน = รูปต่างกัน แม้ prompt เดิม)
    key = (
        f"{pos}|{neg}"
        f"|{s.get('model_name')}|{s.get('steps')}|{s.get('cfg')}"
        f"|{s.get('seed')}|{s.get('width')}|{s.get('height')}"
        f"|{s.get('sampler_name')}|{s.get('scheduler')}"
    )
    return hashlib.sha256(key.encode()).hexdigest()[:16]

def _add_history(files, hash_, data):
    hist = st.session_state.setdefault("generation_history", [])
    hist.insert(0, {"files": files, "hash": hash_, "thumbnail": files[0] if files else None, "full_data": data, "id": data.get("id")})
    st.session_state["generation_history"] = hist[:20]

def _restore(data, randomize):
    for k in ["positive_prompt","negative_prompt","steps","cfg","width","height","sampler","scheduler"]:
        sk = "base_positive_prompt" if k == "positive_prompt" else "base_negative_prompt" if k == "negative_prompt" else k
        st.session_state[sk] = data.get(k, st.session_state.get(sk))
    st.session_state["selected_model"] = data.get("model", "")
    st.session_state["seed"] = random.randint(1, 9007199254740991) if randomize else data.get("seed", -1)
    st.toast("♻️ Restored!" if not randomize else "🎲 Restored + New Seed!")

# ═══════════════════════════════════════════════════════════════════════
# INIT
# ═══════════════════════════════════════════════════════════════════════
# persist.load() ถูกเรียกแล้วใน SessionManager.init_state() ด้านบน — ไม่ต้องเรียกซ้ำ

# restore saved state
if not st.session_state.pop("_just_cleared", False):
    for saved, live in [("_saved_pos_prompt","base_positive_prompt"),
                        ("_saved_neg_prompt","base_negative_prompt"),
                        ("_saved_tags","selected_tags_enhanced"),
                        ("_saved_recipe","recipe_prompt")]:
        if not st.session_state.get(live) and st.session_state.get(saved):
            st.session_state[live] = st.session_state[saved]

history_db = HistoryDatabase()

def _delete(record_id, idx):
    """ลบ history record — ต้องอยู่หลัง history_db init"""
    if record_id:
        try: history_db.delete_generation(record_id)
        except Exception as e: logger.warning(f"[_delete] DB delete failed for {record_id}: {e}")
    hist = st.session_state.get("generation_history", [])
    if idx < len(hist): del hist[idx]
    st.toast("🗑️ ลบแล้ว")

if not st.session_state.get("generation_history"):
    try:
        recent = history_db.get_recent_generations(limit=20)
        st.session_state["generation_history"] = [
            {"files":[r.get("image_path","")], "hash":r.get("settings_hash",""),
             "thumbnail":r.get("image_path",""), "full_data":r, "id":r.get("id")}
            for r in recent if r.get("image_path")
        ]
    except Exception as e:
        logger.warning(f"[init] Failed to load generation history from DB: {e}")
        st.session_state["generation_history"] = []

try:
    tm = get_theme_manager()
    inject_styles()
    inject_theme_variables(tm.get_css_for_current_theme())
except Exception as e:
    logger.warning(f"[init] Theme setup failed, continuing without theme: {e}")

render_sidebar()

# ═══════════════════════════════════════════════════════════════════════
# UI — STATUS BADGE
# ═══════════════════════════════════════════════════════════════════════
st.title("🎨 AI Studio")

mode          = st.session_state.get("input_mode", "tags")
tags_enhanced = st.session_state.get("selected_tags_enhanced", [])
display_tags  = [t.split("|")[1] if "|" in t else t for t in tags_enhanced if not t.startswith("__RATING:")]
recipe_prompt = st.session_state.get("recipe_prompt", "")
recipe_name   = st.session_state.get("last_selected_recipe_name", "")

if mode == "recipes" and not recipe_prompt.strip():
    mode = "tags"
    st.session_state["input_mode"] = "tags"

# ── Status badge (1 บรรทัด) ───────────────────────────────────────────
_rating_tag   = next((t for t in tags_enhanced if t.startswith("__RATING:")), "")
_rating_map   = {"__RATING:safe__":"🟢","__RATING:questionable__":"🟡","__RATING:explicit__":"🔴"}
_rating_icon  = _rating_map.get(_rating_tag, "")

if mode == "recipes" and recipe_prompt:
    _cnt = len([t for t in recipe_prompt.split(",") if t.strip()])
    _badge = f"🍳 Recipe · {_cnt} tags"
    _badge_color = "rgba(124,106,247,.15)"; _badge_border = "rgba(124,106,247,.4)"; _badge_text = "#a78bfa"
elif display_tags:
    _base  = st.session_state.get("base_positive_prompt","")
    _toks  = _count_prompt_tokens(_base)
    # Token warning — limit ตาม model type
    _q_now = st.session_state.get("sp_quality", "anime")
    _tok_limit = (
        512 if _q_now == "flux" else          # Flux: T5 encoder
        75  if _q_now in ("anime","realistic","nai_v3") else  # SD1.5 family: 75
        225                                    # SDXL/Pony/Illustrious: 225
    )
    _tok_pct   = (_toks / _tok_limit * 100) if _tok_limit > 0 else 0
    if _toks > _tok_limit:
        _tok_warn  = f" 🔴 เกิน! ({_toks}/{_tok_limit})"
        _badge_color = "rgba(239,68,68,.12)"; _badge_border = "rgba(239,68,68,.4)"; _badge_text = "#fca5a5"
    elif _tok_pct >= 90:
        _tok_warn  = f" 🟡 ใกล้เต็ม ({_toks}/{_tok_limit})"
        _badge_color = "rgba(234,179,8,.1)"; _badge_border = "rgba(234,179,8,.4)"; _badge_text = "#fde047"
    elif _tok_pct >= 75:
        _tok_warn  = f" 🟠 ({_toks}/{_tok_limit})"
        _badge_color = "rgba(249,115,22,.1)"; _badge_border = "rgba(249,115,22,.35)"; _badge_text = "#fdba74"
    else:
        _tok_warn  = f" ✅ ({_toks}/{_tok_limit})"
        _badge_color = "rgba(59,130,246,.12)"; _badge_border = "rgba(59,130,246,.35)"; _badge_text = "#60a5fa"
    _badge = f"🏷️ {len(display_tags)} tags · {_toks} tokens{_tok_warn} {_rating_icon}"
else:
    _badge = "⚪ ยังไม่ได้เลือก Prompt"
    _badge_color = "rgba(100,116,139,.08)"; _badge_border = "rgba(100,116,139,.2)"; _badge_text = "#64748b"

st.markdown(
    f'<div style="display:flex;align-items:center;'
    f'background:{_badge_color};border:1px solid {_badge_border};border-radius:8px;'
    f'padding:5px 14px;margin-bottom:8px;font-size:.82rem;">'
    f'<span style="color:{_badge_text};font-weight:600;">{_badge}</span>'
    f'</div>',
    unsafe_allow_html=True
)

# ── Shortcuts (3 ปุ่มเล็ก) ────────────────────────────────────────────
_sc1, _sc2, _sc3 = st.columns(3)
with _sc1:
    if st.button("🏷️ Tags", use_container_width=True):
        st.switch_page("pages/01_Tags.py")
with _sc2:
    if st.button("🤖 AI Studio", use_container_width=True):
        st.switch_page("pages/02_Prompt_Studio.py")
with _sc3:
    if st.button("⚙️ ตั้งค่า", use_container_width=True):
        st.switch_page("pages/04_Settings.py")

# ── Prompt preview (พับได้ — ปิดโดย default) ─────────────────────────

# ══════════════════════════════════════════════════════════════════════
# 🎲 RANDOM LAYER CONTROL PANEL
# ══════════════════════════════════════════════════════════════════════
with section_expander("ตั้งค่าการสุ่ม", icon="⚙️", expanded=False):
    st.caption("เลือก Layer ที่ต้องการสุ่ม — ไม่ติ๊กช่อง = ไม่สุ่ม layer นั้น (ค่าเดิมยังคงอยู่)")

    _LAYER_DEFS = [
        ("rl_template",    "🎭 Template (Archetype)",  "สุ่ม character archetype เช่น นักเรียน / พยาบาล / นักรบ"),
        ("rl_outfit",      "👗 Outfit (ชุด)",          "สุ่มชุดเพิ่มเติม เมื่อ template ไม่มีชุดในตัว"),
        ("rl_body",        "💪 Body + Face (ร่างกาย)", "สุ่ม bust / hips / body shape / face type"),
        ("rl_body_state",  "🔥 Body State (สถานะ)",    "สุ่มสภาพร่างกาย เช่น nude / ecchi / ชุดเปียก"),
        ("rl_scene",       "🌄 Scene (ฉาก)",           "สุ่มฉากและท่าทาง เช่น บนเตียง / กลางแจ้ง / ห้องครัว"),
        ("rl_expression",  "😊 Expression (สีหน้า)",   "สุ่มสีหน้า / อารมณ์ เช่น ยิ้ม / อาย / moaning"),
        ("rl_nationality", "🌏 Nationality (เชื้อชาติ)","สุ่มสัญชาติ 30% เช่น เอเชีย / ยุโรป"),
    ]

    # Body State options จาก archetype_presets
    try:
        import json as _json
        from core.paths import DATA_DIR as _DATA_DIR
        _ap_path = _DATA_DIR / "system" / "archetype_presets.json"
        _ap_data = _json.loads(_ap_path.read_text(encoding="utf-8"))
        _bs_labels = [e["label"] for e in _ap_data.get("body_state", {}).get("entries", [])]
    except Exception:
        _bs_labels = ["🔞 เปลือย", "🟡 เปิดบน", "🟡 ชุดชั้นในเท่านั้น", "🟡 ผ้าขนหนู", "🔞 เปลือย (ชาย)"]

    _BS_OPTIONS = ["🎲 สุ่มอัตโนมัติ", "⬜ ไม่เปลี่ยนสถานะ"] + _bs_labels
    # internal state key (แยกจาก widget key เพื่อหลีกเลี่ยง StreamlitAPIException)
    _STATE_PFX = "_rl_val_"

    # ปุ่ม เปิด/ปิด ทุก layer — ต้องอยู่ก่อน checkbox เพื่อ set state ก่อน widget render
    _btn_c1, _btn_c2, _btn_c3 = st.columns([2, 2, 1])
    with _btn_c2:
        _do_all_on  = st.button("✅ เปิดทุก Layer", use_container_width=True, key="rl_btn_all_on")
        _do_all_off = st.button("⬜ ปิดทุก Layer", use_container_width=True, key="rl_btn_all_off")

    if _do_all_on:
        for _key, _, _ in _LAYER_DEFS:
            st.session_state[_STATE_PFX + _key] = True
        st.rerun()
    if _do_all_off:
        for _key, _, _ in _LAYER_DEFS:
            st.session_state[_STATE_PFX + _key] = False
        st.rerun()

    # render checkboxes — อ่านค่าจาก internal state key
    _layer_vals: dict[str, bool] = {}
    _col_a, _col_b = st.columns(2)
    for _i, (_key, _label, _help) in enumerate(_LAYER_DEFS):
        _default = st.session_state.get(_STATE_PFX + _key, True)
        _col = _col_a if _i % 2 == 0 else _col_b
        # ปิด checkbox body_state ถ้า user เลือก dropdown เป็น option อื่นนอกจาก "สุ่มอัตโนมัติ"
        if _key == "rl_body_state":
            _bs_sel = st.session_state.get("_rl_val_bs_select", "🎲 สุ่มอัตโนมัติ")
            _cb_disabled = _bs_sel != "🎲 สุ่มอัตโนมัติ"
            _cb_val = False if _cb_disabled else st.session_state.get(_STATE_PFX + _key, True)
            _checked = _col.checkbox(_label, value=_cb_val, key="w_" + _key, help=_help, disabled=_cb_disabled)
        else:
            _checked = _col.checkbox(_label, value=_default, key="w_" + _key, help=_help)
        st.session_state[_STATE_PFX + _key] = _checked
        _layer_vals[_key] = _checked

    # ── Body State dropdown — เลือกตรงๆ หรือสุ่ม ──────────────────────
    st.markdown("**🔥 สถานะร่างกาย (Body State)**")
    _bs_cur_idx = _BS_OPTIONS.index(st.session_state.get("_rl_val_bs_select", "🎲 สุ่มอัตโนมัติ")) \
                  if st.session_state.get("_rl_val_bs_select", "") in _BS_OPTIONS else 0
    _bs_selected = st.selectbox(
        "เลือกสถานะ",
        options=_BS_OPTIONS,
        index=_bs_cur_idx,
        key="w_bs_select",
        help="🎲 สุ่มอัตโนมัติ = ให้ layer body_state ทำงานตามปกติ\n⬜ ไม่เปลี่ยน = คงสถานะเดิมไว้\nอื่นๆ = บังคับสถานะนั้นทันที",
        label_visibility="collapsed",
    )
    st.session_state["_rl_val_bs_select"] = _bs_selected

    st.markdown("---")

    with _btn_c1:
        _do_random = st.button(
            "🎲 สุ่มเดี๋ยวนี้!",
            use_container_width=True,
            type="primary",
            key="rl_btn_random",
            help="สุ่มเฉพาะ layer ที่ติ๊กไว้",
        )

    if _do_random:
        _bs_sel = st.session_state.get("_rl_val_bs_select", "🎲 สุ่มอัตโนมัติ")
        # แปล dropdown → force_body_state / body_state flag
        if _bs_sel == "🎲 สุ่มอัตโนมัติ":
            _force_bs = ""
            _do_bs    = _layer_vals.get("rl_body_state", True)
        elif _bs_sel == "⬜ ไม่เปลี่ยนสถานะ":
            _force_bs = ""
            _do_bs    = False
        else:
            _force_bs = _bs_sel   # label ตรงๆ จาก archetype_presets
            _do_bs    = False     # ไม่สุ่ม — ใช้ force แทน

        _layers_obj = RandomLayers(
            template         = _layer_vals.get("rl_template",    True),
            outfit           = _layer_vals.get("rl_outfit",      True),
            body             = _layer_vals.get("rl_body",        True),
            body_state       = _do_bs,
            scene            = _layer_vals.get("rl_scene",       True),
            expression       = _layer_vals.get("rl_expression",  True),
            nationality      = _layer_vals.get("rl_nationality", True),
            force_body_state = _force_bs,
        )
        _num_c = st.session_state.get("sp_num_chars", 1)
        _random_tags_subset(list(range(_num_c)), layers=_layers_obj)

        # sync tags → base_positive_prompt ทันที เพื่อให้ Prompt preview เห็นผลทันที
        try:
            from core.tags_actions import _sync as _rl_sync
            _prev_auto = st.session_state.get("sp_auto_send", True)
            st.session_state["sp_auto_send"] = True
            _rl_sync()
            st.session_state["sp_auto_send"] = _prev_auto
        except Exception as _e:
            logger.debug(f"[Home] rl_sync suppressed: {_e}", exc_info=True)

        _on_count  = sum(1 for v in _layer_vals.values() if v)
        _off_count = len(_LAYER_DEFS) - _on_count
        st.toast(
            f"🎲 สุ่ม {_on_count} layer"
            + (f" (ข้าม {_off_count} layer)" if _off_count else ""),
            icon="✨",
        )
        st.rerun()

    # summary
    _off_labels = [_label for _key, _label, _ in _LAYER_DEFS if not _layer_vals.get(_key, True)]
    if _off_labels:
        st.caption(f"⛔ ข้าม: {' · '.join(_off_labels)}")
    else:
        st.caption("✅ สุ่มทุก layer (default)")

# ── Prompt preview (พับได้ — ปิดโดย default) — ต่อจาก random panel ──
# Sync ก่อนแสดง preview เพื่อให้ quality tokens ขึ้นเสมอ
# ทำงานเมื่อ: มี tags เลือกอยู่ (display_tags) และ base_positive_prompt ยังว่างหรือ stale
# (sp_auto_send=False → _sync() ไม่ push → base_positive_prompt ว่าง → quality หาย)
_needs_preview_sync = (
    mode != "recipes"
    and bool(st.session_state.get("selected_tags_enhanced") or st.session_state.get("c0_tags"))
    and not st.session_state.get("base_positive_prompt", "").strip()
)
if _needs_preview_sync:
    try:
        from core.tags_actions import _sync as _preview_sync
        _prev_auto_preview = st.session_state.get("sp_auto_send", True)
        st.session_state["sp_auto_send"] = True
        _preview_sync()
        st.session_state["sp_auto_send"] = _prev_auto_preview
    except Exception as _e:
        logger.debug(f"[Home] _preview_sync suppressed: {_e}", exc_info=True)

_input_prompt = recipe_prompt if mode == "recipes" else st.session_state.get("base_positive_prompt","")

# ตรวจ draft ≠ committed — แจ้ง user ก่อน generate
_draft_pos = st.session_state.get("_draft_positive_prompt", "")
_committed  = st.session_state.get("base_positive_prompt", "")
_nc_home    = st.session_state.get("sp_num_chars", 1)
if (
    _nc_home >= 2
    and mode != "recipes"
    and _draft_pos
    and _draft_pos != _committed
    and "BREAK" in _draft_pos
    and "BREAK" not in _committed
):
    st.warning(
        "⚠️ **Prompt ที่จะ Generate ไม่มี BREAK** — tags ยังไม่ได้ส่งจากหน้า Tags\n\n"
        "กด **🏷️ Tags** → **🚀 ส่ง** เพื่อ commit prompt ที่ถูกต้อง (มี BREAK) ก่อน Generate",
        icon="⚠️"
    )

# ตรวจตัวละครที่ยังไม่มี Tags เมื่อมีการกระทำร่วม (shared action) —
# ถ้าตัวละครใดว่าง AI จะสร้าง char block ไม่ครบ → joint action ออกมาผิดหรือหาย
_shared_act_home = st.session_state.get("sp_shared_action_tags", [])
_empty_chars_home: list[int] = []
if _nc_home >= 2 and _shared_act_home and mode != "recipes":
    _empty_chars_home = [
        i + 1
        for i in range(_nc_home)
        if not st.session_state.get(f"c{i}_tags")
    ]
    if _empty_chars_home:
        _char_list_home = ", ".join(f"ตัวละคร {n}" for n in _empty_chars_home)
        st.error(
            f"❌ **{_char_list_home} ยังไม่มี Tags** — AI จะวาดการกระทำร่วมไม่ออก",
            icon="❌"
        )
        _zero_idx_home = [n - 1 for n in _empty_chars_home]  # แปลงกลับเป็น 0-based index
        if st.button(
            f"🎲 สุ่ม Tags อัตโนมัติให้ {_char_list_home}",
            key="btn_autofill_empty_chars",
            use_container_width=True,
            type="primary",
        ):
            _random_tags_subset(_zero_idx_home)
            st.rerun()
_prev_pos, _prev_neg, _prev_warns = build_prompt(
    _input_prompt.replace("\n", ", "),
    st.session_state.get("base_negative_prompt",""),
    st.session_state.get("enable_pony_mode", False)
)

with section_expander("ดู Prompt & Settings", icon="📋", expanded=False):
    col_p, col_n = st.columns(2)
    # เปิดให้แก้ไขได้โดยตรงก่อน Generate — sync กลับ session_state ทันที
    _edited_pos = col_p.text_area("✅ Positive (แก้ไขได้)", value=_prev_pos, height=110, key="_home_edit_pos")
    _edited_neg = col_n.text_area("🚫 Negative (แก้ไขได้)", value=_prev_neg, height=110, key="_home_edit_neg")
    if _edited_pos != _prev_pos:
        st.session_state["base_positive_prompt"] = _edited_pos
    if _edited_neg != _prev_neg:
        st.session_state["base_negative_prompt"] = _edited_neg
    if _prev_warns:
        st.caption("💬 " + " · ".join(_prev_warns))
    st.markdown("---")
    # ── Row 1: Generation params ──────────────────────────────────────
    cs1, cs2, cs3, cs4 = st.columns(4)
    cs1.metric("📐 ขนาด",  f"{st.session_state.get('width',512)}×{st.session_state.get('height',768)}")
    cs2.metric("🔢 Steps",  st.session_state.get("steps", 25))
    cs3.metric("🎚️ CFG",   st.session_state.get("cfg", 7.0))
    cs4.metric("🎲 Seed",  st.session_state.get("seed", -1))
    # ── Row 2: Model & Sampler ────────────────────────────────────────
    cm1, cm2, cm3, cm4 = st.columns(4)
    cm1.metric("🤖 Model",    (st.session_state.get("selected_model","") or "—")[:24])
    cm2.metric("⚙️ Sampler",  st.session_state.get("sampler", "euler_a"))
    cm3.metric("📅 Scheduler",st.session_state.get("scheduler", "normal"))
    cm4.metric("✂️ Clip Skip",st.session_state.get("clip_skip", 2))
    # ── Row 3: Style & LoRA ───────────────────────────────────────────
    cq1, cq2, cq3, cq4 = st.columns(4)
    _lora1_name = st.session_state.get("selected_lora",  "None") or "None"
    _lora2_name = st.session_state.get("selected_lora2", "None") or "None"
    _lora1_str  = st.session_state.get("lora_strength",  0.8)
    _lora2_str  = st.session_state.get("lora_strength2", 0.8)
    _lora1_stem = Path(_lora1_name).stem if _lora1_name != "None" else "—"
    _lora2_stem = Path(_lora2_name).stem if _lora2_name != "None" else "—"
    cq1.metric("🖼️ Quality",  st.session_state.get("sp_quality","anime"))
    cq2.metric("📷 Camera",   st.session_state.get("sp_camera","auto"))
    cq3.metric("🦄 Pony Mode","ON" if st.session_state.get("enable_pony_mode") else "OFF")
    # FIX: ใช้ markdown แทน metric เพื่อแสดง LoRA ได้หลายตัว (metric ไม่ render \n)
    with cq4:
        st.markdown(
            "<p style='font-size:0.75rem;color:#888;margin-bottom:4px;'>🎭 LoRA</p>",
            unsafe_allow_html=True,
        )
        if _lora1_name == "None" and _lora2_name == "None":
            st.markdown("<p style='font-size:1rem;margin:0;'>—</p>", unsafe_allow_html=True)
        else:
            _lora_lines = []
            if _lora1_name != "None":
                _lora_lines.append(f"🟢 {_lora1_stem[:16]} <span style='color:#888;font-size:0.75em;'>({_lora1_str})</span>")
            if _lora2_name != "None":
                _lora_lines.append(f"🔵 {_lora2_stem[:16]} <span style='color:#888;font-size:0.75em;'>({_lora2_str})</span>")
            st.markdown(
                "<br>".join(f"<p style='font-size:0.9rem;margin:0;line-height:1.6;'>{l}</p>" for l in _lora_lines),
                unsafe_allow_html=True,
            )
    # ── Row 4: Feature toggles ────────────────────────────────────────
    _feats = []
    if st.session_state.get("enable_anatomy_fix"):  _feats.append("✅ Anatomy Fix")
    if st.session_state.get("enable_upscale"):      _feats.append("✅ Upscale")
    if st.session_state.get("enable_gender_guard"): _feats.append("✅ Gender Guard")
    if _feats:
        st.caption("⚡ Features: " + "  ·  ".join(_feats))
    else:
        st.caption("⚡ Features: ปิดทั้งหมด")

st.markdown("---")

# ═══════════════════════════════════════════════════════════════════════
# GENERATE BUTTON
# 🔥 FIX: ปุ่ม 1 click = 1 รูป เท่านั้น
#   - ถ้ากำลังสร้างรูปอยู่ → แสดง spinner + โหลดข้อมูล job ที่ทำอยู่ (ไม่รับ trigger ใหม่)
#   - ถ้าว่าง → แสดงปุ่ม ให้ user กดเองเสมอ (ไม่มี auto-trigger)
# ═══════════════════════════════════════════════════════════════════════
if st.session_state.get("is_processing"):
    # กำลังสร้างรูปอยู่ — แสดง spinner + ปุ่มยกเลิก
    _cur_pos = st.session_state.get("_saved_pos_prompt", st.session_state.get("base_positive_prompt", ""))
    _cur_neg = st.session_state.get("_saved_neg_prompt", st.session_state.get("base_negative_prompt", ""))
    _job_id  = st.session_state.get("_gen_prompt_id")
    _status_txt = "⏳ กำลังสร้างรูป... กรุณารอ"
    if not _job_id:
        _status_txt = "⏳ กำลังส่งงานไปยัง ComfyUI..."
    st.markdown(
        f'<div style="background:#1a3a1a;border:2px solid #4caf50;border-radius:12px;'
        f'padding:24px;text-align:center;font-size:1.3em;">'
        f'{_status_txt}<br>'
        f'<small style="color:#aaa;font-size:.7em;">นำทางหน้าอื่นได้ — รูปจะรอให้เมื่อกลับมา</small></div>',
        unsafe_allow_html=True
    )
    _cc1, _cc2 = st.columns([3, 1])
    with _cc2:
        if st.button("🚫 ยกเลิก", key="btn_cancel_gen", use_container_width=True):
            if _job_id:
                try:
                    client.cancel_job(_job_id)
                except Exception as _e:
                    logger.debug(f"[Home] cancel_job suppressed: {_e}", exc_info=True)
            st.session_state["is_processing"]  = False
            st.session_state["_gen_prompt_id"] = None
            st.session_state["_poll_tick"]     = 0
            st.rerun()
    if _cur_pos:
        with st.expander("📋 ดู Prompt ที่กำลังสร้าง", expanded=False):
            st.code(_cur_pos, language="")
            if _cur_neg:
                st.caption(f"❌ Neg: {_cur_neg[:120]}{'...' if len(_cur_neg)>120 else ''}")
else:
    if st.button(
        "🎨 สร้างรูปเลย!",
        type="primary",
        use_container_width=True,
        disabled=bool(_empty_chars_home),
        help="สุ่ม Tags ให้ตัวละครที่ว่างก่อน แล้วค่อย Generate" if _empty_chars_home else None,
    ):
        # 🔥 FIX: snapshot prompt ณ เวลากด — ป้องกัน rerun ดึง prompt ใหม่มาแทน
        for sk, src in [("_saved_pos_prompt","base_positive_prompt"),
                        ("_saved_neg_prompt","base_negative_prompt"),
                        ("_saved_tags","selected_tags_enhanced"),
                        ("_saved_recipe","recipe_prompt")]:
            st.session_state[sk] = st.session_state.get(src, "")
        persist.save_settings()
        st.session_state["is_processing"] = True  # ตั้งธงหลังกด ไม่ใช่ตั้งจากหน้าอื่น
        st.rerun()

    if mode == "recipes" and recipe_prompt:
        st.caption(f"🍳 `{recipe_prompt[:80]}{'...' if len(recipe_prompt)>80 else ''}`")
    elif not display_tags and mode != "recipes":
        st.caption("⚠️ ยังไม่ได้เลือก Tags หรือพิมพ์ Prompt")

# ═══════════════════════════════════════════════════════════════════════
# EXECUTION
# ═══════════════════════════════════════════════════════════════════════
if st.session_state.get("is_processing"):
    try:
        _gen_prompt_id = st.session_state.get("_gen_prompt_id")
        client = ComfyClient()

        # ══════════════════════════════════════════════════════════════════
        # PHASE 2: มี prompt_id แล้ว → poll ผล (resilient ต่อ navigation)
        # ══════════════════════════════════════════════════════════════════
        if _gen_prompt_id:
            res = client.poll_result(_gen_prompt_id)

            if res is None:
                # ยังไม่เสร็จ → อ่าน progress จาก WebSocket watcher (ไฟล์ temp)
                _prog_data = client.read_progress(_gen_prompt_id)
                _step  = _prog_data.get("step",  0)
                _total = _prog_data.get("total", 0)

                if _total > 0:
                    # มี progress จริงจาก WebSocket
                    _prog_val = _step / _total
                    _pct      = int(_prog_val * 100)
                    _icon     = "🎨"
                    _line1    = f"ComfyUI กำลัง Render... {_step}/{_total} steps ({_pct}%)"
                else:
                    # watcher ยังไม่ได้รับข้อมูล → ตรวจ queue
                    try:
                        _q       = client.get_queue_status()
                        _pending = _q.get("pending", 0)
                    except Exception as _e:
                        logger.debug(f"[Home] get_queue_status suppressed: {_e}", exc_info=True)
                        _pending = 0
                    if _pending > 0:
                        _icon, _line1, _prog_val = "⏳", f"รอคิว — มี {_pending} งานข้างหน้า", 0.02
                    else:
                        _icon, _line1, _prog_val = "🔄", "กำลังเริ่มต้น...", 0.02

                st.markdown(
                    f'<div style="background:rgba(99,102,241,.12);border:2px solid rgba(99,102,241,.5);'
                    f'border-radius:12px;padding:18px 20px;text-align:center;">'
                    f'<div style="font-size:1.4rem;">{_icon}</div>'
                    f'<div style="font-size:.95rem;font-weight:700;color:#e2e8f0;margin-top:4px;">{_line1}</div>'
                    f'<div style="font-size:.65rem;color:#64748b;margin-top:4px;">'
                    f'นำทางหน้าอื่นได้ — รูปจะรอให้เมื่อกลับมา</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                st.progress(_prog_val)
                time.sleep(1)
                st.rerun()

            elif res.get("success") and res.get("saved_files"):
                # ✅ สำเร็จ — บันทึก history
                _saved_settings = st.session_state.get("_gen_settings_snapshot", {})
                _hdata = {
                    "image_path":      res["saved_files"][0],
                    "positive_prompt": st.session_state.get("_saved_pos_prompt", ""),
                    "negative_prompt": st.session_state.get("_saved_neg_prompt", ""),
                    "model":      _saved_settings.get("model_name", st.session_state.get("selected_model", "")),
                    "steps":      _saved_settings.get("steps",      st.session_state.get("steps", 25)),
                    "cfg":        _saved_settings.get("cfg",        st.session_state.get("cfg", 7.0)),
                    "width":      _saved_settings.get("width",      st.session_state.get("width", 512)),
                    "height":     _saved_settings.get("height",     st.session_state.get("height", 768)),
                    "seed":       _saved_settings.get("seed",       st.session_state.get("last_used_seed", -1)),
                    "sampler":    _saved_settings.get("sampler_name", st.session_state.get("sampler", "euler_a")),
                    "scheduler":  _saved_settings.get("scheduler",  st.session_state.get("scheduler", "normal")),
                    "settings_hash": st.session_state.get("_gen_pre_hash", ""),
                    "features":   _saved_settings.get("features",   {}),
                    "active_loras": _saved_settings.get("loras",    []),
                }
                _hdata["id"] = history_db.add_generation(_hdata)
                _add_history(res["saved_files"], _hdata["settings_hash"], _hdata)
                # cleanup
                st.session_state["is_processing"]         = False
                st.session_state["_gen_prompt_id"]        = None
                st.session_state["_gen_settings_snapshot"] = {}
                st.session_state["_gen_pre_hash"]         = ""
                st.session_state["_poll_tick"]            = 0
                _base_seed = _saved_settings.get("_base_seed", -1)
                if _base_seed == -1:
                    st.session_state["last_used_seed"] = _saved_settings.get("seed", -1)
                    st.session_state["seed"] = -1
                persist.save_settings()
                st.balloons()
                time.sleep(0.8)
                st.rerun()

            else:
                # ผิดพลาด
                st.error(f"❌ สร้างไม่สำเร็จ: {res.get('error','unknown error')}")
                st.session_state["is_processing"]  = False
                st.session_state["_gen_prompt_id"] = None

        # ══════════════════════════════════════════════════════════════════
        # PHASE 1: ยังไม่มี prompt_id → build + queue งาน
        # ══════════════════════════════════════════════════════════════════
        else:
            mode = st.session_state.get("input_mode", "tags")
            # 🔥 FIX CACHE-BUG: บังคับ rebuild prompt ก่อน generate เสมอ
            # ยกเว้น: ถ้า prompt inject มาจาก Script Studio ห้าม sync ทับ
            _sc_injected = st.session_state.pop("_sc_injected", False)
            if mode != "recipes" and not _sc_injected:
                try:
                    from core.tags_actions import _sync as _force_sync
                    _prev_auto = st.session_state.get("sp_auto_send", True)
                    st.session_state["sp_auto_send"] = True
                    _force_sync()
                    st.session_state["sp_auto_send"] = _prev_auto
                except Exception:
                    logger.debug("[Home.py] _force_sync suppressed", exc_info=True)

            job_prompt = recipe_prompt if mode == "recipes" else st.session_state.get("base_positive_prompt", "")
            base_neg   = st.session_state.get("base_negative_prompt", "")
            pony_mode  = st.session_state.get("enable_pony_mode", False)
            base_seed  = st.session_state.get("seed", -1)

            # ถ้า inject มาจาก Script Studio ให้ใช้ resolution ของ script (เช่น 9:16 = 768×1344)
            _sc_res = st.session_state.pop("_sc_resolution", None)
            _use_w  = _sc_res[0] if _sc_res else st.session_state.get("width",  512)
            _use_h  = _sc_res[1] if _sc_res else st.session_state.get("height", 768)

            opt_pos, final_neg, _ = build_prompt(job_prompt.replace("\n", ", "), base_neg, pony_mode)

            if not client.check_server():
                raise Exception("❌ ไม่พบ ComfyUI — โปรดเปิด ComfyUI ก่อน")

            builder = WorkflowBuilder()
            builder.load_template()

            actual_seed = random.randint(1, 9007199254740991) if base_seed == -1 else base_seed
            loras = []
            if st.session_state.get("selected_lora", "None") != "None":
                _ln1 = _resolve_lora_name(st.session_state["selected_lora"])
                loras.append({"name": _ln1,
                              "strength": st.session_state.get("lora_strength", 0.8)})
            if st.session_state.get("selected_lora2", "None") != "None":
                _ln2 = _resolve_lora_name(st.session_state["selected_lora2"])
                loras.append({"name": _ln2,
                              "strength": st.session_state.get("lora_strength2", 0.8)})

            settings = {
                "width":        _use_w,
                "height":       _use_h,
                "steps":        st.session_state.get("steps",  25),
                "cfg":          st.session_state.get("cfg",    7.0),
                "seed":         actual_seed,
                "sampler_name": st.session_state.get("sampler", "euler_a"),
                "scheduler":    st.session_state.get("scheduler", "normal"),
                "model_name":   st.session_state.get("selected_model", ""),
                "clip_skip":    st.session_state.get("clip_skip", 2),
                "upscale_method": st.session_state.get("upscale_method", "bislerp"),
                "features": {
                    "anatomy_fix":  st.session_state.get("enable_anatomy_fix"),
                    "upscale":      st.session_state.get("enable_upscale"),
                    "gender_guard": st.session_state.get("enable_gender_guard"),
                    "pony_mode":    pony_mode,
                },
                "_base_seed": base_seed,
            }

            # ══ [SMART CACHE] ══════════════════════════════════════════════
            _pre_hash  = _hash_settings(settings, opt_pos, final_neg)
            _cached    = history_db.check_existing_generation(_pre_hash)
            _skip_cache = st.session_state.pop("_oc_skip_cache", False)

            if not _skip_cache and _cached and Path(_cached["image_path"]).exists():
                logger.info(f"[CACHE HIT] ใช้รูปเดิม: {_cached['image_path']}")
                st.toast("⚡ Cache hit! โหลดรูปเดิมทันที", icon="⚡")
                _add_history([_cached["image_path"]], _pre_hash, _cached)
                st.session_state["is_processing"]  = False
                st.session_state["_gen_prompt_id"] = None
                if base_seed == -1:
                    st.session_state["last_used_seed"] = actual_seed
                    st.session_state["seed"] = -1
                persist.save_settings()
                st.rerun()

            # build workflow
            settings["loras"]       = loras
            settings["quality_key"] = st.session_state.get("sp_quality", "anime")
            workflow = builder.build_workflow(
                [],
                [t.strip() for t in final_neg.split(",") if t.strip()],
                [],
                settings,
                False,
                raw_positive=opt_pos,
            )

            # queue → บันทึก prompt_id ทันที (ไม่รอ WebSocket)
            resp = client.queue_prompt(workflow)
            if not resp or "error" in resp:
                raise Exception(f"Queue failed: {resp.get('error', 'unknown') if resp else 'no response'}")

            _pid = resp.get("prompt_id")
            if not _pid:
                raise Exception("ComfyUI ไม่ส่ง prompt_id กลับมา")

            # snapshot ข้อมูลที่จะใช้บันทึก history ตอน phase 2
            st.session_state["_gen_prompt_id"]         = _pid
            st.session_state["_gen_pre_hash"]          = _pre_hash
            st.session_state["_gen_settings_snapshot"] = {**settings, "seed": actual_seed, "_base_seed": base_seed}
            st.session_state["_poll_tick"]             = 0  # reset progress tick
            logger.info(f"🚀 Job queued: {_pid}")
            # เปิด background thread ติดตาม WebSocket progress จริง
            client.start_progress_watcher(_pid)
            st.rerun()   # → กลับมา phase 2

    except Exception as e:
        st.session_state["is_processing"]  = False
        st.session_state["_gen_prompt_id"] = None
        st.error(f"❌ Error: {e}")

# ═══════════════════════════════════════════════════════════════════════
# ═══════════════════════════════════════════════════════════════════════
# HISTORY — thumbnail grid เล็กๆ คลิกดูรูปใหญ่
# ═══════════════════════════════════════════════════════════════════════
st.markdown("---")

# init lightbox state
if "hist_lb_idx" not in st.session_state:
    st.session_state["hist_lb_idx"] = None

# ── handle history grid actions from HTML postMessage → query_params ───
_hact = st.query_params.get("hact", "")
if _hact:
    _parts = _hact.split("_", 2)  # e.g. "view_3", "restore_3", "del_3"
    if len(_parts) >= 2:
        _action, _gi_str = _parts[0], _parts[1]
        try:
            _gi = int(_gi_str)
            _hist_tmp = st.session_state.get("generation_history", [])
            if _action == "view" and _gi < len(_hist_tmp):
                st.session_state["hist_lb_idx"] = _gi
            elif _action == "restore" and _gi < len(_hist_tmp):
                _restore(_hist_tmp[_gi].get("full_data", {}), False)
            elif _action == "del" and _gi < len(_hist_tmp):
                _entry_tmp = _hist_tmp[_gi]
                _delete(_entry_tmp.get("id"), _gi)
                st.session_state["hist_lb_idx"] = None
        except (ValueError, IndexError):
            pass
    st.query_params.clear()
    st.rerun()

def _render_history_grid():
    hist = st.session_state.get("generation_history", [])
    if not hist:
        st.caption("💡 ยังไม่มีประวัติการสร้าง")
        return

    from PIL import Image as _PILImage
    import io as _io
    import streamlit.components.v1 as _components

    n        = min(len(hist), 20)
    THUMB_PX = 96   # px ตายตัว

    # ── resize & encode thumbnails ──────────────────────────────────────
    thumb_b64_list = []
    for i in range(n):
        entry = hist[i]
        thumb = entry.get("thumbnail", "")
        b64   = ""
        if thumb and os.path.exists(thumb):
            try:
                img = _PILImage.open(thumb).convert("RGB")
                img.thumbnail((THUMB_PX, THUMB_PX), _PILImage.LANCZOS)
                buf = _io.BytesIO()
                img.save(buf, format="JPEG", quality=82, optimize=True)
                b64 = base64.b64encode(buf.getvalue()).decode()
            except Exception:
                logger.debug(f"[Home.py:719] suppressed exception", exc_info=True)
        thumb_b64_list.append(b64)

    lb_idx = st.session_state.get("hist_lb_idx")

    # ── build pure HTML gallery — คลิกปุ่มส่ง query_param กลับ Streamlit ─
    cards = []
    for i in range(n):
        b64    = thumb_b64_list[i]
        is_sel = (lb_idx == i)
        border = "#7c6af7" if is_sel else "rgba(255,255,255,.15)"
        glow   = "box-shadow:0 0 0 3px rgba(124,106,247,.55);" if is_sel else ""
        img_tag = (
            f'<img src="data:image/jpeg;base64,{b64}" '            f'style="width:{THUMB_PX}px;height:{THUMB_PX}px;object-fit:cover;display:block;">'        ) if b64 else f'<div style="width:{THUMB_PX}px;height:{THUMB_PX}px;'            f'background:#1e293b;display:flex;align-items:center;'            f'justify-content:center;font-size:1.5rem;">🖼️</div>'

        cards.append(f"""
<div style="display:inline-flex;flex-direction:column;align-items:center;
            width:{THUMB_PX}px;border:2px solid {border};{glow}
            border-radius:8px;overflow:hidden;background:#0d1121;
            margin:3px;vertical-align:top;">
  {img_tag}
  <div style="width:100%;display:flex;justify-content:space-evenly;
              padding:3px 0;background:#080c19;
              border-top:1px solid rgba(255,255,255,.08);">
    <button onclick="setAct('view_{i}')"
      style="background:none;border:none;cursor:pointer;font-size:.9rem;padding:1px 4px;"
      title="ดูรูปใหญ่">👁️</button>
    <button onclick="setAct('restore_{i}')"
      style="background:none;border:none;cursor:pointer;font-size:.9rem;padding:1px 4px;"
      title="โหลด Settings">♻️</button>
    <button onclick="setAct('del_{i}')"
      style="background:none;border:none;cursor:pointer;font-size:.9rem;padding:1px 4px;"
      title="ลบ">🗑️</button>
  </div>
</div>""")

    html_blob = f"""
<div style="display:flex;flex-wrap:wrap;gap:0;padding:4px 0;">
  {"".join(cards)}
</div>
<script>
function setAct(val) {{
  const u = new URL(window.parent.location.href);
  u.searchParams.set("hact", val);
  window.parent.history.replaceState(null, "", u.toString());
  window.parent.dispatchEvent(new Event("popstate"));
}}
</script>
"""
    # height = รูป + ปุ่ม + margin ต่อแถว × จำนวนแถว
    import math as _math
    nrows   = _math.ceil(n / 10)
    h_total = nrows * (THUMB_PX + 36 + 8) + 16
    _components.html(html_blob, height=h_total, scrolling=False)

    lb_idx = st.session_state.get("hist_lb_idx")
    if lb_idx is not None and lb_idx < n:
        st.markdown("---")
        entry = hist[lb_idx]
        fd    = entry.get("full_data", {})

        # nav + close
        nav1, nav2, nav3, nav_close = st.columns([1, 1, 6, 1])
        with nav1:
            if st.button("◀ ก่อน", key="lb_prev", use_container_width=True):
                st.session_state["hist_lb_idx"] = (lb_idx - 1) % n
                st.rerun()
        with nav2:
            if st.button("ถัดไป ▶", key="lb_next", use_container_width=True):
                st.session_state["hist_lb_idx"] = (lb_idx + 1) % n
                st.rerun()
        with nav3:
            st.caption(f"รูปที่ **{lb_idx+1}** จาก {n}")
        with nav_close:
            if st.button("✕ ปิด", key="lb_close", use_container_width=True):
                st.session_state["hist_lb_idx"] = None
                st.rerun()

        # แสดงรูปใหญ่ + info
        img_col, info_col = st.columns([3, 2])
        with img_col:
            img_path = entry.get("thumbnail", "")
            # ลองหาไฟล์ต้นฉบับ (ไม่ใช่ thumb) ก่อน
            if fd.get("image_path") and os.path.exists(fd["image_path"]):
                st.image(fd["image_path"], use_container_width=True)
            elif img_path and os.path.exists(img_path):
                st.image(img_path, use_container_width=True)
            else:
                st.warning("❌ ไม่พบไฟล์รูปภาพ")

        with info_col:
            st.markdown("#### 📋 รายละเอียด")
            pos = fd.get("positive_prompt", "") or ""
            neg = fd.get("negative_prompt", "") or ""
            if pos:
                st.text_area("✅ Positive", value=pos, height=100, disabled=True, key="lb_pos")
            if neg:
                st.text_area("🚫 Negative", value=neg[:300], height=70, disabled=True, key="lb_neg")

            _i1, _i2 = st.columns(2)
            _i1.metric("Steps",   fd.get("steps","—"))
            _i2.metric("CFG",     fd.get("cfg","—"))
            _i1.metric("Size",    f"{fd.get('width','?')}×{fd.get('height','?')}")
            _i2.metric("Seed",    fd.get("seed","—"))
            if fd.get("model"):
                st.caption(f"🤖 `{fd['model']}`")
            if fd.get("sampler"):
                st.caption(f"⚙️ {fd.get('sampler')} / {fd.get('scheduler','—')}")

            st.markdown("---")
            # action buttons
            _ab1, _ab2, _ab3, _ab4 = st.columns(4)
            with _ab1:
                if st.button("👁️ Full", key="lb_view", use_container_width=True, help="ดูหน้า Viewer"):
                    files = entry.get("files", [])
                    if files:
                        st.session_state["view_image"] = files[0]
                        st.switch_page("pages/06_Viewer.py")
            with _ab2:
                st.button("♻️ โหลด", key="lb_restore", use_container_width=True,
                          on_click=_restore, args=(fd, False), help="โหลด Settings กลับ")
            with _ab3:
                st.button("🎲 Remix", key="lb_remix", use_container_width=True,
                          on_click=_restore, args=(fd, True), help="โหลด + seed ใหม่")
            with _ab4:
                st.button("🗑️ ลบ", key="lb_del", use_container_width=True,
                          on_click=_delete, args=(entry.get("id"), lb_idx), help="ลบออก")

    if st.button("📂 ดูประวัติทั้งหมด", use_container_width=True, key="h_all"):
        st.switch_page("pages/05_History.py")

with section_expander("สร้างล่าสุด", icon="📜", expanded=False):
    _render_history_grid()

st.caption("🎨 AI Studio v15.0")
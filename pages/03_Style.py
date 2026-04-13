from __future__ import annotations
# ─────────────────────────────────────────────────────────────────────
# 🎭 Style Studio — Quick Pick Wizard (คลิกน้อย จบไว)
#
# Flow ใหม่ (4 ขั้น):
#   STEP 0 — Setup: Rating + จำนวน/Mode (รวมหน้าเดียว)
#   STEP 1 — ท่า/ฉาก: ตามโหมด solo/couple/group (Global)
#   STEP 2 — ตัวละคร: Template สำเร็จ + ชุด + รูปร่าง (Per-Char tabs)
#   STEP 3 — สรุป + ส่ง
# ─────────────────────────────────────────────────────────────────────
import logging
_logger = logging.getLogger("pages.03_Style")
import streamlit as st
from pathlib import Path
import sys

_APP = Path(__file__).parents[1]
if str(_APP) not in sys.path:
    sys.path.insert(0, str(_APP))

from core.master_db import get_master_db
from core.tags_const import ARCHETYPE_PRESETS, MAX_CHARS, QUALITY_PRESETS as _STYLE_QP, NEG_PRESETS as _STYLE_NP
from core.persist import load_tags_state as _load_tags_state
from core.tags_actions import _sync
from ui.styles import inject_tags_css
from ui.tags_styles import inject_tags_studio_css
from ui.quick_recipe_panel import render_quick_recipe_panel

st.set_page_config(page_title="🎭 Style Studio", page_icon="🎭",
                   layout="wide", initial_sidebar_state="expanded")
try:
    from ui.menu import render_sidebar
    render_sidebar()
except Exception:
    _logger.debug(f"suppressed exception", exc_info=True)
try:
    from core.theme import inject_styles, inject_theme_variables, get_theme_manager
    inject_styles(use_theme=True)
    tm = get_theme_manager()
    if tm:
        inject_theme_variables(tm.get_css_for_current_theme())
except Exception:
    _logger.debug(f"suppressed exception", exc_info=True)
try:
    import core.persist as _persist; _persist.load()
except Exception:
    _logger.debug(f"suppressed exception", exc_info=True)

# เพิ่ม SessionManager.init_state() — ทุกหน้าต้องเรียกเพื่อ init default keys ครบ
# ป้องกัน KeyError ใน cold start
try:
    from core.session_manager import SessionManager as _SM
    _SM.init_state()
except Exception:
    _logger.debug(f"suppressed exception", exc_info=True)



try:
    st.markdown('<style>[data-testid="stSidebarNav"]{display:none!important}',
                unsafe_allow_html=True)
except ImportError:
    pass

inject_tags_css()
inject_tags_studio_css()
# ลบ theme inject ซ้ำออก — inject ไปแล้วในบล็อกด้านบน (บรรทัด ~36-41)

_DEFS = {
    "sp_num_chars": 1, "sp_active_char": 0,
    # เปลี่ยนจาก "pony_xl" → "anime" เพื่อให้ตรงกับ persist.py default
    # และ session_manager.py default ป้องกัน pony score tags รั่วไป SD1.5 model
    "sp_quality": "anime",
    "sp_custom_qual": "", "sp_camera": "auto", "sp_neg_presets": [],
    "sp_custom_neg": "", "sp_extra": "", "sp_neg": "", "sp_scene_tags": [],
    "sp_auto_send": False, "sp_search": "", "sp_favorites": [], "sp_presets": [],
    "sp_view_tab": "picker", "sp_privacy_mode": False, "sp_auto_action_kw": False,
    "wiz_step": 0, "wiz_global_sel": {}, "wiz_global_pool": {},
    "_wiz_scene_ids": [], "wiz_pd_multi": set(),
    "wiz_group_preset": None,
    "qr_mode": "quick",
}
for _k, _v in _DEFS.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v

def _init_char(i: int, force_gender: str | None = None):
    """กำหนดค่าเริ่มต้น char session keys
    force_gender: ถ้าระบุ จะ override gender ที่มีอยู่ด้วย (ใช้ตอนเปลี่ยน mode)
    """
    for k, v in {
        f"c{i}_tags": [], f"c{i}_style_tags": [],
        f"c{i}_rating": "sfw", f"c{i}_gender": "female", f"c{i}_mode": "solo",
        f"c{i}_wiz_sel": {}, f"c{i}_wiz_tags": {},
        f"c{i}_char_done": False,  # explicit "เสร็จตัวนี้" flag
    }.items():
        if k not in st.session_state:
            st.session_state[k] = v
    # force reset gender ถ้าระบุ (ป้องกัน gender ค้างจาก session ก่อน)
    if force_gender is not None:
        st.session_state[f"c{i}_gender"] = force_gender

for _ci_init in range(MAX_CHARS):
    _init_char(_ci_init)

try:
    _load_tags_state()
except Exception:
    _logger.debug(f"suppressed exception", exc_info=True)

@st.cache_resource
def _db():
    return get_master_db()
db = _db()

_CT_entries      = ARCHETYPE_PRESETS.get("character_templates", {}).get("entries", [])
_outfit_entries  = ARCHETYPE_PRESETS.get("outfit_templates",    {}).get("entries", [])
_scene_entries   = ARCHETYPE_PRESETS.get("scene_presets",       {}).get("entries", [])
_body_state_ents = ARCHETYPE_PRESETS.get("body_state",          {}).get("entries", [])
_body_addons     = {k: v for k, v in ARCHETYPE_PRESETS.get("body_addons", {}).items()
                    if not k.startswith("_")}
_RRANK = {"sfw": 0, "ecchi": 1, "nsfw": 2}

# ── Quick Preset Cards — คลิกเดียวจบ ────────────────────────────────
# แต่ละ preset = bundle tags ครบเซต (หน้า+รูปร่าง+บุคลิก)
_QUICK_PRESETS: dict = {
    "female": [
        {
            "id": "qp_f_cute",
            "emoji": "🌸",
            "label": "น่ารัก/ใส",
            "desc": "หน้าใส · ผอมบาง · สาวหวาน",
            "rating": "sfw",
            "tags": ["cute face", "bright eyes", "small breasts", "slim", "slender",
                     "innocent expression", "sweet smile", "beautiful", "soft skin",
                     "delicate features", "youthful"],
        },
        {
            "id": "qp_f_elegant",
            "emoji": "👸",
            "label": "หรูหรา/มีคลาส",
            "desc": "สง่างาม · สวยมีออร่า",
            "rating": "sfw",
            "tags": ["beautiful face", "elegant", "long hair", "medium breasts",
                     "slim waist", "refined features", "graceful", "sophisticated",
                     "mature beauty", "confident expression"],
        },
        {
            "id": "qp_f_sexy",
            "emoji": "💋",
            "label": "เซ็กซี่",
            "desc": "นมใหญ่ · เส้นโค้งสวย · ยั่วยวน",
            "rating": "ecchi",
            "tags": ["beautiful face", "long hair", "large breasts",
                     "curvy", "wide hips", "seductive expression",
                     "attractive", "gorgeous", "thick thighs"],
        },
        {
            "id": "qp_f_hot",
            "emoji": "🔥",
            "label": "Hot จัดเต็ม",
            "desc": "นมใหญ่มาก · หีสวย · สะโพกกว้าง",
            "rating": "nsfw",
            "tags": ["beautiful face", "huge breasts", "very busty", "wide hips",
                     "voluptuous", "thick thighs", "seductive", "aroused expression",
                     "perfect body", "stunning figure", "shaved pussy", "smooth"],
        },
        {
            "id": "qp_f_athletic",
            "emoji": "💪",
            "label": "นักกีฬา/ฟิต",
            "desc": "ร่างกายสมส่วน · กระชับ · แข็งแรง",
            "rating": "sfw",
            "tags": ["athletic body", "toned", "fit", "slim waist",
                     "strong", "sporty", "beautiful face", "medium breasts",
                     "lean", "healthy", "active"],
        },
        {
            "id": "qp_f_gyaru",
            "emoji": "💅",
            "label": "สาวแฟชั่น",
            "desc": "เมคอัพเข้ม · เซ็กซี่แบบสตรีท",
            "rating": "ecchi",
            "tags": ["gyaru", "heavy makeup", "long nails", "fashionable",
                     "large breasts", "curvy", "tan skin", "blonde hair",
                     "confident", "stylish"],
        },
    ],
    "male": [
        {
            "id": "qp_m_handsome",
            "emoji": "👔",
            "label": "หนุ่มหล่อ",
            "desc": "หน้าหล่อ · สุภาพบุรุษ",
            "rating": "sfw",
            "tags": ["handsome face", "tall", "slim athletic", "elegant",
                     "sophisticated", "charming smile", "well-groomed", "sharp eyes"],
        },
        {
            "id": "qp_m_muscle",
            "emoji": "💪",
            "label": "หนุ่มกล้าม",
            "desc": "กล้ามใหญ่ · แข็งแกร่ง · หล่อ",
            "rating": "sfw",
            "tags": ["very muscular", "six pack", "broad shoulders",
                     "fit", "athletic build", "chest muscles"],
        },
        {
            "id": "qp_m_pretty",
            "emoji": "🌸",
            "label": "บิโชเน็น",
            "desc": "หน้าตาดี · อ่อนหวาน · เรียว",
            "rating": "sfw",
            "tags": ["pretty boy", "soft features", "feminine face",
                     "beautiful eyes", "slim", "graceful"],
        },
        {
            "id": "qp_m_dominant",
            "emoji": "🦁",
            "label": "ดุดัน/ครอบงำ",
            "desc": "บึกบึน · มีออร่า · หล่อแบบอัลฟ่า",
            "rating": "nsfw",
            "tags": ["burly", "dominant", "powerful build", "intense gaze",
                     "imposing figure", "very muscular", "handsome",
                     "alpha male", "mature"],
        },
        {
            "id": "qp_m_ikemen",
            "emoji": "✨",
            "label": "อิเคเมน 18+",
            "desc": "หล่อเซ็กซี่ · เปิดเผย",
            "rating": "nsfw",
            "tags": ["very muscular", "six pack", "broad shoulders",
                     "aroused male", "fit", "athletic build"],
        },
    ],
    "futa": [
        {
            "id": "qp_ft_sexy",
            "emoji": "💋",
            "label": "ฟิวต้าเซ็กซี่",
            "desc": "นมใหญ่ · เส้นโค้งสวย · ครบเซต",
            "rating": "nsfw",
            "tags": ["futanari", "large breasts", "busty", "curvy", "wide hips",
                     "beautiful face", "seductive expression", "voluptuous",
                     "futa", "erect"],
        },
        {
            "id": "qp_ft_cute",
            "emoji": "🌸",
            "label": "ฟิวต้าน่ารัก",
            "desc": "หน้าใส · ผอมบาง · หวาน",
            "rating": "nsfw",
            "tags": ["futanari", "cute face", "slim", "small breasts",
                     "innocent expression", "futa", "beautiful",
                     "slender", "soft features"],
        },
        {
            "id": "qp_ft_dominant",
            "emoji": "🔥",
            "label": "ฟิวต้าดุดัน",
            "desc": "กล้าม · นมใหญ่ · ครอบงำ",
            "rating": "nsfw",
            "tags": ["futanari", "toned body", "large breasts", "fit",
                     "dominant expression", "futa", "confident", "powerful",
                     "wide hips", "erect"],
        },
    ],
}

def _ci():
    return st.session_state.sp_active_char

def _wiz_resolve(tags):
    # ACTION: MODIFY
    # FILE: pages/03_Style.py
    # FIX: priority-based matching — exact/startswith wins over substring across ALL categories
    # prevents bdy_0193 ("green skin, muscular, veins") from stealing "muscular" keyword
    _ALL_CATS = [
        "character_appearance","character_body","character_hair",
        "character_expression","clothing_outer","clothing_inner",
        "actions_general","actions_intimate","actions_explicit",
        "scene_environment","special_art","special_monster",
        "body_details_female","body_details_male","body_details_futa",
        "fluids_effects",
    ]
    # Build a flat pool once per call to avoid repeated DB hits per category per keyword
    _full_pool = []
    for _cat in _ALL_CATS:
        _full_pool.extend(db.get_tags(category=_cat, include_deprecated=False))

    out = []
    for kw in tags:
        kl = kw.lower().strip()
        if not kl:
            continue
        hit = None
        # Pass 1: exact match (kl == full prompt)
        hit = next((t["id"] for t in _full_pool
                    if kl == t.get("prompt", "").lower()), None)
        # Pass 2: prompt starts with keyword (keyword is the primary tag)
        if not hit:
            hit = next((t["id"] for t in _full_pool
                        if t.get("prompt", "").lower().startswith(f"{kl},")), None)
        # Pass 3: substring — only accept if keyword is NOT embedded after another word
        # i.e. prompt must start with keyword or keyword follows ", " (word boundary)
        # AND the match must be the SHORTEST prompt containing the keyword (most specific)
        if not hit:
            candidates = [
                t for t in _full_pool
                if t.get("prompt", "").lower().startswith(f"{kl},")
                or t.get("prompt", "").lower() == kl
                or f", {kl}," in t.get("prompt", "").lower()
                or t.get("prompt", "").lower().endswith(f", {kl}")
            ]
            if candidates:
                # Prefer shortest prompt → most specific tag, avoids incidental matches
                hit = min(candidates, key=lambda t: len(t.get("prompt", "")))["id"]
        out.append(hit if hit else f"raw:{kl}")
    return out

def _wiz_resolve_char(tags):
    """
    [GAP-MALE FIX] Resolver เฉพาะสำหรับ CHARACTER tags (ไม่ใช่ scene/global)
    ค้นเฉพาะ appearance/body/clothing categories เท่านั้น
    → tags ที่ไม่ match (เช่น "dominant", "intense gaze") จะเป็น raw:tag
    → raw:tag จะผ่าน _build_char_prompt โดยตรง ไม่ถูกกรองโดย _SCENE_CATS filter

    ทำไมต้องแยก: _wiz_resolve ปกติค้น action/scene categories ด้วย
    → "dominant" match act_0060 (actions_intimate) → ถูกกรองออกจาก char section → ชายหาย
    → ใช้ _wiz_resolve_char แทน → "dominant" ไม่ match → raw:dominant → ผ่านได้
    """
    _CHAR_CATS = [
        "character_appearance", "character_body", "character_hair",
        "character_expression", "clothing_outer", "clothing_inner",
        "special_art", "special_monster",
        "body_details_female", "body_details_male", "body_details_futa",
    ]
    _char_pool = []
    for _cat in _CHAR_CATS:
        _char_pool.extend(db.get_tags(category=_cat, include_deprecated=False))

    out = []
    for kw in tags:
        kl = kw.lower().strip()
        if not kl:
            continue
        hit = None
        # Pass 1: exact match
        hit = next((t["id"] for t in _char_pool
                    if kl == t.get("prompt", "").lower()), None)
        # Pass 2: prompt starts with keyword
        if not hit:
            hit = next((t["id"] for t in _char_pool
                        if t.get("prompt", "").lower().startswith(f"{kl},")), None)
        # Pass 3: word-boundary substring (shortest match wins)
        if not hit:
            candidates = [
                t for t in _char_pool
                if t.get("prompt", "").lower().startswith(f"{kl},")
                or t.get("prompt", "").lower() == kl
                or f", {kl}," in t.get("prompt", "").lower()
                or t.get("prompt", "").lower().endswith(f", {kl}")
            ]
            if candidates:
                hit = min(candidates, key=lambda t: len(t.get("prompt", "")))["id"]
        out.append(hit if hit else f"raw:{kl}")
    return out

def _save_global(step_key, tag_list):
    pool = dict(st.session_state.get("wiz_global_pool", {}))
    pool[step_key] = _wiz_resolve(tag_list)
    st.session_state["wiz_global_pool"] = pool

def _save_char(ci, step_key, tag_list):
    pool = dict(st.session_state.get(f"c{ci}_wiz_tags", {}))
    # dedup tag_list ก่อน resolve (ป้องกัน tag ซ้ำในชุดเดียวกัน เช่น topless x2)
    _seen_tl = set(); _dedup_tl = []
    for _tl in tag_list:
        _k = _tl.lower().strip()
        if _k and _k not in _seen_tl: _seen_tl.add(_k); _dedup_tl.append(_tl)
    # [GAP-MALE FIX] ใช้ _wiz_resolve_char แทน _wiz_resolve สำหรับ character tags
    # → ค้นเฉพาะ appearance/body/clothing categories
    # → tags ที่ไม่ match (เช่น "dominant", "intense gaze") จะเป็น raw:tag
    # → raw:tag ผ่าน char section โดยตรง ไม่ถูกกรองโดย _SCENE_CATS
    # (เดิม: _wiz_resolve ค้น action/scene ด้วย → "dominant" match actions_intimate → หาย)
    if step_key == "char":
        pool = {"char": _wiz_resolve_char(_dedup_tl)}
    else:
        pool[step_key] = _wiz_resolve_char(_dedup_tl)
    st.session_state[f"c{ci}_wiz_tags"] = pool

def _global_ids():
    seen = set(); out = []
    for ids in st.session_state.get("wiz_global_pool", {}).values():
        for t in ids:
            if t not in seen: seen.add(t); out.append(t)
    return out

def _char_ids(ci):
    seen = set(); out = []
    for ids in st.session_state.get(f"c{ci}_wiz_tags", {}).values():
        for t in ids:
            if t not in seen: seen.add(t); out.append(t)
    return out

def _char_ids_deduped(ci):
    """เหมือน _char_ids แต่ dedup ที่ระดับ word เพื่อป้องกัน nude, nude ซ้ำ"""
    raw_ids = _char_ids(ci)
    seen_ids = set()
    seen_words = set()   # word-level dedup สำหรับ raw: tags
    out = []
    for tid in raw_ids:
        if tid in seen_ids:
            continue
        seen_ids.add(tid)
        if tid.startswith("raw:"):
            # ตรวจว่า word สำคัญซ้ำไหม (เช่น "nude" ปรากฏแล้วใน raw tag ก่อนหน้า)
            words = {w.strip() for w in tid[4:].split(",") if len(w.strip()) > 2}
            if words & seen_words:   # มีคำซ้ำ → ข้าม
                continue
            seen_words |= words
        out.append(tid)
    return out

def _wiz_commit():
    # [EXCLUSIVE SOURCE] Style Studio เป็น source → ล้าง Tags Studio ก่อน
    # ป้องกัน tags ผสมกันระหว่าง 2 หน้า
    st.session_state["tag_source"] = "style"
    # ล้าง Tags Studio (c{i}_tags) ทุกตัวละคร
    _max_c = st.session_state.get("sp_num_chars", 1)
    for _ci in range(_max_c):
        st.session_state[f"c{_ci}_tags"] = []

    g_ids = _global_ids()
    st.session_state["_wiz_scene_ids"] = g_ids
    st.session_state["sp_scene_tags"] = g_ids   # replace ไม่ใช่ append
    n = st.session_state.get("sp_num_chars", 1)
    for i in range(n):
        st.session_state[f"c{i}_style_tags"] = _char_ids_deduped(i)
    _prev_auto = st.session_state.get("sp_auto_send", True)
    st.session_state["sp_auto_send"] = True
    _sync()
    st.session_state["sp_auto_send"] = _prev_auto
    try:
        persist.save_tags_state()
    except Exception:
        _logger.debug(f"suppressed exception", exc_info=True)

def _wiz_clear():
    st.session_state["wiz_step"] = 0
    st.session_state["wiz_global_sel"] = {}
    st.session_state["wiz_global_pool"] = {}
    st.session_state["wiz_pd_multi"] = set()
    st.session_state["wiz_group_preset"] = None
    st.session_state["wiz_preset_id"] = None
    st.session_state["_wiz_user_acted_step0"] = False  # reset guard
    wiz_ids = set(st.session_state.get("_wiz_scene_ids", []))
    prev_s = list(st.session_state.get("sp_scene_tags", []))
    st.session_state["sp_scene_tags"] = [t for t in prev_s if t not in wiz_ids]
    st.session_state["_wiz_scene_ids"] = []
    # ล้างทุกตัวละครทั้งหมด (ครอบ MAX_CHARS ไม่ใช่แค่ sp_num_chars ปัจจุบัน)
    # → ป้องกัน gender เก่าค้างเมื่อลดจำนวน char หรือ start wizard ใหม่
    for i in range(MAX_CHARS):
        st.session_state[f"c{i}_wiz_sel"] = {}
        st.session_state[f"c{i}_wiz_tags"] = {}      # ← ล้างก่อน
        st.session_state[f"c{i}_style_tags"] = []     # ← ล้างก่อน
        st.session_state[f"c{i}_wiz_ct_multi"] = set()
        st.session_state.pop(f"c{i}_wiz_pd_multi", None)
        st.session_state[f"c{i}_char_done"] = False
        # [BUG FIX] reset gender ทุกครั้งที่ clear → ป้องกัน gender เก่าค้าง (เช่น male จาก session ก่อน)
        st.session_state[f"c{i}_gender"] = "female"
        for gk in ["female_bust","female_body","female_hips","male_build",
                   "nsfw_female_anatomy","nsfw_male_anatomy"]:
            st.session_state.pop(f"c{i}_wiz_body_{gk}", None)
    # [PERSIST] save หลังล้างทุกอย่างเสร็จ → เขียนทับไฟล์ด้วยค่าว่าง
    try:
        persist.save_tags_state()
    except Exception:
        _logger.debug(f"suppressed exception", exc_info=True)

_wstep     = st.session_state.get("wiz_step", 0)
_gsel      = st.session_state.get("wiz_global_sel", {})

# ── Auto-sync rating จาก sp_global_rating (Settings) ─────────────────
_sp_global_rating = st.session_state.get("sp_global_rating", "sfw")  # [BUG2 FIX] default nsfw
if _gsel.get("0") != _sp_global_rating:
    _gsel["0"] = _sp_global_rating
    st.session_state["wiz_global_sel"] = _gsel
    for _ci_ar in range(st.session_state.get("sp_num_chars", 1)):
        st.session_state[f"c{_ci_ar}_rating"] = _sp_global_rating

_maxr      = _RRANK.get(_gsel.get("0", "sfw"), 0)
_num_chars = st.session_state.get("sp_num_chars", 1)

# ── CSS ─────────────────────────────────────────────────────────────
st.markdown("""
<style>
.sec-hdr {
    font-size:.63rem;font-weight:800;letter-spacing:.05em;text-transform:uppercase;
    padding:2px 8px;border-radius:4px;margin:8px 0 4px;display:inline-block;
}
.status-pill {
    display:inline-flex;align-items:center;gap:3px;
    border-radius:20px;padding:2px 9px;font-size:.63rem;font-weight:600;
}
.step-bar{display:flex;gap:0;margin-bottom:10px;}
.step-seg{flex:1;text-align:center;padding:5px 2px;font-size:.6rem;font-weight:600;
           border-top:3px solid transparent;color:#334155;}
.step-seg.done{border-color:#22c55e;color:#4ade80;}
.step-seg.active{border-color:#f97316;color:#fb923c;font-weight:800;}
</style>
""", unsafe_allow_html=True)

def _sec(label, color="#94a3b8", bg="rgba(51,65,85,.25)"):
    st.markdown(f'<div class="sec-hdr" style="background:{bg};color:{color};">{label}</div>',
                unsafe_allow_html=True)

def _next():
    st.session_state["wiz_step"] = _wstep + 1

# ── Mode toggle: Quick Recipe ↔ Full Wizard ──────────────────────────
_qr_mode = st.session_state.get("qr_mode", "quick")
_mt_cols = st.columns([1, 1, 4])
with _mt_cols[0]:
    _qt_type = "primary" if _qr_mode == "quick" else "secondary"
    if st.button("⚡ Quick Recipe", key="mode_quick", use_container_width=True, type=_qt_type,
                 help="เลือกเพศ + เรท → โชว์สูตรสำเร็จคลิกเดียวจบ"):
        st.session_state["qr_mode"] = "quick"; st.rerun()
with _mt_cols[1]:
    _wt_type = "primary" if _qr_mode == "wizard" else "secondary"
    if st.button("🧙 Full Wizard", key="mode_wizard", use_container_width=True, type=_wt_type,
                 help="4 ขั้นตอน: ตั้งค่า → ท่า/ฉาก → ตัวละคร → สรุป"):
        st.session_state["qr_mode"] = "wizard"; st.rerun()
st.markdown('<hr style="margin:4px 0 8px;border-color:rgba(71,85,105,.2);">', unsafe_allow_html=True)

# ── Quick Recipe mode ─────────────────────────────────────────────────
if _qr_mode == "quick":
    render_quick_recipe_panel(
        save_char_fn=_save_char,
        init_char_fn=_init_char,
    )
    st.stop()

# ── Step bar ─────────────────────────────────────────────────────────
_SL = ["① ตั้งค่า", "② ท่า/ฉาก", "③ ตัวละคร", "✅ สรุป"]
_sb = '<div class="step-bar">'
for _si, _sl in enumerate(_SL):
    _cls = "done" if _si < _wstep else ("active" if _si == _wstep else "")
    _sb += f'<div class="step-seg {_cls}">{"✓ " if _si < _wstep else ""}{_sl}</div>'
_sb += '</div>'
st.markdown(_sb, unsafe_allow_html=True)

# ── Header ───────────────────────────────────────────────────────────
_hc = st.columns([6, 1, 1])
with _hc[0]:
    _r_lbl = {"sfw":"🟢 Safe","ecchi":"🟡 15+","nsfw":"🔴 18+"}.get(_gsel.get("0",""),"")
    _mn_now = st.session_state.get("sp_num_chars",1)
    _m_lbl  = {1:"👤 เดี่ยว",2:"👫 คู่"}.get(_mn_now, f"👥 กลุ่ม {_mn_now} คน")
    _pills = ""
    if _r_lbl:
        _pills += f'<span class="status-pill" style="background:rgba(99,102,241,.15);border:1px solid rgba(99,102,241,.3);color:#a5b4fc;">{_r_lbl}</span> '
    _pills += f'<span class="status-pill" style="background:rgba(51,65,85,.3);border:1px solid rgba(71,85,105,.4);color:#94a3b8;">{_m_lbl}</span>'
    st.markdown(f'<div style="display:flex;align-items:center;gap:8px;padding:2px 0 4px;"><span style="font-size:1.05rem;font-weight:900;color:#a5b4fc;">🎭 Style Studio</span>{_pills}</div>',
                unsafe_allow_html=True)
with _hc[1]:
    if _wstep > 0:
        if st.button("◀ ย้อน", key="wb", use_container_width=True):
            _back_step = _wstep - 1
            st.session_state["wiz_step"] = _back_step
            # ย้อนกลับมา step 2 → reset char_done ให้ user แก้ไขได้ใหม่
            if _back_step == 2:
                for _bi in range(st.session_state.get("sp_num_chars", 1)):
                    st.session_state[f"c{_bi}_char_done"] = False
            st.rerun()
with _hc[2]:
    if st.button("🗑 ใหม่", key="wr", use_container_width=True):
        _wiz_clear(); st.rerun()

st.markdown('<hr style="margin:4px 0 8px;border-color:rgba(71,85,105,.2);">', unsafe_allow_html=True)

# ── Status pills ─────────────────────────────────────────────────────
_gids_sum = _global_ids()
_any_char  = any(st.session_state.get(f"c{i}_wiz_tags") for i in range(_num_chars))
if _gids_sum or _any_char:
    _sh = '<div style="display:flex;flex-wrap:wrap;gap:5px;margin-bottom:6px;">'
    if _gids_sum:
        _sh += (f'<span class="status-pill" style="background:rgba(56,189,248,.12);'
                f'border:1px solid rgba(56,189,248,.3);color:#38bdf8;">🌐 ฉาก {len(_gids_sum)} tags</span>')
    for _si2 in range(_num_chars):
        _cnt = len(_char_ids_deduped(_si2))
        _gi  = {"female":"♀️","male":"♂️","futa":"⚧"}.get(
               st.session_state.get(f"c{_si2}_gender","female"),"👤")
        _c   = "#a78bfa" if _cnt else "#475569"
        _bg  = "rgba(167,139,250,.12)" if _cnt else "rgba(51,65,85,.1)"
        _bd  = "rgba(167,139,250,.3)"  if _cnt else "rgba(51,65,85,.2)"
        _sh += (f'<span class="status-pill" style="background:{_bg};border:1px solid {_bd};color:{_c};">'
                f'{"✓" if _cnt else "○"} ตัว{_si2+1}{_gi}{" "+str(_cnt)+" tags" if _cnt else ""}</span>')
    _sh += '</div>'
    st.markdown(_sh, unsafe_allow_html=True)

# ════════════════════════════════════════════════════════════════════
# STEP 0 — Setup: Rating + Mode
# ════════════════════════════════════════════════════════════════════
if _wstep == 0:
    # Auto-advance: เลือกครบทั้ง rating + mode → ไป Step 1 เลย
    # Guard: ต้องมี _wiz_user_acted_step0 จาก user action ใน session นี้เท่านั้น
    # ป้องกัน auto-jump จาก state ที่ restore มาจาก persist
    _has_mode0 = bool(_gsel.get("1")) or (st.session_state.get("sp_num_chars",1) != 1)
    # Rating is always auto-set from sp_global_rating — only need mode to auto-advance
    if _has_mode0 and st.session_state.get("_wiz_user_acted_step0"):
        st.session_state["_wiz_user_acted_step0"] = False
        st.session_state["wiz_step"] = 1; st.rerun()

    _sec("🎚 เรทติ้ง (Rating)", "#a5b4fc", "rgba(99,102,241,.12)")
    # ── เรทติ้งถูกกำหนดจากหน้า Settings (เป็นเรทหลักของทั้งระบบ) ──
    _r_now = _gsel.get("0", "sfw")
    _r_color = {"sfw": "#4ade80", "ecchi": "#fbbf24", "nsfw": "#f87171"}.get(_r_now, "#4ade80")
    _r_label = {"sfw": "🟢 Safe · ปลอดภัย", "ecchi": "🟡 15+ · เซ็กซี่ไม่ถึงโป้", "nsfw": "🔴 18+ · จัดเต็มอิสระ"}.get(_r_now, _r_now)
    _r_icon  = {"sfw": "🟢", "ecchi": "🟡", "nsfw": "🔴"}.get(_r_now, "🟢")
    _r_desc  = {"sfw": "ห้าม: เปลือย, โป๊, เซ็กซ์", "ecchi": "อนุญาต: สยิว, ชุดโป๊ | ห้าม: เปลือย, เซ็กซ์", "nsfw": "อนุญาตทุกอย่างรวม explicit"}.get(_r_now, "")
    st.markdown(
        f'<div style="padding:10px 14px;border-radius:10px;border:2px solid {_r_color};'
        f'background:rgba(0,0,0,.15);display:flex;align-items:center;gap:10px;margin-bottom:8px;">'
        f'<span style="font-size:1.3rem;">{_r_icon}</span>'
        f'<div><div style="font-size:.85rem;font-weight:800;color:{_r_color};">{_r_label}</div>'
        f'<div style="font-size:.62rem;color:#94a3b8;">{_r_desc}</div>'
        f'<div style="font-size:.58rem;color:#64748b;margin-top:2px;">💡 เปลี่ยน rating ได้ที่หน้า <b>⚙️ Settings</b></div></div>'
        f'</div>',
        unsafe_allow_html=True
    )
    st.markdown('<div style="height:10px;"></div>', unsafe_allow_html=True)
    _sec("👥 โหมดฉาก", "#a5b4fc", "rgba(99,102,241,.12)")
    _MOPTS = [
        ("solo",  "👤","เดี่ยว",1,"#94a3b8","rgba(148,163,184,.10)","rgba(148,163,184,.35)"),
        ("couple","👫","คู่",   2,"#c4b5fd","rgba(196,181,253,.10)","rgba(196,181,253,.35)"),
        ("group", "👥","กลุ่ม",3,"#86efac","rgba(134,239,172,.10)","rgba(134,239,172,.35)"),
    ]
    _cur_n = st.session_state.get("sp_num_chars",1)
    _mc = st.columns(3)
    for _mi, (_mid, _mic, _ml, _mn, _mcc, _mbg, _mbr) in enumerate(_MOPTS):
        with _mc[_mi]:
            _cur_m = (_cur_n == _mn) or (_mn == 3 and _cur_n >= 3)
            st.markdown(
                f'<div style="padding:10px 6px;border-radius:10px;text-align:center;'
                f'background:{_mbg};border:2px solid {_mcc if _cur_m else _mbr};margin-bottom:4px;">'
                f'<div style="font-size:1.6rem;">{_mic}</div>'
                f'<div style="font-size:.8rem;font-weight:800;color:{_mcc};">{_ml}</div>'
                f'</div>', unsafe_allow_html=True)
            _m_locked = bool(_gsel.get("1")) and not _cur_m
            if st.button("🔒 ล็อกแล้ว" if _m_locked else ("✅ เลือกอยู่" if _cur_m else "เลือก"),
                         key=f"m0_{_mid}", use_container_width=True,
                         type="primary" if _cur_m else "secondary",
                         disabled=_m_locked):
                st.session_state["sp_num_chars"] = _mn
                _gsel["1"] = _mid
                st.session_state["wiz_global_sel"] = _gsel
                # [BUG FIX] force reset gender = female ทุก char เมื่อเปลี่ยน mode
                # ป้องกัน gender ค้างจาก preset ชายในรอบก่อน → ชายมายืนโชว์คนเดียว
                for _ci_n in range(_mn): _init_char(_ci_n, force_gender="female")
                # [GAP2 FIX] reset BREAK flag เมื่อเปลี่ยน mode → บังคับ rebuild prompt
                st.session_state["_prompt_is_break"] = False
                st.session_state["_wiz_user_acted_step0"] = True
                st.rerun()

    # ปุ่มเปลี่ยนโหมด (unlock)
    if _gsel.get("1"):
        _mc_chg = st.columns([3,1])
        with _mc_chg[1]:
            if st.button("🔄 เปลี่ยน", key="m0_unlock", help="เลือกโหมดใหม่"):
                _gsel.pop("1", None)
                st.session_state["wiz_global_sel"] = _gsel
                st.session_state["sp_num_chars"] = 1
                # [GAP2 FIX] reset BREAK flag เมื่อ unlock → solo ต้องไม่ใช้ BREAK pipeline
                st.session_state["_prompt_is_break"] = False
                st.rerun()
    if _cur_n >= 3:
        if MAX_CHARS > 3:
            _nc_adj = st.slider("จำนวนในกลุ่ม", 3, MAX_CHARS, _cur_n, key="sl_nc0")
        else:
            # MAX_CHARS == 3 → slider min==max จะ crash, แสดง label แทน
            st.info(f"🔢 กลุ่ม {MAX_CHARS} ตัวละคร (สูงสุด)")
            _nc_adj = MAX_CHARS
        if _nc_adj != _cur_n:
            st.session_state["sp_num_chars"] = _nc_adj
            _gsel["1"] = "group"
            st.session_state["wiz_global_sel"] = _gsel
            for _ci_n in range(_nc_adj): _init_char(_ci_n)
            # [GAP2 FIX] reset BREAK flag เมื่อปรับจำนวน group → บังคับ rebuild prompt
            st.session_state["_prompt_is_break"] = False
            st.rerun()

    st.markdown('<div style="height:8px;"></div>', unsafe_allow_html=True)
    # Mode considered selected if gsel["1"] set OR sp_num_chars was changed from default
    _has_mode0 = bool(_gsel.get("1")) or (_cur_n != 1)
    _ready0 = _has_mode0  # rating is always auto-set from Settings
    if st.button("ไปต่อ → เลือกท่า/ฉาก ▶" if _ready0 else "⚠️ เลือก โหมดฉาก ก่อน",
                 key="s0_next", use_container_width=True,
                 type="primary" if _ready0 else "secondary",
                 disabled=not _ready0):
        _next(); st.rerun()

# ════════════════════════════════════════════════════════════════════
# STEP 1 — ท่า / ฉาก (ตามโหมด)
# ════════════════════════════════════════════════════════════════════
elif _wstep == 1:
    _nc1   = st.session_state.get("sp_num_chars",1)
    _mode1 = "group" if _nc1 >= 3 else "couple" if _nc1 == 2 else "solo"
    _ml1   = {"solo":"👤 เดี่ยว","couple":"👫 คู่","group":"👥 กลุ่ม"}.get(_mode1,"")
    st.markdown(
        f'<div style="font-size:.78rem;font-weight:800;color:#a5b4fc;margin-bottom:6px;">'
        f'② ท่า / ฉาก — {_ml1}'
        f'<span style="font-size:.6rem;color:#64748b;font-weight:400;margin-left:8px;">'
        f'ท่า=เลือก 1 ท่า · สถานที่=เลือก 1 แห่ง · ⛓️=หลายได้ · กดข้ามได้ถ้าไม่ต้องการ</span></div>',
        unsafe_allow_html=True)

    # ── ล็อก section ตามโหมดเท่านั้น (solo=เดี่ยว, couple=คู่, group=กลุ่ม)
    # Rating filter ทำงานแยกผ่าน _maxr — section ที่แสดงต้องตรงโหมดที่เลือก
    _ACT1 = {
        "solo":   {"🌸 เดี่ยว (ปลอดภัย)","🟡 เดี่ยว (เซ็กซี่)","🔞 เดี่ยว (18+)","📍 สถานที่ / ฉาก"},
        "couple": {"👫 ท่าคู่รัก","⛓️ อำนาจ / ควบคุม","📍 สถานที่ / ฉาก"},
        "group":  {"👥 ท่ากลุ่ม","⛓️ อำนาจ / ควบคุม","📍 สถานที่ / ฉาก"},
    }
    _allowed1  = _ACT1.get(_mode1, {"🌸 Solo SFW"})
    _MULTI_A1  = {"⛓️ อำนาจ / ควบคุม"}
    _pose_s1   = _gsel.get("2_pose")
    _place_s1  = _gsel.get("2_place")
    _pd_set1: set = set(st.session_state.get("wiz_pd_multi", set()))

    _sc_vis1 = [e for e in _scene_entries
                if _RRANK.get(e.get("rating","sfw"),0) <= _maxr
                and e.get("section","") in _allowed1]
    _sc_secs1: dict = {}
    for _e in _sc_vis1: _sc_secs1.setdefault(_e.get("section",""),[]).append(_e)

    _SCOL1 = {
        "🌸 เดี่ยว (ปลอดภัย)":         ("#fbcfe8","rgba(244,114,182,.10)"),
        "🟡 เดี่ยว (เซ็กซี่)":       ("#fde68a","rgba(245,158,11,.10)"),
        "🔞 เดี่ยว (18+)":        ("#fca5a5","rgba(239,68,68,.10)"),
        "👫 ท่าคู่รัก": ("#c4b5fd","rgba(139,92,246,.10)"),
        "👥 ท่ากลุ่ม":   ("#86efac","rgba(34,197,94,.10)"),
        "📍 สถานที่ / ฉาก":   ("#7dd3fc","rgba(56,189,248,.10)"),
        "⛓️ อำนาจ / ควบคุม":    ("#94a3b8","rgba(100,116,139,.10)"),
    }
    for _sec1n, _ents1 in _sc_secs1.items():
        _c1, _bg1 = _SCOL1.get(_sec1n,("#94a3b8","rgba(51,65,85,.10)"))
        _is_pd1   = _sec1n in _MULTI_A1
        _is_pl1   = "สถานที่" in _sec1n
        _sec(f"{_sec1n}{chr(160)}" + ("· หลายได้" if _is_pd1 else "· เลือก 1"), _c1, _bg1)
        _nc1c = 4 if _mode1 in ("couple","group") else 3
        for _rs1 in range(0,len(_ents1),_nc1c):
            _ri1 = _ents1[_rs1:_rs1+_nc1c]
            _ec1 = st.columns(_nc1c)
            for _ei1, _ent1 in enumerate(_ri1):
                with _ec1[_ei1]:
                    _eid1 = _ent1["id"]
                    _act1 = (_eid1 in _pd_set1 if _is_pd1
                             else (_place_s1==_eid1 if _is_pl1 else _pose_s1==_eid1))
                    if st.button(("✅ "+_ent1["label"]) if _act1 else _ent1["label"],
                                 key=f"w1_{_eid1}", use_container_width=True,
                                 type="primary" if _act1 else "secondary",
                                 help=", ".join(_ent1.get("tags",[])[:3])):
                        if _is_pd1:
                            if _act1: _pd_set1.discard(_eid1)
                            else: _pd_set1.add(_eid1)
                            st.session_state["wiz_pd_multi"] = _pd_set1
                        elif _is_pl1:
                            _gsel["2_place"] = None if _act1 else _eid1
                            st.session_state["wiz_global_sel"] = _gsel
                        else:
                            _gsel["2_pose"] = None if _act1 else _eid1
                            st.session_state["wiz_global_sel"] = _gsel
                        st.rerun()

    _ptags1 = []
    if _gsel.get("2_pose"):
        _pe1 = next((x for x in _scene_entries if x["id"]==_gsel["2_pose"]),None)
        if _pe1: _ptags1 += _pe1.get("tags",[])
    if _gsel.get("2_place"):
        _ple1 = next((x for x in _scene_entries if x["id"]==_gsel["2_place"]),None)
        if _ple1: _ptags1 += _ple1.get("tags",[])
    for _pdid1 in _pd_set1:
        _pde1 = next((x for x in _scene_entries if x["id"]==_pdid1),None)
        if _pde1: _ptags1 += _pde1.get("tags",[])
    if _ptags1: _save_global("pose", _ptags1)

    _n_sel1 = (1 if _pose_s1 else 0)+(1 if _place_s1 else 0)+len(_pd_set1)
    st.markdown('<div style="height:6px;"></div>', unsafe_allow_html=True)
    if st.button(
        f"ไปต่อ → ตัวละคร {'('+str(_n_sel1)+' เลือก)' if _n_sel1 else '(ข้ามได้)'} ▶",
        key="s1_next", type="primary" if _n_sel1 else "secondary"
    ):
        _next(); st.rerun()

# ════════════════════════════════════════════════════════════════════
# STEP 2 — ตัวละคร (แสดงทุกตัวพร้อมกัน ไม่ต้องสลับ tab)
# ════════════════════════════════════════════════════════════════════
# ════════════════════════════════════════════════════════════════════
# STEP 2 — สูตรสำเร็จ คลิกเดียวจบ (ทุก mode: solo/couple/group)
# ════════════════════════════════════════════════════════════════════
elif _wstep == 2:

    # ── Preset Library ───────────────────────────────────────────────
    # format: chars = list ของ dict ต่อตัวละคร
    #   ถ้า num_chars > len(chars) → ใช้ตัวสุดท้ายซ้ำ
    #   mode: "solo" | "couple" | "group" | "any" (ใช้ได้ทุก mode)
    # ─────────────────────────────────────────────────────────────────
    _PRESETS = [

        # ════════════════════════════════════════════════════════════
        # 👩 หญิง — SFW
        # ════════════════════════════════════════════════════════════
        {"id":"f_cute",      "cat":"👩 หญิง","rating":"sfw",   "mode":"any",
         "emoji":"🌸", "label":"สาวน่ารัก",     "desc":"หน้าใส · ผอมบาง · หวาน",
         "chars":[{"gender":"female","tags":["cute face","bright eyes","slim","slender","innocent expression","sweet smile","beautiful","soft skin","delicate features","youthful"]}]},

        {"id":"f_elegant",   "cat":"👩 หญิง","rating":"sfw",   "mode":"any",
         "emoji":"👸", "label":"สาวหรูหรา",     "desc":"สง่างาม · สวยมีออร่า · คลาส",
         "chars":[{"gender":"female","tags":["beautiful face","elegant","long hair","medium breasts","slim waist","refined features","graceful","sophisticated","mature beauty","confident expression"]}]},

        {"id":"f_athletic",  "cat":"👩 หญิง","rating":"sfw",   "mode":"any",
         "emoji":"💪", "label":"สาวนักกีฬา",   "desc":"ฟิต · แข็งแรง · สมส่วน",
         "chars":[{"gender":"female","tags":["athletic body","toned","fit","slim waist","strong","sporty","beautiful face","medium breasts","lean","healthy","active"]}]},

        {"id":"f_gyaru",     "cat":"👩 หญิง","rating":"sfw",   "mode":"any",
         "emoji":"💅", "label":"สาวแฟชั่น",    "desc":"เมคอัพเข้ม · สตรีทสไตล์",
         "chars":[{"gender":"female","tags":["gyaru","heavy makeup","long nails","fashionable","tan skin","blonde hair","confident","stylish","slim"]}]},

        {"id":"f_office",    "cat":"👩 หญิง","rating":"sfw",   "mode":"any",
         "emoji":"💼", "label":"สาวออฟฟิศ",    "desc":"สุภาพ · มืออาชีพ · มีสไตล์",
         "chars":[{"gender":"female","tags":["beautiful face","professional","office lady","slim","elegant","suit","confident expression","well-groomed","mature"]}]},

        {"id":"f_school",    "cat":"👩 หญิง","rating":"sfw",   "mode":"any",
         "emoji":"🎒", "label":"สาวนักเรียน",  "desc":"ยูนิฟอร์ม · น่ารัก · วัยรุ่น",
         "chars":[{"gender":"female","tags":["cute face","school uniform","young","slim","bright eyes","innocent","beautiful","student"]}]},

        {"id":"f_idol",      "cat":"👩 หญิง","rating":"sfw",   "mode":"any",
         "emoji":"⭐", "label":"สาวไอดอล",     "desc":"น่ารักสดใส · สาวเกาหลีสไตล์",
         "chars":[{"gender":"female","tags":["cute face","idol","kpop style","slim","bright smile","beautiful eyes","fashionable","youthful","charming"]}]},

        {"id":"f_warrior",   "cat":"👩 หญิง","rating":"sfw",   "mode":"any",
         "emoji":"⚔️", "label":"นักรบหญิง",    "desc":"แข็งแกร่ง · มีพลัง · ดุดัน",
         "chars":[{"gender":"female","tags":["warrior","strong","toned body","confident","fierce expression","athletic","beautiful face","determined"]}]},

        # ════════════════════════════════════════════════════════════
        # 👩 หญิง — Ecchi
        # ════════════════════════════════════════════════════════════
        {"id":"f_sexy",      "cat":"👩 หญิง","rating":"ecchi", "mode":"any",
         "emoji":"💋", "label":"สาวเซ็กซี่",   "desc":"นมใหญ่ · เส้นโค้งสวย · ยั่วยวน",
         "chars":[{"gender":"female","tags":["beautiful face","long hair","large breasts","curvy","wide hips","seductive expression","attractive","gorgeous","thick thighs"]}]},

        {"id":"f_bikini",    "cat":"👩 หญิง","rating":"ecchi", "mode":"any",
         "emoji":"👙", "label":"สาวบิกินี่",   "desc":"ว่ายน้ำ · ชายหาด · เซ็กซี่",
         "chars":[{"gender":"female","tags":["beautiful face","bikini","large breasts","curvy","tan skin","beach","slim waist","attractive","seductive"]}]},

        {"id":"f_maid_e",    "cat":"👩 หญิง","rating":"ecchi", "mode":"any",
         "emoji":"🧹", "label":"สาวแม่บ้านเซ็กซี่","desc":"ชุดแม่บ้านสั้น · นมใหญ่",
         "chars":[{"gender":"female","tags":["beautiful face","maid outfit","large breasts","curvy","seductive","attractive","short skirt","thighhighs"]}]},

        {"id":"f_bunny",     "cat":"👩 หญิง","rating":"ecchi", "mode":"any",
         "emoji":"🐰", "label":"สาวบันนี่",    "desc":"ชุดกระต่าย · เซ็กซี่",
         "chars":[{"gender":"female","tags":["beautiful face","bunny girl","bunny ears","large breasts","curvy","leotard","seductive expression","attractive","long legs"]}]},

        # ════════════════════════════════════════════════════════════
        # 👩 หญิง — NSFW
        # ════════════════════════════════════════════════════════════
        {"id":"f_hot",       "cat":"👩 หญิง","rating":"nsfw",  "mode":"any",
         "emoji":"🔥", "label":"Hot จัดเต็ม",  "desc":"นมใหญ่มาก · ครบเซต",
         "chars":[{"gender":"female","tags":["beautiful face","huge breasts","very busty","wide hips","voluptuous","thick thighs","seductive","aroused expression","perfect body","shaved pussy","smooth"]}]},

        {"id":"f_nude",      "cat":"👩 หญิง","rating":"nsfw",  "mode":"any",
         "emoji":"🌹", "label":"สาวเปลือย",    "desc":"นู้ด · สวย · เซ็กซี่",
         "chars":[{"gender":"female","tags":["beautiful face","nude","large breasts","curvy","wide hips","seductive","perfect body","smooth skin","attractive"]}]},

        {"id":"f_ahegao",    "cat":"👩 หญิง","rating":"nsfw",  "mode":"any",
         "emoji":"😵", "label":"อาเฮกาโอ",     "desc":"หน้าสุขสุด · เสียวสุด",
         "chars":[{"gender":"female","tags":["beautiful face","ahegao","large breasts","curvy","nude","aroused","rolling eyes","tongue out","drooling","ecstasy"]}]},

        {"id":"f_milf",      "cat":"👩 หญิง","rating":"nsfw",  "mode":"any",
         "emoji":"👩", "label":"สาว MILF",      "desc":"เซ็กซี่สาวผู้ใหญ่ · นมใหญ่",
         "chars":[{"gender":"female","tags":["mature woman","beautiful face","large breasts","curvy","wide hips","seductive","confident","voluptuous","milf"]}]},

        # ════════════════════════════════════════════════════════════
        # 👨 ชาย — SFW
        # ════════════════════════════════════════════════════════════
        {"id":"m_handsome",  "cat":"👨 ชาย","rating":"sfw",   "mode":"any",
         "emoji":"👔", "label":"หนุ่มหล่อ",     "desc":"หน้าหล่อ · สุภาพบุรุษ",
         "chars":[{"gender":"male","tags":["handsome face","tall","slim athletic","elegant","sophisticated","charming smile","well-groomed","sharp eyes"]}]},

        {"id":"m_muscle",    "cat":"👨 ชาย","rating":"sfw",   "mode":"any",
         "emoji":"💪", "label":"หนุ่มกล้าม",   "desc":"กล้ามใหญ่ · แข็งแกร่ง",
         "chars":[{"gender":"male","tags":["very muscular","six pack","broad shoulders","fit","athletic build","chest muscles","handsome face","strong"]}]},

        {"id":"m_pretty",    "cat":"👨 ชาย","rating":"sfw",   "mode":"any",
         "emoji":"🌸", "label":"บิโชเน็น",      "desc":"หน้าตาดี · อ่อนหวาน · เรียว",
         "chars":[{"gender":"male","tags":["pretty boy","soft features","feminine face","beautiful eyes","slim","graceful","handsome"]}]},

        {"id":"m_bad",       "cat":"👨 ชาย","rating":"sfw",   "mode":"any",
         "emoji":"🏍️", "label":"หนุ่มแบด",     "desc":"เท่ · ดุ · มีออร่า",
         "chars":[{"gender":"male","tags":["handsome face","bad boy","leather jacket","muscular","intense gaze","tattoo","confident","edgy"]}]},

        {"id":"m_suit",      "cat":"👨 ชาย","rating":"sfw",   "mode":"any",
         "emoji":"🤵", "label":"หนุ่มสูท",      "desc":"ชุดสูท · CEO · มีคลาส",
         "chars":[{"gender":"male","tags":["handsome face","business suit","tall","elegant","sophisticated","confident expression","mature","sharp eyes"]}]},

        # ════════════════════════════════════════════════════════════
        # 👨 ชาย — NSFW
        # ════════════════════════════════════════════════════════════
        {"id":"m_dominant",  "cat":"👨 ชาย","rating":"nsfw",  "mode":"any",
         "emoji":"🦁", "label":"ดุดัน/ครอบงำ", "desc":"บึกบึน · มีออร่า · อัลฟ่า",
         "chars":[{"gender":"male","tags":["burly","dominant","powerful build","intense gaze","imposing figure","very muscular","handsome","alpha male","mature"]}]},

        {"id":"m_ikemen",    "cat":"👨 ชาย","rating":"nsfw",  "mode":"any",
         "emoji":"✨", "label":"อิเคเมน 18+",  "desc":"หล่อเซ็กซี่ · เปิดเผย",
         "chars":[{"gender":"male","tags":["very muscular","six pack","broad shoulders","aroused male","fit","athletic build","handsome face","nude"]}]},

        # ════════════════════════════════════════════════════════════
        # ⚧ ฟิวต้า — NSFW
        # ════════════════════════════════════════════════════════════
        {"id":"ft_sexy",     "cat":"⚧ ฟิวต้า","rating":"nsfw", "mode":"any",
         "emoji":"💋", "label":"ฟิวต้าเซ็กซี่", "desc":"นมใหญ่ · เส้นโค้งสวย · ครบเซต",
         "chars":[{"gender":"futa","tags":["futanari","large breasts","busty","curvy","wide hips","beautiful face","seductive expression","voluptuous","futa","erect"]}]},

        {"id":"ft_cute",     "cat":"⚧ ฟิวต้า","rating":"nsfw", "mode":"any",
         "emoji":"🌸", "label":"ฟิวต้าน่ารัก",  "desc":"หน้าใส · ผอมบาง · หวาน",
         "chars":[{"gender":"futa","tags":["futanari","cute face","slim","small breasts","innocent expression","futa","beautiful","slender","soft features"]}]},

        {"id":"ft_dominant", "cat":"⚧ ฟิวต้า","rating":"nsfw", "mode":"any",
         "emoji":"🔥", "label":"ฟิวต้าดุดัน",   "desc":"กล้าม · นมใหญ่ · ครอบงำ",
         "chars":[{"gender":"futa","tags":["futanari","toned body","large breasts","fit","dominant expression","futa","confident","powerful","erect"]}]},

        # ════════════════════════════════════════════════════════════
        # 👫 คู่รัก — SFW
        # ════════════════════════════════════════════════════════════
        {"id":"cp_sweet",    "cat":"👫 คู่รัก","rating":"sfw",  "mode":"couple",
         "emoji":"💑", "label":"คู่รักหวาน",    "desc":"สาวน่ารัก + หนุ่มหล่อ",
         "chars":[
             {"gender":"female","tags":["cute face","slim","sweet smile","beautiful","youthful","long hair"]},
             {"gender":"male",  "tags":["handsome face","tall","charming smile","elegant","well-groomed"]},
         ]},

        {"id":"cp_elegant",  "cat":"👫 คู่รัก","rating":"sfw",  "mode":"couple",
         "emoji":"💍", "label":"คู่หรูหรา",     "desc":"สาวสวย + หนุ่มสูท",
         "chars":[
             {"gender":"female","tags":["beautiful face","elegant","long hair","medium breasts","graceful","sophisticated"]},
             {"gender":"male",  "tags":["handsome face","business suit","tall","sophisticated","confident","mature"]},
         ]},

        {"id":"cp_yuri",     "cat":"👫 คู่รัก","rating":"sfw",  "mode":"couple",
         "emoji":"🌸🌸","label":"ยูริ SFW",     "desc":"สาว 2 คน · น่ารัก · อบอุ่น",
         "chars":[
             {"gender":"female","tags":["cute face","slim","sweet smile","beautiful","youthful"]},
             {"gender":"female","tags":["cute face","elegant","long hair","graceful","beautiful"]},
         ]},

        {"id":"cp_yaoi",     "cat":"👫 คู่รัก","rating":"sfw",  "mode":"couple",
         "emoji":"👬", "label":"ยาโออิ SFW",   "desc":"หนุ่ม 2 คน · หล่อ · น่ารัก",
         "chars":[
             {"gender":"male","tags":["pretty boy","soft features","slim","beautiful eyes","gentle"]},
             {"gender":"male","tags":["handsome face","tall","charming","elegant","mature"]},
         ]},

        # ════════════════════════════════════════════════════════════
        # 👫 คู่รัก — Ecchi / NSFW
        # ════════════════════════════════════════════════════════════
        {"id":"cp_sexy_mf",  "cat":"👫 คู่รัก","rating":"ecchi","mode":"couple",
         "emoji":"💋", "label":"คู่เซ็กซี่",    "desc":"สาวเซ็กซี่ + หนุ่มกล้าม",
         "chars":[
             {"gender":"female","tags":["beautiful face","large breasts","curvy","wide hips","seductive","attractive","thick thighs"]},
             {"gender":"male",  "tags":["very muscular","six pack","broad shoulders","handsome face","fit"]},
         ]},

        {"id":"cp_yuri_e",   "cat":"👫 คู่รัก","rating":"ecchi","mode":"couple",
         "emoji":"💕", "label":"ยูริเซ็กซี่",   "desc":"สาว 2 คน · เซ็กซี่",
         "chars":[
             {"gender":"female","tags":["beautiful face","large breasts","curvy","seductive expression","attractive"]},
             {"gender":"female","tags":["beautiful face","large breasts","curvy","seductive","gorgeous"]},
         ]},

        {"id":"cp_nsfw_mf",  "cat":"👫 คู่รัก","rating":"nsfw", "mode":"couple",
         "emoji":"🔥", "label":"คู่ Hot 18+",   "desc":"สาว Hot + หนุ่มโชว์",
         "chars":[
             {"gender":"female","tags":["beautiful face","huge breasts","very busty","wide hips","aroused expression","shaved pussy","smooth","nude"]},
             {"gender":"male",  "tags":["very muscular","six pack","aroused male","dominant","fit","handsome face"]},
         ]},

        {"id":"cp_futa_f",   "cat":"👫 คู่รัก","rating":"nsfw", "mode":"couple",
         "emoji":"⚧💋","label":"ฟิวต้า+สาว",   "desc":"ฟิวต้าเซ็กซี่ + สาวสวย",
         "chars":[
             {"gender":"futa",  "tags":["futanari","large breasts","curvy","erect","seductive","beautiful face"]},
             {"gender":"female","tags":["beautiful face","slim","nude","aroused expression","attractive"]},
         ]},

        # ════════════════════════════════════════════════════════════
        # 👥 กลุ่ม — SFW
        # ════════════════════════════════════════════════════════════
        {"id":"grp_3f_cute",     "cat":"👥 กลุ่ม","rating":"sfw",  "mode":"group",
         "emoji":"🌸🌸🌸","label":"3 สาวน่ารัก",  "desc":"ทุกตัวใส · หวาน · ผอม",
         "chars":[
             {"gender":"female","tags":["cute face","bright eyes","slim","innocent expression","sweet smile","beautiful","youthful"]},
             {"gender":"female","tags":["cute face","bright eyes","small breasts","slim","slender","sweet smile","delicate features"]},
             {"gender":"female","tags":["cute face","slim","slender","sweet smile","beautiful","youthful","innocent"]},
         ]},

        {"id":"grp_3f_elegant",  "cat":"👥 กลุ่ม","rating":"sfw",  "mode":"group",
         "emoji":"👸👸👸","label":"3 สาวหรูหรา", "desc":"สง่างาม · สวยมีคลาส",
         "chars":[
             {"gender":"female","tags":["beautiful face","elegant","long hair","medium breasts","graceful","sophisticated","confident expression"]},
             {"gender":"female","tags":["beautiful face","elegant","long hair","refined features","graceful","sophisticated"]},
             {"gender":"female","tags":["beautiful face","elegant","medium breasts","slim waist","graceful","mature beauty"]},
         ]},

        {"id":"grp_mix_sfw",     "cat":"👥 กลุ่ม","rating":"sfw",  "mode":"group",
         "emoji":"👩‍❤️‍👨","label":"ผสม หญิง+ชาย",  "desc":"สาวสวย + หนุ่มหล่อ + อีกคน",
         "chars":[
             {"gender":"female","tags":["beautiful face","elegant","long hair","medium breasts","graceful","attractive"]},
             {"gender":"male",  "tags":["handsome face","tall","slim athletic","sophisticated","charming smile","sharp eyes"]},
             {"gender":"female","tags":["cute face","bright eyes","slim","sweet smile","beautiful","youthful"]},
         ]},

        {"id":"grp_3m_sfw",      "cat":"👥 กลุ่ม","rating":"sfw",  "mode":"group",
         "emoji":"👔👔👔","label":"3 หนุ่มหล่อ", "desc":"หน้าหล่อ · สุภาพ · มีสไตล์",
         "chars":[
             {"gender":"male","tags":["handsome face","tall","slim athletic","sophisticated","charming smile","sharp eyes"]},
             {"gender":"male","tags":["handsome face","tall","athletic build","charming smile","well-groomed","confident"]},
             {"gender":"male","tags":["handsome face","slim athletic","elegant","charming smile","sharp eyes"]},
         ]},

        # ════════════════════════════════════════════════════════════
        # 👥 กลุ่ม — Ecchi / NSFW
        # ════════════════════════════════════════════════════════════
        {"id":"grp_3f_sexy",     "cat":"👥 กลุ่ม","rating":"ecchi","mode":"group",
         "emoji":"💋💋💋","label":"3 สาวเซ็กซี่", "desc":"นมใหญ่ · โค้งสวย · ยั่วยวน",
         "chars":[
             {"gender":"female","tags":["beautiful face","long hair","large breasts","curvy","wide hips","seductive expression","attractive","thick thighs"]},
             {"gender":"female","tags":["beautiful face","large breasts","curvy","wide hips","seductive expression","attractive"]},
             {"gender":"female","tags":["beautiful face","long hair","large breasts","curvy","seductive expression","gorgeous"]},
         ]},

        {"id":"grp_mix_sexy",    "cat":"👥 กลุ่ม","rating":"ecchi","mode":"group",
         "emoji":"💋♂️💋","label":"ผสม Sexy",    "desc":"สาวเซ็กซี่ + หนุ่มกล้าม",
         "chars":[
             {"gender":"female","tags":["beautiful face","large breasts","curvy","wide hips","seductive expression","thick thighs"]},
             {"gender":"male",  "tags":["very muscular","six pack","broad shoulders","fit","athletic build","handsome face"]},
             {"gender":"female","tags":["beautiful face","large breasts","curvy","seductive expression","gorgeous"]},
         ]},

        {"id":"grp_3f_hot",      "cat":"👥 กลุ่ม","rating":"nsfw", "mode":"group",
         "emoji":"🔥🔥🔥","label":"3 สาว Hot",   "desc":"นมใหญ่มาก · ครบเซต",
         "chars":[
             {"gender":"female","tags":["beautiful face","huge breasts","very busty","wide hips","voluptuous","thick thighs","seductive","aroused expression","shaved pussy","smooth"]},
             {"gender":"female","tags":["beautiful face","huge breasts","very busty","wide hips","voluptuous","thick thighs","seductive","smooth"]},
             {"gender":"female","tags":["beautiful face","large breasts","busty","wide hips","seductive","aroused expression","shaved pussy"]},
         ]},

        {"id":"grp_orgy",        "cat":"👥 กลุ่ม","rating":"nsfw", "mode":"group",
         "emoji":"🔥♾️","label":"กลุ่ม NSFW",    "desc":"ผสม · ครบเซต · 18+",
         "chars":[
             {"gender":"female","tags":["beautiful face","huge breasts","aroused expression","nude","shaved pussy","smooth"]},
             {"gender":"male",  "tags":["very muscular","six pack","aroused male","dominant","fit"]},
             {"gender":"female","tags":["beautiful face","large breasts","aroused expression","nude","seductive"]},
         ]},
    ]

    # ── Filter by mode and rating ─────────────────────────────────────
    _eff_mode2 = "group" if _num_chars >= 3 else "couple" if _num_chars == 2 else "solo"
    _presets_vis = [
        p for p in _PRESETS
        if _RRANK.get(p["rating"], 0) <= _maxr
        and (p["mode"] == "any" or p["mode"] == _eff_mode2)
    ]

    # ── Categories ───────────────────────────────────────────────────
    _all_cats = list(dict.fromkeys(p["cat"] for p in _presets_vis))

    # ── Selected preset ───────────────────────────────────────────────
    _sel_pid = st.session_state.get("wiz_preset_id")

    # ── Header ───────────────────────────────────────────────────────
    _mode_label = {"solo":"1 ตัว","couple":"2 ตัว","group":f"{_num_chars} ตัว"}.get(_eff_mode2,"")
    st.markdown(
        f'<div style="font-size:.8rem;font-weight:800;color:#a5b4fc;margin-bottom:4px;">'
        f'③ เลือกสูตรสำเร็จ ({_mode_label})'
        f'<span style="font-size:.6rem;color:#64748b;font-weight:400;margin-left:8px;">'
        f'คลิกเดียวจบ — apply ทุกตัวละครพร้อมกัน</span></div>',
        unsafe_allow_html=True)

    # ── Tabs by category ─────────────────────────────────────────────
    _tabs = st.tabs(_all_cats)
    for _tabi, _tab in enumerate(_tabs):
        _cat = _all_cats[_tabi]
        _cat_presets = [p for p in _presets_vis if p["cat"] == _cat]
        with _tab:
            _pcols = st.columns(2)
            for _pi, _p in enumerate(_cat_presets):
                with _pcols[_pi % 2]:
                    _is_sel = (_sel_pid == _p["id"])
                    _pbg  = "rgba(167,139,250,.22)" if _is_sel else "rgba(30,41,59,.5)"
                    _pbd  = "#a78bfa" if _is_sel else "rgba(71,85,105,.35)"
                    _rc   = {"sfw":"#4ade80","ecchi":"#fbbf24","nsfw":"#f87171"}.get(_p["rating"],"#94a3b8")
                    _rlbl = {"sfw":"🟢 Safe","ecchi":"🟡 15+","nsfw":"🔴 18+"}.get(_p["rating"],"")
                    st.markdown(
                        f'<div style="padding:10px 10px 8px;border-radius:10px;'
                        f'background:{_pbg};border:2px solid {_pbd};margin-bottom:6px;">'
                        f'<div style="font-size:1.5rem;text-align:center;">{_p["emoji"]}</div>'
                        f'<div style="font-size:.82rem;font-weight:800;color:#e2e8f0;text-align:center;margin-top:2px;">{_p["label"]}</div>'
                        f'<div style="font-size:.6rem;color:#64748b;text-align:center;margin-top:2px;">{_p["desc"]}</div>'
                        f'<div style="font-size:.55rem;color:{_rc};text-align:center;margin-top:3px;">{_rlbl}</div>'
                        f'</div>', unsafe_allow_html=True)

                    _btn_lbl = "✅ เลือกอยู่" if _is_sel else "เลือกสูตรนี้"
                    _btn_type = "primary" if _is_sel else "secondary"
                    if st.button(_btn_lbl, key=f"ps_{_p['id']}", use_container_width=True, type=_btn_type):
                        if _is_sel:
                            # deselect
                            st.session_state["wiz_preset_id"] = None
                            for _ci in range(_num_chars):
                                st.session_state[f"c{_ci}_wiz_tags"] = {}
                                st.session_state[f"c{_ci}_char_done"] = False
                        else:
                            # apply
                            st.session_state["wiz_preset_id"] = _p["id"]
                            _cdefs = _p["chars"]
                            for _ci in range(_num_chars):
                                _cdef = _cdefs[min(_ci, len(_cdefs)-1)]
                                st.session_state[f"c{_ci}_gender"] = _cdef["gender"]
                                _save_char(_ci, "char", _cdef["tags"])
                                st.session_state[f"c{_ci}_char_done"] = True
                        try:
                            persist.save_tags_state()
                        except Exception:
                            _logger.debug(f"suppressed exception", exc_info=True)
                        st.rerun()

    # ── Preview + Confirm ─────────────────────────────────────────────
    st.markdown('<div style="height:8px;"></div>', unsafe_allow_html=True)

    _sel_p_data = next((p for p in _PRESETS if p["id"] == _sel_pid), None)
    if _sel_p_data:
        st.markdown(
            f'<div style="padding:8px 12px;border-radius:10px;'
            f'background:rgba(167,139,250,.1);border:1px solid rgba(167,139,250,.3);margin-bottom:8px;">'
            f'<div style="font-size:.7rem;font-weight:800;color:#a78bfa;margin-bottom:6px;">'
            f'👁 ตัวอย่าง — {_sel_p_data["emoji"]} {_sel_p_data["label"]}</div>',
            unsafe_allow_html=True)
        _prev_cols = st.columns(_num_chars)
        for _ci in range(_num_chars):
            _cdef = _sel_p_data["chars"][min(_ci, len(_sel_p_data["chars"])-1)]
            _gi_ic = {"female":"♀️","male":"♂️","futa":"⚧"}.get(_cdef["gender"],"👤")
            _gi_cl = {"female":"#f472b6","male":"#60a5fa","futa":"#c084fc"}.get(_cdef["gender"],"#94a3b8")
            with _prev_cols[_ci]:
                _tag_preview = ", ".join(_cdef["tags"][:6]) + ("..." if len(_cdef["tags"]) > 6 else "")
                st.markdown(
                    f'<div style="padding:6px 8px;border-radius:8px;'
                    f'background:rgba(51,65,85,.35);border:1px solid rgba(71,85,105,.3);">'
                    f'<div style="font-size:.68rem;font-weight:700;color:{_gi_cl};">ตัว {_ci+1} {_gi_ic}</div>'
                    f'<div style="font-size:.55rem;color:#94a3b8;margin-top:2px;line-height:1.4;">{_tag_preview}</div>'
                    f'</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        st.markdown('<div style="height:4px;"></div>', unsafe_allow_html=True)
        if st.button(f"🚀 ยืนยัน — ใช้สูตร {_sel_p_data['label']} แล้วไปต่อ",
                     key="s2_confirm_preset", use_container_width=True, type="primary"):
            st.session_state["wiz_step"] = 3
            st.rerun()
    else:
        st.markdown(
            '<div style="padding:10px;border-radius:8px;background:rgba(71,85,105,.15);'
            'border:1px solid rgba(71,85,105,.3);text-align:center;'
            'font-size:.7rem;color:#64748b;">← เลือกสูตรด้านบนก่อนกดยืนยัน</div>',
            unsafe_allow_html=True)

    # ── Nav ───────────────────────────────────────────────────────────
    st.markdown('<div style="height:6px;"></div>', unsafe_allow_html=True)
    _nav2c = st.columns([1, 1])
    with _nav2c[0]:
        if st.button("◀ ย้อนกลับ", key="s2_back", use_container_width=True):
            st.session_state["wiz_step"] = 1; st.rerun()
    with _nav2c[1]:
        if st.button("ข้ามขั้นตอนนี้ →", key="s2_skip", use_container_width=True):
            st.session_state["wiz_step"] = 3; st.rerun()

# ════════════════════════════════════════════════════════════════════
# STEP 3 — สรุป ✅
# ════════════════════════════════════════════════════════════════════
elif _wstep == 3:
    _gids3 = _global_ids()
    _sc_disp3 = []
    for _tid3 in _gids3:
        _t3 = db.get_tag_by_id(_tid3)
        if _t3: _sc_disp3.append(_t3.get("prompt",_tid3).split(",")[0])
        elif _tid3.startswith("raw:"): _sc_disp3.append(_tid3[4:])

    st.markdown(
        f'<div style="padding:10px 14px;border-radius:10px;margin-bottom:8px;'
        f'background:rgba(56,189,248,.08);border:1px solid rgba(56,189,248,.25);">'
        f'<div style="font-size:.72rem;font-weight:800;color:#38bdf8;margin-bottom:4px;">'
        f'🌐 Scene / ท่า ({len(_gids3)} tags)</div>'
        f'<div style="font-size:.63rem;color:#94a3b8;">'
        f'{", ".join(_sc_disp3) if _sc_disp3 else "— ไม่ได้เลือก —"}</div></div>',
        unsafe_allow_html=True)

    _n3 = st.session_state.get("sp_num_chars",1)
    for _idx3 in range(_n3):
        _ch3 = _char_ids(_idx3)
        _cd3 = []
        for _tid3c in _ch3:
            _t3c = db.get_tag_by_id(_tid3c)
            if _t3c: _cd3.append(_t3c.get("prompt",_tid3c).split(",")[0])
            elif _tid3c.startswith("raw:"): _cd3.append(_tid3c[4:])
        _gi3 = {"female":"♀️","male":"♂️","futa":"⚧","all":"👤"}.get(
               st.session_state.get(f"c{_idx3}_gender","all"),"👤")
        _g3bg = {"female":"rgba(244,114,182,.08)","male":"rgba(147,197,253,.08)",
                 "futa":"rgba(196,181,253,.08)"}.get(
                 st.session_state.get(f"c{_idx3}_gender","female"),"rgba(167,139,250,.08)")
        _g3bd = {"female":"rgba(244,114,182,.25)","male":"rgba(147,197,253,.25)",
                 "futa":"rgba(196,181,253,.25)"}.get(
                 st.session_state.get(f"c{_idx3}_gender","female"),"rgba(167,139,250,.2)")
        st.markdown(
            f'<div style="padding:9px 14px;border-radius:10px;margin-bottom:6px;'
            f'background:{_g3bg};border:1px solid {_g3bd};">'
            f'<div style="font-size:.72rem;font-weight:800;color:#a78bfa;margin-bottom:3px;">'
            f'👤 ตัวละคร {_idx3+1} {_gi3} <span style="font-weight:400;color:#64748b;">({len(_ch3)} tags)</span></div>'
            f'<div style="font-size:.63rem;color:#94a3b8;">'
            f'{", ".join(_cd3[:15]) if _cd3 else "— ไม่ได้เลือก —"}{"..." if len(_cd3)>15 else ""}'
            f'</div></div>',
            unsafe_allow_html=True)

    st.markdown(
        '<div style="font-size:.62rem;color:#475569;text-align:center;padding:6px 0;">'
        '💡 Style tags เก็บแยกจาก Tags Studio — Prompt จะไม่ซ้ำซ้อน</div>',
        unsafe_allow_html=True)

    st.markdown('<div style="height:4px;"></div>', unsafe_allow_html=True)
    _dc3 = st.columns([2,1,1])
    with _dc3[0]:
        if st.button("🚀 ส่ง Prompt → สร้างรูป", key="fin_send",
                     use_container_width=True, type="primary"):
            _wiz_commit(); st.switch_page("Home.py")
    with _dc3[1]:
        if st.button("📋 บันทึก Style", key="fin_save", use_container_width=True,
                     help="บันทึกแล้วอยู่หน้านี้ต่อ"):
            _wiz_commit(); st.toast("✅ บันทึก Style Tags แล้ว",icon="🎭"); st.rerun()
    with _dc3[2]:
        if st.button("🔄 ทำใหม่", key="fin_rst", use_container_width=True):
            _wiz_clear(); st.rerun()
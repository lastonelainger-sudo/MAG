import logging
_logger = logging.getLogger("pages.02_Prompt_Studio")
# pages/02_Prompt_Studio.py  v5.0 — Browse-First Redesign
# Flow: เปิดหน้า → เลือก category → คลิก tag → prompt พร้อมทันที

import streamlit as st
import sys, json, re, sqlite3
from pathlib import Path
from collections import defaultdict

_APP = Path(__file__).parents[1]
if str(_APP) not in sys.path:
    sys.path.insert(0, str(_APP))

try:
    from ui.widgets import section_expander, inject_section_expander_css
except Exception as _e:
    _logger.debug(f"[PromptStudio] ui.widgets import suppressed: {_e}")
    def inject_section_expander_css(): pass
    def section_expander(label, **kw):
        return st.expander(label, **{k: v for k, v in kw.items() if k in ("expanded","key")})

try:
    from core.ai_engine import get_thai_translator, get_ollama_manager
    _HAS_AI = True
except Exception as _e:
    _logger.debug(f"[PromptStudio] ai_engine import suppressed: {_e}")
    _HAS_AI = False

try:
    from core.tags_const import QUALITY_PRESETS, CAMERA_PRESETS
except Exception as _e:
    _logger.debug(f"[PromptStudio] tags_const import suppressed: {_e}")
    QUALITY_PRESETS = {}
    CAMERA_PRESETS  = {}

from ui.page_base import setup_page
setup_page("AI Prompt Studio", "🤖")

_WS           = Path.home() / "Documents" / "AI_Studio_Workspace"
SETTINGS_FILE = (_WS / "user_settings.json") if _WS.exists() else (_APP / "data" / "user_settings.json")
_TAGS_DIR     = _WS if _WS.exists() else (_APP / "data")
_TAGS_FILE    = _TAGS_DIR / "tags_studio_state.json"
DB_PATH       = _APP / "data" / "assets" / "db" / "master_database.db"

# ══════════════════════════════════════════════════════════════════
# CONSTANTS
# ══════════════════════════════════════════════════════════════════
MODEL_LABELS = {
    "pony":  "🐴 Pony XL",
    "sd15":  "🎌 SD 1.5 / Anime",
    "sdxl":  "⭐ SDXL / Illustrious",
    "flux":  "⚗️ Flux.1",
}

CATEGORY_TH = {
    "character_appearance": "👤 ตัวละคร",
    "character_hair":       "💇 ผม / ตา",
    "character_expression": "😊 สีหน้า",
    "character_body":       "🧍 ร่างกาย",
    "clothing_outer":       "👗 เสื้อผ้า",
    "clothing_inner":       "👙 ชุดชั้นใน",
    "actions_general":      "🤸 ท่าทาง",
    "scene_environment":    "🏞️ ฉากหลัง",
    "special_art":          "🎨 สไตล์",
    "special_monster":      "👾 พิเศษ",
    "actions_intimate":     "💕 คู่ / กลุ่ม",
    "actions_explicit":     "🔞 18+ ท่า",
    "body_details_female":  "🚺 รายละเอียดหญิง",
    "body_details_male":    "🚹 รายละเอียดชาย",
    "body_details_futa":    "⚧ Futa",
    "fluids_effects":       "💦 ของเหลว",
}

CATEGORY_ORDER = [
    "character_appearance","character_hair","character_expression","character_body",
    "clothing_outer","clothing_inner",
    "actions_general","scene_environment",
    "special_art","special_monster",
    "actions_intimate","actions_explicit",
    "body_details_female","body_details_male","body_details_futa",
    "fluids_effects",
]

_SFW_CATS = {
    "character_appearance","character_hair","character_expression","character_body",
    "clothing_outer","actions_general","scene_environment",
    "special_art","special_monster",
}

_SUBJECT_CATEGORIES = {"actions_intimate","actions_explicit"}
_SUBJECT_TOKENS_SET = {
    "1girl","1boy","1futa","2girls","2boys","multiple girls","multiple boys",
    "multiple people","no humans","solo","hetero couple","yaoi","yuri",
    "group sex","gangbang","orgy","reverse gangbang",
}

RATING_BADGE = {"sfw":"","ecchi":" 🟡","nsfw":" 🔴"}

# ══════════════════════════════════════════════════════════════════
# DB HELPERS
# ══════════════════════════════════════════════════════════════════
@st.cache_resource
def _load_db_tags() -> list:
    if not DB_PATH.exists():
        return []
    try:
        conn = sqlite3.connect(str(DB_PATH))
        cur  = conn.cursor()
        cur.execute("""
            SELECT id, ui, prompt, category, rating, gender, subcategory
            FROM tags
            WHERE deprecated = 0 AND ui != '' AND ui IS NOT NULL
              AND length(trim(ui)) > 0
            ORDER BY category, id
        """)
        rows = cur.fetchall()
        conn.close()
        return [
            {"id":r[0],"ui":r[1].strip(),"prompt":r[2],
             "category":r[3],"rating":r[4],"gender":r[5],"subcategory":r[6]}
            for r in rows
        ]
    except Exception as e:
        _logger.error(f"[_load_db_tags] {e}")
        return []


def _get_allowed(rating_filter: str) -> set:
    if rating_filter == "ecchi":  return {"sfw","ecchi"}
    if rating_filter == "nsfw":   return {"sfw","ecchi","nsfw"}
    return {"sfw"}


def _search_tags(query: str, all_tags: list, allowed: set, top_n: int = 80) -> list:
    if not query.strip():
        return []
    thai_cands: set = set()
    for chunk in re.findall(r"[\u0e00-\u0e7f]+", query):
        thai_cands.add(chunk)
        for ln in range(2, min(8, len(chunk)+1)):
            for s in range(len(chunk)-ln+1):
                thai_cands.add(chunk[s:s+ln])
    en_words = [w for w in re.split(r"[\s,]+", query.lower())
                if len(w) > 1 and not re.search(r"[\u0e00-\u0e7f]", w)]
    scored = []
    for tag in all_tags:
        if tag["rating"] not in allowed:
            continue
        ui_l = tag["ui"].lower(); pr_l = tag["prompt"].lower()
        sc = 0
        for tw in thai_cands:
            tl = tw.lower()
            if len(tl) < 2: continue
            if tl == ui_l:                      sc += 20
            elif tl in ui_l:                    sc += (10 if len(tl) >= 3 else 3)
            elif ui_l in tl and len(ui_l) >= 2: sc += 6
        for w in en_words:
            if w in pr_l: sc += 4
            if w in ui_l: sc += 3
        if sc > 0:
            scored.append((sc, tag))
    scored.sort(key=lambda x: -x[0])
    return [t for _, t in scored[:top_n]]


def _tag_to_enhanced(tag: dict) -> str:
    cat    = tag["category"]
    prompt = tag["prompt"].strip()
    if cat in _SUBJECT_CATEGORIES:
        if any(tok in prompt.lower() for tok in _SUBJECT_TOKENS_SET):
            return f"subject|{prompt}"
    return f"{cat}|{prompt}"


def _build_enhanced(sel_ids: set, all_tags: list, rating: str, sp_quality: str, sp_camera: str) -> list:
    enh = []
    enh.append({"sfw":"__RATING:safe__","ecchi":"__RATING:questionable__",
                 "nsfw":"__RATING:explicit__"}.get(rating,"__RATING:safe__"))
    q_str = QUALITY_PRESETS.get(sp_quality,"")
    if sp_quality == "custom": q_str = st.session_state.get("sp_custom_qual","")
    if q_str.strip(): enh.append(f"__QUALITY__|{q_str}")
    c_str = CAMERA_PRESETS.get(sp_camera,"")
    if c_str.strip(): enh.append(f"__CAMERA__|{c_str}")
    for tag in all_tags:
        if tag["id"] in sel_ids:
            enh.append(_tag_to_enhanced(tag))
    return enh


def _build_preview(sel_ids: set, all_tags: list, manual: str, translated: str, model_type: str, sp_quality: str) -> str:
    q_str = QUALITY_PRESETS.get(sp_quality,"")
    if sp_quality == "custom": q_str = st.session_state.get("sp_custom_qual","")
    if not q_str:
        q_str = {"pony":"score_9, score_8_up, score_7_up, source_anime",
                 "sd15":"masterpiece, best quality, highly detailed",
                 "sdxl":"ultra-detailed, best quality, absurdres",
                 "flux":"best quality, ultra high res, photorealistic"}.get(model_type,"best quality")
    parts = [q_str]
    if translated.strip(): parts.append(translated.strip())
    seen, texts = set(), []
    for tag in all_tags:
        if tag["id"] not in sel_ids: continue
        for tok in tag["prompt"].split(","):
            tok = tok.strip()
            if tok and tok.lower() not in seen:
                seen.add(tok.lower()); texts.append(tok)
    if texts: parts.append(", ".join(texts))
    if manual.strip(): parts.append(manual.strip())
    return ", ".join(p for p in parts if p)


from core.persist import count_prompt_tokens as _count_tokens


def _save_to_home(final_edit: str, enh: list):
    """บันทึก prompt + enhanced list ไปยัง session + files"""
    st.session_state["selected_tags_enhanced"] = enh
    st.session_state["base_positive_prompt"]   = final_edit
    st.session_state["input_mode"]             = "tags"
    try:
        td = json.loads(_TAGS_FILE.read_text(encoding="utf-8")) if _TAGS_FILE.exists() else {}
        td["selected_tags_enhanced"] = enh
        td["base_positive_prompt"]   = final_edit
        _TAGS_DIR.mkdir(parents=True, exist_ok=True)
        _TAGS_FILE.write_text(json.dumps(td, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        _logger.debug("save tags_studio_state failed", exc_info=True)
    try:
        ex = json.loads(SETTINGS_FILE.read_text(encoding="utf-8")) if SETTINGS_FILE.exists() else {}
        ex.update({"base_positive_prompt":final_edit,"input_mode":"tags","selected_tags_enhanced":enh})
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(ex, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        _logger.warning(f"save settings failed: {e}")


# ══════════════════════════════════════════════════════════════════
# SESSION STATE DEFAULTS
# ══════════════════════════════════════════════════════════════════
_defaults = {
    "ps_model_type":  "pony",
    "ps_sel_ids":     set(),
    "ps_active_cat":  "character_appearance",
    "ps_search_q":    "",
    "ps_manual_tags": "",
    "ps_translated":  "",
}
for k, v in _defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# Guard: sel_ids อาจถูก serialize เป็น list เมื่อ reload
if isinstance(st.session_state["ps_sel_ids"], list):
    st.session_state["ps_sel_ids"] = set(st.session_state["ps_sel_ids"])

# Auto-sync model type จาก Settings (ครั้งแรก)
if not st.session_state.get("_ps_model_synced"):
    _sm = (st.session_state.get("selected_model","") or "").lower()
    if any(k in _sm for k in ["pony","pdxl"]):                             st.session_state["ps_model_type"] = "pony"
    elif "flux" in _sm:                                                     st.session_state["ps_model_type"] = "flux"
    elif any(k in _sm for k in ["animagine","sdxl","illustrious","xl"]):    st.session_state["ps_model_type"] = "sdxl"
    elif any(k in _sm for k in ["v1-5","v1.5","sd15","anything","dreamshaper"]): st.session_state["ps_model_type"] = "sd15"
    st.session_state["_ps_model_synced"] = True

ALL_TAGS = _load_db_tags()
_gr      = st.session_state.get("sp_global_rating", "sfw")  # default sfw ไม่ใช่ nsfw
_allowed = _get_allowed(_gr)
_sp_q    = st.session_state.get("sp_quality","anime")
_sp_cam  = st.session_state.get("sp_camera","auto")

_by_cat: dict = defaultdict(list)
for _t in ALL_TAGS:
    if _t["rating"] in _allowed:
        _by_cat[_t["category"]].append(_t)

# ══════════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════════
with st.sidebar:
    st.markdown("### ⚙️ Studio")
    _model_opts = list(MODEL_LABELS.keys())
    st.session_state["ps_model_type"] = st.selectbox(
        "🎯 โมเดล", options=_model_opts,
        format_func=lambda x: MODEL_LABELS[x],
        index=_model_opts.index(st.session_state["ps_model_type"]),
    )
    _gr_label = {"sfw":"🟢 Safe","ecchi":"🟡 15+","nsfw":"🔴 18+"}.get(_gr, _gr)
    st.caption(f"🔞 เนื้อหา: **{_gr_label}** *(ตั้งที่ Settings)*")
    st.markdown("---")
    st.caption(f"✨ Quality: `{_sp_q}`")
    st.caption(f"📷 Camera: `{_sp_cam}`")
    st.markdown("---")
    _sel_ids     = st.session_state["ps_sel_ids"]
    _model_type  = st.session_state["ps_model_type"]
    st.metric("Tags เลือกแล้ว", len(_sel_ids))
    st.caption(f"📦 DB: {len(ALL_TAGS)} รายการ")
    if _HAS_AI:
        try:
            om = get_ollama_manager()
            st.success("✅ Ollama พร้อม") if (om and om.is_available()) else st.info("💡 Ollama ไม่ได้เปิด")
        except Exception:
            st.info("💡 AI พร้อม")
    else:
        st.warning("⚠️ AI โหลดไม่สำเร็จ")
    st.markdown("---")
    if st.button("🗑️ ล้างทั้งหมด", use_container_width=True):
        for k, v in _defaults.items():
            st.session_state[k] = (set() if isinstance(v,set) else
                                   False if isinstance(v,bool) else
                                   (v if v is not None else ""))
        st.rerun()

# ══════════════════════════════════════════════════════════════════
# HEADER + STATS BAR
# ══════════════════════════════════════════════════════════════════
st.markdown("# 🤖 AI Prompt Studio")

_sel_ids    = st.session_state["ps_sel_ids"]
_model_type = st.session_state["ps_model_type"]
_manual     = st.session_state.get("ps_manual_tags","")
_translated = st.session_state.get("ps_translated","")
_preview    = _build_preview(_sel_ids, ALL_TAGS, _manual, _translated, _model_type, _sp_q)
_toks       = _count_tokens(_preview)
_tok_limit  = 512 if _sp_q == "flux" else 75 if _sp_q in ("anime","realistic","nai_v3") else 150
_tok_pct    = (_toks / _tok_limit * 100) if _tok_limit else 0
_tok_clr    = "#f87171" if _toks > _tok_limit else "#fbbf24" if _tok_pct >= 75 else "#34d399"

st.markdown(
    f'<div style="display:flex;gap:16px;align-items:center;background:rgba(30,41,59,.6);'
    f'border:1px solid rgba(99,102,241,.25);border-radius:10px;padding:8px 16px;margin-bottom:12px;">'
    f'<span style="color:#a5b4fc;font-size:.85rem;">🏷️ เลือกแล้ว <b>{len(_sel_ids)}</b></span>'
    f'<span style="color:{_tok_clr};font-size:.85rem;">⚡ <b>{_toks}</b>/{_tok_limit} tokens</span>'
    f'<span style="color:#94a3b8;font-size:.8rem;">{MODEL_LABELS.get(_model_type,_model_type)}</span>'
    f'</div>',
    unsafe_allow_html=True
)

# ══════════════════════════════════════════════════════════════════
# SEARCH BAR
# ══════════════════════════════════════════════════════════════════
_search_q = st.text_input(
    "search", value=st.session_state["ps_search_q"],
    placeholder="🔍  ค้นหาภาษาไทยหรืออังกฤษ — หรือกด category ด้านล่าง",
    label_visibility="collapsed",
    key="ps_search_input",
)
st.session_state["ps_search_q"] = _search_q

# ══════════════════════════════════════════════════════════════════
# CATEGORY PILLS (แสดงเฉพาะเมื่อไม่ได้ search)
# ══════════════════════════════════════════════════════════════════
if not _search_q.strip():
    _vis_cats  = [c for c in CATEGORY_ORDER if c in _by_cat]
    _sfw_cats  = [c for c in _vis_cats if c in _SFW_CATS]
    _nsfw_cats = [c for c in _vis_cats if c not in _SFW_CATS]

    _pill_cols = st.columns(len(_sfw_cats)) if _sfw_cats else []
    for _i, _cat in enumerate(_sfw_cats):
        with _pill_cols[_i]:
            _n_cat_sel = sum(1 for t in _by_cat[_cat] if t["id"] in _sel_ids)
            _badge     = f" ✅{_n_cat_sel}" if _n_cat_sel else ""
            _active    = st.session_state["ps_active_cat"] == _cat
            if st.button(CATEGORY_TH.get(_cat,_cat)+_badge, key=f"pill_{_cat}",
                         type="primary" if _active else "secondary", use_container_width=True):
                st.session_state["ps_active_cat"] = _cat
                st.rerun()

    if _nsfw_cats and _gr != "sfw":
        with st.expander("🔞 Adult Categories", expanded=False):
            _ncols = st.columns(min(len(_nsfw_cats), 5))
            for _i, _cat in enumerate(_nsfw_cats):
                with _ncols[_i % 5]:
                    _n_cat_sel = sum(1 for t in _by_cat[_cat] if t["id"] in _sel_ids)
                    _badge     = f" ✅{_n_cat_sel}" if _n_cat_sel else ""
                    _active    = st.session_state["ps_active_cat"] == _cat
                    if st.button(CATEGORY_TH.get(_cat,_cat)+_badge, key=f"pill_{_cat}",
                                 type="primary" if _active else "secondary", use_container_width=True):
                        st.session_state["ps_active_cat"] = _cat
                        st.rerun()

st.markdown("---")

# ══════════════════════════════════════════════════════════════════
# TAG GRID
# ══════════════════════════════════════════════════════════════════
def _render_tag_grid(tags: list, key_prefix: str):
    """Render tags as 3-column checkbox grid — mutates sel_ids in-place"""
    changed = False
    cols = st.columns(3)
    for ci, tag in enumerate(tags):
        with cols[ci % 3]:
            checked  = tag["id"] in _sel_ids
            badge    = RATING_BADGE.get(tag["rating"],"")
            new_val  = st.checkbox(
                f"**{tag['ui']}**{badge}",
                value=checked,
                key=f"{key_prefix}_{tag['id']}",
                help=f"🏷️ {tag['prompt'][:60]}",
            )
            if new_val != checked:
                if new_val: _sel_ids.add(tag["id"])
                else:       _sel_ids.discard(tag["id"])
                changed = True
    if changed:
        st.session_state["ps_sel_ids"] = _sel_ids
        st.rerun()


if _search_q.strip():
    # ── SEARCH MODE ─────────────────────────────────────────────
    _results = _search_tags(_search_q, ALL_TAGS, _allowed, top_n=80)
    if not _results:
        st.warning("⚠️ ไม่พบ tag — ลองคำอื่น หรือกด category ด้านบน")
    else:
        _n_res_sel = sum(1 for t in _results if t["id"] in _sel_ids)
        st.markdown(f"**🔍 ผลค้นหา {len(_results)} รายการ** — เลือกแล้ว {_n_res_sel}")
        _sa, _sn, _ = st.columns([1,1,5])
        if _sa.button("✅ เลือกทั้งหมด", key="sr_all"):
            for t in _results: _sel_ids.add(t["id"])
            st.session_state["ps_sel_ids"] = _sel_ids; st.rerun()
        if _sn.button("❌ ยกเลิกทั้งหมด", key="sr_none"):
            for t in _results: _sel_ids.discard(t["id"])
            st.session_state["ps_sel_ids"] = _sel_ids; st.rerun()

        _res_by_cat = defaultdict(list)
        for _t in _results: _res_by_cat[_t["category"]].append(_t)
        for _cat in CATEGORY_ORDER:
            if _cat not in _res_by_cat: continue
            _items = _res_by_cat[_cat]
            _nc    = sum(1 for t in _items if t["id"] in _sel_ids)
            with st.expander(f"{CATEGORY_TH.get(_cat,_cat)}  ({_nc}/{len(_items)})", expanded=True):
                _render_tag_grid(_items, f"sr_{_cat}")

else:
    # ── BROWSE MODE ──────────────────────────────────────────────
    _active_cat = st.session_state["ps_active_cat"]
    if _active_cat not in _by_cat and _by_cat:
        _active_cat = next(iter(_by_cat))
        st.session_state["ps_active_cat"] = _active_cat

    _cat_tags  = _by_cat.get(_active_cat, [])
    _nc        = sum(1 for t in _cat_tags if t["id"] in _sel_ids)
    st.markdown(f"### {CATEGORY_TH.get(_active_cat,_active_cat)}  —  {_nc}/{len(_cat_tags)} เลือกแล้ว")

    if _cat_tags:
        _ba, _bn, _ = st.columns([1,1,5])
        if _ba.button("✅ ทั้งหมด", key="br_all"):
            for t in _cat_tags: _sel_ids.add(t["id"])
            st.session_state["ps_sel_ids"] = _sel_ids; st.rerun()
        if _bn.button("❌ ยกเลิก", key="br_none"):
            for t in _cat_tags: _sel_ids.discard(t["id"])
            st.session_state["ps_sel_ids"] = _sel_ids; st.rerun()

        # Group by subcategory
        _sub_map = defaultdict(list)
        for _t in _cat_tags:
            _sub_map[_t.get("subcategory") or "—"].append(_t)

        if len(_sub_map) > 1:
            for _sub, _sub_tags in sorted(_sub_map.items()):
                _ns = sum(1 for t in _sub_tags if t["id"] in _sel_ids)
                with st.expander(f"📌 {_sub}  ({_ns}/{len(_sub_tags)})", expanded=True):
                    _render_tag_grid(_sub_tags, f"sub_{_sub}")
        else:
            _render_tag_grid(_cat_tags, "br")
    else:
        st.info("ไม่มี tag สำหรับระดับเนื้อหานี้")

# ══════════════════════════════════════════════════════════════════
# SELECTED CHIPS (quick deselect)
# ══════════════════════════════════════════════════════════════════
_sel_tag_objs = [t for t in ALL_TAGS if t["id"] in _sel_ids]
if _sel_tag_objs:
    st.markdown("---")
    st.markdown(f"**🏷️ เลือกแล้ว {len(_sel_tag_objs)} tags** *(คลิกเพื่อเอาออก)*")
    _chip_cols = st.columns(min(len(_sel_tag_objs), 6))
    _chip_changed = False
    for _ci, _tag in enumerate(_sel_tag_objs):
        with _chip_cols[_ci % 6]:
            if st.button(f"✕ {_tag['ui']}", key=f"chip_{_tag['id']}", use_container_width=True):
                _sel_ids.discard(_tag["id"])
                st.session_state["ps_sel_ids"] = _sel_ids
                _chip_changed = True
    if _chip_changed:
        st.rerun()

# ══════════════════════════════════════════════════════════════════
# AI TRANSLATION (optional)
# ══════════════════════════════════════════════════════════════════
with st.expander("🤖 AI Translation — เพิ่มเติม (ไม่บังคับ)", expanded=False):
    _ai_in = st.text_area(
        "คำอธิบายเพิ่มเติม (ภาษาไทย)",
        placeholder="เช่น: บรรยากาศโรแมนติก แสงจันทร์สาดลง ริมทะเล",
        height=80,
        key="ps_ai_input",
    )
    _c1, _c2 = st.columns(2)
    if _c1.button("🤖 แปล", disabled=not _HAS_AI, use_container_width=True,
                  help="ต้องเปิด Ollama ก่อน"):
        if _ai_in.strip():
            with st.spinner("กำลังแปล..."):
                try:
                    res = get_thai_translator().translate(_ai_in)
                    if res:
                        st.session_state["ps_translated"] = res
                        st.rerun()
                except Exception as e:
                    st.error(f"แปลไม่สำเร็จ: {e}")
        else:
            st.warning("กรอกคำอธิบายก่อน")

    if st.session_state.get("ps_translated"):
        _te = st.text_area("ผลลัพธ์ (แก้ไขได้)", value=st.session_state["ps_translated"],
                           height=70, key="ps_trans_edit", label_visibility="collapsed")
        st.session_state["ps_translated"] = _te
        if _c2.button("🗑️ ล้าง", use_container_width=True):
            st.session_state["ps_translated"] = ""; st.rerun()

# Manual
st.markdown("**✏️ เพิ่ม Tag เอง (EN)**")
_manual_new = st.text_input(
    "manual", value=st.session_state["ps_manual_tags"],
    placeholder="solo, looking at viewer, cherry blossoms, ...",
    label_visibility="collapsed", key="ps_manual_inp",
)
st.session_state["ps_manual_tags"] = _manual_new

# ══════════════════════════════════════════════════════════════════
# PROMPT PREVIEW + ACTIONS
# ══════════════════════════════════════════════════════════════════
st.markdown("---")
st.markdown("## 📋 Prompt พร้อมใช้")

_preview = _build_preview(
    _sel_ids, ALL_TAGS,
    st.session_state.get("ps_manual_tags",""),
    st.session_state.get("ps_translated",""),
    _model_type, _sp_q,
)
_toks = _count_tokens(_preview)
_tok_pct = (_toks / _tok_limit * 100) if _tok_limit else 0

if not _sel_ids and not _manual_new and not st.session_state.get("ps_translated"):
    st.info("👆 เลือก tag ด้านบน — prompt จะปรากฏที่นี่อัตโนมัติ")
else:
    _m1, _m2, _m3 = st.columns(3)
    _tok_lbl = "🔴 เกิน!" if _toks > _tok_limit else ("🟡 ใกล้เต็ม" if _tok_pct >= 75 else "✅ OK")
    _m1.metric("Tags", len(_sel_ids))
    _m2.metric("Tokens", f"{_toks}/{_tok_limit} {_tok_lbl}")
    _m3.metric("โมเดล", MODEL_LABELS.get(_model_type, _model_type))

    _final_edit = st.text_area(
        "Prompt", value=_preview, height=130,
        key="ps_final_edit", label_visibility="collapsed",
    )

    _a1, _a2, _a3 = st.columns(3)
    with _a1:
        if st.button("📋 คัดลอก", use_container_width=True):
            st.code(_final_edit, language="")

    with _a2:
        if st.button("💾 บันทึกไป Home", use_container_width=True):
            _enh = _build_enhanced(_sel_ids, ALL_TAGS, _gr, _sp_q, _sp_cam)
            _save_to_home(_final_edit, _enh)
            st.success(f"✅ บันทึกแล้ว — {_toks} tokens · {len(_enh)} items")

    with _a3:
        if st.button("🎨 สร้างเลย!", type="primary", use_container_width=True):
            _enh = _build_enhanced(_sel_ids, ALL_TAGS, _gr, _sp_q, _sp_cam)
            _save_to_home(_final_edit, _enh)
            st.switch_page("Home.py")

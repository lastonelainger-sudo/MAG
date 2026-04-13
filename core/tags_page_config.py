# ─────────────────────────────────────────────────────────────────────
# Tags Studio — Page-level constants & UI configuration (Single Source of Truth)
#
# ✅ ย้ายมาจาก tags_const.py: SUBCAT_TH, SUBCAT_RATING
# ✅ เพิ่ม: build_mode_subcat_show() — derive จาก DB อัตโนมัติ (ไม่ต้อง hardcode)
# ✅ เพิ่ม: DOMAIN_MODE_LABELS — label ตาม mode สำหรับ domain "🎬 การกระทำ"
# ─────────────────────────────────────────────────────────────────────
from __future__ import annotations
from pathlib import Path
import json, os

# ── App root ──────────────────────────────────────────────────────────
_APP = Path(__file__).parents[1]

# ─────────────────────────────────────────────────────────────────────
# DOMAIN MAP — category grouping ที่ตรงกับ DB จริง
# ─────────────────────────────────────────────────────────────────────
DOMAIN_MAP: dict[str, list[str]] = {
    "🎭 ตัวละคร":   ["character_appearance", "character_hair", "character_expression"],
    "💎 ร่างกาย":   ["character_body", "body_details_female", "body_details_male", "body_details_futa"],
    "👗 ชุด":       ["clothing_outer", "clothing_inner"],
    "🎬 การกระทำ":  ["actions_general", "actions_intimate", "actions_explicit", "fluids_effects"],
    "🌍 ฉาก":       ["scene_environment"],
    "✨ พิเศษ":     ["special_art"],
}

# ── Domain label เปลี่ยนตาม mode ──────────────────────────────────────
DOMAIN_MODE_LABELS: dict[str, dict[str, str]] = {
    "solo":   {"🎬 การกระทำ": "🎬 เดี่ยว"},
    "couple": {"🎬 การกระทำ": "🎬 คู่"},
    "group":  {"🎬 การกระทำ": "🎬 หมู่"},
}

# ── Rating filter — categories ที่ซ่อนตาม rating ──────────────────────
# SFW  → ซ่อน ecchi+ content
# Ecchi → ซ่อนเฉพาะ pure-NSFW categories (actions_explicit, fluids_effects ยังโชว์เพราะมี ecchi tags)
SFW_HIDDEN_DOMAINS: set[str] = set()

SFW_HIDDEN_CATS: set[str] = {
    "body_details_female", "body_details_male", "body_details_futa",
    "actions_intimate", "actions_explicit", "fluids_effects",
    "clothing_inner",
}

# Ecchi mode: ซ่อน body_details + actions_explicit (pure NSFW — 0 ecchi tags)
ECCHI_HIDDEN_CATS: set[str] = {
    "body_details_female", "body_details_male", "body_details_futa",
    "actions_explicit",   # ทุก tag เป็น nsfw ล้วน → ไม่มีอะไรแสดงใน Ecchi mode
}

# ── Category display labels ────────────────────────────────────────────
# รูปแบบ: [rating badge] ชื่อกระชับ
# 🟢 = SFW  🟡 = Ecchi  🔴 = NSFW
CAT_TH_SAFE: dict[str, str] = {
    "body_details_female": "🔒",
    "body_details_male":   "🔒",
    "body_details_futa":   "🔒",
    "actions_intimate":    "🔒",
    "actions_explicit":    "🔒",
    "fluids_effects":      "🔒",
    "clothing_inner":      "🔒",
}

CAT_LABEL: dict[str, str] = {
    # ── ตัวละคร (SFW → Ecchi) ──────────────────────────
    "character_appearance": "🟢 เชื้อชาติ / อายุ",
    "character_hair":       "🟢 ผม & ตา",
    "character_expression": "🟡 สีหน้า / อารมณ์",
    # ── ร่างกาย (Ecchi → NSFW) ─────────────────────────
    "character_body":       "🟡 สัดส่วน",
    "body_details_female":  "🔴 ผู้หญิง",
    "body_details_male":    "🔴 ผู้ชาย",
    "body_details_futa":    "🔴 Futa",
    # ── ชุด (SFW → NSFW) ────────────────────────────────
    "clothing_outer":       "🟢 เสื้อผ้า",
    "clothing_inner":       "🟡 ชั้นใน / Swim",
    # ── การกระทำ — ไล่ลำดับ SFW→NSFW ──────────────────
    "actions_general":      "🟢 ท่าทาง",        # 69% SFW
    "actions_intimate":     "🟡 เกริ่นนำ",       # เริ่ม SFW → NSFW
    "actions_explicit":     "🔴 ร่วมรัก",        # 76% NSFW
    "fluids_effects":       "🔴 FX / จบ",        # 52% NSFW
    # ── ฉาก (SFW → Ecchi) ──────────────────────────────
    "scene_environment":    "🟢 สภาพแวดล้อม",
    # ── พิเศษ ───────────────────────────────────────────
    "special_art":          "🟢 สไตล์ศิลปะ",
}

# ─────────────────────────────────────────────────────────────────────
# SUBCAT_TH — ชื่อ subcategory ภาษาไทย (ย้ายมาจาก tags_const.py)
# ─────────────────────────────────────────────────────────────────────
SUBCAT_TH: dict[str, str] = {
    # ── Character ──
    "age":              "อายุ",
    "race":             "เชื้อชาติ",
    "ethnicity":        "เชื้อชาติ",        # [v6] ใหม่ — alias ของ race
    "archetype":        "ต้นแบบ",            # [v6] ใหม่ — hidden แต่ label ครบ
    "fantasy_features": "ลักษณะแฟนตาซี",    # [v6] ใหม่ — เขี้ยว, เขา, หาง, ปีก
    "height":           "ส่วนสูง",
    "build":            "รูปร่าง",
    "breasts":          "หน้าอก",
    "butt":             "สะโพก",
    "legs":             "ขา",
    "muscles":          "กล้ามเนื้อ",
    "skin_tone":        "สีผิว",
    "skin_special":     "ผิวพิเศษ",
    # ── Hair & Face ──
    "hair_color":    "สีผม",
    "hair_style":    "ทรงผม",
    "hair_body":     "ขนตัว",
    "eye_color":     "สีตา",
    "face_type":     "รูปหน้า",
    "emotion_sfw":   "อารมณ์ SFW",
    "emotion_ecchi": "อารมณ์เซ็กซี่",
    "emotion_state": "อารมณ์ 18+",
    "expressions":   "สีหน้า (ทั่วไป)",    # [v5] deprecated — merged into emotion_sfw
    "expression":    "สีหน้า",
    # ── Clothing ──
    "female_outfits":"ชุดผู้หญิง",
    "male_outfits":  "ชุดผู้ชาย",
    "accessories":   "เครื่องประดับ",
    "underwear":     "ชุดชั้นใน",
    "swimwear":      "ชุดว่ายน้ำ",
    "costumes":      "คอสเพลย์",
    "casual":        "ชุดลำลอง",
    "fantasy":       "ชุดแฟนตาซี",
    "lingerie":      "ชุดชั้นในเซ็กซี่",
    "nude":          "เปลือย",
    "uniform":       "ชุดเครื่องแบบ",
    "sleepwear":     "ชุดนอน",
    "formal":        "ชุดทางการ",
    "states":        "สถานะ",
    "ชุดกีฬา":       "ชุดกีฬา",            # [v6] ใหม่ — legacy key (deprecated, ใช้ sportswear แทน)
    "sportswear":    "ชุดกีฬา",            # [v7] outer sportswear
    # ── Actions / Poses ──
    "poses":         "ท่าทาง",
    "status":        "สถานะ",
    "physical_state":"สภาพร่างกาย (ทั่วไป)",
    "arousal_state": "สภาพขณะมีเซ็กส์ 🔞",
    "solo":          "เดี่ยว 🔞",
    "solo_female":   "เดี่ยวผู้หญิง 🚺",
    "solo_male":     "เดี่ยวผู้ชาย 🚹",
    "solo_futa":     "เดี่ยว Futa ⚧",
    "romance":       "โรแมนติก",
    "roleplay":      "Roleplay",
    "dates":         "เดท / นัดหมาย",
    "foreplay":      "Foreplay / เกริ่นนำ",
    "oral":          "Oral 🔞",
    "manual":        "Manual 🔞",
    "arousal":       "อารมณ์ 🔞",
    "penetration":   "💥 ท่าร่วมรัก",
    "positions":     "🎭 สถานการณ์",
    "sex_context":   "บริบท 18+",
    "ejaculation":   "💦 จบ / Finish",
    "group":         "หมู่คณะ 👥",
    "monster":       "👾 กับมอนสเตอร์",  # [DEPRECATED — kept for backward compat]
    "special":       "⛓️ พิเศษ",
    # ── Body Details ──
    "breasts_detail":"หน้าอก (รายละเอียด)",
    "genitals":      "อวัยวะเพศ",
    "nipples":       "หัวนม 🔞",            # [v7] ใหม่ — แยกออกจาก genitals
    "anatomy":       "กายวิภาค",
    # ── Fluids / FX — [v5] subcats ใหม่หลัง split ──
    "body_fluids":   "ของเหลว 🔞",
    "wetness":       "ความเปียก",
    "restraints":    "การผูกมัด ⛓️",
    "oral_play":     "น้ำลาย / ลิ้น",          # [v5] ใหม่ — flu_0048-0050
    "body_fx":       "ร่างกาย FX / Inflation",  # [v5] ใหม่ — flu_0051-0053 + inflation
    # ── Scene / Camera ──
    "indoor":        "ในร่ม",
    "outdoor":       "กลางแจ้ง",
    "scene_fx":      "ฉาก FX",                  # [v5] ใหม่ — bathroom/pool/rain ย้ายจาก fluids
    "time":          "เวลา / แสง",
    "lighting":      "แสงสว่าง",
    "angles":        "มุมกล้อง",
    "composition":   "องค์ประกอบ",
    "shots":         "ช็อต",
    "focus":         "โฟกัส",
    "effects":       "เอฟเฟกต์",
    "negative_fx":   "Negative FX",
    "negative_prompts": "ลบออก (Neg)",           # [v5] รวม special_art/negative_prompts
    # ── Special ──
    "traits":        "ลักษณะ",
    "behavior":      "พฤติกรรม",
    "art_styles":    "สไตล์ศิลปะ",
    "filters":       "ฟิลเตอร์",
    "special_fx":    "Special FX",
}

# ─────────────────────────────────────────────────────────────────────
# SUBCAT_RATING — rating ขั้นต่ำของ subcat (ย้ายมาจาก tags_const.py)
# derive จาก DB จริง แต่เก็บ override สำหรับ edge case
# ─────────────────────────────────────────────────────────────────────
SUBCAT_RATING: dict[str, str] = {
    # ── SFW (แสดงทุก rating) ──
    "age": "sfw", "height": "sfw", "hair_color": "sfw", "hair_style": "sfw",
    "eye_color": "sfw", "casual": "sfw", "fantasy": "sfw", "uniform": "sfw",
    "sleepwear": "sfw", "formal": "sfw", "romance": "sfw", "roleplay": "sfw",
    "dates": "sfw", "art_styles": "sfw", "filters": "sfw", "special_fx": "sfw",
    "expressions": "sfw", "negative_fx": "sfw",
    "indoor": "sfw", "outdoor": "sfw", "lighting": "sfw",
    "negative_prompts": "sfw", "scene_fx": "sfw",             # [v5] ใหม่
    # ── Ecchi ──
    "breasts": "ecchi", "butt": "ecchi", "legs": "ecchi", "muscles": "ecchi",
    "build": "ecchi", "race": "ecchi", "skin_tone": "sfw", "skin_special": "ecchi",
    "hair_body": "ecchi", "female_outfits": "ecchi", "accessories": "ecchi",
    "swimwear": "ecchi", "costumes": "ecchi", "underwear": "ecchi",
    "poses": "ecchi", "status": "ecchi", "physical_state": "sfw",
    "arousal_state": "nsfw",
    "states": "ecchi", "angles": "ecchi", "composition": "ecchi",
    "shots": "ecchi", "focus": "ecchi", "effects": "ecchi",
    "face_type": "sfw", "emotion_sfw": "ecchi", "emotion_ecchi": "ecchi",
    "restraints": "ecchi", "wetness": "ecchi",
    "oral_play": "ecchi", "body_fx": "ecchi",                 # [v5] ใหม่
    # ── NSFW ──
    "solo": "nsfw", "solo_female": "nsfw", "solo_male": "nsfw", "solo_futa": "nsfw",
    "foreplay": "nsfw", "oral": "nsfw", "manual": "nsfw", "arousal": "nsfw",
    "penetration": "nsfw", "positions": "nsfw", "sex_context": "nsfw",
    "ejaculation": "nsfw", "group": "nsfw", "monster": "nsfw", "special": "nsfw",
    "genitals": "nsfw", "nipples": "nsfw", "anatomy": "nsfw", "breasts_detail": "nsfw",
    "body_fluids": "nsfw", "arousal_state": "nsfw",
    "emotion_state": "nsfw", "expression": "nsfw",
    "lingerie": "nsfw", "nude": "nsfw", "sportswear": "sfw",
    "interactions": "nsfw", "traits": "nsfw", "behavior": "ecchi",
    "male_outfits": "sfw",
}

# ─────────────────────────────────────────────────────────────────────
# UI_HIDDEN_SUBCATS — ซ่อนจาก Tags UI แต่ยังอยู่ใน DB (ใช้โดย recipe/random)
# [v6] ลบ subcats ต่อไปนี้ออกจาก DB+JSON ถาวรแล้ว จึงไม่ต้องซ่อนอีก:
#   height, hair_body, face_type, sex_context  ← AI วาดไม่ออก
#   archetype, manual, breasts_detail, arousal,
#   special_fx, formal, sleepwear, status      ← tags น้อย / ซ้ำซ้อน
# ─────────────────────────────────────────────────────────────────────
UI_HIDDEN_SUBCATS: frozenset[str] = frozenset()  # ว่าง — ทุก subcat ใน DB ผ่านการคัดแล้ว

# ─────────────────────────────────────────────────────────────────────
# build_mode_subcat_show() — derive MODE_SUBCAT_SHOW จาก DB อัตโนมัติ
#
# Logic:
#   subcat แสดงใน mode M ถ้า DB มี tag ที่ mode ∈ {M, 'all'}
#   mode คือ cumulative: solo ⊂ couple ⊂ group
#   categories ที่ bypass mode filter (ตัวละคร/ชุด/ฉาก) → แสดงทุก mode เสมอ
# ─────────────────────────────────────────────────────────────────────
_BYPASS_MODE_CATS: frozenset[str] = frozenset({
    "character_appearance", "character_body", "character_hair", "character_expression",
    "clothing_outer", "clothing_inner",
    "body_details_female", "body_details_male", "body_details_futa",
    "scene_environment", "special_art",
})

def build_mode_subcat_show(db_path: str | None = None) -> dict[str, set[str]]:
    """
    Derive MODE_SUBCAT_SHOW จาก master_database.db (SQLite) โดยตรง
    คืน {mode: set_of_subcats} ที่ควรแสดงในแต่ละ mode
    ถ้าโหลด DB ไม่ได้ → fallback กลับเป็น set ว่าง (แสดงทุก subcat)

    [v6] เปลี่ยนจากอ่าน JSON → อ่าน SQLite โดยตรง (ลบ master_database.json แล้ว)
    """
    import sqlite3 as _sqlite3

    # หา SQLite DB path
    if db_path is None:
        _base = Path(__file__).parents[1]
        _candidates = [
            _base / "data" / "assets" / "db" / "master_database.db",
            _base / "data" / "master_database.db",
            Path.home() / "Documents" / "AI_Studio_Workspace" / "data" / "assets" / "db" / "master_database.db",
            Path.home() / "Documents" / "AI_Studio_Workspace" / "data" / "master_database.db",
        ]
        db_path = next((str(p) for p in _candidates if p.exists()), None)

    if not db_path or not os.path.exists(db_path):
        # Fallback: ไม่กรอง subcat เลย (แสดงทั้งหมด)
        return {"solo": set(), "couple": set(), "group": set()}

    try:
        conn = _sqlite3.connect(db_path)
        rows = conn.execute(
            "SELECT category, subcategory, mode FROM tags WHERE deprecated=0 AND subcategory != ''"
        ).fetchall()
        conn.close()
    except Exception:
        return {"solo": set(), "couple": set(), "group": set()}

    # Collect subcat → min_mode จาก DB
    # mode priority: all < solo < couple < group
    _MODE_RANK = {"all": 0, "solo": 1, "couple": 2, "group": 3}
    subcat_min_mode: dict[str, int] = {}
    subcat_bypass: set[str] = set()

    for cat_name, sc, m in rows:
        if not sc:
            continue
        if cat_name in _BYPASS_MODE_CATS:
            subcat_bypass.add(sc)
            continue
        rank = _MODE_RANK.get(m or "solo", 1)
        if sc not in subcat_min_mode or rank < subcat_min_mode[sc]:
            subcat_min_mode[sc] = rank

    # Cumulative (hierarchical): group ⊃ couple ⊃ solo
    # solo   → rank ≤ 1 (all + solo)
    # couple → rank ≤ 2 (all + solo + couple) — เห็นทุกอย่างของ solo ด้วย
    # group  → rank ≤ 3 (all + solo + couple + group) — เห็นทุกอย่าง
    result: dict[str, set[str]] = {"solo": set(), "couple": set(), "group": set()}

    for sc in subcat_bypass:
        for m in result:
            result[m].add(sc)

    for sc, min_rank in subcat_min_mode.items():
        if min_rank == 0:
            for m in result:
                result[m].add(sc)
        elif min_rank == 1:
            result["solo"].add(sc)
            result["couple"].add(sc)
            result["group"].add(sc)
        elif min_rank == 2:
            result["couple"].add(sc)
            result["group"].add(sc)
        elif min_rank == 3:
            result["group"].add(sc)

    return result


# ─────────────────────────────────────────────────────────────────────
# Persistence paths
# ─────────────────────────────────────────────────────────────────────
_PRIMARY_DIR  = Path.home() / "Documents" / "AI_Studio_Workspace"
_FALLBACK_DIR = _APP / "data"
TAGS_SAVE_DIR  = _PRIMARY_DIR if _PRIMARY_DIR.exists() else _FALLBACK_DIR
TAGS_SAVE_FILE = TAGS_SAVE_DIR / "tags_studio_state.json"

# ── Session state keys to persist ──────────────────────────────────────
PERSIST_GLOBALS: list[str] = [
    "sp_num_chars", "sp_active_char", "sp_quality", "sp_custom_qual",
    "sp_camera", "sp_neg_presets", "sp_custom_neg",
    "sp_extra", "sp_neg", "sp_auto_send", "sp_favorites", "sp_presets",
    "sp_scene_tags", "sp_view_tab", "sp_privacy_mode",
    "sp_auto_action_kw",
    "base_positive_prompt", "base_negative_prompt",
    "_saved_pos_prompt", "_saved_neg_prompt", "selected_tags_enhanced", "_saved_tags",
    "sp_neg_settings",
    # Style Studio wizard state — persist ข้ามหน้า
    "tag_source",
    "wiz_step", "wiz_global_sel", "wiz_global_pool",
    "_wiz_scene_ids", "qr_mode",
    "_prompt_is_break",
]

PERSIST_CHAR: list[str] = [
    "tags", "domain", "category", "rating", "gender", "mode",
    "mode_manual", "active_archs", "last_arch",
]

PERSIST_CHAR_EXTRA: list[str] = [
    "arch_merge_mode", "arch_rating_unlock", "show_arch_panel", "open_sub_single"
]

SESSION_DEFAULTS: dict = {
    "sp_num_chars": 1, "sp_active_char": 0, "sp_quality": "pony_xl",
    "sp_custom_qual": "", "sp_camera": "auto", "sp_neg_presets": [],
    "sp_custom_neg": "", "sp_extra": "", "sp_neg": "", "sp_scene_tags": [],
    "sp_shared_action_tags": [],  # couple/group actions — shared pool
    "sp_auto_send": True, "sp_search": "", "sp_favorites": [], "sp_presets": [],
    "sp_view_tab": "picker", "sp_privacy_mode": False,
    "sp_auto_action_kw": False,
}

# ── Ethnicity tag IDs ──────────────────────────────────────────────────
# ครอบคลุม Asian ethnicities: Japanese, Korean, Chinese, Thai (male+female)
# ใช้โดย tags_prompt.py เพื่อ dedup ใน couple/group — ป้องกัน ethnicity ของ char A ปนไป char B
ETHNICITY_TAG_IDS: frozenset[str] = frozenset({
    "msc_0847",  # Japanese female
    "msc_0848",  # Japanese male
    "msc_0849",  # Korean female
    "msc_0850",  # Korean male
    "msc_0851",  # Chinese female
    "msc_0852",  # Chinese male
    "msc_0853",  # Thai female
    "msc_0854",  # Thai male
})

# ── Semantic synonym groups ────────────────────────────────────────────
BREAST_SIZE_SYNONYMS: tuple[frozenset, ...] = (
    frozenset({"large breasts", "big breasts", "huge breasts", "massive breasts",
               "enormous breasts", "gigantic breasts", "busty", "big boobs",
               "d cup", "e cup", "f cup", "g cup", "full chest",
               "large chest", "big chest", "huge chest"}),
    frozenset({"small breasts", "flat chest", "tiny breasts", "petite breasts",
               "a cup", "flat", "no breasts", "nearly flat"}),
    frozenset({"medium breasts", "average breasts", "normal breasts",
               "b cup", "c cup", "b-c cup", "average chest", "normal chest",
               "modest breasts", "modest chest"}),
)

BODY_SHAPE_SYNONYMS: tuple[frozenset, ...] = (
    frozenset({"hourglass figure", "hourglass", "shapely", "curvy figure"}),
    frozenset({"slim", "slender", "thin", "lean body", "slim body"}),
)


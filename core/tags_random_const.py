# หน้าที่: Constants, Blueprints, Session helpers, Result dataclasses
# ที่มา: tags_random.py lines 39-332 (extracted for size management)
from __future__ import annotations
import random
from dataclasses import dataclass, field
import streamlit as st
from core.tags_const import (
    CHARACTER_ARCHETYPES, ARCHETYPE_PRESETS, RATING_POOL,
    MODE_TAGS, MODE_SUBCAT_SHOW, SUBCAT_RATING, MAX_CHARS,
    SCENE_CATS, ACTION_CATS, CHAR_CATS,
)

# ══════════════════════════════════════════════════════════════════════
# 🎯 ENHANCEMENT v4.0: CONFLICT DETECTION CONSTANTS
# ══════════════════════════════════════════════════════════════════════

# ── Comprehensive Conflict Groups ─────────────────────────────────────
_CONFLICT_GROUPS_COMPREHENSIVE = {
    # [BUG1 FIX] เหลือเฉพาะ groups ที่ "ใช้พร้อมกันจริงๆ ไม่ได้" เท่านั้น
    #
    # ❌ ลบออก: "quality"   → masterpiece + best quality + high quality ใช้ร่วมกันได้ เป็น additive
    # ❌ ลบออก: "detail"    → highly detailed + intricate + ultra detailed ใช้ร่วมกันได้ เป็น additive
    # ❌ ลบออก: "art_style" → _enforce_style_consistency() จัดการแยกอยู่แล้ว (double-filter = bug)
    # ✅ แก้ "location"     → ลบ "indoor"/"outdoor" ออก (กว้างเกิน หลาย tags มีคำนี้)
    #                          เหลือแค่ specific mutually-exclusive locations

    # Lighting time-of-day conflicts (ใช้ได้แค่เวลาเดียว)
    "lighting": {
        "day", "night", "sunset", "sunrise", "dawn", "dusk", "twilight",
        "bright sunlight", "dark night", "moonlight", "golden hour",
        "midday sun", "noon", "midnight", "evening light", "morning light"
    },
    # Weather conflicts (ฝนตก + แดดจ้า = ขัดแย้ง)
    "weather": {
        "sunny", "rainy", "snowy", "cloudy", "foggy", "stormy",
        "clear sky", "overcast", "rain", "snow", "storm", "fog",
        "heavy rain", "light rain", "blizzard", "drizzle"
    },
    # Location conflicts — เฉพาะ specific locations ที่ mutually exclusive
    # ลบ "indoor"/"outdoor"/"inside"/"outside" ออก เพราะหลาย tags มีคำเหล่านี้ใน prompt
    # เช่น "bedroom tag" และ "office tag" ต่างมี "indoor" → ผิดพลาดที่ตัด tag หนึ่งออก
    "location": {
        "beach", "forest", "mountain", "desert", "underwater",
        "outer space", "space station", "arctic", "jungle",
    },
    # Camera angle conflicts (มองได้แค่มุมเดียว)
    "camera": {
        "from above", "from below", "eye level", "dutch angle",
        "bird's eye view", "worm's eye view", "overhead view"
    },
    # Body position conflicts (ยืน + นั่ง + นอน พร้อมกันไม่ได้)
    "position": {
        "standing", "sitting", "lying", "kneeling", "squatting",
        "prone", "all fours", "on back", "on side", "on stomach",
        "crouching", "bending", "leaning"
    },
    # Camera distance conflicts (ช็อตเดียว)
    "distance": {
        "close-up", "extreme close-up", "medium shot", "full body",
        "cowboy shot", "long shot", "extreme long shot", "portrait"
    },
}

# ── Style Affinity Mapping (แท็กที่เข้ากันได้) ────────────────────
_STYLE_AFFINITY = {
    "realistic": {
        "allowed": {"photorealistic", "photo", "photograph", "professional photography", "4k", "8k", "hdr"},
        "forbidden": {"anime", "manga", "cartoon", "animated", "3d render", "painting", "sketch"}
    },
    "anime": {
        "allowed": {"manga", "anime style", "japanese animation", "cel shaded", "2d"},
        "forbidden": {"photorealistic", "realistic", "photo", "photograph", "3d render", "oil painting"}
    },
    "3d": {
        "allowed": {"3d render", "cgi", "rendered", "blender", "unreal engine"},
        "forbidden": {"anime", "manga", "2d", "flat", "cartoon", "photograph"}
    },
    "painting": {
        "allowed": {"oil painting", "watercolor", "digital painting", "brush strokes", "canvas"},
        "forbidden": {"photorealistic", "photo", "photograph", "anime", "3d render"}
    },
}

# ── NSFW Enhancement Constants ────────────────────────────────────────
_NSFW_CRITICAL_ANATOMY = {
    "female": {
        "breast_tags": ["breasts", "large breasts", "medium breasts", "small breasts", "nipples", "areola"],
        "genital_tags": ["pussy", "vagina", "clitoris", "labia"],
        "min_anatomy_count": 2  # ต้องมีอย่างน้อย 2 anatomy tags
    },
    "male": {
        "genital_tags": ["penis", "cock", "erection", "testicles", "balls"],
        "min_anatomy_count": 1  # ต้องมีอย่างน้อย 1 anatomy tag
    },
    "futa": {
        "breast_tags": ["breasts", "large breasts", "nipples"],
        "genital_tags": ["penis", "cock", "futanari", "futa cock"],
        "min_anatomy_count": 2  # ต้องมีทั้ง breast และ genital
    }
}

# ── Tag Count Limits per Category ─────────────────────────────────────
_TAG_LIMITS = {
    "character_appearance": {"min": 2, "max": 4, "optimal": 3},
    "character_body": {"min": 1, "max": 3, "optimal": 2},
    "character_hair": {"min": 1, "max": 3, "optimal": 2},
    "character_expression": {"min": 0, "max": 2, "optimal": 1},
    "clothing_outer": {"min": 0, "max": 3, "optimal": 2},
    "clothing_inner": {"min": 0, "max": 2, "optimal": 1},
    "body_details_female": {"min": 0, "max": 3, "optimal": 2},
    "body_details_male": {"min": 0, "max": 3, "optimal": 2},
    "body_details_futa": {"min": 0, "max": 3, "optimal": 2},
    "scene_environment": {"min": 0, "max": 4, "optimal": 2},
    "actions_explicit": {"min": 0, "max": 3, "optimal": 2},
    "special_art": {"min": 0, "max": 2, "optimal": 1},
}



# ── session helpers ───────────────────────────────────────────────────

def _tags(i: int) -> list:
    return list(st.session_state.get(f"c{i}_tags", []))


def _set_tags(i: int, ids: list) -> None:
    st.session_state[f"c{i}_tags"] = ids


def _open_subs(i: int) -> set:
    v = st.session_state.get(f"c{i}_open_sub", set())
    return set(v) if isinstance(v, (list, set)) else set()


# ── blueprints ────────────────────────────────────────────────────────
# แยก appearance blueprint ออกจาก action blueprint
# เพื่อให้ routing ไปยัง pool ที่ถูกต้องชัดเจน

# per-char appearance tags
# [CHAR-FOCUS v2] ลบ action categories ออกจาก blueprint ทั้งหมด
# action ไม่ถูกสุ่มอัตโนมัติอีกต่อไป → user เลือกเองจาก Action panel
# บูสต์ weight ตัวละครสำหรับ couple/group mode เพื่อให้ได้ character detail แน่นขึ้น
_RANDOM_BLUEPRINT: dict[str, list[tuple[str, float, int]]] = {
    "solo": [
        ("character_appearance", 4.0, 3),  # +1 max_pick
        ("character_body",       3.5, 2),
        ("character_hair",       3.0, 2),
        ("character_expression", 2.0, 1),
        ("clothing_outer",       2.5, 2),
        ("clothing_inner",       2.0, 1),
        ("body_details_female",  1.5, 1),
        ("body_details_male",    1.5, 1),
        ("body_details_futa",    1.5, 1),
        # [FACE FIX] face_type สุ่มผ่าน Layer 3 face_addon — ไม่สุ่มซ้ำจาก blueprint
        # เพื่อให้ gender-aware face pool ทำงาน (male ได้ male face, female ได้ female face)
        ("special_art",          1.0, 1),
    ],
    "couple": [
        ("character_appearance", 4.0, 3),  # couple ต้องการ detail เยอะ — ทั้ง 2 char ต้องชัดเจน
        ("character_body",       3.5, 2),
        ("character_hair",       3.0, 2),
        ("character_expression", 2.0, 1),
        ("clothing_outer",       2.5, 2),
        ("clothing_inner",       2.0, 1),
        ("body_details_female",  1.5, 1),
        ("body_details_male",    1.5, 1),
        ("body_details_futa",    1.5, 1),
        ("special_art",          0.8, 1),
    ],
    "group": [
        ("character_appearance", 4.0, 3),  # group = ต้องการ visual anchor ที่แน่นที่สุด
        ("character_body",       3.0, 2),
        ("character_hair",       3.0, 2),
        ("character_expression", 1.5, 1),
        ("clothing_outer",       2.5, 2),
        ("clothing_inner",       1.5, 1),
        ("body_details_female",  1.0, 1),
        ("body_details_male",    1.0, 1),
        ("body_details_futa",    0.8, 1),
        ("special_art",          0.5, 1),
    ],
}

# [CHAR-FOCUS v2] _ACTION_BLUEPRINT ถูก deprecated — ไม่ใช้แล้ว
# action ไม่ถูกสุ่มอัตโนมัติ → user เลือกเองจาก Action domain panel
# sp_shared_action_tags เป็น pool เดียวใช้ร่วมกันทุก char — เลือกครั้งเดียวพอ

# [BUG3 FIX] mode accept เดียว ใช้ทั้งไฟล์ — รวม "any" เพราะ scene_presets ใช้ mode="any"
_MODE_ACCEPT: dict[str, set[str]] = {
    "solo":   {"solo", "all", "any"},
    "couple": {"couple", "solo", "all", "any"},
    "group":  {"group", "couple", "solo", "all", "any"},
}

# [CLIP-OVERFLOW FIX] ลด target count สำหรับ multi-char mode
#
# ปัญหาเดิม: CLIP มี hard limit 77 tokens
#   group (12-17 tags/char × 3 chars) + prefix + action ≈ 190 tokens → action tokens หลุด CLIP ทั้งหมด
#   ผลลัพธ์: AI ไม่รู้ว่าต้องทำอะไร, ตัวละคร 3 ไม่มี attribute block, ภาพออกมามั่ว
#
# Budget: 77 tokens - prefix(~12) - interaction(~8) = ~57 token budget สำหรับ char blocks
#   group  (3 chars): 57/3 ≈ 19 tok/char → anchor(2) + attrs(8-9 tags avg 2 subwords) ≈ OK
#   couple (2 chars): 57/2 ≈ 28 tok/char → anchor(2) + attrs(12-13 tags)               ≈ OK
#   solo   (1 char):  57 tok/char → ไม่มีปัญหา ใช้ limit เดิมได้
_RANDOM_COUNT: dict[str, tuple[int, int]] = {
    "solo":   (10, 16),   # ไม่ลด — 1 char ไม่มีปัญหา CLIP overflow
    "couple": (8,  12),   # เดิม (12,18) → ลดเพื่อ fit ~28 tok/char budget
    "group":  (5,  8),    # เดิม (12,17) → ลดเพื่อ fit ~19 tok/char budget
}

# categories ที่เป็น action (→ sp_shared_action_tags)
_ACTION_CATS: frozenset[str] = ACTION_CATS   # Single Source of Truth — defined in tags_const.py
# categories ที่เป็น scene environment (→ sp_scene_tags)
_SCENE_CATS: frozenset[str] = SCENE_CATS     # Single Source of Truth — defined in tags_const.py
# appearance categories
_APPEARANCE_CATS: frozenset[str] = CHAR_CATS  # Single Source of Truth — defined in tags_const.py

# ── section gender guard (ยังใช้กรอง male/female archetype) ──────────
_ARCH_MALE_SECTIONS: frozenset[str] = frozenset({
    "🚹 ผู้ชาย (ทั่วไป)",
    "🔞🚹 ผู้ชาย (18+)",
})

_ARCH_NEUTRAL_SECTIONS: frozenset[str] = frozenset({
    "🐾 สาวสัตว์ (Kemonomimi)",
    "🔞 แฟนตาซี / มอนสเตอร์",
})

# [backward compat] ใช้ใน _get_appearance_archetypes — ครอบทุก section ที่มีใน CHARACTER_ARCHETYPES
_ARCH_APPEARANCE_SECTIONS: frozenset[str] = frozenset({
    "💼 อาชีพ / บทบาท", "⚔️ แอ็คชั่น", "🌏 เชื้อชาติ",
    "🚹 ผู้ชาย (ทั่วไป)", "🔞🚹 ผู้ชาย (18+)",
    "🧙 แฟนตาซี", "🔞 แฟนตาซี / มอนสเตอร์",
    "🐾 สาวสัตว์ (Kemonomimi)",
})


# ── random layer control ──────────────────────────────────────────────

@dataclass
class RandomLayers:
    """ควบคุมว่าจะสุ่ม layer ไหนบ้างใน _random_archetype_char
    True = สุ่ม (default), False = ข้ามทั้ง layer นั้น
    """
    template:         bool = True   # Layer 1 — Character Template (archetype)
    outfit:           bool = True   # Layer 2 — Outfit
    body:             bool = True   # Layer 3 — Body Details + Face
    body_state:       bool = True   # Layer 4 — Body State (nude/ecchi)
    scene:            bool = True   # Layer 5 — Scene Preset
    expression:       bool = True   # Layer 6 — Expression
    nationality:      bool = True   # Layer 7 — Nationality accent
    force_body_state: str  = ""     # ถ้าไม่ว่าง → บังคับใช้ label นี้แทนสุ่ม (เช่น "🔞 เปลือย")

    @classmethod
    def all_on(cls) -> "RandomLayers":
        """สุ่มทุก layer (default)"""
        return cls()

    @classmethod
    def all_off(cls) -> "RandomLayers":
        """ไม่สุ่มเลย (ใช้สำหรับ test)"""
        return cls(False, False, False, False, False, False, False)


# ── result dataclass ──────────────────────────────────────────────────

@dataclass
class CharRandomResult:
    """ผลลัพธ์จาก _random_archetype_char — routing ชัดเจนแต่ละ pool"""
    char_ids:    list[str] = field(default_factory=list)  # → c{i}_tags
    scene_ids:   list[str] = field(default_factory=list)  # → sp_scene_tags
    action_ids:  list[str] = field(default_factory=list)  # → sp_shared_action_tags
    toast_label: str = ""


# ── helpers ───────────────────────────────────────────────────────────

def _get_appearance_archetypes(gender: str = "female", rating: str = "sfw") -> list[str]:
    result: list[str] = []
    _is_nsfw = rating in ("nsfw", "ecchi")
    cur_section: str | None = None
    for k, v in CHARACTER_ARCHETYPES.items():
        if v is None:
            cur_section = k
            continue
        if isinstance(v, list) and not v:
            continue
        # _ARCH_APPEARANCE_SECTIONS ครอบทุก section ใน ARCHETYPE_PRESETS แล้ว
        if cur_section not in _ARCH_APPEARANCE_SECTIONS:
            continue
        _is_male_section    = cur_section in _ARCH_MALE_SECTIONS
        _is_neutral_section = cur_section in _ARCH_NEUTRAL_SECTIONS
        if gender == "female" and _is_male_section:
            continue
        if gender == "male" and not _is_male_section and not _is_neutral_section:
            continue
        if not _is_nsfw and "🔞" in k:
            continue
        result.append(k)
    return result


def _get_effective_mode() -> str:
    num_chars = st.session_state.get("sp_num_chars", 1)
    mode = "group" if num_chars >= 3 else "couple" if num_chars == 2 else "solo"
    return mode if mode in _RANDOM_BLUEPRINT else "solo"


def _get_rating(ci_idx: int) -> str:
    """[BUG2 FIX] อ่าน rating จาก sp_global_rating เป็นหลัก
    [SAFETY FIX] default เป็น sfw และ validate ค่าที่ได้"""
    _RATING_RANK    = {"sfw": 0, "ecchi": 1, "nsfw": 2}
    _RATING_BY_RANK = {0: "sfw", 1: "ecchi", 2: "nsfw"}
    num_chars      = st.session_state.get("sp_num_chars", 1)
    global_rating  = st.session_state.get("sp_global_rating", "sfw")  # [SAFETY] default sfw
    
    # Validate global_rating
    if global_rating not in _RATING_RANK:
        from .logger import get_logger
        logger = get_logger()
        logger.warning(f"Invalid global_rating '{global_rating}', fallback to 'sfw'")
        global_rating = "sfw"
        st.session_state["sp_global_rating"] = "sfw"
    
    _max_r = max(
        _RATING_RANK.get(st.session_state.get(f"c{j}_rating", global_rating), 0)
        for j in range(num_chars)
    )
    base = _RATING_RANK.get(global_rating, 0)  # [SAFETY] default 0 = sfw
    return _RATING_BY_RANK[max(base, _max_r)]



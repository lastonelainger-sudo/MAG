# ─────────────────────────────────────────────────────────────────────
# Prompt builder — Tags Studio  (v3 rewrite — clean pipeline)
#
# DESIGN:
#   Filter 3 ชั้นเท่านั้น:
#     1. gender mismatch  — ตัด tag ที่ gender field ขัดแย้ง char จริง
#     2. futa-only token  — ตัด futanari tokens เมื่อ char ไม่ใช่ futa
#     3. exact dedup      — ตัด token ซ้ำ
#
#   ไม่มี _SCENE_EXTRA_BLOCK, scene token cache, body_detail count limit
#   One-Click inject gender anchor (1boy/1girl/1futa) → ไม่ต้องเดา gender
# ─────────────────────────────────────────────────────────────────────
from __future__ import annotations
import streamlit as st
from core.master_db import get_master_db
from core.tags_const import QUALITY_PRESETS, CAMERA_PRESETS, ANGLE_DEFAULT_FRAMING, FRAMING_PRESETS, get_mode_base_tags, NEVER_PROMOTE_CATS


# ══════════════════════════════════════════════════════════════════════
# 🎯 ENHANCEMENT v4.0: QUALITY VALIDATION CONSTANTS
# ══════════════════════════════════════════════════════════════════════

# ── Quality Markers ───────────────────────────────────────────────────
_QUALITY_POSITIVE = {
    "masterpiece", "best quality", "high quality", "ultra detailed",
    "highly detailed", "intricate", "professional", "sharp focus",
    "8k", "4k", "highres", "absurdres"
}

_QUALITY_NEGATIVE = {
    "low quality", "worst quality", "bad quality", "amateur",
    "blurry", "out of focus", "poorly drawn", "bad anatomy",
    "jpeg artifacts", "compression artifacts"
}

# ── NSFW Explicitness Boosters ────────────────────────────────────────
# ── NSFW meta-signal boost tokens (inject ด้านหน้า prompt สำหรับ nsfw rating)
# หมายเหตุ: เจตนาเฉพาะ meta-signal เท่านั้น — ไม่ inject anatomy (pussy/penis/breasts ฯลฯ)
# เพราะ anatomy tags ควรมาจาก tag selection ของ user เท่านั้น
_NSFW_BOOST_TOKENS: dict[str, list[str]] = {
    "female": ["nsfw", "explicit", "uncensored"],
    "male":   ["nsfw", "explicit", "uncensored"],
    "futa":   ["nsfw", "explicit", "uncensored", "futanari"],
}

# ── Tag Priority Order (สำหรับ sorting) ──────────────────────────────
_CATEGORY_PRIORITY = {
    "character_appearance": 1,
    "character_body": 2,
    "character_hair": 3,
    "clothing_outer": 4,
    "clothing_inner": 5,
    "character_expression": 6,
    "body_details_female": 7,
    "body_details_male": 7,
    "body_details_futa": 7,
    "scene_environment": 8,
    "fluids_effects": 9,
    "actions_explicit": 10,
    "actions_intimate": 11,
    "actions_general": 12,
    "special_art": 13,
}




def _tags(i: int) -> list[str]:
    """รวม manual tags + style/wizard tags (dedup) — กรอง None/falsy ออก"""
    manual = [t for t in st.session_state.get(f"c{i}_tags", []) if t]
    style  = [t for t in st.session_state.get(f"c{i}_style_tags", []) if t]
    seen   = set(manual)
    return manual + [t for t in style if t not in seen]


def _mode_from_n(n: int) -> str:
    return "group" if n >= 3 else "couple" if n == 2 else "solo"


# ── gender conflict sets ──────────────────────────────────────────────

_MALE_ONLY: frozenset[str] = frozenset({
    "penis", "cock", "dick", "erection", "testicles", "balls",
    "bulge", "prostate", "1boy", "solo male", "yaoi", "gay orgy",
})

_FEMALE_ONLY: frozenset[str] = frozenset({
    "pussy", "vagina", "clitoris", "vulva", "labia", "womb", "uterus",
    "female ejaculation", "squirting", "oviposition", "1girl", "solo female",
    # [BUG FIX] female clothing tokens — กรองออกจาก male char
    # ป้องกัน: cin_0009 (gender=all ก่อนแก้ DB) หรือ future regressions
    "sports bra", "yoga pants", "bra", "panties", "lingerie", "skirt",
    "thighhighs", "stockings", "fishnets", "garter",
    "maid outfit", "nurse outfit", "bikini top",
})

_FUTA_ONLY: frozenset[str] = frozenset({
    "futanari", "futa", "futa on female", "futa on male", "futa on futa",
    "double futa", "older futa", "young futa", "tall futa", "slim futa", "1futa",
})

_COUNT_TOKENS: frozenset[str] = frozenset({
    "1girl", "1boy", "1futa", "1other",
    "2girls", "2boys", "2futas", "3girls", "3boys", "4girls", "4boys",
    "multiple girls", "multiple boys", "multiple futas",
})

_SCENE_CATEGORIES: frozenset[str] = frozenset({
    "actions_explicit", "actions_general", "actions_intimate",
    "fluids_effects", "scene_environment",
})


def _gender_conflict(token: str, char_gender: str) -> bool:
    """True = token ขัดแย้งกับ char_gender"""
    tl = token.lower()
    if char_gender == "male":
        return tl in _FEMALE_ONLY or tl in _FUTA_ONLY
    if char_gender == "female":
        return tl in _MALE_ONLY or tl in _FUTA_ONLY
    if char_gender == "futa":
        return tl in _MALE_ONLY
    return False


# ══════════════════════════════════════════════════════════════════════
# 🎯 ENHANCEMENT v4.0: VALIDATION FUNCTIONS
# ══════════════════════════════════════════════════════════════════════

def _validate_prompt_quality(prompt: str) -> dict:
    """
    ตรวจสอบคุณภาพของ prompt
    Returns: dict with validation results
    """
    tokens = [t.strip().lower() for t in prompt.split(",")]
    
    quality_positive_count = sum(1 for t in tokens if t in _QUALITY_POSITIVE)
    quality_negative_count = sum(1 for t in tokens if t in _QUALITY_NEGATIVE)
    
    has_conflict = quality_positive_count > 0 and quality_negative_count > 0
    token_count = len(tokens)
    
    # ตรวจสอบ duplicate tokens
    unique_tokens = set(tokens)
    has_duplicates = len(tokens) != len(unique_tokens)
    
    return {
        "token_count": token_count,
        "unique_count": len(unique_tokens),
        "quality_positive": quality_positive_count,
        "quality_negative": quality_negative_count,
        "has_quality_conflict": has_conflict,
        "has_duplicates": has_duplicates,
        "is_valid": not has_conflict and not has_duplicates
    }


def _boost_nsfw_explicitness(tokens: list[str], gender: str, rating: str) -> list[str]:
    """
    เพิ่มความ explicit ให้ NSFW prompt — เฉพาะ non-Pony models เท่านั้น

    [BUG3 FIX] สามเงื่อนไขที่แก้:
    1. Skip สำหรับ Pony quality — Pony ใช้ rating_explicit system ไม่ใช้ "nsfw"/"explicit"
       การ inject คำเหล่านี้ใน Pony prompt ทำให้ AI สับสนและภาพ quality แย่ลง
    2. Semantic dedup — ตรวจว่ามี token ที่มีความหมายเดียวกันอยู่แล้วหรือไม่
       เช่น "completely nude" อยู่แล้ว → ไม่ inject "nude" ซ้ำ
    3. ไม่ inject anatomy tokens (pussy, breasts, nipples, penis) — tags เหล่านี้
       ควรมาจาก tag selection จริงๆ เท่านั้น ไม่ใช่ boost อัตโนมัติ
    """
    if rating != "nsfw":
        return tokens

    if gender not in _NSFW_BOOST_TOKENS:
        return tokens

    # Skip boost สำหรับ Pony models
    q_key = st.session_state.get("sp_quality", "")
    if "pony" in q_key.lower():
        return tokens

    boost_tokens = _NSFW_BOOST_TOKENS.get(gender, [])

    # Semantic dedup — ตรวจ substring เพื่อ block duplicate concept
    existing_joined = " ".join(t.lower() for t in tokens)

    added = []
    for boost in boost_tokens:
        # ข้าม exact match
        if boost in (t.lower() for t in tokens):
            continue
        # ข้าม semantic duplicate เช่น "nude" กับ "completely nude"
        if boost in existing_joined:
            continue
        added.append(boost)

    # เพิ่มไว้ด้านหน้า prompt (priority สูง)
    return added + tokens


def _smart_token_ordering(tag_ids: list[str], db) -> list[str]:
    """
    เรียงลำดับ tags ตาม category priority
    Tags สำคัญ (character, body) อยู่ด้านหน้า
    Tags รอง (scene, action) อยู่ด้านหลัง
    """
    # จัดกลุ่มตาม category
    categorized: dict[int, list[str]] = {}
    uncategorized: list[str] = []
    
    for tid in tag_ids:
        tag = db.get_tag_by_id(tid)
        if not tag:
            uncategorized.append(tid)
            continue
        
        cat = tag.get("category", "")
        priority = _CATEGORY_PRIORITY.get(cat, 999)
        
        if priority not in categorized:
            categorized[priority] = []
        categorized[priority].append(tid)
    
    # เรียงตาม priority
    result = []
    for priority in sorted(categorized.keys()):
        result.extend(categorized[priority])
    result.extend(uncategorized)
    
    return result


def _enhanced_token_dedup(tokens: list[str]) -> list[str]:
    """
    Deduplication แบบ case-insensitive + near-duplicate detection

    [BUG4 FIX] เปลี่ยนจาก "keep longer" → "keep first"
    เหตุผล:
    - SD/Pony ให้ weight สูงกับ token ที่อยู่ด้านหน้า → first = higher priority
    - "keep longer" เปลี่ยน VALUE แต่ตำแหน่งยังอยู่เดิม → พฤติกรรม inconsistent
    - "keep first" ตรงไปตรงมา สอดคล้องกับ first-wins pattern ในส่วนอื่นของระบบ

    Near-duplicate detection:
    - ตัด trailing 's' สำหรับ normalization เท่านั้น (เช่น "breasts" ≈ "breast")
    - เก็บ token แรกที่พบ (first-wins)
    """
    seen_lower: dict[str, str] = {}  # normalized_key -> original token (first occurrence)

    for token in tokens:
        token_lower = token.lower().strip()
        if not token_lower:
            continue

        # Normalize: ตัด trailing 's' เพื่อ catch near-duplicates
        normalized = token_lower.rstrip('s') if token_lower.endswith('s') else token_lower

        if normalized not in seen_lower:
            seen_lower[normalized] = token  # first-wins: เก็บ token แรก

    return list(seen_lower.values())


# ── char prompt ───────────────────────────────────────────────────────

def _build_char_prompt(i: int) -> str:
    char_gender = st.session_state.get(f"c{i}_gender", "all")
    char_rating = st.session_state.get(f"c{i}_rating", "sfw")
    seen: set[str] = set()
    tokens: list[str] = []
    tag_ids_used: list[str] = []

    for tid in _tags(i):
        if not tid:
            continue
        if tid.startswith("raw:"):
            for tok in tid[4:].strip().split(","):
                t = tok.strip()
                if not t:
                    continue
                tl = t.lower()
                if tl in seen or tl in _COUNT_TOKENS:
                    continue
                if char_gender not in ("all", "other") and _gender_conflict(t, char_gender):
                    continue
                if char_gender not in ("futa", "all", "other") and tl in _FUTA_ONLY:
                    continue
                seen.add(tl)
                tokens.append(t)
            continue

        tag = get_master_db().get_tag_by_id(tid)
        if not tag:
            continue
        
        tag_gender = tag.get("gender", "all")
        tag_cat    = tag.get("category", "")

        # [BUG2 FIX] ย้าย tag_ids_used.append ลงมาหลัง filter ทั้งหมด
        # เดิม: append ก่อน category/gender check → tag_ids_used มี IDs ที่ filtered-out
        # แก้: append หลัง pass ทุก filter เท่านั้น

        if tag_cat in _SCENE_CATEGORIES:
            continue

        if (char_gender not in ("all", "other")
                and tag_gender not in ("all",)
                and tag_gender != char_gender):
            continue

        tag_ids_used.append(tid)  # ← เลื่อนมาที่นี่ — หลังผ่าน filter แล้ว

        for tok in tag.get("prompt", "").split(","):
            t = tok.strip()
            if not t:
                continue
            tl = t.lower()
            if tl in seen or tl in _COUNT_TOKENS:
                continue
            if char_gender not in ("all", "other") and _gender_conflict(t, char_gender):
                continue
            if char_gender not in ("futa", "all", "other") and tl in _FUTA_ONLY:
                continue
            seen.add(tl)
            tokens.append(t)

    # ── Post-processing ────────────────────────────────────────────────
    # [BUG2 FIX] ลบ _smart_token_ordering ออก — dead code
    # เดิม: tag_ids_used = _smart_token_ordering(...) แต่ผลไม่เคยถูกใช้สร้าง tokens ใหม่
    # ผลลัพธ์: tokens ยังอยู่ลำดับเดิมเสมอ ทำให้การ reorder ไม่มีผลและ misleading
    
    # 1. Enhanced deduplication
    tokens = _enhanced_token_dedup(tokens)
    
    # 2. NSFW explicitness boost (Pony-aware, semantic-dedup)
    tokens = _boost_nsfw_explicitness(tokens, char_gender, char_rating)

    return ", ".join(tokens)


# ── gender mode detector (single source of truth) ─────────────────────

def detect_gender_mode(num_chars: int) -> tuple[str, str]:
    """คืน (effective_mode, gender_for_mode) — ใช้ร่วมกันทั้งระบบ"""
    mode = _mode_from_n(num_chars)
    genders = [st.session_state.get(f"c{i}_gender", "all") for i in range(num_chars)]
    explicit = [g for g in genders if g not in ("all", "other", None)]
    gset = set(explicit)

    if mode == "solo":
        return "solo", (explicit[0] if explicit else "all")

    if mode == "couple":
        if len(explicit) < 2:              return "couple", "hetero"
        if gset == {"female"}:             return "couple", "yuri"
        if gset == {"male"}:               return "couple", "yaoi"
        if gset == {"female", "male"}:     return "couple", "hetero"
        if "futa" in gset and "female" in gset: return "couple", "futa"
        if "futa" in gset and "male" in gset:   return "couple", "futa_boy"
        if gset == {"futa"}:               return "couple", "futa_futa"
        return "couple", "hetero"

    # group
    if not explicit:                       return "group", "mixed"
    if gset == {"female"}:                 return "group", "yuri"
    if gset == {"male"}:                   return "group", "yaoi"
    if "futa" in gset:                     return "group", "futa"
    if "female" in gset and "male" in gset: return "group", "mixed"
    return "group", "mixed"


def _build_person_count(num_chars: int) -> str:
    genders = [st.session_state.get(f"c{i}_gender", "all") for i in range(num_chars)]
    explicit = [g for g in genders if g not in ("all", "other", None)]
    if not explicit:
        n_f = (num_chars + 1) // 2
        counts: dict[str, int] = {"female": n_f}
        if num_chars - n_f: counts["male"] = num_chars - n_f
    else:
        fallback = max(set(explicit), key=explicit.count)
        counts = {}
        for g in genders:
            g = g if g not in ("all", "other", None) else fallback
            counts[g] = counts.get(g, 0) + 1

    parts = []
    reinforcements = []  # "multiple girls/boys" reinforcement tokens
    for g, n in sorted(counts.items()):
        if g == "female":
            tok = f"{n}girl" if n == 1 else f"{n}girls"
            parts.append(f"({tok}:1.3)" if n > 1 else tok)
            # [MULTI-CHAR FIX] เพิ่ม "multiple girls" เป็น reinforcement เมื่อ n>=2
            # Pony model เรียนรู้จาก Danbooru ที่ใช้ "multiple girls" เป็น signal แยกตัวละคร
            if n >= 2:
                reinforcements.append("multiple girls")
        elif g == "male":
            tok = f"{n}boy" if n == 1 else f"{n}boys"
            parts.append(f"({tok}:1.3)" if n > 1 else tok)
            if n >= 2:
                reinforcements.append("multiple boys")
        elif g == "futa":
            tok = f"{n}futa" if n == 1 else f"{n}futas"
            parts.append(f"({tok}:1.3)" if n > 1 else tok)
            if n >= 2:
                reinforcements.append("multiple futas")
        else:
            parts.append(f"{n}people")
    return ", ".join(parts + reinforcements)


def _build_scene(num_chars: int) -> str:
    """Slot 2 — SCENE: สิ่งแวดล้อม/background เท่านั้น (sp_scene_tags)
    ไม่รวม sp_shared_action_tags อีกต่อไป — action อยู่ใน _build_interaction()
    """
    has_futa = any(
        st.session_state.get(f"c{i}_gender", "all") == "futa"
        for i in range(num_chars)
    )
    toks: list[str] = []
    seen: set[str] = set()
    for tid in list(st.session_state.get("sp_scene_tags", [])):
        if not tid:
            continue
        raw = tid[4:].strip() if tid.startswith("raw:") else None
        source_toks = raw.split(",") if raw else []
        if not raw:
            tag = get_master_db().get_tag_by_id(tid)
            if tag:
                source_toks = tag.get("prompt", "").split(",")
        for tok in source_toks:
            t = tok.strip()
            if not t or t.lower() in seen:
                continue
            if not has_futa and t.lower() in _FUTA_ONLY:
                continue
            seen.add(t.lower())
            toks.append(t)
    return ", ".join(toks)


def _build_interaction(num_chars: int, exclude: "set[str] | None" = None) -> str:
    """Slot 7 — INTERACTION: shared actions (sp_shared_action_tags)
    
    v7.0+: Composition-level focus with model-aware adaptive weight boost.
    
    Model Profiles (optimized for different models):
    
    SDXL (Higher boost needed):
      - Solo: 1.0    | 2 chars: 1.12  | 3+ chars: 1.18
    
    Pony (Softer boost, lower CFG friendly):
      - Solo: 1.0    | 2 chars: 1.08  | 3+ chars: 1.13
    
    PonyRealism (Similar to Pony, even softer):
      - Solo: 1.0    | 2 chars: 1.06  | 3+ chars: 1.10
    
    Default: Auto-detect from sp_model_type (falls back to SDXL)
    
    CFG Awareness:
      If CFG < 6.0 and Pony model → reduce boost by 0.03 (avoid rigidity)
    
    Behavior:
    - 1 char:  plain tokens (no weight)
    - 2 chars: gentle boost (model-dependent)
    - 3+ chars: strong boost (Attention Dilution compensation)
    
    Args:
        num_chars: character count (determines boost weight)
        exclude: deprecated, kept for backward compat
    
    Returns:
        Action tokens, optionally weighted. Example:
          SDXL 1 char:     "kissing, moaning"
          Pony 2 chars:    "(kissing:1.08), (moaning:1.08)"
          Pony 3+ chars:   "(kissing:1.13), (moaning:1.13)"
    """
    import streamlit as st
    
    # ── Model-aware weight profiles ─────────────────────────────────────────
    _MODEL_PROFILES = {
        "sdxl": {"solo": 1.0, "couple": 1.12, "group": 1.18},
        "sd15": {"solo": 1.0, "couple": 1.14, "group": 1.20},
        "pony": {"solo": 1.0, "couple": 1.08, "group": 1.13},
        "ponyrealism": {"solo": 1.0, "couple": 1.06, "group": 1.10},
    }
    
    def _get_model_profile():
        """Detect model type and return weight profile"""
        model_key = st.session_state.get("sp_model_type", "sdxl").lower()
        # Normalize model names
        if "ponyrealism" in model_key:
            return _MODEL_PROFILES.get("ponyrealism", _MODEL_PROFILES["sdxl"])
        elif "pony" in model_key:
            return _MODEL_PROFILES.get("pony", _MODEL_PROFILES["sdxl"])
        elif "sd1.5" in model_key or "sd15" in model_key:
            return _MODEL_PROFILES.get("sd15", _MODEL_PROFILES["sdxl"])
        else:
            return _MODEL_PROFILES.get("sdxl", _MODEL_PROFILES["sdxl"])
    
    def _should_reduce_boost_for_low_cfg():
        """Check if we should reduce boost due to low CFG (Pony soft rendering)"""
        model_key = st.session_state.get("sp_model_type", "sdxl").lower()
        # Only apply for Pony models
        if "pony" not in model_key:
            return False
        # Check CFG scale (if available)
        cfg = st.session_state.get("_cfg_scale", 7.0)  # Default 7.0
        # If CFG < 6.0, reduce boost to avoid rigidity
        return cfg < 6.0
    _ANCHOR_MAP = {"female": "1girl", "male": "1boy", "futa": "1futa"}
    _ANCHOR_PLURAL: dict[str, dict[int, str]] = {
        "female": {1: "1girl",  2: "2girls", 3: "3girls", 4: "4girls", 5: "5girls"},
        "male":   {1: "1boy",   2: "2boys",  3: "3boys",  4: "4boys",  5: "5boys"},
        "futa":   {1: "1futa",  2: "2futas", 3: "3futas", 4: "4futas", 5: "5futas"},
    }

    has_futa = any(
        st.session_state.get(f"c{i}_gender", "all") == "futa"
        for i in range(num_chars)
    )
    # ── [MODE BLEED SAFETY NET] กรอง tags ตาม current mode ────────────
    # ป้องกัน couple/group tags หลุดไปใน solo prompt (หรือ group tags ใน couple)
    _cur_mode = "solo" if num_chars < 2 else "couple" if num_chars == 2 else "group"
    _ALLOWED_BY_MODE: dict[str, frozenset] = {
        "solo":   frozenset({"solo", "all"}),
        "couple": frozenset({"solo", "couple", "all"}),
        "group":  frozenset({"solo", "couple", "group", "all"}),
    }
    _interaction_ok_modes = _ALLOWED_BY_MODE[_cur_mode]
    seen: set[str] = set(exclude or set())
    toks: list[str] = []
    for tid in list(st.session_state.get("sp_shared_action_tags", [])):
        if not tid:
            continue
        raw = tid[4:].strip() if tid.startswith("raw:") else None
        source_toks = raw.split(",") if raw else []
        if not raw:
            tag = get_master_db().get_tag_by_id(tid)
            if tag:
                # [MODE BLEED SAFETY NET] skip tags ที่ไม่ match current mode
                if tag.get("mode", "all") not in _interaction_ok_modes:
                    continue
                source_toks = tag.get("prompt", "").split(",")
        for tok in source_toks:
            t = tok.strip()
            if not t or t.lower() in seen:
                continue
            if not has_futa and t.lower() in _FUTA_ONLY:
                continue
            seen.add(t.lower())
            toks.append(t)

    if not toks:
        return ""

    if num_chars < 2:
        return ", ".join(toks)

    # ── v7.0+ ENHANCED: Model-Aware Adaptive Weight Boost ──────────────────
    # Get model profile and apply Pony-optimized weights
    profile = _get_model_profile()
    reduce_for_low_cfg = _should_reduce_boost_for_low_cfg()
    
    # Determine weight based on character count and model
    if num_chars == 2:
        action_weight = profile["couple"]
    else:  # 3+
        action_weight = profile["group"]
    
    # ── Pony-specific CFG adjustment ────────────────────────────────────────
    # If CFG is very low (< 6.0) and using Pony, reduce boost slightly
    # to avoid image rigidity (Pony renders softer with low CFG)
    if reduce_for_low_cfg:
        action_weight -= 0.03  # Gentle reduction (e.g., 1.13 → 1.10)
        action_weight = max(action_weight, 1.0)  # Never go below 1.0
    
    # Apply model-optimized weight to all action tokens
    boosted = [f"({tok}:{round(action_weight, 2)})" for tok in toks]

    # ── [ROLE-INJECT FIX] อ่าน sp_char_roles → สร้าง role context ใน prompt ──
    # ปัญหาเดิม: sp_char_roles ถูก assign ใน random (male=active, females=passive)
    #             แต่ _build_interaction ไม่เคยอ่าน → roles ถูกทิ้งทั้งหมด
    #             → AI ไม่รู้ว่าใครทำกับใคร → ภาพออกมาไม่ถูก composition
    # แก้: อ่าน roles → inject gender count + role context tokens
    # เช่น: group (1boy active + 2girls passive) → prepend "1boy, 2girls"
    #   เพื่อให้ CLIP เชื่อม action กับ composition ที่ถูกต้อง
    _roles: dict = st.session_state.get("sp_char_roles") or {}
    if _roles and num_chars >= 2:
        _genders = [st.session_state.get(f"c{i}_gender", "all") for i in range(num_chars)]

        # สร้าง role-count context: "1boy, 2girls" หรือ "1boy, 1girl" ตาม actual roles
        _active_male   = sum(1 for i, g in enumerate(_genders)
                             if g == "male"   and _roles.get(str(i)) == "active")
        _active_female = sum(1 for i, g in enumerate(_genders)
                             if g in ("female", "futa") and _roles.get(str(i)) in ("active", "both"))
        _passive_female = sum(1 for i, g in enumerate(_genders)
                              if g in ("female", "futa") and _roles.get(str(i)) == "passive")
        _passive_male  = sum(1 for i, g in enumerate(_genders)
                             if g == "male"   and _roles.get(str(i)) == "passive")

        # inject context token: "Xboy with Ygirls" / "Xgirls" ตาม role pattern
        _role_ctx: list[str] = []
        if _active_male >= 1 and _passive_female >= 1:
            # gangbang pattern: 1boy + 2girls passive
            _m_tok = f"{_active_male}boy" if _active_male == 1 else f"{_active_male}boys"
            _f_tok = f"{_passive_female}girl" if _passive_female == 1 else f"{_passive_female}girls"
            _role_ctx = [f"{_m_tok}", f"with {_f_tok}"]
        elif _active_female >= 1 and _passive_male >= 1:
            # reverse pattern: females active, males passive
            _f_tok = f"{_active_female}girl" if _active_female == 1 else f"{_active_female}girls"
            _m_tok = f"{_passive_male}boy" if _passive_male == 1 else f"{_passive_male}boys"
            _role_ctx = [f"{_f_tok}", f"with {_m_tok}"]
        elif _passive_female == 0 and _active_female >= 2:
            # all-female: all both roles
            pass  # ไม่ต้อง inject — ปล่อยให้ action token ทำงานเอง

        # inject role_ctx เข้าต้น interaction block ด้วย weight เดียวกัน
        if _role_ctx:
            _ctx_boosted = [f"({tok}:{round(action_weight, 2)})" for tok in _role_ctx
                           if tok.lower() not in seen]
            boosted = _ctx_boosted + boosted

    return ", ".join(boosted)


# ── Prompt Config Validator ──────────────────────────────────────────

def validate_prompt_config() -> dict:
    """ตรวจสอบ session state ก่อน generate prompt (v4.2)

    Returns:
        {
            "ok":       bool         — True = ไม่มี error (warning ได้)
            "warnings": list[str]    — แจ้งเตือนที่ไม่ block
            "errors":   list[str]    — ปัญหาที่ควรแก้ก่อน generate
        }
    """
    s          = st.session_state
    num_chars  = s.get("sp_num_chars", 1)
    shared_act = s.get("sp_shared_action_tags", [])
    imap       = s.get("sp_interaction_map")

    warnings: list[str] = []
    errors:   list[str] = []

    # Rule 1: ต้องมีตัวละครอย่างน้อย 1 ตัว
    if num_chars < 1:
        errors.append("❌ ต้องมีตัวละครอย่างน้อย 1 ตัว")

    # Rule 2: shared action ต้องการ >= 2 chars
    if shared_act and num_chars < 2:
        warnings.append(
            "⚠️ เลือก action แบบ couple/group แต่มีตัวละครแค่ 1 ตัว "
            "— กด ➕ เพื่อเพิ่มตัวละครหรือเปลี่ยน action เป็น solo"
        )

    # Rule 3: interaction map ชี้ไป index ที่ถูกลบ → แจ้งเตือน (จะ reset อัตโนมัติใน _build_interaction)
    if imap:
        src = imap.get("source", -1)
        tgt = imap.get("target", -1)
        if not (0 <= src < num_chars and 0 <= tgt < num_chars):
            warnings.append(
                "⚠️ Interaction map ชี้ไปที่ตัวละครที่ถูกลบแล้ว "
                "— ตั้ง 'ผู้กระทำ / เป้าหมาย' ใหม่ใน 🎬 การกระทำ"
            )
        elif src == tgt:
            warnings.append("⚠️ ผู้กระทำและเป้าหมายเป็นตัวละครเดียวกัน — ตั้งให้ต่างกัน")

    # Rule 4: มี shared action 3+ chars แต่ยังไม่ตั้ง interaction map → hint
    if not imap and shared_act and num_chars >= 3:
        warnings.append(
            "💡 มีตัวละคร 3+ คน — แนะนำตั้ง 'ผู้กระทำ → เป้าหมาย' "
            "ใน 🎬 การกระทำ เพื่อให้ AI รู้ว่าใครทำกับใคร"
        )

    # Rule 5: มี shared action แต่ตัวละครบางตัวยังไม่มี Tags → AI วาดการกระทำร่วมไม่ออก
    # เพราะ _build_interaction() ต้องการ char block ที่มีเนื้อหาของทุกตัวละครเพื่อ anchor weight
    if shared_act and num_chars >= 2:
        empty_chars = [
            i + 1
            for i in range(num_chars)
            if not s.get(f"c{i}_tags")
        ]
        if empty_chars:
            char_list = ", ".join(f"ตัวละคร {n}" for n in empty_chars)
            errors.append(
                f"❌ {char_list} ยังไม่มี Tags — AI จะวาดการกระทำร่วมไม่ออก "
                f"กรุณาเลือก Tags ให้ครบทุกตัวละครก่อน Generate"
            )

    return {"ok": len(errors) == 0, "warnings": warnings, "errors": errors}


# ── camera-position conflict filter ─────────────────────────────────
# Tags เหล่านี้บังคับ body orientation → ขัดแย้งกับ sex positions
# เมื่อ scene มี position/action keywords → strip tags เหล่านี้ออกจาก camera string
_RIGID_BODY_DIR_TAGS: frozenset[str] = frozenset({
    "face forward", "body facing forward", "straight-on view",
    "looking at viewer", "looking at camera", "eye contact",
    "facing viewer",
})

# Keywords ที่บ่งชี้ว่า scene มี sex/action position (regex-free, lower match)
_POSITION_KEYWORDS: frozenset[str] = frozenset({
    # penetration positions
    "cowgirl position", "reverse cowgirl", "missionary position",
    "doggy style", "doggystyle", "standing sex", "standing doggy",
    "mating press", "prone bone", "spitroast", "gangbang",
    "riding", "on top", "straddling",
    # general sex acts
    "vaginal sex", "anal sex", "oral sex", "sex", "intercourse",
    "blowjob", "cunnilingus", "handjob", "footjob", "paizuri",
    "69", "threesome", "foursome",
})


def _has_position_in_scene(scene_str: str) -> bool:
    """ตรวจว่า scene string มี position/action keywords หรือไม่"""
    sl = scene_str.lower()
    return any(kw in sl for kw in _POSITION_KEYWORDS)


def _strip_rigid_camera_tags(camera_str: str) -> str:
    """
    ตัด body-direction tags ออกจาก camera string เมื่อ scene มี position
    คงไว้เฉพาะ framing/angle tags (full body, front view ฯลฯ)
    """
    toks = []
    for tok in camera_str.split(","):
        t = tok.strip()
        if t.lower() not in _RIGID_BODY_DIR_TAGS:
            toks.append(t)
    return ", ".join(toks)



# filepath: core/tags_prompt.py
# action: MODIFY

# ── Attention Optimizer & Guard (v7.0) ──────────────────────────────
def _optimize_attention_distribution(prompt: str) -> str:
    """ป้องกัน anchor ซ้ำเกิน (> 5 ครั้ง) — ไม่แตะ :1.0 groups"""
    import re
    anchors = ["1girl", "1boy", "1futa"]
    for a in anchors:
        if prompt.lower().count(a) > 5:
            prompt = prompt.replace(f"{a}, {a}", a)

    # [BUG8 FIX] ลบ regex ที่ strip (attrs:1.0) ออกทั้งหมด
    # เดิม: re.sub strip ทุก (token:1.0) → ทำลาย Attention Anchoring grouping
    # ผลกระทบ: girl attributes ที่อยู่ใน (red hair, breasts:1.0) ถูก strip grouping
    #   → เหลือแค่ "red hair, breasts" ที่ไม่ผูกกับ anchor ใด
    #   → เมื่อ anchor ที่ 2 หายไป (bug#7) → attributes ของ girl2 ดูเหมือนของ boy
    #
    # (single_token:1.2) เช่น anchor → ยังคงอยู่ (regex จะไม่แตะ :1.2)
    # (multi,token:1.0) เช่น attribute block → คงไว้เพื่อ proximity grouping

    # ลบแค่ weight 1.0 แบบ token เดี่ยว (ไม่มี comma ข้างใน) เท่านั้น
    # เช่น (smiling:1.0) → smiling  (ไม่มีประโยชน์จริงๆ)
    # แต่ (red hair, big breasts:1.0) → คงไว้ (มีประโยชน์สำหรับ grouping)
    prompt = re.sub(r"\(([^:,]+):1\.0+\)", r"\1", prompt)
    return prompt

def _detect_collapse_risk(prompt: str) -> bool:
    """ตรวจความเสี่ยง collapse — เฉพาะกรณีที่ผิดปกติจริงๆ เดิม: "(1girl:" อยู่ใน prompt → return True เสมอ
    → ทุก multi-char prompt trigger warning ทั้งที่ปกติ (false positive 100%)
    แก้: ตรวจเฉพาะ anchor ซ้ำ ≥ 3 ครั้ง (แสดงว่า dedup ล้มเหลว)
    """
    # anchor ซ้ำ ≥ 3 ครั้ง = dedup บกพร่อง
    if prompt.lower().count("(1girl:") >= 3:
        return True
    if prompt.lower().count("(1boy:") >= 3:
        return True
    # count token ใน prefix ซ้ำเกินจำนวนจริง (เช่น 3girls แต่มี 1girl x4)
    if prompt.lower().count("1girl") > 4 and "3girls" not in prompt.lower():
        return True
    return False

# ── main builder ──────────────────────────────────────────────────────

def _build_full_prompt() -> str:
    s = st.session_state
    num_chars = s.get("sp_num_chars", 1)
    mode, gender_for_mode = detect_gender_mode(num_chars)

    # ── Slot 1: GLOBAL — quality ───────────────────────────────────────
    q_key   = s.get("sp_quality", "pony_xl")
    # [CTRL] ai_inject_quality — toggle ควบคุมการ inject quality prefix
    _raw_quality = s.get("sp_custom_qual", "").strip() if q_key == "custom" else QUALITY_PRESETS.get(q_key, "")
    quality = _raw_quality if s.get("ai_inject_quality", True) else ""

    # ── Slot 3: COUNT — mode / person count ───────────────────────────
    if mode == "group":
        mode_str = _build_person_count(num_chars)
    elif mode == "couple":
        mode_str = get_mode_base_tags(mode, gender_for_mode)
        # [v7.3] Auto inject couple action keywords
    else:
        mode_str = get_mode_base_tags(mode, gender_for_mode)

    # ── Slot 4: CAMERA — framing / angle ──────────────────────────────
    _cam_key = s.get("sp_camera", "auto")
    camera   = CAMERA_PRESETS.get(_cam_key, "")
    _framing_selected = _cam_key in FRAMING_PRESETS
    if not _framing_selected and _cam_key in ANGLE_DEFAULT_FRAMING:
        _default_framing = ANGLE_DEFAULT_FRAMING[_cam_key]
        if _default_framing:
            camera = f"{_default_framing}, {camera}" if camera else _default_framing

    # ── Slot 5: EXTRA — user free-text ────────────────────────────────
    extra = s.get("sp_extra", "").strip()


    # ── Slot 2: SCENE — environment only (ไม่มี action) ───────────────
    scene = _build_scene(num_chars)

    _scene_and_extra = f"{scene}, {extra}".lower()
    if _has_position_in_scene(_scene_and_extra):
        camera = _strip_rigid_camera_tags(camera)

    # ── Build PREFIX: Slot 1+2+3+4+5 (เรียง fixed ห้ามสลับ) ──────────
    prefix_seen: set[str] = set()
    prefix_toks: list[str] = []
    for part in [quality, scene, mode_str, camera, extra]:
        for tok in part.split(","):
            t = tok.strip()
            if t and t.lower() not in prefix_seen:
                prefix_seen.add(t.lower())
                prefix_toks.append(t)
    prefix = ", ".join(prefix_toks)

    # ── Slot 6: CHAR blocks ────────────────────────────────────────────
    _ANCHOR_MAP = {"female": "1girl", "male": "1boy", "futa": "1futa"}
    char_parts: list[str] = []
    for i in range(num_chars):
        cp = _build_char_prompt(i)
        if not cp:
            g  = s.get(f"c{i}_gender", "all")
            cp = _ANCHOR_MAP.get(g, "1person")
        char_parts.append(cp)

    # ══════════════════════════════════════════════════════════════════
    # MULTI-CHAR PATH → BREAK sections
    # ══════════════════════════════════════════════════════════════════
    if num_chars >= 2 and len(char_parts) >= 2:

        def _dedup_vs(part: str, base: set[str]) -> str:
            toks, seen = [], set(base)
            for tok in part.split(","):
                t = tok.strip()
                if t and t.lower() not in seen:
                    seen.add(t.lower())
                    toks.append(t)
            return ", ".join(toks)

        _db_inst = get_master_db()
        _tok_to_cats: dict[str, set[str]] = {}
        for cp in char_parts:
            for tok in cp.split(","):
                t = tok.strip().lower()
                if t and t not in _tok_to_cats:
                    _tok_to_cats[t] = set()

        from collections import Counter
        token_freq: Counter = Counter()
        for cp in char_parts:
            token_freq.update({t.strip().lower() for t in cp.split(",") if t.strip()})

        _candidate_toks = {tok for tok, freq in token_freq.items()
                           if freq >= 2 and tok not in prefix_seen}

        for tok in _candidate_toks:
            results = _db_inst.search_tags(tok, limit=5)
            for tag in results:
                if tok in tag.get("prompt", "").lower():
                    _tok_to_cats.setdefault(tok, set()).add(tag.get("category", ""))

        def _is_promotable(tok: str) -> bool:
            cats = _tok_to_cats.get(tok, set())
            if not cats: return False
            if cats & NEVER_PROMOTE_CATS: return False
            return True

        shared_promote: set[str] = {tok for tok in _candidate_toks if _is_promotable(tok)}

        prefix_extended = prefix
        for pt in sorted(shared_promote):
            for cp in char_parts:
                for tok in cp.split(","):
                    if tok.strip().lower() == pt and pt not in prefix_seen:
                        prefix_extended = f"{prefix_extended}, {tok.strip()}" if prefix_extended else tok.strip()
                        prefix_seen.add(pt)
                        break
                else:
                    continue
                break

        deduped_chars = [_dedup_vs(cp, prefix_seen) for cp in char_parts]

        # ── Character Anchor Injection ─────────────────────────────────────
        # [CTRL] enable_gender_guard — เปิด → inject 1girl/1boy/1futa หัว char block
        _do_gender_guard = s.get("enable_gender_guard", True)

        # ── Slot 7: INTERACTION ─────────────────────────────────────────
        interaction = _build_interaction(num_chars)

        # ── Attention Anchoring Assembly ────────────────────────────────
        # แทน BREAK ด้วย Attention Anchoring:
        # prefix ก่อน จากนั้นแต่ละตัวละครจะถูกห่อด้วย (anchor:1.2), (attr1, attr2, ...:1.0)
        # เพื่อให้ CLIP เชื่อม attribute เข้ากับ anchor ของตัวละครนั้นๆ
        # ลดปัญหา attribute bleeding ข้ามตัวละคร เช่น maid outfit ไปติด 1boy
        #
        # Format สุดท้าย:
        #   prefix, (1girl:1.2), (maid outfit, breasts:1.0), (another girl:1.2), (red hair:1.0), (a girl:1.1), (blue eyes:1.0), ...
        
        all_parts: list[str] = []
        all_seen: set[str] = set()

        # ── [1] prefix — คงไว้ทุก token รวม count tokens ────────────────
        # [BUG6 FIX] ย้อนกลับ count-token stripping
        # เดิม: strip "3girls", "1boy", "multiple girls" ออก → prefix ว่างเปล่า
        #        → AI ไม่รู้จำนวนตัวละคร → วาดแค่ 1 คน (ตัวละครหาย)
        # แก้: ปล่อยผ่าน count tokens → model ได้ count signal ชัดเจน
        # anchor (1girl:1.2) ยังคง inject ใน [2] เพื่อ attribute grouping ต่างหาก
        _COUNT_TOKENS_SET = frozenset({
            "1girl", "1boy", "1futa", "1other", "1person",
            "2girls", "2boys", "2futas", "3girls", "3boys",
            "4girls", "4boys", "5girls", "5boys", "multiple girls",
            "multiple boys", "multiple futas", "multiple people",
            "solo",
        })
        prefix_toks_out: list[str] = []
        for tok in prefix_extended.split(","):
            t = tok.strip()
            if not t or t.lower() in all_seen:
                continue
            # ไม่ strip count tokens — ให้ผ่านทุก token
            all_seen.add(t.lower())
            prefix_toks_out.append(t)
        if prefix_toks_out:
            all_parts.append(", ".join(prefix_toks_out))

        # ── [2] แต่ละตัวละคร — Attention Anchoring ─────────────────────
        # [BUG9 FIX] เรียง female ก่อน male เสมอ
        _GENDER_ORDER = {"female": 0, "futa": 1, "male": 2, "all": 3}
        _char_order = sorted(
            range(len(deduped_chars)),
            key=lambda idx: _GENDER_ORDER.get(s.get(f"c{idx}_gender", "all"), 3)
        )

        # [BUG-3CHAR FIX] ใช้ anchor token ที่ไม่ซ้ำกันต่อตัวละคร
        # ปัญหาเดิม: char 2 และ char 3 ที่ gender เดียวกันได้ "another girl" ทั้งคู่
        #             → CLIP รับ token เหมือนกัน 2 ครั้ง → merge เป็น identity เดียว → วาดแค่ 2 คน
        # แก้: กำหนด anchor sequence ต่อ gender index ให้ token แตกต่างกันทุกตัว
        #      index 0 → "1girl"       (first girl)
        #      index 1 → "another girl" (second girl — Pony-trained token)
        #      index 2 → "a girl"       (third girl — token ต่างจาก index 1 ✅)
        #      index 3+ → "girl"        (any additional girl — fallback)
        _ANCHOR_SEQUENCE: dict[str, list[str]] = {
            "female": ["1girl",  "another girl", "a girl",  "girl"],
            "male":   ["1boy",   "another boy",  "a boy",   "boy"],
            "futa":   ["1futa",  "another futa", "a futa",  "futa"],
        }
        # weight ลดหลั่นตาม index — ตัวละครหลังๆ ไม่ต้องแย่ง attention กับตัวแรก
        _ANCHOR_WEIGHTS = [1.2, 1.2, 1.15, 1.1]

        _gender_seen_count: dict[str, int] = {}
        for i in _char_order:
            cp = deduped_chars[i]
            gender = s.get(f"c{i}_gender", "all")
            anchor = _ANCHOR_MAP.get(gender, "") if _do_gender_guard else ""

            # แยก anchor ออกจาก attribute tokens
            cp_toks_raw = [t.strip() for t in cp.split(",") if t.strip()]
            if anchor:
                attr_toks = [t for t in cp_toks_raw if t.lower() != anchor.lower()]
            else:
                # ถ้าไม่มี gender guard → ใช้ token แรกที่เป็น count token เป็น anchor
                _COUNT = {"1girl", "1boy", "1futa", "1person", "1other"}
                anchor = next((t for t in cp_toks_raw if t.lower() in _COUNT), "")
                attr_toks = [t for t in cp_toks_raw if t.lower() != anchor.lower()]

            if not anchor and not attr_toks:
                continue

            # [BUG-3CHAR FIX] นับ index ของ gender นี้ก่อน เพื่อเลือก anchor ที่ถูกต้อง
            _gender_idx = _gender_seen_count.get(gender, 0)
            _gender_seen_count[gender] = _gender_idx + 1

            # เลือก anchor token ตาม gender index — แต่ละตัวละครได้ token ต่างกัน
            _seq = _ANCHOR_SEQUENCE.get(gender)
            if _seq and _gender_idx > 0:
                # char ที่ 2+ ของ gender เดียวกัน → ใช้ sequence anchor
                _seq_idx = min(_gender_idx, len(_seq) - 1)
                _effective_anchor = _seq[_seq_idx]
                _anchor_weight = _ANCHOR_WEIGHTS[min(_gender_idx, len(_ANCHOR_WEIGHTS) - 1)]
            else:
                _effective_anchor = anchor  # char แรกของ gender นี้ → ใช้ 1girl/1boy/1futa
                _anchor_weight = _ANCHOR_WEIGHTS[0]

            # [BUG-3CHAR FIX Part 2] dedup attr เฉพาะกับ prefix — ไม่ dedup ข้ามตัวละคร
            # ปัญหาเดิม: all_seen รวม attr ของ char 1 และ 2 → attr_deduped ของ char 3 ว่างเปล่า
            #             → char 3 ไม่มี attribute block → AI ไม่รู้ว่าตัวละคร 3 เป็นใคร
            # แก้: dedup attr แต่ละ char กับ prefix_seen เท่านั้น (ไม่ใช่ all_seen)
            attr_deduped = []
            _attr_seen_local: set[str] = set()
            for t in attr_toks:
                tl = t.lower()
                if tl not in prefix_seen and tl not in _attr_seen_local:
                    _attr_seen_local.add(tl)
                    attr_deduped.append(t)

            # inject anchor block
            all_parts.append(f"({_effective_anchor}:{_anchor_weight})")
            all_seen.add(_effective_anchor.lower())

            # inject attribute block
            if attr_deduped:
                all_parts.append(f"({', '.join(attr_deduped)}:1.0)")

        # ── [3] interaction ──────────────────────────────────────────────
        if interaction:
            inter_toks = []
            for tok in interaction.split(","):
                t = tok.strip()
                if t and t.lower() not in all_seen:
                    all_seen.add(t.lower())
                    inter_toks.append(t)
            if inter_toks:
                all_parts.append(", ".join(inter_toks))

        s["_prompt_is_break"] = False
        final_prompt = ", ".join(all_parts)
        final_prompt = _optimize_attention_distribution(final_prompt)

        if _detect_collapse_risk(final_prompt):
            print(f"⚠ [WARNING] Collapse risk detected for {num_chars} chars — Consider lowering CFG or action boost.")

        return final_prompt

    # ══════════════════════════════════════════════════════════════════
    # SOLO PATH → flat, fixed slot order
    # ══════════════════════════════════════════════════════════════════
    else:
        # Restored Power Layer for Solo
        interaction = _build_interaction(num_chars)

        all_seen: set[str] = set()
        all_toks: list[str] = []
        for part in [prefix] + char_parts + ([interaction] if interaction else []):
            for tok in part.split(","):
                t = tok.strip()
                if t and t.lower() not in all_seen:
                    all_seen.add(t.lower())
                    all_toks.append(t)
        s["_prompt_is_break"] = False
        
        final_prompt = ", ".join(all_toks)
        final_prompt = _optimize_attention_distribution(final_prompt)
        
        return final_prompt


# ── Public API ────────────────────────────────────────────────────────
def assemble_prompt() -> str:
    """Public wrapper ของ _build_full_prompt() — ใช้ชื่อนี้ใน code ใหม่เสมอ
    Slot order (ตายตัว ห้ามสลับ):
      [1] GLOBAL  → [2] SCENE  → [3] COUNT  → [4] CAMERA  → [5] EXTRA
      → [6] CHAR1..N  → [7] INTERACTION

    v4.2: INTERACTION รองรับ source→target wrapping ผ่าน sp_interaction_map
    """
    return _build_full_prompt()


# ── backward compatibility stubs ─────────────────────────────────────
# ไฟล์เก่าบางไฟล์ import ฟังก์ชันเหล่านี้ — คงไว้เพื่อไม่ให้ ImportError

def _semantic_dedup(tokens: list[str], num_chars: int = 1) -> list[str]:
    """
    Simplified semantic dedup — ลบ exact duplicates เท่านั้น
    (v3: ไม่มี synonym groups ซับซ้อน ปล่อยให้โมเดลจัดการ)
    """
    seen: set[str] = set()
    result: list[str] = []
    for t in tokens:
        tl = t.lower()
        if tl not in seen:
            seen.add(tl)
            result.append(t)
    return result
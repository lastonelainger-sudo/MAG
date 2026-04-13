# หน้าที่: Validation + Conflict resolution functions
# ที่มา: tags_random.py lines 333-678 (extracted for size management)
from __future__ import annotations
import random
import streamlit as st
from core.tags_random_const import (
    _CONFLICT_GROUPS_COMPREHENSIVE,
    _STYLE_AFFINITY,
    _NSFW_CRITICAL_ANATOMY,
    _TAG_LIMITS,
)

# ══════════════════════════════════════════════════════════════════════
# 🎯 ENHANCEMENT v4.0: VALIDATION FUNCTIONS
# ══════════════════════════════════════════════════════════════════════

def _detect_conflicts_in_tags(tag_ids: list[str], db) -> dict[str, list[str]]:
    """
    ตรวจจับความขัดแย้งในชุดแท็ก
    Returns: dict ของ conflict_type -> list of conflicting tag prompts
    """
    conflicts = {}
    
    # แปลง tag IDs เป็น prompts
    tag_prompts = []
    for tid in tag_ids:
        tag = db.get_tag_by_id(tid)
        if tag:
            tag_prompts.append(tag.get("prompt", "").lower())
    
    # ตรวจสอบแต่ละ conflict group
    for group_name, conflict_set in _CONFLICT_GROUPS_COMPREHENSIVE.items():
        found_in_group = []
        for prompt in tag_prompts:
            for conflict_word in conflict_set:
                if conflict_word in prompt:
                    found_in_group.append(conflict_word)
                    break
        
        # ถ้าพบมากกว่า 1 ใน group เดียวกัน = conflict!
        if len(found_in_group) > 1:
            conflicts[group_name] = found_in_group
    
    return conflicts


def _resolve_conflicts(tag_ids: list[str], db) -> list[str]:
    """
    แก้ไขความขัดแย้งโดยเลือกแท็กแรกใน group และตัดที่เหลือทิ้ง Priority = list order (first-wins)
    — tag ที่อยู่ก่อนใน list มี priority สูงกว่า
    — caller (_random_archetype_char) ควรเรียงแท็กที่สำคัญขึ้นก่อน
      เช่น ct_tag_ids (layer 1) อยู่ก่อน body_addon_ids (layer 3)
    """
    if not tag_ids:
        return []

    # Track แท็กที่ถูกเลือกแล้วในแต่ละ group
    selected_per_group: dict[str, str] = {}
    result: list[str] = []

    for tid in tag_ids:
        tag = db.get_tag_by_id(tid)
        if not tag:
            result.append(tid)
            continue

        prompt_lower = tag.get("prompt", "").lower()
        should_keep = True

        # ตรวจสอบทุก conflict group
        for group_name, conflict_set in _CONFLICT_GROUPS_COMPREHENSIVE.items():
            for conflict_word in conflict_set:
                if conflict_word in prompt_lower:
                    if group_name in selected_per_group:
                        # group นี้มีแท็กอยู่แล้ว (first-wins) → ตัดแท็กใหม่ทิ้ง
                        should_keep = False
                        break
                    else:
                        # เลือกแท็กนี้เป็น representative ของ group
                        selected_per_group[group_name] = tid
                        break
            if not should_keep:
                break

        if should_keep:
            result.append(tid)

    return result


def _enforce_style_consistency(tag_ids: list[str], db) -> list[str]:
    """
    บังคับให้มี art style เพียง 1 แบบเท่านั้น
    ถ้าพบหลาย style → เลือก style แรก และตัด style อื่นทั้งหมด ใช้ word-boundary matching แทน plain substring
    — ป้องกัน false positive เช่น "top 3d background" ถูกตีความเป็น style "3d"
    — ใช้ set ของ exact keyword แทน substring check ใน style type name
    """
    import re as _re

    if not tag_ids:
        return []

    # exact-word helper — ตรวจว่า kw เป็น "คำ" ในประโยค ไม่ใช่ substring ของคำอื่น
    def _word_in(kw: str, text: str) -> bool:
        pattern = r"(?<![a-z0-9_-])" + _re.escape(kw) + r"(?![a-z0-9_-])"
        return bool(_re.search(pattern, text))

    # explicit anchor sets — ต้อง match exact-word เท่านั้น
    _STYLE_ANCHORS: dict[str, set[str]] = {
        "realistic": {"realistic", "photorealistic", "photo", "photograph"},
        "anime":     {"anime", "manga", "cel shaded"},
        "3d":        {"3d render", "3d cgi", "blender render", "unreal engine render"},
        "painting":  {"oil painting", "watercolor", "digital painting"},
    }

    detected_style = None
    result: list[str] = []

    for tid in tag_ids:
        tag = db.get_tag_by_id(tid)
        if not tag:
            result.append(tid)
            continue

        prompt_lower = tag.get("prompt", "").lower()

        is_style_tag = False
        tag_style_type = None

        # ตรวจด้วย anchor set + word-boundary
        for style_type, anchors in _STYLE_ANCHORS.items():
            if any(_word_in(kw, prompt_lower) for kw in anchors):
                is_style_tag = True
                tag_style_type = style_type
                break

        if is_style_tag:
            if detected_style is None:
                detected_style = tag_style_type
                result.append(tid)
            elif detected_style == tag_style_type:
                result.append(tid)
            # else: style ต่างจากที่เลือก → ตัดทิ้ง
        else:
            # ไม่ใช่ style tag — ตรวจว่าขัดแย้งกับ style ที่เลือกหรือไม่
            if detected_style:
                affinity = _STYLE_AFFINITY.get(detected_style, {})
                forbidden = affinity.get("forbidden", set())
                if any(_word_in(kw, prompt_lower) for kw in forbidden):
                    pass  # ขัดแย้ง → ตัดทิ้ง
                else:
                    result.append(tid)
            else:
                result.append(tid)

    return result


def _validate_nsfw_anatomy(tag_ids: list[str], gender: str, rating: str, db) -> tuple[bool, int]:
    """
    ตรวจสอบว่า NSFW mode มี anatomy tags เพียงพอหรือไม่
    Returns: (is_valid, anatomy_count)
    """
    if rating != "nsfw":
        return True, 0  # ไม่ใช่ NSFW ไม่ต้องตรวจ
    
    if gender not in _NSFW_CRITICAL_ANATOMY:
        return True, 0  # Gender ที่ไม่ต้องตรวจ
    
    rules = _NSFW_CRITICAL_ANATOMY[gender]
    anatomy_count = 0
    
    # นับ anatomy tags
    for tid in tag_ids:
        tag = db.get_tag_by_id(tid)
        if not tag:
            continue
        
        prompt_lower = tag.get("prompt", "").lower()
        
        # ตรวจสอบ breast tags (female/futa)
        if "breast_tags" in rules:
            if any(kw in prompt_lower for kw in rules["breast_tags"]):
                anatomy_count += 1
        
        # ตรวจสอบ genital tags
        if "genital_tags" in rules:
            if any(kw in prompt_lower for kw in rules["genital_tags"]):
                anatomy_count += 1
    
    min_required = rules.get("min_anatomy_count", 1)
    is_valid = anatomy_count >= min_required
    
    return is_valid, anatomy_count


def _enforce_tag_count_limits(tag_ids: list[str], db) -> list[str]:
    """
    จำกัดจำนวนแท็กต่อ category ตาม _TAG_LIMITS
    ถ้ามากเกิน -> สุ่มเลือกตาม max limit
    """
    if not tag_ids:
        return []
    
    # จัดกลุ่มตาม category
    category_tags: dict[str, list[str]] = {}
    other_tags: list[str] = []
    
    for tid in tag_ids:
        tag = db.get_tag_by_id(tid)
        if not tag:
            other_tags.append(tid)
            continue
        
        cat = tag.get("category", "")
        if cat in _TAG_LIMITS:
            if cat not in category_tags:
                category_tags[cat] = []
            category_tags[cat].append(tid)
        else:
            other_tags.append(tid)
    
    # ตัดแท็กที่เกิน limit
    result = []
    
    for cat, tags in category_tags.items():
        limits = _TAG_LIMITS[cat]
        max_count = limits["max"]
        
        if len(tags) > max_count:
            # สุ่มเลือกเท่า max_count
            selected = random.sample(tags, max_count)
            result.extend(selected)
        else:
            result.extend(tags)
    
    result.extend(other_tags)
    return result


def _smart_nsfw_injection(tag_ids: list[str], gender: str, rating: str, db) -> list[str]:
    """
    Smart NSFW injection ที่ตรวจสอบ anatomy presence ก่อนเพิ่ม
    ถ้ามี anatomy เพียงพอแล้ว -> ไม่เพิ่ม
    ถ้ายังไม่พอ -> เพิ่มจนครบตาม min_anatomy_count
    """
    if rating != "nsfw":
        return tag_ids
    
    if gender not in _NSFW_CRITICAL_ANATOMY:
        return tag_ids
    
    # ตรวจสอบ anatomy ปัจจุบัน
    is_valid, current_count = _validate_nsfw_anatomy(tag_ids, gender, rating, db)
    
    if is_valid:
        # มีเพียงพอแล้ว ไม่ต้องเพิ่ม
        return tag_ids
    
    # ต้องเพิ่ม anatomy tags
    rules = _NSFW_CRITICAL_ANATOMY[gender]
    min_required = rules.get("min_anatomy_count", 1)
    need_count = min_required - current_count

    # ใช้ DB lookup แทน hardcoded IDs
    # — ID ที่ hardcode อาจไม่มีอยู่จริงใน DB → inject ขยะ → AI สับสน
    anatomy_pool: list[str] = []

    _ANATOMY_KWS: dict[str, list[str]] = {
        "female": ["breasts", "large breasts", "nipples", "pussy", "vagina"],
        "male":   ["penis", "erection", "testicles"],
        "futa":   ["breasts", "nipples", "penis", "pussy"],
    }

    _ANATOMY_CATS: dict[str, list[str]] = {
        "female": ["body_details_female"],
        "male":   ["body_details_male"],
        "futa":   ["body_details_female", "body_details_male", "body_details_futa"],
    }

    _kws_needed = _ANATOMY_KWS.get(gender, [])
    _cats_needed = _ANATOMY_CATS.get(gender, [])
    _existing_ids = set(tag_ids)

    for kw in _kws_needed:
        for cat in _cats_needed:
            pool = db.get_tags(category=cat, rating="nsfw", include_deprecated=False)
            for t in pool:
                if kw in t.get("prompt", "").lower() and t["id"] not in _existing_ids:
                    anatomy_pool.append(t["id"])
                    break
        if len(anatomy_pool) >= need_count:
            break

    # สุ่มเลือกจาก pool จนครบจำนวน
    anatomy_pool = list(dict.fromkeys(anatomy_pool))  # dedup preserve order
    if anatomy_pool:
        selected = random.sample(anatomy_pool, min(need_count, len(anatomy_pool)))
        tag_ids.extend(selected)

    return tag_ids


def _validate_and_fix_tags(
    tag_ids: list[str],
    gender: str,
    rating: str,
    effective_mode: str,
    db,
    max_retries: int = 2
) -> list[str]:
    """
    🔍 Main Validation Pipeline
    
    1. Resolve conflicts (lighting, weather, detail, etc.)
    2. Enforce style consistency (no anime + realistic)
    3. Enforce tag count limits per category
    4. Smart NSFW injection (add anatomy if missing)
    5. Final validation check
    
    ถ้า validation fail -> retry (สุ่มใหม่) จนสำเร็จหรือครบ max_retries
    """
    if not tag_ids:
        return []
    
    result = tag_ids[:]
    
    # Step 1: Resolve conflicts
    result = _resolve_conflicts(result, db)
    
    # Step 2: Enforce style consistency
    result = _enforce_style_consistency(result, db)
    
    # Step 3: Enforce tag count limits
    result = _enforce_tag_count_limits(result, db)
    
    # Step 4: Smart NSFW injection
    result = _smart_nsfw_injection(result, gender, rating, db)
    
    # Step 5: Final validation (optional logging)
    is_valid, anatomy_count = _validate_nsfw_anatomy(result, gender, rating, db)
    conflicts = _detect_conflicts_in_tags(result, db)
    
    # Log validation results (ถ้าต้องการ - commented out to avoid UI spam)
    # if conflicts:
    #     conflict_summary = ", ".join(f"{k}({len(v)})" for k, v in conflicts.items())
    #     st.warning(f"⚠️ Detected conflicts: {conflict_summary}")
    # if rating == "nsfw" and not is_valid:
    #     st.warning(f"⚠️ NSFW anatomy insufficient: {anatomy_count} (need {_NSFW_CRITICAL_ANATOMY[gender]['min_anatomy_count']})")
    
    return result


# ── smart random tags ─────────────────────────────────────────────────

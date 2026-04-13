"""
Prompt Engine — ระบบสร้าง Prompt หลัก (v1.0.0)

หลักการ: user เลือก tag อะไร → ออกมาตรงนั้น ไม่มีระบบ "ฉลาด" มาแก้ไข

สิ่งที่ engine ทำ:
  1. เพิ่ม quality prefix จาก preset (score_9 ฯลฯ)
  2. เพิ่ม rating tag สำหรับ Pony (rating_explicit ฯลฯ)
  3. เพิ่ม negative base ตาม model type
  4. dedup exact tokens เท่านั้น
  5. handle BREAK สำหรับ multi-char
"""

from __future__ import annotations
import streamlit as st
from typing import NamedTuple

from .logger import logger
from .tags_const import QUALITY_PRESETS, NEG_PRESETS


# ─── Types ────────────────────────────────────────────────────────────────────

class PromptResult(NamedTuple):
    positive: str
    negative: str
    warnings: list[str]


# ─── Rating constants ─────────────────────────────────────────────────────────

_RATING_MARKERS = frozenset({
    "__RATING:safe__",
    "__RATING:questionable__",
    "__RATING:explicit__",
})

_RATING_TAGS = frozenset({"rating_explicit", "rating_questionable", "rating_safe"})

_SUBJECT_TOKENS = frozenset({
    "1girl", "1boy", "1futa",
    "2girls", "2boys", "2futas", "3girls", "3boys", "4girls", "4boys",
    "multiple girls", "multiple boys", "multiple futas",
    "multiple people", "no humans", "solo",
    "hetero couple", "yaoi", "yuri",
    "group sex", "gangbang", "orgy", "reverse gangbang",
})

# Pony negative score tags (score_6..score_1)
# ใช้สำหรับ inject เฉพาะเมื่อ user เลือก toggle "Pony Score Negative"
# NOTE: NEG_PRESETS["pony"] มี score_6..score_1 อยู่แล้ว
# _PONY_SCORE_NEG ทำหน้าที่ inject ที่ HEAD ของ neg (ลำดับสำคัญ) เท่านั้น
# dedup ป้องกัน duplicate อยู่แล้ว
_PONY_SCORE_NEG = [
    "score_6", "score_5", "score_4", "score_3", "score_2", "score_1",
]

# ─── ✨ Quality Boost tokens (เพิ่มเมื่อ auto_quality_boost=True) ───────────────
# inject ต่อท้าย prefix — ทำงานกับทุก quality key
# ไม่ inject สำหรับ pony (score_9 system ครอบคลุมอยู่แล้ว)
_QUALITY_BOOST_TOKENS: list[str] = [
    "highly detailed", "ultra-detailed", "sharp focus", "absurdres",
]

# ─── 🛡️ Anti-Defect tokens (เพิ่มเมื่อ enable_anti_defect=True) ──────────────
# inject ที่ tail ของ negative — dedup ป้องกัน duplicate กับ preset อยู่แล้ว
# Gate: inject เฉพาะเมื่อ neg_tokens มีค่าอยู่แล้ว (ไม่แอบ inject ถ้า user เลือก none)
_ANTI_DEFECT_TOKENS: list[str] = [
    "worst quality", "low quality", "bad quality", "normal quality",
    "jpeg artifacts", "compression artifacts", "blurry", "grainy",
    "watermark", "text", "signature",
]

# ─── 🩺 Anatomy Fix tokens (เพิ่มเมื่อ enable_anatomy_fix=True) ──────────────
# inject ที่ tail ของ negative — ครอบคลุมมือ/นิ้ว/สัดส่วน/ขา
# Gate: inject เฉพาะเมื่อ neg_tokens มีค่าอยู่แล้ว (เหมือน Anti-Defect)
_ANATOMY_FIX_TOKENS: list[str] = [
    "bad hands", "missing fingers", "extra fingers", "fused fingers",
    "extra digits", "fewer digits", "malformed hands", "mutated hands",
    "poorly drawn hands", "clawed hands", "deformed hands",
    "extra arms", "missing arms", "extra legs", "missing legs",
    "floating limbs", "disconnected limbs", "extra limbs",
    "bad proportions", "unnatural proportions",
    "long neck", "broken neck", "bad feet", "extra toes", "missing toes",
]

# Quality/Rating tags ที่ต้องกรองออกจาก char_sections ใน BREAK path
# (user อาจพิมพ์ score_9 ใน char section โดยไม่ตั้งใจ ซึ่ง inject ซ้ำกับ prefix)
_PONY_QUALITY_TOKENS = frozenset({
    "score_9", "score_8_up", "score_7_up", "score_6_up",
    "rating_explicit", "rating_questionable", "rating_safe",
    "source_anime", "source_filmmaker", "source_cartoon", "source_furry",
    "uncensored",
    "masterpiece", "best quality", "highly detailed",
    "photorealistic", "realistic", "8k uhd", "raw photo",
    "ultra-detailed", "absurdres", "very aesthetic", "newest",
    "amazing quality", "high quality", "detailed", "sharp focus", "professional",
})


def _filter_pos(tokens: list[str], s: dict) -> list[str]:
    """
    Last-Defense filter สำหรับ BREAK path:
    กรอง quality/rating tokens ที่ user อาจพิมพ์ซ้ำใน char_sections ออก
    ใช้เฉพาะ prefix section ใน _build_break เพื่อ normalize
    """
    return [t for t in tokens if t.strip()]


# ─── Dedup helpers ─────────────────────────────────────────────────────────────

def _dedup_tokens(tokens: list[str]) -> list[str]:
    """
    ลบ token ซ้ำ (exact lowercase match เท่านั้น)
    ไม่มี synonym group, ไม่มี semantic similarity — ตรงตัว
    """
    seen: set[str] = set()
    result: list[str] = []
    for t in tokens:
        t = t.strip()
        if t and t.lower() not in seen:
            seen.add(t.lower())
            result.append(t)
    return result


def _split_and_dedup(csv: str) -> list[str]:
    """แยก CSV string → list ของ tokens (deduped)"""
    return _dedup_tokens([t.strip() for t in csv.split(",") if t.strip()])


# ─── Quality prefix ────────────────────────────────────────────────────────────

def _get_quality_tokens(quality_key: str, custom_quality: str = "") -> list[str]:
    """
    คืน quality prefix tokens ตาม key

    Args:
        quality_key:    key ใน QUALITY_PRESETS (เช่น "pony_xl", "anime")
        custom_quality: ใช้เมื่อ quality_key == "custom"
    """
    if quality_key == "custom":
        return _split_and_dedup(custom_quality)
    raw = QUALITY_PRESETS.get(quality_key, "")
    return _split_and_dedup(raw)


def _is_pony_quality(quality_key: str) -> bool:
    """True ถ้า quality key เป็น pony variant"""
    return "pony" in quality_key.lower()


# ─── Negative base ─────────────────────────────────────────────────────────────

def _get_negative_base(quality_key: str, user_neg_presets: list[str]) -> list[str]:
    """
    สร้าง negative base tokens

    Priority:
        1. user เลือก neg preset เอง (sp_neg_presets)
        2. ถ้าเป็น pony → ใช้ NEG_PRESETS["pony"] + score tokens
        3. ถ้าเป็น anime → ใช้ NEG_PRESETS["anime"]
        4. fallback → NEG_PRESETS["xl_base"]

    ไม่มีการ inject negative จาก validator — ใช้ เฉพาะที่ผู้ใช้เลือกหรือ model default
    """
    tokens: list[str] = []
    seen: set[str] = set()

    def _add(csv: str) -> None:
        for t in csv.split(","):
            t = t.strip()
            if t and t.lower() not in seen:
                seen.add(t.lower())
                tokens.append(t)

    # User-selected presets (sp_neg_presets) — สูงสุด
    explicit_presets = [p for p in user_neg_presets if p not in ("none", "none_count", "custom")]
    if explicit_presets:
        for key in explicit_presets:
            _add(NEG_PRESETS.get(key, ""))
        return tokens

    # Model default
    if _is_pony_quality(quality_key):
        _add(NEG_PRESETS.get("pony", ""))
    elif "anime" in quality_key:
        _add(NEG_PRESETS.get("anime", ""))
    elif "realistic" in quality_key or "film" in quality_key:
        _add(NEG_PRESETS.get("realistic", ""))
    else:
        _add(NEG_PRESETS.get("xl_base", ""))

    return tokens


# ─── Main build function ───────────────────────────────────────────────────────

def build_prompt(
    pos_text: str    = "",
    neg_text: str    = "",
    pony_mode: bool  = False,
) -> PromptResult:
    """
    สร้าง prompt สุดท้ายพร้อมส่ง ComfyUI

    อ่านจาก session state:
        - sp_quality          : quality preset key
        - sp_custom_qual      : custom quality string (ถ้า sp_quality == "custom")
        - selected_tags_enhanced : tags ที่ user เลือก (mode=tags)
        - negative_tags_enhanced : negative tags ที่ user เลือก
        - base_negative_prompt   : fallback negative string
        - sp_neg_presets      : list ของ neg preset keys
        - sp_custom_neg       : custom negative string
        - sp_neg              : extra negative string
        - _prompt_is_break    : True = multi-char BREAK prompt
        - _oc_forced_rating   : One-Click forced rating marker

    Returns:
        PromptResult(positive, negative, warnings)
    """
    s        = st.session_state
    warnings: list[str] = []

    # ── ดึง settings ─────────────────────────────────────────────────────
    quality_key    = s.get("sp_quality", "pony_xl")
    custom_quality = s.get("sp_custom_qual", "")
    input_mode     = s.get("input_mode", "tags")
    enhanced       = s.get("selected_tags_enhanced", [])
    neg_enhanced   = s.get("negative_tags_enhanced", [])

    # ── detect rating ────────────────────────────────────────────────────
    forced_rating = s.pop("_oc_forced_rating", None)
    if forced_rating:
        current_rating = (
            "explicit"     if "explicit"     in forced_rating else
            "questionable" if "questionable" in forced_rating else
            "safe"
        )
    else:
        # [BUG1 FIX] fallback ใช้ sp_global_rating แทน hard-code "safe"
        # แปลง nsfw→explicit, ecchi→questionable, sfw→safe
        _GLOBAL_RATING_MAP = {"nsfw": "explicit", "ecchi": "questionable", "sfw": "safe"}
        _global_r = s.get("sp_global_rating", "sfw")  # default sfw (ตาม persist.py)
        current_rating = _GLOBAL_RATING_MAP.get(_global_r, "safe")

        for t in enhanced:
            if t in _RATING_MARKERS:
                current_rating = (
                    "explicit"     if "explicit"     in t else
                    "questionable" if "questionable" in t else
                    "safe"
                )
                break

    # ── BREAK path: multi-char (couple/group) ────────────────────────────
    break_prompt = s.get("base_positive_prompt", "")
    if s.get("_prompt_is_break") and "BREAK" in break_prompt:
        return _build_break(break_prompt, neg_text, pony_mode, quality_key,
                            current_rating, enhanced, neg_enhanced, warnings)

    # ── รวม positive tokens ──────────────────────────────────────────────
    pos_tokens: list[str] = []
    seen_pos: set[str]    = set()

    def _add_pos(t: str) -> None:
        t = t.strip()
        if t and t.lower() not in seen_pos:
            seen_pos.add(t.lower())
            pos_tokens.append(t)

    # Attention Anchoring pass-through:
    # ถ้า pos_text มาจาก _build_full_prompt() แล้ว (มี "(1girl:1.2)" syntax)
    # → ใช้โดยตรง ไม่ rebuild จาก enhanced list เพราะ Anchoring จะหาย
    _has_anchoring = "(" in pos_text and (":1.2)" in pos_text or ":1.0)" in pos_text)

    if _has_anchoring:
        # pass-through mode: ใช้ pos_text ที่มี Anchoring อยู่แล้ว
        for tok in pos_text.split(","):
            t = tok.strip()
            if t:
                pos_tokens.append(t)
                seen_pos.add(t.lower())
    elif input_mode == "tags" and enhanced:
        # Mode tags: อ่านจาก enhanced list
        for tag in enhanced:
            if tag in _RATING_MARKERS:
                continue
            if "|" not in tag:
                # raw token (ไม่มี category prefix)
                _add_pos(tag)
                continue
            cat, val = tag.split("|", 1)
            val = val.strip()
            # ข้าม __QUALITY__ tokens จาก enhanced
            if cat == "__QUALITY__":
                continue
            for tok in val.split(","):
                _add_pos(tok)
    else:
        # Mode text/recipes: อ่านจาก pos_text
        for tok in pos_text.split(","):
            _add_pos(tok)

    # ── guard: ต้องมี subject token ───────────────────────────────────────
    # ถ้าไม่มี → ใส่ fallback ตาม gender/mode settings
    _has_subject = any(t in _SUBJECT_TOKENS for t in seen_pos)
    if not _has_subject and pos_tokens:
        from .tags_const import get_mode_base_tags
        gender_mode = s.get("gender_mode", "solo")
        gender      = s.get("solo_gender", "female")
        fallback    = get_mode_base_tags(gender_mode, gender)
        fallback_toks = [t.strip() for t in fallback.split(",") if t.strip()]
        # prepend (ก่อน content tokens)
        for ft in reversed(fallback_toks):
            if ft.lower() not in seen_pos:
                pos_tokens.insert(0, ft)
                seen_pos.add(ft.lower())
        warnings.append(f"⚠️ เพิ่ม subject อัตโนมัติ: {fallback}")

    # ── inject quality prefix ────────────────────────────────────────────
    # [CTRL] ตรวจ toggle จาก Settings ก่อน inject
    _do_inject_quality = s.get("ai_inject_quality", False)
    _do_inject_rating  = s.get("ai_inject_rating",  False)

    quality_tokens = _get_quality_tokens(quality_key, custom_quality) if _do_inject_quality else []

    if pony_mode or _is_pony_quality(quality_key):
        # Pony: rating tag มาก่อนเสมอ
        r_map = {"explicit": "rating_explicit", "questionable": "rating_questionable"}
        r_tag = r_map.get(current_rating, "rating_safe")

        # strip "uncensored" ออกจาก quality tokens เมื่อ rating ไม่ใช่ explicit
        # กรณี pony_nsfw preset มี uncensored hardcode แต่ user ตั้ง Safe/Ecchi
        if current_rating != "explicit":
            quality_tokens = [q for q in quality_tokens if q.lower() != "uncensored"]

        # ตรวจว่า rating tag มีอยู่แล้วหรือไม่
        _has_rating = any(t in _RATING_TAGS for t in seen_pos)
        if _do_inject_rating and not _has_rating:
            # ใส่ rating + quality ที่หัว
            prefix = [r_tag] + [q for q in quality_tokens if q.lower() not in seen_pos]
        else:
            prefix = [q for q in quality_tokens if q.lower() not in seen_pos]
    else:
        prefix = [q for q in quality_tokens if q.lower() not in seen_pos]

    # final positive = prefix + content
    final_pos_list = prefix + pos_tokens

    # ── ✨ Quality Boost: inject extra detail tokens (ถ้า auto_quality_boost=True) ──
    # [CTRL] ทำงานเฉพาะ non-pony — pony ใช้ score_9 system ซึ่งครอบคลุมอยู่แล้ว
    _do_quality_boost = s.get("auto_quality_boost", False)
    if _do_quality_boost and not (pony_mode or _is_pony_quality(quality_key)):
        _seen_pos_lower = {t.lower() for t in final_pos_list}
        for bt in _QUALITY_BOOST_TOKENS:
            if bt.lower() not in _seen_pos_lower:
                final_pos_list.append(bt)
                _seen_pos_lower.add(bt.lower())
    # [BUG7 FIX] Attention Anchoring path: ห้าม dedup
    # (1girl:1.2) ปรากฏหลายครั้งโดยตั้งใจ — 1 ครั้งต่อตัวละคร
    # _dedup_tokens ลบ anchor ตัวที่ 2+ ออก → ตัวละครหายจาก prompt
    if _has_anchoring:
        final_pos = ", ".join(t for t in final_pos_list if t.strip())
    else:
        final_pos = ", ".join(_dedup_tokens(final_pos_list))

    # ── build negative ────────────────────────────────────────────────────
    neg_tokens: list[str] = []
    seen_neg: set[str]    = set()

    def _add_neg(t: str) -> None:
        t = t.strip()
        if t and t.lower() not in seen_neg:
            seen_neg.add(t.lower())
            neg_tokens.append(t)

    # 1. User neg_enhanced
    if neg_enhanced:
        for tag in neg_enhanced:
            if "|" in tag:
                _, val = tag.split("|", 1)
                for tok in val.split(","):
                    _add_neg(tok)
            else:
                _add_neg(tag)
    else:
        # ดึงจาก base_negative_prompt หรือ build จาก presets
        base_neg = s.get("base_negative_prompt", "").strip()
        if not base_neg:
            base_neg = _build_neg_from_presets(s)
            s["base_negative_prompt"] = base_neg

        for tok in base_neg.split(","):
            _add_neg(tok)

    # 2. neg_text (manual input)
    if neg_text.strip():
        for tok in neg_text.split(","):
            _add_neg(tok)

    # 3. Pony: inject score_6..score_1 ที่หัว (ถ้ายังไม่มี)
    # Gate: ทำงานเฉพาะเมื่อมี neg_tokens อยู่แล้ว (user เลือก preset หรือมี manual neg)
    # ถ้า neg ว่างเปล่า → user ตั้งใจ "none" → ไม่ inject แอบ (ตรงกับ tags_actions.py)
    # ตรวจ ai_inject_pony_score_neg toggle จาก Settings ก่อน inject
    _do_inject_pony_score_neg = s.get("ai_inject_pony_score_neg", False)
    # ใช้ pony_mode เป็น master gate — ไม่ใช้ _is_pony_quality
    # เหตุผล: _is_pony_quality ทำให้ bypass เกิดได้เมื่อ user เลือก quality=pony_xl
    #         แต่ปิด Pony Mode toggle → score tokens ยัง inject โดยไม่ตั้งใจ
    # ถ้าต้องการ score_neg ต้อง enable Pony Mode toggle อย่างชัดเจน
    if pony_mode and neg_tokens and _do_inject_pony_score_neg:
        for sc in reversed(_PONY_SCORE_NEG):
            if sc.lower() not in seen_neg:
                neg_tokens.insert(0, sc)
                seen_neg.add(sc.lower())

    # 4. neg base จาก model (ถ้า neg ยังว่าง)
    # Gate: ทำงานเฉพาะเมื่อ sp_neg_presets มีค่าอยู่แล้ว
    # sp_neg_presets=[] = user เลือก "ไม่ได้เลือก" โดยเจตนา -> ห้าม inject แอบ
    # (ตรงกับ UI warning: "ยังไม่ได้เลือก Negative Preset — ภาพจะสร้างโดยไม่มี negative prompt")
    if not neg_tokens:
        _raw_presets = s.get("sp_neg_presets", [])
        _has_preset = bool(_raw_presets) if isinstance(_raw_presets, (list, tuple)) else bool(_raw_presets)
        if _has_preset:
            user_presets = _get_user_neg_presets(s)
            for tok in _get_negative_base(quality_key, user_presets):
                _add_neg(tok)


    # ── 🛡️ Anti-Defect: inject defect-prevention negative tokens (ถ้า enable_anti_defect=True) ──
    # [CTRL] Gate เหมือน pony score neg — inject เฉพาะเมื่อ neg_tokens มีค่าอยู่แล้ว
    # (ถ้า user เลือก none/ว่าง → ไม่แอบเพิ่ม)
    _do_anti_defect = s.get("enable_anti_defect", False)
    if _do_anti_defect and neg_tokens:
        for adt in _ANTI_DEFECT_TOKENS:
            _add_neg(adt)  # _add_neg ทำ dedup ให้อัตโนมัติ

    # ── 🩺 Anatomy Fix: inject anatomy negative tokens (ถ้า enable_anatomy_fix=True) ──
    # [CTRL] Gate เหมือน Anti-Defect — inject เฉพาะเมื่อ neg_tokens มีค่าอยู่แล้ว
    _do_anatomy_fix = s.get("enable_anatomy_fix", False)
    if _do_anatomy_fix and neg_tokens:
        for aft in _ANATOMY_FIX_TOKENS:
            _add_neg(aft)  # _add_neg ทำ dedup ให้อัตโนมัติ

    # ── [FINAL GUARD] ลบ token ใน negative ที่ขัดแย้งกับ positive ────────────
    # ปัญหา: female_softness inject "abs, six pack" ไว้ใน negative
    # แต่ถ้า user มี tag เหล่านี้ใน positive (เช่น 1boy มี six pack) → ขัดแย้ง
    _pos_lower_set = {t.strip().lower() for t in final_pos_list}
    neg_tokens = [t for t in neg_tokens if t.strip().lower() not in _pos_lower_set]

    final_neg = ", ".join(neg_tokens)

    logger.debug(
        f"[PromptEngine] ✅ pos={len(final_pos_list)} tokens, "
        f"neg={len(neg_tokens)} tokens, rating={current_rating}"
    )

    return PromptResult(final_pos, final_neg, warnings)


# ─── BREAK path (multi-char) ───────────────────────────────────────────────────

def _build_break(
    pos_text: str,
    neg_text: str,
    pony_mode: bool,
    quality_key: str,
    current_rating: str,
    enhanced: list,
    neg_enhanced: list,
    warnings: list[str],
) -> PromptResult:
    """
    จัดการ multi-char prompt ที่มี BREAK คั่น

    Format: "prefix BREAK char1 BREAK char2 [BREAK interaction]"
    → inject quality/rating เฉพาะ prefix เท่านั้น
    → char sections ไม่แตะ
    """
    s = st.session_state
    sections = [sec.strip() for sec in pos_text.split("BREAK") if sec.strip()]
    if not sections:
        # fallback ถ้า parse ไม่ได้
        st.session_state["_prompt_is_break"] = False
        return build_prompt(pos_text, neg_text, pony_mode)

    prefix_section = sections[0]
    char_sections  = sections[1:]

    # ── inject quality/rating เข้า prefix ────────────────────────────────
    # [CTRL] ตรวจ toggle จาก Settings ก่อน inject
    _do_inject_quality = s.get("ai_inject_quality", False)
    _do_inject_rating  = s.get("ai_inject_rating",  False)

    prefix_tokens = _split_and_dedup(prefix_section)
    prefix_lower  = {t.lower() for t in prefix_tokens}

    quality_tokens = _get_quality_tokens(quality_key, s.get("sp_custom_qual", "")) if _do_inject_quality else []

    if pony_mode or _is_pony_quality(quality_key):
        r_map = {"explicit": "rating_explicit", "questionable": "rating_questionable"}
        r_tag = r_map.get(current_rating, "rating_safe")

        # strip "uncensored" เมื่อ rating ไม่ใช่ explicit (BREAK path)
        if current_rating != "explicit":
            quality_tokens = [q for q in quality_tokens if q.lower() != "uncensored"]

        _has_rating = any(t in _RATING_TAGS for t in prefix_lower)
        if _do_inject_rating and not _has_rating:
            prefix_tokens.insert(0, r_tag)
            prefix_lower.add(r_tag.lower())

        if _do_inject_quality:
            _has_score = any("score_" in t for t in prefix_lower)
            if not _has_score:
                for qt in quality_tokens:
                    if qt.lower() not in prefix_lower:
                        prefix_tokens.insert(
                            1 if prefix_tokens and prefix_tokens[0] in _RATING_TAGS else 0,
                            qt
                        )
                        prefix_lower.add(qt.lower())
    else:
        if _do_inject_quality:
            for qt in quality_tokens:
                if qt.lower() not in prefix_lower:
                    prefix_tokens.insert(0, qt)
                    prefix_lower.add(qt.lower())

    # ── ✨ Quality Boost ใน BREAK path (inject ที่ prefix เหมือน normal path) ──────
    _do_quality_boost_break = s.get("auto_quality_boost", False)
    if _do_quality_boost_break and not (pony_mode or _is_pony_quality(quality_key)):
        for bt in _QUALITY_BOOST_TOKENS:
            if bt.lower() not in prefix_lower:
                prefix_tokens.append(bt)
                prefix_lower.add(bt.lower())

    # ── Attention Anchoring Assembly (BREAK ถูกลบออกแล้ว) ────────────────
    # แทน BREAK ด้วย Attention Anchoring: ห่อแต่ละ char section ด้วย (anchor:1.2), (attrs:1.0)
    prefix_tokens = _filter_pos(prefix_tokens, s)
    _COUNT_ANCHORS = {"1girl", "1boy", "1futa", "1person", "1other"}
    _all_parts: list[str] = []
    _seen_aa: set[str] = set()

    # prefix ก่อน
    _pfx_out = []
    for _t in prefix_tokens:
        if _t.lower() not in _seen_aa:
            _seen_aa.add(_t.lower())
            _pfx_out.append(_t)
    if _pfx_out:
        _all_parts.append(", ".join(_pfx_out))

    # แต่ละ char section — หา anchor แล้วห่อ attribute
    for _sec in char_sections:
        _sec_toks = [_t.strip() for _t in _sec.split(",") if _t.strip()]
        _anchor = next((_t for _t in _sec_toks if _t.lower() in _COUNT_ANCHORS), "")
        _attrs   = [_t for _t in _sec_toks if _t.lower() != _anchor.lower()]

        if _anchor:
            _all_parts.append(f"({_anchor}:1.2)")  # anchor ซ้ำได้ — คนละตัวละคร

        _attr_deduped = []
        for _t in _attrs:
            if _t.lower() not in _seen_aa:
                _seen_aa.add(_t.lower())
                _attr_deduped.append(_t)
        if _attr_deduped:
            _all_parts.append(f"({', '.join(_attr_deduped)}:1.0)")

    final_pos = ", ".join(_all_parts)

    # ── negative (same as normal path) ────────────────────────────────────
    # Guard: temporarily disable _prompt_is_break so the recursive call does
    # NOT re-enter _build_break (which would cause infinite recursion).
    s["_prompt_is_break"] = False
    try:
        _result = build_prompt("", neg_text, pony_mode)
    finally:
        s["_prompt_is_break"] = True  # restore for caller consistency

    # inject pony score neg ใน BREAK path ด้วย (ตรวจ toggle เหมือน normal path)
    _do_inject_pony_score_neg = s.get("ai_inject_pony_score_neg", False)
    if pony_mode and _result.negative and _do_inject_pony_score_neg:
        _neg_toks = [t.strip() for t in _result.negative.split(",") if t.strip()]
        _neg_seen = {t.lower() for t in _neg_toks}
        for sc in reversed(_PONY_SCORE_NEG):
            if sc.lower() not in _neg_seen:
                _neg_toks.insert(0, sc)
                _neg_seen.add(sc.lower())
        _base_neg = ", ".join(_neg_toks)
    else:
        _base_neg = _result.negative

    # ── [FINAL GUARD] ลบ negative token ที่ขัดแย้งกับ positive ──────────────
    _pos_lower_set = {t.strip().lower() for t in final_pos.split(",") if t.strip()}
    _neg_clean = [t for t in _base_neg.split(",") if t.strip() and t.strip().lower() not in _pos_lower_set]
    return PromptResult(final_pos, ", ".join(_neg_clean), warnings + _result.warnings)


# ─── Helpers ───────────────────────────────────────────────────────────────────

def _get_user_neg_presets(s: dict) -> list[str]:
    """ดึง list ของ neg preset keys จาก session state"""
    presets = s.get("sp_neg_presets", [])
    if isinstance(presets, str):
        presets = [presets] if presets and presets not in ("none",) else []
    return list(presets)


def _build_neg_from_presets(s: dict) -> str:
    """
    สร้าง negative string จาก sp_neg_presets + sp_custom_neg + sp_neg
    เรียกเมื่อ base_negative_prompt ว่าง
    """
    seen: set[str] = set()
    toks: list[str] = []
    # ตรวจ toggle ai_inject_pony_score_neg
    _pony_score_set = frozenset({
        "score_6", "score_5", "score_4", "score_3", "score_2", "score_1",
    })
    _do_pony_score_neg = s.get("ai_inject_pony_score_neg", False)

    def _add(csv: str, is_pony_preset: bool = False) -> None:
        for t in csv.split(","):
            t = t.strip()
            tl = t.lower()
            if not t or tl in seen:
                continue
            # กรอง score ออกถ้า toggle ปิดและมาจาก pony preset
            if is_pony_preset and tl in _pony_score_set and not _do_pony_score_neg:
                continue
            seen.add(tl)
            toks.append(t)

    for key in _get_user_neg_presets(s):
        _add(NEG_PRESETS.get(key, ""), is_pony_preset=(key == "pony"))

    _add(s.get("sp_custom_neg", ""))
    _add(s.get("sp_neg", ""))

    return ", ".join(toks)


# ─── Backward compat wrapper ───────────────────────────────────────────────────

def process_prompt_simple(
    pos_text: str,
    neg_text: str,
    pony_mode: bool = False,
) -> tuple[str, str, list[str]]:
    """
    Wrapper สำหรับ backward compat กับ code ที่คาดหวัง (pos, neg, warnings) tuple
    """
    result = build_prompt(pos_text, neg_text, pony_mode)
    return result.positive, result.negative, result.warnings

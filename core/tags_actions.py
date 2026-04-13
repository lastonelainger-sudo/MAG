# ─────────────────────────────────────────────────────────────────────
# Tags Studio — Clear / Sync actions  (v2 rewrite — no duplicate logic)
#
# DESIGN:
#   - gender logic ทั้งหมดอยู่ใน tags_prompt.detect_gender_mode() ที่เดียว
#   - _sync() ทำแค่: save state → build prompt → build negative
#   - _do_clear() ทำแค่: reset state keys ที่จำเป็น
# ─────────────────────────────────────────────────────────────────────
from __future__ import annotations
import streamlit as st
from core.master_db import get_master_db
from core.tags_const import QUALITY_PRESETS, CAMERA_PRESETS, NEG_PRESETS, GENDER_NEG_ADDONS, MODE_NEG_ADDONS, get_mode_base_tags
from core.persist import save_tags_state as _save_state
from core.tags_prompt import _build_full_prompt, detect_gender_mode, _tags



def _set_tags(i: int, ids: list) -> None:
    st.session_state[f"c{i}_tags"] = ids


# ── clear ─────────────────────────────────────────────────────────────

def _do_clear(level: str = "full") -> None:
    """
    ล้าง state ตาม level:
    'char_cur' | 'char_all' | 'scene' | 'settings' | 'full'
    """
    s  = st.session_state
    nc = s.get("sp_num_chars", 1)
    ci = s.get("sp_active_char", 0)

    if level in ("char_cur", "full"):
        _set_tags(ci, [])
        s[f"c{ci}_active_archs"] = []
        # ล้าง user_tags + arch_owned ด้วย
        # ถ้าไม่ล้าง 2 keys นี้ display logic จะยังแสดง ✓ เหมือนเดิม
        # เพราะ user_display_ids = _user_tags_set | (set(cur_ids) - _all_arch_ids)
        s[f"c{ci}_user_tags"] = set()
        s[f"c{ci}_arch_owned"] = {}
        for k in list(s.keys()):
            if k.startswith(f"c{ci}_preset_") or k.startswith(f"c{ci}_body_"):
                del s[k]

    if level in ("char_all", "full"):
        for i in range(nc):
            _set_tags(i, [])
            s[f"c{i}_active_archs"] = []
            # ล้าง user_tags + arch_owned ด้วย (เหมือน char_cur)
            s[f"c{i}_user_tags"] = set()
            s[f"c{i}_arch_owned"] = {}
            for k in list(s.keys()):
                if k.startswith(f"c{i}_preset_") or k.startswith(f"c{i}_body_"):
                    del s[k]

    if level in ("scene", "full"):
        s["sp_scene_tags"]         = []
        s["sp_shared_action_tags"] = []  # couple/group action shared pool
        s["_wiz_scene_ids"]        = []

    if level in ("settings", "full"):
        # ล้างเฉพาะ field ที่เป็น Tags-page state เท่านั้น
        # ห้ามล้าง sp_quality / sp_camera / sp_neg_presets / sp_custom_neg
        # เพราะ 4 ค่านี้ถูกตั้งจากหน้าตั้งค่า (04_Settings.py) — ต้องไม่กระทบ
        s.update({
            "sp_extra": "",   # extra prompt ที่พิมพ์บนหน้า Tags
            "sp_neg": "",     # custom neg ที่พิมพ์บนหน้า Tags
        })
        # [NOTE] sp_quality, sp_custom_qual, sp_camera, sp_neg_presets, sp_custom_neg
        # เป็น Settings-page state → แก้ได้เฉพาะบนหน้าตั้งค่าเท่านั้น

    if level == "full":
        s["sp_num_chars"]     = 1
        s["sp_active_char"]   = 0
        s["_prompt_is_break"] = False
        for k in ["base_positive_prompt", "base_negative_prompt",
                  "_saved_pos_prompt", "_saved_neg_prompt",
                  "selected_tags_enhanced", "_saved_tags"]:
            s[k] = "" if isinstance(s.get(k, ""), str) else []

    _sync()


# ── sync ──────────────────────────────────────────────────────────────

def _sync() -> None:
    """
    Rebuild prompt + negative จาก session_state แล้ว save
    เรียกทุกครั้งที่ tags เปลี่ยน

    [v4 FIX] sp_auto_send=False โดย default → prompt จะไม่ถูก push ไปหน้า Home
    อัตโนมัติ จนกว่า user จะกดปุ่ม 🚀 ส่ง ด้วยตัวเอง
    """
    s = st.session_state
    _save_state()

    # ── clear style_tags ถ้า source เป็น Tags Studio ─────────────────
    if s.get("tag_source", "tags") == "tags":
        nc = s.get("sp_num_chars", 1)
        for i in range(nc):
            s[f"c{i}_style_tags"] = []
        # ไม่ล้าง sp_scene_tags ที่นี่ — scene tags เป็น input ของ user
        # การล้างควรเกิดเฉพาะตอน _do_clear("scene") หรือ _do_clear("full") เท่านั้น

    # ── sync gender/mode → session state (backward compat) ───────────
    num_chars = s.get("sp_num_chars", 1)
    mode, gender_for_mode = detect_gender_mode(num_chars)
    s["gender_mode"]  = mode
    s["mode_gender"]  = gender_for_mode
    if mode == "couple":
        s["couple_type"] = gender_for_mode

    # หา solo_gender สำหรับ Home.py
    genders = [s.get(f"c{i}_gender", "all") for i in range(num_chars)]
    explicit = [g for g in genders if g not in ("all", "other", None)]
    if explicit:
        s["solo_gender"] = explicit[0]

    # ── pony quality key (ใช้สำหรับ quality tokens เท่านั้น — ไม่แตะ enable_pony_mode) ──
    q_key = s.get("sp_quality", "anime")

    # ── guard: ถ้า auto_send ปิด → บันทึก draft แล้วออก ─────────────
    # draft ใช้สำหรับ preview เท่านั้น ไม่กระทบ base_positive_prompt จริง
    if not s.get("sp_auto_send", False):
        # build draft prompt สำหรับ preview บนหน้า Tags (แต่ไม่ push ไป Home)
        draft = _build_full_prompt()
        s["_draft_positive_prompt"] = draft
        _save_state()
        return

    # ── build positive prompt ─────────────────────────────────────────
    prompt = _build_full_prompt()
    s["base_positive_prompt"] = prompt
    s["input_mode"]           = "tags"
    s["_saved_pos_prompt"]    = prompt
    s["_draft_positive_prompt"] = prompt  # draft = committed เมื่อ auto_send=True

    # ── build enhanced tags list (สำหรับ prompt_processor) ───────────
    _RM = {"sfw": "__RATING:safe__", "ecchi": "__RATING:questionable__", "nsfw": "__RATING:explicit__"}
    _RP = {"sfw": 0, "ecchi": 1, "nsfw": 2}
    # sp_global_rating มีอำนาจสูงสุด — ใช้เป็น ceiling ของ rating
    _global_r = s.get("sp_global_rating", "sfw")
    highest_rating = max(
        [_global_r] + [s.get(f"c{i}_rating", _global_r) for i in range(num_chars)],
        key=lambda r: _RP.get(r, 0)
    )

    # [CTRL] ai_inject_rating — ควบคุม rating marker ที่ส่งไป prompt_engine
    if s.get("ai_inject_rating", False):
        enhanced = [_RM.get(highest_rating, "__RATING:safe__")]
    else:
        enhanced = []

    # quality tokens — [CTRL] ai_inject_quality toggle
    if s.get("ai_inject_quality", False):
        q_str = QUALITY_PRESETS.get(q_key, "") if q_key != "custom" else s.get("sp_custom_qual", "")
        for tok in q_str.split(","):
            t = tok.strip()
            if not t:
                continue
            if t in ("rating_explicit", "rating_safe", "rating_questionable"):
                continue
            # strip "uncensored" เมื่อ rating ไม่ใช่ nsfw
            # pony_nsfw/pony_real_nsfw hardcode "uncensored" ใน preset แต่ต้องหยุดเมื่อ user ตั้ง Safe/Ecchi
            if t == "uncensored" and highest_rating != "nsfw":
                continue
            enhanced.append(f"__QUALITY__|{t}")

    # camera tokens
    cam_str = CAMERA_PRESETS.get(s.get("sp_camera", "auto"), "")
    for tok in cam_str.split(","):
        t = tok.strip()
        if t:
            enhanced.append(f"__CAMERA__|{t}")
    if mode == "group":
        from core.tags_prompt import _build_person_count
        mode_str = _build_person_count(num_chars)
    else:
        mode_str = get_mode_base_tags(mode, gender_for_mode)
    for tok in mode_str.split(","):
        t = tok.strip()
        if t:
            enhanced.append(f"subject|{t}")

    # char tags
    for i in range(num_chars):
        for tid in _tags(i):
            if not tid:
                continue
            if tid.startswith("raw:"):
                raw = tid[4:].strip()
                if raw:
                    enhanced.append(f"misc|{raw}")
                continue
            tag = get_master_db().get_tag_by_id(tid)
            if tag:
                p = tag.get("prompt", tid).strip() or tid
                enhanced.append(f"{tag.get('category', 'misc')}|{p}")

    # scene + shared action tags — handle raw: prefix
    _all_shared_enhanced = (
        list(s.get("sp_scene_tags", []))
        + list(s.get("sp_shared_action_tags", []))
    )
    for tid in _all_shared_enhanced:
        if not tid:
            continue
        if tid.startswith("raw:"):
            raw = tid[4:].strip()
            if raw:
                enhanced.append(f"misc|{raw}")
            continue
        tag = get_master_db().get_tag_by_id(tid)
        if tag:
            p = tag.get("prompt", tid).strip() or tid
            enhanced.append(f"{tag.get('category', 'misc')}|{p}")

    s["selected_tags_enhanced"] = enhanced
    s["_saved_tags"]            = enhanced

    # ── build negative ────────────────────────────────────────────────
    neg_presets = s.get("sp_neg_presets", [])
    if isinstance(neg_presets, str):
        neg_presets = [neg_presets] if neg_presets and neg_presets != "none" else []

    # score tokens ใน NEG_PRESETS["pony"] ที่ toggle ai_inject_pony_score_neg ควบคุม
    _PONY_SCORE_TOKENS = frozenset({
        "score_6", "score_5", "score_4", "score_3", "score_2", "score_1",
    })
    _do_pony_score_neg = s.get("ai_inject_pony_score_neg", False)

    neg_parts = []
    for key in neg_presets:
        if key == "custom":
            neg_parts.append(s.get("sp_custom_neg", ""))
        elif key in NEG_PRESETS:
            raw = NEG_PRESETS[key]
            # ถ้า toggle ai_inject_pony_score_neg ปิด → กรอง score_6..1 ออกจาก pony preset
            if key == "pony" and not _do_pony_score_neg:
                raw = ", ".join(
                    t.strip() for t in raw.split(",")
                    if t.strip().lower() not in _PONY_SCORE_TOKENS
                )
            neg_parts.append(raw)

    # Gate: auto-inject ทำงานเฉพาะเมื่อ user เลือก base preset แล้วเท่านั้น
    # ถ้าไม่มี base preset → negative prompt ว่างเปล่าตามเจตนา ไม่ inject แอบ
    _BASE_PRESET_KEYS = frozenset({"pony", "anime", "realistic", "xl_base"})
    _has_base_preset  = bool(set(neg_presets) & _BASE_PRESET_KEYS)

    if _has_base_preset:
        # smart gender neg (couple/group เท่านั้น)
        # ตรวจ toggle sp_female_softness_neg และ ai_inject_gender_neg ก่อน inject
        _softness_on = s.get("sp_female_softness_neg", False) and s.get("ai_inject_gender_neg", False)
        if _softness_on and mode in ("couple", "group") and "female" in [s.get(f"c{i}_gender", "all") for i in range(num_chars)]:
            neg_parts.append(GENDER_NEG_ADDONS.get("female_softness", ""))

        # ── face gender lock — ป้องกันหน้าผิด gender ─────────────────────────
        # inject ทุก mode (solo/couple/group) — ปัญหาหน้าเกิดได้ทุก scenario
        # gate ด้วย ai_inject_gender_neg เดิม (ไม่ต้องเพิ่ม toggle ใหม่)
        if s.get("ai_inject_gender_neg", True):
            _char_genders = [s.get(f"c{i}_gender", "all") for i in range(num_chars)]
            if "male" in _char_genders:
                neg_parts.append(GENDER_NEG_ADDONS.get("male_face", ""))
                neg_parts.append(GENDER_NEG_ADDONS.get("male_masculine", ""))
            if "female" in _char_genders:
                neg_parts.append(GENDER_NEG_ADDONS.get("female_face", ""))

        # smart mode neg — inject body-separation blocker ตาม mode + rating
        # skip ถ้า count preset ครอบคลุมอยู่แล้ว
        # [CTRL] ai_inject_body_sep toggle
        _BODY_SEP_COVERED = frozenset({
            "couple_quality", "nsfw_couple", "group_quality", "nsfw_group"
        })
        _count_preset_active = set(neg_presets) & _BODY_SEP_COVERED
        if mode in ("couple", "group") and not _count_preset_active and s.get("ai_inject_body_sep", False):
            _ratings = [s.get(f"c{i}_rating", "sfw") for i in range(num_chars)]
            _is_nsfw  = any(r in ("nsfw", "ecchi") for r in _ratings)
            if mode == "couple":
                _key = "couple_body_sep_nsfw" if _is_nsfw else "couple_body_sep"
            else:
                _key = "group_body_sep_nsfw" if _is_nsfw else "group_body_sep"
            neg_parts.append(MODE_NEG_ADDONS.get(_key, ""))

        # smart solo neg — inject multi-character blocker ในโหมด solo
        # ป้องกัน model วาดตัวละครเพิ่มโดยไม่ได้ตั้งใจ
        # [CTRL] ai_inject_solo_block toggle
        if mode == "solo" and s.get("ai_inject_solo_block", False):
            gender = s.get("c0_gender", "all")
            if gender == "female":
                neg_parts.append(GENDER_NEG_ADDONS.get("solo_multi_block_female", ""))
            elif gender == "male":
                neg_parts.append(GENDER_NEG_ADDONS.get("solo_multi_block_male", ""))
            else:
                neg_parts.append(GENDER_NEG_ADDONS.get("solo_multi_block", ""))

    # smart belly neg (cum inflation ไม่มี pregnancy)
    # [CTRL] ai_inject_belly_neg toggle
    _CUM_IDS  = {"flu_0053", "flu_0016", "msc_0507", "msc_0508"}
    _PREG_IDS = {"bdy_210", "msc_0493", "msc_0539", "act_0040", "msc_0505"}
    all_ids: set[str] = set()
    for i in range(num_chars):
        all_ids.update(_tags(i))
    all_ids.update(s.get("sp_scene_tags", []))
    all_ids.update(s.get("sp_shared_action_tags", []))
    if (all_ids & _CUM_IDS) and not (all_ids & _PREG_IDS) and s.get("ai_inject_belly_neg", False):
        neg_parts.append("pregnant, big belly, belly bulge, stomach bulge, inflated belly, gravid")

    neg_parts.append(s.get("sp_neg", ""))
    neg_parts.append(s.get("sp_neg_settings", ""))

    nseen: set[str] = set()
    nuniq: list[str] = []
    for part in neg_parts:
        for tok in part.split(","):
            t = tok.strip()
            tl = t.lower()
            if t and tl not in nseen:
                nseen.add(tl)
                nuniq.append(t)

    neg = ", ".join(nuniq)
    s["base_negative_prompt"]     = neg
    s["_saved_neg_prompt"]        = neg
    s["negative_tags_enhanced"]   = nuniq
    _save_state()


def sync_from_tags() -> None:
    """เรียกจากหน้า Tags Studio"""
    st.session_state["tag_source"] = "tags"
    _sync()


# ── random system (ไม่เปลี่ยน) ────────────────────────────────────────

_RANDOM_BLUEPRINT: dict[str, list[tuple[str, float, int]]] = {
    "solo": [
        ("character_appearance", 1.5, 3),
        ("character_body", 1.2, 2),
        ("body_details_female", 1.0, 2),
        ("body_details_male", 1.0, 2),
        ("actions_general", 0.8, 1),
    ],
    "couple": [
        ("character_appearance", 1.2, 2),
        ("character_body", 1.0, 2),
        ("actions_intimate", 1.5, 2),
        ("actions_explicit", 1.3, 1),
    ],
    "group": [
        ("character_appearance", 1.0, 2),
        ("actions_explicit", 1.5, 2),
        ("actions_intimate", 1.2, 1),
    ],
}

def _commit_to_home() -> None:
    """
    [NEW v4] บังคับ push prompt ปัจจุบันไปหน้า Home ทันที
    เรียกจากปุ่ม 🚀 ส่ง บนทุกหน้า
    ทำงานเหมือน _sync() แต่บังคับ auto_send=True ชั่วคราว
    """
    s = st.session_state
    _prev = s.get("sp_auto_send", False)
    s["sp_auto_send"] = True
    _sync()
    s["sp_auto_send"] = _prev

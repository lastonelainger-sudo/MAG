# หน้าที่: Main random tag logic — entry points ที่ pages ใช้
# Dependencies:
#   core/tags_random_const.py      — constants, blueprints, helpers
#   core/tags_random_validators.py — validation + conflict resolution
from __future__ import annotations
import random
import streamlit as st
from core.master_db import get_master_db
from core.tags_const import (
    CHARACTER_ARCHETYPES, ARCHETYPE_PRESETS, RATING_POOL,
    MODE_TAGS, MODE_SUBCAT_SHOW, SUBCAT_RATING, MAX_CHARS,
    SCENE_CATS, ACTION_CATS, CHAR_CATS,
)
from core.tags_archetype import _lookup_archetype_ids

# ── Re-export from const (backward compat — pages ที่ import โดยตรง) ──────────
from core.tags_random_const import (
    _CONFLICT_GROUPS_COMPREHENSIVE,
    _STYLE_AFFINITY,
    _NSFW_CRITICAL_ANATOMY,
    _TAG_LIMITS,
    _tags, _set_tags, _open_subs,
    _RANDOM_BLUEPRINT, _MODE_ACCEPT, _RANDOM_COUNT,
    _ACTION_CATS, _SCENE_CATS, _APPEARANCE_CATS,
    _ARCH_MALE_SECTIONS, _ARCH_NEUTRAL_SECTIONS, _ARCH_APPEARANCE_SECTIONS,
    CharRandomResult,
    _get_appearance_archetypes, _get_effective_mode, _get_rating,
    RandomLayers,
)

# ── Re-export from validators (backward compat) ────────────────────────────────
from core.tags_random_validators import (
    _detect_conflicts_in_tags,
    _resolve_conflicts,
    _enforce_style_consistency,
    _validate_nsfw_anatomy,
    _enforce_tag_count_limits,
    _smart_nsfw_injection,
    _validate_and_fix_tags,
)

# ── smart random tags ─────────────────────────────────────────────────

def _smart_random_tags(
    ci_idx: int,
    effective_mode: str,
    exclude_ids: set[str] | None = None,
    action_only: bool = False,
) -> list[str]:
    """
    สุ่ม tags appearance สำหรับ char เดียว
    NOTE: ไม่ set session_state โดยตรง — caller เป็นผู้ routing

    .. deprecated::
        ``action_only`` ถูก deprecate ตั้งแต่ CHAR-FOCUS v2 — ฟังก์ชันนี้สุ่มเฉพาะ
        appearance เสมอ ไม่ว่า action_only จะเป็น True หรือไม่ก็ตาม
        จะถูกลบออกใน release ถัดไป
    """
    if action_only:
        import warnings
        warnings.warn(
            "_smart_random_tags(action_only=True) is deprecated and has no effect. "
            "The parameter will be removed in a future release.",
            DeprecationWarning,
            stacklevel=2,
        )
    _RATING_RANK    = {"sfw": 0, "ecchi": 1, "nsfw": 2}
    rating  = _get_rating(ci_idx)
    gender  = st.session_state.get(f"c{ci_idx}_gender", "all")

    _gender_key = f"_resolved_gender_{ci_idx}"
    if gender == "all":
        gender = st.session_state.get(_gender_key) or random.choice(["female", "male"])
        st.session_state[_gender_key] = gender
    else:
        st.session_state.pop(_gender_key, None)

    r_pool  = RATING_POOL.get(rating, ["sfw"])
    g_arg   = None if gender == "all" else gender
    accept  = _MODE_ACCEPT[effective_mode]
    exclude = exclude_ids or set()

    _GENDER_CONFLICT: dict[str, set[str]] = {
        "male": {
            "breast focus", "chest focus", "wide-set breasts", "breasts",
            "nipple", "nipples", "pussy", "vagina", "clitoris", "vulva", "labia",
            "womb", "uterus", "child bearing hips", "wide hips",
            "beautiful legs", "shapely legs", "perfect legs", "slim legs",
            "thin legs", "slender legs", "skinny legs", "petite legs",
            "feminine", "female body", "female form",
            "maid", "maid apron", "french maid", "lingerie", "bra",
            "skirt", "dress", "bikini", "women's suit", "pencil skirt",
            "pleated skirt", "miniskirt", "office lady", "serafuku",
            "stocking", "stockings", "thighhigh", "garter",
            "landing strip", "trimmed pubic", "armpit hair", "underarm hair",
            "1girl", "solo female", "yuri", "futanari",
        },
        "female": {
            "penis", "cock", "erection", "testicles", "visible balls", "large balls",
            "yaoi", "1boy", "solo male", "bara", "bulge",
        },
    }
    _conflict = _GENDER_CONFLICT.get(gender, set())
    _is_sex_mode = effective_mode in ("couple", "group") and "nsfw" in r_pool

    # [CHAR-FOCUS v2] action_only ถูก deprecate แล้ว — _smart_random_tags ใช้ appearance เท่านั้น
    # action ไม่ถูกสุ่มจาก _smart_random_tags อีกต่อไป
    blueprint = _RANDOM_BLUEPRINT.get(effective_mode, [])
    min_n, max_n = _RANDOM_COUNT.get(effective_mode, (3, 6))

    def _filter_body(bp: list) -> list:
        out = []
        for cat, weight, max_picks in bp:
            if cat.startswith("body_details_"):
                expected = cat.replace("body_details_", "")
                if gender not in ("all", "other") and expected != gender:
                    continue
                if gender in ("all", "other"):
                    weight *= 0.5
            out.append((cat, weight, max_picks))
        return out

    blueprint = _filter_body(blueprint)
    target_count = random.randint(min_n, max_n)

    _SEX_PRIORITY = {"actions_explicit", "actions_intimate"}
    _FEMALE_TEXT  = {"breast", "nipple", "pussy", "vagina", "clitoris", "vulva", "paizuri", "titfuck", "yuri", "1girl"}
    _MALE_TEXT    = {"penis", "cock", "dick", "erection", "testicle", "yaoi", "1boy"}

    _num_chars_now = st.session_state.get("sp_num_chars", 1)
    _male_in_group = sum(1 for gi in range(_num_chars_now) if st.session_state.get(f"c{gi}_gender", "all") == "male")
    _is_mixed = effective_mode == "group" and _male_in_group >= 1
    _MIXED_BLOCK = {
        "oviposition", "implantation", "egg insertion",
        "slim legs", "thin legs", "slender legs", "skinny legs", "beautiful legs",
    } if _is_mixed else set()

    def _text_ok(tag_dict: dict) -> bool:
        if tag_dict.get("gender", "all") != "all":
            return True
        p = tag_dict.get("prompt", "").lower()
        if gender == "male"   and any(w in p for w in _FEMALE_TEXT):   return False
        if gender == "female" and any(w in p for w in _MALE_TEXT):     return False
        if _MIXED_BLOCK       and any(w in p for w in _MIXED_BLOCK):   return False
        return True

    def pick_from_blueprint(bp: list, target: int) -> list[str]:
        if not bp:
            return []
        cat_picks: dict[str, int] = {}
        rem = target

        # [CHAR-FOCUS v2] ลบ action_only branch — blueprint เป็น appearance เท่านั้น
        bp_to_dist = bp
        total_w = sum(w for _, w, _ in bp_to_dist) if bp_to_dist else 1
        for cat, weight, max_picks in sorted(bp_to_dist, key=lambda x: -x[1]):
            if rem <= 0: break
            prob  = weight / total_w
            picks = min(max_picks, max(1, round(target * prob)))
            picks = min(picks, rem)
            cat_picks[cat] = picks
            rem -= picks

        ids: list[str] = []
        for cat, n in cat_picks.items():
            pool = get_master_db().get_tags(category=cat, gender=g_arg, include_deprecated=False)
            pool = [t for t in pool
                    if t.get("rating", "sfw") in r_pool
                    and t.get("mode", "solo") in accept
                    and _text_ok(t)
                    and not any(c in t.get("prompt", "").lower() for c in _conflict)]
            if not pool:
                pool = get_master_db().get_tags(category=cat, gender="all", include_deprecated=False)
                pool = [t for t in pool
                        if t.get("rating", "sfw") in r_pool
                        and t.get("mode", "solo") in accept
                        and not any(c in t.get("prompt", "").lower() for c in _conflict)]
            if not pool:
                continue
            if exclude:
                fresh = [t for t in pool if t["id"] not in exclude]
                pool  = fresh if fresh else pool
            chosen = random.sample(pool, min(n, len(pool)))
            ids.extend(t["id"] for t in chosen)
        return ids

    ids = pick_from_blueprint(blueprint, target_count)

    # nude injection (appearance only)
    nude_ids: list[str] = []
    if "nsfw" in r_pool and random.random() < 0.70:
        _NUDE_UNIVERSAL = ["cin_0016", "cin_0027", "msc_0460"]
        _NUDE_FEMALE    = ["cin_0025", "cin_0015", "cin_0018", "cin_0020", "cin_0017", "cin_0026"]
        _NUDE_MALE      = ["cin_0025", "cin_0015", "cin_0027"]
        if gender in ("female", "futa"):
            pool_nude = _NUDE_UNIVERSAL + _NUDE_FEMALE
        elif gender == "male":
            pool_nude = list(dict.fromkeys(_NUDE_UNIVERSAL + _NUDE_MALE))
        else:
            pool_nude = _NUDE_UNIVERSAL
        if effective_mode in ("couple", "group"):
            pool_nude += ["msc_0604"]
            pool_nude  = [t for t in pool_nude if t not in {"cin_0017", "cin_0020"}]

        nude_ids = random.sample(pool_nude, min(2 if random.random() < 0.5 else 1, len(pool_nude)))

        # กรอง clothing sfw ออก
        _clothing_ids: set[str] = set()
        for _ccat in ("clothing_outer", "clothing_inner"):
            for _ct in get_master_db().get_tags(category=_ccat, include_deprecated=False):
                if _ct.get("rating", "sfw") != "nsfw":
                    _clothing_ids.add(_ct["id"])
        ids = [tid for tid in ids if tid not in _clothing_ids]

    all_ids = ids + nude_ids
    seen: set[str] = set()
    unique: list[str] = []
    for tid in all_ids:
        if tid not in seen:
            seen.add(tid)
            unique.append(tid)

    # pass 3 fill — เฉพาะ appearance categories เท่านั้น
    # [CHAR-FOCUS v2] ลบ action fill ออก — ไม่สุ่ม action อัตโนมัติ
    if len(unique) < min_n:
        fill_cats = ["character_appearance", "character_body", "clothing_outer", "character_hair"]
        for cat in fill_cats:
            if len(unique) >= min_n: break
            pool = get_master_db().get_tags(category=cat, gender=g_arg, include_deprecated=False)
            pool = [t for t in pool
                    if t.get("rating", "sfw") in r_pool
                    and t.get("mode", "solo") in accept
                    and t["id"] not in seen
                    and not any(c in t.get("prompt", "").lower() for c in _conflict)]
            if not pool:
                pool = get_master_db().get_tags(category=cat, gender="all", include_deprecated=False)
                pool = [t for t in pool
                        if t.get("rating", "sfw") in r_pool
                        and t.get("mode", "solo") in accept
                        and t["id"] not in seen
                        and not any(c in t.get("prompt", "").lower() for c in _conflict)]
            for t in random.sample(pool, min(2, len(pool))):
                if t["id"] not in seen:
                    seen.add(t["id"])
                    unique.append(t["id"])

    # 🚀 ENHANCEMENT v4.0: Apply validation pipeline
    validated_ids = _validate_and_fix_tags(
        unique,
        gender=gender,
        rating=rating,
        effective_mode=effective_mode,
        db=get_master_db(),
        max_retries=2
    )

    return validated_ids


# ── main entry point ──────────────────────────────────────────────────

def _random_tags(ci_idx: int, layers: "RandomLayers | None" = None) -> None:
    """
    [v3.0] สุ่ม tags พร้อม routing ถูกต้อง

    BUG1+2 FIX: clear shared pools ก่อน → route action→shared, scene→sp_scene
    BUG6 FIX:   scene สุ่มแค่ครั้งเดียวต่อ call (ไม่ per-char ซ้ำกัน)
    """
    effective_mode = _get_effective_mode()
    num_chars      = st.session_state.get("sp_num_chars", 1)
    used_archetypes: list[str] = []

    # clear resolved-gender cache
    for gi in range(num_chars):
        st.session_state.pop(f"_resolved_gender_{gi}", None)

    # clear ทั้ง scene และ action ก่อนสุ่มใหม่ทุกครั้ง
    # เดิม preserve sp_shared_action_tags → action เก่าค้างข้ามรอบ → ภาพมั่ว
    st.session_state["sp_scene_tags"] = []
    st.session_state["sp_shared_action_tags"] = []

    # เก็บ locked char tags
    _locked_tags: dict[int, list] = {}
    for gi in range(num_chars):
        if st.session_state.get(f"c{gi}_tags_locked", False):
            _locked_tags[gi] = list(_tags(gi))

    # clear preset/body state UI keys
    for gi in range(num_chars):
        for k in list(st.session_state.keys()):
            if k.startswith(f"c{gi}_preset_") or k.startswith(f"c{gi}_body_"):
                del st.session_state[k]

    # สุ่มทุก char → collect results
    results: list[CharRandomResult] = []
    all_used: set[str] = set()

    # [BUG FIX] Gender coordination สำหรับ couple mode
    # ป้องกัน: สุ่ม 2 ตัวอิสระ → อาจได้ชายทั้งคู่/หญิงทั้งคู่โดยไม่ตั้งใจ
    # ถ้า gender="all" (ไม่ได้ตั้งชัด) → pre-assign: char0=female, char1=male (hetero default)
    if effective_mode == "couple":
        _g0_orig = st.session_state.get("c0_gender", "all")
        _g1_orig = st.session_state.get("c1_gender", "all")
        if _g0_orig == "all" and _g1_orig == "all":
            # hetero default: char0 female, char1 male
            st.session_state["c0_gender"] = "female"
            st.session_state["c1_gender"] = "male"
        elif _g0_orig == "all" and _g1_orig != "all":
            # char1 ตั้งไว้แล้ว → char0 ตรงข้าม
            st.session_state["c0_gender"] = "male" if _g1_orig == "female" else "female"
        elif _g1_orig == "all" and _g0_orig != "all":
            # char0 ตั้งไว้แล้ว → char1 ตรงข้าม
            st.session_state["c1_gender"] = "male" if _g0_orig == "female" else "female"

    # [BUG FIX] Gender coordination สำหรับ group mode (3+ chars)
    # ถ้าทุกตัว gender="all" → pre-assign ให้ดีกว่าปล่อย random อิสระ
    # default: char0=female, char1=male, char2+ = female (hetero gangbang default)
    # [GROUP GENDER SMART FIX] Gender coordination สำหรับ group mode (3+ chars)
    # เดิม: ตัวที่เหลือทั้งหมด default เป็น female → ได้ 3+ หญิงโดยไม่ตั้งใจ
    # แก้: วิเคราะห์ context → ถ้ายังไม่มี male เลย → assign ตัวแรกที่ "all" เป็น male
    elif effective_mode == "group":
        _genders_now = [st.session_state.get(f"c{gi}_gender", "all") for gi in range(num_chars)]
        _all_unset   = all(g == "all" for g in _genders_now)

        if _all_unset:
            # ไม่มีใครตั้งเลย → gangbang default: female, male, female...
            st.session_state["c0_gender"] = "female"
            st.session_state["c1_gender"] = "male"
            for gi in range(2, num_chars):
                st.session_state[f"c{gi}_gender"] = "female"
        else:
            # บางตัวตั้งแล้ว → fill อัจฉริยะ
            _has_male   = any(g == "male"   for g in _genders_now)
            _unset_idxs = [gi for gi, g in enumerate(_genders_now) if g == "all"]

            if not _has_male and _unset_idxs:
                # ยังไม่มีผู้ชาย → assign ตัวแรกที่ "all" เป็น male
                st.session_state[f"c{_unset_idxs[0]}_gender"] = "male"
                for gi in _unset_idxs[1:]:
                    st.session_state[f"c{gi}_gender"] = "female"
            else:
                # มี male อยู่แล้ว → ที่เหลือเป็น female
                for gi in _unset_idxs:
                    st.session_state[f"c{gi}_gender"] = "female"

    for i in range(num_chars):
        # [SCENE-PER-CHAR FIX] เฉพาะ char แรก (i==0) เท่านั้นที่สุ่ม scene
        # ป้องกัน: 3 chars → 3 scenes อิสระ → action pool รวม "multiple males" ฯลฯ
        res = _random_archetype_char(i, effective_mode, used_archetypes, all_used,
                                     pick_scene=(i == 0), layers=layers)
        results.append(res)
        all_used.update(res.char_ids)

    # [BUG1+6 FIX] route CharRandomResult → pools ที่ถูกต้อง
    scene_seen:  set[str] = set()
    action_seen: set[str] = set()
    merged_scene:  list[str] = []
    merged_action: list[str] = []

    for i, res in enumerate(results):
        # char_ids → c{i}_tags
        char_ids = res.char_ids
        if i in _locked_tags:
            locked   = _locked_tags[i]
            char_ids = locked + [t for t in char_ids if t not in set(locked)]
        _set_tags(i, char_ids)
        _auto_expand_subs(i)

        # scene_ids → sp_scene_tags (dedup cross-char)
        for sid in res.scene_ids:
            if sid not in scene_seen:
                scene_seen.add(sid)
                merged_scene.append(sid)

        # action_ids → sp_shared_action_tags (dedup cross-char)
        for aid in res.action_ids:
            if aid not in action_seen:
                action_seen.add(aid)
                merged_action.append(aid)

    # [BUG FIX] กรอง action tags ที่ขัดแย้งกับ gender ของ chars ที่กำหนด
    # เช่น "multiple males" เมื่อ user ตั้ง 3 ตัวละครเป็นหญิงทั้งหมด
    merged_action = _filter_action_by_gender(merged_action, num_chars)

    st.session_state["sp_scene_tags"] = merged_scene

    # เขียน action pool ทุกครั้ง (cleared แล้วข้างบน)
    st.session_state["sp_shared_action_tags"] = merged_action

    # [BUG FIX] auto-assign sp_char_roles สำหรับ couple mode
    # ป้องกัน: _build_interaction ไม่รู้ว่าใครทำกับใคร → ตัวละครยืนแยกกัน ไม่ผสมพันกัน
    if effective_mode == "couple" and num_chars == 2 and merged_action:
        _ar_g0 = st.session_state.get("c0_gender", "all")
        _ar_g1 = st.session_state.get("c1_gender", "all")
        if _ar_g0 == "male" and _ar_g1 == "female":
            st.session_state["sp_char_roles"] = {"0": "active", "1": "passive"}
        elif _ar_g0 == "female" and _ar_g1 == "male":
            st.session_state["sp_char_roles"] = {"0": "passive", "1": "active"}
        elif _ar_g0 in ("female", "futa") and _ar_g1 in ("female", "futa"):
            st.session_state["sp_char_roles"] = {"0": "both", "1": "both"}
        elif _ar_g0 == "male" and _ar_g1 == "male":
            st.session_state["sp_char_roles"] = {"0": "active", "1": "passive"}

    # [BUG FIX] auto-assign sp_char_roles สำหรับ group mode (3+ chars)
    # _build_interaction จะอ่าน roles เพื่อสร้าง "Xboy action with Ygirls"
    elif effective_mode == "group" and num_chars >= 3 and merged_action:
        _genders = [st.session_state.get(f"c{gi}_gender", "all") for gi in range(num_chars)]
        _n_male   = _genders.count("male")
        _n_female = _genders.count("female")
        _n_futa   = _genders.count("futa")
        roles: dict[str, str] = {}

        if _n_male == 1 and (_n_female + _n_futa) >= 2:
            # 1 male + 2+ female → male=active, females=passive (gangbang)
            for gi, g in enumerate(_genders):
                roles[str(gi)] = "active" if g == "male" else "passive"
        elif _n_female == 1 and _n_male >= 2:
            # 1 female + 2+ male → female=passive, males=active (reverse gangbang)
            for gi, g in enumerate(_genders):
                roles[str(gi)] = "passive" if g == "female" else "active"
        elif _n_male == 0:
            # all female/futa → both
            for gi in range(num_chars):
                roles[str(gi)] = "both"
        elif _n_female == 0 and _n_futa == 0:
            # all male → alternate active/passive
            for gi in range(num_chars):
                roles[str(gi)] = "active" if gi == 0 else "passive"
        else:
            # mixed unclear → skip (let _build_interaction handle via gender count)
            roles = {}

        if roles:
            st.session_state["sp_char_roles"] = roles


def _random_tags_subset(target_indices: list[int], layers: "RandomLayers | None" = None) -> None:
    """
    [v3.1] สุ่ม tags เฉพาะ char ที่อยู่ใน target_indices เท่านั้น
    ใช้สำหรับ:
      - สุ่มตัวหลักอย่างเดียว: target_indices=[sp_main_char]
      - สุ่มตัวรองอย่างเดียว:  target_indices=[i for i ≠ sp_main_char]

    Char ที่ไม่อยู่ใน target_indices จะ PRESERVE tags เดิมไว้ครบ
    Scene/Action shared pools จะถูก rebuild ใหม่ทั้งหมดเพื่อความ consistent
    """
    if not target_indices:
        return

    effective_mode = _get_effective_mode()
    num_chars      = st.session_state.get("sp_num_chars", 1)
    used_archetypes: list[str] = []

    # clear resolved-gender cache สำหรับ chars ที่จะสุ่ม
    for gi in target_indices:
        st.session_state.pop(f"_resolved_gender_{gi}", None)

    # clear scene + action ก่อนสุ่มใหม่ทุกครั้ง
    st.session_state["sp_scene_tags"] = []
    st.session_state["sp_shared_action_tags"] = []

    # เก็บ locked char tags
    _locked_tags: dict[int, list] = {}
    for gi in range(num_chars):
        if st.session_state.get(f"c{gi}_tags_locked", False):
            _locked_tags[gi] = list(_tags(gi))

    # clear preset/body state UI keys เฉพาะ chars ที่จะสุ่ม
    for gi in target_indices:
        for k in list(st.session_state.keys()):
            if k.startswith(f"c{gi}_preset_") or k.startswith(f"c{gi}_body_"):
                del st.session_state[k]

    # รวม ids จาก preserved chars เพื่อ exclude ไม่ให้ซ้ำ
    all_used: set[str] = set()
    for i in range(num_chars):
        if i not in target_indices:
            all_used.update(_tags(i))

    # สุ่มเฉพาะ target chars
    target_set    = set(target_indices)
    # [SCENE-PER-CHAR FIX] เฉพาะ target char ตัวแรกเท่านั้นที่สุ่ม scene
    _first_target = min(target_indices) if target_indices else -1
    results: dict[int, "CharRandomResult"] = {}
    for i in range(num_chars):
        if i in target_set:
            res = _random_archetype_char(i, effective_mode, used_archetypes, all_used,
                                         pick_scene=(i == _first_target), layers=layers)
            results[i] = res
            all_used.update(res.char_ids)

    # apply char_ids: สุ่ม → ใช้ result; preserved → ใช้ tags เดิม
    scene_seen:  set[str] = set()
    action_seen: set[str] = set()
    merged_scene:  list[str] = []
    merged_action: list[str] = []

    for i in range(num_chars):
        if i in results:
            res = results[i]
            char_ids = res.char_ids
            if i in _locked_tags:
                locked   = _locked_tags[i]
                char_ids = locked + [t for t in char_ids if t not in set(locked)]
            _set_tags(i, char_ids)
            _auto_expand_subs(i)

            for sid in res.scene_ids:
                if sid not in scene_seen:
                    scene_seen.add(sid)
                    merged_scene.append(sid)
            for aid in res.action_ids:
                if aid not in action_seen:
                    action_seen.add(aid)
                    merged_action.append(aid)
        # preserved chars: tags ไม่เปลี่ยน — scene/action ของพวกเขา drop ไป
        # (rebuild scene จาก singletons ของ target chars เพียงพอ)

    # [BUG FIX] กรอง action tags ที่ขัดแย้งกับ gender ของ chars ที่กำหนด
    merged_action = _filter_action_by_gender(merged_action, num_chars)

    st.session_state["sp_scene_tags"] = merged_scene

    # เขียน action pool ทุกครั้ง (cleared ก่อนหน้าแล้ว)
    st.session_state["sp_shared_action_tags"] = merged_action

    # [BUG FIX] sync sp_char_roles หลัง subset random
    # gender อาจเปลี่ยน (เช่น สุ่มตัวหลักใหม่ได้เพศต่าง) → roles เก่า invalid
    if merged_action:
        _genders_sub = [st.session_state.get(f"c{gi}_gender", "all") for gi in range(num_chars)]
        _n_male_sub   = _genders_sub.count("male")
        _n_female_sub = _genders_sub.count("female")
        _n_futa_sub   = _genders_sub.count("futa")

        if effective_mode == "couple" and num_chars == 2:
            _g0s, _g1s = _genders_sub[0], _genders_sub[1]
            if _g0s == "male" and _g1s == "female":
                st.session_state["sp_char_roles"] = {"0": "active", "1": "passive"}
            elif _g0s == "female" and _g1s == "male":
                st.session_state["sp_char_roles"] = {"0": "passive", "1": "active"}
            elif _g0s in ("female", "futa") and _g1s in ("female", "futa"):
                st.session_state["sp_char_roles"] = {"0": "both", "1": "both"}
            elif _g0s == "male" and _g1s == "male":
                st.session_state["sp_char_roles"] = {"0": "active", "1": "passive"}

        elif effective_mode == "group" and num_chars >= 3:
            roles_sub: dict[str, str] = {}
            if _n_male_sub == 1 and (_n_female_sub + _n_futa_sub) >= 2:
                for gi, g in enumerate(_genders_sub):
                    roles_sub[str(gi)] = "active" if g == "male" else "passive"
            elif _n_female_sub == 1 and _n_male_sub >= 2:
                for gi, g in enumerate(_genders_sub):
                    roles_sub[str(gi)] = "passive" if g == "female" else "active"
            elif _n_male_sub == 0:
                for gi in range(num_chars):
                    roles_sub[str(gi)] = "both"
            elif _n_female_sub == 0 and _n_futa_sub == 0:
                for gi in range(num_chars):
                    roles_sub[str(gi)] = "active" if gi == 0 else "passive"
            if roles_sub:
                st.session_state["sp_char_roles"] = roles_sub


# ── archetype char random ─────────────────────────────────────────────

def _filter_action_by_gender(action_ids: list[str], num_chars: int) -> list[str]:
    """
    [BUG FIX] กรอง action tags ที่ implicitly เพิ่มตัวละครขัดแย้งกับ chars ที่กำหนดไว้
    เช่น "multiple males, group of men" เมื่อ user ตั้ง 3 หญิง → AI generate ผู้ชายพิเศษ
    """
    male_count   = sum(1 for gi in range(num_chars)
                       if st.session_state.get(f"c{gi}_gender", "all") == "male")
    female_count = sum(1 for gi in range(num_chars)
                       if st.session_state.get(f"c{gi}_gender", "all") == "female")

    _EXTRA_MALE_KWS   = {"multiple males", "group of men", "multiple men", "many men"}
    _EXTRA_FEMALE_KWS = {"multiple females", "multiple girls", "multiple women",
                         "group of girls", "many girls", "many women"}

    out: list[str] = []
    for tid in action_ids:
        tag = get_master_db().get_tag_by_id(tid)
        if not tag:
            out.append(tid)
            continue
        p = tag.get("prompt", "").lower()
        # ถ้าไม่มี male ใน defined chars → block extra-male tags
        if male_count == 0 and any(kw in p for kw in _EXTRA_MALE_KWS):
            continue
        # ถ้าไม่มี female ใน defined chars → block extra-female tags
        if female_count == 0 and any(kw in p for kw in _EXTRA_FEMALE_KWS):
            continue
        out.append(tid)
    return out


def _random_archetype_char(
    ci_idx: int,
    effective_mode: str,
    used_archetypes: list[str],
    exclude_ids: set[str],
    pick_scene: bool = True,
    layers: "RandomLayers | None" = None,
) -> CharRandomResult:
    """
    [v5.0] Ultra-Smart Archetype Random — returns CharRandomResult

    Pipeline:
      Layer 1 — Character Template  [SPECIES FIX: filter by c{i}_species]
      Layer 2 — Outfit (ถ้า template ไม่มีชุด + ไม่ใช่ nsfw)
      Layer 3 — Body Details (bust/hips/shape/anatomy) [BUG4 FIX]
      Layer 4 — Body State (nude/ecchi) [BUG5 FIX: male nsfw รองรับ]
      Layer 5 — Scene Preset [BUG6 FIX: return แยก] [SCENE-PER-CHAR FIX: pick_scene gate]
      Layer 6 — Expression
      Layer 7 — Nationality accent (30%, human species only)
      Layer 8 — Supplemental Actions (action_only=True)
    """
    _RATING_RANK    = {"sfw": 0, "ecchi": 1, "nsfw": 2}
    _RATING_BY_RANK = {0: "sfw", 1: "ecchi", 2: "nsfw"}

    # ── Layer control default — ถ้าไม่ส่ง layers มา = สุ่มทุก layer ──
    if layers is None:
        layers = RandomLayers.all_on()

    rating  = _get_rating(ci_idx)
    _r_rank = _RATING_RANK[rating]

    gender = st.session_state.get(f"c{ci_idx}_gender", "all")
    if gender == "all":
        gender = random.choice(["female", "male"])
        # [GENDER-PERSIST FIX] write กลับ session_state ทันที
        # ป้องกัน detect_gender_mode() ใน _build_full_prompt() / _sync() อ่านค่า "all"
        # แล้วสุ่มเพศซ้ำได้ผลต่างจาก template ที่เลือกไปแล้ว (เช่น template female แต่ mode_str = "1boy, solo")
        st.session_state[f"c{ci_idx}_gender"] = gender

    # ── [SPECIES FIX] อ่าน species ที่ user เลือกไว้ ─────────────────
    species = "all"  # [REMOVED] species selector ถูกลบแล้ว — ใช้ "all" เสมอ

    _db = get_master_db()

    def _kw_to_id(kw: str, pool: list[dict]) -> str | None:
        kl = kw.lower().strip()
        for match_fn in [
            lambda t: t.get("prompt", "").lower() == kl,
            lambda t: t.get("prompt", "").lower().split(",")[0].strip() == kl,
            lambda t: kl in t.get("prompt", "").lower(),
        ]:
            for t in pool:
                if match_fn(t):
                    return t["id"]
        return None

    def _kws_to_ids(kws: list[str], cats: list[str], req_gender: str | None = None) -> list[str]:
        """ค้นหา tag IDs จาก keyword list ใน categories ที่กำหนด

        [GENDER-FILTER FIX] เพิ่ม req_gender parameter:
        - req_gender=None → ใช้ gender ของ char ปัจจุบัน (default ปลอดภัย)
        - req_gender="all" → ไม่ filter (ใช้เมื่อต้องการ pool ทุก gender โดยตั้งใจ)
        - req_gender="female"/"male"/"futa" → filter pool เฉพาะ gender นั้น + "all"

        ป้องกัน: male char ค้นใน character_body pool แล้วได้ female breast tags
        เพราะ pool จะ filter เหลือแค่ gender=male และ gender=all
        """
        effective_gender = req_gender if req_gender is not None else gender
        pool: list[dict] = []
        for cat in cats:
            for sub in _db.get_subcategories(cat):
                all_tags = _db.get_tags(category=cat, subcategory=sub["name"], include_deprecated=False)
                if effective_gender == "all":
                    pool.extend(all_tags)
                else:
                    pool.extend(t for t in all_tags
                                if t.get("gender", "all") in (effective_gender, "all"))
        ids: list[str] = []
        seen: set[str] = set()
        for kw in kws:
            tid = _kw_to_id(kw, pool)
            if tid and tid not in seen:
                ids.append(tid)
                seen.add(tid)
        return ids

    def _filter_gender(entries: list[dict]) -> list[dict]:
        return [e for e in entries if e.get("gender", "all") in (gender, "all")]

    def _filter_rating_e(entries: list[dict], max_r: int | None = None) -> list[dict]:
        r = max_r if max_r is not None else _r_rank
        return [e for e in entries if _RATING_RANK.get(e.get("rating", "sfw"), 0) <= r]

    _AP       = ARCHETYPE_PRESETS
    _ct_all   = _AP.get("character_templates", {}).get("entries", [])
    _sc_all   = _AP.get("scene_presets", {}).get("entries", [])
    _ot_all   = _AP.get("outfit_templates", {}).get("entries", [])
    _ba       = _AP.get("body_addons", {})
    _bs_all   = _AP.get("body_state", {}).get("entries", [])
    _expr_all = _ba.get("expression_state", {}).get("entries", [])

    _THEME_AFFINITY: dict[str, list[str]] = {
        "พยาบาล":     ["sc_clinic", "🏥 คลินิก"],
        "หมอ":        ["sc_clinic", "🏥 คลินิก"],
        "นักเรียน":   ["sc_classroom", "🏫 ห้องเรียน"],
        "อาจารย์":    ["sc_classroom", "🏫 ห้องเรียน"],
        "เมด":        ["sc_s_01", "🌸 นั่งพักผ่อน"],
        "ออฟฟิศ":     ["sc_s_02", "🌸 ยืนโพส"],
        "ไอดอล":      ["sc_s_04", "🌸 ใต้ดอกซากุระ"],
        "กิโมโน":     ["sc_s_04", "🌸 ใต้ดอกซากุระ"],
        "มิโกะ":      ["sc_s_04", "🌸 ใต้ดอกซากุระ"],
        "นักรบ":      ["🌲 กลางป่า"],
        "นินจา":      ["🌲 กลางป่า"],
        "โจรสลัด":    ["🌲 กลางป่า"],
        "นางเงือก":   ["🌲 กลางป่า"],
        "ซัคคิวบัส":  ["sc_s_10", "🔞 โชว์ตัว"],
        "แวมไพร์":    ["sc_s_11"],
        "สาวแมว":     ["sc_s_12"],
        "สาวกระต่าย": ["sc_s_12"],
    }

    # ════ LAYER 1 — Character Template ══════════════════════════════
    chosen_ct: dict | None = None
    ct_tag_ids: list[str] = []
    _template_label = ""

    if layers.template:
        ct_pool = _filter_gender(_filter_rating_e(_ct_all))

        # male/female section guard (ป้องกัน female char ได้ male archetype)
        if gender == "female":
            ct_pool = [e for e in ct_pool if e.get("section", "") not in _ARCH_MALE_SECTIONS]
        elif gender == "male":
            ct_pool = [e for e in ct_pool if
                       e.get("section", "") in _ARCH_MALE_SECTIONS
                       or e.get("section", "") in _ARCH_NEUTRAL_SECTIONS]

        # fallback: relax gender guard ถ้า pool ว่าง
        if not ct_pool:
            ct_pool = _filter_rating_e(_ct_all)  # relax gender

        fresh_ct = [e for e in ct_pool if e["label"] not in used_archetypes]
        ct_pool  = fresh_ct if fresh_ct else ct_pool

        if ct_pool:
            chosen_ct = random.choice(ct_pool)
            used_archetypes.append(chosen_ct["label"])
            _template_label = chosen_ct["label"]
            ct_tag_ids = _kws_to_ids(
                chosen_ct["tags"],
                ["character_appearance", "clothing_outer", "clothing_inner",
                 "character_hair", "character_expression", "special_art",
                 "special_monster", "scene_environment",
                 "body_details_female", "body_details_male", "body_details_futa"],
            )

    # ════ LAYER 2 — Outfit ══════════════════════════════════════════
    _OUTFIT_KWS = {
        "uniform", "outfit", "dress", "suit", "skirt", "shirt", "pants",
        "coat", "jacket", "kimono", "yukata", "robe", "armor",
        "leotard", "swimsuit", "bikini", "lingerie", "underwear",
        "gym", "sport", "athletic", "workout", "activewear", "jersey",
        "hoodie", "sweatpants", "tank top", "sleeveless",
    }
    _template_has_outfit = any(
        any(kw in tag.lower() for kw in _OUTFIT_KWS)
        for tag in (chosen_ct["tags"] if chosen_ct else [])
    )

    outfit_tag_ids: list[str] = []
    _outfit_label = ""

    if layers.outfit and not _template_has_outfit and rating != "nsfw":
        ot_pool = _filter_gender(_filter_rating_e(_ot_all))
        if ot_pool:
            chosen_ot = random.choice(ot_pool)
            _outfit_label = chosen_ot["label"]
            outfit_tag_ids = _kws_to_ids(
                chosen_ot["tags"],
                ["clothing_outer", "clothing_inner", "character_appearance"],
            )

    # ════ LAYER 3 — Body Addon ══════════════════════════════════════
    # [BUG4 FIX] เพิ่ม nsfw anatomy + female_hips
    body_addon_ids: list[str] = []

    if layers.body:
        if gender in ("female", "futa"):
            # bust
            _bust_w = [1, 2, 3, 3, 2, 2]
            _bust_e = _ba.get("female_bust", {}).get("entries", [])
            if _bust_e:
                _bw = _bust_w[:len(_bust_e)]
                _chosen_bust = random.choices(_bust_e, weights=_bw, k=1)[0]
                body_addon_ids.extend(_kws_to_ids(_chosen_bust["tags"], ["body_details_female", "character_body"]))

            # hips/waist — 50% [BUG4 FIX]
            if random.random() < 0.5:
                _hip_e = _ba.get("female_hips", {}).get("entries", [])
                if _hip_e:
                    _chosen_hip = random.choice(_hip_e)
                    body_addon_ids.extend(_kws_to_ids(_chosen_hip["tags"], ["body_details_female", "character_body"]))

            # body shape — 60%
            if random.random() < 0.6:
                _body_e = _ba.get("female_body", {}).get("entries", [])
                if _body_e:
                    _chosen_body = random.choice(_body_e)
                    body_addon_ids.extend(_kws_to_ids(_chosen_body["tags"], ["body_details_female", "character_body", "character_appearance"]))

            # nsfw female anatomy — 60% [BUG4 FIX]
            if rating == "nsfw" and random.random() < 0.6:
                _nfa_e = _ba.get("nsfw_female_anatomy", {}).get("entries", [])
                if _nfa_e:
                    _chosen_nfa = random.choice(_nfa_e)
                    body_addon_ids.extend(_kws_to_ids(_chosen_nfa["tags"], ["body_details_female", "character_body"]))

        elif gender == "male":
            # male build — 70%
            _male_e = _ba.get("male_build", {}).get("entries", [])
            _male_e_filtered = [e for e in _male_e if "หน้าตาดี" not in e.get("label", "")]
            if _male_e_filtered and random.random() < 0.7:
                _chosen_male = random.choice(_male_e_filtered)
                body_addon_ids.extend(_kws_to_ids(_chosen_male["tags"], ["body_details_male", "character_body"]))

            # male body detail — 50%
            _mbd_e = _ba.get("male_body_detail", {}).get("entries", [])
            if _mbd_e and random.random() < 0.5:
                _chosen_mbd = random.choice(_mbd_e)
                body_addon_ids.extend(_kws_to_ids(_chosen_mbd["tags"], ["body_details_male", "character_body"]))

            # nsfw male anatomy — 60% [BUG4 FIX]
            if rating == "nsfw" and random.random() < 0.6:
                _nma_e = _ba.get("nsfw_male_anatomy", {}).get("entries", [])
                if _nma_e:
                    _chosen_nma = random.choice(_nma_e)
                    body_addon_ids.extend(_kws_to_ids(_chosen_nma["tags"], ["body_details_male", "character_body"]))

        # ── [FACE ADDON] Layer 3b — face_type สำหรับทุก gender ──────────
        _face_e = _ba.get("face_addon", {}).get("entries", [])
        _face_e_gender = [e for e in _face_e if e.get("gender", "all") in (gender, "all")]
        if not _face_e_gender:
            _face_e_gender = _face_e
        if _face_e_gender and random.random() < 0.80:
            _chosen_face = random.choice(_face_e_gender)
            body_addon_ids.extend(_kws_to_ids(
                _chosen_face["tags"],
                ["character_appearance"],
                req_gender=gender,
            ))

    # ════ LAYER 4 — Body State ══════════════════════════════════════
    # [BUG5 FIX] male nsfw body state รองรับแล้ว
    body_state_ids: list[str] = []
    _state_label = ""

    if layers.body_state or layers.force_body_state:
        # ── force mode: user เลือก state ตรงๆ จาก UI ──────────────────
        if layers.force_body_state:
            _forced = layers.force_body_state
            _forced_entry = next(
                (e for e in _bs_all if e.get("label", "") == _forced),
                None,
            )
            if _forced_entry:
                _state_label = _forced_entry["label"]
                _cats = (
                    ["clothing_outer", "clothing_inner", "character_appearance",
                     "body_details_female", "actions_explicit"]
                    if gender in ("female", "futa")
                    else ["clothing_outer", "clothing_inner", "character_appearance", "body_details_male"]
                )
                body_state_ids = _kws_to_ids(_forced_entry["tags"], _cats)

        # ── random mode: สุ่มตาม rating/gender ──────────────────────────
        elif layers.body_state:
            if rating == "nsfw":
                if gender in ("female", "futa"):
                    _nsfw_states = [
                        e for e in _bs_all
                        if e.get("gender", "female") in (gender, "all")
                        and _RATING_RANK.get(e.get("rating", "sfw"), 0) <= _r_rank
                    ]
                    if _nsfw_states:
                        _cs = random.choice(_nsfw_states)
                        _state_label = _cs["label"]
                        body_state_ids = _kws_to_ids(
                            _cs["tags"],
                            ["clothing_outer", "clothing_inner", "character_appearance",
                             "body_details_female", "actions_explicit"],
                        )
                elif gender == "male":
                    _male_nsfw_states = [
                        e for e in _bs_all
                        if e.get("gender") == "male"
                        and _RATING_RANK.get(e.get("rating", "sfw"), 0) <= _r_rank
                    ]
                    if _male_nsfw_states:
                        _cs = random.choice(_male_nsfw_states)
                        _state_label = _cs["label"]
                        body_state_ids = _kws_to_ids(
                            _cs["tags"],
                            ["clothing_outer", "clothing_inner", "character_appearance", "body_details_male"],
                        )

            elif rating == "ecchi" and gender in ("female", "futa"):
                _ecchi_states = [
                    e for e in _bs_all
                    if e.get("rating") == "ecchi"
                    and e.get("gender", "female") in (gender, "all")
                ]
                if _ecchi_states and random.random() < 0.5:
                    _cs = random.choice(_ecchi_states)
                    body_state_ids = _kws_to_ids(
                        _cs["tags"],
                        ["clothing_inner", "clothing_outer", "character_appearance"],
                    )

    # ════ LAYER 5 — Scene Preset ════════════════════════════════════
    # [BUG3+6 FIX] ใช้ _MODE_ACCEPT, return แยกออกมา ไม่ set state
    # [SCENE-PER-CHAR FIX] pick_scene=False → ข้าม Layer 5 ทั้งหมด
    #   ป้องกันปัญหา: 3 chars สุ่ม 3 scenes อิสระ → action pool รวมกัน
    #   → AI เห็น "multiple males, gangbang, threesome" ทั้งที่ user กำหนดแค่ 3 คน
    #   → ภาพออกมามีตัวละครมากกว่าที่กำหนด (3→5+)
    def _filter_scenes(max_rating: str, strict_mode: bool = False) -> list[dict]:
        max_r = _RATING_RANK[max_rating]
        mode_accept = _MODE_ACCEPT[effective_mode]
        # [GROUP-SCENE FIX] เมื่อ strict_mode=True → กรองเฉพาะ scene ที่ match mode จริงๆ
        # ป้องกัน group mode หยิบ couple scene → ได้ 2-person action tokens → AI confused
        # strict: group → only {group, all, any}, couple → only {couple, all, any}
        if strict_mode and effective_mode == "group":
            mode_accept = {"group", "all", "any"}
        elif strict_mode and effective_mode == "couple":
            mode_accept = {"couple", "all", "any"}
        return [
            e for e in _sc_all
            if e.get("mode", "any") in mode_accept
            and _RATING_RANK.get(e.get("rating", "sfw"), 0) <= max_r
        ]

    raw_scene_ids: list[str] = []
    _scene_label  = ""
    chosen_scene: dict | None = None

    if pick_scene and layers.scene:
        if _template_label:
            for _theme_kw, _preferred in _THEME_AFFINITY.items():
                if _theme_kw in _template_label:
                    for sc_entry in _filter_scenes(rating, strict_mode=True):
                        if sc_entry["label"] in _preferred or sc_entry.get("id") in _preferred:
                            chosen_scene = sc_entry
                            break
                    if chosen_scene:
                        break

        if not chosen_scene:
            # [GROUP-SCENE FIX] ลองหา scene ที่ match mode ตรงๆ ก่อน (strict)
            # ถ้าไม่มี → fallback ไป pool ทั้งหมด (non-strict)
            _sc_pool = _filter_scenes(rating, strict_mode=True)
            if not _sc_pool:
                _sc_pool = _filter_scenes(rating, strict_mode=False)
            if _sc_pool:
                chosen_scene = random.choice(_sc_pool)

        if chosen_scene:
            _scene_label  = chosen_scene["label"]
            raw_scene_ids = _kws_to_ids(
                chosen_scene["tags"],
                ["actions_general", "actions_intimate", "actions_explicit",
                 "scene_environment", "fluids_effects",
                 "character_expression"],
            )

    # แยก raw_scene_ids ออกตาม category → route ถูกต้อง
    # scene_act_ids → CharRandomResult.action_ids → sp_shared_action_tags
    # (ไม่ route เข้า char_ids อีกต่อไป ป้องกัน _build_char_prompt กรองทิ้ง)
    scene_env_ids:  list[str] = []  # → sp_scene_tags (environment/background)
    scene_act_ids:  list[str] = []  # → sp_shared_action_tags (position/action)
    scene_expr_ids: list[str] = []  # → c{i}_tags (per-char expression)

    for tid in raw_scene_ids:
        tag = _db.get_tag_by_id(tid)
        if not tag:
            continue
        cat = tag.get("category", "")
        if cat in _SCENE_CATS:
            scene_env_ids.append(tid)
        elif cat in _ACTION_CATS:
            # route action tags จาก scene preset → action pool ที่ถูกต้อง
            # เดิม CHAR-FOCUS v2 drop ทิ้ง → AI ไม่รู้ position → ภาพมั่ว
            scene_act_ids.append(tid)
        else:
            scene_expr_ids.append(tid)

    # ════ LAYER 6 — Expression ══════════════════════════════════════
    expr_ids: list[str] = []
    if layers.expression and _expr_all:
        # [GENDER-EXPR FIX] กรอง expression ที่เป็น female-coded ออกจาก male char
        # ahegao, embarrassed/face-hidden = female convention โดย AI model
        # male char ควรได้: moaning, exhausted, smiling, sweating, defiant เท่านั้น
        _MALE_SKIP_EXPR_KWS = frozenset({
            "ahegao", "rolling eyes", "mind break", "face hidden", "covering face",
            "looking away", "hiding", "tsundere", "embarrassed but cute",
        })
        def _is_male_ok(entry: dict) -> bool:
            tag_str = " ".join(entry.get("tags", [])).lower()
            return not any(kw in tag_str for kw in _MALE_SKIP_EXPR_KWS)

        _base_pool = _expr_all if gender != "male" else [e for e in _expr_all if _is_male_ok(e)]
        if not _base_pool:
            _base_pool = _expr_all  # fallback ถ้า filter จนว่าง

        if rating == "nsfw" and chosen_scene and "nsfw" in chosen_scene.get("rating", ""):
            if gender == "male":
                # male nsfw → moaning, sweating, exhausted (ไม่ใช่ ahegao)
                _pool = [e for e in _base_pool if any(kw in " ".join(e.get("tags", [])).lower()
                         for kw in ("moaning", "mouth open", "blush", "sweating", "panting", "exhaust", "heavy breathing"))]
            else:
                _pool = [e for e in _base_pool if any(kw in " ".join(e.get("tags", [])).lower()
                         for kw in ("ahegao", "moaning", "blush", "rolling eyes", "mouth open"))]
        elif rating == "ecchi":
            _pool = [e for e in _base_pool if any(kw in " ".join(e.get("tags", [])).lower()
                     for kw in ("blush", "smiling", "smile", "embarrassed", "shy"))]
        else:
            _pool = [e for e in _base_pool if any(kw in " ".join(e.get("tags", [])).lower()
                     for kw in ("smiling", "smile", "happy", "blissful", "shy", "blushing"))]
        _chosen_expr = random.choice(_pool) if _pool else random.choice(_base_pool)
        expr_ids = _kws_to_ids(_chosen_expr.get("tags", []), ["character_expression"])

    # ════ LAYER 7 — Nationality (30%) ═══════════════════════════════
    nationality_ids: list[str] = []
    if layers.nationality:
        _nat_entries = [e for e in _ct_all
                        if e.get("section", "") == "🌏 เชื้อชาติ"
                        and e.get("gender", "all") in (gender, "all")]
        if _nat_entries and random.random() < 0.3:
            _chosen_nat = random.choice(_nat_entries)
            nationality_ids = _kws_to_ids(_chosen_nat["tags"], ["character_appearance", "character_hair"])

    # ════ LAYER 8 — Supplemental Actions ════════════════════════════
    # [CHAR-FOCUS v2] ยกเลิก Layer 8 — ไม่สุ่ม action อัตโนมัติแล้ว
    # User เลือก action เองจาก Action domain panel
    # sp_shared_action_tags ใช้ร่วมกันทุก char อยู่แล้ว — เลือกครั้งเดียวพอ
    supplemental_action_ids: list[str] = []

    # ════ CONFLICT GUARD (char_ids เท่านั้น) ════════════════════════
    _CONFLICT_GROUPS = [
        {"standing", "sitting", "lying", "kneeling", "squatting", "prone", "all fours"},
        {"from above", "from below", "from behind", "from side", "straight-on"},
    ]

    def _deconflict(ids: list[str]) -> list[str]:
        # 1. ตรวจสอบก่อนว่าในการสุ่มรอบนี้ มีสถานะ "แก้ผ้า" หรือไม่
        is_nude = False
        for tid in ids:
            tag = _db.get_tag_by_id(tid)
            if tag and any(w in tag.get("prompt", "").lower() for w in {"nude", "naked", "completely nude", "bare body"}):
                is_nude = True
                break

        claimed: dict[int, str] = {}
        out: list[str] = []
        for tid in ids:
            tag = _db.get_tag_by_id(tid)
            if not tag:
                out.append(tid)
                continue
            
            cat = tag.get("category", "")
            pl  = tag.get("prompt", "").lower()

            # 2. กฎเหล็ก: ถ้าแก้ผ้า ห้ามมีเสื้อผ้า!
            if is_nude:
                # ถ้าเป็นแท็กหมวดเสื้อผ้า ตัดทิ้งทันที
                if cat in ("clothing_outer", "clothing_inner"):
                    continue
                # ถ้าหลุดมาจากหมวดอื่น แต่มีคำพวกนี้ ตัดทิ้งเช่นกัน
                if any(kw in pl for kw in {"suit", "dress", "shirt", "skirt", "jacket", "coat", "pants", "tie", "uniform", "armor", "bikini", "lingerie", "bra", "panties"}):
                    continue
            else:
                # ถ้าไม่ได้แก้ผ้า แต่มีทั้งชุดชั้นในและชุดว่ายน้ำ ให้เลือกแค่อย่างเดียว
                if any(kw in pl for kw in {"underwear", "bra", "panties", "lingerie", "bikini", "swimsuit"}):
                    if "innerwear" in claimed and claimed["innerwear"] != tid:
                        continue
                    claimed["innerwear"] = tid

            # 3. ตรวจสอบท่าทางและมุมกล้อง (ห้ามยืนพร้อมนั่ง ห้ามมองบนพร้อมมองล่าง)
            blocked = False
            for gi, grp in enumerate(_CONFLICT_GROUPS):
                if any(kw in pl for kw in grp):
                    if gi in claimed and claimed[gi] != tid:
                        blocked = True; break
                    else:
                        claimed[gi] = tid
            
            if not blocked:
                out.append(tid)
                
        return out

    # ════ MERGE ═════════════════════════════════════════════════════
    # char_ids = per-char appearance/expression only
    raw_char = (
        ct_tag_ids
        + body_addon_ids
        + body_state_ids
        + outfit_tag_ids
        + scene_expr_ids
        + expr_ids
        + nationality_ids
    )
    seen_c: set[str] = set()
    deduped_char: list[str] = []
    for tid in raw_char:
        if tid not in seen_c:
            seen_c.add(tid)
            deduped_char.append(tid)
    char_ids_final = _deconflict(deduped_char)

    # [CLIP-OVERFLOW FIX] cap จำนวน tags ต่อ char ตาม CLIP 77-token budget
    # archetype layers 1-8 อาจสร้าง ~25+ tags/char → 3 chars = ~190 tokens → overflow 77 hard limit
    # → action/interaction tokens (ท้ายสุด) ถูกตัดออกทั้งหมด → AI ไม่รู้ว่าต้องทำอะไร
    # Budget: 77 - prefix(12) - interaction(8) = 57 available → group(3): 19/char → ~9 tags
    _CHAR_TAG_CAP: dict[str, int] = {
        "solo":   999,  # solo ไม่จำกัด
        "couple": 13,   # 28 tok/char → anchor(2) + 13 tags × avg 2 subtok = 28 ✓
        "group":  9,    # 19 tok/char → anchor(2) + 9 tags × avg 2 subtok = 20 ✓
    }
    _cap = _CHAR_TAG_CAP.get(effective_mode, 999)
    if len(char_ids_final) > _cap:
        # คัดเอาเฉพาะ tags ที่สำคัญที่สุด: ให้ priority ตาม category
        _PRIORITY_ORDER = [
            "character_appearance", "character_hair", "body_details_female",
            "body_details_male", "body_details_futa", "clothing_outer",
            "character_body", "character_expression", "clothing_inner",
            "body_state", "special_art",
        ]
        _db_inst_cap = get_master_db()
        _buckets: dict[str, list[str]] = {cat: [] for cat in _PRIORITY_ORDER}
        _buckets["other"] = []
        for tid in char_ids_final:
            _t = _db_inst_cap.get_tag_by_id(tid)
            cat = _t.get("category", "other") if _t else "other"
            if cat in _buckets:
                _buckets[cat].append(tid)
            else:
                _buckets["other"].append(tid)
        _capped: list[str] = []
        for _pcat in _PRIORITY_ORDER + ["other"]:
            for tid in _buckets.get(_pcat, []):
                if len(_capped) >= _cap:
                    break
                _capped.append(tid)
            if len(_capped) >= _cap:
                break
        char_ids_final = _capped

    if not char_ids_final:
        char_ids_final = _smart_random_tags(ci_idx, effective_mode, exclude_ids=exclude_ids)

    # ผ่าน validation pipeline เหมือนกับ _smart_random_tags
    # เดิม: _random_archetype_char ไม่ผ่าน _validate_and_fix_tags เลย
    #       → conflict/style guard ทำงานเฉพาะ fallback path (_smart_random_tags)
    #       → layer 1-8 output ไม่ผ่าน guard → anatomy/style conflicts รอด
    char_ids_final = _validate_and_fix_tags(
        char_ids_final,
        gender=gender,
        rating=rating,
        effective_mode=effective_mode,
        db=_db,
    )

    # [CHAR-FOCUS v2] action_ids_final = [] เสมอ
    # ไม่สุ่ม action อัตโนมัติ — user เลือกเองใน Action panel
    # sp_shared_action_tags จะ preserve ค่าที่ user ตั้งเอาไว้ (ไม่ถูก overwrite)
    action_ids_final: list[str] = []

    _parts = [p for p in [_template_label, _outfit_label, _scene_label] if p]
    _toast = " + ".join(_parts) if _parts else "Random"
    st.toast(
        f"🎭 {_toast}  ({len(char_ids_final)} char / {len(action_ids_final)} action / {len(scene_env_ids)} scene)",
        icon="✨",
    )

    return CharRandomResult(
        char_ids    = char_ids_final,
        scene_ids   = scene_env_ids,
        # รวม scene_act_ids เข้า action pool
        # scene_act_ids มี position/sex act tags จาก scene preset ที่เลือก
        # action_ids_final = [] เสมอ (Layer 8 deprecated) แต่ scene_act_ids มีค่า
        action_ids  = scene_act_ids,
        toast_label = _toast,
    )


# ── auto expand subcategories ─────────────────────────────────────────

def _auto_expand_subs(ci_idx: int) -> None:
    cur_ids = set(_tags(ci_idx))
    if not cur_ids:
        return
    cat    = st.session_state.get(f"c{ci_idx}_category", "character_appearance")
    open_s = _open_subs(ci_idx)
    for sub in get_master_db().get_subcategories(cat):
        if any(
            t["id"] in cur_ids
            for t in get_master_db().get_tags(
                category=cat, subcategory=sub["name"], include_deprecated=False
            )
        ):
            open_s.add(sub["name"])
    st.session_state[f"c{ci_idx}_open_sub"] = open_s


# ══════════════════════════════════════════════════════════════════════
# 🔍 ARCHETYPE CONFLICT DETECTOR
# ══════════════════════════════════════════════════════════════════════

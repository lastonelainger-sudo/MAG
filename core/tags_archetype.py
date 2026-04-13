# ─────────────────────────────────────────────────────────────────────
# Tags Studio — Archetype conflict detection, apply, preset save/load
# Extracted from pages/01_Tags.py
# ─────────────────────────────────────────────────────────────────────
from __future__ import annotations
import streamlit as st
from core.master_db import get_master_db
from core.tags_const import CHARACTER_ARCHETYPES, MAX_CHARS



def _tags(i: int) -> list:
    return list(st.session_state.get(f"c{i}_tags", []))


def _set_tags(i: int, ids: list) -> None:
    st.session_state[f"c{i}_tags"] = ids


# ══════════════════════════════════════════════════════════════════════
# 🔍 ARCHETYPE CONFLICT DETECTOR
# กำหนด "กลุ่มที่ขัดกัน" — เลือกได้แค่อันเดียวต่อกลุ่ม
# ══════════════════════════════════════════════════════════════════════
_CONFLICT_GROUPS: list[tuple[str, set]] = [
    # ── ท่าพื้นฐาน — เลือกได้ทีละท่า ────────────────────────────────
    ("🛏️ ท่า (Position)", {
        "🔞🐕 Doggystyle", "🔞💕 Missionary", "🔞🤠 Cowgirl",
        "🔞🔄 Reverse Cowgirl", "🔞🛏️ Mating Press", "🔞🏄 Prone Bone",
        "🔞🤸 Pile Driver", "🔞🦵 ขาพาดบ่า", "🔞💫 ยืนเย็ด",
        "🔞🪑 นั่งทับ", "🔞🪑 นั่งกอดเย็ด", "🔞🛋️ โซฟา", "🔞🧘 Lotus",
        "🔞💤 Somnophilia", "🔞🧱 Glory Hole",
    }),
    # ── Oral / Manual ─────────────────────────────────────────────────
    ("👄 Oral/Manual", {
        "🔞👄 Oral (ผู้หญิง→ผู้ชาย)", "🔞👅 Oral (ผู้ชาย→ผู้หญิง)",
        "🔞🫦 69", "🔞✋ Handjob", "🔞🥥 Paizuri",
    }),
    # ── ขั้นสูง / กลุ่ม ──────────────────────────────────────────────
    ("🎯 ขั้นสูง/กลุ่ม", {
        "🔞🍑 Anal", "🔞🎯 Double Penetration",
        "🔞🍴 Spitroast", "🔞👥 Gangbang", "🔞🔁 หมุนเวียน",
        "🔞🐙 Tentacle",
    }),
    # ── สถานที่ ───────────────────────────────────────────────────────
    ("📍 สถานที่ (Location)", {
        "🔞🚿 ห้องน้ำ", "🔞🏊 สระน้ำ", "🔞🚗 ในรถ",
        "🔞🌲 กลางป่า", "🔞🌙 กลางคืน", "🔞🏫 ห้องเรียน",
        "🔞💼 ออฟฟิศ", "🔞🏥 คลินิก", "🔞🍺 บาร์", "🔞🌃 ผับ",
        "🔞🪞 หน้ากระจก", "🔞🪟 หน้าต่าง", "🔞🏖️ ชายหาด", "🔞🌄 บนดาดฟ้า",
    }),
    # ── สไตล์/บรรยากาศ ───────────────────────────────────────────────
    ("✨ สไตล์ (Mood)", {
        "🔞⚡ รุนแรง", "🔞🕯️ โรแมนติก", "🔞🍯 หวานๆ",
        "🔞💋 จูบลึก", "🔞👁️ ตาต่อตา",
    }),
    # ── Bondage / Power Dynamic ───────────────────────────────────────
    ("⛓️ Power Dynamic", {
        "🔞⛓️ BDSM", "🔞👑 Femdom", "🔞🪢 Bondage มือ",
        "🔞🔗 Shibari", "🔞🧲 Vacuum / Latex",
    }),
    # ── ชุดหลัก (Outfit) — 1 ชุดต่อตัวละคร ──────────────────────────
    ("👗 ชุดหลัก (Outfit)", {
        # SFW อาชีพ/บทบาท
        "👩‍🎓 นักเรียน", "👩‍⚕️ พยาบาล", "👩‍💼 สาวออฟฟิศ",
        "🎓 อาจารย์สาว", "🏥 หมอสาว", "👮 ตำรวจหญิง", "🧹 เมดสาว",
        "🍳 แม่บ้าน", "🎤 ไอดอล", "🎥 ยูทูบเบอร์", "🎮 เกมเมอร์สาว",
        "🎻 นักดนตรี", "🎨 ศิลปิน", "📸 ช่างภาพ", "✈️ แอร์โฮสเตส",
        "🏋️ นักกีฬา", "🥋 นักสู้หญิง", "🧖 สาวสปา", "🛍️ สาวห้าง",
        # SFW ชุด/สไตล์
        "👸 เจ้าหญิง", "👯 บันนี่เกิร์ล", "🤸 เชียร์ลีดเดอร์",
        "👙 ชุดว่ายน้ำ", "👘 กิโมโน", "👗 ชุดราตรี", "👱 สาวแกล",
        "🕴️ สาวสูท", "🩱 สาวโกธิค", "🌸 ชุดยูกาตะ",
        # SFW แฟนตาซี
        "⛩️ มิโกะ", "⛪ แม่ชี",
        # SFW แอ็คชั่น
        "⚔️ นักรบสาว", "🥷 นินจาสาว", "🚀 สาวไซไฟ",
        "🏴‍☠️ โจรสลัดสาว", "🥷 นินจาชาย", "🏴‍☠️ โจรสลัดชาย",
        # SFW ชายอาชีพ
        "👔 ชายสูท", "🧑‍💼 ชายออฟฟิศ", "🎤 ชายไอดอล",
        "👑 เจ้าชาย", "🧙‍♂️ พ่อมด",
        # Ecchi
        "🟡👙 Bikini เซ็กซี่", "🟡🩱 ชุดว่ายน้ำรัดรูป",
        "🟡🎀 ชุดชั้นในน่ารัก", "🟡🩴 ชุดนอนสั้น",
        "🟡🧣 เสื้อโอเวอร์ไซส์", "🟡🛁 หลังอาบน้ำ",
        "🟡🌸 ยูกาตะเปิด", "🟡👗 ชุดสั้นรัดรูป", "🟡🎭 แฟนซีเซ็กซี่",
    }),
    # ── สายพันธุ์ — 1 race ต่อตัว ────────────────────────────────────
    ("🧬 สายพันธุ์ (Race)", {
        # SFW สัตว์/Kemonomimi
        "🧙‍♀️ แม่มด", "🧝‍♀️ เอลฟ์", "🧚 นางฟ้า", "🧜 นางเงือก",
        "🐺 สาวหมาป่า", "🐱 สาวแมว", "🦊 สาวจิ้งจอก",
        "🐰 สาวกระต่าย", "🦅 สาวนก", "🐾 สาวสุนัข",
        # 18+ Demon/Fantasy
        "🔞😈 ซัคคิวบัส", "🔞🧛 แวมไพร์", "🔞👹 ยักษ์โอนิ",
        "🔞🌑 ปีศาจมืด", "🔞🧝 เอลฟ์มืด", "🔞🌸 โยไก",
        "🔞🦋 ภูตสวรรค์", "🔞🔱 เทพธิดาสงคราม", "🔞🧊 แม่มดน้ำแข็ง",
        "🔞🔥 เทพเพลิง", "🔞⚡ เทพสายฟ้า", "🔞🌙 ราชินีแห่งคืน",
        # 18+ มอนสเตอร์
        "🔞🧟 ซอมบี้สาว", "🔞🦠 สไลม์สาว", "🔞🐍 ลาเมีย",
        "🔞🐴 เซนทอร์", "🔞🕷️ แมงมุมสาว", "🔞👻 ผีสาว",
        "🔞🤖 แอนดรอยด์", "🔞🐲 มังกรสาว", "🔞🌊 มอนสเตอร์ทะเล",
        "🔞🪲 แมลงสาว", "🔞🐺 หมาป่า 18+", "🔞🌿 เอลฟ์ป่า 18+",
        "🔞🍄 สาวเห็ดรา",
        # ชาย 18+
        "🔞😈 ปีศาจชาย", "🔞🧛‍♂️ แวมไพร์ชาย",
        "🔞🐺 หมาป่าชาย", "🔞🤖 แอนดรอยด์ชาย",
    }),
    # ── สภาพร่างกายพิเศษ ─────────────────────────────────────────────
    ("🩺 สภาพร่างกาย", {
        "🔞🤰 ตั้งครรภ์", "🔞🍆 Futanari",
        "🔞🌡️ ไข้", "🔞🩸 มีเลือด",
    }),
    # ── จังหวะ ────────────────────────────────────────────────────────
    ("⚡ จังหวะ (Pace)", {
        "🔞⚡ รุนแรง", "🔞🕯️ โรแมนติก",
    }),
    # ── Gender Dynamic ────────────────────────────────────────────────
    ("🏳️‍🌈 Gender Dynamic", {
        "🔞🌈 GL (ยูริ)", "🔞👨 BL (ยาโออิ)", "🔞👑 Femdom",
    }),
]


def _detect_arch_conflicts(new_arch: str, existing_archs: list[str]) -> list[tuple[str, str]]:
    """
    Returns list of (conflict_group_label, conflicting_existing_arch)
    for each group where new_arch conflicts with something already in existing_archs.
    """
    conflicts: list[tuple[str, str]] = []
    for group_label, group_set in _CONFLICT_GROUPS:
        if new_arch not in group_set:
            continue
        for ea in existing_archs:
            if ea in group_set and ea != new_arch:
                conflicts.append((group_label, ea))
                break  # one conflict per group is enough
    return conflicts

def _apply_archetype(ci_idx: int, archetype_name: str, merge: bool = False):
    if archetype_name not in CHARACTER_ARCHETYPES: return
    if not merge:
        _set_tags(ci_idx, [])
    target = CHARACTER_ARCHETYPES[archetype_name]
    if not target:
        st.toast(f"🧹 ล้างตัวละคร {ci_idx+1}", icon="🧹"); _sync(); return

    # Gender Guard: ค้นหา body_details เฉพาะ category ที่ตรงกับ gender ของ char นี้
    # ป้องกัน archetype สับ tag ข้ามเพศ เช่น male archetype ดึง breasts มาจาก body_details_female
    _char_gender = st.session_state.get(f"c{ci_idx}_gender", "all")
    _GENDER_BODY_MAP = {"female": "body_details_female", "male": "body_details_male", "futa": "body_details_futa"}
    _allowed_body_cats: list[str]
    if _char_gender in _GENDER_BODY_MAP:
        _allowed_body_cats = [_GENDER_BODY_MAP[_char_gender]]
    else:
        # "all" / "other" → ไม่กรอง ให้ค้นทุก body_details
        _allowed_body_cats = ["body_details_female", "body_details_male", "body_details_futa"]

    search_cats = [
        "character_appearance", "clothing_outer", "clothing_inner",
        "special_monster", "special_art",
        "actions_explicit", "actions_general", "actions_intimate",
        "fluids_effects",
    ] + _allowed_body_cats


    # แยก pool เป็น 2 tier: tier1 = cats ที่เหมาะ, tier2 = ที่เหลือ
    # เวลา match จะหา tier1 ก่อนเสมอ → ป้องกัน cross-category pollution
    _BODY_STATE_CATS  = {"actions_general", "body_details_female", "body_details_male", "body_details_futa"}
    _EXPLICIT_CATS    = {"actions_explicit", "fluids_effects", "special_monster"}
    _APPEARANCE_CATS  = {"character_appearance", "clothing_outer", "clothing_inner", "actions_intimate", "special_art"}

    pool_by_cat: dict[str, list] = {}
    for cat in search_cats:
        pool_by_cat[cat] = []
        for sub in get_master_db().get_subcategories(cat):
            pool_by_cat[cat].extend(get_master_db().get_tags(category=cat, subcategory=sub["name"], include_deprecated=False))

    # กำหนด priority order ตาม prefix ของ archetype name
    _arch_prefix = archetype_name[:2]
    if _arch_prefix == "🩺":
        # สภาพร่างกาย → ค้นใน body_state cats ก่อน
        tier1_cats = list(_BODY_STATE_CATS)
        tier2_cats = list(_APPEARANCE_CATS) + list(_EXPLICIT_CATS)
    elif _arch_prefix == "🔞":
        # explicit content → ค้นใน explicit cats ก่อน
        tier1_cats = list(_EXPLICIT_CATS) + list(_APPEARANCE_CATS)
        tier2_cats = list(_BODY_STATE_CATS)
    else:
        # appearance/clothing → ค้นใน appearance cats ก่อน
        tier1_cats = list(_APPEARANCE_CATS)
        tier2_cats = list(_EXPLICIT_CATS) + list(_BODY_STATE_CATS)

    def _find_in_pool(kl: str, cats: list) -> str | None:
        """ค้นหา tag ใน categories ที่กำหนด คืน tag id หรือ None เพิ่ม 2 tier:
        - Tier A: exact phrase match (แม่นที่สุด)
        - Tier B: คำ kl ปรากฏอยู่ใน prompt ของ tag เป็น word/token
        → ป้องกัน false positive เช่น "shirt" match "pulling shirt"
        """
        # Tier A: exact / leading / trailing match (เดิม)
        _tier_a_match = None
        _tier_b_match = None  # fallback: kl เป็น main keyword ของ prompt
        for cat in cats:
            for tag in pool_by_cat.get(cat, []):
                tp = tag.get("prompt", "").lower()
                if kl == tp or tp.startswith(f"{kl},") or f", {kl}" in tp or f",{kl}" in tp:
                    return tag["id"]  # exact match → คืนทันที
                # Tier B: keyword เป็น token แรกของ prompt (most specific tag)
                if _tier_b_match is None:
                    first_token = tp.split(",")[0].strip()
                    if first_token == kl or first_token.startswith(kl + " ") or kl in first_token:
                        _tier_b_match = tag["id"]
        return _tier_b_match  # คืน fallback ถ้า exact ไม่เจอ

    found = []
    for kw in target:
        kl = kw.lower()
        # ค้น tier1 ก่อน → ถ้าไม่เจอค่อยไป tier2
        tid = _find_in_pool(kl, tier1_cats) or _find_in_pool(kl, tier2_cats)
        if tid and tid not in found:
            found.append(tid)

    if found:
        if merge:
            existing = _tags(ci_idx)
            merged = existing + [tid for tid in found if tid not in existing]
            _set_tags(ci_idx, merged)
        else:
            _set_tags(ci_idx, found)
        _auto_expand_subs(ci_idx); _sync()
        mode_label = "➕ รวมสูตร" if merge else "✨ แทนที่"
        st.toast(f"{mode_label} '{archetype_name}' — {len(found)} tags", icon="✅")
    else:
        st.toast("⚠️ ไม่พบ Tag ที่ตรงในฐานข้อมูล", icon="❌")


def _lookup_archetype_ids(ci_idx: int, arch_name: str) -> list[str]:
    """
    [NEW v2.0] แปลง archetype name → list[tag_id] โดยไม่มี side effects
    Reuse lookup logic จาก _apply_archetype แต่ return IDs เท่านั้น
    ไม่เรียก _set_tags, _sync, หรือ st.toast
    """
    target = CHARACTER_ARCHETYPES.get(arch_name)
    if not target:
        return []

    _char_gender = st.session_state.get(f"c{ci_idx}_gender", "all")
    _GENDER_BODY_MAP = {
        "female": "body_details_female",
        "male":   "body_details_male",
        "futa":   "body_details_futa",
    }
    _allowed_body_cats: list[str] = (
        [_GENDER_BODY_MAP[_char_gender]]
        if _char_gender in _GENDER_BODY_MAP
        else ["body_details_female", "body_details_male", "body_details_futa"]
    )

    search_cats = [
        "character_appearance", "clothing_outer", "clothing_inner",
        "special_monster", "special_art",
        "actions_explicit", "actions_general", "actions_intimate",
        "fluids_effects",
    ] + _allowed_body_cats

    pool_by_cat: dict[str, list] = {}
    for cat in search_cats:
        pool_by_cat[cat] = []
        for sub in get_master_db().get_subcategories(cat):
            pool_by_cat[cat].extend(
                get_master_db().get_tags(category=cat, subcategory=sub["name"], include_deprecated=False)
            )

    _BODY_STATE_CATS  = {"actions_general", "body_details_female",
                         "body_details_male", "body_details_futa"}
    _EXPLICIT_CATS    = {"actions_explicit", "fluids_effects", "special_monster"}
    _APPEAR_CATS      = {"character_appearance", "clothing_outer", "clothing_inner",
                         "actions_intimate", "special_art"}

    _arch_prefix = arch_name[:2]
    if _arch_prefix == "🩺":
        tier1_cats = list(_BODY_STATE_CATS)
        tier2_cats = list(_APPEAR_CATS) + list(_EXPLICIT_CATS)
    elif _arch_prefix == "🔞":
        tier1_cats = list(_EXPLICIT_CATS) + list(_APPEAR_CATS)
        tier2_cats = list(_BODY_STATE_CATS)
    else:
        tier1_cats = list(_APPEAR_CATS)
        tier2_cats = list(_EXPLICIT_CATS) + list(_BODY_STATE_CATS)

    import re as _re_arch

    def _word_boundary_match(kl: str, text: str) -> bool:
        """เช็คว่า kl match กับ text แบบ word-boundary (ไม่ match partial เช่น 'skirt' ≠ 'miniskirt')"""
        # Exact full string match
        if kl == text: return True
        # kl เป็น first token (ก่อน comma แรก)
        first_tok = text.split(",")[0].strip()
        if first_tok == kl: return True
        # kl ตรงกับ phrase ที่ bounded by non-alpha หรือจุดเริ่มต้น/จุดสิ้นสุด
        pattern = r'(?:^|(?<=[ ,]))' + _re_arch.escape(kl) + r'(?=$|[ ,])'
        return bool(_re_arch.search(pattern, text))

    def _find(kl: str, cats: list) -> str | None:
        _tb: str | None = None  # tier B fallback (first_token prefix)
        _tc: str | None = None  # tier C fallback (word-boundary in full text)
        for cat in cats:
            for tag in pool_by_cat.get(cat, []):
                tp = tag.get("prompt", "").lower()
                # Tier A: exact full-string or comma-separated exact phrase
                if kl == tp or tp.startswith(f"{kl},") or f", {kl}" in tp or f",{kl}" in tp:
                    return tag["id"]
                first_tok = tp.split(",")[0].strip()
                if _tb is None and first_tok == kl:
                    _tb = tag["id"]  # Tier B: exact first-token match
                if _tc is None and _word_boundary_match(kl, tp):
                    _tc = tag["id"]  # Tier C: word-boundary match (better than substring)
        return _tb or _tc

    found: list[str] = []
    for kw in target:
        kl = kw.lower().strip()
        if not kl:
            continue
        tid = _find(kl, tier1_cats) or _find(kl, tier2_cats)
        if tid and tid not in found:
            found.append(tid)
    return found

def _save_preset(name: str):
    _nc = st.session_state.sp_num_chars
    # บันทึก tags + gender/rating/mode ของทุก char เพื่อ restore ได้ครบถ้วน
    char_data = []
    for i in range(_nc):
        char_data.append({
            "tags":   _tags(i),
            "gender": st.session_state.get(f"c{i}_gender", "female"),
            "rating": st.session_state.get(f"c{i}_rating", "sfw"),
            "mode":   st.session_state.get(f"c{i}_mode",   "solo"),
            "mode_manual": st.session_state.get(f"c{i}_mode_manual", False),
        })
    p = {
        "name":    name,
        "quality": st.session_state.sp_quality,
        "extra":   st.session_state.sp_extra,
        "neg":     st.session_state.sp_neg,
        "chars":   [_tags(i) for i in range(_nc)],   # backward compat list
        "char_data": char_data,                        # new: full char context
        "scene":   list(st.session_state.sp_scene_tags),
    }
    ps = [x for x in st.session_state.sp_presets if x["name"] != name]
    ps.insert(0, p); st.session_state.sp_presets = ps[:20]

def _load_preset(preset: dict):
    char_data = preset.get("char_data", [])
    chars     = preset.get("chars", [])

    # กำหนดจำนวน char จาก char_data (ใหม่) หรือ chars (เก่า)
    num = max(len(char_data), len(chars))
    if num > 1:
        st.session_state.sp_num_chars = min(num, MAX_CHARS)
        st.session_state["_prompt_is_break"] = False  # [GAP2 FIX] บังคับ rebuild prompt ตาม char ใหม่

    for i, cd in enumerate(char_data):
        if i >= MAX_CHARS: break
        _set_tags(i, cd.get("tags", []))
        st.session_state[f"c{i}_gender"] = cd.get("gender", "female")
        st.session_state[f"c{i}_rating"] = cd.get("rating", "sfw")
        st.session_state[f"c{i}_mode"]   = cd.get("mode",   "solo")
        st.session_state[f"c{i}_mode_manual"] = cd.get("mode_manual", False)

    # fallback: ถ้าเป็น preset เก่าที่ไม่มี char_data
    if not char_data:
        for i, ctags in enumerate(chars):
            if i < MAX_CHARS: _set_tags(i, ctags)

    for k in ["quality","extra","neg"]:
        if k in preset: st.session_state[f"sp_{k}"] = preset[k]
    st.session_state.sp_scene_tags = preset.get("scene",[])

# ══════════════════════════════════════════════════════════════════════
privacy = st.session_state.get("sp_privacy_mode", False)
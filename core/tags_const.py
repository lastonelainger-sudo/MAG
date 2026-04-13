# 📅 v3.0 — data-driven: แก้ tags/presets แค่ที่ JSON ไม่ต้อง touch Python code
#
# โครงสร้างใหม่:
#   data/system/tags_const_data.json  ← data ทั้งหมด (แก้ได้โดยไม่ restart)
#   core/tags_const.py                ← loader + logic functions (ไฟล์นี้)

from __future__ import annotations

import json
import os as _os
import random as _random
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# ── General Config ────────────────────────────────────────────────────
MAX_CHARS = 3  # group mode รองรับสูงสุด 3 ตัวละคร

# ── Data file loader ──────────────────────────────────────────────────

def _load_tags_const_data() -> dict:
    """โหลด tags_const_data.json — ค้นหาจาก data/system/ ก่อน fallback ไป data/"""
    _base = Path(__file__).parents[1]
    _candidates = [
        _base / "data" / "system" / "tags_const_data.json",
        _base / "data" / "tags_const_data.json",
        Path(_os.getcwd()) / "data" / "system" / "tags_const_data.json",
    ]
    for path in _candidates:
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                logger.info(f"[tags_const] ✅ โหลด data จาก {path.name}")
                return data
            except Exception as e:
                logger.error(f"[tags_const] ❌ โหลดไม่ได้ {path}: {e}")
    logger.error("[tags_const] ❌ ไม่พบ tags_const_data.json — ใช้ empty defaults")
    return {}


_DATA = _load_tags_const_data()


# ── Archetype Presets Loader (ไม่เปลี่ยน — โหลดจาก archetype_presets.json) ──

def _load_archetype_presets() -> dict:
    """โหลด 3-tier archetype presets จาก JSON — ค้นหาจากหลาย path"""
    _base = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
    _candidates = [
        _os.path.join(_base, "data", "system", "archetype_presets.json"),
        _os.path.join(_base, "data", "assets", "archetype_presets.json"),
        _os.path.join(_base, "data", "archetype_presets.json"),
        _os.path.join(_os.getcwd(), "data", "system", "archetype_presets.json"),
        _os.path.join(_os.getcwd(), "data", "archetype_presets.json"),
    ]
    for _p in _candidates:
        _p = _os.path.normpath(_p)
        if _os.path.exists(_p):
            try:
                _data = open(_p, encoding="utf-8").read()
                if not _data.strip():
                    logger.warning(f"[tags_const] ⚠️  ไฟล์ว่าง: {_p}")
                    continue
                _parsed = json.loads(_data)
                _n_chars = len(_parsed.get("character_templates", {}).get("entries", []))
                _n_scene = len(_parsed.get("scene_presets", {}).get("entries", []))
                logger.info(f"[tags_const] ✅ Archetypes: {_n_chars} บทบาท, {_n_scene} ฉาก — {_p}")
                return _parsed
            except Exception as _e:
                logger.error(f"[tags_const] ❌ โหลดผิดพลาด ({_p}): {_e}")
    logger.error("[tags_const] ❌ ไม่พบ archetype_presets.json ใน path ใดเลย")
    return {"character_templates": {"entries": []}, "scene_presets": {"entries": []}, "body_addons": {}}


ARCHETYPE_PRESETS: dict = _load_archetype_presets()


def _build_compat_archetypes() -> dict:
    """Backward compat: สร้าง CHARACTER_ARCHETYPES format เดิมจาก ARCHETYPE_PRESETS"""
    result: dict = {"✨ --- ล้างค่า (Clear) ---": []}
    _seen: set = set()
    for entry in ARCHETYPE_PRESETS.get("character_templates", {}).get("entries", []):
        sec = entry.get("section", "")
        if sec and sec not in _seen:
            result[f"--- {sec} ---"] = None
            _seen.add(sec)
        result[entry["label"]] = entry["tags"]
    _seen.clear()
    for entry in ARCHETYPE_PRESETS.get("scene_presets", {}).get("entries", []):
        sec = entry.get("section", "")
        if sec and sec not in _seen:
            result[f"--- {sec} ---"] = None
            _seen.add(sec)
        result[entry["label"]] = entry["tags"]
    return result


CHARACTER_ARCHETYPES: dict = _build_compat_archetypes()


# ── Data-driven constants (โหลดจาก JSON) ────────────────────────────
# แก้ค่าได้ที่ data/system/tags_const_data.json โดยไม่ต้อง touch ไฟล์นี้

QUALITY_PRESETS:        dict[str, str]       = _DATA.get("QUALITY_PRESETS", {})
CAMERA_PRESETS:         dict[str, str]       = _DATA.get("CAMERA_PRESETS", {})
ANGLE_DEFAULT_FRAMING:  dict[str, str]       = _DATA.get("ANGLE_DEFAULT_FRAMING", {})
FRAMING_PRESETS:        set[str]             = set(_DATA.get("FRAMING_PRESETS", []))
RATING_POOL:            dict[str, list]      = _DATA.get("RATING_POOL", {})
MODE_TAGS:              dict[str, str]       = _DATA.get("MODE_TAGS", {})
DOMAIN_MAP:             dict[str, list[str]] = _DATA.get("DOMAIN_MAP", {})
CAT_TH:                 dict[str, str]       = _DATA.get("CAT_TH", {})
NEG_PRESETS:            dict[str, str]       = _DATA.get("NEG_PRESETS", {})
GENDER_NEG_ADDONS:      dict[str, str]       = _DATA.get("GENDER_NEG_ADDONS", {})
MODE_NEG_ADDONS:        dict[str, str]       = _DATA.get("MODE_NEG_ADDONS", {})
MODE_UI_META:           dict[str, dict]      = _DATA.get("MODE_UI_META", {})
DOMAIN_LABELS_BY_MODE:  dict[str, dict]      = _DATA.get("DOMAIN_LABELS_BY_MODE", {})

# MODE_BASE_TAGS: JSON เก็บเป็น "solo:female" → แปลงกลับเป็น tuple keys
MODE_BASE_TAGS: dict[tuple, str] = {
    tuple(k.split(":", 1)): v                       # type: ignore[misc]
    for k, v in _DATA.get("MODE_BASE_TAGS", {}).items()
}

# ── Backward compat alias ─────────────────────────────────────────────
from core.tags_page_config import SUBCAT_TH, SUBCAT_RATING, UI_HIDDEN_SUBCATS  # noqa: E402


# ── Logic functions (ต้องอยู่ Python) ────────────────────────────────

def get_mode_base_tags(mode: str, gender: str) -> str:
    """คืน base tags ที่ถูกต้องตาม mode + gender สำหรับใส่ใน prompt"""
    key = (mode.lower(), gender.lower())
    val = MODE_BASE_TAGS.get(key)
    if val is not None:
        return val
    mode_l = mode.lower()
    if mode_l == "solo":
        return _random.choice(["1girl, solo", "1boy, solo"])
    elif mode_l == "couple":
        return "1boy, 1girl, hetero couple"
    elif mode_l == "group":
        return _random.choice([
            "1boy, multiple girls, group sex",
            "multiple boys, 1girl, gangbang",
            "multiple boys and girls, orgy"
        ])
    return _random.choice(["1girl, solo", "1boy, solo"])


# ── Category routing frozensets (ต้องอยู่ Python — ใช้ใน query logic) ──

SCENE_CATS: frozenset[str] = frozenset({
    "scene_environment",
})

ACTION_CATS: frozenset[str] = frozenset({
    "actions_explicit",
    "actions_general",
    "actions_intimate",
    "fluids_effects",
})

CHAR_CATS: frozenset[str] = frozenset({
    "character_appearance",
    "character_body",
    "character_expression",
    "character_hair",
    "clothing_inner",
    "clothing_outer",
    "body_details_female",
    "body_details_futa",
    "body_details_male",
    "special_art",
    "special_monster",
})

NEVER_PROMOTE_CATS: frozenset[str] = frozenset({
    "body_details_female",
    "body_details_futa",
    "body_details_male",
    "character_body",
    "character_expression",
    "character_hair",
    "clothing_inner",
    "clothing_outer",
    "fluids_effects",
    "actions_explicit",
    "actions_general",
    "actions_intimate",
    "special_art",
    "special_monster",
})

# ── MODE_SUBCAT_SHOW (derive จาก DB อัตโนมัติ) ───────────────────────
from core.tags_page_config import build_mode_subcat_show as _build_mscs
MODE_SUBCAT_SHOW: dict[str, set] = _build_mscs()

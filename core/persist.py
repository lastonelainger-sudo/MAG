# ─────────────────────────────────────────────────────────────────────
# State persistence — โหลด/บันทึก session_state ↔ JSON files
#
# ไฟล์ที่ใช้:
#   user_settings.json  — generation params (seed, steps, model ฯลฯ)
#   tags_studio_state.json — tags selection + quality/camera/neg state
# ─────────────────────────────────────────────────────────────────────
from __future__ import annotations
import json
from pathlib import Path
import streamlit as st
from core.logger import logger   # เพิ่ม logger — ไม่มีเลยมาก่อน


# ── paths ─────────────────────────────────────────────────────────────

_ROOT = Path(__file__).parents[1]
_WORKSPACE = Path.home() / "Documents" / "AI_Studio_Workspace"
_SETTINGS_FILE  = _WORKSPACE / "user_settings.json"
_TAGS_FILE      = _WORKSPACE / "tags_studio_state.json"

# ── Public path aliases (used by pages/04_Settings.py etc.) ──
SETTINGS_FILE    = _SETTINGS_FILE
TAGS_STATE_FILE  = _TAGS_FILE
_LOADED_FLAG    = "_persist_loaded_v2"
_MAX_CHARS      = 3   # group mode รองรับสูงสุด 3 ตัวละคร

# ── key groups ────────────────────────────────────────────────────────

SETTINGS_KEYS: list[str] = [
    "width", "height", "steps", "cfg", "seed", "clip_skip", "batch_size",
    "sampler", "scheduler",
    "smart_config_preset",
    "enable_pony_mode", "enable_gender_guard", "enable_anatomy_fix",
    "enable_anti_defect", "enable_upscale", "upscale_method", "auto_quality_boost",
    "selected_model", "selected_lora", "selected_lora2", "selected_lora3",
    "lora_strength", "lora_strength2", "lora_strength3",
    # keys เดิมอยู่ใน SessionManager เท่านั้น — รวมมา persist ที่นี่
    "tag_weights", "favorite_tags",
    "art_style", "generation_mode",
    "sc_scripts", "sc_prompt_flags",
    "comfy_host", "comfy_port",
    "comfyui_root_path",  # เพิ่ม ComfyUI root path
    "gender_mode", "solo_gender", "couple_type", "group_type",
    "input_mode",
    "last_used_seed", "last_selected_recipe_name", "last_selected_recipe_id",
    "ai_inject_quality", "ai_inject_rating",
    "ai_inject_pony_score_neg", "ai_inject_body_sep", "ai_inject_solo_block",
    "ai_inject_gender_neg", "ai_inject_belly_neg",
    "sp_female_softness_neg",
    "sp_auto_send",
]

TAGS_KEYS: list[str] = [
    "sp_quality", "sp_custom_qual",
    "sp_camera",
    "sp_neg_presets", "sp_custom_neg", "sp_neg",
    "sp_extra",
    "sp_scene_tags",
    "sp_shared_action_tags",
    "sp_num_chars", "sp_active_char", "sp_main_char",
    "sp_global_rating",
    "sp_privacy_mode", "sp_view_tab",
    "sp_favorites", "sp_presets",
    "sp_interaction_map",
    "sp_char_roles",
    "base_positive_prompt", "base_negative_prompt",
    "selected_tags_enhanced",
    *[f"c{i}_rating"       for i in range(_MAX_CHARS)],
    *[f"c{i}_gender"       for i in range(_MAX_CHARS)],
    *[f"c{i}_tags"         for i in range(_MAX_CHARS)],
    *[f"c{i}_domain"       for i in range(_MAX_CHARS)],
    *[f"c{i}_category"     for i in range(_MAX_CHARS)],
    *[f"c{i}_mode"         for i in range(_MAX_CHARS)],
    *[f"c{i}_mode_manual"  for i in range(_MAX_CHARS)],
    *[f"c{i}_active_archs" for i in range(_MAX_CHARS)],
    *[f"c{i}_last_arch"    for i in range(_MAX_CHARS)],
    *[f"c{i}_arch_merge_mode"    for i in range(_MAX_CHARS)],
    *[f"c{i}_arch_rating_unlock" for i in range(_MAX_CHARS)],
    *[f"c{i}_show_arch_panel"    for i in range(_MAX_CHARS)],
    *[f"c{i}_open_sub_single"    for i in range(_MAX_CHARS)],
    *[f"c{i}_tags_locked"  for i in range(_MAX_CHARS)],
    "wiz_step", "wiz_global_sel", "wiz_pd_multi",
    "_wiz_scene_ids", "wiz_global_pool",
    "wiz_group_preset", "wiz_preset_id",
    *[f"c{i}_wiz_sel"      for i in range(_MAX_CHARS)],
    *[f"c{i}_wiz_ct_multi" for i in range(_MAX_CHARS)],
    *[f"c{i}_char_done"    for i in range(_MAX_CHARS)],
    *[f"c{i}_wiz_tags"     for i in range(_MAX_CHARS)],
]

DEFAULTS: dict = {
    # generation
    "width": 512, "height": 768,
    "steps": 25, "cfg": 7.0, "seed": -1,
    "clip_skip": 2, "batch_size": 1,
    "sampler": "euler_a", "scheduler": "normal",
    "smart_config_preset": "Manual",
    "enable_pony_mode": False,
    "enable_gender_guard": True,
    "enable_anatomy_fix": False,
    "enable_anti_defect": True,
    "enable_upscale": False,
    "upscale_method": "bislerp",
    "auto_quality_boost": True,
    "selected_model": "",
    "selected_lora": "None", "selected_lora2": "None", "selected_lora3": "None",
    "lora_strength": 0.8, "lora_strength2": 0.8, "lora_strength3": 0.8,
    "tag_weights": {}, "favorite_tags": [],
    "art_style": "✨ ไม่ระบุ (Standard)", "generation_mode": "🎨 สมดุล (Balanced)",
    "sc_scripts": [], "sc_prompt_flags": {
        "use_quality": True, "use_look": True,
        "use_char": False, "use_loc": True,
        "use_cam": True, "use_props": True, "use_grade": False,
    },
    "comfy_host": "127.0.0.1", "comfy_port": 8188,
    "comfyui_root_path": "",
    "gender_mode": "", "solo_gender": "", "couple_type": "", "group_type": "",
    "input_mode": "tags",
    "last_used_seed": -1,
    "last_selected_recipe_name": "", "last_selected_recipe_id": "",
    "ai_inject_quality":        True,
    "ai_inject_rating":         True,
    "ai_inject_pony_score_neg": False,
    "ai_inject_body_sep":       True,
    "ai_inject_solo_block":     True,
    "ai_inject_gender_neg":     True,
    "ai_inject_belly_neg":      True,
    "sp_female_softness_neg":   True,
    # tags studio
    "sp_quality": "anime", "sp_custom_qual": "",
    "sp_camera": "auto",
    "sp_neg_presets": [], "sp_custom_neg": "",
    "sp_neg": "", "sp_extra": "",
    "sp_auto_send": True,
    "sp_scene_tags": [],
    "sp_shared_action_tags": [],
    "sp_num_chars": 1, "sp_active_char": 0, "sp_main_char": 0,
    "sp_global_rating": "sfw",
    "sp_privacy_mode": False, "sp_view_tab": "picker",
    "sp_favorites": [], "sp_presets": [],
    "sp_interaction_map": None,
    "base_positive_prompt": "", "base_negative_prompt": "",
    "selected_tags_enhanced": [],
    **{f"c{i}_rating": "sfw" for i in range(_MAX_CHARS)},
    **{f"c{i}_gender": "all"  for i in range(_MAX_CHARS)},
    **{f"c{i}_tags":         []    for i in range(_MAX_CHARS)},
    **{f"c{i}_domain":       ""    for i in range(_MAX_CHARS)},
    **{f"c{i}_category":     ""    for i in range(_MAX_CHARS)},
    **{f"c{i}_mode":         "solo" for i in range(_MAX_CHARS)},
    **{f"c{i}_mode_manual":  False for i in range(_MAX_CHARS)},
    **{f"c{i}_active_archs": []    for i in range(_MAX_CHARS)},
    **{f"c{i}_last_arch":    ""    for i in range(_MAX_CHARS)},
    **{f"c{i}_arch_merge_mode":    False for i in range(_MAX_CHARS)},
    **{f"c{i}_arch_rating_unlock": False for i in range(_MAX_CHARS)},
    **{f"c{i}_show_arch_panel":    False for i in range(_MAX_CHARS)},
    **{f"c{i}_open_sub_single":    ""    for i in range(_MAX_CHARS)},
    **{f"c{i}_tags_locked":  False for i in range(_MAX_CHARS)},
    # wizard
    "wiz_step": 0, "wiz_global_sel": {}, "wiz_global_pool": {},
    "wiz_group_preset": None, "wiz_preset_id": None,
    "wiz_pd_multi": [], "_wiz_scene_ids": [],
    **{f"c{i}_wiz_sel":   {} for i in range(_MAX_CHARS)},
    **{f"c{i}_char_done": False for i in range(_MAX_CHARS)},
    **{f"c{i}_wiz_tags":  {} for i in range(_MAX_CHARS)},
    "sp_char_roles": {},
    **{f"c{i}_wiz_ct_multi": [] for i in range(_MAX_CHARS)},
}


# ── I/O helpers ───────────────────────────────────────────────────────

def _read_json(path: Path) -> dict:
    """อ่าน JSON file — return {} พร้อม log ถ้า error"""
    if not path.exists():
        logger.debug(f"[persist] _read_json: ไม่พบไฟล์ {path.name} (ปกติสำหรับ session แรก)")
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        logger.debug(f"[persist] _read_json: โหลด {path.name} สำเร็จ ({len(data)} keys)")
        return data
    except json.JSONDecodeError as e:
        logger.error(f"[persist] _read_json: JSON เสียหาย {path.name} — {e}", exc_info=True)
        return {}
    except OSError as e:
        logger.error(f"[persist] _read_json: อ่านไฟล์ไม่ได้ {path.name} — {e}", exc_info=True)
        return {}


def _write_json(path: Path, data: dict) -> bool:
    """เขียน JSON file — return True ถ้าสำเร็จ, False ถ้า error พร้อม log + toast"""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        logger.debug(f"[persist] _write_json: บันทึก {path.name} สำเร็จ ({len(data)} keys)")
        return True
    except OSError as e:
        logger.error(f"[persist] _write_json: เขียนไฟล์ไม่ได้ {path.name} — {e}", exc_info=True)
        st.toast(f"⚠️ บันทึกไม่สำเร็จ: {e}", icon="⚠️")
        return False
    except Exception as e:
        logger.error(f"[persist] _write_json: unexpected error {path.name} — {e}", exc_info=True)
        st.toast(f"⚠️ บันทึกไม่สำเร็จ: {e}", icon="⚠️")
        return False


# ── public API ────────────────────────────────────────────────────────

def load(force: bool = False) -> None:
    """โหลดค่าจากไฟล์เข้า session_state — รันแค่ครั้งเดียวต่อ session (idempotent)
    
    ใช้ _persist_loaded_v2 flag ป้องกัน load ซ้ำ
    ส่ง force=True เพื่อบังคับ reload แม้โหลดแล้ว (ใช้ใน debug เท่านั้น)
    """
    if not force and st.session_state.get(_LOADED_FLAG):
        logger.debug("[persist] load(): ข้ามเพราะโหลดแล้ว (idempotent)")
        return

    logger.info("[persist] load(): เริ่มโหลด settings + tags state จากไฟล์")
    st.session_state[_LOADED_FLAG] = True

    # 1. apply defaults (เฉพาะ key ที่ยังไม่มี)
    applied = 0
    for k, v in DEFAULTS.items():
        if k not in st.session_state:
            st.session_state[k] = v
            applied += 1
    logger.debug(f"[persist] load(): applied {applied} defaults")

    # 2. load user_settings.json
    data = _read_json(_SETTINGS_FILE)
    loaded_settings = 0
    for k in SETTINGS_KEYS:
        if k in data:
            st.session_state[k] = data[k]
            loaded_settings += 1
    # backward compat aliases
    if "model" in data and not st.session_state.get("selected_model"):
        st.session_state["selected_model"] = data["model"]
    if "lora1" in data and st.session_state.get("selected_lora") in ("", "None", None):
        st.session_state["selected_lora"] = data["lora1"]
    logger.debug(f"[persist] load(): โหลด {loaded_settings} settings keys")

    # 3. load tags_studio_state.json
    tags_data = _read_json(_TAGS_FILE)
    loaded_tags = 0
    for k in TAGS_KEYS:
        if k in tags_data:
            st.session_state[k] = tags_data[k]
            loaded_tags += 1
    logger.debug(f"[persist] load(): โหลด {loaded_tags} tags keys")

    # 3b. restore dynamic archetype / body / open_sub keys
    for k, v in tags_data.items():
        is_dynamic = any(
            k.startswith(f"c{i}_preset_") or
            k.startswith(f"c{i}_body_")   or
            k in (f"c{i}_arch_owned", f"c{i}_user_tags", f"c{i}_open_sub")
            for i in range(_MAX_CHARS)
        )
        if is_dynamic:
            st.session_state[k] = set(v) if (isinstance(v, list) and "open_sub" in k) else v

    # 3c. ensure c{i}_tags stay as list (never convert to set)
    for i in range(_MAX_CHARS):
        v = st.session_state.get(f"c{i}_tags")
        if isinstance(v, set):
            st.session_state[f"c{i}_tags"] = list(v)
        elif not isinstance(v, list):
            st.session_state[f"c{i}_tags"] = []

    # 4. migrate sp_neg_presets string → list
    nps = st.session_state.get("sp_neg_presets")
    if isinstance(nps, str):
        st.session_state["sp_neg_presets"] = [nps] if nps and nps != "none" else []

    # 4b. reconcile base_negative_prompt กับ sp_neg_presets
    _BASE_PRESET_KEYS_PERSIST = frozenset({"pony", "anime", "realistic", "xl_base"})
    _loaded_neg_presets = st.session_state.get("sp_neg_presets", [])
    _has_base_on_load   = bool(set(_loaded_neg_presets) & _BASE_PRESET_KEYS_PERSIST)
    if not _has_base_on_load:
        st.session_state["base_negative_prompt"] = ""
        st.session_state["_saved_neg_prompt"]    = ""

    # 5. reset wizard tags (rebuild on demand)
    for i in range(_MAX_CHARS):
        st.session_state[f"c{i}_wiz_tags"]   = {}
        st.session_state[f"c{i}_style_tags"]  = []

    # 6. convert list→set for wizard multi-select keys
    for k in ["wiz_pd_multi"] + [f"c{i}_wiz_ct_multi" for i in range(_MAX_CHARS)]:
        v = st.session_state.get(k)
        if isinstance(v, list):
            st.session_state[k] = set(v)
        elif not isinstance(v, set):
            st.session_state[k] = set()

    logger.info("[persist] load(): เสร็จสิ้น")


def save_settings(extra: dict | None = None) -> bool:
    """บันทึก generation params → user_settings.json
    
    return True ถ้าสำเร็จ
    """
    logger.debug("[persist] save_settings(): เริ่มบันทึก")
    try:
        existing = _read_json(_SETTINGS_FILE)
        data: dict = {k: st.session_state.get(k, DEFAULTS.get(k)) for k in SETTINGS_KEYS}
        if extra:
            data.update(extra)
        existing.update(data)
        ok = _write_json(_SETTINGS_FILE, existing)
        if ok:
            logger.info("[persist] save_settings(): บันทึกสำเร็จ")
        return ok
    except Exception as e:
        logger.error(f"[persist] save_settings(): failed — {e}", exc_info=True)
        return False


def save_tags_state(extra: dict | None = None) -> bool:
    """บันทึก tags state → tags_studio_state.json
    
    return True ถ้าสำเร็จ
    """
    logger.debug("[persist] save_tags_state(): เริ่มบันทึก")
    try:
        existing = _read_json(_TAGS_FILE)

        # ── static keys ──────────────────────────────────────────────────
        for k in TAGS_KEYS:
            existing[k] = st.session_state.get(k, DEFAULTS.get(k, ""))

        # ── dynamic archetype / body keys ────────────────────────────────
        for k, v in st.session_state.items():
            if not isinstance(k, str):
                continue
            is_dynamic = any(
                k.startswith(f"c{i}_preset_") or
                k.startswith(f"c{i}_body_")   or
                k in (f"c{i}_arch_owned", f"c{i}_user_tags", f"c{i}_open_sub")
                for i in range(_MAX_CHARS)
            )
            if is_dynamic and v not in (None, False):
                existing[k] = list(v) if isinstance(v, set) else v

        # ── set → list for JSON ──────────────────────────────────────────
        for k in list(existing.keys()):
            if isinstance(existing[k], set):
                existing[k] = list(existing[k])

        if extra:
            existing.update(extra)

        ok = _write_json(_TAGS_FILE, existing)
        if ok:
            logger.info("[persist] save_tags_state(): บันทึกสำเร็จ")
        return ok
    except Exception as e:
        logger.error(f"[persist] save_tags_state(): failed — {e}", exc_info=True)
        return False


def save_all(**kwargs) -> None:
    """บันทึกทั้ง settings และ tags state"""
    save_settings(kwargs.get("extra_settings"))
    save_tags_state(kwargs.get("extra_tags"))


# ── Tags State helpers ────────────────────────────────────────────────

def count_prompt_tokens(prompt: str) -> int:
    """
    นับ CLIP BPE tokens จาก prompt string
    ใช้ approximation table แทน transformers (ไม่ต้อง install)
    """
    import re as _re

    _BPE_2: frozenset = frozenset({
        "realistic","nipple","bondage","clamps","torture","pinching",
        "bushy","hairy","trimmed","groomed","pubic","blurry","grainy",
        "noisy","deformed","mutated","malformed","floating","missing",
        "poorly","extra","fewer","fused","clawed","broken","doll",
        "waxy","plastic","unnatural","overexposed","underexposed",
        "mannequin","signature","watermark","username","loli","shota",
        "nsfw","explicit","ecchi","hentai","lewd","nude","naked",
        "spreading","squirting","cumming","orgasm","moaning","gasping",
        "creampie","gangbang","threesome","foursome","orgy","bukakke",
        "missionary","dogstyle","cowgirl","paizuri","handjob","blowjob",
        "cunnilingus","analingus","fingering","squeezing","fondling",
        "groping","caressing","straddling","riding","thrusting","humping",
        "penetration","insertion","stimulation","stimulating","rubbing",
        "masturbating","masturbation","vibrator","dildo","tentacle",
    })

    _BPE_3: frozenset = frozenset({
        "photorealistic","masterpiece","ahegao","disfigured","disconnected",
        "disproportionate","misshapen","ecstasy","pleasure","cosplay",
        "beautiful","slender","proportions","malformation","disfiguration",
        "disconnection","unnatural","overexposure","underexposure",
        "masturbating","masturbation","penetration","stimulating","stimulation",
    })

    _weight_re = _re.compile(r"\([^)]*:[\d.]+\)|\([^)]*\)")
    total = 0
    for tag in prompt.split(","):
        clean = _weight_re.sub("", tag).strip()
        if not clean:
            continue
        for word in clean.split():
            wl = word.lower()
            if wl in _BPE_3:
                total += 3
            elif wl in _BPE_2:
                total += 2
            else:
                total += 1
    return total


def load_tags_state() -> None:
    """โหลด Tags Studio state (alias for load())"""
    load()

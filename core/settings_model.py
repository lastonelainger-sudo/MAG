# หน้าที่: Model detection, ComfyUI helpers, Negative prompt builder
# ไม่มี dependency กลับไปยัง pages/ เลย — ป้องกัน circular import
from __future__ import annotations
import streamlit as st
import requests
import core.persist as persist
from core.logger import logger
try:
    from core.tags_const import NEG_PRESETS
except ImportError:
    NEG_PRESETS: dict = {}

# ── Model type metadata + presets ─────────────────────────────────────
_TYPE_META = {
    "pony":    ("🦄","Pony XL",    "rgba(139,92,246,.18)","#c4b5fd"),
    "flux":    ("⚗️","Flux",       "rgba(251,191,36,.15)","#fde68a"),
    "sd15":    ("🖼️","SD 1.5",    "rgba(16,185,129,.15)","#6ee7b7"),
    "nai":     ("🎀","NAI/Noob",  "rgba(236,72,153,.15)","#f9a8d4"),
    "sdxl":    ("⚡","SDXL",      "rgba(6,182,212,.15)", "#67e8f9"),
    "unknown": ("❓","Unknown",    "rgba(100,116,139,.1)","#94a3b8"),
}
_TYPE_PRESET = {
    "pony":    {"sp_quality":"pony_xl",  "sp_neg_preset":"pony",    "pony_input":True,  "clip_skip_input":2},
    "flux":    {"sp_quality":"flux",     "sp_neg_preset":"none",    "pony_input":False, "clip_skip_input":1},
    "sd15":    {"sp_quality":"anime",    "sp_neg_preset":"anime",   "pony_input":False, "clip_skip_input":2},
    "nai":     {"sp_quality":"nai_v3",   "sp_neg_preset":"anime",   "pony_input":False, "clip_skip_input":2},
    "sdxl":    {"sp_quality":"xl_base",  "sp_neg_preset":"xl_base", "pony_input":False, "clip_skip_input":1},
    "unknown": {"sp_quality":"anime",    "sp_neg_preset":"anime",   "pony_input":False, "clip_skip_input":2},
}

def _detect_model_type(name: str) -> str:
    n = name.lower()
    if any(k in n for k in ["pony","pdxl"]):   return "pony"
    if "flux" in n:                             return "flux"
    if any(k in n for k in ["noobai","nai","novelai"]): return "nai"
    if any(k in n for k in ["v1-5","v1.5","sd15","sd1.5","dreamshaper","realisticvision",
                             "deliberate","anything-v3","cetusmix","majicmix","chilloutmix"]): return "sd15"
    if any(k in n for k in ["animagine","illustrious","sdxl","waifu-diffusion-xl"]): return "sdxl"
    if "xl" in n: return "sdxl"
    return "unknown"

# 🔥 FIX: Auto-infer sp_quality จาก model ที่บันทึกไว้ ถ้า sp_quality ไม่ได้อยู่ใน persist
# ต้องทำหลัง _TYPE_PRESET และ _detect_model_type ถูก define แล้ว
def _sync_quality_from_model():
    """ซิงค์ sp_quality ให้ตรงกับ selected_model ที่บันทึกไว้ (ครั้งแรกที่ session โหลด)"""
    _saved_model = st.session_state.get("selected_model", "")
    if not _saved_model:
        return
    # ตรวจว่า sp_quality ที่มีอยู่ตรงกับ model ไหม
    _current_q = st.session_state.get("sp_quality", "anime")
    _mtype = _detect_model_type(_saved_model)
    _expected_q = _TYPE_PRESET.get(_mtype, _TYPE_PRESET["unknown"]).get("sp_quality", "anime")
    # ถ้า sp_quality ยังเป็น default "anime" แต่ model ควรใช้อย่างอื่น → แก้ให้ถูก
    # (ถ้า user ตั้งค่าเองแล้ว persist บันทึกไว้ จะไม่ถูก override เพราะ persist.load() ทำงานก่อน)
    _has_persisted_quality = _current_q != "anime" or _mtype in ("sd15", "unknown")
    if not _has_persisted_quality:
        st.session_state["sp_quality"] = _expected_q
        logger.debug(f"[sync_quality] {_saved_model} → {_mtype} → sp_quality={_expected_q}")


# ── Negative prompt builder ────────────────────────────────────────────
# ย้ายมาจาก 04_Settings.py เพื่อตัด circular dependency
# _apply_model_preset เรียกฟังก์ชันนี้โดยตรง — ไม่ต้องผ่าน lambda injection อีกต่อไป
def build_neg_from_presets() -> str:
    """
    Build base_negative_prompt จาก sp_neg_presets + sp_custom_neg + sp_neg
    แล้ว save ลง session_state + persist ทันที Smart token filter:
    - Pony base → กรอง tokens ที่ทำลาย Pony output ออกอัตโนมัติ
    - Anime base → กรอง normal quality ออก
    """
    cur_presets = st.session_state.get("sp_neg_presets", [])
    if not isinstance(cur_presets, list):
        cur_presets = [cur_presets] if cur_presets and cur_presets != "none" else []

    seen: set = set()
    tokens: list = []

    # ตรวจ toggle ai_inject_pony_score_neg ก่อน include score tokens จาก pony preset
    _pony_score_tokens = frozenset({
        "score_6", "score_5", "score_4", "score_3", "score_2", "score_1",
    })
    _do_pony_score_neg = st.session_state.get("ai_inject_pony_score_neg", False)

    for pk in cur_presets:
        if pk in ("none", "none_count", "custom"):
            continue
        preset_str = NEG_PRESETS.get(pk, "")
        for tok in preset_str.split(","):
            t = tok.strip()
            tl = t.lower()
            if not t or tl in seen:
                continue
            # ถ้า toggle ปิด → กรอง score_6..1 ออกจาก pony preset
            if pk == "pony" and tl in _pony_score_tokens and not _do_pony_score_neg:
                continue
            seen.add(tl)
            tokens.append(t)

    # custom text area
    for tok in st.session_state.get("sp_custom_neg", "").split(","):
        t = tok.strip()
        if t and t.lower() not in seen:
            seen.add(t.lower())
            tokens.append(t)

    # extra append field
    for tok in st.session_state.get("sp_neg", "").split(","):
        t = tok.strip()
        if t and t.lower() not in seen:
            seen.add(t.lower())
            tokens.append(t)

    neg_prompt = ", ".join(tokens)
    st.session_state["base_negative_prompt"]   = neg_prompt
    st.session_state["_saved_neg_prompt"]       = neg_prompt
    st.session_state["negative_tags_enhanced"]  = tokens
    return neg_prompt

def _apply_model_preset(model_name: str):
    """Apply model preset — only touch CANONICAL keys, never widget-bound keys directly."""
    if not model_name: persist.save_settings(); return
    mtype  = _detect_model_type(model_name)
    preset = dict(_TYPE_PRESET.get(mtype, _TYPE_PRESET["unknown"]))  # copy ป้องกัน mutate

    # Pony sub-type refinement — เลือก sp_quality ให้ตรงกับสาย model
    if mtype == "pony":
        _n = model_name.lower()
        if any(k in _n for k in ["realism", "realistic", "filmmaker", "photo"]):
            preset["sp_quality"] = "pony_realistic"
        elif any(k in _n for k in ["furry", "yiff", "anthro"]):
            preset["sp_quality"] = "pony_furry"
        elif any(k in _n for k in ["cartoon", "western", "toon"]):
            preset["sp_quality"] = "pony_cartoon"
        # else → ใช้ pony_xl (source_anime) ตามเดิม

    # Map preset keys → canonical session_state keys (NOT widget keys)
    # Widget keys (pony_input, clip_skip_input) are read-only after render
    _SAFE_KEY_MAP = {
        "sp_quality":   "sp_quality",
        "pony_input":   "enable_pony_mode",   # preset key → canonical key
        "clip_skip_input": "clip_skip",        # preset key → canonical key
    }
    for preset_k, v in preset.items():
        canonical = _SAFE_KEY_MAP.get(preset_k, preset_k)
        if not canonical.endswith("_input"):   # extra guard: never write _input keys
            st.session_state[canonical] = v

    neg_val = preset.get("sp_neg_preset","none")
    st.session_state["sp_neg_presets"] = [neg_val] if neg_val != "none" else []

    # FIX: rebuild negative prompt with new model's harmful token filter
    build_neg_from_presets()

    # Sync sp_ keys via persist layer
    persist.save_tags_state()
    persist.save_settings()
    ico, lbl, *_ = _TYPE_META.get(mtype, _TYPE_META["unknown"])
    st.toast(f"{ico} {lbl} → ปรับ Quality/Neg อัตโนมัติ", icon=ico)

def _cb_model_changed():
    """Called by on_change — widgets are rendered, only touch canonical keys."""
    model_name = st.session_state.get("model_select_input","")
    st.session_state["selected_model"] = model_name
    _apply_model_preset(model_name)

# ── COMFY connection helpers ───────────────────────────────────────────
def _comfy_url() -> str:
    return f"http://{st.session_state.get('comfy_host','127.0.0.1')}:{st.session_state.get('comfy_port',8188)}"

def _check_comfy() -> tuple[bool, list]:
    try:
        r = requests.get(f"{_comfy_url()}/system_stats", timeout=3)
        if r.status_code == 200: return True, []
    except Exception as e:
        logger.debug(f"[Settings] ComfyUI check failed: {e}")
    return False, []

def _get_comfy_object_info() -> dict:
    """เรียก /object_info ครั้งเดียว — cache ใน session_state ตลอด rerun"""
    if "_comfy_object_info" not in st.session_state:
        try:
            r = requests.get(f"{_comfy_url()}/object_info", timeout=5)
            if r.status_code == 200:
                st.session_state["_comfy_object_info"] = r.json()
            else:
                st.session_state["_comfy_object_info"] = {}
        except Exception as e:
            logger.debug(f"[Settings] Failed to fetch object_info: {e}")
            st.session_state["_comfy_object_info"] = {}
    return st.session_state.get("_comfy_object_info", {})

def _get_models() -> list:
    info = _get_comfy_object_info()
    ckpt = info.get("CheckpointLoaderSimple",{}).get("input",{}).get("required",{}).get("ckpt_name",[[]])[0]
    return ckpt if isinstance(ckpt, list) else []

def _get_loras() -> list:
    info = _get_comfy_object_info()
    loras = info.get("LoraLoader",{}).get("input",{}).get("required",{}).get("lora_name",[[]])[0]
    return loras if isinstance(loras, list) else []

# ── Preview helpers ────────────────────────────────────────────────────
def _get_comfy_root():
    """คืน ComfyUI root directory — อ่าน session_state ก่อน, fallback หลายตำแหน่ง (เหมือน 08_LoRA.py)"""
    from pathlib import Path
    # 1. session_state (ตั้งค่าโดย user)
    try:
        comfy_path = st.session_state.get("comfyui_root_path", "")
        if comfy_path and Path(comfy_path).exists():
            return Path(comfy_path)
    except Exception as e:
        logger.debug(f"[settings_model] _get_comfy_root session: {e}")
    # 2. Fallback — common install locations (Windows + Linux/Mac)
    _fallbacks = [
        Path(r"C:\ComfyUI_windows_portable\ComfyUI"),
        Path(r"C:\ComfyUI"),
        Path(r"C:\AI\ComfyUI"),
        Path(r"D:\ComfyUI_windows_portable\ComfyUI"),
        Path(r"D:\ComfyUI"),
        Path.home() / "ComfyUI",
        Path.home() / "comfyui",
        Path("/opt/ComfyUI"),
    ]
    for fb in _fallbacks:
        if fb.exists():
            logger.debug(f"[settings_model] _get_comfy_root fallback: {fb}")
            return fb
    return None

_PREVIEW_EXTS = [".preview.png", ".png", ".jpg", ".jpeg", ".webp"]
_MODEL_EXTS   = {".safetensors", ".pt", ".ckpt"}

def _find_preview(file_path):
    """หา preview image ข้างๆ ไฟล์โมเดล/lora — ลองหลาย extension"""
    from pathlib import Path
    p = Path(file_path)
    for ext in _PREVIEW_EXTS:
        candidate = p.parent / (p.stem + ext)
        if candidate.exists():
            return str(candidate)
    return None

def get_model_preview_data() -> list:
    """สแกน ComfyUI/models/checkpoints/ คืน list of dict พร้อม preview path
    
    Returns: list of {name, path, size_mb, image, folder, stem}
    """
    from pathlib import Path
    import os

    root = _get_comfy_root()
    if root is None:
        return []

    ckpt_dir = root / "models" / "checkpoints"
    if not ckpt_dir.exists():
        return []

    items = []
    try:
        for dirpath, _, files in os.walk(ckpt_dir):
            for fname in files:
                fpath = Path(dirpath) / fname
                if fpath.suffix.lower() not in _MODEL_EXTS:
                    continue
                rel_folder = str(Path(dirpath).relative_to(ckpt_dir))
                if rel_folder == ".":
                    rel_folder = "Root"
                items.append({
                    "name":    fname,
                    "path":    str(fpath),
                    "size_mb": round(fpath.stat().st_size / (1024 * 1024), 1),
                    "image":   _find_preview(fpath),
                    "folder":  rel_folder,
                    "stem":    fpath.stem,
                })
    except Exception as e:
        logger.warning(f"[settings_model] get_model_preview_data error: {e}")

    return sorted(items, key=lambda x: x["name"])

def get_lora_preview_data() -> list:
    """สแกน ComfyUI/models/loras/ คืน list of dict พร้อม preview path
    
    name field = ชื่อที่ ComfyUI รู้จัก (จาก /object_info) — ใช้ส่งให้ LoraLoader ได้เลย
    fallback = สร้าง relative path เองถ้า ComfyUI offline
    
    Returns: list of {name, path, size_mb, image, folder, stem}
    """
    from pathlib import Path
    import os

    root = _get_comfy_root()
    if root is None:
        return []

    lora_dir = root / "models" / "loras"
    if not lora_dir.exists():
        return []

    # ── ดึง list ชื่อที่ถูกต้องจาก ComfyUI /object_info ─────────────────────
    # ComfyUI อาจส่งมาเป็น "subfolder\\file.safetensors" หรือ "subfolder/file.safetensors"
    # normalize เป็น forward slash แล้ว index ด้วย stem เพื่อ match
    _comfy_list = _get_loras()  # list of str จาก ComfyUI

    # สร้าง lookup: stem → comfy_name (ใช้ stem เพราะตรงกับชื่อไฟล์แน่นอน)
    _stem_to_comfy: dict = {}
    for _cn in _comfy_list:
        _cn_norm = _cn.replace("\\", "/")
        _cn_stem = Path(_cn_norm).stem
        _stem_to_comfy[_cn_stem] = _cn  # เก็บ original string ที่ ComfyUI ส่งมา

    items = []
    try:
        for dirpath, _, files in os.walk(lora_dir):
            for fname in files:
                fpath = Path(dirpath) / fname
                if fpath.suffix.lower() not in _MODEL_EXTS:
                    continue

                rel_folder = str(Path(dirpath).relative_to(lora_dir))
                if rel_folder == ".":
                    rel_folder = "Root"

                stem = fpath.stem

                # match กับ ComfyUI list ก่อน — ถ้าเจอใช้ชื่อที่ ComfyUI รู้จักตรงๆ
                if stem in _stem_to_comfy:
                    comfy_name = _stem_to_comfy[stem]
                else:
                    # fallback: สร้าง relative path เอง (ใช้เมื่อ ComfyUI offline)
                    comfy_name = fname if rel_folder == "Root" else f"{rel_folder}/{fname}"

                items.append({
                    "name":    comfy_name,
                    "path":    str(fpath),
                    "size_mb": round(fpath.stat().st_size / (1024 * 1024), 1),
                    "image":   _find_preview(fpath),
                    "folder":  rel_folder,
                    "stem":    stem,
                })
    except Exception as e:
        logger.warning(f"[settings_model] get_lora_preview_data error: {e}")

    return sorted(items, key=lambda x: x["name"])


# ════════════════════════════════════════════════════════════════════

# VERSION: V3.2 - THEMED & GROUPED DISPLAY

import streamlit as st
import os
import shutil
import json
import re
import hashlib
from pathlib import Path
from PIL import Image

# Add Root Path
import sys
sys.path.insert(0, str(Path(__file__).parents[1]))

from ui.page_base import setup_page
setup_page("LoRA Manager", "🗂️")

try:
    from core.logger import logger
    from core.paths import get_loras_dir as _get_loras_dir
except ImportError:
    import logging
    logger = logging.getLogger(__name__)
    _get_loras_dir = lambda: Path("loras")

from ui.widgets.model_icon_grid import render_model_icon_grid

try:
    from core.settings_model import (
        get_model_preview_data,
        get_lora_preview_data,
        _apply_model_preset,
    )
except Exception as _e:
    logger.warning(f"[LoRA] settings_model import failed: {_e}")
    def get_model_preview_data(): return []       # type: ignore[misc]
    def get_lora_preview_data():  return []       # type: ignore[misc]
    def _apply_model_preset(_n): pass             # type: ignore[misc]

def _get_comfy_root() -> Path:
    """หา ComfyUI root directory จาก session_state หรือ auto-detect"""
    # ใช้ st.session_state flat schema แทน ConfigManager nested schema
    # เพื่อให้สอดคล้องกับ persist.py (ป้องกัน schema conflict)
    try:
        import streamlit as st
        comfy_path = st.session_state.get("comfyui_root_path", "")
        if comfy_path and Path(comfy_path).exists():
            return Path(comfy_path)
    except Exception:
        logger.debug(f"[pages/08_LoRA.py] suppressed exception", exc_info=True)
    
    loras = _get_loras_dir()
    if loras.name == "loras" and loras.parent.name == "models":
        return loras.parents[1]
    
    # Fallback candidates — Windows + Linux/Mac (ไม่ hardcode drive เดียว)
    _fallbacks = [
        Path(r"C:\ComfyUI_windows_portable\ComfyUI"),
        Path(r"C:\ComfyUI"),
        Path(r"D:\ComfyUI_windows_portable\ComfyUI"),
        Path.home() / "ComfyUI",
        Path.home() / "comfyui",
        Path("/opt/ComfyUI"),
    ]
    for fb in _fallbacks:
        if fb.exists():
            return fb
    return Path("ComfyUI")  # placeholder — ไม่ crash, user ต้องตั้งค่าใน Settings


COMFY_ROOT = _get_comfy_root()
LORA_DIR = COMFY_ROOT / "models" / "loras"
LORA_EXTS = {".safetensors", ".pt", ".ckpt"}

# ==========================================
# 🔧 HELPERS
# ==========================================
def get_unique_key(path, suffix):
    """สร้าง Key ให้ไม่ซ้ำกันตามชื่อไฟล์"""
    hash_obj = hashlib.md5(str(path).encode())
    return f"{hash_obj.hexdigest()[:8]}_{suffix}"


# ==========================================
# 🔍 LORA BASE MODEL DETECTION
# ==========================================

# Map ผลลัพธ์ → emoji badge + label
_ARCH_BADGE: dict[str, tuple[str, str]] = {
    "SD 1.5":   ("🔵", "SD 1.5"),
    "SD 2.x":   ("🟣", "SD 2.x"),
    "SDXL":     ("🟠", "SDXL"),
    "Pony":     ("🌈", "Pony"),
    "Flux":     ("⚡", "Flux"),
    "Unknown":  ("⬜", "Unknown"),
}


@st.cache_data(show_spinner=False, ttl=300)
def detect_lora_base(path: str) -> str:
    """
    ตรวจจับ base model architecture ของ LoRA จาก safetensors header/weights
    Returns: "SD 1.5" | "SD 2.x" | "SDXL" | "Pony" | "Flux" | "Unknown"
    """
    fp = Path(path)
    if not fp.exists() or fp.suffix.lower() not in (".safetensors",):
        return "Unknown"

    # ── Method 1: อ่าน metadata header (เร็วมาก — ไม่โหลด weights) ──────────
    try:
        import struct
        with open(fp, "rb") as f:
            length = struct.unpack("<Q", f.read(8))[0]
            if length < 10_000_000:  # header ปกติ < 10 MB
                meta_raw = json.loads(f.read(length))
                ss = meta_raw.get("__metadata__", {})

                # ลอง field ที่บ่งบอก architecture ตามลำดับความน่าเชื่อถือ
                arch_fields = [
                    ss.get("modelspec.architecture", ""),
                    ss.get("ss_base_model_version", ""),
                    ss.get("ss_sd_model_name", ""),
                ]
                for raw in arch_fields:
                    if not raw:
                        continue
                    r = str(raw).lower()
                    if "flux"           in r: return "Flux"
                    if "pony"           in r: return "Pony"
                    if "xl" in r or "sdxl" in r: return "SDXL"
                    if "v2" in r or "2.x" in r or "2-1" in r: return "SD 2.x"
                    if "v1" in r or "1.5" in r or "sd15" in r: return "SD 1.5"
    except Exception as _e:
        logger.debug(f"[LoRA detect] metadata read failed for {fp.name}: {_e}")

    # ── Method 2: วิเคราะห์ shape ของ weight (fallback) ────────────────────
    try:
        import safetensors.torch as _st

        # โหลดแบบ lazy (metadata only) ถ้า safetensors รองรับ
        try:
            sf = _st.safe_open(str(fp), framework="pt", device="cpu")
            keys = list(sf.keys())
        except Exception:
            return "Unknown"

        for k in keys:
            # cross-attention context dim → บ่งบอก base ชัดเจนที่สุด
            if "attn2" in k and ("to_k" in k or "to_v" in k):
                try:
                    t = sf.get_tensor(k)
                    cols = t.shape[-1]
                    if cols == 4096: return "Flux"
                    if cols == 2048: return "SDXL"   # SDXL cross-attn
                    if cols == 1024: return "SD 2.x"
                    if cols == 768:  return "SD 1.5"
                except Exception:
                    continue

        # fallback: ff layer size
        for k in keys:
            if "ff.net.0.proj" in k or "ff.net.0.proj.lora_up" in k:
                try:
                    t = sf.get_tensor(k)
                    rows = t.shape[0]
                    if rows >= 10240: return "Flux"
                    if rows >= 5120:  return "SDXL"
                    if rows >= 4096:  return "SD 2.x"
                    if rows >= 2816:  return "SD 1.5"
                except Exception:
                    continue

    except ImportError:
        logger.debug("[LoRA detect] safetensors not installed — shape detection skipped")
    except Exception as _e:
        logger.debug(f"[LoRA detect] shape detection failed for {fp.name}: {_e}")

    return "Unknown"


def get_current_model_arch() -> str:
    """
    ตรวจจับ architecture ของ base model ที่กำลังใช้อยู่
    Returns: "SD 1.5" | "SDXL" | "Pony" | "Flux" | "Unknown"
    """
    from core.model_config import ModelConfigManager, ModelType
    model_name = st.session_state.get("selected_model", "")
    if not model_name:
        return "Unknown"
    cfg = ModelConfigManager.get_config_by_name(model_name)
    mapping = {
        ModelType.SD15: "SD 1.5",
        ModelType.SDXL: "SDXL",
        ModelType.PONY: "Pony",
        ModelType.FLUX: "Flux",
    }
    return mapping.get(cfg.model_type, "Unknown")


def is_compatible(lora_arch: str, model_arch: str) -> bool | None:
    """
    True = ใช้ด้วยกันได้, False = ใช้ด้วยกันไม่ได้, None = ไม่แน่ใจ
    """
    if lora_arch == "Unknown" or model_arch == "Unknown":
        return None
    # Pony train บน SDXL architecture — ใช้ด้วยกันได้
    if lora_arch == "Pony" and model_arch in ("SDXL", "Pony"):
        return True
    if model_arch == "Pony" and lora_arch in ("SDXL", "Pony"):
        return True
    return lora_arch == model_arch

def clean_folder_name(folder_path):
    """ตัดเลขนำหน้าและ _ ออก (1_Anime -> Anime)"""
    if folder_path in ["Root", ".", "Root (หน้าหลัก)"]:
        return "📁 หน้าหลัก (Root)"
    parts = str(folder_path).split(os.sep)
    cleaned = [re.sub(r'^\d+_', '', p) for p in parts]
    return " / ".join(cleaned)

def get_lora_folders():
    if not LORA_DIR.exists(): return []
    folders = ["Root"]
    for item in LORA_DIR.rglob("*"):
        if item.is_dir():
            rel = str(item.relative_to(LORA_DIR))
            folders.append(rel)
    return sorted(folders)

def get_all_loras():
    loras = []
    if not LORA_DIR.exists(): return []

    # ── ดึง list ชื่อที่ถูกต้องจาก ComfyUI /object_info ────────────────────
    try:
        from core.settings_model import _get_loras as _get_comfy_loras
        _comfy_list = _get_comfy_loras()
    except Exception as _e:
        logger.debug(f"[LoRA] _get_comfy_loras suppressed: {_e}")
        _comfy_list = []

    # index: stem → comfy_name
    _stem_to_comfy: dict = {}
    for _cn in _comfy_list:
        _cn_stem = Path(_cn.replace("\\", "/")).stem
        _stem_to_comfy[_cn_stem] = _cn

    for root, dirs, files in os.walk(LORA_DIR):
        for file in files:
            file_path = Path(root) / file
            if file_path.suffix.lower() not in LORA_EXTS:
                continue
            img_path = None
            for ext in [".png", ".preview.png", ".jpg", ".jpeg"]:
                p = file_path.with_suffix(ext)
                if p.exists(): img_path = str(p); break

            meta_path = file_path.with_suffix(".json")
            metadata = {}
            if meta_path.exists():
                try:
                    with open(meta_path, "r", encoding="utf-8") as f: metadata = json.load(f)
                except Exception as e:
                    logger.warning(f"[LoRA] Failed to read metadata JSON: {e}")

            rel_folder = str(Path(root).relative_to(LORA_DIR))
            if rel_folder == ".": rel_folder = "Root"

            stem = file_path.stem

            # match กับ ComfyUI list ก่อน — ได้ชื่อที่ ComfyUI รู้จักตรงๆ
            if stem in _stem_to_comfy:
                comfy_name = _stem_to_comfy[stem]
            else:
                # fallback เมื่อ ComfyUI offline
                comfy_name = file if rel_folder == "Root" else f"{rel_folder}/{file}"

            loras.append({
                "name": comfy_name, "path": str(file_path),
                "size_mb": round(file_path.stat().st_size / (1024 * 1024), 1),
                "image": img_path, "folder": rel_folder, "meta": metadata,
                "stem": stem,
                "base_model": detect_lora_base(str(file_path)),  # 🔍 architecture detection
            })
    return sorted(loras, key=lambda x: x["name"])

def save_metadata(path, data):
    try:
        with open(Path(path).with_suffix(".json"), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        st.toast("💾 บันทึกแล้ว")
        return True
    except Exception as e:
        logger.warning(f"[LoRA] Failed to save metadata: {e}")
        return False

def move_lora(path, target):
    try:
        src = Path(path)
        dst_dir = LORA_DIR if target == "Root" else LORA_DIR / target
        dst_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst_dir / src.name))
        for ext in [".png", ".preview.png", ".jpg", ".json"]:
            sc = src.with_suffix(ext)
            if sc.exists(): shutil.move(str(sc), str(dst_dir / sc.name))
        st.toast("🚚 ย้ายเสร็จสิ้น"); return True
    except Exception as e: st.error(f"Error: {e}"); return False

def save_cover(path, file):
    try:
        img = Image.open(file)
        img.save(Path(path).with_suffix(".png"), "PNG")
        st.toast("✅ รูปปกมาแล้ว"); return True
    except Exception as e:
        logger.warning(f"[LoRA] Failed to save cover image: {e}")
        return False

def delete_files(path):
    try:
        p = Path(path)
        if p.exists(): os.remove(p)
        for ext in [".png", ".preview.png", ".jpg", ".json"]:
            sc = p.with_suffix(ext)
            if sc.exists(): os.remove(sc)
        st.toast("🗑️ ลบแล้ว"); return True
    except Exception as e:
        logger.warning(f"[LoRA] Failed to delete files: {e}")
        return False

# ==========================================
# 🖥️ COMPONENT: GRID RENDERER
# ==========================================
def render_lora_grid(items, all_folder_options):
    """ฟังก์ชันวาดตาราง LoRA (ใช้ซ้ำได้)"""
    # ── Active LoRA detection ──────────────────────────────────────────
    def _lora_stem(val: str) -> str:
        """ดึงชื่อไฟล์ไม่มี extension จาก path หรือชื่อล้วนๆ"""
        return Path(val).stem if val else ""

    _active1 = _lora_stem(st.session_state.get("selected_lora", ""))
    _active2 = _lora_stem(st.session_state.get("selected_lora2", ""))

    cols = st.columns(4)
    for i, lora in enumerate(items):
        uid = get_unique_key(lora['path'], i) # Unique ID for keys
        with cols[i % 4]:
            with st.container(border=True):
                # Image
                if lora["image"]:
                    try:
                        st.image(lora["image"], use_container_width=True)
                    except Exception:
                        st.markdown("<div style='height:150px;background:rgba(255,255,255,0.05);color:#c44;display:flex;align-items:center;justify-content:center;font-size:.75rem;'>⚠️ รูปเสีย</div>", unsafe_allow_html=True)
                else:
                    st.markdown("<div style='height:150px;background:rgba(255,255,255,0.05);color:#555;display:flex;align-items:center;justify-content:center;'>No Image</div>", unsafe_allow_html=True)

                # ── Active badge ───────────────────────────────────────
                _stem = lora["stem"]
                if _stem == _active1 and _stem == _active2:
                    st.markdown("🟢 **SLOT 1** &nbsp; 🟢 **SLOT 2**", unsafe_allow_html=True)
                elif _stem == _active1:
                    st.markdown("🟢 **กำลังใช้งาน — SLOT 1**")
                elif _stem == _active2:
                    st.markdown("🔵 **กำลังใช้งาน — SLOT 2**")

                # ── Architecture badge + compat indicator ──────────────
                _arch = lora.get("base_model", "Unknown")
                _emoji, _label = _ARCH_BADGE.get(_arch, ("⬜", _arch))
                _model_arch = get_current_model_arch()
                _compat = is_compatible(_arch, _model_arch)
                if _compat is True:
                    _compat_badge = " ✅"
                elif _compat is False:
                    _compat_badge = " ❌"
                else:
                    _compat_badge = " ⚠️"
                st.caption(f"{_emoji} {_label}{_compat_badge}")

                # Title
                st.markdown(f"**{lora['name']}**")
                
                # Badge info
                info_txt = f"💾 {lora['size_mb']}MB"
                if lora.get("meta", {}).get("trigger"): info_txt += " | 🔑 มี Trigger"
                st.caption(info_txt)

                # Tools
                with st.expander("⚙️ จัดการ"):
                    t1, t2, t3 = st.tabs(["📝", "🖼️", "🚚"])
                    
                    # Metadata
                    with t1:
                        m_url = st.text_input("URL", lora["meta"].get("url",""), key=f"u_{uid}")
                        m_trig = st.text_input("Trigger", lora["meta"].get("trigger",""), key=f"t_{uid}")
                        if st.button("บันทึก", key=f"s_{uid}"):
                            save_metadata(lora["path"], {"url": m_url, "trigger": m_trig})
                            st.rerun()
                    
                    # Image
                    with t2:
                        up = st.file_uploader("รูปปก", ["png","jpg"], key=f"im_{uid}")
                        if up: 
                            if save_cover(lora["path"], up): st.rerun()
                        st.link_button("🔍 Google", f"https://www.google.com/search?q={lora['stem']}+lora+civitai&tbm=isch")

                    # Move/Delete
                    with t3:
                        # กรอง folder ปัจจุบันออก ป้องกันย้ายไปที่เดิม
                        _other_folders = [f for f in all_folder_options if f != lora["folder"]]
                        folder_clean_map = {clean_folder_name(f): f for f in _other_folders}
                        if folder_clean_map:
                            move_disp = st.selectbox("ย้ายไป:", list(folder_clean_map.keys()), key=f"m_{uid}")
                            if st.button("ย้าย", key=f"bm_{uid}"):
                                if move_lora(lora["path"], folder_clean_map[move_disp]): st.rerun()
                        else:
                            st.caption("ไม่มี folder อื่น")

                        st.divider()
                        # Confirm ก่อนลบ ป้องกันกดพลาด
                        _confirm = st.checkbox("ยืนยันการลบ", key=f"dc_{uid}")
                        if st.button("🗑️ ลบไฟล์", key=f"d_{uid}", type="primary", disabled=not _confirm):
                            if delete_files(lora["path"]): st.rerun()

# ==========================================
# 🖥️ MAIN UI
# ==========================================

st.title("🗂️ LoRA & Model Manager")

if not LORA_DIR.exists():
    st.error(f"❌ ไม่พบ {LORA_DIR}"); st.stop()

# ── Init Data ─────────────────────────────────────────────────────────────────
all_folders_raw = get_lora_folders()
folder_map      = {clean_folder_name(f): f for f in all_folders_raw}
all_items       = get_all_loras()

# ── Active state (shared ทั้งสอง tab) ────────────────────────────────────────
_active_model  = st.session_state.get("selected_model", "")
_active_lora1  = st.session_state.get("selected_lora",  "None")
_active_lora2  = st.session_state.get("selected_lora2", "None")
_stem_model    = Path(_active_model).stem if _active_model else ""
_stem_lora1    = Path(_active_lora1).stem if _active_lora1 not in ("None", "") else ""
_stem_lora2    = Path(_active_lora2).stem if _active_lora2 not in ("None", "") else ""

# ── Status bar ────────────────────────────────────────────────────────────────
_sb1, _sb2, _sb3 = st.columns(3)
with _sb1:
    st.caption(f"🖥️ Model: **{_stem_model or '—'}**")
with _sb2:
    st.caption(f"🟢 LoRA S1: **{_stem_lora1 or '—'}**")
with _sb3:
    st.caption(f"🔵 LoRA S2: **{_stem_lora2 or '—'}**")

st.markdown("---")

# ── Sidebar Filter (LoRA folders) ─────────────────────────────────────────────
with st.sidebar:
    st.markdown("---")
    st.markdown("### 📂 เลือกหมวดหมู่ LoRA")
    _folder_options = ["ทั้งหมด (แสดงแยกกลุ่ม)"] + list(folder_map.keys())
    selected_disp = st.radio("Folder", _folder_options, label_visibility="collapsed")
    st.markdown("---")
    st.markdown("### ➕ สร้างโฟลเดอร์")
    new_f = st.text_input("ชื่อ (เช่น 1_Anime)", placeholder="เช่น 1_Anime")
    if st.button("สร้าง") and new_f:
        (LORA_DIR / new_f).mkdir(exist_ok=True); st.rerun()

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab_lora, tab_model = st.tabs(["🗂️ LoRA", "🖥️ Models"])

# ══════════════════════════════════════════════════════════════════════════════
# TAB: LoRA
# ══════════════════════════════════════════════════════════════════════════════
with tab_lora:
    st.markdown(f"**พบ {len(all_items)} รายการ**")

    # ── Architecture summary bar ───────────────────────────────────────────
    _cur_arch = get_current_model_arch()
    _arch_counts: dict[str, int] = {}
    for _it in all_items:
        _a = _it.get("base_model", "Unknown")
        _arch_counts[_a] = _arch_counts.get(_a, 0) + 1

    _compat_count   = sum(1 for x in all_items if is_compatible(x.get("base_model","Unknown"), _cur_arch) is True)
    _incompat_count = sum(1 for x in all_items if is_compatible(x.get("base_model","Unknown"), _cur_arch) is False)
    _unknown_count  = sum(1 for x in all_items if is_compatible(x.get("base_model","Unknown"), _cur_arch) is None)

    with st.container(border=True):
        _ab1, _ab2, _ab3, _ab4 = st.columns(4)
        with _ab1:
            st.metric("🖥️ Base Model", _cur_arch if _cur_arch != "Unknown" else "ไม่ได้เลือก")
        with _ab2:
            st.metric("✅ ตรงกัน", _compat_count)
        with _ab3:
            st.metric("❌ ไม่ตรง", _incompat_count)
        with _ab4:
            st.metric("⚠️ ไม่ทราบ", _unknown_count)

        # breakdown by arch
        _badge_parts = [f"{_ARCH_BADGE.get(a,('⬜',a))[0]} {a}: {n}" for a, n in sorted(_arch_counts.items())]
        st.caption("  ·  ".join(_badge_parts))

    st.markdown("---")

    # ── Controls row ──────────────────────────────────────────────────────────
    _cf1, _cf2, _cf3 = st.columns([3, 2, 1])
    with _cf1:
        _search = st.text_input("🔍 ค้นหา (ชื่อ, trigger)", "", key="lora_search")
    with _cf2:
        _arch_options = ["ทั้งหมด"] + \
                        sorted(set(x.get("base_model","Unknown") for x in all_items))
        _arch_filter = st.selectbox(
            "🔍 Filter by arch", _arch_options,
            key="lora_arch_filter", label_visibility="collapsed",
        )
    with _cf3:
        _lora_view = st.radio(
            "มุมมอง", ["🃏 Card", "🔲 Icon"],
            horizontal=True, key="lora_view_tab",
            index=1, label_visibility="collapsed",
        )

    # ── Hide-incompatible toggle ───────────────────────────────────────────────
    _has_model = _cur_arch != "Unknown"

    # FIX: ใช้ request-flag pattern — set flag ก่อน widget instantiate
    # เพื่อหลีกเลี่ยง StreamlitAPIException (cannot modify widget key after instantiation)
    if st.session_state.pop("_req_lora_show_all", False):
        st.session_state["lora_show_all"] = True

    # กำหนด default ครั้งแรก (ถ้ายังไม่มีค่าใน session)
    if "lora_show_all" not in st.session_state:
        st.session_state["lora_show_all"] = not _has_model

    _hc1, _hc2 = st.columns([5, 2])
    with _hc1:
        if not _has_model:
            st.caption("⚠️ ยังไม่ได้เลือก Model — ไปเลือก Model ใน Settings เพื่อเปิด auto-filter")
    with _hc2:
        _show_all = st.toggle(
            "👁️ แสดงทั้งหมด",
            key="lora_show_all",
            help="ปิด = ซ่อน LoRA ที่ไม่ตรงกับ Model ปัจจุบัน  |  เปิด = แสดงทุก LoRA",
        )

    st.markdown("---")

    # ── Apply filters ─────────────────────────────────────────────────────────
    _filtered = all_items

    # 1. ซ่อน LoRA ที่ไม่ตรงและ Unknown — แสดงเฉพาะที่ตรวจแล้วว่าตรงแน่ๆ เท่านั้น
    if not _show_all and _has_model:
        _filtered = [
            x for x in _filtered
            if is_compatible(x.get("base_model", "Unknown"), _cur_arch) is True
        ]

    # 2. Search
    if _search:
        _s = _search.lower()
        _filtered = [
            x for x in _filtered
            if _s in x["name"].lower()
            or _s in x.get("meta", {}).get("trigger", "").lower()
        ]

    # 3. Arch dropdown filter
    if _arch_filter != "ทั้งหมด":
        _filtered = [x for x in _filtered if x.get("base_model", "Unknown") == _arch_filter]

    # ── Status / hidden-count banner ──────────────────────────────────────────
    _hidden_total = _incompat_count + _unknown_count
    if not _show_all and _has_model and _hidden_total > 0:
        _hb1, _hb2 = st.columns([5, 2])
        with _hb1:
            _parts = []
            if _incompat_count: _parts.append(f"**{_incompat_count}** ไม่ตรง")
            if _unknown_count:  _parts.append(f"**{_unknown_count}** ตรวจไม่ได้")
            st.warning(
                f"🙈 ซ่อน {' + '.join(_parts)} กับ **{_cur_arch}** ไว้ "
                f"— เปิด **แสดงทั้งหมด** เพื่อดู"
            )
        with _hb2:
            if st.button("👁️ แสดงทั้งหมด", key="btn_show_all_incompat", use_container_width=True):
                st.session_state["_req_lora_show_all"] = True
                st.rerun()

    st.caption(f"แสดง {len(_filtered)} / {len(all_items)} รายการ")

    # ── Callbacks แยก S1 / S2 ────────────────────────────────────────────────
    def _pick_s1(stem: str, name: str) -> None:
        """กด S1 = toggle: ถ้า active อยู่ให้ deselect, ถ้าไม่ active ให้เลือก"""
        cur = st.session_state.get("selected_lora", "None")
        cur_stem = Path(cur).stem if cur not in ("None", "") else ""
        if cur_stem == stem:
            st.session_state["selected_lora"] = "None"   # deselect
        else:
            st.session_state["selected_lora"] = name      # select
        st.rerun()

    def _pick_s2(stem: str, name: str) -> None:
        """กด S2 = toggle: ถ้า active อยู่ให้ deselect, ถ้าไม่ active ให้เลือก"""
        cur = st.session_state.get("selected_lora2", "None")
        cur_stem = Path(cur).stem if cur not in ("None", "") else ""
        if cur_stem == stem:
            st.session_state["selected_lora2"] = "None"  # deselect
        else:
            st.session_state["selected_lora2"] = name     # select
        st.rerun()

    # ── Icon mode ─────────────────────────────────────────────────────────────
    if _lora_view == "🔲 Icon":
        if "ทั้งหมด" in selected_disp and not _search:
            for _folder in sorted(set(x["folder"] for x in _filtered)):
                _fitems = [x for x in _filtered if x["folder"] == _folder]
                if not _fitems: continue
                st.markdown(f"#### 📂 {clean_folder_name(_folder)} ({len(_fitems)})")
                render_model_icon_grid(
                    _fitems,
                    current_stem=_stem_lora1,
                    current_stem2=_stem_lora2,
                    key_prefix=f"li_{_folder}",
                    on_select_s1=_pick_s1,
                    on_select_s2=_pick_s2,
                )
                st.markdown("---")
        else:
            _show = _filtered if "ทั้งหมด" in selected_disp else [
                x for x in _filtered if x["folder"] == folder_map.get(selected_disp, "")
            ]
            if not _show:
                st.info("ว่างเปล่า...")
            else:
                render_model_icon_grid(
                    _show,
                    current_stem=_stem_lora1,
                    current_stem2=_stem_lora2,
                    key_prefix="li_single",
                    on_select_s1=_pick_s1,
                    on_select_s2=_pick_s2,
                )

    # ── Card mode ─────────────────────────────────────────────────────────────
    else:
        if "ทั้งหมด" in selected_disp and not _search:
            for _folder in sorted(set(x["folder"] for x in _filtered)):
                _fitems = [x for x in _filtered if x["folder"] == _folder]
                if not _fitems: continue
                st.markdown(f"#### 📂 {clean_folder_name(_folder)} ({len(_fitems)})")
                render_lora_grid(_fitems, all_folders_raw)
                st.markdown("---")
        else:
            _show = _filtered if "ทั้งหมด" in selected_disp else [
                x for x in _filtered if x["folder"] == folder_map.get(selected_disp, "")
            ]
            if not _show:
                st.info("ว่างเปล่า...")
            else:
                render_lora_grid(_show, all_folders_raw)

# ══════════════════════════════════════════════════════════════════════════════
# TAB: Models (Checkpoints)
# ══════════════════════════════════════════════════════════════════════════════
with tab_model:
    _mdl_items = get_model_preview_data()

    if not _mdl_items:
        st.info("ไม่พบ Checkpoint ใน ComfyUI — ตรวจสอบ path ใน Settings")
    else:
        st.markdown(f"**พบ {len(_mdl_items)} Checkpoint**")

        # Search
        _mdl_search = st.text_input("🔍 ค้นหา Checkpoint", "", key="mdl_search")
        if _mdl_search:
            _ms = _mdl_search.lower()
            _mdl_items = [m for m in _mdl_items if _ms in m["stem"].lower()]

        # View toggle
        _mv1, _mv2 = st.columns([5, 1])
        with _mv2:
            _mdl_view = st.radio(
                "มุมมอง", ["🃏 Card", "🔲 Icon"],
                horizontal=True, key="mdl_view_tab",
                index=1,
                label_visibility="collapsed",
            )

        st.markdown("---")

        # ── Select callback ───────────────────────────────────────────────────
        def _pick_model(stem: str, name: str) -> None:
            st.session_state["selected_model"] = name
            _apply_model_preset(name)
            st.rerun()

        # ── Icon mode ─────────────────────────────────────────────────────────
        if _mdl_view == "🔲 Icon":
            render_model_icon_grid(
                _mdl_items,
                current_stem=_stem_model,
                key_prefix="mdl_icon",
                on_select=_pick_model,
            )

        # ── Card mode ─────────────────────────────────────────────────────────
        else:
            _mc = st.columns(4)
            for _mi, _mdl in enumerate(_mdl_items):
                with _mc[_mi % 4]:
                    with st.container(border=True):
                        if _mdl["image"]:
                            st.image(_mdl["image"], use_container_width=True)
                        else:
                            st.markdown(
                                "<div style='height:140px;background:rgba(255,255,255,0.04);"
                                "display:flex;align-items:center;justify-content:center;"
                                "color:#555;font-size:.75rem;border-radius:6px;'>No Preview</div>",
                                unsafe_allow_html=True,
                            )
                        if _mdl["stem"] == _stem_model:
                            st.markdown("🟢 **กำลังใช้งาน**")
                        st.caption(f"**{_mdl['stem']}**")
                        st.caption(f"💾 {_mdl['size_mb']} MB | 📁 {_mdl['folder']}")
                        if st.button("เลือก", key=f"mdl_card_{_mi}", use_container_width=True):
                            _pick_model(_mdl["stem"], _mdl["name"])

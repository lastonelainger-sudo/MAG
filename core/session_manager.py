"""
Session Manager - Persistence Layer
VERSION: V83.0

Fix Log:
- V80 → V81: เพิ่ม SK constants class — แทน hardcode string ทั่วโค้ด
- V81 → V82: เพิ่ม AppStateManager — centralize init_defaults, get, set, clear_tags
- V82 → V83: รองรับ enhanced tags ใน save/load (SELECTED_TAGS_ENHANCED)

Breaking changes:
- V81: ไฟล์ที่ใช้ string keys โดยตรงควรเปลี่ยนมาใช้ SK.<CONSTANT>
- V82: AppStateManager.DEFAULTS แยกออกจาก SessionManager.DEFAULTS
       (SessionManager.DEFAULTS extends AppStateManager.DEFAULTS)
"""

import json
import random
import streamlit as st
from typing import Any, Dict, List, Set, Tuple
from core.paths import get_data_dir
from core.logger import get_logger

logger = get_logger()

class SK:
    """
    Session Key constants — ใช้แทนการ hardcode string ทั่วโค้ด

    ตัวอย่างการใช้งาน:
        # แบบเดิม (เสี่ยง typo ไม่รู้ตัว)
        st.session_state["selected_model"] = "mymodel"

        # แบบใหม่ (IDE autocomplete + refactor-safe)
        st.session_state[SK.SELECTED_MODEL] = "mymodel"

    หมายเหตุ:
        - keys ที่นี่ต้องตรงกับ SETTINGS_KEYS และ TAGS_KEYS ใน core/persist.py
        - เพิ่ม key ใหม่ที่นี่พร้อมกับเพิ่มใน persist.py เสมอ
    """

    # ── Generation params ─────────────────────────────────────────────
    WIDTH           = "width"
    HEIGHT          = "height"
    STEPS           = "steps"
    CFG             = "cfg"
    SEED            = "seed"
    CLIP_SKIP       = "clip_skip"
    BATCH_SIZE      = "batch_size"
    SAMPLER         = "sampler"
    SCHEDULER       = "scheduler"

    # ── Model & LoRA ──────────────────────────────────────────────────
    SELECTED_MODEL  = "selected_model"
    SELECTED_LORA   = "selected_lora"
    SELECTED_LORA2  = "selected_lora2"
    SELECTED_LORA3  = "selected_lora3"
    LORA_STRENGTH   = "lora_strength"
    LORA_STRENGTH2  = "lora_strength2"
    LORA_STRENGTH3  = "lora_strength3"

    # ── Feature toggles ───────────────────────────────────────────────
    ENABLE_PONY_MODE    = "enable_pony_mode"
    ENABLE_GENDER_GUARD = "enable_gender_guard"
    ENABLE_ANATOMY_FIX  = "enable_anatomy_fix"
    ENABLE_ANTI_DEFECT  = "enable_anti_defect"
    ENABLE_UPSCALE      = "enable_upscale"
    UPSCALE_METHOD      = "upscale_method"
    AUTO_QUALITY_BOOST  = "auto_quality_boost"

    # ── AI inject toggles ─────────────────────────────────────────────
    AI_INJECT_QUALITY       = "ai_inject_quality"
    AI_INJECT_RATING        = "ai_inject_rating"
    AI_INJECT_PONY_SCORE_NEG = "ai_inject_pony_score_neg"
    AI_INJECT_BODY_SEP      = "ai_inject_body_sep"
    AI_INJECT_SOLO_BLOCK    = "ai_inject_solo_block"
    AI_INJECT_GENDER_NEG    = "ai_inject_gender_neg"
    AI_INJECT_BELLY_NEG     = "ai_inject_belly_neg"

    # ── ComfyUI ───────────────────────────────────────────────────────
    COMFY_HOST          = "comfy_host"
    COMFY_PORT          = "comfy_port"
    COMFYUI_ROOT_PATH   = "comfyui_root_path"

    # ── Tags Studio — global ──────────────────────────────────────────
    SP_QUALITY          = "sp_quality"
    SP_CUSTOM_QUAL      = "sp_custom_qual"
    SP_CAMERA           = "sp_camera"
    SP_NEG_PRESETS      = "sp_neg_presets"
    SP_CUSTOM_NEG       = "sp_custom_neg"
    SP_NEG              = "sp_neg"
    SP_EXTRA            = "sp_extra"
    SP_AUTO_SEND        = "sp_auto_send"
    SP_SCENE_TAGS       = "sp_scene_tags"
    SP_SHARED_ACTION_TAGS = "sp_shared_action_tags"
    SP_NUM_CHARS        = "sp_num_chars"
    SP_ACTIVE_CHAR      = "sp_active_char"
    SP_MAIN_CHAR        = "sp_main_char"
    SP_GLOBAL_RATING    = "sp_global_rating"
    SP_PRIVACY_MODE     = "sp_privacy_mode"
    SP_VIEW_TAB         = "sp_view_tab"
    SP_FAVORITES        = "sp_favorites"
    SP_PRESETS          = "sp_presets"
    SP_INTERACTION_MAP  = "sp_interaction_map"
    SP_CHAR_ROLES       = "sp_char_roles"
    SP_FEMALE_SOFTNESS_NEG = "sp_female_softness_neg"

    # ── Prompt ────────────────────────────────────────────────────────
    BASE_POSITIVE_PROMPT    = "base_positive_prompt"
    BASE_NEGATIVE_PROMPT    = "base_negative_prompt"
    SELECTED_TAGS_ENHANCED  = "selected_tags_enhanced"
    SELECTED_TAGS           = "selected_tags"
    GEN_PROMPT              = "gen_prompt"
    GEN_NEGATIVE            = "gen_negative"

    # ── Style & mode ──────────────────────────────────────────────────
    ART_STYLE           = "art_style"
    GENERATION_MODE     = "generation_mode"
    INPUT_MODE          = "input_mode"
    SMART_CONFIG_PRESET = "smart_config_preset"
    GENDER_MODE         = "gender_mode"
    SOLO_GENDER         = "solo_gender"
    COUPLE_TYPE         = "couple_type"
    GROUP_TYPE          = "group_type"

    # ── Tag weights & favorites ───────────────────────────────────────
    TAG_WEIGHTS     = "tag_weights"
    FAVORITE_TAGS   = "favorite_tags"

    # ── Runtime (ไม่ persist) ─────────────────────────────────────────
    IS_PROCESSING       = "is_processing"
    PROCESSING_STEP     = "processing_step"
    LAST_USED_SEED      = "last_used_seed"

    # ── Per-character key helpers ─────────────────────────────────────
    @staticmethod
    def char_tags(i: int) -> str:         return f"c{i}_tags"
    @staticmethod
    def char_gender(i: int) -> str:       return f"c{i}_gender"
    @staticmethod
    def char_rating(i: int) -> str:       return f"c{i}_rating"
    @staticmethod
    def char_domain(i: int) -> str:       return f"c{i}_domain"
    @staticmethod
    def char_category(i: int) -> str:     return f"c{i}_category"
    @staticmethod
    def char_mode(i: int) -> str:         return f"c{i}_mode"
    @staticmethod
    def char_active_archs(i: int) -> str: return f"c{i}_active_archs"
    @staticmethod
    def char_arch_owned(i: int) -> str:   return f"c{i}_arch_owned"
    @staticmethod
    def char_user_tags(i: int) -> str:    return f"c{i}_user_tags"



# ── AppStateManager — merged from state_manager.py ───────────────────────────
# เดิม: core/state_manager.py — ย้ายมารวมเพื่อลดไฟล์ที่ทำงานซ้ำกัน

class AppStateManager:
    """Centralized state management for the entire application"""
    
    # เหลือเฉพาะ runtime/transient keys ที่ persist.py ไม่บันทึก
    # generation params, model, lora, enable_* ฯลฯ อยู่ใน persist.py แล้ว
    DEFAULTS = {
        # === Runtime session state (reset ทุก session) ===
        "_app_is_loading":          False,
        "_generation_in_progress":  False,
        "_last_clear_timestamp":    0,

        # === Tags runtime (rebuilt ทุก session จาก c{i}_tags) ===
        "selected_tags":            [],
        "selected_negative_tags":   [],
        "user_description":         "",
        "gen_prompt":               "",
        "gen_negative":             "",
        "negative_tags_enhanced":   [],
        "final_prompt_enhanced":    "",
        "final_negative_prompt_enhanced": "",

        # === Profile runtime (rebuilt จาก active_profile + tags) ===
        "active_profile":       "❌ ไม่ใช้",
        "auto_tags_positive":   [],
        "auto_tags_negative":   [],
        "user_tags_positive":   [],
        "user_tags_negative":   [],

        # === UI display prefs (ไม่ persist — reset to default ทุก session) ===
        "show_tags_panel":  True,
        "compact_mode":     False,
        "show_tooltips":    True,
    }

    @staticmethod
    def init_defaults() -> None:
        """Initialize all default values if not present"""
        for key, value in AppStateManager.DEFAULTS.items():
            if key not in st.session_state:
                st.session_state[key] = value

    @staticmethod
    def get(key: str, default: Any = None) -> Any:
        """Get value from session state with optional default"""
        return st.session_state.get(key, default)
    
    @staticmethod
    def set(key: str, value: Any) -> None:
        """Set value in session state"""
        st.session_state[key] = value

    @staticmethod
    def update_from_widget(key: str, widget_key: str) -> None:
        """Update state from widget value"""
        if widget_key in st.session_state:
            st.session_state[key] = st.session_state[widget_key]
    
    @staticmethod
    def clear_tags() -> None:
        """Clear all tag selections"""
        import time
        st.session_state["selected_tags"] = []
        st.session_state["selected_negative_tags"] = []
        st.session_state["user_tags_positive"] = []
        st.session_state["user_tags_negative"] = []
        st.session_state["auto_tags_positive"] = []
        st.session_state["auto_tags_negative"] = []
        st.session_state["selected_tags_enhanced"] = []
        st.session_state["negative_tags_enhanced"] = []
        st.session_state["final_prompt_enhanced"] = ""
        st.session_state["final_negative_prompt_enhanced"] = ""
        st.session_state["active_profile"] = "❌ ไม่ใช้"
        st.session_state["_last_clear_timestamp"] = time.time()
    
    @staticmethod
    def get_tag_count() -> Tuple[int, int]:
        """Get count of positive and negative tags"""
        pos = len(st.session_state.get("selected_tags", []))
        neg = len(st.session_state.get("selected_negative_tags", []))
        return pos, neg
    
    @staticmethod
    def sync_enhanced_tags() -> None:
        """
        ✅ NEW: Sync enhanced tags to main tags system
        """
        # Sync positive tags
        enhanced_pos = st.session_state.get("selected_tags_enhanced", [])
        if enhanced_pos:
            st.session_state["selected_tags"] = enhanced_pos
            st.session_state["gen_prompt"] = ", ".join(enhanced_pos)
        
        # Sync negative tags
        enhanced_neg = st.session_state.get("negative_tags_enhanced", [])
        if enhanced_neg:
            st.session_state["selected_negative_tags"] = enhanced_neg
            st.session_state["gen_negative"] = ", ".join(enhanced_neg)
    
    @staticmethod
    def get_all_tags() -> Dict[str, List[str]]:
        """
        ✅ NEW: ดึง tags ทั้งหมดจากทุก source
        
        Returns:
            Dict with keys: 'positive', 'negative'
        
        Note:
            Enhanced tags มี priority สูงสุด — ถ้า enhanced มีข้อมูลแล้ว
            จะไม่รวม legacy selected_tags เพื่อป้องกัน double-count
            หลังจาก sync_enhanced_tags() ถูกเรียก
        """
        all_positive = []
        all_negative = []

        enhanced_pos = st.session_state.get("selected_tags_enhanced", [])
        enhanced_neg = st.session_state.get("negative_tags_enhanced", [])

        if enhanced_pos:
            # Enhanced system มีข้อมูล — ใช้ enhanced เป็น source of truth
            all_positive.extend(enhanced_pos)
        else:
            # Fallback: legacy system
            all_positive.extend(st.session_state.get("selected_tags", []))
            all_positive.extend(st.session_state.get("auto_tags_positive", []))
            all_positive.extend(st.session_state.get("user_tags_positive", []))

        if enhanced_neg:
            all_negative.extend(enhanced_neg)
        else:
            all_negative.extend(st.session_state.get("selected_negative_tags", []))
            all_negative.extend(st.session_state.get("auto_tags_negative", []))
            all_negative.extend(st.session_state.get("user_tags_negative", []))

        # Remove duplicates while preserving order
        all_positive = list(dict.fromkeys(all_positive))
        all_negative = list(dict.fromkeys(all_negative))

        return {
            "positive": all_positive,
            "negative": all_negative
        }

# Global instance
state_manager = AppStateManager()


# รวม persistence layer เหลือระบบเดียว — persist.py คือ source of truth ทั้งหมด
# user_settings.json  → generation params, lora 1-3, tag_weights, favorite_tags,
#                        art_style, generation_mode, sc_scripts, sc_prompt_flags
# tags_studio_state.json → sp_* tags state, c{i}_* chars, selected_tags_enhanced
#
# user_session.json ถูกยกเลิก — SessionManager.save()/load() delegate ไป persist.py
# ทั้งหมด ไม่เขียนไฟล์แยกอีกต่อไป
#
# ⚠️ Runtime-only (ไม่บันทึก): is_processing, processing_step, _gen_prompt_id,
#    selected_tags, selected_negative_tags, gen_prompt, gen_negative,
#    active_profile, auto_tags_*/user_tags_* (rebuilt each session)


class SessionManager:
    """Handles persistence of user session data.

    ── Architecture (v2) ──────────────────────────────────────────────
    persist.py  → source of truth สำหรับ generation params + tags state
                  บันทึกลง user_settings.json + tags_studio_state.json
    SessionManager → delegate shared keys ไปยัง persist.py
                     บันทึกเฉพาะ SM_ONLY_KEYS ลง user_session.json
    ──────────────────────────────────────────────────────────────────
    """

    DOCS_DIR = get_data_dir()
    SESSION_FILE = DOCS_DIR / "user_session.json"

    # DEFAULTS เหลือเฉพาะ keys ที่ persist.py ไม่มี (runtime + SM-specific)
    # persist.py เป็น source of truth สำหรับ generation params, sp_*, sc_scripts ฯลฯ
    # SM.init_state() apply defaults เหล่านี้ก่อน แล้ว persist.load() override ด้วยค่าที่บันทึกไว้
    DEFAULTS = AppStateManager.DEFAULTS.copy()
    DEFAULTS.update({
        # ── Runtime state (ไม่บันทึก ─ reset ทุก session) ──────────────
        "is_processing":    False,
        "processing_step":  "",
        "_gen_prompt_id":   None,
        "last_input_mode":  "tags",
        "hist_lb_idx":      None,
        # ── UI transient state (ไม่บันทึก) ──────────────────────────────
        "sp_any_nsfw":          False,
        "sp_auto_send_input":   "",
        "sp_mode_auto":         True,
        "sp_mode_preview":      False,
        "sp_female_softness_neg_input": "",
        "sp_neg_settings":      "",
        "sp_search":            "",
        # ── Scripts UI state (ไม่บันทึก) ─────────────────────────────────
        "sc_sel_id":        None,
        "sc_filter":        "all",
        "sc_search":        "",
        "sc_edit_mode":     False,
        "sc_load_stats":    {},
        # ── SM-specific (persist ไม่มี ─ ใช้ comfy_host/comfy_port แทน) ─
        "comfyui_path":         "",
        "comfyui_url":          "http://127.0.0.1:8188",
        "auto_start_comfyui":   False,
        "auto_save_session":    True,
        # ── sp_char_roles อยู่ใน persist TAGS_KEYS แล้ว ─────────────────
        "sp_char_roles":    {},
    })

    @staticmethod
    def init_state() -> None:
        """Initialize session state with defaults, then load all persisted data."""
        try:
            SessionManager.DOCS_DIR.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            logger.warning(f"[SessionManager] DOCS_DIR mkdir failed: {e}", exc_info=True)

        # 1. Apply defaults for missing keys
        for key, value in SessionManager.DEFAULTS.items():
            if key not in st.session_state:
                st.session_state[key] = value

        # 2. Load all state (delegates to persist.py for shared keys)
        SessionManager.load()

        # 3. Generate random seed if still -1 after load
        if st.session_state.get("seed", -1) == -1:
            import random
            st.session_state["seed"] = random.randint(1, 9999999999)

    @staticmethod
    def load() -> None:
        """Load all persisted state.

        shared keys → persist.load() (user_settings.json + tags_studio_state.json)
        SM-only keys → user_session.json
        """
        # ── Shared keys via persist.py ────────────────────────────────
        try:
            import core.persist as _persist
            _persist.load()
        except Exception as e:
            logger.warning(f"[SessionManager] persist.load() failed: {e}", exc_info=True)

        # ── SM-only keys via user_session.json ────────────────────────
        # ลบ user_session.json reading — persist.load() จัดการแล้วข้างบน
        # backward compat: ถ้า user_session.json ยังมีอยู่ อ่าน tag_weights/favorite_tags
        # ครั้งเดียวแล้วทิ้ง (ไม่เขียนกลับอีก)
        _legacy = SessionManager.DOCS_DIR / "user_session.json"
        if _legacy.exists():
            try:
                with open(_legacy, "r", encoding="utf-8") as _f:
                    _legacy_data = json.load(_f)
                for _k in ("tag_weights", "favorite_tags"):
                    if _k in _legacy_data and not st.session_state.get(_k):
                        st.session_state[_k] = _legacy_data[_k]
            except Exception as _e:
                import logging as _logging
                _logging.getLogger(__name__).debug(f"[SessionManager] legacy data migration suppressed: {_e}")

    @staticmethod
    def save() -> None:
        """Save all persisted state — delegate ทั้งหมดไป persist.py ไม่เขียน user_session.json อีกต่อไป ระบบ persist เหลือแค่ที่เดียว
        """
        try:
            import core.persist as _persist
            _persist.save_settings()
            _persist.save_tags_state()
        except Exception as e:
            logger.warning(f"[SessionManager] save failed: {e}", exc_info=True)

    @staticmethod
    def update_from_widget(state_key: str, widget_key: str) -> None:
        """Update state from widget and save"""
        if widget_key in st.session_state:
            st.session_state[state_key] = st.session_state[widget_key]
            SessionManager.save()

    # === Tag Weight Management ===
    @staticmethod
    def set_tag_weight(tag: str, weight: float) -> None:
        """Set weight for a specific tag"""
        if "tag_weights" not in st.session_state:
            st.session_state.tag_weights = {}
        st.session_state.tag_weights[tag] = weight
        SessionManager.save()

    @staticmethod
    def get_tag_weight(tag: str) -> float:
        """Get weight for a specific tag"""
        return st.session_state.get("tag_weights", {}).get(tag, 1.0)

    # === Favorite Tags ===
    @staticmethod
    def toggle_favorite(tag: str) -> None:
        """Toggle tag favorite status"""
        favs = st.session_state.get('favorite_tags', [])
        if tag in favs:
            favs.remove(tag)
        else:
            favs.append(tag)
        st.session_state.favorite_tags = favs
        SessionManager.save()

    @staticmethod
    def is_favorite(tag: str) -> bool:
        """Check if tag is favorite"""
        return tag in st.session_state.get('favorite_tags', [])

    # === LoRA Lock Management ===
    @staticmethod
    def toggle_lora_lock(slot: int) -> None:
        """Toggle LoRA lock for specific slot"""
        key = f"lora_{slot}_locked"
        st.session_state[key] = not st.session_state.get(key, False)
        SessionManager.save()

    @staticmethod
    def is_lora_locked(slot: int) -> bool:
        """Check if LoRA slot is locked"""
        return st.session_state.get(f"lora_{slot}_locked", False)

    # === Clear Functions ===
    @staticmethod
    def clear_input_only() -> None:
        """Clear only user input prompts"""
        st.session_state.gen_prompt = ""
        st.session_state.user_description = ""
        SessionManager.save()

    @staticmethod
    def clear_all_tags() -> None:
        """Clear all tag selections"""
        st.session_state.selected_tags = []
        st.session_state.selected_negative_tags = []
        st.session_state.auto_tags_positive = []
        st.session_state.auto_tags_negative = []
        st.session_state.user_tags_positive = []
        st.session_state.user_tags_negative = []
        st.session_state.selected_tags_enhanced = []
        st.session_state.negative_tags_enhanced = []
        st.session_state.final_prompt_enhanced = ""
        st.session_state.final_negative_prompt_enhanced = ""
        st.session_state.active_profile = "❌ ไม่ใช้"
        SessionManager.save()

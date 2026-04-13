# 📑 VERSION: 1.0.0 — Merged: core/paths/ folder (7 files → 1)
# 📅 UPDATED: 2026-02-18
"""
core/paths.py — Path management สำหรับทั้งโปรเจค

Sections:
  A. Base Paths        — root, data, outputs, logs, cache dirs
  B. File Paths        — loras, history db, specific files
  C. Smart Paths       — auto-detect path ตาม environment
  D. Auto Path         — read/write path config
  E. Migration         — ย้าย legacy files
  F. Path Utils        — ensure_dir, validate, fallback helpers
  G. Convenience API   — get_*_dir() functions ทั้งหมด
"""

import os
import json
import shutil
import logging
from pathlib import Path
from typing import Optional, Dict, List, Tuple

logger = logging.getLogger(__name__)


# ════════════════════════════════════════════
# A. BASE PATHS
# ════════════════════════════════════════════

def _initialize_base_dir() -> Path:
    """หา project root จาก env หรือ folder ที่เป็นไปได้"""
    env_path = os.environ.get("AI_STUDIO_BASE")
    if env_path and Path(env_path).exists():
        return Path(env_path)
    candidates = [
        Path.home() / "Documents" / "AI_Studio_Workspace",
        Path.home() / "AI_Studio",
        Path(__file__).parents[2],
    ]
    for c in candidates:
        if c.exists():
            return c
    default = Path.home() / "Documents" / "AI_Studio_Workspace"
    default.mkdir(parents=True, exist_ok=True)
    return default


_BASE_DIR: Path = _initialize_base_dir()


class DirectoryConfig:
    """Config object สำหรับ directory paths ทั้งหมด"""
    def __init__(self, base: Path) -> None:
        self.base       = base
        self.data       = base / "data"
        self.outputs    = base / "outputs"
        self.logs       = base / "logs"
        self.cache      = base / ".cache"
        self.thumbnails = base / ".cache" / "thumbnails"
        self.controlnet = base / ".cache" / "controlnet"
        self.presets    = base / "presets"
        for d in [self.outputs, self.logs, self.cache, self.presets]:
            d.mkdir(parents=True, exist_ok=True)


_DIR_CONFIG: Optional[DirectoryConfig] = None


class FilePaths:
    """ตำแหน่งไฟล์ specific ทั้งหมด"""
    def __init__(self, base: Path) -> None:
        self.user_settings   = base / "user_settings.json"
        self.user_presets    = base / "presets" / "user_presets.json"
        self.theme_config    = base / "theme_config.json"
        self.history_db      = base / "history.db"
        self.workflow_api    = base / "workflow_api.json"
        self.positive_prompt = base / "prompts" / "positive.json"
        self.negative_prompt = base / "prompts" / "negative.json"
        self.batch_templates = base / "batch_templates.json"
        self.lora_database   = base / "data" / "loras.db"
        self.log_file        = base / "logs" / "app.log"


_FILE_PATHS: Optional[FilePaths] = None


def _get_file_paths() -> FilePaths:
    global _FILE_PATHS
    if _FILE_PATHS is None:
        _FILE_PATHS = FilePaths(_BASE_DIR)
    return _FILE_PATHS




_DIR_CONFIG: Optional[DirectoryConfig] = None


def get_path_config() -> DirectoryConfig:
    global _DIR_CONFIG
    if _DIR_CONFIG is None:
        _DIR_CONFIG = DirectoryConfig(_BASE_DIR)
    return _DIR_CONFIG


def get_base_path() -> Path:
    return _BASE_DIR

def get_data_dir() -> Path:
    return get_path_config().data

def get_outputs_dir() -> Path:
    d = get_path_config().outputs
    d.mkdir(parents=True, exist_ok=True)
    return d

# BUG-05 FIX: ลบ _FILE_PATHS ซ้ำและ _get_file_paths() ซ้ำที่ถูก define ที่ line 118-125 นี้
# (ประกาศ + implementation จริงอยู่ที่ด้านบนแล้ว)


def get_loras_dir() -> Path:
    """คืน path โฟลเดอร์ LoRA (ComfyUI) — อ่านจาก session_state ก่อน, fallback หลายตำแหน่ง"""
    # ใช้ st.session_state flat schema แทน ConfigManager nested schema
    # เพื่อให้สอดคล้องกับ persist.py (ป้องกัน schema conflict)
    try:
        import streamlit as st
        comfy_path = st.session_state.get("comfyui_root_path", "")
        if comfy_path:
            candidate = Path(comfy_path) / "models" / "loras"
            if candidate.exists():
                return candidate
    except Exception:
        pass

    # 2. Fallback candidates — common install locations (Windows + Linux/Mac)
    candidates = [
        Path(r"C:\ComfyUI_windows_portable\ComfyUI\models\loras"),  # default portable
        Path(r"C:\ComfyUI\models\loras"),
        Path(r"C:\AI\ComfyUI\models\loras"),
        Path(r"D:\ComfyUI_windows_portable\ComfyUI\models\loras"),
        Path(r"D:\ComfyUI\models\loras"),
        Path.home() / "ComfyUI" / "models" / "loras",                # Linux/Mac
        Path.home() / "comfyui" / "models" / "loras",
        Path("/opt/ComfyUI/models/loras"),                            # server install
    ]
    for c in candidates:
        if c.exists():
            return c
    return Path("loras")

def get_history_db() -> Path:
    return _get_file_paths().history_db

def get_log_file() -> Path:
    return _get_file_paths().log_file

def get_batch_templates_file() -> Path:
    return _get_file_paths().batch_templates

def get_data_path(filename: str) -> Path:
    return get_data_dir() / filename

def get_template_file(name: str = "workflow_api.json") -> Path:
    return _BASE_DIR / name

def get_user_file(filename: str) -> Path:
    return _BASE_DIR / filename

def get_user_presets_path() -> Path:
    return _get_file_paths().user_presets

def get_theme_config_file() -> Path:
    return _get_file_paths().theme_config


_PATH_CONFIG_FILE = _BASE_DIR / "path_config.json"





__all__ = [
    # classes
    "DirectoryConfig", "FilePaths",
    # directory getters
    "get_path_config", "get_base_path",
    "get_data_dir", "get_outputs_dir",
    # file / path getters
    "get_loras_dir", "get_history_db", "get_log_file",
    "get_batch_templates_file",
    "get_data_path", "get_template_file", "get_user_file",
    "get_user_presets_path",
    "get_theme_config_file",
]
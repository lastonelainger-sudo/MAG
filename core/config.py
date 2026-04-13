# 🚀 TYPE: FULL CODE
# 📑 VERSION: 1.1.0
# 📅 LAST MODIFIED: 2026-02-13 01:05:00

"""
Configuration Manager
จัดการการตั้งค่าทั้งหมดของระบบ
"""

import json
import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

from .logger import get_logger

logger = get_logger()


class ConfigManager:
    """จัดการการตั้งค่าทั้งหมดของระบบ"""
    
    def __init__(self):
        """Initialize configuration manager"""
        # 🔥 FIX: ใช้ Path เดียวกับ Home.py และตามกฎ Data Persistence
        self.config_dir = Path.home() / "Documents" / "AI_Studio_Workspace"
        self.config_file = self.config_dir / "user_settings.json"
        self.backup_dir = self.config_dir / "backups"
        
        # Create directories
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        
        # Load or create config
        self.settings = self._load_settings()
        
        logger.info(f"ConfigManager initialized at {self.config_dir}")
    
    def _load_settings(self) -> Dict[str, Any]:
        """โหลดการตั้งค่าจากไฟล์"""
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                logger.info("Settings loaded successfully")
                return settings
            except Exception as e:
                logger.error(f"Failed to load settings: {e}")
                return self._get_default_settings()
        else:
            logger.info("Creating default settings")
            return self._get_default_settings()
    
    def _get_default_settings(self) -> Dict[str, Any]:
        """สร้างการตั้งค่า default"""
        return {
            "version": "1.0.0",
            "generation": {
                "width": 512,
                "height": 768,
                "steps": 20,
                "cfg_scale": 7.0,
                "sampler_name": "euler",
                "scheduler": "normal",
                "seed": -1,
                "denoise": 1.0
            },
            "gpu": {
                "device_id": 0,
                "enable_vram_optimization": True,
                "enable_model_offload": False,
                "attention_mode": "auto",
                "max_batch_size": 1,
                "vae_tile_size": 0,
                "num_threads": 4
            },
            "paths": {
                "comfyui": "",  # เปลี่ยนจาก hardcoded C:/ComfyUI เป็นค่าว่าง — ให้ auto-detect แทน
                "output": "outputs",
                "workflow": "workflows"
            },
            "server": {
                "url": "http://127.0.0.1:8188",
                "port": 8188,
                "timeout": 60,
                "auto_start": False
            },
            "ui": {
                "theme": "dark",
                "show_advanced": False,
                "show_tooltips": True,
                "compact_mode": False,
                "enable_animations": True,
                "auto_refresh": False
            },
            "preview": {
                "interval": 5,
                "enabled": True
            },
            "model": {
                "selected": ""
            }
        }
    
    def save_settings(self) -> bool:
        """บันทึกการตั้งค่า"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, indent=2, ensure_ascii=False)
            logger.info("Settings saved successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to save settings: {e}")
            return False
    
    # Generation Parameters
    def get_generation_params(self) -> Dict[str, Any]:
        """ดึงพารามิเตอร์การสร้างภาพ"""
        return self.settings.get("generation", self._get_default_settings()["generation"])
    
    def update_generation_params(self, params: Dict[str, Any]) -> bool:
        """อัปเดตพารามิเตอร์การสร้างภาพ"""
        try:
            if "generation" not in self.settings:
                self.settings["generation"] = {}
            
            self.settings["generation"].update(params)
            return self.save_settings()
        except Exception as e:
            logger.error(f"Failed to update generation params: {e}")
            return False
    
    # GPU Configuration
    def get_gpu_config(self) -> Dict[str, Any]:
        """ดึงการตั้งค่า GPU"""
        return self.settings.get("gpu", self._get_default_settings()["gpu"])
    
    def update_gpu_config(self, gpu_config: Dict[str, Any]) -> bool:
        """อัปเดตการตั้งค่า GPU"""
        try:
            if "gpu" not in self.settings:
                self.settings["gpu"] = {}
            
            self.settings["gpu"].update(gpu_config)
            return self.save_settings()
        except Exception as e:
            logger.error(f"Failed to update GPU config: {e}")
            return False
    
    def get_available_gpus(self) -> List[Dict[str, Any]]:
        """ดึงรายการ GPU ที่ใช้ได้"""
        gpus = []
        
        try:
            import torch
            
            if torch.cuda.is_available():
                for i in range(torch.cuda.device_count()):
                    props = torch.cuda.get_device_properties(i)
                    
                    # Get memory info
                    mem_total = props.total_memory / (1024**3)  # Convert to GB
                    mem_reserved = torch.cuda.memory_reserved(i) / (1024**3)
                    mem_allocated = torch.cuda.memory_allocated(i) / (1024**3)
                    mem_free = mem_total - mem_reserved
                    
                    gpus.append({
                        "id": i,
                        "name": props.name,
                        "memory_total": mem_total,
                        "memory_used": mem_allocated,
                        "memory_free": mem_free,
                        "compute_capability": f"{props.major}.{props.minor}"
                    })
            else:
                logger.warning("CUDA not available")
        except ImportError:
            logger.warning("PyTorch not installed - GPU info unavailable")
            # Return mock GPU for development
            gpus = [{
                "id": 0,
                "name": "GPU (PyTorch not installed)",
                "memory_total": 6.0,
                "memory_used": 0.0,
                "memory_free": 6.0,
                "compute_capability": "N/A"
            }]
        except Exception as e:
            logger.error(f"Error getting GPU info: {e}")
        
        return gpus
    
    # Paths
    def get_comfyui_path(self) -> Path:
        """ดึง path ของ ComfyUI — คืน Path() ว่างถ้าไม่ได้ตั้งค่า (caller ต้องตรวจ .exists())"""
        # BUG-06 FIX: เปลี่ยน fallback จาก "C:/ComfyUI" (Windows-only) เป็น "" เพื่อ cross-platform
        path_str = self.settings.get("paths", {}).get("comfyui", "")
        if not path_str:
            return Path()  # caller ตรวจ get_comfyui_path().is_dir() ก่อนใช้
        return Path(path_str)
    
    def set_comfyui_path(self, path: Path) -> bool:
        """ตั้งค่า path ของ ComfyUI"""
        try:
            if "paths" not in self.settings:
                self.settings["paths"] = {}
            
            self.settings["paths"]["comfyui"] = str(path)
            return self.save_settings()
        except Exception as e:
            logger.error(f"Failed to set ComfyUI path: {e}")
            return False
    
    def get_output_path(self) -> Path:
        """ดึง path สำหรับ output"""
        path_str = self.settings.get("paths", {}).get("output", "outputs")
        return Path(path_str)
    
    def set_output_path(self, path: Path) -> bool:
        """ตั้งค่า path สำหรับ output"""
        try:
            if "paths" not in self.settings:
                self.settings["paths"] = {}
            
            self.settings["paths"]["output"] = str(path)
            return self.save_settings()
        except Exception as e:
            logger.error(f"Failed to set output path: {e}")
            return False
    
    def get_workflow_path(self) -> Path:
        """ดึง path สำหรับ workflows"""
        path_str = self.settings.get("paths", {}).get("workflow", "workflows")
        return Path(path_str)
    
    # Server Settings
    def get_comfyui_url(self) -> str:
        """ดึง URL ของ ComfyUI server"""
        return self.settings.get("server", {}).get("url", "http://127.0.0.1:8188")
    
    def set_comfyui_url(self, url: str) -> bool:
        """ตั้งค่า URL ของ ComfyUI server"""
        try:
            if "server" not in self.settings:
                self.settings["server"] = {}
            
            self.settings["server"]["url"] = url
            return self.save_settings()
        except Exception as e:
            logger.error(f"Failed to set ComfyUI URL: {e}")
            return False
    
    def get_timeout(self) -> int:
        """ดึงค่า timeout"""
        return self.settings.get("server", {}).get("timeout", 60)
    
    def set_timeout(self, timeout: int) -> bool:
        """ตั้งค่า timeout"""
        try:
            if "server" not in self.settings:
                self.settings["server"] = {}
            
            self.settings["server"]["timeout"] = timeout
            return self.save_settings()
        except Exception as e:
            logger.error(f"Failed to set timeout: {e}")
            return False
    
    def get_auto_start_server(self) -> bool:
        """ดึงค่า auto start server"""
        return self.settings.get("server", {}).get("auto_start", False)
    
    def set_auto_start_server(self, auto_start: bool) -> bool:
        """ตั้งค่า auto start server"""
        try:
            if "server" not in self.settings:
                self.settings["server"] = {}
            
            self.settings["server"]["auto_start"] = auto_start
            return self.save_settings()
        except Exception as e:
            logger.error(f"Failed to set auto start server: {e}")
            return False
    
    # UI Preferences
    def get_ui_preference(self, key: str, default: Any = None) -> Any:
        """ดึงค่า UI preference"""
        return self.settings.get("ui", {}).get(key, default)
    
    def update_ui_preferences(self, preferences: Dict[str, Any]) -> bool:
        """อัปเดต UI preferences"""
        try:
            if "ui" not in self.settings:
                self.settings["ui"] = {}
            
            self.settings["ui"].update(preferences)
            return self.save_settings()
        except Exception as e:
            logger.error(f"Failed to update UI preferences: {e}")
            return False
    
    # Preview Settings
    def get_preview_interval(self) -> int:
        """ดึงค่า preview interval"""
        return self.settings.get("preview", {}).get("interval", 5)
    
    def set_preview_interval(self, interval: int) -> bool:
        """ตั้งค่า preview interval"""
        try:
            if "preview" not in self.settings:
                self.settings["preview"] = {}
            
            self.settings["preview"]["interval"] = interval
            return self.save_settings()
        except Exception as e:
            logger.error(f"Failed to set preview interval: {e}")
            return False
    
    # Model Management
    def get_available_models(self) -> List[str]:
        """ดึงรายการ models ที่ใช้ได้"""
        models_path = self.get_comfyui_path() / "models" / "checkpoints"
        
        if not models_path.exists():
            logger.warning(f"Models path not found: {models_path}")
            return []
        
        models = []
        for file in models_path.glob("*.safetensors"):
            models.append(file.name)
        for file in models_path.glob("*.ckpt"):
            models.append(file.name)
        
        return sorted(models)
    
    def get_selected_model(self) -> str:
        """ดึง model ที่เลือกไว้"""
        selected = self.settings.get("model", {}).get("selected", "")
        
        # ถ้าไม่มี model ที่เลือก ให้เลือก model แรก
        if not selected:
            available = self.get_available_models()
            if available:
                selected = available[0]
                self.set_selected_model(selected)
        
        return selected
    
    def set_selected_model(self, model: str) -> bool:
        """ตั้งค่า model ที่เลือก"""
        try:
            if "model" not in self.settings:
                self.settings["model"] = {}
            
            self.settings["model"]["selected"] = model
            return self.save_settings()
        except Exception as e:
            logger.error(f"Failed to set selected model: {e}")
            return False
    
    # LoRA Management
    def get_available_loras(self) -> List[str]:
        """ดึงรายการ LoRA ที่ใช้ได้จาก folder (fallback เมื่อ server offline)"""
        lora_path = self.get_comfyui_path() / "models" / "loras"

        if not lora_path.exists():
            logger.warning(f"LoRA path not found: {lora_path}")
            return []

        loras: List[str] = []
        for ext in ("*.safetensors", "*.ckpt", "*.pt"):
            loras.extend(f.name for f in lora_path.glob(ext))

        return sorted(loras)

    def get_selected_loras(self) -> List[Dict[str, Any]]:
        """ดึง LoRA ที่เลือกไว้ พร้อม strength แต่ละตัว
        
        Returns:
            List of dicts: [{"name": str, "strength": float}, ...]
        """
        return self.settings.get("loras", {}).get("selected", [])

    def set_selected_loras(self, loras: List[Dict[str, Any]]) -> bool:
        """บันทึก LoRA ที่เลือก (สูงสุด 3 ตัว)
        
        Args:
            loras: [{"name": str, "strength": float}, ...]
        """
        try:
            # จำกัดสูงสุด 3 ตัว
            loras = loras[:3]

            if "loras" not in self.settings:
                self.settings["loras"] = {}

            self.settings["loras"]["selected"] = loras
            return self.save_settings()
        except Exception as e:
            logger.error(f"Failed to set selected loras: {e}")
            return False

    # Export/Import
    def export_settings(self) -> str:
        """Export การตั้งค่าเป็น JSON string"""
        return json.dumps(self.settings, indent=2, ensure_ascii=False)
    
    def import_settings(self, settings_data: Dict[str, Any]) -> bool:
        """Import การตั้งค่าจาก dict"""
        try:
            self.settings = settings_data
            return self.save_settings()
        except Exception as e:
            logger.error(f"Failed to import settings: {e}")
            return False
    
    # Backup/Restore
    def create_backup(self) -> Optional[Path]:
        """สร้าง backup ของการตั้งค่า"""
        try:
            # BUG-07 FIX: ถ้ายังไม่เคย save settings ไฟล์จะไม่มี — คืน None แทน crash
            if not self.config_file.exists():
                logger.warning("[ConfigManager] No settings file to backup (file not found)")
                return None

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = self.backup_dir / f"settings_backup_{timestamp}.json"

            shutil.copy2(self.config_file, backup_file)
            logger.info(f"Backup created: {backup_file}")

            return backup_file
        except Exception as e:
            logger.error(f"Failed to create backup: {e}")
            return None
    
    def list_backups(self) -> List[Path]:
        """ดึงรายการ backups"""
        backups = list(self.backup_dir.glob("settings_backup_*.json"))
        return sorted(backups, reverse=True)
    
    def restore_backup(self, backup_file: Path) -> bool:
        """Restore จาก backup"""
        try:
            if not backup_file.exists():
                logger.error(f"Backup file not found: {backup_file}")
                return False
            
            shutil.copy2(backup_file, self.config_file)
            self.settings = self._load_settings()
            logger.info(f"Settings restored from: {backup_file}")
            
            return True
        except Exception as e:
            logger.error(f"Failed to restore backup: {e}")
            return False
    
    def reset_to_defaults(self) -> bool:
        """Reset การตั้งค่าเป็น default"""
        try:
            # Create backup first
            self.create_backup()
            
            # Reset to defaults
            self.settings = self._get_default_settings()
            return self.save_settings()
        except Exception as e:
            logger.error(f"Failed to reset settings: {e}")
            return False


# ==========================================
# Camera Angles, Lighting, Art Styles
# ==========================================

class CameraAngles:
    """มุมกล้องสำหรับการสร้างภาพ"""
    
    PRESETS = {
        "🎥 ไม่ระบุ (Auto)": {"p": "", "n": ""},
        "📸 Close-up": {"p": "close-up shot, detailed face", "n": "far away, wide shot"},
        "🎬 Medium Shot": {"p": "medium shot, waist up", "n": "extreme close-up, wide angle"},
        "🌅 Wide Shot": {"p": "wide shot, full body, environmental", "n": "close-up, cropped"},
        "🦅 Bird's Eye View": {"p": "aerial view, top down, bird's eye view", "n": "ground level, eye level"},
        "🐛 Worm's Eye View": {"p": "low angle, worm's eye view, looking up", "n": "high angle, looking down"},
        "👁️ Eye Level": {"p": "eye level, straight on", "n": "high angle, low angle"},
        "📐 Dutch Angle": {"p": "dutch angle, tilted, dynamic angle", "n": "straight, level"},
        "🎯 Over Shoulder": {"p": "over the shoulder shot, third person", "n": "first person, direct view"},
        "🪞 POV": {"p": "pov, first person view, subjective camera", "n": "third person, objective view"}
    }
    
    @classmethod
    def get(cls, name: str) -> dict:
        """ดึงค่า Camera Angle จากชื่อ"""
        return cls.PRESETS.get(name, {"p": "", "n": ""})
    
    @classmethod
    def list_all(cls) -> List[str]:
        """ดึงรายการมุมกล้องทั้งหมด"""
        return list(cls.PRESETS.keys())


class LightingPresets:
    """ตั้งค่าแสงสำหรับการสร้างภาพ"""
    
    PRESETS = {
        "💡 ไม่ระบุ (Auto)": {"p": "", "n": ""},
        "☀️ Natural Light": {"p": "natural lighting, sunlight, soft shadows", "n": "artificial light, harsh shadows"},
        "🌙 Moonlight": {"p": "moonlight, night lighting, cool tones", "n": "daylight, warm tones"},
        "🔥 Warm Light": {"p": "warm lighting, golden hour, cozy atmosphere", "n": "cool lighting, cold tones"},
        "❄️ Cool Light": {"p": "cool lighting, blue tones, crisp", "n": "warm lighting, yellow tones"},
        "✨ Studio Light": {"p": "studio lighting, professional, even illumination", "n": "natural light, uneven lighting"},
        "🎭 Dramatic Light": {"p": "dramatic lighting, high contrast, chiaroscuro", "n": "flat lighting, low contrast"},
        "🌅 Golden Hour": {"p": "golden hour, sunset lighting, warm glow", "n": "midday sun, harsh light"},
        "🌃 Neon Light": {"p": "neon lighting, cyberpunk, vibrant colors", "n": "natural light, muted colors"},
        "🕯️ Candlelight": {"p": "candlelight, firelight, warm glow, intimate", "n": "bright light, cold light"},
        "⚡ Backlight": {"p": "backlighting, rim light, silhouette", "n": "front lighting, flat"},
        "🎨 Colored Light": {"p": "colored lighting, gelled lights, theatrical", "n": "white light, natural"}
    }
    
    @classmethod
    def get(cls, name: str) -> dict:
        """ดึงค่า Lighting Preset จากชื่อ"""
        return cls.PRESETS.get(name, {"p": "", "n": ""})
    
    @classmethod
    def list_all(cls) -> List[str]:
        """ดึงรายการแสงทั้งหมด"""
        return list(cls.PRESETS.keys())


class ArtStyles:
    """สไตล์ศิลปะสำหรับการสร้างภาพ"""
    
    PRESETS = {
        "✨ ไม่ระบุ (Standard)": {"p": "", "n": ""},
        "🎨 Anime": {"p": "anime style, manga, cel shaded", "n": "realistic, photorealistic, 3d"},
        "📸 Realistic": {"p": "realistic, photorealistic, highly detailed", "n": "cartoon, anime, stylized"},
        "🖼️ Oil Painting": {"p": "oil painting, traditional art, painterly", "n": "digital art, clean lines"},
        "✏️ Sketch": {"p": "sketch, pencil drawing, line art", "n": "colored, painted, photorealistic"},
        "🎭 Concept Art": {"p": "concept art, illustration, digital painting", "n": "photograph, realistic"},
        "🌸 Watercolor": {"p": "watercolor, soft colors, artistic", "n": "oil painting, harsh colors"},
        "🎬 Cinematic": {"p": "cinematic, movie still, dramatic", "n": "snapshot, amateur"},
        "🌌 Fantasy": {"p": "fantasy art, magical, ethereal", "n": "realistic, mundane"},
        "🤖 Cyberpunk": {"p": "cyberpunk, neon, futuristic, sci-fi", "n": "medieval, fantasy, natural"},
        "🏛️ Classical": {"p": "classical art, renaissance, traditional", "n": "modern, contemporary"},
        "💠 Geometric": {"p": "geometric, abstract, minimalist", "n": "organic, detailed, realistic"},
        "🌈 Pop Art": {"p": "pop art, bold colors, graphic", "n": "muted colors, realistic"},
        "👾 Pixel Art": {"p": "pixel art, 8-bit, retro", "n": "high resolution, smooth"},
        "🎪 Surreal": {"p": "surreal, dreamlike, imaginative", "n": "realistic, ordinary"}
    }
    
    @classmethod
    def get(cls, name: str) -> dict:
        """ดึงค่า Art Style จากชื่อ"""
        return cls.PRESETS.get(name, {"p": "", "n": ""})
    
    @classmethod
    def list_all(cls) -> List[str]:
        """ดึงรายการสไตล์ศิลปะทั้งหมด"""
        return list(cls.PRESETS.keys())


# ==========================================
# Path Config (สำหรับ batch_page.py)
# ==========================================

config = ConfigManager()

# Alias สำหรับ import แบบอื่น
config_manager = config
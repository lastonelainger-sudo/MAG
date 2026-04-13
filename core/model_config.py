from typing import Any, Dict, List, Tuple, Type
from dataclasses import dataclass
from enum import Enum

class ModelType(Enum):
    """ประเภทของโมเดล"""
    SD15 = "sd15"
    PONY = "pony"
    SDXL = "sdxl"
    FLUX = "flux"
    UNKNOWN = "unknown"

class GPUTier(Enum):
    """ระดับของ GPU"""
    ENTRY = "entry"  # < 6GB
    LOW = "low"      # 6GB (GTX 1660, 2060 6GB)
    MID = "mid"      # 8-12GB
    HIGH = "high"    # > 12GB

@dataclass
class ModelConfig:
    """การตั้งค่าสำหรับแต่ละโมเดล"""
    name: str
    model_type: ModelType
    default_checkpoint: str  # 🔥 ชื่อไฟล์จริงใน ComfyUI
    base_resolution: Tuple[int, int]
    max_resolution: Tuple[int, int]
    aspect_ratios: Dict[str, Tuple[int, int]]
    optimal_steps: int
    optimal_cfg: float
    clip_skip: int
    recommended_sampler: str
    recommended_scheduler: str
    vae_name: str
    prompt_format: str
    negative_base: List[str]

class ModelConfigManager:
    """จัดการการตั้งค่าสำหรับโมเดลต่างๆ"""
    
    # 🔥 MAPPING: แปลงชื่อไฟล์เก่า/ชื่อย่อ เป็นชื่อไฟล์จริงใน Server
    # Key: ชื่อที่อาจถูกส่งมาจาก Frontend หรือ Preset เก่า
    # Value: ชื่อไฟล์จริงที่ ComfyUI Server มี
    CHECKPOINT_MAP = {
        # Pony Variants
        "ponyDiffusionV6XL.safetensors": "สายอนิเมะ (Anime) 👉 PonyV6_XL.safetensors",
        "pony": "สายอนิเมะ (Anime) 👉 PonyV6_XL.safetensors",
        
        # SDXL Variants
        "sd_xl_base_1.0.safetensors": "สายสมจริง (Realistic) 👉 PonyXL_5L.safetensors",
        "sdxl": "สายสมจริง (Realistic) 👉 PonyXL_5L.safetensors",
        
        # SD1.5 Variants
        "runwayml/stable-diffusion-v1-5": "dreamshaper_8.safetensors",
        "sd15": "dreamshaper_8.safetensors"
    }

    # ========================================
    # SD 1.5 Configuration
    # ========================================
    SD15_CONFIG = ModelConfig(
        name="Stable Diffusion 1.5",
        model_type=ModelType.SD15,
        default_checkpoint="dreamshaper_8.safetensors", 
        base_resolution=(512, 512),
        max_resolution=(768, 768),
        aspect_ratios={
            "1:1 Square": (512, 512),
            "2:3 Portrait": (512, 768),
            "3:2 Landscape": (768, 512),
            "16:9 Cinema": (768, 432),
        },
        optimal_steps=25,
        optimal_cfg=7.0,
        clip_skip=1,
        recommended_sampler="euler_a",
        recommended_scheduler="normal",
        vae_name="vae-ft-mse-840000-ema-pruned.safetensors",
        prompt_format="danbooru",
        negative_base=["low quality", "bad anatomy", "text", "error", "cropped"],
    )
    
    # ========================================
    # Pony Diffusion Configuration
    # ========================================
    PONY_CONFIG = ModelConfig(
        name="Pony Diffusion XL",
        model_type=ModelType.PONY,
        default_checkpoint="สายอนิเมะ (Anime) 👉 PonyV6_XL.safetensors",
        base_resolution=(1024, 1024),
        max_resolution=(1536, 1536),
        aspect_ratios={
            "1:1 Square": (1024, 1024),
            "2:3 Portrait": (832, 1216),
            "3:2 Landscape": (1216, 832),
            "9:16 Mobile": (768, 1344),
        },
        optimal_steps=28,
        optimal_cfg=6.5,
        clip_skip=2,
        recommended_sampler="euler_a",
        recommended_scheduler="normal",
        vae_name="sdxl_vae.safetensors",
        prompt_format="natural_language",
        negative_base=[
            # 🔥 FIX Bug#3+4: แยก score tags เป็น item แยก + เพิ่ม score_6/5
            # ให้ consistent กับ _PONY_NEG_MUST ใน Home.py
            "score_6", "score_5", "score_4", "score_3", "score_2", "score_1",
            "low quality", "worst quality", "bad anatomy", "bad hands",
            "text", "error", "missing fingers", "extra digit", "fewer digits",
            "cropped", "jpeg artifacts", "signature", "watermark", "username", "blurry",
            # 🔥 FIX Fix2: เพิ่ม tokens ป้องกัน furry/cartoon style
            "source_pony", "source_furry", "source_cartoon", "source_western",
            # 🔥 FIX Fix2: เพิ่ม tokens ป้องกัน anatomy เสีย
            "extra limbs", "ugly", "deformed", "disfigured", "mutated", "malformed hands"
        ],
    )

    # ========================================
    # SDXL Generic
    # ========================================
    SDXL_CONFIG = ModelConfig(
        name="SDXL 1.0",
        model_type=ModelType.SDXL,
        # 🔥 แก้ให้ใช้โมเดลที่มีอยู่จริง (Map ไปหาตัว Realistic PonyXL แทน เพราะไม่มี Base SDXL)
        default_checkpoint="สายสมจริง (Realistic) 👉 PonyXL_5L.safetensors",
        base_resolution=(1024, 1024),
        max_resolution=(1536, 1536),
        aspect_ratios={
            "1:1 Square": (1024, 1024),
            "2:3 Portrait": (832, 1216),
            "3:2 Landscape": (1216, 832),
        },
        optimal_steps=30,
        optimal_cfg=7.0,
        clip_skip=1,
        recommended_sampler="dpmpp_2m",
        recommended_scheduler="karras",
        vae_name="sdxl_vae.safetensors",
        prompt_format="natural_language",
        negative_base=["low quality", "bad anatomy"],
    )
    
    @staticmethod
    def get_config_by_name(model_name: str) -> ModelConfig:
        name_lower = model_name.lower()
        if "pony" in name_lower or "t-ponynai3" in name_lower:
            return ModelConfigManager.PONY_CONFIG
        elif "xl" in name_lower:
            return ModelConfigManager.SDXL_CONFIG
        else:
            return ModelConfigManager.SD15_CONFIG
    
    @staticmethod
    def get_checkpoint_filename(model_type_or_name: str) -> str:
        """
        ดึงชื่อไฟล์ Checkpoint ที่ถูกต้อง
        รองรับทั้งการส่ง Model Type (pony, sdxl) หรือชื่อไฟล์เก่า
        """
        # 1. ลองหาใน Map ก่อน (แก้ปัญหาชื่อเก่า)
        if model_type_or_name in ModelConfigManager.CHECKPOINT_MAP:
            return ModelConfigManager.CHECKPOINT_MAP[model_type_or_name]
            
        # 2. ถ้าส่งมาเป็น Type
        if model_type_or_name == "pony":
            return ModelConfigManager.PONY_CONFIG.default_checkpoint
        elif model_type_or_name == "sdxl":
            return ModelConfigManager.SDXL_CONFIG.default_checkpoint
        elif model_type_or_name == "sd15":
            return ModelConfigManager.SD15_CONFIG.default_checkpoint
            
        # 3. ถ้าไม่ตรงอะไรเลย ให้คืนค่าเดิมกลับไป (เผื่อเป็นชื่อที่ถูกอยู่แล้ว)
        return model_type_or_name

    @staticmethod
    def get_optimal_settings_for_gpu(model_name: str, vram_gb: int) -> Dict[str, Any]:
        """🔥 GTX 1660 OPTIMIZED - คำนวณค่าที่ดีที่สุดตาม VRAM"""
        config = ModelConfigManager.get_config_by_name(model_name)
        
        # 1. แยกแยะระดับ GPU
        if vram_gb < 6:
            tier = GPUTier.ENTRY
            vram_desc = f"Entry ({vram_gb}GB) - ⚠️ ต่ำกว่าเกณฑ์"
        elif vram_gb == 6:
            tier = GPUTier.LOW  # GTX 1660 / 2060 6GB
            vram_desc = f"Low ({vram_gb}GB) - ⚡ GTX 1660 Optimized"
        elif vram_gb <= 12:
            tier = GPUTier.MID
            vram_desc = f"Mid ({vram_gb}GB)"
        else:
            tier = GPUTier.HIGH
            vram_desc = f"High ({vram_gb}GB)"
            
        # 2. เลือก Resolution เริ่มต้น
        default_res = config.aspect_ratios.get("2:3 Portrait", config.base_resolution)
        max_res = config.max_resolution
        
        # 3. 🔥 GTX 1660 STRICT OPTIMIZATION
        warning_msg = None
        batch_size = 1
        force_max_res = False  # บังคับ Max Resolution
        disable_features = []  # Features ที่ควรปิด
        
        if config.model_type in [ModelType.PONY, ModelType.SDXL]:
            if vram_gb < 6:  # Entry Tier
                default_res = (512, 768)
                max_res = (768, 1024)
                warning_msg = "⛔ VRAM ต่ำมาก: แนะนำใช้ SD1.5 แทน SDXL/Pony"
                batch_size = 1
                force_max_res = True
                disable_features = ["upscale", "adetailer", "hires_fix"]
                
            elif vram_gb == 6:  # 🔥 GTX 1660 STRICT MODE
                default_res = (832, 1216)  # Standard SDXL Portrait
                max_res = (1024, 1280)     # 🔥 HARD LIMIT สำหรับ GTX 1660
                warning_msg = "⚡ GTX 1660 Mode:\n• Max Resolution: 1024x1280\n• Batch Size: 1 เท่านั้น\n• ปิด Upscale/ADetailer แนะนำ\n• เปิด Memory Optimization บังคับ"
                batch_size = 1
                force_max_res = True  # 🔥 บังคับไม่ให้เกิน
                disable_features = ["upscale", "adetailer"]  # แนะนำปิด
                
            elif vram_gb <= 8:
                default_res = (832, 1216)
                max_res = (1216, 1216)
                batch_size = 1
                disable_features = ["upscale"]
                
            else:  # High Tier
                default_res = (1024, 1024)
                max_res = (1536, 1536)
                batch_size = 2
                
        else:  # SD1.5
            if vram_gb < 6:
                default_res = (512, 512)
                max_res = (768, 768)
                batch_size = 1
                force_max_res = True
            elif vram_gb == 6:
                default_res = (512, 768)
                max_res = (768, 1024)  # 🔥 HARD LIMIT
                batch_size = 2
                force_max_res = True
            else:
                default_res = (512, 768)
                max_res = (1024, 1024)
                batch_size = 4

        # 4. สร้าง Aspect Ratios ที่ปลอดภัย (บังคับตาม max_res)
        safe_aspect_ratios = {}
        for name, (w, h) in config.aspect_ratios.items():
            # 🔥 บังคับไม่ให้เกิน max_res
            if w > max_res[0] or h > max_res[1]:
                scale = min(max_res[0] / w, max_res[1] / h)
                w = int(w * scale)
                h = int(h * scale)
                # ปัดให้หาร 64 ลงตัว
                w = (w // 64) * 64
                h = (h // 64) * 64
            safe_aspect_ratios[name] = (w, h)

        return {
            "model_type": config.model_type,
            "default_checkpoint": config.default_checkpoint,
            "default_width": default_res[0],
            "default_height": default_res[1],
            "max_width": max_res[0],
            "max_height": max_res[1],
            "default_steps": config.optimal_steps,
            "default_cfg": config.optimal_cfg,
            "clip_skip": config.clip_skip,
            "recommended_sampler": config.recommended_sampler,
            "recommended_scheduler": config.recommended_scheduler,
            "batch_size": batch_size,
            "vram_usage": vram_desc,
            "vram_gb": vram_gb,
            "gpu_tier": tier.value,
            "warning": warning_msg,
            "aspect_ratios": safe_aspect_ratios,
            "is_safe_for_pony": vram_gb >= 6,
            
            # 🔥 NEW: GTX 1660 Strict Controls
            "force_max_resolution": force_max_res,  # บังคับไม่ให้เกิน
            "disable_features": disable_features,    # Features ที่ควรปิด
            "max_batch_size": batch_size,            # Batch สูงสุด
            "enable_memory_optimization": vram_gb <= 6,  # เปิด Memory Opt บังคับ
        }

def detect_gpu_vram() -> int:
    """ตรวจจับ VRAM จริง (GB) แบบ Safe Mode"""
    try:
        import torch
        if torch.cuda.is_available():
            vram_bytes = torch.cuda.get_device_properties(0).total_memory
            gb = round(vram_bytes / (1024 ** 3))
            return gb
    except ImportError:
        pass
    except Exception:
        pass
    return 6  # Safe fallback

# ⚠️ Legacy Support: ป้องกัน Error จากไฟล์อื่นที่เรียกใช้ function เก่า
def get_model_recommendations(vram_gb: int) -> Dict[str, str]:
    """Legacy wrapper for backward compatibility"""
    if vram_gb <= 6:
        return {
            "recommended": "sd15",
            "reason": "SD1.5 ใช้ VRAM น้อยกว่า เหมาะกับ GTX 1660",
            "warning": "Pony ใช้ได้ แต่ต้องลด Resolution และปิด Features"
        }
    elif vram_gb <= 12:
        return {
            "recommended": "pony",
            "reason": "Pony ให้คุณภาพดีกว่า และ VRAM 12GB พอใช้งาน",
            "warning": "ควรใช้ Resolution ไม่เกิน 1216x832"
        }
    else:
        return {
            "recommended": "pony",
            "reason": "VRAM สูง สามารถใช้ Pony แบบเต็มศักยภาพได้",
            "warning": None
        }
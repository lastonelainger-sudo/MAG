# 🚀 TYPE: MERGED MODULE
# 📑 VERSION: 2.0.0 - Merged from workflow_builder + workflow_manager
# 📅 UPDATED: 2026-02-18

from typing import Any, Dict, List, Optional, Tuple, Union

# ════ WorkflowManager — สร้าง ComfyUI workflow JSON ════


class WorkflowManager:
    """
    Manages the creation of ComfyUI workflows.
    v2.3: Added Hires Fix (Latent Upscale) logic when upscale_by > 1.0.
    """

    @staticmethod
    def create_workflow(
        positive: str,
        negative: str,
        steps: int,
        cfg: float,
        width: int,
        height: int,
        seed: int,
        model: str,
        lora1: Optional[str], lora1_str: float,
        lora2: Optional[str], lora2_str: float,
        lora3: Optional[str], lora3_str: float,
        filename_prefix: str,
        sampler_name: str,
        scheduler: str,
        batch_size: int,
        upscale_by: float = 1.0,
        upscale_method: str = "bislerp",
        controlnet_args: Optional[Dict[str, Any]] = None,
        clip_skip: int = 2,
        char_prompts: Optional[List[str]] = None,
        prompt_prefix: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Constructs a complete ComfyUI workflow JSON dictionary.
        Supports 2-Pass Hires Fix if upscale_by > 1.0
        v3.2: Regional Conditioning for 2-char multi-character scenes
        """

        # ── Static node IDs (fixed slots ที่ ComfyUI default workflow ใช้) ──────
        # ค่าเหล่านี้ตรงกับ slot IDs ของ ComfyUI default workflow
        # อย่าเปลี่ยนโดยไม่จำเป็น เพราะ SaveImage / external tools อ้างอิง ID เหล่านี้
        _NID_CHECKPOINT   = 4   # CheckpointLoaderSimple
        _NID_CLIP_SKIP    = 10  # CLIPSetLastLayer  (ใช้เฉพาะเมื่อ clip_skip > 1)
        _NID_COND_POS     = 6   # CLIPTextEncode positive
        _NID_COND_NEG     = 7   # CLIPTextEncode negative
        _NID_LATENT       = 5   # EmptyLatentImage
        _NID_KSAMPLER     = 3   # KSampler pass-1
        _NID_VAE_DECODE   = 8   # VAEDecode
        _NID_SAVE_IMAGE   = 9   # SaveImage
        # Dynamic nodes (LoRA stack, ControlNet, Hires Fix) ใช้ current_node_id ที่นับต่อ
        _NID_DYNAMIC_START = 100

        workflow: Dict[str, Any] = {}
        current_node_id = _NID_DYNAMIC_START

        def add_node(node_id: int, class_type: str, inputs: Dict[str, Any]) -> None:
            """Helper to add a node to the workflow."""
            workflow[str(node_id)] = {"inputs": inputs, "class_type": class_type}

        # 1. Load Checkpoint
        add_node(_NID_CHECKPOINT, "CheckpointLoaderSimple", {"ckpt_name": str(model)})

        last_model_connection: List[Union[str, int]] = [str(_NID_CHECKPOINT), 0]
        last_clip_connection: List[Union[str, int]] = [str(_NID_CHECKPOINT), 1]
        vae_connection = [str(_NID_CHECKPOINT), 2]

        # 2. CLIP Set Last Layer (Clip Skip)
        if int(clip_skip) > 1:
            add_node(_NID_CLIP_SKIP, "CLIPSetLastLayer", {
                "stop_at_clip_layer": -int(clip_skip),
                "clip": last_clip_connection
            })
            last_clip_connection = [str(_NID_CLIP_SKIP), 0]

        # 3. LoRA Stacking
        lora_configs = [
            (lora1, lora1_str),
            (lora2, lora2_str),
            (lora3, lora3_str)
        ]

        for lora_name, lora_strength in lora_configs:
            if lora_name and isinstance(lora_name, str) and lora_name.strip() != "" and lora_name.lower() != "none":
                add_node(current_node_id, "LoraLoader", {
                    "lora_name": lora_name,
                    "strength_model": float(lora_strength),
                    "strength_clip": float(lora_strength),
                    "model": last_model_connection,
                    "clip": last_clip_connection
                })
                last_model_connection = [str(current_node_id), 0]
                last_clip_connection = [str(current_node_id), 1]
                current_node_id += 1

        # 4. CLIP Text Encode
        add_node(_NID_COND_POS, "CLIPTextEncode", {"text": str(positive), "clip": last_clip_connection})
        add_node(_NID_COND_NEG, "CLIPTextEncode", {"text": str(negative), "clip": last_clip_connection})

        positive_conditioning = [str(_NID_COND_POS), 0]
        negative_conditioning = [str(_NID_COND_NEG), 0]

        # [v3.4] Regional Conditioning ถูกลบออก — multi-char ใช้ merged prompt แทน
        # ตัวละครทุกตัวอยู่ในฉากเดียวกัน interact กันได้ (sex scene, group scene)
        # positive_conditioning = _NID_COND_POS ตรงๆ (ไม่มี regional nodes เพิ่ม)

        # 5. ControlNet Logic
        if (controlnet_args and
            controlnet_args.get("enabled", False) and
            controlnet_args.get("image_filename")):

            cnet_image_name = controlnet_args.get("image_filename")
            cnet_type = controlnet_args.get("type", "canny")
            cnet_strength = controlnet_args.get("strength", 1.0)

            # Load Image
            image_node_id = current_node_id
            add_node(image_node_id, "LoadImage", {"image": cnet_image_name})
            current_node_id += 1

            # Resolve Model Name
            cnet_map = {
                "canny":    "control_v11p_sd15_canny.safetensors",
                "openpose": "control_v11p_sd15_openpose.safetensors",
                "depth":    "control_v11f1p_sd15_depth.safetensors",
                "scribble": "control_v11p_sd15_scribble.safetensors",
                "softedge": "control_v11p_sd15_softedge.safetensors",
                "lineart":  "control_v11p_sd15_lineart.safetensors",
                "tile":     "control_v11f1e_sd15_tile.safetensors",
            }
            model_name = cnet_map.get(cnet_type, f"control_v11p_sd15_{cnet_type}.safetensors")

            # Loader
            cnet_loader_id = current_node_id
            add_node(cnet_loader_id, "ControlNetLoader", {"control_net_name": model_name})
            current_node_id += 1

            # Apply
            cnet_apply_id = current_node_id
            add_node(cnet_apply_id, "ControlNetApply", {
                "conditioning": positive_conditioning,
                "control_net": [str(cnet_loader_id), 0],
                "image": [str(image_node_id), 0],
                "strength": float(cnet_strength)
            })
            current_node_id += 1

            positive_conditioning = [str(cnet_apply_id), 0]

        # 6. Empty Latent Image
        add_node(_NID_LATENT, "EmptyLatentImage", {
            "width": int(width),
            "height": int(height),
            "batch_size": int(batch_size)
        })

        # 7. KSampler (Pass 1)
        add_node(_NID_KSAMPLER, "KSampler", {
            "seed": int(seed),
            "steps": int(steps),
            "cfg": float(cfg),
            "sampler_name": str(sampler_name),
            "scheduler": str(scheduler),
            "denoise": 1.0,
            "model": last_model_connection,
            "positive": positive_conditioning,
            "negative": negative_conditioning,
            "latent_image": [str(_NID_LATENT), 0]
        })

        last_latent = [str(_NID_KSAMPLER), 0]

        # 8. Hires Fix Logic (If upscale > 1.0)
        if float(upscale_by) > 1.0:
            # 8.1 Latent Upscale — nearest-exact → user-selectable method (default: bislerp)
            upscale_node_id = current_node_id
            add_node(upscale_node_id, "LatentUpscaleBy", {
                "upscale_method": upscale_method,
                "scale_by": float(upscale_by),
                "samples": last_latent
            })
            current_node_id += 1

            # 8.2 KSampler (Pass 2)
            # hires steps: max(15, steps*2//3) — ตัวอย่าง: 20→15, 30→20 steps
            hires_sampler_id = current_node_id
            add_node(hires_sampler_id, "KSampler", {
                "seed": int(seed),  # same seed for consistency
                "steps": int(max(15, int(steps) * 2 // 3)),
                "cfg": float(cfg),
                "sampler_name": str(sampler_name),
                "scheduler": str(scheduler),
                "denoise": 0.55,  # standard hires-fix denoise
                "model": last_model_connection,
                "positive": positive_conditioning,
                "negative": negative_conditioning,
                "latent_image": [str(upscale_node_id), 0]
            })
            current_node_id += 1

            last_latent = [str(hires_sampler_id), 0]

        # 9. VAE Decode
        add_node(_NID_VAE_DECODE, "VAEDecode", {
            "samples": last_latent,
            "vae": vae_connection
        })

        # 10. Save Image
        add_node(_NID_SAVE_IMAGE, "SaveImage", {
            "filename_prefix": str(filename_prefix),
            "images": [str(_NID_VAE_DECODE), 0]
        })

        return workflow
# ════ WorkflowBuilder — high-level builder API ════

import json
from pathlib import Path
# PromptProcessor replaced by prompt_engine.py — kept as lazy import for backward compat
try:
    from .prompt_processor import PromptProcessor as _LegacyProcessor
except Exception:
    _LegacyProcessor = None  # type: ignore
from .paths import get_path_config
from .logger import logger
from .model_config import ModelConfigManager
import time

# Config
path_config = get_path_config()

# 🔥 MAPPING: แปลงชื่อจาก UI เป็นชื่อที่ ComfyUI เข้าใจ
SAMPLER_MAP = {
    "euler_a": "euler_ancestral",
    "euler": "euler",
    "dpmpp_2m": "dpmpp_2m",
    "dpmpp_sde": "dpmpp_sde",
    "dpmpp_2m_sde": "dpmpp_2m_sde",
    "lms": "lms",
    "heun": "heun",
}

SCHEDULER_MAP = {
    "normal": "normal",
    "karras": "karras",
    "exponential": "exponential",
    "simple": "simple",
    "sgm_uniform": "sgm_uniform",
}

class WorkflowBuilder:
    """
    สร้าง Workflow สำหรับ ComfyUI
    """
    
    def __init__(self):
        self.workflow_template: Optional[Dict] = None
        # 🔥 FIX Bug#9: ยังไม่ init PromptProcessor ที่นี่
        # ต้องรอรู้ model_type จาก settings ก่อน (ใน build_workflow)
        self.processor = None  # legacy — no longer used (prompt_engine.py handles processing)
        self._last_model_type: Optional[str] = None
        
        # ✅ Output Path Configuration (Fixed: use dynamic path)
        from .paths import get_base_path
        self.output_base_path = get_base_path()
        self.output_base_path.mkdir(parents=True, exist_ok=True)
        
    def load_template(self, template_path: Optional[Path] = None) -> bool:
        """โหลด Workflow Template"""
        if template_path is None:
            # ใช้ path config ถ้ามี หรือ default path
            template_path = getattr(path_config, 'workflow_template_file', Path("config/workflow_template.json"))
        
        try:
            if not Path(template_path).exists():
                logger.warning(f"⚠️ ไม่พบ Template: {template_path} -> ใช้ Default Workflow")
                self.workflow_template = self._get_default_workflow()
                return True

            with open(template_path, "r", encoding="utf-8") as f:
                self.workflow_template = json.load(f)
            logger.info(f"โหลด Template สำเร็จ: {template_path}")
            return True
        except Exception as e:
            logger.error(f"โหลด Template ล้มเหลว: {e}")
            self.workflow_template = self._get_default_workflow()
            return True
    
    def _get_default_workflow(self) -> Dict:
        """สร้าง Default Workflow กรณีไม่มีไฟล์ Template"""
        # ใช้ชื่อไฟล์มาตรฐาน
        default_ckpt = ModelConfigManager.get_checkpoint_filename("sd15")
        
        # ✅ สร้าง unique filename prefix
        timestamp = int(time.time())
        
        return {
            "3": {"class_type": "KSampler", "inputs": {"seed": 0, "steps": 20, "cfg": 8, "sampler_name": "euler", "scheduler": "normal", "denoise": 1, "model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0], "latent_image": ["5", 0]}},
            "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": default_ckpt}},
            "5": {"class_type": "EmptyLatentImage", "inputs": {"width": 512, "height": 512, "batch_size": 1}},
            "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["4", 1]}},
            "7": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["4", 1]}},
            "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
            "9": {
                "class_type": "SaveImage",
                "inputs": {
                    "filename_prefix": f"AI_Studio_{timestamp}",
                    "images": ["8", 0]
                }
            }
        }

    def build_workflow(self,
                      positive_tags: List[str],
                      negative_tags: List[str] = None,
                      action_tags: List[str] = None,
                      settings: Dict[str, Any] = None,
                      preview_mode: bool = False,
                      *,
                      raw_positive: Optional[str] = None) -> Dict[str, Any]:
        """
        สร้าง Workflow พร้อม Prompt ที่ประมวลผลแล้ว

        raw_positive: ถ้าระบุ → ใช้ string นี้ตรงๆ เป็น positive prompt
                      (ใช้สำหรับ multi-char BREAK prompt ที่ไม่ควรผ่าน process_tags)

        v4.0: แทนที่ _apply_prompts_to_template() ด้วย WorkflowManager.create_workflow()
              เพื่อแก้ bug LoRA nodes ไม่ถูก inject เข้า workflow (ภาพไม่ตรงสไตล์)
        """
        if negative_tags is None: negative_tags = []
        if action_tags is None: action_tags = []
        if settings is None: settings = {}

        # ── [1] & [2] Process Prompts ─────────────────────────────────────────
        # prompt_engine.py จัดการ positive ผ่าน Home.py build_prompt() แล้ว
        # workflow.py ทำแค่: dedup negative + pass through positive ตรงๆ
        if raw_positive is not None:
            pos_final = raw_positive
            seen_neg: set[str] = set()
            neg_deduped: list[str] = []
            for t in negative_tags:
                t = t.strip()
                if t and t.lower() not in seen_neg:
                    seen_neg.add(t.lower())
                    neg_deduped.append(t)
            neg_final = ", ".join(neg_deduped)
        else:
            # Batch / one-click path: no raw_positive
            seen_pos2: set[str] = set()
            pos_toks: list[str] = []
            for t in (positive_tags or []) + (action_tags or []):
                t = t.strip()
                if t and t.lower() not in seen_pos2:
                    seen_pos2.add(t.lower())
                    pos_toks.append(t)
            pos_final = ", ".join(pos_toks)
            seen_neg2: set[str] = set()
            neg_toks: list[str] = []
            for t in negative_tags:
                t = t.strip()
                if t and t.lower() not in seen_neg2:
                    seen_neg2.add(t.lower())
                    neg_toks.append(t)
            neg_final = ", ".join(neg_toks)

        # ── [3] Preview Mode ───────────────────────────────────────────────────
        if preview_mode:
            return {
                "mode": "preview",
                "positive_prompt": pos_final,
                "negative_prompt": neg_final,
                "token_count": len(pos_final.split()),
                "warnings": [],
                "preview_text": pos_final,
            }

        # ── [4] Resolve Seed ───────────────────────────────────────────────────
        seed = settings.get("seed", -1)
        if int(seed) == -1:
            import random
            seed = random.randint(0, 2147483647)
            settings["seed"] = seed

        # ── [5] Resolve Model Checkpoint ──────────────────────────────────────
        raw_model = settings.get("model_name", "")
        resolved_model = ModelConfigManager.get_checkpoint_filename(raw_model) if raw_model else ModelConfigManager.get_checkpoint_filename("sd15")
        logger.info(f"💾 Checkpoint: '{raw_model}' → '{resolved_model}'")

        # ── [6] Resolve LoRA slots (max 3) from settings["loras"] ─────────────
        # 🔥 ROOT CAUSE FIX: _apply_prompts_to_template() ไม่เคย inject LoRA nodes
        #    ทำให้ LoRA ที่ user เลือกหายไปเงียบๆ → ภาพไม่ตรงสไตล์
        loras = settings.get("loras", [])
        lora1     = loras[0]["name"]                      if len(loras) > 0 else None
        lora1_str = float(loras[0].get("strength", 0.8)) if len(loras) > 0 else 1.0
        lora2     = loras[1]["name"]                      if len(loras) > 1 else None
        lora2_str = float(loras[1].get("strength", 0.8)) if len(loras) > 1 else 1.0
        lora3     = loras[2]["name"]                      if len(loras) > 2 else None
        lora3_str = float(loras[2].get("strength", 0.8)) if len(loras) > 2 else 1.0

        if loras:
            logger.info(f"🎨 LoRAs: {[l['name'] for l in loras]}")

        # ── [7] Map Sampler / Scheduler names ─────────────────────────────────
        raw_sampler   = settings.get("sampler_name", "euler_a")
        raw_scheduler = settings.get("scheduler", "normal")
        mapped_sampler   = SAMPLER_MAP.get(raw_sampler, raw_sampler)
        mapped_scheduler = SCHEDULER_MAP.get(raw_scheduler, raw_scheduler)

        # ── [8] Upscale: ถ้า enable_upscale=True → 1.5x, ไม่งั้นใช้ค่าจาก settings ──
        _features  = settings.get("features", {})
        upscale_by     = 1.5 if _features.get("upscale") else float(settings.get("upscale_by", 1.0))
        upscale_method = settings.get("upscale_method", "bislerp")

        # ── [9] Unique filename prefix ─────────────────────────────────────────
        filename_prefix = f"AI_Studio_{seed}_{int(time.time())}"
        settings["expected_filename"] = filename_prefix

        # ── [10] Build Workflow via WorkflowManager (LoRA-aware) ───────────────
        workflow = WorkflowManager.create_workflow(
            positive=pos_final,
            negative=neg_final,
            steps=int(settings.get("steps", 20)),
            cfg=float(settings.get("cfg", 7.0)),
            width=int(settings.get("width", 512)),
            height=int(settings.get("height", 768)),
            seed=int(seed),
            model=resolved_model,
            lora1=lora1,   lora1_str=lora1_str,
            lora2=lora2,   lora2_str=lora2_str,
            lora3=lora3,   lora3_str=lora3_str,
            filename_prefix=filename_prefix,
            sampler_name=mapped_sampler,
            scheduler=mapped_scheduler,
            batch_size=int(settings.get("batch_size", 1)),
            upscale_by=upscale_by,
            upscale_method=upscale_method,
            controlnet_args=settings.get("controlnet_args"),
            clip_skip=int(settings.get("clip_skip", 2)),
        )

        # ── [11] BREAK handling — collapse เป็น flat prompt ─────────────────────
        # [REMOVED] Regional Conditioning (ConditioningSetArea) ถูกลบออก
        # เหตุผล: ทำให้ภาพมั่วเมื่อ 1girl ซ้ำหลายครั้ง, action section ไม่มี anchor,
        #         area overlap ทำให้ anatomy ของตัวละครต่างๆ merge กัน
        # วิธีใหม่: รวม BREAK sections เป็น prompt ธรรมดา (ลบ BREAK keyword ออก)
        if "BREAK" in pos_final:
            _sections = [s.strip() for s in pos_final.split("BREAK") if s.strip()]
            pos_final = ", ".join(_sections)
            _pos_node_id = self._find_positive_clip_node(workflow)
            if _pos_node_id and _pos_node_id in workflow:
                workflow[_pos_node_id]["inputs"]["text"] = pos_final
            logger.info(f"[BREAK] Collapsed {len(_sections)} sections → flat prompt")

        logger.info(
            f"[WorkflowBuilder v4.0] ✅ Workflow built | "
            f"model={resolved_model} | loras={[l['name'] for l in loras]} | "
            f"seed={seed} | {settings.get('width')}x{settings.get('height')} | "
            f"steps={settings.get('steps')} cfg={settings.get('cfg')}"
        )
        return workflow

    @staticmethod
    def _find_positive_clip_node(wf: Dict[str, Any]) -> Optional[str]:
        """
        หา node id ของ CLIPTextEncode ที่ KSampler ใช้เป็น positive conditioning
        โดย trace KSampler.inputs.positive → CLIPTextEncode จริง

        ลำดับการหา:
          1. KSampler.inputs.positive → node id ที่ reference ตรงๆ
          2. ถ้า reference ชี้ไปที่ ConditioningConcat → ตามกลับไปหา CLIPTextEncode ต้นทาง
          3. Fallback: หา CLIPTextEncode node แรกที่ไม่ใช่ negative (node 7)
          4. Last resort: node "6" ตามค่า default ถ้ายังไม่เจอ

        Returns: node id เป็น str หรือ None ถ้าหาไม่เจอจริงๆ
        """
        # Step 1: หา KSampler node
        ksampler_id: Optional[str] = None
        for nid, nd in wf.items():
            if isinstance(nd, dict) and nd.get("class_type") == "KSampler":
                ksampler_id = nid
                break

        if ksampler_id:
            pos_ref = wf[ksampler_id].get("inputs", {}).get("positive")
            if isinstance(pos_ref, list) and pos_ref:
                ref_id = str(pos_ref[0])
                # Step 2: ตาม ref ไปหา CLIPTextEncode (ข้าม ConditioningConcat)
                visited: set = set()
                cur_id = ref_id
                while cur_id in wf and cur_id not in visited:
                    visited.add(cur_id)
                    node = wf[cur_id]
                    if not isinstance(node, dict):
                        break
                    ct = node.get("class_type", "")
                    if ct == "CLIPTextEncode":
                        return cur_id
                    if ct == "ConditioningConcat":
                        # ตามไปที่ conditioning_to (ต้นสาย)
                        cto = node.get("inputs", {}).get("conditioning_to")
                        if isinstance(cto, list) and cto:
                            cur_id = str(cto[0])
                            continue
                    break

        # Step 3: Fallback — หา CLIPTextEncode node ที่ไม่ใช่ node 7 (negative)
        for nid, nd in wf.items():
            if isinstance(nd, dict) and nd.get("class_type") == "CLIPTextEncode" and nid != "7":
                return nid

        # Step 4: Last resort default
        return "6" if "6" in wf else None

    def _apply_prompts_to_template(self,
                                   template: Dict,
                                   positive: str,
                                   negative: str,
                                   settings: Dict[str, Any]) -> Dict:
        """ใส่ Prompts เข้าไปใน Template"""
        
        # ✅ สร้าง unique filename
        seed = settings.get('seed', -1)
        timestamp = int(time.time())
        
        if seed == -1:
            import random
            seed = random.randint(0, 2147483647)
            settings['seed'] = seed  # บันทึก seed กลับไป
        
        filename_prefix = f"AI_Studio_{seed}_{timestamp}"
        
        # วนลูปหา Node เพื่อใส่ค่า
        for node_id, node_data in template.items():
            if not isinstance(node_data, dict): continue
            
            class_type = node_data.get("class_type", "")
            inputs = node_data.get("inputs", {})
            
            # 1. ใส่ Positive Prompt
            if class_type == "CLIPTextEncode" and "positive" in str(node_data).lower():
                inputs["text"] = positive
            
            # 2. ใส่ Negative Prompt
            elif class_type == "CLIPTextEncode" and "negative" in str(node_data).lower():
                inputs["text"] = negative
                
            # กรณี Template ทั่วไปที่ไม่มีชื่อ positive/negative ชัดเจน
            elif class_type == "CLIPTextEncode":
                if node_id == "6": inputs["text"] = positive
                elif node_id == "7": inputs["text"] = negative

            # 3. ตั้งค่า KSampler / Generate Settings
            elif class_type == "KSampler":
                if "steps" in settings: inputs["steps"] = settings["steps"]
                if "cfg" in settings: inputs["cfg"] = settings["cfg"]
                if "seed" in settings: inputs["seed"] = settings["seed"]
                
                # 🔥 FIX: Map Sampler Name (euler_a -> euler_ancestral)
                if "sampler_name" in settings: 
                    raw_sampler = settings["sampler_name"]
                    inputs["sampler_name"] = SAMPLER_MAP.get(raw_sampler, raw_sampler)
                
                # 🔥 FIX: Map Scheduler
                if "scheduler" in settings: 
                    raw_scheduler = settings["scheduler"]
                    inputs["scheduler"] = SCHEDULER_MAP.get(raw_scheduler, raw_scheduler)
            
            # 4. ตั้งค่า Resolution (EmptyLatentImage)
            elif class_type == "EmptyLatentImage":
                if "width" in settings: inputs["width"] = settings["width"]
                if "height" in settings: inputs["height"] = settings["height"]
                if "batch_size" in settings: inputs["batch_size"] = settings["batch_size"]
            
            # 5. ตั้งค่า Model (CheckpointLoaderSimple)
            elif class_type in ["CheckpointLoaderSimple", "CheckpointLoader"]:
                # 🔥 FIX: ใช้ get_checkpoint_filename เพื่อ Map ชื่อไฟล์เก่า -> ชื่อใหม่เสมอ
                if "model_name" in settings and settings["model_name"]:
                    raw_name = settings["model_name"]
                    final_name = ModelConfigManager.get_checkpoint_filename(raw_name)
                    inputs["ckpt_name"] = final_name
                    logger.info(f"💾 Checkpoint Mapped: '{raw_name}' -> '{final_name}'")
            
            # 6. ✅ ตั้งค่า SaveImage (สำคัญมาก!)
            elif class_type == "SaveImage":
                inputs["filename_prefix"] = filename_prefix
                settings['expected_filename'] = filename_prefix
                logger.info(f"📁 SaveImage configured: {filename_prefix}")

        # ═══════════════════════════════════════════════════════════════════
        # [REMOVED] ConditioningConcat pipeline ถูกลบออก — BREAK collapse ทำใน build_workflow_from_settings แล้ว
        return template
    
    def validate_workflow(self, workflow: Dict) -> Tuple[bool, List[str]]:
        """ตรวจสอบความถูกต้องของ Workflow"""
        errors = []
        if not isinstance(workflow, dict):
            return False, ["Workflow ต้องเป็น Dictionary"]
            
        required_types = ["KSampler", "CheckpointLoaderSimple", "EmptyLatentImage", "CLIPTextEncode", "VAEDecode", "SaveImage"]
        found_types = []
        
        for node in workflow.values():
            if isinstance(node, dict):
                found_types.append(node.get("class_type"))
        
        if "KSampler" not in found_types: errors.append("ขาด KSampler Node")
        if "SaveImage" not in found_types: errors.append("ขาด SaveImage Node")
        
        # ✅ ตรวจสอบว่า SaveImage มี filename_prefix หรือไม่
        has_valid_save = False
        for node in workflow.values():
            if isinstance(node, dict) and node.get("class_type") == "SaveImage":
                inputs = node.get("inputs", {})
                if "filename_prefix" in inputs and inputs["filename_prefix"]:
                    has_valid_save = True
                    break
        
        if not has_valid_save:
            errors.append("SaveImage Node ไม่มี filename_prefix")
        
        return len(errors) == 0, errors

    def get_prompt_preview(self, positive_tags, negative_tags=None, action_tags=None):
        # Simple dedup path (legacy method)
        seen_lp: set[str] = set()
        pos_out: list[str] = []
        for t in (positive_tags or []) + (action_tags or []):
            t = t.strip()
            if t and t.lower() not in seen_lp:
                seen_lp.add(t.lower())
                pos_out.append(t)
        seen_ln: set[str] = set()
        neg_out: list[str] = []
        for t in (negative_tags or []):
            t = t.strip()
            if t and t.lower() not in seen_ln:
                seen_ln.add(t.lower())
                neg_out.append(t)
        res = {"positive": ", ".join(pos_out), "negative": ", ".join(neg_out), "warnings": []}
        return res["preview"]
    
    def optimize_prompts(self, positive_tags, negative_tags=None, action_tags=None, max_tokens=75):
        all_tags = positive_tags + (action_tags or [])
        # Simple token limit: just truncate by comma count
        if len(all_tags) > max_tokens:
            kept = all_tags[:max_tokens]
            removed = all_tags[max_tokens:]
        else:
            kept = all_tags
            removed = []
        return {"kept_tags": kept, "removed_tags": removed, "token_count": len(kept)}
    
    def get_expected_output_path(self, filename_prefix: str) -> Path:
        """
        คำนวณ path ที่คาดว่ารูปจะถูกเซฟ
        
        Args:
            filename_prefix: Prefix ที่ใช้ใน SaveImage node
        
        Returns:
            Path object ของไฟล์ที่คาดว่าจะถูกสร้าง
        """
        # ComfyUI จะเซฟเป็น {filename_prefix}_00001_.png
        expected_file = self.output_base_path / f"{filename_prefix}_00001_.png"
        return expected_file

# ════════════════════════════════════════════════════════════════
# 🧱 BaseNode helpers (merged from workflow/nodes/base.py)
# ════════════════════════════════════════════════════════════════

class NodeIDGenerator:
    """Generates unique node IDs for workflow."""
    def __init__(self, start_id: int = 100):
        self._current_id = start_id
    def get_next(self) -> str:
        self._current_id += 1
        return str(self._current_id)
    def reset(self, start_id: int = 100):
        self._current_id = start_id

class NodeConnection:
    """Represents a connection between nodes."""
    def __init__(self, node_id: str, output_index: int):
        self.node_id = node_id
        self.output_index = output_index
    def to_list(self):
        return [self.node_id, self.output_index]

class WorkflowNode:
    """Base class for workflow nodes."""
    def __init__(self, node_id: str, class_type: str):
        self.node_id = node_id
        self.class_type = class_type
        self.inputs = {}
    def set_input(self, key: str, value) -> 'WorkflowNode':
        self.inputs[key] = value
        return self
    def connect_input(self, key: str, connection: NodeConnection) -> 'WorkflowNode':
        self.inputs[key] = connection.to_list()
        return self
    def to_dict(self):
        return {"class_type": self.class_type, "inputs": self.inputs}

# Backward compat alias
BaseNode = WorkflowNode
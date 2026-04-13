# pages/settings/_constants.py — Settings constants
# Extracted from pages/04_Settings.py — pure constants, no side-effects

MAX_SEED = 9007199254740991

SIZE_PRESETS = [
    {"name":"แนวตั้ง S",  "w":512,  "h":768,  "icon":"📱","vram":"LOW",       "desc":"เร็วสุด | GTX 1660 Safe"},
    {"name":"จตุรัส S",   "w":512,  "h":512,  "icon":"⏹️","vram":"LOW",       "desc":"เร็วมาก | Instagram"},
    {"name":"แนวนอน S",   "w":768,  "h":512,  "icon":"💻","vram":"LOW",       "desc":"เร็ว | Desktop"},
    {"name":"แนวตั้ง M",  "w":640,  "h":896,  "icon":"📱","vram":"MED",       "desc":"สมดุล | คมชัด"},
    {"name":"จตุรัส M",   "w":768,  "h":768,  "icon":"⏹️","vram":"MED",       "desc":"สมดุล | มาตรฐาน"},
    {"name":"แนวนอน M",   "w":896,  "h":640,  "icon":"💻","vram":"MED",       "desc":"สมดุล | Wide"},
    {"name":"แนวตั้ง L",  "w":768,  "h":1024, "icon":"📸","vram":"HIGH",      "desc":"HD | ระวัง VRAM"},
    {"name":"จตุรัส L",   "w":896,  "h":896,  "icon":"⏹️","vram":"HIGH",      "desc":"HD | ใหญ่พิเศษ"},
    {"name":"แนวนอน L",   "w":1024, "h":768,  "icon":"🖼️","vram":"HIGH",      "desc":"HD | Wide"},
    {"name":"Pony Safe ตั้ง","w":512,"h":768,  "icon":"🦄","vram":"PONY_SAFE","desc":"Pony | GTX 1660 OK"},
    {"name":"Pony ตั้ง",  "w":832,  "h":1216, "icon":"🦄","vram":"PONY_HIGH", "desc":"Pony Portrait | 8GB+"},
    {"name":"Pony นอน",   "w":1216, "h":832,  "icon":"🐎","vram":"PONY_HIGH", "desc":"Pony Landscape | 8GB+"},
]

VRAM_COLOR = {
    "LOW":"rgba(16,185,129,.15)","MED":"rgba(6,182,212,.15)",
    "HIGH":"rgba(239,68,68,.12)","PONY_SAFE":"rgba(139,92,246,.15)","PONY_HIGH":"rgba(251,191,36,.12)"
}

CONFIG_STYLES = {
    "General/Anime":  {"steps":25,"cfg":7.0, "sampler":"euler_a",    "scheduler":"normal",  "desc":"ใช้กับโมเดลอนิเมะทั่วไป (SD1.5, Anything, NoobAI) — ค่าสมดุล เร็ว คมชัด"},
    "Realistic":      {"steps":30,"cfg":6.0, "sampler":"dpmpp_2m",   "scheduler":"karras",  "desc":"ใช้กับโมเดลภาพสมจริง เช่น RealisticVision, ChilloutMix — ให้ผิวเนียนธรรมชาติ"},
    "Pony XL":        {"steps":25,"cfg":5.5, "sampler":"euler",      "scheduler":"normal",  "desc":"ใช้กับโมเดล Pony Diffusion V6 XL และ PonyRealism — CFG ต่ำกว่าปกติเพื่อไม่ให้ภาพแข็ง"},
    "Flux":           {"steps":20,"cfg":3.5, "sampler":"euler",      "scheduler":"simple",  "desc":"ใช้กับโมเดล Flux.1 dev/schnell — ต้องการ Steps น้อยกว่า CFG ต้องต่ำมากไม่งั้นภาพพัง"},
    "NAI v3":         {"steps":28,"cfg":5.0, "sampler":"dpmpp_2m",   "scheduler":"karras",  "desc":"ใช้กับ NovelAI v3, NAI Diffusion, NoobAI XL — ค่าที่ทีม NAI แนะนำอย่างเป็นทางการ"},
    "Quality+":       {"steps":35,"cfg":7.5, "sampler":"dpmpp_2m_sde","scheduler":"karras", "desc":"โหมดคุณภาพสูง — ช้ากว่าแต่รายละเอียดคมชัดมากขึ้น ใช้ Steps เยอะและ Sampler ขั้นสูง"},
    # ── GTX 1660 optimized (6GB VRAM) ─────────────────────────────────
    "1660 Fast":      {"steps":16,"cfg":7.0, "sampler":"dpmpp_2m",   "scheduler":"karras",  "desc":"🚀 GTX 1660 — ไว สุด ประมาณ 8–12 วิ/รูป (SD1.5) · DPM++ 2M Karras ให้คุณภาพดีในน้อย steps"},
    "1660 Balanced":  {"steps":22,"cfg":7.0, "sampler":"dpmpp_2m",   "scheduler":"karras",  "desc":"⚖️ GTX 1660 — สมดุล ประมาณ 15–20 วิ/รูป · คุณภาพดีกว่า Fast โดยไม่ช้าเกิน"},
    "1660 Anime":     {"steps":18,"cfg":7.0, "sampler":"euler_a",    "scheduler":"normal",  "desc":"🎌 GTX 1660 + Anime — euler_a ให้สีสด ลายเส้นคม เหมาะ Anything/CetusMix/NoobAI"},
    "Manual":         {"steps":None,"cfg":None,"sampler":None,"scheduler":None,"desc":"ตั้งค่า Steps / CFG / Sampler เองทั้งหมด — ไม่มีค่าถูก apply อัตโนมัติ"},
}

# Config Preset → sp_quality + sp_neg_preset auto-sync
_CONFIG_PRESET_SYNC: dict[str, dict] = {
    "General/Anime": {"sp_quality": "anime",    "sp_neg_preset": "anime"},
    "Realistic":     {"sp_quality": "realistic","sp_neg_preset": "realistic"},
    "Pony XL":       {"sp_quality": "pony_xl",  "sp_neg_preset": "pony"},
    "Flux":          {"sp_quality": "flux",     "sp_neg_preset": "none"},
    "NAI v3":        {"sp_quality": "nai_v3",   "sp_neg_preset": "anime"},
    "Quality+":      {"sp_quality": "illustrious","sp_neg_preset": "xl_base"},
    "1660 Fast":     {"sp_quality": "anime",    "sp_neg_preset": "anime"},
    "1660 Balanced": {"sp_quality": "anime",    "sp_neg_preset": "anime"},
    "1660 Anime":    {"sp_quality": "anime",    "sp_neg_preset": "anime"},
}

SAMPLERS   = ["euler_a","euler","dpmpp_2m","dpmpp_2m_sde","dpmpp_sde","dpm_adaptive","lms","heun","ddim","uni_pc"]
SCHEDULERS = ["normal","karras","exponential","simple","sgm_uniform","ddim_uniform"]
LATENT_UPSCALE_METHODS = ["bislerp", "bilinear", "nearest-exact", "area", "bicubic"]

# Widget → session key map
_WMAP = {
    "width_input":          ("width",          512),
    "height_input":         ("height",         768),
    "steps_input":          ("steps",          25),
    "cfg_input":            ("cfg",            7.0),
    "seed_input":           ("seed",           -1),
    "clip_skip_input":      ("clip_skip",      2),
    "batch_size_input":     ("batch_size",     1),
    "sampler_input":        ("sampler",        "euler_a"),
    "scheduler_input":      ("scheduler",      "normal"),
    "lora_strength_input":  ("lora_strength",  0.8),
    "lora_strength2_input": ("lora_strength2", 0.8),
    "pony_input":           ("enable_pony_mode", False),
    "gender_guard_input":   ("enable_gender_guard", True),
    "anatomy_fix_input":    ("enable_anatomy_fix", False),
    "anti_defect_input":    ("enable_anti_defect", False),
    "upscale_input":        ("enable_upscale", False),
    "upscale_method_input": ("upscale_method", "bislerp"),
    "quality_boost_input":  ("auto_quality_boost", False),
    "smart_config_preset":  ("smart_config_preset", "Manual"),
    "ai_inject_quality_input":      ("ai_inject_quality",       False),
    "ai_inject_rating_input":       ("ai_inject_rating",        False),
    "ai_inject_body_sep_input":     ("ai_inject_body_sep",      False),
    "ai_inject_solo_block_input":   ("ai_inject_solo_block",    False),
    "ai_inject_pony_score_neg_input":("ai_inject_pony_score_neg", False),
    "ai_inject_gender_neg_input":   ("ai_inject_gender_neg",    False),
    "ai_inject_belly_neg_input":    ("ai_inject_belly_neg",     False),
    "sp_female_softness_neg_input": ("sp_female_softness_neg",  False),
    "sp_auto_send_input":           ("sp_auto_send",            True),
}

# Keys saved via canonical session key (no direct widget key)
_EXTRA_SAVE_KEYS = {
    "comfy_host":      "127.0.0.1",
    "comfy_port":      8188,
    "selected_model":  "",
    "selected_lora":   "None",
    "selected_lora2":  "None",
}

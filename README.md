# 🎨 MAG — AI Image Studio

Streamlit app สำหรับสร้างภาพผ่าน ComfyUI พร้อมระบบ Tags Studio, Prompt Studio, Recipe system และ LoRA management

## 📁 โครงสร้าง

```
MAG/
├── Home.py                        # Entry point + generation pipeline + SMART CACHE
├── core/
│   ├── prompt_engine.py           # Prompt engine — entry point หลัก
│   ├── tags_prompt.py             # Prompt builder — filter 3 ชั้น (clean v3)
│   ├── tags_actions.py            # _sync() + _do_clear()
│   ├── tags_random.py             # Random tag logic — entry points ที่ pages ใช้
│   ├── tags_random_const.py       # Constants + blueprints สำหรับ random
│   ├── tags_random_validators.py  # Validation + conflict resolution
│   ├── tags_archetype.py          # Archetype system
│   ├── tags_manager.py            # Tag manager — CRUD + search
│   ├── tags_const.py              # Constants: QUALITY_PRESETS, MODE_BASE_TAGS ฯลฯ
│   ├── tags_page_config.py        # Page-level config สำหรับ tags UI
│   ├── tags_toggle.py             # Toggle state management
│   ├── persist.py                 # State persistence — load/save JSON
│   ├── session_manager.py         # SessionManager + SK constants + AppStateManager
│   ├── master_db.py               # SQLite adapter สำหรับ master_database.db
│   ├── workflow.py                # ComfyUI workflow builder (named node IDs)
│   ├── comfy_client.py            # HTTP client → ComfyUI
│   ├── history.py                 # Generation history DB
│   ├── settings_model.py          # Settings model + LoRA discovery
│   ├── model_config.py            # Model configuration
│   ├── quick_recipes.py           # Quick recipe logic
│   ├── recipe_manager.py          # Recipe CRUD
│   ├── config.py                  # App-level config
│   ├── paths.py                   # Path helpers
│   ├── theme.py                   # Theme inject + ThemeManager
│   ├── ai_engine.py               # AI engine wrapper
│   ├── json_loader.py             # JSON load helpers
│   └── logger.py                  # Logger setup
├── pages/
│   ├── 00_Dashboard.py            # Dashboard — overview + quick actions
│   ├── 01_Tags.py                 # Tags Studio UI
│   ├── 02_Prompt_Studio.py        # Prompt Studio — manual prompt editing
│   ├── 03_Style.py                # Style Studio UI
│   ├── 04_Settings.py             # Settings
│   ├── 05_History.py              # Generation history viewer
│   ├── 06_Viewer.py               # Image viewer
│   ├── 07_Editor.py               # Image editor
│   ├── 08_LoRA.py                 # LoRA management
│   ├── 09_Scripts.py              # Scripts runner
│   ├── settings/                  # Settings sub-modules
│   └── tags/                      # Tags sub-modules
├── ui/
│   ├── menu.py                    # Sidebar menu
│   ├── page_base.py               # Base page class
│   ├── quick_recipe_panel.py      # Quick recipe panel
│   ├── tags_styles.py             # Tags CSS styles
│   ├── theme_selector.py          # Theme selector widget
│   ├── styles.py                  # Global styles
│   └── widgets/                   # Shared UI widgets
├── data/
│   ├── assets/
│   │   ├── db/
│   │   │   └── master_database.db    # SQLite — แหล่งข้อมูล tags หลัก
│   │   └── previews/                 # Preview images สำหรับ model/LoRA
│   └── system/
│       ├── archetype_presets.json
│       ├── pony_config.json
│       ├── quick_recipes_custom.json
│       ├── recipe_overrides.json
│       └── tags_const_data.json
├── tests/
│   ├── test_persist.py
│   └── test_session_manager.py
├── launcher.pyw                   # Windows launcher (GUI, ไม่มี console)
├── launcher.sh                    # Linux/macOS launcher
└── test_runner.pyw                # Test runner (Windows GUI)
```

## 🚀 วิธีรัน

```bash
cd MAG
streamlit run Home.py
```

หรือใช้ `launcher.pyw` (Windows) / `launcher.sh` (Linux/macOS)

## 🔧 Pipeline หลัก

```
User กด Generate
  → Home.py: _force_sync() → build_prompt()
  → prompt_engine.py: build_prompt()
      └── tags_prompt.py: _build_full_prompt()
            ├── detect_gender_mode()   ← single source of truth
            ├── _build_char_prompt(i)  ← filter 3 ชั้น
            │     1. gender mismatch (tag_gender ≠ char_gender)
            │     2. futa-only tokens (เมื่อ char ไม่ใช่ futa)
            │     3. exact dedup
            └── BREAK pipeline (num_chars ≥ 2)
  → SMART CACHE: hash(prompt+model+seed+size) → ถ้าซ้ำ load รูปเดิม
  → workflow.py: WorkflowManager.create_workflow()
  → ComfyUI: ส่ง workflow JSON → รับรูป
```

## ⚡ One-Click Presets

| หมวด | จำนวน |
|------|--------|
| 🔥 สาวเดี่ยว | 7 |
| 👗 แต่งชุด | 5 |
| 👫 คู่ | 5 |
| 👥 กลุ่ม | 3 |
| 🎭 บทบาท | 4 |
| 🌊 กิจกรรม | 4 |

เพิ่มสูตรเองได้ใน `PRESETS` ใน `pages/09_Scripts.py`

## 📊 สถิติ Refactor

| ไฟล์ | เดิม | ใหม่ | ลด |
|------|------|------|-----|
| tags_prompt.py | 748 บรรทัด | 305 | -59% |
| tags_actions.py | 382 บรรทัด | 264 | -31% |
| persist.py | 260 บรรทัด | 195 | -25% |
| 10_OneClick.py | 877 บรรทัด | 449 | -49% |
| Filter points | 42 จุด | 3 ชั้น | -93% |

## 📝 Changelog

### Current (post-refactor clean)
- **tags_prompt.py** — แก้ `_CATEGORY_PRIORITY` duplicate key `scene_environment` (priority 9 → `fluids_effects`)
- **tags_random.py** — `action_only` param ใน `_smart_random_tags()` เพิ่ม `DeprecationWarning` อย่างเป็นทางการ
- **persist.py** — ลบ migration flags v71/v72 ที่หมดอายุแล้ว + ลบ migration block v7.2
- **workflow.py** — แทน magic node IDs ด้วย named constants (`_NID_CHECKPOINT`, `_NID_KSAMPLER` ฯลฯ)
- **README.md** — อัปเดต file tree ให้ตรงกับ structure จริง + เพิ่ม Changelog

### V83.0
- รองรับ enhanced tags ใน save/load (session_manager.py)

### V82.0
- [ดู commit history]

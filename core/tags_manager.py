# 📑 VERSION: 2.0.0 — +tags_favorites
# 📅 UPDATED: 2026-02-18
# 🚀 TYPE: FULL REWRITE (Refactored & Optimized)
# 📅 2026-02-17

import json
import re
import os
import logging
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass
from collections import defaultdict

logger = logging.getLogger(__name__)

# Import Constants
try:
    from core.tags_const import SUBCAT_TH, SUBCAT_RATING
except ImportError:
    SUBCAT_TH = {}
    SUBCAT_RATING = {}

# ==========================================
# 🛡️ PATH HANDLING
# ==========================================
def _get_fallback_data_path() -> Path:
    docs_dir = Path(os.path.expanduser("~")) / "Documents" / "AI_Studio_Workspace"
    return docs_dir / "data"

def _get_fallback_presets_path() -> Path:
    return _get_fallback_data_path() / "user_settings.json"

try:
    from core.paths import get_data_path, get_user_presets_path
except ImportError:
    get_data_path = _get_fallback_data_path
    get_user_presets_path = _get_fallback_presets_path

# ==========================================
# TYPE DEFINITIONS
# ==========================================
@dataclass
class TagCategory:
    key: str
    display_name: str
    tags: list
    section: str
    mode: str = "multi"
    priority: str = "99"
    rating: str = "safe"


class TagsManagerEnhanced:
    _instance = None
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(TagsManagerEnhanced, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if TagsManagerEnhanced._initialized: return
        
        self.tags_data = {}
        self.user_presets = {}
        self._cache = {}
        
        module_path = Path(__file__).resolve()
        self.app_root = module_path.parent.parent if module_path.parent.name == 'core' else module_path.parent
        self.source_data_dir = self.app_root / "data"
        
        try:
            self.user_data_dir = get_data_path()
            if not self.user_data_dir.exists(): self.user_data_dir.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            logger.warning(f"[TagsManager] Could not get data path, falling back to source dir: {e}")
            self.user_data_dir = self.source_data_dir
            
        try: self.presets_file = get_user_presets_path()
        except Exception as e:
            logger.warning(f"[TagsManager] Could not get presets path, using default: {e}")
            self.presets_file = self.user_data_dir / "user_settings.json"

        self._load_all_data()
        self._load_user_presets()
        TagsManagerEnhanced._initialized = True

    def _clean_json_content(self, content: str) -> str:
        cleaned = re.sub(r'//.*?$', '', content, flags=re.MULTILINE)
        cleaned = re.sub(r',(\s*})', r'\1', cleaned)
        cleaned = re.sub(r',(\s*])', r'\1', cleaned)
        return cleaned

    def _load_json_file(self, filename: str) -> Dict:
        candidates = [
            self.user_data_dir / filename,
            self.source_data_dir / filename,
            self.source_data_dir / "assets" / "db" / filename,
        ]
        for target in candidates:
            if target.exists():
                try:
                    with open(target, 'r', encoding='utf-8') as f:
                        return json.loads(self._clean_json_content(f.read()))
                except Exception as e:
                    logger.error(f"❌ Error reading {target}: {e}")
        return {}

    def _load_all_data(self):
        """
        โหลดข้อมูล tags ผ่าน MasterDB (core.db) — Single Source of Truth
        ป้องกันข้อมูล desync ระหว่าง TagsManager และ master_db
        """
        # 1. ใช้ MasterDB เป็น primary source
        try:
            from core.db import get_master_db
            db = get_master_db()
            cats = db.get_categories()
            if cats:
                self.tags_data = {}
                for cat in cats:
                    cat_name = cat["name"]
                    tags = db.get_tags(category=cat_name, include_deprecated=False)
                    self.tags_data[cat_name] = tags
                logger.info(
                    f"[TagsManager] ✅ โหลด {len(cats)} หมวดหมู่ "
                    f"({sum(len(v) for v in self.tags_data.values()):,} tags) จาก MasterDB"
                )
                return
        except Exception as e:
            logger.warning(f"[TagsManager] ⚠️ MasterDB load failed: {e} — fallback JSON")

        # 2. Flat JSON fallback
        master_db_data = self._load_json_file("master_database.json")
        if master_db_data:
            logger.info("[TagsManager] ✅ Converting flat master_database.json (fallback)...")
            self.tags_data = self._convert_flat_db(master_db_data)
            return

        # 3. Named JSON files fallback
        for fname in ["TAGS_DATABASE.json", "MASTER_TAGS_DATABASE.json"]:
            data = self._load_json_file(fname)
            if data:
                self.tags_data = data
                logger.info(f"[TagsManager] ✅ Loaded {fname}")
                return

        logger.error("[TagsManager] ❌ ไม่สามารถโหลดข้อมูล tags ได้")
        self.tags_data = {}

    def _convert_flat_db(self, raw: dict) -> dict:
        """
        แปลงข้อมูล Flat JSON ให้เป็น Structure ที่ UI ต้องการ
        """
        # Mapping Section from JSON -> UI Destination
        SECTION_DEST = {
            "char_hair":       "solo_char",
            "char_body":       "solo_char",
            "char_expression": "solo_char",
            "misc":            "solo_char",
            "fluids_and_skin": "enhancements", # ✅ FIX: Map ไป enhancements
            "char_parts_nsfw": "enhancements", # ✅ FIX: Map ไป enhancements
            "action_sex":      "action",
            "camera_angle":    "scene",
            "clothing_main":   "clothing",
            "clothing_inner":  "clothing",
            "location":        "scene",
            "art_style":       "art_style",
            "monster_entity":  "monster",
        }

        buckets = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))

        for section, items in raw.items():
            if not isinstance(items, list): continue
            
            dest = SECTION_DEST.get(section, "solo_char")
            
            # Special routing logic
            if section == "misc":
                for item in items:
                    sub = item.get("subcategory", "")
                    if sub in ["camera", "location", "time_of_day"]: dest = "scene"
                    elif sub in ["pose"]: dest = "action"
                    else: dest = "solo_char"
                    self._add_to_bucket(buckets, dest, item)
            else:
                for item in items:
                    self._add_to_bucket(buckets, dest, item)

        # Build Result Structure
        result = {
            "solo": {"female": {"character": {}}, "male": {"character": {}}, "futa": {"character": {}}, "other": {"character": {}}},
            "general": {"actions": {}, "negative": {}},
            "clothing": {},
            "scene": {},
            "enhancements": {},
            "art_style": {},
            "monster": {}
        }

        # Helper to convert bucket to TagCategory
        def to_cats(dest_bucket, target_dict):
            for subcat, genders in dest_bucket.items():
                all_tags = []
                seen = set()
                # Priority: All > Specific
                for g in ["all", "female", "male", "futa"]:
                    for t in genders.get(g, []):
                        if t not in seen:
                            all_tags.append(t)
                            seen.add(t)
                
                if not all_tags: continue

                label = SUBCAT_TH.get(subcat, subcat.replace("_", " ").title())
                rating = SUBCAT_RATING.get(subcat, "safe")
                
                cat_obj = TagCategory(
                    key=f"{subcat}",
                    display_name=label,
                    tags=all_tags,
                    section="converted",
                    rating=rating
                )
                target_dict[subcat] = cat_obj

        # Fill Categories
        to_cats(buckets["solo_char"], result["solo"]["female"]["character"]) 
        to_cats(buckets["solo_char"], result["solo"]["male"]["character"])
        to_cats(buckets["action"], result["general"]["actions"])
        to_cats(buckets["clothing"], result["clothing"])
        to_cats(buckets["scene"], result["scene"])
        to_cats(buckets["enhancements"], result["enhancements"]) # ✅ Enhancements populated
        to_cats(buckets["art_style"], result["art_style"])
        to_cats(buckets["monster"], result["monster"])

        return result

    def _add_to_bucket(self, buckets, dest, item):
        subcat = item.get("subcategory", "misc")
        gender = item.get("gender", "all")
        ui = item.get("ui", "").strip()
        prompt = item.get("prompt", "").strip()
        
        if ui and prompt:
            tag_str = f"{ui} | {prompt}"
            buckets[dest][subcat][gender].append(tag_str)

    def _load_user_presets(self):
        if self.presets_file.exists():
            try:
                with open(self.presets_file, 'r', encoding='utf-8') as f:
                    self.user_presets = json.load(f)
            except Exception as e:
                logger.warning(f"[TagsManager] Failed to load user presets from {self.presets_file}: {e}")

    # ==========================================
    # PUBLIC ACCESSORS
    # ==========================================
    
    def get_categories_generic(self, main_key: str, sub_key: Optional[str] = None) -> List[TagCategory]:
        data = self.tags_data
        if main_key in data:
            target = data[main_key]
            if sub_key and sub_key in target:
                target = target[sub_key]
            if isinstance(target, dict):
                cats = []
                for k, v in target.items():
                    if isinstance(v, TagCategory): cats.append(v)
                return sorted(cats, key=lambda x: x.display_name)
        return []

    def get_solo_categories(self, gender: str) -> List[TagCategory]:
        g = "female" if gender not in ["male", "futa"] else gender
        return self.get_categories_generic("solo", g).get("character", []) if isinstance(self.get_categories_generic("solo", g), dict) else self.get_categories_generic("solo", g)

    def get_actions_categories(self) -> List[TagCategory]:
        return list(self.tags_data.get("general", {}).get("actions", {}).values())

    def get_scene_categories(self) -> List[TagCategory]:
        return list(self.tags_data.get("scene", {}).values())

    def get_clothing_categories(self, gender=None, mode=None) -> List[TagCategory]:
        return list(self.tags_data.get("clothing", {}).values())

    def get_enhancements_categories(self, gender=None, mode=None) -> List[TagCategory]:
        # ✅ Return enhancements (Fluids, NSFW Parts)
        return list(self.tags_data.get("enhancements", {}).values())

    def get_art_style_categories(self) -> List[TagCategory]:
        return list(self.tags_data.get("art_style", {}).values())
        
    def get_monster_categories(self) -> List[TagCategory]:
        return list(self.tags_data.get("monster", {}).values())

    def get_validation_rules(self): return {}
    def get_implicit_tags(self, mode, sub_mode): return []

import json
from pathlib import Path
import logging

# Setup Logger
logger = logging.getLogger(__name__)

_favorites_manager = None

class TagsFavoritesManager:
    """จัดการ Favorites แบบ Multi-Slot"""
    def __init__(self, data_dir=None):
        from pathlib import Path as _Path
        if data_dir is None:
            data_dir = _Path("Data")
        self.data_dir = _Path(data_dir)
        try: self.data_dir.mkdir(exist_ok=True, parents=True)
        except Exception: pass
        self.favorites_file = self.data_dir / "tags_favorites.json"
        self.slots = self._load_slots()

    def _load_slots(self):
        import json
        defaults = {"Slot 1": [], "Slot 2": [], "Slot 3": [], "Slot 4": [], "Slot 5": []}
        if self.favorites_file.exists():
            try:
                with open(self.favorites_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        if "tags" in data: defaults["Slot 1"] = data["tags"]
                        else:
                            for k, v in data.items():
                                if k in defaults: defaults[k] = v
            except Exception: pass
        return defaults

    def _save_slots(self):
        import json
        try:
            with open(self.favorites_file, "w", encoding="utf-8") as f:
                json.dump(self.slots, f, indent=2, ensure_ascii=False)
        except Exception: pass

    def save_to_slot(self, slot_name, tags):
        if slot_name in self.slots:
            self.slots[slot_name] = list(dict.fromkeys(tags))
            self._save_slots()

    def load_from_slot(self, slot_name):
        return self.slots.get(slot_name, [])

    def clear_slot(self, slot_name):
        if slot_name in self.slots:
            self.slots[slot_name] = []
            self._save_slots()

    def get_slot_info(self, slot_name):
        count = len(self.slots.get(slot_name, []))
        return f"{count} tags" if count > 0 else "ว่าง"



def get_favorites_manager() -> TagsFavoritesManager:
    global _favorites_manager
    if _favorites_manager is None:
        _favorites_manager = TagsFavoritesManager()
    return _favorites_manager



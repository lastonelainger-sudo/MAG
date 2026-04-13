# 📂 core/json_loader.py
# 🔄 BACKWARD COMPATIBILITY STUB
# This file provides backward compatibility for code that still uses json_loader
# All functions now use master_db.py v2 under the hood

import json
from pathlib import Path
from typing import Dict, List, Any, Optional
from .master_db import get_master_db
from core.logger import logger


# ─── Legacy Functions (Redirected to master_db) ───────────────────────────────

def load_tags_database() -> Dict[str, List[Dict]]:
    """
    Legacy function: Load tags database
    Now returns v2 structure flattened for backward compatibility
    """
    db = get_master_db()
    
    # Convert v2 structure to v1-like flat structure for backward compatibility
    result = {}
    
    categories = db.get_categories()
    for cat_info in categories:
        cat_name = cat_info["name"]
        tags = db.get_tags(category=cat_name)
        
        if tags:
            result[cat_name] = tags
    
    return result


def load_quick_tags() -> List[Dict]:
    """
    Legacy function: Load quick access tags
    """
    # Return all tags sorted by category
    db = get_master_db()
    return db.get_tags(limit=100)  # Return first 100 for quick access



def load_pony_config() -> Dict:
    """
    Legacy function: Load Pony model configuration
    """
    try:
        config_file = Path(__file__).parent.parent / "data" / "system" / "pony_config.json"
        if config_file.exists():
            with open(config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        logger.warning(f"[json_loader] Warning: Could not load pony config: {e}")
    
    return {}


def load_style_presets() -> Dict:
    """
    Legacy function: Load style presets
    Returns art style tags from database
    """
    db = get_master_db()
    
    # Get art styles from special_art category
    styles = db.get_tags(category="special_art", subcategory="art_styles")
    
    # Convert to preset format
    presets = {}
    for style in styles:
        presets[style["ui"]] = {
            "prompt": style["prompt"],
            "id": style["id"]
        }
    
    return presets


# ─── JSONLoader Class (Legacy Compatibility) ───────────────────────────────────

class JSONLoader:
    """
    Legacy JSONLoader class for backward compatibility
    Now uses master_db.py under the hood
    """
    
    def __init__(self):
        self.db = get_master_db()
    
    def load_tags(self) -> Dict[str, List[Dict]]:
        """Load all tags"""
        return load_tags_database()
    
    def load_category(self, category: str) -> List[Dict]:
        """Load tags from specific category"""
        return self.db.get_tags(category=category)
    
    def get_tag_by_id(self, tag_id: str) -> Optional[Dict]:
        """Get single tag by ID"""
        return self.db.get_tag_by_id(tag_id)
    
    def search_tags(self, query: str, category: Optional[str] = None) -> List[Dict]:
        """Search tags"""
        return self.db.get_tags(category=category, search=query)


# ─── Helper Functions ──────────────────────────────────────────────────────────

def save_json_safe(filepath: Path, data: Any, indent: int = 2) -> bool:
    """
    Safe JSON save with error handling
    """
    try:
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
        return True
    except Exception as e:
        logger.error(f"[json_loader] Error saving {filepath}: {e}")
        return False


def load_json_safe(filepath: Path, default: Any = None) -> Any:
    """
    Safe JSON load with error handling
    """
    try:
        if filepath.exists():
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        logger.error(f"[json_loader] Error loading {filepath}: {e}")
    
    return default if default is not None else {}


# ─── Module Info ───────────────────────────────────────────────────────────────

__version__ = "2.0.0-compat"
__doc__ = """
json_loader.py - Backward Compatibility Layer

This module provides backward compatibility for code that uses the old json_loader API.
All operations are now redirected to master_db.py v2.

Migration Guide:
    Old: from core.json_loader import load_tags_database
    New: from core.master_db import get_master_db; db = get_master_db()
    
    Old: tags = load_tags_database()["character_body"]
    New: tags = db.get_tags(category="character_body")
"""
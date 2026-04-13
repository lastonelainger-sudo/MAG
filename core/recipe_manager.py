# 🚀 TYPE: STREAMLINED VERSION
# 📑 VERSION: 5.0.0 - Hybrid Random (recipes.json + TAGS_DATABASE)
# 📅 LAST MODIFIED: 2026-02-15
# 🔧 CHANGES:
#   - Fix: get_recommended_by_history() กรอง rating ถูกต้อง (max_rating cumulative)
#   - Fix: get_popular_recipes() กรอง rating ถูกต้อง
#   - Fix: get_random_recipe() cumulative rating (SFW=safe only, Ecchi=safe+ecchi, NSFW=all)
#   - New: generate_dynamic_recipe() สุ่มจาก TAGS_DATABASE ผสม recipes.json

import json
import random
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

# ==========================================
# 📦 DATA CLASSES
# ==========================================
@dataclass
class Recipe:
    """Recipe data model"""
    id: str
    name: str
    rating: str
    mode: str
    gender: str
    difficulty: str
    tags: Dict[str, Any]
    negative: str
    tips: Optional[str] = None
    description: Optional[str] = None
    name_th: Optional[str] = None
    description_th: Optional[str] = None

# ==========================================
# 🔧 RECIPE MANAGER
# ==========================================
class RecipeManager:
    """Singleton manager for recipes"""
    _instance = None
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(RecipeManager, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if RecipeManager._initialized:
            return

        self.recipes: List[Recipe] = []
        self._tags_db: Optional[Dict] = None   # TAGS_DATABASE cache
        self._init_paths()
        self.load_recipes()
        RecipeManager._initialized = True

    def _init_paths(self):
        """Initialize file paths - แยก template และ user data"""
        try:
            from core.paths import get_template_file, get_user_file, get_data_path
            
            # User data directory (สำหรับเขียน)
            self.data_dir = get_data_path()
            
            # Template files (อ่านอย่างเดียว จาก project/data/)
            self.recipes_file = get_template_file("recipes.json")
            self.tags_db_file = get_template_file("TAGS_DATABASE.json")
            
            # User files (อ่าน-เขียน ที่ ~/Documents/)
            self.stats_file = get_user_file("recipe_stats.json")
            
        except ImportError:
            # Fallback สำหรับกรณีที่ import ไม่ได้
            self.data_dir = Path.home() / "Documents" / "AI_Studio_Workspace" / "data"
            self.recipes_file = self.data_dir / "recipes.json"
            self.stats_file = self.data_dir / "recipe_stats.json"
            # Use json_loader for tags_db
            from core.json_loader import load_tags_database
            self._tags_data = load_tags_database()
            self.tags_db_file = None  # Not needed when using loader

        self.data_dir.mkdir(parents=True, exist_ok=True)

        # สร้าง default stats ถ้ายังไม่มี
        if not self.stats_file.exists():
            default_stats = {
                "_version": "1.0.0",
                "usage_count": {},
                "last_used": {},
                "favorites": [],
                "popular_recipes": []
            }
            with open(self.stats_file, 'w', encoding='utf-8') as f:
                json.dump(default_stats, f, ensure_ascii=False, indent=2)

    # ==========================================
    # 📂 LOADERS
    # ==========================================

    def load_recipes(self) -> bool:
        """Load recipes from template file (read-only จาก project/data/)"""
        self.recipes = []
        
        # อ่านจาก template (project/data/recipes.json)
        if not self.recipes_file.exists():
            # Fallback: ลองหาใน project data
            source_file = Path(__file__).parents[1] / "data" / "recipes.json"
            if source_file.exists():
                self.recipes_file = source_file
            else:
                return False

        try:
            with open(self.recipes_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            raw = data.get('recipes', {})
            all_items = []

            if isinstance(raw, list):
                all_items = raw
            elif isinstance(raw, dict):
                for v in raw.values():
                    if isinstance(v, list):
                        all_items.extend(v)

            for item in all_items:
                tags = item.get('tags', {})
                if isinstance(tags, str):
                    tags = {"prompt": tags}
                elif not isinstance(tags, dict):
                    tags = {}

                self.recipes.append(Recipe(
                    id=item.get('id', 'unknown'),
                    name=item.get('name', 'Unknown'),
                    rating=item.get('rating', 'SFW'),
                    mode=item.get('mode', 'Solo'),
                    gender=item.get('gender', 'Female'),
                    difficulty=item.get('difficulty', 'beginner'),
                    tags=tags,
                    negative=item.get('negative', ''),
                    tips=item.get('tips'),
                    description=item.get('description'),
                    name_th=item.get('name_th'),
                    description_th=item.get('description_th')
                ))

            return True

        except Exception as e:
            logger.error(f"Error loading recipes: {e}")
            return False

    def _load_tags_db(self) -> Optional[Dict]:
        """Load TAGS_DATABASE (lazy-loaded, cached)
        
        Returns flat dict: {category_name: [tag_items...]}
        ซึ่งแต่ละ tag มี field 'mode' = 'solo'/'couple'/'group'
        
        ยังรองรับ _tags_data จาก json_loader ด้วย (fallback path)
        """
        if self._tags_db is not None:
            return self._tags_db
        try:
            # Path 1: มี tags_db_file (TAGS_DATABASE.json)
            if self.tags_db_file and Path(self.tags_db_file).exists():
                with open(self.tags_db_file, 'r', encoding='utf-8') as f:
                    self._tags_db = json.load(f)
                return self._tags_db
        except Exception as e:
            logger.error(f"Error loading TAGS_DATABASE from file: {e}")

        # Path 2: ใช้ _tags_data จาก json_loader (flat structure)
        if hasattr(self, '_tags_data') and self._tags_data:
            self._tags_db = self._tags_data
            return self._tags_db

        # Path 3: โหลดผ่าน json_loader โดยตรง
        try:
            from core.json_loader import load_tags_database
            self._tags_db = load_tags_database()
            return self._tags_db
        except Exception as e:
            logger.error(f"Error loading TAGS_DATABASE via json_loader: {e}")
            return None

    def _get_tags_by_mode(self, category: str, mode: str,
                          max_rating: str = 'explicit',
                          gender: Optional[str] = None) -> list:
        """Helper: ดึง tag list จาก flat DB กรองตาม category + mode + rating + gender
        
        mode 'group' แสดงทั้ง solo/couple/group (inherit)
        mode 'couple' แสดง solo+couple
        mode 'solo' แสดงแค่ solo
        """
        db = self._load_tags_db()
        if not db:
            return []
        
        items = db.get(category, [])
        norm = self._normalize_rating(max_rating)
        rating_rank = self._RATING_ORDER.index(norm) if norm in self._RATING_ORDER else 2
        
        # mode inheritance: group > couple > solo
        allowed_modes = {'solo'}
        if mode in ('couple', 'group'):
            allowed_modes.add('couple')
        if mode == 'group':
            allowed_modes.add('group')
        
        result = []
        for item in items:
            if item.get('deprecated', False):
                continue
            # mode check
            item_mode = item.get('mode', 'solo')
            item_modes = item_mode if isinstance(item_mode, list) else [item_mode]
            if not any(m in allowed_modes for m in item_modes):
                continue
            # rating check
            item_rating = self._normalize_rating(item.get('rating', 'safe'))
            item_rank = self._RATING_ORDER.index(item_rating) if item_rating in self._RATING_ORDER else 0
            if item_rank > rating_rank:
                continue
            # gender check (ถ้าระบุ)
            if gender:
                item_gender = item.get('gender', 'all')
                if item_gender not in ('all', gender, 'any'):
                    continue
            result.append(item)
        return result

    def _pick_prompt_from_items(self, items: list, count: int = 1) -> str:
        """สุ่ม tag จาก item list แล้วคืน prompt string"""
        if not items:
            return ''
        selected = random.sample(items, min(count, len(items)))
        prompts = []
        for item in selected:
            p = item.get('prompt', '')
            if p:
                # เอา token แรก (main tag) ถ้า main_only
                prompts.append(p.split(',')[0].strip())
        return ', '.join(p for p in prompts if p)

    # ==========================================
    # 🔍 RATING HELPERS
    # ==========================================

    _RATING_ORDER = ['safe', 'questionable', 'explicit']
    _RATING_NORMALIZE = {
        'sfw': 'safe', 'safe': 'safe',
        'ecchi': 'questionable', 'questionable': 'questionable',
        'nsfw': 'explicit', 'explicit': 'explicit',
        # schemas.db aliases
        'nsfw_soft': 'questionable',
        'nsfw_hard': 'explicit',
    }

    def _normalize_rating(self, rating: str) -> str:
        return self._RATING_NORMALIZE.get(rating.lower() if rating else '', 'safe')

    def _rating_allowed(self, recipe_rating: str, max_rating: str) -> bool:
        """Cumulative: recipe_rating tier <= max_rating tier"""
        norm     = self._normalize_rating(recipe_rating)
        norm_max = self._normalize_rating(max_rating)
        tier     = self._RATING_ORDER.index(norm)     if norm     in self._RATING_ORDER else 0
        tier_max = self._RATING_ORDER.index(norm_max) if norm_max in self._RATING_ORDER else 0
        return tier <= tier_max

    # ==========================================
    # 🔍 FILTER
    # ==========================================

    def get_recipes_filtered(
        self,
        mode: str,
        gender: Optional[str] = None
    ) -> Dict[str, List[Recipe]]:
        """Filter recipes by mode and gender → returns {'safe':[], 'questionable':[], 'explicit':[]}"""
        tiers: Dict[str, List[Recipe]] = {"safe": [], "questionable": [], "explicit": []}

        for recipe in self.recipes:
            if recipe.mode.lower() != mode.lower():
                continue
            if gender and gender.lower() != "all":
                if not self._gender_matches(recipe.gender, gender):
                    continue
            norm = self._normalize_rating(recipe.rating)
            if norm in tiers:
                tiers[norm].append(recipe)

        return tiers

    def _gender_matches(self, recipe_gender: str, requested_gender: str) -> bool:
        r_gen   = recipe_gender.lower()
        req_gen = requested_gender.lower()

        if r_gen == 'universal':                        return True
        if req_gen in ['hetero', 'mixed']:              return r_gen in ['hetero', 'mixed', 'universal']
        if req_gen == 'yuri':                           return r_gen in ['yuri', 'female', 'universal']
        if req_gen == 'yaoi':                           return r_gen in ['yaoi', 'male', 'universal']
        if req_gen == 'futa':                           return r_gen in ['futa', 'futanari', 'universal']
        if req_gen in ['gangbang', 'reverse', 'orgy', 'monster']:
            return r_gen in ['mixed', 'universal', req_gen]
        return r_gen == req_gen

    # ==========================================
    # 📝 PROMPT BUILDER
    # ==========================================

    def recipe_to_prompt(self, recipe: Recipe) -> Dict[str, str]:
        """Convert recipe to positive/negative prompts"""
        parts = []
        # ลำดับที่ดีสำหรับ prompt
        order = ['quality', 'base', 'character', 'hair', 'eyes', 'body', 'breasts',
                 'clothing', 'expression', 'action', 'scene', 'lighting', 'camera']

        def to_str(v):
            return ", ".join(v) if isinstance(v, list) else str(v)

        if isinstance(recipe.tags, str):
            return {"positive": recipe.tags, "negative": recipe.negative}
        if not isinstance(recipe.tags, dict):
            return {"positive": str(recipe.tags), "negative": recipe.negative}

        # เรียงตาม order ที่กำหนด
        for key in order:
            if key in recipe.tags and recipe.tags[key]:
                parts.append(to_str(recipe.tags[key]))
        
        # เพิ่ม keys ที่ไม่อยู่ใน order
        for key, value in recipe.tags.items():
            if key not in order and value:
                parts.append(to_str(value))

        return {"positive": ", ".join(parts), "negative": recipe.negative}

    # ==========================================
    # 📊 STATS
    # ==========================================

    def get_statistics(self) -> Dict[str, int]:
        return {
            'total':  len(self.recipes),
            'solo':   sum(1 for r in self.recipes if r.mode.lower() == 'solo'),
            'couple': sum(1 for r in self.recipes if r.mode.lower() == 'couple'),
            'group':  sum(1 for r in self.recipes if r.mode.lower() == 'group'),
        }

    # ==========================================
    # 🎲 RANDOM & RECOMMENDATION
    # ==========================================

    def get_random_recipe(
        self,
        mode: Optional[str] = None,
        gender: Optional[str] = None,
        rating: Optional[str] = None
    ) -> Optional[Recipe]:
        """
        สุ่มสูตรจาก recipes.json
        rating = cumulative max ('safe' | 'questionable' | 'explicit')
        """
        max_rating = self._normalize_rating(rating) if rating else 'explicit'
        candidates = [
            r for r in self.recipes
            if (not mode   or r.mode.lower() == mode.lower())
            and (not gender or gender.lower() == "all" or self._gender_matches(r.gender, gender))
            and self._rating_allowed(r.rating, max_rating)
        ]
        return random.choice(candidates) if candidates else None

    def get_popular_recipes(
        self, 
        limit: int = 10, 
        max_rating: str = 'safe',
        mode: Optional[str] = None,
        gender: Optional[str] = None
    ) -> List[Recipe]:
        """ดึงสูตรยอดนิยม — กรอง rating, mode, gender"""
        try:
            with open(self.stats_file, 'r', encoding='utf-8') as f:
                stats = json.load(f)

            popular_ids = stats.get('popular_recipes', [])
            usage_count = stats.get('usage_count', {})
            all_candidates = set(popular_ids)

            for recipe_id, _ in sorted(usage_count.items(), key=lambda x: x[1], reverse=True)[:20]:
                all_candidates.add(recipe_id)

            result = []
            for recipe_id in all_candidates:
                recipe = self.get_recipe_by_id(recipe_id)
                
                # กรอง rating
                if not recipe or not self._rating_allowed(recipe.rating, max_rating):
                    continue
                
                # กรอง mode
                if mode and recipe.mode.lower() != mode.lower():
                    continue
                
                # กรอง gender
                if gender and gender.lower() != "all":
                    if not self._gender_matches(recipe.gender, gender):
                        continue
                
                result.append(recipe)
                if len(result) >= limit:
                    break

            return result

        except Exception as e:
            logger.error(f"Error loading popular recipes: {e}")
            
            # Fallback: กรองทุก criteria
            allowed = []
            for r in self.recipes:
                if not self._rating_allowed(r.rating, max_rating):
                    continue
                if mode and r.mode.lower() != mode.lower():
                    continue
                if gender and gender.lower() != "all":
                    if not self._gender_matches(r.gender, gender):
                        continue
                allowed.append(r)
            
            return random.sample(allowed, min(limit, len(allowed)))

    def get_recommended_by_history(
        self,
        limit: int = 5,
        mode: Optional[str] = None,
        gender: Optional[str] = None,
        max_rating: str = 'safe'
    ) -> List[Recipe]:
        """แนะนำสูตรตาม history — กรอง rating cumulative"""
        try:
            with open(self.stats_file, 'r', encoding='utf-8') as f:
                stats = json.load(f)

            usage_count = stats.get('usage_count', {})
            last_used   = stats.get('last_used', {})

            if not usage_count and not last_used:
                return self.get_popular_recipes(
                    limit, 
                    max_rating=max_rating,
                    mode=mode,
                    gender=gender
                )

            scores = {}
            for recipe_id, count in usage_count.items():
                recipe = self.get_recipe_by_id(recipe_id)
                if not recipe:                                          continue
                if not self._rating_allowed(recipe.rating, max_rating): continue
                if mode   and recipe.mode.lower() != mode.lower():      continue
                if gender and gender.lower() != "all":
                    if not self._gender_matches(recipe.gender, gender): continue

                score = count * 2
                if recipe_id in last_used:
                    try:
                        days_ago = (datetime.now() - datetime.fromisoformat(last_used[recipe_id])).days
                        score += 5 if days_ago <= 7 else (2 if days_ago <= 30 else 0)
                    except Exception:
                        pass
                scores[recipe_id] = score

            result = []
            for recipe_id, _ in sorted(scores.items(), key=lambda x: x[1], reverse=True)[:limit]:
                recipe = self.get_recipe_by_id(recipe_id)
                if recipe:
                    result.append(recipe)

            if len(result) < limit:
                popular = self.get_popular_recipes(
                    limit - len(result), 
                    max_rating=max_rating,
                    mode=mode,
                    gender=gender
                )
                result.extend([r for r in popular if r not in result])

            return result[:limit]

        except Exception as e:
            logger.error(f"Error getting recommendations: {e}")
            return self.get_popular_recipes(
                limit, 
                max_rating=max_rating,
                mode=mode,
                gender=gender
            )

    # ==========================================
    # 🧬 HYBRID DYNAMIC GENERATOR (NEW v5.0)
    # ==========================================

    def _parse_db_tag(self, raw: str, main_only: bool = False) -> str:
        """
        Parse tag จาก format: 'emoji label | tag1, tag2, tag3'
        
        Args:
            raw: raw tag string
            main_only: ถ้า True จะเลือกแค่ tag แรก (tag หลัก)
        
        Returns:
            parsed tag string
        
        Examples:
            '👧 ผมสั้น | very short hair, pixie cut' 
            → main_only=False: 'very short hair, pixie cut'
            → main_only=True: 'very short hair'
        """
        # ถ้ามี | ให้เอาด้านขวา
        if '|' in raw:
            tags = raw.split('|', 1)[1].strip()
        else:
            tags = raw.strip()
        
        # ถ้า main_only=True ให้เอาแค่ tag แรก
        if main_only and ',' in tags:
            return tags.split(',')[0].strip()
        
        return tags

    def _collect_by_max_rating(self, section_dict: Dict, max_rating: str) -> List[str]:
        """
        รวม tags ทุกตัวใน section ที่ rating <= max_rating
        รองรับ nested dict (section → category → {rating, tags})
        """
        max_tier = self._RATING_ORDER.index(self._normalize_rating(max_rating))
        pool: List[str] = []

        def _recurse(obj: Dict) -> None:
            if not isinstance(obj, dict):
                return
            if 'tags' in obj and isinstance(obj['tags'], list):
                r    = self._normalize_rating(obj.get('rating', 'safe'))
                tier = self._RATING_ORDER.index(r) if r in self._RATING_ORDER else 0
                if tier <= max_tier:
                    pool.extend(obj['tags'])
                return
            for k, v in obj.items():
                if not k.startswith('_') and isinstance(v, dict):
                    _recurse(v)

        _recurse(section_dict)
        return pool

    def _pick(self, pool: List[str], count: int = 1, main_only: bool = True) -> str:
        """
        สุ่ม tags จาก pool และ parse
        
        Args:
            pool: list ของ tags
            count: จำนวน tags ที่ต้องการสุ่ม (default=1)
            main_only: ถ้า True จะเลือกแค่ tag หลักจากแต่ละรายการ (default=True)
        
        Returns:
            string ของ tags ที่ join ด้วย comma
        
        Example:
            pool = ['👧 ผมยาว | long hair, flowing hair', '🔴 แดง | red, crimson']
            _pick(pool, count=2, main_only=True) → 'long hair, red'
            _pick(pool, count=2, main_only=False) → 'long hair, flowing hair, red, crimson'
        """
        if not pool:
            return ''
        
        # ถ้า count > pool size ให้ใช้ทั้งหมด
        actual_count = min(count, len(pool))
        
        # สุ่มแบบไม่ซ้ำ
        selected = random.sample(pool, actual_count)
        
        # Parse แต่ละ tag
        parsed = [self._parse_db_tag(tag, main_only=main_only) for tag in selected]
        
        return ', '.join(parsed)

    def generate_dynamic_recipe(
        self,
        mode: str = 'solo',
        gender: str = 'female',
        max_rating: str = 'safe'
    ) -> Recipe:
        """
        สร้าง Recipe แบบ Dynamic โดยผสม:
          TAGS_DATABASE → appearance + actions (combinations ไม่จำกัด)
          recipes.json  → clothing + negative prompt (fallback)

        Args:
            mode:       'solo' | 'couple' | 'group'
            gender:     'female' | 'male' | 'futa' | 'hetero' | 'yuri' | 'yaoi'
            max_rating: 'safe' | 'questionable' | 'explicit'
        """
        db          = self._load_tags_db()
        mode_l      = mode.lower()
        gender_l    = gender.lower()
        norm_rating = self._normalize_rating(max_rating)
        tags: Dict[str, str] = {}

        # ── Quality ─────────────────────────────────────────────────
        quality_map = {
            'safe':         'score_9, score_8_up, source_anime, rating_safe',
            'questionable': 'score_9, score_8_up, source_anime, rating_questionable',
            'explicit':     'score_9, score_8_up, source_anime, rating_explicit',
        }
        tags['quality'] = quality_map[norm_rating]

        # ── Base ─────────────────────────────────────────────────────
        # ใช้ MODE_BASE_TAGS จาก tags_const แทน hardcode เพื่อให้ AI รู้
        # จำนวนตัวละครและเพศอย่างชัดเจน ไม่ fallback ไป 1girl, solo ผิดๆ
        base_map = {
            # Solo
            ('solo', 'female'): '1girl, solo',
            ('solo', 'male'):   '1boy, solo',
            ('solo', 'futa'):   '1futa, solo',
            ('solo', 'other'):  '1other, solo',
            ('solo', 'all'):    '1girl, solo',

            # Couple - Hetero / Generic
            ('couple', 'hetero'):    '1boy, 1girl, hetero couple',
            ('couple', 'female'):    '1boy, 1girl, hetero couple',
            ('couple', 'male'):      '1boy, 1girl, hetero couple',
            ('couple', 'mixed'):     '1boy, 1girl, hetero couple',
            ('couple', 'all'):       '1boy, 1girl, hetero couple',

            # Couple - Same Gender
            ('couple', 'yuri'):      '2girls, yuri',
            ('couple', 'yaoi'):      '2boys, yaoi',

            # Couple - Futa
            ('couple', 'futa'):      '1girl, 1futa, futanari',
            ('couple', 'futa_girl'): '1girl, 1futa, futanari',
            ('couple', 'futa_boy'):  '1boy, 1futa, futanari',
            ('couple', 'futa_futa'): '2futas, futanari',

            # Group - Standard
            ('group', 'hetero'):     '1boy, multiple girls, group sex',
            ('group', 'female'):     'multiple boys, 1girl, gangbang',
            ('group', 'male'):       '1boy, multiple girls, reverse gangbang',
            ('group', 'mixed'):      'multiple boys and girls, orgy',
            ('group', 'all'):        'multiple boys and girls, orgy',
            ('group', 'gangbang'):   'multiple boys, 1girl, gangbang',
            ('group', 'reverse'):    '1boy, multiple girls, reverse gangbang',
            ('group', 'yuri'):       'multiple girls, yuri',
            ('group', 'yaoi'):       'multiple boys, yaoi',
            ('group', 'orgy'):       'multiple boys and girls, orgy',
            ('group', 'futa'):       'multiple futas, 1girl, futanari',
            ('group', 'monster'):    'monster, tentacles, 1girl',
        }
        tags['base'] = base_map.get(
            (mode_l, gender_l),
            base_map.get((mode_l, 'all'), '1girl, solo')  # fallback ตาม mode ก่อน ไม่ใช่ solo ตรงๆ
        )

        # ── Gender key สำหรับ TAGS_DATABASE ─────────────────────────
        # สร้าง map ที่ถูกต้อง: couple/group modes ต้องรู้ว่า appearance ของ "ฝั่งหญิง/ชาย" ใน scene
        # yaoi = 2boys → ไม่ควรดึง body_details_female มาเลย
        # hetero = 1boy+1girl → ดึง female appearance เป็น focus (OK)
        # yuri = 2girls → female (OK)
        _GENDER_KEY_MAP = {
            # solo
            'female': 'female', 'male': 'male', 'futa': 'futa', 'other': 'female',
            # couple
            'hetero': 'female',   # focus on female appearance
            'yuri': 'female',
            'yaoi': 'male',       # ← FIX: yaoi ต้องดึง male body details ไม่ใช่ female
            'futa': 'futa',
            'futa_girl': 'futa',
            'futa_boy': 'futa',
            'futa_futa': 'futa',
            # group
            'gangbang': 'female',
            'reverse': 'female',
            'mixed': 'female',
            'orgy': 'female',
            'monster': 'female',
        }
        db_gender_key = _GENDER_KEY_MAP.get(gender_l, 'female')

        # ── Character Appearance (จาก flat TAGS_DATABASE) ─────────────
        # ดึงจาก character_appearance, character_hair, character_body (mode=solo ใช้ได้ทุก mode)
        if db:
            # Hair
            hair_items = self._get_tags_by_mode('character_hair', mode_l, 'safe', db_gender_key)
            hair_subs = [i for i in hair_items if i.get('subcategory') in ('hair_style', 'hair_color')]
            if hair_subs:
                picked = random.sample(hair_subs, min(2, len(hair_subs)))
                tags['hair'] = ', '.join(i.get('prompt','').split(',')[0].strip() for i in picked if i.get('prompt'))

            # Eyes
            app_items = self._get_tags_by_mode('character_appearance', mode_l, 'safe', db_gender_key)
            eye_items = [i for i in app_items if i.get('subcategory') == 'eye_color']
            if eye_items:
                tags['eyes'] = random.choice(eye_items).get('prompt','').split(',')[0].strip()

            # Body
            body_items = self._get_tags_by_mode('character_body', mode_l, 'safe', db_gender_key)
            body_parts = []
            for sub in random.sample(['build', 'height', 'skin_tone'], min(2, 3)):
                sub_items = [i for i in body_items if i.get('subcategory') == sub]
                if sub_items:
                    body_parts.append(random.choice(sub_items).get('prompt','').split(',')[0].strip())
            # Breast size (female/futa only)
            if db_gender_key in ('female', 'futa'):
                b_cat = 'body_details_futa' if db_gender_key == 'futa' else 'body_details_female'
                b_rating = 'safe' if norm_rating == 'safe' else norm_rating
                b_items = self._get_tags_by_mode(b_cat, mode_l, b_rating)
                b_sub = [i for i in b_items if i.get('subcategory') == 'breasts']
                if b_sub:
                    body_parts.append(random.choice(b_sub).get('prompt','').split(',')[0].strip())
            if body_parts:
                tags['body'] = ', '.join(p for p in body_parts if p)

            # Explicit body details (NSFW only)
            if norm_rating == 'explicit':
                exp_cat = 'body_details_male' if db_gender_key == 'male' else \
                          'body_details_futa' if db_gender_key == 'futa' else 'body_details_female'
                exp_items = self._get_tags_by_mode(exp_cat, mode_l, 'explicit')
                exp_parts = []
                for sub in ['genitals', 'anatomy', 'arousal_state']:
                    sub_items = [i for i in exp_items if i.get('subcategory') == sub]
                    if sub_items:
                        exp_parts.append(random.choice(sub_items).get('prompt','').split(',')[0].strip())
                if exp_parts:
                    tags['explicit_details'] = ', '.join(p for p in exp_parts if p)

        # ── Actions (จาก flat TAGS_DATABASE กรองตาม mode + rating) ─────
        # ใช้ _get_tags_by_mode() เพราะ DB ไม่มี key 'couple'/'group' — มีแค่ field mode ต่อ tag
        if db:
            if mode_l == 'solo':
                act_items = self._get_tags_by_mode('actions_general', 'solo', norm_rating, db_gender_key)
                act_items += self._get_tags_by_mode('actions_intimate', 'solo', norm_rating, db_gender_key)
                if act_items:
                    val = random.choice(act_items).get('prompt','').split(',')[0].strip()
                    if val:
                        tags['action'] = val

            elif mode_l == 'couple':
                if norm_rating == 'explicit':
                    # Explicit couple: actions_explicit mode=couple
                    act_items = self._get_tags_by_mode('actions_explicit', 'couple', 'explicit')
                    main_acts = [i for i in act_items if i.get('subcategory') in ('penetration', 'foreplay', 'positions') and i.get('mode') == 'couple']
                    pool = main_acts if main_acts else [i for i in act_items if i.get('mode') == 'couple']
                    if not pool:
                        pool = act_items
                    if pool:
                        val = random.choice(pool).get('prompt','').split(',')[0].strip()
                        if val:
                            tags['action'] = val
                    # Finish 30%
                    if random.random() < 0.3:
                        fin_items = self._get_tags_by_mode('fluids_effects', 'couple', 'explicit')
                        fin_items = [i for i in fin_items if i.get('mode') == 'couple']
                        if not fin_items:
                            fin_items = self._get_tags_by_mode('fluids_effects', 'solo', 'explicit')
                        if fin_items:
                            fin_val = random.choice(fin_items).get('prompt','').split(',')[0].strip()
                            if fin_val:
                                tags['finish'] = fin_val
                else:
                    # SFW/Ecchi couple: actions_intimate mode=couple + foreplay
                    act_items = self._get_tags_by_mode('actions_intimate', 'couple', norm_rating)
                    couple_acts = [i for i in act_items if i.get('subcategory') in ('foreplay', 'dates') and i.get('mode') == 'couple']
                    pool = couple_acts if couple_acts else act_items
                    if pool:
                        val = random.choice(pool).get('prompt','').split(',')[0].strip()
                        if val:
                            tags['action'] = val
                    else:
                        tags['action'] = random.choice(['holding hands', 'hugging', 'kissing', 'cuddling', 'lying together', 'eye contact'])
                    tags['interaction'] = 'couple, looking at each other'

            elif mode_l == 'group':
                if norm_rating == 'explicit':
                    # Explicit group: actions_intimate mode=group + actions_explicit mode=group
                    act_items = self._get_tags_by_mode('actions_intimate', 'group', 'explicit')
                    act_items += self._get_tags_by_mode('actions_explicit', 'group', 'explicit')
                    group_acts = [i for i in act_items if i.get('mode') == 'group']
                    pool = group_acts if group_acts else act_items
                    if pool:
                        val = random.choice(pool).get('prompt','').split(',')[0].strip()
                        if val:
                            tags['action'] = val
                    # Finish 30%
                    if random.random() < 0.3:
                        fin_items = self._get_tags_by_mode('fluids_effects', 'group', 'explicit')
                        if not fin_items:
                            fin_items = self._get_tags_by_mode('fluids_effects', 'couple', 'explicit')
                        if fin_items:
                            fin_val = random.choice(fin_items).get('prompt','').split(',')[0].strip()
                            if fin_val:
                                tags['finish'] = fin_val
                else:
                    # SFW/Ecchi group: actions_intimate mode=group
                    act_items = self._get_tags_by_mode('actions_intimate', 'group', norm_rating)
                    group_acts = [i for i in act_items if i.get('mode') == 'group']
                    if group_acts:
                        val = random.choice(group_acts).get('prompt','').split(',')[0].strip()
                        if val:
                            tags['action'] = val
                    else:
                        tags['action'] = random.choice(['standing together', 'group photo', 'sitting together', 'gathered together', 'group hug', 'multiple people'])
                    tags['interaction'] = 'multiple people, group shot'

        # ── Scene (จาก TAGS_DATABASE) ────────────────────────────────
        if db:
            scene_db  = db.get('scene', {})
            
            # Location: กรองตาม rating
            loc_sec = scene_db.get('location', {})
            if loc_sec:
                # SFW: ห้าม bedroom, bathroom
                # Ecchi+: อนุญาตทุกที่
                if norm_rating == 'safe':
                    # กรอง location ที่เหมาะกับ SFW
                    safe_loc_pool = []
                    def collect_safe_loc(obj):
                        if not isinstance(obj, dict):
                            return
                        if 'tags' in obj and isinstance(obj['tags'], list):
                            for tag in obj['tags']:
                                tag_lower = tag.lower()
                                # ข้าม bedroom, bathroom, love hotel
                                if not any(x in tag_lower for x in ['bedroom', 'bathroom', 'hotel', 'bed']):
                                    safe_loc_pool.append(tag)
                            return
                        for k, v in obj.items():
                            if not k.startswith('_') and isinstance(v, dict):
                                collect_safe_loc(v)
                    collect_safe_loc(loc_sec)
                    loc_pool = safe_loc_pool
                else:
                    loc_pool = self._collect_by_max_rating(loc_sec, 'safe')
            else:
                loc_pool = []
            
            # Atmosphere: ใช้ safe rating
            atm_pool  = self._collect_by_max_rating(scene_db.get('atmosphere', {}), 'safe')
            cam_pool  = self._collect_by_max_rating(scene_db.get('camera', {}), 'safe')

            # สุ่ม 1 location + 1 atmosphere (main tag only)
            if loc_pool:
                tags['scene'] = self._pick(loc_pool, count=1, main_only=True)
                if atm_pool:
                    tags['scene'] += ', ' + self._pick(atm_pool, count=1, main_only=True)
            
            # Camera - สุ่ม 1 (main tag only)
            val = self._pick(cam_pool, count=1, main_only=True)
            if val:
                tags['camera'] = val

        # ── Clothing (จาก TAGS_DATABASE ถ้ามี, fallback recipes.json) ───
        clothing_val = ''
        if db_gender and norm_rating == 'safe':
            # SFW: ลอง get จาก clothing section
            clothing_sec = app.get('clothing', {})
            if clothing_sec:
                clothing_pool = self._collect_by_max_rating(clothing_sec, 'safe')
                clothing_val = self._pick(clothing_pool, count=1, main_only=True) if clothing_pool else ''
        
        if not clothing_val:
            # Fallback: ใช้จาก recipes.json
            ref_with_clothing = [
                r for r in self.recipes
                if r.mode.lower() == mode_l
                and self._rating_allowed(r.rating, norm_rating)
                and isinstance(r.tags, dict)
                and r.tags.get('clothing')
            ]
            if ref_with_clothing:
                clothing_val = random.choice(ref_with_clothing).tags['clothing']
        
        if clothing_val:
            tags['clothing'] = clothing_val
        
        # ── Expression (ใบหน้า/อารมณ์) - ถ้า SFW/Ecchi ──────────────────
        if norm_rating != 'explicit' and db_gender:
            expr_sec = app.get('expression', {})
            if expr_sec:
                expr_pool = self._collect_by_max_rating(expr_sec, norm_rating)
                expr_val = self._pick(expr_pool, count=1, main_only=True) if expr_pool else ''
                if expr_val:
                    tags['expression'] = expr_val

        # ── Negative prompt จาก recipes.json ─────────────────────────
        ref_neg = [
            r for r in self.recipes
            if self._rating_allowed(r.rating, norm_rating) and r.negative
        ]
        negative_prompt = random.choice(ref_neg).negative if ref_neg else ''

        # ── สร้าง Recipe object ───────────────────────────────────────
        rating_label = {'safe': 'SFW', 'questionable': 'Ecchi', 'explicit': 'NSFW'}
        gender_label = {
            'female': 'Female', 'male': 'Male',   'futa':  'Futa',
            'hetero': 'Mixed',  'yuri': 'Yuri',   'yaoi':  'Yaoi',
            'other':  'Other',
        }
        mode_label = {'solo': 'Solo', 'couple': 'Couple', 'group': 'Group'}

        g_th = {'female': 'หญิง', 'male': 'ชาย', 'futa': 'ฟูตะ',
                'hetero': 'เฮเทโร', 'yuri': 'ยูริ', 'yaoi': 'ยาโอย', 'other': 'อื่นๆ'}
        m_th = {'solo': 'โซโล่', 'couple': 'คู่', 'group': 'กลุ่ม'}

        return Recipe(
            id=f'dynamic_{mode_l}_{gender_l}_{norm_rating}_{random.randint(1000,9999)}',
            name=f'🎲 Dynamic {mode_label.get(mode_l, mode_l)} ({gender_label.get(gender_l, gender_l)})',
            name_th=f'🎲 สุ่มอัตโนมัติ {m_th.get(mode_l, mode_l)} ({g_th.get(gender_l, gender_l)})',
            rating=rating_label.get(norm_rating, 'SFW'),
            mode=mode_label.get(mode_l, mode_l),
            gender=gender_label.get(gender_l, gender_l),
            difficulty='beginner',
            tags=tags,
            negative=negative_prompt,
            tips='สุ่มใหม่ได้เรื่อยๆ — แต่ละครั้งได้ combinations ไม่ซ้ำกัน',
            description='Dynamic recipe generated from TAGS_DATABASE + recipes.json',
            description_th='สูตรที่ generate จาก TAGS_DATABASE ผสม recipes.json — combinations ไม่จำกัด',
        )

    # ==========================================
    # 📋 RECORD & LOOKUP
    # ==========================================

    def record_usage(self, recipe_id: str):
        """บันทึกการใช้สูตร — ข้าม dynamic recipes"""
        if recipe_id.startswith('dynamic_'):
            return

        try:
            # BUG-11 FIX: ถ้า stats_file ถูกลบหลัง init → recreate ก่อน read
            if not self.stats_file.exists():
                logger.warning(f"[RecipeManager] stats_file missing, recreating: {self.stats_file}")
                self._init_paths()

            with open(self.stats_file, 'r', encoding='utf-8') as f:
                stats = json.load(f)

            usage_count = stats.get('usage_count', {})
            usage_count[recipe_id] = usage_count.get(recipe_id, 0) + 1
            stats['usage_count'] = usage_count

            last_used = stats.get('last_used', {})
            last_used[recipe_id] = datetime.now().isoformat()
            stats['last_used'] = last_used

            with open(self.stats_file, 'w', encoding='utf-8') as f:
                json.dump(stats, f, ensure_ascii=False, indent=2)

        except Exception as e:
            logger.error(f"Error recording usage: {e}")

    def get_recipe_by_id(self, recipe_id: str) -> Optional[Recipe]:
        for recipe in self.recipes:
            if recipe.id == recipe_id:
                return recipe
        return None


# ==========================================
# 🎯 SINGLETON ACCESS
# ==========================================
def get_recipe_manager() -> RecipeManager:
    return RecipeManager()
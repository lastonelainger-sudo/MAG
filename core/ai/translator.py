# 📅 VERSION: 3.0.0
# (ย้ายมาจาก core/ai_engine.py Section B บรรทัด 355-926)
from __future__ import annotations
from typing import Dict, List, Optional

"""
Thai to English Translator
แปลภาษาไทยเป็นอังกฤษสำหรับ Prompt
ไม่ต้องพึ่ง Ollama - ใช้ Dictionary + Pattern Matching
"""

import re
import json
from pathlib import Path


class ThaiToEnglishTranslator:
    """แปลภาษาไทยเป็นอังกฤษสำหรับ Stable Diffusion Prompts"""
    
    def __init__(self, dictionary_path: Optional[str] = None):
        self.dictionary = self._load_dictionary(dictionary_path)
        self.patterns = self._load_patterns()
        
    def _load_dictionary(self, path: Optional[str]) -> Dict[str, str]:
        """โหลดพจนานุกรม Thai→EN"""
        
        # พจนานุกรมพื้นฐาน
        default_dict = {
            # ตัวละคร
            "ผู้หญิง": "girl",
            "ผู้ชาย": "boy",
            "หญิง": "girl",
            "ชาย": "boy",
            "คน": "person",
            "เด็ก": "child",
            "เด็กผู้หญิง": "little girl",
            "เด็กผู้ชาย": "little boy",
            
            # ท่าทาง
            "ยืน": "standing",
            "นั่ง": "sitting",
            "นอน": "lying down",
            "วิ่ง": "running",
            "เดิน": "walking",
            "กระโดด": "jumping",
            "มองกล้อง": "looking at viewer",
            "หันหลัง": "from behind",
            "ยิ้ม": "smile",
            "หัวเราะ": "laughing",
            
            # เสื้อผ้า
            "ชุดกะลาสี": "sailor uniform",
            "ชุดว่ายน้ำ": "swimsuit",
            "ชุดกิโมโน": "kimono",
            "ชุดนักเรียน": "school uniform",
            "เดรส": "dress",
            "กระโปรง": "skirt",
            "กางเกง": "pants",
            "เสื้อ": "shirt",
            
            # ผม
            "ผมยาว": "long hair",
            "ผมสั้น": "short hair",
            "ผมดำ": "black hair",
            "ผมน้ำตาล": "brown hair",
            "ผมบลอนด์": "blonde hair",
            "ผมแดง": "red hair",
            "ผมขาว": "white hair",
            "ทวินเทล": "twintails",
            "หางม้า": "ponytail",
            
            # สถานที่
            "ชายหาด": "beach",
            "ป่า": "forest",
            "ภูเขา": "mountain",
            "ทะเล": "ocean",
            "สวน": "garden",
            "เมือง": "city",
            "ถนน": "street",
            "ห้อง": "room",
            "โรงเรียน": "school",
            "บ้าน": "house",
            
            # สภาพอากาศ
            "แดด": "sunny",
            "ฝน": "rain",
            "เมว": "cloudy",
            "หิมะ": "snow",
            "พระอาทิตย์ตก": "sunset",
            "พระอาทิตย์ขึ้น": "sunrise",
            "กลางคืน": "night",
            "กลางวัน": "day",
            
            # คุณภาพ
            "สวย": "beautiful",
            "น่ารัก": "cute",
            "เท่": "cool",
            "ละเอียด": "detailed",
            "คมชัด": "sharp",
            "สีสด": "vibrant colors",
            
            # สไตล์
            "อนิเมะ": "anime",
            "การ์ตูน": "cartoon",
            "สมจริง": "realistic",
            "วาดเส้น": "line art",
            "ระบายสี": "painting",
            "สามมิติ": "3d render",
            
            # อื่นๆ
            "คนเดียว": "solo",
            "สองคน": "2girls",
            "หลายคน": "multiple people",
            "พื้นหลัง": "background",
            "แสง": "lighting",
            "มุมกล้อง": "camera angle",
        }
        
        # ถ้ามีไฟล์พจนานุกรมเพิ่มเติม
        if path and Path(path).exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    custom_dict = json.load(f)
                    default_dict.update(custom_dict)
            except Exception as e:
                logger.warning(f"Warning: Cannot load custom dictionary: {e}")
        
        return default_dict
    
    def _load_patterns(self) -> List[Tuple[str, str]]:
        """โหลด Pattern สำหรับแปลวลี"""
        return [
            # จำนวน + คน
            (r"(\d+)\s*คน", r"\1person"),
            (r"(\d+)\s*ผู้หญิง", r"\1girl"),
            (r"(\d+)\s*ผู้ชาย", r"\1boy"),
            
            # สี + สิ่งของ
            (r"ผม(สี)?(\w+)", r"\2 hair"),
            (r"ตา(สี)?(\w+)", r"\2 eyes"),
            (r"เสื้อ(สี)?(\w+)", r"\2 shirt"),
            
            # คำขยาย + คำนาม
            (r"(สวย|น่ารัก|เท่)\s*มาก", r"very \1"),
        ]
    
    def translate(self, thai_text: str) -> str:
        """
        แปลข้อความไทยเป็นอังกฤษ
        
        Args:
            thai_text: ข้อความภาษาไทย
            
        Returns:
            ข้อความภาษาอังกฤษ
        """
        if not thai_text or not thai_text.strip():
            return ""
        
        result = thai_text
        
        # 1. แปลตาม Dictionary (คำต่อคำ)
        for thai_word, english_word in self.dictionary.items():
            # แปลแบบ case-insensitive
            pattern = re.compile(re.escape(thai_word), re.IGNORECASE)
            result = pattern.sub(english_word, result)
        
        # 2. แปลตาม Pattern (วลี)
        for thai_pattern, english_pattern in self.patterns:
            result = re.sub(thai_pattern, english_pattern, result)
        
        # 3. ทำความสะอาด
        result = self._clean_result(result)
        
        return result
    
    def _clean_result(self, text: str) -> str:
        """ทำความสะอาดผลลัพธ์"""
        # ลบช่องว่างซ้อน
        text = re.sub(r'\s+', ' ', text)
        
        # ลบช่องว่างหน้า comma
        text = re.sub(r'\s*,\s*', ', ', text)
        
        # Trim
        text = text.strip()
        
        return text
    
    def translate_with_context(self, thai_text: str, context: str = "general") -> Dict[str, str]:
        """
        แปลพร้อมบริบท
        
        Args:
            thai_text: ข้อความไทย
            context: บริบท (character, scenery, style, etc.)
            
        Returns:
            dict ที่มี translated text + suggestions
        """
        translated = self.translate(thai_text)
        
        # เพิ่ม Context-aware suggestions
        suggestions = self._get_context_suggestions(context)
        
        return {
            "original": thai_text,
            "translated": translated,
            "suggestions": suggestions,
            "context": context
        }
    
    def _get_context_suggestions(self, context: str) -> List[str]:
        """แนะนำคำเพิ่มเติมตาม Context"""
        context_map = {
            "character": ["1girl", "solo", "portrait", "detailed face"],
            "scenery": ["scenery", "landscape", "detailed background", "nature"],
            "style": ["masterpiece", "best quality", "detailed", "high resolution"],
            "action": ["dynamic pose", "motion blur", "action scene"],
        }
        
        return context_map.get(context, [])
    
    def batch_translate(self, thai_texts: List[str]) -> List[str]:
        """แปลหลายข้อความพร้อมกัน"""
        return [self.translate(text) for text in thai_texts]


# ==========================================
# HELPER FUNCTIONS
# ==========================================

_translator_instance: Optional[ThaiToEnglishTranslator] = None


def get_thai_translator() -> ThaiToEnglishTranslator:
    """ดึง ThaiToEnglishTranslator Singleton"""
    global _translator_instance
    if _translator_instance is None:
        _translator_instance = ThaiToEnglishTranslator()
    return _translator_instance


class _PathsCompat:
    """Backward-compat shim: paths.translation_file → get_data_path(...)"""
    @property
    def translation_file(self):
        return get_data_path("assets/i18n/th_TH.json")

paths = _PathsCompat()
# AutoTranslator100 — merged from auto_translator.py
class AutoTranslator100:
    """แปลอัตโนมัติ 100% ด้วย Enhanced Translation System"""
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if AutoTranslator100._initialized:
            return
        
        self.translations = {}
        self.auto_rules = self._build_auto_rules()
        self._load_translations()
        AutoTranslator100._initialized = True
    
    def _build_auto_rules(self):
        """สร้างกฎการแปลอัตโนมัติ"""
        return {
            'score_map': {
                'score_9': 'คุณภาพสูงสุด',
                'score_8_up': 'คุณภาพสูง',
                'score_7_up': 'คุณภาพดี',
                'score_6_up': 'คุณภาพปานกลาง'
            },
            'rating_map': {
                'rating_safe': 'ปลอดภัย',
                'rating_questionable': 'เซ็กซี่',
                'rating_explicit': '18+'
            },
            'source_map': {
                'source_anime': 'สไตล์อนิเมะ',
                'source_cartoon': 'สไตล์การ์ตูน',
                'source_furry': 'สไตล์ขนฟู',
                'source_pony': 'สไตล์โพนี่'
            }
        }
    
    def _load_translations(self):
        """โหลด translations — ลอง enhanced → plain → th_TH.json (fallback หลัก)"""
        try:
            base_dir = Path(__file__).parent.parent / 'data'

            # 1. ลองหา tags_translation_enhanced.json ก่อน
            enhanced_file = base_dir / 'tags_translation_enhanced.json'
            if enhanced_file.exists():
                with open(enhanced_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                for category, tags in data.get('translations', {}).items():
                    for en, th in tags.items():
                        self.translations[en.lower()] = th
                logger.debug(f"✅ โหลด {len(self.translations)} คำแปลจาก tags_translation_enhanced.json")
                return

            # 2. ลอง tags_translation.json
            trans_file = base_dir / 'tags_translation.json'
            if trans_file.exists():
                with open(trans_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                for category, tags in data.get('translations', {}).items():
                    for en, th in tags.items():
                        self.translations[en.lower()] = th
                logger.debug(f"✅ โหลด {len(self.translations)} คำแปลจาก tags_translation.json")
                return

            # 3. Fallback หลัก: th_TH.json (มีอยู่จริงในโปรเจค)
            thtj_file = base_dir / 'assets' / 'i18n' / 'th_TH.json'
            if thtj_file.exists():
                with open(thtj_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                # th_TH.json เป็น flat dict {en: th} โดยตรง
                raw = data.get('translations', data) if 'translations' in data else data
                for k, v in raw.items():
                    if isinstance(v, str):
                        self.translations[k.lower()] = v
                    elif isinstance(v, dict):
                        for en, th in v.items():
                            self.translations[en.lower()] = th
                logger.debug(f"✅ AutoTranslator: โหลด {len(self.translations)} คำแปลจาก th_TH.json (fallback)")
                return

            logger.warning("⚠️ ไม่พบไฟล์ translation (ทั้ง enhanced, plain, th_TH)")

        except Exception as e:
            logger.error(f"❌ Error loading translations: {e}")
    
    def translate(self, text: str) -> str:
        """แปล tags text อัตโนมัติ 100%"""
        if not text or not text.strip():
            return ""
        
        # แยก tags
        tags = [t.strip() for t in text.replace(';', ',').split(',') if t.strip()]
        
        # แปลแต่ละ tag
        translated = []
        for tag in tags:
            result = self.translate_tag(tag)
            translated.append(result)
        
        return ', '.join(translated)
    
    def translate_tag(self, tag: str) -> str:
        """แปล tag เดี่ยวด้วย AI-powered rules"""
        tag_lower = tag.lower().strip()
        
        # 1. ตรวจสอบใน translations dictionary
        if tag_lower in self.translations:
            return self.translations[tag_lower]
        
        # 2. Pattern: score_X
        if tag_lower in self.auto_rules['score_map']:
            return self.auto_rules['score_map'][tag_lower]
        
        # 3. Pattern: rating_X
        if tag_lower in self.auto_rules['rating_map']:
            return self.auto_rules['rating_map'][tag_lower]
        
        # 4. Pattern: source_X
        if tag_lower in self.auto_rules['source_map']:
            return self.auto_rules['source_map'][tag_lower]
        
        # 5. Pattern: "NUMBER + CHARACTER" (1girl, 2boys, etc.)
        match = re.match(r'(\d+)(girl|boy|futa)', tag_lower)
        if match:
            num = match.group(1)
            char_type = match.group(2)
            char_map = {'girl': 'หญิง', 'boy': 'ชาย', 'futa': 'ฟูตะ'}
            return f"{num} {char_map.get(char_type, char_type)}"
        
        # 6. Pattern: "multiple CHARACTERS"
        if tag_lower.startswith('multiple '):
            char = tag_lower.replace('multiple ', '')
            char_map = {
                'girls': 'หญิงหลายคน', 'boys': 'ชายหลายคน',
                'characters': 'หลายตัวละคร', 'people': 'หลายคน'
            }
            if char in char_map:
                return char_map[char]
        
        # 7. Pattern: "COLOR + HAIR/EYES"
        if tag_lower.endswith(' hair') or tag_lower.endswith(' eyes'):
            parts = tag_lower.split()
            if len(parts) == 2:
                modifier, noun = parts
                # ใช้คำที่แปลแล้วจาก dictionary ถ้ามี
                modifier_th = self.translations.get(modifier, modifier)
                if noun == 'hair':
                    return f"ผม{modifier_th}" if modifier_th != modifier else tag
                elif noun == 'eyes':
                    return f"ตา{modifier_th}" if modifier_th != modifier else tag
        
        # 8. Pattern: "SIZE + BREASTS"
        if 'breast' in tag_lower:
            size_words = ['small', 'medium', 'large', 'huge', 'gigantic', 'flat', 'perky']
            for size in size_words:
                if size in tag_lower:
                    size_th = self.translations.get(size, size)
                    return f"หน้าอก{size_th}"
        
        # 9. Pattern: "VERBing" (actions)
        if tag_lower.endswith('ing') and len(tag_lower) > 4:
            # ตรวจสอบใน dictionary ก่อน
            verb_th = self.translations.get(tag_lower, None)
            if verb_th:
                return verb_th
        
        # 10. Pattern: "AGEs" (20s, 30s, etc.)
        if re.match(r'^\d{1,2}s$', tag_lower):
            decade = tag_lower[:-1]
            return f"วัย ({decade})"
        
        # 11. Pattern: "X cup"
        if ' cup' in tag_lower:
            cup = tag_lower.replace(' cup', '').strip().upper()
            return f"ถ้วย {cup}"
        
        # 12. Pattern: "X years old"
        if 'years old' in tag_lower or 'year old' in tag_lower:
            years = tag_lower.replace(' years old', '').replace(' year old', '').strip()
            return f"{years} ปี"
        
        # 13. ถ้าแปลไม่ได้ทั้งหมด ใช้คำเดิม (EN)
        return tag


# Singleton
_auto_translator = None

def get_auto_translator():
    """Singleton getter (inlined from auto_translator.py)"""
    return AutoTranslator100()


class TagsTranslator:
    """Singleton Class สำหรับแปล Tags EN -> TH โดยใช้ไฟล์รวมและ AI Logic"""
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(TagsTranslator, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        if TagsTranslator._initialized:
            return
            
        self.translations: Dict[str, str] = {}
        self._load_translations()
        TagsTranslator._initialized = True
    
    def _load_translations(self):
        """โหลดข้อมูลจากไฟล์ th_TH.json ผ่านระบบ Path กลาง"""
        try:
            # ✅ ใช้ paths.translation_file (ชี้ไปที่ data/assets/i18n/th_TH.json)
            target_file = paths.translation_file
            
            if target_file.exists():
                with open(target_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # รองรับโครงสร้างไฟล์ทั้งแบบเก่าและแบบใหม่
                raw_trans = data.get('translations', data) if 'translations' in data else data
                
                # Flatten Dictionary (แปลงเป็น key-value ชั้นเดียว)
                for key, val in raw_trans.items():
                    if isinstance(val, dict):
                         for en, th in val.items():
                             self.translations[en.lower()] = th
                    else:
                        self.translations[key.lower()] = val
                        
                logger.info(f"✅ TagsTranslator: Loaded {len(self.translations)} words")
            else:
                logger.warning(f"⚠️ TagsTranslator: Translation file not found at {target_file}")
                
        except Exception as e:
            logger.error(f"❌ Error loading translations: {e}")

    def translate(self, text: str, separator: str = ', ') -> str:
        """แปลข้อความที่มีหลาย Tags"""
        if not text: return ""
        tags = [t.strip() for t in text.replace(';', ',').split(',') if t.strip()]
        return separator.join([self.translate_tag(t) for t in tags])

    def translate_tag(self, tag: str) -> str:
        """แปล Tag เดียว (เช็ค Dict -> ถ้าไม่มีให้ AutoTranslator จัดการ)"""
        tag_lower = tag.lower().strip()
        
        # 1. เช็คใน Dictionary (แม่นยำสุด เร็วสุด)
        if tag_lower in self.translations:
            return self.translations[tag_lower]
            
        # 2. ให้ AutoTranslator ช่วยเดา (Pattern Matching)
        # ไม่ต้องเขียน logic ซ้ำที่นี่ เรียกใช้จาก class ผู้เชี่ยวชาญเลย
        return get_auto_translator().translate_tag(tag)

    def get_stats(self) -> Dict:
        """ดูสถิติ"""
        return {
            'total_cached': len(self.translations),
            'source': str(paths.translation_file)
        }

# ฟังก์ชันเรียกใช้งานแบบง่าย
def get_translator() -> TagsTranslator:
    return TagsTranslator()

if __name__ == "__main__":
    # Test Code
    t = get_translator()
    print(t.translate("1girl, blue eyes, long hair, sitting"))


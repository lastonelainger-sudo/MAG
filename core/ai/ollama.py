# 📅 VERSION: 3.0.0
# (ย้ายมาจาก core/ai_engine.py Section D บรรทัด 1332-1615)
from __future__ import annotations
from typing import Dict, List, Optional

"""
Ollama Manager
จัดการ Ollama Models - ดึงรายชื่อ, เลือกโมเดล, เช็คสถานะ
"""

import subprocess
import json


class OllamaManager:
    """จัดการ Ollama Models"""
    
    def __init__(self):
        self.ollama_available = False
        self.ollama = None
        self.default_model = "llama3.2"
        
        # เช็คว่า Ollama พร้อมใช้งานไหม
        self._check_availability()
    
    def _check_availability(self) -> bool:
        """เช็คว่า Ollama พร้อมใช้งานไหม"""
        try:
            import ollama
            self.ollama = ollama
            self.ollama_available = True
            return True
        except ImportError:
            self.ollama_available = False
            return False
    
    def is_available(self) -> bool:
        """เช็คว่า Ollama พร้อมใช้งาน"""
        return self.ollama_available
    
    def get_installed_models(self) -> List[Dict[str, str]]:
        """
        ดึงรายชื่อโมเดลที่ติดตั้งไว้
        
        Returns:
            List of {name, size, modified}
        """
        if not self.ollama_available:
            return []
        
        try:
            # เรียก ollama list
            models_response = self.ollama.list()
            
            models = []
            
            # แปลง response เป็น list
            if hasattr(models_response, 'models'):
                for model in models_response.models:
                    models.append({
                        'name': model.model if hasattr(model, 'model') else str(model),
                        'size': self._format_size(getattr(model, 'size', 0)),
                        'modified': str(getattr(model, 'modified_at', 'Unknown'))
                    })
            elif isinstance(models_response, dict) and 'models' in models_response:
                for model in models_response['models']:
                    models.append({
                        'name': model.get('name', str(model)),
                        'size': self._format_size(model.get('size', 0)),
                        'modified': str(model.get('modified_at', 'Unknown'))
                    })
            
            return models
            
        except Exception as e:
            logger.error(f"Error getting models: {e}")
            # Fallback: ลองใช้ subprocess
            return self._get_models_via_subprocess()
    
    def _get_models_via_subprocess(self) -> List[Dict[str, str]]:
        """ดึงโมเดลผ่าน subprocess (fallback)"""
        try:
            result = subprocess.run(
                ['ollama', 'list'],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode != 0:
                return []
            
            # Parse output
            lines = result.stdout.strip().split('\n')
            models = []
            
            # ข้ามบรรทัดแรก (header)
            for line in lines[1:]:
                parts = line.split()
                if parts:
                    models.append({
                        'name': parts[0],
                        'size': parts[1] if len(parts) > 1 else 'Unknown',
                        'modified': ' '.join(parts[2:]) if len(parts) > 2 else 'Unknown'
                    })
            
            return models
            
        except Exception as e:
            logger.error(f"Subprocess fallback failed: {e}")
            return []
    
    def _format_size(self, size_bytes: int) -> str:
        """แปลงขนาดเป็น GB"""
        if size_bytes == 0:
            return "Unknown"
        
        gb = size_bytes / (1024 ** 3)
        if gb < 1:
            mb = size_bytes / (1024 ** 2)
            return f"{mb:.1f} MB"
        return f"{gb:.1f} GB"
    
    def get_model_names(self) -> List[str]:
        """ดึงเฉพาะชื่อโมเดล"""
        models = self.get_installed_models()
        return [m['name'] for m in models]
    
    def validate_model(self, model_name: str) -> bool:
        """
        เช็คว่าโมเดลติดตั้งไว้หรือไม่
        
        Args:
            model_name: ชื่อโมเดล
            
        Returns:
            True ถ้าติดตั้งไว้
        """
        installed = self.get_model_names()
        return model_name in installed
    
    def get_default_model(self) -> str:
        """ดึงโมเดล default"""
        # ลองหาโมเดลที่ติดตั้งไว้
        installed = self.get_model_names()
        
        # ลำดับความนิยม
        preferred = [
            "llama3.2",
            "llama3.1",
            "llama3",
            "gemma2",
            "qwen2.5",
            "mistral"
        ]
        
        # หาโมเดลที่มีและนิยมที่สุด
        for pref in preferred:
            for model in installed:
                if pref in model.lower():
                    return model
        
        # ถ้าไม่เจอ ให้ใช้ตัวแรก
        if installed:
            return installed[0]
        
        # ถ้าไม่มีเลย
        return self.default_model
    
    def chat(self, model: str, messages: List[Dict], stream: bool = False) -> Dict:
        """
        เรียก Ollama Chat
        
        Args:
            model: ชื่อโมเดล
            messages: รายการ messages
            stream: stream response หรือไม่
            
        Returns:
            response dict
        """
        if not self.ollama_available:
            raise Exception("Ollama is not available")
        
        try:
            response = self.ollama.chat(
                model=model,
                messages=messages,
                stream=stream
            )
            return response
            
        except Exception as e:
            raise Exception(f"Ollama chat error: {str(e)}")
    
    def pull_model(self, model_name: str) -> bool:
        """
        ดาวน์โหลดโมเดล
        
        Args:
            model_name: ชื่อโมเดล
            
        Returns:
            True ถ้าสำเร็จ
        """
        if not self.ollama_available:
            return False
        
        try:
            self.ollama.pull(model_name)
            return True
        except Exception as e:
            logger.error(f"Error pulling model: {e}")
            return False
    
    def get_model_info(self, model_name: str) -> Optional[Dict]:
        """
        ดึงข้อมูลโมเดล
        
        Args:
            model_name: ชื่อโมเดล
            
        Returns:
            dict ข้อมูลโมเดล
        """
        if not self.ollama_available:
            return None
        
        try:
            info = self.ollama.show(model_name)
            return info
        except Exception as e:
            logger.error(f"Error getting model info: {e}")
            return None
    
    def get_recommended_models(self) -> List[Dict[str, str]]:
        """แนะนำโมเดลที่น่าสนใจ"""
        return [
            {
                'name': 'llama3.2',
                'description': 'เร็ว, เบา, แนะนำสำหรับงานทั่วไป',
                'size': '2GB',
                'use_case': 'General Purpose'
            },
            {
                'name': 'llama3.1',
                'description': 'ทรงพลัง, เหมาะกับงานซับซ้อน',
                'size': '4.7GB',
                'use_case': 'Complex Tasks'
            },
            {
                'name': 'gemma2:9b',
                'description': 'เร็ว, แม่นยำ, จาก Google',
                'size': '5.4GB',
                'use_case': 'Fast & Accurate'
            },
            {
                'name': 'qwen2.5:7b',
                'description': 'รองรับหลายภาษา, ดีกับภาษาไทย',
                'size': '4.4GB',
                'use_case': 'Multilingual'
            },
            {
                'name': 'mistral',
                'description': 'สมดุล, เร็ว, แม่นยำ',
                'size': '4.1GB',
                'use_case': 'Balanced'
            }
        ]


# ==========================================
# SINGLETON INSTANCE
# ==========================================

_ollama_manager: Optional[OllamaManager] = None


def get_ollama_manager() -> OllamaManager:
    """ดึง Singleton Instance"""
    global _ollama_manager
    if _ollama_manager is None:
        _ollama_manager = OllamaManager()
    return _ollama_manager


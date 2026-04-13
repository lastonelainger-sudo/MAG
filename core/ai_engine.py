# core/ai_engine.py — re-exports จาก core.ai (เฉพาะที่ใช้จริง)
import logging as _logging
_logger = _logging.getLogger(__name__)


def get_thai_translator():
    try:
        from core.ai.translator import get_thai_translator as _f
        return _f()
    except ImportError as e:
        _logger.error(f"[ai_engine] ❌ ไม่สามารถโหลด Thai Translator: {e} — ตรวจสอบว่าติดตั้ง dependencies ครบ")
        raise
    except Exception as e:
        _logger.error(f"[ai_engine] ❌ get_thai_translator error: {e}", exc_info=True)
        raise


def get_ollama_manager():
    try:
        from core.ai.ollama import get_ollama_manager as _f
        return _f()
    except ImportError as e:
        _logger.error(f"[ai_engine] ❌ ไม่สามารถโหลด Ollama Manager: {e} — ตรวจสอบว่าติดตั้ง ollama package")
        raise
    except Exception as e:
        _logger.error(f"[ai_engine] ❌ get_ollama_manager error: {e}", exc_info=True)
        raise

# เฉพาะ AI features ที่ใช้จริง: translator + ollama

from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .translator import ThaiToEnglishTranslator
    from .ollama import OllamaManager


def get_thai_translator() -> "ThaiToEnglishTranslator":
    from .translator import get_thai_translator as _get
    return _get()


def get_ollama_manager() -> "OllamaManager":
    from .ollama import get_ollama_manager as _get
    return _get()


__all__ = ["get_thai_translator", "get_ollama_manager"]

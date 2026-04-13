# ─────────────────────────────────────────────────────────────────────
from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# ── ดึง shared objects จาก root conftest ─────────────────────────────
import conftest as _root_conf

_session_state = _root_conf.SHARED_SESSION_STATE
_st_stub       = _root_conf.SHARED_ST_STUB


# ════════════════════════════════════════════════════════════════════
# Fixtures
# ════════════════════════════════════════════════════════════════════

@pytest.fixture(autouse=True)
def clear_session_state():
    """ล้าง session_state + reset toast mock ก่อนทุก test"""
    _session_state.clear()
    _st_stub.toast.reset_mock()
    yield
    _session_state.clear()


@pytest.fixture()
def session_state() -> dict:
    """ให้ test เข้าถึง mock session_state โดยตรง"""
    return _session_state


@pytest.fixture()
def tmp_settings(tmp_path: Path) -> Path:
    return tmp_path / "user_settings.json"


@pytest.fixture()
def tmp_tags(tmp_path: Path) -> Path:
    return tmp_path / "tags_studio_state.json"


@pytest.fixture()
def write_json():
    """helper เขียน JSON ไฟล์ชั่วคราว"""
    def _write(path: Path, data: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return _write

# ต้องรันก่อนสุด ก่อน pytest แตะไฟล์ไหนเลย
# ─────────────────────────────────────────────────────────────────────
import sys
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock

# ── 1. เพิ่ม project root เข้า sys.path ──────────────────────────────
_ROOT = Path(__file__).parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

# ── 2. Stub streamlit ก่อน core.* import ─────────────────────────────
# (force replace — ไม่ใช้ setdefault เพราะ streamlit อาจ install อยู่แล้ว)

class _SessionStateMock(dict):
    """mock st.session_state — รองรับทั้ง dict และ attribute access"""
    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError:
            raise AttributeError(k)
    def __setattr__(self, k, v):
        self[k] = v
    def __delattr__(self, k):
        try:
            del self[k]
        except KeyError:
            raise AttributeError(k)

_session_state = _SessionStateMock()

_st_stub              = ModuleType("streamlit")
_st_stub.session_state = _session_state   # type: ignore[attr-defined]
_st_stub.toast         = MagicMock()      # type: ignore[attr-defined]

# Force-replace ใน sys.modules ก่อน core.persist / core.session_manager โหลด
sys.modules["streamlit"] = _st_stub

# ── 3. Stub core.logger + core.paths (ต้องไม่ให้ import chain พัง) ──

class _FakeLogger:
    def debug(self, *a, **kw): pass
    def info(self, *a, **kw): pass
    def warning(self, *a, **kw): pass
    def error(self, *a, **kw): pass

_logger_stub            = ModuleType("core.logger")
_logger_stub.logger     = _FakeLogger()                 # type: ignore[attr-defined]
_logger_stub.get_logger = lambda: _FakeLogger()         # type: ignore[attr-defined]
sys.modules["core.logger"] = _logger_stub

_paths_stub            = ModuleType("core.paths")
_paths_stub.get_data_dir = lambda: Path.home() / "Documents" / "AI_Studio_Workspace"  # type: ignore[attr-defined]
sys.modules["core.paths"] = _paths_stub

# export ให้ tests/conftest.py ใช้ต่อ
SHARED_SESSION_STATE = _session_state
SHARED_ST_STUB       = _st_stub


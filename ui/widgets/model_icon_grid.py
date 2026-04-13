"""
Compact icon grid — square crop, inline base64, cached + resized thumbnails

Features:
- Cache invalidation ด้วย mtime (รูปเปลี่ยนบน disk → cache bust อัตโนมัติ)
- Search/filter bar กรองชื่อ model ก่อน render
- Pagination แบ่งหน้าเมื่อ items มาก (default 64 ต่อหน้า)

UX ปุ่มแต่ละ item:
- ไม่ active  → ปุ่ม [S1] [S2] เลือกลง slot ที่ต้องการ
- active S1   → ปุ่ม [✕S1] deselect  +  [→S2] ย้ายไป S2
- active S2   → ปุ่ม [→S1] ย้ายไป S1  +  [✕S2] deselect
- active ทั้ง 2 → [✕S1] [✕S2]
"""

from __future__ import annotations

import base64
import hashlib
import io
import math
from pathlib import Path
from typing import Callable, List, Optional

import streamlit as st

# ─────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────

_THUMB_SIZE      = (128, 128)   # px — พอแสดงในกริด
_PAGE_SIZE_DEFAULT = 64         # items ต่อหน้า default
_MIME_MAP = {
    "jpg":  "jpeg",
    "jpeg": "jpeg",
    "png":  "png",
    "webp": "webp",
    "gif":  "gif",
}

# ─────────────────────────────────────────────
# CSS
# ─────────────────────────────────────────────

_CSS = """
<style>
.mig-wrap {
    position: relative;
    width: 100%;
    padding-bottom: 100%;
    overflow: hidden;
    border-radius: 8px;
    border: 2px solid rgba(255,255,255,0.08);
    background: #1a1a2e;
    margin-bottom: 3px;
    box-sizing: border-box;
    transition: border-color 0.15s ease, transform 0.15s ease;
    cursor: pointer;
}
.mig-wrap:hover {
    border-color: rgba(255,255,255,0.35) !important;
    transform: scale(1.04);
    z-index: 10;
}
.mig-wrap img {
    position: absolute !important;
    top: 0 !important; left: 0 !important;
    width: 100% !important;
    height: 100% !important;
    object-fit: cover !important;
    object-position: center top !important;
    border-radius: 6px !important;
    margin: 0 !important;
    padding: 0 !important;
}
.mig-ph {
    position: absolute !important;
    top: 0 !important; left: 0 !important;
    width: 100% !important;
    height: 100% !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    font-size: 1.4rem;
    color: #334155;
}
.mig-s1  { border-color: #22c55e !important; }
.mig-s2  { border-color: #38bdf8 !important; }
.mig-s12 { border-color: #a78bfa !important; }
.mig-mdl { border-color: #f59e0b !important; }
.mig-s1:hover  { border-color: #4ade80 !important; }
.mig-s2:hover  { border-color: #7dd3fc !important; }
.mig-s12:hover { border-color: #c4b5fd !important; }
.mig-mdl:hover { border-color: #fbbf24 !important; }
.mig-name {
    font-size: 0.55rem;
    color: #94a3b8;
    text-align: center;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    display: block;
    height: 1.4em;
    line-height: 1.4em;
    margin: 1px 0 2px 0;
    width: 100%;
}
.mig-badge {
    text-align: center;
    font-size: 0.6rem;
    height: 1.2em;
    line-height: 1.2em;
    display: block;
}
/* pagination bar */
.mig-page-info {
    font-size: 0.7rem;
    color: #64748b;
    text-align: center;
    padding: 2px 0;
}
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
    padding-left: 2px !important;
    padding-right: 2px !important;
}
</style>
"""

# ─────────────────────────────────────────────
# Cache helpers
# ─────────────────────────────────────────────

def _mtime(path: str) -> float:
    """Return file mtime หรือ 0.0 ถ้าอ่านไม่ได้ — ใช้เป็น cache key"""
    try:
        return Path(path).stat().st_mtime
    except Exception:
        return 0.0


@st.cache_data(show_spinner=False, max_entries=512)
def _img_b64(path: str, _mtime: float) -> str | None:  # noqa: ARG001
    """
    อ่านรูป → resize thumbnail → encode base64 → return data-URI
    _mtime อยู่ใน signature เพื่อให้ cache bust อัตโนมัติเมื่อไฟล์เปลี่ยน
    Fallback: raw bytes ถ้าไม่มี Pillow
    """
    try:
        from PIL import Image

        p    = Path(path)
        ext  = p.suffix.lower().lstrip(".")
        mime = _MIME_MAP.get(ext, "jpeg")
        fmt  = "PNG" if mime == "png" else "JPEG"

        with Image.open(p) as img:
            img.thumbnail(_THUMB_SIZE, Image.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format=fmt, quality=85)
            b64 = base64.b64encode(buf.getvalue()).decode()

        return f"data:image/{mime};base64,{b64}"

    except ImportError:
        try:
            p    = Path(path)
            ext  = p.suffix.lower().lstrip(".")
            mime = _MIME_MAP.get(ext, "jpeg")
            b64  = base64.b64encode(p.read_bytes()).decode()
            return f"data:image/{mime};base64,{b64}"
        except Exception:
            return None

    except Exception:
        return None

# ─────────────────────────────────────────────
# Small helpers
# ─────────────────────────────────────────────

def _uid(path: str, suffix: str) -> str:
    return f"{hashlib.md5(path.encode()).hexdigest()[:8]}_{suffix}"


def _border_class(
    stem: str,
    current_stem: str,
    current_stem2: str,
    is_model_mode: bool,
) -> str:
    is_s1 = bool(stem == current_stem  and current_stem)
    is_s2 = bool(stem == current_stem2 and current_stem2)
    if is_s1 and is_s2:                        return "mig-s12"
    if is_s1:                                  return "mig-s1"
    if is_s2:                                  return "mig-s2"
    if is_model_mode and stem == current_stem: return "mig-mdl"
    return ""


def _thumb_html(img_path: str, stem: str) -> str:
    if img_path:
        src = _img_b64(img_path, _mtime(img_path))   # ← pass mtime เป็น cache key
        if src:
            return f"<img src='{src}' alt='{stem}' />"
    return "<div class='mig-ph'>📄</div>"


def _badge_html(is_s1: bool, is_s2: bool) -> str:
    if is_s1 and is_s2: return "🟢🔵"
    if is_s1:           return "🟢"
    if is_s2:           return "🔵"
    return "&nbsp;"


def _filter_items(items: List[dict], query: str) -> List[dict]:
    """กรอง items ตาม query (case-insensitive, match stem หรือ name)"""
    if not query:
        return items
    q = query.lower()
    return [
        it for it in items
        if q in (it.get("stem", "") or Path(it["name"]).stem).lower()
        or q in it["name"].lower()
    ]


def _paginate(items: List[dict], page: int, page_size: int) -> tuple[List[dict], int]:
    """
    คืน (items ของหน้านั้น, total_pages)
    page เริ่มที่ 0
    """
    total_pages = max(1, math.ceil(len(items) / page_size))
    page        = max(0, min(page, total_pages - 1))
    start       = page * page_size
    return items[start : start + page_size], total_pages

# ─────────────────────────────────────────────
# Main render
# ─────────────────────────────────────────────

def render_model_icon_grid(
    items: List[dict],
    *,
    current_stem: str  = "",
    current_stem2: str = "",
    key_prefix: str    = "mig",
    on_select:    Optional[Callable[[str, str], None]] = None,
    on_select_s1: Optional[Callable[[str, str], None]] = None,
    on_select_s2: Optional[Callable[[str, str], None]] = None,
    num_cols: int  = 16,
    page_size: int = _PAGE_SIZE_DEFAULT,
    label: str     = "",
    show_search: bool = True,
) -> None:
    """
    Icon grid สี่เหลี่ยมจัตุรัสพร้อม UX ปุ่มแยก slot

    โหมด Model  : ส่ง on_select — ปุ่มเดียว "เลือก"
    โหมด LoRA   : ส่ง on_select_s1 + on_select_s2 — ปุ่มแยก S1/S2 + deselect

    Args:
        page_size:   จำนวน item ต่อหน้า (default 64) — ตั้ง 0 เพื่อปิด pagination
        show_search: แสดง search bar (default True)
    """
    if not items:
        st.caption("— ไม่มีรายการ —")
        return

    st.markdown(_CSS, unsafe_allow_html=True)
    if label:
        st.caption(label)

    # ── Search bar ────────────────────────────────────────────────
    filtered = items
    if show_search and len(items) > num_cols:  # ไม่แสดงถ้าน้อยกว่า 1 แถว
        query = st.text_input(
            "🔍 ค้นหา",
            key=f"{key_prefix}_search",
            placeholder="พิมพ์ชื่อ model...",
            label_visibility="collapsed",
        )
        filtered = _filter_items(items, query)
        if not filtered:
            st.caption(f"— ไม่พบ '{query}' —")
            return

    total_before_page = len(filtered)

    # ── Pagination ────────────────────────────────────────────────
    use_pagination = page_size > 0 and total_before_page > page_size
    page_key       = f"{key_prefix}_page"

    if use_pagination:
        if page_key not in st.session_state:
            st.session_state[page_key] = 0

        page_items, total_pages = _paginate(
            filtered, st.session_state[page_key], page_size
        )

        # หน้าปัจจุบันอาจ out-of-range เมื่อ filter เปลี่ยน → reset
        if st.session_state[page_key] >= total_pages:
            st.session_state[page_key] = 0
            page_items, total_pages = _paginate(filtered, 0, page_size)

        # pagination controls
        _p_prev, _p_info, _p_next = st.columns([1, 3, 1])
        current_page = st.session_state[page_key]

        with _p_prev:
            if st.button("◀", key=f"{key_prefix}_prev",
                         disabled=current_page == 0,
                         use_container_width=True):
                st.session_state[page_key] -= 1
                st.rerun()

        with _p_info:
            start_n = current_page * page_size + 1
            end_n   = min(start_n + page_size - 1, total_before_page)
            st.markdown(
                f"<div class='mig-page-info'>"
                f"หน้า {current_page + 1} / {total_pages} "
                f"&nbsp;·&nbsp; {start_n}–{end_n} จาก {total_before_page}"
                f"</div>",
                unsafe_allow_html=True,
            )

        with _p_next:
            if st.button("▶", key=f"{key_prefix}_next",
                         disabled=current_page >= total_pages - 1,
                         use_container_width=True):
                st.session_state[page_key] += 1
                st.rerun()

    else:
        page_items = filtered

    # ── Grid ──────────────────────────────────────────────────────
    is_model_mode = bool(on_select and not (on_select_s1 or on_select_s2))
    cols = st.columns(num_cols, gap="small")

    for idx, item in enumerate(page_items):
        stem     = item.get("stem", "") or Path(item["name"]).stem
        img_path = item.get("image", "")
        uid      = _uid(item.get("path", item["name"]), f"{key_prefix}_{idx}")

        is_s1      = bool(stem == current_stem  and current_stem)
        is_s2      = bool(stem == current_stem2 and current_stem2)
        border_cls = _border_class(stem, current_stem, current_stem2, is_model_mode)

        with cols[idx % num_cols]:
            # ── Thumbnail ─────────────────────────────────────────
            st.markdown(
                f"<div class='mig-wrap {border_cls}'>"
                f"{_thumb_html(img_path, stem)}"
                f"</div>",
                unsafe_allow_html=True,
            )

            # ── Badge ─────────────────────────────────────────────
            st.markdown(
                f"<span class='mig-badge'>{_badge_html(is_s1, is_s2)}</span>",
                unsafe_allow_html=True,
            )

            # ── Name ──────────────────────────────────────────────
            short = stem[:11] + "…" if len(stem) > 11 else stem
            st.markdown(
                f"<span class='mig-name' title='{stem}'>{short}</span>",
                unsafe_allow_html=True,
            )

            # ── Buttons ───────────────────────────────────────────
            if is_model_mode:
                lbl = "✔ ใช้งาน" if is_s1 else "เลือก"
                if st.button(
                    lbl, key=f"mig_m_{uid}",
                    use_container_width=True,
                    type="primary" if is_s1 else "secondary",
                    help=stem,
                ):
                    on_select(stem, item["name"])  # type: ignore[misc]

            elif on_select_s1 or on_select_s2:
                _bc1, _bc2 = st.columns(2)
                with _bc1:
                    lbl1 = "✕S1" if is_s1 else "S1"
                    if st.button(
                        lbl1, key=f"mig_s1_{uid}",
                        use_container_width=True,
                        type="primary" if is_s1 else "secondary",
                        help=f"{'ยกเลิก' if is_s1 else 'เลือก'} Slot 1",
                    ):
                        if on_select_s1:
                            on_select_s1(stem, item["name"])
                with _bc2:
                    lbl2 = "✕S2" if is_s2 else "S2"
                    if st.button(
                        lbl2, key=f"mig_s2_{uid}",
                        use_container_width=True,
                        type="primary" if is_s2 else "secondary",
                        help=f"{'ยกเลิก' if is_s2 else 'เลือก'} Slot 2",
                    ):
                        if on_select_s2:
                            on_select_s2(stem, item["name"])

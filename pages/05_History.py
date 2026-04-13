import logging
_logger = logging.getLogger("pages.05_History")
import streamlit as st
import os, sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parents[1]))

from core.history import HistoryDatabase
from ui.page_base import setup_page
setup_page("History Gallery", "📜")

hdb = HistoryDatabase()

# ══ CSS ══════════════════════════════════════════════════════════════
st.markdown("""<style>
.hist-card{background:#1e1e2e;border:1px solid #334155;border-radius:10px;
           padding:.7rem;margin-bottom:.5rem;}
.hist-meta{font-size:.7rem;color:#64748b;margin-top:.3rem;line-height:1.6;}
.hist-prompt{font-size:.72rem;color:#94a3b8;margin-top:.25rem;
             overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;
             -webkit-box-orient:vertical;}
</style>""", unsafe_allow_html=True)

# ══ HEADER + STATS ════════════════════════════════════════════════════
st.markdown("### 📜 History Gallery")

_stats = {}
try:
    _stats = hdb.get_statistics()
except Exception:
    _logger.debug(f"suppressed exception", exc_info=True)

if _stats:
    c1,c2,c3 = st.columns(3)
    c1.metric("📸 ทั้งหมด", _stats.get("total",0))
    c2.metric("✅ สำเร็จ",  _stats.get("success",0))
    c3.metric("❌ ล้มเหลว", _stats.get("failed",0))
    st.markdown("")

# ══ CONTROLS ═════════════════════════════════════════════════════════
col_search, col_limit, col_sort = st.columns([3, 1, 1])
with col_search:
    _search = st.text_input("🔍 ค้นหา prompt", placeholder="พิมพ์ keyword...",
                             label_visibility="collapsed")
with col_limit:
    _limit = st.selectbox("แสดง", [20, 50, 100, 200], label_visibility="collapsed")
with col_sort:
    _sort = st.selectbox("เรียง", ["ล่าสุดก่อน", "เก่าสุดก่อน"],
                          label_visibility="collapsed")

# ══ LOAD DATA ════════════════════════════════════════════════════════
try:
    records = hdb.get_recent_generations(limit=_limit)
except Exception as e:
    st.error(f"❌ โหลด History ไม่ได้: {e}")
    records = []

# filter
if _search and records:
    kw = _search.lower()
    records = [r for r in records
               if kw in (r.get("positive_prompt","") or "").lower()
               or kw in (r.get("model","") or "").lower()]

if _sort == "เก่าสุดก่อน":
    records = list(reversed(records))

# ══ GALLERY ══════════════════════════════════════════════════════════
if not records:
    st.info("💡 ยังไม่มีประวัติการสร้างรูป" + (f' ที่ตรงกับ "{_search}"' if _search else ""))
    st.stop()

st.caption(f"แสดง {len(records)} รายการ")
st.markdown("---")

# Detail panel (session state)
_sel_idx = st.session_state.get("hist_sel_idx", None)

# Pagination: 12 per page
PAGE_SIZE = 12
_total_pages = max(1, (len(records) + PAGE_SIZE - 1) // PAGE_SIZE)
_page = st.session_state.get("hist_page", 0)
_page = min(_page, _total_pages - 1)

_page_records = records[_page*PAGE_SIZE : (_page+1)*PAGE_SIZE]

# Image grid
GCOLS = 4
grid_rows = [_page_records[i:i+GCOLS] for i in range(0, len(_page_records), GCOLS)]

for row in grid_rows:
    cols = st.columns(GCOLS)
    for ci, rec in enumerate(row):
        with cols[ci]:
            abs_idx = _page*PAGE_SIZE + grid_rows.index(row)*GCOLS + ci
            img_path = rec.get("image_path","")
            _exists  = img_path and os.path.exists(img_path)

            with st.container(border=True):
                # thumbnail
                if _exists:
                    st.image(img_path, use_container_width=True)
                else:
                    st.markdown(
                        "<div style='height:120px;background:#0f172a;border-radius:6px;"
                        "display:flex;align-items:center;justify-content:center;"
                        "color:#475569;font-size:.75rem;'>❌ ไฟล์หาย</div>",
                        unsafe_allow_html=True)

                # meta
                _ts  = rec.get("timestamp","")[:16] if rec.get("timestamp") else "—"
                _mdl = (rec.get("model","") or "—")[:12]
                _seed= rec.get("seed","?")
                _sz  = f"{rec.get('width','?')}×{rec.get('height','?')}"
                st.markdown(
                    f"<div class='hist-meta'>"
                    f"🕐 {_ts}<br>🤖 {_mdl} · 🌱 {_seed}<br>📐 {_sz}"
                    f"</div>", unsafe_allow_html=True)

                # prompt preview
                _pos = (rec.get("positive_prompt","") or "")[:80]
                if _pos:
                    st.markdown(f"<div class='hist-prompt'>{_pos}…</div>",
                                unsafe_allow_html=True)

                # action buttons
                b1,b2,b3 = st.columns([3,1,1])
                with b1:
                    if st.button("♻️ โหลดค่า", key=f"use_{abs_idx}",
                                 type="primary", use_container_width=True):
                        # โหลด settings กลับ session
                        keys = ["width","height","steps","cfg","seed","sampler","scheduler","clip_skip"]
                        for k in keys:
                            if k in rec: st.session_state[k] = rec[k]
                        if rec.get("model"): st.session_state["selected_model"] = rec["model"]
                        st.session_state["base_positive_prompt"] = rec.get("positive_prompt","")
                        st.session_state["base_negative_prompt"] = rec.get("negative_prompt","")
                        st.toast("✅ โหลดค่าแล้ว — กลับหน้าแรกเพื่อ Generate")
                        st.switch_page("Home.py")
                with b2:
                    if st.button("👁️", key=f"view_{abs_idx}",
                                 use_container_width=True, help="ดูรูปเต็ม"):
                        if _exists:
                            st.session_state["view_image"] = img_path
                            st.session_state["view_record"] = rec
                            st.switch_page("pages/06_Viewer.py")
                        else:
                            st.warning("ไฟล์หาย")
                with b3:
                    if st.button("🗑️", key=f"del_{abs_idx}",
                                 use_container_width=True, help="ลบ"):
                        try:
                            hdb.delete_generation(rec.get("id"))
                            if _exists: os.remove(img_path)
                        except Exception: pass
                        st.rerun()

# ══ PAGINATION ═══════════════════════════════════════════════════════
if _total_pages > 1:
    st.markdown("---")
    pc = st.columns([1,3,1])
    with pc[0]:
        if st.button("◀ ก่อนหน้า", use_container_width=True, disabled=_page==0):
            st.session_state["hist_page"] = _page-1; st.rerun()
    with pc[1]:
        st.markdown(f"<div style='text-align:center;color:#94a3b8;padding:.4rem 0;'>"
                    f"หน้า {_page+1} / {_total_pages}</div>", unsafe_allow_html=True)
    with pc[2]:
        if st.button("ถัดไป ▶", use_container_width=True, disabled=_page>=_total_pages-1):
            st.session_state["hist_page"] = _page+1; st.rerun()

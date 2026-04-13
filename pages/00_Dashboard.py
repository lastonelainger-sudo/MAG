import logging
_logger = logging.getLogger("pages.00_Dashboard")
# VERSION: 3.0 — sync กับ Tags Studio sp_ keys
import streamlit as st
import sys, random
from pathlib import Path
from datetime import datetime

_APP = Path(__file__).parents[1]
if str(_APP) not in sys.path:
    sys.path.insert(0, str(_APP))

from ui.page_base import setup_page
setup_page("AI Studio Dashboard", "📊")

# ── DB ──────────────────────────────────────────────────────────────
_db_count, _db_status = 0, "unknown"
try:
    from core.master_db import get_master_db
    _db = get_master_db()
    _db_count  = _db.count()
    _db_status = "active" if _db_count > 0 else "empty"
except Exception:
    _db_status = "error"

_history_count, _history_stats = 0, {}
try:
    from core.history import HistoryDatabase
    _hdb = HistoryDatabase()
    _history_stats = _hdb.get_statistics()
    _history_count = _history_stats.get("total", 0)
except Exception:
    _logger.debug(f"suppressed exception", exc_info=True)

# ── Tags Studio sp_ session keys ────────────────────────────────────
_num_chars  = st.session_state.get("sp_num_chars", 1)
_quality    = st.session_state.get("sp_quality", "anime")
_camera     = st.session_state.get("sp_camera", "auto")
_scene_tags = st.session_state.get("sp_scene_tags", [])
_char_tag_counts = [len(st.session_state.get(f"c{i}_tags", [])) for i in range(_num_chars)]
_total_tags = sum(_char_tag_counts) + len(_scene_tags)
_neg_presets = st.session_state.get("sp_neg_presets", [])
if isinstance(_neg_presets, str):
    _neg_presets = [_neg_presets] if _neg_presets and _neg_presets != "none" else []

_Q_BADGE = {
    "pony_xl":"🐴 Pony XL","pony_nsfw":"🔞 Pony 18+","pony_realistic":"📷 Pony สมจริง","pony_real_nsfw":"🔥 Pony สมจริง 18+","pony_cartoon":"🎠 Pony Cartoon","pony_furry":"🦊 Pony Furry","anime":"🎨 Anime",
    "realistic":"📷 Realistic","xl_base":"⚡ SDXL","illustrious":"🌟 Illustrious",
    "nai_v3":"🎀 NAI v3","flux":"⚗️ Flux","custom":"✏️ Custom","none":"⬜ ไม่ระบุ",
}
_C_BADGE = {
    "auto":"🎯 Auto","full_body":"🧍 Full Body","upper_body":"👕 Upper",
    "cowboy_shot":"🤠 Cowboy","close_up":"🔍 Close Up","pov":"👁️ POV",
    "from_behind":"↩️ Behind","bird_eye":"🐦 Bird Eye","side_view":"↔️ Side",
    "dutch_angle":"📐 Dutch","wide_shot":"🌅 Wide","cinematic":"🎬 Cinematic",
}

# ══ HEADER ══════════════════════════════════════════════════════════
st.markdown("""
<div style='background:linear-gradient(120deg,#1e1b4b 0%,#312e81 50%,#4c1d95 100%);
            padding:1.6rem 2rem;border-radius:14px;margin-bottom:1.2rem;'>
  <h1 style='color:#e0e7ff;margin:0;font-size:1.7rem;'>📊 AI Studio Dashboard</h1>
  <p style='color:#a5b4fc;margin:.3rem 0 0;font-size:.88rem;'>
    ภาพรวมระบบ · สถิติการใช้งาน · เข้าถึงฟีเจอร์ทั้งหมด
  </p>
</div>
""", unsafe_allow_html=True)

# ══ STAT CARDS ══════════════════════════════════════════════════════
def _stat(col, icon, value, label, grad, sub=""):
    col.markdown(f"""
    <div style='background:linear-gradient(135deg,{grad});padding:1.2rem .8rem;
                border-radius:12px;text-align:center;min-height:110px;
                display:flex;flex-direction:column;justify-content:center;'>
      <div style='font-size:1.8rem;'>{icon}</div>
      <div style='font-size:1.35rem;color:#fff;font-weight:700;margin:.15rem 0;'>{value}</div>
      <div style='color:rgba(255,255,255,.8);font-size:.74rem;'>{label}</div>
      {f"<div style='color:rgba(255,255,255,.55);font-size:.67rem;margin-top:.1rem;'>{sub}</div>" if sub else ""}
    </div>
    """, unsafe_allow_html=True)

c1,c2,c3,c4 = st.columns(4)
_stat(c1,"🏷️", _total_tags, "Tags ที่เลือก",
      "#6366f1 0%,#8b5cf6 100%",
      f"{_num_chars} ตัวละคร · {len(_scene_tags)} scene")
_stat(c2,"📜", _history_count, "รูปในประวัติ",
      "#ec4899 0%,#f43f5e 100%",
      f"✅ {_history_stats.get('success',0)} สำเร็จ" if _history_stats else "")
_stat(c3,"🗄️", f"{_db_count:,}" if _db_count else "—", "Records ใน DB",
      "#0ea5e9 0%,#06b6d4 100%",
      "Active" if _db_status=="active" else ("ว่าง" if _db_status=="empty" else "❌ Error"))
_stat(c4,"✨", _Q_BADGE.get(_quality,_quality), "Quality Preset",
      "#f59e0b 0%,#ef4444 100%",
      _C_BADGE.get(_camera,_camera))

st.markdown("<br>", unsafe_allow_html=True)

# ══ CURRENT TAGS (per character) ════════════════════════════════════
if _total_tags > 0 or _num_chars > 1:
    st.markdown("#### 🎭 Tags ที่เลือกอยู่")
    _char_cols = st.columns(min(_num_chars, 4))
    for ci in range(_num_chars):
        with _char_cols[ci]:
            _ctags   = st.session_state.get(f"c{ci}_tags", [])
            _cgender = st.session_state.get(f"c{ci}_gender", "all")
            _crating = st.session_state.get(f"c{ci}_rating", "sfw")
            _rc = {"sfw":"#4ade80","ecchi":"#fbbf24","nsfw":"#f87171"}.get(_crating,"#94a3b8")
            st.markdown(
                f"<div style='background:#1e1e2e;border:1px solid #334155;border-radius:8px;padding:.7rem;'>"
                f"<b style='color:#e2e8f0;'>ตัวละคร {ci+1}</b> "
                f"<span style='font-size:.7rem;color:{_rc};'>({_cgender} · {_crating})</span><br>"
                f"<span style='font-size:.82rem;color:#94a3b8;'>{len(_ctags)} tags</span>"
                f"</div>", unsafe_allow_html=True)
    if _scene_tags:
        st.caption(f"🌍 Scene tags: {len(_scene_tags)} รายการ")
    _draft = st.session_state.get("_draft_positive_prompt","")
    if _draft:
        st.caption(f"📝 Preview: {_draft[:100]}{'…' if len(_draft)>100 else ''}")
    st.markdown("<br>", unsafe_allow_html=True)

# ══ FEATURE CARDS ═══════════════════════════════════════════════════
st.markdown("#### 🎯 ฟีเจอร์หลัก")
FEATURES = [
    ("🏠","หน้าแรก — สร้างภาพ", "#6366f1","ตั้งค่า Model · LoRA · Parameters","Home.py"),
    ("🏷️","Tags Studio",         "#ec4899","เลือก Tags · Archetype · Favorites","pages/01_Tags.py"),
    ("🤖","AI Prompt Studio",    "#0ea5e9","แปล Thai→EN · สร้าง Tags ด้วย AI","pages/02_Prompt_Studio.py"),
    ("⚡","One-Click",           "#8b5cf6","คลิกการ์ดเดียว → สร้างรูปทันที","pages/10_OneClick.py"),
    ("📜","ประวัติ",             "#10b981","ดูรูปที่เคยสร้าง · โหลดค่ากลับมา","pages/05_History.py"),
    ("⚙️","Settings",           "#f59e0b","Quality · Camera · Style · Negative","pages/04_Settings.py"),
]
r1,r2 = st.columns(3), st.columns(3)
for i,(icon,title,color,desc,page) in enumerate(FEATURES):
    col = r1[i] if i<3 else r2[i-3]
    with col:
        st.markdown(f"""
        <div style='background:#1e1e2e;border:1px solid {color}44;border-left:3px solid {color};
                    border-radius:10px;padding:.9rem;min-height:85px;margin-bottom:.4rem;'>
          <span style='font-size:1.2rem;'>{icon}</span>
          <span style='color:{color};font-weight:600;margin-left:.35rem;font-size:.88rem;'>{title}</span>
          <div style='color:#94a3b8;font-size:.74rem;margin-top:.25rem;'>{desc}</div>
        </div>
        """, unsafe_allow_html=True)
        if st.button("เปิด", key=f"feat_{i}", use_container_width=True):
            st.switch_page(page)

st.markdown("<br>", unsafe_allow_html=True)

# ══ SYSTEM STATUS ════════════════════════════════════════════════════
st.markdown("#### 🔧 สถานะระบบ")
sc1,sc2,sc3 = st.columns(3)

with sc1:
    st.markdown("**🏷️ Tags Studio**")
    if _total_tags > 0:
        st.success(f"✅ {_total_tags} tags เลือกอยู่")
    else:
        st.info("ยังไม่ได้เลือก Tags")
    if _neg_presets:
        st.warning(f"🚫 Neg presets: {len(_neg_presets)} ชุด")

with sc2:
    st.markdown("**⚙️ Settings ปัจจุบัน**")
    for k,v in {
        "Quality": _Q_BADGE.get(_quality,_quality),
        "Camera":  _C_BADGE.get(_camera,_camera),
        "Rating":  st.session_state.get("sp_global_rating","sfw"),
        "ตัวละคร": f"{_num_chars} คน",
    }.items():
        st.markdown(f"<small style='color:#94a3b8;'>{k}:</small> **{v}**", unsafe_allow_html=True)

with sc3:
    st.markdown("**🗄️ ฐานข้อมูล Tags**")
    if _db_status == "active":
        st.success(f"✅ SQLite — {_db_count:,} records")
        try:
            cats = _db.get_categories() if hasattr(_db,"get_categories") else []
            if cats: st.caption(f"{len(cats)} categories")
        except Exception: pass
    elif _db_status == "empty":
        st.warning("⚠️ DB ว่าง — ใช้ JSON fallback")
    else:
        st.error("❌ DB Error")

st.markdown("<br>", unsafe_allow_html=True)

# ══ QUICK ACTIONS ════════════════════════════════════════════════════
st.markdown("#### ⚡ Quick Actions")
qa1,qa2,qa3,qa4 = st.columns(4)

with qa1:
    if st.button("🎲 สุ่ม Seed", use_container_width=True):
        st.session_state["seed"] = random.randint(0,999_999_999)
        st.toast(f"🎲 Seed: {st.session_state['seed']}")
        st.rerun()

with qa2:
    if st.button("🗑️ ล้าง Tags ทั้งหมด", use_container_width=True):
        nc = st.session_state.get("sp_num_chars",1)
        for i in range(nc):
            st.session_state[f"c{i}_tags"]       = []
            st.session_state[f"c{i}_user_tags"]  = set()
            st.session_state[f"c{i}_arch_owned"] = {}
        st.session_state["sp_scene_tags"] = []
        st.toast("✅ ล้าง Tags แล้ว")
        st.rerun()

with qa3:
    if st.button("📋 ดู Prompt", use_container_width=True):
        prompt = (st.session_state.get("_draft_positive_prompt") or
                  st.session_state.get("base_positive_prompt",""))
        if prompt:
            st.code(prompt[:600], language="")
        else:
            st.info("ยังไม่มี Prompt — ไป Tags Studio แล้วเลือก Tags ก่อน")

with qa4:
    if st.button("🔄 รีเฟรช", use_container_width=True):
        st.rerun()

st.markdown("---")
st.caption(f"🎨 AI Studio · MasterDB Edition · {datetime.now().strftime('%d/%m/%Y %H:%M')}")

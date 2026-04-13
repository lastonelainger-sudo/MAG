import streamlit as st
import sys, os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

from ui.page_base import setup_page
setup_page("Image Viewer", "🖼️")

# ══ CSS ══════════════════════════════════════════════════════════════
st.markdown("""<style>
.block-container { padding-top: .5rem !important; }
.meta-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
    gap: 8px;
    margin-bottom: 1rem;
}
.meta-chip {
    background: #1e293b;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: .75rem;
    color: #94a3b8;
}
.meta-chip b { color: #e2e8f0; display: block; font-size: .65rem; margin-bottom: 2px; }
.prompt-box {
    background: #0f172a;
    border: 1px solid #1e293b;
    border-radius: 8px;
    padding: .9rem;
    font-size: .8rem;
    color: #cbd5e1;
    word-break: break-word;
    line-height: 1.7;
    white-space: pre-wrap;
}
</style>""", unsafe_allow_html=True)

image_path = st.session_state.get("view_image")
rec        = st.session_state.get("view_record", {})

# ══ NAV BAR ══════════════════════════════════════════════════════════
nav1, nav2, nav3 = st.columns([1, 6, 1])
with nav1:
    if st.button("◀ กลับ", use_container_width=True):
        st.switch_page("pages/05_History.py")
with nav3:
    if st.button("🏠 Home", use_container_width=True):
        st.switch_page("Home.py")

if not image_path or not Path(image_path).exists():
    st.warning("⚠️ ไม่พบรูปภาพ — กลับไปหน้า History แล้วเปิดรูปใหม่")
    st.stop()

# ══ รูปเต็มหน้า ════════════════════════════════════════════════════
st.image(str(image_path), use_container_width=True)

# ── แถวปุ่ม download + reuse ────────────────────────────────────────
dl_col, ru_col = st.columns(2)
with dl_col:
    try:
        with open(image_path, "rb") as f:
            img_bytes = f.read()
        st.download_button(
            label="⬇️ ดาวน์โหลดรูป",
            data=img_bytes,
            file_name=Path(image_path).name,
            mime="image/png",
            use_container_width=True,
        )
    except (OSError, IOError) as e:
        st.error(f"⚠️ ไม่สามารถอ่านไฟล์ได้: {e}")
with ru_col:
    if st.button("♻️ โหลดค่ากลับไปสร้างรูป", use_container_width=True, type="primary"):
        _pos = rec.get("positive_prompt", "") or ""
        _neg = rec.get("negative_prompt", "") or ""
        for k in ["width", "height", "steps", "cfg", "seed", "sampler", "scheduler", "clip_skip"]:
            if k in rec:
                st.session_state[k] = rec[k]
        if rec.get("model"):
            st.session_state["selected_model"] = rec["model"]
        st.session_state["base_positive_prompt"] = _pos
        st.session_state["base_negative_prompt"] = _neg
        st.toast("✅ โหลดค่าแล้ว — กำลังไป Home")
        st.switch_page("Home.py")

# ══ ข้อมูลภาพ (พับได้อยู่ด้านล่าง) ════════════════════════════════
with st.expander("📋 ข้อมูลภาพ & Prompt", expanded=False):
    _ts   = (rec.get("timestamp", "") or "")[:19].replace("T", " ")
    _seed = rec.get("seed", "—")
    _mdl  = rec.get("model", "—") or "—"
    _w    = rec.get("width", "—")
    _h    = rec.get("height", "—")
    _stp  = rec.get("steps", "—")
    _cfg  = rec.get("cfg", "—")
    _smpl = rec.get("sampler", "—") or "—"

    chips_html = "<div class='meta-grid'>"
    for icon, label, val in [
        ("🕐", "เวลา",    _ts),
        ("🌱", "Seed",    str(_seed)),
        ("🤖", "Model",   str(_mdl)[:30]),
        ("📐", "ขนาด",   f"{_w}×{_h}"),
        ("⚙️", "Steps",   str(_stp)),
        ("🎚️", "CFG",    str(_cfg)),
        ("🔀", "Sampler", str(_smpl)[:20]),
    ]:
        chips_html += f"<div class='meta-chip'><b>{icon} {label}</b>{val}</div>"
    chips_html += "</div>"
    st.markdown(chips_html, unsafe_allow_html=True)

    _pos = rec.get("positive_prompt", "") or ""
    if _pos:
        st.markdown("**📝 Positive Prompt**")
        st.markdown(f"<div class='prompt-box'>{_pos}</div>", unsafe_allow_html=True)
        if st.button("📋 Copy Positive", key="copy_pos"):
            st.code(_pos, language="")

    _neg = rec.get("negative_prompt", "") or ""
    if _neg:
        st.markdown("**🚫 Negative Prompt**")
        st.markdown(f"<div class='prompt-box'>{_neg}</div>", unsafe_allow_html=True)

    _loras = []
    for i in range(1, 4):
        l = rec.get(f"lora_{i}")
        s = rec.get(f"lora_strength_{i}")
        if l and str(l).strip() not in ("", "None", "null"):
            _loras.append(f"{l} ({s})")
    if _loras:
        st.markdown("**🗂️ LoRA**")
        for l in _loras:
            st.caption(l)

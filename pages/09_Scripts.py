import logging
_logger = logging.getLogger("pages.09_Scripts")
# VERSION: 1.0 — Script Studio — โหลด ZIP scripts → สร้าง prompt → ส่ง Generate
# ─────────────────────────────────────────────────────────────────────
# Flow: Upload ZIP → เลือก Script → เลือก Shot → Inject prompt → Generate
# Integration: base_positive_prompt + sp_quality + sp_camera → Home.py
# ─────────────────────────────────────────────────────────────────────

import streamlit as st
import sys, json, re, zipfile, io
from pathlib import Path

_APP = Path(__file__).parents[1]
if str(_APP) not in sys.path:
    sys.path.insert(0, str(_APP))

from ui.page_base import setup_page
setup_page("Script Studio", "🎬", sidebar="collapsed")

try:
    from core.tags_const import QUALITY_PRESETS, CAMERA_PRESETS
except Exception as _e:
    import logging as _logging; _logging.getLogger(__name__).debug(f"[Scripts] tags_const import suppressed: {_e}")
    QUALITY_PRESETS = {}
    CAMERA_PRESETS  = {}

try:
    from core.persist import save_settings, save_tags_state
except Exception as _e:
    import logging as _logging; _logging.getLogger(__name__).debug(f"[Scripts] persist import suppressed: {_e}")
    def save_settings(**_): pass
    def save_tags_state(**_): pass

# ══════════════════════════════════════════════════════════════════
# CSS
# ══════════════════════════════════════════════════════════════════
st.markdown("""<style>
/* Script list items */
.sc-item {
    background:#111827;border:1px solid rgba(99,130,255,.12);
    border-radius:8px;padding:10px 14px;margin-bottom:6px;
    cursor:pointer;transition:all .15s;
}
.sc-item:hover { border-color:rgba(99,130,255,.35); background:#1a2436; }
.sc-title { font-size:.88rem;font-weight:600;color:#e2e8f0;line-height:1.3; }
.sc-meta  { font-size:.7rem;color:#475569;margin-top:3px; }
.sc-badge {
    display:inline-block;font-size:.6rem;padding:2px 8px;
    border-radius:20px;font-weight:700;margin-left:6px;
}
.badge-3d   { background:rgba(99,130,255,.15);color:#6382ff; }
.badge-real { background:rgba(16,185,129,.12);color:#10b981; }
.badge-cg   { background:rgba(245,158,11,.12);color:#f59e0b; }

/* Shot card */
.shot-card {
    background:#111827;border:1px solid rgba(99,130,255,.12);
    border-radius:10px;padding:14px 16px;margin-bottom:10px;
}
.shot-sec {
    font-family:monospace;font-size:.65rem;color:#6382ff;
    background:rgba(99,130,255,.1);padding:2px 8px;
    border-radius:4px;margin-right:8px;
}
.shot-name  { font-size:.82rem;font-weight:700;color:#e2e8f0; }
.field-lbl  { font-size:.6rem;font-weight:700;letter-spacing:1px;color:#475569;text-transform:uppercase;margin-bottom:3px; }
.field-val  { font-size:.8rem;color:#94a3b8;line-height:1.5; }
.prompt-box {
    background:#0f172a;border:1px solid rgba(99,130,255,.2);
    border-radius:8px;padding:12px;
    font-family:monospace;font-size:.73rem;color:#c7d2fe;
    line-height:1.7;word-break:break-word;margin-top:8px;
}
.vo-block {
    border-left:3px solid #10b981;padding:6px 10px;
    background:rgba(16,185,129,.06);border-radius:0 6px 6px 0;
    font-size:.78rem;color:#94a3b8;font-style:italic;margin-top:6px;
}
.inject-bar {
    position:sticky;top:0;z-index:50;
    background:rgba(13,19,32,.9);backdrop-filter:blur(10px);
    border-bottom:1px solid rgba(99,130,255,.15);
    padding:10px 0;margin-bottom:16px;
}
</style>""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════
# PARSER  —  รองรับ 2 format: Pixar inline + SORA SCENES block
# ══════════════════════════════════════════════════════════════════

def _parse_pixar_shots(raw: str) -> list[dict]:
    """Pixar format: SHOTS list of {sec:"...", shot:"...", cam:"...", act:"..."}"""
    shots = []
    for m in re.finditer(
        r'\{sec:\s*"([^"]+)",\s*shot:\s*"([^"]+)",\s*cam:\s*"([^"]+)",\s*act:\s*"([^"]+)"'
        r'(?:,\s*vo:\s*"([^"]*)")?(?:,\s*quality:\s*"([^"]*)")?'
        , raw,
    ):
        shots.append({
            "sec": m.group(1), "shot": m.group(2),
            "cam": m.group(3), "act":  m.group(4),
            "vo":  m.group(5) or "", "quality": m.group(6) or "",
        })
    return shots


def _parse_sora_shots(raw: str) -> list[dict]:
    """SORA format: SCENES line-by-line {id:"...", sec:"...", shot:"...", cam:"...", act:[...]}"""
    shots = []
    in_scenes = False
    for line in raw.split("\n"):
        stripped = line.strip()
        if stripped.startswith("SCENES:"):
            in_scenes = True
            continue
        if in_scenes and stripped and not stripped.startswith("-"):
            in_scenes = False   # block ended
        if not in_scenes:
            continue
        if not (stripped.startswith("- {id:") or stripped.startswith("- {sec:")):
            continue
        sec_m  = re.search(r'sec:\s*"([^"]+)"',   stripped)
        shot_m = re.search(r'shot:\s*"([^"]+)"',  stripped)
        cam_m  = re.search(r'cam:\s*"([^"]+)"',   stripped)
        act_m  = re.search(r'act:\s*\[([^\]]+)\]', stripped)
        if not (sec_m and shot_m and cam_m):
            continue
        act_str = ""
        if act_m:
            act_items = re.findall(r'"([^"]+)"', act_m.group(1))
            act_str   = " | ".join(act_items)
        shots.append({
            "sec":     sec_m.group(1),
            "shot":    shot_m.group(1),
            "cam":     cam_m.group(1),
            "act":     act_str,
            "vo":      "",
            "quality": "",
        })
    # Pair VO from audio block if shots have none
    if shots:
        vo_m = re.search(r'vo:\s*\{[^}]*hero:\s*"([^"]+)"', raw)
        if vo_m and not shots[0]["vo"]:
            shots[0]["vo"] = vo_m.group(1)
    return shots


def _extract_props_prompt(raw: str) -> str:
    """Extract visual PROPS fields → prompt-friendly string."""
    parts = []
    for m in re.finditer(r'effect_\w+:\s*"([^"]{5,120})"', raw):
        parts.append(m.group(1))
    for key in ("macro_subject", "substance_agent", "reaction_vfx"):
        m = re.search(rf'{key}[^:]*:\s*[{{\""]([^"}}\n]{{5,100}})', raw)
        if m:
            parts.append(m.group(1))
    return ", ".join(p.strip() for p in parts if p.strip())[:200]


_ASPECT_RES: dict[str, tuple[int, int]] = {
    "9:16":  (768, 1344),
    "16:9":  (1344, 768),
    "1:1":   (1024, 1024),
    "2:3":   (832, 1216),
    "3:2":   (1216, 832),
}
_BROKEN_RE = re.compile(r"กรุณา|ดูเหมือน|ไม่สมบูรณ์|หัวข้อหรือคอนเซ็ปต์")


def parse_script(filename: str, raw: str) -> dict | None:
    """Parse animation script → structured dict.
    • Pixar inline shots   — {sec:, shot:, cam:, act:}
    • SORA SCENES block    — {id:, sec:, shot:, cam:, act:[]}
    • Broken AI-error files → None (filtered out)
    """
    if _BROKEN_RE.search(raw) and "VIDEO:" not in raw:
        return None

    title_m  = re.match(r"^\d+_(.+)\.txt$", filename)
    title    = title_m.group(1).replace("_", " ").strip() if title_m else filename
    num_m    = re.match(r"^(\d+)_", filename)
    num      = int(num_m.group(1)) if num_m else 0

    is_sora  = bool(re.search(r"SORA HOLLYWOOD|SCENES:\s*\n\s+-\s*\{id:", raw))
    fmt      = "sora" if is_sora else "pixar"

    look_m     = re.search(r'look:\s*"([^"]+)"', raw)
    look       = look_m.group(1) if look_m else ""
    aspect_m   = re.search(r'aspect:\s*"([^"]+)"', raw)
    aspect     = aspect_m.group(1) if aspect_m else "9:16"
    grade_m    = re.search(r'grade:\s*"([^"]+)"', raw)
    grade      = grade_m.group(1) if grade_m else ""
    lighting_m = re.search(r'lighting:\s*"([^"]+)"', raw)
    lighting   = lighting_m.group(1) if lighting_m else ""
    resolution = _ASPECT_RES.get(aspect, (768, 1344))

    loc_m    = re.search(r'LOCATION:\s*\{[^}]*name:\s*"([^"]+)"[^}]*bg:\s*"([^"]+)"', raw)
    loc_name = loc_m.group(1) if loc_m else ""
    loc_bg   = loc_m.group(2) if loc_m else ""

    main_m    = re.search(r"MAIN_CHARACTER:\s*(.+)", raw)
    main_ch   = main_m.group(1).strip() if main_m else ""
    hero_m    = re.search(r"HERO_CHARACTER:\s*(.+)", raw)
    hero      = hero_m.group(1).strip() if hero_m else ""
    villain_m = re.search(r"VILLAIN_CHARACTER:\s*(.+)", raw)
    villain   = villain_m.group(1).strip() if villain_m else ""

    main_ch_desc = ""
    main_block_m = re.search(
        r"MAIN_CHARACTER:[^\n]*\n((?:(?!HERO_CHARACTER:|VILLAIN_CHARACTER:|^===).+\n)*)",
        raw, re.MULTILINE,
    )
    if main_block_m:
        _blk = main_block_m.group(1)
        _s   = re.search(r"Style:\s*(.+)", _blk)
        _b   = re.search(r"Body:\s*(.+)",  _blk)
        _f   = re.search(r"Face:\s*(.+)",  _blk)
        main_ch_desc = ", ".join(g.group(1).strip() for g in (_s, _b, _f) if g)

    if is_sora and not main_ch_desc:
        cast_m = re.search(r"CAST:\s*\n((?:  .+\n)*)", raw)
        if cast_m:
            cast_lines = [l.strip() for l in cast_m.group(1).splitlines() if l.strip()]
            main_ch_desc = " | ".join(cast_lines[:4])

    music_m      = re.search(r'bed:\s*"([^"]+)"', raw)
    music        = music_m.group(1) if music_m else ""
    props_prompt = _extract_props_prompt(raw) if "PROPS:" in raw else ""

    shots = _parse_sora_shots(raw) if is_sora else _parse_pixar_shots(raw)
    if not shots:
        return None

    style = "3D Pixar"
    if is_sora or re.search(r"Hollywood|CG render", look, re.I):
        style = "Cinematic CG"
    elif re.search(r"DSLR|hyper-realistic|Realistic DSLR|photoreal", look, re.I):
        style = "Realistic"

    return {
        "id": num, "title": title, "style": style, "fmt": fmt,
        "look": look, "aspect": aspect, "resolution": resolution,
        "grade": grade, "lighting": lighting,
        "loc_name": loc_name, "loc_bg": loc_bg,
        "main_ch": main_ch, "main_ch_desc": main_ch_desc,
        "hero": hero, "villain": villain,
        "music": music, "props_prompt": props_prompt,
        "shots": shots,
        "_raw": raw, "_filename": filename,
    }


@st.cache_data(show_spinner=False)
def load_zip_bytes(raw_bytes: bytes) -> tuple[list[dict], dict]:
    """Parse ZIP bytes → (scripts list, stats dict)."""
    scripts = []
    stats   = {"total": 0, "valid": 0, "broken": 0, "pixar": 0, "sora": 0}
    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            names = sorted([n for n in zf.namelist() if n.endswith(".txt")])
            stats["total"] = len(names)
            for filepath in names:
                try:
                    raw   = zf.read(filepath).decode("utf-8", errors="ignore").strip()
                    fname = Path(filepath).name
                    if not fname:
                        continue
                    parsed = parse_script(fname, raw)
                    if parsed:
                        scripts.append(parsed)
                        stats["valid"]       += 1
                        stats[parsed["fmt"]] += 1
                    else:
                        stats["broken"] += 1
                except Exception as e:
                    _logger.debug(f"skip {filepath}: {e}")
                    stats["broken"] += 1
    except Exception as e:
        st.error(f"❌ เปิด ZIP ไม่ได้: {e}")
    return scripts, stats


# ══════════════════════════════════════════════════════════════════
# PROMPT BUILDER
# ══════════════════════════════════════════════════════════════════
def build_image_prompt(
    script: dict, shot: dict, quality_key: str, camera_key: str,
    flags: dict | None = None,
) -> str:
    """สร้าง image prompt จาก script + shot + MAG quality/camera presets"""
    if flags is None:
        flags = {}
    use_quality = flags.get("use_quality", True)
    use_look    = flags.get("use_look",    True)
    use_char    = flags.get("use_char",    False)
    use_loc     = flags.get("use_loc",     True)
    use_cam     = flags.get("use_cam",     True)
    use_props   = flags.get("use_props",   True)
    use_grade   = flags.get("use_grade",   False)

    parts = []

    q_tags = QUALITY_PRESETS.get(quality_key, "")
    if quality_key == "custom":
        q_tags = st.session_state.get("sp_custom_qual", "")
    if q_tags and use_quality:
        parts.append(q_tags)

    if use_look and script.get("look"):
        look_clean = re.sub(r"\b(8K|4K|fps|aspect|duration|stab)[^,]*", "", script["look"], flags=re.I)
        look_clean = look_clean.strip(", ")
        if look_clean:
            parts.append(look_clean)
    if use_grade and script.get("grade"):
        parts.append(script["grade"])
    if use_grade and script.get("lighting"):
        parts.append(script["lighting"])

    if use_char and script.get("main_ch_desc"):
        parts.append(script["main_ch_desc"])

    if use_loc and script.get("loc_bg"):
        parts.append(script["loc_bg"])

    cam_tags = CAMERA_PRESETS.get(camera_key, "")
    if cam_tags and use_cam:
        parts.append(cam_tags)

    if shot.get("act"):
        parts.append(shot["act"])

    if use_props and script.get("props_prompt"):
        parts.append(script["props_prompt"])

    if shot.get("quality") and use_quality:
        parts.append(shot["quality"])

    return ", ".join(p.strip(" ,") for p in parts if p.strip(" ,"))

# ══════════════════════════════════════════════════════════════════
# SESSION STATE
# ══════════════════════════════════════════════════════════════════
# sc_* keys ถูก register ใน SessionManager.DEFAULTS แล้ว
# SessionManager.init_state() (เรียกจาก Home.py) init ทั้งหมดก่อนโหลดหน้านี้
# เก็บ guard ไว้เป็น safety net กรณีเปิดหน้านี้โดยตรงโดยไม่ผ่าน Home.py
try:
    from core.session_manager import SessionManager as _SM
    _SM.init_state()
except Exception as _e:
    import logging as _logging; _logging.getLogger(__name__).warning(f"[Scripts] SessionManager.init_state suppressed: {_e}")


# ══════════════════════════════════════════════════════════════════
# HEADER
# ══════════════════════════════════════════════════════════════════
_scripts: list[dict] = st.session_state["sc_scripts"]
_total = len(_scripts)

hcol1, hcol2, hcol3 = st.columns([5, 2, 1])
with hcol1:
    st.markdown("## 🎬 Script Studio")
    if _total:
        _cnt_3d   = sum(1 for s in _scripts if s["style"] == "3D Pixar")
        _cnt_real = sum(1 for s in _scripts if s["style"] == "Realistic")
        _cnt_cg   = sum(1 for s in _scripts if s["style"] == "Cinematic CG")
        _cnt_sora = sum(1 for s in _scripts if s.get("fmt") == "sora")
        _stats    = st.session_state.get("sc_load_stats", {})
        _broken   = _stats.get("broken", 0)
        _info = f"✅ {_total} scripts · 🎨 {_cnt_3d} Pixar · 🎬 {_cnt_cg} CG ({_cnt_sora} SORA) · 📷 {_cnt_real} Real"
        if _broken:
            _info += f" · ⚠️ {_broken} filtered"
        st.caption(_info)
    else:
        st.caption("Upload ZIP ที่มี animation scripts (.txt) เพื่อเริ่มต้น")
with hcol2:
    if _total:
        st.markdown(
            f'<div style="background:rgba(16,185,129,.1);border:1px solid rgba(16,185,129,.2);'
            f'border-radius:8px;padding:8px 14px;text-align:center;font-size:.8rem;color:#10b981;font-weight:600;">'
            f'✅ Loaded · {_total} scripts</div>',
            unsafe_allow_html=True
        )
with hcol3:
    if _total and st.button("🔄 Reset", use_container_width=True, help="เคลียร์ scripts ที่โหลดไว้"):
        st.session_state["sc_scripts"]    = []
        st.session_state["sc_sel_id"]     = None
        st.session_state["sc_load_stats"] = {}
        st.rerun()

st.markdown('<div style="height:1px;background:rgba(99,130,255,.12);margin:4px 0 16px;"></div>', unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════
# UPLOAD
# ══════════════════════════════════════════════════════════════════
if not _total:
    upcol1, upcol2, upcol3 = st.columns([1, 2, 1])
    with upcol2:
        st.markdown("""
        <div style="text-align:center;padding:20px 0 10px;">
        <div style="font-size:3rem;margin-bottom:12px;">📦</div>
        <div style="font-size:1.1rem;font-weight:700;color:#c7d2fe;margin-bottom:8px;">Upload Script ZIP</div>
        <div style="font-size:.83rem;color:#64748b;line-height:1.6;">
            ZIP ที่มีไฟล์ <code>.txt</code> รูปแบบ 3D Pixar / SORA YAML script<br>
            รองรับ Pixar inline + SORA SCENES format · กรองไฟล์เสียอัตโนมัติ
        </div>
        </div>
        """, unsafe_allow_html=True)

        uploaded = st.file_uploader(
            "เลือก ZIP file",
            type=["zip"],
            key="sc_zip_upload",
            label_visibility="collapsed",
        )

        if uploaded:
            with st.spinner(f"📂 กำลังโหลด {uploaded.name}..."):
                raw_bytes      = uploaded.read()
                parsed, stats  = load_zip_bytes(raw_bytes)

            if parsed:
                st.session_state["sc_scripts"]    = parsed
                st.session_state["sc_load_stats"] = stats
                _b = stats.get("broken", 0)
                _s = stats.get("sora", 0)
                _p = stats.get("pixar", 0)
                msg = f"✅ โหลดสำเร็จ {len(parsed)} scripts! (Pixar: {_p} · SORA: {_s}"
                if _b:
                    msg += f" · ⚠️ กรองออก {_b} ไฟล์เสีย"
                msg += ")"
                st.success(msg)
                st.rerun()
            else:
                st.error("❌ ไม่พบ scripts ใน ZIP หรือ format ไม่ถูกต้อง")
    st.stop()


# ══════════════════════════════════════════════════════════════════
# MAIN LAYOUT — 2 COLUMNS
# ══════════════════════════════════════════════════════════════════
left_col, right_col = st.columns([1, 2], gap="medium")

# ── LEFT: Script List ─────────────────────────────────────────────
with left_col:
    # Search + Filter
    _search = st.text_input(
        "ค้นหา", placeholder="🔍 ชื่อ script, สถานที่...",
        value=st.session_state["sc_search"],
        key="sc_search_inp", label_visibility="collapsed",
    )
    st.session_state["sc_search"] = _search

    fcols = st.columns(5)
    _filters = [("all","ทั้งหมด"), ("3D Pixar","3D"), ("Cinematic CG","CG"), ("Realistic","Real"), ("sora","SORA")]
    for _fi, (_fv, _fl) in enumerate(_filters):
        with fcols[_fi]:
            if st.button(
                _fl, key=f"sc_flt_{_fv}",
                type="primary" if st.session_state["sc_filter"] == _fv else "secondary",
                use_container_width=True,
            ):
                st.session_state["sc_filter"] = _fv
                st.rerun()

    st.markdown("")

    # Filter scripts
    _fv   = st.session_state["sc_filter"]
    _sq   = _search.lower()
    _shown = [
        s for s in _scripts
        if (_fv == "all"
            or (_fv == "sora" and s.get("fmt") == "sora")
            or (_fv != "sora" and s["style"] == _fv))
        and (not _sq or _sq in s["title"].lower() or _sq in s.get("loc_name","").lower() or _sq in str(s["id"]))
    ]

    st.caption(f"แสดง {len(_shown)} / {_total}")

    # List items
    _sel_id = st.session_state["sc_sel_id"]
    for _s in _shown:
        _is_sel    = _s["id"] == _sel_id
        _badge_cls = "badge-real" if _s["style"] == "Realistic" else "badge-cg" if _s["style"] == "Cinematic CG" else "badge-3d"
        _badge_lbl = _s["style"].replace("Cinematic ", "")
        _fmt_tag   = ' <span style="font-size:.52rem;background:rgba(168,85,247,.12);color:#a855f7;padding:1px 5px;border-radius:3px;">SORA</span>' if _s.get("fmt") == "sora" else ""
        _res       = _s.get("resolution", (768,1344))
        _aspect    = _s.get("aspect", "9:16")
        _loc_str   = f"📍 {_s['loc_name']}" if _s["loc_name"] else f"🎬 {len(_s['shots'])} shots"
        _meta_extra = f" · {_aspect} ({_res[0]}×{_res[1]})"
        _sel_style = "border-color:rgba(99,130,255,.5);background:rgba(99,130,255,.08);" if _is_sel else ""

        st.markdown(
            f'<div class="sc-item" style="{_sel_style}">'
            f'<div class="sc-title">'
            f'<span style="font-family:monospace;font-size:.62rem;color:#374151;margin-right:6px;">'
            f'{str(_s["id"]).zfill(3)}</span>{_s["title"]}'
            f'<span class="sc-badge {_badge_cls}">{_badge_lbl}</span>{_fmt_tag}'
            f'</div>'
            f'<div class="sc-meta">{_loc_str}{_meta_extra}</div>'
            f'</div>',
            unsafe_allow_html=True
        )
        if st.button("เลือก", key=f"sc_sel_{_s['id']}",
                     use_container_width=True):
            st.session_state["sc_sel_id"] = _s["id"]
            st.rerun()


# ── RIGHT: Script Detail ───────────────────────────────────────────
with right_col:
    _sel_id = st.session_state["sc_sel_id"]
    if not _sel_id:
        st.markdown(
            '<div style="text-align:center;padding:80px 20px;color:#374151;">'
            '<div style="font-size:3rem;margin-bottom:12px;opacity:.4;">🎬</div>'
            '<div>เลือก script จากรายการทางซ้าย</div>'
            '</div>',
            unsafe_allow_html=True
        )
        st.stop()

    _sc = next((s for s in _scripts if s["id"] == _sel_id), None)
    if not _sc:
        st.warning("ไม่พบ script")
        st.stop()

    _q_now      = st.session_state.get("sp_quality", "anime")
    _cam_now    = st.session_state.get("sp_camera", "auto")
    _style_color = {"Realistic": "#10b981", "Cinematic CG": "#f59e0b"}.get(_sc["style"], "#6382ff")
    _edit_mode  = st.session_state["sc_edit_mode"]
    _pf         = st.session_state["sc_prompt_flags"]

    # ── TOP BAR: Title + Edit toggle ───────────────────────────────
    _tb1, _tb2 = st.columns([5, 1])
    with _tb1:
        st.markdown(
            f'<div style="font-family:monospace;font-size:.65rem;color:#374151;margin-bottom:2px;">Script #{str(_sc["id"]).zfill(3)}</div>'
            f'<div style="font-size:1.3rem;font-weight:700;color:#e2e8f0;">{_sc["title"]}</div>',
            unsafe_allow_html=True
        )
    with _tb2:
        if st.button(
            "✅ บันทึก" if _edit_mode else "✏️ แก้ไข",
            key="sc_toggle_edit",
            type="primary" if _edit_mode else "secondary",
            use_container_width=True,
        ):
            st.session_state["sc_edit_mode"] = not _edit_mode
            st.rerun()

    st.markdown('<div style="height:1px;background:rgba(99,130,255,.1);margin:10px 0 16px;"></div>', unsafe_allow_html=True)

    # ══════════════════════════════════════════════════════════════
    # EDIT MODE — 2 Tabs: Form | Raw YAML
    # ══════════════════════════════════════════════════════════════
    if _edit_mode:
        st.markdown(
            '<div style="background:rgba(251,191,36,.06);border:1px solid rgba(251,191,36,.2);'
            'border-radius:8px;padding:8px 14px;margin-bottom:14px;font-size:.78rem;color:#fbbf24;">'
            '✏️ โหมดแก้ไข — กด <strong>✅ บันทึก</strong> เพื่อยืนยัน หรือเปลี่ยนไป <strong>Raw YAML</strong> เพื่อแก้ต้นฉบับ'
            '</div>',
            unsafe_allow_html=True
        )

        _tab_form, _tab_raw = st.tabs(["📋 Form Editor", "📄 Raw YAML"])

        # ── TAB 1: FORM ────────────────────────────────────────────
        with _tab_form:
            with st.expander("📋 ข้อมูล Script (Header)", expanded=True):
                _e_title  = st.text_input("ชื่อ Script", value=_sc.get("title", ""), key="ed_title")
                _e_loc    = st.text_input("📍 สถานที่ (loc_name)", value=_sc.get("loc_name", ""), key="ed_loc")
                _e_bg     = st.text_area("🖼️ Background Description", value=_sc.get("loc_bg", ""), height=75, key="ed_bg")
                _e_look   = st.text_area("🎥 Video Look / Style", value=_sc.get("look", ""), height=75, key="ed_look")
                _e_music  = st.text_input("🎵 Background Music", value=_sc.get("music", ""), key="ed_music")

                st.markdown("**ตัวละคร**")
                _ch1, _ch2, _ch3 = st.columns(3)
                with _ch1:
                    _e_main = st.text_input("MAIN", value=_sc.get("main_ch", ""), key="ed_main")
                with _ch2:
                    _e_hero = st.text_input("HERO", value=_sc.get("hero", ""), key="ed_hero")
                with _ch3:
                    _e_villain = st.text_input("VILLAIN", value=_sc.get("villain", ""), key="ed_villain")

                _e_main_desc = st.text_area(
                    "✨ MAIN Character Description (ใส่ใน prompt)",
                    value=_sc.get("main_ch_desc", ""),
                    height=60, key="ed_main_desc",
                    help="Style + Body + Face — จะถูกใส่ใน prompt เมื่อเปิด toggle 'Character'"
                )

            # Shot editor
            st.markdown(
                '<div style="display:flex;align-items:center;gap:8px;margin:4px 0 12px;">'
                '<div style="width:3px;height:14px;background:#06b6d4;border-radius:2px;"></div>'
                '<span style="font-size:.65rem;font-weight:700;letter-spacing:1.5px;color:#06b6d4;">SHOTS</span>'
                f'<span style="font-size:.62rem;color:#374151;">{len(_sc["shots"])} shots</span>'
                '</div>',
                unsafe_allow_html=True
            )

            _edited_shots = []
            _del_idx     = None
            _move_up_idx = None

            for _si, _shot in enumerate(_sc["shots"]):
                with st.expander(f'Shot {_si+1} · {_shot.get("sec","?")}s · {_shot.get("shot","")}', expanded=True):
                    _es1, _es2, _es3 = st.columns([2, 2, 1])
                    with _es1:
                        _e_sec  = st.text_input("⏱️ Timing (sec)", value=_shot.get("sec", ""), key=f"ed_sec_{_si}")
                    with _es2:
                        _e_shot = st.text_input("🎬 Shot Name",    value=_shot.get("shot",""), key=f"ed_shot_{_si}")
                    with _es3:
                        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
                        if st.button("🗑️", key=f"ed_del_{_si}", help="ลบ Shot นี้"):
                            _del_idx = _si

                    _e_cam  = st.text_input("📸 Camera",    value=_shot.get("cam",""),     key=f"ed_cam_{_si}")
                    _e_act  = st.text_area("🎭 Action",     value=_shot.get("act",""),     height=75, key=f"ed_act_{_si}")
                    _e_vo   = st.text_area("🗣️ VO / Dialog", value=_shot.get("vo",""),     height=60, key=f"ed_vo_{_si}")
                    _e_qual = st.text_area("✨ Quality Notes", value=_shot.get("quality",""), height=55, key=f"ed_qual_{_si}")

                    # Realtime prompt preview
                    _prev_shot = {"sec": _e_sec, "shot": _e_shot, "cam": _e_cam,
                                  "act": _e_act, "vo": _e_vo, "quality": _e_qual}
                    _prev_sc   = {**_sc,
                                  "title": st.session_state.get("ed_title", _sc["title"]),
                                  "loc_bg": st.session_state.get("ed_bg", _sc["loc_bg"]),
                                  "look": st.session_state.get("ed_look", _sc["look"]),
                                  "main_ch_desc": st.session_state.get("ed_main_desc", _sc.get("main_ch_desc",""))}
                    _prev_prompt = build_image_prompt(_prev_sc, _prev_shot, _q_now, _cam_now, _pf)
                    st.markdown(
                        '<div style="font-size:.58rem;font-weight:700;letter-spacing:1.2px;'
                        'color:#6382ff;margin-top:8px;margin-bottom:3px;">⚡ PROMPT PREVIEW</div>'
                        f'<div class="prompt-box" style="font-size:.68rem;">{_prev_prompt}</div>',
                        unsafe_allow_html=True
                    )

                    if _si > 0:
                        if st.button("⬆️ เลื่อนขึ้น", key=f"ed_up_{_si}"):
                            _move_up_idx = _si

                    _edited_shots.append({
                        "sec": _e_sec, "shot": _e_shot, "cam": _e_cam,
                        "act": _e_act, "vo": _e_vo, "quality": _e_qual,
                    })

            # Delete / reorder
            if _del_idx is not None:
                _edited_shots.pop(_del_idx)
            if _move_up_idx is not None and _move_up_idx > 0:
                _edited_shots.insert(_move_up_idx - 1, _edited_shots.pop(_move_up_idx))

            st.markdown("")
            if st.button("➕ เพิ่ม Shot ใหม่", use_container_width=True, key="ed_add_shot"):
                _edited_shots.append({
                    "sec": f"{len(_edited_shots)*1.5:.1f}-{len(_edited_shots)*1.5+1.5:.1f}",
                    "shot": "NEW SHOT", "cam": "", "act": "", "vo": "", "quality": "",
                })

            st.markdown("")
            if st.button("✅ บันทึกการแก้ไขทั้งหมด", type="primary", use_container_width=True, key="ed_save_form"):
                for _idx, _s in enumerate(st.session_state["sc_scripts"]):
                    if _s["id"] == _sel_id:
                        st.session_state["sc_scripts"][_idx].update({
                            "title":       st.session_state.get("ed_title",     _sc["title"]),
                            "loc_name":    st.session_state.get("ed_loc",       _sc["loc_name"]),
                            "loc_bg":      st.session_state.get("ed_bg",        _sc["loc_bg"]),
                            "look":        st.session_state.get("ed_look",      _sc["look"]),
                            "music":       st.session_state.get("ed_music",     _sc["music"]),
                            "main_ch":     st.session_state.get("ed_main",      _sc["main_ch"]),
                            "main_ch_desc": st.session_state.get("ed_main_desc", _sc.get("main_ch_desc","")),
                            "hero":        st.session_state.get("ed_hero",      _sc["hero"]),
                            "villain":     st.session_state.get("ed_villain",   _sc["villain"]),
                            "shots":       _edited_shots,
                        })
                        break
                st.session_state["sc_edit_mode"] = False
                st.toast("✅ บันทึก Form สำเร็จ!", icon="✅")
                st.rerun()

        # ── TAB 2: RAW YAML ────────────────────────────────────────
        with _tab_raw:
            st.markdown(
                '<div style="font-size:.75rem;color:#64748b;margin-bottom:8px;">'
                '📝 แก้ไข raw text โดยตรง — กด <strong>บันทึก & Re-parse</strong> ระบบจะ parse ใหม่อัตโนมัติ'
                '</div>',
                unsafe_allow_html=True
            )
            _raw_val = st.text_area(
                "Raw YAML Content",
                value=_sc.get("_raw", ""),
                height=500,
                key="ed_raw_yaml",
                label_visibility="collapsed",
            )

            _rp1, _rp2 = st.columns(2)
            with _rp1:
                if st.button("🔄 บันทึก & Re-parse", type="primary", use_container_width=True, key="ed_save_raw"):
                    try:
                        _fname   = _sc.get("_filename", f"{str(_sel_id).zfill(3)}_.txt")
                        _reparsed = parse_script(_fname, _raw_val)
                        if _reparsed:
                            _reparsed["id"] = _sel_id   # คง id เดิม
                            for _idx, _s in enumerate(st.session_state["sc_scripts"]):
                                if _s["id"] == _sel_id:
                                    st.session_state["sc_scripts"][_idx] = _reparsed
                                    break
                            st.session_state["sc_edit_mode"] = False
                            st.toast("✅ Re-parse สำเร็จ!", icon="✅")
                            st.rerun()
                        else:
                            st.error("❌ Parse ไม่สำเร็จ — ตรวจสอบ format ของ raw text")
                    except Exception as _e:
                        st.error(f"❌ Error: {_e}")
            with _rp2:
                if st.button("↩️ Reset เป็นต้นฉบับ", use_container_width=True, key="ed_reset_raw"):
                    st.rerun()   # widget จะ reset กลับเป็น value เดิมใน rerun

        st.stop()

    # ══════════════════════════════════════════════════════════════
    # VIEW MODE
    # ══════════════════════════════════════════════════════════════

    # ── SCRIPT HEADER ──────────────────────────────────────────────
    st.markdown(
        f'<div style="background:linear-gradient(135deg,rgba(99,130,255,.06) 0%,transparent 100%);'
        f'border:1px solid rgba(99,130,255,.18);border-radius:12px;padding:14px 18px;margin-bottom:14px;">'
        f'<div style="display:flex;flex-wrap:wrap;gap:8px;font-size:.75rem;">'
        f'{"<span style=background:rgba(99,130,255,.1);border:1px solid rgba(99,130,255,.2);color:#818cf8;padding:3px 10px;border-radius:6px;>📍 " + _sc["loc_name"] + "</span>" if _sc["loc_name"] else ""}'
        f'<span style="background:rgba(99,130,255,.08);border:1px solid {_style_color}30;color:{_style_color};padding:3px 10px;border-radius:6px;">🎨 {_sc["style"]}</span>'
        f'<span style="background:#111827;border:1px solid rgba(255,255,255,.07);color:#64748b;padding:3px 10px;border-radius:6px;">🎞️ {len(_sc["shots"])} shots</span>'
        f'{"<span style=background:#111827;border:1px solid rgba(255,255,255,.07);color:#64748b;padding:3px 10px;border-radius:6px;>🎵 " + _sc["music"][:50] + "...</span>" if _sc["music"] else ""}'
        f'</div></div>',
        unsafe_allow_html=True
    )

    if _sc.get("look"):
        with st.expander("🎥 Video Style / Look", expanded=False):
            st.code(_sc["look"], language=None)

    # ── MAG SETTINGS ───────────────────────────────────────────────
    st.markdown(
        '<div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">'
        '<div style="width:3px;height:14px;background:#6382ff;border-radius:2px;"></div>'
        '<span style="font-size:.65rem;font-weight:700;letter-spacing:1.5px;color:#6382ff;">MAG SETTINGS</span>'
        '</div>',
        unsafe_allow_html=True
    )

    _q_label_map = {
        "pony_xl":"🐴 Pony XL","anime":"🎨 Anime","realistic":"📷 Realistic",
        "xl_base":"⚡ SDXL","flux":"⚗️ Flux","pony_nsfw":"🔞 Pony 18+",
        "illustrious":"🌟 Illustrious","nai_v3":"🎀 NAI v3",
        "none":"⬜ ไม่ใช้","custom":"✏️ Custom",
    }
    _cam_label_map = {
        "auto":"🎯 Auto","full_body":"🧍 Full Body","portrait":"🖼️ Portrait",
        "cowboy_shot":"🤠 Cowboy","from_behind":"↩️ Behind",
        "cinematic":"🎬 Cinematic","pov":"👁️ POV",
    }

    sc1, sc2 = st.columns(2)
    with sc1:
        st.markdown(
            f'<div style="background:#111827;border:1px solid rgba(99,130,255,.15);'
            f'border-radius:8px;padding:8px 12px;font-size:.78rem;">'
            f'<div style="color:#475569;font-size:.62rem;margin-bottom:2px;">STYLE</div>'
            f'<div style="font-weight:600;color:#c7d2fe;">{_q_label_map.get(_q_now, _q_now)}</div>'
            f'</div>',
            unsafe_allow_html=True
        )
    with sc2:
        st.markdown(
            f'<div style="background:#111827;border:1px solid rgba(6,182,212,.15);'
            f'border-radius:8px;padding:8px 12px;font-size:.78rem;">'
            f'<div style="color:#475569;font-size:.62rem;margin-bottom:2px;">CAMERA</div>'
            f'<div style="font-weight:600;color:#a5f3fc;">{_cam_label_map.get(_cam_now, _cam_now)}</div>'
            f'</div>',
            unsafe_allow_html=True
        )
    st.caption("💡 เปลี่ยน Style/Camera ได้ที่ [⚙️ Settings](./04_Settings)")

    # ── PROMPT BUILDER ─────────────────────────────────────────────
    st.markdown("")
    with st.expander("⚙️ Prompt Builder — เลือกส่วนที่ใส่ใน prompt", expanded=False):
        st.markdown(
            '<div style="font-size:.72rem;color:#64748b;margin-bottom:10px;">'
            'เปิด/ปิดแต่ละส่วนที่จะรวมเข้า prompt — มีผลกับทุก Shot ของ Script นี้'
            '</div>',
            unsafe_allow_html=True
        )
        _pb1, _pb2, _pb3, _pb4, _pb5, _pb6, _pb7 = st.columns(7)
        with _pb1:
            _pf["use_quality"] = st.checkbox("✨ Quality", value=_pf.get("use_quality", True),  key="pf_quality")
        with _pb2:
            _pf["use_look"]    = st.checkbox("🎥 Look",    value=_pf.get("use_look",    True),  key="pf_look")
        with _pb3:
            _pf["use_grade"]   = st.checkbox("🎨 Grade",   value=_pf.get("use_grade",   False), key="pf_grade",
                                             help="เพิ่ม color grade + lighting (SORA format)")
        with _pb4:
            _pf["use_char"]    = st.checkbox("👤 Char",    value=_pf.get("use_char",    False), key="pf_char",
                                             help="เพิ่ม Style+Body+Face ของตัวละครหลัก")
        with _pb5:
            _pf["use_loc"]     = st.checkbox("📍 Loc",     value=_pf.get("use_loc",     True),  key="pf_loc")
        with _pb6:
            _pf["use_cam"]     = st.checkbox("📸 Cam",     value=_pf.get("use_cam",     True),  key="pf_cam")
        with _pb7:
            _pf["use_props"]   = st.checkbox("✨ Props",   value=_pf.get("use_props",   True),  key="pf_props",
                                             help="เพิ่ม particle effects จาก PROPS block")
        st.session_state["sc_prompt_flags"] = _pf

        # Info rows
        _info_rows = []
        if _pf.get("use_char") and _sc.get("main_ch_desc"):
            _info_rows.append(f'<span style="color:#6382ff;font-weight:600;">Char:</span> {_sc["main_ch_desc"][:100]}')
        elif _pf.get("use_char"):
            _info_rows.append('<span style="color:#f59e0b;">⚠️ ไม่มี Char desc — แก้ใน Edit Mode</span>')
        if _pf.get("use_props") and _sc.get("props_prompt"):
            _info_rows.append(f'<span style="color:#06b6d4;font-weight:600;">Props:</span> {_sc["props_prompt"][:100]}')
        if _pf.get("use_grade") and _sc.get("grade"):
            _info_rows.append(f'<span style="color:#a855f7;font-weight:600;">Grade:</span> {_sc["grade"][:80]}')
        if _info_rows:
            st.markdown(
                '<div style="margin-top:8px;font-size:.67rem;color:#94a3b8;line-height:1.8;">'
                + "<br>".join(_info_rows)
                + '</div>',
                unsafe_allow_html=True
            )

        # Resolution badge
        _res    = _sc.get("resolution", (768, 1344))
        _aspect = _sc.get("aspect", "9:16")
        st.markdown(
            f'<div style="margin-top:8px;font-size:.65rem;">'
            f'<span style="background:rgba(99,130,255,.1);border:1px solid rgba(99,130,255,.2);'
            f'color:#818cf8;padding:2px 8px;border-radius:4px;">📐 {_aspect} → {_res[0]}×{_res[1]}px (ComfyUI)</span>'
            f'</div>',
            unsafe_allow_html=True
        )

    # ── SHOTS ──────────────────────────────────────────────────────
    st.markdown("")
    st.markdown(
        '<div style="display:flex;align-items:center;gap:8px;margin-bottom:12px;">'
        '<div style="width:3px;height:14px;background:#06b6d4;border-radius:2px;"></div>'
        '<span style="font-size:.65rem;font-weight:700;letter-spacing:1.5px;color:#06b6d4;">SHOTS</span>'
        f'<span style="font-size:.62rem;color:#374151;">{len(_sc["shots"])} shots</span>'
        '</div>',
        unsafe_allow_html=True
    )

    for _si, _shot in enumerate(_sc["shots"]):
        _prompt = build_image_prompt(_sc, _shot, _q_now, _cam_now, _pf)

        with st.expander(
            f'Shot {_si+1}  ·  {_shot["sec"]}s  ·  {_shot["shot"]}',
            expanded=_si == 0,
        ):
            mc1, mc2 = st.columns(2)
            with mc1:
                st.markdown(f'<div class="field-lbl">📸 Camera</div><div class="field-val">{_shot["cam"]}</div>', unsafe_allow_html=True)
            with mc2:
                if _shot.get("quality"):
                    st.markdown(f'<div class="field-lbl">✨ Quality notes</div><div class="field-val" style="font-family:monospace;font-size:.72rem;color:#06b6d4;">{_shot["quality"][:100]}</div>', unsafe_allow_html=True)

            st.markdown(f'<div class="field-lbl" style="margin-top:8px;">🎭 Action</div><div class="field-val">{_shot["act"]}</div>', unsafe_allow_html=True)

            if _shot.get("vo"):
                st.markdown(f'<div class="field-lbl" style="margin-top:8px;">🗣️ VO / Script</div><div class="vo-block">{_shot["vo"]}</div>', unsafe_allow_html=True)

            st.markdown("")
            st.markdown(
                '<div style="font-size:.6rem;font-weight:700;letter-spacing:1.5px;color:#6382ff;margin-bottom:4px;">IMAGE PROMPT</div>',
                unsafe_allow_html=True
            )
            st.markdown(f'<div class="prompt-box">{_prompt}</div>', unsafe_allow_html=True)

            btn_c1, btn_c2, btn_c3 = st.columns([2, 2, 1])
            with btn_c1:
                if st.button(
                    f"🚀 ส่ง Generate — Shot {_si+1}",
                    key=f"inject_{_sc['id']}_{_si}",
                    type="primary", use_container_width=True,
                ):
                    st.session_state["base_positive_prompt"]   = _prompt
                    st.session_state["input_mode"]             = "manual"
                    st.session_state["selected_tags_enhanced"] = []
                    try:
                        # BUG FIX: save_tags_state ไม่ใช่ save_settings
                        # base_positive_prompt อยู่ใน TAGS_KEYS ต้องบันทึกลง tags_studio_state.json
                        save_tags_state()
                        save_settings()
                    except Exception as _e:
                        import logging as _logging; _logging.getLogger(__name__).warning(f"[Scripts] save state on inject suppressed: {_e}")
                    # Flag บอก Home.py ว่า prompt มาจาก Script → ข้าม _force_sync
                    st.session_state["_sc_injected"] = True
                    st.success(f"✅ Inject Shot {_si+1} สำเร็จ!")
                    st.switch_page("Home.py")

            with btn_c2:
                if st.button("📋 Copy Prompt", key=f"copy_{_sc['id']}_{_si}", use_container_width=True):
                    st.session_state[f"_copied_{_sc['id']}_{_si}"] = _prompt
                    st.toast(f"✅ Copied Shot {_si+1}!", icon="📋")

            if st.session_state.get(f"_copied_{_sc['id']}_{_si}"):
                st.text_area(
                    "Copied:", value=st.session_state[f"_copied_{_sc['id']}_{_si}"],
                    height=80, key=f"ta_copy_{_sc['id']}_{_si}",
                    label_visibility="collapsed",
                )

    # ── MASTER PROMPT ──────────────────────────────────────────────
    st.markdown('<div style="height:1px;background:rgba(99,130,255,.1);margin:16px 0;"></div>', unsafe_allow_html=True)
    st.markdown(
        '<div style="display:flex;align-items:center;gap:8px;margin-bottom:12px;">'
        '<div style="width:3px;height:14px;background:#a78bfa;border-radius:2px;"></div>'
        '<span style="font-size:.65rem;font-weight:700;letter-spacing:1.5px;color:#a78bfa;">MASTER PROMPT</span>'
        '</div>',
        unsafe_allow_html=True
    )

    if _sc["shots"]:
        _master_prompt = build_image_prompt(_sc, _sc["shots"][0], _q_now, _cam_now, _pf)
        st.markdown(f'<div class="prompt-box">{_master_prompt}</div>', unsafe_allow_html=True)

        ma1, ma2 = st.columns(2)
        with ma1:
            if st.button("🚀 Generate จาก Master Prompt", type="primary",
                         use_container_width=True, key=f"inject_master_{_sc['id']}"):
                st.session_state["base_positive_prompt"]   = _master_prompt
                st.session_state["input_mode"]             = "manual"
                st.session_state["selected_tags_enhanced"] = []
                st.session_state["_sc_resolution"] = _sc.get("resolution", (768, 1344))
                try:
                    save_tags_state()
                    save_settings()
                except Exception as _e:
                    import logging as _logging; _logging.getLogger(__name__).warning(f"[Scripts] save state suppressed: {_e}")
                st.session_state["_sc_injected"] = True
                st.switch_page("Home.py")
        with ma2:
            if st.button("📋 Copy Master", use_container_width=True, key=f"copy_master_{_sc['id']}"):
                st.session_state["_master_copied"] = _master_prompt
                st.toast("✅ Copied master prompt!", icon="📋")

        if st.session_state.get("_master_copied"):
            st.text_area(
                "Master:", value=st.session_state["_master_copied"],
                height=80, key="ta_master", label_visibility="collapsed",
            )

    # ══════════════════════════════════════════════════════════════
    # EDIT MODE
    # ══════════════════════════════════════════════════════════════
    if _edit_mode:
        st.markdown(
            '<div style="background:rgba(251,191,36,.06);border:1px solid rgba(251,191,36,.2);'
            'border-radius:8px;padding:8px 14px;margin-bottom:16px;font-size:.78rem;color:#fbbf24;">'
            '✏️ โหมดแก้ไข — กด <strong>✅ บันทึก</strong> เพื่อยืนยันการเปลี่ยนแปลง'
            '</div>',
            unsafe_allow_html=True
        )

        # ── HEADER FIELDS ─────────────────────────────────────────
        with st.expander("📋 ข้อมูล Script (Header)", expanded=True):
            _e_title = st.text_input("ชื่อ Script", value=_sc.get("title",""), key="ed_title")
            _e_loc   = st.text_input("📍 สถานที่ (loc_name)", value=_sc.get("loc_name",""), key="ed_loc")
            _e_bg    = st.text_area("🖼️ Background Description (loc_bg)", value=_sc.get("loc_bg",""), height=80, key="ed_bg")
            _e_look  = st.text_area("🎥 Video Look / Style", value=_sc.get("look",""), height=80, key="ed_look")
            _e_music = st.text_input("🎵 Background Music", value=_sc.get("music",""), key="ed_music")

            st.markdown("**ตัวละคร**")
            _ch1, _ch2, _ch3 = st.columns(3)
            with _ch1:
                _e_main = st.text_input("MAIN", value=_sc.get("main_ch",""), key="ed_main")
            with _ch2:
                _e_hero = st.text_input("HERO", value=_sc.get("hero",""), key="ed_hero")
            with _ch3:
                _e_villain = st.text_input("VILLAIN", value=_sc.get("villain",""), key="ed_villain")

        # ── SHOT EDITOR ───────────────────────────────────────────
        st.markdown(
            '<div style="display:flex;align-items:center;gap:8px;margin:4px 0 12px;">'
            '<div style="width:3px;height:14px;background:#06b6d4;border-radius:2px;"></div>'
            '<span style="font-size:.65rem;font-weight:700;letter-spacing:1.5px;color:#06b6d4;">SHOTS</span>'
            f'<span style="font-size:.62rem;color:#374151;">{len(_sc["shots"])} shots</span>'
            '</div>',
            unsafe_allow_html=True
        )

        _edited_shots = []
        _del_idx      = None
        _move_up_idx  = None

        for _si, _shot in enumerate(_sc["shots"]):
            with st.expander(f'Shot {_si+1} · {_shot.get("sec","?")}s · {_shot.get("shot","")}', expanded=True):
                _es1, _es2, _es3 = st.columns([2, 2, 1])
                with _es1:
                    _e_sec = st.text_input("⏱️ Timing (sec)", value=_shot.get("sec",""), key=f"ed_sec_{_si}")
                with _es2:
                    _e_shot = st.text_input("🎬 Shot Name", value=_shot.get("shot",""), key=f"ed_shot_{_si}")
                with _es3:
                    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
                    if st.button("🗑️", key=f"ed_del_{_si}", help="ลบ Shot นี้"):
                        _del_idx = _si

                _e_cam = st.text_input("📸 Camera", value=_shot.get("cam",""), key=f"ed_cam_{_si}")
                _e_act = st.text_area("🎭 Action", value=_shot.get("act",""), height=80, key=f"ed_act_{_si}")
                _e_vo  = st.text_area("🗣️ VO / Dialog", value=_shot.get("vo",""), height=60, key=f"ed_vo_{_si}")
                _e_qual = st.text_area("✨ Quality Notes", value=_shot.get("quality",""), height=60, key=f"ed_qual_{_si}")

                if _si > 0:
                    if st.button("⬆️ เลื่อนขึ้น", key=f"ed_up_{_si}", use_container_width=False):
                        _move_up_idx = _si

                _edited_shots.append({
                    "sec": _e_sec, "shot": _e_shot,
                    "cam": _e_cam, "act": _e_act,
                    "vo": _e_vo,   "quality": _e_qual,
                })

        # Delete / move shot
        if _del_idx is not None:
            _edited_shots.pop(_del_idx)

        if _move_up_idx is not None and _move_up_idx > 0:
            _edited_shots.insert(_move_up_idx - 1, _edited_shots.pop(_move_up_idx))

        # Add Shot button
        st.markdown("")
        if st.button("➕ เพิ่ม Shot ใหม่", use_container_width=True, key="ed_add_shot"):
            _edited_shots.append({
                "sec": f"{len(_edited_shots)*1.5:.1f}-{len(_edited_shots)*1.5+1.5:.1f}",
                "shot": "NEW SHOT", "cam": "", "act": "", "vo": "", "quality": "",
            })

        # ── SAVE ──────────────────────────────────────────────────
        st.markdown("")
        if st.button("✅ บันทึกการแก้ไขทั้งหมด", type="primary", use_container_width=True, key="ed_save"):
            # อัปเดต script dict ใน session_state โดยตรง
            for _idx, _s in enumerate(st.session_state["sc_scripts"]):
                if _s["id"] == _sel_id:
                    st.session_state["sc_scripts"][_idx].update({
                        "title":   _e_title,
                        "loc_name": _e_loc,
                        "loc_bg":   _e_bg,
                        "look":     _e_look,
                        "music":    _e_music,
                        "main_ch":  _e_main,
                        "hero":     _e_hero,
                        "villain":  _e_villain,
                        "shots":    _edited_shots,
                    })
                    break
            st.session_state["sc_edit_mode"] = False
            st.toast("✅ บันทึกสำเร็จ!", icon="✅")
            st.rerun()

        st.stop()

    # ══════════════════════════════════════════════════════════════
    # VIEW MODE (ต้นฉบับ)
    # ══════════════════════════════════════════════════════════════

    # ── SCRIPT HEADER ──────────────────────────────────────────────
    st.markdown(
        f'<div style="background:linear-gradient(135deg,rgba(99,130,255,.06) 0%,transparent 100%);'
        f'border:1px solid rgba(99,130,255,.18);border-radius:12px;padding:16px 20px;margin-bottom:18px;">'
        f'<div style="display:flex;flex-wrap:wrap;gap:8px;font-size:.75rem;">'
        f'{"<span style=background:rgba(99,130,255,.1);border:1px solid rgba(99,130,255,.2);color:#818cf8;padding:3px 10px;border-radius:6px;>📍 " + _sc["loc_name"] + "</span>" if _sc["loc_name"] else ""}'
        f'<span style="background:rgba(99,130,255,.08);border:1px solid {_style_color}30;color:{_style_color};padding:3px 10px;border-radius:6px;">🎨 {_sc["style"]}</span>'
        f'<span style="background:#111827;border:1px solid rgba(255,255,255,.07);color:#64748b;padding:3px 10px;border-radius:6px;">🎞️ {len(_sc["shots"])} shots</span>'
        f'{"<span style=background:#111827;border:1px solid rgba(255,255,255,.07);color:#64748b;padding:3px 10px;border-radius:6px;>🎵 " + _sc["music"][:50] + "...</span>" if _sc["music"] else ""}'
        f'</div></div>',
        unsafe_allow_html=True
    )

    # VIDEO LOOK
    if _sc.get("look"):
        with st.expander("🎥 Video Style / Look", expanded=False):
            st.code(_sc["look"], language=None)

    # ── CURRENT MAG SETTINGS ───────────────────────────────────────
    st.markdown(
        '<div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">'
        '<div style="width:3px;height:14px;background:#6382ff;border-radius:2px;"></div>'
        '<span style="font-size:.65rem;font-weight:700;letter-spacing:1.5px;color:#6382ff;">MAG SETTINGS</span>'
        '</div>',
        unsafe_allow_html=True
    )

    _q_label_map = {
        "pony_xl":"🐴 Pony XL","anime":"🎨 Anime","realistic":"📷 Realistic",
        "xl_base":"⚡ SDXL","flux":"⚗️ Flux","pony_nsfw":"🔞 Pony 18+",
        "illustrious":"🌟 Illustrious","nai_v3":"🎀 NAI v3",
        "none":"⬜ ไม่ใช้","custom":"✏️ Custom",
    }
    _cam_label_map = {
        "auto":"🎯 Auto","full_body":"🧍 Full Body","portrait":"🖼️ Portrait",
        "cowboy_shot":"🤠 Cowboy","from_behind":"↩️ Behind",
        "cinematic":"🎬 Cinematic","pov":"👁️ POV",
    }

    sc1, sc2 = st.columns(2)
    with sc1:
        st.markdown(
            f'<div style="background:#111827;border:1px solid rgba(99,130,255,.15);'
            f'border-radius:8px;padding:8px 12px;font-size:.78rem;">'
            f'<div style="color:#475569;font-size:.62rem;margin-bottom:2px;">STYLE</div>'
            f'<div style="font-weight:600;color:#c7d2fe;">{_q_label_map.get(_q_now, _q_now)}</div>'
            f'</div>',
            unsafe_allow_html=True
        )
    with sc2:
        st.markdown(
            f'<div style="background:#111827;border:1px solid rgba(6,182,212,.15);'
            f'border-radius:8px;padding:8px 12px;font-size:.78rem;">'
            f'<div style="color:#475569;font-size:.62rem;margin-bottom:2px;">CAMERA</div>'
            f'<div style="font-weight:600;color:#a5f3fc;">{_cam_label_map.get(_cam_now, _cam_now)}</div>'
            f'</div>',
            unsafe_allow_html=True
        )

    st.caption("💡 เปลี่ยน Style/Camera ได้ที่ [⚙️ Settings](./04_Settings)")
    st.markdown("")

    # ── SHOTS ──────────────────────────────────────────────────────
    st.markdown(
        '<div style="display:flex;align-items:center;gap:8px;margin-bottom:12px;">'
        '<div style="width:3px;height:14px;background:#06b6d4;border-radius:2px;"></div>'
        '<span style="font-size:.65rem;font-weight:700;letter-spacing:1.5px;color:#06b6d4;">SHOTS</span>'
        f'<span style="font-size:.62rem;color:#374151;">{len(_sc["shots"])} shots</span>'
        '</div>',
        unsafe_allow_html=True
    )

    for _si, _shot in enumerate(_sc["shots"]):
        _prompt = build_image_prompt(_sc, _shot, _q_now, _cam_now)

        with st.expander(
            f'Shot {_si+1}  ·  {_shot["sec"]}s  ·  {_shot["shot"]}',
            expanded=_si == 0,
        ):
            # Shot meta
            mc1, mc2 = st.columns(2)
            with mc1:
                st.markdown(f'<div class="field-lbl">📸 Camera</div><div class="field-val">{_shot["cam"]}</div>', unsafe_allow_html=True)
            with mc2:
                if _shot.get("quality"):
                    st.markdown(f'<div class="field-lbl">✨ Quality notes</div><div class="field-val" style="font-family:monospace;font-size:.72rem;color:#06b6d4;">{_shot["quality"][:100]}</div>', unsafe_allow_html=True)

            st.markdown(f'<div class="field-lbl" style="margin-top:8px;">🎭 Action</div><div class="field-val">{_shot["act"]}</div>', unsafe_allow_html=True)

            if _shot.get("vo"):
                st.markdown(f'<div class="field-lbl" style="margin-top:8px;">🗣️ VO / Script</div><div class="vo-block">{_shot["vo"]}</div>', unsafe_allow_html=True)

            # Generated prompt
            st.markdown("")
            st.markdown(
                '<div style="font-size:.6rem;font-weight:700;letter-spacing:1.5px;color:#6382ff;margin-bottom:4px;">IMAGE PROMPT</div>',
                unsafe_allow_html=True
            )
            st.markdown(f'<div class="prompt-box">{_prompt}</div>', unsafe_allow_html=True)

            # Action buttons
            btn_c1, btn_c2, btn_c3 = st.columns([2, 2, 1])
            with btn_c1:
                if st.button(
                    f"🚀 ส่ง Generate — Shot {_si+1}",
                    key=f"inject_{_sc['id']}_{_si}",
                    type="primary", use_container_width=True,
                    help="ใส่ prompt นี้ใน MAG แล้วไปหน้า Generate"
                ):
                    st.session_state["base_positive_prompt"]   = _prompt
                    st.session_state["input_mode"]             = "manual"
                    st.session_state["selected_tags_enhanced"] = []
                    st.session_state["_sc_resolution"] = _sc.get("resolution", (768, 1344))
                    try:
                        save_tags_state()
                        save_settings()
                    except Exception as _e:
                        import logging as _logging; _logging.getLogger(__name__).warning(f"[Scripts] save state on inject suppressed: {_e}")
                    st.session_state["_sc_injected"] = True
                    st.success(f"✅ Inject Shot {_si+1} สำเร็จ! กำลังไปหน้า Generate...")
                    st.switch_page("Home.py")

            with btn_c2:
                if st.button(
                    "📋 Copy Prompt",
                    key=f"copy_{_sc['id']}_{_si}",
                    use_container_width=True,
                ):
                    st.session_state[f"_copied_{_sc['id']}_{_si}"] = _prompt
                    st.toast(f"✅ Copied Shot {_si+1}!", icon="📋")

            if st.session_state.get(f"_copied_{_sc['id']}_{_si}"):
                st.text_area(
                    "Copied:",
                    value=st.session_state[f"_copied_{_sc['id']}_{_si}"],
                    height=80, key=f"ta_copy_{_sc['id']}_{_si}",
                    label_visibility="collapsed",
                )

    # ── INJECT ALL / MASTER ─────────────────────────────────────────
    st.markdown('<div style="height:1px;background:rgba(99,130,255,.1);margin:16px 0;"></div>', unsafe_allow_html=True)
    st.markdown(
        '<div style="display:flex;align-items:center;gap:8px;margin-bottom:12px;">'
        '<div style="width:3px;height:14px;background:#a78bfa;border-radius:2px;"></div>'
        '<span style="font-size:.65rem;font-weight:700;letter-spacing:1.5px;color:#a78bfa;">MASTER PROMPT</span>'
        '</div>',
        unsafe_allow_html=True
    )

    if _sc["shots"]:
        _master_prompt = build_image_prompt(_sc, _sc["shots"][0], _q_now, _cam_now)
        st.markdown(f'<div class="prompt-box">{_master_prompt}</div>', unsafe_allow_html=True)

        ma1, ma2 = st.columns(2)
        with ma1:
            if st.button("🚀 Generate จาก Master Prompt", type="primary",
                         use_container_width=True, key=f"inject_master_{_sc['id']}",
                         help="ใช้ Shot 1 เป็น prompt หลัก"):
                st.session_state["base_positive_prompt"]   = _master_prompt
                st.session_state["input_mode"]             = "manual"
                st.session_state["selected_tags_enhanced"] = []
                st.session_state["_sc_resolution"] = _sc.get("resolution", (768, 1344))
                try:
                    save_tags_state()
                    save_settings()
                except Exception as _e:
                    import logging as _logging; _logging.getLogger(__name__).warning(f"[Scripts] save state suppressed: {_e}")
                st.session_state["_sc_injected"] = True
                st.switch_page("Home.py")
        with ma2:
            if st.button("📋 Copy Master", use_container_width=True, key=f"copy_master_{_sc['id']}"):
                st.session_state["_master_copied"] = _master_prompt
                st.toast("✅ Copied master prompt!", icon="📋")

        if st.session_state.get("_master_copied"):
            st.text_area(
                "Master:", value=st.session_state["_master_copied"],
                height=80, key="ta_master", label_visibility="collapsed",
            )

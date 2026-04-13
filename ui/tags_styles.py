# Tags Studio — CSS injection (redesigned: pub-tab style, orange accent)
import streamlit as st


def inject_tags_studio_css() -> None:
    """Inject Tags Studio CSS — pub-tab style with orange accent."""
    st.markdown("""<style>

/* ═══════════════════════════════════════════════════════════════════
   TAGS STUDIO · Pub-Tab Design System · orange #f97316 accent
   ═══════════════════════════════════════════════════════════════════ */

/* ── BASE ── */
.main .block-container {
  padding-top: .35rem !important;
  padding-bottom: 1.5rem !important;
  max-width: 1020px !important;
}
/* tighten column gaps globally */
.stHorizontalBlock { gap: 4px !important; }
div[data-testid="column"] { padding: 0 2px !important; }

/* ─────────────────────────────────────────────────────────────────
   HEADER — slim bar
   ───────────────────────────────────────────────────────────────── */
.ts-header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 7px 14px 7px;
  background: rgba(6, 9, 18, .9);
  border: 1px solid rgba(255,255,255,.05);
  border-left: 2px solid #f97316;
  border-radius: 6px;
  margin-bottom: 4px;
  position: relative;
}
.ts-logo {
  width: 30px; height: 30px;
  border-radius: 6px;
  background: rgba(249,115,22,.12);
  border: 1px solid rgba(249,115,22,.25);
  display: flex; align-items: center; justify-content: center;
  font-size: 1rem; flex-shrink: 0;
}
.ts-title {
  font-size: .88rem;
  font-weight: 800;
  color: #fff;
  letter-spacing: .01em;
  line-height: 1.15;
}
.ts-subtitle {
  font-size: .6rem;
  color: rgba(255,255,255,.32);
  margin-top: 2px;
  letter-spacing: .02em;
}
.ts-stat {
  margin-left: auto;
  text-align: right;
  font-size: .6rem;
  color: rgba(255,255,255,.3);
}
.ts-stat-num {
  font-size: 1.05rem;
  font-weight: 800;
  color: #fb923c;
  display: block;
  line-height: 1.1;
}

/* ─────────────────────────────────────────────────────────────────
   SELECTED TAGS BAR
   ───────────────────────────────────────────────────────────────── */
.sel-bar {
  display: flex; flex-wrap: wrap; gap: 3px;
  padding: 5px 9px; min-height: 28px;
  align-items: center;
  background: rgba(249,115,22,.03);
  border: 1px solid rgba(249,115,22,.1);
  border-radius: 6px;
  margin: 3px 0;
}
.sel-bar-empty {
  color: rgba(255,255,255,.2);
  font-size: .7rem;
  font-style: italic;
}
.prompt-tag-chip {
  display: inline-flex; align-items: center;
  background: rgba(249,115,22,.1);
  border: 1px solid rgba(249,115,22,.2);
  border-radius: 4px;
  padding: 1px 7px;
  font-size: .65rem;
  color: #fb923c;
  font-weight: 500;
}

/* ─────────────────────────────────────────────────────────────────
   CHAR SETTINGS CARD — compact cs-card system
   ───────────────────────────────────────────────────────────────── */
.cs-card {
  background: rgba(6,9,18,.65);
  border: 1px solid rgba(255,255,255,.05);
  border-top: 2px solid rgba(249,115,22,.22);
  border-radius: 6px 6px 0 0;
  padding: 3px 9px 2px;
  margin: 3px 0 0;
}
.cs-row {
  display: flex; align-items: center; gap: 7px;
  font-size: .48rem; font-weight: 700;
  text-transform: uppercase; letter-spacing: .1em;
  color: rgba(255,255,255,.2);
}
.cs-label { white-space: nowrap; }
.cs-spacer { flex: 1; height: 1px; background: rgba(255,255,255,.04); }
.cs-mode-badge {
  display: inline-flex; align-items: center; gap: 3px;
  padding: 1px 5px; border-radius: 8px;
  border: 1px solid; font-size: .48rem; font-weight: 700;
  text-transform: uppercase; margin-left: 4px; opacity: .8;
}
.cs-mode-box {
  display: flex; flex-direction: column; align-items: center;
  justify-content: center; gap: 1px;
  padding: 3px 5px; border-radius: 6px;
  border: 1px solid; min-height: 40px;
}
.cs-vdiv {
  width: 1px; background: rgba(255,255,255,.05);
  min-height: 36px; margin: 3px auto;
}
.cs-gender-summary {
  font-size: .6rem; text-align: center;
  padding: 2px 4px; margin-top: 2px;
  background: rgba(255,255,255,.02);
  border-radius: 3px; border: 1px solid rgba(255,255,255,.05);
}

/* ── Rating buttons: compact ── */
button[data-testid*="r_sfw"], button[data-testid*="r_ecchi"], button[data-testid*="r_nsfw"] {
  height: 28px !important; min-height: 28px !important;
  font-size: .68rem !important; padding: 0 6px !important;
}

/* ── Gender buttons: compact icon-only ── */
button[data-testid*="g_all"], button[data-testid*="g_female"],
button[data-testid*="g_male"], button[data-testid*="g_futa"] {
  height: 28px !important; min-height: 28px !important;
  font-size: .72rem !important; padding: 0 4px !important;
}

/* ── Char tab buttons: slim ── */
button[data-testid*="ch_tab"], button[data-testid*="ch_add"], button[data-testid*="ch_del"] {
  height: 24px !important; min-height: 24px !important;
  font-size: .63rem !important; padding: 0 6px !important;
  border-radius: 5px !important;
}

/* ── Rating active colors ── */
button[data-testid*="r_sfw"][kind="primary"]   { background: rgba(34,197,94,.14)  !important; border-color: rgba(34,197,94,.4)   !important; color: #4ade80 !important; box-shadow:none!important; }
button[data-testid*="r_ecchi"][kind="primary"] { background: rgba(251,191,36,.11) !important; border-color: rgba(251,191,36,.38) !important; color: #fcd34d !important; box-shadow:none!important; }
button[data-testid*="r_nsfw"][kind="primary"]  { background: rgba(239,68,68,.12)  !important; border-color: rgba(239,68,68,.38)  !important; color: #fca5a5 !important; box-shadow:none!important; }

/* ── Gender active colors ── */
button[data-testid*="g_female"][kind="primary"] { background: rgba(244,114,182,.12)!important; border-color: rgba(244,114,182,.42)!important; color:#f9a8d4!important; box-shadow:none!important; }
button[data-testid*="g_male"][kind="primary"]   { background: rgba(56,189,248,.12) !important; border-color: rgba(56,189,248,.42) !important; color:#7dd3fc!important; box-shadow:none!important; }
button[data-testid*="g_futa"][kind="primary"]   { background: rgba(167,139,250,.12)!important; border-color: rgba(167,139,250,.42)!important; color:#c4b5fd!important; box-shadow:none!important; }

/* ── Popover (Preset / ล้าง / Quick settings) ── */
div[data-testid="stPopover"] > div > button {
  border-radius: 6px !important;
  font-size: .67rem !important;
  height: 26px !important; min-height: 26px !important;
  padding: 0 10px !important;
  border: 1px solid rgba(255,255,255,.09) !important;
  background: rgba(255,255,255,.04) !important;
  color: rgba(255,255,255,.6) !important;
  font-weight: 600 !important;
  box-shadow: none !important;
}

/* ─────────────────────────────────────────────────────────────────
   DIVIDER — orange fade
   ───────────────────────────────────────────────────────────────── */
.ts-divider {
  height: 1px;
  margin: 7px 0;
  background: linear-gradient(90deg,
    rgba(249,115,22,.6) 0%,
    rgba(249,115,22,.12) 35%,
    transparent 100%
  );
}

/* ─────────────────────────────────────────────────────────────────
   ST.TABS — pub underline style (matches screenshot exactly)
   ───────────────────────────────────────────────────────────────── */
div[data-testid="stTabs"] [role="tablist"] {
  border-bottom: 1px solid rgba(255,255,255,.07) !important;
  gap: 0 !important;
  background: rgba(6,9,18,.6) !important;
}
div[data-testid="stTabs"] button[role="tab"] {
  font-size: .82rem !important;
  font-weight: 600 !important;
  padding: 8px 18px 7px !important;
  color: rgba(255,255,255,.4) !important;
  border-radius: 0 !important;
  border: none !important;
  border-bottom: 2px solid transparent !important;
  background: transparent !important;
  box-shadow: none !important;
  letter-spacing: .01em !important;
  transition: color .15s, border-color .15s !important;
}
div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
  color: #fff !important;
  border-bottom: 2px solid #f97316 !important;
  background: rgba(249,115,22,.06) !important;
  font-weight: 700 !important;
}
div[data-testid="stTabs"] button[role="tab"]:hover {
  color: rgba(255,255,255,.8) !important;
  border-bottom-color: rgba(249,115,22,.35) !important;
}

/* ─────────────────────────────────────────────────────────────────
   EXPANDER — tight, clean collapsible
   ───────────────────────────────────────────────────────────────── */
details[data-testid="stExpander"] {
  border: 1px solid rgba(255,255,255,.06) !important;
  border-radius: 6px !important;
  background: rgba(6,9,18,.55) !important;
  margin-bottom: 4px !important;
  overflow: hidden !important;
}
details[data-testid="stExpander"] summary {
  padding: 7px 12px !important;
  background: transparent !important;
  border-radius: 6px !important;
  border-left: 2px solid rgba(249,115,22,.2) !important;
  transition: background .12s !important;
  cursor: pointer !important;
}
details[data-testid="stExpander"]:not([open]) summary:hover {
  background: rgba(255,255,255,.03) !important;
  border-left-color: rgba(249,115,22,.45) !important;
}
details[data-testid="stExpander"][open] summary {
  border-bottom: 1px solid rgba(255,255,255,.05) !important;
  border-radius: 6px 6px 0 0 !important;
  border-left: 2px solid #f97316 !important;
  background: rgba(249,115,22,.05) !important;
}
details[data-testid="stExpander"] summary p {
  font-size: .79rem !important;
  font-weight: 600 !important;
  color: rgba(255,255,255,.75) !important;
  letter-spacing: .01em !important;
}
details[data-testid="stExpander"][open] summary p {
  color: #fb923c !important;
}

/* ─────────────────────────────────────────────────────────────────
   LV1 — DOMAIN NAV: thick underline tab bar (strongest hierarchy)
   ───────────────────────────────────────────────────────────────── */
.domain-nav-zone + div .stHorizontalBlock > div > div[data-testid="stButton"] > button {
  border-radius: 0 !important;
  font-size: .78rem !important;
  font-weight: 700 !important;
  padding: 9px 6px 8px !important;
  border: none !important;
  border-bottom: 3px solid transparent !important;
  background: transparent !important;
  color: rgba(255,255,255,.38) !important;
  box-shadow: none !important;
  transition: color .12s, border-color .12s !important;
  white-space: nowrap !important;
  letter-spacing: .01em !important;
}
.domain-nav-zone + div .stHorizontalBlock > div > div[data-testid="stButton"] > button[kind="primary"] {
  color: #fff !important;
  border-bottom: 3px solid var(--ts-accent, #f97316) !important;
  background: rgba(249,115,22,.05) !important;
}
.domain-nav-zone + div .stHorizontalBlock > div > div[data-testid="stButton"] > button:hover {
  color: rgba(255,255,255,.75) !important;
  border-bottom-color: rgba(249,115,22,.35) !important;
}
.domain-nav-zone + div .stHorizontalBlock { gap: 0 !important; }

/* ─────────────────────────────────────────────────────────────────
   LV2 — CATEGORY PILLS: rounded badge (medium hierarchy)
   ───────────────────────────────────────────────────────────────── */
.cat-picker-zone + div .stHorizontalBlock > div > div[data-testid="stButton"] > button {
  border-radius: 5px !important;
  font-size: .68rem !important;
  font-weight: 600 !important;
  padding: 3px 11px !important;
  height: 26px !important;
  min-height: 26px !important;
  border: 1px solid rgba(255,255,255,.07) !important;
  background: rgba(255,255,255,.025) !important;
  color: rgba(255,255,255,.38) !important;
  box-shadow: none !important;
  transition: all .1s !important;
}
.cat-picker-zone + div .stHorizontalBlock > div > div[data-testid="stButton"] > button[kind="primary"] {
  background: rgba(249,115,22,.14) !important;
  border: 1px solid rgba(249,115,22,.38) !important;
  color: #fb923c !important;
  font-weight: 700 !important;
}
.cat-picker-zone + div .stHorizontalBlock > div > div[data-testid="stButton"] > button:hover {
  border-color: rgba(249,115,22,.22) !important;
  color: rgba(255,255,255,.62) !important;
  background: rgba(249,115,22,.05) !important;
}

/* ─────────────────────────────────────────────────────────────────
   LV3 — SUBCATEGORY TAB BAR: underline style (weaker than domain)
   ───────────────────────────────────────────────────────────────── */
.subcat-tabbar-zone + div .stHorizontalBlock > div > div[data-testid="stButton"] > button {
  border-radius: 0 !important;
  font-size: .7rem !important;
  font-weight: 600 !important;
  padding: 6px 8px 5px !important;
  border: none !important;
  border-bottom: 2px solid transparent !important;
  background: transparent !important;
  color: rgba(255,255,255,.35) !important;
  box-shadow: none !important;
  transition: color .1s, border-color .1s !important;
  white-space: nowrap !important;
}
.subcat-tabbar-zone + div .stHorizontalBlock > div > div[data-testid="stButton"] > button[kind="primary"] {
  color: #7dd3fc !important;
  border-bottom: 2px solid #38bdf8 !important;
  background: rgba(56,189,248,.06) !important;
}
.subcat-tabbar-zone + div .stHorizontalBlock > div > div[data-testid="stButton"] > button[kind="primary"][data-selected-has-badge] {
  color: #fb923c !important;
  border-bottom-color: #f97316 !important;
}
.subcat-tabbar-zone + div .stHorizontalBlock > div > div[data-testid="stButton"] > button:hover {
  color: rgba(255,255,255,.65) !important;
  border-bottom-color: rgba(56,189,248,.3) !important;
}
.subcat-tabbar-zone + div .stHorizontalBlock { gap: 0 !important; }
/* second row if subcats overflow */
.subcat-tabbar-zone ~ div + div .stHorizontalBlock > div > div[data-testid="stButton"] > button {
  border-radius: 0 !important;
  font-size: .7rem !important; font-weight: 600 !important;
  padding: 6px 8px 5px !important;
  border: none !important;
  border-bottom: 2px solid transparent !important;
  background: transparent !important;
  color: rgba(255,255,255,.35) !important;
  box-shadow: none !important;
  white-space: nowrap !important;
}
.subcat-tabbar-zone ~ div + div .stHorizontalBlock > div > div[data-testid="stButton"] > button[kind="primary"] {
  color: #7dd3fc !important;
  border-bottom: 2px solid #38bdf8 !important;
  background: rgba(56,189,248,.06) !important;
}
/* separator line under entire subcat bar */
.subcat-tabbar-zone {
  border-bottom: 1px solid rgba(56,189,248,.12);
  margin-bottom: 2px;
}

/* ─────────────────────────────────────────────────────────────────
   LV4 — TAG CHIPS: compact rounded-rect (weakest hierarchy)
   ───────────────────────────────────────────────────────────────── */
.element-container:has(.lv4-tags-area) ~ .element-container button,
.element-container:has(.lv4-tags-area) ~ .element-container ~ .element-container button {
  border-radius: 5px !important;
  font-size: .67rem !important;
  height: 24px !important;
  min-height: 24px !important;
  padding: 0 9px !important;
  border: 1px solid rgba(255,255,255,.07) !important;
  background: rgba(255,255,255,.03) !important;
  color: rgba(255,255,255,.48) !important;
  font-weight: 500 !important;
  box-shadow: none !important;
  transition: background .08s, border-color .08s, color .08s !important;
  white-space: nowrap !important;
  letter-spacing: 0 !important;
}
.element-container:has(.lv4-tags-area) ~ .element-container button:hover,
.element-container:has(.lv4-tags-area) ~ .element-container ~ .element-container button:hover {
  border-color: rgba(249,115,22,.3) !important;
  color: rgba(255,255,255,.85) !important;
  background: rgba(249,115,22,.07) !important;
}
.element-container:has(.lv4-tags-area) ~ .element-container button[kind="primary"],
.element-container:has(.lv4-tags-area) ~ .element-container ~ .element-container button[kind="primary"] {
  background: rgba(249,115,22,.2) !important;
  border: 1px solid rgba(249,115,22,.55) !important;
  color: #fed7aa !important;
  font-weight: 700 !important;
  box-shadow: inset 0 0 0 1px rgba(249,115,22,.1) !important;
}

/* ─────────────────────────────────────────────────────────────────
   HIERARCHY SEPARATORS — บอก user ว่ากำลังอยู่ชั้นไหน
   ───────────────────────────────────────────────────────────────── */
/* LV1 → LV2: underline domain zone */
.domain-nav-zone {
  border-bottom: 1px solid rgba(249,115,22,.15);
  margin-bottom: 0;
}
/* LV2 → LV3: thin divider under category pills */
.cat-picker-zone + div {
  padding-bottom: 2px;
  border-bottom: 1px solid rgba(255,255,255,.04);
  margin-bottom: 2px;
}
/* LV3: tab bar separator bottom */
.subcat-tabbar-zone {
  border-bottom: 1px solid rgba(56,189,248,.1);
  margin-bottom: 2px;
}

/* ─────────────────────────────────────────────────────────────────
   GENERAL BUTTON BASELINE — ย่อ default ทั้งหน้า
   ───────────────────────────────────────────────────────────────── */
div[data-testid="stButton"] > button {
  border-radius: 5px !important;
  font-size: .71rem !important;
  height: 28px !important;
  min-height: 28px !important;
  padding: 0 10px !important;
  box-shadow: none !important;
  transition: all .1s !important;
}
div[data-testid="stButton"] > button[kind="primary"] {
  background: rgba(249,115,22,.85) !important;
  border: 1px solid rgba(249,115,22,.6) !important;
  color: #fff !important;
  font-weight: 700 !important;
}
div[data-testid="stButton"] > button[kind="primary"]:hover {
  background: rgba(249,115,22,1) !important;
  box-shadow: 0 2px 8px rgba(249,115,22,.25) !important;
}

/* ─────────────────────────────────────────────────────────────────
   SECTION HEADER PILL — for _sec_header() calls in archetype tab
   ───────────────────────────────────────────────────────────────── */
.sec-pill {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 5px 14px 5px 10px;
  border-radius: 0 20px 20px 0;
  font-size: .72rem; font-weight: 700;
  letter-spacing: .03em; text-transform: uppercase;
  border-left: 3px solid #f97316;
  background: rgba(249,115,22,.08);
  color: #fb923c; margin: 8px 0 6px;
  user-select: none;
}
.sec-pill.blue   { border-left-color:#38bdf8; background:rgba(56,189,248,.07); color:#7dd3fc; }
.sec-pill.green  { border-left-color:#4ade80; background:rgba(74,222,128,.07); color:#86efac; }
.sec-pill.amber  { border-left-color:#fbbf24; background:rgba(251,191,36,.07); color:#fcd34d; }
.sec-pill.violet { border-left-color:#a78bfa; background:rgba(167,139,250,.07); color:#c4b5fd; }
.sec-pill.pink   { border-left-color:#f472b6; background:rgba(244,114,182,.07); color:#f9a8d4; }
.sec-pill.red    { border-left-color:#f87171; background:rgba(248,113,113,.07); color:#fca5a5; }

/* ─────────────────────────────────────────────────────────────────
   NAV BREADCRUMB
   ───────────────────────────────────────────────────────────────── */
.nav-breadcrumb {
  display: flex; align-items: center; gap: 6px;
  padding: 5px 11px 4px;
  background: rgba(6,9,18,.8);
  border: 1px solid rgba(255,255,255,.07);
  border-radius: 7px 7px 0 0; border-bottom: none;
  font-size: .7rem; font-weight: 600;
}
.bc-domain {
  color: #fff; font-weight: 700;
  background: rgba(249,115,22,.15);
  border: 1px solid rgba(249,115,22,.3);
  border-radius: 5px; padding: 2px 8px; font-size: .68rem;
}
.bc-cat {
  color: rgba(255,255,255,.75); font-weight: 600;
  background: rgba(56,189,248,.1);
  border: 1px solid rgba(56,189,248,.22);
  border-radius: 5px; padding: 2px 8px; font-size: .68rem;
}
.bc-sep  { color: rgba(255,255,255,.2); font-size: .75rem; }
.bc-sub {
  color: #fcd34d;
  background: rgba(251,191,36,.1);
  border: 1px solid rgba(251,191,36,.22);
  border-radius: 5px; padding: 2px 8px; font-size: .68rem;
}
.domain-nav-zone + div .stHorizontalBlock { gap: 0 !important; }

/* ─────────────────────────────────────────────────────────────────
   FILTER LABELS (legacy compat)
   ───────────────────────────────────────────────────────────────── */
.filter-section-label, .ts-label {
  display: inline-flex; align-items: center; gap: 3px;
  font-size: .5rem; font-weight: 800; text-transform: uppercase;
  letter-spacing: .14em;
  padding: 1px 7px 1px 5px;
  background: rgba(6,9,18,.8); border: 1px solid rgba(255,255,255,.08);
  border-left: 2px solid rgba(255,255,255,.2);
  border-radius: 0 3px 3px 0;
  user-select: none; pointer-events: none;
  margin-bottom: 3px; width: fit-content;
  color: rgba(255,255,255,.4);
}

/* ─────────────────────────────────────────────────────────────────
   TOGGLE / TEXT INPUT
   ───────────────────────────────────────────────────────────────── */
div[data-testid="stToggle"] label { font-size: .7rem !important; color: rgba(255,255,255,.6) !important; }
div[data-testid="stTextInput"] input,
div[data-testid="stTextArea"] textarea {
  background: rgba(6,9,18,.9) !important;
  border-color: rgba(255,255,255,.1) !important;
  border-radius: 7px !important;
  color: #fff !important;
  font-size: .82rem !important;
}
div[data-testid="stTextInput"] input:focus,
div[data-testid="stTextArea"] textarea:focus {
  border-color: rgba(249,115,22,.5) !important;
  box-shadow: 0 0 0 2px rgba(249,115,22,.12) !important;
}

/* ─────────────────────────────────────────────────────────────────
   SCROLLBAR
   ───────────────────────────────────────────────────────────────── */
::-webkit-scrollbar { width: 4px; height: 4px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(249,115,22,.25); border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: rgba(249,115,22,.5); }

/* ─────────────────────────────────────────────────────────────────
   MISC BADGES
   ───────────────────────────────────────────────────────────────── */
.badge-sfw   { color:#4ade80; background:rgba(34,197,94,.1);  border:1px solid rgba(34,197,94,.25);  border-radius:20px; padding:1px 8px; font-size:.62rem; font-weight:700; }
.badge-ecchi { color:#fcd34d; background:rgba(251,191,36,.1); border:1px solid rgba(251,191,36,.25); border-radius:20px; padding:1px 8px; font-size:.62rem; font-weight:700; }
.badge-nsfw  { color:#fca5a5; background:rgba(239,68,68,.1);  border:1px solid rgba(239,68,68,.25);  border-radius:20px; padding:1px 8px; font-size:.62rem; font-weight:700; }

/* tag-area / fav-col — compact layout */
.tag-area { display:block; }
.tag-wrap { margin-bottom:2px; }

/* ☆ button */
.tag-wrap + div button,
div:has(> .tag-wrap) ~ div button[kind="secondary"][data-testid="stBaseButton-secondary"] {
  opacity: 0.2 !important;
  font-size: .52rem !important;
  padding: 0 2px !important;
  transition: opacity .12s !important;
}
.tag-wrap + div button:hover { opacity: 1 !important; }

/* Show More / ย่อลง button */
div[data-testid="stBaseButton-secondary"]:has(button[class*="more_"]),
.show-more-btn button {
  background: rgba(255,255,255,.02) !important;
  border: 1px dashed rgba(255,255,255,.1) !important;
  color: rgba(255,255,255,.3) !important;
  font-size: .6rem !important;
  height: 20px !important;
  border-radius: 4px !important;
  margin-top: 2px !important;
}

/* hide stray empty blocks */
.stVerticalBlock:empty { display: none !important; }

</style>""", unsafe_allow_html=True)
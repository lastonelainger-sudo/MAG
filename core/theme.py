# 📂 core/theme.py | v5.0 | MERGED: theme_manager + ui_styles
"""
Unified Theme Management System

Merged from:
- theme_manager.py (theme logic & configuration)
- ui_styles.py (CSS injection & styling)

This eliminates circular dependencies and centralizes all theme-related code.
"""

import json
import streamlit as st
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from dataclasses import dataclass, asdict
from .paths import get_theme_config_file
from .logger import logger


# ============================================================================
# THEME DATA STRUCTURES
# ============================================================================

@dataclass
class ThemeColors:
    """Color scheme for a theme"""
    bg_primary: str = "#0f0f23"
    bg_secondary: str = "#1a1a2e"
    bg_card: str = "#16213e"
    text_primary: str = "#ffffff"
    text_secondary: str = "#cbd5e1"
    text_muted: str = "#94a3b8"
    accent_primary: str = "#667eea"
    accent_secondary: str = "#f093fb"
    accent_gradient_start: str = "#667eea"
    accent_gradient_end: str = "#f093fb"
    border_color: str = "#334155"
    border_hover: str = "#667eea"
    success: str = "#10b981"
    warning: str = "#f59e0b"
    error: str = "#ef4444"
    info: str = "#38bdf8"
    
    def to_dict(self) -> Dict[str, str]:
        """Convert colors to dictionary"""
        return asdict(self)


@dataclass
class Theme:
    def __init__(self, name: str, display_name: str, colors: ThemeColors, is_dark: bool = True, description: str = ""):
        self.name = name
        self.display_name = display_name
        self.colors = colors
        self.is_dark = is_dark
        self.description = description
    
    def get_css(self) -> str:
        """
        Generate CSS with high specificity to override fallback values
        Uses :root:root for double specificity
        """
        # Use :root:root for higher specificity (0,0,2,0) vs :root (0,0,1,0)
        css = ":root:root {\n"
        for key, value in self.colors.to_dict().items():
            css_var_name = key.replace('_', '-')
            css += f"    --{css_var_name}: {value} !important;\n"
        css += "}\n"
        return css
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'name': self.name,
            'display_name': self.display_name,
            'colors': self.colors.to_dict(),
            'is_dark': self.is_dark,
            'description': self.description
        }


# ============================================================================
# THEME MANAGER CLASS
# ============================================================================

class ThemeManager:
    """
    Theme management system
    Handles theme switching, persistence, and CSS generation
    """
    
    def __init__(self):
        """Initialize theme manager with default themes"""
        self.themes: Dict[str, Theme] = {}
        self.current_theme_name: str = "dark_studio"
        self._initialize_default_themes()
        self._load_saved_theme()
    
    def _initialize_default_themes(self):
        """Initialize default theme collection"""
        
        # Dark Studio (Default)
        dark_studio_colors = ThemeColors(
            bg_primary="#0f0f23",
            bg_secondary="#1a1a2e",
            bg_card="#16213e",
            text_primary="#ffffff",
            text_secondary="#cbd5e1",
            text_muted="#94a3b8",
            accent_primary="#667eea",
            accent_secondary="#f093fb",
            accent_gradient_start="#667eea",
            accent_gradient_end="#f093fb",
            border_color="#334155",
            border_hover="#667eea",
            success="#10b981",
            warning="#f59e0b",
            error="#ef4444",
            info="#38bdf8"
        )
        
        self.themes["dark_studio"] = Theme(
            name="dark_studio",
            display_name="🌌 Dark Studio",
            colors=dark_studio_colors,
            is_dark=True,
            description="ธีมมืดมาตรฐานพร้อมสีม่วงน้ำเงิน"
        )
        
        # Cyber Purple
        cyber_purple_colors = ThemeColors(
            bg_primary="#0a0a15",
            bg_secondary="#1a0a2e",
            bg_card="#2d1b4e",
            text_primary="#ffffff",
            text_secondary="#e0d4ff",
            text_muted="#b8a7d9",
            accent_primary="#a855f7",
            accent_secondary="#ec4899",
            accent_gradient_start="#a855f7",
            accent_gradient_end="#ec4899",
            border_color="#4c1d95",
            border_hover="#a855f7",
            success="#10b981",
            warning="#f59e0b",
            error="#ef4444",
            info="#8b5cf6"
        )
        
        self.themes["cyber_purple"] = Theme(
            name="cyber_purple",
            display_name="💜 Cyber Purple",
            colors=cyber_purple_colors,
            is_dark=True,
            description="ธีมสไตล์ไซเบอร์พังก์สีม่วง"
        )
        
        # Ocean Blue
        ocean_blue_colors = ThemeColors(
            bg_primary="#0c1525",
            bg_secondary="#0f1e33",
            bg_card="#1a2942",
            text_primary="#ffffff",
            text_secondary="#cbd5e1",
            text_muted="#94a3b8",
            accent_primary="#06b6d4",
            accent_secondary="#3b82f6",
            accent_gradient_start="#06b6d4",
            accent_gradient_end="#3b82f6",
            border_color="#1e3a5f",
            border_hover="#06b6d4",
            success="#10b981",
            warning="#f59e0b",
            error="#ef4444",
            info="#0ea5e9"
        )
        
        self.themes["ocean_blue"] = Theme(
            name="ocean_blue",
            display_name="🌊 Ocean Blue",
            colors=ocean_blue_colors,
            is_dark=True,
            description="ธีมสีฟ้าทะเลลึก"
        )
    
    def _load_saved_theme(self):
        """Load saved theme from session state"""
        if "current_theme" in st.session_state:
            saved_theme = st.session_state.current_theme
            if saved_theme in self.themes:
                self.current_theme_name = saved_theme
    
    def _save_theme(self):
        """Save current theme to session state with reload trigger"""
        st.session_state.current_theme = self.current_theme_name
        # Add reload trigger to force CSS refresh
        import time
        st.session_state.theme_reload_trigger = time.time()
    
    def get_current_theme(self) -> Theme:
        """Get current active theme"""
        return self.themes.get(self.current_theme_name, self.themes["dark_studio"])
    
    def set_current_theme(self, theme_name: str) -> bool:
        """
        Set current theme
        Returns True if successful
        """
        if theme_name not in self.themes:
            logger.error(f"Theme '{theme_name}' not found")
            return False
        
        self.current_theme_name = theme_name
        self._save_theme()
        logger.info(f"Theme changed to: {theme_name}")
        return True
    
    def get_theme(self, theme_name: str) -> Optional[Theme]:
        """Get theme by name"""
        return self.themes.get(theme_name)
    
    def list_themes(self) -> List[str]:
        """List all available theme names"""
        return list(self.themes.keys())
    
    def get_css_for_current_theme(self) -> str:
        """Generate CSS for current theme"""
        current_theme = self.get_current_theme()
        return current_theme.get_css()
    
    def add_theme(self, theme: Theme) -> bool:
        """
        Add a custom theme
        Returns True if successful
        """
        if theme.name in self.themes:
            logger.warning(f"Theme '{theme.name}' already exists, overwriting")
        
        self.themes[theme.name] = theme
        logger.info(f"Theme '{theme.name}' added successfully")
        return True


def get_main_styles(use_theme: bool = True) -> str:
    """Get main CSS with optional theme variables"""
    return _get_main_css()


def _get_main_css() -> str:
    """CSS v2.0 — สีสดใส, ตัวหนังสือแนวนอน, ตรงธีม"""
    return """
    <style>
    /* =========================================
       🚫 HIDDEN ELEMENTS
       ========================================= */
    .stAppDeployButton { display: none !important; }
    footer { display: none !important; }
    header[data-testid="stHeader"] { display: none !important; }

    /* =========================================
       🚫 ซ่อน Streamlit built-in nav ทุก element
       (แก้ปัญหา Material Icons ligature text ซ้อน)
       ========================================= */
    [data-testid="stSidebarNav"]     { display: none !important; }
    section[data-testid="stSidebarNav"] { display: none !important; }
    [data-testid="stDecoration"]     { display: none !important; }
    [data-testid="stHeader"]         { display: none !important; }
    [data-testid="stToolbar"]        { display: none !important; }
    [data-testid="stPageNavLink"]    { display: none !important; }
    [data-testid="stAppViewBlockContainer"] > div:first-child [data-testid="stVerticalBlock"]:first-child > [data-testid="stPageLink"] { display: none !important; }

    /* บัง ligature text ทั่วทั้ง app ไม่ใช่แค่ sidebar */
    /* ❌ ห้ามใช้ * { font-variant-ligatures: none } — ทำลาย rendering ภาษาไทย
       เจาะจงไปที่ nav/button text เท่านั้นแทน */
    [data-testid="stSidebarNav"] *,
    [data-testid="stPageNavLink"] *,
    [data-testid="stPageLink"] * {
        font-variant-ligatures: none !important;
        font-feature-settings: "liga" 0, "clig" 0 !important;
    }
    .material-icons, .material-symbols-rounded, .material-symbols-outlined,
    [class*="material-symbol"], [class*="material-icon"] {
        font-variant-ligatures: normal !important;
        font-feature-settings: "liga" 1 !important;
    }
    /* แก้ expander icon ที่ Streamlit ใช้ Material Symbols */
    [data-testid="stExpanderToggleIcon"],
    [data-testid="stExpanderToggleIcon"] *,
    button[kind="header"] svg,
    .streamlit-expanderHeader [data-testid="stExpanderToggleIcon"] {
        font-variant-ligatures: normal !important;
        font-feature-settings: "liga" 1 !important;
    }
    /* Streamlit built-in navigation icons */
    [data-testid="stSidebarNav"] *,
    [data-testid="stPageNavLink"] * {
        font-variant-ligatures: none !important;
        font-feature-settings: "liga" 0 !important;
    }

    /* =========================================
       🌟 STREAMLIT CONFIG OVERRIDES
       NOTE: ค่าเหล่านี้เป็น fallback เท่านั้น
       ธีมจริงจะ inject ทีหลังและ override ทั้งหมด
       ========================================= */
    :root {
        --bg-primary:   #0f0f23;
        --bg-secondary: #1a1a2e;
        --bg-card:      #16213e;
        --text-primary: #ffffff;
        --text-secondary: #cbd5e1;
        --text-muted:   #94a3b8;
        --accent-primary: #667eea;
        --accent-secondary: #f093fb;
        --accent-gradient-start: #667eea;
        --accent-gradient-end: #f093fb;
        --border-color: #334155;
        --border-hover: #667eea;
        --success: #10b981;
        --warning: #f59e0b;
        --error: #ef4444;
        --info: #38bdf8;
    }

    /* =========================================
       🎨 APP BACKGROUND — สว่างและมีชีวิตชีวา
       ========================================= */
    .stApp {
        background-color: var(--bg-primary, #0f0f23) !important;
        background-image:
            radial-gradient(ellipse at 15% 20%, rgba(102,126,234,0.12) 0, transparent 55%),
            radial-gradient(ellipse at 85% 75%, rgba(240,147,251,0.10) 0, transparent 55%),
            radial-gradient(ellipse at 50% 50%, rgba(56,189,248,0.05) 0, transparent 70%);
        color: var(--text-primary, #ffffff) !important;
    }

    /* =========================================
       🗂️ SIDEBAR — เข้มแต่อ่านง่าย
       ========================================= */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, var(--bg-secondary, #1a1a2e) 0%, rgba(15,15,35,0.98) 100%) !important;
        border-right: 1px solid var(--border-color, #334155) !important;
    }
    [data-testid="stSidebar"] .stMarkdown p,
    [data-testid="stSidebar"] label {
        color: var(--text-secondary, #cbd5e1) !important;
    }

    /* =========================================
       📦 CONTAINERS & CARDS
       ========================================= */
    [data-testid="stVerticalBlock"] > div[data-testid="element-container"] > div[style*="border"] {
        background: var(--bg-card, #16213e) !important;
        border-color: var(--border-color, #334155) !important;
    }
    .stContainer, .block-container {
        background: transparent;
    }

    /* =========================================
       🗂️ TABS — สีสด อ่านง่าย
       ========================================= */
    .stTabs [data-baseweb="tab-list"] {
        gap: 4px;
        background: rgba(255,255,255,0.03) !important;
        border-bottom: 1px solid var(--border-color, #334155);
        border-radius: 10px 10px 0 0;
        padding: 4px 4px 0;
    }
    .stTabs [data-baseweb="tab"] {
        background: transparent !important;
        color: var(--text-muted, #94a3b8) !important;
        font-weight: 600;
        font-size: 0.88rem;
        border-radius: 6px 6px 0 0;
        padding: 6px 16px;
        white-space: nowrap !important;   /* ✅ ป้องกันตัวหนังสือแนวตั้ง */
        overflow: hidden;
        text-overflow: ellipsis;
        min-width: 60px;
        transition: all 0.2s;
    }
    .stTabs [data-baseweb="tab"]:hover {
        color: var(--text-primary, #fff) !important;
        background: rgba(102,126,234,0.08) !important;
    }
    .stTabs [aria-selected="true"] {
        background: rgba(102,126,234,0.15) !important;
        color: var(--accent-primary, #667eea) !important;
        border-bottom: 3px solid var(--accent-primary, #667eea) !important;
    }

    /* =========================================
       🔘 BUTTONS — สดใส กด responsive
       ========================================= */
    /* ✅ ป้องกันตัวหนังสือแนวตั้ง */
    .stButton button,
    [data-testid="stButton"] button {
        white-space: nowrap !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
        min-height: 38px !important;
        line-height: 1.3 !important;
        padding: 6px 10px !important;
        border-radius: 8px !important;
        font-size: 0.85rem !important;
        font-weight: 600 !important;
        transition: all 0.15s ease !important;
    }
    
    /* Primary button */
    .stButton button[kind="primary"],
    [data-testid="stButton"] button[kind="primary"] {
        background: linear-gradient(135deg,
            var(--accent-gradient-start, #667eea) 0%,
            var(--accent-gradient-end, #764ba2) 100%) !important;
        color: #fff !important;
        border: none !important;
        box-shadow: 0 4px 14px rgba(102,126,234,0.35) !important;
    }
    .stButton button[kind="primary"]:hover {
        box-shadow: 0 6px 20px rgba(102,126,234,0.55) !important;
        transform: translateY(-1px) !important;
        filter: brightness(1.1);
    }
    
    /* Secondary button */
    .stButton button[kind="secondary"],
    [data-testid="stButton"] button[kind="secondary"] {
        background: rgba(51,65,85,0.6) !important;
        color: var(--text-secondary, #cbd5e1) !important;
        border: 1px solid var(--border-color, #334155) !important;
    }
    .stButton button[kind="secondary"]:hover {
        background: rgba(102,126,234,0.15) !important;
        border-color: var(--accent-primary, #667eea) !important;
        color: var(--accent-primary, #667eea) !important;
    }

    /* =========================================
       📝 INPUTS — สว่างและอ่านง่าย
       ========================================= */
    .stTextInput input,
    .stTextArea textarea,
    .stSelectbox div[data-baseweb="select"],
    .stNumberInput input {
        background: rgba(30,41,59,0.8) !important;
        color: var(--text-primary, #fff) !important;
        border: 1px solid var(--border-color, #334155) !important;
        border-radius: 8px !important;
        font-size: 0.9rem !important;
    }
    .stTextInput input:focus,
    .stTextArea textarea:focus,
    .stNumberInput input:focus {
        border-color: var(--accent-primary, #667eea) !important;
        box-shadow: 0 0 0 3px rgba(102,126,234,0.2) !important;
        outline: none;
    }
    .stSelectbox [role="listbox"] {
        background: var(--bg-secondary, #1a1a2e) !important;
        border: 1px solid var(--border-color, #334155) !important;
    }
    .stSelectbox [role="option"] {
        color: var(--text-primary, #fff) !important;
        font-size: 0.9rem;
    }
    .stSelectbox [role="option"]:hover {
        background: rgba(102,126,234,0.15) !important;
    }

    /* =========================================
       📑 EXPANDER — ชัดเจน ไม่มืดจนเกิน
       ========================================= */
    .streamlit-expanderHeader {
        background: rgba(30,41,59,0.7) !important;
        color: var(--text-primary, #fff) !important;
        border-radius: 10px !important;
        border: 1px solid var(--border-color, #334155) !important;
        font-weight: 600;
    }
    .streamlit-expanderHeader:hover {
        background: rgba(102,126,234,0.12) !important;
        border-color: var(--border-hover, #667eea) !important;
    }
    .streamlit-expanderContent {
        background: rgba(15,15,35,0.7) !important;
        border: 1px solid var(--border-color, #334155) !important;
        border-top: none !important;
        border-radius: 0 0 10px 10px !important;
    }

    /* =========================================
       📊 METRICS — ตัวเลขชัดเจน
       ========================================= */
    [data-testid="stMetric"] {
        background: rgba(30,41,59,0.5);
        border-radius: 10px;
        padding: 8px 12px;
        border: 1px solid var(--border-color, #334155);
    }
    [data-testid="stMetricValue"] {
        color: var(--accent-primary, #667eea) !important;
        font-size: 1.4rem !important;
        font-weight: 700 !important;
    }
    [data-testid="stMetricLabel"] {
        color: var(--text-secondary, #cbd5e1) !important;
        font-size: 0.8rem !important;
    }

    /* =========================================
       📣 ALERTS & INFO BOXES
       ========================================= */
    [data-testid="stAlertContainer"][data-baseweb="notification"][kind="info"] {
        background: rgba(56,189,248,0.1) !important;
        border-left: 4px solid var(--info, #38bdf8) !important;
        color: #e0f7ff !important;
        border-radius: 0 8px 8px 0;
    }
    [data-testid="stAlertContainer"][data-baseweb="notification"][kind="success"] {
        background: rgba(16,185,129,0.1) !important;
        border-left: 4px solid var(--success, #10b981) !important;
        color: #d1fae5 !important;
    }
    [data-testid="stAlertContainer"][data-baseweb="notification"][kind="warning"] {
        background: rgba(245,158,11,0.12) !important;
        border-left: 4px solid var(--warning, #f59e0b) !important;
        color: #fef3c7 !important;
    }
    [data-testid="stAlertContainer"][data-baseweb="notification"][kind="error"] {
        background: rgba(239,68,68,0.12) !important;
        border-left: 4px solid var(--error, #ef4444) !important;
        color: #fee2e2 !important;
    }
    
    /* =========================================
       📊 PROGRESS & SLIDERS
       ========================================= */
    [data-testid="stSlider"] [data-baseweb="slider"] [data-testid="stThumbValue"] {
        color: var(--accent-primary, #667eea) !important;
    }
    [data-baseweb="slider"] div[role="slider"] {
        background: var(--accent-primary, #667eea) !important;
    }
    
    /* =========================================
       🔲 CHECKBOXES & TOGGLES
       ========================================= */
    .stCheckbox label span { color: var(--text-secondary, #cbd5e1) !important; }
    .stToggle label { color: var(--text-secondary, #cbd5e1) !important; }
    
    /* =========================================
       📜 SCROLLBARS — สีตรงธีม
       ========================================= */
    ::-webkit-scrollbar { width: 6px; height: 6px; }
    ::-webkit-scrollbar-track { background: var(--bg-primary, #0f0f23); }
    ::-webkit-scrollbar-thumb {
        background: var(--border-color, #334155);
        border-radius: 3px;
    }
    ::-webkit-scrollbar-thumb:hover { background: var(--accent-primary, #667eea); }

    /* =========================================
       💬 TOAST NOTIFICATIONS
       ========================================= */
    div[data-baseweb="toast"] {
        background: var(--bg-card, #16213e) !important;
        color: var(--text-primary, #fff) !important;
        border: 1px solid var(--accent-primary, #667eea) !important;
        border-radius: 10px !important;
        box-shadow: 0 8px 30px rgba(0,0,0,0.4) !important;
    }

    /* =========================================
       🏷️ PROMPT PREVIEW CARD
       ========================================= */
    .prompt-preview {
        background: rgba(30,41,59,0.7);
        border: 1px solid var(--border-color, #334155);
        border-radius: 12px;
        padding: 14px 18px;
        font-family: 'JetBrains Mono', 'Fira Code', monospace;
        font-size: 0.82rem;
        color: var(--text-secondary, #cbd5e1);
        line-height: 1.7;
        word-break: break-all;
        white-space: pre-wrap;
    }

    /* =========================================
       🌐 GENERAL TEXT — ให้สว่างขึ้น
       ========================================= */
    .stMarkdown p, .stMarkdown li, .element-container p {
        color: var(--text-secondary, #cbd5e1) !important;
    }
    h1, h2, h3 {
        color: var(--text-primary, #fff) !important;
        font-weight: 700 !important;
    }
    label, .stCaption {
        color: var(--text-muted, #94a3b8) !important;
    }
    code {
        background: rgba(51,65,85,0.6) !important;
        color: #a5f3fc !important;
        border-radius: 4px;
        padding: 2px 6px;
        font-size: 0.85em;
    }
    
    /* =========================================
       🔗 LINKS
       ========================================= */
    a { color: var(--accent-primary, #667eea) !important; }
    a:hover { color: var(--accent-secondary, #f093fb) !important; text-decoration: underline; }

    /* =========================================
       📋 DATA TABLE / DATAFRAME
       ========================================= */
    [data-testid="stDataFrame"] {
        border: 1px solid var(--border-color, #334155) !important;
        border-radius: 10px;
        overflow: hidden;
    }
    </style>
    """


def inject_styles(use_theme: bool = True) -> None:
    """Inject main CSS styles with unique key to prevent caching"""
    import time
    # Use timestamp as cache buster
    cache_buster = int(time.time() * 1000)
    css = get_main_styles(use_theme)
    # Insert cache buster comment
    css = css.replace('<style>', f'<style data-inject-time="{cache_buster}">')
    st.markdown(css, unsafe_allow_html=True)


def inject_theme_variables(theme_css: str) -> None:
    """
    Inject theme variables CSS with high specificity and cache busting
    Uses data attribute to ensure theme CSS is applied after main styles
    """
    # Get reload trigger to force CSS refresh
    reload_trigger = st.session_state.get('theme_reload_trigger', 0)
    cache_buster = int(reload_trigger * 1000) if reload_trigger else 0

    # NOTE: <script> tags are stripped by Streamlit/DOMPurify inside st.markdown()
    # and their raw text content leaks as visible UI text — removed intentionally.
    wrapped_css = f"""
    <style data-theme-variables="true" data-inject-time="{cache_buster}" data-trigger="{reload_trigger}">
    {theme_css}
    </style>
    """
    st.markdown(wrapped_css, unsafe_allow_html=True)


def get_current_theme_css() -> str:
    """Get CSS for current theme"""
    theme_manager = get_theme_manager()
    return theme_manager.get_css_for_current_theme()


def inject_theme_css():
    """
    Inject current theme CSS with reload detection and force browser refresh
    This ensures theme CSS is refreshed after theme changes
    """
    tm = get_theme_manager()
    css = tm.get_css_for_current_theme()
    
    # Get reload trigger from session state (set when theme changes)
    reload_trigger = st.session_state.get('theme_reload_trigger', 0)
    
    # NOTE: <script> tags are stripped by Streamlit/DOMPurify inside st.markdown()
    # and their raw text content leaks as visible UI text — removed intentionally.
    wrapped_css = f"""
    <style data-theme-css="true" data-trigger="{reload_trigger}">
    {css}
    </style>
    """
    st.markdown(wrapped_css, unsafe_allow_html=True)


# Backward compatibility functions (เก่าเรียกได้ไม่ Error)

def get_theme_manager() -> ThemeManager:
    """
    Get or create theme manager instance in session state
    This ensures theme reloads properly after st.rerun()
    """
    if 'theme_manager' not in st.session_state:
        st.session_state.theme_manager = ThemeManager()
    
    # Always reload current theme from session state
    # This is necessary when theme changes via theme_selector
    tm = st.session_state.theme_manager
    tm._load_saved_theme()
    
    return tm

# สร้าง default instance for module-level access
theme_manager = None  # Deprecated: use get_theme_manager() instead
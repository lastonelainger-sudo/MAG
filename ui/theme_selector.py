# 📂 ui/theme_selector.py | v1.0 | NEW: Theme Selector UI Component
import streamlit as st
from core.theme import get_theme_manager, Theme, inject_theme_css, get_current_theme_css

def render_theme_selector():
    """
    🎨 Theme Selector Component
    
    แสดง UI สำหรับเลือกและเปลี่ยน Theme
    """
    
    theme_manager = get_theme_manager()
    
    st.markdown("### 🎨 เลือกธีม (Theme)")
    st.caption("เปลี่ยนรูปลักษณ์ของแอปพลิเคชัน")
    
    # Debug info (expandable)
    with st.expander("🔍 Debug Info", expanded=False):
        reload_trigger = st.session_state.get('theme_reload_trigger', 'Not set')
        st.code(f"""
Theme Manager State:
- Current Theme: {theme_manager.current_theme_name}
- Available Themes: {', '.join(theme_manager.list_themes())}
- Session State Theme: {st.session_state.get('current_theme', 'Not set')}
- Reload Trigger: {reload_trigger}
        """.strip())
        
        # Show current theme CSS
        current_css = theme_manager.get_css_for_current_theme()
        st.text_area("Current Theme CSS (will use :root:root for high specificity):", current_css, height=200)
        
        st.caption("💡 Theme CSS ใช้ :root:root + !important เพื่อ override fallback values")
    
    # Get current theme
    current_theme = theme_manager.get_current_theme()
    
    # แสดงสถานะ Theme ปัจจุบัน
    _render_current_theme_status(current_theme)
    
    st.divider()
    
    # Theme Selector Dropdown
    st.markdown("**📋 เลือกธีม:**")
    
    all_themes = theme_manager.list_themes()
    
    # สร้าง Display Names
    display_map = {}
    for theme_name in all_themes:
        theme = theme_manager.get_theme(theme_name)
        if theme:
            display_map[theme.display_name] = theme_name
    
    display_names = list(display_map.keys())
    
    # หา Index ของ Theme ปัจจุบัน
    current_display_name = current_theme.display_name
    current_index = display_names.index(current_display_name) if current_display_name in display_names else 0
    
    selected_display = st.selectbox(
        "เลือกธีม:",
        display_names,
        index=current_index,
        key="theme_selector_dropdown",
        label_visibility="collapsed"
    )
    
    selected_theme_name = display_map[selected_display]
    selected_theme = theme_manager.get_theme(selected_theme_name)
    
    if not selected_theme:
        st.error("❌ ไม่พบ Theme ที่เลือก")
        return
    
    st.divider()
    
    # Preview สี
    st.markdown("**🎨 ตัวอย่างสี:**")
    _render_color_preview(selected_theme)
    
    st.divider()
    
    # คำอธิบาย Theme
    if selected_theme.description:
        st.info(f"💡 **คำอธิบาย:** {selected_theme.description}")
    
    st.divider()
    
    # ปุ่ม Apply
    col_apply1, col_apply2 = st.columns(2)
    
    with col_apply1:
        if st.button(
            "✅ ใช้ธีมนี้",
            use_container_width=True,
            type="primary",
            disabled=(selected_theme_name == theme_manager.current_theme_name),
            key="apply_theme_btn"
        ):
            if theme_manager.set_current_theme(selected_theme_name):
                # Save to session state explicitly
                st.session_state.current_theme = selected_theme_name
                
                st.toast(f"✅ เปลี่ยนเป็น '{selected_display}' แล้ว!")
                st.success(f"🎨 **ธีม '{selected_display}' ถูกเปิดใช้งานแล้ว!**")
                st.info("💡 ธีมใหม่จะแสดงผลทันทีในหน้านี้และหน้าอื่นๆ")
                
                # Show what was changed
                st.code(f"""
✅ Theme Changed:
   From: {current_theme.display_name}
   To:   {selected_display}
   
🎨 Primary Color: {selected_theme.colors.accent_primary}
🌈 Secondary Color: {selected_theme.colors.accent_secondary}
                """.strip())
                
                # Small delay for visual feedback
                import time
                time.sleep(0.5)
                
                # Force reload
                st.rerun()
            else:
                st.error("❌ ไม่สามารถเปลี่ยน Theme ได้")
    
    with col_apply2:
        if st.button(
            "🔄 รีเซ็ต",
            use_container_width=True,
            type="secondary",
            key="reset_theme_btn"
        ):
            if theme_manager.set_current_theme('dark_studio'):
                st.toast("🔄 รีเซ็ตเป็น Dark Studio (Default)")
                st.rerun()
    
    st.divider()
    
    # แยก Themes ตาม Type
    _render_theme_categories(theme_manager)


def _render_current_theme_status(theme: Theme):
    """แสดงสถานะ Theme ปัจจุบัน"""
    
    col_status1, col_status2 = st.columns([3, 1])
    
    with col_status1:
        st.markdown(f"**ธีมปัจจุบัน:** {theme.display_name}")
        theme_type = "🌑 Dark Mode" if theme.is_dark else "☀️ Light Mode"
        st.caption(f"{theme_type}")
    
    with col_status2:
        # แสดงสีหลัก
        st.markdown(
            f"""
            <div style="
                width: 50px;
                height: 50px;
                background: {theme.colors.accent_primary};
                border-radius: 8px;
                border: 2px solid rgba(255, 255, 255, 0.2);
                margin: 0 auto;
            "></div>
            """,
            unsafe_allow_html=True
        )


def _render_color_preview(theme: Theme):
    """แสดงตัวอย่างสี 4 สีหลัก"""
    
    colors = theme.colors
    
    # แสดง 4 สีหลัก
    preview_colors = [
        ("🎨 Primary", colors.accent_primary),
        ("💫 Secondary", colors.accent_secondary),
        ("📝 Text", colors.text_primary),
        ("🖼️ Background", colors.bg_primary)
    ]
    
    cols = st.columns(4)
    
    for idx, (label, color) in enumerate(preview_colors):
        with cols[idx]:
            st.markdown(
                f"""
                <div style="text-align: center;">
                    <div style="
                        width: 100%;
                        height: 60px;
                        background: {color};
                        border-radius: 8px;
                        border: 2px solid rgba(255, 255, 255, 0.2);
                        margin-bottom: 8px;
                        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
                    "></div>
                    <div style="font-size: 11px; color: #aaa;">{label}</div>
                    <div style="font-size: 10px; font-family: monospace; color: #666;">{color}</div>
                </div>
                """,
                unsafe_allow_html=True
            )
    
    st.markdown(" ")
    
    # Gradient Preview
    st.markdown("**🌈 Gradient:**")
    st.markdown(
        f"""
        <div style="
            width: 100%;
            height: 40px;
            background: linear-gradient(90deg, {colors.accent_gradient_start} 0%, {colors.accent_gradient_end} 100%);
            border-radius: 8px;
            border: 2px solid rgba(255, 255, 255, 0.2);
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
        "></div>
        """,
        unsafe_allow_html=True
    )


def _render_theme_categories(theme_manager):
    """แสดง Themes แยกตามประเภท"""
    
    st.markdown("### 📂 ธีมทั้งหมด")
    
    # แยกตาม Dark/Light
    dark_themes = theme_manager.get_themes_by_type(is_dark=True)
    light_themes = theme_manager.get_themes_by_type(is_dark=False)
    
    tabs = st.tabs(["🌑 Dark Themes", "☀️ Light Themes"])
    
    with tabs[0]:
        if dark_themes:
            st.caption(f"มีทั้งหมด {len(dark_themes)} ธีม")
            
            for theme in dark_themes:
                with st.expander(f"{theme.display_name}", expanded=False):
                    _render_theme_detail(theme, theme_manager)
        else:
            st.info("📭 ไม่มี Dark Themes")
    
    with tabs[1]:
        if light_themes:
            st.caption(f"มีทั้งหมด {len(light_themes)} ธีม")
            
            for theme in light_themes:
                with st.expander(f"{theme.display_name}", expanded=False):
                    _render_theme_detail(theme, theme_manager)
        else:
            st.info("📭 ไม่มี Light Themes")


def _render_theme_detail(theme: Theme, theme_manager):
    """แสดงรายละเอียด Theme"""
    
    col_detail1, col_detail2 = st.columns(2)
    
    with col_detail1:
        st.markdown("**📝 คำอธิบาย:**")
        st.caption(theme.description if theme.description else "ไม่มีคำอธิบาย")
        
        st.markdown("**🎨 ประเภท:**")
        theme_type = "🌑 Dark Mode" if theme.is_dark else "☀️ Light Mode"
        st.caption(theme_type)
    
    with col_detail2:
        st.markdown("**🎨 สีหลัก:**")
        
        # แสดงสี 3 สีหลัก
        main_colors = [
            theme.colors.accent_primary,
            theme.colors.accent_secondary,
            theme.colors.text_primary
        ]
        
        color_html = '<div style="display: flex; gap: 8px;">'
        for color in main_colors:
            color_html += f'''
            <div style="
                width: 40px;
                height: 40px;
                background: {color};
                border-radius: 6px;
                border: 1px solid rgba(255, 255, 255, 0.2);
            "></div>
            '''
        color_html += '</div>'
        
        st.markdown(color_html, unsafe_allow_html=True)
    
    st.divider()
    
    # ปุ่มเลือก
    col_btn1, col_btn2 = st.columns(2)
    
    with col_btn1:
        is_current = (theme.name == theme_manager.current_theme_name)
        
        if st.button(
            "✅ ใช้ธีมนี้" if not is_current else "✓ กำลังใช้งาน",
            use_container_width=True,
            disabled=is_current,
            key=f"apply_theme_detail_{theme.name}"
        ):
            if theme_manager.set_current_theme(theme.name):
                st.toast(f"✅ เปลี่ยนเป็น '{theme.display_name}'!")
                st.rerun()
    
    with col_btn2:
        # Export Theme (สำหรับอนาคต)
        st.button(
            "💾 Export",
            use_container_width=True,
            disabled=True,
            key=f"export_theme_{theme.name}",
            help="ฟีเจอร์นี้จะมาในเวอร์ชันถัดไป"
        )


def render_theme_selector_compact():
    """
    🎨 Theme Selector แบบกะทัดรัด (สำหรับ Sidebar)
    
    แสดงเฉพาะ Dropdown + ปุ่ม Apply
    """
    
    theme_manager = get_theme_manager()
    current_theme = theme_manager.get_current_theme()
    
    st.markdown("**🎨 ธีม**")
    
    # Get all themes
    all_themes = theme_manager.list_themes()
    
    display_map = {}
    for theme_name in all_themes:
        theme = theme_manager.get_theme(theme_name)
        if theme:
            display_map[theme.display_name] = theme_name
    
    display_names = list(display_map.keys())
    current_index = display_names.index(current_theme.display_name) if current_theme.display_name in display_names else 0
    
    selected_display = st.selectbox(
        "เลือกธีม:",
        display_names,
        index=current_index,
        key="theme_selector_compact",
        label_visibility="collapsed"
    )
    
    selected_theme_name = display_map[selected_display]
    
    if selected_theme_name != theme_manager.current_theme_name:
        if st.button("✅ เปลี่ยนธีม", use_container_width=True, key="apply_theme_compact"):
            if theme_manager.set_current_theme(selected_theme_name):
                st.toast(f"✅ เปลี่ยนเป็น '{selected_display}'!")
                st.rerun()


# [CLEANED] get_current_theme_css() → use core.theme.get_current_theme_css directly


# [CLEANED] inject_theme_css() → use core.theme.inject_theme_css directly
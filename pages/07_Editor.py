# 📂 pages/8_Image_Editor.py | v4.0 | ROBUST: Hybrid WS + Polling + Canvas Patch
"""
Image Editor Page
Robust version: Will fallback to polling if WebSocket fails.
Includes Monkey Patch for Canvas Error.
"""

import streamlit as st
import random
from PIL import Image
import io
import time
import json
try:
    import websocket
    WEBSOCKET_AVAILABLE = True
except ImportError:
    websocket = None
    WEBSOCKET_AVAILABLE = False

# BUG-02 FIX: logger ต้อง import ก่อน monkey-patch block ที่ใช้ logger.warning()
from core.logger import logger
from core.session_manager import state_manager
from core.theme import inject_styles, inject_theme_variables
from core.theme import get_theme_manager
from ui.menu import render_sidebar
from core.paths import get_outputs_dir
from core.comfy_client import get_comfy_client
# comfy_config removed - use config_manager instead

# ==========================================
# 🔥 MONKEY PATCH: ซ่อม Canvas Error
# ==========================================
try:
    import streamlit.elements.image as st_image
    from streamlit.elements.utils import image_to_url
    # บังคับยัดฟังก์ชัน image_to_url กลับเข้าไปในที่ที่ Library ต้องการ
    if not hasattr(st_image, 'image_to_url'):
        st_image.image_to_url = image_to_url
except ImportError:
    pass
except Exception as e:
    logger.warning(f"Canvas Patch Warning: {e}")

st.set_page_config(page_title="Image Editor - AI Studio", page_icon="🎨", layout="wide")
st.markdown('<style>[data-testid="stSidebarNav"]{display:none!important}[data-testid="stSidebar"]*{font-variant-ligatures:none!important}</style>', unsafe_allow_html=True)
render_sidebar()
try:
    theme_manager = get_theme_manager()
    current_theme = theme_manager.get_current_theme()
    inject_theme_variables(current_theme.get_css())
    inject_styles(use_theme=True)
except Exception as e:
    logger.warning(f"[Editor] Theme setup failed, using default styles: {e}")
    inject_styles()

st.title("🎨 Image Editor (แก้ไขภาพ)")
st.caption("แปลงภาพ, ลบคน/วัตถุ (Inpaint), หรือขยายภาพ (Upscale)")

comfy = get_comfy_client()


# ==========================================
# ⚙️ ROBUST PROCESSING FUNCTION
# ==========================================
def _run_process(comfy_client, mode, pos, neg, denoise, img_bytes, mask_bytes=None, upscale_by=1.0):
    if not comfy_client.check_connection():
        st.error("❌ เชื่อมต่อ ComfyUI ไม่ได้")
        return

    status_container = st.status(f"⚙️ กำลังประมวลผล ({mode})...", expanded=True)
    progress_bar = status_container.progress(0, text="เตรียมข้อมูล...")

    try:
        # 1. Upload Images
        status_container.write("📤 อัปโหลดรูปภาพ...")
        img_name = comfy_client.upload_image(img_bytes, f"edit_{mode}_input.png")
        mask_name = None
        if mask_bytes:
            mask_name = comfy_client.upload_image(mask_bytes, f"edit_{mode}_mask.png")

        # 2. Build Workflow
        status_container.write("⚙️ สร้าง Workflow...")
        from core.workflow import WorkflowBuilder  # workflow_builder merged into workflow.py
        builder = WorkflowBuilder()
        seed = random.randint(1, 999999999)
        
        model = state_manager.get('selected_model', '') 
        if not model: 
            avail = comfy_client.get_available_models()
            if avail: model = avail[0]
        
        if not model:
            status_container.update(label="❌ ไม่พบ Model", state="error")
            return

        if mode == "img2img":
            wf = builder.create_img2img_base(seed, model, img_name, denoise)
        elif mode == "inpaint":
            wf = builder.create_inpainting_base(seed, model, img_name, mask_name, denoise)
        elif mode == "upscale":
            wf = builder.create_upscale_base(seed, model, img_name, upscale_by)
        
        if mode != "upscale":
            wf.set_prompts(pos, neg)
        
        workflow_json = wf.build()

        # 3. Queue Prompt
        status_container.write("🎨 ส่งคำสั่งไปยัง ComfyUI...")
        resp = comfy_client.queue_prompt(workflow_json)
        prompt_id = resp['prompt_id']
        
        # 4. Hybrid Wait Loop (WebSocket + Polling)
        status_container.write("⏳ กำลังประมวลผล (Real-time)...")
        
        ws = websocket.WebSocket()
        try:
            # BUG-03 FIX: comfy_config ถูกลบแล้ว — ใช้ ws_url_base จาก ComfyClient แทน
            ws.connect(f"{comfy_client.ws_url_base}?clientId={comfy_client.client_id}", timeout=10)
            ws.settimeout(5) # เช็คทุก 5 วิ
            
            while True:
                try:
                    out = ws.recv()
                    if isinstance(out, str):
                        msg = json.loads(out)
                        m_type = msg.get('type')
                        data = msg.get('data', {})

                        if m_type == 'progress':
                            curr = data.get('value', 0)
                            max_v = data.get('max', 1)
                            if max_v > 0:
                                prog = curr / max_v
                                progress_bar.progress(prog, text=f"🎨 กำลังวาด... {int(prog*100)}% ({curr}/{max_v})")
                        
                        elif m_type == 'execution_success':
                            if data.get('prompt_id') == prompt_id:
                                break # เสร็จสิ้น
                        
                        elif m_type == 'execution_error':
                            raise RuntimeError(data.get('exception_message', 'Unknown Error'))

                except websocket.WebSocketTimeoutException:
                    # Timeout แค่ Loop ย่อย ให้วนต่อ
                    pass
                except Exception:
                    # ถ้า WS หลุด ให้ Break ไปใช้ Polling
                    status_container.write("⚠️ WebSocket หลุด (เปลี่ยนไปใช้โหมดตรวจสอบความจำ)...")
                    break
            
            ws.close()
        except Exception as e:
            logger.warning(f"[Editor] WebSocket connection failed, falling back to polling: {e}")
            status_container.write("⚠️ WebSocket เชื่อมต่อไม่ได้ (ใช้โหมดปกติ)...")

        # 5. Robust Download (Polling)
        # ขั้นตอนนี้จะทำงานเสมอ ต่อให้ WS หลุด ก็จะมาเช็ค History ตรงนี้
        status_container.write("📥 กำลังดาวน์โหลดผลลัพธ์...")
        progress_bar.progress(0.9, text="รอไฟล์ภาพ...")
        
        output_dir = get_outputs_dir()
        final_path = None
        
        # 🔥 FIX: รอสูงสุด 300 วินาที (5 นาที) เผื่อ Upscale นาน
        max_wait_loops = 150 
        
        for i in range(max_wait_loops):
            hist = comfy_client.get_history(prompt_id)
            if prompt_id in hist:
                outputs = hist[prompt_id].get('outputs', {})
                if outputs:
                    for nid in outputs:
                        for img in outputs[nid].get('images', []):
                            fname = img['filename']
                            content = comfy_client.get_image_content(fname, img['subfolder'], img['type'])
                            if content:
                                path = output_dir / f"edit_{int(time.time())}.png"
                                with open(path, "wb") as f: f.write(content)
                                final_path = str(path)
                                break
                    if final_path: break
            
            time.sleep(2) # เช็คทุก 2 วินาที
            
            # Update Progress Bar แบบ Fake (เพื่อให้รู้ว่ายังไม่ค้าง)
            fake_prog = 0.9 + (0.09 * (i / max_wait_loops))
            progress_bar.progress(fake_prog, text=f"⏳ กำลังรอเซิร์ฟเวอร์... ({i*2}s)")
        
        if final_path:
            st.session_state['editor_result_path'] = final_path
            status_container.update(label="✅ เสร็จสิ้น!", state="complete", expanded=False)
            st.toast("บันทึกภาพเรียบร้อย!")
            st.rerun()
        else:
            status_container.update(label="❌ หมดเวลา (Timeout)", state="error")
            st.error("Server ทำงานนานเกินไป หรือการเชื่อมต่อไม่เสถียร")
            
    except Exception as e:
        status_container.update(label="❌ เกิดข้อผิดพลาด", state="error")
        st.error(f"Error Details: {e}")

# ==========================================
# 🎨 UI SECTION (เหมือนเดิม)
# ==========================================
HAS_CANVAS = False
try:
    from streamlit_drawable_canvas import st_canvas
    HAS_CANVAS = True
except ImportError:
    pass
except Exception:
    logger.debug(f"[pages/07_Editor.py:213] suppressed exception", exc_info=True)

tab_i2i, tab_inpaint, tab_upscale = st.tabs(["🎨 แปลงภาพ (Img2Img)", "🖌️ ลบ/แก้จุด (Inpaint)", "🔍 ขยายภาพ (Upscale)"])

with tab_i2i:
    c1, c2 = st.columns([1, 1.5], gap="large")
    with c1:
        st.info("1️⃣ อัปโหลดภาพต้นฉบับ")
        i2i_file = st.file_uploader("เลือกรูป:", type=["png", "jpg", "jpeg"], key="i2i_up")
        if i2i_file:
            img = Image.open(i2i_file)
            st.image(img, use_container_width=True)
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            st.session_state['i2i_input'] = buf.getvalue()

    with c2:
        if st.session_state.get('i2i_input'):
            st.info("2️⃣ ตั้งค่า")
            prompt = st.text_area("Positive Prompt:", value="best quality, masterpiece", height=100, key="i2i_pos")
            neg = st.text_area("Negative Prompt:", value="low quality, ugly", height=70, key="i2i_neg")
            denoise = st.slider("Denoise:", 0.1, 1.0, 0.6, 0.05, key="i2i_denoise")
            if st.button("🚀 แปลงโฉม", type="primary", use_container_width=True, key="btn_i2i"):
                _run_process(comfy, "img2img", prompt, neg, denoise, st.session_state['i2i_input'])

with tab_inpaint:
    c1, c2 = st.columns([1.5, 1], gap="large")
    with c1:
        st.info("1️⃣ วาด Mask บนภาพ")
        inpaint_file = st.file_uploader("เลือกรูปที่จะแก้:", type=["png", "jpg"], key="inp_up")
        if inpaint_file:
            img = Image.open(inpaint_file).convert("RGB")
            if img.width > 800:
                w_percent = (800 / float(img.width))
                h_size = int((float(img.height) * float(w_percent)))
                img = img.resize((800, h_size), Image.Resampling.LANCZOS)

            if HAS_CANVAS:
                try:
                    canvas_result = st_canvas(
                        fill_color="rgba(255, 255, 255, 1.0)",
                        stroke_width=20,
                        stroke_color="#FFFFFF",
                        background_image=img,
                        update_streamlit=True,
                        height=img.height,
                        width=img.width,
                        drawing_mode="freedraw",
                        key="canvas_inp"
                    )
                    if canvas_result.image_data is not None:
                        mask_data = canvas_result.image_data[:, :, 3]
                        mask_img = Image.fromarray(mask_data).convert("L")
                        buf_org = io.BytesIO()
                        img.save(buf_org, format="PNG")
                        st.session_state['inp_org'] = buf_org.getvalue()
                        buf_mask = io.BytesIO()
                        mask_img.save(buf_mask, format="PNG")
                        st.session_state['inp_mask'] = buf_mask.getvalue()
                except Exception as e:
                    st.error(f"Canvas Error: {e}")
            else:
                st.image(img, caption="Original")
                mask_file = st.file_uploader("Upload Mask:", type=["png", "jpg"], key="mask_up_manual")
                buf_org = io.BytesIO()
                img.save(buf_org, format="PNG")
                st.session_state['inp_org'] = buf_org.getvalue()
                if mask_file:
                    mask_img = Image.open(mask_file).convert("L")
                    buf_mask = io.BytesIO()
                    mask_img.save(buf_mask, format="PNG")
                    st.session_state['inp_mask'] = buf_mask.getvalue()

    with c2:
        if st.session_state.get('inp_org') and st.session_state.get('inp_mask'):
            st.info("2️⃣ ตั้งค่า")
            st.image(st.session_state['inp_mask'], caption="Mask", width=200)
            prompt = st.text_area("แก้เป็นอะไร?:", value="beautiful eyes", height=100, key="inp_pos")
            denoise = st.slider("Denoise:", 0.1, 1.0, 0.75, key="inp_denoise")
            if st.button("🖌️ เริ่มแก้ไข", type="primary", use_container_width=True, key="btn_inp"):
                _run_process(comfy, "inpaint", prompt, "", denoise, st.session_state['inp_org'], st.session_state['inp_mask'])

with tab_upscale:
    c1, c2 = st.columns([1, 1.5], gap="large")
    with c1:
        st.info("1️⃣ เลือกรูป")
        up_file = st.file_uploader("เลือกรูป:", type=["png", "jpg"], key="up_up")
        if up_file:
            img = Image.open(up_file)
            st.image(img, use_container_width=True)
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            st.session_state['up_input'] = buf.getvalue()

    with c2:
        if st.session_state.get('up_input'):
            st.info("2️⃣ ตั้งค่า")
            scale = st.slider("ขยายเท่าไหร่:", 1.5, 3.0, 2.0, 0.5, key="up_scale")
            denoise = st.slider("Denoise:", 0.1, 0.5, 0.35, key="up_denoise")
            if st.button("🔍 ขยายภาพ", type="primary", use_container_width=True, key="btn_up"):
                _run_process(comfy, "upscale", "", "", denoise, st.session_state['up_input'], upscale_by=scale)

st.divider()
if st.session_state.get('editor_result_path'):
    st.subheader("✨ ผลลัพธ์")
    st.image(st.session_state.editor_result_path, caption="Final Result", use_container_width=True)
    with open(st.session_state.editor_result_path, "rb") as f:
        st.download_button("💾 ดาวน์โหลด", f, "result.png", "image/png", use_container_width=True)
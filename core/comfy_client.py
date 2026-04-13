# VERSION: V4.6 - Added get_status() method

import requests
import json
import time
import threading
import tempfile
import os
try:
    import websocket
    WEBSOCKET_AVAILABLE = True
except ImportError:
    websocket = None
    WEBSOCKET_AVAILABLE = False
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from .logger import logger
from core.paths import get_outputs_dir

# ── Progress tracking dir (temp) ─────────────────────────────────────────
_PROGRESS_DIR = Path(tempfile.gettempdir()) / "mag_comfy_progress"
_PROGRESS_DIR.mkdir(exist_ok=True)


class ComfyClient:
    """
    📌 ComfyUI API Client with WebSocket Support
    
    Features:
    - HTTP API (queue_prompt, get_history, get_image)
    - WebSocket (Real-time Progress Tracking)
    - Full Workflow Execution with Progress Callback
    """
    
    def __init__(self, server_url: str = "http://127.0.0.1:8188"):
        self.server_url = server_url
        self.ws_url_base = server_url.replace('http://', 'ws://').replace('https://', 'wss://') + '/ws'
        self.client_id = "streamlit_client"
    
    def check_server(self) -> bool:
        """ตรวจสอบว่า Server ทำงานอยู่หรือไม่"""
        try:
            response = requests.get(f"{self.server_url}/system_stats", timeout=5)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"❌ ComfyUI Server ไม่พร้อมใช้งาน: {e}")
            return False
    
    def get_status(self) -> Dict[str, Any]:
        """
        ดึงสถานะของ ComfyUI Server
        
        Returns:
            Dict: {
                "online": bool,
                "system_stats": Dict (ถ้า online),
                "error": str (ถ้า offline)
            }
        """
        try:
            response = requests.get(f"{self.server_url}/system_stats", timeout=5)
            
            if response.status_code == 200:
                stats = response.json()
                return {
                    "online": True,
                    "system_stats": stats,
                    "server_url": self.server_url
                }
            else:
                return {
                    "online": False,
                    "error": f"HTTP {response.status_code}"
                }
        
        except requests.exceptions.ConnectionError:
            return {
                "online": False,
                "error": "Connection refused - ComfyUI ไม่ได้เปิด"
            }
        except requests.exceptions.Timeout:
            return {
                "online": False,
                "error": "Timeout - Server ไม่ตอบสนอง"
            }
        except Exception as e:
            return {
                "online": False,
                "error": str(e)
            }
    
    def check_connection(self, timeout: int = 3, max_retries: int = 1) -> bool:
        """
        ตรวจสอบการเชื่อมต่อกับ ComfyUI Server
        
        Args:
            timeout: ระยะเวลา Timeout (วินาที)
            max_retries: จำนวนครั้งที่ลองใหม่
        
        Returns:
            bool: True ถ้าเชื่อมต่อได้
        """
        for attempt in range(max_retries):
            try:
                response = requests.get(f"{self.server_url}/system_stats", timeout=timeout)
                if response.status_code == 200:
                    return True
            except Exception as e:
                logger.warning(f"⚠️ การเชื่อมต่อล้มเหลว (ครั้งที่ {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(1)
        
        return False
    
    def queue_prompt(self, workflow: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        ส่ง Workflow ไปยัง ComfyUI
        
        Args:
            workflow: Workflow JSON
        
        Returns:
            Optional[Dict]: ผลลัพธ์จาก Server (มี prompt_id)
        """
        try:
            payload = {
                "prompt": workflow,
                "client_id": self.client_id
            }
            
            response = requests.post(
                f"{self.server_url}/prompt",
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"❌ Queue Prompt ล้มเหลว: {response.text}")
                return {"error": response.text}
        
        except Exception as e:
            logger.error(f"❌ เกิดข้อผิดพลาดขณะส่ง Workflow: {e}")
            return {"error": str(e)}
    
    def get_history(self, prompt_id: str) -> Optional[Dict[str, Any]]:
        """
        ดึงประวัติการสร้างภาพ
        
        Args:
            prompt_id: ID ของ Prompt
        
        Returns:
            Optional[Dict]: ข้อมูลประวัติ
        """
        try:
            response = requests.get(f"{self.server_url}/history/{prompt_id}", timeout=10)
            
            if response.status_code == 200:
                return response.json()
            else:
                return None
        
        except Exception as e:
            logger.error(f"❌ ไม่สามารถดึงประวัติได้: {e}")
            return None
    
    def get_image(self, filename: str, subfolder: str = "") -> Optional[bytes]:
        """
        ดาวน์โหลดภาพจาก ComfyUI
        
        Args:
            filename: ชื่อไฟล์
            subfolder: โฟลเดอร์ย่อย (ถ้ามี)
        
        Returns:
            Optional[bytes]: ข้อมูลภาพ
        """
        try:
            params = {"filename": filename}
            if subfolder:
                params["subfolder"] = subfolder
            
            response = requests.get(
                f"{self.server_url}/view",
                params=params,
                timeout=30
            )
            
            if response.status_code == 200:
                return response.content
            else:
                logger.error(f"❌ ไม่สามารถดาวน์โหลดภาพได้: {response.text}")
                return None
        
        except Exception as e:
            logger.error(f"❌ เกิดข้อผิดพลาดขณะดาวน์โหลดภาพ: {e}")
            return None
    
    def get_image_content(self, filename: str, subfolder: str = "", img_type: str = "output") -> Optional[bytes]:
        """
        ดาวน์โหลดภาพจาก ComfyUI (รองรับ img_type)
        
        Args:
            filename: ชื่อไฟล์
            subfolder: โฟลเดอร์ย่อย
            img_type: ประเภทภาพ (output, input, temp)
        
        Returns:
            Optional[bytes]: ข้อมูลภาพ
        """
        try:
            params = {
                "filename": filename,
                "type": img_type
            }
            if subfolder:
                params["subfolder"] = subfolder
            
            response = requests.get(
                f"{self.server_url}/view",
                params=params,
                timeout=30
            )
            
            if response.status_code == 200:
                return response.content
            else:
                logger.error(f"❌ ไม่สามารถดาวน์โหลดภาพได้: {response.text}")
                return None
        
        except Exception as e:
            logger.error(f"❌ เกิดข้อผิดพลาดขณะดาวน์โหลดภาพ: {e}")
            return None
    
    def upload_image(self, image_bytes: bytes, filename: str = "upload.png") -> Optional[str]:
        """
        อัปโหลดภาพไปยัง ComfyUI input directory ผ่าน /upload/image endpoint

        Args:
            image_bytes: ข้อมูลภาพ (bytes)
            filename: ชื่อไฟล์ที่จะบันทึก

        Returns:
            Optional[str]: ชื่อไฟล์ที่อัปโหลดสำเร็จ หรือ None ถ้าล้มเหลว
        """
        try:
            files = {"image": (filename, image_bytes, "image/png")}
            data = {"overwrite": "true", "type": "input"}
            response = requests.post(
                f"{self.server_url}/upload/image",
                files=files,
                data=data,
                timeout=30,
            )
            if response.status_code == 200:
                result = response.json()
                uploaded_name = result.get("name", filename)
                logger.info(f"✅ อัปโหลดภาพสำเร็จ: {uploaded_name}")
                return uploaded_name
            else:
                logger.error(f"❌ อัปโหลดภาพล้มเหลว HTTP {response.status_code}: {response.text}")
                return None
        except Exception as e:
            logger.error(f"❌ อัปโหลดภาพล้มเหลว: {e}")
            return None

    def get_available_models(self) -> List[str]:
        """
        ดึงรายการ checkpoint models ที่ใช้ได้จาก ConfigManager (filesystem)

        Returns:
            List[str]: รายชื่อ model files
        """
        try:
            # BUG-04 FIX: ดึงจาก ConfigManager แทนการ implement ซ้ำใน ComfyClient
            from core.config import config_manager
            return config_manager.get_available_models()
        except Exception as e:
            logger.error(f"❌ ดึง models ล้มเหลว: {e}")
            return []

    def execute_workflow(
        self, 
        workflow: Dict[str, Any], 
        on_progress: Optional[Callable[[int, int], None]] = None
    ) -> Dict[str, Any]:
        """
        🚀 สร้างภาพแบบ Full Cycle พร้อม Real-time Progress
        
        Args:
            workflow: Workflow JSON
            on_progress: Callback(current_step, total_steps) สำหรับอัปเดตความคืบหน้า
        
        Returns:
            Dict: {
                "success": bool,
                "saved_files": List[str],  # ถ้าสำเร็จ
                "prompt_id": str,
                "error": str  # ถ้าล้มเหลว
            }
        """
        # ตรวจ WEBSOCKET_AVAILABLE ก่อน ไม่ต้อง check_connection ซ้ำ
        # (caller ใน Home.py ใช้ check_server() แล้ว — ประหยัด HTTP round-trip 1 ครั้ง)
        if not WEBSOCKET_AVAILABLE:
            return {"success": False, "error": "websocket-client library ไม่ได้ติดตั้ง (pip install websocket-client)"}
        
        ws = None
        try:
            # เชื่อมต่อ WebSocket
            ws = websocket.WebSocket()
            ws.connect(f"{self.ws_url_base}?clientId={self.client_id}", timeout=10)
            
            # ส่งงาน
            resp = self.queue_prompt(workflow)
            
            if not resp or 'error' in resp:
                return {"success": False, "error": resp.get('error', 'Unknown error')}
            
            prompt_id = resp.get('prompt_id')
            
            if not prompt_id:
                return {"success": False, "error": "No prompt_id returned"}
            
            logger.info(f"🚀 Job Queued: {prompt_id}")
            
            # ตัวแปรสำหรับ Track Progress
            total_steps = 0
            current_step = 0
            
            # Global timeout: ป้องกัน WS loop แฮงค์ไม่จบ
            # ถ้าไม่มี progress เลยนาน 600 วินาที (10 นาที) → timeout
            _WS_GLOBAL_TIMEOUT = 600  # วินาที
            _WS_RECV_TIMEOUT   = 30   # วินาที ต่อ recv 1 ครั้ง
            _loop_start = time.time()
            ws.settimeout(_WS_RECV_TIMEOUT)

            # รอผลผ่าน WebSocket
            while True:
                # ตรวจ global timeout ก่อน recv ทุกครั้ง
                if time.time() - _loop_start > _WS_GLOBAL_TIMEOUT:
                    logger.error("⏰ WebSocket loop timeout — ComfyUI ไม่ตอบสนองนานเกิน 10 นาที")
                    raise RuntimeError("WebSocket timeout: generation took too long")

                try:
                    out = ws.recv()
                    if isinstance(out, str):
                        msg = json.loads(out)
                        msg_type = msg.get('type')
                        
                        # 📊 Progress Update
                        if msg_type == 'progress':
                            data = msg.get('data', {})
                            current_step = data.get('value', 0)
                            total_steps = data.get('max', 100)
                            _loop_start = time.time()  # reset timeout เมื่อมี progress
                            
                            # เรียก Callback
                            if on_progress and total_steps > 0:
                                on_progress(current_step, total_steps)
                            
                            logger.info(f"📊 Progress: {current_step}/{total_steps}")
                        
                        # ✅ สำเร็จ
                        elif msg_type == 'execution_success' and msg.get('data', {}).get('prompt_id') == prompt_id:
                            if on_progress and total_steps > 0:
                                on_progress(total_steps, total_steps)  # 100%
                            break
                        
                        # ❌ ผิดพลาด
                        elif msg_type == 'execution_error':
                            error_msg = msg.get('data', {}).get('exception_message', 'Unknown Error')
                            raise RuntimeError(f"ComfyUI Error: {error_msg}")
                
                except (websocket.WebSocketTimeoutException if WEBSOCKET_AVAILABLE and websocket else Exception):
                    # recv timeout ปกติ (ยังรอ step ถัดไปอยู่) → ไม่ต้อง break
                    continue
                except RuntimeError:
                    raise  # re-throw error/timeout จาก block ด้านบน
                except Exception as e:
                    logger.error(f"WebSocket Error: {e}")
                    break
            
            ws.close()
            
            # ดาวน์โหลดรูป
            logger.info("📥 Downloading images...")
            output_dir = get_outputs_dir()
            output_dir.mkdir(parents=True, exist_ok=True)
            saved_files = []
            
            # รอให้ ComfyUI บันทึกภาพเสร็จ — retry เร็วขึ้น (0.3s แทน 1s)
            # ส่วนใหญ่ภาพพร้อมทันทีหลัง execution_success → ไม่ควรรอนาน
            for retry in range(15):
                history = self.get_history(prompt_id)
                
                if history and prompt_id in history:
                    outputs = history[prompt_id].get('outputs', {})
                    
                    for node_id in outputs:
                        for img_info in outputs[node_id].get('images', []):
                            content = self.get_image_content(
                                img_info['filename'], 
                                img_info.get('subfolder', ''), 
                                img_info.get('type', 'output')
                            )
                            
                            if content:
                                fname = img_info['filename']
                                save_path = output_dir / fname
                                
                                # ป้องกันชื่อซ้ำ
                                counter = 1
                                while save_path.exists():
                                    save_path = output_dir / f"{Path(fname).stem}_{counter}{Path(fname).suffix}"
                                    counter += 1
                                
                                with open(save_path, 'wb') as f:
                                    f.write(content)
                                
                                saved_files.append(str(save_path.absolute()))
                                logger.info(f"💾 Saved: {save_path.name}")
                    
                    if saved_files:
                        break
                
                # retry เร็วขึ้น: 3 ครั้งแรกรอ 0.3s, หลังจากนั้น 0.5s
                time.sleep(0.3 if retry < 3 else 0.5)
            
            if not saved_files:
                return {"success": False, "error": "No images downloaded"}
            
            return {
                "success": True, 
                "saved_files": saved_files, 
                "prompt_id": prompt_id
            }
        
        except Exception as e:
            if ws:
                try:
                    ws.close()
                except Exception as _ws_close_err:
                    logger.debug(f"[comfy_client] ws.close() suppressed: {_ws_close_err}")
            return {"success": False, "error": str(e)}

    # ─────────────────────────────────────────────────────────────────────
    # ASYNC PROGRESS TRACKING — WebSocket watcher runs in background thread
    # เขียน step จริงลงไฟล์ temp แล้ว poll_result อ่านขึ้น UI
    # ─────────────────────────────────────────────────────────────────────

    def _progress_file(self, prompt_id: str) -> Path:
        """path ของไฟล์ progress JSON สำหรับ prompt_id นี้"""
        return _PROGRESS_DIR / f"{prompt_id}.json"

    def start_progress_watcher(self, prompt_id: str) -> None:
        """
        เปิด background thread เชื่อม WebSocket ComfyUI
        และเขียน progress step จริงลงไฟล์ temp ตลอดการ render
        ปลอดภัยต่อ Streamlit rerun — thread แยกออกจาก script lifecycle
        """
        if not WEBSOCKET_AVAILABLE:
            return

        pfile = self._progress_file(prompt_id)
        # เขียนค่าเริ่มต้น
        pfile.write_text(
            json.dumps({"step": 0, "total": 0, "done": False, "error": None}),
            encoding="utf-8",
        )

        server_url = self.server_url
        ws_url     = self.ws_url_base
        client_id  = self.client_id

        def _watcher():
            ws = None
            try:
                ws = websocket.WebSocket()
                ws.connect(f"{ws_url}?clientId={client_id}", timeout=10)
                ws.settimeout(30)
                _deadline = time.time() + 900  # max 15 นาที

                while time.time() < _deadline:
                    try:
                        raw = ws.recv()
                    except Exception as _recv_err:
                        logger.debug(f"[comfy_client] ws.recv() suppressed: {_recv_err}")
                        break
                    if not isinstance(raw, str):
                        continue
                    try:
                        msg = json.loads(raw)
                    except Exception as _json_err:
                        logger.debug(f"[comfy_client] json.loads suppressed: {_json_err}")
                        continue

                    mtype = msg.get("type")
                    data  = msg.get("data", {})

                    if mtype == "progress" and data.get("prompt_id") == prompt_id:
                        step  = data.get("value", 0)
                        total = data.get("max", 1)
                        pfile.write_text(
                            json.dumps({"step": step, "total": total, "done": False, "error": None}),
                            encoding="utf-8",
                        )

                    elif mtype == "executing" and data.get("prompt_id") == prompt_id:
                        if data.get("node") is None:
                            # node=None หมายถึงเสร็จแล้ว
                            cur = json.loads(pfile.read_text(encoding="utf-8"))
                            cur["done"] = True
                            pfile.write_text(json.dumps(cur), encoding="utf-8")
                            break

            except Exception as e:
                try:
                    cur = json.loads(pfile.read_text(encoding="utf-8")) if pfile.exists() else {}
                    cur["error"] = str(e)
                    pfile.write_text(json.dumps(cur), encoding="utf-8")
                except Exception as _pfile_err:
                    logger.debug(f"[comfy_client] progress file write suppressed: {_pfile_err}")
            finally:
                if ws:
                    try:
                        ws.close()
                    except Exception as _ws_close2:
                        logger.debug(f"[comfy_client] watcher ws.close() suppressed: {_ws_close2}")

        t = threading.Thread(target=_watcher, daemon=True, name=f"ws-progress-{prompt_id[:8]}")
        t.start()
        logger.info(f"🔌 Progress watcher started for {prompt_id[:8]}")

    def read_progress(self, prompt_id: str) -> dict:
        """
        อ่าน progress ล่าสุดจากไฟล์ temp
        Returns: {"step": int, "total": int, "done": bool, "error": str|None}
        """
        pfile = self._progress_file(prompt_id)
        try:
            if pfile.exists():
                return json.loads(pfile.read_text(encoding="utf-8"))
        except Exception as _read_err:
            logger.debug(f"[comfy_client] read_progress suppressed: {_read_err}")
        return {"step": 0, "total": 0, "done": False, "error": None}

    def cleanup_progress_file(self, prompt_id: str) -> None:
        """ลบไฟล์ temp progress หลัง job เสร็จ"""
        try:
            p = self._progress_file(prompt_id)
            if p.exists():
                p.unlink()
        except Exception as _cleanup_err:
            logger.debug(f"[comfy_client] cleanup_progress_file suppressed: {_cleanup_err}")

    # ─────────────────────────────────────────────────────────────────────

    def get_queue_status(self) -> dict:
        """ดึงสถานะ queue: running / pending count"""
        try:
            r = requests.get(f"{self.server_url}/queue", timeout=5)
            if r.status_code == 200:
                data = r.json()
                return {
                    "running": len(data.get("queue_running", [])),
                    "pending": len(data.get("queue_pending", [])),
                }
            return {"running": 0, "pending": 0}
        except Exception as e:
            logger.error(f"get_queue_status error: {e}")
            return {"running": 0, "pending": 0}

    def cancel_job(self, prompt_id: str) -> bool:
        """ยกเลิก job ที่กำลัง queue หรือ running อยู่"""
        try:
            r = requests.post(
                f"{self.server_url}/queue",
                json={"delete": [prompt_id]},
                timeout=5,
            )
            if r.status_code == 200:
                self.cleanup_progress_file(prompt_id)
                return True
            requests.post(f"{self.server_url}/interrupt", timeout=5)
            self.cleanup_progress_file(prompt_id)
            return True
        except Exception as e:
            logger.error(f"cancel_job error: {e}")
            return False

    def poll_result(self, prompt_id: str):
        """
        ตรวจสอบผลลัพธ์ของ job แบบ non-blocking (HTTP poll)

        Returns:
            None          → job ยังไม่เสร็จ
            dict success  → {"success": True,  "saved_files": [...], "prompt_id": ...}
            dict error    → {"success": False, "error": "..."}
        """
        try:
            history = self.get_history(prompt_id)
            if not history or prompt_id not in history:
                return None

            outputs = history[prompt_id].get("outputs", {})
            if not outputs:
                status     = history[prompt_id].get("status", {})
                status_str = status.get("status_str", "")
                if status_str in ("error", "failed"):
                    msgs = status.get("messages", [])
                    err  = msgs[-1][1].get("exception_message", "unknown") if msgs else "unknown"
                    self.cleanup_progress_file(prompt_id)
                    return {"success": False, "error": f"ComfyUI error: {err}"}
                return None

            # ดาวน์โหลดรูป
            from pathlib import Path as _Path
            output_dir = get_outputs_dir()
            output_dir.mkdir(parents=True, exist_ok=True)
            saved_files = []
            for node_id in outputs:
                for img_info in outputs[node_id].get("images", []):
                    img_bytes = self.get_image_content(
                        img_info["filename"],
                        img_info.get("subfolder", ""),
                        img_info.get("type", "output"),
                    )
                    if img_bytes:
                        fname     = img_info["filename"]
                        save_path = output_dir / fname
                        counter   = 1
                        while save_path.exists():
                            save_path = output_dir / f"{_Path(fname).stem}_{counter}{_Path(fname).suffix}"
                            counter  += 1
                        save_path.write_bytes(img_bytes)
                        saved_files.append(str(save_path.absolute()))
                        logger.info(f"💾 Saved: {save_path.name}")

            if not saved_files:
                return None

            self.cleanup_progress_file(prompt_id)
            return {"success": True, "saved_files": saved_files, "prompt_id": prompt_id}

        except Exception as e:
            logger.error(f"poll_result error: {e}")
            return {"success": False, "error": str(e)}


# ─────────────────────────────────────────────────────────────────────────────
# BUG-01 FIX: Factory function — ใช้ใน pages/07_Editor.py และ modules อื่นๆ
# ─────────────────────────────────────────────────────────────────────────────
def get_comfy_client(url: str = "") -> "ComfyClient":
    """
    สร้าง ComfyClient instance โดยอ่าน host/port จาก session_state (ถ้ามี)
    fallback เป็น http://127.0.0.1:8188

    Args:
        url: override URL ถ้าต้องการระบุเอง (ค่าว่าง = อ่านจาก session_state / default)

    Returns:
        ComfyClient: instance ที่พร้อมใช้งาน
    """
    if not url:
        try:
            import streamlit as st
            host = st.session_state.get("comfy_host", "127.0.0.1")
            port = st.session_state.get("comfy_port", 8188)
            url = f"http://{host}:{port}"
        except Exception:
            url = "http://127.0.0.1:8188"
    return ComfyClient(server_url=url)

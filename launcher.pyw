# 📂 FILE: launcher_v9_ultimate.pyw
# 🚀 TYPE: FULL CODE (Self-Healing & Auto-Detect)
# 📑 VERSION: 9.2.0 (Crash Reporter Edition)
# 📅 LAST MODIFIED: 2026-02-13

import os
import sys
import subprocess
import ctypes
import time
import threading
import socket
import json
import shutil
from pathlib import Path
from datetime import datetime
import queue

# ==========================================
# 🛡️ CRITICAL STARTUP & DEPENDENCY CHECK
# ==========================================
def show_critical_error(title, msg):
    """แสดง Error แม้ไม่มี Tkinter"""
    try:
        ctypes.windll.user32.MessageBoxW(0, msg, title, 0x10)
    except:
        print(f"[{title}] {msg}")

def install_package(package):
    """ติดตั้ง Package อัตโนมัติ"""
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])
        return True
    except:
        return False

# ตรวจสอบ Libraries สำคัญ
REQUIRED_LIBS = [
    ('psutil', 'psutil'),
    ('PIL', 'pillow'),
    ('pystray', 'pystray')
]

missing_libs = []
for import_name, install_name in REQUIRED_LIBS:
    try:
        __import__(import_name)
    except ImportError:
        missing_libs.append(install_name)

if missing_libs:
    # ถ้าขาด Library ให้แจ้งเตือนและถามติดตั้ง
    msg = f"โปรแกรมขาดไฟล์จำเป็นต่อไปนี้:\n{', '.join(missing_libs)}\n\nกด OK เพื่อทำการติดตั้งอัตโนมัติ (อาจใช้เวลาสักครู่)"
    result = ctypes.windll.user32.MessageBoxW(0, msg, "Missing Libraries", 0x31) # 0x31 = OK/Cancel + IconExclamation
    
    if result == 1: # OK Clicked
        success = True
        for lib in missing_libs:
            if not install_package(lib):
                success = False
        
        if success:
            ctypes.windll.user32.MessageBoxW(0, "ติดตั้งสำเร็จ! โปรแกรมจะเริ่มทำงานใหม่อีกครั้ง", "Success", 0x40)
            os.execv(sys.executable, ['pythonw'] + sys.argv)
        else:
            show_critical_error("Installation Failed", "ติดตั้งไม่สำเร็จ กรุณารันคำสั่งนี้ใน CMD:\npip install psutil pillow pystray")
            sys.exit(1)
    else:
        sys.exit(0)

# ==========================================
# 🚀 MAIN APPLICATION IMPORTS
# ==========================================
try:
    import tkinter as tk
    from tkinter import scrolledtext, messagebox, filedialog, Toplevel, ttk
    import psutil
    import webbrowser
    
    # Optional Tray Icon
    HAS_TRAY = False
    try:
        import pystray
        from pystray import MenuItem as item
        from PIL import Image, ImageDraw
        HAS_TRAY = True
    except ImportError:
        pass

except Exception as e:
    show_critical_error("Startup Error", f"เกิดข้อผิดพลาดในการโหลด Library:\n{e}")
    sys.exit(1)

# ==========================================
# ⚙️ CONFIGURATION & CONSTANTS
# ==========================================
PROJECT_DIR = Path(__file__).parent.resolve()
PATH_CONFIG_FILE = PROJECT_DIR / ".launcher_data_path.json"

def load_data_root():
    """โหลดเส้นทางข้อมูลจาก config file"""
    default_root = Path.home() / "Documents" / "AI_Studio_Workspace"
    if PATH_CONFIG_FILE.exists():
        try:
            with open(PATH_CONFIG_FILE, 'r', encoding='utf-8') as f:
                config_data = json.load(f)
                custom_path = config_data.get('data_root')
                if custom_path and Path(custom_path).exists():
                    return Path(custom_path)
        except: pass
    return default_root

DOCUMENTS_ROOT = load_data_root()
CONFIG_DIR = DOCUMENTS_ROOT / "Data"
LOGS_DIR = DOCUMENTS_ROOT / "logs"
BACKUPS_DIR = DOCUMENTS_ROOT / "backups"
PROFILES_DIR = CONFIG_DIR / "profiles"
LAUNCHER_CONFIG_FILE = CONFIG_DIR / "launcher_config.json"

COMFY_PORT = 8188
STUDIO_PORT = 8501
SINGLE_INSTANCE_PORT = 65432

THEMES = {
    "dark": {
        "bg": "#1E1E1E", "fg": "#FFFFFF",
        "console_bg": "#121212", "console_fg": "#00FF99",
        "accent": "#007ACC", "danger": "#CE3838", "status_bg": "#252526",
        "error_bg": "#3D1F1F", "error_fg": "#FF6B6B",
        "success": "#00AA00", "warning": "#FF8C00", "card_bg": "#2D2D30"
    },
    "light": {
        "bg": "#F5F5F5", "fg": "#000000",
        "console_bg": "#FFFFFF", "console_fg": "#008000",
        "accent": "#0066CC", "danger": "#CC0000", "status_bg": "#E0E0E0",
        "error_bg": "#FFE6E6", "error_fg": "#CC0000",
        "success": "#00AA00", "warning": "#FF8C00", "card_bg": "#E8E8E8"
    }
}

class SingleInstanceChecker:
    """ป้องกันเปิดโปรแกรมซ้ำ"""
    def __init__(self):
        self.socket = None
        
    def is_running(self):
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.bind(('127.0.0.1', SINGLE_INSTANCE_PORT))
            return False
        except socket.error:
            return True
    
    def cleanup(self):
        if self.socket:
            try:
                self.socket.close()
            except:
                pass

class StudioLauncherUltimate:
    def __init__(self, root):
        self.root = root
        self.root.title("🚀 Studio Ultimate Launcher V9.2 (Stable)")
        self.root.geometry("1200x900")
        
        self._ensure_system_paths()
        self.config = self.load_config()

        # --- 🛠️ AUTO-DETECT STUDIO PATH SYSTEM (Improved) ---
        try:
            _current_studio_path = self.config.get('studio_py_path', '')
            _need_auto_detect = False

            if not _current_studio_path:
                _need_auto_detect = True
            elif not Path(_current_studio_path).exists():
                if not Path(_current_studio_path).is_absolute() and (PROJECT_DIR / _current_studio_path).exists():
                    self.config['studio_py_path'] = str((PROJECT_DIR / _current_studio_path).resolve())
                    self.save_config()
                else:
                    _need_auto_detect = True
            
            if _need_auto_detect:
                _found_path = self._find_nearest_main_py()
                if _found_path and _found_path.exists():
                    self.config['studio_py_path'] = str(_found_path.resolve())
                    self.save_config()
        except Exception as e:
            print(f"Auto-detect error: {e}")
        # ------------------------------------------

        self.current_theme = self.config.get('theme', 'dark')
        self.theme = THEMES.get(self.current_theme, THEMES['dark'])
        
        self.root.configure(bg=self.theme["bg"])
        self.root.protocol('WM_DELETE_WINDOW', self.on_closing)
        
        # Process & Status
        self.comfy_proc = None
        self.studio_proc = None
        self.is_running = False
        self.tray_icon = None
        self.mini_mode = False
        
        # Health Check States
        self.comfy_ready = False
        self.studio_ready = False
        self.comfy_start_time = None
        self.studio_start_time = None
        
        # Variables
        self.auto_restart = tk.BooleanVar(value=self.config.get('auto_restart', False))
        self.minimize_on_start = tk.BooleanVar(value=self.config.get('minimize_on_start', False))
        self.performance_mode = tk.BooleanVar(value=self.config.get('performance_mode', False))
        self.auto_backup = tk.BooleanVar(value=self.config.get('auto_backup', True))
        self.notifications = tk.BooleanVar(value=self.config.get('notifications', True))
        self.keep_alive_on_exit = tk.BooleanVar(value=self.config.get('keep_alive_on_exit', False))
         
        # Queues & Stats
        self.comfy_output_queue = queue.Queue()
        self.studio_output_queue = queue.Queue()
        self.start_time = time.time()
        self.stats = {
            'comfy_restarts': 0, 
            'studio_restarts': 0, 
            'sessions': self.config.get('total_sessions', 0) + 1,
            'total_uptime': self.config.get('total_uptime', 0)
        }
        self.config['total_sessions'] = self.stats['sessions']
        
        # Filter States
        self.filter_level = tk.StringVar(value="All")
        self.filter_source = tk.StringVar(value="All")
        
        # Current Profile
        self.current_profile = self.config.get('current_profile', 'Default')
         
        self.save_config()
        
        # UI & System
        self._create_ui()
        self._setup_keyboard_shortcuts()
        if HAS_TRAY: self._setup_tray()
        self._start_output_processor()
        self._start_resource_monitor()
        self._start_health_checker()
        self._start_uptime_counter()
        self._auto_backup_logs()
        
        self.log_system(f"✨ ระบบเริ่มต้น V9.2 Ultimate (Stable)")
        self.log_system(f"📂 Data: {DOCUMENTS_ROOT}")
        self.log_system(f"🗂️ Logs: {LOGS_DIR}")
        
        if self.config.get('studio_py_path'):
             path_obj = Path(self.config['studio_py_path'])
             if path_obj.exists():
                 self.log_system(f"✅ Auto-selected: {path_obj.name}")
             else:
                 self.log_system(f"⚠️ Studio file not found: {path_obj}")

        # Auto cleanup
        threading.Thread(target=lambda: self._cleanup_old_files(LOGS_DIR, days=7), daemon=True).start()
        threading.Thread(target=lambda: self._cleanup_old_files(BACKUPS_DIR, days=7), daemon=True).start()

    def _ensure_system_paths(self):
        try:
            for path in [DOCUMENTS_ROOT, CONFIG_DIR, LOGS_DIR, BACKUPS_DIR, PROFILES_DIR]:
                path.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            messagebox.showerror("Critical Error", f"Create path failed: {e}")

    def load_config(self):
        default = {
            "comfy_bat_path": "", 
            "studio_py_path": "Home.py", 
            "auto_restart": False, 
            "theme": "dark", 
            "performance_mode": False,
            "current_profile": "Default"
        }
        if LAUNCHER_CONFIG_FILE.exists():
            try:
                with open(LAUNCHER_CONFIG_FILE, 'r', encoding='utf-8') as f:
                    default.update(json.load(f))
            except: pass
        return default

    def save_config(self):
        try:
            self.config.update({
                'auto_restart': self.auto_restart.get(),
                'minimize_on_start': self.minimize_on_start.get(),
                'theme': self.current_theme,
                'performance_mode': self.performance_mode.get(),
                'auto_backup': self.auto_backup.get(),
                'notifications': self.notifications.get(),
                'keep_alive_on_exit': self.keep_alive_on_exit.get(),
                'current_profile': self.current_profile,
                'total_sessions': self.stats['sessions'],
                'total_uptime': self.stats.get('total_uptime', 0)
            })
            with open(LAUNCHER_CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=4, ensure_ascii=False)
        except Exception as e:
            self.show_notification(f"Save Config Error: {e}", "error")

    # ==========================================
    # 🎨 UI CONSTRUCTION
    # ==========================================
    def _create_ui(self):
        # 1. Header with Quick Tools
        head = tk.Frame(self.root, bg=self.theme["card_bg"], relief="raised", bd=2)
        head.pack(fill="x", pady=(0,5), padx=0)
        
        # Left: Title
        title_frame = tk.Frame(head, bg=self.theme["card_bg"])
        title_frame.pack(side="left", padx=20, pady=10)
        tk.Label(title_frame, text="🚀 Studio Ultimate", font=("Segoe UI", 18, "bold"), 
                bg=self.theme["card_bg"], fg=self.theme["fg"]).pack(side="left")
        tk.Label(title_frame, text=" V9.2", font=("Segoe UI", 10), 
                bg=self.theme["card_bg"], fg=self.theme["accent"]).pack(side="left", pady=(8,0))
        
        # Right: Quick Actions
        btn_frame = tk.Frame(head, bg=self.theme["card_bg"])
        btn_frame.pack(side="right", padx=10)
        
        quick_btns = [
            ("⚙️ Settings", self.open_settings),
            ("📊 Profiles", self.open_profiles),
            ("🗂️ Logs", self.open_logs_folder),
            ("📂 Data", self.change_data_folder),
            ("🎨 Theme", self.change_theme),
            ("📏 Mini", self.toggle_mini_mode),
            ("❓ Help", self.show_help)
        ]
        for text, cmd in quick_btns:
            tk.Button(btn_frame, text=text, command=cmd, bg="#444", fg="white", 
                      font=("Segoe UI", 8), relief="flat", padx=6, pady=4).pack(side="left", padx=1)

        # 2. Enhanced Status Bar with Dashboard
        self._create_dashboard()

        # 3. Service Control Cards
        cards_frame = tk.Frame(self.root, bg=self.theme["bg"])
        cards_frame.pack(fill="x", padx=20, pady=10)
        
        # ComfyUI Card (Enhanced)
        self._create_service_card(cards_frame, "ComfyUI", "comfy", "#FFD700", side="left")
        
        # Studio Card (Enhanced)
        self._create_service_card(cards_frame, "Studio", "studio", "#FF69B4", side="right")

        # 4. Notebook Tabs with Filters
        filter_frame = tk.Frame(self.root, bg=self.theme["bg"])
        filter_frame.pack(fill="x", padx=20, pady=(5,0))
        
        tk.Label(filter_frame, text="🔍 Filter:", bg=self.theme["bg"], fg=self.theme["fg"], 
                font=("Segoe UI", 9, "bold")).pack(side="left", padx=5)
        
        tk.Label(filter_frame, text="Level:", bg=self.theme["bg"], fg=self.theme["fg"]).pack(side="left")
        level_combo = ttk.Combobox(filter_frame, textvariable=self.filter_level, 
                                    values=["All", "Info", "Warning", "Error"], width=10, state="readonly")
        level_combo.pack(side="left", padx=5)
        level_combo.bind('<<ComboboxSelected>>', lambda e: self.apply_filters())
        
        tk.Label(filter_frame, text="Source:", bg=self.theme["bg"], fg=self.theme["fg"]).pack(side="left", padx=(10,0))
        source_combo = ttk.Combobox(filter_frame, textvariable=self.filter_source,
                                     values=["All", "ComfyUI", "Studio", "System"], width=10, state="readonly")
        source_combo.pack(side="left", padx=5)
        source_combo.bind('<<ComboboxSelected>>', lambda e: self.apply_filters())
        
        tk.Button(filter_frame, text="🗑️ Clear All", command=self.clear_all_consoles,
                 bg=self.theme["danger"], fg="white", font=("Segoe UI", 8)).pack(side="right", padx=5)

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=20, pady=10)

        # Tabs
        self.log_text = self._create_log_tab("📟 Unified Console", self.theme["console_fg"], show_search=True, show_copy=True)
        self.comfy_text = self._create_log_tab("🎨 ComfyUI", "#FFD700", show_copy=False)
        self.studio_text = self._create_log_tab("🌐 Studio", "#FF69B4", show_copy=False)
        self._create_error_monitor_tab()

        # 5. Main Control Panel
        ctrl_frame = tk.Frame(self.root, bg=self.theme["bg"])
        ctrl_frame.pack(pady=10, fill="x", padx=20)
        
        system_frame = tk.LabelFrame(ctrl_frame, text="⚙️ System Control", bg=self.theme["bg"], 
                                     fg=self.theme["fg"], font=("Segoe UI", 10, "bold"))
        system_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))
        
        tools_frame = tk.LabelFrame(ctrl_frame, text="🛠️ Tools", bg=self.theme["bg"], 
                                    fg=self.theme["fg"], font=("Segoe UI", 10, "bold"))
        tools_frame.pack(side="left", fill="both", expand=True, padx=(5, 0))
        
        b_style = {'font': ("Segoe UI", 9, "bold"), 'width': 12, 'pady': 6, 'relief': 'flat'}
        
        system_btns = [
            ("🚀 Start All", self.start_all, self.theme["accent"]),
            ("🛑 Stop All", self.stop_all, self.theme["danger"]),
            ("🔄 Restart All", self.restart_all, "#FF8C00"),
        ]
        for txt, fn, col in system_btns:
            btn = tk.Button(system_frame, text=txt, command=fn, bg=col, fg="white", **b_style)
            btn.pack(side="left", padx=3, pady=5, fill="x", expand=True)
            self._add_tooltip(btn, f"Shortcut: {self._get_shortcut_hint(txt)}")
        
        tools_btns = [
            ("📝 Export Log", self.export_log, "#4682B4"),
            ("🧹 Clean Junk", self.clean_junk_files, "#FF6B6B"),
        ]
        for txt, fn, col in tools_btns:
            btn = tk.Button(tools_frame, text=txt, command=fn, bg=col, fg="white", **b_style)
            btn.pack(side="left", padx=3, pady=5, fill="x", expand=True)
            self._add_tooltip(btn, f"Shortcut: {self._get_shortcut_hint(txt)}")

    def _get_shortcut_hint(self, btn_text):
        """แสดง keyboard shortcut hint"""
        shortcuts = {
            "Start All": "Ctrl+S",
            "Stop All": "Ctrl+Q",
            "Restart All": "Ctrl+R",
            "Export Log": "Ctrl+E",
            "Logs": "Ctrl+L"
        }
        for key, value in shortcuts.items():
            if key in btn_text:
                return value
        return "N/A"

    def _add_tooltip(self, widget, text):
        """เพิ่ม tooltip เมื่อ hover"""
        def on_enter(e):
            tooltip = tk.Toplevel()
            tooltip.wm_overrideredirect(True)
            tooltip.wm_geometry(f"+{e.x_root+10}+{e.y_root+10}")
            label = tk.Label(tooltip, text=text, background="#FFFFE0", relief="solid", 
                           borderwidth=1, font=("Segoe UI", 8))
            label.pack()
            widget.tooltip = tooltip
        
        def on_leave(e):
            if hasattr(widget, 'tooltip'):
                widget.tooltip.destroy()
                delattr(widget, 'tooltip')
        
        widget.bind('<Enter>', on_enter)
        widget.bind('<Leave>', on_leave)

    def _create_dashboard(self):
        """สร้าง Dashboard แสดงสถิติ"""
        dash_frame = tk.Frame(self.root, bg=self.theme["status_bg"], relief="groove", bd=2)
        dash_frame.pack(fill="x", padx=20, pady=5)
        
        # ซ้าย: Service Status
        left_status = tk.Frame(dash_frame, bg=self.theme["status_bg"])
        left_status.pack(side="left", padx=10, pady=8)
        
        self.lbl_comfy = tk.Label(left_status, text="🔴 ComfyUI: Offline", fg="#FF5555", 
                                  bg=self.theme["status_bg"], font=("Consolas", 10, "bold"))
        self.lbl_comfy.pack(side="left", padx=15)
        
        tk.Label(left_status, text="│", fg="#666", bg=self.theme["status_bg"], 
                font=("Consolas", 12)).pack(side="left", padx=5)
        
        self.lbl_studio = tk.Label(left_status, text="🔴 Studio: Offline", fg="#FF5555",
                                   bg=self.theme["status_bg"], font=("Consolas", 10, "bold"))
        self.lbl_studio.pack(side="left", padx=15)
        
        # กลาง: Uptime & Stats
        mid_status = tk.Frame(dash_frame, bg=self.theme["status_bg"])
        mid_status.pack(side="left", padx=20, pady=8, expand=True)
        
        self.lbl_uptime = tk.Label(mid_status, text="⏱️ Uptime: 00:00:00", fg="#00BFFF",
                                   bg=self.theme["status_bg"], font=("Consolas", 9, "bold"))
        self.lbl_uptime.pack(side="left", padx=10)
        
        tk.Label(mid_status, text="│", fg="#666", bg=self.theme["status_bg"],
                font=("Consolas", 12)).pack(side="left", padx=5)
        
        self.lbl_session = tk.Label(mid_status, text=f"📊 Session #{self.stats['sessions']}", 
                                    fg="#FFD700", bg=self.theme["status_bg"], font=("Consolas", 9, "bold"))
        self.lbl_session.pack(side="left", padx=10)
        
        # ขวา: System Resources
        right_status = tk.Frame(dash_frame, bg=self.theme["status_bg"])
        right_status.pack(side="right", padx=10, pady=8)
        
        self.lbl_ram = tk.Label(right_status, text="💾 RAM: 0MB", fg="#00BFFF",
                               bg=self.theme["status_bg"], font=("Consolas", 9, "bold"))
        self.lbl_ram.pack(side="right", padx=10)
        
        tk.Label(right_status, text="│", fg="#666", bg=self.theme["status_bg"],
                font=("Consolas", 12)).pack(side="right", padx=5)
        
        self.lbl_cpu = tk.Label(right_status, text="⚡ CPU: 0%", fg="#00BFFF",
                               bg=self.theme["status_bg"], font=("Consolas", 9, "bold"))
        self.lbl_cpu.pack(side="right", padx=10)

    def _create_service_card(self, parent, name, key, color, side):
        """สร้าง Service Card พร้อม controls ครบ"""
        card = tk.LabelFrame(parent, text=f"{'🎨' if key=='comfy' else '🌐'} {name} Control",
                             bg=self.theme["card_bg"], fg=color, font=("Segoe UI", 11, "bold"),
                            relief="raised", bd=2)
        if side == "left":
            card.pack(side="left", fill="both", expand=True, padx=(0, 5))
        else:
            card.pack(side="left", fill="both", expand=True, padx=(5, 0))
        
        # Status Label
        status_lbl = tk.Label(card, text="📊 Status: Offline", bg=self.theme["card_bg"],
                             fg="#888", font=("Consolas", 9))
        status_lbl.pack(pady=(5,2))
        setattr(self, f'lbl_{key}_detail', status_lbl)
        
        # Buttons
        btn_frame = tk.Frame(card, bg=self.theme["card_bg"])
        btn_frame.pack(padx=10, pady=10, fill="x")
        
        start_cmd = self.start_comfy_only if key == 'comfy' else self.start_studio_only
        stop_cmd = self.stop_comfy_only if key == 'comfy' else self.stop_studio_only
        restart_cmd = self.restart_comfy_only if key == 'comfy' else self.restart_studio_only
        web_cmd = self.open_comfyui if key == 'comfy' else self.open_browser
        
        btns = [
            ("▶ Start", start_cmd, "#00AA00"),
            ("⏹ Stop", stop_cmd, "#CE3838"),
            ("🔄 Restart", restart_cmd, "#FF8C00"),
            ("🌐 Web", web_cmd, "#9370DB" if key == 'comfy' else "#00AA00")
        ]
        
        for text, cmd, col in btns:
            btn = tk.Button(btn_frame, text=text, command=cmd, bg=col, fg="white",
                          font=("Segoe UI", 9, "bold"), width=8, pady=4)
            btn.pack(side="left", padx=2, fill="x", expand=True)
            if "Web" in text:
                setattr(self, f'btn_{key}_web', btn)
                btn.config(state="disabled")  # ปิดไว้ก่อนจนกว่าจะ ready

    def _create_log_tab(self, title, text_color, show_search=False, show_copy=False):
        """สร้าง log tab"""
        frame = tk.Frame(self.notebook, bg=self.theme["console_bg"])
        self.notebook.add(frame, text=title)
        
        header = tk.Frame(frame, bg=self.theme["status_bg"])
        header.pack(fill="x", padx=2, pady=2)
        
        if show_search:
            tk.Label(header, text="🔍:", bg=self.theme["status_bg"], fg=self.theme["fg"]).pack(side="left", padx=2)
            self.search_entry = tk.Entry(header, width=20, font=("Consolas", 9))
            self.search_entry.pack(side="left", padx=2)
            self.search_entry.bind('<Return>', lambda e: self.search_log())
            self.search_entry.bind('<KeyRelease>', lambda e: self.live_search())
            tk.Button(header, text="Find", command=self.search_log, bg="#666", fg="white",
                     font=("Segoe UI", 7)).pack(side="left", padx=1)

        tk.Button(header, text="🗑️ Clear", command=lambda: self.clear_console(text_area),
                 bg="#555", fg="white", font=("Segoe UI", 8)).pack(side="right", padx=2)
        if show_copy:
            tk.Button(header, text="📋 Copy", command=lambda: self.copy_console_content(text_area),
                      bg=self.theme["accent"], fg="white", font=("Segoe UI", 8, "bold")).pack(side="right", padx=2)

        text_area = scrolledtext.ScrolledText(frame, height=10, bg=self.theme["console_bg"],
                                              fg=text_color, font=("Consolas", 9), relief="flat", state='normal')
        text_area.pack(fill="both", expand=True)
        text_area.tag_config('error', foreground=self.theme["error_fg"], background=self.theme["error_bg"])
        text_area.tag_config('warning', foreground='#FFA500')
        text_area.tag_config('success', foreground='#00FF00')
        text_area.tag_config('highlight', background='yellow', foreground='black')
        return text_area

    def _create_error_monitor_tab(self):
        """Error Monitor Tab"""
        tab = tk.Frame(self.notebook, bg=self.theme["bg"])
        self.notebook.add(tab, text="❌ Error Monitor")
        
        paned = tk.PanedWindow(tab, orient=tk.VERTICAL, bg=self.theme["bg"], sashwidth=4, sashrelief="raised")
        paned.pack(fill="both", expand=True, padx=5, pady=5)
        
        def build_section(title, color_bg, color_fg):
            frame = tk.Frame(paned, bg=color_bg)
            paned.add(frame, height=200)
            
            toolbar = tk.Frame(frame, bg="#3D1F1F")
            toolbar.pack(fill="x")
            
            tk.Label(toolbar, text=title, fg=color_fg, bg="#3D1F1F",
                    font=("Segoe UI", 10, "bold")).pack(side="left", padx=5)
            
            tk.Button(toolbar, text="🗑️ Clear", command=lambda: self.clear_console(txt),
                     bg="#880000", fg="white", font=("Segoe UI", 8)).pack(side="right", padx=2, pady=2)
            tk.Button(toolbar, text="📋 Copy", command=lambda: self.copy_console_content(txt),
                     bg="#CC4400", fg="white", font=("Segoe UI", 8)).pack(side="right", padx=2, pady=2)
            
            txt = scrolledtext.ScrolledText(frame, height=8, bg="#1A0000", fg=color_fg,
                                            font=("Consolas", 10), relief="flat")
            txt.pack(fill="both", expand=True)
            return txt

        self.comfy_error_text = build_section("🔥 ComfyUI Errors", "#2B0000", "#FF8888")
        self.studio_error_text = build_section("🔥 Studio Errors", "#2B0000", "#FF69B4")

    # ==========================================
    # 🔑 KEYBOARD SHORTCUTS
    # ==========================================
    def _setup_keyboard_shortcuts(self):
        """ตั้งค่า keyboard shortcuts"""
        shortcuts = {
            '<Control-s>': self.start_all,
            '<Control-q>': self.stop_all,
            '<Control-r>': self.restart_all,
            '<Control-e>': self.export_log,
            '<Control-l>': self.open_logs_folder,
            '<F1>': self.show_help,
            '<F5>': self.refresh_ui
        }
        
        for key, cmd in shortcuts.items():
            self.root.bind(key, lambda e, c=cmd: c())
        
        self.log_system("⌨️ Keyboard shortcuts enabled")

    def refresh_ui(self):
        """รีเฟรช UI"""
        self.log_system("🔄 Refreshing UI...")
        self.root.update()
        self.show_notification("✅ UI Refreshed", "success")

    # ==========================================
    # 🏥 HEALTH CHECK SYSTEM
    # ==========================================
    def _start_health_checker(self):
        """ตรวจสอบสุขภาพของ services"""
        def check():
            while True:
                time.sleep(2)
                
                # Check ComfyUI
                if self.comfy_proc and not self.comfy_ready:
                    if self.check_port(COMFY_PORT):
                        self.comfy_ready = True
                        startup_time = time.time() - self.comfy_start_time if self.comfy_start_time else 0
                        self.lbl_comfy.config(text="🟢 ComfyUI: Ready", fg="#00FF00")
                        self.lbl_comfy_detail.config(text=f"✅ Ready ({startup_time:.1f}s)", fg="#00FF00")
                        self.btn_comfy_web.config(state="normal")
                        self.log_system(f"✅ ComfyUI is ready! (Startup: {startup_time:.1f}s)")
                        self.show_notification(f"✅ ComfyUI Ready ({startup_time:.1f}s)", "success")
                
                # Check Studio
                if self.studio_proc and not self.studio_ready:
                    if self.check_port(STUDIO_PORT):
                        self.studio_ready = True
                        startup_time = time.time() - self.studio_start_time if self.studio_start_time else 0
                        self.lbl_studio.config(text="🟢 Studio: Ready", fg="#00FF00")
                        self.lbl_studio_detail.config(text=f"✅ Ready ({startup_time:.1f}s)", fg="#00FF00")
                        self.btn_studio_web.config(state="normal")
                        self.log_system(f"✅ Studio is ready! (Startup: {startup_time:.1f}s)")
                        self.show_notification(f"✅ Studio Ready ({startup_time:.1f}s)", "success")
                
                # Reset ready state if process died
                if not self.comfy_proc and self.comfy_ready:
                    self.comfy_ready = False
                if not self.studio_proc and self.studio_ready:
                    self.studio_ready = False
        
        threading.Thread(target=check, daemon=True).start()

    # ==========================================
    # 📊 UPTIME COUNTER
    # ==========================================
    def _start_uptime_counter(self):
        """นับเวลาที่โปรแกรมทำงาน"""
        def count():
            while True:
                uptime = int(time.time() - self.start_time)
                hours = uptime // 3600
                minutes = (uptime % 3600) // 60
                seconds = uptime % 60
                self.lbl_uptime.config(text=f"⏱️ Uptime: {hours:02d}:{minutes:02d}:{seconds:02d}")
                time.sleep(1)
        
        threading.Thread(target=count, daemon=True).start()

    # ==========================================
    # 🔍 SEARCH & FILTER
    # ==========================================
    def live_search(self):
        """ค้นหาแบบ real-time"""
        term = self.search_entry.get()
        if not term:
            self.log_text.tag_remove('highlight', '1.0', tk.END)
            return
        
        self.log_text.tag_remove('highlight', '1.0', tk.END)
        pos = '1.0'
        while True:
            pos = self.log_text.search(term, pos, tk.END, nocase=True)
            if not pos: break
            end = f"{pos}+{len(term)}c"
            self.log_text.tag_add('highlight', pos, end)
            pos = end

    def apply_filters(self):
        """กรอง log ตาม level และ source"""
        level = self.filter_level.get()
        source = self.filter_source.get()
        self.log_system(f"🔍 Filter: Level={level}, Source={source}")

    def search_log(self):
        """ค้นหา log"""
        term = self.search_entry.get()
        if not term: return
        
        self.log_text.tag_remove('highlight', '1.0', tk.END)
        pos = '1.0'
        count = 0
        while True:
            pos = self.log_text.search(term, pos, tk.END, nocase=True)
            if not pos: break
            end = f"{pos}+{len(term)}c"
            self.log_text.tag_add('highlight', pos, end)
            self.log_text.see(pos)
            pos = end
            count += 1
        
        self.show_notification(f"🔍 Found {count} matches", "info")

    def clear_all_consoles(self):
        """ล้าง console ทั้งหมด"""
        if messagebox.askyesno("Clear All", "ล้าง log ทั้งหมด?"):
            for widget in [self.log_text, self.comfy_text, self.studio_text, 
                          self.comfy_error_text, self.studio_error_text]:
                widget.delete('1.0', tk.END)
            self.log_system("🗑️ All consoles cleared")

    # ==========================================
    # 📁 PROFILE MANAGEMENT
    # ==========================================
    def open_profiles(self):
        """จัดการ Config Profiles"""
        win = Toplevel(self.root)
        win.title("📊 Config Profiles")
        win.geometry("600x500")
        win.configure(bg=self.theme["bg"])
        win.transient(self.root)
        win.grab_set()
        
        # Center window
        win.update_idletasks()
        x = (win.winfo_screenwidth() // 2) - (600 // 2)
        y = (win.winfo_screenheight() // 2) - (500 // 2)
        win.geometry(f"600x500+{x}+{y}")
        
        tk.Label(win, text="📊 Configuration Profiles", bg=self.theme["bg"], fg=self.theme["fg"],
                font=("Segoe UI", 14, "bold")).pack(pady=20)
        
        # List of profiles
        profiles_frame = tk.Frame(win, bg=self.theme["bg"])
        profiles_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        tk.Label(profiles_frame, text="Available Profiles:", bg=self.theme["bg"],
                fg=self.theme["fg"], font=("Segoe UI", 10, "bold")).pack(anchor="w")
        
        # Listbox
        list_frame = tk.Frame(profiles_frame, bg=self.theme["bg"])
        list_frame.pack(fill="both", expand=True, pady=5)
        
        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side="right", fill="y")
        
        profile_listbox = tk.Listbox(list_frame, yscrollcommand=scrollbar.set,
                                     bg=self.theme["console_bg"], fg=self.theme["fg"],
                                     font=("Consolas", 10), height=15)
        profile_listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=profile_listbox.yview)
        
        # Load profiles
        def load_profiles():
            profile_listbox.delete(0, tk.END)
            profiles = self._get_available_profiles()
            for p in profiles:
                prefix = "⭐ " if p == self.current_profile else "   "
                profile_listbox.insert(tk.END, f"{prefix}{p}")
        
        load_profiles()
        
        # Buttons
        btn_frame = tk.Frame(win, bg=self.theme["bg"])
        btn_frame.pack(pady=10)
        
        def switch_profile():
            sel = profile_listbox.curselection()
            if not sel: return
            
            profile_name = profile_listbox.get(sel[0]).strip().replace("⭐ ", "").replace("   ", "")
            if self._load_profile(profile_name):
                self.current_profile = profile_name
                self.save_config()
                self.show_notification(f"✅ Switched to: {profile_name}", "success")
                load_profiles()
        
        def new_profile():
            name = tk.simpledialog.askstring("New Profile", "Profile Name:", parent=win)
            if name:
                if self._save_profile(name):
                    self.show_notification(f"✅ Created: {name}", "success")
                    load_profiles()
        
        def delete_profile():
            sel = profile_listbox.curselection()
            if not sel: return
            
            profile_name = profile_listbox.get(sel[0]).strip().replace("⭐ ", "").replace("   ", "")
            if profile_name == "Default":
                messagebox.showwarning("Cannot Delete", "Cannot delete Default profile", parent=win)
                return
            
            if messagebox.askyesno("Confirm", f"Delete profile '{profile_name}'?", parent=win):
                profile_file = PROFILES_DIR / f"{profile_name}.json"
                if profile_file.exists():
                    profile_file.unlink()
                    self.show_notification(f"🗑️ Deleted: {profile_name}", "success")
                    load_profiles()
        
        tk.Button(btn_frame, text="✅ Switch To", command=switch_profile,
                 bg=self.theme["accent"], fg="white", width=12).pack(side="left", padx=5)
        tk.Button(btn_frame, text="➕ New", command=new_profile,
                  bg="#00AA00", fg="white", width=12).pack(side="left", padx=5)
        tk.Button(btn_frame, text="🗑️ Delete", command=delete_profile,
                 bg=self.theme["danger"], fg="white", width=12).pack(side="left", padx=5)
        tk.Button(btn_frame, text="❌ Close", command=win.destroy,
                 bg="#666", fg="white", width=12).pack(side="left", padx=5)

    def _get_available_profiles(self):
        """รายชื่อ profiles ที่มี"""
        profiles = ["Default"]
        if PROFILES_DIR.exists():
            for file in PROFILES_DIR.glob("*.json"):
                profiles.append(file.stem)
        return sorted(set(profiles))

    def _save_profile(self, name):
        """บันทึก profile ปัจจุบัน"""
        try:
            profile_file = PROFILES_DIR / f"{name}.json"
            profile_data = {
                'comfy_bat_path': self.config.get('comfy_bat_path', ''),
                'studio_py_path': self.config.get('studio_py_path', ''),
                'auto_restart': self.auto_restart.get(),
                'performance_mode': self.performance_mode.get(),
            }
            with open(profile_file, 'w', encoding='utf-8') as f:
                json.dump(profile_data, f, indent=4)
            self.log_system(f"💾 Saved profile: {name}")
            return True
        except Exception as e:
            self.log_system(f"❌ Save profile error: {e}")
            return False

    def _load_profile(self, name):
        """โหลด profile"""
        try:
            if name == "Default":
                return True
            
            profile_file = PROFILES_DIR / f"{name}.json"
            if not profile_file.exists():
                return False
            
            with open(profile_file, 'r', encoding='utf-8') as f:
                profile_data = json.load(f)
            
            self.config['comfy_bat_path'] = profile_data.get('comfy_bat_path', '')
            self.config['studio_py_path'] = profile_data.get('studio_py_path', '')
            self.auto_restart.set(profile_data.get('auto_restart', False))
            self.performance_mode.set(profile_data.get('performance_mode', False))
            
            self.log_system(f"📂 Loaded profile: {name}")
            return True
        except Exception as e:
            self.log_system(f"❌ Load profile error: {e}")
            return False

    # ==========================================
    # ❓ HELP SYSTEM
    # ==========================================
    def show_help(self):
        """แสดง Help Dialog"""
        win = Toplevel(self.root)
        win.title("❓ Help & Shortcuts")
        win.geometry("700x600")
        win.configure(bg=self.theme["bg"])
        win.transient(self.root)
        
        # Center
        win.update_idletasks()
        x = (win.winfo_screenwidth() // 2) - (700 // 2)
        y = (win.winfo_screenheight() // 2) - (600 // 2)
        win.geometry(f"700x600+{x}+{y}")
        
        tk.Label(win, text="❓ Help & Keyboard Shortcuts", bg=self.theme["bg"],
                fg=self.theme["fg"], font=("Segoe UI", 16, "bold")).pack(pady=20)
        
        help_text = scrolledtext.ScrolledText(win, bg=self.theme["console_bg"],
                                              fg=self.theme["console_fg"], font=("Consolas", 10),
                                              wrap="word")
        help_text.pack(fill="both", expand=True, padx=20, pady=10)
        
        help_content = """
🚀 AI Studio Launcher V9.2 Ultimate Edition
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📌 KEYBOARD SHORTCUTS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Ctrl + S        🚀 Start All Services
Ctrl + Q        🛑 Stop All Services
Ctrl + R        🔄 Restart All Services
Ctrl + E        📝 Export Log
Ctrl + L        🗂️ Open Logs Folder
F1              ❓ Show This Help
F5              🔄 Refresh UI

📊 FEATURES:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ Health Check       - Auto-detect when services are ready
✅ Dashboard          - Real-time stats & uptime counter
✅ Restart Individual - Restart ComfyUI/Studio separately
✅ Keyboard Shortcuts - Quick access to common actions
✅ Search & Filter    - Find logs easily with filters
✅ Config Profiles    - Save/Load different configurations
✅ Smart Notifications- Tooltip hints on buttons
✅ Auto-Detect Home   - Automatically finds Home.py
✅ Crash Reporter     - Detect and install missing libraries

🎯 QUICK GUIDE:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. First Time Setup:
   - The launcher will automatically find Home.py
   - You only need to set ComfyUI (.bat) path in Settings
   - Click "⚙️ Settings" to verify

2. Start Services:
   - Individual: Click ▶ in service card
   - All: Press Ctrl+S or click "🚀 Start All"
   
3. Monitor Status:
   - 🔴 Offline → 🟡 Starting → 🟢 Ready
   - Green = Click 🌐 Web to open interface

🔗 FOLDERS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Data:    {DOCUMENTS_ROOT}
Logs:    {LOGS_DIR}
Backups: {BACKUPS_DIR}
Profiles: {PROFILES_DIR}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Version: 9.2 Ultimate Edition
Made with ❤️ for efficient AI workflow
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        """.format(DOCUMENTS_ROOT=DOCUMENTS_ROOT, LOGS_DIR=LOGS_DIR,
                   BACKUPS_DIR=BACKUPS_DIR, PROFILES_DIR=PROFILES_DIR)
        
        help_text.insert('1.0', help_content)
        help_text.config(state='disabled')
        
        tk.Button(win, text="✅ Got It!", command=win.destroy,
                 bg=self.theme["accent"], fg="white", font=("Segoe UI", 10, "bold"),
                 width=20, pady=8).pack(pady=10)

    # ==========================================
    # ⚙️ LOGIC & PROCESSES
    # ==========================================
    def _start_output_processor(self):
        IGNORE_ERRORS = [
            "backend triton", 
            "input redirection is not supported", 
            "xformers",
            "no module named 'triton'"
        ]

        def process():
            while True:
                try:
                    # ComfyUI Processor
                    while not self.comfy_output_queue.empty():
                        line = self.comfy_output_queue.get_nowait()
                        ts = time.strftime('%H:%M:%S')
                        
                        is_err = any(x in line.lower() for x in ['error', 'exception', 'traceback', 'failed'])
                        is_ignored = any(x in line.lower() for x in IGNORE_ERRORS)
                        
                        # Apply filters
                        should_show = True
                        if self.filter_source.get() not in ["All", "ComfyUI"]:
                            should_show = False
                        if self.filter_level.get() == "Error" and not is_err:
                            should_show = False
                        elif self.filter_level.get() == "Warning" and not ('warn' in line.lower()):
                            should_show = False
                        
                        if is_err and not is_ignored:
                            self.comfy_text.insert(tk.END, f"[{ts}] {line}\n", 'error')
                            if should_show:
                                self.log_text.insert(tk.END, f"[{ts}] ❌ [Comfy] {line}\n", 'error')
                            self.comfy_error_text.insert(tk.END, f"[{ts}] {line}\n") 
                            self.comfy_error_text.see(tk.END)
                        else:
                            tag = 'warning' if is_ignored else None
                            self.comfy_text.insert(tk.END, f"[{ts}] {line}\n", tag)
                            if should_show:
                                self.log_text.insert(tk.END, f"[{ts}] [Comfy] {line}\n", tag)
                        
                        self.comfy_text.see(tk.END)
                        self.log_text.see(tk.END)

                    # Studio Processor
                    while not self.studio_output_queue.empty():
                        line = self.studio_output_queue.get_nowait()
                        ts = time.strftime('%H:%M:%S')
                        
                        is_err = any(x in line.lower() for x in ['error', 'exception', 'traceback', 'failed'])
                        is_ignored = any(x in line.lower() for x in IGNORE_ERRORS)
                        
                        # Apply filters
                        should_show = True
                        if self.filter_source.get() not in ["All", "Studio"]:
                            should_show = False
                        if self.filter_level.get() == "Error" and not is_err:
                            should_show = False
                        elif self.filter_level.get() == "Warning" and not ('warn' in line.lower()):
                            should_show = False
                        
                        if is_err and not is_ignored:
                            self.studio_text.insert(tk.END, f"[{ts}] {line}\n", 'error')
                            if should_show:
                                self.log_text.insert(tk.END, f"[{ts}] ❌ [Studio] {line}\n", 'error')
                            self.studio_error_text.insert(tk.END, f"[{ts}] {line}\n") 
                            self.studio_error_text.see(tk.END)
                        else:
                            tag = 'warning' if is_ignored else None
                            self.studio_text.insert(tk.END, f"[{ts}] {line}\n", tag)
                            if should_show:
                                self.log_text.insert(tk.END, f"[{ts}] [Studio] {line}\n", tag)
                            
                        self.studio_text.see(tk.END)
                        self.log_text.see(tk.END)

                    time.sleep(0.1)
                except: pass
        threading.Thread(target=process, daemon=True).start()

    def start_all(self):
        if self.is_running: return self.show_notification("⚠️ Already Running!", "warning")
        if not self.config.get('comfy_bat_path'): return self.open_settings()
        
        self.is_running = True
        self.log_system("🚀 Starting All Services...")
        
        threading.Thread(target=self._start_comfyui, daemon=True).start()
        time.sleep(2)
        threading.Thread(target=self._start_studio, daemon=True).start()
        if self.minimize_on_start.get(): self.root.iconify()

    def stop_all(self):
        self.is_running = False
        self.log_system("🛑 Stopping All Services...")
        if self.studio_proc: self._safe_kill_process(self.studio_proc)
        if self.comfy_proc: self._safe_kill_process(self.comfy_proc)
        self.lbl_comfy.config(text="🔴 Offline", fg="#FF5555")
        self.lbl_studio.config(text="🔴 Offline", fg="#FF5555")
        self.lbl_comfy_detail.config(text="📊 Status: Offline", fg="#888")
        self.lbl_studio_detail.config(text="📊 Status: Offline", fg="#888")
        self.btn_comfy_web.config(state="disabled")
        self.btn_studio_web.config(state="disabled")
        self.show_notification("✅ All Services Stopped", "success")

    def _start_comfyui(self):
        try:
            bat_path = self.config['comfy_bat_path']
            self.comfy_start_time = time.time()
            self.comfy_ready = False
            
            self.lbl_comfy.config(text="🟡 Starting...", fg="#FFAA00")
            self.lbl_comfy_detail.config(text="🔄 Starting up...", fg="#FFAA00")
            
            self.comfy_proc = subprocess.Popen([bat_path], cwd=os.path.dirname(bat_path),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                bufsize=1, universal_newlines=True, encoding='utf-8', errors='replace',
                creationflags=subprocess.CREATE_NO_WINDOW)
            threading.Thread(target=self._read_output, args=(self.comfy_proc, self.comfy_output_queue), daemon=True).start()
            threading.Thread(target=self._monitor_proc, args=('comfy',), daemon=True).start()
        except Exception as e:
            self.log_system(f"❌ ComfyUI Start Error: {e}")
            self.lbl_comfy.config(text="🔴 Error", fg="#FF5555")
            self.lbl_comfy_detail.config(text=f"❌ Error: {e}", fg="#FF5555")

    def _start_studio(self):
        try:
            path = self.config['studio_py_path']
            # Additional check if path is valid
            if not path or not Path(path).exists():
                path = str(self._find_nearest_main_py())
                self.config['studio_py_path'] = path
                self.save_config() # Auto-save if found late
            
            self.studio_start_time = time.time()
            self.studio_ready = False
            
            self.lbl_studio.config(text="🟡 Starting...", fg="#FFAA00")
            self.lbl_studio_detail.config(text="🔄 Starting up...", fg="#FFAA00")
            
            cmd = [sys.executable, "-m", "streamlit", "run", path, "--server.port", str(STUDIO_PORT),
                   "--server.headless", "true", "--server.address", "127.0.0.1",
                   "--browser.gatherUsageStats", "false"]
            env = os.environ.copy(); env["PYTHONIOENCODING"] = "utf-8"
            
            self.studio_proc = subprocess.Popen(cmd, cwd=os.path.dirname(path) or os.getcwd(),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                bufsize=1, universal_newlines=True, encoding='utf-8', errors='replace', env=env,
                creationflags=subprocess.CREATE_NO_WINDOW)
            threading.Thread(target=self._read_output, args=(self.studio_proc, self.studio_output_queue), daemon=True).start()
            threading.Thread(target=self._monitor_proc, args=('studio',), daemon=True).start()
        except Exception as e:
            self.log_system(f"❌ Studio Start Error: {e}")
            self.lbl_studio.config(text="🔴 Error", fg="#FF5555")
            self.lbl_studio_detail.config(text=f"❌ Error: {e}", fg="#FF5555")

    def _read_output(self, proc, q):
        try:
            for line in iter(proc.stdout.readline, ''):
                if line: q.put(line.rstrip())
        except: pass

    def _monitor_proc(self, name):
        while self.is_running:
            time.sleep(5)
            proc = self.comfy_proc if name == 'comfy' else self.studio_proc
            lbl = self.lbl_comfy if name == 'comfy' else self.lbl_studio
            lbl_detail = self.lbl_comfy_detail if name == 'comfy' else self.lbl_studio_detail
            
            if proc and proc.poll() is not None:
                lbl.config(text="🟡 Stopped", fg="#FFAA00")
                lbl_detail.config(text="⚠️ Process terminated", fg="#FFAA00")
                
                if self.auto_restart.get():
                    self.log_system(f"🔄 Auto-restarting {name}...")
                    time.sleep(1)
                    if name == 'comfy':
                        self.stats['comfy_restarts'] += 1
                        self._start_comfyui()
                    else:
                        self.stats['studio_restarts'] += 1
                        self._start_studio()
                else:
                    break

    def _safe_kill_process(self, proc):
        if not proc: return
        try:
            parent = psutil.Process(proc.pid)
            children = parent.children(recursive=True)
            for child in children:
                if not any(x in child.name().lower() for x in ['chrome','firefox','edge','opera']):
                    child.terminate()
            _, alive = psutil.wait_procs(children, timeout=1)
            for p in alive: p.kill()
            parent.kill()
        except: pass

    def restart_all(self):
        self.stop_all()
        time.sleep(2)
        self.start_all()

    # Individual Controls
    def start_comfy_only(self):
        if self.comfy_proc:
            self.show_notification("⚠️ ComfyUI Already Running", "warning")
            return
        if not self.config.get('comfy_bat_path'):
            self.show_notification("❌ Set ComfyUI Path First", "error")
            self.open_settings()
            return
        self.log_system("🚀 Starting ComfyUI...")
        threading.Thread(target=self._start_comfyui, daemon=True).start()

    def stop_comfy_only(self):
        if not self.comfy_proc:
            self.show_notification("⚠️ ComfyUI Not Running", "warning")
            return
        self.log_system("🛑 Stopping ComfyUI...")
        self._safe_kill_process(self.comfy_proc)
        self.comfy_proc = None
        self.comfy_ready = False
        self.lbl_comfy.config(text="🔴 Offline", fg="#FF5555")
        self.lbl_comfy_detail.config(text="📊 Status: Offline", fg="#888")
        self.btn_comfy_web.config(state="disabled")
        self.show_notification("✅ ComfyUI Stopped", "success")

    def restart_comfy_only(self):
        self.stop_comfy_only()
        time.sleep(1)
        self.start_comfy_only()

    def start_studio_only(self):
        if self.studio_proc:
            self.show_notification("⚠️ Studio Already Running", "warning")
            return
        self.log_system("🚀 Starting Studio...")
        threading.Thread(target=self._start_studio, daemon=True).start()

    def stop_studio_only(self):
        if not self.studio_proc:
            self.show_notification("⚠️ Studio Not Running", "warning")
            return
        self.log_system("🛑 Stopping Studio...")
        self._safe_kill_process(self.studio_proc)
        self.studio_proc = None
        self.studio_ready = False
        self.lbl_studio.config(text="🔴 Offline", fg="#FF5555")
        self.lbl_studio_detail.config(text="📊 Status: Offline", fg="#888")
        self.btn_studio_web.config(state="disabled")
        self.show_notification("✅ Studio Stopped", "success")

    def restart_studio_only(self):
        self.stop_studio_only()
        time.sleep(1)
        self.start_studio_only()

    # ==========================================
    # 🔧 UTILITIES
    # ==========================================
    def _find_nearest_main_py(self):
        search_paths = [PROJECT_DIR, PROJECT_DIR/"app", PROJECT_DIR/"src"]
        target_files = ['Home.py', 'main.py', 'app.py']
        
        for f in search_paths:
            if f.exists():
                for n in target_files:
                    if (f/n).exists(): 
                        return (f/n).resolve()
        return PROJECT_DIR / "Home.py"

    def _start_resource_monitor(self):
        def monitor():
            while True:
                try:
                    cpu = psutil.cpu_percent(1)
                    ram_mb = psutil.virtual_memory().used//(1024**2)
                    
                    self.lbl_cpu.config(text=f"⚡ CPU: {cpu:.1f}%")
                    self.lbl_ram.config(text=f"💾 RAM: {ram_mb}MB")
                except: pass
                time.sleep(2)
        threading.Thread(target=monitor, daemon=True).start()

    def _auto_backup_logs(self):
        def backup():
            while True:
                time.sleep(3600)
                if self.auto_backup.get():
                    try:
                        timestamp = datetime.now().strftime('%Y%m%d_%H')
                        backup_file = BACKUPS_DIR / f"auto_backup_{timestamp}.txt"
                        with open(backup_file, 'w', encoding='utf-8') as file:
                            file.write(self.log_text.get('1.0', tk.END))
                        
                        self._cleanup_old_files(BACKUPS_DIR, days=7)
                    except:
                        pass
        threading.Thread(target=backup, daemon=True).start()
    
    def _cleanup_old_files(self, folder, days=7):
        try:
            now = time.time()
            cutoff = now - (days * 86400)
            
            for file_path in folder.glob("*.txt"):
                if file_path.stat().st_mtime < cutoff:
                    file_path.unlink()
                    self.log_system(f"🗑️ Deleted old file: {file_path.name}")
        except Exception as e:
            self.log_system(f"⚠️ Cleanup error: {e}")

    def open_browser(self):
        if self.studio_ready:
            webbrowser.open(f"http://localhost:{STUDIO_PORT}")
        else:
            self.show_notification("⏳ Studio Loading...", "warning")
    
    def open_comfyui(self):
        if self.comfy_ready:
            webbrowser.open(f"http://localhost:{COMFY_PORT}")
        else:
            self.show_notification("⏳ ComfyUI Loading...", "warning")
    
    def check_port(self, port):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            return s.connect_ex(('localhost', port)) == 0
    
    def log_system(self, msg):
        try:
            ts = time.strftime('%H:%M:%S')
            self.log_text.insert(tk.END, f"[{ts}] ⚡ {msg}\n", 'success')
            self.log_text.see(tk.END)
        except: pass
    
    def copy_console_content(self, widget):
        self.root.clipboard_clear()
        self.root.clipboard_append(widget.get('1.0', tk.END))
        self.show_notification("📋 Copied!", "success")
    
    def clear_console(self, widget):
        widget.delete('1.0', tk.END)
    
    def show_notification(self, msg, level="info"):
        if not self.notifications.get(): return
        try:
            colors = {"info": "#007ACC", "success": "#00AA00", "warning": "#FF8C00", "error": "#CE3838"}
            top = Toplevel(self.root); top.overrideredirect(True)
            top.configure(bg=colors.get(level))
            w = self.root.winfo_screenwidth()
            top.geometry(f"320x70+{w-340}+50")
            
            icons = {"info": "ℹ️", "success": "✅", "warning": "⚠️", "error": "❌"}
            icon_label = tk.Label(top, text=icons.get(level, "ℹ️"), bg=colors.get(level),
                                font=("Segoe UI", 20))
            icon_label.pack(side="left", padx=10)
            
            tk.Label(top, text=msg, bg=colors.get(level), fg="white",
                    font=("Segoe UI", 10, "bold"), wraplength=240, justify="left").pack(side="left", expand=True, fill="both")
            
            top.after(3000, top.destroy)
        except: pass

    # Settings
    def open_settings(self):
        if hasattr(self, 'settings_window') and self.settings_window and self.settings_window.winfo_exists():
            self.settings_window.lift()
            self.settings_window.focus_force()
            return
        
        win = Toplevel(self.root)
        win.title("⚙️ Settings")
        win.geometry("550x550")
        win.configure(bg=self.theme["bg"])
        
        win.transient(self.root)
        win.grab_set()
        
        win.update_idletasks()
        x = (win.winfo_screenwidth() // 2) - (550 // 2)
        y = (win.winfo_screenheight() // 2) - (550 // 2)
        win.geometry(f"550x550+{x}+{y}")
        
        self.settings_window = win
        
        def on_close():
            self.settings_window = None
            win.destroy()
        win.protocol("WM_DELETE_WINDOW", on_close)
        
        frame = tk.Frame(win, bg=self.theme["bg"])
        frame.pack(padx=20, pady=20, fill="both", expand=True)
        
        def row(txt, var=None, cmd=None):
            if var:
                tk.Checkbutton(frame, text=txt, variable=var, bg=self.theme["bg"],
                              fg=self.theme["fg"], selectcolor="#444",
                              font=("Segoe UI", 10)).pack(anchor="w", pady=5)
            elif cmd:
                tk.Button(frame, text=txt, command=cmd, bg=self.theme["accent"],
                         fg="white", font=("Segoe UI", 9)).pack(fill="x", pady=5)
            else:
                tk.Label(frame, text=txt, bg=self.theme["bg"], fg=self.theme["fg"],
                        font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(15,5))
        
        row("📁 ComfyUI Path (.bat):")
        e_comfy_frame = tk.Frame(frame, bg=self.theme["bg"])
        e_comfy_frame.pack(fill="x", pady=5)
        e_comfy = tk.Entry(e_comfy_frame, width=40, font=("Consolas", 9))
        e_comfy.insert(0, self.config['comfy_bat_path'])
        e_comfy.pack(side="left", fill="x", expand=True)
        tk.Button(e_comfy_frame, text="📂 Browse", command=lambda: self._browse(e_comfy),
                 bg=self.theme["accent"], fg="white", font=("Segoe UI", 9)).pack(side="right", padx=(5,0))
        
        row("📁 Studio Path (.py):")
        e_studio_frame = tk.Frame(frame, bg=self.theme["bg"])
        e_studio_frame.pack(fill="x", pady=5)
        e_studio = tk.Entry(e_studio_frame, width=40, font=("Consolas", 9))
        e_studio.insert(0, self.config['studio_py_path'])
        e_studio.pack(side="left", fill="x", expand=True)
        tk.Button(e_studio_frame, text="📂 Browse", command=lambda: self._browse(e_studio),
                 bg=self.theme["accent"], fg="white", font=("Segoe UI", 9)).pack(side="right", padx=(5,0))
        
        row("⚙️ Options:")
        row("🔄 Auto Restart เมื่อโปรแกรมหยุด", self.auto_restart)
        row("📏 Minimize เมื่อเริ่มระบบ", self.minimize_on_start)
        row("⚡ Performance Mode", self.performance_mode)
        row("💾 Auto Backup Logs", self.auto_backup)
        row("🔔 Show Notifications", self.notifications)
        
        def save():
            comfy_path = e_comfy.get().strip()
            studio_path = e_studio.get().strip()
            
            errors = []
            if comfy_path and not os.path.exists(comfy_path):
                errors.append(f"❌ ComfyUI path not found:\n{comfy_path}")
            if studio_path and not os.path.exists(studio_path):
                errors.append(f"❌ Studio path not found:\n{studio_path}")
            
            if errors:
                messagebox.showerror("Invalid Path", "\n\n".join(errors), parent=win)
                return
            
            self.config['comfy_bat_path'] = comfy_path
            self.config['studio_py_path'] = studio_path
            self.save_config()
            self.show_notification("✅ Settings Saved!", "success")
            on_close()
        
        btn_frame = tk.Frame(frame, bg=self.theme["bg"])
        btn_frame.pack(side="bottom", pady=20)
        
        tk.Button(btn_frame, text="💾 Save", command=save, bg=self.theme["success"],
                 fg="white", width=15, font=("Segoe UI", 10, "bold"), pady=8).pack(side="left", padx=5)
        tk.Button(btn_frame, text="❌ Cancel", command=on_close, bg=self.theme["danger"],
                 fg="white", width=15, font=("Segoe UI", 10), pady=8).pack(side="left", padx=5)

    def _browse(self, entry):
        f = filedialog.askopenfilename()
        if f: entry.delete(0, tk.END); entry.insert(0, f)

    def clean_junk_files(self):
        if messagebox.askyesno("Clean Junk", "Delete __pycache__ folders?"):
            n = 0
            for r, d, f in os.walk(PROJECT_DIR):
                if "__pycache__" in d:
                    shutil.rmtree(Path(r)/"__pycache__")
                    n+=1
            self.log_system(f"🧹 Cleaned {n} folders")
            self.show_notification(f"🧹 Cleaned {n} folders", "success")

    def change_data_folder(self):
        try:
            self._open_folder(DOCUMENTS_ROOT)
            self.show_notification(f"📂 Opened: {DOCUMENTS_ROOT.name}", "success")
        except Exception as e:
            messagebox.showerror("Error", f"Cannot open folder:\n{e}")
    
    def open_logs_folder(self):
        try:
            self._open_folder(LOGS_DIR)
            self.show_notification("🗂️ Opened Logs Folder", "success")
        except Exception as e:
            messagebox.showerror("Error", f"Cannot open folder:\n{e}")
    
    def change_theme(self):
        self.current_theme = "light" if self.current_theme == "dark" else "dark"
        self.theme = THEMES[self.current_theme]
        self.save_config()
        self.show_notification("🎨 Theme Changed (Restart Required)", "info")
    
    def toggle_mini_mode(self):
        self.mini_mode = not self.mini_mode
        if self.mini_mode:
            self.root.geometry("450x250")
            self.notebook.pack_forget()
        else:
            self.root.geometry("1200x900")
            self.notebook.pack(fill="both", expand=True, padx=20, pady=10)

    def export_log(self):
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            log_file = LOGS_DIR / f"launcher_log_{timestamp}.txt"
            
            with open(log_file, 'w', encoding='utf-8') as file:
                file.write(self.log_text.get('1.0', tk.END))
            
            self.show_notification(f"✅ Saved: {log_file.name}", "success")
            self.log_system(f"📝 Exported log to: {log_file}")
            self._open_folder(LOGS_DIR)
        except Exception as e:
            self.show_notification(f"❌ Export failed: {e}", "error")

    def _open_folder(self, path):
        if sys.platform=='win32':
            os.startfile(path)
        else:
            subprocess.run(['xdg-open', path])

    def _setup_tray(self):
        if not HAS_TRAY: return
        try:
            icon = pystray.Icon("Launcher", Image.new('RGB', (64,64), 'blue'), "Launcher V9.2",
                            (item('Show', self.show_window, default=True), item('Exit', self.quit_app)))
            threading.Thread(target=icon.run, daemon=True).start()
            self.tray_icon = icon
        except: pass

    def on_closing(self):
        self.root.withdraw() if HAS_TRAY else self.quit_app()
    
    def show_window(self):
        self.root.deiconify()
        self.root.lift()
    
    def quit_app(self):
        # Save uptime
        total_uptime = self.stats.get('total_uptime', 0) + int(time.time() - self.start_time)
        self.stats['total_uptime'] = total_uptime
        self.save_config()
        
        self.stop_all()
        self.root.quit()
        sys.exit()

if __name__ == "__main__":
    try:
        checker = SingleInstanceChecker()
        
        if checker.is_running():
            try:
                ctypes.windll.user32.MessageBoxW(0, "โปรแกรมทำงานอยู่แล้ว! กรุณาตรวจสอบ Taskbar", "Warning", 0x30)
            except: pass
            sys.exit(0)
        
        root = tk.Tk()
        app = StudioLauncherUltimate(root)
        root.mainloop()
    except Exception as e:
        show_critical_error("Fatal Error", f"โปรแกรมหยุดทำงาน:\n{e}")
    finally:
        try:
            checker.cleanup()
        except: pass
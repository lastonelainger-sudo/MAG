# FILE: test_runner.pyw
# ACTION: CREATE — GUI Test Runner สำหรับ MAG project
# วางไฟล์นี้ไว้ใน root ของโปรเจค (ข้างๆ Home.py)
# ดับเบิลคลิกเพื่อรัน (ไม่มี console window)
# ─────────────────────────────────────────────────────────────────────
import sys
import os
import subprocess
import threading
import time
from pathlib import Path
from datetime import datetime

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox

# ── Config ────────────────────────────────────────────────────────────
APP_TITLE   = "MAG — Test Runner"
WIN_WIDTH   = 900
WIN_HEIGHT  = 650
ROOT_DIR    = Path(__file__).parent
TESTS_DIR   = ROOT_DIR / "tests"

# สี theme (เข้มเหมือน launcher)
BG          = "#1a1a2e"
BG2         = "#16213e"
BG3         = "#0f3460"
ACCENT      = "#e94560"
TEXT        = "#eaeaea"
TEXT_DIM    = "#888"
GREEN       = "#4ade80"
RED         = "#f87171"
YELLOW      = "#facc15"
BLUE        = "#60a5fa"
BORDER      = "#2a2a4a"

FONT_MONO   = ("Consolas", 10)
FONT_UI     = ("Segoe UI", 10)
FONT_TITLE  = ("Segoe UI", 13, "bold")
FONT_SMALL  = ("Segoe UI", 9)


# ════════════════════════════════════════════════════════════════════
# Main App
# ════════════════════════════════════════════════════════════════════

class TestRunnerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self._proc: subprocess.Popen | None = None
        self._running = False
        self._start_time: float = 0.0
        self._timer_id = None

        self._setup_window()
        self._build_ui()
        self._check_pytest_available()

    # ── Window setup ─────────────────────────────────────────────────

    def _setup_window(self):
        self.root.title(APP_TITLE)
        self.root.geometry(f"{WIN_WIDTH}x{WIN_HEIGHT}")
        self.root.minsize(700, 500)
        self.root.configure(bg=BG)
        self.root.resizable(True, True)

        # Center window
        self.root.update_idletasks()
        x = (self.root.winfo_screenwidth()  - WIN_WIDTH)  // 2
        y = (self.root.winfo_screenheight() - WIN_HEIGHT) // 2
        self.root.geometry(f"{WIN_WIDTH}x{WIN_HEIGHT}+{x}+{y}")

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── UI Build ──────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Header ──────────────────────────────────────────────────
        hdr = tk.Frame(self.root, bg=BG3, height=52)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        tk.Label(
            hdr, text="🧪  MAG Test Runner",
            font=FONT_TITLE, bg=BG3, fg=TEXT
        ).pack(side="left", padx=16, pady=10)

        self._lbl_status = tk.Label(
            hdr, text="พร้อมรัน", font=FONT_SMALL, bg=BG3, fg=TEXT_DIM
        )
        self._lbl_status.pack(side="right", padx=16)

        self._lbl_timer = tk.Label(
            hdr, text="", font=FONT_SMALL, bg=BG3, fg=YELLOW
        )
        self._lbl_timer.pack(side="right", padx=4)

        # ── Toolbar ──────────────────────────────────────────────────
        bar = tk.Frame(self.root, bg=BG2, pady=8)
        bar.pack(fill="x", padx=0)

        # Filter dropdown
        tk.Label(bar, text="ไฟล์:", font=FONT_UI, bg=BG2, fg=TEXT_DIM).pack(
            side="left", padx=(12, 4)
        )
        self._var_file = tk.StringVar(value="tests/ (ทั้งหมด)")
        self._combo_file = ttk.Combobox(
            bar, textvariable=self._var_file,
            width=28, state="readonly", font=FONT_UI
        )
        self._combo_file.pack(side="left", padx=(0, 10))

        # Verbosity
        tk.Label(bar, text="ผลลัพธ์:", font=FONT_UI, bg=BG2, fg=TEXT_DIM).pack(
            side="left", padx=(0, 4)
        )
        self._var_verbose = tk.StringVar(value="-v (ละเอียด)")
        ttk.Combobox(
            bar, textvariable=self._var_verbose,
            values=["-v (ละเอียด)", "-q (สั้น)", "--tb=short", "--tb=no"],
            width=16, state="readonly", font=FONT_UI
        ).pack(side="left", padx=(0, 12))

        # Buttons
        self._btn_run = self._make_btn(
            bar, "▶  Run Tests", ACCENT, self._run_tests
        )
        self._btn_run.pack(side="left", padx=4)

        self._btn_stop = self._make_btn(
            bar, "⏹  Stop", "#555", self._stop_tests, state="disabled"
        )
        self._btn_stop.pack(side="left", padx=4)

        self._btn_clear = self._make_btn(
            bar, "🗑  Clear", "#333", self._clear_output
        )
        self._btn_clear.pack(side="left", padx=4)

        # ── Summary bar ──────────────────────────────────────────────
        self._summary_frame = tk.Frame(self.root, bg=BG, height=32)
        self._summary_frame.pack(fill="x")
        self._summary_frame.pack_propagate(False)

        self._lbl_passed  = self._make_badge(self._summary_frame, "✓ 0 passed",  GREEN)
        self._lbl_failed  = self._make_badge(self._summary_frame, "✗ 0 failed",  RED)
        self._lbl_warning = self._make_badge(self._summary_frame, "⚠ 0 warning", YELLOW)
        self._lbl_total   = self._make_badge(self._summary_frame, "∑ 0 total",   BLUE)

        for lbl in [self._lbl_passed, self._lbl_failed, self._lbl_warning, self._lbl_total]:
            lbl.pack(side="left", padx=6, pady=4)

        # ── Output area ───────────────────────────────────────────────
        out_frame = tk.Frame(self.root, bg=BG)
        out_frame.pack(fill="both", expand=True, padx=8, pady=(4, 8))

        self._txt = scrolledtext.ScrolledText(
            out_frame,
            font=FONT_MONO, bg="#0d0d1a", fg=TEXT,
            insertbackground=TEXT, selectbackground=BG3,
            relief="flat", bd=0, wrap="none",
            padx=10, pady=8
        )
        self._txt.pack(fill="both", expand=True)

        # Color tags
        self._txt.tag_config("pass",    foreground=GREEN)
        self._txt.tag_config("fail",    foreground=RED)
        self._txt.tag_config("warn",    foreground=YELLOW)
        self._txt.tag_config("info",    foreground=BLUE)
        self._txt.tag_config("dim",     foreground=TEXT_DIM)
        self._txt.tag_config("header",  foreground=ACCENT,  font=("Consolas", 10, "bold"))
        self._txt.tag_config("summary", foreground="#fff",   font=("Consolas", 11, "bold"))

        self._txt.config(state="disabled")

        # ── Populate file combo ───────────────────────────────────────
        self._refresh_file_list()

    def _make_btn(self, parent, text, color, cmd, state="normal"):
        return tk.Button(
            parent, text=text, command=cmd, state=state,
            bg=color, fg=TEXT, font=FONT_UI,
            relief="flat", padx=12, pady=4,
            cursor="hand2", activebackground=color, activeforeground=TEXT,
            bd=0
        )

    def _make_badge(self, parent, text, color):
        return tk.Label(
            parent, text=text, font=FONT_SMALL,
            bg=BG, fg=color
        )

    # ── File list ─────────────────────────────────────────────────────

    def _refresh_file_list(self):
        files = ["tests/ (ทั้งหมด)"]
        if TESTS_DIR.exists():
            for f in sorted(TESTS_DIR.glob("test_*.py")):
                files.append(f"tests/{f.name}")
        self._combo_file["values"] = files
        self._var_file.set(files[0])

    # ── Pytest check ─────────────────────────────────────────────────

    def _check_pytest_available(self):
        try:
            r = subprocess.run(
                [sys.executable, "-m", "pytest", "--version"],
                capture_output=True, text=True,
                cwd=str(ROOT_DIR)
            )
            if r.returncode == 0:
                ver = r.stdout.strip()
                self._append(f"✅ {ver}\n", "pass")
                self._append(f"📁 Project: {ROOT_DIR}\n", "dim")
                self._append(f"🧪 Tests:   {TESTS_DIR}\n\n", "dim")
            else:
                self._append("❌ pytest ไม่พบ — รัน: pip install pytest\n", "fail")
                self._btn_run.config(state="disabled")
        except Exception as e:
            self._append(f"❌ Error: {e}\n", "fail")

    # ── Run / Stop ────────────────────────────────────────────────────

    def _run_tests(self):
        if self._running:
            return

        self._clear_output()
        self._running = True
        self._start_time = time.time()
        self._btn_run.config(state="disabled")
        self._btn_stop.config(state="normal")
        self._lbl_status.config(text="กำลังรัน...", fg=YELLOW)
        self._reset_summary()
        self._start_timer()

        # Build command
        target = self._var_file.get()
        if "ทั้งหมด" in target:
            target_arg = "tests/"
        else:
            target_arg = target

        verbose = self._var_verbose.get().split()[0]

        cmd = [sys.executable, "-m", "pytest", target_arg, verbose,
               "--no-header", "--tb=short", "--color=no"]

        ts = datetime.now().strftime("%H:%M:%S")
        self._append(f"{'─'*60}\n", "dim")
        self._append(f"▶  รัน: {' '.join(cmd[2:])}\n", "header")
        self._append(f"   {ts}  |  {ROOT_DIR.name}\n", "dim")
        self._append(f"{'─'*60}\n\n", "dim")

        threading.Thread(target=self._run_proc, args=(cmd,), daemon=True).start()

    def _run_proc(self, cmd):
        try:
            self._proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                cwd=str(ROOT_DIR),
                bufsize=1
            )
            for line in self._proc.stdout:
                self.root.after(0, self._process_line, line)
            self._proc.wait()
            rc = self._proc.returncode
            self.root.after(0, self._on_done, rc)
        except Exception as e:
            self.root.after(0, self._append, f"\n❌ Error: {e}\n", "fail")
            self.root.after(0, self._on_done, -1)

    def _stop_tests(self):
        if self._proc and self._running:
            self._proc.terminate()
            self._append("\n⏹  หยุดโดยผู้ใช้\n", "warn")
            self._on_done(-2)

    def _on_done(self, returncode: int):
        self._running = False
        self._stop_timer()
        elapsed = time.time() - self._start_time

        self._btn_run.config(state="normal")
        self._btn_stop.config(state="disabled")

        if returncode == 0:
            self._lbl_status.config(text=f"✅ ผ่านทั้งหมด ({elapsed:.1f}s)", fg=GREEN)
        elif returncode == -2:
            self._lbl_status.config(text="⏹ หยุด", fg=YELLOW)
        elif returncode == 1:
            self._lbl_status.config(text=f"❌ มี tests ที่ fail ({elapsed:.1f}s)", fg=RED)
        else:
            self._lbl_status.config(text=f"⚠ Error (code {returncode})", fg=YELLOW)

    # ── Line processor — colorize output ─────────────────────────────

    def _process_line(self, line: str):
        stripped = line.rstrip()

        # Detect result lines
        if " PASSED" in line:
            self._append(stripped + "\n", "pass")
            self._inc_summary("passed")
        elif " FAILED" in line or " ERROR" in line:
            self._append(stripped + "\n", "fail")
            self._inc_summary("failed")
        elif " WARNING" in line or " WARN" in line:
            self._append(stripped + "\n", "warn")
            self._inc_summary("warning")
        elif line.startswith("FAILED") or line.startswith("ERROR"):
            self._append(stripped + "\n", "fail")
        elif "passed" in line and ("failed" in line or "error" in line):
            self._append("\n" + stripped + "\n", "summary")
            self._parse_summary_line(line)
        elif "passed" in line:
            self._append("\n" + stripped + "\n", "pass")
            self._parse_summary_line(line)
        elif "failed" in line or "error" in line:
            self._append("\n" + stripped + "\n", "fail")
            self._parse_summary_line(line)
        elif line.startswith("=") or line.startswith("-"):
            self._append(stripped + "\n", "header")
        elif line.startswith("E ") or line.startswith("    E "):
            self._append(stripped + "\n", "fail")
        elif line.startswith(">"):
            self._append(stripped + "\n", "warn")
        else:
            self._append(stripped + "\n", "dim")

    def _parse_summary_line(self, line: str):
        """อ่าน '5 passed, 2 failed' จาก summary line"""
        import re
        for m in re.finditer(r"(\d+)\s+(passed|failed|error|warning)", line):
            count, kind = int(m.group(1)), m.group(2)
            key = "failed" if kind in ("failed", "error") else kind
            self._set_summary(key, count)

    # ── Output helpers ────────────────────────────────────────────────

    def _append(self, text: str, tag: str = ""):
        self._txt.config(state="normal")
        if tag:
            self._txt.insert("end", text, tag)
        else:
            self._txt.insert("end", text)
        self._txt.see("end")
        self._txt.config(state="disabled")

    def _clear_output(self):
        self._txt.config(state="normal")
        self._txt.delete("1.0", "end")
        self._txt.config(state="disabled")
        self._reset_summary()
        self._lbl_status.config(text="พร้อมรัน", fg=TEXT_DIM)

    # ── Summary badges ────────────────────────────────────────────────

    _summary = {"passed": 0, "failed": 0, "warning": 0, "total": 0}

    def _reset_summary(self):
        self._summary = {"passed": 0, "failed": 0, "warning": 0, "total": 0}
        self._update_summary_labels()

    def _inc_summary(self, key: str):
        if key in self._summary:
            self._summary[key] += 1
            self._summary["total"] += 1
            self._update_summary_labels()

    def _set_summary(self, key: str, val: int):
        if key in self._summary:
            self._summary[key] = val
            self._update_summary_labels()

    def _update_summary_labels(self):
        s = self._summary
        self._lbl_passed.config( text=f"✓ {s['passed']} passed")
        self._lbl_failed.config( text=f"✗ {s['failed']} failed",
                                  fg=RED if s['failed'] else TEXT_DIM)
        self._lbl_warning.config(text=f"⚠ {s['warning']} warning",
                                  fg=YELLOW if s['warning'] else TEXT_DIM)
        self._lbl_total.config(  text=f"∑ {s['total']} total")

    # ── Timer ─────────────────────────────────────────────────────────

    def _start_timer(self):
        self._tick_timer()

    def _tick_timer(self):
        if not self._running:
            return
        elapsed = time.time() - self._start_time
        self._lbl_timer.config(text=f"{elapsed:.1f}s")
        self._timer_id = self.root.after(100, self._tick_timer)

    def _stop_timer(self):
        if self._timer_id:
            self.root.after_cancel(self._timer_id)
            self._timer_id = None
        self._lbl_timer.config(text="")

    # ── Close ─────────────────────────────────────────────────────────

    def _on_close(self):
        if self._running and self._proc:
            self._proc.terminate()
        self.root.destroy()


# ════════════════════════════════════════════════════════════════════
# Entry point
# ════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    root = tk.Tk()

    # Apply ttk theme
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("TCombobox",
        fieldbackground=BG2, background=BG2,
        foreground=TEXT, selectbackground=BG3,
        arrowcolor=TEXT
    )

    app = TestRunnerApp(root)
    root.mainloop()

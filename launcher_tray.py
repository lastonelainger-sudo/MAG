#!/usr/bin/env python3
from __future__ import annotations

import os
import subprocess
import threading
import webbrowser
from pathlib import Path

try:
    import pystray
    from PIL import Image, ImageDraw, ImageFont
except Exception:
    pystray = None
    Image = None
    ImageDraw = None
    ImageFont = None

APP_DIR = Path('/home/zakikyo/projects/โปรแกรม/MAG')
VENV_PY = Path('/home/zakikyo/.local/share/ai_studio_venv/bin/python')
MAG_URL = 'http://localhost:8501'
COMFY_URL = 'http://127.0.0.1:8188'
MAG_LOG = APP_DIR / 'launcher_tray.log'
COMFY_APP_DIR = Path('/home/zakikyo/projects/โปรแกรม/ComfyUI')
COMFY_PY = COMFY_APP_DIR / '.venv' / 'bin' / 'python'
COMFY_LOG = COMFY_APP_DIR / 'launcher_tray.log'
ICON_FILE = APP_DIR / 'mag_tray.png'
mag_proc: subprocess.Popen | None = None
comfy_proc: subprocess.Popen | None = None


def _make_icon_image():
    if ICON_FILE.exists():
        try:
            return Image.open(ICON_FILE)
        except Exception:
            pass
    size = 256
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((16, 16, size - 16, size - 16), radius=56, fill=(29, 78, 216, 255))
    d.rounded_rectangle((38, 38, size - 38, size - 38), radius=44, fill=(255, 255, 255, 242))
    d.ellipse((82, 74, 174, 166), fill=(14, 165, 233, 255))
    d.ellipse((98, 90, 158, 150), fill=(255, 255, 255, 255))
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 110)
    except Exception:
        font = ImageFont.load_default()
    d.text((128, 126), 'M', fill=(37, 99, 235, 255), font=font, anchor='mm')
    for xy, fill in [((194, 74), (248, 113, 113, 255)), ((192, 194), (250, 204, 21, 255)), ((74, 192), (52, 211, 153, 255))]:
        d.ellipse((xy[0]-13, xy[1]-13, xy[0]+13, xy[1]+13), fill=fill)
    try:
        img.save(ICON_FILE)
    except Exception:
        pass
    return img


def start_mag():
    global mag_proc
    if mag_proc and mag_proc.poll() is None:
        return
    MAG_LOG.parent.mkdir(parents=True, exist_ok=True)
    log = open(MAG_LOG, 'a', encoding='utf-8')
    cmd = [str(VENV_PY), '-m', 'streamlit', 'run', 'Home.py', '--server.headless', 'true', '--browser.gatherUsageStats', 'false', '--server.port', '8501', '--server.address', '127.0.0.1']
    mag_proc = subprocess.Popen(cmd, cwd=str(APP_DIR), stdout=log, stderr=log)


def stop_mag():
    global mag_proc
    if mag_proc and mag_proc.poll() is None:
        mag_proc.terminate()
        try:
            mag_proc.wait(timeout=8)
        except Exception:
            mag_proc.kill()
    mag_proc = None


def start_comfy():
    global comfy_proc
    if comfy_proc and comfy_proc.poll() is None:
        return
    COMFY_LOG.parent.mkdir(parents=True, exist_ok=True)
    log = open(COMFY_LOG, 'a', encoding='utf-8')
    cmd = [str(COMFY_PY), 'main.py']
    comfy_proc = subprocess.Popen(cmd, cwd=str(COMFY_APP_DIR), stdout=log, stderr=log)


def stop_comfy():
    global comfy_proc
    if comfy_proc and comfy_proc.poll() is None:
        comfy_proc.terminate()
        try:
            comfy_proc.wait(timeout=8)
        except Exception:
            comfy_proc.kill()
    comfy_proc = None


def start_all():
    start_mag()
    start_comfy()


def stop_all():
    stop_mag()
    stop_comfy()


def restart_all():
    stop_all()
    start_all()


def open_mag(icon=None, item=None):
    webbrowser.open(MAG_URL)


def open_comfy(icon=None, item=None):
    webbrowser.open(COMFY_URL)


def _menu_start(icon, item):
    start_all()


def _menu_stop(icon, item):
    stop_all()


def _menu_restart(icon, item):
    restart_all()


def _menu_exit(icon, item):
    stop_all()
    icon.stop()


def main() -> None:
    start_all()

    if not os.environ.get('DISPLAY') or pystray is None:
        print(f'MAG + ComfyUI started (tray disabled, no DISPLAY or pystray unavailable)')
        webbrowser.open(MAG_URL)
        try:
            while True:
                alive = False
                if mag_proc and mag_proc.poll() is None:
                    alive = True
                if comfy_proc and comfy_proc.poll() is None:
                    alive = True
                if not alive:
                    break
                threading.Event().wait(1)
        except KeyboardInterrupt:
            pass
        finally:
            stop_all()
        return

    menu = pystray.Menu(
        pystray.MenuItem('Open MAG Web', open_mag, default=True),
        pystray.MenuItem('Open ComfyUI Web', open_comfy),
        pystray.MenuItem('Restart Both', _menu_restart),
        pystray.MenuItem('Stop Both', _menu_stop),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem('Start Both', _menu_start),
        pystray.MenuItem('Exit', _menu_exit),
    )
    icon = pystray.Icon('MAG', _make_icon_image(), 'MAG + ComfyUI', menu)
    threading.Timer(1.5, open_mag).start()
    try:
        icon.run()
    finally:
        stop_all()


if __name__ == '__main__':
    main()

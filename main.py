"""Soundcore PC v2.0 — Portable Windows Desktop App (WebView2 + Smart Tray + Global Hotkeys)."""

from __future__ import annotations

import ctypes
import json
import logging
import os
import shutil
import socket
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path
from typing import Any

import pystray
import webview
from PIL import Image

from app.api import SoundcoreApi
from app.assets_gen import ensure_icons
from app.cli_bridge import OpenSCQ30Bridge, model_display_name
from app.store import APP_NAME, ConfigStore, app_data_dir


WINDOW_TITLE = "Soundcore PC"
DEFAULT_WIDTH = 445
DEFAULT_HEIGHT = 860

HOTKEY_CYCLE_ANC = 1
HOTKEY_TOGGLE_WIN = 2
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012


def bundle_root() -> Path:
    """Resolve asset root whether running from Python source or PyInstaller --onefile."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def resolve_cli_executable() -> Path:
    """Ensure openscq30-cli.exe sits in a stable location (prevents repeated AV scans in --onefile)."""
    bundled = bundle_root() / "openscq30-cli.exe"
    if not getattr(sys, "frozen", False):
        return bundled
    stable_dir = app_data_dir() / "bin"
    stable_dir.mkdir(parents=True, exist_ok=True)
    target = stable_dir / "openscq30-cli.exe"
    try:
        if bundled.exists() and (not target.exists() or target.stat().st_size != bundled.stat().st_size):
            shutil.copy2(bundled, target)
        if target.exists():
            return target
    except OSError:
        pass
    return bundled


def resolve_autostart_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    exe = str(pythonw) if pythonw.exists() else sys.executable
    return f'"{exe}" "{Path(__file__).resolve()}" --minimized'


def _current_desktop_name() -> str:
    if sys.platform != "win32":
        return "default"
    try:
        u = ctypes.windll.user32
        k = ctypes.windll.kernel32
        hdesk = u.GetThreadDesktop(k.GetCurrentThreadId())
        buf = ctypes.create_unicode_buffer(256)
        need = ctypes.c_ulong()
        if u.GetUserObjectInformationW(hdesk, 2, buf, 512, ctypes.byref(need)) and buf.value:
            return "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in buf.value)
    except Exception:
        pass
    return "default"


def _port_file() -> Path:
    return app_data_dir() / f"ipc_{_current_desktop_name()}.port"


def try_wake_existing_instance() -> bool:
    pf = _port_file()
    if not pf.exists():
        return False
    try:
        port = int(pf.read_text(encoding="utf-8").strip())
        with socket.create_connection(("127.0.0.1", port), timeout=0.6) as s:
            s.sendall(b"SHOW")
            return s.recv(16) == b"OK"
    except Exception:
        return False


def clamp_window_position(x: int, y: int, width: int, height: int) -> tuple[int, int]:
    """Ensure restored window coordinates stay visible on connected monitors."""
    if sys.platform != "win32":
        return (x, y)
    try:
        u = ctypes.windll.user32
        vx = u.GetSystemMetrics(76)  # SM_XVIRTUALSCREEN
        vy = u.GetSystemMetrics(77)  # SM_YVIRTUALSCREEN
        vw = u.GetSystemMetrics(78)  # SM_CXVIRTUALSCREEN
        vh = u.GetSystemMetrics(79)  # SM_CYVIRTUALSCREEN
        if vw > 0 and vh > 0:
            cx = max(vx, min(x, vx + vw - min(width, 200)))
            cy = max(vy, min(y, vy + vh - 120))
            return (cx, cy)
    except Exception:
        pass
    return (x, y)


def configure_window_win32(title: str, ico_path: Path, on_top: bool = False) -> None:
    """Apply custom .ico, dark Windows 11 title bar, and optional Always-on-Top."""
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.windll.user32
        hwnd = 0
        for _ in range(30):
            hwnd = user32.FindWindowW(None, title)
            if hwnd:
                break
            time.sleep(0.08)
        if not hwnd:
            return

        if ico_path.exists():
            hicon_s = user32.LoadImageW(0, str(ico_path), 1, 16, 16, 0x0010)
            hicon_b = user32.LoadImageW(0, str(ico_path), 1, 48, 48, 0x0010)
            if hicon_s:
                user32.SendMessageW(hwnd, 0x0080, 0, hicon_s)
            if hicon_b:
                user32.SendMessageW(hwnd, 0x0080, 1, hicon_b)

        try:
            dwmapi = ctypes.windll.dwmapi
            val = ctypes.c_int(1)
            for attr in (20, 19):
                dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
        except Exception:
            pass

        set_window_topmost_win32(title, on_top)
    except Exception:
        pass


def set_window_topmost_win32(title: str, on_top: bool) -> None:
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, title)
        if hwnd:
            HWND_TOPMOST = ctypes.c_void_p(-1)
            HWND_NOTOPMOST = ctypes.c_void_p(-2)
            SWP_NOMOVE = 0x0002
            SWP_NOSIZE = 0x0001
            SWP_NOACTIVATE = 0x0010
            user32.SetWindowPos(
                hwnd,
                HWND_TOPMOST if on_top else HWND_NOTOPMOST,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
            )
    except Exception:
        pass


def bring_window_to_front_win32(title: str) -> None:
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, title)
        if hwnd:
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
    except Exception:
        pass


def read_window_rect_win32(title: str) -> tuple[int, int, int, int] | None:
    if sys.platform != "win32":
        return None
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, title)
        if not hwnd or user32.IsIconic(hwnd):
            return None
        rect = wintypes.RECT()
        if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            w = rect.right - rect.left
            h = rect.bottom - rect.top
            if w >= 340 and h >= 520:
                return (rect.left, rect.top, w, h)
    except Exception:
        pass
    return None


class GlobalHotkeyManager:
    """Lightweight native Win32 RegisterHotKey listener (Ctrl+Alt+A / Ctrl+Alt+S)."""

    def __init__(self, on_cycle_anc, on_toggle_window) -> None:
        self._on_cycle_anc = on_cycle_anc
        self._on_toggle_window = on_toggle_window
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._enabled = False

    def start(self) -> None:
        if sys.platform != "win32" or self._enabled:
            return
        self._enabled = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._enabled = False
        if sys.platform == "win32" and self._thread_id:
            try:
                ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            except Exception:
                pass
        self._thread_id = None

    def _run_loop(self) -> None:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = int(kernel32.GetCurrentThreadId())

        reg_a = bool(user32.RegisterHotKey(None, HOTKEY_CYCLE_ANC, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("A")))
        reg_s = bool(user32.RegisterHotKey(None, HOTKEY_TOGGLE_WIN, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("S")))
        logging.info("Global hotkeys registered: Ctrl+Alt+A=%s Ctrl+Alt+S=%s", reg_a, reg_s)

        msg = wintypes.MSG()
        try:
            while self._enabled and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY:
                    if msg.wParam == HOTKEY_CYCLE_ANC:
                        threading.Thread(target=self._on_cycle_anc, daemon=True).start()
                    elif msg.wParam == HOTKEY_TOGGLE_WIN:
                        threading.Thread(target=self._on_toggle_window, daemon=True).start()
        finally:
            if reg_a:
                user32.UnregisterHotKey(None, HOTKEY_CYCLE_ANC)
            if reg_s:
                user32.UnregisterHotKey(None, HOTKEY_TOGGLE_WIN)
            logging.info("Global hotkeys unregistered")


class SoundcoreDesktopApp:
    def __init__(self, start_minimized: bool = False) -> None:
        self.start_minimized = start_minimized
        self.root_dir = bundle_root()
        self.web_index = self.root_dir / "app" / "web" / "index.html"

        bundled_ico = self.root_dir / "app" / "assets" / "soundcore_pc.ico"
        bundled_png = self.root_dir / "app" / "assets" / "tray_icon.png"
        if bundled_ico.exists() and bundled_png.exists():
            self.ico_path, self.tray_png_path = bundled_ico, bundled_png
        else:
            self.ico_path, self.tray_png_path = ensure_icons(app_data_dir() / "assets")

        self.store = ConfigStore()
        self.bridge = OpenSCQ30Bridge(resolve_cli_executable())
        self._current_mode: str = "NoiseCanceling"
        self._last_device_name: str = "Soundcore"
        self._window_visible: bool = not start_minimized

        self.api = SoundcoreApi(
            bridge=self.bridge,
            store=self.store,
            autostart_command=resolve_autostart_command(),
            on_state_updated=self._on_device_state_updated,
            on_always_on_top_changed=self._apply_always_on_top,
            on_hotkeys_changed=self._apply_hotkeys_enabled,
        )

        self.hotkeys = GlobalHotkeyManager(
            on_cycle_anc=self._hotkey_cycle_anc,
            on_toggle_window=self.toggle_window,
        )

        self.window: webview.Window | None = None
        self.tray: pystray.Icon | None = None
        self._quitting = False
        self._ipc_sock: socket.socket | None = None

    def _build_tray_tooltip(self, state: dict[str, Any]) -> str:
        if not state or not state.get("ok"):
            return "Soundcore PC — Chưa kết nối tai nghe"
        vals = state.get("values") or {}
        bat = state.get("battery") or {}
        parts = []
        if bat.get("left") is not None:
            parts.append(f"L:{bat['left']}%")
        if bat.get("right") is not None:
            parts.append(f"R:{bat['right']}%")
        if bat.get("hasCase") and bat.get("case") is not None:
            parts.append(f"Hộp:{bat['case']}%")
        bat_txt = " ".join(parts)

        mode = vals.get("ambientSoundMode", "NoiseCanceling")
        if mode == "NoiseCanceling":
            lv = vals.get("manualNoiseCanceling", 5)
            mode_txt = f"Chống ồn Lv({lv})" if vals.get("noiseCancelingMode", "Manual") == "Manual" else "Chống ồn"
        elif mode == "Transparency":
            mode_txt = "Xuyên âm"
        else:
            mode_txt = "Bình thường"

        segments = [self._last_device_name]
        if bat_txt:
            segments.append(bat_txt)
        segments.append(mode_txt)
        return " · ".join(segments)[:120]

    def _on_device_state_updated(self, state: dict[str, Any]) -> None:
        if state and state.get("ok"):
            vals = state.get("values") or {}
            self._current_mode = str(vals.get("ambientSoundMode") or "NoiseCanceling")
            mac = state.get("mac")
            if mac:
                for d in self.bridge.list_paired_devices():
                    if d["mac"].upper() == str(mac).upper():
                        self._last_device_name = d["displayName"].replace("Soundcore ", "")
                        break
        if self.tray:
            try:
                self.tray.title = self._build_tray_tooltip(state)
                self.tray.update_menu()
            except Exception:
                pass

    def _apply_always_on_top(self, enabled: bool) -> None:
        if self.window:
            try:
                self.window.on_top = bool(enabled)
            except Exception:
                pass
        set_window_topmost_win32(WINDOW_TITLE, bool(enabled))
        if self.tray:
            try:
                self.tray.update_menu()
            except Exception:
                pass

    def _apply_hotkeys_enabled(self, enabled: bool) -> None:
        if enabled:
            self.hotkeys.start()
        else:
            self.hotkeys.stop()

    def _save_window_geometry(self) -> None:
        rect = read_window_rect_win32(WINDOW_TITLE)
        if rect:
            self.store.set_window_bounds(*rect)

    def _start_ipc_server(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 0))
        sock.listen(5)
        port = sock.getsockname()[1]
        _port_file().write_text(str(port), encoding="utf-8")
        self._ipc_sock = sock

        def _loop() -> None:
            while not self._quitting:
                try:
                    sock.settimeout(0.6)
                    conn, _ = sock.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                with conn:
                    try:
                        if conn.recv(32) == b"SHOW":
                            self.show_window()
                            conn.sendall(b"OK")
                    except Exception:
                        pass

        threading.Thread(target=_loop, daemon=True).start()

    def show_window(self) -> None:
        if not self.window:
            return
        try:
            self.window.show()
            self.window.restore()
            self._window_visible = True
            threading.Thread(
                target=lambda: (
                    bring_window_to_front_win32(WINDOW_TITLE),
                    set_window_topmost_win32(WINDOW_TITLE, self.store.always_on_top),
                ),
                daemon=True,
            ).start()
        except Exception:
            pass

    def hide_window(self) -> None:
        if not self.window:
            return
        self._save_window_geometry()
        try:
            self.window.hide()
            self._window_visible = False
        except Exception:
            pass

    def toggle_window(self) -> None:
        if self._window_visible:
            self.hide_window()
        else:
            self.show_window()

    def _push_state_to_frontend(self, res: dict[str, Any]) -> None:
        if self.window and res.get("ok"):
            try:
                js_payload = json.dumps(res, ensure_ascii=False)
                self.window.evaluate_js(
                    f"window.__soundcoreExternalState && window.__soundcoreExternalState({js_payload})"
                )
            except Exception:
                pass

    def _tray_notify(self, message: str) -> None:
        if self.tray:
            try:
                self.tray.notify(message, WINDOW_TITLE)
            except Exception:
                pass

    def _tray_quick_mode(self, mode: str, notify: bool = False) -> None:
        def _worker() -> None:
            mac = self.api.active_mac
            if not mac:
                devs = self.bridge.list_paired_devices()
                mac = devs[0]["mac"] if devs else None
            if not mac:
                return
            res = self.bridge.set_settings(mac, {"ambientSoundMode": mode})
            self._on_device_state_updated(res)
            self._push_state_to_frontend(res)
            if notify and res.get("ok"):
                labels = {
                    "NoiseCanceling": "Chống ồn chủ động",
                    "Transparency": "Xuyên âm",
                    "Normal": "Bình thường",
                }
                self._tray_notify(f"Đã chuyển sang: {labels.get(mode, mode)}")

        threading.Thread(target=_worker, daemon=True).start()

    def _tray_quick_preset(self, preset_id: str, preset_name: str) -> None:
        def _worker() -> None:
            mac = self.api.active_mac
            if not mac:
                devs = self.bridge.list_paired_devices()
                mac = devs[0]["mac"] if devs else None
            if not mac:
                return
            res = self.api.apply_quick_preset(mac, preset_id)
            self._push_state_to_frontend(res)
            if res.get("ok"):
                self._tray_notify(f"Chế độ nhanh: {preset_name}")

        threading.Thread(target=_worker, daemon=True).start()

    def _hotkey_cycle_anc(self) -> None:
        order = ["NoiseCanceling", "Transparency", "Normal"]
        idx = order.index(self._current_mode) if self._current_mode in order else 0
        next_mode = order[(idx + 1) % len(order)]
        self._tray_quick_mode(next_mode, notify=True)

    def _tray_toggle_topmost(self) -> None:
        new_val = not self.store.always_on_top
        self.api.set_always_on_top(new_val)
        if self.window:
            try:
                self.window.evaluate_js(
                    f"window.__soundcorePinChanged && window.__soundcorePinChanged({str(new_val).lower()})"
                )
            except Exception:
                pass

    def quit_app(self) -> None:
        self._quitting = True
        self._save_window_geometry()
        self.hotkeys.stop()
        try:
            if self._ipc_sock:
                self._ipc_sock.close()
        except Exception:
            pass
        try:
            pf = _port_file()
            if pf.exists():
                pf.unlink()
        except Exception:
            pass
        try:
            if self.tray:
                self.tray.stop()
        except Exception:
            pass
        try:
            if self.window:
                self.window.destroy()
        except Exception:
            pass

    def _build_presets_submenu(self) -> pystray.Menu:
        items = []
        for p in self.store.list_quick_presets():
            pid, pname = p["id"], p["name"]

            def _make_cb(preset_id: str, preset_name: str):
                return lambda icon, item: self._tray_quick_preset(preset_id, preset_name)

            items.append(pystray.MenuItem(pname, _make_cb(pid, pname)))
        return pystray.Menu(*items)

    def _start_tray(self) -> None:
        icon_img = Image.open(self.tray_png_path)
        menu = pystray.Menu(
            pystray.MenuItem("Mở / Ẩn Soundcore PC", lambda _i, _m: self.toggle_window(), default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Chống ồn chủ động (ANC)",
                lambda _i, _m: self._tray_quick_mode("NoiseCanceling", notify=True),
                checked=lambda _item: self._current_mode == "NoiseCanceling",
            ),
            pystray.MenuItem(
                "Xuyên âm (Transparency)",
                lambda _i, _m: self._tray_quick_mode("Transparency", notify=True),
                checked=lambda _item: self._current_mode == "Transparency",
            ),
            pystray.MenuItem(
                "Bình thường (Normal)",
                lambda _i, _m: self._tray_quick_mode("Normal", notify=True),
                checked=lambda _item: self._current_mode == "Normal",
            ),
            pystray.MenuItem("Chế độ nhanh", self._build_presets_submenu()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Ghim cửa sổ trên cùng",
                lambda _i, _m: self._tray_toggle_topmost(),
                checked=lambda _item: self.store.always_on_top,
            ),
            pystray.MenuItem("Thoát Soundcore PC", lambda _i, _m: self.quit_app()),
        )
        self.tray = pystray.Icon(APP_NAME, icon_img, "Soundcore PC — Đang khởi động...", menu)
        threading.Thread(target=self.tray.run, daemon=True).start()

    def _on_closing(self) -> bool:
        if self._quitting:
            return True
        self.hide_window()
        return False

    def _on_shown(self) -> None:
        logging.info("Window shown event fired (minimized=%s)", self.start_minimized)

        def _after_show() -> None:
            configure_window_win32(WINDOW_TITLE, self.ico_path, on_top=self.store.always_on_top)
            if not self.start_minimized:
                bring_window_to_front_win32(WINDOW_TITLE)
            try:
                user32 = ctypes.windll.user32
                hwnd = user32.FindWindowW(None, WINDOW_TITLE)
                vis = bool(user32.IsWindowVisible(hwnd)) if hwnd else False
                logging.info("Window status: hwnd=%s visible=%s", hwnd, vis)
            except Exception:
                pass

        threading.Thread(target=_after_show, daemon=True).start()

    def run(self) -> None:
        logging.info("Desktop=%s frozen=%s", _current_desktop_name(), getattr(sys, "frozen", False))
        if try_wake_existing_instance():
            logging.info("Woke existing Soundcore PC instance on same desktop; exiting.")
            return

        self._start_ipc_server()
        self._start_tray()
        if self.store.hotkeys_enabled:
            self.hotkeys.start()

        wb = self.store.window_bounds
        win_kwargs: dict[str, Any] = {
            "title": WINDOW_TITLE,
            "url": str(self.web_index),
            "js_api": self.api,
            "width": wb["width"] if wb else DEFAULT_WIDTH,
            "height": wb["height"] if wb else DEFAULT_HEIGHT,
            "min_size": (390, 660),
            "resizable": True,
            "hidden": self.start_minimized,
            "on_top": self.store.always_on_top,
            "background_color": "#000000",
        }
        if wb:
            cx, cy = clamp_window_position(wb["x"], wb["y"], wb["width"], wb["height"])
            win_kwargs["x"] = cx
            win_kwargs["y"] = cy

        self.window = webview.create_window(**win_kwargs)
        self.window.events.closing += self._on_closing
        self.window.events.shown += self._on_shown

        webview_storage = app_data_dir() / "webview"
        webview_storage.mkdir(parents=True, exist_ok=True)
        webview.start(
            gui="edgechromium",
            http_server=True,
            storage_path=str(webview_storage),
            private_mode=False,
            debug=False,
        )
        if not self._quitting:
            self.quit_app()


def _setup_logging() -> None:
    logging.basicConfig(
        filename=str(app_data_dir() / "app.log"),
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        encoding="utf-8",
    )


def main() -> None:
    _setup_logging()
    minimized = "--minimized" in sys.argv
    try:
        logging.info("Starting Soundcore PC v2.0 (minimized=%s)", minimized)
        app = SoundcoreDesktopApp(start_minimized=minimized)
        app.run()
    except Exception:
        logging.exception("Fatal error in Soundcore PC")
        raise


if __name__ == "__main__":
    main()

"""Persistent user preferences, Quick Presets, window geometry, and Windows Startup helpers."""

from __future__ import annotations

import json
import os
import uuid
from copy import deepcopy
from pathlib import Path
from typing import Any

try:
    import winreg
except ImportError:  # pragma: no cover
    winreg = None


APP_NAME = "SoundcorePC"
RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"

DEFAULT_QUICK_PRESETS: list[dict[str, Any]] = [
    {
        "id": "focus",
        "name": "Tập trung tối đa",
        "subtitle": "Chống ồn mức 5 · Lọc gió",
        "icon": "shield",
        "builtin": True,
        "settings": {
            "ambientSoundMode": "NoiseCanceling",
            "noiseCancelingMode": "Manual",
            "manualNoiseCanceling": 5,
            "windNoiseSuppression": True,
            "realTimeAdaptiveNoiseCanceling": True,
            "presetEqualizerProfile": "SoundcoreSignature",
        },
    },
    {
        "id": "bass",
        "name": "Nghe nhạc Bass sâu",
        "subtitle": "Tăng âm trầm · Không gian Nhạc",
        "icon": "music",
        "builtin": True,
        "settings": {
            "ambientSoundMode": "NoiseCanceling",
            "noiseCancelingMode": "Manual",
            "manualNoiseCanceling": 4,
            "spatialAudio": True,
            "spatialAudioMode": "Music",
            "surroundSound": True,
            "presetEqualizerProfile": "BassBooster",
        },
    },
    {
        "id": "gaming",
        "name": "Chơi game / Xem phim",
        "subtitle": "Không gian Game · Tách âm rõ",
        "icon": "gamepad",
        "builtin": True,
        "settings": {
            "ambientSoundMode": "NoiseCanceling",
            "noiseCancelingMode": "Manual",
            "manualNoiseCanceling": 3,
            "spatialAudio": True,
            "spatialAudioMode": "Gaming",
            "surroundSound": True,
            "presetEqualizerProfile": "Electronic",
        },
    },
    {
        "id": "talk",
        "name": "Nói chuyện nhanh",
        "subtitle": "Xuyên âm ưu tiên giọng nói",
        "icon": "chat",
        "builtin": True,
        "settings": {
            "ambientSoundMode": "Transparency",
            "transparencyMode": "VocalMode",
        },
    },
]


def app_data_dir() -> Path:
    base = Path(os.environ.get("APPDATA", Path.home())) / APP_NAME
    base.mkdir(parents=True, exist_ok=True)
    return base


def default_config_path() -> Path:
    return app_data_dir() / "config.json"


class ConfigStore:
    """Manages local JSON config for preferences, window position, and Quick Presets."""

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path else default_config_path()
        self.data = self._load()

    def _default_data(self) -> dict[str, Any]:
        return {
            "theme": "dark",
            "last_mac": None,
            "always_on_top": False,
            "hotkeys_enabled": True,
            "window_bounds": None,
            "custom_presets": [],
        }

    def _load(self) -> dict[str, Any]:
        defaults = self._default_data()
        if not self.path.exists():
            return defaults
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                defaults.update(raw)
        except (OSError, json.JSONDecodeError):
            pass
        return defaults

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    @property
    def theme(self) -> str:
        t = self.data.get("theme", "dark")
        return t if t in ("dark", "light") else "dark"

    def set_theme(self, theme: str) -> str:
        if theme not in ("dark", "light"):
            theme = "dark"
        self.data["theme"] = theme
        self.save()
        return theme

    @property
    def last_mac(self) -> str | None:
        val = self.data.get("last_mac")
        return str(val) if val else None

    def set_last_mac(self, mac: str | None) -> None:
        self.data["last_mac"] = mac
        self.save()

    @property
    def always_on_top(self) -> bool:
        return bool(self.data.get("always_on_top", False))

    def set_always_on_top(self, enabled: bool) -> bool:
        self.data["always_on_top"] = bool(enabled)
        self.save()
        return self.always_on_top

    @property
    def hotkeys_enabled(self) -> bool:
        return bool(self.data.get("hotkeys_enabled", True))

    def set_hotkeys_enabled(self, enabled: bool) -> bool:
        self.data["hotkeys_enabled"] = bool(enabled)
        self.save()
        return self.hotkeys_enabled

    @property
    def window_bounds(self) -> dict[str, int] | None:
        wb = self.data.get("window_bounds")
        if isinstance(wb, dict) and all(k in wb for k in ("x", "y", "width", "height")):
            try:
                return {k: int(wb[k]) for k in ("x", "y", "width", "height")}
            except (TypeError, ValueError):
                return None
        return None

    def set_window_bounds(self, x: int, y: int, width: int, height: int) -> None:
        if width < 340 or height < 520:
            return
        self.data["window_bounds"] = {
            "x": int(x),
            "y": int(y),
            "width": int(width),
            "height": int(height),
        }
        self.save()

    def list_quick_presets(self) -> list[dict[str, Any]]:
        custom = self.data.get("custom_presets", [])
        if not isinstance(custom, list):
            custom = []
        return deepcopy(DEFAULT_QUICK_PRESETS) + deepcopy(custom)

    def get_quick_preset(self, preset_id: str) -> dict[str, Any] | None:
        for p in self.list_quick_presets():
            if p.get("id") == preset_id:
                return p
        return None

    def add_quick_preset(
        self,
        name: str,
        subtitle: str,
        settings: dict[str, Any],
        icon: str = "star",
    ) -> dict[str, Any]:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Tên Quick Preset không được để trống.")
        preset = {
            "id": f"custom_{uuid.uuid4().hex[:8]}",
            "name": clean_name[:40],
            "subtitle": subtitle.strip()[:60] or "Cấu hình tùy chỉnh",
            "icon": icon,
            "builtin": False,
            "settings": deepcopy(settings),
        }
        custom = self.data.setdefault("custom_presets", [])
        custom.append(preset)
        self.save()
        return preset

    def delete_quick_preset(self, preset_id: str) -> bool:
        custom = self.data.get("custom_presets", [])
        new_custom = [p for p in custom if p.get("id") != preset_id]
        if len(new_custom) == len(custom):
            return False
        self.data["custom_presets"] = new_custom
        self.save()
        return True


def is_autostart_enabled() -> bool:
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, APP_NAME)
            return bool(val)
    except FileNotFoundError:
        return False
    except OSError:
        return False


def set_autostart(enabled: bool, command: str) -> bool:
    if winreg is None:
        return False
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass
    return is_autostart_enabled()

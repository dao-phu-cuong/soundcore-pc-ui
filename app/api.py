"""JS-to-Python API exposed to the Soundcore PC WebView2 frontend."""

from __future__ import annotations

import os
import threading
from typing import Any, Callable

from app.cli_bridge import OpenSCQ30Bridge
from app.store import ConfigStore, is_autostart_enabled, set_autostart


class SoundcoreApi:
    """Methods callable directly from JavaScript via `window.pywebview.api.*`."""

    def __init__(
        self,
        bridge: OpenSCQ30Bridge,
        store: ConfigStore,
        autostart_command: str,
        on_active_mac_changed: Callable[[str | None], None] | None = None,
        on_state_updated: Callable[[dict[str, Any]], None] | None = None,
        on_always_on_top_changed: Callable[[bool], None] | None = None,
        on_hotkeys_changed: Callable[[bool], None] | None = None,
    ) -> None:
        self.bridge = bridge
        self.store = store
        self.autostart_command = autostart_command
        self.on_active_mac_changed = on_active_mac_changed
        self.on_state_updated = on_state_updated
        self.on_always_on_top_changed = on_always_on_top_changed
        self.on_hotkeys_changed = on_hotkeys_changed
        self._active_mac: str | None = store.last_mac
        self._lock = threading.Lock()

    @property
    def active_mac(self) -> str | None:
        with self._lock:
            return self._active_mac

    def _set_active_mac(self, mac: str | None) -> None:
        with self._lock:
            self._active_mac = mac
        self.store.set_last_mac(mac)
        if self.on_active_mac_changed:
            self.on_active_mac_changed(mac)

    def _emit_state(self, state: dict[str, Any] | None) -> None:
        if state and self.on_state_updated:
            try:
                self.on_state_updated(state)
            except Exception:
                pass

    def get_initial_state(self) -> dict[str, Any]:
        self.bridge.kill_conflicting_gui()
        devices = self.bridge.auto_discover_windows_soundcore()

        selected_mac = self.store.last_mac
        macs = [d["mac"] for d in devices]
        # Prefer currently BT-connected device if last_mac is not connected
        connected_macs = [d["mac"] for d in devices if d.get("btConnected")]
        if not selected_mac or selected_mac not in macs:
            selected_mac = connected_macs[0] if connected_macs else (macs[0] if macs else None)
        elif connected_macs and selected_mac not in connected_macs:
            selected_mac = connected_macs[0]

        device_state: dict[str, Any] | None = None
        if selected_mac:
            device_state = self.bridge.fetch_device_state(selected_mac, refresh_schema=True)
            if not device_state.get("ok") and len(macs) > 1:
                for alt_mac in macs:
                    if alt_mac == selected_mac:
                        continue
                    alt_state = self.bridge.fetch_device_state(alt_mac, refresh_schema=True)
                    if alt_state.get("ok"):
                        selected_mac = alt_mac
                        device_state = alt_state
                        break

        self._set_active_mac(selected_mac)
        self._emit_state(device_state)
        return {
            "theme": self.store.theme,
            "autostart": is_autostart_enabled(),
            "alwaysOnTop": self.store.always_on_top,
            "hotkeysEnabled": self.store.hotkeys_enabled,
            "quickPresets": self.store.list_quick_presets(),
            "devices": devices,
            "activeMac": selected_mac,
            "deviceState": device_state,
        }

    def rescan_devices(self) -> dict[str, Any]:
        self.bridge.kill_conflicting_gui()
        devices = self.bridge.auto_discover_windows_soundcore()
        macs = [d["mac"] for d in devices]
        connected_macs = [d["mac"] for d in devices if d.get("btConnected")]
        selected_mac = self.active_mac
        if not selected_mac or selected_mac not in macs:
            selected_mac = connected_macs[0] if connected_macs else (macs[0] if macs else None)
        self._set_active_mac(selected_mac)
        device_state = (
            self.bridge.fetch_device_state(selected_mac, refresh_schema=True)
            if selected_mac
            else None
        )
        self._emit_state(device_state)
        return {
            "devices": devices,
            "activeMac": selected_mac,
            "deviceState": device_state,
        }

    def select_device(self, mac: str) -> dict[str, Any]:
        mac = str(mac).upper()
        self._set_active_mac(mac)
        res = self.bridge.fetch_device_state(mac, refresh_schema=True)
        self._emit_state(res)
        return res

    def refresh_device(self, mac: str, refresh_schema: bool = False) -> dict[str, Any]:
        res = self.bridge.fetch_device_state(str(mac).upper(), refresh_schema=bool(refresh_schema))
        self._emit_state(res)
        return res

    def set_settings(
        self,
        mac: str,
        updates: dict[str, Any],
        refresh_schema: bool = False,
    ) -> dict[str, Any]:
        res = self.bridge.set_settings(str(mac).upper(), dict(updates), refresh_schema_after=bool(refresh_schema))
        self._emit_state(res)
        return res

    def apply_quick_preset(self, mac: str, preset_id: str) -> dict[str, Any]:
        preset = self.store.get_quick_preset(str(preset_id))
        if not preset:
            return {"ok": False, "error": "Không tìm thấy chế độ nhanh này."}
        settings = dict(preset.get("settings") or {})
        res = self.bridge.set_settings(str(mac).upper(), settings, refresh_schema_after=False)
        self._emit_state(res)
        return res

    def save_quick_preset(
        self,
        name: str,
        subtitle: str,
        settings: dict[str, Any],
    ) -> dict[str, Any]:
        try:
            created = self.store.add_quick_preset(name, subtitle, settings)
            return {"ok": True, "created": created, "quickPresets": self.store.list_quick_presets()}
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}

    def delete_quick_preset(self, preset_id: str) -> dict[str, Any]:
        deleted = self.store.delete_quick_preset(str(preset_id))
        return {"ok": deleted, "quickPresets": self.store.list_quick_presets()}

    def set_theme(self, theme: str) -> dict[str, Any]:
        saved = self.store.set_theme(str(theme))
        return {"ok": True, "theme": saved}

    def set_autostart(self, enabled: bool) -> dict[str, Any]:
        state = set_autostart(bool(enabled), self.autostart_command)
        return {"ok": True, "autostart": state}

    def set_always_on_top(self, enabled: bool) -> dict[str, Any]:
        val = self.store.set_always_on_top(bool(enabled))
        if self.on_always_on_top_changed:
            self.on_always_on_top_changed(val)
        return {"ok": True, "alwaysOnTop": val}

    def set_hotkeys_enabled(self, enabled: bool) -> dict[str, Any]:
        val = self.store.set_hotkeys_enabled(bool(enabled))
        if self.on_hotkeys_changed:
            self.on_hotkeys_changed(val)
        return {"ok": True, "hotkeysEnabled": val}

    def open_bluetooth_settings(self) -> dict[str, Any]:
        try:
            os.startfile("ms-settings:bluetooth")
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

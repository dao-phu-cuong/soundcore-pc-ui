"""Thread-safe bridge to openscq30-cli.exe with Win32 Bluetooth discovery, 40+ models, timeout safety, and command coalescing."""

from __future__ import annotations

import ctypes
import json
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Complete OpenSCQ30 v2.13.0 supported model catalog
MODEL_DISPLAY_NAMES: dict[str, str] = {
    "SoundcoreA3004": "Soundcore Q20i",
    "SoundcoreA3005": "Soundcore Q11i",
    "SoundcoreA3027": "Soundcore Life Q35",
    "SoundcoreA3028": "Soundcore Life Q30",
    "SoundcoreA3029": "Soundcore Life Tune",
    "SoundcoreA3030": "Soundcore Life Tune Pro",
    "SoundcoreA3031": "Soundcore Vortex",
    "SoundcoreA3033": "Soundcore Life 2 Neo",
    "SoundcoreA3035": "Soundcore Space One",
    "SoundcoreA3040": "Soundcore Space Q45",
    "SoundcoreA3062": "Soundcore Space One Pro",
    "SoundcoreA3116": "Soundcore Motion+",
    "SoundcoreA3330": "Soundcore C30i",
    "SoundcoreA3388": "Soundcore AeroClip",
    "SoundcoreA3876": "Soundcore V20i",
    "SoundcoreA3909": "Soundcore Liberty 2 Pro",
    "SoundcoreA3926": "Soundcore Life Dot 2S",
    "SoundcoreA3930": "Soundcore Liberty 2 Pro+",
    "SoundcoreA3931": "Soundcore Life Dot 2 NC",
    "SoundcoreA3933": "Soundcore Life Note 3",
    "SoundcoreA3935": "Soundcore Life A2 NC",
    "SoundcoreA3936": "Soundcore Space A40",
    "SoundcoreA3939": "Soundcore Life P3",
    "SoundcoreA3944": "Soundcore Life P2 Mini",
    "SoundcoreA3945": "Soundcore Life Note 3S",
    "SoundcoreA3947": "Soundcore Liberty 4 NC",
    "SoundcoreA3948": "Soundcore A20i",
    "SoundcoreA3949": "Soundcore P20i / R50i",
    "SoundcoreA3951": "Soundcore Liberty Air 2 Pro",
    "SoundcoreA3952": "Soundcore Liberty 3 Pro",
    "SoundcoreA3953": "Soundcore Liberty 4",
    "SoundcoreA3954": "Soundcore Liberty 4 Pro",
    "SoundcoreA3955": "Soundcore P40i",
    "SoundcoreA3957": "Soundcore Liberty 5",
    "SoundcoreA3959": "Soundcore R50i NC / P30i",
    "SoundcoreA3968": "Soundcore Sport X20",
    "SoundcoreD1101": "Soundcore C50i",
    "SoundcoreD1202": "Soundcore P31i",
    "SoundcoreD1202C": "Soundcore R60i NC",
    "SoundcoreD1301": "Soundcore Sleep A30",
    "SoundcoreD1402": "Soundcore Space 2",
}

# Ordered longest/most-specific first so e.g. 'r50i nc' matches before 'r50i'
BT_NAME_TO_MODEL: list[tuple[str, str]] = [
    ("liberty air 2 pro", "SoundcoreA3951"),
    ("liberty 2 pro+", "SoundcoreA3930"),
    ("liberty 2 pro", "SoundcoreA3909"),
    ("liberty 3 pro", "SoundcoreA3952"),
    ("liberty 4 pro", "SoundcoreA3954"),
    ("liberty 4 nc", "SoundcoreA3947"),
    ("liberty 4", "SoundcoreA3953"),
    ("liberty 5", "SoundcoreA3957"),
    ("space one pro", "SoundcoreA3062"),
    ("space one", "SoundcoreA3035"),
    ("space q45", "SoundcoreA3040"),
    ("space a40", "SoundcoreA3936"),
    ("space 2", "SoundcoreD1402"),
    ("life tune pro", "SoundcoreA3030"),
    ("life tune", "SoundcoreA3029"),
    ("life dot 2 nc", "SoundcoreA3931"),
    ("life dot 2s", "SoundcoreA3926"),
    ("life note 3s", "SoundcoreA3945"),
    ("life note 3", "SoundcoreA3933"),
    ("life p2 mini", "SoundcoreA3944"),
    ("life a2 nc", "SoundcoreA3935"),
    ("life 2 neo", "SoundcoreA3033"),
    ("life p3", "SoundcoreA3939"),
    ("life q35", "SoundcoreA3027"),
    ("life q30", "SoundcoreA3028"),
    ("sport x20", "SoundcoreA3968"),
    ("sleep a30", "SoundcoreD1301"),
    ("aeroclip", "SoundcoreA3388"),
    ("motion+", "SoundcoreA3116"),
    ("vortex", "SoundcoreA3031"),
    ("r60i nc", "SoundcoreD1202C"),
    ("r50i nc", "SoundcoreA3959"),
    ("p30i", "SoundcoreA3959"),
    ("p31i", "SoundcoreD1202"),
    ("p40i", "SoundcoreA3955"),
    ("p25i", "SoundcoreA3949"),
    ("p20i", "SoundcoreA3949"),
    ("r50i", "SoundcoreA3949"),
    ("a20i", "SoundcoreA3948"),
    ("c30i", "SoundcoreA3330"),
    ("c50i", "SoundcoreD1101"),
    ("v20i", "SoundcoreA3876"),
    ("q20i", "SoundcoreA3004"),
    ("q11i", "SoundcoreA3005"),
    ("q35", "SoundcoreA3027"),
    ("q30", "SoundcoreA3028"),
    ("q45", "SoundcoreA3040"),
]

SKIP_GET_TYPES = {"action", "importString"}


@dataclass
class CliRunResult:
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False


def model_display_name(model_id: str) -> str:
    return MODEL_DISPLAY_NAMES.get(model_id, model_id.replace("Soundcore", "Soundcore "))


def match_bt_name_to_model(bt_name: str) -> str | None:
    low = re.sub(r"\s+", " ", (bt_name or "").strip().lower())
    if not low:
        return None
    for keyword, model_id in BT_NAME_TO_MODEL:
        if keyword in low:
            return model_id
    return None


def parse_battery_percent(raw: Any) -> int | None:
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return max(0, min(100, int(round(raw))))
    text = str(raw).strip()
    if not text or text.lower() in ("unknown", "none", "n/a", "-"):
        return None
    frac = re.match(r"^(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)$", text)
    if frac:
        num, den = float(frac.group(1)), float(frac.group(2))
        if den > 0:
            return max(0, min(100, int(round((num / den) * 100))))
    pct = re.match(r"^(\d+(?:\.\d+)?)\s*%?$", text)
    if pct:
        return max(0, min(100, int(round(float(pct.group(1))))))
    return None


def parse_bool_like(raw: Any) -> bool:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, (int, float)):
        return bool(raw)
    return str(raw).strip().lower() in ("true", "yes", "1", "on", "connected")


def eq_raw_to_db(raw_values: list[int | float], fraction_digits: int = 1) -> list[float]:
    scale = 10 ** max(0, int(fraction_digits))
    return [round(float(v) / scale, fraction_digits) for v in raw_values]


def eq_db_to_cli_str(
    db_values: list[int | float],
    fraction_digits: int = 1,
    min_raw: int = -120,
    max_raw: int = 134,
) -> str:
    scale = 10 ** max(0, int(fraction_digits))
    encoded: list[str] = []
    for v in db_values:
        iv = max(min_raw, min(max_raw, int(round(float(v) * scale))))
        encoded.append(str(iv))
    return ",".join(encoded)


def parse_paired_devices_output(stdout: str) -> list[dict[str, Any]]:
    devices: list[dict[str, Any]] = []
    for raw_line in stdout.splitlines():
        line = raw_line.strip()
        if not line or line.lower().startswith("device model"):
            continue
        mac_match = re.search(r"([0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5})", line)
        if not mac_match:
            continue
        mac = mac_match.group(1).upper()
        parts = re.split(r"\t+|\s{2,}", line)
        model = parts[0].strip() if parts else "Unknown"
        demo = len(parts) >= 3 and parts[2].strip().lower() == "yes"
        devices.append(
            {
                "model": model,
                "displayName": model_display_name(model),
                "mac": mac,
                "demo": demo,
                "btConnected": False,
            }
        )
    devices.sort(key=lambda d: (d["demo"], 0 if d["model"] == "SoundcoreD1202C" else 1, d["displayName"]))
    return devices


def unwrap_setting_value(item: dict[str, Any]) -> Any:
    val = item.get("value")
    if isinstance(val, dict) and "value" in val:
        return val["value"]
    return val


def translate_cli_error(stderr: str, timed_out: bool = False) -> tuple[str, str]:
    if timed_out:
        return (
            "timeout",
            "Quá thời gian phản hồi từ tai nghe. Hãy kiểm tra xem tai nghe có đang kết nối với điện thoại khác hoặc đã ngủ không, rồi bấm Kết nối lại.",
        )
    low = (stderr or "").lower()
    if "0x80072740" in low or "only one usage of each socket" in low:
        return (
            "socket_busy",
            "Cổng Bluetooth đang bị app OpenSCQ30 gốc hoặc tiến trình khác chiếm giữ. Bấm Kết nối lại để tự giải phóng.",
        )
    if (
        "0x8007274c" in low
        or "0x8007274d" in low
        or "0x80072750" in low
        or "host was down" in low
        or "device not found" in low
        or "timed out" in low
        or "unreachable" in low
        or "not connected" in low
        or "failed to connect" in low
        or "refused" in low
        or "10060" in low
        or "10051" in low
        or "10064" in low
    ):
        return (
            "disconnected",
            "Tai nghe chưa kết nối Bluetooth chủ động với PC (có thể đang trong hộp sạc hoặc đang giữ kết nối trên điện thoại). Hãy kiểm tra Bluetooth rồi bấm Kết nối lại.",
        )
    if "not paired" in low or "no such device" in low:
        return (
            "not_paired",
            "Tai nghe chưa được ghép đôi trong danh sách điều khiển. Hãy ghép đôi trên Bluetooth Windows rồi bấm Thêm thiết bị.",
        )
    clean = stderr.strip().splitlines()[-1] if stderr.strip() else "Lỗi kết nối không xác định."
    return ("unknown", f"Không thể giao tiếp với tai nghe: {clean}")


def format_cli_set_arg(setting_id: str, value: Any, setting_meta: dict[str, Any] | None) -> str:
    stype = (setting_meta or {}).get("type", "")
    spec = (setting_meta or {}).get("setting", {}) if isinstance(setting_meta, dict) else {}

    if stype == "equalizer" or setting_id == "volumeAdjustments":
        if isinstance(value, str):
            return f"{setting_id}={value}"
        fd = int(spec.get("fractionDigits", 1))
        min_v = int(spec.get("min", -120))
        max_v = int(spec.get("max", 134))
        return f"{setting_id}={eq_db_to_cli_str(list(value), fd, min_v, max_v)}"

    if stype == "toggle" or isinstance(value, bool):
        return f"{setting_id}={'true' if parse_bool_like(value) else 'false'}"

    if stype == "optionalSelect":
        if value is None or str(value).strip() == "":
            return f"{setting_id}="
        return f"{setting_id}={value}"

    if stype == "modifiableSelect":
        if isinstance(value, dict):
            op = value.get("op", "select")
            name = str(value.get("name", ""))
            if op == "add":
                return f"{setting_id}=+{name}"
            if op == "remove":
                return f"{setting_id}=-{name}"
            if name.startswith(("+", "-")):
                name = "\\" + name
            return f"{setting_id}={name}"
        return f"{setting_id}={value}"

    if stype in ("multiSelectWithRemove", "multiSelect"):
        if isinstance(value, list):
            return f"{setting_id}={','.join(str(x) for x in value)}"
        return f"{setting_id}={value}"

    if stype == "action":
        return f"{setting_id}=true"

    return f"{setting_id}={value}"


def enumerate_windows_bluetooth_devices() -> list[dict[str, Any]]:
    """Fast (~20ms) native Win32 bthprops.cpl Bluetooth device scan — zero PowerShell overhead."""
    if sys.platform != "win32":
        return []
    try:
        from ctypes import wintypes

        class BLUETOOTH_DEVICE_SEARCH_PARAMS(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("fReturnAuthenticated", wintypes.BOOL),
                ("fReturnRemembered", wintypes.BOOL),
                ("fReturnUnknown", wintypes.BOOL),
                ("fReturnConnected", wintypes.BOOL),
                ("fIssueInquiry", wintypes.BOOL),
                ("cTimeoutMultiplier", ctypes.c_ubyte),
                ("hRadio", ctypes.c_void_p),
            ]

        class SYSTEMTIME(ctypes.Structure):
            _fields_ = [
                (f, wintypes.WORD)
                for f in ("wYear", "wMonth", "wDayOfWeek", "wDay", "wHour", "wMinute", "wSecond", "wMilliseconds")
            ]

        class BLUETOOTH_DEVICE_INFO(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("Address", ctypes.c_uint64),
                ("ulClassofDevice", wintypes.ULONG),
                ("fConnected", wintypes.BOOL),
                ("fRemembered", wintypes.BOOL),
                ("fAuthenticated", wintypes.BOOL),
                ("stLastSeen", SYSTEMTIME),
                ("stLastUsed", SYSTEMTIME),
                ("szName", wintypes.WCHAR * 248),
            ]

        bth = ctypes.WinDLL("bthprops.cpl")
        bth.BluetoothFindFirstDevice.restype = ctypes.c_void_p
        bth.BluetoothFindFirstDevice.argtypes = [
            ctypes.POINTER(BLUETOOTH_DEVICE_SEARCH_PARAMS),
            ctypes.POINTER(BLUETOOTH_DEVICE_INFO),
        ]
        bth.BluetoothFindNextDevice.restype = wintypes.BOOL
        bth.BluetoothFindNextDevice.argtypes = [ctypes.c_void_p, ctypes.POINTER(BLUETOOTH_DEVICE_INFO)]
        bth.BluetoothFindDeviceClose.argtypes = [ctypes.c_void_p]

        params = BLUETOOTH_DEVICE_SEARCH_PARAMS()
        params.dwSize = ctypes.sizeof(params)
        params.fReturnAuthenticated = True
        params.fReturnRemembered = True
        params.fReturnConnected = True
        params.fReturnUnknown = False
        params.fIssueInquiry = False

        info = BLUETOOTH_DEVICE_INFO()
        info.dwSize = ctypes.sizeof(info)
        handle = bth.BluetoothFindFirstDevice(ctypes.byref(params), ctypes.byref(info))
        if not handle:
            return []

        results: list[dict[str, Any]] = []
        try:
            while True:
                mac = ":".join(f"{(info.Address >> (8 * i)) & 0xFF:02X}" for i in range(5, -1, -1))
                results.append(
                    {
                        "name": info.szName.strip(),
                        "mac": mac,
                        "connected": bool(info.fConnected),
                    }
                )
                if not bth.BluetoothFindNextDevice(handle, ctypes.byref(info)):
                    break
        finally:
            bth.BluetoothFindDeviceClose(handle)
        return results
    except Exception:
        return []


class OpenSCQ30Bridge:
    """Serialized, timeout-safe wrapper around openscq30-cli.exe with update coalescing."""

    def __init__(self, cli_path: Path | str) -> None:
        self.cli_path = Path(cli_path)
        self._lock = threading.RLock()
        self._schema_cache: dict[str, dict[str, Any]] = {}
        self._last_rfcomm_ts: float = 0.0
        # Coalescing state: when rapid UI changes arrive while RFCOMM is busy, merge latest updates
        self._pending_lock = threading.Lock()
        self._pending_updates: dict[str, dict[str, Any]] = {}
        self._pending_refresh_schema: dict[str, bool] = {}

    def _cooldown(self, min_gap: float = 0.16) -> None:
        wait = min_gap - (time.monotonic() - self._last_rfcomm_ts)
        if wait > 0:
            time.sleep(wait)

    def _mark_rfcomm_done(self) -> None:
        self._last_rfcomm_ts = time.monotonic()

    def kill_conflicting_gui(self) -> bool:
        try:
            res = subprocess.run(
                ["taskkill", "/F", "/IM", "openscq30-gui.exe"],
                capture_output=True,
                text=True,
                timeout=4,
                creationflags=CREATE_NO_WINDOW,
            )
            if res.returncode == 0:
                time.sleep(0.4)
                return True
        except Exception:
            pass
        return False

    def _decode(self, raw: bytes | str | None) -> str:
        if raw is None:
            return ""
        if isinstance(raw, str):
            return raw
        return raw.decode("utf-8-sig", errors="replace")

    def _run_cli(self, args: list[str], timeout: float = 12.0) -> CliRunResult:
        if not self.cli_path.exists():
            return CliRunResult(1, "", f"Không tìm thấy {self.cli_path}", False)
        cmd = [str(self.cli_path), *args]
        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                timeout=timeout,
                creationflags=CREATE_NO_WINDOW,
            )
            return CliRunResult(
                res.returncode,
                self._decode(res.stdout),
                self._decode(res.stderr),
                False,
            )
        except subprocess.TimeoutExpired:
            return CliRunResult(124, "", "Command timed out", True)
        except OSError as exc:
            return CliRunResult(1, "", str(exc), False)

    def list_paired_devices(self) -> list[dict[str, Any]]:
        with self._lock:
            res = self._run_cli(["paired-devices", "list"], timeout=8.0)
            if res.returncode != 0:
                return []
            return parse_paired_devices_output(res.stdout)

    def pair_device(self, mac: str, model: str) -> bool:
        with self._lock:
            res = self._run_cli(
                ["paired-devices", "add", "--mac-address", mac.upper(), "--model", model],
                timeout=8.0,
            )
            return res.returncode == 0

    def auto_discover_windows_soundcore(self) -> list[dict[str, Any]]:
        """Discover ALL paired Windows Soundcore Bluetooth devices (~20ms) and register any new ones."""
        existing = self.list_paired_devices()
        existing_macs = {d["mac"].upper() for d in existing}

        bt_devices = enumerate_windows_bluetooth_devices()
        connected_map = {d["mac"].upper(): d["connected"] for d in bt_devices}

        added_any = False
        for bt in bt_devices:
            mac = bt["mac"].upper()
            name = bt["name"]
            if mac in existing_macs:
                continue
            model_id = match_bt_name_to_model(name)
            if model_id and self.pair_device(mac, model_id):
                existing_macs.add(mac)
                added_any = True

        devices = self.list_paired_devices() if added_any else existing
        for d in devices:
            d["btConnected"] = connected_map.get(d["mac"].upper(), False)
        # Put currently BT-connected real devices at the top!
        devices.sort(
            key=lambda d: (
                d["demo"],
                0 if d.get("btConnected") else 1,
                0 if d["model"] == "SoundcoreD1202C" else 1,
                d["displayName"],
            )
        )
        return devices

    def _run_with_retry_on_busy(self, args: list[str], timeout: float = 12.0) -> CliRunResult:
        self._cooldown()
        res = self._run_cli(args, timeout=timeout)
        self._mark_rfcomm_done()
        if res.timed_out or res.returncode == 0:
            return res

        low = res.stderr.lower()
        if "0x80072740" in low or "only one usage" in low:
            if self.kill_conflicting_gui():
                self._cooldown(0.35)
                res = self._run_cli(args, timeout=timeout)
                self._mark_rfcomm_done()
        elif "device not found" in low:
            time.sleep(0.45)
            res = self._run_cli(args, timeout=timeout)
            self._mark_rfcomm_done()
        return res

    def fetch_device_state(self, mac: str, refresh_schema: bool = True) -> dict[str, Any]:
        mac = mac.upper()
        with self._lock:
            schema = self._schema_cache.get(mac)
            if refresh_schema or not schema:
                res = self._run_with_retry_on_busy(
                    ["device", "--mac-address", mac, "list-settings", "--json", "--no-categories"],
                    timeout=11.0,
                )
                if res.returncode != 0:
                    code, msg = translate_cli_error(res.stderr or res.stdout, res.timed_out)
                    return {"ok": False, "errorCode": code, "error": msg, "mac": mac}
                try:
                    schema = json.loads(res.stdout)
                except json.JSONDecodeError:
                    return {
                        "ok": False,
                        "errorCode": "parse_error",
                        "error": "Không đọc được cấu trúc thông số từ tai nghe.",
                        "mac": mac,
                    }
                self._schema_cache[mac] = schema

            get_ids = [
                sid
                for sid, meta in schema.items()
                if isinstance(meta, dict) and meta.get("type") not in SKIP_GET_TYPES
            ]
            args = ["device", "--mac-address", mac, "setting", "--json"]
            for sid in get_ids:
                args.extend(["-g", sid])

            res = self._run_with_retry_on_busy(args, timeout=11.0)
            if res.returncode != 0:
                code, msg = translate_cli_error(res.stderr or res.stdout, res.timed_out)
                return {"ok": False, "errorCode": code, "error": msg, "mac": mac}

            try:
                raw_items = json.loads(res.stdout)
            except json.JSONDecodeError:
                return {
                    "ok": False,
                    "errorCode": "parse_error",
                    "error": "Dữ liệu phản hồi từ tai nghe không hợp lệ.",
                    "mac": mac,
                }

            values: dict[str, Any] = {}
            for item in raw_items:
                sid = item.get("settingId")
                if sid:
                    values[sid] = unwrap_setting_value(item)

            return self._build_normalized_payload(mac, schema, values)

    def set_settings(
        self,
        mac: str,
        updates: dict[str, Any],
        refresh_schema_after: bool = False,
    ) -> dict[str, Any]:
        """Coalesce rapid updates and execute set + readback in ONE RFCOMM handshake."""
        mac = mac.upper()
        with self._pending_lock:
            self._pending_updates.setdefault(mac, {}).update(updates)
            self._pending_refresh_schema[mac] = (
                self._pending_refresh_schema.get(mac, False) or refresh_schema_after
            )

        with self._lock:
            with self._pending_lock:
                batch = self._pending_updates.pop(mac, {})
                need_schema = self._pending_refresh_schema.pop(mac, False)

            if not batch:
                # An earlier queued call already flushed our coalesced updates
                return self.fetch_device_state(mac, refresh_schema=need_schema)

            schema = self._schema_cache.get(mac)
            if not schema:
                init = self.fetch_device_state(mac, refresh_schema=True)
                if not init.get("ok"):
                    return init
                schema = self._schema_cache.get(mac, {})

            valid_updates = [(k, v) for k, v in batch.items() if k in schema]
            if not valid_updates:
                return self.fetch_device_state(mac, refresh_schema=need_schema)

            should_refresh_schema = need_schema or any(
                k in ("customEqualizerProfile", "dualConnectionsDevices", "importCustomEqualizerProfiles")
                for k, _ in valid_updates
            )

            args = ["device", "--mac-address", mac, "setting", "--json"]
            for sid, val in valid_updates:
                args.extend(["-s", format_cli_set_arg(sid, val, schema.get(sid))])

            if not should_refresh_schema:
                get_ids = [
                    sid
                    for sid, meta in schema.items()
                    if isinstance(meta, dict) and meta.get("type") not in SKIP_GET_TYPES
                ]
                for sid in get_ids:
                    args.extend(["-g", sid])

            res = self._run_with_retry_on_busy(args, timeout=11.0)
            if res.returncode != 0:
                code, msg = translate_cli_error(res.stderr or res.stdout, res.timed_out)
                return {"ok": False, "errorCode": code, "error": msg, "mac": mac}

            if should_refresh_schema:
                return self.fetch_device_state(mac, refresh_schema=True)

            try:
                raw_items = json.loads(res.stdout)
            except json.JSONDecodeError:
                return self.fetch_device_state(mac, refresh_schema=False)

            values: dict[str, Any] = {}
            for item in raw_items:
                sid = item.get("settingId")
                if sid:
                    values[sid] = unwrap_setting_value(item)
            return self._build_normalized_payload(mac, schema, values)

    def _build_normalized_payload(
        self,
        mac: str,
        schema: dict[str, Any],
        values: dict[str, Any],
    ) -> dict[str, Any]:
        eq_meta = schema.get("volumeAdjustments", {}).get("setting", {})
        frac_digits = int(eq_meta.get("fractionDigits", 1))
        raw_eq = values.get("volumeAdjustments")
        eq_db = (
            eq_raw_to_db(raw_eq, frac_digits)
            if isinstance(raw_eq, list)
            else [0.0] * len(eq_meta.get("bandHz", [100, 200, 400, 800, 1600, 3200, 6400, 12800]))
        )

        battery = {
            "left": parse_battery_percent(values.get("batteryLevelLeft")),
            "right": parse_battery_percent(values.get("batteryLevelRight")),
            "case": parse_battery_percent(values.get("caseBatteryLevel")),
            "chargingLeft": parse_bool_like(values.get("isChargingLeft")),
            "chargingRight": parse_bool_like(values.get("isChargingRight")),
            "hasCase": "caseBatteryLevel" in schema,
        }

        capabilities = {
            "transparencyMode": "transparencyMode" in schema,
            "realTimeAdaptive": "realTimeAdaptiveNoiseCanceling" in schema,
            "adaptiveSensitivity": "adaptiveNoiseCancelingSensitivityLevel" in schema,
            "windNoise": "windNoiseSuppression" in schema,
            "spatialAudio": "spatialAudio" in schema,
            "surroundSound": "surroundSound" in schema,
            "ldac": "ldac" in schema,
            "limitHighVolume": "limitHighVolume" in schema,
            "dualConnections": "dualConnections" in schema,
            "modeCycle": "normalModeInCycle" in schema,
            "equalizerImportExport": "importCustomEqualizerProfiles" in schema,
        }

        return {
            "ok": True,
            "mac": mac,
            "connected": True,
            "schema": schema,
            "values": values,
            "eqDb": eq_db,
            "battery": battery,
            "capabilities": capabilities,
            "timestamp": int(time.time()),
        }

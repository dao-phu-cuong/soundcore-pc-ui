"""Unit tests for Soundcore PC v2.0 backend."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.cli_bridge import (
    OpenSCQ30Bridge,
    eq_db_to_cli_str,
    eq_raw_to_db,
    format_cli_set_arg,
    match_bt_name_to_model,
    parse_battery_percent,
    parse_paired_devices_output,
    translate_cli_error,
)
from app.store import ConfigStore


class TestCliBridgeHelpers(unittest.TestCase):
    def test_parse_battery_fraction_and_percent(self) -> None:
        self.assertEqual(parse_battery_percent("9/10"), 90)
        self.assertEqual(parse_battery_percent("10/10"), 100)
        self.assertEqual(parse_battery_percent("4/5"), 80)
        self.assertEqual(parse_battery_percent("75%"), 75)
        self.assertIsNone(parse_battery_percent("Unknown"))
        self.assertIsNone(parse_battery_percent(None))

    def test_eq_conversion_and_clamping(self) -> None:
        self.assertEqual(eq_raw_to_db([-120, 0, 25, 134], 1), [-12.0, 0.0, 2.5, 13.4])
        encoded = eq_db_to_cli_str([-15.0, -4.2, 0, 3.55, 20.0], 1, -120, 134)
        self.assertEqual(encoded, "-120,-42,0,36,134")

    def test_match_40_models_specificity(self) -> None:
        self.assertEqual(match_bt_name_to_model("soundcore R60i NC"), "SoundcoreD1202C")
        self.assertEqual(match_bt_name_to_model("soundcore R50i NC"), "SoundcoreA3959")
        self.assertEqual(match_bt_name_to_model("soundcore R50i"), "SoundcoreA3949")
        self.assertEqual(match_bt_name_to_model("soundcore Liberty 4 Pro"), "SoundcoreA3954")
        self.assertEqual(match_bt_name_to_model("soundcore Liberty 4 NC"), "SoundcoreA3947")
        self.assertEqual(match_bt_name_to_model("soundcore Liberty 4"), "SoundcoreA3953")
        self.assertEqual(match_bt_name_to_model("soundcore Space One Pro"), "SoundcoreA3062")
        self.assertEqual(match_bt_name_to_model("soundcore Life Q30"), "SoundcoreA3028")
        self.assertIsNone(match_bt_name_to_model("AirPods Pro"))

    def test_parse_paired_devices_table(self) -> None:
        sample = (
            "Device Model   \tMAC Address      \tDemo Mode\n"
            "SoundcoreA3959 \tAA:BB:CC:DD:EE:02\tNo       \n"
            "SoundcoreD1202C\tAA:BB:CC:DD:EE:01\tNo       \n"
        )
        parsed = parse_paired_devices_output(sample)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["model"], "SoundcoreD1202C")
        self.assertEqual(parsed[0]["displayName"], "Soundcore R60i NC")
        self.assertEqual(parsed[1]["displayName"], "Soundcore R50i NC / P30i")

    def test_format_cli_set_args(self) -> None:
        self.assertEqual(
            format_cli_set_arg("windNoiseSuppression", True, {"type": "toggle"}),
            "windNoiseSuppression=true",
        )
        self.assertEqual(
            format_cli_set_arg("leftTriplePress", None, {"type": "optionalSelect"}),
            "leftTriplePress=",
        )
        self.assertEqual(
            format_cli_set_arg(
                "customEqualizerProfile",
                {"op": "add", "name": "My Bass"},
                {"type": "modifiableSelect"},
            ),
            "customEqualizerProfile=+My Bass",
        )

    def test_translate_cli_errors_and_timeout(self) -> None:
        code_t, msg_t = translate_cli_error("", timed_out=True)
        self.assertEqual(code_t, "timeout")
        self.assertIn("Quá thời gian", msg_t)

        code_b, _ = translate_cli_error("Only one usage of each socket address (0x80072740)")
        self.assertEqual(code_b, "socket_busy")

        code_d, _ = translate_cli_error("Error: connection: device not found")
        self.assertEqual(code_d, "disconnected")

        code_h, _ = translate_cli_error("destination host was down. (0x80072750)")
        self.assertEqual(code_h, "disconnected")

    def test_missing_cli_never_raises(self) -> None:
        bridge = OpenSCQ30Bridge(Path("nonexistent_openscq30_cli.exe"))
        res = bridge.fetch_device_state("AA:BB:CC:DD:EE:01")
        self.assertFalse(res["ok"])
        self.assertIn("error", res)


class TestConfigStore(unittest.TestCase):
    def test_store_preferences_window_bounds_and_presets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "config.json"
            store = ConfigStore(cfg)
            self.assertFalse(store.always_on_top)
            self.assertTrue(store.hotkeys_enabled)
            self.assertIsNone(store.window_bounds)

            store.set_always_on_top(True)
            store.set_hotkeys_enabled(False)
            store.set_window_bounds(120, 80, 445, 860)

            reloaded = ConfigStore(cfg)
            self.assertTrue(reloaded.always_on_top)
            self.assertFalse(reloaded.hotkeys_enabled)
            self.assertEqual(reloaded.window_bounds, {"x": 120, "y": 80, "width": 445, "height": 860})

            created = store.add_quick_preset(
                "Học tiếng Anh",
                "Giọng nói rõ nét",
                {"presetEqualizerProfile": "Podcast"},
            )
            self.assertEqual(len(store.list_quick_presets()), 5)
            self.assertFalse(store.delete_quick_preset("focus"))
            self.assertTrue(store.delete_quick_preset(created["id"]))


if __name__ == "__main__":
    unittest.main()

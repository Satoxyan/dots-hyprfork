#!/usr/bin/env python3
"""Tests for sync_yapfast_theme.sh (run: python3 test_sync_yapfast_theme.py)."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("sync_yapfast_theme.sh")
COLOUR_TOKENS = {
    "rail", "sidebar", "panel", "chat", "stage", "raised", "field", "sunken",
    "hover", "active", "row-hover", "line", "edge", "outline", "outline-chat",
    "outline-field", "text", "secondary", "muted", "faint", "accent",
    "accent-hover", "on-accent", "accent-soft", "danger", "danger-hover",
    "on-danger", "live", "loud", "link", "button-default",
    "button-default-hover", "overlay", "shimmer", "reply-spine", "tooltip",
    "avatar",
}


def palette(dark):
    if dark:
        return {
            "background": "#161313", "on_surface": "#e9e1e0",
            "surface": "#161313", "surface_dim": "#161313",
            "surface_container_lowest": "#100d0e",
            "surface_container_low": "#1e1b1b",
            "surface_container": "#221f1f",
            "surface_container_high": "#2d2929",
            "surface_container_highest": "#383434",
            "on_surface_variant": "#ccc5c5", "outline": "#958f8f",
            "outline_variant": "#4a4646", "primary": "#debfc2",
            "on_primary": "#3f2b2e", "error": "#ffb4ab",
            "on_error": "#690005",
        }
    return {
        "background": "#fef7ff", "on_surface": "#1d1b20",
        "surface": "#fef7ff", "surface_dim": "#ded8e1",
        "surface_container_lowest": "#ffffff",
        "surface_container_low": "#f7f2fa",
        "surface_container": "#f3edf7",
        "surface_container_high": "#ece6f0",
        "surface_container_highest": "#e6e0e9",
        "on_surface_variant": "#49454f", "outline": "#79747e",
        "outline_variant": "#cac4d0", "primary": "#6750a4",
        "on_primary": "#ffffff", "error": "#ba1a1a",
        "on_error": "#ffffff",
    }


class SyncYapfastThemeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="sync-yapfast-test-"))
        self.data_home = self.tmp / "data"
        self.state_home = self.tmp / "state"
        self.data_dir = self.data_home / "yapfast"
        self.layout_path = self.data_dir / "layout.json"
        self.colours_path = self.state_home / "quickshell/user/generated/yapfast-colors.json"
        self.colours_path.parent.mkdir(parents=True)
        self.data_dir.mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_sync(self):
        env = os.environ | {
            "HOME": str(self.tmp),
            "XDG_DATA_HOME": str(self.data_home),
            "XDG_STATE_HOME": str(self.state_home),
        }
        return subprocess.run([str(SCRIPT)], env=env, capture_output=True, text=True)

    def write_colours(self, colours):
        self.colours_path.write_text(json.dumps(colours))

    def read_layout(self):
        return json.loads(self.layout_path.read_text())

    def test_dark_palette_merges_and_selects_theme(self):
        colours = palette(True)
        self.write_colours(colours)
        self.layout_path.write_text(json.dumps({
            "theme": "bonfire",
            "previous_theme": "void",
            "zoom": 1.2,
            "custom_themes": [{
                "id": "custom:1", "name": "Other", "base": "yap",
                "dark": True, "colours": {"chat": "#123456"},
            }],
        }))

        result = self.run_sync()

        self.assertEqual(result.returncode, 0, result.stderr)
        layout = self.read_layout()
        self.assertEqual(layout["theme"], "custom:2")
        self.assertEqual(layout["previous_theme"], "bonfire")
        self.assertEqual(layout["zoom"], 1.2)
        self.assertEqual(layout["custom_themes"][0]["name"], "Other")
        theme = layout["custom_themes"][1]
        self.assertEqual(theme["id"], "custom:2")
        self.assertEqual(theme["name"], "Matugen")
        self.assertEqual(theme["base"], "yap")
        self.assertIs(theme["dark"], True)
        c = theme["colours"]
        self.assertEqual(set(c), COLOUR_TOKENS)
        expected = {
            "rail": colours["surface_dim"],
            "sidebar": colours["surface_container_low"],
            "panel": colours["surface_dim"],
            "chat": colours["surface_container"],
            "stage": colours["surface_container"],
            "raised": colours["surface_container_high"],
            "field": colours["surface_container_high"],
            "sunken": colours["surface_container_lowest"],
            "hover": colours["on_surface"] + "14",
            "active": colours["surface_container_highest"],
            "row-hover": colours["on_surface"] + "0f",
            "line": colours["outline_variant"],
            "edge": colours["outline_variant"],
            "outline": colours["outline_variant"],
            "outline-chat": colours["outline_variant"],
            "outline-field": colours["outline_variant"],
            "text": colours["on_surface"],
            "secondary": colours["on_surface_variant"],
            "muted": colours["outline"],
            "faint": colours["outline_variant"],
            "accent": colours["primary"],
            "on-accent": colours["on_primary"],
            "accent-soft": colours["primary"] + "26",
            "danger": colours["error"],
            "on-danger": colours["on_error"],
            "live": "#3ecf7e",
            "loud": "#ff8c42",
            "link": colours["primary"],
            "button-default": colours["surface_container_high"],
            "button-default-hover": colours["surface_container_highest"],
            "overlay": "#ffffff",
            "shimmer": "#ffffff10",
            "reply-spine": colours["outline_variant"],
            "tooltip": colours["surface_container_lowest"],
            "avatar": colours["outline"],
        }
        for key, value in expected.items():
            self.assertEqual(c[key], value, key)
        for key in ("accent-hover", "danger-hover"):
            self.assertRegex(c[key], r"^#[0-9a-f]{6}$")
            self.assertNotEqual(c[key], c["accent" if key == "accent-hover" else "danger"])

        if shutil.which("yapfast"):
            export = self.tmp / "export"
            exported = subprocess.run(
                ["yapfast", "theme", "export", "Matugen", str(export),
                 "--author", "matugen", "--data-dir", str(self.data_dir)],
                capture_output=True, text=True,
            )
            self.assertEqual(exported.returncode, 0, exported.stderr)
            checked = subprocess.run(
                ["yapfast", "theme", "check", str(export)],
                capture_output=True, text=True,
            )
            self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)

    def test_light_palette_keeps_id_and_updates_mode(self):
        self.write_colours(palette(True))
        self.layout_path.write_text(json.dumps({"theme": "bonfire"}))
        self.assertEqual(self.run_sync().returncode, 0)

        colours = palette(False)
        self.write_colours(colours)
        result = self.run_sync()

        self.assertEqual(result.returncode, 0, result.stderr)
        layout = self.read_layout()
        self.assertEqual(layout["theme"], "custom:1")
        self.assertEqual(layout["previous_theme"], "bonfire")
        self.assertEqual(len(layout["custom_themes"]), 1)
        theme = layout["custom_themes"][0]
        self.assertEqual(theme["id"], "custom:1")
        self.assertIs(theme["dark"], False)
        c = theme["colours"]
        self.assertEqual(c["rail"], colours["surface_dim"])
        self.assertEqual(c["accent"], colours["primary"])
        self.assertEqual(c["hover"], colours["on_surface"] + "0f")
        self.assertEqual(c["row-hover"], colours["on_surface"] + "0a")
        self.assertEqual(c["accent-soft"], colours["primary"] + "2e")
        self.assertEqual(c["live"], "#1f9d55")
        self.assertEqual(c["loud"], "#d9622b")
        self.assertEqual(c["overlay"], "#000000")
        self.assertEqual(c["shimmer"], "#ffffff66")

    def test_missing_input_leaves_layout_untouched(self):
        original = '{"theme": "bonfire", "zoom": 1.2}'
        self.layout_path.write_text(original)

        result = self.run_sync()

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.layout_path.read_text(), original)


if __name__ == "__main__":
    unittest.main()

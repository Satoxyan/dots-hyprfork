#!/usr/bin/env python3
"""Tests for sync_rscode_theme.sh (run: python3 test_sync_rscode_theme.py)."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("sync_rscode_theme.sh")


class SyncRscodeThemeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="sync-rscode-test-"))
        self.state_home = self.tmp / "state"
        self.colours_path = self.state_home / "quickshell/user/generated/rscode-colors.json"
        self.colours_path.parent.mkdir(parents=True)
        self.settings_path = self.tmp / ".rscode/User/settings.json"
        self.settings_path.parent.mkdir(parents=True)
        self.write_settings({"git.autofetch": True})

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_sync(self):
        env = os.environ | {"HOME": str(self.tmp), "XDG_STATE_HOME": str(self.state_home)}
        return subprocess.run([str(SCRIPT)], env=env, capture_output=True, text=True)

    def write_payload(self, theme="Dark 2026", colour="#112233"):
        self.colours_path.write_text(json.dumps({
            "theme": theme,
            "colorCustomizations": {"focusBorder": colour, "editor.background": colour},
            "tokenColorCustomizations": {"keywords": {"foreground": colour}},
        }))

    def write_settings(self, value):
        self.settings_path.write_text(json.dumps(value, indent=4) + "\n")

    def read_settings(self):
        return json.loads(self.settings_path.read_text())

    def test_merges_matugen_settings_and_keeps_user_values(self):
        self.write_settings({
            "git.autofetch": True,
            "workbench.colorCustomizations": {"custom.userColour": "#abcdef", "focusBorder": "#000000"},
            "editor.tokenColorCustomizations": {"comments": {"foreground": "#777777"}},
        })
        self.write_payload()
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        settings = self.read_settings()
        self.assertEqual(settings["git.autofetch"], True)
        self.assertEqual(settings["workbench.colorTheme"], "Dark 2026")
        self.assertEqual(settings["workbench.colorCustomizations"]["focusBorder"], "#112233")
        self.assertEqual(settings["workbench.colorCustomizations"]["custom.userColour"], "#abcdef")
        self.assertEqual(settings["editor.tokenColorCustomizations"]["keywords"], {"foreground": "#112233"})
        self.assertEqual(settings["editor.tokenColorCustomizations"]["comments"], {"foreground": "#777777"})

    def test_switches_mode_and_preserves_file_mode(self):
        self.settings_path.chmod(0o600)
        self.write_payload()
        self.assertEqual(self.run_sync().returncode, 0)
        self.write_payload(theme="Light 2026", colour="#fef7ff")
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        settings = self.read_settings()
        self.assertEqual(settings["workbench.colorTheme"], "Light 2026")
        self.assertEqual(settings["workbench.colorCustomizations"]["focusBorder"], "#fef7ff")
        self.assertEqual(self.settings_path.stat().st_mode & 0o777, 0o600)

    def test_reads_jsonc_settings(self):
        self.settings_path.write_text("""{
            // user comment
            "git.autofetch": true,
            "workbench.colorCustomizations": {
                "custom.userColour": "#abcdef", /* block */
            },
        }
""")
        self.write_payload()
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        settings = self.read_settings()
        self.assertEqual(settings["git.autofetch"], True)
        self.assertEqual(settings["workbench.colorCustomizations"]["custom.userColour"], "#abcdef")

    def test_missing_settings_is_a_noop(self):
        self.settings_path.unlink()
        self.write_payload()
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.settings_path.exists())

    def test_missing_payload_fails(self):
        result = self.run_sync()
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()

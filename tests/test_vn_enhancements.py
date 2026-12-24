# -*- coding: utf-8 -*-
"""Kiểm thử cho các tính năng mới & bản Việt hóa v1.0.0."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import agy_patcher  # noqa: E402
from agypatch import config, engine, inject as l0, recipes, verify  # noqa: E402
from tools import check_launcher  # noqa: E402


class AutoSelectRecipeTests(unittest.TestCase):
    def test_select_best_recipe_picks_highest_matching_set(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rdir = root / "recipes"
            rdir.mkdir()
            (rdir / "1.0.json").write_text(json.dumps({
                "schema": 1, "name": "1.0", "recipes": [
                    {"id": "a.1", "anchor": "OLD_ANCHOR_ONLY_V1_ZZZZZZZZZZ",
                     "replacement": "NEW_ANCHOR_ONLY_V1", "mode": "raw", "enabled": True},
                ],
            }), encoding="utf-8")
            (rdir / "2.0.json").write_text(json.dumps({
                "schema": 1, "name": "2.0", "recipes": [
                    {"id": "b.1", "anchor": "LIVE_ANCHOR_ONE_YYYYYYYYYYYY",
                     "replacement": "PATCHED_ONE_YYYYYY", "mode": "raw", "enabled": True},
                    {"id": "b.2", "anchor": "LIVE_ANCHOR_TWO_YYYYYYYYYYYY",
                     "replacement": "PATCHED_TWO_YYYYYY", "mode": "raw", "enabled": True},
                ],
            }), encoding="utf-8")
            # Bộ nháp 0 rule bật phải bị bỏ qua
            (rdir / "9.9-draft.json").write_text(json.dumps({
                "schema": 1, "name": "draft", "recipes": [
                    {"id": "d.1", "anchor": "LIVE_ANCHOR_ONE_YYYYYYYYYYYY",
                     "replacement": "PATCHED_ONE_YYYYYY", "mode": "raw", "enabled": False},
                ],
            }), encoding="utf-8")

            exe = root / "language_server.exe"
            data = (b"\x00" * 100 + b"LIVE_ANCHOR_ONE_YYYYYYYYYYYY"
                    + b"\x00" * 100 + b"LIVE_ANCHOR_TWO_YYYYYYYYYYYY" + b"\x00" * 100)
            exe.write_bytes(data)

            with mock.patch.object(engine, "product_version", return_value="2.0"):
                rp, rs = recipes.select_best_recipe(exe, data, recipes_dir=rdir)
            self.assertEqual(rp.name, "2.0.json")
            self.assertEqual(rs.name, "2.0")


class MultiOsWorkspaceDiscoveryTests(unittest.TestCase):
    def test_recent_workspaces_supports_xdg_config_home_on_linux(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = root / "demo-project"
            proj.mkdir()
            store = root / "Antigravity" / "User" / "globalStorage"
            store.mkdir(parents=True)
            (store / "storage.json").write_text(json.dumps({
                "windowsState": {"lastActiveWindow": {"folder": str(proj)}},
            }), encoding="utf-8")
            env = {k: v for k, v in os.environ.items() if k != "APPDATA"}
            env["XDG_CONFIG_HOME"] = str(root)
            with mock.patch.dict(os.environ, env, clear=True):
                found = l0.recent_workspaces()
            self.assertEqual(found, [proj])


class ProcessStopGuardTests(unittest.TestCase):
    def test_stop_running_processes_requires_confirm(self):
        exe = Path("language_server.exe")
        with mock.patch.object(config, "running_processes", return_value=["Antigravity.exe"]):
            ok, rem = config.stop_running_processes(exe, confirm=False)
        self.assertFalse(ok)
        self.assertEqual(rem, ["Antigravity.exe"])

    def test_stop_running_processes_succeeds_when_none_running(self):
        exe = Path("language_server.exe")
        with mock.patch.object(config, "running_processes", return_value=[]):
            ok, rem = config.stop_running_processes(exe, confirm=False)
        self.assertTrue(ok)
        self.assertEqual(rem, [])


class CliAndLauncherTests(unittest.TestCase):
    def test_new_cli_subcommands_parse_cleanly(self):
        p = agy_patcher.build_parser()
        a1 = p.parse_args(["menu"])
        self.assertEqual(a1.command, "menu")
        a2 = p.parse_args(["verify", "--json"])
        self.assertEqual(a2.command, "verify")
        self.assertTrue(a2.json)
        a3 = p.parse_args(["stop-app", "--yes"])
        self.assertEqual(a3.command, "stop-app")
        self.assertTrue(a3.yes)
        a4 = p.parse_args(["quick", "--recipes", "auto", "--stop-app", "--yes"])
        self.assertEqual(a4.recipes, "auto")
        self.assertTrue(a4.stop_app)

    def test_vietnamese_launchers_pass_ascii_and_crlf_check(self):
        self.assertEqual(check_launcher.main(), 0)

    def test_verify_module_and_tools_wrapper_share_logic(self):
        from tools import verify_deployment as vd
        self.assertIs(vd.verify_binary, verify.verify_binary)
        self.assertIs(vd.verify_l0, verify.verify_l0)


if __name__ == "__main__":
    unittest.main()

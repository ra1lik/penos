"""Real Scratch-block tests for PenOS v0.6.9: PENOS_PKG1 installer, /etc/apps.conf, built-in Settings, and budget."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
import zipfile

from build import build_penos
from penos.config import OS_VERSION
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project
from tests.test_v065 import _MiniScratchVM
from tools.py2ps import compile_source, to_package


def _vfs_resolve(vm: _MiniScratchVM, path: str) -> int:
    vm.stage_vars["vfs_req_op"] = 2  # VFS_OP_RESOLVE
    vm.stage_vars["vfs_req_id"] = 1
    vm.stage_vars["vfs_req_path"] = path
    vm.broadcast("vfs:call", targets_filter=("VFS",))
    if int(vm.stage_vars["vfs_res_err"]) != 0:
        return 0
    return int(vm.stage_vars["vfs_res_id"])


class V069PkgReleaseTests(unittest.TestCase):
    def test_builtin_settings_and_apps_conf_on_boot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _MiniScratchVM(proj_dict)
            vm.boot()

            err_ps, got_ps = vm.vfs_read("/bin/settings.ps")
            self.assertEqual(err_ps, 0)
            self.assertGreater(len(got_ps), 10000)
            self.assertIn("sub init", got_ps)
            # Built-in Settings is tagged "boot" so it does not bloat user snapshots
            idx_settings = _vfs_resolve(vm, "/bin/settings.ps")
            self.assertEqual(vm.stage_lists["VFS_META"][idx_settings - 1], "boot")

            err_conf, got_conf = vm.vfs_read("/etc/apps.conf")
            self.assertEqual(err_conf, 0)
            self.assertIn("/bin/settings.ps|Settings|gear", got_conf)

            vm.run_shell("pkg install desktop")
            vm.run_shell("startx desktop")

            labels = vm.target_lists["Session"]["LNCH_LABELS"]
            targets = vm.target_lists["Session"]["LNCH_TARGETS"]
            icons = vm.target_lists["Session"]["LNCH_ICONS"]
            kinds = vm.target_lists["Session"]["LNCH_KINDS"]
            self.assertIn("Settings", labels)
            s_idx = labels.index("Settings")
            self.assertEqual(targets[s_idx], "/bin/settings.ps")
            self.assertEqual(icons[s_idx], "gear")
            self.assertEqual(kinds[s_idx], "ps")
            self.assertIn("+ Install", labels)
            i_idx = labels.index("+ Install")
            self.assertEqual(kinds[i_idx], "install")

    def test_penos_pkg1_install_e2e_and_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _MiniScratchVM(proj_dict)
            vm.boot()

            vm.run_shell("pkg install desktop")
            vm.run_shell("startx desktop")

            app_py = (
                "from penos import app, gfx, sys\n"
                'app.window("Sketch", 240, 160)\n'
                "def init() -> None:\n"
                "    app.redraw()\n"
                "def draw() -> None:\n"
                "    gfx.clear(0x101010)\n"
                '    gfx.text(8, 8, 10, 0xFFFFFF, "Sketch", 1)\n'
            )
            ps_code, stats = compile_source(app_py, filename="sketch.py", minify=True)
            self.assertEqual(stats.warnings, [])
            pkg_str = to_package(
                ps_code,
                name="Sketch",
                icon="paint",
                bin_path="/bin/sketch.ps",
                data_dir="/home/user/.config/sketch",
                assoc=".drw,.pic",
            )
            self.assertTrue(pkg_str.startswith("PENOS_PKG1|"))
            self.assertNotIn("\n", pkg_str)

            # Install via os:app_install (ask_and_wait)
            vm.answer_queue.append(pkg_str)
            vm.broadcast("os:app_install", targets_filter=("Shell",))

            # 1. Executable saved with "user" meta
            err_bin, got_bin = vm.vfs_read("/bin/sketch.ps")
            self.assertEqual(err_bin, 0)
            self.assertEqual(got_bin.strip(), ps_code.strip())
            idx_bin = _vfs_resolve(vm, "/bin/sketch.ps")
            self.assertEqual(vm.stage_lists["VFS_META"][idx_bin - 1], "user")

            # 2. Data directory created
            idx_data = _vfs_resolve(vm, "/home/user/.config/sketch")
            self.assertGreater(idx_data, 0)
            self.assertEqual(vm.stage_lists["VFS_TYPE"][idx_data - 1], "d")

            # 3. /etc/apps.conf updated (preserving Settings)
            err_apps, got_apps = vm.vfs_read("/etc/apps.conf")
            self.assertEqual(err_apps, 0)
            self.assertIn("/bin/settings.ps|Settings|gear", got_apps)
            self.assertIn("/bin/sketch.ps|Sketch|paint", got_apps)

            # 4. /etc/assoc.conf updated (preserving .vec)
            err_assoc, got_assoc = vm.vfs_read("/etc/assoc.conf")
            self.assertEqual(err_assoc, 0)
            self.assertIn(".vec=/bin/vector.ps", got_assoc)
            self.assertIn(".drw=/bin/sketch.ps", got_assoc)
            self.assertIn(".pic=/bin/sketch.ps", got_assoc)

            # 5. App Launcher refreshed with custom name & icon
            labels = vm.target_lists["Session"]["LNCH_LABELS"]
            icons = vm.target_lists["Session"]["LNCH_ICONS"]
            self.assertIn("Sketch", labels)
            self.assertEqual(icons[labels.index("Sketch")], "paint")

            # 6. Installed app is captured in snap save
            vm.run_shell("snap save")
            snap_str = str(vm.stage_lists["EXPORT_BUF"][0])
            self.assertTrue(snap_str.startswith("PENOS_SNAP1|"))
            self.assertIn("/bin/sketch.ps", snap_str)
            self.assertIn("/etc/apps.conf", snap_str)
            self.assertIn("/etc/assoc.conf", snap_str)

            # 7. Re-installing updates /etc/apps.conf in-place without duplicates
            pkg_v2 = to_package(
                ps_code,
                name="SketchPro",
                icon="vector",
                bin_path="/bin/sketch.ps",
                data_dir="",
                assoc="",
            )
            vm.answer_queue.append(pkg_v2)
            vm.broadcast("os:app_install", targets_filter=("Shell",))
            _, got_apps2 = vm.vfs_read("/etc/apps.conf")
            self.assertEqual(got_apps2.count("/bin/sketch.ps|"), 1)
            self.assertIn("/bin/sketch.ps|SketchPro|vector", got_apps2)

            # 8. Empty input cancels silently without error
            vm.stage_lists["TTY_LINES"].clear()
            vm.answer_queue.append("")
            vm.broadcast("os:app_install", targets_filter=("Shell",))
            self.assertEqual(vm.stage_lists["TTY_LINES"], [])

            # 9. sys.app_install() syscall sets app_install_pending = 1
            inst_py = "from penos import sys\nsys.app_install()\n"
            inst_ps, _ = compile_source(inst_py, minify=True)
            vm.vfs_write("/home/user/inst_test.ps", inst_ps)
            vm.stage_vars["app_install_pending"] = 0
            vm.run_shell("run /home/user/inst_test.ps")
            self.assertEqual(int(vm.stage_vars["app_install_pending"]), 1)

    def test_dist_sb3_valid_and_under_71_percent(self) -> None:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        sb3_path = os.path.join(root, "dist", f"penos-v{OS_VERSION}.sb3")
        self.assertTrue(os.path.isfile(sb3_path))
        with zipfile.ZipFile(sb3_path, "r") as zf:
            proj_dict = json.loads(zf.read("project.json").decode("utf-8"))
        report = validate_project(proj_dict)
        max_allowed = int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.71)
        self.assertLess(
            report.json_bytes,
            max_allowed,
            f"project.json {report.json_bytes} B ({report.usage_pct:.2f}%) >= 71% ({max_allowed} B)",
        )


if __name__ == "__main__":
    unittest.main()

"""Real Scratch-block tests for PenOS v0.7.0: PenPy Files app, syscalls, Sliders icon, unified launcher colors, and budget."""
from __future__ import annotations

import os
import tempfile
import unittest

from build import build_penos
from penos.config import DL_ICON, ICON_GEAR, M3_PRIMARY, M3_SECONDARY, OS_VERSION
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project
from tests.test_v065 import _MiniScratchVM
from tests.test_v0671 import _TurboWarpPenVM, _clear_dl, _push_dl, _strokes_envelope
from tools.py2ps import compile_source


def _vfs_resolve(vm: _MiniScratchVM, path: str) -> int:
    vm.stage_vars["vfs_req_op"] = 2  # VFS_OP_RESOLVE
    vm.stage_vars["vfs_req_id"] = 1
    vm.stage_vars["vfs_req_path"] = path
    vm.broadcast("vfs:call", targets_filter=("VFS",))
    if int(vm.stage_vars["vfs_res_err"]) != 0:
        return 0
    return int(vm.stage_vars["vfs_res_id"])


class V070ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out_path = os.path.join(cls._tmp.name, f"penos-v{OS_VERSION}.sb3")
        cls.proj_dict, cls.report = build_penos(cls.out_path, optimize=True, strip_comments=True)
        cls.raw_proj_dict, _ = build_penos(
            os.path.join(cls._tmp.name, "penos-raw.sb3"), optimize=False, strip_comments=False
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_1_no_native_files_sprite_and_builtin_files_ps_on_boot(self) -> None:
        self.assertEqual(OS_VERSION, "0.8.2")
        target_names = [t["name"] for t in self.proj_dict["targets"]]
        self.assertNotIn("Files", target_names)
        self.assertEqual(len(target_names), 8)

        report = validate_project(self.proj_dict)
        self.assertGreater(report.total_blocks, 0)

        vm = _MiniScratchVM(self.raw_proj_dict)
        vm.boot()

        err_ps, got_ps = vm.vfs_read("/bin/files.ps")
        self.assertEqual(err_ps, 0)
        self.assertGreater(len(got_ps), 5000)
        self.assertIn("sub init", got_ps)
        self.assertIn("sub tick", got_ps)
        self.assertIn("sub draw", got_ps)

        idx_files = _vfs_resolve(vm, "/bin/files.ps")
        self.assertGreater(idx_files, 0)
        self.assertEqual(vm.stage_lists["VFS_META"][idx_files - 1], "boot")

        err_conf, got_conf = vm.vfs_read("/etc/apps.conf")
        self.assertEqual(err_conf, 0)
        self.assertIn("/bin/files.ps|Files|files", got_conf)
        self.assertIn("/bin/settings.ps|Settings|gear", got_conf)

    def test_2_embedded_files_ps_compiles_and_runs_init_tick_draw(self) -> None:
        vm = _MiniScratchVM(self.raw_proj_dict)
        vm.boot()
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")

        # Launch /bin/files.ps via Shell `files` command -> Runtime vc_compile_line + init
        vm.run_shell("files")
        self.assertIn("app1", vm.stage_lists["WIN_APP"])
        self.assertEqual(int(vm.stage_lists["PROC_ACTIVE"][1]), 1)

        # Verify tick + draw execute cleanly on real Scratch blocks
        vm.stage_vars["vp_app"] = "app1"
        slot = vm.stage_lists["WIN_APP"].index("app1")
        vm.stage_vars["vp_x"] = vm.stage_lists["WIN_CX"][slot]
        vm.stage_vars["vp_y"] = vm.stage_lists["WIN_CY"][slot]
        vm.stage_vars["vp_w"] = vm.stage_lists["WIN_CW"][slot]
        vm.stage_vars["vp_h"] = vm.stage_lists["WIN_CH"][slot]
        vm.stage_vars["vp_focused"] = 1

        vm.broadcast("os:tick", targets_filter=("Runtime",))
        vm.stage_lists["DL_OP"].clear()
        vm.stage_lists["DL_X"].clear()
        vm.stage_lists["DL_Y"].clear()
        vm.stage_lists["DL_W"].clear()
        vm.stage_lists["DL_H"].clear()
        vm.stage_lists["DL_P1"].clear()
        vm.stage_lists["DL_P2"].clear()
        vm.stage_lists["DL_STR"].clear()
        vm.broadcast("app:draw", targets_filter=("Runtime",))

        self.assertGreater(len(vm.stage_lists["DL_OP"]), 10)
        self.assertIn("..", vm.stage_lists["DL_STR"])

    def test_3_runtime_vfs_mkdir_rename_rm_and_new_syscalls(self) -> None:
        vm = _MiniScratchVM(self.raw_proj_dict)
        vm.boot()
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")

        # Test vfs.mkdir, vfs.write, vfs.rename (mv), vfs.rm via Runtime CLI execution
        test_py = (
            "from penos import sys, vfs\n"
            'vfs.mkdir("/home/user/v070_dir")\n'
            'vfs.write("/home/user/v070_dir/a.txt", "hello")\n'
            'vfs.rename("/home/user/v070_dir/a.txt", "/home/user/v070_dir/b.txt")\n'
            'ex_old = vfs.exists("/home/user/v070_dir/a.txt")\n'
            'ex_new = vfs.exists("/home/user/v070_dir/b.txt")\n'
            'got = vfs.read("/home/user/v070_dir/b.txt")\n'
            'ans = sys.prompt("Enter tag:")\n'
            'sys.print(f"V070:{ex_old}:{ex_new}:{got}:{ans}")\n'
            'vfs.rm("/home/user/v070_dir")\n'
            'ex_after = vfs.isdir("/home/user/v070_dir")\n'
            'sys.print(f"RM:{ex_after}")\n'
        )
        ps_code, stats = compile_source(test_py, filename="v070_vfs.py", minify=True)
        self.assertEqual(stats.warnings, [])

        vm.stage_vars["vfs_req_op"] = 8  # VFS_OP_WRITE
        vm.stage_vars["vfs_req_id"] = 1
        vm.stage_vars["vfs_req_path"] = "/home/user/v070_vfs.ps"
        vm.stage_vars["vfs_req_data"] = ps_code
        vm.stage_vars["vfs_req_mode"] = 0
        vm.stage_vars["vfs_req_meta"] = "user"
        vm.broadcast("vfs:call", targets_filter=("VFS",))

        vm.answer_queue.append("ok_tag")
        vm.run_shell("run /home/user/v070_vfs.ps")

        tty = [str(l) for l in vm.stage_lists["TTY_LINES"]]
        self.assertTrue(any("V070:0:1:hello:ok_tag" in l for l in tty), f"TTY: {tty}")
        self.assertTrue(any("RM:0" in l for l in tty), f"TTY: {tty}")
        self.assertEqual(_vfs_resolve(vm, "/home/user/v070_dir"), 0)

        # Test sys.open_editor & sys.import_file syscalls
        vm.vfs_write("/home/user/ed_probe.txt", "line1")
        ed_py = (
            "from penos import sys\n"
            'sys.open_editor("/home/user/ed_probe.txt")\n'
            'sys.import_file("/home/user")\n'
        )
        ed_ps, _ = compile_source(ed_py, filename="ed_probe.py", minify=True)
        vm.stage_vars["vfs_req_op"] = 8
        vm.stage_vars["vfs_req_id"] = 1
        vm.stage_vars["vfs_req_path"] = "/home/user/ed_probe.ps"
        vm.stage_vars["vfs_req_data"] = ed_ps
        vm.stage_vars["vfs_req_mode"] = 0
        vm.stage_vars["vfs_req_meta"] = "user"
        vm.broadcast("vfs:call", targets_filter=("VFS",))

        vm.answer_queue.extend(["imported.txt", "hello_imp"])
        vm.run_shell("run /home/user/ed_probe.ps")
        self.assertIn("app1", vm.stage_lists["WIN_APP"])
        self.assertEqual(vm.stage_vars["imp_dir"], "/home/user")
        err_imp, got_imp = vm.vfs_read("/home/user/imported.txt")
        self.assertEqual(err_imp, 0)
        self.assertEqual(got_imp, "hello_imp")

    def test_4_sliders_icon_and_unified_launcher_colors(self) -> None:
        vm = _TurboWarpPenVM(self.raw_proj_dict)
        vm.boot()
        vm.broadcast("os:init_core", targets_filter=("Gfx",))

        # Verify ICON_GEAR (Sliders) at 10, 12, 14 px
        for sz in (10, 12, 14):
            ix, iy = 80.0, 60.0
            _clear_dl(vm)
            _push_dl(vm, DL_ICON, ix, iy, sz, 0, ICON_GEAR, 0xFFFFFF)
            vm.strokes.clear()
            vm.raw_pen_sizes.clear()
            vm.broadcast("gfx:flush", targets_filter=("Gfx",))
            self.assertGreater(len(vm.strokes), 0)
            for raw_ps in vm.raw_pen_sizes:
                self.assertNotIn(raw_ps, (1.0, 3.0))
            min_x, min_y, max_x, max_y = _strokes_envelope(vm.strokes)
            self.assertGreaterEqual(min_x, ix - 1e-3)
            self.assertLessEqual(max_x, ix + sz + 1e-3)
            self.assertGreaterEqual(min_y, iy - 1e-3)
            self.assertLessEqual(max_y, iy + sz + 1e-3)

        # Verify App Launcher uses unified theme accent color (never M3_SECONDARY)
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.target_vars["Session"]["lnch_open"] = 1
        vm.target_vars["Session"]["lnch_anim"] = 4
        vm.target_vars["Session"]["lnch_ch"] = vm.target_vars["Session"]["lnch_h"]
        vm.target_vars["Session"]["lnch_cy"] = vm.target_vars["Session"]["lnch_y"]
        vm.target_vars["Session"]["wm_hover_id"] = 0
        _clear_dl(vm)
        vm.broadcast("wm_draw_launcher", targets_filter=("Session",))
        # Also call wm_draw_full_scene via os:draw
        vm.target_vars["Session"]["wm_full_dirty"] = 1
        _clear_dl(vm)
        vm.broadcast("os:draw", targets_filter=("Session",))

        icon_colors = [
            int(vm.stage_lists["DL_P2"][i])
            for i, op in enumerate(vm.stage_lists["DL_OP"])
            if int(op) == DL_ICON and int(vm.stage_lists["DL_X"][i]) < 60
        ]
        self.assertGreater(len(icon_colors), 3)
        self.assertNotIn(M3_SECONDARY, icon_colors)
        for col in icon_colors:
            self.assertEqual(col, M3_PRIMARY)

    def test_5_project_json_budget_under_68_percent(self) -> None:
        usage_pct = (self.report.json_bytes / SCRATCH_MAX_PROJECT_JSON_BYTES) * 100.0
        self.assertLess(
            usage_pct,
            68.0,
            f"project.json {self.report.json_bytes} B ({usage_pct:.2f}%) >= 68%",
        )


if __name__ == "__main__":
    unittest.main()

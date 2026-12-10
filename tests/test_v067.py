"""Real Scratch-block tests for PenOS v0.6.7: new settings, sys.info/snap_save/set_wm, and sdk.cfg.*."""
from __future__ import annotations

import inspect
import os
import tempfile
import unittest

from build import build_penos
from penos.config import DL_FILL_RRECT, DL_LINE, OS_VERSION
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project
from sdk.penos import cfg as sdk_cfg, sys as sdk_sys
from tests.test_v065 import _MiniScratchVM
from tools.py2ps import compile_file, compile_source


def _clear_dl(vm: _MiniScratchVM) -> None:
    for lname in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
        vm.stage_lists[lname].clear()


class V067CoreReleaseTests(unittest.TestCase):
    def test_build_budget_and_version(self) -> None:
        self.assertEqual(OS_VERSION, "0.6.91")
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, report = build_penos(out_path, optimize=True)
            validate_project(proj_dict)
            self.assertLessEqual(report.json_bytes, int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.74))

    def test_v067_live_settings_and_effects(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _MiniScratchVM(proj_dict)
            vm.boot()

            # 1) Default values and cfg list
            self.assertEqual(int(vm.stage_vars["cfg_win_shadow"]), 1)
            self.assertEqual(int(vm.stage_vars["cfg_bg_grid"]), 0)
            self.assertEqual(int(vm.stage_vars["cfg_dock_compact"]), 0)
            self.assertEqual(int(vm.stage_vars["cfg_show_tty"]), 1)
            self.assertEqual(int(vm.stage_vars["cfg_dblclick_ms"]), 400)
            self.assertEqual(int(vm.stage_vars["cfg_cursor_blink"]), 1)
            self.assertEqual(vm.stage_vars["cfg_default_wm"], "desktop")

            vm.stage_lists["TTY_LINES"].clear()
            vm.run_shell("cfg list")
            tty_txt = "\n".join(str(x) for x in vm.stage_lists["TTY_LINES"])
            for k in (
                "win_shadow=1",
                "bg_grid=0",
                "dock_compact=0",
                "show_tty=1",
                "dblclick_ms=400",
                "cursor_blink=1",
                "default_wm=desktop",
            ):
                self.assertIn(k, tty_txt)

            # 2) Validation & clamping
            vm.run_shell("cfg set dblclick_ms 100")
            self.assertEqual(int(vm.stage_vars["cfg_dblclick_ms"]), 200)
            vm.run_shell("cfg set dblclick_ms 900")
            self.assertEqual(int(vm.stage_vars["cfg_dblclick_ms"]), 650)
            vm.run_shell("cfg set dblclick_ms 320")
            self.assertEqual(int(vm.stage_vars["cfg_dblclick_ms"]), 320)

            vm.run_shell("cfg set default_wm bogus")
            self.assertEqual(int(vm.stage_vars["cfg_res_err"]), 1)
            self.assertEqual(vm.stage_vars["cfg_default_wm"], "desktop")

            # 3) default_wm + bare startx
            vm.run_shell("pkg install tilewm")
            vm.run_shell("pkg install desktop")
            vm.run_shell("cfg set default_wm tilewm")
            vm.run_shell("startx")
            self.assertEqual(vm.stage_vars["os_mode"], "gui")
            self.assertEqual(vm.stage_vars["wm_env"], "tilewm")

            # Exit to TTY, switch default_wm back to desktop, bare startx
            vm.stage_vars["wm_req_op"] = "exit"
            vm.broadcast("wm:cmd", targets_filter=("Session",))
            self.assertEqual(vm.stage_vars["os_mode"], "tty")
            vm.run_shell("cfg set default_wm desktop")
            vm.run_shell("startx")
            self.assertEqual(vm.stage_vars["wm_env"], "desktop")

            # 4) win_shadow toggles th_surface_dim shadow fill_rrect
            vm.timer_val = 2.0
            def draw_desktop_scene() -> tuple[list[int], list[int], list[object]]:
                _clear_dl(vm)
                vm.broadcast("os:draw", targets_filter=("Session",))
                ops = [int(x) for x in vm.stage_lists["DL_OP"]]
                p2 = [int(x) if str(x).lstrip("-").isdigit() else 0 for x in vm.stage_lists["DL_P2"]]
                strs = list(vm.stage_lists["DL_STR"])
                return ops, p2, strs

            vm.target_vars["Session"]["wm_full_dirty"] = 1
            ops, p2, _ = draw_desktop_scene()
            dim_col = int(vm.stage_vars["th_surface_dim"])
            shadow_count_on = sum(1 for o, c in zip(ops, p2) if o == DL_FILL_RRECT and c == dim_col)
            self.assertGreater(shadow_count_on, 0)

            vm.run_shell("cfg set win_shadow 0")
            self.assertEqual(int(vm.target_vars["Session"]["wm_full_dirty"]), 1)
            ops, p2, _ = draw_desktop_scene()
            shadow_count_off = sum(1 for o, c in zip(ops, p2) if o == DL_FILL_RRECT and c == dim_col)
            self.assertEqual(shadow_count_off, 0)

            # 5) bg_grid draws 23 wallpaper grid lines (15 vertical + 8 horizontal)
            vm.target_vars["Session"]["wm_full_dirty"] = 1
            ops, _, _ = draw_desktop_scene()
            lines_off = sum(1 for o in ops if o == DL_LINE)
            vm.run_shell("cfg set bg_grid 1")
            ops, _, _ = draw_desktop_scene()
            lines_on = sum(1 for o in ops if o == DL_LINE)
            self.assertEqual(lines_on - lines_off, 23)

            # 6) dock_compact shrinks dock & expands maximized window height
            vm.stage_lists["WIN_MAX"][0] = 1
            vm.run_shell("cfg set dock_compact 1")
            self.assertEqual(int(vm.target_vars["Session"]["dk_bar_h"]), 26)
            self.assertEqual(int(vm.target_vars["Session"]["dk_h"]), 20)
            self.assertEqual(int(vm.stage_lists["WIN_H"][0]), 334)
            vm.run_shell("cfg set dock_compact 0")
            self.assertEqual(int(vm.target_vars["Session"]["dk_bar_h"]), 38)
            self.assertEqual(int(vm.stage_lists["WIN_H"][0]), 322)
            vm.stage_lists["WIN_MAX"][0] = 0
            vm.stage_lists["WIN_H"][0] = 224
            vm.stage_lists["WIN_CH"][0] = 194

            # 7) show_tty hides TTY pill & disables 510..550 dock click
            vm.run_shell("cfg set show_tty 0")
            _, _, strs = draw_desktop_scene()
            self.assertNotIn("TTY", strs)
            vm.stage_vars["ms_x"] = 530
            vm.stage_vars["ms_y"] = 340
            vm.stage_vars["ms_pressed"] = 1
            vm.broadcast("os:wm_tick", targets_filter=("Session",))
            self.assertEqual(vm.stage_vars["os_mode"], "gui")
            vm.stage_vars["ms_pressed"] = 0

            vm.run_shell("cfg set show_tty 1")
            _, _, strs = draw_desktop_scene()
            self.assertIn("TTY", strs)

            # 8) dblclick_ms in Session titlebar (slow click doesn't max, fast click toggles max)
            vm.run_shell("cfg set dblclick_ms 250")
            vm.stage_lists["WIN_MAX"][0] = 0
            wx = float(vm.stage_lists["WIN_X"][0])
            wy = float(vm.stage_lists["WIN_Y"][0])
            vm.stage_vars["ms_x"] = wx + 50
            vm.stage_vars["ms_y"] = wy + 10
            vm.stage_vars["ms_pressed"] = 1
            vm.stage_vars["ms_down"] = 1
            vm.timer_val = 10.0
            vm.broadcast("os:wm_tick", targets_filter=("Session",))
            vm.stage_vars["ms_pressed"] = 0
            vm.stage_vars["ms_down"] = 0
            vm.broadcast("os:wm_tick", targets_filter=("Session",))
            self.assertEqual(int(vm.stage_lists["WIN_MAX"][0]), 0)

            # Slow second click (500 ms > 250 ms) -> does NOT maximize
            vm.timer_val = 10.50
            vm.stage_vars["ms_pressed"] = 1
            vm.stage_vars["ms_down"] = 1
            vm.broadcast("os:wm_tick", targets_filter=("Session",))
            vm.stage_vars["ms_pressed"] = 0
            vm.stage_vars["ms_down"] = 0
            vm.broadcast("os:wm_tick", targets_filter=("Session",))
            self.assertEqual(int(vm.stage_lists["WIN_MAX"][0]), 0)

            # Fast second click (100 ms <= 250 ms) -> maximizes!
            vm.timer_val = 10.60
            vm.stage_vars["ms_pressed"] = 1
            vm.stage_vars["ms_down"] = 1
            vm.broadcast("os:wm_tick", targets_filter=("Session",))
            vm.stage_vars["ms_pressed"] = 0
            vm.stage_vars["ms_down"] = 0
            vm.broadcast("os:wm_tick", targets_filter=("Session",))
            self.assertEqual(int(vm.stage_lists["WIN_MAX"][0]), 1)

            # 9) dblclick_ms in Files
            vm.stage_vars["wm_req_op"] = "open"
            vm.stage_vars["wm_req_arg"] = "files"
            vm.broadcast("wm:cmd", targets_filter=("Session",))
            vm.broadcast("fm:refresh", targets_filter=("Files",))
            fm_names = vm.target_lists["Files"]["FM_NAMES"]
            readme_idx = fm_names.index("readme.txt") + 1
            vm.target_vars["Files"]["fm_sel"] = 1
            vm.stage_vars["wm_ms_target"] = "files"
            vm.stage_vars["kb_shift"] = 0
            f_slot = vm.stage_lists["WIN_APP"].index("files")
            vm.stage_vars["vp_x"] = vm.stage_lists["WIN_CX"][f_slot]
            vm.stage_vars["vp_y"] = vm.stage_lists["WIN_CY"][f_slot]
            vm.stage_vars["vp_w"] = vm.stage_lists["WIN_CW"][f_slot]
            vm.stage_vars["vp_h"] = vm.stage_lists["WIN_CH"][f_slot]
            row_y = float(vm.stage_lists["WIN_CY"][f_slot]) + 28 + (readme_idx - 1) * 18 + 5
            vm.stage_vars["ms_x"] = float(vm.stage_lists["WIN_CX"][f_slot]) + 40
            vm.stage_vars["ms_y"] = row_y

            vm.timer_val = 20.0
            vm.stage_vars["ms_pressed"] = 1
            vm.broadcast("os:tick", targets_filter=("Files",))
            self.assertEqual(int(vm.target_vars["Files"]["fm_sel"]), readme_idx)

            # Slow second click (400 ms > 250 ms) -> stays in Files, does NOT open Editor
            vm.timer_val = 20.40
            vm.broadcast("os:tick", targets_filter=("Files",))
            self.assertNotIn("edit", vm.stage_lists["WIN_APP"])

            # Fast second click (100 ms <= 250 ms) -> opens readme.txt in Editor
            vm.timer_val = 20.50
            vm.broadcast("os:tick", targets_filter=("Files",))
            vm.stage_vars["ms_pressed"] = 0
            self.assertIn("edit", vm.stage_lists["WIN_APP"])

            # 10) cursor_blink=0 keeps cursor solid in both Shell and Editor
            vm.run_shell("cfg set cursor_blink 0")
            vm.target_vars["Shell"]["cursor_on"] = 0
            vm.target_vars["Editor"]["ed_cur_on"] = 0
            vm.stage_vars["os_dt"] = 0.6
            vm.stage_vars["wm_kb_target"] = "term"
            vm.broadcast("os:tick", targets_filter=("Shell",))
            self.assertEqual(int(vm.target_vars["Shell"]["cursor_on"]), 1)
            vm.stage_vars["wm_kb_target"] = "edit"
            vm.broadcast("os:tick", targets_filter=("Editor",))
            self.assertEqual(int(vm.target_vars["Editor"]["ed_cur_on"]), 1)

            # cfg_blink=1 resumes toggling
            vm.run_shell("cfg set cursor_blink 1")
            vm.stage_vars["wm_kb_target"] = "term"
            vm.broadcast("os:tick", targets_filter=("Shell",))
            self.assertEqual(int(vm.target_vars["Shell"]["cursor_on"]), 0)
            vm.stage_vars["wm_kb_target"] = "edit"
            vm.broadcast("os:tick", targets_filter=("Editor",))
            self.assertEqual(int(vm.target_vars["Editor"]["ed_cur_on"]), 0)

            # 11) cfg reset restores all 13 defaults
            vm.run_shell("cfg reset")
            self.assertEqual(int(vm.stage_vars["cfg_win_shadow"]), 1)
            self.assertEqual(int(vm.stage_vars["cfg_bg_grid"]), 0)
            self.assertEqual(int(vm.stage_vars["cfg_dock_compact"]), 0)
            self.assertEqual(int(vm.stage_vars["cfg_show_tty"]), 1)
            self.assertEqual(int(vm.stage_vars["cfg_dblclick_ms"]), 400)
            self.assertEqual(int(vm.stage_vars["cfg_cursor_blink"]), 1)
            self.assertEqual(vm.stage_vars["cfg_default_wm"], "desktop")

    def test_v067_runtime_syscalls(self) -> None:
        self.assertEqual(sdk_sys.info("ver"), "")
        self.assertEqual(sdk_sys.set_wm("desktop"), 0)
        self.assertTrue(callable(sdk_sys.snap_save))

        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _MiniScratchVM(proj_dict)
            vm.boot()

            py_info = (
                "from penos import sys\n"
                'v = sys.info("ver")\n'
                "f = sys.info(\"fps\")\n"
                'w = sys.info("wm")\n'
                'nf = sys.info("vfs_files")\n'
                'nb = sys.info("vfs_bytes")\n'
                'up = sys.info("uptime")\n'
                'sys.print(f"INFO:{v}:{f}:{w}:{nf}:{nb}:{up}")\n'
            )
            ps_info, stats_i = compile_source(py_info)
            self.assertEqual(stats_i.warnings, [])
            vm.vfs_write("/home/user/infotest.ps", ps_info)

            # 1) sys.info in TTY
            vm.stage_vars["os_fps"] = 62
            vm.stage_vars["os_now"] = 12.7
            vm.stage_lists["TTY_LINES"].clear()
            vm.run_shell("run /home/user/infotest.ps")
            line = next(str(l) for l in vm.stage_lists["TTY_LINES"] if str(l).startswith("INFO:"))
            parts = line.split(":")
            self.assertEqual(parts[1], OS_VERSION)
            self.assertEqual(int(parts[2]), 62)
            self.assertEqual(parts[3], "tty")
            files_before = int(parts[4])
            bytes_before = int(parts[5])
            self.assertEqual(int(parts[6]), 12)

            # Adding a file increases vfs_files and vfs_bytes
            vm.vfs_write("/home/user/extra.txt", "hello123")
            vm.stage_lists["TTY_LINES"].clear()
            vm.run_shell("run /home/user/infotest.ps")
            line2 = next(str(l) for l in vm.stage_lists["TTY_LINES"] if str(l).startswith("INFO:"))
            parts2 = line2.split(":")
            self.assertEqual(int(parts2[4]), files_before + 1)
            self.assertEqual(int(parts2[5]), bytes_before + 8)

            # 2) sys.snap_save() populates EXPORT_BUF with PENOS_SNAP1|
            py_snap = "from penos import sys\nsys.snap_save()\n"
            ps_snap, _ = compile_source(py_snap)
            vm.vfs_write("/home/user/snaptest.ps", ps_snap)
            vm.run_shell("run /home/user/snaptest.ps")
            self.assertEqual(int(vm.stage_vars["exp_active"]), 1)
            self.assertEqual(vm.stage_vars["exp_title"], "VFS Snapshot")
            self.assertTrue(len(vm.stage_lists["EXPORT_BUF"]) >= 1)
            snap_str = str(vm.stage_lists["EXPORT_BUF"][0])
            self.assertTrue(snap_str.startswith("PENOS_SNAP1|"))
            self.assertIn("/home/user/extra.txt", snap_str)

            # 3) sys.set_wm() checks installed packages & switches live session
            py_wm = (
                "from penos import sys\n"
                'r_bad = sys.set_wm("bogus")\n'
                'r_uninst = sys.set_wm("tilewm")\n'
                'sys.print(f"WM:{r_bad}:{r_uninst}:{sys.info(\'wm\')}")\n'
            )
            ps_wm, _ = compile_source(py_wm)
            vm.vfs_write("/home/user/wmtest.ps", ps_wm)
            vm.stage_lists["TTY_LINES"].clear()
            vm.run_shell("run /home/user/wmtest.ps")
            wline = next(str(l) for l in vm.stage_lists["TTY_LINES"] if str(l).startswith("WM:"))
            self.assertEqual(wline, "WM:0:0:tty")

            # Install desktop & tilewm, start desktop, then switch to tilewm and back via sys.set_wm
            vm.run_shell("pkg install desktop")
            vm.run_shell("pkg install tilewm")
            vm.run_shell("startx desktop")
            self.assertEqual(vm.stage_vars["wm_env"], "desktop")

            py_sw_tile = (
                "from penos import sys\n"
                'ok = sys.set_wm("tilewm")\n'
                'sys.print(f"SW:{ok}:{sys.info(\'wm\')}")\n'
            )
            ps_sw_tile, _ = compile_source(py_sw_tile)
            vm.vfs_write("/home/user/sw_tile.ps", ps_sw_tile)
            vm.stage_lists["TTY_LINES"].clear()
            vm.run_shell("run /home/user/sw_tile.ps")
            sw_line = next(str(l) for l in vm.stage_lists["TTY_LINES"] if str(l).startswith("SW:"))
            self.assertEqual(sw_line, "SW:1:tilewm")
            self.assertEqual(vm.stage_vars["wm_env"], "tilewm")

            py_sw_desk = (
                "from penos import sys\n"
                'ok = sys.set_wm("desktop")\n'
                'sys.print(f"SW:{ok}:{sys.info(\'wm\')}")\n'
            )
            ps_sw_desk, _ = compile_source(py_sw_desk)
            vm.vfs_write("/home/user/sw_desk.ps", ps_sw_desk)
            vm.stage_lists["TTY_LINES"].clear()
            vm.run_shell("run /home/user/sw_desk.ps")
            sw_line2 = next(str(l) for l in vm.stage_lists["TTY_LINES"] if str(l).startswith("SW:"))
            self.assertEqual(sw_line2, "SW:1:desktop")
            self.assertEqual(vm.stage_vars["wm_env"], "desktop")

    def test_v067_local_app_cfg_helpers(self) -> None:
        # SDK checks & zero-bloat for apps that don't import/call cfg
        self.assertEqual(sdk_cfg.path("demo"), "/home/user/.config/demo.cfg")
        self.assertEqual(inspect.signature(sdk_cfg.get).parameters["default"].default, "")
        self.assertEqual(inspect.signature(sdk_cfg.get_int).parameters["default"].default, 0)
        cube_ps, _ = compile_file("apps/cube3d.py")
        self.assertNotIn("sub __cfg_get", cube_ps)

        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _MiniScratchVM(proj_dict)
            vm.boot()

            py_cfg = (
                "from penos import cfg, sys\n"
                'p = cfg.path("notes")\n'
                'd1 = cfg.get("notes", "theme", "light")\n'
                'n1 = cfg.get_int("notes", "zoom", 100)\n'
                'cfg.set("notes", "theme", "dark")\n'
                'cfg.set("notes", "zoom", 0)\n'
                'cfg.set("notes", "author", "a=b")\n'
                'cfg.set("notes", "theme", "ocean")\n'
                'd2 = cfg.get("notes", "theme", "light")\n'
                'n2 = cfg.get_int("notes", "zoom", 100)\n'
                'au = cfg.get("notes", "author", "")\n'
                'cfg.remove("notes", "zoom")\n'
                'n3 = cfg.get_int("notes", "zoom", 75)\n'
                'sys.print(f"CFG:{p}:{d1}:{n1}:{d2}:{n2}:{au}:{n3}")\n'
            )
            ps_cfg, stats = compile_source(py_cfg, minify=False)
            self.assertEqual(stats.warnings, [])
            self.assertIn("sub __cfg_get", ps_cfg)
            self.assertIn("sub __cfg_set", ps_cfg)
            self.assertIn("sub __cfg_del", ps_cfg)

            vm.vfs_write("/home/user/cfgtest.ps", ps_cfg)
            vm.stage_lists["TTY_LINES"].clear()
            vm.run_shell("run /home/user/cfgtest.ps")
            out_line = next(str(l) for l in vm.stage_lists["TTY_LINES"] if str(l).startswith("CFG:"))
            self.assertEqual(out_line, "CFG:/home/user/.config/notes.cfg:light:100:ocean:0:a=b:75")

            err, raw_cfg = vm.vfs_read("/home/user/.config/notes.cfg")
            self.assertEqual(err, 0)
            self.assertEqual(raw_cfg, "theme=ocean\nauthor=a=b")


if __name__ == "__main__":
    unittest.main()

"""Real Scratch-block & RefPenScriptVM tests for PenOS v0.8.2."""
from __future__ import annotations

import os
import tempfile
import unittest

from build import build_penos
from penos.config import OS_VERSION
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project
from tests.test_py2ps import RefPenScriptVM
from tests.test_v065 import _MiniScratchVM
from tools.py2ps import compile_file


class V082SmoothReleaseTests(unittest.TestCase):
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

    def test_1_scrollbars_hover_drag_track_click_without_selection(self) -> None:
        # A) Editor scrollbar in RefPenScriptVM
        ed_ps, _ = compile_file("examples/editor.py", minify=False)
        evm = RefPenScriptVM(ed_ps)
        evm.vars["w"] = 400
        evm.vars["h"] = 250
        evm.vfs["/home/user/long.txt"] = "\n".join(f"line {i}" for i in range(60))
        evm.vars["arg"] = "/home/user/long.txt"
        evm.run("init")
        evm.draws.clear()
        evm.run("draw")

        # Idle thumb color is muted (0x7E7689)
        idle_thumbs = [d for d in evm.draws if d[0] == "LINE" and d[1] == 395.0 and d[6] == 0x7E7689]
        self.assertEqual(len(idle_thumbs), 1)
        thumb_y0 = float(idle_thumbs[0][2])

        # Hover over scrollbar -> thumb highlights to text color (0xEAE6F0)
        evm.vars["mx"] = 395.0
        evm.vars["my"] = thumb_y0 + 6.0
        evm.run("tick")
        evm.draws.clear()
        evm.run("draw")
        hov_thumbs = [d for d in evm.draws if d[0] == "LINE" and d[1] == 395.0 and d[6] == 0xEAE6F0]
        self.assertEqual(len(hov_thumbs), 1)

        # Grab thumb with grab offset, drag down 50 px -> scroll_y moves synchronously, no selection started
        evm.vars["mclick"] = 1
        evm.vars["mdown"] = 1
        evm.run("tick")
        evm.vars["mclick"] = 0
        self.assertEqual(int(evm.vars["sb_drag"]), 1)
        self.assertEqual(int(evm.vars["dragging_sel"]), 0)
        self.assertEqual(float(evm.vars["scroll_y"]), 0.0)  # no jump on initial click

        evm.vars["my"] = thumb_y0 + 56.0
        evm.run("tick")
        self.assertGreater(float(evm.vars["scroll_y"]), 50.0)
        self.assertEqual(float(evm.vars["scroll_y"]), float(evm.vars["scroll_target"]))
        self.assertEqual(int(evm.vars["dragging_sel"]), 0)
        self.assertEqual(int(evm.vars["sel_active"]), 0)

        # Thumb drawn in accent color (0xCBB7FF) during drag
        evm.draws.clear()
        evm.run("draw")
        drag_thumbs = [d for d in evm.draws if d[0] == "LINE" and d[1] == 395.0 and d[6] == 0xCBB7FF]
        self.assertEqual(len(drag_thumbs), 1)

        # Release drag, then click track below thumb
        evm.vars["mdown"] = 0
        evm.vars["mrelease"] = 1
        evm.run("tick")
        evm.vars["mrelease"] = 0
        self.assertEqual(int(evm.vars["sb_drag"]), 0)

        prev_tgt = float(evm.vars["scroll_target"])
        evm.vars["my"] = 220.0
        evm.vars["mclick"] = 1
        evm.vars["mdown"] = 1
        evm.run("tick")
        evm.vars["mclick"] = 0
        evm.vars["mdown"] = 0
        self.assertGreater(float(evm.vars["scroll_target"]), prev_tgt)
        self.assertEqual(int(evm.vars["dragging_sel"]), 0)

        # B) Files scrollbar in RefPenScriptVM
        fl_ps, _ = compile_file("examples/files.py", minify=False)
        fvm = RefPenScriptVM(fl_ps)
        fvm.vars["w"] = 384
        fvm.vars["h"] = 236
        fvm.vfs_dirs.update({"/home", "/home/user"})
        for i in range(30):
            fvm.vfs[f"/home/user/f{i:02d}.txt"] = "x"
        fvm.run("init")
        self.assertEqual(int(fvm.vars["sel_idx"]), 0)

        # Hover & drag thumb in Files without changing sel_idx
        fvm.vars["mx"] = 379.0
        fvm.vars["my"] = 55.0
        fvm.run("tick")
        self.assertEqual(int(fvm.vars["sb_hover"]), 1)

        fvm.vars["mclick"] = 1
        fvm.vars["mdown"] = 1
        fvm.run("tick")
        fvm.vars["mclick"] = 0
        self.assertEqual(int(fvm.vars["sb_drag"]), 1)
        fvm.vars["my"] = 115.0
        fvm.run("tick")
        self.assertGreater(float(fvm.vars["scroll_y"]), 40.0)
        self.assertEqual(int(fvm.vars["sel_idx"]), 0)

        fvm.vars["mdown"] = 0
        fvm.vars["mrelease"] = 1
        fvm.run("tick")
        fvm.vars["mrelease"] = 0
        prev_ftgt = float(fvm.vars["scroll_target"])
        fvm.vars["my"] = 200.0
        fvm.vars["mclick"] = 1
        fvm.run("tick")
        fvm.vars["mclick"] = 0
        self.assertGreater(float(fvm.vars["scroll_target"]), prev_ftgt)
        self.assertEqual(int(fvm.vars["sel_idx"]), 0)

        # C) Real Scratch Runtime VM: mdown & mrelease still propagate when mouse moves outside right edge
        vm = _MiniScratchVM(self.raw_proj_dict)
        vm.boot()
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.vfs_write("/home/user/big.txt", "\n".join(f"row {i}" for i in range(50)))
        vm.run_shell("edit /home/user/big.txt")

        slot = vm.stage_lists["WIN_APP"].index("app1")
        vx = float(vm.stage_lists["WIN_CX"][slot])
        vy = float(vm.stage_lists["WIN_CY"][slot])
        vw = float(vm.stage_lists["WIN_CW"][slot])
        # Press inside scrollbar at right side of client area
        vm.stage_vars["ms_x"] = vx + vw - 5.0
        vm.stage_vars["ms_y"] = vy + 52.0
        vm.stage_vars["ms_pressed"] = 1
        vm.stage_vars["ms_down"] = 1
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.broadcast("os:tick", targets_filter=("Runtime",))
        vm.stage_vars["ms_pressed"] = 0

        # Move pointer past right edge (vx + vw + 15) while holding mouse button
        vm.stage_vars["ms_x"] = vx + vw + 15.0
        vm.stage_vars["ms_y"] = vy + 110.0
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.broadcast("os:tick", targets_filter=("Runtime",))
        # mdown (slot 11 in app1 var bank) must remain 1!
        vbase = 1 * 8192
        self.assertEqual(int(vm.target_lists["Runtime"]["VM_VVAL"][vbase + 10]), 1)

        # Release outside edge -> mrelease (slot 13) must propagate!
        vm.stage_vars["ms_down"] = 0
        vm.stage_vars["ms_released"] = 1
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.broadcast("os:tick", targets_filter=("Runtime",))
        self.assertEqual(int(vm.target_lists["Runtime"]["VM_VVAL"][vbase + 12]), 1)

    def test_2_smooth_per_pixel_scrolling_convergence_and_idle(self) -> None:
        # A) Editor smooth wheel scroll
        ed_ps, _ = compile_file("examples/editor.py", minify=False)
        evm = RefPenScriptVM(ed_ps)
        evm.vars["w"] = 400
        evm.vars["h"] = 250
        evm.vfs["/home/user/long.txt"] = "\n".join(f"line {i}" for i in range(60))
        evm.vars["arg"] = "/home/user/long.txt"
        evm.run("init")

        evm.vars["dt"] = 0.016
        evm.vars["mwheel"] = -1  # scroll down
        evm.run("tick")
        evm.vars["mwheel"] = 0

        tgt = float(evm.vars["scroll_target"])
        self.assertEqual(tgt, 36.0)
        s1 = float(evm.vars["scroll_y"])
        self.assertGreater(s1, 0.0)
        self.assertLess(s1, tgt)  # did NOT jump straight to target in 1 frame

        prev_s = s1
        for _ in range(40):
            evm.run("tick")
            cur_s = float(evm.vars["scroll_y"])
            self.assertGreaterEqual(cur_s, prev_s)
            prev_s = cur_s
        self.assertEqual(float(evm.vars["scroll_y"]), tgt)

        # Idle frame after convergence -> 0 redraws
        r_before = evm.redraw_count
        evm.run("tick")
        self.assertEqual(evm.redraw_count, r_before)

        # B) Files smooth wheel scroll
        fl_ps, _ = compile_file("examples/files.py", minify=False)
        fvm = RefPenScriptVM(fl_ps)
        fvm.vars["w"] = 384
        fvm.vars["h"] = 236
        fvm.vfs_dirs.update({"/home", "/home/user"})
        for i in range(30):
            fvm.vfs[f"/home/user/f{i:02d}.txt"] = "x"
        fvm.run("init")
        fvm.vars["dt"] = 0.016
        fvm.vars["mwheel"] = -1
        fvm.run("tick")
        fvm.vars["mwheel"] = 0
        f_tgt = float(fvm.vars["scroll_target"])
        self.assertEqual(f_tgt, 36.0)
        f_s1 = float(fvm.vars["scroll_y"])
        self.assertGreater(f_s1, 0.0)
        self.assertLess(f_s1, f_tgt)
        for _ in range(40):
            fvm.run("tick")
        self.assertEqual(float(fvm.vars["scroll_y"]), f_tgt)

        # C) TTY smooth wheel scroll on real Scratch Shell blocks
        vm = _MiniScratchVM(self.raw_proj_dict)
        vm.boot()
        vm.stage_lists["TTY_LINES"] = [f"log {i}" for i in range(40)]
        vm.stage_lists["TTY_COLORS"] = [0xFFFFFF] * 40
        vm.stage_vars["os_mode"] = "tty"
        vm.stage_vars["os_dt"] = 0.016
        vm.stage_vars["ms_wheel"] = 1
        vm.broadcast("os:tick", targets_filter=("Shell",))
        vm.stage_vars["ms_wheel"] = 0
        tty_s1 = float(vm.stage_vars["tty_scroll"])
        tty_tgt = float(vm.target_vars["Shell"]["tty_scroll_tgt"])
        self.assertEqual(tty_tgt, 2.5)
        self.assertGreater(tty_s1, 0.0)
        self.assertLess(tty_s1, tty_tgt)
        for _ in range(40):
            vm.broadcast("os:tick", targets_filter=("Shell",))
        self.assertAlmostEqual(float(vm.stage_vars["tty_scroll"]), tty_tgt, places=4)

    def test_3_editor_and_files_toolbar_fractional_resize_no_jitter(self) -> None:
        ed_ps, _ = compile_file("examples/editor.py", minify=False)
        evm = RefPenScriptVM(ed_ps)
        evm.run("init")

        ins_xs: list[float] = []
        ins_ws: list[float] = []
        for w in range(240, 421):
            evm.vars["w"] = w
            evm.vars["h"] = 250
            evm.draws.clear()
            evm.run("draw")
            btns = [d for d in evm.draws if d[0] == "UI_BUTTON"]
            self.assertGreaterEqual(len(btns), 7)
            ins_btn = next(b for b in btns if b[5] == "Ins")
            ins_xs.append(float(ins_btn[1]))
            ins_ws.append(float(ins_btn[3]))
            self.assertAlmostEqual(float(ins_btn[1]) + float(ins_btn[3]), w - 6.0, places=4)

        for x0, x1, w0, w1 in zip(ins_xs, ins_xs[1:], ins_ws, ins_ws[1:]):
            self.assertGreaterEqual(x1, x0)
            self.assertLessEqual(x1 - x0, 1.2)
            self.assertGreaterEqual(w1, w0)
            self.assertLessEqual(w1 - w0, 1.2)

    def test_4_session_unified_ease_out_animations_and_budget(self) -> None:
        usage_pct = (self.report.json_bytes / SCRATCH_MAX_PROJECT_JSON_BYTES) * 100.0
        self.assertLess(usage_pct, 80.0)
        validate_project(self.proj_dict)

        vm = _MiniScratchVM(self.raw_proj_dict)
        vm.boot()
        vm.run_shell("pkg install desktop")
        vm.timer_val = 1.0
        vm.run_shell("startx desktop")

        # Open animation uses ease-out (at t=0.5*dur, progress > 0.5)
        vm.timer_val = 1.15
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(int(vm.target_lists["Session"]["WA_KINDS"][0]), 1)
        self.assertGreater(float(vm.target_lists["Session"]["WA_CWS"][0]), 344.0 * 0.5)

        # Finishes cleanly at target geometry
        vm.timer_val = 1.35
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(len(vm.target_lists["Session"]["WA_WIDS"]), 0)
        self.assertEqual(float(vm.stage_lists["WIN_W"][0]), 344.0)

        # Idle frame after animation -> 0 DL commands
        for lst in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
            vm.stage_lists[lst].clear()
        vm.timer_val = 1.40
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(len(vm.stage_lists["DL_OP"]), 0)

        # Maximize uses ease-out and finishes at SCREEN_W
        vm.stage_vars["ms_pressed"] = 1
        vm.stage_vars["ms_x"] = float(vm.stage_lists["WIN_X"][0]) + float(vm.stage_lists["WIN_W"][0]) - 35.0
        vm.stage_vars["ms_y"] = float(vm.stage_lists["WIN_Y"][0]) + 10.0
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.stage_vars["ms_pressed"] = 0
        vm.timer_val = 1.57  # midpoint of 0.33s morph
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertGreater(float(vm.stage_lists["WIN_W"][0]), (344.0 + 640.0) * 0.5)
        vm.timer_val = 1.75
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(float(vm.stage_lists["WIN_W"][0]), 640.0)

        # Minimize uses ease-out (fast initial shrink: midpoint height < 0.5 * start height)
        vm.stage_vars["ms_pressed"] = 1
        vm.stage_vars["ms_x"] = 640.0 - 58.0
        vm.stage_vars["ms_y"] = 10.0
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.stage_vars["ms_pressed"] = 0
        start_h = float(vm.target_lists["Session"]["WA_SHS"][0])
        vm.timer_val = 1.90  # midpoint of 0.30s minimize
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertLess(float(vm.target_lists["Session"]["WA_CHS"][0]), start_h * 0.5)
        vm.timer_val = 2.10
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(len(vm.target_lists["Session"]["WA_WIDS"]), 0)


if __name__ == "__main__":
    unittest.main()

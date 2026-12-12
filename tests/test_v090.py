"""Real Scratch-block, Gfx transparency & RefPenScriptVM tests for PenOS v0.9.0."""
from __future__ import annotations

import os
import tempfile
import unittest

from build import build_penos
from penos.config import (
    DL_ALPHA,
    DL_CLIP_POP,
    DL_CLIP_PUSH,
    DL_FILL_RECT,
    DL_FILL_RRECT,
    DL_ICON,
    DL_LINE,
    DL_STROKE_RRECT,
    DL_TEXT,
    OS_VERSION,
    SCREEN_W,
)
from penos.wm.motion import (
    ANIM_CLOSE_DROP_Y,
    ANIM_CLOSE_DUR,
    ANIM_DOCK_PILL_H,
    ANIM_DOCK_PILL_R,
    ANIM_DOCK_PILL_Y,
    ANIM_MIN_DUR,
    ANIM_MIN_REV_DUR,
    ANIM_UNMIN_DUR,
    MotionSim,
)
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project
from tests.test_py2ps import RefPenScriptVM
from tests.test_v0671 import _TurboWarpPenVM
from tools.py2ps import compile_file


class V090ReleaseTests(unittest.TestCase):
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

    def test_1_ui_scale_runtime_mouse_and_pen_safe(self) -> None:
        self.assertEqual(OS_VERSION, "0.9.8")
        usage_pct = (self.report.json_bytes / SCRATCH_MAX_PROJECT_JSON_BYTES) * 100.0
        self.assertLess(usage_pct, 80.0, f"project.json {usage_pct:.2f}% >= 80%")
        validate_project(self.proj_dict)

        vm = _TurboWarpPenVM(self.raw_proj_dict)
        vm.boot()
        self.assertEqual(float(vm.stage_vars["cfg_ui_scale"]), 1.0)

        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.run_shell("cfg set ui_scale 0.75")
        self.assertAlmostEqual(float(vm.stage_vars["cfg_ui_scale"]), 0.75, places=3)

        vm.run_shell("files")
        slot = vm.stage_lists["WIN_APP"].index("app1")
        phys_x = float(vm.stage_lists["WIN_CX"][slot])
        phys_y = float(vm.stage_lists["WIN_CY"][slot])
        phys_w = float(vm.stage_lists["WIN_CW"][slot])
        phys_h = float(vm.stage_lists["WIN_CH"][slot])
        vm.stage_vars["vp_app"] = "app1"
        vm.stage_vars["vp_x"] = phys_x
        vm.stage_vars["vp_y"] = phys_y
        vm.stage_vars["vp_w"] = phys_w
        vm.stage_vars["vp_h"] = phys_h
        vm.stage_vars["vp_focused"] = 1
        vm.stage_vars["os_dt"] = 0.016

        vm.broadcast("os:tick", targets_filter=("Runtime",))
        for lst in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
            vm.stage_lists[lst].clear()
        vm.broadcast("app:draw", targets_filter=("Runtime",))

        vm_vw = float(vm.target_vars["Runtime"]["vm_vw"])
        vm_vh = float(vm.target_vars["Runtime"]["vm_vh"])
        self.assertGreater(vm_vw, phys_w)
        self.assertGreater(vm_vh, phys_h)
        self.assertAlmostEqual(vm_vw, phys_w / 0.75, places=1)
        self.assertAlmostEqual(vm_vh, phys_h / 0.75, places=1)

        vm.raw_pen_sizes.clear()
        vm.broadcast("gfx:flush", targets_filter=("Gfx",))
        self.assertGreater(len(vm.raw_pen_sizes), 0)
        for ps in vm.raw_pen_sizes:
            self.assertFalse(abs(ps - 1.0) < 1e-5, f"Unsafe pen size {ps} at ui_scale=0.75")
            self.assertFalse(abs(ps - 3.0) < 1e-5, f"Unsafe pen size {ps} at ui_scale=0.75")

        # Test 0.85 scale & inverse mouse transform
        vm.run_shell("cfg set ui_scale 0.85")
        self.assertAlmostEqual(float(vm.stage_vars["cfg_ui_scale"]), 0.85, places=3)
        phys_w_85 = float(vm.stage_lists["WIN_CW"][slot])
        phys_h_85 = float(vm.stage_lists["WIN_CH"][slot])
        vm.stage_vars["vp_x"] = float(vm.stage_lists["WIN_CX"][slot])
        vm.stage_vars["vp_y"] = float(vm.stage_lists["WIN_CY"][slot])
        vm.stage_vars["vp_w"] = phys_w_85
        vm.stage_vars["vp_h"] = phys_h_85
        vm.stage_vars["ms_x"] = float(vm.stage_vars["vp_x"]) + 85.0
        vm.stage_vars["ms_y"] = float(vm.stage_vars["vp_y"]) + 85.0
        vm.stage_vars["ms_click"] = 1
        vm.broadcast("os:tick", targets_filter=("Runtime",))

        vm_vw_85 = float(vm.target_vars["Runtime"]["vm_vw"])
        vm_vh_85 = float(vm.target_vars["Runtime"]["vm_vh"])
        self.assertAlmostEqual(vm_vw_85, phys_w_85 / 0.85, places=1)
        self.assertAlmostEqual(vm_vh_85, phys_h_85 / 0.85, places=1)

        vbase = int(vm.target_vars["Runtime"]["vm_cur_vbase"])
        vval = vm.target_lists["Runtime"]["VM_VVAL"]
        self.assertAlmostEqual(float(vval[vbase + 8]), 100.0, places=1)
        self.assertAlmostEqual(float(vval[vbase + 9]), 100.0, places=1)

    def test_2_tty_scrollbar_not_overlapped_by_input_bar(self) -> None:
        vm = _TurboWarpPenVM(self.raw_proj_dict)
        vm.boot()
        for i in range(32):
            vm.run_shell(f"echo line_{i}")

        for sc in (1.0, 0.75):
            vm.stage_vars["cfg_ui_scale"] = sc
            vm.stage_vars["os_mode"] = "tty"
            vm.stage_vars["os_dirty"] = 2
            for lst in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
                vm.stage_lists[lst].clear()
            vm.broadcast("os:draw", targets_filter=("Shell",))

            ops = list(vm.stage_lists["DL_OP"])
            xs = list(vm.stage_lists["DL_X"])
            ws = list(vm.stage_lists["DL_W"])

            sb_indices = [
                i for i, op in enumerate(ops)
                if int(op) in (DL_FILL_RECT, DL_FILL_RRECT) and float(xs[i]) >= SCREEN_W - 20
            ]
            self.assertGreater(len(sb_indices), 0, f"Expected scrollbar draw ops at ui_scale={sc}")
            sb_x = min(float(xs[i]) for i in sb_indices)

            in_bar_clips = [
                i for i, op in enumerate(ops)
                if int(op) == DL_CLIP_PUSH and float(xs[i]) <= 5 and float(ws[i]) > 100
            ]
            self.assertGreater(len(in_bar_clips), 0, f"Expected input bar clip_push at ui_scale={sc}")
            last_in_clip = in_bar_clips[-1]
            self.assertLessEqual(float(xs[last_in_clip]) + float(ws[last_in_clip]), sb_x + 0.5)
            self.assertGreater(sb_indices[-1], last_in_clip, "Scrollbar must be drawn after input bar")

    def test_3_settings_pill_cascade_and_ui_scale(self) -> None:
        settings_ps, _ = compile_file("examples/settings.py", minify=False)
        svm = RefPenScriptVM(settings_ps)
        svm.vars["w"] = 480
        svm.vars["h"] = 270
        svm.vars["focused"] = 1
        svm.vars["dt"] = 0.016
        svm.run("init")
        svm.run("tick")
        svm.run("draw")

        ind_start = float(svm.vars["ind_y"])
        # Click tab 2 (Desktop): tabs start at y=28, tab_h=25, gap=4 -> tab 2 is y=86..111
        svm.vars["mx"] = 30
        svm.vars["my"] = 96
        svm.vars["mclick"] = 1
        svm.run("draw")
        svm.vars["mclick"] = 0
        self.assertEqual(int(svm.vars["active_tab"]), 2)
        self.assertEqual(float(svm.vars["tab_t"]), 0.0)

        ys: list[float] = []
        card_ys_by_frame: list[list[float]] = []
        for _ in range(30):
            svm.vars["dt"] = 0.016
            svm.run("tick")
            svm.draws.clear()
            svm.run("draw")
            ys.append(float(svm.vars["ind_y"]))
            panels = [float(d[2]) for d in svm.draws if d[0] == "UI_PANEL"]
            if panels:
                card_ys_by_frame.append(panels)

        self.assertGreater(ys[-1], ind_start + 30.0)
        self.assertLess(ys[0], ys[-1], "ind_y must ease over multiple ticks")
        self.assertAlmostEqual(ys[-1], float(svm.vars["ind_target_y"]), places=1)
        self.assertEqual(float(svm.vars["tab_t"]), 1.0)
        self.assertGreater(len(card_ys_by_frame), 2)
        self.assertGreater(card_ys_by_frame[0][0], card_ys_by_frame[-1][0], "Cards must slide up during cascade")

        # Switch back to tab 0 (Appearance) and click 75% UI Scale button
        svm.vars["mx"] = 30
        svm.vars["my"] = 35
        svm.vars["mclick"] = 1
        svm.run("draw")
        svm.vars["mclick"] = 0
        for _ in range(30):
            svm.vars["dt"] = 0.016
            svm.run("tick")
        svm.draws.clear()
        svm.run("draw")

        scale_panel = [d for d in svm.draws if d[0] == "UI_PANEL" and d[5] == "UI Scale"]
        self.assertEqual(len(scale_panel), 1)
        _, sx, sy, sw, sh, _ = scale_panel[0]

        # Verify Settings inactive sidebar tabs, Wallpaper & UI Scale use rounded UI_TAB / UI_BUTTON (no sharp GFX_BOX)
        inactive_tabs = [d for d in svm.draws if d[0] == "UI_TAB" and int(d[6]) == 0]
        self.assertEqual(len(inactive_tabs), 6, "Sidebar must render 6 inactive rounded tab pills")
        inactive_btns = [d for d in svm.draws if d[0] == "UI_BUTTON" and int(d[6]) == 0]
        scale_btns = [d for d in inactive_btns if abs(float(d[2]) - (float(sy) + 23.0)) < 2.0]
        self.assertGreaterEqual(len(scale_btns), 3, "UI Scale must render 3 inactive rounded buttons")
        wall_panel = [d for d in svm.draws if d[0] == "UI_PANEL" and d[5] == "Wallpaper"]
        self.assertEqual(len(wall_panel), 1)
        _, wx_p, wy_p, _, _, _ = wall_panel[0]
        wall_btns = [d for d in inactive_btns if abs(float(d[2]) - (float(wy_p) + 22.0)) < 2.0]
        self.assertGreaterEqual(len(wall_btns), 3, "Wallpaper must render 3 inactive rounded buttons")
        sharp_boxes = [d for d in svm.draws if d[0] == "GFX_BOX"]
        for d in inactive_tabs + wall_btns + scale_btns:
            bx, by = float(d[1]), float(d[2])
            self.assertFalse(
                any(abs(float(g[1]) - bx) < 1.0 and abs(float(g[2]) - by) < 1.0 for g in sharp_boxes),
                f"Sharp GFX_BOX must not be drawn over rounded pill at ({bx}, {by})",
            )
        svm.vars["mx"] = float(sx) + 16.0
        svm.vars["my"] = float(sy) + 32.0
        svm.vars["mclick"] = 1
        svm.run("draw")
        svm.vars["mclick"] = 0
        self.assertEqual(svm.cfg.get("ui_scale"), "0.75")

    def test_4_session_motion_translucent_morph_and_close(self) -> None:
        # 1. MotionSim: Minimize/Unminimize dock pill morph + alpha, Close drop + easeInCubic, Launcher & Dock
        sim = MotionSim()
        w1 = sim.open_window(0.0, 40, 30, 300, 200)
        sim.step(0.5)

        sim.minimize_window(1.0, w1)
        sim.step(1.0 + ANIM_MIN_DUR * 0.5)
        wa1 = sim.get_wa(w1)
        assert wa1 is not None
        self.assertGreater(wa1.alpha, 0.0)
        self.assertLess(wa1.alpha, 1.0)
        self.assertAlmostEqual(wa1.ty, float(ANIM_DOCK_PILL_Y), places=2)
        self.assertAlmostEqual(wa1.th, float(ANIM_DOCK_PILL_H), places=2)
        self.assertAlmostEqual(wa1.er, float(ANIM_DOCK_PILL_R), places=2)
        sim.step(1.0 + ANIM_MIN_DUR + 0.02)
        self.assertIsNone(sim.get_wa(w1))

        sim.unminimize_window(2.0, w1)
        sim.step(2.0 + ANIM_UNMIN_DUR * 0.5)
        wa1 = sim.get_wa(w1)
        assert wa1 is not None
        self.assertGreater(wa1.alpha, 0.0)
        self.assertLess(wa1.alpha, 1.0)
        sim.step(2.0 + ANIM_UNMIN_DUR + 0.02)
        self.assertIsNone(sim.get_wa(w1))

        sim.close_window(3.0, w1)
        wa1 = sim.get_wa(w1)
        assert wa1 is not None
        self.assertAlmostEqual(wa1.ty, 30 + 100.0 + ANIM_CLOSE_DROP_Y, places=2)
        sim.step(3.0 + ANIM_CLOSE_DUR * 0.5)
        self.assertGreater(wa1.cy, 30.0)
        sim.step(3.0 + ANIM_CLOSE_DUR + 0.02)
        self.assertIsNone(sim._find_win(w1))

        # 2. Real Scratch Gfx translucent fill_rrect: DL_ALPHA + non-overlapping 2px chords when clipped
        vm = _TurboWarpPenVM(self.raw_proj_dict)
        vm.boot()
        for lst in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
            vm.stage_lists[lst].clear()

        def emit(op: int, x=0, y=0, w=0, h=0, p1=0, p2=0, s="") -> None:
            vm.stage_lists["DL_OP"].append(op)
            vm.stage_lists["DL_X"].append(x)
            vm.stage_lists["DL_Y"].append(y)
            vm.stage_lists["DL_W"].append(w)
            vm.stage_lists["DL_H"].append(h)
            vm.stage_lists["DL_P1"].append(p1)
            vm.stage_lists["DL_P2"].append(p2)
            vm.stage_lists["DL_STR"].append(s)

        emit(DL_CLIP_PUSH, 90, 90, 100, 40)
        emit(DL_ALPHA, p1=0.5)
        emit(DL_FILL_RRECT, 100, 100, 80, 20, 6, 0x3366CC)
        emit(DL_ALPHA, p1=1.0)
        emit(DL_CLIP_POP)

        vm.alpha_strokes.clear()
        vm.transparency_log.clear()
        vm.broadcast("gfx:flush", targets_filter=("Gfx",))

        self.assertIn(50.0, [round(t, 1) for t in vm.transparency_log])
        self.assertEqual(float(vm.target_vars["Gfx"]["pr_tr"]), 0.0)
        trans_strokes = [s for s in vm.alpha_strokes if s[5] > 0.0]
        self.assertGreater(len(trans_strokes), 1)
        ys = sorted({round(s[1], 3) for s in trans_strokes})
        for y0, y1 in zip(ys, ys[1:]):
            self.assertGreaterEqual(y1 - y0, 1.99, f"Overlapping translucent chords at y={y0}, {y1}")

    def test_5_files_directory_change_cascade(self) -> None:
        files_ps, _ = compile_file("examples/files.py", minify=False)
        fvm = RefPenScriptVM(files_ps)
        fvm.vars["w"] = 384
        fvm.vars["h"] = 236
        fvm.vars["focused"] = 1
        fvm.vfs_dirs.update({"/home", "/home/user", "/home/user/sub"})
        fvm.vfs["/home/user/sub/a.txt"] = "ok"
        fvm.run("init")

        # Navigate down to 'sub' (row 0='..', row 1='sub') and press Enter
        fvm.vars["key"] = "down"
        fvm.run("tick")
        fvm.vars["key"] = "enter"
        fvm.vars["dt"] = 0.016
        fvm.run("tick")
        fvm.vars["key"] = ""

        self.assertEqual(fvm.vars["cur_dir"], "/home/user/sub")
        self.assertEqual(int(fvm.vars["list_anim"]), 1)
        fvm.vars["dt"] = 0.016
        fvm.run("tick")
        self.assertGreater(float(fvm.vars["list_anim_t"]), 0.0)
        for _ in range(30):
            fvm.vars["dt"] = 0.016
            fvm.run("tick")
        self.assertEqual(int(fvm.vars["list_anim"]), 0)
        self.assertEqual(float(fvm.vars["list_anim_t"]), 1.0)
        fvm.vars["need_redraw"] = 0
        fvm.run("tick")
        self.assertEqual(int(fvm.vars["need_redraw"]), 0)

    def test_6_v091_morph_color_seamless_and_close(self) -> None:
        self.assertAlmostEqual(ANIM_CLOSE_DUR, 0.255, places=3)

        vm = _TurboWarpPenVM(self.raw_proj_dict)
        vm.boot()
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.timer_val = 1.0
        vm.run_shell("files")
        vm.timer_val = 5.0
        vm.broadcast("os:draw", targets_filter=("Session",))

        def get_wa(wid: int, field: str, cast=float):
            wids = [int(x) for x in vm.target_lists["Session"]["WA_WIDS"]]
            if wid not in wids:
                return None
            idx = wids.index(wid)
            return cast(vm.target_lists["Session"][field][idx])

        th_surf_low = int(vm.stage_vars["th_surf_low"])
        th_prim = int(vm.stage_vars["th_primary"])
        th_prim_cont = int(vm.stage_vars["th_primary_cont"])
        files_wid = int(vm.stage_lists["WIN_ID"][-1])
        wx = float(vm.stage_lists["WIN_X"][-1])
        wy = float(vm.stage_lists["WIN_Y"][-1])
        ww = float(vm.stage_lists["WIN_W"][-1])
        init_r = float(vm.target_vars["Session"]["wm_win_r"])

        def clear_dl() -> None:
            for lst in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
                vm.stage_lists[lst].clear()

        def dl_items(op_code: int) -> list[tuple[float, float, float, float, float, float, str]]:
            ops = vm.stage_lists["DL_OP"]
            out = []
            for i, op in enumerate(ops):
                if int(op) == op_code:
                    out.append((
                        float(vm.stage_lists["DL_X"][i]),
                        float(vm.stage_lists["DL_Y"][i]),
                        float(vm.stage_lists["DL_W"][i]),
                        float(vm.stage_lists["DL_H"][i]),
                        float(vm.stage_lists["DL_P1"][i]),
                        float(vm.stage_lists["DL_P2"][i]),
                        str(vm.stage_lists["DL_STR"][i]),
                    ))
            return out

        # 1. Trigger Minimize via real Minimize button click
        vm.timer_val = 5.0
        vm.stage_vars["ms_x"] = wx + ww - 60.0
        vm.stage_vars["ms_y"] = wy + 8.0
        vm.stage_vars["ms_pressed"] = 1
        vm.stage_vars["ms_down"] = 1
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.stage_vars["ms_pressed"] = 0
        vm.stage_vars["ms_down"] = 0
        self.assertEqual(get_wa(files_wid, "WA_KINDS", int), 4)

        # Mid-Minimize: dock pill must stay visible in dock (not hidden!)
        vm.timer_val = 5.0 + ANIM_MIN_DUR * 0.35
        clear_dl()
        vm.broadcast("os:draw", targets_filter=("Session",))
        mid_dock_fills = [r for r in dl_items(DL_FILL_RRECT) if r[5] == th_surf_low and r[1] >= 320]
        mid_dock_texts = [tx for tx in dl_items(DL_TEXT) if tx[6] == "Files" and tx[1] >= 320]
        self.assertGreaterEqual(len(mid_dock_fills), 1, "Dock pill must remain visible during Minimize")
        self.assertGreaterEqual(len(mid_dock_texts), 1, "Dock pill label must remain visible during Minimize")

        # Near end of Minimize (wa_alpha == 1.0): dock pill underneath + landing morph pill on top match pixel-for-pixel
        vm.timer_val = 5.0 + ANIM_MIN_DUR * 0.92
        clear_dl()
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(get_wa(files_wid, "WA_ALPHAS"), 1.0)
        morph_fills = [r for r in dl_items(DL_FILL_RRECT) if r[5] == th_surf_low and r[1] >= 320]
        self.assertEqual(len(morph_fills), 2, "Expected static dock pill + landing morph pill at end of Minimize")
        morph_fill = morph_fills[-1]
        morph_icons = [ic for ic in dl_items(DL_ICON) if ic[1] >= 320]
        morph_texts = [tx for tx in dl_items(DL_TEXT) if tx[6] == "Files" and tx[1] >= 320]
        morph_lines = [ln for ln in dl_items(DL_LINE) if ln[1] >= 340 and abs(ln[3] - ln[1]) < 0.1]
        self.assertEqual(len(morph_texts), 2)
        self.assertEqual(len(morph_lines), 2)

        # Static dock pill right after Minimize completes
        vm.timer_val = 5.0 + ANIM_MIN_DUR + 0.05
        clear_dl()
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertIsNone(get_wa(files_wid, "WA_KINDS", int))
        dock_fills = [r for r in dl_items(DL_FILL_RRECT) if r[5] == th_surf_low and r[1] >= 320]
        self.assertEqual(len(dock_fills), 1)
        dock_fill = dock_fills[0]
        dock_icons = [ic for ic in dl_items(DL_ICON) if ic[1] >= 320]
        dock_texts = [tx for tx in dl_items(DL_TEXT) if tx[6] == "Files" and tx[1] >= 320]
        dock_lines = [ln for ln in dl_items(DL_LINE) if ln[1] >= 340 and abs(ln[3] - ln[1]) < 0.1]

        self.assertAlmostEqual(morph_fill[0], dock_fill[0], delta=0.2)
        self.assertAlmostEqual(morph_fill[1], dock_fill[1], delta=0.2)
        self.assertAlmostEqual(morph_fill[2], dock_fill[2], delta=0.2)
        self.assertAlmostEqual(morph_fill[3], dock_fill[3], delta=0.2)
        self.assertAlmostEqual(morph_fill[4], dock_fill[4], delta=0.2)
        self.assertAlmostEqual(morph_icons[-1][1], dock_icons[-1][1], delta=0.2)
        self.assertAlmostEqual(morph_texts[-1][1], dock_texts[0][1], delta=0.2)
        self.assertAlmostEqual(morph_lines[-1][1], dock_lines[0][1], delta=0.2)

        # 2. Trigger Unminimize via real dock pill click -> fill must be th_surf_low, NOT accent
        vm.timer_val = 6.0
        vm.stage_vars["ms_x"] = dock_fill[0] + dock_fill[2] * 0.5
        vm.stage_vars["ms_y"] = dock_fill[1] + dock_fill[3] * 0.5
        vm.stage_vars["ms_pressed"] = 1
        vm.stage_vars["ms_down"] = 1
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.stage_vars["ms_pressed"] = 0
        vm.stage_vars["ms_down"] = 0
        self.assertEqual(get_wa(files_wid, "WA_KINDS", int), 5)

        vm.timer_val = 6.0 + ANIM_UNMIN_DUR * 0.35
        clear_dl()
        vm.broadcast("os:draw", targets_filter=("Session",))
        # Morphing window pill is drawn above dock (y < 320)
        unmin_fills = [r for r in dl_items(DL_FILL_RRECT) if r[1] < 320]
        self.assertNotIn(th_prim_cont, [int(r[5]) for r in unmin_fills], "Unminimize must not fill with accent")
        self.assertIn(th_surf_low, [int(r[5]) for r in unmin_fills])
        unmin_strokes = [r for r in dl_items(DL_STROKE_RRECT) if r[1] < 320]
        self.assertIn(th_prim, [int(float(r[6])) for r in unmin_strokes])

        # Verify real Gfx translucent stroke_rrect draws only 1px outline (no solid 2px interior fill!)
        clear_dl()
        for op, x, y, w, h, p1, p2, s in (
            (DL_ALPHA, 0, 0, 0, 0, 0.5, 0, ""),
            (DL_STROKE_RRECT, 100, 60, 200, 140, 8, 1, th_prim),
            (DL_ALPHA, 0, 0, 0, 0, 1.0, 0, ""),
        ):
            vm.stage_lists["DL_OP"].append(op)
            vm.stage_lists["DL_X"].append(x)
            vm.stage_lists["DL_Y"].append(y)
            vm.stage_lists["DL_W"].append(w)
            vm.stage_lists["DL_H"].append(h)
            vm.stage_lists["DL_P1"].append(p1)
            vm.stage_lists["DL_P2"].append(p2)
            vm.stage_lists["DL_STR"].append(s)
        vm.alpha_strokes.clear()
        vm.broadcast("gfx:flush", targets_filter=("Gfx",))
        trans_outline = [s for s in vm.alpha_strokes if s[5] > 0.0]
        self.assertGreater(len(trans_outline), 0)
        for x0, y0, x1, y1, psz, _ in trans_outline:
            self.assertLessEqual(psz, 1.2, f"Translucent stroke_rrect used thick pen {psz}")
            self.assertFalse(64.0 < y0 < 196.0 and abs(x1 - x0) > 100.0, f"Unexpected interior fill chord at y={y0}")

        # Finish Unminimize, then trigger Close
        vm.timer_val = 6.5
        vm.broadcast("os:draw", targets_filter=("Session",))
        files_wid = int(vm.stage_lists["WIN_ID"][-1])
        wx = float(vm.stage_lists["WIN_X"][-1])
        wy = float(vm.stage_lists["WIN_Y"][-1])
        ww = float(vm.stage_lists["WIN_W"][-1])

        vm.timer_val = 7.0
        vm.stage_vars["ms_x"] = wx + ww - 12.0
        vm.stage_vars["ms_y"] = wy + 8.0
        vm.stage_vars["ms_pressed"] = 1
        vm.stage_vars["ms_down"] = 1
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.stage_vars["ms_pressed"] = 0
        vm.stage_vars["ms_down"] = 0
        self.assertEqual(get_wa(files_wid, "WA_KINDS", int), 3)

        vm.timer_val = 7.0 + ANIM_CLOSE_DUR * 0.25
        vm.broadcast("os:draw", targets_filter=("Session",))
        close_cw_25 = get_wa(files_wid, "WA_CWS")
        self.assertGreater((ww - close_cw_25) / ww, 0.55, "Close must use easeOutCubic (>55% at t=0.25)")

        vm.timer_val = 7.0 + ANIM_CLOSE_DUR * 0.5
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertLess(get_wa(files_wid, "WA_CWS"), ww * 0.5)
        self.assertGreater(get_wa(files_wid, "WA_CYS"), wy)
        self.assertGreater(get_wa(files_wid, "WA_CRS"), init_r)

    def test_7_v092_settings_real_runtime_rounded_rrects(self) -> None:
        vm = _TurboWarpPenVM(self.raw_proj_dict)
        vm.boot()
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.run_shell("settings")
        slot = vm.stage_lists["WIN_APP"].index("app1")
        vm.stage_vars["vp_app"] = "app1"
        vm.stage_vars["vp_x"] = float(vm.stage_lists["WIN_CX"][slot])
        vm.stage_vars["vp_y"] = float(vm.stage_lists["WIN_CY"][slot])
        vm.stage_vars["vp_w"] = float(vm.stage_lists["WIN_CW"][slot])
        vm.stage_vars["vp_h"] = float(vm.stage_lists["WIN_CH"][slot])
        vm.stage_vars["vp_focused"] = 1
        vm.stage_vars["os_dt"] = 0.016
        vm.broadcast("os:tick", targets_filter=("Runtime",))
        for lst in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
            vm.stage_lists[lst].clear()
        vm.broadcast("app:draw", targets_filter=("Runtime",))
        ops = vm.stage_lists["DL_OP"]
        p1s = vm.stage_lists["DL_P1"]
        fills = [float(p1s[i]) for i, op in enumerate(ops) if int(op) == DL_FILL_RRECT]
        strokes = [float(p1s[i]) for i, op in enumerate(ops) if int(op) == DL_STROKE_RRECT]
        self.assertGreater(len(fills), 10)
        self.assertGreater(len(strokes), 10)
        self.assertTrue(all(r > 0.0 for r in fills), f"All Settings fill_rrect must have r > 0, got {fills}")
        self.assertTrue(all(r > 0.0 for r in strokes), f"All Settings stroke_rrect must have r > 0, got {strokes}")

    def test_8_v093_reversible_animations_and_75pct_buttons(self) -> None:
        # 1. Real Scratch-block Session: mid-Minimize -> Unminimize and mid-Unminimize -> Minimize without jump
        vm = _TurboWarpPenVM(self.raw_proj_dict)
        vm.boot()
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.timer_val = 1.0
        vm.run_shell("files")
        vm.timer_val = 5.0
        vm.broadcast("os:draw", targets_filter=("Session",))

        files_wid = int(vm.stage_lists["WIN_ID"][-1])
        wx = float(vm.stage_lists["WIN_X"][-1])
        wy = float(vm.stage_lists["WIN_Y"][-1])
        ww = float(vm.stage_lists["WIN_W"][-1])
        wh = float(vm.stage_lists["WIN_H"][-1])

        def click_at(px: float, py: float) -> None:
            vm.stage_vars["ms_x"] = px
            vm.stage_vars["ms_y"] = py
            vm.stage_vars["ms_pressed"] = 1
            vm.stage_vars["ms_down"] = 1
            vm.broadcast("os:wm_tick", targets_filter=("Session",))
            vm.stage_vars["ms_pressed"] = 0
            vm.stage_vars["ms_down"] = 0

        def get_wa(wid: int, field: str, cast=float):
            wids = [int(x) for x in vm.target_lists["Session"]["WA_WIDS"]]
            if wid not in wids:
                return None
            idx = wids.index(wid)
            return cast(vm.target_lists["Session"][field][idx])

        # Start Minimize via header Minimize button
        vm.timer_val = 5.0
        click_at(wx + ww - 60.0, wy + 8.0)
        self.assertEqual(get_wa(files_wid, "WA_KINDS", int), 4)

        # Advance to t ~ 0.4 of Minimize and click dock pill of Files
        t_mid = 5.0 + ANIM_MIN_DUR * 0.4
        vm.timer_val = t_mid
        vm.broadcast("os:draw", targets_filter=("Session",))
        mid_cx = get_wa(files_wid, "WA_CXS")
        mid_cy = get_wa(files_wid, "WA_CYS")
        mid_cw = get_wa(files_wid, "WA_CWS")
        mid_ch = get_wa(files_wid, "WA_CHS")
        mid_a = get_wa(files_wid, "WA_ALPHAS")
        self.assertGreater(mid_cw, 80.0)
        self.assertLess(mid_cw, ww)
        self.assertGreater(mid_a, 0.1)
        self.assertLess(mid_a, 0.9)

        dk_tx = get_wa(files_wid, "WA_TXS")
        dk_ty = get_wa(files_wid, "WA_TYS")
        dk_tw = get_wa(files_wid, "WA_TWS")
        dk_th = get_wa(files_wid, "WA_THS")
        click_at(dk_tx + dk_tw * 0.5, dk_ty + dk_th * 0.5)
        self.assertEqual(get_wa(files_wid, "WA_KINDS", int), 5)
        self.assertAlmostEqual(get_wa(files_wid, "WA_SXS"), mid_cx, delta=0.5)
        self.assertAlmostEqual(get_wa(files_wid, "WA_SYS"), mid_cy, delta=0.5)
        self.assertAlmostEqual(get_wa(files_wid, "WA_SWS"), mid_cw, delta=0.5)
        self.assertAlmostEqual(get_wa(files_wid, "WA_SHS"), mid_ch, delta=0.5)
        self.assertAlmostEqual(get_wa(files_wid, "WA_ALPHA_SS"), mid_a, delta=0.02)
        rev_dur = get_wa(files_wid, "WA_DURS")
        self.assertGreaterEqual(rev_dur, ANIM_MIN_REV_DUR)
        self.assertLess(rev_dur, ANIM_UNMIN_DUR)

        # Next frame: moves toward full size, alpha decreases smoothly without jumping to 1
        vm.timer_val = t_mid + 0.02
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertGreater(get_wa(files_wid, "WA_CWS"), mid_cw)
        self.assertLess(get_wa(files_wid, "WA_ALPHAS"), mid_a + 0.01)

        # Finish Unminimize cleanly
        vm.timer_val = t_mid + rev_dur + 0.05
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertIsNone(get_wa(files_wid, "WA_KINDS", int))
        self.assertAlmostEqual(float(vm.stage_lists["WIN_W"][-1]), ww, delta=0.5)

        # Start Minimize -> complete -> start Unminimize -> click dock pill at t ~ 0.4 -> reverse to Minimize
        vm.timer_val = 7.0
        click_at(dk_tx + dk_tw * 0.5, dk_ty + dk_th * 0.5)
        vm.timer_val = 7.0 + ANIM_MIN_DUR + 0.05
        vm.broadcast("os:draw", targets_filter=("Session",))
        files_slot = vm.stage_lists["WIN_ID"].index(files_wid)
        self.assertEqual(int(vm.stage_lists["WIN_MIN"][files_slot]), 1)

        vm.timer_val = 8.0
        click_at(dk_tx + dk_tw * 0.5, dk_ty + dk_th * 0.5)
        self.assertEqual(get_wa(files_wid, "WA_KINDS", int), 5)
        t_unm_mid = 8.0 + ANIM_UNMIN_DUR * 0.4
        vm.timer_val = t_unm_mid
        vm.broadcast("os:draw", targets_filter=("Session",))
        u_cw = get_wa(files_wid, "WA_CWS")
        u_ch = get_wa(files_wid, "WA_CHS")
        u_a = get_wa(files_wid, "WA_ALPHAS")
        self.assertGreater(u_a, 0.1)
        self.assertLess(u_a, 0.95)

        click_at(dk_tx + dk_tw * 0.5, dk_ty + dk_th * 0.5)
        self.assertEqual(get_wa(files_wid, "WA_KINDS", int), 4)
        self.assertAlmostEqual(get_wa(files_wid, "WA_SWS"), u_cw, delta=0.5)
        self.assertAlmostEqual(get_wa(files_wid, "WA_SHS"), u_ch, delta=0.5)
        self.assertAlmostEqual(get_wa(files_wid, "WA_ALPHA_SS"), u_a, delta=0.02)
        self.assertLess(get_wa(files_wid, "WA_DURS"), ANIM_MIN_DUR)

        vm.timer_val = t_unm_mid + 0.02
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertLess(get_wa(files_wid, "WA_CWS"), u_cw)
        self.assertGreaterEqual(get_wa(files_wid, "WA_ALPHAS"), u_a - 0.01)

        # 2. ui_scale = 0.75 button proportions in Session + Settings / Files / Editor
        vm.run_shell("cfg set ui_scale 0.75")
        vm.timer_val = 9.0
        vm.broadcast("os:draw", targets_filter=("Session",))
        sess_v = vm.target_vars["Session"]
        dk_ph_75 = float(sess_v["dk_ph"])
        dk_apps_75 = float(sess_v["dk_apps_w"])
        dk_tty_75 = float(sess_v["dk_tty_w"])
        self.assertAlmostEqual(dk_apps_75 / dk_ph_75, 64.0 / 20.0, delta=0.15)
        self.assertAlmostEqual(dk_tty_75 / dk_ph_75, 40.0 / 20.0, delta=0.15)
        self.assertAlmostEqual(float(sess_v["wm_btn_w"]) / float(sess_v["wm_btn_h"]), 18.0 / 16.0, delta=0.1)

        # Settings at 75% scale (512/0.75 x 284/0.75) + fast sidebar tab switching
        settings_ps, _ = compile_file("examples/settings.py", minify=False)
        svm = RefPenScriptVM(settings_ps)
        svm.vars["w"] = 512.0 / 0.75
        svm.vars["h"] = 284.0 / 0.75
        svm.vars["focused"] = 1
        svm.vars["dt"] = 0.016
        svm.run("init")
        svm.run("tick")
        svm.draws.clear()
        svm.run("draw")
        btns_75 = [d for d in svm.draws if d[0] == "UI_BUTTON" and float(d[3]) > 0 and float(d[4]) > 0]
        self.assertGreater(len(btns_75), 5)
        for d in btns_75:
            ratio = float(d[3]) / float(d[4])
            self.assertLessEqual(ratio, 4.5, f"Settings button stretched at 75%: w={d[3]}, h={d[4]}, lbl={d[5]}")

        # Fast tab switch 0 -> 5 -> 2 smoothly redirects ind_y
        svm.vars["mx"] = 30
        svm.vars["my"] = 180
        svm.vars["mclick"] = 1
        svm.run("draw")
        svm.vars["mclick"] = 0
        for _ in range(3):
            svm.vars["dt"] = 0.016
            svm.run("tick")
        mid_ind = float(svm.vars["ind_y"])
        svm.vars["mx"] = 30
        svm.vars["my"] = 96
        svm.vars["mclick"] = 1
        svm.run("draw")
        svm.vars["mclick"] = 0
        self.assertAlmostEqual(float(svm.vars["ind_y"]), mid_ind, delta=0.1)

        # Files & Editor at 75% scale
        for app_path, app_w, app_h in (("examples/files.py", 384.0, 236.0), ("examples/editor.py", 400.0, 250.0)):
            ps_code, _ = compile_file(app_path, minify=False)
            avm = RefPenScriptVM(ps_code)
            avm.vars["w"] = app_w / 0.75
            avm.vars["h"] = app_h / 0.75
            avm.vars["focused"] = 1
            avm.vars["dt"] = 0.016
            avm.run("init")
            avm.run("tick")
            avm.draws.clear()
            avm.run("draw")
            abuts = [d for d in avm.draws if d[0] == "UI_BUTTON" and float(d[4]) > 14.0]
            self.assertGreater(len(abuts), 5)
            for d in abuts:
                self.assertLessEqual(float(d[3]) / float(d[4]), 4.2, f"{app_path} button stretched at 75%: {d}")


if __name__ == "__main__":
    unittest.main()

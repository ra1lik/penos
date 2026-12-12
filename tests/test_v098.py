"""Tests for PenOS v0.9.8: parallel window/launcher animations and 1.5x base duration rescaling."""
from __future__ import annotations

import os
import tempfile
import unittest

from build import build_penos
from penos.config import OS_VERSION, SCREEN_W
from penos.wm.motion import (
    ANIM_CLOSE_DUR,
    ANIM_DOCK_DUR,
    ANIM_EXP_CLOSE_DUR,
    ANIM_EXP_DUR,
    ANIM_LNCH_CLOSE_DUR,
    ANIM_LNCH_HOV_DUR,
    ANIM_LNCH_ITEM_DUR,
    ANIM_LNCH_MIN_REV_DUR,
    ANIM_LNCH_OPEN_DUR,
    ANIM_LNCH_STAGGER,
    ANIM_MIN_DUR,
    ANIM_MIN_REV_DUR,
    ANIM_MORPH_DUR,
    ANIM_OPEN_DUR,
    ANIM_UNMIN_DUR,
    MotionSim,
    anim_progress,
    dock_anchor_rect,
)
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project
from tests.test_v0671 import _TurboWarpPenVM


class V098ReleaseTests(unittest.TestCase):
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

    @staticmethod
    def _win_slot(vm: _TurboWarpPenVM, wid: int) -> int:
        return [int(x) for x in vm.stage_lists["WIN_ID"]].index(wid)

    @staticmethod
    def _wa_get(vm: _TurboWarpPenVM, wid: int, field: str, cast=float):
        wids = [int(x) for x in vm.target_lists["Session"]["WA_WIDS"]]
        if wid not in wids:
            return None
        idx = wids.index(wid)
        return cast(vm.target_lists["Session"][field][idx])

    @staticmethod
    def _click_session(vm: _TurboWarpPenVM, px: float, py: float) -> None:
        vm.stage_vars["ms_x"] = px
        vm.stage_vars["ms_y"] = py
        vm.stage_vars["ms_pressed"] = 1
        vm.stage_vars["ms_down"] = 1
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.stage_vars["ms_pressed"] = 0
        vm.stage_vars["ms_down"] = 0
        vm.broadcast("os:wm_tick", targets_filter=("Session",))

    def test_1_base_durations_rescaled_15x_and_2x_doubles_new_base(self) -> None:
        self.assertEqual(OS_VERSION, "0.9.8")
        validate_project(self.proj_dict)
        usage_pct = (self.report.json_bytes / SCRATCH_MAX_PROJECT_JSON_BYTES) * 100.0
        self.assertLess(usage_pct, 80.0, f"project.json {usage_pct:.2f}% >= 80%")

        self.assertAlmostEqual(ANIM_OPEN_DUR, 0.30, places=4)
        self.assertAlmostEqual(ANIM_CLOSE_DUR, 0.255, places=4)
        self.assertAlmostEqual(ANIM_MIN_DUR, 0.30, places=4)
        self.assertAlmostEqual(ANIM_UNMIN_DUR, 0.33, places=4)
        self.assertAlmostEqual(ANIM_MORPH_DUR, 0.33, places=4)
        self.assertAlmostEqual(ANIM_MIN_REV_DUR, 0.12, places=4)
        self.assertAlmostEqual(ANIM_LNCH_OPEN_DUR, 0.27, places=4)
        self.assertAlmostEqual(ANIM_LNCH_CLOSE_DUR, 0.21, places=4)
        self.assertAlmostEqual(ANIM_LNCH_HOV_DUR, 0.15, places=4)
        self.assertAlmostEqual(ANIM_LNCH_STAGGER, 0.027, places=4)
        self.assertAlmostEqual(ANIM_LNCH_ITEM_DUR, 0.21, places=4)
        self.assertAlmostEqual(ANIM_LNCH_MIN_REV_DUR, 0.09, places=4)
        self.assertAlmostEqual(ANIM_DOCK_DUR, 0.27, places=4)
        self.assertAlmostEqual(ANIM_EXP_DUR, 0.24, places=4)
        self.assertAlmostEqual(ANIM_EXP_CLOSE_DUR, 0.195, places=4)

        # Default 1x equals former 1.5x; new 2x doubles the new base (0.30 -> 0.60)
        self.assertAlmostEqual(anim_progress(1.15, 1.0, ANIM_MIN_DUR, 1.0), 0.5, places=4)
        self.assertAlmostEqual(anim_progress(1.30, 1.0, ANIM_MIN_DUR, 2.0), 0.5, places=4)
        self.assertAlmostEqual(anim_progress(1.59, 1.0, ANIM_MIN_DUR, 2.0), 0.9833, places=3)
        self.assertAlmostEqual(anim_progress(1.60, 1.0, ANIM_MIN_DUR, 2.0), 1.0, places=4)

        vm = _TurboWarpPenVM(self.raw_proj_dict)
        vm.boot()
        self.assertAlmostEqual(float(vm.stage_vars["cfg_anim_scale"]), 1.0, places=4)
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.timer_val = 2.0
        vm.run_shell("files")
        files_wid = int(vm.stage_lists["WIN_ID"][-1])
        self.assertAlmostEqual(self._wa_get(vm, files_wid, "WA_DURS"), 0.30, places=4)
        vm.timer_val = 2.25
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(self._wa_get(vm, files_wid, "WA_KINDS", int), 1)
        vm.timer_val = 2.31
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertIsNone(self._wa_get(vm, files_wid, "WA_KINDS", int))

        # 2.0x speed scale doubles the new 0.30s Minimize base to 0.60s
        vm.run_shell("cfg set anim_scale 2.0")
        self.assertAlmostEqual(float(vm.stage_vars["cfg_anim_scale"]), 2.0, places=4)
        wx = float(vm.stage_lists["WIN_X"][-1])
        wy = float(vm.stage_lists["WIN_Y"][-1])
        ww = float(vm.stage_lists["WIN_W"][-1])
        vm.timer_val = 4.0
        self._click_session(vm, wx + ww - 60.0, wy + 8.0)
        self.assertEqual(self._wa_get(vm, files_wid, "WA_KINDS", int), 4)
        vm.timer_val = 4.30
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(self._wa_get(vm, files_wid, "WA_KINDS", int), 4)
        self.assertAlmostEqual(self._wa_get(vm, files_wid, "WA_ALPHAS"), 0.5 * 1.15, delta=0.02)
        vm.timer_val = 4.61
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertIsNone(self._wa_get(vm, files_wid, "WA_KINDS", int))

    def test_2_parallel_minimize_and_unminimize_in_motion_sim_and_session(self) -> None:
        # MotionSim check
        sim = MotionSim()
        w1 = sim.open_window(0.0, 20, 20, 220, 150)
        sim.step(0.5)
        w2 = sim.open_window(0.6, 80, 40, 260, 180)
        sim.step(1.2)
        sim.minimize_window(1.3, w1)
        sim.step(1.3 + ANIM_MIN_DUR + 0.02)

        # Start Minimize on w2 at t=2.0, then at mid-flight Unminimize w1 -> both animate in parallel
        sim.click_dock_tab(2.0, w2)
        t_mid = 2.0 + ANIM_MIN_DUR * 0.4
        sim.step(t_mid)
        w2_cw_before = sim.get_wa(w2).cw
        sim.click_dock_tab(t_mid, w1)

        self.assertIsNotNone(sim.get_wa(w2))
        self.assertIsNotNone(sim.get_wa(w1))
        self.assertEqual(sim.get_wa(w2).kind, 4)
        self.assertEqual(sim.get_wa(w1).kind, 5)
        self.assertEqual(sim.focus_id, w1)
        self.assertEqual(sim.wins[-1].wid, w1)

        sim.step(t_mid + 0.04)
        self.assertLess(sim.get_wa(w2).cw, w2_cw_before)
        self.assertGreater(sim.get_wa(w1).cw, 50.0)

        sim.step(2.0 + ANIM_MIN_DUR + 0.02)
        self.assertIsNone(sim.get_wa(w2))
        self.assertTrue(sim._find_win(w2).minimized)
        self.assertIsNotNone(sim.get_wa(w1))  # w1 started later and lasts ANIM_UNMIN_DUR

        sim.step(t_mid + ANIM_UNMIN_DUR + 0.02)
        self.assertIsNone(sim.get_wa(w1))
        self.assertFalse(sim._find_win(w1).minimized)

        # Real Session Scratch blocks check
        vm = _TurboWarpPenVM(self.raw_proj_dict)
        vm.boot()
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.timer_val = 1.0
        vm.run_shell("files")
        vm.timer_val = 2.0
        vm.broadcast("os:draw", targets_filter=("Session",))

        term_wid = int(vm.stage_lists["WIN_ID"][0])
        files_wid = int(vm.stage_lists["WIN_ID"][1])
        self.assertEqual(int(vm.stage_vars["wm_focus_id"]), files_wid)

        # Minimize term first so we can Unminimize it while Files is minimizing
        tx = float(vm.stage_lists["WIN_X"][0])
        ty = float(vm.stage_lists["WIN_Y"][0])
        tw = float(vm.stage_lists["WIN_W"][0])
        vm.timer_val = 2.1
        self._click_session(vm, tx + 8.0, ty + 6.0)  # raise term (left of Files x=40)
        vm.timer_val = 2.2
        self._click_session(vm, tx + tw - 60.0, ty + 8.0)  # minimize term
        vm.timer_val = 2.2 + ANIM_MIN_DUR + 0.05
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(int(vm.stage_lists["WIN_MIN"][self._win_slot(vm, term_wid)]), 1)

        # Start Minimize on Files at t=3.0
        f_slot = self._win_slot(vm, files_wid)
        fx = float(vm.stage_lists["WIN_X"][f_slot])
        fy = float(vm.stage_lists["WIN_Y"][f_slot])
        fw = float(vm.stage_lists["WIN_W"][f_slot])
        vm.timer_val = 3.0
        self._click_session(vm, fx + fw - 60.0, fy + 8.0)
        self.assertEqual(self._wa_get(vm, files_wid, "WA_KINDS", int), 4)

        # Advance mid-flight and click Term dock pill (first tab in dock, around x=110, y=336)
        t_split = 3.0 + ANIM_MIN_DUR * 0.4
        vm.timer_val = t_split
        vm.broadcast("os:draw", targets_filter=("Session",))
        files_cw_mid = self._wa_get(vm, files_wid, "WA_CWS")
        self.assertGreater(files_cw_mid, 80.0)
        self.assertLess(files_cw_mid, fw)

        self._click_session(vm, 115.0, 336.0)
        self.assertEqual(self._wa_get(vm, files_wid, "WA_KINDS", int), 4)
        self.assertEqual(self._wa_get(vm, term_wid, "WA_KINDS", int), 5)
        self.assertEqual(int(vm.stage_vars["wm_focus_id"]), term_wid)
        self.assertEqual(int(vm.stage_lists["WIN_ID"][-1]), term_wid)

        vm.timer_val = t_split + 0.05
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertLess(self._wa_get(vm, files_wid, "WA_CWS"), files_cw_mid)
        self.assertGreater(self._wa_get(vm, term_wid, "WA_CWS"), 80.0)

        vm.timer_val = t_split + ANIM_UNMIN_DUR + 0.05
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(len(vm.target_lists["Session"]["WA_WIDS"]), 0)
        self.assertEqual(int(vm.stage_lists["WIN_MIN"][self._win_slot(vm, files_wid)]), 1)
        self.assertEqual(int(vm.stage_lists["WIN_MIN"][self._win_slot(vm, term_wid)]), 0)

    def test_3_parallel_mixed_transitions_and_close_isolation(self) -> None:
        vm = _TurboWarpPenVM(self.raw_proj_dict)
        vm.boot()
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.timer_val = 1.0
        vm.run_shell("files")
        vm.timer_val = 2.0
        vm.broadcast("os:draw", targets_filter=("Session",))

        term_wid = int(vm.stage_lists["WIN_ID"][0])
        files_wid = int(vm.stage_lists["WIN_ID"][1])

        # Maximize Term while opening Settings -> both animate simultaneously
        tx = float(vm.stage_lists["WIN_X"][0])
        ty = float(vm.stage_lists["WIN_Y"][0])
        tw = float(vm.stage_lists["WIN_W"][0])
        vm.timer_val = 3.0
        self._click_session(vm, tx + 8.0, ty + 6.0)
        vm.timer_val = 3.05
        self._click_session(vm, tx + tw - 40.0, ty + 8.0)  # maximize Term
        self.assertEqual(self._wa_get(vm, term_wid, "WA_KINDS", int), 2)

        vm.timer_val = 3.12
        vm.run_shell("settings")
        settings_wid = int(vm.stage_lists["WIN_ID"][-1])
        self.assertEqual(self._wa_get(vm, term_wid, "WA_KINDS", int), 2)
        self.assertEqual(self._wa_get(vm, settings_wid, "WA_KINDS", int), 1)

        vm.timer_val = 3.20
        vm.broadcast("os:draw", targets_filter=("Session",))
        term_w_mid = float(vm.stage_lists["WIN_W"][self._win_slot(vm, term_wid)])
        self.assertGreater(term_w_mid, tw)
        self.assertLess(term_w_mid, float(SCREEN_W))
        self.assertGreater(self._wa_get(vm, settings_wid, "WA_CWS"), 20.0)

        # Close Settings mid-open while Term is still finishing Maximize
        sx = float(vm.stage_lists["WIN_X"][self._win_slot(vm, settings_wid)])
        sy = float(vm.stage_lists["WIN_Y"][self._win_slot(vm, settings_wid)])
        sw = float(vm.stage_lists["WIN_W"][self._win_slot(vm, settings_wid)])
        # Close button on Settings (click inside closing target or via header area)
        vm.timer_val = 3.22
        # Hit-test uses WIN_X..WIN_W; click Close button at top-right of Settings logical rect
        self._click_session(vm, sx + sw - 12.0, sy + 8.0)
        self.assertEqual(self._wa_get(vm, settings_wid, "WA_KINDS", int), 3)
        self.assertEqual(self._wa_get(vm, term_wid, "WA_KINDS", int), 2)
        # Focus shifted immediately away from closing Settings
        self.assertNotEqual(int(vm.stage_vars["wm_focus_id"]), settings_wid)

        # Clicking over closing Settings's rect does NOT intercept clicks
        self._click_session(vm, sx + sw * 0.5, sy + 40.0)
        self.assertNotEqual(int(vm.stage_vars["wm_focus_id"]), settings_wid)

        # Term finishes Maximize before Settings finishes Close -> Term is maxed, Settings still closing
        vm.timer_val = 3.40
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertIsNone(self._wa_get(vm, term_wid, "WA_KINDS", int))
        self.assertEqual(float(vm.stage_lists["WIN_W"][self._win_slot(vm, term_wid)]), float(SCREEN_W))
        self.assertEqual(self._wa_get(vm, settings_wid, "WA_KINDS", int), 3)

        # Settings finishes Close cleanly and releases slot
        vm.timer_val = 3.22 + ANIM_CLOSE_DUR + 0.05
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertNotIn(settings_wid, [int(x) for x in vm.stage_lists["WIN_ID"]])
        self.assertEqual(len(vm.target_lists["Session"]["WA_WIDS"]), 0)
        self.assertIn(files_wid, [int(x) for x in vm.stage_lists["WIN_ID"]])

    def test_4_isolated_midflight_reversal_does_not_disturb_sibling(self) -> None:
        vm = _TurboWarpPenVM(self.raw_proj_dict)
        vm.boot()
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.timer_val = 1.0
        vm.run_shell("files")
        vm.timer_val = 2.0
        vm.broadcast("os:draw", targets_filter=("Session",))

        term_wid = int(vm.stage_lists["WIN_ID"][0])
        files_wid = int(vm.stage_lists["WIN_ID"][1])

        # Start Minimize on Files at t=3.0, and Maximize on Term at t=3.05
        f_slot = self._win_slot(vm, files_wid)
        fx = float(vm.stage_lists["WIN_X"][f_slot])
        fy = float(vm.stage_lists["WIN_Y"][f_slot])
        fw = float(vm.stage_lists["WIN_W"][f_slot])
        vm.timer_val = 3.0
        self._click_session(vm, fx + fw - 60.0, fy + 8.0)

        t_slot = self._win_slot(vm, term_wid)
        tx = float(vm.stage_lists["WIN_X"][t_slot])
        ty = float(vm.stage_lists["WIN_Y"][t_slot])
        tw = float(vm.stage_lists["WIN_W"][t_slot])
        vm.timer_val = 3.05
        self._click_session(vm, tx + tw - 40.0, ty + 8.0)

        t_mid = 3.0 + ANIM_MIN_DUR * 0.4
        vm.timer_val = t_mid
        vm.broadcast("os:draw", targets_filter=("Session",))

        # Snapshot Term's animation fields before reversing Files
        term_t0 = self._wa_get(vm, term_wid, "WA_T0S")
        term_dur = self._wa_get(vm, term_wid, "WA_DURS")
        term_cw = self._wa_get(vm, term_wid, "WA_CWS")

        # Click Files's dock pill to reverse ONLY Files
        dk_tx = self._wa_get(vm, files_wid, "WA_TXS")
        dk_ty = self._wa_get(vm, files_wid, "WA_TYS")
        dk_tw = self._wa_get(vm, files_wid, "WA_TWS")
        dk_th = self._wa_get(vm, files_wid, "WA_THS")
        self._click_session(vm, dk_tx + dk_tw * 0.5, dk_ty + dk_th * 0.5)

        self.assertEqual(self._wa_get(vm, files_wid, "WA_KINDS", int), 5)
        self.assertGreaterEqual(self._wa_get(vm, files_wid, "WA_DURS"), ANIM_MIN_REV_DUR)
        self.assertLess(self._wa_get(vm, files_wid, "WA_DURS"), ANIM_UNMIN_DUR)

        # Term's animation metadata must be completely untouched
        self.assertEqual(self._wa_get(vm, term_wid, "WA_KINDS", int), 2)
        self.assertAlmostEqual(self._wa_get(vm, term_wid, "WA_T0S"), term_t0, places=5)
        self.assertAlmostEqual(self._wa_get(vm, term_wid, "WA_DURS"), term_dur, places=5)
        self.assertAlmostEqual(self._wa_get(vm, term_wid, "WA_CWS"), term_cw, places=5)

    def test_5_launcher_and_window_parallel_keep_an_busy(self) -> None:
        vm = _TurboWarpPenVM(self.raw_proj_dict)
        vm.boot()
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.timer_val = 2.0
        vm.broadcast("os:draw", targets_filter=("Session",))

        term_wid = int(vm.stage_lists["WIN_ID"][0])
        tx = float(vm.stage_lists["WIN_X"][0])
        ty = float(vm.stage_lists["WIN_Y"][0])
        tw = float(vm.stage_lists["WIN_W"][0])

        # Start Minimize on Term, then immediately open App Launcher
        vm.timer_val = 3.0
        self._click_session(vm, tx + tw - 60.0, ty + 8.0)
        self.assertEqual(self._wa_get(vm, term_wid, "WA_KINDS", int), 4)

        vm.timer_val = 3.05
        # Apps pill at bottom-left of dock (x=40, y=336)
        self._click_session(vm, 40.0, 336.0)
        self.assertEqual(int(vm.target_vars["Session"]["lnch_anim"]), 1)
        self.assertEqual(self._wa_get(vm, term_wid, "WA_KINDS", int), 4)

        # Both tick in parallel and keep an_busy == 1
        vm.timer_val = 3.15
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(int(vm.target_vars["Session"]["an_busy"]), 1)
        self.assertEqual(self._wa_get(vm, term_wid, "WA_KINDS", int), 4)
        self.assertGreater(float(vm.target_vars["Session"]["lnch_ch"]), 0.0)

        # Close App Launcher while Term is still minimizing -> Term is NOT snapped
        vm.timer_val = 3.20
        self._click_session(vm, 40.0, 336.0)
        self.assertEqual(int(vm.target_vars["Session"]["lnch_anim"]), 2)
        self.assertEqual(self._wa_get(vm, term_wid, "WA_KINDS", int), 4)

        # Wait for all to finish (finish-frame runs on first draw, then idle an_busy == 0 on next)
        vm.timer_val = 4.0
        vm.broadcast("os:draw", targets_filter=("Session",))
        vm.timer_val = 4.02
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(len(vm.target_lists["Session"]["WA_WIDS"]), 0)
        self.assertEqual(int(vm.target_vars["Session"]["lnch_anim"]), 0)
        self.assertEqual(int(vm.target_vars["Session"]["an_busy"]), 0)


if __name__ == "__main__":
    unittest.main()

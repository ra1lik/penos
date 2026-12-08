"""Unit tests for PenOS v0.6.1 Material 3 Expressive Motion curves, state machine & SB3 build."""
from __future__ import annotations

import os
import tempfile
import unittest

from build import build_penos
from penos.config import DESK_BAR_H, DESK_WIN_R, OS_VERSION, SCREEN_H, SCREEN_W
from penos.wm.motion import (
    ANIM_CLOSE_DUR,
    ANIM_DOCK_DUR,
    ANIM_EXP_DUR,
    ANIM_EXP_Y_HIDE,
    ANIM_EXP_Y_SHOW,
    ANIM_LNCH_CLOSE_DUR,
    ANIM_LNCH_HOV_DUR,
    ANIM_LNCH_MIN_H,
    ANIM_LNCH_OPEN_DUR,
    ANIM_MORPH_DUR,
    ANIM_OPEN_DUR,
    MotionSim,
    anim_progress,
    dock_tab_rect,
    ease_in_quad,
    ease_out_cubic,
    ease_spring,
)
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project


class MotionTests(unittest.TestCase):
    def test_realtime_progress_independent_of_fps(self) -> None:
        # 30 FPS vs 250 FPS at identical wall-clock elapsed time
        self.assertAlmostEqual(anim_progress(10.10, 10.0, 0.20), 0.5)
        self.assertEqual(anim_progress(9.5, 10.0, 0.20), 0.0)
        self.assertEqual(anim_progress(11.0, 10.0, 0.20), 1.0)

        sim30 = MotionSim()
        sim250 = MotionSim()
        sim30.open_window(1.0, 100, 40, 300, 200)
        sim250.open_window(1.0, 100, 40, 300, 200)

        # Advance sim30 in 1/30s steps and sim250 in 1/250s steps up to t=1.10s (exactly halfway)
        t = 1.0
        for _ in range(3):
            t += 1.0 / 30.0
            sim30.step(t)
        t_fast = 1.0
        for _ in range(25):
            t_fast += 1.0 / 250.0
            sim250.step(t_fast)

        self.assertAlmostEqual(sim30.wa_cw, sim250.wa_cw, places=4)
        self.assertAlmostEqual(sim30.wa_cy, sim250.wa_cy, places=4)

    def test_easing_curves_properties(self) -> None:
        self.assertAlmostEqual(ease_spring(0.0), 0.0)
        self.assertAlmostEqual(ease_spring(1.0), 1.0)
        peak = max(ease_spring(i / 100.0) for i in range(101))
        # Mild ~3-5% overshoot, not cartoony
        self.assertGreater(peak, 1.02)
        self.assertLess(peak, 1.06)

        self.assertAlmostEqual(ease_out_cubic(0.0), 0.0)
        self.assertAlmostEqual(ease_out_cubic(1.0), 1.0)
        self.assertGreater(ease_out_cubic(0.5), 0.5)

        self.assertAlmostEqual(ease_in_quad(0.0), 0.0)
        self.assertAlmostEqual(ease_in_quad(1.0), 1.0)
        self.assertLess(ease_in_quad(0.5), 0.5)

    def test_open_close_morph_and_interruptions(self) -> None:
        sim = MotionSim()
        # 1. Open Pop-in
        w1 = sim.open_window(0.0, 40, 30, 320, 210)
        self.assertEqual(sim.wa_kind, 1)
        self.assertTrue(sim.step(0.10))
        self.assertGreater(sim.wa_cw, 320 * 0.86)
        self.assertTrue(sim.step(ANIM_OPEN_DUR + 0.01))
        self.assertEqual(sim.wa_kind, 0)
        self.assertTrue(sim.full_dirty)
        sim.full_dirty = False
        # Idle -> 0 work
        self.assertFalse(sim.step(0.50))

        # 2. Maximize & mid-morph reversal (Restore before completion)
        sim.toggle_max(1.0, w1)
        self.assertEqual(sim.wa_kind, 2)
        self.assertTrue(sim.step(1.11))
        mid_w = sim.wa_cw
        mid_r = sim.wa_cr
        self.assertGreater(mid_w, 320.0)
        self.assertLess(mid_w, float(SCREEN_W))
        self.assertGreater(mid_r, 0.0)
        self.assertLess(mid_r, float(DESK_WIN_R))

        # Interrupt with Restore mid-flight
        sim.toggle_max(1.11, w1)
        self.assertAlmostEqual(sim.wa_sw, mid_w)
        self.assertAlmostEqual(sim.wa_sr, mid_r)
        self.assertTrue(sim.step(1.11 + ANIM_MORPH_DUR + 0.01))
        self.assertEqual(sim.wa_kind, 0)
        self.assertEqual(sim.wa_cr, float(DESK_WIN_R))

        # 3. Close during open pop-in -> Shrink-out finishes cleanly
        w2 = sim.open_window(2.0, 120, 50, 280, 180)
        sim.step(2.08)
        cur_w = sim.wa_cw
        sim.close_window(2.08, w2)
        self.assertEqual(sim.wa_kind, 0)
        self.assertEqual(sim.wc_active, 1)
        self.assertAlmostEqual(sim.wc_sw, cur_w)
        self.assertNotIn(w2, [w.wid for w in sim.wins])
        self.assertNotIn(w2, sim.dock_ids)
        sim.step(2.08 + ANIM_CLOSE_DUR * 0.5)
        self.assertLess(sim.wc_cw, cur_w)
        # Finish-frame cleanup (wait past both close 0.14s and dock slide 0.18s)
        self.assertTrue(sim.step(2.08 + ANIM_DOCK_DUR + 0.01))
        self.assertEqual(sim.wc_active, 0)
        self.assertFalse(sim.step(3.0))

    def test_focus_and_drag_cancel_wa_cleanly(self) -> None:
        sim = MotionSim()
        w1 = sim.open_window(0.0, 20, 20, 240, 160)
        sim.step(ANIM_OPEN_DUR + 0.01)
        w2 = sim.open_window(1.0, 80, 40, 260, 180)
        sim.step(1.08)
        self.assertEqual(sim.wa_kind, 2 - 1)  # 1
        # Focusing w1 mid-open cancels wa cleanly
        sim.focus_window(1.08, w1)
        self.assertEqual(sim.wa_kind, 0)
        self.assertEqual(sim.wa_snap, 0)
        self.assertTrue(sim.full_dirty)

        # Dragging during maximize morph cancels wa cleanly
        sim.toggle_max(2.0, w1)
        sim.step(2.05)
        self.assertEqual(sim.wa_kind, 2)
        sim.start_drag()
        self.assertEqual(sim.wa_kind, 0)
        self.assertEqual(sim.wa_snap, 0)
        self.assertTrue(sim.full_dirty)

    def test_dock_ids_stability_and_pill_slide(self) -> None:
        sim = MotionSim()
        w1 = sim.open_window(0.0, 20, 20, 200, 150)
        w2 = sim.open_window(0.5, 60, 40, 200, 150)
        w3 = sim.open_window(1.0, 100, 60, 200, 150)
        sim.step(1.5)
        self.assertEqual(sim.dock_ids, [w1, w2, w3])

        # Focusing w1 raises w1 in Z-order but keeps DOCK_IDS order stable
        sim.focus_window(2.0, w1)
        self.assertEqual(sim.dock_ids, [w1, w2, w3])
        self.assertEqual(sim.wins[-1].wid, w1)
        self.assertEqual(sim.dk_active, 1)

        r1 = dock_tab_rect(sim.dock_ids, w1)
        r3 = dock_tab_rect(sim.dock_ids, w3)
        assert r1 is not None and r3 is not None
        self.assertAlmostEqual(sim.dk_sx, r3[0])
        self.assertAlmostEqual(sim.dk_ex, r1[0])

        # Interrupt mid-slide to w2
        sim.step(2.0 + ANIM_DOCK_DUR * 0.5)
        mid_x = sim.dk_cx
        sim.focus_window(2.0 + ANIM_DOCK_DUR * 0.5, w2)
        self.assertAlmostEqual(sim.dk_sx, mid_x)
        sim.step(2.0 + ANIM_DOCK_DUR * 2)
        r2 = dock_tab_rect(sim.dock_ids, w2)
        assert r2 is not None
        self.assertAlmostEqual(sim.dk_cx, r2[0])
        self.assertEqual(sim.dk_active, 0)

    def test_launcher_hover_and_export_banner(self) -> None:
        sim = MotionSim()
        sim.open_launcher(0.0)
        self.assertEqual(sim.lnch_anim, 1)
        sim.step(ANIM_LNCH_OPEN_DUR * 0.5)
        self.assertGreater(sim.lnch_ch, float(ANIM_LNCH_MIN_H))
        # Interrupt open with close
        sim.close_launcher(ANIM_LNCH_OPEN_DUR * 0.5)
        self.assertEqual(sim.lnch_anim, 2)
        sim.step(ANIM_LNCH_OPEN_DUR * 0.5 + ANIM_LNCH_CLOSE_DUR + 0.01)
        self.assertEqual(sim.lnch_anim, 0)

        # Hover slide
        sim.open_launcher(1.0)
        sim.step(1.0 + ANIM_LNCH_OPEN_DUR + 0.01)
        sim.hover_launcher_item(1.3, 3)
        self.assertEqual(sim.lh_active, 1)
        sim.step(1.3 + ANIM_LNCH_HOV_DUR * 0.5)
        self.assertGreater(sim.lh_cy, sim.lnch_y + 26.0)
        sim.step(1.3 + ANIM_LNCH_HOV_DUR + 0.01)
        self.assertEqual(sim.lh_active, 0)
        self.assertAlmostEqual(sim.lh_cy, sim.lnch_y + 26.0 + 44.0)

        # Export banner slide in & out
        sim.set_export_active(2.0, 1)
        self.assertEqual(sim.exp_anim, 1)
        sim.step(2.0 + ANIM_EXP_DUR * 0.5)
        self.assertGreater(sim.exp_cy, float(ANIM_EXP_Y_HIDE))
        self.assertLess(sim.exp_cy, float(ANIM_EXP_Y_SHOW))
        sim.step(2.0 + ANIM_EXP_DUR + 0.01)
        self.assertEqual(sim.exp_cy, float(ANIM_EXP_Y_SHOW))
        self.assertEqual(sim.exp_anim, 0)

        sim.set_export_active(3.0, 0)
        self.assertEqual(sim.exp_anim, 2)
        sim.step(3.0 + ANIM_EXP_DUR + 0.01)
        self.assertEqual(sim.exp_cy, float(ANIM_EXP_Y_HIDE))
        self.assertEqual(sim.exp_anim, 0)

    def test_v061_sb3_build_budget_and_motion_blocks(self) -> None:
        self.assertEqual(OS_VERSION, "0.6.1")
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, report = build_penos(out_path, optimize=True)
            validate_project(proj_dict)

            # Budget ceiling (< 60% of Scratch 5 MB limit)
            self.assertLess(report.json_bytes, int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.60))

            # 0 new Stage variables added compared to v0.6.0
            stage_vars = {v[0] for v in proj_dict["targets"][0]["variables"].values()}
            self.assertNotIn("an_now", stage_vars)
            self.assertNotIn("wa_kind", stage_vars)

            sess = next(t for t in proj_dict["targets"] if t["name"] == "Session")
            sess_lists = {l[0] for l in sess["lists"].values()}
            self.assertIn("DOCK_IDS", sess_lists)

            sess_procs = {
                blk["mutation"]["proccode"]
                for blk in sess["blocks"].values()
                if blk.get("opcode") == "procedures_prototype"
            }
            for prefix in (
                "wm_ease_spring",
                "wm_ease_emph",
                "wm_anim_reset",
                "wm_cancel_wa",
                "wm_sync_dock_pill",
                "wm_draw_win_shell",
                "wm_anim_step",
                "wm_close_lnch_anim",
            ):
                self.assertTrue(any(p.startswith(prefix) for p in sess_procs), f"Missing {prefix}")

            # Real-time timer opcode used in Session
            has_timer = any(
                blk.get("opcode") == "sensing_timer" for blk in sess["blocks"].values()
            )
            self.assertTrue(has_timer, "Session must use sensing_timer for real-time motion")


if __name__ == "__main__":
    unittest.main()

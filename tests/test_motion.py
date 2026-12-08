"""Unit tests for PenOS v0.6.2 live-content M3 Expressive Motion curves, state machine & SB3 build."""
from __future__ import annotations

import os
import tempfile
import unittest

from build import build_penos
from penos.config import DESK_BORDER, DESK_BOTTOM_PAD, DESK_HDR_H, DESK_WIN_R, OS_VERSION, SCREEN_W
from penos.wm.motion import (
    ANIM_CLOSE_DUR,
    ANIM_DOCK_DUR,
    ANIM_DOCK_TOP,
    ANIM_EXP_CLOSE_DUR,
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
    dock_anchor_rect,
    dock_tab_rect,
    ease_in_cubic,
    ease_out_cubic,
    ease_out_quart,
    ease_spring,
)
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project


class MotionTests(unittest.TestCase):
    def test_realtime_progress_independent_of_fps(self) -> None:
        self.assertAlmostEqual(anim_progress(10.11, 10.0, 0.22), 0.5)
        self.assertEqual(anim_progress(9.5, 10.0, 0.22), 0.0)
        self.assertEqual(anim_progress(11.0, 10.0, 0.22), 1.0)

        sim30 = MotionSim()
        sim250 = MotionSim()
        sim30.open_window(1.0, 100, 40, 300, 200)
        sim250.open_window(1.0, 100, 40, 300, 200)

        t = 1.0
        for _ in range(3):
            t += 1.0 / 30.0
            sim30.step(t)
        t_fast = 1.0
        for _ in range(25):
            t_fast += 1.0 / 250.0
            sim250.step(t_fast)

        self.assertAlmostEqual(sim30.wa_cw, sim250.wa_cw, places=4)
        self.assertAlmostEqual(sim30.wa_ch, sim250.wa_ch, places=4)

    def test_easing_curves_monotonic_and_spring_dock_only(self) -> None:
        for fn in (ease_out_quart, ease_out_cubic, ease_in_cubic):
            self.assertAlmostEqual(fn(0.0), 0.0)
            self.assertAlmostEqual(fn(1.0), 1.0)
            vals = [fn(i / 100.0) for i in range(101)]
            self.assertEqual(min(vals), 0.0)
            self.assertEqual(max(vals), 1.0)
            for a, b in zip(vals, vals[1:]):
                self.assertLessEqual(a, b)

        self.assertAlmostEqual(ease_spring(0.0), 0.0)
        self.assertAlmostEqual(ease_spring(1.0), 1.0)
        peak = max(ease_spring(i / 100.0) for i in range(101))
        self.assertGreater(peak, 1.02)
        self.assertLess(peak, 1.06)

    def test_live_open_close_to_zero_and_deferred_free(self) -> None:
        sim = MotionSim()
        w1 = sim.open_window(0.0, 40, 30, 320, 210)
        ax, aw = dock_anchor_rect(sim.dock_ids, w1)
        self.assertEqual(sim.wa_kind, 1)
        self.assertEqual(sim.wa_sy, float(ANIM_DOCK_TOP))
        self.assertEqual(sim.wa_sh, 0.0)
        self.assertEqual(sim.wa_sx, ax)
        self.assertEqual(sim.wa_sw, aw)

        # Intermediate frame draws live content with intact logical cw/ch
        sim.step(0.11)
        self.assertGreater(len(sim.live_draws), 0)
        last = sim.live_draws[-1]
        self.assertEqual(last[0], w1)
        self.assertEqual(last[6], 320 - 2 * DESK_BORDER)
        self.assertEqual(last[7], 210 - DESK_HDR_H - DESK_BOTTOM_PAD)
        self.assertGreaterEqual(last[5], 0.0)

        sim.step(ANIM_OPEN_DUR + 0.01)
        self.assertEqual(sim.wa_kind, 0)
        self.assertFalse(sim.step(0.5))

        # Close shrinks to dock (vh -> 0) and keeps window/process alive & input blocked until t>=1
        sim.live_draws.clear()
        sim.close_window(1.0, w1)
        self.assertEqual(sim.wa_kind, 3)
        self.assertEqual(sim.wa_ty, float(ANIM_DOCK_TOP))
        self.assertEqual(sim.wa_th, 0.0)
        self.assertFalse(sim.can_receive_input(w1))
        self.assertIsNotNone(sim._find_win(w1))
        self.assertIn(w1, sim.dock_ids)

        sim.step(1.0 + ANIM_CLOSE_DUR * 0.4)
        self.assertGreater(len(sim.live_draws), 0)
        self.assertEqual(sim.live_draws[-1][6], 320 - 2 * DESK_BORDER)
        self.assertIsNotNone(sim._find_win(w1))

        # Near end (vh <= header), radius clamps cleanly without going negative, no crash
        sim.step(1.0 + ANIM_CLOSE_DUR * 0.96)
        self.assertGreaterEqual(sim.wa_cr, 0.0)

        # At t >= 1, deferred finalize deletes window & frees dock slot
        sim.step(1.0 + ANIM_CLOSE_DUR + 0.01)
        self.assertEqual(sim.wa_kind, 0)
        self.assertIsNone(sim._find_win(w1))
        self.assertNotIn(w1, sim.dock_ids)
        self.assertFalse(sim.step(2.0))

    def test_live_maximize_restore_and_mid_interrupt(self) -> None:
        sim = MotionSim()
        w1 = sim.open_window(0.0, 40, 30, 300, 200)
        sim.step(ANIM_OPEN_DUR + 0.01)
        sim.live_draws.clear()

        sim.toggle_max(1.0, w1)
        self.assertEqual(sim.wa_kind, 2)
        sim.step(1.11)
        win = sim._find_win(w1)
        assert win is not None
        # Real win.w/h updated live on intermediate frame & live content drawn
        self.assertGreater(win.w, 300.0)
        self.assertLess(win.w, float(SCREEN_W))
        self.assertGreater(len(sim.live_draws), 0)
        self.assertAlmostEqual(sim.live_draws[-1][6], win.cw)

        # Interrupt mid-Maximize with Restore -> preserves original rx..rh (40,30,300,200)
        mid_w = win.w
        sim.toggle_max(1.11, w1)
        self.assertAlmostEqual(sim.wa_sw, mid_w)
        self.assertEqual(sim.wa_tw, 300.0)
        self.assertEqual(sim.wa_th, 200.0)
        sim.step(1.11 + ANIM_MORPH_DUR + 0.01)
        self.assertEqual(sim.wa_kind, 0)
        self.assertEqual(win.w, 300.0)
        self.assertEqual(win.h, 200.0)

    def test_focus_and_drag_finish_closing_window_safely(self) -> None:
        sim = MotionSim()
        w1 = sim.open_window(0.0, 20, 20, 240, 160)
        sim.step(0.5)
        w2 = sim.open_window(0.6, 80, 40, 260, 180)
        sim.step(1.0)

        sim.close_window(1.2, w2)
        self.assertFalse(sim.can_receive_input(w2))
        self.assertTrue(sim.can_receive_input(w1))
        # Focusing w1 mid-close immediately finalizes close of w2
        sim.focus_window(1.25, w1)
        self.assertEqual(sim.wa_kind, 0)
        self.assertIsNone(sim._find_win(w2))
        self.assertEqual(sim.focus_id, w1)

        # Dragging during maximize snaps cleanly
        sim.toggle_max(2.0, w1)
        sim.step(2.05)
        sim.start_drag(2.05)
        self.assertEqual(sim.wa_kind, 0)
        self.assertEqual(sim._find_win(w1).w, float(SCREEN_W))

    def test_launcher_zero_px_export_and_dock_pill(self) -> None:
        sim = MotionSim()
        sim.open_launcher(0.0)
        self.assertEqual(sim.lnch_sh, float(ANIM_LNCH_MIN_H))
        self.assertEqual(sim.lnch_sh, 0.0)
        sim.step(ANIM_LNCH_OPEN_DUR * 0.5)
        self.assertGreater(sim.lnch_ch, 0.0)
        sim.close_launcher(ANIM_LNCH_OPEN_DUR * 0.5)
        sim.step(ANIM_LNCH_OPEN_DUR * 0.5 + ANIM_LNCH_CLOSE_DUR + 0.01)
        self.assertEqual(sim.lnch_ch, 0.0)
        self.assertEqual(sim.lnch_anim, 0)

        sim.open_launcher(1.0)
        sim.step(1.0 + ANIM_LNCH_OPEN_DUR + 0.01)
        sim.hover_launcher_item(1.3, 3)
        sim.step(1.3 + ANIM_LNCH_HOV_DUR + 0.01)
        self.assertEqual(sim.lh_active, 0)
        self.assertAlmostEqual(sim.lh_cy, sim.lnch_y + 26.0 + 44.0)

        sim.set_export_active(2.0, 1)
        sim.step(2.0 + ANIM_EXP_DUR + 0.01)
        self.assertEqual(sim.exp_cy, float(ANIM_EXP_Y_SHOW))
        sim.set_export_active(3.0, 0)
        sim.step(3.0 + ANIM_EXP_CLOSE_DUR + 0.01)
        self.assertEqual(sim.exp_cy, float(ANIM_EXP_Y_HIDE))

        w1 = sim.open_window(4.0, 20, 20, 200, 150)
        sim.step(4.5)
        w2 = sim.open_window(4.6, 60, 40, 200, 150)
        sim.step(5.0)
        sim.focus_window(5.1, w1)
        sim.step(5.1 + ANIM_DOCK_DUR + 0.01)
        r1 = dock_tab_rect(sim.dock_ids, w1)
        assert r1 is not None and w2 != w1
        self.assertAlmostEqual(sim.dk_cx, r1[0])

    def test_v062_sb3_build_live_procs_and_clip_safety(self) -> None:
        self.assertEqual(OS_VERSION, "0.6.2")
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, report = build_penos(out_path, optimize=True)
            validate_project(proj_dict)

            self.assertLess(report.json_bytes, int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.61))

            stage_vars = {v[0] for v in proj_dict["targets"][0]["variables"].values()}
            self.assertNotIn("an_now", stage_vars)
            self.assertNotIn("wa_kind", stage_vars)

            sess = next(t for t in proj_dict["targets"] if t["name"] == "Session")
            sess_vars = {v[0] for v in sess["variables"].values()}
            self.assertNotIn("wc_active", sess_vars)

            sess_procs = {
                blk["mutation"]["proccode"]
                for blk in sess["blocks"].values()
                if blk.get("opcode") == "procedures_prototype"
            }
            for prefix in (
                "wm_draw_win_live",
                "wm_finish_wa",
                "wm_finalize_close",
                "wm_dock_anchor",
                "wm_anim_step",
            ):
                self.assertTrue(any(p.startswith(prefix) for p in sess_procs), f"Missing {prefix}")
            self.assertFalse(any(p.startswith("wm_draw_win_shell") for p in sess_procs))

            has_timer = any(
                blk.get("opcode") == "sensing_timer" for blk in sess["blocks"].values()
            )
            self.assertTrue(has_timer)

            # Built-in renderers must never call clip_reset or clip_set (would break parent clip_push)
            for tname in ("Shell", "Files", "Editor"):
                tgt = next(t for t in proj_dict["targets"] if t["name"] == tname)
                txt = str(tgt["blocks"])
                self.assertNotIn("gfx_clip_reset", txt)
                self.assertNotIn("gfx_clip_set", txt)


if __name__ == "__main__":
    unittest.main()

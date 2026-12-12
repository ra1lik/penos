"""Unit tests for PenOS v0.6.4 Z-order painter, Occlusion Culling, idle/drag skipping, motion & SB3 build."""
from __future__ import annotations

import os
import tempfile
import unittest

from build import build_penos
import penos.config as cfg
from penos.config import (
    DESK_BORDER,
    DESK_BOTTOM_PAD,
    DESK_HDR_H,
    DL_ICON,
    ICON_CUBE,
    ICON_EDIT,
    ICON_FILE,
    ICON_FILES,
    ICON_PAINT,
    ICON_PS,
    ICON_TERM,
    ICON_UP,
    ICON_VECTOR,
    OS_VERSION,
    SB_HIT_W,
    SB_PAD_R,
    SB_R,
    SB_W,
    SCREEN_W,
)
from penos.wm.motion import (
    ANIM_CLOSE_DROP_Y,
    ANIM_CLOSE_DUR,
    ANIM_DOCK_DUR,
    ANIM_DOCK_PILL_H,
    ANIM_DOCK_PILL_Y,
    ANIM_DOCK_TOP,
    ANIM_EXP_CLOSE_DUR,
    ANIM_EXP_DUR,
    ANIM_EXP_Y_HIDE,
    ANIM_EXP_Y_SHOW,
    ANIM_LNCH_CLOSE_DUR,
    ANIM_LNCH_HOV_DUR,
    ANIM_LNCH_MIN_H,
    ANIM_LNCH_OPEN_DUR,
    ANIM_MIN_DUR,
    ANIM_MIN_REV_DUR,
    ANIM_MORPH_DUR,
    ANIM_OPEN_DUR,
    ANIM_UNMIN_DUR,
    MotionSim,
    anim_progress,
    dock_anchor_rect,
    dock_tab_rect,
    ease_in_cubic,
    ease_out_cubic,
    ease_out_quad,
    ease_out_quart,
    has_overlap_above,
    is_window_occluded,
)
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project


class MotionTests(unittest.TestCase):
    def test_realtime_progress_independent_of_fps(self) -> None:
        self.assertAlmostEqual(anim_progress(10.10, 10.0, 0.20), 0.5)
        self.assertEqual(anim_progress(9.5, 10.0, 0.20), 0.0)
        self.assertEqual(anim_progress(11.0, 10.0, 0.20), 1.0)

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

        wa30 = sim30.get_wa(1)
        wa250 = sim250.get_wa(1)
        assert wa30 is not None and wa250 is not None
        self.assertAlmostEqual(wa30.cw, wa250.cw, places=4)
        self.assertAlmostEqual(wa30.ch, wa250.ch, places=4)

    def test_easing_curves_monotonic_and_nonlinear(self) -> None:
        for fn in (ease_out_quart, ease_out_cubic, ease_out_quad, ease_in_cubic):
            self.assertAlmostEqual(fn(0.0), 0.0)
            self.assertAlmostEqual(fn(1.0), 1.0)
            self.assertGreater(abs(fn(0.5) - 0.5), 0.1)
            vals = [fn(i / 100.0) for i in range(101)]
            self.assertEqual(min(vals), 0.0)
            self.assertEqual(max(vals), 1.0)
            for a, b in zip(vals, vals[1:]):
                self.assertLessEqual(a, b)

    def test_open_and_close_from_to_own_center_and_deferred_free(self) -> None:
        sim = MotionSim()
        w1 = sim.open_window(0.0, 40, 30, 320, 210)
        wa1 = sim.get_wa(w1)
        assert wa1 is not None
        self.assertEqual(wa1.kind, 1)
        self.assertEqual(wa1.dur, ANIM_OPEN_DUR)
        self.assertEqual(wa1.sx, 40 + 160.0)
        self.assertEqual(wa1.sy, 30 + 105.0)
        self.assertEqual(wa1.sw, 0.0)
        self.assertEqual(wa1.sh, 0.0)

        # Intermediate frame draws live content with intact logical cw/ch
        sim.step(ANIM_OPEN_DUR * 0.5)
        self.assertGreater(len(sim.live_draws), 0)
        last = sim.live_draws[-1]
        self.assertEqual(last[0], w1)
        self.assertEqual(last[6], 320 - 2 * DESK_BORDER)
        self.assertEqual(last[7], 210 - DESK_HDR_H - DESK_BOTTOM_PAD)
        self.assertGreaterEqual(last[5], 0.0)

        sim.step(ANIM_OPEN_DUR + 0.01)
        self.assertIsNone(sim.get_wa(w1))
        self.assertFalse(sim.step(0.5))

        # Close shrinks to OWN center (sx+sw/2, sy+sh/2, 0x0), NOT dock, and keeps proc alive until t>=1
        sim.live_draws.clear()
        sim.close_window(1.0, w1)
        wa1 = sim.get_wa(w1)
        assert wa1 is not None
        self.assertEqual(wa1.kind, 3)
        self.assertEqual(wa1.dur, ANIM_CLOSE_DUR)
        self.assertEqual(wa1.tx, 40 + 160.0)
        self.assertEqual(wa1.ty, 30 + 105.0 + ANIM_CLOSE_DROP_Y)
        self.assertEqual(wa1.tw, 0.0)
        self.assertEqual(wa1.th, 0.0)
        self.assertFalse(sim.can_receive_input(w1))
        self.assertIsNotNone(sim._find_win(w1))
        self.assertIn(w1, sim.dock_ids)

        sim.step(1.0 + ANIM_CLOSE_DUR * 0.25)
        self.assertGreater(len(sim.live_draws), 0)
        self.assertEqual(sim.live_draws[-1][6], 320 - 2 * DESK_BORDER)
        self.assertIsNotNone(sim._find_win(w1))

        # Near end, radius clamps cleanly without going negative
        sim.step(1.0 + ANIM_CLOSE_DUR * 0.96)
        wa1 = sim.get_wa(w1)
        assert wa1 is not None
        self.assertGreaterEqual(wa1.cr, 0.0)

        # At t >= 1, deferred finalize deletes window & frees dock slot
        sim.step(1.0 + ANIM_CLOSE_DUR + 0.01)
        self.assertIsNone(sim.get_wa(w1))
        self.assertIsNone(sim._find_win(w1))
        self.assertNotIn(w1, sim.dock_ids)
        self.assertFalse(sim.step(2.0))

    def test_minimize_unminimize_keeps_process_alive_and_interrupts_cleanly(self) -> None:
        sim = MotionSim()
        w1 = sim.open_window(0.0, 20, 20, 240, 160)
        sim.step(0.5)
        w2 = sim.open_window(0.6, 80, 40, 280, 190)
        sim.step(1.0)
        self.assertEqual(sim.focus_id, w2)

        # Minimize w2 -> folds to dock tab, keeps w2 in wins & dock_ids, shifts focus to w1
        ax2, aw2 = dock_anchor_rect(sim.dock_ids, w2)
        sim.minimize_window(1.2, w2)
        wa2 = sim.get_wa(w2)
        assert wa2 is not None
        self.assertEqual(wa2.kind, 4)
        self.assertEqual(wa2.dur, ANIM_MIN_DUR)
        self.assertEqual(wa2.tx, ax2)
        self.assertEqual(wa2.ty, float(ANIM_DOCK_PILL_Y))
        self.assertEqual(wa2.tw, aw2)
        self.assertEqual(wa2.th, float(ANIM_DOCK_PILL_H))
        self.assertTrue(sim._find_win(w2).minimized)
        self.assertFalse(sim.can_receive_input(w2))
        self.assertTrue(sim.can_receive_input(w1))
        self.assertEqual(sim.focus_id, w1)
        self.assertIn(w2, sim.dock_ids)

        # Interrupt mid-Minimize with dock tab click -> Unminimize from current rect back to (80, 40, 280, 190)
        sim.step(1.2 + ANIM_MIN_DUR * 0.5)
        mid_h = wa2.ch
        mid_a = wa2.alpha
        self.assertGreater(mid_h, 0.0)
        self.assertLess(mid_h, 190.0)
        sim.click_dock_tab(1.2 + ANIM_MIN_DUR * 0.5, w2)
        wa2 = sim.get_wa(w2)
        assert wa2 is not None
        self.assertEqual(wa2.kind, 5)
        self.assertGreaterEqual(wa2.dur, ANIM_MIN_REV_DUR)
        self.assertLess(wa2.dur, ANIM_UNMIN_DUR)
        self.assertAlmostEqual(wa2.sh, mid_h)
        self.assertAlmostEqual(wa2.alpha, mid_a)
        self.assertEqual(wa2.tx, 80.0)
        self.assertEqual(wa2.ty, 40.0)
        self.assertEqual(wa2.tw, 280.0)
        self.assertEqual(wa2.th, 190.0)
        self.assertFalse(sim._find_win(w2).minimized)
        self.assertEqual(sim.focus_id, w2)

        sim.step(1.2 + ANIM_MIN_DUR * 0.5 + ANIM_UNMIN_DUR + 0.01)
        self.assertIsNone(sim.get_wa(w2))
        self.assertTrue(sim.can_receive_input(w2))

        # Clicking active dock tab minimizes w2; clicking again unminimizes from dock
        sim.click_dock_tab(2.0, w2)
        self.assertEqual(sim.get_wa(w2).kind, 4)
        sim.step(2.0 + ANIM_MIN_DUR + 0.01)
        self.assertIsNone(sim.get_wa(w2))
        self.assertTrue(sim._find_win(w2).minimized)
        self.assertEqual(sim.focus_id, w1)

        sim.click_dock_tab(3.0, w2)
        wa2 = sim.get_wa(w2)
        assert wa2 is not None
        self.assertEqual(wa2.kind, 5)
        self.assertEqual(wa2.sy, float(ANIM_DOCK_PILL_Y))
        self.assertEqual(wa2.sh, float(ANIM_DOCK_PILL_H))
        sim.step(3.0 + ANIM_UNMIN_DUR + 0.01)
        self.assertIsNone(sim.get_wa(w2))
        self.assertEqual(sim.focus_id, w2)

    def test_live_maximize_restore_and_mid_interrupt(self) -> None:
        sim = MotionSim()
        w1 = sim.open_window(0.0, 40, 30, 300, 200)
        sim.step(ANIM_OPEN_DUR + 0.01)
        sim.live_draws.clear()

        sim.toggle_max(1.0, w1)
        self.assertEqual(sim.get_wa(w1).kind, 2)
        sim.step(1.11)
        win = sim._find_win(w1)
        assert win is not None
        self.assertGreater(win.w, 300.0)
        self.assertLess(win.w, float(SCREEN_W))
        self.assertGreater(len(sim.live_draws), 0)
        self.assertAlmostEqual(sim.live_draws[-1][6], win.cw)

        # Interrupt mid-Maximize with Restore -> preserves original rx..rh (40,30,300,200)
        mid_w = win.w
        sim.toggle_max(1.11, w1)
        wa1 = sim.get_wa(w1)
        assert wa1 is not None
        self.assertAlmostEqual(wa1.sw, mid_w)
        self.assertEqual(wa1.tw, 300.0)
        self.assertEqual(wa1.th, 200.0)
        sim.step(1.11 + ANIM_MORPH_DUR + 0.01)
        self.assertIsNone(sim.get_wa(w1))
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
        sim.focus_window(1.25, w1)
        # Parallel: focusing w1 keeps w2 closing cleanly until t >= 1
        self.assertEqual(sim.get_wa(w2).kind, 3)
        self.assertEqual(sim.focus_id, w1)
        sim.step(1.2 + ANIM_CLOSE_DUR + 0.01)
        self.assertIsNone(sim._find_win(w2))
        self.assertIsNone(sim.get_wa(w2))

        sim.toggle_max(2.0, w1)
        sim.step(2.05)
        sim.start_drag(2.05)
        self.assertIsNone(sim.get_wa(w1))
        self.assertEqual(sim._find_win(w1).w, float(SCREEN_W))

    def test_all_animations_nonlinear_and_no_end_jump(self) -> None:
        # 1. Open, Close, Minimize, Unminimize, Morph midpoint must differ from linear 0.5
        sim = MotionSim()
        w1 = sim.open_window(0.0, 100, 50, 300, 200)
        sim.step(ANIM_OPEN_DUR * 0.5)
        self.assertGreater(sim.get_wa(w1).cw, 150.0)  # easeOutQuart > 0.5
        sim.step(ANIM_OPEN_DUR * 0.99)
        near_w = sim.get_wa(w1).cw
        sim.step(ANIM_OPEN_DUR + 0.001)
        self.assertLess(abs(300.0 - near_w), 15.0)

        sim.minimize_window(1.0, w1)
        sim.step(1.0 + ANIM_MIN_DUR * 0.5)
        self.assertLess(sim.get_wa(w1).ch, 100.0)  # easeOutCubic: fast initial progress (1 - 0.875 = 0.125)
        sim.step(1.0 + ANIM_MIN_DUR + 0.01)

        sim.unminimize_window(2.0, w1)
        sim.step(2.0 + ANIM_UNMIN_DUR * 0.5)
        self.assertGreater(sim.get_wa(w1).ch, 100.0)  # easeOutCubic: 0.875
        sim.step(2.0 + ANIM_UNMIN_DUR + 0.01)

        self.assertAlmostEqual(ANIM_CLOSE_DUR, 0.255, places=3)
        sim.close_window(3.0, w1)
        sim.step(3.0 + ANIM_CLOSE_DUR * 0.25)
        self.assertGreater((300.0 - sim.get_wa(w1).cw) / 300.0, 0.55)  # easeOutCubic at t=0.25 -> ~0.578
        sim.step(3.0 + ANIM_CLOSE_DUR * 0.5)
        self.assertLess(sim.get_wa(w1).cw, 50.0)  # easeOutCubic at t=0.5 -> ~37.5
        sim.step(3.0 + ANIM_CLOSE_DUR + 0.01)

        # 2. Launcher open/close/hover + Export banner + Dock pill (no overshoot outside [90, 502])
        sim.open_launcher(4.0)
        self.assertEqual(sim.lnch_sh, float(ANIM_LNCH_MIN_H))
        sim.step(4.0 + ANIM_LNCH_OPEN_DUR * 0.5)
        self.assertGreater(sim.lnch_ch, sim.lnch_h * 0.5)  # easeOutCubic
        sim.close_launcher(4.0 + ANIM_LNCH_OPEN_DUR * 0.5)
        sim.step(4.0 + ANIM_LNCH_OPEN_DUR * 0.5 + ANIM_LNCH_CLOSE_DUR + 0.01)
        self.assertEqual(sim.lnch_ch, 0.0)
        self.assertEqual(sim.lnch_anim, 0)

        sim.open_launcher(5.0)
        sim.step(5.0 + ANIM_LNCH_OPEN_DUR + 0.01)
        sim.hover_launcher_item(5.3, 3)
        sim.step(5.3 + ANIM_LNCH_HOV_DUR * 0.5)
        self.assertGreater(sim.lh_cy, sim.lnch_y + 26.0 + 22.0)  # easeOutCubic > linear mid
        sim.step(5.3 + ANIM_LNCH_HOV_DUR + 0.01)
        self.assertAlmostEqual(sim.lh_cy, sim.lnch_y + 26.0 + 44.0)

        sim.set_export_active(6.0, 1)
        sim.step(6.0 + ANIM_EXP_DUR * 0.5)
        mid_exp = (ANIM_EXP_Y_HIDE + ANIM_EXP_Y_SHOW) * 0.5
        self.assertGreater(sim.exp_cy, mid_exp)  # easeOutCubic
        sim.step(6.0 + ANIM_EXP_DUR + 0.01)
        self.assertEqual(sim.exp_cy, float(ANIM_EXP_Y_SHOW))
        sim.set_export_active(7.0, 0)
        sim.step(7.0 + ANIM_EXP_CLOSE_DUR + 0.01)
        self.assertEqual(sim.exp_cy, float(ANIM_EXP_Y_HIDE))

        wa = sim.open_window(8.0, 20, 20, 200, 150)
        sim.step(8.5)
        wb = sim.open_window(8.6, 60, 40, 200, 150)
        sim.step(9.0)
        sim.focus_window(9.1, wa)
        ra = dock_tab_rect(sim.dock_ids, wa)
        rb = dock_tab_rect(sim.dock_ids, wb)
        assert ra is not None and rb is not None
        for k in range(1, 20):
            sim.step(9.1 + ANIM_DOCK_DUR * (k / 20.0))
            self.assertGreaterEqual(sim.dk_cx, 90.0)
            self.assertLessEqual(sim.dk_cx + sim.dk_cw, 502.0)
        sim.step(9.1 + ANIM_DOCK_DUR + 0.01)
        self.assertAlmostEqual(sim.dk_cx, ra[0])

    def test_idle_and_stationary_drag_resize_zero_redraws_and_lightweight_hover(self) -> None:
        sim = MotionSim()
        w1 = sim.open_window(0.0, 40, 30, 260, 180)
        sim.render_frame(0.5)
        # Idle after animation completes -> 0 redraws
        self.assertEqual(sim.render_frame(0.6), [])
        self.assertEqual(sim.render_frame(0.7), [])

        # Drag with dx=0, dy=0 -> 0 redraws; moving -> full Z-pass; clamped -> 0 redraws
        sim.start_drag(1.0)
        self.assertEqual(sim.render_frame(1.01), [])
        sim.drag_move(0.0, 0.0)
        self.assertEqual(sim.render_frame(1.02), [])
        sim.drag_move(12.0, -5.0)
        self.assertEqual(sim.render_frame(1.03), ["wallpaper", f"win:{w1}", "dock"])
        sim.drag_move(0.0, 0.0)
        self.assertEqual(sim.render_frame(1.04), [])
        sim.drag_move(-1000.0, -1000.0)  # hits (0, 0) clamp
        self.assertEqual(sim.render_frame(1.05), ["wallpaper", f"win:{w1}", "dock"])
        sim.drag_move(-10.0, -10.0)  # still clamped at (0, 0) -> 0 redraws
        self.assertEqual(sim.render_frame(1.06), [])
        sim.end_drag()
        self.assertEqual(sim.render_frame(1.07), [])

        # Resize with dw=0, dh=0 -> 0 redraws; resizing -> full Z-pass
        sim.start_resize(1.1)
        self.assertEqual(sim.render_frame(1.11), [])
        sim.resize_move(0.0, 0.0)
        self.assertEqual(sim.render_frame(1.12), [])
        sim.resize_move(20.0, 15.0)
        self.assertEqual(sim.render_frame(1.13), ["wallpaper", f"win:{w1}", "dock"])
        sim.end_resize()
        self.assertEqual(sim.render_frame(1.14), [])

        # Lightweight hover & FPS updates without full scene redraw
        sim.hover_dirty = 2
        self.assertEqual(sim.render_frame(1.2), [f"btns:{w1}"])
        sim.hover_dirty = 1
        self.assertEqual(sim.render_frame(1.21), ["dock"])
        sim.fps_dirty = True
        self.assertEqual(sim.render_frame(1.22), ["fps"])
        self.assertEqual(sim.render_frame(1.23), [])

    def test_occlusion_culling_and_z_order_painter_and_partial_overlap(self) -> None:
        sim = MotionSim()
        w1 = sim.open_window(0.0, 60, 40, 200, 140)
        sim.render_frame(0.5)
        w2 = sim.open_window(0.6, 50, 30, 240, 170)  # completely covers w1
        sim.render_frame(1.2)

        # w1 is occluded by w2 -> skipped in full Z-pass and in DIRTY_PARTIAL
        self.assertTrue(is_window_occluded(sim.wins, 0))
        sim.full_dirty = True
        self.assertEqual(sim.render_frame(1.3), ["wallpaper", f"win:{w2}", "dock"])
        sim.mark_partial(w1)
        self.assertEqual(sim.render_frame(1.31), [])

        # Minimize w2 -> w2 no longer occludes w1 during/after minimize
        sim.minimize_window(1.4, w2)
        cmds_min = sim.render_frame(1.4 + ANIM_MIN_DUR * 0.5)
        self.assertEqual(cmds_min, ["wallpaper", f"win:{w1}", "dock", f"win_live:{w2}"])
        sim.render_frame(1.4 + ANIM_MIN_DUR + 0.02)
        self.assertFalse(is_window_occluded(sim.wins, 0))

        # Partially overlapping window w3 above w1 -> both drawn in Z-order
        w3 = sim.open_window(2.0, 180, 90, 220, 150)
        sim.render_frame(2.5)
        self.assertFalse(is_window_occluded(sim.wins, 0))
        self.assertTrue(has_overlap_above(sim.wins, 0))

        # Unoverlapped top window DIRTY_PARTIAL -> fast partial redraw only
        sim.mark_partial(w3)
        self.assertEqual(sim.render_frame(2.6), [f"partial:{w3}"])

        # Overlapped lower window DIRTY_PARTIAL -> escalates to clean Z-pass
        sim.mark_partial(w1)
        self.assertEqual(sim.render_frame(2.7), ["wallpaper", f"win:{w1}", f"win:{w3}", "dock"])

        # Open launcher + export banner -> overlays render on top in strict Z-order, and overlap triggers Z-pass
        sim.open_launcher(3.0)
        sim.set_export_active(3.0, 1)
        cmds_ov = sim.render_frame(3.0 + ANIM_LNCH_OPEN_DUR * 0.5)
        self.assertEqual(
            cmds_ov,
            ["wallpaper", f"win:{w1}", f"win:{w3}", "dock", "launcher", "export"],
        )
        sim.render_frame(3.5)

        # w4 positioned under export banner (140, 6, 360, 24): cy=2+24=26 < 30 -> DIRTY_PARTIAL escalates to Z-pass
        w4 = sim.open_window(4.0, 200, 2, 180, 140)
        sim.render_frame(4.5)
        sim.mark_partial(w4)
        self.assertEqual(
            sim.render_frame(4.6),
            ["wallpaper", f"win:{w1}", f"win:{w3}", f"win:{w4}", "dock", "launcher", "export"],
        )

    def test_v064_sb3_build_pure_z_order_and_no_sc(self) -> None:
        self.assertEqual(OS_VERSION, "0.9.8")
        self.assertEqual(DL_ICON, 20)
        self.assertGreaterEqual(SB_W, 2 * SB_R)
        self.assertGreaterEqual(SB_PAD_R, 3)
        for retired in ("DL_SC_RESET", "DL_SC_STOP", "DL_DAMAGE_REPLAY", "DL_SC_MARK_FPS", "DL_SC_PATCH_FPS", "DESK_DMG_PAD"):
            self.assertFalse(hasattr(cfg, retired), f"Retired config constant still present: {retired}")

        # Reference scrollbar drag & track-click math (standard & inverted Terminal)
        def sb_thumb(vis: int, total: int, sb_y: int, sb_h: int, scroll: int, inverted: bool) -> tuple[int, int, int]:
            max_scr = max(0, total - vis)
            th = max(14, min(sb_h, (vis * sb_h) // total))
            span = sb_h - th
            pos = (max_scr - scroll) if inverted else scroll
            ty = sb_y + int((pos / max_scr) * span)
            return th, ty, span

        def sb_drag(ms_y: int, off: int, sb_y: int, span: int, max_scr: int, inverted: bool) -> int:
            frac = max(0.0, min(1.0, (ms_y - off - sb_y) / span))
            return max(0, min(max_scr, round(((1.0 - frac) if inverted else frac) * max_scr)))

        # Editor / Files (scroll=0 top -> max_scr bottom)
        th, ty, span = sb_thumb(vis=10, total=50, sb_y=28, sb_h=200, scroll=0, inverted=False)
        self.assertEqual(ty, 28)
        off = 8  # grab 8px inside thumb without jumping
        self.assertEqual(sb_drag(ty + off, off, 28, span, 40, False), 0)
        self.assertEqual(sb_drag(28 + span + off, off, 28, span, 40, False), 40)
        mid_scr = sb_drag(28 + span // 2 + off, off, 28, span, 40, False)
        self.assertTrue(18 <= mid_scr <= 22)

        # Terminal (inverted: scroll=0 bottom, max_scr top)
        th_t, ty_t, span_t = sb_thumb(vis=12, total=60, sb_y=28, sb_h=200, scroll=0, inverted=True)
        self.assertEqual(ty_t, 28 + span_t)
        self.assertEqual(sb_drag(28 + off, off, 28, span_t, 48, True), 48)
        self.assertEqual(sb_drag(28 + span_t + off, off, 28, span_t, 48, True), 0)

        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, report = build_penos(out_path, optimize=True)
            validate_project(proj_dict)

            self.assertLess(report.json_bytes, int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.80))

            stage_lists = {l[0] for l in proj_dict["targets"][0]["lists"].values()}
            self.assertIn("WIN_MIN", stage_lists)

            sess = next(t for t in proj_dict["targets"] if t["name"] == "Session")
            sess_vars = {v[0] for v in sess["variables"].values()}
            for removed_var in ("drag_start_snap", "wa_snap", "an_dock_dmg", "drag_top_dirty", "wm_rmax_w"):
                self.assertNotIn(removed_var, sess_vars)
            sess_procs = {
                blk["mutation"]["proccode"]
                for blk in sess["blocks"].values()
                if blk.get("opcode") == "procedures_prototype"
            }
            for prefix in (
                "wm_icon_for",
                "wm_draw_win_live",
                "wm_minimize_slot",
                "wm_unminimize_slot",
                "wm_focus_top_vis",
                "wm_finish_wa_at",
                "wm_finish_wa_wid",
                "wm_finalize_close",
                "wm_anim_step",
                "wm_is_occluded",
                "wm_has_overlap",
                "wm_draw_full_scene",
            ):
                self.assertTrue(any(p.startswith(prefix) for p in sess_procs), f"Missing {prefix}")
            self.assertFalse(any(p.startswith("wm_ease_spring") for p in sess_procs))

            gfx = next(t for t in proj_dict["targets"] if t["name"] == "Gfx")
            gfx_lists = {l[0] for l in gfx["lists"].values()}
            for sc_list in ("SC_OP", "SC_X", "SC_Y", "SC_W", "SC_H", "SC_P1", "SC_P2", "SC_STR"):
                self.assertNotIn(sc_list, gfx_lists)
            gfx_vars = {v[0] for v in gfx["variables"].values()}
            for removed_var in ("cl_in_dmg", "cl_dmg_x0", "gfx_rec_sc", "sc_fps_idx"):
                self.assertNotIn(removed_var, gfx_vars)
            gfx_procs = {
                blk["mutation"]["proccode"]
                for blk in gfx["blocks"].values()
                if blk.get("opcode") == "procedures_prototype"
            }
            self.assertTrue(any(p.startswith("gfx_draw_icon") for p in gfx_procs))
            self.assertTrue(any(p.startswith("gfx_clip_push") for p in gfx_procs))
            self.assertTrue(any(p.startswith("gfx_clip_pop") for p in gfx_procs))
            self.assertFalse(any(p.startswith("gfx_record_sc") for p in gfx_procs))
            self.assertFalse(any(p.startswith("gfx_dispatch_sc") for p in gfx_procs))
            gfx_ops = {blk.get("opcode") for blk in gfx["blocks"].values()}
            self.assertIn("operator_mathop", gfx_ops)

            # Interactive scrollbar state in Shell
            sh_tgt = next(t for t in proj_dict["targets"] if t["name"] == "Shell")
            tvars = {v[0] for v in sh_tgt["variables"].values()}
            self.assertIn("sh_sb_drag", tvars, "Shell missing sh_sb_drag")
            self.assertIn("sh_sb_hover", tvars, "Shell missing sh_sb_hover")

            # Verify icon constants are distinct 1..9
            icons = {ICON_TERM, ICON_FILES, ICON_EDIT, ICON_CUBE, ICON_PAINT, ICON_VECTOR, ICON_PS, ICON_UP, ICON_FILE}
            self.assertEqual(icons, set(range(1, 10)))
            self.assertGreater(SB_HIT_W, SB_W)

    def test_v093_reversible_animations_no_jump_and_proportional_dur(self) -> None:
        sim = MotionSim()
        w1 = sim.open_window(0.0, 20, 20, 220, 150)
        sim.step(0.5)
        w2 = sim.open_window(0.6, 60, 40, 300, 200)
        sim.step(1.2)

        # 1. Re-click dock pill at t ~ 0.4 during Minimize -> smooth reversal to Unminimize without jumping to dock
        sim.click_dock_tab(2.0, w2)
        wa2 = sim.get_wa(w2)
        assert wa2 is not None
        self.assertEqual(wa2.kind, 4)
        t_min_mid = 2.0 + ANIM_MIN_DUR * 0.4
        sim.step(t_min_mid)
        cur_x, cur_y, cur_w, cur_h, cur_r = wa2.cx, wa2.cy, wa2.cw, wa2.ch, wa2.cr
        cur_a = wa2.alpha
        self.assertGreater(cur_a, 0.0)
        self.assertLess(cur_a, 1.0)
        sim.click_dock_tab(t_min_mid, w2)
        wa2 = sim.get_wa(w2)
        assert wa2 is not None
        self.assertEqual(wa2.kind, 5)
        self.assertAlmostEqual(wa2.sx, cur_x)
        self.assertAlmostEqual(wa2.sy, cur_y)
        self.assertAlmostEqual(wa2.sw, cur_w)
        self.assertAlmostEqual(wa2.sh, cur_h)
        self.assertAlmostEqual(wa2.sr, cur_r)
        self.assertAlmostEqual(wa2.alpha, cur_a)
        self.assertAlmostEqual(wa2.alpha_s, cur_a)
        self.assertGreaterEqual(wa2.dur, ANIM_MIN_REV_DUR)
        self.assertLess(wa2.dur, ANIM_UNMIN_DUR)
        sim.step(t_min_mid + 0.01)
        self.assertGreater(wa2.cw, cur_w)
        self.assertLess(wa2.alpha, cur_a)
        sim.step(t_min_mid + wa2.dur + 0.01)
        self.assertIsNone(sim.get_wa(w2))

        # 2. Re-click dock pill at t ~ 0.4 during Unminimize -> smooth reversal back to Minimize without jumping to full
        sim.click_dock_tab(3.0, w2)
        sim.step(3.0 + ANIM_MIN_DUR + 0.01)
        sim.click_dock_tab(4.0, w2)
        wa2 = sim.get_wa(w2)
        assert wa2 is not None
        self.assertEqual(wa2.kind, 5)
        t_unm_mid = 4.0 + ANIM_UNMIN_DUR * 0.4
        sim.step(t_unm_mid)
        u_x, u_y, u_w, u_h, u_r = wa2.cx, wa2.cy, wa2.cw, wa2.ch, wa2.cr
        u_a = wa2.alpha
        self.assertGreater(u_a, 0.0)
        self.assertLess(u_a, 1.0)
        sim.click_dock_tab(t_unm_mid, w2)
        wa2 = sim.get_wa(w2)
        assert wa2 is not None
        self.assertEqual(wa2.kind, 4)
        self.assertAlmostEqual(wa2.sx, u_x)
        self.assertAlmostEqual(wa2.sy, u_y)
        self.assertAlmostEqual(wa2.sw, u_w)
        self.assertAlmostEqual(wa2.sh, u_h)
        self.assertAlmostEqual(wa2.sr, u_r)
        self.assertAlmostEqual(wa2.alpha, u_a)
        self.assertAlmostEqual(wa2.alpha_s, u_a)
        self.assertGreaterEqual(wa2.dur, ANIM_MIN_REV_DUR)
        self.assertLess(wa2.dur, ANIM_MIN_DUR)
        sim.step(t_unm_mid + 0.01)
        self.assertLess(wa2.cw, u_w)
        self.assertGreater(wa2.alpha, u_a)
        sim.step(t_unm_mid + wa2.dur + 0.01)
        self.assertIsNone(sim.get_wa(w2))
        self.assertTrue(sim._find_win(w2).minimized)

        # 3. Clicking another dock pill mid-animation focuses other window WITHOUT snapping previous wa
        sim.click_dock_tab(5.0, w2)
        sim.step(5.0 + ANIM_UNMIN_DUR * 0.3)
        sim.click_dock_tab(5.0 + ANIM_UNMIN_DUR * 0.3, w1)
        self.assertEqual(sim.get_wa(w2).kind, 5)
        self.assertEqual(sim.focus_id, w1)
        self.assertFalse(sim._find_win(w2).minimized)
        sim.step(5.0 + ANIM_UNMIN_DUR + 0.01)
        self.assertIsNone(sim.get_wa(w2))

        # 4. Maximize <-> Restore & App Launcher reversible with proportional duration
        sim.toggle_max(6.0, w1)
        sim.step(6.0 + ANIM_MORPH_DUR * 0.3)
        self.assertEqual(sim.get_wa(w1).kind, 2)
        sim.toggle_max(6.0 + ANIM_MORPH_DUR * 0.3, w1)
        wa1 = sim.get_wa(w1)
        assert wa1 is not None
        self.assertEqual(wa1.kind, 2)
        self.assertLess(wa1.dur, ANIM_MORPH_DUR)
        sim.step(6.0 + ANIM_MORPH_DUR * 0.3 + wa1.dur + 0.01)
        self.assertEqual(sim._find_win(w1).w, 220.0)

        sim.open_launcher(7.0)
        sim.step(7.0 + ANIM_LNCH_OPEN_DUR * 0.3)
        mid_lh = sim.lnch_ch
        sim.close_launcher(7.0 + ANIM_LNCH_OPEN_DUR * 0.3)
        self.assertAlmostEqual(sim.lnch_sh, mid_lh)
        self.assertLess(sim.lnch_dur, ANIM_LNCH_CLOSE_DUR)
        sim.step(7.0 + ANIM_LNCH_OPEN_DUR * 0.3 + sim.lnch_dur * 0.4)
        mid_lh2 = sim.lnch_ch
        sim.open_launcher(7.0 + ANIM_LNCH_OPEN_DUR * 0.3 + sim.lnch_dur * 0.4)
        self.assertAlmostEqual(sim.lnch_sh, mid_lh2)
        self.assertLess(sim.lnch_dur, ANIM_LNCH_OPEN_DUR)


if __name__ == "__main__":
    unittest.main()

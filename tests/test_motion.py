"""Unit tests for PenOS v0.6.3 Minimize/Unminimize, Close-to-center, non-linear motion audit, damage_replay & SB3 build."""
from __future__ import annotations

import math
import os
import tempfile
import unittest

from build import build_penos
from penos.assets.font_data import FONT_UNIT_H, GLYPHS
from penos.config import (
    DESK_BORDER,
    DESK_BOTTOM_PAD,
    DESK_HDR_H,
    DESK_WIN_R,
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
    ANIM_MIN_DUR,
    ANIM_MORPH_DUR,
    ANIM_OPEN_DUR,
    ANIM_UNMIN_DUR,
    MotionSim,
    anim_progress,
    dock_anchor_rect,
    dock_tab_rect,
    ease_in_cubic,
    ease_out_cubic,
    ease_out_quart,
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

        self.assertAlmostEqual(sim30.wa_cw, sim250.wa_cw, places=4)
        self.assertAlmostEqual(sim30.wa_ch, sim250.wa_ch, places=4)

    def test_easing_curves_monotonic_and_nonlinear(self) -> None:
        for fn in (ease_out_quart, ease_out_cubic, ease_in_cubic):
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
        self.assertEqual(sim.wa_kind, 1)
        self.assertEqual(sim.wa_dur, ANIM_OPEN_DUR)
        self.assertEqual(sim.wa_sx, 40 + 160.0)
        self.assertEqual(sim.wa_sy, 30 + 105.0)
        self.assertEqual(sim.wa_sw, 0.0)
        self.assertEqual(sim.wa_sh, 0.0)

        # Intermediate frame draws live content with intact logical cw/ch
        sim.step(ANIM_OPEN_DUR * 0.5)
        self.assertGreater(len(sim.live_draws), 0)
        last = sim.live_draws[-1]
        self.assertEqual(last[0], w1)
        self.assertEqual(last[6], 320 - 2 * DESK_BORDER)
        self.assertEqual(last[7], 210 - DESK_HDR_H - DESK_BOTTOM_PAD)
        self.assertGreaterEqual(last[5], 0.0)

        sim.step(ANIM_OPEN_DUR + 0.01)
        self.assertEqual(sim.wa_kind, 0)
        self.assertFalse(sim.step(0.5))

        # Close shrinks to OWN center (sx+sw/2, sy+sh/2, 0x0), NOT dock, and keeps proc alive until t>=1
        sim.live_draws.clear()
        sim.close_window(1.0, w1)
        self.assertEqual(sim.wa_kind, 3)
        self.assertEqual(sim.wa_dur, ANIM_CLOSE_DUR)
        self.assertEqual(sim.wa_tx, 40 + 160.0)
        self.assertEqual(sim.wa_ty, 30 + 105.0)
        self.assertEqual(sim.wa_tw, 0.0)
        self.assertEqual(sim.wa_th, 0.0)
        self.assertFalse(sim.can_receive_input(w1))
        self.assertIsNotNone(sim._find_win(w1))
        self.assertIn(w1, sim.dock_ids)

        sim.step(1.0 + ANIM_CLOSE_DUR * 0.5)
        self.assertGreater(len(sim.live_draws), 0)
        self.assertEqual(sim.live_draws[-1][6], 320 - 2 * DESK_BORDER)
        self.assertIsNotNone(sim._find_win(w1))

        # Near end, radius clamps cleanly without going negative
        sim.step(1.0 + ANIM_CLOSE_DUR * 0.96)
        self.assertGreaterEqual(sim.wa_cr, 0.0)

        # At t >= 1, deferred finalize deletes window & frees dock slot
        sim.step(1.0 + ANIM_CLOSE_DUR + 0.01)
        self.assertEqual(sim.wa_kind, 0)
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
        self.assertEqual(sim.wa_kind, 4)
        self.assertEqual(sim.wa_dur, ANIM_MIN_DUR)
        self.assertEqual(sim.wa_tx, ax2)
        self.assertEqual(sim.wa_ty, float(ANIM_DOCK_TOP))
        self.assertEqual(sim.wa_tw, aw2)
        self.assertEqual(sim.wa_th, 0.0)
        self.assertTrue(sim._find_win(w2).minimized)
        self.assertFalse(sim.can_receive_input(w2))
        self.assertTrue(sim.can_receive_input(w1))
        self.assertEqual(sim.focus_id, w1)
        self.assertIn(w2, sim.dock_ids)

        # Interrupt mid-Minimize with dock tab click -> Unminimize from current rect back to (80, 40, 280, 190)
        sim.step(1.2 + ANIM_MIN_DUR * 0.5)
        mid_h = sim.wa_ch
        self.assertGreater(mid_h, 0.0)
        self.assertLess(mid_h, 190.0)
        sim.click_dock_tab(1.2 + ANIM_MIN_DUR * 0.5, w2)
        self.assertEqual(sim.wa_kind, 5)
        self.assertEqual(sim.wa_dur, ANIM_UNMIN_DUR)
        self.assertAlmostEqual(sim.wa_sh, mid_h)
        self.assertEqual(sim.wa_tx, 80.0)
        self.assertEqual(sim.wa_ty, 40.0)
        self.assertEqual(sim.wa_tw, 280.0)
        self.assertEqual(sim.wa_th, 190.0)
        self.assertFalse(sim._find_win(w2).minimized)
        self.assertEqual(sim.focus_id, w2)

        sim.step(1.2 + ANIM_MIN_DUR * 0.5 + ANIM_UNMIN_DUR + 0.01)
        self.assertEqual(sim.wa_kind, 0)
        self.assertTrue(sim.can_receive_input(w2))

        # Clicking active dock tab minimizes w2; clicking again unminimizes from dock
        sim.click_dock_tab(2.0, w2)
        self.assertEqual(sim.wa_kind, 4)
        sim.step(2.0 + ANIM_MIN_DUR + 0.01)
        self.assertEqual(sim.wa_kind, 0)
        self.assertTrue(sim._find_win(w2).minimized)
        self.assertEqual(sim.focus_id, w1)

        sim.click_dock_tab(3.0, w2)
        self.assertEqual(sim.wa_kind, 5)
        self.assertEqual(sim.wa_sy, float(ANIM_DOCK_TOP))
        self.assertEqual(sim.wa_sh, 0.0)
        sim.step(3.0 + ANIM_UNMIN_DUR + 0.01)
        self.assertEqual(sim.wa_kind, 0)
        self.assertEqual(sim.focus_id, w2)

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
        sim.focus_window(1.25, w1)
        self.assertEqual(sim.wa_kind, 0)
        self.assertIsNone(sim._find_win(w2))
        self.assertEqual(sim.focus_id, w1)

        sim.toggle_max(2.0, w1)
        sim.step(2.05)
        sim.start_drag(2.05)
        self.assertEqual(sim.wa_kind, 0)
        self.assertEqual(sim._find_win(w1).w, float(SCREEN_W))

    def test_all_animations_nonlinear_and_no_end_jump(self) -> None:
        # 1. Open, Close, Minimize, Unminimize, Morph midpoint must differ from linear 0.5
        sim = MotionSim()
        w1 = sim.open_window(0.0, 100, 50, 300, 200)
        sim.step(ANIM_OPEN_DUR * 0.5)
        self.assertGreater(sim.wa_cw, 150.0)  # easeOutQuart > 0.5
        sim.step(ANIM_OPEN_DUR * 0.99)
        near_w = sim.wa_cw
        sim.step(ANIM_OPEN_DUR + 0.001)
        self.assertLess(abs(300.0 - near_w), 15.0)

        sim.minimize_window(1.0, w1)
        sim.step(1.0 + ANIM_MIN_DUR * 0.5)
        self.assertGreater(sim.wa_ch, 100.0)  # easeInCubic: starts slow (1 - 0.125 = 0.875)
        sim.step(1.0 + ANIM_MIN_DUR + 0.01)

        sim.unminimize_window(2.0, w1)
        sim.step(2.0 + ANIM_UNMIN_DUR * 0.5)
        self.assertGreater(sim.wa_ch, 100.0)  # easeOutQuart: 0.9375
        sim.step(2.0 + ANIM_UNMIN_DUR + 0.01)

        sim.close_window(3.0, w1)
        sim.step(3.0 + ANIM_CLOSE_DUR * 0.5)
        self.assertGreater(sim.wa_cw, 150.0)  # easeInCubic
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

    def test_damage_replay_pixel_integrity_across_slow_drag_steps(self) -> None:
        """Simulate 1..5px drag steps over rounded headers, buttons & text: 0 erased text & 0 gaps."""
        w, h, s = 100, 80, 4

        def render_scene(clip_rect: tuple[int, int, int, int], in_dmg: bool, buf: list[int]) -> None:
            cx0, cy0, cx1, cy1 = clip_rect

            def draw_capsule(x0: float, y0: float, x1: float, y1: float, diam: float, col: int) -> None:
                r = max(1.0, diam) * 0.5
                dx, dy = x1 - x0, y1 - y0
                l2 = dx * dx + dy * dy
                r2 = r * r
                for py in range(
                    max(0, int(math.floor((min(y0, y1) - r) * s))),
                    min(h * s, int(math.ceil((max(y0, y1) + r) * s)) + 1),
                ):
                    y = (py + 0.5) / s
                    for px in range(
                        max(0, int(math.floor((min(x0, x1) - r) * s))),
                        min(w * s, int(math.ceil((max(x0, x1) + r) * s)) + 1),
                    ):
                        x = (px + 0.5) / s
                        t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / l2))
                        if (x - (x0 + t * dx)) ** 2 + (y - (y0 + t * dy)) ** 2 <= r2:
                            buf[py * w * s + px] = col

            def fill_rect(x: float, y: float, rw: float, rh: float, col: int) -> None:
                rx0, ry0, rx1, ry1 = max(cx0, x), max(cy0, y), min(cx1, x + rw), min(cy1, y + rh)
                if rx1 <= rx0 or ry1 <= ry0:
                    return
                if in_dmg and (rx1 - rx0 < 1 or ry1 - ry0 < 1):
                    return
                for py in range(max(0, int(round(ry0 * s))), min(h * s, int(round(ry1 * s)))):
                    row = py * w * s
                    for px in range(max(0, int(round(rx0 * s))), min(w * s, int(round(rx1 * s)))):
                        buf[row + px] = col

            def fill_rrect(x: float, y: float, rw: float, rh: float, r: float, col: int) -> None:
                if x + rw <= cx0 or x >= cx1 or y + rh <= cy0 or y >= cy1:
                    return
                rr = min(r, rw * 0.5, rh * 0.5)
                if x >= cx0 and x + rw <= cx1 and y >= cy0 and y + rh <= cy1:
                    draw_capsule(x + rr, y + rr, x + rw - rr, y + rr, rr * 2, col)
                    if rh > rr * 2 + 0.25:
                        draw_capsule(x + rr, y + rh - rr, x + rw - rr, y + rh - rr, rr * 2, col)
                        if rh > rr * 2 + 0.5:
                            fill_rect(x, y + rr, rw, rh - rr * 2, col)
                    return
                if rh > rr * 2:
                    fill_rect(x, y + rr, rw, rh - rr * 2, col)
                alx, aty, arx, aby = cx0 + 0.5, cy0 + 0.5, cx1 - 0.5, cy1 - 0.5
                for cap in (0, 1):
                    cy = max(aty, y + 0.5) if cap == 0 else max(aty, y + rh - rr)
                    cend = min(aby, y + rr) if cap == 0 else min(aby, y + rh - 0.5)
                    while cy <= cend:
                        cdy = (y + rr) - cy if cap == 0 else cy - (y + rh - rr)
                        pin = rr - math.sqrt(max(0.0, rr * rr - cdy * cdy))
                        clx, crx = max(alx, x + pin + 0.5), min(arx, x + rw - pin - 0.5)
                        if clx <= crx:
                            draw_capsule(clx, cy, crx, cy, 1.0, col)
                        if cy < cend:
                            cy = min(cend, cy + 0.85)
                        else:
                            break

            def clip_line(x0: float, y0: float, x1: float, y1: float, r: float, col: int) -> None:
                if in_dmg:
                    lcx0, lcy0, lcx1, lcy1 = (
                        max(0.0, cx0 - 0.5),
                        max(0.0, cy0 - 0.5),
                        min(float(w), cx1 + 0.5),
                        min(float(h), cy1 + 0.5),
                    )
                else:
                    lcx0, lcy0, lcx1, lcy1 = cx0 + r, cy0 + r, cx1 - r, cy1 - r
                if lcx0 > lcx1 or lcy0 > lcy1:
                    return
                dx, dy = x1 - x0, y1 - y0
                if dx == 0 and dy == 0:
                    if lcx0 <= x0 <= lcx1 and lcy0 <= y0 <= lcy1:
                        draw_capsule(x0, y0, x0, y0, r * 2, col)
                    return
                t0, t1 = 0.0, 1.0
                for p, q in ((-dx, x0 - lcx0), (dx, lcx1 - x0), (-dy, y0 - lcy0), (dy, lcy1 - y0)):
                    if p == 0:
                        if q < 0:
                            return
                    else:
                        t = q / p
                        if p < 0:
                            if t > t1:
                                return
                            if t > t0:
                                t0 = t
                        else:
                            if t < t0:
                                return
                            if t < t1:
                                t1 = t
                if t0 <= t1:
                    draw_capsule(x0 + t0 * dx, y0 + t0 * dy, x0 + t1 * dx, y0 + t1 * dy, r * 2, col)

            def draw_text(txt: str, x: float, y: float, size: float, col: int) -> None:
                sc = size / FONT_UNIT_H
                pw = max(1.0, size * 0.115)
                r = pw * 0.5
                if y + 14 * sc + r < cy0 or y - r > cy1:
                    return
                gx = x
                for ch in txt:
                    _, polys = GLYPHS[ch]
                    for poly in polys:
                        for i in range(len(poly)):
                            px, py = gx + poly[i][0] * sc, y + poly[i][1] * sc
                            if i == 0:
                                if len(poly) == 1:
                                    clip_line(px, py, px, py, r, col)
                            else:
                                clip_line(gx + poly[i - 1][0] * sc, y + poly[i - 1][1] * sc, px, py, r, col)
                    gx += 8 * sc

            fill_rect(0, 0, w, h, 1)
            fill_rrect(4, 4, w - 8, h - 8, 8, 2)
            fill_rrect(4, 4, w - 8, 24, 8, 3)
            fill_rect(4, 20, w - 8, 8, 3)
            draw_text("Editor", 24, 11, 10, 9)
            fill_rect(6, 28, w - 12, 24, 3)
            fill_rrect(10, 32, 42, 16, 8, 4)
            draw_text("Save", 16, 35, 10, 9)
            fill_rrect(10, 56, 80, 16, 6, 5)
            draw_text("hello.py", 16, 59, 11, 9)

        ref = [0] * (w * s * h * s)
        render_scene((0, 0, w, h), False, ref)
        for step in (1, 2, 3, 5):
            # Downward drag
            cur = [99] * (w * s * h * s)
            for old_y in range(0, h, step):
                new_y = min(h, old_y + step)
                render_scene((0, max(0, old_y - 8), w, min(h, new_y + 8)), True, cur)
            self.assertEqual(sum(1 for a, b in zip(ref, cur) if a == 9 and b != 9), 0)
            self.assertEqual(sum(1 for b in cur if b == 99), 0)

            # Upward drag
            cur_up = [99] * (w * s * h * s)
            for old_y in range(h, 0, -step):
                new_y = max(0, old_y - step)
                render_scene((0, max(0, new_y - 8), w, min(h, old_y + 8)), True, cur_up)
            self.assertEqual(sum(1 for a, b in zip(ref, cur_up) if a == 9 and b != 9), 0)
            self.assertEqual(sum(1 for b in cur_up if b == 99), 0)

            # Rightward drag
            cur_rt = [99] * (w * s * h * s)
            for old_x in range(0, w, step):
                new_x = min(w, old_x + step)
                render_scene((max(0, old_x - 8), 0, min(w, new_x + 8), h), True, cur_rt)
            self.assertEqual(sum(1 for a, b in zip(ref, cur_rt) if a == 9 and b != 9), 0)
            self.assertEqual(sum(1 for b in cur_rt if b == 99), 0)

    def test_v0631_sb3_build_scrollbars_and_vector_icons(self) -> None:
        self.assertEqual(OS_VERSION, "0.6.31")
        self.assertEqual(DL_ICON, 20)
        self.assertGreaterEqual(SB_W, 2 * SB_R)
        self.assertGreaterEqual(SB_PAD_R, 3)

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

            self.assertLess(report.json_bytes, int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.65))

            stage_lists = {l[0] for l in proj_dict["targets"][0]["lists"].values()}
            self.assertIn("WIN_MIN", stage_lists)

            sess = next(t for t in proj_dict["targets"] if t["name"] == "Session")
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
                "wm_finish_wa",
                "wm_finalize_close",
                "wm_anim_step",
            ):
                self.assertTrue(any(p.startswith(prefix) for p in sess_procs), f"Missing {prefix}")
            self.assertFalse(any(p.startswith("wm_ease_spring") for p in sess_procs))

            gfx = next(t for t in proj_dict["targets"] if t["name"] == "Gfx")
            gfx_procs = {
                blk["mutation"]["proccode"]
                for blk in gfx["blocks"].values()
                if blk.get("opcode") == "procedures_prototype"
            }
            self.assertTrue(any(p.startswith("gfx_draw_icon") for p in gfx_procs))
            gfx_ops = {blk.get("opcode") for blk in gfx["blocks"].values()}
            self.assertIn("operator_mathop", gfx_ops)

            # Interactive scrollbar state in Files, Editor, Shell
            for tname, vprefix in (("Files", "fm_sb_"), ("Editor", "ed_sb_"), ("Shell", "sh_sb_")):
                tgt = next(t for t in proj_dict["targets"] if t["name"] == tname)
                tvars = {v[0] for v in tgt["variables"].values()}
                self.assertIn(f"{vprefix}drag", tvars, f"{tname} missing {vprefix}drag")
                self.assertIn(f"{vprefix}hover", tvars, f"{tname} missing {vprefix}hover")

            # Verify icon constants are distinct 1..9
            icons = {ICON_TERM, ICON_FILES, ICON_EDIT, ICON_CUBE, ICON_PAINT, ICON_VECTOR, ICON_PS, ICON_UP, ICON_FILE}
            self.assertEqual(icons, set(range(1, 10)))
            self.assertGreater(SB_HIT_W, SB_W)


if __name__ == "__main__":
    unittest.main()

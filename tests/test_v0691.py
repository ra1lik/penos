"""Real Scratch-block tests for PenOS v0.6.91: gapless stroke_rect, window buttons, 11 balanced icons, and App Launcher."""
from __future__ import annotations

import os
import tempfile
import unittest

from build import build_penos
from penos.config import (
    DL_CLIP_POP,
    DL_CLIP_PUSH,
    DL_ICON,
    DL_STROKE_RECT,
    ICON_CUBE,
    ICON_EDIT,
    ICON_FILE,
    ICON_FILES,
    ICON_GEAR,
    ICON_PAINT,
    ICON_PLUS,
    ICON_PS,
    ICON_TERM,
    ICON_UP,
    ICON_VECTOR,
    OS_VERSION,
)
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project
from tests.test_v0671 import _TurboWarpPenVM, _clear_dl, _push_dl, _strokes_envelope


def _norm_seg(seg: tuple[float, float, float, float, float], ndigits: int = 3) -> tuple[tuple[float, float], tuple[float, float], float]:
    x0, y0, x1, y1, ps = seg
    p0 = (round(x0, ndigits), round(y0, ndigits))
    p1 = (round(x1, ndigits), round(y1, ndigits))
    if p1 < p0:
        p0, p1 = p1, p0
    return p0, p1, round(ps, ndigits)


def _geom_set(strokes: list[tuple[float, float, float, float, float]], ndigits: int = 3) -> set[tuple[tuple[float, float], tuple[float, float], float]]:
    endpoints: set[tuple[float, float]] = set()
    segs: list[tuple[float, float, float, float, float]] = []
    for s in strokes:
        if abs(s[0] - s[2]) > 1e-6 or abs(s[1] - s[3]) > 1e-6:
            endpoints.add((round(s[0], ndigits), round(s[1], ndigits)))
            endpoints.add((round(s[2], ndigits), round(s[3], ndigits)))
            segs.append(s)
    out = {_norm_seg(s, ndigits) for s in segs}
    for s in strokes:
        if abs(s[0] - s[2]) <= 1e-6 and abs(s[1] - s[3]) <= 1e-6:
            pt = (round(s[0], ndigits), round(s[1], ndigits))
            if pt not in endpoints:
                out.add(_norm_seg(s, ndigits))
    return out


def _mirror_x_seg(seg: tuple[float, float, float, float, float], cx: float) -> tuple[float, float, float, float, float]:
    x0, y0, x1, y1, ps = seg
    return (2 * cx - x0, y0, 2 * cx - x1, y1, ps)


def _mirror_y_seg(seg: tuple[float, float, float, float, float], cy: float) -> tuple[float, float, float, float, float]:
    x0, y0, x1, y1, ps = seg
    return (x0, 2 * cy - y0, x1, 2 * cy - y1, ps)


def _rot90_seg(seg: tuple[float, float, float, float, float], cx: float, cy: float) -> tuple[float, float, float, float, float]:
    x0, y0, x1, y1, ps = seg
    return (cx - (y0 - cy), cy + (x0 - cx), cx - (y1 - cy), cy + (x1 - cx), ps)


def _point_sym_seg(seg: tuple[float, float, float, float, float], cx: float, cy: float) -> tuple[float, float, float, float, float]:
    x0, y0, x1, y1, ps = seg
    return (2 * cx - x0, 2 * cy - y0, 2 * cx - x1, 2 * cy - y1, ps)


class V0691VisualTests(unittest.TestCase):
    def test_build_budget_and_version(self) -> None:
        self.assertEqual(OS_VERSION, "0.6.91")
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, report = build_penos(out_path, optimize=True)
            validate_project(proj_dict)
            self.assertLessEqual(report.json_bytes, int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.74))

    def test_stroke_rect_gapless_and_window_buttons(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _TurboWarpPenVM(proj_dict)
            vm.boot()
            vm.broadcast("os:init_core", targets_filter=("Gfx",))

            # 1. Verify stroke_rect emits a continuous 4-edge closed loop with zero corner gaps
            for bx, by, bw, bh, thick in (
                (100, 80, 8, 8, 1.3),
                (120, 80, 6, 6, 1.2),
                (140, 80, 24, 16, 1.5),
                (10, 10, 20, 20, 2.0),
            ):
                _clear_dl(vm)
                _push_dl(vm, DL_STROKE_RECT, bx, by, bw, bh, thick, 0xFFFFFF)
                vm.strokes.clear()
                vm.raw_pen_sizes.clear()
                vm.broadcast("gfx:flush", targets_filter=("Gfx",))
                for raw_ps in vm.raw_pen_sizes:
                    self.assertNotIn(raw_ps, (1.0, 3.0))

                min_x, min_y, max_x, max_y = _strokes_envelope(vm.strokes)
                self.assertAlmostEqual(min_x, bx, delta=1e-3)
                self.assertAlmostEqual(min_y, by, delta=1e-3)
                self.assertAlmostEqual(max_x, bx + bw, delta=1e-3)
                self.assertAlmostEqual(max_y, by + bh, delta=1e-3)
                self.assertAlmostEqual(min_x - bx, (bx + bw) - max_x, delta=1e-3)
                self.assertAlmostEqual(min_y - by, (by + bh) - max_y, delta=1e-3)

                edges = [s for s in vm.strokes if abs(s[0] - s[2]) > 1e-6 or abs(s[1] - s[3]) > 1e-6]
                self.assertEqual(len(edges), 4, f"Expected 4 continuous edges for {bw}x{bh}")
                for i in range(4):
                    x_end, y_end = edges[i][2], edges[i][3]
                    x_next, y_next = edges[(i + 1) % 4][0], edges[(i + 1) % 4][1]
                    self.assertAlmostEqual(x_end, x_next, delta=1e-4)
                    self.assertAlmostEqual(y_end, y_next, delta=1e-4)

            # Clipped stroke_rect also avoids raw 1/3 and stays inside clip
            _clear_dl(vm)
            _push_dl(vm, DL_CLIP_PUSH, 100, 80, 12, 12)
            _push_dl(vm, DL_STROKE_RECT, 100, 80, 20, 20, 1.3, 0xFFFFFF)
            _push_dl(vm, DL_CLIP_POP)
            vm.strokes.clear()
            vm.raw_pen_sizes.clear()
            vm.broadcast("gfx:flush", targets_filter=("Gfx",))
            for raw_ps in vm.raw_pen_sizes:
                self.assertNotIn(raw_ps, (1.0, 3.0))
            cmin_x, cmin_y, cmax_x, cmax_y = _strokes_envelope(vm.strokes)
            self.assertGreaterEqual(cmin_x, 100 - 1e-3)
            self.assertGreaterEqual(cmin_y, 80 - 1e-3)
            self.assertLessEqual(cmax_x, 112 + 1e-3)
            self.assertLessEqual(cmax_y, 92 + 1e-3)

            # 2. Boot desktop and verify window titlebar buttons (normal & maximized)
            vm.run_shell("pkg install desktop")
            vm.run_shell("startx desktop")
            wx = float(vm.stage_lists["WIN_X"][0])
            wy = float(vm.stage_lists["WIN_Y"][0])
            ww = float(vm.stage_lists["WIN_W"][0])

            _, btn_args, btn_body = vm.procs["Session"]["wm_draw_win_btns %s"]
            slot_param = btn_args[0][1]

            for max_flag in (0, 1):
                vm.stage_lists["WIN_MAX"][0] = max_flag
                _clear_dl(vm)
                vm._exec_chain("Session", btn_body, {slot_param: 1})
                vm.strokes.clear()
                vm.raw_pen_sizes.clear()
                vm.broadcast("gfx:flush", targets_filter=("Gfx",))
                for raw_ps in vm.raw_pen_sizes:
                    self.assertNotIn(raw_ps, (1.0, 3.0))

                # Check icon strokes (thickness <= 2.0) centered inside each 18x16 pill:
                # Minimize center: (wx + ww - 59, wy + 12)
                # Maximize/Restore center: (wx + ww - 37, wy + 12)
                # Close center: (wx + ww - 15, wy + 12)
                pill_centers = [
                    (wx + ww - 59, wy + 12, "min"),
                    (wx + ww - 37, wy + 12, "max" if max_flag == 0 else "restore"),
                    (wx + ww - 15, wy + 12, "close"),
                ]
                for cx, cy, label in pill_centers:
                    glyph_strokes = [
                        s
                        for s in vm.strokes
                        if s[4] <= 2.0
                        and abs((s[0] + s[2]) * 0.5 - cx) <= 6.0
                        and abs((s[1] + s[3]) * 0.5 - cy) <= 6.0
                    ]
                    self.assertGreater(len(glyph_strokes), 0, f"No glyph strokes for {label}")
                    gmin_x, gmin_y, gmax_x, gmax_y = _strokes_envelope(glyph_strokes)
                    self.assertAlmostEqual((gmin_x + gmax_x) * 0.5, cx, delta=0.15, msg=f"{label} X center")
                    self.assertAlmostEqual((gmin_y + gmax_y) * 0.5, cy, delta=0.15, msg=f"{label} Y center")

    def test_icons_pen_safe_bbox_and_symmetry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _TurboWarpPenVM(proj_dict)
            vm.boot()
            vm.broadcast("os:init_core", targets_filter=("Gfx",))

            all_icons = (
                ICON_TERM,
                ICON_FILES,
                ICON_EDIT,
                ICON_CUBE,
                ICON_PAINT,
                ICON_VECTOR,
                ICON_PS,
                ICON_UP,
                ICON_FILE,
                ICON_GEAR,
                ICON_PLUS,
            )
            for sz in (10, 12, 14):
                for icon_id in all_icons:
                    ix, iy = 80.0, 60.0
                    _clear_dl(vm)
                    _push_dl(vm, DL_ICON, ix, iy, sz, 0, icon_id, 0xFFFFFF)
                    vm.strokes.clear()
                    vm.raw_pen_sizes.clear()
                    vm.broadcast("gfx:flush", targets_filter=("Gfx",))
                    self.assertGreater(len(vm.strokes), 0, f"icon {icon_id} size {sz} emitted no strokes")
                    for raw_ps in vm.raw_pen_sizes:
                        self.assertNotIn(raw_ps, (1.0, 3.0), f"icon {icon_id} size {sz} unsafe pen {raw_ps}")

                    min_x, min_y, max_x, max_y = _strokes_envelope(vm.strokes)
                    self.assertGreaterEqual(min_x, ix - 1e-3, f"icon {icon_id} size {sz} left bleed")
                    self.assertLessEqual(max_x, ix + sz + 1e-3, f"icon {icon_id} size {sz} right bleed")
                    self.assertGreaterEqual(min_y, iy - 1e-3, f"icon {icon_id} size {sz} top bleed")
                    self.assertLessEqual(max_y, iy + sz + 1e-3, f"icon {icon_id} size {sz} bottom bleed")

                    cx, cy = ix + sz * 0.5, iy + sz * 0.5
                    actual = _geom_set(vm.strokes)
                    if icon_id in (ICON_GEAR, ICON_PLUS):
                        mx = _geom_set([_mirror_x_seg(s, cx) for s in vm.strokes])
                        my = _geom_set([_mirror_y_seg(s, cy) for s in vm.strokes])
                        r90 = _geom_set([_rot90_seg(s, cx, cy) for s in vm.strokes])
                        self.assertEqual(actual, mx, f"icon {icon_id} size {sz} X asymmetry")
                        self.assertEqual(actual, my, f"icon {icon_id} size {sz} Y asymmetry")
                        self.assertEqual(actual, r90, f"icon {icon_id} size {sz} 90deg asymmetry")
                    elif icon_id in (ICON_CUBE, ICON_PAINT, ICON_VECTOR, ICON_UP):
                        mx = _geom_set([_mirror_x_seg(s, cx) for s in vm.strokes])
                        self.assertEqual(actual, mx, f"icon {icon_id} size {sz} X asymmetry")
                    elif icon_id == ICON_PS:
                        psym = _geom_set([_point_sym_seg(s, cx, cy) for s in vm.strokes])
                        self.assertEqual(actual, psym, f"icon {icon_id} size {sz} point asymmetry")

    def test_launcher_install_label_no_duplicate_plus(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _TurboWarpPenVM(proj_dict)
            vm.boot()
            vm.broadcast("os:init_core", targets_filter=("Gfx",))

            vm.run_shell("pkg install desktop")
            vm.run_shell("startx desktop")
            labels = vm.target_lists["Session"]["LNCH_LABELS"]
            kinds = vm.target_lists["Session"]["LNCH_KINDS"]
            self.assertNotIn("+ Install", labels)
            self.assertIn("Install", labels)
            self.assertEqual(kinds[labels.index("Install")], "install")


if __name__ == "__main__":
    unittest.main()

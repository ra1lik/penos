"""Real Scratch-block tests for PenOS v0.6.71: Gfx primitive geometry & settings snapshot round-trip."""
from __future__ import annotations

import math
import os
import tempfile
import unittest

from build import build_penos
from penos.config import (
    DL_CLIP_POP,
    DL_CLIP_PUSH,
    DL_FILL_RECT,
    DL_FILL_RRECT,
    DL_STROKE_RECT,
    DL_STROKE_RRECT,
    HALF_H,
    HALF_W,
    OS_VERSION,
    THEME_PRESETS,
)
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project
from tests.test_v065 import _MiniScratchVM
from tests.test_v0652 import _PenMiniScratchVM
from tools.py2ps import compile_source


class _TurboWarpPenVM(_PenMiniScratchVM):
    """Models TurboWarp / Scratch 3.0 PenSkin.js (+0.5px offset for diameter 1 & 3) and >=1 clamp."""

    def __init__(self, proj_dict: dict) -> None:
        super().__init__(proj_dict)
        self.raw_pen_sizes: list[float] = []
        self.pen_transparency: float = 0.0
        self.transparency_log: list[float] = []
        self.alpha_strokes: list[tuple[float, float, float, float, float, float]] = []

    def _exec_chain(self, tname: str, bid: str | None, params: dict[str, object]) -> None:
        from tests.test_v065 import _StopScript

        blks = self.targets[tname]["blocks"]
        while bid is not None:
            blk = blks[bid]
            op = blk["opcode"]
            inps = blk.get("inputs", {})
            flds = blk.get("fields", {})
            if op in ("looks_hide", "data_showlist", "data_hidelist"):
                pass
            elif op == "pen_clear":
                self.strokes.clear()
            elif op == "pen_penUp":
                self.pen_is_down = False
            elif op == "pen_penDown":
                self.pen_is_down = True
                off = 0.5 if (self.pen_size == 1.0 or self.pen_size == 3.0) else 0.0
                px = self.pen_x + off + HALF_W
                py = HALF_H - (self.pen_y + off)
                self.strokes.append((px, py, px, py, self.pen_size))
            elif op == "pen_setPenColorToColor":
                self.pen_color = self._eval(tname, inps["COLOR"], params)
            elif op == "pen_setPenColorParamTo":
                pname = str(self._eval(tname, inps["COLOR_PARAM"], params))
                pval = self._num(self._eval(tname, inps["VALUE"], params))
                if pname == "transparency":
                    self.pen_transparency = pval
                    self.transparency_log.append(pval)
            elif op == "pen_setPenSizeTo":
                raw = self._num(self._eval(tname, inps["SIZE"], params))
                self.raw_pen_sizes.append(raw)
                self.pen_size = max(1.0, min(1200.0, raw))
            elif op == "motion_gotoxy":
                nx = self._num(self._eval(tname, inps["X"], params))
                ny = self._num(self._eval(tname, inps["Y"], params))
                if self.pen_is_down:
                    off = 0.5 if (self.pen_size == 1.0 or self.pen_size == 3.0) else 0.0
                    px0 = self.pen_x + off + HALF_W
                    py0 = HALF_H - (self.pen_y + off)
                    px1 = nx + off + HALF_W
                    py1 = HALF_H - (ny + off)
                    self.strokes.append((px0, py0, px1, py1, self.pen_size))
                    self.alpha_strokes.append((px0, py0, px1, py1, self.pen_size, self.pen_transparency))
                self.pen_x, self.pen_y = nx, ny
            elif op == "looks_switchcostumeto":
                cname = str(self._eval(tname, inps["COSTUME"], params))
                names = self.costume_names.get(tname, [])
                if cname in names:
                    self.costume_idx[tname] = names.index(cname) + 1
            elif op == "data_setvariableto":
                self._set_var(tname, flds["VARIABLE"][0], self._eval(tname, inps["VALUE"], params))
            elif op == "data_changevariableby":
                vn = flds["VARIABLE"][0]
                cur = self._num(self._get_var(tname, vn))
                dv = self._num(self._eval(tname, inps["VALUE"], params))
                val = cur + dv
                if float(val).is_integer():
                    val = int(val)
                self._set_var(tname, vn, val)
            elif op == "data_deletealloflist":
                self._get_list(tname, flds["LIST"][0]).clear()
            elif op == "data_addtolist":
                self._get_list(tname, flds["LIST"][0]).append(self._eval(tname, inps["ITEM"], params))
            elif op == "data_insertatlist":
                lst = self._get_list(tname, flds["LIST"][0])
                idx = int(self._num(self._eval(tname, inps["INDEX"], params)))
                val = self._eval(tname, inps["ITEM"], params)
                lst.insert(max(0, min(len(lst), idx - 1)), val)
            elif op == "data_deleteoflist":
                lst = self._get_list(tname, flds["LIST"][0])
                idx = int(self._num(self._eval(tname, inps["INDEX"], params)))
                if 1 <= idx <= len(lst):
                    lst.pop(idx - 1)
            elif op == "data_replaceitemoflist":
                lst = self._get_list(tname, flds["LIST"][0])
                idx = int(self._num(self._eval(tname, inps["INDEX"], params)))
                val = self._eval(tname, inps["ITEM"], params)
                if 1 <= idx <= len(lst):
                    lst[idx - 1] = val
            elif op == "control_if":
                if self._eval_cond(tname, inps.get("CONDITION"), params):
                    sub = inps.get("SUBSTACK", [None, None])[1]
                    if sub:
                        self._exec_chain(tname, sub, params)
            elif op == "control_if_else":
                cond = self._eval_cond(tname, inps.get("CONDITION"), params)
                key = "SUBSTACK" if cond else "SUBSTACK2"
                sub = inps.get(key, [None, None])[1]
                if sub:
                    self._exec_chain(tname, sub, params)
            elif op == "control_repeat":
                n = int(self._num(self._eval(tname, inps["TIMES"], params)))
                sub = inps.get("SUBSTACK", [None, None])[1]
                for _ in range(max(0, n)):
                    if sub:
                        self._exec_chain(tname, sub, params)
            elif op == "control_repeat_until":
                sub = inps.get("SUBSTACK", [None, None])[1]
                guard = 0
                while not self._eval_cond(tname, inps.get("CONDITION"), params):
                    guard += 1
                    if guard > 5_000_000:
                        raise RuntimeError(f"Infinite loop in {tname} at {bid}")
                    if sub:
                        self._exec_chain(tname, sub, params)
            elif op == "control_stop":
                raise _StopScript()
            elif op == "procedures_call":
                pc = blk["mutation"]["proccode"]
                if pc in self.procs.get(tname, {}):
                    _, arg_defs, body = self.procs[tname][pc]
                    cparams = {
                        aname: (self._eval(tname, inps[aid], params) if aid in inps else "")
                        for aid, aname in arg_defs
                    }
                    try:
                        self._exec_chain(tname, body, cparams)
                    except _StopScript:
                        pass
            elif op == "event_broadcastandwait":
                msg = str(self._eval(tname, inps["BROADCAST_INPUT"], params))
                self.broadcast(msg)
            else:
                raise RuntimeError(f"Unsupported block {op} in {tname}")
            bid = blk.get("next")


def _clear_dl(vm: _MiniScratchVM) -> None:
    for lname in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
        vm.stage_lists[lname].clear()


def _push_dl(
    vm: _MiniScratchVM,
    op: int,
    x: float = 0,
    y: float = 0,
    w: float = 0,
    h: float = 0,
    p1: object = 0,
    p2: object = 0,
    s: object = "",
) -> None:
    vm.stage_lists["DL_OP"].append(op)
    vm.stage_lists["DL_X"].append(x)
    vm.stage_lists["DL_Y"].append(y)
    vm.stage_lists["DL_W"].append(w)
    vm.stage_lists["DL_H"].append(h)
    vm.stage_lists["DL_P1"].append(p1)
    vm.stage_lists["DL_P2"].append(p2)
    vm.stage_lists["DL_STR"].append(s)


def _strokes_envelope(strokes: list[tuple[float, float, float, float, float]]) -> tuple[float, float, float, float]:
    min_x = min(min(x0, x1) - ps * 0.5 for x0, y0, x1, y1, ps in strokes)
    max_x = max(max(x0, x1) + ps * 0.5 for x0, y0, x1, y1, ps in strokes)
    min_y = min(min(y0, y1) - ps * 0.5 for x0, y0, x1, y1, ps in strokes)
    max_y = max(max(y0, y1) + ps * 0.5 for x0, y0, x1, y1, ps in strokes)
    return min_x, min_y, max_x, max_y


class V0671Tests(unittest.TestCase):
    def test_build_budget_and_version(self) -> None:
        self.assertEqual(OS_VERSION, "0.9.1")
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, report = build_penos(out_path, optimize=True)
            validate_project(proj_dict)
            self.assertLessEqual(report.json_bytes, int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.74))

    def test_gfx_primitives_geometry_and_symmetry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _TurboWarpPenVM(proj_dict)
            vm.boot()

            def flush_and_check(
                x: float,
                y: float,
                w: float,
                h: float,
                clip_box: tuple[float, float, float, float] | None = None,
                r_corners: float | None = None,
                label: str = "",
            ) -> tuple[float, float, float, float]:
                vm.strokes.clear()
                vm.raw_pen_sizes.clear()
                vm.broadcast("gfx:flush", targets_filter=("Gfx",))
                self.assertGreater(len(vm.strokes), 0, f"{label}: no strokes emitted")
                for raw_ps in vm.raw_pen_sizes:
                    self.assertNotIn(raw_ps, (1.0, 3.0), f"{label}: odd PenSkin offset pen_size={raw_ps}")

                if clip_box is not None:
                    cx0, cy0, cw, ch = clip_box
                    bx0, by0 = max(x, cx0), max(y, cy0)
                    bx1, by1 = min(x + w, cx0 + cw), min(y + h, cy0 + ch)
                else:
                    bx0, by0, bx1, by1 = x, y, x + w, y + h

                min_x, min_y, max_x, max_y = _strokes_envelope(vm.strokes)
                tol = 1e-3
                self.assertGreaterEqual(min_x, bx0 - tol, f"{label}: left bleed {min_x} < {bx0}")
                self.assertLessEqual(max_x, bx1 + tol, f"{label}: right bleed {max_x} > {bx1}")
                self.assertGreaterEqual(min_y, by0 - tol, f"{label}: top bleed {min_y} < {by0}")
                self.assertLessEqual(max_y, by1 + tol, f"{label}: bottom bleed {max_y} > {by1}")

                # Reach all 4 expected edges & preserve strict left/right and top/bottom symmetry
                self.assertAlmostEqual(min_x, bx0, delta=tol, msg=f"{label}: left gap")
                self.assertAlmostEqual(max_x, bx1, delta=tol, msg=f"{label}: right gap")
                self.assertAlmostEqual(min_y, by0, delta=tol, msg=f"{label}: top gap")
                self.assertAlmostEqual(max_y, by1, delta=tol, msg=f"{label}: bottom gap")
                self.assertAlmostEqual(
                    min_x - bx0,
                    bx1 - max_x,
                    delta=tol,
                    msg=f"{label}: horizontal asymmetry",
                )
                self.assertAlmostEqual(
                    min_y - by0,
                    by1 - max_y,
                    delta=tol,
                    msg=f"{label}: vertical asymmetry",
                )

                if r_corners is not None and r_corners > 0.5:
                    rr = min(r_corners, w * 0.5, h * 0.5)
                    for sx0, sy0, sx1, sy1, ps in vm.strokes:
                        pr = ps * 0.5
                        for px, py in ((sx0, sy0), (sx1, sy1)):
                            cx_c = (x + rr) if px < x + rr else ((x + w - rr) if px > x + w - rr else None)
                            cy_c = (y + rr) if py < y + rr else ((y + h - rr) if py > y + h - rr else None)
                            if cx_c is not None and cy_c is not None:
                                dist = math.hypot(px - cx_c, py - cy_c) + pr
                                self.assertLessEqual(
                                    dist,
                                    rr + tol,
                                    f"{label}: corner ear dist={dist} > r={rr}",
                                )

                return min_x, min_y, max_x, max_y

            # 1. fill_rect & stroke_rect (including thin progress bars h = 2..10)
            for bx, by, bw, bh in (
                (50, 100, 180, 8),
                (50, 100, 180, 2),
                (50, 100, 180, 3),
                (50, 100, 180, 5),
                (50, 100, 180, 10),
                (60, 60, 40, 40),
                (20, 20, 3, 3),
                (20, 20, 1, 1),
            ):
                _clear_dl(vm)
                _push_dl(vm, DL_FILL_RECT, bx, by, bw, bh, 0xFFFFFF)
                flush_and_check(bx, by, bw, bh, label=f"fill_rect({bw}x{bh})")

                _clear_dl(vm)
                _push_dl(vm, DL_STROKE_RECT, bx, by, bw, bh, 1, 0xFFFFFF)
                flush_and_check(bx, by, bw, bh, label=f"stroke_rect({bw}x{bh})")

            # 2. fill_rrect & stroke_rrect matching envelopes across buttons, pills, bars, cards, squares
            rrect_cases = [
                ("Sunset capsule 88x24 r=8", 100, 50, 88, 24, 8),
                ("Full capsule 104x24 r=12", 100, 50, 104, 24, 12),
                ("Odd capsule 89x25 r=8", 100, 50, 89, 25, 8),
                ("Small badge 28x12 r=3", 40, 40, 28, 12, 3),
                ("Layout pill 26x11 r=2", 40, 40, 26, 11, 2),
                ("Mini button 28x8 r=3", 40, 40, 28, 8, 3),
                ("2r==3 capsule 20x3 r=1.5", 40, 40, 20, 3, 1.5),
                ("Progress bar 180x10 r=4", 50, 100, 180, 10, 4),
                ("Card 200x120 r=8", 20, 20, 200, 120, 8),
                ("Square r=0 40x40", 60, 60, 40, 40, 0),
            ]
            for name, bx, by, bw, bh, br in rrect_cases:
                _clear_dl(vm)
                _push_dl(vm, DL_FILL_RRECT, bx, by, bw, bh, br, 0xCBB7FF)
                f_env = flush_and_check(bx, by, bw, bh, r_corners=br, label=f"fill_rrect {name}")

                _clear_dl(vm)
                _push_dl(vm, DL_STROKE_RRECT, bx, by, bw, bh, br, 1, 0x585266)
                s_env = flush_and_check(bx, by, bw, bh, r_corners=br, label=f"stroke_rrect {name}")

                for a, b in zip(f_env, s_env):
                    self.assertAlmostEqual(a, b, delta=1e-3, msg=f"{name}: fill vs stroke mismatch")

            # 3. Clipped cases via DL_CLIP_PUSH
            clip_box = (110, 54, 70, 16)
            _clear_dl(vm)
            _push_dl(vm, DL_CLIP_PUSH, *clip_box)
            _push_dl(vm, DL_FILL_RECT, 100, 50, 88, 24, 0xFFFFFF)
            _push_dl(vm, DL_CLIP_POP)
            flush_and_check(100, 50, 88, 24, clip_box=clip_box, label="clipped fill_rect")

            _clear_dl(vm)
            _push_dl(vm, DL_CLIP_PUSH, *clip_box)
            _push_dl(vm, DL_FILL_RRECT, 100, 50, 88, 24, 8, 0xFFFFFF)
            _push_dl(vm, DL_CLIP_POP)
            flush_and_check(100, 50, 88, 24, clip_box=clip_box, r_corners=8, label="clipped fill_rrect")

            # Partial corner-only clip on rrect (checks rounded corner scanline inset & symmetry)
            corner_clip = (100, 50, 88, 12)
            _clear_dl(vm)
            _push_dl(vm, DL_CLIP_PUSH, *corner_clip)
            _push_dl(vm, DL_FILL_RRECT, 100, 50, 88, 24, 8, 0xFFFFFF)
            _push_dl(vm, DL_CLIP_POP)
            flush_and_check(100, 50, 88, 24, clip_box=corner_clip, r_corners=8, label="top-half clipped fill_rrect")

            _clear_dl(vm)
            _push_dl(vm, DL_CLIP_PUSH, *corner_clip)
            _push_dl(vm, DL_STROKE_RRECT, 100, 50, 88, 24, 8, 1, 0xFFFFFF)
            _push_dl(vm, DL_CLIP_POP)
            flush_and_check(100, 50, 88, 24, clip_box=corner_clip, r_corners=8, label="top-half clipped stroke_rrect")

            # Strictly interior clip on hollow stroke_rrect emits 0 strokes (no bleed)
            _clear_dl(vm)
            _push_dl(vm, DL_CLIP_PUSH, *clip_box)
            _push_dl(vm, DL_STROKE_RRECT, 100, 50, 88, 24, 8, 1, 0xFFFFFF)
            _push_dl(vm, DL_CLIP_POP)
            vm.strokes.clear()
            vm.broadcast("gfx:flush", targets_filter=("Gfx",))
            self.assertEqual(len(vm.strokes), 0)

    def test_settings_export_and_snapshot_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _MiniScratchVM(proj_dict)
            vm.boot()

            vm.run_shell("pkg install desktop")
            vm.run_shell("pkg install tilewm")
            vm.run_shell("startx desktop")
            vm.timer_val = 5.0
            vm.broadcast("os:draw", targets_filter=("Session",))

            # PenPy app calling sys.cfg_set for all 13 keys (including hex accent & wallpaper) + sys.snap_save()
            py_app = (
                "from penos import app, sys, ui\n"
                'app.window("CfgSnapTest", 220, 120)\n'
                "def init():\n"
                "    app.redraw()\n"
                "def tick():\n"
                "    app.redraw()\n"
                "def draw():\n"
                '    if ui.button(10, 10, 80, 24, "Apply", 0) == 1:\n'
                '        sys.cfg_set("theme", "sunset")\n'
                '        sys.cfg_set("accent", "#8b5cf6")\n'
                '        sys.cfg_set("wallpaper", "#0f172a")\n'
                '        sys.cfg_set("anim_scale", "0.5")\n'
                '        sys.cfg_set("show_fps", 0)\n'
                '        sys.cfg_set("win_radius", 4)\n'
                '        sys.cfg_set("win_shadow", 0)\n'
                '        sys.cfg_set("bg_grid", 1)\n'
                '        sys.cfg_set("dock_compact", 1)\n'
                '        sys.cfg_set("show_tty", 0)\n'
                '        sys.cfg_set("dblclick_ms", 250)\n'
                '        sys.cfg_set("cursor_blink", 0)\n'
                '        sys.cfg_set("default_wm", "tilewm")\n'
                "        sys.snap_save()\n"
            )
            ps_app, stats = compile_source(py_app)
            self.assertEqual(stats.warnings, [])
            vm.vfs_write("/home/user/cfgsnap.ps", ps_app)
            vm.run_shell("run /home/user/cfgsnap.ps")
            vm.timer_val = 10.0
            vm.broadcast("os:draw", targets_filter=("Session",))

            slot = vm.stage_lists["WIN_APP"].index("app1")
            cx, cy = float(vm.stage_lists["WIN_CX"][slot]), float(vm.stage_lists["WIN_CY"][slot])
            vm.stage_vars["ms_x"] = cx + 30
            vm.stage_vars["ms_y"] = cy + 20
            vm.stage_vars["ms_pressed"] = 1
            vm.stage_vars["ms_down"] = 1
            vm.stage_vars["wm_ms_target"] = "app1"
            vm.stage_vars["wm_ms_busy"] = 0
            vm.broadcast("os:tick", targets_filter=("Runtime",))
            vm.broadcast("os:draw", targets_filter=("Session",))

            # Verify /etc/settings.cfg has meta="user" (boot tag cleared) and new values
            cfg_idx = vm.stage_lists["VFS_NAME"].index("settings.cfg")
            self.assertEqual(vm.stage_lists["VFS_META"][cfg_idx], "user")
            err, cfg_txt = vm.vfs_read("/etc/settings.cfg")
            self.assertEqual(err, 0)
            for expected in (
                "theme=sunset",
                "accent=#8b5cf6",
                "wallpaper=#0f172a",
                "anim_scale=0.5",
                "show_fps=0",
                "win_radius=4",
                "win_shadow=0",
                "bg_grid=1",
                "dock_compact=1",
                "show_tty=0",
                "dblclick_ms=250",
                "cursor_blink=0",
                "default_wm=tilewm",
            ):
                self.assertIn(expected, cfg_txt)

            # Verify EXPORT_BUF contains PENOS_SNAP1| with /etc/settings.cfg
            self.assertEqual(len(vm.stage_lists["EXPORT_BUF"]), 1)
            snap = str(vm.stage_lists["EXPORT_BUF"][0])
            self.assertTrue(snap.startswith("PENOS_SNAP1|"))
            self.assertIn("/etc/settings.cfg", snap)
            self.assertIn("default_wm=tilewm", snap)

            # Clean reboot and snap load
            vm2 = _MiniScratchVM(proj_dict)
            vm2.boot()
            vm2.answer_queue.append(snap)
            vm2.broadcast("os:snap_load", targets_filter=("Shell",))

            self.assertEqual(vm2.stage_vars["cfg_theme"], "sunset")
            self.assertEqual(vm2.stage_vars["cfg_accent"], "#8b5cf6")
            self.assertEqual(vm2.stage_vars["cfg_wallpaper"], "#0f172a")
            self.assertEqual(float(vm2.stage_vars["cfg_anim_scale"]), 0.5)
            self.assertEqual(int(vm2.stage_vars["cfg_show_fps"]), 0)
            self.assertEqual(int(vm2.stage_vars["cfg_win_radius"]), 4)
            self.assertEqual(int(vm2.stage_vars["cfg_win_shadow"]), 0)
            self.assertEqual(int(vm2.stage_vars["cfg_bg_grid"]), 1)
            self.assertEqual(int(vm2.stage_vars["cfg_dock_compact"]), 1)
            self.assertEqual(int(vm2.stage_vars["cfg_show_tty"]), 0)
            self.assertEqual(int(vm2.stage_vars["cfg_dblclick_ms"]), 250)
            self.assertEqual(int(vm2.stage_vars["cfg_cursor_blink"]), 0)
            self.assertEqual(vm2.stage_vars["cfg_default_wm"], "tilewm")

            # Live theme & dock geometry immediately applied
            self.assertEqual(int(vm2.stage_vars["th_surface"]), THEME_PRESETS["sunset"]["surface"])
            self.assertEqual(int(vm2.stage_vars["th_primary"]), 0x8B5CF6)
            self.assertEqual(int(vm2.stage_vars["th_wall_col"]), 0x0F172A)
            self.assertEqual(int(vm2.target_vars["Session"]["dk_h"]), 20)


if __name__ == "__main__":
    unittest.main()

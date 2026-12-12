"""Tests for PenOS v0.9.8: Vector gfx_fill_tri, primitives audit, Vector editor app, .vec VFS, and OS integration."""
from __future__ import annotations

import math
import os
import tempfile
import unittest

from build import build_penos
from penos.config import (
    DL_ALPHA,
    DL_CLIP_POP,
    DL_CLIP_PUSH,
    DL_FILL_CIRCLE,
    DL_FILL_RRECT,
    DL_FILL_TRI,
    ICON_VECTOR,
    OS_VERSION,
)
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project
from tests.test_py2ps import RefPenScriptVM
from tests.test_v0671 import _TurboWarpPenVM, _clear_dl, _push_dl
from tests.test_v096 import _InteractivePenVM
from tools.py2ps import compile_file


class _VectorAppHarness:
    """Drives compiled examples/vector.py in RefPenScriptVM with clean frame input helpers."""

    def __init__(
        self,
        ps_src: str,
        w: float = 540.0,
        h: float = 300.0,
        arg: str = "",
        vfs_files: dict[str, str] | None = None,
    ) -> None:
        self.vm = RefPenScriptVM(ps_src)
        self.vm.vars["w"] = w
        self.vm.vars["h"] = h
        self.vm.vars["focused"] = 1
        self.vm.vars["dt"] = 0.016
        self.vm.vars["time"] = 1.0
        self.vm.vars["arg"] = arg
        if vfs_files:
            for p, data in vfs_files.items():
                self.vm.vfs[p] = data
        self.vm.run("init")
        self.draw()

    def get_list(self, name: str) -> list:
        head = int(self.vm.vars[name])
        cnt = int(self.vm.arr[head - 1])
        ptr = int(self.vm.arr[head + 1])
        return list(self.vm.arr[ptr - 1 : ptr - 1 + cnt])

    def step(self, dt: float = 0.016, **overrides: object) -> None:
        self.vm.vars["dt"] = dt
        self.vm.vars["time"] = float(self.vm.vars.get("time", 1.0)) + dt
        for k in ("mclick", "mrelease", "mshift", "mwheel", "ctrl", "shift"):
            self.vm.vars[k] = 0
        self.vm.vars["key"] = ""
        for k, v in overrides.items():
            self.vm.vars[k] = v
        self.vm.run("tick")

    def draw(self) -> None:
        self.vm.draws.clear()
        self.vm.tris.clear()
        self.vm.run("draw")

    def doc_to_scr(self, dx: float, dy: float) -> tuple[float, float]:
        w = float(self.vm.vars["w"])
        h = float(self.vm.vars["h"])
        insp_open = int(self.vm.vars["insp_open"])
        insp_w = 0.0 if (insp_open == 0 or w < 300.0) else (122.0 if w < 430.0 else 136.0)
        cv_x = 28.0
        cv_y = 24.0
        cv_w = max(40.0, w - 28.0 - insp_w)
        cv_h = max(40.0, h - 42.0)
        cx = cv_x + cv_w * 0.5 + float(self.vm.vars["pan_x"])
        cy = cv_y + cv_h * 0.5 + float(self.vm.vars["pan_y"])
        z = float(self.vm.vars["cam_zoom"])
        aw = float(self.vm.vars["art_w"])
        ah = float(self.vm.vars["art_h"])
        return cx + (dx - aw * 0.5) * z, cy + (dy - ah * 0.5) * z

    def drag_doc(self, x0: float, y0: float, x1: float, y1: float, shift: int = 0) -> None:
        sx0, sy0 = self.doc_to_scr(x0, y0)
        sx1, sy1 = self.doc_to_scr(x1, y1)
        self.drag_scr(sx0, sy0, sx1, sy1, shift=shift)

    def drag_scr(self, sx0: float, sy0: float, sx1: float, sy1: float, shift: int = 0) -> None:
        self.step(mx=sx0, my=sy0, mclick=1, mdown=1, shift=shift)
        self.step(mx=(sx0 + sx1) * 0.5, my=(sy0 + sy1) * 0.5, mdown=1, shift=shift)
        self.step(mx=sx1, my=sy1, mdown=1, shift=shift)
        self.step(mx=sx1, my=sy1, mdown=0, mrelease=1, shift=shift)
        self.draw()

    def click_doc(self, dx: float, dy: float, mshift: int = 0) -> None:
        sx, sy = self.doc_to_scr(dx, dy)
        self.click_scr(sx, sy, mshift=mshift)

    def click_scr(self, sx: float, sy: float, mshift: int = 0) -> None:
        self.step(mx=sx, my=sy, mclick=(0 if mshift else 1), mshift=mshift, mdown=1)
        self.draw()
        self.step(mx=sx, my=sy, mdown=0, mrelease=1)
        self.draw()

    def key(self, k: str, ctrl: int = 0, shift: int = 0) -> None:
        self.step(key=k, ctrl=ctrl, shift=shift)
        self.draw()


class V097ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out_path = os.path.join(cls._tmp.name, f"penos-v{OS_VERSION}.sb3")
        cls.proj_dict, cls.report = build_penos(cls.out_path, optimize=True, strip_comments=True)
        cls.raw_proj_dict, _ = build_penos(
            os.path.join(cls._tmp.name, "penos-raw.sb3"), optimize=False, strip_comments=False
        )
        cls.vector_ps, cls.vector_stats = compile_file("examples/vector.py", minify=False)
        cls.vector_min_ps, _ = compile_file("examples/vector.py", minify=True)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_1_native_dl_tri_vector_fill_and_primitives_audit(self) -> None:
        self.assertEqual(OS_VERSION, "0.9.8")
        validate_project(self.proj_dict)
        usage_pct = (self.report.json_bytes / SCRATCH_MAX_PROJECT_JSON_BYTES) * 100.0
        self.assertLess(usage_pct, 80.0, f"project.json {usage_pct:.2f}% >= 80%")

        vm = _TurboWarpPenVM(self.raw_proj_dict)
        vm.boot()

        # Ordinary triangle: must use tilted concentric triangle edges + final incircle dot, NOT 1px horizontal scanlines
        _clear_dl(vm)
        _push_dl(vm, DL_FILL_TRI, 100, 60, 220, 90, 140, 180, 0x3B82F6)
        vm.strokes.clear()
        vm.raw_pen_sizes.clear()
        vm.broadcast("gfx:flush", targets_filter=("Gfx",))
        self.assertGreater(len(vm.strokes), 4)
        for raw_ps in vm.raw_pen_sizes:
            self.assertNotIn(raw_ps, (1.0, 3.0), f"Unsafe pen_size={raw_ps} in gfx_fill_tri")
        non_horiz = [s for s in vm.strokes if abs(s[1] - s[3]) > 1.0]
        self.assertGreater(len(non_horiz), 3, "gfx_fill_tri should draw concentric vector edges, not horizontal scanlines")
        self.assertGreater(vm.strokes[-1][4], 5.0)
        for x0, y0, x1, y1, _ in vm.strokes:
            self.assertTrue(99.0 <= x0 <= 221.0 and 99.0 <= x1 <= 221.0)
            self.assertTrue(59.0 <= y0 <= 181.0 and 59.0 <= y1 <= 181.0)

        # Acute / narrow triangle
        _clear_dl(vm)
        _push_dl(vm, DL_FILL_TRI, 40, 40, 180, 46, 52, 50, 0xEC4899)
        vm.strokes.clear()
        vm.raw_pen_sizes.clear()
        vm.broadcast("gfx:flush", targets_filter=("Gfx",))
        self.assertGreater(len(vm.strokes), 0)
        for raw_ps in vm.raw_pen_sizes:
            self.assertNotIn(raw_ps, (1.0, 3.0))

        # Degenerate collinear & zero-length triangles (must not divide by zero or emit NaN)
        _clear_dl(vm)
        _push_dl(vm, DL_FILL_TRI, 50, 50, 100, 50, 150, 50, 0xFFFFFF)
        _push_dl(vm, DL_FILL_TRI, 80, 80, 80, 80, 80, 80, 0xFFFFFF)
        vm.strokes.clear()
        vm.broadcast("gfx:flush", targets_filter=("Gfx",))
        for x0, y0, x1, y1, ps in vm.strokes:
            for v in (x0, y0, x1, y1, ps):
                self.assertFalse(math.isnan(v) or math.isinf(v))

        # Clipped triangle: must never bleed outside clip rect
        _clear_dl(vm)
        _push_dl(vm, DL_CLIP_PUSH, 80, 70, 90, 80)
        _push_dl(vm, DL_FILL_TRI, 50, 50, 220, 100, 110, 190, 0x22C55E)
        _push_dl(vm, DL_CLIP_POP)
        vm.strokes.clear()
        vm.broadcast("gfx:flush", targets_filter=("Gfx",))
        self.assertGreater(len(vm.strokes), 0)
        for x0, y0, x1, y1, ps in vm.strokes:
            r = ps * 0.5
            self.assertGreaterEqual(min(x0, x1) - r, 80.0 - 1e-3)
            self.assertLessEqual(max(x0, x1) + r, 170.0 + 1e-3)
            self.assertGreaterEqual(min(y0, y1) - r, 70.0 - 1e-3)
            self.assertLessEqual(max(y0, y1) + r, 150.0 + 1e-3)

        # Translucent triangle: single non-overlapping 2px chords (no double-blending)
        _clear_dl(vm)
        _push_dl(vm, DL_ALPHA, 0, 0, 0, 0, 0.5)
        _push_dl(vm, DL_FILL_TRI, 100, 100, 160, 100, 130, 140, 0xCBB7FF)
        _push_dl(vm, DL_ALPHA, 0, 0, 0, 0, 1.0)
        vm.strokes.clear()
        vm.broadcast("gfx:flush", targets_filter=("Gfx",))
        self.assertGreater(len(vm.strokes), 5)
        ys = sorted({round(s[1], 3) for s in vm.strokes})
        for a, b in zip(ys, ys[1:]):
            self.assertGreaterEqual(b - a, 1.99)

        # Audit check: clipped fill_circle & fill_rrect use <= 0.5px step (no HQ Pen gaps)
        _clear_dl(vm)
        _push_dl(vm, DL_CLIP_PUSH, 100, 100, 30, 30)
        _push_dl(vm, DL_FILL_CIRCLE, 115, 115, 25, 0xFFFFFF)
        _push_dl(vm, DL_CLIP_POP)
        vm.strokes.clear()
        vm.broadcast("gfx:flush", targets_filter=("Gfx",))
        c_ys = sorted({round(s[1], 3) for s in vm.strokes})
        for a, b in zip(c_ys, c_ys[1:]):
            self.assertLessEqual(b - a, 0.51)

        _clear_dl(vm)
        _push_dl(vm, DL_CLIP_PUSH, 100, 100, 40, 40)
        _push_dl(vm, DL_FILL_RRECT, 95, 95, 50, 50, 12, 0xFFFFFF)
        _push_dl(vm, DL_CLIP_POP)
        vm.strokes.clear()
        vm.broadcast("gfx:flush", targets_filter=("Gfx",))
        self.assertGreater(len(vm.strokes), 10)

    def test_2_vector_compile_vm_budget_and_75pct_scale(self) -> None:
        self.assertLess(self.vector_stats.instructions, 65536)
        self.assertLess(self.vector_stats.variables, 8192)
        with open("dist/vector.ps", "r", encoding="utf-8", newline="") as fh:
            dist_ps = fh.read()
        self.assertEqual(dist_ps.strip(), self.vector_min_ps.strip())

        # Verify zero heap growth across idle ticks/draws in minified VM
        h = _VectorAppHarness(self.vector_min_ps, w=540.0 / 0.75, h=300.0 / 0.75)
        heap0 = len(h.vm.arr)
        for _ in range(15):
            h.step(dt=0.016)
            h.draw()
        self.assertEqual(len(h.vm.arr), heap0)

        # Verify no overly stretched buttons at ui_scale=0.75
        btns = [d for d in h.vm.draws if d[0] == "UI_BUTTON"]
        self.assertGreater(len(btns), 10)
        for b in btns:
            bw, bh = float(b[3]), float(b[4])
            self.assertLessEqual(bw / bh, 4.2, f"Vector button stretched at 75%: {b}")

    def test_3_vector_primitives_selection_marquee_move_and_resize(self) -> None:
        h = _VectorAppHarness(self.vector_ps)

        # Create Rect (R)
        h.key("r")
        h.drag_doc(20.0, 20.0, 80.0, 60.0)
        self.assertEqual(int(h.vm.vars["obj_cnt"]), 1)
        self.assertEqual(int(h.get_list("obj_type")[0]), 1)

        # Create Ellipse (O) -> must emit >= 24 gfx.tri calls
        h.key("o")
        h.drag_doc(100.0, 30.0, 170.0, 90.0)
        self.assertEqual(int(h.vm.vars["obj_cnt"]), 2)
        self.assertEqual(int(h.get_list("obj_type")[1]), 2)
        self.assertGreaterEqual(len(h.vm.tris), 24)

        # Create Line/Arrow (L)
        h.key("l")
        h.drag_doc(30.0, 110.0, 120.0, 130.0)
        self.assertEqual(int(h.vm.vars["obj_cnt"]), 3)
        self.assertEqual(int(h.get_list("obj_type")[2]), 3)

        # Create Polygon/Star (P) -> uses gfx.tri
        tris_before = len(h.vm.tris)
        h.key("p")
        h.drag_doc(190.0, 25.0, 250.0, 85.0)
        self.assertEqual(int(h.vm.vars["obj_cnt"]), 4)
        self.assertEqual(int(h.get_list("obj_type")[3]), 4)
        self.assertGreater(len(h.vm.tris), tris_before)

        # Create Pen/Curve (B) -> 3 clicks + Enter
        h.key("b")
        h.click_doc(40.0, 160.0)
        h.click_doc(90.0, 140.0)
        h.click_doc(140.0, 165.0)
        h.key("enter")
        self.assertEqual(int(h.vm.vars["obj_cnt"]), 5)
        self.assertEqual(int(h.get_list("obj_type")[4]), 5)
        self.assertGreaterEqual(int(h.get_list("obj_p2")[4]), 5)

        # Create Freehand (F)
        h.key("f")
        h.drag_doc(160.0, 150.0, 220.0, 170.0)
        self.assertEqual(int(h.vm.vars["obj_cnt"]), 6)
        self.assertEqual(int(h.get_list("obj_type")[5]), 6)

        # Create Text (T)
        h.key("t")
        h.click_doc(200.0, 120.0)
        for ch in "HiVec":
            h.key(ch)
        h.key("enter")
        self.assertEqual(int(h.vm.vars["obj_cnt"]), 7)
        self.assertEqual(int(h.get_list("obj_type")[6]), 7)
        self.assertEqual(h.get_list("obj_txt")[6], "HiVec")

        # Select Rect by click, move with drag, nudge with arrows
        h.key("v")
        h.click_doc(50.0, 40.0)
        self.assertEqual(int(h.get_list("obj_sel")[0]), 1)
        x_before = float(h.get_list("obj_x")[0])
        h.drag_doc(50.0, 40.0, 65.0, 40.0)
        self.assertAlmostEqual(float(h.get_list("obj_x")[0]), x_before + 15.0, delta=2.0)

        h.key("right", shift=1)
        self.assertAlmostEqual(float(h.get_list("obj_x")[0]), x_before + 25.0, delta=2.0)

        # Resize Rect via SE corner handle
        rx1 = float(h.get_list("obj_x")[0]) + float(h.get_list("obj_w")[0])
        ry1 = float(h.get_list("obj_y")[0]) + float(h.get_list("obj_h")[0])
        w_before = float(h.get_list("obj_w")[0])
        h.drag_doc(rx1, ry1, rx1 + 20.0, ry1 + 10.0)
        self.assertAlmostEqual(float(h.get_list("obj_w")[0]), w_before + 20.0, delta=2.0)

        # Marquee selection covering Rect and Ellipse
        h.click_doc(5.0, 5.0)
        h.drag_doc(10.0, 10.0, 180.0, 100.0)
        self.assertEqual(int(h.get_list("obj_sel")[0]), 1)
        self.assertEqual(int(h.get_list("obj_sel")[1]), 1)

    def test_4_layers_alignment_duplicate_and_undo_redo(self) -> None:
        h = _VectorAppHarness(self.vector_ps)
        h.key("r")
        h.drag_doc(20.0, 20.0, 70.0, 50.0)
        h.key("o")
        h.drag_doc(90.0, 20.0, 140.0, 70.0)
        self.assertEqual(int(h.vm.vars["obj_cnt"]), 2)

        # Duplicate selected (Ctrl+D)
        h.key("d", ctrl=1)
        self.assertEqual(int(h.vm.vars["obj_cnt"]), 3)
        self.assertEqual(int(h.get_list("obj_sel")[2]), 1)

        # Layer z-order down with '['
        self.assertEqual(int(h.get_list("obj_type")[2]), 2)
        h.key("[")
        self.assertEqual(int(h.get_list("obj_type")[1]), 2)
        self.assertEqual(int(h.get_list("obj_sel")[1]), 1)

        # Visibility & Lock via Layers tab
        w = float(h.vm.vars["w"])
        ix = w - 136.0
        tw = (136.0 - 10.0) * 0.5
        h.click_scr(ix + 10.0 + tw, 34.0)
        self.assertEqual(int(h.vm.vars["insp_tab"]), 1)

        # Lock top layer (index 2 -> first row ry = 67.0)
        h.click_scr(ix + 136.0 - 15.0, 74.0)
        self.assertEqual(int(h.get_list("obj_lock")[2]), 1)
        # Hide top layer (Eye button)
        h.click_scr(ix + 136.0 - 30.0, 74.0)
        self.assertEqual(int(h.get_list("obj_vis")[2]), 0)

        # Undo restores visibility, Redo hides again
        h.key("z", ctrl=1)
        self.assertEqual(int(h.get_list("obj_vis")[2]), 1)
        h.key("y", ctrl=1)
        self.assertEqual(int(h.get_list("obj_vis")[2]), 0)

        # Align Center H via Props tab + Copy/Paste
        h.click_scr(ix + 10.0, 34.0)
        h.key("v")
        h.click_doc(45.0, 35.0)
        h.key("c", ctrl=1)
        h.key("v", ctrl=1)
        self.assertEqual(int(h.vm.vars["obj_cnt"]), 4)

    def test_5_vec_format_roundtrip_and_vfs_demo(self) -> None:
        h = _VectorAppHarness(self.vector_ps)
        h.key("r")
        h.drag_doc(20.0, 20.0, 90.0, 70.0)
        h.key("p")
        h.drag_doc(110.0, 20.0, 170.0, 80.0)
        h.key("b")
        h.click_doc(30.0, 120.0)
        h.click_doc(80.0, 100.0)
        h.click_doc(130.0, 130.0)
        h.key("enter")
        h.key("t")
        h.click_doc(180.0, 110.0)
        for ch in "Logo":
            h.key(ch)
        h.key("enter")
        self.assertEqual(int(h.vm.vars["obj_cnt"]), 4)

        # Save via Ctrl+S inline prompt
        h.key("s", ctrl=1)
        h.key("enter")
        self.assertIn("/home/user/drawing.vec", h.vm.vfs)
        saved_vec = h.vm.vfs["/home/user/drawing.vec"]
        self.assertTrue(saved_vec.startswith("VEC1|"))

        # Load into fresh instance and verify round-trip
        h2 = _VectorAppHarness(
            self.vector_ps,
            arg="/home/user/drawing.vec",
            vfs_files={"/home/user/drawing.vec": saved_vec},
        )
        self.assertEqual(int(h2.vm.vars["obj_cnt"]), 4)
        self.assertEqual(h2.get_list("obj_txt")[3], "Logo")
        self.assertIn("Vector - drawing.vec", h2.vm.win_titles[-1])

        # Corrupt file protection: keeps existing doc intact
        h2.vm.vfs["/home/user/bad.vec"] = "NOT_VEC_DATA"
        h2.key("o", ctrl=1)
        for _ in range(30):
            h2.key("backspace")
        for ch in "/home/user/bad.vec":
            h2.key(ch)
        h2.key("enter")
        self.assertEqual(int(h2.vm.vars["obj_cnt"]), 4)
        self.assertIn("Invalid", str(h2.vm.vars["status_msg"]))

    def test_6_os_integration_launcher_poster_and_files_open_vec(self) -> None:
        vm = _InteractivePenVM(self.raw_proj_dict)
        vm.boot()

        # VFS has /bin/vector.ps, /home/user/poster.vec, /etc/apps.conf, /etc/assoc.conf
        self.assertEqual(vm.vfs_read("/etc/assoc.conf")[1], ".vec=/bin/vector.ps")
        err_apps, apps_conf = vm.vfs_read("/etc/apps.conf")
        self.assertEqual(err_apps, 0)
        self.assertIn("/bin/vector.ps|Vector|vector", apps_conf)

        err_poster, poster_data = vm.vfs_read("/home/user/poster.vec")
        self.assertEqual(err_poster, 0)
        self.assertTrue(poster_data.startswith("VEC1|"))

        # Built-in poster.vec loads cleanly in Vector and emits gfx.tri calls
        hp = _VectorAppHarness(
            self.vector_ps,
            arg="/home/user/poster.vec",
            vfs_files={"/home/user/poster.vec": poster_data},
        )
        self.assertGreaterEqual(int(hp.vm.vars["obj_cnt"]), 7)
        self.assertGreaterEqual(len(hp.vm.tris), 24)
        hp_min = _VectorAppHarness(
            self.vector_min_ps,
            arg="/home/user/poster.vec",
            vfs_files={"/home/user/poster.vec": poster_data},
        )
        self.assertGreaterEqual(len(hp_min.vm.tris), 24)

        # Session App Launcher includes Vector with icon="vector" (ICON_VECTOR = 6)
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.broadcast("wm:refresh_launcher", targets_filter=("Session",))
        lnch_labels = list(vm.target_lists["Session"]["LNCH_LABELS"])
        lnch_icons = list(vm.target_lists["Session"]["LNCH_ICONS"])
        self.assertIn("Vector", lnch_labels)
        v_idx = lnch_labels.index("Vector")
        self.assertEqual(lnch_icons[v_idx], "vector")
        self.assertEqual(ICON_VECTOR, 6)

        # Files opens /home/user/poster.vec in /bin/vector.ps via Shift+click (row 0='..', 1='examples', 2='poster.vec')
        vm.run_shell("files")
        vm.broadcast("os:draw", targets_filter=("Session",))
        vm.broadcast("os:draw", targets_filter=("Runtime",))

        files_slot = vm.stage_lists["WIN_APP"].index("app1") + 1
        win_x = float(vm.stage_lists["WIN_X"][files_slot - 1])
        win_y = float(vm.stage_lists["WIN_Y"][files_slot - 1])
        poster_row = 2  # "..", "examples", "poster.vec", "readme.txt"
        row_scr_x = win_x + 80.0
        row_scr_y = win_y + 20.0 + 47.0 + poster_row * 18.0 + 9.0
        vm.mouse_pos_x = row_scr_x - 320.0
        vm.mouse_pos_y = 180.0 - row_scr_y
        vm.mouse_is_down = True
        vm.pressed_keys = {"shift"}
        vm.broadcast("os:input", targets_filter=("Input",))
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.broadcast("os:tick", targets_filter=("Runtime",))
        vm.mouse_is_down = False
        vm.pressed_keys.clear()
        vm.broadcast("os:input", targets_filter=("Input",))
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.broadcast("os:tick", targets_filter=("Runtime",))

        self.assertIn("app2", vm.stage_lists["WIN_APP"])
        vec_slot = vm.stage_lists["WIN_APP"].index("app2") + 1
        self.assertEqual(vm.stage_lists["WIN_TITLE"][vec_slot - 1], "Vector - poster.vec")
        self.assertEqual(vm.target_lists["Runtime"]["PROC_ARG"][2], "/home/user/poster.vec")

    def test_7_arrow_tip_and_drag_resize_stability(self) -> None:
        h = _VectorAppHarness(self.vector_ps)

        # 1) Arrow shaft must stop strictly behind arrowhead tip at 400% zoom (no protruding cap)
        h.key("l")
        h.drag_doc(40.0, 50.0, 140.0, 70.0)
        h.vm.vars["cam_zoom"] = 4.0
        h.vm.vars["cam_zoom_tgt"] = 4.0
        h.draw()
        # tris[0] = arrowhead on canvas, tris[1] = Select cursor glyph on left rail
        self.assertEqual(len(h.vm.tris), 2)
        tip_x, tip_y = float(h.vm.tris[0][0]), float(h.vm.tris[0][1])
        # Find the shaft line (drawn with st_w = 2 * 4 = 8.0)
        shafts = [d for d in h.vm.draws if d[0] == "LINE" and float(d[5]) >= 7.5]
        self.assertEqual(len(shafts), 1)
        end_x, end_y = float(shafts[0][3]), float(shafts[0][4])
        dist_to_tip = math.hypot(tip_x - end_x, tip_y - end_y)
        self.assertGreater(dist_to_tip, 4.0)  # strictly behind tip by > st_w * 0.5

        # Reset zoom for rect resize & center-snap tests
        h.vm.vars["cam_zoom"] = 1.0
        h.vm.vars["cam_zoom_tgt"] = 1.0
        h.key("r")
        h.drag_doc(20.0, 20.0, 80.0, 60.0)
        h.key("v")
        h.click_doc(50.0, 40.0)

        # 2) Multi-frame handle resize stability (stationary held mouse must produce zero oscillation)
        sx_se, sy_se = h.doc_to_scr(80.0, 60.0)
        sx_dst, sy_dst = h.doc_to_scr(115.0, 95.0)
        h.step(mx=sx_se, my=sy_se, mclick=1, mdown=1)
        h.draw()
        h.step(mx=sx_dst, my=sy_dst, mdown=1)
        h.draw()
        w0 = float(h.get_list("obj_w")[1])
        h0 = float(h.get_list("obj_h")[1])
        for _ in range(5):
            h.step(mx=sx_dst, my=sy_dst, mdown=1)
            h.draw()
            self.assertAlmostEqual(float(h.get_list("obj_w")[1]), w0, places=4)
            self.assertAlmostEqual(float(h.get_list("obj_h")[1]), h0, places=4)
        h.step(mx=sx_dst, my=sy_dst, mdown=0, mrelease=1)
        h.draw()

        # 3) Multi-frame center-snap move stability (held near artboard center 160,100 must not jitter)
        cx_obj = float(h.get_list("obj_x")[1]) + float(h.get_list("obj_w")[1]) * 0.5
        cy_obj = float(h.get_list("obj_y")[1]) + float(h.get_list("obj_h")[1]) * 0.5
        sx_pick, sy_pick = h.doc_to_scr(cx_obj, cy_obj)
        sx_near_ctr, sy_near_ctr = h.doc_to_scr(162.0, 102.0)  # within 4px snap zone of (160, 100)
        h.step(mx=sx_pick, my=sy_pick, mclick=1, mdown=1)
        h.draw()
        h.step(mx=sx_near_ctr, my=sy_near_ctr, mdown=1)
        h.draw()
        self.assertEqual(int(h.vm.vars["guide_cx"]), 1)
        self.assertEqual(int(h.vm.vars["guide_cy"]), 1)
        x_snap = float(h.get_list("obj_x")[1])
        y_snap = float(h.get_list("obj_y")[1])
        for _ in range(5):
            h.step(mx=sx_near_ctr, my=sy_near_ctr, mdown=1)
            h.draw()
            self.assertEqual(int(h.vm.vars["guide_cx"]), 1)
            self.assertEqual(int(h.vm.vars["guide_cy"]), 1)
            self.assertAlmostEqual(float(h.get_list("obj_x")[1]), x_snap, places=4)
            self.assertAlmostEqual(float(h.get_list("obj_y")[1]), y_snap, places=4)
        h.step(mx=sx_near_ctr, my=sy_near_ctr, mdown=0, mrelease=1)
        h.draw()


if __name__ == "__main__":
    unittest.main()

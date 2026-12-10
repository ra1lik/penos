"""Real Scratch-block tests for PenOS v0.6.52: bottom-anchored Terminal, partial-line Editor/Files, and Gfx clipping."""
from __future__ import annotations

import math
import os
import tempfile
import unittest

from build import build_penos
from penos.config import (
    DL_CLIP_POP,
    DL_CLIP_PUSH,
    DL_TEXT,
    ED_BAR_H,
    ED_LINE_H,
    FM_BAR_H,
    FM_ROW_H,
    HALF_H,
    HALF_W,
    OS_VERSION,
    TTY_LINE_H,
    TTY_PAD_Y,
)
from sb3gen import validate_project
from tests.test_v065 import _MiniScratchVM


class _PenMiniScratchVM(_MiniScratchVM):
    """_MiniScratchVM extended with Pen, Motion, and Costume blocks for Gfx testing."""

    def __init__(self, proj_dict: dict) -> None:
        super().__init__(proj_dict)
        self.pen_is_down = False
        self.pen_x = 0.0
        self.pen_y = 0.0
        self.pen_size = 1.0
        self.pen_color = 0
        self.costume_idx: dict[str, int] = {}
        self.costume_names: dict[str, list[str]] = {}
        for tname, tgt in self.targets.items():
            names = [c["name"] for c in tgt.get("costumes", [])]
            self.costume_names[tname] = names
            self.costume_idx[tname] = 1
        self.strokes: list[tuple[float, float, float, float, float]] = []

    def _eval_block(self, tname: str, bid: str, params: dict[str, object]) -> object:
        blks = self.targets[tname]["blocks"]
        blk = blks[bid]
        op = blk["opcode"]
        flds = blk.get("fields", {})
        if op == "looks_costume":
            return flds.get("COSTUME", [""])[0]
        if op == "looks_costumenumbername":
            if flds.get("NUMBER_NAME", ["number"])[0] == "number":
                return self.costume_idx.get(tname, 1)
            names = self.costume_names.get(tname, [])
            idx = self.costume_idx.get(tname, 1) - 1
            return names[idx] if 0 <= idx < len(names) else ""
        if op == "operator_mathop":
            fn = flds["OPERATOR"][0]
            x = self._num(self._eval(tname, blk["inputs"]["NUM"], params))
            if fn == "sin":
                return math.sin(math.radians(x))
            if fn == "cos":
                return math.cos(math.radians(x))
        return super()._eval_block(tname, bid, params)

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
                self.strokes.append((self.pen_x, self.pen_y, self.pen_x, self.pen_y, self.pen_size))
            elif op == "pen_setPenColorToColor":
                self.pen_color = self._eval(tname, inps["COLOR"], params)
            elif op == "pen_setPenSizeTo":
                self.pen_size = self._num(self._eval(tname, inps["SIZE"], params))
            elif op == "motion_gotoxy":
                nx = self._num(self._eval(tname, inps["X"], params))
                ny = self._num(self._eval(tname, inps["Y"], params))
                if self.pen_is_down:
                    self.strokes.append((self.pen_x, self.pen_y, nx, ny, self.pen_size))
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
                    cparams = {}
                    for aid, aname in arg_defs:
                        cparams[aname] = self._eval(tname, inps[aid], params) if aid in inps else ""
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


def _collect_dl_texts(vm: _MiniScratchVM) -> list[tuple[str, float, float]]:
    ops = vm.stage_lists["DL_OP"]
    xs = vm.stage_lists["DL_X"]
    ys = vm.stage_lists["DL_Y"]
    strs = vm.stage_lists["DL_STR"]
    out: list[tuple[str, float, float]] = []
    for op, x, y, s in zip(ops, xs, ys, strs):
        if int(op) == DL_TEXT:
            out.append((str(s), float(x), float(y)))
    return out


def _clear_dl(vm: _MiniScratchVM) -> None:
    for lname in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
        vm.stage_lists[lname].clear()


class V0652SmoothRenderTests(unittest.TestCase):
    def test_version_and_terminal_bottom_anchor_on_non_multiple_resize(self) -> None:
        self.assertEqual(OS_VERSION, "0.6.71")
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            validate_project(proj_dict)
            vm = _PenMiniScratchVM(proj_dict)
            vm.boot()

            # Fill Terminal with 25 lines (more than fits in a ~190-210px window)
            vm.stage_lists["TTY_LINES"] = [f"line_{i:02d}" for i in range(1, 26)]
            vm.stage_lists["TTY_COLORS"] = [0xEAE6F0] * 25
            vm.stage_vars["os_mode"] = "gui"
            vm.stage_vars["vp_app"] = "term"
            vm.stage_vars["vp_x"] = 26
            vm.stage_vars["vp_y"] = 42
            vm.stage_vars["vp_w"] = 340
            vm.stage_vars["vp_focused"] = 1
            vm.stage_vars["vp_dirty"] = 2
            vm.stage_vars["tty_scroll"] = 0

            # Test multiple heights not divisible by TTY_LINE_H (15):
            # avail_h = vp_h - 12 -> 182 (12 rows, rem 2), 185 (rem 5), 191 (rem 11), 194 (rem 14), 197 (13 rows, rem 2)
            expected_bottom_dist_in = TTY_PAD_Y + TTY_LINE_H  # 21 px from vp_y + vp_h
            expected_bottom_dist_last_out = TTY_PAD_Y + 2 * TTY_LINE_H  # 36 px from vp_y + vp_h
            vp_y = 42

            for vp_h in (194, 197, 203, 206, 209):
                _clear_dl(vm)
                vm.stage_vars["vp_h"] = vp_h
                vm.broadcast("app:draw", targets_filter=("Shell",))

                texts = _collect_dl_texts(vm)
                prompt_hits = [t for t in texts if t[0].startswith("user@penos:")]
                last_out_hits = [t for t in texts if t[0] == "line_25"]
                self.assertEqual(len(prompt_hits), 1, f"Missing prompt at vp_h={vp_h}")
                self.assertEqual(len(last_out_hits), 1, f"Missing line_25 at vp_h={vp_h}")

                bottom_edge = vp_y + vp_h
                self.assertAlmostEqual(bottom_edge - prompt_hits[0][2], expected_bottom_dist_in)
                self.assertAlmostEqual(bottom_edge - last_out_hits[0][2], expected_bottom_dist_last_out)

                # Top partially visible line (above vp_y + TTY_PAD_Y, even partially above vp_y) must be in DL
                out_ys = [t[2] for t in texts if t[0].startswith("line_")]
                self.assertLess(min(out_ys), vp_y + TTY_PAD_Y)

            # Specifically verify vp_h=206 (avail_h=194, tty_out_rows=11) includes 2nd peek line (y = vp_y - 10)
            _clear_dl(vm)
            vm.stage_vars["vp_h"] = 206
            vm.broadcast("app:draw", targets_filter=("Shell",))
            texts_206 = _collect_dl_texts(vm)
            top_line_206 = min((t for t in texts_206 if t[0].startswith("line_")), key=lambda t: t[2])
            self.assertLess(top_line_206[2], vp_y)  # partially above clip_y0 -> smoothly clipped by Gfx

            # During animation (vp_anim=1), tty_scroll must NOT be clamped/zeroed
            vm.stage_vars["tty_scroll"] = 10
            vm.stage_vars["vp_anim"] = 1
            vm.stage_vars["vp_h"] = 450  # larger than all 25 lines
            _clear_dl(vm)
            vm.broadcast("app:draw", targets_filter=("Shell",))
            self.assertEqual(int(vm.stage_vars["tty_scroll"]), 10)

            # Short buffer fits -> top-anchored
            vm.stage_vars["vp_anim"] = 0
            vm.stage_lists["TTY_LINES"] = ["motd_1", "motd_2"]
            vm.stage_lists["TTY_COLORS"] = [0xEAE6F0, 0xEAE6F0]
            vm.stage_vars["vp_h"] = 194
            _clear_dl(vm)
            vm.broadcast("app:draw", targets_filter=("Shell",))
            short_texts = _collect_dl_texts(vm)
            motd1 = next(t for t in short_texts if t[0] == "motd_1")
            self.assertAlmostEqual(motd1[2], vp_y + TTY_PAD_Y)

            # Live Maximize animation through Session preserves tty_scroll across intermediate frames
            vm.stage_lists["TTY_LINES"] = [f"line_{i:02d}" for i in range(1, 20)]
            vm.stage_lists["TTY_COLORS"] = [0xEAE6F0] * 19
            vm.run_shell("pkg install desktop")
            vm.run_shell("startx desktop")
            vm.timer_val = 2.0
            vm.broadcast("os:draw", targets_filter=("Session",))  # finish open anim
            vm.stage_vars["tty_scroll"] = 5
            t_slot = vm.stage_lists["WIN_APP"].index("term") + 1
            # Click Maximize pill on Terminal window
            vm.stage_vars["ms_pressed"] = 1
            vm.stage_vars["ms_x"] = float(vm.stage_lists["WIN_X"][t_slot - 1]) + float(vm.stage_lists["WIN_W"][t_slot - 1]) - 35
            vm.stage_vars["ms_y"] = float(vm.stage_lists["WIN_Y"][t_slot - 1]) + 10
            vm.broadcast("os:wm_tick", targets_filter=("Session",))
            vm.stage_vars["ms_pressed"] = 0
            vm.timer_val = 2.08  # mid-Maximize frame
            _clear_dl(vm)
            vm.broadcast("os:draw", targets_filter=("Session",))
            self.assertEqual(int(vm.stage_vars["vp_anim"]), 0)  # restored after wm_draw_win_live
            self.assertEqual(int(vm.stage_vars["tty_scroll"]), 5)  # NOT clamped during live frame!

    def test_editor_files_partial_bottom_row_emitted_and_gfx_renders_clipped_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _PenMiniScratchVM(proj_dict)
            vm.boot()

            # 1) Editor at height not divisible by ED_LINE_H (15):
            # vp_h = 180 -> floor((180 - 24 - 6)/15) = 10 full rows, ceil((180 - 24 - 3)/15) = 11 rows!
            # Row 10 (11th line, "ed_line_11") starts at vp_y + 27 + 10*15 = vp_y + 177 (3px visible inside 180)
            vm.target_lists["Editor"]["ED_LINES"] = [f"ed_line_{i:02d}" for i in range(1, 30)]
            vm.target_vars["Editor"]["ed_scroll"] = 0
            vm.target_vars["Editor"]["ed_cur_line"] = 1
            vm.stage_vars["os_mode"] = "gui"
            vm.stage_vars["vp_app"] = "edit"
            vm.stage_vars["vp_x"] = 20
            vm.stage_vars["vp_y"] = 30
            vm.stage_vars["vp_w"] = 340
            vm.stage_vars["vp_h"] = 180
            vm.stage_vars["vp_dirty"] = 2
            _clear_dl(vm)
            vm.broadcast("app:draw", targets_filter=("Editor",))

            ed_texts = _collect_dl_texts(vm)
            self.assertEqual(int(vm.target_vars["Editor"]["ed_vis"]), 10)
            self.assertTrue(any(t[0] == "ed_line_10" for t in ed_texts))
            partial_ed = [t for t in ed_texts if t[0] == "ed_line_11"]
            self.assertEqual(len(partial_ed), 1)
            self.assertAlmostEqual(partial_ed[0][2], 30 + ED_BAR_H + 3 + 10 * ED_LINE_H + 2)
            # Scroll logic still uses vis_full=10 -> ed_sb_max = 29 - 10 = 19
            self.assertEqual(int(vm.target_vars["Editor"]["ed_sb_max"]), 19)

            # Even if ed_scroll > ed_sb_max during animation, ed_scroll stays untouched & thumb stays clamped
            vm.target_vars["Editor"]["ed_scroll"] = 25
            _clear_dl(vm)
            vm.broadcast("app:draw", targets_filter=("Editor",))
            self.assertEqual(int(vm.target_vars["Editor"]["ed_scroll"]), 25)
            ed_sb_y = float(vm.target_vars["Editor"]["ed_sb_y"])
            ed_sb_span = float(vm.target_vars["Editor"]["ed_sb_span"])
            ed_sb_ty = float(vm.target_vars["Editor"]["ed_sb_ty"])
            self.assertLessEqual(ed_sb_ty, ed_sb_y + ed_sb_span)

            # 2) Files (directory mode and file viewer mode) at vp_h = 198:
            # floor((198 - 24 - 8)/18) = 9 full rows, ceil((198 - 24 - 4)/18) = 10 rows!
            vm.target_vars["Files"]["fm_mode"] = 0
            vm.target_vars["Files"]["fm_status"] = ""
            vm.target_vars["Files"]["fm_scroll"] = 0
            vm.target_vars["Files"]["fm_sel"] = 1
            vm.target_lists["Files"]["FM_IDS"] = list(range(10, 30))
            vm.target_lists["Files"]["FM_NAMES"] = [f"file_{i:02d}.txt" for i in range(1, 21)]
            vm.target_lists["Files"]["FM_TYPES"] = ["f"] * 20
            vm.target_lists["Files"]["FM_SIZES"] = ["12 B"] * 20
            vm.stage_vars["vp_app"] = "files"
            vm.stage_vars["vp_x"] = 50
            vm.stage_vars["vp_y"] = 40
            vm.stage_vars["vp_w"] = 320
            vm.stage_vars["vp_h"] = 198
            _clear_dl(vm)
            vm.broadcast("app:draw", targets_filter=("Files",))

            fm_texts = _collect_dl_texts(vm)
            self.assertEqual(int(vm.target_vars["Files"]["fm_vis"]), 9)
            partial_fm = [t for t in fm_texts if t[0] == "file_10.txt"]
            self.assertEqual(len(partial_fm), 1)
            self.assertAlmostEqual(partial_fm[0][2], 40 + FM_BAR_H + 4 + 9 * FM_ROW_H + 3)
            self.assertEqual(int(vm.target_vars["Files"]["fm_sb_max"]), 11)

            # File viewer mode in Files (fm_mode=1)
            vm.target_vars["Files"]["fm_mode"] = 1
            vm.target_lists["Files"]["FM_LINES"] = [f"view_{i:02d}" for i in range(1, 21)]
            _clear_dl(vm)
            vm.broadcast("app:draw", targets_filter=("Files",))
            fv_texts = _collect_dl_texts(vm)
            self.assertTrue(any(t[0] == "view_10" for t in fv_texts))

            # 3) Verify Gfx executes real Scratch blocks for partially clipped text without discarding it!
            vm.broadcast("os:init_core", targets_filter=("Gfx",))
            # Bottom-clipped line: clip [20, 30, 340, 180] -> clip_y1 = 210, text y = 205 (size=11)
            _clear_dl(vm)
            vm.stage_lists["DL_OP"] = [DL_CLIP_PUSH, DL_TEXT, DL_CLIP_POP]
            vm.stage_lists["DL_X"] = [20, 54, 0]
            vm.stage_lists["DL_Y"] = [30, 205, 0]
            vm.stage_lists["DL_W"] = [340, 11, 0]
            vm.stage_lists["DL_H"] = [180, 0, 0]
            vm.stage_lists["DL_P1"] = [0, 0xEAE6F0, 0]
            vm.stage_lists["DL_P2"] = [0, 1, 0]
            vm.stage_lists["DL_STR"] = ["", "HELLO", ""]
            vm.strokes.clear()
            vm.broadcast("gfx:flush", targets_filter=("Gfx",))
            self.assertGreater(len(vm.strokes), 0, "Gfx dropped bottom-partially-clipped text")
            for sx0, sy0, sx1, sy1, psize in vm.strokes:
                r = psize * 0.5
                # Convert Scratch stage coords back to screen coords
                for px, py in ((sx0 + HALF_W, HALF_H - sy0), (sx1 + HALF_W, HALF_H - sy1)):
                    self.assertGreaterEqual(px - r, 20.0 - 1e-6)
                    self.assertLessEqual(px + r, 360.0 + 1e-6)
                    self.assertGreaterEqual(py - r, 30.0 - 1e-6)
                    self.assertLessEqual(py + r, 210.0 + 1e-6)

            # Top-clipped line: clip_y0 = 42, text y = 34 (size=12 -> y=34..48, bottom 6px visible inside >=42)
            _clear_dl(vm)
            vm.stage_lists["DL_OP"] = [DL_CLIP_PUSH, DL_TEXT, DL_CLIP_POP]
            vm.stage_lists["DL_X"] = [26, 34, 0]
            vm.stage_lists["DL_Y"] = [42, 34, 0]
            vm.stage_lists["DL_W"] = [340, 12, 0]
            vm.stage_lists["DL_H"] = [194, 0, 0]
            vm.stage_lists["DL_P1"] = [0, 0xEAE6F0, 0]
            vm.stage_lists["DL_P2"] = [0, 1, 0]
            vm.stage_lists["DL_STR"] = ["", "HELLO", ""]
            vm.strokes.clear()
            vm.broadcast("gfx:flush", targets_filter=("Gfx",))
            self.assertGreater(len(vm.strokes), 0, "Gfx dropped top-partially-clipped text")
            for sx0, sy0, sx1, sy1, psize in vm.strokes:
                r = psize * 0.5
                for px, py in ((sx0 + HALF_W, HALF_H - sy0), (sx1 + HALF_W, HALF_H - sy1)):
                    self.assertGreaterEqual(py - r, 42.0 - 1e-6)
                    self.assertLessEqual(py + r, 236.0 + 1e-6)


if __name__ == "__main__":
    unittest.main()

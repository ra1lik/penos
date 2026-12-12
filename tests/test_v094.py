"""RefPenScriptVM tests for PenOS v0.9.4 Editor UX enhancements."""
from __future__ import annotations

import unittest

from penos.config import OS_VERSION
from tests.test_py2ps import RefPenScriptVM
from tools.py2ps import compile_file


class V094EditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ed_min_ps, _ = compile_file("examples/editor.py", minify=True)
        cls.ed_raw_ps, _ = compile_file("examples/editor.py", minify=False)

    def _new_vm(
        self,
        text: str = "",
        path: str = "/home/user/doc.txt",
        minify: bool = False,
        dblclick_ms: str = "",
        w: int = 400,
        h: int = 250,
    ) -> RefPenScriptVM:
        ps = self.ed_min_ps if minify else self.ed_raw_ps
        vm = RefPenScriptVM(ps)
        vm.vars["w"] = w
        vm.vars["h"] = h
        vm.vars["focused"] = 1
        vm.vars["dt"] = 0.016
        if dblclick_ms != "":
            vm.cfg["dblclick_ms"] = dblclick_ms
        if path != "":
            vm.vfs[path] = text
            vm.vars["arg"] = path
        vm.run("init")
        return vm

    @staticmethod
    def _send_key(vm: RefPenScriptVM, k: str, ctrl: int = 0, shift: int = 0) -> None:
        vm.vars["key"] = k
        vm.vars["ctrl"] = ctrl
        vm.vars["shift"] = shift
        vm.run("tick")
        vm.vars["key"] = ""
        vm.vars["ctrl"] = 0
        vm.vars["shift"] = 0

    @staticmethod
    def _click(vm: RefPenScriptVM, mx: float, my: float, t: float, release: bool = True, mshift: int = 0) -> None:
        vm.vars["time"] = t
        vm.vars["mx"] = mx
        vm.vars["my"] = my
        if mshift == 1:
            vm.vars["mshift"] = 1
            vm.vars["mclick"] = 0
        else:
            vm.vars["mclick"] = 1
            vm.vars["mshift"] = 0
        vm.vars["mdown"] = 1
        vm.run("tick")
        vm.vars["mclick"] = 0
        vm.vars["mshift"] = 0
        if release:
            vm.vars["mdown"] = 0
            vm.vars["mrelease"] = 1
            vm.run("tick")
            vm.vars["mrelease"] = 0

    def test_1_triple_click_word_line_drag_shift_click_and_dblclick_cfg(self) -> None:
        self.assertEqual(OS_VERSION, "0.9.7")
        # Use custom dblclick_ms = "250" (0.25s) and verify both minified & unminified compile cleanly
        vm = self._new_vm("one two three\nsecond line here\nthird line", dblclick_ms="250")
        self.assertAlmostEqual(float(vm.vars["dbl_s"]), 0.25, places=3)

        # A) Triple click on line 0 selects entire line 0 ("one two three")
        # Row 0 y=45, col 5 ("two") x=32 + 5*8 = 72
        self._click(vm, 72, 45, 1.0)
        self._click(vm, 72, 45, 1.15)
        self._click(vm, 72, 45, 1.30)
        self._send_key(vm, "c", ctrl=1)
        self.assertEqual(vm.clipboard, "one two three")

        # 4th rapid click cycles 3 -> 1 (single cursor placement, clears selection)
        self._click(vm, 72, 45, 1.42)
        self.assertEqual(int(vm.vars["sel_active"]), 0)

        # B) Double-click + drag selects by word boundaries keeping initial word anchored
        # Wait > 0.25s so click counter resets, double-click on "two" (col 5, x=72) and keep mdown=1
        self._click(vm, 72, 45, 2.0)
        self._click(vm, 72, 45, 2.15, release=False)
        # Drag forward onto "three" (col 10, x = 32 + 10*8 = 112)
        vm.vars["mx"] = 112
        vm.vars["my"] = 45
        vm.vars["mdown"] = 1
        vm.run("tick")
        self._send_key(vm, "c", ctrl=1)
        self.assertEqual(vm.clipboard, "two three")

        # Drag backward onto "one" (col 1, x = 32 + 1*8 = 40) -> selects "one two"
        vm.vars["mx"] = 40
        vm.vars["my"] = 45
        vm.run("tick")
        vm.vars["mdown"] = 0
        vm.vars["mrelease"] = 1
        vm.run("tick")
        vm.vars["mrelease"] = 0
        self._send_key(vm, "c", ctrl=1)
        self.assertEqual(vm.clipboard, "one two")

        # C) Triple-click + drag selects whole lines
        self._click(vm, 48, 45, 3.0)
        self._click(vm, 48, 45, 3.10)
        self._click(vm, 48, 45, 3.20, release=False)
        # Drag down to row 1 (y = 41 + 15 + 4 = 60)
        vm.vars["mx"] = 40
        vm.vars["my"] = 60
        vm.vars["mdown"] = 1
        vm.run("tick")
        vm.vars["mdown"] = 0
        vm.vars["mrelease"] = 1
        vm.run("tick")
        vm.vars["mrelease"] = 0
        self._send_key(vm, "c", ctrl=1)
        self.assertEqual(vm.clipboard, "one two three\nsecond line here")

        # D) Shift+click via inp.mshift == 1 extends selection from cursor
        self._click(vm, 32, 45, 4.0)  # cursor at (0, 0)
        self._click(vm, 88, 45, 4.5, mshift=1)  # col 7 (32 + 7*8 = 88) -> "one two"
        self._send_key(vm, "c", ctrl=1)
        self.assertEqual(vm.clipboard, "one two")

    def test_2_word_navigation_and_deletion(self) -> None:
        vm = self._new_vm("alpha, beta_2  gamma")
        # Cursor starts at (0, 0)
        self._send_key(vm, "right", ctrl=1)
        self.assertEqual(int(vm.vars["cur_c"]), 5)  # after "alpha"
        self._send_key(vm, "right", ctrl=1)
        self.assertEqual(int(vm.vars["cur_c"]), 13)  # after "beta_2"

        # Ctrl+Shift+Right selects "  gamma" (13..20)
        self._send_key(vm, "right", ctrl=1, shift=1)
        self.assertEqual(int(vm.vars["cur_c"]), 20)
        self._send_key(vm, "c", ctrl=1)
        self.assertEqual(vm.clipboard, "  gamma")

        # Clear selection by Ctrl+Left -> jumps to start of "gamma" (15)
        self._send_key(vm, "left", ctrl=1)
        self.assertEqual(int(vm.vars["cur_c"]), 15)

        # Ctrl+Shift+Left selects "beta_2  " (7..15)
        self._send_key(vm, "left", ctrl=1, shift=1)
        self.assertEqual(int(vm.vars["cur_c"]), 7)
        self._send_key(vm, "c", ctrl=1)
        self.assertEqual(vm.clipboard, "beta_2  ")

        # Ctrl+Backspace with active selection deletes only the selection
        self._send_key(vm, "backspace", ctrl=1)
        self._send_key(vm, "s", ctrl=1)
        self.assertEqual(vm.vfs["/home/user/doc.txt"], "alpha, gamma")

        # Ctrl+Backspace without selection deletes previous word/punct (", ")
        # Cursor is at col 7 ("alpha, |gamma")
        self._send_key(vm, "backspace", ctrl=1)
        self._send_key(vm, "s", ctrl=1)
        self.assertEqual(vm.vfs["/home/user/doc.txt"], "gamma")

        # Ctrl+Delete deletes next word ("gamma")
        self._send_key(vm, "delete", ctrl=1)
        self._send_key(vm, "s", ctrl=1)
        self.assertEqual(vm.vfs["/home/user/doc.txt"], "")

    def test_3_undo_redo_and_modified_state(self) -> None:
        vm = self._new_vm("hi", minify=True)
        # Move to end of line and type "!!"
        self._send_key(vm, "right")
        self._send_key(vm, "right")
        self._send_key(vm, "!")
        self._send_key(vm, "!")
        self._send_key(vm, "a", ctrl=1)
        self._send_key(vm, "c", ctrl=1)
        self.assertEqual(vm.clipboard, "hi!!")

        # First Ctrl+Z -> "hi!" (still modified)
        self._send_key(vm, "z", ctrl=1)
        self._send_key(vm, "a", ctrl=1)
        self._send_key(vm, "c", ctrl=1)
        self.assertEqual(vm.clipboard, "hi!")

        # Second Ctrl+Z -> back to original "hi", modified resets to 0
        self._send_key(vm, "z", ctrl=1)
        self._send_key(vm, "a", ctrl=1)
        self._send_key(vm, "c", ctrl=1)
        self.assertEqual(vm.clipboard, "hi")
        self.assertFalse(vm.win_titles[-1].startswith("Editor: *"))

        # Ctrl+Y -> redoes to "hi!" and sets modified back
        self._send_key(vm, "y", ctrl=1)
        self._send_key(vm, "a", ctrl=1)
        self._send_key(vm, "c", ctrl=1)
        self.assertEqual(vm.clipboard, "hi!")
        self.assertTrue(vm.win_titles[-1].startswith("Editor: *"))

        # Deselect to end, then new edit after undo clears redo branch
        self._send_key(vm, "right")
        self._send_key(vm, "?")
        self._send_key(vm, "y", ctrl=1)  # redo must be empty now
        self._send_key(vm, "a", ctrl=1)
        self._send_key(vm, "c", ctrl=1)
        self.assertEqual(vm.clipboard, "hi!?")

        # Verify bounded history (32 states max)
        for _ in range(36):
            self._send_key(vm, "right")
            self._send_key(vm, "x")
        undo_steps = 0
        for _ in range(40):
            self._send_key(vm, "z", ctrl=1)
            if vm.clipboard != "":
                undo_steps += 1
        self._send_key(vm, "a", ctrl=1)
        self._send_key(vm, "c", ctrl=1)
        self.assertEqual(len(vm.clipboard), len("hi!?") + 4)  # 36 - 32 = 4 chars remain

    def test_4_inline_find_wrap_not_found_and_close(self) -> None:
        vm = self._new_vm("alpha beta\ngamma alpha\ndelta")
        # Open Find with Ctrl+F
        self._send_key(vm, "f", ctrl=1)
        self.assertEqual(int(vm.vars["prompt_mode"]), 3)

        # Type "alpha" -> selects first match on line 0 (0..5)
        for ch in "alpha":
            self._send_key(vm, ch)
        self.assertEqual(int(vm.vars["cur_l"]), 0)
        self.assertEqual(int(vm.vars["cur_c"]), 5)
        self.assertEqual(int(vm.vars["sel_active"]), 1)

        # Enter -> jumps to second match on line 1 (6..11)
        self._send_key(vm, "enter")
        self.assertEqual(int(vm.vars["cur_l"]), 1)
        self.assertEqual(int(vm.vars["cur_c"]), 11)
        self.assertEqual(int(vm.vars["sel_ac"]), 6)

        # Enter -> wraps back to first match on line 0 (0..5)
        self._send_key(vm, "enter")
        self.assertEqual(int(vm.vars["cur_l"]), 0)
        self.assertEqual(int(vm.vars["cur_c"]), 5)
        self.assertEqual(int(vm.vars["sel_ac"]), 0)

        # Close via second Ctrl+F
        self._send_key(vm, "f", ctrl=1)
        self.assertEqual(int(vm.vars["prompt_mode"]), 0)

        # Re-open, type nonexistent query -> "Not found"
        self._send_key(vm, "f", ctrl=1)
        for ch in "zzz":
            self._send_key(vm, ch)
        self.assertEqual(vm.vars["status_msg"], "Not found")
        self.assertEqual(int(vm.vars["sel_active"]), 0)

        # Close by clicking in text area
        self._click(vm, 50, 50, 2.0)
        self.assertEqual(int(vm.vars["prompt_mode"]), 0)

        # Re-open and close via 'X' button (w - 22..w - 4, y=26..38)
        self._send_key(vm, "f", ctrl=1)
        self.assertEqual(int(vm.vars["prompt_mode"]), 3)
        vm.vars["mx"] = 385
        vm.vars["my"] = 31
        vm.vars["mclick"] = 1
        vm.run("tick")
        vm.run("draw")
        vm.vars["mclick"] = 0
        self.assertEqual(int(vm.vars["prompt_mode"]), 0)

    def test_5_horizontal_scroll_x(self) -> None:
        long_line = "0123456789" * 7  # 70 chars (> max_cols = 44 at w=400)
        vm = self._new_vm(long_line, w=400, h=250)
        self.assertEqual(int(vm.vars["scroll_x"]), 0)

        # Move right past max_cols (44) -> cur_c = 50 -> scroll_x > 0
        for _ in range(50):
            self._send_key(vm, "right")
        self.assertEqual(int(vm.vars["cur_c"]), 50)
        self.assertGreater(int(vm.vars["scroll_x"]), 0)
        self.assertEqual(int(vm.vars["scroll_x"]), 6)  # 50 - 44

        # Click at x = 32 + 4*8 = 64 -> col = scroll_x + 4 = 10
        self._click(vm, 64, 45, 2.0)
        self.assertEqual(int(vm.vars["cur_c"]), 10)

        # Move back to col 0 via Ctrl+Left -> scroll_x returns to 0
        self._send_key(vm, "left", ctrl=1)
        self.assertEqual(int(vm.vars["cur_c"]), 0)
        self.assertEqual(int(vm.vars["scroll_x"]), 0)

    def test_6_unsaved_open_confirmation(self) -> None:
        vm = self._new_vm("keep me")
        self._send_key(vm, "!")
        self.assertEqual(int(vm.vars["modified"]), 1)

        # Open button is slot 1: pad=6, gap=3, w=400 -> bw=53.28, x1 ~ 62..115, y=3..21
        # First click on Open requests confirmation and does NOT open prompt or clear text
        vm.vars["mx"] = 80
        vm.vars["my"] = 12
        vm.vars["mclick"] = 1
        vm.run("tick")
        vm.run("draw")
        vm.vars["mclick"] = 0
        self.assertEqual(int(vm.vars["prompt_mode"]), 0)
        self.assertGreater(float(vm.vars["open_confirm_t"]), 0.0)
        self.assertIn("Unsaved", str(vm.vars["status_msg"]))

        # Text must still be intact
        self._send_key(vm, "a", ctrl=1)
        self._send_key(vm, "c", ctrl=1)
        self.assertEqual(vm.clipboard, "!keep me")

        # Expire the 3s confirmation window -> clicking Open again asks once more
        for _ in range(35):
            vm.vars["dt"] = 0.1
            vm.run("tick")
        self.assertEqual(float(vm.vars["open_confirm_t"]), 0.0)
        vm.vars["mx"] = 80
        vm.vars["my"] = 12
        vm.vars["mclick"] = 1
        vm.run("tick")
        vm.run("draw")
        vm.vars["mclick"] = 0
        self.assertEqual(int(vm.vars["prompt_mode"]), 0)
        self.assertGreater(float(vm.vars["open_confirm_t"]), 0.0)

        # Second click on Open within 3s opens the Open prompt
        vm.vars["mx"] = 80
        vm.vars["my"] = 12
        vm.vars["mclick"] = 1
        vm.run("tick")
        vm.run("draw")
        vm.vars["mclick"] = 0
        self.assertEqual(int(vm.vars["prompt_mode"]), 1)


if __name__ == "__main__":
    unittest.main()

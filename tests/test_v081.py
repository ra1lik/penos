"""Real Scratch-block & RefPenScriptVM tests for PenOS v0.8.2."""
from __future__ import annotations

import os
import tempfile
import unittest

from build import build_penos
from penos.config import (
    DL_CLEAR,
    DL_FILL_RECT,
    DL_TEXT,
    KB_BACKSPACE,
    KB_CHAR,
    KB_DELETE,
    KB_LEFT,
    KB_RIGHT,
    OS_VERSION,
)
from tests.test_py2ps import RefPenScriptVM
from tests.test_v065 import _MiniScratchVM
from tools.py2ps import compile_file


class V081ReleaseTests(unittest.TestCase):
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

    def test_1_files_copy_paste_cut_and_ui_labels(self) -> None:
        files_ps, _ = compile_file("examples/files.py", minify=False)
        for bad_lbl in ('"CpF"', '"+Dir"', '"Ren"', '"Del"', '"Imp"', '"Ref"'):
            self.assertNotIn(bad_lbl, files_ps)
        for good_lbl in (
            '"Up"',
            '"Import"',
            '"Refresh"',
            '"New"',
            '"Copy"',
            '"Paste"',
            '"Rename"',
            '"Delete"',
            '"Open"',
            '"Edit"',
        ):
            self.assertIn(good_lbl, files_ps)

        files_min, _ = compile_file("examples/files.py", minify=True)
        fvm = RefPenScriptVM(files_min)
        fvm.vars["w"] = 384
        fvm.vars["h"] = 236
        fvm.vfs_dirs.update({"/home", "/home/user", "/home/user/sub"})
        fvm.vfs["/home/user/note.txt"] = "hello v081"
        fvm.run("init")

        def send_key(k: str, ctrl: int = 0) -> None:
            fvm.vars["key"] = k
            fvm.vars["ctrl"] = ctrl
            fvm.run("tick")
            fvm.vars["key"] = ""
            fvm.vars["ctrl"] = 0

        # Select note.txt (row 0 = "..", row 1 = "sub", row 2 = "note.txt")
        send_key("down")
        send_key("down")

        # Ctrl+C -> Ctrl+V creates note_copy.txt without prompt
        send_key("c", ctrl=1)
        self.assertEqual(fvm.clipboard, "/home/user/note.txt")
        send_key("v", ctrl=1)
        self.assertEqual(fvm.vfs.get("/home/user/note_copy.txt"), "hello v081")

        # Second Ctrl+V in same folder creates note_copy2.txt
        send_key("v", ctrl=1)
        self.assertEqual(fvm.vfs.get("/home/user/note_copy2.txt"), "hello v081")

        # Ctrl+X on note_copy2.txt, open sub/, Ctrl+V moves it into /home/user/sub/
        # After two pastes, sorted files in /home/user are note.txt, note_copy.txt, note_copy2.txt (idx 4)
        send_key("down")
        send_key("down")
        send_key("x", ctrl=1)
        # Navigate up to sub (idx 1) and enter it
        send_key("up")
        send_key("up")
        send_key("up")
        send_key("enter")
        send_key("v", ctrl=1)
        self.assertNotIn("/home/user/note_copy2.txt", fvm.vfs)
        self.assertEqual(fvm.vfs.get("/home/user/sub/note_copy2.txt"), "hello v081")

    def test_2_editor_static_cursor_dblclick_and_save_bar(self) -> None:
        # A) Static cursor on every frame in real Scratch Runtime (no strobing)
        vm = _MiniScratchVM(self.raw_proj_dict)
        vm.boot()
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.vfs_write("/home/user/doc.txt", "hello world_two end")
        vm.run_shell("edit /home/user/doc.txt")

        slot = vm.stage_lists["WIN_APP"].index("app1")
        vm.stage_vars["vp_app"] = "app1"
        vm.stage_vars["vp_x"] = vm.stage_lists["WIN_CX"][slot]
        vm.stage_vars["vp_y"] = vm.stage_lists["WIN_CY"][slot]
        vm.stage_vars["vp_w"] = vm.stage_lists["WIN_CW"][slot]
        vm.stage_vars["vp_h"] = vm.stage_lists["WIN_CH"][slot]
        vm.stage_vars["vp_focused"] = 1

        for frame in range(12):
            vm.stage_vars["os_dt"] = 0.6
            vm.broadcast("os:tick", targets_filter=("Runtime",))
            for lst in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
                vm.stage_lists[lst].clear()
            vm.broadcast("app:draw", targets_filter=("Runtime",))
            cursor_rects = [
                i
                for i, op in enumerate(vm.stage_lists["DL_OP"])
                if int(op) == DL_FILL_RECT
                and int(vm.stage_lists["DL_W"][i]) == 2
                and int(vm.stage_lists["DL_H"][i]) == 12
            ]
            self.assertGreaterEqual(
                len(cursor_rects), 1, f"Cursor missing on frame {frame}"
            )

        # B) Double-click word selection & Save inline bar Left/Right navigation
        ed_ps, _ = compile_file("examples/editor.py", minify=True)
        evm = RefPenScriptVM(ed_ps)
        evm.vars["w"] = 400
        evm.vars["h"] = 250
        evm.vfs["/home/user/words.txt"] = "alpha beta_word gamma"
        evm.vars["arg"] = "/home/user/words.txt"
        evm.run("init")

        # Click twice at col 8 ('beta_word' spans cols 6..15) within 0.2s
        # x = 32 + 8 * 8 = 96, y = 45 (row 0)
        for t in (1.0, 1.2):
            evm.vars["time"] = t
            evm.vars["mx"] = 96
            evm.vars["my"] = 45
            evm.vars["mclick"] = 1
            evm.run("tick")
            evm.vars["mclick"] = 0
            evm.vars["mrelease"] = 1
            evm.run("tick")
            evm.vars["mrelease"] = 0

        evm.vars["key"] = "c"
        evm.vars["ctrl"] = 1
        evm.run("tick")
        evm.vars["key"] = ""
        evm.vars["ctrl"] = 0
        self.assertEqual(evm.clipboard, "beta_word")

        # New untitled editor -> type "abc" -> Ctrl+S -> edit path with Left/Right -> Enter
        evm2 = RefPenScriptVM(ed_ps)
        evm2.vars["w"] = 400
        evm2.vars["h"] = 250
        evm2.run("init")

        def send_e(k: str, ctrl: int = 0) -> None:
            evm2.vars["key"] = k
            evm2.vars["ctrl"] = ctrl
            evm2.run("tick")
            evm2.vars["key"] = ""
            evm2.vars["ctrl"] = 0

        for ch in "abc":
            send_e(ch)
        send_e("s", ctrl=1)  # opens Save inline bar prefilled with "/home/user/"
        for ch in "foo.txt":
            send_e(ch)
        for _ in range(4):
            send_e("left")
        send_e("_")
        send_e("1")
        send_e("backspace")
        send_e("2")
        send_e("enter")
        self.assertEqual(evm2.vfs.get("/home/user/foo_2.txt"), "abc")

    def test_3_tty_strictly_bw_and_shell_cursor_navigation(self) -> None:
        vm = _MiniScratchVM(self.raw_proj_dict)
        vm.boot()

        self.assertEqual(OS_VERSION, "0.9.4")
        self.assertNotIn("cfg_tty_mono", vm.stage_vars)
        err, cfg_raw = vm.vfs_read("/etc/settings.cfg")
        self.assertEqual(err, 0)
        self.assertNotIn("tty_mono", cfg_raw)

        # Strictly B&W TTY (#000000 / #FFFFFF)
        vm.stage_vars["os_mode"] = "tty"
        vm.stage_vars["os_dirty"] = 2
        for lst in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
            vm.stage_lists[lst].clear()
        vm.broadcast("os:draw", targets_filter=("Shell",))

        clears = [
            int(vm.stage_lists["DL_P1"][i])
            for i, op in enumerate(vm.stage_lists["DL_OP"])
            if int(op) == DL_CLEAR
        ]
        self.assertEqual(clears, [0x000000])
        text_cols = {
            int(vm.stage_lists["DL_P1"][i])
            for i, op in enumerate(vm.stage_lists["DL_OP"])
            if int(op) == DL_TEXT
        }
        self.assertEqual(text_cols, {0xFFFFFF})

        # Shell cursor navigation: Left/Right, mid-line insert, Delete, Backspace, Ctrl+V
        def push_kb(evt_type: int, val: str = "", ctrl: int = 0) -> None:
            vm.stage_vars["kb_ctrl"] = ctrl
            vm.stage_lists["KB_EVT_TYPE"] = [evt_type]
            vm.stage_lists["KB_EVT_VAL"] = [val]
            vm.broadcast("os:tick", targets_filter=("Shell",))
            vm.stage_vars["kb_ctrl"] = 0

        for ch in "echo hllo":
            push_kb(KB_CHAR, ch)
        self.assertEqual(vm.target_vars["Shell"]["sh_input"], "echo hllo")
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 9)

        for _ in range(3):
            push_kb(KB_LEFT)
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 6)

        push_kb(KB_CHAR, "e")
        self.assertEqual(vm.target_vars["Shell"]["sh_input"], "echo hello")
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 7)

        push_kb(KB_LEFT)
        push_kb(KB_DELETE)
        self.assertEqual(vm.target_vars["Shell"]["sh_input"], "echo hllo")
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 6)

        vm.stage_vars["SYS_CLIPBOARD"] = "a"
        push_kb(KB_CHAR, "v", ctrl=1)
        self.assertEqual(vm.target_vars["Shell"]["sh_input"], "echo hallo")
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 7)

        push_kb(KB_BACKSPACE)
        self.assertEqual(vm.target_vars["Shell"]["sh_input"], "echo hllo")
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 6)

        # Verify tty_draw places cursor at sh_cursor (6) and shifts right by 3 chars on Right x3
        def draw_cursor_x() -> float:
            vm.stage_vars["os_dirty"] = 2
            for lst in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
                vm.stage_lists[lst].clear()
            vm.broadcast("os:draw", targets_filter=("Shell",))
            xs = [
                float(vm.stage_lists["DL_X"][i])
                for i, op in enumerate(vm.stage_lists["DL_OP"])
                if int(op) == DL_FILL_RECT
                and int(vm.stage_lists["DL_W"][i]) == 2
                and int(vm.stage_lists["DL_H"][i]) == 12
            ]
            self.assertEqual(len(xs), 1)
            return xs[0]

        cx_mid = draw_cursor_x()
        for _ in range(3):
            push_kb(KB_RIGHT)
        cx_end = draw_cursor_x()
        char_w = float(vm.target_vars["Shell"]["tty_char_w"])
        self.assertAlmostEqual(cx_end - cx_mid, 3.0 * char_w, places=3)


if __name__ == "__main__":
    unittest.main()

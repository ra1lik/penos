"""Tests for PenOS v0.9.6: Input Esc/Home/End, Session gestures & hotkeys, Shell shortcuts/autocomplete, Editor/Files."""
from __future__ import annotations

import os
import tempfile
import unittest

from build import build_penos
from penos.config import (
    DL_STROKE_RRECT,
    KB_CHAR,
    KB_END,
    KB_ESCAPE,
    KB_HOME,
    OS_VERSION,
    SCREEN_H,
    SCREEN_W,
)
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project
from tests.test_py2ps import RefPenScriptVM
from tests.test_v0671 import _TurboWarpPenVM
from tools.py2ps import compile_file


class _InteractivePenVM(_TurboWarpPenVM):
    """Extends _TurboWarpPenVM with interactive pressed_keys and mouse sensing."""

    def __init__(self, proj_dict: dict) -> None:
        super().__init__(proj_dict)
        self.pressed_keys: set[str] = set()
        self.mouse_is_down: bool = False
        self.mouse_pos_x: float = 0.0
        self.mouse_pos_y: float = 0.0

    def boot(self) -> None:
        super().boot()
        self.broadcast("os:init_core", targets_filter=("Input",))

    def _eval_block(self, tname: str, bid: str, params: dict[str, object]) -> object:
        blks = self.targets[tname]["blocks"]
        blk = blks[bid]
        op = blk["opcode"]
        inps = blk.get("inputs", {})
        if op == "sensing_keypressed":
            ko = inps["KEY_OPTION"]
            if ko[0] == 1:
                key_name = str(blks[ko[1]]["fields"]["KEY_OPTION"][0])
            else:
                key_name = str(self._eval(tname, ko, params))
            if key_name == "any":
                return bool(self.pressed_keys)
            return key_name in self.pressed_keys
        if op == "sensing_mousedown":
            return self.mouse_is_down
        if op == "sensing_mousex":
            return self.mouse_pos_x
        if op == "sensing_mousey":
            return self.mouse_pos_y
        return super()._eval_block(tname, bid, params)

    def send_keys_frame(self, *keys: str, dt: float = 0.016) -> None:
        self.stage_vars["os_dt"] = dt
        self.pressed_keys = set(keys)
        self.broadcast("os:input", targets_filter=("Input",))
        self.pressed_keys.clear()
        self.broadcast("os:input", targets_filter=("Input",))

    def press_keys(self, *keys: str, dt: float = 0.016) -> None:
        self.stage_vars["os_dt"] = dt
        self.pressed_keys = set(keys)
        self.broadcast("os:input", targets_filter=("Input",))


class V096ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out_path = os.path.join(cls._tmp.name, f"penos-v{OS_VERSION}.sb3")
        cls.proj_dict, cls.report = build_penos(cls.out_path, optimize=True, strip_comments=True)
        cls.raw_proj_dict, _ = build_penos(
            os.path.join(cls._tmp.name, "penos-raw.sb3"), optimize=False, strip_comments=False
        )
        cls.editor_ps, _ = compile_file("examples/editor.py", minify=False)
        cls.files_ps, _ = compile_file("examples/files.py", minify=False)
        cls.editor_min_ps, _ = compile_file("examples/editor.py", minify=True)
        cls.files_min_ps, _ = compile_file("examples/files.py", minify=True)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def _new_vm(self) -> _InteractivePenVM:
        vm = _InteractivePenVM(self.raw_proj_dict)
        vm.boot()
        vm.timer_val = 1.0
        vm.stage_vars["os_dt"] = 0.016
        return vm

    def test_1_input_and_runtime_escape_home_end_and_shift(self) -> None:
        self.assertEqual(OS_VERSION, "0.9.6")
        usage_pct = (self.report.json_bytes / SCRATCH_MAX_PROJECT_JSON_BYTES) * 100.0
        self.assertLess(usage_pct, 75.0, f"project.json {usage_pct:.2f}% >= 75%")
        validate_project(self.proj_dict)

        vm = self._new_vm()

        # Verify Input emits KB_ESCAPE, KB_HOME, KB_END and preserves Shift
        vm.press_keys("escape")
        self.assertEqual([int(x) for x in vm.stage_lists["KB_EVT_TYPE"]], [KB_ESCAPE])
        self.assertEqual(int(vm.stage_vars["kb_shift"]), 0)
        vm.pressed_keys.clear()
        vm.broadcast("os:input", targets_filter=("Input",))

        vm.press_keys("home", "shift")
        self.assertEqual([int(x) for x in vm.stage_lists["KB_EVT_TYPE"]], [KB_HOME])
        self.assertEqual(int(vm.stage_vars["kb_shift"]), 1)
        vm.pressed_keys.clear()
        vm.broadcast("os:input", targets_filter=("Input",))

        vm.press_keys("end")
        self.assertEqual([int(x) for x in vm.stage_lists["KB_EVT_TYPE"]], [KB_END])
        self.assertEqual(int(vm.stage_vars["kb_shift"]), 0)
        vm.pressed_keys.clear()
        vm.broadcast("os:input", targets_filter=("Input",))

        # Verify propagation to PenPy app in Runtime (via Input -> Session -> Runtime)
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.run_shell("files")
        vm.broadcast("os:draw", targets_filter=("Session",))

        for k_name, expected_str, sh in (
            ("escape", "escape", 0),
            ("home", "home", 1),
            ("end", "end", 1),
        ):
            keys = [k_name, "shift"] if sh else [k_name]
            vm.press_keys(*keys)
            vm.broadcast("os:wm_tick", targets_filter=("Session",))
            vm.broadcast("os:tick", targets_filter=("Runtime",))
            vbase = int(vm.target_vars["Runtime"]["vm_cur_vbase"])
            vval = vm.target_lists["Runtime"]["VM_VVAL"]
            self.assertEqual(str(vval[vbase + 14]), expected_str)
            self.assertEqual(int(vval[vbase + 15]), sh)
            vm.pressed_keys.clear()
            vm.broadcast("os:input", targets_filter=("Input",))

    def test_2_session_esc_launcher_unfocus_drag_restore_snap_and_hotkeys(self) -> None:
        vm = self._new_vm()
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.run_shell("files")
        vm.timer_val = 2.0
        vm.broadcast("os:draw", targets_filter=("Session",))

        # 1) ` a opens App Launcher; Esc closes it smoothly
        vm.press_keys("`")
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.pressed_keys.clear()
        vm.broadcast("os:input", targets_filter=("Input",))
        vm.press_keys("a")
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        self.assertEqual(int(vm.target_vars["Session"]["lnch_open"]), 1)
        vm.pressed_keys.clear()
        vm.broadcast("os:input", targets_filter=("Input",))

        vm.press_keys("escape")
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        self.assertEqual(int(vm.target_vars["Session"]["lnch_open"]), 0)
        self.assertEqual(int(vm.target_vars["Session"]["lnch_anim"]), 2)
        vm.pressed_keys.clear()
        vm.broadcast("os:input", targets_filter=("Input",))

        # 2) Click empty desktop space (dhit_n) clears wm_focus_id
        self.assertGreater(int(vm.stage_vars["wm_focus_id"]), 0)
        vm.stage_vars["ms_x"] = 5
        vm.stage_vars["ms_y"] = 5
        vm.stage_vars["ms_pressed"] = 1
        vm.stage_vars["ms_down"] = 1
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        self.assertEqual(int(vm.stage_vars["wm_focus_id"]), 0)
        vm.stage_vars["ms_pressed"] = 0
        vm.stage_vars["ms_down"] = 0

        # Refocus window with ` n
        vm.press_keys("`")
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.pressed_keys.clear()
        vm.broadcast("os:input", targets_filter=("Input",))
        vm.press_keys("n")
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.pressed_keys.clear()
        vm.broadcast("os:input", targets_filter=("Input",))
        self.assertGreater(int(vm.stage_vars["wm_focus_id"]), 0)

        # 3) Maximize via double-click or toggle, then drag-to-restore (> 7px)
        vm.timer_val = 3.0
        vm.broadcast("os:draw", targets_filter=("Session",))
        slot = vm.stage_lists["WIN_ID"].index(vm.stage_vars["wm_focus_id"])
        orig_w = int(vm.stage_lists["WIN_W"][slot])
        orig_h = int(vm.stage_lists["WIN_H"][slot])

        # Double-click titlebar to maximize
        hdr_x = int(vm.stage_lists["WIN_X"][slot]) + 80
        hdr_y = int(vm.stage_lists["WIN_Y"][slot]) + 8
        for t_click in (3.1, 3.2):
            vm.timer_val = t_click
            vm.stage_vars["ms_x"] = hdr_x
            vm.stage_vars["ms_y"] = hdr_y
            vm.stage_vars["ms_pressed"] = 1
            vm.stage_vars["ms_down"] = 1
            vm.broadcast("os:wm_tick", targets_filter=("Session",))
            vm.stage_vars["ms_pressed"] = 0
            vm.stage_vars["ms_down"] = 0
            vm.broadcast("os:wm_tick", targets_filter=("Session",))

        vm.timer_val = 4.0
        vm.broadcast("os:draw", targets_filter=("Session",))
        slot = vm.stage_lists["WIN_ID"].index(vm.stage_vars["wm_focus_id"])
        self.assertEqual(int(vm.stage_lists["WIN_MAX"][slot]), 1)
        self.assertEqual(int(vm.stage_lists["WIN_W"][slot]), SCREEN_W)

        # Start pressing titlebar of maximized window
        vm.timer_val = 5.0
        vm.stage_vars["ms_x"] = 320
        vm.stage_vars["ms_y"] = 10
        vm.stage_vars["ms_pressed"] = 1
        vm.stage_vars["ms_down"] = 1
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        self.assertEqual(int(vm.target_vars["Session"]["drag_active"]), 2)

        # Move beyond threshold (>7px) -> restores size, adjusts x proportionally, becomes normal drag
        vm.stage_vars["ms_pressed"] = 0
        vm.stage_vars["ms_moved"] = 1
        vm.stage_vars["ms_x"] = 330
        vm.stage_vars["ms_y"] = 20
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        self.assertEqual(int(vm.target_vars["Session"]["drag_active"]), 1)
        self.assertEqual(int(vm.stage_lists["WIN_MAX"][slot]), 0)
        self.assertEqual(int(vm.stage_lists["WIN_W"][slot]), orig_w)
        self.assertEqual(int(vm.stage_lists["WIN_H"][slot]), orig_h)

        # 4) Snap left (ms_x <= 14): check preview DL_STROKE_RRECT & release geometry
        vm.stage_vars["ms_x"] = 8
        vm.stage_vars["ms_y"] = 120
        vm.stage_vars["ms_moved"] = 1
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        self.assertEqual(int(vm.target_vars["Session"]["snap_zone"]), 1)
        for lst in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
            vm.stage_lists[lst].clear()
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertIn(DL_STROKE_RRECT, [int(x) for x in vm.stage_lists["DL_OP"]])

        vm.stage_vars["ms_down"] = 0
        vm.stage_vars["ms_moved"] = 0
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        dk_bar_h = int(vm.target_vars["Session"]["dk_bar_h"])
        self.assertEqual(int(vm.stage_lists["WIN_X"][slot]), 0)
        self.assertEqual(int(vm.stage_lists["WIN_Y"][slot]), 0)
        self.assertEqual(int(vm.stage_lists["WIN_W"][slot]), SCREEN_W // 2)
        self.assertEqual(int(vm.stage_lists["WIN_H"][slot]), SCREEN_H - dk_bar_h)

        # Snap right (ms_x >= SCREEN_W - 14)
        vm.timer_val += 1.0
        vm.stage_vars["ms_x"] = 100
        vm.stage_vars["ms_y"] = 10
        vm.stage_vars["ms_pressed"] = 1
        vm.stage_vars["ms_down"] = 1
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.stage_vars["ms_pressed"] = 0
        vm.stage_vars["ms_moved"] = 1
        vm.stage_vars["ms_x"] = SCREEN_W - 8
        vm.stage_vars["ms_y"] = 120
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        self.assertEqual(int(vm.target_vars["Session"]["snap_zone"]), 2)
        vm.stage_vars["ms_down"] = 0
        vm.stage_vars["ms_moved"] = 0
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        self.assertEqual(int(vm.stage_lists["WIN_X"][slot]), SCREEN_W // 2)
        self.assertEqual(int(vm.stage_lists["WIN_W"][slot]), SCREEN_W // 2)
        self.assertEqual(int(vm.stage_lists["WIN_H"][slot]), SCREEN_H - dk_bar_h)

        # Snap top (ms_y <= 14) -> Maximize with saved restore coords
        vm.timer_val += 1.0
        vm.stage_vars["ms_x"] = SCREEN_W // 2 + 80
        vm.stage_vars["ms_y"] = 10
        vm.stage_vars["ms_pressed"] = 1
        vm.stage_vars["ms_down"] = 1
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.stage_vars["ms_pressed"] = 0
        vm.stage_vars["ms_moved"] = 1
        vm.stage_vars["ms_x"] = 300
        vm.stage_vars["ms_y"] = 6
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        self.assertEqual(int(vm.target_vars["Session"]["snap_zone"]), 3)
        vm.stage_vars["ms_down"] = 0
        vm.stage_vars["ms_moved"] = 0
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.timer_val = 6.0
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(int(vm.stage_lists["WIN_MAX"][slot]), 1)
        self.assertEqual(int(vm.stage_lists["WIN_RW"][slot]), SCREEN_W // 2)

        # 5) `-hotkeys: open another window, switch with ` n / ` Left / ` Right, minimize ` m, close ` c
        vm.run_shell("editor")
        vm.timer_val += 1.0
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(len(vm.stage_lists["WIN_ID"]), 3)
        w1, w2, w3 = vm.target_lists["Session"]["DOCK_IDS"]
        self.assertEqual(vm.stage_vars["wm_focus_id"], w3)

        for key_cmd, expected_focus in (("n", w1), ("right arrow", w2), ("left arrow", w1)):
            vm.press_keys("`")
            vm.broadcast("os:wm_tick", targets_filter=("Session",))
            vm.pressed_keys.clear()
            vm.broadcast("os:input", targets_filter=("Input",))
            vm.press_keys(key_cmd)
            vm.broadcast("os:wm_tick", targets_filter=("Session",))
            vm.pressed_keys.clear()
            vm.broadcast("os:input", targets_filter=("Input",))
            vm.timer_val += 0.5
            vm.broadcast("os:draw", targets_filter=("Session",))
            self.assertEqual(vm.stage_vars["wm_focus_id"], expected_focus)

        # Minimize active (w1) with ` m
        vm.press_keys("`")
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.pressed_keys.clear()
        vm.broadcast("os:input", targets_filter=("Input",))
        vm.press_keys("m")
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.pressed_keys.clear()
        vm.broadcast("os:input", targets_filter=("Input",))
        s1 = vm.stage_lists["WIN_ID"].index(w1)
        self.assertEqual(int(vm.stage_lists["WIN_MIN"][s1]), 1)
        vm.timer_val += 0.5
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(vm.stage_vars["wm_focus_id"], w2)

        # Close active (w2) with ` c
        vm.press_keys("`")
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.pressed_keys.clear()
        vm.broadcast("os:input", targets_filter=("Input",))
        vm.press_keys("c")
        vm.broadcast("os:wm_tick", targets_filter=("Session",))
        vm.pressed_keys.clear()
        vm.broadcast("os:input", targets_filter=("Input",))
        vm.timer_val += 0.5
        vm.broadcast("os:draw", targets_filter=("Session",))
        self.assertEqual(len(vm.stage_lists["WIN_ID"]), 2)

    def test_3_shell_tty_shortcuts_and_autocomplete(self) -> None:
        vm = self._new_vm()
        vm.run_shell("echo hello")
        self.assertGreater(len(vm.stage_lists["TTY_LINES"]), 0)

        def sh_key(k_type: int, k_val: str = "", ctrl: int = 0) -> None:
            vm.stage_lists["KB_EVT_TYPE"] = [k_type]
            vm.stage_lists["KB_EVT_VAL"] = [k_val]
            vm.stage_vars["kb_ctrl"] = ctrl
            vm.broadcast("os:tick", targets_filter=("Shell",))
            vm.stage_lists["KB_EVT_TYPE"] = []
            vm.stage_lists["KB_EVT_VAL"] = []
            vm.stage_vars["kb_ctrl"] = 0

        # Ctrl+L clears TTY_LINES while preserving sh_input
        vm.target_vars["Shell"]["sh_input"] = "keep me"
        vm.target_vars["Shell"]["sh_cursor"] = 7
        sh_key(KB_CHAR, "l", ctrl=1)
        self.assertEqual(len(vm.stage_lists["TTY_LINES"]), 0)
        self.assertEqual(vm.target_vars["Shell"]["sh_input"], "keep me")

        # Ctrl+U clears sh_input and resets cursor
        sh_key(KB_CHAR, "u", ctrl=1)
        self.assertEqual(vm.target_vars["Shell"]["sh_input"], "")
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 0)

        # Home / End / Ctrl+Left / Ctrl+Right
        vm.target_vars["Shell"]["sh_input"] = "echo hello world"
        vm.target_vars["Shell"]["sh_cursor"] = 8
        sh_key(KB_HOME)
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 0)
        sh_key(KB_END)
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 16)

        from penos.config import KB_LEFT, KB_RIGHT

        sh_key(KB_LEFT, ctrl=1)
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 11)
        sh_key(KB_LEFT, ctrl=1)
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 5)
        sh_key(KB_LEFT, ctrl=1)
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 0)

        sh_key(KB_RIGHT, ctrl=1)
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 4)
        sh_key(KB_RIGHT, ctrl=1)
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 10)
        sh_key(KB_RIGHT, ctrl=1)
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 16)

        # Ctrl+Space autocomplete: unique command inserts + trailing space
        vm.target_vars["Shell"]["sh_input"] = "cle"
        vm.target_vars["Shell"]["sh_cursor"] = 3
        sh_key(KB_CHAR, " ", ctrl=1)
        self.assertEqual(vm.target_vars["Shell"]["sh_input"], "clear ")
        self.assertEqual(int(vm.target_vars["Shell"]["sh_cursor"]), 6)

        # Multi-match command cycles
        vm.target_vars["Shell"]["sh_input"] = "cl"
        vm.target_vars["Shell"]["sh_cursor"] = 2
        sh_key(KB_CHAR, " ", ctrl=1)
        first = vm.target_vars["Shell"]["sh_input"]
        self.assertIn(first, ("clear", "clip"))
        sh_key(KB_CHAR, " ", ctrl=1)
        second = vm.target_vars["Shell"]["sh_input"]
        self.assertIn(second, ("clear", "clip"))
        self.assertNotEqual(first, second)

        # VFS argument completion: unique file, dir with "/", path prefix, and common prefix
        vm.run_shell("touch unique_doc.txt")
        vm.run_shell("touch notes_alpha.txt")
        vm.run_shell("touch notes_beta.txt")
        vm.run_shell("mkdir sub")

        vm.target_vars["Shell"]["sh_input"] = "cat uni"
        vm.target_vars["Shell"]["sh_cursor"] = 7
        sh_key(KB_CHAR, " ", ctrl=1)
        self.assertEqual(vm.target_vars["Shell"]["sh_input"], "cat unique_doc.txt")

        vm.target_vars["Shell"]["sh_input"] = "cd su"
        vm.target_vars["Shell"]["sh_cursor"] = 5
        sh_key(KB_CHAR, " ", ctrl=1)
        self.assertEqual(vm.target_vars["Shell"]["sh_input"], "cd sub/")

        vm.target_vars["Shell"]["sh_input"] = "ls /ho"
        vm.target_vars["Shell"]["sh_cursor"] = 6
        sh_key(KB_CHAR, " ", ctrl=1)
        self.assertEqual(vm.target_vars["Shell"]["sh_input"], "ls /home/")

        vm.target_vars["Shell"]["sh_input"] = "cat n"
        vm.target_vars["Shell"]["sh_cursor"] = 5
        sh_key(KB_CHAR, " ", ctrl=1)
        self.assertEqual(vm.target_vars["Shell"]["sh_input"], "cat notes_")
        sh_key(KB_CHAR, " ", ctrl=1)
        self.assertIn(
            vm.target_vars["Shell"]["sh_input"],
            ("cat notes_alpha.txt", "cat notes_beta.txt"),
        )

    def test_4_editor_and_files_home_end_escape(self) -> None:
        # Editor tests
        evm = RefPenScriptVM(self.editor_ps)
        evm.vars["w"] = 400.0
        evm.vars["h"] = 250.0
        evm.vars["focused"] = 1
        evm.vars["dt"] = 0.016
        evm.vars["time"] = 1.0
        evm.vfs["/home/user/doc.txt"] = "hello world\nsecond line"
        evm.vars["arg"] = "/home/user/doc.txt"
        evm.run("init")

        def send_key(vm: RefPenScriptVM, k: str, ctrl: int = 0, shift: int = 0) -> None:
            vm.vars["key"] = k
            vm.vars["ctrl"] = ctrl
            vm.vars["shift"] = shift
            vm.run("tick")
            vm.vars["key"] = ""
            vm.vars["ctrl"] = 0
            vm.vars["shift"] = 0

        send_key(evm, "end")
        self.assertEqual(int(evm.vars["cur_c"]), 11)
        send_key(evm, "home")
        self.assertEqual(int(evm.vars["cur_c"]), 0)

        send_key(evm, "end", shift=1)
        self.assertEqual(int(evm.vars["sel_active"]), 1)
        self.assertEqual(int(evm.vars["sel_ac"]), 0)
        self.assertEqual(int(evm.vars["cur_c"]), 11)

        # Esc clears selection when no prompt is open
        send_key(evm, "escape")
        self.assertEqual(int(evm.vars["sel_active"]), 0)

        # Shift+Home extends selection to start of line
        evm.vars["cur_c"] = 5
        send_key(evm, "home", shift=1)
        self.assertEqual(int(evm.vars["sel_active"]), 1)
        self.assertEqual(int(evm.vars["sel_ac"]), 5)
        self.assertEqual(int(evm.vars["cur_c"]), 0)

        # Esc closes Find / Open / Save inline prompts
        send_key(evm, "f", ctrl=1)
        self.assertEqual(int(evm.vars["prompt_mode"]), 3)
        send_key(evm, "escape")
        self.assertEqual(int(evm.vars["prompt_mode"]), 0)

        send_key(evm, "o", ctrl=1)
        self.assertEqual(int(evm.vars["prompt_mode"]), 1)
        send_key(evm, "escape")
        self.assertEqual(int(evm.vars["prompt_mode"]), 0)

        # Files tests
        fvm = RefPenScriptVM(self.files_ps)
        fvm.vars["w"] = 384.0
        fvm.vars["h"] = 236.0
        fvm.vars["focused"] = 1
        fvm.vars["dt"] = 0.016
        fvm.vars["time"] = 1.0
        fvm.vfs_dirs.update({"/home", "/home/user"})
        for i in range(18):
            fvm.vfs[f"/home/user/item_{i:02d}.txt"] = "data"
        fvm.run("init")

        send_key(fvm, "end")
        self.assertEqual(int(fvm.vars["sel_idx"]), 18)  # ".." + 18 files -> last idx 18
        self.assertGreater(float(fvm.vars["scroll_target"]), 0.0)

        send_key(fvm, "home")
        self.assertEqual(int(fvm.vars["sel_idx"]), 0)
        self.assertEqual(float(fvm.vars["scroll_target"]), 0.0)

        # Esc cancels 2-step delete confirmation
        send_key(fvm, "down")
        send_key(fvm, "delete")
        self.assertGreater(float(fvm.vars["confirm_del_t"]), 0.0)
        send_key(fvm, "escape")
        self.assertEqual(float(fvm.vars["confirm_del_t"]), 0.0)
        self.assertEqual(str(fvm.vars["confirm_del_fp"]), "")

        # Esc closes inline prompts (Ctrl+N, Ctrl+R, Ctrl+F)
        for p_key in ("n", "r", "f"):
            send_key(fvm, p_key, ctrl=1)
            self.assertGreater(int(fvm.vars["prompt_mode"]), 0)
            send_key(fvm, "escape")
            self.assertEqual(int(fvm.vars["prompt_mode"]), 0)

        # Minified Editor and Files also compile and execute cleanly
        for mps in (self.editor_min_ps, self.files_min_ps):
            mvm = RefPenScriptVM(mps)
            mvm.vars["w"] = 384.0
            mvm.vars["h"] = 236.0
            mvm.vars["focused"] = 1
            mvm.vars["dt"] = 0.016
            mvm.vars["time"] = 1.0
            mvm.run("init")
            send_key(mvm, "end")
            send_key(mvm, "home")
            send_key(mvm, "escape")
            mvm.run("draw")
            self.assertGreater(len(mvm.draws), 0)


if __name__ == "__main__":
    unittest.main()

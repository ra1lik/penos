"""Real Scratch-block & RefPenScriptVM tests for PenOS v0.8.0: PenPy Editor, OS clipboard/Ctrl, Mono TTY, and <64% budget."""
from __future__ import annotations

import os
import tempfile
import unittest

from build import build_penos
from penos.config import DL_CLEAR, DL_FILL_RECT, DL_TEXT, OS_VERSION
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project
from tests.test_py2ps import RefPenScriptVM
from tests.test_v065 import _MiniScratchVM
from tools.py2ps import compile_file


def _vfs_resolve(vm: _MiniScratchVM, path: str) -> int:
    vm.stage_vars["vfs_req_op"] = 2  # VFS_OP_RESOLVE
    vm.stage_vars["vfs_req_id"] = 1
    vm.stage_vars["vfs_req_path"] = path
    vm.broadcast("vfs:call", targets_filter=("VFS",))
    if int(vm.stage_vars["vfs_res_err"]) != 0:
        return 0
    return int(vm.stage_vars["vfs_res_id"])


class V080ReleaseTests(unittest.TestCase):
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

    def test_1_no_native_editor_sprite_and_builtin_editor_ps_on_boot(self) -> None:
        self.assertEqual(OS_VERSION, "0.8.0")
        target_names = [t["name"] for t in self.proj_dict["targets"]]
        self.assertNotIn("Editor", target_names)
        self.assertNotIn("Files", target_names)
        self.assertEqual(len(target_names), 8)

        report = validate_project(self.proj_dict)
        self.assertGreater(report.total_blocks, 0)

        vm = _MiniScratchVM(self.raw_proj_dict)
        vm.boot()

        err_ps, got_ps = vm.vfs_read("/bin/editor.ps")
        self.assertEqual(err_ps, 0)
        self.assertGreater(len(got_ps), 5000)
        self.assertIn("sub init", got_ps)
        self.assertIn("sub tick", got_ps)
        self.assertIn("sub draw", got_ps)

        idx_ed = _vfs_resolve(vm, "/bin/editor.ps")
        self.assertGreater(idx_ed, 0)
        self.assertEqual(vm.stage_lists["VFS_META"][idx_ed - 1], "boot")

        err_conf, got_conf = vm.vfs_read("/etc/apps.conf")
        self.assertEqual(err_conf, 0)
        self.assertIn("/bin/editor.ps|Editor|edit", got_conf)
        self.assertIn("/bin/files.ps|Files|files", got_conf)
        self.assertIn("/bin/settings.ps|Settings|gear", got_conf)

    def test_2_embedded_editor_ps_compiles_and_runs_init_tick_draw_with_arg(self) -> None:
        vm = _MiniScratchVM(self.raw_proj_dict)
        vm.boot()
        vm.run_shell("pkg install desktop")
        vm.run_shell("startx desktop")
        vm.vfs_write("/home/user/hello.txt", "alpha\nbeta")

        vm.run_shell("edit /home/user/hello.txt")
        self.assertIn("app1", vm.stage_lists["WIN_APP"])
        self.assertEqual(int(vm.stage_lists["PROC_ACTIVE"][1]), 1)
        slot = vm.stage_lists["WIN_APP"].index("app1")
        self.assertIn("/home/user/hello.txt", str(vm.stage_lists["WIN_TITLE"][slot]))

        vm.stage_vars["vp_app"] = "app1"
        vm.stage_vars["vp_x"] = vm.stage_lists["WIN_CX"][slot]
        vm.stage_vars["vp_y"] = vm.stage_lists["WIN_CY"][slot]
        vm.stage_vars["vp_w"] = vm.stage_lists["WIN_CW"][slot]
        vm.stage_vars["vp_h"] = vm.stage_lists["WIN_CH"][slot]
        vm.stage_vars["vp_focused"] = 1

        vm.broadcast("os:tick", targets_filter=("Runtime",))
        for lst in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
            vm.stage_lists[lst].clear()
        vm.broadcast("app:draw", targets_filter=("Runtime",))

        self.assertGreater(len(vm.stage_lists["DL_OP"]), 15)
        dl_strs = [str(s) for s in vm.stage_lists["DL_STR"]]
        self.assertIn("alpha", dl_strs)
        self.assertIn("beta", dl_strs)

    def test_3_clipboard_syscalls_shell_ctrl_and_editor_selection_ops(self) -> None:
        # A) Real Scratch-block clipboard + Shell Ctrl+C / Ctrl+V
        vm = _MiniScratchVM(self.raw_proj_dict)
        vm.boot()
        vm.target_vars["Shell"]["sh_input"] = "echo from_ctrl_c"
        vm.stage_vars["kb_ctrl"] = 1
        vm.stage_lists["KB_EVT_TYPE"] = [1]  # KB_CHAR
        vm.stage_lists["KB_EVT_VAL"] = ["c"]
        vm.broadcast("os:tick", targets_filter=("Shell",))
        self.assertEqual(vm.stage_vars["SYS_CLIPBOARD"], "echo from_ctrl_c")
        self.assertEqual(vm.stage_vars["os_clipboard"], "echo from_ctrl_c")

        vm.target_vars["Shell"]["sh_input"] = ""
        vm.stage_lists["KB_EVT_TYPE"] = [1]
        vm.stage_lists["KB_EVT_VAL"] = ["v"]
        vm.broadcast("os:tick", targets_filter=("Shell",))
        self.assertEqual(vm.target_vars["Shell"]["sh_input"], "echo from_ctrl_c")

        # B) PenPy Editor selection/editing/clipboard semantics on RefPenScriptVM
        ed_ps, _ = compile_file("examples/editor.py", minify=True)
        evm = RefPenScriptVM(ed_ps)
        evm.vfs["/home/user/doc.txt"] = "hello world\nsecond line"
        evm.vars["arg"] = "/home/user/doc.txt"
        evm.run("init")

        def send_key(k: str, ctrl: int = 0, shift: int = 0) -> None:
            evm.vars["key"] = k
            evm.vars["ctrl"] = ctrl
            evm.vars["shift"] = shift
            evm.run("tick")
            evm.vars["key"] = ""
            evm.vars["ctrl"] = 0
            evm.vars["shift"] = 0

        # 1) Ctrl+A -> Copy -> Paste at end
        send_key("a", ctrl=1)
        send_key("c", ctrl=1)
        self.assertEqual(evm.clipboard, "hello world\nsecond line")

        # 2) Ctrl+A -> type 'Z' replaces entire text
        send_key("Z")
        send_key("s", ctrl=1)
        self.assertEqual(evm.vfs["/home/user/doc.txt"], "Z")

        # 3) Paste replaces/inserts clipboard back, then Shift+Left selects & Backspace deletes
        send_key("a", ctrl=1)
        send_key("v", ctrl=1)
        send_key("s", ctrl=1)
        self.assertEqual(evm.vfs["/home/user/doc.txt"], "hello world\nsecond line")

        # Select last 4 chars ("line") with Shift+Left x4 and delete with Backspace
        for _ in range(4):
            send_key("left", shift=1)
        send_key("backspace")
        send_key("s", ctrl=1)
        self.assertEqual(evm.vfs["/home/user/doc.txt"], "hello world\nsecond ")

        # 4) Cut selection and Paste it back
        for _ in range(7):
            send_key("left", shift=1)
        send_key("x", ctrl=1)
        self.assertEqual(evm.clipboard, "second ")
        send_key("s", ctrl=1)
        self.assertEqual(evm.vfs["/home/user/doc.txt"], "hello world\n")

        send_key("v", ctrl=1)
        send_key("s", ctrl=1)
        self.assertEqual(evm.vfs["/home/user/doc.txt"], "hello world\nsecond ")

    def test_4_tty_monochrome_mode(self) -> None:
        vm = _MiniScratchVM(self.raw_proj_dict)
        vm.boot()

        # Enable monochrome TTY via Shell command
        vm.run_shell("tty mono on")
        self.assertEqual(int(vm.stage_vars["cfg_tty_mono"]), 1)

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
        self.assertIn(0x000000, clears)
        text_cols = {
            int(vm.stage_lists["DL_P1"][i])
            for i, op in enumerate(vm.stage_lists["DL_OP"])
            if int(op) == DL_TEXT
        }
        self.assertEqual(text_cols, {0xFFFFFF})

        # Disable monochrome TTY
        vm.run_shell("mono off")
        self.assertEqual(int(vm.stage_vars["cfg_tty_mono"]), 0)
        vm.stage_vars["os_dirty"] = 2
        for lst in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
            vm.stage_lists[lst].clear()
        vm.broadcast("os:draw", targets_filter=("Shell",))
        text_cols_color = {
            int(vm.stage_lists["DL_P1"][i])
            for i, op in enumerate(vm.stage_lists["DL_OP"])
            if int(op) == DL_TEXT
        }
        self.assertGreater(len(text_cols_color), 1)

    def test_5_project_json_budget_under_64_percent(self) -> None:
        usage_pct = (self.report.json_bytes / SCRATCH_MAX_PROJECT_JSON_BYTES) * 100.0
        self.assertLess(
            usage_pct,
            64.0,
            f"project.json {self.report.json_bytes} B ({usage_pct:.2f}%) >= 64%",
        )


if __name__ == "__main__":
    unittest.main()

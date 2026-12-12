"""RefPenScriptVM tests for PenOS v0.9.5 Files & Settings UX improvements."""
from __future__ import annotations

import unittest

from penos.config import OS_VERSION
from tests.test_py2ps import RefPenScriptVM
from tools.py2ps import compile_file


class V095ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.files_min_ps, _ = compile_file("examples/files.py", minify=True)
        cls.files_raw_ps, _ = compile_file("examples/files.py", minify=False)
        cls.settings_min_ps, _ = compile_file("examples/settings.py", minify=True)
        cls.settings_raw_ps, _ = compile_file("examples/settings.py", minify=False)

    def _new_files_vm(self, minify: bool = False, w: float = 384.0, h: float = 236.0) -> RefPenScriptVM:
        ps = self.files_min_ps if minify else self.files_raw_ps
        vm = RefPenScriptVM(ps)
        vm.vars["w"] = w
        vm.vars["h"] = h
        vm.vars["focused"] = 1
        vm.vars["dt"] = 0.016
        vm.vars["time"] = 1.0
        vm.vfs_dirs.update({"/home", "/home/user"})
        return vm

    def _new_settings_vm(self, minify: bool = False, w: float = 512.0, h: float = 284.0) -> RefPenScriptVM:
        ps = self.settings_min_ps if minify else self.settings_raw_ps
        vm = RefPenScriptVM(ps)
        vm.vars["w"] = w
        vm.vars["h"] = h
        vm.vars["focused"] = 1
        vm.vars["dt"] = 0.016
        vm.vars["time"] = 1.0
        vm.cfg["theme"] = "ocean"
        vm.cfg["accent"] = "#3b82f6"
        vm.cfg["wallpaper"] = "minimal"
        vm.cfg["ui_scale"] = "0.75"
        vm.cfg["anim_scale"] = "1.0"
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
    def _type_str(vm: RefPenScriptVM, s: str) -> None:
        for ch in s:
            V095ReleaseTests._send_key(vm, ch)

    @staticmethod
    def _click_draw(vm: RefPenScriptVM, mx: float, my: float) -> None:
        vm.vars["mx"] = mx
        vm.vars["my"] = my
        vm.vars["mclick"] = 1
        vm.vars["mdown"] = 1
        vm.draws.clear()
        vm.run("draw")
        vm.vars["mclick"] = 0
        vm.vars["mdown"] = 0

    @staticmethod
    def _get_list(vm: RefPenScriptVM, name: str) -> list:
        head = int(vm.vars[name])
        cnt = int(vm.arr[head - 1])
        ptr = int(vm.arr[head + 1])
        return list(vm.arr[ptr - 1 : ptr - 1 + cnt])

    def test_1_files_two_step_delete_confirmation(self) -> None:
        self.assertEqual(OS_VERSION, "0.9.6")
        vm = self._new_files_vm(minify=False)
        vm.vfs["/home/user/alpha.txt"] = "keep"
        vm.vfs["/home/user/beta.txt"] = "also"
        vm.run("init")

        # Select alpha.txt (idx 1 after "..")
        self._send_key(vm, "down")
        self.assertEqual(int(vm.vars["sel_idx"]), 1)

        # First Delete press does NOT delete; starts 3s confirm timer
        self._send_key(vm, "delete")
        self.assertIn("/home/user/alpha.txt", vm.vfs)
        self.assertAlmostEqual(float(vm.vars["confirm_del_t"]), 3.0, places=2)
        self.assertIn("Confirm", str(vm.vars["status_msg"]))

        # Selecting another item cancels confirmation
        self._send_key(vm, "down")
        self.assertEqual(float(vm.vars["confirm_del_t"]), 0.0)
        self.assertEqual(str(vm.vars["confirm_del_fp"]), "")

        # Arm confirmation on beta.txt and let 3s timer expire
        self._send_key(vm, "delete")
        self.assertAlmostEqual(float(vm.vars["confirm_del_t"]), 3.0, places=2)
        for _ in range(35):
            vm.vars["dt"] = 0.1
            vm.run("tick")
        self.assertEqual(float(vm.vars["confirm_del_t"]), 0.0)
        self.assertIn("/home/user/beta.txt", vm.vfs)

        # Second Delete within 3s deletes beta.txt
        vm.vars["dt"] = 0.016
        self._send_key(vm, "delete")
        self._send_key(vm, "delete")
        self.assertNotIn("/home/user/beta.txt", vm.vfs)
        self.assertIn("/home/user/alpha.txt", vm.vfs)

        # Also test clicking Delete button twice via draw() on remaining alpha.txt (sel_idx == 1)
        self.assertEqual(int(vm.vars["sel_idx"]), 1)
        vm.draws.clear()
        vm.run("draw")
        del_btn = next(d for d in vm.draws if d[0] == "UI_BUTTON" and d[5] == "Delete")
        bx = float(del_btn[1]) + float(del_btn[3]) * 0.5
        by = float(del_btn[2]) + float(del_btn[4]) * 0.5
        self._click_draw(vm, bx, by)
        self.assertIn("/home/user/alpha.txt", vm.vfs)
        self._click_draw(vm, bx, by)
        self.assertNotIn("/home/user/alpha.txt", vm.vfs)

    def test_2_files_new_empty_file_inline_prompt(self) -> None:
        vm = self._new_files_vm(minify=False)
        vm.run("init")

        # Ctrl+N opens inline prompt for New File
        self._send_key(vm, "n", ctrl=1)
        self.assertEqual(int(vm.vars["prompt_mode"]), 3)
        self._type_str(vm, "notes.txt")
        self._send_key(vm, "enter")
        self.assertEqual(int(vm.vars["prompt_mode"]), 0)
        self.assertIn("/home/user/notes.txt", vm.vfs)
        self.assertEqual(vm.vfs["/home/user/notes.txt"], "")
        self.assertIn("notes.txt", self._get_list(vm, "names"))

        # +File toolbar button also opens prompt_mode == 3
        vm.draws.clear()
        vm.run("draw")
        nf_btn = next(d for d in vm.draws if d[0] == "UI_BUTTON" and d[5] == "+File")
        self._click_draw(vm, float(nf_btn[1]) + 4.0, float(nf_btn[2]) + 4.0)
        self.assertEqual(int(vm.vars["prompt_mode"]), 3)
        self._type_str(vm, "empty2.md")
        self._send_key(vm, "enter")
        self.assertEqual(vm.vfs.get("/home/user/empty2.md"), "")

    def test_3_files_copy_move_dir_iteratively_and_self_guard(self) -> None:
        vm = self._new_files_vm(minify=True)
        vm.vfs_dirs.update({"/home/user/docs", "/home/user/docs/sub", "/home/user/docs/empty", "/home/user/dest"})
        vm.vfs["/home/user/docs/readme.txt"] = "top"
        vm.vfs["/home/user/docs/sub/deep.txt"] = "nested"
        vm.run("init")

        # Select docs (0='..', 1='dest', 2='docs')
        self._send_key(vm, "down")
        self._send_key(vm, "down")
        # Copy docs and paste in /home/user -> docs_copy
        self._send_key(vm, "c", ctrl=1)
        self._send_key(vm, "v", ctrl=1)
        self.assertIn("/home/user/docs_copy", vm.vfs_dirs)
        self.assertIn("/home/user/docs_copy/sub", vm.vfs_dirs)
        self.assertIn("/home/user/docs_copy/empty", vm.vfs_dirs)
        self.assertEqual(vm.vfs.get("/home/user/docs_copy/readme.txt"), "top")
        self.assertEqual(vm.vfs.get("/home/user/docs_copy/sub/deep.txt"), "nested")

        # Cut docs, try pasting inside docs and docs/sub -> blocked!
        self._send_key(vm, "x", ctrl=1)
        self._send_key(vm, "enter")  # enter docs (sel_idx resets to 0='..')
        self._send_key(vm, "v", ctrl=1)
        self.assertIn("/home/user/docs", vm.vfs_dirs)
        self.assertNotIn("/home/user/docs/docs", vm.vfs_dirs)

        # Navigate to sub (0='..', 1='empty', 2='sub'), enter docs/sub, and try paste -> blocked!
        self._send_key(vm, "down")
        self._send_key(vm, "down")
        self._send_key(vm, "enter")
        self._send_key(vm, "v", ctrl=1)
        self.assertIn("/home/user/docs", vm.vfs_dirs)
        self.assertNotIn("/home/user/docs/sub/docs", vm.vfs_dirs)

        # Go back to /home/user, navigate to dest (idx 1), and paste -> moves docs into dest/docs
        self._send_key(vm, "backspace")
        self._send_key(vm, "backspace")
        self._send_key(vm, "down")  # sel_idx 0 -> 1 (dest)
        self._send_key(vm, "enter")
        self._send_key(vm, "v", ctrl=1)
        self.assertNotIn("/home/user/docs", vm.vfs_dirs)
        self.assertIn("/home/user/dest/docs", vm.vfs_dirs)
        self.assertEqual(vm.vfs.get("/home/user/dest/docs/readme.txt"), "top")
        self.assertEqual(vm.vfs.get("/home/user/dest/docs/sub/deep.txt"), "nested")

    def test_4_files_sorting_name_size_type_with_pinned_parent(self) -> None:
        vm = self._new_files_vm(minify=False)
        vm.vfs_dirs.add("/home/user/zdir")
        vm.vfs["/home/user/b.txt"] = "x" * 100
        vm.vfs["/home/user/a.ps"] = "x" * 10
        vm.vfs["/home/user/c.md"] = "x" * 50
        vm.run("init")

        # Mode 0: Name (.. pinned first, dirs before files)
        self.assertEqual(self._get_list(vm, "names"), ["..", "zdir", "a.ps", "b.txt", "c.md"])

        # Cycle to Size (mode 1): largest file first
        self._send_key(vm, "s", ctrl=1)
        self.assertEqual(int(vm.vars["sort_mode"]), 1)
        self.assertEqual(self._get_list(vm, "names"), ["..", "zdir", "b.txt", "c.md", "a.ps"])

        # Cycle to Type (mode 2): grouped by extension (.md, .ps, .txt)
        self._send_key(vm, "s")
        self.assertEqual(int(vm.vars["sort_mode"]), 2)
        self.assertEqual(self._get_list(vm, "names"), ["..", "zdir", "c.md", "a.ps", "b.txt"])

        # Cycle back to Name (mode 0)
        self._send_key(vm, "s")
        self.assertEqual(int(vm.vars["sort_mode"]), 0)
        self.assertEqual(self._get_list(vm, "names"), ["..", "zdir", "a.ps", "b.txt", "c.md"])

    def test_5_files_quick_filter_ctrl_f_and_reset(self) -> None:
        vm = self._new_files_vm(minify=False)
        vm.vfs_dirs.add("/home/user/sub")
        vm.vfs["/home/user/sub/inner.txt"] = "1"
        vm.vfs["/home/user/readme.txt"] = "hello"
        vm.vfs["/home/user/app.ps"] = "halt"
        vm.run("init")

        # Ctrl+F opens filter and typing "TXT" (case-insensitive) narrows list keeping ".."
        self._send_key(vm, "f", ctrl=1)
        self.assertEqual(int(vm.vars["prompt_mode"]), 4)
        self._type_str(vm, "TXT")
        self.assertEqual(self._get_list(vm, "names"), ["..", "readme.txt"])

        # Clearing string restores full directory listing
        for _ in range(3):
            self._send_key(vm, "backspace")
        self.assertEqual(self._get_list(vm, "names"), ["..", "sub", "app.ps", "readme.txt"])

        # Filter again then press Ctrl+F a second time -> resets and closes filter
        self._type_str(vm, "app")
        self.assertEqual(self._get_list(vm, "names"), ["..", "app.ps"])
        self._send_key(vm, "f", ctrl=1)
        self.assertEqual(int(vm.vars["prompt_mode"]), 0)
        self.assertEqual(str(vm.vars["filter_text"]), "")
        self.assertEqual(self._get_list(vm, "names"), ["..", "sub", "app.ps", "readme.txt"])

        # Filter + changing directory resets filter
        self._send_key(vm, "f", ctrl=1)
        self._type_str(vm, "sub")
        self.assertEqual(self._get_list(vm, "names"), ["..", "sub"])
        self._send_key(vm, "down")
        self._send_key(vm, "enter")  # confirm closes filter bar
        self._send_key(vm, "enter")  # enter sub
        self.assertEqual(str(vm.vars["cur_dir"]), "/home/user/sub")
        self.assertEqual(str(vm.vars["filter_text"]), "")
        self.assertEqual(self._get_list(vm, "names"), ["..", "inner.txt"])

    def test_6_files_shift_click_ctrl_r_and_ui_scale_075(self) -> None:
        vm = self._new_files_vm(minify=False)
        vm.vfs["/home/user/doc.txt"] = "content"
        vm.run("init")

        # Shift+click arrives via inp.mshift == 1 (mclick == 0) on row 1 (list_y=47, row 1 y=65..83)
        vm.vars["mx"] = 80.0
        vm.vars["my"] = 72.0
        vm.vars["mshift"] = 1
        vm.vars["mclick"] = 0
        vm.vars["mdown"] = 1
        vm.run("tick")
        vm.vars["mshift"] = 0
        vm.vars["mdown"] = 0
        self.assertEqual(vm.spawns, ["/bin/editor.ps"])
        self.assertEqual(vm.spawn_args, ["/home/user/doc.txt"])

        # Ctrl+R starts rename prompt prefilled with "doc.txt"
        self._send_key(vm, "r", ctrl=1)
        self.assertEqual(int(vm.vars["prompt_mode"]), 2)
        self.assertEqual(str(vm.vars["prompt_buf"]), "doc.txt")
        for _ in range(7):
            self._send_key(vm, "backspace")
        self._type_str(vm, "renamed.txt")
        self._send_key(vm, "enter")
        self.assertNotIn("/home/user/doc.txt", vm.vfs)
        self.assertEqual(vm.vfs.get("/home/user/renamed.txt"), "content")

        # Layout ratio check at ui_scale=1.0 and ui_scale=0.75
        for sw, sh in ((384.0, 236.0), (384.0 / 0.75, 236.0 / 0.75)):
            lvm = self._new_files_vm(minify=True, w=sw, h=sh)
            lvm.run("init")
            lvm.draws.clear()
            lvm.run("draw")
            btns = [d for d in lvm.draws if d[0] == "UI_BUTTON" and float(d[4]) > 14.0]
            self.assertGreaterEqual(len(btns), 10)
            for d in btns:
                self.assertLessEqual(float(d[3]) / float(d[4]), 4.2, f"Files button stretched at {sw}x{sh}: {d}")

    def test_7_settings_up_down_tabs_and_copy_info(self) -> None:
        # Test Up/Down tab switching with smooth animation + wrap-around
        svm = self._new_settings_vm(minify=False)
        svm.run("init")
        self.assertEqual(int(svm.vars["active_tab"]), 0)

        # Up wraps 0 -> 5 (System tab)
        self._send_key(svm, "up")
        self.assertEqual(int(svm.vars["active_tab"]), 5)
        self.assertEqual(int(svm.vars["tab_anim"]), 1)
        start_ind = float(svm.vars["ind_y"])
        tgt_ind = float(svm.vars["ind_target_y"])
        self.assertGreater(tgt_ind, start_ind)
        for _ in range(4):
            svm.run("tick")
        mid_ind = float(svm.vars["ind_y"])
        self.assertGreater(mid_ind, start_ind)
        self.assertLessEqual(mid_ind, tgt_ind + 0.1)

        # Down wraps 5 -> 0, then Down goes 0 -> 1
        self._send_key(svm, "down")
        self.assertEqual(int(svm.vars["active_tab"]), 0)
        self._send_key(svm, "down")
        self.assertEqual(int(svm.vars["active_tab"]), 1)

        # Switch to System tab (5) at 75% ui_scale and click Copy Info
        mvm = self._new_settings_vm(minify=True, w=512.0 / 0.75, h=284.0 / 0.75)
        mvm.run("init")
        self._send_key(mvm, "up")  # wraps to System tab (5)
        for _ in range(40):
            mvm.vars["dt"] = 0.016
            mvm.run("tick")
        mvm.draws.clear()
        mvm.run("draw")
        btns = [d for d in mvm.draws if d[0] == "UI_BUTTON" and float(d[3]) > 0 and float(d[4]) > 0]
        cp_btn = next(d for d in btns if d[5] == "Copy Info")
        self.assertLessEqual(float(cp_btn[3]) / float(cp_btn[4]), 4.5)

        self._click_draw(mvm, float(cp_btn[1]) + float(cp_btn[3]) * 0.5, float(cp_btn[2]) + float(cp_btn[4]) * 0.5)
        self.assertIn("0.9.6", mvm.clipboard)
        self.assertIn("ocean", mvm.clipboard)
        self.assertIn("#3b82f6", mvm.clipboard)
        self.assertIn("75%", mvm.clipboard)
        self.assertIn("minimal", mvm.clipboard)
        self.assertIn("FPS", mvm.clipboard)
        self.assertIn("Anim", mvm.clipboard)
        mvm.draws.clear()
        mvm.run("draw")
        texts = [str(d[5]) for d in mvm.draws if d[0] == "TEXT"]
        self.assertIn("Copied", texts)


if __name__ == "__main__":
    unittest.main()

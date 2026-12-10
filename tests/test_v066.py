"""Real Scratch-block tests for PenOS v0.6.6: immediate-mode ui.* kit and ui.color() theme palette."""
from __future__ import annotations

import inspect
import os
import tempfile
import unittest

from build import build_penos
from penos.config import (
    DL_FILL_RRECT,
    DL_STROKE_RRECT,
    DL_TEXT,
    OS_VERSION,
    THEME_PRESETS,
)
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project
from sdk.penos import ui as sdk_ui
from tests.test_v065 import _MiniScratchVM
from tools.py2ps import compile_source


def _clear_dl(vm: _MiniScratchVM) -> None:
    for lname in ("DL_OP", "DL_X", "DL_Y", "DL_W", "DL_H", "DL_P1", "DL_P2", "DL_STR"):
        vm.stage_lists[lname].clear()


def _render_app_slot(vm: _MiniScratchVM, slot_idx: int) -> None:
    """Set Stage vp_* from WIN_* slot (1-based) and broadcast app:draw to Runtime."""
    vm.stage_vars["vp_x"] = vm.stage_lists["WIN_CX"][slot_idx - 1]
    vm.stage_vars["vp_y"] = vm.stage_lists["WIN_CY"][slot_idx - 1]
    vm.stage_vars["vp_w"] = vm.stage_lists["WIN_CW"][slot_idx - 1]
    vm.stage_vars["vp_h"] = vm.stage_lists["WIN_CH"][slot_idx - 1]
    vm.stage_vars["vp_app"] = vm.stage_lists["WIN_APP"][slot_idx - 1]
    wid = vm.stage_lists["WIN_ID"][slot_idx - 1]
    vm.stage_vars["vp_focused"] = 1 if wid == vm.stage_vars["wm_focus_id"] else 0
    _clear_dl(vm)
    vm.broadcast("app:draw", targets_filter=("Runtime",))


class V066UIKitTests(unittest.TestCase):
    def test_build_budget_and_version(self) -> None:
        self.assertEqual(OS_VERSION, "0.6.91")
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, report = build_penos(out_path, optimize=True)
            validate_project(proj_dict)
            self.assertLessEqual(report.json_bytes, int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.75))

    def test_py2ps_ui_compilation_and_defaults(self) -> None:
        py_src = (
            "from penos import app, gfx, ui\n"
            'app.window("UICompile", 300, 220)\n'
            "tog = 0\n"
            "val = 50.0\n"
            "tab_idx = 0\n"
            "def draw():\n"
            "    global tog, val, tab_idx\n"
            '    bg = ui.color("bg")\n'
            "    gfx.clear(bg)\n"
            "    ui.panel(8, 8, 284, 204)\n"
            '    ui.panel(12, 12, 276, 80, "Settings")\n'
            '    ui.panel(12, 100, 276, 80, title="More")\n'
            "    h = ui.hit(16, 20, 60, 20)\n"
            '    b1 = ui.button(16, 40, 80, 24, "Cancel")\n'
            '    b2 = ui.button(104, 40, 80, 24, "OK", 1)\n'
            '    b3 = ui.button(192, 40, 80, 24, "Apply", primary=1)\n'
            "    tog = ui.toggle(16, 72, tog)\n"
            '    tog = ui.toggle(16, 96, tog, "Sound")\n'
            '    tog = ui.toggle(16, 120, tog, label="FX")\n'
            "    val = ui.slider(16, 148, 120, val, 0, 100)\n"
            '    if ui.tab(16, 174, 70, 20, "Main", tab_idx == 0):\n'
            "        tab_idx = 0\n"
        )
        ps_src, stats = compile_source(py_src)
        self.assertTrue(stats.is_gui)
        self.assertEqual(stats.warnings, [])
        for op_name in ("ui_color", "ui_hit", "ui_panel", "ui_button", "ui_toggle", "ui_slider", "ui_tab"):
            self.assertIn(op_name, ps_src)
        # Verify omitted default arguments are filled in PenScript output
        self.assertIn('ui_panel 8 8 284 204 ""', ps_src)
        self.assertIn('ui_panel 12 100 276 80 "More"', ps_src)
        self.assertIn('ui_button 16 40 80 24 "Cancel" 0 ', ps_src)
        self.assertIn('ui_button 192 40 80 24 "Apply" 1 ', ps_src)
        self.assertIn('ui_toggle 16 72 ', ps_src)
        self.assertIn(' "" ', ps_src)

        # Verify SDK stubs match
        for name in ("color", "hit", "panel", "button", "toggle", "slider", "tab"):
            self.assertTrue(callable(getattr(sdk_ui, name)))
        self.assertEqual(inspect.signature(sdk_ui.panel).parameters["title"].default, "")
        self.assertEqual(inspect.signature(sdk_ui.button).parameters["primary"].default, 0)
        self.assertEqual(inspect.signature(sdk_ui.toggle).parameters["label"].default, "")

    def test_ui_color_theme_and_custom_accent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _MiniScratchVM(proj_dict)
            vm.boot()

            py_src = (
                "from penos import sys, ui\n"
                'for role in ("bg", "surface", "card", "text", "muted", "accent", "accent_text", "border", "unknown_role"):\n'
                "    pass\n"
            )
            # PenPy doesn't support tuple iteration, so query roles directly
            py_src = (
                "from penos import sys, ui\n"
                'c_bg = ui.color("bg")\n'
                'c_surf = ui.color("surface")\n'
                'c_card = ui.color("card")\n'
                'c_text = ui.color("text")\n'
                'c_muted = ui.color("muted")\n'
                'c_acc = ui.color("accent")\n'
                'c_atxt = ui.color("accent_text")\n'
                'c_brd = ui.color("border")\n'
                'c_unk = ui.color("unknown_role")\n'
                'sys.print(f"OUT1:{c_bg}:{c_surf}:{c_card}:{c_text}:{c_muted}")\n'
                'sys.print(f"OUT2:{c_acc}:{c_atxt}:{c_brd}:{c_unk}")\n'
            )
            ps_src, stats = compile_source(py_src, minify=False)
            self.assertEqual(stats.warnings, [])
            vm.vfs_write("/home/user/coltest.ps", ps_src)

            def run_and_parse() -> list[int]:
                vm.stage_lists["TTY_LINES"].clear()
                vm.run_shell("run /home/user/coltest.ps")
                l1 = next(str(l) for l in vm.stage_lists["TTY_LINES"] if str(l).startswith("OUT1:"))
                l2 = next(str(l) for l in vm.stage_lists["TTY_LINES"] if str(l).startswith("OUT2:"))
                return [int(float(x)) for x in l1.split(":")[1:] + l2.split(":")[1:]]

            # 1) Default dark theme
            dark = THEME_PRESETS["dark"]
            self.assertEqual(
                run_and_parse(),
                [
                    dark["surf_low"],
                    dark["surf_high"],
                    dark["surf_def"],
                    dark["on_surface"],
                    dark["muted"],
                    dark["primary"],
                    dark["on_primary"],
                    dark["outline_var"],
                    dark["on_surface"],
                ],
            )

            # 2) Switch to light theme
            vm.run_shell("cfg set theme light")
            light = THEME_PRESETS["light"]
            self.assertEqual(
                run_and_parse(),
                [
                    light["surf_low"],
                    light["surf_high"],
                    light["surf_def"],
                    light["on_surface"],
                    light["muted"],
                    light["primary"],
                    light["on_primary"],
                    light["outline_var"],
                    light["on_surface"],
                ],
            )

            # 3) Custom accent color (#ff6600 -> dark on_primary 0x16141C)
            vm.run_shell("cfg set accent #ff6600")
            vals = run_and_parse()
            self.assertEqual(vals[5], 0xFF6600)
            self.assertEqual(vals[6], int(vm.stage_vars["th_on_primary"]))

    def test_ui_widgets_interaction_in_runtime(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _MiniScratchVM(proj_dict)
            vm.boot()

            py_src = (
                "from penos import app, gfx, ui\n"
                'app.window("UIDemo", 300, 220)\n'
                "clicks = 0\n"
                "tog = 0\n"
                "sval = 25.0\n"
                "tab_id = 0\n"
                "last_hit = 0\n"
                "def draw():\n"
                "    global clicks, tog, sval, tab_id, last_hit\n"
                '    gfx.clear(ui.color("bg"))\n'
                '    ui.panel(8, 8, 284, 204, "Controls")\n'
                "    last_hit = ui.hit(16, 32, 80, 24)\n"
                '    if ui.button(16, 32, 80, 24, "Go", 1):\n'
                "        clicks += 1\n"
                '    tog = ui.toggle(16, 66, tog, "Mode")\n'
                "    sval = ui.slider(16, 94, 200, sval, 0, 100)\n"
                '    if ui.tab(16, 124, 60, 20, "T1", tab_id == 0):\n'
                "        tab_id = 0\n"
                '    if ui.tab(84, 124, 60, 20, "T2", tab_id == 1):\n'
                "        tab_id = 1\n"
            )
            ps_src, stats = compile_source(py_src, minify=False)
            self.assertEqual(stats.warnings, [])
            vm.vfs_write("/home/user/uidemo.ps", ps_src)

            vm.run_shell("pkg install desktop")
            vm.run_shell("startx desktop")
            vm.run_shell("run /home/user/uidemo.ps")

            slot_idx = vm.stage_lists["WIN_APP"].index("app1") + 1
            cx = float(vm.stage_lists["WIN_CX"][slot_idx - 1])
            cy = float(vm.stage_lists["WIN_CY"][slot_idx - 1])
            vm.stage_vars["wm_ms_target"] = "app1"
            vm.stage_vars["wm_ms_busy"] = 0

            def get_vm_var(name: str) -> object:
                idx = vm.target_lists["Runtime"]["VM_VNAME"].index(name) + 1
                return vm.target_lists["Runtime"]["VM_VVAL"][1 * 8192 + idx - 1]

            # 1) Panel & idle draw check
            vm.stage_vars["ms_x"] = cx + 260
            vm.stage_vars["ms_y"] = cy + 190
            _render_app_slot(vm, slot_idx)
            dl_ops = [int(x) for x in vm.stage_lists["DL_OP"]]
            dl_p1 = vm.stage_lists["DL_P1"]
            dl_p2 = [int(x) if str(x).lstrip("-").isdigit() else 0 for x in vm.stage_lists["DL_P2"]]
            dl_strs = vm.stage_lists["DL_STR"]
            self.assertIn(DL_FILL_RRECT, dl_ops)
            self.assertIn(DL_STROKE_RRECT, dl_ops)
            self.assertIn("Controls", dl_strs)
            self.assertEqual(int(get_vm_var("last_hit")), 0)

            # 2) ui.hit & ui.button hover vs click
            vm.stage_vars["ms_x"] = cx + 40
            vm.stage_vars["ms_y"] = cy + 44
            vm.stage_vars["ms_pressed"] = 0
            _render_app_slot(vm, slot_idx)
            self.assertEqual(int(get_vm_var("last_hit")), 1)
            self.assertEqual(int(get_vm_var("clicks")), 0)
            # Hovered primary button uses th_primary_hov
            dl_p2_hov = [int(x) if str(x).lstrip("-").isdigit() else 0 for x in vm.stage_lists["DL_P2"]]
            self.assertIn(int(vm.stage_vars["th_primary_hov"]), dl_p2_hov)

            # Click inside button -> returns 1
            vm.stage_vars["ms_pressed"] = 1
            _render_app_slot(vm, slot_idx)
            self.assertEqual(int(get_vm_var("clicks")), 1)

            # Click outside button -> does not increment
            vm.stage_vars["ms_x"] = cx + 260
            vm.stage_vars["ms_y"] = cy + 190
            _render_app_slot(vm, slot_idx)
            self.assertEqual(int(get_vm_var("clicks")), 1)
            vm.stage_vars["ms_pressed"] = 0

            # Unfocused window blocks ui.hit even if cursor is inside rect
            saved_focus = vm.stage_vars["wm_focus_id"]
            vm.stage_vars["wm_focus_id"] = -1
            vm.stage_vars["ms_x"] = cx + 40
            vm.stage_vars["ms_y"] = cy + 44
            _render_app_slot(vm, slot_idx)
            self.assertEqual(int(get_vm_var("last_hit")), 0)
            vm.stage_vars["wm_focus_id"] = saved_focus

            # 3) ui.toggle: click capsule -> 0 -> 1, click label -> 1 -> 0
            vm.stage_vars["ms_x"] = cx + 24
            vm.stage_vars["ms_y"] = cy + 74
            vm.stage_vars["ms_pressed"] = 1
            _render_app_slot(vm, slot_idx)
            self.assertEqual(int(get_vm_var("tog")), 1)

            # Click on right-hand label "Mode" (x = 16 + 44 = 60)
            vm.stage_vars["ms_x"] = cx + 60
            vm.stage_vars["ms_y"] = cy + 74
            _render_app_slot(vm, slot_idx)
            self.assertEqual(int(get_vm_var("tog")), 0)
            vm.stage_vars["ms_pressed"] = 0

            # 4) ui.slider: press/drag across [16, 16+200] -> [0, 100]
            vm.stage_vars["ms_down"] = 1
            vm.stage_vars["ms_x"] = cx + 16 + 100  # midpoint
            vm.stage_vars["ms_y"] = cy + 102
            _render_app_slot(vm, slot_idx)
            self.assertAlmostEqual(float(get_vm_var("sval")), 50.0, places=3)

            # Drag past right edge inside hit margin (x + w + 2 = 218) -> clamped to 100
            vm.stage_vars["ms_x"] = cx + 218
            _render_app_slot(vm, slot_idx)
            self.assertAlmostEqual(float(get_vm_var("sval")), 100.0, places=3)

            # Drag at left edge inside hit margin (x - 2 = 14) -> clamped to 0
            vm.stage_vars["ms_x"] = cx + 14
            _render_app_slot(vm, slot_idx)
            self.assertAlmostEqual(float(get_vm_var("sval")), 0.0, places=3)

            # Drag outside slider vertically -> unchanged
            vm.stage_vars["ms_x"] = cx + 116
            vm.stage_vars["ms_y"] = cy + 190
            _render_app_slot(vm, slot_idx)
            self.assertAlmostEqual(float(get_vm_var("sval")), 0.0, places=3)
            vm.stage_vars["ms_down"] = 0

            # 5) ui.tab: click T2 -> tab_id = 1
            vm.stage_vars["ms_x"] = cx + 100
            vm.stage_vars["ms_y"] = cy + 134
            vm.stage_vars["ms_pressed"] = 1
            _render_app_slot(vm, slot_idx)
            self.assertEqual(int(get_vm_var("tab_id")), 1)
            vm.stage_vars["ms_pressed"] = 0
            # Re-render next frame now that tab_id == 1 -> T2 renders with th_on_primary
            _render_app_slot(vm, slot_idx)
            t2_idx = vm.stage_lists["DL_STR"].index("T2")
            self.assertEqual(int(vm.stage_lists["DL_P1"][t2_idx]), int(vm.stage_vars["th_on_primary"]))


if __name__ == "__main__":
    unittest.main()

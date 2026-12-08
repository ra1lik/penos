"""Automated tests for PenOS Stage 2: dynamic key_pressed, dt via days_since_2000, VFS, TTY/Shell, and Pkg."""
from __future__ import annotations

import json
import os
import tempfile
import unittest

from build import build_penos
from penos.pkg.manager import REPO_PACKAGES
from sb3gen import BlockBuilder, Project, key_pressed, validate_project


class Stage2Tests(unittest.TestCase):
    def test_dynamic_key_pressed_shadow_slots(self) -> None:
        proj = Project()
        sp = proj.add_sprite("KeyTest")
        b = BlockBuilder(sp, proj)
        v = sp.add_var("k", "enter")
        with b.when_flag_clicked():
            with b.if_(key_pressed("any")):
                b.hide()
            with b.if_(key_pressed("enter")):
                b.hide()
            with b.if_(key_pressed(v)):
                b.hide()
            with b.if_(key_pressed(v.eq("x"))):
                b.hide()

        d = proj.to_dict()
        validate_project(d)

        blocks = d["targets"][1]["blocks"]
        kp_blocks = [blk for blk in blocks.values() if blk.get("opcode") == "sensing_keypressed"]
        self.assertEqual(len(kp_blocks), 4)
        # First ("any") uses status=1 shadow dropdown; others use status=3 + shadow sensing_keyoptions
        statuses = sorted(blk["inputs"]["KEY_OPTION"][0] for blk in kp_blocks)
        self.assertEqual(statuses, [1, 3, 3, 3])
        for blk in kp_blocks:
            iv = blk["inputs"]["KEY_OPTION"]
            opt_id = iv[-1]
            self.assertIn(opt_id, blocks)
            self.assertTrue(blocks[opt_id]["shadow"])
            self.assertEqual(blocks[opt_id]["opcode"], "sensing_keyoptions")

    def test_stage2_targets_dt_and_viewport_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, "penos2.sb3")
            proj_dict, report = build_penos(out_path, optimize=True)
            validate_project(proj_dict)

            self.assertLess(report.json_bytes, 3_250_585)
            target_names = [t["name"] for t in proj_dict["targets"]]
            self.assertEqual(
                target_names,
                [
                    "Stage",
                    "Gfx",
                    "Input",
                    "VFS",
                    "Shell",
                    "Pkg",
                    "Session",
                    "Files",
                    "Editor",
                    "Runtime",
                    "Demo",
                ],
            )

            # Ensure kernel uses sensing_dayssince2000, NEVER sensing_timer, and control_wait for idle pacing
            stage_opcodes = {blk.get("opcode") for blk in proj_dict["targets"][0]["blocks"].values()}
            self.assertIn("sensing_dayssince2000", stage_opcodes)
            self.assertIn("control_wait", stage_opcodes)
            self.assertNotIn("sensing_timer", stage_opcodes)

            input_stats = next(ts for ts in report.per_target if ts.name == "Input")
            self.assertLess(input_stats.non_shadow_blocks, 350)

            stage_vars = {v[0] for v in proj_dict["targets"][0]["variables"].values()}
            for req in (
                "os_boot_t",
                "os_now",
                "os_dt",
                "os_mode",
                "os_dirty",
                "vp_x",
                "vp_y",
                "vp_w",
                "vp_h",
                "vp_focused",
                "tty_cols",
                "tty_rows",
                "sh_cwd_id",
                "sh_cwd_path",
                "pkg_installed_count",
            ):
                self.assertIn(req, stage_vars)

            stage_lists = {l[0] for l in proj_dict["targets"][0]["lists"].values()}
            for req_l in (
                "KB_EVT_TYPE",
                "KB_EVT_VAL",
                "VFS_TYPE",
                "VFS_PARENT",
                "VFS_NAME",
                "VFS_DATA",
                "VFS_META",
                "TTY_LINES",
                "TTY_COLORS",
                "CMD_ARGS",
            ):
                self.assertIn(req_l, stage_lists)

    def test_pkg_repo_definitions(self) -> None:
        names = {p[0] for p in REPO_PACKAGES}
        self.assertIn("tree", names)
        self.assertIn("calc", names)


if __name__ == "__main__":
    unittest.main()

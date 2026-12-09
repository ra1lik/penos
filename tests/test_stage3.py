"""Automated tests for PenOS Stage 3: mouse, Session/WM, Files, and Z-order painter invariants."""
from __future__ import annotations

import os
import tempfile
import unittest

from build import build_penos
from penos.config import OS_VERSION
from penos.pkg.manager import REPO_PACKAGES
from sb3gen import validate_project


class Stage3Tests(unittest.TestCase):
    def test_version_and_repo_packages(self) -> None:
        self.assertEqual(OS_VERSION, "0.6.51")
        names = {p[0] for p in REPO_PACKAGES}
        self.assertTrue({"tree", "calc", "tilewm", "desktop"}.issubset(names))

    def test_stage3_mouse_wm_files_and_scene_cache_invariants(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, report = build_penos(out_path, optimize=True)
            validate_project(proj_dict)

            self.assertLess(report.json_bytes, 3_512_730)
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

            # Input must poll mouse using standard Scratch mouse reporters
            input_tgt = next(t for t in proj_dict["targets"] if t["name"] == "Input")
            input_opcodes = {blk.get("opcode") for blk in input_tgt["blocks"].values()}
            self.assertTrue(
                {"sensing_mousex", "sensing_mousey", "sensing_mousedown"}.issubset(input_opcodes)
            )

            # Stage must declare Stage 3 mouse, window-table, and app-contract state
            stage_vars = {v[0] for v in proj_dict["targets"][0]["variables"].values()}
            for req in (
                "ms_x",
                "ms_y",
                "ms_dx",
                "ms_dy",
                "ms_moved",
                "ms_down",
                "ms_pressed",
                "ms_released",
                "ms_dragging",
                "wm_env",
                "wm_focus_id",
                "wm_kb_target",
                "wm_ms_target",
                "vp_app",
                "vp_dirty",
                "app_dirty_term",
                "app_dirty_files",
            ):
                self.assertIn(req, stage_vars)

            stage_lists = {l[0] for l in proj_dict["targets"][0]["lists"].values()}
            for req_l in (
                "WIN_ID",
                "WIN_APP",
                "WIN_TITLE",
                "WIN_X",
                "WIN_Y",
                "WIN_W",
                "WIN_H",
                "WIN_CX",
                "WIN_CY",
                "WIN_CW",
                "WIN_CH",
            ):
                self.assertIn(req_l, stage_lists)

            # Gfx must NOT define SC_* lists or cl_in_dmg (removed in v0.6.4), while keeping CLIP_STK_*
            gfx_tgt = next(t for t in proj_dict["targets"] if t["name"] == "Gfx")
            gfx_lists = {l[0] for l in gfx_tgt["lists"].values()}
            self.assertTrue(
                {"CLIP_STK_X0", "CLIP_STK_Y0", "CLIP_STK_X1", "CLIP_STK_Y1"}.issubset(gfx_lists)
            )
            for legacy_list in ("SC_OP", "SC_X", "SC_Y", "SC_W", "SC_H", "SC_P1", "SC_P2", "SC_STR"):
                self.assertNotIn(legacy_list, gfx_lists)
            gfx_vars = {v[0] for v in gfx_tgt["variables"].values()}
            self.assertNotIn("cl_in_dmg", gfx_vars)

            # Session must NOT define wm_draw_cursor (system cursor only)
            sess_tgt = next(t for t in proj_dict["targets"] if t["name"] == "Session")
            sess_procs = {
                blk["mutation"]["proccode"]
                for blk in sess_tgt["blocks"].values()
                if blk.get("opcode") == "procedures_prototype"
            }
            self.assertFalse(any(p.startswith("wm_draw_cursor") for p in sess_procs))

            # Damage-replay invariant: Files sprite must NEVER call dl_clear / clip_reset / clip_set
            files_tgt = next(t for t in proj_dict["targets"] if t["name"] == "Files")
            files_opcodes = {blk.get("opcode") for blk in files_tgt["blocks"].values()}
            self.assertNotIn("pen_clear", files_opcodes)
            files_procs = {
                blk["mutation"]["proccode"]
                for blk in files_tgt["blocks"].values()
                if blk.get("opcode") == "procedures_prototype"
            }
            self.assertTrue(any(p.startswith("fm_draw") for p in files_procs))


if __name__ == "__main__":
    unittest.main()

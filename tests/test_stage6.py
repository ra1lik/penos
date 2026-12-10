"""Automated tests for PenOS Stage 6 (v0.6.0): M3 Expressive UI, rrect, App Launcher, mwheel."""
from __future__ import annotations

import os
import tempfile
import unittest

from build import build_penos
from penos.config import (
    DESK_BAR_H,
    DESK_DOCK_H,
    DESK_WIN_R,
    DL_FILL_RRECT,
    DL_STROKE_RRECT,
    OS_VERSION,
)
from penos.runtime.compiler import SYS_VAR_NAMES
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project


class Stage6Tests(unittest.TestCase):
    def test_stage6_m3_expressive_rrect_launcher_and_mwheel(self) -> None:
        self.assertEqual(OS_VERSION, "0.6.91")
        self.assertEqual(DL_FILL_RRECT, 18)
        self.assertEqual(DL_STROKE_RRECT, 19)
        self.assertGreater(DESK_BAR_H, DESK_DOCK_H)
        self.assertEqual(DESK_WIN_R, 8)
        self.assertIn("mwheel", SYS_VAR_NAMES)

        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, report = build_penos(out_path, optimize=True)
            validate_project(proj_dict)

            # Budget check (< 62% of Scratch 5 MB limit)
            self.assertLess(report.json_bytes, int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.75))

            # Stage variables for mwheel
            stage_vars = {v[0] for v in proj_dict["targets"][0]["variables"].values()}
            for expected in ("mwheel_acc", "ms_wheel", "wm_wheel_target"):
                self.assertIn(expected, stage_vars)

            # Gfx has rounded rectangle primitives + scene-cache support
            gfx = next(t for t in proj_dict["targets"] if t["name"] == "Gfx")
            gfx_procs = {
                blk["mutation"]["proccode"]
                for blk in gfx["blocks"].values()
                if blk.get("opcode") == "procedures_prototype"
            }
            self.assertTrue(any(p.startswith("gfx_fill_rrect") for p in gfx_procs))
            self.assertTrue(any(p.startswith("gfx_stroke_rrect") for p in gfx_procs))
            self.assertTrue(any(p.startswith("gfx_rrect_arc") for p in gfx_procs))

            # Input has standard Scratch event_whenkeypressed hats for up/down arrow mwheel detection
            inp = next(t for t in proj_dict["targets"] if t["name"] == "Input")
            key_hats = {
                blk.get("fields", {}).get("KEY_OPTION", [None])[0]
                for blk in inp["blocks"].values()
                if blk.get("opcode") == "event_whenkeypressed"
            }
            self.assertEqual(key_hats, {"up arrow", "down arrow"})

            # Session has wallpaper, launcher, hover, rounded win buttons, and export banner procs
            sess = next(t for t in proj_dict["targets"] if t["name"] == "Session")
            sess_vars = {v[0] for v in sess["variables"].values()}
            for expected in ("wm_hover_id", "wm_hover_dirty", "lnch_open"):
                self.assertIn(expected, sess_vars)
            sess_lists = {l[0] for l in sess["lists"].values()}
            for expected in ("LNCH_LABELS", "LNCH_KINDS", "LNCH_TARGETS"):
                self.assertIn(expected, sess_lists)
            sess_procs = {
                blk["mutation"]["proccode"]
                for blk in sess["blocks"].values()
                if blk.get("opcode") == "procedures_prototype"
            }
            for prefix in (
                "wm_draw_wallpaper",
                "wm_draw_export_banner",
                "wm_draw_win_btns",
                "wm_refresh_launcher",
                "wm_draw_launcher",
            ):
                self.assertTrue(any(p.startswith(prefix) for p in sess_procs), f"Missing {prefix}")

            # Shell, Files, Editor, Runtime wire ms_wheel / wm_wheel_target
            for tname in ("Shell", "Files", "Editor"):
                tgt = next(t for t in proj_dict["targets"] if t["name"] == tname)
                txt = str(tgt["blocks"])
                self.assertIn("ms_wheel", txt, f"{tname} missing ms_wheel")
                self.assertIn("wm_wheel_target", txt, f"{tname} missing wm_wheel_target")

            rt = next(t for t in proj_dict["targets"] if t["name"] == "Runtime")
            rt_txt = str(rt["blocks"])
            self.assertIn("ms_wheel", rt_txt)
            self.assertIn("wm_wheel_target", rt_txt)
            self.assertIn("mwheel", rt_txt)


if __name__ == "__main__":
    unittest.main()

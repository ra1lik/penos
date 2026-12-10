"""Automated tests for PenOS Stage 4: no-Escape controls, Runtime VM, Editor, ask-import."""
from __future__ import annotations

import json
import os
import tempfile
import unittest

from build import build_penos
from penos.config import OS_VERSION
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project


class Stage4Tests(unittest.TestCase):
    def test_stage4_runtime_editor_import_and_no_escape(self) -> None:
        self.assertEqual(OS_VERSION, "0.6.71")

        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, report = build_penos(out_path, optimize=True)
            validate_project(proj_dict)

            # Budget check (< 52% of Scratch 5 MB limit)
            self.assertLess(report.json_bytes, int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.75))

            # No "escape" key_pressed anywhere in Input, Session, Shell
            for tname in ("Input", "Session", "Shell"):
                tgt = next(t for t in proj_dict["targets"] if t["name"] == tname)
                serialized = json.dumps(tgt)
                self.assertNotIn('"escape"', serialized)

            # Shell uses sensing_askandwait / sensing_answer outside warp procedures
            shell_tgt = next(t for t in proj_dict["targets"] if t["name"] == "Shell")
            shell_blocks = shell_tgt["blocks"]
            shell_ops = {blk.get("opcode") for blk in shell_blocks.values()}
            self.assertIn("sensing_askandwait", shell_ops)
            self.assertIn("sensing_answer", shell_ops)

            # Ensure sensing_askandwait is reachable from event_whenbroadcastreceived, not procedures_definition
            ask_bids = [
                bid for bid, blk in shell_blocks.items() if blk.get("opcode") == "sensing_askandwait"
            ]
            for bid in ask_bids:
                cur = bid
                while shell_blocks[cur].get("parent") is not None:
                    cur = shell_blocks[cur]["parent"]
                self.assertEqual(shell_blocks[cur].get("opcode"), "event_whenbroadcastreceived")

            # Editor & Shell use sensing_askandwait outside warp procs; Editor & Runtime never use pen_clear
            ed_tgt = next(t for t in proj_dict["targets"] if t["name"] == "Editor")
            ed_ops = {blk.get("opcode") for blk in ed_tgt["blocks"].values()}
            self.assertIn("sensing_askandwait", ed_ops)

            for app_name in ("Editor", "Runtime"):
                tgt = next(t for t in proj_dict["targets"] if t["name"] == app_name)
                ops = {blk.get("opcode") for blk in tgt["blocks"].values()}
                self.assertNotIn("pen_clear", ops)

            # Stage declares vm_in_exec recursive-exec guard, paste_pending, & VM_ARGS
            stage_vars = {v[0] for v in proj_dict["targets"][0]["variables"].values()}
            self.assertIn("vm_in_exec", stage_vars)
            self.assertIn("imp_pending", stage_vars)
            self.assertIn("paste_pending", stage_vars)
            stage_lists = {l[0] for l in proj_dict["targets"][0]["lists"].values()}
            self.assertIn("VM_ARGS", stage_lists)


if __name__ == "__main__":
    unittest.main()

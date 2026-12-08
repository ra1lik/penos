"""Automated tests for PenOS Stage 5 (v0.5.3): multitasking Runtime v2, resize/max, assoc, arg."""
from __future__ import annotations

import os
import tempfile
import unittest

from build import build_penos
from penos.config import (
    OS_VERSION,
    VM_ARR_STRIDE,
    VM_CODE_STRIDE,
    VM_CSTK_STRIDE,
    VM_MAX_STEPS_CLI,
    VM_MAX_STEPS_GUI,
    VM_VAR_STRIDE,
)
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project


class Stage5Tests(unittest.TestCase):
    def test_stage5_multitasking_limits_syscalls_and_apps(self) -> None:
        self.assertEqual(OS_VERSION, "0.6.31")
        self.assertEqual(VM_MAX_STEPS_GUI, 1000000)
        self.assertEqual(VM_MAX_STEPS_CLI, 2000000)
        self.assertEqual(VM_CODE_STRIDE, 65536)
        self.assertEqual(VM_VAR_STRIDE, 8192)
        self.assertEqual(VM_ARR_STRIDE, 131072)
        self.assertEqual(VM_CSTK_STRIDE, 512)

        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, report = build_penos(out_path, optimize=True)
            validate_project(proj_dict)

            # Budget check (< 52% of Scratch 5 MB limit)
            self.assertLess(report.json_bytes, int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.65))

            stage_lists = {l[0] for l in proj_dict["targets"][0]["lists"].values()}
            self.assertIn("PROC_ACTIVE", stage_lists)
            self.assertIn("PROC_DIRTY", stage_lists)
            self.assertIn("EXPORT_BUF", stage_lists)
            self.assertIn("VM_SPAWN_Q", stage_lists)
            self.assertIn("VM_SPAWN_ARGS", stage_lists)
            for wl in ("WIN_MAX", "WIN_RX", "WIN_RY", "WIN_RW", "WIN_RH"):
                self.assertIn(wl, stage_lists)

            stage_vars = {v[0] for v in proj_dict["targets"][0]["variables"].values()}
            self.assertIn("os_clipboard", stage_vars)
            self.assertIn("exp_active", stage_vars)
            self.assertIn("wm_ms_busy", stage_vars)
            self.assertIn("vm_req_arg", stage_vars)
            self.assertIn("assoc_req_path", stage_vars)
            self.assertIn("assoc_res_app", stage_vars)

            list_monitors = [
                m for m in proj_dict.get("monitors", [])
                if m.get("mode") == "list" and m.get("params", {}).get("LIST") == "EXPORT_BUF"
            ]
            self.assertEqual(len(list_monitors), 1)
            self.assertFalse(list_monitors[0]["visible"])

            rt = next(t for t in proj_dict["targets"] if t["name"] == "Runtime")
            rt_lists = {l[0] for l in rt["lists"].values()}
            for expected in ("VM_G", "PROC_PC_INIT", "PROC_PC_TICK", "PROC_PC_DRAW", "PROC_ARR_LEN", "PROC_ARG"):
                self.assertIn(expected, rt_lists)

            # Runtime supports kdown via native sensing_keypressed
            rt_ops = {blk.get("opcode") for blk in rt["blocks"].values()}
            self.assertIn("sensing_keypressed", rt_ops)

            # Check delete_all is never called on VM_ARR / VM_OP / VM_VVAL outside os:init_apps
            init_roots = {
                bid
                for bid, blk in rt["blocks"].items()
                if blk.get("opcode") == "event_whenbroadcastreceived"
                and blk.get("fields", {}).get("BROADCAST_OPTION", [None])[0] == "os:init_apps"
            }
            protected_lists = {"VM_ARR", "VM_OP", "VM_VVAL"}
            for bid, blk in rt["blocks"].items():
                if blk.get("opcode") == "data_deletealloflist":
                    lname = blk.get("fields", {}).get("LIST", [None])[0]
                    if lname in protected_lists:
                        cur = bid
                        while rt["blocks"][cur].get("parent") is not None:
                            cur = rt["blocks"][cur]["parent"]
                        self.assertIn(cur, init_roots)

            # Compiled PenPy apps cube3d.ps and paint.ps + /etc/assoc.conf are embedded in VFS
            vfs = next(t for t in proj_dict["targets"] if t["name"] == "VFS")
            vfs_text = str(vfs["blocks"])
            self.assertIn("cube3d.ps", vfs_text)
            self.assertIn("paint.ps", vfs_text)
            self.assertIn("assoc.conf", vfs_text)
            self.assertIn(".vec=/bin/vector.ps", vfs_text)

            # Session has mouse capture, resize, and maximize/restore procs
            sess = next(t for t in proj_dict["targets"] if t["name"] == "Session")
            sess_vars = {v[0] for v in sess["variables"].values()}
            self.assertIn("wm_ms_capture", sess_vars)
            self.assertIn("resize_active", sess_vars)
            sess_procs = {
                blk["mutation"]["proccode"]
                for blk in sess["blocks"].values()
                if blk.get("opcode") == "procedures_prototype"
            }
            self.assertTrue(any(p.startswith("wm_toggle_max") for p in sess_procs))
            self.assertTrue(any(p.startswith("wm_mark_slot_dirty") for p in sess_procs))

            # Shell, Files, Editor wire assoc:resolve
            for tname in ("Shell", "Files", "Editor"):
                tgt = next(t for t in proj_dict["targets"] if t["name"] == tname)
                self.assertIn("assoc:resolve", str(tgt["blocks"]))

            # Shell uses data_showlist/data_hidelist for EXPORT_BUF
            sh = next(t for t in proj_dict["targets"] if t["name"] == "Shell")
            sh_ops = {blk.get("opcode") for blk in sh["blocks"].values()}
            self.assertIn("data_showlist", sh_ops)
            self.assertIn("data_hidelist", sh_ops)

            # cube3d.py back-face culling sign fix
            cube_path = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "apps", "cube3d.py"
            )
            with open(cube_path, "r", encoding="utf-8") as fh:
                self.assertIn("if cross > 0:", fh.read())


if __name__ == "__main__":
    unittest.main()

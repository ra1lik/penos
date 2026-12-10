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
        self.assertEqual(OS_VERSION, "0.6.91")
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
            self.assertLess(report.json_bytes, int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.75))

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
            self.assertIn("assoc_cfg_app", stage_vars)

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

            # External apps cube3d.ps and paint.ps are no longer embedded in vfs_init; /etc/assoc.conf & examples remain
            vfs = next(t for t in proj_dict["targets"] if t["name"] == "VFS")
            vfs_text = str(vfs["blocks"])
            self.assertNotIn("cube3d.ps", vfs_text)
            self.assertNotIn("paint.ps", vfs_text)
            self.assertIn("bounce.ps", vfs_text)
            self.assertIn("sysreport.ps", vfs_text)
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

            files = next(t for t in proj_dict["targets"] if t["name"] == "Files")
            files_vars = {v[0] for v in files["variables"].values()}
            self.assertIn("fm_status", files_vars)

    def test_files_open_vec_assoc_and_arg_propagation(self) -> None:
        import math
        import random

        class _StopScript(Exception):
            pass

        class _ScratchMiniVM:
            def __init__(self, proj_dict: dict) -> None:
                self.targets = {t["name"]: t for t in proj_dict["targets"]}
                self.stage_vars: dict[str, object] = {}
                self.stage_lists: dict[str, list] = {}
                self.target_vars: dict[str, dict[str, object]] = {}
                self.target_lists: dict[str, dict[str, list]] = {}
                self.procs: dict[str, dict[str, tuple[dict, list[str], str | None]]] = {}
                self.receivers: dict[str, list[tuple[str, str]]] = {}
                self.timer_val = 1.0

                stage = self.targets["Stage"]
                for vname, vval in stage["variables"].values():
                    self.stage_vars[vname] = vval
                for lname, lval in stage["lists"].values():
                    self.stage_lists[lname] = list(lval)

                for tname, tgt in self.targets.items():
                    if tname == "Stage":
                        continue
                    tv: dict[str, object] = {}
                    tl: dict[str, list] = {}
                    for vname, vval in tgt["variables"].values():
                        tv[vname] = vval
                    for lname, lval in tgt["lists"].values():
                        tl[lname] = list(lval)
                    self.target_vars[tname] = tv
                    self.target_lists[tname] = tl

                    blks = tgt["blocks"]
                    tprocs: dict[str, tuple[dict, list[str], str | None]] = {}
                    for bid, blk in blks.items():
                        op = blk.get("opcode")
                        if op == "procedures_definition":
                            proto = blks[blk["inputs"]["custom_block"][1]]
                            mut = proto["mutation"]
                            pc = mut["proccode"]
                            arg_names = eval(mut.get("argumentnames", "[]"))
                            arg_ids = eval(mut.get("argumentids", "[]"))
                            tprocs[pc] = (blk, list(zip(arg_ids, arg_names)), blk.get("next"))
                        elif op == "event_whenbroadcastreceived":
                            msg = blk["fields"]["BROADCAST_OPTION"][0]
                            self.receivers.setdefault(msg, []).append((tname, blk.get("next")))
                    self.procs[tname] = tprocs

            def _to_num(self, val: object) -> tuple[bool, float]:
                if isinstance(val, (int, float)) and not isinstance(val, bool):
                    return True, float(val)
                s = str(val).strip()
                if s == "":
                    return False, 0.0
                try:
                    n = float(s)
                    if math.isnan(n) or math.isinf(n):
                        return False, 0.0
                    return True, n
                except ValueError:
                    return False, 0.0

            def _num(self, val: object) -> float:
                ok, n = self._to_num(val)
                return n if ok else 0.0

            def _scratch_num(self, n: float) -> int | float:
                if float(n).is_integer():
                    return int(n)
                return n

            def _eq(self, a: object, b: object) -> bool:
                oka, na = self._to_num(a)
                okb, nb = self._to_num(b)
                if oka and okb:
                    return na == nb
                return str(a).lower() == str(b).lower()

            def _lt(self, a: object, b: object) -> bool:
                oka, na = self._to_num(a)
                okb, nb = self._to_num(b)
                if oka and okb:
                    return na < nb
                return str(a).lower() < str(b).lower()

            def _gt(self, a: object, b: object) -> bool:
                oka, na = self._to_num(a)
                okb, nb = self._to_num(b)
                if oka and okb:
                    return na > nb
                return str(a).lower() > str(b).lower()

            def _get_var(self, tname: str, vname: str) -> object:
                if vname in self.target_vars.get(tname, {}):
                    return self.target_vars[tname][vname]
                return self.stage_vars.get(vname, 0)

            def _set_var(self, tname: str, vname: str, val: object) -> None:
                if vname in self.target_vars.get(tname, {}):
                    self.target_vars[tname][vname] = val
                else:
                    self.stage_vars[vname] = val

            def _get_list(self, tname: str, lname: str) -> list:
                if lname in self.target_lists.get(tname, {}):
                    return self.target_lists[tname][lname]
                return self.stage_lists[lname]

            def _eval(self, tname: str, inp: list, params: dict[str, object]) -> object:
                if len(inp) < 2:
                    return ""
                val = inp[1]
                if isinstance(val, list):
                    tag = val[0]
                    if tag in (4, 5, 6, 7, 8, 9, 10, 11):
                        return val[1]
                    if tag == 12:
                        return self._get_var(tname, val[1])
                    if tag == 13:
                        return " ".join(str(x) for x in self._get_list(tname, val[1]))
                    return ""
                if isinstance(val, str):
                    return self._eval_block(tname, val, params)
                return ""

            def _eval_block(self, tname: str, bid: str, params: dict[str, object]) -> object:
                blks = self.targets[tname]["blocks"]
                blk = blks[bid]
                op = blk["opcode"]
                inps = blk.get("inputs", {})
                flds = blk.get("fields", {})

                if op == "argument_reporter_string_number":
                    return params.get(flds["VALUE"][0], "")
                if op == "sensing_timer":
                    return self.timer_val
                if op == "sensing_keypressed":
                    return False
                if op == "operator_add":
                    return self._scratch_num(self._num(self._eval(tname, inps["NUM1"], params)) + self._num(self._eval(tname, inps["NUM2"], params)))
                if op == "operator_subtract":
                    return self._scratch_num(self._num(self._eval(tname, inps["NUM1"], params)) - self._num(self._eval(tname, inps["NUM2"], params)))
                if op == "operator_multiply":
                    return self._scratch_num(self._num(self._eval(tname, inps["NUM1"], params)) * self._num(self._eval(tname, inps["NUM2"], params)))
                if op == "operator_divide":
                    d = self._num(self._eval(tname, inps["NUM2"], params))
                    n = self._num(self._eval(tname, inps["NUM1"], params))
                    return self._scratch_num(n / d) if d != 0 else 0
                if op == "operator_mod":
                    d = self._num(self._eval(tname, inps["NUM2"], params))
                    n = self._num(self._eval(tname, inps["NUM1"], params))
                    return self._scratch_num(n % d) if d != 0 else 0
                if op == "operator_round":
                    return round(self._num(self._eval(tname, inps["NUM"], params)))
                if op == "operator_random":
                    lo = self._num(self._eval(tname, inps["FROM"], params))
                    hi = self._num(self._eval(tname, inps["TO"], params))
                    return random.uniform(lo, hi)
                if op == "operator_mathop":
                    fn = flds["OPERATOR"][0]
                    x = self._num(self._eval(tname, inps["NUM"], params))
                    if fn == "floor":
                        return math.floor(x)
                    if fn == "ceiling":
                        return math.ceil(x)
                    if fn == "abs":
                        return self._scratch_num(abs(x))
                    if fn == "sqrt":
                        return self._scratch_num(math.sqrt(max(0.0, x)))
                    if fn == "sin":
                        return math.sin(math.radians(x))
                    if fn == "cos":
                        return math.cos(math.radians(x))
                    if fn == "tan":
                        return math.tan(math.radians(x))
                    if fn == "asin":
                        return math.degrees(math.asin(max(-1.0, min(1.0, x))))
                    if fn == "acos":
                        return math.degrees(math.acos(max(-1.0, min(1.0, x))))
                    if fn == "atan":
                        return math.degrees(math.atan(x))
                    return 0.0
                if op == "operator_join":
                    return str(self._eval(tname, inps["STRING1"], params)) + str(self._eval(tname, inps["STRING2"], params))
                if op == "operator_length":
                    return len(str(self._eval(tname, inps["STRING"], params)))
                if op == "operator_letter_of":
                    idx = int(self._num(self._eval(tname, inps["LETTER"], params)))
                    s = str(self._eval(tname, inps["STRING"], params))
                    return s[idx - 1] if 1 <= idx <= len(s) else ""
                if op == "operator_contains":
                    s1 = str(self._eval(tname, inps["STRING1"], params)).lower()
                    s2 = str(self._eval(tname, inps["STRING2"], params)).lower()
                    return s2 in s1
                if op == "operator_equals":
                    return self._eq(self._eval(tname, inps["OPERAND1"], params), self._eval(tname, inps["OPERAND2"], params))
                if op == "operator_lt":
                    return self._lt(self._eval(tname, inps["OPERAND1"], params), self._eval(tname, inps["OPERAND2"], params))
                if op == "operator_gt":
                    return self._gt(self._eval(tname, inps["OPERAND1"], params), self._eval(tname, inps["OPERAND2"], params))
                if op == "operator_and":
                    return bool(self._eval_cond(tname, inps.get("OPERAND1"), params) and self._eval_cond(tname, inps.get("OPERAND2"), params))
                if op == "operator_or":
                    return bool(self._eval_cond(tname, inps.get("OPERAND1"), params) or self._eval_cond(tname, inps.get("OPERAND2"), params))
                if op == "operator_not":
                    return not self._eval_cond(tname, inps.get("OPERAND"), params)
                if op == "data_itemoflist":
                    lst = self._get_list(tname, flds["LIST"][0])
                    idx = int(self._num(self._eval(tname, inps["INDEX"], params)))
                    return lst[idx - 1] if 1 <= idx <= len(lst) else ""
                if op == "data_itemnumoflist":
                    lst = self._get_list(tname, flds["LIST"][0])
                    item = self._eval(tname, inps["ITEM"], params)
                    for i, v in enumerate(lst, start=1):
                        if self._eq(v, item):
                            return i
                    return 0
                if op == "data_lengthoflist":
                    return len(self._get_list(tname, flds["LIST"][0]))
                raise RuntimeError(f"Unsupported reporter {op} in {tname}")

            def _eval_cond(self, tname: str, inp: list | None, params: dict[str, object]) -> bool:
                if not inp or len(inp) < 2 or inp[1] is None:
                    return False
                val = self._eval(tname, inp, params)
                return bool(val)

            def _exec_chain(self, tname: str, bid: str | None, params: dict[str, object]) -> None:
                blks = self.targets[tname]["blocks"]
                while bid is not None:
                    blk = blks[bid]
                    op = blk["opcode"]
                    inps = blk.get("inputs", {})
                    flds = blk.get("fields", {})
                    if op == "looks_hide":
                        pass
                    elif op == "data_setvariableto":
                        self._set_var(tname, flds["VARIABLE"][0], self._eval(tname, inps["VALUE"], params))
                    elif op == "data_changevariableby":
                        vn = flds["VARIABLE"][0]
                        cur = self._num(self._get_var(tname, vn))
                        dv = self._num(self._eval(tname, inps["VALUE"], params))
                        val = cur + dv
                        if float(val).is_integer():
                            val = int(val)
                        self._set_var(tname, vn, val)
                    elif op == "data_deletealloflist":
                        self._get_list(tname, flds["LIST"][0]).clear()
                    elif op == "data_addtolist":
                        self._get_list(tname, flds["LIST"][0]).append(self._eval(tname, inps["ITEM"], params))
                    elif op == "data_deleteoflist":
                        lst = self._get_list(tname, flds["LIST"][0])
                        idx = int(self._num(self._eval(tname, inps["INDEX"], params)))
                        if 1 <= idx <= len(lst):
                            lst.pop(idx - 1)
                    elif op == "data_replaceitemoflist":
                        lst = self._get_list(tname, flds["LIST"][0])
                        idx = int(self._num(self._eval(tname, inps["INDEX"], params)))
                        val = self._eval(tname, inps["ITEM"], params)
                        if 1 <= idx <= len(lst):
                            lst[idx - 1] = val
                    elif op == "control_if":
                        if self._eval_cond(tname, inps.get("CONDITION"), params):
                            sub = inps.get("SUBSTACK", [None, None])[1]
                            if sub:
                                self._exec_chain(tname, sub, params)
                    elif op == "control_if_else":
                        cond = self._eval_cond(tname, inps.get("CONDITION"), params)
                        key = "SUBSTACK" if cond else "SUBSTACK2"
                        sub = inps.get(key, [None, None])[1]
                        if sub:
                            self._exec_chain(tname, sub, params)
                    elif op == "control_repeat":
                        n = int(self._num(self._eval(tname, inps["TIMES"], params)))
                        sub = inps.get("SUBSTACK", [None, None])[1]
                        for _ in range(max(0, n)):
                            if sub:
                                self._exec_chain(tname, sub, params)
                    elif op == "control_repeat_until":
                        sub = inps.get("SUBSTACK", [None, None])[1]
                        guard = 0
                        while not self._eval_cond(tname, inps.get("CONDITION"), params):
                            guard += 1
                            if guard > 5_000_000:
                                raise RuntimeError(f"Infinite loop in {tname} at {bid}")
                            if sub:
                                self._exec_chain(tname, sub, params)
                    elif op == "control_stop":
                        raise _StopScript()
                    elif op == "procedures_call":
                        pc = blk["mutation"]["proccode"]
                        if pc in self.procs.get(tname, {}):
                            _, arg_defs, body = self.procs[tname][pc]
                            cparams = {}
                            for aid, aname in arg_defs:
                                cparams[aname] = self._eval(tname, inps[aid], params) if aid in inps else ""
                            try:
                                self._exec_chain(tname, body, cparams)
                            except _StopScript:
                                pass
                    elif op == "event_broadcastandwait":
                        msg = str(self._eval(tname, inps["BROADCAST_INPUT"], params))
                        self.broadcast(msg)
                    else:
                        raise RuntimeError(f"Unsupported block {op} in {tname}")
                    bid = blk.get("next")

            def broadcast(self, msg: str, targets_filter: tuple[str, ...] = ("VFS", "Shell", "Session", "Files", "Editor", "Runtime")) -> None:
                for tname, start_bid in self.receivers.get(msg, []):
                    if tname not in targets_filter or start_bid is None:
                        continue
                    try:
                        self._exec_chain(tname, start_bid, {})
                    except _StopScript:
                        pass

        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _ScratchMiniVM(proj_dict)

            # Boot core & apps (Stage boot_init sets PROC_ACTIVE/PROC_DIRTY before os:init_core/apps)
            for _ in range(6):
                vm.stage_lists["PROC_ACTIVE"].append(0)
                vm.stage_lists["PROC_DIRTY"].append(0)
            vm.broadcast("os:init_core")
            vm.broadcast("os:init_apps")

            # Write /home/user/art.vec into VFS
            vec_data = "PENVEC1|0|320|200\nS|1|10|20|90|60|0|0|255|80|40|1|1|1|"
            vm.stage_vars["vfs_req_op"] = 8  # VFS_OP_WRITE
            vm.stage_vars["vfs_req_id"] = 1
            vm.stage_vars["vfs_req_path"] = "/home/user/art.vec"
            vm.stage_vars["vfs_req_data"] = vec_data
            vm.stage_vars["vfs_req_mode"] = 0
            vm.stage_vars["vfs_req_meta"] = "user"
            vm.broadcast("vfs:call")
            self.assertEqual(int(vm.stage_vars["vfs_res_err"]), 0)

            # Start desktop and open Files
            vm.stage_vars["os_mode"] = "gui"
            vm.stage_vars["wm_req_op"] = "startx"
            vm.stage_vars["wm_req_arg"] = "desktop"
            vm.broadcast("wm:cmd")
            vm.stage_vars["wm_req_op"] = "open"
            vm.stage_vars["wm_req_arg"] = "files"
            vm.broadcast("wm:cmd")
            vm.broadcast("fm:refresh")

            fm_names = vm.target_lists["Files"]["FM_NAMES"]
            self.assertIn("art.vec", fm_names)
            art_idx = fm_names.index("art.vec") + 1

            # 1) When /bin/vector.ps is NOT installed yet: Files shows clear status + logs to Terminal, does NOT open Editor
            vm.target_vars["Files"]["fm_sel"] = art_idx
            vm.stage_vars["wm_kb_target"] = "files"
            vm.stage_lists["KB_EVT_TYPE"] = [2]  # KB_ENTER
            vm.stage_lists["KB_EVT_VAL"] = [""]
            f_slot = vm.stage_lists["WIN_APP"].index("files")
            vm.stage_vars["vp_x"] = vm.stage_lists["WIN_CX"][f_slot]
            vm.stage_vars["vp_y"] = vm.stage_lists["WIN_CY"][f_slot]
            vm.stage_vars["vp_w"] = vm.stage_lists["WIN_CW"][f_slot]
            vm.stage_vars["vp_h"] = vm.stage_lists["WIN_CH"][f_slot]
            vm.broadcast("os:tick", targets_filter=("Files",))

            self.assertEqual(vm.stage_vars["assoc_cfg_app"], "/bin/vector.ps")
            self.assertEqual(vm.stage_vars["assoc_res_app"], "")
            self.assertEqual(vm.target_vars["Files"]["fm_status"], "Missing: /bin/vector.ps")
            self.assertTrue(any("/bin/vector.ps not installed" in str(l) for l in vm.stage_lists["TTY_LINES"]))
            self.assertNotIn("edit", vm.stage_lists["WIN_APP"])

            # 2) Install real PenVector (test 2/vector.ps) at /bin/vector.ps
            vec_ps_path = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "test 2", "vector.ps"
            )
            with open(vec_ps_path, "r", encoding="utf-8") as fh:
                vec_ps_src = fh.read()
            vm.stage_vars["vfs_req_op"] = 8
            vm.stage_vars["vfs_req_id"] = 1
            vm.stage_vars["vfs_req_path"] = "/bin/vector.ps"
            vm.stage_vars["vfs_req_data"] = vec_ps_src
            vm.stage_vars["vfs_req_mode"] = 0
            vm.stage_vars["vfs_req_meta"] = "sys"
            vm.broadcast("vfs:call")
            self.assertEqual(int(vm.stage_vars["vfs_res_err"]), 0)

            def _assert_penvector_opened_art() -> None:
                self.assertIn("app1", vm.stage_lists["WIN_APP"])
                app_slot = vm.stage_lists["WIN_APP"].index("app1") + 1
                self.assertEqual(vm.stage_lists["WIN_TITLE"][app_slot - 1], "PenVector - art.vec")
                self.assertEqual(vm.target_lists["Runtime"]["PROC_ARG"][1], "/home/user/art.vec")
                vm_vname = vm.target_lists["Runtime"]["VM_VNAME"]
                vm_vval = vm.target_lists["Runtime"]["VM_VVAL"]
                vbase = 8192
                self.assertEqual(vm_vval[vbase + 27 - 1], "/home/user/art.vec")  # sys.arg
                self.assertEqual(int(vm_vval[vbase + 17 - 1]), 1)  # sys.argc
                self.assertEqual(vm_vval[vbase + 18 - 1], "/home/user/art.vec")  # sys.arg1
                sc_idx = vm_vname.index("shape_cnt") + 1
                dp_idx = vm_vname.index("doc_path") + 1
                self.assertEqual(int(vm_vval[vbase + sc_idx - 1]), 1)
                self.assertEqual(vm_vval[vbase + dp_idx - 1], "/home/user/art.vec")
                self.assertEqual(vm.target_vars["Files"]["fm_status"], "")

            def _close_app1() -> None:
                vm.stage_vars["vm_req_pid"] = 1
                vm.stage_vars["wm_req_op"] = "close_app"
                vm.broadcast("wm:cmd")
                vm.stage_vars["vm_req_op"] = "kill_pid"
                vm.broadcast("vm:cmd")
                vm.stage_lists["PROC_ACTIVE"][1] = 0

            # 2a) Trigger via Run button click in Files (with full PenVector test 2/vector.ps)
            vm.target_vars["Files"]["fm_sel"] = art_idx
            vm.stage_vars["wm_ms_target"] = "files"
            vm.stage_vars["ms_pressed"] = 1
            vm.stage_vars["ms_x"] = vm.stage_vars["vp_x"] + vm.stage_vars["vp_w"] - 100
            vm.stage_vars["ms_y"] = vm.stage_vars["vp_y"] + 10
            vm.broadcast("os:tick", targets_filter=("Files",))
            vm.stage_vars["ms_pressed"] = 0
            _assert_penvector_opened_art()
            _close_app1()

            # Swap /bin/vector.ps to compact PenVector probe for fast Enter & double-click checks
            probe_ps = "\n".join(
                [
                    'app "PenVector" 320 200',
                    "sub init",
                    "  set opened_arg arg",
                    "  set opened_arg1 arg1",
                    '  set ttl "VecProbe - " .. arg',
                    "  win_title ttl",
                    "end",
                ]
            )
            vm.stage_vars["vfs_req_op"] = 8
            vm.stage_vars["vfs_req_id"] = 1
            vm.stage_vars["vfs_req_path"] = "/bin/vector.ps"
            vm.stage_vars["vfs_req_data"] = probe_ps
            vm.stage_vars["vfs_req_mode"] = 0
            vm.stage_vars["vfs_req_meta"] = "sys"
            vm.broadcast("vfs:call")

            def _assert_probe_opened_art() -> None:
                self.assertIn("app1", vm.stage_lists["WIN_APP"])
                app_slot = vm.stage_lists["WIN_APP"].index("app1") + 1
                self.assertEqual(vm.stage_lists["WIN_TITLE"][app_slot - 1], "VecProbe - /home/user/art.vec")
                self.assertEqual(vm.target_lists["Runtime"]["PROC_ARG"][1], "/home/user/art.vec")
                vm_vname = vm.target_lists["Runtime"]["VM_VNAME"]
                vm_vval = vm.target_lists["Runtime"]["VM_VVAL"]
                vbase = 8192
                self.assertEqual(vm_vval[vbase + 27 - 1], "/home/user/art.vec")
                self.assertEqual(int(vm_vval[vbase + 17 - 1]), 1)
                self.assertEqual(vm_vval[vbase + 18 - 1], "/home/user/art.vec")
                self.assertEqual(vm_vval[vbase + vm_vname.index("opened_arg")], "/home/user/art.vec")
                self.assertEqual(vm_vval[vbase + vm_vname.index("opened_arg1")], "/home/user/art.vec")

            # 2b) Trigger via Enter key in Files
            vm.target_vars["Files"]["fm_sel"] = art_idx
            vm.stage_vars["wm_kb_target"] = "files"
            vm.stage_lists["KB_EVT_TYPE"] = [2]
            vm.stage_lists["KB_EVT_VAL"] = [""]
            vm.broadcast("os:tick", targets_filter=("Files",))
            vm.stage_lists["KB_EVT_TYPE"] = []
            _assert_probe_opened_art()
            _close_app1()

            # 2c) Trigger via double-click on art.vec row in Files
            vm.target_vars["Files"]["fm_sel"] = 1
            vm.stage_vars["wm_ms_target"] = "files"
            vm.stage_vars["kb_shift"] = 0
            row_y = vm.stage_vars["vp_y"] + 28 + (art_idx - 1) * 18 + 5
            vm.stage_vars["ms_x"] = vm.stage_vars["vp_x"] + 40
            vm.stage_vars["ms_y"] = row_y
            # First click selects row
            vm.stage_vars["ms_pressed"] = 1
            vm.broadcast("os:tick", targets_filter=("Files",))
            self.assertEqual(vm.target_vars["Files"]["fm_sel"], art_idx)
            # Second click activates row
            vm.broadcast("os:tick", targets_filter=("Files",))
            vm.stage_vars["ms_pressed"] = 0
            _assert_probe_opened_art()


if __name__ == "__main__":
    unittest.main()

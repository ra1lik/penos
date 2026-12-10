"""Real Scratch-block tests for PenOS v0.6.5: VFS snapshots, live /etc/settings.cfg, and SYS_CLIPBOARD."""
from __future__ import annotations

import math
import os
import random
import tempfile
import unittest

from build import build_penos
from penos.config import OS_VERSION, THEME_PRESETS
from penos.wm.motion import MotionSim, anim_progress
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project
from tools.py2ps import compile_source


class _StopScript(Exception):
    pass


class _MiniScratchVM:
    """Mini Scratch 3.0 block interpreter for real-block integration testing."""

    def __init__(self, proj_dict: dict) -> None:
        self.targets = {t["name"]: t for t in proj_dict["targets"]}
        self.stage_vars: dict[str, object] = {}
        self.stage_lists: dict[str, list] = {}
        self.target_vars: dict[str, dict[str, object]] = {}
        self.target_lists: dict[str, dict[str, list]] = {}
        self.procs: dict[str, dict[str, tuple[dict, list[str], str | None]]] = {}
        self.receivers: dict[str, list[tuple[str, str]]] = {}
        self.timer_val = 1.0
        self.answer_queue: list[str] = []
        self.last_answer: str = ""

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
        if op == "sensing_answer":
            return self.last_answer
        if op == "sensing_keypressed":
            return False
        if op == "operator_add":
            return self._scratch_num(
                self._num(self._eval(tname, inps["NUM1"], params))
                + self._num(self._eval(tname, inps["NUM2"], params))
            )
        if op == "operator_subtract":
            return self._scratch_num(
                self._num(self._eval(tname, inps["NUM1"], params))
                - self._num(self._eval(tname, inps["NUM2"], params))
            )
        if op == "operator_multiply":
            return self._scratch_num(
                self._num(self._eval(tname, inps["NUM1"], params))
                * self._num(self._eval(tname, inps["NUM2"], params))
            )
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
            return 0.0
        if op == "operator_join":
            return str(self._eval(tname, inps["STRING1"], params)) + str(
                self._eval(tname, inps["STRING2"], params)
            )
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
            return self._eq(
                self._eval(tname, inps["OPERAND1"], params),
                self._eval(tname, inps["OPERAND2"], params),
            )
        if op == "operator_lt":
            return self._lt(
                self._eval(tname, inps["OPERAND1"], params),
                self._eval(tname, inps["OPERAND2"], params),
            )
        if op == "operator_gt":
            return self._gt(
                self._eval(tname, inps["OPERAND1"], params),
                self._eval(tname, inps["OPERAND2"], params),
            )
        if op == "operator_and":
            return bool(
                self._eval_cond(tname, inps.get("OPERAND1"), params)
                and self._eval_cond(tname, inps.get("OPERAND2"), params)
            )
        if op == "operator_or":
            return bool(
                self._eval_cond(tname, inps.get("OPERAND1"), params)
                or self._eval_cond(tname, inps.get("OPERAND2"), params)
            )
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
        return bool(self._eval(tname, inp, params))

    def _exec_chain(self, tname: str, bid: str | None, params: dict[str, object]) -> None:
        blks = self.targets[tname]["blocks"]
        while bid is not None:
            blk = blks[bid]
            op = blk["opcode"]
            inps = blk.get("inputs", {})
            flds = blk.get("fields", {})
            if op in ("looks_hide", "data_showlist", "data_hidelist"):
                pass
            elif op == "sensing_askandwait":
                self.last_answer = self.answer_queue.pop(0) if self.answer_queue else ""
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
            elif op == "data_insertatlist":
                lst = self._get_list(tname, flds["LIST"][0])
                idx = int(self._num(self._eval(tname, inps["INDEX"], params)))
                val = self._eval(tname, inps["ITEM"], params)
                lst.insert(max(0, min(len(lst), idx - 1)), val)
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

    def broadcast(
        self,
        msg: str,
        targets_filter: tuple[str, ...] = ("VFS", "Shell", "Pkg", "Session", "Files", "Editor", "Runtime"),
    ) -> None:
        for tname, start_bid in self.receivers.get(msg, []):
            if tname not in targets_filter or start_bid is None:
                continue
            try:
                self._exec_chain(tname, start_bid, {})
            except _StopScript:
                pass

    def boot(self) -> None:
        stage = self.targets["Stage"]
        for vname, vval in stage["variables"].values():
            self.stage_vars[vname] = vval
        for lname, lval in stage["lists"].values():
            self.stage_lists[lname] = list(lval)
        self.stage_lists["PROC_ACTIVE"] = [0] * 6
        self.stage_lists["PROC_DIRTY"] = [0] * 6
        self.broadcast("os:init_core")
        self.broadcast("os:init_apps")

    def run_shell(self, cmd: str) -> None:
        self.stage_vars["sh_ext_cmd"] = cmd
        self.broadcast("sh:exec_ext", targets_filter=("Shell",))
        if int(self.stage_vars.get("imp_pending", 0)) == 1:
            self.broadcast("os:import", targets_filter=("Shell",))
        if int(self.stage_vars.get("snap_pending", 0)) == 1:
            self.broadcast("os:snap_load", targets_filter=("Shell",))

    def vfs_write(self, path: str, data: str, meta: str = "user") -> None:
        self.stage_vars["vfs_req_op"] = 8
        self.stage_vars["vfs_req_id"] = 1
        self.stage_vars["vfs_req_path"] = path
        self.stage_vars["vfs_req_data"] = data
        self.stage_vars["vfs_req_mode"] = 0
        self.stage_vars["vfs_req_meta"] = meta
        self.broadcast("vfs:call", targets_filter=("VFS",))

    def vfs_read(self, path: str) -> tuple[int, str]:
        self.stage_vars["vfs_req_op"] = 7
        self.stage_vars["vfs_req_id"] = 1
        self.stage_vars["vfs_req_path"] = path
        self.broadcast("vfs:call", targets_filter=("VFS",))
        return int(self.stage_vars["vfs_res_err"]), str(self.stage_vars["vfs_res_data"])


class V065Tests(unittest.TestCase):
    def test_build_budget_and_version(self) -> None:
        self.assertEqual(OS_VERSION, "0.6.91")
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, report = build_penos(out_path, optimize=True)
            validate_project(proj_dict)
            self.assertLessEqual(report.json_bytes, int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.75))
            stage_vars = {v[0] for v in proj_dict["targets"][0]["variables"].values()}
            for expected in (
                "SYS_CLIPBOARD",
                "snap_pending",
                "wm_active",
                "snap_wm_env",
                "cfg_theme",
                "cfg_accent",
                "cfg_wallpaper",
                "cfg_anim_scale",
                "cfg_show_fps",
                "cfg_win_radius",
                "th_surface",
                "th_primary",
            ):
                self.assertIn(expected, stage_vars)

    def test_vfs_snapshot_roundtrip_special_chars_and_reloads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _MiniScratchVM(proj_dict)
            vm.boot()

            ps_code = 'app "MyTool" 220 140\nsub init\n  set s "a:b|c;\\\\n\\"hi\\""\n  print s\nend'
            vec_code = "PENVEC1|0|320|200\nS|1|10|20|90|60|0|0|255|80|40|1|1|1|"
            vm.vfs_write("/bin/mytool.ps", ps_code)
            vm.vfs_write("/home/user/art/scene.vec", "")
            vm.stage_vars["vfs_req_op"] = 5  # VFS_OP_MKDIR
            vm.stage_vars["vfs_req_id"] = 1
            vm.stage_vars["vfs_req_path"] = "/home/user/art"
            vm.broadcast("vfs:call", targets_filter=("VFS",))
            vm.vfs_write("/home/user/art/scene.vec", vec_code)
            vm.vfs_write("/tmp/scratch.txt", "should_not_export")
            vm.run_shell("cfg set theme ocean")
            vm.run_shell("assoc .vec /bin/mytool.ps")

            vm.run_shell("snap save")
            self.assertEqual(int(vm.stage_vars["exp_active"]), 1)
            export_buf = vm.stage_lists["EXPORT_BUF"]
            self.assertEqual(len(export_buf), 1)
            snap_str = str(export_buf[0])
            self.assertTrue(snap_str.startswith("PENOS_SNAP1|"))
            self.assertNotIn("\n", snap_str)
            self.assertNotIn("/tmp/scratch.txt", snap_str)

            # Reset VFS completely (simulating TurboWarp restart)
            vm.boot()
            self.assertEqual(vm.vfs_read("/bin/mytool.ps")[0], 1)  # NOT_FOUND
            self.assertEqual(vm.vfs_read("/home/user/art/scene.vec")[0], 1)
            self.assertEqual(vm.stage_vars["cfg_theme"], "dark")

            # Restore via snap load (ask_and_wait)
            vm.answer_queue.append(snap_str)
            vm.run_shell("snap load")

            err_ps, got_ps = vm.vfs_read("/bin/mytool.ps")
            err_vec, got_vec = vm.vfs_read("/home/user/art/scene.vec")
            self.assertEqual(err_ps, 0)
            self.assertEqual(got_ps, ps_code)
            self.assertEqual(err_vec, 0)
            self.assertEqual(got_vec, vec_code)
            self.assertEqual(vm.stage_vars["cfg_theme"], "ocean")
            self.assertEqual(int(vm.stage_vars["th_surface"]), THEME_PRESETS["ocean"]["surface"])
            self.assertIn("mytool", vm.target_lists["Session"]["LNCH_LABELS"])

            vm.stage_vars["assoc_req_path"] = "/home/user/art/scene.vec"
            vm.broadcast("assoc:resolve", targets_filter=("Shell",))
            self.assertEqual(vm.stage_vars["assoc_res_app"], "/bin/mytool.ps")

            # Invalid snapshot must fail gracefully
            vm.answer_queue.append("BAD_SNAP|123")
            vm.run_shell("snap load")
            self.assertTrue(any("invalid snapshot" in str(l) for l in vm.stage_lists["TTY_LINES"]))

    def test_snapshot_full_desktop_roundtrip_and_auto_startx(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _MiniScratchVM(proj_dict)
            vm.boot()

            # 1. Install desktop and start graphical session
            vm.run_shell("pkg install desktop")
            vm.run_shell("startx desktop")
            self.assertEqual(int(vm.stage_vars["wm_active"]), 1)
            self.assertEqual(vm.stage_vars["os_mode"], "gui")
            self.assertEqual(vm.stage_vars["wm_env"], "desktop")

            # 2. Change live settings (theme + anim_scale)
            vm.run_shell("cfg set theme ocean")
            vm.run_shell("cfg set anim_scale 0.5")

            # 3. Overwrite boot files (even with meta='boot' -> must clear 'boot') and import/create across VFS
            vm.vfs_write("/etc/assoc.conf", ".vec=/bin/vector.ps\n.txt=/bin/note.ps", meta="boot")
            vm.answer_queue.append('app "ToolA" 200 140; sub init; print "A"; end')
            vm.run_shell("import /bin/toola.ps")
            vm.answer_queue.append('app "ToolB" 200 140; sub init; print "B"; end')
            vm.run_shell("import /home/user/toolb.ps")
            vm.run_shell("mkdir /usr/local")
            vm.vfs_write("/usr/local/data.txt", "usr_payload")
            vm.vfs_write("/root_note.txt", "root_payload")
            vm.vfs_write("/tmp/ignore.txt", "tmp_ignored")

            # 4. Save snapshot from active desktop session
            vm.run_shell("snap save")
            snap_str = str(vm.stage_lists["EXPORT_BUF"][0])
            self.assertIn("/bin/desktop", snap_str)
            self.assertIn("/etc/pkg.db", snap_str)
            self.assertIn("/etc/settings.cfg", snap_str)
            self.assertIn("/etc/assoc.conf", snap_str)
            self.assertIn("/bin/toola.ps", snap_str)
            self.assertIn("/home/user/toolb.ps", snap_str)
            self.assertIn("/usr/local/data.txt", snap_str)
            self.assertIn("/root_note.txt", snap_str)
            self.assertNotIn("/tmp/ignore.txt", snap_str)

            # 5. Clean reboot into TTY
            vm.boot()
            self.assertEqual(int(vm.stage_vars["wm_active"]), 0)
            self.assertEqual(vm.stage_vars["os_mode"], "tty")
            self.assertEqual(vm.stage_vars["cfg_theme"], "dark")
            self.assertEqual(float(vm.stage_vars["cfg_anim_scale"]), 1.0)
            self.assertEqual(vm.vfs_read("/bin/toola.ps")[0], 1)
            self.assertEqual(vm.vfs_read("/usr/local/data.txt")[0], 1)
            self.assertEqual(vm.vfs_read("/root_note.txt")[0], 1)

            # 6. Load snapshot from TTY -> restores files, settings, packages, launcher & auto-starts desktop
            vm.answer_queue.append(snap_str)
            vm.run_shell("snap load")

            self.assertEqual(vm.vfs_read("/bin/toola.ps")[0], 0)
            self.assertEqual(vm.vfs_read("/home/user/toolb.ps")[0], 0)
            self.assertEqual(vm.vfs_read("/usr/local/data.txt"), (0, "usr_payload"))
            self.assertEqual(vm.vfs_read("/root_note.txt"), (0, "root_payload"))
            self.assertIn(".txt=/bin/note.ps", vm.vfs_read("/etc/assoc.conf")[1])
            self.assertIn("desktop=1.0.0", vm.vfs_read("/etc/pkg.db")[1])

            self.assertEqual(vm.stage_vars["cfg_theme"], "ocean")
            self.assertEqual(float(vm.stage_vars["cfg_anim_scale"]), 0.5)
            self.assertEqual(int(vm.stage_vars["th_surface"]), THEME_PRESETS["ocean"]["surface"])
            self.assertIn("toola", vm.target_lists["Session"]["LNCH_LABELS"])

            self.assertEqual(int(vm.stage_vars["wm_active"]), 1)
            self.assertEqual(vm.stage_vars["os_mode"], "gui")
            self.assertEqual(vm.stage_vars["wm_env"], "desktop")
            self.assertEqual(int(vm.target_vars["Session"]["wm_full_dirty"]), 1)

            vm.timer_val = 2.0
            vm.broadcast("os:draw", targets_filter=("Session",))
            self.assertGreater(len(vm.stage_lists["DL_OP"]), 0)
            self.assertIn("Terminal", vm.stage_lists["WIN_TITLE"])

    def test_live_settings_shell_and_penpy_syscalls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _MiniScratchVM(proj_dict)
            vm.boot()

            # Shell cfg commands
            vm.run_shell("cfg set theme light")
            self.assertEqual(vm.stage_vars["cfg_theme"], "light")
            self.assertEqual(int(vm.stage_vars["th_surface"]), THEME_PRESETS["light"]["surface"])

            vm.run_shell("cfg set accent #ff6600")
            self.assertEqual(int(vm.stage_vars["th_primary"]), 0xFF6600)

            vm.run_shell("cfg set wallpaper #102030")
            self.assertEqual(int(vm.stage_vars["th_wall_col"]), 0x102030)
            self.assertEqual(int(vm.stage_vars["th_wall_mode"]), 2)

            vm.run_shell("cfg set win_radius 4")
            self.assertEqual(int(vm.stage_vars["cfg_win_radius"]), 4)

            # Compile a real PenPy script using sys.cfg_set / sys.cfg_get / sys.cfg_reload
            py_src = (
                "from penos import sys\n"
                'sys.cfg_set("theme", "sunset")\n'
                'sys.cfg_set("anim_scale", 0)\n'
                'sys.cfg_set("show_fps", 0)\n'
                'cur: str = sys.cfg_get("theme")\n'
                'sys.print(f"THEME={cur}")\n'
            )
            ps_src, stats = compile_source(py_src)
            self.assertEqual(stats.warnings, [])
            vm.vfs_write("/home/user/cfgtest.ps", ps_src)
            vm.run_shell("run /home/user/cfgtest.ps")

            self.assertEqual(vm.stage_vars["cfg_theme"], "sunset")
            self.assertEqual(int(vm.stage_vars["th_surface"]), THEME_PRESETS["sunset"]["surface"])
            self.assertEqual(float(vm.stage_vars["cfg_anim_scale"]), 0.0)
            self.assertEqual(int(vm.stage_vars["cfg_show_fps"]), 0)
            self.assertTrue(any("THEME=sunset" in str(l) for l in vm.stage_lists["TTY_LINES"]))

            err_cfg, cfg_txt = vm.vfs_read("/etc/settings.cfg")
            self.assertEqual(err_cfg, 0)
            self.assertIn("theme=sunset", cfg_txt)
            self.assertIn("anim_scale=0", cfg_txt)
            self.assertIn("show_fps=0", cfg_txt)

            # Verify Session wm_anim_step handles anim_scale=0 without div-by-zero
            vm.stage_vars["os_mode"] = "gui"
            vm.stage_vars["wm_req_op"] = "startx"
            vm.stage_vars["wm_req_arg"] = "desktop"
            vm.broadcast("wm:cmd", targets_filter=("Session",))
            vm.timer_val = 2.0
            vm.broadcast("os:draw", targets_filter=("Session",))
            self.assertEqual(int(vm.target_vars["Session"]["wa_kind"]), 0)

            # Verify show_fps=0 hides FPS badge in dock
            dl_str = [str(x) for x in vm.stage_lists["DL_STR"]]
            self.assertFalse(any(s.startswith("FPS ") for s in dl_str))

            # MotionSim reference check for anim_scale=0
            self.assertEqual(anim_progress(1.0, 1.0, 0.2, anim_scale=0.0), 1.0)
            sim = MotionSim()
            sim.anim_scale = 0.0
            sim.open_window(1.0, 20, 20, 200, 150)
            sim.step(1.0)
            self.assertEqual(sim.wa_kind, 0)
            self.assertFalse(sim.step(1.0))

            # cfg reset restores defaults
            vm.run_shell("cfg reset")
            self.assertEqual(vm.stage_vars["cfg_theme"], "dark")
            self.assertEqual(int(vm.stage_vars["cfg_show_fps"]), 1)

    def test_sys_clipboard_shell_ps_files_editor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, f"penos-v{OS_VERSION}.sb3")
            proj_dict, _ = build_penos(out_path, optimize=False)
            vm = _MiniScratchVM(proj_dict)
            vm.boot()

            # 1) Shell -> PenPy -> Shell
            vm.run_shell('clip set "hello penos"')
            self.assertEqual(vm.stage_vars["SYS_CLIPBOARD"], "hello penos")

            py_src = (
                "from penos import sys\n"
                "got: str = sys.clip_get()\n"
                'sys.print(f"CLIP={got}")\n'
                'sys.clip_set("from_ps_app")\n'
            )
            ps_src, _ = compile_source(py_src)
            vm.vfs_write("/home/user/cliptest.ps", ps_src)
            vm.run_shell("run /home/user/cliptest.ps")
            self.assertTrue(any("CLIP=hello penos" in str(l) for l in vm.stage_lists["TTY_LINES"]))
            self.assertEqual(vm.stage_vars["SYS_CLIPBOARD"], "from_ps_app")

            vm.stage_lists["TTY_LINES"].clear()
            vm.run_shell("clip get")
            self.assertTrue(any("from_ps_app" in str(l) for l in vm.stage_lists["TTY_LINES"]))

            # 2) Files Cp button copies selected full path
            vm.stage_vars["os_mode"] = "gui"
            vm.stage_vars["wm_req_op"] = "startx"
            vm.stage_vars["wm_req_arg"] = "desktop"
            vm.broadcast("wm:cmd", targets_filter=("Session",))
            vm.stage_vars["wm_req_op"] = "open"
            vm.stage_vars["wm_req_arg"] = "files"
            vm.broadcast("wm:cmd", targets_filter=("Session",))
            vm.broadcast("fm:refresh", targets_filter=("Files",))

            fm_names = vm.target_lists["Files"]["FM_NAMES"]
            readme_idx = fm_names.index("readme.txt") + 1
            vm.target_vars["Files"]["fm_sel"] = readme_idx
            f_slot = vm.stage_lists["WIN_APP"].index("files")
            vm.stage_vars["vp_x"] = vm.stage_lists["WIN_CX"][f_slot]
            vm.stage_vars["vp_y"] = vm.stage_lists["WIN_CY"][f_slot]
            vm.stage_vars["vp_w"] = vm.stage_lists["WIN_CW"][f_slot]
            vm.stage_vars["vp_h"] = vm.stage_lists["WIN_CH"][f_slot]
            vm.stage_vars["wm_ms_target"] = "files"
            vm.stage_vars["ms_pressed"] = 1
            vm.stage_vars["ms_x"] = vm.stage_vars["vp_x"] + vm.stage_vars["vp_w"] - 166
            vm.stage_vars["ms_y"] = vm.stage_vars["vp_y"] + 10
            vm.broadcast("os:tick", targets_filter=("Files",))
            vm.stage_vars["ms_pressed"] = 0
            self.assertEqual(vm.stage_vars["SYS_CLIPBOARD"], "/home/user/readme.txt")

            # 3) Editor Ps pastes SYS_CLIPBOARD and Cp copies current line
            vm.stage_vars["ed_req_path"] = "/home/user/note.txt"
            vm.broadcast("ed:open", targets_filter=("Editor",))
            vm.stage_vars["wm_req_op"] = "open"
            vm.stage_vars["wm_req_arg"] = "edit"
            vm.broadcast("wm:cmd", targets_filter=("Session",))
            e_slot = vm.stage_lists["WIN_APP"].index("edit")
            vm.stage_vars["wm_ms_target"] = "edit"
            vm.stage_vars["ms_pressed"] = 1
            vm.stage_vars["ms_x"] = vm.stage_lists["WIN_CX"][e_slot] + 140  # Ps button
            vm.stage_vars["ms_y"] = vm.stage_lists["WIN_CY"][e_slot] + 10
            vm.broadcast("os:tick", targets_filter=("Editor",))
            self.assertEqual(vm.target_lists["Editor"]["ED_LINES"][0], "/home/user/readme.txt")

            vm.target_lists["Editor"]["ED_LINES"][0] = "edited_line_42"
            vm.stage_vars["ms_x"] = vm.stage_lists["WIN_CX"][e_slot] + 115  # Cp button
            vm.broadcast("os:tick", targets_filter=("Editor",))
            vm.stage_vars["ms_pressed"] = 0
            self.assertEqual(vm.stage_vars["SYS_CLIPBOARD"], "edited_line_42")


if __name__ == "__main__":
    unittest.main()

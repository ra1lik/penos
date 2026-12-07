"""Automated tests for PenPy -> PenScript compiler (tools/py2ps.py) with reference VM."""
from __future__ import annotations

import math
import os
import random
import unittest
from typing import Any

from tools.py2ps import CompileError, compile_file, compile_source, to_oneliner


def decode_oneliner_like_penos(raw: str) -> str:
    """Faithful Python mirror of PenOS Shell sh_decode_import."""
    out: list[str] = []
    inq = False
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == '"':
            inq = not inq
        if not inq and ch == ";":
            out.append("\n")
            if i + 1 < n and raw[i + 1] == " ":
                i += 1
        elif ch == "\\" and i + 1 < n and raw[i + 1] == "n":
            out.append("\n")
            i += 1
        else:
            out.append(ch)
        i += 1
    return "".join(out)


class RefPenScriptVM:
    """Reference interpreter matching PenOS Runtime v2 PenScript semantics."""

    def __init__(self, ps_text: str) -> None:
        self.vars: dict[str, Any] = {
            "dt": 0.016,
            "time": 1.0,
            "fps": 60,
            "w": 276,
            "h": 212,
            "focused": 1,
            "env": "desktop",
            "cwd": "/home/user",
            "mx": 100,
            "my": 100,
            "mdown": 0,
            "mclick": 0,
            "mrelease": 0,
            "mshift": 0,
            "key": "",
            "shift": 0,
            "argc": 0,
            "arg1": "",
            "arg2": "",
            "arg3": "",
            "arg4": "",
            "res": 0,
            "err": 0,
            "vfs_dirs": 1,
            "vfs_files": 1,
            "vfs_bytes": 10,
        }
        self.arr: list[Any] = []
        self.prints: list[str] = []
        self.tris: list[tuple[Any, ...]] = []
        self.vfs: dict[str, str] = {}
        self.kdown_set: set[str] = set()
        self.steps = 0
        self.max_steps = 250000
        self.subs: dict[str, int] = {}
        self.code: list[tuple[Any, ...]] = []
        self._compile(ps_text)

    @staticmethod
    def _tok_line(sline: str) -> list[tuple[str, bool]]:
        toks: list[tuple[str, bool]] = []
        tok = ""
        has = False
        inq = False
        j = 0
        n = len(sline)
        while j < n:
            ch = sline[j]
            if inq:
                if ch == '"':
                    toks.append((tok, True))
                    tok = ""
                    has = False
                    inq = False
                elif ch == "\\" and j + 1 < n:
                    nch = sline[j + 1]
                    if nch == "n":
                        tok += "\n"
                        j += 1
                    elif nch == '"':
                        tok += '"'
                        j += 1
                    else:
                        tok += ch
                else:
                    tok += ch
            else:
                if ch in (" ", "\t"):
                    if has:
                        toks.append((tok, False))
                        tok = ""
                        has = False
                elif ch == '"':
                    if has:
                        toks.append((tok, False))
                    tok = ""
                    has = False
                    inq = True
                elif ch == "#" and not has and (j + 6 >= n or sline[j + 1] == " "):
                    break
                else:
                    tok += ch
                    has = True
            j += 1
        if has or inq:
            toks.append((tok, inq))
        return toks

    @staticmethod
    def _parse_arg(tok: str, is_q: bool) -> tuple[str, Any]:
        if is_q:
            return ("l", tok)
        if len(tok) >= 3 and tok[:2].lower() == "0x":
            return ("l", int(tok[2:], 16))
        if len(tok) == 7 and tok[0] == "#":
            return ("l", int(tok[1:], 16))
        try:
            if "." in tok:
                return ("l", float(tok))
            return ("l", int(tok))
        except ValueError:
            return ("v", tok)

    def _compile(self, ps_text: str) -> None:
        bstk: list[tuple[str, int, int]] = []
        cfix: list[tuple[int, str]] = []
        for line in ps_text.splitlines():
            toks = self._tok_line(line)
            if not toks:
                continue
            kw = toks[0][0]
            if kw == "app":
                continue
            if kw == "sub":
                jmp_idx = len(self.code)
                self.code.append(("JMP", 0))
                self.subs[toks[1][0]] = len(self.code)
                bstk.append(("sub", jmp_idx, 0))
            elif kw == "if":
                a = self._parse_arg(*toks[1])
                op = toks[2][0]
                c = self._parse_arg(*toks[3])
                self.code.append(("JZ", a, op, c, 0))
                bstk.append(("if", len(self.code) - 1, 0))
            elif kw == "else":
                bt, bpc, _ = bstk.pop()
                assert bt == "if"
                jmp_idx = len(self.code)
                self.code.append(("JMP", 0))
                old = self.code[bpc]
                self.code[bpc] = (old[0], old[1], old[2], old[3], jmp_idx + 1)
                bstk.append(("else", jmp_idx, 0))
            elif kw == "while":
                ex = len(self.code)
                a = self._parse_arg(*toks[1])
                op = toks[2][0]
                c = self._parse_arg(*toks[3])
                self.code.append(("JZ", a, op, c, 0))
                bstk.append(("while", len(self.code) - 1, ex))
            elif kw == "end":
                bt, bpc, bex = bstk.pop()
                if bt == "if":
                    old = self.code[bpc]
                    self.code[bpc] = (old[0], old[1], old[2], old[3], len(self.code))
                elif bt == "else":
                    self.code[bpc] = ("JMP", len(self.code))
                elif bt == "while":
                    self.code.append(("JMP", bex))
                    old = self.code[bpc]
                    self.code[bpc] = (old[0], old[1], old[2], old[3], len(self.code))
                elif bt == "sub":
                    self.code.append(("RET",))
                    self.code[bpc] = ("JMP", len(self.code))
            elif kw == "set":
                dst = toks[1][0]
                if len(toks) == 3:
                    self.code.append(("SET", dst, self._parse_arg(*toks[2])))
                elif len(toks) == 4:
                    self.code.append(("UNOP", dst, toks[2][0], self._parse_arg(*toks[3])))
                else:
                    self.code.append(
                        ("BINOP", dst, self._parse_arg(*toks[2]), toks[3][0], self._parse_arg(*toks[4]))
                    )
            elif kw == "call":
                cfix.append((len(self.code), toks[1][0]))
                self.code.append(("CALL", -1))
            elif kw == "ret":
                self.code.append(("RET",))
            elif kw == "halt":
                self.code.append(("HALT",))
            else:
                args = [self._parse_arg(*t) for t in toks[1:]]
                self.code.append((kw.upper(), *args))

        for idx, name in cfix:
            self.code[idx] = ("CALL", self.subs[name])

    def _ev(self, arg: tuple[str, Any]) -> Any:
        m, v = arg
        if m == "l":
            return v
        return self.vars.get(v, 0)

    def _cmp(self, a: Any, op: str, b: Any) -> bool:
        if op == "==":
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                return a == b
            return str(a) == str(b)
        if op == "!=":
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                return a != b
            return str(a) != str(b)
        af = float(a) if a != "" else 0.0
        bf = float(b) if b != "" else 0.0
        if op == "<":
            return af < bf
        if op == ">":
            return af > bf
        if op == "<=":
            return af <= bf
        if op == ">=":
            return af >= bf
        return False

    def run(self, entry: str | None = None) -> int:
        pc = 0 if entry is None else self.subs[entry]
        cstk: list[int] = []
        self.steps = 0
        while 0 <= pc < len(self.code):
            if self.steps >= self.max_steps:
                raise RuntimeError(f"Step limit exceeded ({self.max_steps})")
            self.steps += 1
            ins = self.code[pc]
            op = ins[0]
            nxt = pc + 1
            if op == "SET":
                self.vars[ins[1]] = self._ev(ins[2])
            elif op == "UNOP":
                uop, val = ins[2], self._ev(ins[3])
                if uop == "neg":
                    r = -float(val)
                elif uop == "abs":
                    r = abs(float(val))
                elif uop == "sin":
                    r = math.sin(math.radians(float(val)))
                elif uop == "cos":
                    r = math.cos(math.radians(float(val)))
                elif uop == "tan":
                    r = math.tan(math.radians(float(val)))
                elif uop == "asin":
                    r = math.degrees(math.asin(float(val)))
                elif uop == "acos":
                    r = math.degrees(math.acos(float(val)))
                elif uop == "atan":
                    r = math.degrees(math.atan(float(val)))
                elif uop == "sqrt":
                    r = math.sqrt(float(val))
                elif uop == "floor":
                    r = math.floor(float(val))
                elif uop == "ceil":
                    r = math.ceil(float(val))
                elif uop == "round":
                    r = round(float(val))
                elif uop == "int":
                    r = int(float(val))
                elif uop == "str":
                    r = str(val)
                elif uop == "len":
                    r = len(str(val))
                elif uop == "not":
                    r = 1 if val == 0 else 0
                else:
                    raise ValueError(uop)
                if isinstance(r, float) and r.is_integer():
                    r = int(r)
                self.vars[ins[1]] = r
            elif op == "BINOP":
                a, bop, b = self._ev(ins[2]), ins[3], self._ev(ins[4])
                if bop == "+":
                    r = float(a) + float(b)
                elif bop == "-":
                    r = float(a) - float(b)
                elif bop == "*":
                    r = float(a) * float(b)
                elif bop == "/":
                    r = 0 if float(b) == 0 else float(a) / float(b)
                elif bop == "//":
                    r = 0 if float(b) == 0 else math.floor(float(a) / float(b))
                elif bop == "%":
                    r = 0 if float(b) == 0 else float(a) % float(b)
                elif bop == "..":
                    sa = str(int(a)) if isinstance(a, float) and a.is_integer() else str(a)
                    sb = str(int(b)) if isinstance(b, float) and b.is_integer() else str(b)
                    r = f"{sa}{sb}"
                elif bop == "rand":
                    r = random.randint(int(a), int(b))
                elif bop == "randf":
                    r = random.uniform(float(a), float(b))
                elif bop == "atan2":
                    r = math.degrees(math.atan2(float(a), float(b)))
                elif bop == "in":
                    r = 1 if str(b) in str(a) else 0
                elif bop in ("==", "!=", "<", ">", "<=", ">="):
                    r = 1 if self._cmp(a, bop, b) else 0
                else:
                    raise ValueError(bop)
                if isinstance(r, float) and r.is_integer():
                    r = int(r)
                self.vars[ins[1]] = r
            elif op == "JMP":
                nxt = ins[1]
            elif op == "JZ":
                if not self._cmp(self._ev(ins[1]), ins[2], self._ev(ins[3])):
                    nxt = ins[4]
            elif op == "CALL":
                cstk.append(pc + 1)
                nxt = ins[1]
            elif op == "RET":
                if not cstk:
                    break
                nxt = cstk.pop()
            elif op == "HALT":
                break
            elif op == "PRINT":
                self.prints.append(str(self._ev(ins[1])))
            elif op == "TRI":
                self.tris.append(tuple(self._ev(x) for x in ins[1:]))
            elif op == "KDOWN":
                k = str(self._ev(ins[1]))
                self.vars[ins[2][1]] = 1 if k in self.kdown_set else 0
            elif op == "ARR_CLEAR":
                self.arr.clear()
            elif op == "ARR_PUSH":
                self.arr.append(self._ev(ins[1]))
            elif op == "ARR_POP":
                self.vars[ins[1][1]] = self.arr.pop() if self.arr else 0
            elif op == "ARR_GET":
                idx = int(self._ev(ins[1]))
                self.vars[ins[2][1]] = self.arr[idx - 1] if 1 <= idx <= len(self.arr) else 0
            elif op == "ARR_SET":
                idx = int(self._ev(ins[1]))
                if 1 <= idx <= len(self.arr):
                    self.arr[idx - 1] = self._ev(ins[2])
            elif op == "ARR_LEN":
                self.vars[ins[1][1]] = len(self.arr)
            elif op == "ARR_RESIZE":
                n = max(0, int(self._ev(ins[1])))
                if n > len(self.arr):
                    self.arr.extend([0] * (n - len(self.arr)))
                else:
                    del self.arr[n:]
            elif op == "VFS_WRITE":
                p, d = str(self._ev(ins[1])), str(self._ev(ins[2]))
                self.vfs[p] = d
                self.vars["err"] = 0
            elif op == "VFS_READ":
                p = str(self._ev(ins[1]))
                if p in self.vfs:
                    self.vars[ins[2][1]] = self.vfs[p]
                    self.vars["err"] = 0
                else:
                    self.vars["err"] = 1
            elif op in ("CLEAR", "RECT", "BOX", "LINE", "CIRCLE", "RING", "TEXT", "WIN_TITLE", "REDRAW"):
                pass
            else:
                raise ValueError(f"Unhandled op: {op}")
            pc = nxt
        return self.steps


class Py2PsTests(unittest.TestCase):
    def _run_py(self, src: str) -> RefPenScriptVM:
        ps, _ = compile_source(src)
        vm = RefPenScriptVM(ps)
        vm.run()
        return vm

    def test_expressions_control_flow_and_tuples(self) -> None:
        src = """
from penos import sys
x = (2 + 3) * 4 - 6 // 2
a, b = 10, 20
a, b = b, a
y = 100 if (a > b and 1 < 2 < 3) else 0
tot = 0
for i in range(10):
    if i == 2:
        continue
    if i == 6:
        break
    tot += i
k = 3
s = 0
while k > 0:
    s += k
    k -= 1
sys.print(f"x={x} a={a} b={b} y={y} tot={tot} s={s}")
"""
        vm = self._run_py(src)
        self.assertEqual(vm.prints, ["x=17 a=20 b=10 y=100 tot=13 s=6"])

    def test_functions_defaults_and_local_isolation(self) -> None:
        src = """
from penos import sys
x = 99
def add_mul(a, b=5):
    x = a + b
    return x * 2
r1 = add_mul(3)
r2 = add_mul(3, 10)
sys.print(f"{r1},{r2},{x}")
"""
        vm = self._run_py(src)
        self.assertEqual(vm.prints, ["16,26,99"])

    def test_multiple_lists_growth_pop_clear_reuse(self) -> None:
        src = """
from penos import sys
a = []
b = [10, 20, 30]
for i in range(12):
    a.append(i * 2)
last = a.pop()
neg_last = a[-1]
total = 0
for v in a:
    total += v
heap_before = len(a)
a.clear()
for i in range(5):
    a.append(i + 1)
sys.print(f"la={len(a)} lb={len(b)} last={last} neg={neg_last} tot={total} b1={b[1]} a2={a[2]}")
"""
        vm = self._run_py(src)
        self.assertEqual(vm.prints, ["la=5 lb=3 last=22 neg=20 tot=110 b1=20 a2=3"])

    def test_classes_fields_methods_and_list_of_instances(self) -> None:
        src = """
from penos import sys
class Entity:
    def __init__(self, x, y, vx):
        self.x = x
        self.y = y
        self.vx = vx
    def step(self, dt):
        self.x += self.vx * dt
    def pos(self):
        return self.x + self.y

items: list[Entity] = []
items.append(Entity(10, 5, 20))
items.append(Entity(3, 4, -5))
for e in items:
    e.step(2)
sys.print(f"{items[0].pos()},{items[1].pos()}")
"""
        vm = self._run_py(src)
        self.assertEqual(vm.prints, ["55,-3"])

    def test_oneliner_roundtrip(self) -> None:
        src = """
from penos import sys
msg = "hello"
for i in range(3):
    sys.print(f"{msg}:{i}")
"""
        ps, _ = compile_source(src)
        one = to_oneliner(ps)
        self.assertNotIn("\n", one)
        decoded = decode_oneliner_like_penos(one)
        vm = RefPenScriptVM(decoded)
        vm.run()
        self.assertEqual(vm.prints, ["hello:0", "hello:1", "hello:2"])

    def test_strict_compile_errors_with_line_numbers(self) -> None:
        bad_cases = [
            ("import os\n", 1),
            ("x = 1\ntry:\n    x = 2\nexcept:\n    pass\n", 2),
            ("d = {'a': 1}\n", 1),
            ("def f(n):\n    return f(n - 1)\n", 2),
            ("def a():\n    return b()\ndef b():\n    return a()\n", 4),
            ("xs = [i for i in range(5)]\n", 1),
        ]
        for code, expected_line in bad_cases:
            with self.assertRaises(CompileError) as ctx:
                compile_source(code, filename="bad.py")
            self.assertEqual(ctx.exception.line, expected_line, f"Failed for: {code!r}")

    def test_demo_apps_compile_and_execute_cleanly(self) -> None:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for name in ("cube3d.py", "paint.py"):
            path = os.path.join(root, "apps", name)
            ps, stats = compile_file(path)
            self.assertTrue(stats.is_gui)
            self.assertLess(stats.instructions, 32768)
            self.assertLess(stats.variables, 4096)

            vm = RefPenScriptVM(ps)
            vm.run("init")
            heap_after_init = len(vm.arr)
            self.assertGreater(heap_after_init, 0)
            self.assertLess(heap_after_init, 1000)

            for _ in range(10):
                s_tick = vm.run("tick")
                s_draw = vm.run("draw")
                self.assertLess(s_tick + s_draw, 250000)

            # Zero per-frame heap growth!
            self.assertEqual(len(vm.arr), heap_after_init)


if __name__ == "__main__":
    unittest.main()

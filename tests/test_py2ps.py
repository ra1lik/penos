"""Automated tests for PenPy -> PenScript compiler (tools/py2ps.py) with reference VM."""
from __future__ import annotations

import math
import os
import random
import unittest
from typing import Any

from tools.py2ps import (
    SYS_SUB_NAMES,
    SYS_VAR_NAMES,
    CompileError,
    compile_file,
    compile_source,
    main as py2ps_main,
    to_oneliner,
)


def decode_oneliner_like_penos(raw: str) -> str:
    """Faithful Python mirror of PenOS Shell sh_decode_import (v0.5.3)."""
    out: list[str] = []
    inq = False
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if inq:
            if ch == "\\" and i + 1 < n:
                out.append("\\" + raw[i + 1])
                i += 1
            else:
                if ch == '"':
                    inq = False
                out.append(ch)
        else:
            if ch == '"':
                inq = True
                out.append(ch)
            elif ch == ";":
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
            "ctrl": 0,
            "mwheel": 0,
            "argc": 0,
            "arg": "",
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
        self.draws: list[tuple[Any, ...]] = []
        self.redraw_count: int = 0
        self.vfs: dict[str, str] = {}
        self.vfs_dirs: set[str] = {"/"}
        self.clipboard: str = ""
        self.cfg: dict[str, str] = {"cursor_blink": "1"}
        self.prompts: list[str] = []
        self.win_titles: list[str] = []
        self.closed: bool = False
        self.exports: list[tuple[str, str]] = []
        self.spawns: list[str] = []
        self.spawn_args: list[str] = []
        self.kdown_set: set[str] = set()
        self.steps = 0
        self.max_steps = 1000000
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
                    elif nch == "\\":
                        tok += "\\"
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

    def _norm_path(self, p: str) -> str:
        cwd = str(self.vars.get("cwd", "/"))
        if not p.startswith("/"):
            p = f"{cwd.rstrip('/')}/{p}"
        parts: list[str] = []
        for seg in p.split("/"):
            if not seg or seg == ".":
                continue
            if seg == "..":
                if parts:
                    parts.pop()
            else:
                parts.append(seg)
        return "/" + "/".join(parts)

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
                p, d = self._norm_path(str(self._ev(ins[1]))), str(self._ev(ins[2]))
                mode = int(self._ev(ins[3])) if len(ins) >= 4 else 0
                if mode == 2 and p in self.vfs:
                    self.vfs[p] = self.vfs[p] + d
                elif mode == 1 and p in self.vfs and self.vfs[p] != "":
                    self.vfs[p] = self.vfs[p] + "\n" + d
                else:
                    self.vfs[p] = d
                self.vars["err"] = 0
            elif op == "VFS_APPEND":
                p, d = self._norm_path(str(self._ev(ins[1]))), str(self._ev(ins[2]))
                self.vfs[p] = (self.vfs[p] + d) if p in self.vfs else d
                self.vars["err"] = 0
            elif op == "VFS_READ":
                p = self._norm_path(str(self._ev(ins[1])))
                if p in self.vfs:
                    self.vars[ins[2][1]] = self.vfs[p]
                    self.vars["err"] = 0
                else:
                    self.vars["err"] = 1
            elif op == "VFS_MKDIR":
                p = self._norm_path(str(self._ev(ins[1])))
                if p in self.vfs_dirs or p in self.vfs:
                    self.vars["err"] = 3
                else:
                    cur = ""
                    for seg in [s for s in p.split("/") if s]:
                        cur += "/" + seg
                        self.vfs_dirs.add(cur)
                    self.vars["err"] = 0
            elif op == "VFS_RM":
                p = self._norm_path(str(self._ev(ins[1])))
                if p == "/":
                    self.vars["err"] = 5
                elif p in self.vfs:
                    del self.vfs[p]
                    self.vars["err"] = 0
                elif p in self.vfs_dirs:
                    pref = p + "/"
                    for fp in [k for k in self.vfs if k.startswith(pref)]:
                        del self.vfs[fp]
                    for dp in [k for k in self.vfs_dirs if k == p or k.startswith(pref)]:
                        self.vfs_dirs.discard(dp)
                    self.vars["err"] = 0
                else:
                    self.vars["err"] = 1
            elif op == "VFS_MV":
                sp = self._norm_path(str(self._ev(ins[1])))
                dp = self._norm_path(str(self._ev(ins[2])))
                if sp in self.vfs:
                    if dp in self.vfs_dirs:
                        dp = dp.rstrip("/") + "/" + sp.rsplit("/", 1)[-1]
                    self.vfs[dp] = self.vfs.pop(sp)
                    self.vars["err"] = 0
                elif sp in self.vfs_dirs:
                    if dp in self.vfs_dirs:
                        dp = dp.rstrip("/") + "/" + sp.rsplit("/", 1)[-1]
                    pref = sp + "/"
                    for fp in [k for k in list(self.vfs.keys()) if k.startswith(pref)]:
                        self.vfs[dp + fp[len(sp) :]] = self.vfs.pop(fp)
                    for sub_d in [k for k in list(self.vfs_dirs) if k == sp or k.startswith(pref)]:
                        self.vfs_dirs.discard(sub_d)
                        self.vfs_dirs.add(dp + sub_d[len(sp) :])
                    self.vars["err"] = 0
                else:
                    self.vars["err"] = 1
            elif op == "VFS_CP":
                sp = self._norm_path(str(self._ev(ins[1])))
                dp = self._norm_path(str(self._ev(ins[2])))
                if sp in self.vfs:
                    if dp in self.vfs_dirs:
                        dp = dp.rstrip("/") + "/" + sp.rsplit("/", 1)[-1]
                    self.vfs[dp] = self.vfs[sp]
                    self.vars["err"] = 0
                else:
                    self.vars["err"] = 1
            elif op == "VFS_LS":
                dp = self._norm_path(str(self._ev(ins[1])))
                if dp not in self.vfs_dirs:
                    self.vars[ins[2][1]] = ""
                    self.vars["err"] = 2
                else:
                    pref = "/" if dp == "/" else dp + "/"
                    dirs_out: list[str] = []
                    files_out: list[str] = []
                    for d in sorted(self.vfs_dirs):
                        if d != dp and d.startswith(pref) and "/" not in d[len(pref) :]:
                            dirs_out.append(d[len(pref) :] + "/")
                    for f in sorted(self.vfs):
                        if f.startswith(pref) and "/" not in f[len(pref) :]:
                            files_out.append(f[len(pref) :])
                    self.vars[ins[2][1]] = "\n".join(dirs_out + files_out)
                    self.vars["err"] = 0
            elif op == "VFS_STAT":
                if len(ins) >= 3:
                    p = self._norm_path(str(self._ev(ins[1])))
                    if p in self.vfs_dirs:
                        self.vars[ins[2][1]] = "dir"
                        self.vars["res"] = 0
                        self.vars["err"] = 0
                    elif p in self.vfs:
                        self.vars[ins[2][1]] = "file"
                        self.vars["res"] = len(self.vfs[p])
                        self.vars["err"] = 0
                    else:
                        self.vars[ins[2][1]] = "none"
                        self.vars["res"] = 0
                        self.vars["err"] = 1
                else:
                    self.vars["vfs_dirs"] = len(self.vfs_dirs)
                    self.vars["vfs_files"] = len(self.vfs)
                    self.vars["vfs_bytes"] = sum(len(v) for v in self.vfs.values())
                    self.vars["err"] = 0
            elif op == "STR_LEN":
                self.vars[ins[2][1]] = len(str(self._ev(ins[1])))
            elif op == "STR_SUB":
                s = str(self._ev(ins[1]))
                st = max(0, math.floor(float(self._ev(ins[2]))))
                ln = math.floor(float(self._ev(ins[3])))
                self.vars[ins[4][1]] = "" if ln <= 0 or st >= len(s) else s[st : st + ln]
            elif op == "STR_FIND":
                s = str(self._ev(ins[1]))
                sub = str(self._ev(ins[2]))
                st = max(0, math.floor(float(self._ev(ins[3]))))
                if sub == "":
                    self.vars[ins[4][1]] = st if st <= len(s) else -1
                else:
                    self.vars[ins[4][1]] = s.lower().find(sub.lower(), st)
            elif op == "RGB":
                r_c = max(0, min(255, math.floor(float(self._ev(ins[1])))))
                g_c = max(0, min(255, math.floor(float(self._ev(ins[2])))))
                b_c = max(0, min(255, math.floor(float(self._ev(ins[3])))))
                self.vars[ins[4][1]] = f"#{r_c:02x}{g_c:02x}{b_c:02x}"
            elif op == "CLIP_SET":
                self.clipboard = str(self._ev(ins[1]))
            elif op == "CLIP_GET":
                self.vars[ins[1][1]] = self.clipboard
            elif op == "SYS_EXPORT":
                self.exports.append((str(self._ev(ins[1])), str(self._ev(ins[2]))))
                self.vars["err"] = 0
            elif op == "SYS_SPAWN":
                raw_path = str(self._ev(ins[1]))
                raw_arg = str(self._ev(ins[2])) if len(ins) > 2 else ""
                if not raw_arg and " " in raw_path:
                    p_part, a_part = raw_path.split(" ", 1)
                    raw_path = p_part
                    raw_arg = a_part.lstrip(" ")
                self.spawns.append(raw_path)
                self.spawn_args.append(raw_arg)
                self.vars["err"] = 0
            elif op == "WIN_TITLE":
                self.win_titles.append(str(self._ev(ins[1])))
            elif op == "WIN_CLOSE":
                self.closed = True
                break
            elif op == "UI_COLOR":
                role = str(self._ev(ins[1]))
                role_cols = {
                    "bg": 0x1A1820,
                    "surface": 0x2A2735,
                    "card": 0x201E28,
                    "text": 0xEAE6F0,
                    "muted": 0x7E7689,
                    "accent": 0xCBB7FF,
                    "accent_text": 0x241645,
                    "border": 0x343040,
                }
                self.vars[ins[2][1]] = role_cols.get(role, 0xEAE6F0)
            elif op == "UI_HIT":
                rx, ry, rw, rh = (float(self._ev(ins[1])), float(self._ev(ins[2])), float(self._ev(ins[3])), float(self._ev(ins[4])))
                mx, my = float(self.vars.get("mx", 0)), float(self.vars.get("my", 0))
                w, h = float(self.vars.get("w", 0)), float(self.vars.get("h", 0))
                foc = int(self.vars.get("focused", 0))
                hit = 1 if (foc == 1 and 0 <= mx < w and 0 <= my < h and rx <= mx < rx + rw and ry <= my < ry + rh) else 0
                self.vars[ins[5][1]] = hit
            elif op in ("UI_BUTTON", "UI_TAB"):
                args = [self._ev(x) for x in ins[1:7]]
                self.draws.append((op, *args))
                rx, ry, rw, rh = float(args[0]), float(args[1]), float(args[2]), float(args[3])
                mx, my = float(self.vars.get("mx", 0)), float(self.vars.get("my", 0))
                w, h = float(self.vars.get("w", 0)), float(self.vars.get("h", 0))
                foc = int(self.vars.get("focused", 0))
                mclick = int(self.vars.get("mclick", 0))
                hit = (foc == 1 and mclick == 1 and 0 <= mx < w and 0 <= my < h and rx <= mx < rx + rw and ry <= my < ry + rh)
                self.vars[ins[7][1]] = 1 if hit else 0
            elif op == "UI_TOGGLE":
                self.draws.append((op, *[self._ev(x) for x in ins[1:5]]))
                self.vars[ins[5][1]] = self._ev(ins[3])
            elif op == "UI_SLIDER":
                self.draws.append((op, *[self._ev(x) for x in ins[1:7]]))
                self.vars[ins[7][1]] = self._ev(ins[4])
            elif op == "CFG_GET":
                k = str(self._ev(ins[1]))
                self.vars[ins[2][1]] = self.cfg.get(k, "")
                self.vars["err"] = 0 if k in self.cfg else 1
            elif op == "CFG_SET":
                k = str(self._ev(ins[1]))
                self.cfg[k] = str(self._ev(ins[2]))
                self.vars["err"] = 0
            elif op == "SYS_PROMPT":
                self.vars[ins[2][1]] = self.prompts.pop(0) if self.prompts else ""
                self.vars["err"] = 0
            elif op == "SYS_OPEN_EDITOR":
                self.spawns.append("/bin/editor.ps")
                self.spawn_args.append(str(self._ev(ins[1])))
                self.vars["err"] = 0
            elif op == "SYS_INFO":
                key_s = str(self._ev(ins[1]))
                if key_s == "version":
                    from penos.config import OS_VERSION
                    self.vars[ins[2][1]] = OS_VERSION
                elif key_s == "wm":
                    self.vars[ins[2][1]] = "desktop"
                elif key_s == "procs":
                    self.vars[ins[2][1]] = "1"
                elif key_s == "vfs":
                    self.vars[ins[2][1]] = str(len(self.vfs))
                else:
                    self.vars[ins[2][1]] = "0"
                self.vars["err"] = 0
            elif op == "SYS_SNAP_SAVE":
                self.vars[ins[1][1]] = "PENOS_SNAP1|"
                self.vars["err"] = 0
            elif op == "REDRAW":
                self.redraw_count += 1
            elif op in ("CLEAR", "RECT", "BOX", "LINE", "CIRCLE", "RING", "TEXT", "UI_PANEL"):
                self.draws.append((op, *[self._ev(x) for x in ins[1:]]))
            elif op in ("CFG_RELOAD", "SYS_IMPORT_FILE", "SYS_SET_WM", "SYS_APP_INSTALL"):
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
        src = r"""
from penos import sys
msg = "hello;world\nline2"
q = 'odd " quote; here'
bs = "a\\b"
for i in range(2):
    sys.print(f"{msg}|{q}|{bs}|{i}")
"""
        ps, _ = compile_source(src)
        one = to_oneliner(ps)
        self.assertNotIn("\n", one)
        decoded = decode_oneliner_like_penos(one)
        vm = RefPenScriptVM(decoded)
        vm.run()
        self.assertEqual(
            vm.prints,
            [
                'hello;world\nline2|odd " quote; here|a\\b|0',
                'hello;world\nline2|odd " quote; here|a\\b|1',
            ],
        )

    def test_arg_and_sys_spawn_with_arg(self) -> None:
        src = """
from penos import sys
sys.print(f"arg={sys.arg}")
sys.spawn("/bin/vector.ps", "/home/user/demo.vec")
sys.spawn("/bin/paint.ps /home/user/art.pimg")
"""
        ps, _ = compile_source(src)
        vm = RefPenScriptVM(ps)
        vm.vars["arg"] = "/home/user/init.vec"
        vm.run()
        self.assertEqual(vm.prints, ["arg=/home/user/init.vec"])
        self.assertEqual(vm.spawns, ["/bin/vector.ps", "/bin/paint.ps"])
        self.assertEqual(vm.spawn_args, ["/home/user/demo.vec", "/home/user/art.pimg"])

    def test_strict_compile_errors_with_line_numbers(self) -> None:
        bad_cases = [
            ("import os\n", 1),
            ("x = 1\ntry:\n    x = 2\nexcept:\n    pass\n", 2),
            ("d = {'a': 1}\n", 1),
            ("def f(n):\n    return f(n - 1)\n", 2),
            ("def a():\n    return b()\ndef b():\n    return a()\n", 4),
            ("xs = [i for i in range(5)]\n", 1),
            ("def g(x):\n    return len(x)\n", 2),
            ("def g(x):\n    return x[1:3]\n", 2),
            ("def g(x):\n    return x[0]\n", 2),
            ("s = 'abc'\ns[0] = 'x'\n", 2),
            ("a = [1, 2, 3]\nb = a[0:2]\n", 2),
        ]
        for code, expected_line in bad_cases:
            with self.assertRaises(CompileError) as ctx:
                compile_source(code, filename="bad.py")
            self.assertEqual(ctx.exception.line, expected_line, f"Failed for: {code!r}")

    def test_vfs_strings_rgb_clip_win_and_ipc_syscalls(self) -> None:
        src = """
from penos import sys, vfs, gfx, win, clip, rgb

def sub_slice(s: str, a: int, b: int) -> str:
    return s[a:b]

vfs.mkdir("/home/user/proj/sub")
vfs.write("/home/user/proj/a.txt", "hello")
vfs.append("/home/user/proj/a.txt", " world")
vfs.cp("/home/user/proj/a.txt", "/home/user/proj/b.txt")
vfs.mv("/home/user/proj/b.txt", "/home/user/proj/sub/c.txt")

listing = vfs.ls("/home/user/proj")
st_f = vfs.stat("/home/user/proj/sub/c.txt")
sz_f = vfs.size("/home/user/proj/sub/c.txt")
ex_d = vfs.isdir("/home/user/proj/sub")
ex_m = vfs.exists("/home/user/proj/missing.txt")
txt = vfs.read("/home/user/proj/sub/c.txt")
vfs.rm("/home/user/proj/sub")
ex_after_rm = vfs.exists("/home/user/proj/sub/c.txt")

s = "alpha,beta,gamma"
n_len = len(s)
c0 = s[0]
clast = s[-1]
p1 = s.find(",")
p2 = s.find(",", p1 + 1)
part = sub_slice(s, p1 + 1, p2)
pref = s[:5]
suff = s[11:]
neg_s = s[:-6]

col1 = gfx.rgb(300, -5, 16)
col2 = rgb(88, 166, 255)
clip.set(part)
got_clip = clip.get()
win.title("VectorEdit")
sys.export("out.txt", txt)
sys.spawn("/bin/paint.ps")
sys.print(f"{n_len}|{c0}{clast}|{part}|{pref}|{suff}|{neg_s}|{col1}|{col2}|{got_clip}|{st_f}:{sz_f}:{ex_d}:{ex_m}:{ex_after_rm}")
"""
        vm = self._run_py(src)
        self.assertEqual(
            vm.prints,
            ["16|aa|beta|alpha|gamma|alpha,beta|#ff0010|#58a6ff|beta|file:11:1:0:0"],
        )
        self.assertEqual(vm.win_titles, ["VectorEdit"])
        self.assertEqual(vm.exports, [("out.txt", "hello world")])
        self.assertEqual(vm.spawns, ["/bin/paint.ps"])
        # Zero VM_ARR heap growth from vfs.ls / string ops!
        self.assertEqual(len(vm.arr), 0)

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

    def test_mwheel_compilation_and_execution(self) -> None:
        src = """
from penos import app, inp, sys

app.window("Zoom", 200, 150)
zoom = 100

def tick():
    global zoom
    if inp.mwheel != 0:
        zoom += inp.mwheel * 10
        sys.print(f"z={zoom}|sys={sys.mwheel}")
"""
        ps, _ = compile_source(src)
        vm = RefPenScriptVM(ps)
        vm.run("init")
        vm.vars["mwheel"] = 1
        vm.run("tick")
        vm.vars["mwheel"] = -1
        vm.run("tick")
        vm.vars["mwheel"] = 0
        vm.run("tick")
        self.assertEqual(vm.prints, ["z=110|sys=1", "z=100|sys=-1"])

    def test_campfire_example_compile_and_run(self) -> None:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src_path = os.path.join(root, "examples", "campfire.py")
        ps_path = os.path.join(root, "dist", "campfire.ps")
        imp_path = os.path.join(root, "dist", "campfire_import.txt")

        ps_nom, stats_nom = compile_file(src_path, minify=False)
        ps, stats = compile_file(src_path)
        self.assertTrue(stats.is_gui)
        self.assertEqual(stats.warnings, [])
        self.assertLess(stats.instructions, 65536)
        self.assertLess(stats.variables, 8192)
        self.assertLess(len(ps), len(ps_nom) * 0.45)
        self.assertLess(stats.variables, stats_nom.variables)

        # Verify existing dist/campfire.ps still runs cleanly, and test both minified & --no-minify
        with open(ps_path, "r", encoding="utf-8") as fh:
            dist_ps = fh.read()
        with open(imp_path, "r", encoding="utf-8") as fh:
            oneliner = fh.read().strip()
        self.assertNotIn("\n", oneliner)

        def drive_campfire(vm: RefPenScriptVM, check_named_vars: bool) -> None:
            vm.vars["w"] = 320
            vm.vars["h"] = 224
            vm.vars["dt"] = 0.004  # 250 FPS
            vm.run("init")
            heap_after_init = len(vm.arr)
            self.assertGreater(heap_after_init, 0)
            self.assertLess(heap_after_init, 4096)

            for _ in range(10):
                s_t = vm.run("tick")
                s_d = vm.run("draw")
                self.assertLess(s_t + s_d, 1000000)
            self.assertGreater(len(vm.tris), 0)

            vm.vars["key"] = " "
            vm.run("tick")
            if check_named_vars:
                self.assertGreater(vm.vars["fire_boost"], 0.99)
            vm.vars["key"] = ""

            if check_named_vars:
                vm.vars["fire_boost"] = 0.0
            vm.vars["mclick"] = 1
            vm.vars["mx"] = 160
            vm.vars["my"] = 172
            vm.run("tick")
            if check_named_vars:
                self.assertGreater(vm.vars["fire_boost"], 0.99)
            vm.vars["mclick"] = 0

            vm.vars["mclick"] = 1
            vm.vars["mx"] = 80
            vm.vars["my"] = 30
            vm.run("tick")
            if check_named_vars:
                self.assertEqual(vm.vars["met_on"], 1)
            vm.vars["mclick"] = 0

            for k, exp_mode in [("2", 2), ("3", 3), ("1", 1)]:
                vm.vars["key"] = k
                vm.run("tick")
                if check_named_vars:
                    self.assertEqual(vm.vars["mode"], exp_mode)
            vm.vars["key"] = "h"
            vm.run("tick")
            if check_named_vars:
                self.assertEqual(vm.vars["show_hud"], 0)
            vm.vars["key"] = "h"
            vm.run("tick")
            if check_named_vars:
                self.assertEqual(vm.vars["show_hud"], 1)
            vm.vars["key"] = ""

            for rw, rh in [(640, 336), (160, 120), (320, 224)]:
                vm.vars["w"] = rw
                vm.vars["h"] = rh
                vm.vars["mx"] = rw * 0.9
                vm.run("tick")
                vm.run("draw")

            self.assertEqual(len(vm.arr), heap_after_init)

        vm_dist = RefPenScriptVM(decode_oneliner_like_penos(oneliner))
        drive_campfire(vm_dist, check_named_vars=True)
        vm_dist_ps = RefPenScriptVM(dist_ps)
        drive_campfire(vm_dist_ps, check_named_vars=True)

        random.seed(12345)
        vm_nom = RefPenScriptVM(ps_nom)
        drive_campfire(vm_nom, check_named_vars=True)

        random.seed(12345)
        vm_min = RefPenScriptVM(decode_oneliner_like_penos(to_oneliner(ps)))
        drive_campfire(vm_min, check_named_vars=False)
        self.assertEqual(vm_min.tris, vm_nom.tris)
        self.assertEqual(vm_min.arr, vm_nom.arr)

    def test_minify_equivalence_nested_calls_and_cli_flag(self) -> None:
        import tempfile

        nested_src = r"""
from penos import sys, vfs

def leaf_a(x: int, y: int) -> int:
    tmp = x * 3 + y
    return tmp - 1

def leaf_b(z: int) -> int:
    s = 0
    for i in range(1, z + 1):
        if i == 3:
            continue
        s += i * 2
    return s

def combine(a: int, b: int) -> int:
    r = leaf_a(a + 1, leaf_b(b)) + leaf_b(a) + leaf_a(b, 4)
    return r

class Box:
    def __init__(self, x: int, y: int):
        self.x = x
        self.y = y
    def score(self, k: int) -> int:
        return combine(self.x, self.y) + k

boxes: list[Box] = []
for idx in range(4):
    boxes.append(Box(idx + 1, idx + 2))

total = 0
for b in boxes:
    total += b.score(sys.w // 100)

msg = "a;b\nc\"d"
vfs.write("/home/user/out.txt", f"{total}:{msg}:{sys.mx}:{sys.my}")
sys.print(vfs.read("/home/user/out.txt"))
"""
        ps_nom, st_nom = compile_source(nested_src, minify=False)
        ps_min, st_min = compile_source(nested_src, minify=True)

        self.assertLess(len(ps_min), len(ps_nom))
        self.assertLessEqual(st_min.variables, st_nom.variables)
        for line in ps_min.splitlines():
            self.assertEqual(line, line.strip())
            self.assertFalse(line.startswith("#"))

        vm_nom = RefPenScriptVM(ps_nom)
        vm_min = RefPenScriptVM(ps_min)
        vm_nom.run()
        vm_min.run()
        self.assertEqual(vm_min.prints, vm_nom.prints)
        self.assertEqual(vm_min.vfs, vm_nom.vfs)
        self.assertEqual(vm_min.arr, vm_nom.arr)

        # CLI --no-minify vs default minify equivalence & apps equivalence
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with tempfile.TemporaryDirectory() as tmp:
            py_file = os.path.join(tmp, "prog.py")
            out_min = os.path.join(tmp, "prog.min.ps")
            out_nom = os.path.join(tmp, "prog.nom.ps")
            with open(py_file, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(nested_src)
            self.assertEqual(py2ps_main([py_file, "-o", out_min, "--quiet"]), 0)
            self.assertEqual(py2ps_main([py_file, "--no-minify", "-o", out_nom, "--quiet"]), 0)
            with open(out_min, "r", encoding="utf-8") as fh:
                cli_min = fh.read()
            with open(out_nom, "r", encoding="utf-8") as fh:
                cli_nom = fh.read()
            self.assertEqual(cli_min, ps_min)
            self.assertEqual(cli_nom, ps_nom)

        for app_name in ("cube3d.py", "paint.py"):
            app_path = os.path.join(root, "apps", app_name)
            p_nom, s_nom = compile_file(app_path, minify=False)
            p_min, s_min = compile_file(app_path, minify=True)
            self.assertLess(len(p_min), len(p_nom) * 0.5)
            self.assertLess(s_min.variables, s_nom.variables)
            v_nom = RefPenScriptVM(p_nom)
            v_min = RefPenScriptVM(p_min)
            v_nom.run("init")
            v_min.run("init")
            for _ in range(5):
                v_nom.run("tick")
                v_nom.run("draw")
                v_min.run("tick")
                v_min.run("draw")
            self.assertEqual(v_min.tris, v_nom.tris)
            self.assertEqual(v_min.arr, v_nom.arr)

    def test_settings_ps_real_vc_compile_line_in_sb3(self) -> None:
        import json
        import zipfile
        from penos.config import OS_VERSION
        from penos.runtime.compiler import SYS_VAR_NAMES as COMPILER_SYS_VAR_NAMES
        from tests.test_v065 import _MiniScratchVM

        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src_path = os.path.join(root, "examples", "settings.py")
        ps_path = os.path.join(root, "dist", "settings.ps")
        imp_path = os.path.join(root, "dist", "settings_import.txt")
        sb3_path = os.path.join(root, "dist", f"penos-v{OS_VERSION}.sb3")

        ps_min, st_min = compile_file(src_path, minify=True)
        ps_nom, st_nom = compile_file(src_path, minify=False)
        self.assertEqual(st_min.warnings, [])
        self.assertLess(len(ps_min), len(ps_nom) * 0.45)
        self.assertLess(st_min.variables, 200)

        with open(ps_path, "r", encoding="utf-8") as fh:
            dist_ps = fh.read()
        self.assertEqual(dist_ps, ps_min)
        with open(imp_path, "r", encoding="utf-8") as fh:
            dist_imp = fh.read().strip()
        self.assertNotIn("\n", dist_imp)
        self.assertTrue(dist_imp.startswith("PENOS_PKG1|name=Settings|icon=gear|bin=/bin/settings.ps|"))
        pkg_payload = dist_imp.split("|", 6)[-1]
        self.assertEqual(pkg_payload, to_oneliner(ps_min))
        self.assertEqual(decode_oneliner_like_penos(pkg_payload).strip(), ps_min.strip())

        with zipfile.ZipFile(sb3_path, "r") as zf:
            proj_dict = json.loads(zf.read("project.json").decode("utf-8"))

        def compile_and_draw_in_sb3(ps_source: str) -> tuple[Any, ...]:
            vm = _MiniScratchVM(proj_dict)
            vm.boot()
            vm.run_shell("pkg install desktop")
            vm.run_shell("startx desktop")
            vm.vfs_write("/bin/settings.ps", ps_source)
            vm.stage_lists["TTY_LINES"].clear()
            vm.run_shell("run /bin/settings.ps")

            tty_lines = [str(x) for x in vm.stage_lists["TTY_LINES"]]
            self.assertFalse(any("[vm]" in ln or "cannot read" in ln for ln in tty_lines), tty_lines)

            rt_lists = vm.target_lists["Runtime"]
            self.assertEqual(int(vm.stage_lists["PROC_ACTIVE"][1]), 1)
            self.assertGreater(int(rt_lists["PROC_PC_INIT"][1]), 0)
            self.assertGreater(int(rt_lists["PROC_PC_TICK"][1]), 0)
            self.assertGreater(int(rt_lists["PROC_PC_DRAW"][1]), 0)
            for hook in SYS_SUB_NAMES:
                self.assertIn(hook, rt_lists["VM_SUB_NAME"])
            self.assertEqual(
                rt_lists["VM_VNAME"][: len(COMPILER_SYS_VAR_NAMES)],
                list(COMPILER_SYS_VAR_NAMES),
            )

            vm.broadcast("os:tick", targets_filter=("Runtime",))
            vm.stage_lists["DL_OP"].clear()
            vm.stage_lists["DL_P1"].clear()
            vm.stage_lists["DL_P2"].clear()
            vm.stage_lists["DL_STR"].clear()
            vm.stage_vars["vp_app"] = "app1"
            vm.stage_vars["vp_x"] = 10
            vm.stage_vars["vp_y"] = 10
            vm.stage_vars["vp_w"] = 512
            vm.stage_vars["vp_h"] = 284
            vm.stage_vars["vp_focused"] = 1
            vm.broadcast("app:draw", targets_filter=("Runtime",))
            return (
                len(rt_lists["VM_VNAME"]),
                int(rt_lists["PROC_CODE_LEN"][1]),
                list(vm.stage_lists["DL_OP"]),
                list(vm.stage_lists["DL_P1"]),
                list(vm.stage_lists["DL_P2"]),
                list(vm.stage_lists["DL_STR"]),
            )

        res_min = compile_and_draw_in_sb3(dist_ps)
        res_nom = compile_and_draw_in_sb3(ps_nom)
        self.assertLessEqual(res_min[0], 200)
        self.assertGreater(len(res_min[2]), 0)
        self.assertEqual(res_min[2:], res_nom[2:])


if __name__ == "__main__":
    unittest.main()

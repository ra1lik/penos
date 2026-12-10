#!/usr/bin/env python3
"""PenPy -> PenScript compiler (tools/py2ps.py).

Compiles a clean, strictly-checked subset of Python (classes, multiple lists,
functions, f-strings, control flow, nested expressions, PenOS syscalls) into
flat PenScript (.ps) bytecode source for PenOS Runtime v2.
"""
from __future__ import annotations

import argparse
import ast
import math
import os
import shlex
import sys
from collections import Counter
from dataclasses import dataclass, field
from typing import Any


SYS_VAR_NAMES = frozenset(
    {
        "dt",
        "time",
        "fps",
        "w",
        "h",
        "focused",
        "env",
        "cwd",
        "mx",
        "my",
        "mdown",
        "mclick",
        "mrelease",
        "mshift",
        "key",
        "shift",
        "argc",
        "arg1",
        "arg2",
        "arg3",
        "arg4",
        "res",
        "err",
        "vfs_dirs",
        "vfs_files",
        "vfs_bytes",
        "arg",
        "mwheel",
        "ctrl",
    }
)
SYS_VAR_NAMES_LOWER = frozenset(n.lower() for n in SYS_VAR_NAMES)
SYS_SUB_NAMES = frozenset({"init", "tick", "draw"})
SYS_SUB_NAMES_LOWER = frozenset(n.lower() for n in SYS_SUB_NAMES)

# Keywords, opcodes, and operators from penos/runtime/compiler.py & vm.py
PENSCRIPT_RESERVED_LOWER = frozenset(
    {
        "app",
        "sub",
        "if",
        "else",
        "while",
        "end",
        "set",
        "call",
        "ret",
        "halt",
        "clear",
        "rect",
        "box",
        "line",
        "circle",
        "ring",
        "text",
        "tri",
        "kdown",
        "vfs_read",
        "vfs_write",
        "vfs_append",
        "vfs_list",
        "vfs_ls",
        "vfs_mv",
        "vfs_cp",
        "vfs_mkdir",
        "vfs_rm",
        "vfs_stat",
        "str_len",
        "str_sub",
        "str_find",
        "rgb",
        "clip_set",
        "clip_get",
        "sys_export",
        "sys_spawn",
        "cfg_get",
        "cfg_set",
        "cfg_reload",
        "sys_info",
        "sys_snap_save",
        "sys_set_wm",
        "sys_app_install",
        "sys_prompt",
        "sys_open_editor",
        "sys_import_file",
        "ui_color",
        "ui_hit",
        "ui_panel",
        "ui_button",
        "ui_toggle",
        "ui_slider",
        "ui_tab",
        "print",
        "win_title",
        "win_close",
        "exec",
        "redraw",
        "arr_clear",
        "arr_push",
        "arr_pop",
        "arr_get",
        "arr_set",
        "arr_len",
        "arr_resize",
        "arr_del",
        # unary & binary operators
        "neg",
        "abs",
        "sin",
        "cos",
        "tan",
        "asin",
        "acos",
        "atan",
        "sqrt",
        "floor",
        "ceil",
        "round",
        "int",
        "str",
        "len",
        "not",
        "rand",
        "randf",
        "atan2",
        "char",
        "in",
        # JS/Scratch special float literals
        "inf",
        "nan",
        "infinity",
    }
)

_SAFE_COPY_FOLD_OPS = frozenset(
    {
        "set",
        "kdown",
        "vfs_ls",
        "vfs_stat",
        "str_len",
        "str_sub",
        "str_find",
        "rgb",
        "clip_get",
        "cfg_get",
        "sys_info",
        "sys_set_wm",
        "sys_prompt",
        "ui_color",
        "ui_hit",
        "ui_button",
        "ui_toggle",
        "ui_slider",
        "ui_tab",
        "arr_pop",
        "arr_get",
        "arr_len",
    }
)

CODE_STRIDE_LIMIT = 65536
VAR_STRIDE_LIMIT = 8192


class CompileError(Exception):
    def __init__(self, message: str, line: int = 0, col: int = 0, filename: str = "<input>") -> None:
        self.message = message
        self.line = line
        self.col = col
        self.filename = filename
        super().__init__(f"{filename}:{line}: error: {message}")


@dataclass
class FuncInfo:
    name: str
    params: list[str]
    defaults: list[ast.expr | None]
    node: ast.FunctionDef
    mangled_name: str
    owner_class: str | None = None
    globals_declared: set[str] = field(default_factory=set)
    locals_set: set[str] = field(default_factory=set)


@dataclass
class ClassInfo:
    name: str
    fields: dict[str, int] = field(default_factory=dict)
    field_types: dict[str, str] = field(default_factory=dict)
    methods: dict[str, FuncInfo] = field(default_factory=dict)
    node: ast.ClassDef | None = None


@dataclass
class LoopCtx:
    brk_var: str | None
    cnt_var: str | None
    used_brk: bool = False
    used_cnt: bool = False


@dataclass
class CompileStats:
    lines: int
    instructions: int
    variables: int
    lists_used: bool
    classes: int
    is_gui: bool
    warnings: list[str] = field(default_factory=list)


def ps_quote(s: str) -> str:
    """Quote a string literal for PenScript vc_tok_line."""
    out = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{out}"'


def _is_penos_import(node: ast.Import | ast.ImportFrom) -> bool:
    if isinstance(node, ast.Import):
        return all(alias.name in ("penos", "math") for alias in node.names)
    return node.module in ("penos", "math", "typing", "__future__")


def _extract_attr_chain(node: ast.AST) -> list[str] | None:
    parts: list[str] = []
    cur = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
        parts.reverse()
        return parts
    return None


class PenPyCompiler:
    def __init__(self, source: str, filename: str = "<input>", minify: bool = True) -> None:
        self.source = source
        self.filename = filename
        self.minify = minify
        self.lines: list[str] = []
        self.app_header: str | None = None

        self.classes: dict[str, ClassInfo] = {}
        self.functions: dict[str, FuncInfo] = {}
        self.top_stmts: list[ast.stmt] = []

        self.var_types: dict[str, str] = {}       # var_name -> "int"|"float"|"str"|"list"|<ClassName>
        self.list_elem_types: dict[str, str] = {} # list_var_name -> <ClassName>|"scalar"
        self.func_ret_types: dict[str, str] = {}  # mangled_name -> "int"|"float"|"str"|"list"|<ClassName>
        self.used_vars: set[str] = set()
        self.temp_vars: set[str] = set()
        self.pure_temp_vars: set[str] = set()     # expression temporaries (_t*, _ft_*)
        self.local_vars_by_sub: dict[str, set[str]] = {}
        self.param_vars_by_sub: dict[str, list[str]] = {}

        self.uses_lists = False
        self.uses_vfs_list = False
        self.uses_pow = False
        self.uses_app_cfg = False

        self.tmp_depth = 0
        self.max_tmp_depth = 0
        self.label_counter = 0
        self.cur_func: FuncInfo | None = None
        self.loop_stack: list[LoopCtx] = []
        self.indent_level = 0

    def err(self, msg: str, node: ast.AST | None = None) -> CompileError:
        line = getattr(node, "lineno", 0) or 0
        col = getattr(node, "col_offset", 0) or 0
        return CompileError(msg, line=line, col=col, filename=self.filename)

    def emit(self, line: str) -> None:
        pad = "  " * self.indent_level
        self.lines.append(f"{pad}{line}")

    def alloc_tmp(self) -> str:
        if self.cur_func is not None:
            name = f"_ft_{self.cur_func.mangled_name}_{self.tmp_depth}"
        else:
            name = f"_t{self.tmp_depth}"
        self.tmp_depth += 1
        if self.tmp_depth > self.max_tmp_depth:
            self.max_tmp_depth = self.tmp_depth
        self.used_vars.add(name)
        self.temp_vars.add(name)
        self.pure_temp_vars.add(name)
        return name

    def alloc_loop_var(self, prefix: str) -> str:
        name = f"{prefix}{self.next_id()}"
        self.used_vars.add(name)
        self.temp_vars.add(name)
        return name

    def free_tmp_to(self, saved_depth: int) -> None:
        self.tmp_depth = saved_depth

    def next_id(self) -> int:
        self.label_counter += 1
        return self.label_counter

    def mangle_var(self, name: str, fn: FuncInfo | None = None) -> str:
        fn = fn or self.cur_func
        if fn is None:
            self.used_vars.add(name)
            return name
        if name in fn.globals_declared:
            self.used_vars.add(name)
            return name
        if name in fn.params or name in fn.locals_set:
            m = f"_f_{fn.mangled_name}_{name}"
            self.used_vars.add(m)
            self.local_vars_by_sub.setdefault(fn.mangled_name, set()).add(m)
            return m
        self.used_vars.add(name)
        return name

    # ------------------------------------------------------------------
    # Pass 1: AST validation, class & function collection, recursion check
    # ------------------------------------------------------------------
    def compile(self) -> tuple[str, CompileStats]:
        try:
            tree = ast.parse(self.source, filename=self.filename)
        except SyntaxError as exc:
            raise CompileError(exc.msg or "syntax error", line=exc.lineno or 0, filename=self.filename)

        for stmt in tree.body:
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                if not _is_penos_import(stmt):
                    raise self.err("only 'penos' and 'math' imports are supported", stmt)
                continue
            if isinstance(stmt, ast.ClassDef):
                self._collect_class(stmt)
            elif isinstance(stmt, ast.FunctionDef):
                self._collect_func(stmt, owner_class=None)
            elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
                # Module docstring -> ignore
                continue
            else:
                self._scan_app_window(stmt)
                self.top_stmts.append(stmt)

        # Scan function bodies for app.window, lists, recursion, unsupported nodes
        for fn in list(self.functions.values()):
            self._prescan_func(fn)
        for cls in self.classes.values():
            for m in cls.methods.values():
                self._prescan_func(m)
        for stmt in self.top_stmts:
            self._validate_node(stmt, in_func=None)

        self._check_recursion()
        self._prescan_top_types()

        # Pass 2: Emit PenScript
        # 1) Class methods & top-level functions
        for cls in self.classes.values():
            for m in cls.methods.values():
                self._emit_func_sub(m)

        for fn in self.functions.values():
            if fn.name in ("init", "tick", "draw"):
                continue
            self._emit_func_sub(fn)

        # 2) Lifecycle / top-level entry
        is_gui = self.app_header is not None or any(
            n in self.functions for n in ("tick", "draw")
        )
        if is_gui:
            init_fn = self.functions.get("init")
            if self.top_stmts or init_fn is not None:
                self.emit("sub init")
                self.indent_level += 1
                self.cur_func = init_fn
                for stmt in self.top_stmts:
                    if not self._is_app_window_stmt(stmt):
                        self._emit_stmt(stmt)
                if init_fn is not None:
                    for stmt in init_fn.node.body:
                        self._emit_stmt(stmt)
                self.cur_func = None
                self.indent_level -= 1
                self.emit("end")

            for hook in ("tick", "draw"):
                if hook in self.functions:
                    self._emit_func_sub(self.functions[hook], sub_name_override=hook)
        else:
            if "init" in self.functions:
                self._emit_func_sub(self.functions["init"])
            for stmt in self.top_stmts:
                self._emit_stmt(stmt)

        # 3) Emit runtime prelude helpers if needed
        if self.uses_lists:
            self._emit_list_helpers()
        if self.uses_vfs_list:
            self._emit_vfs_list_helper()
        if self.uses_pow:
            self._emit_pow_helper()
        if self.uses_app_cfg:
            self._emit_app_cfg_helpers()

        header = [self.app_header] if self.app_header else []
        optimized_lines, final_used_vars = self._optimize_and_minify(self.lines)
        self.lines = optimized_lines
        self.used_vars = final_used_vars
        full_lines = header + self.lines
        ps_text = "\n".join(full_lines) + "\n"

        instr_count = self._count_instructions(full_lines)
        var_count = len(SYS_VAR_NAMES) + len(final_used_vars)
        warnings: list[str] = []
        if instr_count > CODE_STRIDE_LIMIT:
            warnings.append(f"ERROR: instructions ({instr_count}) exceed VM_CODE_STRIDE ({CODE_STRIDE_LIMIT})")
        elif instr_count > int(CODE_STRIDE_LIMIT * 0.8):
            warnings.append(f"WARNING: instructions ({instr_count}/{CODE_STRIDE_LIMIT}) > 80% of code segment")
        if var_count > VAR_STRIDE_LIMIT:
            warnings.append(f"ERROR: variables ({var_count}) exceed VM_VAR_STRIDE ({VAR_STRIDE_LIMIT})")
        elif var_count > int(VAR_STRIDE_LIMIT * 0.8):
            warnings.append(f"WARNING: variables ({var_count}/{VAR_STRIDE_LIMIT}) > 80% of var segment")

        stats = CompileStats(
            lines=len(full_lines),
            instructions=instr_count,
            variables=var_count,
            lists_used=self.uses_lists,
            classes=len(self.classes),
            is_gui=is_gui,
            warnings=warnings,
        )
        return ps_text, stats

    # ------------------------------------------------------------------
    # Optimizer, Register Pooling & Minifier
    # ------------------------------------------------------------------
    @staticmethod
    def _tok_ps_line(sline: str) -> list[tuple[str, bool]]:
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
    def _is_var_token(tok: str, is_q: bool) -> bool:
        if is_q or tok == "":
            return False
        if len(tok) >= 3 and tok[:2].lower() == "0x":
            return False
        if len(tok) == 7 and tok[0] == "#":
            return False
        if tok.lower() in ("infinity", "+infinity", "-infinity"):
            return False
        try:
            v = float(tok)
            return math.isnan(v)
        except ValueError:
            return True

    @staticmethod
    def _instr_rw_indices(toks: list[tuple[str, bool]]) -> tuple[list[int], list[int], str | None]:
        if not toks:
            return [], [], None
        kw = toks[0][0]
        n = len(toks)
        if kw in ("sub", "else", "end", "ret", "halt", "cfg_reload", "sys_snap_save", "sys_app_install", "win_close", "redraw", "arr_clear", "app"):
            return [], [], None
        if kw == "call":
            return [], [], (toks[1][0] if n >= 2 else None)
        if kw in ("if", "while"):
            return ([1, 3] if n >= 4 else []), [], None
        if kw == "set":
            if n == 3:
                return [2], [1], None
            if n == 4:
                return [3], [1], None
            if n >= 5:
                return [2, 4], [1], None
            return [], [], None
        if kw in ("kdown", "vfs_read", "vfs_ls", "str_len", "cfg_get", "sys_info", "sys_prompt", "ui_color", "arr_get"):
            return ([1], [2], None) if n >= 3 else ([], [], None)
        if kw in ("vfs_stat", "sys_set_wm"):
            if n >= 3:
                return [1], [2], None
            if n == 2:
                return [1], [], None
            return [], [], None
        if kw in ("str_sub", "str_find", "rgb"):
            return ([1, 2, 3], [4], None) if n >= 5 else ([], [], None)
        if kw in ("clip_get", "arr_pop", "arr_len"):
            return ([], [1], None) if n >= 2 else ([], [], None)
        if kw == "ui_hit":
            return ([1, 2, 3, 4], [5], None) if n >= 6 else ([], [], None)
        if kw in ("ui_button", "ui_toggle"):
            return (list(range(1, n - 1)), [n - 1], None) if n >= 3 else ([], [], None)
        if kw in ("ui_slider", "ui_tab"):
            return ([1, 2, 3, 4, 5, 6], [7], None) if n >= 8 else ([], [], None)
        # All remaining instructions only read their arguments
        return list(range(1, n)), [], None

    def _instr_var_rw(
        self, toks: list[tuple[str, bool]]
    ) -> tuple[set[str], set[str], list[int], list[int], str | None]:
        r_idx, w_idx, callee = self._instr_rw_indices(toks)
        r_var_idx = [i for i in r_idx if i < len(toks) and self._is_var_token(toks[i][0], toks[i][1])]
        w_var_idx = [i for i in w_idx if i < len(toks) and self._is_var_token(toks[i][0], toks[i][1])]
        reads = {toks[i][0] for i in r_var_idx}
        writes = {toks[i][0] for i in w_var_idx}
        if callee and callee in self.param_vars_by_sub:
            reads.update(self.param_vars_by_sub[callee])
        return reads, writes, r_var_idx, w_var_idx, callee

    def _compute_liveness(
        self, instrs: list[list[tuple[str, bool]]]
    ) -> tuple[list[set[str]], list[set[str]], list[set[str]], list[set[str]]]:
        n = len(instrs)
        if n == 0:
            return [], [], [], []
        reads_l: list[set[str]] = []
        writes_l: list[set[str]] = []
        succ: list[list[int]] = [[] for _ in range(n)]
        bstk: list[tuple[str, int, int]] = []  # (kind, header_idx, else_idx)

        for i, toks in enumerate(instrs):
            r, w, _, _, _ = self._instr_var_rw(toks)
            reads_l.append(r)
            writes_l.append(w)
            kw = toks[0][0]
            if kw in ("ret", "halt", "win_close"):
                succ[i] = []
            elif kw == "if":
                bstk.append(("if", i, -1))
            elif kw == "else":
                if bstk and bstk[-1][0] == "if":
                    _, h_idx, _ = bstk.pop()
                    bstk.append(("else", h_idx, i))
                    if i - 1 >= 0 and instrs[i - 1][0][0] not in ("ret", "halt", "win_close"):
                        succ[i - 1] = [i]
                    succ[h_idx].append(i + 1 if i + 1 < n else n)
                    if h_idx + 1 < i:
                        succ[h_idx].append(h_idx + 1)
                    else:
                        succ[h_idx].append(i)
            elif kw == "while":
                bstk.append(("while", i, -1))
            elif kw == "end":
                if bstk:
                    kind, h_idx, e_idx = bstk.pop()
                    after = i + 1
                    if kind == "if":
                        succ[h_idx] = [h_idx + 1, after]
                        succ[i] = [after]
                    elif kind == "else":
                        succ[e_idx] = [after]
                        succ[i] = [after]
                    elif kind == "while":
                        succ[h_idx] = [h_idx + 1, after]
                        succ[i] = [h_idx]
                else:
                    succ[i] = [i + 1]
            else:
                succ[i] = [i + 1]

        # Ensure normal fallthrough edges (excluding 'else', 'if', 'while', 'end', 'ret', 'halt', 'win_close')
        for i, toks in enumerate(instrs):
            kw = toks[0][0]
            if kw == "else":
                # Previous instruction at end of then-branch jumps over else-branch
                if i > 0 and instrs[i - 1][0][0] not in ("ret", "halt", "win_close"):
                    succ[i - 1] = [i]
            elif kw not in ("if", "while", "end", "ret", "halt", "win_close"):
                if succ[i] == [i + 1] and i + 1 < n and instrs[i + 1][0][0] == "else":
                    succ[i] = [i + 1]

        live_in: list[set[str]] = [set() for _ in range(n)]
        live_out: list[set[str]] = [set() for _ in range(n)]
        changed = True
        while changed:
            changed = False
            for i in range(n - 1, -1, -1):
                out_s: set[str] = set()
                for s in succ[i]:
                    if 0 <= s < n:
                        out_s |= live_in[s]
                in_s = reads_l[i] | (out_s - writes_l[i])
                if out_s != live_out[i] or in_s != live_in[i]:
                    live_out[i] = out_s
                    live_in[i] = in_s
                    changed = True
        return live_in, live_out, reads_l, writes_l

    def _peephole_proc(self, instrs: list[list[tuple[str, bool]]]) -> list[list[tuple[str, bool]]]:
        changed = True
        while changed:
            changed = False
            _, live_out, _, _ = self._compute_liveness(instrs)
            out: list[list[tuple[str, bool]]] = []
            i = 0
            n = len(instrs)
            while i < n:
                toks = instrs[i]
                kw = toks[0][0]

                # 1. Remove self-copy: set x x
                if kw == "set" and len(toks) == 3 and not toks[1][1] and not toks[2][1] and toks[1][0] == toks[2][0]:
                    changed = True
                    i += 1
                    continue

                # 2. Dead pure temp write: set t ... where t is pure temp and not live after
                if kw == "set" and len(toks) >= 3 and not toks[1][1]:
                    dst = toks[1][0]
                    if dst in self.pure_temp_vars and dst not in live_out[i]:
                        changed = True
                        i += 1
                        continue

                if i + 1 < n:
                    nxt = instrs[i + 1]
                    nkw = nxt[0][0]

                    # 3. Fold comparison/not into following if
                    if kw == "set" and nkw == "if" and len(nxt) == 4 and not nxt[1][1] and not nxt[2][1] and not nxt[3][1]:
                        t = toks[1][0] if len(toks) >= 2 and not toks[1][1] else ""
                        if (
                            t
                            and t in self.pure_temp_vars
                            and nxt[1][0] == t
                            and nxt[3][0] == "0"
                            and nxt[2][0] in ("!=", "==")
                            and t not in live_out[i + 1]
                        ):
                            if len(toks) == 5 and not toks[3][1] and toks[3][0] in ("==", "!=", "<", ">", "<=", ">="):
                                cmp_op = toks[3][0]
                                if nxt[2][0] == "!=":
                                    out.append([("if", False), toks[2], (cmp_op, False), toks[4]])
                                    changed = True
                                    i += 2
                                    continue
                                if nxt[2][0] == "==" and cmp_op in ("==", "!="):
                                    inv = "!=" if cmp_op == "==" else "=="
                                    out.append([("if", False), toks[2], (inv, False), toks[4]])
                                    changed = True
                                    i += 2
                                    continue
                            if len(toks) == 4 and not toks[2][1] and toks[2][0] == "not":
                                new_cmp = "==" if nxt[2][0] == "!=" else "!="
                                out.append([("if", False), toks[3], (new_cmp, False), ("0", False)])
                                changed = True
                                i += 2
                                continue

                    # 4. Copy-forwarding: OP ... t ; set x t  ->  OP ... x
                    if nkw == "set" and len(nxt) == 3 and not nxt[1][1] and not nxt[2][1]:
                        x = nxt[1][0]
                        t = nxt[2][0]
                        if t != x and t in self.pure_temp_vars and t not in live_out[i + 1]:
                            _, _, _, w_idx, _ = self._instr_var_rw(toks)
                            if len(w_idx) == 1 and toks[w_idx[0]][0] == t:
                                if kw in _SAFE_COPY_FOLD_OPS:
                                    new_toks = list(toks)
                                    new_toks[w_idx[0]] = (x, False)
                                    out.append(new_toks)
                                    changed = True
                                    i += 2
                                    continue
                                if (
                                    kw == "vfs_read"
                                    and len(out) >= 1
                                    and out[-1] == [("set", False), (t, False), ("", True)]
                                    and (toks[1][1] or toks[1][0] != x)
                                ):
                                    out[-1] = [("set", False), (x, False), ("", True)]
                                    new_toks = list(toks)
                                    new_toks[w_idx[0]] = (x, False)
                                    out.append(new_toks)
                                    changed = True
                                    i += 2
                                    continue

                out.append(toks)
                i += 1
            instrs = out
        return instrs

    @staticmethod
    def _gen_short_names(forbidden_lower: set[str]) -> Any:
        first_chars = "abcdefghijklmnopqrstuvwxyz_"
        rest_chars = "abcdefghijklmnopqrstuvwxyz0123456789_"
        for c in first_chars:
            if c.lower() not in forbidden_lower:
                yield c
        length = 2
        while True:
            # Generate iteratively by length
            from itertools import product

            for c0 in first_chars:
                for rest in product(rest_chars, repeat=length - 1):
                    cand = c0 + "".join(rest)
                    if cand.lower() not in forbidden_lower:
                        yield cand
            length += 1

    def _optimize_and_minify(self, raw_lines: list[str]) -> tuple[list[str], set[str]]:
        # Parse raw_lines into top-level placeholders and procedure instruction lists
        top_items: list[tuple[str, Any]] = []
        procs: dict[str, list[list[tuple[str, bool]]]] = {}
        main_instrs: list[list[tuple[str, bool]]] = []
        has_main = False

        cur_sub: str | None = None
        sub_depth = 0
        for raw in raw_lines:
            toks = self._tok_ps_line(raw)
            if not toks:
                continue
            kw = toks[0][0]
            if cur_sub is None:
                if kw == "sub" and len(toks) >= 2:
                    cur_sub = toks[1][0]
                    sub_depth = 1
                    procs[cur_sub] = []
                    top_items.append(("sub", cur_sub))
                else:
                    if not has_main:
                        top_items.append(("main", None))
                        has_main = True
                    main_instrs.append(toks)
            else:
                if kw in ("if", "while", "sub"):
                    sub_depth += 1
                elif kw == "end":
                    sub_depth -= 1
                    if sub_depth == 0:
                        cur_sub = None
                        continue
                procs[cur_sub].append(toks)

        if has_main:
            procs["__main__"] = main_instrs

        # 1. Peephole optimizations per procedure
        for pname in list(procs.keys()):
            procs[pname] = self._peephole_proc(procs[pname])

        # 2. Call graph reachability for interprocedural register allocation
        call_edges: dict[str, set[str]] = {p: set() for p in procs}
        for pname, instrs in procs.items():
            for toks in instrs:
                if toks[0][0] == "call" and len(toks) >= 2 and toks[1][0] in procs:
                    call_edges[pname].add(toks[1][0])

        reach: dict[str, set[str]] = {}
        for pname in procs:
            seen: set[str] = set()
            stack = list(call_edges[pname])
            while stack:
                q = stack.pop()
                if q not in seen:
                    seen.add(q)
                    stack.extend(call_edges.get(q, ()))
            reach[pname] = seen

        # 3. Determine poolable variables
        #    - Always pool compiler temporaries + loop helpers
        #    - When minify=True, also pool function locals/params that never read uninitialized
        liveness_by_proc: dict[str, tuple[list[set[str]], list[set[str]], list[set[str]], list[set[str]]]] = {}
        pool_vars: set[str] = set()
        all_tokens_vars: set[str] = set()
        vars_in_sub: dict[str, set[str]] = {p: set() for p in procs}

        for pname, instrs in procs.items():
            lv = self._compute_liveness(instrs)
            liveness_by_proc[pname] = lv
            for toks in instrs:
                r, w, _, _, _ = self._instr_var_rw(toks)
                used_here = r | w
                all_tokens_vars |= used_here
                vars_in_sub[pname] |= used_here

        # Compiler temps & loop vars actually present in code
        pool_vars |= (self.temp_vars & all_tokens_vars)

        if self.minify:
            for pname, local_set in self.local_vars_by_sub.items():
                if pname not in procs:
                    continue
                live_in, _, _, _ = liveness_by_proc[pname]
                entry_live = live_in[0] if live_in else set()
                params_set = set(self.param_vars_by_sub.get(pname, ()))
                for lv_name in local_set:
                    if lv_name not in all_tokens_vars:
                        continue
                    # Only pool non-param locals that cannot be read uninitialized at entry
                    if lv_name not in params_set and lv_name in entry_live:
                        continue
                    pool_vars.add(lv_name)

        # Build interference graph over pool_vars
        adj: dict[str, set[str]] = {v: set() for v in pool_vars}
        vars_in_subtree: dict[str, set[str]] = {}
        for pname in procs:
            sub_tree = set(vars_in_sub[pname])
            for q in reach[pname]:
                sub_tree |= vars_in_sub[q]
            vars_in_subtree[pname] = sub_tree & pool_vars

        def add_clique(vs: set[str]) -> None:
            lst = [v for v in vs if v in pool_vars]
            for idx_a in range(len(lst)):
                a = lst[idx_a]
                for idx_b in range(idx_a + 1, len(lst)):
                    b = lst[idx_b]
                    adj[a].add(b)
                    adj[b].add(a)

        for pname, instrs in procs.items():
            live_in, live_out, _, writes_l = liveness_by_proc[pname]
            entry_set = set(self.param_vars_by_sub.get(pname, ()))
            if live_in:
                entry_set |= live_in[0]
            add_clique(entry_set)
            for i, toks in enumerate(instrs):
                add_clique(live_in[i])
                add_clique(live_out[i])
                w_pool = writes_l[i] & pool_vars
                lo_pool = live_out[i] & pool_vars
                for w in w_pool:
                    for v in lo_pool:
                        if v != w:
                            adj[w].add(v)
                            adj[v].add(w)
                if toks[0][0] == "call" and len(toks) >= 2 and toks[1][0] in procs:
                    callee = toks[1][0]
                    callee_pool = vars_in_subtree[callee]
                    for v in lo_pool:
                        for u in callee_pool:
                            if u != v:
                                adj[v].add(u)
                                adj[u].add(v)

        # Greedy graph coloring (Welsh-Powell by degree)
        non_pool_lower = {v.lower() for v in (all_tokens_vars - pool_vars)}
        color_of: dict[str, int] = {}
        for v in sorted(pool_vars, key=lambda x: (-len(adj[x]), x)):
            used_colors = {color_of[nb] for nb in adj[v] if nb in color_of}
            c = 0
            while c in used_colors:
                c += 1
            color_of[v] = c

        pool_map: dict[str, str] = {}
        if self.minify:
            for v, c in color_of.items():
                pool_map[v] = f"__pool_{c}"
        else:
            color_names: dict[int, str] = {}
            seq = 0
            for c in sorted(set(color_of.values())):
                while f"_t{seq}" in non_pool_lower or f"_t{seq}" in SYS_VAR_NAMES_LOWER:
                    seq += 1
                color_names[c] = f"_t{seq}"
                seq += 1
            for v, c in color_of.items():
                pool_map[v] = color_names[c]

        # Apply pool_map to instructions
        if pool_map:
            for pname, instrs in procs.items():
                for toks in instrs:
                    _, _, r_idx, w_idx, _ = self._instr_var_rw(toks)
                    for idx in r_idx + w_idx:
                        nm = toks[idx][0]
                        if nm in pool_map:
                            toks[idx] = (pool_map[nm], False)

        # 4. Minify variable & sub names (sorted by frequency descending)
        var_map: dict[str, str] = {}
        sub_map: dict[str, str] = {}
        if self.minify:
            var_freq: Counter[str] = Counter()
            sub_freq: Counter[str] = Counter()
            for pname, instrs in procs.items():
                if pname != "__main__" and pname.lower() not in SYS_SUB_NAMES_LOWER:
                    sub_freq[pname] += 1
                for toks in instrs:
                    if toks[0][0] == "call" and len(toks) >= 2:
                        cn = toks[1][0]
                        if cn.lower() not in SYS_SUB_NAMES_LOWER:
                            sub_freq[cn] += 1
                    _, _, r_idx, w_idx, _ = self._instr_var_rw(toks)
                    for idx in r_idx + w_idx:
                        vn = toks[idx][0]
                        if vn.lower() not in SYS_VAR_NAMES_LOWER:
                            var_freq[vn] += 1

            var_forbidden = set(SYS_VAR_NAMES_LOWER) | PENSCRIPT_RESERVED_LOWER
            var_gen = self._gen_short_names(var_forbidden)
            for vn, _ in sorted(var_freq.items(), key=lambda kv: (-kv[1], kv[0])):
                var_map[vn] = next(var_gen)

            sub_forbidden = set(SYS_SUB_NAMES_LOWER) | PENSCRIPT_RESERVED_LOWER
            sub_gen = self._gen_short_names(sub_forbidden)
            for sn, _ in sorted(sub_freq.items(), key=lambda kv: (-kv[1], kv[0])):
                sub_map[sn] = next(sub_gen)

            for pname, instrs in procs.items():
                for toks in instrs:
                    if toks[0][0] == "call" and len(toks) >= 2 and toks[1][0] in sub_map:
                        toks[1] = (sub_map[toks[1][0]], False)
                    _, _, r_idx, w_idx, _ = self._instr_var_rw(toks)
                    for idx in r_idx + w_idx:
                        vn = toks[idx][0]
                        if vn in var_map:
                            toks[idx] = (var_map[vn], False)

        # 5. Reassemble final lines & count final non-system variables
        final_lines: list[str] = []
        final_vars: set[str] = set()

        def emit_toks(toks: list[tuple[str, bool]], indent: int) -> None:
            r_idx, w_idx, _ = self._instr_rw_indices(toks)
            for idx in r_idx + w_idx:
                if idx < len(toks) and self._is_var_token(toks[idx][0], toks[idx][1]):
                    vn = toks[idx][0]
                    if vn.lower() not in SYS_VAR_NAMES_LOWER:
                        final_vars.add(vn)
            text = " ".join(ps_quote(t) if q else t for t, q in toks)
            if self.minify:
                final_lines.append(text)
            else:
                final_lines.append(("  " * indent) + text)

        def emit_body(instrs: list[list[tuple[str, bool]]], base_indent: int) -> None:
            ind = base_indent
            for toks in instrs:
                kw = toks[0][0]
                if kw == "end":
                    ind = max(base_indent, ind - 1)
                    emit_toks(toks, ind)
                elif kw == "else":
                    emit_toks(toks, max(base_indent, ind - 1))
                elif kw in ("if", "while"):
                    emit_toks(toks, ind)
                    ind += 1
                else:
                    emit_toks(toks, ind)

        for kind, payload in top_items:
            if kind == "sub":
                orig_sub = payload
                out_sub = sub_map.get(orig_sub, orig_sub)
                emit_toks([("sub", False), (out_sub, False)], 0)
                emit_body(procs[orig_sub], 1)
                emit_toks([("end", False)], 0)
            elif kind == "main":
                emit_body(procs["__main__"], 0)

        return final_lines, final_vars

    def _count_instructions(self, lines: list[str]) -> int:
        cnt = 0
        for ln in lines:
            s = ln.strip()
            if not s or s.startswith("#") or s.startswith("app "):
                continue
            if s == "end":
                # 'while' and 'sub' emit 1 extra instruction at 'end'
                cnt += 1
                continue
            cnt += 1
        return cnt

    def _collect_class(self, node: ast.ClassDef) -> None:
        if node.bases or node.keywords or node.decorator_list:
            raise self.err("class inheritance and decorators are not supported", node)
        if node.name in self.classes:
            raise self.err(f"duplicate class '{node.name}'", node)
        cls = ClassInfo(name=node.name, node=node)
        for item in node.body:
            if isinstance(item, ast.Expr) and isinstance(item.value, ast.Constant) and isinstance(item.value.value, str):
                continue
            if not isinstance(item, ast.FunctionDef):
                raise self.err("only methods are supported inside class body", item)
            if not item.args.args or item.args.args[0].arg != "self":
                raise self.err("class methods must take 'self' as first parameter", item)
            fn = self._make_func_info(item, owner_class=node.name)
            cls.methods[item.name] = fn
            self._collect_class_fields(cls, item)
        self.classes[node.name] = cls

    def _collect_class_fields(self, cls: ClassInfo, fn_node: ast.FunctionDef) -> None:
        for sub in ast.walk(fn_node):
            if isinstance(sub, ast.Attribute) and isinstance(sub.value, ast.Name) and sub.value.id == "self":
                if sub.attr not in cls.fields:
                    cls.fields[sub.attr] = len(cls.fields)
            if isinstance(sub, ast.AnnAssign) and isinstance(sub.target, ast.Attribute):
                t_val = sub.target
                if isinstance(t_val.value, ast.Name) and t_val.value.id == "self":
                    ft = self._parse_type_ann(sub.annotation)
                    if ft:
                        cls.field_types[t_val.attr] = ft
            elif isinstance(sub, ast.Assign) and len(sub.targets) == 1 and isinstance(sub.targets[0], ast.Attribute):
                t_val = sub.targets[0]
                if isinstance(t_val.value, ast.Name) and t_val.value.id == "self":
                    if isinstance(sub.value, ast.Constant) and isinstance(sub.value.value, str):
                        cls.field_types.setdefault(t_val.attr, "str")
                    elif isinstance(sub.value, ast.List):
                        cls.field_types.setdefault(t_val.attr, "list")

    def _collect_func(self, node: ast.FunctionDef, owner_class: str | None) -> None:
        if node.name in self.functions:
            raise self.err(f"duplicate function '{node.name}'", node)
        self.functions[node.name] = self._make_func_info(node, owner_class=owner_class)

    def _make_func_info(self, node: ast.FunctionDef, owner_class: str | None) -> FuncInfo:
        if node.decorator_list:
            raise self.err("decorators are not supported", node)
        if node.args.vararg or node.args.kwarg or node.args.kwonlyargs or node.args.posonlyargs:
            raise self.err("*args, **kwargs, keyword-only and pos-only params are not supported", node)
        params = [a.arg for a in node.args.args]
        n_def = len(node.args.defaults)
        defaults: list[ast.expr | None] = [None] * (len(params) - n_def) + list(node.args.defaults)
        mangled = f"__m_{owner_class}_{node.name}" if owner_class else f"__fn_{node.name}"
        if owner_class is None and node.name in ("init", "tick", "draw"):
            mangled = node.name
        fn = FuncInfo(
            name=node.name,
            params=params,
            defaults=defaults,
            node=node,
            mangled_name=mangled,
            owner_class=owner_class,
        )
        # Collect local variable assignments and annotations
        for sub in ast.walk(node):
            if isinstance(sub, ast.Global):
                fn.globals_declared.update(sub.names)
            elif isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                fn.locals_set.add(sub.id)
            elif isinstance(sub, ast.AnnAssign) and isinstance(sub.target, ast.Name):
                fn.locals_set.add(sub.target.id)
        for a in node.args.args:
            p_var = f"_f_{fn.mangled_name}_{a.arg}"
            self.local_vars_by_sub.setdefault(fn.mangled_name, set()).add(p_var)
            self.param_vars_by_sub.setdefault(fn.mangled_name, []).append(p_var)
            if a.annotation:
                t = self._parse_type_ann(a.annotation)
                if t:
                    self.var_types[p_var] = t
        if node.returns:
            rt = self._parse_type_ann(node.returns)
            if rt:
                self.func_ret_types[mangled] = rt
        return fn

    def _parse_type_ann(self, ann: ast.AST) -> str | None:
        if isinstance(ann, ast.Name):
            if ann.id in self.classes or ann.id in ("int", "float", "str", "list"):
                return ann.id
        if isinstance(ann, ast.Subscript) and isinstance(ann.value, ast.Name) and ann.value.id == "list":
            return "list"
        return None

    def _prescan_func(self, fn: FuncInfo) -> None:
        for stmt in fn.node.body:
            self._scan_app_window(stmt)
            self._validate_node(stmt, in_func=fn)

    def _is_app_window_stmt(self, stmt: ast.stmt) -> bool:
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
            chain = _extract_attr_chain(stmt.value.func)
            return chain == ["app", "window"]
        return False

    def _scan_app_window(self, node: ast.AST) -> None:
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call):
                chain = _extract_attr_chain(sub.func)
                if chain == ["app", "window"]:
                    if len(sub.args) < 1 or not isinstance(sub.args[0], ast.Constant) or not isinstance(sub.args[0].value, str):
                        raise self.err("app.window(title, w, h) requires constant string title", sub)
                    title = sub.args[0].value
                    w = 300
                    h = 210
                    if len(sub.args) >= 2:
                        if not isinstance(sub.args[1], ast.Constant) or not isinstance(sub.args[1].value, (int, float)):
                            raise self.err("app.window width must be constant int", sub)
                        w = int(sub.args[1].value)
                    if len(sub.args) >= 3:
                        if not isinstance(sub.args[2], ast.Constant) or not isinstance(sub.args[2].value, (int, float)):
                            raise self.err("app.window height must be constant int", sub)
                        h = int(sub.args[2].value)
                    self.app_header = f"app {ps_quote(title)} {w} {h}"

    def _validate_node(self, node: ast.AST, in_func: FuncInfo | None) -> None:
        for sub in ast.walk(node):
            if isinstance(
                sub,
                (
                    ast.Try,
                    ast.With,
                    ast.AsyncWith,
                    ast.AsyncFor,
                    ast.AsyncFunctionDef,
                    ast.Lambda,
                    ast.Yield,
                    ast.YieldFrom,
                    ast.ListComp,
                    ast.SetComp,
                    ast.DictComp,
                    ast.GeneratorExp,
                    ast.Dict,
                    ast.Set,
                    ast.Delete,
                    ast.Raise,
                    ast.Assert,
                    ast.Nonlocal,
                    ast.Await,
                ),
            ):
                raise self.err(f"unsupported Python construct: {type(sub).__name__}", sub)
            if isinstance(sub, (ast.Import, ast.ImportFrom)) and not _is_penos_import(sub):
                raise self.err("imports inside functions are not supported", sub)
            if isinstance(sub, ast.Slice) and sub.step is not None:
                raise self.err("slice step is not supported", sub)
            if isinstance(sub, ast.List):
                self.uses_lists = True
            if isinstance(sub, ast.BinOp) and isinstance(sub.op, ast.Pow):
                self.uses_pow = True
            if isinstance(sub, ast.Call):
                chain = _extract_attr_chain(sub.func)
                if chain == ["vfs", "list"]:
                    self.uses_lists = True
                    self.uses_vfs_list = True
                if isinstance(sub.func, ast.Attribute) and sub.func.attr in ("append", "pop", "clear"):
                    self.uses_lists = True
                if isinstance(sub.func, ast.Name) and sub.func.id in self.classes:
                    self.uses_lists = True
            if isinstance(sub, ast.BinOp) and isinstance(sub.op, ast.Mult):
                if isinstance(sub.left, ast.List) or isinstance(sub.right, ast.List):
                    self.uses_lists = True

    def _check_recursion(self) -> None:
        all_funcs: dict[str, FuncInfo] = {}
        for fn in self.functions.values():
            all_funcs[fn.mangled_name] = fn
        for cls in self.classes.values():
            for m in cls.methods.values():
                all_funcs[m.mangled_name] = m

        edges: dict[str, list[tuple[str, ast.AST]]] = {k: [] for k in all_funcs}
        for key, fn in all_funcs.items():
            for sub in ast.walk(fn.node):
                if isinstance(sub, ast.Call):
                    if isinstance(sub.func, ast.Name):
                        if sub.func.id in self.functions:
                            edges[key].append((self.functions[sub.func.id].mangled_name, sub))
                        elif sub.func.id in self.classes and "__init__" in self.classes[sub.func.id].methods:
                            edges[key].append((self.classes[sub.func.id].methods["__init__"].mangled_name, sub))
                    elif isinstance(sub.func, ast.Attribute):
                        for cls in self.classes.values():
                            if sub.func.attr in cls.methods:
                                edges[key].append((cls.methods[sub.func.attr].mangled_name, sub))

        state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done

        def dfs(u: str) -> None:
            state[u] = 1
            for v, call_node in edges.get(u, []):
                if state.get(v, 0) == 1:
                    raise self.err(f"recursion is not supported ('{all_funcs[u].name}' -> '{all_funcs[v].name}')", call_node)
                if state.get(v, 0) == 0:
                    dfs(v)
            state[u] = 2

        for k in all_funcs:
            if state.get(k, 0) == 0:
                dfs(k)

    # ------------------------------------------------------------------
    # Type inference helpers
    # ------------------------------------------------------------------
    def _prescan_top_types(self) -> None:
        for stmt in self.top_stmts:
            if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                t = self._parse_type_ann(stmt.annotation)
                if t:
                    self.var_types[stmt.target.id] = t
                if isinstance(stmt.annotation, ast.Subscript) and isinstance(stmt.annotation.slice, ast.Name):
                    if stmt.annotation.slice.id in self.classes:
                        self.list_elem_types[stmt.target.id] = stmt.annotation.slice.id
                if stmt.value is not None and stmt.target.id not in self.var_types:
                    t_inf = self._infer_type(stmt.value)
                    if t_inf:
                        self.var_types[stmt.target.id] = t_inf
            elif isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
                name = stmt.targets[0].id
                t_inf = self._infer_type(stmt.value)
                if t_inf:
                    self.var_types[name] = t_inf
                if isinstance(stmt.value, ast.List) and stmt.value.elts:
                    et = self._infer_type(stmt.value.elts[0])
                    if et:
                        self.list_elem_types[name] = et

    def _infer_type(self, node: ast.AST) -> str | None:
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str):
                return "str"
            if isinstance(node.value, bool):
                return "int"
            if isinstance(node.value, int):
                return "int"
            if isinstance(node.value, float):
                return "float"
        if isinstance(node, ast.JoinedStr):
            return "str"
        if isinstance(node, ast.List):
            return "list"
        if isinstance(node, ast.Name):
            if node.id == "self" and self.cur_func and self.cur_func.owner_class:
                return self.cur_func.owner_class
            if node.id in ("env", "cwd", "key", "arg", "arg1", "arg2", "arg3", "arg4"):
                return "str"
            m = self.mangle_var(node.id)
            return self.var_types.get(m)
        if isinstance(node, ast.Attribute):
            chain = _extract_attr_chain(node)
            if chain in (["sys", "env"], ["sys", "cwd"], ["inp", "key"], ["sys", "arg"], ["sys", "arg1"], ["sys", "arg2"], ["sys", "arg3"], ["sys", "arg4"]):
                return "str"
            obj_t = self._infer_type(node.value)
            if obj_t and obj_t in self.classes:
                return self.classes[obj_t].field_types.get(node.attr)
            return None
        if isinstance(node, ast.Subscript):
            val_t = self._infer_type(node.value)
            if val_t == "str":
                return "str"
            if isinstance(node.value, ast.Name):
                m = self.mangle_var(node.value.id)
                et = self.list_elem_types.get(m)
                if et and et != "scalar":
                    return et
            return None
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id in self.classes:
                    return node.func.id
                if node.func.id in ("str", "rgb"):
                    return "str"
                if node.func.id in self.functions:
                    return self.func_ret_types.get(self.functions[node.func.id].mangled_name)
            chain = _extract_attr_chain(node.func)
            if chain in (
                ["ui", "color"],
                ["ui", "hit"],
                ["ui", "button"],
                ["ui", "toggle"],
                ["ui", "tab"],
                ["sys", "set_wm"],
                ["cfg", "get_int"],
            ):
                return "int"
            if chain == ["ui", "slider"]:
                return "float"
            if chain == ["sys", "info"]:
                if (
                    node.args
                    and isinstance(node.args[0], ast.Constant)
                    and node.args[0].value in ("fps", "vfs_files", "vfs_bytes", "uptime")
                ):
                    return "int"
                return "str"
            if chain in (
                ["vfs", "read"],
                ["vfs", "ls"],
                ["clip", "get"],
                ["sys", "clip_get"],
                ["sys", "cfg_get"],
                ["sys", "prompt"],
                ["gfx", "rgb"],
                ["cfg", "path"],
                ["cfg", "get"],
            ):
                return "str"
            if chain == ["vfs", "stat"] and len(node.args) >= 1:
                return "str"
            if chain == ["vfs", "list"]:
                return "list"
            if isinstance(node.func, ast.Attribute) and node.func.attr == "find":
                if self._infer_type(node.func.value) == "str":
                    return "int"
        if isinstance(node, ast.IfExp):
            tb = self._infer_type(node.body)
            te = self._infer_type(node.orelse)
            if tb and tb == te:
                return tb
            return None
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Mult) and (
                isinstance(node.left, ast.List)
                or isinstance(node.right, ast.List)
                or self._infer_type(node.left) == "list"
                or self._infer_type(node.right) == "list"
            ):
                return "list"
            if isinstance(node.op, ast.Add) and (
                self._infer_type(node.left) == "str" or self._infer_type(node.right) == "str"
            ):
                return "str"
        return None

    def _resolve_class_for_attr(self, obj_node: ast.AST, attr: str, for_method: bool = False) -> tuple[ClassInfo, int]:
        t = self._infer_type(obj_node)
        if t and t in self.classes:
            cls = self.classes[t]
            if for_method:
                if attr not in cls.methods:
                    raise self.err(f"class '{t}' has no method '{attr}'", obj_node)
                return cls, 0
            if attr not in cls.fields:
                raise self.err(f"class '{t}' has no field '{attr}'", obj_node)
            return cls, cls.fields[attr]

        matches: list[ClassInfo] = []
        for cls in self.classes.values():
            if for_method and attr in cls.methods:
                matches.append(cls)
            elif not for_method and attr in cls.fields:
                matches.append(cls)
        if len(matches) == 1:
            cls = matches[0]
            return cls, (0 if for_method else cls.fields[attr])
        if len(matches) > 1:
            names = ", ".join(c.name for c in matches)
            raise self.err(f"ambiguous {'.' + attr} across classes ({names}); add type annotation", obj_node)
        raise self.err(f"unknown {'method' if for_method else 'field'} '{attr}'", obj_node)

    # ------------------------------------------------------------------
    # Emit helpers & statements
    # ------------------------------------------------------------------
    def _emit_func_sub(self, fn: FuncInfo, sub_name_override: str | None = None) -> None:
        sname = sub_name_override or fn.mangled_name
        self.emit(f"sub {sname}")
        self.indent_level += 1
        self.cur_func = fn
        if fn.owner_class:
            self.var_types[f"_f_{fn.mangled_name}_self"] = fn.owner_class
        for stmt in fn.node.body:
            self._emit_stmt(stmt)
        self.cur_func = None
        self.indent_level -= 1
        self.emit("end")

    def _emit_stmt(self, stmt: ast.stmt) -> None:
        if isinstance(stmt, ast.Pass):
            return
        if isinstance(stmt, ast.Expr):
            if self._is_app_window_stmt(stmt):
                return
            if isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
                return
            if isinstance(stmt.value, ast.Call):
                self._emit_call_stmt(stmt.value)
            else:
                saved = self.tmp_depth
                self._emit_expr(stmt.value)
                self.free_tmp_to(saved)
            return

        if isinstance(stmt, ast.Global):
            return

        if isinstance(stmt, ast.Assign):
            if len(stmt.targets) != 1:
                raise self.err("chained assignment 'a = b = ...' is not supported", stmt)
            self._emit_assign(stmt.targets[0], stmt.value, stmt)
            return

        if isinstance(stmt, ast.AnnAssign):
            if isinstance(stmt.target, ast.Name):
                t = self._parse_type_ann(stmt.annotation)
                if t:
                    self.var_types[self.mangle_var(stmt.target.id)] = t
                if isinstance(stmt.annotation, ast.Subscript) and isinstance(stmt.annotation.slice, ast.Name):
                    if stmt.annotation.slice.id in self.classes:
                        self.list_elem_types[self.mangle_var(stmt.target.id)] = stmt.annotation.slice.id
            if stmt.value is not None:
                self._emit_assign(stmt.target, stmt.value, stmt)
            return

        if isinstance(stmt, ast.AugAssign):
            op_map = {
                ast.Add: "+",
                ast.Sub: "-",
                ast.Mult: "*",
                ast.Div: "/",
                ast.FloorDiv: "//",
                ast.Mod: "%",
            }
            op_sym = op_map.get(type(stmt.op))
            if op_sym is None:
                raise self.err(f"unsupported augmented assignment '{type(stmt.op).__name__}'", stmt)
            saved = self.tmp_depth
            if isinstance(stmt.target, ast.Name):
                dst = self.mangle_var(stmt.target.id)
                if op_sym == "+" and (self.var_types.get(dst) == "str" or self._infer_type(stmt.value) == "str"):
                    op_sym = ".."
                    self.var_types[dst] = "str"
                rhs = self._emit_expr(stmt.value)
                self.emit(f"set {dst} {dst} {op_sym} {rhs}")
            elif isinstance(stmt.target, ast.Attribute):
                cls, off = self._resolve_class_for_attr(stmt.target.value, stmt.target.attr, for_method=False)
                obj_v = self._emit_expr(stmt.target.value)
                ptr_v = self._offset_ptr(obj_v, off)
                cur_v = self.alloc_tmp()
                self.emit(f"arr_get {ptr_v} {cur_v}")
                rhs = self._emit_expr(stmt.value)
                res_v = self.alloc_tmp()
                self.emit(f"set {res_v} {cur_v} {op_sym} {rhs}")
                self.emit(f"arr_set {ptr_v} {res_v}")
            elif isinstance(stmt.target, ast.Subscript):
                t_tgt = self._infer_type(stmt.target.value)
                if t_tgt == "str":
                    raise self.err("strings are immutable and cannot be assigned by index", stmt.target)
                if t_tgt != "list":
                    raise self.err("ambiguous subscript assignment target; annotate variable as ': list'", stmt.target)
                self.uses_lists = True
                lst_v = self._emit_expr(stmt.target.value)
                idx_v = self._emit_expr(stmt.target.slice)
                self._call_list_get(lst_v, idx_v)
                cur_v = self.alloc_tmp()
                self.emit(f"set {cur_v} __ret")
                rhs = self._emit_expr(stmt.value)
                res_v = self.alloc_tmp()
                self.emit(f"set {res_v} {cur_v} {op_sym} {rhs}")
                self._call_list_set(lst_v, idx_v, res_v)
            else:
                raise self.err("unsupported augmented assignment target", stmt.target)
            self.free_tmp_to(saved)
            return

        if isinstance(stmt, ast.Return):
            saved = self.tmp_depth
            if stmt.value is not None:
                val = self._emit_expr(stmt.value)
                self.emit(f"set __ret {val}")
            else:
                self.emit("set __ret 0")
            self.used_vars.add("__ret")
            self.free_tmp_to(saved)
            self.emit("ret")
            return

        if isinstance(stmt, ast.If):
            self._emit_if(stmt)
            return

        if isinstance(stmt, ast.While):
            self._emit_while(stmt)
            return

        if isinstance(stmt, ast.For):
            self._emit_for(stmt)
            return

        if isinstance(stmt, ast.Break):
            if not self.loop_stack:
                raise self.err("'break' outside loop", stmt)
            ctx = self.loop_stack[-1]
            if ctx.brk_var is None:
                ctx.brk_var = self.alloc_loop_var("_brk_")
            ctx.used_brk = True
            self.emit(f"set {ctx.brk_var} 1")
            return

        if isinstance(stmt, ast.Continue):
            if not self.loop_stack:
                raise self.err("'continue' outside loop", stmt)
            ctx = self.loop_stack[-1]
            if ctx.cnt_var is None:
                ctx.cnt_var = self.alloc_loop_var("_cnt_")
            ctx.used_cnt = True
            self.emit(f"set {ctx.cnt_var} 1")
            return

        raise self.err(f"unsupported statement '{type(stmt).__name__}'", stmt)

    def _emit_assign(self, target: ast.AST, value: ast.expr, node: ast.AST) -> None:
        saved = self.tmp_depth
        if isinstance(target, (ast.Tuple, ast.List)):
            if not isinstance(value, (ast.Tuple, ast.List)) or len(target.elts) != len(value.elts):
                raise self.err("tuple unpacking requires matching tuple/list literal on RHS", node)
            tmps: list[str] = []
            types: list[str | None] = []
            for elt in value.elts:
                t_inf = self._infer_type(elt)
                types.append(t_inf)
                r = self._emit_expr(elt)
                t = self.alloc_tmp()
                self.emit(f"set {t} {r}")
                tmps.append(t)
            for tgt, tmp_v, t_inf in zip(target.elts, tmps, types):
                if not isinstance(tgt, ast.Name):
                    raise self.err("tuple unpacking targets must be variable names", tgt)
                dst = self.mangle_var(tgt.id)
                if t_inf:
                    self.var_types[dst] = t_inf
                self.emit(f"set {dst} {tmp_v}")
            self.free_tmp_to(saved)
            return

        if isinstance(target, ast.Name):
            dst = self.mangle_var(target.id)
            t_inf = self._infer_type(value)
            if t_inf:
                self.var_types[dst] = t_inf
            if isinstance(value, ast.List) and value.elts:
                et = self._infer_type(value.elts[0])
                if et:
                    self.list_elem_types[dst] = et
            rhs = self._emit_expr(value)
            if rhs != dst:
                self.emit(f"set {dst} {rhs}")
            self.free_tmp_to(saved)
            return

        if isinstance(target, ast.Attribute):
            _, off = self._resolve_class_for_attr(target.value, target.attr, for_method=False)
            obj_v = self._emit_expr(target.value)
            ptr_v = self._offset_ptr(obj_v, off)
            rhs = self._emit_expr(value)
            self.emit(f"arr_set {ptr_v} {rhs}")
            self.free_tmp_to(saved)
            return

        if isinstance(target, ast.Subscript):
            t_tgt = self._infer_type(target.value)
            if t_tgt == "str":
                raise self.err("strings are immutable and cannot be assigned by index", target)
            if t_tgt != "list":
                raise self.err("ambiguous subscript assignment target; annotate variable as ': list'", target)
            self.uses_lists = True
            lst_v = self._emit_expr(target.value)
            idx_v = self._emit_expr(target.slice)
            rhs = self._emit_expr(value)
            self._call_list_set(lst_v, idx_v, rhs)
            self.free_tmp_to(saved)
            return

        raise self.err("unsupported assignment target", target)

    def _emit_block_with_loop_guards(self, stmts: list[ast.stmt], ctx: LoopCtx | None) -> None:
        if ctx is None:
            for s in stmts:
                self._emit_stmt(s)
            return
        # Wrap subsequent statements if break/continue happened
        for i, s in enumerate(stmts):
            self._emit_stmt(s)
            if isinstance(s, (ast.Break, ast.Continue)) and i + 1 < len(stmts):
                break
            # Check if nested `if` inside this block could set brk/cnt
            has_ctrl = self._has_break_or_continue(s)
            if has_ctrl and i + 1 < len(stmts):
                cond_parts: list[str] = []
                if ctx.brk_var:
                    cond_parts.append(f"{ctx.brk_var} == 0")
                if ctx.cnt_var:
                    cond_parts.append(f"{ctx.cnt_var} == 0")
                if len(cond_parts) == 1:
                    self.emit(f"if {cond_parts[0]}")
                    self.indent_level += 1
                    self._emit_block_with_loop_guards(stmts[i + 1 :], ctx)
                    self.indent_level -= 1
                    self.emit("end")
                elif len(cond_parts) == 2:
                    self.emit(f"if {ctx.brk_var} == 0")
                    self.indent_level += 1
                    self.emit(f"if {ctx.cnt_var} == 0")
                    self.indent_level += 1
                    self._emit_block_with_loop_guards(stmts[i + 1 :], ctx)
                    self.indent_level -= 1
                    self.emit("end")
                    self.indent_level -= 1
                    self.emit("end")
                return

    def _has_break_or_continue(self, node: ast.AST) -> bool:
        for sub in ast.walk(node):
            if sub is not node and isinstance(sub, (ast.While, ast.For)):
                continue
            if isinstance(sub, (ast.Break, ast.Continue)):
                return True
        return False

    def _scan_loop_ctrl(self, stmts: list[ast.stmt]) -> tuple[bool, bool]:
        has_brk = False
        has_cnt = False

        def walk(n: ast.AST) -> None:
            nonlocal has_brk, has_cnt
            if isinstance(n, ast.Break):
                has_brk = True
                return
            if isinstance(n, ast.Continue):
                has_cnt = True
                return
            if isinstance(n, (ast.While, ast.For)):
                return
            for ch in ast.iter_child_nodes(n):
                walk(ch)

        for s in stmts:
            walk(s)
        return has_brk, has_cnt

    def _emit_if(self, stmt: ast.If) -> None:
        saved = self.tmp_depth
        cond_v = self._emit_cond(stmt.test)
        self.emit(f"if {cond_v} != 0")
        self.free_tmp_to(saved)
        self.indent_level += 1
        ctx = self.loop_stack[-1] if self.loop_stack else None
        self._emit_block_with_loop_guards(stmt.body, ctx)
        self.indent_level -= 1
        if stmt.orelse:
            self.emit("else")
            self.indent_level += 1
            if len(stmt.orelse) == 1 and isinstance(stmt.orelse[0], ast.If):
                self._emit_if(stmt.orelse[0])
            else:
                self._emit_block_with_loop_guards(stmt.orelse, ctx)
            self.indent_level -= 1
        self.emit("end")

    def _emit_while(self, stmt: ast.While) -> None:
        if stmt.orelse:
            raise self.err("while...else is not supported", stmt)
        has_brk, has_cnt = self._scan_loop_ctrl(stmt.body)
        brk_var = self.alloc_loop_var("_brk_") if has_brk else None
        cnt_var = self.alloc_loop_var("_cnt_") if has_cnt else None
        if brk_var:
            self.emit(f"set {brk_var} 0")
        ctx = LoopCtx(brk_var=brk_var, cnt_var=cnt_var)

        loop_flag = self.alloc_loop_var("_lp_")
        saved = self.tmp_depth
        cond_v = self._emit_cond(stmt.test)
        self.emit(f"set {loop_flag} {cond_v}")
        self.free_tmp_to(saved)
        if brk_var:
            self.emit(f"if {brk_var} != 0")
            self.indent_level += 1
            self.emit(f"set {loop_flag} 0")
            self.indent_level -= 1
            self.emit("end")

        self.emit(f"while {loop_flag} != 0")
        self.indent_level += 1
        if cnt_var:
            self.emit(f"set {cnt_var} 0")
        self.loop_stack.append(ctx)
        self._emit_block_with_loop_guards(stmt.body, ctx)
        self.loop_stack.pop()

        saved = self.tmp_depth
        cond_v2 = self._emit_cond(stmt.test)
        self.emit(f"set {loop_flag} {cond_v2}")
        self.free_tmp_to(saved)
        if brk_var:
            self.emit(f"if {brk_var} != 0")
            self.indent_level += 1
            self.emit(f"set {loop_flag} 0")
            self.indent_level -= 1
            self.emit("end")
        self.indent_level -= 1
        self.emit("end")

    def _emit_for(self, stmt: ast.For) -> None:
        if stmt.orelse:
            raise self.err("for...else is not supported", stmt)
        if not isinstance(stmt.target, ast.Name):
            raise self.err("for loop target must be a simple variable name", stmt.target)
        loop_var = self.mangle_var(stmt.target.id)
        has_brk, has_cnt = self._scan_loop_ctrl(stmt.body)
        brk_var = self.alloc_loop_var("_brk_") if has_brk else None
        cnt_var = self.alloc_loop_var("_cnt_") if has_cnt else None
        if brk_var:
            self.emit(f"set {brk_var} 0")
        ctx = LoopCtx(brk_var=brk_var, cnt_var=cnt_var)

        # Case 1: for i in range(...)
        if isinstance(stmt.iter, ast.Call) and isinstance(stmt.iter.func, ast.Name) and stmt.iter.func.id == "range":
            args = stmt.iter.args
            if not (1 <= len(args) <= 3):
                raise self.err("range() requires 1..3 arguments", stmt.iter)
            saved = self.tmp_depth
            if len(args) == 1:
                start_v = "0"
                stop_v = self._emit_expr(args[0])
                step_v = "1"
            elif len(args) == 2:
                start_v = self._emit_expr(args[0])
                stop_v = self._emit_expr(args[1])
                step_v = "1"
            else:
                start_v = self._emit_expr(args[0])
                stop_v = self._emit_expr(args[1])
                step_v = self._emit_expr(args[2])

            stop_reg = self.alloc_loop_var("_rstop_")
            step_reg = self.alloc_loop_var("_rstep_")
            self.emit(f"set {loop_var} {start_v}")
            self.emit(f"set {stop_reg} {stop_v}")
            self.emit(f"set {step_reg} {step_v}")
            self.free_tmp_to(saved)

            cond_reg = self.alloc_loop_var("_rcnd_")
            self._emit_range_cond(cond_reg, loop_var, stop_reg, step_reg, brk_var)
            self.emit(f"while {cond_reg} != 0")
            self.indent_level += 1
            if cnt_var:
                self.emit(f"set {cnt_var} 0")
            self.loop_stack.append(ctx)
            self._emit_block_with_loop_guards(stmt.body, ctx)
            self.loop_stack.pop()
            self.emit(f"set {loop_var} {loop_var} + {step_reg}")
            self._emit_range_cond(cond_reg, loop_var, stop_reg, step_reg, brk_var)
            self.indent_level -= 1
            self.emit("end")
            return

        # Case 2: for item in list_expr
        if self._infer_type(stmt.iter) == "str":
            raise self.err("iterating directly over str is not supported; use 'for i in range(len(s)):'", stmt.iter)
        self.uses_lists = True
        saved = self.tmp_depth
        lst_v = self._emit_expr(stmt.iter)
        hdr_reg = self.alloc_loop_var("_lhdr_")
        len_reg = self.alloc_loop_var("_llen_")
        ptr_reg = self.alloc_loop_var("_lptr_")
        idx_reg = self.alloc_loop_var("_lidx_")
        self.emit(f"set {hdr_reg} {lst_v}")
        self.free_tmp_to(saved)

        if isinstance(stmt.iter, ast.Name):
            et = self.list_elem_types.get(self.mangle_var(stmt.iter.id))
            if et and et != "scalar":
                self.var_types[loop_var] = et

        self.emit(f"arr_get {hdr_reg} {len_reg}")
        ptr_off = self.alloc_tmp()
        self.emit(f"set {ptr_off} {hdr_reg} + 2")
        self.emit(f"arr_get {ptr_off} {ptr_reg}")
        self.free_tmp_to(saved)
        self.emit(f"set {idx_reg} 0")

        cond_reg = self.alloc_loop_var("_lcnd_")
        self.emit(f"set {cond_reg} {idx_reg} < {len_reg}")
        if brk_var:
            self.emit(f"if {brk_var} != 0")
            self.indent_level += 1
            self.emit(f"set {cond_reg} 0")
            self.indent_level -= 1
            self.emit("end")

        self.emit(f"while {cond_reg} != 0")
        self.indent_level += 1
        if cnt_var:
            self.emit(f"set {cnt_var} 0")
        elem_off = self.alloc_tmp()
        self.emit(f"set {elem_off} {ptr_reg} + {idx_reg}")
        self.emit(f"arr_get {elem_off} {loop_var}")
        self.free_tmp_to(saved)
        self.loop_stack.append(ctx)
        self._emit_block_with_loop_guards(stmt.body, ctx)
        self.loop_stack.pop()
        self.emit(f"set {idx_reg} {idx_reg} + 1")
        self.emit(f"set {cond_reg} {idx_reg} < {len_reg}")
        if brk_var:
            self.emit(f"if {brk_var} != 0")
            self.indent_level += 1
            self.emit(f"set {cond_reg} 0")
            self.indent_level -= 1
            self.emit("end")
        self.indent_level -= 1
        self.emit("end")

    def _emit_range_cond(self, cond_reg: str, var: str, stop_reg: str, step_reg: str, brk_var: str | None) -> None:
        self.emit(f"if {step_reg} >= 0")
        self.indent_level += 1
        self.emit(f"set {cond_reg} {var} < {stop_reg}")
        self.indent_level -= 1
        self.emit("else")
        self.indent_level += 1
        self.emit(f"set {cond_reg} {var} > {stop_reg}")
        self.indent_level -= 1
        self.emit("end")
        if brk_var:
            self.emit(f"if {brk_var} != 0")
            self.indent_level += 1
            self.emit(f"set {cond_reg} 0")
            self.indent_level -= 1
            self.emit("end")

    # ------------------------------------------------------------------
    # Expressions & Calls
    # ------------------------------------------------------------------
    def _emit_cond(self, node: ast.AST) -> str:
        return self._emit_expr(node)

    def _emit_expr(self, node: ast.AST) -> str:
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool):
                return "1" if node.value else "0"
            if node.value is None:
                return "0"
            if isinstance(node.value, str):
                return ps_quote(node.value)
            if isinstance(node.value, (int, float)):
                return repr(node.value)
            raise self.err(f"unsupported constant {node.value!r}", node)

        if isinstance(node, ast.Name):
            if node.id == "True":
                return "1"
            if node.id == "False":
                return "0"
            if node.id == "None":
                return "0"
            return self.mangle_var(node.id)

        if isinstance(node, ast.UnaryOp):
            val = self._emit_expr(node.operand)
            if isinstance(node.op, ast.UAdd):
                return val
            dst = self.alloc_tmp()
            if isinstance(node.op, ast.USub):
                self.emit(f"set {dst} neg {val}")
                return dst
            if isinstance(node.op, ast.Not):
                self.emit(f"set {dst} not {val}")
                return dst
            raise self.err(f"unsupported unary op {type(node.op).__name__}", node)

        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Mult) and (isinstance(node.left, ast.List) or isinstance(node.right, ast.List)):
                return self._emit_list_repeat(node)
            left = self._emit_expr(node.left)
            right = self._emit_expr(node.right)
            dst = self.alloc_tmp()
            if isinstance(node.op, ast.Pow):
                self.used_vars.update(("__pw_b", "__pw_e", "__ret"))
                self.emit(f"set __pw_b {left}")
                self.emit(f"set __pw_e {right}")
                self.emit("call __pow")
                self.emit(f"set {dst} __ret")
                return dst
            op_map = {
                ast.Add: "+",
                ast.Sub: "-",
                ast.Mult: "*",
                ast.Div: "/",
                ast.FloorDiv: "//",
                ast.Mod: "%",
            }
            sym = op_map.get(type(node.op))
            if sym is None:
                raise self.err(f"unsupported binary op {type(node.op).__name__}", node)
            if sym == "+" and (self._infer_type(node.left) == "str" or self._infer_type(node.right) == "str"):
                sym = ".."
            self.emit(f"set {dst} {left} {sym} {right}")
            return dst

        if isinstance(node, ast.BoolOp):
            dst = self.alloc_tmp()
            if isinstance(node.op, ast.And):
                self._emit_bool_and(node.values, dst)
            else:
                self._emit_bool_or(node.values, dst)
            return dst

        if isinstance(node, ast.Compare):
            return self._emit_compare(node)

        if isinstance(node, ast.IfExp):
            dst = self.alloc_tmp()
            saved = self.tmp_depth
            cond_v = self._emit_cond(node.test)
            self.emit(f"if {cond_v} != 0")
            self.free_tmp_to(saved)
            self.indent_level += 1
            b_v = self._emit_expr(node.body)
            self.emit(f"set {dst} {b_v}")
            self.free_tmp_to(saved)
            self.indent_level -= 1
            self.emit("else")
            self.indent_level += 1
            e_v = self._emit_expr(node.orelse)
            self.emit(f"set {dst} {e_v}")
            self.free_tmp_to(saved)
            self.indent_level -= 1
            self.emit("end")
            return dst

        if isinstance(node, ast.JoinedStr):
            if not node.values:
                return ps_quote("")
            acc = self._emit_fstring_part(node.values[0])
            for part in node.values[1:]:
                rhs = self._emit_fstring_part(part)
                dst = self.alloc_tmp()
                self.emit(f"set {dst} {acc} .. {rhs}")
                acc = dst
            return acc

        if isinstance(node, ast.List):
            return self._emit_list_literal(node)

        if isinstance(node, ast.Subscript):
            val_t = self._infer_type(node.value)
            if isinstance(node.slice, ast.Slice):
                if node.slice.step is not None:
                    raise self.err("slice step is not supported", node.slice)
                if val_t == "list":
                    raise self.err("list slicing is not supported (only string slicing s[a:b] is supported)", node)
                if val_t != "str":
                    raise self.err("ambiguous type for slicing; annotate variable as ': str'", node)
                s_v = self._emit_expr(node.value)
                slen = self.alloc_tmp()
                self.emit(f"str_len {s_v} {slen}")
                if node.slice.lower is None:
                    lo = self.alloc_tmp()
                    self.emit(f"set {lo} 0")
                else:
                    lo_raw = self._emit_expr(node.slice.lower)
                    lo = self.alloc_tmp()
                    self.emit(f"set {lo} {lo_raw}")
                    self.emit(f"if {lo} < 0")
                    self.indent_level += 1
                    self.emit(f"set {lo} {slen} + {lo}")
                    self.indent_level -= 1
                    self.emit("end")
                    self.emit(f"if {lo} < 0")
                    self.indent_level += 1
                    self.emit(f"set {lo} 0")
                    self.indent_level -= 1
                    self.emit("end")
                if node.slice.upper is None:
                    hi = slen
                else:
                    hi_raw = self._emit_expr(node.slice.upper)
                    hi = self.alloc_tmp()
                    self.emit(f"set {hi} {hi_raw}")
                    self.emit(f"if {hi} < 0")
                    self.indent_level += 1
                    self.emit(f"set {hi} {slen} + {hi}")
                    self.indent_level -= 1
                    self.emit("end")
                length = self.alloc_tmp()
                self.emit(f"set {length} {hi} - {lo}")
                dst = self.alloc_tmp()
                self.emit(f"str_sub {s_v} {lo} {length} {dst}")
                return dst

            if val_t == "str":
                s_v = self._emit_expr(node.value)
                idx_raw = self._emit_expr(node.slice)
                idx_r = self.alloc_tmp()
                self.emit(f"set {idx_r} {idx_raw}")
                self.emit(f"if {idx_r} < 0")
                self.indent_level += 1
                slen = self.alloc_tmp()
                self.emit(f"str_len {s_v} {slen}")
                self.emit(f"set {idx_r} {slen} + {idx_r}")
                self.indent_level -= 1
                self.emit("end")
                dst = self.alloc_tmp()
                self.emit(f"str_sub {s_v} {idx_r} 1 {dst}")
                return dst

            if val_t == "list":
                self.uses_lists = True
                lst_v = self._emit_expr(node.value)
                idx_v = self._emit_expr(node.slice)
                self._call_list_get(lst_v, idx_v)
                dst = self.alloc_tmp()
                self.emit(f"set {dst} __ret")
                return dst

            raise self.err("ambiguous subscript target; annotate variable as ': str' or ': list'", node)

        if isinstance(node, ast.Attribute):
            chain = _extract_attr_chain(node)
            if chain == ["inp", "mx"]:
                self.used_vars.add("mx")
                return "mx"
            if chain == ["inp", "my"]:
                self.used_vars.add("my")
                return "my"
            if chain == ["inp", "mdown"]:
                self.used_vars.add("mdown")
                return "mdown"
            if chain == ["inp", "mclick"]:
                self.used_vars.add("mclick")
                return "mclick"
            if chain == ["inp", "mrelease"]:
                self.used_vars.add("mrelease")
                return "mrelease"
            if chain == ["inp", "mshift"]:
                self.used_vars.add("mshift")
                return "mshift"
            if chain == ["inp", "key"]:
                self.used_vars.add("key")
                return "key"
            if chain == ["inp", "shift"]:
                self.used_vars.add("shift")
                return "shift"
            if chain == ["inp", "ctrl"]:
                self.used_vars.add("ctrl")
                return "ctrl"
            if chain == ["inp", "mwheel"]:
                self.used_vars.add("mwheel")
                return "mwheel"
            if chain and len(chain) == 2 and chain[0] == "sys":
                if chain[1] in SYS_VAR_NAMES:
                    self.used_vars.add(chain[1])
                    return chain[1]
            if chain == ["math", "pi"]:
                return "3.141592653589793"
            if chain == ["math", "tau"]:
                return "6.283185307179586"
            _, off = self._resolve_class_for_attr(node.value, node.attr, for_method=False)
            obj_v = self._emit_expr(node.value)
            ptr_v = self._offset_ptr(obj_v, off)
            dst = self.alloc_tmp()
            self.emit(f"arr_get {ptr_v} {dst}")
            return dst

        if isinstance(node, ast.Call):
            return self._emit_call_expr(node)

        raise self.err(f"unsupported expression '{type(node).__name__}'", node)

    def _emit_fstring_part(self, part: ast.AST) -> str:
        if isinstance(part, ast.Constant):
            return ps_quote(str(part.value))
        if isinstance(part, ast.FormattedValue):
            val = self._emit_expr(part.value)
            if part.format_spec is not None and isinstance(part.format_spec, ast.JoinedStr) and part.format_spec.values:
                spec_part = part.format_spec.values[0]
                if isinstance(spec_part, ast.Constant) and isinstance(spec_part.value, str):
                    spec = spec_part.value
                    if spec == ".0f":
                        dst = self.alloc_tmp()
                        self.emit(f"set {dst} round {val}")
                        return dst
                    if spec == ".1f":
                        t1 = self.alloc_tmp()
                        t2 = self.alloc_tmp()
                        self.emit(f"set {t1} {val} * 10")
                        self.emit(f"set {t2} round {t1}")
                        self.emit(f"set {t1} {t2} / 10")
                        return t1
                    if spec == ".2f":
                        t1 = self.alloc_tmp()
                        t2 = self.alloc_tmp()
                        self.emit(f"set {t1} {val} * 100")
                        self.emit(f"set {t2} round {t1}")
                        self.emit(f"set {t1} {t2} / 100")
                        return t1
            return val
        raise self.err("unsupported f-string component", part)

    def _emit_bool_and(self, values: list[ast.expr], dst: str) -> None:
        v0 = self._emit_expr(values[0])
        self.emit(f"set {dst} {v0}")
        if len(values) == 1:
            return
        self.emit(f"if {dst} != 0")
        self.indent_level += 1
        self._emit_bool_and(values[1:], dst)
        self.indent_level -= 1
        self.emit("end")

    def _emit_bool_or(self, values: list[ast.expr], dst: str) -> None:
        v0 = self._emit_expr(values[0])
        self.emit(f"set {dst} {v0}")
        if len(values) == 1:
            return
        self.emit(f"if {dst} == 0")
        self.indent_level += 1
        self._emit_bool_or(values[1:], dst)
        self.indent_level -= 1
        self.emit("end")

    def _emit_compare(self, node: ast.Compare) -> str:
        op_map = {
            ast.Eq: "==",
            ast.NotEq: "!=",
            ast.Lt: "<",
            ast.LtE: "<=",
            ast.Gt: ">",
            ast.GtE: ">=",
        }
        cur_left = self._emit_expr(node.left)
        if len(node.ops) == 1:
            op = node.ops[0]
            right = self._emit_expr(node.comparators[0])
            dst = self.alloc_tmp()
            if isinstance(op, ast.In):
                self.emit(f"set {dst} {right} in {cur_left}")
                return dst
            if isinstance(op, ast.NotIn):
                t = self.alloc_tmp()
                self.emit(f"set {t} {right} in {cur_left}")
                self.emit(f"set {dst} not {t}")
                return dst
            sym = op_map.get(type(op))
            if sym is None:
                raise self.err(f"unsupported comparison '{type(op).__name__}'", node)
            self.emit(f"set {dst} {cur_left} {sym} {right}")
            return dst

        # Chained comparison: a < b < c
        dst = self.alloc_tmp()
        self.emit(f"set {dst} 1")
        for i, (op, comp_node) in enumerate(zip(node.ops, node.comparators)):
            sym = op_map.get(type(op))
            if sym is None:
                raise self.err(f"unsupported chained comparison '{type(op).__name__}'", node)
            r_raw = self._emit_expr(comp_node)
            r_v = r_raw
            if i + 1 < len(node.ops) and not isinstance(comp_node, (ast.Name, ast.Constant)):
                r_v = self.alloc_tmp()
                self.emit(f"set {r_v} {r_raw}")
            self.emit(f"if {dst} != 0")
            self.indent_level += 1
            self.emit(f"set {dst} {cur_left} {sym} {r_v}")
            self.indent_level -= 1
            self.emit("end")
            cur_left = r_v
        return dst

    def _offset_ptr(self, obj_v: str, off: int) -> str:
        if off == 0:
            return obj_v
        p = self.alloc_tmp()
        self.emit(f"set {p} {obj_v} + {off}")
        return p

    def _emit_list_literal(self, node: ast.List) -> str:
        cap = max(4, len(node.elts))
        hdr = self.alloc_tmp()
        self._call_list_new(str(cap), hdr)
        for elt in node.elts:
            v = self._emit_expr(elt)
            self._call_list_push(hdr, v)
        return hdr

    def _emit_list_repeat(self, node: ast.BinOp) -> str:
        if isinstance(node.left, ast.List):
            lst_node, cnt_node = node.left, node.right
        else:
            lst_node, cnt_node = node.right, node.left  # type: ignore[assignment]
        if len(lst_node.elts) != 1:
            raise self.err("only single-element list repetition '[val] * n' is supported", node)
        cnt_v = self._emit_expr(cnt_node)
        val_v = self._emit_expr(lst_node.elts[0])
        hdr = self.alloc_tmp()
        self._call_list_new(cnt_v, hdr)
        idx = self.alloc_tmp()
        self.emit(f"set {idx} 0")
        self.emit(f"while {idx} < {cnt_v}")
        self.indent_level += 1
        self._call_list_push(hdr, val_v)
        self.emit(f"set {idx} {idx} + 1")
        self.indent_level -= 1
        self.emit("end")
        return hdr

    def _call_list_new(self, cap_expr: str, dst: str) -> None:
        self.used_vars.update(("__lp_cap", "__ret"))
        self.emit(f"set __lp_cap {cap_expr}")
        self.emit("call __l_new")
        self.emit(f"set {dst} __ret")

    def _call_list_push(self, hdr_expr: str, val_expr: str) -> None:
        self.used_vars.update(("__lp_hdr", "__lp_val"))
        self.emit(f"set __lp_hdr {hdr_expr}")
        self.emit(f"set __lp_val {val_expr}")
        self.emit("call __l_push")

    def _call_list_get(self, hdr_expr: str, idx_expr: str) -> None:
        self.used_vars.update(("__lp_hdr", "__lp_idx", "__ret"))
        self.emit(f"set __lp_hdr {hdr_expr}")
        self.emit(f"set __lp_idx {idx_expr}")
        self.emit("call __l_get")

    def _call_list_set(self, hdr_expr: str, idx_expr: str, val_expr: str) -> None:
        self.used_vars.update(("__lp_hdr", "__lp_idx", "__lp_val"))
        self.emit(f"set __lp_hdr {hdr_expr}")
        self.emit(f"set __lp_idx {idx_expr}")
        self.emit(f"set __lp_val {val_expr}")
        self.emit("call __l_set")

    def _emit_call_stmt(self, node: ast.Call) -> None:
        saved = self.tmp_depth
        self._emit_call_expr(node, expect_ret=False)
        self.free_tmp_to(saved)

    def _bind_ui_args(
        self,
        node: ast.Call,
        params: tuple[str, ...],
        defaults: dict[str, str],
    ) -> list[str]:
        if len(node.args) > len(params):
            raise self.err(f"ui.{node.func.attr}() takes at most {len(params)} arguments", node)  # type: ignore[attr-defined]
        bound: dict[str, str] = {}
        for pname, arg_node in zip(params, node.args):
            bound[pname] = self._emit_expr(arg_node)
        for kw in node.keywords:
            if kw.arg is None:
                raise self.err("**kwargs is not supported", kw)
            if kw.arg not in params:
                raise self.err(f"unexpected keyword argument '{kw.arg}'", kw)
            if kw.arg in bound:
                raise self.err(f"multiple values for argument '{kw.arg}'", kw)
            bound[kw.arg] = self._emit_expr(kw.value)
        out: list[str] = []
        for pname in params:
            if pname in bound:
                out.append(bound[pname])
            elif pname in defaults:
                out.append(defaults[pname])
            else:
                raise self.err(f"missing required argument '{pname}'", node)
        return out

    def _emit_call_expr(self, node: ast.Call, expect_ret: bool = True) -> str:
        chain = _extract_attr_chain(node.func)
        if chain and len(chain) == 2 and chain[0] == "ui":
            fname = chain[1]
            if fname == "color":
                a = self._bind_ui_args(node, ("role",), {})
                dst = self.alloc_tmp()
                self.emit(f"ui_color {a[0]} {dst}")
                return dst
            if fname == "hit":
                a = self._bind_ui_args(node, ("x", "y", "w", "h"), {})
                dst = self.alloc_tmp()
                self.emit(f"ui_hit {a[0]} {a[1]} {a[2]} {a[3]} {dst}")
                return dst
            if fname == "panel":
                a = self._bind_ui_args(node, ("x", "y", "w", "h", "title"), {"title": '""'})
                self.emit(f"ui_panel {a[0]} {a[1]} {a[2]} {a[3]} {a[4]}")
                return "0"
            if fname == "button":
                a = self._bind_ui_args(node, ("x", "y", "w", "h", "label", "primary"), {"primary": "0"})
                dst = self.alloc_tmp()
                self.emit(f"ui_button {a[0]} {a[1]} {a[2]} {a[3]} {a[4]} {a[5]} {dst}")
                return dst
            if fname == "toggle":
                a = self._bind_ui_args(node, ("x", "y", "val", "label"), {"label": '""'})
                dst = self.alloc_tmp()
                self.emit(f"ui_toggle {a[0]} {a[1]} {a[2]} {a[3]} {dst}")
                return dst
            if fname == "slider":
                a = self._bind_ui_args(node, ("x", "y", "w", "val", "min_v", "max_v"), {})
                dst = self.alloc_tmp()
                self.emit(f"ui_slider {a[0]} {a[1]} {a[2]} {a[3]} {a[4]} {a[5]} {dst}")
                return dst
            if fname == "tab":
                a = self._bind_ui_args(node, ("x", "y", "w", "h", "label", "active"), {})
                dst = self.alloc_tmp()
                self.emit(f"ui_tab {a[0]} {a[1]} {a[2]} {a[3]} {a[4]} {a[5]} {dst}")
                return dst
            raise self.err(f"unknown ui.{fname}() call", node)

        if node.keywords:
            raise self.err("keyword arguments are not supported", node)

        # 1. PenOS module syscalls
        if chain == ["app", "set_title"] or chain == ["win", "title"]:
            arg = self._emit_expr(node.args[0])
            self.emit(f"win_title {arg}")
            return "0"
        if chain == ["app", "close"] or chain == ["win", "close"]:
            self.emit("win_close")
            return "0"
        if chain == ["app", "redraw"]:
            self.emit("redraw")
            return "0"

        if chain == ["clip", "set"]:
            arg = self._emit_expr(node.args[0])
            self.emit(f"clip_set {arg}")
            return "0"
        if chain == ["clip", "get"]:
            dst = self.alloc_tmp()
            self.emit(f"clip_get {dst}")
            return dst

        if chain == ["gfx", "clear"]:
            self.emit(f"clear {self._emit_expr(node.args[0])}")
            return "0"
        if chain == ["gfx", "rect"]:
            a = [self._emit_expr(x) for x in node.args]
            self.emit(f"rect {a[0]} {a[1]} {a[2]} {a[3]} {a[4]}")
            return "0"
        if chain == ["gfx", "box"]:
            a = [self._emit_expr(x) for x in node.args]
            self.emit(f"box {a[0]} {a[1]} {a[2]} {a[3]} {a[4]} {a[5]}")
            return "0"
        if chain == ["gfx", "line"]:
            a = [self._emit_expr(x) for x in node.args]
            self.emit(f"line {a[0]} {a[1]} {a[2]} {a[3]} {a[4]} {a[5]}")
            return "0"
        if chain == ["gfx", "circle"]:
            a = [self._emit_expr(x) for x in node.args]
            self.emit(f"circle {a[0]} {a[1]} {a[2]} {a[3]}")
            return "0"
        if chain == ["gfx", "ring"]:
            a = [self._emit_expr(x) for x in node.args]
            self.emit(f"ring {a[0]} {a[1]} {a[2]} {a[3]} {a[4]}")
            return "0"
        if chain == ["gfx", "text"]:
            a = [self._emit_expr(x) for x in node.args]
            mono = a[5] if len(a) >= 6 else "1"
            self.emit(f"text {a[0]} {a[1]} {a[2]} {a[3]} {a[4]} {mono}")
            return "0"
        if chain == ["gfx", "tri"]:
            a = [self._emit_expr(x) for x in node.args]
            self.emit(f"tri {a[0]} {a[1]} {a[2]} {a[3]} {a[4]} {a[5]} {a[6]}")
            return "0"
        if chain == ["gfx", "rgb"]:
            r_v = self._emit_expr(node.args[0])
            g_v = self._emit_expr(node.args[1])
            b_v = self._emit_expr(node.args[2])
            dst = self.alloc_tmp()
            self.emit(f"rgb {r_v} {g_v} {b_v} {dst}")
            return dst

        if chain == ["inp", "kdown"]:
            k = self._emit_expr(node.args[0])
            dst = self.alloc_tmp()
            self.emit(f"kdown {k} {dst}")
            return dst

        if chain == ["sys", "print"]:
            msg = self._emit_expr(node.args[0])
            if len(node.args) >= 2:
                col = self._emit_expr(node.args[1])
                self.emit(f"print {msg} {col}")
            else:
                self.emit(f"print {msg}")
            return "0"
        if chain == ["sys", "exec"]:
            cmd = self._emit_expr(node.args[0])
            self.emit(f"exec {cmd}")
            return "0"
        if chain == ["sys", "heap_used"]:
            dst = self.alloc_tmp()
            self.emit(f"arr_len {dst}")
            return dst
        if chain == ["sys", "export"]:
            t_v = self._emit_expr(node.args[0])
            c_v = self._emit_expr(node.args[1])
            self.emit(f"sys_export {t_v} {c_v}")
            return "0"
        if chain == ["sys", "spawn"]:
            p_v = self._emit_expr(node.args[0])
            if len(node.args) >= 2:
                a_v = self._emit_expr(node.args[1])
                self.emit(f"sys_spawn {p_v} {a_v}")
            else:
                self.emit(f"sys_spawn {p_v}")
            return "0"
        if chain == ["sys", "cfg_get"]:
            k_v = self._emit_expr(node.args[0])
            dst = self.alloc_tmp()
            self.emit(f"cfg_get {k_v} {dst}")
            return dst
        if chain == ["sys", "cfg_set"]:
            k_v = self._emit_expr(node.args[0])
            v_v = self._emit_expr(node.args[1])
            self.emit(f"cfg_set {k_v} {v_v}")
            return "0"
        if chain == ["sys", "cfg_reload"]:
            self.emit("cfg_reload")
            return "0"
        if chain == ["sys", "info"]:
            k_v = self._emit_expr(node.args[0])
            dst = self.alloc_tmp()
            self.emit(f"sys_info {k_v} {dst}")
            return dst
        if chain == ["sys", "snap_save"]:
            self.emit("sys_snap_save")
            return "0"
        if chain == ["sys", "app_install"]:
            if node.args or node.keywords:
                raise CompileError("sys.app_install() takes no arguments", node.lineno, node.col_offset, self.filename)
            self.emit("sys_app_install")
            return "0"
        if chain == ["sys", "set_wm"]:
            e_v = self._emit_expr(node.args[0])
            dst = self.alloc_tmp()
            self.emit(f"sys_set_wm {e_v} {dst}")
            return dst
        if chain == ["sys", "prompt"]:
            m_v = self._emit_expr(node.args[0])
            dst = self.alloc_tmp()
            self.emit(f"sys_prompt {m_v} {dst}")
            return dst
        if chain == ["sys", "open_editor"]:
            p_v = self._emit_expr(node.args[0])
            self.emit(f"sys_open_editor {p_v}")
            return "0"
        if chain == ["sys", "import_file"]:
            d_v = self._emit_expr(node.args[0]) if node.args else ps_quote("/")
            self.emit(f"sys_import_file {d_v}")
            return "0"
        if chain == ["cfg", "path"]:
            a_v = self._emit_expr(node.args[0])
            t1 = self.alloc_tmp()
            dst = self.alloc_tmp()
            self.emit(f'set {t1} "/home/user/.config/" .. {a_v}')
            self.emit(f'set {dst} {t1} .. ".cfg"')
            return dst
        if chain == ["cfg", "get"]:
            self.uses_app_cfg = True
            self.used_vars.update(("__cg_app", "__cg_key", "__cg_def", "__ret"))
            a_v = self._emit_expr(node.args[0])
            k_v = self._emit_expr(node.args[1])
            d_v = self._emit_expr(node.args[2]) if len(node.args) >= 3 else '""'
            self.emit(f"set __cg_app {a_v}")
            self.emit(f"set __cg_key {k_v}")
            self.emit(f"set __cg_def {d_v}")
            self.emit("call __cfg_get")
            dst = self.alloc_tmp()
            self.emit(f"set {dst} __ret")
            return dst
        if chain == ["cfg", "get_int"]:
            self.uses_app_cfg = True
            self.used_vars.update(("__cg_app", "__cg_key", "__cg_def", "__ret"))
            a_v = self._emit_expr(node.args[0])
            k_v = self._emit_expr(node.args[1])
            d_v = self._emit_expr(node.args[2]) if len(node.args) >= 3 else "0"
            self.emit(f"set __cg_app {a_v}")
            self.emit(f"set __cg_key {k_v}")
            self.emit('set __cg_def ""')
            self.emit("call __cfg_get")
            dst = self.alloc_tmp()
            self.emit('if __ret == ""')
            self.indent_level += 1
            self.emit(f"set {dst} {d_v}")
            self.indent_level -= 1
            self.emit("else")
            self.indent_level += 1
            self.emit(f"set {dst} int __ret")
            self.indent_level -= 1
            self.emit("end")
            return dst
        if chain == ["cfg", "set"]:
            self.uses_app_cfg = True
            self.used_vars.update(("__cg_app", "__cg_key", "__cg_val"))
            a_v = self._emit_expr(node.args[0])
            k_v = self._emit_expr(node.args[1])
            v_v = self._emit_expr(node.args[2])
            self.emit(f"set __cg_app {a_v}")
            self.emit(f"set __cg_key {k_v}")
            self.emit(f"set __cg_val {v_v}")
            self.emit("call __cfg_set")
            return "0"
        if chain == ["cfg", "remove"]:
            self.uses_app_cfg = True
            self.used_vars.update(("__cg_app", "__cg_key"))
            a_v = self._emit_expr(node.args[0])
            k_v = self._emit_expr(node.args[1])
            self.emit(f"set __cg_app {a_v}")
            self.emit(f"set __cg_key {k_v}")
            self.emit("call __cfg_del")
            return "0"
        if chain == ["sys", "clip_set"]:
            arg = self._emit_expr(node.args[0])
            self.emit(f"clip_set {arg}")
            return "0"
        if chain == ["sys", "clip_get"]:
            dst = self.alloc_tmp()
            self.emit(f"clip_get {dst}")
            return dst

        if chain == ["vfs", "read"]:
            p = self._emit_expr(node.args[0])
            dst = self.alloc_tmp()
            self.emit(f"set {dst} \"\"")
            self.emit(f"vfs_read {p} {dst}")
            return dst
        if chain == ["vfs", "write"]:
            p = self._emit_expr(node.args[0])
            d = self._emit_expr(node.args[1])
            m = self._emit_expr(node.args[2]) if len(node.args) >= 3 else "0"
            self.emit(f"vfs_write {p} {d} {m}")
            return "0"
        if chain == ["vfs", "append"]:
            p = self._emit_expr(node.args[0])
            d = self._emit_expr(node.args[1])
            self.emit(f"vfs_append {p} {d}")
            return "0"
        if chain == ["vfs", "ls"]:
            p = self._emit_expr(node.args[0]) if node.args else ps_quote(".")
            dst = self.alloc_tmp()
            self.emit(f"vfs_ls {p} {dst}")
            return dst
        if chain in (["vfs", "mv"], ["vfs", "rename"]):
            s_p = self._emit_expr(node.args[0])
            d_p = self._emit_expr(node.args[1])
            self.emit(f"vfs_mv {s_p} {d_p}")
            return "0"
        if chain == ["vfs", "cp"]:
            s_p = self._emit_expr(node.args[0])
            d_p = self._emit_expr(node.args[1])
            self.emit(f"vfs_cp {s_p} {d_p}")
            return "0"
        if chain == ["vfs", "mkdir"]:
            self.emit(f"vfs_mkdir {self._emit_expr(node.args[0])}")
            return "0"
        if chain == ["vfs", "rm"]:
            self.emit(f"vfs_rm {self._emit_expr(node.args[0])}")
            return "0"
        if chain == ["vfs", "stat"]:
            if node.args:
                p = self._emit_expr(node.args[0])
                dst = self.alloc_tmp()
                self.emit(f"vfs_stat {p} {dst}")
                return dst
            self.emit("vfs_stat")
            return "0"
        if chain == ["vfs", "exists"]:
            p = self._emit_expr(node.args[0])
            st = self.alloc_tmp()
            dst = self.alloc_tmp()
            self.emit(f"vfs_stat {p} {st}")
            self.emit(f'set {dst} {st} != "none"')
            return dst
        if chain == ["vfs", "isdir"]:
            p = self._emit_expr(node.args[0])
            st = self.alloc_tmp()
            dst = self.alloc_tmp()
            self.emit(f"vfs_stat {p} {st}")
            self.emit(f'set {dst} {st} == "dir"')
            return dst
        if chain == ["vfs", "size"]:
            p = self._emit_expr(node.args[0])
            st = self.alloc_tmp()
            dst = self.alloc_tmp()
            self.used_vars.add("res")
            self.emit(f"vfs_stat {p} {st}")
            self.emit(f"set {dst} 0")
            self.emit(f'if {st} == "file"')
            self.indent_level += 1
            self.emit(f"set {dst} res")
            self.indent_level -= 1
            self.emit("end")
            return dst
        if chain == ["vfs", "list"]:
            p = self._emit_expr(node.args[0])
            self.used_vars.update(("__lp_path", "__ret"))
            self.emit(f"set __lp_path {p}")
            self.emit("call __vfs_list")
            dst = self.alloc_tmp()
            self.emit(f"set {dst} __ret")
            return dst

        # 2. Math & builtins
        if isinstance(node.func, ast.Name) or (chain and chain[0] == "math"):
            fname = node.func.id if isinstance(node.func, ast.Name) else chain[1]
            unop_map = {
                "abs": "abs",
                "sin": "sin",
                "cos": "cos",
                "tan": "tan",
                "asin": "asin",
                "acos": "acos",
                "atan": "atan",
                "sqrt": "sqrt",
                "floor": "floor",
                "ceil": "ceil",
                "round": "round",
                "int": "int",
                "str": "str",
            }
            if fname in unop_map:
                arg = self._emit_expr(node.args[0])
                dst = self.alloc_tmp()
                self.emit(f"set {dst} {unop_map[fname]} {arg}")
                return dst
            if fname == "float":
                arg = self._emit_expr(node.args[0])
                dst = self.alloc_tmp()
                self.emit(f"set {dst} {arg} + 0")
                return dst
            if fname == "atan2":
                y_v = self._emit_expr(node.args[0])
                x_v = self._emit_expr(node.args[1])
                dst = self.alloc_tmp()
                self.emit(f"set {dst} {y_v} atan2 {x_v}")
                return dst
            if fname == "rand":
                a_v = self._emit_expr(node.args[0])
                b_v = self._emit_expr(node.args[1])
                dst = self.alloc_tmp()
                self.emit(f"set {dst} {a_v} randf {b_v}")
                return dst
            if fname == "randint":
                a_v = self._emit_expr(node.args[0])
                b_v = self._emit_expr(node.args[1])
                dst = self.alloc_tmp()
                self.emit(f"set {dst} {a_v} rand {b_v}")
                return dst
            if fname == "rgb":
                r_v = self._emit_expr(node.args[0])
                g_v = self._emit_expr(node.args[1])
                b_v = self._emit_expr(node.args[2])
                dst = self.alloc_tmp()
                self.emit(f"rgb {r_v} {g_v} {b_v} {dst}")
                return dst
            if fname == "min":
                vals = [self._emit_expr(x) for x in node.args]
                dst = self.alloc_tmp()
                self.emit(f"set {dst} {vals[0]}")
                for v in vals[1:]:
                    self.emit(f"if {v} < {dst}")
                    self.indent_level += 1
                    self.emit(f"set {dst} {v}")
                    self.indent_level -= 1
                    self.emit("end")
                return dst
            if fname == "max":
                vals = [self._emit_expr(x) for x in node.args]
                dst = self.alloc_tmp()
                self.emit(f"set {dst} {vals[0]}")
                for v in vals[1:]:
                    self.emit(f"if {v} > {dst}")
                    self.indent_level += 1
                    self.emit(f"set {dst} {v}")
                    self.indent_level -= 1
                    self.emit("end")
                return dst
            if fname == "len":
                arg_node = node.args[0]
                t = self._infer_type(arg_node)
                if t == "str":
                    arg = self._emit_expr(arg_node)
                    dst = self.alloc_tmp()
                    self.emit(f"str_len {arg} {dst}")
                    return dst
                if t == "list":
                    self.uses_lists = True
                    arg = self._emit_expr(arg_node)
                    dst = self.alloc_tmp()
                    self.emit(f"arr_get {arg} {dst}")
                    return dst
                raise self.err("ambiguous len() argument; annotate variable as ': str' or ': list'", node)
            if fname == "print":
                msg = self._emit_expr(node.args[0])
                self.emit(f"print {msg}")
                return "0"

        # 3. Class instantiation: Entity(...)
        if isinstance(node.func, ast.Name) and node.func.id in self.classes:
            cls = self.classes[node.func.id]
            size = max(1, len(cls.fields))
            base = self.alloc_tmp()
            ptr = self.alloc_tmp()
            nlen = self.alloc_tmp()
            self.emit(f"arr_len {base}")
            self.emit(f"set {ptr} {base} + 1")
            self.emit(f"set {nlen} {base} + {size}")
            self.emit(f"arr_resize {nlen}")
            if "__init__" in cls.methods:
                m = cls.methods["__init__"]
                self._emit_user_call(m, [ptr], node.args, node)
            return ptr

        # 4. User function call
        if isinstance(node.func, ast.Name) and node.func.id in self.functions:
            fn = self.functions[node.func.id]
            self._emit_user_call(fn, [], node.args, node)
            if expect_ret:
                dst = self.alloc_tmp()
                self.emit(f"set {dst} __ret")
                return dst
            return "0"

        # 5. Method call on list or class instance
        if isinstance(node.func, ast.Attribute):
            attr = node.func.attr
            if attr == "append" and len(node.args) == 1:
                self.uses_lists = True
                if isinstance(node.func.value, ast.Name):
                    et = self._infer_type(node.args[0])
                    if et:
                        self.list_elem_types[self.mangle_var(node.func.value.id)] = et
                lst_v = self._emit_expr(node.func.value)
                val_v = self._emit_expr(node.args[0])
                self._call_list_push(lst_v, val_v)
                return "0"
            if attr == "pop" and len(node.args) == 0:
                self.uses_lists = True
                lst_v = self._emit_expr(node.func.value)
                self.used_vars.update(("__lp_hdr", "__ret"))
                self.emit(f"set __lp_hdr {lst_v}")
                self.emit("call __l_pop")
                if expect_ret:
                    dst = self.alloc_tmp()
                    self.emit(f"set {dst} __ret")
                    return dst
                return "0"
            if attr == "clear" and len(node.args) == 0:
                self.uses_lists = True
                lst_v = self._emit_expr(node.func.value)
                self.emit(f"arr_set {lst_v} 0")
                return "0"
            if attr == "find" and 1 <= len(node.args) <= 2:
                recv_t = self._infer_type(node.func.value)
                if recv_t == "str":
                    s_v = self._emit_expr(node.func.value)
                    sub_v = self._emit_expr(node.args[0])
                    st_v = self._emit_expr(node.args[1]) if len(node.args) == 2 else "0"
                    dst = self.alloc_tmp()
                    self.emit(f"str_find {s_v} {sub_v} {st_v} {dst}")
                    return dst
                if recv_t is None and not any("find" in c.methods for c in self.classes.values()):
                    raise self.err("ambiguous .find() target; annotate variable as ': str'", node)

            cls, _ = self._resolve_class_for_attr(node.func.value, attr, for_method=True)
            m = cls.methods[attr]
            obj_v = self._emit_expr(node.func.value)
            self._emit_user_call(m, [obj_v], node.args, node)
            if expect_ret:
                dst = self.alloc_tmp()
                self.emit(f"set {dst} __ret")
                return dst
            return "0"

        raise self.err("unsupported call expression", node)

    def _emit_user_call(
        self,
        fn: FuncInfo,
        prefix_args: list[str],
        ast_args: list[ast.expr],
        call_node: ast.AST,
    ) -> None:
        total_given = len(prefix_args) + len(ast_args)
        min_required = sum(1 for d in fn.defaults if d is None)
        if total_given < min_required or total_given > len(fn.params):
            raise self.err(
                f"function '{fn.name}' expects {min_required}..{len(fn.params)} args, got {total_given}",
                call_node,
            )
        arg_vals: list[str] = list(prefix_args)
        for a in ast_args:
            arg_vals.append(self._emit_expr(a))
        for i in range(total_given, len(fn.params)):
            def_node = fn.defaults[i]
            assert def_node is not None
            arg_vals.append(self._emit_expr(def_node))

        for p_name, val in zip(fn.params, arg_vals):
            p_var = f"_f_{fn.mangled_name}_{p_name}"
            self.used_vars.add(p_var)
            self.local_vars_by_sub.setdefault(fn.mangled_name, set()).add(p_var)
            self.emit(f"set {p_var} {val}")
        self.used_vars.add("__ret")
        self.emit(f"call {fn.mangled_name}")

    # ------------------------------------------------------------------
    # Runtime prelude helpers (only emitted when referenced)
    # ------------------------------------------------------------------
    def _emit_list_helpers(self) -> None:
        self.used_vars.update(
            (
                "__lp_cap",
                "__lp_base",
                "__lp_hdr",
                "__lp_data",
                "__lp_nlen",
                "__lp_i",
                "__lp_val",
                "__lp_len",
                "__lp_ptr",
                "__lp_ncap",
                "__lp_nptr",
                "__lp_k",
                "__lp_src",
                "__lp_dst",
                "__lp_tmp",
                "__lp_pos",
                "__lp_idx",
                "__ret",
            )
        )
        self.lines.extend(
            [
                "sub __l_new",
                "  arr_len __lp_base",
                "  set __lp_hdr __lp_base + 1",
                "  set __lp_data __lp_hdr + 3",
                "  set __lp_nlen __lp_base + 3",
                "  set __lp_nlen __lp_nlen + __lp_cap",
                "  arr_resize __lp_nlen",
                "  arr_set __lp_hdr 0",
                "  set __lp_i __lp_hdr + 1",
                "  arr_set __lp_i __lp_cap",
                "  set __lp_i __lp_hdr + 2",
                "  arr_set __lp_i __lp_data",
                "  set __ret __lp_hdr",
                "end",
                "sub __l_push",
                "  arr_get __lp_hdr __lp_len",
                "  set __lp_i __lp_hdr + 1",
                "  arr_get __lp_i __lp_cap",
                "  set __lp_i __lp_hdr + 2",
                "  arr_get __lp_i __lp_ptr",
                "  if __lp_len >= __lp_cap",
                "    set __lp_ncap __lp_cap * 2",
                "    if __lp_ncap < 4",
                "      set __lp_ncap 4",
                "    end",
                "    arr_len __lp_base",
                "    set __lp_nptr __lp_base + 1",
                "    set __lp_nlen __lp_base + __lp_ncap",
                "    arr_resize __lp_nlen",
                "    set __lp_k 0",
                "    while __lp_k < __lp_len",
                "      set __lp_src __lp_ptr + __lp_k",
                "      set __lp_dst __lp_nptr + __lp_k",
                "      arr_get __lp_src __lp_tmp",
                "      arr_set __lp_dst __lp_tmp",
                "      set __lp_k __lp_k + 1",
                "    end",
                "    set __lp_i __lp_hdr + 1",
                "    arr_set __lp_i __lp_ncap",
                "    set __lp_i __lp_hdr + 2",
                "    arr_set __lp_i __lp_nptr",
                "    set __lp_ptr __lp_nptr",
                "  end",
                "  set __lp_pos __lp_ptr + __lp_len",
                "  arr_set __lp_pos __lp_val",
                "  set __lp_len __lp_len + 1",
                "  arr_set __lp_hdr __lp_len",
                "end",
                "sub __l_get",
                "  arr_get __lp_hdr __lp_len",
                "  if __lp_idx < 0",
                "    set __lp_idx __lp_len + __lp_idx",
                "  end",
                "  set __lp_i __lp_hdr + 2",
                "  arr_get __lp_i __lp_ptr",
                "  set __lp_pos __lp_ptr + __lp_idx",
                "  arr_get __lp_pos __ret",
                "end",
                "sub __l_set",
                "  arr_get __lp_hdr __lp_len",
                "  if __lp_idx < 0",
                "    set __lp_idx __lp_len + __lp_idx",
                "  end",
                "  set __lp_i __lp_hdr + 2",
                "  arr_get __lp_i __lp_ptr",
                "  set __lp_pos __lp_ptr + __lp_idx",
                "  arr_set __lp_pos __lp_val",
                "end",
                "sub __l_pop",
                "  arr_get __lp_hdr __lp_len",
                "  if __lp_len > 0",
                "    set __lp_len __lp_len - 1",
                "    set __lp_i __lp_hdr + 2",
                "    arr_get __lp_i __lp_ptr",
                "    set __lp_pos __lp_ptr + __lp_len",
                "    arr_get __lp_pos __ret",
                "    arr_set __lp_hdr __lp_len",
                "  else",
                "    set __ret 0",
                "  end",
                "end",
            ]
        )

    def _emit_vfs_list_helper(self) -> None:
        self.used_vars.update(("__lp_path", "__lp_cap", "__lp_hdr", "__lp_base", "__lp_n", "__lp_k", "__lp_tmp", "__ret"))
        self.lines.extend(
            [
                "sub __vfs_list",
                "  arr_len __lp_base",
                "  vfs_list __lp_path",
                "  set __lp_n res",
                "  set __lp_cap __lp_n",
                "  if __lp_cap < 4",
                "    set __lp_cap 4",
                "  end",
                "  set __lp_hdr __lp_base + 1",
                "  set __lp_i __lp_base + 3",
                "  set __lp_i __lp_i + __lp_cap",
                "  arr_resize __lp_i",
                "  arr_set __lp_hdr __lp_n",
                "  set __lp_i __lp_hdr + 1",
                "  arr_set __lp_i __lp_cap",
                "  set __lp_i __lp_hdr + 2",
                "  set __lp_ptr __lp_hdr + 3",
                "  arr_set __lp_i __lp_ptr",
                "  set __lp_k 0",
                "  while __lp_k < __lp_n",
                "    set __lp_src __lp_k + 1",
                "    arr_get __lp_src __lp_tmp",
                "    set __lp_dst __lp_ptr + __lp_k",
                "    arr_set __lp_dst __lp_tmp",
                "    set __lp_k __lp_k + 1",
                "  end",
                "  set __ret __lp_hdr",
                "end",
            ]
        )

    def _emit_pow_helper(self) -> None:
        self.used_vars.update(("__pw_b", "__pw_e", "__pw_r", "__pw_i", "__ret"))
        self.lines.extend(
            [
                "sub __pow",
                "  set __pw_r 1",
                "  set __pw_i 0",
                "  while __pw_i < __pw_e",
                "    set __pw_r __pw_r * __pw_b",
                "    set __pw_i __pw_i + 1",
                "  end",
                "  set __ret __pw_r",
                "end",
            ]
        )

    def _emit_app_cfg_helpers(self) -> None:
        self.used_vars.update(
            (
                "__cg_app",
                "__cg_key",
                "__cg_val",
                "__cg_def",
                "__cg_path",
                "__cg_raw",
                "__cg_len",
                "__cg_pos",
                "__cg_nl",
                "__cg_llen",
                "__cg_ln",
                "__cg_eq",
                "__cg_klen",
                "__cg_lhs",
                "__cg_vpos",
                "__cg_vlen",
                "__cg_out",
                "__cg_found",
                "__ret",
                "err",
            )
        )
        self.lines.extend(
            [
                "sub __cfg_get",
                '  set __cg_path "/home/user/.config/" .. __cg_app',
                '  set __cg_path __cg_path .. ".cfg"',
                '  set __cg_raw ""',
                "  vfs_read __cg_path __cg_raw",
                "  if err != 0",
                "    set __ret __cg_def",
                "    ret",
                "  end",
                "  str_len __cg_raw __cg_len",
                "  str_len __cg_key __cg_klen",
                "  set __cg_pos 0",
                "  while __cg_pos < __cg_len",
                '    str_find __cg_raw "\\n" __cg_pos __cg_nl',
                "    if __cg_nl < 0",
                "      set __cg_nl __cg_len",
                "    end",
                "    set __cg_llen __cg_nl - __cg_pos",
                "    str_sub __cg_raw __cg_pos __cg_llen __cg_ln",
                '    str_find __cg_ln "=" 0 __cg_eq',
                "    if __cg_eq == __cg_klen",
                "      str_sub __cg_ln 0 __cg_eq __cg_lhs",
                "      if __cg_lhs == __cg_key",
                "        set __cg_vpos __cg_eq + 1",
                "        set __cg_vlen __cg_llen - __cg_vpos",
                "        str_sub __cg_ln __cg_vpos __cg_vlen __ret",
                "        ret",
                "      end",
                "    end",
                "    set __cg_pos __cg_nl + 1",
                "  end",
                "  set __ret __cg_def",
                "  ret",
                "end",
                "sub __cfg_set",
                '  vfs_mkdir "/home/user/.config"',
                '  set __cg_path "/home/user/.config/" .. __cg_app',
                '  set __cg_path __cg_path .. ".cfg"',
                '  set __cg_raw ""',
                "  vfs_read __cg_path __cg_raw",
                "  if err != 0",
                '    set __cg_raw ""',
                "  end",
                '  set __cg_out ""',
                "  set __cg_found 0",
                "  str_len __cg_raw __cg_len",
                "  set __cg_pos 0",
                "  while __cg_pos < __cg_len",
                '    str_find __cg_raw "\\n" __cg_pos __cg_nl',
                "    if __cg_nl < 0",
                "      set __cg_nl __cg_len",
                "    end",
                "    set __cg_llen __cg_nl - __cg_pos",
                "    str_sub __cg_raw __cg_pos __cg_llen __cg_ln",
                "    if __cg_llen > 0",
                '      str_find __cg_ln "=" 0 __cg_eq',
                '      set __cg_lhs ""',
                "      if __cg_eq > 0",
                "        str_sub __cg_ln 0 __cg_eq __cg_lhs",
                "      end",
                "      if __cg_lhs == __cg_key",
                '        set __cg_ln __cg_key .. "="',
                "        set __cg_ln __cg_ln .. __cg_val",
                "        set __cg_found 1",
                "      end",
                '      if __cg_out == ""',
                "        set __cg_out __cg_ln",
                "      else",
                '        set __cg_out __cg_out .. "\\n"',
                "        set __cg_out __cg_out .. __cg_ln",
                "      end",
                "    end",
                "    set __cg_pos __cg_nl + 1",
                "  end",
                "  if __cg_found == 0",
                '    set __cg_ln __cg_key .. "="',
                "    set __cg_ln __cg_ln .. __cg_val",
                '    if __cg_out == ""',
                "      set __cg_out __cg_ln",
                "    else",
                '      set __cg_out __cg_out .. "\\n"',
                "      set __cg_out __cg_out .. __cg_ln",
                "    end",
                "  end",
                "  vfs_write __cg_path __cg_out 0",
                "end",
                "sub __cfg_del",
                '  set __cg_path "/home/user/.config/" .. __cg_app',
                '  set __cg_path __cg_path .. ".cfg"',
                '  set __cg_raw ""',
                "  vfs_read __cg_path __cg_raw",
                "  if err != 0",
                "    ret",
                "  end",
                '  set __cg_out ""',
                "  str_len __cg_raw __cg_len",
                "  set __cg_pos 0",
                "  while __cg_pos < __cg_len",
                '    str_find __cg_raw "\\n" __cg_pos __cg_nl',
                "    if __cg_nl < 0",
                "      set __cg_nl __cg_len",
                "    end",
                "    set __cg_llen __cg_nl - __cg_pos",
                "    str_sub __cg_raw __cg_pos __cg_llen __cg_ln",
                "    if __cg_llen > 0",
                '      str_find __cg_ln "=" 0 __cg_eq',
                '      set __cg_lhs ""',
                "      if __cg_eq > 0",
                "        str_sub __cg_ln 0 __cg_eq __cg_lhs",
                "      end",
                "      if __cg_lhs != __cg_key",
                '        if __cg_out == ""',
                "          set __cg_out __cg_ln",
                "        else",
                '          set __cg_out __cg_out .. "\\n"',
                "          set __cg_out __cg_out .. __cg_ln",
                "        end",
                "      end",
                "    end",
                "    set __cg_pos __cg_nl + 1",
                "  end",
                "  vfs_write __cg_path __cg_out 0",
                "end",
            ]
        )


def compile_source(source: str, filename: str = "<input>", minify: bool = True) -> tuple[str, CompileStats]:
    compiler = PenPyCompiler(source, filename=filename, minify=minify)
    return compiler.compile()


def compile_file(path: str, minify: bool = True) -> tuple[str, CompileStats]:
    with open(path, "r", encoding="utf-8") as fh:
        src = fh.read()
    return compile_source(src, filename=path, minify=minify)


def to_oneliner(ps_text: str) -> str:
    """Convert PenScript source to a single ';' line compatible with PenOS 'import'."""
    parts: list[str] = []
    for raw in ps_text.splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        out_chars: list[str] = []
        in_q = False
        i = 0
        while i < len(s):
            ch = s[i]
            if in_q:
                if ch == "\\" and i + 1 < len(s):
                    out_chars.append(ch)
                    out_chars.append(s[i + 1])
                    i += 2
                    continue
                if ch == '"':
                    in_q = False
                out_chars.append(ch)
            else:
                if ch == '"':
                    in_q = True
                out_chars.append(ch)
            i += 1
        parts.append("".join(out_chars))
    return ";".join(parts)


def parse_pkg_metadata(source: str, filename: str = "") -> dict[str, str]:
    """Parse '# @pkg key=value ...' metadata from the top of a PenPy file, with defaults."""
    base = os.path.basename(filename) if filename and filename != "<input>" else ""
    stem = os.path.splitext(base)[0] if base else "app"
    if not stem:
        stem = "app"
    meta: dict[str, str] = {
        "name": stem.capitalize(),
        "icon": "code",
        "bin": f"/bin/{stem}.ps",
        "data": "",
        "assoc": "",
    }
    for raw_line in source.splitlines()[:30]:
        s = raw_line.strip()
        if not s.startswith("#"):
            continue
        body = s[1:].strip()
        if not body.startswith("@pkg"):
            continue
        rest = body[4:].strip()
        if not rest:
            continue
        try:
            tokens = shlex.split(rest)
        except ValueError:
            tokens = rest.split()
        for tok in tokens:
            if "=" not in tok:
                continue
            k, v = tok.split("=", 1)
            k = k.strip().lower()
            if k in meta:
                meta[k] = v.strip()
    return meta


def _sanitize_pkg_val(val: str) -> str:
    return val.replace("|", "").replace("\r", "").replace("\n", "").strip()


def to_package(
    ps_text: str,
    *,
    name: str = "App",
    icon: str = "code",
    bin_path: str = "/bin/app.ps",
    data_dir: str = "",
    assoc: str = "",
) -> str:
    """Wrap PenScript source in a self-extracting PENOS_PKG1 one-liner."""
    s_name = _sanitize_pkg_val(name) or "App"
    s_icon = _sanitize_pkg_val(icon) or "code"
    s_bin = _sanitize_pkg_val(bin_path) or "/bin/app.ps"
    s_data = _sanitize_pkg_val(data_dir)
    s_assoc = _sanitize_pkg_val(assoc)
    payload = to_oneliner(ps_text)
    return (
        f"PENOS_PKG1|name={s_name}|icon={s_icon}|bin={s_bin}"
        f"|data={s_data}|assoc={s_assoc}|{payload}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile PenPy (.py) to PenScript (.ps)")
    parser.add_argument("input", help="Input .py file")
    parser.add_argument("-o", "--output", help="Output .ps file path")
    parser.add_argument(
        "--oneliner",
        action="store_true",
        help="Output compressed single-line PENOS_PKG1 package for PenOS",
    )
    parser.add_argument("--pkg-name", help="Override PENOS_PKG1 app display name")
    parser.add_argument("--pkg-icon", help="Override PENOS_PKG1 icon name")
    parser.add_argument("--pkg-bin", help="Override PENOS_PKG1 target /bin/*.ps path")
    parser.add_argument("--pkg-data", help="Override PENOS_PKG1 data directory path")
    parser.add_argument("--pkg-assoc", help="Override PENOS_PKG1 file extension associations")
    parser.add_argument(
        "--no-minify",
        action="store_true",
        help="Disable output minification (keep readable variable/sub names and indentation)",
    )
    parser.add_argument("--quiet", action="store_true", help="Suppress stats output")
    args = parser.parse_args(argv)

    try:
        with open(args.input, "r", encoding="utf-8") as fh:
            src_text = fh.read()
        ps_text, stats = compile_source(src_text, filename=args.input, minify=not args.no_minify)
        if args.oneliner:
            meta = parse_pkg_metadata(src_text, filename=args.input)
            if args.pkg_name is not None:
                meta["name"] = args.pkg_name
            if args.pkg_icon is not None:
                meta["icon"] = args.pkg_icon
            if args.pkg_bin is not None:
                meta["bin"] = args.pkg_bin
            if args.pkg_data is not None:
                meta["data"] = args.pkg_data
            if args.pkg_assoc is not None:
                meta["assoc"] = args.pkg_assoc
            out_text = to_package(
                ps_text,
                name=meta["name"],
                icon=meta["icon"],
                bin_path=meta["bin"],
                data_dir=meta["data"],
                assoc=meta["assoc"],
            )
        else:
            out_text = ps_text
    except CompileError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.output:
        os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
        with open(args.output, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(out_text)
    else:
        sys.stdout.write(out_text)
        if args.oneliner:
            sys.stdout.write("\n")

    if not args.quiet:
        mode = "GUI" if stats.is_gui else "CLI"
        print(
            f"[py2ps] {args.input} ({mode}): {stats.lines} lines, "
            f"{stats.instructions}/{CODE_STRIDE_LIMIT} instrs, "
            f"{stats.variables}/{VAR_STRIDE_LIMIT} vars, "
            f"{stats.classes} classes",
            file=sys.stderr,
        )
        for w in stats.warnings:
            print(f"[py2ps] {w}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

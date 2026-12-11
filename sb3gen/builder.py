"""Fluent Python AST & block builder for Scratch 3.0 targets."""
from __future__ import annotations

import json
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Iterator

from .project import Project, Target


def _is_bool_opcode(opcode: str) -> bool:
    return opcode in {
        "operator_lt",
        "operator_gt",
        "operator_equals",
        "operator_and",
        "operator_or",
        "operator_not",
        "operator_contains",
        "sensing_keypressed",
        "sensing_mousedown",
    }


def _fmt_num(val: int | float) -> str:
    if isinstance(val, int) and not isinstance(val, bool):
        return str(val)
    s = f"{float(val):.10g}" if abs(val) >= 1e-6 or val == 0 else str(val)
    if "." in s and "e" not in s and "E" not in s:
        s = s.rstrip("0").rstrip(".")
        if s in ("", "-"):
            s = "0"
    return s


class Expr:
    """Base expression node convertible into Scratch reporter/boolean blocks."""

    def __add__(self, other: Any) -> Expr:
        return BinOp("operator_add", "NUM1", "NUM2", self, other)

    def __radd__(self, other: Any) -> Expr:
        return BinOp("operator_add", "NUM1", "NUM2", other, self)

    def __sub__(self, other: Any) -> Expr:
        return BinOp("operator_subtract", "NUM1", "NUM2", self, other)

    def __rsub__(self, other: Any) -> Expr:
        return BinOp("operator_subtract", "NUM1", "NUM2", other, self)

    def __mul__(self, other: Any) -> Expr:
        return BinOp("operator_multiply", "NUM1", "NUM2", self, other)

    def __rmul__(self, other: Any) -> Expr:
        return BinOp("operator_multiply", "NUM1", "NUM2", other, self)

    def __truediv__(self, other: Any) -> Expr:
        return BinOp("operator_divide", "NUM1", "NUM2", self, other)

    def __rtruediv__(self, other: Any) -> Expr:
        return BinOp("operator_divide", "NUM1", "NUM2", other, self)

    def __mod__(self, other: Any) -> Expr:
        return BinOp("operator_mod", "NUM1", "NUM2", self, other)

    def __rmod__(self, other: Any) -> Expr:
        return BinOp("operator_mod", "NUM1", "NUM2", other, self)

    def __neg__(self) -> Expr:
        return BinOp("operator_subtract", "NUM1", "NUM2", 0, self)

    def __lt__(self, other: Any) -> Expr:
        return BinOp("operator_lt", "OPERAND1", "OPERAND2", self, other, boolean=True)

    def __gt__(self, other: Any) -> Expr:
        return BinOp("operator_gt", "OPERAND1", "OPERAND2", self, other, boolean=True)

    def __le__(self, other: Any) -> Expr:
        return not_(self > other)

    def __ge__(self, other: Any) -> Expr:
        return not_(self < other)

    def eq(self, other: Any) -> Expr:
        return BinOp("operator_equals", "OPERAND1", "OPERAND2", self, other, boolean=True)

    def ne(self, other: Any) -> Expr:
        return not_(self.eq(other))

    def and_(self, other: Any) -> Expr:
        return and_(self, other)

    def or_(self, other: Any) -> Expr:
        return or_(self, other)


@dataclass
class VarRef(Expr):
    name: str
    vid: str


@dataclass
class ListRef:
    name: str
    lid: str

    def __getitem__(self, idx: Any) -> Expr:
        return ListItemExpr(self, idx)

    def length(self) -> Expr:
        return ListLenExpr(self)

    def item_num(self, item: Any) -> Expr:
        return ListItemNumExpr(self, item)


@dataclass
class ArgRef(Expr):
    name: str


@dataclass
class BinOp(Expr):
    opcode: str
    key1: str
    key2: str
    left: Any
    right: Any
    boolean: bool = False


@dataclass
class UnaryOp(Expr):
    opcode: str
    key: str
    arg: Any
    fields: dict[str, list[Any]] | None = None
    boolean: bool = False


@dataclass
class MathOpExpr(Expr):
    op: str
    num: Any


@dataclass
class LetterOfExpr(Expr):
    idx: Any
    string: Any


@dataclass
class ListItemExpr(Expr):
    lst: ListRef
    idx: Any


@dataclass
class ListItemNumExpr(Expr):
    lst: ListRef
    item: Any


@dataclass
class ListLenExpr(Expr):
    lst: ListRef


@dataclass
class KeyPressedExpr(Expr):
    key: Any


STANDARD_KEY_OPTIONS: frozenset[str] = frozenset(
    {"space", "up arrow", "down arrow", "right arrow", "left arrow", "any"}
    | set("abcdefghijklmnopqrstuvwxyz0123456789")
)


@dataclass
class ReporterExpr(Expr):
    opcode: str
    fields: dict[str, list[Any]] | None = None


def mathop(op: str, x: Any) -> Expr:
    return MathOpExpr(op, x)


def sin(x: Any) -> Expr:
    return MathOpExpr("sin", x)


def cos(x: Any) -> Expr:
    return MathOpExpr("cos", x)


def tan(x: Any) -> Expr:
    return MathOpExpr("tan", x)


def asin(x: Any) -> Expr:
    return MathOpExpr("asin", x)


def acos(x: Any) -> Expr:
    return MathOpExpr("acos", x)


def atan(x: Any) -> Expr:
    return MathOpExpr("atan", x)


def sqrt(x: Any) -> Expr:
    return MathOpExpr("sqrt", x)


def floor(x: Any) -> Expr:
    return MathOpExpr("floor", x)


def ceil(x: Any) -> Expr:
    return MathOpExpr("ceiling", x)


def abs_(x: Any) -> Expr:
    return MathOpExpr("abs", x)


def round_(x: Any) -> Expr:
    return UnaryOp("operator_round", "NUM", x)


def join(a: Any, b: Any) -> Expr:
    return BinOp("operator_join", "STRING1", "STRING2", a, b)


def letter_of(idx: Any, string: Any) -> Expr:
    return LetterOfExpr(idx, string)


def str_length(string: Any) -> Expr:
    return UnaryOp("operator_length", "STRING", string)


def contains(s1: Any, s2: Any) -> Expr:
    return BinOp("operator_contains", "STRING1", "STRING2", s1, s2, boolean=True)


def item_num_of(lst: ListRef, item: Any) -> Expr:
    return ListItemNumExpr(lst, item)


def not_(x: Any) -> Expr:
    return UnaryOp("operator_not", "OPERAND", x, boolean=True)


def and_(a: Any, b: Any) -> Expr:
    return BinOp("operator_and", "OPERAND1", "OPERAND2", a, b, boolean=True)


def or_(a: Any, b: Any) -> Expr:
    return BinOp("operator_or", "OPERAND1", "OPERAND2", a, b, boolean=True)


def key_pressed(key: Any) -> Expr:
    return KeyPressedExpr(key)


def timer() -> Expr:
    return ReporterExpr("sensing_timer")


def answer() -> Expr:
    return ReporterExpr("sensing_answer")


def random_num(a: Any, b: Any) -> Expr:
    return BinOp("operator_random", "FROM", "TO", a, b)


def days_since_2000() -> Expr:
    return ReporterExpr("sensing_dayssince2000")


def mouse_x() -> Expr:
    return ReporterExpr("sensing_mousex")


def mouse_y() -> Expr:
    return ReporterExpr("sensing_mousey")


def mouse_down() -> Expr:
    return ReporterExpr("sensing_mousedown")


def x_pos() -> Expr:
    return ReporterExpr("motion_xposition")


def y_pos() -> Expr:
    return ReporterExpr("motion_yposition")


def costume_number() -> Expr:
    return ReporterExpr("looks_costumenumbername", fields={"NUMBER_NAME": ["number", None]})


def costume_name() -> Expr:
    return ReporterExpr("looks_costumenumbername", fields={"NUMBER_NAME": ["name", None]})


@dataclass
class ProcHandle:
    name: str
    proccode: str
    arg_names: list[str]
    arg_ids: list[str]
    warp: bool


class _Chain:
    """Internal linear block chain builder (for top-level stacks or substacks)."""

    def __init__(self, target: Target, parent_id: str | None = None) -> None:
        self.target = target
        self.head_id: str | None = None
        self.tail_id: str | None = None
        self._root_parent_id = parent_id

    def append(self, block_id: str) -> str:
        blk = self.target.blocks[block_id]
        if self.head_id is None:
            self.head_id = block_id
            blk["parent"] = self._root_parent_id
        else:
            prev = self.target.blocks[self.tail_id]  # type: ignore[index]
            prev["next"] = block_id
            blk["parent"] = self.tail_id
        self.tail_id = block_id
        return block_id


class BlockBuilder:
    """High-level imperative Scratch 3.0 script & custom-block compiler."""

    def __init__(self, target: Target, project: Project) -> None:
        self.target = target
        self.project = project
        self._stack: list[_Chain] = []
        self._hat_y = 40
        self._proc_col = 0
        self._proc_y = 40
        self._columns: list[str] = ["main"]
        self._col_scripts: dict[str, list[str]] = {"main": []}
        self._col_notes: dict[str, list[str]] = {"main": []}
        self._cur_col: str = "main"

    def set_column(
        self,
        col_id: str,
        header_note: str | None = None,
        note_width: int = 440,
    ) -> None:
        """Select or create a workspace column and optionally attach a header sticky note."""
        if col_id not in self._col_scripts:
            self._columns.append(col_id)
            self._col_scripts[col_id] = []
            self._col_notes[col_id] = []
        self._cur_col = col_id
        if header_note is not None:
            cid = self.target.add_comment(header_note, block_id=None, width=note_width)
            self._col_notes[col_id].append(cid)

    def comment_block(self, bid: str, text: str, width: int = 340) -> str:
        """Attach a Scratch comment bubble to an existing block ID."""
        return self.target.add_comment(text, block_id=bid, width=width)

    def _register_top_script(self, bid: str) -> None:
        self._col_scripts[self._cur_col].append(bid)

    def _cur(self) -> _Chain:
        if not self._stack:
            raise RuntimeError("No active script chain (start with a hat or proc).")
        return self._stack[-1]

    def _add_block(
        self,
        opcode: str,
        inputs: dict[str, Any] | None = None,
        fields: dict[str, Any] | None = None,
        shadow: bool = False,
        top_level: bool = False,
        mutation: dict[str, Any] | None = None,
        x: int | None = None,
        y: int | None = None,
    ) -> str:
        bid = self.target.next_id()
        blk: dict[str, Any] = {
            "opcode": opcode,
            "next": None,
            "parent": None,
            "inputs": inputs if inputs is not None else {},
            "fields": fields if fields is not None else {},
            "shadow": shadow,
            "topLevel": top_level,
        }
        if mutation is not None:
            blk["mutation"] = mutation
        if top_level:
            blk["x"] = 40 if x is None else x
            blk["y"] = self._hat_y if y is None else y
            self._hat_y += 280
        self.target.blocks[bid] = blk
        return bid

    def _emit_expr(self, val: Any, parent_id: str) -> str:
        if isinstance(val, ArgRef):
            bid = self._add_block(
                "argument_reporter_string_number",
                fields={"VALUE": [val.name, None]},
            )
            self.target.blocks[bid]["parent"] = parent_id
            return bid

        if isinstance(val, ReporterExpr):
            bid = self._add_block(val.opcode, fields=val.fields or {})
            self.target.blocks[bid]["parent"] = parent_id
            return bid

        if isinstance(val, ListLenExpr):
            bid = self._add_block(
                "data_lengthoflist",
                fields={"LIST": [val.lst.name, val.lst.lid]},
            )
            self.target.blocks[bid]["parent"] = parent_id
            return bid

        if isinstance(val, ListItemExpr):
            bid = self._add_block("data_itemoflist", fields={"LIST": [val.lst.name, val.lst.lid]})
            self.target.blocks[bid]["parent"] = parent_id
            self.target.blocks[bid]["inputs"]["INDEX"] = self._encode_num(val.idx, bid, default="1")
            return bid

        if isinstance(val, ListItemNumExpr):
            bid = self._add_block(
                "data_itemnumoflist", fields={"LIST": [val.lst.name, val.lst.lid]}
            )
            self.target.blocks[bid]["parent"] = parent_id
            self.target.blocks[bid]["inputs"]["ITEM"] = self._encode_str(val.item, bid)
            return bid

        if isinstance(val, LetterOfExpr):
            bid = self._add_block("operator_letter_of")
            self.target.blocks[bid]["parent"] = parent_id
            self.target.blocks[bid]["inputs"]["LETTER"] = self._encode_num(val.idx, bid, default="1")
            self.target.blocks[bid]["inputs"]["STRING"] = self._encode_str(val.string, bid)
            return bid

        if isinstance(val, KeyPressedExpr):
            bid = self._add_block("sensing_keypressed")
            self.target.blocks[bid]["parent"] = parent_id
            if isinstance(val.key, str) and val.key in STANDARD_KEY_OPTIONS:
                opt_id = self._add_block(
                    "sensing_keyoptions",
                    fields={"KEY_OPTION": [val.key, None]},
                    shadow=True,
                )
                self.target.blocks[opt_id]["parent"] = bid
                self.target.blocks[bid]["inputs"]["KEY_OPTION"] = [1, opt_id]
            else:
                opt_id = self._add_block(
                    "sensing_keyoptions",
                    fields={"KEY_OPTION": ["space", None]},
                    shadow=True,
                )
                self.target.blocks[opt_id]["parent"] = bid
                if isinstance(val.key, VarRef):
                    self.target.blocks[bid]["inputs"]["KEY_OPTION"] = [
                        3,
                        [12, val.key.name, val.key.vid],
                        opt_id,
                    ]
                elif isinstance(val.key, Expr):
                    eid = self._emit_expr(val.key, bid)
                    self.target.blocks[bid]["inputs"]["KEY_OPTION"] = [3, eid, opt_id]
                else:
                    eid = self._emit_expr(join(str(val.key), ""), bid)
                    self.target.blocks[bid]["inputs"]["KEY_OPTION"] = [3, eid, opt_id]
            return bid

        if isinstance(val, MathOpExpr):
            bid = self._add_block("operator_mathop", fields={"OPERATOR": [val.op, None]})
            self.target.blocks[bid]["parent"] = parent_id
            self.target.blocks[bid]["inputs"]["NUM"] = self._encode_num(val.num, bid)
            return bid

        if isinstance(val, UnaryOp):
            bid = self._add_block(val.opcode, fields=val.fields or {})
            self.target.blocks[bid]["parent"] = parent_id
            if val.opcode == "operator_not":
                self.target.blocks[bid]["inputs"][val.key] = self._encode_bool(val.arg, bid)
            elif val.opcode == "operator_length":
                self.target.blocks[bid]["inputs"][val.key] = self._encode_str(val.arg, bid)
            else:
                self.target.blocks[bid]["inputs"][val.key] = self._encode_num(val.arg, bid)
            return bid

        if isinstance(val, BinOp):
            bid = self._add_block(val.opcode)
            self.target.blocks[bid]["parent"] = parent_id
            if val.opcode in ("operator_and", "operator_or"):
                self.target.blocks[bid]["inputs"][val.key1] = self._encode_bool(val.left, bid)
                self.target.blocks[bid]["inputs"][val.key2] = self._encode_bool(val.right, bid)
            elif val.opcode in (
                "operator_lt",
                "operator_gt",
                "operator_equals",
                "operator_join",
                "operator_contains",
            ):
                self.target.blocks[bid]["inputs"][val.key1] = self._encode_str(val.left, bid)
                self.target.blocks[bid]["inputs"][val.key2] = self._encode_str(val.right, bid)
            else:
                self.target.blocks[bid]["inputs"][val.key1] = self._encode_num(val.left, bid)
                self.target.blocks[bid]["inputs"][val.key2] = self._encode_num(val.right, bid)
            return bid

        raise TypeError(f"Unsupported expression node: {type(val)!r}")

    def _encode_num(self, val: Any, parent_id: str, default: str = "0") -> list[Any]:
        if isinstance(val, VarRef):
            return [3, [12, val.name, val.vid], [4, default]]
        if isinstance(val, Expr):
            eid = self._emit_expr(val, parent_id)
            return [3, eid, [4, default]]
        if isinstance(val, bool):
            return [1, [4, "1" if val else "0"]]
        if isinstance(val, (int, float)):
            return [1, [4, _fmt_num(val)]]
        return [1, [10, str(val)]]

    def _encode_str(self, val: Any, parent_id: str, default: str = "") -> list[Any]:
        if isinstance(val, VarRef):
            return [3, [12, val.name, val.vid], [10, default]]
        if isinstance(val, Expr):
            eid = self._emit_expr(val, parent_id)
            return [3, eid, [10, default]]
        if isinstance(val, bool):
            return [1, [10, "1" if val else "0"]]
        if isinstance(val, (int, float)):
            return [1, [10, _fmt_num(val)]]
        return [1, [10, str(val)]]

    def _encode_color(self, val: Any, parent_id: str) -> list[Any]:
        if isinstance(val, str) and val.startswith("#"):
            return [1, [9, val]]
        if isinstance(val, int) and not isinstance(val, bool):
            return [1, [9, f"#{val & 0xFFFFFF:06x}"]]
        if isinstance(val, VarRef):
            return [3, [12, val.name, val.vid], [9, "#000000"]]
        if isinstance(val, Expr):
            eid = self._emit_expr(val, parent_id)
            return [3, eid, [9, "#000000"]]
        return [1, [9, str(val)]]

    def _encode_bool(self, val: Any, parent_id: str) -> list[Any] | None:
        if isinstance(val, Expr):
            eid = self._emit_expr(val, parent_id)
            return [2, eid]
        raise TypeError(f"Expected boolean Expr, got {val!r}")

    # --- Hat / Procedure Context Managers ---

    @contextmanager
    def when_flag_clicked(
        self, comment: str | None = None, comment_width: int = 340
    ) -> Iterator[None]:
        hat_id = self._add_block("event_whenflagclicked", top_level=True)
        self._register_top_script(hat_id)
        if comment is not None:
            self.comment_block(hat_id, comment, width=comment_width)
        chain = _Chain(self.target, parent_id=hat_id)
        self._stack.append(chain)
        try:
            yield
        finally:
            self._stack.pop()
            if chain.head_id is not None:
                self.target.blocks[hat_id]["next"] = chain.head_id

    @contextmanager
    def when_key_pressed(
        self, key_option: str, comment: str | None = None, comment_width: int = 340
    ) -> Iterator[None]:
        hat_id = self._add_block(
            "event_whenkeypressed",
            fields={"KEY_OPTION": [key_option, None]},
            top_level=True,
        )
        self._register_top_script(hat_id)
        if comment is not None:
            self.comment_block(hat_id, comment, width=comment_width)
        chain = _Chain(self.target, parent_id=hat_id)
        self._stack.append(chain)
        try:
            yield
        finally:
            self._stack.pop()
            if chain.head_id is not None:
                self.target.blocks[hat_id]["next"] = chain.head_id

    @contextmanager
    def when_broadcast_received(
        self, msg_name: str, comment: str | None = None, comment_width: int = 340
    ) -> Iterator[None]:
        bid = self.project.stage.ensure_broadcast(msg_name)
        hat_id = self._add_block(
            "event_whenbroadcastreceived",
            fields={"BROADCAST_OPTION": [msg_name, bid]},
            top_level=True,
        )
        self._register_top_script(hat_id)
        if comment is not None:
            self.comment_block(hat_id, comment, width=comment_width)
        chain = _Chain(self.target, parent_id=hat_id)
        self._stack.append(chain)
        try:
            yield
        finally:
            self._stack.pop()
            if chain.head_id is not None:
                self.target.blocks[hat_id]["next"] = chain.head_id

    @contextmanager
    def when_key_pressed(
        self, key_option: str, comment: str | None = None, comment_width: int = 340
    ) -> Iterator[None]:
        hat_id = self._add_block(
            "event_whenkeypressed",
            fields={"KEY_OPTION": [key_option, None]},
            top_level=True,
        )
        self._register_top_script(hat_id)
        if comment is not None:
            self.comment_block(hat_id, comment, width=comment_width)
        chain = _Chain(self.target, parent_id=hat_id)
        self._stack.append(chain)
        try:
            yield
        finally:
            self._stack.pop()
            if chain.head_id is not None:
                self.target.blocks[hat_id]["next"] = chain.head_id

    @contextmanager
    def def_proc(
        self,
        name: str,
        arg_names: list[str] | None = None,
        warp: bool = True,
        proccode: str | None = None,
        comment: str | None = None,
        comment_width: int = 340,
    ) -> Iterator[tuple[ProcHandle, list[ArgRef]]]:
        arg_names = list(arg_names or [])
        arg_ids = [f"arg_{i}" for i in range(len(arg_names))]
        if proccode is None:
            proccode = name if not arg_names else f"{name} " + " ".join(["%s"] * len(arg_names))
        elif proccode.count("%s") != len(arg_names):
            raise ValueError(
                f"Proc {name!r} proccode {proccode!r} has {proccode.count('%s')} placeholders for {len(arg_names)} args"
            )

        px = 580 + (self._proc_col % 3) * 820
        py = self._proc_y
        self._proc_col += 1
        if self._proc_col % 3 == 0:
            self._proc_y += 900

        def_id = self._add_block("procedures_definition", top_level=True, x=px, y=py)
        self._register_top_script(def_id)
        if comment is not None:
            self.comment_block(def_id, comment, width=comment_width)
        proto_inputs: dict[str, Any] = {}
        proto_id = self._add_block(
            "procedures_prototype",
            inputs=proto_inputs,
            shadow=True,
            mutation={
                "tagName": "mutation",
                "proccode": proccode,
                "argumentids": json.dumps(arg_ids),
                "argumentnames": json.dumps(arg_names),
                "argumentdefaults": json.dumps([""] * len(arg_names)),
                "warp": "true" if warp else "false",
                "children": [],
            },
        )
        self.target.blocks[proto_id]["parent"] = def_id
        self.target.blocks[def_id]["inputs"]["custom_block"] = [1, proto_id]

        for aid, aname in zip(arg_ids, arg_names):
            shadow_rep = self._add_block(
                "argument_reporter_string_number",
                fields={"VALUE": [aname, None]},
                shadow=True,
            )
            self.target.blocks[shadow_rep]["parent"] = proto_id
            self.target.blocks[proto_id]["inputs"][aid] = [1, shadow_rep]

        handle = ProcHandle(
            name=name,
            proccode=proccode,
            arg_names=arg_names,
            arg_ids=arg_ids,
            warp=warp,
        )
        self.target._procs[name] = handle
        args = [ArgRef(n) for n in arg_names]

        chain = _Chain(self.target, parent_id=def_id)
        self._stack.append(chain)
        try:
            yield handle, args
        finally:
            self._stack.pop()
            if chain.head_id is not None:
                self.target.blocks[def_id]["next"] = chain.head_id

    def call(self, proc: ProcHandle, *args: Any) -> str:
        if len(args) != len(proc.arg_ids):
            raise ValueError(
                f"Proc {proc.name} expects {len(proc.arg_ids)} args, got {len(args)}"
            )
        bid = self._add_block(
            "procedures_call",
            mutation={
                "tagName": "mutation",
                "proccode": proc.proccode,
                "argumentids": json.dumps(proc.arg_ids),
                "warp": "true" if proc.warp else "false",
                "children": [],
            },
        )
        for aid, val in zip(proc.arg_ids, args):
            self.target.blocks[bid]["inputs"][aid] = self._encode_str(val, bid)
        return self._cur().append(bid)

    # --- Control Flow Context Managers ---

    @contextmanager
    def if_(
        self, cond: Expr, comment: str | None = None, comment_width: int = 340
    ) -> Iterator[None]:
        bid = self._add_block("control_if")
        self._cur().append(bid)
        if comment is not None:
            self.comment_block(bid, comment, width=comment_width)
        self.target.blocks[bid]["inputs"]["CONDITION"] = self._encode_bool(cond, bid)
        sub = _Chain(self.target, parent_id=bid)
        self._stack.append(sub)
        try:
            yield
        finally:
            self._stack.pop()
            if sub.head_id is not None:
                self.target.blocks[bid]["inputs"]["SUBSTACK"] = [2, sub.head_id]

    @contextmanager
    def if_else(
        self, cond: Expr, comment: str | None = None, comment_width: int = 340
    ) -> Iterator[tuple[Any, Any]]:
        bid = self._add_block("control_if_else")
        self._cur().append(bid)
        if comment is not None:
            self.comment_block(bid, comment, width=comment_width)
        self.target.blocks[bid]["inputs"]["CONDITION"] = self._encode_bool(cond, bid)
        sub1 = _Chain(self.target, parent_id=bid)
        sub2 = _Chain(self.target, parent_id=bid)

        @contextmanager
        def _branch(ch: _Chain) -> Iterator[None]:
            self._stack.append(ch)
            try:
                yield
            finally:
                self._stack.pop()

        try:
            yield _branch(sub1), _branch(sub2)
        finally:
            if sub1.head_id is not None:
                self.target.blocks[bid]["inputs"]["SUBSTACK"] = [2, sub1.head_id]
            if sub2.head_id is not None:
                self.target.blocks[bid]["inputs"]["SUBSTACK2"] = [2, sub2.head_id]

    @contextmanager
    def repeat(
        self, times: Any, comment: str | None = None, comment_width: int = 340
    ) -> Iterator[None]:
        bid = self._add_block("control_repeat")
        self._cur().append(bid)
        if comment is not None:
            self.comment_block(bid, comment, width=comment_width)
        self.target.blocks[bid]["inputs"]["TIMES"] = self._encode_num(times, bid, default="10")
        sub = _Chain(self.target, parent_id=bid)
        self._stack.append(sub)
        try:
            yield
        finally:
            self._stack.pop()
            if sub.head_id is not None:
                self.target.blocks[bid]["inputs"]["SUBSTACK"] = [2, sub.head_id]

    @contextmanager
    def repeat_until(
        self, cond: Expr, comment: str | None = None, comment_width: int = 340
    ) -> Iterator[None]:
        bid = self._add_block("control_repeat_until")
        self._cur().append(bid)
        if comment is not None:
            self.comment_block(bid, comment, width=comment_width)
        self.target.blocks[bid]["inputs"]["CONDITION"] = self._encode_bool(cond, bid)
        sub = _Chain(self.target, parent_id=bid)
        self._stack.append(sub)
        try:
            yield
        finally:
            self._stack.pop()
            if sub.head_id is not None:
                self.target.blocks[bid]["inputs"]["SUBSTACK"] = [2, sub.head_id]

    @contextmanager
    def forever(
        self, comment: str | None = None, comment_width: int = 340
    ) -> Iterator[None]:
        bid = self._add_block("control_forever")
        self._cur().append(bid)
        if comment is not None:
            self.comment_block(bid, comment, width=comment_width)
        sub = _Chain(self.target, parent_id=bid)
        self._stack.append(sub)
        try:
            yield
        finally:
            self._stack.pop()
            if sub.head_id is not None:
                self.target.blocks[bid]["inputs"]["SUBSTACK"] = [2, sub.head_id]

    # --- Statements ---

    def set_var(self, var: VarRef, val: Any) -> str:
        bid = self._add_block(
            "data_setvariableto",
            fields={"VARIABLE": [var.name, var.vid]},
        )
        self.target.blocks[bid]["inputs"]["VALUE"] = self._encode_str(val, bid)
        return self._cur().append(bid)

    def change_var(self, var: VarRef, delta: Any) -> str:
        bid = self._add_block(
            "data_changevariableby",
            fields={"VARIABLE": [var.name, var.vid]},
        )
        self.target.blocks[bid]["inputs"]["VALUE"] = self._encode_num(delta, bid, default="1")
        return self._cur().append(bid)

    def show_variable(self, var: VarRef) -> str:
        bid = self._add_block(
            "data_showvariable",
            fields={"VARIABLE": [var.name, var.vid]},
        )
        return self._cur().append(bid)

    def hide_variable(self, var: VarRef) -> str:
        bid = self._add_block(
            "data_hidevariable",
            fields={"VARIABLE": [var.name, var.vid]},
        )
        return self._cur().append(bid)

    def add_to_list(self, lst: ListRef, item: Any) -> str:
        bid = self._add_block(
            "data_addtolist",
            fields={"LIST": [lst.name, lst.lid]},
        )
        self.target.blocks[bid]["inputs"]["ITEM"] = self._encode_str(item, bid)
        return self._cur().append(bid)

    def replace_item(self, lst: ListRef, idx: Any, item: Any) -> str:
        bid = self._add_block(
            "data_replaceitemoflist",
            fields={"LIST": [lst.name, lst.lid]},
        )
        self.target.blocks[bid]["inputs"]["INDEX"] = self._encode_num(idx, bid, default="1")
        self.target.blocks[bid]["inputs"]["ITEM"] = self._encode_str(item, bid)
        return self._cur().append(bid)

    def delete_all(self, lst: ListRef) -> str:
        bid = self._add_block(
            "data_deletealloflist",
            fields={"LIST": [lst.name, lst.lid]},
        )
        return self._cur().append(bid)

    def delete_item(self, lst: ListRef, idx: Any) -> str:
        bid = self._add_block(
            "data_deleteoflist",
            fields={"LIST": [lst.name, lst.lid]},
        )
        self.target.blocks[bid]["inputs"]["INDEX"] = self._encode_num(idx, bid, default="1")
        return self._cur().append(bid)

    def insert_at(self, lst: ListRef, idx: Any, item: Any) -> str:
        bid = self._add_block(
            "data_insertatlist",
            fields={"LIST": [lst.name, lst.lid]},
        )
        self.target.blocks[bid]["inputs"]["INDEX"] = self._encode_num(idx, bid, default="1")
        self.target.blocks[bid]["inputs"]["ITEM"] = self._encode_str(item, bid)
        return self._cur().append(bid)

    def show_list(self, lst: ListRef) -> str:
        bid = self._add_block(
            "data_showlist",
            fields={"LIST": [lst.name, lst.lid]},
        )
        return self._cur().append(bid)

    def hide_list(self, lst: ListRef) -> str:
        bid = self._add_block(
            "data_hidelist",
            fields={"LIST": [lst.name, lst.lid]},
        )
        return self._cur().append(bid)

    def broadcast(self, msg_name: str) -> str:
        bc_id = self.project.stage.ensure_broadcast(msg_name)
        bid = self._add_block(
            "event_broadcast",
            inputs={"BROADCAST_INPUT": [1, [11, msg_name, bc_id]]},
        )
        return self._cur().append(bid)

    def broadcast_and_wait(self, msg_name: str) -> str:
        bc_id = self.project.stage.ensure_broadcast(msg_name)
        bid = self._add_block(
            "event_broadcastandwait",
            inputs={"BROADCAST_INPUT": [1, [11, msg_name, bc_id]]},
        )
        return self._cur().append(bid)

    def wait(self, secs: Any) -> str:
        bid = self._add_block("control_wait")
        self.target.blocks[bid]["inputs"]["DURATION"] = self._encode_num(secs, bid, default="0")
        return self._cur().append(bid)

    def stop_this_script(self) -> str:
        bid = self._add_block(
            "control_stop",
            fields={"STOP_OPTION": ["this script", None]},
            mutation={"tagName": "mutation", "hasnext": "false", "children": []},
        )
        return self._cur().append(bid)

    def reset_timer(self) -> str:
        return self._cur().append(self._add_block("sensing_resettimer"))

    def ask_and_wait(self, question: Any) -> str:
        bid = self._add_block("sensing_askandwait")
        self.target.blocks[bid]["inputs"]["QUESTION"] = self._encode_str(question, bid)
        return self._cur().append(bid)

    def hide(self) -> str:
        return self._cur().append(self._add_block("looks_hide"))

    def show(self) -> str:
        return self._cur().append(self._add_block("looks_show"))

    def switch_costume(self, val: Any) -> str:
        default_name = (
            self.target.costumes[0].name if self.target.costumes else "costume1"
        )
        bid = self._add_block("looks_switchcostumeto")
        menu_name = val if isinstance(val, str) else default_name
        menu_id = self._add_block(
            "looks_costume",
            fields={"COSTUME": [menu_name, None]},
            shadow=True,
        )
        self.target.blocks[menu_id]["parent"] = bid

        if isinstance(val, str):
            self.target.blocks[bid]["inputs"]["COSTUME"] = [1, menu_id]
        elif isinstance(val, VarRef):
            self.target.blocks[bid]["inputs"]["COSTUME"] = [
                3,
                [12, val.name, val.vid],
                menu_id,
            ]
        elif isinstance(val, Expr):
            eid = self._emit_expr(val, bid)
            self.target.blocks[bid]["inputs"]["COSTUME"] = [3, eid, menu_id]
        elif isinstance(val, (int, float)) and not isinstance(val, bool):
            self.target.blocks[bid]["inputs"]["COSTUME"] = [3, [4, _fmt_num(val)], menu_id]
        else:
            self.target.blocks[bid]["inputs"]["COSTUME"] = [1, menu_id]
        return self._cur().append(bid)

    def goto(self, x: Any, y: Any) -> str:
        bid = self._add_block("motion_gotoxy")
        self.target.blocks[bid]["inputs"]["X"] = self._encode_num(x, bid)
        self.target.blocks[bid]["inputs"]["Y"] = self._encode_num(y, bid)
        return self._cur().append(bid)

    def set_x(self, x: Any) -> str:
        bid = self._add_block("motion_setx")
        self.target.blocks[bid]["inputs"]["X"] = self._encode_num(x, bid)
        return self._cur().append(bid)

    def set_y(self, y: Any) -> str:
        bid = self._add_block("motion_sety")
        self.target.blocks[bid]["inputs"]["Y"] = self._encode_num(y, bid)
        return self._cur().append(bid)

    def pen_clear(self) -> str:
        return self._cur().append(self._add_block("pen_clear"))

    def pen_down(self) -> str:
        return self._cur().append(self._add_block("pen_penDown"))

    def pen_up(self) -> str:
        return self._cur().append(self._add_block("pen_penUp"))

    def pen_size(self, size: Any) -> str:
        bid = self._add_block("pen_setPenSizeTo")
        self.target.blocks[bid]["inputs"]["SIZE"] = self._encode_num(size, bid, default="1")
        return self._cur().append(bid)

    def pen_color(self, color: Any) -> str:
        bid = self._add_block("pen_setPenColorToColor")
        self.target.blocks[bid]["inputs"]["COLOR"] = self._encode_color(color, bid)
        return self._cur().append(bid)

    def pen_transparency(self, val: Any) -> str:
        bid = self._add_block("pen_setPenColorParamTo")
        menu_id = self._add_block(
            "pen_menu_colorParam",
            fields={"colorParam": ["transparency", None]},
            shadow=True,
        )
        self.target.blocks[menu_id]["parent"] = bid
        self.target.blocks[bid]["inputs"]["COLOR_PARAM"] = [1, menu_id]
        self.target.blocks[bid]["inputs"]["VALUE"] = self._encode_num(val, bid, default="0")
        return self._cur().append(bid)

    # --- Convenience Macros ---

    def set_vars(self, pairs: list[tuple[VarRef, Any]]) -> None:
        for var, val in pairs:
            self.set_var(var, val)

    def min_to(self, dst: VarRef, a: Any, b: Any) -> None:
        with self.if_else(a < b) as (then_b, else_b):
            with then_b:
                self.set_var(dst, a)
            with else_b:
                self.set_var(dst, b)

    def max_to(self, dst: VarRef, a: Any, b: Any) -> None:
        with self.if_else(a > b) as (then_b, else_b):
            with then_b:
                self.set_var(dst, a)
            with else_b:
                self.set_var(dst, b)

    def clamp_var(self, var: VarRef, lo: Any, hi: Any) -> None:
        with self.if_(var < lo):
            self.set_var(var, lo)
        with self.if_(var > hi):
            self.set_var(var, hi)

    # --- Workspace Auto-Layout (Columns + Non-Overlapping Comments) ---

    def _measure_input_width(self, in_val: Any) -> int:
        if not isinstance(in_val, list) or len(in_val) < 2:
            return 60
        ref = in_val[1]
        if isinstance(ref, str) and ref in self.target.blocks:
            return self._measure_expr_width(ref)
        if isinstance(ref, list):
            if ref and ref[0] == 12:
                return max(84, len(str(ref[1])) * 8 + 36)
            if len(ref) >= 2:
                return max(54, len(str(ref[1])) * 8 + 24)
        return 70

    def _measure_expr_width(self, bid: str) -> int:
        blk = self.target.blocks.get(bid)
        if not isinstance(blk, dict):
            return 80
        op = blk.get("opcode", "")
        inputs = blk.get("inputs", {})
        if op.startswith("operator_"):
            if op in ("operator_not", "operator_round", "operator_length"):
                arg_k = "OPERAND" if op == "operator_not" else ("STRING" if op == "operator_length" else "NUM")
                return min(1400, 74 + self._measure_input_width(inputs.get(arg_k)))
            if op == "operator_mathop":
                return min(1400, 110 + self._measure_input_width(inputs.get("NUM")))
            if op == "operator_letter_of":
                return min(
                    1400,
                    90
                    + self._measure_input_width(inputs.get("LETTER"))
                    + self._measure_input_width(inputs.get("STRING")),
                )
            total = 44
            for iv in inputs.values():
                total += self._measure_input_width(iv)
            return min(1400, total)
        if op == "data_itemoflist":
            return min(1400, 120 + self._measure_input_width(inputs.get("INDEX")))
        if op == "data_itemnumoflist":
            return min(1400, 140 + self._measure_input_width(inputs.get("ITEM")))
        if op == "data_lengthoflist":
            return 140
        if op == "sensing_keypressed":
            return min(1400, 120 + self._measure_input_width(inputs.get("KEY_OPTION")))
        if op == "looks_costumenumbername":
            return 135
        if op == "argument_reporter_string_number":
            val = blk.get("fields", {}).get("VALUE", ["arg"])[0]
            return max(84, len(str(val)) * 8 + 32)
        return 120

    def _measure_stack_block_width(self, bid: str) -> int:
        blk = self.target.blocks.get(bid, {})
        op = blk.get("opcode", "")
        if op == "procedures_definition":
            proto_ref = blk.get("inputs", {}).get("custom_block", [None, None])[1]
            proto = self.target.blocks.get(proto_ref, {}) if isinstance(proto_ref, str) else {}
            pc = proto.get("mutation", {}).get("proccode", "")
            return min(1400, max(360, 110 + len(pc) * 8))
        if op == "procedures_call":
            pc = blk.get("mutation", {}).get("proccode", "")
            arg_w = sum(self._measure_input_width(iv) for iv in blk.get("inputs", {}).values())
            return min(1400, max(280, 90 + len(pc) * 7 + arg_w))
        inputs = blk.get("inputs", {})
        w = 180
        for k, iv in inputs.items():
            if k not in ("SUBSTACK", "SUBSTACK2"):
                w += self._measure_input_width(iv) + 14
        return min(1400, w)

    def _measure_chain(
        self, head_id: str | None, y_offset: int, y_map: dict[str, int]
    ) -> tuple[int, int]:
        cur_y = y_offset
        max_w = 360
        bid = head_id
        while bid is not None and bid in self.target.blocks:
            blk = self.target.blocks[bid]
            y_map[bid] = cur_y
            bw = self._measure_stack_block_width(bid)
            if bw > max_w:
                max_w = bw

            op = blk.get("opcode", "")
            inputs = blk.get("inputs", {})
            if op.startswith("event_"):
                h = 68
            elif op == "procedures_definition":
                proto_ref = inputs.get("custom_block", [None, None])[1]
                proto = self.target.blocks.get(proto_ref, {}) if isinstance(proto_ref, str) else {}
                pc = proto.get("mutation", {}).get("proccode", "")
                h = 104 if len(pc) > 70 else 84
            elif op in ("control_if", "control_repeat", "control_repeat_until", "control_forever"):
                sub_ref = inputs.get("SUBSTACK", [None, None])[1]
                sub_h, sub_w = self._measure_chain(
                    sub_ref if isinstance(sub_ref, str) else None, cur_y + 52, y_map
                )
                max_w = max(max_w, sub_w + 24)
                h = 52 + max(36, sub_h) + 28
            elif op == "control_if_else":
                s1_ref = inputs.get("SUBSTACK", [None, None])[1]
                s2_ref = inputs.get("SUBSTACK2", [None, None])[1]
                s1_h, s1_w = self._measure_chain(
                    s1_ref if isinstance(s1_ref, str) else None, cur_y + 52, y_map
                )
                s1_box = max(36, s1_h)
                s2_h, s2_w = self._measure_chain(
                    s2_ref if isinstance(s2_ref, str) else None, cur_y + 52 + s1_box + 32, y_map
                )
                max_w = max(max_w, s1_w + 24, s2_w + 24)
                h = 52 + s1_box + 32 + max(36, s2_h) + 28
            else:
                h = 56 if bw > 420 else 48

            cur_y += h
            bid = blk.get("next")
        return cur_y - y_offset, max_w

    def auto_layout(self) -> None:
        """Arrange all columns, scripts, and comments without overlaps in the Scratch workspace."""
        col_x = 40
        for col_id in self._columns:
            notes = self._col_notes.get(col_id, [])
            scripts = self._col_scripts.get(col_id, [])
            if not notes and not scripts:
                continue

            cur_y = 40
            col_max_right = col_x + 420

            for cid in notes:
                cobj = self.target.comments[cid]
                cobj["x"] = col_x
                cobj["y"] = cur_y
                col_max_right = max(col_max_right, col_x + cobj["width"])
                cur_y += cobj["height"] + 36

            for root_id in scripts:
                blk = self.target.blocks[root_id]
                blk["x"] = col_x
                blk["y"] = cur_y

                y_map: dict[str, int] = {}
                script_h, script_w = self._measure_chain(root_id, 0, y_map)
                col_max_right = max(col_max_right, col_x + script_w)

                commented = [
                    (y_map[bid], self.target.blocks[bid]["comment"])
                    for bid in y_map
                    if "comment" in self.target.blocks[bid]
                ]
                commented.sort(key=lambda item: item[0])

                last_comment_bottom = cur_y - 24
                for rel_y, cid in commented:
                    cobj = self.target.comments[cid]
                    cx = col_x + script_w + 56
                    cy = max(cur_y + rel_y, last_comment_bottom + 24)
                    cobj["x"] = cx
                    cobj["y"] = cy
                    last_comment_bottom = cy + cobj["height"]
                    col_max_right = max(col_max_right, cx + cobj["width"])

                cur_y = max(cur_y + script_h, last_comment_bottom) + 130

            col_x = col_max_right + 220

"""PenScript line-based compiler: tokenizes source once and emits segmented VM bytecode."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sb3gen import (
    BlockBuilder,
    ListRef,
    ProcHandle,
    Sprite,
    VarRef,
    join,
    letter_of,
    str_length,
)

from ..config import (
    VM_CODE_STRIDE,
    VM_OP_ARR_CLEAR,
    VM_OP_ARR_DEL,
    VM_OP_ARR_GET,
    VM_OP_ARR_LEN,
    VM_OP_ARR_POP,
    VM_OP_ARR_PUSH,
    VM_OP_ARR_RESIZE,
    VM_OP_ARR_SET,
    VM_OP_BINOP,
    VM_OP_BOX,
    VM_OP_CALL,
    VM_OP_CFG_GET,
    VM_OP_CFG_RELOAD,
    VM_OP_CFG_SET,
    VM_OP_CIRCLE,
    VM_OP_CLEAR,
    VM_OP_CLIP_GET,
    VM_OP_CLIP_SET,
    VM_OP_EXEC,
    VM_OP_HALT,
    VM_OP_JMP,
    VM_OP_JZ,
    VM_OP_KDOWN,
    VM_OP_LINE,
    VM_OP_PRINT,
    VM_OP_RECT,
    VM_OP_REDRAW,
    VM_OP_RET,
    VM_OP_RGB,
    VM_OP_RING,
    VM_OP_SET,
    VM_OP_STR_FIND,
    VM_OP_STR_SUB,
    VM_OP_SYS_EXPORT,
    VM_OP_SYS_IMPORT_FILE,
    VM_OP_SYS_INFO,
    VM_OP_SYS_OPEN_EDITOR,
    VM_OP_SYS_PROMPT,
    VM_OP_SYS_SET_WM,
    VM_OP_SYS_APP_INSTALL,
    VM_OP_SYS_SNAP_SAVE,
    VM_OP_SYS_SPAWN,
    VM_OP_TEXT,
    VM_OP_TRI,
    VM_OP_UI_BUTTON,
    VM_OP_UI_COLOR,
    VM_OP_UI_HIT,
    VM_OP_UI_PANEL,
    VM_OP_UI_SLIDER,
    VM_OP_UI_TAB,
    VM_OP_UI_TOGGLE,
    VM_OP_UNOP,
    VM_OP_VFS_CP,
    VM_OP_VFS_LIST,
    VM_OP_VFS_LS,
    VM_OP_VFS_MKDIR,
    VM_OP_VFS_MV,
    VM_OP_VFS_READ,
    VM_OP_VFS_RM,
    VM_OP_VFS_STAT,
    VM_OP_VFS_WRITE,
    VM_OP_WIN_CLOSE,
    VM_OP_WIN_TITLE,
    VM_VAR_STRIDE,
)
from ..state import OSState

SYS_VAR_NAMES: tuple[str, ...] = (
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
)


@dataclass
class VMCodeLists:
    op: ListRef
    mode: ListRef
    a: ListRef
    b: ListRef
    c: ListRef
    d: ListRef
    e: ListRef
    f: ListRef
    g: ListRef
    vname: ListRef
    vval: ListRef
    sub_name: ListRef
    sub_pc: ListRef
    arr: ListRef
    cstk: ListRef
    proc_pc_init: ListRef
    proc_pc_tick: ListRef
    proc_pc_draw: ListRef
    proc_code_len: ListRef
    proc_arr_len: ListRef
    proc_cstk_len: ListRef
    proc_arg: ListRef


@dataclass
class CompilerProcs:
    compile_src: ProcHandle
    detect_gui: ProcHandle
    is_gui: VarRef


def build_compiler_procs(
    sp: Sprite, b: BlockBuilder, state: OSState, vm: VMCodeLists
) -> CompilerProcs:
    b.set_column("vm_compiler", header_note="PENSCRIPT MULTI-PROCESS BYTECODE COMPILER")

    vc_toks = sp.add_list("VC_TOKS")
    vc_qt = sp.add_list("VC_QT")
    vc_bstk_t = sp.add_list("VC_BSTK_T")
    vc_bstk_pc = sp.add_list("VC_BSTK_PC")
    vc_bstk_ex = sp.add_list("VC_BSTK_EX")
    vc_cfix_pc = sp.add_list("VC_CFIX_PC")
    vc_cfix_nm = sp.add_list("VC_CFIX_NM")

    vc_len = sp.add_var("vc_len", 0)
    vc_i = sp.add_var("vc_i", 0)
    vc_ch = sp.add_var("vc_ch", "")
    vc_line = sp.add_var("vc_line", "")
    vc_llen = sp.add_var("vc_llen", 0)
    vc_j = sp.add_var("vc_j", 0)
    vc_tok = sp.add_var("vc_tok", "")
    vc_has = sp.add_var("vc_has", 0)
    vc_inq = sp.add_var("vc_inq", 0)
    vc_nch = sp.add_var("vc_nch", "")

    vc_pid = sp.add_var("vc_pid", 0)
    vc_slot = sp.add_var("vc_slot", 1)
    vc_code_base = sp.add_var("vc_code_base", 0)
    vc_var_base = sp.add_var("vc_var_base", 0)
    vc_pc_cnt = sp.add_var("vc_pc_cnt", 0)
    vc_abs_pc = sp.add_var("vc_abs_pc", 0)
    vc_res_local = sp.add_var("vc_res_local", 0)
    vc_res_slot = sp.add_var("vc_res_slot", 0)
    vc_is_gui = sp.add_var("vc_is_gui", 0)

    vc_hex_val = sp.add_var("vc_hex_val", 0)
    vc_hex_i = sp.add_var("vc_hex_i", 0)
    vc_hex_d = sp.add_var("vc_hex_d", 0)
    vc_op_val = sp.add_var("vc_op_val", 0)
    vc_op_mode = sp.add_var("vc_op_mode", "l")

    vc_kw = sp.add_var("vc_kw", "")
    vc_ntok = sp.add_var("vc_ntok", 0)
    vc_btype = sp.add_var("vc_btype", "")
    vc_bpc = sp.add_var("vc_bpc", 0)
    vc_bex = sp.add_var("vc_bex", 0)
    vc_cur_pc = sp.add_var("vc_cur_pc", 0)

    # Operand register staging for emit (7 operands: a..g)
    oa_m = sp.add_var("oa_m", "l")
    oa_v = sp.add_var("oa_v", 0)
    ob_m = sp.add_var("ob_m", "l")
    ob_v = sp.add_var("ob_v", 0)
    oc_m = sp.add_var("oc_m", "l")
    oc_v = sp.add_var("oc_v", 0)
    od_m = sp.add_var("od_m", "l")
    od_v = sp.add_var("od_v", 0)
    oe_m = sp.add_var("oe_m", "l")
    oe_v = sp.add_var("oe_v", 0)
    of_m = sp.add_var("of_m", "l")
    of_v = sp.add_var("of_v", 0)
    og_m = sp.add_var("og_m", "l")
    og_v = sp.add_var("og_v", 0)

    hex_chars = "0123456789abcdef"

    with b.def_proc("vc_resolve_var", ["vname"], warp=True) as (res_var_proc, args):
        (vname,) = args
        b.set_var(vc_res_local, vm.vname.item_num(vname))
        with b.if_(vc_res_local <= 0):
            b.add_to_list(vm.vname, vname)
            b.set_var(vc_res_local, vm.vname.length())
            b.set_var(vc_res_slot, vc_var_base + vc_res_local)
            with b.repeat_until(vm.vval.length() >= vc_res_slot):
                b.add_to_list(vm.vval, 0)
            b.replace_item(vm.vval, vc_res_slot, 0)
            b.stop_this_script()
        b.set_var(vc_res_slot, vc_var_base + vc_res_local)

    with b.def_proc("vc_parse_hex", ["s", "start_i"], warp=True) as (hex_proc, args):
        s_arg, start_i = args
        b.set_vars([(vc_hex_val, 0), (vc_hex_i, start_i), (vc_llen, str_length(s_arg))])
        with b.repeat_until(vc_hex_i > vc_llen):
            b.set_var(vc_ch, letter_of(vc_hex_i, s_arg))
            b.set_var(vc_hex_d, 0)
            b.set_var(vc_j, 1)
            with b.repeat_until(vc_j > 16):
                with b.if_(vc_ch.eq(letter_of(vc_j, hex_chars))):
                    b.set_var(vc_hex_d, vc_j - 1)
                    b.set_var(vc_j, 17)
                b.change_var(vc_j, 1)
            b.set_var(vc_hex_val, vc_hex_val * 16 + vc_hex_d)
            b.change_var(vc_hex_i, 1)

    with b.def_proc("vc_compile_op", ["tok", "is_q"], warp=True) as (cop_proc, args):
        tok_arg, is_q = args
        with b.if_(is_q.eq(1)):
            b.set_vars([(vc_op_val, tok_arg), (vc_op_mode, "l")])
            b.stop_this_script()

        b.set_var(vc_llen, str_length(tok_arg))
        with b.if_(
            (vc_llen >= 3)
            .and_(letter_of(1, tok_arg).eq("0"))
            .and_((letter_of(2, tok_arg).eq("x")).or_(letter_of(2, tok_arg).eq("X")))
        ):
            b.call(hex_proc, tok_arg, 3)
            b.set_vars([(vc_op_val, vc_hex_val), (vc_op_mode, "l")])
            b.stop_this_script()

        with b.if_((vc_llen.eq(7)).and_(letter_of(1, tok_arg).eq("#"))):
            b.call(hex_proc, tok_arg, 2)
            b.set_vars([(vc_op_val, vc_hex_val), (vc_op_mode, "l")])
            b.stop_this_script()

        with b.if_((tok_arg.ne("")).and_((tok_arg + 0).eq(tok_arg))):
            b.set_vars([(vc_op_val, tok_arg + 0), (vc_op_mode, "l")])
            b.stop_this_script()

        b.call(res_var_proc, tok_arg)
        b.set_vars([(vc_op_val, vc_res_slot), (vc_op_mode, "v")])

    def _compile_arg(idx: Any, m_var: VarRef, v_var: VarRef) -> None:
        with b.if_else(idx <= vc_ntok) as (has_a, no_a):
            with has_a:
                b.call(cop_proc, vc_toks[idx], vc_qt[idx])
                b.set_vars([(m_var, vc_op_mode), (v_var, vc_op_val)])
            with no_a:
                b.set_vars([(m_var, "l"), (v_var, 0)])

    def _reset_regs() -> None:
        b.set_vars(
            [
                (oa_m, "l"),
                (oa_v, 0),
                (ob_m, "l"),
                (ob_v, 0),
                (oc_m, "l"),
                (oc_v, 0),
                (od_m, "l"),
                (od_v, 0),
                (oe_m, "l"),
                (oe_v, 0),
                (of_m, "l"),
                (of_v, 0),
                (og_m, "l"),
                (og_v, 0),
            ]
        )

    with b.def_proc("vc_cargs", ["n"], warp=True) as (cargs_proc, args):
        (n_arg,) = args
        for k, (mv, vv) in enumerate(
            [(oa_m, oa_v), (ob_m, ob_v), (oc_m, oc_v), (od_m, od_v), (oe_m, oe_v), (of_m, of_v)],
            start=1,
        ):
            with b.if_(n_arg >= k):
                _compile_arg(k + 1, mv, vv)

    with b.def_proc("vc_emit", ["opcode"], warp=True) as (emit_proc, args):
        (opcode,) = args
        with b.if_(vc_pc_cnt >= VM_CODE_STRIDE):
            b.stop_this_script()
        b.change_var(vc_pc_cnt, 1)
        b.set_var(vc_abs_pc, vc_code_base + vc_pc_cnt)
        with b.repeat_until(vm.op.length() >= vc_abs_pc):
            b.add_to_list(vm.op, 0)
            b.add_to_list(vm.mode, "lllllll")
            b.add_to_list(vm.a, 0)
            b.add_to_list(vm.b, 0)
            b.add_to_list(vm.c, 0)
            b.add_to_list(vm.d, 0)
            b.add_to_list(vm.e, 0)
            b.add_to_list(vm.f, 0)
            b.add_to_list(vm.g, 0)
        b.replace_item(vm.op, vc_abs_pc, opcode)
        b.replace_item(
            vm.mode,
            vc_abs_pc,
            join(oa_m, join(ob_m, join(oc_m, join(od_m, join(oe_m, join(of_m, og_m)))))),
        )
        b.replace_item(vm.a, vc_abs_pc, oa_v)
        b.replace_item(vm.b, vc_abs_pc, ob_v)
        b.replace_item(vm.c, vc_abs_pc, oc_v)
        b.replace_item(vm.d, vc_abs_pc, od_v)
        b.replace_item(vm.e, vc_abs_pc, oe_v)
        b.replace_item(vm.f, vc_abs_pc, of_v)
        b.replace_item(vm.g, vc_abs_pc, og_v)

    with b.def_proc("vc_tok_line", ["sline"], warp=True) as (tok_line_proc, args):
        (sline,) = args
        b.delete_all(vc_toks)
        b.delete_all(vc_qt)
        b.set_vars([(vc_llen, str_length(sline)), (vc_j, 1), (vc_tok, ""), (vc_has, 0), (vc_inq, 0)])
        with b.repeat_until(vc_j > vc_llen):
            b.set_var(vc_ch, letter_of(vc_j, sline))
            with b.if_else(vc_inq.eq(1)) as (in_q, out_q):
                with in_q:
                    with b.if_else(vc_ch.eq('"')) as (end_q, body_q):
                        with end_q:
                            b.add_to_list(vc_toks, vc_tok)
                            b.add_to_list(vc_qt, 1)
                            b.set_vars([(vc_tok, ""), (vc_has, 0), (vc_inq, 0)])
                        with body_q:
                            with b.if_else((vc_ch.eq("\\")).and_(vc_j < vc_llen)) as (esc_y, esc_n):
                                with esc_y:
                                    b.set_var(vc_nch, letter_of(vc_j + 1, sline))
                                    with b.if_else(vc_nch.eq("n")) as (is_n, not_n):
                                        with is_n:
                                            b.set_var(vc_tok, join(vc_tok, "\n"))
                                            b.change_var(vc_j, 1)
                                        with not_n:
                                            with b.if_else(vc_nch.eq('"')) as (is_qq, other_e):
                                                with is_qq:
                                                    b.set_var(vc_tok, join(vc_tok, '"'))
                                                    b.change_var(vc_j, 1)
                                                with other_e:
                                                    with b.if_else(vc_nch.eq("\\")) as (is_bs, raw_e):
                                                        with is_bs:
                                                            b.set_var(vc_tok, join(vc_tok, "\\"))
                                                            b.change_var(vc_j, 1)
                                                        with raw_e:
                                                            b.set_var(vc_tok, join(vc_tok, vc_ch))
                                with esc_n:
                                    b.set_var(vc_tok, join(vc_tok, vc_ch))
                with out_q:
                    with b.if_else(
                        (join("a", vc_ch).eq("a ")).or_(join("a", vc_ch).eq("a\t"))
                    ) as (is_ws, not_ws):
                        with is_ws:
                            with b.if_(vc_has.eq(1)):
                                b.add_to_list(vc_toks, vc_tok)
                                b.add_to_list(vc_qt, 0)
                                b.set_vars([(vc_tok, ""), (vc_has, 0)])
                        with not_ws:
                            with b.if_else(vc_ch.eq('"')) as (start_q, not_q):
                                with start_q:
                                    with b.if_(vc_has.eq(1)):
                                        b.add_to_list(vc_toks, vc_tok)
                                        b.add_to_list(vc_qt, 0)
                                    b.set_vars([(vc_tok, ""), (vc_has, 0), (vc_inq, 1)])
                                with not_q:
                                    with b.if_else(
                                        (vc_ch.eq("#")).and_(vc_has.eq(0)).and_(
                                            (vc_j + 6 > vc_llen).or_(letter_of(vc_j + 1, sline).eq(" "))
                                        )
                                    ) as (is_cmt, norm_c):
                                        with is_cmt:
                                            b.set_var(vc_j, vc_llen + 1)
                                        with norm_c:
                                            b.set_vars([(vc_tok, join(vc_tok, vc_ch)), (vc_has, 1)])
            b.change_var(vc_j, 1)
        with b.if_((vc_has.eq(1)).or_(vc_inq.eq(1))):
            b.add_to_list(vc_toks, vc_tok)
            b.add_to_list(vc_qt, vc_inq)

    with b.def_proc("vc_compile_line", [], warp=True) as (comp_line_proc, _):
        b.set_var(vc_ntok, vc_toks.length())
        with b.if_(vc_ntok <= 0):
            b.stop_this_script()
        b.set_var(vc_kw, vc_toks[1])
        _reset_regs()

        # app "Title" [w] [h]
        with b.if_(vc_kw.eq("app")):
            b.set_var(state.vm_app_mode, 1)
            with b.if_(vc_ntok >= 2):
                b.set_var(state.vm_app_title, vc_toks[2])
            with b.if_(vc_ntok >= 3):
                b.set_var(state.vm_app_w, vc_toks[3] + 0)
            with b.if_(vc_ntok >= 4):
                b.set_var(state.vm_app_h, vc_toks[4] + 0)
            b.stop_this_script()

        # sub <name>
        with b.if_((vc_kw.eq("sub")).and_(vc_ntok >= 2)):
            b.call(emit_proc, VM_OP_JMP)
            b.set_var(vc_cur_pc, vc_code_base + vc_pc_cnt)
            b.add_to_list(vm.sub_name, vc_toks[2])
            b.add_to_list(vm.sub_pc, vc_cur_pc + 1)
            b.add_to_list(vc_bstk_t, "sub")
            b.add_to_list(vc_bstk_pc, vc_cur_pc)
            b.add_to_list(vc_bstk_ex, 0)
            b.stop_this_script()

        # if <a op b>
        with b.if_((vc_kw.eq("if")).and_(vc_ntok >= 4)):
            _compile_arg(2, oa_m, oa_v)
            b.set_vars([(ob_m, "l"), (ob_v, vc_toks[3])])
            _compile_arg(4, oc_m, oc_v)
            b.call(emit_proc, VM_OP_JZ)
            b.add_to_list(vc_bstk_t, "if")
            b.add_to_list(vc_bstk_pc, vc_code_base + vc_pc_cnt)
            b.add_to_list(vc_bstk_ex, 0)
            b.stop_this_script()

        # else
        with b.if_(vc_kw.eq("else")):
            b.set_var(vc_j, vc_bstk_t.length())
            with b.if_((vc_j > 0).and_(vc_bstk_t[vc_j].eq("if"))):
                b.set_var(vc_bpc, vc_bstk_pc[vc_j])
                b.delete_item(vc_bstk_t, vc_j)
                b.delete_item(vc_bstk_pc, vc_j)
                b.delete_item(vc_bstk_ex, vc_j)
                b.call(emit_proc, VM_OP_JMP)
                b.set_var(vc_cur_pc, vc_code_base + vc_pc_cnt)
                b.replace_item(vm.d, vc_bpc, vc_cur_pc + 1)
                b.add_to_list(vc_bstk_t, "else")
                b.add_to_list(vc_bstk_pc, vc_cur_pc)
                b.add_to_list(vc_bstk_ex, 0)
            b.stop_this_script()

        # while <a op b>
        with b.if_((vc_kw.eq("while")).and_(vc_ntok >= 4)):
            b.set_var(vc_bex, vc_code_base + vc_pc_cnt + 1)
            _compile_arg(2, oa_m, oa_v)
            b.set_vars([(ob_m, "l"), (ob_v, vc_toks[3])])
            _compile_arg(4, oc_m, oc_v)
            b.call(emit_proc, VM_OP_JZ)
            b.add_to_list(vc_bstk_t, "while")
            b.add_to_list(vc_bstk_pc, vc_code_base + vc_pc_cnt)
            b.add_to_list(vc_bstk_ex, vc_bex)
            b.stop_this_script()

        # end
        with b.if_(vc_kw.eq("end")):
            b.set_var(vc_j, vc_bstk_t.length())
            with b.if_(vc_j > 0):
                b.set_vars(
                    [
                        (vc_btype, vc_bstk_t[vc_j]),
                        (vc_bpc, vc_bstk_pc[vc_j]),
                        (vc_bex, vc_bstk_ex[vc_j]),
                    ]
                )
                b.delete_item(vc_bstk_t, vc_j)
                b.delete_item(vc_bstk_pc, vc_j)
                b.delete_item(vc_bstk_ex, vc_j)
                with b.if_(vc_btype.eq("if")):
                    b.replace_item(vm.d, vc_bpc, vc_code_base + vc_pc_cnt + 1)
                with b.if_(vc_btype.eq("else")):
                    b.replace_item(vm.a, vc_bpc, vc_code_base + vc_pc_cnt + 1)
                with b.if_(vc_btype.eq("while")):
                    b.set_vars([(oa_m, "l"), (oa_v, vc_bex)])
                    b.call(emit_proc, VM_OP_JMP)
                    b.replace_item(vm.d, vc_bpc, vc_code_base + vc_pc_cnt + 1)
                with b.if_(vc_btype.eq("sub")):
                    b.call(emit_proc, VM_OP_RET)
                    b.replace_item(vm.a, vc_bpc, vc_code_base + vc_pc_cnt + 1)
            b.stop_this_script()

        # set <dst> ...
        with b.if_((vc_kw.eq("set")).and_(vc_ntok >= 3)):
            b.call(res_var_proc, vc_toks[2])
            b.set_vars([(oa_m, "v"), (oa_v, vc_res_slot)])
            with b.if_(vc_ntok.eq(3)):
                _compile_arg(3, ob_m, ob_v)
                b.call(emit_proc, VM_OP_SET)
                b.stop_this_script()
            with b.if_(vc_ntok.eq(4)):
                b.set_vars([(ob_m, "l"), (ob_v, vc_toks[3])])
                _compile_arg(4, oc_m, oc_v)
                b.call(emit_proc, VM_OP_UNOP)
                b.stop_this_script()
            with b.if_(vc_ntok >= 5):
                _compile_arg(3, ob_m, ob_v)
                b.set_vars([(oc_m, "l"), (oc_v, vc_toks[4])])
                _compile_arg(5, od_m, od_v)
                b.call(emit_proc, VM_OP_BINOP)
            b.stop_this_script()

        # call <name>
        with b.if_((vc_kw.eq("call")).and_(vc_ntok >= 2)):
            b.call(emit_proc, VM_OP_CALL)
            b.add_to_list(vc_cfix_pc, vc_code_base + vc_pc_cnt)
            b.add_to_list(vc_cfix_nm, vc_toks[2])
            b.stop_this_script()

        with b.if_(vc_kw.eq("ret")):
            b.call(emit_proc, VM_OP_RET)
            b.stop_this_script()
        with b.if_(vc_kw.eq("halt")):
            b.call(emit_proc, VM_OP_HALT)
            b.stop_this_script()

        # Gfx syscalls
        with b.if_(vc_kw.eq("clear")):
            _compile_arg(2, oa_m, oa_v)
            b.call(emit_proc, VM_OP_CLEAR)
            b.stop_this_script()
        with b.if_(vc_kw.eq("rect")):
            for k, (mv, vv) in enumerate([(oa_m, oa_v), (ob_m, ob_v), (oc_m, oc_v), (od_m, od_v), (oe_m, oe_v)], start=2):
                _compile_arg(k, mv, vv)
            b.call(emit_proc, VM_OP_RECT)
            b.stop_this_script()
        with b.if_(vc_kw.eq("box")):
            for k, (mv, vv) in enumerate([(oa_m, oa_v), (ob_m, ob_v), (oc_m, oc_v), (od_m, od_v), (oe_m, oe_v), (of_m, of_v)], start=2):
                _compile_arg(k, mv, vv)
            b.call(emit_proc, VM_OP_BOX)
            b.stop_this_script()
        with b.if_(vc_kw.eq("line")):
            for k, (mv, vv) in enumerate([(oa_m, oa_v), (ob_m, ob_v), (oc_m, oc_v), (od_m, od_v), (oe_m, oe_v), (of_m, of_v)], start=2):
                _compile_arg(k, mv, vv)
            b.call(emit_proc, VM_OP_LINE)
            b.stop_this_script()
        with b.if_(vc_kw.eq("circle")):
            for k, (mv, vv) in enumerate([(oa_m, oa_v), (ob_m, ob_v), (oc_m, oc_v), (od_m, od_v)], start=2):
                _compile_arg(k, mv, vv)
            b.call(emit_proc, VM_OP_CIRCLE)
            b.stop_this_script()
        with b.if_(vc_kw.eq("ring")):
            for k, (mv, vv) in enumerate([(oa_m, oa_v), (ob_m, ob_v), (oc_m, oc_v), (od_m, od_v), (oe_m, oe_v)], start=2):
                _compile_arg(k, mv, vv)
            b.call(emit_proc, VM_OP_RING)
            b.stop_this_script()
        with b.if_(vc_kw.eq("text")):
            for k, (mv, vv) in enumerate([(oa_m, oa_v), (ob_m, ob_v), (oc_m, oc_v), (od_m, od_v), (oe_m, oe_v), (of_m, of_v)], start=2):
                _compile_arg(k, mv, vv)
            b.call(emit_proc, VM_OP_TEXT)
            b.stop_this_script()
        with b.if_(vc_kw.eq("tri")):
            for k, (mv, vv) in enumerate(
                [(oa_m, oa_v), (ob_m, ob_v), (oc_m, oc_v), (od_m, od_v), (oe_m, oe_v), (of_m, of_v), (og_m, og_v)],
                start=2,
            ):
                _compile_arg(k, mv, vv)
            b.call(emit_proc, VM_OP_TRI)
            b.stop_this_script()

        # Input syscall: kdown <key> <dst>
        with b.if_((vc_kw.eq("kdown")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            b.call(res_var_proc, vc_toks[3])
            b.set_vars([(ob_m, "v"), (ob_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_KDOWN)
            b.stop_this_script()

        # VFS & System syscalls
        with b.if_((vc_kw.eq("vfs_read")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            b.call(res_var_proc, vc_toks[3])
            b.set_vars([(ob_m, "v"), (ob_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_VFS_READ)
            b.stop_this_script()
        with b.if_((vc_kw.eq("vfs_write")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            _compile_arg(3, ob_m, ob_v)
            _compile_arg(4, oc_m, oc_v)
            b.call(emit_proc, VM_OP_VFS_WRITE)
            b.stop_this_script()
        with b.if_((vc_kw.eq("vfs_append")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            _compile_arg(3, ob_m, ob_v)
            b.set_vars([(oc_m, "l"), (oc_v, 2)])
            b.call(emit_proc, VM_OP_VFS_WRITE)
            b.stop_this_script()
        with b.if_(vc_kw.eq("vfs_list")):
            _compile_arg(2, oa_m, oa_v)
            b.call(emit_proc, VM_OP_VFS_LIST)
            b.stop_this_script()
        with b.if_((vc_kw.eq("vfs_ls")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            b.call(res_var_proc, vc_toks[3])
            b.set_vars([(ob_m, "v"), (ob_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_VFS_LS)
            b.stop_this_script()
        with b.if_((vc_kw.eq("vfs_mv")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            _compile_arg(3, ob_m, ob_v)
            b.call(emit_proc, VM_OP_VFS_MV)
            b.stop_this_script()
        with b.if_((vc_kw.eq("vfs_cp")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            _compile_arg(3, ob_m, ob_v)
            b.call(emit_proc, VM_OP_VFS_CP)
            b.stop_this_script()
        with b.if_(vc_kw.eq("vfs_mkdir")):
            _compile_arg(2, oa_m, oa_v)
            b.call(emit_proc, VM_OP_VFS_MKDIR)
            b.stop_this_script()
        with b.if_(vc_kw.eq("vfs_rm")):
            _compile_arg(2, oa_m, oa_v)
            b.call(emit_proc, VM_OP_VFS_RM)
            b.stop_this_script()
        with b.if_(vc_kw.eq("vfs_stat")):
            with b.if_(vc_ntok >= 3):
                _compile_arg(2, oa_m, oa_v)
                b.call(res_var_proc, vc_toks[3])
                b.set_vars([(ob_m, "v"), (ob_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_VFS_STAT)
            b.stop_this_script()

        # String & Color syscalls
        with b.if_((vc_kw.eq("str_len")).and_(vc_ntok >= 3)):
            b.call(res_var_proc, vc_toks[3])
            b.set_vars([(oa_m, "v"), (oa_v, vc_res_slot), (ob_m, "l"), (ob_v, "len")])
            _compile_arg(2, oc_m, oc_v)
            b.call(emit_proc, VM_OP_UNOP)
            b.stop_this_script()
        with b.if_((vc_kw.eq("str_sub")).and_(vc_ntok >= 5)):
            _compile_arg(2, oa_m, oa_v)
            _compile_arg(3, ob_m, ob_v)
            _compile_arg(4, oc_m, oc_v)
            b.call(res_var_proc, vc_toks[5])
            b.set_vars([(od_m, "v"), (od_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_STR_SUB)
            b.stop_this_script()
        with b.if_((vc_kw.eq("str_find")).and_(vc_ntok >= 5)):
            _compile_arg(2, oa_m, oa_v)
            _compile_arg(3, ob_m, ob_v)
            _compile_arg(4, oc_m, oc_v)
            b.call(res_var_proc, vc_toks[5])
            b.set_vars([(od_m, "v"), (od_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_STR_FIND)
            b.stop_this_script()
        with b.if_((vc_kw.eq("rgb")).and_(vc_ntok >= 5)):
            _compile_arg(2, oa_m, oa_v)
            _compile_arg(3, ob_m, ob_v)
            _compile_arg(4, oc_m, oc_v)
            b.call(res_var_proc, vc_toks[5])
            b.set_vars([(od_m, "v"), (od_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_RGB)
            b.stop_this_script()

        # Clipboard, Export & Spawn syscalls
        with b.if_((vc_kw.eq("clip_set")).and_(vc_ntok >= 2)):
            _compile_arg(2, oa_m, oa_v)
            b.call(emit_proc, VM_OP_CLIP_SET)
            b.stop_this_script()
        with b.if_((vc_kw.eq("clip_get")).and_(vc_ntok >= 2)):
            b.call(res_var_proc, vc_toks[2])
            b.set_vars([(oa_m, "v"), (oa_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_CLIP_GET)
            b.stop_this_script()
        with b.if_((vc_kw.eq("sys_export")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            _compile_arg(3, ob_m, ob_v)
            b.call(emit_proc, VM_OP_SYS_EXPORT)
            b.stop_this_script()
        with b.if_((vc_kw.eq("sys_spawn")).and_(vc_ntok >= 2)):
            _compile_arg(2, oa_m, oa_v)
            with b.if_else(vc_ntok >= 3) as (has_sa, no_sa):
                with has_sa:
                    _compile_arg(3, ob_m, ob_v)
                with no_sa:
                    b.set_vars([(ob_m, "l"), (ob_v, "")])
            b.call(emit_proc, VM_OP_SYS_SPAWN)
            b.stop_this_script()
        with b.if_((vc_kw.eq("cfg_get")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            b.call(res_var_proc, vc_toks[3])
            b.set_vars([(ob_m, "v"), (ob_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_CFG_GET)
            b.stop_this_script()
        with b.if_((vc_kw.eq("cfg_set")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            _compile_arg(3, ob_m, ob_v)
            b.call(emit_proc, VM_OP_CFG_SET)
            b.stop_this_script()
        with b.if_(vc_kw.eq("cfg_reload")):
            b.call(emit_proc, VM_OP_CFG_RELOAD)
            b.stop_this_script()
        with b.if_((vc_kw.eq("sys_info")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            b.call(res_var_proc, vc_toks[3])
            b.set_vars([(ob_m, "v"), (ob_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_SYS_INFO)
            b.stop_this_script()
        with b.if_(vc_kw.eq("sys_snap_save")):
            b.call(emit_proc, VM_OP_SYS_SNAP_SAVE)
            b.stop_this_script()
        with b.if_(vc_kw.eq("sys_app_install")):
            b.call(emit_proc, VM_OP_SYS_APP_INSTALL)
            b.stop_this_script()
        with b.if_((vc_kw.eq("sys_prompt")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            b.call(res_var_proc, vc_toks[3])
            b.set_vars([(ob_m, "v"), (ob_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_SYS_PROMPT)
            b.stop_this_script()
        with b.if_((vc_kw.eq("sys_open_editor")).and_(vc_ntok >= 2)):
            _compile_arg(2, oa_m, oa_v)
            b.call(emit_proc, VM_OP_SYS_OPEN_EDITOR)
            b.stop_this_script()
        with b.if_((vc_kw.eq("sys_import_file")).and_(vc_ntok >= 2)):
            _compile_arg(2, oa_m, oa_v)
            b.call(emit_proc, VM_OP_SYS_IMPORT_FILE)
            b.stop_this_script()
        with b.if_((vc_kw.eq("sys_set_wm")).and_(vc_ntok >= 2)):
            _compile_arg(2, oa_m, oa_v)
            with b.if_else(vc_ntok >= 3) as (has_swd, no_swd):
                with has_swd:
                    b.call(res_var_proc, vc_toks[3])
                    b.set_vars([(ob_m, "v"), (ob_v, vc_res_slot)])
                with no_swd:
                    b.set_vars([(ob_m, "l"), (ob_v, 0)])
            b.call(emit_proc, VM_OP_SYS_SET_WM)
            b.stop_this_script()

        # Immediate-mode UI syscalls
        with b.if_((vc_kw.eq("ui_color")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            b.call(res_var_proc, vc_toks[3])
            b.set_vars([(ob_m, "v"), (ob_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_UI_COLOR)
            b.stop_this_script()
        with b.if_((vc_kw.eq("ui_hit")).and_(vc_ntok >= 6)):
            b.call(cargs_proc, 4)
            b.call(res_var_proc, vc_toks[6])
            b.set_vars([(oe_m, "v"), (oe_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_UI_HIT)
            b.stop_this_script()
        with b.if_((vc_kw.eq("ui_panel")).and_(vc_ntok >= 5)):
            b.call(cargs_proc, 4)
            with b.if_else(vc_ntok >= 6) as (has_t, no_t):
                with has_t:
                    _compile_arg(6, oe_m, oe_v)
                with no_t:
                    b.set_vars([(oe_m, "l"), (oe_v, "")])
            b.call(emit_proc, VM_OP_UI_PANEL)
            b.stop_this_script()
        with b.if_((vc_kw.eq("ui_button")).and_(vc_ntok >= 7)):
            with b.if_else(vc_ntok >= 8) as (has_p, no_p):
                with has_p:
                    b.call(cargs_proc, 6)
                    b.call(res_var_proc, vc_toks[8])
                with no_p:
                    b.call(cargs_proc, 5)
                    b.set_vars([(of_m, "l"), (of_v, 0)])
                    b.call(res_var_proc, vc_toks[7])
            b.set_vars([(og_m, "v"), (og_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_UI_BUTTON)
            b.stop_this_script()
        with b.if_((vc_kw.eq("ui_toggle")).and_(vc_ntok >= 5)):
            with b.if_else(vc_ntok >= 6) as (has_l, no_l):
                with has_l:
                    b.call(cargs_proc, 4)
                    b.call(res_var_proc, vc_toks[6])
                with no_l:
                    b.call(cargs_proc, 3)
                    b.set_vars([(od_m, "l"), (od_v, "")])
                    b.call(res_var_proc, vc_toks[5])
            b.set_vars([(oe_m, "v"), (oe_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_UI_TOGGLE)
            b.stop_this_script()
        with b.if_((vc_kw.eq("ui_slider")).and_(vc_ntok >= 8)):
            b.call(cargs_proc, 6)
            b.call(res_var_proc, vc_toks[8])
            b.set_vars([(og_m, "v"), (og_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_UI_SLIDER)
            b.stop_this_script()
        with b.if_((vc_kw.eq("ui_tab")).and_(vc_ntok >= 8)):
            b.call(cargs_proc, 6)
            b.call(res_var_proc, vc_toks[8])
            b.set_vars([(og_m, "v"), (og_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_UI_TAB)
            b.stop_this_script()

        with b.if_(vc_kw.eq("print")):
            _compile_arg(2, oa_m, oa_v)
            with b.if_else(vc_ntok >= 3) as (has_c, no_c):
                with has_c:
                    _compile_arg(3, ob_m, ob_v)
                with no_c:
                    b.set_vars([(ob_m, "l"), (ob_v, 0xD8E0E8)])
            b.call(emit_proc, VM_OP_PRINT)
            b.stop_this_script()
        with b.if_(vc_kw.eq("win_title")):
            _compile_arg(2, oa_m, oa_v)
            b.call(emit_proc, VM_OP_WIN_TITLE)
            b.stop_this_script()
        with b.if_(vc_kw.eq("win_close")):
            b.call(emit_proc, VM_OP_WIN_CLOSE)
            b.stop_this_script()
        with b.if_(vc_kw.eq("exec")):
            _compile_arg(2, oa_m, oa_v)
            b.call(emit_proc, VM_OP_EXEC)
            b.stop_this_script()
        with b.if_(vc_kw.eq("redraw")):
            b.call(emit_proc, VM_OP_REDRAW)
            b.stop_this_script()

        # Array syscalls
        with b.if_(vc_kw.eq("arr_clear")):
            b.call(emit_proc, VM_OP_ARR_CLEAR)
            b.stop_this_script()
        with b.if_(vc_kw.eq("arr_push")):
            _compile_arg(2, oa_m, oa_v)
            b.call(emit_proc, VM_OP_ARR_PUSH)
            b.stop_this_script()
        with b.if_((vc_kw.eq("arr_pop")).and_(vc_ntok >= 2)):
            b.call(res_var_proc, vc_toks[2])
            b.set_vars([(oa_m, "v"), (oa_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_ARR_POP)
            b.stop_this_script()
        with b.if_((vc_kw.eq("arr_get")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            b.call(res_var_proc, vc_toks[3])
            b.set_vars([(ob_m, "v"), (ob_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_ARR_GET)
            b.stop_this_script()
        with b.if_((vc_kw.eq("arr_set")).and_(vc_ntok >= 3)):
            _compile_arg(2, oa_m, oa_v)
            _compile_arg(3, ob_m, ob_v)
            b.call(emit_proc, VM_OP_ARR_SET)
            b.stop_this_script()
        with b.if_((vc_kw.eq("arr_len")).and_(vc_ntok >= 2)):
            b.call(res_var_proc, vc_toks[2])
            b.set_vars([(oa_m, "v"), (oa_v, vc_res_slot)])
            b.call(emit_proc, VM_OP_ARR_LEN)
            b.stop_this_script()
        with b.if_((vc_kw.eq("arr_resize")).and_(vc_ntok >= 2)):
            _compile_arg(2, oa_m, oa_v)
            b.call(emit_proc, VM_OP_ARR_RESIZE)
            b.stop_this_script()
        with b.if_(vc_kw.eq("arr_del")):
            _compile_arg(2, oa_m, oa_v)
            b.call(emit_proc, VM_OP_ARR_DEL)
            b.stop_this_script()

    with b.def_proc(
        "vc_detect_gui",
        ["src"],
        warp=True,
        comment="Pre-scan source to check if it declares 'app ...' without touching process state.",
    ) as (detect_proc, args):
        (src_arg,) = args
        b.set_vars([(vc_is_gui, 0), (vc_len, str_length(src_arg)), (vc_i, 1), (vc_tok, "")])
        with b.repeat_until(vc_i > vc_len):
            b.set_var(vc_ch, letter_of(vc_i, src_arg))
            with b.if_else(vc_ch.eq("\n")) as (nl_y, nl_n):
                with nl_y:
                    with b.if_(vc_tok.eq("app")):
                        b.set_var(vc_is_gui, 1)
                        b.stop_this_script()
                    b.set_var(vc_tok, "")
                with nl_n:
                    with b.if_else(
                        (join("a", vc_ch).eq("a "))
                        .or_(join("a", vc_ch).eq("a\t"))
                        .or_(join("a", vc_ch).eq("a\r"))
                    ) as (ws_y, ws_n):
                        with ws_y:
                            with b.if_(vc_tok.eq("app")):
                                b.set_var(vc_is_gui, 1)
                                b.stop_this_script()
                            with b.if_(vc_tok.ne("")):
                                # Skip rest of line quickly
                                with b.repeat_until(
                                    (vc_i >= vc_len).or_(letter_of(vc_i + 1, src_arg).eq("\n"))
                                ):
                                    b.change_var(vc_i, 1)
                                b.set_var(vc_tok, "")
                        with ws_n:
                            b.set_var(vc_tok, join(vc_tok, vc_ch))
            b.change_var(vc_i, 1)
        with b.if_(vc_tok.eq("app")):
            b.set_var(vc_is_gui, 1)

    with b.def_proc(
        "vm_compile",
        ["src", "pid"],
        warp=True,
        comment="Compile PenScript source into segmented VM_* bytecode lists for pid (0=CLI, 1..4=GUI).",
    ) as (compile_proc, args):
        src_arg, pid_arg = args
        for lst in (
            vm.vname,
            vm.sub_name,
            vm.sub_pc,
            vc_bstk_t,
            vc_bstk_pc,
            vc_bstk_ex,
            vc_cfix_pc,
            vc_cfix_nm,
        ):
            b.delete_all(lst)

        b.set_vars(
            [
                (vc_pid, pid_arg + 0),
                (vc_slot, pid_arg + 1),
                (vc_code_base, (pid_arg + 0) * VM_CODE_STRIDE),
                (vc_var_base, (pid_arg + 0) * VM_VAR_STRIDE),
                (vc_pc_cnt, 0),
            ]
        )

        for sv in SYS_VAR_NAMES:
            b.call(res_var_proc, sv)

        b.replace_item(vm.proc_pc_init, vc_slot, 0)
        b.replace_item(vm.proc_pc_tick, vc_slot, 0)
        b.replace_item(vm.proc_pc_draw, vc_slot, 0)
        b.replace_item(vm.proc_code_len, vc_slot, 0)
        b.replace_item(vm.proc_arr_len, vc_slot, 0)
        b.replace_item(vm.proc_cstk_len, vc_slot, 0)

        b.set_vars(
            [
                (state.vm_app_mode, 0),
                (state.vm_app_title, "App"),
                (state.vm_app_w, 300),
                (state.vm_app_h, 210),
                (vc_len, str_length(src_arg)),
                (vc_i, 1),
                (vc_line, ""),
            ]
        )

        with b.repeat_until(vc_i > vc_len):
            b.set_var(vc_ch, letter_of(vc_i, src_arg))
            with b.if_else(vc_ch.eq("\n")) as (is_nl, not_nl):
                with is_nl:
                    b.call(tok_line_proc, vc_line)
                    b.call(comp_line_proc)
                    b.set_var(vc_line, "")
                with not_nl:
                    b.set_var(vc_line, join(vc_line, vc_ch))
            b.change_var(vc_i, 1)

        with b.if_(vc_line.ne("")):
            b.call(tok_line_proc, vc_line)
            b.call(comp_line_proc)

        # Resolve call targets (already absolute indices into vm.op)
        b.set_vars([(vc_i, 1), (vc_len, vc_cfix_pc.length())])
        with b.repeat_until(vc_i > vc_len):
            b.set_var(vc_j, vm.sub_name.item_num(vc_cfix_nm[vc_i]))
            with b.if_(vc_j > 0):
                b.replace_item(vm.a, vc_cfix_pc[vc_i], vm.sub_pc[vc_j])
            b.change_var(vc_i, 1)

        b.replace_item(vm.proc_code_len, vc_slot, vc_pc_cnt)

        # Cache lifecycle hooks into process descriptor table
        b.set_var(vc_j, vm.sub_name.item_num("init"))
        with b.if_(vc_j > 0):
            b.replace_item(vm.proc_pc_init, vc_slot, vm.sub_pc[vc_j])
        b.set_var(vc_j, vm.sub_name.item_num("tick"))
        with b.if_(vc_j > 0):
            b.replace_item(vm.proc_pc_tick, vc_slot, vm.sub_pc[vc_j])
        b.set_var(vc_j, vm.sub_name.item_num("draw"))
        with b.if_(vc_j > 0):
            b.replace_item(vm.proc_pc_draw, vc_slot, vm.sub_pc[vc_j])

    return CompilerProcs(
        compile_src=compile_proc,
        detect_gui=detect_proc,
        is_gui=vc_is_gui,
    )

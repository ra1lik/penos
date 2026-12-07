"""Installable PenOS console applications: tree (VFS tree) and calc (expression evaluator)."""
from __future__ import annotations

from dataclasses import dataclass

from sb3gen import BlockBuilder, ProcHandle, Sprite, contains, join, letter_of, not_, str_length

from ..config import (
    COL_TERM_ACCENT,
    COL_TERM_GREEN,
    COL_TERM_MUTED,
    COL_TERM_RED,
    COL_TERM_TEXT,
    VFS_OK,
    VFS_OP_GET_PATH,
    VFS_OP_LIST,
    VFS_OP_RESOLVE,
)
from ..shell.shell import _emit_vfs_call
from ..state import ConsoleWriter, OSState


@dataclass
class PkgAppProcs:
    run_tree: ProcHandle
    run_calc: ProcHandle


def build_pkg_apps(
    sp: Sprite, b: BlockBuilder, state: OSState, cw: ConsoleWriter
) -> PkgAppProcs:
    b.set_column("pkg_apps", header_note="REPO APPS: TREE & CALC")

    # tree state (iterative DFS)
    tr_id = sp.add_list("TR_ID")
    tr_pfx = sp.add_list("TR_PFX")
    tr_last = sp.add_list("TR_LAST")
    tr_depth = sp.add_list("TR_DEPTH")
    tr_cur = sp.add_var("tr_cur", 0)
    tr_cpfx = sp.add_var("tr_cpfx", "")
    tr_clast = sp.add_var("tr_clast", 0)
    tr_cdepth = sp.add_var("tr_cdepth", 0)
    tr_dirs = sp.add_var("tr_dirs", 0)
    tr_files = sp.add_var("tr_files", 0)
    tr_k = sp.add_var("tr_k", 0)
    tr_n = sp.add_var("tr_n", 0)
    tr_br = sp.add_var("tr_br", "")
    tr_npfx = sp.add_var("tr_npfx", "")
    tr_col = sp.add_var("tr_col", COL_TERM_TEXT)

    with b.def_proc(
        "app_tree",
        [],
        warp=True,
        comment="Iterative VFS directory tree printer.",
    ) as (tree_proc, _):
        with b.if_else(state.cmd_args.length() >= 2) as (has_p, no_p):
            with has_p:
                _emit_vfs_call(b, state, VFS_OP_RESOLVE, state.sh_cwd_id, state.cmd_args[2])
            with no_p:
                _emit_vfs_call(b, state, VFS_OP_RESOLVE, state.sh_cwd_id, ".")

        with b.if_(state.vfs_res_err.ne(VFS_OK)):
            cw.write("tree: path not found", COL_TERM_RED)
            b.stop_this_script()
        with b.if_(state.vfs_type[state.vfs_res_id].ne("d")):
            cw.write("tree: not a directory", COL_TERM_RED)
            b.stop_this_script()

        b.set_var(tr_cur, state.vfs_res_id)
        _emit_vfs_call(b, state, VFS_OP_GET_PATH, tr_cur)
        cw.write(state.vfs_res_data, COL_TERM_ACCENT)

        b.delete_all(tr_id)
        b.delete_all(tr_pfx)
        b.delete_all(tr_last)
        b.delete_all(tr_depth)
        b.set_vars([(tr_dirs, 0), (tr_files, 0)])

        _emit_vfs_call(b, state, VFS_OP_LIST, tr_cur)
        b.set_var(tr_n, state.vfs_out_ids.length())
        b.set_var(tr_k, tr_n)
        with b.repeat_until(tr_k < 1):
            b.add_to_list(tr_id, state.vfs_out_ids[tr_k])
            b.add_to_list(tr_pfx, "")
            b.add_to_list(tr_last, 0)
            with b.if_(tr_k.eq(tr_n)):
                b.replace_item(tr_last, tr_last.length(), 1)
            b.add_to_list(tr_depth, 1)
            b.change_var(tr_k, -1)

        with b.repeat_until(tr_id.length() <= 0):
            b.set_var(tr_n, tr_id.length())
            b.set_vars(
                [
                    (tr_cur, tr_id[tr_n]),
                    (tr_cpfx, tr_pfx[tr_n]),
                    (tr_clast, tr_last[tr_n]),
                    (tr_cdepth, tr_depth[tr_n]),
                ]
            )
            b.delete_item(tr_id, tr_n)
            b.delete_item(tr_pfx, tr_n)
            b.delete_item(tr_last, tr_n)
            b.delete_item(tr_depth, tr_n)

            with b.if_else(tr_clast.eq(1)) as (last_b, mid_b):
                with last_b:
                    b.set_var(tr_br, "`-- ")
                with mid_b:
                    b.set_var(tr_br, "|-- ")

            with b.if_else(state.vfs_type[tr_cur].eq("d")) as (is_dir, is_file):
                with is_dir:
                    b.change_var(tr_dirs, 1)
                    cw.write(
                        join(tr_cpfx, join(tr_br, join(state.vfs_name[tr_cur], "/"))),
                        COL_TERM_ACCENT,
                    )
                    with b.if_(tr_cdepth < 16):
                        with b.if_else(tr_clast.eq(1)) as (l_p, m_p):
                            with l_p:
                                b.set_var(tr_npfx, join(tr_cpfx, "    "))
                            with m_p:
                                b.set_var(tr_npfx, join(tr_cpfx, "|   "))
                        _emit_vfs_call(b, state, VFS_OP_LIST, tr_cur)
                        b.set_var(tr_n, state.vfs_out_ids.length())
                        b.set_var(tr_k, tr_n)
                        with b.repeat_until(tr_k < 1):
                            b.add_to_list(tr_id, state.vfs_out_ids[tr_k])
                            b.add_to_list(tr_pfx, tr_npfx)
                            b.add_to_list(tr_last, 0)
                            with b.if_(tr_k.eq(tr_n)):
                                b.replace_item(tr_last, tr_last.length(), 1)
                            b.add_to_list(tr_depth, tr_cdepth + 1)
                            b.change_var(tr_k, -1)
                with is_file:
                    b.change_var(tr_files, 1)
                    b.set_var(tr_col, COL_TERM_TEXT)
                    with b.if_(state.vfs_parent[tr_cur].eq(2)):
                        b.set_var(tr_col, COL_TERM_GREEN)
                    cw.write(join(tr_cpfx, join(tr_br, state.vfs_name[tr_cur])), tr_col)

        cw.write(
            join(tr_dirs, join(" directories, ", join(tr_files, " files"))),
            COL_TERM_MUTED,
        )

    # calc state (shunting-yard evaluator)
    cv_stk = sp.add_list("CV_STK")
    co_stk = sp.add_list("CO_STK")
    ca_expr = sp.add_var("ca_expr", "")
    ca_len = sp.add_var("ca_len", 0)
    ca_i = sp.add_var("ca_i", 0)
    ca_ch = sp.add_var("ca_ch", "")
    ca_num = sp.add_var("ca_num", "")
    ca_exp_val = sp.add_var("ca_exp_val", 1)
    ca_err = sp.add_var("ca_err", "")
    ca_op = sp.add_var("ca_op", "")
    ca_a = sp.add_var("ca_a", 0)
    ca_b = sp.add_var("ca_b", 0)
    ca_p = sp.add_var("ca_p", 0)
    ca_tp = sp.add_var("ca_tp", 0)

    with b.def_proc("calc_apply_top", [], warp=True) as (apply_proc, _):
        b.set_var(ca_op, co_stk[co_stk.length()])
        b.delete_item(co_stk, co_stk.length())

        with b.if_(ca_op.eq("u")):
            with b.if_(cv_stk.length() < 1):
                b.set_var(ca_err, "syntax error")
                b.stop_this_script()
            b.replace_item(cv_stk, cv_stk.length(), 0 - cv_stk[cv_stk.length()])
            b.stop_this_script()

        with b.if_(cv_stk.length() < 2):
            b.set_var(ca_err, "syntax error")
            b.stop_this_script()
        b.set_var(ca_b, cv_stk[cv_stk.length()])
        b.delete_item(cv_stk, cv_stk.length())
        b.set_var(ca_a, cv_stk[cv_stk.length()])

        with b.if_(ca_op.eq("+")):
            b.replace_item(cv_stk, cv_stk.length(), ca_a + ca_b)
            b.stop_this_script()
        with b.if_(ca_op.eq("-")):
            b.replace_item(cv_stk, cv_stk.length(), ca_a - ca_b)
            b.stop_this_script()
        with b.if_(ca_op.eq("*")):
            b.replace_item(cv_stk, cv_stk.length(), ca_a * ca_b)
            b.stop_this_script()
        with b.if_(ca_op.eq("/")):
            with b.if_(ca_b.eq(0)):
                b.set_var(ca_err, "division by zero")
                b.stop_this_script()
            b.replace_item(cv_stk, cv_stk.length(), ca_a / ca_b)
            b.stop_this_script()
        with b.if_(ca_op.eq("%")):
            with b.if_(ca_b.eq(0)):
                b.set_var(ca_err, "modulo by zero")
                b.stop_this_script()
            b.replace_item(cv_stk, cv_stk.length(), ca_a % ca_b)
            b.stop_this_script()

    with b.def_proc("calc_prec", ["op"], warp=True) as (prec_proc, args):
        (op_arg,) = args
        with b.if_(op_arg.eq("u")):
            b.set_var(ca_p, 3)
            b.stop_this_script()
        with b.if_((op_arg.eq("*")).or_(op_arg.eq("/")).or_(op_arg.eq("%"))):
            b.set_var(ca_p, 2)
            b.stop_this_script()
        with b.if_((op_arg.eq("+")).or_(op_arg.eq("-"))):
            b.set_var(ca_p, 1)
            b.stop_this_script()
        b.set_var(ca_p, 0)

    with b.def_proc(
        "app_calc",
        [],
        warp=True,
        comment="Arithmetic expression evaluator supporting + - * / % ( ) and unary minus.",
    ) as (calc_proc, _):
        with b.if_(state.cmd_args.length() < 2):
            cw.write("Usage: calc <expr>   e.g. calc (10 + 5) * 3 - 4", COL_TERM_MUTED)
            b.stop_this_script()

        b.set_vars([(ca_expr, ""), (ca_i, 2)])
        with b.repeat_until(ca_i > state.cmd_args.length()):
            b.set_var(ca_expr, join(ca_expr, state.cmd_args[ca_i]))
            b.change_var(ca_i, 1)

        b.delete_all(cv_stk)
        b.delete_all(co_stk)
        b.set_vars([(ca_len, str_length(ca_expr)), (ca_i, 1), (ca_exp_val, 1), (ca_err, "")])

        with b.repeat_until((ca_i > ca_len).or_(ca_err.ne(""))):
            b.set_var(ca_ch, letter_of(ca_i, ca_expr))

            # Whitespace
            with b.if_(ca_ch.eq(" ")):
                b.change_var(ca_i, 1)
            with b.if_(ca_ch.ne(" ")):
                # Number
                with b.if_else(contains("0123456789.", ca_ch)) as (is_num, not_num):
                    with is_num:
                        b.set_var(ca_num, "")
                        with b.repeat_until(
                            (ca_i > ca_len).or_(
                                not_(contains("0123456789.", letter_of(ca_i, ca_expr)))
                            )
                        ):
                            b.set_var(ca_num, join(ca_num, letter_of(ca_i, ca_expr)))
                            b.change_var(ca_i, 1)
                        b.add_to_list(cv_stk, 0 + ca_num)
                        b.set_var(ca_exp_val, 0)
                    with not_num:
                        with b.if_else(ca_ch.eq("(")) as (is_lp, not_lp):
                            with is_lp:
                                b.add_to_list(co_stk, "(")
                                b.set_var(ca_exp_val, 1)
                                b.change_var(ca_i, 1)
                            with not_lp:
                                with b.if_else(ca_ch.eq(")")) as (is_rp, not_rp):
                                    with is_rp:
                                        with b.repeat_until(
                                            (co_stk.length() <= 0)
                                            .or_(co_stk[co_stk.length()].eq("("))
                                            .or_(ca_err.ne(""))
                                        ):
                                            b.call(apply_proc)
                                        with b.if_else(co_stk.length() <= 0) as (miss_lp, pop_lp):
                                            with miss_lp:
                                                b.set_var(ca_err, "mismatched ')'")
                                            with pop_lp:
                                                b.delete_item(co_stk, co_stk.length())
                                                b.set_var(ca_exp_val, 0)
                                                b.change_var(ca_i, 1)
                                    with not_rp:
                                        with b.if_else(contains("+-*/%", ca_ch)) as (is_op, bad_ch):
                                            with is_op:
                                                with b.if_else((ca_ch.eq("-")).and_(ca_exp_val.eq(1))) as (
                                                    unary_m,
                                                    bin_op,
                                                ):
                                                    with unary_m:
                                                        b.add_to_list(co_stk, "u")
                                                        b.change_var(ca_i, 1)
                                                    with bin_op:
                                                        with b.if_else(ca_exp_val.eq(1)) as (
                                                            unexp_op,
                                                            push_bin,
                                                        ):
                                                            with unexp_op:
                                                                b.set_var(ca_err, "unexpected operator")
                                                            with push_bin:
                                                                b.call(prec_proc, ca_ch)
                                                                b.set_var(ca_tp, ca_p)
                                                                with b.repeat_until(
                                                                    (co_stk.length() <= 0)
                                                                    .or_(co_stk[co_stk.length()].eq("("))
                                                                    .or_(ca_err.ne(""))
                                                                ):
                                                                    b.call(prec_proc, co_stk[co_stk.length()])
                                                                    with b.if_else(ca_p >= ca_tp) as (
                                                                        do_app,
                                                                        stop_app,
                                                                    ):
                                                                        with do_app:
                                                                            b.call(apply_proc)
                                                                        with stop_app:
                                                                            b.set_var(ca_err, "__STOP__")
                                                                with b.if_(ca_err.eq("__STOP__")):
                                                                    b.set_var(ca_err, "")
                                                                b.add_to_list(co_stk, ca_ch)
                                                                b.set_var(ca_exp_val, 1)
                                                                b.change_var(ca_i, 1)
                                            with bad_ch:
                                                b.set_var(ca_err, join("unexpected char: ", ca_ch))

        with b.if_((ca_err.eq("")).and_(ca_exp_val.eq(1))):
            b.set_var(ca_err, "unexpected end of expression")

        with b.repeat_until((co_stk.length() <= 0).or_(ca_err.ne(""))):
            with b.if_else(co_stk[co_stk.length()].eq("(")) as (unclosed_p, app_rest):
                with unclosed_p:
                    b.set_var(ca_err, "mismatched '('")
                with app_rest:
                    b.call(apply_proc)

        with b.if_((ca_err.eq("")).and_(cv_stk.length().ne(1))):
            b.set_var(ca_err, "syntax error")

        with b.if_else(ca_err.ne("")) as (has_err, ok_res):
            with has_err:
                cw.write(join("calc: ", ca_err), COL_TERM_RED)
            with ok_res:
                cw.write(join("= ", cv_stk[1]), COL_TERM_GREEN)

    return PkgAppProcs(run_tree=tree_proc, run_calc=calc_proc)

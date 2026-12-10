"""Shell command tokenizer, redirection, history, and builtin commands."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sb3gen import (
    BlockBuilder,
    ProcHandle,
    Sprite,
    VarRef,
    join,
    letter_of,
    not_,
    round_,
    str_length,
)

from ..config import (
    COL_TERM_ACCENT,
    COL_TERM_AMBER,
    COL_TERM_CYAN,
    COL_TERM_GREEN,
    COL_TERM_MUTED,
    COL_TERM_RED,
    COL_TERM_TEXT,
    DIRTY_FULL,
    OS_NAME,
    OS_VERSION,
    VFS_ERR_BUSY,
    VFS_ERR_EXISTS,
    VFS_ERR_INVALID,
    VFS_ERR_IS_DIR,
    VFS_ERR_NOT_DIR,
    VFS_ERR_NOT_FOUND,
    VFS_OK,
    VFS_OP_GET_PATH,
    VFS_OP_LIST,
    VFS_OP_MKDIR,
    VFS_OP_READ,
    VFS_OP_RESOLVE,
    VFS_OP_RM,
    VFS_OP_SNAP_LOAD,
    VFS_OP_SNAP_SAVE,
    VFS_OP_STAT,
    VFS_OP_TOUCH,
    VFS_OP_WRITE,
)
from ..state import ConsoleWriter, OSState


@dataclass
class ShellProcs:
    tokenize: ProcHandle
    execute: ProcHandle
    emit_multiline: ProcHandle
    assoc_lookup: ProcHandle
    apply_snap: ProcHandle
    upsert_conf: ProcHandle


def _emit_vfs_call(
    b: BlockBuilder,
    state: OSState,
    op: int,
    nid: Any = 1,
    path: Any = "",
    data: Any = "",
    mode: Any = 0,
    meta: Any = "",
) -> None:
    b.set_vars(
        [
            (state.vfs_req_op, op),
            (state.vfs_req_id, nid),
            (state.vfs_req_path, path),
            (state.vfs_req_data, data),
            (state.vfs_req_mode, mode),
            (state.vfs_req_meta, meta),
        ]
    )
    b.broadcast_and_wait("vfs:call")


def build_shell_procs(
    sp: Sprite, b: BlockBuilder, state: OSState, cw: ConsoleWriter
) -> ShellProcs:
    b.set_column("shell_parse", header_note="SHELL TOKENIZER, REDIRECTION & MULTILINE STDOUT")

    tk_len = sp.add_var("tk_len", 0)
    tk_i = sp.add_var("tk_i", 0)
    tk_ch = sp.add_var("tk_ch", "")
    tk_tok = sp.add_var("tk_tok", "")
    tk_q = sp.add_var("tk_q", "")
    tk_has = sp.add_var("tk_has", 0)

    ml_len = sp.add_var("ml_len", 0)
    ml_i = sp.add_var("ml_i", 0)
    ml_ch = sp.add_var("ml_ch", "")
    ml_line = sp.add_var("ml_line", "")

    ex_argc = sp.add_var("ex_argc", 0)
    ex_i = sp.add_var("ex_i", 0)
    ex_cmd = sp.add_var("ex_cmd", "")
    ex_ridx = sp.add_var("ex_ridx", 0)
    ex_rtarget = sp.add_var("ex_rtarget", "")
    ex_rmode = sp.add_var("ex_rmode", 0)

    sh_i = sp.add_var("sh_i", 0)
    sh_n = sp.add_var("sh_n", 0)
    sh_s = sp.add_var("sh_s", "")
    sh_arg = sp.add_var("sh_arg", "")
    sh_col = sp.add_var("sh_col", COL_TERM_TEXT)
    as_ext = sp.add_var("as_ext", "")
    as_app = sp.add_var("as_app", "")
    as_line = sp.add_var("as_line", "")
    as_lhs = sp.add_var("as_lhs", "")
    as_rhs = sp.add_var("as_rhs", "")
    as_out = sp.add_var("as_out", "")
    as_found = sp.add_var("as_found", 0)
    as_eq = sp.add_var("as_eq", 0)
    as_ch = sp.add_var("as_ch", "")
    as_i = sp.add_var("as_i", 0)
    as_len = sp.add_var("as_len", 0)
    as_dot = sp.add_var("as_dot", 0)

    with b.def_proc("sh_copy_vm_args", ["start_i"], warp=True) as (copy_vm_args_proc, args):
        (start_i,) = args
        b.delete_all(state.vm_args)
        b.set_var(sh_i, start_i)
        with b.repeat_until(sh_i > ex_argc):
            b.add_to_list(state.vm_args, state.cmd_args[sh_i])
            b.change_var(sh_i, 1)

    with b.def_proc("sh_extract_ext", ["path"], warp=True) as (ext_proc, args):
        (path_arg,) = args
        b.set_vars([(as_ext, ""), (as_len, str_length(path_arg)), (as_i, str_length(path_arg)), (as_dot, 0)])
        with b.repeat_until((as_i < 1).or_(as_dot > 0)):
            b.set_var(as_ch, letter_of(as_i, path_arg))
            with b.if_else(as_ch.eq("/")) as (is_sl, not_sl):
                with is_sl:
                    b.set_var(as_i, 0)
                with not_sl:
                    with b.if_(as_ch.eq(".")):
                        b.set_var(as_dot, as_i)
            b.change_var(as_i, -1)
        with b.if_((as_dot > 0).and_(as_dot < as_len)):
            b.set_var(as_i, as_dot)
            with b.repeat_until(as_i > as_len):
                b.set_var(as_ext, join(as_ext, letter_of(as_i, path_arg)))
                b.change_var(as_i, 1)

    with b.def_proc(
        "sh_assoc_lookup",
        ["path"],
        warp=True,
        comment="Resolve file extension in /etc/assoc.conf and verify handler exists in VFS.",
    ) as (assoc_lookup_proc, args):
        (path_arg,) = args
        b.set_vars([(state.assoc_res_app, ""), (state.assoc_cfg_app, "")])
        b.call(ext_proc, path_arg)
        with b.if_(as_ext.eq("")):
            b.stop_this_script()
        _emit_vfs_call(b, state, VFS_OP_READ, 1, "/etc/assoc.conf")
        with b.if_(state.vfs_res_err.ne(VFS_OK)):
            b.stop_this_script()
        b.set_vars(
            [
                (sh_s, state.vfs_res_data),
                (as_len, str_length(sh_s)),
                (as_i, 1),
                (as_line, ""),
                (as_lhs, ""),
                (as_rhs, ""),
                (as_eq, 0),
            ]
        )
        with b.repeat_until(as_i > as_len + 1):
            with b.if_else(as_i <= as_len) as (has_c, at_eof):
                with has_c:
                    b.set_var(as_ch, letter_of(as_i, sh_s))
                with at_eof:
                    b.set_var(as_ch, "\n")
            with b.if_else(as_ch.eq("\n")) as (eol_y, eol_n):
                with eol_y:
                    with b.if_((as_eq.eq(1)).and_(as_lhs.eq(as_ext)).and_(as_rhs.ne(""))):
                        b.set_var(state.assoc_cfg_app, as_rhs)
                        _emit_vfs_call(b, state, VFS_OP_RESOLVE, 1, as_rhs)
                        with b.if_((state.vfs_res_err.eq(VFS_OK)).and_(state.vfs_type[state.vfs_res_id].eq("f"))):
                            b.set_var(state.assoc_res_app, as_rhs)
                            b.stop_this_script()
                    b.set_vars([(as_line, ""), (as_lhs, ""), (as_rhs, ""), (as_eq, 0)])
                with eol_n:
                    with b.if_(join("a", as_ch).ne("a\r")):
                        with b.if_else((as_eq.eq(0)).and_(as_ch.eq("="))) as (hit_eq, body_c):
                            with hit_eq:
                                b.set_var(as_eq, 1)
                            with body_c:
                                with b.if_else(as_eq.eq(0)) as (in_l, in_r):
                                    with in_l:
                                        b.set_var(as_lhs, join(as_lhs, as_ch))
                                    with in_r:
                                        b.set_var(as_rhs, join(as_rhs, as_ch))
            b.change_var(as_i, 1)

    with b.def_proc(
        "sh_emit_multiline",
        ["text", "color"],
        warp=True,
        comment="Split newline-delimited text into individual cw.write lines.",
    ) as (emit_ml_proc, args):
        text_arg, color_arg = args
        b.set_vars([(ml_len, str_length(text_arg)), (ml_i, 1), (ml_line, "")])
        with b.if_(ml_len <= 0):
            cw.write("", color_arg)
            b.stop_this_script()
        with b.repeat_until(ml_i > ml_len):
            b.set_var(ml_ch, letter_of(ml_i, text_arg))
            with b.if_else(ml_ch.eq("\n")) as (is_nl, not_nl):
                with is_nl:
                    cw.write(ml_line, color_arg)
                    b.set_var(ml_line, "")
                with not_nl:
                    b.set_var(ml_line, join(ml_line, ml_ch))
            b.change_var(ml_i, 1)
        cw.write(ml_line, color_arg)

    with b.def_proc(
        "sh_print_vfs_err",
        ["prefix"],
        warp=True,
        comment="Print human-readable VFS error message for state.vfs_res_err.",
    ) as (vfs_err_proc, args):
        (prefix,) = args
        with b.if_(state.vfs_res_err.eq(VFS_ERR_NOT_FOUND)):
            cw.write(join(prefix, ": no such file or directory"), COL_TERM_RED)
            b.stop_this_script()
        with b.if_(state.vfs_res_err.eq(VFS_ERR_NOT_DIR)):
            cw.write(join(prefix, ": not a directory"), COL_TERM_RED)
            b.stop_this_script()
        with b.if_(state.vfs_res_err.eq(VFS_ERR_EXISTS)):
            cw.write(join(prefix, ": already exists"), COL_TERM_RED)
            b.stop_this_script()
        with b.if_(state.vfs_res_err.eq(VFS_ERR_IS_DIR)):
            cw.write(join(prefix, ": is a directory"), COL_TERM_RED)
            b.stop_this_script()
        with b.if_(state.vfs_res_err.eq(VFS_ERR_BUSY)):
            cw.write(join(prefix, ": cannot remove root or active directory"), COL_TERM_RED)
            b.stop_this_script()
        with b.if_(state.vfs_res_err.eq(VFS_ERR_INVALID)):
            cw.write(join(prefix, ": invalid path"), COL_TERM_RED)
            b.stop_this_script()
        cw.write(join(prefix, ": operation failed"), COL_TERM_RED)

    with b.def_proc("sh_apply_snap", ["raw_snap"], warp=True) as (apply_snap_proc, args):
        (raw_snap,) = args
        _emit_vfs_call(b, state, VFS_OP_SNAP_LOAD, 1, "", raw_snap)
        with b.if_(state.vfs_res_err.ne(VFS_OK)):
            cw.write("[snap] invalid snapshot format", COL_TERM_RED)
            b.stop_this_script()
        b.broadcast_and_wait("cfg:reload")
        b.broadcast_and_wait("pkg:reload")
        b.set_vars([(state.wm_req_op, "refresh_launcher"), (state.wm_req_arg, "")])
        b.broadcast_and_wait("wm:cmd")
        cw.write(join("[snap] restored ", join(state.vfs_res_id, " files")), COL_TERM_GREEN)
        with b.if_(state.snap_wm_env.ne("")):
            b.set_vars(
                [
                    (state.pkg_req_op, "check"),
                    (state.pkg_req_cmd, state.snap_wm_env),
                    (state.pkg_res_found, 0),
                ]
            )
            b.broadcast_and_wait("pkg:run")
            with b.if_(state.pkg_res_found.eq(1)):
                with b.if_((state.os_mode.ne("gui")).or_(state.wm_env.ne(state.snap_wm_env))):
                    b.set_vars([(state.wm_req_op, "startx"), (state.wm_req_arg, state.snap_wm_env)])
                    b.broadcast_and_wait("wm:cmd")
        b.set_vars([(state.os_dirty, DIRTY_FULL), (state.app_dirty_term, DIRTY_FULL)])

    with b.def_proc(
        "sh_tokenize",
        ["line"],
        warp=True,
        comment="Tokenize command line into Stage CMD_ARGS (handles quotes and > / >>).",
    ) as (tok_proc, args):
        (line_arg,) = args
        b.delete_all(state.cmd_args)
        b.set_vars(
            [
                (tk_len, str_length(line_arg)),
                (tk_i, 1),
                (tk_tok, ""),
                (tk_q, ""),
                (tk_has, 0),
            ]
        )
        with b.repeat_until(tk_i > tk_len):
            b.set_var(tk_ch, letter_of(tk_i, line_arg))
            with b.if_else(tk_q.ne("")) as (in_q, out_q):
                with in_q:
                    with b.if_else(tk_ch.eq(tk_q)) as (end_q, add_q):
                        with end_q:
                            b.set_var(tk_q, "")
                        with add_q:
                            b.set_var(tk_tok, join(tk_tok, tk_ch))
                with out_q:
                    with b.if_else(join("a", tk_ch).eq("a ")) as (is_sp, not_sp):
                        with is_sp:
                            with b.if_(tk_has.eq(1)):
                                b.add_to_list(state.cmd_args, tk_tok)
                                b.set_vars([(tk_tok, ""), (tk_has, 0)])
                        with not_sp:
                            with b.if_else((tk_ch.eq('"')).or_(tk_ch.eq("'"))) as (start_q, non_q):
                                with start_q:
                                    b.set_vars([(tk_q, tk_ch), (tk_has, 1)])
                                with non_q:
                                    with b.if_else(tk_ch.eq(">")) as (is_gt, norm_ch):
                                        with is_gt:
                                            with b.if_(tk_has.eq(1)):
                                                b.add_to_list(state.cmd_args, tk_tok)
                                                b.set_vars([(tk_tok, ""), (tk_has, 0)])
                                            with b.if_else(
                                                (tk_i < tk_len).and_(letter_of(tk_i + 1, line_arg).eq(">"))
                                            ) as (is_gg, single_g):
                                                with is_gg:
                                                    b.add_to_list(state.cmd_args, ">>")
                                                    b.change_var(tk_i, 1)
                                                with single_g:
                                                    b.add_to_list(state.cmd_args, ">")
                                        with norm_ch:
                                            b.set_var(tk_tok, join(tk_tok, tk_ch))
                                            b.set_var(tk_has, 1)
            b.change_var(tk_i, 1)

        with b.if_(tk_has.eq(1)):
            b.add_to_list(state.cmd_args, tk_tok)

    b.set_column("shell_cmds", header_note="SHELL BUILTIN COMMAND DISPATCHER")

    with b.def_proc("sh_upsert_conf", ["path", "delim", "key", "new_line", "meta"], warp=True) as (upsert_conf_proc, args):
        c_path, c_delim, c_key, c_new_line, c_meta = args
        _emit_vfs_call(b, state, VFS_OP_READ, 1, c_path)
        b.set_var(sh_s, "")
        with b.if_(state.vfs_res_err.eq(VFS_OK)):
            b.set_var(sh_s, state.vfs_res_data)
        b.set_vars([(as_len, str_length(sh_s)), (as_i, 1), (as_line, ""), (as_lhs, ""), (as_eq, 0), (as_out, ""), (as_found, 0)])
        with b.repeat_until(as_i > as_len + 1):
            with b.if_else(as_i <= as_len) as (has_c, at_eof):
                with has_c:
                    b.set_var(as_ch, letter_of(as_i, sh_s))
                with at_eof:
                    b.set_var(as_ch, "\n")
            with b.if_else(join("a", as_ch).eq("a\n")) as (eol_y, eol_n):
                with eol_y:
                    with b.if_(join("a", as_line).ne("a")):
                        with b.if_((as_eq.eq(1)).and_(join("a", as_lhs).eq(join("a", c_key)))):
                            b.set_var(as_line, c_new_line)
                            b.set_var(as_found, 1)
                        with b.if_else(join("a", as_out).eq("a")) as (o_f, o_n):
                            with o_f:
                                b.set_var(as_out, as_line)
                            with o_n:
                                b.set_var(as_out, join(as_out, join("\n", as_line)))
                    b.set_vars([(as_line, ""), (as_lhs, ""), (as_eq, 0)])
                with eol_n:
                    with b.if_(join("a", as_ch).ne("a\r")):
                        b.set_var(as_line, join(as_line, as_ch))
                        with b.if_else((as_eq.eq(0)).and_(join("a", as_ch).eq(join("a", c_delim)))) as (hit_eq, body_c):
                            with hit_eq:
                                b.set_var(as_eq, 1)
                            with body_c:
                                with b.if_(as_eq.eq(0)):
                                    b.set_var(as_lhs, join(as_lhs, as_ch))
            b.change_var(as_i, 1)
        with b.if_(as_found.eq(0)):
            b.set_var(as_line, c_new_line)
            with b.if_else(join("a", as_out).eq("a")) as (o_f2, o_n2):
                with o_f2:
                    b.set_var(as_out, as_line)
                with o_n2:
                    b.set_var(as_out, join(as_out, join("\n", as_line)))
        _emit_vfs_call(b, state, VFS_OP_WRITE, 1, c_path, as_out, 0, c_meta)

    with b.def_proc("sh_run_with_arg", ["app_path", "file_arg"], warp=True) as (run_arg_proc, args):
        r_app, r_arg = args
        _emit_vfs_call(b, state, VFS_OP_RESOLVE, state.sh_cwd_id, r_arg)
        with b.if_else(state.vfs_res_err.eq(VFS_OK)) as (ok_r, no_r):
            with ok_r:
                _emit_vfs_call(b, state, VFS_OP_GET_PATH, state.vfs_res_id)
                b.set_var(sh_s, state.vfs_res_data)
            with no_r:
                b.set_var(sh_s, r_arg)
        b.delete_all(state.vm_args)
        b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, r_app), (state.vm_req_arg, sh_s)])
        b.broadcast_and_wait("vm:cmd")

    with b.def_proc(
        "sh_dispatch",
        ["cmd"],
        warp=True,
        comment="Dispatch a parsed shell command or installed /bin package.",
    ) as (dispatch_proc, args):
        (cmd,) = args
        b.set_var(ex_argc, state.cmd_args.length())

        # help
        with b.if_(cmd.eq("help")):
            cw.write("Builtins: help clear pwd ls cd mkdir touch rm cat echo", COL_TERM_CYAN)
            cw.write("          uname sysinfo pkg startx files edit import export run", COL_TERM_CYAN)
            cw.write("          assoc open snap cfg clip install tty mono", COL_TERM_CYAN)
            cw.write("Tips: Shift+Enter to paste, '>' or '>>' to redirect,", COL_TERM_MUTED)
            cw.write("      Up/Down history, Shift+Up/Down scroll, 'pkg list'.", COL_TERM_MUTED)
            b.stop_this_script()

        # clear
        with b.if_(cmd.eq("clear")):
            b.delete_all(state.tty_lines)
            b.delete_all(state.tty_colors)
            b.set_var(state.tty_scroll, 0)
            b.stop_this_script()

        # pwd
        with b.if_(cmd.eq("pwd")):
            cw.write(state.sh_cwd_path, COL_TERM_TEXT)
            b.stop_this_script()

        # echo
        with b.if_(cmd.eq("echo")):
            b.set_vars([(sh_s, ""), (sh_i, 2)])
            with b.repeat_until(sh_i > ex_argc):
                with b.if_else(sh_i.eq(2)) as (first_a, next_a):
                    with first_a:
                        b.set_var(sh_s, state.cmd_args[sh_i])
                    with next_a:
                        b.set_var(sh_s, join(sh_s, join(" ", state.cmd_args[sh_i])))
                b.change_var(sh_i, 1)
            cw.write(sh_s, COL_TERM_TEXT)
            b.stop_this_script()

        # ls [path]
        with b.if_(cmd.eq("ls")):
            with b.if_else(ex_argc >= 2) as (has_arg, no_arg):
                with has_arg:
                    _emit_vfs_call(b, state, VFS_OP_RESOLVE, state.sh_cwd_id, state.cmd_args[2])
                    with b.if_(state.vfs_res_err.ne(VFS_OK)):
                        b.call(vfs_err_proc, join("ls: ", state.cmd_args[2]))
                        b.stop_this_script()
                    b.set_var(sh_i, state.vfs_res_id)
                with no_arg:
                    b.set_var(sh_i, state.sh_cwd_id)

            with b.if_(state.vfs_type[sh_i].eq("f")):
                cw.write(state.vfs_name[sh_i], COL_TERM_TEXT)
                b.stop_this_script()

            _emit_vfs_call(b, state, VFS_OP_LIST, sh_i)
            b.set_vars([(sh_n, state.vfs_out_names.length()), (sh_i, 1)])
            with b.if_(sh_n <= 0):
                cw.write("(empty)", COL_TERM_MUTED)
                b.stop_this_script()

            with b.repeat_until(sh_i > sh_n):
                with b.if_else(state.vfs_out_types[sh_i].eq("d")) as (is_dir, is_file):
                    with is_dir:
                        cw.write(join(state.vfs_out_names[sh_i], "/"), COL_TERM_ACCENT)
                    with is_file:
                        b.set_var(sh_col, COL_TERM_TEXT)
                        with b.if_(state.vfs_parent[state.vfs_out_ids[sh_i]].eq(2)):
                            b.set_var(sh_col, COL_TERM_GREEN)
                        cw.write(state.vfs_out_names[sh_i], sh_col)
                b.change_var(sh_i, 1)
            b.stop_this_script()

        # cd [path]
        with b.if_(cmd.eq("cd")):
            with b.if_else(ex_argc >= 2) as (cd_arg, cd_home):
                with cd_arg:
                    b.set_var(sh_arg, state.cmd_args[2])
                with cd_home:
                    b.set_var(sh_arg, "/home/user")
            _emit_vfs_call(b, state, VFS_OP_RESOLVE, state.sh_cwd_id, sh_arg)
            with b.if_(state.vfs_res_err.ne(VFS_OK)):
                b.call(vfs_err_proc, join("cd: ", sh_arg))
                b.stop_this_script()
            with b.if_(state.vfs_type[state.vfs_res_id].ne("d")):
                cw.write(join("cd: ", join(sh_arg, ": not a directory")), COL_TERM_RED)
                b.stop_this_script()
            b.set_var(state.sh_cwd_id, state.vfs_res_id)
            _emit_vfs_call(b, state, VFS_OP_GET_PATH, state.sh_cwd_id)
            b.set_var(state.sh_cwd_path, state.vfs_res_data)
            b.stop_this_script()

        # mkdir <path>
        with b.if_(cmd.eq("mkdir")):
            with b.if_(ex_argc < 2):
                cw.write("mkdir: missing operand", COL_TERM_RED)
                b.stop_this_script()
            _emit_vfs_call(b, state, VFS_OP_MKDIR, state.sh_cwd_id, state.cmd_args[2])
            with b.if_(state.vfs_res_err.ne(VFS_OK)):
                b.call(vfs_err_proc, join("mkdir: ", state.cmd_args[2]))
            b.stop_this_script()

        # touch <path>
        with b.if_(cmd.eq("touch")):
            with b.if_(ex_argc < 2):
                cw.write("touch: missing file operand", COL_TERM_RED)
                b.stop_this_script()
            _emit_vfs_call(b, state, VFS_OP_TOUCH, state.sh_cwd_id, state.cmd_args[2])
            with b.if_(state.vfs_res_err.ne(VFS_OK)):
                b.call(vfs_err_proc, join("touch: ", state.cmd_args[2]))
            b.stop_this_script()

        # rm [-r|-rf] <path>
        with b.if_(cmd.eq("rm")):
            b.set_var(sh_i, 2)
            with b.repeat_until(sh_i > ex_argc):
                b.set_var(sh_arg, state.cmd_args[sh_i])
                with b.if_((sh_arg.ne("-r")).and_(sh_arg.ne("-rf")).and_(sh_arg.ne("-f"))):
                    _emit_vfs_call(b, state, VFS_OP_RM, state.sh_cwd_id, sh_arg)
                    with b.if_(state.vfs_res_err.ne(VFS_OK)):
                        b.call(vfs_err_proc, join("rm: ", sh_arg))
                    b.stop_this_script()
                b.change_var(sh_i, 1)
            cw.write("rm: missing operand", COL_TERM_RED)
            b.stop_this_script()

        # cat <path>
        with b.if_(cmd.eq("cat")):
            with b.if_(ex_argc < 2):
                cw.write("cat: missing file operand", COL_TERM_RED)
                b.stop_this_script()
            _emit_vfs_call(b, state, VFS_OP_READ, state.sh_cwd_id, state.cmd_args[2])
            with b.if_(state.vfs_res_err.ne(VFS_OK)):
                b.call(vfs_err_proc, join("cat: ", state.cmd_args[2]))
                b.stop_this_script()
            b.call(emit_ml_proc, state.vfs_res_data, COL_TERM_TEXT)
            b.stop_this_script()

        # uname / sysinfo
        with b.if_((cmd.eq("uname")).or_(cmd.eq("sysinfo"))):
            _emit_vfs_call(b, state, VFS_OP_STAT)
            cw.write(f"{OS_NAME} {OS_VERSION} (scratch3-pen)", COL_TERM_CYAN)
            cw.write(
                join(
                    "Display: 640x360 | FPS: ",
                    join(
                        state.os_fps,
                        join(
                            " | dt: ",
                            join(round_(state.os_dt * 10000) / 10, " ms"),
                        ),
                    ),
                ),
                COL_TERM_TEXT,
            )
            cw.write(
                join(
                    "VFS: ",
                    join(
                        state.vfs_stat_dirs,
                        join(
                            " dirs, ",
                            join(
                                state.vfs_stat_files,
                                join(" files, ", join(state.vfs_stat_bytes, " B")),
                            ),
                        ),
                    ),
                ),
                COL_TERM_TEXT,
            )
            cw.write(
                join(
                    "Uptime: ",
                    join(
                        round_(state.os_now * 10) / 10,
                        join(" s | Packages installed: ", state.pkg_installed_count),
                    ),
                ),
                COL_TERM_MUTED,
            )
            b.stop_this_script()

        # startx [tilewm|desktop]
        with b.if_(cmd.eq("startx")):
            with b.if_else(ex_argc < 2) as (sx_def, sx_arg):
                with sx_def:
                    b.set_var(sh_arg, state.cfg_default_wm)
                    with b.if_((sh_arg.ne("tilewm")).and_(sh_arg.ne("desktop"))):
                        b.set_var(sh_arg, "desktop")
                with sx_arg:
                    b.set_var(sh_arg, state.cmd_args[2])
            with b.if_((sh_arg.ne("tilewm")).and_(sh_arg.ne("desktop"))):
                cw.write(join("startx: unknown environment: ", sh_arg), COL_TERM_RED)
                cw.write("Available: tilewm, desktop", COL_TERM_MUTED)
                b.stop_this_script()
            b.set_vars(
                [
                    (state.pkg_req_op, "check"),
                    (state.pkg_req_cmd, sh_arg),
                    (state.pkg_res_found, 0),
                ]
            )
            b.broadcast_and_wait("pkg:run")
            with b.if_(state.pkg_res_found.eq(0)):
                cw.write(
                    join("startx: ", join(sh_arg, " is not installed")),
                    COL_TERM_RED,
                )
                cw.write(join("Run: pkg install ", sh_arg), COL_TERM_MUTED)
                b.stop_this_script()
            b.set_vars([(state.wm_req_op, "startx"), (state.wm_req_arg, sh_arg)])
            b.broadcast_and_wait("wm:cmd")
            b.stop_this_script()

        # files / fm (graphical file manager via /bin/files.ps)
        with b.if_((cmd.eq("files")).or_(cmd.eq("fm"))):
            with b.if_else(state.os_mode.eq("gui")) as (in_gui, in_tty):
                with in_gui:
                    b.delete_all(state.vm_args)
                    b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, "/bin/files.ps"), (state.vm_req_arg, "")])
                    b.broadcast_and_wait("vm:cmd")
                with in_tty:
                    cw.write(
                        "files: GUI app - start a session with 'startx tilewm' or 'startx desktop'",
                        COL_TERM_MUTED,
                    )
            b.stop_this_script()

        # install (opens PENOS_PKG1 installer dialog)
        with b.if_(cmd.eq("install")):
            b.set_var(state.app_install_pending, 1)
            b.stop_this_script()

        # import <path>
        with b.if_(cmd.eq("import")):
            with b.if_(ex_argc < 2):
                cw.write("Usage: import <path>", COL_TERM_CYAN)
                b.stop_this_script()
            b.set_vars(
                [
                    (state.imp_dir, state.sh_cwd_path),
                    (state.imp_path, state.cmd_args[2]),
                    (state.imp_pending, 1),
                ]
            )
            b.stop_this_script()

        # export <path|close>
        with b.if_(cmd.eq("export")):
            with b.if_(ex_argc < 2):
                cw.write("Usage: export <path> | export close", COL_TERM_CYAN)
                b.stop_this_script()
            b.set_var(sh_arg, state.cmd_args[2])
            with b.if_((sh_arg.eq("close")).or_(sh_arg.eq("hide"))):
                b.broadcast_and_wait("os:export_close")
                cw.write("[export] closed", COL_TERM_MUTED)
                b.stop_this_script()
            _emit_vfs_call(b, state, VFS_OP_READ, state.sh_cwd_id, sh_arg)
            with b.if_(state.vfs_res_err.ne(VFS_OK)):
                b.call(vfs_err_proc, join("export: ", sh_arg))
                b.stop_this_script()
            b.set_vars([(state.exp_title, sh_arg), (state.exp_data, state.vfs_res_data)])
            b.broadcast_and_wait("os:export")
            b.stop_this_script()

        # assoc [.ext [/bin/app.ps]]
        with b.if_(cmd.eq("assoc")):
            with b.if_(ex_argc.eq(1)):
                _emit_vfs_call(b, state, VFS_OP_READ, 1, "/etc/assoc.conf")
                with b.if_else((state.vfs_res_err.eq(VFS_OK)).and_(state.vfs_res_data.ne(""))) as (has_a, no_a):
                    with has_a:
                        b.call(emit_ml_proc, state.vfs_res_data, COL_TERM_TEXT)
                    with no_a:
                        cw.write("(no associations)", COL_TERM_MUTED)
                b.stop_this_script()

            b.set_var(as_ext, state.cmd_args[2])
            with b.if_(letter_of(1, as_ext).ne(".")):
                b.set_var(as_ext, join(".", as_ext))

            with b.if_(ex_argc.eq(2)):
                b.call(assoc_lookup_proc, join("file", as_ext))
                with b.if_else(state.assoc_res_app.ne("")) as (f_ok, f_no):
                    with f_ok:
                        cw.write(join(as_ext, join("=", state.assoc_res_app)), COL_TERM_TEXT)
                    with f_no:
                        with b.if_else(state.assoc_cfg_app.ne("")) as (f_cfg, f_none):
                            with f_cfg:
                                cw.write(join(as_ext, join("=", join(state.assoc_cfg_app, " (missing)"))), COL_TERM_AMBER)
                            with f_none:
                                cw.write(join("assoc: no handler for ", as_ext), COL_TERM_MUTED)
                b.stop_this_script()

            b.set_var(as_app, state.cmd_args[3])
            b.call(upsert_conf_proc, "/etc/assoc.conf", "=", as_ext, join(as_ext, join("=", as_app)), "sys")
            cw.write(join("assoc: ", join(as_ext, join("=", as_app))), COL_TERM_GREEN)
            b.stop_this_script()

        # open <path>
        with b.if_(cmd.eq("open")):
            with b.if_(ex_argc < 2):
                cw.write("Usage: open <path>", COL_TERM_CYAN)
                b.stop_this_script()
            b.set_var(sh_arg, state.cmd_args[2])
            b.set_var(sh_n, str_length(sh_arg))
            with b.if_(
                (sh_n >= 3)
                .and_(letter_of(sh_n - 2, sh_arg).eq("."))
                .and_(letter_of(sh_n - 1, sh_arg).eq("p"))
                .and_(letter_of(sh_n, sh_arg).eq("s"))
            ):
                b.call(copy_vm_args_proc, 3)
                b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, sh_arg), (state.vm_req_arg, "")])
                b.broadcast_and_wait("vm:cmd")
                b.stop_this_script()
            b.call(assoc_lookup_proc, sh_arg)
            with b.if_(state.assoc_res_app.ne("")):
                b.call(run_arg_proc, state.assoc_res_app, sh_arg)
                b.stop_this_script()
            with b.if_(state.assoc_cfg_app.ne("")):
                cw.write(join("open: ", join(state.assoc_cfg_app, " not installed in VFS")), COL_TERM_RED)
                b.stop_this_script()
            b.call(run_arg_proc, "/bin/editor.ps", sh_arg)
            b.stop_this_script()

        # run <path> [args...]
        with b.if_(cmd.eq("run")):
            with b.if_(ex_argc < 2):
                cw.write("Usage: run <script.ps|file> [args...]", COL_TERM_CYAN)
                b.stop_this_script()
            b.set_var(sh_arg, state.cmd_args[2])
            b.set_var(sh_n, str_length(sh_arg))
            with b.if_(
                (ex_argc.eq(2)).and_(
                    not_(
                        (sh_n >= 3)
                        .and_(letter_of(sh_n - 2, sh_arg).eq("."))
                        .and_(letter_of(sh_n - 1, sh_arg).eq("p"))
                        .and_(letter_of(sh_n, sh_arg).eq("s"))
                    )
                )
            ):
                b.call(assoc_lookup_proc, sh_arg)
                with b.if_(state.assoc_res_app.ne("")):
                    b.call(run_arg_proc, state.assoc_res_app, sh_arg)
                    b.stop_this_script()
                with b.if_(state.assoc_cfg_app.ne("")):
                    cw.write(join("run: ", join(state.assoc_cfg_app, " not installed in VFS")), COL_TERM_RED)
                    b.stop_this_script()
            b.call(copy_vm_args_proc, 3)
            b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, sh_arg), (state.vm_req_arg, "")])
            b.broadcast_and_wait("vm:cmd")
            b.stop_this_script()

        # edit [path]
        with b.if_(cmd.eq("edit")):
            with b.if_else(ex_argc >= 2) as (has_ep, no_ep):
                with has_ep:
                    b.call(run_arg_proc, "/bin/editor.ps", state.cmd_args[2])
                with no_ep:
                    b.call(run_arg_proc, "/bin/editor.ps", "/home/user/untitled.txt")
            b.stop_this_script()

        # pkg
        with b.if_(cmd.eq("pkg")):
            b.set_vars([(state.pkg_req_op, "pkg"), (state.pkg_req_cmd, "pkg")])
            b.broadcast_and_wait("pkg:run")
            b.stop_this_script()

        # snap <save|load>
        with b.if_(cmd.eq("snap")):
            with b.if_(ex_argc < 2):
                cw.write("Usage: snap <save|load>", COL_TERM_CYAN)
                b.stop_this_script()
            b.set_var(sh_arg, state.cmd_args[2])
            with b.if_(sh_arg.eq("save")):
                _emit_vfs_call(b, state, VFS_OP_SNAP_SAVE)
                b.set_vars([(state.exp_title, "VFS Snapshot"), (state.exp_data, state.vfs_res_data)])
                b.broadcast_and_wait("os:export")
                cw.write(
                    join(
                        "[snap] saved ",
                        join(
                            state.vfs_res_id,
                            join(" files (", join(str_length(state.vfs_res_data), " B)")),
                        ),
                    ),
                    COL_TERM_GREEN,
                )
                b.stop_this_script()
            with b.if_(sh_arg.eq("load")):
                with b.if_else(ex_argc >= 3) as (sn_inline, sn_ask):
                    with sn_inline:
                        b.call(apply_snap_proc, state.cmd_args[3])
                    with sn_ask:
                        b.set_var(state.snap_pending, 1)
                b.stop_this_script()
            cw.write("Usage: snap <save|load>", COL_TERM_CYAN)
            b.stop_this_script()

        # cfg [list|get <k>|set <k> <v>|reload|reset]
        with b.if_(cmd.eq("cfg")):
            with b.if_((ex_argc.eq(1)).or_(state.cmd_args[2].eq("list"))):
                for k_name, st_var in (
                    ("theme", state.cfg_theme),
                    ("accent", state.cfg_accent),
                    ("wallpaper", state.cfg_wallpaper),
                    ("anim_scale", state.cfg_anim_scale),
                    ("show_fps", state.cfg_show_fps),
                    ("win_radius", state.cfg_win_radius),
                    ("win_shadow", state.cfg_win_shadow),
                    ("bg_grid", state.cfg_bg_grid),
                    ("dock_compact", state.cfg_dock_compact),
                    ("show_tty", state.cfg_show_tty),
                    ("dblclick_ms", state.cfg_dblclick_ms),
                    ("cursor_blink", state.cfg_cursor_blink),
                    ("default_wm", state.cfg_default_wm),
                    ("tty_mono", state.cfg_tty_mono),
                ):
                    cw.write(join(f"{k_name}=", st_var), COL_TERM_TEXT)
                b.stop_this_script()
            b.set_var(sh_arg, state.cmd_args[2])
            with b.if_(sh_arg.eq("get")):
                with b.if_(ex_argc < 3):
                    cw.write("Usage: cfg get <key>", COL_TERM_CYAN)
                    b.stop_this_script()
                b.set_vars([(state.cfg_req_op, "get"), (state.cfg_req_key, state.cmd_args[3])])
                b.broadcast_and_wait("cfg:call")
                with b.if_else(state.cfg_res_err.eq(0)) as (cg_ok, cg_no):
                    with cg_ok:
                        cw.write(state.cfg_res_val, COL_TERM_TEXT)
                    with cg_no:
                        cw.write(join("cfg: unknown key: ", state.cmd_args[3]), COL_TERM_RED)
                b.stop_this_script()
            with b.if_(sh_arg.eq("set")):
                with b.if_(ex_argc < 3):
                    cw.write("Usage: cfg set <key> <val>", COL_TERM_CYAN)
                    b.stop_this_script()
                b.set_var(sh_s, "")
                with b.if_(ex_argc >= 4):
                    b.set_var(sh_s, state.cmd_args[4])
                b.set_vars(
                    [
                        (state.cfg_req_op, "set"),
                        (state.cfg_req_key, state.cmd_args[3]),
                        (state.cfg_req_val, sh_s),
                    ]
                )
                b.broadcast_and_wait("cfg:call")
                with b.if_else(state.cfg_res_err.eq(0)) as (cs_ok, cs_no):
                    with cs_ok:
                        cw.write(join("cfg: ", join(state.cmd_args[3], join("=", sh_s))), COL_TERM_GREEN)
                    with cs_no:
                        cw.write(join("cfg: invalid key/value: ", state.cmd_args[3]), COL_TERM_RED)
                b.stop_this_script()
            with b.if_(sh_arg.eq("reload")):
                b.set_var(state.cfg_req_op, "reload")
                b.broadcast_and_wait("cfg:call")
                cw.write("cfg: reloaded /etc/settings.cfg", COL_TERM_GREEN)
                b.stop_this_script()
            with b.if_(sh_arg.eq("reset")):
                b.set_var(state.cfg_req_op, "reset")
                b.broadcast_and_wait("cfg:call")
                cw.write("cfg: reset to defaults", COL_TERM_GREEN)
                b.stop_this_script()
            cw.write("Usage: cfg <list|get|set|reload|reset>", COL_TERM_CYAN)
            b.stop_this_script()

        # clip [get|set <text...>]
        with b.if_(cmd.eq("clip")):
            with b.if_((ex_argc.eq(1)).or_(state.cmd_args[2].eq("get"))):
                with b.if_else(state.sys_clipboard.ne("")) as (cl_has, cl_emp):
                    with cl_has:
                        b.call(emit_ml_proc, state.sys_clipboard, COL_TERM_TEXT)
                    with cl_emp:
                        with b.if_(state.sh_redir_mode.eq(0)):
                            cw.write("(clipboard empty)", COL_TERM_MUTED)
                b.stop_this_script()
            with b.if_(state.cmd_args[2].eq("set")):
                b.set_vars([(sh_s, ""), (sh_i, 3)])
                with b.repeat_until(sh_i > ex_argc):
                    with b.if_else(sh_i.eq(3)) as (cl_f, cl_n):
                        with cl_f:
                            b.set_var(sh_s, state.cmd_args[sh_i])
                        with cl_n:
                            b.set_var(sh_s, join(sh_s, join(" ", state.cmd_args[sh_i])))
                    b.change_var(sh_i, 1)
                b.set_vars([(state.sys_clipboard, sh_s), (state.os_clipboard, sh_s)])
                cw.write(join("clip: set (", join(str_length(sh_s), " B)")), COL_TERM_GREEN)
                b.stop_this_script()
            cw.write("Usage: clip <get|set <text>>", COL_TERM_CYAN)
            b.stop_this_script()

        # tty mono <on|off|1|0> / mono <on|off|1|0>
        with b.if_((cmd.eq("tty")).or_(cmd.eq("mono"))):
            b.set_var(sh_arg, "")
            with b.if_else(cmd.eq("tty")) as (is_tty_c, is_mono_c):
                with is_tty_c:
                    with b.if_((ex_argc >= 3).and_(state.cmd_args[2].eq("mono"))):
                        b.set_var(sh_arg, state.cmd_args[3])
                with is_mono_c:
                    with b.if_(ex_argc >= 2):
                        b.set_var(sh_arg, state.cmd_args[2])
            with b.if_((sh_arg.eq("on")).or_(sh_arg.eq("1")).or_(sh_arg.eq("true"))):
                b.set_vars([(state.cfg_req_op, "set"), (state.cfg_req_key, "tty_mono"), (state.cfg_req_val, "1")])
                b.broadcast_and_wait("cfg:call")
                cw.write("tty: mono on", COL_TERM_GREEN)
                b.stop_this_script()
            with b.if_((sh_arg.eq("off")).or_(sh_arg.eq("0")).or_(sh_arg.eq("false"))):
                b.set_vars([(state.cfg_req_op, "set"), (state.cfg_req_key, "tty_mono"), (state.cfg_req_val, "0")])
                b.broadcast_and_wait("cfg:call")
                cw.write("tty: mono off", COL_TERM_GREEN)
                b.stop_this_script()
            cw.write("Usage: tty mono <on|off>", COL_TERM_CYAN)
            b.stop_this_script()

        # Installed /bin/<cmd> lookup (pkg binary or user script)
        _emit_vfs_call(b, state, VFS_OP_RESOLVE, 1, join("/bin/", cmd))
        with b.if_((state.vfs_res_err.eq(VFS_OK)).and_(state.vfs_type[state.vfs_res_id].eq("f"))):
            b.set_vars([(state.pkg_req_op, "exec"), (state.pkg_req_cmd, cmd), (state.pkg_res_found, 0)])
            b.broadcast_and_wait("pkg:run")
            with b.if_(state.pkg_res_found.eq(0)):
                b.call(copy_vm_args_proc, 2)
                b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, join("/bin/", cmd)), (state.vm_req_arg, "")])
                b.broadcast_and_wait("vm:cmd")
            b.stop_this_script()

        # Installed /bin/<cmd>.ps lookup (PenScript / PenPy app)
        _emit_vfs_call(b, state, VFS_OP_RESOLVE, 1, join("/bin/", join(cmd, ".ps")))
        with b.if_((state.vfs_res_err.eq(VFS_OK)).and_(state.vfs_type[state.vfs_res_id].eq("f"))):
            b.call(copy_vm_args_proc, 2)
            b.set_vars(
                [
                    (state.vm_req_op, "run_file"),
                    (state.vm_req_path, join("/bin/", join(cmd, ".ps"))),
                    (state.vm_req_arg, ""),
                ]
            )
            b.broadcast_and_wait("vm:cmd")
            b.stop_this_script()

        # Direct .ps script or associated file execution (e.g. bounce.ps or drawing.vec)
        _emit_vfs_call(b, state, VFS_OP_RESOLVE, state.sh_cwd_id, cmd)
        with b.if_((state.vfs_res_err.eq(VFS_OK)).and_(state.vfs_type[state.vfs_res_id].eq("f"))):
            b.set_var(sh_n, str_length(cmd))
            with b.if_(
                (sh_n >= 3)
                .and_(letter_of(sh_n - 2, cmd).eq("."))
                .and_(letter_of(sh_n - 1, cmd).eq("p"))
                .and_(letter_of(sh_n, cmd).eq("s"))
            ):
                b.call(copy_vm_args_proc, 2)
                b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, cmd), (state.vm_req_arg, "")])
                b.broadcast_and_wait("vm:cmd")
                b.stop_this_script()
            b.call(assoc_lookup_proc, cmd)
            with b.if_(state.assoc_res_app.ne("")):
                _emit_vfs_call(b, state, VFS_OP_GET_PATH, state.vfs_res_id)
                b.delete_all(state.vm_args)
                b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, state.assoc_res_app), (state.vm_req_arg, state.vfs_res_data)])
                b.broadcast_and_wait("vm:cmd")
                b.stop_this_script()
            with b.if_(state.assoc_cfg_app.ne("")):
                cw.write(join("sh: ", join(state.assoc_cfg_app, " not installed in VFS")), COL_TERM_RED)
                b.stop_this_script()

        cw.write(join("sh: ", join(cmd, ": command not found")), COL_TERM_RED)

    with b.def_proc(
        "sh_execute",
        ["line"],
        warp=True,
        comment="Parse line, handle > / >> output redirection, and run command.",
    ) as (exec_proc, args):
        (line_arg,) = args
        b.call(tok_proc, line_arg)
        b.set_var(ex_argc, state.cmd_args.length())
        with b.if_(ex_argc <= 0):
            b.stop_this_script()

        b.set_vars([(ex_ridx, 0), (ex_rmode, 0), (ex_i, 1)])
        with b.repeat_until(ex_i > ex_argc):
            with b.if_((state.cmd_args[ex_i].eq(">")).or_(state.cmd_args[ex_i].eq(">>"))):
                b.set_var(ex_ridx, ex_i)
                with b.if_else(state.cmd_args[ex_i].eq(">>")) as (is_app, is_ovw):
                    with is_app:
                        b.set_var(ex_rmode, 2)
                    with is_ovw:
                        b.set_var(ex_rmode, 1)
                b.set_var(ex_i, ex_argc + 1)
            b.change_var(ex_i, 1)

        with b.if_(ex_ridx > 0):
            with b.if_(ex_ridx >= ex_argc):
                cw.write("sh: syntax error: expected filename after redirect", COL_TERM_RED)
                b.stop_this_script()
            b.set_var(ex_rtarget, state.cmd_args[ex_ridx + 1])
            b.set_vars([(state.sh_redir_mode, ex_rmode), (state.sh_redir_buf, "")])
            with b.repeat_until(state.cmd_args.length() < ex_ridx):
                b.delete_item(state.cmd_args, state.cmd_args.length())

        with b.if_(state.cmd_args.length() <= 0):
            b.set_var(state.sh_redir_mode, 0)
            b.stop_this_script()

        b.set_var(ex_cmd, state.cmd_args[1])
        b.call(dispatch_proc, ex_cmd)

        with b.if_(state.sh_redir_mode > 0):
            b.set_var(ex_rmode, state.sh_redir_mode - 1)
            b.set_var(state.sh_redir_mode, 0)
            _emit_vfs_call(
                b,
                state,
                VFS_OP_WRITE,
                state.sh_cwd_id,
                ex_rtarget,
                state.sh_redir_buf,
                ex_rmode,
                "user",
            )
            b.set_var(state.sh_redir_buf, "")
            with b.if_(state.vfs_res_err.ne(VFS_OK)):
                b.call(vfs_err_proc, join("sh: ", ex_rtarget))

    return ShellProcs(
        tokenize=tok_proc,
        execute=exec_proc,
        emit_multiline=emit_ml_proc,
        assoc_lookup=assoc_lookup_proc,
        apply_snap=apply_snap_proc,
        upsert_conf=upsert_conf_proc,
    )

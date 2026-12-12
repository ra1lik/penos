"""Shell sprite assembly: TTY state, input event loop, history, and viewport draw."""
from __future__ import annotations

from sb3gen import BlockBuilder, Project, Sprite, abs_, answer, contains, floor, join, letter_of, not_, round_, str_length

from ..config import (
    COL_TERM_CYAN,
    COL_TERM_GREEN,
    COL_TERM_MUTED,
    COL_TERM_RED,
    COL_TERM_TEXT,
    DIRTY_FULL,
    DIRTY_PARTIAL,
    KB_BACKSPACE,
    KB_CHAR,
    KB_DELETE,
    KB_DOWN,
    KB_END,
    KB_ENTER,
    KB_HOME,
    KB_LEFT,
    KB_RIGHT,
    KB_SCROLL_DOWN,
    KB_SCROLL_UP,
    KB_UP,
    TTY_CURSOR_BLINK,
    TTY_LINE_H,
    TTY_PAD_Y,
    VFS_OK,
    VFS_OP_GET_PATH,
    VFS_OP_LIST,
    VFS_OP_MKDIR,
    VFS_OP_READ,
    VFS_OP_RESOLVE,
    VFS_OP_WRITE,
)
from ..state import ConsoleWriter, DisplayListWriter, OSState
from .shell import _emit_vfs_call, build_shell_procs
from .tty import build_tty_procs


def build_shell_sprite(project: Project, state: OSState) -> Sprite:
    sp = project.add_sprite("Shell", visible=False)
    b = BlockBuilder(sp, project)
    dl = DisplayListWriter(sp, b, state)
    cw = ConsoleWriter(sp, b, state)

    sh_input = sp.add_var("sh_input", "")
    sh_cursor = sp.add_var("sh_cursor", 0)
    sh_draft = sp.add_var("sh_draft", "")
    sh_hist_pos = sp.add_var("sh_hist_pos", 0)
    sh_hist = sp.add_list("SH_HIST")

    cursor_on = sp.add_var("cursor_on", 1)
    cur_t = sp.add_var("cur_t", 0)
    tty_dirty_input = sp.add_var("tty_dirty_input", 0)
    tty_dirty_cursor = sp.add_var("tty_dirty_cursor", 0)

    ev_i = sp.add_var("ev_i", 0)
    ev_n = sp.add_var("ev_n", 0)
    ev_t = sp.add_var("ev_t", 0)
    ev_v = sp.add_var("ev_v", "")
    bs_tmp = sp.add_var("bs_tmp", "")
    bs_k = sp.add_var("bs_k", 0)
    bs_len = sp.add_var("bs_len", 0)
    max_scr = sp.add_var("max_scr", 0)
    sh_sb_drag = sp.add_var("sh_sb_drag", 0)
    sh_sb_hover = sp.add_var("sh_sb_hover", 0)
    sh_prev_hov = sp.add_var("sh_prev_hov", 0)
    sh_sb_off = sp.add_var("sh_sb_off", 0)
    sh_sb_vis = sp.add_var("sh_sb_vis", 0)
    sh_sb_x0 = sp.add_var("sh_sb_x0", 0)
    sh_sb_x1 = sp.add_var("sh_sb_x1", 0)
    sh_sb_y = sp.add_var("sh_sb_y", 0)
    sh_sb_h = sp.add_var("sh_sb_h", 0)
    sh_sb_th = sp.add_var("sh_sb_th", 14)
    sh_sb_ty = sp.add_var("sh_sb_ty", 0)
    sh_sb_span = sp.add_var("sh_sb_span", 0)
    sh_sb_max = sp.add_var("sh_sb_max", 0)
    sh_sb_page = sp.add_var("sh_sb_page", 1)
    sh_sb_frac = sp.add_var("sh_sb_frac", 0)
    tty_scroll_tgt = sp.add_var("tty_scroll_tgt", 0)
    tty_scroll_prev = sp.add_var("tty_scroll_prev", 0)
    sh_sb_alpha = sp.add_var("sh_sb_alpha", 0)
    sh_sb_diff = sp.add_var("sh_sb_diff", 0)
    sh_sc = sp.add_var("sh_sc", 1)
    sh_ac = sp.add_list("SH_AC")
    ac_s = sp.add_var("ac_s", 0)
    ac_k = sp.add_var("ac_k", 0)
    ac_tok = sp.add_var("ac_tok", "")
    ac_dir = sp.add_var("ac_dir", "")
    ac_pfx = sp.add_var("ac_pfx", "")
    ac_is_cmd = sp.add_var("ac_is_cmd", 0)
    ac_cand = sp.add_var("ac_cand", "")
    ac_lcp = sp.add_var("ac_lcp", "")
    ac_cycle = sp.add_var("ac_cycle", 0)
    ac_end = sp.add_var("ac_end", 0)
    ac_ins = sp.add_var("ac_ins", "")
    ac_plen = sp.add_var("ac_plen", 0)
    ac_j = sp.add_var("ac_j", 0)
    ac_ok = sp.add_var("ac_ok", 0)

    tty_draw_proc = build_tty_procs(
        sp,
        b,
        state,
        dl,
        sh_input,
        sh_cursor,
        cursor_on,
        tty_dirty_input,
        tty_dirty_cursor,
        sh_sb_drag,
        sh_sb_hover,
        sh_sb_vis,
        sh_sb_x0,
        sh_sb_x1,
        sh_sb_y,
        sh_sb_h,
        sh_sb_th,
        sh_sb_ty,
        sh_sb_span,
        sh_sb_max,
        sh_sb_page,
    )
    sh_procs = build_shell_procs(sp, b, state, cw)

    b.set_column("shell_loop", header_note="SHELL TICK, KEYBOARD EVENTS & BOOT MOTD")

    with b.def_proc("sh_mark_in", [], warp=True) as (mark_in_proc, _):
        b.set_vars([(tty_dirty_input, 1), (cursor_on, 1), (cur_t, 0), (state.app_dirty_term, DIRTY_FULL)])
        with b.if_(state.os_dirty.eq(0)):
            b.set_var(state.os_dirty, DIRTY_PARTIAL)

    with b.def_proc("sh_splice", ["pre_len", "suf_start", "txt", "new_cur"], warp=True) as (splice_proc, args):
        pre_len, suf_start, txt_arg, new_cur = args
        b.set_var(bs_len, str_length(sh_input))
        b.set_vars([(bs_tmp, ""), (bs_k, 1)])
        with b.repeat(pre_len):
            b.set_var(bs_tmp, join(bs_tmp, letter_of(bs_k, sh_input)))
            b.change_var(bs_k, 1)
        with b.if_(txt_arg.ne("")):
            b.set_var(bs_tmp, join(bs_tmp, txt_arg))
        b.set_var(bs_k, suf_start)
        with b.repeat_until(bs_k > bs_len):
            b.set_var(bs_tmp, join(bs_tmp, letter_of(bs_k, sh_input)))
            b.change_var(bs_k, 1)
        b.set_vars([(sh_input, bs_tmp), (sh_cursor, new_cur)])
        b.call(mark_in_proc)
        with b.if_(state.tty_scroll > 0):
            b.set_vars([(state.tty_scroll, 0), (tty_scroll_tgt, 0), (tty_scroll_prev, 0), (state.os_dirty, DIRTY_FULL)])

    with b.def_proc("sh_insert_at", ["txt"], warp=True) as (ins_proc, args):
        (txt_arg,) = args
        b.clamp_var(sh_cursor, 0, str_length(sh_input))
        b.call(splice_proc, sh_cursor, sh_cursor + 1, txt_arg, sh_cursor + str_length(txt_arg))

    with b.def_proc("sh_ac_add", ["cand"], warp=True) as (ac_add_proc, args):
        (cand,) = args
        with b.if_(str_length(cand) >= ac_plen):
            b.set_vars([(ac_j, 1), (ac_ok, 1)])
            with b.repeat_until((ac_j > ac_plen).or_(ac_ok.eq(0))):
                with b.if_(letter_of(ac_j, cand).ne(letter_of(ac_j, ac_pfx))):
                    b.set_var(ac_ok, 0)
                b.change_var(ac_j, 1)
            with b.if_(ac_ok.eq(1)):
                b.add_to_list(sh_ac, cand)

    with b.def_proc("sh_autocomplete", [], warp=True) as (ac_proc, _):
        with b.if_((ac_cycle > 0).and_(sh_cursor.eq(ac_end)).and_(sh_ac.length() > 1)):
            b.change_var(ac_cycle, 1)
            with b.if_(ac_cycle > sh_ac.length()):
                b.set_var(ac_cycle, 1)
            b.set_var(ac_ins, join(ac_dir, sh_ac[ac_cycle]))
            b.set_var(ac_end, ac_s + str_length(ac_ins))
            b.call(splice_proc, ac_s, sh_cursor + 1, ac_ins, ac_end)
            b.stop_this_script()

        b.set_var(ac_cycle, 0)
        b.clamp_var(sh_cursor, 0, str_length(sh_input))
        b.set_var(ac_s, sh_cursor)
        with b.repeat_until((ac_s <= 0).or_(letter_of(ac_s, sh_input).eq(" "))):
            b.change_var(ac_s, -1)
        b.set_vars([(ac_k, ac_s), (ac_is_cmd, 1)])
        with b.repeat_until((ac_k <= 0).or_(ac_is_cmd.eq(0))):
            with b.if_(letter_of(ac_k, sh_input).ne(" ")):
                b.set_var(ac_is_cmd, 0)
            b.change_var(ac_k, -1)
        b.set_vars([(ac_tok, ""), (bs_k, ac_s + 1)])
        with b.repeat_until(bs_k > sh_cursor):
            b.set_var(ac_tok, join(ac_tok, letter_of(bs_k, sh_input)))
            b.change_var(bs_k, 1)
        b.delete_all(sh_ac)

        with b.if_else(ac_is_cmd.eq(1)) as (ac_cmd, ac_arg):
            with ac_cmd:
                b.set_vars([(ac_dir, ""), (ac_pfx, ac_tok), (ac_plen, str_length(ac_tok))])
                b.set_var(
                    ac_cand,
                    "help clear pwd ls cd mkdir touch rm cat echo uname sysinfo pkg startx files fm edit install import export assoc open run snap cfg clip ",
                )
                b.set_vars([(bs_k, 1), (bs_len, str_length(ac_cand)), (bs_tmp, "")])
                with b.repeat_until(bs_k > bs_len):
                    with b.if_else(letter_of(bs_k, ac_cand).eq(" ")) as (sp_y, sp_n):
                        with sp_y:
                            with b.if_(bs_tmp.ne("")):
                                b.call(ac_add_proc, bs_tmp)
                                b.set_var(bs_tmp, "")
                        with sp_n:
                            b.set_var(bs_tmp, join(bs_tmp, letter_of(bs_k, ac_cand)))
                    b.change_var(bs_k, 1)
            with ac_arg:
                b.set_vars([(ac_k, str_length(ac_tok)), (bs_k, 0)])
                with b.repeat_until((ac_k < 1).or_(bs_k > 0)):
                    with b.if_(letter_of(ac_k, ac_tok).eq("/")):
                        b.set_var(bs_k, ac_k)
                    b.change_var(ac_k, -1)
                b.set_vars([(ac_dir, ""), (ac_pfx, ""), (ac_k, 1)])
                with b.repeat_until(ac_k > str_length(ac_tok)):
                    with b.if_else(ac_k <= bs_k) as (in_d, in_p):
                        with in_d:
                            b.set_var(ac_dir, join(ac_dir, letter_of(ac_k, ac_tok)))
                        with in_p:
                            b.set_var(ac_pfx, join(ac_pfx, letter_of(ac_k, ac_tok)))
                    b.change_var(ac_k, 1)
                b.set_var(ac_plen, str_length(ac_pfx))
                _emit_vfs_call(b, state, VFS_OP_RESOLVE, state.sh_cwd_id, ac_dir)
                with b.if_((state.vfs_res_err.eq(VFS_OK)).and_(state.vfs_type[state.vfs_res_id].eq("d"))):
                    _emit_vfs_call(b, state, VFS_OP_LIST, state.vfs_res_id)
                    b.set_var(ac_k, 1)
                    with b.repeat_until(ac_k > state.vfs_out_names.length()):
                        with b.if_else(state.vfs_out_types[ac_k].eq("d")) as (is_d, is_f):
                            with is_d:
                                b.call(ac_add_proc, join(state.vfs_out_names[ac_k], "/"))
                            with is_f:
                                b.call(ac_add_proc, state.vfs_out_names[ac_k])
                        b.change_var(ac_k, 1)

        with b.if_(sh_ac.length() <= 0):
            b.stop_this_script()
        with b.if_else(sh_ac.length().eq(1)) as (one_m, mult_m):
            with one_m:
                with b.if_else(ac_is_cmd.eq(1)) as (cmd_sp, arg_ns):
                    with cmd_sp:
                        b.set_var(ac_ins, join(sh_ac[1], " "))
                    with arg_ns:
                        b.set_var(ac_ins, join(ac_dir, sh_ac[1]))
                b.call(splice_proc, ac_s, sh_cursor + 1, ac_ins, ac_s + str_length(ac_ins))
            with mult_m:
                b.set_vars([(ac_lcp, sh_ac[1]), (ac_k, 2)])
                with b.repeat_until(ac_k > sh_ac.length()):
                    b.set_var(ac_cand, sh_ac[ac_k])
                    b.set_vars([(bs_k, 1), (bs_tmp, "")])
                    with b.repeat_until((bs_k > str_length(ac_lcp)).or_(bs_k > str_length(ac_cand))):
                        with b.if_else(letter_of(bs_k, ac_lcp).eq(letter_of(bs_k, ac_cand))) as (l_eq, l_ne):
                            with l_eq:
                                b.set_var(bs_tmp, join(bs_tmp, letter_of(bs_k, ac_lcp)))
                                b.change_var(bs_k, 1)
                            with l_ne:
                                b.set_var(bs_k, str_length(ac_lcp) + 1)
                    b.set_var(ac_lcp, bs_tmp)
                    b.change_var(ac_k, 1)
                with b.if_else(str_length(ac_lcp) > ac_plen) as (use_lcp, do_cyc):
                    with use_lcp:
                        b.set_var(ac_ins, join(ac_dir, ac_lcp))
                        b.call(splice_proc, ac_s, sh_cursor + 1, ac_ins, ac_s + str_length(ac_ins))
                    with do_cyc:
                        b.set_var(ac_cycle, 1)
                        b.set_var(ac_ins, join(ac_dir, sh_ac[1]))
                        b.set_var(ac_end, ac_s + str_length(ac_ins))
                        b.call(splice_proc, ac_s, sh_cursor + 1, ac_ins, ac_end)

    with b.def_proc("sh_tick", [], warp=True) as (tick_proc, _):
        b.set_var(ev_n, state.kb_evt_type.length())

        with b.if_(state.tty_scroll.ne(tty_scroll_prev)):
            b.set_vars([(tty_scroll_tgt, state.tty_scroll), (tty_scroll_prev, state.tty_scroll)])

        # Active scrollbar thumb drag
        with b.if_(sh_sb_drag.eq(1)):
            with b.if_else(state.ms_down.eq(0)) as (shd_end, shd_cont):
                with shd_end:
                    b.set_vars([(sh_sb_drag, 0), (state.os_dirty, DIRTY_FULL), (state.app_dirty_term, DIRTY_FULL)])
                with shd_cont:
                    with b.if_((sh_sb_max > 0).and_(sh_sb_span > 0)):
                        b.set_var(sh_sb_frac, (state.ms_y - sh_sb_off - sh_sb_y) / sh_sb_span)
                        b.clamp_var(sh_sb_frac, 0, 1)
                        b.set_var(bs_k, (1 - sh_sb_frac) * sh_sb_max)
                        b.clamp_var(bs_k, 0, sh_sb_max)
                        with b.if_(bs_k.ne(state.tty_scroll)):
                            b.set_vars(
                                [
                                    (state.tty_scroll, bs_k),
                                    (tty_scroll_tgt, bs_k),
                                    (tty_scroll_prev, bs_k),
                                    (state.os_dirty, DIRTY_FULL),
                                    (state.app_dirty_term, DIRTY_FULL),
                                ]
                            )
            b.stop_this_script()

        # Scrollbar hover highlight (zero idle redraws)
        b.set_var(sh_prev_hov, sh_sb_hover)
        b.set_var(sh_sb_hover, 0)
        with b.if_(
            (state.ms_down.eq(0))
            .and_(sh_sb_vis.eq(1))
            .and_((state.os_mode.eq("tty")).or_(state.wm_kb_target.eq("term")))
            .and_(state.ms_x >= sh_sb_x0)
            .and_(state.ms_x < sh_sb_x1)
            .and_(state.ms_y >= sh_sb_y)
            .and_(state.ms_y < sh_sb_y + sh_sb_h)
        ):
            b.set_var(sh_sb_hover, 1)
        with b.if_(sh_sb_hover.ne(sh_prev_hov)):
            b.set_vars([(state.os_dirty, DIRTY_FULL), (state.app_dirty_term, DIRTY_FULL)])

        # Scrollbar thumb drag start / track click
        with b.if_(
            (state.ms_pressed.eq(1))
            .and_(sh_sb_vis.eq(1))
            .and_((state.os_mode.eq("tty")).or_(state.wm_ms_target.eq("term")))
            .and_(state.ms_x >= sh_sb_x0)
            .and_(state.ms_x < sh_sb_x1)
            .and_(state.ms_y >= sh_sb_y)
            .and_(state.ms_y < sh_sb_y + sh_sb_h)
        ):
            with b.if_else(
                (state.ms_y >= sh_sb_ty).and_(state.ms_y <= sh_sb_ty + sh_sb_th)
            ) as (sh_hit_th, sh_hit_tr):
                with sh_hit_th:
                    b.set_vars([(sh_sb_drag, 1), (sh_sb_off, state.ms_y - sh_sb_ty)])
                with sh_hit_tr:
                    with b.if_else(state.ms_y < sh_sb_ty) as (sh_tr_up, sh_tr_dn):
                        with sh_tr_up:
                            b.change_var(tty_scroll_tgt, sh_sb_page)
                        with sh_tr_dn:
                            b.change_var(tty_scroll_tgt, 0 - sh_sb_page)
                    b.clamp_var(tty_scroll_tgt, 0, sh_sb_max)
            b.set_vars([(state.os_dirty, DIRTY_FULL), (state.app_dirty_term, DIRTY_FULL)])
            b.stop_this_script()

        b.set_var(sh_sc, state.cfg_ui_scale)
        with b.if_(sh_sc <= 0):
            b.set_var(sh_sc, 1)

        # Mouse wheel scroll (works in TTY or GUI when hovered/focused)
        with b.if_(
            (state.ms_wheel.ne(0))
            .and_((state.os_mode.eq("tty")).or_((state.os_mode.eq("gui")).and_(state.wm_wheel_target.eq("term"))))
        ):
            with b.if_else(state.os_mode.eq("gui")) as (mw_gui, mw_tty):
                with mw_gui:
                    b.set_var(bs_k, state.win_app.item_num("term"))
                    with b.if_else(bs_k > 0) as (has_ts, no_ts):
                        with has_ts:
                            b.set_var(
                                max_scr,
                                state.tty_lines.length()
                                - (floor((state.win_ch[bs_k] - 2 * round_(TTY_PAD_Y * sh_sc)) / round_(TTY_LINE_H * sh_sc)) - 1),
                            )
                        with no_ts:
                            b.set_var(max_scr, state.tty_lines.length() - (state.tty_rows - 1))
                with mw_tty:
                    b.set_var(max_scr, state.tty_lines.length() - (state.tty_rows - 1))
            with b.if_(max_scr < 0):
                b.set_var(max_scr, 0)
            b.change_var(tty_scroll_tgt, state.ms_wheel * 2.5)
            b.clamp_var(tty_scroll_tgt, 0, max_scr)
            b.set_vars([(state.os_dirty, DIRTY_FULL), (state.app_dirty_term, DIRTY_FULL)])

        # Smooth exponential scroll easing
        with b.if_(tty_scroll_tgt.ne(state.tty_scroll)):
            b.set_var(sh_sb_diff, tty_scroll_tgt - state.tty_scroll)
            with b.if_else(abs_(sh_sb_diff) * round_(TTY_LINE_H * sh_sc) < 0.25) as (sh_snap, sh_ease):
                with sh_snap:
                    b.set_var(state.tty_scroll, tty_scroll_tgt)
                with sh_ease:
                    b.set_var(sh_sb_alpha, state.os_dt * 14)
                    b.clamp_var(sh_sb_alpha, 0, 1)
                    b.change_var(state.tty_scroll, sh_sb_diff * sh_sb_alpha)
            b.set_var(tty_scroll_prev, state.tty_scroll)
            b.set_vars([(state.os_dirty, DIRTY_FULL), (state.app_dirty_term, DIRTY_FULL)])

        # In GUI mode, only blink & read keyboard when Session routes focus to "term"
        with b.if_((state.os_mode.eq("gui")).and_(state.wm_kb_target.ne("term"))):
            b.stop_this_script()

        # Cursor blink driven strictly by dt (respects cfg_cursor_blink)
        with b.if_else(state.cfg_cursor_blink.eq(1)) as (cb_on, cb_off):
            with cb_on:
                b.change_var(cur_t, state.os_dt)
                with b.if_(cur_t >= TTY_CURSOR_BLINK):
                    b.change_var(cur_t, -TTY_CURSOR_BLINK)
                    with b.if_(cur_t >= TTY_CURSOR_BLINK):
                        b.set_var(cur_t, 0)
                    b.set_var(cursor_on, 1 - cursor_on)
                    b.set_var(tty_dirty_cursor, 1)
                    with b.if_(state.os_dirty.eq(0)):
                        b.set_var(state.os_dirty, DIRTY_PARTIAL)
                    with b.if_(state.app_dirty_term.eq(0)):
                        b.set_var(state.app_dirty_term, DIRTY_PARTIAL)
            with cb_off:
                with b.if_(cursor_on.eq(0)):
                    b.set_vars([(cursor_on, 1), (cur_t, 0), (tty_dirty_cursor, 1)])
                    with b.if_(state.os_dirty.eq(0)):
                        b.set_var(state.os_dirty, DIRTY_PARTIAL)
                    with b.if_(state.app_dirty_term.eq(0)):
                        b.set_var(state.app_dirty_term, DIRTY_PARTIAL)

        with b.if_((state.os_fps_changed.eq(1)).and_(state.cfg_show_fps.eq(1)).and_(state.os_dirty.eq(0))):
            b.set_var(state.os_dirty, DIRTY_PARTIAL)

        b.set_var(ev_i, 1)
        with b.repeat_until(ev_i > ev_n):
            b.set_vars([(ev_t, state.kb_evt_type[ev_i]), (ev_v, state.kb_evt_val[ev_i])])
            with b.if_(not_((ev_t.eq(KB_CHAR)).and_(state.kb_ctrl.eq(1)).and_(ev_v.eq(" ")))):
                b.set_var(ac_cycle, 0)

            with b.if_(ev_t.eq(KB_CHAR)):
                with b.if_else(state.kb_ctrl.eq(1)) as (ctrl_ch, norm_ch):
                    with ctrl_ch:
                        with b.if_((ev_v.eq("v")).and_(state.sys_clipboard.ne(""))):
                            b.call(ins_proc, state.sys_clipboard)
                            b.set_vars([(state.tty_scroll, 0), (tty_scroll_tgt, 0), (tty_scroll_prev, 0), (state.os_dirty, DIRTY_FULL)])
                        with b.if_((ev_v.eq("c")).and_(sh_input.ne(""))):
                            b.set_vars([(state.sys_clipboard, sh_input), (state.os_clipboard, sh_input)])
                        with b.if_(ev_v.eq("l")):
                            b.call(sh_procs.execute, "clear")
                            b.set_vars([(tty_scroll_tgt, 0), (tty_scroll_prev, 0), (state.os_dirty, DIRTY_FULL)])
                            b.call(mark_in_proc)
                        with b.if_(ev_v.eq("u")):
                            b.set_vars([(sh_input, ""), (sh_cursor, 0)])
                            b.call(mark_in_proc)
                        with b.if_(ev_v.eq(" ")):
                            b.call(ac_proc)
                    with norm_ch:
                        b.call(ins_proc, ev_v)

            with b.if_(ev_t.eq(KB_BACKSPACE)):
                b.clamp_var(sh_cursor, 0, str_length(sh_input))
                with b.if_(sh_cursor > 0):
                    b.call(splice_proc, sh_cursor - 1, sh_cursor + 1, "", sh_cursor - 1)

            with b.if_(ev_t.eq(KB_DELETE)):
                b.clamp_var(sh_cursor, 0, str_length(sh_input))
                with b.if_(sh_cursor < str_length(sh_input)):
                    b.call(splice_proc, sh_cursor, sh_cursor + 2, "", sh_cursor)

            with b.if_(ev_t.eq(KB_LEFT)):
                with b.if_(sh_cursor > 0):
                    with b.if_else(state.kb_ctrl.eq(1)) as (cl_w, cl_1):
                        with cl_w:
                            with b.repeat_until((sh_cursor <= 0).or_(letter_of(sh_cursor, sh_input).ne(" "))):
                                b.change_var(sh_cursor, -1)
                            with b.repeat_until((sh_cursor <= 0).or_(letter_of(sh_cursor, sh_input).eq(" "))):
                                b.change_var(sh_cursor, -1)
                        with cl_1:
                            b.change_var(sh_cursor, -1)
                    b.call(mark_in_proc)

            with b.if_(ev_t.eq(KB_RIGHT)):
                b.set_var(bs_len, str_length(sh_input))
                with b.if_(sh_cursor < bs_len):
                    with b.if_else(state.kb_ctrl.eq(1)) as (cr_w, cr_1):
                        with cr_w:
                            with b.repeat_until((sh_cursor >= bs_len).or_(letter_of(sh_cursor + 1, sh_input).ne(" "))):
                                b.change_var(sh_cursor, 1)
                            with b.repeat_until((sh_cursor >= bs_len).or_(letter_of(sh_cursor + 1, sh_input).eq(" "))):
                                b.change_var(sh_cursor, 1)
                        with cr_1:
                            b.change_var(sh_cursor, 1)
                    b.call(mark_in_proc)

            with b.if_(ev_t.eq(KB_HOME)):
                with b.if_(sh_cursor.ne(0)):
                    b.set_var(sh_cursor, 0)
                    b.call(mark_in_proc)

            with b.if_(ev_t.eq(KB_END)):
                b.set_var(bs_len, str_length(sh_input))
                with b.if_(sh_cursor.ne(bs_len)):
                    b.set_var(sh_cursor, bs_len)
                    b.call(mark_in_proc)

            with b.if_(ev_t.eq(KB_UP)):
                with b.if_(sh_hist.length() > 0):
                    with b.if_else(sh_hist_pos.eq(0)) as (first_up, prev_up):
                        with first_up:
                            b.set_vars([(sh_draft, sh_input), (sh_hist_pos, sh_hist.length())])
                        with prev_up:
                            with b.if_(sh_hist_pos > 1):
                                b.change_var(sh_hist_pos, -1)
                    b.set_var(sh_input, sh_hist[sh_hist_pos])
                    b.set_vars([(sh_cursor, str_length(sh_input)), (tty_dirty_input, 1), (cursor_on, 1), (cur_t, 0), (state.app_dirty_term, DIRTY_FULL)])
                    with b.if_else(state.tty_scroll > 0) as (hu_scr, hu_nscr):
                        with hu_scr:
                            b.set_vars([(state.tty_scroll, 0), (tty_scroll_tgt, 0), (tty_scroll_prev, 0), (state.os_dirty, DIRTY_FULL)])
                        with hu_nscr:
                            with b.if_(state.os_dirty.eq(0)):
                                b.set_var(state.os_dirty, DIRTY_PARTIAL)

            with b.if_(ev_t.eq(KB_DOWN)):
                with b.if_(sh_hist_pos > 0):
                    with b.if_else(sh_hist_pos < sh_hist.length()) as (fwd, end_h):
                        with fwd:
                            b.change_var(sh_hist_pos, 1)
                            b.set_var(sh_input, sh_hist[sh_hist_pos])
                        with end_h:
                            b.set_vars([(sh_hist_pos, 0), (sh_input, sh_draft)])
                    b.set_vars([(sh_cursor, str_length(sh_input)), (tty_dirty_input, 1), (cursor_on, 1), (cur_t, 0), (state.app_dirty_term, DIRTY_FULL)])
                    with b.if_else(state.tty_scroll > 0) as (hd_scr, hd_nscr):
                        with hd_scr:
                            b.set_vars([(state.tty_scroll, 0), (tty_scroll_tgt, 0), (tty_scroll_prev, 0), (state.os_dirty, DIRTY_FULL)])
                        with hd_nscr:
                            with b.if_(state.os_dirty.eq(0)):
                                b.set_var(state.os_dirty, DIRTY_PARTIAL)

            with b.if_(ev_t.eq(KB_SCROLL_UP)):
                b.set_var(max_scr, state.tty_lines.length() - (state.tty_rows - 1))
                with b.if_(max_scr < 0):
                    b.set_var(max_scr, 0)
                with b.if_(state.tty_scroll < max_scr):
                    b.change_var(state.tty_scroll, 1)
                    b.set_vars([(state.os_dirty, DIRTY_FULL), (state.app_dirty_term, DIRTY_FULL)])

            with b.if_(ev_t.eq(KB_SCROLL_DOWN)):
                with b.if_(state.tty_scroll > 0):
                    b.change_var(state.tty_scroll, -1)
                    b.set_vars([(state.os_dirty, DIRTY_FULL), (state.app_dirty_term, DIRTY_FULL)])

            with b.if_(ev_t.eq(KB_ENTER)):
                with b.if_else(state.kb_shift.eq(1)) as (sh_ent, norm_ent):
                    with sh_ent:
                        b.set_vars([(state.paste_target, "term"), (state.paste_pending, 1)])
                        b.stop_this_script()
                    with norm_ent:
                        b.set_vars([(state.tty_scroll, 0), (tty_scroll_tgt, 0), (tty_scroll_prev, 0), (cursor_on, 1), (cur_t, 0)])
                        cw.write(
                            join("user@penos:", join(state.sh_cwd_path, join("$ ", sh_input))),
                            COL_TERM_TEXT,
                        )
                        with b.if_(sh_input.ne("")):
                            b.add_to_list(sh_hist, sh_input)
                            with b.if_(sh_hist.length() > 50):
                                b.delete_item(sh_hist, 1)
                            b.call(sh_procs.execute, sh_input)
                        b.set_vars(
                            [
                                (sh_input, ""),
                                (sh_cursor, 0),
                                (sh_draft, ""),
                                (sh_hist_pos, 0),
                                (state.os_dirty, DIRTY_FULL),
                                (state.app_dirty_term, DIRTY_FULL),
                            ]
                        )

            b.change_var(ev_i, 1)

    with b.when_broadcast_received("os:init_apps"):
        b.hide()
        b.delete_all(state.tty_lines)
        b.delete_all(state.tty_colors)
        b.delete_all(sh_hist)
        b.delete_all(sh_ac)
        b.set_vars(
            [
                (sh_input, ""),
                (sh_cursor, 0),
                (sh_draft, ""),
                (sh_hist_pos, 0),
                (ac_cycle, 0),
                (cursor_on, 1),
                (cur_t, 0),
                (tty_dirty_input, 0),
                (tty_dirty_cursor, 0),
                (sh_sb_drag, 0),
                (sh_sb_hover, 0),
                (sh_sb_vis, 0),
                (state.tty_scroll, 0),
                (tty_scroll_tgt, 0),
                (tty_scroll_prev, 0),
                (state.sh_cwd_id, 1),
                (state.sh_cwd_path, "/"),
            ]
        )
        _emit_vfs_call(b, state, VFS_OP_RESOLVE, 1, "/home/user")
        with b.if_(state.vfs_res_err.eq(VFS_OK)):
            b.set_var(state.sh_cwd_id, state.vfs_res_id)
            _emit_vfs_call(b, state, VFS_OP_GET_PATH, state.sh_cwd_id)
            b.set_var(state.sh_cwd_path, state.vfs_res_data)

        _emit_vfs_call(b, state, VFS_OP_READ, 1, "/etc/motd")
        with b.if_else(state.vfs_res_err.eq(VFS_OK)) as (has_motd, no_motd):
            with has_motd:
                b.call(sh_procs.emit_multiline, state.vfs_res_data, COL_TERM_CYAN)
            with no_motd:
                cw.write("PenOS 0.2.0 (tty1)", COL_TERM_CYAN)

    imp_raw = sp.add_var("imp_raw", "")
    imp_dec = sp.add_var("imp_dec", "")
    imp_i = sp.add_var("imp_i", 0)
    imp_len = sp.add_var("imp_len", 0)
    imp_ch = sp.add_var("imp_ch", "")
    imp_inq = sp.add_var("imp_inq", 0)
    imp_dst = sp.add_var("imp_dst", "")
    exp_i = sp.add_var("exp_i", 0)
    exp_len = sp.add_var("exp_len", 0)
    exp_ch = sp.add_var("exp_ch", "")
    exp_line = sp.add_var("exp_line", "")
    pk_len = sp.add_var("pk_len", 0)
    pk_pos = sp.add_var("pk_pos", 0)
    pk_ch = sp.add_var("pk_ch", "")
    pk_hdr = sp.add_var("pk_hdr", "")
    pk_pipes = sp.add_var("pk_pipes", 0)
    pk_key = sp.add_var("pk_key", "")
    pk_val = sp.add_var("pk_val", "")
    pk_eq = sp.add_var("pk_eq", 0)
    pk_name = sp.add_var("pk_name", "")
    pk_icon = sp.add_var("pk_icon", "")
    pk_bin = sp.add_var("pk_bin", "")
    pk_data = sp.add_var("pk_data", "")
    pk_assoc = sp.add_var("pk_assoc", "")
    pk_pay = sp.add_var("pk_pay", "")
    pk_slash = sp.add_var("pk_slash", 0)
    pk_dir = sp.add_var("pk_dir", "")
    pk_k = sp.add_var("pk_k", 0)
    pk_llen = sp.add_var("pk_llen", 0)
    pk_ext = sp.add_var("pk_ext", "")
    pk_epos = sp.add_var("pk_epos", 0)

    with b.def_proc("sh_decode_import", ["raw"], warp=True) as (dec_imp_proc, args):
        (raw_arg,) = args
        b.set_vars(
            [
                (imp_dec, ""),
                (imp_len, str_length(raw_arg)),
                (imp_i, 1),
                (imp_inq, 0),
            ]
        )
        with b.if_(imp_len >= 11):
            b.set_vars([(pk_hdr, ""), (pk_k, 1)])
            with b.repeat(11):
                b.set_var(pk_hdr, join(pk_hdr, letter_of(pk_k, raw_arg)))
                b.change_var(pk_k, 1)
            with b.if_(join("a", pk_hdr).eq("aPENOS_PKG1|")):
                b.set_var(pk_pipes, 0)
                with b.repeat_until((imp_i > imp_len).or_(pk_pipes >= 6)):
                    with b.if_(join("a", letter_of(imp_i, raw_arg)).eq("a|")):
                        b.change_var(pk_pipes, 1)
                    b.change_var(imp_i, 1)
        with b.repeat_until(imp_i > imp_len):
            b.set_var(imp_ch, letter_of(imp_i, raw_arg))
            with b.if_else(imp_inq.eq(1)) as (in_q, out_q):
                with in_q:
                    with b.if_else((imp_ch.eq("\\")).and_(imp_i < imp_len)) as (esc_y, esc_n):
                        with esc_y:
                            b.set_var(
                                imp_dec,
                                join(imp_dec, join("\\", letter_of(imp_i + 1, raw_arg))),
                            )
                            b.change_var(imp_i, 1)
                        with esc_n:
                            with b.if_(imp_ch.eq('"')):
                                b.set_var(imp_inq, 0)
                            b.set_var(imp_dec, join(imp_dec, imp_ch))
                with out_q:
                    with b.if_else(imp_ch.eq('"')) as (q_open, non_q):
                        with q_open:
                            b.set_var(imp_inq, 1)
                            b.set_var(imp_dec, join(imp_dec, imp_ch))
                        with non_q:
                            with b.if_else(imp_ch.eq(";")) as (is_semi, not_semi):
                                with is_semi:
                                    b.set_var(imp_dec, join(imp_dec, "\n"))
                                    with b.if_(
                                        (imp_i < imp_len)
                                        .and_(join("a", letter_of(imp_i + 1, raw_arg)).eq("a "))
                                    ):
                                        b.change_var(imp_i, 1)
                                with not_semi:
                                    with b.if_else(
                                        (imp_ch.eq("\\"))
                                        .and_(imp_i < imp_len)
                                        .and_(letter_of(imp_i + 1, raw_arg).eq("n"))
                                    ) as (is_esc_nl, norm_ch):
                                        with is_esc_nl:
                                            b.set_var(imp_dec, join(imp_dec, "\n"))
                                            b.change_var(imp_i, 1)
                                        with norm_ch:
                                            b.set_var(imp_dec, join(imp_dec, imp_ch))
            b.change_var(imp_i, 1)

    with b.when_broadcast_received("os:import"):
        b.set_var(state.imp_pending, 0)
        with b.if_(state.imp_path.eq("")):
            b.ask_and_wait(join("File path (in ", join(state.imp_dir, "):")))
            b.set_var(state.imp_path, answer())
            with b.if_(state.imp_path.eq("")):
                cw.write("[import] cancelled", COL_TERM_MUTED)
                b.stop_this_script()

        b.ask_and_wait("Paste code (; or \\n for newlines):")
        b.set_var(imp_raw, answer())
        with b.if_(imp_raw.eq("")):
            cw.write("[import] cancelled", COL_TERM_MUTED)
            b.stop_this_script()

        b.call(dec_imp_proc, imp_raw)
        with b.if_else(letter_of(1, state.imp_path).eq("/")) as (is_abs, is_rel):
            with is_abs:
                b.set_var(imp_dst, state.imp_path)
            with is_rel:
                with b.if_else(state.imp_dir.eq("/")) as (is_root, sub_d):
                    with is_root:
                        b.set_var(imp_dst, join("/", state.imp_path))
                    with sub_d:
                        b.set_var(imp_dst, join(state.imp_dir, join("/", state.imp_path)))

        _emit_vfs_call(b, state, VFS_OP_WRITE, 1, imp_dst, imp_dec, 0, "user")
        with b.if_else(state.vfs_res_err.eq(VFS_OK)) as (ok_imp, err_imp):
            with ok_imp:
                cw.write(
                    join("[import] saved ", join(imp_dst, join(" (", join(str_length(imp_dec), " B)")))),
                    COL_TERM_GREEN,
                )
            with err_imp:
                cw.write(join("[import] failed: ", imp_dst), COL_TERM_RED)
        b.set_vars([(state.os_dirty, DIRTY_FULL), (state.app_dirty_term, DIRTY_FULL)])

    with b.when_broadcast_received("os:paste"):
        with b.if_(state.paste_target.eq("term")):
            b.set_var(state.paste_pending, 0)
            b.ask_and_wait("Paste command or text into Terminal:")
            b.set_var(imp_raw, answer())
            with b.if_(imp_raw.ne("")):
                b.call(ins_proc, imp_raw)
                b.set_vars(
                    [
                        (state.tty_scroll, 0),
                        (tty_scroll_tgt, 0),
                        (tty_scroll_prev, 0),
                        (state.os_dirty, DIRTY_FULL),
                        (state.app_dirty_term, DIRTY_FULL),
                    ]
                )

    with b.when_broadcast_received("os:snap_load"):
        b.set_var(state.snap_pending, 0)
        b.ask_and_wait("Paste PENOS_SNAP1 snapshot string:")
        b.set_var(imp_raw, answer())
        with b.if_(imp_raw.eq("")):
            cw.write("[snap] cancelled", COL_TERM_MUTED)
            b.set_vars([(state.os_dirty, DIRTY_FULL), (state.app_dirty_term, DIRTY_FULL)])
            b.stop_this_script()
        b.call(sh_procs.apply_snap, imp_raw)

    with b.def_proc("sh_install_pkg", ["raw_pkg"], warp=True) as (install_pkg_proc, args):
        (raw_pkg,) = args
        b.set_var(pk_len, str_length(raw_pkg))
        with b.if_(pk_len < 12):
            cw.write("[install] invalid PENOS_PKG1 package", COL_TERM_RED)
            b.stop_this_script()
        b.set_vars([(pk_hdr, ""), (pk_pos, 1)])
        with b.repeat(11):
            b.set_var(pk_hdr, join(pk_hdr, letter_of(pk_pos, raw_pkg)))
            b.change_var(pk_pos, 1)
        with b.if_(join("a", pk_hdr).ne("aPENOS_PKG1|")):
            cw.write("[install] invalid PENOS_PKG1 package", COL_TERM_RED)
            b.stop_this_script()

        b.set_vars(
            [
                (pk_name, "App"),
                (pk_icon, "code"),
                (pk_bin, ""),
                (pk_data, ""),
                (pk_assoc, ""),
                (pk_pipes, 1),
                (pk_key, ""),
                (pk_val, ""),
                (pk_eq, 0),
            ]
        )
        with b.repeat_until((pk_pos > pk_len).or_(pk_pipes >= 6)):
            b.set_var(pk_ch, letter_of(pk_pos, raw_pkg))
            with b.if_else(join("a", pk_ch).eq("a|")) as (is_bar, not_bar):
                with is_bar:
                    with b.if_(pk_eq.eq(1)):
                        with b.if_(join("a", pk_key).eq("aname")):
                            b.set_var(pk_name, pk_val)
                        with b.if_(join("a", pk_key).eq("aicon")):
                            b.set_var(pk_icon, pk_val)
                        with b.if_(join("a", pk_key).eq("abin")):
                            b.set_var(pk_bin, pk_val)
                        with b.if_(join("a", pk_key).eq("adata")):
                            b.set_var(pk_data, pk_val)
                        with b.if_(join("a", pk_key).eq("aassoc")):
                            b.set_var(pk_assoc, pk_val)
                    b.set_vars([(pk_key, ""), (pk_val, ""), (pk_eq, 0)])
                    b.change_var(pk_pipes, 1)
                with not_bar:
                    with b.if_(join("a", pk_ch).ne("a\r")):
                        with b.if_else((pk_eq.eq(0)).and_(join("a", pk_ch).eq("a="))) as (hit_eq, body_ch):
                            with hit_eq:
                                b.set_var(pk_eq, 1)
                            with body_ch:
                                with b.if_else(pk_eq.eq(0)) as (in_k, in_v):
                                    with in_k:
                                        b.set_var(pk_key, join(pk_key, pk_ch))
                                    with in_v:
                                        b.set_var(pk_val, join(pk_val, pk_ch))
            b.change_var(pk_pos, 1)

        with b.if_(pk_pipes < 6):
            cw.write("[install] invalid PENOS_PKG1 package", COL_TERM_RED)
            b.stop_this_script()
        with b.if_(join("a", pk_bin).eq("a")):
            cw.write("[install] missing bin= path", COL_TERM_RED)
            b.stop_this_script()
        with b.if_(join("a", letter_of(1, pk_bin)).ne("a/")):
            b.set_var(pk_bin, join("/bin/", pk_bin))
        with b.if_(join("a", pk_name).eq("a")):
            b.set_var(pk_name, "App")
        with b.if_(join("a", pk_icon).eq("a")):
            b.set_var(pk_icon, "code")

        # Extract and decode payload
        b.set_var(pk_pay, "")
        with b.repeat_until(pk_pos > pk_len):
            b.set_var(pk_pay, join(pk_pay, letter_of(pk_pos, raw_pkg)))
            b.change_var(pk_pos, 1)
        b.call(dec_imp_proc, pk_pay)

        # Ensure parent directory of bin exists
        b.set_vars([(pk_slash, 0), (pk_k, 1), (pk_llen, str_length(pk_bin))])
        with b.repeat_until(pk_k > pk_llen):
            with b.if_(join("a", letter_of(pk_k, pk_bin)).eq("a/")):
                b.set_var(pk_slash, pk_k)
            b.change_var(pk_k, 1)
        with b.if_(pk_slash > 1):
            b.set_vars([(pk_dir, ""), (pk_k, 1)])
            with b.repeat(pk_slash - 1):
                b.set_var(pk_dir, join(pk_dir, letter_of(pk_k, pk_bin)))
                b.change_var(pk_k, 1)
            _emit_vfs_call(b, state, VFS_OP_MKDIR, 1, pk_dir)

        _emit_vfs_call(b, state, VFS_OP_WRITE, 1, pk_bin, imp_dec, 0, "user")
        with b.if_(state.vfs_res_err.ne(VFS_OK)):
            cw.write(join("[install] failed: ", pk_bin), COL_TERM_RED)
            b.stop_this_script()

        with b.if_(join("a", pk_data).ne("a")):
            _emit_vfs_call(b, state, VFS_OP_MKDIR, 1, pk_data)

        # Upsert bin|name|icon in /etc/apps.conf
        b.call(
            sh_procs.upsert_conf,
            "/etc/apps.conf",
            "|",
            pk_bin,
            join(pk_bin, join("|", join(pk_name, join("|", pk_icon)))),
            "user",
        )

        # Upsert comma-separated extensions in /etc/assoc.conf
        with b.if_(join("a", pk_assoc).ne("a")):
            b.set_vars([(pk_epos, 1), (pk_ext, "")])
            with b.repeat_until(pk_epos > str_length(pk_assoc) + 1):
                with b.if_else(pk_epos <= str_length(pk_assoc)) as (has_ec, at_eeof):
                    with has_ec:
                        b.set_var(pk_ch, letter_of(pk_epos, pk_assoc))
                    with at_eeof:
                        b.set_var(pk_ch, ",")
                with b.if_else(join("a", pk_ch).eq("a,")) as (ec_y, ec_n):
                    with ec_y:
                        with b.if_(join("a", pk_ext).ne("a")):
                            with b.if_(join("a", letter_of(1, pk_ext)).ne("a.")):
                                b.set_var(pk_ext, join(".", pk_ext))
                            b.call(
                                sh_procs.upsert_conf,
                                "/etc/assoc.conf",
                                "=",
                                pk_ext,
                                join(pk_ext, join("=", pk_bin)),
                                "user",
                            )
                        b.set_var(pk_ext, "")
                    with ec_n:
                        with b.if_(join("a", pk_ch).ne("a ")):
                            b.set_var(pk_ext, join(pk_ext, pk_ch))
                b.change_var(pk_epos, 1)

        cw.write(join("[install] ", join(pk_name, join(" -> ", pk_bin))), COL_TERM_GREEN)
        b.set_vars([(state.wm_req_op, "refresh_launcher"), (state.wm_req_arg, "")])
        b.broadcast_and_wait("wm:cmd")
        b.set_vars([(state.os_dirty, DIRTY_FULL), (state.app_dirty_term, DIRTY_FULL)])

    with b.when_broadcast_received("os:app_install"):
        b.set_var(state.app_install_pending, 0)
        b.ask_and_wait("Paste PENOS_PKG1 package:")
        b.set_var(imp_raw, answer())
        with b.if_(join("a", imp_raw).eq("a")):
            b.stop_this_script()
        b.call(install_pkg_proc, imp_raw)

    with b.when_broadcast_received("sh:exec_ext"):
        b.call(sh_procs.execute, state.sh_ext_cmd)

    with b.when_broadcast_received("assoc:resolve"):
        b.call(sh_procs.assoc_lookup, state.assoc_req_path)

    with b.def_proc("sh_export_fill", [], warp=True) as (export_fill_proc, _):
        b.delete_all(state.export_buf)
        b.set_vars([(exp_len, str_length(state.exp_data)), (exp_i, 1), (exp_line, "")])
        with b.if_(exp_len > 0):
            with b.if_else(not_(contains(state.exp_data, "\n"))) as (single_line, multi_line):
                with single_line:
                    b.add_to_list(state.export_buf, state.exp_data)
                with multi_line:
                    with b.repeat_until(exp_i > exp_len):
                        b.set_var(exp_ch, letter_of(exp_i, state.exp_data))
                        with b.if_else(join("a", exp_ch).eq("a\n")) as (is_enl, not_enl):
                            with is_enl:
                                b.add_to_list(state.export_buf, exp_line)
                                b.set_var(exp_line, "")
                            with not_enl:
                                b.set_var(exp_line, join(exp_line, exp_ch))
                        b.change_var(exp_i, 1)
                    b.add_to_list(state.export_buf, exp_line)

    with b.when_broadcast_received("os:export"):
        b.call(export_fill_proc)
        b.show_list(state.export_buf)
        b.set_var(state.exp_active, 1)
        cw.write(
            join("[export] ", join(state.exp_title, join(" (", join(state.export_buf.length(), " lines)")))),
            COL_TERM_GREEN,
        )
        cw.write("RMB on EXPORT_BUF -> Export | hide: 'export close' or [Close]", COL_TERM_MUTED)
        b.set_vars([(state.os_dirty, DIRTY_FULL), (state.app_dirty_term, DIRTY_FULL)])
        with b.if_(state.os_mode.eq("gui")):
            b.set_vars([(state.wm_req_op, "redraw"), (state.wm_req_arg, "")])
            b.broadcast_and_wait("wm:cmd")

    with b.when_broadcast_received("os:export_close"):
        b.hide_list(state.export_buf)
        b.delete_all(state.export_buf)
        b.set_var(state.exp_active, 0)
        b.set_vars([(state.os_dirty, DIRTY_FULL), (state.app_dirty_term, DIRTY_FULL)])
        with b.if_(state.os_mode.eq("gui")):
            b.set_vars([(state.wm_req_op, "redraw"), (state.wm_req_arg, "")])
            b.broadcast_and_wait("wm:cmd")

    with b.when_broadcast_received("os:tick"):
        b.call(tick_proc)

    with b.when_broadcast_received("os:draw"):
        with b.if_(state.os_mode.eq("tty")):
            b.call(tty_draw_proc)

    with b.when_broadcast_received("app:draw"):
        with b.if_(state.vp_app.eq("term")):
            b.call(tty_draw_proc)

    b.auto_layout()
    return sp

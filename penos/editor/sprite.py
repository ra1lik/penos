"""Text Editor (Editor) sprite: line-based editing in both TTY and WM windows."""
from __future__ import annotations

from sb3gen import (
    BlockBuilder,
    Project,
    Sprite,
    answer,
    ceil,
    floor,
    join,
    letter_of,
    round_,
    str_length,
)

from ..config import (
    COL_ED_BG,
    COL_ED_CUR_LINE,
    COL_ED_GUTTER,
    COL_TERM_ACCENT,
    COL_TERM_AMBER,
    COL_TERM_CYAN,
    COL_TERM_GREEN,
    COL_TERM_MUTED,
    COL_TERM_TEXT,
    COL_WM_BAR,
    COL_WM_BORDER,
    COL_WM_BTN,
    DIRTY_FULL,
    ED_BAR_H,
    ED_FONT_SIZE,
    ED_LINE_H,
    KB_BACKSPACE,
    KB_CHAR,
    KB_DOWN,
    KB_ENTER,
    KB_LEFT,
    KB_RIGHT,
    KB_SCROLL_DOWN,
    KB_SCROLL_UP,
    KB_UP,
    M3_ON_PRIMARY_CONT,
    M3_ON_SURFACE,
    M3_ON_SURFACE_VAR,
    M3_OUTLINE,
    M3_PRIMARY,
    M3_PRIMARY_CONT,
    M3_SECONDARY,
    M3_SECONDARY_CONT,
    M3_SURF_DEFAULT,
    M3_SURF_HIGH,
    M3_SURF_HIGHEST,
    M3_SURF_LOW,
    M3_TERTIARY,
    M3_TERTIARY_CONT,
    SB_HIT_W,
    SB_PAD_R,
    SB_R,
    SB_W,
    SCREEN_H,
    SCREEN_W,
    TTY_CURSOR_BLINK,
    VFS_OK,
    VFS_OP_GET_PATH,
    VFS_OP_READ,
    VFS_OP_RESOLVE,
    VFS_OP_WRITE,
)
from ..shell.shell import _emit_vfs_call
from ..state import DisplayListWriter, OSState


def build_editor_sprite(project: Project, state: OSState) -> Sprite:
    sp = project.add_sprite("Editor", visible=False)
    b = BlockBuilder(sp, project)
    dl = DisplayListWriter(sp, b, state)
    b.set_column("editor_app", header_note="TEXT EDITOR (TTY FULLSCREEN & WM WINDOW)")

    ed_lines = sp.add_list("ED_LINES")
    ed_path = sp.add_var("ed_path", "/home/user/untitled.txt")
    ed_cur_line = sp.add_var("ed_cur_line", 1)
    ed_cur_col = sp.add_var("ed_cur_col", 0)
    ed_scroll = sp.add_var("ed_scroll", 0)
    ed_mod = sp.add_var("ed_mod", 0)
    ed_status = sp.add_var("ed_status", "")

    ed_i = sp.add_var("ed_i", 0)
    ed_n = sp.add_var("ed_n", 0)
    ed_len = sp.add_var("ed_len", 0)
    ed_txt = sp.add_var("ed_txt", "")
    ed_ch = sp.add_var("ed_ch", "")
    ed_line = sp.add_var("ed_line", "")
    ed_left = sp.add_var("ed_left", "")
    ed_right = sp.add_var("ed_right", "")
    ed_vis = sp.add_var("ed_vis", 12)
    ed_vis_draw = sp.add_var("ed_vis_draw", 13)
    ed_row = sp.add_var("ed_row", 0)
    ed_idx = sp.add_var("ed_idx", 0)
    ed_ry = sp.add_var("ed_ry", 0)
    ed_cw = sp.add_var("ed_cw", 7)
    ed_vx = sp.add_var("ed_vx", 0)
    ed_vy = sp.add_var("ed_vy", 0)
    ed_vw = sp.add_var("ed_vw", SCREEN_W)
    ed_vh = sp.add_var("ed_vh", SCREEN_H)
    ed_ev_i = sp.add_var("ed_ev_i", 0)
    ed_ev_n = sp.add_var("ed_ev_n", 0)
    ed_ev_t = sp.add_var("ed_ev_t", 0)
    ed_ev_v = sp.add_var("ed_ev_v", "")
    ed_cx = sp.add_var("ed_cx", 0)
    ed_max_c = sp.add_var("ed_max_c", 40)
    ed_disp = sp.add_var("ed_disp", "")
    ed_max_scr = sp.add_var("ed_max_scr", 0)
    ed_sb_th = sp.add_var("ed_sb_th", 14)
    ed_sb_ty = sp.add_var("ed_sb_ty", 0)
    ed_sb_vis = sp.add_var("ed_sb_vis", 0)
    ed_sb_x0 = sp.add_var("ed_sb_x0", 0)
    ed_sb_x1 = sp.add_var("ed_sb_x1", 0)
    ed_sb_drag = sp.add_var("ed_sb_drag", 0)
    ed_sb_off = sp.add_var("ed_sb_off", 0)
    ed_sb_hover = sp.add_var("ed_sb_hover", 0)
    ed_prev_hov = sp.add_var("ed_prev_hov", 0)
    ed_sb_y = sp.add_var("ed_sb_y", 0)
    ed_sb_h = sp.add_var("ed_sb_h", 0)
    ed_sb_span = sp.add_var("ed_sb_span", 0)
    ed_sb_max = sp.add_var("ed_sb_max", 0)
    ed_sb_page = sp.add_var("ed_sb_page", 1)
    ed_sb_frac = sp.add_var("ed_sb_frac", 0)
    ed_sb_col = sp.add_var("ed_sb_col", M3_OUTLINE)
    ed_cur_on = sp.add_var("ed_cur_on", 1)
    ed_cur_t = sp.add_var("ed_cur_t", 0)

    with b.def_proc("ed_mark_dirty", [], warp=True) as (dirty_proc, _):
        b.set_vars([(state.app_dirty_edit, DIRTY_FULL), (state.os_dirty, DIRTY_FULL)])

    with b.def_proc("ed_clamp_scroll", [], warp=True) as (clamp_scr_proc, _):
        b.set_var(ed_vis, floor((ed_vh - ED_BAR_H - 6) / ED_LINE_H))
        with b.if_(ed_vis < 1):
            b.set_var(ed_vis, 1)
        with b.if_(ed_cur_line <= ed_scroll):
            b.set_var(ed_scroll, ed_cur_line - 1)
        with b.if_(ed_cur_line > ed_scroll + ed_vis):
            b.set_var(ed_scroll, ed_cur_line - ed_vis)
        with b.if_(ed_scroll < 0):
            b.set_var(ed_scroll, 0)

    with b.def_proc("ed_load", ["path"], warp=True) as (load_proc, args):
        (path_arg,) = args
        b.set_var(ed_txt, path_arg)
        with b.if_(ed_txt.eq("")):
            b.set_var(ed_txt, "/home/user/untitled.txt")

        # Resolve canonical path first
        _emit_vfs_call(b, state, VFS_OP_RESOLVE, state.sh_cwd_id, ed_txt)
        with b.if_else(state.vfs_res_err.eq(VFS_OK)) as (ok_res, new_res):
            with ok_res:
                b.set_var(ed_i, state.vfs_res_id)
                _emit_vfs_call(b, state, VFS_OP_GET_PATH, ed_i)
                b.set_var(ed_path, state.vfs_res_data)
            with new_res:
                with b.if_else(letter_of(1, ed_txt).eq("/")) as (is_abs, is_rel):
                    with is_abs:
                        b.set_var(ed_path, ed_txt)
                    with is_rel:
                        with b.if_else(state.sh_cwd_path.eq("/")) as (is_root, sub_d):
                            with is_root:
                                b.set_var(ed_path, join("/", ed_txt))
                            with sub_d:
                                b.set_var(ed_path, join(state.sh_cwd_path, join("/", ed_txt)))

        b.delete_all(ed_lines)
        _emit_vfs_call(b, state, VFS_OP_READ, 1, ed_path)
        with b.if_else(state.vfs_res_err.eq(VFS_OK)) as (has_file, no_file):
            with has_file:
                b.set_var(ed_txt, state.vfs_res_data)
                b.set_vars([(ed_len, str_length(ed_txt)), (ed_i, 1), (ed_line, "")])
                with b.if_else(ed_len <= 0) as (emp_f, non_emp_f):
                    with emp_f:
                        b.add_to_list(ed_lines, "")
                    with non_emp_f:
                        with b.repeat_until(ed_i > ed_len):
                            b.set_var(ed_ch, letter_of(ed_i, ed_txt))
                            with b.if_else(ed_ch.eq("\n")) as (is_nl, not_nl):
                                with is_nl:
                                    b.add_to_list(ed_lines, ed_line)
                                    b.set_var(ed_line, "")
                                with not_nl:
                                    b.set_var(ed_line, join(ed_line, ed_ch))
                            b.change_var(ed_i, 1)
                        b.add_to_list(ed_lines, ed_line)
            with no_file:
                b.add_to_list(ed_lines, "")

        b.set_vars(
            [
                (ed_cur_line, 1),
                (ed_cur_col, 0),
                (ed_scroll, 0),
                (ed_mod, 0),
                (ed_status, ""),
                (ed_cur_on, 1),
                (ed_cur_t, 0),
                (state.ed_title, join("Edit: ", ed_path)),
            ]
        )
        b.call(dirty_proc)

    with b.def_proc("ed_save", [], warp=True) as (save_proc, _):
        b.set_vars([(ed_n, ed_lines.length()), (ed_i, 1), (ed_txt, "")])
        with b.repeat_until(ed_i > ed_n):
            with b.if_else(ed_i.eq(1)) as (first_l, next_l):
                with first_l:
                    b.set_var(ed_txt, ed_lines[1])
                with next_l:
                    b.set_var(ed_txt, join(ed_txt, join("\n", ed_lines[ed_i])))
            b.change_var(ed_i, 1)

        _emit_vfs_call(b, state, VFS_OP_WRITE, 1, ed_path, ed_txt, 0, "user")
        with b.if_else(state.vfs_res_err.eq(VFS_OK)) as (ok_w, err_w):
            with ok_w:
                b.set_vars([(ed_mod, 0), (ed_status, "Saved")])
                b.broadcast_and_wait("fm:refresh")
            with err_w:
                b.set_var(ed_status, "Err!")
        b.call(dirty_proc)

    with b.def_proc("ed_split_line", ["s", "col"], warp=True) as (split_proc, args):
        s_arg, col_arg = args
        b.set_vars([(ed_len, str_length(s_arg)), (ed_left, ""), (ed_right, ""), (ed_i, 1)])
        with b.repeat_until(ed_i > ed_len):
            b.set_var(ed_ch, letter_of(ed_i, s_arg))
            with b.if_else(ed_i <= col_arg) as (in_l, in_r):
                with in_l:
                    b.set_var(ed_left, join(ed_left, ed_ch))
                with in_r:
                    b.set_var(ed_right, join(ed_right, ed_ch))
            b.change_var(ed_i, 1)

    with b.def_proc("ed_add_line", [], warp=True) as (add_line_proc, _):
        b.insert_at(ed_lines, ed_cur_line + 1, "")
        b.change_var(ed_cur_line, 1)
        b.set_vars([(ed_cur_col, 0), (ed_mod, 1), (ed_status, "")])
        b.call(clamp_scr_proc)
        b.call(dirty_proc)

    with b.def_proc("ed_del_line", [], warp=True) as (del_line_proc, _):
        with b.if_else(ed_lines.length() > 1) as (multi_l, one_l):
            with multi_l:
                b.delete_item(ed_lines, ed_cur_line)
                with b.if_(ed_cur_line > ed_lines.length()):
                    b.set_var(ed_cur_line, ed_lines.length())
            with one_l:
                b.replace_item(ed_lines, 1, "")
        b.set_var(ed_len, str_length(ed_lines[ed_cur_line]))
        with b.if_(ed_cur_col > ed_len):
            b.set_var(ed_cur_col, ed_len)
        b.set_vars([(ed_mod, 1), (ed_status, "")])
        b.call(clamp_scr_proc)
        b.call(dirty_proc)

    with b.def_proc("ed_insert_text", ["txt"], warp=True) as (insert_txt_proc, args):
        (txt_arg,) = args
        with b.if_(txt_arg.ne("")):
            b.call(split_proc, ed_lines[ed_cur_line], ed_cur_col)
            b.replace_item(ed_lines, ed_cur_line, join(ed_left, join(txt_arg, ed_right)))
            b.change_var(ed_cur_col, str_length(txt_arg))
            b.set_vars([(ed_mod, 1), (ed_status, "")])
            b.call(dirty_proc)

    with b.def_proc("ed_quit", [], warp=True) as (quit_proc, _):
        with b.if_else(state.os_mode.eq("edit")) as (in_tty_ed, in_gui_ed):
            with in_tty_ed:
                b.set_vars([(state.os_mode, "tty"), (state.os_dirty, DIRTY_FULL)])
            with in_gui_ed:
                b.set_vars([(state.wm_req_op, "close_edit"), (state.wm_req_arg, "")])
                b.broadcast_and_wait("wm:cmd")

    with b.def_proc("ed_run", [], warp=True) as (run_proc, _):
        b.call(save_proc)
        with b.if_(state.os_mode.eq("edit")):
            b.set_vars([(state.os_mode, "tty"), (state.os_dirty, DIRTY_FULL)])
        b.delete_all(state.vm_args)
        b.set_var(ed_len, str_length(ed_path))
        with b.if_else(
            (ed_len >= 3)
            .and_(letter_of(ed_len - 2, ed_path).eq("."))
            .and_(letter_of(ed_len - 1, ed_path).eq("p"))
            .and_(letter_of(ed_len, ed_path).eq("s"))
        ) as (ed_is_ps, ed_chk_assoc):
            with ed_is_ps:
                b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, ed_path), (state.vm_req_arg, "")])
                b.broadcast_and_wait("vm:cmd")
            with ed_chk_assoc:
                b.set_var(state.assoc_req_path, ed_path)
                b.broadcast_and_wait("assoc:resolve")
                with b.if_else(state.assoc_res_app.ne("")) as (ed_ha, ed_na):
                    with ed_ha:
                        b.set_vars(
                            [
                                (state.vm_req_op, "run_file"),
                                (state.vm_req_path, state.assoc_res_app),
                                (state.vm_req_arg, ed_path),
                            ]
                        )
                        b.broadcast_and_wait("vm:cmd")
                    with ed_na:
                        with b.if_else(state.assoc_cfg_app.ne("")) as (ed_miss, ed_raw):
                            with ed_miss:
                                b.set_var(ed_status, join("Missing: ", state.assoc_cfg_app))
                                b.call(dirty_proc)
                            with ed_raw:
                                b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, ed_path), (state.vm_req_arg, "")])
                                b.broadcast_and_wait("vm:cmd")

    with b.def_proc("ed_tick", [], warp=True) as (tick_proc, _):
        with b.if_((state.os_mode.ne("edit")).and_(state.os_mode.ne("gui"))):
            b.set_vars([(ed_sb_drag, 0), (ed_sb_hover, 0)])
            b.stop_this_script()

        with b.if_else(state.os_mode.eq("edit")) as (m_tty, m_gui):
            with m_tty:
                b.set_vars([(ed_vx, 0), (ed_vy, 0), (ed_vw, SCREEN_W), (ed_vh, SCREEN_H)])
            with m_gui:
                b.set_var(ed_i, state.win_app.item_num("edit"))
                with b.if_(ed_i <= 0):
                    b.set_vars([(ed_sb_drag, 0), (ed_sb_hover, 0)])
                    b.stop_this_script()
                b.set_vars(
                    [
                        (ed_vx, state.win_cx[ed_i]),
                        (ed_vy, state.win_cy[ed_i]),
                        (ed_vw, state.win_cw[ed_i]),
                        (ed_vh, state.win_ch[ed_i]),
                    ]
                )

        b.set_var(ed_cw, (state.font_mono_adv * ED_FONT_SIZE) / state.font_unit_h)

        # Active scrollbar thumb drag
        with b.if_(ed_sb_drag.eq(1)):
            with b.if_else(state.ms_down.eq(0)) as (edd_end, edd_cont):
                with edd_end:
                    b.set_var(ed_sb_drag, 0)
                    b.call(dirty_proc)
                with edd_cont:
                    with b.if_((ed_sb_max > 0).and_(ed_sb_span > 0)):
                        b.set_var(ed_sb_frac, (state.ms_y - ed_sb_off - ed_sb_y) / ed_sb_span)
                        b.clamp_var(ed_sb_frac, 0, 1)
                        b.set_var(ed_idx, round_(ed_sb_frac * ed_sb_max))
                        b.clamp_var(ed_idx, 0, ed_sb_max)
                        with b.if_(ed_idx.ne(ed_scroll)):
                            b.set_var(ed_scroll, ed_idx)
                            b.call(dirty_proc)
            b.stop_this_script()

        # Scrollbar hover highlight (zero idle redraws)
        b.set_var(ed_prev_hov, ed_sb_hover)
        b.set_var(ed_sb_hover, 0)
        with b.if_(
            (state.ms_down.eq(0))
            .and_(ed_sb_vis.eq(1))
            .and_((state.os_mode.eq("edit")).or_(state.wm_kb_target.eq("edit")))
            .and_(state.ms_x >= ed_sb_x0)
            .and_(state.ms_x < ed_sb_x1)
            .and_(state.ms_y >= ed_sb_y)
            .and_(state.ms_y < ed_sb_y + ed_sb_h)
        ):
            b.set_var(ed_sb_hover, 1)
        with b.if_(ed_sb_hover.ne(ed_prev_hov)):
            b.call(dirty_proc)

        # Mouse clicks
        with b.if_(
            (state.ms_pressed.eq(1))
            .and_((state.os_mode.eq("edit")).or_(state.wm_ms_target.eq("edit")))
        ):
            # Scrollbar thumb drag / track click (absorbs click)
            with b.if_(
                (ed_sb_vis.eq(1))
                .and_(state.ms_x >= ed_sb_x0)
                .and_(state.ms_x < ed_sb_x1)
                .and_(state.ms_y >= ed_sb_y)
                .and_(state.ms_y < ed_sb_y + ed_sb_h)
            ):
                with b.if_else(
                    (state.ms_y >= ed_sb_ty).and_(state.ms_y < ed_sb_ty + ed_sb_th)
                ) as (ed_hit_th, ed_hit_tr):
                    with ed_hit_th:
                        b.set_vars([(ed_sb_drag, 1), (ed_sb_off, state.ms_y - ed_sb_ty)])
                    with ed_hit_tr:
                        with b.if_else(state.ms_y < ed_sb_ty) as (ed_tr_up, ed_tr_dn):
                            with ed_tr_up:
                                b.change_var(ed_scroll, 0 - ed_sb_page)
                            with ed_tr_dn:
                                b.change_var(ed_scroll, ed_sb_page)
                        b.clamp_var(ed_scroll, 0, ed_sb_max)
                b.call(dirty_proc)
                b.stop_this_script()
            with b.if_else(state.ms_y < ed_vy + ED_BAR_H) as (in_tb, in_body):
                with in_tb:
                    with b.if_((state.ms_x >= ed_vx + 6).and_(state.ms_x < ed_vx + 40)):
                        b.call(save_proc)
                        b.stop_this_script()
                    with b.if_((state.ms_x >= ed_vx + 43).and_(state.ms_x < ed_vx + 71)):
                        b.call(add_line_proc)
                        b.stop_this_script()
                    with b.if_((state.ms_x >= ed_vx + 74).and_(state.ms_x < ed_vx + 102)):
                        b.call(del_line_proc)
                        b.stop_this_script()
                    with b.if_((state.ms_x >= ed_vx + 105).and_(state.ms_x < ed_vx + 129)):
                        b.set_vars([(state.sys_clipboard, ed_lines[ed_cur_line]), (ed_status, "Copied")])
                        b.call(dirty_proc)
                        b.stop_this_script()
                    with b.if_((state.ms_x >= ed_vx + 132).and_(state.ms_x < ed_vx + 156)):
                        with b.if_(state.sys_clipboard.ne("")):
                            b.call(insert_txt_proc, state.sys_clipboard)
                            b.set_var(ed_status, "Pasted")
                        b.stop_this_script()
                    with b.if_((state.ms_x >= ed_vx + 159).and_(state.ms_x < ed_vx + 187)):
                        b.call(run_proc)
                        b.stop_this_script()
                    with b.if_((state.ms_x >= ed_vx + 190).and_(state.ms_x < ed_vx + 222)):
                        b.call(quit_proc)
                        b.stop_this_script()
                with in_body:
                    b.set_var(
                        ed_idx,
                        floor((state.ms_y - (ed_vy + ED_BAR_H + 2)) / ED_LINE_H) + 1 + ed_scroll,
                    )
                    with b.if_((ed_idx >= 1).and_(ed_idx <= ed_lines.length())):
                        b.set_var(ed_cur_line, ed_idx)
                        b.set_var(ed_cur_col, round_((state.ms_x - (ed_vx + 34)) / ed_cw))
                        b.set_var(ed_len, str_length(ed_lines[ed_cur_line]))
                        b.clamp_var(ed_cur_col, 0, ed_len)
                        b.set_vars([(ed_cur_on, 1), (ed_cur_t, 0)])
                        b.call(dirty_proc)

        # Mouse wheel scroll
        with b.if_(
            (state.ms_wheel.ne(0))
            .and_((state.os_mode.eq("edit")).or_(state.wm_wheel_target.eq("edit")))
        ):
            b.set_var(ed_vis, floor((ed_vh - ED_BAR_H - 6) / ED_LINE_H))
            with b.if_(ed_vis < 1):
                b.set_var(ed_vis, 1)
            b.set_var(ed_max_scr, ed_lines.length() - ed_vis)
            with b.if_(ed_max_scr < 0):
                b.set_var(ed_max_scr, 0)
            b.change_var(ed_scroll, 0 - state.ms_wheel * 3)
            b.clamp_var(ed_scroll, 0, ed_max_scr)
            b.call(dirty_proc)

        # Keyboard events
        with b.if_((state.os_mode.eq("gui")).and_(state.wm_kb_target.ne("edit"))):
            b.stop_this_script()

        with b.if_else(state.cfg_cursor_blink.eq(1)) as (ec_on, ec_off):
            with ec_on:
                b.change_var(ed_cur_t, state.os_dt)
                with b.if_(ed_cur_t >= TTY_CURSOR_BLINK):
                    b.change_var(ed_cur_t, -TTY_CURSOR_BLINK)
                    with b.if_(ed_cur_t >= TTY_CURSOR_BLINK):
                        b.set_var(ed_cur_t, 0)
                    b.set_var(ed_cur_on, 1 - ed_cur_on)
                    b.call(dirty_proc)
            with ec_off:
                with b.if_(ed_cur_on.eq(0)):
                    b.set_vars([(ed_cur_on, 1), (ed_cur_t, 0)])
                    b.call(dirty_proc)

        b.set_vars([(ed_ev_n, state.kb_evt_type.length()), (ed_ev_i, 1)])
        with b.if_(ed_ev_n > 0):
            b.set_vars([(ed_cur_on, 1), (ed_cur_t, 0)])
        with b.repeat_until(ed_ev_i > ed_ev_n):
            b.set_vars(
                [(ed_ev_t, state.kb_evt_type[ed_ev_i]), (ed_ev_v, state.kb_evt_val[ed_ev_i])]
            )

            with b.if_(ed_ev_t.eq(KB_CHAR)):
                b.call(split_proc, ed_lines[ed_cur_line], ed_cur_col)
                b.replace_item(ed_lines, ed_cur_line, join(ed_left, join(ed_ev_v, ed_right)))
                b.change_var(ed_cur_col, 1)
                b.set_vars([(ed_mod, 1), (ed_status, "")])
                b.call(dirty_proc)

            with b.if_(ed_ev_t.eq(KB_ENTER)):
                with b.if_else(state.kb_shift.eq(1)) as (sh_ent, norm_ent):
                    with sh_ent:
                        b.set_vars([(state.paste_target, "edit"), (state.paste_pending, 1)])
                        b.stop_this_script()
                    with norm_ent:
                        b.call(split_proc, ed_lines[ed_cur_line], ed_cur_col)
                        b.replace_item(ed_lines, ed_cur_line, ed_left)
                        b.insert_at(ed_lines, ed_cur_line + 1, ed_right)
                        b.change_var(ed_cur_line, 1)
                        b.set_vars([(ed_cur_col, 0), (ed_mod, 1), (ed_status, "")])
                        b.call(clamp_scr_proc)
                        b.call(dirty_proc)

            with b.if_(ed_ev_t.eq(KB_BACKSPACE)):
                with b.if_else(state.kb_shift.eq(1)) as (sh_bs, norm_bs):
                    with sh_bs:
                        b.call(del_line_proc)
                    with norm_bs:
                        with b.if_else(ed_cur_col > 0) as (del_c, merge_l):
                            with del_c:
                                b.call(split_proc, ed_lines[ed_cur_line], ed_cur_col - 1)
                                # Drop first char of ed_right
                                b.set_var(ed_txt, "")
                                b.set_var(ed_i, 2)
                                b.set_var(ed_len, str_length(ed_right))
                                with b.repeat_until(ed_i > ed_len):
                                    b.set_var(ed_txt, join(ed_txt, letter_of(ed_i, ed_right)))
                                    b.change_var(ed_i, 1)
                                b.replace_item(ed_lines, ed_cur_line, join(ed_left, ed_txt))
                                b.change_var(ed_cur_col, -1)
                                b.set_vars([(ed_mod, 1), (ed_status, "")])
                                b.call(dirty_proc)
                            with merge_l:
                                with b.if_(ed_cur_line > 1):
                                    b.set_var(ed_txt, ed_lines[ed_cur_line - 1])
                                    b.set_var(ed_cur_col, str_length(ed_txt))
                                    b.replace_item(
                                        ed_lines,
                                        ed_cur_line - 1,
                                        join(ed_txt, ed_lines[ed_cur_line]),
                                    )
                                    b.delete_item(ed_lines, ed_cur_line)
                                    b.change_var(ed_cur_line, -1)
                                    b.set_vars([(ed_mod, 1), (ed_status, "")])
                                    b.call(clamp_scr_proc)
                                    b.call(dirty_proc)

            with b.if_((ed_ev_t.eq(KB_LEFT)).and_(ed_cur_col > 0)):
                b.change_var(ed_cur_col, -1)
                b.call(dirty_proc)

            with b.if_(ed_ev_t.eq(KB_RIGHT)):
                b.set_var(ed_len, str_length(ed_lines[ed_cur_line]))
                with b.if_(ed_cur_col < ed_len):
                    b.change_var(ed_cur_col, 1)
                    b.call(dirty_proc)

            with b.if_((ed_ev_t.eq(KB_UP)).or_(ed_ev_t.eq(KB_SCROLL_UP))):
                with b.if_(ed_cur_line > 1):
                    b.change_var(ed_cur_line, -1)
                    b.set_var(ed_len, str_length(ed_lines[ed_cur_line]))
                    with b.if_(ed_cur_col > ed_len):
                        b.set_var(ed_cur_col, ed_len)
                    b.call(clamp_scr_proc)
                    b.call(dirty_proc)

            with b.if_((ed_ev_t.eq(KB_DOWN)).or_(ed_ev_t.eq(KB_SCROLL_DOWN))):
                with b.if_(ed_cur_line < ed_lines.length()):
                    b.change_var(ed_cur_line, 1)
                    b.set_var(ed_len, str_length(ed_lines[ed_cur_line]))
                    with b.if_(ed_cur_col > ed_len):
                        b.set_var(ed_cur_col, ed_len)
                    b.call(clamp_scr_proc)
                    b.call(dirty_proc)

            b.change_var(ed_ev_i, 1)

    with b.def_proc("ed_draw", [], warp=True) as (draw_proc, _):
        with b.if_else(state.os_mode.eq("edit")) as (in_tty, in_gui):
            with in_tty:
                with b.if_(state.os_dirty.eq(0)):
                    b.stop_this_script()
                b.set_vars([(ed_vx, 0), (ed_vy, 0), (ed_vw, SCREEN_W), (ed_vh, SCREEN_H)])
            with in_gui:
                b.set_vars(
                    [
                        (ed_vx, state.vp_x),
                        (ed_vy, state.vp_y),
                        (ed_vw, state.vp_w),
                        (ed_vh, state.vp_h),
                    ]
                )

        dl.fill_rect(ed_vx, ed_vy, ed_vw, ed_vh, state.th_surf_low)
        dl.fill_rect(ed_vx, ed_vy, ed_vw, ED_BAR_H, state.th_surf_high)
        dl.line(ed_vx, ed_vy + ED_BAR_H, ed_vx + ed_vw, ed_vy + ED_BAR_H, 1, state.th_outline_var)

        # Toolbar pill buttons
        dl.fill_rrect(ed_vx + 6, ed_vy + 4, 34, 16, 8, M3_SECONDARY_CONT)
        dl.text("Save", ed_vx + 10, ed_vy + 7, 10, M3_SECONDARY, 1)
        dl.fill_rrect(ed_vx + 43, ed_vy + 4, 28, 16, 8, state.th_surf_highest)
        dl.text("+Ln", ed_vx + 47, ed_vy + 7, 10, state.th_on_surface, 1)
        dl.fill_rrect(ed_vx + 74, ed_vy + 4, 28, 16, 8, state.th_surf_highest)
        dl.text("-Ln", ed_vx + 78, ed_vy + 7, 10, state.th_on_surface, 1)
        dl.fill_rrect(ed_vx + 105, ed_vy + 4, 24, 16, 8, state.th_surf_highest)
        dl.text("Cp", ed_vx + 110, ed_vy + 7, 10, state.th_on_surface, 1)
        dl.fill_rrect(ed_vx + 132, ed_vy + 4, 24, 16, 8, state.th_surf_highest)
        dl.text("Ps", ed_vx + 137, ed_vy + 7, 10, state.th_on_surface, 1)
        dl.fill_rrect(ed_vx + 159, ed_vy + 4, 28, 16, 8, state.th_primary_cont)
        dl.text("Run", ed_vx + 163, ed_vy + 7, 10, state.th_on_prim_cont, 1)
        dl.fill_rrect(ed_vx + 190, ed_vy + 4, 32, 16, 8, M3_TERTIARY_CONT)
        dl.text("Quit", ed_vx + 193, ed_vy + 7, 10, M3_TERTIARY, 1)

        b.set_var(ed_cw, (state.font_mono_adv * ED_FONT_SIZE) / state.font_unit_h)
        b.set_var(ed_max_c, floor((ed_vw - 276) / 6))
        with b.if_(ed_max_c < 6):
            b.set_var(ed_max_c, 6)
        with b.if_else(ed_status.ne("")) as (has_st, no_st):
            with has_st:
                dl.text(ed_status, ed_vx + 226, ed_vy + 6, 10, COL_TERM_GREEN, 1)
            with no_st:
                with b.if_else(ed_mod.eq(1)) as (m_y, m_n):
                    with m_y:
                        b.set_var(ed_txt, join("*", ed_path))
                    with m_n:
                        b.set_var(ed_txt, ed_path)
                b.set_var(ed_len, str_length(ed_txt))
                with b.if_else(ed_len <= ed_max_c) as (p_fits, p_clip):
                    with p_fits:
                        b.set_var(ed_disp, ed_txt)
                    with p_clip:
                        b.set_var(ed_disp, "..")
                        b.set_var(ed_i, ed_len - ed_max_c + 3)
                        with b.repeat_until(ed_i > ed_len):
                            b.set_var(ed_disp, join(ed_disp, letter_of(ed_i, ed_txt)))
                            b.change_var(ed_i, 1)
                with b.if_else(ed_mod.eq(1)) as (mc_y, mc_n):
                    with mc_y:
                        dl.text(ed_disp, ed_vx + 226, ed_vy + 6, 10, COL_TERM_AMBER, 1)
                    with mc_n:
                        dl.text(ed_disp, ed_vx + 226, ed_vy + 6, 10, COL_TERM_CYAN, 1)

        dl.text(
            join("L", join(ed_cur_line, join(":", ed_cur_col))),
            ed_vx + ed_vw - 44,
            ed_vy + 6,
            9,
            state.th_muted,
            1,
        )

        b.set_var(ed_vis, floor((ed_vh - ED_BAR_H - 6) / ED_LINE_H))
        with b.if_(ed_vis < 1):
            b.set_var(ed_vis, 1)
        b.set_var(ed_vis_draw, ceil((ed_vh - ED_BAR_H - 3) / ED_LINE_H))
        with b.if_(ed_vis_draw < 0):
            b.set_var(ed_vis_draw, 0)
        b.set_var(ed_max_c, floor((ed_vw - 48) / ed_cw))
        with b.if_(ed_max_c < 10):
            b.set_var(ed_max_c, 10)

        b.set_var(ed_row, 0)
        with b.repeat_until(ed_row >= ed_vis_draw):
            b.set_var(ed_idx, ed_scroll + 1 + ed_row)
            with b.if_(ed_idx <= ed_lines.length()):
                b.set_var(ed_ry, ed_vy + ED_BAR_H + 3 + ed_row * ED_LINE_H)
                with b.if_(ed_idx.eq(ed_cur_line)):
                    dl.fill_rrect(ed_vx + 4, ed_ry, ed_vw - 18, ED_LINE_H, 4, state.th_surf_high)
                dl.text(ed_idx, ed_vx + 6, ed_ry + 2, 10, state.th_muted, 1)

                # Clip text horizontally to ed_max_c chars
                b.set_var(ed_txt, ed_lines[ed_idx])
                b.set_var(ed_len, str_length(ed_txt))
                with b.if_else(ed_len <= ed_max_c) as (fits, trunc):
                    with fits:
                        b.set_var(ed_disp, ed_txt)
                    with trunc:
                        b.set_var(ed_disp, "")
                        b.set_var(ed_i, 1)
                        with b.repeat(ed_max_c):
                            b.set_var(ed_disp, join(ed_disp, letter_of(ed_i, ed_txt)))
                            b.change_var(ed_i, 1)
                dl.text(ed_disp, ed_vx + 34, ed_ry + 2, ED_FONT_SIZE, state.th_on_surface, 1)

                with b.if_((ed_idx.eq(ed_cur_line)).and_((ed_cur_on.eq(1)).or_(state.cfg_cursor_blink.eq(0)))):
                    b.set_var(ed_cx, ed_vx + 34 + ed_cur_col * ed_cw)
                    dl.fill_rect(ed_cx, ed_ry + 1, 2, ED_LINE_H - 2, state.th_primary)
            b.change_var(ed_row, 1)

        b.set_var(ed_sb_vis, 0)
        with b.if_((ed_lines.length() > ed_vis).and_(ed_vh - ED_BAR_H - 8 > 16)):
            b.set_vars(
                [
                    (ed_sb_vis, 1),
                    (ed_sb_max, ed_lines.length() - ed_vis),
                    (ed_sb_x0, ed_vx + ed_vw - SB_HIT_W),
                    (ed_sb_x1, ed_vx + ed_vw),
                    (ed_sb_y, ed_vy + ED_BAR_H + 4),
                    (ed_sb_h, ed_vh - ED_BAR_H - 8),
                    (ed_sb_page, ed_vis - 1),
                ]
            )
            b.max_to(ed_sb_page, 1, ed_sb_page)
            dl.fill_rrect(
                ed_vx + ed_vw - SB_W - SB_PAD_R,
                ed_sb_y,
                SB_W,
                ed_sb_h,
                SB_R,
                state.th_surf_high,
            )
            b.set_var(ed_sb_th, floor((ed_vis / ed_lines.length()) * ed_sb_h))
            b.clamp_var(ed_sb_th, 14, ed_sb_h)
            b.set_var(ed_sb_span, ed_sb_h - ed_sb_th)
            b.set_var(ed_sb_ty, ed_sb_y + floor((ed_scroll / ed_sb_max) * ed_sb_span))
            b.clamp_var(ed_sb_ty, ed_sb_y, ed_sb_y + ed_sb_span)
            with b.if_else(ed_sb_drag.eq(1)) as (esc_d, esc_nd):
                with esc_d:
                    b.set_var(ed_sb_col, state.th_primary)
                with esc_nd:
                    with b.if_else(ed_sb_hover.eq(1)) as (esc_h, esc_n):
                        with esc_h:
                            b.set_var(ed_sb_col, state.th_on_surf_var)
                        with esc_n:
                            b.set_var(ed_sb_col, state.th_outline)
            dl.fill_rrect(
                ed_vx + ed_vw - SB_W - SB_PAD_R,
                ed_sb_ty,
                SB_W,
                ed_sb_th,
                SB_R,
                ed_sb_col,
            )

        with b.if_(state.os_mode.eq("edit")):
            b.set_var(state.os_dirty, 0)

    with b.when_broadcast_received("os:init_apps"):
        b.hide()
        b.set_vars([(ed_sb_drag, 0), (ed_sb_hover, 0), (ed_sb_vis, 0), (ed_cur_on, 1), (ed_cur_t, 0)])
        b.delete_all(ed_lines)
        b.add_to_list(ed_lines, "")

    with b.when_broadcast_received("ed:open"):
        b.call(load_proc, state.ed_req_path)

    with b.when_broadcast_received("os:paste"):
        with b.if_(state.paste_target.eq("edit")):
            b.set_var(state.paste_pending, 0)
            b.ask_and_wait("Paste text into Editor:")
            b.call(insert_txt_proc, answer())

    with b.when_broadcast_received("os:tick"):
        b.call(tick_proc)

    with b.when_broadcast_received("os:draw"):
        with b.if_(state.os_mode.eq("edit")):
            b.call(draw_proc)

    with b.when_broadcast_received("app:draw"):
        with b.if_(state.vp_app.eq("edit")):
            b.call(draw_proc)

    b.auto_layout()
    return sp

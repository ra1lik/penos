"""Graphical File Manager (Files) sprite running inside any WM viewport via VFS syscalls."""
from __future__ import annotations

from sb3gen import (
    BlockBuilder,
    Project,
    Sprite,
    ceil,
    contains,
    floor,
    join,
    letter_of,
    round_,
    str_length,
    timer,
)

from ..config import (
    COL_FM_BG,
    COL_FM_SEL,
    COL_TERM_ACCENT,
    COL_TERM_AMBER,
    COL_TERM_CYAN,
    COL_TERM_MUTED,
    COL_TERM_TEXT,
    COL_WM_BAR,
    COL_WM_BORDER,
    COL_WM_BTN,
    DIRTY_FULL,
    FM_BAR_H,
    FM_ROW_H,
    ICON_FILE,
    ICON_FILES,
    ICON_PS,
    ICON_UP,
    ICON_VECTOR,
    KB_BACKSPACE,
    KB_CHAR,
    KB_DOWN,
    KB_ENTER,
    KB_SCROLL_DOWN,
    KB_SCROLL_UP,
    KB_UP,
    M3_AMBER,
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
    VFS_OK,
    VFS_OP_GET_PATH,
    VFS_OP_LIST,
    VFS_OP_READ,
    VFS_OP_RESOLVE,
)
from ..shell.shell import _emit_vfs_call
from ..state import ConsoleWriter, DisplayListWriter, OSState


def build_files_sprite(project: Project, state: OSState) -> Sprite:
    sp = project.add_sprite("Files", visible=False)
    b = BlockBuilder(sp, project)
    dl = DisplayListWriter(sp, b, state)
    cw = ConsoleWriter(sp, b, state)
    b.set_column("files_app", header_note="GRAPHICAL FILE MANAGER (VFS CLIENT, WM-AGNOSTIC)")

    fm_cwd_id = sp.add_var("fm_cwd_id", 1)
    fm_cwd_path = sp.add_var("fm_cwd_path", "/")
    fm_mode = sp.add_var("fm_mode", 0)  # 0 = directory list, 1 = text file viewer
    fm_sel = sp.add_var("fm_sel", 1)
    fm_scroll = sp.add_var("fm_scroll", 0)
    fm_file_name = sp.add_var("fm_file_name", "")

    fm_ids = sp.add_list("FM_IDS")
    fm_names = sp.add_list("FM_NAMES")
    fm_types = sp.add_list("FM_TYPES")
    fm_sizes = sp.add_list("FM_SIZES")
    fm_lines = sp.add_list("FM_LINES")

    fm_i = sp.add_var("fm_i", 0)
    fm_n = sp.add_var("fm_n", 0)
    fm_vid = sp.add_var("fm_vid", 0)
    fm_vis = sp.add_var("fm_vis", 10)
    fm_vis_draw = sp.add_var("fm_vis_draw", 11)
    fm_max_scr = sp.add_var("fm_max_scr", 0)
    fm_row = sp.add_var("fm_row", 0)
    fm_idx = sp.add_var("fm_idx", 0)
    fm_ry = sp.add_var("fm_ry", 0)
    fm_tp = sp.add_var("fm_tp", "")
    fm_txt = sp.add_var("fm_txt", "")
    fm_len = sp.add_var("fm_len", 0)
    fm_ch = sp.add_var("fm_ch", "")
    fm_line = sp.add_var("fm_line", "")
    ev_i = sp.add_var("fm_ev_i", 0)
    ev_n = sp.add_var("fm_ev_n", 0)
    ev_t = sp.add_var("fm_ev_t", 0)
    ev_v = sp.add_var("fm_ev_v", "")
    fm_sb_th = sp.add_var("fm_sb_th", 14)
    fm_sb_ty = sp.add_var("fm_sb_ty", 0)
    fm_total = sp.add_var("fm_total", 0)
    fm_sb_vis = sp.add_var("fm_sb_vis", 0)
    fm_sb_x0 = sp.add_var("fm_sb_x0", 0)
    fm_sb_x1 = sp.add_var("fm_sb_x1", 0)
    fm_sb_drag = sp.add_var("fm_sb_drag", 0)
    fm_sb_off = sp.add_var("fm_sb_off", 0)
    fm_sb_hover = sp.add_var("fm_sb_hover", 0)
    fm_prev_hov = sp.add_var("fm_prev_hov", 0)
    fm_sb_y = sp.add_var("fm_sb_y", 0)
    fm_sb_h = sp.add_var("fm_sb_h", 0)
    fm_sb_span = sp.add_var("fm_sb_span", 0)
    fm_sb_max = sp.add_var("fm_sb_max", 0)
    fm_sb_page = sp.add_var("fm_sb_page", 1)
    fm_sb_frac = sp.add_var("fm_sb_frac", 0)
    fm_sb_col = sp.add_var("fm_sb_col", M3_OUTLINE)
    fm_ic_id = sp.add_var("fm_ic_id", ICON_FILE)
    fm_ic_col = sp.add_var("fm_ic_col", M3_PRIMARY)
    fm_status = sp.add_var("fm_status", "")
    fm_click_t = sp.add_var("fm_click_t", -10)
    fm_click_idx = sp.add_var("fm_click_idx", 0)

    with b.def_proc(
        "fm_load_dir",
        ["dir_id"],
        warp=True,
        comment="Load directory entries for dir_id via VFS_OP_LIST (dirs first, then files).",
    ) as (load_dir_proc, args):
        (dir_id,) = args
        b.set_var(fm_cwd_id, dir_id)
        _emit_vfs_call(b, state, VFS_OP_GET_PATH, dir_id)
        b.set_var(fm_cwd_path, state.vfs_res_data)
        _emit_vfs_call(b, state, VFS_OP_LIST, dir_id)

        b.delete_all(fm_ids)
        b.delete_all(fm_names)
        b.delete_all(fm_types)
        b.delete_all(fm_sizes)

        with b.if_(fm_cwd_id > 1):
            b.add_to_list(fm_ids, state.vfs_parent[fm_cwd_id])
            b.add_to_list(fm_names, "..")
            b.add_to_list(fm_types, "up")
            b.add_to_list(fm_sizes, "<up>")

        b.set_var(fm_n, state.vfs_out_ids.length())
        # Pass 1: directories
        b.set_var(fm_i, 1)
        with b.repeat_until(fm_i > fm_n):
            with b.if_(state.vfs_out_types[fm_i].eq("d")):
                b.add_to_list(fm_ids, state.vfs_out_ids[fm_i])
                b.add_to_list(fm_names, state.vfs_out_names[fm_i])
                b.add_to_list(fm_types, "d")
                b.add_to_list(fm_sizes, "<dir>")
            b.change_var(fm_i, 1)

        # Pass 2: files
        b.set_var(fm_i, 1)
        with b.repeat_until(fm_i > fm_n):
            with b.if_(state.vfs_out_types[fm_i].eq("f")):
                b.set_var(fm_vid, state.vfs_out_ids[fm_i])
                b.add_to_list(fm_ids, fm_vid)
                b.add_to_list(fm_names, state.vfs_out_names[fm_i])
                b.add_to_list(fm_types, "f")
                b.add_to_list(fm_sizes, join(str_length(state.vfs_data[fm_vid]), " B"))
            b.change_var(fm_i, 1)

        with b.if_else(fm_names.length() > 0) as (has_items, no_items):
            with has_items:
                b.set_var(fm_sel, 1)
            with no_items:
                b.set_var(fm_sel, 0)
        b.set_vars([(fm_scroll, 0), (fm_mode, 0), (fm_status, ""), (fm_click_idx, 0), (fm_click_t, -10)])

    with b.def_proc(
        "fm_open_file",
        ["fname"],
        warp=True,
        comment="Read text file via VFS_OP_READ and split lines into FM_LINES.",
    ) as (open_file_proc, args):
        (fname,) = args
        _emit_vfs_call(b, state, VFS_OP_READ, fm_cwd_id, fname)
        with b.if_(state.vfs_res_err.ne(VFS_OK)):
            b.stop_this_script()

        b.delete_all(fm_lines)
        b.set_var(fm_txt, state.vfs_res_data)
        b.set_vars([(fm_len, str_length(fm_txt)), (fm_i, 1), (fm_line, "")])
        with b.if_else(fm_len <= 0) as (empty_f, non_empty_f):
            with empty_f:
                b.add_to_list(fm_lines, "(empty file)")
            with non_empty_f:
                with b.repeat_until(fm_i > fm_len):
                    b.set_var(fm_ch, letter_of(fm_i, fm_txt))
                    with b.if_else(fm_ch.eq("\n")) as (is_nl, not_nl):
                        with is_nl:
                            b.add_to_list(fm_lines, fm_line)
                            b.set_var(fm_line, "")
                        with not_nl:
                            b.set_var(fm_line, join(fm_line, fm_ch))
                    b.change_var(fm_i, 1)
                b.add_to_list(fm_lines, fm_line)

        b.set_vars([(fm_file_name, fname), (fm_mode, 1), (fm_scroll, 0)])

    with b.def_proc("fm_full_path", ["fname"], warp=True) as (fpath_proc, args):
        (fname,) = args
        with b.if_else(fm_cwd_path.eq("/")) as (is_r, sub_r):
            with is_r:
                b.set_var(fm_txt, join("/", fname))
            with sub_r:
                b.set_var(fm_txt, join(fm_cwd_path, join("/", fname)))

    with b.def_proc("fm_edit_name", ["fname"], warp=True) as (edit_name_proc, args):
        (fname,) = args
        b.call(fpath_proc, fname)
        b.set_var(state.ed_req_path, fm_txt)
        b.broadcast_and_wait("ed:open")
        b.set_vars([(state.wm_req_op, "open"), (state.wm_req_arg, "edit")])
        b.broadcast_and_wait("wm:cmd")

    with b.def_proc("fm_smart_open", ["fname"], warp=True) as (smart_open_proc, args):
        (fname,) = args
        b.set_var(fm_status, "")
        b.call(fpath_proc, fname)
        b.set_var(fm_len, str_length(fname))
        with b.if_(
            (fm_len >= 3)
            .and_(letter_of(fm_len - 2, fname).eq("."))
            .and_(letter_of(fm_len - 1, fname).eq("p"))
            .and_(letter_of(fm_len, fname).eq("s"))
        ):
            b.delete_all(state.vm_args)
            b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, fm_txt), (state.vm_req_arg, "")])
            b.broadcast_and_wait("vm:cmd")
            b.stop_this_script()
        b.set_var(state.assoc_req_path, fm_txt)
        b.broadcast_and_wait("assoc:resolve")
        with b.if_(state.assoc_res_app.ne("")):
            b.delete_all(state.vm_args)
            b.set_vars(
                [
                    (state.vm_req_op, "run_file"),
                    (state.vm_req_path, state.assoc_res_app),
                    (state.vm_req_arg, fm_txt),
                ]
            )
            b.broadcast_and_wait("vm:cmd")
            b.stop_this_script()
        with b.if_(state.assoc_cfg_app.ne("")):
            b.set_var(fm_status, join("Missing: ", state.assoc_cfg_app))
            cw.write(join("files: ", join(state.assoc_cfg_app, " not installed in VFS")), COL_TERM_AMBER)
            b.set_vars([(state.app_dirty_files, DIRTY_FULL), (state.app_dirty_term, DIRTY_FULL)])
            b.stop_this_script()
        b.call(edit_name_proc, fname)

    with b.def_proc("fm_activate_sel", [], warp=True) as (activate_proc, _):
        with b.if_((fm_sel < 1).or_(fm_sel > fm_names.length())):
            b.stop_this_script()
        b.set_var(fm_tp, fm_types[fm_sel])
        with b.if_((fm_tp.eq("up")).or_(fm_tp.eq("d"))):
            b.call(load_dir_proc, fm_ids[fm_sel])
            b.stop_this_script()
        with b.if_(fm_tp.eq("f")):
            b.call(smart_open_proc, fm_names[fm_sel])

    with b.def_proc("fm_copy_path", [], warp=True) as (copy_path_proc, _):
        with b.if_else(fm_mode.eq(1)) as (cp_file, cp_dir):
            with cp_file:
                b.call(fpath_proc, fm_file_name)
            with cp_dir:
                with b.if_((fm_sel < 1).or_(fm_sel > fm_names.length())):
                    b.stop_this_script()
                with b.if_else(fm_types[fm_sel].eq("up")) as (cp_up, cp_item):
                    with cp_up:
                        b.set_var(fm_txt, fm_cwd_path)
                    with cp_item:
                        b.call(fpath_proc, fm_names[fm_sel])
        b.set_var(state.sys_clipboard, fm_txt)
        b.set_var(fm_status, join("Copied: ", fm_txt))
        b.set_var(state.app_dirty_files, DIRTY_FULL)

    with b.def_proc("fm_tick", [], warp=True) as (tick_proc, _):
        with b.if_(state.os_mode.ne("gui")):
            b.set_vars([(fm_sb_drag, 0), (fm_sb_hover, 0)])
            b.stop_this_script()

        # Active scrollbar thumb drag
        with b.if_(fm_sb_drag.eq(1)):
            with b.if_else(state.ms_down.eq(0)) as (fmd_end, fmd_cont):
                with fmd_end:
                    b.set_vars([(fm_sb_drag, 0), (state.app_dirty_files, DIRTY_FULL)])
                with fmd_cont:
                    with b.if_((fm_sb_max > 0).and_(fm_sb_span > 0)):
                        b.set_var(fm_sb_frac, (state.ms_y - fm_sb_off - fm_sb_y) / fm_sb_span)
                        b.clamp_var(fm_sb_frac, 0, 1)
                        b.set_var(fm_idx, round_(fm_sb_frac * fm_sb_max))
                        b.clamp_var(fm_idx, 0, fm_sb_max)
                        with b.if_(fm_idx.ne(fm_scroll)):
                            b.set_var(fm_scroll, fm_idx)
                            b.set_var(state.app_dirty_files, DIRTY_FULL)
            b.stop_this_script()

        # Scrollbar hover highlight (zero idle redraws)
        b.set_var(fm_prev_hov, fm_sb_hover)
        b.set_var(fm_sb_hover, 0)
        with b.if_(
            (state.ms_down.eq(0))
            .and_(fm_sb_vis.eq(1))
            .and_(state.wm_kb_target.eq("files"))
            .and_(state.ms_x >= fm_sb_x0)
            .and_(state.ms_x < fm_sb_x1)
            .and_(state.ms_y >= fm_sb_y)
            .and_(state.ms_y < fm_sb_y + fm_sb_h)
        ):
            b.set_var(fm_sb_hover, 1)
        with b.if_(fm_sb_hover.ne(fm_prev_hov)):
            b.set_var(state.app_dirty_files, DIRTY_FULL)

        # Mouse click inside client rect (routed by Session, vp_* set by set_vp_proc)
        with b.if_((state.wm_ms_target.eq("files")).and_(state.ms_pressed.eq(1))):
            # Scrollbar thumb drag / track click (absorbs click)
            with b.if_(
                (fm_sb_vis.eq(1))
                .and_(state.ms_x >= fm_sb_x0)
                .and_(state.ms_x < fm_sb_x1)
                .and_(state.ms_y >= fm_sb_y)
                .and_(state.ms_y < fm_sb_y + fm_sb_h)
            ):
                with b.if_else(
                    (state.ms_y >= fm_sb_ty).and_(state.ms_y < fm_sb_ty + fm_sb_th)
                ) as (fm_hit_th, fm_hit_tr):
                    with fm_hit_th:
                        b.set_vars([(fm_sb_drag, 1), (fm_sb_off, state.ms_y - fm_sb_ty)])
                    with fm_hit_tr:
                        with b.if_else(state.ms_y < fm_sb_ty) as (fm_tr_up, fm_tr_dn):
                            with fm_tr_up:
                                b.change_var(fm_scroll, 0 - fm_sb_page)
                            with fm_tr_dn:
                                b.change_var(fm_scroll, fm_sb_page)
                        b.clamp_var(fm_scroll, 0, fm_sb_max)
                b.set_var(state.app_dirty_files, DIRTY_FULL)
                b.stop_this_script()
            with b.if_else(state.ms_y < state.vp_y + FM_BAR_H) as (in_tb, in_body):
                with in_tb:
                    with b.if_else(fm_mode.eq(0)) as (tb_dir, tb_file):
                        with tb_dir:
                            with b.if_((state.ms_x < state.vp_x + 36).and_(fm_cwd_id > 1)):
                                b.call(load_dir_proc, state.vfs_parent[fm_cwd_id])
                                b.set_var(state.app_dirty_files, DIRTY_FULL)
                                b.stop_this_script()
                            with b.if_(state.ms_x >= state.vp_x + state.vp_w - 40):
                                b.call(load_dir_proc, fm_cwd_id)
                                b.set_var(state.app_dirty_files, DIRTY_FULL)
                                b.stop_this_script()
                            with b.if_(
                                (state.ms_x >= state.vp_x + state.vp_w - 78)
                                .and_(state.ms_x < state.vp_x + state.vp_w - 44)
                            ):
                                with b.if_((fm_sel >= 1).and_(fm_sel <= fm_names.length())):
                                    with b.if_(fm_types[fm_sel].eq("f")):
                                        b.call(edit_name_proc, fm_names[fm_sel])
                                b.stop_this_script()
                            with b.if_(
                                (state.ms_x >= state.vp_x + state.vp_w - 114)
                                .and_(state.ms_x < state.vp_x + state.vp_w - 82)
                            ):
                                with b.if_((fm_sel >= 1).and_(fm_sel <= fm_names.length())):
                                    with b.if_(fm_types[fm_sel].eq("f")):
                                        b.call(smart_open_proc, fm_names[fm_sel])
                                b.stop_this_script()
                            with b.if_(
                                (state.ms_x >= state.vp_x + state.vp_w - 150)
                                .and_(state.ms_x < state.vp_x + state.vp_w - 118)
                            ):
                                b.set_vars(
                                    [
                                        (state.imp_dir, fm_cwd_path),
                                        (state.imp_path, ""),
                                        (state.imp_pending, 1),
                                    ]
                                )
                                b.stop_this_script()
                            with b.if_(
                                (state.ms_x >= state.vp_x + state.vp_w - 178)
                                .and_(state.ms_x < state.vp_x + state.vp_w - 154)
                            ):
                                b.call(copy_path_proc)
                                b.stop_this_script()
                        with tb_file:
                            with b.if_(state.ms_x < state.vp_x + 44):
                                b.call(load_dir_proc, fm_cwd_id)
                                b.set_var(state.app_dirty_files, DIRTY_FULL)
                                b.stop_this_script()
                            with b.if_((state.ms_x >= state.vp_x + 48).and_(state.ms_x < state.vp_x + 82)):
                                b.call(edit_name_proc, fm_file_name)
                                b.stop_this_script()
                            with b.if_((state.ms_x >= state.vp_x + 86).and_(state.ms_x < state.vp_x + 118)):
                                b.call(smart_open_proc, fm_file_name)
                                b.stop_this_script()
                            with b.if_((state.ms_x >= state.vp_x + 122).and_(state.ms_x < state.vp_x + 146)):
                                b.call(copy_path_proc)
                                b.stop_this_script()
                with in_body:
                    with b.if_((fm_mode.eq(0)).and_(state.ms_y >= state.vp_y + FM_BAR_H + 4)):
                        b.set_var(
                            fm_idx,
                            floor((state.ms_y - (state.vp_y + FM_BAR_H + 4)) / FM_ROW_H) + 1 + fm_scroll,
                        )
                        with b.if_((fm_idx >= 1).and_(fm_idx <= fm_names.length())):
                            with b.if_else(
                                (fm_types[fm_idx].ne("f")).or_(state.kb_shift.eq(1))
                            ) as (act_dir, chk_file):
                                with act_dir:
                                    b.set_vars([(fm_sel, fm_idx), (fm_click_idx, 0)])
                                    b.call(activate_proc)
                                with chk_file:
                                    b.set_var(fm_sb_frac, timer())
                                    with b.if_else(
                                        (fm_idx.eq(fm_click_idx))
                                        .and_((fm_sb_frac - fm_click_t) * 1000 <= state.cfg_dblclick_ms)
                                    ) as (dbl_yes, dbl_no):
                                        with dbl_yes:
                                            b.set_vars([(fm_sel, fm_idx), (fm_click_idx, 0), (fm_click_t, -10)])
                                            b.call(activate_proc)
                                        with dbl_no:
                                            b.set_vars(
                                                [
                                                    (fm_sel, fm_idx),
                                                    (fm_status, ""),
                                                    (fm_click_idx, fm_idx),
                                                    (fm_click_t, fm_sb_frac),
                                                ]
                                            )
                            b.set_var(state.app_dirty_files, DIRTY_FULL)

        # Mouse wheel scroll (works on hover even if window is unfocused)
        with b.if_((state.ms_wheel.ne(0)).and_(state.wm_wheel_target.eq("files"))):
            b.set_var(fm_idx, state.win_app.item_num("files"))
            with b.if_else(fm_idx > 0) as (has_fs, no_fs):
                with has_fs:
                    b.set_var(fm_vis, floor((state.win_ch[fm_idx] - FM_BAR_H - 8) / FM_ROW_H))
                with no_fs:
                    b.set_var(fm_vis, floor((state.vp_h - FM_BAR_H - 8) / FM_ROW_H))
            with b.if_(fm_vis < 1):
                b.set_var(fm_vis, 1)
            with b.if_else(fm_mode.eq(0)) as (wt_dir, wt_file):
                with wt_dir:
                    b.set_var(fm_total, fm_names.length())
                with wt_file:
                    b.set_var(fm_total, fm_lines.length())
            b.set_var(fm_max_scr, fm_total - fm_vis)
            with b.if_(fm_max_scr < 0):
                b.set_var(fm_max_scr, 0)
            b.change_var(fm_scroll, 0 - state.ms_wheel * 2)
            b.clamp_var(fm_scroll, 0, fm_max_scr)
            b.set_var(state.app_dirty_files, DIRTY_FULL)

        # Keyboard navigation when focused
        with b.if_(state.wm_kb_target.ne("files")):
            b.stop_this_script()

        with b.if_else(fm_status.ne("")) as (has_st_v, no_st_v):
            with has_st_v:
                b.set_var(fm_vis, floor((state.vp_h - FM_BAR_H - 26) / FM_ROW_H))
                b.set_var(fm_vis_draw, ceil((state.vp_h - FM_BAR_H - 22) / FM_ROW_H))
            with no_st_v:
                b.set_var(fm_vis, floor((state.vp_h - FM_BAR_H - 8) / FM_ROW_H))
                b.set_var(fm_vis_draw, ceil((state.vp_h - FM_BAR_H - 4) / FM_ROW_H))
        with b.if_(fm_vis < 1):
            b.set_var(fm_vis, 1)
        with b.if_(fm_vis_draw < 0):
            b.set_var(fm_vis_draw, 0)

        b.set_vars([(ev_n, state.kb_evt_type.length()), (ev_i, 1)])
        with b.repeat_until(ev_i > ev_n):
            b.set_vars([(ev_t, state.kb_evt_type[ev_i]), (ev_v, state.kb_evt_val[ev_i])])

            with b.if_((ev_t.eq(KB_UP)).or_(ev_t.eq(KB_SCROLL_UP))):
                b.set_var(fm_status, "")
                with b.if_else(fm_mode.eq(0)) as (u_dir, u_file):
                    with u_dir:
                        with b.if_(fm_sel > 1):
                            b.change_var(fm_sel, -1)
                        with b.if_(fm_sel <= fm_scroll):
                            b.set_var(fm_scroll, fm_sel - 1)
                            with b.if_(fm_scroll < 0):
                                b.set_var(fm_scroll, 0)
                    with u_file:
                        with b.if_(fm_scroll > 0):
                            b.change_var(fm_scroll, -1)
                b.set_var(state.app_dirty_files, DIRTY_FULL)

            with b.if_((ev_t.eq(KB_DOWN)).or_(ev_t.eq(KB_SCROLL_DOWN))):
                b.set_var(fm_status, "")
                with b.if_else(fm_mode.eq(0)) as (d_dir, d_file):
                    with d_dir:
                        with b.if_(fm_sel < fm_names.length()):
                            b.change_var(fm_sel, 1)
                        with b.if_(fm_sel > fm_scroll + fm_vis):
                            b.set_var(fm_scroll, fm_sel - fm_vis)
                    with d_file:
                        b.set_var(fm_max_scr, fm_lines.length() - fm_vis)
                        with b.if_(fm_max_scr < 0):
                            b.set_var(fm_max_scr, 0)
                        with b.if_(fm_scroll < fm_max_scr):
                            b.change_var(fm_scroll, 1)
                b.set_var(state.app_dirty_files, DIRTY_FULL)

            with b.if_((ev_t.eq(KB_ENTER)).and_(fm_mode.eq(0))):
                b.call(activate_proc)
                b.set_var(state.app_dirty_files, DIRTY_FULL)

            with b.if_(ev_t.eq(KB_BACKSPACE)):
                with b.if_else(fm_mode.eq(1)) as (b_file, b_dir):
                    with b_file:
                        b.call(load_dir_proc, fm_cwd_id)
                        b.set_var(state.app_dirty_files, DIRTY_FULL)
                    with b_dir:
                        with b.if_(fm_cwd_id > 1):
                            b.call(load_dir_proc, state.vfs_parent[fm_cwd_id])
                            b.set_var(state.app_dirty_files, DIRTY_FULL)

            with b.if_((ev_t.eq(KB_CHAR)).and_((ev_v.eq("c")).or_(ev_v.eq("C")))):
                b.call(copy_path_proc)

            b.change_var(ev_i, 1)

    with b.def_proc(
        "fm_draw",
        [],
        warp=True,
        comment="Draw Files UI strictly inside (vp_x, vp_y, vp_w, vp_h); no clip_reset/clear.",
    ) as (draw_proc, _):
        dl.fill_rect(state.vp_x, state.vp_y, state.vp_w, state.vp_h, state.th_surf_low)
        dl.fill_rect(state.vp_x, state.vp_y, state.vp_w, FM_BAR_H, state.th_surf_high)
        dl.line(
            state.vp_x,
            state.vp_y + FM_BAR_H,
            state.vp_x + state.vp_w,
            state.vp_y + FM_BAR_H,
            1,
            state.th_outline_var,
        )

        with b.if_else(fm_status.ne("")) as (has_st_v, no_st_v):
            with has_st_v:
                b.set_var(fm_vis, floor((state.vp_h - FM_BAR_H - 26) / FM_ROW_H))
                b.set_var(fm_vis_draw, ceil((state.vp_h - FM_BAR_H - 22) / FM_ROW_H))
            with no_st_v:
                b.set_var(fm_vis, floor((state.vp_h - FM_BAR_H - 8) / FM_ROW_H))
                b.set_var(fm_vis_draw, ceil((state.vp_h - FM_BAR_H - 4) / FM_ROW_H))
        with b.if_(fm_vis < 1):
            b.set_var(fm_vis, 1)
        with b.if_(fm_vis_draw < 0):
            b.set_var(fm_vis_draw, 0)

        with b.if_else(fm_mode.eq(0)) as (draw_dir, draw_file):
            with draw_dir:
                dl.fill_rrect(state.vp_x + 6, state.vp_y + 4, 28, 16, 8, state.th_surf_highest)
                dl.text("Up", state.vp_x + 13, state.vp_y + 7, 10, state.th_on_surface, 1)
                dl.clip_push(state.vp_x + 38, state.vp_y + 2, state.vp_w - 220, FM_BAR_H - 4)
                dl.text(fm_cwd_path, state.vp_x + 40, state.vp_y + 7, 10, COL_TERM_CYAN, 1)
                dl.clip_pop()
                dl.fill_rrect(state.vp_x + state.vp_w - 178, state.vp_y + 4, 24, 16, 8, state.th_surf_highest)
                dl.text("Cp", state.vp_x + state.vp_w - 173, state.vp_y + 7, 10, state.th_on_surface, 1)
                dl.fill_rrect(state.vp_x + state.vp_w - 150, state.vp_y + 4, 32, 16, 8, state.th_surf_highest)
                dl.text("Imp", state.vp_x + state.vp_w - 144, state.vp_y + 7, 10, COL_TERM_AMBER, 1)
                dl.fill_rrect(state.vp_x + state.vp_w - 114, state.vp_y + 4, 32, 16, 8, M3_SECONDARY_CONT)
                dl.text("Run", state.vp_x + state.vp_w - 108, state.vp_y + 7, 10, M3_SECONDARY, 1)
                dl.fill_rrect(state.vp_x + state.vp_w - 78, state.vp_y + 4, 34, 16, 8, state.th_primary_cont)
                dl.text("Edit", state.vp_x + state.vp_w - 74, state.vp_y + 7, 10, state.th_on_prim_cont, 1)
                dl.fill_rrect(state.vp_x + state.vp_w - 40, state.vp_y + 4, 32, 16, 8, state.th_surf_highest)
                dl.text("Ref", state.vp_x + state.vp_w - 34, state.vp_y + 7, 10, state.th_on_surf_var, 1)

                with b.if_(fm_status.ne("")):
                    dl.clip_push(state.vp_x, state.vp_y + FM_BAR_H, state.vp_w, state.vp_h - FM_BAR_H - 22)
                b.set_var(fm_row, 0)
                with b.repeat_until(fm_row >= fm_vis_draw):
                    b.set_var(fm_idx, fm_scroll + 1 + fm_row)
                    with b.if_(fm_idx <= fm_names.length()):
                        b.set_var(fm_ry, state.vp_y + FM_BAR_H + 4 + fm_row * FM_ROW_H)
                        with b.if_(fm_idx.eq(fm_sel)):
                            dl.fill_rrect(state.vp_x + 6, fm_ry, state.vp_w - 20, 16, 6, state.th_primary_cont)
                        b.set_var(fm_tp, fm_types[fm_idx])
                        with b.if_(fm_tp.eq("up")):
                            dl.icon(ICON_UP, state.vp_x + 10, fm_ry + 3, 10, COL_TERM_AMBER)
                            dl.text(
                                fm_names[fm_idx], state.vp_x + 24, fm_ry + 3, 11, COL_TERM_AMBER, 1
                            )
                        with b.if_(fm_tp.eq("d")):
                            dl.icon(ICON_FILES, state.vp_x + 10, fm_ry + 3, 10, COL_TERM_CYAN)
                            dl.text(
                                fm_names[fm_idx], state.vp_x + 24, fm_ry + 3, 11, state.th_on_surface, 1
                            )
                            dl.text(
                                "dir",
                                state.vp_x + state.vp_w - 48,
                                fm_ry + 3,
                                10,
                                state.th_muted,
                                1,
                            )
                        with b.if_(fm_tp.eq("f")):
                            b.set_vars([(fm_ic_id, ICON_FILE), (fm_ic_col, state.th_primary)])
                            with b.if_(contains(fm_names[fm_idx], ".ps")):
                                b.set_vars([(fm_ic_id, ICON_PS), (fm_ic_col, M3_SECONDARY)])
                            with b.if_(contains(fm_names[fm_idx], ".vec")):
                                b.set_vars([(fm_ic_id, ICON_VECTOR), (fm_ic_col, M3_AMBER)])
                            dl.icon(fm_ic_id, state.vp_x + 10, fm_ry + 3, 10, fm_ic_col)
                            dl.text(
                                fm_names[fm_idx], state.vp_x + 24, fm_ry + 3, 11, state.th_on_surface, 1
                            )
                            dl.text(
                                fm_sizes[fm_idx],
                                state.vp_x + state.vp_w - 56,
                                fm_ry + 3,
                                10,
                                state.th_muted,
                                1,
                            )
                    b.change_var(fm_row, 1)
                with b.if_(fm_status.ne("")):
                    dl.clip_pop()
                b.set_var(fm_total, fm_names.length())

            with draw_file:
                dl.fill_rrect(state.vp_x + 6, state.vp_y + 4, 38, 16, 8, state.th_surf_highest)
                dl.text("Back", state.vp_x + 11, state.vp_y + 7, 10, state.th_on_surface, 1)
                dl.fill_rrect(state.vp_x + 48, state.vp_y + 4, 34, 16, 8, state.th_primary_cont)
                dl.text("Edit", state.vp_x + 53, state.vp_y + 7, 10, state.th_on_prim_cont, 1)
                dl.fill_rrect(state.vp_x + 86, state.vp_y + 4, 32, 16, 8, M3_SECONDARY_CONT)
                dl.text("Run", state.vp_x + 92, state.vp_y + 7, 10, M3_SECONDARY, 1)
                dl.fill_rrect(state.vp_x + 122, state.vp_y + 4, 24, 16, 8, state.th_surf_highest)
                dl.text("Cp", state.vp_x + 127, state.vp_y + 7, 10, state.th_on_surface, 1)
                dl.text(fm_file_name, state.vp_x + 150, state.vp_y + 7, 10, COL_TERM_AMBER, 1)

                with b.if_(fm_status.ne("")):
                    dl.clip_push(state.vp_x, state.vp_y + FM_BAR_H, state.vp_w, state.vp_h - FM_BAR_H - 22)
                b.set_var(fm_row, 0)
                with b.repeat_until(fm_row >= fm_vis_draw):
                    b.set_var(fm_idx, fm_scroll + 1 + fm_row)
                    with b.if_(fm_idx <= fm_lines.length()):
                        b.set_var(fm_ry, state.vp_y + FM_BAR_H + 5 + fm_row * FM_ROW_H)
                        dl.text(
                            fm_lines[fm_idx],
                            state.vp_x + 8,
                            fm_ry,
                            11,
                            state.th_on_surface,
                            1,
                        )
                    b.change_var(fm_row, 1)
                with b.if_(fm_status.ne("")):
                    dl.clip_pop()
                b.set_var(fm_total, fm_lines.length())

        # Visual M3 scrollbar (symmetric 6px pill inset 4px from right edge)
        b.set_var(fm_sb_vis, 0)
        with b.if_else(fm_status.ne("")) as (st_h_y, st_h_n):
            with st_h_y:
                b.set_var(fm_sb_h, state.vp_h - FM_BAR_H - 26)
            with st_h_n:
                b.set_var(fm_sb_h, state.vp_h - FM_BAR_H - 8)
        with b.if_((fm_total > fm_vis).and_(fm_sb_h > 16)):
            b.set_vars(
                [
                    (fm_sb_vis, 1),
                    (fm_sb_max, fm_total - fm_vis),
                    (fm_sb_x0, state.vp_x + state.vp_w - SB_HIT_W),
                    (fm_sb_x1, state.vp_x + state.vp_w),
                    (fm_sb_y, state.vp_y + FM_BAR_H + 4),
                    (fm_sb_page, fm_vis - 1),
                ]
            )
            b.max_to(fm_sb_page, 1, fm_sb_page)
            dl.fill_rrect(
                state.vp_x + state.vp_w - SB_W - SB_PAD_R,
                fm_sb_y,
                SB_W,
                fm_sb_h,
                SB_R,
                state.th_surf_high,
            )
            b.set_var(fm_sb_th, floor((fm_vis / fm_total) * fm_sb_h))
            b.clamp_var(fm_sb_th, 14, fm_sb_h)
            b.set_var(fm_sb_span, fm_sb_h - fm_sb_th)
            b.set_var(fm_sb_ty, fm_sb_y + floor((fm_scroll / fm_sb_max) * fm_sb_span))
            b.clamp_var(fm_sb_ty, fm_sb_y, fm_sb_y + fm_sb_span)
            with b.if_else(fm_sb_drag.eq(1)) as (fsc_d, fsc_nd):
                with fsc_d:
                    b.set_var(fm_sb_col, state.th_primary)
                with fsc_nd:
                    with b.if_else(fm_sb_hover.eq(1)) as (fsc_h, fsc_n):
                        with fsc_h:
                            b.set_var(fm_sb_col, state.th_on_surf_var)
                        with fsc_n:
                            b.set_var(fm_sb_col, state.th_outline)
            dl.fill_rrect(
                state.vp_x + state.vp_w - SB_W - SB_PAD_R,
                fm_sb_ty,
                SB_W,
                fm_sb_th,
                SB_R,
                fm_sb_col,
            )

        with b.if_(fm_status.ne("")):
            dl.fill_rrect(state.vp_x + 6, state.vp_y + state.vp_h - 20, state.vp_w - 12, 16, 6, M3_TERTIARY_CONT)
            dl.clip_push(state.vp_x + 10, state.vp_y + state.vp_h - 20, state.vp_w - 20, 16)
            dl.text(fm_status, state.vp_x + 12, state.vp_y + state.vp_h - 17, 10, M3_TERTIARY, 1)
            dl.clip_pop()

    with b.when_broadcast_received("os:init_apps"):
        b.hide()
        b.set_vars([(fm_sb_drag, 0), (fm_sb_hover, 0), (fm_sb_vis, 0), (fm_status, ""), (fm_click_idx, 0), (fm_click_t, -10)])
        _emit_vfs_call(b, state, VFS_OP_RESOLVE, 1, "/home/user")
        with b.if_else(state.vfs_res_err.eq(VFS_OK)) as (ok_home, no_home):
            with ok_home:
                b.call(load_dir_proc, state.vfs_res_id)
            with no_home:
                b.call(load_dir_proc, 1)

    with b.when_broadcast_received("fm:refresh"):
        with b.if_(fm_mode.eq(0)):
            b.call(load_dir_proc, fm_cwd_id)

    with b.when_broadcast_received("os:tick"):
        b.call(tick_proc)

    with b.when_broadcast_received("app:draw"):
        with b.if_(state.vp_app.eq("files")):
            b.call(draw_proc)

    b.auto_layout()
    return sp

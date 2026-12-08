"""Graphical File Manager (Files) sprite running inside any WM viewport via VFS syscalls."""
from __future__ import annotations

from sb3gen import (
    BlockBuilder,
    Project,
    Sprite,
    floor,
    join,
    letter_of,
    str_length,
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
    KB_BACKSPACE,
    KB_DOWN,
    KB_ENTER,
    KB_SCROLL_DOWN,
    KB_SCROLL_UP,
    KB_UP,
    VFS_OK,
    VFS_OP_GET_PATH,
    VFS_OP_LIST,
    VFS_OP_READ,
    VFS_OP_RESOLVE,
)
from ..shell.shell import _emit_vfs_call
from ..state import DisplayListWriter, OSState


def build_files_sprite(project: Project, state: OSState) -> Sprite:
    sp = project.add_sprite("Files", visible=False)
    b = BlockBuilder(sp, project)
    dl = DisplayListWriter(sp, b, state)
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
        b.set_vars([(fm_scroll, 0), (fm_mode, 0)])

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

    with b.def_proc("fm_tick", [], warp=True) as (tick_proc, _):
        with b.if_(state.os_mode.ne("gui")):
            b.stop_this_script()

        # Mouse click inside client rect (routed by Session)
        with b.if_((state.wm_ms_target.eq("files")).and_(state.ms_pressed.eq(1))):
            with b.if_else(state.ms_y < state.vp_y + 20) as (in_tb, in_body):
                with in_tb:
                    with b.if_else(fm_mode.eq(0)) as (tb_dir, tb_file):
                        with tb_dir:
                            with b.if_((state.ms_x < state.vp_x + 34).and_(fm_cwd_id > 1)):
                                b.call(load_dir_proc, state.vfs_parent[fm_cwd_id])
                                b.set_var(state.app_dirty_files, DIRTY_FULL)
                                b.stop_this_script()
                            with b.if_(state.ms_x >= state.vp_x + state.vp_w - 36):
                                b.call(load_dir_proc, fm_cwd_id)
                                b.set_var(state.app_dirty_files, DIRTY_FULL)
                                b.stop_this_script()
                            with b.if_(
                                (state.ms_x >= state.vp_x + state.vp_w - 74)
                                .and_(state.ms_x < state.vp_x + state.vp_w - 38)
                            ):
                                with b.if_((fm_sel >= 1).and_(fm_sel <= fm_names.length())):
                                    with b.if_(fm_types[fm_sel].eq("f")):
                                        b.call(edit_name_proc, fm_names[fm_sel])
                                b.stop_this_script()
                            with b.if_(
                                (state.ms_x >= state.vp_x + state.vp_w - 110)
                                .and_(state.ms_x < state.vp_x + state.vp_w - 76)
                            ):
                                with b.if_((fm_sel >= 1).and_(fm_sel <= fm_names.length())):
                                    with b.if_(fm_types[fm_sel].eq("f")):
                                        b.call(smart_open_proc, fm_names[fm_sel])
                                b.stop_this_script()
                            with b.if_(
                                (state.ms_x >= state.vp_x + state.vp_w - 148)
                                .and_(state.ms_x < state.vp_x + state.vp_w - 112)
                            ):
                                b.set_vars(
                                    [
                                        (state.imp_dir, fm_cwd_path),
                                        (state.imp_path, ""),
                                        (state.imp_pending, 1),
                                    ]
                                )
                                b.stop_this_script()
                        with tb_file:
                            with b.if_(state.ms_x < state.vp_x + 44):
                                b.call(load_dir_proc, fm_cwd_id)
                                b.set_var(state.app_dirty_files, DIRTY_FULL)
                                b.stop_this_script()
                            with b.if_((state.ms_x >= state.vp_x + 46).and_(state.ms_x < state.vp_x + 84)):
                                b.call(edit_name_proc, fm_file_name)
                                b.stop_this_script()
                            with b.if_((state.ms_x >= state.vp_x + 86).and_(state.ms_x < state.vp_x + 122)):
                                b.call(smart_open_proc, fm_file_name)
                                b.stop_this_script()
                with in_body:
                    with b.if_((fm_mode.eq(0)).and_(state.ms_y >= state.vp_y + 22)):
                        b.set_var(
                            fm_idx,
                            floor((state.ms_y - (state.vp_y + 22)) / 16) + 1 + fm_scroll,
                        )
                        with b.if_((fm_idx >= 1).and_(fm_idx <= fm_names.length())):
                            with b.if_else(
                                (fm_types[fm_idx].eq("f"))
                                .and_(fm_idx.ne(fm_sel))
                                .and_(state.kb_shift.eq(0))
                            ) as (sel_only, act_now):
                                with sel_only:
                                    b.set_var(fm_sel, fm_idx)
                                with act_now:
                                    b.set_var(fm_sel, fm_idx)
                                    b.call(activate_proc)
                            b.set_var(state.app_dirty_files, DIRTY_FULL)

        # Keyboard navigation when focused
        with b.if_(state.wm_kb_target.ne("files")):
            b.stop_this_script()

        b.set_var(fm_vis, floor((state.vp_h - 24) / 16))
        with b.if_(fm_vis < 1):
            b.set_var(fm_vis, 1)

        b.set_vars([(ev_n, state.kb_evt_type.length()), (ev_i, 1)])
        with b.repeat_until(ev_i > ev_n):
            b.set_var(ev_t, state.kb_evt_type[ev_i])

            with b.if_((ev_t.eq(KB_UP)).or_(ev_t.eq(KB_SCROLL_UP))):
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

            b.change_var(ev_i, 1)

    with b.def_proc(
        "fm_draw",
        [],
        warp=True,
        comment="Draw Files UI strictly inside (vp_x, vp_y, vp_w, vp_h); no clip_reset/clear.",
    ) as (draw_proc, _):
        dl.fill_rect(state.vp_x, state.vp_y, state.vp_w, state.vp_h, COL_FM_BG)
        dl.fill_rect(state.vp_x, state.vp_y, state.vp_w, 20, COL_WM_BAR)
        dl.line(
            state.vp_x,
            state.vp_y + 20,
            state.vp_x + state.vp_w,
            state.vp_y + 20,
            1,
            COL_WM_BORDER,
        )

        b.set_var(fm_vis, floor((state.vp_h - 24) / 16))
        with b.if_(fm_vis < 1):
            b.set_var(fm_vis, 1)

        with b.if_else(fm_mode.eq(0)) as (draw_dir, draw_file):
            with draw_dir:
                dl.fill_rect(state.vp_x + 4, state.vp_y + 3, 28, 14, COL_WM_BTN)
                dl.text("Up", state.vp_x + 10, state.vp_y + 5, 10, COL_TERM_TEXT, 1)
                dl.text(fm_cwd_path, state.vp_x + 36, state.vp_y + 5, 10, COL_TERM_CYAN, 1)
                dl.fill_rect(state.vp_x + state.vp_w - 148, state.vp_y + 3, 34, 14, COL_WM_BTN)
                dl.text("Imp", state.vp_x + state.vp_w - 142, state.vp_y + 5, 10, COL_TERM_AMBER, 1)
                dl.fill_rect(state.vp_x + state.vp_w - 110, state.vp_y + 3, 32, 14, COL_WM_BTN)
                dl.text("Run", state.vp_x + state.vp_w - 104, state.vp_y + 5, 10, COL_TERM_CYAN, 1)
                dl.fill_rect(state.vp_x + state.vp_w - 74, state.vp_y + 3, 34, 14, COL_WM_BTN)
                dl.text("Edit", state.vp_x + state.vp_w - 70, state.vp_y + 5, 10, COL_TERM_ACCENT, 1)
                dl.fill_rect(state.vp_x + state.vp_w - 36, state.vp_y + 3, 32, 14, COL_WM_BTN)
                dl.text("Ref", state.vp_x + state.vp_w - 31, state.vp_y + 5, 10, COL_TERM_MUTED, 1)

                b.set_var(fm_row, 0)
                with b.repeat_until(fm_row >= fm_vis):
                    b.set_var(fm_idx, fm_scroll + 1 + fm_row)
                    with b.if_(fm_idx <= fm_names.length()):
                        b.set_var(fm_ry, state.vp_y + 22 + fm_row * 16)
                        with b.if_(fm_idx.eq(fm_sel)):
                            dl.fill_rect(state.vp_x + 2, fm_ry, state.vp_w - 4, 15, COL_FM_SEL)
                        b.set_var(fm_tp, fm_types[fm_idx])
                        with b.if_(fm_tp.eq("up")):
                            dl.text("[UP]", state.vp_x + 8, fm_ry + 2, 11, COL_TERM_AMBER, 1)
                            dl.text(
                                fm_names[fm_idx], state.vp_x + 44, fm_ry + 2, 11, COL_TERM_AMBER, 1
                            )
                        with b.if_(fm_tp.eq("d")):
                            dl.text("[DIR]", state.vp_x + 8, fm_ry + 2, 11, COL_TERM_CYAN, 1)
                            dl.text(
                                fm_names[fm_idx], state.vp_x + 50, fm_ry + 2, 11, COL_TERM_TEXT, 1
                            )
                            dl.text(
                                "<dir>",
                                state.vp_x + state.vp_w - 46,
                                fm_ry + 2,
                                10,
                                COL_TERM_MUTED,
                                1,
                            )
                        with b.if_(fm_tp.eq("f")):
                            dl.text("[FIL]", state.vp_x + 8, fm_ry + 2, 11, COL_TERM_ACCENT, 1)
                            dl.text(
                                fm_names[fm_idx], state.vp_x + 50, fm_ry + 2, 11, COL_TERM_TEXT, 1
                            )
                            dl.text(
                                fm_sizes[fm_idx],
                                state.vp_x + state.vp_w - 46,
                                fm_ry + 2,
                                10,
                                COL_TERM_MUTED,
                                1,
                            )
                    b.change_var(fm_row, 1)

            with draw_file:
                dl.fill_rect(state.vp_x + 4, state.vp_y + 3, 38, 14, COL_WM_BTN)
                dl.text("Back", state.vp_x + 9, state.vp_y + 5, 10, COL_TERM_TEXT, 1)
                dl.fill_rect(state.vp_x + 46, state.vp_y + 3, 36, 14, COL_WM_BTN)
                dl.text("Edit", state.vp_x + 51, state.vp_y + 5, 10, COL_TERM_ACCENT, 1)
                dl.fill_rect(state.vp_x + 86, state.vp_y + 3, 34, 14, COL_WM_BTN)
                dl.text("Run", state.vp_x + 92, state.vp_y + 5, 10, COL_TERM_CYAN, 1)
                dl.text(fm_file_name, state.vp_x + 126, state.vp_y + 5, 10, COL_TERM_AMBER, 1)

                b.set_var(fm_row, 0)
                with b.repeat_until(fm_row >= fm_vis):
                    b.set_var(fm_idx, fm_scroll + 1 + fm_row)
                    with b.if_(fm_idx <= fm_lines.length()):
                        b.set_var(fm_ry, state.vp_y + 23 + fm_row * 16)
                        dl.text(
                            fm_lines[fm_idx],
                            state.vp_x + 8,
                            fm_ry,
                            11,
                            COL_TERM_TEXT,
                            1,
                        )
                    b.change_var(fm_row, 1)

    with b.when_broadcast_received("os:init_apps"):
        b.hide()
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

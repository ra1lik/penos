"""Viewport-clipped TTY renderer with partial redraw for 240 FPS."""
from __future__ import annotations

from sb3gen import (
    BlockBuilder,
    ProcHandle,
    Sprite,
    VarRef,
    ceil,
    floor,
    join,
    letter_of,
    str_length,
)

from ..config import (
    COL_TERM_ACCENT,
    COL_TERM_BG,
    COL_TERM_BORDER,
    COL_TERM_CURSOR,
    COL_TERM_GREEN,
    COL_TERM_HDR,
    COL_TERM_MUTED,
    COL_TERM_TEXT,
    DIRTY_FULL,
    M3_ON_SURFACE_VAR,
    M3_OUTLINE,
    M3_PRIMARY,
    M3_SECONDARY,
    M3_SECONDARY_CONT,
    M3_SURF_HIGH,
    OS_NAME,
    OS_VERSION,
    SB_HIT_W,
    SB_PAD_R,
    SB_R,
    SB_W,
    SCREEN_H,
    SCREEN_W,
    TTY_FONT_SIZE,
    TTY_HDR_H,
    TTY_LINE_H,
    TTY_PAD_X,
    TTY_PAD_Y,
)
from ..state import DisplayListWriter, OSState


def build_tty_procs(
    sp: Sprite,
    b: BlockBuilder,
    state: OSState,
    dl: DisplayListWriter,
    sh_input: VarRef,
    cursor_on: VarRef,
    tty_dirty_input: VarRef,
    tty_dirty_cursor: VarRef,
    sb_drag: VarRef,
    sb_hover: VarRef,
    sb_vis: VarRef,
    sb_x0: VarRef,
    sb_x1: VarRef,
    sb_y_out: VarRef,
    sb_h_out: VarRef,
    sb_th_out: VarRef,
    sb_ty_out: VarRef,
    sb_span_out: VarRef,
    sb_max_out: VarRef,
    sb_page_out: VarRef,
) -> ProcHandle:
    b.set_column("tty_render", header_note="VIEWPORT-CLIPPED TTY RENDERER (240 FPS PARTIAL REDRAW)")

    tty_char_w = sp.add_var("tty_char_w", 8)
    tty_out_rows = sp.add_var("tty_out_rows", 20)
    tty_n = sp.add_var("tty_n", 0)
    tty_vis_s = sp.add_var("tty_vis_s", 1)
    tty_vis_e = sp.add_var("tty_vis_e", 0)
    tty_max_scr = sp.add_var("tty_max_scr", 0)
    tty_eff_scr = sp.add_var("tty_eff_scr", 0)
    tty_start_y = sp.add_var("tty_start_y", 0)
    tty_draw_rows = sp.add_var("tty_draw_rows", 20)
    tty_in_y = sp.add_var("tty_in_y", 0)
    tty_row_i = sp.add_var("tty_row_i", 0)
    tty_line_i = sp.add_var("tty_line_i", 0)
    tty_hdr_h = sp.add_var("tty_hdr_h", TTY_HDR_H)
    tty_is_gui = sp.add_var("tty_is_gui", 0)

    pv_full = sp.add_var("pv_full", "")
    pv_len = sp.add_var("pv_len", 0)
    pv_max = sp.add_var("pv_max", 0)
    pv_disp = sp.add_var("pv_disp", "")
    pv_cur_x = sp.add_var("pv_cur_x", 0)
    pv_k = sp.add_var("pv_k", 0)
    sb_col = sp.add_var("tty_sb_col", M3_OUTLINE)
    tty_c_bg = sp.add_var("tty_c_bg", COL_TERM_BG)
    tty_c_hdr = sp.add_var("tty_c_hdr", COL_TERM_HDR)
    tty_c_brd = sp.add_var("tty_c_brd", COL_TERM_BORDER)
    tty_c_txt = sp.add_var("tty_c_txt", COL_TERM_TEXT)
    tty_c_mut = sp.add_var("tty_c_mut", COL_TERM_MUTED)
    tty_c_acc = sp.add_var("tty_c_acc", COL_TERM_ACCENT)
    tty_c_fps_bg = sp.add_var("tty_c_fps_bg", M3_SECONDARY_CONT)
    tty_c_fps_fg = sp.add_var("tty_c_fps_fg", M3_SECONDARY)
    tty_c_line = sp.add_var("tty_c_line", COL_TERM_TEXT)
    tty_c_sb_tr = sp.add_var("tty_c_sb_tr", M3_SURF_HIGH)

    with b.def_proc("tty_draw_scrollbar", ["sb_y", "sb_h"], warp=True) as (sb_proc, args):
        sb_y, sb_h = args
        b.set_var(sb_vis, 0)
        with b.if_((tty_n > tty_out_rows).and_(tty_max_scr > 0).and_(sb_h > 16)):
            b.set_vars(
                [
                    (sb_vis, 1),
                    (sb_x0, state.vp_x + state.vp_w - SB_HIT_W),
                    (sb_x1, state.vp_x + state.vp_w),
                    (sb_y_out, sb_y),
                    (sb_h_out, sb_h),
                    (sb_max_out, tty_max_scr),
                    (sb_page_out, tty_out_rows - 1),
                ]
            )
            with b.if_(sb_page_out < 1):
                b.set_var(sb_page_out, 1)
            with b.if_else(state.cfg_tty_mono.eq(1)) as (sb_m_y, sb_m_n):
                with sb_m_y:
                    b.set_vars([(tty_c_sb_tr, 0x000000), (sb_col, 0xFFFFFF)])
                with sb_m_n:
                    b.set_var(tty_c_sb_tr, M3_SURF_HIGH)
                    with b.if_else(sb_drag.eq(1)) as (tsc_d, tsc_nd):
                        with tsc_d:
                            b.set_var(sb_col, M3_PRIMARY)
                        with tsc_nd:
                            with b.if_else(sb_hover.eq(1)) as (tsc_h, tsc_n):
                                with tsc_h:
                                    b.set_var(sb_col, M3_ON_SURFACE_VAR)
                                with tsc_n:
                                    b.set_var(sb_col, M3_OUTLINE)
            dl.fill_rrect(state.vp_x + state.vp_w - SB_W - SB_PAD_R, sb_y, SB_W, sb_h, SB_R, tty_c_sb_tr)
            b.set_var(sb_th_out, floor((tty_out_rows / tty_n) * sb_h))
            b.clamp_var(sb_th_out, 14, sb_h)
            b.set_var(sb_span_out, sb_h - sb_th_out)
            b.set_var(
                sb_ty_out,
                sb_y + floor(((tty_max_scr - tty_eff_scr) / tty_max_scr) * sb_span_out),
            )
            b.clamp_var(sb_ty_out, sb_y, sb_y + sb_span_out)
            dl.fill_rrect(state.vp_x + state.vp_w - SB_W - SB_PAD_R, sb_ty_out, SB_W, sb_th_out, SB_R, sb_col)

    with b.def_proc(
        "tty_build_prompt_view",
        [],
        warp=True,
        comment="Build horizontally windowed prompt+input string and cursor X coordinate.",
    ) as (prompt_view_proc, _):
        b.set_var(
            pv_full,
            join("user@penos:", join(state.sh_cwd_path, join("$ ", sh_input))),
        )
        b.set_var(pv_len, str_length(pv_full))
        b.set_var(pv_max, state.tty_cols - 1)
        with b.if_(pv_max < 4):
            b.set_var(pv_max, 4)

        with b.if_else(pv_len <= pv_max) as (fits, clipped):
            with fits:
                b.set_var(pv_disp, pv_full)
                b.set_var(pv_cur_x, state.vp_x + TTY_PAD_X + pv_len * tty_char_w)
            with clipped:
                b.set_var(pv_disp, "")
                b.set_var(pv_k, pv_len - pv_max + 1)
                with b.repeat_until(pv_k > pv_len):
                    b.set_var(pv_disp, join(pv_disp, letter_of(pv_k, pv_full)))
                    b.change_var(pv_k, 1)
                b.set_var(pv_cur_x, state.vp_x + TTY_PAD_X + pv_max * tty_char_w)

    with b.def_proc(
        "tty_draw",
        [],
        warp=True,
        comment="Draw TTY inside (vp_x, vp_y, vp_w, vp_h); emits 0 DL cmds when idle.",
    ) as (tty_draw_proc, _):
        with b.if_else(state.os_mode.eq("gui")) as (g_yes, g_no):
            with g_yes:
                b.set_vars([(tty_is_gui, 1), (tty_hdr_h, 0)])
            with g_no:
                b.set_vars([(tty_is_gui, 0), (tty_hdr_h, TTY_HDR_H)])
                with b.if_(
                    (state.os_dirty.eq(0))
                    .and_(tty_dirty_input.eq(0))
                    .and_(tty_dirty_cursor.eq(0))
                    .and_((state.os_fps_changed.eq(0)).or_(state.cfg_show_fps.eq(0)))
                ):
                    b.stop_this_script()

        with b.if_else(state.cfg_tty_mono.eq(1)) as (mono_on, mono_off):
            with mono_on:
                b.set_vars(
                    [
                        (tty_c_bg, 0x000000),
                        (tty_c_hdr, 0x000000),
                        (tty_c_brd, 0xFFFFFF),
                        (tty_c_txt, 0xFFFFFF),
                        (tty_c_mut, 0xFFFFFF),
                        (tty_c_acc, 0xFFFFFF),
                        (tty_c_fps_bg, 0x000000),
                        (tty_c_fps_fg, 0xFFFFFF),
                    ]
                )
            with mono_off:
                b.set_vars(
                    [
                        (tty_c_bg, COL_TERM_BG),
                        (tty_c_hdr, COL_TERM_HDR),
                        (tty_c_brd, COL_TERM_BORDER),
                        (tty_c_txt, COL_TERM_TEXT),
                        (tty_c_mut, COL_TERM_MUTED),
                        (tty_c_acc, COL_TERM_ACCENT),
                        (tty_c_fps_bg, M3_SECONDARY_CONT),
                        (tty_c_fps_fg, M3_SECONDARY),
                    ]
                )

        # Compute grid dynamically from viewport & Stage font metrics
        b.set_var(tty_char_w, (state.font_mono_adv * TTY_FONT_SIZE) / state.font_unit_h)
        b.set_var(state.tty_cols, floor((state.vp_w - 2 * TTY_PAD_X - 12) / tty_char_w))
        with b.if_(state.tty_cols < 8):
            b.set_var(state.tty_cols, 8)
        b.set_var(state.tty_rows, floor((state.vp_h - tty_hdr_h - 2 * TTY_PAD_Y) / TTY_LINE_H))
        with b.if_(state.tty_rows < 2):
            b.set_var(state.tty_rows, 2)

        b.set_var(tty_out_rows, state.tty_rows - 1)
        b.set_var(tty_n, state.tty_lines.length())

        with b.if_else(tty_n <= tty_out_rows) as (short_buf, scrolled_buf):
            with short_buf:
                b.set_var(tty_eff_scr, 0)
                with b.if_(state.vp_anim.eq(0)):
                    b.set_var(state.tty_scroll, 0)
                b.set_vars(
                    [
                        (tty_vis_s, 1),
                        (tty_vis_e, tty_n),
                        (tty_start_y, state.vp_y + tty_hdr_h + TTY_PAD_Y),
                        (tty_in_y, state.vp_y + tty_hdr_h + TTY_PAD_Y + tty_n * TTY_LINE_H),
                    ]
                )
            with scrolled_buf:
                b.set_var(tty_max_scr, tty_n - tty_out_rows)
                b.set_var(tty_eff_scr, state.tty_scroll)
                b.clamp_var(tty_eff_scr, 0, tty_max_scr)
                with b.if_(state.vp_anim.eq(0)):
                    b.set_var(state.tty_scroll, tty_eff_scr)
                b.set_var(tty_vis_e, tty_n - tty_eff_scr)
                with b.if_else(tty_is_gui.eq(1)) as (gui_bot, tty_top):
                    with gui_bot:
                        b.set_var(tty_in_y, state.vp_y + state.vp_h - TTY_PAD_Y - TTY_LINE_H)
                        b.set_var(tty_draw_rows, ceil((tty_in_y - state.vp_y) / TTY_LINE_H))
                        b.max_to(tty_draw_rows, tty_out_rows + 1, tty_draw_rows)
                        b.set_var(tty_vis_s, tty_vis_e - tty_draw_rows + 1)
                        with b.if_(tty_vis_s < 1):
                            b.set_var(tty_vis_s, 1)
                        b.set_var(
                            tty_start_y,
                            tty_in_y - (tty_vis_e - tty_vis_s + 1) * TTY_LINE_H,
                        )
                    with tty_top:
                        b.set_vars(
                            [
                                (tty_vis_s, tty_vis_e - tty_out_rows + 1),
                                (tty_start_y, state.vp_y + tty_hdr_h + TTY_PAD_Y),
                                (tty_in_y, state.vp_y + tty_hdr_h + TTY_PAD_Y + tty_out_rows * TTY_LINE_H),
                            ]
                        )

        # GUI windowed path (Session already pushed clip_push(vp_x, vp_y, vp_w, vp_h))
        with b.if_(tty_is_gui.eq(1)):
            with b.if_(state.vp_dirty.eq(DIRTY_FULL)):
                dl.fill_rect(state.vp_x, state.vp_y, state.vp_w, state.vp_h, tty_c_bg)
                b.set_vars([(tty_line_i, tty_vis_s), (tty_row_i, 0)])
                with b.repeat_until(tty_line_i > tty_vis_e):
                    with b.if_else(state.cfg_tty_mono.eq(1)) as (gm_y, gm_n):
                        with gm_y:
                            b.set_var(tty_c_line, 0xFFFFFF)
                        with gm_n:
                            b.set_var(tty_c_line, state.tty_colors[tty_line_i])
                    dl.text(
                        state.tty_lines[tty_line_i],
                        state.vp_x + TTY_PAD_X,
                        tty_start_y + tty_row_i * TTY_LINE_H,
                        TTY_FONT_SIZE,
                        tty_c_line,
                        1,
                    )
                    b.change_var(tty_line_i, 1)
                    b.change_var(tty_row_i, 1)

                b.call(prompt_view_proc)
                dl.text(pv_disp, state.vp_x + TTY_PAD_X, tty_in_y, TTY_FONT_SIZE, tty_c_txt, 1)
                with b.if_else(state.vp_focused.eq(1)) as (foc_y, foc_n):
                    with foc_y:
                        with b.if_((cursor_on.eq(1)).or_(state.cfg_cursor_blink.eq(0))):
                            dl.fill_rect(pv_cur_x, tty_in_y + 1, 6, 12, tty_c_acc)
                    with foc_n:
                        dl.stroke_rect(pv_cur_x, tty_in_y + 1, 6, 12, 1, tty_c_mut)
                b.call(sb_proc, state.vp_y + 4, state.vp_h - 8)
                b.set_vars([(tty_dirty_input, 0), (tty_dirty_cursor, 0)])
                b.stop_this_script()

            # GUI partial redraw (focused cursor blink only)
            with b.if_((tty_dirty_cursor.eq(1)).and_(state.vp_focused.eq(1))):
                b.call(prompt_view_proc)
                with b.if_else(cursor_on.eq(1)) as (gcur_show, gcur_hide):
                    with gcur_show:
                        dl.fill_rect(pv_cur_x, tty_in_y + 1, 6, 12, tty_c_acc)
                    with gcur_hide:
                        dl.fill_rect(pv_cur_x, tty_in_y + 1, 6, 12, tty_c_bg)
                b.set_var(tty_dirty_cursor, 0)
            b.stop_this_script()

        dl.clip_push(state.vp_x, state.vp_y, state.vp_w, state.vp_h)

        # Full redraw path
        with b.if_(state.os_dirty.eq(DIRTY_FULL)):
            with b.if_else(
                (state.vp_x.eq(0))
                .and_(state.vp_y.eq(0))
                .and_(state.vp_w.eq(SCREEN_W))
                .and_(state.vp_h.eq(SCREEN_H))
            ) as (is_fs, is_vp):
                with is_fs:
                    dl.clear(tty_c_bg)
                with is_vp:
                    dl.fill_rect(state.vp_x, state.vp_y, state.vp_w, state.vp_h, tty_c_bg)

            # Status bar
            dl.fill_rect(state.vp_x, state.vp_y, state.vp_w, TTY_HDR_H, tty_c_hdr)
            dl.line(
                state.vp_x,
                state.vp_y + TTY_HDR_H,
                state.vp_x + state.vp_w,
                state.vp_y + TTY_HDR_H,
                1,
                tty_c_brd,
            )
            dl.text(f"{OS_NAME} {OS_VERSION} tty1", state.vp_x + 10, state.vp_y + 6, 10, tty_c_acc, 1)
            dl.text(state.sh_cwd_path, state.vp_x + 130, state.vp_y + 6, 10, tty_c_mut, 1)
            with b.if_(state.cfg_show_fps.eq(1)):
                dl.fill_rrect(state.vp_x + state.vp_w - 72, state.vp_y + 3, 66, 16, 8, tty_c_fps_bg)
                dl.text(
                    join("FPS ", state.os_fps),
                    state.vp_x + state.vp_w - 64,
                    state.vp_y + 6,
                    10,
                    tty_c_fps_fg,
                    1,
                )

            # Output lines
            b.set_vars([(tty_line_i, tty_vis_s), (tty_row_i, 0)])
            with b.repeat_until(tty_line_i > tty_vis_e):
                with b.if_else(state.cfg_tty_mono.eq(1)) as (tm_y, tm_n):
                    with tm_y:
                        b.set_var(tty_c_line, 0xFFFFFF)
                    with tm_n:
                        b.set_var(tty_c_line, state.tty_colors[tty_line_i])
                dl.text(
                    state.tty_lines[tty_line_i],
                    state.vp_x + TTY_PAD_X,
                    state.vp_y + TTY_HDR_H + TTY_PAD_Y + tty_row_i * TTY_LINE_H,
                    TTY_FONT_SIZE,
                    tty_c_line,
                    1,
                )
                b.change_var(tty_line_i, 1)
                b.change_var(tty_row_i, 1)

            # Active input line & cursor
            b.call(prompt_view_proc)
            dl.text(pv_disp, state.vp_x + TTY_PAD_X, tty_in_y, TTY_FONT_SIZE, tty_c_txt, 1)
            with b.if_((cursor_on.eq(1)).or_(state.cfg_cursor_blink.eq(0))):
                dl.fill_rect(pv_cur_x, tty_in_y + 1, 6, 12, tty_c_acc)
            b.call(sb_proc, state.vp_y + TTY_HDR_H + 4, state.vp_h - TTY_HDR_H - 8)

            b.set_vars(
                [
                    (state.os_dirty, 0),
                    (tty_dirty_input, 0),
                    (tty_dirty_cursor, 0),
                    (state.os_fps_changed, 0),
                ]
            )
            dl.clip_pop()
            b.stop_this_script()

        # Partial redraw path (zero full-screen clear!)
        with b.if_(state.os_fps_changed.eq(1)):
            with b.if_(state.cfg_show_fps.eq(1)):
                dl.fill_rrect(
                    state.vp_x + state.vp_w - 72,
                    state.vp_y + 3,
                    66,
                    16,
                    8,
                    tty_c_fps_bg,
                )
                dl.text(
                    join("FPS ", state.os_fps),
                    state.vp_x + state.vp_w - 64,
                    state.vp_y + 6,
                    10,
                    tty_c_fps_fg,
                    1,
                )
            b.set_var(state.os_fps_changed, 0)

        with b.if_else(tty_dirty_input.eq(1)) as (dirty_in, check_cur):
            with dirty_in:
                b.call(prompt_view_proc)
                dl.fill_rect(state.vp_x, tty_in_y - 1, state.vp_w, TTY_LINE_H + 1, tty_c_bg)
                dl.text(
                    pv_disp, state.vp_x + TTY_PAD_X, tty_in_y, TTY_FONT_SIZE, tty_c_txt, 1
                )
                with b.if_((cursor_on.eq(1)).or_(state.cfg_cursor_blink.eq(0))):
                    dl.fill_rect(pv_cur_x, tty_in_y + 1, 6, 12, tty_c_acc)
                b.set_vars([(tty_dirty_input, 0), (tty_dirty_cursor, 0)])
            with check_cur:
                with b.if_(tty_dirty_cursor.eq(1)):
                    b.call(prompt_view_proc)
                    with b.if_else(cursor_on.eq(1)) as (cur_show, cur_hide):
                        with cur_show:
                            dl.fill_rect(pv_cur_x, tty_in_y + 1, 6, 12, tty_c_acc)
                        with cur_hide:
                            dl.fill_rect(pv_cur_x, tty_in_y + 1, 6, 12, tty_c_bg)
                    b.set_var(tty_dirty_cursor, 0)

        b.set_var(state.os_dirty, 0)
        dl.clip_pop()

    return tty_draw_proc

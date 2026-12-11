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
    round_,
    str_length,
)

from ..config import (
    DIRTY_FULL,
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
    sh_cursor: VarRef,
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
    tty_scr_i = sp.add_var("tty_scr_i", 0)
    tty_scr_px = sp.add_var("tty_scr_px", 0)
    tty_sb_col = sp.add_var("tty_sb_col", 0x888888)
    tty_sc = sp.add_var("tty_sc", 1)
    tty_fs = sp.add_var("tty_fs", TTY_FONT_SIZE)
    tty_lh = sp.add_var("tty_lh", TTY_LINE_H)
    tty_px = sp.add_var("tty_px", TTY_PAD_X)
    tty_py = sp.add_var("tty_py", TTY_PAD_Y)
    tty_sb_w = sp.add_var("tty_sb_w", SB_W)
    tty_sb_r = sp.add_var("tty_sb_r", SB_R)
    tty_sb_pad = sp.add_var("tty_sb_pad", SB_PAD_R)
    tty_sb_hit = sp.add_var("tty_sb_hit", SB_HIT_W)
    tty_cur_h = sp.add_var("tty_cur_h", 12)
    tty_in_w = sp.add_var("tty_in_w", SCREEN_W)

    pv_pfx = sp.add_var("pv_pfx", "")
    pv_full = sp.add_var("pv_full", "")
    pv_len = sp.add_var("pv_len", 0)
    pv_max = sp.add_var("pv_max", 0)
    pv_disp = sp.add_var("pv_disp", "")
    pv_cur_idx = sp.add_var("pv_cur_idx", 0)
    pv_s = sp.add_var("pv_s", 1)
    pv_e = sp.add_var("pv_e", 0)
    pv_cur_x = sp.add_var("pv_cur_x", 0)
    pv_k = sp.add_var("pv_k", 0)

    with b.def_proc("tty_draw_scrollbar", ["sb_y", "sb_h"], warp=True) as (sb_proc, args):
        sb_y, sb_h = args
        b.set_var(sb_vis, 0)
        with b.if_((tty_n > tty_out_rows).and_(tty_max_scr > 0).and_(sb_h > 16)):
            b.set_vars(
                [
                    (sb_vis, 1),
                    (sb_x0, state.vp_x + state.vp_w - tty_sb_hit),
                    (sb_x1, state.vp_x + state.vp_w),
                    (sb_y_out, sb_y),
                    (sb_h_out, sb_h),
                    (sb_max_out, tty_max_scr),
                    (sb_page_out, tty_out_rows - 1),
                ]
            )
            with b.if_(sb_page_out < 1):
                b.set_var(sb_page_out, 1)
            dl.fill_rrect(state.vp_x + state.vp_w - tty_sb_w - tty_sb_pad, sb_y, tty_sb_w, sb_h, tty_sb_r, 0x222222)
            b.set_var(sb_th_out, floor((tty_out_rows / tty_n) * sb_h))
            b.clamp_var(sb_th_out, 14, sb_h)
            b.set_var(sb_span_out, sb_h - sb_th_out)
            b.set_var(
                sb_ty_out,
                sb_y + ((tty_max_scr - tty_eff_scr) / tty_max_scr) * sb_span_out,
            )
            b.clamp_var(sb_ty_out, sb_y, sb_y + sb_span_out)
            with b.if_else(sb_drag.eq(1)) as (sb_d, sb_nd):
                with sb_d:
                    b.set_var(tty_sb_col, 0xFFFFFF)
                with sb_nd:
                    with b.if_else(sb_hover.eq(1)) as (sb_h_y, sb_h_n):
                        with sb_h_y:
                            b.set_var(tty_sb_col, 0xCCCCCC)
                        with sb_h_n:
                            b.set_var(tty_sb_col, 0x888888)
            dl.fill_rrect(state.vp_x + state.vp_w - tty_sb_w - tty_sb_pad, sb_ty_out, tty_sb_w, sb_th_out, tty_sb_r, tty_sb_col)

    with b.def_proc(
        "tty_build_prompt_view",
        [],
        warp=True,
        comment="Build horizontally windowed prompt+input string and cursor X coordinate.",
    ) as (prompt_view_proc, _):
        b.set_var(pv_pfx, join("user@penos:", join(state.sh_cwd_path, "$ ")))
        b.set_var(pv_full, join(pv_pfx, sh_input))
        b.set_var(pv_len, str_length(pv_full))
        b.set_var(pv_cur_idx, str_length(pv_pfx) + sh_cursor)
        b.clamp_var(pv_cur_idx, 0, pv_len)
        b.set_var(pv_max, state.tty_cols - 1)
        with b.if_(pv_max < 4):
            b.set_var(pv_max, 4)

        with b.if_else(pv_len <= pv_max) as (fits, clipped):
            with fits:
                b.set_var(pv_disp, pv_full)
                b.set_var(pv_cur_x, state.vp_x + tty_px + pv_cur_idx * tty_char_w)
            with clipped:
                b.set_var(pv_s, pv_len - pv_max + 1)
                with b.if_(pv_cur_idx < pv_s - 1):
                    b.set_var(pv_s, pv_cur_idx + 1)
                with b.if_(pv_s < 1):
                    b.set_var(pv_s, 1)
                b.set_var(pv_e, pv_s + pv_max - 1)
                with b.if_(pv_e > pv_len):
                    b.set_var(pv_e, pv_len)
                b.set_vars([(pv_disp, ""), (pv_k, pv_s)])
                with b.repeat_until(pv_k > pv_e):
                    b.set_var(pv_disp, join(pv_disp, letter_of(pv_k, pv_full)))
                    b.change_var(pv_k, 1)
                b.set_var(pv_cur_x, state.vp_x + tty_px + (pv_cur_idx - (pv_s - 1)) * tty_char_w)

    with b.def_proc(
        "tty_draw",
        [],
        warp=True,
        comment="Draw TTY inside (vp_x, vp_y, vp_w, vp_h); emits 0 DL cmds when idle.",
    ) as (tty_draw_proc, _):
        b.set_var(tty_sc, state.cfg_ui_scale)
        with b.if_(tty_sc <= 0):
            b.set_var(tty_sc, 1)
        b.set_vars(
            [
                (tty_fs, TTY_FONT_SIZE * tty_sc),
                (tty_lh, round_(TTY_LINE_H * tty_sc)),
                (tty_px, round_(TTY_PAD_X * tty_sc)),
                (tty_py, round_(TTY_PAD_Y * tty_sc)),
                (tty_sb_w, round_(SB_W * tty_sc)),
                (tty_sb_pad, round_(SB_PAD_R * tty_sc)),
                (tty_sb_hit, round_(SB_HIT_W * tty_sc)),
                (tty_cur_h, round_(12 * tty_sc)),
            ]
        )
        with b.if_(tty_sb_w < 3):
            b.set_var(tty_sb_w, 3)
        b.set_var(tty_sb_r, tty_sb_w * 0.5)
        b.set_var(tty_in_w, state.vp_w - tty_sb_w - tty_sb_pad - 2)
        with b.if_(tty_in_w < 16):
            b.set_var(tty_in_w, 16)

        with b.if_else(state.os_mode.eq("gui")) as (g_yes, g_no):
            with g_yes:
                b.set_vars([(tty_is_gui, 1), (tty_hdr_h, 0)])
            with g_no:
                b.set_vars([(tty_is_gui, 0), (tty_hdr_h, round_(TTY_HDR_H * tty_sc))])
                with b.if_(
                    (state.os_dirty.eq(0))
                    .and_(tty_dirty_input.eq(0))
                    .and_(tty_dirty_cursor.eq(0))
                    .and_((state.os_fps_changed.eq(0)).or_(state.cfg_show_fps.eq(0)))
                ):
                    b.stop_this_script()

        # Strictly black-and-white TTY (#000000 / #FFFFFF)

        # Compute grid dynamically from viewport & Stage font metrics
        b.set_var(tty_char_w, (state.font_mono_adv * tty_fs) / state.font_unit_h)
        b.set_var(state.tty_cols, floor((tty_in_w - 2 * tty_px) / tty_char_w))
        with b.if_(state.tty_cols < 8):
            b.set_var(state.tty_cols, 8)
        b.set_var(state.tty_rows, floor((state.vp_h - tty_hdr_h - 2 * tty_py) / tty_lh))
        with b.if_(state.tty_rows < 2):
            b.set_var(state.tty_rows, 2)

        b.set_var(tty_out_rows, state.tty_rows - 1)
        b.set_var(tty_n, state.tty_lines.length())

        with b.if_else(tty_n <= tty_out_rows) as (short_buf, scrolled_buf):
            with short_buf:
                b.set_vars([(tty_eff_scr, 0), (tty_scr_i, 0), (tty_scr_px, 0)])
                with b.if_(state.vp_anim.eq(0)):
                    b.set_var(state.tty_scroll, 0)
                b.set_vars(
                    [
                        (tty_vis_s, 1),
                        (tty_vis_e, tty_n),
                        (tty_start_y, state.vp_y + tty_hdr_h + tty_py),
                        (tty_in_y, state.vp_y + tty_hdr_h + tty_py + tty_n * tty_lh),
                    ]
                )
            with scrolled_buf:
                b.set_var(tty_max_scr, tty_n - tty_out_rows)
                b.set_var(tty_eff_scr, state.tty_scroll)
                b.clamp_var(tty_eff_scr, 0, tty_max_scr)
                with b.if_(state.vp_anim.eq(0)):
                    b.set_var(state.tty_scroll, tty_eff_scr)
                b.set_var(tty_scr_i, floor(tty_eff_scr))
                b.set_var(tty_scr_px, (tty_eff_scr - tty_scr_i) * tty_lh)
                b.set_var(tty_vis_e, tty_n - tty_scr_i)
                with b.if_else(tty_is_gui.eq(1)) as (gui_bot, tty_top):
                    with gui_bot:
                        b.set_var(tty_in_y, state.vp_y + state.vp_h - tty_py - tty_lh)
                        b.set_var(tty_draw_rows, ceil((tty_in_y - state.vp_y) / tty_lh))
                        b.max_to(tty_draw_rows, tty_out_rows + 1, tty_draw_rows)
                        b.set_var(tty_vis_s, tty_vis_e - tty_draw_rows + 1)
                        with b.if_(tty_vis_s < 1):
                            b.set_var(tty_vis_s, 1)
                        b.set_var(
                            tty_start_y,
                            tty_in_y - (tty_vis_e - tty_vis_s + 1) * tty_lh + tty_scr_px,
                        )
                    with tty_top:
                        b.set_var(tty_vis_s, tty_vis_e - tty_out_rows + 1)
                        with b.if_((tty_scr_px > 0).and_(tty_vis_s > 1)):
                            b.change_var(tty_vis_s, -1)
                            b.set_var(tty_start_y, state.vp_y + tty_hdr_h + tty_py - tty_lh + tty_scr_px)
                        with b.if_((tty_scr_px <= 0).or_(tty_vis_s <= 1)):
                            b.set_var(tty_start_y, state.vp_y + tty_hdr_h + tty_py + tty_scr_px)
                        b.set_var(tty_in_y, state.vp_y + tty_hdr_h + tty_py + tty_out_rows * tty_lh)

        # GUI windowed path (Session already pushed clip_push(vp_x, vp_y, vp_w, vp_h))
        with b.if_(tty_is_gui.eq(1)):
            with b.if_(state.vp_dirty.eq(DIRTY_FULL)):
                dl.fill_rect(state.vp_x, state.vp_y, state.vp_w, state.vp_h, 0x000000)
                b.set_vars([(tty_line_i, tty_vis_s), (tty_row_i, 0)])
                with b.repeat_until(tty_line_i > tty_vis_e):
                    dl.text(
                        state.tty_lines[tty_line_i],
                        state.vp_x + tty_px,
                        tty_start_y + tty_row_i * tty_lh,
                        tty_fs,
                        0xFFFFFF,
                        1,
                    )
                    b.change_var(tty_line_i, 1)
                    b.change_var(tty_row_i, 1)

                b.call(prompt_view_proc)
                dl.fill_rect(state.vp_x, tty_in_y - 1, tty_in_w, state.vp_y + state.vp_h - tty_in_y + 1, 0x000000)
                dl.clip_push(state.vp_x, tty_in_y - 1, tty_in_w, state.vp_y + state.vp_h - tty_in_y + 1)
                dl.text(pv_disp, state.vp_x + tty_px, tty_in_y, tty_fs, 0xFFFFFF, 1)
                with b.if_else(state.vp_focused.eq(1)) as (foc_y, foc_n):
                    with foc_y:
                        with b.if_((cursor_on.eq(1)).or_(state.cfg_cursor_blink.eq(0))):
                            dl.fill_rect(pv_cur_x, tty_in_y + 1, 2, tty_cur_h, 0xFFFFFF)
                    with foc_n:
                        dl.stroke_rect(pv_cur_x, tty_in_y + 1, 2, tty_cur_h, 1, 0xFFFFFF)
                dl.clip_pop()
                b.call(sb_proc, state.vp_y + 4, state.vp_h - 8)
                b.set_vars([(tty_dirty_input, 0), (tty_dirty_cursor, 0)])
                b.stop_this_script()

            # GUI partial redraw (focused cursor blink only)
            with b.if_((tty_dirty_cursor.eq(1)).and_(state.vp_focused.eq(1))):
                b.call(prompt_view_proc)
                dl.fill_rect(state.vp_x, tty_in_y - 1, tty_in_w, tty_lh + 1, 0x000000)
                dl.clip_push(state.vp_x, tty_in_y - 1, tty_in_w, tty_lh + 1)
                dl.text(pv_disp, state.vp_x + tty_px, tty_in_y, tty_fs, 0xFFFFFF, 1)
                with b.if_((cursor_on.eq(1)).or_(state.cfg_cursor_blink.eq(0))):
                    dl.fill_rect(pv_cur_x, tty_in_y + 1, 2, tty_cur_h, 0xFFFFFF)
                dl.clip_pop()
                b.call(sb_proc, state.vp_y + 4, state.vp_h - 8)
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
                    dl.clear(0x000000)
                with is_vp:
                    dl.fill_rect(state.vp_x, state.vp_y, state.vp_w, state.vp_h, 0x000000)

            # Status bar
            dl.fill_rect(state.vp_x, state.vp_y, state.vp_w, tty_hdr_h, 0x000000)
            dl.line(
                state.vp_x,
                state.vp_y + tty_hdr_h,
                state.vp_x + state.vp_w,
                state.vp_y + tty_hdr_h,
                1,
                0xFFFFFF,
            )
            dl.text(f"{OS_NAME} {OS_VERSION} tty1", state.vp_x + round_(10 * tty_sc), state.vp_y + round_(6 * tty_sc), 10 * tty_sc, 0xFFFFFF, 1)
            dl.text(state.sh_cwd_path, state.vp_x + round_(130 * tty_sc), state.vp_y + round_(6 * tty_sc), 10 * tty_sc, 0xFFFFFF, 1)
            with b.if_(state.cfg_show_fps.eq(1)):
                dl.fill_rrect(state.vp_x + state.vp_w - round_(72 * tty_sc), state.vp_y + round_(3 * tty_sc), round_(66 * tty_sc), round_(16 * tty_sc), round_(8 * tty_sc), 0x000000)
                dl.text(
                    join("FPS ", state.os_fps),
                    state.vp_x + state.vp_w - round_(64 * tty_sc),
                    state.vp_y + round_(6 * tty_sc),
                    10 * tty_sc,
                    0xFFFFFF,
                    1,
                )

            # Output lines (clipped between header and prompt)
            dl.clip_push(state.vp_x, state.vp_y + tty_hdr_h + 1, state.vp_w, tty_in_y - (state.vp_y + tty_hdr_h + 1))
            b.set_vars([(tty_line_i, tty_vis_s), (tty_row_i, 0)])
            with b.repeat_until(tty_line_i > tty_vis_e):
                dl.text(
                    state.tty_lines[tty_line_i],
                    state.vp_x + tty_px,
                    tty_start_y + tty_row_i * tty_lh,
                    tty_fs,
                    0xFFFFFF,
                    1,
                )
                b.change_var(tty_line_i, 1)
                b.change_var(tty_row_i, 1)
            dl.clip_pop()

            # Active input line & cursor (strictly left of scrollbar)
            b.call(prompt_view_proc)
            dl.clip_push(state.vp_x, tty_in_y - 1, tty_in_w, state.vp_y + state.vp_h - tty_in_y + 1)
            dl.text(pv_disp, state.vp_x + tty_px, tty_in_y, tty_fs, 0xFFFFFF, 1)
            with b.if_((cursor_on.eq(1)).or_(state.cfg_cursor_blink.eq(0))):
                dl.fill_rect(pv_cur_x, tty_in_y + 1, 2, tty_cur_h, 0xFFFFFF)
            dl.clip_pop()
            b.call(sb_proc, state.vp_y + tty_hdr_h + 4, state.vp_h - tty_hdr_h - 8)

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
                    state.vp_x + state.vp_w - round_(72 * tty_sc),
                    state.vp_y + round_(3 * tty_sc),
                    round_(66 * tty_sc),
                    round_(16 * tty_sc),
                    round_(8 * tty_sc),
                    0x000000,
                )
                dl.text(
                    join("FPS ", state.os_fps),
                    state.vp_x + state.vp_w - round_(64 * tty_sc),
                    state.vp_y + round_(6 * tty_sc),
                    10 * tty_sc,
                    0xFFFFFF,
                    1,
                )
            b.set_var(state.os_fps_changed, 0)

        with b.if_else(tty_dirty_input.eq(1)) as (dirty_in, check_cur):
            with dirty_in:
                b.call(prompt_view_proc)
                dl.fill_rect(state.vp_x, tty_in_y - 1, tty_in_w, tty_lh + 1, 0x000000)
                dl.clip_push(state.vp_x, tty_in_y - 1, tty_in_w, tty_lh + 1)
                dl.text(
                    pv_disp, state.vp_x + tty_px, tty_in_y, tty_fs, 0xFFFFFF, 1
                )
                with b.if_((cursor_on.eq(1)).or_(state.cfg_cursor_blink.eq(0))):
                    dl.fill_rect(pv_cur_x, tty_in_y + 1, 2, tty_cur_h, 0xFFFFFF)
                dl.clip_pop()
                b.set_vars([(tty_dirty_input, 0), (tty_dirty_cursor, 0)])
            with check_cur:
                with b.if_(tty_dirty_cursor.eq(1)):
                    b.call(prompt_view_proc)
                    dl.fill_rect(state.vp_x, tty_in_y - 1, tty_in_w, tty_lh + 1, 0x000000)
                    dl.clip_push(state.vp_x, tty_in_y - 1, tty_in_w, tty_lh + 1)
                    dl.text(
                        pv_disp, state.vp_x + tty_px, tty_in_y, tty_fs, 0xFFFFFF, 1
                    )
                    with b.if_((cursor_on.eq(1)).or_(state.cfg_cursor_blink.eq(0))):
                        dl.fill_rect(pv_cur_x, tty_in_y + 1, 2, tty_cur_h, 0xFFFFFF)
                    dl.clip_pop()
                    b.set_var(tty_dirty_cursor, 0)

        b.call(sb_proc, state.vp_y + tty_hdr_h + 4, state.vp_h - tty_hdr_h - 8)
        b.set_var(state.os_dirty, 0)
        dl.clip_pop()

    return tty_draw_proc

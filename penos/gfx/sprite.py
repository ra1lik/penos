"""Gfx sprite assembly: 27 technical costumes, display-list flush loop, and handlers."""
from __future__ import annotations

from sb3gen import BlockBuilder, Project, Sprite, ceil, floor

from ..assets.font_data import LOWER_LETTER_COSTUMES
from ..config import (
    DL_CLEAR,
    DL_CLIP_POP,
    DL_CLIP_PUSH,
    DL_CLIP_RESET,
    DL_CLIP_SET,
    DL_DAMAGE_REPLAY,
    DL_FILL_CIRCLE,
    DL_FILL_RECT,
    DL_FILL_RRECT,
    DL_FILL_TRI,
    DL_ICON,
    DL_LINE,
    DL_SC_MARK_FPS,
    DL_SC_PATCH_FPS,
    DL_SC_RESET,
    DL_SC_STOP,
    DL_STROKE_CIRCLE,
    DL_STROKE_RECT,
    DL_STROKE_RRECT,
    DL_TEXT,
    SCREEN_H,
    SCREEN_W,
)
from ..state import OSState
from .clip import build_clip_procs
from .icons import build_icon_procs
from .primitives import build_primitive_procs
from .text import build_text_procs


def build_gfx_sprite(project: Project, state: OSState) -> Sprite:
    sp = project.add_sprite("Gfx", visible=False)
    # 1: "_", 2..27: lowercase English letters in frequency order (1 shared SVG)
    sp.add_technical_costumes(["_"] + LOWER_LETTER_COSTUMES)

    b = BlockBuilder(sp, project)
    clip = build_clip_procs(sp, b, state)
    prim = build_primitive_procs(sp, b, state, clip)
    text = build_text_procs(sp, b, state, clip)
    icons = build_icon_procs(sp, b, state, clip, text)

    b.set_column("flush", header_note="DISPLAY-LIST DISPATCHER, SCENE CACHE & DAMAGE REPLAY")
    fl_i = sp.add_var("fl_i", 0)
    fl_n = sp.add_var("fl_n", 0)
    fl_op = sp.add_var("fl_op", 0)

    sc_op_l = sp.add_list("SC_OP")
    sc_x_l = sp.add_list("SC_X")
    sc_y_l = sp.add_list("SC_Y")
    sc_w_l = sp.add_list("SC_W")
    sc_h_l = sp.add_list("SC_H")
    sc_p1_l = sp.add_list("SC_P1")
    sc_p2_l = sp.add_list("SC_P2")
    sc_str_l = sp.add_list("SC_STR")

    gfx_rec_sc = sp.add_var("gfx_rec_sc", 0)
    sc_fps_idx = sp.add_var("sc_fps_idx", 0)
    sc_i = sp.add_var("sc_i", 0)
    sc_n = sp.add_var("sc_n", 0)
    sc_op = sp.add_var("sc_op", 0)

    with b.def_proc(
        "gfx_record_sc",
        ["idx"],
        warp=True,
        comment="Record clip-safe command into SC_* (never clip_reset/clip_set/clear).",
    ) as (record_sc_proc, args):
        (ridx,) = args
        with b.if_(
            (fl_op.eq(DL_FILL_RECT))
            .or_(fl_op.eq(DL_TEXT))
            .or_(fl_op.eq(DL_STROKE_RECT))
            .or_(fl_op.eq(DL_LINE))
            .or_(fl_op.eq(DL_FILL_CIRCLE))
            .or_(fl_op.eq(DL_STROKE_CIRCLE))
            .or_(fl_op.eq(DL_FILL_TRI))
            .or_(fl_op.eq(DL_FILL_RRECT))
            .or_(fl_op.eq(DL_STROKE_RRECT))
            .or_(fl_op.eq(DL_ICON))
            .or_(fl_op.eq(DL_CLIP_PUSH))
            .or_(fl_op.eq(DL_CLIP_POP))
        ):
            b.add_to_list(sc_op_l, fl_op)
            b.add_to_list(sc_x_l, state.dl_x[ridx])
            b.add_to_list(sc_y_l, state.dl_y[ridx])
            b.add_to_list(sc_w_l, state.dl_w[ridx])
            b.add_to_list(sc_h_l, state.dl_h[ridx])
            b.add_to_list(sc_p1_l, state.dl_p1[ridx])
            b.add_to_list(sc_p2_l, state.dl_p2[ridx])
            b.add_to_list(sc_str_l, state.dl_str[ridx])

    with b.def_proc(
        "gfx_dispatch_sc",
        ["idx"],
        warp=True,
        comment="Replay one clip-safe command from SC_* (strictly respects outer damage clip).",
    ) as (dispatch_sc_proc, args):
        (sidx,) = args
        b.set_var(sc_op, sc_op_l[sidx])

        with b.if_(sc_op.eq(DL_FILL_RECT)):
            b.call(
                prim.fill_rect,
                sc_x_l[sidx],
                sc_y_l[sidx],
                sc_w_l[sidx],
                sc_h_l[sidx],
                sc_p1_l[sidx],
            )
            b.stop_this_script()

        with b.if_(sc_op.eq(DL_TEXT)):
            b.call(
                text.text,
                sc_str_l[sidx],
                sc_x_l[sidx],
                sc_y_l[sidx],
                sc_w_l[sidx],
                sc_p1_l[sidx],
                sc_p2_l[sidx],
            )
            b.stop_this_script()

        with b.if_(sc_op.eq(DL_STROKE_RECT)):
            b.call(
                prim.stroke_rect,
                sc_x_l[sidx],
                sc_y_l[sidx],
                sc_w_l[sidx],
                sc_h_l[sidx],
                sc_p1_l[sidx],
                sc_p2_l[sidx],
            )
            b.stop_this_script()

        with b.if_(sc_op.eq(DL_LINE)):
            b.call(
                prim.line,
                sc_x_l[sidx],
                sc_y_l[sidx],
                sc_w_l[sidx],
                sc_h_l[sidx],
                sc_p1_l[sidx],
                sc_p2_l[sidx],
            )
            b.stop_this_script()

        with b.if_(sc_op.eq(DL_FILL_CIRCLE)):
            b.call(
                prim.fill_circle,
                sc_x_l[sidx],
                sc_y_l[sidx],
                sc_w_l[sidx],
                sc_p1_l[sidx],
            )
            b.stop_this_script()

        with b.if_(sc_op.eq(DL_STROKE_CIRCLE)):
            b.call(
                prim.stroke_circle,
                sc_x_l[sidx],
                sc_y_l[sidx],
                sc_w_l[sidx],
                sc_p1_l[sidx],
                sc_p2_l[sidx],
            )
            b.stop_this_script()

        with b.if_(sc_op.eq(DL_FILL_TRI)):
            b.call(
                prim.fill_tri,
                sc_x_l[sidx],
                sc_y_l[sidx],
                sc_w_l[sidx],
                sc_h_l[sidx],
                sc_p1_l[sidx],
                sc_p2_l[sidx],
                sc_str_l[sidx],
            )
            b.stop_this_script()

        with b.if_(sc_op.eq(DL_FILL_RRECT)):
            b.call(
                prim.fill_rrect,
                sc_x_l[sidx],
                sc_y_l[sidx],
                sc_w_l[sidx],
                sc_h_l[sidx],
                sc_p1_l[sidx],
                sc_p2_l[sidx],
            )
            b.stop_this_script()

        with b.if_(sc_op.eq(DL_STROKE_RRECT)):
            b.call(
                prim.stroke_rrect,
                sc_x_l[sidx],
                sc_y_l[sidx],
                sc_w_l[sidx],
                sc_h_l[sidx],
                sc_p1_l[sidx],
                sc_p2_l[sidx],
                sc_str_l[sidx],
            )
            b.stop_this_script()

        with b.if_(sc_op.eq(DL_ICON)):
            b.call(
                icons.draw_icon,
                sc_p1_l[sidx],
                sc_x_l[sidx],
                sc_y_l[sidx],
                sc_w_l[sidx],
                sc_p2_l[sidx],
            )
            b.stop_this_script()

        with b.if_(sc_op.eq(DL_CLIP_PUSH)):
            b.call(
                clip.clip_push,
                sc_x_l[sidx],
                sc_y_l[sidx],
                sc_w_l[sidx],
                sc_h_l[sidx],
            )
            b.stop_this_script()

        with b.if_(sc_op.eq(DL_CLIP_POP)):
            b.call(clip.clip_pop)
            b.stop_this_script()

    with b.def_proc(
        "gfx_dispatch_cmd",
        ["idx"],
        warp=True,
        comment="Dispatch a single display-list command with flat early-exit branches.",
    ) as (dispatch_proc, args):
        (idx,) = args
        b.set_var(fl_op, state.dl_op[idx])
        with b.if_(gfx_rec_sc.eq(1)):
            b.call(record_sc_proc, idx)

        with b.if_(fl_op.eq(DL_FILL_RECT)):
            b.call(
                prim.fill_rect,
                state.dl_x[idx],
                state.dl_y[idx],
                state.dl_w[idx],
                state.dl_h[idx],
                state.dl_p1[idx],
            )
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_TEXT)):
            b.call(
                text.text,
                state.dl_str[idx],
                state.dl_x[idx],
                state.dl_y[idx],
                state.dl_w[idx],
                state.dl_p1[idx],
                state.dl_p2[idx],
            )
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_STROKE_RECT)):
            b.call(
                prim.stroke_rect,
                state.dl_x[idx],
                state.dl_y[idx],
                state.dl_w[idx],
                state.dl_h[idx],
                state.dl_p1[idx],
                state.dl_p2[idx],
            )
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_LINE)):
            b.call(
                prim.line,
                state.dl_x[idx],
                state.dl_y[idx],
                state.dl_w[idx],
                state.dl_h[idx],
                state.dl_p1[idx],
                state.dl_p2[idx],
            )
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_FILL_CIRCLE)):
            b.call(
                prim.fill_circle,
                state.dl_x[idx],
                state.dl_y[idx],
                state.dl_w[idx],
                state.dl_p1[idx],
            )
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_STROKE_CIRCLE)):
            b.call(
                prim.stroke_circle,
                state.dl_x[idx],
                state.dl_y[idx],
                state.dl_w[idx],
                state.dl_p1[idx],
                state.dl_p2[idx],
            )
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_FILL_TRI)):
            b.call(
                prim.fill_tri,
                state.dl_x[idx],
                state.dl_y[idx],
                state.dl_w[idx],
                state.dl_h[idx],
                state.dl_p1[idx],
                state.dl_p2[idx],
                state.dl_str[idx],
            )
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_FILL_RRECT)):
            b.call(
                prim.fill_rrect,
                state.dl_x[idx],
                state.dl_y[idx],
                state.dl_w[idx],
                state.dl_h[idx],
                state.dl_p1[idx],
                state.dl_p2[idx],
            )
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_STROKE_RRECT)):
            b.call(
                prim.stroke_rrect,
                state.dl_x[idx],
                state.dl_y[idx],
                state.dl_w[idx],
                state.dl_h[idx],
                state.dl_p1[idx],
                state.dl_p2[idx],
                state.dl_str[idx],
            )
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_ICON)):
            b.call(
                icons.draw_icon,
                state.dl_p1[idx],
                state.dl_x[idx],
                state.dl_y[idx],
                state.dl_w[idx],
                state.dl_p2[idx],
            )
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_CLIP_PUSH)):
            b.call(
                clip.clip_push,
                state.dl_x[idx],
                state.dl_y[idx],
                state.dl_w[idx],
                state.dl_h[idx],
            )
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_CLIP_POP)):
            b.call(clip.clip_pop)
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_CLIP_SET)):
            b.call(
                clip.clip_set,
                state.dl_x[idx],
                state.dl_y[idx],
                state.dl_w[idx],
                state.dl_h[idx],
            )
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_CLIP_RESET)):
            b.call(clip.clip_reset)
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_CLEAR)):
            b.call(prim.clear, state.dl_p1[idx])
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_SC_RESET)):
            b.delete_all(sc_op_l)
            b.delete_all(sc_x_l)
            b.delete_all(sc_y_l)
            b.delete_all(sc_w_l)
            b.delete_all(sc_h_l)
            b.delete_all(sc_p1_l)
            b.delete_all(sc_p2_l)
            b.delete_all(sc_str_l)
            b.set_vars([(gfx_rec_sc, 1), (sc_fps_idx, 0)])
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_SC_STOP)):
            b.set_var(gfx_rec_sc, 0)
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_SC_MARK_FPS)):
            b.set_var(sc_fps_idx, sc_op_l.length())
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_SC_PATCH_FPS)):
            with b.if_((sc_fps_idx >= 1).and_(sc_fps_idx <= sc_str_l.length())):
                b.replace_item(sc_str_l, sc_fps_idx, state.dl_str[idx])
            b.stop_this_script()

        with b.if_(fl_op.eq(DL_DAMAGE_REPLAY)):
            b.max_to(clip.dmg_x0, 0, floor(state.dl_x[idx]))
            b.max_to(clip.dmg_y0, 0, floor(state.dl_y[idx]))
            b.min_to(clip.dmg_x1, SCREEN_W, ceil(state.dl_x[idx] + state.dl_w[idx]))
            b.min_to(clip.dmg_y1, SCREEN_H, ceil(state.dl_y[idx] + state.dl_h[idx]))
            b.call(
                clip.clip_push,
                clip.dmg_x0,
                clip.dmg_y0,
                clip.dmg_x1 - clip.dmg_x0,
                clip.dmg_y1 - clip.dmg_y0,
            )
            with b.if_(state.clip_empty.eq(0)):
                b.set_var(clip.in_dmg, 1)
                b.set_vars([(sc_n, sc_op_l.length()), (sc_i, 1)])
                with b.repeat_until(sc_i > sc_n):
                    b.call(dispatch_sc_proc, sc_i)
                    b.change_var(sc_i, 1)
                b.set_var(clip.in_dmg, 0)
            b.call(clip.clip_pop)
            b.stop_this_script()

    with b.def_proc(
        "gfx_flush",
        [],
        warp=True,
        comment="Execute all queued display-list commands in a single atomic warp frame.",
    ) as (flush_proc, _):
        b.set_var(fl_n, state.dl_op.length())
        with b.if_(fl_n <= 0):
            b.stop_this_script()
        b.call(clip.clip_reset)
        b.set_vars([(gfx_rec_sc, 0), (clip.in_dmg, 0), (fl_i, 1)])
        with b.repeat_until(fl_i > fl_n):
            b.call(dispatch_proc, fl_i)
            b.change_var(fl_i, 1)
        b.pen_up()

    with b.when_broadcast_received("os:init_core"):
        b.hide()
        b.pen_up()
        b.delete_all(sc_op_l)
        b.delete_all(sc_x_l)
        b.delete_all(sc_y_l)
        b.delete_all(sc_w_l)
        b.delete_all(sc_h_l)
        b.delete_all(sc_p1_l)
        b.delete_all(sc_p2_l)
        b.delete_all(sc_str_l)
        b.set_vars([(gfx_rec_sc, 0), (sc_fps_idx, 0), (clip.in_dmg, 0)])
        b.call(text.font_init)
        b.call(icons.icon_init)
        b.call(clip.clip_reset)

    with b.when_broadcast_received("gfx:flush"):
        b.call(flush_proc)

    b.auto_layout()
    return sp

"""Gfx sprite assembly: 27 technical costumes, display-list flush loop, and handlers."""
from __future__ import annotations

from sb3gen import BlockBuilder, Project, Sprite

from ..assets.font_data import LOWER_LETTER_COSTUMES
from ..config import (
    DL_CLEAR,
    DL_CLIP_POP,
    DL_CLIP_PUSH,
    DL_CLIP_RESET,
    DL_CLIP_SET,
    DL_FILL_CIRCLE,
    DL_FILL_RECT,
    DL_FILL_RRECT,
    DL_FILL_TRI,
    DL_ICON,
    DL_ALPHA,
    DL_LINE,
    DL_STROKE_CIRCLE,
    DL_STROKE_RECT,
    DL_STROKE_RRECT,
    DL_TEXT,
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
    text = build_text_procs(sp, b, state, clip, prim)
    icons = build_icon_procs(sp, b, state, clip, prim, text)

    b.set_column("flush", header_note="DISPLAY-LIST DISPATCHER & FLUSH LOOP")
    fl_i = sp.add_var("fl_i", 0)
    fl_n = sp.add_var("fl_n", 0)
    fl_op = sp.add_var("fl_op", 0)

    with b.def_proc(
        "gfx_dispatch_cmd",
        ["idx"],
        warp=True,
        comment="Dispatch a single display-list command with flat early-exit branches.",
    ) as (dispatch_proc, args):
        (idx,) = args
        b.set_var(fl_op, state.dl_op[idx])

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

        with b.if_(fl_op.eq(DL_ALPHA)):
            b.call(prim.set_alpha, state.dl_p1[idx])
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
        b.call(prim.set_alpha, 1)
        b.set_var(fl_i, 1)
        with b.repeat_until(fl_i > fl_n):
            b.call(dispatch_proc, fl_i)
            b.change_var(fl_i, 1)
        b.call(prim.set_alpha, 1)
        b.pen_up()

    with b.when_broadcast_received("os:init_core"):
        b.hide()
        b.pen_up()
        b.call(text.font_init)
        b.call(icons.icon_init)
        b.call(clip.clip_reset)

    with b.when_broadcast_received("gfx:flush"):
        b.call(flush_proc)

    b.auto_layout()
    return sp

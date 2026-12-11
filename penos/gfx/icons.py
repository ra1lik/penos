"""Unified 100% Pen vector micro-icons (packed 0..14 polyline grid, clip-safe)."""
from __future__ import annotations

from dataclasses import dataclass

from sb3gen import BlockBuilder, ProcHandle, Sprite, letter_of, str_length

from ..config import HALF_H, HALF_W
from ..state import OSState
from .clip import ClipProcs
from .primitives import PrimProcs
from .text import TextProcs

# Icons 1..11 on a 0..14 (hex 0..e) grid centered at (7, 7):
# 1: Terminal  2: Files  3: Editor  4: Cube3D  5: Paint  6: Vector  7: .ps  8: Up  9: File  10: Settings/Sliders  11: Plus
PACKED_ICONS = "|".join(
    [
        "01e1ed0d01,355739,89b9",
        "015174e4ed0d01,0474",
        "1090d4de1e10,9094d4,47a7,4a9a",
        "70d3db7e1b1370,1377d3,777e",
        "41a1d4daad4d1a1441,45,74,a5,7a",
        "12d2,1c3672b6dc",
        "34073a,b4e7ba,826c",
        "7d71,2671c6",
        "2090c3ce2e20,9093c3,5898",
        "0333,3171753531,73e3,0b7b,79b9bd7d79,bbeb",
        "27c7,727c",
    ]
)


@dataclass
class IconProcs:
    icon_init: ProcHandle
    draw_icon: ProcHandle


def build_icon_procs(
    sp: Sprite, b: BlockBuilder, state: OSState, clip: ClipProcs, prim: PrimProcs, text: TextProcs
) -> IconProcs:
    b.set_column("icons", header_note="UNIFIED VECTOR MICRO-ICONS (PACKED 0..14 GRID)")

    ic_off = sp.add_list("IC_OFF")
    ic_end = sp.add_list("IC_END")
    ic_x = sp.add_list("IC_X")
    ic_y = sp.add_list("IC_Y")
    ic_op = sp.add_list("IC_OP")

    ii_pack = sp.add_var("ii_pack", "")
    ii_len = sp.add_var("ii_len", 0)
    ii_i = sp.add_var("ii_i", 0)
    ii_ch = sp.add_var("ii_ch", "")
    ii_new = sp.add_var("ii_new", 1)

    ic_sc = sp.add_var("ic_sc", 1)
    ic_r = sp.add_var("ic_r", 0.5)
    ic_x0 = sp.add_var("ic_x0", 0)
    ic_y0 = sp.add_var("ic_y0", 0)
    ic_in = sp.add_var("ic_in", 0)
    ic_s = sp.add_var("ic_s", 0)
    ic_e = sp.add_var("ic_e", 0)
    ic_k = sp.add_var("ic_k", 0)
    ic_px = sp.add_var("ic_px", 0)
    ic_py = sp.add_var("ic_py", 0)
    ic_ox = sp.add_var("ic_ox", 0)
    ic_oy = sp.add_var("ic_oy", 0)
    ic_opv = sp.add_var("ic_opv", 0)

    with b.def_proc(
        "gfx_icon_init",
        [],
        warp=True,
        comment="Unpack 11 vector micro-icons into IC_* lists at os:init_core.",
    ) as (icon_init, _):
        b.delete_all(ic_off)
        b.delete_all(ic_end)
        b.delete_all(ic_x)
        b.delete_all(ic_y)
        b.delete_all(ic_op)
        b.add_to_list(ic_off, 1)
        b.set_vars(
            [
                (ii_pack, PACKED_ICONS),
                (ii_len, str_length(ii_pack)),
                (ii_i, 1),
                (ii_new, 1),
            ]
        )
        with b.repeat_until(ii_i > ii_len):
            b.set_var(ii_ch, letter_of(ii_i, ii_pack))
            with b.if_else(ii_ch.eq("|")) as (is_sep, not_sep):
                with is_sep:
                    b.add_to_list(ic_end, ic_x.length())
                    b.add_to_list(ic_off, ic_x.length() + 1)
                    b.set_var(ii_new, 1)
                    b.change_var(ii_i, 1)
                with not_sep:
                    with b.if_else(ii_ch.eq(",")) as (is_comma, is_pair):
                        with is_comma:
                            b.set_var(ii_new, 1)
                            b.change_var(ii_i, 1)
                        with is_pair:
                            b.add_to_list(ic_x, text.hex_tbl.item_num(ii_ch) - 1)
                            b.add_to_list(ic_y, text.hex_tbl.item_num(letter_of(ii_i + 1, ii_pack)) - 1)
                            b.add_to_list(ic_op, 1 - ii_new)
                            b.set_var(ii_new, 0)
                            b.change_var(ii_i, 2)
        b.add_to_list(ic_end, ic_x.length())

    with b.def_proc(
        "gfx_draw_icon",
        ["icon_id", "x", "y", "size", "color"],
        warp=True,
        comment="Draw clip-safe vector micro-icon scaled from 0..14 grid.",
    ) as (draw_icon, args):
        icon_id, x, y, size, color = args
        with b.if_(
            (state.clip_empty.eq(1))
            .or_(size <= 0)
            .or_(icon_id < 1)
            .or_(icon_id > ic_off.length())
        ):
            b.stop_this_script()
        b.call(prim.pen_safe, size * 0.10)
        b.set_var(ic_r, prim.pr_ps * 0.5)
        b.set_var(ic_sc, (size - prim.pr_ps) / 14)
        with b.if_(ic_sc < 0):
            b.set_var(ic_sc, 0)
        b.set_vars([(ic_x0, x + ic_r), (ic_y0, y + ic_r)])
        b.pen_up()
        b.call(prim.set_color, color)
        b.set_vars([(ic_s, ic_off[icon_id]), (ic_e, ic_end[icon_id]), (ic_k, ic_s)])
        with b.if_else(
            (x >= state.clip_x0)
            .and_(x + size <= state.clip_x1)
            .and_(y >= state.clip_y0)
            .and_(y + size <= state.clip_y1)
        ) as (ic_fast, ic_clipped):
            with ic_fast:
                b.set_var(ic_in, 0)
                with b.repeat_until(ic_k > ic_e):
                    b.set_vars(
                        [
                            (ic_px, ic_x0 + ic_x[ic_k] * ic_sc - HALF_W),
                            (ic_py, HALF_H - (ic_y0 + ic_y[ic_k] * ic_sc)),
                            (ic_opv, ic_op[ic_k]),
                        ]
                    )
                    with b.if_else(ic_opv.eq(0)) as (ic_mv, ic_ln):
                        with ic_mv:
                            with b.if_(ic_in.eq(1)):
                                b.pen_up()
                            b.goto(ic_px, ic_py)
                            b.pen_down()
                            b.set_var(ic_in, 1)
                        with ic_ln:
                            b.goto(ic_px, ic_py)
                    b.change_var(ic_k, 1)
                b.pen_up()
            with ic_clipped:
                with b.repeat_until(ic_k > ic_e):
                    b.set_vars(
                        [
                            (ic_px, ic_x0 + ic_x[ic_k] * ic_sc),
                            (ic_py, ic_y0 + ic_y[ic_k] * ic_sc),
                            (ic_opv, ic_op[ic_k]),
                        ]
                    )
                    with b.if_else(ic_opv.eq(0)) as (ic_mv_c, ic_ln_c):
                        with ic_mv_c:
                            with b.if_else(ic_k.eq(ic_e)) as (dot_e, chk_n):
                                with dot_e:
                                    b.call(clip.clip_line_raw, ic_px, ic_py, ic_px, ic_py, ic_r)
                                with chk_n:
                                    with b.if_(ic_op[ic_k + 1].eq(0)):
                                        b.call(clip.clip_line_raw, ic_px, ic_py, ic_px, ic_py, ic_r)
                        with ic_ln_c:
                            b.call(clip.clip_line_raw, ic_ox, ic_oy, ic_px, ic_py, ic_r)
                    b.set_vars([(ic_ox, ic_px), (ic_oy, ic_py)])
                    b.change_var(ic_k, 1)

    return IconProcs(icon_init=icon_init, draw_icon=draw_icon)

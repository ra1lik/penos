"""Vector ASCII text engine with 27-costume case detection and clip fast-path."""
from __future__ import annotations

from dataclasses import dataclass

from sb3gen import (
    BlockBuilder,
    ListRef,
    ProcHandle,
    Sprite,
    abs_,
    costume_number,
    floor,
    letter_of,
    str_length,
)

from ..assets.font_data import (
    CHAR_ORDER_STR,
    GLYPH_CHARS,
    HEX_DIGITS,
    pack_font,
)
from ..config import HALF_H, HALF_W
from ..state import OSState
from .clip import ClipProcs
from .primitives import PrimProcs

FALLBACK_Q_GLYPH = GLYPH_CHARS.index("?") + 1


@dataclass
class TextProcs:
    font_init: ProcHandle
    text: ProcHandle
    measure_text: ProcHandle
    hex_tbl: ListRef


def build_text_procs(
    sp: Sprite, b: BlockBuilder, state: OSState, clip: ClipProcs, prim: PrimProcs
) -> TextProcs:
    b.set_column("text", header_note="ASCII VECTOR FONT UNPACKER & TEXT ENGINE")

    # Local font geometry lists (populated once at os:init)
    fnt_off = sp.add_list("FNT_OFF")
    fnt_end = sp.add_list("FNT_END")
    fnt_x = sp.add_list("FNT_X")
    fnt_y = sp.add_list("FNT_Y")
    fnt_op = sp.add_list("FNT_OP")
    hex_tbl = sp.add_list("HEX_TBL")

    # Font init scratch vars
    fi_pack = sp.add_var("fi_pack", "")
    fi_len = sp.add_var("fi_len", 0)
    fi_i = sp.add_var("fi_i", 0)
    fi_ch = sp.add_var("fi_ch", "")
    fi_ch2 = sp.add_var("fi_ch2", "")
    fi_new_poly = sp.add_var("fi_new_poly", 1)
    fi_need_adv = sp.add_var("fi_need_adv", 1)

    # Text render scratch vars
    tx_len = sp.add_var("tx_len", 0)
    tx_i = sp.add_var("tx_i", 0)
    tx_ch = sp.add_var("tx_ch", "")
    tx_ci = sp.add_var("tx_ci", 0)
    tx_gid = sp.add_var("tx_gid", 0)
    tx_sc = sp.add_var("tx_sc", 1)
    tx_pw = sp.add_var("tx_pw", 1)
    tx_r = sp.add_var("tx_r", 0.5)
    tx_gx = sp.add_var("tx_gx", 0)
    tx_adv = sp.add_var("tx_adv", 0)
    tx_dx = sp.add_var("tx_dx", 0)
    tx_s = sp.add_var("tx_s", 0)
    tx_e = sp.add_var("tx_e", 0)
    tx_k = sp.add_var("tx_k", 0)
    tx_px = sp.add_var("tx_px", 0)
    tx_py = sp.add_var("tx_py", 0)
    tx_ox = sp.add_var("tx_ox", 0)
    tx_oy = sp.add_var("tx_oy", 0)
    tx_op = sp.add_var("tx_op", 0)
    tx_in_stroke = sp.add_var("tx_in_stroke", 0)
    tx_y_ok = sp.add_var("tx_y_ok", 0)
    tx_mstep = sp.add_var("tx_mstep", 0)
    tx_skip = sp.add_var("tx_skip", 0)

    packed_font_str = pack_font()

    with b.def_proc(
        "gfx_font_init",
        [],
        warp=True,
        comment="Unpack compact 95-glyph ASCII font into Stage FONT_ADV/FONT_CHAR_TBL and Gfx tables.",
    ) as (font_init, _):
        b.delete_all(state.font_char_tbl)
        b.delete_all(state.font_adv)
        b.delete_all(fnt_off)
        b.delete_all(fnt_end)
        b.delete_all(fnt_x)
        b.delete_all(fnt_y)
        b.delete_all(fnt_op)
        b.delete_all(hex_tbl)

        # Populate HEX_TBL ('0'..'f')
        b.set_vars([(fi_pack, HEX_DIGITS), (fi_i, 1)])
        with b.repeat(len(HEX_DIGITS)):
            b.add_to_list(hex_tbl, letter_of(fi_i, fi_pack))
            b.change_var(fi_i, 1)

        # Populate Stage FONT_CHAR_TBL (69 chars)
        b.set_vars([(fi_pack, CHAR_ORDER_STR), (fi_i, 1)])
        with b.repeat(len(CHAR_ORDER_STR)):
            b.add_to_list(state.font_char_tbl, letter_of(fi_i, fi_pack))
            b.change_var(fi_i, 1)

        # Unpack packed font string
        b.set_vars(
            [
                (fi_pack, packed_font_str),
                (fi_len, str_length(fi_pack)),
                (fi_i, 1),
                (fi_need_adv, 1),
                (fi_new_poly, 1),
            ]
        )
        with b.repeat_until(fi_i > fi_len):
            b.set_var(fi_ch, letter_of(fi_i, fi_pack))
            with b.if_else(fi_ch.eq("|")) as (is_sep, not_sep):
                with is_sep:
                    b.add_to_list(fnt_end, fnt_x.length())
                    b.set_vars([(fi_need_adv, 1), (fi_new_poly, 1)])
                    b.change_var(fi_i, 1)
                with not_sep:
                    with b.if_else(fi_need_adv.eq(1)) as (read_adv, read_body):
                        with read_adv:
                            b.add_to_list(state.font_adv, hex_tbl.item_num(fi_ch) - 1)
                            b.add_to_list(fnt_off, fnt_x.length() + 1)
                            b.set_vars([(fi_need_adv, 0), (fi_new_poly, 1)])
                            b.change_var(fi_i, 1)
                        with read_body:
                            with b.if_else(fi_ch.eq(",")) as (is_comma, is_pair):
                                with is_comma:
                                    b.set_var(fi_new_poly, 1)
                                    b.change_var(fi_i, 1)
                                with is_pair:
                                    b.set_var(fi_ch2, letter_of(fi_i + 1, fi_pack))
                                    b.add_to_list(fnt_x, hex_tbl.item_num(fi_ch) - 1)
                                    b.add_to_list(fnt_y, hex_tbl.item_num(fi_ch2) - 1)
                                    b.add_to_list(fnt_op, 0 if False else (1 - fi_new_poly))
                                    b.set_var(fi_new_poly, 0)
                                    b.change_var(fi_i, 2)
        # Close final glyph
        b.add_to_list(fnt_end, fnt_x.length())

    with b.def_proc(
        "gfx_text",
        ["text", "x", "y", "size", "color", "mono"],
        warp=True,
        comment="Render ASCII text with 27-costume case lookup and unclipped/clipped fast paths.",
    ) as (text_proc, args):
        text_arg, x, y, size, color, mono = args
        with b.if_((state.clip_empty.eq(1)).or_(size <= 0)):
            b.stop_this_script()
        b.set_var(tx_len, str_length(text_arg))
        with b.if_(tx_len <= 0):
            b.stop_this_script()

        b.set_var(tx_sc, size / state.font_unit_h)
        b.set_var(tx_pw, size * 0.115)
        with b.if_(tx_pw <= 1.00005):
            b.set_var(tx_pw, 1.0001)
        with b.if_(abs_(tx_pw - 3) < 0.001):
            b.set_var(tx_pw, 2.9999)
        b.set_var(tx_r, tx_pw * 0.5)

        # Whole-string vertical clip reject + precomputed Y fast-path flag
        with b.if_((y + 14 * tx_sc + tx_r < state.clip_y0).or_(y - tx_r > state.clip_y1)):
            b.stop_this_script()
        with b.if_else(
            (y - tx_r >= state.clip_y0).and_(y + 14 * tx_sc + tx_r <= state.clip_y1)
        ) as (y_in, y_out):
            with y_in:
                b.set_var(tx_y_ok, 1)
            with y_out:
                b.set_var(tx_y_ok, 0)

        b.pen_up()
        b.call(prim.set_color, color)
        b.pen_size(tx_pw)
        b.set_vars([(tx_gx, x), (tx_i, 1)])

        # O(1) left-clip skip for monospace text during tiny damage-rect replays
        with b.if_(mono.eq(1)):
            b.set_var(tx_mstep, state.font_mono_adv * tx_sc)
            with b.if_(tx_mstep > 0):
                b.set_var(tx_skip, floor((state.clip_x0 - tx_r - x) / tx_mstep) - 1)
                with b.if_(tx_skip > 0):
                    with b.if_(tx_skip >= tx_len):
                        b.stop_this_script()
                    b.change_var(tx_i, tx_skip)
                    b.change_var(tx_gx, tx_skip * tx_mstep)

        with b.repeat_until(tx_i > tx_len):
            with b.if_(tx_gx - tx_r > state.clip_x1):
                b.pen_up()
                b.stop_this_script()

            b.set_var(tx_ch, letter_of(tx_i, text_arg))
            b.set_var(tx_ci, state.font_char_tbl.item_num(tx_ch))

            # Map char_tbl index -> glyph_id (1..95)
            with b.if_else(tx_ci.eq(1)) as (is_space, not_space):
                with is_space:
                    b.set_var(tx_gid, 1)
                with not_space:
                    with b.if_else(tx_ci.eq(0)) as (unknown_ch, known_ch):
                        with unknown_ch:
                            b.set_var(tx_gid, FALLBACK_Q_GLYPH)
                        with known_ch:
                            with b.if_else(tx_ci <= 27) as (is_letter, is_sym):
                                with is_letter:
                                    b.switch_costume("_")
                                    b.switch_costume(tx_ch)
                                    with b.if_else(costume_number().eq(1)) as (is_upper, is_lower):
                                        with is_upper:
                                            b.set_var(tx_gid, tx_ci + 26)
                                        with is_lower:
                                            b.set_var(tx_gid, tx_ci)
                                with is_sym:
                                    b.set_var(tx_gid, tx_ci + 26)

            b.set_var(tx_adv, state.font_adv[tx_gid])
            with b.if_else(mono.eq(1)) as (is_mono, is_prop):
                with is_mono:
                    b.set_var(tx_dx, (state.font_mono_adv - tx_adv) * 0.5 * tx_sc)
                    b.set_var(tx_adv, state.font_mono_adv * tx_sc)
                with is_prop:
                    b.set_var(tx_dx, 0)
                    b.set_var(tx_adv, tx_adv * tx_sc)

            # Skip space & glyphs completely to the left of clip_x0
            with b.if_((tx_gid > 1).and_(tx_gx + tx_adv + tx_r >= state.clip_x0)):
                b.set_vars([(tx_s, fnt_off[tx_gid]), (tx_e, fnt_end[tx_gid])])
                with b.if_(tx_s <= tx_e):
                    with b.if_else(
                        (tx_y_ok.eq(1))
                        .and_(tx_gx - tx_r >= state.clip_x0)
                        .and_(tx_gx + tx_adv + tx_r <= state.clip_x1)
                    ) as (fast_unclipped, slow_clipped):
                        with fast_unclipped:
                            b.set_var(tx_k, tx_s)
                            b.set_var(tx_in_stroke, 0)
                            with b.repeat_until(tx_k > tx_e):
                                b.set_vars(
                                    [
                                        (tx_px, tx_gx + tx_dx + fnt_x[tx_k] * tx_sc - HALF_W),
                                        (tx_py, HALF_H - (y + fnt_y[tx_k] * tx_sc)),
                                        (tx_op, fnt_op[tx_k]),
                                    ]
                                )
                                with b.if_else(tx_op.eq(0)) as (is_move, is_line):
                                    with is_move:
                                        with b.if_(tx_in_stroke.eq(1)):
                                            b.pen_up()
                                        b.goto(tx_px, tx_py)
                                        b.pen_down()
                                        b.set_var(tx_in_stroke, 1)
                                    with is_line:
                                        b.goto(tx_px, tx_py)
                                b.change_var(tx_k, 1)
                            b.pen_up()
                        with slow_clipped:
                            b.set_var(tx_k, tx_s)
                            with b.repeat_until(tx_k > tx_e):
                                b.set_vars(
                                    [
                                        (tx_px, tx_gx + tx_dx + fnt_x[tx_k] * tx_sc),
                                        (tx_py, y + fnt_y[tx_k] * tx_sc),
                                        (tx_op, fnt_op[tx_k]),
                                    ]
                                )
                                with b.if_else(tx_op.eq(0)) as (is_move_c, is_line_c):
                                    with is_move_c:
                                        # Draw dot if next point is also move or end of glyph
                                        with b.if_else(tx_k.eq(tx_e)) as (dot_end, check_next):
                                            with dot_end:
                                                b.call(clip.clip_line_raw, tx_px, tx_py, tx_px, tx_py, tx_r)
                                            with check_next:
                                                with b.if_(fnt_op[tx_k + 1].eq(0)):
                                                    b.call(clip.clip_line_raw, tx_px, tx_py, tx_px, tx_py, tx_r)
                                    with is_line_c:
                                        b.call(clip.clip_line_raw, tx_ox, tx_oy, tx_px, tx_py, tx_r)
                                b.set_vars([(tx_ox, tx_px), (tx_oy, tx_py)])
                                b.change_var(tx_k, 1)

            b.change_var(tx_gx, tx_adv)
            b.change_var(tx_i, 1)

    with b.def_proc(
        "gfx_measure_text",
        ["text", "size", "mono"],
        warp=True,
        comment="Compute pixel width of ASCII text into Stage gfx_measured_w.",
    ) as (measure_proc, args):
        text_arg, size, mono = args
        b.set_var(tx_len, str_length(text_arg))
        with b.if_((tx_len <= 0).or_(size <= 0)):
            b.set_var(state.gfx_measured_w, 0)
            b.stop_this_script()
        b.set_var(tx_sc, size / state.font_unit_h)
        with b.if_(mono.eq(1)):
            b.set_var(state.gfx_measured_w, tx_len * state.font_mono_adv * tx_sc)
            b.stop_this_script()

        b.set_vars([(tx_gx, 0), (tx_i, 1)])
        with b.repeat_until(tx_i > tx_len):
            b.set_var(tx_ch, letter_of(tx_i, text_arg))
            b.set_var(tx_ci, state.font_char_tbl.item_num(tx_ch))
            with b.if_else(tx_ci.eq(1)) as (is_sp, not_sp):
                with is_sp:
                    b.change_var(tx_gx, state.font_space_adv * tx_sc)
                with not_sp:
                    with b.if_else(tx_ci.eq(0)) as (unk, kn):
                        with unk:
                            b.change_var(tx_gx, state.font_adv[FALLBACK_Q_GLYPH] * tx_sc)
                        with kn:
                            with b.if_else(tx_ci <= 27) as (let, sym):
                                with let:
                                    b.switch_costume("_")
                                    b.switch_costume(tx_ch)
                                    with b.if_else(costume_number().eq(1)) as (up, lo):
                                        with up:
                                            b.change_var(tx_gx, state.font_adv[tx_ci + 26] * tx_sc)
                                        with lo:
                                            b.change_var(tx_gx, state.font_adv[tx_ci] * tx_sc)
                                with sym:
                                    b.change_var(tx_gx, state.font_adv[tx_ci + 26] * tx_sc)
            b.change_var(tx_i, 1)
        b.set_var(state.gfx_measured_w, tx_gx)

    return TextProcs(
        font_init=font_init,
        text=text_proc,
        measure_text=measure_proc,
        hex_tbl=hex_tbl,
    )

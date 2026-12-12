"""2D pen primitives (clear, fill_rect, stroke_rect, line, fill_circle, stroke_circle)."""
from __future__ import annotations

from dataclasses import dataclass

from sb3gen import BlockBuilder, ProcHandle, Sprite, VarRef, abs_, cos, floor, round_, sin, sqrt

from ..config import HALF_H, HALF_W, SCREEN_H, SCREEN_W
from ..state import OSState
from .clip import ClipProcs


@dataclass
class PrimProcs:
    clear: ProcHandle
    fill_rect: ProcHandle
    stroke_rect: ProcHandle
    line: ProcHandle
    fill_circle: ProcHandle
    stroke_circle: ProcHandle
    fill_tri: ProcHandle
    fill_rrect: ProcHandle
    stroke_rrect: ProcHandle
    pen_safe: ProcHandle
    pr_ps: VarRef
    set_alpha: ProcHandle
    set_color: ProcHandle
    pr_tr: VarRef


def build_primitive_procs(
    sp: Sprite, b: BlockBuilder, state: OSState, clip: ClipProcs
) -> PrimProcs:
    b.set_column("primitives", header_note="2D PEN PRIMITIVES (CLIP-SAFE, SHARP RECTANGLES)")

    # Scratch variables for rect & circle rasterization
    rx0 = sp.add_var("pr_rx0", 0)
    ry0 = sp.add_var("pr_ry0", 0)
    rx1 = sp.add_var("pr_rx1", 0)
    ry1 = sp.add_var("pr_ry1", 0)
    rw = sp.add_var("pr_rw", 0)
    rh = sp.add_var("pr_rh", 0)
    min_d = sp.add_var("pr_min_d", 0)
    step_d = sp.add_var("pr_step_d", 1)
    pr_r = sp.add_var("pr_r", 0)
    ix0 = sp.add_var("pr_ix0", 0)
    iy0 = sp.add_var("pr_iy0", 0)
    ix1 = sp.add_var("pr_ix1", 0)
    iy1 = sp.add_var("pr_iy1", 0)

    c_dy = sp.add_var("pr_cdy", 0)
    c_end = sp.add_var("pr_cend", 0)
    c_hw = sp.add_var("pr_chw", 0)
    c_lx = sp.add_var("pr_clx", 0)
    c_rx = sp.add_var("pr_crx", 0)
    c_y = sp.add_var("pr_cy", 0)
    c_n = sp.add_var("pr_cn", 0)
    c_da = sp.add_var("pr_cda", 0)
    c_a = sp.add_var("pr_ca", 0)
    c_px0 = sp.add_var("pr_cpx0", 0)
    c_py0 = sp.add_var("pr_cpy0", 0)
    c_px1 = sp.add_var("pr_cpx1", 0)
    c_py1 = sp.add_var("pr_cpy1", 0)
    c_rad = sp.add_var("pr_crad", 0)

    tx0 = sp.add_var("pr_tx0", 0)
    ty0 = sp.add_var("pr_ty0", 0)
    tx1 = sp.add_var("pr_tx1", 0)
    ty1 = sp.add_var("pr_ty1", 0)
    tx2 = sp.add_var("pr_tx2", 0)
    ty2 = sp.add_var("pr_ty2", 0)
    tr_minx = sp.add_var("pr_tminx", 0)
    tr_maxx = sp.add_var("pr_tmaxx", 0)
    tr_miny = sp.add_var("pr_tminy", 0)
    tr_maxy = sp.add_var("pr_tmaxy", 0)
    tr_tmp = sp.add_var("pr_ttmp", 0)
    tr_inv02 = sp.add_var("pr_tinv02", 0)
    tr_inv01 = sp.add_var("pr_tinv01", 0)
    tr_inv12 = sp.add_var("pr_tinv12", 0)
    tr_cy = sp.add_var("pr_tcy", 0)
    tr_cy_end = sp.add_var("pr_tcye", 0)
    tr_xa = sp.add_var("pr_txa", 0)
    tr_xb = sp.add_var("pr_txb", 0)
    tr_lx = sp.add_var("pr_tlx", 0)
    tr_rx = sp.add_var("pr_trx", 0)
    tr_dy10 = sp.add_var("pr_tdy10", 0)
    tr_dy21 = sp.add_var("pr_tdy21", 0)

    tr_a = sp.add_var("pr_ta", 0)
    tr_b = sp.add_var("pr_tb", 0)
    tr_c = sp.add_var("pr_tc", 0)
    tr_p = sp.add_var("pr_tp", 0)
    tr_area2 = sp.add_var("pr_tarea2", 0)
    tr_r = sp.add_var("pr_tr_r", 0)
    tr_ix = sp.add_var("pr_tix", 0)
    tr_iy = sp.add_var("pr_tiy", 0)
    tr_dmax = sp.add_var("pr_tdmax", 0)
    tr_u = sp.add_var("pr_tu", 0)
    tr_t = sp.add_var("pr_tt", 0)
    tr_w = sp.add_var("pr_tw", 0)
    tr_du = sp.add_var("pr_tdu", 0)
    tr_unclip = sp.add_var("pr_tunclip", 0)
    tr_px0 = sp.add_var("pr_tpx0", 0)
    tr_py0 = sp.add_var("pr_tpy0", 0)
    tr_px1 = sp.add_var("pr_tpx1", 0)
    tr_py1 = sp.add_var("pr_tpy1", 0)
    tr_px2 = sp.add_var("pr_tpx2", 0)
    tr_py2 = sp.add_var("pr_tpy2", 0)

    pr_rr = sp.add_var("pr_rr", 0)
    pr_in = sp.add_var("pr_in", 0)
    pr_alx = sp.add_var("pr_alx", 0)
    pr_arx = sp.add_var("pr_arx", 0)
    pr_aty = sp.add_var("pr_aty", 0)
    pr_aby = sp.add_var("pr_aby", 0)
    pr_sx0 = sp.add_var("pr_sx0", 0)
    pr_sy0 = sp.add_var("pr_sy0", 0)
    pr_sx1 = sp.add_var("pr_sx1", 0)
    pr_sy1 = sp.add_var("pr_sy1", 0)
    pr_sr = sp.add_var("pr_sr", 0)
    pr_ht = sp.add_var("pr_ht", 0)
    pr_ps = sp.add_var("pr_ps", 1.0001)
    pr_tr = sp.add_var("pr_tr", 0)
    pr_mh = sp.add_var("pr_mh", 0)
    pr_dy_max = sp.add_var("pr_dymax", 0)
    pr_ty = sp.add_var("pr_ty", 0)
    pr_by = sp.add_var("pr_by", 0)

    with b.def_proc(
        "gfx_pen_safe",
        ["sz"],
        warp=True,
        comment="Clamp pen size >= 1.0001 and avoid Scratch/TurboWarp PenSkin 1 & 3 +0.5px offset.",
    ) as (pen_safe_proc, args):
        (sz,) = args
        b.set_var(pr_ps, sz)
        with b.if_(pr_ps <= 1.00005):
            b.set_var(pr_ps, 1.0001)
        with b.if_(abs_(pr_ps - 3) < 0.001):
            b.set_var(pr_ps, 2.9999)
        b.pen_size(pr_ps)

    with b.def_proc("gfx_set_alpha", ["a"], warp=True) as (set_alpha_proc, args):
        (a_arg,) = args
        b.set_var(pr_tr, (1 - a_arg) * 100)
        b.clamp_var(pr_tr, 0, 100)

    with b.def_proc("gfx_set_color", ["col"], warp=True) as (set_color_proc, args):
        (col_arg,) = args
        b.pen_color(col_arg)
        with b.if_(pr_tr > 0):
            b.pen_transparency(pr_tr)

    with b.def_proc("gfx_clear", ["bg_color"], warp=True) as (clear_proc, args):
        (bg_color,) = args
        b.pen_up()
        b.pen_clear()
        with b.if_(bg_color >= 0):
            b.pen_color(bg_color)
            b.pen_size(SCREEN_H + 4)
            b.goto(-HALF_W, 0)
            b.pen_down()
            b.goto(HALF_W, 0)
            b.pen_up()

    with b.def_proc(
        "gfx_fill_rect",
        ["x", "y", "w", "h", "color"],
        warp=True,
        comment="Clipped sharp-corner filled rectangle via 2x growing concentric frames.",
    ) as (fill_rect, args):
        x, y, w, h, color = args
        with b.if_((state.clip_empty.eq(1)).or_(w <= 0).or_(h <= 0)):
            b.stop_this_script()

        b.max_to(rx0, state.clip_x0, x)
        b.max_to(ry0, state.clip_y0, y)
        b.min_to(rx1, state.clip_x1, x + w)
        b.min_to(ry1, state.clip_y1, y + h)
        b.set_vars([(rw, rx1 - rx0), (rh, ry1 - ry0)])
        with b.if_((rw < 0.99).or_(rh < 0.99)):
            b.stop_this_script()

        b.call(set_color_proc, color)
        b.min_to(min_d, rw, rh)
        b.set_var(step_d, 1.0001)

        with b.repeat_until(step_d >= min_d):
            b.call(pen_safe_proc, step_d)
            b.set_var(pr_r, pr_ps * 0.5)
            b.set_vars(
                [
                    (ix0, rx0 + pr_r - HALF_W),
                    (iy0, HALF_H - (ry0 + pr_r)),
                    (ix1, rx1 - pr_r - HALF_W),
                    (iy1, HALF_H - (ry1 - pr_r)),
                ]
            )
            b.goto(ix0, iy0)
            b.pen_down()
            b.goto(ix1, iy0)
            b.goto(ix1, iy1)
            b.goto(ix0, iy1)
            b.goto(ix0, iy0)
            b.pen_up()

            b.set_vars(
                [
                    (rx0, rx0 + pr_r),
                    (ry0, ry0 + pr_r),
                    (rx1, rx1 - pr_r),
                    (ry1, ry1 - pr_r),
                ]
            )
            b.set_vars([(rw, rx1 - rx0), (rh, ry1 - ry0)])
            b.min_to(min_d, rw, rh)
            b.set_var(step_d, step_d * 2)

        with b.if_((step_d <= 1.0002).or_(min_d > step_d * 0.5)):
            with b.if_(min_d > 0):
                b.call(pen_safe_proc, min_d)
                b.set_var(pr_r, pr_ps * 0.5)
                with b.if_else(rw >= rh) as (wide, tall):
                    with wide:
                        b.set_vars([(ix0, rx0 + pr_r), (ix1, rx1 - pr_r)])
                        with b.if_(ix0 > ix1):
                            b.set_var(ix0, rx0 + rw * 0.5)
                            b.set_var(ix1, ix0)
                        b.set_var(iy0, HALF_H - (ry0 + rh * 0.5))
                        b.goto(ix0 - HALF_W, iy0)
                        b.pen_down()
                        b.goto(ix1 - HALF_W, iy0)
                        b.pen_up()
                    with tall:
                        b.set_vars([(iy0, ry0 + pr_r), (iy1, ry1 - pr_r)])
                        with b.if_(iy0 > iy1):
                            b.set_var(iy0, ry0 + rh * 0.5)
                            b.set_var(iy1, iy0)
                        b.set_var(ix0, rx0 + rw * 0.5 - HALF_W)
                        b.goto(ix0, HALF_H - iy0)
                        b.pen_down()
                        b.goto(ix0, HALF_H - iy1)
                        b.pen_up()

    with b.def_proc(
        "gfx_stroke_rect",
        ["x", "y", "w", "h", "thickness", "color"],
        warp=True,
        comment="Clip-safe rectangle outline via continuous 5-point closed path.",
    ) as (stroke_rect, args):
        x, y, w, h, thickness, color = args
        with b.if_(
            (state.clip_empty.eq(1))
            .or_(w <= 0)
            .or_(h <= 0)
            .or_(thickness <= 0)
            .or_(x + w <= state.clip_x0)
            .or_(x >= state.clip_x1)
            .or_(y + h <= state.clip_y0)
            .or_(y >= state.clip_y1)
        ):
            b.stop_this_script()

        b.call(pen_safe_proc, thickness)
        with b.if_((pr_ps * 2 >= w).or_(pr_ps * 2 >= h)):
            b.call(fill_rect, x, y, w, h, color)
            b.stop_this_script()

        b.call(set_color_proc, color)
        b.set_var(pr_ht, pr_ps * 0.5)
        b.set_vars(
            [
                (pr_sx0, x + pr_ht),
                (pr_sy0, y + pr_ht),
                (pr_sx1, x + w - pr_ht),
                (pr_sy1, y + h - pr_ht),
            ]
        )

        with b.if_else(
            (x >= state.clip_x0)
            .and_(x + w <= state.clip_x1)
            .and_(y >= state.clip_y0)
            .and_(y + h <= state.clip_y1)
        ) as (sr_unclipped, sr_clipped):
            with sr_unclipped:
                b.goto(pr_sx0 - HALF_W, HALF_H - pr_sy0)
                b.pen_down()
                b.goto(pr_sx1 - HALF_W, HALF_H - pr_sy0)
                b.goto(pr_sx1 - HALF_W, HALF_H - pr_sy1)
                b.goto(pr_sx0 - HALF_W, HALF_H - pr_sy1)
                b.goto(pr_sx0 - HALF_W, HALF_H - pr_sy0)
                b.pen_up()
            with sr_clipped:
                b.call(clip.clip_line_raw, pr_sx0, pr_sy0, pr_sx1, pr_sy0, pr_ht)
                b.call(clip.clip_line_raw, pr_sx1, pr_sy0, pr_sx1, pr_sy1, pr_ht)
                b.call(clip.clip_line_raw, pr_sx1, pr_sy1, pr_sx0, pr_sy1, pr_ht)
                b.call(clip.clip_line_raw, pr_sx0, pr_sy1, pr_sx0, pr_sy0, pr_ht)

    with b.def_proc(
        "gfx_line",
        ["x0", "y0", "x1", "y1", "thickness", "color"],
        warp=True,
    ) as (line_proc, args):
        x0, y0, x1, y1, thickness, color = args
        with b.if_((state.clip_empty.eq(1)).or_(thickness <= 0)):
            b.stop_this_script()
        b.call(set_color_proc, color)
        b.call(pen_safe_proc, thickness)
        b.call(clip.clip_line_raw, x0, y0, x1, y1, pr_ps * 0.5)

    with b.def_proc(
        "gfx_fill_circle",
        ["cx", "cy", "radius", "color"],
        warp=True,
        comment="O(1) pen dot when inside clip; horizontal scanline chords when clipped.",
    ) as (fill_circle, args):
        cx, cy, radius, color = args
        with b.if_((state.clip_empty.eq(1)).or_(radius <= 0)):
            b.stop_this_script()
        with b.if_(
            (cx - radius >= state.clip_x0)
            .and_(cx + radius <= state.clip_x1)
            .and_(cy - radius >= state.clip_y0)
            .and_(cy + radius <= state.clip_y1)
        ):
            b.call(set_color_proc, color)
            b.call(pen_safe_proc, radius * 2)
            b.goto(cx - HALF_W, HALF_H - cy)
            b.pen_down()
            b.pen_up()
            b.stop_this_script()

        # Clipped fallback: pen_safe(1) horizontal chords inset by pr_r on all edges
        b.call(set_color_proc, color)
        b.call(pen_safe_proc, 1)
        b.set_var(pr_r, pr_ps * 0.5)
        b.max_to(c_y, state.clip_y0 + pr_r, cy - radius + pr_r)
        b.min_to(c_end, state.clip_y1 - pr_r, cy + radius - pr_r)
        with b.if_(c_y > c_end):
            b.stop_this_script()

        b.set_var(pr_in, radius - pr_r)
        with b.if_(pr_in < 0):
            b.set_var(pr_in, 0)
        b.set_var(c_rad, pr_in * pr_in)
        with b.repeat_until(c_y > c_end):
            b.set_var(c_dy, c_y - cy)
            b.set_var(c_hw, c_rad - c_dy * c_dy)
            with b.if_(c_hw >= 0):
                b.set_var(c_hw, sqrt(c_hw))
                b.max_to(c_lx, state.clip_x0 + pr_r, cx - c_hw)
                b.min_to(c_rx, state.clip_x1 - pr_r, cx + c_hw)
                with b.if_(c_lx <= c_rx):
                    b.goto(c_lx - HALF_W, HALF_H - c_y)
                    b.pen_down()
                    b.goto(c_rx - HALF_W, HALF_H - c_y)
                    b.pen_up()
            with b.if_else(c_y < c_end) as (more_y, done_y):
                with more_y:
                    b.change_var(c_y, 0.5)
                    with b.if_(c_y > c_end):
                        b.set_var(c_y, c_end)
                with done_y:
                    b.set_var(c_y, c_end + 1)

    with b.def_proc(
        "gfx_stroke_circle",
        ["cx", "cy", "radius", "thickness", "color"],
        warp=True,
    ) as (stroke_circle, args):
        cx, cy, radius, thickness, color = args
        with b.if_((state.clip_empty.eq(1)).or_(radius <= 0).or_(thickness <= 0)):
            b.stop_this_script()
        b.set_var(c_n, round_(radius * 1.2))
        b.clamp_var(c_n, 16, 36)
        b.set_var(c_da, 360 / c_n)
        b.call(set_color_proc, color)
        b.call(pen_safe_proc, thickness)
        b.set_var(pr_r, pr_ps * 0.5)

        with b.if_else(
            (cx - radius - pr_r >= state.clip_x0)
            .and_(cx + radius + pr_r <= state.clip_x1)
            .and_(cy - radius - pr_r >= state.clip_y0)
            .and_(cy + radius + pr_r <= state.clip_y1)
        ) as (unclipped, clipped):
            with unclipped:
                b.goto(cx + radius - HALF_W, HALF_H - cy)
                b.pen_down()
                b.set_var(c_a, c_da)
                with b.repeat(c_n):
                    b.goto(cx + radius * cos(c_a) - HALF_W, HALF_H - (cy + radius * sin(c_a)))
                    b.change_var(c_a, c_da)
                b.pen_up()
            with clipped:
                b.set_vars([(c_px0, cx + radius), (c_py0, cy), (c_a, c_da)])
                with b.repeat(c_n):
                    b.set_vars(
                        [
                            (c_px1, cx + radius * cos(c_a)),
                            (c_py1, cy + radius * sin(c_a)),
                        ]
                    )
                    b.call(clip.clip_line_raw, c_px0, c_py0, c_px1, c_py1, pr_r)
                    b.set_vars([(c_px0, c_px1), (c_py0, c_py1)])
                    b.change_var(c_a, c_da)

    def _swap_tri_v(xa_v, ya_v, xb_v, yb_v) -> None:
        b.set_var(tr_tmp, xa_v)
        b.set_var(xa_v, xb_v)
        b.set_var(xb_v, tr_tmp)
        b.set_var(tr_tmp, ya_v)
        b.set_var(ya_v, yb_v)
        b.set_var(yb_v, tr_tmp)

    with b.def_proc(
        "gfx_fill_tri",
        ["x0", "y0", "x1", "y1", "x2", "y2", "color"],
        warp=True,
        comment="Clip-safe vector filled triangle via incenter concentric triangles + incircle.",
    ) as (fill_tri, args):
        vx0, vy0, vx1, vy1, vx2, vy2, color = args
        with b.if_((state.clip_empty.eq(1)).or_(pr_tr >= 99.5)):
            b.stop_this_script()

        b.min_to(tr_minx, vx0, vx1)
        b.min_to(tr_minx, tr_minx, vx2)
        b.max_to(tr_maxx, vx0, vx1)
        b.max_to(tr_maxx, tr_maxx, vx2)
        b.min_to(tr_miny, vy0, vy1)
        b.min_to(tr_miny, tr_miny, vy2)
        b.max_to(tr_maxy, vy0, vy1)
        b.max_to(tr_maxy, tr_maxy, vy2)
        with b.if_(
            (tr_maxx < state.clip_x0)
            .or_(tr_minx > state.clip_x1)
            .or_(tr_maxy < state.clip_y0)
            .or_(tr_miny > state.clip_y1)
        ):
            b.stop_this_script()

        b.set_vars(
            [
                (tr_a, sqrt((vx2 - vx1) * (vx2 - vx1) + (vy2 - vy1) * (vy2 - vy1))),
                (tr_b, sqrt((vx0 - vx2) * (vx0 - vx2) + (vy0 - vy2) * (vy0 - vy2))),
                (tr_c, sqrt((vx1 - vx0) * (vx1 - vx0) + (vy1 - vy0) * (vy1 - vy0))),
                (tr_area2, abs_((vx1 - vx0) * (vy2 - vy0) - (vx2 - vx0) * (vy1 - vy0))),
            ]
        )
        b.set_var(tr_p, tr_a + tr_b + tr_c)
        b.set_var(tr_r, 0)
        with b.if_(tr_p >= 0.001):
            b.set_var(tr_r, tr_area2 / tr_p)

        with b.if_((tr_p < 0.001).or_(tr_r < 0.5)):
            b.call(set_color_proc, color)
            b.call(pen_safe_proc, 1)
            b.set_var(pr_r, pr_ps * 0.5)
            b.call(clip.clip_line_raw, vx0, vy0, vx1, vy1, pr_r)
            b.call(clip.clip_line_raw, vx1, vy1, vx2, vy2, pr_r)
            b.call(clip.clip_line_raw, vx2, vy2, vx0, vy0, pr_r)
            b.stop_this_script()

        # Translucent mode: non-overlapping 2px chords so alpha never double-blends
        with b.if_(pr_tr > 0):
            b.set_vars([(tx0, vx0), (ty0, vy0), (tx1, vx1), (ty1, vy1), (tx2, vx2), (ty2, vy2)])
            with b.if_(ty0 > ty1):
                _swap_tri_v(tx0, ty0, tx1, ty1)
            with b.if_(ty1 > ty2):
                _swap_tri_v(tx1, ty1, tx2, ty2)
            with b.if_(ty0 > ty1):
                _swap_tri_v(tx0, ty0, tx1, ty1)
            with b.if_(ty2 - ty0 < 2):
                b.stop_this_script()
            b.set_var(tr_inv02, (tx2 - tx0) / (ty2 - ty0))
            b.set_var(tr_dy10, ty1 - ty0)
            with b.if_else(tr_dy10 > 0.001) as (has_10, no_10):
                with has_10:
                    b.set_var(tr_inv01, (tx1 - tx0) / tr_dy10)
                with no_10:
                    b.set_var(tr_inv01, 0)
            b.set_var(tr_dy21, ty2 - ty1)
            with b.if_else(tr_dy21 > 0.001) as (has_21, no_21):
                with has_21:
                    b.set_var(tr_inv12, (tx2 - tx1) / tr_dy21)
                with no_21:
                    b.set_var(tr_inv12, 0)
            b.call(set_color_proc, color)
            b.pen_size(2)
            b.set_var(pr_r, 1)
            b.max_to(tr_cy, state.clip_y0 + 1, ty0 + 1)
            b.min_to(tr_cy_end, state.clip_y1 - 1, ty2 - 1)
            with b.repeat_until(tr_cy > tr_cy_end):
                b.set_var(tr_xa, tx0 + (tr_cy - ty0) * tr_inv02)
                with b.if_else((tr_cy < ty1).and_(tr_dy10 > 0.001)) as (top_half, bot_half):
                    with top_half:
                        b.set_var(tr_xb, tx0 + (tr_cy - ty0) * tr_inv01)
                    with bot_half:
                        with b.if_else(tr_dy21 > 0.001) as (has_bot, flat_bot):
                            with has_bot:
                                b.set_var(tr_xb, tx1 + (tr_cy - ty1) * tr_inv12)
                            with flat_bot:
                                b.set_var(tr_xb, tx1)
                b.min_to(tr_lx, tr_xa, tr_xb)
                b.max_to(tr_rx, tr_xa, tr_xb)
                b.max_to(tr_lx, state.clip_x0 + 1, tr_lx + 1)
                b.min_to(tr_rx, state.clip_x1 - 1, tr_rx - 1)
                with b.if_(tr_lx <= tr_rx):
                    b.goto(tr_lx - HALF_W, HALF_H - tr_cy)
                    b.pen_down()
                    b.goto(tr_rx - HALF_W, HALF_H - tr_cy)
                    b.pen_up()
                b.change_var(tr_cy, 2)
            b.stop_this_script()

        # Opaque vector fill: incenter concentric shrinking triangles + final incircle dot
        b.set_vars(
            [
                (tr_ix, (tr_a * vx0 + tr_b * vx1 + tr_c * vx2) / tr_p),
                (tr_iy, (tr_a * vy0 + tr_b * vy1 + tr_c * vy2) / tr_p),
            ]
        )
        b.set_var(tr_dmax, sqrt((vx0 - tr_ix) * (vx0 - tr_ix) + (vy0 - tr_iy) * (vy0 - tr_iy)))
        b.set_var(tr_tmp, sqrt((vx1 - tr_ix) * (vx1 - tr_ix) + (vy1 - tr_iy) * (vy1 - tr_iy)))
        b.max_to(tr_dmax, tr_dmax, tr_tmp)
        b.set_var(tr_tmp, sqrt((vx2 - tr_ix) * (vx2 - tr_ix) + (vy2 - tr_iy) * (vy2 - tr_iy)))
        b.max_to(tr_dmax, tr_dmax, tr_tmp)
        with b.if_(tr_dmax < 0.001):
            b.stop_this_script()

        b.set_var(tr_unclip, 0)
        with b.if_(
            (tr_minx >= state.clip_x0 + 0.55)
            .and_(tr_maxx <= state.clip_x1 - 0.55)
            .and_(tr_miny >= state.clip_y0 + 0.55)
            .and_(tr_maxy <= state.clip_y1 - 0.55)
        ):
            b.set_var(tr_unclip, 1)

        b.call(set_color_proc, color)
        b.set_var(tr_u, 0)
        with b.repeat_until(tr_u >= 1):
            b.set_var(tr_t, 1 - tr_u)
            b.set_var(tr_w, 2 * tr_u * tr_r)
            with b.if_(tr_w < 1):
                b.set_var(tr_w, 1)
            b.call(pen_safe_proc, tr_w)
            b.set_vars(
                [
                    (tr_px0, tr_ix + tr_t * (vx0 - tr_ix)),
                    (tr_py0, tr_iy + tr_t * (vy0 - tr_iy)),
                    (tr_px1, tr_ix + tr_t * (vx1 - tr_ix)),
                    (tr_py1, tr_iy + tr_t * (vy1 - tr_iy)),
                    (tr_px2, tr_ix + tr_t * (vx2 - tr_ix)),
                    (tr_py2, tr_iy + tr_t * (vy2 - tr_iy)),
                ]
            )
            with b.if_else(tr_unclip.eq(1)) as (tu_y, tu_n):
                with tu_y:
                    b.goto(tr_px0 - HALF_W, HALF_H - tr_py0)
                    b.pen_down()
                    b.goto(tr_px1 - HALF_W, HALF_H - tr_py1)
                    b.goto(tr_px2 - HALF_W, HALF_H - tr_py2)
                    b.goto(tr_px0 - HALF_W, HALF_H - tr_py0)
                    b.pen_up()
                with tu_n:
                    b.set_var(pr_r, pr_ps * 0.5)
                    b.call(clip.clip_line_raw, tr_px0, tr_py0, tr_px1, tr_py1, pr_r)
                    b.call(clip.clip_line_raw, tr_px1, tr_py1, tr_px2, tr_py2, pr_r)
                    b.call(clip.clip_line_raw, tr_px2, tr_py2, tr_px0, tr_py0, pr_r)
            b.set_vars(
                [
                    (tr_du, 0.65 * tr_w / tr_dmax),
                    (tr_tmp, 0.7 / tr_dmax),
                ]
            )
            with b.if_(tr_du < tr_tmp):
                b.set_var(tr_du, tr_tmp)
            b.change_var(tr_u, tr_du)

        with b.if_else(
            (tr_unclip.eq(1)).or_(
                (tr_ix - tr_r >= state.clip_x0)
                .and_(tr_ix + tr_r <= state.clip_x1)
                .and_(tr_iy - tr_r >= state.clip_y0)
                .and_(tr_iy + tr_r <= state.clip_y1)
            )
        ) as (ic_fast, ic_clip):
            with ic_fast:
                b.call(pen_safe_proc, 2 * tr_r)
                b.goto(tr_ix - HALF_W, HALF_H - tr_iy)
                b.pen_down()
                b.pen_up()
            with ic_clip:
                b.call(fill_circle, tr_ix, tr_iy, tr_r, color)

    with b.def_proc(
        "gfx_fill_rrect",
        ["x", "y", "w", "h", "r", "color"],
        warp=True,
        comment="Clip-safe rounded rect: symmetric pill strokes unclipped, exact inset scanlines when clipped.",
    ) as (fill_rrect, args):
        x, y, w, h, r, color = args
        with b.if_(
            (state.clip_empty.eq(1))
            .or_(w <= 0)
            .or_(h <= 0)
            .or_(x + w <= state.clip_x0)
            .or_(x >= state.clip_x1)
            .or_(y + h <= state.clip_y0)
            .or_(y >= state.clip_y1)
        ):
            b.stop_this_script()

        b.set_var(pr_rr, r)
        b.min_to(pr_rr, pr_rr, w * 0.5)
        b.min_to(pr_rr, pr_rr, h * 0.5)
        with b.if_(pr_tr > 0):
            with b.if_(pr_tr >= 99.5):
                b.stop_this_script()
            b.call(set_color_proc, color)
            with b.if_(
                (h <= pr_rr * 2 + 0.5)
                .and_(x >= state.clip_x0)
                .and_(x + w <= state.clip_x1)
                .and_(y >= state.clip_y0)
                .and_(y + h <= state.clip_y1)
            ):
                b.call(pen_safe_proc, h)
                b.set_var(pr_r, pr_ps * 0.5)
                b.set_vars([(ix0, x + pr_r), (ix1, x + w - pr_r), (iy0, HALF_H - (y + h * 0.5))])
                with b.if_(ix0 > ix1):
                    b.set_var(ix0, x + w * 0.5)
                    b.set_var(ix1, ix0)
                b.goto(ix0 - HALF_W, iy0)
                b.pen_down()
                b.goto(ix1 - HALF_W, iy0)
                b.pen_up()
                b.stop_this_script()
            with b.if_(
                (w <= pr_rr * 2 + 0.5)
                .and_(x >= state.clip_x0)
                .and_(x + w <= state.clip_x1)
                .and_(y >= state.clip_y0)
                .and_(y + h <= state.clip_y1)
            ):
                b.call(pen_safe_proc, w)
                b.set_var(pr_r, pr_ps * 0.5)
                b.set_vars([(ix0, x + w * 0.5 - HALF_W), (iy0, y + pr_r), (iy1, y + h - pr_r)])
                with b.if_(iy0 > iy1):
                    b.set_var(iy0, y + h * 0.5)
                    b.set_var(iy1, iy0)
                b.goto(ix0, HALF_H - iy0)
                b.pen_down()
                b.goto(ix0, HALF_H - iy1)
                b.pen_up()
                b.stop_this_script()
            b.pen_size(2)
            b.set_var(pr_r, 1)
            b.set_var(c_n, floor(h / 2))
            with b.if_(c_n < 1):
                b.stop_this_script()
            b.set_var(c_y, y + 1 + (h - c_n * 2) * 0.5)
            b.set_vars(
                [
                    (pr_alx, state.clip_x0 + 1),
                    (pr_aty, state.clip_y0 + 1),
                    (pr_arx, state.clip_x1 - 1),
                    (pr_aby, state.clip_y1 - 1),
                ]
            )
            b.set_var(pr_dy_max, pr_rr - 1)
            with b.if_(pr_dy_max < 0):
                b.set_var(pr_dy_max, 0)
            b.set_var(c_rad, pr_dy_max * pr_dy_max)
            with b.repeat(c_n):
                with b.if_((c_y >= pr_aty).and_(c_y <= pr_aby)):
                    b.set_var(pr_in, 1)
                    with b.if_(c_y < y + pr_rr):
                        b.set_var(c_dy, y + pr_rr - c_y)
                        b.set_var(c_hw, c_rad - c_dy * c_dy)
                        with b.if_(c_hw < 0):
                            b.set_var(c_hw, 0)
                        b.set_var(pr_in, pr_rr - sqrt(c_hw))
                    with b.if_(c_y > y + h - pr_rr):
                        b.set_var(c_dy, c_y - (y + h - pr_rr))
                        b.set_var(c_hw, c_rad - c_dy * c_dy)
                        with b.if_(c_hw < 0):
                            b.set_var(c_hw, 0)
                        b.set_var(pr_in, pr_rr - sqrt(c_hw))
                    b.max_to(c_lx, pr_alx, x + pr_in)
                    b.min_to(c_rx, pr_arx, x + w - pr_in)
                    with b.if_(c_lx <= c_rx):
                        b.goto(c_lx - HALF_W, HALF_H - c_y)
                        b.pen_down()
                        b.goto(c_rx - HALF_W, HALF_H - c_y)
                        b.pen_up()
                b.change_var(c_y, 2)
            b.stop_this_script()
        with b.if_(pr_rr <= 0.5):
            b.call(fill_rect, x, y, w, h, color)
            b.stop_this_script()

        with b.if_(
            (x >= state.clip_x0)
            .and_(x + w <= state.clip_x1)
            .and_(y >= state.clip_y0)
            .and_(y + h <= state.clip_y1)
        ):
            b.call(set_color_proc, color)
            b.call(pen_safe_proc, pr_rr * 2)
            b.set_var(pr_r, pr_ps * 0.5)
            with b.if_else(h <= pr_ps + 0.01) as (h_cap, h_tall):
                with h_cap:
                    b.set_vars([(ix0, x + pr_r), (ix1, x + w - pr_r), (iy0, HALF_H - (y + h * 0.5))])
                    with b.if_(ix0 > ix1):
                        b.set_var(ix0, x + w * 0.5)
                        b.set_var(ix1, ix0)
                    b.goto(ix0 - HALF_W, iy0)
                    b.pen_down()
                    b.goto(ix1 - HALF_W, iy0)
                    b.pen_up()
                with h_tall:
                    with b.if_else(w <= pr_ps + 0.01) as (v_cap, gen_rr):
                        with v_cap:
                            b.set_vars([(ix0, x + w * 0.5 - HALF_W), (iy0, y + pr_r), (iy1, y + h - pr_r)])
                            with b.if_(iy0 > iy1):
                                b.set_var(iy0, y + h * 0.5)
                                b.set_var(iy1, iy0)
                            b.goto(ix0, HALF_H - iy0)
                            b.pen_down()
                            b.goto(ix0, HALF_H - iy1)
                            b.pen_up()
                        with gen_rr:
                            b.set_vars([(ix0, x + pr_r - HALF_W), (ix1, x + w - pr_r - HALF_W)])
                            b.goto(ix0, HALF_H - (y + pr_r))
                            b.pen_down()
                            b.goto(ix1, HALF_H - (y + pr_r))
                            b.pen_up()
                            b.goto(ix0, HALF_H - (y + h - pr_r))
                            b.pen_down()
                            b.goto(ix1, HALF_H - (y + h - pr_r))
                            b.pen_up()
                            b.set_var(pr_mh, h - pr_ps)
                            with b.if_else(pr_mh >= 1) as (mh_rect, mh_thin):
                                with mh_rect:
                                    b.call(fill_rect, x, y + pr_r, w, pr_mh, color)
                                with mh_thin:
                                    with b.if_(pr_mh > 0):
                                        b.call(pen_safe_proc, 1)
                                        b.set_var(pr_r, pr_ps * 0.5)
                                        b.set_var(iy0, HALF_H - (y + h * 0.5))
                                        b.goto(x + pr_r - HALF_W, iy0)
                                        b.pen_down()
                                        b.goto(x + w - pr_r - HALF_W, iy0)
                                        b.pen_up()
            b.stop_this_script()

        b.set_var(pr_mh, h - pr_rr * 2)
        with b.if_(pr_mh >= 1):
            b.call(fill_rect, x, y + pr_rr, w, pr_mh, color)

        b.call(set_color_proc, color)
        b.call(pen_safe_proc, 1)
        b.set_var(pr_r, pr_ps * 0.5)
        b.set_vars(
            [
                (pr_alx, state.clip_x0 + pr_r),
                (pr_aty, state.clip_y0 + pr_r),
                (pr_arx, state.clip_x1 - pr_r),
                (pr_aby, state.clip_y1 - pr_r),
            ]
        )

        with b.if_((pr_mh > 0).and_(pr_mh < 1)):
            b.set_var(pr_ty, y + h * 0.5)
            with b.if_((pr_ty >= pr_aty).and_(pr_ty <= pr_aby)):
                b.max_to(c_lx, pr_alx, x + pr_r)
                b.min_to(c_rx, pr_arx, x + w - pr_r)
                with b.if_(c_lx <= c_rx):
                    b.goto(c_lx - HALF_W, HALF_H - pr_ty)
                    b.pen_down()
                    b.goto(c_rx - HALF_W, HALF_H - pr_ty)
                    b.pen_up()

        b.set_var(pr_dy_max, pr_rr - pr_r)
        with b.if_(pr_dy_max < 0):
            b.set_var(pr_dy_max, 0)
        b.set_vars([(c_rad, pr_dy_max * pr_dy_max), (c_dy, 0)])

        with b.repeat_until(c_dy > pr_dy_max):
            b.set_var(c_hw, c_rad - c_dy * c_dy)
            with b.if_(c_hw < 0):
                b.set_var(c_hw, 0)
            b.set_var(pr_in, pr_rr - sqrt(c_hw))
            b.max_to(c_lx, pr_alx, x + pr_in)
            b.min_to(c_rx, pr_arx, x + w - pr_in)
            with b.if_(c_lx <= c_rx):
                b.set_vars([(pr_ty, y + pr_rr - c_dy), (pr_by, y + h - pr_rr + c_dy)])
                with b.if_((pr_ty >= pr_aty).and_(pr_ty <= pr_aby)):
                    b.goto(c_lx - HALF_W, HALF_H - pr_ty)
                    b.pen_down()
                    b.goto(c_rx - HALF_W, HALF_H - pr_ty)
                    b.pen_up()
                with b.if_((pr_by > pr_ty + 0.01).and_(pr_by >= pr_aty).and_(pr_by <= pr_aby)):
                    b.goto(c_lx - HALF_W, HALF_H - pr_by)
                    b.pen_down()
                    b.goto(c_rx - HALF_W, HALF_H - pr_by)
                    b.pen_up()
            with b.if_else(c_dy < pr_dy_max) as (more_dy, done_dy):
                with more_dy:
                    b.change_var(c_dy, 0.5)
                    with b.if_(c_dy > pr_dy_max):
                        b.set_var(c_dy, pr_dy_max)
                with done_dy:
                    b.set_var(c_dy, pr_dy_max + 1)

        with b.if_((pr_aty >= y + pr_r).and_(pr_aty <= y + pr_rr)):
            b.set_var(c_dy, (y + pr_rr) - pr_aty)
            b.set_var(c_hw, c_rad - c_dy * c_dy)
            with b.if_(c_hw < 0):
                b.set_var(c_hw, 0)
            b.set_var(pr_in, pr_rr - sqrt(c_hw))
            b.max_to(c_lx, pr_alx, x + pr_in)
            b.min_to(c_rx, pr_arx, x + w - pr_in)
            with b.if_(c_lx <= c_rx):
                b.goto(c_lx - HALF_W, HALF_H - pr_aty)
                b.pen_down()
                b.goto(c_rx - HALF_W, HALF_H - pr_aty)
                b.pen_up()

        with b.if_((pr_aby >= y + h - pr_rr).and_(pr_aby <= y + h - pr_r).and_(pr_aby > pr_aty + 0.01)):
            b.set_var(c_dy, pr_aby - (y + h - pr_rr))
            b.set_var(c_hw, c_rad - c_dy * c_dy)
            with b.if_(c_hw < 0):
                b.set_var(c_hw, 0)
            b.set_var(pr_in, pr_rr - sqrt(c_hw))
            b.max_to(c_lx, pr_alx, x + pr_in)
            b.min_to(c_rx, pr_arx, x + w - pr_in)
            with b.if_(c_lx <= c_rx):
                b.goto(c_lx - HALF_W, HALF_H - pr_aby)
                b.pen_down()
                b.goto(c_rx - HALF_W, HALF_H - pr_aby)
                b.pen_up()

    with b.def_proc(
        "gfx_rrect_arc",
        ["cx", "cy", "sr", "a0", "unclipped", "half_t"],
        warp=True,
    ) as (rrect_arc, args):
        cx, cy, sr, a0, unclipped, half_t = args
        with b.if_(sr <= 0):
            b.stop_this_script()
        b.set_var(c_a, a0)
        with b.if_else(unclipped.eq(1)) as (arc_u, arc_c):
            with arc_u:
                with b.repeat(6):
                    b.change_var(c_a, 15)
                    b.goto(cx + sr * cos(c_a) - HALF_W, HALF_H - (cy + sr * sin(c_a)))
            with arc_c:
                b.set_vars([(c_px0, cx + sr * cos(c_a)), (c_py0, cy + sr * sin(c_a))])
                with b.repeat(6):
                    b.change_var(c_a, 15)
                    b.set_vars([(c_px1, cx + sr * cos(c_a)), (c_py1, cy + sr * sin(c_a))])
                    b.call(clip.clip_line_raw, c_px0, c_py0, c_px1, c_py1, half_t)
                    b.set_vars([(c_px0, c_px1), (c_py0, c_py1)])

    with b.def_proc(
        "gfx_stroke_rrect",
        ["x", "y", "w", "h", "r", "thickness", "color"],
        warp=True,
        comment="Clip-safe rounded rect outline using 4 straight edges + 4x 6-seg arcs.",
    ) as (stroke_rrect, args):
        x, y, w, h, r, thickness, color = args
        with b.if_(
            (state.clip_empty.eq(1))
            .or_(w <= 0)
            .or_(h <= 0)
            .or_(thickness <= 0)
            .or_(x + w <= state.clip_x0)
            .or_(x >= state.clip_x1)
            .or_(y + h <= state.clip_y0)
            .or_(y >= state.clip_y1)
        ):
            b.stop_this_script()

        b.set_var(pr_rr, r)
        b.min_to(pr_rr, pr_rr, w * 0.5)
        b.min_to(pr_rr, pr_rr, h * 0.5)
        with b.if_(pr_tr >= 99.5):
            b.stop_this_script()
        with b.if_(pr_rr <= 0.5):
            b.call(stroke_rect, x, y, w, h, thickness, color)
            b.stop_this_script()

        b.call(set_color_proc, color)
        b.call(pen_safe_proc, thickness)
        with b.if_((pr_ps * 2 >= w).or_(pr_ps * 2 >= h)):
            b.call(fill_rrect, x, y, w, h, pr_rr, color)
            b.stop_this_script()

        b.set_var(pr_ht, pr_ps * 0.5)
        b.set_vars(
            [
                (pr_sx0, x + pr_ht),
                (pr_sy0, y + pr_ht),
                (pr_sx1, x + w - pr_ht),
                (pr_sy1, y + h - pr_ht),
                (pr_sr, pr_rr - pr_ht),
            ]
        )
        with b.if_(pr_sr < 0):
            b.set_var(pr_sr, 0)

        with b.if_else(
            (x >= state.clip_x0)
            .and_(x + w <= state.clip_x1)
            .and_(y >= state.clip_y0)
            .and_(y + h <= state.clip_y1)
        ) as (su, sc):
            with su:
                b.goto(pr_sx0 + pr_sr - HALF_W, HALF_H - pr_sy0)
                b.pen_down()
                b.goto(pr_sx1 - pr_sr - HALF_W, HALF_H - pr_sy0)
                b.call(rrect_arc, pr_sx1 - pr_sr, pr_sy0 + pr_sr, pr_sr, -90, 1, pr_ht)
                b.goto(pr_sx1 - HALF_W, HALF_H - (pr_sy1 - pr_sr))
                b.call(rrect_arc, pr_sx1 - pr_sr, pr_sy1 - pr_sr, pr_sr, 0, 1, pr_ht)
                b.goto(pr_sx0 + pr_sr - HALF_W, HALF_H - pr_sy1)
                b.call(rrect_arc, pr_sx0 + pr_sr, pr_sy1 - pr_sr, pr_sr, 90, 1, pr_ht)
                b.goto(pr_sx0 - HALF_W, HALF_H - (pr_sy0 + pr_sr))
                b.call(rrect_arc, pr_sx0 + pr_sr, pr_sy0 + pr_sr, pr_sr, 180, 1, pr_ht)
                b.pen_up()
            with sc:
                b.call(clip.clip_line_raw, pr_sx0 + pr_sr, pr_sy0, pr_sx1 - pr_sr, pr_sy0, pr_ht)
                b.call(rrect_arc, pr_sx1 - pr_sr, pr_sy0 + pr_sr, pr_sr, -90, 0, pr_ht)
                b.call(clip.clip_line_raw, pr_sx1, pr_sy0 + pr_sr, pr_sx1, pr_sy1 - pr_sr, pr_ht)
                b.call(rrect_arc, pr_sx1 - pr_sr, pr_sy1 - pr_sr, pr_sr, 0, 0, pr_ht)
                b.call(clip.clip_line_raw, pr_sx1 - pr_sr, pr_sy1, pr_sx0 + pr_sr, pr_sy1, pr_ht)
                b.call(rrect_arc, pr_sx0 + pr_sr, pr_sy1 - pr_sr, pr_sr, 90, 0, pr_ht)
                b.call(clip.clip_line_raw, pr_sx0, pr_sy1 - pr_sr, pr_sx0, pr_sy0 + pr_sr, pr_ht)
                b.call(rrect_arc, pr_sx0 + pr_sr, pr_sy0 + pr_sr, pr_sr, 180, 0, pr_ht)

    return PrimProcs(
        clear=clear_proc,
        fill_rect=fill_rect,
        stroke_rect=stroke_rect,
        line=line_proc,
        fill_circle=fill_circle,
        stroke_circle=stroke_circle,
        fill_tri=fill_tri,
        fill_rrect=fill_rrect,
        stroke_rrect=stroke_rrect,
        pen_safe=pen_safe_proc,
        pr_ps=pr_ps,
        set_alpha=set_alpha_proc,
        set_color=set_color_proc,
        pr_tr=pr_tr,
    )

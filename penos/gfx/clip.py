"""Clip-rect stack and Liang-Barsky pen-cap-safe line clipper."""
from __future__ import annotations

from dataclasses import dataclass

from sb3gen import BlockBuilder, ListRef, ProcHandle, Sprite, VarRef

from ..config import HALF_H, HALF_W, SCREEN_H, SCREEN_W
from ..state import OSState


@dataclass
class ClipProcs:
    clip_reset: ProcHandle
    clip_set: ProcHandle
    clip_push: ProcHandle
    clip_pop: ProcHandle
    clip_line_raw: ProcHandle
    stk_x0: ListRef
    stk_y0: ListRef
    stk_x1: ListRef
    stk_y1: ListRef
    in_dmg: VarRef
    dmg_x0: VarRef
    dmg_y0: VarRef
    dmg_x1: VarRef
    dmg_y1: VarRef


def build_clip_procs(sp: Sprite, b: BlockBuilder, state: OSState) -> ClipProcs:
    b.set_column("clip", header_note="CLIP STACK & LIANG-BARSKY LINE CLIPPER")

    stk_x0 = sp.add_list("CLIP_STK_X0")
    stk_y0 = sp.add_list("CLIP_STK_Y0")
    stk_x1 = sp.add_list("CLIP_STK_X1")
    stk_y1 = sp.add_list("CLIP_STK_Y1")

    # Scratch variables for Liang-Barsky & intersection
    lb_cx0 = sp.add_var("lb_cx0", 0)
    lb_cy0 = sp.add_var("lb_cy0", 0)
    lb_cx1 = sp.add_var("lb_cx1", 0)
    lb_cy1 = sp.add_var("lb_cy1", 0)
    lb_dx = sp.add_var("lb_dx", 0)
    lb_dy = sp.add_var("lb_dy", 0)
    lb_t0 = sp.add_var("lb_t0", 0)
    lb_t1 = sp.add_var("lb_t1", 1)
    lb_ok = sp.add_var("lb_ok", 1)
    lb_p = sp.add_var("lb_p", 0)
    lb_q = sp.add_var("lb_q", 0)
    lb_t = sp.add_var("lb_t", 0)
    lb_nx0 = sp.add_var("lb_nx0", 0)
    lb_ny0 = sp.add_var("lb_ny0", 0)
    lb_nx1 = sp.add_var("lb_nx1", 0)
    lb_ny1 = sp.add_var("lb_ny1", 0)
    cp_idx = sp.add_var("cp_idx", 0)
    in_dmg = sp.add_var("cl_in_dmg", 0)
    dmg_x0 = sp.add_var("cl_dmg_x0", 0)
    dmg_y0 = sp.add_var("cl_dmg_y0", 0)
    dmg_x1 = sp.add_var("cl_dmg_x1", SCREEN_W)
    dmg_y1 = sp.add_var("cl_dmg_y1", SCREEN_H)

    def _update_clip_empty() -> None:
        with b.if_else((state.clip_x0 < state.clip_x1).and_(state.clip_y0 < state.clip_y1)) as (
            non_empty,
            empty,
        ):
            with non_empty:
                b.set_var(state.clip_empty, 0)
            with empty:
                b.set_var(state.clip_empty, 1)

    with b.def_proc("gfx_clip_reset", [], warp=True) as (clip_reset, _):
        b.delete_all(stk_x0)
        b.delete_all(stk_y0)
        b.delete_all(stk_x1)
        b.delete_all(stk_y1)
        b.set_vars(
            [
                (state.clip_x0, 0),
                (state.clip_y0, 0),
                (state.clip_x1, SCREEN_W),
                (state.clip_y1, SCREEN_H),
                (state.clip_empty, 0),
            ]
        )

    with b.def_proc("gfx_clip_set", ["x", "y", "w", "h"], warp=True) as (clip_set, args):
        x, y, w, h = args
        b.max_to(state.clip_x0, 0, x)
        b.max_to(state.clip_y0, 0, y)
        b.min_to(state.clip_x1, SCREEN_W, x + w)
        b.min_to(state.clip_y1, SCREEN_H, y + h)
        _update_clip_empty()

    with b.def_proc("gfx_clip_push", ["x", "y", "w", "h"], warp=True) as (clip_push, args):
        x, y, w, h = args
        b.add_to_list(stk_x0, state.clip_x0)
        b.add_to_list(stk_y0, state.clip_y0)
        b.add_to_list(stk_x1, state.clip_x1)
        b.add_to_list(stk_y1, state.clip_y1)
        b.max_to(state.clip_x0, state.clip_x0, x)
        b.max_to(state.clip_y0, state.clip_y0, y)
        b.min_to(state.clip_x1, state.clip_x1, x + w)
        b.min_to(state.clip_y1, state.clip_y1, y + h)
        _update_clip_empty()

    with b.def_proc("gfx_clip_pop", [], warp=True) as (clip_pop, _):
        with b.if_else(stk_x0.length() > 0) as (has_items, empty_stk):
            with has_items:
                b.set_var(cp_idx, stk_x0.length())
                b.set_vars(
                    [
                        (state.clip_x0, stk_x0[cp_idx]),
                        (state.clip_y0, stk_y0[cp_idx]),
                        (state.clip_x1, stk_x1[cp_idx]),
                        (state.clip_y1, stk_y1[cp_idx]),
                    ]
                )
                b.delete_item(stk_x0, cp_idx)
                b.delete_item(stk_y0, cp_idx)
                b.delete_item(stk_x1, cp_idx)
                b.delete_item(stk_y1, cp_idx)
                _update_clip_empty()
            with empty_stk:
                b.call(clip_reset)

    with b.def_proc(
        "gfx_clip_line_raw",
        ["x0", "y0", "x1", "y1", "r"],
        warp=True,
        comment="Liang-Barsky line clip against [clip + r, clip - r] so round pen caps never bleed.",
    ) as (clip_line_raw, args):
        x0, y0, x1, y1, r = args
        with b.if_(state.clip_empty.eq(1)):
            b.stop_this_script()

        b.set_vars(
            [
                (lb_cx0, state.clip_x0 + r),
                (lb_cy0, state.clip_y0 + r),
                (lb_cx1, state.clip_x1 - r),
                (lb_cy1, state.clip_y1 - r),
            ]
        )
        with b.if_(in_dmg.eq(1)):
            with b.if_(state.clip_x0.eq(dmg_x0)):
                b.max_to(lb_cx0, 0, state.clip_x0 - 0.5)
            with b.if_(state.clip_y0.eq(dmg_y0)):
                b.max_to(lb_cy0, 0, state.clip_y0 - 0.5)
            with b.if_(state.clip_x1.eq(dmg_x1)):
                b.min_to(lb_cx1, SCREEN_W, state.clip_x1 + 0.5)
            with b.if_(state.clip_y1.eq(dmg_y1)):
                b.min_to(lb_cy1, SCREEN_H, state.clip_y1 + 0.5)
        with b.if_((lb_cx0 > lb_cx1).or_(lb_cy0 > lb_cy1)):
            b.stop_this_script()

        b.set_vars([(lb_dx, x1 - x0), (lb_dy, y1 - y0)])
        with b.if_((lb_dx.eq(0)).and_(lb_dy.eq(0))):
            with b.if_(
                (x0 >= lb_cx0)
                .and_(x0 <= lb_cx1)
                .and_(y0 >= lb_cy0)
                .and_(y0 <= lb_cy1)
            ):
                b.goto(x0 - HALF_W, HALF_H - y0)
                b.pen_down()
                b.pen_up()
            b.stop_this_script()

        b.set_vars([(lb_t0, 0), (lb_t1, 1), (lb_ok, 1)])

        def _clip_edge(p_expr, q_expr) -> None:
            with b.if_(lb_ok.eq(1)):
                b.set_vars([(lb_p, p_expr), (lb_q, q_expr)])
                with b.if_else(lb_p.eq(0)) as (p_zero, p_nz):
                    with p_zero:
                        with b.if_(lb_q < 0):
                            b.set_var(lb_ok, 0)
                    with p_nz:
                        b.set_var(lb_t, lb_q / lb_p)
                        with b.if_else(lb_p < 0) as (p_neg, p_pos):
                            with p_neg:
                                with b.if_else(lb_t > lb_t1) as (gt1, le1):
                                    with gt1:
                                        b.set_var(lb_ok, 0)
                                    with le1:
                                        with b.if_(lb_t > lb_t0):
                                            b.set_var(lb_t0, lb_t)
                            with p_pos:
                                with b.if_else(lb_t < lb_t0) as (lt0, ge0):
                                    with lt0:
                                        b.set_var(lb_ok, 0)
                                    with ge0:
                                        with b.if_(lb_t < lb_t1):
                                            b.set_var(lb_t1, lb_t)

        _clip_edge(-lb_dx, x0 - lb_cx0)
        _clip_edge(lb_dx, lb_cx1 - x0)
        _clip_edge(-lb_dy, y0 - lb_cy0)
        _clip_edge(lb_dy, lb_cy1 - y0)

        with b.if_((lb_ok.eq(1)).and_(lb_t0 <= lb_t1)):
            b.set_vars(
                [
                    (lb_nx0, x0 + lb_t0 * lb_dx),
                    (lb_ny0, y0 + lb_t0 * lb_dy),
                    (lb_nx1, x0 + lb_t1 * lb_dx),
                    (lb_ny1, y0 + lb_t1 * lb_dy),
                ]
            )
            b.goto(lb_nx0 - HALF_W, HALF_H - lb_ny0)
            b.pen_down()
            b.goto(lb_nx1 - HALF_W, HALF_H - lb_ny1)
            b.pen_up()

    return ClipProcs(
        clip_reset=clip_reset,
        clip_set=clip_set,
        clip_push=clip_push,
        clip_pop=clip_pop,
        clip_line_raw=clip_line_raw,
        stk_x0=stk_x0,
        stk_y0=stk_y0,
        stk_x1=stk_x1,
        stk_y1=stk_y1,
        in_dmg=in_dmg,
        dmg_x0=dmg_x0,
        dmg_y0=dmg_y0,
        dmg_x1=dmg_x1,
        dmg_y1=dmg_y1,
    )

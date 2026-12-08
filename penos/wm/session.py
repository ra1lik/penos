"""Session Manager & Window Environments (tilewm + desktop) with 240 FPS damage replay."""
from __future__ import annotations

from sb3gen import BlockBuilder, Project, Sprite, contains, floor, join, letter_of, round_, str_length, timer

from ..config import (
    COL_WM_PREFIX_BG,
    COL_WM_PREFIX_FG,
    DESK_BAR_H,
    DESK_BORDER,
    DESK_BOTTOM_PAD,
    DESK_DMG_PAD,
    DESK_DOCK_H,
    DESK_DOCK_MB,
    DESK_DOCK_R,
    DESK_DOCK_W,
    DESK_DOCK_X,
    DESK_EDGE_HIT,
    DESK_HDR_H,
    DESK_MIN_H,
    DESK_MIN_W,
    DESK_RESIZE_HIT,
    DESK_SHADOW_DX,
    DESK_SHADOW_DY,
    DESK_WIN_R,
    DIRTY_FULL,
    DIRTY_PARTIAL,
    ICON_CUBE,
    ICON_EDIT,
    ICON_FILES,
    ICON_PAINT,
    ICON_PS,
    ICON_TERM,
    ICON_VECTOR,
    KB_CHAR,
    KB_LEFT,
    KB_RIGHT,
    M3_ERROR,
    M3_FOCUS_OUTLINE,
    M3_MUTED,
    M3_ON_ERROR,
    M3_ON_PRIMARY,
    M3_ON_PRIMARY_CONT,
    M3_ON_SURFACE,
    M3_ON_SURFACE_VAR,
    M3_OUTLINE,
    M3_OUTLINE_VAR,
    M3_PRIMARY,
    M3_PRIMARY_CONT,
    M3_PRIMARY_HOVER,
    M3_SECONDARY,
    M3_SECONDARY_CONT,
    M3_SURFACE,
    M3_SURFACE_DIM,
    M3_SURF_DEFAULT,
    M3_SURF_HIGH,
    M3_SURF_HIGHEST,
    M3_SURF_HOVER,
    M3_SURF_LOW,
    M3_TERTIARY,
    M3_TERTIARY_CONT,
    M3_WALL_SHAPE1,
    M3_WALL_SHAPE2,
    M3_WALL_SHAPE3,
    SCREEN_H,
    SCREEN_W,
    TILE_BAR_H,
    TILE_BORDER,
    TILE_GAP,
    VFS_OK,
    VFS_OP_LIST,
    VFS_OP_RESOLVE,
    VM_MAX_GUI_PROCS,
)
from ..shell.shell import _emit_vfs_call
from ..state import DisplayListWriter, OSState
from .motion import (
    ANIM_CLOSE_DUR,
    ANIM_DOCK_DUR,
    ANIM_DOCK_TOP,
    ANIM_EXP_CLOSE_DUR,
    ANIM_EXP_DUR,
    ANIM_EXP_Y_HIDE,
    ANIM_EXP_Y_SHOW,
    ANIM_LNCH_CLOSE_DUR,
    ANIM_LNCH_HOV_DUR,
    ANIM_LNCH_MIN_H,
    ANIM_LNCH_OFF_Y,
    ANIM_LNCH_OPEN_DUR,
    ANIM_MIN_DUR,
    ANIM_MORPH_DUR,
    ANIM_OPEN_DUR,
    ANIM_UNMIN_DUR,
)


def build_session_sprite(project: Project, state: OSState) -> Sprite:
    sp = project.add_sprite("Session", visible=False)
    b = BlockBuilder(sp, project)
    dl = DisplayListWriter(sp, b, state)
    b.set_column("wm_core", header_note="SESSION MANAGER, TILEWM & DESKTOP WM")

    wm_next_id = sp.add_var("wm_next_id", 1)
    wm_prefix = sp.add_var("wm_prefix", 0)
    wm_full_dirty = sp.add_var("wm_full_dirty", 0)
    wm_bar_dirty = sp.add_var("wm_bar_dirty", 0)
    wm_fps_dirty = sp.add_var("wm_fps_dirty", 0)

    drag_active = sp.add_var("drag_active", 0)
    drag_start_snap = sp.add_var("drag_start_snap", 0)
    drag_off_x = sp.add_var("drag_off_x", 0)
    drag_off_y = sp.add_var("drag_off_y", 0)
    drag_old_x = sp.add_var("drag_old_x", 0)
    drag_old_y = sp.add_var("drag_old_y", 0)
    wm_ms_capture = sp.add_var("wm_ms_capture", "")

    resize_active = sp.add_var("resize_active", 0)
    resize_mode = sp.add_var("resize_mode", 0)
    resize_start_x = sp.add_var("resize_start_x", 0)
    resize_start_y = sp.add_var("resize_start_y", 0)
    resize_orig_w = sp.add_var("resize_orig_w", 0)
    resize_orig_h = sp.add_var("resize_orig_h", 0)
    resize_old_w = sp.add_var("resize_old_w", 0)
    resize_old_h = sp.add_var("resize_old_h", 0)
    wm_rmax_w = sp.add_var("wm_rmax_w", 0)
    wm_rmax_h = sp.add_var("wm_rmax_h", 0)

    wm_i = sp.add_var("wm_i", 0)
    wm_n = sp.add_var("wm_n", 0)
    wm_hit = sp.add_var("wm_hit", 0)
    wm_slot = sp.add_var("wm_slot", 0)
    wm_ev_t = sp.add_var("wm_ev_t", 0)
    wm_ev_v = sp.add_var("wm_ev_v", "")
    wm_nx = sp.add_var("wm_nx", 0)
    wm_ny = sp.add_var("wm_ny", 0)
    wm_nw = sp.add_var("wm_nw", 0)
    wm_nh = sp.add_var("wm_nh", 0)
    wm_bcol = sp.add_var("wm_bcol", M3_OUTLINE_VAR)
    wm_hcol = sp.add_var("wm_hcol", M3_SURF_DEFAULT)
    wm_pid = sp.add_var("wm_pid", 0)
    wm_pslot = sp.add_var("wm_pslot", 0)
    wm_any_full = sp.add_var("wm_any_full", 0)
    wm_any_dirty = sp.add_var("wm_any_dirty", 0)
    drag_top_dirty = sp.add_var("drag_top_dirty", 0)
    wm_top_app = sp.add_var("wm_top_app", "")

    wm_hover_id = sp.add_var("wm_hover_id", 0)
    wm_new_hover = sp.add_var("wm_new_hover", 0)
    wm_hover_dirty = sp.add_var("wm_hover_dirty", 0)
    wm_tw = sp.add_var("wm_tw", 76)
    wm_btn_c = sp.add_var("wm_btn_c", M3_SURF_HIGHEST)
    wm_tcol = sp.add_var("wm_tcol", M3_ON_SURFACE)
    wm_lbl = sp.add_var("wm_lbl", "")
    wm_k = sp.add_var("wm_k", 0)
    wm_len = sp.add_var("wm_len", 0)
    wm_ry = sp.add_var("wm_ry", 0)
    wm_foc_f = sp.add_var("wm_foc_f", 0)
    wm_icon_id = sp.add_var("wm_icon_id", ICON_PS)

    lnch_open = sp.add_var("lnch_open", 0)
    lnch_x = sp.add_var("lnch_x", DESK_DOCK_X)
    lnch_y = sp.add_var("lnch_y", 180)
    lnch_w = sp.add_var("lnch_w", 164)
    lnch_h = sp.add_var("lnch_h", 120)
    lnch_labels = sp.add_list("LNCH_LABELS")
    lnch_kinds = sp.add_list("LNCH_KINDS")
    lnch_targets = sp.add_list("LNCH_TARGETS")
    dock_ids = sp.add_list("DOCK_IDS")

    # M3 Expressive Motion state (real-time timer driven, 0 idle overhead)
    an_now = sp.add_var("an_now", 0)
    an_t = sp.add_var("an_t", 0)
    an_u = sp.add_var("an_u", 0)
    an_e = sp.add_var("an_e", 0)
    an_busy = sp.add_var("an_busy", 0)
    an_dock_dmg = sp.add_var("an_dock_dmg", 0)
    an_tmp = sp.add_var("an_tmp", 0)
    an_tx = sp.add_var("an_tx", 0)
    an_tw = sp.add_var("an_tw", 0)

    wa_kind = sp.add_var("wa_kind", 0)
    wa_snap = sp.add_var("wa_snap", 0)
    wa_win_id = sp.add_var("wa_win_id", 0)
    wa_t0 = sp.add_var("wa_t0", 0)
    wa_dur = sp.add_var("wa_dur", 0)
    wa_sx = sp.add_var("wa_sx", 0)
    wa_sy = sp.add_var("wa_sy", 0)
    wa_sw = sp.add_var("wa_sw", 0)
    wa_sh = sp.add_var("wa_sh", 0)
    wa_sr = sp.add_var("wa_sr", DESK_WIN_R)
    wa_tx = sp.add_var("wa_tx", 0)
    wa_ty = sp.add_var("wa_ty", 0)
    wa_tw = sp.add_var("wa_tw", 0)
    wa_th = sp.add_var("wa_th", 0)
    wa_er = sp.add_var("wa_er", DESK_WIN_R)
    wa_cx = sp.add_var("wa_cx", 0)
    wa_cy = sp.add_var("wa_cy", 0)
    wa_cw = sp.add_var("wa_cw", 0)
    wa_ch = sp.add_var("wa_ch", 0)
    wa_cr = sp.add_var("wa_cr", DESK_WIN_R)
    wa_px = sp.add_var("wa_px", 0)
    wa_py = sp.add_var("wa_py", 0)
    wa_pw = sp.add_var("wa_pw", 0)
    wa_ph = sp.add_var("wa_ph", 0)
    wa_vcx = sp.add_var("wa_vcx", 0)
    wa_vcy = sp.add_var("wa_vcy", 0)
    wa_vcw = sp.add_var("wa_vcw", 0)
    wa_vch = sp.add_var("wa_vch", 0)
    wa_cb = sp.add_var("wa_cb", 0)
    wa_cp = sp.add_var("wa_cp", 0)

    lnch_anim = sp.add_var("lnch_anim", 0)
    lnch_t0 = sp.add_var("lnch_t0", 0)
    lnch_sh = sp.add_var("lnch_sh", ANIM_LNCH_MIN_H)
    lnch_soff = sp.add_var("lnch_soff", ANIM_LNCH_OFF_Y)
    lnch_ch = sp.add_var("lnch_ch", 0)
    lnch_coff = sp.add_var("lnch_coff", 0)
    lnch_cy = sp.add_var("lnch_cy", 180)
    lnch_py = sp.add_var("lnch_py", 180)
    lnch_ph = sp.add_var("lnch_ph", 0)

    lh_active = sp.add_var("lh_active", 0)
    lh_vis = sp.add_var("lh_vis", 0)
    lh_t0 = sp.add_var("lh_t0", 0)
    lh_sy = sp.add_var("lh_sy", 0)
    lh_ey = sp.add_var("lh_ey", 0)
    lh_cy = sp.add_var("lh_cy", 0)

    dk_active = sp.add_var("dk_active", 0)
    dk_has_pill = sp.add_var("dk_has_pill", 0)
    dk_t0 = sp.add_var("dk_t0", 0)
    dk_sx = sp.add_var("dk_sx", 90)
    dk_sw = sp.add_var("dk_sw", 80)
    dk_ex = sp.add_var("dk_ex", 90)
    dk_ew = sp.add_var("dk_ew", 80)
    dk_cx = sp.add_var("dk_cx", 90)
    dk_cw = sp.add_var("dk_cw", 80)

    exp_anim = sp.add_var("exp_anim", 0)
    exp_prev_active = sp.add_var("exp_prev_active", 0)
    exp_t0 = sp.add_var("exp_t0", 0)
    exp_sy = sp.add_var("exp_sy", ANIM_EXP_Y_HIDE)
    exp_ey = sp.add_var("exp_ey", ANIM_EXP_Y_HIDE)
    exp_cy = sp.add_var("exp_cy", ANIM_EXP_Y_HIDE)
    exp_py = sp.add_var("exp_py", ANIM_EXP_Y_HIDE)

    # Temp vars for Z-order raise
    tz_id = sp.add_var("tz_id", 0)
    tz_app = sp.add_var("tz_app", "")
    tz_title = sp.add_var("tz_title", "")
    tz_x = sp.add_var("tz_x", 0)
    tz_y = sp.add_var("tz_y", 0)
    tz_w = sp.add_var("tz_w", 0)
    tz_h = sp.add_var("tz_h", 0)
    tz_cx = sp.add_var("tz_cx", 0)
    tz_cy = sp.add_var("tz_cy", 0)
    tz_cw = sp.add_var("tz_cw", 0)
    tz_ch = sp.add_var("tz_ch", 0)
    tz_max = sp.add_var("tz_max", 0)
    tz_min = sp.add_var("tz_min", 0)
    tz_rx = sp.add_var("tz_rx", 0)
    tz_ry = sp.add_var("tz_ry", 0)
    tz_rw = sp.add_var("tz_rw", 0)
    tz_rh = sp.add_var("tz_rh", 0)

    with b.def_proc(
        "wm_set_vp_from_slot",
        ["slot"],
        warp=True,
        comment="Populate Stage vp_x/y/w/h/focused/app from window slot.",
    ) as (set_vp_proc, args):
        (slot,) = args
        b.set_vars(
            [
                (state.vp_x, state.win_cx[slot]),
                (state.vp_y, state.win_cy[slot]),
                (state.vp_w, state.win_cw[slot]),
                (state.vp_h, state.win_ch[slot]),
                (state.vp_app, state.win_app[slot]),
            ]
        )
        with b.if_else(state.win_id[slot].eq(state.wm_focus_id)) as (is_f, not_f):
            with is_f:
                b.set_var(state.vp_focused, 1)
            with not_f:
                b.set_var(state.vp_focused, 0)

    with b.def_proc(
        "wm_layout_tile",
        [],
        warp=True,
        comment="Compute non-overlapping tiling rectangles for all open windows.",
    ) as (layout_tile_proc, _):
        b.set_var(wm_n, state.win_id.length())
        with b.if_(wm_n <= 0):
            b.stop_this_script()

        # Available area: x=4, y=TILE_BAR_H+4, w=632, h=360-TILE_BAR_H-8
        area_x = TILE_GAP
        area_y = TILE_BAR_H + TILE_GAP
        area_w = SCREEN_W - 2 * TILE_GAP
        area_h = SCREEN_H - TILE_BAR_H - 2 * TILE_GAP

        with b.if_(wm_n.eq(1)):
            b.replace_item(state.win_x, 1, area_x)
            b.replace_item(state.win_y, 1, area_y)
            b.replace_item(state.win_w, 1, area_w)
            b.replace_item(state.win_h, 1, area_h)
            b.replace_item(state.win_cx, 1, area_x + TILE_BORDER)
            b.replace_item(state.win_cy, 1, area_y + TILE_BORDER)
            b.replace_item(state.win_cw, 1, area_w - 2 * TILE_BORDER)
            b.replace_item(state.win_ch, 1, area_h - 2 * TILE_BORDER)
            b.stop_this_script()

        # 2+ windows: left master + right column
        half_w = (area_w - TILE_GAP) // 2
        right_x = area_x + half_w + TILE_GAP
        right_w = area_w - half_w - TILE_GAP
        b.replace_item(state.win_x, 1, area_x)
        b.replace_item(state.win_y, 1, area_y)
        b.replace_item(state.win_w, 1, half_w)
        b.replace_item(state.win_h, 1, area_h)
        b.replace_item(state.win_cx, 1, area_x + TILE_BORDER)
        b.replace_item(state.win_cy, 1, area_y + TILE_BORDER)
        b.replace_item(state.win_cw, 1, half_w - 2 * TILE_BORDER)
        b.replace_item(state.win_ch, 1, area_h - 2 * TILE_BORDER)

        b.set_var(wm_nh, (area_h - (wm_n - 2) * TILE_GAP) / (wm_n - 1))
        b.set_var(wm_i, 2)
        with b.repeat_until(wm_i > wm_n):
            b.set_var(wm_ny, area_y + (wm_i - 2) * (wm_nh + TILE_GAP))
            b.replace_item(state.win_x, wm_i, right_x)
            b.replace_item(state.win_y, wm_i, wm_ny)
            b.replace_item(state.win_w, wm_i, right_w)
            b.replace_item(state.win_h, wm_i, wm_nh)
            b.replace_item(state.win_cx, wm_i, right_x + TILE_BORDER)
            b.replace_item(state.win_cy, wm_i, wm_ny + TILE_BORDER)
            b.replace_item(state.win_cw, wm_i, right_w - 2 * TILE_BORDER)
            b.replace_item(state.win_ch, wm_i, wm_nh - 2 * TILE_BORDER)
            b.change_var(wm_i, 1)

    with b.def_proc(
        "wm_raise_slot",
        ["idx"],
        warp=True,
        comment="Move window slot to top of Z-order (end of WIN_* lists) and focus it.",
    ) as (raise_slot_proc, args):
        (idx,) = args
        b.set_var(wm_n, state.win_id.length())
        with b.if_((idx < 1).or_(idx > wm_n)):
            b.stop_this_script()
        b.set_var(state.wm_focus_id, state.win_id[idx])
        with b.if_(idx < wm_n):
            b.set_vars(
                [
                    (tz_id, state.win_id[idx]),
                    (tz_app, state.win_app[idx]),
                    (tz_title, state.win_title[idx]),
                    (tz_x, state.win_x[idx]),
                    (tz_y, state.win_y[idx]),
                    (tz_w, state.win_w[idx]),
                    (tz_h, state.win_h[idx]),
                    (tz_cx, state.win_cx[idx]),
                    (tz_cy, state.win_cy[idx]),
                    (tz_cw, state.win_cw[idx]),
                    (tz_ch, state.win_ch[idx]),
                    (tz_max, state.win_max[idx]),
                    (tz_min, state.win_min[idx]),
                    (tz_rx, state.win_rx[idx]),
                    (tz_ry, state.win_ry[idx]),
                    (tz_rw, state.win_rw[idx]),
                    (tz_rh, state.win_rh[idx]),
                ]
            )
            b.delete_item(state.win_id, idx)
            b.delete_item(state.win_app, idx)
            b.delete_item(state.win_title, idx)
            b.delete_item(state.win_x, idx)
            b.delete_item(state.win_y, idx)
            b.delete_item(state.win_w, idx)
            b.delete_item(state.win_h, idx)
            b.delete_item(state.win_cx, idx)
            b.delete_item(state.win_cy, idx)
            b.delete_item(state.win_cw, idx)
            b.delete_item(state.win_ch, idx)
            b.delete_item(state.win_max, idx)
            b.delete_item(state.win_min, idx)
            b.delete_item(state.win_rx, idx)
            b.delete_item(state.win_ry, idx)
            b.delete_item(state.win_rw, idx)
            b.delete_item(state.win_rh, idx)

            b.add_to_list(state.win_id, tz_id)
            b.add_to_list(state.win_app, tz_app)
            b.add_to_list(state.win_title, tz_title)
            b.add_to_list(state.win_x, tz_x)
            b.add_to_list(state.win_y, tz_y)
            b.add_to_list(state.win_w, tz_w)
            b.add_to_list(state.win_h, tz_h)
            b.add_to_list(state.win_cx, tz_cx)
            b.add_to_list(state.win_cy, tz_cy)
            b.add_to_list(state.win_cw, tz_cw)
            b.add_to_list(state.win_ch, tz_ch)
            b.add_to_list(state.win_max, tz_max)
            b.add_to_list(state.win_min, tz_min)
            b.add_to_list(state.win_rx, tz_rx)
            b.add_to_list(state.win_ry, tz_ry)
            b.add_to_list(state.win_rw, tz_rw)
            b.add_to_list(state.win_rh, tz_rh)

    with b.def_proc(
        "wm_focus_top_vis",
        ["skip_id"],
        warp=True,
        comment="Focus and raise the topmost non-minimized window (excluding skip_id).",
    ) as (focus_top_vis_proc, args):
        (skip_id,) = args
        b.set_vars([(state.wm_focus_id, 0), (wm_i, state.win_id.length()), (wm_hit, 0)])
        with b.repeat_until((wm_i < 1).or_(wm_hit > 0)):
            with b.if_((state.win_min[wm_i].eq(0)).and_(state.win_id[wm_i].ne(skip_id))):
                b.set_var(wm_hit, wm_i)
            b.change_var(wm_i, -1)
        with b.if_(wm_hit > 0):
            b.call(raise_slot_proc, wm_hit)

    with b.def_proc("wm_ease_emph", ["t_in", "mode"], warp=True) as (ease_emph_proc, args):
        t_in, mode = args
        b.set_var(an_t, t_in)
        b.clamp_var(an_t, 0, 1)
        with b.if_else(mode.eq(0)) as (m_dec3, m_rest):
            with m_dec3:
                b.set_var(an_u, 1 - an_t)
                b.set_var(an_e, 1 - (an_u * an_u * an_u))
            with m_rest:
                with b.if_else(mode.eq(1)) as (m_acc3, m_dec4):
                    with m_acc3:
                        b.set_var(an_e, an_t * an_t * an_t)
                    with m_dec4:
                        b.set_var(an_u, 1 - an_t)
                        b.set_var(an_e, 1 - (an_u * an_u * an_u * an_u))

    with b.def_proc("wm_anim_reset", [], warp=True) as (anim_reset_proc, _):
        b.delete_all(dock_ids)
        b.set_vars(
            [
                (an_busy, 0),
                (an_dock_dmg, 0),
                (wa_kind, 0),
                (wa_snap, 0),
                (wa_win_id, 0),
                (lnch_anim, 0),
                (lh_active, 0),
                (lh_vis, 0),
                (dk_active, 0),
                (dk_has_pill, 0),
                (exp_anim, 0),
                (exp_prev_active, state.exp_active),
            ]
        )
        with b.if_else(state.exp_active.eq(1)) as (ea_on, ea_off):
            with ea_on:
                b.set_vars([(exp_cy, ANIM_EXP_Y_SHOW), (exp_py, ANIM_EXP_Y_SHOW)])
            with ea_off:
                b.set_vars([(exp_cy, ANIM_EXP_Y_HIDE), (exp_py, ANIM_EXP_Y_HIDE)])

    with b.def_proc("wm_mark_slot_dirty", ["slot"], warp=True) as (mark_dirty_proc, args):
        (slot,) = args
        b.set_var(wm_top_app, state.win_app[slot])
        with b.if_(wm_top_app.eq("term")):
            b.set_var(state.app_dirty_term, DIRTY_FULL)
        with b.if_(wm_top_app.eq("files")):
            b.set_var(state.app_dirty_files, DIRTY_FULL)
        with b.if_(wm_top_app.eq("edit")):
            b.set_var(state.app_dirty_edit, DIRTY_FULL)
        with b.if_(letter_of(1, wm_top_app).eq("a")):
            b.set_var(wm_pid, letter_of(4, wm_top_app) + 0)
            with b.if_((wm_pid >= 1).and_(wm_pid <= VM_MAX_GUI_PROCS)):
                b.replace_item(state.proc_dirty, wm_pid + 1, DIRTY_FULL)

    with b.def_proc("wm_dock_anchor", ["wid"], warp=True) as (dock_anchor_proc, args):
        (wid,) = args
        b.set_vars([(an_tx, DESK_DOCK_X + 6), (an_tw, 64)])
        b.set_var(wm_n, dock_ids.length())
        b.set_var(wm_slot, dock_ids.item_num(wid))
        with b.if_((wm_n > 0).and_(wm_slot > 0)):
            b.set_var(an_tw, floor(412 / wm_n) - 4)
            b.clamp_var(an_tw, 44, 80)
            b.set_var(an_tx, 90 + (wm_slot - 1) * (an_tw + 4))

    with b.def_proc("wm_sync_dock_pill", ["animate"], warp=True) as (sync_dock_proc, args):
        (animate,) = args
        with b.if_(state.wm_env.ne("desktop")):
            b.stop_this_script()
        b.set_var(wm_n, dock_ids.length())
        b.set_var(wm_slot, dock_ids.item_num(state.wm_focus_id))
        with b.if_((wm_n <= 0).or_(wm_slot <= 0)):
            b.set_vars([(dk_has_pill, 0), (dk_active, 0)])
            b.stop_this_script()
        b.set_var(an_tw, floor(412 / wm_n) - 4)
        b.clamp_var(an_tw, 44, 80)
        b.set_var(an_tx, 90 + (wm_slot - 1) * (an_tw + 4))
        with b.if_else((animate.eq(0)).or_(dk_has_pill.eq(0))) as (snap_p, slide_p):
            with snap_p:
                b.set_vars(
                    [
                        (dk_has_pill, 1),
                        (dk_active, 0),
                        (dk_sx, an_tx),
                        (dk_ex, an_tx),
                        (dk_cx, an_tx),
                        (dk_sw, an_tw),
                        (dk_ew, an_tw),
                        (dk_cw, an_tw),
                    ]
                )
            with slide_p:
                b.set_vars(
                    [
                        (dk_sx, dk_cx),
                        (dk_sw, dk_cw),
                        (dk_ex, an_tx),
                        (dk_ew, an_tw),
                        (dk_t0, timer()),
                        (dk_active, 1),
                    ]
                )

    with b.def_proc("wm_finalize_close", ["idx"], warp=True) as (finalize_close_proc, args):
        (idx,) = args
        with b.if_((idx < 1).or_(idx > state.win_id.length())):
            b.stop_this_script()
        b.set_var(an_tmp, dock_ids.item_num(state.win_id[idx]))
        with b.if_(an_tmp > 0):
            b.delete_item(dock_ids, an_tmp)
        with b.if_(letter_of(1, state.win_app[idx]).eq("a")):
            b.set_var(wm_pid, letter_of(4, state.win_app[idx]) + 0)
            with b.if_((wm_pid >= 1).and_(wm_pid <= VM_MAX_GUI_PROCS)):
                b.replace_item(state.proc_active, wm_pid + 1, 0)
                b.replace_item(state.proc_dirty, wm_pid + 1, 0)
        b.delete_item(state.win_id, idx)
        b.delete_item(state.win_app, idx)
        b.delete_item(state.win_title, idx)
        b.delete_item(state.win_x, idx)
        b.delete_item(state.win_y, idx)
        b.delete_item(state.win_w, idx)
        b.delete_item(state.win_h, idx)
        b.delete_item(state.win_cx, idx)
        b.delete_item(state.win_cy, idx)
        b.delete_item(state.win_cw, idx)
        b.delete_item(state.win_ch, idx)
        b.delete_item(state.win_max, idx)
        b.delete_item(state.win_min, idx)
        b.delete_item(state.win_rx, idx)
        b.delete_item(state.win_ry, idx)
        b.delete_item(state.win_rw, idx)
        b.delete_item(state.win_rh, idx)
        b.set_vars([(drag_active, 0), (resize_active, 0), (wm_ms_capture, "")])
        b.call(focus_top_vis_proc, 0)
        b.call(sync_dock_proc, 1)
        with b.if_(state.wm_env.eq("tilewm")):
            b.call(layout_tile_proc)
        b.set_var(wm_full_dirty, 1)

    with b.def_proc("wm_finish_wa", [], warp=True) as (finish_wa_proc, _):
        with b.if_(wa_kind.eq(0)):
            b.stop_this_script()
        b.set_var(wm_slot, state.win_id.item_num(wa_win_id))
        with b.if_else(wa_kind.eq(3)) as (fw_cl, fw_opm):
            with fw_cl:
                b.set_vars([(wa_kind, 0), (wa_snap, 0), (wa_win_id, 0)])
                with b.if_(wm_slot > 0):
                    b.call(finalize_close_proc, wm_slot)
            with fw_opm:
                with b.if_((wa_kind.eq(2)).and_(wm_slot > 0)):
                    b.replace_item(state.win_x, wm_slot, wa_tx)
                    b.replace_item(state.win_y, wm_slot, wa_ty)
                    b.replace_item(state.win_w, wm_slot, wa_tw)
                    b.replace_item(state.win_h, wm_slot, wa_th)
                    with b.if_else(state.win_max[wm_slot].eq(1)) as (fm_y, fm_n):
                        with fm_y:
                            b.replace_item(state.win_cx, wm_slot, wa_tx)
                            b.replace_item(state.win_cy, wm_slot, wa_ty + DESK_HDR_H)
                            b.replace_item(state.win_cw, wm_slot, wa_tw)
                            b.replace_item(state.win_ch, wm_slot, wa_th - DESK_HDR_H)
                        with fm_n:
                            b.replace_item(state.win_cx, wm_slot, wa_tx + DESK_BORDER)
                            b.replace_item(state.win_cy, wm_slot, wa_ty + DESK_HDR_H)
                            b.replace_item(state.win_cw, wm_slot, wa_tw - 2 * DESK_BORDER)
                            b.replace_item(state.win_ch, wm_slot, wa_th - DESK_HDR_H - DESK_BOTTOM_PAD)
                with b.if_(wm_slot > 0):
                    with b.if_(state.win_min[wm_slot].eq(0)):
                        b.call(mark_dirty_proc, wm_slot)
                b.set_vars([(wa_kind, 0), (wa_snap, 0), (wa_win_id, 0), (wm_full_dirty, 1)])

    with b.def_proc("wm_close_slot", ["idx"], warp=True) as (close_slot_proc, args):
        (idx,) = args
        with b.if_((idx < 1).or_(idx > state.win_id.length())):
            b.stop_this_script()
        with b.if_((state.wm_env.ne("desktop")).or_(state.win_min[idx].eq(1))):
            b.call(finalize_close_proc, idx)
            b.stop_this_script()
        b.set_var(an_tmp, state.win_id[idx])
        with b.if_((wa_kind.eq(3)).and_(wa_win_id.eq(an_tmp))):
            b.stop_this_script()
        with b.if_else((wa_kind > 0).and_(wa_win_id.eq(an_tmp))) as (cw_wa, cw_win):
            with cw_wa:
                b.set_vars(
                    [
                        (wa_sx, wa_cx),
                        (wa_sy, wa_cy),
                        (wa_sw, wa_cw),
                        (wa_sh, wa_ch),
                        (wa_sr, wa_cr),
                        (wa_snap, 1),
                    ]
                )
            with cw_win:
                b.call(finish_wa_proc)
                b.set_var(wm_slot, state.win_id.item_num(an_tmp))
                with b.if_(wm_slot <= 0):
                    b.stop_this_script()
                b.set_vars(
                    [
                        (wa_sx, state.win_x[wm_slot]),
                        (wa_sy, state.win_y[wm_slot]),
                        (wa_sw, state.win_w[wm_slot]),
                        (wa_sh, state.win_h[wm_slot]),
                        (wa_snap, 1),
                    ]
                )
                with b.if_else(state.win_max[wm_slot].eq(1)) as (cm_y, cm_n):
                    with cm_y:
                        b.set_var(wa_sr, 0)
                    with cm_n:
                        b.set_var(wa_sr, DESK_WIN_R)
        b.set_vars(
            [
                (wa_tx, wa_sx + wa_sw * 0.5),
                (wa_ty, wa_sy + wa_sh * 0.5),
                (wa_tw, 0),
                (wa_th, 0),
                (wa_er, wa_sr),
                (wa_kind, 3),
                (wa_win_id, an_tmp),
                (wa_t0, timer()),
                (wa_dur, ANIM_CLOSE_DUR),
                (wa_cx, wa_sx),
                (wa_cy, wa_sy),
                (wa_cw, wa_sw),
                (wa_ch, wa_sh),
                (wa_cr, wa_sr),
                (wa_px, wa_sx),
                (wa_py, wa_sy),
                (wa_pw, wa_sw),
                (wa_ph, wa_sh),
                (drag_active, 0),
                (resize_active, 0),
                (wm_ms_capture, ""),
            ]
        )
        # Immediately release focus to next visible window, while process/WIN_* stay alive until t>=1
        b.call(focus_top_vis_proc, an_tmp)
        b.call(sync_dock_proc, 1)

    with b.def_proc("wm_minimize_slot", ["idx"], warp=True) as (minimize_slot_proc, args):
        (idx,) = args
        with b.if_((idx < 1).or_(idx > state.win_id.length()).or_(state.wm_env.ne("desktop"))):
            b.stop_this_script()
        b.set_var(an_tmp, state.win_id[idx])
        with b.if_((state.win_min[idx].eq(1)).or_(((wa_kind.eq(3)).or_(wa_kind.eq(4))).and_(wa_win_id.eq(an_tmp)))):
            b.stop_this_script()
        with b.if_else((wa_kind > 0).and_(wa_win_id.eq(an_tmp))) as (mn_wa, mn_win):
            with mn_wa:
                b.set_vars(
                    [
                        (wa_sx, wa_cx),
                        (wa_sy, wa_cy),
                        (wa_sw, wa_cw),
                        (wa_sh, wa_ch),
                        (wa_sr, wa_cr),
                        (wa_snap, 1),
                    ]
                )
            with mn_win:
                b.call(finish_wa_proc)
                b.set_var(wm_slot, state.win_id.item_num(an_tmp))
                with b.if_((wm_slot <= 0).or_(state.win_min[wm_slot].eq(1))):
                    b.stop_this_script()
                b.set_vars(
                    [
                        (wa_sx, state.win_x[wm_slot]),
                        (wa_sy, state.win_y[wm_slot]),
                        (wa_sw, state.win_w[wm_slot]),
                        (wa_sh, state.win_h[wm_slot]),
                        (wa_snap, 1),
                    ]
                )
                with b.if_else(state.win_max[wm_slot].eq(1)) as (mm_y, mm_n):
                    with mm_y:
                        b.set_var(wa_sr, 0)
                    with mm_n:
                        b.set_var(wa_sr, DESK_WIN_R)
        b.set_var(wm_slot, state.win_id.item_num(an_tmp))
        with b.if_(wm_slot <= 0):
            b.stop_this_script()
        b.replace_item(state.win_min, wm_slot, 1)
        b.call(dock_anchor_proc, an_tmp)
        b.set_vars(
            [
                (wa_tx, an_tx),
                (wa_ty, ANIM_DOCK_TOP),
                (wa_tw, an_tw),
                (wa_th, 0),
                (wa_er, DESK_WIN_R),
                (wa_kind, 4),
                (wa_win_id, an_tmp),
                (wa_t0, timer()),
                (wa_dur, ANIM_MIN_DUR),
                (wa_cx, wa_sx),
                (wa_cy, wa_sy),
                (wa_cw, wa_sw),
                (wa_ch, wa_sh),
                (wa_cr, wa_sr),
                (wa_px, wa_sx),
                (wa_py, wa_sy),
                (wa_pw, wa_sw),
                (wa_ph, wa_sh),
                (drag_active, 0),
                (resize_active, 0),
                (wm_ms_capture, ""),
            ]
        )
        b.call(focus_top_vis_proc, an_tmp)
        b.call(sync_dock_proc, 1)

    with b.def_proc("wm_unminimize_slot", ["idx"], warp=True) as (unminimize_slot_proc, args):
        (idx,) = args
        with b.if_((idx < 1).or_(idx > state.win_id.length()).or_(state.wm_env.ne("desktop"))):
            b.stop_this_script()
        b.set_var(an_tmp, state.win_id[idx])
        with b.if_((wa_kind.eq(3)).and_(wa_win_id.eq(an_tmp))):
            b.stop_this_script()
        with b.if_else((wa_kind.eq(4)).and_(wa_win_id.eq(an_tmp))) as (um_mid, um_dock):
            with um_mid:
                b.set_vars(
                    [
                        (wa_sx, wa_cx),
                        (wa_sy, wa_cy),
                        (wa_sw, wa_cw),
                        (wa_sh, wa_ch),
                        (wa_sr, wa_cr),
                        (wa_snap, 1),
                    ]
                )
            with um_dock:
                b.call(finish_wa_proc)
                b.call(dock_anchor_proc, an_tmp)
                b.set_vars(
                    [
                        (wa_sx, an_tx),
                        (wa_sy, ANIM_DOCK_TOP),
                        (wa_sw, an_tw),
                        (wa_sh, 0),
                        (wa_sr, DESK_WIN_R),
                        (wa_snap, 1),
                    ]
                )
        b.set_var(wm_slot, state.win_id.item_num(an_tmp))
        with b.if_(wm_slot <= 0):
            b.stop_this_script()
        b.replace_item(state.win_min, wm_slot, 0)
        b.call(raise_slot_proc, wm_slot)
        b.set_var(wm_slot, state.win_id.length())
        b.set_vars(
            [
                (wa_tx, state.win_x[wm_slot]),
                (wa_ty, state.win_y[wm_slot]),
                (wa_tw, state.win_w[wm_slot]),
                (wa_th, state.win_h[wm_slot]),
                (wa_kind, 5),
                (wa_win_id, an_tmp),
                (wa_t0, timer()),
                (wa_dur, ANIM_UNMIN_DUR),
                (wa_cx, wa_sx),
                (wa_cy, wa_sy),
                (wa_cw, wa_sw),
                (wa_ch, wa_sh),
                (wa_cr, wa_sr),
                (wa_px, wa_sx),
                (wa_py, wa_sy),
                (wa_pw, wa_sw),
                (wa_ph, wa_sh),
            ]
        )
        with b.if_else(state.win_max[wm_slot].eq(1)) as (um_mx, um_fl):
            with um_mx:
                b.set_var(wa_er, 0)
            with um_fl:
                b.set_var(wa_er, DESK_WIN_R)
        b.call(sync_dock_proc, 1)

    with b.def_proc("wm_open_app", ["app_name"], warp=True) as (open_app_proc, args):
        (app_name,) = args
        b.set_var(wm_hit, state.win_app.item_num(app_name))
        with b.if_(wm_hit > 0):
            with b.if_((state.wm_env.eq("desktop")).and_(wa_kind.eq(3)).and_(wa_win_id.eq(state.win_id[wm_hit]))):
                b.call(finish_wa_proc)
                b.set_var(wm_hit, 0)
            with b.if_(wm_hit > 0):
                b.set_var(an_tmp, state.win_id[wm_hit])
                with b.if_else(state.wm_env.eq("desktop")) as (d_raise, t_focus):
                    with d_raise:
                        with b.if_else((state.win_min[wm_hit].eq(1)).or_((wa_kind.eq(4)).and_(wa_win_id.eq(an_tmp)))) as (unmin_w, norm_w):
                            with unmin_w:
                                b.call(unminimize_slot_proc, wm_hit)
                            with norm_w:
                                b.call(finish_wa_proc)
                                b.set_var(wm_hit, state.win_id.item_num(an_tmp))
                                with b.if_(wm_hit > 0):
                                    b.call(raise_slot_proc, wm_hit)
                                    b.call(sync_dock_proc, 1)
                                b.set_var(wm_full_dirty, 1)
                    with t_focus:
                        b.set_var(state.wm_focus_id, an_tmp)
                        b.set_var(wm_full_dirty, 1)
                with b.if_(app_name.eq("files")):
                    b.broadcast_and_wait("fm:refresh")
                b.stop_this_script()

        b.call(finish_wa_proc)
        b.add_to_list(state.win_id, wm_next_id)
        b.add_to_list(dock_ids, wm_next_id)
        b.add_to_list(state.win_app, app_name)
        with b.if_(app_name.eq("term")):
            b.add_to_list(state.win_title, "Terminal")
            b.set_vars([(wm_nx, 24), (wm_ny, 18), (wm_nw, 344), (wm_nh, 224)])
        with b.if_(app_name.eq("files")):
            b.add_to_list(state.win_title, "Files")
            b.set_vars([(wm_nx, 256), (wm_ny, 62), (wm_nw, 348), (wm_nh, 228)])
        with b.if_(app_name.eq("edit")):
            b.add_to_list(state.win_title, "Editor")
            b.set_vars([(wm_nx, 210), (wm_ny, 36), (wm_nw, 368), (wm_nh, 240)])
        with b.if_(letter_of(1, app_name).eq("a")):
            b.set_var(wm_pid, letter_of(4, app_name) + 0)
            b.add_to_list(state.win_title, state.vm_app_title)
            b.set_vars(
                [
                    (wm_nx, 40 + (wm_pid - 1) * 48),
                    (wm_ny, 20 + (wm_pid - 1) * 26),
                    (wm_nw, state.vm_app_w + 2 * DESK_BORDER),
                    (wm_nh, state.vm_app_h + DESK_HDR_H + DESK_BOTTOM_PAD),
                ]
            )
            b.clamp_var(wm_nw, DESK_MIN_W, SCREEN_W - 20)
            b.clamp_var(wm_nh, DESK_MIN_H, SCREEN_H - DESK_BAR_H - 8)
            with b.if_(wm_nx + wm_nw > SCREEN_W):
                b.set_var(wm_nx, SCREEN_W - wm_nw)
            with b.if_(wm_ny + wm_nh > SCREEN_H - DESK_BAR_H):
                b.set_var(wm_ny, SCREEN_H - DESK_BAR_H - wm_nh)
        b.add_to_list(state.win_x, wm_nx)
        b.add_to_list(state.win_y, wm_ny)
        b.add_to_list(state.win_w, wm_nw)
        b.add_to_list(state.win_h, wm_nh)
        b.add_to_list(state.win_cx, wm_nx + DESK_BORDER)
        b.add_to_list(state.win_cy, wm_ny + DESK_HDR_H)
        b.add_to_list(state.win_cw, wm_nw - 2 * DESK_BORDER)
        b.add_to_list(state.win_ch, wm_nh - DESK_HDR_H - DESK_BOTTOM_PAD)
        b.add_to_list(state.win_max, 0)
        b.add_to_list(state.win_min, 0)
        b.add_to_list(state.win_rx, wm_nx)
        b.add_to_list(state.win_ry, wm_ny)
        b.add_to_list(state.win_rw, wm_nw)
        b.add_to_list(state.win_rh, wm_nh)

        b.set_var(state.wm_focus_id, wm_next_id)
        b.change_var(wm_next_id, 1)
        with b.if_(state.wm_env.eq("tilewm")):
            b.call(layout_tile_proc)
        with b.if_(app_name.eq("files")):
            b.broadcast_and_wait("fm:refresh")
        with b.if_else(state.wm_env.eq("desktop")) as (do_pop, no_pop):
            with do_pop:
                b.call(sync_dock_proc, 1)
                b.set_vars(
                    [
                        (wa_kind, 1),
                        (wa_snap, 1),
                        (wa_win_id, state.wm_focus_id),
                        (wa_t0, timer()),
                        (wa_dur, ANIM_OPEN_DUR),
                        (wa_sx, wm_nx + wm_nw * 0.5),
                        (wa_sy, wm_ny + wm_nh * 0.5),
                        (wa_sw, 0),
                        (wa_sh, 0),
                        (wa_sr, DESK_WIN_R),
                        (wa_tx, wm_nx),
                        (wa_ty, wm_ny),
                        (wa_tw, wm_nw),
                        (wa_th, wm_nh),
                        (wa_er, DESK_WIN_R),
                        (wa_cx, wm_nx + wm_nw * 0.5),
                        (wa_cy, wm_ny + wm_nh * 0.5),
                        (wa_cw, 0),
                        (wa_ch, 0),
                        (wa_cr, DESK_WIN_R),
                        (wa_px, wm_nx + wm_nw * 0.5),
                        (wa_py, wm_ny + wm_nh * 0.5),
                        (wa_pw, 0),
                        (wa_ph, 0),
                    ]
                )
            with no_pop:
                b.set_var(wm_full_dirty, 1)

    with b.def_proc("wm_exit_to_tty", [], warp=True) as (exit_tty_proc, _):
        b.delete_all(state.win_id)
        b.delete_all(state.win_app)
        b.delete_all(state.win_title)
        b.delete_all(state.win_x)
        b.delete_all(state.win_y)
        b.delete_all(state.win_w)
        b.delete_all(state.win_h)
        b.delete_all(state.win_cx)
        b.delete_all(state.win_cy)
        b.delete_all(state.win_cw)
        b.delete_all(state.win_ch)
        b.delete_all(state.win_max)
        b.delete_all(state.win_min)
        b.delete_all(state.win_rx)
        b.delete_all(state.win_ry)
        b.delete_all(state.win_rw)
        b.delete_all(state.win_rh)
        b.delete_all(state.kb_evt_type)
        b.delete_all(state.kb_evt_val)
        b.call(anim_reset_proc)
        b.set_vars(
            [
                (state.wm_env, ""),
                (state.wm_focus_id, 0),
                (wm_prefix, 0),
                (drag_active, 0),
                (drag_start_snap, 0),
                (resize_active, 0),
                (lnch_open, 0),
                (wm_hover_id, 0),
                (wm_hover_dirty, 0),
                (wm_ms_capture, ""),
                (state.wm_ms_busy, 0),
                (state.os_mode, "tty"),
                (state.vp_x, 0),
                (state.vp_y, 0),
                (state.vp_w, SCREEN_W),
                (state.vp_h, SCREEN_H),
                (state.vp_focused, 1),
                (state.vp_app, ""),
                (state.wm_kb_target, "term"),
                (state.wm_ms_target, ""),
                (state.wm_wheel_target, "term"),
                (state.os_dirty, DIRTY_FULL),
            ]
        )
        b.set_var(wm_pid, 1)
        with b.repeat(VM_MAX_GUI_PROCS):
            b.replace_item(state.proc_active, wm_pid + 1, 0)
            b.replace_item(state.proc_dirty, wm_pid + 1, 0)
            b.change_var(wm_pid, 1)

    with b.def_proc("wm_toggle_max", ["slot"], warp=True) as (toggle_max_proc, args):
        (slot,) = args
        b.set_var(an_tmp, state.win_id[slot])
        with b.if_((wa_kind.eq(3)).and_(wa_win_id.eq(an_tmp))):
            b.stop_this_script()
        b.set_var(wm_slot, slot)
        with b.if_else((wa_kind > 0).and_(wa_win_id.eq(an_tmp))) as (mx_wa, mx_win):
            with mx_wa:
                b.set_vars(
                    [
                        (wa_sx, wa_cx),
                        (wa_sy, wa_cy),
                        (wa_sw, wa_cw),
                        (wa_sh, wa_ch),
                        (wa_sr, wa_cr),
                    ]
                )
            with mx_win:
                b.call(finish_wa_proc)
                b.set_var(wm_slot, state.win_id.item_num(an_tmp))
                with b.if_(wm_slot <= 0):
                    b.stop_this_script()
                b.set_vars(
                    [
                        (wa_sx, state.win_x[wm_slot]),
                        (wa_sy, state.win_y[wm_slot]),
                        (wa_sw, state.win_w[wm_slot]),
                        (wa_sh, state.win_h[wm_slot]),
                        (wa_snap, 1),
                    ]
                )
                with b.if_else(state.win_max[wm_slot].eq(1)) as (msr_y, msr_n):
                    with msr_y:
                        b.set_var(wa_sr, 0)
                    with msr_n:
                        b.set_var(wa_sr, DESK_WIN_R)

        with b.if_else(state.win_max[wm_slot].eq(0)) as (do_max, do_rest):
            with do_max:
                with b.if_(wa_kind.ne(2)):
                    b.replace_item(state.win_rx, wm_slot, state.win_x[wm_slot])
                    b.replace_item(state.win_ry, wm_slot, state.win_y[wm_slot])
                    b.replace_item(state.win_rw, wm_slot, state.win_w[wm_slot])
                    b.replace_item(state.win_rh, wm_slot, state.win_h[wm_slot])
                b.set_vars(
                    [
                        (wa_tx, 0),
                        (wa_ty, 0),
                        (wa_tw, SCREEN_W),
                        (wa_th, SCREEN_H - DESK_BAR_H),
                        (wa_er, 0),
                    ]
                )
                b.replace_item(state.win_max, wm_slot, 1)
            with do_rest:
                b.set_vars(
                    [
                        (wa_tx, state.win_rx[wm_slot]),
                        (wa_ty, state.win_ry[wm_slot]),
                        (wa_tw, state.win_rw[wm_slot]),
                        (wa_th, state.win_rh[wm_slot]),
                        (wa_er, DESK_WIN_R),
                    ]
                )
                b.replace_item(state.win_max, wm_slot, 0)

        b.set_vars(
            [
                (wa_kind, 2),
                (wa_win_id, an_tmp),
                (wa_t0, timer()),
                (wa_dur, ANIM_MORPH_DUR),
                (wa_cx, wa_sx),
                (wa_cy, wa_sy),
                (wa_cw, wa_sw),
                (wa_ch, wa_sh),
                (wa_cr, wa_sr),
                (wa_px, wa_sx),
                (wa_py, wa_sy),
                (wa_pw, wa_sw),
                (wa_ph, wa_sh),
            ]
        )

    with b.def_proc("wm_close_lnch_anim", [], warp=True) as (close_lnch_proc, _):
        b.set_vars([(lnch_open, 0), (wm_hover_id, 0), (lh_vis, 0), (lh_active, 0)])
        with b.if_else((lnch_anim.eq(1)).or_(lnch_anim.eq(2))) as (lc_mid, lc_full):
            with lc_mid:
                b.set_vars([(lnch_sh, lnch_ch), (lnch_soff, lnch_coff)])
            with lc_full:
                b.set_vars(
                    [
                        (lnch_sh, lnch_h),
                        (lnch_soff, 0),
                        (lnch_ch, lnch_h),
                        (lnch_coff, 0),
                        (lnch_cy, lnch_y),
                        (lnch_py, lnch_y),
                        (lnch_ph, lnch_h),
                    ]
                )
        b.set_vars([(lnch_t0, timer()), (lnch_anim, 2)])

    with b.def_proc("wm_refresh_launcher", [], warp=True) as (refresh_lnch_proc, _):
        b.delete_all(lnch_labels)
        b.delete_all(lnch_kinds)
        b.delete_all(lnch_targets)
        for lbl, kind, tgt in (
            ("Terminal", "builtin", "term"),
            ("Files", "builtin", "files"),
            ("Editor", "builtin", "edit"),
        ):
            b.add_to_list(lnch_labels, lbl)
            b.add_to_list(lnch_kinds, kind)
            b.add_to_list(lnch_targets, tgt)
        _emit_vfs_call(b, state, VFS_OP_RESOLVE, 1, "/bin")
        with b.if_(state.vfs_res_err.eq(VFS_OK)):
            _emit_vfs_call(b, state, VFS_OP_LIST, state.vfs_res_id)
            b.set_vars([(wm_n, state.vfs_out_names.length()), (wm_i, 1)])
            with b.repeat_until(wm_i > wm_n):
                with b.if_(state.vfs_out_types[wm_i].eq("f")):
                    b.set_var(wm_lbl, state.vfs_out_names[wm_i])
                    b.set_var(wm_len, str_length(wm_lbl))
                    with b.if_(
                        (wm_len >= 4)
                        .and_(letter_of(wm_len - 2, wm_lbl).eq("."))
                        .and_(letter_of(wm_len - 1, wm_lbl).eq("p"))
                        .and_(letter_of(wm_len, wm_lbl).eq("s"))
                    ):
                        b.set_vars([(wm_top_app, ""), (wm_k, 1)])
                        with b.repeat(wm_len - 3):
                            b.set_var(wm_top_app, join(wm_top_app, letter_of(wm_k, wm_lbl)))
                            b.change_var(wm_k, 1)
                        b.add_to_list(lnch_labels, wm_top_app)
                        b.add_to_list(lnch_kinds, "ps")
                        b.add_to_list(lnch_targets, join("/bin/", wm_lbl))
                b.change_var(wm_i, 1)
        b.set_vars(
            [
                (lnch_x, DESK_DOCK_X),
                (lnch_w, 164),
                (lnch_h, 32 + lnch_labels.length() * 22),
            ]
        )
        b.set_var(lnch_y, SCREEN_H - DESK_BAR_H - lnch_h)
        with b.if_(lnch_y < 8):
            b.set_var(lnch_y, 8)

    b.set_column("wm_tick", header_note="WM INPUT ROUTING, HOTKEYS, FOCUS & DRAG")

    with b.def_proc("wm_tick", [], warp=True) as (wm_tick_proc, _):
        with b.if_(state.os_mode.ne("gui")):
            with b.if_else(state.os_mode.eq("edit")) as (ed_w, tty_w):
                with ed_w:
                    b.set_var(state.wm_wheel_target, "edit")
                with tty_w:
                    b.set_var(state.wm_wheel_target, "term")
            b.set_vars([(state.wm_kb_target, "term"), (state.wm_ms_target, ""), (state.wm_ms_busy, 0)])
            b.stop_this_script()

        b.set_vars(
            [
                (state.wm_kb_target, ""),
                (state.wm_ms_target, ""),
                (state.wm_wheel_target, ""),
                (state.wm_ms_busy, 0),
            ]
        )
        with b.if_(state.os_fps_changed.eq(1)):
            b.set_var(wm_fps_dirty, 1)

        with b.if_((state.wm_env.eq("desktop")).and_(state.exp_active.ne(exp_prev_active))):
            b.set_vars([(exp_prev_active, state.exp_active), (exp_sy, exp_cy), (exp_t0, timer())])
            with b.if_else(state.exp_active.eq(1)) as (es_y, es_n):
                with es_y:
                    b.set_vars([(exp_ey, ANIM_EXP_Y_SHOW), (exp_anim, 1)])
                with es_n:
                    b.set_vars([(exp_ey, ANIM_EXP_Y_HIDE), (exp_anim, 2)])

        with b.if_(
            (state.exp_active.eq(1))
            .and_(state.ms_pressed.eq(1))
            .and_(state.ms_x >= 442)
            .and_(state.ms_x < 494)
            .and_(state.ms_y >= exp_cy)
            .and_(state.ms_y < exp_cy + 24)
        ):
            b.broadcast_and_wait("os:export_close")
            with b.if_(state.wm_env.eq("desktop")):
                b.set_vars(
                    [
                        (exp_prev_active, 0),
                        (exp_sy, exp_cy),
                        (exp_ey, ANIM_EXP_Y_HIDE),
                        (exp_t0, timer()),
                        (exp_anim, 2),
                        (wm_full_dirty, 0),
                    ]
                )
            b.set_vars([(wm_ms_capture, ""), (state.wm_ms_busy, 1)])
            b.stop_this_script()

        # Shift+` (~) exits cleanly to TTY from any GUI environment (never Escape)
        with b.if_(
            (state.kb_evt_type.length() > 0)
            .and_(state.kb_evt_type[1].eq(KB_CHAR))
            .and_(
                (state.kb_evt_val[1].eq("~")).or_(
                    (state.kb_evt_val[1].eq("`")).and_(state.kb_shift.eq(1))
                )
            )
        ):
            b.call(exit_tty_proc)
            b.stop_this_script()

        # Wheel target routing (window under cursor, else focused window; skip minimized or closing/minimizing window)
        with b.if_((state.ms_wheel.ne(0)).and_(drag_active.eq(0)).and_(resize_active.eq(0)).and_(lnch_open.eq(0))):
            b.set_vars([(wm_n, state.win_id.length()), (wm_i, state.win_id.length()), (wm_hit, 0)])
            with b.repeat_until((wm_i < 1).or_(wm_hit > 0)):
                with b.if_(
                    (state.win_min[wm_i].eq(0))
                    .and_(((wa_kind.ne(3)).and_(wa_kind.ne(4))).or_(state.win_id[wm_i].ne(wa_win_id)))
                    .and_(state.ms_x >= state.win_x[wm_i])
                    .and_(state.ms_x < state.win_x[wm_i] + state.win_w[wm_i])
                    .and_(state.ms_y >= state.win_y[wm_i])
                    .and_(state.ms_y < state.win_y[wm_i] + state.win_h[wm_i])
                ):
                    b.set_var(wm_hit, wm_i)
                b.change_var(wm_i, -1)
            with b.if_else(wm_hit > 0) as (wh_y, wh_n):
                with wh_y:
                    b.set_var(state.wm_wheel_target, state.win_app[wm_hit])
                with wh_n:
                    b.set_var(wm_slot, state.win_id.item_num(state.wm_focus_id))
                    with b.if_(wm_slot > 0):
                        b.set_var(state.wm_wheel_target, state.win_app[wm_slot])

        # ---------------- TILEWM ----------------
        with b.if_(state.wm_env.eq("tilewm")):
            with b.if_else(state.ms_pressed.eq(1)) as (tp_press, tp_other):
                with tp_press:
                    b.set_var(wm_ms_capture, "")
                    with b.if_else(state.ms_y < TILE_BAR_H) as (in_tbar, in_tiles):
                        with in_tbar:
                            b.set_var(state.wm_ms_busy, 1)
                            with b.if_((state.ms_x >= 58).and_(state.ms_x < 106)):
                                b.call(open_app_proc, "term")
                            with b.if_((state.ms_x >= 110).and_(state.ms_x < 162)):
                                b.call(open_app_proc, "files")
                            with b.if_((state.ms_x >= 166).and_(state.ms_x < 212)):
                                b.call(open_app_proc, "edit")
                            with b.if_((state.ms_x >= 216).and_(state.ms_x < 254)):
                                b.call(exit_tty_proc)
                            b.stop_this_script()
                        with in_tiles:
                            b.set_vars([(wm_n, state.win_id.length()), (wm_i, 1), (wm_hit, 0)])
                            with b.repeat_until(wm_i > wm_n):
                                with b.if_(
                                    (state.ms_x >= state.win_x[wm_i])
                                    .and_(state.ms_x < state.win_x[wm_i] + state.win_w[wm_i])
                                    .and_(state.ms_y >= state.win_y[wm_i])
                                    .and_(state.ms_y < state.win_y[wm_i] + state.win_h[wm_i])
                                ):
                                    b.set_var(wm_hit, wm_i)
                                b.change_var(wm_i, 1)
                            with b.if_else(wm_hit > 0) as (thit_y, thit_n):
                                with thit_y:
                                    with b.if_(state.win_id[wm_hit].ne(state.wm_focus_id)):
                                        b.set_vars(
                                            [(state.wm_focus_id, state.win_id[wm_hit]), (wm_full_dirty, 1)]
                                        )
                                    with b.if_else(
                                        (state.ms_x >= state.win_cx[wm_hit])
                                        .and_(state.ms_x < state.win_cx[wm_hit] + state.win_cw[wm_hit])
                                        .and_(state.ms_y >= state.win_cy[wm_hit])
                                        .and_(state.ms_y < state.win_cy[wm_hit] + state.win_ch[wm_hit])
                                    ) as (tc_in, tc_out):
                                        with tc_in:
                                            b.set_var(wm_ms_capture, state.win_app[wm_hit])
                                            b.set_var(state.wm_ms_target, wm_ms_capture)
                                            b.call(set_vp_proc, wm_hit)
                                        with tc_out:
                                            b.set_var(state.wm_ms_busy, 1)
                                with thit_n:
                                    b.set_var(state.wm_ms_busy, 1)
                with tp_other:
                    with b.if_else(state.ms_down.eq(1)) as (td_y, td_n):
                        with td_y:
                            with b.if_else(wm_ms_capture.ne("")) as (tcap_y, tcap_n):
                                with tcap_y:
                                    b.set_var(state.wm_ms_target, wm_ms_capture)
                                with tcap_n:
                                    b.set_var(state.wm_ms_busy, 1)
                        with td_n:
                            with b.if_(state.ms_released.eq(1)):
                                with b.if_else(wm_ms_capture.ne("")) as (tr_y, tr_n):
                                    with tr_y:
                                        b.set_var(state.wm_ms_target, wm_ms_capture)
                                        b.set_var(wm_ms_capture, "")
                                    with tr_n:
                                        b.set_var(state.wm_ms_busy, 1)

            # Keyboard & `-prefix mode
            with b.if_(state.kb_evt_type.length() > 0):
                b.set_vars([(wm_ev_t, state.kb_evt_type[1]), (wm_ev_v, state.kb_evt_val[1])])
                with b.if_else(wm_prefix.eq(1)) as (in_pref, no_pref):
                    with in_pref:
                        b.set_vars([(wm_prefix, 0), (wm_bar_dirty, 1)])
                        with b.if_((wm_ev_t.eq(KB_CHAR)).and_((wm_ev_v.eq("t")).or_(wm_ev_v.eq("T")))):
                            b.call(open_app_proc, "term")
                            b.stop_this_script()
                        with b.if_((wm_ev_t.eq(KB_CHAR)).and_((wm_ev_v.eq("f")).or_(wm_ev_v.eq("F")))):
                            b.call(open_app_proc, "files")
                            b.stop_this_script()
                        with b.if_((wm_ev_t.eq(KB_CHAR)).and_((wm_ev_v.eq("e")).or_(wm_ev_v.eq("E")))):
                            b.call(open_app_proc, "edit")
                            b.stop_this_script()
                        with b.if_(
                            ((wm_ev_t.eq(KB_CHAR)).and_((wm_ev_v.eq("n")).or_(wm_ev_v.eq("N"))))
                            .or_(wm_ev_t.eq(KB_LEFT))
                            .or_(wm_ev_t.eq(KB_RIGHT))
                        ):
                            b.set_var(wm_n, state.win_id.length())
                            with b.if_(wm_n > 1):
                                b.set_var(wm_slot, state.win_id.item_num(state.wm_focus_id))
                                b.change_var(wm_slot, 1)
                                with b.if_(wm_slot > wm_n):
                                    b.set_var(wm_slot, 1)
                                b.set_vars(
                                    [
                                        (state.wm_focus_id, state.win_id[wm_slot]),
                                        (wm_full_dirty, 1),
                                    ]
                                )
                            b.stop_this_script()
                        with b.if_((wm_ev_t.eq(KB_CHAR)).and_((wm_ev_v.eq("c")).or_(wm_ev_v.eq("C")))):
                            b.set_var(wm_slot, state.win_id.item_num(state.wm_focus_id))
                            with b.if_(wm_slot > 0):
                                b.call(close_slot_proc, wm_slot)
                            b.stop_this_script()
                        with b.if_((wm_ev_t.eq(KB_CHAR)).and_((wm_ev_v.eq("q")).or_(wm_ev_v.eq("Q")))):
                            b.call(exit_tty_proc)
                            b.stop_this_script()
                        # Repeated Esc or unknown char simply cancels prefix
                        b.stop_this_script()
                    with no_pref:
                        with b.if_((wm_ev_t.eq(KB_CHAR)).and_(wm_ev_v.eq("`")).and_(state.kb_shift.eq(0))):
                            b.set_vars([(wm_prefix, 1), (wm_bar_dirty, 1)])
                            b.stop_this_script()

            b.set_var(wm_slot, state.win_id.item_num(state.wm_focus_id))
            with b.if_(wm_slot > 0):
                b.set_var(state.wm_kb_target, state.win_app[wm_slot])
                b.call(set_vp_proc, wm_slot)
            b.stop_this_script()

        # ---------------- DESKTOP ----------------
        with b.if_(drag_active.eq(1)):
            b.set_vars([(state.wm_ms_busy, 1), (wm_ms_capture, ""), (state.wm_ms_target, "")])
            with b.if_else(state.ms_down.eq(0)) as (drag_end, drag_cont):
                with drag_end:
                    b.set_vars([(drag_active, 0), (wm_full_dirty, 1)])
                with drag_cont:
                    with b.if_(state.ms_moved.eq(1)):
                        b.set_var(wm_n, state.win_id.length())
                        with b.if_(wm_n > 0):
                            b.set_var(wm_nx, state.ms_x - drag_off_x)
                            b.set_var(wm_ny, state.ms_y - drag_off_y)
                            b.clamp_var(wm_nx, 0, SCREEN_W - state.win_w[wm_n])
                            b.clamp_var(wm_ny, 0, SCREEN_H - DESK_BAR_H - state.win_h[wm_n])
                            b.replace_item(state.win_x, wm_n, wm_nx)
                            b.replace_item(state.win_y, wm_n, wm_ny)
                            b.replace_item(state.win_cx, wm_n, wm_nx + DESK_BORDER)
                            b.replace_item(state.win_cy, wm_n, wm_ny + DESK_HDR_H)
            b.stop_this_script()

        with b.if_(resize_active.eq(1)):
            b.set_vars([(state.wm_ms_busy, 1), (wm_ms_capture, ""), (state.wm_ms_target, "")])
            b.set_var(wm_n, state.win_id.length())
            with b.if_else(state.ms_down.eq(0)) as (res_end, res_cont):
                with res_end:
                    b.set_vars([(resize_active, 0), (wm_full_dirty, 1)])
                    with b.if_(wm_n > 0):
                        b.call(mark_dirty_proc, wm_n)
                with res_cont:
                    with b.if_((state.ms_moved.eq(1)).and_(wm_n > 0)):
                        b.set_vars([(wm_nw, resize_orig_w), (wm_nh, resize_orig_h)])
                        with b.if_((resize_mode.eq(1)).or_(resize_mode.eq(3))):
                            b.set_var(wm_nw, resize_orig_w + (state.ms_x - resize_start_x))
                        with b.if_((resize_mode.eq(2)).or_(resize_mode.eq(3))):
                            b.set_var(wm_nh, resize_orig_h + (state.ms_y - resize_start_y))
                        b.clamp_var(wm_nw, DESK_MIN_W, SCREEN_W - state.win_x[wm_n])
                        b.clamp_var(wm_nh, DESK_MIN_H, SCREEN_H - DESK_BAR_H - state.win_y[wm_n])
                        b.replace_item(state.win_w, wm_n, wm_nw)
                        b.replace_item(state.win_h, wm_n, wm_nh)
                        b.replace_item(state.win_cw, wm_n, wm_nw - 2 * DESK_BORDER)
                        b.replace_item(state.win_ch, wm_n, wm_nh - DESK_HDR_H - DESK_BOTTOM_PAD)
                        b.call(mark_dirty_proc, wm_n)
            b.stop_this_script()

        # App Launcher click interception (consumes click so nothing leaks underneath)
        with b.if_((lnch_open.eq(1)).and_(state.ms_pressed.eq(1))):
            b.set_vars([(state.wm_ms_busy, 1), (wm_ms_capture, "")])
            with b.if_else(
                (state.ms_x >= lnch_x + 6)
                .and_(state.ms_x < lnch_x + lnch_w - 6)
                .and_(state.ms_y >= lnch_y + 26)
                .and_(state.ms_y < lnch_y + lnch_h - 6)
            ) as (in_litems, out_litems):
                with in_litems:
                    b.set_var(wm_k, floor((state.ms_y - (lnch_y + 26)) / 22) + 1)
                    b.call(close_lnch_proc)
                    with b.if_((wm_k >= 1).and_(wm_k <= lnch_targets.length())):
                        with b.if_else(lnch_kinds[wm_k].eq("builtin")) as (is_bi, is_ps):
                            with is_bi:
                                b.call(open_app_proc, lnch_targets[wm_k])
                            with is_ps:
                                b.delete_all(state.vm_args)
                                b.set_vars(
                                    [
                                        (state.vm_req_op, "run_file"),
                                        (state.vm_req_path, lnch_targets[wm_k]),
                                        (state.vm_req_arg, ""),
                                    ]
                                )
                                b.broadcast_and_wait("vm:cmd")
                with out_litems:
                    b.call(close_lnch_proc)
            b.stop_this_script()

        with b.if_else(state.ms_pressed.eq(1)) as (dp_press, dp_other):
            with dp_press:
                b.set_var(wm_ms_capture, "")
                with b.if_else(state.ms_y >= SCREEN_H - DESK_BAR_H) as (in_dbar, in_desk):
                    with in_dbar:
                        b.set_var(state.wm_ms_busy, 1)
                        # Apps pill (18..82)
                        with b.if_((state.ms_x >= DESK_DOCK_X + 6).and_(state.ms_x < DESK_DOCK_X + 70)):
                            b.call(refresh_lnch_proc)
                            with b.if_else((lnch_anim.eq(1)).or_(lnch_anim.eq(2))) as (lo_mid, lo_new):
                                with lo_mid:
                                    b.set_vars([(lnch_sh, lnch_ch), (lnch_soff, lnch_coff)])
                                with lo_new:
                                    b.set_vars(
                                        [
                                            (lnch_sh, ANIM_LNCH_MIN_H),
                                            (lnch_soff, ANIM_LNCH_OFF_Y),
                                            (lnch_ch, ANIM_LNCH_MIN_H),
                                            (lnch_coff, ANIM_LNCH_OFF_Y),
                                            (lnch_cy, lnch_y + (lnch_h - ANIM_LNCH_MIN_H) + ANIM_LNCH_OFF_Y),
                                            (lnch_py, lnch_y + (lnch_h - ANIM_LNCH_MIN_H) + ANIM_LNCH_OFF_Y),
                                            (lnch_ph, ANIM_LNCH_MIN_H),
                                        ]
                                    )
                            b.set_vars(
                                [
                                    (lnch_open, 1),
                                    (wm_hover_id, 101),
                                    (lh_vis, 1),
                                    (lh_active, 0),
                                    (lh_sy, lnch_y + 26),
                                    (lh_ey, lnch_y + 26),
                                    (lh_cy, lnch_y + 26),
                                    (lnch_t0, timer()),
                                    (lnch_anim, 1),
                                    (wm_hover_dirty, 1),
                                ]
                            )
                            b.stop_this_script()
                        # TTY pill (510..550)
                        with b.if_((state.ms_x >= 510).and_(state.ms_x < 550)):
                            b.call(exit_tty_proc)
                            b.stop_this_script()
                        # Open window pills in stable DOCK_IDS order (starting at 90, span 412)
                        b.set_var(wm_n, dock_ids.length())
                        with b.if_(wm_n > 0):
                            b.set_var(wm_tw, floor(412 / wm_n) - 4)
                            b.clamp_var(wm_tw, 44, 80)
                            b.set_var(wm_i, 1)
                            with b.repeat_until(wm_i > wm_n):
                                b.set_var(wm_nx, 90 + (wm_i - 1) * (wm_tw + 4))
                                with b.if_((state.ms_x >= wm_nx).and_(state.ms_x < wm_nx + wm_tw)):
                                    b.set_var(an_tmp, dock_ids[wm_i])
                                    with b.if_((wa_kind.eq(3)).and_(wa_win_id.eq(an_tmp))):
                                        b.stop_this_script()
                                    b.set_var(wm_slot, state.win_id.item_num(an_tmp))
                                    with b.if_(wm_slot > 0):
                                        with b.if_else((state.win_min[wm_slot].eq(1)).or_((wa_kind.eq(4)).and_(wa_win_id.eq(an_tmp)))) as (dk_unm, dk_vis):
                                            with dk_unm:
                                                b.call(unminimize_slot_proc, wm_slot)
                                            with dk_vis:
                                                with b.if_else((an_tmp.eq(state.wm_focus_id)).and_((wa_kind.ne(5)).or_(wa_win_id.ne(an_tmp)))) as (dk_min, dk_foc):
                                                    with dk_min:
                                                        b.call(minimize_slot_proc, wm_slot)
                                                    with dk_foc:
                                                        b.call(finish_wa_proc)
                                                        b.set_var(wm_slot, state.win_id.item_num(an_tmp))
                                                        with b.if_(wm_slot > 0):
                                                            b.call(raise_slot_proc, wm_slot)
                                                            b.call(sync_dock_proc, 1)
                                                            b.set_var(wm_full_dirty, 1)
                                    b.stop_this_script()
                                b.change_var(wm_i, 1)
                        b.stop_this_script()
                    with in_desk:
                        b.set_vars([(wm_n, state.win_id.length()), (wm_i, state.win_id.length()), (wm_hit, 0)])
                        with b.repeat_until((wm_i < 1).or_(wm_hit > 0)):
                            with b.if_(
                                (state.win_min[wm_i].eq(0))
                                .and_(((wa_kind.ne(3)).and_(wa_kind.ne(4))).or_(state.win_id[wm_i].ne(wa_win_id)))
                                .and_(state.ms_x >= state.win_x[wm_i])
                                .and_(state.ms_x < state.win_x[wm_i] + state.win_w[wm_i])
                                .and_(state.ms_y >= state.win_y[wm_i])
                                .and_(state.ms_y < state.win_y[wm_i] + state.win_h[wm_i])
                            ):
                                b.set_var(wm_hit, wm_i)
                            b.change_var(wm_i, -1)

                        with b.if_else(wm_hit > 0) as (dhit_y, dhit_n):
                            with dhit_y:
                                with b.if_((wm_hit < wm_n).or_(state.win_id[wm_hit].ne(state.wm_focus_id))):
                                    b.set_var(an_tmp, state.win_id[wm_hit])
                                    b.call(finish_wa_proc)
                                    b.set_var(wm_hit, state.win_id.item_num(an_tmp))
                                    with b.if_(wm_hit <= 0):
                                        b.stop_this_script()
                                    b.call(raise_slot_proc, wm_hit)
                                    b.call(sync_dock_proc, 1)
                                    b.set_var(wm_full_dirty, 1)
                                b.set_var(wm_n, state.win_id.length())
                                # Close pill button
                                with b.if_(
                                    (state.ms_y < state.win_y[wm_n] + DESK_HDR_H)
                                    .and_(state.ms_x >= state.win_x[wm_n] + state.win_w[wm_n] - 25)
                                ):
                                    b.set_var(state.wm_ms_busy, 1)
                                    b.call(close_slot_proc, wm_n)
                                    b.stop_this_script()
                                # Maximize / Restore pill button
                                with b.if_(
                                    (state.ms_y < state.win_y[wm_n] + DESK_HDR_H)
                                    .and_(state.ms_x >= state.win_x[wm_n] + state.win_w[wm_n] - 48)
                                ):
                                    b.set_var(state.wm_ms_busy, 1)
                                    b.call(toggle_max_proc, wm_n)
                                    b.stop_this_script()
                                # Minimize pill button
                                with b.if_(
                                    (state.ms_y < state.win_y[wm_n] + DESK_HDR_H)
                                    .and_(state.ms_x >= state.win_x[wm_n] + state.win_w[wm_n] - 70)
                                ):
                                    b.set_var(state.wm_ms_busy, 1)
                                    b.call(minimize_slot_proc, wm_n)
                                    b.stop_this_script()
                                # Titlebar drag start
                                with b.if_(state.ms_y < state.win_y[wm_n] + DESK_HDR_H):
                                    b.set_var(state.wm_ms_busy, 1)
                                    with b.if_(state.win_max[wm_n].eq(0)):
                                        b.call(finish_wa_proc)
                                        b.set_var(wm_n, state.win_id.length())
                                        with b.if_(wm_n > 0):
                                            b.set_vars(
                                                [
                                                    (drag_active, 1),
                                                    (drag_start_snap, 1),
                                                    (drag_off_x, state.ms_x - state.win_x[wm_n]),
                                                    (drag_off_y, state.ms_y - state.win_y[wm_n]),
                                                    (drag_old_x, state.win_x[wm_n]),
                                                    (drag_old_y, state.win_y[wm_n]),
                                                ]
                                            )
                                    b.stop_this_script()
                                # Resize grip / edges (only when not maximized)
                                with b.if_(state.win_max[wm_n].eq(0)):
                                    b.set_var(resize_mode, 0)
                                    with b.if_else(
                                        (state.ms_x >= state.win_x[wm_n] + state.win_w[wm_n] - DESK_RESIZE_HIT)
                                        .and_(state.ms_y >= state.win_y[wm_n] + state.win_h[wm_n] - DESK_RESIZE_HIT)
                                    ) as (rc_y, rc_n):
                                        with rc_y:
                                            b.set_var(resize_mode, 3)
                                        with rc_n:
                                            with b.if_else(
                                                state.ms_x >= state.win_x[wm_n] + state.win_w[wm_n] - DESK_EDGE_HIT
                                            ) as (re_y, re_n):
                                                with re_y:
                                                    b.set_var(resize_mode, 1)
                                                with re_n:
                                                    with b.if_(
                                                        state.ms_y >= state.win_y[wm_n] + state.win_h[wm_n] - DESK_EDGE_HIT
                                                    ):
                                                        b.set_var(resize_mode, 2)
                                    with b.if_(resize_mode > 0):
                                        b.call(finish_wa_proc)
                                        b.set_var(wm_n, state.win_id.length())
                                        with b.if_(wm_n > 0):
                                            b.set_vars(
                                                [
                                                    (state.wm_ms_busy, 1),
                                                    (resize_active, 1),
                                                    (drag_start_snap, 1),
                                                    (resize_start_x, state.ms_x),
                                                    (resize_start_y, state.ms_y),
                                                    (resize_orig_w, state.win_w[wm_n]),
                                                    (resize_orig_h, state.win_h[wm_n]),
                                                    (resize_old_w, state.win_w[wm_n]),
                                                    (resize_old_h, state.win_h[wm_n]),
                                                ]
                                            )
                                        b.stop_this_script()
                                # Client rect click
                                with b.if_else(
                                    (state.ms_x >= state.win_cx[wm_n])
                                    .and_(state.ms_x < state.win_cx[wm_n] + state.win_cw[wm_n])
                                    .and_(state.ms_y >= state.win_cy[wm_n])
                                    .and_(state.ms_y < state.win_cy[wm_n] + state.win_ch[wm_n])
                                ) as (dc_in, dc_out):
                                    with dc_in:
                                        b.set_var(wm_ms_capture, state.win_app[wm_n])
                                        b.set_var(state.wm_ms_target, wm_ms_capture)
                                        b.call(set_vp_proc, wm_n)
                                    with dc_out:
                                        b.set_var(state.wm_ms_busy, 1)
                            with dhit_n:
                                b.set_var(state.wm_ms_busy, 1)
            with dp_other:
                with b.if_else(state.ms_down.eq(1)) as (dd_y, dd_n):
                    with dd_y:
                        with b.if_else(wm_ms_capture.ne("")) as (dcap_y, dcap_n):
                            with dcap_y:
                                b.set_var(state.wm_ms_target, wm_ms_capture)
                            with dcap_n:
                                b.set_var(state.wm_ms_busy, 1)
                    with dd_n:
                        with b.if_(state.ms_released.eq(1)):
                            with b.if_else(wm_ms_capture.ne("")) as (dr_y, dr_n):
                                with dr_y:
                                    b.set_var(state.wm_ms_target, wm_ms_capture)
                                    b.set_var(wm_ms_capture, "")
                                with dr_n:
                                    b.set_var(state.wm_ms_busy, 1)
                # Discrete hover tracking (0 redraws while inside same control or empty space)
                with b.if_(state.ms_down.eq(0)):
                    b.set_var(wm_new_hover, 0)
                    with b.if_else(
                        (lnch_open.eq(1))
                        .and_(state.ms_x >= lnch_x + 6)
                        .and_(state.ms_x < lnch_x + lnch_w - 6)
                        .and_(state.ms_y >= lnch_y + 26)
                        .and_(state.ms_y < lnch_y + lnch_h - 6)
                    ) as (hov_lnch, hov_rest):
                        with hov_lnch:
                            b.set_var(wm_new_hover, 100 + floor((state.ms_y - (lnch_y + 26)) / 22) + 1)
                        with hov_rest:
                            with b.if_else(state.ms_y >= SCREEN_H - DESK_DOCK_MB - DESK_DOCK_H) as (
                                hov_dock,
                                hov_win,
                            ):
                                with hov_dock:
                                    with b.if_(
                                        (state.ms_x >= DESK_DOCK_X + 6)
                                        .and_(state.ms_x < DESK_DOCK_X + 70)
                                        .and_(state.ms_y < SCREEN_H - DESK_DOCK_MB - 4)
                                    ):
                                        b.set_var(wm_new_hover, 1)
                                    with b.if_(
                                        (state.ms_x >= 510)
                                        .and_(state.ms_x < 550)
                                        .and_(state.ms_y < SCREEN_H - DESK_DOCK_MB - 4)
                                    ):
                                        b.set_var(wm_new_hover, 2)
                                    b.set_var(wm_n, dock_ids.length())
                                    with b.if_((wm_new_hover.eq(0)).and_(wm_n > 0)):
                                        b.set_var(wm_tw, floor(412 / wm_n) - 4)
                                        b.clamp_var(wm_tw, 44, 80)
                                        b.set_var(wm_i, 1)
                                        with b.repeat_until(wm_i > wm_n):
                                            b.set_var(wm_nx, 90 + (wm_i - 1) * (wm_tw + 4))
                                            with b.if_(
                                                (state.ms_x >= wm_nx).and_(state.ms_x < wm_nx + wm_tw)
                                            ):
                                                b.set_var(wm_new_hover, 10 + wm_i)
                                            b.change_var(wm_i, 1)
                                with hov_win:
                                    b.set_var(wm_n, state.win_id.length())
                                    with b.if_((wm_n > 0).and_(state.win_min[wm_n].eq(0)).and_(state.win_id[wm_n].eq(state.wm_focus_id))):
                                        with b.if_(
                                            (state.ms_y >= state.win_y[wm_n] + 3)
                                            .and_(state.ms_y < state.win_y[wm_n] + 21)
                                        ):
                                            with b.if_else(
                                                (state.ms_x >= state.win_x[wm_n] + state.win_w[wm_n] - 25)
                                                .and_(state.ms_x < state.win_x[wm_n] + state.win_w[wm_n] - 5)
                                            ) as (hc_y, hc_n):
                                                with hc_y:
                                                    b.set_var(wm_new_hover, 31)
                                                with hc_n:
                                                    with b.if_else(
                                                        (state.ms_x >= state.win_x[wm_n] + state.win_w[wm_n] - 48)
                                                        .and_(state.ms_x < state.win_x[wm_n] + state.win_w[wm_n] - 27)
                                                    ) as (hm_y, hm_n):
                                                        with hm_y:
                                                            b.set_var(wm_new_hover, 30)
                                                        with hm_n:
                                                            with b.if_(
                                                                (state.ms_x >= state.win_x[wm_n] + state.win_w[wm_n] - 70)
                                                                .and_(state.ms_x < state.win_x[wm_n] + state.win_w[wm_n] - 49)
                                                            ):
                                                                b.set_var(wm_new_hover, 29)
                    with b.if_(wm_new_hover.ne(wm_hover_id)):
                        with b.if_else((wm_new_hover >= 100).or_(wm_hover_id >= 100)) as (hd_l, hd_o):
                            with hd_l:
                                with b.if_(wm_new_hover >= 101):
                                    b.set_var(an_tmp, lnch_y + 26 + (wm_new_hover - 101) * 22)
                                    with b.if_else(lh_vis.eq(0)) as (lh_snap, lh_slide):
                                        with lh_snap:
                                            b.set_vars(
                                                [
                                                    (lh_vis, 1),
                                                    (lh_active, 0),
                                                    (lh_sy, an_tmp),
                                                    (lh_ey, an_tmp),
                                                    (lh_cy, an_tmp),
                                                ]
                                            )
                                        with lh_slide:
                                            b.set_vars(
                                                [
                                                    (lh_sy, lh_cy),
                                                    (lh_ey, an_tmp),
                                                    (lh_t0, timer()),
                                                    (lh_active, 1),
                                                ]
                                            )
                                b.set_var(wm_hover_dirty, 3)
                            with hd_o:
                                with b.if_else(
                                    (wm_new_hover.eq(29))
                                    .or_(wm_new_hover.eq(30))
                                    .or_(wm_new_hover.eq(31))
                                    .or_(wm_hover_id.eq(29))
                                    .or_(wm_hover_id.eq(30))
                                    .or_(wm_hover_id.eq(31))
                                ) as (hd_b, hd_d):
                                    with hd_b:
                                        b.set_var(wm_hover_dirty, 2)
                                    with hd_d:
                                        b.set_var(wm_hover_dirty, 1)
                        b.set_var(wm_hover_id, wm_new_hover)

        b.set_var(wm_slot, state.win_id.item_num(state.wm_focus_id))
        with b.if_(wm_slot > 0):
            b.set_var(state.wm_kb_target, state.win_app[wm_slot])
            b.call(set_vp_proc, wm_slot)

    b.set_column("wm_draw", header_note="WM SCENE CACHE RENDERER & STRIP DRAG")

    with b.def_proc(
        "wm_icon_for",
        ["app_arg", "label_arg"],
        warp=True,
        comment="Resolve vector micro-icon ID into wm_icon_id.",
    ) as (icon_for_proc, args):
        app_arg, label_arg = args
        with b.if_(app_arg.eq("term")):
            b.set_var(wm_icon_id, ICON_TERM)
            b.stop_this_script()
        with b.if_(app_arg.eq("files")):
            b.set_var(wm_icon_id, ICON_FILES)
            b.stop_this_script()
        with b.if_(app_arg.eq("edit")):
            b.set_var(wm_icon_id, ICON_EDIT)
            b.stop_this_script()
        with b.if_(contains(label_arg, "cube")):
            b.set_var(wm_icon_id, ICON_CUBE)
            b.stop_this_script()
        with b.if_(contains(label_arg, "paint")):
            b.set_var(wm_icon_id, ICON_PAINT)
            b.stop_this_script()
        with b.if_(contains(label_arg, "vec")):
            b.set_var(wm_icon_id, ICON_VECTOR)
            b.stop_this_script()
        b.set_var(wm_icon_id, ICON_PS)

    with b.def_proc("wm_draw_wallpaper", [], warp=True) as (draw_wall_proc, _):
        dl.fill_rect(0, 0, SCREEN_W, SCREEN_H, M3_SURFACE)
        with b.if_(state.wm_env.eq("desktop")):
            dl.fill_rrect(368, -28, 300, 196, 32, M3_WALL_SHAPE1)
            dl.fill_rrect(-36, 176, 288, 212, 32, M3_WALL_SHAPE2)
            dl.fill_rrect(448, 216, 156, 76, 32, M3_WALL_SHAPE3)

    with b.def_proc("wm_draw_export_banner", [], warp=True) as (draw_exp_proc, _):
        with b.if_else(state.wm_env.eq("desktop")) as (eb_desk, eb_tile):
            with eb_desk:
                with b.if_(
                    (state.exp_active.eq(1))
                    .or_(exp_anim.eq(1))
                    .or_(exp_anim.eq(2))
                    .or_(exp_anim.eq(4))
                ):
                    dl.fill_rrect(140, exp_cy, 360, 24, 12, M3_SURF_HIGH)
                    dl.stroke_rrect(140, exp_cy, 360, 24, 12, 1, M3_PRIMARY)
                    dl.text(join("Export: ", state.exp_title), 152, exp_cy + 7, 10, M3_ON_SURFACE, 1)
                    dl.fill_rrect(442, exp_cy + 4, 52, 16, 8, M3_TERTIARY_CONT)
                    dl.text("Close", 451, exp_cy + 7, 9, M3_TERTIARY, 1)
                    b.set_var(exp_py, exp_cy)
            with eb_tile:
                with b.if_(state.exp_active.eq(1)):
                    dl.fill_rrect(140, 6, 360, 24, 12, M3_SURF_HIGH)
                    dl.stroke_rrect(140, 6, 360, 24, 12, 1, M3_PRIMARY)
                    dl.text(join("Export: ", state.exp_title), 152, 13, 10, M3_ON_SURFACE, 1)
                    dl.fill_rrect(442, 10, 52, 16, 8, M3_TERTIARY_CONT)
                    dl.text("Close", 451, 13, 9, M3_TERTIARY, 1)

    with b.def_proc("wm_draw_win_btns", ["slot"], warp=True) as (draw_btns_proc, args):
        (slot,) = args
        with b.if_else(state.win_id[slot].eq(state.wm_focus_id)) as (bf_y, bf_n):
            with bf_y:
                b.set_var(wm_foc_f, 1)
            with bf_n:
                b.set_var(wm_foc_f, 0)

        # Minimize pill button
        with b.if_else(wm_foc_f.eq(1)) as (nf_y, nf_n):
            with nf_y:
                with b.if_else(wm_hover_id.eq(29)) as (nh_y, nh_n):
                    with nh_y:
                        b.set_var(wm_btn_c, M3_SURF_HOVER)
                    with nh_n:
                        b.set_var(wm_btn_c, M3_SURF_HIGHEST)
                b.set_var(wm_tcol, M3_ON_SURFACE)
            with nf_n:
                b.set_vars([(wm_btn_c, M3_SURF_HIGH), (wm_tcol, M3_MUTED)])
        dl.fill_rrect(
            state.win_x[slot] + state.win_w[slot] - 68,
            state.win_y[slot] + 4,
            18,
            16,
            8,
            wm_btn_c,
        )
        dl.line(
            state.win_x[slot] + state.win_w[slot] - 63,
            state.win_y[slot] + 12,
            state.win_x[slot] + state.win_w[slot] - 55,
            state.win_y[slot] + 12,
            1.4,
            wm_tcol,
        )

        # Maximize / Restore pill button
        with b.if_else(wm_foc_f.eq(1)) as (mf_y, mf_n):
            with mf_y:
                with b.if_else(wm_hover_id.eq(30)) as (mh_y, mh_n):
                    with mh_y:
                        b.set_var(wm_btn_c, M3_SURF_HOVER)
                    with mh_n:
                        b.set_var(wm_btn_c, M3_SURF_HIGHEST)
                b.set_var(wm_tcol, M3_ON_SURFACE)
            with mf_n:
                b.set_vars([(wm_btn_c, M3_SURF_HIGH), (wm_tcol, M3_MUTED)])
        dl.fill_rrect(
            state.win_x[slot] + state.win_w[slot] - 46,
            state.win_y[slot] + 4,
            18,
            16,
            8,
            wm_btn_c,
        )
        with b.if_else(state.win_max[slot].eq(0)) as (ic_max, ic_res):
            with ic_max:
                dl.stroke_rect(
                    state.win_x[slot] + state.win_w[slot] - 41,
                    state.win_y[slot] + 8,
                    8,
                    8,
                    1.3,
                    wm_tcol,
                )
            with ic_res:
                dl.stroke_rect(
                    state.win_x[slot] + state.win_w[slot] - 39,
                    state.win_y[slot] + 8,
                    6,
                    6,
                    1.2,
                    M3_ON_SURFACE_VAR,
                )
                dl.fill_rect(
                    state.win_x[slot] + state.win_w[slot] - 41,
                    state.win_y[slot] + 10,
                    6,
                    6,
                    wm_btn_c,
                )
                dl.stroke_rect(
                    state.win_x[slot] + state.win_w[slot] - 41,
                    state.win_y[slot] + 10,
                    6,
                    6,
                    1.2,
                    wm_tcol,
                )

        # Close pill button
        with b.if_else((wm_foc_f.eq(1)).and_(wm_hover_id.eq(31))) as (ch_y, ch_n):
            with ch_y:
                b.set_vars([(wm_btn_c, M3_ERROR), (wm_tcol, M3_ON_ERROR)])
            with ch_n:
                with b.if_else(wm_foc_f.eq(1)) as (cf_y, cf_n):
                    with cf_y:
                        b.set_vars([(wm_btn_c, M3_TERTIARY_CONT), (wm_tcol, M3_TERTIARY)])
                    with cf_n:
                        b.set_vars([(wm_btn_c, M3_SURF_HIGH), (wm_tcol, M3_MUTED)])
        dl.fill_rrect(
            state.win_x[slot] + state.win_w[slot] - 24,
            state.win_y[slot] + 4,
            18,
            16,
            8,
            wm_btn_c,
        )
        dl.line(
            state.win_x[slot] + state.win_w[slot] - 18,
            state.win_y[slot] + 9,
            state.win_x[slot] + state.win_w[slot] - 12,
            state.win_y[slot] + 15,
            1.4,
            wm_tcol,
        )
        dl.line(
            state.win_x[slot] + state.win_w[slot] - 12,
            state.win_y[slot] + 9,
            state.win_x[slot] + state.win_w[slot] - 18,
            state.win_y[slot] + 15,
            1.4,
            wm_tcol,
        )

    with b.def_proc("wm_draw_launcher", [], warp=True) as (draw_lnch_proc, _):
        with b.if_else((lnch_anim.eq(1)).or_(lnch_anim.eq(2))) as (la_y, la_n):
            with la_y:
                b.set_vars([(wm_ny, lnch_cy), (wm_nh, lnch_ch)])
            with la_n:
                b.set_vars([(wm_ny, lnch_y), (wm_nh, lnch_h)])
        with b.if_(wm_nh <= 1):
            b.stop_this_script()
        b.set_var(an_tmp, 12)
        b.min_to(an_tmp, an_tmp, wm_nh * 0.5)
        b.min_to(an_tmp, an_tmp, lnch_w * 0.5)
        b.max_to(an_tmp, 0, an_tmp)
        with b.if_(wm_nh > 4):
            dl.fill_rrect(lnch_x + 2, wm_ny + 3, lnch_w, wm_nh, an_tmp, M3_SURFACE_DIM)
        dl.fill_rrect(lnch_x, wm_ny, lnch_w, wm_nh, an_tmp, M3_SURF_HIGH)
        with b.if_(wm_nh > 6):
            dl.clip_push(lnch_x + 2, wm_ny + 2, lnch_w - 4, wm_nh - 4)
            dl.text("Apps", lnch_x + 12, wm_ny + 7, 10, M3_ON_SURFACE_VAR, 1)
            dl.line(lnch_x + 8, wm_ny + 22, lnch_x + lnch_w - 8, wm_ny + 22, 1, M3_OUTLINE_VAR)
            with b.if_(lh_vis.eq(1)):
                dl.fill_rrect(
                    lnch_x + 6,
                    lh_cy + (wm_ny - lnch_y),
                    lnch_w - 12,
                    20,
                    8,
                    M3_PRIMARY_CONT,
                )
            b.set_vars([(wm_n, lnch_labels.length()), (wm_i, 1)])
            with b.repeat_until(wm_i > wm_n):
                b.set_var(wm_ry, wm_ny + 26 + (wm_i - 1) * 22)
                with b.if_else(wm_hover_id.eq(100 + wm_i)) as (lh_y, lh_n):
                    with lh_y:
                        b.set_var(wm_tcol, M3_ON_PRIMARY_CONT)
                    with lh_n:
                        b.set_var(wm_tcol, M3_ON_SURFACE)
                b.call(icon_for_proc, lnch_targets[wm_i], lnch_labels[wm_i])
                with b.if_else(lnch_kinds[wm_i].eq("builtin")) as (lk_b, lk_p):
                    with lk_b:
                        with b.if_else(wm_hover_id.eq(100 + wm_i)) as (lbi_h, lbi_n):
                            with lbi_h:
                                dl.icon(wm_icon_id, lnch_x + 11, wm_ry + 5, 10, M3_ON_PRIMARY_CONT)
                            with lbi_n:
                                dl.icon(wm_icon_id, lnch_x + 11, wm_ry + 5, 10, M3_PRIMARY)
                        dl.text("sys", lnch_x + lnch_w - 30, wm_ry + 6, 9, M3_MUTED, 1)
                    with lk_p:
                        with b.if_else(wm_hover_id.eq(100 + wm_i)) as (lpi_h, lpi_n):
                            with lpi_h:
                                dl.icon(wm_icon_id, lnch_x + 11, wm_ry + 5, 10, M3_ON_PRIMARY_CONT)
                            with lpi_n:
                                dl.icon(wm_icon_id, lnch_x + 11, wm_ry + 5, 10, M3_SECONDARY)
                        dl.text("bin", lnch_x + lnch_w - 30, wm_ry + 6, 9, M3_MUTED, 1)
                dl.text(lnch_labels[wm_i], lnch_x + 26, wm_ry + 5, 10, wm_tcol, 1)
                b.change_var(wm_i, 1)
            dl.clip_pop()
        dl.stroke_rrect(lnch_x, wm_ny, lnch_w, wm_nh, an_tmp, 1, M3_OUTLINE)
        b.set_vars([(lnch_py, wm_ny), (lnch_ph, wm_nh)])

    with b.def_proc(
        "wm_draw_win_live",
        ["slot", "vx", "vy", "vw", "vh", "vr"],
        warp=True,
        comment="Draw window with live clipped app content at animated/morphed rect.",
    ) as (draw_win_live_proc, args):
        slot, vx, vy, vw, vh, vr = args
        with b.if_((vw <= 1).or_(vh <= 1)):
            b.stop_this_script()
        b.set_var(an_tmp, vr)
        b.min_to(an_tmp, an_tmp, vw * 0.5)
        b.min_to(an_tmp, an_tmp, vh * 0.5)
        b.max_to(an_tmp, 0, an_tmp)
        with b.if_else(state.win_id[slot].eq(state.wm_focus_id)) as (lf_y, lf_n):
            with lf_y:
                b.set_vars(
                    [
                        (wm_foc_f, 1),
                        (wm_bcol, M3_FOCUS_OUTLINE),
                        (wm_hcol, M3_SURF_HIGH),
                        (wm_tcol, M3_ON_SURFACE),
                    ]
                )
            with lf_n:
                b.set_vars(
                    [
                        (wm_foc_f, 0),
                        (wm_bcol, M3_OUTLINE_VAR),
                        (wm_hcol, M3_SURF_DEFAULT),
                        (wm_tcol, M3_ON_SURFACE_VAR),
                    ]
                )

        # Collapsing/emerging capsule when vh <= DESK_HDR_H or vw <= 2*DESK_BORDER + 4 (no text/buttons/client)
        with b.if_((vh <= DESK_HDR_H).or_(vw <= DESK_BORDER * 2 + 4)):
            with b.if_((vh > 4).and_(an_tmp > 0.5).and_(wm_foc_f.eq(1))):
                dl.fill_rrect(
                    vx + DESK_SHADOW_DX,
                    vy + DESK_SHADOW_DY,
                    vw,
                    vh,
                    an_tmp,
                    M3_SURFACE_DIM,
                )
            dl.fill_rrect(vx, vy, vw, vh, an_tmp, wm_hcol)
            dl.stroke_rrect(vx, vy, vw, vh, an_tmp, 1, wm_bcol)
            b.stop_this_script()

        with b.if_else(an_tmp > 0.5) as (sh_rnd, sh_sq):
            with sh_rnd:
                with b.if_(wm_foc_f.eq(1)):
                    dl.fill_rrect(
                        vx + DESK_SHADOW_DX,
                        vy + DESK_SHADOW_DY,
                        vw,
                        vh,
                        an_tmp,
                        M3_SURFACE_DIM,
                    )
                dl.fill_rrect(vx, vy, vw, vh, an_tmp, M3_SURF_LOW)
                dl.fill_rrect(vx, vy, vw, DESK_HDR_H, an_tmp, wm_hcol)
                dl.fill_rect(vx, vy + DESK_HDR_H - an_tmp, vw, an_tmp, wm_hcol)
            with sh_sq:
                dl.fill_rect(vx, vy, vw, vh, M3_SURF_LOW)
                dl.fill_rect(vx, vy, vw, DESK_HDR_H, wm_hcol)
        dl.line(vx + 2, vy + DESK_HDR_H, vx + vw - 2, vy + DESK_HDR_H, 1, M3_OUTLINE_VAR)

        # Clipped header contents (icon, title, and buttons hide gracefully on narrow vw)
        dl.clip_push(vx + 2, vy + 2, vw - 4, DESK_HDR_H - 4)
        with b.if_(vw > 24):
            b.call(icon_for_proc, state.win_app[slot], state.win_title[slot])
            with b.if_else(wm_foc_f.eq(1)) as (ld_y, ld_n):
                with ld_y:
                    dl.icon(wm_icon_id, vx + 7, vy + 7, 10, M3_PRIMARY)
                with ld_n:
                    dl.icon(wm_icon_id, vx + 7, vy + 7, 10, M3_ON_SURFACE_VAR)
        with b.if_(vw > 76):
            with b.if_else(vw >= 118) as (tw_btns, tw_nobtns):
                with tw_btns:
                    dl.clip_push(vx + 20, vy + 2, vw - 92, DESK_HDR_H - 4)
                with tw_nobtns:
                    dl.clip_push(vx + 20, vy + 2, vw - 26, DESK_HDR_H - 4)
            dl.text(state.win_title[slot], vx + 21, vy + 7, 10, wm_tcol, 1)
            dl.clip_pop()
        with b.if_(vw >= 118):
            with b.if_else(wm_foc_f.eq(1)) as (lbf_y, lbf_n):
                with lbf_y:
                    b.set_vars([(wm_btn_c, M3_SURF_HIGHEST), (wm_tcol, M3_ON_SURFACE)])
                with lbf_n:
                    b.set_vars([(wm_btn_c, M3_SURF_HIGH), (wm_tcol, M3_MUTED)])
            dl.fill_rrect(vx + vw - 68, vy + 4, 18, 16, 8, wm_btn_c)
            dl.line(vx + vw - 63, vy + 12, vx + vw - 55, vy + 12, 1.4, wm_tcol)
            dl.fill_rrect(vx + vw - 46, vy + 4, 18, 16, 8, wm_btn_c)
            with b.if_else(state.win_max[slot].eq(0)) as (lic_max, lic_res):
                with lic_max:
                    dl.stroke_rect(vx + vw - 41, vy + 8, 8, 8, 1.3, wm_tcol)
                with lic_res:
                    dl.stroke_rect(vx + vw - 39, vy + 8, 6, 6, 1.2, M3_ON_SURFACE_VAR)
                    dl.fill_rect(vx + vw - 41, vy + 10, 6, 6, wm_btn_c)
                    dl.stroke_rect(vx + vw - 41, vy + 10, 6, 6, 1.2, wm_tcol)
            with b.if_else(wm_foc_f.eq(1)) as (lcf_y, lcf_n):
                with lcf_y:
                    b.set_vars([(wm_btn_c, M3_TERTIARY_CONT), (wm_tcol, M3_TERTIARY)])
                with lcf_n:
                    b.set_vars([(wm_btn_c, M3_SURF_HIGH), (wm_tcol, M3_MUTED)])
            dl.fill_rrect(vx + vw - 24, vy + 4, 18, 16, 8, wm_btn_c)
            dl.line(vx + vw - 18, vy + 9, vx + vw - 12, vy + 15, 1.4, wm_tcol)
            dl.line(vx + vw - 12, vy + 9, vx + vw - 18, vy + 15, 1.4, wm_tcol)
        dl.clip_pop()

        # Live clipped client content (keeps logical win_cw/win_ch intact during Open/Close/Min)
        with b.if_else(state.win_max[slot].eq(0)) as (cb_y, cb_n):
            with cb_y:
                b.set_vars([(wa_cb, DESK_BORDER), (wa_cp, DESK_BOTTOM_PAD)])
            with cb_n:
                b.set_vars([(wa_cb, 0), (wa_cp, 0)])
        b.set_vars(
            [
                (wa_vcx, vx + wa_cb),
                (wa_vcy, vy + DESK_HDR_H),
                (wa_vcw, vw - 2 * wa_cb),
                (wa_vch, vh - DESK_HDR_H - wa_cp),
            ]
        )
        with b.if_((wa_vcw > 1).and_(wa_vch > 1)):
            b.set_vars(
                [
                    (state.vp_x, wa_vcx),
                    (state.vp_y, wa_vcy),
                    (state.vp_w, state.win_cw[slot]),
                    (state.vp_h, state.win_ch[slot]),
                    (state.vp_app, state.win_app[slot]),
                    (state.vp_focused, wm_foc_f),
                    (state.vp_dirty, DIRTY_FULL),
                ]
            )
            dl.clip_push(wa_vcx, wa_vcy, wa_vcw, wa_vch)
            b.broadcast_and_wait("app:draw")
            dl.clip_pop()

        with b.if_else(an_tmp > 0.5) as (fr_r, fr_s):
            with fr_r:
                dl.stroke_rrect(vx, vy, vw, vh, an_tmp, 1, wm_bcol)
                with b.if_((vw >= 48).and_(vh >= 36)):
                    dl.line(vx + vw - 8, vy + vh - 3, vx + vw - 3, vy + vh - 8, 1, M3_OUTLINE)
                    dl.line(vx + vw - 5, vy + vh - 3, vx + vw - 3, vy + vh - 5, 1, M3_OUTLINE)
            with fr_s:
                dl.stroke_rect(vx, vy, vw, vh, 1, M3_OUTLINE_VAR)

    with b.def_proc("wm_draw_window", ["slot", "dirty_mode"], warp=True) as (
        draw_win_proc,
        args,
    ):
        slot, dirty_mode = args
        with b.if_else(state.win_id[slot].eq(state.wm_focus_id)) as (wf_yes, wf_no):
            with wf_yes:
                b.set_vars(
                    [
                        (wm_foc_f, 1),
                        (wm_bcol, M3_FOCUS_OUTLINE),
                        (wm_hcol, M3_SURF_HIGH),
                        (wm_tcol, M3_ON_SURFACE),
                    ]
                )
            with wf_no:
                b.set_vars(
                    [
                        (wm_foc_f, 0),
                        (wm_bcol, M3_OUTLINE_VAR),
                        (wm_hcol, M3_SURF_DEFAULT),
                        (wm_tcol, M3_ON_SURFACE_VAR),
                    ]
                )

        with b.if_else(state.wm_env.eq("tilewm")) as (ch_tile, ch_desk):
            with ch_tile:
                dl.stroke_rect(
                    state.win_x[slot],
                    state.win_y[slot],
                    state.win_w[slot],
                    state.win_h[slot],
                    TILE_BORDER,
                    wm_bcol,
                )
            with ch_desk:
                with b.if_else(state.win_max[slot].eq(0)) as (w_flt, w_max):
                    with w_flt:
                        with b.if_(wm_foc_f.eq(1)):
                            dl.fill_rrect(
                                state.win_x[slot] + DESK_SHADOW_DX,
                                state.win_y[slot] + DESK_SHADOW_DY,
                                state.win_w[slot],
                                state.win_h[slot],
                                DESK_WIN_R,
                                M3_SURFACE_DIM,
                            )
                        dl.fill_rrect(
                            state.win_x[slot],
                            state.win_y[slot],
                            state.win_w[slot],
                            state.win_h[slot],
                            DESK_WIN_R,
                            M3_SURF_LOW,
                        )
                        dl.fill_rrect(
                            state.win_x[slot],
                            state.win_y[slot],
                            state.win_w[slot],
                            DESK_HDR_H,
                            DESK_WIN_R,
                            wm_hcol,
                        )
                        dl.fill_rect(
                            state.win_x[slot],
                            state.win_y[slot] + DESK_HDR_H - DESK_WIN_R,
                            state.win_w[slot],
                            DESK_WIN_R,
                            wm_hcol,
                        )
                    with w_max:
                        dl.fill_rect(
                            state.win_x[slot],
                            state.win_y[slot],
                            state.win_w[slot],
                            DESK_HDR_H,
                            wm_hcol,
                        )
                dl.line(
                    state.win_x[slot] + 2,
                    state.win_y[slot] + DESK_HDR_H,
                    state.win_x[slot] + state.win_w[slot] - 2,
                    state.win_y[slot] + DESK_HDR_H,
                    1,
                    M3_OUTLINE_VAR,
                )
                b.call(icon_for_proc, state.win_app[slot], state.win_title[slot])
                with b.if_else(wm_foc_f.eq(1)) as (df_y, df_n):
                    with df_y:
                        dl.icon(wm_icon_id, state.win_x[slot] + 7, state.win_y[slot] + 7, 10, M3_PRIMARY)
                    with df_n:
                        dl.icon(wm_icon_id, state.win_x[slot] + 7, state.win_y[slot] + 7, 10, M3_ON_SURFACE_VAR)
                dl.clip_push(
                    state.win_x[slot] + 20,
                    state.win_y[slot] + 2,
                    state.win_w[slot] - 92,
                    DESK_HDR_H - 4,
                )
                dl.text(
                    state.win_title[slot],
                    state.win_x[slot] + 21,
                    state.win_y[slot] + 7,
                    10,
                    wm_tcol,
                    1,
                )
                dl.clip_pop()
                b.call(draw_btns_proc, slot)

        b.call(set_vp_proc, slot)
        b.set_var(state.vp_dirty, dirty_mode)
        dl.clip_push(state.vp_x, state.vp_y, state.vp_w, state.vp_h)
        b.broadcast_and_wait("app:draw")
        dl.clip_pop()
        with b.if_(state.wm_env.eq("desktop")):
            with b.if_else(state.win_max[slot].eq(0)) as (fr_flt, fr_max):
                with fr_flt:
                    dl.stroke_rrect(
                        state.win_x[slot],
                        state.win_y[slot],
                        state.win_w[slot],
                        state.win_h[slot],
                        DESK_WIN_R,
                        1,
                        wm_bcol,
                    )
                    dl.line(
                        state.win_x[slot] + state.win_w[slot] - 8,
                        state.win_y[slot] + state.win_h[slot] - 3,
                        state.win_x[slot] + state.win_w[slot] - 3,
                        state.win_y[slot] + state.win_h[slot] - 8,
                        1,
                        M3_OUTLINE,
                    )
                    dl.line(
                        state.win_x[slot] + state.win_w[slot] - 5,
                        state.win_y[slot] + state.win_h[slot] - 3,
                        state.win_x[slot] + state.win_w[slot] - 3,
                        state.win_y[slot] + state.win_h[slot] - 5,
                        1,
                        M3_OUTLINE,
                    )
                with fr_max:
                    dl.stroke_rect(
                        state.win_x[slot],
                        state.win_y[slot],
                        state.win_w[slot],
                        state.win_h[slot],
                        1,
                        M3_OUTLINE_VAR,
                    )

    with b.def_proc("wm_draw_bar", [], warp=True) as (draw_bar_proc, _):
        with b.if_else(state.wm_env.eq("tilewm")) as (tb_tile, tb_desk):
            with tb_tile:
                dl.fill_rect(0, 0, SCREEN_W, TILE_BAR_H, M3_SURF_DEFAULT)
                dl.line(0, TILE_BAR_H, SCREEN_W, TILE_BAR_H, 1, M3_OUTLINE_VAR)
                dl.text("tilewm", 8, 7, 10, M3_PRIMARY, 1)
                dl.fill_rrect(58, 4, 48, 16, 8, M3_SURF_HIGHEST)
                dl.text("+Term", 63, 7, 10, M3_ON_SURFACE, 1)
                dl.fill_rrect(110, 4, 52, 16, 8, M3_SURF_HIGHEST)
                dl.text("+Files", 115, 7, 10, M3_ON_SURFACE, 1)
                dl.fill_rrect(166, 4, 46, 16, 8, M3_SURF_HIGHEST)
                dl.text("+Edit", 171, 7, 10, M3_ON_SURFACE, 1)
                dl.fill_rrect(216, 4, 38, 16, 8, M3_SURF_HIGHEST)
                dl.text("TTY", 224, 7, 10, M3_ON_SURFACE_VAR, 1)

                with b.if_else(wm_prefix.eq(1)) as (pref_on, pref_off):
                    with pref_on:
                        dl.fill_rrect(260, 4, 302, 16, 8, COL_WM_PREFIX_BG)
                        dl.text(
                            "[`] t:term f:files e:edit n:next c:close q:tty",
                            266,
                            7,
                            8,
                            COL_WM_PREFIX_FG,
                            1,
                        )
                    with pref_off:
                        dl.text("`:cmd  ~:tty", 264, 7, 9, M3_MUTED, 1)

                dl.fill_rrect(566, 4, 66, 16, 8, M3_SECONDARY_CONT)
                dl.text(join("FPS ", state.os_fps), 574, 7, 10, M3_SECONDARY, 1)
                dl.sc_mark_fps()

            with tb_desk:
                by = SCREEN_H - DESK_DOCK_MB - DESK_DOCK_H
                dl.fill_rrect(DESK_DOCK_X, by + 2, DESK_DOCK_W, DESK_DOCK_H, DESK_DOCK_R, M3_SURFACE_DIM)
                dl.fill_rrect(DESK_DOCK_X, by, DESK_DOCK_W, DESK_DOCK_H, DESK_DOCK_R, M3_SURF_DEFAULT)
                dl.stroke_rrect(DESK_DOCK_X, by, DESK_DOCK_W, DESK_DOCK_H, DESK_DOCK_R, 1, M3_OUTLINE_VAR)

                # Apps expressive primary pill
                with b.if_else((lnch_open.eq(1)).or_(wm_hover_id.eq(1))) as (ap_hi, ap_lo):
                    with ap_hi:
                        b.set_var(wm_btn_c, M3_PRIMARY_HOVER)
                    with ap_lo:
                        b.set_var(wm_btn_c, M3_PRIMARY)
                dl.fill_rrect(DESK_DOCK_X + 6, by + 4, 64, 20, 10, wm_btn_c)
                dl.fill_rect(DESK_DOCK_X + 14, by + 10, 3, 3, M3_ON_PRIMARY)
                dl.fill_rect(DESK_DOCK_X + 18, by + 10, 3, 3, M3_ON_PRIMARY)
                dl.fill_rect(DESK_DOCK_X + 14, by + 14, 3, 3, M3_ON_PRIMARY)
                dl.fill_rect(DESK_DOCK_X + 18, by + 14, 3, 3, M3_ON_PRIMARY)
                dl.text("Apps", DESK_DOCK_X + 26, by + 9, 10, M3_ON_PRIMARY, 1)

                # Center open window pills in stable DOCK_IDS order + sliding lavender active pill
                b.set_vars([(wm_n, dock_ids.length()), (wm_i, 1)])
                with b.if_(wm_n > 0):
                    b.set_var(wm_tw, floor(412 / wm_n) - 4)
                    b.clamp_var(wm_tw, 44, 80)
                    with b.repeat_until(wm_i > wm_n):
                        b.set_var(wm_nx, 90 + (wm_i - 1) * (wm_tw + 4))
                        b.set_var(wm_slot, state.win_id.item_num(dock_ids[wm_i]))
                        with b.if_else((wm_slot > 0).and_(state.win_min[wm_slot].eq(1))) as (dk_min_bg, dk_vis_bg):
                            with dk_min_bg:
                                with b.if_else(wm_hover_id.eq(10 + wm_i)) as (mh_y, mh_n):
                                    with mh_y:
                                        b.set_var(wm_btn_c, M3_SURF_HIGH)
                                    with mh_n:
                                        b.set_var(wm_btn_c, M3_SURF_LOW)
                                dl.fill_rrect(wm_nx, by + 4, wm_tw, 20, 10, wm_btn_c)
                                dl.stroke_rrect(wm_nx, by + 4, wm_tw, 20, 10, 1, M3_OUTLINE_VAR)
                            with dk_vis_bg:
                                with b.if_else(wm_hover_id.eq(10 + wm_i)) as (th_y, th_n):
                                    with th_y:
                                        b.set_var(wm_btn_c, M3_SURF_HOVER)
                                    with th_n:
                                        b.set_var(wm_btn_c, M3_SURF_HIGHEST)
                                dl.fill_rrect(wm_nx, by + 4, wm_tw, 20, 10, wm_btn_c)
                        b.change_var(wm_i, 1)

                    with b.if_(dk_has_pill.eq(1)):
                        dl.clip_push(88, by + 2, 418, 24)
                        dl.fill_rrect(dk_cx, by + 4, dk_cw, 20, 10, M3_PRIMARY_CONT)
                        dl.stroke_rrect(dk_cx, by + 4, dk_cw, 20, 10, 1, M3_PRIMARY)
                        dl.clip_pop()

                    b.set_var(wm_i, 1)
                    with b.repeat_until(wm_i > wm_n):
                        b.set_var(wm_nx, 90 + (wm_i - 1) * (wm_tw + 4))
                        b.set_var(wm_slot, state.win_id.item_num(dock_ids[wm_i]))
                        with b.if_(wm_slot > 0):
                            b.call(icon_for_proc, state.win_app[wm_slot], state.win_title[wm_slot])
                            with b.if_else(state.win_min[wm_slot].eq(1)) as (tf_min, tf_vis):
                                with tf_min:
                                    dl.icon(wm_icon_id, wm_nx + 5, by + 9, 10, M3_MUTED)
                                    dl.clip_push(wm_nx + 17, by + 5, wm_tw - 21, 18)
                                    dl.text(state.win_title[wm_slot], wm_nx + 18, by + 8, 10, M3_MUTED, 1)
                                    dl.clip_pop()
                                    dl.line(
                                        wm_nx + wm_tw * 0.5 - 6,
                                        by + 21,
                                        wm_nx + wm_tw * 0.5 + 6,
                                        by + 21,
                                        1,
                                        M3_OUTLINE,
                                    )
                                with tf_vis:
                                    with b.if_else(dock_ids[wm_i].eq(state.wm_focus_id)) as (tf_y, tf_n):
                                        with tf_y:
                                            dl.icon(wm_icon_id, wm_nx + 5, by + 9, 10, M3_PRIMARY)
                                            dl.clip_push(wm_nx + 17, by + 5, wm_tw - 21, 18)
                                            dl.text(state.win_title[wm_slot], wm_nx + 18, by + 9, 10, M3_ON_PRIMARY_CONT, 1)
                                            dl.clip_pop()
                                        with tf_n:
                                            dl.icon(wm_icon_id, wm_nx + 5, by + 9, 10, M3_ON_SURFACE_VAR)
                                            dl.clip_push(wm_nx + 17, by + 5, wm_tw - 21, 18)
                                            dl.text(state.win_title[wm_slot], wm_nx + 18, by + 9, 10, M3_ON_SURFACE_VAR, 1)
                                            dl.clip_pop()
                        b.change_var(wm_i, 1)

                # Right system pills: TTY & FPS
                with b.if_else(wm_hover_id.eq(2)) as (tty_h, tty_n):
                    with tty_h:
                        b.set_var(wm_btn_c, M3_SURF_HOVER)
                    with tty_n:
                        b.set_var(wm_btn_c, M3_SURF_HIGHEST)
                dl.fill_rrect(510, by + 4, 40, 20, 10, wm_btn_c)
                dl.text("TTY", 519, by + 9, 10, M3_ON_SURFACE_VAR, 1)

                dl.fill_rrect(554, by + 4, 66, 20, 10, M3_SECONDARY_CONT)
                dl.text(join("FPS ", state.os_fps), 564, by + 9, 10, M3_SECONDARY, 1)
                dl.sc_mark_fps()

    with b.def_proc("wm_draw_fps_badge", [], warp=True) as (draw_fps_proc, _):
        with b.if_else(state.wm_env.eq("tilewm")) as (ft_tile, ft_desk):
            with ft_tile:
                dl.fill_rrect(566, 4, 66, 16, 8, M3_SECONDARY_CONT)
                dl.text(join("FPS ", state.os_fps), 574, 7, 10, M3_SECONDARY, 1)
            with ft_desk:
                by = SCREEN_H - DESK_DOCK_MB - DESK_DOCK_H
                dl.fill_rrect(554, by + 4, 66, 20, 10, M3_SECONDARY_CONT)
                dl.text(join("FPS ", state.os_fps), 564, by + 9, 10, M3_SECONDARY, 1)
        dl.sc_patch_fps(join("FPS ", state.os_fps))

    with b.def_proc("wm_anim_step", [], warp=True) as (anim_step_proc, _):
        b.set_vars([(an_busy, 0), (an_now, timer())])

        with b.if_(wa_kind > 0):
            b.set_vars([(an_busy, 1), (wm_slot, state.win_id.item_num(wa_win_id))])
            b.set_var(an_t, (an_now - wa_t0) / wa_dur)
            with b.if_else((an_t >= 1).or_(wm_slot <= 0)) as (wa_done, wa_run):
                with wa_done:
                    b.call(finish_wa_proc)
                with wa_run:
                    with b.if_else((wa_kind.eq(1)).or_(wa_kind.eq(5))) as (wa_op, wa_mc):
                        with wa_op:
                            b.call(ease_emph_proc, an_t, 2)
                        with wa_mc:
                            with b.if_else(wa_kind.eq(2)) as (wa_mp, wa_cl):
                                with wa_mp:
                                    b.call(ease_emph_proc, an_t, 0)
                                with wa_cl:
                                    b.call(ease_emph_proc, an_t, 1)
                    b.set_vars(
                        [
                            (wa_cx, wa_sx + (wa_tx - wa_sx) * an_e),
                            (wa_cy, wa_sy + (wa_ty - wa_sy) * an_e),
                            (wa_cw, wa_sw + (wa_tw - wa_sw) * an_e),
                            (wa_ch, wa_sh + (wa_th - wa_sh) * an_e),
                            (wa_cr, wa_sr + (wa_er - wa_sr) * an_e),
                        ]
                    )
                    b.max_to(wa_cw, 0, wa_cw)
                    b.max_to(wa_ch, 0, wa_ch)
                    b.max_to(wa_cr, 0, wa_cr)
                    with b.if_(wa_kind.eq(2)):
                        b.max_to(wa_cw, DESK_MIN_W, wa_cw)
                        b.max_to(wa_ch, DESK_MIN_H, wa_ch)
                        b.replace_item(state.win_x, wm_slot, wa_cx)
                        b.replace_item(state.win_y, wm_slot, wa_cy)
                        b.replace_item(state.win_w, wm_slot, wa_cw)
                        b.replace_item(state.win_h, wm_slot, wa_ch)
                        with b.if_else(state.win_max[wm_slot].eq(0)) as (mc_r, mc_s):
                            with mc_r:
                                b.replace_item(state.win_cx, wm_slot, wa_cx + DESK_BORDER)
                                b.replace_item(state.win_cy, wm_slot, wa_cy + DESK_HDR_H)
                                b.replace_item(state.win_cw, wm_slot, wa_cw - 2 * DESK_BORDER)
                                b.replace_item(state.win_ch, wm_slot, wa_ch - DESK_HDR_H - DESK_BOTTOM_PAD)
                            with mc_s:
                                b.replace_item(state.win_cx, wm_slot, wa_cx)
                                b.replace_item(state.win_cy, wm_slot, wa_cy + DESK_HDR_H)
                                b.replace_item(state.win_cw, wm_slot, wa_cw)
                                b.replace_item(state.win_ch, wm_slot, wa_ch - DESK_HDR_H)

        with b.if_else((lnch_anim.eq(1)).or_(lnch_anim.eq(2))) as (la_run, la_fin):
            with la_run:
                b.set_var(an_busy, 1)
                with b.if_else(lnch_anim.eq(1)) as (la_op, la_cl):
                    with la_op:
                        b.set_var(an_t, (an_now - lnch_t0) / ANIM_LNCH_OPEN_DUR)
                        with b.if_else(an_t >= 1) as (lao_d, lao_s):
                            with lao_d:
                                b.set_vars(
                                    [
                                        (lnch_ch, lnch_h),
                                        (lnch_coff, 0),
                                        (lnch_cy, lnch_y),
                                        (lnch_anim, 4),
                                    ]
                                )
                            with lao_s:
                                b.call(ease_emph_proc, an_t, 0)
                                b.set_vars(
                                    [
                                        (lnch_ch, lnch_sh + (lnch_h - lnch_sh) * an_e),
                                        (lnch_coff, lnch_soff + (0 - lnch_soff) * an_e),
                                    ]
                                )
                                b.max_to(lnch_ch, 0, lnch_ch)
                                b.set_var(lnch_cy, lnch_y + (lnch_h - lnch_ch) + lnch_coff)
                    with la_cl:
                        b.set_var(an_t, (an_now - lnch_t0) / ANIM_LNCH_CLOSE_DUR)
                        with b.if_else(an_t >= 1) as (lac_d, lac_s):
                            with lac_d:
                                b.set_vars(
                                    [
                                        (lnch_ch, ANIM_LNCH_MIN_H),
                                        (lnch_coff, ANIM_LNCH_OFF_Y),
                                        (lnch_cy, lnch_y + (lnch_h - ANIM_LNCH_MIN_H) + ANIM_LNCH_OFF_Y),
                                        (lnch_anim, 3),
                                    ]
                                )
                            with lac_s:
                                b.call(ease_emph_proc, an_t, 1)
                                b.set_vars(
                                    [
                                        (lnch_ch, lnch_sh + (ANIM_LNCH_MIN_H - lnch_sh) * an_e),
                                        (lnch_coff, lnch_soff + (ANIM_LNCH_OFF_Y - lnch_soff) * an_e),
                                    ]
                                )
                                b.max_to(lnch_ch, 0, lnch_ch)
                                b.set_var(lnch_cy, lnch_y + (lnch_h - lnch_ch) + lnch_coff)
            with la_fin:
                with b.if_((lnch_anim.eq(3)).or_(lnch_anim.eq(4))):
                    b.set_var(an_busy, 1)

        with b.if_else(lh_active.eq(1)) as (lh_run, lh_fin):
            with lh_run:
                b.set_vars([(an_busy, 1), (an_t, (an_now - lh_t0) / ANIM_LNCH_HOV_DUR)])
                with b.if_else(an_t >= 1) as (lhd, lhs):
                    with lhd:
                        b.set_vars([(lh_cy, lh_ey), (lh_active, 2)])
                    with lhs:
                        b.call(ease_emph_proc, an_t, 0)
                        b.set_var(lh_cy, lh_sy + (lh_ey - lh_sy) * an_e)
            with lh_fin:
                with b.if_(lh_active.eq(2)):
                    b.set_var(an_busy, 1)

        with b.if_else(dk_active.eq(1)) as (dk_run, dk_fin):
            with dk_run:
                b.set_vars([(an_busy, 1), (an_t, (an_now - dk_t0) / ANIM_DOCK_DUR)])
                with b.if_else(an_t >= 1) as (dkd, dks):
                    with dkd:
                        b.set_vars([(dk_cx, dk_ex), (dk_cw, dk_ew), (dk_active, 2)])
                    with dks:
                        b.call(ease_emph_proc, an_t, 0)
                        b.set_vars(
                            [
                                (dk_cx, dk_sx + (dk_ex - dk_sx) * an_e),
                                (dk_cw, dk_sw + (dk_ew - dk_sw) * an_e),
                            ]
                        )
                        b.max_to(dk_cw, 24, dk_cw)
            with dk_fin:
                with b.if_(dk_active.eq(2)):
                    b.set_var(an_busy, 1)

        with b.if_else((exp_anim.eq(1)).or_(exp_anim.eq(2))) as (ex_run, ex_fin):
            with ex_run:
                b.set_var(an_busy, 1)
                with b.if_else(exp_anim.eq(1)) as (ex_dur_o, ex_dur_c):
                    with ex_dur_o:
                        b.set_var(an_t, (an_now - exp_t0) / ANIM_EXP_DUR)
                    with ex_dur_c:
                        b.set_var(an_t, (an_now - exp_t0) / ANIM_EXP_CLOSE_DUR)
                with b.if_else(an_t >= 1) as (exd, exs):
                    with exd:
                        b.set_var(exp_cy, exp_ey)
                        with b.if_else(exp_anim.eq(1)) as (ex1, ex2):
                            with ex1:
                                b.set_var(exp_anim, 4)
                            with ex2:
                                b.set_var(exp_anim, 3)
                    with exs:
                        with b.if_else(exp_anim.eq(1)) as (ex_eo, ex_ec):
                            with ex_eo:
                                b.call(ease_emph_proc, an_t, 0)
                            with ex_ec:
                                b.call(ease_emph_proc, an_t, 1)
                        b.set_var(exp_cy, exp_sy + (exp_ey - exp_sy) * an_e)
            with ex_fin:
                with b.if_((exp_anim.eq(3)).or_(exp_anim.eq(4))):
                    b.set_var(an_busy, 1)

    with b.def_proc("wm_draw", [], warp=True) as (wm_draw_proc, _):
        with b.if_(state.os_mode.ne("gui")):
            b.stop_this_script()

        with b.if_((state.wm_env.eq("desktop")).and_(drag_active.eq(0)).and_(resize_active.eq(0))):
            b.call(anim_step_proc)

        # 1. Drag-start snapshot: cache wallpaper + dock + non-dragged windows (NOT window N)
        with b.if_(drag_start_snap.eq(1)):
            dl.clear(-1)
            dl.sc_reset()
            b.call(draw_wall_proc)
            b.set_vars([(wm_n, state.win_id.length()), (wm_i, 1)])
            with b.repeat_until(wm_i >= wm_n):
                with b.if_(state.win_min[wm_i].eq(0)):
                    b.call(draw_win_proc, wm_i, DIRTY_FULL)
                b.change_var(wm_i, 1)
            b.call(draw_bar_proc)
            dl.sc_stop()
            b.call(draw_exp_proc)
            with b.if_(wm_n > 0):
                b.call(draw_win_proc, wm_n, DIRTY_FULL)
            b.set_vars(
                [
                    (drag_start_snap, 0),
                    (wm_full_dirty, 0),
                    (wm_bar_dirty, 0),
                    (wm_fps_dirty, 0),
                    (wm_hover_dirty, 0),
                    (state.app_dirty_term, 0),
                    (state.app_dirty_files, 0),
                    (state.app_dirty_edit, 0),
                    (state.os_fps_changed, 0),
                ]
            )
            b.set_var(wm_pid, 1)
            with b.repeat(VM_MAX_GUI_PROCS):
                b.replace_item(state.proc_dirty, wm_pid + 1, 0)
                b.change_var(wm_pid, 1)
            b.stop_this_script()

        # 2. Active drag frame: restore only revealed strips (DESK_DMG_PAD=8px margin) + redraw window N
        with b.if_(drag_active.eq(1)):
            b.set_var(wm_n, state.win_id.length())
            with b.if_(wm_n > 0):
                b.set_vars(
                    [
                        (wm_nx, state.win_x[wm_n]),
                        (wm_ny, state.win_y[wm_n]),
                        (wm_nw, state.win_w[wm_n]),
                        (wm_nh, state.win_h[wm_n]),
                        (wm_top_app, state.win_app[wm_n]),
                        (drag_top_dirty, 0),
                    ]
                )
                with b.if_((wm_top_app.eq("term")).and_(state.app_dirty_term > 0)):
                    b.set_var(drag_top_dirty, 1)
                with b.if_((wm_top_app.eq("files")).and_(state.app_dirty_files > 0)):
                    b.set_var(drag_top_dirty, 1)
                with b.if_((wm_top_app.eq("edit")).and_(state.app_dirty_edit > 0)):
                    b.set_var(drag_top_dirty, 1)
                with b.if_(letter_of(1, wm_top_app).eq("a")):
                    b.set_var(wm_pid, letter_of(4, wm_top_app) + 0)
                    with b.if_((wm_pid >= 1).and_(wm_pid <= VM_MAX_GUI_PROCS)):
                        with b.if_(state.proc_dirty[wm_pid + 1] > 0):
                            b.set_var(drag_top_dirty, 1)

                with b.if_(
                    (wm_nx.eq(drag_old_x))
                    .and_(wm_ny.eq(drag_old_y))
                    .and_(wm_fps_dirty.eq(0))
                    .and_(drag_top_dirty.eq(0))
                ):
                    b.stop_this_script()
                pad = DESK_DMG_PAD
                with b.if_(wm_ny > drag_old_y):
                    dl.damage_replay(drag_old_x - pad, drag_old_y - pad, wm_nw + pad * 2, wm_ny - drag_old_y + pad * 2)
                with b.if_(wm_ny < drag_old_y):
                    dl.damage_replay(
                        drag_old_x - pad, wm_ny + wm_nh - pad, wm_nw + pad * 2, drag_old_y - wm_ny + pad * 2
                    )
                with b.if_(wm_nx > drag_old_x):
                    dl.damage_replay(drag_old_x - pad, drag_old_y - pad, wm_nx - drag_old_x + pad * 2, wm_nh + pad * 2)
                with b.if_(wm_nx < drag_old_x):
                    dl.damage_replay(
                        wm_nx + wm_nw - pad, drag_old_y - pad, drag_old_x - wm_nx + pad * 2, wm_nh + pad * 2
                    )
                with b.if_(wm_fps_dirty.eq(1)):
                    b.call(draw_fps_proc)
                    b.set_vars([(wm_fps_dirty, 0), (state.os_fps_changed, 0)])
                b.call(draw_win_proc, wm_n, DIRTY_FULL)
                b.set_vars([(drag_old_x, wm_nx), (drag_old_y, wm_ny)])
                with b.if_(wm_top_app.eq("term")):
                    b.set_var(state.app_dirty_term, 0)
                with b.if_(wm_top_app.eq("files")):
                    b.set_var(state.app_dirty_files, 0)
                with b.if_(wm_top_app.eq("edit")):
                    b.set_var(state.app_dirty_edit, 0)
                with b.if_(letter_of(1, wm_top_app).eq("a")):
                    b.set_var(wm_pid, letter_of(4, wm_top_app) + 0)
                    with b.if_((wm_pid >= 1).and_(wm_pid <= VM_MAX_GUI_PROCS)):
                        b.replace_item(state.proc_dirty, wm_pid + 1, 0)
            b.stop_this_script()

        # 2b. Active resize frame: restore shrunk strips via damage_replay + redraw window N
        with b.if_(resize_active.eq(1)):
            b.set_var(wm_n, state.win_id.length())
            with b.if_(wm_n > 0):
                b.set_vars(
                    [
                        (wm_nx, state.win_x[wm_n]),
                        (wm_ny, state.win_y[wm_n]),
                        (wm_nw, state.win_w[wm_n]),
                        (wm_nh, state.win_h[wm_n]),
                        (wm_top_app, state.win_app[wm_n]),
                        (drag_top_dirty, 0),
                    ]
                )
                with b.if_((wm_top_app.eq("term")).and_(state.app_dirty_term > 0)):
                    b.set_var(drag_top_dirty, 1)
                with b.if_((wm_top_app.eq("files")).and_(state.app_dirty_files > 0)):
                    b.set_var(drag_top_dirty, 1)
                with b.if_((wm_top_app.eq("edit")).and_(state.app_dirty_edit > 0)):
                    b.set_var(drag_top_dirty, 1)
                with b.if_(letter_of(1, wm_top_app).eq("a")):
                    b.set_var(wm_pid, letter_of(4, wm_top_app) + 0)
                    with b.if_((wm_pid >= 1).and_(wm_pid <= VM_MAX_GUI_PROCS)):
                        with b.if_(state.proc_dirty[wm_pid + 1] > 0):
                            b.set_var(drag_top_dirty, 1)

                with b.if_(
                    (wm_nw.eq(resize_old_w))
                    .and_(wm_nh.eq(resize_old_h))
                    .and_(wm_fps_dirty.eq(0))
                    .and_(drag_top_dirty.eq(0))
                ):
                    b.stop_this_script()

                with b.if_else(wm_nw > resize_old_w) as (rw_gt, rw_le):
                    with rw_gt:
                        b.set_var(wm_rmax_w, wm_nw)
                    with rw_le:
                        b.set_var(wm_rmax_w, resize_old_w)
                with b.if_else(wm_nh > resize_old_h) as (rh_gt, rh_le):
                    with rh_gt:
                        b.set_var(wm_rmax_h, wm_nh)
                    with rh_le:
                        b.set_var(wm_rmax_h, resize_old_h)

                pad = DESK_DMG_PAD
                with b.if_(wm_nw < resize_old_w):
                    dl.damage_replay(
                        wm_nx + wm_nw - pad, wm_ny - pad, resize_old_w - wm_nw + pad * 2, wm_rmax_h + pad * 2
                    )
                with b.if_(wm_nh < resize_old_h):
                    dl.damage_replay(
                        wm_nx - pad, wm_ny + wm_nh - pad, wm_rmax_w + pad * 2, resize_old_h - wm_nh + pad * 2
                    )
                with b.if_(wm_fps_dirty.eq(1)):
                    b.call(draw_fps_proc)
                    b.set_vars([(wm_fps_dirty, 0), (state.os_fps_changed, 0)])
                b.call(draw_win_proc, wm_n, DIRTY_FULL)
                b.set_vars([(resize_old_w, wm_nw), (resize_old_h, wm_nh)])
                with b.if_(wm_top_app.eq("term")):
                    b.set_var(state.app_dirty_term, 0)
                with b.if_(wm_top_app.eq("files")):
                    b.set_var(state.app_dirty_files, 0)
                with b.if_(wm_top_app.eq("edit")):
                    b.set_var(state.app_dirty_edit, 0)
                with b.if_(letter_of(1, wm_top_app).eq("a")):
                    b.set_var(wm_pid, letter_of(4, wm_top_app) + 0)
                    with b.if_((wm_pid >= 1).and_(wm_pid <= VM_MAX_GUI_PROCS)):
                        b.replace_item(state.proc_dirty, wm_pid + 1, 0)
            b.stop_this_script()

        # Scan process dirty flags once (pause redraws for minimized windows)
        b.set_vars([(wm_any_full, 0), (wm_any_dirty, 0), (wm_pid, 1)])
        with b.repeat(VM_MAX_GUI_PROCS):
            b.set_var(wm_pslot, wm_pid + 1)
            with b.if_(state.proc_dirty[wm_pslot] > 0):
                b.set_var(wm_slot, state.win_app.item_num(join("app", wm_pid)))
                with b.if_else((wm_slot > 0).and_(state.win_min[wm_slot].eq(1)).and_((wa_kind.eq(0)).or_(state.win_id[wm_slot].ne(wa_win_id)))) as (p_min, p_vis):
                    with p_min:
                        b.replace_item(state.proc_dirty, wm_pslot, 0)
                    with p_vis:
                        with b.if_(state.proc_dirty[wm_pslot].eq(DIRTY_FULL)):
                            b.set_var(wm_any_full, 1)
                        b.set_var(wm_any_dirty, 1)
            b.change_var(wm_pid, 1)

        # 1b. Window animation snapshot: cache wallpaper + dock + all visible windows EXCEPT wa_win_id
        with b.if_(wa_snap.eq(1)):
            dl.clear(-1)
            dl.sc_reset()
            b.call(draw_wall_proc)
            b.set_vars([(wm_n, state.win_id.length()), (wm_i, 1)])
            with b.repeat_until(wm_i > wm_n):
                with b.if_((state.win_min[wm_i].eq(0)).and_(state.win_id[wm_i].ne(wa_win_id))):
                    b.call(draw_win_proc, wm_i, DIRTY_FULL)
                b.change_var(wm_i, 1)
            b.call(draw_bar_proc)
            dl.sc_stop()
            with b.if_(wa_kind > 0):
                b.set_var(wm_slot, state.win_id.item_num(wa_win_id))
                with b.if_(wm_slot > 0):
                    b.call(draw_win_live_proc, wm_slot, wa_cx, wa_cy, wa_cw, wa_ch, wa_cr)
                    b.set_vars([(wa_px, wa_cx), (wa_py, wa_cy), (wa_pw, wa_cw), (wa_ph, wa_ch)])
            with b.if_((lnch_open.eq(1)).or_(lnch_anim.eq(1)).or_(lnch_anim.eq(2)).or_(lnch_anim.eq(4))):
                b.call(draw_lnch_proc)
            b.call(draw_exp_proc)
            b.set_vars(
                [
                    (wa_snap, 0),
                    (wm_full_dirty, 0),
                    (wm_bar_dirty, 0),
                    (wm_fps_dirty, 0),
                    (wm_hover_dirty, 0),
                    (state.app_dirty_term, 0),
                    (state.app_dirty_files, 0),
                    (state.app_dirty_edit, 0),
                    (state.os_fps_changed, 0),
                ]
            )
            b.set_var(wm_pid, 1)
            with b.repeat(VM_MAX_GUI_PROCS):
                b.replace_item(state.proc_dirty, wm_pid + 1, 0)
                b.change_var(wm_pid, 1)
            b.stop_this_script()

        # 3. Full scene redraw (also rebuilds SC_* cleanly)
        with b.if_(
            (wm_full_dirty.eq(1))
            .or_(wm_bar_dirty.eq(1))
            .or_(state.app_dirty_term.eq(DIRTY_FULL))
            .or_(state.app_dirty_files.eq(DIRTY_FULL))
            .or_(state.app_dirty_edit.eq(DIRTY_FULL))
            .or_(wm_any_full.eq(1))
        ):
            dl.clear(-1)
            dl.sc_reset()
            b.call(draw_wall_proc)
            b.set_vars([(wm_n, state.win_id.length()), (wm_i, 1)])
            with b.if_else(wm_n.eq(0)) as (no_wins, has_wins):
                with no_wins:
                    dl.text(
                        "No windows open. Click Apps below",
                        196,
                        164,
                        11,
                        M3_MUTED,
                        1,
                    )
                with has_wins:
                    with b.repeat_until(wm_i > wm_n):
                        with b.if_((state.win_min[wm_i].eq(0)).and_((wa_kind.eq(0)).or_(state.win_id[wm_i].ne(wa_win_id)))):
                            b.call(draw_win_proc, wm_i, DIRTY_FULL)
                        b.change_var(wm_i, 1)
            b.call(draw_bar_proc)
            dl.sc_stop()
            with b.if_(wa_kind > 0):
                b.set_var(wm_slot, state.win_id.item_num(wa_win_id))
                with b.if_(wm_slot > 0):
                    b.call(draw_win_live_proc, wm_slot, wa_cx, wa_cy, wa_cw, wa_ch, wa_cr)
                    b.set_vars([(wa_px, wa_cx), (wa_py, wa_cy), (wa_pw, wa_cw), (wa_ph, wa_ch)])
            with b.if_((lnch_open.eq(1)).or_(lnch_anim.eq(1)).or_(lnch_anim.eq(2)).or_(lnch_anim.eq(4))):
                b.call(draw_lnch_proc)
            b.call(draw_exp_proc)
            b.set_vars(
                [
                    (wm_full_dirty, 0),
                    (wm_bar_dirty, 0),
                    (wm_fps_dirty, 0),
                    (wm_hover_dirty, 0),
                    (state.app_dirty_term, 0),
                    (state.app_dirty_files, 0),
                    (state.app_dirty_edit, 0),
                    (state.os_fps_changed, 0),
                ]
            )
            with b.if_((lnch_anim.eq(3)).or_(lnch_anim.eq(4))):
                b.set_var(lnch_anim, 0)
            with b.if_(lh_active.eq(2)):
                b.set_var(lh_active, 0)
            with b.if_(dk_active.eq(2)):
                b.set_var(dk_active, 0)
            with b.if_((exp_anim.eq(3)).or_(exp_anim.eq(4))):
                b.set_var(exp_anim, 0)
            b.set_var(wm_pid, 1)
            with b.repeat(VM_MAX_GUI_PROCS):
                b.replace_item(state.proc_dirty, wm_pid + 1, 0)
                b.change_var(wm_pid, 1)
            b.stop_this_script()

        # 4. Idle / fast partial + animation path (zero redraw when idle!)
        with b.if_(
            (an_busy.eq(0))
            .and_(wm_fps_dirty.eq(0))
            .and_(wm_hover_dirty.eq(0))
            .and_(state.app_dirty_term.eq(0))
            .and_(state.app_dirty_files.eq(0))
            .and_(state.app_dirty_edit.eq(0))
            .and_(wm_any_dirty.eq(0))
        ):
            b.stop_this_script()

        b.set_var(an_dock_dmg, 0)
        apad = DESK_DMG_PAD + 2
        with b.if_(wa_kind > 0):
            dl.damage_replay(
                wa_px - apad,
                wa_py - apad,
                wa_pw + apad * 2 + DESK_SHADOW_DX,
                wa_ph + apad * 2 + DESK_SHADOW_DY,
            )
            with b.if_(wa_py + wa_ph + apad + DESK_SHADOW_DY >= 318):
                b.set_var(an_dock_dmg, 1)
        with b.if_(lnch_anim > 0):
            dl.damage_replay(
                lnch_x - apad,
                lnch_py - apad,
                lnch_w + apad * 2 + 2,
                lnch_ph + apad * 2 + 3,
            )
            b.set_var(an_dock_dmg, 1)
        with b.if_(exp_anim > 0):
            dl.damage_replay(140 - apad, exp_py - apad, 360 + apad * 2, 24 + apad * 2)

        with b.if_(state.app_dirty_term.eq(DIRTY_PARTIAL)):
            b.set_var(wm_slot, state.win_app.item_num("term"))
            with b.if_(
                (wm_slot > 0)
                .and_(state.win_min[wm_slot].eq(0))
                .and_(state.win_id[wm_slot].eq(state.wm_focus_id))
                .and_((wa_kind.eq(0)).or_(state.win_id[wm_slot].ne(wa_win_id)))
            ):
                b.call(set_vp_proc, wm_slot)
                b.set_var(state.vp_dirty, DIRTY_PARTIAL)
                dl.clip_push(state.vp_x, state.vp_y, state.vp_w, state.vp_h)
                b.broadcast_and_wait("app:draw")
                dl.clip_pop()
            b.set_var(state.app_dirty_term, 0)

        b.set_var(wm_pid, 1)
        with b.repeat(VM_MAX_GUI_PROCS):
            b.set_var(wm_pslot, wm_pid + 1)
            with b.if_(state.proc_dirty[wm_pslot].eq(DIRTY_PARTIAL)):
                b.set_var(wm_slot, state.win_app.item_num(join("app", wm_pid)))
                b.set_var(wm_n, state.win_id.length())
                with b.if_((wm_slot > 0).and_(state.win_min[wm_slot].eq(0)).and_((wa_kind.eq(0)).or_(state.win_id[wm_slot].ne(wa_win_id)))):
                    with b.if_else((state.wm_env.eq("tilewm")).or_(wm_slot.eq(wm_n))) as (
                        fast_app,
                        z_app,
                    ):
                        with fast_app:
                            b.call(set_vp_proc, wm_slot)
                            b.set_var(state.vp_dirty, DIRTY_PARTIAL)
                            dl.clip_push(state.vp_x, state.vp_y, state.vp_w, state.vp_h)
                            b.broadcast_and_wait("app:draw")
                            dl.clip_pop()
                        with z_app:
                            b.set_var(wm_i, wm_slot)
                            with b.repeat_until(wm_i > wm_n):
                                with b.if_(state.win_min[wm_i].eq(0)):
                                    b.call(draw_win_proc, wm_i, DIRTY_FULL)
                                b.change_var(wm_i, 1)
                b.replace_item(state.proc_dirty, wm_pslot, 0)
            b.change_var(wm_pid, 1)

        with b.if_else((dk_active > 0).or_(wm_hover_dirty.eq(1)).or_(an_dock_dmg.eq(1))) as (
            rd_bar,
            no_bar,
        ):
            with rd_bar:
                b.call(draw_bar_proc)
                b.set_vars([(wm_fps_dirty, 0), (state.os_fps_changed, 0)])
            with no_bar:
                with b.if_(wm_fps_dirty.eq(1)):
                    b.call(draw_fps_proc)
                    b.set_vars([(wm_fps_dirty, 0), (state.os_fps_changed, 0)])

        with b.if_(wm_hover_dirty.eq(2)):
            b.set_var(wm_n, state.win_id.length())
            with b.if_((wm_n > 0).and_(state.win_min[wm_n].eq(0)).and_(state.win_id[wm_n].eq(state.wm_focus_id))):
                b.call(draw_btns_proc, wm_n)

        with b.if_(wa_kind > 0):
            b.set_var(wm_slot, state.win_id.item_num(wa_win_id))
            with b.if_(wm_slot > 0):
                b.call(draw_win_live_proc, wm_slot, wa_cx, wa_cy, wa_cw, wa_ch, wa_cr)
                b.set_vars([(wa_px, wa_cx), (wa_py, wa_cy), (wa_pw, wa_cw), (wa_ph, wa_ch)])

        with b.if_(
            (lnch_anim.eq(1))
            .or_(lnch_anim.eq(2))
            .or_(lnch_anim.eq(4))
            .or_(
                (lnch_open.eq(1))
                .and_(
                    (wm_hover_dirty.eq(3))
                    .or_(lh_active > 0)
                    .or_(wm_any_dirty > 0)
                    .or_(an_dock_dmg.eq(1))
                )
            )
        ):
            b.call(draw_lnch_proc)

        with b.if_(
            (exp_anim.eq(1))
            .or_(exp_anim.eq(2))
            .or_(exp_anim.eq(4))
            .or_((state.exp_active.eq(1)).and_((wm_any_dirty > 0).or_(wa_kind > 0)))
        ):
            b.call(draw_exp_proc)

        b.set_var(wm_hover_dirty, 0)
        with b.if_((lnch_anim.eq(3)).or_(lnch_anim.eq(4))):
            b.set_var(lnch_anim, 0)
        with b.if_(lh_active.eq(2)):
            b.set_var(lh_active, 0)
        with b.if_(dk_active.eq(2)):
            b.set_var(dk_active, 0)
        with b.if_((exp_anim.eq(3)).or_(exp_anim.eq(4))):
            b.set_var(exp_anim, 0)

    with b.when_broadcast_received("os:init_apps"):
        b.hide()
        b.call(anim_reset_proc)
        b.set_vars(
            [
                (wm_next_id, 1),
                (wm_prefix, 0),
                (wm_full_dirty, 0),
                (wm_bar_dirty, 0),
                (wm_fps_dirty, 0),
                (drag_active, 0),
                (drag_start_snap, 0),
                (resize_active, 0),
                (lnch_open, 0),
                (wm_hover_id, 0),
                (wm_hover_dirty, 0),
                (wm_ms_capture, ""),
                (state.wm_ms_busy, 0),
            ]
        )

    with b.when_broadcast_received("wm:cmd"):
        with b.if_(state.wm_req_op.eq("startx")):
            b.delete_all(state.win_id)
            b.delete_all(state.win_app)
            b.delete_all(state.win_title)
            b.delete_all(state.win_x)
            b.delete_all(state.win_y)
            b.delete_all(state.win_w)
            b.delete_all(state.win_h)
            b.delete_all(state.win_cx)
            b.delete_all(state.win_cy)
            b.delete_all(state.win_cw)
            b.delete_all(state.win_ch)
            b.delete_all(state.win_max)
            b.delete_all(state.win_min)
            b.delete_all(state.win_rx)
            b.delete_all(state.win_ry)
            b.delete_all(state.win_rw)
            b.delete_all(state.win_rh)
            b.call(anim_reset_proc)
            b.set_vars(
                [
                    (state.os_mode, "gui"),
                    (state.wm_env, state.wm_req_arg),
                    (wm_prefix, 0),
                    (drag_active, 0),
                    (drag_start_snap, 0),
                    (resize_active, 0),
                    (lnch_open, 0),
                    (wm_hover_id, 0),
                    (wm_hover_dirty, 0),
                    (wm_ms_capture, ""),
                    (state.wm_ms_busy, 0),
                    (wm_full_dirty, 1),
                ]
            )
            b.set_var(wm_pid, 1)
            with b.repeat(VM_MAX_GUI_PROCS):
                b.replace_item(state.proc_active, wm_pid + 1, 0)
                b.replace_item(state.proc_dirty, wm_pid + 1, 0)
                b.change_var(wm_pid, 1)
            b.call(open_app_proc, "term")
        with b.if_(state.wm_req_op.eq("open")):
            b.call(open_app_proc, state.wm_req_arg)
        with b.if_(state.wm_req_op.eq("set_title")):
            b.set_var(wm_slot, state.win_app.item_num(join("app", state.vm_req_pid)))
            with b.if_(wm_slot > 0):
                b.replace_item(state.win_title, wm_slot, state.wm_req_arg)
                b.set_var(wm_full_dirty, 1)
        with b.if_(state.wm_req_op.eq("close_app")):
            b.set_var(wm_slot, state.win_app.item_num(join("app", state.vm_req_pid)))
            with b.if_(wm_slot > 0):
                b.call(close_slot_proc, wm_slot)
        with b.if_(state.wm_req_op.eq("close_edit")):
            b.set_var(wm_slot, state.win_app.item_num("edit"))
            with b.if_(wm_slot > 0):
                b.call(close_slot_proc, wm_slot)
        with b.if_(state.wm_req_op.eq("exit")):
            b.call(exit_tty_proc)
        with b.if_(state.wm_req_op.eq("redraw")):
            b.set_var(wm_full_dirty, 1)
        b.set_var(state.wm_req_op, "")

    with b.when_broadcast_received("os:wm_tick"):
        b.call(wm_tick_proc)

    with b.when_broadcast_received("os:draw"):
        b.call(wm_draw_proc)

    b.auto_layout()
    return sp

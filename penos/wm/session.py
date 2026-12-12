"""Session Manager & Window Environments (tilewm + desktop) with pure Z-order painter rendering."""
from __future__ import annotations

from sb3gen import BlockBuilder, Project, Sprite, abs_, contains, floor, join, letter_of, round_, str_length, timer

from ..config import (
    COL_WM_PREFIX_BG,
    COL_WM_PREFIX_FG,
    DESK_BAR_H,
    DESK_BORDER,
    DESK_BOTTOM_PAD,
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
    ICON_FILE,
    ICON_FILES,
    ICON_GEAR,
    ICON_PAINT,
    ICON_PLUS,
    ICON_PS,
    ICON_TERM,
    ICON_VECTOR,
    KB_CHAR,
    KB_ESCAPE,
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
    THEME_PRESETS,
    TILE_BAR_H,
    TILE_BORDER,
    TILE_GAP,
    VFS_OK,
    VFS_OP_LIST,
    VFS_OP_READ,
    VFS_OP_RESOLVE,
    VFS_OP_WRITE,
    VM_MAX_GUI_PROCS,
)
from ..shell.shell import _emit_vfs_call
from ..state import DisplayListWriter, OSState
from .motion import (
    ANIM_CLOSE_DROP_Y,
    ANIM_CLOSE_DUR,
    ANIM_CLOSE_EXTRA_R,
    ANIM_DOCK_DUR,
    ANIM_DOCK_TOP,
    ANIM_EXP_CLOSE_DUR,
    ANIM_EXP_DUR,
    ANIM_EXP_Y_HIDE,
    ANIM_EXP_Y_SHOW,
    ANIM_LNCH_CLOSE_DUR,
    ANIM_LNCH_HOV_DUR,
    ANIM_LNCH_ITEM_DUR,
    ANIM_LNCH_ITEM_OFF_Y,
    ANIM_LNCH_MIN_H,
    ANIM_LNCH_MIN_REV_DUR,
    ANIM_LNCH_OFF_Y,
    ANIM_LNCH_OPEN_DUR,
    ANIM_LNCH_STAGGER,
    ANIM_MIN_DUR,
    ANIM_MIN_REV_DUR,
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
    drag_off_x = sp.add_var("drag_off_x", 0)
    drag_off_y = sp.add_var("drag_off_y", 0)
    drag_old_x = sp.add_var("drag_old_x", 0)
    drag_old_y = sp.add_var("drag_old_y", 0)
    snap_zone = sp.add_var("snap_zone", 0)
    wm_ms_capture = sp.add_var("wm_ms_capture", "")

    resize_active = sp.add_var("resize_active", 0)
    resize_mode = sp.add_var("resize_mode", 0)
    resize_start_x = sp.add_var("resize_start_x", 0)
    resize_start_y = sp.add_var("resize_start_y", 0)
    resize_orig_w = sp.add_var("resize_orig_w", 0)
    resize_orig_h = sp.add_var("resize_orig_h", 0)
    resize_old_w = sp.add_var("resize_old_w", 0)
    resize_old_h = sp.add_var("resize_old_h", 0)

    wm_i = sp.add_var("wm_i", 0)
    wm_j = sp.add_var("wm_j", 0)
    wm_n = sp.add_var("wm_n", 0)
    wm_occ_n = sp.add_var("wm_occ_n", 0)
    wm_occluded = sp.add_var("wm_occluded", 0)
    wm_overlap = sp.add_var("wm_overlap", 0)
    wm_need_full = sp.add_var("wm_need_full", 0)
    wm_occ_x0 = sp.add_var("wm_occ_x0", 0)
    wm_occ_y0 = sp.add_var("wm_occ_y0", 0)
    wm_occ_x1 = sp.add_var("wm_occ_x1", 0)
    wm_occ_y1 = sp.add_var("wm_occ_y1", 0)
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
    lnch_icons = sp.add_list("LNCH_ICONS")
    app_reg_bin = sp.add_list("APP_REG_BIN")
    app_reg_name = sp.add_list("APP_REG_NAME")
    app_reg_icon = sp.add_list("APP_REG_ICON")
    ar_raw = sp.add_var("ar_raw", "")
    ar_len = sp.add_var("ar_len", 0)
    ar_i = sp.add_var("ar_i", 0)
    ar_ch = sp.add_var("ar_ch", "")
    ar_seg = sp.add_var("ar_seg", 0)
    ar_b = sp.add_var("ar_b", "")
    ar_nm = sp.add_var("ar_nm", "")
    ar_ic = sp.add_var("ar_ic", "")
    ar_idx = sp.add_var("ar_idx", 0)
    dock_ids = sp.add_list("DOCK_IDS")
    dock_f = sp.add_list("DOCK_F")
    dock_sf = sp.add_list("DOCK_SF")
    dock_t0 = sp.add_list("DOCK_T0")
    dock_dir = sp.add_list("DOCK_DIR")

    # M3 Expressive Motion state (real-time timer driven, 0 idle overhead)
    an_now = sp.add_var("an_now", 0)
    an_t = sp.add_var("an_t", 0)
    an_u = sp.add_var("an_u", 0)
    an_e = sp.add_var("an_e", 0)
    an_busy = sp.add_var("an_busy", 0)
    an_tmp = sp.add_var("an_tmp", 0)
    an_tx = sp.add_var("an_tx", 0)
    an_tw = sp.add_var("an_tw", 0)

    wa_kind = sp.add_var("wa_kind", 0)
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
    wa_vcx = sp.add_var("wa_vcx", 0)
    wa_vcy = sp.add_var("wa_vcy", 0)
    wa_vcw = sp.add_var("wa_vcw", 0)
    wa_vch = sp.add_var("wa_vch", 0)
    wa_cb = sp.add_var("wa_cb", 0)
    wa_cp = sp.add_var("wa_cp", 0)
    wa_alpha = sp.add_var("wa_alpha", 0)
    wa_alpha_s = sp.add_var("wa_alpha_s", 0)
    wa_wid_tmp = sp.add_var("wa_wid_tmp", 0)
    wa_idx = sp.add_var("wa_idx", 0)
    wa_wids = sp.add_list("WA_WIDS")
    wa_kinds = sp.add_list("WA_KINDS")
    wa_t0s = sp.add_list("WA_T0S")
    wa_durs = sp.add_list("WA_DURS")
    wa_sxs = sp.add_list("WA_SXS")
    wa_sys = sp.add_list("WA_SYS")
    wa_sws = sp.add_list("WA_SWS")
    wa_shs = sp.add_list("WA_SHS")
    wa_srs = sp.add_list("WA_SRS")
    wa_txs = sp.add_list("WA_TXS")
    wa_tys = sp.add_list("WA_TYS")
    wa_tws = sp.add_list("WA_TWS")
    wa_ths = sp.add_list("WA_THS")
    wa_ers = sp.add_list("WA_ERS")
    wa_cxs = sp.add_list("WA_CXS")
    wa_cys = sp.add_list("WA_CYS")
    wa_cws = sp.add_list("WA_CWS")
    wa_chs = sp.add_list("WA_CHS")
    wa_crs = sp.add_list("WA_CRS")
    wa_alphas = sp.add_list("WA_ALPHAS")
    wa_alpha_ss = sp.add_list("WA_ALPHA_SS")
    an_span = sp.add_var("an_span", 0)
    pill_bg = sp.add_var("pill_bg", 0)
    pill_bd = sp.add_var("pill_bd", 0)
    pill_fg = sp.add_var("pill_fg", 0)
    pill_ic = sp.add_var("pill_ic", 0)
    pill_cy = sp.add_var("pill_cy", 0)

    lnch_anim = sp.add_var("lnch_anim", 0)
    lnch_t0 = sp.add_var("lnch_t0", 0)
    lnch_dur = sp.add_var("lnch_dur", ANIM_LNCH_OPEN_DUR)
    lnch_sh = sp.add_var("lnch_sh", ANIM_LNCH_MIN_H)
    lnch_soff = sp.add_var("lnch_soff", ANIM_LNCH_OFF_Y)
    lnch_ch = sp.add_var("lnch_ch", 0)
    lnch_coff = sp.add_var("lnch_coff", 0)
    lnch_cy = sp.add_var("lnch_cy", 180)
    lnch_el = sp.add_var("lnch_el", 0)
    lnch_it = sp.add_var("lnch_it", 0)
    lnch_ie = sp.add_var("lnch_ie", 0)
    lnch_tot = sp.add_var("lnch_tot", ANIM_LNCH_OPEN_DUR)
    lnch_hdr_h = sp.add_var("lnch_hdr_h", 26)
    lnch_row_h = sp.add_var("lnch_row_h", 22)
    lnch_fs = sp.add_var("lnch_fs", 10)
    lnch_sub_fs = sp.add_var("lnch_sub_fs", 9)
    lnch_ic = sp.add_var("lnch_ic", 10)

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

    cfg_hex_ok = sp.add_var("cfg_hex_ok", 0)
    cfg_hex_val = sp.add_var("cfg_hex_val", 0)
    cfg_i = sp.add_var("cfg_i", 0)
    cfg_j = sp.add_var("cfg_j", 0)
    cfg_len = sp.add_var("cfg_len", 0)
    cfg_ch = sp.add_var("cfg_ch", "")
    cfg_lhs = sp.add_var("cfg_lhs", "")
    cfg_rhs = sp.add_var("cfg_rhs", "")
    cfg_eq = sp.add_var("cfg_eq", 0)
    cfg_buf = sp.add_var("cfg_buf", "")
    cfg_r = sp.add_var("cfg_r", 0)
    cfg_g = sp.add_var("cfg_g", 0)
    cfg_b = sp.add_var("cfg_b", 0)
    hx_len = sp.add_var("hx_len", 0)
    hx_i = sp.add_var("hx_i", 0)
    hx_j = sp.add_var("hx_j", 0)
    hx_ch = sp.add_var("hx_ch", "")
    hx_d = sp.add_var("hx_d", -1)
    ct_i = sp.add_var("ct_i", 0)
    ct_n = sp.add_var("ct_n", 0)

    dk_h = sp.add_var("dk_h", DESK_DOCK_H)
    dk_mb = sp.add_var("dk_mb", DESK_DOCK_MB)
    dk_bar_h = sp.add_var("dk_bar_h", DESK_BAR_H)
    dk_y = sp.add_var("dk_y", ANIM_DOCK_TOP)
    dk_r = sp.add_var("dk_r", DESK_DOCK_R)
    dk_pad = sp.add_var("dk_pad", 4)
    dk_ph = sp.add_var("dk_ph", 20)
    dk_pr = sp.add_var("dk_pr", 10)
    dk_ty = sp.add_var("dk_ty", 9)
    dk_fs = sp.add_var("dk_fs", 10)
    dk_apps_w = sp.add_var("dk_apps_w", 64)
    dk_tabs_x = sp.add_var("dk_tabs_x", 90)
    dk_tabs_span = sp.add_var("dk_tabs_span", 412)
    dk_tab_min_w = sp.add_var("dk_tab_min_w", 44)
    dk_tab_max_w = sp.add_var("dk_tab_max_w", 80)
    dk_tab_gap = sp.add_var("dk_tab_gap", 4)
    dk_tty_x = sp.add_var("dk_tty_x", 510)
    dk_tty_w = sp.add_var("dk_tty_w", 40)
    dk_fps_x = sp.add_var("dk_fps_x", 554)
    dk_fps_w = sp.add_var("dk_fps_w", 66)
    dk_cur_x = sp.add_var("dk_cur_x", 90)
    dk_cur_w = sp.add_var("dk_cur_w", 80)
    dk_dir_i = sp.add_var("dk_dir_i", 0)
    wm_sc = sp.add_var("wm_sc", 1)
    wm_hdr_h = sp.add_var("wm_hdr_h", DESK_HDR_H)
    wm_btn_w = sp.add_var("wm_btn_w", 18)
    wm_btn_h = sp.add_var("wm_btn_h", 16)
    wm_btn_r = sp.add_var("wm_btn_r", 8)
    wm_btn_y = sp.add_var("wm_btn_y", 4)
    wm_btn_span = sp.add_var("wm_btn_span", 70)
    wm_bpad = sp.add_var("wm_bpad", DESK_BOTTOM_PAD)
    wm_hdr_fs = sp.add_var("wm_hdr_fs", 10)
    wm_hdr_ic = sp.add_var("wm_hdr_ic", 10)
    wm_win_r = sp.add_var("wm_win_r", DESK_WIN_R)
    wm_min_w = sp.add_var("wm_min_w", DESK_MIN_W)
    wm_min_h = sp.add_var("wm_min_h", DESK_MIN_H)
    wm_hdr_click_t = sp.add_var("wm_hdr_click_t", -10)
    wm_hdr_click_id = sp.add_var("wm_hdr_click_id", 0)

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
        comment="Focus and raise the topmost non-minimized, non-closing window (excluding skip_id).",
    ) as (focus_top_vis_proc, args):
        (skip_id,) = args
        b.set_vars([(state.wm_focus_id, 0), (wm_i, state.win_id.length()), (wm_hit, 0)])
        with b.repeat_until((wm_i < 1).or_(wm_hit > 0)):
            with b.if_((state.win_min[wm_i].eq(0)).and_(state.win_id[wm_i].ne(skip_id))):
                b.set_var(an_tmp, wa_wids.item_num(state.win_id[wm_i]))
                with b.if_((an_tmp.eq(0)).or_(wa_kinds[an_tmp].ne(3))):
                    b.set_var(wm_hit, wm_i)
            b.change_var(wm_i, -1)
        with b.if_(wm_hit > 0):
            b.call(raise_slot_proc, wm_hit)

    hex_chars = "0123456789abcdef"

    with b.def_proc("wm_parse_hex", ["s"], warp=True) as (parse_hex_proc, args):
        (s_arg,) = args
        b.set_vars([(cfg_hex_ok, 0), (cfg_hex_val, 0), (hx_len, str_length(s_arg)), (hx_i, 0)])
        with b.if_((hx_len.eq(7)).and_(letter_of(1, s_arg).eq("#"))):
            b.set_var(hx_i, 2)
        with b.if_((hx_len.eq(8)).and_(letter_of(1, s_arg).eq("0")).and_(letter_of(2, s_arg).eq("x"))):
            b.set_var(hx_i, 3)
        with b.if_(hx_i <= 0):
            b.stop_this_script()
        b.set_var(cfg_hex_ok, 1)
        with b.repeat_until((hx_i > hx_len).or_(cfg_hex_ok.eq(0))):
            b.set_var(hx_ch, letter_of(hx_i, s_arg))
            b.set_vars([(hx_j, 1), (hx_d, -1)])
            with b.repeat_until((hx_j > 16).or_(hx_d >= 0)):
                with b.if_(join("a", hx_ch).eq(join("a", letter_of(hx_j, hex_chars)))):
                    b.set_var(hx_d, hx_j - 1)
                b.change_var(hx_j, 1)
            with b.if_else(hx_d >= 0) as (hx_y, hx_n):
                with hx_y:
                    b.set_var(cfg_hex_val, cfg_hex_val * 16 + hx_d)
                with hx_n:
                    b.set_var(cfg_hex_ok, 0)
            b.change_var(hx_i, 1)

    with b.def_proc("wm_cfg_defaults", [], warp=True) as (cfg_def_proc, _):
        b.set_vars(
            [
                (state.cfg_theme, "dark"),
                (state.cfg_accent, ""),
                (state.cfg_wallpaper, "default"),
                (state.cfg_anim_scale, 1),
                (state.cfg_show_fps, 1),
                (state.cfg_win_radius, DESK_WIN_R),
                (state.cfg_win_shadow, 1),
                (state.cfg_bg_grid, 0),
                (state.cfg_dock_compact, 0),
                (state.cfg_show_tty, 1),
                (state.cfg_dblclick_ms, 400),
                (state.cfg_cursor_blink, 1),
                (state.cfg_default_wm, "desktop"),
                (state.cfg_ui_scale, 1),
            ]
        )

    with b.def_proc("wm_cfg_apply_kv", ["k", "v"], warp=True) as (cfg_kv_proc, args):
        k_arg, v_arg = args
        b.set_var(state.cfg_res_err, 0)
        with b.if_(k_arg.eq("theme")):
            with b.if_else(
                (v_arg.eq("dark"))
                .or_(v_arg.eq("light"))
                .or_(v_arg.eq("ocean"))
                .or_(v_arg.eq("sunset"))
            ) as (th_ok, th_no):
                with th_ok:
                    b.set_var(state.cfg_theme, v_arg)
                with th_no:
                    b.set_var(state.cfg_res_err, 1)
            b.stop_this_script()
        with b.if_(k_arg.eq("accent")):
            with b.if_((v_arg.eq("")).or_(v_arg.eq("none")).or_(v_arg.eq("default"))):
                b.set_var(state.cfg_accent, "")
                b.stop_this_script()
            b.call(parse_hex_proc, v_arg)
            with b.if_else(cfg_hex_ok.eq(1)) as (ac_ok, ac_no):
                with ac_ok:
                    b.set_var(state.cfg_accent, v_arg)
                with ac_no:
                    b.set_var(state.cfg_res_err, 1)
            b.stop_this_script()
        with b.if_(k_arg.eq("wallpaper")):
            with b.if_((v_arg.eq("default")).or_(v_arg.eq("minimal")).or_(v_arg.eq("solid"))):
                b.set_var(state.cfg_wallpaper, v_arg)
                b.stop_this_script()
            b.call(parse_hex_proc, v_arg)
            with b.if_else(cfg_hex_ok.eq(1)) as (wp_ok, wp_no):
                with wp_ok:
                    b.set_var(state.cfg_wallpaper, v_arg)
                with wp_no:
                    b.set_var(state.cfg_res_err, 1)
            b.stop_this_script()
        with b.if_(k_arg.eq("anim_scale")):
            with b.if_else((v_arg.ne("")).and_((v_arg + 0).eq(v_arg))) as (as_ok, as_no):
                with as_ok:
                    b.set_var(cfg_r, v_arg + 0)
                    b.clamp_var(cfg_r, 0, 3)
                    b.set_var(state.cfg_anim_scale, cfg_r)
                with as_no:
                    b.set_var(state.cfg_res_err, 1)
            b.stop_this_script()
        with b.if_(k_arg.eq("win_radius")):
            with b.if_else((v_arg.ne("")).and_((v_arg + 0).eq(v_arg))) as (wr_ok, wr_no):
                with wr_ok:
                    b.set_var(cfg_r, round_(v_arg + 0))
                    b.clamp_var(cfg_r, 0, 12)
                    b.set_var(state.cfg_win_radius, cfg_r)
                with wr_no:
                    b.set_var(state.cfg_res_err, 1)
            b.stop_this_script()
        with b.if_(k_arg.eq("dblclick_ms")):
            with b.if_else((v_arg.ne("")).and_((v_arg + 0).eq(v_arg))) as (dc_ok, dc_no):
                with dc_ok:
                    b.set_var(cfg_r, round_(v_arg + 0))
                    b.clamp_var(cfg_r, 200, 650)
                    b.set_var(state.cfg_dblclick_ms, cfg_r)
                with dc_no:
                    b.set_var(state.cfg_res_err, 1)
            b.stop_this_script()
        with b.if_(k_arg.eq("default_wm")):
            with b.if_else((v_arg.eq("desktop")).or_(v_arg.eq("tilewm"))) as (dw_ok, dw_no):
                with dw_ok:
                    b.set_var(state.cfg_default_wm, v_arg)
                with dw_no:
                    b.set_var(state.cfg_res_err, 1)
            b.stop_this_script()
        with b.if_(k_arg.eq("ui_scale")):
            with b.if_((v_arg.eq("0.75")).or_(v_arg.eq(0.75))):
                b.set_var(state.cfg_ui_scale, 0.75)
                b.stop_this_script()
            with b.if_((v_arg.eq("0.85")).or_(v_arg.eq(0.85))):
                b.set_var(state.cfg_ui_scale, 0.85)
                b.stop_this_script()
            with b.if_((v_arg.eq("1")).or_(v_arg.eq("1.0")).or_(v_arg.eq(1))):
                b.set_var(state.cfg_ui_scale, 1)
                b.stop_this_script()
            b.set_var(state.cfg_res_err, 1)
            b.stop_this_script()
        with b.if_else((v_arg.eq("0")).or_(v_arg.eq("false")).or_(v_arg.eq(0))) as (bf_0, bf_1):
            with bf_0:
                b.set_var(cfg_r, 0)
            with bf_1:
                b.set_var(cfg_r, 1)
        for bk_name, bk_var in (
            ("show_fps", state.cfg_show_fps),
            ("win_shadow", state.cfg_win_shadow),
            ("bg_grid", state.cfg_bg_grid),
            ("dock_compact", state.cfg_dock_compact),
            ("show_tty", state.cfg_show_tty),
            ("cursor_blink", state.cfg_cursor_blink),
        ):
            with b.if_(k_arg.eq(bk_name)):
                b.set_var(bk_var, cfg_r)
                b.stop_this_script()
        b.set_var(state.cfg_res_err, 1)

    with b.def_proc("wm_cfg_apply_theme", [], warp=True) as (cfg_theme_proc, _):
        b.set_vars([(getattr(state, f"th_{k}"), v) for k, v in THEME_PRESETS["dark"].items()])
        for tname in ("light", "ocean", "sunset"):
            with b.if_(state.cfg_theme.eq(tname)):
                b.set_vars([(getattr(state, f"th_{k}"), v) for k, v in THEME_PRESETS[tname].items()])

        with b.if_(state.cfg_accent.ne("")):
            b.call(parse_hex_proc, state.cfg_accent)
            with b.if_(cfg_hex_ok.eq(1)):
                b.set_vars(
                    [
                        (state.th_primary, cfg_hex_val),
                        (state.th_primary_hov, cfg_hex_val),
                        (state.th_focus_out, cfg_hex_val),
                        (cfg_r, floor(cfg_hex_val / 65536)),
                        (cfg_g, floor(cfg_hex_val / 256) % 256),
                        (cfg_b, cfg_hex_val % 256),
                    ]
                )
                with b.if_else(cfg_r * 299 + cfg_g * 587 + cfg_b * 114 > 128000) as (lum_hi, lum_lo):
                    with lum_hi:
                        b.set_var(state.th_on_primary, 0x16141C)
                    with lum_lo:
                        b.set_var(state.th_on_primary, 0xFFFFFF)

        b.set_vars([(state.th_wall_col, state.th_surface), (state.th_wall_mode, 0)])
        with b.if_(state.cfg_wallpaper.eq("minimal")):
            b.set_var(state.th_wall_mode, 1)
        with b.if_(state.cfg_wallpaper.eq("solid")):
            b.set_var(state.th_wall_mode, 2)
        with b.if_(
            (state.cfg_wallpaper.ne("default"))
            .and_(state.cfg_wallpaper.ne("minimal"))
            .and_(state.cfg_wallpaper.ne("solid"))
        ):
            b.call(parse_hex_proc, state.cfg_wallpaper)
            with b.if_(cfg_hex_ok.eq(1)):
                b.set_vars([(state.th_wall_col, cfg_hex_val), (state.th_wall_mode, 2)])

        b.set_var(wm_sc, state.cfg_ui_scale)
        with b.if_(wm_sc <= 0):
            b.set_var(wm_sc, 1)
        b.set_vars(
            [
                (wm_hdr_h, round_(DESK_HDR_H * wm_sc)),
                (wm_bpad, round_(DESK_BOTTOM_PAD * wm_sc)),
                (wm_btn_w, round_(18 * wm_sc)),
                (wm_btn_h, round_(16 * wm_sc)),
                (wm_btn_r, round_(8 * wm_sc)),
                (wm_btn_y, round_(4 * wm_sc)),
                (wm_btn_span, round_(70 * wm_sc)),
                (wm_hdr_fs, 10 * wm_sc),
                (wm_hdr_ic, round_(10 * wm_sc)),
                (wm_win_r, round_(state.cfg_win_radius * wm_sc)),
                (wm_min_w, round_(DESK_MIN_W * wm_sc)),
                (wm_min_h, round_(DESK_MIN_H * wm_sc)),
                (dk_fs, 10 * wm_sc),
                (dk_apps_w, round_(64 * wm_sc)),
                (dk_tty_w, round_(40 * wm_sc)),
                (dk_fps_w, round_(66 * wm_sc)),
                (dk_tab_gap, round_(4 * wm_sc)),
                (dk_tab_min_w, round_(44 * wm_sc)),
                (dk_tab_max_w, round_(80 * wm_sc)),
                (lnch_w, round_(164 * wm_sc)),
                (lnch_hdr_h, round_(26 * wm_sc)),
                (lnch_row_h, round_(22 * wm_sc)),
                (lnch_fs, 10 * wm_sc),
                (lnch_sub_fs, 9 * wm_sc),
                (lnch_ic, round_(10 * wm_sc)),
            ]
        )
        b.max_to(dk_tab_gap, 2, dk_tab_gap)
        b.set_var(dk_tabs_x, DESK_DOCK_X + round_(14 * wm_sc) + dk_apps_w)
        b.set_var(dk_fps_x, DESK_DOCK_X + DESK_DOCK_W - round_(8 * wm_sc) - dk_fps_w)
        b.set_var(dk_tty_x, dk_fps_x - dk_tab_gap - dk_tty_w)
        b.set_var(dk_tabs_span, dk_tty_x - round_(8 * wm_sc) - dk_tabs_x)

        with b.if_else(state.cfg_dock_compact.eq(1)) as (dk_cmp, dk_nrm):
            with dk_cmp:
                b.set_vars([(dk_h, 20), (dk_mb, 3), (dk_bar_h, 26), (dk_r, 10), (dk_pad, 2), (dk_ph, 16), (dk_pr, 8), (dk_ty, 5)])
            with dk_nrm:
                b.set_vars([(dk_h, DESK_DOCK_H), (dk_mb, DESK_DOCK_MB), (dk_bar_h, DESK_BAR_H), (dk_r, DESK_DOCK_R), (dk_pad, 4), (dk_ph, 20), (dk_pr, 10), (dk_ty, 9)])
        b.set_vars(
            [
                (dk_h, round_(dk_h * wm_sc)),
                (dk_mb, round_(dk_mb * wm_sc)),
                (dk_bar_h, round_(dk_bar_h * wm_sc)),
                (dk_r, round_(dk_r * wm_sc)),
                (dk_pad, round_(dk_pad * wm_sc)),
                (dk_ph, round_(dk_ph * wm_sc)),
                (dk_pr, round_(dk_pr * wm_sc)),
                (dk_ty, round_(dk_ty * wm_sc)),
            ]
        )
        b.set_var(dk_y, SCREEN_H - dk_mb - dk_h)
        with b.if_(state.wm_env.eq("desktop")):
            b.set_vars([(ct_n, state.win_id.length()), (ct_i, 1)])
            with b.repeat_until(ct_i > ct_n):
                with b.if_else(state.win_max[ct_i].eq(1)) as (ct_mx, ct_fl):
                    with ct_mx:
                        b.replace_item(state.win_h, ct_i, SCREEN_H - dk_bar_h)
                        b.replace_item(state.win_cy, ct_i, state.win_y[ct_i] + wm_hdr_h)
                        b.replace_item(state.win_ch, ct_i, SCREEN_H - dk_bar_h - wm_hdr_h)
                    with ct_fl:
                        b.set_var(wm_ny, state.win_y[ct_i])
                        b.set_var(wm_nh, state.win_h[ct_i])
                        b.clamp_var(wm_nh, wm_min_h, SCREEN_H - dk_bar_h)
                        b.clamp_var(wm_ny, 0, SCREEN_H - dk_bar_h - wm_nh)
                        b.replace_item(state.win_y, ct_i, wm_ny)
                        b.replace_item(state.win_h, ct_i, wm_nh)
                        b.replace_item(state.win_cy, ct_i, wm_ny + wm_hdr_h)
                        b.replace_item(state.win_ch, ct_i, wm_nh - wm_hdr_h - wm_bpad)
                b.change_var(ct_i, 1)
            b.set_var(lnch_h, round_(32 * wm_sc) + lnch_labels.length() * lnch_row_h)
            b.set_var(lnch_y, SCREEN_H - dk_bar_h - lnch_h)
            b.max_to(lnch_y, 8, lnch_y)
            b.set_var(wm_pid, 1)
            with b.repeat(VM_MAX_GUI_PROCS):
                with b.if_(state.proc_active[wm_pid + 1].eq(1)):
                    b.replace_item(state.proc_dirty, wm_pid + 1, DIRTY_FULL)
                b.change_var(wm_pid, 1)

        b.set_vars(
            [
                (wm_full_dirty, 1),
                (state.os_dirty, DIRTY_FULL),
                (state.app_dirty_term, DIRTY_FULL),
            ]
        )

    with b.def_proc("wm_cfg_save", [], warp=False) as (cfg_save_proc, _):
        cfg_pairs = (
            ("theme", state.cfg_theme),
            ("accent", state.cfg_accent),
            ("wallpaper", state.cfg_wallpaper),
            ("anim_scale", state.cfg_anim_scale),
            ("show_fps", state.cfg_show_fps),
            ("win_radius", state.cfg_win_radius),
            ("win_shadow", state.cfg_win_shadow),
            ("bg_grid", state.cfg_bg_grid),
            ("dock_compact", state.cfg_dock_compact),
            ("show_tty", state.cfg_show_tty),
            ("dblclick_ms", state.cfg_dblclick_ms),
            ("cursor_blink", state.cfg_cursor_blink),
            ("default_wm", state.cfg_default_wm),
            ("ui_scale", state.cfg_ui_scale),
        )
        cfg_expr = cfg_pairs[-1][1]
        for idx in range(len(cfg_pairs) - 2, -1, -1):
            k_next = cfg_pairs[idx + 1][0]
            v_cur = cfg_pairs[idx][1]
            cfg_expr = join(v_cur, join(f"\n{k_next}=", cfg_expr))
        cfg_expr = join(f"{cfg_pairs[0][0]}=", cfg_expr)
        b.set_var(cfg_buf, cfg_expr)
        _emit_vfs_call(b, state, VFS_OP_WRITE, 1, "/etc/settings.cfg", cfg_buf, 0, "user")

    with b.def_proc("wm_cfg_reload", [], warp=True) as (cfg_reload_proc, _):
        b.call(cfg_def_proc)
        _emit_vfs_call(b, state, VFS_OP_READ, 1, "/etc/settings.cfg")
        with b.if_(state.vfs_res_err.eq(VFS_OK)):
            b.set_vars(
                [
                    (cfg_buf, state.vfs_res_data),
                    (cfg_len, str_length(cfg_buf)),
                    (cfg_i, 1),
                    (cfg_lhs, ""),
                    (cfg_rhs, ""),
                    (cfg_eq, 0),
                ]
            )
            with b.repeat_until(cfg_i > cfg_len + 1):
                with b.if_else(cfg_i <= cfg_len) as (hc, eof):
                    with hc:
                        b.set_var(cfg_ch, letter_of(cfg_i, cfg_buf))
                    with eof:
                        b.set_var(cfg_ch, "\n")
                with b.if_else(join("a", cfg_ch).eq("a\n")) as (eol_y, eol_n):
                    with eol_y:
                        with b.if_((cfg_eq.eq(1)).and_(cfg_lhs.ne(""))):
                            b.call(cfg_kv_proc, cfg_lhs, cfg_rhs)
                        b.set_vars([(cfg_lhs, ""), (cfg_rhs, ""), (cfg_eq, 0)])
                    with eol_n:
                        with b.if_(join("a", cfg_ch).ne("a\r")):
                            with b.if_else((cfg_eq.eq(0)).and_(join("a", cfg_ch).eq("a="))) as (hit_eq, body_c):
                                with hit_eq:
                                    b.set_var(cfg_eq, 1)
                                with body_c:
                                    with b.if_else(cfg_eq.eq(0)) as (in_l, in_r):
                                        with in_l:
                                            b.set_var(cfg_lhs, join(cfg_lhs, cfg_ch))
                                        with in_r:
                                            b.set_var(cfg_rhs, join(cfg_rhs, cfg_ch))
                b.change_var(cfg_i, 1)
        b.call(cfg_theme_proc)
        b.set_var(state.cfg_res_err, 0)

    with b.def_proc("wm_cfg_get", ["k"], warp=True) as (cfg_get_proc, args):
        (k_arg,) = args
        b.set_vars([(state.cfg_res_val, ""), (state.cfg_res_err, 0)])
        for k_name, st_var in (
            ("theme", state.cfg_theme),
            ("accent", state.cfg_accent),
            ("wallpaper", state.cfg_wallpaper),
            ("anim_scale", state.cfg_anim_scale),
            ("show_fps", state.cfg_show_fps),
            ("win_radius", state.cfg_win_radius),
            ("win_shadow", state.cfg_win_shadow),
            ("bg_grid", state.cfg_bg_grid),
            ("dock_compact", state.cfg_dock_compact),
            ("show_tty", state.cfg_show_tty),
            ("dblclick_ms", state.cfg_dblclick_ms),
            ("cursor_blink", state.cfg_cursor_blink),
            ("default_wm", state.cfg_default_wm),
            ("ui_scale", state.cfg_ui_scale),
        ):
            with b.if_(k_arg.eq(k_name)):
                b.set_var(state.cfg_res_val, st_var)
                b.stop_this_script()
        b.set_var(state.cfg_res_err, 1)

    with b.def_proc("wm_anim_prog", ["t0", "base_dur"], warp=True) as (anim_prog_proc, args):
        t0_arg, dur_arg = args
        b.set_var(an_tmp, dur_arg * state.cfg_anim_scale)
        with b.if_else(an_tmp <= 0) as (inst_y, inst_n):
            with inst_y:
                b.set_var(an_t, 1)
            with inst_n:
                b.set_var(an_t, (an_now - t0_arg) / an_tmp)

    with b.def_proc("wm_ease_emph", ["t_in", "mode"], warp=True) as (ease_emph_proc, args):
        t_in, mode = args
        b.set_var(an_t, t_in)
        b.clamp_var(an_t, 0, 1)
        with b.if_else(mode.eq(1)) as (ease_in, ease_out):
            with ease_in:
                b.set_var(an_u, 1 - an_t)
                b.set_var(an_e, 1 - (an_u * an_u))
            with ease_out:
                b.set_var(an_u, 1 - an_t)
                b.set_var(an_e, 1 - (an_u * an_u * an_u))

    with b.def_proc("wm_anim_reset", [], warp=True) as (anim_reset_proc, _):
        b.delete_all(dock_ids)
        b.delete_all(dock_f)
        b.delete_all(dock_sf)
        b.delete_all(dock_t0)
        b.delete_all(dock_dir)
        for wa_lst in (
            wa_wids,
            wa_kinds,
            wa_t0s,
            wa_durs,
            wa_sxs,
            wa_sys,
            wa_sws,
            wa_shs,
            wa_srs,
            wa_txs,
            wa_tys,
            wa_tws,
            wa_ths,
            wa_ers,
            wa_cxs,
            wa_cys,
            wa_cws,
            wa_chs,
            wa_crs,
            wa_alphas,
            wa_alpha_ss,
        ):
            b.delete_all(wa_lst)
        b.set_vars(
            [
                (an_busy, 0),
                (wa_kind, 0),
                (wa_win_id, 0),
                (wa_alpha, 0),
                (wa_alpha_s, 0),
                (lnch_anim, 0),
                (lnch_el, 0),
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
                b.set_var(exp_cy, ANIM_EXP_Y_SHOW)
            with ea_off:
                b.set_var(exp_cy, ANIM_EXP_Y_HIDE)

    with b.def_proc("wm_mark_slot_dirty", ["slot"], warp=True) as (mark_dirty_proc, args):
        (slot,) = args
        b.set_var(wm_top_app, state.win_app[slot])
        with b.if_(wm_top_app.eq("term")):
            b.set_var(state.app_dirty_term, DIRTY_FULL)
        with b.if_(letter_of(1, wm_top_app).eq("a")):
            b.set_var(wm_pid, letter_of(4, wm_top_app) + 0)
            with b.if_((wm_pid >= 1).and_(wm_pid <= VM_MAX_GUI_PROCS)):
                b.replace_item(state.proc_dirty, wm_pid + 1, DIRTY_FULL)

    with b.def_proc("wm_dock_anchor", ["wid"], warp=True) as (dock_anchor_proc, args):
        (wid,) = args
        b.set_vars([(an_tx, DESK_DOCK_X + round_(6 * wm_sc)), (an_tw, dk_apps_w)])
        b.set_var(wm_n, dock_ids.length())
        b.set_var(wm_slot, dock_ids.item_num(wid))
        with b.if_((wm_n > 0).and_(wm_slot > 0)):
            b.set_var(wm_tw, floor(dk_tabs_span / wm_n) - dk_tab_gap)
            b.clamp_var(wm_tw, dk_tab_min_w, dk_tab_max_w)
            b.set_vars([(dk_cur_x, dk_tabs_x), (wm_i, 1)])
            with b.repeat_until(wm_i > wm_slot):
                b.set_var(dk_cur_w, wm_tw * dock_f[wm_i])
                with b.if_(wm_i.eq(wm_slot)):
                    b.set_vars([(an_tx, dk_cur_x), (an_tw, dk_cur_w)])
                b.change_var(dk_cur_x, (wm_tw + dk_tab_gap) * dock_f[wm_i])
                b.change_var(wm_i, 1)

    with b.def_proc("wm_sync_dock_pill", ["animate"], warp=True) as (sync_dock_proc, args):
        (animate,) = args
        with b.if_(state.wm_env.ne("desktop")):
            b.stop_this_script()
        b.set_var(wm_n, dock_ids.length())
        b.set_var(wm_slot, dock_ids.item_num(state.wm_focus_id))
        with b.if_((wm_n <= 0).or_(wm_slot <= 0)):
            b.set_vars([(dk_has_pill, 0), (dk_active, 0)])
            b.stop_this_script()
        b.call(dock_anchor_proc, state.wm_focus_id)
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

    with b.def_proc("wm_wa_load", ["ai"], warp=True) as (wa_load_proc, args):
        (ai,) = args
        b.set_vars(
            [
                (wa_win_id, wa_wids[ai]),
                (wa_kind, wa_kinds[ai]),
                (wa_t0, wa_t0s[ai]),
                (wa_dur, wa_durs[ai]),
                (wa_sx, wa_sxs[ai]),
                (wa_sy, wa_sys[ai]),
                (wa_sw, wa_sws[ai]),
                (wa_sh, wa_shs[ai]),
                (wa_sr, wa_srs[ai]),
                (wa_tx, wa_txs[ai]),
                (wa_ty, wa_tys[ai]),
                (wa_tw, wa_tws[ai]),
                (wa_th, wa_ths[ai]),
                (wa_er, wa_ers[ai]),
                (wa_alpha_s, wa_alpha_ss[ai]),
            ]
        )

    with b.def_proc("wm_wa_store", [], warp=True) as (wa_store_proc, _):
        wa_pairs = (
            (wa_wids, wa_win_id),
            (wa_kinds, wa_kind),
            (wa_t0s, wa_t0),
            (wa_durs, wa_dur),
            (wa_sxs, wa_sx),
            (wa_sys, wa_sy),
            (wa_sws, wa_sw),
            (wa_shs, wa_sh),
            (wa_srs, wa_sr),
            (wa_txs, wa_tx),
            (wa_tys, wa_ty),
            (wa_tws, wa_tw),
            (wa_ths, wa_th),
            (wa_ers, wa_er),
            (wa_cxs, wa_cx),
            (wa_cys, wa_cy),
            (wa_cws, wa_cw),
            (wa_chs, wa_ch),
            (wa_crs, wa_cr),
            (wa_alphas, wa_alpha),
            (wa_alpha_ss, wa_alpha_s),
        )
        b.set_var(wa_idx, wa_wids.item_num(wa_win_id))
        with b.if_else(wa_idx > 0) as (ws_rep, ws_add):
            with ws_rep:
                for lst, var in wa_pairs:
                    b.replace_item(lst, wa_idx, var)
            with ws_add:
                for lst, var in wa_pairs:
                    b.add_to_list(lst, var)

    with b.def_proc("wm_wa_del", ["ai"], warp=True) as (wa_del_proc, args):
        (ai,) = args
        for lst in (
            wa_wids,
            wa_kinds,
            wa_t0s,
            wa_durs,
            wa_sxs,
            wa_sys,
            wa_sws,
            wa_shs,
            wa_srs,
            wa_txs,
            wa_tys,
            wa_tws,
            wa_ths,
            wa_ers,
            wa_cxs,
            wa_cys,
            wa_cws,
            wa_chs,
            wa_crs,
            wa_alphas,
            wa_alpha_ss,
        ):
            b.delete_item(lst, ai)

    with b.def_proc("wm_finalize_close", ["idx"], warp=True) as (finalize_close_proc, args):
        (idx,) = args
        with b.if_((idx < 1).or_(idx > state.win_id.length())):
            b.stop_this_script()
        b.set_var(wa_wid_tmp, state.win_id[idx])
        b.set_var(an_tmp, dock_ids.item_num(wa_wid_tmp))
        with b.if_(an_tmp > 0):
            b.delete_item(dock_ids, an_tmp)
            b.delete_item(dock_f, an_tmp)
            b.delete_item(dock_sf, an_tmp)
            b.delete_item(dock_t0, an_tmp)
            b.delete_item(dock_dir, an_tmp)
        b.set_var(an_tmp, wa_wids.item_num(wa_wid_tmp))
        with b.if_(an_tmp > 0):
            b.call(wa_del_proc, an_tmp)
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
        with b.if_(state.wm_focus_id.eq(wa_wid_tmp)):
            b.set_vars([(drag_active, 0), (resize_active, 0), (wm_ms_capture, "")])
            b.call(focus_top_vis_proc, 0)
        b.call(sync_dock_proc, 1)
        with b.if_(state.wm_env.eq("tilewm")):
            b.call(layout_tile_proc)
        b.set_var(wm_full_dirty, 1)

    with b.def_proc(
        "wm_rect_dist",
        ["ax", "ay", "aw", "ah", "bx", "by", "bw", "bh"],
        warp=True,
    ) as (rect_dist_proc, args):
        ax, ay, aw, ah, bx, by, bw, bh = args
        b.set_var(
            an_tmp,
            abs_(ax - bx) + abs_(ay - by) + abs_(aw - bw) + abs_(ah - bh),
        )

    with b.def_proc("wm_scale_dur", ["rem_d", "full_d", "base_d"], warp=True) as (scale_dur_proc, args):
        rem_d, full_d, base_d = args
        b.max_to(an_span, 1, full_d)
        b.set_var(an_tmp, rem_d / an_span)
        b.clamp_var(an_tmp, 0, 1)
        b.set_var(an_tmp, base_d * an_tmp)
        b.max_to(an_tmp, ANIM_MIN_REV_DUR, an_tmp)

    with b.def_proc("wm_sample_wa_now", ["ai"], warp=True) as (sample_wa_proc, args):
        (ai,) = args
        b.call(wa_load_proc, ai)
        b.set_var(an_now, timer())
        b.call(anim_prog_proc, wa_t0, wa_dur)
        b.call(ease_emph_proc, an_t, 0)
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
        b.set_var(wa_alpha, 0)
        with b.if_(wa_kind.eq(4)):
            b.set_var(an_tmp, an_t * 1.15)
            b.clamp_var(an_tmp, 0, 1)
            b.set_var(wa_alpha, wa_alpha_s + (1 - wa_alpha_s) * an_tmp)
            b.clamp_var(wa_alpha, 0, 1)
        with b.if_(wa_kind.eq(5)):
            b.set_var(wa_alpha, wa_alpha_s * (1 - an_t))
            b.clamp_var(wa_alpha, 0, 1)
        b.replace_item(wa_cxs, ai, wa_cx)
        b.replace_item(wa_cys, ai, wa_cy)
        b.replace_item(wa_cws, ai, wa_cw)
        b.replace_item(wa_chs, ai, wa_ch)
        b.replace_item(wa_crs, ai, wa_cr)
        b.replace_item(wa_alphas, ai, wa_alpha)

    with b.def_proc("wm_finish_wa_at", ["ai"], warp=True) as (finish_wa_at_proc, args):
        (ai,) = args
        with b.if_((ai < 1).or_(ai > wa_wids.length())):
            b.stop_this_script()
        b.call(wa_load_proc, ai)
        b.call(wa_del_proc, ai)
        b.set_var(wm_slot, state.win_id.item_num(wa_win_id))
        with b.if_else(wa_kind.eq(3)) as (fw_cl, fw_opm):
            with fw_cl:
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
                            b.replace_item(state.win_cy, wm_slot, wa_ty + wm_hdr_h)
                            b.replace_item(state.win_cw, wm_slot, wa_tw)
                            b.replace_item(state.win_ch, wm_slot, wa_th - wm_hdr_h)
                        with fm_n:
                            b.replace_item(state.win_cx, wm_slot, wa_tx + DESK_BORDER)
                            b.replace_item(state.win_cy, wm_slot, wa_ty + wm_hdr_h)
                            b.replace_item(state.win_cw, wm_slot, wa_tw - 2 * DESK_BORDER)
                            b.replace_item(state.win_ch, wm_slot, wa_th - wm_hdr_h - wm_bpad)
                with b.if_(wm_slot > 0):
                    with b.if_(state.win_min[wm_slot].eq(0)):
                        b.call(mark_dirty_proc, wm_slot)
                b.set_var(wm_full_dirty, 1)
        with b.if_(wa_wids.length().eq(0)):
            b.set_vars([(wa_kind, 0), (wa_win_id, 0), (wa_alpha, 0), (wa_alpha_s, 0)])

    with b.def_proc("wm_finish_wa_wid", ["wid"], warp=True) as (finish_wa_wid_proc, args):
        (wid,) = args
        b.set_var(an_tmp, wa_wids.item_num(wid))
        with b.if_(an_tmp > 0):
            b.call(finish_wa_at_proc, an_tmp)

    with b.def_proc("wm_close_slot", ["idx"], warp=True) as (close_slot_proc, args):
        (idx,) = args
        with b.if_((idx < 1).or_(idx > state.win_id.length())):
            b.stop_this_script()
        b.set_var(wa_wid_tmp, state.win_id[idx])
        b.set_var(wa_idx, wa_wids.item_num(wa_wid_tmp))
        with b.if_((state.wm_env.ne("desktop")).or_((state.win_min[idx].eq(1)).and_((wa_idx.eq(0)).or_(wa_kinds[wa_idx].ne(4))))):
            b.call(finalize_close_proc, idx)
            b.stop_this_script()
        with b.if_((wa_idx > 0).and_(wa_kinds[wa_idx].eq(3))):
            b.stop_this_script()
        with b.if_else(wa_idx > 0) as (cw_wa, cw_win):
            with cw_wa:
                b.call(sample_wa_proc, wa_idx)
                b.set_vars(
                    [
                        (wa_sx, wa_cx),
                        (wa_sy, wa_cy),
                        (wa_sw, wa_cw),
                        (wa_sh, wa_ch),
                        (wa_sr, wa_cr),
                    ]
                )
            with cw_win:
                b.set_vars(
                    [
                        (wa_sx, state.win_x[idx]),
                        (wa_sy, state.win_y[idx]),
                        (wa_sw, state.win_w[idx]),
                        (wa_sh, state.win_h[idx]),
                    ]
                )
                with b.if_else(state.win_max[idx].eq(1)) as (cm_y, cm_n):
                    with cm_y:
                        b.set_var(wa_sr, 0)
                    with cm_n:
                        b.set_var(wa_sr, wm_win_r)
        b.set_var(wa_er, wa_sr + ANIM_CLOSE_EXTRA_R * wm_sc)
        b.max_to(wa_er, 22 * wm_sc, wa_er)
        b.set_vars(
            [
                (wa_tx, wa_sx + wa_sw * 0.5),
                (wa_ty, wa_sy + wa_sh * 0.5 + ANIM_CLOSE_DROP_Y * wm_sc),
                (wa_tw, 0),
                (wa_th, 0),
                (wa_kind, 3),
                (wa_win_id, wa_wid_tmp),
                (wa_t0, timer()),
                (wa_dur, ANIM_CLOSE_DUR),
                (wa_cx, wa_sx),
                (wa_cy, wa_sy),
                (wa_cw, wa_sw),
                (wa_ch, wa_sh),
                (wa_cr, wa_sr),
                (wa_alpha, 0),
                (wa_alpha_s, 0),
                (wm_full_dirty, 1),
                (drag_active, 0),
                (snap_zone, 0),
                (resize_active, 0),
                (wm_ms_capture, ""),
            ]
        )
        b.call(wa_store_proc)
        b.set_var(wm_i, dock_ids.item_num(wa_wid_tmp))
        with b.if_(wm_i > 0):
            b.replace_item(dock_dir, wm_i, 2)
            b.replace_item(dock_sf, wm_i, dock_f[wm_i])
            b.replace_item(dock_t0, wm_i, timer())
        # Immediately release focus to next visible window, while process/WIN_* stay alive until t>=1
        b.call(focus_top_vis_proc, wa_wid_tmp)
        b.call(sync_dock_proc, 1)

    with b.def_proc("wm_minimize_slot", ["idx"], warp=True) as (minimize_slot_proc, args):
        (idx,) = args
        with b.if_((idx < 1).or_(idx > state.win_id.length()).or_(state.wm_env.ne("desktop"))):
            b.stop_this_script()
        b.set_var(wa_wid_tmp, state.win_id[idx])
        b.set_var(wa_idx, wa_wids.item_num(wa_wid_tmp))
        with b.if_((state.win_min[idx].eq(1)).or_((wa_idx > 0).and_((wa_kinds[wa_idx].eq(3)).or_(wa_kinds[wa_idx].eq(4))))):
            b.stop_this_script()
        b.set_var(wm_slot, idx)
        with b.if_else(wa_idx > 0) as (mn_wa, mn_win):
            with mn_wa:
                b.call(sample_wa_proc, wa_idx)
                b.set_vars(
                    [
                        (wa_sx, wa_cx),
                        (wa_sy, wa_cy),
                        (wa_sw, wa_cw),
                        (wa_sh, wa_ch),
                        (wa_sr, wa_cr),
                    ]
                )
                with b.if_else(wa_kind.eq(5)) as (mn_u, mn_o):
                    with mn_u:
                        b.set_var(wa_alpha_s, wa_alpha)
                    with mn_o:
                        b.set_var(wa_alpha_s, 0)
                b.call(dock_anchor_proc, wa_wid_tmp)
                b.set_var(wm_slot, state.win_id.item_num(wa_wid_tmp))
                with b.if_(wm_slot <= 0):
                    b.stop_this_script()
                b.call(
                    rect_dist_proc,
                    state.win_x[wm_slot],
                    state.win_y[wm_slot],
                    state.win_w[wm_slot],
                    state.win_h[wm_slot],
                    an_tx,
                    dk_y + dk_pad,
                    an_tw,
                    dk_ph,
                )
                b.set_var(an_span, an_tmp)
                b.call(
                    rect_dist_proc,
                    wa_sx,
                    wa_sy,
                    wa_sw,
                    wa_sh,
                    an_tx,
                    dk_y + dk_pad,
                    an_tw,
                    dk_ph,
                )
                b.call(scale_dur_proc, an_tmp, an_span, ANIM_MIN_DUR)
                b.set_var(wa_dur, an_tmp)
            with mn_win:
                b.call(dock_anchor_proc, wa_wid_tmp)
                b.set_var(wm_slot, state.win_id.item_num(wa_wid_tmp))
                with b.if_((wm_slot <= 0).or_(state.win_min[wm_slot].eq(1))):
                    b.stop_this_script()
                b.set_vars(
                    [
                        (wa_sx, state.win_x[wm_slot]),
                        (wa_sy, state.win_y[wm_slot]),
                        (wa_sw, state.win_w[wm_slot]),
                        (wa_sh, state.win_h[wm_slot]),
                        (wa_alpha_s, 0),
                        (wa_dur, ANIM_MIN_DUR),
                    ]
                )
                with b.if_else(state.win_max[wm_slot].eq(1)) as (mm_y, mm_n):
                    with mm_y:
                        b.set_var(wa_sr, 0)
                    with mm_n:
                        b.set_var(wa_sr, wm_win_r)
        b.replace_item(state.win_min, wm_slot, 1)
        b.set_vars(
            [
                (wa_tx, an_tx),
                (wa_ty, dk_y + dk_pad),
                (wa_tw, an_tw),
                (wa_th, dk_ph),
                (wa_er, dk_pr),
                (wa_kind, 4),
                (wa_win_id, wa_wid_tmp),
                (wa_t0, timer()),
                (wa_cx, wa_sx),
                (wa_cy, wa_sy),
                (wa_cw, wa_sw),
                (wa_ch, wa_sh),
                (wa_cr, wa_sr),
                (wa_alpha, wa_alpha_s),
                (wm_full_dirty, 1),
                (drag_active, 0),
                (snap_zone, 0),
                (resize_active, 0),
                (wm_ms_capture, ""),
            ]
        )
        b.call(wa_store_proc)
        b.call(focus_top_vis_proc, wa_wid_tmp)
        b.call(sync_dock_proc, 1)

    with b.def_proc("wm_unminimize_slot", ["idx"], warp=True) as (unminimize_slot_proc, args):
        (idx,) = args
        with b.if_((idx < 1).or_(idx > state.win_id.length()).or_(state.wm_env.ne("desktop"))):
            b.stop_this_script()
        b.set_var(wa_wid_tmp, state.win_id[idx])
        b.set_var(wa_idx, wa_wids.item_num(wa_wid_tmp))
        with b.if_((wa_idx > 0).and_(wa_kinds[wa_idx].eq(3))):
            b.stop_this_script()
        b.set_var(wm_slot, idx)
        with b.if_else((wa_idx > 0).and_(wa_kinds[wa_idx].eq(4))) as (um_mid, um_dock):
            with um_mid:
                b.call(sample_wa_proc, wa_idx)
                b.set_vars(
                    [
                        (wa_sx, wa_cx),
                        (wa_sy, wa_cy),
                        (wa_sw, wa_cw),
                        (wa_sh, wa_ch),
                        (wa_sr, wa_cr),
                        (wa_alpha_s, wa_alpha),
                    ]
                )
                b.call(dock_anchor_proc, wa_wid_tmp)
                b.set_var(wm_slot, state.win_id.item_num(wa_wid_tmp))
                with b.if_(wm_slot <= 0):
                    b.stop_this_script()
                b.call(
                    rect_dist_proc,
                    state.win_x[wm_slot],
                    state.win_y[wm_slot],
                    state.win_w[wm_slot],
                    state.win_h[wm_slot],
                    an_tx,
                    dk_y + dk_pad,
                    an_tw,
                    dk_ph,
                )
                b.set_var(an_span, an_tmp)
                b.call(
                    rect_dist_proc,
                    state.win_x[wm_slot],
                    state.win_y[wm_slot],
                    state.win_w[wm_slot],
                    state.win_h[wm_slot],
                    wa_sx,
                    wa_sy,
                    wa_sw,
                    wa_sh,
                )
                b.call(scale_dur_proc, an_tmp, an_span, ANIM_UNMIN_DUR)
                b.set_var(wa_dur, an_tmp)
            with um_dock:
                b.call(dock_anchor_proc, wa_wid_tmp)
                b.set_var(wm_slot, state.win_id.item_num(wa_wid_tmp))
                with b.if_(wm_slot <= 0):
                    b.stop_this_script()
                b.set_vars(
                    [
                        (wa_sx, an_tx),
                        (wa_sy, dk_y + dk_pad),
                        (wa_sw, an_tw),
                        (wa_sh, dk_ph),
                        (wa_sr, dk_pr),
                        (wa_alpha_s, 1),
                        (wa_alpha, 1),
                        (wa_dur, ANIM_UNMIN_DUR),
                    ]
                )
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
                (wa_win_id, wa_wid_tmp),
                (wa_t0, timer()),
                (wa_cx, wa_sx),
                (wa_cy, wa_sy),
                (wa_cw, wa_sw),
                (wa_ch, wa_sh),
                (wa_cr, wa_sr),
                (wa_alpha, wa_alpha_s),
                (wm_full_dirty, 1),
            ]
        )
        with b.if_else(state.win_max[wm_slot].eq(1)) as (um_mx, um_fl):
            with um_mx:
                b.set_var(wa_er, 0)
            with um_fl:
                b.set_var(wa_er, wm_win_r)
        b.call(wa_store_proc)
        b.call(sync_dock_proc, 1)

    with b.def_proc("wm_open_app", ["app_name"], warp=True) as (open_app_proc, args):
        (app_name,) = args
        b.set_var(wm_hit, state.win_app.item_num(app_name))
        with b.if_(wm_hit > 0):
            b.set_var(an_tmp, state.win_id[wm_hit])
            b.set_var(wa_idx, wa_wids.item_num(an_tmp))
            with b.if_((state.wm_env.eq("desktop")).and_(wa_idx > 0).and_(wa_kinds[wa_idx].eq(3))):
                b.call(finish_wa_at_proc, wa_idx)
                b.set_var(wm_hit, 0)
            with b.if_(wm_hit > 0):
                with b.if_else(state.wm_env.eq("desktop")) as (d_raise, t_focus):
                    with d_raise:
                        with b.if_else((state.win_min[wm_hit].eq(1)).or_((wa_idx > 0).and_(wa_kinds[wa_idx].eq(4)))) as (unmin_w, norm_w):
                            with unmin_w:
                                b.call(unminimize_slot_proc, wm_hit)
                            with norm_w:
                                with b.if_((wa_idx.eq(0)).or_(wa_kinds[wa_idx].ne(5))):
                                    b.call(raise_slot_proc, wm_hit)
                                    b.call(sync_dock_proc, 1)
                                    b.set_var(wm_full_dirty, 1)
                    with t_focus:
                        b.set_var(state.wm_focus_id, an_tmp)
                        b.set_var(wm_full_dirty, 1)
                b.stop_this_script()

        b.add_to_list(state.win_id, wm_next_id)
        b.add_to_list(dock_ids, wm_next_id)
        with b.if_else((state.wm_env.eq("desktop")).and_(state.cfg_anim_scale > 0)) as (dk_ex_y, dk_ex_n):
            with dk_ex_y:
                b.add_to_list(dock_f, 0)
                b.add_to_list(dock_sf, 0)
                b.add_to_list(dock_t0, timer())
                b.add_to_list(dock_dir, 1)
            with dk_ex_n:
                b.add_to_list(dock_f, 1)
                b.add_to_list(dock_sf, 1)
                b.add_to_list(dock_t0, 0)
                b.add_to_list(dock_dir, 0)
        b.add_to_list(state.win_app, app_name)
        with b.if_(app_name.eq("term")):
            b.add_to_list(state.win_title, "Terminal")
            b.set_vars([(wm_nx, 24), (wm_ny, 18), (wm_nw, 344), (wm_nh, 224)])
        with b.if_(letter_of(1, app_name).eq("a")):
            b.set_var(wm_pid, letter_of(4, app_name) + 0)
            b.add_to_list(state.win_title, state.vm_app_title)
            b.set_vars(
                [
                    (wm_nx, 40 + (wm_pid - 1) * 48),
                    (wm_ny, 20 + (wm_pid - 1) * 26),
                    (wm_nw, state.vm_app_w + 2 * DESK_BORDER),
                    (wm_nh, state.vm_app_h + wm_hdr_h + wm_bpad),
                ]
            )
            b.clamp_var(wm_nw, wm_min_w, SCREEN_W - 20)
            b.clamp_var(wm_nh, wm_min_h, SCREEN_H - dk_bar_h - 8)
            with b.if_(wm_nx + wm_nw > SCREEN_W):
                b.set_var(wm_nx, SCREEN_W - wm_nw)
            with b.if_(wm_ny + wm_nh > SCREEN_H - dk_bar_h):
                b.set_var(wm_ny, SCREEN_H - dk_bar_h - wm_nh)
        b.add_to_list(state.win_x, wm_nx)
        b.add_to_list(state.win_y, wm_ny)
        b.add_to_list(state.win_w, wm_nw)
        b.add_to_list(state.win_h, wm_nh)
        b.add_to_list(state.win_cx, wm_nx + DESK_BORDER)
        b.add_to_list(state.win_cy, wm_ny + wm_hdr_h)
        b.add_to_list(state.win_cw, wm_nw - 2 * DESK_BORDER)
        b.add_to_list(state.win_ch, wm_nh - wm_hdr_h - wm_bpad)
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
        with b.if_else(state.wm_env.eq("desktop")) as (do_pop, no_pop):
            with do_pop:
                b.call(sync_dock_proc, 1)
                b.set_vars(
                    [
                        (wa_kind, 1),
                        (wa_win_id, state.wm_focus_id),
                        (wa_t0, timer()),
                        (wa_dur, ANIM_OPEN_DUR),
                        (wa_sx, wm_nx + wm_nw * 0.5),
                        (wa_sy, wm_ny + wm_nh * 0.5),
                        (wa_sw, 0),
                        (wa_sh, 0),
                        (wa_sr, wm_win_r),
                        (wa_tx, wm_nx),
                        (wa_ty, wm_ny),
                        (wa_tw, wm_nw),
                        (wa_th, wm_nh),
                        (wa_er, wm_win_r),
                        (wa_cx, wm_nx + wm_nw * 0.5),
                        (wa_cy, wm_ny + wm_nh * 0.5),
                        (wa_cw, 0),
                        (wa_ch, 0),
                        (wa_cr, wm_win_r),
                        (wa_alpha, 0),
                        (wa_alpha_s, 0),
                    ]
                )
                b.call(wa_store_proc)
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
                (state.wm_active, 0),
                (state.wm_focus_id, 0),
                (wm_prefix, 0),
                (drag_active, 0),
                (snap_zone, 0),
                (resize_active, 0),
                (lnch_open, 0),
                (wm_hover_id, 0),
                (wm_hover_dirty, 0),
                (wm_ms_capture, ""),
                (state.wm_ms_busy, 0),
                (wm_hdr_click_id, 0),
                (wm_hdr_click_t, -10),
                (state.os_mode, "tty"),
                (state.vp_x, 0),
                (state.vp_y, 0),
                (state.vp_w, SCREEN_W),
                (state.vp_h, SCREEN_H),
                (state.vp_focused, 1),
                (state.vp_app, ""),
                (state.vp_anim, 0),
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
        b.set_var(wa_wid_tmp, state.win_id[slot])
        b.set_var(wa_idx, wa_wids.item_num(wa_wid_tmp))
        with b.if_((wa_idx > 0).and_(wa_kinds[wa_idx].eq(3))):
            b.stop_this_script()
        b.set_var(wm_slot, slot)
        with b.if_else(wa_idx > 0) as (mx_wa, mx_win):
            with mx_wa:
                b.call(sample_wa_proc, wa_idx)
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
                b.set_vars(
                    [
                        (wa_kind, 0),
                        (wa_win_id, wa_wid_tmp),
                        (wa_sx, state.win_x[wm_slot]),
                        (wa_sy, state.win_y[wm_slot]),
                        (wa_sw, state.win_w[wm_slot]),
                        (wa_sh, state.win_h[wm_slot]),
                    ]
                )
                with b.if_else(state.win_max[wm_slot].eq(1)) as (msr_y, msr_n):
                    with msr_y:
                        b.set_var(wa_sr, 0)
                    with msr_n:
                        b.set_var(wa_sr, wm_win_r)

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
                        (wa_th, SCREEN_H - dk_bar_h),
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
                        (wa_er, wm_win_r),
                    ]
                )
                b.replace_item(state.win_max, wm_slot, 0)

        with b.if_else((wa_kind.eq(2)).and_(wa_win_id.eq(wa_wid_tmp))) as (mx_rev, mx_new):
            with mx_rev:
                b.call(
                    rect_dist_proc,
                    state.win_rx[wm_slot],
                    state.win_ry[wm_slot],
                    state.win_rw[wm_slot],
                    state.win_rh[wm_slot],
                    0,
                    0,
                    SCREEN_W,
                    SCREEN_H - dk_bar_h,
                )
                b.set_var(an_span, an_tmp)
                with b.if_else(an_span >= 1) as (mxs_y, mxs_n):
                    with mxs_y:
                        b.call(rect_dist_proc, wa_sx, wa_sy, wa_sw, wa_sh, wa_tx, wa_ty, wa_tw, wa_th)
                        b.call(scale_dur_proc, an_tmp, an_span, ANIM_MORPH_DUR)
                        b.set_var(wa_dur, an_tmp)
                    with mxs_n:
                        b.set_var(wa_dur, ANIM_MORPH_DUR * an_e)
                        b.max_to(wa_dur, ANIM_MIN_REV_DUR, wa_dur)
            with mx_new:
                b.set_var(wa_dur, ANIM_MORPH_DUR)

        b.set_vars(
            [
                (wa_kind, 2),
                (wa_win_id, wa_wid_tmp),
                (wa_t0, timer()),
                (wa_cx, wa_sx),
                (wa_cy, wa_sy),
                (wa_cw, wa_sw),
                (wa_ch, wa_sh),
                (wa_cr, wa_sr),
                (wa_alpha, 0),
                (wa_alpha_s, 0),
                (wm_full_dirty, 1),
            ]
        )
        b.call(wa_store_proc)

    with b.def_proc("wm_sample_lnch_now", [], warp=True) as (sample_lnch_proc, _):
        b.set_var(an_now, timer())
        with b.if_else(lnch_anim.eq(1)) as (sl_op, sl_cl):
            with sl_op:
                with b.if_else(state.cfg_anim_scale <= 0) as (lco_i, lco_a):
                    with lco_i:
                        b.set_var(lnch_el, 999)
                    with lco_a:
                        b.set_var(lnch_el, (an_now - lnch_t0) / state.cfg_anim_scale)
                        with b.if_(lnch_el < 0):
                            b.set_var(lnch_el, 0)
                b.call(ease_emph_proc, lnch_el / lnch_dur, 0)
                b.set_vars(
                    [
                        (lnch_ch, lnch_sh + (lnch_h - lnch_sh) * an_e),
                        (lnch_coff, lnch_soff + (0 - lnch_soff) * an_e),
                    ]
                )
            with sl_cl:
                b.call(anim_prog_proc, lnch_t0, lnch_dur)
                b.call(ease_emph_proc, an_t, 0)
                b.set_vars(
                    [
                        (lnch_ch, lnch_sh + (ANIM_LNCH_MIN_H - lnch_sh) * an_e),
                        (lnch_coff, lnch_soff + (ANIM_LNCH_OFF_Y - lnch_soff) * an_e),
                    ]
                )
        b.max_to(lnch_ch, 0, lnch_ch)
        b.set_var(lnch_cy, lnch_y + (lnch_h - lnch_ch) + lnch_coff)

    with b.def_proc("wm_close_lnch_anim", [], warp=True) as (close_lnch_proc, _):
        b.set_vars([(lnch_open, 0), (wm_hover_id, 0), (lh_vis, 0), (lh_active, 0)])
        with b.if_else((lnch_anim.eq(1)).or_(lnch_anim.eq(2))) as (lc_mid, lc_full):
            with lc_mid:
                b.call(sample_lnch_proc)
                b.set_vars([(lnch_sh, lnch_ch), (lnch_soff, lnch_coff)])
                b.call(scale_dur_proc, lnch_ch - ANIM_LNCH_MIN_H, lnch_h - ANIM_LNCH_MIN_H, ANIM_LNCH_CLOSE_DUR)
                b.set_var(lnch_dur, an_tmp)
            with lc_full:
                b.set_vars(
                    [
                        (lnch_sh, lnch_h),
                        (lnch_soff, 0),
                        (lnch_ch, lnch_h),
                        (lnch_coff, 0),
                        (lnch_cy, lnch_y),
                        (lnch_dur, ANIM_LNCH_CLOSE_DUR),
                    ]
                )
        b.set_vars([(lnch_t0, timer()), (lnch_anim, 2)])

    with b.def_proc("wm_refresh_launcher", [], warp=True) as (refresh_lnch_proc, _):
        b.delete_all(lnch_labels)
        b.delete_all(lnch_kinds)
        b.delete_all(lnch_targets)
        b.delete_all(lnch_icons)
        b.delete_all(app_reg_bin)
        b.delete_all(app_reg_name)
        b.delete_all(app_reg_icon)

        # Load /etc/apps.conf (bin|name|icon)
        _emit_vfs_call(b, state, VFS_OP_READ, 1, "/etc/apps.conf")
        with b.if_((state.vfs_res_err.eq(VFS_OK)).and_(state.vfs_res_data.ne(""))):
            b.set_vars(
                [
                    (ar_raw, state.vfs_res_data),
                    (ar_len, str_length(state.vfs_res_data)),
                    (ar_i, 1),
                    (ar_seg, 0),
                    (ar_b, ""),
                    (ar_nm, ""),
                    (ar_ic, ""),
                ]
            )
            with b.repeat_until(ar_i > ar_len + 1):
                with b.if_else(ar_i <= ar_len) as (has_ac, at_aeof):
                    with has_ac:
                        b.set_var(ar_ch, letter_of(ar_i, ar_raw))
                    with at_aeof:
                        b.set_var(ar_ch, "\n")
                with b.if_else(join("a", ar_ch).eq("a\n")) as (aeol_y, aeol_n):
                    with aeol_y:
                        with b.if_(join("a", ar_b).ne("a")):
                            b.add_to_list(app_reg_bin, ar_b)
                            b.add_to_list(app_reg_name, ar_nm)
                            b.add_to_list(app_reg_icon, ar_ic)
                        b.set_vars([(ar_seg, 0), (ar_b, ""), (ar_nm, ""), (ar_ic, "")])
                    with aeol_n:
                        with b.if_(join("a", ar_ch).ne("a\r")):
                            with b.if_else(join("a", ar_ch).eq("a|")) as (is_bar, not_bar):
                                with is_bar:
                                    b.change_var(ar_seg, 1)
                                with not_bar:
                                    with b.if_(ar_seg.eq(0)):
                                        b.set_var(ar_b, join(ar_b, ar_ch))
                                    with b.if_(ar_seg.eq(1)):
                                        b.set_var(ar_nm, join(ar_nm, ar_ch))
                                    with b.if_(ar_seg.eq(2)):
                                        b.set_var(ar_ic, join(ar_ic, ar_ch))
                b.change_var(ar_i, 1)

        for lbl, kind, tgt, ic in (
            ("Terminal", "builtin", "term", "term"),
        ):
            b.add_to_list(lnch_labels, lbl)
            b.add_to_list(lnch_kinds, kind)
            b.add_to_list(lnch_targets, tgt)
            b.add_to_list(lnch_icons, ic)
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
                        b.set_var(ar_b, join("/bin/", wm_lbl))
                        b.set_var(ar_idx, app_reg_bin.item_num(ar_b))
                        with b.if_else(ar_idx > 0) as (reg_hit, reg_miss):
                            with reg_hit:
                                b.set_var(ar_nm, app_reg_name[ar_idx])
                                with b.if_(join("a", ar_nm).eq("a")):
                                    b.set_var(ar_nm, wm_top_app)
                                b.set_var(ar_ic, app_reg_icon[ar_idx])
                                with b.if_(join("a", ar_ic).eq("a")):
                                    b.set_var(ar_ic, "code")
                                b.add_to_list(lnch_labels, ar_nm)
                                b.add_to_list(lnch_icons, ar_ic)
                            with reg_miss:
                                b.add_to_list(lnch_labels, wm_top_app)
                                b.add_to_list(lnch_icons, wm_top_app)
                        b.add_to_list(lnch_kinds, "ps")
                        b.add_to_list(lnch_targets, ar_b)
                b.change_var(wm_i, 1)
        b.add_to_list(lnch_labels, "Install")
        b.add_to_list(lnch_kinds, "install")
        b.add_to_list(lnch_targets, "install")
        b.add_to_list(lnch_icons, "install")
        b.set_vars(
            [
                (lnch_x, DESK_DOCK_X),
                (lnch_w, round_(164 * wm_sc)),
                (lnch_h, round_(32 * wm_sc) + lnch_labels.length() * lnch_row_h),
            ]
        )
        b.set_var(lnch_y, SCREEN_H - dk_bar_h - lnch_h)
        with b.if_(lnch_y < 8):
            b.set_var(lnch_y, 8)

    with b.def_proc("wm_open_lnch_anim", [], warp=True) as (open_lnch_proc, _):
        b.call(refresh_lnch_proc)
        with b.if_else((lnch_anim.eq(1)).or_(lnch_anim.eq(2))) as (lo_mid, lo_new):
            with lo_mid:
                b.call(sample_lnch_proc)
                b.set_vars([(lnch_sh, lnch_ch), (lnch_soff, lnch_coff)])
                b.call(scale_dur_proc, lnch_h - lnch_ch, lnch_h - ANIM_LNCH_MIN_H, ANIM_LNCH_OPEN_DUR)
                b.set_var(lnch_dur, an_tmp)
            with lo_new:
                b.set_vars(
                    [
                        (lnch_sh, ANIM_LNCH_MIN_H),
                        (lnch_soff, ANIM_LNCH_OFF_Y),
                        (lnch_ch, ANIM_LNCH_MIN_H),
                        (lnch_coff, ANIM_LNCH_OFF_Y),
                        (lnch_cy, lnch_y + (lnch_h - ANIM_LNCH_MIN_H) + ANIM_LNCH_OFF_Y),
                        (lnch_dur, ANIM_LNCH_OPEN_DUR),
                    ]
                )
        b.set_vars(
            [
                (lnch_open, 1),
                (wm_hover_id, 101),
                (lh_vis, 1),
                (lh_active, 0),
                (lh_sy, lnch_y + lnch_hdr_h),
                (lh_ey, lnch_y + lnch_hdr_h),
                (lh_cy, lnch_y + lnch_hdr_h),
                (lnch_t0, timer()),
                (lnch_el, 0),
                (lnch_anim, 1),
                (wm_hover_dirty, 1),
            ]
        )

    b.set_column("wm_tick", header_note="WM INPUT ROUTING, HOTKEYS, FOCUS & DRAG")

    with b.def_proc("wm_tick", [], warp=True) as (wm_tick_proc, _):
        with b.if_(state.os_mode.ne("gui")):
            b.set_vars(
                [
                    (state.wm_wheel_target, "term"),
                    (state.wm_kb_target, "term"),
                    (state.wm_ms_target, ""),
                    (state.wm_ms_busy, 0),
                ]
            )
            b.stop_this_script()

        b.set_vars(
            [
                (state.wm_kb_target, ""),
                (state.wm_ms_target, ""),
                (state.wm_wheel_target, ""),
                (state.wm_ms_busy, 0),
            ]
        )
        with b.if_((state.os_fps_changed.eq(1)).and_(state.cfg_show_fps.eq(1))):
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
                    .and_(state.ms_x >= state.win_x[wm_i])
                    .and_(state.ms_x < state.win_x[wm_i] + state.win_w[wm_i])
                    .and_(state.ms_y >= state.win_y[wm_i])
                    .and_(state.ms_y < state.win_y[wm_i] + state.win_h[wm_i])
                ):
                    b.set_var(wa_idx, wa_wids.item_num(state.win_id[wm_i]))
                    with b.if_((wa_idx.eq(0)).or_((wa_kinds[wa_idx].ne(3)).and_(wa_kinds[wa_idx].ne(4)))):
                        b.set_var(wm_hit, wm_i)
                b.change_var(wm_i, -1)
            with b.if_else(wm_hit > 0) as (wh_y, wh_n):
                with wh_y:
                    b.set_var(state.wm_wheel_target, state.win_app[wm_hit])
                with wh_n:
                    b.set_var(wm_slot, state.win_id.item_num(state.wm_focus_id))
                    with b.if_(wm_slot > 0):
                        b.set_var(state.wm_wheel_target, state.win_app[wm_slot])

        # Shared keyboard & `-prefix mode (tilewm + desktop) + Esc closes App Launcher
        with b.if_(state.kb_evt_type.length() > 0):
            b.set_vars([(wm_ev_t, state.kb_evt_type[1]), (wm_ev_v, state.kb_evt_val[1])])
            with b.if_else(wm_prefix.eq(1)) as (in_pref, no_pref):
                with in_pref:
                    b.set_vars([(wm_prefix, 0), (wm_bar_dirty, 1)])
                    with b.if_((wm_ev_t.eq(KB_CHAR)).and_(wm_ev_v.eq("t"))):
                        b.call(open_app_proc, "term")
                        b.stop_this_script()
                    with b.if_((wm_ev_t.eq(KB_CHAR)).and_(wm_ev_v.eq("f"))):
                        b.delete_all(state.vm_args)
                        b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, "/bin/files.ps"), (state.vm_req_arg, "")])
                        b.broadcast_and_wait("vm:cmd")
                        b.stop_this_script()
                    with b.if_((wm_ev_t.eq(KB_CHAR)).and_(wm_ev_v.eq("e"))):
                        b.delete_all(state.vm_args)
                        b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, "/bin/editor.ps"), (state.vm_req_arg, "")])
                        b.broadcast_and_wait("vm:cmd")
                        b.stop_this_script()
                    with b.if_((wm_ev_t.eq(KB_CHAR)).and_(wm_ev_v.eq("v"))):
                        b.delete_all(state.vm_args)
                        b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, "/bin/vector.ps"), (state.vm_req_arg, "")])
                        b.broadcast_and_wait("vm:cmd")
                        b.stop_this_script()
                    with b.if_((state.wm_env.eq("desktop")).and_(wm_ev_t.eq(KB_CHAR)).and_(wm_ev_v.eq("a"))):
                        with b.if_else(lnch_open.eq(1)) as (la_cl, la_op):
                            with la_cl:
                                b.call(close_lnch_proc)
                            with la_op:
                                b.call(open_lnch_proc)
                        b.stop_this_script()
                    with b.if_((state.wm_env.eq("desktop")).and_(wm_ev_t.eq(KB_CHAR)).and_(wm_ev_v.eq("m"))):
                        b.set_var(wm_slot, state.win_id.item_num(state.wm_focus_id))
                        with b.if_(wm_slot > 0):
                            b.call(minimize_slot_proc, wm_slot)
                        b.stop_this_script()
                    with b.if_(
                        ((wm_ev_t.eq(KB_CHAR)).and_(wm_ev_v.eq("n")))
                        .or_(wm_ev_t.eq(KB_LEFT))
                        .or_(wm_ev_t.eq(KB_RIGHT))
                    ):
                        with b.if_else(state.wm_env.eq("desktop")) as (sw_d, sw_t):
                            with sw_d:
                                b.set_var(wm_n, dock_ids.length())
                                with b.if_(wm_n > 0):
                                    b.set_var(wm_slot, dock_ids.item_num(state.wm_focus_id))
                                    with b.if_else(wm_ev_t.eq(KB_LEFT)) as (st_l, st_r):
                                        with st_l:
                                            b.change_var(wm_slot, -1)
                                            with b.if_(wm_slot < 1):
                                                b.set_var(wm_slot, wm_n)
                                        with st_r:
                                            b.change_var(wm_slot, 1)
                                            with b.if_(wm_slot > wm_n):
                                                b.set_var(wm_slot, 1)
                                    b.set_var(an_tmp, dock_ids[wm_slot])
                                    b.set_var(wm_hit, state.win_id.item_num(an_tmp))
                                    with b.if_(wm_hit > 0):
                                        b.set_var(wa_idx, wa_wids.item_num(an_tmp))
                                        with b.if_else(
                                            (state.win_min[wm_hit].eq(1)).or_((wa_idx > 0).and_(wa_kinds[wa_idx].eq(4)))
                                        ) as (sw_unm, sw_vis):
                                            with sw_unm:
                                                b.call(unminimize_slot_proc, wm_hit)
                                            with sw_vis:
                                                b.call(raise_slot_proc, wm_hit)
                                                b.call(sync_dock_proc, 1)
                                                b.set_var(wm_full_dirty, 1)
                            with sw_t:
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
                    with b.if_((wm_ev_t.eq(KB_CHAR)).and_(wm_ev_v.eq("c"))):
                        b.set_var(wm_slot, state.win_id.item_num(state.wm_focus_id))
                        with b.if_(wm_slot > 0):
                            b.call(close_slot_proc, wm_slot)
                        b.stop_this_script()
                    with b.if_((wm_ev_t.eq(KB_CHAR)).and_(wm_ev_v.eq("q"))):
                        b.call(exit_tty_proc)
                        b.stop_this_script()
                    # Repeated Esc or unknown char simply cancels prefix
                    b.stop_this_script()
                with no_pref:
                    with b.if_((wm_ev_t.eq(KB_CHAR)).and_(wm_ev_v.eq("`")).and_(state.kb_shift.eq(0))):
                        b.set_vars([(wm_prefix, 1), (wm_bar_dirty, 1)])
                        b.stop_this_script()
                    with b.if_((state.wm_env.eq("desktop")).and_(lnch_open.eq(1)).and_(wm_ev_t.eq(KB_ESCAPE))):
                        b.call(close_lnch_proc)
                        b.stop_this_script()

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
                                b.delete_all(state.vm_args)
                                b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, "/bin/files.ps"), (state.vm_req_arg, "")])
                                b.broadcast_and_wait("vm:cmd")
                            with b.if_((state.ms_x >= 166).and_(state.ms_x < 212)):
                                b.delete_all(state.vm_args)
                                b.set_vars([(state.vm_req_op, "run_file"), (state.vm_req_path, "/bin/editor.ps"), (state.vm_req_arg, "")])
                                b.broadcast_and_wait("vm:cmd")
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

            b.set_var(wm_slot, state.win_id.item_num(state.wm_focus_id))
            with b.if_(wm_slot > 0):
                b.set_var(state.wm_kb_target, state.win_app[wm_slot])
                b.call(set_vp_proc, wm_slot)
            b.stop_this_script()

        # ---------------- DESKTOP ----------------
        with b.if_(drag_active > 0):
            b.set_vars([(state.wm_ms_busy, 1), (wm_ms_capture, ""), (state.wm_ms_target, "")])
            b.set_var(wm_n, state.win_id.length())
            with b.if_else(state.ms_down.eq(0)) as (drag_end, drag_cont):
                with drag_end:
                    with b.if_((drag_active.eq(1)).and_(wm_n > 0).and_(snap_zone > 0)):
                        with b.if_else(snap_zone.eq(3)) as (sn_max, sn_lr):
                            with sn_max:
                                b.call(toggle_max_proc, wm_n)
                            with sn_lr:
                                b.set_vars([(wm_nw, round_(SCREEN_W * 0.5)), (wm_nh, SCREEN_H - dk_bar_h), (wm_ny, 0)])
                                with b.if_else(snap_zone.eq(1)) as (sn_l, sn_r):
                                    with sn_l:
                                        b.set_var(wm_nx, 0)
                                    with sn_r:
                                        b.set_vars([(wm_nx, wm_nw), (wm_nw, SCREEN_W - wm_nw)])
                                b.replace_item(state.win_x, wm_n, wm_nx)
                                b.replace_item(state.win_y, wm_n, wm_ny)
                                b.replace_item(state.win_w, wm_n, wm_nw)
                                b.replace_item(state.win_h, wm_n, wm_nh)
                                b.replace_item(state.win_cx, wm_n, wm_nx + DESK_BORDER)
                                b.replace_item(state.win_cy, wm_n, wm_ny + wm_hdr_h)
                                b.replace_item(state.win_cw, wm_n, wm_nw - 2 * DESK_BORDER)
                                b.replace_item(state.win_ch, wm_n, wm_nh - wm_hdr_h - wm_bpad)
                                b.call(mark_dirty_proc, wm_n)
                        b.set_var(wm_full_dirty, 1)
                    b.set_vars([(drag_active, 0), (snap_zone, 0)])
                with drag_cont:
                    with b.if_((drag_active.eq(2)).and_(wm_n > 0)):
                        with b.if_(
                            (abs_(state.ms_x - drag_old_x) >= 7).or_(abs_(state.ms_y - drag_old_y) >= 7)
                        ):
                            b.set_vars([(wm_nw, state.win_rw[wm_n]), (wm_nh, state.win_rh[wm_n])])
                            b.clamp_var(wm_nw, wm_min_w, SCREEN_W)
                            b.clamp_var(wm_nh, wm_min_h, SCREEN_H - dk_bar_h)
                            b.set_var(
                                drag_off_x,
                                round_(((state.ms_x - state.win_x[wm_n]) / state.win_w[wm_n]) * wm_nw),
                            )
                            b.clamp_var(drag_off_x, 8, wm_nw - 8)
                            b.set_var(drag_off_y, state.ms_y - state.win_y[wm_n])
                            b.clamp_var(drag_off_y, 2, wm_hdr_h - 2)
                            b.set_vars([(wm_nx, state.ms_x - drag_off_x), (wm_ny, state.ms_y - drag_off_y)])
                            b.clamp_var(wm_nx, 0, SCREEN_W - wm_nw)
                            b.clamp_var(wm_ny, 0, SCREEN_H - dk_bar_h - wm_nh)
                            b.replace_item(state.win_max, wm_n, 0)
                            b.replace_item(state.win_x, wm_n, wm_nx)
                            b.replace_item(state.win_y, wm_n, wm_ny)
                            b.replace_item(state.win_w, wm_n, wm_nw)
                            b.replace_item(state.win_h, wm_n, wm_nh)
                            b.replace_item(state.win_cx, wm_n, wm_nx + DESK_BORDER)
                            b.replace_item(state.win_cy, wm_n, wm_ny + wm_hdr_h)
                            b.replace_item(state.win_cw, wm_n, wm_nw - 2 * DESK_BORDER)
                            b.replace_item(state.win_ch, wm_n, wm_nh - wm_hdr_h - wm_bpad)
                            b.call(mark_dirty_proc, wm_n)
                            b.set_vars([(drag_active, 1), (drag_old_x, wm_nx - 1), (drag_old_y, wm_ny), (wm_full_dirty, 1)])
                    with b.if_((drag_active.eq(1)).and_(state.ms_moved.eq(1)).and_(wm_n > 0)):
                        b.set_var(wm_nx, state.ms_x - drag_off_x)
                        b.set_var(wm_ny, state.ms_y - drag_off_y)
                        b.clamp_var(wm_nx, 0, SCREEN_W - state.win_w[wm_n])
                        b.clamp_var(wm_ny, 0, SCREEN_H - dk_bar_h - state.win_h[wm_n])
                        b.replace_item(state.win_x, wm_n, wm_nx)
                        b.replace_item(state.win_y, wm_n, wm_ny)
                        b.replace_item(state.win_cx, wm_n, wm_nx + DESK_BORDER)
                        b.replace_item(state.win_cy, wm_n, wm_ny + wm_hdr_h)
                        b.set_vars([(an_tmp, snap_zone), (snap_zone, 0)])
                        with b.if_else(state.ms_x <= 14) as (sz_l, sz_nl):
                            with sz_l:
                                b.set_var(snap_zone, 1)
                            with sz_nl:
                                with b.if_else(state.ms_x >= SCREEN_W - 14) as (sz_r, sz_nr):
                                    with sz_r:
                                        b.set_var(snap_zone, 2)
                                    with sz_nr:
                                        with b.if_(state.ms_y <= 14):
                                            b.set_var(snap_zone, 3)
                        with b.if_(snap_zone.ne(an_tmp)):
                            b.set_var(wm_full_dirty, 1)
            b.stop_this_script()

        with b.if_(resize_active.eq(1)):
            b.set_vars([(state.wm_ms_busy, 1), (wm_ms_capture, ""), (state.wm_ms_target, "")])
            b.set_var(wm_n, state.win_id.length())
            with b.if_else(state.ms_down.eq(0)) as (res_end, res_cont):
                with res_end:
                    b.set_var(resize_active, 0)
                with res_cont:
                    with b.if_((state.ms_moved.eq(1)).and_(wm_n > 0)):
                        b.set_vars([(wm_nw, resize_orig_w), (wm_nh, resize_orig_h)])
                        with b.if_((resize_mode.eq(1)).or_(resize_mode.eq(3))):
                            b.set_var(wm_nw, resize_orig_w + (state.ms_x - resize_start_x))
                        with b.if_((resize_mode.eq(2)).or_(resize_mode.eq(3))):
                            b.set_var(wm_nh, resize_orig_h + (state.ms_y - resize_start_y))
                        b.clamp_var(wm_nw, wm_min_w, SCREEN_W - state.win_x[wm_n])
                        b.clamp_var(wm_nh, wm_min_h, SCREEN_H - dk_bar_h - state.win_y[wm_n])
                        b.replace_item(state.win_w, wm_n, wm_nw)
                        b.replace_item(state.win_h, wm_n, wm_nh)
                        b.replace_item(state.win_cw, wm_n, wm_nw - 2 * DESK_BORDER)
                        b.replace_item(state.win_ch, wm_n, wm_nh - wm_hdr_h - wm_bpad)
                        b.call(mark_dirty_proc, wm_n)
            b.stop_this_script()

        # App Launcher click interception (consumes click so nothing leaks underneath)
        with b.if_((lnch_open.eq(1)).and_(state.ms_pressed.eq(1))):
            b.set_vars([(state.wm_ms_busy, 1), (wm_ms_capture, "")])
            with b.if_else(
                (state.ms_x >= lnch_x + round_(6 * wm_sc))
                .and_(state.ms_x < lnch_x + lnch_w - round_(6 * wm_sc))
                .and_(state.ms_y >= lnch_y + lnch_hdr_h)
                .and_(state.ms_y < lnch_y + lnch_h - round_(6 * wm_sc))
            ) as (in_litems, out_litems):
                with in_litems:
                    b.set_var(wm_k, floor((state.ms_y - (lnch_y + lnch_hdr_h)) / lnch_row_h) + 1)
                    b.call(close_lnch_proc)
                    with b.if_((wm_k >= 1).and_(wm_k <= lnch_targets.length())):
                        with b.if_else(lnch_kinds[wm_k].eq("builtin")) as (is_bi, is_other):
                            with is_bi:
                                b.call(open_app_proc, lnch_targets[wm_k])
                            with is_other:
                                with b.if_else(lnch_kinds[wm_k].eq("install")) as (is_inst, is_ps):
                                    with is_inst:
                                        b.set_var(state.app_install_pending, 1)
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
                with b.if_else(state.ms_y >= SCREEN_H - dk_bar_h) as (in_dbar, in_desk):
                    with in_dbar:
                        b.set_var(state.wm_ms_busy, 1)
                        # Apps pill
                        with b.if_((state.ms_x >= DESK_DOCK_X + round_(6 * wm_sc)).and_(state.ms_x < DESK_DOCK_X + round_(6 * wm_sc) + dk_apps_w)):
                            b.call(open_lnch_proc)
                            b.stop_this_script()
                        # TTY pill
                        with b.if_((state.cfg_show_tty.eq(1)).and_(state.ms_x >= dk_tty_x).and_(state.ms_x < dk_tty_x + dk_tty_w)):
                            b.call(exit_tty_proc)
                            b.stop_this_script()
                        # Open window pills in stable DOCK_IDS order (cumulative width with dock_f)
                        b.set_var(wm_n, dock_ids.length())
                        with b.if_(wm_n > 0):
                            b.set_var(wm_tw, floor(dk_tabs_span / wm_n) - dk_tab_gap)
                            b.clamp_var(wm_tw, dk_tab_min_w, dk_tab_max_w)
                            b.set_vars([(dk_cur_x, dk_tabs_x), (wm_i, 1)])
                            with b.repeat_until(wm_i > wm_n):
                                b.set_var(dk_cur_w, wm_tw * dock_f[wm_i])
                                with b.if_((state.ms_x >= dk_cur_x).and_(state.ms_x < dk_cur_x + dk_cur_w)):
                                    b.set_var(an_tmp, dock_ids[wm_i])
                                    b.set_var(wa_idx, wa_wids.item_num(an_tmp))
                                    with b.if_((wa_idx > 0).and_(wa_kinds[wa_idx].eq(3))):
                                        b.stop_this_script()
                                    b.set_var(wm_slot, state.win_id.item_num(an_tmp))
                                    with b.if_(wm_slot > 0):
                                        with b.if_else((state.win_min[wm_slot].eq(1)).or_((wa_idx > 0).and_(wa_kinds[wa_idx].eq(4)))) as (dk_unm, dk_vis):
                                            with dk_unm:
                                                b.call(unminimize_slot_proc, wm_slot)
                                            with dk_vis:
                                                with b.if_else((an_tmp.eq(state.wm_focus_id)).or_((wa_idx > 0).and_(wa_kinds[wa_idx].eq(5)))) as (dk_min, dk_foc):
                                                    with dk_min:
                                                        b.call(minimize_slot_proc, wm_slot)
                                                    with dk_foc:
                                                        b.call(raise_slot_proc, wm_slot)
                                                        b.call(sync_dock_proc, 1)
                                                        b.set_var(wm_full_dirty, 1)
                                    b.stop_this_script()
                                b.change_var(dk_cur_x, (wm_tw + dk_tab_gap) * dock_f[wm_i])
                                b.change_var(wm_i, 1)
                        b.stop_this_script()
                    with in_desk:
                        b.set_vars([(wm_n, state.win_id.length()), (wm_i, state.win_id.length()), (wm_hit, 0)])
                        with b.repeat_until((wm_i < 1).or_(wm_hit > 0)):
                            with b.if_(
                                (state.win_min[wm_i].eq(0))
                                .and_(state.ms_x >= state.win_x[wm_i])
                                .and_(state.ms_x < state.win_x[wm_i] + state.win_w[wm_i])
                                .and_(state.ms_y >= state.win_y[wm_i])
                                .and_(state.ms_y < state.win_y[wm_i] + state.win_h[wm_i])
                            ):
                                b.set_var(wa_idx, wa_wids.item_num(state.win_id[wm_i]))
                                with b.if_((wa_idx.eq(0)).or_((wa_kinds[wa_idx].ne(3)).and_(wa_kinds[wa_idx].ne(4)))):
                                    b.set_var(wm_hit, wm_i)
                            b.change_var(wm_i, -1)

                        with b.if_else(wm_hit > 0) as (dhit_y, dhit_n):
                            with dhit_y:
                                with b.if_((wm_hit < wm_n).or_(state.win_id[wm_hit].ne(state.wm_focus_id))):
                                    b.call(raise_slot_proc, wm_hit)
                                    b.call(sync_dock_proc, 1)
                                    b.set_var(wm_full_dirty, 1)
                                b.set_var(wm_n, state.win_id.length())
                                # Close pill button
                                with b.if_(
                                    (state.ms_y < state.win_y[wm_n] + wm_hdr_h)
                                    .and_(state.ms_x >= state.win_x[wm_n] + state.win_w[wm_n] - round_(25 * wm_sc))
                                ):
                                    b.set_var(state.wm_ms_busy, 1)
                                    b.call(close_slot_proc, wm_n)
                                    b.stop_this_script()
                                # Maximize / Restore pill button
                                with b.if_(
                                    (state.ms_y < state.win_y[wm_n] + wm_hdr_h)
                                    .and_(state.ms_x >= state.win_x[wm_n] + state.win_w[wm_n] - round_(48 * wm_sc))
                                ):
                                    b.set_var(state.wm_ms_busy, 1)
                                    b.call(toggle_max_proc, wm_n)
                                    b.stop_this_script()
                                # Minimize pill button
                                with b.if_(
                                    (state.ms_y < state.win_y[wm_n] + wm_hdr_h)
                                    .and_(state.ms_x >= state.win_x[wm_n] + state.win_w[wm_n] - wm_btn_span)
                                ):
                                    b.set_var(state.wm_ms_busy, 1)
                                    b.call(minimize_slot_proc, wm_n)
                                    b.stop_this_script()
                                # Titlebar double-click (toggle max) or drag start
                                with b.if_(state.ms_y < state.win_y[wm_n] + wm_hdr_h):
                                    b.set_var(state.wm_ms_busy, 1)
                                    b.set_var(an_now, timer())
                                    with b.if_else(
                                        (state.win_id[wm_n].eq(wm_hdr_click_id))
                                        .and_((an_now - wm_hdr_click_t) * 1000 <= state.cfg_dblclick_ms)
                                    ) as (hdr_dbl, hdr_one):
                                        with hdr_dbl:
                                            b.set_vars([(wm_hdr_click_id, 0), (wm_hdr_click_t, -10)])
                                            b.call(toggle_max_proc, wm_n)
                                        with hdr_one:
                                            b.set_vars([(wm_hdr_click_id, state.win_id[wm_n]), (wm_hdr_click_t, an_now)])
                                            b.call(finish_wa_wid_proc, state.win_id[wm_n])
                                            b.set_var(wm_n, state.win_id.length())
                                            with b.if_(wm_n > 0):
                                                with b.if_else(state.win_max[wm_n].eq(0)) as (dr_flt, dr_max):
                                                    with dr_flt:
                                                        b.set_vars(
                                                            [
                                                                (drag_active, 1),
                                                                (snap_zone, 0),
                                                                (drag_off_x, state.ms_x - state.win_x[wm_n]),
                                                                (drag_off_y, state.ms_y - state.win_y[wm_n]),
                                                                (drag_old_x, state.win_x[wm_n]),
                                                                (drag_old_y, state.win_y[wm_n]),
                                                            ]
                                                        )
                                                    with dr_max:
                                                        b.set_vars(
                                                            [
                                                                (drag_active, 2),
                                                                (snap_zone, 0),
                                                                (drag_old_x, state.ms_x),
                                                                (drag_old_y, state.ms_y),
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
                                        b.call(finish_wa_wid_proc, state.win_id[wm_n])
                                        b.set_var(wm_n, state.win_id.length())
                                        with b.if_(wm_n > 0):
                                            b.set_vars(
                                                [
                                                    (state.wm_ms_busy, 1),
                                                    (resize_active, 1),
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
                                with b.if_(state.wm_focus_id.ne(0)):
                                    b.set_vars([(state.wm_focus_id, 0), (wm_full_dirty, 1)])
                                    b.call(sync_dock_proc, 1)
                                with b.if_(lnch_open.eq(1)):
                                    b.call(close_lnch_proc)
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
                        .and_(state.ms_x >= lnch_x + round_(6 * wm_sc))
                        .and_(state.ms_x < lnch_x + lnch_w - round_(6 * wm_sc))
                        .and_(state.ms_y >= lnch_y + lnch_hdr_h)
                        .and_(state.ms_y < lnch_y + lnch_h - round_(6 * wm_sc))
                    ) as (hov_lnch, hov_rest):
                        with hov_lnch:
                            b.set_var(wm_new_hover, 100 + floor((state.ms_y - (lnch_y + lnch_hdr_h)) / lnch_row_h) + 1)
                        with hov_rest:
                            with b.if_else(state.ms_y >= SCREEN_H - dk_mb - dk_h) as (
                                hov_dock,
                                hov_win,
                            ):
                                with hov_dock:
                                    with b.if_(
                                        (state.ms_x >= DESK_DOCK_X + round_(6 * wm_sc))
                                        .and_(state.ms_x < DESK_DOCK_X + round_(6 * wm_sc) + dk_apps_w)
                                        .and_(state.ms_y < SCREEN_H - dk_mb - dk_pad)
                                    ):
                                        b.set_var(wm_new_hover, 1)
                                    with b.if_(
                                        (state.cfg_show_tty.eq(1))
                                        .and_(state.ms_x >= dk_tty_x)
                                        .and_(state.ms_x < dk_tty_x + dk_tty_w)
                                        .and_(state.ms_y < SCREEN_H - dk_mb - dk_pad)
                                    ):
                                        b.set_var(wm_new_hover, 2)
                                    b.set_var(wm_n, dock_ids.length())
                                    with b.if_((wm_new_hover.eq(0)).and_(wm_n > 0)):
                                        b.set_var(wm_tw, floor(dk_tabs_span / wm_n) - dk_tab_gap)
                                        b.clamp_var(wm_tw, dk_tab_min_w, dk_tab_max_w)
                                        b.set_vars([(dk_cur_x, dk_tabs_x), (wm_i, 1)])
                                        with b.repeat_until(wm_i > wm_n):
                                            b.set_var(dk_cur_w, wm_tw * dock_f[wm_i])
                                            with b.if_(
                                                (state.ms_x >= dk_cur_x).and_(state.ms_x < dk_cur_x + dk_cur_w)
                                            ):
                                                b.set_var(wm_new_hover, 10 + wm_i)
                                            b.change_var(dk_cur_x, (wm_tw + dk_tab_gap) * dock_f[wm_i])
                                            b.change_var(wm_i, 1)
                                with hov_win:
                                    b.set_var(wm_n, state.win_id.length())
                                    with b.if_((wm_n > 0).and_(state.win_min[wm_n].eq(0)).and_(state.win_id[wm_n].eq(state.wm_focus_id))):
                                        with b.if_(
                                            (state.ms_y >= state.win_y[wm_n] + round_(3 * wm_sc))
                                            .and_(state.ms_y < state.win_y[wm_n] + wm_hdr_h - round_(3 * wm_sc))
                                        ):
                                            with b.if_else(
                                                (state.ms_x >= state.win_x[wm_n] + state.win_w[wm_n] - round_(25 * wm_sc))
                                                .and_(state.ms_x < state.win_x[wm_n] + state.win_w[wm_n] - round_(5 * wm_sc))
                                            ) as (hc_y, hc_n):
                                                with hc_y:
                                                    b.set_var(wm_new_hover, 31)
                                                with hc_n:
                                                    with b.if_else(
                                                        (state.ms_x >= state.win_x[wm_n] + state.win_w[wm_n] - round_(48 * wm_sc))
                                                        .and_(state.ms_x < state.win_x[wm_n] + state.win_w[wm_n] - round_(27 * wm_sc))
                                                    ) as (hm_y, hm_n):
                                                        with hm_y:
                                                            b.set_var(wm_new_hover, 30)
                                                        with hm_n:
                                                            with b.if_(
                                                                (state.ms_x >= state.win_x[wm_n] + state.win_w[wm_n] - wm_btn_span)
                                                                .and_(state.ms_x < state.win_x[wm_n] + state.win_w[wm_n] - round_(49 * wm_sc))
                                                            ):
                                                                b.set_var(wm_new_hover, 29)
                    with b.if_(wm_new_hover.ne(wm_hover_id)):
                        with b.if_else((wm_new_hover >= 100).or_(wm_hover_id >= 100)) as (hd_l, hd_o):
                            with hd_l:
                                with b.if_(wm_new_hover >= 101):
                                    b.set_var(an_tmp, lnch_y + lnch_hdr_h + (wm_new_hover - 101) * lnch_row_h)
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

    b.set_column("wm_draw", header_note="WM Z-ORDER PAINTER RENDERER & OCCLUSION CULLING")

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
        with b.if_((app_arg.eq("files")).or_(contains(label_arg, "files"))):
            b.set_var(wm_icon_id, ICON_FILES)
            b.stop_this_script()
        with b.if_((app_arg.eq("edit")).or_(contains(label_arg, "editor"))):
            b.set_var(wm_icon_id, ICON_EDIT)
            b.stop_this_script()
        with b.if_((app_arg.eq("gear")).or_(contains(label_arg, "settings"))):
            b.set_var(wm_icon_id, ICON_GEAR)
            b.stop_this_script()
        with b.if_((app_arg.eq("cube")).or_(contains(label_arg, "cube"))):
            b.set_var(wm_icon_id, ICON_CUBE)
            b.stop_this_script()
        with b.if_((app_arg.eq("paint")).or_(contains(label_arg, "paint"))):
            b.set_var(wm_icon_id, ICON_PAINT)
            b.stop_this_script()
        with b.if_((app_arg.eq("vector")).or_(app_arg.eq("vec")).or_(contains(label_arg, "vec"))):
            b.set_var(wm_icon_id, ICON_VECTOR)
            b.stop_this_script()
        with b.if_(app_arg.eq("file")):
            b.set_var(wm_icon_id, ICON_FILE)
            b.stop_this_script()
        with b.if_((app_arg.eq("plus")).or_(app_arg.eq("install"))):
            b.set_var(wm_icon_id, ICON_PLUS)
            b.stop_this_script()
        b.set_var(wm_icon_id, ICON_PS)

    with b.def_proc("wm_draw_wallpaper", [], warp=True) as (draw_wall_proc, _):
        dl.clear(state.th_wall_col)
        with b.if_((state.wm_env.eq("desktop")).and_(state.th_wall_mode < 2)):
            dl.fill_rrect(368, -28, 300, 196, 32, state.th_wall1)
            with b.if_(state.th_wall_mode.eq(0)):
                dl.fill_rrect(-36, 176, 288, 212, 32, state.th_wall2)
                dl.fill_rrect(448, 216, 156, 76, 32, state.th_wall3)
        with b.if_((state.wm_env.eq("desktop")).and_(state.cfg_bg_grid.eq(1))):
            b.set_var(wm_nx, 40)
            with b.repeat_until(wm_nx >= SCREEN_W):
                dl.line(wm_nx, 0, wm_nx, SCREEN_H, 1, state.th_outline_var)
                b.change_var(wm_nx, 40)
            b.set_var(wm_ny, 40)
            with b.repeat_until(wm_ny >= SCREEN_H):
                dl.line(0, wm_ny, SCREEN_W, wm_ny, 1, state.th_outline_var)
                b.change_var(wm_ny, 40)

    with b.def_proc("wm_draw_export_banner", [], warp=True) as (draw_exp_proc, _):
        with b.if_else(state.wm_env.eq("desktop")) as (eb_desk, eb_tile):
            with eb_desk:
                with b.if_(
                    (state.exp_active.eq(1))
                    .or_(exp_anim.eq(1))
                    .or_(exp_anim.eq(2))
                    .or_(exp_anim.eq(4))
                ):
                    dl.fill_rrect(140, exp_cy, 360, 24, 12, state.th_surf_high)
                    dl.stroke_rrect(140, exp_cy, 360, 24, 12, 1, state.th_primary)
                    dl.text(join("Export: ", state.exp_title), 152, exp_cy + 7, 10, state.th_on_surface, 1)
                    dl.fill_rrect(442, exp_cy + 4, 52, 16, 8, M3_TERTIARY_CONT)
                    dl.text("Close", 451, exp_cy + 7, 9, M3_TERTIARY, 1)
            with eb_tile:
                with b.if_(state.exp_active.eq(1)):
                    dl.fill_rrect(140, 6, 360, 24, 12, state.th_surf_high)
                    dl.stroke_rrect(140, 6, 360, 24, 12, 1, state.th_primary)
                    dl.text(join("Export: ", state.exp_title), 152, 13, 10, state.th_on_surface, 1)
                    dl.fill_rrect(442, 10, 52, 16, 8, M3_TERTIARY_CONT)
                    dl.text("Close", 451, 13, 9, M3_TERTIARY, 1)

    with b.def_proc("wm_draw_win_btns_at", ["wx", "wy", "ww", "maxed", "foc", "use_hov"], warp=True) as (
        draw_btns_at_proc,
        args,
    ):
        wx, wy, ww, maxed, foc, use_hov = args
        b.set_var(wm_foc_f, foc)

        # Minimize pill button
        with b.if_else(wm_foc_f.eq(1)) as (nf_y, nf_n):
            with nf_y:
                with b.if_else((use_hov.eq(1)).and_(wm_hover_id.eq(29))) as (nh_y, nh_n):
                    with nh_y:
                        b.set_var(wm_btn_c, state.th_surf_hover)
                    with nh_n:
                        b.set_var(wm_btn_c, state.th_surf_highest)
                b.set_var(wm_tcol, state.th_on_surface)
            with nf_n:
                b.set_vars([(wm_btn_c, state.th_surf_high), (wm_tcol, state.th_muted)])
        dl.fill_rrect(wx + ww - round_(68 * wm_sc), wy + wm_btn_y, wm_btn_w, wm_btn_h, wm_btn_r, wm_btn_c)
        dl.line(wx + ww - round_(62 * wm_sc), wy + round_(12 * wm_sc), wx + ww - round_(56 * wm_sc), wy + round_(12 * wm_sc), 1.3 * wm_sc, wm_tcol)

        # Maximize / Restore pill button
        with b.if_else(wm_foc_f.eq(1)) as (mf_y, mf_n):
            with mf_y:
                with b.if_else((use_hov.eq(1)).and_(wm_hover_id.eq(30))) as (mh_y, mh_n):
                    with mh_y:
                        b.set_var(wm_btn_c, state.th_surf_hover)
                    with mh_n:
                        b.set_var(wm_btn_c, state.th_surf_highest)
                b.set_var(wm_tcol, state.th_on_surface)
            with mf_n:
                b.set_vars([(wm_btn_c, state.th_surf_high), (wm_tcol, state.th_muted)])
        dl.fill_rrect(wx + ww - round_(46 * wm_sc), wy + wm_btn_y, wm_btn_w, wm_btn_h, wm_btn_r, wm_btn_c)
        with b.if_else(maxed.eq(0)) as (ic_max, ic_res):
            with ic_max:
                dl.stroke_rect(wx + ww - round_(41 * wm_sc), wy + round_(8 * wm_sc), round_(8 * wm_sc), round_(8 * wm_sc), 1.3 * wm_sc, wm_tcol)
            with ic_res:
                dl.stroke_rect(wx + ww - round_(39 * wm_sc), wy + round_(8 * wm_sc), round_(6 * wm_sc), round_(6 * wm_sc), 1.2 * wm_sc, state.th_on_surf_var)
                dl.fill_rect(wx + ww - round_(41 * wm_sc), wy + round_(10 * wm_sc), round_(6 * wm_sc), round_(6 * wm_sc), wm_btn_c)
                dl.stroke_rect(wx + ww - round_(41 * wm_sc), wy + round_(10 * wm_sc), round_(6 * wm_sc), round_(6 * wm_sc), 1.2 * wm_sc, wm_tcol)

        # Close pill button
        with b.if_else((wm_foc_f.eq(1)).and_(use_hov.eq(1)).and_(wm_hover_id.eq(31))) as (ch_y, ch_n):
            with ch_y:
                b.set_vars([(wm_btn_c, M3_ERROR), (wm_tcol, M3_ON_ERROR)])
            with ch_n:
                with b.if_else(wm_foc_f.eq(1)) as (cf_y, cf_n):
                    with cf_y:
                        b.set_vars([(wm_btn_c, M3_TERTIARY_CONT), (wm_tcol, M3_TERTIARY)])
                    with cf_n:
                        b.set_vars([(wm_btn_c, state.th_surf_high), (wm_tcol, state.th_muted)])
        dl.fill_rrect(wx + ww - round_(24 * wm_sc), wy + wm_btn_y, wm_btn_w, wm_btn_h, wm_btn_r, wm_btn_c)
        dl.line(wx + ww - round_(18 * wm_sc), wy + round_(9 * wm_sc), wx + ww - round_(12 * wm_sc), wy + round_(15 * wm_sc), 1.3 * wm_sc, wm_tcol)
        dl.line(wx + ww - round_(12 * wm_sc), wy + round_(9 * wm_sc), wx + ww - round_(18 * wm_sc), wy + round_(15 * wm_sc), 1.3 * wm_sc, wm_tcol)

    with b.def_proc("wm_draw_win_btns", ["slot"], warp=True) as (draw_btns_proc, args):
        (slot,) = args
        with b.if_else(state.win_id[slot].eq(state.wm_focus_id)) as (bf_y, bf_n):
            with bf_y:
                b.set_var(wm_foc_f, 1)
            with bf_n:
                b.set_var(wm_foc_f, 0)
        b.call(
            draw_btns_at_proc,
            state.win_x[slot],
            state.win_y[slot],
            state.win_w[slot],
            state.win_max[slot],
            wm_foc_f,
            1,
        )

    with b.def_proc("wm_draw_launcher", [], warp=True) as (draw_lnch_proc, _):
        with b.if_else((lnch_anim.eq(1)).or_(lnch_anim.eq(2))) as (la_y, la_n):
            with la_y:
                b.set_vars([(wm_ny, lnch_cy), (wm_nh, lnch_ch)])
            with la_n:
                b.set_vars([(wm_ny, lnch_y), (wm_nh, lnch_h)])
        with b.if_(wm_nh <= 1):
            b.stop_this_script()
        b.set_var(an_tmp, round_(12 * wm_sc))
        b.min_to(an_tmp, an_tmp, wm_nh * 0.5)
        b.min_to(an_tmp, an_tmp, lnch_w * 0.5)
        b.max_to(an_tmp, 0, an_tmp)
        with b.if_((wm_nh > 4).and_(state.cfg_win_shadow.eq(1))):
            dl.fill_rrect(lnch_x + round_(2 * wm_sc), wm_ny + round_(3 * wm_sc), lnch_w, wm_nh, an_tmp, state.th_surface_dim)
        dl.fill_rrect(lnch_x, wm_ny, lnch_w, wm_nh, an_tmp, state.th_surf_high)
        with b.if_(wm_nh > 6):
            dl.clip_push(lnch_x + 2, wm_ny + 2, lnch_w - 4, wm_nh - 4)
            dl.text("Apps", lnch_x + round_(12 * wm_sc), wm_ny + round_(7 * wm_sc), lnch_fs, state.th_on_surf_var, 1)
            dl.line(lnch_x + round_(8 * wm_sc), wm_ny + round_(22 * wm_sc), lnch_x + lnch_w - round_(8 * wm_sc), wm_ny + round_(22 * wm_sc), 1, state.th_outline_var)
            with b.if_(lh_vis.eq(1)):
                dl.fill_rrect(
                    lnch_x + round_(6 * wm_sc),
                    lh_cy + (wm_ny - lnch_y),
                    lnch_w - round_(12 * wm_sc),
                    round_(20 * wm_sc),
                    round_(8 * wm_sc),
                    state.th_primary_cont,
                )
            b.set_vars([(wm_n, lnch_labels.length()), (wm_i, 1)])
            with b.repeat_until(wm_i > wm_n):
                b.set_var(wm_ry, wm_ny + lnch_hdr_h + (wm_i - 1) * lnch_row_h)
                with b.if_(lnch_anim.eq(1)):
                    b.set_var(lnch_it, (lnch_el - (wm_i - 1) * ANIM_LNCH_STAGGER) / ANIM_LNCH_ITEM_DUR)
                    b.clamp_var(lnch_it, 0, 1)
                    b.set_var(an_u, 1 - lnch_it)
                    b.set_var(lnch_ie, 1 - (an_u * an_u * an_u))
                    b.change_var(wm_ry, (1 - lnch_ie) * ANIM_LNCH_ITEM_OFF_Y * wm_sc)
                with b.if_else(wm_hover_id.eq(100 + wm_i)) as (lh_y, lh_n):
                    with lh_y:
                        b.set_var(wm_tcol, state.th_on_prim_cont)
                    with lh_n:
                        b.set_var(wm_tcol, state.th_on_surface)
                b.call(icon_for_proc, lnch_icons[wm_i], lnch_labels[wm_i])
                with b.if_else(wm_hover_id.eq(100 + wm_i)) as (li_h, li_n):
                    with li_h:
                        b.set_var(wm_btn_c, state.th_on_prim_cont)
                    with li_n:
                        b.set_var(wm_btn_c, state.th_primary)
                with b.if_else(lnch_kinds[wm_i].eq("builtin")) as (lk_b, lk_o):
                    with lk_b:
                        dl.icon(wm_icon_id, lnch_x + round_(11 * wm_sc), wm_ry + round_(5 * wm_sc), lnch_ic, wm_btn_c)
                        dl.text("sys", lnch_x + lnch_w - round_(30 * wm_sc), wm_ry + round_(6 * wm_sc), lnch_sub_fs, state.th_muted, 1)
                    with lk_o:
                        with b.if_else(lnch_kinds[wm_i].eq("install")) as (lk_inst, lk_p):
                            with lk_inst:
                                dl.icon(ICON_PLUS, lnch_x + round_(11 * wm_sc), wm_ry + round_(5 * wm_sc), lnch_ic, wm_btn_c)
                                dl.text("pkg", lnch_x + lnch_w - round_(30 * wm_sc), wm_ry + round_(6 * wm_sc), lnch_sub_fs, state.th_muted, 1)
                            with lk_p:
                                dl.icon(wm_icon_id, lnch_x + round_(11 * wm_sc), wm_ry + round_(5 * wm_sc), lnch_ic, wm_btn_c)
                                dl.text("bin", lnch_x + lnch_w - round_(30 * wm_sc), wm_ry + round_(6 * wm_sc), lnch_sub_fs, state.th_muted, 1)
                dl.text(lnch_labels[wm_i], lnch_x + round_(26 * wm_sc), wm_ry + round_(5 * wm_sc), lnch_fs, wm_tcol, 1)
                b.change_var(wm_i, 1)
            dl.clip_pop()
        dl.stroke_rrect(lnch_x, wm_ny, lnch_w, wm_nh, an_tmp, 1, state.th_outline)

    with b.def_proc("wm_draw_morph_pill", ["slot", "vx", "vy", "vw", "vh", "vr"], warp=True) as (
        draw_morph_pill_proc,
        args,
    ):
        slot, vx, vy, vw, vh, vr = args
        with b.if_(wa_alpha <= 0.02):
            b.stop_this_script()
        with b.if_else(wa_kind.eq(4)) as (pl_min, pl_unm):
            with pl_min:
                b.set_vars([(pill_bg, state.th_surf_low), (pill_bd, state.th_outline_var), (pill_fg, state.th_muted), (pill_ic, state.th_muted)])
            with pl_unm:
                b.set_vars([(pill_bg, state.th_surf_low), (pill_bd, state.th_primary), (pill_fg, state.th_muted), (pill_ic, state.th_muted)])
        with b.if_else(wa_alpha >= 0.99) as (pa_full, pa_fade):
            with pa_full:
                dl.set_alpha(1)
            with pa_fade:
                dl.set_alpha(wa_alpha)
        dl.fill_rrect(vx, vy, vw, vh, vr, pill_bg)
        dl.stroke_rrect(vx, vy, vw, vh, vr, 1, pill_bd)
        with b.if_((wa_alpha > 0.15).and_(vw >= 14 * wm_sc).and_(vh >= dk_fs)):
            b.call(icon_for_proc, state.win_app[slot], state.win_title[slot])
            b.set_var(pill_cy, vy + (vh - dk_ph) * 0.5 + (dk_ty - dk_pad))
            dl.icon(wm_icon_id, vx + round_(5 * wm_sc), pill_cy, dk_fs, pill_ic)
            with b.if_(vw > 22 * wm_sc):
                dl.clip_push(vx + round_(17 * wm_sc), vy + 1, vw - round_(21 * wm_sc), vh - 2)
                dl.text(state.win_title[slot], vx + round_(18 * wm_sc), pill_cy - 1, dk_fs, pill_fg, 1)
                dl.clip_pop()
            with b.if_(wa_kind.eq(4)):
                dl.line(
                    vx + vw * 0.5 - round_(6 * wm_sc),
                    vy + vh - round_(3 * wm_sc),
                    vx + vw * 0.5 + round_(6 * wm_sc),
                    vy + vh - round_(3 * wm_sc),
                    1,
                    state.th_outline,
                )
        dl.set_alpha(1)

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
        with b.if_(wa_alpha >= 0.99):
            b.call(draw_morph_pill_proc, slot, vx, vy, vw, vh, an_tmp)
            b.stop_this_script()
        with b.if_else(state.win_id[slot].eq(state.wm_focus_id)) as (lf_y, lf_n):
            with lf_y:
                b.set_vars(
                    [
                        (wm_foc_f, 1),
                        (wm_bcol, state.th_focus_out),
                        (wm_hcol, state.th_surf_high),
                        (wm_tcol, state.th_on_surface),
                    ]
                )
            with lf_n:
                b.set_vars(
                    [
                        (wm_foc_f, 0),
                        (wm_bcol, state.th_outline_var),
                        (wm_hcol, state.th_surf_def),
                        (wm_tcol, state.th_on_surf_var),
                    ]
                )

        # Collapsing/emerging capsule when vh <= wm_hdr_h or vw <= 2*DESK_BORDER + 4 (no text/buttons/client)
        with b.if_((vh <= wm_hdr_h).or_(vw <= DESK_BORDER * 2 + 4)):
            with b.if_((vh > 4).and_(an_tmp > 0.5).and_(wm_foc_f.eq(1)).and_(state.cfg_win_shadow.eq(1)).and_(wa_alpha <= 0.02)):
                dl.fill_rrect(
                    vx + DESK_SHADOW_DX,
                    vy + DESK_SHADOW_DY,
                    vw,
                    vh,
                    an_tmp,
                    state.th_surface_dim,
                )
            with b.if_else((wa_kind.eq(4)).or_(wa_kind.eq(5))) as (cap_m, cap_n):
                with cap_m:
                    dl.fill_rrect(vx, vy, vw, vh, an_tmp, state.th_surf_low)
                    with b.if_(wa_alpha > 0.02):
                        dl.set_alpha(1 - wa_alpha)
                    dl.stroke_rrect(vx, vy, vw, vh, an_tmp, 1, wm_bcol)
                    dl.set_alpha(1)
                with cap_n:
                    dl.fill_rrect(vx, vy, vw, vh, an_tmp, wm_hcol)
                    dl.stroke_rrect(vx, vy, vw, vh, an_tmp, 1, wm_bcol)
            b.call(draw_morph_pill_proc, slot, vx, vy, vw, vh, an_tmp)
            b.stop_this_script()

        with b.if_else(an_tmp > 0.5) as (sh_rnd, sh_sq):
            with sh_rnd:
                with b.if_((wm_foc_f.eq(1)).and_(state.cfg_win_shadow.eq(1)).and_(wa_alpha <= 0.02)):
                    dl.fill_rrect(
                        vx + DESK_SHADOW_DX,
                        vy + DESK_SHADOW_DY,
                        vw,
                        vh,
                        an_tmp,
                        state.th_surface_dim,
                    )
                dl.fill_rrect(vx, vy, vw, vh, an_tmp, state.th_surf_low)
                dl.fill_rrect(vx, vy, vw, wm_hdr_h, an_tmp, wm_hcol)
                dl.fill_rect(vx, vy + wm_hdr_h - an_tmp - 1, vw, an_tmp + 1, wm_hcol)
            with sh_sq:
                dl.fill_rect(vx, vy, vw, vh, state.th_surf_low)
                dl.fill_rect(vx, vy, vw, wm_hdr_h, wm_hcol)
        dl.line(vx + 2, vy + wm_hdr_h, vx + vw - 2, vy + wm_hdr_h, 1, state.th_outline_var)

        # Clipped header contents (icon, title, and buttons hide gracefully on narrow vw)
        dl.clip_push(vx + 2, vy + 2, vw - 4, wm_hdr_h - 4)
        with b.if_(vw > 24 * wm_sc):
            b.call(icon_for_proc, state.win_app[slot], state.win_title[slot])
            with b.if_else(wm_foc_f.eq(1)) as (ld_y, ld_n):
                with ld_y:
                    dl.icon(wm_icon_id, vx + round_(7 * wm_sc), vy + round_(7 * wm_sc), wm_hdr_ic, state.th_primary)
                with ld_n:
                    dl.icon(wm_icon_id, vx + round_(7 * wm_sc), vy + round_(7 * wm_sc), wm_hdr_ic, state.th_on_surf_var)
        with b.if_(vw > 76 * wm_sc):
            with b.if_else(vw >= 118 * wm_sc) as (tw_btns, tw_nobtns):
                with tw_btns:
                    dl.clip_push(vx + round_(20 * wm_sc), vy + 2, vw - round_(92 * wm_sc), wm_hdr_h - 4)
                with tw_nobtns:
                    dl.clip_push(vx + round_(20 * wm_sc), vy + 2, vw - round_(26 * wm_sc), wm_hdr_h - 4)
            dl.text(state.win_title[slot], vx + round_(21 * wm_sc), vy + round_(7 * wm_sc), wm_hdr_fs, wm_tcol, 1)
            dl.clip_pop()
        with b.if_(vw >= 118 * wm_sc):
            b.call(draw_btns_at_proc, vx, vy, vw, state.win_max[slot], wm_foc_f, 0)
        dl.clip_pop()

        # Live clipped client content (keeps logical win_cw/win_ch intact during Open/Close/Min)
        with b.if_else(state.win_max[slot].eq(0)) as (cb_y, cb_n):
            with cb_y:
                b.set_vars([(wa_cb, DESK_BORDER), (wa_cp, wm_bpad)])
            with cb_n:
                b.set_vars([(wa_cb, 0), (wa_cp, 0)])
        b.set_vars(
            [
                (wa_vcx, vx + wa_cb),
                (wa_vcy, vy + wm_hdr_h),
                (wa_vcw, vw - 2 * wa_cb),
                (wa_vch, vh - wm_hdr_h - wa_cp),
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
                    (state.vp_anim, 1),
                ]
            )
            dl.clip_push(wa_vcx, wa_vcy, wa_vcw, wa_vch)
            b.broadcast_and_wait("app:draw")
            dl.clip_pop()
            b.set_var(state.vp_anim, 0)

        with b.if_(wa_alpha > 0.02):
            dl.set_alpha(1 - wa_alpha)
        with b.if_else(an_tmp > 0.5) as (fr_r, fr_s):
            with fr_r:
                dl.stroke_rrect(vx, vy, vw, vh, an_tmp, 1, wm_bcol)
                with b.if_((vw >= 48).and_(vh >= 36)):
                    dl.line(vx + vw - 8, vy + vh - 3, vx + vw - 3, vy + vh - 8, 1, state.th_outline)
                    dl.line(vx + vw - 5, vy + vh - 3, vx + vw - 3, vy + vh - 5, 1, state.th_outline)
            with fr_s:
                dl.stroke_rect(vx, vy, vw, vh, 1, state.th_outline_var)
        dl.set_alpha(1)

        b.call(draw_morph_pill_proc, slot, vx, vy, vw, vh, an_tmp)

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
                        (wm_bcol, state.th_focus_out),
                        (wm_hcol, state.th_surf_high),
                        (wm_tcol, state.th_on_surface),
                    ]
                )
            with wf_no:
                b.set_vars(
                    [
                        (wm_foc_f, 0),
                        (wm_bcol, state.th_outline_var),
                        (wm_hcol, state.th_surf_def),
                        (wm_tcol, state.th_on_surf_var),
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
                        with b.if_((wm_foc_f.eq(1)).and_(state.cfg_win_shadow.eq(1))):
                            dl.fill_rrect(
                                state.win_x[slot] + DESK_SHADOW_DX,
                                state.win_y[slot] + DESK_SHADOW_DY,
                                state.win_w[slot],
                                state.win_h[slot],
                                wm_win_r,
                                state.th_surface_dim,
                            )
                        dl.fill_rrect(
                            state.win_x[slot],
                            state.win_y[slot],
                            state.win_w[slot],
                            state.win_h[slot],
                            wm_win_r,
                            state.th_surf_low,
                        )
                        dl.fill_rrect(
                            state.win_x[slot],
                            state.win_y[slot],
                            state.win_w[slot],
                            wm_hdr_h,
                            wm_win_r,
                            wm_hcol,
                        )
                        with b.if_(wm_win_r > 0):
                            dl.fill_rect(
                                state.win_x[slot],
                                state.win_y[slot] + wm_hdr_h - wm_win_r,
                                state.win_w[slot],
                                wm_win_r,
                                wm_hcol,
                            )
                    with w_max:
                        dl.fill_rect(
                            state.win_x[slot],
                            state.win_y[slot],
                            state.win_w[slot],
                            wm_hdr_h,
                            wm_hcol,
                        )
                dl.line(
                    state.win_x[slot] + 2,
                    state.win_y[slot] + wm_hdr_h,
                    state.win_x[slot] + state.win_w[slot] - 2,
                    state.win_y[slot] + wm_hdr_h,
                    1,
                    state.th_outline_var,
                )
                b.call(icon_for_proc, state.win_app[slot], state.win_title[slot])
                with b.if_else(wm_foc_f.eq(1)) as (df_y, df_n):
                    with df_y:
                        dl.icon(wm_icon_id, state.win_x[slot] + round_(7 * wm_sc), state.win_y[slot] + round_(7 * wm_sc), wm_hdr_ic, state.th_primary)
                    with df_n:
                        dl.icon(wm_icon_id, state.win_x[slot] + round_(7 * wm_sc), state.win_y[slot] + round_(7 * wm_sc), wm_hdr_ic, state.th_on_surf_var)
                dl.clip_push(
                    state.win_x[slot] + round_(20 * wm_sc),
                    state.win_y[slot] + 2,
                    state.win_w[slot] - round_(92 * wm_sc),
                    wm_hdr_h - 4,
                )
                dl.text(
                    state.win_title[slot],
                    state.win_x[slot] + round_(21 * wm_sc),
                    state.win_y[slot] + round_(7 * wm_sc),
                    wm_hdr_fs,
                    wm_tcol,
                    1,
                )
                dl.clip_pop()
                b.call(draw_btns_proc, slot)

        b.call(set_vp_proc, slot)
        b.set_vars([(state.vp_dirty, dirty_mode), (state.vp_anim, 0)])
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
                        wm_win_r,
                        1,
                        wm_bcol,
                    )
                    dl.line(
                        state.win_x[slot] + state.win_w[slot] - 8,
                        state.win_y[slot] + state.win_h[slot] - 3,
                        state.win_x[slot] + state.win_w[slot] - 3,
                        state.win_y[slot] + state.win_h[slot] - 8,
                        1,
                        state.th_outline,
                    )
                    dl.line(
                        state.win_x[slot] + state.win_w[slot] - 5,
                        state.win_y[slot] + state.win_h[slot] - 3,
                        state.win_x[slot] + state.win_w[slot] - 3,
                        state.win_y[slot] + state.win_h[slot] - 5,
                        1,
                        state.th_outline,
                    )
                with fr_max:
                    dl.stroke_rect(
                        state.win_x[slot],
                        state.win_y[slot],
                        state.win_w[slot],
                        state.win_h[slot],
                        1,
                        state.th_outline_var,
                    )

    with b.def_proc("wm_draw_bar", [], warp=True) as (draw_bar_proc, _):
        with b.if_else(state.wm_env.eq("tilewm")) as (tb_tile, tb_desk):
            with tb_tile:
                dl.fill_rect(0, 0, SCREEN_W, TILE_BAR_H, state.th_surf_def)
                dl.line(0, TILE_BAR_H, SCREEN_W, TILE_BAR_H, 1, state.th_outline_var)
                dl.text("tilewm", 8, 7, 10, state.th_primary, 1)
                dl.fill_rrect(58, 4, 48, 16, 8, state.th_surf_highest)
                dl.text("+Term", 63, 7, 10, state.th_on_surface, 1)
                dl.fill_rrect(110, 4, 52, 16, 8, state.th_surf_highest)
                dl.text("+Files", 115, 7, 10, state.th_on_surface, 1)
                dl.fill_rrect(166, 4, 46, 16, 8, state.th_surf_highest)
                dl.text("+Edit", 171, 7, 10, state.th_on_surface, 1)
                dl.fill_rrect(216, 4, 38, 16, 8, state.th_surf_highest)
                dl.text("TTY", 224, 7, 10, state.th_on_surf_var, 1)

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
                        dl.text("`:cmd  ~:tty", 264, 7, 9, state.th_muted, 1)

                with b.if_(state.cfg_show_fps.eq(1)):
                    dl.fill_rrect(566, 4, 66, 16, 8, M3_SECONDARY_CONT)
                    dl.text(join("FPS ", state.os_fps), 574, 7, 10, M3_SECONDARY, 1)

            with tb_desk:
                with b.if_(state.cfg_win_shadow.eq(1)):
                    dl.fill_rrect(DESK_DOCK_X, dk_y + 2, DESK_DOCK_W, dk_h, dk_r, state.th_surface_dim)
                dl.fill_rrect(DESK_DOCK_X, dk_y, DESK_DOCK_W, dk_h, dk_r, state.th_surf_def)
                dl.stroke_rrect(DESK_DOCK_X, dk_y, DESK_DOCK_W, dk_h, dk_r, 1, state.th_outline_var)

                # Apps expressive primary pill
                with b.if_else((lnch_open.eq(1)).or_(wm_hover_id.eq(1))) as (ap_hi, ap_lo):
                    with ap_hi:
                        b.set_var(wm_btn_c, state.th_primary_hov)
                    with ap_lo:
                        b.set_var(wm_btn_c, state.th_primary)
                dl.fill_rrect(DESK_DOCK_X + round_(6 * wm_sc), dk_y + dk_pad, dk_apps_w, dk_ph, dk_pr, wm_btn_c)
                dl.fill_rect(DESK_DOCK_X + round_(14 * wm_sc), dk_y + dk_ty + round_(1 * wm_sc), round_(3 * wm_sc), round_(3 * wm_sc), state.th_on_primary)
                dl.fill_rect(DESK_DOCK_X + round_(18 * wm_sc), dk_y + dk_ty + round_(1 * wm_sc), round_(3 * wm_sc), round_(3 * wm_sc), state.th_on_primary)
                dl.fill_rect(DESK_DOCK_X + round_(14 * wm_sc), dk_y + dk_ty + round_(5 * wm_sc), round_(3 * wm_sc), round_(3 * wm_sc), state.th_on_primary)
                dl.fill_rect(DESK_DOCK_X + round_(18 * wm_sc), dk_y + dk_ty + round_(5 * wm_sc), round_(3 * wm_sc), round_(3 * wm_sc), state.th_on_primary)
                dl.text("Apps", DESK_DOCK_X + round_(26 * wm_sc), dk_y + dk_ty, dk_fs, state.th_on_primary, 1)

                # Center open window pills in stable DOCK_IDS order (cumulative width with dock_f) + sliding lavender active pill
                b.set_vars([(wm_n, dock_ids.length()), (wm_i, 1)])
                with b.if_(wm_n > 0):
                    b.set_var(wm_tw, floor(dk_tabs_span / wm_n) - dk_tab_gap)
                    b.clamp_var(wm_tw, dk_tab_min_w, dk_tab_max_w)
                    b.set_var(dk_cur_x, dk_tabs_x)
                    with b.repeat_until(wm_i > wm_n):
                        b.set_var(dk_cur_w, wm_tw * dock_f[wm_i])
                        b.set_var(wm_slot, state.win_id.item_num(dock_ids[wm_i]))
                        with b.if_(dk_cur_w >= 4):
                            with b.if_else((wm_slot > 0).and_(state.win_min[wm_slot].eq(1))) as (dk_min_bg, dk_vis_bg):
                                with dk_min_bg:
                                    with b.if_else(wm_hover_id.eq(10 + wm_i)) as (mh_y, mh_n):
                                        with mh_y:
                                            b.set_var(wm_btn_c, state.th_surf_high)
                                        with mh_n:
                                            b.set_var(wm_btn_c, state.th_surf_low)
                                    dl.fill_rrect(dk_cur_x, dk_y + dk_pad, dk_cur_w, dk_ph, dk_pr, wm_btn_c)
                                    dl.stroke_rrect(dk_cur_x, dk_y + dk_pad, dk_cur_w, dk_ph, dk_pr, 1, state.th_outline_var)
                                with dk_vis_bg:
                                    with b.if_else(wm_hover_id.eq(10 + wm_i)) as (th_y, th_n):
                                        with th_y:
                                            b.set_var(wm_btn_c, state.th_surf_hover)
                                        with th_n:
                                            b.set_var(wm_btn_c, state.th_surf_highest)
                                    dl.fill_rrect(dk_cur_x, dk_y + dk_pad, dk_cur_w, dk_ph, dk_pr, wm_btn_c)
                        b.change_var(dk_cur_x, (wm_tw + dk_tab_gap) * dock_f[wm_i])
                        b.change_var(wm_i, 1)

                    with b.if_((dk_has_pill.eq(1)).and_(dk_cw >= 4)):
                        dl.clip_push(dk_tabs_x - 2, dk_y + 2, dk_tabs_span + 6, dk_h - 4)
                        dl.fill_rrect(dk_cx, dk_y + dk_pad, dk_cw, dk_ph, dk_pr, state.th_primary_cont)
                        dl.stroke_rrect(dk_cx, dk_y + dk_pad, dk_cw, dk_ph, dk_pr, 1, state.th_primary)
                        dl.clip_pop()

                    b.set_vars([(dk_cur_x, dk_tabs_x), (wm_i, 1)])
                    with b.repeat_until(wm_i > wm_n):
                        b.set_var(dk_cur_w, wm_tw * dock_f[wm_i])
                        b.set_var(wm_slot, state.win_id.item_num(dock_ids[wm_i]))
                        with b.if_((wm_slot > 0).and_(dk_cur_w >= 14 * wm_sc)):
                            b.call(icon_for_proc, state.win_app[wm_slot], state.win_title[wm_slot])
                            with b.if_else(state.win_min[wm_slot].eq(1)) as (tf_min, tf_vis):
                                with tf_min:
                                    dl.icon(wm_icon_id, dk_cur_x + round_(5 * wm_sc), dk_y + dk_ty, dk_fs, state.th_muted)
                                    with b.if_(dk_cur_w > 22 * wm_sc):
                                        dl.clip_push(dk_cur_x + round_(17 * wm_sc), dk_y + dk_pad + 1, dk_cur_w - round_(21 * wm_sc), dk_ph - 2)
                                        dl.text(state.win_title[wm_slot], dk_cur_x + round_(18 * wm_sc), dk_y + dk_ty - 1, dk_fs, state.th_muted, 1)
                                        dl.clip_pop()
                                    dl.line(
                                        dk_cur_x + dk_cur_w * 0.5 - round_(6 * wm_sc),
                                        dk_y + dk_pad + dk_ph - round_(3 * wm_sc),
                                        dk_cur_x + dk_cur_w * 0.5 + round_(6 * wm_sc),
                                        dk_y + dk_pad + dk_ph - round_(3 * wm_sc),
                                        1,
                                        state.th_outline,
                                    )
                                with tf_vis:
                                    with b.if_else(dock_ids[wm_i].eq(state.wm_focus_id)) as (tf_y, tf_n):
                                        with tf_y:
                                            dl.icon(wm_icon_id, dk_cur_x + round_(5 * wm_sc), dk_y + dk_ty, dk_fs, state.th_primary)
                                            with b.if_(dk_cur_w > 22 * wm_sc):
                                                dl.clip_push(dk_cur_x + round_(17 * wm_sc), dk_y + dk_pad + 1, dk_cur_w - round_(21 * wm_sc), dk_ph - 2)
                                                dl.text(state.win_title[wm_slot], dk_cur_x + round_(18 * wm_sc), dk_y + dk_ty, dk_fs, state.th_on_prim_cont, 1)
                                                dl.clip_pop()
                                        with tf_n:
                                            dl.icon(wm_icon_id, dk_cur_x + round_(5 * wm_sc), dk_y + dk_ty, dk_fs, state.th_on_surf_var)
                                            with b.if_(dk_cur_w > 22 * wm_sc):
                                                dl.clip_push(dk_cur_x + round_(17 * wm_sc), dk_y + dk_pad + 1, dk_cur_w - round_(21 * wm_sc), dk_ph - 2)
                                                dl.text(state.win_title[wm_slot], dk_cur_x + round_(18 * wm_sc), dk_y + dk_ty, dk_fs, state.th_on_surf_var, 1)
                                                dl.clip_pop()
                        b.change_var(dk_cur_x, (wm_tw + dk_tab_gap) * dock_f[wm_i])
                        b.change_var(wm_i, 1)

                # Right system pills: TTY & FPS
                with b.if_(state.cfg_show_tty.eq(1)):
                    with b.if_else(wm_hover_id.eq(2)) as (tty_h, tty_n):
                        with tty_h:
                            b.set_var(wm_btn_c, state.th_surf_hover)
                        with tty_n:
                            b.set_var(wm_btn_c, state.th_surf_highest)
                    dl.fill_rrect(dk_tty_x, dk_y + dk_pad, dk_tty_w, dk_ph, dk_pr, wm_btn_c)
                    dl.text("TTY", dk_tty_x + round_(9 * wm_sc), dk_y + dk_ty, dk_fs, state.th_on_surf_var, 1)

                with b.if_(state.cfg_show_fps.eq(1)):
                    dl.fill_rrect(dk_fps_x, dk_y + dk_pad, dk_fps_w, dk_ph, dk_pr, M3_SECONDARY_CONT)
                    dl.text(join("FPS ", state.os_fps), dk_fps_x + round_(10 * wm_sc), dk_y + dk_ty, dk_fs, M3_SECONDARY, 1)

    with b.def_proc("wm_draw_fps_badge", [], warp=True) as (draw_fps_proc, _):
        with b.if_(state.cfg_show_fps.eq(0)):
            b.stop_this_script()
        with b.if_else(state.wm_env.eq("tilewm")) as (ft_tile, ft_desk):
            with ft_tile:
                dl.fill_rrect(566, 4, 66, 16, 8, M3_SECONDARY_CONT)
                dl.text(join("FPS ", state.os_fps), 574, 7, 10, M3_SECONDARY, 1)
            with ft_desk:
                dl.fill_rrect(dk_fps_x, dk_y + dk_pad, dk_fps_w, dk_ph, dk_pr, M3_SECONDARY_CONT)
                dl.text(join("FPS ", state.os_fps), dk_fps_x + round_(10 * wm_sc), dk_y + dk_ty, dk_fs, M3_SECONDARY, 1)

    with b.def_proc("wm_anim_step", [], warp=True) as (anim_step_proc, _):
        b.set_vars([(an_busy, 0), (an_now, timer()), (wa_idx, 1)])

        with b.repeat_until(wa_idx > wa_wids.length()):
            b.set_vars([(an_busy, 1), (wm_full_dirty, 1), (wm_slot, state.win_id.item_num(wa_wids[wa_idx]))])
            b.call(anim_prog_proc, wa_t0s[wa_idx], wa_durs[wa_idx])
            with b.if_else((an_t >= 1).or_(wm_slot <= 0)) as (wa_done, wa_run):
                with wa_done:
                    b.call(finish_wa_at_proc, wa_idx)
                with wa_run:
                    b.call(sample_wa_proc, wa_idx)
                    with b.if_(wa_kinds[wa_idx].eq(2)):
                        b.max_to(wa_cw, wm_min_w, wa_cw)
                        b.max_to(wa_ch, wm_min_h, wa_ch)
                        b.replace_item(wa_cws, wa_idx, wa_cw)
                        b.replace_item(wa_chs, wa_idx, wa_ch)
                        b.replace_item(state.win_x, wm_slot, wa_cx)
                        b.replace_item(state.win_y, wm_slot, wa_cy)
                        b.replace_item(state.win_w, wm_slot, wa_cw)
                        b.replace_item(state.win_h, wm_slot, wa_ch)
                        with b.if_else(state.win_max[wm_slot].eq(0)) as (mc_r, mc_s):
                            with mc_r:
                                b.replace_item(state.win_cx, wm_slot, wa_cx + DESK_BORDER)
                                b.replace_item(state.win_cy, wm_slot, wa_cy + wm_hdr_h)
                                b.replace_item(state.win_cw, wm_slot, wa_cw - 2 * DESK_BORDER)
                                b.replace_item(state.win_ch, wm_slot, wa_ch - wm_hdr_h - wm_bpad)
                            with mc_s:
                                b.replace_item(state.win_cx, wm_slot, wa_cx)
                                b.replace_item(state.win_cy, wm_slot, wa_cy + wm_hdr_h)
                                b.replace_item(state.win_cw, wm_slot, wa_cw)
                                b.replace_item(state.win_ch, wm_slot, wa_ch - wm_hdr_h)
                    b.change_var(wa_idx, 1)

        # Dock pills smooth expand / collapse
        b.set_var(wm_i, 1)
        with b.repeat_until(wm_i > dock_ids.length()):
            b.set_var(dk_dir_i, dock_dir[wm_i])
            with b.if_else(dk_dir_i.eq(1)) as (dk_exp, dk_chk_col):
                with dk_exp:
                    b.set_var(an_busy, 1)
                    b.call(anim_prog_proc, dock_t0[wm_i], ANIM_DOCK_DUR)
                    with b.if_else(an_t >= 1) as (de_d, de_s):
                        with de_d:
                            b.replace_item(dock_f, wm_i, 1)
                            b.replace_item(dock_dir, wm_i, 0)
                        with de_s:
                            b.call(ease_emph_proc, an_t, 0)
                            b.set_var(an_tmp, dock_sf[wm_i])
                            b.replace_item(dock_f, wm_i, an_tmp + (1 - an_tmp) * an_e)
                    b.change_var(wm_i, 1)
                with dk_chk_col:
                    with b.if_else(dk_dir_i.eq(2)) as (dk_col, dk_idle):
                        with dk_col:
                            b.set_var(an_busy, 1)
                            b.call(anim_prog_proc, dock_t0[wm_i], ANIM_DOCK_DUR)
                            with b.if_else(an_t >= 1) as (dc_d, dc_s):
                                with dc_d:
                                    b.delete_item(dock_ids, wm_i)
                                    b.delete_item(dock_f, wm_i)
                                    b.delete_item(dock_sf, wm_i)
                                    b.delete_item(dock_t0, wm_i)
                                    b.delete_item(dock_dir, wm_i)
                                with dc_s:
                                    b.call(ease_emph_proc, an_t, 0)
                                    b.replace_item(dock_f, wm_i, dock_sf[wm_i] * (1 - an_e))
                                    b.change_var(wm_i, 1)
                        with dk_idle:
                            b.change_var(wm_i, 1)
        with b.if_((an_busy.eq(1)).and_(dk_active.eq(0)).and_(dk_has_pill.eq(1))):
            b.call(dock_anchor_proc, state.wm_focus_id)
            b.set_vars([(dk_cx, an_tx), (dk_cw, an_tw)])

        with b.if_else((lnch_anim.eq(1)).or_(lnch_anim.eq(2))) as (la_run, la_fin):
            with la_run:
                b.set_var(an_busy, 1)
                with b.if_else(lnch_anim.eq(1)) as (la_op, la_cl):
                    with la_op:
                        with b.if_else(state.cfg_anim_scale <= 0) as (li_inst, li_anim):
                            with li_inst:
                                b.set_vars([(lnch_el, 999), (an_t, 1)])
                            with li_anim:
                                b.set_var(lnch_el, (an_now - lnch_t0) / state.cfg_anim_scale)
                                with b.if_(lnch_el < 0):
                                    b.set_var(lnch_el, 0)
                                b.set_var(an_tmp, lnch_labels.length() - 1)
                                b.max_to(an_tmp, 0, an_tmp)
                                b.set_var(lnch_tot, lnch_dur + an_tmp * ANIM_LNCH_STAGGER)
                                b.set_var(an_t, lnch_el / lnch_tot)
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
                                b.call(ease_emph_proc, lnch_el / lnch_dur, 0)
                                b.set_vars(
                                    [
                                        (lnch_ch, lnch_sh + (lnch_h - lnch_sh) * an_e),
                                        (lnch_coff, lnch_soff + (0 - lnch_soff) * an_e),
                                    ]
                                )
                                b.max_to(lnch_ch, 0, lnch_ch)
                                b.set_var(lnch_cy, lnch_y + (lnch_h - lnch_ch) + lnch_coff)
                    with la_cl:
                        b.call(anim_prog_proc, lnch_t0, lnch_dur)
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
                                b.call(ease_emph_proc, an_t, 0)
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
                b.set_var(an_busy, 1)
                b.call(anim_prog_proc, lh_t0, ANIM_LNCH_HOV_DUR)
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
                b.set_var(an_busy, 1)
                b.call(anim_prog_proc, dk_t0, ANIM_DOCK_DUR)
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
                        b.call(anim_prog_proc, exp_t0, ANIM_EXP_DUR)
                    with ex_dur_c:
                        b.call(anim_prog_proc, exp_t0, ANIM_EXP_CLOSE_DUR)
                with b.if_else(an_t >= 1) as (exd, exs):
                    with exd:
                        b.set_var(exp_cy, exp_ey)
                        with b.if_else(exp_anim.eq(1)) as (ex1, ex2):
                            with ex1:
                                b.set_var(exp_anim, 4)
                            with ex2:
                                b.set_var(exp_anim, 3)
                    with exs:
                        b.call(ease_emph_proc, an_t, 0)
                        b.set_var(exp_cy, exp_sy + (exp_ey - exp_sy) * an_e)
            with ex_fin:
                with b.if_((exp_anim.eq(3)).or_(exp_anim.eq(4))):
                    b.set_var(an_busy, 1)

    with b.def_proc(
        "wm_is_occluded",
        ["slot"],
        warp=True,
        comment="Set wm_occluded=1 if window slot is 100% covered by a non-minimized non-animating window above it.",
    ) as (is_occluded_proc, args):
        (slot,) = args
        b.set_var(wm_occluded, 0)
        with b.if_(state.wm_env.ne("desktop")):
            b.stop_this_script()
        b.set_vars(
            [
                (wm_occ_n, state.win_id.length()),
                (wm_j, slot + 1),
                (wm_occ_x0, state.win_x[slot]),
                (wm_occ_y0, state.win_y[slot]),
                (wm_occ_x1, state.win_x[slot] + state.win_w[slot]),
                (wm_occ_y1, state.win_y[slot] + state.win_h[slot]),
            ]
        )
        with b.repeat_until((wm_j > wm_occ_n).or_(wm_occluded.eq(1))):
            with b.if_(
                (state.win_min[wm_j].eq(0))
                .and_(wa_wids.item_num(state.win_id[wm_j]).eq(0))
            ):
                with b.if_(
                    (state.win_x[wm_j] <= wm_occ_x0)
                    .and_(state.win_y[wm_j] <= wm_occ_y0)
                    .and_(state.win_x[wm_j] + state.win_w[wm_j] >= wm_occ_x1)
                    .and_(state.win_y[wm_j] + state.win_h[wm_j] >= wm_occ_y1)
                ):
                    b.set_var(wm_occluded, 1)
            b.change_var(wm_j, 1)

    with b.def_proc(
        "wm_has_overlap",
        ["slot"],
        warp=True,
        comment="Set wm_overlap=1 if window client rect intersects any higher window, open launcher, or active export banner.",
    ) as (has_overlap_proc, args):
        (slot,) = args
        b.set_vars(
            [
                (wm_overlap, 0),
                (wm_occ_x0, state.win_cx[slot]),
                (wm_occ_y0, state.win_cy[slot]),
                (wm_occ_x1, state.win_cx[slot] + state.win_cw[slot]),
                (wm_occ_y1, state.win_cy[slot] + state.win_ch[slot]),
            ]
        )
        with b.if_(state.wm_env.eq("desktop")):
            b.set_vars([(wm_occ_n, state.win_id.length()), (wm_j, slot + 1)])
            with b.repeat_until((wm_j > wm_occ_n).or_(wm_overlap.eq(1))):
                with b.if_(state.win_min[wm_j].eq(0)):
                    with b.if_(
                        (wm_occ_x0 < state.win_x[wm_j] + state.win_w[wm_j] + DESK_SHADOW_DX)
                        .and_(wm_occ_x1 > state.win_x[wm_j])
                        .and_(wm_occ_y0 < state.win_y[wm_j] + state.win_h[wm_j] + DESK_SHADOW_DY)
                        .and_(wm_occ_y1 > state.win_y[wm_j])
                    ):
                        b.set_var(wm_overlap, 1)
                b.change_var(wm_j, 1)
            with b.if_((wm_overlap.eq(0)).and_(lnch_open.eq(1))):
                with b.if_(
                    (wm_occ_x0 < lnch_x + lnch_w + 2)
                    .and_(wm_occ_x1 > lnch_x)
                    .and_(wm_occ_y0 < lnch_y + lnch_h + 3)
                    .and_(wm_occ_y1 > lnch_y)
                ):
                    b.set_var(wm_overlap, 1)
        with b.if_((wm_overlap.eq(0)).and_(state.exp_active.eq(1))):
            with b.if_(
                (wm_occ_x0 < 500)
                .and_(wm_occ_x1 > 140)
                .and_(wm_occ_y0 < 30)
                .and_(wm_occ_y1 > 6)
            ):
                b.set_var(wm_overlap, 1)

    with b.def_proc(
        "wm_draw_full_scene",
        [],
        warp=True,
        comment="Clean bottom-up Z-order painter pass: wallpaper -> visible windows -> live anim -> dock -> overlays.",
    ) as (draw_full_scene_proc, _):
        b.set_vars(
            [
                (wm_full_dirty, 0),
                (wm_bar_dirty, 0),
                (wm_fps_dirty, 0),
                (wm_hover_dirty, 0),
                (state.app_dirty_term, 0),
                (state.os_fps_changed, 0),
            ]
        )
        b.call(draw_wall_proc)
        b.set_vars([(wm_n, state.win_id.length()), (wm_i, 1)])
        with b.if_else(wm_n.eq(0)) as (no_wins, has_wins):
            with no_wins:
                dl.text(
                    "No windows open. Click Apps below",
                    196,
                    164,
                    11,
                    state.th_muted,
                    1,
                )
            with has_wins:
                with b.repeat_until(wm_i > wm_n):
                    b.set_var(wa_idx, wa_wids.item_num(state.win_id[wm_i]))
                    with b.if_else(wa_idx.eq(0)) as (dw_st, dw_an):
                        with dw_st:
                            with b.if_(state.win_min[wm_i].eq(0)):
                                b.call(is_occluded_proc, wm_i)
                                with b.if_(wm_occluded.eq(0)):
                                    b.call(draw_win_proc, wm_i, DIRTY_FULL)
                        with dw_an:
                            with b.if_(wa_kinds[wa_idx] < 4):
                                b.set_vars([(wa_kind, wa_kinds[wa_idx]), (wa_alpha, wa_alphas[wa_idx])])
                                b.call(
                                    draw_win_live_proc,
                                    wm_i,
                                    wa_cxs[wa_idx],
                                    wa_cys[wa_idx],
                                    wa_cws[wa_idx],
                                    wa_chs[wa_idx],
                                    wa_crs[wa_idx],
                                )
                    b.change_var(wm_i, 1)
        b.call(draw_bar_proc)
        with b.if_(wa_wids.length() > 0):
            b.set_vars([(wm_n, state.win_id.length()), (wm_i, 1)])
            with b.repeat_until(wm_i > wm_n):
                b.set_var(wa_idx, wa_wids.item_num(state.win_id[wm_i]))
                with b.if_((wa_idx > 0).and_(wa_kinds[wa_idx] >= 4)):
                    b.set_vars([(wa_kind, wa_kinds[wa_idx]), (wa_alpha, wa_alphas[wa_idx])])
                    b.call(
                        draw_win_live_proc,
                        wm_i,
                        wa_cxs[wa_idx],
                        wa_cys[wa_idx],
                        wa_cws[wa_idx],
                        wa_chs[wa_idx],
                        wa_crs[wa_idx],
                    )
                b.change_var(wm_i, 1)
        with b.if_((drag_active.eq(1)).and_(snap_zone > 0)):
            with b.if_else(snap_zone.eq(1)) as (sp_l, sp_r3):
                with sp_l:
                    b.set_vars([(an_tx, 2), (an_tw, round_(SCREEN_W * 0.5) - 4)])
                with sp_r3:
                    with b.if_else(snap_zone.eq(2)) as (sp_r, sp_t):
                        with sp_r:
                            b.set_vars([(an_tx, round_(SCREEN_W * 0.5) + 2), (an_tw, round_(SCREEN_W * 0.5) - 4)])
                        with sp_t:
                            b.set_vars([(an_tx, 2), (an_tw, SCREEN_W - 4)])
            dl.stroke_rrect(an_tx, 2, an_tw, SCREEN_H - dk_bar_h - 4, wm_win_r, 2, state.th_primary)
        with b.if_((lnch_open.eq(1)).or_(lnch_anim.eq(1)).or_(lnch_anim.eq(2)).or_(lnch_anim.eq(4))):
            b.call(draw_lnch_proc)
        b.call(draw_exp_proc)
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

    with b.def_proc("wm_draw", [], warp=True) as (wm_draw_proc, _):
        with b.if_(state.os_mode.ne("gui")):
            b.stop_this_script()

        with b.if_((state.wm_env.eq("desktop")).and_(drag_active.eq(0)).and_(resize_active.eq(0))):
            b.call(anim_step_proc)

        # 1. Active drag: skip stationary frames (dx==0, dy==0), else full Z-order pass
        with b.if_(drag_active.eq(1)):
            b.set_var(wm_n, state.win_id.length())
            with b.if_(wm_n > 0):
                b.set_vars([(wm_nx, state.win_x[wm_n]), (wm_ny, state.win_y[wm_n])])
                with b.if_((wm_nx.eq(drag_old_x)).and_(wm_ny.eq(drag_old_y)).and_(wm_full_dirty.eq(0))):
                    b.stop_this_script()
                b.call(draw_full_scene_proc)
                b.set_vars([(drag_old_x, wm_nx), (drag_old_y, wm_ny)])
            b.stop_this_script()

        # 2. Active resize: skip stationary frames (dw==0, dh==0), else full Z-order pass
        with b.if_(resize_active.eq(1)):
            b.set_var(wm_n, state.win_id.length())
            with b.if_(wm_n > 0):
                b.set_vars([(wm_nw, state.win_w[wm_n]), (wm_nh, state.win_h[wm_n])])
                with b.if_((wm_nw.eq(resize_old_w)).and_(wm_nh.eq(resize_old_h)).and_(wm_full_dirty.eq(0))):
                    b.stop_this_script()
                b.call(draw_full_scene_proc)
                b.set_vars([(resize_old_w, wm_nw), (resize_old_h, wm_nh)])
            b.stop_this_script()

        # Scan process dirty flags once (pause redraws for minimized windows)
        b.set_vars([(wm_any_full, 0), (wm_any_dirty, 0), (wm_pid, 1)])
        with b.repeat(VM_MAX_GUI_PROCS):
            b.set_var(wm_pslot, wm_pid + 1)
            with b.if_(state.proc_dirty[wm_pslot] > 0):
                b.set_var(wm_slot, state.win_app.item_num(join("app", wm_pid)))
                with b.if_else((wm_slot > 0).and_(state.win_min[wm_slot].eq(1)).and_(wa_wids.item_num(state.win_id[wm_slot]).eq(0))) as (p_min, p_vis):
                    with p_min:
                        b.replace_item(state.proc_dirty, wm_pslot, 0)
                    with p_vis:
                        with b.if_(state.proc_dirty[wm_pslot].eq(DIRTY_FULL)):
                            b.set_var(wm_any_full, 1)
                        b.set_var(wm_any_dirty, 1)
            b.change_var(wm_pid, 1)

        # 3. Full Z-order painter pass (dirty full, bar, active animations)
        with b.if_(
            (wm_full_dirty.eq(1))
            .or_(wm_bar_dirty.eq(1))
            .or_(an_busy.eq(1))
            .or_(state.app_dirty_term.eq(DIRTY_FULL))
            .or_(wm_any_full.eq(1))
        ):
            b.call(draw_full_scene_proc)
            b.stop_this_script()

        # 4. Idle early exit (0 redraws!) + overlap-safe DIRTY_PARTIAL + lightweight hover/FPS
        with b.if_(
            (wm_fps_dirty.eq(0))
            .and_(wm_hover_dirty.eq(0))
            .and_(state.app_dirty_term.eq(0))
            .and_(wm_any_dirty.eq(0))
        ):
            b.stop_this_script()

        b.set_var(wm_need_full, 0)
        with b.if_(state.app_dirty_term.eq(DIRTY_PARTIAL)):
            b.set_var(wm_slot, state.win_app.item_num("term"))
            with b.if_else(
                (wm_slot > 0)
                .and_(state.win_min[wm_slot].eq(0))
                .and_(state.win_id[wm_slot].eq(state.wm_focus_id))
            ) as (tp_vis, tp_skip):
                with tp_vis:
                    b.call(is_occluded_proc, wm_slot)
                    with b.if_else(wm_occluded.eq(1)) as (tp_occ, tp_unocc):
                        with tp_occ:
                            b.set_var(state.app_dirty_term, 0)
                        with tp_unocc:
                            b.call(has_overlap_proc, wm_slot)
                            with b.if_(wm_overlap.eq(1)):
                                b.set_var(wm_need_full, 1)
                with tp_skip:
                    b.set_var(state.app_dirty_term, 0)

        with b.if_(wm_need_full.eq(0)):
            b.set_var(wm_pid, 1)
            with b.repeat(VM_MAX_GUI_PROCS):
                b.set_var(wm_pslot, wm_pid + 1)
                with b.if_(state.proc_dirty[wm_pslot].eq(DIRTY_PARTIAL)):
                    b.set_var(wm_slot, state.win_app.item_num(join("app", wm_pid)))
                    with b.if_else((wm_slot > 0).and_(state.win_min[wm_slot].eq(0))) as (pp_vis, pp_skip):
                        with pp_vis:
                            b.call(is_occluded_proc, wm_slot)
                            with b.if_else(wm_occluded.eq(1)) as (pp_occ, pp_unocc):
                                with pp_occ:
                                    b.replace_item(state.proc_dirty, wm_pslot, 0)
                                with pp_unocc:
                                    b.call(has_overlap_proc, wm_slot)
                                    with b.if_(wm_overlap.eq(1)):
                                        b.set_var(wm_need_full, 1)
                        with pp_skip:
                            b.replace_item(state.proc_dirty, wm_pslot, 0)
                b.change_var(wm_pid, 1)

        with b.if_(wm_need_full.eq(1)):
            b.call(draw_full_scene_proc)
            b.stop_this_script()

        with b.if_(state.app_dirty_term.eq(DIRTY_PARTIAL)):
            b.set_var(wm_slot, state.win_app.item_num("term"))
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
                b.call(set_vp_proc, wm_slot)
                b.set_var(state.vp_dirty, DIRTY_PARTIAL)
                dl.clip_push(state.vp_x, state.vp_y, state.vp_w, state.vp_h)
                b.broadcast_and_wait("app:draw")
                dl.clip_pop()
                b.replace_item(state.proc_dirty, wm_pslot, 0)
            b.change_var(wm_pid, 1)

        with b.if_else(wm_hover_dirty.eq(1)) as (rd_bar, no_bar):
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

        with b.if_((wm_hover_dirty.eq(3)).and_(lnch_open.eq(1))):
            b.call(draw_lnch_proc)

        b.set_var(wm_hover_dirty, 0)

    with b.when_broadcast_received("os:init_apps"):
        b.hide()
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
        b.call(cfg_reload_proc)
        b.set_vars(
            [
                (state.os_mode, "tty"),
                (state.wm_env, ""),
                (state.wm_active, 0),
                (state.snap_wm_env, ""),
                (state.wm_focus_id, 0),
                (state.wm_kb_target, "term"),
                (state.wm_ms_target, ""),
                (state.wm_wheel_target, "term"),
                (wm_next_id, 1),
                (wm_prefix, 0),
                (wm_full_dirty, 0),
                (wm_bar_dirty, 0),
                (wm_fps_dirty, 0),
                (drag_active, 0),
                (snap_zone, 0),
                (resize_active, 0),
                (lnch_open, 0),
                (wm_hover_id, 0),
                (wm_hover_dirty, 0),
                (wm_ms_capture, ""),
                (state.wm_ms_busy, 0),
                (wm_hdr_click_id, 0),
                (wm_hdr_click_t, -10),
            ]
        )

    with b.def_proc("wm_startx", ["env"], warp=True) as (startx_proc, args):
        (env_arg,) = args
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
                (state.wm_active, 1),
                (state.wm_env, env_arg),
                (wm_prefix, 0),
                (drag_active, 0),
                (snap_zone, 0),
                (resize_active, 0),
                (lnch_open, 0),
                (wm_hover_id, 0),
                (wm_hover_dirty, 0),
                (wm_ms_capture, ""),
                (state.wm_ms_busy, 0),
                (wm_hdr_click_id, 0),
                (wm_hdr_click_t, -10),
                (wm_full_dirty, 1),
            ]
        )
        b.set_var(wm_pid, 1)
        with b.repeat(VM_MAX_GUI_PROCS):
            b.replace_item(state.proc_active, wm_pid + 1, 0)
            b.replace_item(state.proc_dirty, wm_pid + 1, 0)
            b.change_var(wm_pid, 1)
        b.call(refresh_lnch_proc)
        b.call(open_app_proc, "term")

    with b.when_broadcast_received("wm:cmd"):
        with b.if_(state.wm_req_op.eq("startx")):
            b.call(startx_proc, state.wm_req_arg)
        with b.if_(state.wm_req_op.eq("set_wm")):
            with b.if_else(state.os_mode.ne("gui")) as (sw_boot, sw_live):
                with sw_boot:
                    b.call(startx_proc, state.wm_req_arg)
                with sw_live:
                    with b.if_(state.wm_env.ne(state.wm_req_arg)):
                        with b.repeat_until(wa_wids.length().eq(0)):
                            b.call(finish_wa_at_proc, 1)
                        b.set_vars([(wm_n, state.win_id.length()), (wm_i, 1)])
                        with b.if_else(state.wm_req_arg.eq("tilewm")) as (sw_tile, sw_desk):
                            with sw_tile:
                                with b.repeat_until(wm_i > wm_n):
                                    with b.if_(state.win_max[wm_i].eq(0)):
                                        b.replace_item(state.win_rx, wm_i, state.win_x[wm_i])
                                        b.replace_item(state.win_ry, wm_i, state.win_y[wm_i])
                                        b.replace_item(state.win_rw, wm_i, state.win_w[wm_i])
                                        b.replace_item(state.win_rh, wm_i, state.win_h[wm_i])
                                    b.replace_item(state.win_min, wm_i, 0)
                                    b.replace_item(state.win_max, wm_i, 0)
                                    b.change_var(wm_i, 1)
                                b.call(anim_reset_proc)
                                b.set_vars(
                                    [
                                        (state.wm_env, "tilewm"),
                                        (state.wm_active, 1),
                                        (wm_prefix, 0),
                                        (drag_active, 0),
                                        (resize_active, 0),
                                        (lnch_open, 0),
                                        (wm_hover_id, 0),
                                        (wm_hover_dirty, 0),
                                        (wm_ms_capture, ""),
                                        (state.wm_ms_busy, 0),
                                    ]
                                )
                                b.call(layout_tile_proc)
                            with sw_desk:
                                b.call(anim_reset_proc)
                                with b.repeat_until(wm_i > wm_n):
                                    b.set_vars(
                                        [
                                            (wm_nw, state.win_rw[wm_i]),
                                            (wm_nh, state.win_rh[wm_i]),
                                            (wm_nx, state.win_rx[wm_i]),
                                            (wm_ny, state.win_ry[wm_i]),
                                        ]
                                    )
                                    b.clamp_var(wm_nw, wm_min_w, SCREEN_W)
                                    b.clamp_var(wm_nh, wm_min_h, SCREEN_H - dk_bar_h)
                                    b.clamp_var(wm_nx, 0, SCREEN_W - wm_nw)
                                    b.clamp_var(wm_ny, 0, SCREEN_H - dk_bar_h - wm_nh)
                                    b.replace_item(state.win_x, wm_i, wm_nx)
                                    b.replace_item(state.win_y, wm_i, wm_ny)
                                    b.replace_item(state.win_w, wm_i, wm_nw)
                                    b.replace_item(state.win_h, wm_i, wm_nh)
                                    b.replace_item(state.win_cx, wm_i, wm_nx + DESK_BORDER)
                                    b.replace_item(state.win_cy, wm_i, wm_ny + wm_hdr_h)
                                    b.replace_item(state.win_cw, wm_i, wm_nw - 2 * DESK_BORDER)
                                    b.replace_item(state.win_ch, wm_i, wm_nh - wm_hdr_h - wm_bpad)
                                    b.replace_item(state.win_min, wm_i, 0)
                                    b.replace_item(state.win_max, wm_i, 0)
                                    b.add_to_list(dock_ids, state.win_id[wm_i])
                                    b.add_to_list(dock_f, 1)
                                    b.add_to_list(dock_sf, 1)
                                    b.add_to_list(dock_t0, 0)
                                    b.add_to_list(dock_dir, 0)
                                    b.change_var(wm_i, 1)
                                b.set_vars(
                                    [
                                        (state.wm_env, "desktop"),
                                        (state.wm_active, 1),
                                        (wm_prefix, 0),
                                        (drag_active, 0),
                                        (resize_active, 0),
                                        (lnch_open, 0),
                                        (wm_hover_id, 0),
                                        (wm_hover_dirty, 0),
                                        (wm_ms_capture, ""),
                                        (state.wm_ms_busy, 0),
                                    ]
                                )
                                b.call(refresh_lnch_proc)
                                b.call(sync_dock_proc, 0)
                        b.set_vars(
                            [
                                (wm_full_dirty, 1),
                                (state.app_dirty_term, DIRTY_FULL),
                            ]
                        )
                        b.set_var(wm_pid, 1)
                        with b.repeat(VM_MAX_GUI_PROCS):
                            with b.if_(state.proc_active[wm_pid + 1].eq(1)):
                                b.replace_item(state.proc_dirty, wm_pid + 1, DIRTY_FULL)
                            b.change_var(wm_pid, 1)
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
        with b.if_(state.wm_req_op.eq("exit")):
            b.call(exit_tty_proc)
        with b.if_(state.wm_req_op.eq("redraw")):
            b.set_var(wm_full_dirty, 1)
        with b.if_(state.wm_req_op.eq("refresh_launcher")):
            b.call(refresh_lnch_proc)
            b.set_var(wm_full_dirty, 1)
        b.set_var(state.wm_req_op, "")

    with b.when_broadcast_received("cfg:reload"):
        b.call(cfg_reload_proc)
        b.call(sync_dock_proc, 0)

    with b.when_broadcast_received("cfg:call"):
        with b.if_(state.cfg_req_op.eq("get")):
            b.call(cfg_get_proc, state.cfg_req_key)
        with b.if_(state.cfg_req_op.eq("set")):
            b.call(cfg_kv_proc, state.cfg_req_key, state.cfg_req_val)
            with b.if_(state.cfg_res_err.eq(0)):
                b.call(cfg_theme_proc)
                b.call(sync_dock_proc, 0)
                b.call(cfg_save_proc)
        with b.if_(state.cfg_req_op.eq("reload")):
            b.call(cfg_reload_proc)
            b.call(sync_dock_proc, 0)
        with b.if_(state.cfg_req_op.eq("reset")):
            b.call(cfg_def_proc)
            b.call(cfg_theme_proc)
            b.call(sync_dock_proc, 0)
            b.call(cfg_save_proc)
            b.set_var(state.cfg_res_err, 0)
        b.set_var(state.cfg_req_op, "")

    with b.when_broadcast_received("os:wm_tick"):
        b.call(wm_tick_proc)

    with b.when_broadcast_received("os:draw"):
        b.call(wm_draw_proc)

    b.auto_layout()
    return sp

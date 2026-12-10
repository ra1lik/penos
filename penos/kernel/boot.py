"""Stage kernel boot sequence, display-list clear, and dt-driven frame loop."""
from __future__ import annotations

from sb3gen import BlockBuilder, Project, days_since_2000, round_

from ..assets.font_data import (
    FONT_CAP_H_RATIO,
    FONT_LINE_H_RATIO,
    FONT_MONO_ADV,
    FONT_SPACE_ADV,
    FONT_UNIT_H,
)
from ..config import (
    DESK_WIN_R,
    DIRTY_FULL,
    DT_MAX,
    HALF_H,
    HALF_W,
    M3_FOCUS_OUTLINE,
    M3_MUTED,
    M3_ON_PRIMARY,
    M3_ON_PRIMARY_CONT,
    M3_ON_SURFACE,
    M3_ON_SURFACE_VAR,
    M3_OUTLINE,
    M3_OUTLINE_VAR,
    M3_PRIMARY,
    M3_PRIMARY_CONT,
    M3_PRIMARY_HOVER,
    M3_SURFACE,
    M3_SURFACE_DIM,
    M3_SURF_DEFAULT,
    M3_SURF_HIGH,
    M3_SURF_HIGHEST,
    M3_SURF_HOVER,
    M3_SURF_LOW,
    M3_WALL_SHAPE1,
    M3_WALL_SHAPE2,
    M3_WALL_SHAPE3,
    SCREEN_H,
    SCREEN_W,
    TARGET_FPS,
    VM_NUM_SLOTS,
)
from ..state import OSState


def build_stage_boot(project: Project, state: OSState) -> None:
    stage = project.stage
    b = BlockBuilder(stage, project)
    b.set_column("kernel", header_note="PENOS KERNEL BOOT & DT FRAME LOOP")

    fps_dt = stage.add_var("k_fps_dt", 0)
    k_had_dl = stage.add_var("k_had_dl", 0)

    with b.def_proc("dl_clear", [], warp=True) as (dl_clear_proc, _):
        b.delete_all(state.dl_op)
        b.delete_all(state.dl_x)
        b.delete_all(state.dl_y)
        b.delete_all(state.dl_w)
        b.delete_all(state.dl_h)
        b.delete_all(state.dl_p1)
        b.delete_all(state.dl_p2)
        b.delete_all(state.dl_str)

    with b.when_flag_clicked(
        comment="Boot PenOS Stage 2: init dt (days_since_2000), core services, apps, and frame loop."
    ):
        b.set_vars(
            [
                (state.os_boot_t, days_since_2000() * 86400),
                (state.os_now, 0),
                (state.os_last_t, 0),
                (state.os_dt, 0),
                (state.os_frame, 0),
                (state.os_fps, TARGET_FPS),
                (state.os_fps_frames, 0),
                (state.os_fps_t0, 0),
                (state.os_fps_changed, 0),
                (state.os_mode, "tty"),
                (state.os_dirty, DIRTY_FULL),
                (state.vp_x, 0),
                (state.vp_y, 0),
                (state.vp_w, SCREEN_W),
                (state.vp_h, SCREEN_H),
                (state.vp_focused, 1),
                (state.clip_x0, 0),
                (state.clip_y0, 0),
                (state.clip_x1, SCREEN_W),
                (state.clip_y1, SCREEN_H),
                (state.clip_empty, 0),
                (state.font_unit_h, FONT_UNIT_H),
                (state.font_line_h_ratio, FONT_LINE_H_RATIO),
                (state.font_mono_adv, FONT_MONO_ADV),
                (state.font_space_adv, FONT_SPACE_ADV),
                (state.font_cap_h_ratio, round(FONT_CAP_H_RATIO, 4)),
                (state.gfx_measured_w, 0),
                (state.kb_shift, 0),
                (state.sh_redir_mode, 0),
                (state.sh_redir_buf, ""),
                (state.pkg_installed_count, 0),
                (state.ms_x, HALF_W),
                (state.ms_y, HALF_H),
                (state.ms_dx, 0),
                (state.ms_dy, 0),
                (state.ms_moved, 0),
                (state.ms_down, 0),
                (state.ms_pressed, 0),
                (state.ms_released, 0),
                (state.ms_dragging, 0),
                (state.ms_press_x, HALF_W),
                (state.ms_press_y, HALF_H),
                (state.mwheel_acc, 0),
                (state.ms_wheel, 0),
                (state.wm_env, ""),
                (state.wm_active, 0),
                (state.snap_wm_env, ""),
                (state.wm_focus_id, 0),
                (state.wm_kb_target, "term"),
                (state.wm_ms_target, ""),
                (state.wm_wheel_target, ""),
                (state.wm_ms_busy, 0),
                (state.wm_req_op, ""),
                (state.wm_req_arg, ""),
                (state.vp_app, ""),
                (state.vp_dirty, 0),
                (state.vp_anim, 0),
                (state.app_dirty_term, 0),
                (state.app_dirty_edit, 0),
                (state.ed_req_path, ""),
                (state.ed_title, "Editor"),
                (state.vm_req_op, ""),
                (state.vm_req_path, ""),
                (state.vm_req_arg, ""),
                (state.vm_req_pid, 0),
                (state.vm_in_exec, 0),
                (state.vm_app_mode, 0),
                (state.vm_app_title, "App"),
                (state.vm_app_w, 300),
                (state.vm_app_h, 210),
                (state.imp_pending, 0),
                (state.imp_path, ""),
                (state.imp_dir, "/home/user"),
                (state.paste_pending, 0),
                (state.paste_target, ""),
                (state.sh_ext_cmd, ""),
                (state.os_clipboard, ""),
                (state.sys_clipboard, ""),
                (state.snap_pending, 0),
                (state.app_install_pending, 0),
                (state.prompt_msg, ""),
                (state.prompt_res, ""),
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
                (state.cfg_req_op, ""),
                (state.cfg_req_key, ""),
                (state.cfg_req_val, ""),
                (state.cfg_res_val, ""),
                (state.cfg_res_err, 0),
                (state.th_surface, M3_SURFACE),
                (state.th_surface_dim, M3_SURFACE_DIM),
                (state.th_surf_low, M3_SURF_LOW),
                (state.th_surf_def, M3_SURF_DEFAULT),
                (state.th_surf_high, M3_SURF_HIGH),
                (state.th_surf_highest, M3_SURF_HIGHEST),
                (state.th_surf_hover, M3_SURF_HOVER),
                (state.th_primary, M3_PRIMARY),
                (state.th_primary_hov, M3_PRIMARY_HOVER),
                (state.th_on_primary, M3_ON_PRIMARY),
                (state.th_primary_cont, M3_PRIMARY_CONT),
                (state.th_on_prim_cont, M3_ON_PRIMARY_CONT),
                (state.th_focus_out, M3_FOCUS_OUTLINE),
                (state.th_on_surface, M3_ON_SURFACE),
                (state.th_on_surf_var, M3_ON_SURFACE_VAR),
                (state.th_muted, M3_MUTED),
                (state.th_outline, M3_OUTLINE),
                (state.th_outline_var, M3_OUTLINE_VAR),
                (state.th_wall1, M3_WALL_SHAPE1),
                (state.th_wall2, M3_WALL_SHAPE2),
                (state.th_wall3, M3_WALL_SHAPE3),
                (state.th_wall_col, M3_SURFACE),
                (state.th_wall_mode, 0),
                (state.exp_active, 0),
                (state.exp_title, ""),
                (state.exp_data, ""),
                (state.assoc_req_path, ""),
                (state.assoc_res_app, ""),
                (state.assoc_cfg_app, ""),
            ]
        )
        b.call(dl_clear_proc)
        b.delete_all(state.kb_evt_type)
        b.delete_all(state.kb_evt_val)
        b.delete_all(state.vm_args)
        b.delete_all(state.export_buf)
        b.hide_list(state.export_buf)
        b.delete_all(state.vm_spawn_q)
        b.delete_all(state.vm_spawn_args)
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
        b.delete_all(state.proc_active)
        b.delete_all(state.proc_dirty)
        with b.repeat(VM_NUM_SLOTS):
            b.add_to_list(state.proc_active, 0)
            b.add_to_list(state.proc_dirty, 0)
        b.broadcast_and_wait("os:init_core")
        b.broadcast_and_wait("os:init_apps")

        with b.forever():
            b.set_var(state.os_now, (days_since_2000() * 86400) - state.os_boot_t)
            b.set_var(state.os_dt, state.os_now - state.os_last_t)
            b.set_var(state.os_last_t, state.os_now)
            with b.if_(state.os_dt < 0):
                b.set_var(state.os_dt, 0)
            with b.if_(state.os_dt > DT_MAX):
                b.set_var(state.os_dt, DT_MAX)

            b.call(dl_clear_proc)
            b.broadcast_and_wait("os:input")
            b.broadcast_and_wait("os:wm_tick")
            b.broadcast_and_wait("os:tick")
            b.broadcast_and_wait("os:draw")
            b.set_var(k_had_dl, state.dl_op.length())
            b.broadcast_and_wait("gfx:flush")
            b.set_var(state.ms_wheel, 0)

            with b.if_(state.imp_pending.eq(1)):
                b.broadcast_and_wait("os:import")
                b.broadcast_and_wait("kb:sync")
                b.set_var(state.os_now, (days_since_2000() * 86400) - state.os_boot_t)
                b.set_var(state.os_last_t, state.os_now)

            with b.if_(state.paste_pending.eq(1)):
                b.broadcast_and_wait("os:paste")
                b.broadcast_and_wait("kb:sync")
                b.set_var(state.os_now, (days_since_2000() * 86400) - state.os_boot_t)
                b.set_var(state.os_last_t, state.os_now)

            with b.if_(state.snap_pending.eq(1)):
                b.broadcast_and_wait("os:snap_load")
                b.broadcast_and_wait("kb:sync")
                b.set_var(state.os_now, (days_since_2000() * 86400) - state.os_boot_t)
                b.set_var(state.os_last_t, state.os_now)

            with b.if_(state.app_install_pending.eq(1)):
                b.broadcast_and_wait("os:app_install")
                b.broadcast_and_wait("kb:sync")
                b.set_var(state.os_now, (days_since_2000() * 86400) - state.os_boot_t)
                b.set_var(state.os_last_t, state.os_now)

            b.change_var(state.os_frame, 1)
            b.change_var(state.os_fps_frames, 1)
            b.set_var(fps_dt, state.os_now - state.os_fps_t0)
            with b.if_(fps_dt >= 0.25):
                b.set_var(state.os_fps, round_(state.os_fps_frames / fps_dt))
                b.set_vars(
                    [
                        (state.os_fps_frames, 0),
                        (state.os_fps_t0, state.os_now),
                        (state.os_fps_changed, 1),
                    ]
                )
            with b.if_(k_had_dl <= 0):
                b.wait(0)

    b.auto_layout()

"""Shared Stage state, display-list writer, and console writer helpers for PenOS sprites."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sb3gen import (
    BlockBuilder,
    ListRef,
    ProcHandle,
    Stage,
    Target,
    VarRef,
    join,
    letter_of,
    str_length,
)

from .assets.font_data import (
    FONT_CAP_H_RATIO,
    FONT_LINE_H_RATIO,
    FONT_MONO_ADV,
    FONT_SPACE_ADV,
    FONT_UNIT_H,
)
from .config import (
    DESK_WIN_R,
    DIRTY_FULL,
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
    TTY_MAX_LINES,
)


@dataclass
class OSState:
    """Global Stage variables and lists shared across all PenOS sprites."""

    # Timing & FPS (all driven by days_since_2000 * 86400)
    os_boot_t: VarRef
    os_now: VarRef
    os_last_t: VarRef
    os_dt: VarRef
    os_frame: VarRef
    os_fps: VarRef
    os_fps_frames: VarRef
    os_fps_t0: VarRef
    os_fps_changed: VarRef

    # Mode & Dirty state
    os_mode: VarRef
    os_dirty: VarRef

    # Viewport contract (for future WM / Desktop environments)
    vp_x: VarRef
    vp_y: VarRef
    vp_w: VarRef
    vp_h: VarRef
    vp_focused: VarRef

    # Active clip state (updated by Gfx)
    clip_x0: VarRef
    clip_y0: VarRef
    clip_x1: VarRef
    clip_y1: VarRef
    clip_empty: VarRef

    # Font metrics & glyph widths (accessible to WM & apps on Stage)
    font_unit_h: VarRef
    font_line_h_ratio: VarRef
    font_mono_adv: VarRef
    font_space_adv: VarRef
    font_cap_h_ratio: VarRef
    gfx_measured_w: VarRef
    font_char_tbl: ListRef
    font_adv: ListRef

    # Display list buffers (empty in JSON; populated when dirty)
    dl_op: ListRef
    dl_x: ListRef
    dl_y: ListRef
    dl_w: ListRef
    dl_h: ListRef
    dl_p1: ListRef
    dl_p2: ListRef
    dl_str: ListRef

    # Keyboard event queue (populated by Input sprite on os:input)
    kb_shift: VarRef
    kb_ctrl: VarRef
    kb_evt_type: ListRef
    kb_evt_val: ListRef

    # VFS inode tables
    vfs_type: ListRef
    vfs_parent: ListRef
    vfs_name: ListRef
    vfs_data: ListRef
    vfs_meta: ListRef

    # VFS syscall registers & output lists
    vfs_req_op: VarRef
    vfs_req_id: VarRef
    vfs_req_path: VarRef
    vfs_req_data: VarRef
    vfs_req_mode: VarRef
    vfs_req_meta: VarRef
    vfs_res_id: VarRef
    vfs_res_parent: VarRef
    vfs_res_leaf: VarRef
    vfs_res_data: VarRef
    vfs_res_err: VarRef
    vfs_stat_dirs: VarRef
    vfs_stat_files: VarRef
    vfs_stat_bytes: VarRef
    vfs_out_ids: ListRef
    vfs_out_names: ListRef
    vfs_out_types: ListRef

    # TTY & Shell shared state
    tty_cols: VarRef
    tty_rows: VarRef
    tty_scroll: VarRef
    tty_lines: ListRef
    tty_colors: ListRef
    sh_cwd_id: VarRef
    sh_cwd_path: VarRef
    sh_redir_mode: VarRef
    sh_redir_buf: VarRef
    cmd_args: ListRef

    # Package Manager IPC
    pkg_req_op: VarRef
    pkg_req_cmd: VarRef
    pkg_res_found: VarRef
    pkg_installed_count: VarRef

    # Mouse state (populated by Input sprite on os:input)
    ms_x: VarRef
    ms_y: VarRef
    ms_dx: VarRef
    ms_dy: VarRef
    ms_moved: VarRef
    ms_down: VarRef
    ms_pressed: VarRef
    ms_released: VarRef
    ms_dragging: VarRef
    ms_press_x: VarRef
    ms_press_y: VarRef
    mwheel_acc: VarRef
    ms_wheel: VarRef

    # Session / Window Manager & App Contract
    wm_env: VarRef
    wm_active: VarRef
    snap_wm_env: VarRef
    wm_focus_id: VarRef
    wm_kb_target: VarRef
    wm_ms_target: VarRef
    wm_wheel_target: VarRef
    wm_ms_busy: VarRef
    wm_req_op: VarRef
    wm_req_arg: VarRef
    vp_app: VarRef
    vp_dirty: VarRef
    vp_anim: VarRef
    app_dirty_term: VarRef

    # Stage 4/5 Runtime VM v2, Import & External Exec IPC
    vm_req_op: VarRef
    vm_req_path: VarRef
    vm_req_arg: VarRef
    vm_req_pid: VarRef
    vm_in_exec: VarRef
    vm_app_mode: VarRef
    vm_app_title: VarRef
    vm_app_w: VarRef
    vm_app_h: VarRef
    proc_active: ListRef
    proc_dirty: ListRef
    imp_pending: VarRef
    imp_path: VarRef
    imp_dir: VarRef
    paste_pending: VarRef
    paste_target: VarRef
    sh_ext_cmd: VarRef
    vm_args: ListRef
    os_clipboard: VarRef
    sys_clipboard: VarRef
    snap_pending: VarRef
    app_install_pending: VarRef
    prompt_msg: VarRef
    prompt_res: VarRef
    cfg_theme: VarRef
    cfg_accent: VarRef
    cfg_wallpaper: VarRef
    cfg_anim_scale: VarRef
    cfg_show_fps: VarRef
    cfg_win_radius: VarRef
    cfg_win_shadow: VarRef
    cfg_bg_grid: VarRef
    cfg_dock_compact: VarRef
    cfg_show_tty: VarRef
    cfg_dblclick_ms: VarRef
    cfg_cursor_blink: VarRef
    cfg_default_wm: VarRef
    cfg_ui_scale: VarRef
    cfg_req_op: VarRef
    cfg_req_key: VarRef
    cfg_req_val: VarRef
    cfg_res_val: VarRef
    cfg_res_err: VarRef
    th_surface: VarRef
    th_surface_dim: VarRef
    th_surf_low: VarRef
    th_surf_def: VarRef
    th_surf_high: VarRef
    th_surf_highest: VarRef
    th_surf_hover: VarRef
    th_primary: VarRef
    th_primary_hov: VarRef
    th_on_primary: VarRef
    th_primary_cont: VarRef
    th_on_prim_cont: VarRef
    th_focus_out: VarRef
    th_on_surface: VarRef
    th_on_surf_var: VarRef
    th_muted: VarRef
    th_outline: VarRef
    th_outline_var: VarRef
    th_wall1: VarRef
    th_wall2: VarRef
    th_wall3: VarRef
    th_wall_col: VarRef
    th_wall_mode: VarRef
    exp_active: VarRef
    exp_title: VarRef
    exp_data: VarRef
    export_buf: ListRef
    vm_spawn_q: ListRef
    vm_spawn_args: ListRef
    assoc_req_path: VarRef
    assoc_res_app: VarRef
    assoc_cfg_app: VarRef

    # Z-ordered Window Table (1 = bottom, N = top)
    win_id: ListRef
    win_app: ListRef
    win_title: ListRef
    win_x: ListRef
    win_y: ListRef
    win_w: ListRef
    win_h: ListRef
    win_cx: ListRef
    win_cy: ListRef
    win_cw: ListRef
    win_ch: ListRef
    win_max: ListRef
    win_min: ListRef
    win_rx: ListRef
    win_ry: ListRef
    win_rw: ListRef
    win_rh: ListRef

    @classmethod
    def create(cls, stage: Stage) -> OSState:
        return cls(
            os_boot_t=stage.add_var("os_boot_t", 0),
            os_now=stage.add_var("os_now", 0),
            os_last_t=stage.add_var("os_last_t", 0),
            os_dt=stage.add_var("os_dt", 0),
            os_frame=stage.add_var("os_frame", 0),
            os_fps=stage.add_var("os_fps", TARGET_FPS),
            os_fps_frames=stage.add_var("os_fps_frames", 0),
            os_fps_t0=stage.add_var("os_fps_t0", 0),
            os_fps_changed=stage.add_var("os_fps_changed", 0),
            os_mode=stage.add_var("os_mode", "tty"),
            os_dirty=stage.add_var("os_dirty", DIRTY_FULL),
            vp_x=stage.add_var("vp_x", 0),
            vp_y=stage.add_var("vp_y", 0),
            vp_w=stage.add_var("vp_w", SCREEN_W),
            vp_h=stage.add_var("vp_h", SCREEN_H),
            vp_focused=stage.add_var("vp_focused", 1),
            clip_x0=stage.add_var("clip_x0", 0),
            clip_y0=stage.add_var("clip_y0", 0),
            clip_x1=stage.add_var("clip_x1", SCREEN_W),
            clip_y1=stage.add_var("clip_y1", SCREEN_H),
            clip_empty=stage.add_var("clip_empty", 0),
            font_unit_h=stage.add_var("font_unit_h", FONT_UNIT_H),
            font_line_h_ratio=stage.add_var("font_line_h_ratio", FONT_LINE_H_RATIO),
            font_mono_adv=stage.add_var("font_mono_adv", FONT_MONO_ADV),
            font_space_adv=stage.add_var("font_space_adv", FONT_SPACE_ADV),
            font_cap_h_ratio=stage.add_var("font_cap_h_ratio", round(FONT_CAP_H_RATIO, 4)),
            gfx_measured_w=stage.add_var("gfx_measured_w", 0),
            font_char_tbl=stage.add_list("FONT_CHAR_TBL"),
            font_adv=stage.add_list("FONT_ADV"),
            dl_op=stage.add_list("DL_OP"),
            dl_x=stage.add_list("DL_X"),
            dl_y=stage.add_list("DL_Y"),
            dl_w=stage.add_list("DL_W"),
            dl_h=stage.add_list("DL_H"),
            dl_p1=stage.add_list("DL_P1"),
            dl_p2=stage.add_list("DL_P2"),
            dl_str=stage.add_list("DL_STR"),
            kb_shift=stage.add_var("kb_shift", 0),
            kb_ctrl=stage.add_var("kb_ctrl", 0),
            kb_evt_type=stage.add_list("KB_EVT_TYPE"),
            kb_evt_val=stage.add_list("KB_EVT_VAL"),
            vfs_type=stage.add_list("VFS_TYPE"),
            vfs_parent=stage.add_list("VFS_PARENT"),
            vfs_name=stage.add_list("VFS_NAME"),
            vfs_data=stage.add_list("VFS_DATA"),
            vfs_meta=stage.add_list("VFS_META"),
            vfs_req_op=stage.add_var("vfs_req_op", 0),
            vfs_req_id=stage.add_var("vfs_req_id", 1),
            vfs_req_path=stage.add_var("vfs_req_path", ""),
            vfs_req_data=stage.add_var("vfs_req_data", ""),
            vfs_req_mode=stage.add_var("vfs_req_mode", 0),
            vfs_req_meta=stage.add_var("vfs_req_meta", ""),
            vfs_res_id=stage.add_var("vfs_res_id", 0),
            vfs_res_parent=stage.add_var("vfs_res_parent", 0),
            vfs_res_leaf=stage.add_var("vfs_res_leaf", ""),
            vfs_res_data=stage.add_var("vfs_res_data", ""),
            vfs_res_err=stage.add_var("vfs_res_err", 0),
            vfs_stat_dirs=stage.add_var("vfs_stat_dirs", 0),
            vfs_stat_files=stage.add_var("vfs_stat_files", 0),
            vfs_stat_bytes=stage.add_var("vfs_stat_bytes", 0),
            vfs_out_ids=stage.add_list("VFS_OUT_IDS"),
            vfs_out_names=stage.add_list("VFS_OUT_NAMES"),
            vfs_out_types=stage.add_list("VFS_OUT_TYPES"),
            tty_cols=stage.add_var("tty_cols", 78),
            tty_rows=stage.add_var("tty_rows", 21),
            tty_scroll=stage.add_var("tty_scroll", 0),
            tty_lines=stage.add_list("TTY_LINES"),
            tty_colors=stage.add_list("TTY_COLORS"),
            sh_cwd_id=stage.add_var("sh_cwd_id", 1),
            sh_cwd_path=stage.add_var("sh_cwd_path", "/"),
            sh_redir_mode=stage.add_var("sh_redir_mode", 0),
            sh_redir_buf=stage.add_var("sh_redir_buf", ""),
            cmd_args=stage.add_list("CMD_ARGS"),
            pkg_req_op=stage.add_var("pkg_req_op", ""),
            pkg_req_cmd=stage.add_var("pkg_req_cmd", ""),
            pkg_res_found=stage.add_var("pkg_res_found", 0),
            pkg_installed_count=stage.add_var("pkg_installed_count", 0),
            ms_x=stage.add_var("ms_x", 320),
            ms_y=stage.add_var("ms_y", 180),
            ms_dx=stage.add_var("ms_dx", 0),
            ms_dy=stage.add_var("ms_dy", 0),
            ms_moved=stage.add_var("ms_moved", 0),
            ms_down=stage.add_var("ms_down", 0),
            ms_pressed=stage.add_var("ms_pressed", 0),
            ms_released=stage.add_var("ms_released", 0),
            ms_dragging=stage.add_var("ms_dragging", 0),
            ms_press_x=stage.add_var("ms_press_x", 0),
            ms_press_y=stage.add_var("ms_press_y", 0),
            mwheel_acc=stage.add_var("mwheel_acc", 0),
            ms_wheel=stage.add_var("ms_wheel", 0),
            wm_env=stage.add_var("wm_env", ""),
            wm_active=stage.add_var("wm_active", 0),
            snap_wm_env=stage.add_var("snap_wm_env", ""),
            wm_focus_id=stage.add_var("wm_focus_id", 0),
            wm_kb_target=stage.add_var("wm_kb_target", "term"),
            wm_ms_target=stage.add_var("wm_ms_target", ""),
            wm_wheel_target=stage.add_var("wm_wheel_target", ""),
            wm_ms_busy=stage.add_var("wm_ms_busy", 0),
            wm_req_op=stage.add_var("wm_req_op", ""),
            wm_req_arg=stage.add_var("wm_req_arg", ""),
            vp_app=stage.add_var("vp_app", ""),
            vp_dirty=stage.add_var("vp_dirty", 0),
            vp_anim=stage.add_var("vp_anim", 0),
            app_dirty_term=stage.add_var("app_dirty_term", 0),
            vm_req_op=stage.add_var("vm_req_op", ""),
            vm_req_path=stage.add_var("vm_req_path", ""),
            vm_req_arg=stage.add_var("vm_req_arg", ""),
            vm_req_pid=stage.add_var("vm_req_pid", 0),
            vm_in_exec=stage.add_var("vm_in_exec", 0),
            vm_app_mode=stage.add_var("vm_app_mode", 0),
            vm_app_title=stage.add_var("vm_app_title", "App"),
            vm_app_w=stage.add_var("vm_app_w", 300),
            vm_app_h=stage.add_var("vm_app_h", 210),
            proc_active=stage.add_list("PROC_ACTIVE"),
            proc_dirty=stage.add_list("PROC_DIRTY"),
            imp_pending=stage.add_var("imp_pending", 0),
            imp_path=stage.add_var("imp_path", ""),
            imp_dir=stage.add_var("imp_dir", "/home/user"),
            paste_pending=stage.add_var("paste_pending", 0),
            paste_target=stage.add_var("paste_target", ""),
            sh_ext_cmd=stage.add_var("sh_ext_cmd", ""),
            vm_args=stage.add_list("VM_ARGS"),
            os_clipboard=stage.add_var("os_clipboard", ""),
            sys_clipboard=stage.add_var("SYS_CLIPBOARD", ""),
            snap_pending=stage.add_var("snap_pending", 0),
            app_install_pending=stage.add_var("app_install_pending", 0),
            prompt_msg=stage.add_var("prompt_msg", ""),
            prompt_res=stage.add_var("prompt_res", ""),
            cfg_theme=stage.add_var("cfg_theme", "dark"),
            cfg_accent=stage.add_var("cfg_accent", ""),
            cfg_wallpaper=stage.add_var("cfg_wallpaper", "default"),
            cfg_anim_scale=stage.add_var("cfg_anim_scale", 1),
            cfg_show_fps=stage.add_var("cfg_show_fps", 1),
            cfg_win_radius=stage.add_var("cfg_win_radius", DESK_WIN_R),
            cfg_win_shadow=stage.add_var("cfg_win_shadow", 1),
            cfg_bg_grid=stage.add_var("cfg_bg_grid", 0),
            cfg_dock_compact=stage.add_var("cfg_dock_compact", 0),
            cfg_show_tty=stage.add_var("cfg_show_tty", 1),
            cfg_dblclick_ms=stage.add_var("cfg_dblclick_ms", 400),
            cfg_cursor_blink=stage.add_var("cfg_cursor_blink", 1),
            cfg_default_wm=stage.add_var("cfg_default_wm", "desktop"),
            cfg_ui_scale=stage.add_var("cfg_ui_scale", 1),
            cfg_req_op=stage.add_var("cfg_req_op", ""),
            cfg_req_key=stage.add_var("cfg_req_key", ""),
            cfg_req_val=stage.add_var("cfg_req_val", ""),
            cfg_res_val=stage.add_var("cfg_res_val", ""),
            cfg_res_err=stage.add_var("cfg_res_err", 0),
            th_surface=stage.add_var("th_surface", M3_SURFACE),
            th_surface_dim=stage.add_var("th_surface_dim", M3_SURFACE_DIM),
            th_surf_low=stage.add_var("th_surf_low", M3_SURF_LOW),
            th_surf_def=stage.add_var("th_surf_def", M3_SURF_DEFAULT),
            th_surf_high=stage.add_var("th_surf_high", M3_SURF_HIGH),
            th_surf_highest=stage.add_var("th_surf_highest", M3_SURF_HIGHEST),
            th_surf_hover=stage.add_var("th_surf_hover", M3_SURF_HOVER),
            th_primary=stage.add_var("th_primary", M3_PRIMARY),
            th_primary_hov=stage.add_var("th_primary_hov", M3_PRIMARY_HOVER),
            th_on_primary=stage.add_var("th_on_primary", M3_ON_PRIMARY),
            th_primary_cont=stage.add_var("th_primary_cont", M3_PRIMARY_CONT),
            th_on_prim_cont=stage.add_var("th_on_prim_cont", M3_ON_PRIMARY_CONT),
            th_focus_out=stage.add_var("th_focus_out", M3_FOCUS_OUTLINE),
            th_on_surface=stage.add_var("th_on_surface", M3_ON_SURFACE),
            th_on_surf_var=stage.add_var("th_on_surf_var", M3_ON_SURFACE_VAR),
            th_muted=stage.add_var("th_muted", M3_MUTED),
            th_outline=stage.add_var("th_outline", M3_OUTLINE),
            th_outline_var=stage.add_var("th_outline_var", M3_OUTLINE_VAR),
            th_wall1=stage.add_var("th_wall1", M3_WALL_SHAPE1),
            th_wall2=stage.add_var("th_wall2", M3_WALL_SHAPE2),
            th_wall3=stage.add_var("th_wall3", M3_WALL_SHAPE3),
            th_wall_col=stage.add_var("th_wall_col", M3_SURFACE),
            th_wall_mode=stage.add_var("th_wall_mode", 0),
            exp_active=stage.add_var("exp_active", 0),
            exp_title=stage.add_var("exp_title", ""),
            exp_data=stage.add_var("exp_data", ""),
            export_buf=stage.add_list("EXPORT_BUF"),
            vm_spawn_q=stage.add_list("VM_SPAWN_Q"),
            vm_spawn_args=stage.add_list("VM_SPAWN_ARGS"),
            assoc_req_path=stage.add_var("assoc_req_path", ""),
            assoc_res_app=stage.add_var("assoc_res_app", ""),
            assoc_cfg_app=stage.add_var("assoc_cfg_app", ""),
            win_id=stage.add_list("WIN_ID"),
            win_app=stage.add_list("WIN_APP"),
            win_title=stage.add_list("WIN_TITLE"),
            win_x=stage.add_list("WIN_X"),
            win_y=stage.add_list("WIN_Y"),
            win_w=stage.add_list("WIN_W"),
            win_h=stage.add_list("WIN_H"),
            win_cx=stage.add_list("WIN_CX"),
            win_cy=stage.add_list("WIN_CY"),
            win_cw=stage.add_list("WIN_CW"),
            win_ch=stage.add_list("WIN_CH"),
            win_max=stage.add_list("WIN_MAX"),
            win_min=stage.add_list("WIN_MIN"),
            win_rx=stage.add_list("WIN_RX"),
            win_ry=stage.add_list("WIN_RY"),
            win_rw=stage.add_list("WIN_RW"),
            win_rh=stage.add_list("WIN_RH"),
        )


class DisplayListWriter:
    """Attaches a warp dl_push helper to a sprite and emits display-list commands."""

    def __init__(self, target: Target, builder: BlockBuilder, state: OSState) -> None:
        self.b = builder
        self.state = state
        with builder.def_proc(
            "dl_push",
            ["op", "x", "y", "w", "h", "p1", "p2", "s"],
            warp=True,
            comment="Append one drawing command to the Stage display list.",
        ) as (proc, args):
            op, x, y, w, h, p1, p2, s = args
            builder.add_to_list(state.dl_op, op)
            builder.add_to_list(state.dl_x, x)
            builder.add_to_list(state.dl_y, y)
            builder.add_to_list(state.dl_w, w)
            builder.add_to_list(state.dl_h, h)
            builder.add_to_list(state.dl_p1, p1)
            builder.add_to_list(state.dl_p2, p2)
            builder.add_to_list(state.dl_str, s)
            self._push_proc: ProcHandle = proc

    def clear(self, bg_color: Any = -1) -> None:
        self.b.call(self._push_proc, DL_CLEAR, 0, 0, 0, 0, bg_color, 0, "")

    def clip_reset(self) -> None:
        self.b.call(self._push_proc, DL_CLIP_RESET, 0, 0, 0, 0, 0, 0, "")

    def clip_set(self, x: Any, y: Any, w: Any, h: Any) -> None:
        self.b.call(self._push_proc, DL_CLIP_SET, x, y, w, h, 0, 0, "")

    def clip_push(self, x: Any, y: Any, w: Any, h: Any) -> None:
        self.b.call(self._push_proc, DL_CLIP_PUSH, x, y, w, h, 0, 0, "")

    def clip_pop(self) -> None:
        self.b.call(self._push_proc, DL_CLIP_POP, 0, 0, 0, 0, 0, 0, "")

    def fill_rect(self, x: Any, y: Any, w: Any, h: Any, color: Any) -> None:
        self.b.call(self._push_proc, DL_FILL_RECT, x, y, w, h, color, 0, "")

    def stroke_rect(self, x: Any, y: Any, w: Any, h: Any, thickness: Any, color: Any) -> None:
        self.b.call(self._push_proc, DL_STROKE_RECT, x, y, w, h, thickness, color, "")

    def fill_rrect(self, x: Any, y: Any, w: Any, h: Any, r: Any, color: Any) -> None:
        self.b.call(self._push_proc, DL_FILL_RRECT, x, y, w, h, r, color, "")

    def stroke_rrect(
        self, x: Any, y: Any, w: Any, h: Any, r: Any, thickness: Any, color: Any
    ) -> None:
        self.b.call(self._push_proc, DL_STROKE_RRECT, x, y, w, h, r, thickness, color)

    def line(self, x0: Any, y0: Any, x1: Any, y1: Any, thickness: Any, color: Any) -> None:
        self.b.call(self._push_proc, DL_LINE, x0, y0, x1, y1, thickness, color, "")

    def fill_circle(self, cx: Any, cy: Any, radius: Any, color: Any) -> None:
        self.b.call(self._push_proc, DL_FILL_CIRCLE, cx, cy, radius, 0, color, 0, "")

    def stroke_circle(self, cx: Any, cy, radius: Any, thickness: Any, color: Any) -> None:
        self.b.call(self._push_proc, DL_STROKE_CIRCLE, cx, cy, radius, 0, thickness, color, "")

    def fill_tri(
        self,
        x0: Any,
        y0: Any,
        x1: Any,
        y1: Any,
        x2: Any,
        y2: Any,
        color: Any,
    ) -> None:
        self.b.call(self._push_proc, DL_FILL_TRI, x0, y0, x1, y1, x2, y2, color)

    def text(
        self,
        text: Any,
        x: Any,
        y: Any,
        size: Any,
        color: Any,
        mono: Any = 0,
    ) -> None:
        self.b.call(self._push_proc, DL_TEXT, x, y, size, 0, color, mono, text)

    def icon(self, icon_id: Any, x: Any, y: Any, size: Any, color: Any) -> None:
        self.b.call(self._push_proc, DL_ICON, x, y, size, 0, icon_id, color, "")

    def set_alpha(self, alpha: Any) -> None:
        self.b.call(self._push_proc, DL_ALPHA, 0, 0, 0, 0, alpha, 0, "")


class ConsoleWriter:
    """Attaches a warp tty_out helper with viewport line-wrapping & shell redirection support."""

    def __init__(self, target: Target, builder: BlockBuilder, state: OSState) -> None:
        self.b = builder
        self.state = state
        cw_cols = target.add_var("cw_cols", 78)
        cw_len = target.add_var("cw_len", 0)
        cw_i = target.add_var("cw_i", 0)
        cw_j = target.add_var("cw_j", 0)
        cw_chunk = target.add_var("cw_chunk", "")

        with builder.def_proc(
            "tty_out",
            ["text", "color"],
            warp=True,
            comment="Write a line to TTY output (with viewport wrapping or active shell redirection).",
        ) as (proc, args):
            text_arg, color_arg = args

            with builder.if_(state.sh_redir_mode > 0):
                with builder.if_else(state.sh_redir_buf.eq("")) as (empty_buf, non_empty):
                    with empty_buf:
                        builder.set_var(state.sh_redir_buf, text_arg)
                    with non_empty:
                        builder.set_var(
                            state.sh_redir_buf,
                            join(state.sh_redir_buf, join("\n", text_arg)),
                        )
                builder.stop_this_script()

            builder.set_var(cw_cols, state.tty_cols)
            with builder.if_(cw_cols < 8):
                builder.set_var(cw_cols, 8)
            builder.set_var(cw_len, str_length(text_arg))

            with builder.if_(cw_len <= cw_cols):
                builder.add_to_list(state.tty_lines, text_arg)
                builder.add_to_list(state.tty_colors, color_arg)
                with builder.repeat_until(state.tty_lines.length() <= TTY_MAX_LINES):
                    builder.delete_item(state.tty_lines, 1)
                    builder.delete_item(state.tty_colors, 1)
                builder.stop_this_script()

            builder.set_var(cw_i, 1)
            with builder.repeat_until(cw_i > cw_len):
                builder.set_vars([(cw_chunk, ""), (cw_j, 0)])
                with builder.repeat_until((cw_j >= cw_cols).or_(cw_i > cw_len)):
                    builder.set_var(cw_chunk, join(cw_chunk, letter_of(cw_i, text_arg)))
                    builder.change_var(cw_i, 1)
                    builder.change_var(cw_j, 1)
                builder.add_to_list(state.tty_lines, cw_chunk)
                builder.add_to_list(state.tty_colors, color_arg)

            with builder.repeat_until(state.tty_lines.length() <= TTY_MAX_LINES):
                builder.delete_item(state.tty_lines, 1)
                builder.delete_item(state.tty_colors, 1)

            self._out_proc: ProcHandle = proc

    def write(self, text: Any, color: Any) -> None:
        self.b.call(self._out_proc, text, color)

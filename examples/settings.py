"""System Settings app for PenOS v0.9.8 built natively on ui.* and sys.*."""
# @pkg name=Settings icon=gear bin=/bin/settings.ps data=/home/user/.config/settings
from penos import app, gfx, inp, sys, ui, vfs, abs, floor, min, max, round

app.window("Settings", 512, 284)

# --- Pre-allocated Static Tables (zero per-frame heap growth) ---
TAB_LABELS: list[str] = ["Appearance", "Desktop", "Motion", "Input", "Apps", "System"]

THEME_IDS: list[str] = ["dark", "light", "ocean", "sunset"]
THEME_LABELS: list[str] = ["Dark", "Light", "Ocean", "Sunset"]

ACCENT_COLS: list[int] = [
    0x8B5CF6,
    0x3B82F6,
    0x06B6D4,
    0x14B8A6,
    0x22C55E,
    0xF59E0B,
    0xF97316,
    0xEC4899,
]
ACCENT_HEX: list[str] = [
    "#8b5cf6",
    "#3b82f6",
    "#06b6d4",
    "#14b8a6",
    "#22c55e",
    "#f59e0b",
    "#f97316",
    "#ec4899",
]

WALL_IDS: list[str] = ["default", "minimal", "solid"]
WALL_LABELS: list[str] = ["Default", "Minimal", "Solid"]
WALL_SHORT: list[str] = ["Def", "Min", "Sol"]

SCALE_VALS: list[float] = [0.75, 0.85, 1.0]
SCALE_STRS: list[str] = ["0.75", "0.85", "1.0"]
SCALE_LABELS: list[str] = ["75%", "85%", "100%"]

WALL_SWATCH_COLS: list[int] = [
    0x0F172A,
    0x111827,
    0x06202A,
    0x1E1B2E,
    0x1A241B,
    0xE2E8F0,
]
WALL_SWATCH_HEX: list[str] = [
    "#0f172a",
    "#111827",
    "#06202a",
    "#1e1b2e",
    "#1a241b",
    "#e2e8f0",
]

ANIM_PRESETS: list[float] = [0.0, 0.5, 1.0, 1.5]
ANIM_LABELS: list[str] = ["Off", "0.5x", "1.0x", "1.5x"]

DBL_PRESETS: list[int] = [250, 350, 500]
DBL_LABELS: list[str] = ["250", "350", "500"]

HEX_DIGITS: str = "0123456789abcdef"

# --- Pre-allocated Dynamic Lists (reused via clear + append) ---
bin_files: list[str] = []
bin_sizes: list[int] = []
assoc_lines: list[str] = []
assoc_raw: str = ""

# --- Cached Live Config ---
cur_theme: str = "dark"
cur_accent: str = ""
cur_wall: str = "default"
anim_scale: float = 1.0
show_fps: int = 1
win_radius: int = 8
win_shadow: int = 1
bg_grid: int = 0
dock_compact: int = 0
show_tty: int = 1
dblclick_ms: int = 350
cursor_blink: int = 1
default_wm: str = "desktop"
cur_ui_scale: float = 1.0

# --- Cached Telemetry ---
os_ver: str = "0.9.6"
cur_wm: str = "desktop"
info_fps: str = "60"
info_files: str = "0"
info_bytes: str = "0"
info_uptime: str = "0"

# --- UI State ---
active_tab: int = 0
prev_tab: int = 0
ind_y: float = 28.0
ind_start_y: float = 28.0
ind_target_y: float = 28.0
tab_t: float = 1.0
tab_anim: int = 0
wall_seg_pos: float = 0.0
wall_seg_tgt: float = 0.0
scale_seg_pos: float = 2.0
scale_seg_tgt: float = 2.0
acc_col_f: float = 0.0
acc_row_f: float = 0.0
acc_col_tgt: float = 0.0
acc_row_tgt: float = 0.0
acc_has_ring: int = 0
need_redraw: int = 1
status_msg: str = ""
status_t: float = 0.0
refresh_t: float = 0.0
scroll_y: float = 0.0
scroll_target: float = 0.0
max_scroll: float = 0.0
sb_drag: int = 0
sb_hover: int = 0
sb_off: float = 0.0

# Input tab interactive state
dbl_last_t: float = -10.0
dbl_state: int = 0
dbl_dt_ms: int = 0
blink_t: float = 0.0
blink_vis: int = 1

# Apps & System confirmation state
apps_page: int = 0
confirm_del_idx: int = -1
confirm_del_t: float = 0.0
confirm_reset: int = 0
confirm_reset_t: float = 0.0
pending_app_refresh: int = 0

prev_mx: float = -1.0
prev_my: float = -1.0
prev_w: float = 0.0
prev_h: float = 0.0
prev_focused: int = 1


def set_status(msg: str) -> None:
    global status_msg, status_t, need_redraw
    status_msg = msg
    status_t = 2.5
    need_redraw = 1


def clamp_int(val: int, lo: int, hi: int) -> int:
    if val < lo:
        return lo
    if val > hi:
        return hi
    return val


def clamp_float(val: float, lo: float, hi: float) -> float:
    if val < lo:
        return lo
    if val > hi:
        return hi
    return val


def ease_out_3(t: float) -> float:
    u = 1.0 - clamp_float(t, 0.0, 1.0)
    return 1.0 - u * u * u


def calc_tab_h(h: float) -> float:
    avail = max(90.0, h - 28.0 - 44.0)
    return min(25.0, max(16.0, floor((avail - 20.0) / 6.0)))


def tab_y_for(idx: int, tab_h: float) -> float:
    return 28.0 + idx * (tab_h + 4.0)


def card_offset_y(card_idx: int) -> float:
    if tab_anim == 0 or anim_scale <= 0.01:
        return 0.0
    t = clamp_float((tab_t - card_idx * 0.025) / 0.18, 0.0, 1.0)
    return 12.0 * (1.0 - ease_out_3(t))


def sync_indicator_targets() -> None:
    global wall_seg_tgt, scale_seg_tgt, acc_col_tgt, acc_row_tgt, acc_has_ring
    w_idx = 0
    for i in range(3):
        if cur_wall == WALL_IDS[i]:
            w_idx = i
    wall_seg_tgt = float(w_idx)

    s_idx = 2
    if cur_ui_scale < 0.80:
        s_idx = 0
    elif cur_ui_scale < 0.92:
        s_idx = 1
    scale_seg_tgt = float(s_idx)

    found_acc = -1
    for i in range(8):
        if cur_accent == ACCENT_HEX[i]:
            found_acc = i
    if found_acc >= 0:
        acc_has_ring = 1
        acc_col_tgt = float(found_acc)
        acc_row_tgt = float(found_acc // 4)
    else:
        acc_has_ring = 0


def hex_to_int(s: str, fallback: int) -> int:
    if len(s) != 7 or s[0] != "#":
        return fallback
    val = 0
    for i in range(1, 7):
        idx = HEX_DIGITS.find(s[i])
        if idx < 0:
            return fallback
        val = val * 16 + idx
    return val


def trim_clip(s: str, max_chars: int) -> str:
    if max_chars <= 3:
        return s[:max_chars] if len(s) > max_chars else s
    if len(s) <= max_chars:
        return s
    return s[: max_chars - 2] + ".."


def draw_rrect(x: float, y: float, w: float, h: float, r: float, col: int) -> None:
    if w <= 0.0 or h <= 0.0:
        return
    if r <= 0.5:
        gfx.rect(x, y, w, h, col)
        return
    rr = min(r, min(w * 0.5, h * 0.5))
    gfx.rect(x + rr, y, w - 2.0 * rr, h, col)
    gfx.rect(x, y + rr, w, h - 2.0 * rr, col)
    gfx.circle(x + rr, y + rr, rr, col)
    gfx.circle(x + w - rr, y + rr, rr, col)
    gfx.circle(x + rr, y + h - rr, rr, col)
    gfx.circle(x + w - rr, y + h - rr, rr, col)


def load_config() -> None:
    global cur_theme, cur_accent, cur_wall, anim_scale, show_fps, win_radius
    global win_shadow, bg_grid, dock_compact, show_tty, dblclick_ms, cursor_blink, default_wm, cur_ui_scale

    t = sys.cfg_get("theme")
    cur_theme = t if t != "" else "dark"

    a = sys.cfg_get("accent")
    if a == "none" or a == "default":
        a = ""
    elif len(a) == 8 and a[:2] == "0x":
        a = "#" + a[2:]
    cur_accent = a

    wp = sys.cfg_get("wallpaper")
    cur_wall = wp if wp != "" else "default"

    raw_anim = sys.cfg_get("anim_scale")
    if raw_anim == "":
        anim_scale = 1.0
    else:
        anim_scale = clamp_float(round(float(raw_anim) * 10.0) / 10.0, 0.0, 3.0)

    raw_fps = sys.cfg_get("show_fps")
    show_fps = 1 if (raw_fps == "" or int(raw_fps) != 0) else 0

    raw_rad = sys.cfg_get("win_radius")
    if raw_rad == "":
        win_radius = 8
    else:
        win_radius = clamp_int(int(round(float(raw_rad))), 0, 12)

    raw_shd = sys.cfg_get("win_shadow")
    win_shadow = 1 if (raw_shd == "" or int(raw_shd) != 0) else 0

    raw_grid = sys.cfg_get("bg_grid")
    bg_grid = 1 if (raw_grid != "" and int(raw_grid) != 0) else 0

    raw_cmp = sys.cfg_get("dock_compact")
    dock_compact = 1 if (raw_cmp != "" and int(raw_cmp) != 0) else 0

    raw_tty = sys.cfg_get("show_tty")
    show_tty = 1 if (raw_tty == "" or int(raw_tty) != 0) else 0

    raw_dbl = sys.cfg_get("dblclick_ms")
    if raw_dbl == "":
        dblclick_ms = 350
    else:
        dblclick_ms = clamp_int(int(round(float(raw_dbl))), 200, 650)

    raw_blink = sys.cfg_get("cursor_blink")
    cursor_blink = 1 if (raw_blink == "" or int(raw_blink) != 0) else 0

    dwm = sys.cfg_get("default_wm")
    default_wm = "tilewm" if dwm == "tilewm" else "desktop"

    raw_sc = sys.cfg_get("ui_scale")
    if raw_sc == "0.75":
        cur_ui_scale = 0.75
    elif raw_sc == "0.85":
        cur_ui_scale = 0.85
    else:
        cur_ui_scale = 1.0
    sync_indicator_targets()


def refresh_info() -> None:
    global os_ver, cur_wm, info_fps, info_files, info_bytes, info_uptime
    v = sys.info("ver")
    if v == "" or v == "0":
        v = sys.info("version")
    if v != "" and v != "0":
        os_ver = v
    w = sys.info("wm")
    if w != "":
        cur_wm = w
    f = sys.info("fps")
    info_fps = f if f != "" else f"{sys.fps:.0f}"
    nf = sys.info("vfs_files")
    info_files = nf if nf != "" else "0"
    nb = sys.info("vfs_bytes")
    info_bytes = nb if nb != "" else "0"
    up = sys.info("uptime")
    info_uptime = up if up != "" else "0"


def refresh_apps() -> None:
    global assoc_raw, apps_page, confirm_del_idx, confirm_del_t
    bin_files.clear()
    bin_sizes.clear()
    assoc_lines.clear()
    confirm_del_idx = -1
    confirm_del_t = 0.0

    raw_ls = vfs.ls("/bin")
    if sys.err == 0 and raw_ls != "":
        pos = 0
        n = len(raw_ls)
        while pos < n:
            idx = raw_ls.find("\n", pos)
            if idx < 0:
                line = raw_ls[pos:n]
                pos = n
            else:
                line = raw_ls[pos:idx]
                pos = idx + 1
            ln = len(line)
            if ln > 3 and line[ln - 3 : ln] == ".ps":
                bin_files.append(line)
                sz = vfs.size("/bin/" + line)
                bin_sizes.append(sz if sys.err == 0 else 0)

    if apps_page * 7 >= len(bin_files) and apps_page > 0:
        apps_page = 0

    raw_assoc = vfs.read("/etc/assoc.conf")
    if sys.err == 0:
        assoc_raw = raw_assoc
        pos = 0
        n = len(raw_assoc)
        while pos < n:
            idx = raw_assoc.find("\n", pos)
            if idx < 0:
                line = raw_assoc[pos:n]
                pos = n
            else:
                line = raw_assoc[pos:idx]
                pos = idx + 1
            if len(line) > 0 and line[0] != "#":
                assoc_lines.append(line)
    else:
        assoc_raw = ""


def apply_preset(idx: int) -> None:
    global cur_theme, cur_accent, cur_wall, anim_scale, win_radius, win_shadow, bg_grid, dock_compact, need_redraw
    if idx == 0:
        cur_theme = "dark"
        cur_accent = ""
        cur_wall = "default"
        anim_scale = 1.0
        win_radius = 8
        win_shadow = 1
        sys.cfg_set("theme", "dark")
        sys.cfg_set("accent", "")
        sys.cfg_set("wallpaper", "default")
        sys.cfg_set("anim_scale", "1.0")
        sys.cfg_set("win_radius", 8)
        sys.cfg_set("win_shadow", 1)
        set_status("M3 Dark")
    elif idx == 1:
        cur_theme = "light"
        cur_wall = "minimal"
        win_radius = 10
        sys.cfg_set("theme", "light")
        sys.cfg_set("wallpaper", "minimal")
        sys.cfg_set("win_radius", 10)
        set_status("Light Clean")
    elif idx == 2:
        anim_scale = 0.0
        win_shadow = 0
        bg_grid = 0
        cur_wall = "solid"
        sys.cfg_set("anim_scale", "0.0")
        sys.cfg_set("win_shadow", 0)
        sys.cfg_set("bg_grid", 0)
        sys.cfg_set("wallpaper", "solid")
        set_status("Max FPS")
    else:
        win_radius = 0
        win_shadow = 0
        bg_grid = 1
        dock_compact = 1
        sys.cfg_set("win_radius", 0)
        sys.cfg_set("win_shadow", 0)
        sys.cfg_set("bg_grid", 1)
        sys.cfg_set("dock_compact", 1)
        set_status("Sharp Retro")
    sync_indicator_targets()
    need_redraw = 1


def reset_all_defaults() -> None:
    global need_redraw
    sys.cfg_set("theme", "dark")
    sys.cfg_set("accent", "")
    sys.cfg_set("wallpaper", "default")
    sys.cfg_set("anim_scale", "1.0")
    sys.cfg_set("show_fps", 1)
    sys.cfg_set("win_radius", 8)
    sys.cfg_set("win_shadow", 1)
    sys.cfg_set("bg_grid", 0)
    sys.cfg_set("dock_compact", 0)
    sys.cfg_set("show_tty", 1)
    sys.cfg_set("dblclick_ms", 350)
    sys.cfg_set("cursor_blink", 1)
    sys.cfg_set("default_wm", "desktop")
    sys.cfg_set("ui_scale", "1.0")
    load_config()
    set_status("Saved")
    need_redraw = 1


def init() -> None:
    global prev_w, prev_h, prev_focused, ind_y, ind_start_y, ind_target_y, prev_tab
    global wall_seg_pos, scale_seg_pos, acc_col_f, acc_row_f, tab_t, tab_anim
    load_config()
    wall_seg_pos = wall_seg_tgt
    scale_seg_pos = scale_seg_tgt
    acc_col_f = acc_col_tgt
    acc_row_f = acc_row_tgt
    refresh_info()
    refresh_apps()
    prev_w = sys.w
    prev_h = sys.h
    prev_focused = sys.focused
    th = calc_tab_h(max(160.0, sys.h))
    ind_y = tab_y_for(active_tab, th)
    ind_start_y = ind_y
    ind_target_y = ind_y
    prev_tab = active_tab
    tab_t = 1.0
    tab_anim = 0
    app.redraw()


def switch_tab(idx: int) -> None:
    global active_tab, prev_tab, ind_y, ind_start_y, ind_target_y, tab_t, tab_anim
    global scroll_y, scroll_target, sb_drag, confirm_del_idx, confirm_del_t, confirm_reset, confirm_reset_t, refresh_t, need_redraw
    if active_tab == idx:
        return
    prev_tab = active_tab
    active_tab = idx
    th = calc_tab_h(max(160.0, sys.h))
    ind_start_y = ind_y
    ind_target_y = tab_y_for(idx, th)
    if anim_scale <= 0.01:
        ind_y = ind_target_y
        tab_t = 1.0
        tab_anim = 0
    else:
        tab_t = 0.0
        tab_anim = 1
    scroll_y = 0.0
    scroll_target = 0.0
    sb_drag = 0
    confirm_del_idx = -1
    confirm_del_t = 0.0
    confirm_reset = 0
    confirm_reset_t = 0.0
    refresh_t = 0.0
    if idx == 1 or idx == 2 or idx == 5:
        refresh_info()
    if idx == 4:
        refresh_apps()
    if idx == 5:
        load_config()
    need_redraw = 1


def tick() -> None:
    global need_redraw, status_msg, status_t, refresh_t, scroll_y, scroll_target, sb_drag, sb_hover, sb_off
    global blink_t, blink_vis, confirm_del_idx, confirm_del_t, confirm_reset, confirm_reset_t
    global pending_app_refresh, prev_mx, prev_my, prev_w, prev_h, prev_focused
    global ind_y, ind_target_y, tab_t, tab_anim
    global wall_seg_pos, scale_seg_pos, acc_col_f, acc_row_f

    if pending_app_refresh == 1:
        pending_app_refresh = 0
        refresh_apps()
        set_status("Refreshed")
        need_redraw = 1

    dt = sys.dt
    if dt < 0.0:
        dt = 0.0
    if dt > 0.1:
        dt = 0.1

    if status_t > 0.0:
        status_t -= dt
        if status_t <= 0.0:
            status_t = 0.0
            status_msg = ""
            need_redraw = 1

    if confirm_del_t > 0.0:
        confirm_del_t -= dt
        if confirm_del_t <= 0.0:
            confirm_del_t = 0.0
            confirm_del_idx = -1
            need_redraw = 1

    if confirm_reset_t > 0.0:
        confirm_reset_t -= dt
        if confirm_reset_t <= 0.0:
            confirm_reset_t = 0.0
            confirm_reset = 0
            need_redraw = 1

    if sys.focused == 1 and prev_focused == 0:
        load_config()
        refresh_info()
        need_redraw = 1
    prev_focused = sys.focused

    # Keyboard shortcuts 1..6 for sidebar tabs
    if inp.key == "1":
        switch_tab(0)
    elif inp.key == "2":
        switch_tab(1)
    elif inp.key == "3":
        switch_tab(2)
    elif inp.key == "4":
        switch_tab(3)
    elif inp.key == "5":
        switch_tab(4)
    elif inp.key == "6":
        switch_tab(5)
    elif inp.key == "up":
        switch_tab((active_tab + 5) % 6)
    elif inp.key == "down":
        switch_tab((active_tab + 1) % 6)

    # Periodic live telemetry refresh on Desktop / Motion / System
    if (active_tab == 1 or active_tab == 2 or active_tab == 5) and sys.focused == 1:
        refresh_t += dt
        if refresh_t >= 0.5:
            refresh_t = 0.0
            refresh_info()
            need_redraw = 1

    # Caret blink preview on Input tab
    if active_tab == 3 and sys.focused == 1:
        if cursor_blink == 1:
            blink_t += dt
            if blink_t >= 0.5:
                blink_t = 0.0
                blink_vis = 0 if blink_vis == 1 else 1
                need_redraw = 1
        elif blink_vis == 0:
            blink_vis = 1
            need_redraw = 1

    # Interactive scrollbar & smooth per-pixel scrolling in 1-column narrow mode
    w_now = sys.w
    h_now = sys.h
    if w_now < 420.0 and max_scroll > 0.0:
        sb_y = 8.0
        sb_h = max(100.0, h_now - 16.0)
        sb_th = max(18.0, sb_h * (sb_h / (sb_h + max_scroll)))
        if sb_th > sb_h:
            sb_th = sb_h
        span = max(1.0, sb_h - sb_th)
        scroll_y = clamp_float(scroll_y, 0.0, max_scroll)
        ty = sb_y + (scroll_y / max_scroll) * span

        new_hov = 1 if (inp.mx >= w_now - 12.0 and inp.mx < w_now and inp.my >= sb_y and inp.my < sb_y + sb_h) else 0
        if new_hov != sb_hover:
            sb_hover = new_hov
            need_redraw = 1

        if sb_drag == 1:
            if inp.mdown == 0 or inp.mrelease == 1:
                sb_drag = 0
                need_redraw = 1
            else:
                frac = clamp_float((inp.my - sb_off - sb_y) / span, 0.0, 1.0)
                new_s = frac * max_scroll
                if new_s != scroll_y or new_s != scroll_target:
                    scroll_y = new_s
                    scroll_target = new_s
                    need_redraw = 1
        elif inp.mclick == 1 and new_hov == 1:
            if inp.my >= ty and inp.my <= ty + sb_th:
                sb_drag = 1
                sb_off = inp.my - ty
            else:
                step_px = max(24.0, sb_h * 0.85)
                if inp.my < ty:
                    scroll_target = clamp_float(scroll_target - step_px, 0.0, max_scroll)
                else:
                    scroll_target = clamp_float(scroll_target + step_px, 0.0, max_scroll)
            need_redraw = 1
    else:
        sb_drag = 0
        if sb_hover == 1:
            sb_hover = 0
            need_redraw = 1
        if max_scroll <= 0.0:
            scroll_y = 0.0
            scroll_target = 0.0

    if inp.mwheel != 0 and max_scroll > 0.0:
        scroll_target = clamp_float(scroll_target - inp.mwheel * 36.0, 0.0, max_scroll)
        need_redraw = 1

    if sb_drag == 0:
        scroll_target = clamp_float(scroll_target, 0.0, max_scroll)
        diff = scroll_target - scroll_y
        if abs(diff) > 0.0001:
            if abs(diff) < 0.25:
                scroll_y = scroll_target
            else:
                alpha = min(1.0, dt * 14.0)
                scroll_y += diff * alpha
            need_redraw = 1

    mx_now = inp.mx
    my_now = inp.my

    # Settings UI animations (sidebar pill, right-panel card cascade, segmented pills, accent ring)
    sp_mul = 1.0 / max(0.25, anim_scale) if anim_scale > 0.01 else 100.0
    ind_target_y = tab_y_for(active_tab, calc_tab_h(max(160.0, h_now)))
    d_ind = ind_target_y - ind_y
    if anim_scale <= 0.01 or abs(d_ind) < 0.25:
        if ind_y != ind_target_y:
            ind_y = ind_target_y
            need_redraw = 1
    else:
        ind_y += d_ind * min(1.0, dt * 18.0 * sp_mul)
        need_redraw = 1

    if tab_anim == 1:
        if anim_scale <= 0.01:
            tab_t = 1.0
            tab_anim = 0
        else:
            tab_t += dt * sp_mul
            if tab_t >= 0.32:
                tab_t = 1.0
                tab_anim = 0
        need_redraw = 1

    d_wall = wall_seg_tgt - wall_seg_pos
    if anim_scale <= 0.01 or abs(d_wall) < 0.005:
        if wall_seg_pos != wall_seg_tgt:
            wall_seg_pos = wall_seg_tgt
            need_redraw = 1
    else:
        wall_seg_pos += d_wall * min(1.0, dt * 18.0 * sp_mul)
        need_redraw = 1

    d_scale = scale_seg_tgt - scale_seg_pos
    if anim_scale <= 0.01 or abs(d_scale) < 0.005:
        if scale_seg_pos != scale_seg_tgt:
            scale_seg_pos = scale_seg_tgt
            need_redraw = 1
    else:
        scale_seg_pos += d_scale * min(1.0, dt * 18.0 * sp_mul)
        need_redraw = 1

    if acc_has_ring == 1:
        d_ac = acc_col_tgt - acc_col_f
        d_ar = acc_row_tgt - acc_row_f
        if anim_scale <= 0.01 or (abs(d_ac) < 0.005 and abs(d_ar) < 0.005):
            if acc_col_f != acc_col_tgt or acc_row_f != acc_row_tgt:
                acc_col_f = acc_col_tgt
                acc_row_f = acc_row_tgt
                need_redraw = 1
        else:
            alpha_a = min(1.0, dt * 18.0 * sp_mul)
            acc_col_f += d_ac * alpha_a
            acc_row_f += d_ar * alpha_a
            need_redraw = 1

    if (
        need_redraw == 1
        or sb_drag == 1
        or inp.mclick == 1
        or inp.mrelease == 1
        or inp.mdown == 1
        or mx_now != prev_mx
        or my_now != prev_my
        or w_now != prev_w
        or h_now != prev_h
    ):
        prev_mx = mx_now
        prev_my = my_now
        prev_w = w_now
        prev_h = h_now
        need_redraw = 0
        app.redraw()


def draw_live_preview(px: float, py: float, pw: float, ph: float) -> None:
    col_bg = ui.color("bg")
    col_surf = ui.color("surface")
    col_card = ui.color("card")
    col_txt = ui.color("text")
    col_mut = ui.color("muted")
    col_acc = ui.color("accent")
    col_brd = ui.color("border")

    # Wallpaper fill
    wp_col = col_bg
    if len(cur_wall) == 7 and cur_wall[0] == "#":
        wp_col = hex_to_int(cur_wall, col_bg)
    gfx.rect(px, py, pw, ph, wp_col)

    if cur_wall == "default":
        gfx.rect(px, py + floor(ph * 0.56), pw, ph - floor(ph * 0.56), col_surf)
        gfx.line(px, py + floor(ph * 0.56), px + pw, py + floor(ph * 0.56), 1.0, col_brd)
    elif cur_wall == "minimal":
        cxm = px + floor(pw * 0.5)
        cym = py + floor(ph * 0.5)
        gfx.ring(cxm, cym, min(pw, ph) * 0.22, 1.0, col_brd)

    # Desktop grid
    if bg_grid == 1:
        gx_step = max(14.0, floor(pw / 6.0))
        gy_step = max(12.0, floor(ph / 4.0))
        gx = px + gx_step
        while gx < px + pw - 2.0:
            gfx.line(gx, py, gx, py + ph, 1.0, col_brd)
            gx += gx_step
        gy = py + gy_step
        while gy < py + ph - 2.0:
            gfx.line(px, gy, px + pw, gy, 1.0, col_brd)
            gy += gy_step

    # Mini window
    ww = max(56.0, floor(pw * 0.66))
    wh = max(36.0, floor(ph * 0.58))
    wx = px + floor((pw - ww) * 0.5)
    wy = py + max(6.0, floor((ph - wh - 16.0) * 0.45))
    wr = min(6.0, win_radius * 0.5)

    if win_shadow == 1:
        draw_rrect(wx + 2.0, wy + 2.0, ww, wh, wr, col_brd)

    draw_rrect(wx, wy, ww, wh, wr, col_card)
    if wr <= 0.5:
        gfx.box(wx, wy, ww, wh, 1.0, col_brd)

    # Mini titlebar & content
    tb_h = 10.0
    draw_rrect(wx + 1.0, wy + 1.0, ww - 2.0, tb_h, max(0.0, wr - 1.0), col_surf)
    gfx.circle(wx + ww - 6.0, wy + 5.5, 1.8, col_acc)
    gfx.circle(wx + ww - 12.0, wy + 5.5, 1.8, col_mut)
    gfx.rect(wx + 6.0, wy + 4.0, floor(ww * 0.32), 2.5, col_txt)

    # Content lines + accent button inside mini window
    gfx.rect(wx + 7.0, wy + 16.0, floor(ww * 0.52), 2.5, col_mut)
    gfx.rect(wx + 7.0, wy + 22.0, floor(ww * 0.38), 2.5, col_mut)
    btn_w = min(28.0, floor(ww * 0.34))
    btn_h = 8.0
    draw_rrect(wx + ww - btn_w - 6.0, wy + wh - btn_h - 5.0, btn_w, btn_h, min(3.0, wr), col_acc)

    # Mini dock at bottom
    dh = 9.0 if dock_compact == 1 else 11.0
    dw = floor(pw * 0.58) if dock_compact == 1 else floor(pw * 0.84)
    dx = px + floor((pw - dw) * 0.5)
    dy = py + ph - dh - 3.0
    draw_rrect(dx, dy, dw, dh, 3.5, col_surf)
    gfx.box(dx, dy, dw, dh, 1.0, col_brd)

    ix = dx + 4.0
    if show_tty == 1:
        gfx.rect(ix, dy + 2.5, 6.0, dh - 5.0, col_mut)
        ix += 9.0
    gfx.circle(ix + 2.5, dy + dh * 0.5, 2.5, col_acc)
    ix += 8.0
    gfx.rect(ix, dy + 2.5, 14.0, dh - 5.0, col_acc)
    if show_fps == 1:
        gfx.rect(dx + dw - 14.0, dy + 2.5, 10.0, dh - 5.0, col_txt)

    gfx.box(px, py, pw, ph, 1.0, col_brd)


def draw_appearance_tab(rx: float, ry: float, rw: float, rh: float, two_col: int, gap: float) -> None:
    global cur_theme, cur_accent, cur_wall, cur_ui_scale, need_redraw, max_scroll
    global acc_col_f, acc_row_f, acc_has_ring

    col_txt = ui.color("text")
    col_mut = ui.color("muted")
    col_acc = ui.color("accent")
    col_acc_txt = ui.color("accent_text")
    col_card = ui.color("card")
    col_surf = ui.color("surface")
    col_brd = ui.color("border")

    if two_col == 1:
        lw = floor((rw - gap) * 0.54)
        rw2 = rw - gap - lw
        lx = rx
        rx2 = rx + lw + gap
        h_theme = floor((rh - 2.0 * gap) * 0.32)
        h_acc = floor((rh - 2.0 * gap) * 0.29)
        h_wall = rh - 2.0 * gap - h_theme - h_acc
        h_scale = min(62.0, max(54.0, floor(rh * 0.16)))
        h_prev = floor((rh - 2.0 * gap - h_scale) * 0.58)
        h_pres = rh - 2.0 * gap - h_prev - h_scale
        y_theme = ry + card_offset_y(0)
        y_acc = ry + h_theme + gap + card_offset_y(1)
        y_wall = ry + h_theme + h_acc + 2.0 * gap + card_offset_y(2)
        y_prev = ry + card_offset_y(1)
        y_scale = ry + h_prev + gap + card_offset_y(2)
        y_pres = ry + h_prev + h_scale + 2.0 * gap + card_offset_y(3)
        max_scroll = 0.0
    else:
        lw = rw
        rw2 = rw
        lx = rx
        rx2 = rx
        h_theme = 80.0
        h_acc = 72.0
        h_wall = 92.0
        h_prev = 136.0
        h_scale = 58.0
        h_pres = 84.0
        y_theme = ry - scroll_y + card_offset_y(0)
        y_acc = ry - scroll_y + h_theme + gap + card_offset_y(1)
        y_wall = ry - scroll_y + h_theme + h_acc + 2.0 * gap + card_offset_y(2)
        y_prev = ry - scroll_y + h_theme + h_acc + h_wall + 3.0 * gap + card_offset_y(3)
        y_scale = ry - scroll_y + h_theme + h_acc + h_wall + h_prev + 4.0 * gap + card_offset_y(4)
        y_pres = ry - scroll_y + h_theme + h_acc + h_wall + h_prev + h_scale + 5.0 * gap + card_offset_y(5)
        max_scroll = max(0.0, (h_theme + h_acc + h_wall + h_prev + h_scale + h_pres + 5.0 * gap) - rh)

    # 1. Theme card (2x2 grid)
    if y_theme + h_theme > 0.0 and y_theme < sys.h:
        ui.panel(lx, y_theme, lw, h_theme, "Theme")
        bw = min(104.0, (lw - 16.0 - 6.0) * 0.5)
        bh = min(26.0, max(16.0, floor((h_theme - 28.0) * 0.48)))
        bx0 = lx + (lw - (2.0 * bw + 6.0)) * 0.5
        by0 = y_theme + 20.0 + max(0.0, floor((h_theme - 24.0 - 2.0 * bh - 4.0) * 0.5))
        for i in range(4):
            col_i = i % 2
            row_i = i // 2
            bx = bx0 + col_i * (bw + 6.0)
            by = by0 + row_i * (bh + 4.0)
            tid = THEME_IDS[i]
            act = 1 if cur_theme == tid else 0
            if ui.button(bx, by, bw, bh, THEME_LABELS[i], act) == 1:
                if cur_theme != tid:
                    cur_theme = tid
                    sys.cfg_set("theme", tid)
                    set_status("Saved")
                    need_redraw = 1

    # 2. Accent Color card (8 circles + Default + smooth sliding selection ring)
    if y_acc + h_acc > 0.0 and y_acc < sys.h:
        ui.panel(lx, y_acc, lw, h_acc, "Accent Color")
        def_w = 58.0
        def_act = 1 if cur_accent == "" else 0
        if ui.button(lx + lw - def_w - 10.0, y_acc + 3.0, def_w, 16.0, "Default", def_act) == 1:
            if cur_accent != "":
                cur_accent = ""
                sys.cfg_set("accent", "")
                sync_indicator_targets()
                set_status("Saved")
                need_redraw = 1

        two_rows = 1 if lw < 176.0 else 0
        if two_rows == 0:
            step = (lw - 16.0) / 8.0
            sr = min(7.5, max(5.0, step * 0.34))
            sx0 = lx + 8.0 + step * 0.5
            sy = y_acc + 22.0 + floor((h_acc - 24.0) * 0.5)
            for i in range(8):
                sx = sx0 + i * step
                hx = ACCENT_HEX[i]
                hp = sr + 3.0
                hov = ui.hit(sx - hp, sy - hp, hp * 2.0, hp * 2.0)
                if hov == 1 and cur_accent != hx:
                    gfx.ring(sx, sy, sr + 2.0, 1.3, col_mut)
                gfx.circle(sx, sy, sr, ACCENT_COLS[i])
                if cur_accent == hx:
                    gfx.circle(sx, sy, 2.2, col_acc_txt)
                if hov == 1 and inp.mclick == 1:
                    if cur_accent != hx:
                        was_none = acc_has_ring
                        cur_accent = hx
                        sys.cfg_set("accent", hx)
                        sync_indicator_targets()
                        if was_none == 0 or anim_scale <= 0.01:
                            acc_col_f = acc_col_tgt
                            acc_row_f = acc_row_tgt
                        set_status("Saved")
                        need_redraw = 1
            if acc_has_ring == 1:
                ring_x = sx0 + acc_col_f * step
                gfx.ring(ring_x, sy, sr + 2.2, 1.8, col_txt)
        else:
            step = (lw - 16.0) / 4.0
            sr = min(6.5, max(4.5, step * 0.28))
            sx0 = lx + 8.0 + step * 0.5
            sy0 = y_acc + 32.0
            for i in range(8):
                sx = sx0 + (i % 4) * step
                sy = sy0 + (i // 4) * 20.0
                hx = ACCENT_HEX[i]
                hp = sr + 2.5
                hov = ui.hit(sx - hp, sy - hp, hp * 2.0, hp * 2.0)
                if hov == 1 and cur_accent != hx:
                    gfx.ring(sx, sy, sr + 1.8, 1.2, col_mut)
                gfx.circle(sx, sy, sr, ACCENT_COLS[i])
                if cur_accent == hx:
                    gfx.circle(sx, sy, 2.0, col_acc_txt)
                if hov == 1 and inp.mclick == 1:
                    if cur_accent != hx:
                        was_none = acc_has_ring
                        cur_accent = hx
                        sys.cfg_set("accent", hx)
                        sync_indicator_targets()
                        if was_none == 0 or anim_scale <= 0.01:
                            acc_col_f = acc_col_tgt
                            acc_row_f = acc_row_tgt
                        set_status("Saved")
                        need_redraw = 1
            if acc_has_ring == 1:
                col_pos = acc_col_f - floor(acc_col_f / 4.0) * 4.0
                ring_x = sx0 + col_pos * step
                ring_y = sy0 + acc_row_f * 20.0
                gfx.ring(ring_x, ring_y, sr + 2.0, 1.6, col_txt)

    # 3. Wallpaper card (sliding segmented control + 6 hex swatches)
    if y_wall + h_wall > 0.0 and y_wall < sys.h:
        ui.panel(lx, y_wall, lw, h_wall, "Wallpaper")
        wbw = min(68.0, (lw - 16.0 - 8.0) / 3.0)
        wbh = min(24.0, max(16.0, floor(h_wall * 0.25)))
        wx0 = lx + (lw - (3.0 * wbw + 8.0)) * 0.5
        wby = y_wall + 22.0
        short_w = 1 if wbw < 48.0 else 0
        for i in range(3):
            wbx = wx0 + i * (wbw + 4.0)
            if ui.button(wbx, wby, wbw, wbh, "", 0) == 1:
                wid = WALL_IDS[i]
                if cur_wall != wid:
                    cur_wall = wid
                    sys.cfg_set("wallpaper", wid)
                    sync_indicator_targets()
                    set_status("Saved")
                    need_redraw = 1
        has_wall_seg = 1 if (cur_wall == "default" or cur_wall == "minimal" or cur_wall == "solid") else 0
        if has_wall_seg == 1:
            ign_w = ui.button(wx0 + wall_seg_pos * (wbw + 4.0), wby, wbw, wbh, "", 1)
        for i in range(3):
            wbx = wx0 + i * (wbw + 4.0)
            wlbl: str = WALL_SHORT[i] if short_w == 1 else WALL_LABELS[i]
            is_wsel = 1 if (has_wall_seg == 1 and abs(wall_seg_pos - float(i)) <= 0.5) else 0
            w_tc = col_acc_txt if is_wsel == 1 else col_txt
            w_tx = wbx + max(2.0, (wbw - len(wlbl) * 6.0) * 0.5)
            gfx.text(w_tx, wby + (wbh - 9.0) * 0.5, 9.0, w_tc, wlbl, 1)

        lbl_y = wby + wbh + 6.0
        gfx.text(lx + 8.0, lbl_y, 8.0, col_mut, "Hex Background", 0)
        if len(cur_wall) == 7 and cur_wall[0] == "#":
            gfx.text(lx + lw - 50.0, lbl_y, 8.0, col_acc, cur_wall, 0)

        wstep = (lw - 16.0) / 6.0
        wr = min(7.0, max(5.0, wstep * 0.30))
        wsx0 = lx + 8.0 + wstep * 0.5
        wsy = y_wall + h_wall - wr - 8.0
        for i in range(6):
            wsx = wsx0 + i * wstep
            whx = WALL_SWATCH_HEX[i]
            whp = wr + 2.5
            whov = ui.hit(wsx - whp, wsy - whp, whp * 2.0, whp * 2.0)
            wsel = 1 if cur_wall == whx else 0
            if wsel == 1:
                gfx.ring(wsx, wsy, wr + 2.2, 1.8, col_txt)
            elif whov == 1:
                gfx.ring(wsx, wsy, wr + 2.0, 1.2, col_mut)
            gfx.circle(wsx, wsy, wr, WALL_SWATCH_COLS[i])
            gfx.ring(wsx, wsy, wr, 1.0, col_brd)
            if whov == 1 and inp.mclick == 1:
                if cur_wall != whx:
                    cur_wall = whx
                    sys.cfg_set("wallpaper", whx)
                    sync_indicator_targets()
                    set_status("Saved")
                    need_redraw = 1

    # 4. Live Preview card
    if y_prev + h_prev > 0.0 and y_prev < sys.h:
        ui.panel(rx2, y_prev, rw2, h_prev, "Live Preview")
        pv_w = rw2 - 16.0
        pv_h = min(h_prev - 36.0, max(44.0, floor(pv_w * 0.54)))
        pv_x = rx2 + 8.0
        pv_y = y_prev + 22.0
        draw_live_preview(pv_x, pv_y, pv_w, pv_h)
        meta_y = pv_y + pv_h + 3.0
        if meta_y + 9.0 <= y_prev + h_prev:
            gfx.text(rx2 + 8.0, meta_y, 8.0, col_mut, trim_clip(f"{cur_theme} / {cur_wall} / {int(round(cur_ui_scale * 100))}%", 26), 0)

    # 5. UI Scale card (75% / 85% / 100% sliding segmented control)
    if y_scale + h_scale > 0.0 and y_scale < sys.h:
        ui.panel(rx2, y_scale, rw2, h_scale, "UI Scale")
        sbw = min(56.0, (rw2 - 16.0 - 8.0) / 3.0)
        sbh = min(24.0, max(16.0, h_scale - 28.0))
        sx0 = rx2 + (rw2 - (3.0 * sbw + 8.0)) * 0.5
        sby = y_scale + 23.0
        for i in range(3):
            sbx = sx0 + i * (sbw + 4.0)
            if ui.button(sbx, sby, sbw, sbh, "", 0) == 1:
                if abs(cur_ui_scale - SCALE_VALS[i]) > 0.01:
                    cur_ui_scale = SCALE_VALS[i]
                    sys.cfg_set("ui_scale", SCALE_STRS[i])
                    sync_indicator_targets()
                    set_status("Saved")
                    need_redraw = 1
        ign_s = ui.button(sx0 + scale_seg_pos * (sbw + 4.0), sby, sbw, sbh, "", 1)
        for i in range(3):
            sbx = sx0 + i * (sbw + 4.0)
            slbl: str = SCALE_LABELS[i]
            is_ssel = 1 if abs(scale_seg_pos - float(i)) <= 0.5 else 0
            s_tc = col_acc_txt if is_ssel == 1 else col_txt
            s_tx = sbx + max(2.0, (sbw - len(slbl) * 6.0) * 0.5)
            gfx.text(s_tx, sby + (sbh - 9.0) * 0.5, 9.0, s_tc, slbl, 1)

    # 6. Quick Presets card (2x2 grid)
    if y_pres + h_pres > 0.0 and y_pres < sys.h:
        ui.panel(rx2, y_pres, rw2, h_pres, "Quick Presets")
        pbw = min(86.0, (rw2 - 16.0 - 6.0) * 0.5)
        pbh = min(28.0, max(16.0, floor((h_pres - 28.0) * 0.48)))
        px0 = rx2 + (rw2 - (2.0 * pbw + 6.0)) * 0.5
        pby0 = y_pres + 20.0 + max(0.0, floor((h_pres - 24.0 - 2.0 * pbh - 4.0) * 0.5))
        short_p = 1 if pbw < 64.0 else 0
        for i in range(4):
            pbx = px0 + (i % 2) * (pbw + 6.0)
            pby = pby0 + (i // 2) * (pbh + 4.0)
            if i == 0:
                plbl = "M3 Dark"
            elif i == 1:
                plbl = "Light" if short_p == 1 else "Light Clean"
            elif i == 2:
                plbl = "Max FPS"
            else:
                plbl = "Retro" if short_p == 1 else "Sharp Retro"
            if ui.button(pbx, pby, pbw, pbh, plbl, 0) == 1:
                apply_preset(i)


def draw_desktop_preview(px: float, py: float, pw: float, ph: float) -> None:
    col_bg = ui.color("bg")
    col_surf = ui.color("surface")
    col_card = ui.color("card")
    col_txt = ui.color("text")
    col_mut = ui.color("muted")
    col_acc = ui.color("accent")
    col_brd = ui.color("border")

    gfx.rect(px, py, pw, ph, col_bg)
    if bg_grid == 1:
        gx = px + 14.0
        while gx < px + pw - 2.0:
            gfx.line(gx, py, gx, py + ph, 1.0, col_brd)
            gx += 14.0
        gy = py + 12.0
        while gy < py + ph - 2.0:
            gfx.line(px, gy, px + pw, gy, 1.0, col_brd)
            gy += 12.0

    # Window corner schematic in upper half
    ww = floor(pw * 0.62)
    wh = max(28.0, floor(ph * 0.48))
    wx = px + 8.0
    wy = py + 6.0
    wr = min(8.0, win_radius * 0.65)
    if win_shadow == 1:
        draw_rrect(wx + 3.0, wy + 3.0, ww, wh, wr, col_brd)
    draw_rrect(wx, wy, ww, wh, wr, col_card)
    if wr <= 0.5:
        gfx.box(wx, wy, ww, wh, 1.0, col_brd)
    draw_rrect(wx + 1.0, wy + 1.0, ww - 2.0, 10.0, max(0.0, wr - 1.0), col_surf)
    gfx.text(wx + 5.0, wy + 2.0, 8.0, col_txt, f"R:{win_radius}px", 0)
    sh_lbl = "Shadow" if win_shadow == 1 else "Flat"
    gfx.text(wx + 5.0, wy + 16.0, 8.0, col_mut, sh_lbl, 0)

    # Right-side status badges
    info_x = wx + ww + 8.0
    if info_x + 34.0 <= px + pw:
        gfx.text(info_x, wy + 3.0, 8.0, col_acc if bg_grid == 1 else col_mut, "Grid", 0)
        gfx.text(info_x, wy + 16.0, 8.0, col_txt, "Compact" if dock_compact == 1 else "Full", 0)

    # Dock schematic at bottom
    dh = 13.0 if dock_compact == 1 else 16.0
    dw = floor(pw * 0.72) if dock_compact == 1 else floor(pw * 0.92)
    dx = px + floor((pw - dw) * 0.5)
    dy = py + ph - dh - 5.0
    draw_rrect(dx, dy, dw, dh, 4.0, col_surf)
    gfx.box(dx, dy, dw, dh, 1.0, col_brd)

    bx = dx + 4.0
    if show_tty == 1:
        draw_rrect(bx, dy + 2.5, 20.0, dh - 5.0, 2.0, col_card)
        gfx.text(bx + 2.0, dy + 3.5, 8.0, col_txt, "TTY", 0)
        bx += 23.0
    draw_rrect(bx, dy + 2.5, 26.0, dh - 5.0, 2.0, col_acc)
    gfx.text(bx + 2.0, dy + 3.5, 8.0, ui.color("accent_text"), "Apps", 0)
    bx += 29.0
    if bx + 14.0 < dx + dw - (26.0 if show_fps == 1 else 4.0):
        draw_rrect(bx, dy + 2.5, 14.0, dh - 5.0, 2.0, col_card)
    if show_fps == 1:
        fx = dx + dw - 24.0
        draw_rrect(fx, dy + 2.5, 20.0, dh - 5.0, 2.0, col_card)
        gfx.text(fx + 2.0, dy + 3.5, 8.0, col_acc, "FPS", 0)

    gfx.box(px, py, pw, ph, 1.0, col_brd)


def draw_desktop_tab(rx: float, ry: float, rw: float, rh: float, two_col: int, gap: float) -> None:
    global win_radius, win_shadow, bg_grid, show_fps, dock_compact, show_tty, default_wm, cur_wm, need_redraw, max_scroll

    col_txt = ui.color("text")
    col_mut = ui.color("muted")
    col_acc = ui.color("accent")

    if two_col == 1:
        lw = floor((rw - gap) * 0.50)
        rw2 = rw - gap - lw
        lx = rx
        rx2 = rx + lw + gap
        h_win = floor((rh - gap) * 0.50)
        h_wm = rh - gap - h_win
        h_dock = floor((rh - gap) * 0.46)
        h_prev = rh - gap - h_dock
        y_win = ry + card_offset_y(0)
        y_wm = ry + h_win + gap + card_offset_y(1)
        y_dock = ry + card_offset_y(1)
        y_prev = ry + h_dock + gap + card_offset_y(2)
        max_scroll = 0.0
    else:
        lw = rw
        rw2 = rw
        lx = rx
        rx2 = rx
        h_win = 122.0
        h_wm = 122.0
        h_dock = 110.0
        h_prev = 114.0
        y_win = ry - scroll_y + card_offset_y(0)
        y_wm = ry - scroll_y + h_win + gap + card_offset_y(1)
        y_dock = ry - scroll_y + h_win + h_wm + 2.0 * gap + card_offset_y(2)
        y_prev = ry - scroll_y + h_win + h_wm + h_dock + 3.0 * gap + card_offset_y(3)
        max_scroll = max(0.0, (h_win + h_wm + h_dock + h_prev + 3.0 * gap) - rh)

    # 1. Windows card
    if y_win + h_win > 0.0 and y_win < sys.h:
        ui.panel(lx, y_win, lw, h_win, "Windows")
        gfx.text(lx + lw - 40.0, y_win + 6.0, 9.0, col_acc, f"{win_radius} px", 0)
        gfx.text(lx + 8.0, y_win + 23.0, 8.0, col_mut, "Corner Radius", 0)
        new_rad = ui.slider(lx + 8.0, y_win + 36.0, lw - 16.0, win_radius, 0.0, 12.0)
        q_rad = clamp_int(int(round(new_rad)), 0, 12)
        if q_rad != win_radius:
            win_radius = q_rad
            sys.cfg_set("win_radius", win_radius)
            set_status("Saved")
            need_redraw = 1

        tg_y1 = y_win + 62.0
        new_shd = ui.toggle(lx + 8.0, tg_y1, win_shadow, "Window Shadows")
        if new_shd != win_shadow:
            win_shadow = new_shd
            sys.cfg_set("win_shadow", win_shadow)
            set_status("Saved")
            need_redraw = 1

        tg_y2 = y_win + 90.0
        new_grid = ui.toggle(lx + 8.0, tg_y2, bg_grid, "Desktop Grid")
        if new_grid != bg_grid:
            bg_grid = new_grid
            sys.cfg_set("bg_grid", bg_grid)
            set_status("Saved")
            need_redraw = 1

    # 2. Window Manager card
    if y_wm + h_wm > 0.0 and y_wm < sys.h:
        ui.panel(lx, y_wm, lw, h_wm, "Window Manager")
        gfx.text(lx + 8.0, y_wm + 24.0, 9.0, col_txt, f"Active: {cur_wm}", 0)
        bw = min(96.0, (lw - 16.0 - 6.0) * 0.5)
        bx0 = lx + (lw - (2.0 * bw + 6.0)) * 0.5
        bh = 22.0
        if ui.button(bx0, y_wm + 40.0, bw, bh, "Desktop", 1 if cur_wm == "desktop" else 0) == 1:
            if cur_wm != "desktop":
                ok = sys.set_wm("desktop")
                if ok == 1:
                    cur_wm = "desktop"
                    set_status("WM: Desktop")
                else:
                    set_status("WM failed")
                need_redraw = 1
        if ui.button(bx0 + bw + 6.0, y_wm + 40.0, bw, bh, "TileWM", 1 if cur_wm == "tilewm" else 0) == 1:
            if cur_wm != "tilewm":
                ok = sys.set_wm("tilewm")
                if ok == 1:
                    cur_wm = "tilewm"
                    set_status("WM: TileWM")
                else:
                    set_status("WM failed")
                need_redraw = 1

        gfx.text(lx + 8.0, y_wm + 72.0, 8.0, col_mut, "Boot WM (default_wm)", 0)
        if ui.button(bx0, y_wm + 87.0, bw, 20.0, "Desktop", 1 if default_wm == "desktop" else 0) == 1:
            if default_wm != "desktop":
                default_wm = "desktop"
                sys.cfg_set("default_wm", "desktop")
                set_status("Saved")
                need_redraw = 1
        if ui.button(bx0 + bw + 6.0, y_wm + 87.0, bw, 20.0, "TileWM", 1 if default_wm == "tilewm" else 0) == 1:
            if default_wm != "tilewm":
                default_wm = "tilewm"
                sys.cfg_set("default_wm", "tilewm")
                set_status("Saved")
                need_redraw = 1

    # 3. Dock & Bar card
    if y_dock + h_dock > 0.0 and y_dock < sys.h:
        ui.panel(rx2, y_dock, rw2, h_dock, "Dock & Bar")
        row_step = min(28.0, max(22.0, floor((h_dock - 28.0) / 3.0)))
        ty0 = y_dock + 24.0
        new_fps = ui.toggle(rx2 + 8.0, ty0, show_fps, "FPS Counter")
        if new_fps != show_fps:
            show_fps = new_fps
            sys.cfg_set("show_fps", show_fps)
            set_status("Saved")
            need_redraw = 1

        new_cmp = ui.toggle(rx2 + 8.0, ty0 + row_step, dock_compact, "Compact Dock")
        if new_cmp != dock_compact:
            dock_compact = new_cmp
            sys.cfg_set("dock_compact", dock_compact)
            set_status("Saved")
            need_redraw = 1

        new_tty = ui.toggle(rx2 + 8.0, ty0 + 2.0 * row_step, show_tty, "TTY Button")
        if new_tty != show_tty:
            show_tty = new_tty
            sys.cfg_set("show_tty", show_tty)
            set_status("Saved")
            need_redraw = 1

    # 4. Layout Preview card
    if y_prev + h_prev > 0.0 and y_prev < sys.h:
        ui.panel(rx2, y_prev, rw2, h_prev, "Layout Preview")
        draw_desktop_preview(rx2 + 8.0, y_prev + 22.0, rw2 - 16.0, h_prev - 30.0)


def draw_motion_tab(rx: float, ry: float, rw: float, rh: float, two_col: int, gap: float) -> None:
    global anim_scale, win_shadow, bg_grid, cur_wall, win_radius, need_redraw, max_scroll

    col_txt = ui.color("text")
    col_mut = ui.color("muted")
    col_acc = ui.color("accent")
    col_surf = ui.color("surface")
    col_brd = ui.color("border")

    if two_col == 1:
        lw = floor((rw - gap) * 0.50)
        rw2 = rw - gap - lw
        lx = rx
        rx2 = rx + lw + gap
        h_anim = rh
        h_perf = rh
        y_anim = ry + card_offset_y(0)
        y_perf = ry + card_offset_y(1)
        max_scroll = 0.0
    else:
        lw = rw
        rw2 = rw
        lx = rx
        rx2 = rx
        h_anim = 166.0
        h_perf = 176.0
        y_anim = ry - scroll_y + card_offset_y(0)
        y_perf = ry - scroll_y + h_anim + gap + card_offset_y(1)
        max_scroll = max(0.0, (h_anim + h_perf + gap) - rh)

    # 1. Animation Speed card
    if y_anim + h_anim > 0.0 and y_anim < sys.h:
        ui.panel(lx, y_anim, lw, h_anim, "Animation Speed")
        anim_lbl = "Off" if anim_scale < 0.05 else f"{anim_scale:.1f}x"
        gfx.text(lx + lw - 38.0, y_anim + 6.0, 9.0, col_acc, anim_lbl, 0)

        slider_in = min(2.0, anim_scale)
        new_anim = ui.slider(lx + 8.0, y_anim + 34.0, lw - 16.0, slider_in, 0.0, 2.0)
        q_anim = clamp_float(round(new_anim * 10.0) / 10.0, 0.0, 2.0)
        if abs(q_anim - slider_in) > 0.01:
            anim_scale = q_anim
            sys.cfg_set("anim_scale", f"{anim_scale:.1f}")
            set_status("Saved")
            need_redraw = 1

        gfx.text(lx + 8.0, y_anim + 56.0, 8.0, col_mut, "0.0", 0)
        gfx.text(lx + floor(lw * 0.5) - 8.0, y_anim + 56.0, 8.0, col_mut, "1.0", 0)
        gfx.text(lx + lw - 24.0, y_anim + 56.0, 8.0, col_mut, "2.0", 0)

        # 4 quick buttons in 2x2 grid
        bw = min(96.0, (lw - 16.0 - 6.0) * 0.5)
        bx0 = lx + (lw - (2.0 * bw + 6.0)) * 0.5
        bh = 24.0
        for i in range(4):
            bx = bx0 + (i % 2) * (bw + 6.0)
            by = y_anim + 76.0 + (i // 2) * (bh + 6.0)
            pv = ANIM_PRESETS[i]
            act = 1 if abs(anim_scale - pv) < 0.05 else 0
            if ui.button(bx, by, bw, bh, ANIM_LABELS[i], act) == 1:
                if abs(anim_scale - pv) >= 0.05:
                    anim_scale = pv
                    sys.cfg_set("anim_scale", f"{anim_scale:.1f}")
                    set_status("Saved")
                    need_redraw = 1

        if h_anim >= 180.0:
            gfx.line(lx + 8.0, y_anim + 148.0, lx + lw - 8.0, y_anim + 148.0, 1.0, col_brd)
            gfx.text(lx + 8.0, y_anim + 160.0, 8.0, col_mut, "Controls motion speed for:", 0)
            gfx.text(lx + 8.0, y_anim + 176.0, 8.0, col_txt, "- Window open / close", 0)
            gfx.text(lx + 8.0, y_anim + 192.0, 8.0, col_txt, "- Maximize & minimize", 0)
            gfx.text(lx + 8.0, y_anim + 208.0, 8.0, col_txt, "- Dock pill & launcher", 0)
            gfx.text(lx + 8.0, y_anim + 232.0, 8.0, col_mut, f"Current: {anim_lbl}", 0)

    # 2. Performance card
    if y_perf + h_perf > 0.0 and y_perf < sys.h:
        ui.panel(rx2, y_perf, rw2, h_perf, "Performance")
        fps_num = float(info_fps) if info_fps != "" else sys.fps
        if fps_num < 0.0:
            fps_num = 0.0
        gfx.text(rx2 + 10.0, y_perf + 28.0, 13.0, col_acc, f"{fps_num:.0f} FPS", 0)

        smooth_lbl = "Smooth" if fps_num >= 50.0 else ("Moderate" if fps_num >= 28.0 else "Heavy Load")
        gfx.text(rx2 + rw2 - 64.0, y_perf + 32.0, 8.0, col_mut, smooth_lbl, 0)

        bar_w = rw2 - 20.0
        bar_h = 10.0
        bar_y = y_perf + 52.0
        draw_rrect(rx2 + 10.0, bar_y, bar_w, bar_h, 4.0, col_surf)
        fill_ratio = clamp_float(fps_num / 60.0, 0.05, 1.0)
        draw_rrect(rx2 + 10.0, bar_y, bar_w * fill_ratio, bar_h, 4.0, col_acc)
        gfx.box(rx2 + 10.0, bar_y, bar_w, bar_h, 1.0, col_brd)

        if h_perf >= 190.0:
            gfx.line(rx2 + 8.0, y_perf + 76.0, rx2 + rw2 - 8.0, y_perf + 76.0, 1.0, col_brd)
            gfx.text(rx2 + 10.0, y_perf + 88.0, 8.0, col_txt, "Shadows: " + ("On" if win_shadow == 1 else "Off"), 0)
            gfx.text(rx2 + 10.0, y_perf + 104.0, 8.0, col_txt, "Grid: " + ("On" if bg_grid == 1 else "Off"), 0)
            gfx.text(rx2 + 10.0, y_perf + 120.0, 8.0, col_txt, f"Wallpaper: {cur_wall}", 0)

        is_max_fps = 1 if (anim_scale < 0.05 and win_shadow == 0 and bg_grid == 0 and cur_wall == "solid") else 0
        pb_w = min(176.0, rw2 - 16.0)
        pb_x = rx2 + (rw2 - pb_w) * 0.5
        btn1_y = y_perf + h_perf - 64.0
        btn2_y = y_perf + h_perf - 32.0
        if ui.button(pb_x, btn1_y, pb_w, 24.0, "Enable Max FPS", 1 if is_max_fps == 0 else 0) == 1:
            anim_scale = 0.0
            win_shadow = 0
            bg_grid = 0
            cur_wall = "solid"
            sys.cfg_set("anim_scale", "0.0")
            sys.cfg_set("win_shadow", 0)
            sys.cfg_set("bg_grid", 0)
            sys.cfg_set("wallpaper", "solid")
            set_status("Max FPS")
            need_redraw = 1

        if ui.button(pb_x, btn2_y, pb_w, 24.0, "Restore Visuals", 0) == 1:
            anim_scale = 1.0
            win_shadow = 1
            win_radius = 8
            cur_wall = "default"
            sys.cfg_set("anim_scale", "1.0")
            sys.cfg_set("win_shadow", 1)
            sys.cfg_set("win_radius", 8)
            sys.cfg_set("wallpaper", "default")
            set_status("Saved")
            need_redraw = 1


def draw_input_tab(rx: float, ry: float, rw: float, rh: float, two_col: int, gap: float) -> None:
    global dblclick_ms, cursor_blink, dbl_last_t, dbl_state, dbl_dt_ms, need_redraw, max_scroll

    col_txt = ui.color("text")
    col_mut = ui.color("muted")
    col_acc = ui.color("accent")
    col_acc_txt = ui.color("accent_text")
    col_surf = ui.color("surface")
    col_brd = ui.color("border")

    if two_col == 1:
        lw = floor((rw - gap) * 0.50)
        rw2 = rw - gap - lw
        lx = rx
        rx2 = rx + lw + gap
        h_mouse = floor((rh - gap) * 0.56)
        h_curs = rh - gap - h_mouse
        h_test = rh
        y_mouse = ry + card_offset_y(0)
        y_curs = ry + h_mouse + gap + card_offset_y(1)
        y_test = ry + card_offset_y(1)
        max_scroll = 0.0
    else:
        lw = rw
        rw2 = rw
        lx = rx
        rx2 = rx
        h_mouse = 136.0
        h_curs = 96.0
        h_test = 164.0
        y_mouse = ry - scroll_y + card_offset_y(0)
        y_curs = ry - scroll_y + h_mouse + gap + card_offset_y(1)
        y_test = ry - scroll_y + h_mouse + h_curs + 2.0 * gap + card_offset_y(2)
        max_scroll = max(0.0, (h_mouse + h_curs + h_test + 2.0 * gap) - rh)

    # 1. Mouse card
    if y_mouse + h_mouse > 0.0 and y_mouse < sys.h:
        ui.panel(lx, y_mouse, lw, h_mouse, "Mouse")
        gfx.text(lx + lw - 46.0, y_mouse + 6.0, 9.0, col_acc, f"{dblclick_ms} ms", 0)
        gfx.text(lx + 8.0, y_mouse + 24.0, 8.0, col_mut, "Double-Click Window", 0)

        new_dbl = ui.slider(lx + 8.0, y_mouse + 42.0, lw - 16.0, dblclick_ms, 200.0, 650.0)
        q_dbl = clamp_int(int(round(new_dbl / 25.0) * 25.0), 200, 650)
        if q_dbl != dblclick_ms:
            dblclick_ms = q_dbl
            sys.cfg_set("dblclick_ms", dblclick_ms)
            set_status("Saved")
            need_redraw = 1

        gfx.text(lx + 8.0, y_mouse + 64.0, 8.0, col_mut, "200 ms", 0)
        gfx.text(lx + lw - 40.0, y_mouse + 64.0, 8.0, col_mut, "650 ms", 0)

        pbw = min(58.0, (lw - 16.0 - 8.0) / 3.0)
        px0 = lx + (lw - (3.0 * pbw + 8.0)) * 0.5
        for i in range(3):
            pbx = px0 + i * (pbw + 4.0)
            pv = DBL_PRESETS[i]
            if ui.button(pbx, y_mouse + 84.0, pbw, 22.0, DBL_LABELS[i], 1 if dblclick_ms == pv else 0) == 1:
                if dblclick_ms != pv:
                    dblclick_ms = pv
                    sys.cfg_set("dblclick_ms", dblclick_ms)
                    set_status("Saved")
                    need_redraw = 1

        if h_mouse >= 132.0:
            gfx.text(lx + 8.0, y_mouse + 116.0, 8.0, col_mut, "Used in Files & titlebar", 0)

    # 2. Text Cursor card
    if y_curs + h_curs > 0.0 and y_curs < sys.h:
        ui.panel(lx, y_curs, lw, h_curs, "Text Cursor")
        new_blink = ui.toggle(lx + 8.0, y_curs + 28.0, cursor_blink, "Cursor Blink")
        if new_blink != cursor_blink:
            cursor_blink = new_blink
            sys.cfg_set("cursor_blink", cursor_blink)
            set_status("Saved")
            need_redraw = 1

        box_y = y_curs + 54.0
        box_h = min(32.0, max(22.0, h_curs - 62.0))
        draw_rrect(lx + 8.0, box_y, lw - 16.0, box_h, 4.0, col_surf)
        gfx.box(lx + 8.0, box_y, lw - 16.0, box_h, 1.0, col_brd)
        gfx.text(lx + 14.0, box_y + floor((box_h - 10.0) * 0.5), 9.0, col_txt, "penos> edit", 1)
        if blink_vis == 1 or cursor_blink == 0:
            gfx.rect(lx + 84.0, box_y + floor((box_h - 12.0) * 0.5), 6.0, 12.0, col_acc)

    # 3. Double-Click Test card
    if y_test + h_test > 0.0 and y_test < sys.h:
        ui.panel(rx2, y_test, rw2, h_test, "Double-Click Test")
        pad_x = rx2 + 10.0
        pad_y = y_test + 26.0
        pad_w = rw2 - 20.0
        pad_h = max(72.0, h_test - 88.0)

        hov = ui.hit(pad_x, pad_y, pad_w, pad_h)
        if hov == 1 and inp.mclick == 1:
            now_t = sys.time
            dt_ms = int(round((now_t - dbl_last_t) * 1000.0))
            if dbl_state == 1 and dt_ms >= 0 and dt_ms <= dblclick_ms:
                dbl_state = 2
                dbl_dt_ms = dt_ms
                dbl_last_t = -10.0
            else:
                dbl_state = 1
                dbl_last_t = now_t
            need_redraw = 1

        if dbl_state == 2:
            draw_rrect(pad_x, pad_y, pad_w, pad_h, 6.0, col_acc)
            if pad_w >= 160.0:
                msg = f"Double-click OK! ({dbl_dt_ms} ms)"
                gfx.text(pad_x + 10.0, pad_y + floor(pad_h * 0.5) - 6.0, 8.0, col_acc_txt, msg, 0)
            else:
                gfx.text(pad_x + 10.0, pad_y + floor(pad_h * 0.5) - 10.0, 8.0, col_acc_txt, "Double-click OK!", 0)
                gfx.text(pad_x + 10.0, pad_y + floor(pad_h * 0.5) + 4.0, 8.0, col_acc_txt, f"({dbl_dt_ms} ms)", 0)
        elif dbl_state == 1:
            draw_rrect(pad_x, pad_y, pad_w, pad_h, 6.0, col_surf)
            gfx.box(pad_x, pad_y, pad_w, pad_h, 2.0, col_acc)
            gfx.text(pad_x + 14.0, pad_y + floor(pad_h * 0.5) - 6.0, 9.0, col_acc, "Click again...", 0)
        else:
            draw_rrect(pad_x, pad_y, pad_w, pad_h, 6.0, col_surf)
            gfx.box(pad_x, pad_y, pad_w, pad_h, 1.5 if hov == 1 else 1.0, col_acc if hov == 1 else col_brd)
            gfx.text(pad_x + 14.0, pad_y + floor(pad_h * 0.5) - 10.0, 9.0, col_txt, "Click pad twice", 0)
            gfx.text(pad_x + 14.0, pad_y + floor(pad_h * 0.5) + 6.0, 8.0, col_mut, f"Limit: {dblclick_ms} ms", 0)

        rpad_w = min(176.0, rw2 - 20.0)
        if ui.button(rx2 + (rw2 - rpad_w) * 0.5, y_test + h_test - 34.0, rpad_w, 24.0, "Reset Pad", 0) == 1:
            dbl_state = 0
            dbl_last_t = -10.0
            dbl_dt_ms = 0
            need_redraw = 1


def draw_apps_tab(rx: float, ry: float, rw: float, rh: float, two_col: int, gap: float) -> None:
    global apps_page, confirm_del_idx, confirm_del_t, pending_app_refresh, need_redraw, max_scroll

    col_txt = ui.color("text")
    col_mut = ui.color("muted")
    col_surf = ui.color("surface")

    if two_col == 1:
        lw = floor((rw - gap) * 0.50)
        rw2 = rw - gap - lw
        lx = rx
        rx2 = rx + lw + gap
        h_bin = rh
        h_assoc = rh
        y_bin = ry + card_offset_y(0)
        y_assoc = ry + card_offset_y(1)
        max_scroll = 0.0
    else:
        lw = rw
        rw2 = rw
        lx = rx
        rx2 = rx
        h_bin = 228.0
        h_assoc = 186.0
        y_bin = ry - scroll_y + card_offset_y(0)
        y_assoc = ry - scroll_y + h_bin + gap + card_offset_y(1)
        max_scroll = max(0.0, (h_bin + h_assoc + gap) - rh)

    # 1. Installed /bin card
    if y_bin + h_bin > 0.0 and y_bin < sys.h:
        ui.panel(lx, y_bin, lw, h_bin, "Installed /bin")
        tot_ab = min(196.0, lw - 16.0)
        inst_w = floor((tot_ab - 6.0) * 0.58)
        ref_w = tot_ab - inst_w - 6.0
        ab_x0 = lx + (lw - tot_ab) * 0.5
        if ui.button(ab_x0, y_bin + 22.0, inst_w, 20.0, "Install App", 1) == 1:
            sys.app_install()
            pending_app_refresh = 1
            set_status("Installer...")
            need_redraw = 1
        if ui.button(ab_x0 + inst_w + 6.0, y_bin + 22.0, ref_w, 20.0, "Refresh", 0) == 1:
            refresh_apps()
            set_status("Refreshed")
            need_redraw = 1

        n_apps = len(bin_files)
        rows_avail = max(3, int(floor((h_bin - 78.0) / 26.0)))
        if rows_avail > 6:
            rows_avail = 6
        start_i = apps_page * rows_avail
        if start_i >= n_apps and apps_page > 0:
            apps_page = 0
            start_i = 0

        if n_apps == 0:
            gfx.text(lx + 10.0, y_bin + 52.0, 9.0, col_mut, "No .ps apps in /bin", 0)
        else:
            end_i = min(n_apps, start_i + rows_avail)
            for idx in range(start_i, end_i):
                row_i = idx - start_i
                row_y = y_bin + 48.0 + row_i * 26.0
                fname = bin_files[idx]
                draw_rrect(lx + 8.0, row_y, lw - 16.0, 22.0, 4.0, col_surf)
                max_ch = max(8, int(floor((lw - 74.0) / 5.5)))
                gfx.text(lx + 13.0, row_y + 6.0, 8.0, col_txt, trim_clip(fname, max_ch), 1)

                if fname == "settings.ps":
                    gfx.text(lx + lw - 40.0, row_y + 6.0, 8.0, col_mut, "Core", 0)
                else:
                    if confirm_del_idx == idx:
                        if ui.button(lx + lw - 52.0, row_y + 2.0, 42.0, 18.0, "Sure?", 1) == 1:
                            vfs.rm("/bin/" + fname)
                            if sys.err == 0:
                                refresh_apps()
                                set_status("Removed")
                            else:
                                set_status("Remove err")
                            need_redraw = 1
                            break
                    else:
                        if ui.button(lx + lw - 44.0, row_y + 2.0, 34.0, 18.0, "Del", 0) == 1:
                            confirm_del_idx = idx
                            confirm_del_t = 3.0
                            need_redraw = 1

        # Pagination / count footer inside card
        foot_y = y_bin + h_bin - 25.0
        if n_apps > rows_avail:
            total_pages = (n_apps + rows_avail - 1) // rows_avail
            if ui.button(lx + 8.0, foot_y, 38.0, 18.0, "Prev", 0) == 1:
                if apps_page > 0:
                    apps_page -= 1
                    confirm_del_idx = -1
                    need_redraw = 1
            gfx.text(lx + floor(lw * 0.5) - 12.0, foot_y + 4.0, 8.0, col_mut, f"{apps_page + 1}/{total_pages}", 0)
            if ui.button(lx + lw - 46.0, foot_y, 38.0, 18.0, "Next", 0) == 1:
                if apps_page + 1 < total_pages:
                    apps_page += 1
                    confirm_del_idx = -1
                    need_redraw = 1
        else:
            gfx.text(lx + 10.0, foot_y + 4.0, 8.0, col_mut, f"Total: {n_apps} apps", 0)

    # 2. File Associations card
    if y_assoc + h_assoc > 0.0 and y_assoc < sys.h:
        ui.panel(rx2, y_assoc, rw2, h_assoc, "File Associations")
        n_rules = len(assoc_lines)
        if n_rules == 0:
            gfx.text(rx2 + 10.0, y_assoc + 30.0, 9.0, col_mut, "No /etc/assoc.conf rules", 0)
        else:
            max_rows = max(3, int(floor((h_assoc - 64.0) / 22.0)))
            show_n = min(n_rules, max_rows)
            max_ch = max(12, int(floor((rw2 - 28.0) / 5.2)))
            for i in range(show_n):
                ry_r = y_assoc + 26.0 + i * 22.0
                draw_rrect(rx2 + 8.0, ry_r, rw2 - 16.0, 19.0, 4.0, col_surf)
                gfx.text(rx2 + 13.0, ry_r + 5.0, 8.0, col_txt, trim_clip(assoc_lines[i], max_ch), 1)

        asc_bw = min(176.0, rw2 - 16.0)
        if ui.button(rx2 + (rw2 - asc_bw) * 0.5, y_assoc + h_assoc - 32.0, asc_bw, 24.0, "Copy assoc.conf", 0) == 1:
            if assoc_raw != "":
                sys.clip_set(assoc_raw)
                set_status("Copied!")
            else:
                set_status("Not found")


def draw_system_tab(rx: float, ry: float, rw: float, rh: float, two_col: int, gap: float, w: float, h: float) -> None:
    global confirm_reset, confirm_reset_t, need_redraw, max_scroll

    col_txt = ui.color("text")
    col_mut = ui.color("muted")
    col_acc = ui.color("accent")
    col_brd = ui.color("border")

    if two_col == 1:
        lw = floor((rw - gap) * 0.50)
        rw2 = rw - gap - lw
        lx = rx
        rx2 = rx + lw + gap
        h_info = rh
        h_act = rh
        y_info = ry + card_offset_y(0)
        y_act = ry + card_offset_y(1)
        max_scroll = 0.0
    else:
        lw = rw
        rw2 = rw
        lx = rx
        rx2 = rx
        h_info = 198.0
        h_act = 196.0
        y_info = ry - scroll_y + card_offset_y(0)
        y_act = ry - scroll_y + h_info + gap + card_offset_y(1)
        max_scroll = max(0.0, (h_info + h_act + gap) - rh)

    # 1. System Info card
    if y_info + h_info > 0.0 and y_info < sys.h:
        ui.panel(lx, y_info, lw, h_info, "System Info")
        cp_w = min(66.0, max(44.0, lw - 86.0))
        if ui.button(lx + lw - cp_w - 8.0, y_info + 3.0, cp_w, 16.0, "Copy Info", 0) == 1:
            acc_s = cur_accent if cur_accent != "" else "default"
            anim_s = "Off" if anim_scale < 0.05 else f"{anim_scale:.1f}x"
            sc_s = f"{int(round(cur_ui_scale * 100))}%"
            info_txt = (
                f"PenOS {os_ver}\n"
                f"WM: {cur_wm}\n"
                f"Theme: {cur_theme}\n"
                f"Accent: {acc_s}\n"
                f"Scale: {sc_s}\n"
                f"Wallpaper: {cur_wall}\n"
                f"FPS: {info_fps}\n"
                f"Anim: {anim_s}"
            )
            sys.clip_set(info_txt)
            set_status("Copied")
        row_h = min(26.0, max(20.0, floor((h_info - 32.0) / 8.0)))
        val_x = lx + floor(lw * 0.52)

        ry_i = y_info + 26.0
        gfx.text(lx + 8.0, ry_i, 8.0, col_mut, "Version", 0)
        gfx.text(val_x, ry_i, 8.0, col_txt, os_ver, 0)
        ry_i += row_h

        gfx.text(lx + 8.0, ry_i, 8.0, col_mut, "Active WM", 0)
        gfx.text(val_x, ry_i, 8.0, col_acc, cur_wm, 0)
        ry_i += row_h

        gfx.text(lx + 8.0, ry_i, 8.0, col_mut, "Live FPS", 0)
        gfx.text(val_x, ry_i, 8.0, col_txt, info_fps, 0)
        ry_i += row_h

        gfx.text(lx + 8.0, ry_i, 8.0, col_mut, "VFS Files", 0)
        gfx.text(val_x, ry_i, 8.0, col_txt, info_files, 0)
        ry_i += row_h

        gfx.text(lx + 8.0, ry_i, 8.0, col_mut, "VFS Bytes", 0)
        gfx.text(val_x, ry_i, 8.0, col_txt, f"{info_bytes} B", 0)
        ry_i += row_h

        up_val = int(float(info_uptime)) if info_uptime != "" else 0
        up_str = f"{up_val}s" if up_val < 60 else f"{up_val // 60}m {up_val % 60}s"
        gfx.text(lx + 8.0, ry_i, 8.0, col_mut, "Uptime", 0)
        gfx.text(val_x, ry_i, 8.0, col_txt, up_str, 0)
        ry_i += row_h

        gfx.text(lx + 8.0, ry_i, 8.0, col_mut, "Window", 0)
        gfx.text(val_x, ry_i, 8.0, col_txt, f"{int(w)}x{int(h)}", 0)
        ry_i += row_h

        if ry_i + 12.0 <= y_info + h_info:
            gfx.text(lx + 8.0, ry_i, 8.0, col_mut, "Heap", 0)
            gfx.text(val_x, ry_i, 8.0, col_txt, f"{sys.heap_used()}", 0)

    # 2. Backup & Config card
    if y_act + h_act > 0.0 and y_act < sys.h:
        ui.panel(rx2, y_act, rw2, h_act, "Backup & Config")
        bw = min(176.0, rw2 - 16.0)
        bx_act = rx2 + (rw2 - bw) * 0.5
        bh = 24.0
        bgap = 8.0
        by = y_act + 26.0
        compact_b = 1 if bw < 134.0 else 0

        lbl_snap = "Export Snapshot" if compact_b == 1 else "Export VFS Snapshot"
        if ui.button(bx_act, by, bw, bh, lbl_snap, 1) == 1:
            sys.snap_save()
            set_status("Snapshot ready")

        by += bh + bgap
        if ui.button(bx_act, by, bw, bh, "Reload Config", 0) == 1:
            sys.cfg_reload()
            load_config()
            refresh_info()
            set_status("Reloaded")
            need_redraw = 1

        by += bh + bgap
        lbl_copy = "Copy Config" if compact_b == 1 else "Copy settings.cfg"
        if ui.button(bx_act, by, bw, bh, lbl_copy, 0) == 1:
            cfg_txt = vfs.read("/etc/settings.cfg")
            if sys.err == 0:
                sys.clip_set(cfg_txt)
                set_status("Copied!")
            else:
                set_status("Not found")

        by += bh + bgap
        if confirm_reset == 1:
            if ui.button(bx_act, by, bw, bh, "Confirm Reset?", 1) == 1:
                confirm_reset = 0
                confirm_reset_t = 0.0
                reset_all_defaults()
        else:
            lbl_rst = "Reset Defaults" if compact_b == 1 else "Reset All Defaults"
            if ui.button(bx_act, by, bw, bh, lbl_rst, 0) == 1:
                confirm_reset = 1
                confirm_reset_t = 3.0
                set_status("Confirm?")
                need_redraw = 1

        note_y = by + bh + 12.0
        if note_y + 24.0 <= y_act + h_act:
            gfx.line(rx2 + 8.0, note_y - 4.0, rx2 + rw2 - 8.0, note_y - 4.0, 1.0, col_brd)
            gfx.text(rx2 + 8.0, note_y + 2.0, 8.0, col_mut, "/etc/settings.cfg", 0)
            gfx.text(rx2 + 8.0, note_y + 16.0, 8.0, col_mut, f"Boot: {default_wm}", 0)


def draw() -> None:
    global need_redraw

    col_bg = ui.color("bg")
    col_surf = ui.color("surface")
    col_txt = ui.color("text")
    col_mut = ui.color("muted")
    col_acc = ui.color("accent")
    col_brd = ui.color("border")

    gfx.clear(col_bg)

    w = max(180.0, sys.w)
    h = max(160.0, sys.h)

    sidebar_w = 128.0 if w >= 600.0 else (120.0 if w >= 460.0 else (112.0 if w >= 320.0 else 92.0))

    # Right workspace area first (so sidebar stays clean on top)
    pad = 8.0
    gap = 8.0
    two_col = 1 if w >= 420.0 else 0
    raw_rw = max(80.0, w - sidebar_w - 2.0 * pad - (6.0 if two_col == 0 else 0.0))
    if two_col == 1 and raw_rw > 440.0:
        rw = 440.0
        rx = sidebar_w + pad + floor((raw_rw - rw) * 0.5)
    else:
        rw = raw_rw
        rx = sidebar_w + pad
    ry = pad
    rh = max(100.0, h - 2.0 * pad)

    if active_tab == 0:
        draw_appearance_tab(rx, ry, rw, rh, two_col, gap)
    elif active_tab == 1:
        draw_desktop_tab(rx, ry, rw, rh, two_col, gap)
    elif active_tab == 2:
        draw_motion_tab(rx, ry, rw, rh, two_col, gap)
    elif active_tab == 3:
        draw_input_tab(rx, ry, rw, rh, two_col, gap)
    elif active_tab == 4:
        draw_apps_tab(rx, ry, rw, rh, two_col, gap)
    else:
        draw_system_tab(rx, ry, rw, rh, two_col, gap, w, h)

    # Scrollbar indicator in 1-column mode when scrollable (unified pill style)
    if two_col == 0 and max_scroll > 0.0:
        sb_h = max(18.0, rh * (rh / (rh + max_scroll)))
        if sb_h > rh:
            sb_h = rh
        sb_y = ry + max(0.0, rh - sb_h) * (scroll_y / max_scroll)
        sb_cx = w - 5.0
        thumb_col = col_acc if sb_drag == 1 else (col_txt if sb_hover == 1 else col_mut)
        gfx.line(sb_cx, ry + 2.0, sb_cx, ry + rh - 2.0, 4.0, col_surf)
        gfx.line(sb_cx, sb_y + 2.0, sb_cx, sb_y + sb_h - 2.0, 4.0, thumb_col)

    # Left vertical sidebar (3 layers: inactive pills -> sliding active pill -> labels)
    gfx.rect(0.0, 0.0, sidebar_w, h, col_surf)
    gfx.line(sidebar_w, 0.0, sidebar_w, h, 1.0, col_brd)

    gfx.text(10.0, 9.0, 10.0, col_txt, "Settings", 0)

    col_acc_txt = ui.color("accent_text")
    tab_w = sidebar_w - 16.0
    tab_h = calc_tab_h(h)

    # Layer 1: inactive tab pills & click detection
    for i in range(6):
        ty = tab_y_for(i, tab_h)
        if ui.tab(8.0, ty, tab_w, tab_h, "", 0) == 1:
            switch_tab(i)

    # Layer 2: single sliding accent pill at floating ind_y
    ign_t = ui.tab(8.0, ind_y, tab_w, tab_h, "", 1)

    # Layer 3: tab labels with contrast tracking nearest pill position ind_y
    best_tab = 0
    best_d = abs(ind_y - tab_y_for(0, tab_h))
    for i in range(1, 6):
        di = abs(ind_y - tab_y_for(i, tab_h))
        if di < best_d:
            best_d = di
            best_tab = i
    for i in range(6):
        ty = tab_y_for(i, tab_h)
        lbl: str = TAB_LABELS[i]
        is_hi = 1 if i == best_tab else 0
        tcol = col_acc_txt if is_hi == 1 else (col_txt if ui.hit(8.0, ty, tab_w, tab_h) == 1 else col_mut)
        tx = 8.0 + (tab_w - len(lbl) * 6.67) * 0.5
        if tx < 12.0:
            tx = 12.0
        gfx.text(tx, ty + (tab_h - 10.0) * 0.5, 10.0, tcol, lbl, 1)

    # Bottom status & PenOS version in sidebar
    gfx.line(8.0, h - 40.0, sidebar_w - 8.0, h - 40.0, 1.0, col_brd)
    if status_t > 0.0 and status_msg != "":
        gfx.text(10.0, h - 33.0, 8.0, col_acc, trim_clip(status_msg, 15), 0)
    else:
        gfx.text(10.0, h - 33.0, 8.0, col_mut, "Ready", 0)
    gfx.text(10.0, h - 18.0, 8.0, col_mut, trim_clip(f"PenOS {os_ver}", 15), 0)

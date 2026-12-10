"""Graphical File Manager (Files) for PenOS v0.7.0 built on ui.* and vfs.*."""
# @pkg name=Files icon=files bin=/bin/files.ps
from penos import app, gfx, inp, sys, ui, vfs, floor, min, max

app.window("Files", 384, 236)

# Pre-allocated lists (zero per-frame heap growth)
names: list[str] = []
types: list[str] = []
sizes: list[int] = []
dir_buf: list[str] = []
file_buf: list[str] = []

cur_dir: str = "/home/user"
sel_idx: int = 0
scroll: int = 0
status_msg: str = ""
need_redraw: int = 1
pending_act: int = 0
pending_refresh: int = 0

click_t: float = -10.0
click_idx: int = -1
dbl_ms: int = 400

prev_w: float = 0.0
prev_h: float = 0.0
prev_foc: int = 1
prev_mx: float = -1.0
prev_my: float = -1.0


def join_path(base: str, name: str) -> str:
    if base == "/":
        return "/" + name
    return base + "/" + name


def parent_dir(path: str) -> str:
    if path == "/" or path == "":
        return "/"
    n = len(path)
    i = n - 1
    while i > 0 and path[i] != "/":
        i -= 1
    if i <= 0:
        return "/"
    return path[:i]


def trim_str(s: str, max_ch: int) -> str:
    if max_ch <= 0:
        return ""
    if len(s) <= max_ch:
        return s
    if max_ch <= 2:
        return s[:max_ch]
    return s[: max_ch - 2] + ".."


def ends_with(s: str, suf: str) -> int:
    ls = len(s)
    lf = len(suf)
    if ls < lf:
        return 0
    if s[ls - lf : ls] == suf:
        return 1
    return 0


def load_dir(path: str) -> None:
    global cur_dir, sel_idx, scroll, need_redraw
    if vfs.isdir(path) == 0:
        path = "/"
    cur_dir = path
    raw = vfs.ls(cur_dir)

    names.clear()
    types.clear()
    sizes.clear()
    dir_buf.clear()
    file_buf.clear()

    if raw != "":
        n = len(raw)
        start = 0
        i = 0
        while i <= n:
            if i == n or raw[i] == "\n":
                if i > start:
                    ent = raw[start:i]
                    le = len(ent)
                    if le > 0 and ent[le - 1] == "/":
                        dir_buf.append(ent[: le - 1])
                    else:
                        file_buf.append(ent)
                start = i + 1
            i += 1

    if cur_dir != "/":
        names.append("..")
        types.append("up")
        sizes.append(0)

    for d in dir_buf:
        names.append(d)
        types.append("d")
        sizes.append(0)

    for f in file_buf:
        fp = join_path(cur_dir, f)
        names.append(f)
        types.append("f")
        sizes.append(vfs.size(fp))

    if len(names) > 0:
        if sel_idx >= len(names):
            sel_idx = len(names) - 1
        if sel_idx < 0:
            sel_idx = 0
    else:
        sel_idx = -1
    scroll = 0
    need_redraw = 1


def resolve_assoc(path: str) -> str:
    cfg = vfs.read("/etc/assoc.conf")
    if sys.err != 0 or cfg == "":
        return ""
    n = len(cfg)
    start = 0
    i = 0
    while i <= n:
        if i == n or cfg[i] == "\n":
            if i > start:
                line = cfg[start:i]
                eq = line.find("=")
                if eq > 0:
                    ext = line[:eq]
                    app_p = line[eq + 1 :]
                    if ends_with(path, ext) == 1:
                        return app_p
            start = i + 1
        i += 1
    return ""


def open_item(idx: int) -> None:
    global status_msg, need_redraw
    if idx < 0 or idx >= len(names):
        return
    tp = types[idx]
    nm = names[idx]
    if tp == "up":
        sel_idx_reset = 0
        load_dir(parent_dir(cur_dir))
        status_msg = ""
        return
    fp = join_path(cur_dir, nm)
    if tp == "d":
        load_dir(fp)
        status_msg = ""
        return
    if ends_with(nm, ".ps") == 1:
        sys.spawn(fp)
        status_msg = "Launched " + nm
        need_redraw = 1
        return
    assoc_app = resolve_assoc(fp)
    if assoc_app != "":
        if vfs.exists(assoc_app) == 1:
            sys.spawn(assoc_app, fp)
            status_msg = "Opened " + nm
        else:
            status_msg = "Missing: " + assoc_app
        need_redraw = 1
        return
    sys.open_editor(fp)
    status_msg = "Edit " + nm
    need_redraw = 1


def copy_selected_path() -> None:
    global status_msg, need_redraw
    if sel_idx < 0 or sel_idx >= len(names):
        return
    if types[sel_idx] == "up":
        fp = cur_dir
    else:
        fp = join_path(cur_dir, names[sel_idx])
    sys.clip_set(fp)
    status_msg = "Copied: " + fp
    need_redraw = 1


def clamp_scroll(vis: int) -> None:
    global scroll
    max_s = max(0, len(names) - vis)
    if scroll < 0:
        scroll = 0
    if scroll > max_s:
        scroll = max_s


def ensure_sel_visible(vis: int) -> None:
    global scroll
    if sel_idx < 0:
        return
    if sel_idx < scroll:
        scroll = sel_idx
    elif sel_idx >= scroll + vis:
        scroll = sel_idx - vis + 1
    clamp_scroll(vis)


def run_pending_action() -> None:
    global pending_act, pending_refresh, status_msg, need_redraw
    act = pending_act
    pending_act = 0

    if act == 1:
        nm = sys.prompt("New folder name:")
        if nm != "":
            fp = join_path(cur_dir, nm)
            vfs.mkdir(fp)
            if sys.err == 0:
                status_msg = "Created: " + nm
                load_dir(cur_dir)
            else:
                status_msg = "mkdir failed"
                need_redraw = 1
        else:
            need_redraw = 1
        return

    if act == 2:
        if sel_idx < 0 or sel_idx >= len(names) or types[sel_idx] == "up":
            status_msg = "Select item to rename"
            need_redraw = 1
            return
        old_nm = names[sel_idx]
        old_fp = join_path(cur_dir, old_nm)
        if old_fp == "/":
            status_msg = "Cannot rename /"
            need_redraw = 1
            return
        new_nm = sys.prompt("Rename '" + old_nm + "' to:")
        if new_nm != "" and new_nm != old_nm:
            new_fp = join_path(cur_dir, new_nm)
            vfs.rename(old_fp, new_fp)
            if sys.err == 0:
                status_msg = "Renamed to " + new_nm
                load_dir(cur_dir)
            else:
                status_msg = "Rename failed"
                need_redraw = 1
        else:
            need_redraw = 1
        return

    if act == 3:
        if sel_idx < 0 or sel_idx >= len(names) or types[sel_idx] == "up":
            status_msg = "Cannot delete .."
            need_redraw = 1
            return
        old_nm = names[sel_idx]
        old_fp = join_path(cur_dir, old_nm)
        if old_fp == "/":
            status_msg = "Cannot delete /"
            need_redraw = 1
            return
        vfs.rm(old_fp)
        if sys.err == 0:
            status_msg = "Deleted: " + old_nm
            load_dir(cur_dir)
        else:
            status_msg = "Delete failed"
            need_redraw = 1
        return

    if act == 4:
        if sel_idx < 0 or sel_idx >= len(names) or types[sel_idx] != "f":
            status_msg = "Select a file to copy"
            need_redraw = 1
            return
        old_nm = names[sel_idx]
        old_fp = join_path(cur_dir, old_nm)
        dst = sys.prompt("Copy '" + old_nm + "' to path:")
        if dst != "":
            if dst[0] != "/":
                dst = join_path(cur_dir, dst)
            vfs.cp(old_fp, dst)
            if sys.err == 0:
                status_msg = "Copied to " + dst
                load_dir(cur_dir)
            else:
                status_msg = "Copy failed"
                need_redraw = 1
        else:
            need_redraw = 1
        return

    if act == 5:
        sys.import_file(cur_dir)
        pending_refresh = 1
        status_msg = "Import..."
        need_redraw = 1


def init() -> None:
    global dbl_ms, need_redraw
    d_cfg = sys.cfg_get("dblclick_ms")
    if d_cfg != "":
        v = int(d_cfg)
        if 150 <= v <= 1000:
            dbl_ms = v
    if vfs.isdir("/home/user") == 1:
        load_dir("/home/user")
    else:
        load_dir("/")
    need_redraw = 1
    app.redraw()


def tick() -> None:
    global pending_refresh, sel_idx, scroll, status_msg, need_redraw
    global click_t, click_idx, prev_w, prev_h, prev_foc, prev_mx, prev_my

    if pending_refresh == 1:
        pending_refresh = 0
        load_dir(cur_dir)
        status_msg = "Refreshed"
        need_redraw = 1

    if pending_act > 0:
        run_pending_action()

    if sys.w != prev_w or sys.h != prev_h or sys.focused != prev_foc:
        prev_w = sys.w
        prev_h = sys.h
        prev_foc = sys.focused
        need_redraw = 1

    if inp.mx != prev_mx or inp.my != prev_my:
        prev_mx = inp.mx
        prev_my = inp.my
        if inp.my < 45.0:
            need_redraw = 1

    list_h = max(18.0, sys.h - 47.0 - 18.0)
    vis = max(1, floor(list_h / 18.0))

    if inp.mwheel != 0:
        if 0.0 <= inp.mx < sys.w and 0.0 <= inp.my < sys.h:
            scroll -= inp.mwheel * 2
            clamp_scroll(vis)
            need_redraw = 1

    if sys.focused == 1:
        if inp.mclick == 1 and inp.my >= 47.0 and inp.my < sys.h - 18.0 and 0.0 <= inp.mx < sys.w:
            idx = scroll + floor((inp.my - 47.0) / 18.0)
            if 0 <= idx < len(names):
                if types[idx] != "f" or inp.shift == 1:
                    sel_idx = idx
                    click_idx = -1
                    open_item(idx)
                else:
                    now = sys.time
                    if idx == click_idx and (now - click_t) * 1000.0 <= dbl_ms:
                        sel_idx = idx
                        click_idx = -1
                        click_t = -10.0
                        open_item(idx)
                    else:
                        sel_idx = idx
                        click_idx = idx
                        click_t = now
                        status_msg = ""
                        need_redraw = 1

        k = inp.key
        if k == "up":
            if sel_idx > 0:
                sel_idx -= 1
                ensure_sel_visible(vis)
                status_msg = ""
                need_redraw = 1
        elif k == "down":
            if sel_idx < len(names) - 1:
                sel_idx += 1
                ensure_sel_visible(vis)
                status_msg = ""
                need_redraw = 1
        elif k == "enter":
            open_item(sel_idx)
        elif k == "backspace":
            if cur_dir != "/":
                load_dir(parent_dir(cur_dir))
                status_msg = ""
        elif k == "c" or k == "C":
            copy_selected_path()

    if need_redraw == 1 or inp.mclick == 1:
        need_redraw = 0
        app.redraw()


def draw_row_icon(x: float, y: float, tp: str, nm: str, col_acc: int, col_txt: int, col_mut: int) -> None:
    if tp == "up":
        gfx.line(x + 5.0, y + 8.0, x + 5.0, y + 1.0, 1.5, col_acc)
        gfx.line(x + 2.0, y + 4.0, x + 5.0, y + 1.0, 1.5, col_acc)
        gfx.line(x + 5.0, y + 1.0, x + 8.0, y + 4.0, 1.5, col_acc)
    elif tp == "d":
        gfx.box(x + 1.0, y + 2.0, 8.0, 6.0, 1.2, col_acc)
        gfx.line(x + 1.0, y + 2.0, x + 4.0, y + 2.0, 1.5, col_acc)
        gfx.line(x + 1.0, y + 1.0, x + 4.0, y + 1.0, 1.2, col_acc)
    elif ends_with(nm, ".ps") == 1:
        gfx.line(x + 2.0, y + 2.0, x + 5.0, y + 5.0, 1.4, col_acc)
        gfx.line(x + 5.0, y + 5.0, x + 2.0, y + 8.0, 1.4, col_acc)
        gfx.line(x + 6.0, y + 8.0, x + 9.0, y + 8.0, 1.4, col_acc)
    else:
        gfx.box(x + 2.0, y + 1.0, 6.0, 8.0, 1.2, col_mut)
        gfx.line(x + 4.0, y + 4.0, x + 6.0, y + 4.0, 1.0, col_txt)


def draw() -> None:
    global pending_act, status_msg, need_redraw

    col_bg = ui.color("bg")
    col_surf = ui.color("surface")
    col_card = ui.color("card")
    col_txt = ui.color("text")
    col_mut = ui.color("muted")
    col_acc = ui.color("accent")
    col_acc_txt = ui.color("accent_text")
    col_brd = ui.color("border")

    w = max(200.0, sys.w)
    h = max(120.0, sys.h)

    gfx.clear(col_bg)

    # Top two-row toolbar
    gfx.rect(0.0, 0.0, w, 45.0, col_surf)
    gfx.line(0.0, 45.0, w, 45.0, 1.0, col_brd)

    # Row 1: Up, Path, Ref
    if ui.button(4.0, 3.0, 28.0, 17.0, "Up", 0) == 1:
        if cur_dir != "/":
            load_dir(parent_dir(cur_dir))
            status_msg = ""
    path_max = max(6, floor((w - 78.0) / 6.7))
    gfx.text(38.0, 7.0, 10.0, col_acc, trim_str(cur_dir, path_max), 1)
    if ui.button(w - 36.0, 3.0, 32.0, 17.0, "Ref", 0) == 1:
        load_dir(cur_dir)
        status_msg = "Refreshed"

    # Row 2: +Dir, Ren, Del, Cp, Run, Edit, Imp
    if ui.button(4.0, 24.0, 38.0, 17.0, "+Dir", 0) == 1:
        pending_act = 1
        need_redraw = 1
    if ui.button(46.0, 24.0, 32.0, 17.0, "Ren", 0) == 1:
        pending_act = 2
        need_redraw = 1
    if ui.button(82.0, 24.0, 32.0, 17.0, "Del", 0) == 1:
        pending_act = 3
        need_redraw = 1
    if ui.button(118.0, 24.0, 28.0, 17.0, "Cp", 0) == 1:
        copy_selected_path()
    if ui.button(150.0, 24.0, 32.0, 17.0, "Run", 1) == 1:
        open_item(sel_idx)
    if ui.button(186.0, 24.0, 36.0, 17.0, "Edit", 0) == 1:
        if 0 <= sel_idx < len(names) and types[sel_idx] == "f":
            sys.open_editor(join_path(cur_dir, names[sel_idx]))
            status_msg = "Edit " + names[sel_idx]
    if ui.button(226.0, 24.0, 32.0, 17.0, "Imp", 0) == 1:
        pending_act = 5
        need_redraw = 1
    if w >= 296.0:
        if ui.button(262.0, 24.0, 30.0, 17.0, "CpF", 0) == 1:
            pending_act = 4
            need_redraw = 1

    # Directory listing
    list_y = 47.0
    list_h = max(18.0, h - list_y - 18.0)
    vis = max(1, floor(list_h / 18.0))
    clamp_scroll(vis)

    total = len(names)
    has_sb = 1 if total > vis else 0
    row_w = w - (14.0 if has_sb == 1 else 8.0)
    name_max = max(6, floor((row_w - 76.0) / 6.7))

    row = 0
    while row < vis:
        idx = scroll + row
        if idx >= total:
            break
        ry = list_y + row * 18.0
        tp = types[idx]
        nm = names[idx]
        if idx == sel_idx:
            gfx.rect(4.0, ry, row_w, 16.0, col_card)
            gfx.box(4.0, ry, row_w, 16.0, 1.0, col_acc)
        draw_row_icon(8.0, ry + 3.0, tp, nm, col_acc, col_txt, col_mut)
        gfx.text(22.0, ry + 3.0, 10.0, col_txt, trim_str(nm, name_max), 1)
        if tp == "d":
            gfx.text(row_w - 28.0, ry + 3.0, 9.0, col_mut, "dir", 1)
        elif tp == "f":
            gfx.text(row_w - 44.0, ry + 3.0, 9.0, col_mut, f"{sizes[idx]} B", 1)
        row += 1

    # Scrollbar
    if has_sb == 1 and list_h > 16.0:
        sb_x = w - 7.0
        gfx.rect(sb_x, list_y, 4.0, list_h, col_surf)
        sb_th = max(12.0, list_h * (vis / total))
        max_s = max(1, total - vis)
        sb_ty = list_y + (list_h - sb_th) * (scroll / max_s)
        gfx.rect(sb_x, sb_ty, 4.0, sb_th, col_acc)

    # Bottom status bar
    gfx.rect(0.0, h - 17.0, w, 17.0, col_surf)
    gfx.line(0.0, h - 17.0, w, h - 17.0, 1.0, col_brd)
    st_max = max(8, floor((w - 12.0) / 6.0))
    if status_msg != "":
        gfx.text(6.0, h - 13.0, 9.0, col_acc, trim_str(status_msg, st_max), 1)
    else:
        gfx.text(6.0, h - 13.0, 9.0, col_mut, f"{total} items", 1)

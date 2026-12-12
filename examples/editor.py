"""PenOS v0.9.6 Text Editor built natively on PenPy (ui.*, gfx.*, inp.*, sys.*, vfs.*)."""
# @pkg name=Editor icon=edit bin=/bin/editor.ps
from penos import app, gfx, inp, sys, ui, vfs, abs, floor, min, max

app.window("Editor", 400, 250)

# Pre-allocated line buffer (zero per-frame heap growth)
lines: list[str] = []

file_path: str = ""
modified: int = 0
status_msg: str = ""
status_t: float = 0.0

cur_l: int = 0
cur_c: int = 0
sel_active: int = 0
sel_al: int = 0
sel_ac: int = 0
dragging_sel: int = 0

ord_sl: int = 0
ord_sc: int = 0
ord_el: int = 0
ord_ec: int = 0

scroll_x: int = 0
scroll_y: float = 0.0
scroll_target: float = 0.0
sb_drag: int = 0
sb_hover: int = 0
sb_off: float = 0.0
need_redraw: int = 1
pending_act: int = 0  # 3=insert_prompt

WORD_CHARS: str = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_"
last_click_t: float = -10.0
last_click_l: int = -1
last_click_c: int = -1
click_cnt: int = 0
dbl_s: float = 0.35
drag_al: int = 0
drag_as: int = 0
drag_ae: int = 0
wb_s: int = 0
wb_e: int = 0
m_row: int = 0
m_col: int = 0

MAX_HIST: int = 32
undo_txt: list[str] = []
undo_l: list[int] = []
undo_c: list[int] = []
redo_txt: list[str] = []
redo_l: list[int] = []
redo_c: list[int] = []
saved_txt: str = ""

prompt_mode: int = 0  # 0=off, 1=open, 2=save_as, 3=find
prompt_buf: str = ""
prompt_cur: int = 0
search_last: str = ""
open_confirm_t: float = 0.0

prev_w: float = 0.0
prev_h: float = 0.0
prev_foc: int = 1
prev_mx: float = -1.0
prev_my: float = -1.0


def set_status(msg: str, dur: float = 2.0) -> None:
    global status_msg, status_t, need_redraw
    status_msg = msg
    status_t = dur
    need_redraw = 1


def update_title() -> None:
    name = file_path if file_path != "" else "Untitled"
    if modified == 1:
        app.set_title("Editor: *" + name)
    else:
        app.set_title("Editor: " + name)


def norm_sel() -> None:
    global ord_sl, ord_sc, ord_el, ord_ec
    if sel_al < cur_l or (sel_al == cur_l and sel_ac <= cur_c):
        ord_sl = sel_al
        ord_sc = sel_ac
        ord_el = cur_l
        ord_ec = cur_c
    else:
        ord_sl = cur_l
        ord_sc = cur_c
        ord_el = sel_al
        ord_ec = sel_ac


def clamp_cursor() -> None:
    global cur_l, cur_c
    n = len(lines)
    if n <= 0:
        lines.append("")
        n = 1
    if cur_l < 0:
        cur_l = 0
    if cur_l >= n:
        cur_l = n - 1
    ln_len = len(lines[cur_l])
    if cur_c < 0:
        cur_c = 0
    if cur_c > ln_len:
        cur_c = ln_len


def clamp_float(val: float, lo: float, hi: float) -> float:
    if val < lo:
        return lo
    if val > hi:
        return hi
    return val


def ensure_visible() -> None:
    global scroll_target, scroll_x
    view_h = max(15.0, sys.h - 42.0)
    max_scr = max(0.0, len(lines) * 15.0 - view_h)
    cy_top = cur_l * 15.0
    cy_bot = cy_top + 15.0
    if cy_top < scroll_target:
        scroll_target = cy_top
    elif cy_bot > scroll_target + view_h:
        scroll_target = cy_bot - view_h
    scroll_target = clamp_float(scroll_target, 0.0, max_scr)

    max_cols = max(4, floor((sys.w - 44.0) / 8.0))
    if cur_c < scroll_x:
        scroll_x = cur_c
    elif cur_c > scroll_x + max_cols:
        scroll_x = cur_c - max_cols
    if sel_active == 1 and sel_al == cur_l:
        s_min = min(sel_ac, cur_c)
        if cur_c - s_min <= max_cols and s_min < scroll_x:
            scroll_x = s_min
    if scroll_x < 0:
        scroll_x = 0


def split_into_lines(raw: str) -> None:
    lines.clear()
    n = len(raw)
    if n == 0:
        lines.append("")
    else:
        pos = 0
        while pos <= n:
            idx = raw.find("\n", pos)
            if idx < 0:
                lines.append(raw[pos:n])
                pos = n + 1
            else:
                lines.append(raw[pos:idx])
                pos = idx + 1


def clear_history() -> None:
    undo_txt.clear()
    undo_l.clear()
    undo_c.clear()
    redo_txt.clear()
    redo_l.clear()
    redo_c.clear()


def push_hist(t_arr: list[str], l_arr: list[int], c_arr: list[int], snap: str, rl: int, rc: int) -> None:
    if len(t_arr) >= MAX_HIST:
        i = 0
        while i + 1 < MAX_HIST:
            t_arr[i] = t_arr[i + 1]
            l_arr[i] = l_arr[i + 1]
            c_arr[i] = c_arr[i + 1]
            i += 1
        t_arr[MAX_HIST - 1] = snap
        l_arr[MAX_HIST - 1] = rl
        c_arr[MAX_HIST - 1] = rc
    else:
        t_arr.append(snap)
        l_arr.append(rl)
        c_arr.append(rc)


def push_undo() -> None:
    redo_txt.clear()
    redo_l.clear()
    redo_c.clear()
    push_hist(undo_txt, undo_l, undo_c, join_lines(), cur_l, cur_c)


def restore_snapshot(snap: str, nl: int, nc: int) -> None:
    global cur_l, cur_c, sel_active, dragging_sel, modified, open_confirm_t, need_redraw
    split_into_lines(snap)
    cur_l = nl
    cur_c = nc
    sel_active = 0
    dragging_sel = 0
    open_confirm_t = 0.0
    clamp_cursor()
    modified = 0 if snap == saved_txt else 1
    ensure_visible()
    update_title()
    need_redraw = 1


def do_undo() -> None:
    if len(undo_txt) == 0:
        set_status("Nothing to undo")
        return
    push_hist(redo_txt, redo_l, redo_c, join_lines(), cur_l, cur_c)
    last_i = len(undo_txt) - 1
    snap = undo_txt[last_i]
    nl = undo_l[last_i]
    nc = undo_c[last_i]
    undo_txt.pop()
    undo_l.pop()
    undo_c.pop()
    restore_snapshot(snap, nl, nc)
    set_status("Undo")


def do_redo() -> None:
    if len(redo_txt) == 0:
        set_status("Nothing to redo")
        return
    push_hist(undo_txt, undo_l, undo_c, join_lines(), cur_l, cur_c)
    last_i = len(redo_txt) - 1
    snap = redo_txt[last_i]
    nl = redo_l[last_i]
    nc = redo_c[last_i]
    redo_txt.pop()
    redo_l.pop()
    redo_c.pop()
    restore_snapshot(snap, nl, nc)
    set_status("Redo")


def load_text(raw: str) -> None:
    global cur_l, cur_c, sel_active, dragging_sel, scroll_x, scroll_y, scroll_target, sb_drag, modified, saved_txt, open_confirm_t, click_cnt
    split_into_lines(raw)
    cur_l = 0
    cur_c = 0
    sel_active = 0
    dragging_sel = 0
    scroll_x = 0
    scroll_y = 0.0
    scroll_target = 0.0
    sb_drag = 0
    modified = 0
    saved_txt = raw
    open_confirm_t = 0.0
    click_cnt = 0
    clear_history()


def join_lines() -> str:
    out = ""
    n = len(lines)
    i = 0
    while i < n:
        if i > 0:
            out += "\n"
        out += lines[i]
        i += 1
    return out


def open_file(path: str) -> None:
    global file_path, need_redraw
    if path == "":
        return
    file_path = path
    if vfs.exists(path) == 1 and vfs.isdir(path) == 0:
        raw = vfs.read(path)
        if sys.err == 0:
            load_text(raw)
            set_status("Loaded")
        else:
            load_text("")
            set_status("Read err")
    else:
        load_text("")
        set_status("New file")
    update_title()
    need_redraw = 1


def save_file(path: str) -> None:
    global file_path, modified, saved_txt, open_confirm_t, need_redraw
    if path == "":
        return
    file_path = path
    full_txt = join_lines()
    vfs.write(file_path, full_txt, 0)
    if sys.err == 0:
        modified = 0
        saved_txt = full_txt
        open_confirm_t = 0.0
        update_title()
        set_status("Saved")
    else:
        set_status("Save err")
    need_redraw = 1


def get_sel_text() -> str:
    if sel_active == 0:
        return lines[cur_l]
    norm_sel()
    if ord_sl == ord_el:
        return lines[ord_sl][ord_sc:ord_ec]
    out = lines[ord_sl][ord_sc:]
    i = ord_sl + 1
    while i < ord_el:
        out += "\n" + lines[i]
        i += 1
    out += "\n" + lines[ord_el][:ord_ec]
    return out


def delete_sel_raw() -> None:
    global cur_l, cur_c, sel_active, modified
    if sel_active == 0:
        return
    norm_sel()
    if ord_sl == ord_el:
        ln = lines[ord_sl]
        lines[ord_sl] = ln[:ord_sc] + ln[ord_ec:]
    else:
        head = lines[ord_sl][:ord_sc]
        tail = lines[ord_el][ord_ec:]
        lines[ord_sl] = head + tail
        diff = ord_el - ord_sl
        n = len(lines)
        i = ord_sl + 1
        while i + diff < n:
            lines[i] = lines[i + diff]
            i += 1
        k = 0
        while k < diff:
            lines.pop()
            k += 1
    cur_l = ord_sl
    cur_c = ord_sc
    sel_active = 0
    modified = 1
    clamp_cursor()
    ensure_visible()
    update_title()


def insert_text(txt: str) -> None:
    global cur_l, cur_c, modified
    if txt == "":
        return
    push_undo()
    if sel_active == 1:
        delete_sel_raw()
    ln = lines[cur_l]
    before = ln[:cur_c]
    after = ln[cur_c:]
    n_txt = len(txt)
    if txt.find("\n", 0) < 0:
        lines[cur_l] = before + txt + after
        cur_c += n_txt
    else:
        extra = 0
        pos = 0
        while pos < n_txt:
            idx = txt.find("\n", pos)
            if idx < 0:
                pos = n_txt
            else:
                extra += 1
                pos = idx + 1
        old_n = len(lines)
        k = 0
        while k < extra:
            lines.append("")
            k += 1
        i = old_n - 1
        while i > cur_l:
            lines[i + extra] = lines[i]
            i -= 1
        pos = 0
        row = cur_l
        first = 1
        while pos <= n_txt:
            idx = txt.find("\n", pos)
            if idx < 0:
                seg = txt[pos:n_txt]
                lines[row] = seg + after
                cur_l = row
                cur_c = len(seg)
                pos = n_txt + 1
            else:
                seg = txt[pos:idx]
                if first == 1:
                    lines[row] = before + seg
                    first = 0
                else:
                    lines[row] = seg
                row += 1
                pos = idx + 1
    modified = 1
    ensure_visible()
    update_title()


def select_all() -> None:
    global sel_active, sel_al, sel_ac, cur_l, cur_c, need_redraw
    n = len(lines)
    if n <= 0:
        return
    sel_al = 0
    sel_ac = 0
    cur_l = n - 1
    cur_c = len(lines[cur_l])
    sel_active = 1 if (cur_l > 0 or cur_c > 0) else 0
    ensure_visible()
    need_redraw = 1


def do_copy() -> None:
    txt = get_sel_text()
    sys.clip_set(txt)
    set_status("Copied")


def remove_line_at(row: int) -> None:
    n = len(lines)
    i = row
    while i + 1 < n:
        lines[i] = lines[i + 1]
        i += 1
    lines.pop()


def do_cut() -> None:
    global modified, cur_c, cur_l
    push_undo()
    if sel_active == 1:
        sys.clip_set(get_sel_text())
        delete_sel_raw()
    else:
        sys.clip_set(lines[cur_l])
        if len(lines) > 1:
            remove_line_at(cur_l)
            if cur_l >= len(lines):
                cur_l = len(lines) - 1
            cur_c = 0
        else:
            lines[0] = ""
            cur_c = 0
        modified = 1
        ensure_visible()
        update_title()
    set_status("Cut")


def do_paste() -> None:
    txt = sys.clip_get()
    if txt != "":
        insert_text(txt)
        set_status("Pasted")


def start_prompt(mode: int) -> None:
    global prompt_mode, prompt_buf, prompt_cur, status_msg, status_t, need_redraw
    prompt_mode = mode
    if mode == 3:
        prompt_buf = ""
        prompt_cur = 0
        status_msg = ""
        status_t = 0.0
    else:
        prompt_buf = file_path if file_path != "" else "/home/user/"
        prompt_cur = len(prompt_buf)
    need_redraw = 1


def confirm_prompt() -> None:
    global prompt_mode, need_redraw
    m = prompt_mode
    p = prompt_buf
    prompt_mode = 0
    if p != "":
        if m == 1:
            open_file(p)
        elif m == 2:
            save_file(p)
    need_redraw = 1


def cancel_prompt() -> None:
    global prompt_mode, status_msg, status_t, need_redraw
    if prompt_mode == 3 and status_msg == "Not found":
        status_msg = ""
        status_t = 0.0
    prompt_mode = 0
    need_redraw = 1


def request_open() -> None:
    global open_confirm_t, status_msg, status_t, need_redraw
    if modified == 1 and open_confirm_t <= 0.0:
        open_confirm_t = 3.0
        set_status("Unsaved! Click Open again", 3.0)
        return
    open_confirm_t = 0.0
    status_msg = ""
    status_t = 0.0
    start_prompt(1)


def do_find(next_only: int) -> None:
    global search_last, cur_l, cur_c, sel_active, sel_al, sel_ac, status_msg, status_t, need_redraw
    q = prompt_buf
    if q == "" and next_only == 1 and search_last != "":
        q = search_last
    if q == "":
        sel_active = 0
        status_msg = ""
        status_t = 0.0
        need_redraw = 1
        return
    search_last = q
    if sel_active == 1:
        norm_sel()
        sl = ord_sl
        sc = ord_sc + 1 if next_only == 1 else ord_sc
    else:
        sl = cur_l
        sc = cur_c
    qlen = len(q)
    n = len(lines)
    found = 0
    fl = 0
    fc = 0
    li = sl
    while li < n:
        c0 = sc if li == sl else 0
        idx = lines[li].find(q, c0)
        if idx >= 0:
            found = 1
            fl = li
            fc = idx
            break
        li += 1
    if found == 0:
        li = 0
        while li <= sl:
            idx = lines[li].find(q, 0)
            if idx >= 0:
                if li < sl or idx < sc:
                    found = 1
                    fl = li
                    fc = idx
                    break
            li += 1
    if found == 1:
        sel_al = fl
        sel_ac = fc
        cur_l = fl
        cur_c = fc + qlen
        sel_active = 1
        status_msg = ""
        status_t = 0.0
        ensure_visible()
        need_redraw = 1
    else:
        sel_active = 0
        set_status("Not found")


def is_word_char(ch: str) -> int:
    if ch == "":
        return 0
    return 1 if WORD_CHARS.find(ch, 0) >= 0 else 0


def word_bounds_at(row: int, col: int) -> None:
    global wb_s, wb_e
    ln = lines[row]
    ln_len = len(ln)
    if ln_len <= 0:
        wb_s = 0
        wb_e = 0
        return
    idx = col
    if idx >= ln_len:
        idx = ln_len - 1
    if is_word_char(ln[idx]) == 0 and idx > 0 and is_word_char(ln[idx - 1]) == 1:
        idx -= 1
    if is_word_char(ln[idx]) == 1:
        s = idx
        while s > 0 and is_word_char(ln[s - 1]) == 1:
            s -= 1
        e = idx + 1
        while e < ln_len and is_word_char(ln[e]) == 1:
            e += 1
    else:
        s = idx
        e = idx + 1
    wb_s = s
    wb_e = e


def select_word_at(row: int, col: int) -> None:
    global cur_l, cur_c, sel_active, sel_al, sel_ac, drag_al, drag_as, drag_ae, need_redraw
    word_bounds_at(row, col)
    drag_al = row
    drag_as = wb_s
    drag_ae = wb_e
    sel_al = row
    sel_ac = wb_s
    cur_l = row
    cur_c = wb_e
    sel_active = 1 if wb_e > wb_s else 0
    ensure_visible()
    need_redraw = 1


def select_line_at(row: int) -> None:
    global cur_l, cur_c, sel_active, sel_al, sel_ac, drag_al, drag_as, drag_ae, need_redraw
    ln_len = len(lines[row])
    drag_al = row
    drag_as = 0
    drag_ae = ln_len
    sel_al = row
    sel_ac = 0
    cur_l = row
    cur_c = ln_len
    sel_active = 1 if ln_len > 0 else 0
    ensure_visible()
    need_redraw = 1


def word_left_col(ln: str, col: int) -> int:
    c = col
    while c > 0 and is_word_char(ln[c - 1]) == 0:
        c -= 1
    while c > 0 and is_word_char(ln[c - 1]) == 1:
        c -= 1
    return c


def word_right_col(ln: str, col: int) -> int:
    ln_len = len(ln)
    c = col
    while c < ln_len and is_word_char(ln[c]) == 0:
        c += 1
    while c < ln_len and is_word_char(ln[c]) == 1:
        c += 1
    return c


def move_word_left() -> None:
    global cur_l, cur_c
    if cur_c > 0:
        cur_c = word_left_col(lines[cur_l], cur_c)
    elif cur_l > 0:
        cur_l -= 1
        cur_c = len(lines[cur_l])


def move_word_right() -> None:
    global cur_l, cur_c
    ln = lines[cur_l]
    if cur_c < len(ln):
        cur_c = word_right_col(ln, cur_c)
    elif cur_l + 1 < len(lines):
        cur_l += 1
        cur_c = 0


def do_backspace(by_word: int) -> None:
    global cur_l, cur_c, modified, need_redraw
    if sel_active == 1:
        push_undo()
        delete_sel_raw()
    elif cur_c > 0:
        push_undo()
        ln = lines[cur_l]
        nc = word_left_col(ln, cur_c) if by_word == 1 else cur_c - 1
        lines[cur_l] = ln[:nc] + ln[cur_c:]
        cur_c = nc
        modified = 1
        ensure_visible()
        update_title()
    elif cur_l > 0:
        push_undo()
        prev_len = len(lines[cur_l - 1])
        lines[cur_l - 1] = lines[cur_l - 1] + lines[cur_l]
        remove_line_at(cur_l)
        cur_l -= 1
        cur_c = prev_len
        modified = 1
        ensure_visible()
        update_title()
    need_redraw = 1


def do_delete(by_word: int) -> None:
    global modified, need_redraw
    if sel_active == 1:
        push_undo()
        delete_sel_raw()
    elif cur_c < len(lines[cur_l]):
        push_undo()
        ln = lines[cur_l]
        nc = word_right_col(ln, cur_c) if by_word == 1 else cur_c + 1
        lines[cur_l] = ln[:cur_c] + ln[nc:]
        modified = 1
        ensure_visible()
        update_title()
    elif cur_l + 1 < len(lines):
        push_undo()
        lines[cur_l] = lines[cur_l] + lines[cur_l + 1]
        remove_line_at(cur_l + 1)
        modified = 1
        update_title()
    need_redraw = 1


def move_nav(k: str, by_word: int, with_shift: int) -> None:
    global cur_l, cur_c, sel_active, sel_al, sel_ac, need_redraw
    if with_shift == 1:
        if sel_active == 0:
            sel_al = cur_l
            sel_ac = cur_c
    else:
        sel_active = 0
    if k == "left":
        if by_word == 1:
            move_word_left()
        elif cur_c > 0:
            cur_c -= 1
        elif cur_l > 0:
            cur_l -= 1
            cur_c = len(lines[cur_l])
    elif k == "right":
        if by_word == 1:
            move_word_right()
        elif cur_c < len(lines[cur_l]):
            cur_c += 1
        elif cur_l + 1 < len(lines):
            cur_l += 1
            cur_c = 0
    elif k == "up":
        if cur_l > 0:
            cur_l -= 1
            cur_c = min(cur_c, len(lines[cur_l]))
    elif k == "down":
        if cur_l + 1 < len(lines):
            cur_l += 1
            cur_c = min(cur_c, len(lines[cur_l]))
    elif k == "home":
        cur_c = 0
    elif k == "end":
        cur_c = len(lines[cur_l])
    if with_shift == 1:
        sel_active = 1 if (cur_l != sel_al or cur_c != sel_ac) else 0
    ensure_visible()
    need_redraw = 1


def snap_mouse_pos() -> None:
    global m_row, m_col
    m_row = max(0, min(len(lines) - 1, floor((inp.my - 41.0 + scroll_y) / 15.0)))
    m_col = max(0, min(len(lines[m_row]), scroll_x + floor((inp.mx - 32.0 + 4.0) / 8.0)))


def do_save() -> None:
    if file_path == "":
        start_prompt(2)
    else:
        save_file(file_path)


def init() -> None:
    global dbl_s, need_redraw
    d_cfg = sys.cfg_get("dblclick_ms")
    if d_cfg != "":
        v = int(d_cfg)
        if 150 <= v <= 1000:
            dbl_s = v / 1000.0
    if sys.arg != "":
        open_file(sys.arg)
    else:
        load_text("")
        update_title()
    need_redraw = 1


def tick() -> None:
    global status_t, status_msg, open_confirm_t, need_redraw, pending_act
    global cur_l, cur_c, sel_active, sel_al, sel_ac, dragging_sel, drag_al, drag_as, drag_ae
    global scroll_x, scroll_y, scroll_target, sb_drag, sb_hover, sb_off, modified
    global last_click_t, last_click_l, last_click_c, click_cnt
    global prompt_mode, prompt_buf, prompt_cur
    global prev_w, prev_h, prev_foc, prev_mx, prev_my

    dt = sys.dt
    if dt < 0.0:
        dt = 0.0
    if dt > 0.1:
        dt = 0.1

    if pending_act == 3:
        pending_act = 0
        ins_s = sys.prompt("Insert text:")
        if ins_s != "":
            insert_text(ins_s)
            set_status("Inserted")
        return

    if status_t > 0.0:
        status_t -= dt
        if status_t <= 0.0:
            status_t = 0.0
            status_msg = ""
            need_redraw = 1

    if open_confirm_t > 0.0:
        open_confirm_t -= dt
        if open_confirm_t <= 0.0:
            open_confirm_t = 0.0
            need_redraw = 1

    view_h = max(15.0, sys.h - 42.0)
    total_h = max(1.0, len(lines) * 15.0)
    max_scr = max(0.0, total_h - view_h)
    sb_y = 44.0
    sb_h = max(16.0, sys.h - 48.0)
    has_sb = 1 if (max_scr > 0.0 and sys.h > 60.0) else 0
    sb_consumed = 0

    if has_sb == 1:
        th = max(14.0, (view_h / total_h) * sb_h)
        if th > sb_h:
            th = sb_h
        span = max(1.0, sb_h - th)
        scroll_y = clamp_float(scroll_y, 0.0, max_scr)
        ty = sb_y + (scroll_y / max_scr) * span

        new_hov = 1 if (inp.mx >= sys.w - 12.0 and inp.mx < sys.w and inp.my >= sb_y and inp.my < sb_y + sb_h) else 0
        if new_hov != sb_hover:
            sb_hover = new_hov
            need_redraw = 1

        if sb_drag == 1:
            sb_consumed = 1
            if inp.mdown == 0 or inp.mrelease == 1:
                sb_drag = 0
                need_redraw = 1
            else:
                frac = clamp_float((inp.my - sb_off - sb_y) / span, 0.0, 1.0)
                new_s = frac * max_scr
                if new_s != scroll_y or new_s != scroll_target:
                    scroll_y = new_s
                    scroll_target = new_s
                    need_redraw = 1
        elif inp.mclick == 1 and new_hov == 1:
            sb_consumed = 1
            dragging_sel = 0
            if inp.my >= ty and inp.my <= ty + th:
                sb_drag = 1
                sb_off = inp.my - ty
            else:
                step_px = max(15.0, view_h * 0.85)
                if inp.my < ty:
                    scroll_target = clamp_float(scroll_target - step_px, 0.0, max_scr)
                else:
                    scroll_target = clamp_float(scroll_target + step_px, 0.0, max_scr)
            need_redraw = 1
    else:
        sb_drag = 0
        if sb_hover == 1:
            sb_hover = 0
            need_redraw = 1
        scroll_y = 0.0
        scroll_target = 0.0

    # Mouse wheel scrolling
    if inp.mwheel != 0 and max_scr > 0.0:
        scroll_target = clamp_float(scroll_target - inp.mwheel * 36.0, 0.0, max_scr)
        need_redraw = 1

    # Smooth exponential scroll easing
    if sb_drag == 0:
        scroll_target = clamp_float(scroll_target, 0.0, max_scr)
        diff = scroll_target - scroll_y
        if abs(diff) > 0.0001:
            if abs(diff) < 0.25:
                scroll_y = scroll_target
            else:
                alpha = min(1.0, dt * 14.0)
                scroll_y += diff * alpha
            need_redraw = 1

    # Mouse click & drag in text area
    is_shift_click = 1 if (inp.mshift == 1 or (inp.mclick == 1 and inp.shift == 1)) else 0
    if sb_consumed == 0 and (inp.mclick == 1 or inp.mshift == 1) and inp.my >= 40.0 and inp.my < sys.h and inp.mx < sys.w - 12.0:
        if prompt_mode == 3:
            cancel_prompt()
        snap_mouse_pos()
        if is_shift_click == 1:
            if sel_active == 0:
                sel_al = cur_l
                sel_ac = cur_c
            cur_l = m_row
            cur_c = m_col
            sel_active = 1 if (cur_l != sel_al or cur_c != sel_ac) else 0
            dragging_sel = 1
            click_cnt = 0
            last_click_l = -1
            last_click_t = -10.0
            ensure_visible()
            need_redraw = 1
        else:
            now = sys.time
            if m_row == last_click_l and abs(m_col - last_click_c) <= 2 and (now - last_click_t) <= dbl_s:
                click_cnt += 1
                if click_cnt > 3:
                    click_cnt = 1
            else:
                click_cnt = 1
            last_click_t = now
            last_click_l = m_row
            last_click_c = m_col
            if click_cnt == 2:
                select_word_at(m_row, m_col)
                dragging_sel = 2
            elif click_cnt == 3:
                select_line_at(m_row)
                dragging_sel = 3
            else:
                cur_l = m_row
                cur_c = m_col
                sel_al = m_row
                sel_ac = m_col
                sel_active = 0
                dragging_sel = 1
                ensure_visible()
                need_redraw = 1
    elif sb_drag == 0 and dragging_sel != 0 and inp.mdown == 1:
        snap_mouse_pos()
        new_al = sel_al
        new_ac = sel_ac
        new_cl = cur_l
        new_cc = cur_c
        if dragging_sel == 1:
            new_cl = m_row
            new_cc = m_col
        elif dragging_sel == 2:
            word_bounds_at(m_row, m_col)
            if m_row > drag_al or (m_row == drag_al and wb_e >= drag_ae):
                new_al = drag_al
                new_ac = drag_as
                new_cl = m_row
                new_cc = wb_e
            else:
                new_al = drag_al
                new_ac = drag_ae
                new_cl = m_row
                new_cc = wb_s
        elif dragging_sel == 3:
            if m_row >= drag_al:
                new_al = drag_al
                new_ac = 0
                new_cl = m_row
                new_cc = len(lines[m_row])
            else:
                new_al = drag_al
                new_ac = len(lines[drag_al])
                new_cl = m_row
                new_cc = 0
        if new_al != sel_al or new_ac != sel_ac or new_cl != cur_l or new_cc != cur_c:
            sel_al = new_al
            sel_ac = new_ac
            cur_l = new_cl
            cur_c = new_cc
            sel_active = 1 if (cur_l != sel_al or cur_c != sel_ac) else 0
            ensure_visible()
            need_redraw = 1
    if inp.mrelease == 1:
        dragging_sel = 0

    # Keyboard handling (focused only)
    k = inp.key
    if sys.focused == 1 and k != "":
        if prompt_mode != 0:
            p_chg = 0
            if prompt_mode == 3 and inp.ctrl == 1 and (k == "f" or k == "F"):
                cancel_prompt()
            elif inp.ctrl == 1 and (k == "v" or k == "V"):
                clip_s = sys.clip_get()
                if clip_s != "":
                    prompt_buf = prompt_buf[:prompt_cur] + clip_s + prompt_buf[prompt_cur:]
                    prompt_cur += len(clip_s)
                    p_chg = 1
            elif k == "left":
                if prompt_cur > 0:
                    prompt_cur -= 1
                    need_redraw = 1
            elif k == "right":
                if prompt_cur < len(prompt_buf):
                    prompt_cur += 1
                    need_redraw = 1
            elif k == "home":
                prompt_cur = 0
                need_redraw = 1
            elif k == "end":
                prompt_cur = len(prompt_buf)
                need_redraw = 1
            elif k == "escape":
                cancel_prompt()
            elif k == "backspace":
                if prompt_cur > 0:
                    prompt_buf = prompt_buf[: prompt_cur - 1] + prompt_buf[prompt_cur:]
                    prompt_cur -= 1
                    p_chg = 1
            elif k == "delete":
                if prompt_cur < len(prompt_buf):
                    prompt_buf = prompt_buf[:prompt_cur] + prompt_buf[prompt_cur + 1 :]
                    p_chg = 1
            elif k == "enter":
                if prompt_mode == 3:
                    do_find(1)
                else:
                    confirm_prompt()
            elif len(k) == 1 and inp.ctrl == 0:
                prompt_buf = prompt_buf[:prompt_cur] + k + prompt_buf[prompt_cur:]
                prompt_cur += 1
                p_chg = 1
            if p_chg == 1:
                if prompt_mode == 3:
                    do_find(0)
                need_redraw = 1
        elif inp.ctrl == 1:
            if k == "a" or k == "A":
                select_all()
            elif k == "c" or k == "C":
                do_copy()
            elif k == "x" or k == "X":
                do_cut()
            elif k == "v" or k == "V":
                do_paste()
                need_redraw = 1
            elif k == "s" or k == "S":
                do_save()
            elif k == "o" or k == "O":
                request_open()
            elif k == "z" or k == "Z":
                do_undo()
            elif k == "y" or k == "Y":
                do_redo()
            elif k == "f" or k == "F":
                start_prompt(3)
            elif k == "left" or k == "right":
                move_nav(k, 1, inp.shift)
            elif k == "backspace":
                do_backspace(1)
            elif k == "delete":
                do_delete(1)
        elif k == "left" or k == "right" or k == "up" or k == "down" or k == "home" or k == "end":
            move_nav(k, 0, inp.shift)
        elif k == "escape":
            if sel_active == 1:
                sel_active = 0
                need_redraw = 1
        elif k == "backspace":
            do_backspace(0)
        elif k == "delete":
            do_delete(0)
        elif k == "enter":
            insert_text("\n")
            need_redraw = 1
        elif len(k) == 1:
            insert_text(k)
            need_redraw = 1

    if (
        need_redraw == 1
        or sb_drag == 1
        or inp.mclick == 1
        or inp.mshift == 1
        or inp.mrelease == 1
        or inp.mx != prev_mx
        or inp.my != prev_my
        or sys.w != prev_w
        or sys.h != prev_h
        or sys.focused != prev_foc
    ):
        prev_mx = inp.mx
        prev_my = inp.my
        prev_w = sys.w
        prev_h = sys.h
        prev_foc = sys.focused
        need_redraw = 0
        app.redraw()


def draw() -> None:
    global pending_act, need_redraw
    w = sys.w
    h = sys.h
    c_bg = ui.color("bg")
    c_surf = ui.color("surface")
    c_card = ui.color("card")
    c_txt = ui.color("text")
    c_mut = ui.color("muted")
    c_acc = ui.color("accent")
    c_acct = ui.color("accent_text")
    c_brd = ui.color("border")

    gfx.clear(c_bg)

    # 1. Text area & gutter (drawn before top bars so scrolled rows clip cleanly at y=40)
    gfx.rect(0, 40, 28, h - 40, c_card)
    gfx.line(28, 40, 28, h, 1, c_brd)

    if sel_active == 1:
        norm_sel()

    n_lines = len(lines)
    view_h = max(15.0, h - 42.0)
    max_scr = max(0.0, n_lines * 15.0 - view_h)
    first_l = max(0, floor(scroll_y / 15.0))
    max_cols = max(4, floor((w - 44.0) / 8.0))
    li = first_l
    while li < n_lines:
        ry = 41.0 + li * 15.0 - scroll_y
        if ry >= h:
            break

        # Active line highlight
        if li == cur_l:
            gfx.rect(29, ry, w - 29, 15, c_surf)

        # Line number
        gfx.text(4, ry + 2, 10, c_mut, f"{li + 1}", 1)

        ln = lines[li]
        ln_len = len(ln)
        disp_end = min(ln_len, scroll_x + max_cols)
        disp = ln[scroll_x:disp_end] if scroll_x < ln_len else ""

        # Selection highlight on this line
        if sel_active == 1 and li >= ord_sl and li <= ord_el:
            sc = ord_sc if li == ord_sl else 0
            ec = ord_ec if li == ord_el else ln_len
            v_sc = max(sc, scroll_x)
            v_ec = min(ec, scroll_x + max_cols)
            if v_ec > v_sc:
                sx = 32.0 + (v_sc - scroll_x) * 8.0
                sw = (v_ec - v_sc) * 8.0
                gfx.rect(sx, ry, sw, 14, c_acc)
                gfx.text(32, ry + 2, 12, c_txt, disp, 1)
                gfx.text(sx, ry + 2, 12, c_acct, ln[v_sc:v_ec], 1)
            else:
                if li < ord_el and sc >= scroll_x and sc < scroll_x + max_cols:
                    gfx.rect(32.0 + (sc - scroll_x) * 8.0, ry, 6, 14, c_acc)
                gfx.text(32, ry + 2, 12, c_txt, disp, 1)
        else:
            gfx.text(32, ry + 2, 12, c_txt, disp, 1)

        # Cursor (static, non-blinking when focused)
        if li == cur_l and cur_c >= scroll_x and cur_c <= scroll_x + max_cols:
            cx = 32.0 + (cur_c - scroll_x) * 8.0
            if sys.focused == 1 and prompt_mode == 0:
                gfx.rect(cx, ry + 1, 2, 12, c_acc)
            else:
                gfx.box(cx, ry + 1, 2, 12, 1, c_mut)

        li += 1

    # 2. Vertical scrollbar (unified pill style)
    if max_scr > 0.0 and h > 60:
        sb_y = 44.0
        sb_h = h - 48.0
        sb_cx = w - 5.0
        th = max(14.0, (view_h / max(1.0, n_lines * 15.0)) * sb_h)
        if th > sb_h:
            th = sb_h
        ty = sb_y + (scroll_y / max_scr) * max(0.0, sb_h - th)
        thumb_col = c_acc if sb_drag == 1 else (c_txt if sb_hover == 1 else c_mut)
        gfx.line(sb_cx, sb_y + 2.0, sb_cx, sb_y + sb_h - 2.0, 4.0, c_surf)
        gfx.line(sb_cx, ty + 2.0, sb_cx, ty + th - 2.0, 4.0, thumb_col)

    # 3. Top toolbar (7 adaptive buttons with fractional slots, zero resize jitter)
    gfx.rect(0, 0, w, 24, c_surf)
    gfx.line(0, 24, w, 24, 1, c_brd)
    pad = 6.0
    gap = 3.0
    slot = (w - 2.0 * pad + gap) / 7.0
    bw = min(56.0, max(16.0, slot - gap))
    step_x = bw + gap
    if ui.button(pad + 0.0 * step_x, 3, bw, 18, "Save", 1) == 1:
        do_save()
    olbl = "Open?" if open_confirm_t > 0.0 else "Open"
    oprim = 1 if open_confirm_t > 0.0 else 0
    if ui.button(pad + 1.0 * step_x, 3, bw, 18, olbl, oprim) == 1:
        request_open()
    if ui.button(pad + 2.0 * step_x, 3, bw, 18, "All", 0) == 1:
        select_all()
    if ui.button(pad + 3.0 * step_x, 3, bw, 18, "Copy", 0) == 1:
        do_copy()
    if ui.button(pad + 4.0 * step_x, 3, bw, 18, "Cut", 0) == 1:
        do_cut()
        need_redraw = 1
    if ui.button(pad + 5.0 * step_x, 3, bw, 18, "Paste", 0) == 1:
        do_paste()
        need_redraw = 1
    if ui.button(pad + 6.0 * step_x, 3, bw, 18, "Ins", 0) == 1:
        pending_act = 3

    # 4. Path & status bar (or inline Open/Save input bar)
    gfx.rect(0, 25, w, 14, c_card)
    gfx.line(0, 39, w, 39, 1, c_brd)
    if prompt_mode != 0:
        plbl = "Open:" if prompt_mode == 1 else ("Save:" if prompt_mode == 2 else "Find:")
        gfx.text(6, 28, 9, c_acc, plbl, 1)
        box_x = 40.0
        has_st = 1 if (prompt_mode == 3 and status_msg != "") else 0
        box_w = max(40.0, w - (150.0 if has_st == 1 else 94.0))
        gfx.rect(box_x, 26, box_w, 12, c_bg)
        gfx.box(box_x, 26, box_w, 12, 1, c_acc)
        max_ch = max(4, floor((box_w - 6.0) / 6.0))
        plen = len(prompt_buf)
        start_c = 0
        if plen > max_ch:
            start_c = plen - max_ch
            if prompt_cur < start_c:
                start_c = prompt_cur
        pdisp = prompt_buf[start_c : min(plen, start_c + max_ch)]
        gfx.text(box_x + 3.0, 28, 9, c_txt, pdisp, 1)
        pcx = box_x + 3.0 + (prompt_cur - start_c) * 6.0
        if sys.focused == 1:
            gfx.rect(pcx, 27, 2, 10, c_acc)
        if has_st == 1:
            gfx.text(box_x + box_w + 4.0, 28, 9, c_acc, status_msg, 1)
        ok_lbl = "Next" if prompt_mode == 3 else "OK"
        if ui.button(w - 50.0, 26, 26.0, 12, ok_lbl, 1) == 1:
            if prompt_mode == 3:
                do_find(1)
            else:
                confirm_prompt()
        if ui.button(w - 22.0, 26, 18.0, 12, "X", 0) == 1:
            cancel_prompt()
    else:
        path_lbl = file_path if file_path != "" else "Untitled"
        if modified == 1:
            path_lbl = "*" + path_lbl
        st_w = len(status_msg) * 6.0 + 12.0 if status_msg != "" else 74.0
        max_pch = max(6, floor((w - st_w - 14.0) / 6.5))
        if len(path_lbl) > max_pch:
            path_lbl = ".." + path_lbl[len(path_lbl) - max_pch + 2 :]
        gfx.text(6, 28, 9, c_txt, path_lbl, 1)
        if status_msg != "":
            sx_st = max(44.0, w - len(status_msg) * 6.0 - 6.0)
            gfx.text(sx_st, 28, 9, c_acc, status_msg, 1)
        else:
            gfx.text(w - 70, 28, 9, c_mut, f"Ln {cur_l + 1}:{cur_c + 1}", 1)

"""PenOS v0.9.7 Vector Editor built natively on PenPy (gfx.tri, ui.*, vfs.*)."""
# @pkg name=Vector icon=vector bin=/bin/vector.ps assoc=.vec
from penos import app, clip, gfx, inp, sys, ui, vfs, abs, cos, floor, max, min, round, sin, sqrt

app.window("Vector", 540, 300)

# Tool IDs
TL_SEL: int = 0
TL_RECT: int = 1
TL_ELLIPSE: int = 2
TL_LINE: int = 3
TL_POLY: int = 4
TL_PEN: int = 5
TL_FREE: int = 6
TL_TEXT: int = 7
TL_DROP: int = 8
TL_HAND: int = 9
TOOL_CNT: int = 10

# Shape Types
T_RECT: int = 1
T_ELLIPSE: int = 2
T_LINE: int = 3
T_POLY: int = 4
T_CURVE: int = 5
T_FREE: int = 6
T_TEXT: int = 7

# Capacities
MAX_OBJ: int = 48
MAX_PTS: int = 512
MAX_HIST: int = 28
GRID_STEP: float = 10.0

# Structure-of-Arrays (SoA) object store (zero per-frame heap allocation)
obj_type: list[int] = [0] * 48
obj_x: list[float] = [0.0] * 48
obj_y: list[float] = [0.0] * 48
obj_w: list[float] = [0.0] * 48
obj_h: list[float] = [0.0] * 48
obj_fill: list[int] = [0] * 48
obj_stroke: list[int] = [0] * 48
obj_sw: list[float] = [0.0] * 48
obj_r: list[float] = [0.0] * 48
obj_p1: list[int] = [0] * 48
obj_p2: list[int] = [0] * 48
obj_vis: list[int] = [0] * 48
obj_lock: list[int] = [0] * 48
obj_sel: list[int] = [0] * 48
obj_txt: list[str] = [""] * 48
obj_cnt: int = 0

# Shared point pool for Curve (T_CURVE) and Freehand (T_FREE)
pt_x: list[float] = [0.0] * 512
pt_y: list[float] = [0.0] * 512
tmp_px: list[float] = [0.0] * 512
tmp_py: list[float] = [0.0] * 512
pt_cnt: int = 0

# Pre-allocated buffers for active Pen / Freehand / Poly drawing
pen_x: list[float] = [0.0] * 64
pen_y: list[float] = [0.0] * 64
pen_cnt: int = 0
pen_drag_ctrl: int = 0
pen_last_click_t: float = -10.0
pen_last_mx: float = -999.0
pen_last_my: float = -999.0

free_x: list[float] = [0.0] * 256
free_y: list[float] = [0.0] * 256
free_cnt: int = 0

poly_vx: list[float] = [0.0] * 24
poly_vy: list[float] = [0.0] * 24

# Undo/Redo snapshot ring
hist_buf: list[str] = [""] * 28
hist_pos: int = 0
hist_len: int = 0

# Swatch palette (12 colors)
PAL: list[int] = [
    0x111827,
    0xFFFFFF,
    0xEF4444,
    0xF97316,
    0xEAB308,
    0x22C55E,
    0x06B6D4,
    0x3B82F6,
    0x6366F1,
    0xA855F7,
    0xEC4899,
    0x94A3B8,
]

# Document & Artboard state
doc_path: str = ""
modified: int = 0
art_w: float = 320.0
art_h: float = 200.0
art_bg: int = 0xFFFFFF

# Active tool & style defaults
cur_tool: int = 0
tool_ind_y: float = 26.0
active_fill: int = 0x3B82F6
active_stroke: int = 0x111827
fill_on: int = 1
stroke_on: int = 1
active_sw: float = 2.0
def_r: float = 6.0
def_sides: int = 5
def_star: int = 1
def_rot: float = 0.0
def_arrow: int = 1
def_font_sz: float = 14.0
swatch_target: int = 0  # 0=fill, 1=stroke

# Camera & view
cam_zoom: float = 1.0
cam_zoom_tgt: float = 1.0
pan_x: float = 0.0
pan_y: float = 0.0
grid_on: int = 1
snap_on: int = 0

# Inspector & UI animation state
insp_open: int = 1
insp_tab: int = 0  # 0=Props, 1=Layers
tab_ind_x: float = 0.0
layer_scroll: float = 0.0

# Inline prompt state: 0=off, 1=open, 2=save_as, 3=new_text, 4=edit_text
prompt_mode: int = 0
prompt_buf: str = ""
prompt_cur: int = 0
prompt_ax: float = 40.0
prompt_ay: float = 40.0
prompt_idx: int = -1

# Confirmation & status
new_confirm_t: float = 0.0
status_msg: str = "Ready"
status_t: float = 0.0
need_redraw: int = 1
dbl_s: float = 0.35

# Pointer drag mode: 0=none, 1=pan, 2=move_sel, 3=resize, 4=marquee, 5=create, 6=freehand, 7=curve_node
drag_mode: int = 0
drag_handle: int = -1
drag_node_idx: int = -1
drag_sx: float = 0.0
drag_sy: float = 0.0
drag_cx: float = 0.0
drag_cy: float = 0.0
drag_moved: int = 0

# Saved bbox & per-object start values for move/resize
sel_bx: float = 0.0
sel_by: float = 0.0
sel_bw: float = 1.0
sel_bh: float = 1.0
drag_bx0: float = 0.0
drag_by0: float = 0.0
drag_bw0: float = 1.0
drag_bh0: float = 1.0
orig_x: list[float] = [0.0] * 48
orig_y: list[float] = [0.0] * 48
orig_w: list[float] = [0.0] * 48
orig_h: list[float] = [0.0] * 48
orig_px: list[float] = [0.0] * 512
orig_py: list[float] = [0.0] * 512
guide_cx: int = 0
guide_cy: int = 0

# Frame change detectors
prev_w: float = 0.0
prev_h: float = 0.0
prev_foc: int = 1
prev_mx: float = -1.0
prev_my: float = -1.0
cur_doc_x: float = 0.0
cur_doc_y: float = 0.0
clip_internal: str = ""


def clamp_f(v: float, lo: float, hi: float) -> float:
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v


def clamp_i(v: int, lo: int, hi: int) -> int:
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v


def set_status(msg: str, dur: float = 2.0) -> None:
    global status_msg, status_t, need_redraw
    status_msg = msg
    status_t = dur
    need_redraw = 1


def base_name(p: str) -> str:
    if p == "":
        return "Untitled"
    i = len(p) - 1
    while i >= 0 and p[i] != "/":
        i -= 1
    return p[i + 1 :]


def update_title() -> None:
    nm = base_name(doc_path)
    if modified == 1:
        app.set_title("Vector - *" + nm)
    else:
        app.set_title("Vector - " + nm)


def sanitize_txt(s: str) -> str:
    out = ""
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "|":
            out = out + "/"
        elif ch == "\n":
            out = out + " "
        else:
            out = out + ch
        i += 1
    return out


def trim_str(s: str, max_c: int) -> str:
    if max_c <= 0:
        return ""
    if len(s) <= max_c:
        return s
    if max_c <= 3:
        return s[:max_c]
    return s[: max_c - 3] + "..."


def fmt_num(v: float) -> str:
    r = round(v)
    if abs(v - r) < 0.02:
        return f"{r}"
    return f"{v:.1f}"


def parse_num(s: str) -> float:
    n = len(s)
    if n == 0:
        return 0.0
    i = 0
    neg = 0
    if s[0] == "-":
        neg = 1
        i = 1
    elif s[0] == "+":
        i = 1
    val = 0.0
    frac = 0.0
    div = 1.0
    in_dec = 0
    while i < n:
        ch = s[i]
        if ch == ".":
            in_dec = 1
        else:
            d = "0123456789".find(ch)
            if d >= 0:
                if in_dec == 0:
                    val = val * 10.0 + d
                else:
                    div *= 10.0
                    frac += d / div
        i += 1
    res = val + frac
    return -res if neg == 1 else res


def parse_int_val(s: str) -> int:
    return round(parse_num(s))


def get_field(line: str, idx: int) -> str:
    cur = 0
    start = 0
    n = len(line)
    i = 0
    while i <= n:
        if i == n or line[i] == "|":
            if cur == idx:
                return line[start:i]
            cur += 1
            start = i + 1
        i += 1
    return ""


# Layout geometry helpers
def get_rail_w() -> float:
    return 28.0


def get_top_h() -> float:
    return 24.0


def get_bot_h() -> float:
    return 18.0


def get_insp_w() -> float:
    if insp_open == 0 or sys.w < 300.0:
        return 0.0
    if sys.w < 430.0:
        return 122.0
    return 136.0


def get_cv_x() -> float:
    return 28.0


def get_cv_y() -> float:
    return 24.0


def get_cv_w() -> float:
    return max(40.0, sys.w - 28.0 - get_insp_w())


def get_cv_h() -> float:
    return max(40.0, sys.h - 24.0 - 18.0)


def doc_to_scr_x(dx: float) -> float:
    cx = get_cv_x() + get_cv_w() * 0.5 + pan_x
    return cx + (dx - art_w * 0.5) * cam_zoom


def doc_to_scr_y(dy: float) -> float:
    cy = get_cv_y() + get_cv_h() * 0.5 + pan_y
    return cy + (dy - art_h * 0.5) * cam_zoom


def scr_to_doc_x(sx: float) -> float:
    cx = get_cv_x() + get_cv_w() * 0.5 + pan_x
    return (sx - cx) / cam_zoom + art_w * 0.5


def scr_to_doc_y(sy: float) -> float:
    cy = get_cv_y() + get_cv_h() * 0.5 + pan_y
    return (sy - cy) / cam_zoom + art_h * 0.5


def snap_val(v: float) -> float:
    if snap_on == 1:
        return round(v / GRID_STEP) * GRID_STEP
    return v


def fit_camera() -> None:
    global cam_zoom, cam_zoom_tgt, pan_x, pan_y, need_redraw
    cw = get_cv_w()
    ch = get_cv_h()
    zx = (cw - 24.0) / max(40.0, art_w)
    zy = (ch - 24.0) / max(40.0, art_h)
    z = clamp_f(min(zx, zy), 0.25, 4.0)
    cam_zoom_tgt = z
    cam_zoom = z
    pan_x = 0.0
    pan_y = 0.0
    need_redraw = 1


def compact_points() -> None:
    global pt_cnt
    new_cnt = 0
    i = 0
    while i < obj_cnt:
        tp = obj_type[i]
        if tp == T_CURVE or tp == T_FREE:
            st = obj_p1[i]
            cnt = obj_p2[i]
            if new_cnt + cnt <= MAX_PTS:
                j = 0
                while j < cnt:
                    tmp_px[new_cnt + j] = pt_x[st + j]
                    tmp_py[new_cnt + j] = pt_y[st + j]
                    j += 1
                obj_p1[i] = new_cnt
                new_cnt += cnt
            else:
                obj_p1[i] = 0
                obj_p2[i] = 0
        i += 1
    k = 0
    while k < new_cnt:
        pt_x[k] = tmp_px[k]
        pt_y[k] = tmp_py[k]
        k += 1
    pt_cnt = new_cnt


def recompute_curve_bbox(i: int) -> None:
    st = obj_p1[i]
    cnt = obj_p2[i]
    if cnt <= 0:
        obj_w[i] = 1.0
        obj_h[i] = 1.0
        return
    x0 = pt_x[st]
    x1 = x0
    y0 = pt_y[st]
    y1 = y0
    j = 1
    while j < cnt:
        px = pt_x[st + j]
        py = pt_y[st + j]
        if px < x0:
            x0 = px
        if px > x1:
            x1 = px
        if py < y0:
            y0 = py
        if py > y1:
            y1 = py
        j += 1
    obj_x[i] = x0
    obj_y[i] = y0
    obj_w[i] = max(2.0, x1 - x0)
    obj_h[i] = max(2.0, y1 - y0)


def update_text_bbox(i: int) -> None:
    sz = clamp_f(obj_r[i], 8.0, 36.0)
    obj_r[i] = sz
    txt_s: str = obj_txt[i]
    n = max(1, len(txt_s))
    obj_w[i] = max(20.0, n * sz * 0.62)
    obj_h[i] = max(12.0, sz * 1.2)


def serialize_slice(only_selected: int) -> str:
    hdr = f"VEC1|{fmt_num(art_w)}|{fmt_num(art_h)}|{art_bg}"
    if only_selected == 1:
        hdr = "VEC1_CLIP"
    out = hdr
    i = 0
    while i < obj_cnt:
        if only_selected == 0 or obj_sel[i] == 1:
            tp = obj_type[i]
            payload = ""
            if tp == T_TEXT:
                payload = sanitize_txt(obj_txt[i])
            elif tp == T_CURVE or tp == T_FREE:
                st = obj_p1[i]
                cnt = obj_p2[i]
                j = 0
                while j < cnt:
                    seg = fmt_num(pt_x[st + j]) + "," + fmt_num(pt_y[st + j])
                    if j == 0:
                        payload = seg
                    else:
                        payload = payload + ";" + seg
                    j += 1
            line = (
                f"\nO|{tp}|{fmt_num(obj_x[i])}|{fmt_num(obj_y[i])}"
                f"|{fmt_num(obj_w[i])}|{fmt_num(obj_h[i])}"
                f"|{obj_fill[i]}|{obj_stroke[i]}|{fmt_num(obj_sw[i])}"
                f"|{fmt_num(obj_r[i])}|{obj_p1[i]}|{obj_p2[i]}"
                f"|{obj_vis[i]}|{obj_lock[i]}|{payload}"
            )
            out = out + line
        i += 1
    return out


def deserialize_doc(raw: str) -> int:
    global obj_cnt, pt_cnt, art_w, art_h, art_bg
    if len(raw) < 5 or raw[:5] != "VEC1|":
        return 0
    n = len(raw)
    pos = 0
    line_idx = 0
    new_cnt = 0
    new_pt_cnt = 0
    new_aw = art_w
    new_ah = art_h
    new_bg = art_bg

    # Parse header first
    eol0 = raw.find("\n")
    if eol0 < 0:
        eol0 = n
    h_line = raw[:eol0]
    w_s = get_field(h_line, 1)
    h_s = get_field(h_line, 2)
    bg_s = get_field(h_line, 3)
    if w_s == "" or h_s == "":
        return 0
    new_aw = clamp_f(parse_num(w_s), 60.0, 1024.0)
    new_ah = clamp_f(parse_num(h_s), 60.0, 1024.0)
    if bg_s != "":
        new_bg = clamp_i(parse_int_val(bg_s), 0, 0xFFFFFF)

    pos = eol0 + 1
    while pos <= n:
        nl = raw.find("\n", pos)
        if nl < 0:
            nl = n
        if nl > pos:
            ln = raw[pos:nl]
            tag = get_field(ln, 0)
            if tag == "O" and new_cnt < MAX_OBJ:
                tp = parse_int_val(get_field(ln, 1))
                if 1 <= tp <= 7:
                    ox = parse_num(get_field(ln, 2))
                    oy = parse_num(get_field(ln, 3))
                    ow = parse_num(get_field(ln, 4))
                    oh = parse_num(get_field(ln, 5))
                    ofl = parse_int_val(get_field(ln, 6))
                    ost = parse_int_val(get_field(ln, 7))
                    osw = clamp_f(parse_num(get_field(ln, 8)), 1.0, 12.0)
                    orv = parse_num(get_field(ln, 9))
                    op1 = parse_int_val(get_field(ln, 10))
                    op2 = parse_int_val(get_field(ln, 11))
                    ovis = 1 if parse_int_val(get_field(ln, 12)) != 0 else 0
                    olock = 1 if parse_int_val(get_field(ln, 13)) != 0 else 0
                    pay = get_field(ln, 14)

                    obj_type[new_cnt] = tp
                    obj_x[new_cnt] = ox
                    obj_y[new_cnt] = oy
                    obj_w[new_cnt] = ow if tp == T_LINE else max(1.0, ow)
                    obj_h[new_cnt] = oh if tp == T_LINE else max(1.0, oh)
                    obj_fill[new_cnt] = ofl if ofl < 0 else clamp_i(ofl, 0, 0xFFFFFF)
                    obj_stroke[new_cnt] = ost if ost < 0 else clamp_i(ost, 0, 0xFFFFFF)
                    obj_sw[new_cnt] = osw
                    obj_r[new_cnt] = orv
                    obj_p1[new_cnt] = op1
                    obj_p2[new_cnt] = op2
                    obj_vis[new_cnt] = ovis
                    obj_lock[new_cnt] = olock
                    obj_sel[new_cnt] = 0
                    obj_txt[new_cnt] = ""

                    if tp == T_POLY:
                        obj_p1[new_cnt] = clamp_i(op1, 3, 12)
                        obj_p2[new_cnt] = 1 if op2 != 0 else 0
                    elif tp == T_LINE:
                        obj_p1[new_cnt] = 1 if op1 != 0 else 0
                    elif tp == T_TEXT:
                        obj_txt[new_cnt] = pay
                        update_text_bbox(new_cnt)
                    elif tp == T_CURVE or tp == T_FREE:
                        st_pt = new_pt_cnt
                        cnt_pt = 0
                        pn = len(pay)
                        pi = 0
                        while pi <= pn and new_pt_cnt < MAX_PTS:
                            sc = pay.find(";", pi)
                            if sc < 0:
                                sc = pn
                            if sc > pi:
                                pair = pay[pi:sc]
                                cm = pair.find(",")
                                if cm > 0:
                                    pxv = parse_num(pair[:cm])
                                    pyv = parse_num(pair[cm + 1 :])
                                    pt_x[new_pt_cnt] = pxv
                                    pt_y[new_pt_cnt] = pyv
                                    new_pt_cnt += 1
                                    cnt_pt += 1
                            pi = sc + 1
                        obj_p1[new_cnt] = st_pt
                        obj_p2[new_cnt] = cnt_pt
                        recompute_curve_bbox(new_cnt)
                    new_cnt += 1
            line_idx += 1
        pos = nl + 1

    art_w = new_aw
    art_h = new_ah
    art_bg = new_bg
    obj_cnt = new_cnt
    pt_cnt = new_pt_cnt
    return 1


def reset_history() -> None:
    global hist_pos, hist_len
    hist_buf[0] = serialize_slice(0)
    hist_pos = 0
    hist_len = 1


def push_history() -> None:
    global hist_pos, hist_len, modified
    snap = serialize_slice(0)
    if hist_pos < hist_len and hist_buf[hist_pos] == snap:
        return
    if hist_pos + 1 < MAX_HIST:
        hist_pos += 1
        hist_buf[hist_pos] = snap
        hist_len = hist_pos + 1
    else:
        i = 0
        while i < MAX_HIST - 1:
            hist_buf[i] = hist_buf[i + 1]
            i += 1
        hist_buf[MAX_HIST - 1] = snap
        hist_pos = MAX_HIST - 1
        hist_len = MAX_HIST
    modified = 1
    update_title()


def do_undo() -> None:
    global hist_pos, modified, need_redraw
    if hist_pos <= 0:
        set_status("Nothing to undo", 1.5)
        return
    hist_pos -= 1
    deserialize_doc(hist_buf[hist_pos])
    modified = 1 if hist_pos > 0 else 0
    update_title()
    set_status("Undo", 1.2)
    need_redraw = 1


def do_redo() -> None:
    global hist_pos, modified, need_redraw
    if hist_pos + 1 >= hist_len:
        set_status("Nothing to redo", 1.5)
        return
    hist_pos += 1
    deserialize_doc(hist_buf[hist_pos])
    modified = 1
    update_title()
    set_status("Redo", 1.2)
    need_redraw = 1


def count_selected() -> int:
    c = 0
    i = 0
    while i < obj_cnt:
        if obj_sel[i] == 1:
            c += 1
        i += 1
    return c


def first_selected() -> int:
    i = obj_cnt - 1
    while i >= 0:
        if obj_sel[i] == 1:
            return i
        i -= 1
    return -1


def clear_sel() -> None:
    global need_redraw
    i = 0
    while i < obj_cnt:
        obj_sel[i] = 0
        i += 1
    need_redraw = 1


def select_only(idx: int) -> None:
    i = 0
    while i < obj_cnt:
        obj_sel[i] = 1 if i == idx else 0
        i += 1
    if 0 <= idx < obj_cnt:
        sync_style_from(idx)


def select_all_unlocked() -> None:
    global need_redraw
    cnt = 0
    i = 0
    while i < obj_cnt:
        if obj_vis[i] == 1 and obj_lock[i] == 0:
            obj_sel[i] = 1
            cnt += 1
        else:
            obj_sel[i] = 0
        i += 1
    set_status(f"Selected {cnt}", 1.5)
    need_redraw = 1


def sync_style_from(idx: int) -> None:
    global active_fill, fill_on, active_stroke, stroke_on, active_sw
    if idx < 0 or idx >= obj_cnt:
        return
    tp = obj_type[idx]
    fl = obj_fill[idx]
    st = obj_stroke[idx]
    if tp != T_LINE and tp != T_CURVE and tp != T_FREE:
        if fl >= 0:
            active_fill = fl
            fill_on = 1
        else:
            fill_on = 0
    if tp != T_TEXT:
        if st >= 0:
            active_stroke = st
            stroke_on = 1
        else:
            stroke_on = 0
        active_sw = clamp_f(obj_sw[idx], 1.0, 12.0)


def obj_bbox_x0(i: int) -> float:
    if obj_type[i] == T_LINE:
        return min(obj_x[i], obj_x[i] + obj_w[i])
    return obj_x[i]


def obj_bbox_y0(i: int) -> float:
    if obj_type[i] == T_LINE:
        return min(obj_y[i], obj_y[i] + obj_h[i])
    return obj_y[i]


def obj_bbox_x1(i: int) -> float:
    if obj_type[i] == T_LINE:
        return max(obj_x[i], obj_x[i] + obj_w[i])
    return obj_x[i] + obj_w[i]


def obj_bbox_y1(i: int) -> float:
    if obj_type[i] == T_LINE:
        return max(obj_y[i], obj_y[i] + obj_h[i])
    return obj_y[i] + obj_h[i]


def get_sel_bbox() -> int:
    global sel_bx, sel_by, sel_bw, sel_bh
    found = 0
    x0 = 0.0
    y0 = 0.0
    x1 = 0.0
    y1 = 0.0
    i = 0
    while i < obj_cnt:
        if obj_sel[i] == 1:
            bx0 = obj_bbox_x0(i)
            by0 = obj_bbox_y0(i)
            bx1 = obj_bbox_x1(i)
            by1 = obj_bbox_y1(i)
            if found == 0:
                x0 = bx0
                y0 = by0
                x1 = bx1
                y1 = by1
                found = 1
            else:
                if bx0 < x0:
                    x0 = bx0
                if by0 < y0:
                    y0 = by0
                if bx1 > x1:
                    x1 = bx1
                if by1 > y1:
                    y1 = by1
        i += 1
    if found == 0:
        return 0
    sel_bx = x0
    sel_by = y0
    sel_bw = max(1.0, x1 - x0)
    sel_bh = max(1.0, y1 - y0)
    return 1


def dist_pt_seg(px: float, py: float, x0: float, y0: float, x1: float, y1: float) -> float:
    dx = x1 - x0
    dy = y1 - y0
    l2 = dx * dx + dy * dy
    if l2 <= 0.0001:
        return sqrt((px - x0) * (px - x0) + (py - y0) * (py - y0))
    t = clamp_f(((px - x0) * dx + (py - y0) * dy) / l2, 0.0, 1.0)
    qx = x0 + t * dx
    qy = y0 + t * dy
    return sqrt((px - qx) * (px - qx) + (py - qy) * (py - qy))


def hit_test_obj(dx: float, dy: float, allow_locked: int) -> int:
    tol = 5.0 / cam_zoom
    i = obj_cnt - 1
    while i >= 0:
        if obj_vis[i] == 1 and (allow_locked == 1 or obj_lock[i] == 0):
            tp = obj_type[i]
            if tp == T_LINE:
                d = dist_pt_seg(dx, dy, obj_x[i], obj_y[i], obj_x[i] + obj_w[i], obj_y[i] + obj_h[i])
                if d <= max(tol, obj_sw[i] * 0.5 + 2.0):
                    return i
            elif tp == T_ELLIPSE:
                rx = max(2.0, obj_w[i] * 0.5) + tol
                ry = max(2.0, obj_h[i] * 0.5) + tol
                cx = obj_x[i] + obj_w[i] * 0.5
                cy = obj_y[i] + obj_h[i] * 0.5
                nx = (dx - cx) / rx
                ny = (dy - cy) / ry
                if nx * nx + ny * ny <= 1.0:
                    return i
            elif tp == T_CURVE or tp == T_FREE:
                if (
                    obj_x[i] - tol <= dx <= obj_x[i] + obj_w[i] + tol
                    and obj_y[i] - tol <= dy <= obj_y[i] + obj_h[i] + tol
                ):
                    st = obj_p1[i]
                    cnt = obj_p2[i]
                    if cnt <= 1:
                        return i
                    j = 0
                    while j + 1 < cnt:
                        if dist_pt_seg(dx, dy, pt_x[st + j], pt_y[st + j], pt_x[st + j + 1], pt_y[st + j + 1]) <= max(
                            tol, obj_sw[i] * 0.5 + 3.0
                        ):
                            return i
                        j += 1
                    if obj_fill[i] >= 0 and tp == T_CURVE:
                        return i
            else:
                if (
                    obj_x[i] - tol <= dx <= obj_x[i] + obj_w[i] + tol
                    and obj_y[i] - tol <= dy <= obj_y[i] + obj_h[i] + tol
                ):
                    return i
        i -= 1
    return -1


def hit_test_handle(sx: float, sy: float) -> int:
    if get_sel_bbox() == 0:
        return -1
    x0 = doc_to_scr_x(sel_bx)
    y0 = doc_to_scr_y(sel_by)
    x1 = doc_to_scr_x(sel_bx + sel_bw)
    y1 = doc_to_scr_y(sel_by + sel_bh)
    xm = (x0 + x1) * 0.5
    ym = (y0 + y1) * 0.5
    # 0:NW, 1:N, 2:NE, 3:E, 4:SE, 5:S, 6:SW, 7:W
    if abs(sx - x0) <= 5.0 and abs(sy - y0) <= 5.0:
        return 0
    if abs(sx - xm) <= 5.0 and abs(sy - y0) <= 5.0:
        return 1
    if abs(sx - x1) <= 5.0 and abs(sy - y0) <= 5.0:
        return 2
    if abs(sx - x1) <= 5.0 and abs(sy - ym) <= 5.0:
        return 3
    if abs(sx - x1) <= 5.0 and abs(sy - y1) <= 5.0:
        return 4
    if abs(sx - xm) <= 5.0 and abs(sy - y1) <= 5.0:
        return 5
    if abs(sx - x0) <= 5.0 and abs(sy - y1) <= 5.0:
        return 6
    if abs(sx - x0) <= 5.0 and abs(sy - ym) <= 5.0:
        return 7
    return -1


def hit_curve_node(sx: float, sy: float) -> int:
    if count_selected() != 1:
        return -1
    si = first_selected()
    if si < 0 or obj_type[si] != T_CURVE or obj_lock[si] == 1:
        return -1
    st = obj_p1[si]
    cnt = obj_p2[si]
    j = 0
    while j < cnt:
        px = doc_to_scr_x(pt_x[st + j])
        py = doc_to_scr_y(pt_y[st + j])
        if abs(sx - px) <= 5.5 and abs(sy - py) <= 5.5:
            return st + j
        j += 1
    return -1


def add_obj(
    tp: int,
    x: float,
    y: float,
    w: float,
    h: float,
    fl: int,
    st: int,
    sw: float,
    r: float,
    p1: int,
    p2: int,
    txt: str,
) -> int:
    global obj_cnt
    if obj_cnt >= MAX_OBJ:
        set_status("Max 48 objects", 2.0)
        return -1
    idx = obj_cnt
    obj_type[idx] = tp
    obj_x[idx] = x
    obj_y[idx] = y
    obj_w[idx] = w
    obj_h[idx] = h
    obj_fill[idx] = fl
    obj_stroke[idx] = st
    obj_sw[idx] = sw
    obj_r[idx] = r
    obj_p1[idx] = p1
    obj_p2[idx] = p2
    obj_vis[idx] = 1
    obj_lock[idx] = 0
    obj_sel[idx] = 0
    obj_txt[idx] = txt
    obj_cnt += 1
    return idx


def translate_obj(i: int, dx: float, dy: float) -> None:
    obj_x[i] += dx
    obj_y[i] += dy
    if obj_type[i] == T_CURVE or obj_type[i] == T_FREE:
        st = obj_p1[i]
        cnt = obj_p2[i]
        j = 0
        while j < cnt:
            pt_x[st + j] += dx
            pt_y[st + j] += dy
            j += 1


def nudge_selected(dx: float, dy: float) -> None:
    global need_redraw
    moved = 0
    i = 0
    while i < obj_cnt:
        if obj_sel[i] == 1 and obj_lock[i] == 0:
            translate_obj(i, dx, dy)
            moved = 1
        i += 1
    if moved == 1:
        push_history()
        need_redraw = 1


def delete_selected() -> None:
    global obj_cnt, need_redraw
    del_cnt = 0
    w_idx = 0
    r_idx = 0
    while r_idx < obj_cnt:
        if obj_sel[r_idx] == 1 and obj_lock[r_idx] == 0:
            del_cnt += 1
        else:
            if w_idx != r_idx:
                obj_type[w_idx] = obj_type[r_idx]
                obj_x[w_idx] = obj_x[r_idx]
                obj_y[w_idx] = obj_y[r_idx]
                obj_w[w_idx] = obj_w[r_idx]
                obj_h[w_idx] = obj_h[r_idx]
                obj_fill[w_idx] = obj_fill[r_idx]
                obj_stroke[w_idx] = obj_stroke[r_idx]
                obj_sw[w_idx] = obj_sw[r_idx]
                obj_r[w_idx] = obj_r[r_idx]
                obj_p1[w_idx] = obj_p1[r_idx]
                obj_p2[w_idx] = obj_p2[r_idx]
                obj_vis[w_idx] = obj_vis[r_idx]
                obj_lock[w_idx] = obj_lock[r_idx]
                obj_sel[w_idx] = obj_sel[r_idx]
                obj_txt[w_idx] = obj_txt[r_idx]
            w_idx += 1
        r_idx += 1
    if del_cnt > 0:
        obj_cnt = w_idx
        compact_points()
        push_history()
        set_status(f"Deleted {del_cnt}", 1.5)
        need_redraw = 1


def swap_objs(a: int, b: int) -> None:
    if a == b:
        return
    ti = obj_type[a]
    obj_type[a] = obj_type[b]
    obj_type[b] = ti

    tf = obj_x[a]
    obj_x[a] = obj_x[b]
    obj_x[b] = tf
    tf = obj_y[a]
    obj_y[a] = obj_y[b]
    obj_y[b] = tf
    tf = obj_w[a]
    obj_w[a] = obj_w[b]
    obj_w[b] = tf
    tf = obj_h[a]
    obj_h[a] = obj_h[b]
    obj_h[b] = tf

    ti = obj_fill[a]
    obj_fill[a] = obj_fill[b]
    obj_fill[b] = ti
    ti = obj_stroke[a]
    obj_stroke[a] = obj_stroke[b]
    obj_stroke[b] = ti
    tf = obj_sw[a]
    obj_sw[a] = obj_sw[b]
    obj_sw[b] = tf
    tf = obj_r[a]
    obj_r[a] = obj_r[b]
    obj_r[b] = tf
    ti = obj_p1[a]
    obj_p1[a] = obj_p1[b]
    obj_p1[b] = ti
    ti = obj_p2[a]
    obj_p2[a] = obj_p2[b]
    obj_p2[b] = ti
    ti = obj_vis[a]
    obj_vis[a] = obj_vis[b]
    obj_vis[b] = ti
    ti = obj_lock[a]
    obj_lock[a] = obj_lock[b]
    obj_lock[b] = ti
    ti = obj_sel[a]
    obj_sel[a] = obj_sel[b]
    obj_sel[b] = ti

    ts = obj_txt[a]
    obj_txt[a] = obj_txt[b]
    obj_txt[b] = ts


def move_layer(dir_mode: int) -> None:
    # 0=up(+1), 1=down(-1), 2=front(top), 3=back(bot)
    global need_redraw
    si = first_selected()
    if si < 0:
        return
    moved = 0
    if dir_mode == 0 and si + 1 < obj_cnt:
        swap_objs(si, si + 1)
        moved = 1
    elif dir_mode == 1 and si > 0:
        swap_objs(si, si - 1)
        moved = 1
    elif dir_mode == 2 and si < obj_cnt - 1:
        k = si
        while k < obj_cnt - 1:
            swap_objs(k, k + 1)
            k += 1
        moved = 1
    elif dir_mode == 3 and si > 0:
        k = si
        while k > 0:
            swap_objs(k, k - 1)
            k -= 1
        moved = 1
    if moved == 1:
        push_history()
        need_redraw = 1


def duplicate_selected() -> None:
    global need_redraw
    added = 0
    orig_n = obj_cnt
    i = 0
    while i < orig_n and obj_cnt < MAX_OBJ:
        if obj_sel[i] == 1:
            tp = obj_type[i]
            np1 = obj_p1[i]
            np2 = obj_p2[i]
            if tp == T_CURVE or tp == T_FREE:
                cnt = obj_p2[i]
                if pt_cnt + cnt <= MAX_PTS:
                    st = obj_p1[i]
                    np1 = pt_cnt
                    j = 0
                    while j < cnt:
                        pt_x[pt_cnt + j] = pt_x[st + j] + 12.0
                        pt_y[pt_cnt + j] = pt_y[st + j] + 12.0
                        j += 1
                    pt_cnt_inc(cnt)
                else:
                    np1 = 0
                    np2 = 0
            ni = add_obj(
                tp,
                obj_x[i] + 12.0,
                obj_y[i] + 12.0,
                obj_w[i],
                obj_h[i],
                obj_fill[i],
                obj_stroke[i],
                obj_sw[i],
                obj_r[i],
                np1,
                np2,
                obj_txt[i],
            )
            if ni >= 0:
                obj_sel[i] = 0
                obj_sel[ni] = 1
                added += 1
        i += 1
    if added > 0:
        push_history()
        set_status(f"Duplicated {added}", 1.5)
        need_redraw = 1


def pt_cnt_inc(delta: int) -> None:
    global pt_cnt
    pt_cnt += delta


def copy_selected() -> None:
    global clip_internal
    if count_selected() == 0:
        return
    s = serialize_slice(1)
    clip_internal = s
    clip.set(s)
    set_status("Copied", 1.5)


def paste_clipboard() -> None:
    global obj_cnt, pt_cnt, need_redraw
    raw = clip.get()
    if len(raw) < 9 or raw[:9] != "VEC1_CLIP":
        raw = clip_internal
    if len(raw) < 9 or raw[:9] != "VEC1_CLIP":
        return
    clear_sel()
    n = len(raw)
    pos = raw.find("\n")
    if pos < 0:
        return
    pos += 1
    added = 0
    while pos <= n and obj_cnt < MAX_OBJ:
        nl = raw.find("\n", pos)
        if nl < 0:
            nl = n
        if nl > pos:
            ln = raw[pos:nl]
            if get_field(ln, 0) == "O":
                tp = parse_int_val(get_field(ln, 1))
                if 1 <= tp <= 7:
                    ox = parse_num(get_field(ln, 2)) + 14.0
                    oy = parse_num(get_field(ln, 3)) + 14.0
                    ow = parse_num(get_field(ln, 4))
                    oh = parse_num(get_field(ln, 5))
                    ofl = parse_int_val(get_field(ln, 6))
                    ost = parse_int_val(get_field(ln, 7))
                    osw = clamp_f(parse_num(get_field(ln, 8)), 1.0, 12.0)
                    orv = parse_num(get_field(ln, 9))
                    op1 = parse_int_val(get_field(ln, 10))
                    op2 = parse_int_val(get_field(ln, 11))
                    pay = get_field(ln, 14)
                    if tp == T_CURVE or tp == T_FREE:
                        st_pt = pt_cnt
                        cnt_pt = 0
                        pn = len(pay)
                        pi = 0
                        while pi <= pn and pt_cnt < MAX_PTS:
                            sc = pay.find(";", pi)
                            if sc < 0:
                                sc = pn
                            if sc > pi:
                                pair = pay[pi:sc]
                                cm = pair.find(",")
                                if cm > 0:
                                    pt_x[pt_cnt] = parse_num(pair[:cm]) + 14.0
                                    pt_y[pt_cnt] = parse_num(pair[cm + 1 :]) + 14.0
                                    pt_cnt += 1
                                    cnt_pt += 1
                            pi = sc + 1
                        op1 = st_pt
                        op2 = cnt_pt
                    ni = add_obj(tp, ox, oy, ow, oh, ofl, ost, osw, orv, op1, op2, pay if tp == T_TEXT else "")
                    if ni >= 0:
                        if tp == T_TEXT:
                            update_text_bbox(ni)
                        elif tp == T_CURVE or tp == T_FREE:
                            recompute_curve_bbox(ni)
                        obj_sel[ni] = 1
                        added += 1
        pos = nl + 1
    if added > 0:
        push_history()
        set_status(f"Pasted {added}", 1.5)
        need_redraw = 1


def align_selected(mode: int) -> None:
    # 0=Left, 1=CenterH, 2=Right, 3=Top, 4=CenterV, 5=Bottom
    global need_redraw
    moved = 0
    i = 0
    while i < obj_cnt:
        if obj_sel[i] == 1 and obj_lock[i] == 0:
            bx0 = obj_bbox_x0(i)
            by0 = obj_bbox_y0(i)
            bw = obj_bbox_x1(i) - bx0
            bh = obj_bbox_y1(i) - by0
            dx = 0.0
            dy = 0.0
            if mode == 0:
                dx = -bx0
            elif mode == 1:
                dx = (art_w - bw) * 0.5 - bx0
            elif mode == 2:
                dx = art_w - bw - bx0
            elif mode == 3:
                dy = -by0
            elif mode == 4:
                dy = (art_h - bh) * 0.5 - by0
            elif mode == 5:
                dy = art_h - bh - by0
            if abs(dx) > 0.01 or abs(dy) > 0.01:
                translate_obj(i, dx, dy)
                moved = 1
        i += 1
    if moved == 1:
        push_history()
        need_redraw = 1


def flip_selected(horiz: int) -> None:
    global need_redraw
    if get_sel_bbox() == 0:
        return
    cx = sel_bx + sel_bw * 0.5
    cy = sel_by + sel_bh * 0.5
    changed = 0
    i = 0
    while i < obj_cnt:
        if obj_sel[i] == 1 and obj_lock[i] == 0:
            tp = obj_type[i]
            if tp == T_LINE:
                x0 = obj_x[i]
                y0 = obj_y[i]
                x1 = x0 + obj_w[i]
                y1 = y0 + obj_h[i]
                if horiz == 1:
                    nx0 = 2.0 * cx - x0
                    nx1 = 2.0 * cx - x1
                    obj_x[i] = nx0
                    obj_w[i] = nx1 - nx0
                else:
                    ny0 = 2.0 * cy - y0
                    ny1 = 2.0 * cy - y1
                    obj_y[i] = ny0
                    obj_h[i] = ny1 - ny0
            else:
                if horiz == 1:
                    obj_x[i] = 2.0 * cx - (obj_x[i] + obj_w[i])
                else:
                    obj_y[i] = 2.0 * cy - (obj_y[i] + obj_h[i])
                if tp == T_POLY:
                    obj_r[i] = -obj_r[i]
                elif tp == T_CURVE or tp == T_FREE:
                    st = obj_p1[i]
                    cnt = obj_p2[i]
                    j = 0
                    while j < cnt:
                        if horiz == 1:
                            pt_x[st + j] = 2.0 * cx - pt_x[st + j]
                        else:
                            pt_y[st + j] = 2.0 * cy - pt_y[st + j]
                        j += 1
            changed = 1
        i += 1
    if changed == 1:
        push_history()
        need_redraw = 1


def apply_prop_to_sel(kind: int, val: int) -> None:
    # kind: 0=fill_col, 1=stroke_col, 2=sw
    global need_redraw
    changed = 0
    i = 0
    while i < obj_cnt:
        if obj_sel[i] == 1 and obj_lock[i] == 0:
            if kind == 0:
                obj_fill[i] = val
            elif kind == 1:
                obj_stroke[i] = val
            elif kind == 2:
                obj_sw[i] = active_sw
            changed = 1
        i += 1
    if changed == 1:
        push_history()
        need_redraw = 1


def finish_pen_curve() -> None:
    global pen_cnt, pen_drag_ctrl, pt_cnt, need_redraw
    if pen_cnt >= 3 and pt_cnt + pen_cnt <= MAX_PTS:
        st = pt_cnt
        j = 0
        while j < pen_cnt:
            pt_x[pt_cnt + j] = pen_x[j]
            pt_y[pt_cnt + j] = pen_y[j]
            j += 1
        pt_cnt += pen_cnt
        ni = add_obj(
            T_CURVE,
            0.0,
            0.0,
            1.0,
            1.0,
            -1,
            active_stroke if stroke_on == 1 else active_fill,
            active_sw,
            0.0,
            st,
            pen_cnt,
            "",
        )
        if ni >= 0:
            recompute_curve_bbox(ni)
            select_only(ni)
            push_history()
            set_status("Curve added", 1.5)
    pen_cnt = 0
    pen_drag_ctrl = 0
    need_redraw = 1


def save_file(path: str) -> None:
    global doc_path, modified, need_redraw
    data = serialize_slice(0)
    vfs.write(path, data, 0)
    if sys.err == 0:
        doc_path = path
        modified = 0
        update_title()
        set_status("Saved " + base_name(path), 2.0)
    else:
        set_status("Save error!", 2.5)
    need_redraw = 1


def open_file(path: str) -> None:
    global doc_path, modified, need_redraw
    raw = vfs.read(path)
    if sys.err != 0 or raw == "":
        set_status("Cannot open " + base_name(path), 2.5)
        return
    if deserialize_doc(raw) == 0:
        set_status("Invalid .vec file!", 2.5)
        return
    doc_path = path
    modified = 0
    reset_history()
    fit_camera()
    update_title()
    set_status("Opened " + base_name(path), 2.0)
    need_redraw = 1


def new_document() -> None:
    global doc_path, obj_cnt, pt_cnt, modified, art_w, art_h, art_bg, pen_cnt, free_cnt, need_redraw
    doc_path = ""
    obj_cnt = 0
    pt_cnt = 0
    pen_cnt = 0
    free_cnt = 0
    art_w = 320.0
    art_h = 200.0
    art_bg = 0xFFFFFF
    modified = 0
    reset_history()
    fit_camera()
    update_title()
    set_status("New canvas", 1.5)
    need_redraw = 1


def start_prompt(mode: int, initial: str) -> None:
    global prompt_mode, prompt_buf, prompt_cur, need_redraw
    prompt_mode = mode
    prompt_buf = initial
    prompt_cur = len(initial)
    need_redraw = 1


def cancel_prompt() -> None:
    global prompt_mode, need_redraw
    prompt_mode = 0
    prompt_buf = ""
    prompt_cur = 0
    need_redraw = 1


def confirm_prompt() -> None:
    global prompt_mode, need_redraw
    pm = prompt_mode
    buf = prompt_buf
    prompt_mode = 0
    if pm == 1:
        if buf != "":
            open_file(buf)
    elif pm == 2:
        if buf != "":
            save_file(buf)
    elif pm == 3:
        txt = sanitize_txt(buf)
        if txt != "":
            col = active_fill if fill_on == 1 else active_stroke
            ni = add_obj(T_TEXT, prompt_ax, prompt_ay, 20.0, 14.0, col, -1, 1.0, def_font_sz, 0, 0, txt)
            if ni >= 0:
                update_text_bbox(ni)
                select_only(ni)
                push_history()
                set_status("Text added", 1.5)
    elif pm == 4:
        txt = sanitize_txt(buf)
        if txt != "" and 0 <= prompt_idx < obj_cnt and obj_type[prompt_idx] == T_TEXT:
            obj_txt[prompt_idx] = txt
            update_text_bbox(prompt_idx)
            push_history()
            set_status("Text updated", 1.5)
    need_redraw = 1


def init() -> None:
    global dbl_s, tool_ind_y, tab_ind_x, need_redraw
    d_cfg = sys.cfg_get("dblclick_ms")
    if d_cfg != "":
        v = parse_int_val(d_cfg)
        if 150 <= v <= 1000:
            dbl_s = v / 1000.0
    tool_ind_y = 26.0 + cur_tool * 22.0
    tab_ind_x = 0.0
    if sys.arg != "" and vfs.exists(sys.arg) == 1:
        open_file(sys.arg)
    else:
        new_document()
    need_redraw = 1
    app.redraw()


def save_drag_origins() -> None:
    global drag_bx0, drag_by0, drag_bw0, drag_bh0
    get_sel_bbox()
    drag_bx0 = sel_bx
    drag_by0 = sel_by
    drag_bw0 = sel_bw
    drag_bh0 = sel_bh
    i = 0
    while i < obj_cnt:
        orig_x[i] = obj_x[i]
        orig_y[i] = obj_y[i]
        orig_w[i] = obj_w[i]
        orig_h[i] = obj_h[i]
        i += 1
    j = 0
    while j < pt_cnt:
        orig_px[j] = pt_x[j]
        orig_py[j] = pt_y[j]
        j += 1


def apply_resize_drag(dx_doc: float, dy_doc: float, keep_ratio: int) -> None:
    nx0 = drag_bx0
    ny0 = drag_by0
    nx1 = drag_bx0 + drag_bw0
    ny1 = drag_by0 + drag_bh0
    h = drag_handle
    if h == 0 or h == 6 or h == 7:
        nx0 = min(nx1 - 4.0, snap_val(dx_doc))
    if h == 2 or h == 3 or h == 4:
        nx1 = max(nx0 + 4.0, snap_val(dx_doc))
    if h == 0 or h == 1 or h == 2:
        ny0 = min(ny1 - 4.0, snap_val(dy_doc))
    if h == 4 or h == 5 or h == 6:
        ny1 = max(ny0 + 4.0, snap_val(dy_doc))

    nw = max(4.0, nx1 - nx0)
    nh = max(4.0, ny1 - ny0)
    if keep_ratio == 1 and (h == 0 or h == 2 or h == 4 or h == 6):
        sx = nw / max(1.0, drag_bw0)
        sy = nh / max(1.0, drag_bh0)
        sc = max(sx, sy)
        nw = max(4.0, drag_bw0 * sc)
        nh = max(4.0, drag_bh0 * sc)
        if h == 0 or h == 6:
            nx0 = (drag_bx0 + drag_bw0) - nw
        if h == 0 or h == 2:
            ny0 = (drag_by0 + drag_bh0) - nh

    fx = nw / max(1.0, drag_bw0)
    fy = nh / max(1.0, drag_bh0)
    i = 0
    while i < obj_cnt:
        if obj_sel[i] == 1 and obj_lock[i] == 0:
            tp = obj_type[i]
            if tp == T_LINE:
                ox0 = orig_x[i]
                oy0 = orig_y[i]
                ox1 = ox0 + orig_w[i]
                oy1 = oy0 + orig_h[i]
                px0 = nx0 + (ox0 - drag_bx0) * fx
                py0 = ny0 + (oy0 - drag_by0) * fy
                px1 = nx0 + (ox1 - drag_bx0) * fx
                py1 = ny0 + (oy1 - drag_by0) * fy
                obj_x[i] = px0
                obj_y[i] = py0
                obj_w[i] = px1 - px0
                obj_h[i] = py1 - py0
            elif tp == T_CURVE or tp == T_FREE:
                st = obj_p1[i]
                cnt = obj_p2[i]
                j = 0
                while j < cnt:
                    pt_x[st + j] = nx0 + (orig_px[st + j] - drag_bx0) * fx
                    pt_y[st + j] = ny0 + (orig_py[st + j] - drag_by0) * fy
                    j += 1
                recompute_curve_bbox(i)
            elif tp == T_TEXT:
                obj_x[i] = nx0 + (orig_x[i] - drag_bx0) * fx
                obj_y[i] = ny0 + (orig_y[i] - drag_by0) * fy
                obj_r[i] = clamp_f(orig_h[i] / 1.2 * fy, 8.0, 36.0)
                update_text_bbox(i)
            else:
                obj_x[i] = nx0 + (orig_x[i] - drag_bx0) * fx
                obj_y[i] = ny0 + (orig_y[i] - drag_by0) * fy
                obj_w[i] = max(2.0, orig_w[i] * fx)
                obj_h[i] = max(2.0, orig_h[i] * fy)
        i += 1


def select_tool(t: int) -> None:
    global cur_tool, need_redraw
    if cur_tool == TL_PEN and t != TL_PEN and pen_cnt > 0:
        finish_pen_curve()
    cur_tool = clamp_i(t, 0, TOOL_CNT - 1)
    need_redraw = 1


def tick() -> None:
    global cam_zoom, cam_zoom_tgt, pan_x, pan_y, tool_ind_y, tab_ind_x
    global status_t, status_msg, new_confirm_t, need_redraw, grid_on, snap_on
    global drag_mode, drag_handle, drag_node_idx, drag_sx, drag_sy, drag_cx, drag_cy, drag_moved
    global pen_cnt, pen_drag_ctrl, pen_last_click_t, pen_last_mx, pen_last_my, free_cnt
    global guide_cx, guide_cy, cur_doc_x, cur_doc_y
    global prompt_buf, prompt_cur, prompt_ax, prompt_ay
    global active_fill, active_stroke, fill_on, stroke_on, active_sw
    global prev_w, prev_h, prev_foc, prev_mx, prev_my

    dt = clamp_f(sys.dt, 0.0, 0.1)

    if status_t > 0.0:
        status_t -= dt
        if status_t <= 0.0:
            status_t = 0.0
            status_msg = ""
            need_redraw = 1

    if new_confirm_t > 0.0:
        new_confirm_t -= dt
        if new_confirm_t <= 0.0:
            new_confirm_t = 0.0
            need_redraw = 1

    # Smooth animations (zoom, sliding tool pill, sliding tab indicator)
    anim_a = min(1.0, dt * 15.0)
    if abs(cam_zoom_tgt - cam_zoom) > 0.002:
        cam_zoom += (cam_zoom_tgt - cam_zoom) * anim_a
        need_redraw = 1
    else:
        cam_zoom = cam_zoom_tgt

    tgt_ty = 26.0 + cur_tool * 22.0
    if abs(tgt_ty - tool_ind_y) > 0.25:
        tool_ind_y += (tgt_ty - tool_ind_y) * anim_a
        need_redraw = 1
    else:
        tool_ind_y = tgt_ty

    tgt_tx = 1.0 if insp_tab == 1 else 0.0
    if abs(tgt_tx - tab_ind_x) > 0.01:
        tab_ind_x += (tgt_tx - tab_ind_x) * anim_a
        need_redraw = 1
    else:
        tab_ind_x = tgt_tx

    if sys.w != prev_w or sys.h != prev_h or sys.focused != prev_foc:
        prev_w = sys.w
        prev_h = sys.h
        prev_foc = sys.focused
        need_redraw = 1

    if inp.mx != prev_mx or inp.my != prev_my:
        prev_mx = inp.mx
        prev_my = inp.my
        cur_doc_x = scr_to_doc_x(inp.mx)
        cur_doc_y = scr_to_doc_y(inp.my)
        if inp.my < 24.0 or inp.mx < 28.0 or inp.mx >= sys.w - get_insp_w() or drag_mode != 0 or cur_tool == TL_PEN:
            need_redraw = 1

    cvx = get_cv_x()
    cvy = get_cv_y()
    cvw = get_cv_w()
    cvh = get_cv_h()
    in_canvas = 1 if (cvx <= inp.mx < cvx + cvw and cvy <= inp.my < cvy + cvh) else 0

    # Wheel zoom on canvas
    if inp.mwheel != 0 and in_canvas == 1:
        if inp.mwheel > 0:
            cam_zoom_tgt = clamp_f(cam_zoom_tgt * 1.2, 0.25, 4.0)
        else:
            cam_zoom_tgt = clamp_f(cam_zoom_tgt / 1.2, 0.25, 4.0)
        need_redraw = 1

    # Canvas pointer interaction
    if sys.focused == 1 and prompt_mode == 0:
        is_shift_click = 1 if (inp.mshift == 1 or (inp.mclick == 1 and inp.shift == 1)) else 0
        if (inp.mclick == 1 or inp.mshift == 1) and in_canvas == 1:
            dx = scr_to_doc_x(inp.mx)
            dy = scr_to_doc_y(inp.my)
            if inp.kdown("space") == 1 or cur_tool == TL_HAND:
                drag_mode = 1
                drag_sx = inp.mx
                drag_sy = inp.my
                drag_cx = pan_x
                drag_cy = pan_y
                drag_moved = 0
            elif cur_tool == TL_DROP:
                hi = hit_test_obj(dx, dy, 1)
                if hi >= 0:
                    sync_style_from(hi)
                    if count_selected() > 0:
                        i = 0
                        while i < obj_cnt:
                            if obj_sel[i] == 1 and obj_lock[i] == 0:
                                obj_fill[i] = active_fill if fill_on == 1 else -1
                                obj_stroke[i] = active_stroke if stroke_on == 1 else -1
                                obj_sw[i] = active_sw
                            i += 1
                        push_history()
                    set_status("Sampled style", 1.5)
                    need_redraw = 1
            elif cur_tool == TL_TEXT:
                prompt_ax = snap_val(dx)
                prompt_ay = snap_val(dy)
                start_prompt(3, "")
            elif cur_tool == TL_PEN:
                now = sys.time
                if (
                    pen_cnt >= 3
                    and (now - pen_last_click_t) <= dbl_s
                    and abs(inp.mx - pen_last_mx) <= 4.0
                    and abs(inp.my - pen_last_my) <= 4.0
                ):
                    finish_pen_curve()
                    pen_last_click_t = -10.0
                else:
                    pen_last_click_t = now
                    pen_last_mx = inp.mx
                    pen_last_my = inp.my
                    sx_p = snap_val(dx)
                    sy_p = snap_val(dy)
                    if pen_cnt == 0:
                        pen_x[0] = sx_p
                        pen_y[0] = sy_p
                        pen_cnt = 1
                        pen_drag_ctrl = 0
                    elif pen_cnt + 2 <= 64:
                        px_prev = pen_x[pen_cnt - 1]
                        py_prev = pen_y[pen_cnt - 1]
                        pen_x[pen_cnt] = (px_prev + sx_p) * 0.5
                        pen_y[pen_cnt] = (py_prev + sy_p) * 0.5
                        pen_x[pen_cnt + 1] = sx_p
                        pen_y[pen_cnt + 1] = sy_p
                        pen_cnt += 2
                        pen_drag_ctrl = pen_cnt - 2
                    drag_mode = 5
                    drag_sx = sx_p
                    drag_sy = sy_p
                    need_redraw = 1
            elif cur_tool == TL_FREE:
                free_x[0] = dx
                free_y[0] = dy
                free_cnt = 1
                drag_mode = 6
                need_redraw = 1
            elif cur_tool == TL_SEL:
                cn = hit_curve_node(inp.mx, inp.my)
                if cn >= 0:
                    drag_mode = 7
                    drag_node_idx = cn
                    drag_moved = 0
                    save_drag_origins()
                else:
                    hd = hit_test_handle(inp.mx, inp.my)
                    if hd >= 0 and is_shift_click == 0:
                        drag_mode = 3
                        drag_handle = hd
                        drag_moved = 0
                        save_drag_origins()
                    else:
                        hi = hit_test_obj(dx, dy, 0)
                        if hi >= 0:
                            if is_shift_click == 1:
                                obj_sel[hi] = 0 if obj_sel[hi] == 1 else 1
                                drag_mode = 0
                            else:
                                if obj_sel[hi] == 0:
                                    select_only(hi)
                                get_sel_bbox()
                                save_drag_origins()
                                drag_mode = 2
                                drag_sx = dx
                                drag_sy = dy
                                drag_cx = dx
                                drag_cy = dy
                                drag_moved = 0
                        else:
                            # Outside artboard drags pan; inside artboard draws marquee
                            on_art = 1 if (0.0 <= dx <= art_w and 0.0 <= dy <= art_h) else 0
                            if is_shift_click == 0:
                                clear_sel()
                            if on_art == 1 or is_shift_click == 1:
                                drag_mode = 4
                                drag_sx = dx
                                drag_sy = dy
                                drag_cx = dx
                                drag_cy = dy
                            else:
                                drag_mode = 1
                                drag_sx = inp.mx
                                drag_sy = inp.my
                                drag_cx = pan_x
                                drag_cy = pan_y
                        need_redraw = 1
            else:
                # Drag-create Rect, Ellipse, Line, Poly/Star
                drag_mode = 5
                drag_sx = snap_val(dx)
                drag_sy = snap_val(dy)
                drag_cx = drag_sx
                drag_cy = drag_sy
                drag_moved = 0
                need_redraw = 1

        elif drag_mode != 0 and inp.mdown == 1:
            dx = scr_to_doc_x(inp.mx)
            dy = scr_to_doc_y(inp.my)
            if drag_mode == 1:
                pan_x = drag_cx + (inp.mx - drag_sx)
                pan_y = drag_cy + (inp.my - drag_sy)
                need_redraw = 1
            elif drag_mode == 2:
                ddx = snap_val(dx - drag_sx)
                ddy = snap_val(dy - drag_sy)
                # Smart center guides wrt artboard
                guide_cx = 0
                guide_cy = 0
                ncx = drag_bx0 + drag_bw0 * 0.5 + ddx
                ncy = drag_by0 + drag_bh0 * 0.5 + ddy
                if abs(ncx - art_w * 0.5) <= 4.0:
                    ddx += art_w * 0.5 - ncx
                    guide_cx = 1
                if abs(ncy - art_h * 0.5) <= 4.0:
                    ddy += art_h * 0.5 - ncy
                    guide_cy = 1
                if abs(ddx) > 0.1 or abs(ddy) > 0.1:
                    drag_moved = 1
                i = 0
                while i < obj_cnt:
                    if obj_sel[i] == 1 and obj_lock[i] == 0:
                        obj_x[i] = orig_x[i] + ddx
                        obj_y[i] = orig_y[i] + ddy
                        if obj_type[i] == T_CURVE or obj_type[i] == T_FREE:
                            st = obj_p1[i]
                            cnt = obj_p2[i]
                            j = 0
                            while j < cnt:
                                pt_x[st + j] = orig_px[st + j] + ddx
                                pt_y[st + j] = orig_py[st + j] + ddy
                                j += 1
                    i += 1
                need_redraw = 1
            elif drag_mode == 3:
                drag_moved = 1
                apply_resize_drag(dx, dy, inp.shift)
                need_redraw = 1
            elif drag_mode == 4:
                drag_cx = dx
                drag_cy = dy
                need_redraw = 1
            elif drag_mode == 5:
                if cur_tool == TL_PEN:
                    if pen_drag_ctrl > 0 and pen_drag_ctrl + 1 < pen_cnt:
                        ax = pen_x[pen_drag_ctrl + 1]
                        ay = pen_y[pen_drag_ctrl + 1]
                        if abs(dx - ax) > 2.0 or abs(dy - ay) > 2.0:
                            pen_x[pen_drag_ctrl] = 2.0 * ax - dx
                            pen_y[pen_drag_ctrl] = 2.0 * ay - dy
                            need_redraw = 1
                else:
                    nx = snap_val(dx)
                    ny = snap_val(dy)
                    if inp.shift == 1:
                        if cur_tool == TL_LINE:
                            vx = nx - drag_sx
                            vy = ny - drag_sy
                            if abs(vx) > abs(vy) * 2.0:
                                ny = drag_sy
                            elif abs(vy) > abs(vx) * 2.0:
                                nx = drag_sx
                            else:
                                d = max(abs(vx), abs(vy))
                                nx = drag_sx + (d if vx >= 0.0 else -d)
                                ny = drag_sy + (d if vy >= 0.0 else -d)
                        else:
                            vx = nx - drag_sx
                            vy = ny - drag_sy
                            d = max(abs(vx), abs(vy))
                            nx = drag_sx + (d if vx >= 0.0 else -d)
                            ny = drag_sy + (d if vy >= 0.0 else -d)
                    drag_cx = nx
                    drag_cy = ny
                    drag_moved = 1
                    need_redraw = 1
            elif drag_mode == 6:
                if free_cnt < 256:
                    lx = free_x[free_cnt - 1]
                    ly = free_y[free_cnt - 1]
                    if (dx - lx) * (dx - lx) + (dy - ly) * (dy - ly) >= 9.0:
                        free_x[free_cnt] = dx
                        free_y[free_cnt] = dy
                        free_cnt += 1
                        need_redraw = 1
            elif drag_mode == 7 and drag_node_idx >= 0:
                pt_x[drag_node_idx] = snap_val(dx)
                pt_y[drag_node_idx] = snap_val(dy)
                si = first_selected()
                if si >= 0:
                    recompute_curve_bbox(si)
                drag_moved = 1
                need_redraw = 1

        if inp.mrelease == 1 and drag_mode != 0:
            dm = drag_mode
            drag_mode = 0
            guide_cx = 0
            guide_cy = 0
            if dm == 2 or dm == 3 or dm == 7:
                if drag_moved == 1:
                    push_history()
            elif dm == 4:
                mx0 = min(drag_sx, drag_cx)
                my0 = min(drag_sy, drag_cy)
                mx1 = max(drag_sx, drag_cx)
                my1 = max(drag_sy, drag_cy)
                if mx1 - mx0 >= 3.0 or my1 - my0 >= 3.0:
                    cnt_s = 0
                    i = 0
                    while i < obj_cnt:
                        if obj_vis[i] == 1 and obj_lock[i] == 0:
                            bx0 = obj_bbox_x0(i)
                            by0 = obj_bbox_y0(i)
                            bx1 = obj_bbox_x1(i)
                            by1 = obj_bbox_y1(i)
                            if bx1 >= mx0 and bx0 <= mx1 and by1 >= my0 and by0 <= my1:
                                obj_sel[i] = 1
                                cnt_s += 1
                        i += 1
                    if cnt_s > 0:
                        set_status(f"Selected {cnt_s}", 1.2)
            elif dm == 5 and cur_tool != TL_PEN:
                fl = active_fill if fill_on == 1 else -1
                st = active_stroke if stroke_on == 1 else -1
                if cur_tool == TL_LINE:
                    if abs(drag_cx - drag_sx) >= 3.0 or abs(drag_cy - drag_sy) >= 3.0:
                        col_l = st if st >= 0 else active_fill
                        ni = add_obj(
                            T_LINE,
                            drag_sx,
                            drag_sy,
                            drag_cx - drag_sx,
                            drag_cy - drag_sy,
                            -1,
                            col_l,
                            active_sw,
                            0.0,
                            def_arrow,
                            0,
                            "",
                        )
                        if ni >= 0:
                            select_only(ni)
                            push_history()
                else:
                    bx = min(drag_sx, drag_cx)
                    by = min(drag_sy, drag_cy)
                    bw = abs(drag_cx - drag_sx)
                    bh = abs(drag_cy - drag_sy)
                    if bw < 4.0 and bh < 4.0:
                        bw = 48.0
                        bh = 48.0
                    tp = T_RECT
                    rv = def_r
                    p1v = 0
                    p2v = 0
                    if cur_tool == TL_ELLIPSE:
                        tp = T_ELLIPSE
                        rv = 0.0
                    elif cur_tool == TL_POLY:
                        tp = T_POLY
                        rv = def_rot
                        p1v = def_sides
                        p2v = def_star
                    ni = add_obj(tp, bx, by, bw, bh, fl, st, active_sw, rv, p1v, p2v, "")
                    if ni >= 0:
                        select_only(ni)
                        push_history()
            elif dm == 6:
                if free_cnt >= 2 and pt_cnt + free_cnt <= MAX_PTS:
                    st_p = pt_cnt
                    j = 0
                    while j < free_cnt:
                        pt_x[pt_cnt + j] = free_x[j]
                        pt_y[pt_cnt + j] = free_y[j]
                        j += 1
                    pt_cnt += free_cnt
                    col_f = active_stroke if stroke_on == 1 else active_fill
                    ni = add_obj(T_FREE, 0.0, 0.0, 1.0, 1.0, -1, col_f, active_sw, 0.0, st_p, free_cnt, "")
                    if ni >= 0:
                        recompute_curve_bbox(ni)
                        select_only(ni)
                        push_history()
                free_cnt = 0
            need_redraw = 1

    # Keyboard handling (focused only)
    k = inp.key
    if sys.focused == 1 and k != "":
        if prompt_mode != 0:
            if inp.ctrl == 1 and k == "v":
                cs = clip.get()
                if cs != "":
                    prompt_buf = prompt_buf[:prompt_cur] + cs + prompt_buf[prompt_cur:]
                    prompt_cur += len(cs)
                    need_redraw = 1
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
                    need_redraw = 1
            elif k == "delete":
                if prompt_cur < len(prompt_buf):
                    prompt_buf = prompt_buf[:prompt_cur] + prompt_buf[prompt_cur + 1 :]
                    need_redraw = 1
            elif k == "enter":
                confirm_prompt()
            elif len(k) == 1 and inp.ctrl == 0:
                prompt_buf = prompt_buf[:prompt_cur] + k + prompt_buf[prompt_cur:]
                prompt_cur += 1
                need_redraw = 1
        elif inp.ctrl == 1:
            if k == "z":
                do_undo()
            elif k == "y":
                do_redo()
            elif k == "d":
                duplicate_selected()
            elif k == "c":
                copy_selected()
            elif k == "x":
                copy_selected()
                delete_selected()
            elif k == "v":
                paste_clipboard()
            elif k == "a":
                select_all_unlocked()
            elif k == "s":
                if doc_path != "":
                    save_file(doc_path)
                else:
                    start_prompt(2, "/home/user/drawing.vec")
            elif k == "o":
                start_prompt(1, doc_path if doc_path != "" else "/home/user/poster.vec")
            elif k == "n":
                new_document()
        else:
            if k == "v":
                select_tool(TL_SEL)
            elif k == "r":
                select_tool(TL_RECT)
            elif k == "o":
                select_tool(TL_ELLIPSE)
            elif k == "l":
                select_tool(TL_LINE)
            elif k == "p":
                select_tool(TL_POLY)
            elif k == "b":
                select_tool(TL_PEN)
            elif k == "f":
                select_tool(TL_FREE)
            elif k == "t":
                select_tool(TL_TEXT)
            elif k == "i":
                select_tool(TL_DROP)
            elif k == "h":
                select_tool(TL_HAND)
            elif k == "g":
                grid_on = 0 if grid_on == 1 else 1
                need_redraw = 1
            elif k == "=" or k == "+":
                cam_zoom_tgt = clamp_f(cam_zoom_tgt * 1.2, 0.25, 4.0)
                need_redraw = 1
            elif k == "-":
                cam_zoom_tgt = clamp_f(cam_zoom_tgt / 1.2, 0.25, 4.0)
                need_redraw = 1
            elif k == "0":
                fit_camera()
            elif k == "[":
                move_layer(1)
            elif k == "]":
                move_layer(0)
            elif k == "delete" or k == "backspace":
                delete_selected()
            elif k == "left":
                nudge_selected(-10.0 if inp.shift == 1 else -1.0, 0.0)
            elif k == "right":
                nudge_selected(10.0 if inp.shift == 1 else 1.0, 0.0)
            elif k == "up":
                nudge_selected(0.0, -10.0 if inp.shift == 1 else -1.0)
            elif k == "down":
                nudge_selected(0.0, 10.0 if inp.shift == 1 else 1.0)
            elif k == "enter":
                if cur_tool == TL_PEN and pen_cnt >= 3:
                    finish_pen_curve()
            elif k == "escape":
                if cur_tool == TL_PEN and pen_cnt > 0:
                    finish_pen_curve()
                elif cur_tool != TL_SEL:
                    select_tool(TL_SEL)
                else:
                    clear_sel()

    if need_redraw == 1 or inp.mclick == 1 or inp.mshift == 1:
        app.redraw()
        need_redraw = 0


def draw_rrect_vec(sx: float, sy: float, sw: float, sh: float, sr: float, fl: int, st: int, st_w: float) -> None:
    r = clamp_f(sr, 0.0, min(sw, sh) * 0.5)
    if fl >= 0:
        if r <= 1.0:
            gfx.rect(sx, sy, sw, sh, fl)
        else:
            if sw > 2.0 * r:
                gfx.rect(sx + r, sy, sw - 2.0 * r, sh, fl)
            if sh > 2.0 * r:
                gfx.rect(sx, sy + r, sw, sh - 2.0 * r, fl)
            gfx.circle(sx + r, sy + r, r, fl)
            gfx.circle(sx + sw - r, sy + r, r, fl)
            gfx.circle(sx + r, sy + sh - r, r, fl)
            gfx.circle(sx + sw - r, sy + sh - r, r, fl)
    if st >= 0:
        if r <= 1.0:
            gfx.box(sx, sy, sw, sh, st_w, st)
        else:
            gfx.line(sx + r, sy, sx + sw - r, sy, st_w, st)
            gfx.line(sx + sw, sy + r, sx + sw, sy + sh - r, st_w, st)
            gfx.line(sx + sw - r, sy + sh, sx + r, sy + sh, st_w, st)
            gfx.line(sx, sy + sh - r, sx, sy + r, st_w, st)
            # 4 quarter arcs (4 segments each)
            draw_arc_q(sx + sw - r, sy + r, r, -90.0, st_w, st)
            draw_arc_q(sx + sw - r, sy + sh - r, r, 0.0, st_w, st)
            draw_arc_q(sx + r, sy + sh - r, r, 90.0, st_w, st)
            draw_arc_q(sx + r, sy + r, r, 180.0, st_w, st)


def draw_arc_q(cx: float, cy: float, r: float, a0: float, sw: float, col: int) -> None:
    px0 = cx + r * cos(a0)
    py0 = cy + r * sin(a0)
    k = 1
    while k <= 4:
        a = a0 + k * 22.5
        px1 = cx + r * cos(a)
        py1 = cy + r * sin(a)
        gfx.line(px0, py0, px1, py1, sw, col)
        px0 = px1
        py0 = py1
        k += 1


def draw_ellipse_vec(sx: float, sy: float, sw: float, sh: float, fl: int, st: int, st_w: float) -> None:
    rx = sw * 0.5
    ry = sh * 0.5
    cx = sx + rx
    cy = sy + ry
    n = clamp_i(round(max(rx, ry) * 0.65), 24, 36)
    da = 360.0 / n
    px0 = cx + rx
    py0 = cy
    k = 1
    while k <= n:
        a = k * da
        px1 = cx + rx * cos(a)
        py1 = cy + ry * sin(a)
        if fl >= 0:
            gfx.tri(cx, cy, px0, py0, px1, py1, fl)
        if st >= 0:
            gfx.line(px0, py0, px1, py1, st_w, st)
        px0 = px1
        py0 = py1
        k += 1


def draw_poly_vec(
    sx: float,
    sy: float,
    sw: float,
    sh: float,
    sides: int,
    is_star: int,
    rot: float,
    fl: int,
    st: int,
    st_w: float,
) -> None:
    s_n = clamp_i(sides, 3, 12)
    nv = s_n * 2 if is_star == 1 else s_n
    rx = sw * 0.5
    ry = sh * 0.5
    cx = sx + rx
    cy = sy + ry
    da = 360.0 / nv
    k = 0
    while k < nv:
        ang = rot - 90.0 + k * da
        sc = 0.45 if (is_star == 1 and (k % 2) == 1) else 1.0
        poly_vx[k] = cx + rx * sc * cos(ang)
        poly_vy[k] = cy + ry * sc * sin(ang)
        k += 1
    k = 0
    while k < nv:
        nk = 0 if k + 1 >= nv else k + 1
        if fl >= 0:
            gfx.tri(cx, cy, poly_vx[k], poly_vy[k], poly_vx[nk], poly_vy[nk], fl)
        if st >= 0:
            gfx.line(poly_vx[k], poly_vy[k], poly_vx[nk], poly_vy[nk], st_w, st)
        k += 1


def draw_line_arrow(sx0: float, sy0: float, sx1: float, sy1: float, arrow: int, col: int, st_w: float) -> None:
    if arrow == 1:
        dx = sx1 - sx0
        dy = sy1 - sy0
        ln = sqrt(dx * dx + dy * dy)
        if ln > 4.0:
            ux = dx / ln
            uy = dy / ln
            hl = clamp_f(st_w * 3.2, 6.0, ln * 0.5)
            hw = hl * 0.55
            ex = sx1 - ux * (hl * 0.85)
            ey = sy1 - uy * (hl * 0.85)
            gfx.line(sx0, sy0, ex, ey, st_w, col)
            bx = sx1 - ux * hl
            by = sy1 - uy * hl
            wx0 = bx - uy * hw
            wy0 = by + ux * hw
            wx1 = bx + uy * hw
            wy1 = by - ux * hw
            gfx.tri(sx1, sy1, wx0, wy0, wx1, wy1, col)
            return
    gfx.line(sx0, sy0, sx1, sy1, st_w, col)


def draw_quad_bez(x0: float, y0: float, cx: float, cy: float, x1: float, y1: float, sw: float, col: int) -> None:
    px0 = x0
    py0 = y0
    k = 1
    while k <= 10:
        t = k * 0.1
        mt = 1.0 - t
        px1 = mt * mt * x0 + 2.0 * mt * t * cx + t * t * x1
        py1 = mt * mt * y0 + 2.0 * mt * t * cy + t * t * y1
        gfx.line(px0, py0, px1, py1, sw, col)
        px0 = px1
        py0 = py1
        k += 1


def draw_one_object(i: int) -> None:
    tp = obj_type[i]
    sx = doc_to_scr_x(obj_x[i])
    sy = doc_to_scr_y(obj_y[i])
    sw = max(1.0, obj_w[i] * cam_zoom)
    sh = max(1.0, obj_h[i] * cam_zoom)
    fl = obj_fill[i]
    st = obj_stroke[i]
    st_w = clamp_f(obj_sw[i] * cam_zoom, 1.0, 24.0)

    if tp == T_RECT:
        draw_rrect_vec(sx, sy, sw, sh, obj_r[i] * cam_zoom, fl, st, st_w)
    elif tp == T_ELLIPSE:
        draw_ellipse_vec(sx, sy, sw, sh, fl, st, st_w)
    elif tp == T_LINE:
        sx1 = doc_to_scr_x(obj_x[i] + obj_w[i])
        sy1 = doc_to_scr_y(obj_y[i] + obj_h[i])
        col_l = st if st >= 0 else fl
        if col_l >= 0:
            draw_line_arrow(sx, sy, sx1, sy1, obj_p1[i], col_l, st_w)
    elif tp == T_POLY:
        draw_poly_vec(sx, sy, sw, sh, obj_p1[i], obj_p2[i], obj_r[i], fl, st, st_w)
    elif tp == T_CURVE:
        pst = obj_p1[i]
        pcn = obj_p2[i]
        col_c = st if st >= 0 else fl
        if col_c >= 0 and pcn >= 3:
            j = 0
            while j + 2 < pcn:
                ax0 = doc_to_scr_x(pt_x[pst + j])
                ay0 = doc_to_scr_y(pt_y[pst + j])
                cx0 = doc_to_scr_x(pt_x[pst + j + 1])
                cy0 = doc_to_scr_y(pt_y[pst + j + 1])
                ax1 = doc_to_scr_x(pt_x[pst + j + 2])
                ay1 = doc_to_scr_y(pt_y[pst + j + 2])
                draw_quad_bez(ax0, ay0, cx0, cy0, ax1, ay1, st_w, col_c)
                j += 2
    elif tp == T_FREE:
        pst = obj_p1[i]
        pcn = obj_p2[i]
        col_f = st if st >= 0 else fl
        if col_f >= 0 and pcn >= 2:
            j = 0
            while j + 1 < pcn:
                gfx.line(
                    doc_to_scr_x(pt_x[pst + j]),
                    doc_to_scr_y(pt_y[pst + j]),
                    doc_to_scr_x(pt_x[pst + j + 1]),
                    doc_to_scr_y(pt_y[pst + j + 1]),
                    st_w,
                    col_f,
                )
                j += 1
    elif tp == T_TEXT:
        col_t = fl if fl >= 0 else st
        if col_t >= 0:
            gfx.text(sx, sy, clamp_f(obj_r[i] * cam_zoom, 6.0, 64.0), col_t, obj_txt[i], 0)


def draw_tool_glyph(t: int, x: float, y: float, col: int) -> None:
    if t == TL_SEL:
        gfx.tri(x + 5.0, y + 3.0, x + 5.0, y + 14.0, x + 12.0, y + 10.0, col)
        gfx.line(x + 9.0, y + 11.0, x + 12.0, y + 16.0, 1.4, col)
    elif t == TL_RECT:
        gfx.box(x + 4.0, y + 5.0, 14.0, 10.0, 1.3, col)
    elif t == TL_ELLIPSE:
        gfx.ring(x + 11.0, y + 10.0, 5.5, 1.3, col)
    elif t == TL_LINE:
        gfx.line(x + 5.0, y + 14.0, x + 16.0, y + 5.0, 1.4, col)
        gfx.line(x + 12.0, y + 5.0, x + 16.0, y + 5.0, 1.3, col)
        gfx.line(x + 16.0, y + 5.0, x + 16.0, y + 9.0, 1.3, col)
    elif t == TL_POLY:
        draw_poly_vec(x + 5.0, y + 4.0, 12.0, 12.0, 5, 1, 0.0, -1, col, 1.2)
    elif t == TL_PEN:
        gfx.line(x + 5.0, y + 14.0, x + 11.0, y + 4.0, 1.3, col)
        gfx.line(x + 11.0, y + 4.0, x + 17.0, y + 14.0, 1.3, col)
        gfx.circle(x + 11.0, y + 4.0, 1.8, col)
    elif t == TL_FREE:
        gfx.line(x + 4.0, y + 13.0, x + 9.0, y + 6.0, 1.4, col)
        gfx.line(x + 9.0, y + 6.0, x + 13.0, y + 13.0, 1.4, col)
        gfx.line(x + 13.0, y + 13.0, x + 17.0, y + 7.0, 1.4, col)
    elif t == TL_TEXT:
        gfx.text(x + 7.0, y + 5.0, 11.0, col, "T", 0)
    elif t == TL_DROP:
        gfx.line(x + 6.0, y + 14.0, x + 14.0, y + 6.0, 1.5, col)
        gfx.circle(x + 15.0, y + 5.0, 2.2, col)
    elif t == TL_HAND:
        gfx.box(x + 6.0, y + 8.0, 10.0, 7.0, 1.2, col)
        gfx.line(x + 8.0, y + 4.0, x + 8.0, y + 8.0, 1.2, col)
        gfx.line(x + 11.0, y + 3.0, x + 11.0, y + 8.0, 1.2, col)
        gfx.line(x + 14.0, y + 5.0, x + 14.0, y + 8.0, 1.2, col)


def draw() -> None:
    global insp_open, insp_tab, grid_on, snap_on, cam_zoom_tgt, new_confirm_t
    global fill_on, stroke_on, swatch_target, active_fill, active_stroke, active_sw
    global def_r, def_sides, def_star, def_rot, def_arrow, def_font_sz
    global art_w, art_h, art_bg, layer_scroll, need_redraw, prompt_idx

    w = sys.w
    h = sys.h
    col_bg = ui.color("bg")
    col_surf = ui.color("surface")
    col_card = ui.color("card")
    col_txt = ui.color("text")
    col_mut = ui.color("muted")
    col_acc = ui.color("accent")
    col_acct = ui.color("accent_text")
    col_brd = ui.color("border")

    gfx.clear(col_bg)

    cvx = get_cv_x()
    cvy = get_cv_y()
    cvw = get_cv_w()
    cvh = get_cv_h()

    # 1. Artboard + Grid + Shapes + Overlays (drawn first; chrome painted cleanly over edges)
    ax = doc_to_scr_x(0.0)
    ay = doc_to_scr_y(0.0)
    aw = art_w * cam_zoom
    ah = art_h * cam_zoom
    gfx.rect(ax + 3.0, ay + 3.0, aw, ah, 0x090B10)
    gfx.rect(ax, ay, aw, ah, art_bg)

    if grid_on == 1:
        gstep = GRID_STEP * (2.0 if cam_zoom < 0.6 else 1.0)
        gcol = 0x334155 if art_bg < 0x808080 else 0xE2E8F0
        gx = gstep
        while gx < art_w:
            sx_g = doc_to_scr_x(gx)
            if cvx <= sx_g <= cvx + cvw:
                gfx.line(sx_g, ay, sx_g, ay + ah, 1.0, gcol)
            gx += gstep
        gy = gstep
        while gy < art_h:
            sy_g = doc_to_scr_y(gy)
            if cvy <= sy_g <= cvy + cvh:
                gfx.line(ax, sy_g, ax + aw, sy_g, 1.0, gcol)
            gy += gstep

    gfx.box(ax, ay, aw, ah, 1.0, col_brd)

    # Render visible objects in Z-order
    i = 0
    while i < obj_cnt:
        if obj_vis[i] == 1:
            draw_one_object(i)
        i += 1

    # Active creation previews
    if drag_mode == 5 and cur_tool != TL_PEN:
        sx0 = doc_to_scr_x(min(drag_sx, drag_cx))
        sy0 = doc_to_scr_y(min(drag_sy, drag_cy))
        sw0 = max(2.0, abs(drag_cx - drag_sx) * cam_zoom)
        sh0 = max(2.0, abs(drag_cy - drag_sy) * cam_zoom)
        fl = active_fill if fill_on == 1 else -1
        st = active_stroke if stroke_on == 1 else -1
        st_w = clamp_f(active_sw * cam_zoom, 1.0, 24.0)
        if cur_tool == TL_RECT:
            draw_rrect_vec(sx0, sy0, sw0, sh0, def_r * cam_zoom, fl, st, st_w)
        elif cur_tool == TL_ELLIPSE:
            draw_ellipse_vec(sx0, sy0, sw0, sh0, fl, st, st_w)
        elif cur_tool == TL_LINE:
            draw_line_arrow(
                doc_to_scr_x(drag_sx),
                doc_to_scr_y(drag_sy),
                doc_to_scr_x(drag_cx),
                doc_to_scr_y(drag_cy),
                def_arrow,
                st if st >= 0 else active_fill,
                st_w,
            )
        elif cur_tool == TL_POLY:
            draw_poly_vec(sx0, sy0, sw0, sh0, def_sides, def_star, def_rot, fl, st, st_w)
    elif drag_mode == 6 and free_cnt >= 2:
        col_f = active_stroke if stroke_on == 1 else active_fill
        j = 0
        while j + 1 < free_cnt:
            gfx.line(
                doc_to_scr_x(free_x[j]),
                doc_to_scr_y(free_y[j]),
                doc_to_scr_x(free_x[j + 1]),
                doc_to_scr_y(free_y[j + 1]),
                clamp_f(active_sw * cam_zoom, 1.0, 24.0),
                col_f,
            )
            j += 1

    # Active Pen curve preview
    if cur_tool == TL_PEN and pen_cnt > 0:
        col_p = active_stroke if stroke_on == 1 else active_fill
        j = 0
        while j + 2 < pen_cnt:
            ax0 = doc_to_scr_x(pen_x[j])
            ay0 = doc_to_scr_y(pen_y[j])
            cx0 = doc_to_scr_x(pen_x[j + 1])
            cy0 = doc_to_scr_y(pen_y[j + 1])
            ax1 = doc_to_scr_x(pen_x[j + 2])
            ay1 = doc_to_scr_y(pen_y[j + 2])
            draw_quad_bez(ax0, ay0, cx0, cy0, ax1, ay1, clamp_f(active_sw * cam_zoom, 1.0, 24.0), col_p)
            gfx.line(ax0, ay0, cx0, cy0, 1.0, col_acc)
            gfx.circle(cx0, cy0, 2.5, col_acc)
            j += 2
        if pen_cnt >= 1:
            lx = doc_to_scr_x(pen_x[pen_cnt - 1])
            ly = doc_to_scr_y(pen_y[pen_cnt - 1])
            if cvx <= inp.mx < cvx + cvw and cvy <= inp.my < cvy + cvh:
                gfx.line(lx, ly, inp.mx, inp.my, 1.0, col_mut)
        j = 0
        while j < pen_cnt:
            if (j % 2) == 0:
                gfx.rect(doc_to_scr_x(pen_x[j]) - 3.0, doc_to_scr_y(pen_y[j]) - 3.0, 6.0, 6.0, col_acc)
            j += 2

    # Alignment center guides while dragging
    if drag_mode == 2:
        if guide_cx == 1:
            gcx = doc_to_scr_x(art_w * 0.5)
            gfx.line(gcx, cvy, gcx, cvy + cvh, 1.0, col_acc)
        if guide_cy == 1:
            gcy = doc_to_scr_y(art_h * 0.5)
            gfx.line(cvx, gcy, cvx + cvw, gcy, 1.0, col_acc)

    # Marquee selection box
    if drag_mode == 4:
        mx0 = doc_to_scr_x(min(drag_sx, drag_cx))
        my0 = doc_to_scr_y(min(drag_sy, drag_cy))
        mw0 = max(2.0, abs(drag_cx - drag_sx) * cam_zoom)
        mh0 = max(2.0, abs(drag_cy - drag_sy) * cam_zoom)
        gfx.box(mx0, my0, mw0, mh0, 1.0, col_acc)

    # Selection frame + 8 resize handles + Curve control handles
    if get_sel_bbox() == 1:
        sx0 = doc_to_scr_x(sel_bx)
        sy0 = doc_to_scr_y(sel_by)
        sx1 = doc_to_scr_x(sel_bx + sel_bw)
        sy1 = doc_to_scr_y(sel_by + sel_bh)
        xm = (sx0 + sx1) * 0.5
        ym = (sy0 + sy1) * 0.5
        gfx.box(sx0, sy0, max(2.0, sx1 - sx0), max(2.0, sy1 - sy0), 1.0, col_acc)
        # 8 handle squares
        gfx.rect(sx0 - 3.0, sy0 - 3.0, 6.0, 6.0, 0xFFFFFF)
        gfx.box(sx0 - 3.0, sy0 - 3.0, 6.0, 6.0, 1.0, col_acc)
        gfx.rect(xm - 2.5, sy0 - 2.5, 5.0, 5.0, 0xFFFFFF)
        gfx.box(xm - 2.5, sy0 - 2.5, 5.0, 5.0, 1.0, col_acc)
        gfx.rect(sx1 - 3.0, sy0 - 3.0, 6.0, 6.0, 0xFFFFFF)
        gfx.box(sx1 - 3.0, sy0 - 3.0, 6.0, 6.0, 1.0, col_acc)
        gfx.rect(sx1 - 2.5, ym - 2.5, 5.0, 5.0, 0xFFFFFF)
        gfx.box(sx1 - 2.5, ym - 2.5, 5.0, 5.0, 1.0, col_acc)
        gfx.rect(sx1 - 3.0, sy1 - 3.0, 6.0, 6.0, 0xFFFFFF)
        gfx.box(sx1 - 3.0, sy1 - 3.0, 6.0, 6.0, 1.0, col_acc)
        gfx.rect(xm - 2.5, sy1 - 2.5, 5.0, 5.0, 0xFFFFFF)
        gfx.box(xm - 2.5, sy1 - 2.5, 5.0, 5.0, 1.0, col_acc)
        gfx.rect(sx0 - 3.0, sy1 - 3.0, 6.0, 6.0, 0xFFFFFF)
        gfx.box(sx0 - 3.0, sy1 - 3.0, 6.0, 6.0, 1.0, col_acc)
        gfx.rect(sx0 - 2.5, ym - 2.5, 5.0, 5.0, 0xFFFFFF)
        gfx.box(sx0 - 2.5, ym - 2.5, 5.0, 5.0, 1.0, col_acc)

        if count_selected() == 1:
            si = first_selected()
            if si >= 0 and obj_type[si] == T_CURVE and obj_lock[si] == 0:
                pst = obj_p1[si]
                pcn = obj_p2[si]
                j = 0
                while j + 2 < pcn:
                    ax0 = doc_to_scr_x(pt_x[pst + j])
                    ay0 = doc_to_scr_y(pt_y[pst + j])
                    cx0 = doc_to_scr_x(pt_x[pst + j + 1])
                    cy0 = doc_to_scr_y(pt_y[pst + j + 1])
                    ax1 = doc_to_scr_x(pt_x[pst + j + 2])
                    ay1 = doc_to_scr_y(pt_y[pst + j + 2])
                    gfx.line(ax0, ay0, cx0, cy0, 1.0, col_acc)
                    gfx.line(cx0, cy0, ax1, ay1, 1.0, col_acc)
                    gfx.circle(cx0, cy0, 3.0, col_acc)
                    gfx.rect(ax0 - 2.5, ay0 - 2.5, 5.0, 5.0, 0xFFFFFF)
                    gfx.box(ax0 - 2.5, ay0 - 2.5, 5.0, 5.0, 1.0, col_acc)
                    j += 2
                if pcn >= 1:
                    lx = doc_to_scr_x(pt_x[pst + pcn - 1])
                    ly = doc_to_scr_y(pt_y[pst + pcn - 1])
                    gfx.rect(lx - 2.5, ly - 2.5, 5.0, 5.0, 0xFFFFFF)
                    gfx.box(lx - 2.5, ly - 2.5, 5.0, 5.0, 1.0, col_acc)

    # 2. Left Tool Rail (with smoothly sliding active accent pill)
    gfx.rect(0.0, 24.0, 28.0, max(1.0, h - 42.0), col_surf)
    gfx.line(28.0, 24.0, 28.0, h - 18.0, 1.0, col_brd)
    gfx.rect(3.0, tool_ind_y, 22.0, 20.0, col_acc)
    t_idx = 0
    while t_idx < TOOL_CNT:
        ty = 26.0 + t_idx * 22.0
        if ty + 20.0 <= h - 18.0:
            if ui.hit(3.0, ty, 22.0, 20.0) == 1:
                if inp.mclick == 1:
                    select_tool(t_idx)
                elif t_idx != cur_tool:
                    gfx.box(3.0, ty, 22.0, 20.0, 1.0, col_brd)
            g_col = col_acct if t_idx == cur_tool else col_txt
            draw_tool_glyph(t_idx, 3.0, ty, g_col)
        t_idx += 1

    # 3. Right Inspector (Props / Layers with smooth tab pill)
    insp_w = get_insp_w()
    if insp_w > 0.0:
        ix = w - insp_w
        gfx.rect(ix, 24.0, insp_w, max(1.0, h - 42.0), col_surf)
        gfx.line(ix, 24.0, ix, h - 18.0, 1.0, col_brd)

        tw = (insp_w - 10.0) * 0.5
        gfx.rect(ix + 4.0, 27.0, insp_w - 8.0, 17.0, col_card)
        gfx.rect(ix + 5.0 + tab_ind_x * tw, 28.0, tw, 15.0, col_acc)
        if ui.hit(ix + 4.0, 27.0, tw, 17.0) == 1 and inp.mclick == 1:
            insp_tab = 0
            need_redraw = 1
        if ui.hit(ix + 5.0 + tw, 27.0, tw, 17.0) == 1 and inp.mclick == 1:
            insp_tab = 1
            need_redraw = 1
        gfx.text(ix + 10.0, 31.0, 9.0, col_acct if insp_tab == 0 else col_txt, "Props", 1)
        gfx.text(ix + 10.0 + tw, 31.0, 9.0, col_acct if insp_tab == 1 else col_txt, "Layers", 1)

        if insp_tab == 0:
            # Props tab
            bw2 = floor((insp_w - 12.0) * 0.5)
            py = 49.0
            if ui.button(ix + 4.0, py, bw2, 16.0, "Fill" if fill_on == 1 else "NoFill", fill_on) == 1:
                fill_on = 0 if fill_on == 1 else 1
                apply_prop_to_sel(0, active_fill if fill_on == 1 else -1)
            if ui.button(ix + 8.0 + bw2, py, bw2, 16.0, "Strk" if stroke_on == 1 else "NoStrk", stroke_on) == 1:
                stroke_on = 0 if stroke_on == 1 else 1
                apply_prop_to_sel(1, active_stroke if stroke_on == 1 else -1)
            py += 20.0

            if ui.button(ix + 4.0, py, bw2, 15.0, "Set:Fill", 1 if swatch_target == 0 else 0) == 1:
                swatch_target = 0
                need_redraw = 1
            if ui.button(ix + 8.0 + bw2, py, bw2, 15.0, "Set:Strk", 1 if swatch_target == 1 else 0) == 1:
                swatch_target = 1
                need_redraw = 1
            py += 19.0

            # 12 color swatches (2 rows x 6 cols)
            sw_cell = floor((insp_w - 13.0) / 6.0)
            ci = 0
            while ci < 12:
                col_idx = ci % 6
                row_idx = ci // 6
                sx_c = ix + 4.0 + col_idx * (sw_cell + 1.0)
                sy_c = py + row_idx * 15.0
                scol = PAL[ci]
                gfx.rect(sx_c, sy_c, sw_cell, 13.0, scol)
                cur_c = active_fill if swatch_target == 0 else active_stroke
                if scol == cur_c:
                    gfx.box(sx_c, sy_c, sw_cell, 13.0, 1.5, col_acc)
                else:
                    gfx.box(sx_c, sy_c, sw_cell, 13.0, 1.0, col_brd)
                if ui.hit(sx_c, sy_c, sw_cell, 13.0) == 1 and inp.mclick == 1:
                    if swatch_target == 0:
                        active_fill = scol
                        fill_on = 1
                        apply_prop_to_sel(0, scol)
                    else:
                        active_stroke = scol
                        stroke_on = 1
                        apply_prop_to_sel(1, scol)
                ci += 1
            py += 34.0

            # Stroke width -/+
            gfx.text(ix + 5.0, py + 3.0, 9.0, col_mut, f"SW:{active_sw:.0f}", 1)
            if ui.button(ix + insp_w - 46.0, py, 20.0, 15.0, "-", 0) == 1:
                active_sw = clamp_f(active_sw - 1.0, 1.0, 12.0)
                apply_prop_to_sel(2, 0)
            if ui.button(ix + insp_w - 24.0, py, 20.0, 15.0, "+", 0) == 1:
                active_sw = clamp_f(active_sw + 1.0, 1.0, 12.0)
                apply_prop_to_sel(2, 0)
            py += 19.0

            si = first_selected()
            if si >= 0:
                gfx.line(ix + 4.0, py, ix + insp_w - 4.0, py, 1.0, col_brd)
                py += 4.0
                gfx.text(ix + 5.0, py + 2.0, 9.0, col_txt, f"X:{obj_x[si]:.0f}", 1)
                if ui.button(ix + insp_w - 40.0, py, 16.0, 13.0, "-", 0) == 1 and obj_lock[si] == 0:
                    translate_obj(si, -5.0, 0.0)
                    push_history()
                    need_redraw = 1
                if ui.button(ix + insp_w - 22.0, py, 16.0, 13.0, "+", 0) == 1 and obj_lock[si] == 0:
                    translate_obj(si, 5.0, 0.0)
                    push_history()
                    need_redraw = 1
                py += 14.0
                gfx.text(ix + 5.0, py + 2.0, 9.0, col_txt, f"Y:{obj_y[si]:.0f}", 1)
                if ui.button(ix + insp_w - 40.0, py, 16.0, 13.0, "-", 0) == 1 and obj_lock[si] == 0:
                    translate_obj(si, 0.0, -5.0)
                    push_history()
                    need_redraw = 1
                if ui.button(ix + insp_w - 22.0, py, 16.0, 13.0, "+", 0) == 1 and obj_lock[si] == 0:
                    translate_obj(si, 0.0, 5.0)
                    push_history()
                    need_redraw = 1
                py += 14.0
                gfx.text(ix + 5.0, py + 2.0, 9.0, col_txt, f"W:{obj_w[si]:.0f}", 1)
                if ui.button(ix + insp_w - 40.0, py, 16.0, 13.0, "-", 0) == 1 and obj_lock[si] == 0 and obj_type[si] != T_TEXT:
                    obj_w[si] = obj_w[si] - 5.0 if obj_type[si] == T_LINE else max(4.0, obj_w[si] - 5.0)
                    push_history()
                    need_redraw = 1
                if ui.button(ix + insp_w - 22.0, py, 16.0, 13.0, "+", 0) == 1 and obj_lock[si] == 0 and obj_type[si] != T_TEXT:
                    obj_w[si] += 5.0
                    push_history()
                    need_redraw = 1
                py += 14.0
                gfx.text(ix + 5.0, py + 2.0, 9.0, col_txt, f"H:{obj_h[si]:.0f}", 1)
                if ui.button(ix + insp_w - 40.0, py, 16.0, 13.0, "-", 0) == 1 and obj_lock[si] == 0 and obj_type[si] != T_TEXT:
                    obj_h[si] = obj_h[si] - 5.0 if obj_type[si] == T_LINE else max(4.0, obj_h[si] - 5.0)
                    push_history()
                    need_redraw = 1
                if ui.button(ix + insp_w - 22.0, py, 16.0, 13.0, "+", 0) == 1 and obj_lock[si] == 0 and obj_type[si] != T_TEXT:
                    obj_h[si] += 5.0
                    push_history()
                    need_redraw = 1
                py += 15.0

                stp = obj_type[si]
                if stp == T_RECT:
                    gfx.text(ix + 5.0, py + 3.0, 9.0, col_mut, f"Rad:{obj_r[si]:.0f}", 1)
                    if ui.button(ix + insp_w - 46.0, py, 20.0, 15.0, "-", 0) == 1:
                        obj_r[si] = clamp_f(obj_r[si] - 2.0, 0.0, 48.0)
                        def_r = obj_r[si]
                        push_history()
                        need_redraw = 1
                    if ui.button(ix + insp_w - 24.0, py, 20.0, 15.0, "+", 0) == 1:
                        obj_r[si] = clamp_f(obj_r[si] + 2.0, 0.0, 48.0)
                        def_r = obj_r[si]
                        push_history()
                        need_redraw = 1
                    py += 18.0
                elif stp == T_POLY:
                    gfx.text(ix + 5.0, py + 3.0, 9.0, col_mut, f"Pts:{obj_p1[si]}", 1)
                    if ui.button(ix + insp_w - 46.0, py, 20.0, 15.0, "-", 0) == 1:
                        obj_p1[si] = clamp_i(obj_p1[si] - 1, 3, 12)
                        def_sides = obj_p1[si]
                        push_history()
                        need_redraw = 1
                    if ui.button(ix + insp_w - 24.0, py, 20.0, 15.0, "+", 0) == 1:
                        obj_p1[si] = clamp_i(obj_p1[si] + 1, 3, 12)
                        def_sides = obj_p1[si]
                        push_history()
                        need_redraw = 1
                    py += 17.0
                    if ui.button(ix + 4.0, py, bw2, 15.0, "Star" if obj_p2[si] == 1 else "Poly", obj_p2[si]) == 1:
                        obj_p2[si] = 0 if obj_p2[si] == 1 else 1
                        def_star = obj_p2[si]
                        push_history()
                        need_redraw = 1
                    if ui.button(ix + 8.0 + bw2, py, bw2, 15.0, f"R+15", 0) == 1:
                        obj_r[si] = (obj_r[si] + 15.0) % 360.0
                        def_rot = obj_r[si]
                        push_history()
                        need_redraw = 1
                    py += 18.0
                elif stp == T_LINE:
                    if ui.button(ix + 4.0, py, bw2, 16.0, "Arrow" if obj_p1[si] == 1 else "NoArr", obj_p1[si]) == 1:
                        obj_p1[si] = 0 if obj_p1[si] == 1 else 1
                        def_arrow = obj_p1[si]
                        push_history()
                        need_redraw = 1
                    py += 18.0
                elif stp == T_TEXT:
                    gfx.text(ix + 5.0, py + 3.0, 9.0, col_mut, f"Sz:{obj_r[si]:.0f}", 1)
                    if ui.button(ix + insp_w - 46.0, py, 20.0, 15.0, "-", 0) == 1:
                        obj_r[si] = clamp_f(obj_r[si] - 2.0, 8.0, 36.0)
                        def_font_sz = obj_r[si]
                        update_text_bbox(si)
                        push_history()
                        need_redraw = 1
                    if ui.button(ix + insp_w - 24.0, py, 20.0, 15.0, "+", 0) == 1:
                        obj_r[si] = clamp_f(obj_r[si] + 2.0, 8.0, 36.0)
                        def_font_sz = obj_r[si]
                        update_text_bbox(si)
                        push_history()
                        need_redraw = 1
                    py += 17.0
                    if py + 16.0 <= h - 18.0 and ui.button(ix + 4.0, py, bw2, 16.0, "EditTxt", 0) == 1:
                        prompt_idx = si
                        start_prompt(4, obj_txt[si])
                    py += 18.0

                # Align & Flip buttons
                if py + 36.0 <= h - 18.0:
                    abw = floor((insp_w - 13.0) / 6.0)
                    if ui.button(ix + 4.0, py, abw, 15.0, "L", 0) == 1:
                        align_selected(0)
                    if ui.button(ix + 4.0 + (abw + 1.0), py, abw, 15.0, "C", 0) == 1:
                        align_selected(1)
                    if ui.button(ix + 4.0 + (abw + 1.0) * 2.0, py, abw, 15.0, "R", 0) == 1:
                        align_selected(2)
                    if ui.button(ix + 4.0 + (abw + 1.0) * 3.0, py, abw, 15.0, "T", 0) == 1:
                        align_selected(3)
                    if ui.button(ix + 4.0 + (abw + 1.0) * 4.0, py, abw, 15.0, "M", 0) == 1:
                        align_selected(4)
                    if ui.button(ix + 4.0 + (abw + 1.0) * 5.0, py, abw, 15.0, "B", 0) == 1:
                        align_selected(5)
                    py += 18.0
                    if ui.button(ix + 4.0, py, bw2, 15.0, "Flip H", 0) == 1:
                        flip_selected(1)
                    if ui.button(ix + 8.0 + bw2, py, bw2, 15.0, "Flip V", 0) == 1:
                        flip_selected(0)
            else:
                # Artboard properties when nothing selected
                gfx.line(ix + 4.0, py, ix + insp_w - 4.0, py, 1.0, col_brd)
                py += 5.0
                gfx.text(ix + 5.0, py, 9.0, col_txt, "Artboard", 1)
                py += 13.0
                gfx.text(ix + 5.0, py + 3.0, 9.0, col_mut, f"W:{art_w:.0f}", 1)
                if ui.button(ix + insp_w - 46.0, py, 20.0, 15.0, "-", 0) == 1:
                    art_w = clamp_f(art_w - 20.0, 120.0, 640.0)
                    push_history()
                    need_redraw = 1
                if ui.button(ix + insp_w - 24.0, py, 20.0, 15.0, "+", 0) == 1:
                    art_w = clamp_f(art_w + 20.0, 120.0, 640.0)
                    push_history()
                    need_redraw = 1
                py += 18.0
                gfx.text(ix + 5.0, py + 3.0, 9.0, col_mut, f"H:{art_h:.0f}", 1)
                if ui.button(ix + insp_w - 46.0, py, 20.0, 15.0, "-", 0) == 1:
                    art_h = clamp_f(art_h - 20.0, 100.0, 480.0)
                    push_history()
                    need_redraw = 1
                if ui.button(ix + insp_w - 24.0, py, 20.0, 15.0, "+", 0) == 1:
                    art_h = clamp_f(art_h + 20.0, 100.0, 480.0)
                    push_history()
                    need_redraw = 1
                py += 19.0
                if py + 16.0 <= h - 18.0 and ui.button(ix + 4.0, py, bw2, 16.0, "Art BG", 0) == 1:
                    if art_bg == 0xFFFFFF:
                        art_bg = 0x1E293B
                    elif art_bg == 0x1E293B:
                        art_bg = 0x0F172A
                    else:
                        art_bg = 0xFFFFFF
                    push_history()
                    need_redraw = 1
        else:
            # Layers tab
            lbw = floor((insp_w - 12.0) / 5.0)
            if ui.button(ix + 4.0, 48.0, lbw, 15.0, "Up", 0) == 1:
                move_layer(0)
            if ui.button(ix + 5.0 + lbw, 48.0, lbw, 15.0, "Dn", 0) == 1:
                move_layer(1)
            if ui.button(ix + 6.0 + lbw * 2.0, 48.0, lbw, 15.0, "Top", 0) == 1:
                move_layer(2)
            if ui.button(ix + 7.0 + lbw * 3.0, 48.0, lbw, 15.0, "Bot", 0) == 1:
                move_layer(3)
            if ui.button(ix + 8.0 + lbw * 4.0, 48.0, lbw, 15.0, "Del", 0) == 1:
                delete_selected()

            ly0 = 67.0
            list_h = max(18.0, h - 18.0 - ly0)
            max_lscr = max(0.0, obj_cnt * 18.0 - list_h)
            if inp.mwheel != 0 and inp.mx >= ix and inp.my >= ly0 and inp.my < h - 18.0:
                layer_scroll = clamp_f(layer_scroll - inp.mwheel * 18.0, 0.0, max_lscr)
            layer_scroll = clamp_f(layer_scroll, 0.0, max_lscr)

            row_idx = 0
            oi = obj_cnt - 1
            while oi >= 0:
                ry = ly0 + row_idx * 18.0 - layer_scroll
                if ry >= ly0 - 2.0 and ry + 16.0 <= h - 18.0:
                    sel = obj_sel[oi]
                    gfx.rect(ix + 4.0, ry, insp_w - 8.0, 16.0, col_acc if sel == 1 else col_card)
                    sw_c = obj_fill[oi] if obj_fill[oi] >= 0 else obj_stroke[oi]
                    if sw_c < 0:
                        sw_c = col_mut
                    gfx.rect(ix + 7.0, ry + 4.0, 8.0, 8.0, sw_c)
                    tp_l = obj_type[oi]
                    lbl = "Rect"
                    if tp_l == T_ELLIPSE:
                        lbl = "Ellip"
                    elif tp_l == T_LINE:
                        lbl = "Line"
                    elif tp_l == T_POLY:
                        lbl = "Star" if obj_p2[oi] == 1 else "Poly"
                    elif tp_l == T_CURVE:
                        lbl = "Curve"
                    elif tp_l == T_FREE:
                        lbl = "Free"
                    elif tp_l == T_TEXT:
                        lbl = "Text"
                    t_c = col_acct if sel == 1 else col_txt
                    gfx.text(ix + 18.0, ry + 4.0, 9.0, t_c, f"{lbl}#{oi + 1}", 1)

                    ex = ix + insp_w - 36.0
                    lx_b = ix + insp_w - 20.0
                    if ui.button(ex, ry + 1.0, 15.0, 14.0, "E" if obj_vis[oi] == 1 else "-", obj_vis[oi]) == 1:
                        obj_vis[oi] = 0 if obj_vis[oi] == 1 else 1
                        push_history()
                        need_redraw = 1
                    elif ui.button(lx_b, ry + 1.0, 15.0, 14.0, "L" if obj_lock[oi] == 1 else ".", obj_lock[oi]) == 1:
                        obj_lock[oi] = 0 if obj_lock[oi] == 1 else 1
                        push_history()
                        need_redraw = 1
                    elif ui.hit(ix + 4.0, ry, insp_w - 42.0, 16.0) == 1 and (inp.mclick == 1 or inp.mshift == 1):
                        if inp.mshift == 1 or inp.shift == 1:
                            obj_sel[oi] = 0 if obj_sel[oi] == 1 else 1
                        else:
                            select_only(oi)
                        need_redraw = 1
                row_idx += 1
                oi -= 1

    # 4. Top Toolbar (compact fixed buttons, safe under ui_scale 75%)
    gfx.rect(0.0, 0.0, w, 24.0, col_surf)
    gfx.line(0.0, 24.0, w, 24.0, 1.0, col_brd)

    tx = 4.0
    new_lbl = "Sure?" if new_confirm_t > 0.0 else "New"
    if ui.button(tx, 3.0, 32.0, 18.0, new_lbl, 1 if new_confirm_t > 0.0 else 0) == 1:
        if modified == 1 and new_confirm_t <= 0.0:
            new_confirm_t = 3.0
            set_status("Click New again to discard", 3.0)
        else:
            new_confirm_t = 0.0
            new_document()
    tx += 35.0
    if ui.button(tx, 3.0, 34.0, 18.0, "Open", 0) == 1:
        start_prompt(1, doc_path if doc_path != "" else "/home/user/poster.vec")
    tx += 37.0
    if ui.button(tx, 3.0, 34.0, 18.0, "Save", 0) == 1:
        if doc_path != "":
            save_file(doc_path)
        else:
            start_prompt(2, "/home/user/drawing.vec")
    tx += 37.0
    if ui.button(tx, 3.0, 34.0, 18.0, "Undo", 0) == 1:
        do_undo()
    tx += 37.0
    if ui.button(tx, 3.0, 34.0, 18.0, "Redo", 0) == 1:
        do_redo()
    tx += 37.0
    if ui.button(tx, 3.0, 32.0, 18.0, "Grid", grid_on) == 1:
        grid_on = 0 if grid_on == 1 else 1
        need_redraw = 1
    tx += 35.0
    if ui.button(tx, 3.0, 34.0, 18.0, "Snap", snap_on) == 1:
        snap_on = 0 if snap_on == 1 else 1
        need_redraw = 1
    tx += 37.0

    if tx + 100.0 <= w - 28.0:
        if ui.button(tx, 3.0, 18.0, 18.0, "-", 0) == 1:
            cam_zoom_tgt = clamp_f(cam_zoom_tgt / 1.2, 0.25, 4.0)
            need_redraw = 1
        tx += 20.0
        zpct = round(cam_zoom_tgt * 100.0)
        if ui.button(tx, 3.0, 36.0, 18.0, f"{zpct}%", 0) == 1:
            cam_zoom_tgt = 1.0
            need_redraw = 1
        tx += 38.0
        if ui.button(tx, 3.0, 18.0, 18.0, "+", 0) == 1:
            cam_zoom_tgt = clamp_f(cam_zoom_tgt * 1.2, 0.25, 4.0)
            need_redraw = 1
        tx += 20.0
        if ui.button(tx, 3.0, 26.0, 18.0, "Fit", 0) == 1:
            fit_camera()

    if ui.button(w - 26.0, 3.0, 22.0, 18.0, ">>" if insp_open == 1 else "<<", 0) == 1:
        insp_open = 0 if insp_open == 1 else 1
        need_redraw = 1

    # 5. Inline Prompt Bar (Open / Save As / Text)
    if prompt_mode != 0:
        gfx.rect(28.0, 25.0, max(60.0, w - 28.0 - insp_w), 20.0, col_card)
        gfx.box(28.0, 25.0, max(60.0, w - 28.0 - insp_w), 20.0, 1.0, col_acc)
        plbl = "Open:"
        if prompt_mode == 2:
            plbl = "Save:"
        elif prompt_mode == 3 or prompt_mode == 4:
            plbl = "Text:"
        gfx.text(34.0, 31.0, 9.0, col_acc, plbl, 1)
        gfx.text(68.0, 31.0, 9.0, col_txt, prompt_buf, 1)
        cx_p = 68.0 + prompt_cur * 5.4
        gfx.line(cx_p, 29.0, cx_p, 41.0, 1.2, col_acc)

    # 6. Bottom Status Bar
    gfx.rect(0.0, h - 18.0, w, 18.0, col_surf)
    gfx.line(0.0, h - 18.0, w, h - 18.0, 1.0, col_brd)
    tnm = "Select(V)"
    if cur_tool == TL_RECT:
        tnm = "Rect(R)"
    elif cur_tool == TL_ELLIPSE:
        tnm = "Ellipse(O)"
    elif cur_tool == TL_LINE:
        tnm = "Line(L)"
    elif cur_tool == TL_POLY:
        tnm = "Poly/Star(P)"
    elif cur_tool == TL_PEN:
        tnm = "Pen(B)"
    elif cur_tool == TL_FREE:
        tnm = "Free(F)"
    elif cur_tool == TL_TEXT:
        tnm = "Text(T)"
    elif cur_tool == TL_DROP:
        tnm = "Drop(I)"
    elif cur_tool == TL_HAND:
        tnm = "Hand(H)"

    sel_n = count_selected()
    info = f"{tnm} | {cur_doc_x:.0f},{cur_doc_y:.0f} | Obj:{obj_cnt} Sel:{sel_n}"
    if status_msg != "":
        info = f"{status_msg} | {info}"
    st_max = max(12, floor((w - 12.0) / 5.4))
    gfx.text(6.0, h - 13.0, 9.0, col_mut, trim_str(info, st_max), 1)

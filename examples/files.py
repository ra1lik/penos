"""Graphical File Manager (Files) for PenOS v0.9.8 built on ui.* and vfs.*."""
# @pkg name=Files icon=files bin=/bin/files.ps
from penos import app, gfx, inp, sys, ui, vfs, abs, floor, min, max

app.window("Files", 384, 236)

# Pre-allocated lists (zero per-frame heap growth)
raw_names: list[str] = []
raw_types: list[str] = []
raw_sizes: list[int] = []

names: list[str] = []
types: list[str] = []
sizes: list[int] = []
exts: list[str] = []

cp_src_q: list[str] = []
cp_dst_q: list[str] = []

CHAR_ORD: str = " !#$%&'()*+,-./0123456789:;<=>?@[]^_`abcdefghijklmnopqrstuvwxyz{|}~"
SORT_NAMES: list[str] = ["Name", "Size", "Type"]
SORT_BTNS: list[str] = ["S:Name", "S:Size", "S:Type"]

cur_dir: str = "/home/user"
sel_idx: int = 0
sort_mode: int = 0
filter_text: str = ""

scroll_y: float = 0.0
scroll_target: float = 0.0
sb_drag: int = 0
sb_hover: int = 0
sb_off: float = 0.0
status_msg: str = ""
cut_path: str = ""
need_redraw: int = 1
pending_act: int = 0
pending_refresh: int = 0
list_anim: int = 0
list_anim_t: float = 1.0
anim_scale: float = 1.0
dir_loaded: int = 0

confirm_del_fp: str = ""
confirm_del_t: float = 0.0

prompt_mode: int = 0  # 0=off, 1=mkdir, 2=rename, 3=new_file, 4=filter
prompt_buf: str = ""
prompt_cur: int = 0
prompt_target: str = ""

click_t: float = -10.0
click_idx: int = -1
dbl_ms: int = 400

prev_w: float = 0.0
prev_h: float = 0.0
prev_foc: int = 1
prev_mx: float = -1.0
prev_my: float = -1.0


def clamp_float(val: float, lo: float, hi: float) -> float:
    if val < lo:
        return lo
    if val > hi:
        return hi
    return val


def row_offset_y(vis_row: int) -> float:
    if list_anim == 0 or anim_scale <= 0.01:
        return 0.0
    r_idx = vis_row if vis_row < 6 else 6
    t = clamp_float((list_anim_t - r_idx * 0.012) / 0.15, 0.0, 1.0)
    u = 1.0 - t
    return 7.0 * (u * u * u)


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


def get_ext(nm: str, tp: str) -> str:
    if tp != "f":
        return ""
    n = len(nm)
    i = n - 1
    while i > 0:
        if nm[i] == ".":
            return nm[i:]
        i -= 1
    return ""


def cmp_str(a: str, b: str) -> int:
    la = len(a)
    lb = len(b)
    m = la if la < lb else lb
    i = 0
    while i < m:
        ca = a[i]
        cb = b[i]
        if ca != cb:
            ia = CHAR_ORD.find(ca)
            ib = CHAR_ORD.find(cb)
            if ia < 0:
                ia = 200
            if ib < 0:
                ib = 200
            if ia < ib:
                return -1
            if ia > ib:
                return 1
        i += 1
    if la < lb:
        return -1
    if la > lb:
        return 1
    return 0


def item_greater(tp_a: str, sz_a: int, ex_a: str, nm_a: str, tp_b: str, sz_b: int, ex_b: str, nm_b: str) -> int:
    if tp_a != tp_b:
        return 1 if tp_a == "f" else 0
    if sort_mode == 1 and tp_a == "f":
        if sz_a != sz_b:
            return 1 if sz_a < sz_b else 0
    elif sort_mode == 2 and tp_a == "f":
        ce = cmp_str(ex_a, ex_b)
        if ce != 0:
            return 1 if ce > 0 else 0
    return 1 if cmp_str(nm_a, nm_b) > 0 else 0


def clear_del_confirm() -> None:
    global confirm_del_fp, confirm_del_t, status_msg, need_redraw
    if confirm_del_fp != "" or confirm_del_t > 0.0:
        confirm_del_fp = ""
        confirm_del_t = 0.0
        if status_msg == "Confirm Delete? Click again":
            status_msg = ""
        need_redraw = 1


def apply_view() -> None:
    global sel_idx, scroll_y, scroll_target, sb_drag, need_redraw
    clear_del_confirm()
    names.clear()
    types.clear()
    sizes.clear()
    exts.clear()

    if cur_dir != "/":
        names.append("..")
        types.append("up")
        sizes.append(0)
        exts.append("")

    raw_n = len(raw_names)
    for i in range(raw_n):
        rn: str = raw_names[i]
        if filter_text == "" or rn.find(filter_text) >= 0:
            rt = raw_types[i]
            names.append(rn)
            types.append(rt)
            sizes.append(raw_sizes[i])
            exts.append(get_ext(rn, rt))

    start_i = 1 if cur_dir != "/" else 0
    total_n = len(names)
    i = start_i + 1
    while i < total_n:
        k_nm = names[i]
        k_tp = types[i]
        k_sz = sizes[i]
        k_ex = exts[i]
        j = i - 1
        while j >= start_i and item_greater(types[j], sizes[j], exts[j], names[j], k_tp, k_sz, k_ex, k_nm) == 1:
            names[j + 1] = names[j]
            types[j + 1] = types[j]
            sizes[j + 1] = sizes[j]
            exts[j + 1] = exts[j]
            j -= 1
        names[j + 1] = k_nm
        types[j + 1] = k_tp
        sizes[j + 1] = k_sz
        exts[j + 1] = k_ex
        i += 1

    if len(names) > 0:
        if sel_idx >= len(names):
            sel_idx = len(names) - 1
        if sel_idx < 0:
            sel_idx = 0
    else:
        sel_idx = -1
    scroll_y = 0.0
    scroll_target = 0.0
    sb_drag = 0
    need_redraw = 1


def load_dir(path: str) -> None:
    global cur_dir, sel_idx, filter_text, prompt_mode, prompt_buf, prompt_cur
    global list_anim, list_anim_t, need_redraw
    old_dir = cur_dir
    if vfs.isdir(path) == 0:
        path = "/"
    cur_dir = path

    if cur_dir != old_dir:
        sel_idx = 0
        filter_text = ""
        if prompt_mode == 4:
            prompt_mode = 0
            prompt_buf = ""
            prompt_cur = 0

    raw = vfs.ls(cur_dir)
    raw_names.clear()
    raw_types.clear()
    raw_sizes.clear()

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
                        raw_names.append(ent[: le - 1])
                        raw_types.append("d")
                        raw_sizes.append(0)
                    else:
                        fp = join_path(cur_dir, ent)
                        raw_names.append(ent)
                        raw_types.append("f")
                        raw_sizes.append(vfs.size(fp))
                start = i + 1
            i += 1

    apply_view()

    if dir_loaded == 1 and cur_dir != old_dir and anim_scale > 0.01:
        list_anim = 1
        list_anim_t = 0.0
    else:
        list_anim = 0
        list_anim_t = 1.0
    need_redraw = 1


def cycle_sort() -> None:
    global sort_mode, status_msg, need_redraw
    sort_mode = (sort_mode + 1) % 3
    apply_view()
    status_msg = "Sort: " + SORT_NAMES[sort_mode]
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
    clear_del_confirm()
    if idx < 0 or idx >= len(names):
        return
    tp = types[idx]
    nm = names[idx]
    if tp == "up":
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
    if ends_with(nm, ".vec") == 1 and vfs.exists("/bin/vector.ps") == 1:
        sys.spawn("/bin/vector.ps", fp)
        status_msg = "Opened " + nm
        need_redraw = 1
        return
    sys.open_editor(fp)
    status_msg = "Edit " + nm
    need_redraw = 1


def base_name(path: str) -> str:
    n = len(path)
    i = n - 1
    while i >= 0 and path[i] != "/":
        i -= 1
    return path[i + 1 :]


def make_unique_dest(dir_path: str, fname: str) -> str:
    cand = join_path(dir_path, fname)
    if vfs.exists(cand) == 0:
        return cand
    n = len(fname)
    dot = -1
    i = n - 1
    while i > 0:
        if fname[i] == ".":
            dot = i
            break
        i -= 1
    if dot > 0:
        stem = fname[:dot]
        ext = fname[dot:]
    else:
        stem = fname
        ext = ""
    cand = join_path(dir_path, stem + "_copy" + ext)
    if vfs.exists(cand) == 0:
        return cand
    k = 2
    while k < 100:
        cand = join_path(dir_path, f"{stem}_copy{k}{ext}")
        if vfs.exists(cand) == 0:
            return cand
        k += 1
    return join_path(dir_path, stem + "_copy_new" + ext)


def is_same_or_descendant(src_dir: str, target_dir: str) -> int:
    if src_dir == target_dir or src_dir == "/":
        return 1
    pref = src_dir + "/"
    lp = len(pref)
    if len(target_dir) >= lp and target_dir[:lp] == pref:
        return 1
    return 0


def copy_dir_iter(src_root: str, dst_root: str) -> int:
    cp_src_q.clear()
    cp_dst_q.clear()
    vfs.mkdir(dst_root)
    if sys.err != 0:
        return 0
    cp_src_q.append(src_root)
    cp_dst_q.append(dst_root)
    q_idx = 0
    steps = 0
    while q_idx < len(cp_src_q):
        if steps >= 512:
            return 0
        steps += 1
        sd = cp_src_q[q_idx]
        dd = cp_dst_q[q_idx]
        q_idx += 1
        raw = vfs.ls(sd)
        if sys.err != 0:
            return 0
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
                            sub_nm = ent[: le - 1]
                            s_sub = join_path(sd, sub_nm)
                            d_sub = join_path(dd, sub_nm)
                            vfs.mkdir(d_sub)
                            if sys.err != 0:
                                return 0
                            cp_src_q.append(s_sub)
                            cp_dst_q.append(d_sub)
                        else:
                            s_file = join_path(sd, ent)
                            d_file = join_path(dd, ent)
                            vfs.cp(s_file, d_file)
                            if sys.err != 0:
                                return 0
                    start = i + 1
                i += 1
    return 1


def copy_selected_file() -> None:
    global cut_path, status_msg, need_redraw
    clear_del_confirm()
    if sel_idx < 0 or sel_idx >= len(names):
        return
    if types[sel_idx] == "up":
        fp = cur_dir
    else:
        fp = join_path(cur_dir, names[sel_idx])
    cut_path = ""
    sys.clip_set(fp)
    status_msg = "Copied: " + fp
    need_redraw = 1


def cut_selected_file() -> None:
    global cut_path, status_msg, need_redraw
    clear_del_confirm()
    if sel_idx < 0 or sel_idx >= len(names) or types[sel_idx] == "up":
        status_msg = "Select item to cut"
        need_redraw = 1
        return
    fp = join_path(cur_dir, names[sel_idx])
    if fp == "/":
        status_msg = "Cannot cut /"
        need_redraw = 1
        return
    cut_path = fp
    sys.clip_set(fp)
    status_msg = "Cut: " + fp
    need_redraw = 1


def paste_from_clipboard() -> None:
    global cut_path, status_msg, need_redraw
    clear_del_confirm()
    src = sys.clip_get()
    if src == "" or vfs.exists(src) == 0:
        status_msg = "Nothing to paste"
        need_redraw = 1
        return
    is_d = vfs.isdir(src)
    if is_d == 1 and is_same_or_descendant(src, cur_dir) == 1:
        status_msg = "Cannot paste dir into itself"
        need_redraw = 1
        return
    nm = base_name(src)
    if cut_path != "" and cut_path == src:
        if parent_dir(src) == cur_dir:
            cut_path = ""
            status_msg = "Already here"
            need_redraw = 1
            return
        dst = make_unique_dest(cur_dir, nm)
        vfs.rename(src, dst)
        if sys.err == 0:
            cut_path = ""
            sys.clip_set(dst)
            status_msg = "Moved: " + base_name(dst)
            load_dir(cur_dir)
        else:
            status_msg = "Move failed"
            need_redraw = 1
        return
    dst = make_unique_dest(cur_dir, nm)
    if is_d == 1:
        ok = copy_dir_iter(src, dst)
        if ok == 1:
            status_msg = "Pasted: " + base_name(dst)
            load_dir(cur_dir)
        else:
            status_msg = "Paste failed"
            need_redraw = 1
        return
    vfs.cp(src, dst)
    if sys.err == 0:
        status_msg = "Pasted: " + base_name(dst)
        load_dir(cur_dir)
    else:
        status_msg = "Paste failed"
        need_redraw = 1


def request_delete() -> None:
    global confirm_del_fp, confirm_del_t, status_msg, need_redraw
    if sel_idx < 0 or sel_idx >= len(names) or types[sel_idx] == "up":
        clear_del_confirm()
        status_msg = "Cannot delete .."
        need_redraw = 1
        return
    old_nm = names[sel_idx]
    old_fp = join_path(cur_dir, old_nm)
    if old_fp == "/":
        clear_del_confirm()
        status_msg = "Cannot delete /"
        need_redraw = 1
        return
    if confirm_del_t > 0.0 and confirm_del_fp == old_fp:
        confirm_del_fp = ""
        confirm_del_t = 0.0
        vfs.rm(old_fp)
        if sys.err == 0:
            status_msg = "Deleted: " + old_nm
            load_dir(cur_dir)
        else:
            status_msg = "Delete failed"
            need_redraw = 1
    else:
        confirm_del_fp = old_fp
        confirm_del_t = 3.0
        status_msg = "Confirm Delete? Click again"
        need_redraw = 1


def start_prompt(mode: int) -> None:
    global prompt_mode, prompt_buf, prompt_cur, prompt_target, status_msg, need_redraw
    clear_del_confirm()
    if mode == 2:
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
        prompt_target = old_fp
        prompt_buf = old_nm
        prompt_cur = len(old_nm)
    elif mode == 4:
        prompt_target = ""
        prompt_buf = filter_text
        prompt_cur = len(prompt_buf)
    else:
        prompt_target = ""
        prompt_buf = ""
        prompt_cur = 0
    prompt_mode = mode
    need_redraw = 1


def cancel_prompt() -> None:
    global prompt_mode, prompt_buf, prompt_cur, prompt_target, filter_text, status_msg, need_redraw
    was_filter = 1 if prompt_mode == 4 else 0
    prompt_mode = 0
    prompt_buf = ""
    prompt_cur = 0
    prompt_target = ""
    if was_filter == 1:
        filter_text = ""
        apply_view()
        if status_msg == "Filter cleared" or status_msg == "":
            status_msg = ""
    need_redraw = 1


def confirm_prompt() -> None:
    global prompt_mode, prompt_buf, prompt_cur, prompt_target, status_msg, need_redraw
    m = prompt_mode
    p = prompt_buf
    tgt = prompt_target
    if m == 4:
        prompt_mode = 0
        prompt_buf = ""
        prompt_cur = 0
        prompt_target = ""
        need_redraw = 1
        return
    prompt_mode = 0
    prompt_buf = ""
    prompt_cur = 0
    prompt_target = ""
    if p == "":
        need_redraw = 1
        return
    if m == 1:
        fp = join_path(cur_dir, p)
        vfs.mkdir(fp)
        if sys.err == 0:
            status_msg = "Created: " + p
            load_dir(cur_dir)
        else:
            status_msg = "mkdir failed"
            need_redraw = 1
    elif m == 2:
        if tgt != "" and p != base_name(tgt):
            new_fp = join_path(cur_dir, p)
            vfs.rename(tgt, new_fp)
            if sys.err == 0:
                status_msg = "Renamed to " + p
                load_dir(cur_dir)
            else:
                status_msg = "Rename failed"
                need_redraw = 1
        else:
            need_redraw = 1
    elif m == 3:
        fp = join_path(cur_dir, p)
        if vfs.exists(fp) == 1:
            status_msg = "Already exists"
            need_redraw = 1
            return
        vfs.write(fp, "", 0)
        if sys.err == 0:
            status_msg = "Created: " + p
            load_dir(cur_dir)
        else:
            status_msg = "Create file failed"
            need_redraw = 1


def clamp_scroll(list_h: float) -> None:
    global scroll_y, scroll_target
    max_s = max(0.0, len(names) * 18.0 - list_h)
    scroll_y = clamp_float(scroll_y, 0.0, max_s)
    scroll_target = clamp_float(scroll_target, 0.0, max_s)


def ensure_sel_visible(list_h: float) -> None:
    global scroll_target
    if sel_idx < 0:
        return
    max_s = max(0.0, len(names) * 18.0 - list_h)
    y_top = sel_idx * 18.0
    y_bot = y_top + 18.0
    if y_top < scroll_target:
        scroll_target = y_top
    elif y_bot > scroll_target + list_h:
        scroll_target = y_bot - list_h
    scroll_target = clamp_float(scroll_target, 0.0, max_s)


def run_pending_action() -> None:
    global pending_act, pending_refresh, status_msg, need_redraw
    act = pending_act
    pending_act = 0
    if act == 5:
        sys.import_file(cur_dir)
        pending_refresh = 1
        status_msg = "Import..."
        need_redraw = 1


def init() -> None:
    global dbl_ms, anim_scale, dir_loaded, need_redraw
    d_cfg = sys.cfg_get("dblclick_ms")
    if d_cfg != "":
        v = int(d_cfg)
        if 150 <= v <= 1000:
            dbl_ms = v
    a_cfg = sys.cfg_get("anim_scale")
    if a_cfg != "":
        anim_scale = clamp_float(float(a_cfg), 0.0, 3.0)
    if vfs.isdir("/home/user") == 1:
        load_dir("/home/user")
    else:
        load_dir("/")
    dir_loaded = 1
    need_redraw = 1
    app.redraw()


def tick() -> None:
    global pending_refresh, sel_idx, scroll_y, scroll_target, sb_drag, sb_hover, sb_off, status_msg, need_redraw
    global click_t, click_idx, prev_w, prev_h, prev_foc, prev_mx, prev_my
    global list_anim, list_anim_t, anim_scale
    global confirm_del_fp, confirm_del_t
    global prompt_mode, prompt_buf, prompt_cur, filter_text

    dt = sys.dt
    if dt < 0.0:
        dt = 0.0
    if dt > 0.1:
        dt = 0.1

    if confirm_del_t > 0.0:
        confirm_del_t -= dt
        if confirm_del_t <= 0.0:
            confirm_del_t = 0.0
            confirm_del_fp = ""
            if status_msg == "Confirm Delete? Click again":
                status_msg = ""
            need_redraw = 1

    if list_anim == 1:
        if anim_scale <= 0.01:
            list_anim = 0
            list_anim_t = 1.0
        else:
            list_anim_t += dt / max(0.25, anim_scale)
            if list_anim_t >= 0.24:
                list_anim = 0
                list_anim_t = 1.0
        need_redraw = 1

    if pending_refresh == 1:
        pending_refresh = 0
        load_dir(cur_dir)
        status_msg = "Refreshed"
        need_redraw = 1

    if pending_act > 0:
        run_pending_action()

    if sys.w != prev_w or sys.h != prev_h or sys.focused != prev_foc:
        if sys.focused == 1 and prev_foc == 0:
            a_cfg = sys.cfg_get("anim_scale")
            if a_cfg != "":
                anim_scale = clamp_float(float(a_cfg), 0.0, 3.0)
        prev_w = sys.w
        prev_h = sys.h
        prev_foc = sys.focused
        need_redraw = 1

    if inp.mx != prev_mx or inp.my != prev_my:
        prev_mx = inp.mx
        prev_my = inp.my
        if inp.my < 65.0:
            need_redraw = 1

    list_y = 65.0 if prompt_mode != 0 else 47.0
    list_h = max(18.0, sys.h - list_y - 18.0)
    total_h = max(1.0, len(names) * 18.0)
    max_scr = max(0.0, total_h - list_h)
    sb_y = list_y + 2.0
    sb_h = max(12.0, list_h - 4.0)
    has_sb = 1 if (max_scr > 0.0 and list_h > 16.0) else 0
    sb_consumed = 0

    if has_sb == 1:
        th = max(14.0, (list_h / total_h) * sb_h)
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
            if inp.my >= ty and inp.my <= ty + th:
                sb_drag = 1
                sb_off = inp.my - ty
            else:
                step_px = max(18.0, list_h * 0.85)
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

    if inp.mwheel != 0 and max_scr > 0.0:
        if 0.0 <= inp.mx < sys.w and 0.0 <= inp.my < sys.h:
            scroll_target = clamp_float(scroll_target - inp.mwheel * 36.0, 0.0, max_scr)
            need_redraw = 1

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

    if sys.focused == 1:
        click_ev = 1 if (inp.mclick == 1 or inp.mshift == 1) else 0
        if (
            sb_consumed == 0
            and click_ev == 1
            and inp.my >= list_y
            and inp.my < sys.h - 18.0
            and 0.0 <= inp.mx < (sys.w - 12.0 if has_sb == 1 else sys.w)
        ):
            idx = floor((inp.my - list_y + scroll_y) / 18.0)
            if 0 <= idx < len(names):
                if idx != sel_idx:
                    clear_del_confirm()
                if types[idx] != "f" or inp.shift == 1 or inp.mshift == 1:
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
        if k != "":
            if prompt_mode != 0:
                p_chg = 0
                if prompt_mode == 4 and inp.ctrl == 1 and (k == "f" or k == "F"):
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
                elif k == "up" and prompt_mode == 4:
                    if sel_idx > 0:
                        sel_idx -= 1
                        ensure_sel_visible(list_h)
                        need_redraw = 1
                elif k == "down" and prompt_mode == 4:
                    if sel_idx < len(names) - 1:
                        sel_idx += 1
                        ensure_sel_visible(list_h)
                        need_redraw = 1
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
                    confirm_prompt()
                elif k == "escape":
                    cancel_prompt()
                elif len(k) == 1 and inp.ctrl == 0:
                    prompt_buf = prompt_buf[:prompt_cur] + k + prompt_buf[prompt_cur:]
                    prompt_cur += 1
                    p_chg = 1
                if p_chg == 1:
                    if prompt_mode == 4:
                        filter_text = prompt_buf
                        apply_view()
                    need_redraw = 1
            elif inp.ctrl == 1:
                if k == "c" or k == "C":
                    copy_selected_file()
                elif k == "x" or k == "X":
                    cut_selected_file()
                elif k == "v" or k == "V":
                    paste_from_clipboard()
                elif k == "n" or k == "N":
                    start_prompt(3)
                elif k == "r" or k == "R":
                    start_prompt(2)
                elif k == "f" or k == "F":
                    if filter_text != "":
                        filter_text = ""
                        apply_view()
                        status_msg = ""
                    else:
                        start_prompt(4)
                elif k == "s" or k == "S":
                    cycle_sort()
            elif k == "delete":
                request_delete()
            elif k == "up":
                if sel_idx > 0:
                    sel_idx -= 1
                    clear_del_confirm()
                    ensure_sel_visible(list_h)
                    status_msg = ""
                    need_redraw = 1
            elif k == "down":
                if sel_idx < len(names) - 1:
                    sel_idx += 1
                    clear_del_confirm()
                    ensure_sel_visible(list_h)
                    status_msg = ""
                    need_redraw = 1
            elif k == "home":
                if len(names) > 0:
                    sel_idx = 0
                    clear_del_confirm()
                    ensure_sel_visible(list_h)
                    status_msg = ""
                    need_redraw = 1
            elif k == "end":
                if len(names) > 0:
                    sel_idx = len(names) - 1
                    clear_del_confirm()
                    ensure_sel_visible(list_h)
                    status_msg = ""
                    need_redraw = 1
            elif k == "escape":
                clear_del_confirm()
            elif k == "enter":
                open_item(sel_idx)
            elif k == "backspace":
                if cur_dir != "/":
                    clear_del_confirm()
                    load_dir(parent_dir(cur_dir))
                    status_msg = ""
            elif k == "c" or k == "C":
                copy_selected_file()
            elif k == "s" or k == "S":
                cycle_sort()

    if need_redraw == 1 or sb_drag == 1 or inp.mclick == 1 or inp.mshift == 1:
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
    global pending_act, status_msg, need_redraw, filter_text

    col_bg = ui.color("bg")
    col_surf = ui.color("surface")
    col_card = ui.color("card")
    col_txt = ui.color("text")
    col_mut = ui.color("muted")
    col_acc = ui.color("accent")
    col_brd = ui.color("border")

    w = max(200.0, sys.w)
    h = max(120.0, sys.h)

    gfx.clear(col_bg)

    # Directory listing (drawn before top/bottom bars so scrolled rows clip cleanly)
    list_y = 65.0 if prompt_mode != 0 else 47.0
    list_h = max(18.0, h - list_y - 18.0)
    clamp_scroll(list_h)

    total = len(names)
    total_h = max(1.0, total * 18.0)
    max_scr = max(0.0, total_h - list_h)
    has_sb = 1 if (max_scr > 0.0 and list_h > 16.0) else 0
    row_w = w - (14.0 if has_sb == 1 else 8.0)
    name_max = max(6, floor((row_w - 76.0) / 6.7))

    idx = max(0, floor(scroll_y / 18.0))
    vis_row = 0
    while idx < total:
        ry = list_y + idx * 18.0 - scroll_y + row_offset_y(vis_row)
        if ry >= list_y + list_h:
            break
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
        idx += 1
        vis_row += 1

    # Scrollbar (unified pill style)
    if has_sb == 1:
        sb_y = list_y + 2.0
        sb_h = list_h - 4.0
        sb_cx = w - 5.0
        sb_th = max(14.0, sb_h * (list_h / total_h))
        if sb_th > sb_h:
            sb_th = sb_h
        sb_ty = sb_y + max(0.0, sb_h - sb_th) * (scroll_y / max_scr)
        thumb_col = col_acc if sb_drag == 1 else (col_txt if sb_hover == 1 else col_mut)
        gfx.line(sb_cx, sb_y + 2.0, sb_cx, sb_y + sb_h - 2.0, 4.0, col_surf)
        gfx.line(sb_cx, sb_ty + 2.0, sb_cx, sb_ty + sb_th - 2.0, 4.0, thumb_col)

    # Inline prompt bar (Dir / Rename / New File / Filter)
    if prompt_mode != 0:
        gfx.rect(0.0, 45.0, w, 18.0, col_card)
        gfx.line(0.0, 63.0, w, 63.0, 1.0, col_brd)
        if prompt_mode == 1:
            plbl = "Dir:"
        elif prompt_mode == 2:
            plbl = "Ren:"
        elif prompt_mode == 3:
            plbl = "File:"
        else:
            plbl = "Find:"
        gfx.text(6.0, 49.0, 9.0, col_acc, plbl, 1)
        box_x = 40.0
        box_w = max(56.0, w - 96.0)
        gfx.rect(box_x, 47.0, box_w, 14.0, col_bg)
        gfx.box(box_x, 47.0, box_w, 14.0, 1.0, col_acc)
        max_ch = max(4, floor((box_w - 6.0) / 6.0))
        plen = len(prompt_buf)
        start_c = 0
        if plen > max_ch:
            start_c = plen - max_ch
            if prompt_cur < start_c:
                start_c = prompt_cur
        pdisp = prompt_buf[start_c : min(plen, start_c + max_ch)]
        gfx.text(box_x + 3.0, 49.0, 9.0, col_txt, pdisp, 1)
        pcx = box_x + 3.0 + (prompt_cur - start_c) * 6.0
        if sys.focused == 1:
            gfx.rect(pcx, 48.0, 2.0, 11.0, col_acc)
        if ui.button(w - 50.0, 47.0, 26.0, 14.0, "OK", 1) == 1:
            confirm_prompt()
        if ui.button(w - 22.0, 47.0, 18.0, 14.0, "X", 0) == 1:
            cancel_prompt()

    # Top two-row toolbar
    gfx.rect(0.0, 0.0, w, 45.0, col_surf)
    gfx.line(0.0, 45.0, w, 45.0, 1.0, col_brd)

    # Row 1: Up, Path, Find, Sort, Import, Refresh
    if ui.button(4.0, 3.0, 28.0, 17.0, "Up", 0) == 1:
        if cur_dir != "/":
            clear_del_confirm()
            load_dir(parent_dir(cur_dir))
            status_msg = ""
    path_max = max(6, floor((w - 226.0) / 6.7))
    gfx.text(36.0, 7.0, 10.0, col_acc, trim_str(cur_dir, path_max), 1)
    find_act = 1 if (prompt_mode == 4 or filter_text != "") else 0
    if ui.button(w - 187.0, 3.0, 34.0, 17.0, "Find", find_act) == 1:
        if prompt_mode == 4:
            cancel_prompt()
        elif filter_text != "":
            filter_text = ""
            apply_view()
            status_msg = ""
        else:
            start_prompt(4)
    if ui.button(w - 150.0, 3.0, 46.0, 17.0, SORT_BTNS[sort_mode], 0) == 1:
        cycle_sort()
    if ui.button(w - 101.0, 3.0, 46.0, 17.0, "Import", 0) == 1:
        clear_del_confirm()
        pending_act = 5
        need_redraw = 1
    if ui.button(w - 52.0, 3.0, 48.0, 17.0, "Refresh", 0) == 1:
        clear_del_confirm()
        load_dir(cur_dir)
        status_msg = "Refreshed"

    # Row 2: New, +File, Copy, Paste, Rename, Delete, Open, Edit (fractional slots, capped for 75% scale)
    unit = min(1.15, max(140.0, w - 29.0) / 318.0)
    bx = 4.0
    bw0 = 32.0 * unit
    if ui.button(bx, 24.0, bw0, 17.0, "New", 0) == 1:
        start_prompt(1)
    bx += bw0 + 3.0
    bw1 = 38.0 * unit
    if ui.button(bx, 24.0, bw1, 17.0, "+File", 0) == 1:
        start_prompt(3)
    bx += bw1 + 3.0
    bw2 = 36.0 * unit
    if ui.button(bx, 24.0, bw2, 17.0, "Copy", 0) == 1:
        copy_selected_file()
    bx += bw2 + 3.0
    bw3 = 42.0 * unit
    if ui.button(bx, 24.0, bw3, 17.0, "Paste", 0) == 1:
        paste_from_clipboard()
    bx += bw3 + 3.0
    bw4 = 48.0 * unit
    if ui.button(bx, 24.0, bw4, 17.0, "Rename", 0) == 1:
        start_prompt(2)
    bx += bw4 + 3.0
    bw5 = 48.0 * unit
    is_del_conf = 0
    if confirm_del_t > 0.0 and 0 <= sel_idx < len(names) and types[sel_idx] != "up":
        if join_path(cur_dir, names[sel_idx]) == confirm_del_fp:
            is_del_conf = 1
    del_lbl = "Sure?" if is_del_conf == 1 else "Delete"
    if ui.button(bx, 24.0, bw5, 17.0, del_lbl, is_del_conf) == 1:
        request_delete()
    bx += bw5 + 3.0
    bw6 = 38.0 * unit
    if ui.button(bx, 24.0, bw6, 17.0, "Open", 1) == 1:
        open_item(sel_idx)
    bx += bw6 + 3.0
    bw7 = min(50.0, max(20.0, w - bx - 4.0))
    if ui.button(bx, 24.0, bw7, 17.0, "Edit", 0) == 1:
        if 0 <= sel_idx < len(names) and types[sel_idx] == "f":
            clear_del_confirm()
            sys.open_editor(join_path(cur_dir, names[sel_idx]))
            status_msg = "Edit " + names[sel_idx]

    # Bottom status bar
    gfx.rect(0.0, h - 17.0, w, 17.0, col_surf)
    gfx.line(0.0, h - 17.0, w, h - 17.0, 1.0, col_brd)
    st_max = max(8, floor((w - 12.0) / 6.0))
    if status_msg != "":
        gfx.text(6.0, h - 13.0, 9.0, col_acc, trim_str(status_msg, st_max), 1)
    elif filter_text != "":
        gfx.text(6.0, h - 13.0, 9.0, col_mut, trim_str(f"{total} matches ({filter_text})", st_max), 1)
    else:
        gfx.text(6.0, h - 13.0, 9.0, col_mut, f"{total} items", 1)

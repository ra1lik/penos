"""Inode-based Virtual File System (VFS) sprite with syscall dispatcher."""
from __future__ import annotations

from pathlib import Path

from sb3gen import BlockBuilder, Project, Sprite, contains, join, letter_of, not_, str_length
from tools.py2ps import compile_file

from ..config import (
    OS_NAME,
    OS_VERSION,
    VFS_ERR_BUSY,
    VFS_ERR_EXISTS,
    VFS_ERR_INVALID,
    VFS_ERR_IS_DIR,
    VFS_ERR_NOT_DIR,
    VFS_ERR_NOT_FOUND,
    VFS_OK,
    VFS_OP_GET_PATH,
    VFS_OP_INIT,
    VFS_OP_LIST,
    VFS_OP_MKDIR,
    VFS_OP_MV,
    VFS_OP_CP,
    VFS_OP_READ,
    VFS_OP_RESOLVE,
    VFS_OP_RM,
    VFS_OP_SNAP_LOAD,
    VFS_OP_SNAP_SAVE,
    VFS_OP_STAT,
    VFS_OP_TOUCH,
    VFS_OP_WRITE,
)
from ..state import OSState


def build_vfs_sprite(project: Project, state: OSState) -> Sprite:
    sp = project.add_sprite("VFS", visible=False)
    b = BlockBuilder(sp, project)
    b.set_column("vfs_core", header_note="VFS INODE ALLOCATOR, PATH RESOLVER & SYSCALLS")

    vp_segs = sp.add_list("VP_SEGS")
    rm_q = sp.add_list("VFS_RM_Q")

    va_i = sp.add_var("va_i", 0)
    va_n = sp.add_var("va_n", 0)
    va_id = sp.add_var("va_id", 0)

    vf_i = sp.add_var("vf_i", 0)
    vf_n = sp.add_var("vf_n", 0)
    vf_id = sp.add_var("vf_id", 0)

    vp_len = sp.add_var("vp_len", 0)
    vp_i = sp.add_var("vp_i", 0)
    vp_ch = sp.add_var("vp_ch", "")
    vp_tok = sp.add_var("vp_tok", "")
    vp_cur = sp.add_var("vp_cur", 1)
    vp_k = sp.add_var("vp_k", 0)
    vp_n = sp.add_var("vp_n", 0)
    vp_seg = sp.add_var("vp_seg", "")

    gp_cur = sp.add_var("gp_cur", 1)
    gp_str = sp.add_var("gp_str", "")

    vl_i = sp.add_var("vl_i", 0)
    vl_n = sp.add_var("vl_n", 0)

    rm_target = sp.add_var("rm_target", 0)
    rm_cur = sp.add_var("rm_cur", 0)
    rm_tmp = sp.add_var("rm_tmp", 0)
    rm_j = sp.add_var("rm_j", 0)
    rm_n = sp.add_var("rm_n", 0)

    st_i = sp.add_var("st_i", 0)
    st_n = sp.add_var("st_n", 0)

    mk_created = sp.add_var("mk_created", 0)
    mv_src = sp.add_var("mv_src", 0)
    mv_dst = sp.add_var("mv_dst", 0)
    mv_src_type = sp.add_var("mv_src_type", "")
    mv_src_name = sp.add_var("mv_src_name", "")
    mv_par = sp.add_var("mv_par", 0)
    mv_leaf = sp.add_var("mv_leaf", "")
    cp_src = sp.add_var("cp_src", 0)
    cp_dst = sp.add_var("cp_dst", 0)
    cp_name = sp.add_var("cp_name", "")
    cp_data = sp.add_var("cp_data", "")
    cp_meta = sp.add_var("cp_meta", "")

    sn_i = sp.add_var("sn_i", 0)
    sn_n = sp.add_var("sn_n", 0)
    sn_top = sp.add_var("sn_top", 0)
    sn_cnt = sp.add_var("sn_cnt", 0)
    sn_out = sp.add_var("sn_out", "")
    sn_enc = sp.add_var("sn_enc", "")
    sn_path = sp.add_var("sn_path", "")
    sn_data = sp.add_var("sn_data", "")
    sn_dir = sp.add_var("sn_dir", "")
    sn_pos = sp.add_var("sn_pos", 0)
    sn_len = sp.add_var("sn_len", 0)
    sn_plen = sp.add_var("sn_plen", 0)
    sn_dlen = sp.add_var("sn_dlen", 0)
    sn_k = sp.add_var("sn_k", 0)
    sn_slash = sp.add_var("sn_slash", 0)
    sn_ch = sp.add_var("sn_ch", "")
    sn_nch = sp.add_var("sn_nch", "")
    sn_hdr = sp.add_var("sn_hdr", "")

    # 1. Allocator (reuses tombstoned "" slots)
    with b.def_proc(
        "vfs_alloc",
        ["ftype", "parent", "name", "data", "meta"],
        warp=True,
        comment="Allocate or reuse an inode slot; returns ID in va_id.",
    ) as (alloc_proc, args):
        ftype, parent, name, data, meta = args
        b.set_vars([(va_n, state.vfs_type.length()), (va_i, 1), (va_id, 0)])
        with b.repeat_until(va_i > va_n):
            with b.if_(state.vfs_type[va_i].eq("")):
                b.replace_item(state.vfs_type, va_i, ftype)
                b.replace_item(state.vfs_parent, va_i, parent)
                b.replace_item(state.vfs_name, va_i, name)
                b.replace_item(state.vfs_data, va_i, data)
                b.replace_item(state.vfs_meta, va_i, meta)
                b.set_var(va_id, va_i)
                b.stop_this_script()
            b.change_var(va_i, 1)

        b.add_to_list(state.vfs_type, ftype)
        b.add_to_list(state.vfs_parent, parent)
        b.add_to_list(state.vfs_name, name)
        b.add_to_list(state.vfs_data, data)
        b.add_to_list(state.vfs_meta, meta)
        b.set_var(va_id, state.vfs_type.length())

    # 2. Direct child lookup
    with b.def_proc(
        "vfs_find_child",
        ["parent_id", "name"],
        warp=True,
        comment="Find direct child inode matching name under parent_id; 0 if missing.",
    ) as (find_child_proc, args):
        parent_id, name = args
        b.set_vars([(vf_n, state.vfs_type.length()), (vf_i, 1), (vf_id, 0)])
        with b.repeat_until(vf_i > vf_n):
            with b.if_(
                (state.vfs_type[vf_i].ne(""))
                .and_(state.vfs_parent[vf_i].eq(parent_id))
                .and_(state.vfs_name[vf_i].eq(name))
            ):
                b.set_var(vf_id, vf_i)
                b.stop_this_script()
            b.change_var(vf_i, 1)

    # 3. Init default Linux-style rootfs
    _files_src, _ = compile_file(
        str(Path(__file__).resolve().parents[2] / "examples" / "files.py"),
        minify=True,
    )
    _editor_src, _ = compile_file(
        str(Path(__file__).resolve().parents[2] / "examples" / "editor.py"),
        minify=True,
    )
    _settings_src, _ = compile_file(
        str(Path(__file__).resolve().parents[2] / "examples" / "settings.py"),
        minify=True,
    )
    _vector_src, _ = compile_file(
        str(Path(__file__).resolve().parents[2] / "examples" / "vector.py"),
        minify=True,
    )
    _poster_vec = "\n".join(
        [
            f"VEC1|320|200|{0x0F172A}",
            f"O|1|16|14|288|172|{0x1E293B}|{0x334155}|1.5|14|0|0|1|0|",
            f"O|2|34|34|88|88|{0x3B82F6}|{0xFFFFFF}|2|0|0|0|1|0|",
            f"O|2|74|58|64|64|{0xEC4899}|-1|1|0|0|0|1|0|",
            f"O|4|210|30|74|74|{0xEAB308}|{0xFFFFFF}|1.5|0|5|1|1|0|",
            f"O|4|148|112|56|56|{0x22C55E}|{0xFFFFFF}|1.5|15|6|0|1|0|",
            f"O|5|28|146|110|32|-1|{0x06B6D4}|3|0|0|5|1|0|28,158;64,126;100,158;134,182;166,144",
            f"O|3|136|44|62|14|-1|{0xFFFFFF}|2|0|1|0|1|0|",
            f"O|7|154|84|120|20|{0xFFFFFF}|-1|1|16|0|0|1|0|PenOS Vector",
        ]
    )
    with b.def_proc("vfs_init", [], warp=True, comment="Initialize default PenOS directory tree.") as (
        init_proc,
        _,
    ):
        b.delete_all(state.vfs_type)
        b.delete_all(state.vfs_parent)
        b.delete_all(state.vfs_name)
        b.delete_all(state.vfs_data)
        b.delete_all(state.vfs_meta)

        # Inode 1: /
        b.call(alloc_proc, "d", 0, "", "", "sys")
        # /bin (2), /etc (3), /home (4), /tmp (5)
        b.call(alloc_proc, "d", 1, "bin", "", "sys")
        b.call(alloc_proc, "d", 1, "etc", "", "sys")
        b.call(alloc_proc, "d", 1, "home", "", "sys")
        b.call(alloc_proc, "d", 1, "tmp", "", "sys")
        # /home/user (6) and /home/user/examples (7)
        b.call(alloc_proc, "d", 4, "user", "", "user")
        b.call(alloc_proc, "d", 6, "examples", "", "user")

        # Starter files in /etc and /home/user (tagged "boot" so snapshots capture user changes)
        b.call(
            alloc_proc,
            "f",
            3,
            "os-release",
            f'NAME="{OS_NAME}"\nVERSION="{OS_VERSION}"\nARCH="scratch3-pen"\nDISPLAY="640x360"',
            "boot",
        )
        b.call(
            alloc_proc,
            "f",
            3,
            "motd",
            f"{OS_NAME} {OS_VERSION} (tty1) - 100% Pen Console\nType 'help' for commands, 'pkg list' for packages, Shift+Enter to paste.",
            "boot",
        )
        b.call(alloc_proc, "f", 3, "hostname", "penos", "boot")
        b.call(alloc_proc, "f", 3, "pkg.db", "", "boot")
        b.call(alloc_proc, "f", 3, "apps.conf", "/bin/files.ps|Files|files\n/bin/editor.ps|Editor|edit\n/bin/vector.ps|Vector|vector\n/bin/settings.ps|Settings|gear", "boot")
        b.call(alloc_proc, "f", 3, "assoc.conf", ".vec=/bin/vector.ps", "boot")
        b.call(
            alloc_proc,
            "f",
            3,
            "settings.cfg",
            "theme=dark\naccent=\nwallpaper=default\nanim_scale=1\nshow_fps=1\nwin_radius=8\nwin_shadow=1\nbg_grid=0\ndock_compact=0\nshow_tty=1\ndblclick_ms=400\ncursor_blink=1\ndefault_wm=desktop\nui_scale=1",
            "boot",
        )
        b.call(
            alloc_proc,
            "f",
            6,
            "readme.txt",
            "Welcome to PenOS!\nCommands: ls, cat, edit <file>, import <file>, run <file.ps>\nExamples in /home/user/examples/: bounce.ps, sysreport.ps",
            "boot",
        )

        bounce_src = "\n".join(
            [
                'app "Bounce" 300 210',
                "sub add_ball",
                "  set bx arg1",
                "  set by arg2",
                "  set vx 90",
                "  set r 0 rand 1",
                "  if r < 0.5",
                "    set vx -90",
                "  end",
                "  set vy 70",
                "  set r 0 rand 1",
                "  if r < 0.5",
                "    set vy -70",
                "  end",
                "  arr_push bx",
                "  arr_push by",
                "  arr_push vx",
                "  arr_push vy",
                "  arr_push cur_col",
                "end",
                "sub init",
                "  arr_clear",
                "  set paused 0",
                "  set col_idx 0",
                "  set cur_col 0x58A6FF",
                "  set arg1 80",
                "  set arg2 90",
                "  call add_ball",
                "  set arg1 200",
                "  set arg2 130",
                "  call add_ball",
                '  win_title "Bounce (2)"',
                "end",
                "sub tick",
                '  if key == " "',
                "    set paused not paused",
                "    redraw",
                "  end",
                '  if key == "c"',
                "    call init",
                "    redraw",
                "  end",
                "  if mshift == 1",
                "    set col_idx col_idx + 1",
                "    set col_idx col_idx % 4",
                "    if col_idx == 0",
                "      set cur_col 0x58A6FF",
                "    end",
                "    if col_idx == 1",
                "      set cur_col 0x3FB950",
                "    end",
                "    if col_idx == 2",
                "      set cur_col 0xE3B341",
                "    end",
                "    if col_idx == 3",
                "      set cur_col 0xF85149",
                "    end",
                "    redraw",
                "  end",
                "  if mclick == 1",
                "    if my >= 24",
                "      arr_len n",
                "      if n < 75",
                "        set arg1 mx",
                "        set arg2 my",
                "        call add_ball",
                "        arr_len n",
                "        set cnt n / 5",
                '        set ttl "Bounce (" .. cnt',
                '        set ttl ttl .. ")"',
                "        win_title ttl",
                "        redraw",
                "      end",
                "    end",
                "  end",
                "  if paused == 0",
                "    arr_len n",
                "    set i 1",
                "    while i <= n",
                "      arr_get i bx",
                "      set i2 i + 1",
                "      arr_get i2 by",
                "      set i3 i + 2",
                "      arr_get i3 vx",
                "      set i4 i + 3",
                "      arr_get i4 vy",
                "      set dx vx * dt",
                "      set dy vy * dt",
                "      set bx bx + dx",
                "      set by by + dy",
                "      if bx < 10",
                "        set bx 10",
                "        set vx abs vx",
                "      end",
                "      set max_x w - 10",
                "      if bx > max_x",
                "        set bx max_x",
                "        set vx abs vx",
                "        set vx neg vx",
                "      end",
                "      if by < 32",
                "        set by 32",
                "        set vy abs vy",
                "      end",
                "      set max_y h - 10",
                "      if by > max_y",
                "        set by max_y",
                "        set vy abs vy",
                "        set vy neg vy",
                "      end",
                "      arr_set i bx",
                "      arr_set i2 by",
                "      arr_set i3 vx",
                "      arr_set i4 vy",
                "      set i i + 5",
                "    end",
                "    redraw",
                "  end",
                "end",
                "sub draw",
                "  clear 0x0B0F14",
                "  rect 0 0 w 22 0x161B22",
                "  line 0 22 w 22 1 0x2B3442",
                '  text 8 5 10 cur_col "Click:add Shift+Click:col Space:pause" 1',
                "  arr_len n",
                "  set i 1",
                "  while i <= n",
                "    arr_get i bx",
                "    set i2 i + 1",
                "    arr_get i2 by",
                "    set i5 i + 4",
                "    arr_get i5 bc",
                "    circle bx by 8 bc",
                "    set i i + 5",
                "  end",
                "  if paused == 1",
                '    text 8 28 11 0xE3B341 "PAUSED" 1',
                "  end",
                "end",
            ]
        )

        sysreport_src = "\n".join(
            [
                'vfs_read "/etc/os-release" rel',
                "vfs_stat",
                'vfs_list "/home/user/examples"',
                "set cnt res",
                'set rep "=== PenOS SysReport ==="',
                'set rep rep .. "\\n"',
                "set rep rep .. rel",
                'set rep rep .. "\\nFPS: "',
                "set rep rep .. fps",
                'set rep rep .. " | VFS: "',
                "set rep rep .. vfs_dirs",
                'set rep rep .. " dirs, "',
                "set rep rep .. vfs_files",
                'set rep rep .. " files, "',
                "set rep rep .. vfs_bytes",
                'set rep rep .. " B\\nExamples:"',
                "set i 1",
                "while i <= cnt",
                "  arr_get i nm",
                '  set rep rep .. " "',
                "  set rep rep .. nm",
                "  set i i + 1",
                "end",
                'vfs_write "/tmp/report.txt" rep 0',
                'print "SysReport saved to /tmp/report.txt" 0x3FB950',
                'set msg "FPS: " .. fps',
                'set msg msg .. " | VFS files: "',
                "set msg msg .. vfs_files",
                "print msg 0x39C5CF",
            ]
        )

        b.call(alloc_proc, "f", 2, "files.ps", _files_src, "boot")
        b.call(alloc_proc, "f", 2, "editor.ps", _editor_src, "boot")
        b.call(alloc_proc, "f", 2, "vector.ps", _vector_src, "boot")
        b.call(alloc_proc, "f", 2, "settings.ps", _settings_src, "boot")
        b.call(alloc_proc, "f", 6, "poster.vec", _poster_vec, "boot")
        b.call(alloc_proc, "f", 7, "bounce.ps", bounce_src, "boot")
        b.call(alloc_proc, "f", 7, "sysreport.ps", sysreport_src, "boot")
        b.set_var(state.vfs_res_err, VFS_OK)

    # 4. Path resolver (supports absolute, relative, ., .., //)
    with b.def_proc(
        "vfs_resolve",
        ["path", "start_id"],
        warp=True,
        comment="Resolve absolute/relative path into vfs_res_id, vfs_res_parent, vfs_res_leaf, vfs_res_err.",
    ) as (resolve_proc, args):
        path_arg, start_id = args
        b.set_var(vp_len, str_length(path_arg))
        with b.if_(vp_len <= 0):
            b.set_vars(
                [
                    (state.vfs_res_id, start_id),
                    (state.vfs_res_parent, state.vfs_parent[start_id]),
                    (state.vfs_res_leaf, state.vfs_name[start_id]),
                    (state.vfs_res_err, VFS_OK),
                ]
            )
            b.stop_this_script()

        with b.if_else(letter_of(1, path_arg).eq("/")) as (is_abs, is_rel):
            with is_abs:
                b.set_var(vp_cur, 1)
            with is_rel:
                b.set_var(vp_cur, start_id)

        b.delete_all(vp_segs)
        b.set_vars([(vp_i, 1), (vp_tok, "")])
        with b.repeat_until(vp_i > vp_len):
            b.set_var(vp_ch, letter_of(vp_i, path_arg))
            with b.if_else(vp_ch.eq("/")) as (is_slash, not_slash):
                with is_slash:
                    with b.if_(vp_tok.ne("")):
                        b.add_to_list(vp_segs, vp_tok)
                        b.set_var(vp_tok, "")
                with not_slash:
                    b.set_var(vp_tok, join(vp_tok, vp_ch))
            b.change_var(vp_i, 1)
        with b.if_(vp_tok.ne("")):
            b.add_to_list(vp_segs, vp_tok)

        b.set_var(vp_n, vp_segs.length())
        with b.if_(vp_n <= 0):
            b.set_vars(
                [
                    (state.vfs_res_id, vp_cur),
                    (state.vfs_res_parent, state.vfs_parent[vp_cur]),
                    (state.vfs_res_leaf, state.vfs_name[vp_cur]),
                    (state.vfs_res_err, VFS_OK),
                ]
            )
            b.stop_this_script()

        b.set_var(vp_k, 1)
        with b.repeat_until(vp_k > vp_n):
            b.set_var(vp_seg, vp_segs[vp_k])
            with b.if_else(vp_seg.eq(".")) as (is_dot, not_dot):
                with is_dot:
                    pass
                with not_dot:
                    with b.if_else(vp_seg.eq("..")) as (is_dotdot, is_name):
                        with is_dotdot:
                            with b.if_(state.vfs_parent[vp_cur] > 0):
                                b.set_var(vp_cur, state.vfs_parent[vp_cur])
                        with is_name:
                            with b.if_(state.vfs_type[vp_cur].ne("d")):
                                b.set_vars(
                                    [
                                        (state.vfs_res_id, 0),
                                        (state.vfs_res_parent, 0),
                                        (state.vfs_res_leaf, vp_seg),
                                        (state.vfs_res_err, VFS_ERR_NOT_DIR),
                                    ]
                                )
                                b.stop_this_script()
                            b.call(find_child_proc, vp_cur, vp_seg)
                            with b.if_(vf_id.eq(0)):
                                b.set_vars(
                                    [
                                        (state.vfs_res_id, 0),
                                        (state.vfs_res_leaf, vp_seg),
                                        (state.vfs_res_err, VFS_ERR_NOT_FOUND),
                                    ]
                                )
                                with b.if_else(vp_k.eq(vp_n)) as (at_leaf, mid_miss):
                                    with at_leaf:
                                        b.set_var(state.vfs_res_parent, vp_cur)
                                    with mid_miss:
                                        b.set_var(state.vfs_res_parent, 0)
                                b.stop_this_script()
                            b.set_var(vp_cur, vf_id)
            b.change_var(vp_k, 1)

        b.set_vars(
            [
                (state.vfs_res_id, vp_cur),
                (state.vfs_res_parent, state.vfs_parent[vp_cur]),
                (state.vfs_res_leaf, state.vfs_name[vp_cur]),
                (state.vfs_res_err, VFS_OK),
            ]
        )

    # 5. Get canonical path string
    with b.def_proc("vfs_get_path", ["node_id"], warp=True) as (get_path_proc, args):
        (node_id,) = args
        with b.if_(node_id <= 1):
            b.set_vars([(state.vfs_res_data, "/"), (state.vfs_res_err, VFS_OK)])
            b.stop_this_script()
        b.set_vars([(gp_cur, node_id), (gp_str, "")])
        with b.repeat_until(gp_cur <= 1):
            b.set_var(gp_str, join(join("/", state.vfs_name[gp_cur]), gp_str))
            b.set_var(gp_cur, state.vfs_parent[gp_cur])
        b.set_vars([(state.vfs_res_data, gp_str), (state.vfs_res_err, VFS_OK)])

    # 6. List directory entries (dirs first, then files)
    with b.def_proc("vfs_list", ["dir_id"], warp=True) as (list_proc, args):
        (dir_id,) = args
        b.delete_all(state.vfs_out_ids)
        b.delete_all(state.vfs_out_names)
        b.delete_all(state.vfs_out_types)
        with b.if_(state.vfs_type[dir_id].ne("d")):
            b.set_var(state.vfs_res_err, VFS_ERR_NOT_DIR)
            b.stop_this_script()
        b.set_vars([(vl_n, state.vfs_type.length()), (vl_i, 1)])
        with b.repeat_until(vl_i > vl_n):
            with b.if_((state.vfs_type[vl_i].eq("d")).and_(state.vfs_parent[vl_i].eq(dir_id))):
                b.add_to_list(state.vfs_out_ids, vl_i)
                b.add_to_list(state.vfs_out_names, state.vfs_name[vl_i])
                b.add_to_list(state.vfs_out_types, "d")
            b.change_var(vl_i, 1)
        b.set_var(vl_i, 1)
        with b.repeat_until(vl_i > vl_n):
            with b.if_((state.vfs_type[vl_i].eq("f")).and_(state.vfs_parent[vl_i].eq(dir_id))):
                b.add_to_list(state.vfs_out_ids, vl_i)
                b.add_to_list(state.vfs_out_names, state.vfs_name[vl_i])
                b.add_to_list(state.vfs_out_types, "f")
            b.change_var(vl_i, 1)
        b.set_var(state.vfs_res_err, VFS_OK)

    b.set_column("vfs_ops", header_note="VFS FILE/DIR MUTATION & STAT OPERATIONS")

    # 7. mkdir (supports nested paths like /a/b/c)
    with b.def_proc("vfs_mkdir", ["path", "cwd_id"], warp=True) as (mkdir_proc, args):
        path_arg, cwd_id = args
        b.set_var(vp_len, str_length(path_arg))
        with b.if_(vp_len <= 0):
            b.set_var(state.vfs_res_err, VFS_ERR_INVALID)
            b.stop_this_script()

        with b.if_else(letter_of(1, path_arg).eq("/")) as (mk_abs, mk_rel):
            with mk_abs:
                b.set_var(vp_cur, 1)
            with mk_rel:
                b.set_var(vp_cur, cwd_id)

        b.delete_all(vp_segs)
        b.set_vars([(vp_i, 1), (vp_tok, "")])
        with b.repeat_until(vp_i > vp_len):
            b.set_var(vp_ch, letter_of(vp_i, path_arg))
            with b.if_else(vp_ch.eq("/")) as (is_sl, not_sl):
                with is_sl:
                    with b.if_(vp_tok.ne("")):
                        b.add_to_list(vp_segs, vp_tok)
                        b.set_var(vp_tok, "")
                with not_sl:
                    b.set_var(vp_tok, join(vp_tok, vp_ch))
            b.change_var(vp_i, 1)
        with b.if_(vp_tok.ne("")):
            b.add_to_list(vp_segs, vp_tok)

        b.set_vars([(vp_n, vp_segs.length()), (mk_created, 0)])
        with b.if_(vp_n <= 0):
            b.set_var(state.vfs_res_err, VFS_ERR_EXISTS)
            b.stop_this_script()

        b.set_var(vp_k, 1)
        with b.repeat_until(vp_k > vp_n):
            b.set_var(vp_seg, vp_segs[vp_k])
            with b.if_else(vp_seg.eq(".")) as (mk_dot, mk_ndot):
                with mk_dot:
                    pass
                with mk_ndot:
                    with b.if_else(vp_seg.eq("..")) as (mk_dd, mk_nm):
                        with mk_dd:
                            with b.if_(state.vfs_parent[vp_cur] > 0):
                                b.set_var(vp_cur, state.vfs_parent[vp_cur])
                        with mk_nm:
                            with b.if_(state.vfs_type[vp_cur].ne("d")):
                                b.set_var(state.vfs_res_err, VFS_ERR_NOT_DIR)
                                b.stop_this_script()
                            b.call(find_child_proc, vp_cur, vp_seg)
                            with b.if_else(vf_id > 0) as (mk_hit, mk_miss):
                                with mk_hit:
                                    with b.if_(vp_k.eq(vp_n)):
                                        b.set_var(state.vfs_res_err, VFS_ERR_EXISTS)
                                        b.stop_this_script()
                                    with b.if_(state.vfs_type[vf_id].ne("d")):
                                        b.set_var(state.vfs_res_err, VFS_ERR_NOT_DIR)
                                        b.stop_this_script()
                                    b.set_var(vp_cur, vf_id)
                                with mk_miss:
                                    b.call(alloc_proc, "d", vp_cur, vp_seg, "", "user")
                                    b.set_vars([(vp_cur, va_id), (mk_created, 1)])
            b.change_var(vp_k, 1)

        with b.if_(mk_created.eq(0)):
            b.set_var(state.vfs_res_err, VFS_ERR_EXISTS)
            b.stop_this_script()
        b.set_vars([(state.vfs_res_id, vp_cur), (state.vfs_res_err, VFS_OK)])

    # 8. touch
    with b.def_proc("vfs_touch", ["path", "cwd_id"], warp=True) as (touch_proc, args):
        path_arg, cwd_id = args
        b.call(resolve_proc, path_arg, cwd_id)
        with b.if_(state.vfs_res_err.eq(VFS_OK)):
            with b.if_else(state.vfs_type[state.vfs_res_id].eq("d")) as (td_y, td_n):
                with td_y:
                    b.set_var(state.vfs_res_err, VFS_ERR_IS_DIR)
                with td_n:
                    with b.if_(state.vfs_meta[state.vfs_res_id].eq("boot")):
                        b.replace_item(state.vfs_meta, state.vfs_res_id, "user")
            b.stop_this_script()
        with b.if_(
            (state.vfs_res_parent <= 0)
            .or_(state.vfs_res_leaf.eq(""))
            .or_(state.vfs_res_leaf.eq("."))
            .or_(state.vfs_res_leaf.eq(".."))
        ):
            b.stop_this_script()
        b.call(alloc_proc, "f", state.vfs_res_parent, state.vfs_res_leaf, "", "user")
        b.set_vars([(state.vfs_res_id, va_id), (state.vfs_res_err, VFS_OK)])

    # 9. read
    with b.def_proc("vfs_read", ["path", "cwd_id"], warp=True) as (read_proc, args):
        path_arg, cwd_id = args
        b.call(resolve_proc, path_arg, cwd_id)
        with b.if_(state.vfs_res_err.ne(VFS_OK)):
            b.set_var(state.vfs_res_data, "")
            b.stop_this_script()
        with b.if_(state.vfs_type[state.vfs_res_id].eq("d")):
            b.set_vars([(state.vfs_res_data, ""), (state.vfs_res_err, VFS_ERR_IS_DIR)])
            b.stop_this_script()
        b.set_vars(
            [
                (state.vfs_res_data, state.vfs_data[state.vfs_res_id]),
                (state.vfs_res_err, VFS_OK),
            ]
        )

    # 10. write (mode 0 = overwrite, mode 1 = append line, mode 2 = raw append)
    with b.def_proc(
        "vfs_write", ["path", "cwd_id", "data", "mode", "meta"], warp=True
    ) as (write_proc, args):
        path_arg, cwd_id, data_arg, mode_arg, meta_arg = args
        b.call(resolve_proc, path_arg, cwd_id)
        with b.if_(state.vfs_res_err.eq(VFS_OK)):
            with b.if_(state.vfs_type[state.vfs_res_id].eq("d")):
                b.set_var(state.vfs_res_err, VFS_ERR_IS_DIR)
                b.stop_this_script()
            with b.if_else(mode_arg.eq(2)) as (raw_app, not_raw_app):
                with raw_app:
                    b.replace_item(
                        state.vfs_data,
                        state.vfs_res_id,
                        join(state.vfs_data[state.vfs_res_id], data_arg),
                    )
                with not_raw_app:
                    with b.if_else((mode_arg.eq(1)).and_(state.vfs_data[state.vfs_res_id].ne(""))) as (
                        app_b,
                        ovw_b,
                    ):
                        with app_b:
                            with b.if_(data_arg.ne("")):
                                b.replace_item(
                                    state.vfs_data,
                                    state.vfs_res_id,
                                    join(state.vfs_data[state.vfs_res_id], join("\n", data_arg)),
                                )
                        with ovw_b:
                            b.replace_item(state.vfs_data, state.vfs_res_id, data_arg)
            with b.if_else((meta_arg.ne("")).and_(meta_arg.ne("boot"))) as (has_m, no_m):
                with has_m:
                    b.replace_item(state.vfs_meta, state.vfs_res_id, meta_arg)
                with no_m:
                    b.replace_item(state.vfs_meta, state.vfs_res_id, "user")
            b.set_var(state.vfs_res_err, VFS_OK)
            b.stop_this_script()

        with b.if_(
            (state.vfs_res_parent <= 0)
            .or_(state.vfs_res_leaf.eq(""))
            .or_(state.vfs_res_leaf.eq("."))
            .or_(state.vfs_res_leaf.eq(".."))
        ):
            b.stop_this_script()
        b.set_var(sn_ch, meta_arg)
        with b.if_((sn_ch.eq("")).or_(sn_ch.eq("boot"))):
            b.set_var(sn_ch, "user")
        b.call(
            alloc_proc,
            "f",
            state.vfs_res_parent,
            state.vfs_res_leaf,
            data_arg,
            sn_ch,
        )
        b.set_vars([(state.vfs_res_id, va_id), (state.vfs_res_err, VFS_OK)])

    # 11. rm (iterative BFS deletion with / and cwd ancestor guard)
    with b.def_proc("vfs_rm", ["path", "cwd_id"], warp=True) as (rm_proc, args):
        path_arg, cwd_id = args
        b.call(resolve_proc, path_arg, cwd_id)
        with b.if_(state.vfs_res_err.ne(VFS_OK)):
            b.stop_this_script()
        b.set_var(rm_target, state.vfs_res_id)
        with b.if_(rm_target.eq(1)):
            b.set_var(state.vfs_res_err, VFS_ERR_BUSY)
            b.stop_this_script()

        # Protect cwd and any ancestor of cwd
        b.set_var(rm_tmp, cwd_id)
        with b.repeat_until(rm_tmp <= 0):
            with b.if_(rm_tmp.eq(rm_target)):
                b.set_var(state.vfs_res_err, VFS_ERR_BUSY)
                b.stop_this_script()
            b.set_var(rm_tmp, state.vfs_parent[rm_tmp])

        b.delete_all(rm_q)
        b.add_to_list(rm_q, rm_target)
        b.set_var(rm_n, state.vfs_type.length())
        with b.repeat_until(rm_q.length() <= 0):
            b.set_var(rm_cur, rm_q[1])
            b.delete_item(rm_q, 1)
            b.set_var(rm_j, 1)
            with b.repeat_until(rm_j > rm_n):
                with b.if_(
                    (state.vfs_type[rm_j].ne("")).and_(state.vfs_parent[rm_j].eq(rm_cur))
                ):
                    b.add_to_list(rm_q, rm_j)
                b.change_var(rm_j, 1)
            b.replace_item(state.vfs_type, rm_cur, "")
            b.replace_item(state.vfs_parent, rm_cur, 0)
            b.replace_item(state.vfs_name, rm_cur, "")
            b.replace_item(state.vfs_data, rm_cur, "")
            b.replace_item(state.vfs_meta, rm_cur, "")
        b.set_var(state.vfs_res_err, VFS_OK)

    # 12. stat
    with b.def_proc("vfs_stat", [], warp=True) as (stat_proc, _):
        b.set_vars(
            [
                (state.vfs_stat_dirs, 0),
                (state.vfs_stat_files, 0),
                (state.vfs_stat_bytes, 0),
                (st_n, state.vfs_type.length()),
                (st_i, 1),
            ]
        )
        with b.repeat_until(st_i > st_n):
            with b.if_(state.vfs_type[st_i].eq("d")):
                b.change_var(state.vfs_stat_dirs, 1)
            with b.if_(state.vfs_type[st_i].eq("f")):
                b.change_var(state.vfs_stat_files, 1)
                b.change_var(state.vfs_stat_bytes, str_length(state.vfs_data[st_i]))
            b.change_var(st_i, 1)
        b.set_var(state.vfs_res_err, VFS_OK)

    # 13. mv (move/rename file or directory with cycle & cwd protection)
    with b.def_proc("vfs_mv", ["src_path", "dst_path", "cwd_id"], warp=True) as (mv_proc, args):
        src_p, dst_p, cwd_id = args
        b.call(resolve_proc, src_p, cwd_id)
        with b.if_(state.vfs_res_err.ne(VFS_OK)):
            b.stop_this_script()
        b.set_var(mv_src, state.vfs_res_id)
        with b.if_(mv_src.eq(1)):
            b.set_var(state.vfs_res_err, VFS_ERR_BUSY)
            b.stop_this_script()

        # Protect cwd and any ancestor of cwd
        b.set_var(rm_tmp, cwd_id)
        with b.repeat_until(rm_tmp <= 0):
            with b.if_(rm_tmp.eq(mv_src)):
                b.set_var(state.vfs_res_err, VFS_ERR_BUSY)
                b.stop_this_script()
            b.set_var(rm_tmp, state.vfs_parent[rm_tmp])

        b.set_vars(
            [
                (mv_src_type, state.vfs_type[mv_src]),
                (mv_src_name, state.vfs_name[mv_src]),
            ]
        )

        b.call(resolve_proc, dst_p, cwd_id)
        with b.if_(state.vfs_res_err.eq(VFS_OK)):
            b.set_var(mv_dst, state.vfs_res_id)
            with b.if_(mv_dst.eq(mv_src)):
                b.set_vars([(state.vfs_res_id, mv_src), (state.vfs_res_err, VFS_OK)])
                b.stop_this_script()
            with b.if_else(state.vfs_type[mv_dst].eq("d")) as (dst_dir, dst_file):
                with dst_dir:
                    # Cycle check: dst cannot be mv_src or a descendant of mv_src
                    b.set_var(rm_tmp, mv_dst)
                    with b.repeat_until(rm_tmp <= 0):
                        with b.if_(rm_tmp.eq(mv_src)):
                            b.set_var(state.vfs_res_err, VFS_ERR_INVALID)
                            b.stop_this_script()
                        b.set_var(rm_tmp, state.vfs_parent[rm_tmp])
                    b.call(find_child_proc, mv_dst, mv_src_name)
                    with b.if_(vf_id > 0):
                        b.set_var(state.vfs_res_err, VFS_ERR_EXISTS)
                        b.stop_this_script()
                    b.replace_item(state.vfs_parent, mv_src, mv_dst)
                    with b.if_(state.vfs_meta[mv_src].eq("boot")):
                        b.replace_item(state.vfs_meta, mv_src, "user")
                    b.set_vars([(state.vfs_res_id, mv_src), (state.vfs_res_err, VFS_OK)])
                    b.stop_this_script()
                with dst_file:
                    with b.if_(mv_src_type.eq("d")):
                        b.set_var(state.vfs_res_err, VFS_ERR_NOT_DIR)
                        b.stop_this_script()
                    b.set_vars([(mv_par, state.vfs_res_parent), (mv_leaf, state.vfs_res_leaf)])
                    b.replace_item(state.vfs_type, mv_dst, "")
                    b.replace_item(state.vfs_parent, mv_dst, 0)
                    b.replace_item(state.vfs_name, mv_dst, "")
                    b.replace_item(state.vfs_data, mv_dst, "")
                    b.replace_item(state.vfs_meta, mv_dst, "")
                    b.replace_item(state.vfs_parent, mv_src, mv_par)
                    b.replace_item(state.vfs_name, mv_src, mv_leaf)
                    with b.if_(state.vfs_meta[mv_src].eq("boot")):
                        b.replace_item(state.vfs_meta, mv_src, "user")
                    b.set_vars([(state.vfs_res_id, mv_src), (state.vfs_res_err, VFS_OK)])
                    b.stop_this_script()

        with b.if_(
            (state.vfs_res_parent <= 0)
            .or_(state.vfs_res_leaf.eq(""))
            .or_(state.vfs_res_leaf.eq("."))
            .or_(state.vfs_res_leaf.eq(".."))
        ):
            with b.if_(state.vfs_res_err.eq(VFS_OK)):
                b.set_var(state.vfs_res_err, VFS_ERR_INVALID)
            b.stop_this_script()

        b.set_vars([(mv_par, state.vfs_res_parent), (mv_leaf, state.vfs_res_leaf)])
        with b.if_(mv_src_type.eq("d")):
            b.set_var(rm_tmp, mv_par)
            with b.repeat_until(rm_tmp <= 0):
                with b.if_(rm_tmp.eq(mv_src)):
                    b.set_var(state.vfs_res_err, VFS_ERR_INVALID)
                    b.stop_this_script()
                b.set_var(rm_tmp, state.vfs_parent[rm_tmp])
        b.replace_item(state.vfs_parent, mv_src, mv_par)
        b.replace_item(state.vfs_name, mv_src, mv_leaf)
        with b.if_(state.vfs_meta[mv_src].eq("boot")):
            b.replace_item(state.vfs_meta, mv_src, "user")
        b.set_vars([(state.vfs_res_id, mv_src), (state.vfs_res_err, VFS_OK)])

    # 14. cp (copy file to path or into directory)
    with b.def_proc("vfs_cp", ["src_path", "dst_path", "cwd_id"], warp=True) as (cp_proc, args):
        src_p, dst_p, cwd_id = args
        b.call(resolve_proc, src_p, cwd_id)
        with b.if_(state.vfs_res_err.ne(VFS_OK)):
            b.stop_this_script()
        with b.if_(state.vfs_type[state.vfs_res_id].ne("f")):
            b.set_var(state.vfs_res_err, VFS_ERR_IS_DIR)
            b.stop_this_script()

        b.set_vars(
            [
                (cp_src, state.vfs_res_id),
                (cp_name, state.vfs_name[state.vfs_res_id]),
                (cp_data, state.vfs_data[state.vfs_res_id]),
                (cp_meta, "user"),
            ]
        )

        b.call(resolve_proc, dst_p, cwd_id)
        with b.if_(state.vfs_res_err.eq(VFS_OK)):
            b.set_var(cp_dst, state.vfs_res_id)
            with b.if_(cp_dst.eq(cp_src)):
                b.set_vars([(state.vfs_res_id, cp_src), (state.vfs_res_err, VFS_OK)])
                b.stop_this_script()
            with b.if_else(state.vfs_type[cp_dst].eq("f")) as (cp_to_f, cp_to_d):
                with cp_to_f:
                    b.replace_item(state.vfs_data, cp_dst, cp_data)
                    b.replace_item(state.vfs_meta, cp_dst, cp_meta)
                    b.set_vars([(state.vfs_res_id, cp_dst), (state.vfs_res_err, VFS_OK)])
                    b.stop_this_script()
                with cp_to_d:
                    b.call(find_child_proc, cp_dst, cp_name)
                    with b.if_else(vf_id > 0) as (cp_hit, cp_miss):
                        with cp_hit:
                            with b.if_(state.vfs_type[vf_id].eq("d")):
                                b.set_var(state.vfs_res_err, VFS_ERR_IS_DIR)
                                b.stop_this_script()
                            b.replace_item(state.vfs_data, vf_id, cp_data)
                            b.replace_item(state.vfs_meta, vf_id, cp_meta)
                            b.set_vars([(state.vfs_res_id, vf_id), (state.vfs_res_err, VFS_OK)])
                            b.stop_this_script()
                        with cp_miss:
                            b.call(alloc_proc, "f", cp_dst, cp_name, cp_data, cp_meta)
                            b.set_vars([(state.vfs_res_id, va_id), (state.vfs_res_err, VFS_OK)])
                            b.stop_this_script()

        with b.if_(
            (state.vfs_res_parent <= 0)
            .or_(state.vfs_res_leaf.eq(""))
            .or_(state.vfs_res_leaf.eq("."))
            .or_(state.vfs_res_leaf.eq(".."))
        ):
            with b.if_(state.vfs_res_err.eq(VFS_OK)):
                b.set_var(state.vfs_res_err, VFS_ERR_INVALID)
            b.stop_this_script()

        b.call(alloc_proc, "f", state.vfs_res_parent, state.vfs_res_leaf, cp_data, cp_meta)
        b.set_vars([(state.vfs_res_id, va_id), (state.vfs_res_err, VFS_OK)])

    # 15. One-line VFS snapshot export/import (PENOS_SNAP1|)
    with b.def_proc("vfs_snap_enc", ["src"], warp=True) as (snap_enc_proc, args):
        (src_arg,) = args
        b.set_vars([(sn_enc, ""), (sn_len, str_length(src_arg)), (sn_k, 1)])
        with b.repeat_until(sn_k > sn_len):
            b.set_var(sn_ch, letter_of(sn_k, src_arg))
            with b.if_else(join("a", sn_ch).eq("a\\")) as (is_bs, not_bs):
                with is_bs:
                    b.set_var(sn_enc, join(sn_enc, "\\\\"))
                with not_bs:
                    with b.if_else(join("a", sn_ch).eq("a\n")) as (is_nl, not_nl):
                        with is_nl:
                            b.set_var(sn_enc, join(sn_enc, "\\n"))
                        with not_nl:
                            with b.if_(join("a", sn_ch).ne("a\r")):
                                b.set_var(sn_enc, join(sn_enc, sn_ch))
            b.change_var(sn_k, 1)

    with b.def_proc("vfs_snap_save", [], warp=True) as (snap_save_proc, _):
        b.set_vars([(sn_out, "PENOS_SNAP1|"), (sn_cnt, 0), (sn_n, state.vfs_type.length()), (sn_i, 1)])
        with b.if_((state.wm_active.eq(1)).or_(state.os_mode.eq("gui"))):
            b.set_var(sn_data, state.wm_env)
            with b.if_((sn_data.ne("desktop")).and_(sn_data.ne("tilewm"))):
                b.set_var(sn_data, "desktop")
            b.set_var(
                sn_out,
                join(sn_out, join("3:@wm", join(str_length(sn_data), join(":", sn_data)))),
            )
        with b.repeat_until(sn_i > sn_n):
            with b.if_((state.vfs_type[sn_i].eq("f")).and_(state.vfs_meta[sn_i].ne("boot"))):
                b.set_var(sn_top, state.vfs_parent[sn_i])
                with b.repeat_until((sn_top <= 1).or_(state.vfs_parent[sn_top] <= 1)):
                    b.set_var(sn_top, state.vfs_parent[sn_top])
                with b.if_((sn_top <= 1).or_(state.vfs_name[sn_top].ne("tmp"))):
                    b.call(get_path_proc, sn_i)
                    b.set_var(sn_path, state.vfs_res_data)
                    b.call(snap_enc_proc, state.vfs_data[sn_i])
                    b.set_var(
                        sn_out,
                        join(
                            sn_out,
                            join(
                                str_length(sn_path),
                                join(
                                    ":",
                                    join(
                                        sn_path,
                                        join(str_length(sn_enc), join(":", sn_enc)),
                                    ),
                                ),
                            ),
                        ),
                    )
                    b.change_var(sn_cnt, 1)
            b.change_var(sn_i, 1)
        b.set_vars(
            [
                (state.vfs_res_data, sn_out),
                (state.vfs_res_id, sn_cnt),
                (state.vfs_res_err, VFS_OK),
            ]
        )

    with b.def_proc("vfs_snap_load", ["raw"], warp=True) as (snap_load_proc, args):
        (raw_arg,) = args
        b.set_var(sn_len, str_length(raw_arg))
        with b.if_(sn_len < 12):
            b.set_var(state.vfs_res_err, VFS_ERR_INVALID)
            b.stop_this_script()
        b.set_vars([(sn_hdr, ""), (sn_k, 1)])
        with b.repeat(12):
            b.set_var(sn_hdr, join(sn_hdr, letter_of(sn_k, raw_arg)))
            b.change_var(sn_k, 1)
        with b.if_(join("a", sn_hdr).ne("aPENOS_SNAP1|")):
            b.set_var(state.vfs_res_err, VFS_ERR_INVALID)
            b.stop_this_script()

        b.set_vars([(sn_pos, 13), (sn_cnt, 0), (state.snap_wm_env, "")])
        with b.repeat_until(sn_pos > sn_len):
            # 1. Parse <len_path>:
            b.set_vars([(sn_plen, 0), (sn_k, 0)])
            with b.repeat_until((sn_pos > sn_len).or_(join("a", letter_of(sn_pos, raw_arg)).eq("a:"))):
                b.set_var(sn_ch, letter_of(sn_pos, raw_arg))
                with b.if_((not_(contains("0123456789", sn_ch))).or_(join("a", sn_ch).eq("a "))):
                    b.set_var(state.vfs_res_err, VFS_ERR_INVALID)
                    b.stop_this_script()
                b.set_var(sn_plen, sn_plen * 10 + (sn_ch + 0))
                b.change_var(sn_k, 1)
                b.change_var(sn_pos, 1)
            with b.if_((sn_pos > sn_len).or_(sn_k <= 0).or_(sn_plen <= 0).or_(sn_pos + sn_plen > sn_len)):
                b.set_var(state.vfs_res_err, VFS_ERR_INVALID)
                b.stop_this_script()
            b.change_var(sn_pos, 1)

            # 2. Read <path>
            b.set_vars([(sn_path, ""), (sn_slash, 0), (sn_k, 1)])
            with b.repeat(sn_plen):
                b.set_var(sn_ch, letter_of(sn_pos, raw_arg))
                b.set_var(sn_path, join(sn_path, sn_ch))
                with b.if_(join("a", sn_ch).eq("a/")):
                    b.set_var(sn_slash, sn_k)
                b.change_var(sn_k, 1)
                b.change_var(sn_pos, 1)

            # 3. Parse <len_data>:
            b.set_vars([(sn_dlen, 0), (sn_k, 0)])
            with b.repeat_until((sn_pos > sn_len).or_(join("a", letter_of(sn_pos, raw_arg)).eq("a:"))):
                b.set_var(sn_ch, letter_of(sn_pos, raw_arg))
                with b.if_((not_(contains("0123456789", sn_ch))).or_(join("a", sn_ch).eq("a "))):
                    b.set_var(state.vfs_res_err, VFS_ERR_INVALID)
                    b.stop_this_script()
                b.set_var(sn_dlen, sn_dlen * 10 + (sn_ch + 0))
                b.change_var(sn_k, 1)
                b.change_var(sn_pos, 1)
            with b.if_((sn_pos > sn_len).or_(sn_k <= 0).or_(sn_pos + sn_dlen > sn_len)):
                b.set_var(state.vfs_res_err, VFS_ERR_INVALID)
                b.stop_this_script()
            b.change_var(sn_pos, 1)

            # 4. Read and unescape <len_data> bytes
            b.set_vars([(sn_data, ""), (sn_k, 0)])
            with b.repeat_until(sn_k >= sn_dlen):
                b.set_var(sn_ch, letter_of(sn_pos, raw_arg))
                with b.if_else((join("a", sn_ch).eq("a\\")).and_(sn_k + 1 < sn_dlen)) as (es_y, es_n):
                    with es_y:
                        b.set_var(sn_nch, letter_of(sn_pos + 1, raw_arg))
                        with b.if_else(join("a", sn_nch).eq("an")) as (en_y, en_n):
                            with en_y:
                                b.set_var(sn_data, join(sn_data, "\n"))
                                b.change_var(sn_pos, 2)
                                b.change_var(sn_k, 2)
                            with en_n:
                                with b.if_else(join("a", sn_nch).eq("a\\")) as (eb_y, eb_n):
                                    with eb_y:
                                        b.set_var(sn_data, join(sn_data, "\\"))
                                        b.change_var(sn_pos, 2)
                                        b.change_var(sn_k, 2)
                                    with eb_n:
                                        b.set_var(sn_data, join(sn_data, sn_ch))
                                        b.change_var(sn_pos, 1)
                                        b.change_var(sn_k, 1)
                    with es_n:
                        b.set_var(sn_data, join(sn_data, sn_ch))
                        b.change_var(sn_pos, 1)
                        b.change_var(sn_k, 1)

            # 5. Handle system @wm key or restore file (ensuring parent directory exists)
            with b.if_else(join("a", sn_path).eq("a@wm")) as (is_wm, is_file):
                with is_wm:
                    with b.if_((sn_data.eq("desktop")).or_(sn_data.eq("tilewm"))):
                        b.set_var(state.snap_wm_env, sn_data)
                with is_file:
                    with b.if_(sn_slash > 1):
                        b.set_vars([(sn_dir, ""), (sn_k, 1)])
                        with b.repeat(sn_slash - 1):
                            b.set_var(sn_dir, join(sn_dir, letter_of(sn_k, sn_path)))
                            b.change_var(sn_k, 1)
                        b.call(mkdir_proc, sn_dir, 1)
                    b.call(write_proc, sn_path, 1, sn_data, 0, "user")
                    with b.if_(state.vfs_res_err.eq(VFS_OK)):
                        b.change_var(sn_cnt, 1)

        b.set_vars([(state.vfs_res_id, sn_cnt), (state.vfs_res_err, VFS_OK)])

    # Syscall dispatcher (flat early-exit)
    with b.def_proc("vfs_dispatch", [], warp=True) as (dispatch_proc, _):
        with b.if_(state.vfs_req_op.eq(VFS_OP_RESOLVE)):
            b.call(resolve_proc, state.vfs_req_path, state.vfs_req_id)
            b.stop_this_script()
        with b.if_(state.vfs_req_op.eq(VFS_OP_LIST)):
            b.call(list_proc, state.vfs_req_id)
            b.stop_this_script()
        with b.if_(state.vfs_req_op.eq(VFS_OP_GET_PATH)):
            b.call(get_path_proc, state.vfs_req_id)
            b.stop_this_script()
        with b.if_(state.vfs_req_op.eq(VFS_OP_MKDIR)):
            b.call(mkdir_proc, state.vfs_req_path, state.vfs_req_id)
            b.stop_this_script()
        with b.if_(state.vfs_req_op.eq(VFS_OP_TOUCH)):
            b.call(touch_proc, state.vfs_req_path, state.vfs_req_id)
            b.stop_this_script()
        with b.if_(state.vfs_req_op.eq(VFS_OP_READ)):
            b.call(read_proc, state.vfs_req_path, state.vfs_req_id)
            b.stop_this_script()
        with b.if_(state.vfs_req_op.eq(VFS_OP_WRITE)):
            b.call(
                write_proc,
                state.vfs_req_path,
                state.vfs_req_id,
                state.vfs_req_data,
                state.vfs_req_mode,
                state.vfs_req_meta,
            )
            b.stop_this_script()
        with b.if_(state.vfs_req_op.eq(VFS_OP_RM)):
            b.call(rm_proc, state.vfs_req_path, state.vfs_req_id)
            b.stop_this_script()
        with b.if_(state.vfs_req_op.eq(VFS_OP_STAT)):
            b.call(stat_proc)
            b.stop_this_script()
        with b.if_(state.vfs_req_op.eq(VFS_OP_MV)):
            b.call(mv_proc, state.vfs_req_path, state.vfs_req_data, state.vfs_req_id)
            b.stop_this_script()
        with b.if_(state.vfs_req_op.eq(VFS_OP_CP)):
            b.call(cp_proc, state.vfs_req_path, state.vfs_req_data, state.vfs_req_id)
            b.stop_this_script()
        with b.if_(state.vfs_req_op.eq(VFS_OP_SNAP_SAVE)):
            b.call(snap_save_proc)
            b.stop_this_script()
        with b.if_(state.vfs_req_op.eq(VFS_OP_SNAP_LOAD)):
            b.call(snap_load_proc, state.vfs_req_data)
            b.stop_this_script()
        with b.if_(state.vfs_req_op.eq(VFS_OP_INIT)):
            b.call(init_proc)
            b.stop_this_script()

    with b.when_broadcast_received("os:init_core"):
        b.hide()
        b.call(init_proc)

    with b.when_broadcast_received("vfs:call"):
        b.call(dispatch_proc)

    b.auto_layout()
    return sp

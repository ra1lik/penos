"""Local package repository manager (pkg list/info/install/remove) and /etc/pkg.db sync."""
from __future__ import annotations

from dataclasses import dataclass

from sb3gen import BlockBuilder, ProcHandle, Sprite, VarRef, contains, join

from ..config import (
    COL_TERM_ACCENT,
    COL_TERM_AMBER,
    COL_TERM_CYAN,
    COL_TERM_GREEN,
    COL_TERM_MUTED,
    COL_TERM_RED,
    COL_TERM_TEXT,
    VFS_OK,
    VFS_OP_READ,
    VFS_OP_RM,
    VFS_OP_WRITE,
)
from ..shell.shell import _emit_vfs_call
from ..state import ConsoleWriter, OSState

REPO_PACKAGES: list[tuple[str, str, str, str, str]] = [
    ("tree", "1.0.0", "cli", "2.1 KB", "Display VFS directory tree with stats"),
    ("calc", "1.0.0", "cli", "3.4 KB", "Arithmetic expression evaluator (+ - * / %)"),
    ("tilewm", "1.0.0", "wm", "12.4 KB", "Tiling window manager (i3/dwm style)"),
    ("desktop", "1.0.0", "de", "16.8 KB", "Floating overlapping desktop environment"),
]


@dataclass
class PkgManagerProcs:
    pkg_init: ProcHandle
    pkg_reload: ProcHandle
    pkg_cmd: ProcHandle
    is_installed: ProcHandle
    pm_found: VarRef


def build_pkg_manager(
    sp: Sprite, b: BlockBuilder, state: OSState, cw: ConsoleWriter
) -> PkgManagerProcs:
    b.set_column("pkg_mgr", header_note="LOCAL PACKAGE REPOSITORY & /etc/pkg.db")

    pkg_name = sp.add_list("PKG_NAME")
    pkg_ver = sp.add_list("PKG_VER")
    pkg_cat = sp.add_list("PKG_CAT")
    pkg_size = sp.add_list("PKG_SIZE")
    pkg_desc = sp.add_list("PKG_DESC")
    pkg_inst = sp.add_list("PKG_INST")

    pm_i = sp.add_var("pm_i", 0)
    pm_n = sp.add_var("pm_n", 0)
    pm_idx = sp.add_var("pm_idx", 0)
    pm_sub = sp.add_var("pm_sub", "")
    pm_target = sp.add_var("pm_target", "")
    pm_db = sp.add_var("pm_db", "")
    pm_found = sp.add_var("pm_found", 0)

    with b.def_proc("pkg_init", [], warp=True, comment="Load local repo catalog (clean boot).") as (
        init_proc,
        _,
    ):
        b.delete_all(pkg_name)
        b.delete_all(pkg_ver)
        b.delete_all(pkg_cat)
        b.delete_all(pkg_size)
        b.delete_all(pkg_desc)
        b.delete_all(pkg_inst)
        for name, ver, cat, sz, desc in REPO_PACKAGES:
            b.add_to_list(pkg_name, name)
            b.add_to_list(pkg_ver, ver)
            b.add_to_list(pkg_cat, cat)
            b.add_to_list(pkg_size, sz)
            b.add_to_list(pkg_desc, desc)
            b.add_to_list(pkg_inst, 0)
        b.set_var(state.pkg_installed_count, 0)

    with b.def_proc("pkg_sync_db", [], warp=True) as (sync_proc, _):
        b.set_vars([(pm_db, ""), (pm_n, pkg_name.length()), (pm_i, 1)])
        with b.repeat_until(pm_i > pm_n):
            with b.if_(pkg_inst[pm_i].eq(1)):
                with b.if_else(pm_db.eq("")) as (first_db, next_db):
                    with first_db:
                        b.set_var(pm_db, join(pkg_name[pm_i], join("=", pkg_ver[pm_i])))
                    with next_db:
                        b.set_var(
                            pm_db,
                            join(pm_db, join("\n", join(pkg_name[pm_i], join("=", pkg_ver[pm_i])))),
                        )
            b.change_var(pm_i, 1)
        _emit_vfs_call(b, state, VFS_OP_WRITE, 1, "/etc/pkg.db", pm_db, 0, "sys")

    with b.def_proc("pkg_reload", [], warp=True) as (reload_proc, _):
        _emit_vfs_call(b, state, VFS_OP_READ, 1, "/etc/pkg.db")
        b.set_var(pm_db, "")
        with b.if_(state.vfs_res_err.eq(VFS_OK)):
            b.set_var(pm_db, state.vfs_res_data)
        b.set_vars([(state.pkg_installed_count, 0), (pm_n, pkg_name.length()), (pm_i, 1)])
        with b.repeat_until(pm_i > pm_n):
            with b.if_else(contains(pm_db, join(pkg_name[pm_i], "="))) as (pi_y, pi_n):
                with pi_y:
                    b.replace_item(pkg_inst, pm_i, 1)
                    b.change_var(state.pkg_installed_count, 1)
                with pi_n:
                    b.replace_item(pkg_inst, pm_i, 0)
            b.change_var(pm_i, 1)

    with b.def_proc("pkg_is_installed", ["name"], warp=True) as (is_inst_proc, args):
        (name_arg,) = args
        b.set_var(pm_idx, pkg_name.item_num(name_arg))
        with b.if_else((pm_idx > 0).and_(pkg_inst[pm_idx].eq(1))) as (yes_i, no_i):
            with yes_i:
                b.set_var(pm_found, 1)
            with no_i:
                b.set_var(pm_found, 0)

    with b.def_proc(
        "pkg_cmd",
        [],
        warp=True,
        comment="Handle pkg list | info <name> | install <name> | remove <name>.",
    ) as (pkg_cmd_proc, _):
        with b.if_(state.cmd_args.length() < 2):
            cw.write("Usage: pkg <list|info|install|remove> [name]", COL_TERM_CYAN)
            b.stop_this_script()

        b.set_var(pm_sub, state.cmd_args[2])

        # pkg list
        with b.if_(pm_sub.eq("list")):
            b.set_vars([(pm_n, pkg_name.length()), (pm_i, 1)])
            cw.write("PenOS Local Repository:", COL_TERM_CYAN)
            with b.repeat_until(pm_i > pm_n):
                with b.if_else(pkg_inst[pm_i].eq(1)) as (st_inst, st_avail):
                    with st_inst:
                        cw.write(
                            join(
                                "[installed] ",
                                join(
                                    pkg_name[pm_i],
                                    join(" (", join(pkg_ver[pm_i], join(") - ", pkg_desc[pm_i]))),
                                ),
                            ),
                            COL_TERM_GREEN,
                        )
                    with st_avail:
                        cw.write(
                            join(
                                "[available] ",
                                join(
                                    pkg_name[pm_i],
                                    join(" (", join(pkg_ver[pm_i], join(") - ", pkg_desc[pm_i]))),
                                ),
                            ),
                            COL_TERM_MUTED,
                        )
                b.change_var(pm_i, 1)
            b.stop_this_script()

        # pkg info <name>
        with b.if_(pm_sub.eq("info")):
            with b.if_(state.cmd_args.length() < 3):
                cw.write("pkg info: missing package name", COL_TERM_RED)
                b.stop_this_script()
            b.set_var(pm_target, state.cmd_args[3])
            b.set_var(pm_idx, pkg_name.item_num(pm_target))
            with b.if_(pm_idx <= 0):
                cw.write(join("pkg: package not found: ", pm_target), COL_TERM_RED)
                b.stop_this_script()
            cw.write(
                join("Name: ", join(pkg_name[pm_idx], join(" v", pkg_ver[pm_idx]))),
                COL_TERM_ACCENT,
            )
            with b.if_else(pkg_inst[pm_idx].eq(1)) as (in_s, av_s):
                with in_s:
                    cw.write(
                        join("Status: installed (/bin/", join(pkg_name[pm_idx], ")")),
                        COL_TERM_GREEN,
                    )
                with av_s:
                    cw.write("Status: available", COL_TERM_MUTED)
            cw.write(
                join("Category: ", join(pkg_cat[pm_idx], join(" | Size: ", pkg_size[pm_idx]))),
                COL_TERM_TEXT,
            )
            cw.write(join("Desc: ", pkg_desc[pm_idx]), COL_TERM_TEXT)
            b.stop_this_script()

        # pkg install <name>
        with b.if_(pm_sub.eq("install")):
            with b.if_(state.cmd_args.length() < 3):
                cw.write("pkg install: missing package name", COL_TERM_RED)
                b.stop_this_script()
            b.set_var(pm_target, state.cmd_args[3])
            b.set_var(pm_idx, pkg_name.item_num(pm_target))
            with b.if_(pm_idx <= 0):
                cw.write(join("pkg: package not found: ", pm_target), COL_TERM_RED)
                b.stop_this_script()
            with b.if_(pkg_inst[pm_idx].eq(1)):
                cw.write(join("pkg: already installed: ", pkg_name[pm_idx]), COL_TERM_AMBER)
                b.stop_this_script()
            b.replace_item(pkg_inst, pm_idx, 1)
            b.change_var(state.pkg_installed_count, 1)
            _emit_vfs_call(
                b,
                state,
                VFS_OP_WRITE,
                1,
                join("/bin/", pkg_name[pm_idx]),
                join("#!penos-pkg ", join(pkg_name[pm_idx], join(" ", pkg_ver[pm_idx]))),
                0,
                join("pkg:", pkg_name[pm_idx]),
            )
            b.call(sync_proc)
            cw.write(
                join(
                    "Installed ",
                    join(
                        pkg_name[pm_idx],
                        join(" (", join(pkg_ver[pm_idx], join(") -> /bin/", pkg_name[pm_idx]))),
                    ),
                ),
                COL_TERM_GREEN,
            )
            b.stop_this_script()

        # pkg remove <name>
        with b.if_(pm_sub.eq("remove")):
            with b.if_(state.cmd_args.length() < 3):
                cw.write("pkg remove: missing package name", COL_TERM_RED)
                b.stop_this_script()
            b.set_var(pm_target, state.cmd_args[3])
            b.set_var(pm_idx, pkg_name.item_num(pm_target))
            with b.if_(pm_idx <= 0):
                cw.write(join("pkg: package not found: ", pm_target), COL_TERM_RED)
                b.stop_this_script()
            with b.if_(pkg_inst[pm_idx].eq(0)):
                cw.write(join("pkg: not installed: ", pkg_name[pm_idx]), COL_TERM_AMBER)
                b.stop_this_script()
            b.replace_item(pkg_inst, pm_idx, 0)
            b.change_var(state.pkg_installed_count, -1)
            _emit_vfs_call(b, state, VFS_OP_RM, 1, join("/bin/", pkg_name[pm_idx]))
            with b.if_(state.vfs_res_err.ne(VFS_OK)):
                pass
            b.call(sync_proc)
            cw.write(join("Removed ", pkg_name[pm_idx]), COL_TERM_AMBER)
            b.stop_this_script()

        cw.write(join("pkg: unknown subcommand: ", pm_sub), COL_TERM_RED)

    return PkgManagerProcs(
        pkg_init=init_proc,
        pkg_reload=reload_proc,
        pkg_cmd=pkg_cmd_proc,
        is_installed=is_inst_proc,
        pm_found=pm_found,
    )

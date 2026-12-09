"""Pkg sprite assembly: local package manager + runnable repository apps."""
from __future__ import annotations

from sb3gen import BlockBuilder, Project, Sprite

from ..config import COL_TERM_CYAN
from ..state import ConsoleWriter, OSState
from .apps import build_pkg_apps
from .manager import build_pkg_manager


def build_pkg_sprite(project: Project, state: OSState) -> Sprite:
    sp = project.add_sprite("Pkg", visible=False)
    b = BlockBuilder(sp, project)
    cw = ConsoleWriter(sp, b, state)

    mgr = build_pkg_manager(sp, b, state, cw)
    apps = build_pkg_apps(sp, b, state, cw)

    b.set_column("pkg_dispatch", header_note="PKG IPC DISPATCHER")

    with b.def_proc("pkg_dispatch", [], warp=True) as (dispatch_proc, _):
        with b.if_(state.pkg_req_op.eq("pkg")):
            b.call(mgr.pkg_cmd)
            b.set_var(state.pkg_res_found, 1)
            b.stop_this_script()

        with b.if_(state.pkg_req_op.eq("check")):
            b.call(mgr.is_installed, state.pkg_req_cmd)
            b.set_var(state.pkg_res_found, mgr.pm_found)
            b.stop_this_script()

        with b.if_(state.pkg_req_op.eq("exec")):
            with b.if_(state.pkg_req_cmd.eq("tree")):
                b.call(mgr.is_installed, "tree")
                b.set_var(state.pkg_res_found, 1)
                b.call(apps.run_tree)
                b.stop_this_script()
            with b.if_(state.pkg_req_cmd.eq("calc")):
                b.call(mgr.is_installed, "calc")
                b.set_var(state.pkg_res_found, 1)
                b.call(apps.run_calc)
                b.stop_this_script()
            with b.if_(state.pkg_req_cmd.eq("tilewm")):
                b.set_var(state.pkg_res_found, 1)
                cw.write("Run 'startx tilewm' to start tiling WM.", COL_TERM_CYAN)
                b.stop_this_script()
            with b.if_(state.pkg_req_cmd.eq("desktop")):
                b.set_var(state.pkg_res_found, 1)
                cw.write("Run 'startx desktop' to start desktop environment.", COL_TERM_CYAN)
                b.stop_this_script()

        b.set_var(state.pkg_res_found, 0)

    with b.when_broadcast_received("os:init_apps"):
        b.hide()
        b.call(mgr.pkg_init)

    with b.when_broadcast_received("pkg:run"):
        b.call(dispatch_proc)

    with b.when_broadcast_received("pkg:reload"):
        b.call(mgr.pkg_reload)

    b.auto_layout()
    return sp

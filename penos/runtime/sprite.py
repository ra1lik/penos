"""Runtime sprite assembly: multitasking PenScript VM (4 GUI slots + 1 CLI slot)."""
from __future__ import annotations

from sb3gen import BlockBuilder, Project, Sprite, answer, days_since_2000, join, letter_of, str_length

from ..config import (
    COL_TERM_RED,
    DIRTY_FULL,
    KB_BACKSPACE,
    KB_CHAR,
    KB_DELETE,
    KB_DOWN,
    KB_END,
    KB_ENTER,
    KB_ESCAPE,
    KB_HOME,
    KB_LEFT,
    KB_RIGHT,
    KB_SCROLL_DOWN,
    KB_SCROLL_UP,
    KB_UP,
    VFS_OK,
    VFS_OP_READ,
    VM_CSTK_STRIDE,
    VM_MAX_GUI_PROCS,
    VM_MAX_STEPS_CLI,
    VM_MAX_STEPS_GUI,
    VM_NUM_SLOTS,
)
from ..shell.shell import _emit_vfs_call
from ..state import ConsoleWriter, DisplayListWriter, OSState
from .compiler import VMCodeLists, build_compiler_procs
from .vm import build_vm_procs


def build_runtime_sprite(project: Project, state: OSState) -> Sprite:
    sp = project.add_sprite("Runtime", visible=False)
    b = BlockBuilder(sp, project)
    dl = DisplayListWriter(sp, b, state)
    cw = ConsoleWriter(sp, b, state)

    vm = VMCodeLists(
        op=sp.add_list("VM_OP"),
        mode=sp.add_list("VM_MODE"),
        a=sp.add_list("VM_A"),
        b=sp.add_list("VM_B"),
        c=sp.add_list("VM_C"),
        d=sp.add_list("VM_D"),
        e=sp.add_list("VM_E"),
        f=sp.add_list("VM_F"),
        g=sp.add_list("VM_G"),
        vname=sp.add_list("VM_VNAME"),
        vval=sp.add_list("VM_VVAL"),
        sub_name=sp.add_list("VM_SUB_NAME"),
        sub_pc=sp.add_list("VM_SUB_PC"),
        arr=sp.add_list("VM_ARR"),
        cstk=sp.add_list("VM_CSTK"),
        proc_pc_init=sp.add_list("PROC_PC_INIT"),
        proc_pc_tick=sp.add_list("PROC_PC_TICK"),
        proc_pc_draw=sp.add_list("PROC_PC_DRAW"),
        proc_code_len=sp.add_list("PROC_CODE_LEN"),
        proc_arr_len=sp.add_list("PROC_ARR_LEN"),
        proc_cstk_len=sp.add_list("PROC_CSTK_LEN"),
        proc_arg=sp.add_list("PROC_ARG"),
    )

    comp = build_compiler_procs(sp, b, state, vm)
    vm_exec = build_vm_procs(sp, b, state, dl, cw, vm)

    b.set_column("vm_lifecycle", header_note="MULTITASKING LIFECYCLE (PID 0 CLI + PID 1..4 GUI)")

    rt_slot = sp.add_var("rt_slot", 0)
    rt_pid = sp.add_var("rt_pid", 0)
    rt_pslot = sp.add_var("rt_pslot", 0)
    rt_key = sp.add_var("rt_key", "")
    rt_foc = sp.add_var("rt_foc", 0)
    rt_i = sp.add_var("rt_i", 0)
    rt_target_pid = sp.add_var("rt_target_pid", 0)
    rt_spawn_p = sp.add_var("rt_spawn_p", "")
    rt_spawn_a = sp.add_var("rt_spawn_a", "")
    rt_lpath = sp.add_var("rt_lpath", "")
    rt_larg = sp.add_var("rt_larg", "")
    rt_sp = sp.add_var("rt_sp", 0)
    rt_len = sp.add_var("rt_len", 0)
    rt_ch = sp.add_var("rt_ch", "")

    with b.def_proc("rt_launch_file", ["path", "arg"], warp=True) as (launch_proc, args):
        path_arg, arg_in = args
        b.set_vars([(rt_lpath, path_arg), (rt_larg, arg_in)])
        with b.if_(rt_larg.eq("")):
            b.set_vars([(rt_len, str_length(path_arg)), (rt_i, 1), (rt_sp, 0)])
            with b.repeat_until((rt_i > rt_len).or_(rt_sp > 0)):
                b.set_var(rt_ch, letter_of(rt_i, path_arg))
                with b.if_(join("a", rt_ch).eq("a ")):
                    b.set_var(rt_sp, rt_i)
                b.change_var(rt_i, 1)
            with b.if_(rt_sp > 1):
                b.set_vars([(rt_lpath, ""), (rt_i, 1)])
                with b.repeat_until(rt_i >= rt_sp):
                    b.set_var(rt_lpath, join(rt_lpath, letter_of(rt_i, path_arg)))
                    b.change_var(rt_i, 1)
                b.set_var(rt_i, rt_sp + 1)
                with b.repeat_until((rt_i > rt_len).or_(join("a", letter_of(rt_i, path_arg)).ne("a "))):
                    b.change_var(rt_i, 1)
                with b.repeat_until(rt_i > rt_len):
                    b.set_var(rt_larg, join(rt_larg, letter_of(rt_i, path_arg)))
                    b.change_var(rt_i, 1)

        _emit_vfs_call(b, state, VFS_OP_READ, state.sh_cwd_id, rt_lpath)
        with b.if_(state.vfs_res_err.ne(VFS_OK)):
            _emit_vfs_call(b, state, VFS_OP_READ, 1, join("/bin/", join(rt_lpath, ".ps")))
        with b.if_(state.vfs_res_err.ne(VFS_OK)):
            cw.write(join("run: cannot read ", rt_lpath), COL_TERM_RED)
            b.stop_this_script()

        b.call(comp.detect_gui, state.vfs_res_data)
        with b.if_else(comp.is_gui.eq(1)) as (is_gui, is_cli):
            with is_gui:
                with b.if_(state.os_mode.ne("gui")):
                    cw.write(
                        "run: GUI app requires 'startx tilewm' or 'startx desktop'",
                        COL_TERM_RED,
                    )
                    b.stop_this_script()

                # Find free GUI PID slot 1..4
                b.set_vars([(rt_target_pid, 0), (rt_i, 1)])
                with b.repeat_until((rt_i > VM_MAX_GUI_PROCS).or_(rt_target_pid > 0)):
                    with b.if_(state.proc_active[rt_i + 1].eq(0)):
                        b.set_var(rt_target_pid, rt_i)
                    b.change_var(rt_i, 1)

                with b.if_(rt_target_pid <= 0):
                    cw.write(
                        "[vm] max 4 GUI apps running (close one first)",
                        COL_TERM_RED,
                    )
                    b.stop_this_script()

                b.call(comp.compile_src, state.vfs_res_data, rt_target_pid)
                b.set_var(rt_pslot, rt_target_pid + 1)
                b.set_var(state.vm_req_pid, rt_target_pid)
                b.set_vars(
                    [
                        (state.wm_req_op, "open"),
                        (state.wm_req_arg, join("app", rt_target_pid)),
                    ]
                )
                b.broadcast_and_wait("wm:cmd")

                b.call(vm_exec.bind_proc, rt_target_pid)
                with b.if_(rt_larg.ne("")):
                    b.delete_all(state.vm_args)
                b.call(vm_exec.set_args, rt_larg)
                b.set_var(rt_slot, state.win_app.item_num(join("app", rt_target_pid)))
                with b.if_(rt_slot > 0):
                    b.call(
                        vm_exec.sync_sys,
                        state.win_cx[rt_slot],
                        state.win_cy[rt_slot],
                        state.win_cw[rt_slot],
                        state.win_ch[rt_slot],
                        1,
                        "",
                    )
                b.replace_item(state.proc_active, rt_pslot, 1)
                with b.if_(vm.proc_pc_init[rt_pslot] > 0):
                    b.call(vm_exec.run_from, vm.proc_pc_init[rt_pslot], VM_MAX_STEPS_CLI)
                with b.if_(state.proc_active[rt_pslot].eq(1)):
                    b.replace_item(state.proc_dirty, rt_pslot, DIRTY_FULL)
            with is_cli:
                b.call(comp.compile_src, state.vfs_res_data, 0)
                b.call(vm_exec.bind_proc, 0)
                with b.if_(rt_larg.ne("")):
                    b.delete_all(state.vm_args)
                b.call(vm_exec.set_args, rt_larg)
                b.call(vm_exec.sync_sys, 0, 0, state.vp_w, state.vp_h, 1, "")
                b.call(vm_exec.run_from, 1, VM_MAX_STEPS_CLI)

    with b.def_proc("rt_drain_spawns", [], warp=True) as (drain_spawns_proc, _):
        with b.repeat_until(state.vm_spawn_q.length() <= 0):
            b.set_var(rt_spawn_p, state.vm_spawn_q[1])
            b.delete_item(state.vm_spawn_q, 1)
            b.set_var(rt_spawn_a, "")
            with b.if_(state.vm_spawn_args.length() > 0):
                b.set_var(rt_spawn_a, state.vm_spawn_args[1])
                b.delete_item(state.vm_spawn_args, 1)
            b.delete_all(state.vm_args)
            b.call(launch_proc, rt_spawn_p, rt_spawn_a)

    with b.def_proc("rt_handle_cmd", [], warp=True) as (cmd_proc, _):
        with b.if_(state.vm_in_exec.eq(1)):
            cw.write("[vm] recursive script exec blocked", COL_TERM_RED)
            b.stop_this_script()

        with b.if_(state.vm_req_op.eq("kill_pid")):
            b.set_var(rt_pid, state.vm_req_pid + 0)
            with b.if_((rt_pid >= 1).and_(rt_pid <= VM_MAX_GUI_PROCS)):
                b.replace_item(state.proc_active, rt_pid + 1, 0)
                b.replace_item(state.proc_dirty, rt_pid + 1, 0)
            b.stop_this_script()

        with b.if_(state.vm_req_op.eq("run_file")):
            b.set_var(rt_spawn_a, state.vm_req_arg)
            b.set_var(state.vm_req_arg, "")
            b.set_var(state.vm_req_op, "")
            b.call(launch_proc, state.vm_req_path, rt_spawn_a)
            b.call(drain_spawns_proc)

    with b.def_proc("rt_tick", [], warp=True) as (tick_proc, _):
        with b.if_(state.os_mode.ne("gui")):
            b.stop_this_script()

        b.set_var(rt_pid, 1)
        with b.repeat_until(rt_pid > VM_MAX_GUI_PROCS):
            b.set_var(rt_pslot, rt_pid + 1)
            with b.if_(state.proc_active[rt_pslot].eq(1)):
                b.set_var(rt_slot, state.win_app.item_num(join("app", rt_pid)))
                with b.if_else(rt_slot <= 0) as (no_win, has_win):
                    with no_win:
                        b.replace_item(state.proc_active, rt_pslot, 0)
                        b.replace_item(state.proc_dirty, rt_pslot, 0)
                    with has_win:
                        b.call(vm_exec.bind_proc, rt_pid)
                        with b.if_else(state.win_id[rt_slot].eq(state.wm_focus_id)) as (f_y, f_n):
                            with f_y:
                                b.set_var(rt_foc, 1)
                            with f_n:
                                b.set_var(rt_foc, 0)

                        b.set_var(rt_key, "")
                        with b.if_(
                            (state.wm_kb_target.eq(join("app", rt_pid)))
                            .and_(state.kb_evt_type.length() > 0)
                        ):
                            with b.if_(state.kb_evt_type[1].eq(KB_CHAR)):
                                b.set_var(rt_key, state.kb_evt_val[1])
                            with b.if_(state.kb_evt_type[1].eq(KB_ENTER)):
                                b.set_var(rt_key, "enter")
                            with b.if_(state.kb_evt_type[1].eq(KB_BACKSPACE)):
                                b.set_var(rt_key, "backspace")
                            with b.if_(state.kb_evt_type[1].eq(KB_DELETE)):
                                b.set_var(rt_key, "delete")
                            with b.if_((state.kb_evt_type[1].eq(KB_UP)).or_(state.kb_evt_type[1].eq(KB_SCROLL_UP))):
                                b.set_var(rt_key, "up")
                            with b.if_((state.kb_evt_type[1].eq(KB_DOWN)).or_(state.kb_evt_type[1].eq(KB_SCROLL_DOWN))):
                                b.set_var(rt_key, "down")
                            with b.if_(state.kb_evt_type[1].eq(KB_LEFT)):
                                b.set_var(rt_key, "left")
                            with b.if_(state.kb_evt_type[1].eq(KB_RIGHT)):
                                b.set_var(rt_key, "right")
                            with b.if_(state.kb_evt_type[1].eq(KB_ESCAPE)):
                                b.set_var(rt_key, "escape")
                            with b.if_(state.kb_evt_type[1].eq(KB_HOME)):
                                b.set_var(rt_key, "home")
                            with b.if_(state.kb_evt_type[1].eq(KB_END)):
                                b.set_var(rt_key, "end")

                        b.call(
                            vm_exec.sync_sys,
                            state.win_cx[rt_slot],
                            state.win_cy[rt_slot],
                            state.win_cw[rt_slot],
                            state.win_ch[rt_slot],
                            rt_foc,
                            rt_key,
                        )
                        with b.if_(vm.proc_pc_tick[rt_pslot] > 0):
                            b.call(vm_exec.run_from, vm.proc_pc_tick[rt_pslot], VM_MAX_STEPS_GUI)
            b.change_var(rt_pid, 1)

        b.call(drain_spawns_proc)

    with b.def_proc("rt_draw", [], warp=True) as (draw_proc, _):
        b.set_var(rt_pid, letter_of(4, state.vp_app) + 0)
        with b.if_((rt_pid < 1).or_(rt_pid > VM_MAX_GUI_PROCS)):
            b.stop_this_script()
        b.set_var(rt_pslot, rt_pid + 1)
        with b.if_((state.proc_active[rt_pslot].eq(0)).or_(vm.proc_pc_draw[rt_pslot] <= 0)):
            b.stop_this_script()
        b.call(vm_exec.bind_proc, rt_pid)
        b.call(
            vm_exec.sync_sys,
            state.vp_x,
            state.vp_y,
            state.vp_w,
            state.vp_h,
            state.vp_focused,
            "",
        )
        b.call(vm_exec.run_from, vm.proc_pc_draw[rt_pslot], VM_MAX_STEPS_GUI)

    with b.when_broadcast_received("os:init_apps"):
        b.hide()
        b.set_var(state.vm_in_exec, 0)
        for lst in (
            vm.op,
            vm.mode,
            vm.a,
            vm.b,
            vm.c,
            vm.d,
            vm.e,
            vm.f,
            vm.g,
            vm.vname,
            vm.vval,
            vm.sub_name,
            vm.sub_pc,
            vm.arr,
            vm.cstk,
            vm.proc_pc_init,
            vm.proc_pc_tick,
            vm.proc_pc_draw,
            vm.proc_code_len,
            vm.proc_arr_len,
            vm.proc_cstk_len,
            vm.proc_arg,
        ):
            b.delete_all(lst)
        with b.repeat(VM_NUM_SLOTS):
            b.add_to_list(vm.proc_pc_init, 0)
            b.add_to_list(vm.proc_pc_tick, 0)
            b.add_to_list(vm.proc_pc_draw, 0)
            b.add_to_list(vm.proc_code_len, 0)
            b.add_to_list(vm.proc_arr_len, 0)
            b.add_to_list(vm.proc_cstk_len, 0)
            b.add_to_list(vm.proc_arg, "")
        with b.repeat(VM_NUM_SLOTS * VM_CSTK_STRIDE):
            b.add_to_list(vm.cstk, 0)

    with b.when_broadcast_received("os:prompt"):
        b.ask_and_wait(state.prompt_msg)
        b.set_var(state.prompt_res, answer())
        b.broadcast_and_wait("kb:sync")
        b.set_var(state.os_now, (days_since_2000() * 86400) - state.os_boot_t)
        b.set_var(state.os_last_t, state.os_now)

    with b.when_broadcast_received("vm:cmd"):
        b.call(cmd_proc)

    with b.when_broadcast_received("os:tick"):
        b.call(tick_proc)

    with b.when_broadcast_received("app:draw"):
        with b.if_(letter_of(1, state.vp_app).eq("a")):
            b.call(draw_proc)

    b.auto_layout()
    return sp

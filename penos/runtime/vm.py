"""PenScript multi-process bytecode interpreter, syscalls, and segmented heap."""
from __future__ import annotations

from dataclasses import dataclass

from sb3gen import (
    BlockBuilder,
    ProcHandle,
    Sprite,
    VarRef,
    abs_,
    acos,
    asin,
    atan,
    ceil,
    contains,
    cos,
    floor,
    join,
    key_pressed,
    letter_of,
    not_,
    random_num,
    round_,
    sin,
    sqrt,
    str_length,
    tan,
)

from ..config import (
    COL_TERM_RED,
    DIRTY_PARTIAL,
    OS_VERSION,
    VFS_OK,
    VFS_OP_CP,
    VFS_OP_LIST,
    VFS_OP_MKDIR,
    VFS_OP_MV,
    VFS_OP_READ,
    VFS_OP_RM,
    VFS_OP_SNAP_SAVE,
    VFS_OP_STAT,
    VFS_OP_WRITE,
    VM_ARR_STRIDE,
    VM_CODE_STRIDE,
    VM_CSTK_STRIDE,
    VM_OP_ARR_CLEAR,
    VM_OP_ARR_DEL,
    VM_OP_ARR_GET,
    VM_OP_ARR_LEN,
    VM_OP_ARR_POP,
    VM_OP_ARR_PUSH,
    VM_OP_ARR_RESIZE,
    VM_OP_ARR_SET,
    VM_OP_BINOP,
    VM_OP_BOX,
    VM_OP_CALL,
    VM_OP_CFG_GET,
    VM_OP_CFG_RELOAD,
    VM_OP_CFG_SET,
    VM_OP_CIRCLE,
    VM_OP_CLEAR,
    VM_OP_CLIP_GET,
    VM_OP_CLIP_SET,
    VM_OP_EXEC,
    VM_OP_HALT,
    VM_OP_JMP,
    VM_OP_JZ,
    VM_OP_KDOWN,
    VM_OP_LINE,
    VM_OP_PRINT,
    VM_OP_RECT,
    VM_OP_REDRAW,
    VM_OP_RET,
    VM_OP_RGB,
    VM_OP_RING,
    VM_OP_SET,
    VM_OP_STR_FIND,
    VM_OP_STR_SUB,
    VM_OP_SYS_EXPORT,
    VM_OP_SYS_IMPORT_FILE,
    VM_OP_SYS_INFO,
    VM_OP_SYS_OPEN_EDITOR,
    VM_OP_SYS_PROMPT,
    VM_OP_SYS_SET_WM,
    VM_OP_SYS_APP_INSTALL,
    VM_OP_SYS_SNAP_SAVE,
    VM_OP_SYS_SPAWN,
    VM_OP_TEXT,
    VM_OP_TRI,
    VM_OP_UI_BUTTON,
    VM_OP_UI_COLOR,
    VM_OP_UI_HIT,
    VM_OP_UI_PANEL,
    VM_OP_UI_SLIDER,
    VM_OP_UI_TAB,
    VM_OP_UI_TOGGLE,
    VM_OP_UNOP,
    VM_OP_VFS_CP,
    VM_OP_VFS_LIST,
    VM_OP_VFS_LS,
    VM_OP_VFS_MKDIR,
    VM_OP_VFS_MV,
    VM_OP_VFS_READ,
    VM_OP_VFS_RM,
    VM_OP_VFS_STAT,
    VM_OP_VFS_WRITE,
    VM_OP_WIN_CLOSE,
    VM_OP_WIN_TITLE,
    VM_VAR_STRIDE,
)
from ..shell.shell import _emit_vfs_call
from ..state import ConsoleWriter, DisplayListWriter, OSState
from .compiler import VMCodeLists


@dataclass
class VMProcs:
    bind_proc: ProcHandle
    run_from: ProcHandle
    sync_sys: ProcHandle
    set_args: ProcHandle
    cur_pid: VarRef
    cur_slot: VarRef


def build_vm_procs(
    sp: Sprite,
    b: BlockBuilder,
    state: OSState,
    dl: DisplayListWriter,
    cw: ConsoleWriter,
    vm: VMCodeLists,
) -> VMProcs:
    b.set_column("vm_exec", header_note="PENSCRIPT MULTI-PROCESS VM EXECUTOR & SYSCALLS")

    cur_pid = sp.add_var("vm_cur_pid", 0)
    cur_slot = sp.add_var("vm_cur_slot", 1)
    cur_code_base = sp.add_var("vm_cur_cbase", 0)
    cur_code_end = sp.add_var("vm_cur_cend", 0)
    cur_var_base = sp.add_var("vm_cur_vbase", 0)
    cur_arr_base = sp.add_var("vm_cur_abase", 0)
    cur_arr_len = sp.add_var("vm_cur_alen", 0)
    cur_cstk_base = sp.add_var("vm_cur_sbase", 0)
    cur_cstk_len = sp.add_var("vm_cur_slen", 0)
    cur_app_name = sp.add_var("vm_cur_app", "")

    vm_pc = sp.add_var("vm_pc", 1)
    vm_next_pc = sp.add_var("vm_next_pc", 1)
    vm_steps = sp.add_var("vm_steps", 0)
    vm_op_cur = sp.add_var("vm_op_cur", 0)
    vm_m = sp.add_var("vm_m", "")
    vm_ev = sp.add_var("vm_ev", 0)
    va = sp.add_var("vm_va", 0)
    vb = sp.add_var("vm_vb", 0)
    vc = sp.add_var("vm_vc", 0)
    vd = sp.add_var("vm_vd", 0)
    ve = sp.add_var("vm_ve", 0)
    vf = sp.add_var("vm_vf", 0)
    vg = sp.add_var("vm_vg", 0)
    vm_cond = sp.add_var("vm_cond", 0)
    vm_k = sp.add_var("vm_k", 0)
    vm_str = sp.add_var("vm_str", "")
    vm_sub = sp.add_var("vm_sub", "")
    vm_j = sp.add_var("vm_j", 0)
    vm_end = sp.add_var("vm_end", 0)
    vm_ok = sp.add_var("vm_ok", 0)
    ui_hit_v = sp.add_var("ui_hit_v", 0)
    ui_bg = sp.add_var("ui_bg", 0)
    ui_fg = sp.add_var("ui_fg", 0)
    ui_bd = sp.add_var("ui_bd", 0)
    ui_r = sp.add_var("ui_r", 0)
    ui_w = sp.add_var("ui_w", 0)
    ui_t = sp.add_var("ui_t", 0)
    ui_out = sp.add_var("ui_out", 0)
    ui_tx = sp.add_var("ui_tx", 0)
    vm_sc = sp.add_var("vm_sc", 1)
    vm_vw = sp.add_var("vm_vw", 300)
    vm_vh = sp.add_var("vm_vh", 200)
    ui_x = sp.add_var("ui_x", 0)
    ui_y = sp.add_var("ui_y", 0)
    ui_rw = sp.add_var("ui_rw", 0)
    ui_rh = sp.add_var("ui_rh", 0)
    ui_rad = sp.add_var("ui_rad", 0)

    with b.def_proc("rt_bind_proc", ["pid"], warp=True) as (bind_proc, args):
        (pid_arg,) = args
        b.set_var(cur_pid, pid_arg + 0)
        b.set_var(cur_slot, cur_pid + 1)
        b.set_var(cur_code_base, cur_pid * VM_CODE_STRIDE)
        b.set_var(cur_code_end, cur_code_base + vm.proc_code_len[cur_slot])
        b.set_var(cur_var_base, cur_pid * VM_VAR_STRIDE)
        b.set_var(cur_arr_base, cur_pid * VM_ARR_STRIDE)
        b.set_var(cur_arr_len, vm.proc_arr_len[cur_slot])
        b.set_var(cur_cstk_base, cur_pid * VM_CSTK_STRIDE)
        b.set_var(cur_cstk_len, vm.proc_cstk_len[cur_slot])
        b.set_var(cur_app_name, join("app", cur_pid))

    with b.def_proc("vm_arr_ensure", ["need_abs"], warp=True) as (arr_ensure_proc, args):
        (need_abs,) = args
        with b.repeat_until(vm.arr.length() >= need_abs):
            b.add_to_list(vm.arr, 0)

    with b.def_proc("vm_arr_push_val", ["val"], warp=True) as (arr_push_proc, args):
        (val_arg,) = args
        with b.if_(cur_arr_len < VM_ARR_STRIDE):
            b.change_var(cur_arr_len, 1)
            b.call(arr_ensure_proc, cur_arr_base + cur_arr_len)
            b.replace_item(vm.arr, cur_arr_base + cur_arr_len, val_arg)
            b.replace_item(vm.proc_arr_len, cur_slot, cur_arr_len)

    with b.def_proc("vm_set_args", ["arg_str"], warp=True) as (set_args_proc, args):
        (arg_str,) = args
        b.replace_item(vm.proc_arg, cur_slot, arg_str)
        b.replace_item(vm.vval, cur_var_base + 27, arg_str)
        b.set_var(vm_k, state.vm_args.length())
        with b.if_else(vm_k > 0) as (has_vma, no_vma):
            with has_vma:
                b.replace_item(vm.vval, cur_var_base + 17, vm_k)
                for slot_i in range(1, 5):
                    with b.if_else(vm_k >= slot_i) as (has_arg, no_arg):
                        with has_arg:
                            b.replace_item(vm.vval, cur_var_base + 17 + slot_i, state.vm_args[slot_i])
                        with no_arg:
                            b.replace_item(vm.vval, cur_var_base + 17 + slot_i, "")
                with b.if_(arg_str.eq("")):
                    b.replace_item(vm.proc_arg, cur_slot, state.vm_args[1])
                    b.replace_item(vm.vval, cur_var_base + 27, state.vm_args[1])
            with no_vma:
                with b.if_else(arg_str.ne("")) as (has_sa, no_sa):
                    with has_sa:
                        b.replace_item(vm.vval, cur_var_base + 17, 1)
                        b.replace_item(vm.vval, cur_var_base + 18, arg_str)
                        b.replace_item(vm.vval, cur_var_base + 19, "")
                        b.replace_item(vm.vval, cur_var_base + 20, "")
                        b.replace_item(vm.vval, cur_var_base + 21, "")
                    with no_sa:
                        b.replace_item(vm.vval, cur_var_base + 17, 0)
                        b.replace_item(vm.vval, cur_var_base + 18, "")
                        b.replace_item(vm.vval, cur_var_base + 19, "")
                        b.replace_item(vm.vval, cur_var_base + 20, "")
                        b.replace_item(vm.vval, cur_var_base + 21, "")

    with b.def_proc("vm_sync_sys", ["vx", "vy", "vw", "vh", "vfoc", "vkey"], warp=True) as (
        sync_proc,
        args,
    ):
        vx, vy, vw, vh, vfoc, vkey = args
        b.set_var(vm_sc, state.cfg_ui_scale)
        with b.if_((cur_pid <= 0).or_(vm_sc <= 0)):
            b.set_var(vm_sc, 1)
        b.set_vars([(vm_vw, vw / vm_sc), (vm_vh, vh / vm_sc)])
        b.replace_item(vm.vval, cur_var_base + 1, state.os_dt)
        b.replace_item(vm.vval, cur_var_base + 2, state.os_now)
        b.replace_item(vm.vval, cur_var_base + 3, state.os_fps)
        b.replace_item(vm.vval, cur_var_base + 4, vm_vw)
        b.replace_item(vm.vval, cur_var_base + 5, vm_vh)
        b.replace_item(vm.vval, cur_var_base + 6, vfoc)
        b.replace_item(vm.vval, cur_var_base + 7, state.wm_env)
        b.replace_item(vm.vval, cur_var_base + 8, state.sh_cwd_path)
        b.set_vars([(va, (state.ms_x - vx) / vm_sc), (vb, (state.ms_y - vy) / vm_sc)])
        b.replace_item(vm.vval, cur_var_base + 9, va)
        b.replace_item(vm.vval, cur_var_base + 10, vb)
        b.replace_item(vm.vval, cur_var_base + 11, 0)
        b.replace_item(vm.vval, cur_var_base + 12, 0)
        b.replace_item(vm.vval, cur_var_base + 13, 0)
        b.replace_item(vm.vval, cur_var_base + 14, 0)
        with b.if_((state.wm_ms_busy.eq(0)).and_(state.wm_ms_target.eq(cur_app_name))):
            with b.if_(state.ms_down.eq(1)):
                b.replace_item(vm.vval, cur_var_base + 11, 1)
            with b.if_(
                (state.ms_pressed.eq(1))
                .and_(va >= 0)
                .and_(va < vm_vw)
                .and_(vb >= 0)
                .and_(vb < vm_vh)
            ):
                with b.if_else(state.kb_shift.eq(1)) as (sh_c, norm_c):
                    with sh_c:
                        b.replace_item(vm.vval, cur_var_base + 14, 1)
                    with norm_c:
                        b.replace_item(vm.vval, cur_var_base + 12, 1)
            with b.if_(state.ms_released.eq(1)):
                b.replace_item(vm.vval, cur_var_base + 13, 1)

        b.replace_item(vm.vval, cur_var_base + 15, vkey)
        b.replace_item(vm.vval, cur_var_base + 16, state.kb_shift)
        b.replace_item(vm.vval, cur_var_base + 27, vm.proc_arg[cur_slot])
        with b.if_else(state.wm_wheel_target.eq(cur_app_name)) as (wh_y, wh_n):
            with wh_y:
                b.replace_item(vm.vval, cur_var_base + 28, state.ms_wheel)
            with wh_n:
                b.replace_item(vm.vval, cur_var_base + 28, 0)
        b.replace_item(vm.vval, cur_var_base + 29, state.kb_ctrl)

    with b.def_proc("vm_eval", ["raw", "mch"], warp=True) as (eval_proc, args):
        raw, mch = args
        with b.if_else(mch.eq("v")) as (is_v, is_l):
            with is_v:
                b.set_var(vm_ev, vm.vval[raw])
            with is_l:
                b.set_var(vm_ev, raw)

    with b.def_proc("vm_eval_args", ["n"], warp=True) as (eval_args_proc, args):
        (n_arg,) = args
        for k, (col, dst_v) in enumerate(
            [(vm.a, va), (vm.b, vb), (vm.c, vc), (vm.d, vd), (vm.e, ve), (vm.f, vf)],
            start=1,
        ):
            with b.if_(n_arg >= k):
                b.call(eval_proc, col[vm_pc], letter_of(k, vm_m))
                b.set_var(dst_v, vm_ev)

    with b.def_proc("vm_ui_hit", ["rx", "ry", "rw", "rh"], warp=True) as (ui_hit_proc, args):
        rx, ry, rw, rh = args
        b.set_var(ui_hit_v, 0)
        with b.if_((vm.vval[cur_var_base + 6].eq(1)).and_(state.wm_ms_busy.eq(0))):
            b.set_vars([(vm_k, vm.vval[cur_var_base + 9]), (vm_j, vm.vval[cur_var_base + 10])])
            with b.if_(
                (vm_k >= 0)
                .and_(vm_k < vm.vval[cur_var_base + 4])
                .and_(vm_j >= 0)
                .and_(vm_j < vm.vval[cur_var_base + 5])
                .and_(vm_k >= rx)
                .and_(vm_k < rx + rw)
                .and_(vm_j >= ry)
                .and_(vm_j < ry + rh)
            ):
                b.set_var(ui_hit_v, 1)

    with b.def_proc("vm_ui_ctext", ["rx", "ry", "rw", "rh", "txt", "col"], warp=True) as (
        ui_ctext_proc,
        args,
    ):
        rx, ry, rw, rh, txt, col = args
        b.set_var(ui_tx, rx + (rw - str_length(txt) * 6.67) * 0.5)
        with b.if_(ui_tx < rx + 4):
            b.set_var(ui_tx, rx + 4)
        dl.text(txt, state.vp_x + ui_tx * vm_sc, state.vp_y + (ry + (rh - 10) * 0.5) * vm_sc, 10 * vm_sc, col, 1)

    with b.def_proc("vm_step", [], warp=True) as (step_proc, _):
        b.set_vars([(vm_op_cur, vm.op[vm_pc]), (vm_m, vm.mode[vm_pc]), (vm_next_pc, vm_pc + 1)])

        # 1. SET
        with b.if_(vm_op_cur.eq(VM_OP_SET)):
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.replace_item(vm.vval, vm.a[vm_pc], vm_ev)
            b.stop_this_script()

        # 2. UNOP
        with b.if_(vm_op_cur.eq(VM_OP_UNOP)):
            b.set_var(vb, vm.b[vm_pc])
            b.call(eval_proc, vm.c[vm_pc], letter_of(3, vm_m))
            b.set_var(vc, vm_ev)
            with b.if_(vb.eq("neg")):
                b.replace_item(vm.vval, vm.a[vm_pc], 0 - vc)
                b.stop_this_script()
            with b.if_(vb.eq("abs")):
                b.replace_item(vm.vval, vm.a[vm_pc], abs_(vc))
                b.stop_this_script()
            with b.if_(vb.eq("sin")):
                b.replace_item(vm.vval, vm.a[vm_pc], sin(vc))
                b.stop_this_script()
            with b.if_(vb.eq("cos")):
                b.replace_item(vm.vval, vm.a[vm_pc], cos(vc))
                b.stop_this_script()
            with b.if_(vb.eq("tan")):
                b.replace_item(vm.vval, vm.a[vm_pc], tan(vc))
                b.stop_this_script()
            with b.if_(vb.eq("asin")):
                b.replace_item(vm.vval, vm.a[vm_pc], asin(vc))
                b.stop_this_script()
            with b.if_(vb.eq("acos")):
                b.replace_item(vm.vval, vm.a[vm_pc], acos(vc))
                b.stop_this_script()
            with b.if_(vb.eq("atan")):
                b.replace_item(vm.vval, vm.a[vm_pc], atan(vc))
                b.stop_this_script()
            with b.if_(vb.eq("sqrt")):
                b.replace_item(vm.vval, vm.a[vm_pc], sqrt(vc))
                b.stop_this_script()
            with b.if_(vb.eq("floor")):
                b.replace_item(vm.vval, vm.a[vm_pc], floor(vc))
                b.stop_this_script()
            with b.if_(vb.eq("ceil")):
                b.replace_item(vm.vval, vm.a[vm_pc], ceil(vc))
                b.stop_this_script()
            with b.if_(vb.eq("round")):
                b.replace_item(vm.vval, vm.a[vm_pc], round_(vc))
                b.stop_this_script()
            with b.if_(vb.eq("int")):
                with b.if_else(vc >= 0) as (pos_i, neg_i):
                    with pos_i:
                        b.replace_item(vm.vval, vm.a[vm_pc], floor(vc))
                    with neg_i:
                        b.replace_item(vm.vval, vm.a[vm_pc], 0 - floor(0 - vc))
                b.stop_this_script()
            with b.if_(vb.eq("str")):
                b.replace_item(vm.vval, vm.a[vm_pc], join("", vc))
                b.stop_this_script()
            with b.if_(vb.eq("len")):
                b.replace_item(vm.vval, vm.a[vm_pc], str_length(vc))
                b.stop_this_script()
            with b.if_(vb.eq("not")):
                with b.if_else(vc.eq(0)) as (z_y, z_n):
                    with z_y:
                        b.replace_item(vm.vval, vm.a[vm_pc], 1)
                    with z_n:
                        b.replace_item(vm.vval, vm.a[vm_pc], 0)
            b.stop_this_script()

        # 3. BINOP
        with b.if_(vm_op_cur.eq(VM_OP_BINOP)):
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.set_var(vb, vm_ev)
            b.set_var(vc, vm.c[vm_pc])
            b.call(eval_proc, vm.d[vm_pc], letter_of(4, vm_m))
            b.set_var(vd, vm_ev)
            with b.if_(vc.eq("+")):
                b.replace_item(vm.vval, vm.a[vm_pc], vb + vd)
                b.stop_this_script()
            with b.if_(vc.eq("-")):
                b.replace_item(vm.vval, vm.a[vm_pc], vb - vd)
                b.stop_this_script()
            with b.if_(vc.eq("*")):
                b.replace_item(vm.vval, vm.a[vm_pc], vb * vd)
                b.stop_this_script()
            with b.if_(vc.eq("/")):
                with b.if_else(vd.eq(0)) as (dz, nz):
                    with dz:
                        b.replace_item(vm.vval, vm.a[vm_pc], 0)
                    with nz:
                        b.replace_item(vm.vval, vm.a[vm_pc], vb / vd)
                b.stop_this_script()
            with b.if_(vc.eq("//")):
                with b.if_else(vd.eq(0)) as (fdz, fnz):
                    with fdz:
                        b.replace_item(vm.vval, vm.a[vm_pc], 0)
                    with fnz:
                        b.replace_item(vm.vval, vm.a[vm_pc], floor(vb / vd))
                b.stop_this_script()
            with b.if_(vc.eq("%")):
                with b.if_else(vd.eq(0)) as (mz, nmz):
                    with mz:
                        b.replace_item(vm.vval, vm.a[vm_pc], 0)
                    with nmz:
                        b.replace_item(vm.vval, vm.a[vm_pc], vb % vd)
                b.stop_this_script()
            with b.if_(vc.eq("..")):
                b.replace_item(vm.vval, vm.a[vm_pc], join(vb, vd))
                b.stop_this_script()
            with b.if_(vc.eq("rand")):
                b.replace_item(vm.vval, vm.a[vm_pc], random_num(vb, vd))
                b.stop_this_script()
            with b.if_(vc.eq("randf")):
                b.replace_item(
                    vm.vval,
                    vm.a[vm_pc],
                    vb + (random_num(0, 1000000) / 1000000) * (vd - vb),
                )
                b.stop_this_script()
            with b.if_(vc.eq("atan2")):
                with b.if_else(vd > 0) as (x_pos, x_le0):
                    with x_pos:
                        b.replace_item(vm.vval, vm.a[vm_pc], atan(vb / vd))
                    with x_le0:
                        with b.if_else(vd < 0) as (x_neg, x_zero):
                            with x_neg:
                                with b.if_else(vb >= 0) as (y_ge0, y_lt0):
                                    with y_ge0:
                                        b.replace_item(vm.vval, vm.a[vm_pc], atan(vb / vd) + 180)
                                    with y_lt0:
                                        b.replace_item(vm.vval, vm.a[vm_pc], atan(vb / vd) - 180)
                            with x_zero:
                                with b.if_else(vb > 0) as (y_p, y_np):
                                    with y_p:
                                        b.replace_item(vm.vval, vm.a[vm_pc], 90)
                                    with y_np:
                                        with b.if_else(vb < 0) as (y_n, y_z):
                                            with y_n:
                                                b.replace_item(vm.vval, vm.a[vm_pc], -90)
                                            with y_z:
                                                b.replace_item(vm.vval, vm.a[vm_pc], 0)
                b.stop_this_script()
            with b.if_(vc.eq("char")):
                b.replace_item(vm.vval, vm.a[vm_pc], letter_of(vd, vb))
                b.stop_this_script()
            with b.if_(vc.eq("in")):
                with b.if_else(contains(vb, vd)) as (in_y, in_n):
                    with in_y:
                        b.replace_item(vm.vval, vm.a[vm_pc], 1)
                    with in_n:
                        b.replace_item(vm.vval, vm.a[vm_pc], 0)
                b.stop_this_script()
            with b.if_(vc.eq("==")):
                b.set_var(vm_cond, 0)
                with b.if_else(
                    (vb.ne(""))
                    .and_(vd.ne(""))
                    .and_((vb + 0).eq(vb))
                    .and_((vd + 0).eq(vd))
                ) as (beq_num, beq_str):
                    with beq_num:
                        with b.if_(vb.eq(vd)):
                            b.set_var(vm_cond, 1)
                    with beq_str:
                        with b.if_(join("_", vb).eq(join("_", vd))):
                            b.set_var(vm_cond, 1)
                b.replace_item(vm.vval, vm.a[vm_pc], vm_cond)
                b.stop_this_script()
            with b.if_(vc.eq("!=")):
                b.set_var(vm_cond, 0)
                with b.if_else(
                    (vb.ne(""))
                    .and_(vd.ne(""))
                    .and_((vb + 0).eq(vb))
                    .and_((vd + 0).eq(vd))
                ) as (bne_num, bne_str):
                    with bne_num:
                        with b.if_(vb.ne(vd)):
                            b.set_var(vm_cond, 1)
                    with bne_str:
                        with b.if_(join("_", vb).ne(join("_", vd))):
                            b.set_var(vm_cond, 1)
                b.replace_item(vm.vval, vm.a[vm_pc], vm_cond)
                b.stop_this_script()
            with b.if_(vc.eq("<")):
                with b.if_else(vb < vd) as (lt_y, lt_n):
                    with lt_y:
                        b.replace_item(vm.vval, vm.a[vm_pc], 1)
                    with lt_n:
                        b.replace_item(vm.vval, vm.a[vm_pc], 0)
                b.stop_this_script()
            with b.if_(vc.eq(">")):
                with b.if_else(vb > vd) as (gt_y, gt_n):
                    with gt_y:
                        b.replace_item(vm.vval, vm.a[vm_pc], 1)
                    with gt_n:
                        b.replace_item(vm.vval, vm.a[vm_pc], 0)
                b.stop_this_script()
            with b.if_(vc.eq("<=")):
                with b.if_else(vb <= vd) as (le_y, le_n):
                    with le_y:
                        b.replace_item(vm.vval, vm.a[vm_pc], 1)
                    with le_n:
                        b.replace_item(vm.vval, vm.a[vm_pc], 0)
                b.stop_this_script()
            with b.if_(vc.eq(">=")):
                with b.if_else(vb >= vd) as (ge_y, ge_n):
                    with ge_y:
                        b.replace_item(vm.vval, vm.a[vm_pc], 1)
                    with ge_n:
                        b.replace_item(vm.vval, vm.a[vm_pc], 0)
            b.stop_this_script()

        # 4. JMP
        with b.if_(vm_op_cur.eq(VM_OP_JMP)):
            b.set_var(vm_next_pc, vm.a[vm_pc])
            b.stop_this_script()

        # 5. JZ
        with b.if_(vm_op_cur.eq(VM_OP_JZ)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.set_var(vb, vm.b[vm_pc])
            b.call(eval_proc, vm.c[vm_pc], letter_of(3, vm_m))
            b.set_var(vc, vm_ev)
            b.set_var(vm_cond, 0)
            with b.if_(vb.eq("==")):
                with b.if_else(
                    (va.ne(""))
                    .and_(vc.ne(""))
                    .and_((va + 0).eq(va))
                    .and_((vc + 0).eq(vc))
                ) as (num_eq, str_eq):
                    with num_eq:
                        with b.if_(va.eq(vc)):
                            b.set_var(vm_cond, 1)
                    with str_eq:
                        with b.if_(join("_", va).eq(join("_", vc))):
                            b.set_var(vm_cond, 1)
            with b.if_(vb.eq("!=")):
                with b.if_else(
                    (va.ne(""))
                    .and_(vc.ne(""))
                    .and_((va + 0).eq(va))
                    .and_((vc + 0).eq(vc))
                ) as (num_ne, str_ne):
                    with num_ne:
                        with b.if_(va.ne(vc)):
                            b.set_var(vm_cond, 1)
                    with str_ne:
                        with b.if_(join("_", va).ne(join("_", vc))):
                            b.set_var(vm_cond, 1)
            with b.if_(vb.eq("<")):
                with b.if_(va < vc):
                    b.set_var(vm_cond, 1)
            with b.if_(vb.eq(">")):
                with b.if_(va > vc):
                    b.set_var(vm_cond, 1)
            with b.if_(vb.eq("<=")):
                with b.if_(va <= vc):
                    b.set_var(vm_cond, 1)
            with b.if_(vb.eq(">=")):
                with b.if_(va >= vc):
                    b.set_var(vm_cond, 1)
            with b.if_(vm_cond.eq(0)):
                b.set_var(vm_next_pc, vm.d[vm_pc])
            b.stop_this_script()

        # 6. CALL (segmented call stack)
        with b.if_(vm_op_cur.eq(VM_OP_CALL)):
            b.set_var(va, vm.a[vm_pc])
            with b.if_((va > cur_code_base).and_(cur_cstk_len < VM_CSTK_STRIDE)):
                b.change_var(cur_cstk_len, 1)
                b.replace_item(vm.cstk, cur_cstk_base + cur_cstk_len, vm_pc + 1)
                b.replace_item(vm.proc_cstk_len, cur_slot, cur_cstk_len)
                b.set_var(vm_next_pc, va)
            b.stop_this_script()

        # 7. RET
        with b.if_(vm_op_cur.eq(VM_OP_RET)):
            with b.if_else(cur_cstk_len > 0) as (has_r, no_r):
                with has_r:
                    b.set_var(vm_next_pc, vm.cstk[cur_cstk_base + cur_cstk_len])
                    b.change_var(cur_cstk_len, -1)
                    b.replace_item(vm.proc_cstk_len, cur_slot, cur_cstk_len)
                with no_r:
                    b.set_var(vm_next_pc, 0)
            b.stop_this_script()

        # 8. HALT
        with b.if_(vm_op_cur.eq(VM_OP_HALT)):
            b.set_var(vm_next_pc, 0)
            b.stop_this_script()

        # 9-15 & 36. GFX SYSCALLS (strictly inside vp_x/vp_y/vp_w/vp_h, clip-safe)
        with b.if_(vm_op_cur.eq(VM_OP_CLEAR)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            dl.fill_rect(state.vp_x, state.vp_y, state.vp_w, state.vp_h, vm_ev)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_RECT)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.set_var(vb, vm_ev)
            b.call(eval_proc, vm.c[vm_pc], letter_of(3, vm_m))
            b.set_var(vc, vm_ev)
            b.call(eval_proc, vm.d[vm_pc], letter_of(4, vm_m))
            b.set_var(vd, vm_ev)
            b.call(eval_proc, vm.e[vm_pc], letter_of(5, vm_m))
            dl.fill_rect(state.vp_x + va * vm_sc, state.vp_y + vb * vm_sc, vc * vm_sc, vd * vm_sc, vm_ev)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_BOX)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.set_var(vb, vm_ev)
            b.call(eval_proc, vm.c[vm_pc], letter_of(3, vm_m))
            b.set_var(vc, vm_ev)
            b.call(eval_proc, vm.d[vm_pc], letter_of(4, vm_m))
            b.set_var(vd, vm_ev)
            b.call(eval_proc, vm.e[vm_pc], letter_of(5, vm_m))
            b.set_var(ve, vm_ev)
            b.call(eval_proc, vm.f[vm_pc], letter_of(6, vm_m))
            dl.stroke_rect(state.vp_x + va * vm_sc, state.vp_y + vb * vm_sc, vc * vm_sc, vd * vm_sc, ve * vm_sc, vm_ev)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_LINE)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.set_var(vb, vm_ev)
            b.call(eval_proc, vm.c[vm_pc], letter_of(3, vm_m))
            b.set_var(vc, vm_ev)
            b.call(eval_proc, vm.d[vm_pc], letter_of(4, vm_m))
            b.set_var(vd, vm_ev)
            b.call(eval_proc, vm.e[vm_pc], letter_of(5, vm_m))
            b.set_var(ve, vm_ev)
            b.call(eval_proc, vm.f[vm_pc], letter_of(6, vm_m))
            dl.line(state.vp_x + va * vm_sc, state.vp_y + vb * vm_sc, state.vp_x + vc * vm_sc, state.vp_y + vd * vm_sc, ve * vm_sc, vm_ev)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_CIRCLE)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.set_var(vb, vm_ev)
            b.call(eval_proc, vm.c[vm_pc], letter_of(3, vm_m))
            b.set_var(vc, vm_ev)
            b.call(eval_proc, vm.d[vm_pc], letter_of(4, vm_m))
            dl.fill_circle(state.vp_x + va * vm_sc, state.vp_y + vb * vm_sc, vc * vm_sc, vm_ev)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_RING)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.set_var(vb, vm_ev)
            b.call(eval_proc, vm.c[vm_pc], letter_of(3, vm_m))
            b.set_var(vc, vm_ev)
            b.call(eval_proc, vm.d[vm_pc], letter_of(4, vm_m))
            b.set_var(vd, vm_ev)
            b.call(eval_proc, vm.e[vm_pc], letter_of(5, vm_m))
            dl.stroke_circle(state.vp_x + va * vm_sc, state.vp_y + vb * vm_sc, vc * vm_sc, vd * vm_sc, vm_ev)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_TEXT)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.set_var(vb, vm_ev)
            b.call(eval_proc, vm.c[vm_pc], letter_of(3, vm_m))
            b.set_var(vc, vm_ev)
            b.call(eval_proc, vm.d[vm_pc], letter_of(4, vm_m))
            b.set_var(vd, vm_ev)
            b.call(eval_proc, vm.e[vm_pc], letter_of(5, vm_m))
            b.set_var(ve, vm_ev)
            b.call(eval_proc, vm.f[vm_pc], letter_of(6, vm_m))
            dl.text(ve, state.vp_x + va * vm_sc, state.vp_y + vb * vm_sc, vc * vm_sc, vd, vm_ev)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_TRI)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.set_var(vb, vm_ev)
            b.call(eval_proc, vm.c[vm_pc], letter_of(3, vm_m))
            b.set_var(vc, vm_ev)
            b.call(eval_proc, vm.d[vm_pc], letter_of(4, vm_m))
            b.set_var(vd, vm_ev)
            b.call(eval_proc, vm.e[vm_pc], letter_of(5, vm_m))
            b.set_var(ve, vm_ev)
            b.call(eval_proc, vm.f[vm_pc], letter_of(6, vm_m))
            b.set_var(vf, vm_ev)
            b.call(eval_proc, vm.g[vm_pc], letter_of(7, vm_m))
            dl.fill_tri(
                state.vp_x + va * vm_sc,
                state.vp_y + vb * vm_sc,
                state.vp_x + vc * vm_sc,
                state.vp_y + vd * vm_sc,
                state.vp_x + ve * vm_sc,
                state.vp_y + vf * vm_sc,
                vm_ev,
            )
            b.stop_this_script()

        # 35. KDOWN (focus-gated for GUI apps)
        with b.if_(vm_op_cur.eq(VM_OP_KDOWN)):
            with b.if_((cur_pid > 0).and_(vm.vval[cur_var_base + 6].eq(0))):
                b.replace_item(vm.vval, vm.b[vm_pc], 0)
                b.stop_this_script()
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            with b.if_(va.eq("up")):
                b.set_var(va, "up arrow")
            with b.if_(va.eq("down")):
                b.set_var(va, "down arrow")
            with b.if_(va.eq("left")):
                b.set_var(va, "left arrow")
            with b.if_(va.eq("right")):
                b.set_var(va, "right arrow")
            with b.if_else(key_pressed(va)) as (kd_y, kd_n):
                with kd_y:
                    b.replace_item(vm.vval, vm.b[vm_pc], 1)
                with kd_n:
                    b.replace_item(vm.vval, vm.b[vm_pc], 0)
            b.stop_this_script()

        # 16-21. VFS SYSCALLS
        with b.if_(vm_op_cur.eq(VM_OP_VFS_READ)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            _emit_vfs_call(b, state, VFS_OP_READ, state.sh_cwd_id, vm_ev)
            b.replace_item(vm.vval, cur_var_base + 23, state.vfs_res_err)
            with b.if_(state.vfs_res_err.eq(VFS_OK)):
                b.replace_item(vm.vval, vm.b[vm_pc], state.vfs_res_data)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_VFS_WRITE)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.set_var(vb, vm_ev)
            b.call(eval_proc, vm.c[vm_pc], letter_of(3, vm_m))
            _emit_vfs_call(b, state, VFS_OP_WRITE, state.sh_cwd_id, va, vb, vm_ev, "user")
            b.replace_item(vm.vval, cur_var_base + 23, state.vfs_res_err)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_VFS_LIST)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            _emit_vfs_call(b, state, 2, state.sh_cwd_id, vm_ev)
            b.replace_item(vm.vval, cur_var_base + 23, state.vfs_res_err)
            b.set_var(cur_arr_len, 0)
            b.replace_item(vm.proc_arr_len, cur_slot, 0)
            b.replace_item(vm.vval, cur_var_base + 22, 0)
            with b.if_(state.vfs_res_err.eq(VFS_OK)):
                _emit_vfs_call(b, state, VFS_OP_LIST, state.vfs_res_id)
                b.replace_item(vm.vval, cur_var_base + 23, state.vfs_res_err)
                with b.if_(state.vfs_res_err.eq(VFS_OK)):
                    b.set_vars([(vm_k, 1), (va, state.vfs_out_names.length())])
                    with b.repeat_until(vm_k > va):
                        b.call(arr_push_proc, state.vfs_out_names[vm_k])
                        b.change_var(vm_k, 1)
                    b.replace_item(vm.vval, cur_var_base + 22, cur_arr_len)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_VFS_MKDIR)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            _emit_vfs_call(b, state, VFS_OP_MKDIR, state.sh_cwd_id, vm_ev)
            b.replace_item(vm.vval, cur_var_base + 23, state.vfs_res_err)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_VFS_RM)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            _emit_vfs_call(b, state, VFS_OP_RM, state.sh_cwd_id, vm_ev)
            b.replace_item(vm.vval, cur_var_base + 23, state.vfs_res_err)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_VFS_STAT)):
            with b.if_else(vm.b[vm_pc] > 0) as (stat_path, stat_global):
                with stat_path:
                    b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
                    _emit_vfs_call(b, state, 2, state.sh_cwd_id, vm_ev)
                    b.replace_item(vm.vval, cur_var_base + 23, state.vfs_res_err)
                    with b.if_else(state.vfs_res_err.ne(VFS_OK)) as (st_none, st_found):
                        with st_none:
                            b.replace_item(vm.vval, vm.b[vm_pc], "none")
                            b.replace_item(vm.vval, cur_var_base + 22, 0)
                        with st_found:
                            with b.if_else(state.vfs_type[state.vfs_res_id].eq("d")) as (st_d, st_f):
                                with st_d:
                                    b.replace_item(vm.vval, vm.b[vm_pc], "dir")
                                    b.replace_item(vm.vval, cur_var_base + 22, 0)
                                with st_f:
                                    b.replace_item(vm.vval, vm.b[vm_pc], "file")
                                    b.replace_item(
                                        vm.vval,
                                        cur_var_base + 22,
                                        str_length(state.vfs_data[state.vfs_res_id]),
                                    )
                with stat_global:
                    _emit_vfs_call(b, state, VFS_OP_STAT)
                    b.replace_item(vm.vval, cur_var_base + 24, state.vfs_stat_dirs)
                    b.replace_item(vm.vval, cur_var_base + 25, state.vfs_stat_files)
                    b.replace_item(vm.vval, cur_var_base + 26, state.vfs_stat_bytes)
                    b.replace_item(vm.vval, cur_var_base + 23, state.vfs_res_err)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_VFS_LS)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            _emit_vfs_call(b, state, 2, state.sh_cwd_id, vm_ev)
            b.replace_item(vm.vval, cur_var_base + 23, state.vfs_res_err)
            b.replace_item(vm.vval, vm.b[vm_pc], "")
            with b.if_(state.vfs_res_err.eq(VFS_OK)):
                _emit_vfs_call(b, state, VFS_OP_LIST, state.vfs_res_id)
                b.replace_item(vm.vval, cur_var_base + 23, state.vfs_res_err)
                with b.if_(state.vfs_res_err.eq(VFS_OK)):
                    b.set_vars([(vm_str, ""), (vm_k, 1), (va, state.vfs_out_names.length())])
                    with b.repeat_until(vm_k > va):
                        b.set_var(vb, state.vfs_out_names[vm_k])
                        with b.if_(state.vfs_out_types[vm_k].eq("d")):
                            b.set_var(vb, join(vb, "/"))
                        with b.if_else(vm_k.eq(1)) as (ls_first, ls_rest):
                            with ls_first:
                                b.set_var(vm_str, vb)
                            with ls_rest:
                                b.set_var(vm_str, join(vm_str, join("\n", vb)))
                        b.change_var(vm_k, 1)
                    b.replace_item(vm.vval, vm.b[vm_pc], vm_str)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_VFS_MV)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            _emit_vfs_call(b, state, VFS_OP_MV, state.sh_cwd_id, va, vm_ev)
            b.replace_item(vm.vval, cur_var_base + 23, state.vfs_res_err)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_VFS_CP)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            _emit_vfs_call(b, state, VFS_OP_CP, state.sh_cwd_id, va, vm_ev)
            b.replace_item(vm.vval, cur_var_base + 23, state.vfs_res_err)
            b.stop_this_script()

        # 40-46. STRING, COLOR, CLIPBOARD, EXPORT & SPAWN SYSCALLS
        with b.if_(vm_op_cur.eq(VM_OP_STR_SUB)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.set_var(vb, floor(vm_ev))
            with b.if_(vb < 0):
                b.set_var(vb, 0)
            b.call(eval_proc, vm.c[vm_pc], letter_of(3, vm_m))
            b.set_var(vc, floor(vm_ev))
            b.set_var(vd, str_length(va))
            with b.if_((vc <= 0).or_(vb >= vd)):
                b.replace_item(vm.vval, vm.d[vm_pc], "")
                b.stop_this_script()
            b.set_vars([(vm_k, vb + 1), (vm_end, vb + vc), (vm_str, "")])
            with b.if_(vm_end > vd):
                b.set_var(vm_end, vd)
            with b.repeat_until(vm_k > vm_end):
                b.set_var(vm_str, join(vm_str, letter_of(vm_k, va)))
                b.change_var(vm_k, 1)
            b.replace_item(vm.vval, vm.d[vm_pc], vm_str)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_STR_FIND)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.set_var(vm_sub, vm_ev)
            b.call(eval_proc, vm.c[vm_pc], letter_of(3, vm_m))
            b.set_var(vc, floor(vm_ev))
            with b.if_(vc < 0):
                b.set_var(vc, 0)
            b.set_vars([(vd, str_length(va)), (ve, str_length(vm_sub))])
            with b.if_(ve <= 0):
                with b.if_else(vc <= vd) as (emp_ok, emp_no):
                    with emp_ok:
                        b.replace_item(vm.vval, vm.d[vm_pc], vc)
                    with emp_no:
                        b.replace_item(vm.vval, vm.d[vm_pc], -1)
                b.stop_this_script()
            with b.if_((vc + ve > vd).or_(not_(contains(va, vm_sub)))):
                b.replace_item(vm.vval, vm.d[vm_pc], -1)
                b.stop_this_script()
            b.set_vars([(vm_k, vc + 1), (vm_end, vd - ve + 1)])
            with b.repeat_until(vm_k > vm_end):
                b.set_vars([(vm_ok, 1), (vm_j, 1)])
                with b.repeat_until((vm_j > ve).or_(vm_ok.eq(0))):
                    with b.if_(
                        join("_", letter_of(vm_k + vm_j - 1, va)).ne(
                            join("_", letter_of(vm_j, vm_sub))
                        )
                    ):
                        b.set_var(vm_ok, 0)
                    b.change_var(vm_j, 1)
                with b.if_(vm_ok.eq(1)):
                    b.replace_item(vm.vval, vm.d[vm_pc], vm_k - 1)
                    b.stop_this_script()
                b.change_var(vm_k, 1)
            b.replace_item(vm.vval, vm.d[vm_pc], -1)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_RGB)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, floor(vm_ev))
            b.clamp_var(va, 0, 255)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.set_var(vb, floor(vm_ev))
            b.clamp_var(vb, 0, 255)
            b.call(eval_proc, vm.c[vm_pc], letter_of(3, vm_m))
            b.set_var(vc, floor(vm_ev))
            b.clamp_var(vc, 0, 255)
            hex_d = "0123456789abcdef"
            b.set_var(
                vm_str,
                join(
                    "#",
                    join(
                        letter_of(floor(va / 16) + 1, hex_d),
                        join(
                            letter_of((va % 16) + 1, hex_d),
                            join(
                                letter_of(floor(vb / 16) + 1, hex_d),
                                join(
                                    letter_of((vb % 16) + 1, hex_d),
                                    join(
                                        letter_of(floor(vc / 16) + 1, hex_d),
                                        letter_of((vc % 16) + 1, hex_d),
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
            )
            b.replace_item(vm.vval, vm.d[vm_pc], vm_str)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_CLIP_SET)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_vars([(state.sys_clipboard, vm_ev), (state.os_clipboard, vm_ev)])
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_CLIP_GET)):
            b.replace_item(vm.vval, vm.a[vm_pc], state.sys_clipboard)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_CFG_GET)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_vars([(state.cfg_req_op, "get"), (state.cfg_req_key, vm_ev)])
            b.broadcast_and_wait("cfg:call")
            b.replace_item(vm.vval, vm.b[vm_pc], state.cfg_res_val)
            b.replace_item(vm.vval, cur_var_base + 23, state.cfg_res_err)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_CFG_SET)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.set_vars([(state.cfg_req_op, "set"), (state.cfg_req_key, va), (state.cfg_req_val, vm_ev)])
            b.broadcast_and_wait("cfg:call")
            b.replace_item(vm.vval, cur_var_base + 23, state.cfg_res_err)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_CFG_RELOAD)):
            b.broadcast_and_wait("cfg:reload")
            b.replace_item(vm.vval, cur_var_base + 23, 0)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_SYS_EXPORT)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(state.exp_title, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            b.set_var(state.exp_data, vm_ev)
            b.broadcast_and_wait("os:export")
            b.replace_item(vm.vval, cur_var_base + 23, 0)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_SYS_SPAWN)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            with b.if_else(state.os_mode.eq("gui")) as (sp_ok, sp_no):
                with sp_ok:
                    b.add_to_list(state.vm_spawn_q, va)
                    b.add_to_list(state.vm_spawn_args, vm_ev)
                    b.replace_item(vm.vval, cur_var_base + 23, 0)
                with sp_no:
                    b.replace_item(vm.vval, cur_var_base + 23, 1)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_SYS_INFO)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_vars([(va, vm_ev), (vm_str, ""), (vm_ok, 1)])
            with b.if_(va.eq("ver")):
                b.set_vars([(vm_str, OS_VERSION), (vm_ok, 0)])
            with b.if_(va.eq("fps")):
                b.set_vars([(vm_str, state.os_fps), (vm_ok, 0)])
            with b.if_(va.eq("wm")):
                b.set_var(vm_ok, 0)
                with b.if_else((state.os_mode.eq("gui")).and_(state.wm_env.ne(""))) as (wm_g, wm_t):
                    with wm_g:
                        b.set_var(vm_str, state.wm_env)
                    with wm_t:
                        b.set_var(vm_str, "tty")
            with b.if_((va.eq("vfs_files")).or_(va.eq("vfs_bytes"))):
                _emit_vfs_call(b, state, VFS_OP_STAT)
                b.set_var(vm_ok, 0)
                with b.if_else(va.eq("vfs_files")) as (si_vf, si_vb):
                    with si_vf:
                        b.set_var(vm_str, state.vfs_stat_files)
                    with si_vb:
                        b.set_var(vm_str, state.vfs_stat_bytes)
            with b.if_(va.eq("uptime")):
                b.set_var(vm_str, floor(state.os_now))
                with b.if_(vm_str < 0):
                    b.set_var(vm_str, 0)
                b.set_var(vm_ok, 0)
            b.replace_item(vm.vval, vm.b[vm_pc], vm_str)
            b.replace_item(vm.vval, cur_var_base + 23, vm_ok)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_SYS_SNAP_SAVE)):
            _emit_vfs_call(b, state, VFS_OP_SNAP_SAVE)
            b.set_vars([(state.exp_title, "VFS Snapshot"), (state.exp_data, state.vfs_res_data)])
            b.broadcast_and_wait("os:export")
            b.replace_item(vm.vval, cur_var_base + 22, state.vfs_res_id)
            b.replace_item(vm.vval, cur_var_base + 23, state.vfs_res_err)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_SYS_APP_INSTALL)):
            b.set_var(state.app_install_pending, 1)
            b.replace_item(vm.vval, cur_var_base + 23, 0)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_SYS_PROMPT)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_vars([(state.prompt_msg, vm_ev), (state.prompt_res, "")])
            b.broadcast_and_wait("os:prompt")
            b.replace_item(vm.vval, vm.b[vm_pc], state.prompt_res)
            b.replace_item(vm.vval, cur_var_base + 23, 0)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_SYS_OPEN_EDITOR)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            with b.if_else(state.os_mode.eq("gui")) as (oe_ok, oe_no):
                with oe_ok:
                    b.add_to_list(state.vm_spawn_q, "/bin/editor.ps")
                    b.add_to_list(state.vm_spawn_args, vm_ev)
                    b.replace_item(vm.vval, cur_var_base + 23, 0)
                with oe_no:
                    b.replace_item(vm.vval, cur_var_base + 23, 1)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_SYS_IMPORT_FILE)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_vars([(state.imp_dir, vm_ev), (state.imp_path, ""), (state.imp_pending, 1)])
            b.replace_item(vm.vval, cur_var_base + 23, 0)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_SYS_SET_WM)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_vars([(va, vm_ev), (vm_ok, 0)])
            with b.if_((va.eq("desktop")).or_(va.eq("tilewm"))):
                b.set_vars(
                    [
                        (state.pkg_req_op, "check"),
                        (state.pkg_req_cmd, va),
                        (state.pkg_res_found, 0),
                    ]
                )
                b.broadcast_and_wait("pkg:run")
                with b.if_(state.pkg_res_found.eq(1)):
                    b.set_var(vm_ok, 1)
                    with b.if_((state.os_mode.ne("gui")).or_(state.wm_env.ne(va))):
                        b.set_vars([(state.wm_req_op, "set_wm"), (state.wm_req_arg, va)])
                        b.broadcast_and_wait("wm:cmd")
            with b.if_(vm.b[vm_pc] > 0):
                b.replace_item(vm.vval, vm.b[vm_pc], vm_ok)
            b.replace_item(vm.vval, cur_var_base + 22, vm_ok)
            b.replace_item(vm.vval, cur_var_base + 23, 1 - vm_ok)
            b.stop_this_script()

        # 22-26. SYSTEM & WM SYSCALLS
        with b.if_(vm_op_cur.eq(VM_OP_PRINT)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            cw.write(va, vm_ev)
            b.set_var(state.app_dirty_term, 2)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_WIN_TITLE)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(state.vm_app_title, vm_ev)
            b.set_var(state.vm_req_pid, cur_pid)
            b.set_vars([(state.wm_req_op, "set_title"), (state.wm_req_arg, vm_ev)])
            b.broadcast_and_wait("wm:cmd")
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_WIN_CLOSE)):
            b.replace_item(state.proc_active, cur_slot, 0)
            b.replace_item(state.proc_dirty, cur_slot, 0)
            b.set_var(state.vm_req_pid, cur_pid)
            b.set_vars([(state.wm_req_op, "close_app"), (state.wm_req_arg, "")])
            b.broadcast_and_wait("wm:cmd")
            b.set_var(vm_next_pc, 0)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_EXEC)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(state.sh_ext_cmd, vm_ev)
            b.broadcast_and_wait("sh:exec_ext")
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_REDRAW)):
            with b.if_(state.proc_dirty[cur_slot].eq(0)):
                b.replace_item(state.proc_dirty, cur_slot, DIRTY_PARTIAL)
            b.stop_this_script()

        # 27-34. SEGMENTED HEAP / ARRAY SYSCALLS (O(1) inside cur_arr_base)
        with b.if_(vm_op_cur.eq(VM_OP_ARR_CLEAR)):
            b.set_var(cur_arr_len, 0)
            b.replace_item(vm.proc_arr_len, cur_slot, 0)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_ARR_PUSH)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.call(arr_push_proc, vm_ev)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_ARR_POP)):
            with b.if_else(cur_arr_len > 0) as (ok_pop, empty_pop):
                with ok_pop:
                    b.replace_item(vm.vval, vm.a[vm_pc], vm.arr[cur_arr_base + cur_arr_len])
                    b.change_var(cur_arr_len, -1)
                    b.replace_item(vm.proc_arr_len, cur_slot, cur_arr_len)
                with empty_pop:
                    b.replace_item(vm.vval, vm.a[vm_pc], 0)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_ARR_GET)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            with b.if_else((vm_ev >= 1).and_(vm_ev <= cur_arr_len)) as (ok_g, bad_g):
                with ok_g:
                    b.replace_item(vm.vval, vm.b[vm_pc], vm.arr[cur_arr_base + vm_ev])
                with bad_g:
                    b.replace_item(vm.vval, vm.b[vm_pc], 0)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_ARR_SET)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.call(eval_proc, vm.b[vm_pc], letter_of(2, vm_m))
            with b.if_((va >= 1).and_(va <= cur_arr_len)):
                b.replace_item(vm.arr, cur_arr_base + va, vm_ev)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_ARR_LEN)):
            b.replace_item(vm.vval, vm.a[vm_pc], cur_arr_len)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_ARR_RESIZE)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, floor(vm_ev))
            b.clamp_var(va, 0, VM_ARR_STRIDE)
            with b.if_(va > cur_arr_len):
                b.call(arr_ensure_proc, cur_arr_base + va)
                b.set_var(vm_k, cur_arr_len + 1)
                with b.repeat_until(vm_k > va):
                    b.replace_item(vm.arr, cur_arr_base + vm_k, 0)
                    b.change_var(vm_k, 1)
            b.set_var(cur_arr_len, va)
            b.replace_item(vm.proc_arr_len, cur_slot, cur_arr_len)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_ARR_DEL)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            with b.if_((va >= 1).and_(va <= cur_arr_len)):
                b.set_var(vm_k, va)
                with b.repeat_until(vm_k >= cur_arr_len):
                    b.replace_item(vm.arr, cur_arr_base + vm_k, vm.arr[cur_arr_base + vm_k + 1])
                    b.change_var(vm_k, 1)
                b.change_var(cur_arr_len, -1)
                b.replace_item(vm.proc_arr_len, cur_slot, cur_arr_len)
            b.stop_this_script()

        # 50-56. IMMEDIATE-MODE UI & THEME SYSCALLS
        with b.if_(vm_op_cur.eq(VM_OP_UI_COLOR)):
            b.call(eval_proc, vm.a[vm_pc], letter_of(1, vm_m))
            b.set_var(va, vm_ev)
            b.set_var(ui_bg, state.th_on_surface)
            for role, th_var in (
                ("bg", state.th_surf_low),
                ("surface", state.th_surf_high),
                ("card", state.th_surf_def),
                ("text", state.th_on_surface),
                ("muted", state.th_muted),
                ("accent", state.th_primary),
                ("accent_text", state.th_on_primary),
                ("border", state.th_outline_var),
            ):
                with b.if_(va.eq(role)):
                    b.set_var(ui_bg, th_var)
            b.replace_item(vm.vval, vm.b[vm_pc], ui_bg)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_UI_HIT)):
            b.call(eval_args_proc, 4)
            b.call(ui_hit_proc, va, vb, vc, vd)
            b.replace_item(vm.vval, vm.e[vm_pc], ui_hit_v)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_UI_PANEL)):
            b.call(eval_args_proc, 5)
            b.set_vars([
                (ui_x, state.vp_x + va * vm_sc),
                (ui_y, state.vp_y + vb * vm_sc),
                (ui_rw, vc * vm_sc),
                (ui_rh, vd * vm_sc),
                (ui_rad, state.cfg_win_radius * vm_sc),
            ])
            dl.fill_rrect(ui_x, ui_y, ui_rw, ui_rh, ui_rad, state.th_surf_def)
            dl.stroke_rrect(ui_x, ui_y, ui_rw, ui_rh, ui_rad, vm_sc, state.th_outline_var)
            with b.if_(join("a", ve).ne("a")):
                dl.text(
                    ve,
                    ui_x + 8 * vm_sc,
                    ui_y + 5 * vm_sc,
                    10 * vm_sc,
                    state.th_on_surface,
                    1,
                )
                with b.if_((vd >= 24).and_(vc > 12)):
                    dl.line(
                        ui_x + 6 * vm_sc,
                        ui_y + 19 * vm_sc,
                        ui_x + (vc - 6) * vm_sc,
                        ui_y + 19 * vm_sc,
                        vm_sc,
                        state.th_outline_var,
                    )
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_UI_BUTTON)):
            b.call(eval_args_proc, 6)
            b.call(ui_hit_proc, va, vb, vc, vd)
            b.set_vars([
                (ui_x, state.vp_x + va * vm_sc),
                (ui_y, state.vp_y + vb * vm_sc),
                (ui_rw, vc * vm_sc),
                (ui_rh, vd * vm_sc),
                (ui_rad, state.cfg_win_radius * vm_sc),
            ])
            with b.if_else(vf.ne(0)) as (btn_p, btn_s):
                with btn_p:
                    with b.if_else(ui_hit_v.eq(1)) as (bp_h, bp_n):
                        with bp_h:
                            b.set_var(ui_bg, state.th_primary_hov)
                        with bp_n:
                            b.set_var(ui_bg, state.th_primary)
                    b.set_var(ui_fg, state.th_on_primary)
                    dl.fill_rrect(ui_x, ui_y, ui_rw, ui_rh, ui_rad, ui_bg)
                with btn_s:
                    with b.if_else(ui_hit_v.eq(1)) as (bs_h, bs_n):
                        with bs_h:
                            b.set_vars([(ui_bg, state.th_surf_hover), (ui_bd, state.th_outline)])
                        with bs_n:
                            b.set_vars([(ui_bg, state.th_surf_high), (ui_bd, state.th_outline_var)])
                    b.set_var(ui_fg, state.th_on_surface)
                    dl.fill_rrect(ui_x, ui_y, ui_rw, ui_rh, ui_rad, ui_bg)
                    dl.stroke_rrect(ui_x, ui_y, ui_rw, ui_rh, ui_rad, vm_sc, ui_bd)
            b.call(ui_ctext_proc, va, vb, vc, vd, ve, ui_fg)
            with b.if_else((ui_hit_v.eq(1)).and_(vm.vval[cur_var_base + 12].eq(1))) as (bc_y, bc_n):
                with bc_y:
                    b.replace_item(vm.vval, vm.g[vm_pc], 1)
                with bc_n:
                    b.replace_item(vm.vval, vm.g[vm_pc], 0)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_UI_TOGGLE)):
            b.call(eval_args_proc, 4)
            b.set_var(ui_w, 32)
            with b.if_(join("a", vd).ne("a")):
                b.set_var(ui_w, 38 + str_length(vd) * 6.67 + 4)
            b.call(ui_hit_proc, va, vb, ui_w, 16)
            b.set_var(ui_out, vc)
            with b.if_((ui_hit_v.eq(1)).and_(vm.vval[cur_var_base + 12].eq(1))):
                with b.if_else(vc.ne(0)) as (tg_1, tg_0):
                    with tg_1:
                        b.set_var(ui_out, 0)
                    with tg_0:
                        b.set_var(ui_out, 1)
            with b.if_else(state.cfg_win_radius > 0) as (tr_y, tr_n):
                with tr_y:
                    b.set_var(ui_rad, 8 * vm_sc)
                with tr_n:
                    b.set_var(ui_rad, 0)
            b.set_vars([
                (ui_x, state.vp_x + va * vm_sc),
                (ui_y, state.vp_y + vb * vm_sc),
                (ui_rw, 32 * vm_sc),
                (ui_rh, 16 * vm_sc),
            ])
            with b.if_else(ui_out.ne(0)) as (to_on, to_off):
                with to_on:
                    with b.if_else(ui_hit_v.eq(1)) as (ton_h, ton_n):
                        with ton_h:
                            b.set_var(ui_bg, state.th_primary_hov)
                        with ton_n:
                            b.set_var(ui_bg, state.th_primary)
                    dl.fill_rrect(ui_x, ui_y, ui_rw, ui_rh, ui_rad, ui_bg)
                    dl.fill_circle(ui_x + 24 * vm_sc, ui_y + 8 * vm_sc, 5.5 * vm_sc, state.th_on_primary)
                with to_off:
                    with b.if_else(ui_hit_v.eq(1)) as (toff_h, toff_n):
                        with toff_h:
                            b.set_var(ui_bg, state.th_surf_hover)
                        with toff_n:
                            b.set_var(ui_bg, state.th_surf_high)
                    dl.fill_rrect(ui_x, ui_y, ui_rw, ui_rh, ui_rad, ui_bg)
                    dl.stroke_rrect(ui_x, ui_y, ui_rw, ui_rh, ui_rad, vm_sc, state.th_outline)
                    dl.fill_circle(ui_x + 8 * vm_sc, ui_y + 8 * vm_sc, 4.5 * vm_sc, state.th_muted)
            with b.if_(join("a", vd).ne("a")):
                dl.text(vd, ui_x + 38 * vm_sc, ui_y + 3 * vm_sc, 10 * vm_sc, state.th_on_surface, 1)
            b.replace_item(vm.vval, vm.e[vm_pc], ui_out)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_UI_SLIDER)):
            b.call(eval_args_proc, 6)
            b.set_var(ui_out, vd)
            b.call(ui_hit_proc, va - 4, vb, vc + 8, 16)
            with b.if_(
                (ui_hit_v.eq(1))
                .and_((vm.vval[cur_var_base + 11].eq(1)).or_(vm.vval[cur_var_base + 12].eq(1)))
                .and_(vc > 0)
            ):
                b.set_var(ui_t, (vm.vval[cur_var_base + 9] - va) / vc)
                b.clamp_var(ui_t, 0, 1)
                b.set_var(ui_out, ve + ui_t * (vf - ve))
            with b.if_else(vf.ne(ve)) as (sl_nz, sl_z):
                with sl_nz:
                    b.set_var(ui_t, (ui_out - ve) / (vf - ve))
                with sl_z:
                    b.set_var(ui_t, 0)
            b.clamp_var(ui_t, 0, 1)
            b.set_var(ui_w, ui_t * vc)
            dl.fill_rrect(
                state.vp_x + va * vm_sc,
                state.vp_y + (vb + 6) * vm_sc,
                vc * vm_sc,
                4 * vm_sc,
                2 * vm_sc,
                state.th_surf_high,
            )
            with b.if_(ui_w >= 1):
                dl.fill_rrect(
                    state.vp_x + va * vm_sc,
                    state.vp_y + (vb + 6) * vm_sc,
                    ui_w * vm_sc,
                    4 * vm_sc,
                    2 * vm_sc,
                    state.th_primary,
                )
            with b.if_else(ui_hit_v.eq(1)) as (sl_h, sl_n):
                with sl_h:
                    b.set_var(ui_bg, state.th_primary_hov)
                with sl_n:
                    b.set_var(ui_bg, state.th_primary)
            dl.fill_circle(
                state.vp_x + (va + ui_w) * vm_sc,
                state.vp_y + (vb + 8) * vm_sc,
                5.5 * vm_sc,
                ui_bg,
            )
            b.replace_item(vm.vval, vm.g[vm_pc], ui_out)
            b.stop_this_script()

        with b.if_(vm_op_cur.eq(VM_OP_UI_TAB)):
            b.call(eval_args_proc, 6)
            b.call(ui_hit_proc, va, vb, vc, vd)
            with b.if_else(state.cfg_win_radius > 0) as (tbr_y, tbr_n):
                with tbr_y:
                    b.set_var(ui_rad, vd * 0.5 * vm_sc)
                with tbr_n:
                    b.set_var(ui_rad, 0)
            b.set_vars([
                (ui_x, state.vp_x + va * vm_sc),
                (ui_y, state.vp_y + vb * vm_sc),
                (ui_rw, vc * vm_sc),
                (ui_rh, vd * vm_sc),
            ])
            with b.if_else(vf.ne(0)) as (tb_on, tb_off):
                with tb_on:
                    with b.if_else(ui_hit_v.eq(1)) as (tbon_h, tbon_n):
                        with tbon_h:
                            b.set_var(ui_bg, state.th_primary_hov)
                        with tbon_n:
                            b.set_var(ui_bg, state.th_primary)
                    b.set_var(ui_fg, state.th_on_primary)
                    dl.fill_rrect(ui_x, ui_y, ui_rw, ui_rh, ui_rad, ui_bg)
                with tb_off:
                    with b.if_else(ui_hit_v.eq(1)) as (tboff_h, tboff_n):
                        with tboff_h:
                            b.set_vars([(ui_bg, state.th_surf_hover), (ui_fg, state.th_on_surface)])
                        with tboff_n:
                            b.set_vars([(ui_bg, state.th_surf_def), (ui_fg, state.th_muted)])
                    dl.fill_rrect(ui_x, ui_y, ui_rw, ui_rh, ui_rad, ui_bg)
                    dl.stroke_rrect(ui_x, ui_y, ui_rw, ui_rh, ui_rad, vm_sc, state.th_outline_var)
            b.call(ui_ctext_proc, va, vb, vc, vd, ve, ui_fg)
            with b.if_else((ui_hit_v.eq(1)).and_(vm.vval[cur_var_base + 12].eq(1))) as (tc_y, tc_n):
                with tc_y:
                    b.replace_item(vm.vval, vm.g[vm_pc], 1)
                with tc_n:
                    b.replace_item(vm.vval, vm.g[vm_pc], 0)

    with b.def_proc("vm_run_from", ["start_pc", "max_steps"], warp=True) as (run_proc, args):
        start_pc, max_steps = args
        with b.if_((start_pc <= cur_code_base).or_(start_pc > cur_code_end)):
            b.stop_this_script()

        b.set_var(cur_cstk_len, 0)
        b.replace_item(vm.proc_cstk_len, cur_slot, 0)
        b.set_vars([(state.vm_in_exec, 1), (vm_pc, start_pc), (vm_steps, 0)])
        with b.repeat_until(
            (vm_pc <= cur_code_base).or_(vm_pc > cur_code_end).or_(vm_steps >= max_steps)
        ):
            b.call(step_proc)
            b.set_var(vm_pc, vm_next_pc)
            b.change_var(vm_steps, 1)

        with b.if_(vm_steps >= max_steps):
            cw.write("[vm] step limit exceeded", COL_TERM_RED)
            b.replace_item(vm.vval, cur_var_base + 23, "STEP_LIMIT")
            with b.if_(cur_pid > 0):
                b.replace_item(state.proc_active, cur_slot, 0)

        b.set_var(state.vm_in_exec, 0)

    return VMProcs(
        bind_proc=bind_proc,
        run_from=run_proc,
        sync_sys=sync_proc,
        set_args=set_args_proc,
        cur_pid=cur_pid,
        cur_slot=cur_slot,
    )

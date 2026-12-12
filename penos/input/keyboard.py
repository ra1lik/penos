"""Keyboard input sprite with 2-key rollover, Shift case handling, and dt auto-repeat."""
from __future__ import annotations

from sb3gen import (
    BlockBuilder,
    Project,
    Sprite,
    abs_,
    join,
    key_pressed,
    letter_of,
    mouse_down,
    mouse_x,
    mouse_y,
    not_,
    round_,
)

from ..config import (
    HALF_H,
    HALF_W,
    KB_BACKSPACE,
    KB_CHAR,
    KB_DELETE,
    KB_DOWN,
    KB_END,
    KB_ENTER,
    KB_ESCAPE,
    KB_HOME,
    KB_LEFT,
    KB_REPEAT_DELAY,
    KB_REPEAT_RATE,
    KB_RIGHT,
    KB_SCROLL_DOWN,
    KB_SCROLL_UP,
    KB_UP,
    MS_DRAG_THRESH,
    SCREEN_H,
    SCREEN_W,
)
from ..state import OSState


def build_input_sprite(project: Project, state: OSState) -> Sprite:
    sp = project.add_sprite("Input", visible=False)
    b = BlockBuilder(sp, project)
    b.set_column("input", header_note="KEYBOARD SCANNER, ROLLOVER & DT AUTO-REPEAT")

    special_entries: list[tuple[str, str, str, int, int]] = [
        ("backspace", "", "", KB_BACKSPACE, 1),
        ("delete", "", "", KB_DELETE, 1),
        ("enter", "", "", KB_ENTER, 0),
        ("escape", "", "", KB_ESCAPE, 0),
        ("home", "", "", KB_HOME, 0),
        ("end", "", "", KB_END, 0),
        ("up arrow", "", "", KB_UP, 1),
        ("down arrow", "", "", KB_DOWN, 1),
        ("left arrow", "", "", KB_LEFT, 1),
        ("right arrow", "", "", KB_RIGHT, 1),
        ("space", " ", " ", KB_CHAR, 1),
    ]
    letters_lo = "abcdefghijklmnopqrstuvwxyz"
    letters_hi = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    digits_syms = "0123456789-=/.,;'[]\\`!@#$%^&*()_+{}|:\"<>?~"
    kb_n = len(special_entries) + len(letters_lo) + len(digits_syms)

    kb_scan = sp.add_list("KB_SCAN")
    kb_out = sp.add_list("KB_OUT")
    kb_shift_out = sp.add_list("KB_SHIFT_OUT")
    kb_type = sp.add_list("KB_TYPE")
    kb_rep = sp.add_list("KB_REP")
    kb_down = sp.add_list("KB_DOWN")

    kb_i = sp.add_var("kb_i", 0)
    kb_is_down = sp.add_var("kb_is_down", 0)
    kb_active_i = sp.add_var("kb_active_i", 0)
    kb_rep_t = sp.add_var("kb_rep_t", 0)
    kb_repeating = sp.add_var("kb_repeating", 0)
    kb_any_prev = sp.add_var("kb_any_prev", 0)
    kb_rep_cnt = sp.add_var("kb_rep_cnt", 0)
    kb_et = sp.add_var("kb_et", 0)
    kb_ch = sp.add_var("kb_ch", "")

    ms_nx = sp.add_var("ms_nx", 320)
    ms_ny = sp.add_var("ms_ny", 180)
    ms_cur_down = sp.add_var("ms_cur_down", 0)
    ms_prev_down = sp.add_var("ms_prev_down", 0)

    with b.def_proc("kb_init", [], warp=True, comment="Initialize keyboard keymap tables.") as (
        kb_init_proc,
        _,
    ):
        b.delete_all(kb_scan)
        b.delete_all(kb_out)
        b.delete_all(kb_shift_out)
        b.delete_all(kb_type)
        b.delete_all(kb_rep)
        b.delete_all(kb_down)
        for scan, out_c, shift_c, etype, rep in special_entries:
            b.add_to_list(kb_scan, scan)
            b.add_to_list(kb_out, out_c)
            b.add_to_list(kb_shift_out, shift_c)
            b.add_to_list(kb_type, etype)
            b.add_to_list(kb_rep, rep)
            b.add_to_list(kb_down, 0)

        b.set_var(kb_i, 1)
        with b.repeat(len(letters_lo)):
            b.set_var(kb_ch, letter_of(kb_i, letters_lo))
            b.add_to_list(kb_scan, kb_ch)
            b.add_to_list(kb_out, kb_ch)
            b.add_to_list(kb_shift_out, letter_of(kb_i, letters_hi))
            b.add_to_list(kb_type, KB_CHAR)
            b.add_to_list(kb_rep, 1)
            b.add_to_list(kb_down, 0)
            b.change_var(kb_i, 1)

        b.set_var(kb_i, 1)
        with b.repeat(len(digits_syms)):
            b.set_var(kb_ch, letter_of(kb_i, digits_syms))
            b.add_to_list(kb_scan, kb_ch)
            b.add_to_list(kb_out, kb_ch)
            b.add_to_list(kb_shift_out, kb_ch)
            b.add_to_list(kb_type, KB_CHAR)
            b.add_to_list(kb_rep, 1)
            b.add_to_list(kb_down, 0)
            b.change_var(kb_i, 1)
        b.set_vars(
            [
                (kb_active_i, 0),
                (kb_rep_t, 0),
                (kb_repeating, 0),
                (kb_any_prev, 0),
                (state.kb_shift, 0),
                (state.kb_ctrl, 0),
            ]
        )

    with b.def_proc(
        "kb_emit",
        ["idx"],
        warp=True,
        comment="Push a keyboard event into Stage KB_EVT_* lists.",
    ) as (kb_emit_proc, args):
        (idx,) = args
        b.set_var(kb_et, kb_type[idx])

        with b.if_(kb_et.eq(KB_CHAR)):
            b.add_to_list(state.kb_evt_type, KB_CHAR)
            with b.if_else(state.kb_shift.eq(1)) as (sh_on, sh_off):
                with sh_on:
                    b.add_to_list(state.kb_evt_val, kb_shift_out[idx])
                with sh_off:
                    b.add_to_list(state.kb_evt_val, kb_out[idx])
            b.stop_this_script()

        with b.if_((kb_et.eq(KB_UP)).and_(state.kb_shift.eq(1))):
            b.add_to_list(state.kb_evt_type, KB_SCROLL_UP)
            b.add_to_list(state.kb_evt_val, "")
            b.stop_this_script()

        with b.if_((kb_et.eq(KB_DOWN)).and_(state.kb_shift.eq(1))):
            b.add_to_list(state.kb_evt_type, KB_SCROLL_DOWN)
            b.add_to_list(state.kb_evt_val, "")
            b.stop_this_script()

        b.add_to_list(state.kb_evt_type, kb_et)
        b.add_to_list(state.kb_evt_val, "")

    with b.def_proc(
        "kb_poll",
        [],
        warp=True,
        comment="Poll keyboard with fast idle exit and dt-driven auto-repeat.",
    ) as (kb_poll_proc, _):
        b.delete_all(state.kb_evt_type)
        b.delete_all(state.kb_evt_val)

        with b.if_else(key_pressed("shift")) as (sh_down, sh_up):
            with sh_down:
                b.set_var(state.kb_shift, 1)
            with sh_up:
                b.set_var(state.kb_shift, 0)

        with b.if_else(key_pressed(join("control", ""))) as (ct_down, ct_up):
            with ct_down:
                b.set_var(state.kb_ctrl, 1)
            with ct_up:
                b.set_var(state.kb_ctrl, 0)

        with b.if_(
            key_pressed("any")
            .or_(key_pressed("backspace"))
            .or_(key_pressed("delete"))
            .or_(key_pressed("enter"))
            .or_(key_pressed("escape"))
            .or_(key_pressed("home"))
            .or_(key_pressed("end"))
        ):
            b.set_var(kb_any_prev, 1)

            b.set_var(kb_i, 1)
            with b.repeat(kb_n):
                with b.if_else(key_pressed(kb_scan[kb_i])) as (k_down, k_up):
                    with k_down:
                        b.set_var(kb_is_down, 1)
                    with k_up:
                        b.set_var(kb_is_down, 0)

                with b.if_((kb_is_down.eq(1)).and_(kb_down[kb_i].eq(0))):
                    b.call(kb_emit_proc, kb_i)
                    with b.if_(kb_rep[kb_i].eq(1)):
                        b.set_vars([(kb_active_i, kb_i), (kb_rep_t, 0), (kb_repeating, 0)])

                with b.if_(kb_down[kb_i].ne(kb_is_down)):
                    b.replace_item(kb_down, kb_i, kb_is_down)
                b.change_var(kb_i, 1)

            with b.if_(kb_active_i > 0):
                with b.if_else(kb_down[kb_active_i].eq(0)) as (rel, held):
                    with rel:
                        b.set_vars([(kb_active_i, 0), (kb_rep_t, 0), (kb_repeating, 0)])
                    with held:
                        b.change_var(kb_rep_t, state.os_dt)
                        with b.if_else(kb_repeating.eq(0)) as (wait_delay, do_repeat):
                            with wait_delay:
                                with b.if_(kb_rep_t >= KB_REPEAT_DELAY):
                                    b.change_var(kb_rep_t, -KB_REPEAT_DELAY)
                                    b.set_var(kb_repeating, 1)
                                    b.call(kb_emit_proc, kb_active_i)
                            with do_repeat:
                                b.set_var(kb_rep_cnt, 0)
                                with b.repeat_until(
                                    (kb_rep_t < KB_REPEAT_RATE).or_(kb_rep_cnt >= 4)
                                ):
                                    b.change_var(kb_rep_t, -KB_REPEAT_RATE)
                                    b.call(kb_emit_proc, kb_active_i)
                                    b.change_var(kb_rep_cnt, 1)
                                with b.if_(kb_rep_t >= KB_REPEAT_RATE):
                                    b.set_var(kb_rep_t, 0)
            b.stop_this_script()

        # Idle fast path
        with b.if_(kb_any_prev.eq(1)):
            b.set_var(kb_i, 1)
            with b.repeat(kb_n):
                with b.if_(kb_down[kb_i].ne(0)):
                    b.replace_item(kb_down, kb_i, 0)
                b.change_var(kb_i, 1)
            b.set_vars([(kb_active_i, 0), (kb_rep_t, 0), (kb_repeating, 0), (kb_any_prev, 0)])

    with b.def_proc(
        "ms_poll",
        [],
        warp=True,
        comment="Poll mouse coordinates (0..639 x 0..359), button edges, drag, and wheel.",
    ) as (ms_poll_proc, _):
        b.set_vars([(state.ms_wheel, state.mwheel_acc), (state.mwheel_acc, 0)])
        b.set_var(ms_nx, round_(mouse_x() + HALF_W))
        b.clamp_var(ms_nx, 0, SCREEN_W - 1)
        b.set_var(ms_ny, round_(HALF_H - mouse_y()))
        b.clamp_var(ms_ny, 0, SCREEN_H - 1)

        b.set_var(state.ms_dx, ms_nx - state.ms_x)
        b.set_var(state.ms_dy, ms_ny - state.ms_y)
        with b.if_else((state.ms_dx.ne(0)).or_(state.ms_dy.ne(0))) as (moved_y, moved_n):
            with moved_y:
                b.set_var(state.ms_moved, 1)
            with moved_n:
                b.set_var(state.ms_moved, 0)
        b.set_vars([(state.ms_x, ms_nx), (state.ms_y, ms_ny)])

        b.set_var(ms_prev_down, state.ms_down)
        with b.if_else(mouse_down()) as (d_y, d_n):
            with d_y:
                b.set_var(ms_cur_down, 1)
            with d_n:
                b.set_var(ms_cur_down, 0)

        with b.if_else((ms_cur_down.eq(1)).and_(ms_prev_down.eq(0))) as (pr_y, pr_n):
            with pr_y:
                b.set_vars(
                    [
                        (state.ms_pressed, 1),
                        (state.ms_press_x, ms_nx),
                        (state.ms_press_y, ms_ny),
                        (state.ms_dragging, 0),
                    ]
                )
            with pr_n:
                b.set_var(state.ms_pressed, 0)

        with b.if_else((ms_cur_down.eq(0)).and_(ms_prev_down.eq(1))) as (rel_y, rel_n):
            with rel_y:
                b.set_vars([(state.ms_released, 1), (state.ms_dragging, 0)])
            with rel_n:
                b.set_var(state.ms_released, 0)

        b.set_var(state.ms_down, ms_cur_down)
        with b.if_((ms_cur_down.eq(1)).and_(state.ms_dragging.eq(0))):
            with b.if_(
                (abs_(ms_nx - state.ms_press_x) >= MS_DRAG_THRESH).or_(
                    abs_(ms_ny - state.ms_press_y) >= MS_DRAG_THRESH
                )
            ):
                b.set_var(state.ms_dragging, 1)

    with b.def_proc(
        "kb_sync",
        [],
        warp=True,
        comment="Sync physical key/mouse state after modal ask_and_wait so held Enter does not leak.",
    ) as (kb_sync_proc, _):
        b.delete_all(state.kb_evt_type)
        b.delete_all(state.kb_evt_val)
        b.set_var(kb_i, 1)
        with b.repeat(kb_n):
            with b.if_else(key_pressed(kb_scan[kb_i])) as (kd_y, kd_n):
                with kd_y:
                    b.replace_item(kb_down, kb_i, 1)
                with kd_n:
                    b.replace_item(kb_down, kb_i, 0)
            b.change_var(kb_i, 1)
        b.set_vars(
            [
                (kb_active_i, 0),
                (kb_rep_t, 0),
                (kb_repeating, 0),
                (kb_any_prev, 1),
                (state.ms_pressed, 0),
                (state.ms_released, 0),
                (state.ms_dragging, 0),
                (state.mwheel_acc, 0),
                (state.ms_wheel, 0),
            ]
        )

    with b.when_broadcast_received("os:init_core"):
        b.hide()
        b.call(kb_init_proc)
        b.set_vars(
            [
                (state.ms_x, HALF_W),
                (state.ms_y, HALF_H),
                (state.ms_dx, 0),
                (state.ms_dy, 0),
                (state.ms_moved, 0),
                (state.ms_down, 0),
                (state.ms_pressed, 0),
                (state.ms_released, 0),
                (state.ms_dragging, 0),
                (state.ms_press_x, HALF_W),
                (state.ms_press_y, HALF_H),
                (state.mwheel_acc, 0),
                (state.ms_wheel, 0),
            ]
        )

    with b.when_broadcast_received("os:input"):
        b.call(kb_poll_proc)
        b.call(ms_poll_proc)

    with b.when_broadcast_received("kb:sync"):
        b.call(kb_sync_proc)

    with b.when_key_pressed(
        "up arrow",
        comment="Mouse wheel UP detection: hat fires without physical key pressed.",
    ):
        with b.if_(not_(key_pressed("up arrow"))):
            b.change_var(state.mwheel_acc, 1)

    with b.when_key_pressed(
        "down arrow",
        comment="Mouse wheel DOWN detection: hat fires without physical key pressed.",
    ):
        with b.if_(not_(key_pressed("down arrow"))):
            b.change_var(state.mwheel_acc, -1)

    b.auto_layout()
    return sp

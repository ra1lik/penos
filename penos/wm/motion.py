"""Material 3 Expressive Motion constants, easing curves, and reference state machine."""
from __future__ import annotations

from dataclasses import dataclass

from ..config import (
    DESK_BAR_H,
    DESK_DOCK_W,
    DESK_DOCK_X,
    DESK_HDR_H,
    DESK_WIN_R,
    SCREEN_H,
    SCREEN_W,
)

# M3 Expressive Motion timing & curve parameters
ANIM_SPRING_S = 1.15

ANIM_OPEN_DUR = 0.20
ANIM_OPEN_SCALE = 0.86
ANIM_OPEN_DY = 12

ANIM_CLOSE_DUR = 0.14
ANIM_CLOSE_SCALE = 0.84
ANIM_CLOSE_DY = 10

ANIM_MORPH_DUR = 0.22

ANIM_LNCH_OPEN_DUR = 0.18
ANIM_LNCH_CLOSE_DUR = 0.13
ANIM_LNCH_HOV_DUR = 0.10
ANIM_LNCH_MIN_H = 24
ANIM_LNCH_OFF_Y = 10

ANIM_DOCK_DUR = 0.18

ANIM_EXP_DUR = 0.16
ANIM_EXP_Y_SHOW = 6
ANIM_EXP_Y_HIDE = -28


def clamp(val: float, lo: float, hi: float) -> float:
    if val < lo:
        return lo
    if val > hi:
        return hi
    return val


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def anim_progress(now: float, t0: float, dur: float) -> float:
    """Compute clamped [0, 1] animation progress from real-time timer."""
    if dur <= 0.0:
        return 1.0
    return clamp((now - t0) / dur, 0.0, 1.0)


def ease_spring(t: float, s: float = ANIM_SPRING_S) -> float:
    """M3 Expressive Spring (easeOutBack with mild ~4.9% overshoot at s=1.15)."""
    t = clamp(t, 0.0, 1.0)
    u = t - 1.0
    return 1.0 + (s + 1.0) * (u * u * u) + s * (u * u)


def ease_out_cubic(t: float) -> float:
    """Emphasized Decelerate: 1 - (1 - t)^3."""
    t = clamp(t, 0.0, 1.0)
    u = 1.0 - t
    return 1.0 - u * u * u


def ease_in_quad(t: float) -> float:
    """Emphasized Accelerate: t^2."""
    t = clamp(t, 0.0, 1.0)
    return t * t


def dock_tab_rect(dock_ids: list[int], focus_id: int) -> tuple[float, float] | None:
    """Compute (x, w) of focused window pill in Floating Dock using stable DOCK_IDS order."""
    n = len(dock_ids)
    if n <= 0 or focus_id <= 0 or focus_id not in dock_ids:
        return None
    idx = dock_ids.index(focus_id)
    tw = int(412 // n) - 4
    tw = max(44, min(80, tw))
    tx = 90 + idx * (tw + 4)
    return float(tx), float(tw)


@dataclass
class _SimWin:
    wid: int
    x: float
    y: float
    w: float
    h: float
    maxed: bool = False
    rx: float = 0.0
    ry: float = 0.0
    rw: float = 0.0
    rh: float = 0.0


class MotionSim:
    """Reference state machine mirroring Session's M3 Expressive Motion transitions."""

    def __init__(self) -> None:
        self.wins: list[_SimWin] = []
        self.dock_ids: list[int] = []
        self.focus_id: int = 0
        self.next_id: int = 1
        self.full_dirty: bool = False
        self.sc_valid: bool = False
        self.sc_excluded_id: int = 0

        # Active window morph/open (wa_*)
        self.wa_kind: int = 0  # 0=none, 1=open, 2=morph
        self.wa_snap: int = 0
        self.wa_win_id: int = 0
        self.wa_t0: float = 0.0
        self.wa_dur: float = 0.0
        self.wa_sx = self.wa_sy = self.wa_sw = self.wa_sh = self.wa_sr = self.wa_er = 0.0
        self.wa_cx = self.wa_cy = self.wa_cw = self.wa_ch = self.wa_cr = 0.0
        self.wa_px = self.wa_py = self.wa_pw = self.wa_ph = 0.0

        # Closing window slot (wc_*)
        self.wc_active: int = 0  # 0=none, 1=closing, 2=finish-erase
        self.wc_t0: float = 0.0
        self.wc_sx = self.wc_sy = self.wc_sw = self.wc_sh = self.wc_sr = 0.0
        self.wc_ex = self.wc_ey = self.wc_ew = self.wc_eh = 0.0
        self.wc_cx = self.wc_cy = self.wc_cw = self.wc_ch = self.wc_cr = 0.0
        self.wc_px = self.wc_py = self.wc_pw = self.wc_ph = 0.0

        # App Launcher + hover slide
        self.lnch_open: int = 0
        self.lnch_h: float = 120.0
        self.lnch_y: float = float(SCREEN_H - DESK_BAR_H - 120)
        self.lnch_anim: int = 0  # 0=idle, 1=open, 2=close, 3=finish-erase, 4=finish-draw
        self.lnch_t0: float = 0.0
        self.lnch_sh: float = float(ANIM_LNCH_MIN_H)
        self.lnch_soff: float = float(ANIM_LNCH_OFF_Y)
        self.lnch_ch: float = 0.0
        self.lnch_coff: float = 0.0
        self.lnch_cy: float = self.lnch_y
        self.lnch_py: float = self.lnch_y
        self.lnch_ph: float = 0.0

        self.lh_active: int = 0  # 0=idle, 1=sliding, 2=finish
        self.lh_vis: int = 0
        self.lh_t0: float = 0.0
        self.lh_sy = self.lh_ey = self.lh_cy = 0.0

        # Dock active pill slide
        self.dk_active: int = 0  # 0=idle, 1=sliding, 2=finish
        self.dk_has_pill: int = 0
        self.dk_t0: float = 0.0
        self.dk_sx = self.dk_sw = self.dk_ex = self.dk_ew = self.dk_cx = self.dk_cw = 0.0

        # Export banner slide
        self.exp_active: int = 0
        self.exp_prev_active: int = 0
        self.exp_anim: int = 0  # 0=idle, 1=show, 2=hide, 3=finish-erase, 4=finish-draw
        self.exp_t0: float = 0.0
        self.exp_sy = self.exp_ey = self.exp_cy = self.exp_py = float(ANIM_EXP_Y_HIDE)

    def _find_win(self, wid: int) -> _SimWin | None:
        for w in self.wins:
            if w.wid == wid:
                return w
        return None

    def cancel_wa(self) -> None:
        if self.wa_kind > 0:
            self.wa_kind = 0
            self.wa_snap = 0
            self.wa_win_id = 0
            self.sc_excluded_id = 0
            self.full_dirty = True

    def sync_dock_pill(self, now: float, animate: bool = True) -> None:
        rect = dock_tab_rect(self.dock_ids, self.focus_id)
        if rect is None:
            self.dk_has_pill = 0
            self.dk_active = 0
            return
        tx, tw = rect
        if not animate or self.dk_has_pill == 0:
            self.dk_has_pill = 1
            self.dk_active = 0
            self.dk_sx = self.dk_ex = self.dk_cx = tx
            self.dk_sw = self.dk_ew = self.dk_cw = tw
            return
        self.dk_sx = self.dk_cx
        self.dk_sw = self.dk_cw
        self.dk_ex = tx
        self.dk_ew = tw
        self.dk_t0 = now
        self.dk_active = 1

    def open_window(self, now: float, x: float, y: float, w: float, h: float) -> int:
        self.cancel_wa()
        wid = self.next_id
        self.next_id += 1
        win = _SimWin(wid=wid, x=x, y=y, w=w, h=h, rx=x, ry=y, rw=w, rh=h)
        self.wins.append(win)
        self.dock_ids.append(wid)
        self.focus_id = wid
        self.sync_dock_pill(now, animate=True)

        self.wa_kind = 1
        self.wa_snap = 1
        self.wa_win_id = wid
        self.wa_t0 = now
        self.wa_dur = ANIM_OPEN_DUR
        self.wa_sw = w * ANIM_OPEN_SCALE
        self.wa_sh = h * ANIM_OPEN_SCALE
        self.wa_sx = x + (w - self.wa_sw) * 0.5
        self.wa_sy = y + (h - self.wa_sh) * 0.5 + ANIM_OPEN_DY
        self.wa_sr = float(DESK_WIN_R)
        self.wa_er = float(DESK_WIN_R)
        self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch, self.wa_cr = (
            self.wa_sx,
            self.wa_sy,
            self.wa_sw,
            self.wa_sh,
            self.wa_sr,
        )
        self.wa_px, self.wa_py, self.wa_pw, self.wa_ph = (
            self.wa_sx,
            self.wa_sy,
            self.wa_sw,
            self.wa_sh,
        )
        self.sc_valid = True
        self.sc_excluded_id = wid
        return wid

    def close_window(self, now: float, wid: int) -> None:
        win = self._find_win(wid)
        if win is None:
            return
        if self.wa_kind > 0 and self.wa_win_id == wid:
            sx, sy, sw, sh, sr = self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch, self.wa_cr
            self.wa_kind = 0
            self.wa_snap = 0
            self.wa_win_id = 0
        else:
            self.cancel_wa()
            sx, sy, sw, sh = win.x, win.y, win.w, win.h
            sr = 0.0 if win.maxed else float(DESK_WIN_R)

        self.wc_active = 1
        self.wc_t0 = now
        self.wc_sx, self.wc_sy, self.wc_sw, self.wc_sh, self.wc_sr = sx, sy, sw, sh, sr
        self.wc_ew = max(48.0, sw * ANIM_CLOSE_SCALE)
        self.wc_eh = max(28.0, sh * ANIM_CLOSE_SCALE)
        self.wc_ex = sx + (sw - self.wc_ew) * 0.5
        self.wc_ey = sy + (sh - self.wc_eh) * 0.5 + ANIM_CLOSE_DY
        self.wc_cx, self.wc_cy, self.wc_cw, self.wc_ch, self.wc_cr = sx, sy, sw, sh, sr
        self.wc_px, self.wc_py, self.wc_pw, self.wc_ph = sx, sy, sw, sh

        self.wins = [item for item in self.wins if item.wid != wid]
        self.dock_ids = [item for item in self.dock_ids if item != wid]
        self.focus_id = self.wins[-1].wid if self.wins else 0
        self.sync_dock_pill(now, animate=True)
        self.full_dirty = True
        self.sc_valid = True
        self.sc_excluded_id = 0

    def toggle_max(self, now: float, wid: int) -> None:
        win = self._find_win(wid)
        if win is None:
            return
        if self.wa_kind > 0 and self.wa_win_id == wid:
            sx, sy, sw, sh, sr = self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch, self.wa_cr
            if self.wa_snap == 0:
                self.wa_snap = 0
        else:
            self.cancel_wa()
            sx, sy, sw, sh = win.x, win.y, win.w, win.h
            sr = 0.0 if win.maxed else float(DESK_WIN_R)
            self.wa_snap = 1

        if not win.maxed:
            win.rx, win.ry, win.rw, win.rh = win.x, win.y, win.w, win.h
            win.maxed = True
            win.x, win.y, win.w, win.h = 0.0, 0.0, float(SCREEN_W), float(SCREEN_H - DESK_BAR_H)
            er = 0.0
        else:
            win.maxed = False
            win.x, win.y, win.w, win.h = win.rx, win.ry, win.rw, win.rh
            er = float(DESK_WIN_R)

        self.wa_kind = 2
        self.wa_win_id = wid
        self.wa_t0 = now
        self.wa_dur = ANIM_MORPH_DUR
        self.wa_sx, self.wa_sy, self.wa_sw, self.wa_sh, self.wa_sr = sx, sy, sw, sh, sr
        self.wa_er = er
        self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch, self.wa_cr = sx, sy, sw, sh, sr
        self.wa_px, self.wa_py, self.wa_pw, self.wa_ph = sx, sy, sw, sh
        self.sc_valid = True
        self.sc_excluded_id = wid

    def focus_window(self, now: float, wid: int) -> None:
        win = self._find_win(wid)
        if win is None:
            return
        self.cancel_wa()
        self.wins = [item for item in self.wins if item.wid != wid] + [win]
        self.focus_id = wid
        self.sync_dock_pill(now, animate=True)
        self.full_dirty = True

    def start_drag(self) -> None:
        self.cancel_wa()

    def open_launcher(self, now: float) -> None:
        self.lnch_open = 1
        if self.lnch_anim in (1, 2):
            self.lnch_sh = self.lnch_ch
            self.lnch_soff = self.lnch_coff
        else:
            self.lnch_sh = float(ANIM_LNCH_MIN_H)
            self.lnch_soff = float(ANIM_LNCH_OFF_Y)
            self.lnch_ch = self.lnch_sh
            self.lnch_coff = self.lnch_soff
            self.lnch_cy = self.lnch_y + (self.lnch_h - self.lnch_ch) + self.lnch_coff
            self.lnch_py = self.lnch_cy
            self.lnch_ph = self.lnch_ch
        self.lnch_t0 = now
        self.lnch_anim = 1
        self.lh_vis = 1
        self.lh_active = 0
        self.lh_sy = self.lh_ey = self.lh_cy = self.lnch_y + 26.0

    def close_launcher(self, now: float) -> None:
        self.lnch_open = 0
        self.lh_vis = 0
        self.lh_active = 0
        if self.lnch_anim in (1, 2):
            self.lnch_sh = self.lnch_ch
            self.lnch_soff = self.lnch_coff
        else:
            self.lnch_sh = self.lnch_h
            self.lnch_soff = 0.0
            self.lnch_ch = self.lnch_h
            self.lnch_coff = 0.0
            self.lnch_cy = self.lnch_y
            self.lnch_py = self.lnch_y
            self.lnch_ph = self.lnch_h
        self.lnch_t0 = now
        self.lnch_anim = 2

    def hover_launcher_item(self, now: float, item_idx: int) -> None:
        ey = self.lnch_y + 26.0 + (item_idx - 1) * 22.0
        if self.lh_vis == 0:
            self.lh_vis = 1
            self.lh_sy = self.lh_ey = self.lh_cy = ey
            self.lh_active = 0
        else:
            self.lh_sy = self.lh_cy
            self.lh_ey = ey
            self.lh_t0 = now
            self.lh_active = 1

    def set_export_active(self, now: float, active: int) -> None:
        self.exp_active = active
        if active != self.exp_prev_active:
            self.exp_prev_active = active
            self.exp_sy = self.exp_cy
            self.exp_t0 = now
            if active == 1:
                self.exp_ey = float(ANIM_EXP_Y_SHOW)
                self.exp_anim = 1
            else:
                self.exp_ey = float(ANIM_EXP_Y_HIDE)
                self.exp_anim = 2

    def step(self, now: float) -> bool:
        """Advance all active animations at time `now` and record drawn/erased state.

        Returns True while any animation or finish-frame cleanup ran (False when idle).
        """
        busy = False

        if self.wa_kind > 0:
            busy = True
            t = anim_progress(now, self.wa_t0, self.wa_dur)
            win = self._find_win(self.wa_win_id)
            if t >= 1.0 or win is None:
                if win is not None:
                    self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch = win.x, win.y, win.w, win.h
                    self.wa_cr = self.wa_er
                self.wa_kind = 0
                self.wa_snap = 0
                self.wa_win_id = 0
                self.sc_excluded_id = 0
                self.full_dirty = True
            else:
                e = ease_spring(t) if self.wa_kind == 1 else ease_out_cubic(t)
                self.wa_cx = lerp(self.wa_sx, win.x, e)
                self.wa_cy = lerp(self.wa_sy, win.y, e)
                self.wa_cw = max(64.0, lerp(self.wa_sw, win.w, e))
                self.wa_ch = max(32.0, lerp(self.wa_sh, win.h, e))
                self.wa_cr = max(0.0, lerp(self.wa_sr, self.wa_er, e))
                # Record overshot bbox after drawing
                self.wa_px, self.wa_py, self.wa_pw, self.wa_ph = (
                    self.wa_cx,
                    self.wa_cy,
                    self.wa_cw,
                    self.wa_ch,
                )

        if self.wc_active == 1:
            busy = True
            t = anim_progress(now, self.wc_t0, ANIM_CLOSE_DUR)
            if t >= 1.0:
                self.wc_active = 2
            else:
                e = ease_in_quad(t)
                self.wc_cx = lerp(self.wc_sx, self.wc_ex, e)
                self.wc_cy = lerp(self.wc_sy, self.wc_ey, e)
                self.wc_cw = max(48.0, lerp(self.wc_sw, self.wc_ew, e))
                self.wc_ch = max(28.0, lerp(self.wc_sh, self.wc_eh, e))
                self.wc_cr = max(0.0, self.wc_sr)
                self.wc_px, self.wc_py, self.wc_pw, self.wc_ph = (
                    self.wc_cx,
                    self.wc_cy,
                    self.wc_cw,
                    self.wc_ch,
                )
        elif self.wc_active == 2:
            busy = True

        if self.lnch_anim in (1, 2):
            busy = True
            dur = ANIM_LNCH_OPEN_DUR if self.lnch_anim == 1 else ANIM_LNCH_CLOSE_DUR
            t = anim_progress(now, self.lnch_t0, dur)
            if t >= 1.0:
                if self.lnch_anim == 1:
                    self.lnch_ch = self.lnch_h
                    self.lnch_coff = 0.0
                    self.lnch_cy = self.lnch_y
                    self.lnch_anim = 4
                else:
                    self.lnch_ch = float(ANIM_LNCH_MIN_H)
                    self.lnch_coff = float(ANIM_LNCH_OFF_Y)
                    self.lnch_cy = self.lnch_y + (self.lnch_h - self.lnch_ch) + self.lnch_coff
                    self.lnch_anim = 3
            else:
                if self.lnch_anim == 1:
                    e = ease_spring(t)
                    self.lnch_ch = max(20.0, lerp(self.lnch_sh, self.lnch_h, e))
                    self.lnch_coff = lerp(self.lnch_soff, 0.0, e)
                else:
                    e = ease_in_quad(t)
                    self.lnch_ch = max(20.0, lerp(self.lnch_sh, float(ANIM_LNCH_MIN_H), e))
                    self.lnch_coff = lerp(self.lnch_soff, float(ANIM_LNCH_OFF_Y), e)
                self.lnch_cy = self.lnch_y + (self.lnch_h - self.lnch_ch) + self.lnch_coff
                self.lnch_py = self.lnch_cy
                self.lnch_ph = self.lnch_ch
        elif self.lnch_anim in (3, 4):
            busy = True

        if self.lh_active == 1:
            busy = True
            t = anim_progress(now, self.lh_t0, ANIM_LNCH_HOV_DUR)
            if t >= 1.0:
                self.lh_cy = self.lh_ey
                self.lh_active = 2
            else:
                self.lh_cy = lerp(self.lh_sy, self.lh_ey, ease_out_cubic(t))
        elif self.lh_active == 2:
            busy = True

        if self.dk_active == 1:
            busy = True
            t = anim_progress(now, self.dk_t0, ANIM_DOCK_DUR)
            if t >= 1.0:
                self.dk_cx = self.dk_ex
                self.dk_cw = self.dk_ew
                self.dk_active = 2
            else:
                e = ease_spring(t)
                self.dk_cx = lerp(self.dk_sx, self.dk_ex, e)
                self.dk_cw = max(24.0, lerp(self.dk_sw, self.dk_ew, e))
        elif self.dk_active == 2:
            busy = True

        if self.exp_anim in (1, 2):
            busy = True
            t = anim_progress(now, self.exp_t0, ANIM_EXP_DUR)
            if t >= 1.0:
                self.exp_cy = self.exp_ey
                self.exp_anim = 4 if self.exp_anim == 1 else 3
            else:
                self.exp_cy = lerp(self.exp_sy, self.exp_ey, ease_out_cubic(t))
                self.exp_py = self.exp_cy
        elif self.exp_anim in (3, 4):
            busy = True

        # Finish-frame cleanup (runs unconditionally after draw/erase pass)
        if self.wc_active == 2:
            self.wc_active = 0
        if self.lnch_anim in (3, 4):
            if self.lnch_anim == 4:
                self.lnch_py, self.lnch_ph = self.lnch_y, self.lnch_h
            self.lnch_anim = 0
        if self.lh_active == 2:
            self.lh_active = 0
        if self.dk_active == 2:
            self.dk_active = 0
        if self.exp_anim in (3, 4):
            if self.exp_anim == 4:
                self.exp_py = self.exp_cy
            self.exp_anim = 0

        return busy

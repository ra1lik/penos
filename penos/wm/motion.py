"""Material 3 Expressive Motion constants, easing curves, and v0.6.3 live-content state machine."""
from __future__ import annotations

from dataclasses import dataclass

from ..config import (
    DESK_BAR_H,
    DESK_BORDER,
    DESK_BOTTOM_PAD,
    DESK_DOCK_H,
    DESK_DOCK_MB,
    DESK_DOCK_X,
    DESK_HDR_H,
    DESK_MIN_H,
    DESK_MIN_W,
    DESK_WIN_R,
    SCREEN_H,
    SCREEN_W,
)

# M3 Expressive Motion timing & curve parameters (v0.6.3)
ANIM_SPRING_S = 1.15  # Retained for reference/tests; dock pill uses easeOutCubic

ANIM_OPEN_DUR = 0.20
ANIM_CLOSE_DUR = 0.14
ANIM_MIN_DUR = 0.18
ANIM_UNMIN_DUR = 0.22
ANIM_MORPH_DUR = 0.22

ANIM_LNCH_OPEN_DUR = 0.18
ANIM_LNCH_CLOSE_DUR = 0.14
ANIM_LNCH_HOV_DUR = 0.10
ANIM_LNCH_MIN_H = 0
ANIM_LNCH_OFF_Y = 4

ANIM_DOCK_DUR = 0.18

ANIM_EXP_DUR = 0.16
ANIM_EXP_CLOSE_DUR = 0.13
ANIM_EXP_Y_SHOW = 6
ANIM_EXP_Y_HIDE = -26

ANIM_DOCK_TOP = SCREEN_H - DESK_DOCK_MB - DESK_DOCK_H  # 326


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
    """Mild spring (easeOutBack with ~4.9% overshoot) for dock active pill."""
    t = clamp(t, 0.0, 1.0)
    u = t - 1.0
    return 1.0 + (s + 1.0) * (u * u * u) + s * (u * u)


def ease_out_cubic(t: float) -> float:
    """Monotonic Decelerate: 1 - (1 - t)^3."""
    t = clamp(t, 0.0, 1.0)
    u = 1.0 - t
    return 1.0 - u * u * u


def ease_in_cubic(t: float) -> float:
    """Monotonic Accelerate: t^3."""
    t = clamp(t, 0.0, 1.0)
    return t * t * t


def ease_out_quart(t: float) -> float:
    """Smooth Decelerate for window open: 1 - (1 - t)^4."""
    t = clamp(t, 0.0, 1.0)
    u = 1.0 - t
    return 1.0 - u * u * u * u


def dock_tab_rect(dock_ids: list[int], wid: int) -> tuple[float, float] | None:
    """Compute (x, w) of window pill in Floating Dock using stable DOCK_IDS order."""
    n = len(dock_ids)
    if n <= 0 or wid <= 0 or wid not in dock_ids:
        return None
    idx = dock_ids.index(wid)
    tw = int(412 // n) - 4
    tw = max(44, min(80, tw))
    tx = 90 + idx * (tw + 4)
    return float(tx), float(tw)


def dock_anchor_rect(dock_ids: list[int], wid: int) -> tuple[float, float]:
    """Return dock tab (x, w) for wid, or Apps pill fallback."""
    rect = dock_tab_rect(dock_ids, wid)
    if rect is not None:
        return rect
    return float(DESK_DOCK_X + 6), 64.0


@dataclass
class _SimWin:
    wid: int
    x: float
    y: float
    w: float
    h: float
    maxed: bool = False
    minimized: bool = False
    rx: float = 0.0
    ry: float = 0.0
    rw: float = 0.0
    rh: float = 0.0

    @property
    def cw(self) -> float:
        return self.w if self.maxed else self.w - 2 * DESK_BORDER

    @property
    def ch(self) -> float:
        return (self.h - DESK_HDR_H) if self.maxed else (self.h - DESK_HDR_H - DESK_BOTTOM_PAD)


class MotionSim:
    """Reference state machine mirroring Session v0.6.3 live-content transitions."""

    def __init__(self) -> None:
        self.wins: list[_SimWin] = []
        self.dock_ids: list[int] = []
        self.focus_id: int = 0
        self.next_id: int = 1
        self.full_dirty: bool = False
        self.sc_valid: bool = False
        self.sc_excluded_id: int = 0
        self.live_draws: list[tuple[int, float, float, float, float, float, float, float]] = []

        # Single unified active window transition slot (wa_kind: 0=none, 1=open, 2=morph, 3=close, 4=min, 5=unmin)
        self.wa_kind: int = 0
        self.wa_snap: int = 0
        self.wa_win_id: int = 0
        self.wa_t0: float = 0.0
        self.wa_dur: float = 0.0
        self.wa_sx = self.wa_sy = self.wa_sw = self.wa_sh = self.wa_sr = 0.0
        self.wa_tx = self.wa_ty = self.wa_tw = self.wa_th = self.wa_er = 0.0
        self.wa_cx = self.wa_cy = self.wa_cw = self.wa_ch = self.wa_cr = 0.0
        self.wa_px = self.wa_py = self.wa_pw = self.wa_ph = 0.0

        # App Launcher + hover slide (0px <-> lnch_h)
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

        self.lh_active: int = 0
        self.lh_vis: int = 0
        self.lh_t0: float = 0.0
        self.lh_sy = self.lh_ey = self.lh_cy = 0.0

        # Dock active pill slide
        self.dk_active: int = 0
        self.dk_has_pill: int = 0
        self.dk_t0: float = 0.0
        self.dk_sx = self.dk_sw = self.dk_ex = self.dk_ew = self.dk_cx = self.dk_cw = 0.0

        # Export banner slide (-26 <-> 6)
        self.exp_active: int = 0
        self.exp_prev_active: int = 0
        self.exp_anim: int = 0
        self.exp_t0: float = 0.0
        self.exp_sy = self.exp_ey = self.exp_cy = self.exp_py = float(ANIM_EXP_Y_HIDE)

    def _find_win(self, wid: int) -> _SimWin | None:
        for w in self.wins:
            if w.wid == wid:
                return w
        return None

    def can_receive_input(self, wid: int) -> bool:
        """Return False if wid does not exist, is minimized, or is currently closing/minimizing."""
        win = self._find_win(wid)
        if win is None or win.minimized:
            return False
        if self.wa_kind in (3, 4) and self.wa_win_id == wid:
            return False
        return True

    def _focus_top_visible(self, skip_wid: int = 0) -> None:
        for idx in range(len(self.wins) - 1, -1, -1):
            w = self.wins[idx]
            if not w.minimized and w.wid != skip_wid:
                self.wins.pop(idx)
                self.wins.append(w)
                self.focus_id = w.wid
                return
        self.focus_id = 0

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

    def _finalize_close(self, now: float, wid: int) -> None:
        self.wins = [item for item in self.wins if item.wid != wid]
        self.dock_ids = [item for item in self.dock_ids if item != wid]
        self._focus_top_visible()
        self.sync_dock_pill(now, animate=True)
        self.full_dirty = True
        self.sc_excluded_id = 0

    def finish_wa(self, now: float) -> None:
        if self.wa_kind == 0:
            return
        kind = self.wa_kind
        wid = self.wa_win_id
        win = self._find_win(wid)
        self.wa_kind = 0
        self.wa_snap = 0
        self.wa_win_id = 0
        self.sc_excluded_id = 0
        if kind == 3:
            if win is not None:
                self._finalize_close(now, wid)
            return
        if kind == 2 and win is not None:
            win.x, win.y, win.w, win.h = self.wa_tx, self.wa_ty, self.wa_tw, self.wa_th
        self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch, self.wa_cr = (
            self.wa_tx,
            self.wa_ty,
            self.wa_tw,
            self.wa_th,
            self.wa_er,
        )
        self.full_dirty = True

    def open_window(self, now: float, x: float, y: float, w: float, h: float) -> int:
        self.finish_wa(now)
        wid = self.next_id
        self.next_id += 1
        win = _SimWin(wid=wid, x=x, y=y, w=w, h=h, rx=x, ry=y, rw=w, rh=h)
        self.wins.append(win)
        self.dock_ids.append(wid)
        self.focus_id = wid
        self.sync_dock_pill(now, animate=True)

        cx = x + w * 0.5
        cy = y + h * 0.5
        self.wa_kind = 1
        self.wa_snap = 1
        self.wa_win_id = wid
        self.wa_t0 = now
        self.wa_dur = ANIM_OPEN_DUR
        self.wa_sx, self.wa_sy, self.wa_sw, self.wa_sh, self.wa_sr = (
            cx,
            cy,
            0.0,
            0.0,
            float(DESK_WIN_R),
        )
        self.wa_tx, self.wa_ty, self.wa_tw, self.wa_th, self.wa_er = (
            x,
            y,
            w,
            h,
            float(DESK_WIN_R),
        )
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
        if self.wa_kind == 3 and self.wa_win_id == wid:
            return
        if win.minimized and not (self.wa_kind == 4 and self.wa_win_id == wid):
            self.finish_wa(now)
            self._finalize_close(now, wid)
            return
        if self.wa_kind > 0 and self.wa_win_id == wid:
            sx, sy, sw, sh, sr = self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch, self.wa_cr
            self.wa_snap = 1
        else:
            self.finish_wa(now)
            win = self._find_win(wid)
            if win is None:
                return
            sx, sy, sw, sh = win.x, win.y, win.w, win.h
            sr = 0.0 if win.maxed else float(DESK_WIN_R)
            self.wa_snap = 1

        self.wa_kind = 3
        self.wa_win_id = wid
        self.wa_t0 = now
        self.wa_dur = ANIM_CLOSE_DUR
        self.wa_sx, self.wa_sy, self.wa_sw, self.wa_sh, self.wa_sr = sx, sy, sw, sh, sr
        self.wa_tx, self.wa_ty, self.wa_tw, self.wa_th, self.wa_er = (
            sx + sw * 0.5,
            sy + sh * 0.5,
            0.0,
            0.0,
            sr,
        )
        self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch, self.wa_cr = sx, sy, sw, sh, sr
        self.wa_px, self.wa_py, self.wa_pw, self.wa_ph = sx, sy, sw, sh

        # Immediately release focus to next visible window, while win & proc stay alive until t>=1
        self._focus_top_visible(wid)
        self.sync_dock_pill(now, animate=True)
        self.sc_valid = True
        self.sc_excluded_id = wid

    def minimize_window(self, now: float, wid: int) -> None:
        win = self._find_win(wid)
        if win is None or win.minimized:
            return
        if self.wa_kind in (3, 4) and self.wa_win_id == wid:
            return
        if self.wa_kind > 0 and self.wa_win_id == wid:
            sx, sy, sw, sh, sr = self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch, self.wa_cr
            self.wa_snap = 1
        else:
            self.finish_wa(now)
            win = self._find_win(wid)
            if win is None or win.minimized:
                return
            sx, sy, sw, sh = win.x, win.y, win.w, win.h
            sr = 0.0 if win.maxed else float(DESK_WIN_R)
            self.wa_snap = 1

        win.minimized = True
        ax, aw = dock_anchor_rect(self.dock_ids, wid)
        self.wa_kind = 4
        self.wa_win_id = wid
        self.wa_t0 = now
        self.wa_dur = ANIM_MIN_DUR
        self.wa_sx, self.wa_sy, self.wa_sw, self.wa_sh, self.wa_sr = sx, sy, sw, sh, sr
        self.wa_tx, self.wa_ty, self.wa_tw, self.wa_th, self.wa_er = (
            ax,
            float(ANIM_DOCK_TOP),
            aw,
            0.0,
            float(DESK_WIN_R),
        )
        self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch, self.wa_cr = sx, sy, sw, sh, sr
        self.wa_px, self.wa_py, self.wa_pw, self.wa_ph = sx, sy, sw, sh

        self._focus_top_visible(wid)
        self.sync_dock_pill(now, animate=True)
        self.sc_valid = True
        self.sc_excluded_id = wid

    def unminimize_window(self, now: float, wid: int) -> None:
        win = self._find_win(wid)
        if win is None or (self.wa_kind == 3 and self.wa_win_id == wid):
            return
        if self.wa_kind == 4 and self.wa_win_id == wid:
            sx, sy, sw, sh, sr = self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch, self.wa_cr
            self.wa_snap = 1
        else:
            self.finish_wa(now)
            win = self._find_win(wid)
            if win is None:
                return
            ax, aw = dock_anchor_rect(self.dock_ids, wid)
            sx, sy, sw, sh, sr = ax, float(ANIM_DOCK_TOP), aw, 0.0, float(DESK_WIN_R)
            self.wa_snap = 1

        win.minimized = False
        self.wins = [item for item in self.wins if item.wid != wid] + [win]
        self.focus_id = wid
        er = 0.0 if win.maxed else float(DESK_WIN_R)

        self.wa_kind = 5
        self.wa_win_id = wid
        self.wa_t0 = now
        self.wa_dur = ANIM_UNMIN_DUR
        self.wa_sx, self.wa_sy, self.wa_sw, self.wa_sh, self.wa_sr = sx, sy, sw, sh, sr
        self.wa_tx, self.wa_ty, self.wa_tw, self.wa_th, self.wa_er = win.x, win.y, win.w, win.h, er
        self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch, self.wa_cr = sx, sy, sw, sh, sr
        self.wa_px, self.wa_py, self.wa_pw, self.wa_ph = sx, sy, sw, sh
        self.sync_dock_pill(now, animate=True)
        self.sc_valid = True
        self.sc_excluded_id = wid

    def click_dock_tab(self, now: float, wid: int) -> None:
        win = self._find_win(wid)
        if win is None or (self.wa_kind == 3 and self.wa_win_id == wid):
            return
        if win.minimized or (self.wa_kind == 4 and self.wa_win_id == wid):
            self.unminimize_window(now, wid)
        elif wid == self.focus_id and not (self.wa_kind == 5 and self.wa_win_id == wid):
            self.minimize_window(now, wid)
        else:
            self.focus_window(now, wid)

    def toggle_max(self, now: float, wid: int) -> None:
        win = self._find_win(wid)
        if win is None or (self.wa_kind == 3 and self.wa_win_id == wid):
            return
        if self.wa_kind > 0 and self.wa_win_id == wid:
            sx, sy, sw, sh, sr = self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch, self.wa_cr
        else:
            self.finish_wa(now)
            win = self._find_win(wid)
            if win is None:
                return
            sx, sy, sw, sh = win.x, win.y, win.w, win.h
            sr = 0.0 if win.maxed else float(DESK_WIN_R)
            self.wa_snap = 1

        if not win.maxed:
            if self.wa_kind == 0:
                win.rx, win.ry, win.rw, win.rh = win.x, win.y, win.w, win.h
            win.maxed = True
            tx, ty, tw, th = 0.0, 0.0, float(SCREEN_W), float(SCREEN_H - DESK_BAR_H)
            er = 0.0
        else:
            win.maxed = False
            tx, ty, tw, th = win.rx, win.ry, win.rw, win.rh
            er = float(DESK_WIN_R)

        self.wa_kind = 2
        self.wa_win_id = wid
        self.wa_t0 = now
        self.wa_dur = ANIM_MORPH_DUR
        self.wa_sx, self.wa_sy, self.wa_sw, self.wa_sh, self.wa_sr = sx, sy, sw, sh, sr
        self.wa_tx, self.wa_ty, self.wa_tw, self.wa_th, self.wa_er = tx, ty, tw, th, er
        self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch, self.wa_cr = sx, sy, sw, sh, sr
        self.wa_px, self.wa_py, self.wa_pw, self.wa_ph = sx, sy, sw, sh
        self.sc_valid = True
        self.sc_excluded_id = wid

    def focus_window(self, now: float, wid: int) -> None:
        if not self.can_receive_input(wid):
            return
        self.finish_wa(now)
        win = self._find_win(wid)
        if win is None:
            return
        self.wins = [item for item in self.wins if item.wid != wid] + [win]
        self.focus_id = wid
        self.sync_dock_pill(now, animate=True)
        self.full_dirty = True

    def start_drag(self, now: float) -> None:
        self.finish_wa(now)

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

    def _record_live_draw(self, win: _SimWin) -> None:
        r_safe = max(0.0, min(self.wa_cr, self.wa_cw * 0.5, self.wa_ch * 0.5))
        if self.wa_cw > 1.0 and self.wa_ch > DESK_HDR_H:
            vis_cw = self.wa_cw - 2 * DESK_BORDER
            vis_ch = self.wa_ch - DESK_HDR_H - DESK_BOTTOM_PAD
            if vis_cw > 1.0 and vis_ch > 1.0:
                self.live_draws.append(
                    (win.wid, self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch, r_safe, win.cw, win.ch)
                )

    def step(self, now: float) -> bool:
        """Advance all active animations at time `now` and record live-content draws."""
        busy = False

        if self.wa_kind > 0:
            busy = True
            t = anim_progress(now, self.wa_t0, self.wa_dur)
            win = self._find_win(self.wa_win_id)
            if t >= 1.0 or win is None:
                self.finish_wa(now)
            else:
                if self.wa_kind in (1, 5):
                    e = ease_out_quart(t)
                elif self.wa_kind == 2:
                    e = ease_out_cubic(t)
                else:
                    e = ease_in_cubic(t)
                self.wa_cx = lerp(self.wa_sx, self.wa_tx, e)
                self.wa_cy = lerp(self.wa_sy, self.wa_ty, e)
                self.wa_cw = max(0.0, lerp(self.wa_sw, self.wa_tw, e))
                self.wa_ch = max(0.0, lerp(self.wa_sh, self.wa_th, e))
                self.wa_cr = max(0.0, lerp(self.wa_sr, self.wa_er, e))
                if self.wa_kind == 2:
                    self.wa_cw = max(float(DESK_MIN_W), self.wa_cw)
                    self.wa_ch = max(float(DESK_MIN_H), self.wa_ch)
                    win.x, win.y, win.w, win.h = self.wa_cx, self.wa_cy, self.wa_cw, self.wa_ch
                self._record_live_draw(win)
                self.wa_px, self.wa_py, self.wa_pw, self.wa_ph = (
                    self.wa_cx,
                    self.wa_cy,
                    self.wa_cw,
                    self.wa_ch,
                )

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
                    e = ease_out_cubic(t)
                    self.lnch_ch = max(0.0, lerp(self.lnch_sh, self.lnch_h, e))
                    self.lnch_coff = lerp(self.lnch_soff, 0.0, e)
                else:
                    e = ease_in_cubic(t)
                    self.lnch_ch = max(0.0, lerp(self.lnch_sh, float(ANIM_LNCH_MIN_H), e))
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
                e = ease_out_cubic(t)
                self.dk_cx = lerp(self.dk_sx, self.dk_ex, e)
                self.dk_cw = max(24.0, lerp(self.dk_sw, self.dk_ew, e))
        elif self.dk_active == 2:
            busy = True

        if self.exp_anim in (1, 2):
            busy = True
            dur = ANIM_EXP_DUR if self.exp_anim == 1 else ANIM_EXP_CLOSE_DUR
            t = anim_progress(now, self.exp_t0, dur)
            if t >= 1.0:
                self.exp_cy = self.exp_ey
                self.exp_anim = 4 if self.exp_anim == 1 else 3
            else:
                e = ease_out_cubic(t) if self.exp_anim == 1 else ease_in_cubic(t)
                self.exp_cy = lerp(self.exp_sy, self.exp_ey, e)
                self.exp_py = self.exp_cy
        elif self.exp_anim in (3, 4):
            busy = True

        # Finish-frame cleanup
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

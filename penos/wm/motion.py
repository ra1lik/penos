"""Material 3 Expressive Motion constants, easing curves, and v0.6.4 Z-order painter state machine."""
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
    DESK_SHADOW_DX,
    DESK_SHADOW_DY,
    DESK_WIN_R,
    DIRTY_FULL,
    DIRTY_PARTIAL,
    SCREEN_H,
    SCREEN_W,
)

# M3 Expressive Motion timing & curve parameters (v0.9.8: 1.5x base durations so 1x matches former 1.5x)
ANIM_SPRING_S = 1.15  # Retained for reference/tests; dock pill uses easeOutCubic

ANIM_OPEN_DUR = 0.30
ANIM_CLOSE_DUR = 0.255
ANIM_CLOSE_DROP_Y = 14.0
ANIM_CLOSE_EXTRA_R = 16.0
ANIM_MIN_DUR = 0.30
ANIM_UNMIN_DUR = 0.33
ANIM_MORPH_DUR = 0.33
ANIM_MIN_REV_DUR = 0.12

ANIM_LNCH_OPEN_DUR = 0.27
ANIM_LNCH_CLOSE_DUR = 0.21
ANIM_LNCH_HOV_DUR = 0.15
ANIM_LNCH_MIN_H = 0
ANIM_LNCH_OFF_Y = 4
ANIM_LNCH_STAGGER = 0.027
ANIM_LNCH_ITEM_DUR = 0.21
ANIM_LNCH_ITEM_OFF_Y = 10.0
ANIM_LNCH_MIN_REV_DUR = 0.09

ANIM_DOCK_DUR = 0.27
ANIM_DOCK_TOP = SCREEN_H - DESK_DOCK_MB - DESK_DOCK_H  # 326
ANIM_DOCK_PILL_H = 20.0
ANIM_DOCK_PILL_Y = ANIM_DOCK_TOP + 4.0
ANIM_DOCK_PILL_R = 10.0

ANIM_EXP_DUR = 0.24
ANIM_EXP_CLOSE_DUR = 0.195
ANIM_EXP_Y_SHOW = 6
ANIM_EXP_Y_HIDE = -26


def clamp(val: float, lo: float, hi: float) -> float:
    if val < lo:
        return lo
    if val > hi:
        return hi
    return val


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def anim_progress(now: float, t0: float, dur: float, anim_scale: float = 1.0) -> float:
    """Compute clamped [0, 1] animation progress from real-time timer."""
    eff = dur * anim_scale
    if eff <= 0.0:
        return 1.0
    return clamp((now - t0) / eff, 0.0, 1.0)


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


def ease_out_quad(t: float) -> float:
    """Smooth Decelerate for window close: 1 - (1 - t)^2."""
    t = clamp(t, 0.0, 1.0)
    u = 1.0 - t
    return 1.0 - u * u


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
    dirty: int = 0
    rx: float = 0.0
    ry: float = 0.0
    rw: float = 0.0
    rh: float = 0.0

    @property
    def cx(self) -> float:
        return self.x if self.maxed else self.x + DESK_BORDER

    @property
    def cy(self) -> float:
        return self.y + DESK_HDR_H

    @property
    def cw(self) -> float:
        return self.w if self.maxed else self.w - 2 * DESK_BORDER

    @property
    def ch(self) -> float:
        return (self.h - DESK_HDR_H) if self.maxed else (self.h - DESK_HDR_H - DESK_BOTTOM_PAD)


def aabb_contains(outer: tuple[float, float, float, float], inner: tuple[float, float, float, float]) -> bool:
    """Return True if outer (x, y, w, h) completely covers inner (x, y, w, h)."""
    ox, oy, ow, oh = outer
    ix, iy, iw, ih = inner
    return ox <= ix and oy <= iy and ox + ow >= ix + iw and oy + oh >= iy + ih


def aabb_intersects(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    """Return True if two (x, y, w, h) boxes have non-empty area overlap."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by


def is_window_occluded(
    wins: list[_SimWin],
    idx: int,
    wa_kind: int = 0,
    wa_win_id: int = 0,
    anim_wids: set[int] | None = None,
) -> bool:
    """Mirror Session wm_is_occluded: True if any non-minimized, non-animating window j > idx covers idx."""
    target = wins[idx]
    inner = (target.x, target.y, target.w, target.h)
    for j in range(idx + 1, len(wins)):
        above = wins[j]
        if anim_wids is not None:
            is_anim = above.wid in anim_wids
        else:
            is_anim = wa_kind != 0 and above.wid == wa_win_id
        if not above.minimized and not is_anim:
            if aabb_contains((above.x, above.y, above.w, above.h), inner):
                return True
    return False


def has_overlap_above(
    wins: list[_SimWin],
    idx: int,
    lnch_open: int = 0,
    lnch_rect: tuple[float, float, float, float] = (float(DESK_DOCK_X), 180.0, 164.0, 120.0),
    exp_active: int = 0,
    exp_rect: tuple[float, float, float, float] = (140.0, 6.0, 360.0, 24.0),
) -> bool:
    """Mirror Session wm_has_overlap: True if client rect of idx intersects any higher window or active overlay."""
    target = wins[idx]
    crect = (target.cx, target.cy, target.cw, target.ch)
    for j in range(idx + 1, len(wins)):
        above = wins[j]
        if not above.minimized:
            if aabb_intersects(crect, (above.x, above.y, above.w + DESK_SHADOW_DX, above.h + DESK_SHADOW_DY)):
                return True
    if lnch_open == 1:
        lx, ly, lw, lh = lnch_rect
        if aabb_intersects(crect, (lx, ly, lw + 2.0, lh + 3.0)):
            return True
    if exp_active == 1 and aabb_intersects(crect, exp_rect):
        return True
    return False


@dataclass
class _WinAnim:
    wid: int
    kind: int
    t0: float
    dur: float
    sx: float
    sy: float
    sw: float
    sh: float
    sr: float
    tx: float
    ty: float
    tw: float
    th: float
    er: float
    cx: float
    cy: float
    cw: float
    ch: float
    cr: float
    alpha: float = 0.0
    alpha_s: float = 0.0


class MotionSim:
    """Reference state machine mirroring Session v0.9.8 Z-order painter & parallel animations."""

    def __init__(self) -> None:
        self.wins: list[_SimWin] = []
        self.dock_ids: list[int] = []
        self.dock_f: list[float] = []
        self.dock_sf: list[float] = []
        self.dock_t0: list[float] = []
        self.dock_dir: list[int] = []
        self.focus_id: int = 0
        self.next_id: int = 1
        self.anim_scale: float = 1.0
        self.win_radius: float = float(DESK_WIN_R)
        self.full_dirty: bool = False
        self.bar_dirty: bool = False
        self.fps_dirty: bool = False
        self.hover_dirty: int = 0
        self.drag_active: int = 0
        self.drag_old_x: float = 0.0
        self.drag_old_y: float = 0.0
        self.resize_active: int = 0
        self.resize_old_w: float = 0.0
        self.resize_old_h: float = 0.0
        self.live_draws: list[tuple[int, float, float, float, float, float, float, float]] = []

        # Parallel per-window transitions keyed by wid (kind: 1=open, 2=morph, 3=close, 4=min, 5=unmin)
        self.wa_anims: dict[int, _WinAnim] = {}

        # App Launcher + hover slide (0px <-> lnch_h)
        self.lnch_open: int = 0
        self.lnch_h: float = 120.0
        self.lnch_y: float = float(SCREEN_H - DESK_BAR_H - 120)
        self.lnch_anim: int = 0  # 0=idle, 1=open, 2=close, 3=finish-erase, 4=finish-draw
        self.lnch_t0: float = 0.0
        self.lnch_dur: float = ANIM_LNCH_OPEN_DUR
        self.lnch_el: float = 0.0
        self.lnch_items_n: int = 4
        self.lnch_sh: float = float(ANIM_LNCH_MIN_H)
        self.lnch_soff: float = float(ANIM_LNCH_OFF_Y)
        self.lnch_ch: float = 0.0
        self.lnch_coff: float = 0.0
        self.lnch_cy: float = self.lnch_y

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
        self.exp_sy = self.exp_ey = self.exp_cy = float(ANIM_EXP_Y_HIDE)

    def get_wa(self, wid: int) -> _WinAnim | None:
        return self.wa_anims.get(wid)

    def has_wa(self) -> bool:
        return len(self.wa_anims) > 0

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
        wa = self.wa_anims.get(wid)
        if wa is not None and wa.kind in (3, 4):
            return False
        return True

    def _focus_top_visible(self, skip_wid: int = 0) -> None:
        for idx in range(len(self.wins) - 1, -1, -1):
            w = self.wins[idx]
            wa = self.wa_anims.get(w.wid)
            if not w.minimized and w.wid != skip_wid and (wa is None or wa.kind != 3):
                self.wins.pop(idx)
                self.wins.append(w)
                self.focus_id = w.wid
                return
        self.focus_id = 0

    def _dock_tab_rect(self, wid: int) -> tuple[float, float] | None:
        n = len(self.dock_ids)
        if n <= 0 or wid <= 0 or wid not in self.dock_ids:
            return None
        tw = max(44.0, min(80.0, float(int(412 // n) - 4)))
        cur_x = 90.0
        for i, did in enumerate(self.dock_ids):
            f = self.dock_f[i] if i < len(self.dock_f) else 1.0
            if did == wid:
                return cur_x, tw * f
            cur_x += (tw + 4.0) * f
        return None

    def _dock_anchor_rect(self, wid: int) -> tuple[float, float]:
        rect = self._dock_tab_rect(wid)
        if rect is not None:
            return rect
        return float(DESK_DOCK_X + 6), 64.0

    def sync_dock_pill(self, now: float, animate: bool = True) -> None:
        rect = self._dock_tab_rect(self.focus_id)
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
        self.wa_anims.pop(wid, None)
        self.wins = [item for item in self.wins if item.wid != wid]
        if wid in self.dock_ids:
            idx = self.dock_ids.index(wid)
            self.dock_ids.pop(idx)
            self.dock_f.pop(idx)
            self.dock_sf.pop(idx)
            self.dock_t0.pop(idx)
            self.dock_dir.pop(idx)
        if self.focus_id == wid:
            self._focus_top_visible()
        self.sync_dock_pill(now, animate=True)
        self.full_dirty = True

    def _sample_wa_now(self, now: float, wa: _WinAnim) -> float:
        t = anim_progress(now, wa.t0, wa.dur, self.anim_scale)
        e = ease_out_cubic(t)
        wa.cx = lerp(wa.sx, wa.tx, e)
        wa.cy = lerp(wa.sy, wa.ty, e)
        wa.cw = max(0.0, lerp(wa.sw, wa.tw, e))
        wa.ch = max(0.0, lerp(wa.sh, wa.th, e))
        wa.cr = max(0.0, lerp(wa.sr, wa.er, e))
        if wa.kind == 4:
            wa.alpha = clamp(wa.alpha_s + (1.0 - wa.alpha_s) * clamp(t * 1.15, 0.0, 1.0), 0.0, 1.0)
        elif wa.kind == 5:
            wa.alpha = clamp(wa.alpha_s * (1.0 - t), 0.0, 1.0)
        else:
            wa.alpha = 0.0
        return e

    def finish_wa_wid(self, now: float, wid: int) -> None:
        wa = self.wa_anims.pop(wid, None)
        if wa is None:
            return
        win = self._find_win(wid)
        if wa.kind == 3:
            if win is not None:
                self._finalize_close(now, wid)
            return
        if wa.kind == 2 and win is not None:
            win.x, win.y, win.w, win.h = wa.tx, wa.ty, wa.tw, wa.th
        self.full_dirty = True

    def finish_all_wa(self, now: float) -> None:
        for wid in list(self.wa_anims.keys()):
            self.finish_wa_wid(now, wid)

    def open_window(self, now: float, x: float, y: float, w: float, h: float) -> int:
        wid = self.next_id
        self.next_id += 1
        win = _SimWin(wid=wid, x=x, y=y, w=w, h=h, rx=x, ry=y, rw=w, rh=h)
        self.wins.append(win)
        self.dock_ids.append(wid)
        self.dock_f.append(0.0 if self.anim_scale > 0.0 else 1.0)
        self.dock_sf.append(0.0 if self.anim_scale > 0.0 else 1.0)
        self.dock_t0.append(now)
        self.dock_dir.append(1 if self.anim_scale > 0.0 else 0)
        self.focus_id = wid
        self.sync_dock_pill(now, animate=True)

        cx = x + w * 0.5
        cy = y + h * 0.5
        r = float(self.win_radius)
        self.wa_anims[wid] = _WinAnim(
            wid=wid,
            kind=1,
            t0=now,
            dur=ANIM_OPEN_DUR,
            sx=cx,
            sy=cy,
            sw=0.0,
            sh=0.0,
            sr=r,
            tx=x,
            ty=y,
            tw=w,
            th=h,
            er=r,
            cx=cx,
            cy=cy,
            cw=0.0,
            ch=0.0,
            cr=r,
            alpha=0.0,
            alpha_s=0.0,
        )
        return wid

    def close_window(self, now: float, wid: int) -> None:
        win = self._find_win(wid)
        if win is None:
            return
        cur_wa = self.wa_anims.get(wid)
        if cur_wa is not None and cur_wa.kind == 3:
            return
        if win.minimized and not (cur_wa is not None and cur_wa.kind == 4):
            self._finalize_close(now, wid)
            return
        if cur_wa is not None:
            self._sample_wa_now(now, cur_wa)
            sx, sy, sw, sh, sr = cur_wa.cx, cur_wa.cy, cur_wa.cw, cur_wa.ch, cur_wa.cr
        else:
            sx, sy, sw, sh = win.x, win.y, win.w, win.h
            sr = 0.0 if win.maxed else float(self.win_radius)

        self.wa_anims[wid] = _WinAnim(
            wid=wid,
            kind=3,
            t0=now,
            dur=ANIM_CLOSE_DUR,
            sx=sx,
            sy=sy,
            sw=sw,
            sh=sh,
            sr=sr,
            tx=sx + sw * 0.5,
            ty=sy + sh * 0.5 + ANIM_CLOSE_DROP_Y,
            tw=0.0,
            th=0.0,
            er=max(22.0, sr + ANIM_CLOSE_EXTRA_R),
            cx=sx,
            cy=sy,
            cw=sw,
            ch=sh,
            cr=sr,
            alpha=0.0,
            alpha_s=0.0,
        )
        if wid in self.dock_ids:
            d_idx = self.dock_ids.index(wid)
            self.dock_dir[d_idx] = 2
            self.dock_sf[d_idx] = self.dock_f[d_idx]
            self.dock_t0[d_idx] = now

        # Immediately release focus to next visible window, while win & proc stay alive until t>=1
        if self.focus_id == wid:
            self._focus_top_visible(wid)
        self.sync_dock_pill(now, animate=True)

    def minimize_window(self, now: float, wid: int) -> None:
        win = self._find_win(wid)
        if win is None or win.minimized:
            return
        cur_wa = self.wa_anims.get(wid)
        if cur_wa is not None and cur_wa.kind in (3, 4):
            return
        ax, aw = self._dock_anchor_rect(wid)
        if cur_wa is not None:
            self._sample_wa_now(now, cur_wa)
            sx, sy, sw, sh, sr = cur_wa.cx, cur_wa.cy, cur_wa.cw, cur_wa.ch, cur_wa.cr
            start_a = cur_wa.alpha if cur_wa.kind == 5 else 0.0
            full_span = max(
                1.0,
                abs(win.x - ax)
                + abs(win.y - float(ANIM_DOCK_PILL_Y))
                + abs(win.w - aw)
                + abs(win.h - float(ANIM_DOCK_PILL_H)),
            )
            rem_span = (
                abs(sx - ax)
                + abs(sy - float(ANIM_DOCK_PILL_Y))
                + abs(sw - aw)
                + abs(sh - float(ANIM_DOCK_PILL_H))
            )
            dur = max(ANIM_MIN_REV_DUR, ANIM_MIN_DUR * clamp(rem_span / full_span, 0.0, 1.0))
        else:
            sx, sy, sw, sh = win.x, win.y, win.w, win.h
            sr = 0.0 if win.maxed else float(self.win_radius)
            start_a = 0.0
            dur = ANIM_MIN_DUR

        win.minimized = True
        self.wa_anims[wid] = _WinAnim(
            wid=wid,
            kind=4,
            t0=now,
            dur=dur,
            sx=sx,
            sy=sy,
            sw=sw,
            sh=sh,
            sr=sr,
            tx=ax,
            ty=float(ANIM_DOCK_PILL_Y),
            tw=aw,
            th=float(ANIM_DOCK_PILL_H),
            er=float(ANIM_DOCK_PILL_R),
            cx=sx,
            cy=sy,
            cw=sw,
            ch=sh,
            cr=sr,
            alpha=start_a,
            alpha_s=start_a,
        )

        if self.focus_id == wid:
            self._focus_top_visible(wid)
        self.sync_dock_pill(now, animate=True)

    def unminimize_window(self, now: float, wid: int) -> None:
        win = self._find_win(wid)
        if win is None:
            return
        cur_wa = self.wa_anims.get(wid)
        if cur_wa is not None and cur_wa.kind == 3:
            return
        if cur_wa is not None and cur_wa.kind == 4:
            self._sample_wa_now(now, cur_wa)
            sx, sy, sw, sh, sr = cur_wa.cx, cur_wa.cy, cur_wa.cw, cur_wa.ch, cur_wa.cr
            start_a = cur_wa.alpha
            ax, aw = self._dock_anchor_rect(wid)
            full_span = max(
                1.0,
                abs(win.x - ax)
                + abs(win.y - float(ANIM_DOCK_PILL_Y))
                + abs(win.w - aw)
                + abs(win.h - float(ANIM_DOCK_PILL_H)),
            )
            rem_span = abs(win.x - sx) + abs(win.y - sy) + abs(win.w - sw) + abs(win.h - sh)
            dur = max(ANIM_MIN_REV_DUR, ANIM_UNMIN_DUR * clamp(rem_span / full_span, 0.0, 1.0))
        else:
            ax, aw = self._dock_anchor_rect(wid)
            sx, sy, sw, sh, sr = (
                ax,
                float(ANIM_DOCK_PILL_Y),
                aw,
                float(ANIM_DOCK_PILL_H),
                float(ANIM_DOCK_PILL_R),
            )
            start_a = 1.0
            dur = ANIM_UNMIN_DUR

        win.minimized = False
        self.wins = [item for item in self.wins if item.wid != wid] + [win]
        self.focus_id = wid
        er = 0.0 if win.maxed else float(self.win_radius)

        self.wa_anims[wid] = _WinAnim(
            wid=wid,
            kind=5,
            t0=now,
            dur=dur,
            sx=sx,
            sy=sy,
            sw=sw,
            sh=sh,
            sr=sr,
            tx=win.x,
            ty=win.y,
            tw=win.w,
            th=win.h,
            er=er,
            cx=sx,
            cy=sy,
            cw=sw,
            ch=sh,
            cr=sr,
            alpha=start_a,
            alpha_s=start_a,
        )
        self.sync_dock_pill(now, animate=True)

    def click_dock_tab(self, now: float, wid: int) -> None:
        win = self._find_win(wid)
        if win is None:
            return
        cur_wa = self.wa_anims.get(wid)
        if cur_wa is not None and cur_wa.kind == 3:
            return
        if win.minimized or (cur_wa is not None and cur_wa.kind == 4):
            self.unminimize_window(now, wid)
        elif wid == self.focus_id or (cur_wa is not None and cur_wa.kind == 5):
            self.minimize_window(now, wid)
        else:
            self.focus_window(now, wid)

    def toggle_max(self, now: float, wid: int) -> None:
        win = self._find_win(wid)
        if win is None:
            return
        cur_wa = self.wa_anims.get(wid)
        if cur_wa is not None and cur_wa.kind == 3:
            return
        cur_e = 1.0
        was_morph = cur_wa is not None and cur_wa.kind == 2
        if cur_wa is not None:
            cur_e = self._sample_wa_now(now, cur_wa)
            sx, sy, sw, sh, sr = cur_wa.cx, cur_wa.cy, cur_wa.cw, cur_wa.ch, cur_wa.cr
        else:
            sx, sy, sw, sh = win.x, win.y, win.w, win.h
            sr = 0.0 if win.maxed else float(self.win_radius)

        if not win.maxed:
            if not was_morph:
                win.rx, win.ry, win.rw, win.rh = win.x, win.y, win.w, win.h
            win.maxed = True
            tx, ty, tw, th = 0.0, 0.0, float(SCREEN_W), float(SCREEN_H - DESK_BAR_H)
            er = 0.0
        else:
            win.maxed = False
            tx, ty, tw, th = win.rx, win.ry, win.rw, win.rh
            er = float(self.win_radius)

        if was_morph:
            full_span = abs(win.rx) + abs(win.ry) + abs(float(SCREEN_W) - win.rw) + abs(float(SCREEN_H - DESK_BAR_H) - win.rh)
            if full_span >= 1.0:
                rem_span = abs(sx - tx) + abs(sy - ty) + abs(sw - tw) + abs(sh - th)
                frac = clamp(rem_span / full_span, 0.0, 1.0)
            else:
                frac = cur_e
            dur = max(ANIM_MIN_REV_DUR, ANIM_MORPH_DUR * frac)
        else:
            dur = ANIM_MORPH_DUR

        self.wa_anims[wid] = _WinAnim(
            wid=wid,
            kind=2,
            t0=now,
            dur=dur,
            sx=sx,
            sy=sy,
            sw=sw,
            sh=sh,
            sr=sr,
            tx=tx,
            ty=ty,
            tw=tw,
            th=th,
            er=er,
            cx=sx,
            cy=sy,
            cw=sw,
            ch=sh,
            cr=sr,
            alpha=0.0,
            alpha_s=0.0,
        )

    def focus_window(self, now: float, wid: int) -> None:
        if not self.can_receive_input(wid):
            return
        win = self._find_win(wid)
        if win is None:
            return
        self.wins = [item for item in self.wins if item.wid != wid] + [win]
        self.focus_id = wid
        self.sync_dock_pill(now, animate=True)
        self.full_dirty = True

    def start_drag(self, now: float) -> None:
        if self.wins:
            top = self.wins[-1]
            self.finish_wa_wid(now, top.wid)
            if self.wins:
                top = self.wins[-1]
                self.drag_active = 1
                self.drag_old_x = top.x
                self.drag_old_y = top.y

    def drag_move(self, dx: float, dy: float) -> None:
        if self.drag_active == 1 and self.wins:
            top = self.wins[-1]
            top.x = clamp(top.x + dx, 0.0, float(SCREEN_W) - top.w)
            top.y = clamp(top.y + dy, 0.0, float(SCREEN_H - DESK_BAR_H) - top.h)

    def end_drag(self) -> None:
        self.drag_active = 0

    def start_resize(self, now: float) -> None:
        if self.wins:
            top = self.wins[-1]
            self.finish_wa_wid(now, top.wid)
            if self.wins:
                top = self.wins[-1]
                self.resize_active = 1
                self.resize_old_w = top.w
                self.resize_old_h = top.h

    def resize_move(self, dw: float, dh: float) -> None:
        if self.resize_active == 1 and self.wins:
            top = self.wins[-1]
            top.w = clamp(top.w + dw, float(DESK_MIN_W), float(SCREEN_W) - top.x)
            top.h = clamp(top.h + dh, float(DESK_MIN_H), float(SCREEN_H - DESK_BAR_H) - top.y)

    def end_resize(self) -> None:
        self.resize_active = 0

    def mark_partial(self, wid: int) -> None:
        win = self._find_win(wid)
        if win is not None and win.dirty == 0:
            win.dirty = DIRTY_PARTIAL

    def open_launcher(self, now: float) -> None:
        self.lnch_open = 1
        if self.lnch_anim in (1, 2):
            if self.lnch_anim == 2:
                e = ease_out_cubic(anim_progress(now, self.lnch_t0, self.lnch_dur, self.anim_scale))
                self.lnch_ch = max(0.0, lerp(self.lnch_sh, float(ANIM_LNCH_MIN_H), e))
                self.lnch_coff = lerp(self.lnch_soff, float(ANIM_LNCH_OFF_Y), e)
            self.lnch_sh = self.lnch_ch
            self.lnch_soff = self.lnch_coff
            frac = clamp((self.lnch_h - self.lnch_ch) / max(1.0, self.lnch_h - float(ANIM_LNCH_MIN_H)), 0.0, 1.0)
            self.lnch_dur = max(ANIM_LNCH_MIN_REV_DUR, ANIM_LNCH_OPEN_DUR * frac)
        else:
            self.lnch_sh = float(ANIM_LNCH_MIN_H)
            self.lnch_soff = float(ANIM_LNCH_OFF_Y)
            self.lnch_ch = self.lnch_sh
            self.lnch_coff = self.lnch_soff
            self.lnch_cy = self.lnch_y + (self.lnch_h - self.lnch_ch) + self.lnch_coff
            self.lnch_dur = ANIM_LNCH_OPEN_DUR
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
            if self.lnch_anim == 1:
                el = 999.0 if self.anim_scale <= 0.0 else max(0.0, (now - self.lnch_t0) / self.anim_scale)
                e = ease_out_cubic(clamp(el / self.lnch_dur, 0.0, 1.0))
                self.lnch_ch = max(0.0, lerp(self.lnch_sh, self.lnch_h, e))
                self.lnch_coff = lerp(self.lnch_soff, 0.0, e)
            else:
                e = ease_out_cubic(anim_progress(now, self.lnch_t0, self.lnch_dur, self.anim_scale))
                self.lnch_ch = max(0.0, lerp(self.lnch_sh, float(ANIM_LNCH_MIN_H), e))
                self.lnch_coff = lerp(self.lnch_soff, float(ANIM_LNCH_OFF_Y), e)
            self.lnch_sh = self.lnch_ch
            self.lnch_soff = self.lnch_coff
            frac = clamp((self.lnch_ch - float(ANIM_LNCH_MIN_H)) / max(1.0, self.lnch_h - float(ANIM_LNCH_MIN_H)), 0.0, 1.0)
            self.lnch_dur = max(ANIM_LNCH_MIN_REV_DUR, ANIM_LNCH_CLOSE_DUR * frac)
        else:
            self.lnch_sh = self.lnch_h
            self.lnch_soff = 0.0
            self.lnch_ch = self.lnch_h
            self.lnch_coff = 0.0
            self.lnch_cy = self.lnch_y
            self.lnch_dur = ANIM_LNCH_CLOSE_DUR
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

    def _record_live_draw(self, win: _SimWin, wa: _WinAnim) -> None:
        r_safe = max(0.0, min(wa.cr, wa.cw * 0.5, wa.ch * 0.5))
        if wa.cw > 1.0 and wa.ch > DESK_HDR_H:
            vis_cw = wa.cw - 2 * DESK_BORDER
            vis_ch = wa.ch - DESK_HDR_H - DESK_BOTTOM_PAD
            if vis_cw > 1.0 and vis_ch > 1.0:
                self.live_draws.append(
                    (win.wid, wa.cx, wa.cy, wa.cw, wa.ch, r_safe, win.cw, win.ch)
                )

    def step(self, now: float) -> bool:
        """Advance all active animations at time `now` and record live-content draws."""
        busy = False

        for wid in list(self.wa_anims.keys()):
            wa = self.wa_anims.get(wid)
            if wa is None:
                continue
            busy = True
            t = anim_progress(now, wa.t0, wa.dur, self.anim_scale)
            win = self._find_win(wid)
            if t >= 1.0 or win is None:
                self.finish_wa_wid(now, wid)
            else:
                self._sample_wa_now(now, wa)
                if wa.kind == 2:
                    wa.cw = max(float(DESK_MIN_W), wa.cw)
                    wa.ch = max(float(DESK_MIN_H), wa.ch)
                    win.x, win.y, win.w, win.h = wa.cx, wa.cy, wa.cw, wa.ch
                self._record_live_draw(win, wa)

        # Dock pill expand / collapse
        idx = 0
        while idx < len(self.dock_ids):
            d_dir = self.dock_dir[idx]
            if d_dir == 1:
                busy = True
                dt_p = anim_progress(now, self.dock_t0[idx], ANIM_DOCK_DUR, self.anim_scale)
                if dt_p >= 1.0:
                    self.dock_f[idx] = 1.0
                    self.dock_dir[idx] = 0
                else:
                    self.dock_f[idx] = lerp(self.dock_sf[idx], 1.0, ease_out_cubic(dt_p))
                idx += 1
            elif d_dir == 2:
                busy = True
                dt_p = anim_progress(now, self.dock_t0[idx], ANIM_DOCK_DUR, self.anim_scale)
                if dt_p >= 1.0:
                    self.dock_ids.pop(idx)
                    self.dock_f.pop(idx)
                    self.dock_sf.pop(idx)
                    self.dock_t0.pop(idx)
                    self.dock_dir.pop(idx)
                    continue
                else:
                    self.dock_f[idx] = lerp(self.dock_sf[idx], 0.0, ease_out_cubic(dt_p))
                idx += 1
            else:
                idx += 1

        if self.lnch_anim in (1, 2):
            busy = True
            if self.lnch_anim == 1:
                if self.anim_scale <= 0.0:
                    self.lnch_el = 999.0
                    t = 1.0
                else:
                    self.lnch_el = max(0.0, (now - self.lnch_t0) / self.anim_scale)
                    total_dur = self.lnch_dur + max(0, self.lnch_items_n - 1) * ANIM_LNCH_STAGGER
                    t = clamp(self.lnch_el / total_dur, 0.0, 1.0)
                if t >= 1.0:
                    self.lnch_ch = self.lnch_h
                    self.lnch_coff = 0.0
                    self.lnch_cy = self.lnch_y
                    self.lnch_anim = 4
                else:
                    t_cont = clamp(self.lnch_el / self.lnch_dur, 0.0, 1.0)
                    e = ease_out_cubic(t_cont)
                    self.lnch_ch = max(0.0, lerp(self.lnch_sh, self.lnch_h, e))
                    self.lnch_coff = lerp(self.lnch_soff, 0.0, e)
                    self.lnch_cy = self.lnch_y + (self.lnch_h - self.lnch_ch) + self.lnch_coff
            else:
                t = anim_progress(now, self.lnch_t0, self.lnch_dur, self.anim_scale)
                if t >= 1.0:
                    self.lnch_ch = float(ANIM_LNCH_MIN_H)
                    self.lnch_coff = float(ANIM_LNCH_OFF_Y)
                    self.lnch_cy = self.lnch_y + (self.lnch_h - self.lnch_ch) + self.lnch_coff
                    self.lnch_anim = 3
                else:
                    e = ease_out_cubic(t)
                    self.lnch_ch = max(0.0, lerp(self.lnch_sh, float(ANIM_LNCH_MIN_H), e))
                    self.lnch_coff = lerp(self.lnch_soff, float(ANIM_LNCH_OFF_Y), e)
                    self.lnch_cy = self.lnch_y + (self.lnch_h - self.lnch_ch) + self.lnch_coff
        elif self.lnch_anim in (3, 4):
            busy = True

        if self.lh_active == 1:
            busy = True
            t = anim_progress(now, self.lh_t0, ANIM_LNCH_HOV_DUR, self.anim_scale)
            if t >= 1.0:
                self.lh_cy = self.lh_ey
                self.lh_active = 2
            else:
                self.lh_cy = lerp(self.lh_sy, self.lh_ey, ease_out_cubic(t))
        elif self.lh_active == 2:
            busy = True

        if self.dk_active == 1:
            busy = True
            t = anim_progress(now, self.dk_t0, ANIM_DOCK_DUR, self.anim_scale)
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
            t = anim_progress(now, self.exp_t0, dur, self.anim_scale)
            if t >= 1.0:
                self.exp_cy = self.exp_ey
                self.exp_anim = 4 if self.exp_anim == 1 else 3
            else:
                e = ease_out_cubic(t)
                self.exp_cy = lerp(self.exp_sy, self.exp_ey, e)
        elif self.exp_anim in (3, 4):
            busy = True

        # Finish-frame cleanup
        if self.lnch_anim in (3, 4):
            self.lnch_anim = 0
        if self.lh_active == 2:
            self.lh_active = 0
        if self.dk_active == 2:
            self.dk_active = 0
        if self.exp_anim in (3, 4):
            self.exp_anim = 0

        return busy

    def _draw_full_scene(self) -> list[str]:
        cmds: list[str] = ["wallpaper"]
        anim_wids = set(self.wa_anims.keys())
        for i, win in enumerate(self.wins):
            wa = self.wa_anims.get(win.wid)
            if wa is None:
                if not win.minimized and not is_window_occluded(self.wins, i, anim_wids=anim_wids):
                    cmds.append(f"win:{win.wid}")
            elif wa.kind in (1, 2, 3):
                cmds.append(f"win_live:{win.wid}")
        cmds.append("dock")
        for win in self.wins:
            wa = self.wa_anims.get(win.wid)
            if wa is not None and wa.kind in (4, 5):
                cmds.append(f"win_live:{win.wid}")
        if self.lnch_open == 1 or self.lnch_anim in (1, 2, 4):
            cmds.append("launcher")
        if self.exp_active == 1 or self.exp_anim in (1, 2, 4):
            cmds.append("export")
        self.full_dirty = False
        self.bar_dirty = False
        self.fps_dirty = False
        self.hover_dirty = 0
        for win in self.wins:
            win.dirty = 0
        return cmds

    def render_frame(self, now: float) -> list[str]:
        """Mirror Session wm_draw: return ordered draw ops for one frame (empty list = 0 redraws)."""
        busy = False
        if self.drag_active == 0 and self.resize_active == 0:
            busy = self.step(now)

        if self.drag_active == 1:
            if self.wins:
                top = self.wins[-1]
                if top.x == self.drag_old_x and top.y == self.drag_old_y and not self.full_dirty:
                    return []
                cmds = self._draw_full_scene()
                self.drag_old_x = top.x
                self.drag_old_y = top.y
                return cmds
            return []

        if self.resize_active == 1:
            if self.wins:
                top = self.wins[-1]
                if top.w == self.resize_old_w and top.h == self.resize_old_h and not self.full_dirty:
                    return []
                cmds = self._draw_full_scene()
                self.resize_old_w = top.w
                self.resize_old_h = top.h
                return cmds
            return []

        any_full = False
        any_dirty = False
        for win in self.wins:
            if win.dirty > 0:
                if win.minimized and win.wid not in self.wa_anims:
                    win.dirty = 0
                else:
                    if win.dirty == DIRTY_FULL:
                        any_full = True
                    any_dirty = True

        if self.full_dirty or self.bar_dirty or busy or any_full:
            return self._draw_full_scene()

        if not self.fps_dirty and self.hover_dirty == 0 and not any_dirty:
            return []

        lnch_rect = (float(DESK_DOCK_X), self.lnch_y, 164.0, self.lnch_h)
        need_full = False
        for i, win in enumerate(self.wins):
            if win.dirty == DIRTY_PARTIAL:
                if win.minimized:
                    win.dirty = 0
                elif is_window_occluded(self.wins, i, 0, 0):
                    win.dirty = 0
                elif has_overlap_above(self.wins, i, self.lnch_open, lnch_rect, self.exp_active):
                    need_full = True
                    break

        if need_full:
            return self._draw_full_scene()

        cmds: list[str] = []
        for win in self.wins:
            if win.dirty == DIRTY_PARTIAL:
                cmds.append(f"partial:{win.wid}")
                win.dirty = 0

        if self.hover_dirty == 1:
            cmds.append("dock")
            self.fps_dirty = False
        elif self.fps_dirty:
            cmds.append("fps")
            self.fps_dirty = False

        if self.hover_dirty == 2 and self.wins:
            top = self.wins[-1]
            if not top.minimized and top.wid == self.focus_id:
                cmds.append(f"btns:{top.wid}")

        if self.hover_dirty == 3 and self.lnch_open == 1:
            cmds.append("launcher")

        self.hover_dirty = 0
        return cmds

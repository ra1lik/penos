"""Minimalist Stage 1 diagnostic scene testing primitives, ASCII text, clipping, and FPS."""
from __future__ import annotations

from sb3gen import BlockBuilder, Project, Sprite, join

from ..config import (
    COL_ACCENT,
    COL_AMBER,
    COL_BG,
    COL_BORDER,
    COL_CYAN,
    COL_GREEN,
    COL_MUTED,
    COL_PANEL,
    COL_PURPLE,
    COL_RED,
    COL_TEXT,
    COL_TOPBAR,
    SCREEN_W,
)
from ..state import DisplayListWriter, OSState


def build_stage1_demo(project: Project, state: OSState) -> Sprite:
    sp = project.add_sprite("Demo", visible=False)
    b = BlockBuilder(sp, project)
    b.set_column("demo", header_note="STAGE 1 DIAGNOSTIC SCENE (PRIMITIVES, TEXT, CLIPPING, FPS)")
    dl = DisplayListWriter(sp, b, state)

    with b.def_proc("demo_draw", [], warp=True) as (draw_proc, _):
        vx = state.vp_x
        vy = state.vp_y
        # Clip all gfxtest rendering to active viewport
        dl.clip_push(vx, vy, state.vp_w, state.vp_h)
        dl.clear(COL_BG)

        # Top diagnostic bar (0, 0, 640, 34)
        dl.fill_rect(vx, vy, SCREEN_W, 34, COL_TOPBAR)
        dl.line(vx, vy + 34, vx + SCREEN_W, vy + 34, 1, COL_BORDER)
        dl.text("PenOS gfxtest (q or click to return)", vx + 14, vy + 10, 14, COL_TEXT, 0)
        dl.text(
            join("FPS: ", join(state.os_fps, join("  F:", state.os_frame))),
            vx + 488,
            vy + 11,
            12,
            COL_GREEN,
            1,
        )

        # Left panel: Primitives (16, 46, 294, 150)
        dl.fill_rect(vx + 16, vy + 46, 294, 150, COL_PANEL)
        dl.stroke_rect(vx + 16, vy + 46, 294, 150, 1, COL_BORDER)
        dl.text("PRIMITIVES", vx + 26, vy + 54, 11, COL_ACCENT, 0)

        # Filled rects (large, medium, 8x8, 2px strip)
        dl.fill_rect(vx + 26, vy + 74, 72, 34, COL_ACCENT)
        dl.fill_rect(vx + 108, vy + 74, 34, 24, COL_GREEN)
        dl.fill_rect(vx + 152, vy + 74, 8, 8, COL_AMBER)
        dl.fill_rect(vx + 168, vy + 74, 48, 2, COL_CYAN)

        # Stroked rects (1px, 2px, 4px)
        dl.stroke_rect(vx + 26, vy + 118, 64, 32, 1, COL_TEXT)
        dl.stroke_rect(vx + 100, vy + 118, 56, 32, 2, COL_PURPLE)
        dl.stroke_rect(vx + 166, vy + 118, 48, 32, 4, COL_AMBER)

        # Horizontal, vertical, and diagonal lines (1px, 2px, 4px)
        dl.line(vx + 26, vy + 162, vx + 140, vy + 162, 1, COL_MUTED)
        dl.line(vx + 26, vy + 172, vx + 140, vy + 172, 2, COL_CYAN)
        dl.line(vx + 26, vy + 184, vx + 140, vy + 184, 4, COL_RED)
        dl.line(vx + 156, vy + 158, vx + 156, vy + 188, 2, COL_GREEN)
        dl.line(vx + 170, vy + 158, vx + 214, vy + 188, 2, COL_TEXT)
        dl.line(vx + 214, vy + 158, vx + 170, vy + 188, 1, COL_ACCENT)

        # Filled & stroked circles
        dl.fill_circle(vx + 260, vy + 96, 22, COL_PURPLE)
        dl.stroke_circle(vx + 260, vy + 156, 22, 2, COL_CYAN)
        dl.fill_circle(vx + 260, vy + 156, 8, COL_AMBER)

        # Right panel: Text Engine ASCII (324, 46, 300, 150)
        dl.fill_rect(vx + 324, vy + 46, 300, 150, COL_PANEL)
        dl.stroke_rect(vx + 324, vy + 46, 300, 150, 1, COL_BORDER)
        dl.text("TEXT ENGINE (ASCII)", vx + 334, vy + 54, 11, COL_ACCENT, 0)

        dl.text("PenOS 2D! 0123", vx + 334, vy + 72, 22, COL_TEXT, 0)
        dl.text("The quick brown fox jumps!", vx + 334, vy + 102, 15, COL_GREEN, 0)
        dl.text("ABCDEFGHIJKLMNOPQRSTUVWXYZ", vx + 334, vy + 124, 10, COL_MUTED, 0)
        dl.text("abcdefghijklmnopqrstuvwxyz", vx + 334, vy + 138, 10, COL_MUTED, 0)
        dl.text("0123456789 !\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~", vx + 334, vy + 152, 9, COL_CYAN, 0)
        dl.text("MONO: 0123456789 ABC xyz", vx + 334, vy + 170, 10, COL_AMBER, 1)

        # Bottom panel: Clipping Tests (16, 208, 608, 140)
        dl.fill_rect(vx + 16, vy + 208, 608, 140, COL_PANEL)
        dl.stroke_rect(vx + 16, vy + 208, 608, 140, 1, COL_BORDER)
        dl.text("CLIPPING TESTS (ZERO BLEED OUTSIDE BORDERS)", vx + 26, vy + 216, 10, COL_ACCENT, 0)

        # Box 1: Clipped Primitives (26, 234, 184, 102)
        dl.stroke_rect(vx + 26, vy + 234, 184, 102, 1, COL_BORDER)
        dl.clip_push(vx + 26, vy + 234, 184, 102)
        dl.fill_rect(vx + 10, vy + 246, 60, 44, COL_RED)
        dl.stroke_rect(vx + 160, vy + 222, 66, 48, 4, COL_AMBER)
        dl.line(vx + 10, vy + 220, vx + 226, vy + 350, 3, COL_CYAN)
        dl.line(vx + 226, vy + 220, vx + 10, vy + 350, 2, COL_GREEN)
        dl.fill_circle(vx + 118, vy + 234, 24, COL_PURPLE)
        dl.stroke_circle(vx + 210, vy + 290, 24, 3, COL_ACCENT)
        dl.clip_pop()
        dl.text("1. PRIMS CLIP", vx + 32, vy + 238, 9, COL_TEXT, 0)

        # Box 2: Clipped Text (228, 234, 184, 102)
        dl.stroke_rect(vx + 228, vy + 234, 184, 102, 1, COL_BORDER)
        dl.clip_push(vx + 228, vy + 234, 184, 102)
        dl.text("LEFT_OVERFLOW_CLIPPED_TEXT_RIGHT", vx + 206, vy + 256, 14, COL_GREEN, 0)
        dl.text("TOP CUT", vx + 330, vy + 228, 14, COL_RED, 0)
        dl.text("CENTERED OK", vx + 268, vy + 282, 12, COL_TEXT, 0)
        dl.text("BOTTOM CUT", vx + 252, vy + 326, 14, COL_AMBER, 0)
        dl.clip_pop()
        dl.text("2. TEXT CLIP", vx + 234, vy + 238, 9, COL_TEXT, 0)

        # Box 3: Nested Clip Stack (430, 234, 184, 102)
        dl.stroke_rect(vx + 430, vy + 234, 184, 102, 1, COL_BORDER)
        dl.clip_push(vx + 430, vy + 234, 184, 102)
        dl.stroke_rect(vx + 454, vy + 254, 140, 68, 1, COL_ACCENT)
        # Inner clip intentionally extends past outer right edge (454+190 > 430+184)
        dl.clip_push(vx + 454, vy + 254, 190, 68)
        dl.fill_rect(vx + 440, vy + 244, 220, 90, COL_TOPBAR)
        dl.line(vx + 440, vy + 250, vx + 640, vy + 330, 3, COL_PURPLE)
        dl.text("NESTED INNER CLIPPING", vx + 442, vy + 276, 12, COL_CYAN, 0)
        dl.clip_pop()
        # After pop, outer clip is active again (outside inner box, inside outer box)
        dl.text("POP OK", vx + 554, vy + 240, 10, COL_GREEN, 0)
        dl.clip_pop()
        dl.text("3. NESTED CLIP", vx + 436, vy + 238, 9, COL_TEXT, 0)
        dl.clip_pop()

    with b.when_broadcast_received("os:draw"):
        with b.if_(state.os_mode.eq("gfxtest")):
            b.call(draw_proc)

    b.auto_layout()
    return sp

"""Global display constants, display-list opcodes, and diagnostic palette."""
from __future__ import annotations

SCREEN_W = 640
SCREEN_H = 360
HALF_W = 320
HALF_H = 180
TARGET_FPS = 60

# OS metadata & timing/input constants
OS_NAME = "PenOS"
OS_VERSION = "0.6.91"
DT_MAX = 0.1
KB_REPEAT_DELAY = 0.40
KB_REPEAT_RATE = 0.045

# Dirty flags
DIRTY_NONE = 0
DIRTY_PARTIAL = 1
DIRTY_FULL = 2

# Material 3 Expressive Dark Theme Tokens (640x360, neutral-plum surfaces)
M3_SURFACE = 0x121116
M3_SURFACE_DIM = 0x0B0A0F
M3_SURF_LOW = 0x1A1820
M3_SURF_DEFAULT = 0x201E28
M3_SURF_HIGH = 0x2A2735
M3_SURF_HIGHEST = 0x353143
M3_SURF_HOVER = 0x423D52

M3_PRIMARY = 0xCBB7FF
M3_PRIMARY_HOVER = 0xDDD0FF
M3_ON_PRIMARY = 0x241645
M3_PRIMARY_CONT = 0x433568
M3_ON_PRIMARY_CONT = 0xEAE0FF
M3_FOCUS_OUTLINE = 0x7A6BA8

M3_SECONDARY = 0x9CD4BE
M3_SECONDARY_CONT = 0x243B34
M3_TERTIARY = 0xF2B8C6
M3_TERTIARY_CONT = 0x4B2B36
M3_ERROR = 0xF28B82
M3_ON_ERROR = 0x2C1111
M3_AMBER = 0xF0C97A
M3_CYAN = 0x8CD8E8

M3_ON_SURFACE = 0xEAE6F0
M3_ON_SURFACE_VAR = 0xB6AEBE
M3_MUTED = 0x7E7689
M3_OUTLINE = 0x585266
M3_OUTLINE_VAR = 0x343040

M3_WALL_SHAPE1 = 0x1B1726
M3_WALL_SHAPE2 = 0x171A24
M3_WALL_SHAPE3 = 0x231C32

# Material 3 Expressive Theme Presets (v0.6.5)
THEME_PRESETS: dict[str, dict[str, int]] = {
    "dark": {
        "surface": M3_SURFACE,
        "surface_dim": M3_SURFACE_DIM,
        "surf_low": M3_SURF_LOW,
        "surf_def": M3_SURF_DEFAULT,
        "surf_high": M3_SURF_HIGH,
        "surf_highest": M3_SURF_HIGHEST,
        "surf_hover": M3_SURF_HOVER,
        "primary": M3_PRIMARY,
        "primary_hov": M3_PRIMARY_HOVER,
        "on_primary": M3_ON_PRIMARY,
        "primary_cont": M3_PRIMARY_CONT,
        "on_prim_cont": M3_ON_PRIMARY_CONT,
        "focus_out": M3_FOCUS_OUTLINE,
        "on_surface": M3_ON_SURFACE,
        "on_surf_var": M3_ON_SURFACE_VAR,
        "muted": M3_MUTED,
        "outline": M3_OUTLINE,
        "outline_var": M3_OUTLINE_VAR,
        "wall1": M3_WALL_SHAPE1,
        "wall2": M3_WALL_SHAPE2,
        "wall3": M3_WALL_SHAPE3,
    },
    "light": {
        "surface": 0xECEAF2,
        "surface_dim": 0xC6C2D1,
        "surf_low": 0xFAF9FD,
        "surf_def": 0xF1EEF7,
        "surf_high": 0xE6E1F0,
        "surf_highest": 0xD9D2E6,
        "surf_hover": 0xCBC2DC,
        "primary": 0x5E43B3,
        "primary_hov": 0x7257C8,
        "on_primary": 0xFFFFFF,
        "primary_cont": 0xDDD3FA,
        "on_prim_cont": 0x221054,
        "focus_out": 0x6E56BA,
        "on_surface": 0x1C1A24,
        "on_surf_var": 0x4B4659,
        "muted": 0x6E687D,
        "outline": 0x8A839B,
        "outline_var": 0xCBC5D8,
        "wall1": 0xE1DCF0,
        "wall2": 0xDDE6EE,
        "wall3": 0xE9DCF0,
    },
    "ocean": {
        "surface": 0x0D141C,
        "surface_dim": 0x070C12,
        "surf_low": 0x121C27,
        "surf_def": 0x182534,
        "surf_high": 0x203144,
        "surf_highest": 0x2A3F57,
        "surf_hover": 0x354F6B,
        "primary": 0x7AD7F0,
        "primary_hov": 0xA3E4F7,
        "on_primary": 0x082834,
        "primary_cont": 0x1B495E,
        "on_prim_cont": 0xD7F4FC,
        "focus_out": 0x4DA4BF,
        "on_surface": 0xE4EEF5,
        "on_surf_var": 0xA4B8C9,
        "muted": 0x6D8296,
        "outline": 0x485E73,
        "outline_var": 0x293B4D,
        "wall1": 0x132233,
        "wall2": 0x10262E,
        "wall3": 0x1A2E45,
    },
    "sunset": {
        "surface": 0x181113,
        "surface_dim": 0x100A0C,
        "surf_low": 0x22181B,
        "surf_def": 0x2B1E22,
        "surf_high": 0x38272C,
        "surf_highest": 0x473238,
        "surf_hover": 0x573E45,
        "primary": 0xFFB394,
        "primary_hov": 0xFFC9B2,
        "on_primary": 0x42180A,
        "primary_cont": 0x663122,
        "on_prim_cont": 0xFFE4D9,
        "focus_out": 0xC77B61,
        "on_surface": 0xF5E9E6,
        "on_surf_var": 0xC9B1AC,
        "muted": 0x8F7671,
        "outline": 0x6B524E,
        "outline_var": 0x423033,
        "wall1": 0x29181C,
        "wall2": 0x261B16,
        "wall3": 0x361E24,
    },
}

# Terminal layout & M3 Expressive TTY palette
COL_TERM_BG = M3_SURF_LOW
COL_TERM_HDR = M3_SURF_HIGH
COL_TERM_BORDER = M3_OUTLINE_VAR
COL_TERM_TEXT = M3_ON_SURFACE
COL_TERM_MUTED = M3_MUTED
COL_TERM_GREEN = M3_SECONDARY
COL_TERM_CYAN = M3_CYAN
COL_TERM_ACCENT = M3_PRIMARY
COL_TERM_AMBER = M3_AMBER
COL_TERM_RED = M3_ERROR
COL_TERM_CURSOR = M3_PRIMARY

TTY_FONT_SIZE = 12
TTY_LINE_H = 15
TTY_HDR_H = 22
TTY_PAD_X = 8
TTY_PAD_Y = 6
TTY_MAX_LINES = 200
TTY_CURSOR_BLINK = 0.50

# VFS syscall opcodes
VFS_OP_INIT = 1
VFS_OP_RESOLVE = 2
VFS_OP_GET_PATH = 3
VFS_OP_LIST = 4
VFS_OP_MKDIR = 5
VFS_OP_TOUCH = 6
VFS_OP_READ = 7
VFS_OP_WRITE = 8
VFS_OP_RM = 9
VFS_OP_STAT = 10
VFS_OP_MV = 11
VFS_OP_CP = 12
VFS_OP_SNAP_SAVE = 13
VFS_OP_SNAP_LOAD = 14

# VFS error codes
VFS_OK = 0
VFS_ERR_NOT_FOUND = 1
VFS_ERR_NOT_DIR = 2
VFS_ERR_EXISTS = 3
VFS_ERR_IS_DIR = 4
VFS_ERR_BUSY = 5
VFS_ERR_INVALID = 6

# Keyboard event type codes
KB_CHAR = 1
KB_ENTER = 2
KB_BACKSPACE = 3
KB_UP = 5
KB_DOWN = 6
KB_LEFT = 7
KB_RIGHT = 8
KB_SCROLL_UP = 9
KB_SCROLL_DOWN = 10

# Display-list opcodes consumed by Gfx sprite
DL_CLEAR = 1       # p1 = bg_color (-1 = transparent)
DL_CLIP_RESET = 2
DL_CLIP_SET = 3    # x, y, w, h
DL_CLIP_PUSH = 4   # x, y, w, h
DL_CLIP_POP = 5
DL_FILL_RECT = 6   # x, y, w, h, p1 = color
DL_STROKE_RECT = 7 # x, y, w, h, p1 = thickness, p2 = color
DL_LINE = 8        # x = x0, y = y0, w = x1, h = y1, p1 = thickness, p2 = color
DL_FILL_CIRCLE = 9 # x = cx, y = cy, w = radius, p1 = color
DL_STROKE_CIRCLE = 10  # x = cx, y = cy, w = radius, p1 = thickness, p2 = color
DL_TEXT = 11       # x, y, w = size, p1 = color, p2 = mono (0|1), s = text
DL_FILL_TRI = 17       # x=x0, y=y0, w=x1, h=y1, p1=x2, p2=y2, s=color
DL_FILL_RRECT = 18     # x, y, w, h, p1 = radius, p2 = color
DL_STROKE_RRECT = 19   # x, y, w, h, p1 = radius, p2 = thickness, s = color
DL_ICON = 20           # x, y, w = size, p1 = icon_id, p2 = color

# Unified vector micro-icon IDs (rendered by Gfx gfx_draw_icon)
ICON_TERM = 1
ICON_FILES = 2
ICON_EDIT = 3
ICON_CUBE = 4
ICON_PAINT = 5
ICON_VECTOR = 6
ICON_PS = 7
ICON_UP = 8
ICON_FILE = 9
ICON_GEAR = 10
ICON_PLUS = 11

# Unified scrollbar geometry
SB_W = 6
SB_R = 3
SB_PAD_R = 4
SB_HIT_W = 12

# Stage 3/6 GUI / WM / Mouse / Files layout & M3 Expressive palette
TILE_BAR_H = 24
TILE_GAP = 4
TILE_BORDER = 2

DESK_DOCK_H = 28
DESK_DOCK_MB = 6
DESK_DOCK_X = 12
DESK_DOCK_W = 616
DESK_DOCK_R = 14
DESK_BAR_H = 38
DESK_HDR_H = 24
DESK_WIN_R = 8
DESK_BORDER = 2
DESK_BOTTOM_PAD = 6
DESK_SHADOW_DX = 2
DESK_SHADOW_DY = 3

DESK_MIN_W = 160
DESK_MIN_H = 120
DESK_RESIZE_HIT = 10
DESK_EDGE_HIT = 5
MS_DRAG_THRESH = 3

COL_WM_BG = M3_SURFACE
COL_WM_BAR = M3_SURF_DEFAULT
COL_WM_BORDER = M3_OUTLINE_VAR
COL_WM_FOCUS = M3_PRIMARY
COL_WM_HDR = M3_SURF_DEFAULT
COL_WM_HDR_FOCUS = M3_SURF_HIGH
COL_WM_BTN = M3_SURF_HIGHEST
COL_WM_CLOSE = M3_ERROR
COL_WM_PREFIX_BG = M3_AMBER
COL_WM_PREFIX_FG = M3_ON_PRIMARY
COL_FM_BG = M3_SURF_LOW
COL_FM_SEL = M3_PRIMARY_CONT
COL_WHITE = 0xFFFFFF

FM_BAR_H = 24
FM_ROW_H = 18

# Stage 4/6 Editor & PenScript Runtime constants
ED_BAR_H = 24
ED_LINE_H = 15
ED_FONT_SIZE = 11
COL_ED_BG = M3_SURF_LOW
COL_ED_CUR_LINE = M3_SURF_HIGH
COL_ED_GUTTER = M3_MUTED

VM_MAX_STEPS_GUI = 1000000
VM_MAX_STEPS_CLI = 2000000
VM_MAX_GUI_PROCS = 4
VM_NUM_SLOTS = 5
VM_CODE_STRIDE = 65536
VM_VAR_STRIDE = 8192
VM_ARR_STRIDE = 131072
VM_CSTK_STRIDE = 512

VM_OP_SET = 1
VM_OP_UNOP = 2
VM_OP_BINOP = 3
VM_OP_JMP = 4
VM_OP_JZ = 5
VM_OP_CALL = 6
VM_OP_RET = 7
VM_OP_HALT = 8
VM_OP_CLEAR = 9
VM_OP_RECT = 10
VM_OP_BOX = 11
VM_OP_LINE = 12
VM_OP_CIRCLE = 13
VM_OP_RING = 14
VM_OP_TEXT = 15
VM_OP_VFS_READ = 16
VM_OP_VFS_WRITE = 17
VM_OP_VFS_LIST = 18
VM_OP_VFS_MKDIR = 19
VM_OP_VFS_RM = 20
VM_OP_VFS_STAT = 21
VM_OP_PRINT = 22
VM_OP_WIN_TITLE = 23
VM_OP_WIN_CLOSE = 24
VM_OP_EXEC = 25
VM_OP_REDRAW = 26
VM_OP_ARR_CLEAR = 27
VM_OP_ARR_PUSH = 28
VM_OP_ARR_GET = 29
VM_OP_ARR_SET = 30
VM_OP_ARR_LEN = 31
VM_OP_ARR_DEL = 32
VM_OP_ARR_POP = 33
VM_OP_ARR_RESIZE = 34
VM_OP_KDOWN = 35
VM_OP_TRI = 36
VM_OP_VFS_LS = 37
VM_OP_VFS_MV = 38
VM_OP_VFS_CP = 39
VM_OP_STR_SUB = 40
VM_OP_STR_FIND = 41
VM_OP_RGB = 42
VM_OP_CLIP_SET = 43
VM_OP_CLIP_GET = 44
VM_OP_SYS_EXPORT = 45
VM_OP_SYS_SPAWN = 46
VM_OP_CFG_GET = 47
VM_OP_CFG_SET = 48
VM_OP_CFG_RELOAD = 49
VM_OP_UI_COLOR = 50
VM_OP_UI_HIT = 51
VM_OP_UI_PANEL = 52
VM_OP_UI_BUTTON = 53
VM_OP_UI_TOGGLE = 54
VM_OP_UI_SLIDER = 55
VM_OP_UI_TAB = 56
VM_OP_SYS_INFO = 57
VM_OP_SYS_SNAP_SAVE = 58
VM_OP_SYS_SET_WM = 59
VM_OP_SYS_APP_INSTALL = 60

# Minimalist diagnostic Stage 1 palette (24-bit RGB)
COL_BG = 0x0F141B
COL_TOPBAR = 0x161E29
COL_PANEL = 0x141B24
COL_BORDER = 0x2F3D50
COL_TEXT = 0xE6EDF3
COL_MUTED = 0x8B949E
COL_ACCENT = 0x58A6FF
COL_GREEN = 0x3FB950
COL_AMBER = 0xD29922
COL_RED = 0xF85149
COL_PURPLE = 0xBC8CFF
COL_CYAN = 0x39C5CF

"""Global display constants, display-list opcodes, and diagnostic palette."""
from __future__ import annotations

SCREEN_W = 640
SCREEN_H = 360
HALF_W = 320
HALF_H = 180
TARGET_FPS = 60

# OS metadata & timing/input constants
OS_NAME = "PenOS"
OS_VERSION = "0.5.1"
DT_MAX = 0.1
KB_REPEAT_DELAY = 0.40
KB_REPEAT_RATE = 0.045

# Dirty flags
DIRTY_NONE = 0
DIRTY_PARTIAL = 1
DIRTY_FULL = 2

# Terminal layout & dark Linux TTY palette
COL_TERM_BG = 0x0B0F14
COL_TERM_HDR = 0x111720
COL_TERM_BORDER = 0x222C3A
COL_TERM_TEXT = 0xD8E0E8
COL_TERM_MUTED = 0x7D8897
COL_TERM_GREEN = 0x3FB950
COL_TERM_CYAN = 0x39C5CF
COL_TERM_ACCENT = 0x58A6FF
COL_TERM_AMBER = 0xE3B341
COL_TERM_RED = 0xF85149
COL_TERM_CURSOR = 0xD8E0E8

TTY_FONT_SIZE = 12
TTY_LINE_H = 15
TTY_HDR_H = 20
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
DL_SC_RESET = 12   # clear SC_* and begin recording clip-safe scene commands
DL_SC_STOP = 13    # stop recording into SC_*
DL_DAMAGE_REPLAY = 14  # x, y, w, h: clip_push damage rect, replay SC_*, clip_pop
DL_SC_MARK_FPS = 15    # record SC_OP.length() as sc_fps_idx
DL_SC_PATCH_FPS = 16   # s = new FPS text; update SC_STR[sc_fps_idx]
DL_FILL_TRI = 17       # x=x0, y=y0, w=x1, h=y1, p1=x2, p2=y2, s=color

# Stage 3 GUI / WM / Mouse / Files layout & palette
TILE_BAR_H = 22
TILE_GAP = 4
TILE_BORDER = 2
DESK_BAR_H = 24
DESK_HDR_H = 20
DESK_BORDER = 1
MS_DRAG_THRESH = 3

COL_WM_BG = 0x0D1117
COL_WM_BAR = 0x161B22
COL_WM_BORDER = 0x2B3442
COL_WM_FOCUS = 0x58A6FF
COL_WM_HDR = 0x161B22
COL_WM_HDR_FOCUS = 0x1F2A38
COL_WM_BTN = 0x212833
COL_WM_CLOSE = 0xD94343
COL_WM_PREFIX_BG = 0xE3B341
COL_WM_PREFIX_FG = 0x0B0F14
COL_FM_BG = 0x0F141B
COL_FM_SEL = 0x1E2A3A
COL_WHITE = 0xFFFFFF

# Stage 4 Editor & PenScript Runtime constants
ED_BAR_H = 22
ED_LINE_H = 15
ED_FONT_SIZE = 11
COL_ED_BG = 0x0E131A
COL_ED_CUR_LINE = 0x182230
COL_ED_GUTTER = 0x526072

VM_MAX_STEPS_GUI = 250000
VM_MAX_STEPS_CLI = 500000
VM_MAX_GUI_PROCS = 4
VM_NUM_SLOTS = 5
VM_CODE_STRIDE = 32768
VM_VAR_STRIDE = 4096
VM_ARR_STRIDE = 65536
VM_CSTK_STRIDE = 256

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

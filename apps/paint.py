"""PenPaint - Grid Pixel Editor with VFS Save/Load in PenPy."""
from penos import app, gfx, inp, sys, vfs, floor

app.window("PenPaint", 276, 212)

GRID_W = 24
GRID_H = 16
CELL = 10
OX = 18
OY = 28
ART_PATH = "/home/user/art.pimg"


class Swatch:
    def __init__(self, x: int, y: int, col: int):
        self.x = x
        self.y = y
        self.col = col


class Btn:
    def __init__(self, x: int, y: int, w: int, h: int, label: str):
        self.x = x
        self.y = y
        self.w = w
        self.h = h
        self.label = label

    def hit(self, mx: float, my: float) -> int:
        if mx >= self.x and mx < self.x + self.w and my >= self.y and my < self.y + self.h:
            return 1
        return 0


palette: list[Swatch] = []
buttons: list[Btn] = []
canvas = [0] * (GRID_W * GRID_H)

cur_col = 0x58A6FF
brush = 1
status_msg = "Draw:Drag  Erase:Shift"


def clear_canvas():
    for i in range(GRID_W * GRID_H):
        canvas[i] = 0x0D1117


def save_art():
    global status_msg
    out = ""
    for idx in range(GRID_W * GRID_H):
        c = canvas[idx]
        if c != 0x0D1117:
            pidx = 2
            for p in range(8):
                sw: Swatch = palette[p]
                if sw.col == c:
                    pidx = p
            out += f"#{idx}:{pidx};"
    vfs.write(ART_PATH, out, 0)
    if sys.err == 0:
        status_msg = "Saved art.pimg"
    else:
        status_msg = "Save err"


def load_art():
    global status_msg
    data = vfs.read(ART_PATH)
    if sys.err != 0:
        status_msg = "No saved art"
        return
    clear_canvas()
    for idx in range(GRID_W * GRID_H):
        key = f"#{idx}:"
        if key in data:
            if f"{key}1;" in data:
                canvas[idx] = 0xFFFFFF
            elif f"{key}2;" in data:
                canvas[idx] = 0x58A6FF
            elif f"{key}3;" in data:
                canvas[idx] = 0x3FB950
            elif f"{key}4;" in data:
                canvas[idx] = 0xE3B341
            elif f"{key}5;" in data:
                canvas[idx] = 0xF85149
            elif f"{key}6;" in data:
                canvas[idx] = 0xBC8CFF
            elif f"{key}7;" in data:
                canvas[idx] = 0x39C5CF
    status_msg = "Loaded art.pimg"


def init():
    global cur_col
    cols = [
        0x0D1117,
        0xFFFFFF,
        0x58A6FF,
        0x3FB950,
        0xE3B341,
        0xF85149,
        0xBC8CFF,
        0x39C5CF,
    ]
    for i in range(8):
        palette.append(Swatch(6 + i * 16, 4, cols[i]))
    cur_col = 0x58A6FF

    buttons.append(Btn(142, 4, 30, 14, "B1"))
    buttons.append(Btn(176, 4, 30, 14, "Clr"))
    buttons.append(Btn(210, 4, 30, 14, "Sav"))
    buttons.append(Btn(244, 4, 28, 14, "Lod"))
    clear_canvas()
    # Pre-draw a tiny PenOS smiley emblem
    for x in range(9, 15):
        canvas[4 * GRID_W + x] = 0x58A6FF
        canvas[11 * GRID_W + x] = 0x58A6FF
    canvas[6 * GRID_W + 9] = 0xE3B341
    canvas[6 * GRID_W + 14] = 0xE3B341
    canvas[9 * GRID_W + 9] = 0x3FB950
    canvas[9 * GRID_W + 14] = 0x3FB950
    for x in range(10, 14):
        canvas[10 * GRID_W + x] = 0x3FB950
    app.redraw()


def paint_cell(gx: int, gy: int, col: int):
    for dy in range(brush):
        for dx in range(brush):
            nx = gx + dx
            ny = gy + dy
            if 0 <= nx < GRID_W and 0 <= ny < GRID_H:
                canvas[ny * GRID_W + nx] = col


def tick():
    global cur_col, brush, status_msg
    dirty = 0

    if inp.mclick == 1:
        for i in range(8):
            sw: Swatch = palette[i]
            if inp.mx >= sw.x and inp.mx < sw.x + 14 and inp.my >= sw.y and inp.my < sw.y + 14:
                cur_col = sw.col
                status_msg = f"Color #{i}"
                dirty = 1

        b0: Btn = buttons[0]
        if b0.hit(inp.mx, inp.my):
            brush = 2 if brush == 1 else 1
            b0.label = f"B{brush}"
            dirty = 1
        b1: Btn = buttons[1]
        if b1.hit(inp.mx, inp.my):
            clear_canvas()
            status_msg = "Cleared"
            dirty = 1
        b2: Btn = buttons[2]
        if b2.hit(inp.mx, inp.my):
            save_art()
            dirty = 1
        b3: Btn = buttons[3]
        if b3.hit(inp.mx, inp.my):
            load_art()
            dirty = 1

    if inp.mdown == 1:
        gx = floor((inp.mx - OX) / CELL)
        gy = floor((inp.my - OY) / CELL)
        if 0 <= gx < GRID_W and 0 <= gy < GRID_H:
            col = 0x0D1117 if inp.shift == 1 else cur_col
            paint_cell(gx, gy, col)
            dirty = 1

    if inp.key == "c":
        clear_canvas()
        status_msg = "Cleared"
        dirty = 1
    if inp.key == "b":
        brush = 2 if brush == 1 else 1
        buttons[0].label = f"B{brush}"
        dirty = 1

    if dirty == 1:
        app.redraw()


def draw():
    gfx.clear(0x0B0F14)
    gfx.rect(0, 0, sys.w, 22, 0x161B22)
    gfx.line(0, 22, sys.w, 22, 1, 0x2B3442)

    for i in range(8):
        sw: Swatch = palette[i]
        gfx.rect(sw.x, sw.y, 14, 14, sw.col)
        if sw.col == cur_col:
            gfx.box(sw.x - 1, sw.y - 1, 16, 16, 1, 0xFFFFFF)
        else:
            gfx.box(sw.x, sw.y, 14, 14, 1, 0x2B3442)

    for i in range(4):
        bt: Btn = buttons[i]
        gfx.rect(bt.x, bt.y, bt.w, bt.h, 0x212833)
        gfx.text(bt.x + 4, bt.y + 3, 9, 0xD8E0E8, bt.label)

    # Canvas grid
    gfx.box(OX - 1, OY - 1, GRID_W * CELL + 2, GRID_H * CELL + 2, 1, 0x2B3442)
    for gy in range(GRID_H):
        py = OY + gy * CELL
        for gx in range(GRID_W):
            col = canvas[gy * GRID_W + gx]
            if col != 0x0D1117:
                gfx.rect(OX + gx * CELL, py, CELL, CELL, col)

    # Footer
    gfx.rect(0, sys.h - 18, sys.w, 18, 0x161B22)
    gfx.text(8, sys.h - 14, 9, 0x8B949E, status_msg)
    gfx.text(sys.w - 64, sys.h - 14, 9, 0x3FB950, f"FPS:{sys.fps:.0f}")

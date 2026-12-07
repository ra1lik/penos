"""3D Wire/Filled Shape Viewer in PenPy (classes, lists, tri, kdown)."""
from penos import app, gfx, inp, sys, sin, cos, rgb, floor

app.window("Cube3D", 276, 212)


class Vec3:
    def __init__(self, x: float, y: float, z: float):
        self.x = x
        self.y = y
        self.z = z


class Face:
    def __init__(self, a: int, b: int, c: int, r: int, g: int, bl: int):
        self.a = a
        self.b = b
        self.c = c
        self.r = r
        self.g = g
        self.bl = bl


verts: list[Vec3] = []
faces: list[Face] = []
px = [0.0] * 8
py = [0.0] * 8
pz = [0.0] * 8

# Reusable draw scratch buffers (allocated once, cleared per frame)
vis_f = [0] * 12
vis_z = [0.0] * 12
vis_c = [0] * 12

rx = 22.0
ry = 35.0
zoom = 175.0
auto_spin = 1
shape_id = 1


def load_cube():
    global shape_id
    shape_id = 1
    verts.clear()
    faces.clear()
    verts.append(Vec3(-1.0, -1.0, -1.0))
    verts.append(Vec3(1.0, -1.0, -1.0))
    verts.append(Vec3(1.0, 1.0, -1.0))
    verts.append(Vec3(-1.0, 1.0, -1.0))
    verts.append(Vec3(-1.0, -1.0, 1.0))
    verts.append(Vec3(1.0, -1.0, 1.0))
    verts.append(Vec3(1.0, 1.0, 1.0))
    verts.append(Vec3(-1.0, 1.0, 1.0))

    # Front (+Z), Back (-Z), Right (+X), Left (-X), Top (+Y), Bottom (-Y)
    faces.append(Face(4, 5, 6, 88, 166, 255))
    faces.append(Face(4, 6, 7, 88, 166, 255))
    faces.append(Face(1, 0, 3, 63, 185, 80))
    faces.append(Face(1, 3, 2, 63, 185, 80))
    faces.append(Face(5, 1, 2, 227, 179, 65))
    faces.append(Face(5, 2, 6, 227, 179, 65))
    faces.append(Face(0, 4, 7, 248, 81, 73))
    faces.append(Face(0, 7, 3, 248, 81, 73))
    faces.append(Face(7, 6, 2, 188, 140, 255))
    faces.append(Face(7, 2, 3, 188, 140, 255))
    faces.append(Face(0, 1, 5, 57, 197, 207))
    faces.append(Face(0, 5, 4, 57, 197, 207))
    app.set_title("Cube3D [Cube]")


def load_octa():
    global shape_id
    shape_id = 2
    verts.clear()
    faces.clear()
    verts.append(Vec3(0.0, 1.45, 0.0))
    verts.append(Vec3(1.25, 0.0, 0.0))
    verts.append(Vec3(0.0, 0.0, 1.25))
    verts.append(Vec3(-1.25, 0.0, 0.0))
    verts.append(Vec3(0.0, 0.0, -1.25))
    verts.append(Vec3(0.0, -1.45, 0.0))

    faces.append(Face(0, 2, 1, 88, 166, 255))
    faces.append(Face(0, 3, 2, 57, 197, 207))
    faces.append(Face(0, 4, 3, 188, 140, 255))
    faces.append(Face(0, 1, 4, 63, 185, 80))
    faces.append(Face(5, 1, 2, 227, 179, 65))
    faces.append(Face(5, 2, 3, 248, 81, 73))
    faces.append(Face(5, 3, 4, 88, 166, 255))
    faces.append(Face(5, 4, 1, 63, 185, 80))
    app.set_title("Cube3D [Octa]")


def init():
    load_cube()
    app.redraw()


def tick():
    global rx, ry, zoom, auto_spin
    changed = 0
    if inp.kdown("a") or inp.kdown("left"):
        ry -= 110.0 * sys.dt
        changed = 1
    if inp.kdown("d") or inp.kdown("right"):
        ry += 110.0 * sys.dt
        changed = 1
    if inp.kdown("w") or inp.kdown("up"):
        rx -= 110.0 * sys.dt
        changed = 1
    if inp.kdown("s") or inp.kdown("down"):
        rx += 110.0 * sys.dt
        changed = 1
    if inp.kdown("q"):
        zoom -= 90.0 * sys.dt
        if zoom < 90.0:
            zoom = 90.0
        changed = 1
    if inp.kdown("e"):
        zoom += 90.0 * sys.dt
        if zoom > 280.0:
            zoom = 280.0
        changed = 1

    if inp.key == "1" and shape_id != 1:
        load_cube()
        changed = 1
    if inp.key == "2" and shape_id != 2:
        load_octa()
        changed = 1
    if inp.key == " ":
        auto_spin = 1 - auto_spin
        changed = 1

    if inp.mclick == 1:
        if inp.my >= sys.h - 22 and inp.mx < 110:
            if shape_id == 1:
                load_octa()
            else:
                load_cube()
        else:
            auto_spin = 1 - auto_spin
        changed = 1

    if auto_spin == 1:
        ry += 48.0 * sys.dt
        rx += 21.0 * sys.dt
        changed = 1

    if changed == 1:
        app.redraw()


def draw():
    gfx.clear(0x0B0F14)

    cx = sys.w * 0.5
    cy = sys.h * 0.5 - 6.0
    sy = sin(ry)
    cy_a = cos(ry)
    sx = sin(rx)
    cx_a = cos(rx)

    nv = len(verts)
    for i in range(nv):
        v: Vec3 = verts[i]
        # Rotate Y then X
        x1 = v.x * cy_a + v.z * sy
        z1 = -v.x * sy + v.z * cy_a
        y2 = v.y * cx_a - z1 * sx
        z2 = v.y * sx + z1 * cx_a + 4.2
        px[i] = cx + (x1 / z2) * zoom
        py[i] = cy - (y2 / z2) * zoom
        pz[i] = z2

    vcnt = 0
    nf = len(faces)
    for i in range(nf):
        f: Face = faces[i]
        ax = px[f.a]
        ay = py[f.a]
        bx = px[f.b]
        by = py[f.b]
        cx_p = px[f.c]
        cy_p = py[f.c]
        # Screen-space cross product for back-face culling
        cross = (bx - ax) * (cy_p - ay) - (by - ay) * (cx_p - ax)
        if cross > 0:
            vis_f[vcnt] = i
            vis_z[vcnt] = (pz[f.a] + pz[f.b] + pz[f.c]) * 0.3333
            # Simple depth-based shading
            shade = 1.18 - (vis_z[vcnt] - 3.0) * 0.22
            if shade < 0.45:
                shade = 0.45
            if shade > 1.0:
                shade = 1.0
            vis_c[vcnt] = rgb(floor(f.r * shade), floor(f.g * shade), floor(f.bl * shade))
            vcnt += 1

    # Insertion sort back-to-front (largest Z first)
    for i in range(1, vcnt):
        kf = vis_f[i]
        kz = vis_z[i]
        kc = vis_c[i]
        j = i - 1
        while j >= 0 and vis_z[j] < kz:
            vis_f[j + 1] = vis_f[j]
            vis_z[j + 1] = vis_z[j]
            vis_c[j + 1] = vis_c[j]
            j -= 1
        vis_f[j + 1] = kf
        vis_z[j + 1] = kz
        vis_c[j + 1] = kc

    for i in range(vcnt):
        f = faces[vis_f[i]]
        gfx.tri(px[f.a], py[f.a], px[f.b], py[f.b], px[f.c], py[f.c], vis_c[i])

    # Compact HUD footer
    gfx.rect(0, sys.h - 20, sys.w, 20, 0x161B22)
    gfx.line(0, sys.h - 20, sys.w, sys.h - 20, 1, 0x2B3442)
    gfx.rect(4, sys.h - 17, 74, 14, 0x212833)
    gfx.text(8, sys.h - 15, 9, 0x58A6FF, "[1/2]Shape")
    gfx.text(84, sys.h - 15, 9, 0x8B949E, f"WASD/QE Tris:{vcnt} FPS:{sys.fps:.0f}")

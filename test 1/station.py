"""Abandoned Orbital Station - 3D First-Person Exploration for PenOS v0.5.0."""
from penos import app, gfx, inp, sys, sin, cos, sqrt, floor, abs, min, max, rgb

app.window("Station 3D", 320, 224)


class Vtx:
    def _schema(self):
        self.vx = 0.0
        self.vy = 0.0
        self.vz = 0.0
        self.tx = 0.0
        self.ty = 0.0
        self.tz = 0.0
        self.sx = 0.0
        self.sy = 0.0
        self.vnxt = 0


class Quad:
    def _schema(self):
        self.va = 0
        self.vb = 0
        self.vc = 0
        self.vd = 0
        self.nx = 0.0
        self.ny = 0.0
        self.nz = 0.0
        self.nd = 0.0
        self.tcol = 0
        self.qnxt_z = 0


class Edge:
    def _schema(self):
        self.ea = 0
        self.eb = 0
        self.ecol = 0
        self.enxt = 0


class QTri:
    def _schema(self):
        self.qpool = 0
        self.qnxt = 0
        self.qkind = 0
        self.qz = 0.0
        self.qcol = 0
        self.qx0 = 0.0
        self.qy0 = 0.0
        self.qx1 = 0.0
        self.qy1 = 0.0
        self.qx2 = 0.0
        self.qy2 = 0.0
        self.qx3 = 0.0
        self.qy3 = 0.0


class Star:
    def _schema(self):
        self.stx = 0.0
        self.sty = 0.0
        self.stz = 0.0
        self.stcol = 0
        self.stsz = 1
        self.stnxt = 0


class PVtx:
    def _schema(self):
        self.pvx = 0.0
        self.pvy = 0.0
        self.pvz = 0.0
        self.ptz = 0.0
        self.psx = 0.0
        self.psy = 0.0
        self.pvnxt = 0


class PTri:
    def _schema(self):
        self.pa = 0
        self.pb = 0
        self.pc = 0
        self.pnx = 0.0
        self.pny = 0.0
        self.pnz = 0.0
        self.pr = 0
        self.pg = 0
        self.pbl = 0
        self.pnxt = 0


# 3 Room-Zone linked-list heads (1=Airlock+Corridor, 2=Atrium, 3=Arch+Gallery)
v1_head: Vtx = 0
q1_head: Quad = 0
e1_head: Edge = 0
v2_head: Vtx = 0
q2_head: Quad = 0
e2_head: Edge = 0
v3_head: Vtx = 0
q3_head: Quad = 0
e3_head: Edge = 0
cur_zone = 1

st_head: Star = 0
pv_head: PVtx = 0
pt_head: PTri = 0
rv_head: PVtx = 0
rt_back: PTri = 0
rt_front: PTri = 0
av_head: PVtx = 0
at_head: PTri = 0
hv_head: Vtx = 0
he_head: Edge = 0

q_head: QTri = 0
qcur: QTri = 0
bk0: QTri = 0
bk1: QTri = 0
bk2: QTri = 0
bk3: QTri = 0
bk4: QTri = 0
bk5: QTri = 0
bk6: QTri = 0
bk7: QTri = 0

cam_x = 0.0
cam_y = 1.55
cam_z = 1.4
yaw = 0.0
pitch = 0.0
bob_phase = 0.0
bob_amp = 0.0

holo_ang = 0.0
planet_ang = 0.0
ast_ang = 0.0
show_hud = 1
dragging = 0
drag_mx = 0.0
drag_my = 0.0

NEAR = 0.22

fr_hw = 160.0
fr_hh = 112.0
fr_focal = 250.0
fr_sw = 320.0
fr_sh = 224.0
fr_sy = 0.0
fr_cy = 1.0
fr_sp = 0.0
fr_cp = 1.0
fr_ey = 1.55
tri_drawn = 0
line_drawn = 0
tri_total = 0


def mk_v(x: float, y: float, z: float) -> Vtx:
    global v1_head, v2_head, v3_head
    v = Vtx()
    v.vx = x
    v.vy = y
    v.vz = z
    if cur_zone == 1:
        v.vnxt = v1_head
        v1_head = v
    elif cur_zone == 2:
        v.vnxt = v2_head
        v2_head = v
    else:
        v.vnxt = v3_head
        v3_head = v
    return v


def add_quad_n(v0: Vtx, v1: Vtx, v2: Vtx, v3: Vtx, nx: float, ny: float, nz: float, col: int):
    global q1_head, q2_head, q3_head, tri_total
    ndotl = nx * (-0.32) + ny * 0.84 + nz * (-0.44)
    sh = 0.72 + ndotl * 0.28
    if sh < 0.42:
        sh = 0.42
    if sh > 1.04:
        sh = 1.04
    r = floor(col / 65536)
    g = floor((col % 65536) / 256)
    b = col % 256

    q = Quad()
    q.va = v0
    q.vb = v1
    q.vc = v2
    q.vd = v3
    q.nx = nx
    q.ny = ny
    q.nz = nz
    q.nd = nx * v0.vx + ny * v0.vy + nz * v0.vz
    q.tcol = rgb(floor(r * sh), floor(g * sh), floor(b * sh))
    if cur_zone == 1:
        q.qnxt_z = q1_head
        q1_head = q
    elif cur_zone == 2:
        q.qnxt_z = q2_head
        q2_head = q
    else:
        q.qnxt_z = q3_head
        q3_head = q
    tri_total += 2


def add_edge(v0: Vtx, v1: Vtx, col: int):
    global e1_head, e2_head, e3_head
    e = Edge()
    e.ea = v0
    e.eb = v1
    e.ecol = col
    if cur_zone == 1:
        e.enxt = e1_head
        e1_head = e
    elif cur_zone == 2:
        e.enxt = e2_head
        e2_head = e
    else:
        e.enxt = e3_head
        e3_head = e


def add_line3d(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float, col: int):
    add_edge(mk_v(x0, y0, z0), mk_v(x1, y1, z1), col)


def add_room_shell(x0: float, x1: float, y1: float, z0: float, z1: float, wcol: int, fcol: int, ccol: int):
    p000 = mk_v(x0, 0.0, z0)
    p100 = mk_v(x1, 0.0, z0)
    p101 = mk_v(x1, 0.0, z1)
    p001 = mk_v(x0, 0.0, z1)
    p010 = mk_v(x0, y1, z0)
    p110 = mk_v(x1, y1, z0)
    p111 = mk_v(x1, y1, z1)
    p011 = mk_v(x0, y1, z1)
    add_quad_n(p000, p100, p101, p001, 0.0, 1.0, 0.0, fcol)
    add_quad_n(p011, p111, p110, p010, 0.0, -1.0, 0.0, ccol)
    add_quad_n(p000, p001, p011, p010, 1.0, 0.0, 0.0, wcol)
    add_quad_n(p101, p100, p110, p111, -1.0, 0.0, 0.0, wcol)


def add_door_wall(zw: float, hw_room: float, y1: float, hw_door: float, yd: float, dir_z: int, col: int, trim_col: int):
    xl = -hw_room
    xr = hw_room
    dl = -hw_door
    dr = hw_door
    p0 = mk_v(xl, 0.0, zw)
    p1 = mk_v(dl, 0.0, zw)
    p2 = mk_v(dl, y1, zw)
    p3 = mk_v(xl, y1, zw)
    p4 = mk_v(dr, 0.0, zw)
    p5 = mk_v(xr, 0.0, zw)
    p6 = mk_v(xr, y1, zw)
    p7 = mk_v(dr, y1, zw)
    p8 = mk_v(dl, yd, zw)
    p9 = mk_v(dr, yd, zw)
    if dir_z < 0:
        add_quad_n(p0, p1, p2, p3, 0.0, 0.0, -1.0, col)
        add_quad_n(p4, p5, p6, p7, 0.0, 0.0, -1.0, col)
        add_quad_n(p8, p9, p7, p2, 0.0, 0.0, -1.0, col)
    else:
        add_quad_n(p1, p0, p3, p2, 0.0, 0.0, 1.0, col)
        add_quad_n(p5, p4, p7, p6, 0.0, 0.0, 1.0, col)
        add_quad_n(p9, p8, p2, p7, 0.0, 0.0, 1.0, col)
    add_edge(p8, p9, trim_col)


def add_box(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float, col: int, top_col: int):
    p000 = mk_v(x0, y0, z0)
    p100 = mk_v(x1, y0, z0)
    p110 = mk_v(x1, y1, z0)
    p010 = mk_v(x0, y1, z0)
    p001 = mk_v(x0, y0, z1)
    p101 = mk_v(x1, y0, z1)
    p111 = mk_v(x1, y1, z1)
    p011 = mk_v(x0, y1, z1)
    add_quad_n(p000, p100, p110, p010, 0.0, 0.0, -1.0, col)
    add_quad_n(p101, p001, p011, p111, 0.0, 0.0, 1.0, col)
    add_quad_n(p001, p000, p010, p011, -1.0, 0.0, 0.0, col)
    add_quad_n(p100, p101, p111, p110, 1.0, 0.0, 0.0, col)
    if top_col != -1:
        add_quad_n(p010, p110, p111, p011, 0.0, 1.0, 0.0, col if top_col == 0 else top_col)


def add_wall_z(x0: float, x1: float, y0: float, y1: float, zw: float, dir_z: int, col: int):
    p0 = mk_v(x0, y0, zw)
    p1 = mk_v(x1, y0, zw)
    p2 = mk_v(x1, y1, zw)
    p3 = mk_v(x0, y1, zw)
    if dir_z > 0:
        add_quad_n(p1, p0, p3, p2, 0.0, 0.0, 1.0, col)
    else:
        add_quad_n(p0, p1, p2, p3, 0.0, 0.0, -1.0, col)


def mk_pv(head_in: PVtx, x: float, y: float, z: float) -> PVtx:
    v = PVtx()
    v.pvx = x
    v.pvy = y
    v.pvz = z
    v.pvnxt = head_in
    return v


def add_ptri(head_in: PTri, a: PVtx, b: PVtx, c: PVtx, r: int, g: int, bl: int) -> PTri:
    ux = b.pvx - a.pvx
    uy = b.pvy - a.pvy
    uz = b.pvz - a.pvz
    wx = c.pvx - a.pvx
    wy = c.pvy - a.pvy
    wz = c.pvz - a.pvz
    nx = wy * uz - wz * uy
    ny = wz * ux - wx * uz
    nz = wx * uy - wy * ux
    ln = sqrt(nx * nx + ny * ny + nz * nz)
    if ln < 0.0001:
        return head_in
    t = PTri()
    t.pa = a
    t.pb = b
    t.pc = c
    t.pnx = nx / ln
    t.pny = ny / ln
    t.pnz = nz / ln
    t.pr = r
    t.pg = g
    t.pbl = bl
    t.pnxt = head_in
    return t


def add_rtri(head_in: PTri, a: PVtx, b: PVtx, c: PVtx) -> PTri:
    t = PTri()
    t.pa = a
    t.pb = b
    t.pc = c
    t.pnxt = head_in
    return t


def mk_hv(x: float, y: float, z: float) -> Vtx:
    global hv_head
    v = Vtx()
    v.vx = x
    v.vy = y
    v.vz = z
    v.vnxt = hv_head
    hv_head = v
    return v


def add_he(a: Vtx, b: Vtx, col: int):
    global he_head
    e = Edge()
    e.ea = a
    e.eb = b
    e.ecol = col
    e.enxt = he_head
    he_head = e


def build_station():
    global cur_zone

    # ZONE 1: Docking Airlock + Access Corridor
    cur_zone = 1
    add_room_shell(-2.4, 2.4, 3.0, 0.0, 3.8, 0x4C5462, 0x353B46, 0x2F3540)
    add_wall_z(-2.4, 2.4, 0.0, 3.0, 0.0, 1, 0x424A58)
    # Airlock hatch wireframe seal (diamond)
    h0 = mk_v(0.0, 2.25, 0.04)
    h1 = mk_v(1.05, 1.35, 0.04)
    h2 = mk_v(0.0, 0.45, 0.04)
    h3 = mk_v(-1.05, 1.35, 0.04)
    add_edge(h0, h1, 0xD8A228)
    add_edge(h1, h2, 0xD8A228)
    add_edge(h2, h3, 0xD8A228)
    add_edge(h3, h0, 0xD8A228)
    add_line3d(-2.38, 1.05, 0.2, -2.38, 1.05, 3.6, 0xD69E22)
    add_line3d(2.38, 1.05, 0.2, 2.38, 1.05, 3.6, 0xD69E22)
    add_quad_n(mk_v(-2.4, 2.35, 0.0), mk_v(-2.4, 2.35, 3.8), mk_v(-1.85, 3.0, 3.8), mk_v(-1.85, 3.0, 0.0), 0.76, -0.64, 0.0, 0x3A4250)
    add_quad_n(mk_v(2.4, 2.35, 3.8), mk_v(2.4, 2.35, 0.0), mk_v(1.85, 3.0, 0.0), mk_v(1.85, 3.0, 3.8), -0.76, -0.64, 0.0, 0x3A4250)
    add_door_wall(3.8, 2.4, 3.0, 1.7, 2.7, -1, 0x424A58, 0xD8A228)

    add_room_shell(-1.7, 1.7, 2.7, 3.8, 6.0, 0x404856, 0x2C323E, 0x272D38)

    # ZONE 2: Central Atrium + Hologram
    cur_zone = 2
    add_room_shell(-5.2, 5.2, 4.0, 6.0, 16.5, 0x424A58, 0x2E3440, 0x282E3A)
    add_door_wall(6.0, 5.2, 4.0, 1.7, 2.7, 1, 0x3A4250, 0x3A4A60)
    add_door_wall(16.5, 5.2, 4.0, 2.2, 3.1, -1, 0x3A4250, 0x3A7898)
    # 2 Bold Structural Columns flanking Pedestal & Hologram
    for k in range(2):
        sgn = -1.0 if k == 0 else 1.0
        cx = 3.2 * sgn
        add_box(cx - 0.44, 0.0, 10.81, cx + 0.44, 4.0, 11.69, 0x4E5666, -1)

    # Sleek Central Pedestal
    add_box(-0.62, 0.0, 10.63, 0.62, 0.90, 11.87, 0x384252, 0x22B8D8)

    # 3D Wireframe Hologram (6-edge bipyramid + 4-edge tilted orbital diamond)
    hc_top = mk_hv(0.0, 0.58, 0.0)
    hc_bot = mk_hv(0.0, -0.58, 0.0)
    for k in range(3):
        ang = k * 120.0
        hn = mk_hv(0.42 * cos(ang), 0.0, 0.42 * sin(ang))
        add_he(hc_top, hn, 0x62F0FF)
        add_he(hc_bot, hn, 0x34B8D8)

    r_prev = mk_hv(0.78, 0.22, 0.0)
    r_first = r_prev
    for k in range(1, 3):
        ang = k * 120.0
        rn = mk_hv(0.78 * cos(ang), 0.22 * cos(ang), 0.78 * sin(ang))
        add_he(r_prev, rn, 0x229EC0)
        r_prev = rn
    add_he(r_prev, r_first, 0x229EC0)

    # ZONE 3: Archway + Observation Gallery
    cur_zone = 3
    add_room_shell(-2.2, 2.2, 3.1, 16.5, 17.5, 0x343C4A, 0x242A34, 0x202630)
    add_room_shell(-6.0, 6.0, 4.2, 17.5, 24.0, 0x2E3644, 0x202632, 0x1C222C)
    add_door_wall(17.5, 6.0, 4.2, 2.2, 3.1, 1, 0x2C3442, 0x3A7898)

    add_wall_z(-6.0, 6.0, 0.0, 0.68, 24.0, -1, 0x262C38)
    add_wall_z(-6.0, 6.0, 3.65, 4.2, 24.0, -1, 0x222834)
    add_wall_z(-6.0, -5.45, 0.68, 3.65, 24.0, -1, 0x262C38)
    add_wall_z(5.45, 6.0, 0.68, 3.65, 24.0, -1, 0x262C38)

    wl1 = mk_v(-5.45, 0.68, 24.0)
    wl2 = mk_v(-5.45, 3.65, 24.0)
    wr0 = mk_v(5.45, 0.68, 24.0)
    wr3 = mk_v(5.45, 3.65, 24.0)
    add_edge(wl1, wr0, 0x485A74)
    add_edge(wl2, wr3, 0x485A74)
    add_edge(wl1, wl2, 0x485A74)
    add_edge(wr0, wr3, 0x485A74)
    add_line3d(-1.9, 0.68, 24.0, -1.9, 3.65, 24.0, 0x263244)
    add_line3d(1.9, 0.68, 24.0, 1.9, 3.65, 24.0, 0x263244)
    add_line3d(-5.45, 3.18, 24.0, 5.45, 3.18, 24.0, 0x222D3D)

    add_box(-5.3, 0.0, 19.4, -4.3, 0.92, 21.4, 0x303846, 0x286888)
    add_box(4.3, 0.0, 19.4, 5.3, 0.92, 21.4, 0x303846, 0x9C6828)


def build_space_objects():
    global st_head, pv_head, pt_head, rv_head, rt_back, rt_front, av_head, at_head

    for k in range(16):
        az = ((k * 137) % 120) - 60.0
        el = ((k * 43) % 54) - 20.0
        ce = cos(el)
        s = Star()
        s.stx = sin(az) * ce
        s.sty = sin(el)
        s.stz = cos(az) * ce
        m = k % 3
        s.stcol = 0xFFF0D4 if m == 0 else 0xC8DCFF
        s.stsz = 2 if (k % 5 == 0) else 1
        s.stnxt = st_head
        st_head = s

    prad = 11.5
    p_top = mk_pv(pv_head, 0.0, prad, 0.0)
    pv_head = p_top
    p_bot = mk_pv(pv_head, 0.0, -prad, 0.0)
    pv_head = p_bot

    r_hi = prad * cos(32.0)
    y_hi = prad * sin(32.0)
    r_lo = prad * cos(-32.0)
    y_lo = prad * sin(-32.0)

    hi_first: PVtx = 0
    hi_prev: PVtx = 0
    lo_first: PVtx = 0
    lo_prev: PVtx = 0
    for k in range(7):
        if k == 6:
            vh = hi_first
            vl = lo_first
        else:
            ang = k * 60.0
            ca = cos(ang)
            sa = sin(ang)
            vh = mk_pv(pv_head, r_hi * ca, y_hi, r_hi * sa)
            pv_head = vh
            ang2 = ang + 30.0
            vl = mk_pv(pv_head, r_lo * cos(ang2), y_lo, r_lo * sin(ang2))
            pv_head = vl
        if k == 0:
            hi_first = vh
            lo_first = vl
        else:
            pt_head = add_ptri(pt_head, p_top, hi_prev, vh, 212, 138, 92)
            pt_head = add_ptri(pt_head, hi_prev, lo_prev, vl, 186, 108, 72)
            pt_head = add_ptri(pt_head, hi_prev, vl, vh, 198, 122, 80)
            pt_head = add_ptri(pt_head, lo_prev, p_bot, vl, 146, 86, 66)
        hi_prev = vh
        lo_prev = vl

    # Tilted Planetary Ring split into static back (k=1..4, +Z) and front (k=5..8, -Z) lists
    ri = 14.5
    ro = 20.5
    ri_first: PVtx = 0
    ro_first: PVtx = 0
    ri_prev: PVtx = 0
    ro_prev: PVtx = 0
    s18 = sin(-18.0)
    c18 = cos(-18.0)
    s22 = sin(22.0)
    c22 = cos(22.0)
    for k in range(7):
        if k == 6:
            vi = ri_first
            vo = ro_first
        else:
            ang = k * 60.0
            ca = cos(ang)
            sa = sin(ang)
            ix = ri * ca
            iz = ri * sa
            ox = ro * ca
            oz = ro * sa
            iy1 = -iz * s18
            iz1 = iz * c18
            oy1 = -oz * s18
            oz1 = oz * c18
            vi = mk_pv(rv_head, ix * c22 - iy1 * s22, ix * s22 + iy1 * c22, iz1)
            rv_head = vi
            vo = mk_pv(rv_head, ox * c22 - oy1 * s22, ox * s22 + oy1 * c22, oz1)
            rv_head = vo
        if k == 0:
            ri_first = vi
            ro_first = vo
        elif k <= 3:
            rt_back = add_rtri(rt_back, ri_prev, ro_prev, vo)
            rt_back = add_rtri(rt_back, ri_prev, vo, vi)
        else:
            rt_front = add_rtri(rt_front, ri_prev, ro_prev, vo)
            rt_front = add_rtri(rt_front, ri_prev, vo, vi)
        ri_prev = vi
        ro_prev = vo

    a_top = mk_pv(av_head, 0.1, 1.35, -0.1)
    av_head = a_top
    a_bot = mk_pv(av_head, -0.15, -1.15, 0.1)
    av_head = a_bot
    a_prev: PVtx = 0
    a_first: PVtx = 0
    for k in range(5):
        if k == 4:
            an = a_first
        else:
            ang = k * 90.0
            an = mk_pv(av_head, 1.25 * cos(ang), 0.15 if (k % 2 == 0) else -0.12, 1.2 * sin(ang))
            av_head = an
        if k == 0:
            a_first = an
        else:
            at_head = add_ptri(at_head, a_top, a_prev, an, 134, 130, 126)
            at_head = add_ptri(at_head, a_prev, a_bot, an, 114, 110, 108)
        a_prev = an


def init():
    global q_head, qcur
    prev_q: QTri = 0
    for i in range(65):
        q = QTri()
        q.qpool = prev_q
        prev_q = q
    q_head = prev_q
    qcur = q_head

    build_station()
    build_space_objects()
    app.redraw()


def can_move(x: float, z: float) -> int:
    ax = abs(x)
    ok = 0
    if ax <= 1.98 and z >= 0.42 and z <= 3.38:
        ok = 1
    if ax <= 1.28 and z >= 3.20 and z <= 6.60:
        ok = 1
    if ax <= 4.78 and z >= 6.42 and z <= 16.08:
        ok = 1
    if ax <= 1.78 and z >= 15.90 and z <= 18.10:
        ok = 1
    if ax <= 5.58 and z >= 17.92 and z <= 23.58:
        ok = 1
    if ok == 0:
        return 0
    if abs(ax - 3.2) < 0.86 and abs(z - 11.25) < 0.86:
        return 0
    if ax < 1.04 and abs(z - 11.25) < 1.04:
        return 0
    if ax > 3.88 and z > 18.98 and z < 21.82:
        return 0
    return 1


def tick():
    global cam_x, cam_z, yaw, pitch, bob_phase, bob_amp
    global holo_ang, planet_ang, ast_ang, show_hud, dragging, drag_mx, drag_my

    dt = sys.dt
    if dt > 0.05:
        dt = 0.05

    holo_ang = (holo_ang + 34.0 * dt) % 360.0
    planet_ang = (planet_ang + 5.5 * dt) % 360.0
    ast_ang = (ast_ang + 18.0 * dt) % 360.0

    if inp.key == "h" or inp.key == "H":
        show_hud = 1 - show_hud

    turn_spd = 92.0
    if inp.kdown("left") or inp.kdown("q"):
        yaw = (yaw - turn_spd * dt) % 360.0
    if inp.kdown("right") or inp.kdown("e"):
        yaw = (yaw + turn_spd * dt) % 360.0
    if inp.kdown("up"):
        pitch += 55.0 * dt
    if inp.kdown("down"):
        pitch -= 55.0 * dt

    if inp.mclick == 1:
        dragging = 1
        drag_mx = inp.mx
        drag_my = inp.my
    if inp.mdown == 0:
        dragging = 0
    if dragging == 1:
        yaw = (yaw + (inp.mx - drag_mx) * 0.45) % 360.0
        pitch -= (inp.my - drag_my) * 0.35
        drag_mx = inp.mx
        drag_my = inp.my

    if pitch > 28.0:
        pitch = 28.0
    if pitch < -28.0:
        pitch = -28.0

    fwd = 0.0
    strf = 0.0
    if inp.kdown("w"):
        fwd += 1.0
    if inp.kdown("s"):
        fwd -= 1.0
    if inp.kdown("d"):
        strf += 1.0
    if inp.kdown("a"):
        strf -= 1.0

    if fwd != 0.0 or strf != 0.0:
        ln = sqrt(fwd * fwd + strf * strf)
        fwd = fwd / ln
        strf = strf / ln
        spd = 2.9
        if inp.kdown("shift") or (sys.focused == 1 and inp.shift == 1):
            spd = 4.8
        sy = sin(yaw)
        cy = cos(yaw)
        nx = cam_x + (sy * fwd + cy * strf) * spd * dt
        if can_move(nx, cam_z) == 1:
            cam_x = nx
        nz = cam_z + (cy * fwd - sy * strf) * spd * dt
        if can_move(cam_x, nz) == 1:
            cam_z = nz
        bob_phase = (bob_phase + 520.0 * dt) % 360.0
        bob_amp += (0.042 - bob_amp) * min(1.0, 10.0 * dt)
    else:
        bob_amp += (0.0 - bob_amp) * min(1.0, 10.0 * dt)

    app.redraw()


def insert_bucket(head: QTri, q: QTri, zdepth: float) -> QTri:
    if head == 0 or zdepth >= head.qz:
        q.qnxt = head
        return q
    prev: QTri = head
    cur: QTri = head.qnxt
    while cur != 0 and cur.qz > zdepth:
        prev = cur
        cur = cur.qnxt
    q.qnxt = cur
    prev.qnxt = q
    return head


def push_prim(kind: int, zdepth: float, col: int, x0: float, y0: float, x1: float, y1: float, x2: float, y2: float):
    global qcur, tri_drawn, line_drawn, bk0, bk1, bk2, bk3, bk4, bk5, bk6, bk7
    if qcur == 0:
        return
    q = qcur
    qcur = q.qpool
    q.qkind = kind
    q.qz = zdepth
    q.qcol = col
    q.qx0 = x0
    q.qy0 = y0
    q.qx1 = x1
    q.qy1 = y1
    q.qx2 = x2
    q.qy2 = y2

    if kind == 2:
        tri_drawn += 2
    elif kind == 0:
        tri_drawn += 1
    else:
        line_drawn += 1

    if zdepth >= 7.0:
        if zdepth >= 11.5:
            if zdepth >= 14.5:
                bk0 = insert_bucket(bk0, q, zdepth)
            else:
                bk1 = insert_bucket(bk1, q, zdepth)
        else:
            if zdepth >= 9.0:
                bk2 = insert_bucket(bk2, q, zdepth)
            else:
                bk3 = insert_bucket(bk3, q, zdepth)
    else:
        if zdepth >= 3.0:
            if zdepth >= 5.0:
                bk4 = insert_bucket(bk4, q, zdepth)
            else:
                bk5 = insert_bucket(bk5, q, zdepth)
        else:
            if zdepth >= 1.5:
                bk6 = insert_bucket(bk6, q, zdepth)
            else:
                bk7 = insert_bucket(bk7, q, zdepth)


def emit_tri_1(a: Vtx, b: Vtx, c: Vtx, col: int):
    t1 = (NEAR - a.tz) / (b.tz - a.tz)
    sx1 = fr_hw + ((a.tx + (b.tx - a.tx) * t1) / NEAR) * fr_focal
    sy1 = fr_hh - ((a.ty + (b.ty - a.ty) * t1) / NEAR) * fr_focal
    t2 = (NEAR - a.tz) / (c.tz - a.tz)
    sx2 = fr_hw + ((a.tx + (c.tx - a.tx) * t2) / NEAR) * fr_focal
    sy2 = fr_hh - ((a.ty + (c.ty - a.ty) * t2) / NEAR) * fr_focal
    push_prim(0, (a.tz + NEAR + NEAR) * 0.3333, col, a.sx, a.sy, sx1, sy1, sx2, sy2)


def emit_tri_2(a: Vtx, b: Vtx, c: Vtx, col: int):
    t1 = (NEAR - a.tz) / (c.tz - a.tz)
    sx1 = fr_hw + ((a.tx + (c.tx - a.tx) * t1) / NEAR) * fr_focal
    sy1 = fr_hh - ((a.ty + (c.ty - a.ty) * t1) / NEAR) * fr_focal
    t2 = (NEAR - b.tz) / (c.tz - b.tz)
    sx2 = fr_hw + ((b.tx + (c.tx - b.tx) * t2) / NEAR) * fr_focal
    sy2 = fr_hh - ((b.ty + (c.ty - b.ty) * t2) / NEAR) * fr_focal
    push_prim(0, (a.tz + b.tz + NEAR) * 0.3333, col, a.sx, a.sy, b.sx, b.sy, sx2, sy2)
    push_prim(0, (a.tz + NEAR + NEAR) * 0.3333, col, a.sx, a.sy, sx2, sy2, sx1, sy1)


def emit_clipped_tri(a: Vtx, b: Vtx, c: Vtx, col: int):
    in0 = 1 if a.tz >= NEAR else 0
    in1 = 1 if b.tz >= NEAR else 0
    in2 = 1 if c.tz >= NEAR else 0
    cnt = in0 + in1 + in2
    if cnt == 0:
        return

    if cnt == 3:
        push_prim(0, (a.tz + b.tz + c.tz) * 0.3333, col, a.sx, a.sy, b.sx, b.sy, c.sx, c.sy)
        return

    if cnt == 1:
        if in0 == 1:
            emit_tri_1(a, b, c, col)
        elif in1 == 1:
            emit_tri_1(b, c, a, col)
        else:
            emit_tri_1(c, a, b, col)
        return

    if in2 == 0:
        emit_tri_2(a, b, c, col)
    elif in0 == 0:
        emit_tri_2(b, c, a, col)
    else:
        emit_tri_2(c, a, b, col)


def emit_clipped_line(a: Vtx, b: Vtx, col: int, zbias: float):
    az = a.tz
    bz = b.tz
    in0 = 1 if az >= NEAR else 0
    in1 = 1 if bz >= NEAR else 0
    if in0 == 0 and in1 == 0:
        return
    asx = a.sx
    asy = a.sy
    bsx = b.sx
    bsy = b.sy
    if in0 == 0:
        t = (NEAR - az) / (bz - az)
        asx = fr_hw + ((a.tx + (b.tx - a.tx) * t) / NEAR) * fr_focal
        asy = fr_hh - ((a.ty + (b.ty - a.ty) * t) / NEAR) * fr_focal
        az = NEAR
    elif in1 == 0:
        t = (NEAR - bz) / (az - bz)
        bsx = fr_hw + ((b.tx + (a.tx - b.tx) * t) / NEAR) * fr_focal
        bsy = fr_hh - ((b.ty + (a.ty - b.ty) * t) / NEAR) * fr_focal
        bz = NEAR
    push_prim(1, (az + bz) * 0.5 - zbias, col, asx, asy, bsx, bsy, 0.0, 0.0)


def draw_zone(vh: Vtx, qh: Quad, eh: Edge):
    v = vh
    while v != 0:
        dx = v.vx - cam_x
        dy = v.vy - fr_ey
        dz = v.vz - cam_z
        x1 = dx * fr_cy - dz * fr_sy
        z1 = dx * fr_sy + dz * fr_cy
        y2 = dy * fr_cp - z1 * fr_sp
        z2 = dy * fr_sp + z1 * fr_cp
        v.tx = x1
        v.ty = y2
        v.tz = z2
        if z2 >= NEAR:
            v.sx = fr_hw + (x1 / z2) * fr_focal
            v.sy = fr_hh - (y2 / z2) * fr_focal
        v = v.vnxt

    qd = qh
    while qd != 0:
        if qd.nx * cam_x + qd.ny * fr_ey + qd.nz * cam_z > qd.nd:
            va: Vtx = qd.va
            vb: Vtx = qd.vb
            vc: Vtx = qd.vc
            vd: Vtx = qd.vd
            if va.tz >= NEAR and vb.tz >= NEAR and vc.tz >= NEAR and vd.tz >= NEAR:
                if qcur != 0:
                    qcur.qx3 = vd.sx
                    qcur.qy3 = vd.sy
                    push_prim(2, (va.tz + vb.tz + vc.tz + vd.tz) * 0.25, qd.tcol, va.sx, va.sy, vb.sx, vb.sy, vc.sx, vc.sy)
            elif va.tz >= NEAR or vb.tz >= NEAR or vc.tz >= NEAR or vd.tz >= NEAR:
                emit_clipped_tri(va, vb, vc, qd.tcol)
                emit_clipped_tri(va, vc, vd, qd.tcol)
        qd = qd.qnxt_z

    e = eh
    while e != 0:
        emit_clipped_line(e.ea, e.eb, e.ecol, 0.08)
        e = e.enxt


def proj_pv(v: PVtx, wx: float, wy: float, wz: float):
    dx = wx - cam_x
    dy = wy - fr_ey
    dz = wz - cam_z
    x1 = dx * fr_cy - dz * fr_sy
    z1 = dx * fr_sy + dz * fr_cy
    y2 = dy * fr_cp - z1 * fr_sp
    z2 = dy * fr_sp + z1 * fr_cp
    v.ptz = z2
    if z2 > 1.0:
        v.psx = fr_hw + (x1 / z2) * fr_focal
        v.psy = fr_hh - (y2 / z2) * fr_focal


def draw_ring_list(head: PTri):
    rt = head
    while rt != 0:
        ra = rt.pa
        rb = rt.pb
        rc = rt.pc
        if ra.ptz > 1.0 and rb.ptz > 1.0 and rc.ptz > 1.0:
            gfx.tri(ra.psx, ra.psy, rb.psx, rb.psy, rc.psx, rc.psy, 0xB8A68E)
        rt = rt.pnxt


def draw_space_backdrop():
    s = st_head
    while s != 0:
        x1 = s.stx * fr_cy - s.stz * fr_sy
        z1 = s.stx * fr_sy + s.stz * fr_cy
        y2 = s.sty * fr_cp - z1 * fr_sp
        z2 = s.sty * fr_sp + z1 * fr_cp
        if z2 > 0.12:
            sx = fr_hw + (x1 / z2) * fr_focal
            sy = fr_hh - (y2 / z2) * fr_focal
            if 0.0 <= sx < fr_sw and 0.0 <= sy < fr_sh:
                gfx.rect(sx, sy, s.stsz, s.stsz, s.stcol)
        s = s.stnxt

    pcx = 6.2
    pcy = 4.6
    pcz = 62.0
    pspin_s = sin(planet_ang)
    pspin_c = cos(planet_ang)

    rv = rv_head
    while rv != 0:
        proj_pv(rv, pcx + rv.pvx, pcy + rv.pvy, pcz + rv.pvz)
        rv = rv.pvnxt

    pv = pv_head
    while pv != 0:
        proj_pv(pv, pcx + pv.pvx * pspin_c + pv.pvz * pspin_s, pcy + pv.pvy, pcz - pv.pvx * pspin_s + pv.pvz * pspin_c)
        pv = pv.pvnxt

    draw_ring_list(rt_back)

    pt = pt_head
    while pt != 0:
        pa = pt.pa
        pb = pt.pb
        pc = pt.pc
        if pa.ptz > 1.0 and pb.ptz > 1.0 and pc.ptz > 1.0:
            if (pb.psx - pa.psx) * (pc.psy - pa.psy) - (pb.psy - pa.psy) * (pc.psx - pa.psx) < 0.0:
                wnx = pt.pnx * pspin_c + pt.pnz * pspin_s
                wnz = -pt.pnx * pspin_s + pt.pnz * pspin_c
                ndotl = wnx * (-0.68) + pt.pny * 0.50 + wnz * (-0.53)
                if ndotl < 0.0:
                    ndotl = 0.0
                sh = 0.16 + ndotl * 0.88
                if sh > 1.0:
                    sh = 1.0
                rr = floor(pt.pr * sh + 12.0 * (1.0 - sh))
                gg = floor(pt.pg * sh + 18.0 * (1.0 - sh))
                bb = floor(pt.pbl * sh + 36.0 * (1.0 - sh))
                gfx.tri(pa.psx, pa.psy, pb.psx, pb.psy, pc.psx, pc.psy, rgb(rr, gg, bb))
        pt = pt.pnxt

    draw_ring_list(rt_front)

    for idx in range(2):
        if idx == 0:
            acx = -9.8 + sin(ast_ang) * 1.4
            acy = 2.5 + cos(ast_ang * 0.7) * 0.5
            acz = 41.0
            asc = 1.05
            spin_a = ast_ang * 1.4
        else:
            acx = -2.2 + cos(ast_ang * 0.8) * 1.1
            acy = -0.6 + sin(ast_ang) * 0.35
            acz = 35.0
            asc = 0.68
            spin_a = -ast_ang * 1.9
        as_s = sin(spin_a)
        as_c = cos(spin_a)

        av = av_head
        while av != 0:
            lx = av.pvx * asc
            lz = av.pvz * asc
            proj_pv(av, acx + lx * as_c + lz * as_s, acy + av.pvy * asc, acz - lx * as_s + lz * as_c)
            av = av.pvnxt

        at = at_head
        while at != 0:
            aa = at.pa
            ab = at.pb
            ac = at.pc
            if aa.ptz > 1.0 and ab.ptz > 1.0 and ac.ptz > 1.0:
                if (ab.psx - aa.psx) * (ac.psy - aa.psy) - (ab.psy - aa.psy) * (ac.psx - aa.psx) < 0.0:
                    rx = at.pnx * as_c + at.pnz * as_s
                    rz = -at.pnx * as_s + at.pnz * as_c
                    ndotl = rx * (-0.68) + at.pny * 0.50 + rz * (-0.53)
                    if ndotl < 0.0:
                        ndotl = 0.0
                    sh = 0.22 + ndotl * 0.80
                    if sh > 1.0:
                        sh = 1.0
                    gfx.tri(
                        aa.psx, aa.psy, ab.psx, ab.psy, ac.psx, ac.psy,
                        rgb(floor(at.pr * sh), floor(at.pg * sh), floor(at.pbl * sh))
                    )
            at = at.pnxt


def draw_hud():
    if cam_z < 3.8:
        zone = "DOCKING AIRLOCK"
    elif cam_z < 6.0:
        zone = "ACCESS CORRIDOR"
    elif cam_z < 16.5:
        zone = "CENTRAL ATRIUM"
    else:
        zone = "OBSERVATION GALLERY"

    gfx.rect(6, 6, 136, 16, 0x101620)
    gfx.box(6, 6, 136, 16, 1, 0x2A3A4E)
    gfx.rect(9, 11, 4, 6, 0x32C8E8)
    gfx.text(17, 10, 9, 0xD8E4F0, zone, 1)

    hdg = floor(yaw % 360.0)
    if hdg < 0:
        hdg += 360
    if hdg < 45 or hdg >= 315:
        cdir = "N"
    elif hdg < 135:
        cdir = "E"
    elif hdg < 225:
        cdir = "S"
    else:
        cdir = "W"

    cx0 = fr_sw - 72.0
    gfx.rect(cx0, 6, 66, 16, 0x101620)
    gfx.box(cx0, 6, 66, 16, 1, 0x2A3A4E)
    gfx.text(cx0 + 5, 10, 9, 0x5CEEFF, f"{cdir} {hdg}", 1)

    gfx.rect(6, fr_sh - 18, 250, 13, 0x0C1118)
    gfx.text(10, fr_sh - 15, 8, 0x7A8CA2, "WASD Move  Shift Run  Q/E/Arr Look  H HUD", 1)


def flush_bucket(q: QTri):
    while q != 0:
        if q.qkind == 0:
            gfx.tri(q.qx0, q.qy0, q.qx1, q.qy1, q.qx2, q.qy2, q.qcol)
        elif q.qkind == 2:
            gfx.tri(q.qx0, q.qy0, q.qx1, q.qy1, q.qx2, q.qy2, q.qcol)
            gfx.tri(q.qx0, q.qy0, q.qx2, q.qy2, q.qx3, q.qy3, q.qcol)
        else:
            gfx.line(q.qx0, q.qy0, q.qx1, q.qy1, 1, q.qcol)
        q = q.qnxt


def draw():
    global qcur, fr_hw, fr_hh, fr_focal, fr_sw, fr_sh
    global fr_sy, fr_cy, fr_sp, fr_cp, fr_ey, tri_drawn, line_drawn
    global bk0, bk1, bk2, bk3, bk4, bk5, bk6, bk7

    gfx.clear(0x04070D)

    fr_sw = sys.w
    fr_sh = sys.h
    fr_hw = fr_sw * 0.5
    fr_hh = fr_sh * 0.5
    fr_focal = fr_sw * 0.78
    fr_sy = sin(yaw)
    fr_cy = cos(yaw)
    fr_sp = sin(pitch)
    fr_cp = cos(pitch)
    fr_ey = cam_y + sin(bob_phase) * bob_amp

    tri_drawn = 0
    line_drawn = 0
    qcur = q_head
    bk0 = 0
    bk1 = 0
    bk2 = 0
    bk3 = 0
    bk4 = 0
    bk5 = 0
    bk6 = 0
    bk7 = 0

    if cam_z > 16.6 and fr_cy > -0.30:
        draw_space_backdrop()

    if cam_z < 6.4 or (cam_z < 16.6 and fr_cy < -0.15):
        draw_zone(v1_head, q1_head, e1_head)

    if (cam_z >= 3.6 and (cam_z >= 5.2 or fr_cy > 0.15) and (cam_z < 16.6 or fr_cy < -0.25)) or (cam_z < 3.6 and fr_cy > 0.72):
        draw_zone(v2_head, q2_head, e2_head)

        hs = sin(holo_ang)
        hc = cos(holo_ang)
        hy_off = 2.02 + sin(holo_ang * 2.0) * 0.07
        hv = hv_head
        while hv != 0:
            wx = hv.vx * hc + hv.vz * hs
            wy = hy_off + hv.vy
            wz = 11.25 - hv.vx * hs + hv.vz * hc
            dx = wx - cam_x
            dy = wy - fr_ey
            dz = wz - cam_z
            x1 = dx * fr_cy - dz * fr_sy
            z1 = dx * fr_sy + dz * fr_cy
            y2 = dy * fr_cp - z1 * fr_sp
            z2 = dy * fr_sp + z1 * fr_cp
            hv.tx = x1
            hv.ty = y2
            hv.tz = z2
            if z2 >= NEAR:
                hv.sx = fr_hw + (x1 / z2) * fr_focal
                hv.sy = fr_hh - (y2 / z2) * fr_focal
            hv = hv.vnxt

        he = he_head
        while he != 0:
            emit_clipped_line(he.ea, he.eb, he.ecol, 0.02)
            he = he.enxt

    if cam_z > 15.5 or (cam_z > 11.5 and fr_cy > 0.25):
        draw_zone(v3_head, q3_head, e3_head)

    flush_bucket(bk0)
    flush_bucket(bk1)
    flush_bucket(bk2)
    flush_bucket(bk3)
    flush_bucket(bk4)
    flush_bucket(bk5)
    flush_bucket(bk6)
    flush_bucket(bk7)

    if show_hud == 1:
        draw_hud()

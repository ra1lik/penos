"""Autumn Campfire in the Woods - Cozy Stardew-inspired scene for PenOS."""
# @pkg name=Campfire icon=paint bin=/bin/campfire.ps
from penos import app, gfx, inp, sys, sin, cos, sqrt, floor, abs, min, max, rand, rgb

app.window("Autumn Campfire", 320, 224)

# --- Constants ---
MAX_STARS = 28
MAX_SPARKS = 30
MAX_LEAVES = 18
MAX_FIREFLIES = 10
SKY_BANDS = 12

MODE_NIGHT = 1
MODE_WIND = 2
MODE_DUSK = 3

# --- Pre-allocated Particle & Scene Pools (zero heap growth after init) ---
st_x: list[float] = [0.0] * MAX_STARS
st_y: list[float] = [0.0] * MAX_STARS
st_ph: list[float] = [0.0] * MAX_STARS
st_sp: list[float] = [0.0] * MAX_STARS
st_sz: list[int] = [1] * MAX_STARS
st_tint: list[int] = [0] * MAX_STARS

sp_act: list[int] = [0] * MAX_SPARKS
sp_x: list[float] = [0.0] * MAX_SPARKS
sp_y: list[float] = [0.0] * MAX_SPARKS
sp_vx: list[float] = [0.0] * MAX_SPARKS
sp_vy: list[float] = [0.0] * MAX_SPARKS
sp_age: list[float] = [0.0] * MAX_SPARKS
sp_life: list[float] = [1.0] * MAX_SPARKS
sp_ph: list[float] = [0.0] * MAX_SPARKS
sp_freq: list[float] = [200.0] * MAX_SPARKS

lf_x: list[float] = [0.0] * MAX_LEAVES
lf_y: list[float] = [0.0] * MAX_LEAVES
lf_vy: list[float] = [0.0] * MAX_LEAVES
lf_ph: list[float] = [0.0] * MAX_LEAVES
lf_sp: list[float] = [0.0] * MAX_LEAVES
lf_sz: list[float] = [1.0] * MAX_LEAVES
lf_col: list[int] = [0] * MAX_LEAVES

ff_bx: list[float] = [0.0] * MAX_FIREFLIES
ff_by: list[float] = [0.0] * MAX_FIREFLIES
ff_ph: list[float] = [0.0] * MAX_FIREFLIES
ff_gs: list[float] = [0.0] * MAX_FIREFLIES

stone_ang: list[float] = [20.0, 62.0, 108.0, 154.0, 200.0, 240.0, 280.0, 318.0, 352.0]
stone_rad: list[float] = [3.6, 3.3, 3.8, 3.4, 3.5, 3.7, 3.9, 3.4, 3.6]

# --- Scene State ---
mode = MODE_NIGHT
show_hud = 1
anim_t = 0.0
wind = 0.08
fire_boost = 0.0
spark_timer = 0.0
spark_cursor = 0

# Shooting star state
met_on = 0
met_x = 0.0
met_y = 0.0
met_vx = 0.0
met_vy = 0.0
met_age = 0.0
met_dur = 0.65
met_cd = 3.5


def clamp(v: float, lo: float, hi: float) -> float:
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v


def spawn_spark(burst: int) -> None:
    global spark_cursor
    idx = spark_cursor
    spark_cursor += 1
    if spark_cursor >= MAX_SPARKS:
        spark_cursor = 0

    sp_act[idx] = 1
    sp_x[idx] = rand(-7.5, 7.5)
    sp_y[idx] = rand(-6.0, -1.0)
    if burst == 1:
        sp_vx[idx] = rand(-22.0, 22.0) + wind * 14.0
        sp_vy[idx] = rand(-62.0, -34.0)
        sp_life[idx] = rand(1.0, 1.85)
    else:
        sp_vx[idx] = rand(-10.0, 10.0) + wind * 8.0
        sp_vy[idx] = rand(-42.0, -24.0)
        sp_life[idx] = rand(1.1, 2.0)
    sp_age[idx] = 0.0
    sp_ph[idx] = rand(0.0, 360.0)
    sp_freq[idx] = rand(160.0, 310.0)


def trigger_stoke() -> None:
    global fire_boost
    fire_boost = 1.0
    for _ in range(14):
        spawn_spark(1)


def launch_meteor(sx: float, sy: float) -> None:
    global met_on, met_x, met_y, met_vx, met_vy, met_age, met_dur, met_cd
    w = max(120.0, sys.w)
    h = max(90.0, sys.h)
    met_on = 1
    met_x = sx
    met_y = sy
    if sx > w * 0.55:
        met_vx = -w * rand(0.30, 0.44)
    else:
        met_vx = w * rand(0.30, 0.44)
    met_vy = h * rand(0.16, 0.26)
    met_age = 0.0
    met_dur = rand(0.55, 0.78)
    met_cd = rand(5.0, 8.5)


def reset_leaf(i: int, random_y: int) -> None:
    lf_x[i] = rand(-0.04, 1.04)
    if random_y == 1:
        lf_y[i] = rand(0.02, 0.92)
    else:
        lf_y[i] = rand(-0.08, -0.01)
    lf_vy[i] = rand(0.055, 0.105)
    lf_ph[i] = rand(0.0, 360.0)
    lf_sp[i] = rand(85.0, 155.0)
    lf_sz[i] = rand(0.85, 1.35)
    c_roll = rand(0.0, 3.0)
    if c_roll < 1.0:
        lf_col[i] = 0
    elif c_roll < 2.0:
        lf_col[i] = 1
    else:
        lf_col[i] = 2


def init() -> None:
    global met_cd, wind
    for i in range(MAX_STARS):
        st_x[i] = ((i * 37 + 13) % 94) * 0.01 + 0.03 + rand(-0.012, 0.012)
        st_y[i] = ((i * 53 + 7) % 47) * 0.01 + 0.04 + rand(-0.01, 0.01)
        st_ph[i] = rand(0.0, 360.0)
        st_sp[i] = rand(60.0, 145.0)
        if i % 7 == 0:
            st_sz[i] = 3
        elif i % 3 == 0:
            st_sz[i] = 2
        else:
            st_sz[i] = 1
        st_tint[i] = i % 3

    for i in range(MAX_SPARKS):
        sp_act[i] = 0
    for _ in range(12):
        spawn_spark(0)
        sp_age[spark_cursor - 1] = rand(0.0, 1.1)

    for i in range(MAX_LEAVES):
        reset_leaf(i, 1)

    for i in range(MAX_FIREFLIES):
        if i < 5:
            ff_bx[i] = rand(0.06, 0.24)
        else:
            ff_bx[i] = rand(0.76, 0.94)
        ff_by[i] = rand(0.62, 0.89)
        ff_ph[i] = rand(0.0, 360.0)
        ff_gs[i] = rand(65.0, 120.0)

    met_cd = 2.8
    wind = 0.06
    app.redraw()


def hud_btn_w(w: float) -> float:
    if w < 250.0:
        return 24.0
    return 50.0


def handle_input() -> None:
    global mode, show_hud
    w = max(120.0, sys.w)
    h = max(90.0, sys.h)
    sc = min(w / 320.0, h / 224.0)
    if sc < 0.45:
        sc = 0.45

    if inp.key == "1":
        mode = MODE_NIGHT
    elif inp.key == "2":
        mode = MODE_WIND
    elif inp.key == "3":
        mode = MODE_DUSK
    elif inp.key == "h" or inp.key == "H":
        show_hud = 1 - show_hud
    elif inp.key == " ":
        trigger_stoke()

    if inp.mclick == 1:
        mx = inp.mx
        my = inp.my
        # Check HUD pill clicks first
        if show_hud == 1 and my >= h - 22.0:
            bw = hud_btn_w(w)
            gap = 4.0
            x0 = 6.0
            if x0 <= mx <= x0 + bw:
                mode = MODE_NIGHT
                return
            x1 = x0 + bw + gap
            if x1 <= mx <= x1 + bw:
                mode = MODE_WIND
                return
            x2 = x1 + bw + gap
            if x2 <= mx <= x2 + bw:
                mode = MODE_DUSK
                return
            x3 = x2 + bw + gap
            hw = 22.0
            if x3 <= mx <= x3 + hw:
                show_hud = 0
                return
            return
        elif show_hud == 0 and my >= h - 20.0 and mx >= w - 34.0:
            show_hud = 1
            return

        # Campfire hit test
        cx = w * 0.50
        cy = h * 0.77
        dx = mx - cx
        dy = my - (cy - 10.0 * sc)
        hit_r = 36.0 * sc
        if dx * dx + dy * dy <= hit_r * hit_r:
            trigger_stoke()
            return

        # Sky click launches shooting star
        hor_y = h * 0.60
        if my < hor_y and 0.0 <= mx <= w and my >= 0.0:
            launch_meteor(mx, my)


def tick() -> None:
    global anim_t, wind, fire_boost, spark_timer, met_on, met_x, met_y, met_age, met_cd

    dt = sys.dt
    if dt <= 0.0:
        dt = 0.004
    if dt > 0.05:
        dt = 0.05

    anim_t += dt
    handle_input()

    w = max(120.0, sys.w)
    h = max(90.0, sys.h)

    # Smooth wind from horizontal cursor position + mode gusts
    nx = clamp((inp.mx / w) * 2.0 - 1.0, -1.0, 1.0)
    if mode == MODE_WIND:
        gust = 0.42 * sin(anim_t * 58.0) + 0.24 * sin(anim_t * 143.0)
        target_wind = nx * 1.15 + gust + 0.22
    else:
        breeze = 0.10 * sin(anim_t * 34.0)
        target_wind = nx * 0.58 + breeze
    wind += (target_wind - wind) * min(1.0, dt * 3.5)

    # Campfire boost decay
    if fire_boost > 0.0:
        fire_boost -= dt * 0.48
        if fire_boost < 0.0:
            fire_boost = 0.0

    # Continuous gentle spark spawning
    rate = 10.5 + fire_boost * 18.0
    if mode == MODE_WIND:
        rate += 4.0
    spark_timer += dt * rate
    while spark_timer >= 1.0:
        spark_timer -= 1.0
        spawn_spark(0)

    # Update sparks
    for i in range(MAX_SPARKS):
        if sp_act[i] == 1:
            sp_age[i] += dt
            if sp_age[i] >= sp_life[i]:
                sp_act[i] = 0
            else:
                wobble = sin(sp_age[i] * sp_freq[i] + sp_ph[i]) * 18.0
                sp_x[i] += (sp_vx[i] + wobble + wind * 28.0) * dt
                sp_y[i] += sp_vy[i] * dt
                sp_vx[i] *= max(0.0, 1.0 - dt * 1.1)

    # Update autumn leaves
    active_leaves = MAX_LEAVES if mode == MODE_WIND else 13
    wind_drift = 0.14 if mode == MODE_WIND else 0.055
    for i in range(active_leaves):
        flut = sin(anim_t * lf_sp[i] + lf_ph[i]) * (0.045 if mode == MODE_WIND else 0.025)
        fall_mul = 1.25 if mode == MODE_WIND else 1.0
        lf_x[i] += (wind * wind_drift + flut) * dt
        lf_y[i] += lf_vy[i] * fall_mul * dt
        if lf_y[i] > 1.03 or lf_x[i] < -0.10 or lf_x[i] > 1.10:
            reset_leaf(i, 0)
            if mode == MODE_WIND and wind > 0.25 and rand(0.0, 1.0) < 0.35:
                lf_x[i] = -0.04
                lf_y[i] = rand(0.05, 0.55)
            elif mode == MODE_WIND and wind < -0.25 and rand(0.0, 1.0) < 0.35:
                lf_x[i] = 1.04
                lf_y[i] = rand(0.05, 0.55)

    # Update shooting star
    if met_on == 1:
        met_age += dt
        met_x += met_vx * dt
        met_y += met_vy * dt
        if met_age >= met_dur:
            met_on = 0
    else:
        met_cd -= dt
        if met_cd <= 0.0:
            launch_meteor(w * rand(0.14, 0.84), h * rand(0.05, 0.26))

    app.redraw()


def sky_rgb(t: float) -> str:
    t = clamp(t, 0.0, 1.0)
    if mode == MODE_DUSK:
        if t < 0.55:
            u = t / 0.55
            r = 26.0 + (122.0 - 26.0) * u
            g = 18.0 + (44.0 - 18.0) * u
            b = 54.0 + (78.0 - 54.0) * u
        else:
            u = (t - 0.55) / 0.45
            r = 122.0 + (236.0 - 122.0) * u
            g = 44.0 + (136.0 - 44.0) * u
            b = 78.0 + (70.0 - 78.0) * u
        return rgb(floor(r), floor(g), floor(b))
    if t < 0.55:
        u = t / 0.55
        r = 11.0 + (23.0 - 11.0) * u
        g = 14.0 + (27.0 - 14.0) * u
        b = 34.0 + (62.0 - 34.0) * u
    else:
        u = (t - 0.55) / 0.45
        r = 23.0 + (56.0 - 23.0) * u
        g = 27.0 + (42.0 - 27.0) * u
        b = 62.0 + (82.0 - 62.0) * u
    return rgb(floor(r), floor(g), floor(b))


def draw_sky(w: float, h: float, sc: float, hor_y: float) -> None:
    if mode == MODE_DUSK:
        gfx.clear(0x1A1236)
    else:
        gfx.clear(0x0B0E22)

    band_h = (hor_y + 4.0) / SKY_BANDS
    for i in range(SKY_BANDS):
        t = (i + 0.5) / SKY_BANDS
        col = sky_rgb(t)
        gfx.rect(0.0, i * band_h, w, band_h + 1.5, col)

    # Crescent Moon
    mx_m = w * 0.83
    my_m = h * 0.16
    mr = 11.0 * sc
    if mode == MODE_DUSK:
        gfx.circle(mx_m, my_m, mr * 1.55, 0x3D2658)
        gfx.circle(mx_m, my_m, mr, 0xF3D4A6)
    else:
        gfx.circle(mx_m, my_m, mr * 1.65, 0x1D224A)
        gfx.circle(mx_m, my_m, mr, 0xF7E8B6)
    cut_col = sky_rgb(my_m / max(1.0, hor_y))
    gfx.circle(mx_m + 4.1 * sc, my_m - 2.6 * sc, mr * 0.92, cut_col)

    # Twinkling stars
    for i in range(MAX_STARS):
        sx = st_x[i] * w
        sy = st_y[i] * h
        dx = sx - mx_m
        dy = sy - my_m
        if dx * dx + dy * dy < (mr * 1.9) * (mr * 1.9):
            continue

        tw = 0.5 + 0.5 * sin(anim_t * st_sp[i] + st_ph[i])
        if mode == MODE_DUSK:
            fade = clamp((0.46 - st_y[i]) * 2.4, 0.05, 0.68)
            tw *= fade

        # Blend star brightness against dark night sky
        br = 0.24 + 0.76 * tw
        if st_tint[i] == 0:
            sr = 255.0 * br
            sg = 246.0 * br
            sb = 214.0 * br
        elif st_tint[i] == 1:
            sr = 212.0 * br
            sg = 228.0 * br
            sb = 255.0 * br
        else:
            sr = 255.0 * br
            sg = 220.0 * br
            sb = 186.0 * br

        scol = rgb(floor(sr), floor(sg), floor(sb))
        sz = st_sz[i]
        if sz == 3 and tw > 0.72:
            arm = 2.4 * sc
            gfx.line(sx - arm, sy, sx + arm, sy, max(1.0, 0.9 * sc), scol)
            gfx.line(sx, sy - arm, sx, sy + arm, max(1.0, 0.9 * sc), scol)
        else:
            ps = max(1.1, (0.9 + sz * 0.45) * sc)
            gfx.rect(sx - ps * 0.5, sy - ps * 0.5, ps, ps, scol)

    # Shooting star
    if met_on == 1:
        p = met_age / met_dur
        alpha = sin(p * 180.0)
        if alpha > 0.02:
            tx = met_x - met_vx * 0.095
            ty = met_y - met_vy * 0.095
            mx_mid = met_x - met_vx * 0.042
            my_mid = met_y - met_vy * 0.042
            c_tail = rgb(floor(170 * alpha), floor(185 * alpha), floor(230 * alpha))
            c_head = rgb(floor(255 * alpha), floor(245 * alpha), floor(205 * alpha))
            gfx.line(tx, ty, mx_mid, my_mid, max(1.0, 1.1 * sc), c_tail)
            gfx.line(mx_mid, my_mid, met_x, met_y, max(1.2, 1.8 * sc), c_head)
            gfx.circle(met_x, met_y, max(1.3, 1.8 * sc), c_head)


def draw_pine(px: float, base_y: float, pw: float, ph: float, col: int, trunk_col: int, sway: float) -> None:
    gfx.rect(px - pw * 0.11, base_y - ph * 0.22, pw * 0.22, ph * 0.24, trunk_col)
    gfx.tri(
        px - pw * 0.52,
        base_y - ph * 0.18,
        px + pw * 0.52,
        base_y - ph * 0.18,
        px + sway * 0.5,
        base_y - ph * 0.64,
        col,
    )
    gfx.tri(
        px - pw * 0.40,
        base_y - ph * 0.44,
        px + pw * 0.40,
        base_y - ph * 0.44,
        px + sway * 0.8,
        base_y - ph * 0.85,
        col,
    )
    gfx.tri(
        px - pw * 0.27,
        base_y - ph * 0.66,
        px + pw * 0.27,
        base_y - ph * 0.66,
        px + sway,
        base_y - ph * 1.04,
        col,
    )


def draw_autumn_tree(tx: float, base_y: float, sc: float, col_dark: int, col_mid: int, col_hi: int, sway: float) -> None:
    tw = 5.0 * sc
    th = 28.0 * sc
    gfx.rect(tx - tw * 0.5, base_y - th, tw, th + 2.0 * sc, 0x26171A)
    gfx.line(tx, base_y - th * 0.65, tx - 7.0 * sc, base_y - th * 1.05, max(1.5, 2.2 * sc), 0x26171A)
    gfx.line(tx, base_y - th * 0.70, tx + 6.5 * sc, base_y - th * 1.08, max(1.5, 2.0 * sc), 0x26171A)

    cx_t = tx + sway
    cy_t = base_y - th * 1.15
    gfx.circle(cx_t - 9.0 * sc, cy_t + 3.0 * sc, 11.0 * sc, col_dark)
    gfx.circle(cx_t + 9.0 * sc, cy_t + 2.0 * sc, 10.5 * sc, col_dark)
    gfx.circle(cx_t, cy_t - 5.0 * sc, 12.5 * sc, col_mid)
    gfx.circle(cx_t - 4.0 * sc, cy_t - 2.0 * sc, 9.5 * sc, col_mid)
    gfx.circle(cx_t + 4.5 * sc, cy_t - 4.0 * sc, 8.0 * sc, col_hi)


def draw_forest_and_clearing(w: float, h: float, sc: float, hor_y: float, glow_pulse: float) -> None:
    # Far hills
    hill_col = 0x322042 if mode == MODE_DUSK else 0x1D1B38
    far_pine_col = 0x291B3A if mode == MODE_DUSK else 0x171832

    gfx.tri(-10.0, hor_y + 4.0, w * 0.58, hor_y + 4.0, w * 0.20, hor_y - 22.0 * sc, hill_col)
    gfx.tri(w * 0.36, hor_y + 4.0, w + 10.0, hor_y + 4.0, w * 0.78, hor_y - 26.0 * sc, hill_col)
    gfx.rect(0.0, hor_y - 2.0 * sc, w, 6.0 * sc, hill_col)

    # Distant pines ridge (11 silhouettes, leaving a dipped valley near center)
    for i in range(11):
        fx = (i + 0.5) * (w / 11.0)
        dist_c = abs(i - 5.0)
        fh = (15.0 + ((i * 19) % 13) + dist_c * 2.2) * sc
        fw = (10.0 + ((i * 7) % 5)) * sc
        fy = hor_y + 2.0 * sc - (2.0 if dist_c < 2.0 else 7.0) * sc
        gfx.tri(fx - fw * 0.5, fy + 6.0 * sc, fx + fw * 0.5, fy + 6.0 * sc, fx, fy - fh, far_pine_col)

    # Clearing ground
    g_col = 0x1D1622 if mode == MODE_DUSK else 0x16131D
    g_deep = 0x141019 if mode == MODE_DUSK else 0x100E16
    gfx.rect(0.0, hor_y, w, h - hor_y, g_col)
    gfx.rect(0.0, h * 0.85, w, h * 0.15 + 2.0, g_deep)

    # Mid-layer trees framing the clearing (left and right)
    sway_l = wind * 2.4 * sc + sin(anim_t * 105.0) * (0.7 + abs(wind) * 1.4) * sc
    sway_r = wind * 2.4 * sc + sin(anim_t * 112.0 + 90.0) * (0.7 + abs(wind) * 1.4) * sc

    pine_dark = 0x1E1D33 if mode == MODE_DUSK else 0x132030
    pine_mid = 0x25233B if mode == MODE_DUSK else 0x18293A
    tr_col = 0x1C141A

    # Left trees
    draw_pine(w * 0.06, hor_y + 18.0 * sc, 34.0 * sc, 58.0 * sc, pine_dark, tr_col, sway_l * 0.8)
    draw_autumn_tree(w * 0.16, hor_y + 15.0 * sc, sc * 0.96, 0x6E272F, 0x943B2E, 0xBE752C, sway_l)
    draw_pine(w * 0.26, hor_y + 8.0 * sc, 26.0 * sc, 46.0 * sc, pine_mid, tr_col, sway_l * 0.6)

    # Right trees
    draw_pine(w * 0.94, hor_y + 18.0 * sc, 36.0 * sc, 62.0 * sc, pine_dark, tr_col, sway_r * 0.8)
    draw_autumn_tree(w * 0.84, hor_y + 14.0 * sc, sc * 0.98, 0x803528, 0xAA5D28, 0xCF9134, sway_r)
    draw_pine(w * 0.72, hor_y + 7.0 * sc, 25.0 * sc, 44.0 * sc, pine_mid, tr_col, sway_r * 0.6)

    # Small cozy A-frame tent & lantern in mid-right background
    tx = w * 0.77
    ty = hor_y + 20.0 * sc
    tw = 30.0 * sc
    th = 21.0 * sc
    gfx.tri(tx - tw * 0.5, ty, tx + tw * 0.5, ty, tx, ty - th, 0x574836)
    gfx.tri(tx - tw * 0.12, ty, tx + tw * 0.36, ty, tx + tw * 0.02, ty - th * 0.92, 0x413528)
    gfx.tri(tx - tw * 0.22, ty, tx + tw * 0.10, ty, tx - tw * 0.05, ty - th * 0.62, 0x1F1818)
    gfx.tri(tx - tw * 0.14, ty, tx + tw * 0.04, ty, tx - tw * 0.05, ty - th * 0.36, 0x9C5526)
    # Warm lantern post beside tent
    lant_x = tx - tw * 0.62
    lant_y = ty - 9.0 * sc
    gfx.line(lant_x, ty, lant_x, lant_y - 3.0 * sc, max(1.2, 1.6 * sc), 0x38241C)
    gfx.line(lant_x, lant_y - 3.0 * sc, lant_x + 4.0 * sc, lant_y - 3.0 * sc, max(1.0, 1.2 * sc), 0x38241C)
    l_flick = 0.85 + 0.15 * sin(anim_t * 230.0)
    gfx.circle(lant_x + 4.0 * sc, lant_y, 5.5 * sc * l_flick, 0x4A2B18)
    gfx.circle(lant_x + 4.0 * sc, lant_y, 2.2 * sc, 0xFFCA5C)

    # Log bench on the left side of the campfire
    cx = w * 0.50
    cy = h * 0.77
    bx = cx - 64.0 * sc
    by = cy + 5.0 * sc
    bw = 32.0 * sc
    gfx.rect(bx + 4.0 * sc, by + 2.0 * sc, 4.0 * sc, 6.5 * sc, 0x2B1914)
    gfx.rect(bx + bw - 8.0 * sc, by + 2.0 * sc, 4.0 * sc, 6.5 * sc, 0x2B1914)
    gfx.line(bx, by, bx + bw, by, 6.5 * sc, 0x4B2E20)
    lit_r = floor(122 + 32 * glow_pulse + 40 * fire_boost)
    lit_g = floor(70 + 18 * glow_pulse + 20 * fire_boost)
    lit_b = floor(38 + 8 * glow_pulse)
    gfx.line(bx + 2.0 * sc, by - 2.0 * sc, bx + bw - 1.0 * sc, by - 2.0 * sc, max(1.2, 1.8 * sc), rgb(lit_r, lit_g, lit_b))
    gfx.circle(bx + bw, by, 3.2 * sc, 0x7A4E33)

    # Small grass tufts & settled autumn leaf specks
    gfx.tri(bx - 6.0 * sc, by + 8.0 * sc, bx - 1.0 * sc, by + 8.0 * sc, bx - 4.0 * sc, by + 1.0 * sc, 0x1D2824)
    gfx.tri(tx + 14.0 * sc, ty + 6.0 * sc, tx + 20.0 * sc, ty + 6.0 * sc, tx + 17.0 * sc, ty - 1.0 * sc, 0x1D2824)
    gfx.rect(w * 0.25, h * 0.84, 2.2 * sc, 1.4 * sc, 0x9C4228)
    gfx.rect(w * 0.67, h * 0.86, 2.4 * sc, 1.4 * sc, 0xB8782B)
    gfx.rect(w * 0.34, h * 0.91, 2.0 * sc, 1.3 * sc, 0x7E2A32)

    # Foreground edge bushes (firefly habitat)
    bush_dark = 0x101622
    bush_hi = 0x172130
    gfx.circle(w * 0.05, h * 0.84, 17.0 * sc, bush_dark)
    gfx.circle(w * 0.12, h * 0.87, 14.0 * sc, bush_hi)
    gfx.circle(w * 0.19, h * 0.90, 11.0 * sc, bush_dark)

    gfx.circle(w * 0.95, h * 0.84, 17.0 * sc, bush_dark)
    gfx.circle(w * 0.88, h * 0.87, 14.0 * sc, bush_hi)
    gfx.circle(w * 0.81, h * 0.90, 11.0 * sc, bush_dark)


def draw_campfire(w: float, h: float, sc: float, glow_pulse: float) -> None:
    cx = w * 0.50
    cy = h * 0.77

    # 1. Living warm light halo (4 concentric pools expanding with pulse & boost)
    b_mul = 1.0 + fire_boost * 0.36
    p_off = glow_pulse * 3.2
    r0 = (60.0 + p_off) * sc * b_mul
    r1 = (44.0 + p_off * 0.8) * sc * b_mul
    r2 = (29.0 + p_off * 0.6) * sc * b_mul
    r3 = (16.5 + p_off * 0.4) * sc * b_mul

    c0 = rgb(floor(40 + 18 * fire_boost + 6 * glow_pulse), floor(22 + 8 * fire_boost), 24)
    c1 = rgb(floor(66 + 26 * fire_boost + 8 * glow_pulse), floor(32 + 12 * fire_boost), 21)
    c2 = rgb(floor(108 + 36 * fire_boost + 10 * glow_pulse), floor(48 + 18 * fire_boost), 18)
    c3 = rgb(floor(158 + 44 * fire_boost + 14 * glow_pulse), floor(78 + 26 * fire_boost), 22)

    # Dual offset outer circles create an oval ground glow
    gfx.circle(cx - 12.0 * sc, cy + 2.0 * sc, r0, c0)
    gfx.circle(cx + 12.0 * sc, cy + 2.0 * sc, r0, c0)
    gfx.circle(cx - 6.0 * sc, cy + 1.0 * sc, r1, c1)
    gfx.circle(cx + 6.0 * sc, cy + 1.0 * sc, r1, c1)
    gfx.circle(cx, cy, r2, c2)
    gfx.circle(cx, cy - 3.0 * sc, r3, c3)

    # 2. Back half of stone ring
    rx_ring = 22.0 * sc
    ry_ring = 8.0 * sc
    for i in range(9):
        a = stone_ang[i]
        if a >= 180.0:
            sx = cx + cos(a) * rx_ring
            sy = cy + 4.5 * sc + sin(a) * ry_ring
            sr = stone_rad[i] * sc
            gfx.circle(sx, sy, sr, 0x4E4956)
            gfx.circle(sx, sy - 0.8 * sc, sr * 0.65, 0x725E58)

    # 3. Crossed dark-brown logs + glowing embers
    gfx.line(cx - 16.0 * sc, cy + 5.5 * sc, cx + 14.0 * sc, cy - 2.5 * sc, 5.2 * sc, 0x3A2116)
    gfx.line(cx - 14.0 * sc, cy - 2.5 * sc, cx + 16.0 * sc, cy + 5.5 * sc, 5.2 * sc, 0x45281B)
    gfx.line(cx - 13.0 * sc, cy + 4.0 * sc, cx + 11.0 * sc, cy - 2.0 * sc, 2.0 * sc, 0x693B22)
    gfx.line(cx - 11.0 * sc, cy - 2.0 * sc, cx + 13.0 * sc, cy + 4.0 * sc, 2.0 * sc, 0x734024)

    emb_glow = 0.75 + 0.25 * sin(anim_t * 280.0)
    c_emb1 = rgb(floor(245 * emb_glow), floor(88 * emb_glow), 18)
    c_emb2 = rgb(floor(255 * emb_glow), floor(152 * emb_glow), 34)
    gfx.circle(cx - 5.0 * sc, cy + 2.0 * sc, 2.6 * sc, c_emb1)
    gfx.circle(cx + 4.5 * sc, cy + 2.2 * sc, 2.4 * sc, c_emb1)
    gfx.circle(cx, cy + 1.5 * sc, 3.0 * sc, c_emb2)

    # 4. Dynamic 3-layer flame on fill_tri
    f_h = sc * (1.0 + fire_boost * 0.58)
    lean = wind * (9.5 + fire_boost * 4.0) * sc

    w1 = sin(anim_t * 225.0)
    w2 = sin(anim_t * 335.0 + 70.0)
    w3 = sin(anim_t * 275.0 + 160.0)
    w4 = sin(anim_t * 410.0 + 40.0)

    # Outer flame layer (deep red-orange)
    gfx.tri(
        cx - 12.5 * sc,
        cy + 1.0 * sc,
        cx + 1.0 * sc,
        cy + 1.0 * sc,
        cx - 6.5 * sc + lean * 0.75 + w2 * 2.5 * sc,
        cy - (20.0 + w1 * 3.0) * f_h,
        0xD83814,
    )
    gfx.tri(
        cx - 1.5 * sc,
        cy + 1.0 * sc,
        cx + 12.5 * sc,
        cy + 1.0 * sc,
        cx + 6.5 * sc + lean * 0.75 + w3 * 2.5 * sc,
        cy - (19.0 + w2 * 3.0) * f_h,
        0xD83814,
    )
    gfx.tri(
        cx - 10.0 * sc,
        cy + 1.5 * sc,
        cx + 10.0 * sc,
        cy + 1.5 * sc,
        cx + lean + w1 * 3.2 * sc,
        cy - (29.5 + w3 * 3.8) * f_h,
        0xEA4F18,
    )

    # Middle flame layer (bright orange)
    gfx.tri(
        cx - 7.8 * sc,
        cy + 1.2 * sc,
        cx + 7.8 * sc,
        cy + 1.2 * sc,
        cx + lean * 0.82 + w4 * 2.6 * sc,
        cy - (23.5 + w2 * 3.0) * f_h,
        0xFF801A,
    )
    gfx.tri(
        cx - 5.5 * sc,
        cy + 1.0 * sc,
        cx + 2.0 * sc,
        cy + 1.0 * sc,
        cx - 2.5 * sc + lean * 0.65 + w1 * 2.0 * sc,
        cy - (17.5 + w4 * 2.2) * f_h,
        0xFF9C26,
    )

    # Inner core (golden yellow + almost-white heart)
    gfx.tri(
        cx - 5.0 * sc,
        cy + 1.0 * sc,
        cx + 5.0 * sc,
        cy + 1.0 * sc,
        cx + lean * 0.55 + w2 * 1.6 * sc,
        cy - (15.5 + w1 * 2.0) * f_h,
        0xFFD84A,
    )
    gfx.tri(
        cx - 2.8 * sc,
        cy + 0.8 * sc,
        cx + 2.8 * sc,
        cy + 0.8 * sc,
        cx + lean * 0.35 + w4 * 1.0 * sc,
        cy - (9.8 + w3 * 1.3) * f_h,
        0xFFF4BF,
    )

    # 5. Front half of stone ring
    for i in range(9):
        a = stone_ang[i]
        if a < 180.0:
            sx = cx + cos(a) * rx_ring
            sy = cy + 4.5 * sc + sin(a) * ry_ring
            sr = stone_rad[i] * sc
            gfx.circle(sx, sy, sr, 0x454250)
            gfx.circle(sx, sy - 0.9 * sc, sr * 0.68, 0x6B5852)


def draw_particles(w: float, h: float, sc: float) -> None:
    cx = w * 0.50
    cy = h * 0.77

    # Sparks rising from campfire
    for i in range(MAX_SPARKS):
        if sp_act[i] == 1:
            t = sp_age[i] / sp_life[i]
            px = cx + sp_x[i] * sc
            py = cy + sp_y[i] * sc
            if t < 0.45:
                u = t / 0.45
                r = 255.0
                g = 242.0 + (138.0 - 242.0) * u
                b = 128.0 + (30.0 - 128.0) * u
            else:
                u = (t - 0.45) / 0.55
                r = 255.0 + (145.0 - 255.0) * u
                g = 138.0 + (32.0 - 138.0) * u
                b = 30.0 + (16.0 - 30.0) * u
            rad = max(0.7, (2.1 - 1.45 * t) * sc)
            gfx.circle(px, py, rad, rgb(floor(r), floor(g), floor(b)))

    # Falling autumn leaves (rotating tri)
    active_leaves = MAX_LEAVES if mode == MODE_WIND else 13
    for i in range(active_leaves):
        lx = lf_x[i] * w
        ly = lf_y[i] * h
        ang = anim_t * 105.0 + lf_ph[i]
        ls = 3.2 * lf_sz[i] * sc
        ca = cos(ang)
        sa = sin(ang)
        if lf_col[i] == 0:
            lcol = 0xE26D28
        elif lf_col[i] == 1:
            lcol = 0xE6AD3B
        else:
            lcol = 0xA2323A
        x0 = lx + ca * ls
        y0 = ly + sa * ls
        x1 = lx - ca * ls * 0.65 - sa * ls * 0.6
        y1 = ly - sa * ls * 0.65 + ca * ls * 0.6
        x2 = lx - ca * ls * 0.65 + sa * ls * 0.6
        y2 = ly - sa * ls * 0.65 - ca * ls * 0.6
        gfx.tri(x0, y0, x1, y1, x2, y2, lcol)

    # Fireflies near left/right bushes
    for i in range(MAX_FIREFLIES):
        fx = (ff_bx[i] + 0.025 * sin(anim_t * 42.0 + ff_ph[i])) * w
        fy = (ff_by[i] + 0.020 * cos(anim_t * 31.0 + ff_ph[i] * 1.4)) * h
        raw_g = 0.5 + 0.5 * sin(anim_t * ff_gs[i] + ff_ph[i])
        g = raw_g * raw_g
        if g > 0.28:
            gfx.circle(fx, fy, (2.2 + g * 2.2) * sc, rgb(floor(48 * g), floor(66 * g), floor(26 * g)))
        cr = floor(42 + 165 * g)
        cg = floor(52 + 195 * g)
        cb = floor(30 + 70 * g)
        gfx.circle(fx, fy, (0.9 + 0.9 * g) * sc, rgb(cr, cg, cb))


def draw_hud(w: float, h: float) -> None:
    if show_hud == 0:
        return

    bw = hud_btn_w(w)
    gap = 4.0
    by = h - 19.0
    bh = 14.0
    compact = 1 if w < 250.0 else 0

    for idx in range(3):
        bx = 6.0 + idx * (bw + gap)
        m_val = idx + 1
        active = 1 if mode == m_val else 0
        bg = 0x4A3122 if active == 1 else 0x1A1826
        bd = 0xE6A856 if active == 1 else 0x3A364C
        tc = 0xFFE3A8 if active == 1 else 0xB8B2C6
        gfx.rect(bx, by, bw, bh, bg)
        gfx.box(bx, by, bw, bh, 1.0, bd)
        if compact == 1:
            lbl = f"[{m_val}]"
        else:
            if m_val == 1:
                lbl = "1 Night"
            elif m_val == 2:
                lbl = "2 Wind"
            else:
                lbl = "3 Dusk"
        gfx.text(bx + 4.0, by + 3.0, 9.0, tc, lbl, 0)

    hx = 6.0 + 3.0 * (bw + gap)
    gfx.rect(hx, by, 22.0, bh, 0x1A1826)
    gfx.box(hx, by, 22.0, bh, 1.0, 0x3A364C)
    gfx.text(hx + 5.0, by + 3.0, 9.0, 0xB8B2C6, "[H]", 0)

    if w >= 312.0:
        info = f"Space:Stoke FPS:{sys.fps:.0f}"
        gfx.text(w - 116.0, by + 3.0, 9.0, 0x9D96AD, info, 0)
    elif w >= 168.0:
        info = f"FPS:{sys.fps:.0f}"
        gfx.text(w - 46.0, by + 3.0, 9.0, 0x9D96AD, info, 0)


def draw() -> None:
    w = max(120.0, sys.w)
    h = max(90.0, sys.h)
    sc = min(w / 320.0, h / 224.0)
    if sc < 0.45:
        sc = 0.45
    hor_y = h * 0.60

    glow_pulse = 0.5 + 0.32 * sin(anim_t * 240.0) + 0.18 * sin(anim_t * 390.0 + 45.0)

    draw_sky(w, h, sc, hor_y)
    draw_forest_and_clearing(w, h, sc, hor_y, glow_pulse)
    draw_campfire(w, h, sc, glow_pulse)
    draw_particles(w, h, sc)
    draw_hud(w, h)

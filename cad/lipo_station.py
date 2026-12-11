"""
LiPo ID — smart LiPo charging station with QR battery identification.
Parametric CadQuery model of the MVP enclosure and all main internal parts.

Coordinate system (mm):  X = width (left -> right), Y = depth (front 0 -> rear D),
Z = up (desk at Z = -2, feet included).

Run:  python lipo_station.py        -> writes out/parts/*.stl, out/manifest.json,
                                      out/step/*.step, out/print/*.stl
"""
import json
import math
import os

import cadquery as cq

V = cq.Vector
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

# ----------------------------------------------------------------- parameters
W, D = 320.0, 220.0          # footprint
HB = 50.0                     # base shell height (split line)
HT = 105.0                    # top of lid
FL = 66.0                     # top of the vertical front lip of the lid
SY = 75.0                     # where the sloped control panel meets the flat top
T = 2.5                       # wall thickness
R = 14.0                      # footprint corner radius
FLOOR = 3.0
BAYS = [-108.0, -36.0, 36.0, 108.0]   # X centres of the 4 charging bays
BAY_Z = 22.0                  # Z of XT60 / balance sockets
PLATE_Z = 40.0                # internal mounting plate bottom
SCREWS = [(-150.5, 9.5), (150.5, 9.5), (-150.5, D - 9.5), (150.5, D - 9.5), (0.0, D - T - 5.0)]
FONT_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FONT_M = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"

A = math.atan2(HT - FL, SY)   # slope angle of the control panel
cA, sA = math.cos(A), math.sin(A)
N = (0.0, -sA, cA)            # outward normal of the sloped panel
SLOPE_LEN = math.hypot(SY, HT - FL)


# ----------------------------------------------------------------- helpers
def box(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(d, h, p, dirv=(0, 0, 1)):
    return cq.Solid.makeCylinder(d / 2.0, h, V(*p), V(*dirv))


def fuse(*shapes):
    shapes = [s for s in shapes if s is not None]
    r = shapes[0]
    if len(shapes) > 1:
        r = r.fuse(*shapes[1:])
    return r.clean()


def comp(*shapes):
    return cq.Compound.makeCompound([s for s in shapes if s is not None])


def fp(hw, hd, r, z0, z1):
    """Rounded-rectangle footprint prism centred on X=0, Y=D/2."""
    return (cq.Workplane("XY").box(2 * hw, 2 * hd, z1 - z0, centered=(True, True, False))
            .edges("|Z").fillet(r).translate((0, D / 2, z0)).val())


def rrect(w, h, r, depth, z0=0.0):
    """Rounded rectangle prism in local XY, from z0 to z0+depth (depth may be negative)."""
    wp = cq.Workplane("XY").workplane(offset=z0)
    if r > 0:
        s = wp.sketch().rect(w, h).vertices().fillet(r).finalize().extrude(depth)
    else:
        s = wp.rect(w, h).extrude(depth)
    return s.val()


def slope_plane(x, s, off=0.0):
    o = V(x, s * cA + off * N[1], FL + s * sA + off * N[2])
    return cq.Plane(origin=o.toTuple(), xDir=(1, 0, 0), normal=N)


def place(shape, plane):
    """Move a shape built in local coords (Z = plane normal) onto a plane."""
    return shape.transformShape(plane.rG)


def local_to_global(plane, p):
    return plane.toWorldCoords(p)


def text_solid(txt, size, depth, font=FONT_B):
    return (cq.Workplane("XY").text(txt, size, depth, fontPath=font, halign="center",
                                    valign="center", combine=False).val())


def safe_fillet(shape, edges, radii):
    for r in radii:
        try:
            s = shape.fillet(r, edges)
            if s.isValid():
                return s
        except Exception:
            pass
    return shape


# ----------------------------------------------------------------- enclosure
def make_base():
    outer = (cq.Workplane("XY").box(W, D, HB, centered=(True, True, False))
             .edges("|Z").fillet(R).edges("<Z").fillet(3.0).translate((0, D / 2, 0)).val())
    inner = fp(W / 2 - T, D / 2 - T, R - T, FLOOR, HB + 10)
    b = outer.cut(inner)
    # alignment lip (inner half of the wall) that keys into the lid rebate
    lip = fp(W / 2 - 1.4, D / 2 - 1.4, R - 1.4, HB, HB + 3).cut(fp(W / 2 - T, D / 2 - T, R - T, HB - 1, HB + 4))
    b = b.fuse(lip)
    # screw bosses (screws come from below into brass inserts in the lid)
    for (x, y) in SCREWS:
        b = b.fuse(cyl(10, HB - FLOOR, (x, y, FLOOR)))
    # mid-plate standoffs and power-board standoffs
    for (x, y) in MIDPLATE_POSTS:
        b = b.fuse(cyl(8, PLATE_Z - FLOOR, (x, y, FLOOR)))
    for (x, y) in PDB_POSTS:
        b = b.fuse(cyl(7, 2.0, (x, y, FLOOR)))
    b = b.clean()
    cuts = []
    for (x, y) in SCREWS:
        cuts += [cyl(6.5, 41, (x, y, -1)), cyl(3.4, HB + 2, (x, y, -1))]
    for (x, y) in MIDPLATE_POSTS:
        cuts.append(cyl(2.8, 12, (x, y, PLATE_Z - 10)))
    for (x, y) in PDB_POSTS:
        cuts.append(cyl(2.5, 6, (x, y, FLOOR - 0.5)))
    # front window for the port panel
    cuts.append(box(-144, 144, -1, T + 1, 8, 44))
    # left side: IEC inlet with switch
    cuts.append(box(-W / 2 - 1, -W / 2 + T + 1, 34.5, 81.5, 11.25, 38.75))
    # side vents
    for i in range(10):
        y = 102 + i * 9.0
        cuts.append(box(W / 2 - T - 1, W / 2 + 1, y - 1.5, y + 1.5, 14, 38))
        cuts.append(box(-W / 2 - 1, -W / 2 + T + 1, y - 1.5, y + 1.5, 14, 38))
    # rear: two 40 mm fan grilles, PSU exhaust slots, USB-C
    for fx in FANS_X:
        pts = []
        for i in range(-6, 7):
            for j in range(-6, 7):
                px = i * 4.2 + (2.1 if j % 2 else 0)
                pz = j * 3.64
                if math.hypot(px, pz) < 17.5 and fx + px < 144:
                    pts.append((fx + px, 24 + pz))
        for (px, pz) in pts:
            cuts.append(cyl(3.3, 6, (px, D - 4, pz), (0, 1, 0)))
        for dx in (-16, 16):
            for dz in (-16, 16):
                cuts.append(cyl(3.4, 6, (fx + dx, D - 4, 24 + dz), (0, 1, 0)))
    for i in range(8):
        x = -140 + i * 9.0
        cuts.append(box(x - 1.5, x + 1.5, D - 4, D + 1, 10, 40))
    cuts.append(box(-65.5, -54.5, D - 4, D + 1, 21.5, 28.5))
    # bottom: feet recesses + intake slots under the discharge heatsink
    for (x, y) in FEET:
        cuts.append(cyl(16, 1.0, (x, y, -0.01)))
    for i in range(7):
        x = 82 + i * 9.0
        cuts.append(box(x - 1.25, x + 1.25, 110, 190, -1, FLOOR + 1))
    return b.cut(fuse(*cuts)).clean()


def lid_outer_solid():
    prof = (cq.Workplane("YZ").polyline([(0, HB), (0, FL), (SY, HT), (D, HT), (D, HB)]).close()
            .extrude(W).translate((-W / 2, 0, 0)).val())
    return prof.intersect(fp(W / 2, D / 2, R, HB, HT + 10))


def make_lid():
    outer = lid_outer_solid()
    edges = [e for e in outer.Edges() if min(v.Z for v in e.Vertices()) > HB + 0.5]
    outer_f = safe_fillet(outer, edges, [4.0, 3.0, 2.0])
    inner_prof = (cq.Workplane("YZ").polyline([(0, HB - 10), (0, FL), (SY, HT), (D, HT), (D, HB - 10)])
                  .close().offset2D(-T, "intersection").extrude(W).translate((-W / 2, 0, 0)).val())
    inner = inner_prof.intersect(fp(W / 2 - T, D / 2 - T, R - T, HB - 5, HT + 10))
    lid = outer_f.cut(inner)
    lid = lid.cut(fp(W / 2 - 1.2, D / 2 - 1.2, R - 1.2, HB - 1, HB + 3))   # rebate for the base lip
    bosses = [cyl(10, HT - HB + 10, (x, y, HB)).intersect(outer) for (x, y) in SCREWS]
    lid = lid.fuse(*bosses).clean()
    cuts = [cyl(4.0, 6.5, (x, y, HB - 0.5)) for (x, y) in SCREWS]
    # display: bezel pocket + window
    pd = slope_plane(DISP_X, DISP_S)
    cuts.append(place(rrect(86, 60, 3, -1.0, 0.01), pd))
    cuts.append(place(rrect(77, 52, 1.5, -6, 1), pd))
    # QR scanner window
    ps = slope_plane(SCAN_X, SCAN_S)
    cuts.append(place(rrect(44, 32, 4, -1.0, 0.01), ps))
    cuts.append(place(rrect(36, 24, 3, -6, 1), ps))
    cuts.append(place(text_solid("SCAN QR", 4.6, -0.6, FONT_B).translate((0, 22.5, 0.01)), ps))
    # emergency stop
    cuts.append(place(cyl(22.5, 8, (0, 0, -6)), slope_plane(0, STOP_S)))
    # status light-pipe slots in the front lip
    for xc in BAYS:
        cuts.append(box(xc - 20, xc + 20, -1, T + 1, 56.25, 59.75))
    # top ventilation grille above the DC-DC modules
    for i in range(16):
        x = -140 + i * 8.0
        cuts.append(cq.Workplane("XY").workplane(offset=HT - 6).center(x, 147)
                    .slot2D(80, 3.5, 90).extrude(12).val())
    # logo
    cuts.append(text_solid("LiPo ID", 17, -0.8, FONT_B).translate((88, 156, HT + 0.01)))
    cuts.append(text_solid("SMART CHARGING STATION", 4.4, -0.6, FONT_M).translate((88, 140, HT + 0.01)))
    return lid.cut(fuse(*cuts)).clean()


def front_plane(y=0.0):
    return cq.Plane(origin=(0, y, 0), xDir=(1, 0, 0), normal=(0, -1, 0))


def xt60_outline(w=15.8, h=8.4, ch=2.5):
    hw, hh = w / 2, h / 2
    return [(-hw + ch, -hh), (hw, -hh), (hw, hh), (-hw + ch, hh), (-hw, hh - ch), (-hw, -hh + ch)]


def make_bay_panel():
    p = fuse(box(-145, 145, T, 5, 6, 46), box(-143.8, 143.8, 0, T, 8.2, 43.8))
    fpl = front_plane(0)
    cuts = []
    for i, xc in enumerate(BAYS):
        cuts.append(place(rrect(64, 33, 4, -0.8, 0.01).translate((xc, 26, 0)), fpl))
        cuts.append(place(cq.Workplane("XY").workplane(offset=1).polyline(xt60_outline()).close()
                          .extrude(-8).val().translate((xc - 14, BAY_Z, 0)), fpl))
        cuts.append(place(rrect(20.5, 6.4, 0.5, -8, 1).translate((xc + 14, BAY_Z, 0)), fpl))
        cuts.append(place(cyl(6.4, 8, (xc + 14, 35, -7)), fpl))
        cuts.append(place(text_solid(str(i + 1), 7, -0.6).translate((xc - 14, 35, -0.79)), fpl))
    return p.cut(fuse(*cuts)).clean()


# ----------------------------------------------------------------- layout constants
FANS_X = [83.0, 125.0]
FEET = [(-130, 22), (130, 22), (-130, D - 22), (130, D - 22)]
MIDPLATE_POSTS = [(-135, 88), (-10, 88), (64, 88), (140, 88), (-135, D - 7), (-45, D - 7), (40, D - 7), (152, 160)]
PDB_POSTS = [(-125, 34), (125, 34), (-125, 78), (125, 78)]
MODULES = [(-108, 120), (-16, 120), (-108, 172), (-16, 172)]
DISP_X, DISP_S = 88.0, 42.0
SCAN_X, SCAN_S = -88.0, 38.0
STOP_S = 40.0


# ----------------------------------------------------------------- internals
def make_connectors():
    fpl = front_plane(0)
    xt, brass, xh, jack, nut = [], [], [], [], []
    for xc in BAYS:
        body = (cq.Workplane("XY").workplane(offset=-0.3).polyline(xt60_outline(15.5, 8.1, 2.4)).close()
                .extrude(-16.7).val())
        for dx in (-3.6, 3.6):
            body = body.cut(cyl(4.7, 10, (dx, 0, -10.3)))
            brass.append(place(cyl(4.6, 9, (xc - 14 + dx, BAY_Z, -10.5)).cut(cyl(3.5, 12, (xc - 14 + dx, BAY_Z, -12))), fpl))
        xt.append(place(body.translate((xc - 14, BAY_Z, 0)), fpl))
        hb = box(-10, 10, -3, 3, -17, -0.4)
        for k in range(7):
            hb = hb.cut(box(-7.5 + k * 2.5 - 0.8, -7.5 + k * 2.5 + 0.8, -1.4, 1.4, -6, -0.3))
        hb = hb.cut(box(-6, 6, 2.2, 3.1, -6, -0.3))
        xh.append(place(hb.translate((xc + 14, BAY_Z, 0)), fpl))
        jack.append(place(cyl(6.0, 14, (xc + 14, 35, -14.2)).cut(cyl(3.5, 12, (xc + 14, 35, -12.1))), fpl))
        nut.append(place(cyl(8.6, 1.2, (xc + 14, 35, -0.8)).cut(cyl(6.2, 3, (xc + 14, 35, -1.5))), fpl))
    return comp(*xt), comp(*brass), comp(*xh), comp(*jack), comp(*nut)


def make_balance_board():
    pcb = box(-140, 140, 18, 19.6, 6.5, 45.5)
    blue, black = [], []
    for xc in BAYS:
        blue.append(box(xc - 14, xc + 14, 24.0, 25.6, 13, 31))
        black.append(box(xc - 12.7, xc + 12.7, 19.6, 24.0, 28.5, 31))      # header
        black.append(box(xc - 2.5, xc + 2.5, 25.6, 26.6, 19, 23))          # ADS1115
        for k in range(6):
            x = xc - 15 + k * 6
            black.append(box(x - 2.3, x + 2.3, 19.6, 23.1, 36.5, 43))     # PC817 optocouplers
            black.append(box(x - 1.6, x + 1.6, 19.6, 20.3, 7.5, 13.8))     # bleed resistors 2512
    return pcb, comp(*blue), comp(*black)


def make_power_board():
    z0 = FLOOR + 2.0
    pcb = box(-140, 140, 30, 82, z0, z0 + 1.6)
    zt = z0 + 1.6
    black, yellow, silver, purple, green, copper = [], [], [], [], [], []
    copper.append(box(-120, 120, 32, 35.5, zt, zt + 2.5))
    for xc in BAYS:
        black.append(box(xc - 10, xc + 10, 40, 48, zt, zt + 9))
        yellow.append(box(xc - 9.5, xc + 9.5, 41.5, 46.5, zt + 9, zt + 17.5))
        black.append(box(xc + 12, xc + 22, 58, 62.5, zt + 3, zt + 18))
        tab = box(xc + 12, xc + 22, 62.5, 63.8, zt + 3, zt + 24).cut(cyl(3.6, 4, (xc + 17, 62, zt + 20), (0, 1, 0)))
        silver.append(tab)
        for dx in (-2.54, 0, 2.54):
            silver.append(box(xc + 17 + dx - 0.4, xc + 17 + dx + 0.4, 59.8, 60.6, zt, zt + 3))
        purple.append(box(xc - 24, xc + 2, 54, 74, zt + 2, zt + 3.6))
        black.append(box(xc - 13, xc - 8, 61, 66, zt + 3.6, zt + 4.6))
        black.append(box(xc - 24, xc - 21.5, 55, 73, zt, zt + 2))
        green.append(box(xc + 24, xc + 32, 64, 78, zt, zt + 10))
    return pcb, comp(*black), comp(*yellow), comp(*silver), comp(*purple), comp(*green), comp(*copper)


def make_psu():
    body = box(-144, 59, 93, 208, FLOOR, FLOOR + 30)
    holes = []
    for i in range(16):
        for j in range(16):
            x = -134 + i * 6.0 + (3 if j % 2 else 0)
            y = 103 + j * 6.0
            holes.append(cyl(3.6, 3, (x, y, FLOOR + 28)))
    body = body.cut(comp(*holes))
    term = box(59, 71, 93, 208, FLOOR, FLOOR + 19)
    screws = [cyl(5.5, 1.5, (65, 100 + k * 12.5, FLOOR + 19)) for k in range(9)]
    label = box(-26, 49, 110, 190, FLOOR + 30, FLOOR + 30.2)
    return body, term, comp(*screws), label


def make_heatsink():
    hs = [box(75, 147, 100, 200, 17, 21)]
    for k in range(12):
        x = 76.5 + k * 6.0
        hs.append(box(x, x + 1.6, 100, 200, FLOOR, 17))
    gold, tabs = [], []
    for xc in (93.0, 129.0):
        for yc in (125.0, 175.0):
            fl = box(xc - 14, xc + 14, yc - 25, yc + 25, 21, 23.5)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    fl = fl.cut(cyl(3.4, 4, (xc + sx * 10, yc + sy * 21, 20)))
            body = box(xc - 11, xc + 11, yc - 18, yc + 18, 23.5, 36)
            for g in (-6, 0, 6):
                body = body.cut(box(xc + g - 1, xc + g + 1, yc - 19, yc + 19, 33, 37))
            gold.append(fuse(fl, body))
            for sy in (-1, 1):
                y0 = yc + 18 if sy > 0 else yc - 24
                tabs.append(box(xc - 2.5, xc + 2.5, y0, y0 + 6, 30, 31))
    return fuse(*hs), comp(*gold), comp(*tabs)


def make_fan(xc):
    f = box(-20, 20, -20, 20, -5, 5)
    f = safe_fillet(f, [e for e in f.Edges() if abs(e.Center().x) > 19 and abs(e.Center().y) > 19], [2.0])
    f = f.cut(cyl(37.5, 12, (0, 0, -6)))
    for sx in (-16, 16):
        for sy in (-16, 16):
            f = f.cut(cyl(3.4, 12, (sx, sy, -6)))
    hub = cyl(19, 9, (0, 0, -4.5))
    blades = []
    for k in range(7):
        b = box(-0.7, 0.7, 9, 18.3, -3.5, 3.5).rotate(V(0, 0, 0), V(0, 1, 0), 28)
        blades.append(b.rotate(V(0, 0, 0), V(0, 0, 1), k * 360 / 7))
    rotor = fuse(hub, *blades)
    pl = cq.Plane(origin=(xc, D - T - 6.0, 24), xDir=(1, 0, 0), normal=(0, 1, 0))
    return place(f, pl), place(rotor, pl)


def make_midplate():
    p = (cq.Workplane("XY").box(304, 130, 3, centered=False).edges("|Z").fillet(8)
         .translate((-150, 84, PLATE_Z)).val())
    rails = []
    for (xm, ym) in MODULES:
        for sx in (-1, 1):
            x0 = xm + 40.6 if sx > 0 else xm - 43.1
            rails.append(box(x0, x0 + 2.5, ym - 18, ym + 18, PLATE_Z + 3, PLATE_Z + 14))
    p = p.fuse(*rails).clean()
    cuts = []
    for (x, y) in SCREWS:
        if y > 100:
            cuts.append(cyl(11.5, 10, (x, y, PLATE_Z - 2)))
    for (x, y) in MIDPLATE_POSTS:
        cuts.append(cyl(3.2, 10, (x, y, PLATE_Z - 2)))
    cuts.append(box(62, 147, 200, 216, PLATE_Z - 1, PLATE_Z + 5))      # fan clearance
    for i in range(7):
        x = 82 + i * 9.0
        cuts.append(cq.Workplane("XY").workplane(offset=PLATE_Z - 1).center(x, 150)
                    .slot2D(70, 4, 90).extrude(5).val())
    for (xm, ym) in MODULES:
        cuts.append(cq.Workplane("XY").workplane(offset=PLATE_Z - 1).center(xm, ym)
                    .slot2D(50, 12, 0).extrude(5).val())
    cuts.append(cq.Workplane("XY").workplane(offset=PLATE_Z - 1).center(25, 96)
                .slot2D(36, 10, 0).extrude(5).val())
    return p.cut(fuse(*cuts)).clean()


def make_modules():
    bodies, bezels, lcds, knobs, btns = [], [], [], [], []
    z0 = PLATE_Z + 3
    for (xm, ym) in MODULES:
        bodies.append(box(xm - 40.5, xm + 40.5, ym - 20, ym + 20, z0, z0 + 44))
        bz = (cq.Workplane("XY").box(86, 45, 6, centered=(True, True, False)).edges("|Z").fillet(2)
              .translate((xm, ym, z0 + 44)).val())
        bezels.append(bz)
        lcds.append(box(xm - 32, xm + 10, ym - 9, ym + 13, z0 + 50, z0 + 50.25))
        knobs.append(cyl(12, 7, (xm + 27, ym + 4, z0 + 50)))
        for k in range(3):
            btns.append(cyl(4.5, 1.2, (xm - 26 + k * 13, ym - 15, z0 + 50)))
    return comp(*bodies), comp(*bezels), comp(*lcds), comp(*knobs), comp(*btns)


def make_controller():
    z0 = PLATE_Z + 3
    zp = z0 + 8
    stand = [cyl(5, 8, (x, y, z0)) for x in (44, 141) for y in (109, 196)]
    pcb = box(40, 145, 105, 200, zp, zp + 1.6).cut(comp(*[cyl(3.2, 4, (x, y, zp - 1)) for x in (44, 141) for y in (109, 196)]))
    zt = zp + 1.6
    black = [box(60, 127, 160, 162.5, zt, zt + 8.5), box(60, 127, 183.5, 186, zt, zt + 8.5),
             box(58, 128, 160, 186, zt + 8.5, zt + 10.1),                       # ESP32-S3 DevKitC
             cyl(12, 9.5, (52, 135, zt)),                                     # buzzer
             box(96, 104, 120, 128, zt, zt + 1.2), box(108, 114, 120, 126, zt, zt + 1.2)]
    silver = [box(60, 78, 164, 182, zt + 10.1, zt + 13.3),                   # module shield
              box(124, 129.5, 163, 172, zt + 10.1, zt + 13.3), box(124, 129.5, 174, 183, zt + 10.1, zt + 13.3),
              box(118, 133, 110, 125, zt, zt + 1.8)]                         # microSD
    green = [box(44, 78, 106, 113.5, zt, zt + 10)]
    white = [box(132 - 0, 141, 125 + k * 12, 133 + k * 12, zt, zt + 6) for k in range(5)]
    antenna = [box(58, 60, 164, 182, zt + 10.1, zt + 10.9)]
    return comp(*stand), pcb, comp(*black), comp(*silver), comp(*green), comp(*white), comp(*antenna)


def make_display():
    pl = slope_plane(DISP_X, DISP_S, -T)
    glass = rrect(85, 55, 1, -2.6)
    pcb = rrect(98, 57, 1, -1.6, -2.6)
    hdr = box(40, 45, -22, 22, -13, -4.2)
    return place(glass, pl), place(pcb, pl), place(hdr, pl)


def make_scanner():
    pl = slope_plane(SCAN_X, SCAN_S, -T)
    body = box(-24, 24, -18, 18, -27, -1)
    face = box(-23, 23, -17, 17, -1, 0)
    win = box(-14, 14, -8, 8, -0.4, 0.05)
    pcb = box(-26, 26, -20, 20, -28.6, -27)
    leds = comp(cyl(3, 0.3, (-17, 0, -0.2)), cyl(3, 0.3, (17, 0, -0.2)))
    red = cyl(2.2, 0.3, (0, -12, -0.2))
    cover = place(rrect(43.6, 31.6, 3.8, -1.0, 0.0), slope_plane(SCAN_X, SCAN_S))
    return (place(fuse(body, face), pl), place(win, pl), place(pcb, pl), place(leds, pl), place(red, pl), cover)


def make_estop():
    pl = slope_plane(0, STOP_S)
    ring = cyl(40, 1.2, (0, 0, 0)).cut(cyl(23, 3, (0, 0, -1)))
    collar = cyl(24, 3.6, (0, 0, 1.2))
    mush = cq.Workplane("XY").circle(16).extrude(7.5).faces(">Z").edges().fillet(3.5).val().translate((0, 0, 4.8))
    nut = cyl(28, 3, (0, 0, -T - 3)).cut(cyl(22.4, 5, (0, 0, -T - 4)))
    stem = cyl(22, 12, (0, 0, -T - 10))
    block = box(-15, 15, -20, 20, -T - 34, -T - 10)
    return place(ring, pl), place(fuse(collar, mush), pl), place(fuse(nut, stem, block), pl)


def make_lightpipes():
    pipes = []
    for xc in BAYS:
        pipes.append(fuse(box(xc - 19.8, xc + 19.8, 0.25, T, 56.45, 59.55), box(xc - 23, xc + 23, T, T + 1, 54, 62)))
    strip = box(-140, 140, T + 2.0, T + 2.8, 53, 63)
    leds = comp(*[box(xc - 2.5, xc + 2.5, T + 1, T + 2.0, 55.5, 60.5) for xc in BAYS])
    return pipes, strip, leds


def make_iec_usb():
    x0 = -W / 2
    flange = box(x0 - 2.2, x0, 32.5, 83.5, 9.5, 40.5)
    body = box(x0 + T, x0 + 18, 34.6, 81.4, 11.4, 38.6)
    iec = fuse(flange, body).cut(box(x0 - 3, x0 + 6, 37, 60, 15.5, 34.5))
    blades = comp(box(x0 - 1, x0 + 6, 42.5, 44, 18, 22), box(x0 - 1, x0 + 6, 52, 53.5, 18, 22),
                  box(x0 - 1, x0 + 6, 47.5, 49, 27, 31))
    rocker = box(x0 - 4.2, x0 - 2.2, 65, 79, 15, 35)
    usb_f = box(-68, -52, D, D + 1.5, 19.5, 30.5).cut(box(-65, -55, D - 1, D + 2, 22.5, 27.5))
    usb_s = box(-64.5, -55.5, D - 6, D + 1.2, 23.4, 26.6).cut(box(-63.8, -56.2, D - 5, D + 2, 24.1, 25.9))
    return iec, blades, rocker, usb_f, usb_s


def make_fasteners():
    screws, inserts, feet = [], [], []
    for (x, y) in SCREWS:
        head = cyl(5.5, 3, (x, y, 37)).cut(
            cq.Workplane("XY").polygon(6, 2.9).extrude(2).val().translate((x, y, 36.9)))
        screws.append(fuse(head, cyl(3, 16, (x, y, 40))))
        inserts.append(cyl(4.6, 5.7, (x, y, HB + 0.3)).cut(cyl(3.0, 8, (x, y, HB - 1))))
    for (x, y) in FEET:
        feet.append(cq.Workplane("XY").circle(7.5).extrude(3).edges("<Z").fillet(1).val().translate((x, y, -2)))
    return comp(*screws), comp(*inserts), comp(*feet)


# ----------------------------------------------------------------- batteries (scene props)
BAT_L, BAT_W, BAT_H = 72.0, 36.0, 35.0


def battery_local():
    body = cq.Workplane("XY").box(BAT_L, BAT_W, BAT_H).edges().fillet(3).val()
    band = (cq.Workplane("XY").box(22, BAT_W + 0.5, BAT_H + 0.5).edges("|X").fillet(3.2).val()
            .translate((-20, 0, 0)))
    label = box(-2, 26, -14, 14, BAT_H / 2 - 0.05, BAT_H / 2 + 0.15)
    return body, band, label


def sweep_wire(pts, d):
    path = cq.Wire.assembleEdges([cq.Edge.makeSpline([V(*p) for p in pts])])
    p0, p1 = V(*pts[0]), V(*pts[1])
    pl = cq.Plane(origin=p0.toTuple(), xDir=_perp(p1 - p0).toTuple(), normal=(p1 - p0).normalized().toTuple())
    return cq.Workplane(pl).circle(d / 2).sweep(path, transition="round").val()


def _perp(v):
    v = v.normalized()
    a = V(0, 0, 1) if abs(v.z) < 0.9 else V(1, 0, 0)
    return v.cross(a).normalized()


def make_batteries():
    """Battery A: held in front of the scanner.  Battery B: on the desk, plugged into bay 1."""
    out = {}
    decals = []
    # --- A: in front of the scanner, label facing the scanner window
    scan_c = slope_plane(SCAN_X, SCAN_S).origin
    n = V(*N)
    c = scan_c + n * 95
    # Plane with normal -n: local +Z = -n points to the scanner.  Battery centre sits behind the label.
    body, band, label = battery_local()
    shift = V(-12, 0, -BAT_H / 2)
    T_a = cq.Plane(origin=(c + n * 0).toTuple(), xDir=(1, 0, 0), normal=(-n).toTuple())
    out["batA_body"] = place(body.translate(shift), T_a)
    out["batA_band"] = place(band.translate(shift), T_a)
    out["batA_label"] = place(label.translate(shift), T_a)
    decals.append(dict(name="labelA", image="label_B015.png", explode="batA",
                       corners=[T_a.toWorldCoords((x + 0, y, 0.2)).toTuple() for (x, y) in
                                [(-14 + 0, -14), (14, -14), (14, 14), (-14, 14)]]))
    # leads of A: hang down from the -X end
    ex = T_a.xDir
    ends = []
    for dy, nm in ((-4, "red"), (4, "blk")):
        p0 = T_a.toWorldCoords((-BAT_L / 2 - 12 + 0.5, dy, -BAT_H / 2))
        p1 = p0 - ex * 12
        p2 = p1 - ex * 10 + V(0, 0, -22)
        p3 = p2 + V(-4, 0, -26)
        out["batA_wire_" + nm] = sweep_wire([p0.toTuple(), p1.toTuple(), p2.toTuple(), p3.toTuple()], 3.4)
        ends.append(p3)
    pm = (ends[0] + ends[1]) * 0.5
    plug = cq.Workplane("XY").polyline(xt60_outline(15.5, 8.1, 2.4)).close().extrude(16).val()
    dxy = ends[1] - ends[0]
    plp = cq.Plane(origin=pm.toTuple(), xDir=V(dxy.x, dxy.y, 0).normalized().toTuple(), normal=(0, 0, -1))
    out["batA_plug"] = place(plug, plp)
    # --- B: on the desk, plugged into bay 1
    xb, yb = -112.0, -86.0
    pb = cq.Plane(origin=(xb, yb, -2 + BAT_H / 2), xDir=(0, -1, 0), normal=(0, 0, 1))
    out["batB_body"] = place(body, pb)
    out["batB_band"] = place(band, pb)
    out["batB_label"] = place(label, pb)
    decals.append(dict(name="labelB", image="label_B007.png", explode="batB",
                       corners=[pb.toWorldCoords((x + 12, y, BAT_H / 2 + 0.2)).toTuple() for (x, y) in
                                [(-14, -14), (14, -14), (14, 14), (-14, 14)]]))
    xc = BAYS[0]
    # male XT60 plug in the socket of bay 1
    fpl = front_plane(0)
    out["batB_plug"] = place(cq.Workplane("XY").polyline(xt60_outline(15.5, 8.1, 2.4)).close().extrude(16.5)
                             .val().translate((xc - 14, BAY_Z, 0.2)), fpl)
    out["batB_xh"] = box(xc + 14 - 8, xc + 14 + 8, -9, 0.4, BAY_Z - 2.6, BAY_Z + 2.6)
    yend = yb + BAT_L / 2
    for dx, nm in ((-3.6, "red"), (3.6, "blk")):
        pts = [(xc - 14 + dx, -16.5, BAY_Z), (xc - 14 + dx, -24, BAY_Z - 2), (xb + dx * 0.9 - 2, yend + 14, 8),
               (xb + dx * 0.9, yend + 2, -2 + BAT_H / 2 - 6), (xb + dx * 0.9, yend - 1, -2 + BAT_H / 2 - 6)]
        out["batB_wire_" + nm] = sweep_wire(pts, 3.4)
    bal = []
    for k in range(5):
        dx = -5 + k * 2.5
        pts = [(xc + 14 + dx, -9, BAY_Z), (xc + 14 + dx, -16, BAY_Z - 1), (xb + 9 + dx * 0.6, yend + 12, 18),
               (xb + 9 + dx * 0.6, yend + 2, -2 + BAT_H / 2 + 6), (xb + 9 + dx * 0.6, yend - 1, -2 + BAT_H / 2 + 6)]
        bal.append(sweep_wire(pts, 1.3))
    out["batB_bal"] = comp(*bal)
    return out, decals


# ----------------------------------------------------------------- assembly table
def build():
    n = V(*N)
    LID = (0, 0, 330)
    P = []   # (name, shape, color, opacity, explode(x,y,z), callout, printable)

    def add(name, shape, color, ex=(0, 0, 0), callout=None, opacity=1.0, hero_only=False, printable=False):
        P.append(dict(name=name, shape=shape, color=color, opacity=opacity, explode=tuple(float(v) for v in ex),
                      callout=callout, hero_only=hero_only, printable=printable))

    def lidrel(off_n=0.0, extra=(0, 0, 0)):
        return tuple(LID[i] + n.toTuple()[i] * off_n + extra[i] for i in range(3))

    add("lid", make_lid(), "#d8dadd", LID, 1, printable=True)
    add("base", make_base(), "#2a2d33", (0, 0, 0), 2, printable=True)
    add("bay_panel", make_bay_panel(), "#f26b1d", (0, -170, 0), 3, printable=True)
    g, pcb, hdr = make_display()
    add("display_glass", g, "#0d0f12", lidrel(-60), 4)
    add("display_pcb", pcb, "#b8322a", lidrel(-60))
    add("display_header", hdr, "#111111", lidrel(-60))
    body, win, spcb, leds, red, cover = make_scanner()
    add("scanner_body", body, "#3b3f46", lidrel(-60), 5)
    add("scanner_window", win, "#0b1620", lidrel(-60))
    add("scanner_pcb", spcb, "#1f6f3f", lidrel(-60))
    add("scanner_leds", leds, "#fff8e0", lidrel(-60))
    add("scanner_aim", red, "#ff2a2a", lidrel(-60))
    add("scanner_cover", cover, "#3a4a58", lidrel(28), None, opacity=0.55, printable=True)
    ring, cap, sbody = make_estop()
    add("estop_ring", ring, "#ffc61a", lidrel(22), 6)
    add("estop_cap", cap, "#d6262b", lidrel(45))
    add("estop_body", sbody, "#8e9297", lidrel(-55))
    pipes, strip, lleds = make_lightpipes()
    pipe_cols = ["#2fb5ff", "#38d27a", "#f2f2f2", "#ffb000"]
    for i, pp in enumerate(pipes):
        add("lightpipe_%d" % (i + 1), pp, pipe_cols[i], lidrel(0, (0, 40, -25)), 7 if i == 0 else None, printable=True)
    add("led_strip", strip, "#f4f4f4", lidrel(0, (0, 70, -25)))
    add("led_chips", lleds, "#ffe9a8", lidrel(0, (0, 70, -25)))
    pcb_b, blue, blk = make_balance_board()
    add("balance_pcb", pcb_b, "#16683a", (0, -70, 0), 8)
    add("balance_ads1115", blue, "#1b4fa8", (0, -70, 0))
    add("balance_parts", blk, "#141414", (0, -70, 0))
    xt, brass, xh, jack, nut = make_connectors()
    add("xt60_sockets", xt, "#f4c20d", (0, -120, 0), 9)
    add("xt60_brass", brass, "#c9a03c", (0, -120, 0))
    add("jst_xh_sockets", xh, "#efe9d6", (0, -120, 0))
    add("ntc_jacks", jack, "#1a1a1a", (0, -120, 0))
    add("ntc_nuts", nut, "#c0c4c8", (0, -120, 0))
    pdb, k, yl, sv, pu, gr, cu = make_power_board()
    add("power_pcb", pdb, "#16683a", (0, -40, 60), 10)
    add("power_black", k, "#151515", (0, -40, 60))
    add("power_fuses", yl, "#f5c400", (0, -40, 60), opacity=0.9)
    add("power_metal", sv, "#c3c7cc", (0, -40, 60))
    add("power_ina226", pu, "#6b3fa0", (0, -40, 60))
    add("power_terminals", gr, "#2e8b3d", (0, -40, 60))
    add("power_busbar", cu, "#c8763a", (0, -40, 60))
    pb, pt, ps, pl = make_psu()
    add("psu", pb, "#b9bec4", (0, 0, 65), 11)
    add("psu_terminal", pt, "#1e1e1e", (0, 0, 65))
    add("psu_screws", ps, "#d8d8d8", (0, 0, 65))
    add("psu_label", pl, "#eef0f2", (0, 0, 65))
    hs, gold, tabs = make_heatsink()
    add("heatsink", hs, "#aeb4bb", (0, 0, 65), 12)
    add("load_resistors", gold, "#d4a73a", (0, 0, 95))
    add("load_tabs", tabs, "#cfd2d6", (0, 0, 95))
    fans = [make_fan(x) for x in FANS_X]
    add("fan_frames", comp(*[f[0] for f in fans]), "#1d1f22", (0, 80, 0), 16)
    add("fan_rotors", comp(*[f[1] for f in fans]), "#2b2e33", (0, 80, 0))
    add("midplate", make_midplate(), "#5b6470", (0, 0, 140), 13, printable=True)
    bd, bz, lc, kn, bt = make_modules()
    add("dcdc_body", bd, "#2c3036", (0, 0, 195), 14)
    add("dcdc_bezel", bz, "#121315", (0, 0, 195))
    add("dcdc_lcd", lc, "#2a6fb0", (0, 0, 195))
    add("dcdc_knob", kn, "#9aa0a6", (0, 0, 195))
    add("dcdc_buttons", bt, "#303030", (0, 0, 195))
    st, cpcb, cb, cs, cg, cw, ca = make_controller()
    add("ctrl_standoffs", st, "#c9a03c", (0, 0, 200))
    add("ctrl_pcb", cpcb, "#1d2733", (0, 0, 225), 15)
    add("ctrl_black", cb, "#141414", (0, 0, 225))
    add("ctrl_metal", cs, "#c7cbd0", (0, 0, 225))
    add("ctrl_terminals", cg, "#2e8b3d", (0, 0, 225))
    add("ctrl_jst", cw, "#efe9d6", (0, 0, 225))
    add("ctrl_antenna", ca, "#1b4fa8", (0, 0, 225))
    iec, blades, rocker, usb_f, usb_s = make_iec_usb()
    add("iec_inlet", iec, "#151617", (-80, 0, 0), 17)
    add("iec_blades", blades, "#c7cbd0", (-80, 0, 0))
    add("iec_switch", rocker, "#d6262b", (-80, 0, 0))
    add("usbc_flange", usb_f, "#151617", (0, 80, 0))
    add("usbc_shell", usb_s, "#c7cbd0", (0, 80, 0))
    scr, ins, feet = make_fasteners()
    add("screws", scr, "#55595f", (0, 0, -80), 18)
    add("inserts", ins, "#c9a03c", lidrel(0, (0, 0, -40)))
    add("feet", feet, "#101010", (0, 0, -40))
    bats, decals = make_batteries()
    colors = dict(body="#1b1c1f", band="#f26b1d", label="#ffffff", wire_red="#d42a2a", wire_blk="#1a1a1a",
                  plug="#f4c20d", xh="#efe9d6", bal="#e9e9e9")
    for k2, shp in bats.items():
        key = k2.split("_", 1)[1]
        add(k2, shp, colors.get(key, "#888888"), (0, 0, 0), 19 if k2 == "batA_body" else None,
            hero_only=k2.startswith("batB"))
    # screen decal (UI mock-up) on the display glass
    pd = slope_plane(DISP_X, DISP_S, -T + 0.06)
    decals.append(dict(name="screen", image="ui_screen.png", explode="display",
                       corners=[pd.toWorldCoords(p).toTuple() for p in
                                [(-37, -24.5, 0), (37, -24.5, 0), (37, 24.5, 0), (-37, 24.5, 0)]],
                       explode_vec=lidrel(-60)))
    for d_ in decals:
        if d_["explode"].startswith("bat"):
            d_["explode_vec"] = (0, 0, 0)
    scan_plane = slope_plane(SCAN_X, SCAN_S, -T - 0.4)
    beam = dict(src=[scan_plane.toWorldCoords(p).toTuple() for p in [(-14, -8, 0), (14, -8, 0), (14, 8, 0), (-14, 8, 0)]],
                dst=decals[0]["corners"])
    return P, decals, beam


CALLOUTS = {
    1: "Кришка корпусу (PETG/ASA, 3D-друк)",
    2: "Основа корпусу (3D-друк)",
    3: "Передня панель (місця під 4 канали)",
    4: "Сенсорний дисплей 3.5\" ILI9488",
    5: "QR-сканер GM65 + акрилове вікно",
    6: "Аварійна кнопка STOP",
    7: "Світловоди статусу + LED WS2812",
    8: "Плата балансування (ADS1115, оптрони)",
    9: "Роз'єми XT60, JST-XH 2–6S, NTC",
    10: "Силова плата: запобіжники, MOSFET-ключі",
    11: "Блок живлення 24 В / 200 Вт",
    12: "Радіатор + 2 резистори розряду 50 Вт",
    13: "Внутрішня монтажна плита (3D-друк)",
    14: "DC-DC SK120X: 2 у MVP, місця під 4",
    15: "Контролер ESP32-S3 + microSD",
    16: "Вентилятор 40 мм",
    17: "Мережевий роз'єм IEC з вимикачем, USB-C",
    18: "Гвинти M3, латунні вставки, ніжки",
    19: "Акумулятор з QR-міткою",
}


def export_all():
    import time
    t0 = time.time()
    P, decals, beam = build()
    print("built in %.1fs" % (time.time() - t0))
    os.makedirs(os.path.join(OUT, "parts"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "print"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "step"), exist_ok=True)
    man = []
    assy = cq.Assembly(name="LiPo_ID_station")
    for p in P:
        fn = os.path.join(OUT, "parts", p["name"] + ".stl")
        cq.exporters.export(p["shape"], fn, tolerance=0.03, angularTolerance=0.12)
        man.append({k: v for k, v in p.items() if k != "shape"} | {"file": "parts/" + p["name"] + ".stl"})
        if not p["hero_only"]:
            col = cq.Color(*[int(p["color"][i:i + 2], 16) / 255 for i in (1, 3, 5)], p["opacity"])
            assy.add(p["shape"], name=p["name"], color=col)
        if p["printable"]:
            cq.exporters.export(p["shape"], os.path.join(OUT, "print", p["name"] + ".stl"), tolerance=0.02,
                                angularTolerance=0.1)
            cq.exporters.export(p["shape"], os.path.join(OUT, "step", p["name"] + ".step"))
    assy.save(os.path.join(OUT, "step", "lipo_id_assembly.step"))
    try:
        assy.save(os.path.join(OUT, "lipo_id_assembly.glb"))
    except Exception as e:  # noqa
        print("glb export failed:", e)
    # halves for printers with beds smaller than 320 mm
    for nm in ("lid", "base", "midplate", "bay_panel"):
        shp = next(p["shape"] for p in P if p["name"] == nm)
        L = shp.intersect(box(-400, 0, -400, 400, -400, 400))
        Rh = shp.intersect(box(0, 400, -400, 400, -400, 400))
        cq.exporters.export(L, os.path.join(OUT, "print", nm + "_left_half.stl"), tolerance=0.02, angularTolerance=0.1)
        cq.exporters.export(Rh, os.path.join(OUT, "print", nm + "_right_half.stl"), tolerance=0.02, angularTolerance=0.1)
    with open(os.path.join(OUT, "manifest.json"), "w") as f:
        json.dump(dict(parts=man, decals=decals, beam=beam, callouts=CALLOUTS,
                       dims=dict(W=W, D=D, H=HT)), f, ensure_ascii=False, indent=1)
    print("exported in %.1fs" % (time.time() - t0))


if __name__ == "__main__":
    export_all()

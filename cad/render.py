"""Offscreen renders of the LiPo ID station (assembled, internals, exploded + callouts, animation)."""
import json
import math
import os
import sys

import numpy as np
import pyvista as pv
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
REN = os.path.join(OUT, "renders")
os.makedirs(REN, exist_ok=True)
MAN = json.load(open(os.path.join(OUT, "manifest.json")))
FB = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FM = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
FR = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"

METAL = ("psu", "heatsink", "load", "brass", "metal", "busbar", "nuts", "inserts", "standoffs", "screws",
         "iec_blades", "usbc_shell", "dcdc_knob")
GLOW = ("lightpipe", "led_chips", "scanner_leds", "scanner_aim")

_cache = {}


def mesh(part):
    fn = part["file"]
    if fn not in _cache:
        m = pv.read(os.path.join(OUT, fn))
        _cache[fn] = m
    return _cache[fn]


def mat(name):
    if any(k in name for k in METAL):
        return dict(specular=0.7, specular_power=35, diffuse=0.75, ambient=0.12)
    if any(k in name for k in GLOW):
        return dict(specular=0.2, specular_power=10, diffuse=0.55, ambient=0.75)
    if "glass" in name or "window" in name or "cover" in name:
        return dict(specular=0.9, specular_power=80, diffuse=0.6, ambient=0.1)
    return dict(specular=0.22, specular_power=18, diffuse=0.85, ambient=0.14)


def quad(corners, img):
    pts = np.array(corners, dtype=float)
    q = pv.PolyData(pts, faces=[4, 0, 1, 2, 3])
    q.active_texture_coordinates = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=float)
    return q, pv.read_texture(os.path.join(OUT, "tex", img))


def make_plotter(size):
    p = pv.Plotter(off_screen=True, window_size=size, lighting="none")
    p.set_background("#f3f4f6", top="#ffffff")
    # three-point lighting
    p.add_light(pv.Light(position=(600, -700, 900), focal_point=(0, 100, 40), intensity=0.85, light_type="scene light"))
    p.add_light(pv.Light(position=(-800, -300, 500), focal_point=(0, 100, 40), intensity=0.45, light_type="scene light"))
    p.add_light(pv.Light(position=(-200, 900, 700), focal_point=(0, 100, 40), intensity=0.45, light_type="scene light"))
    p.add_light(pv.Light(position=(0, 0, 1), intensity=0.25, light_type="headlight"))
    return p


def ev(part, t):
    e = part["explode"]
    return np.array(e) * t


def build_scene(p, t=0.0, hide=lambda n: False, hero=True, desk=True, beam=True, opacity_over=None):
    placed = {}
    for part in MAN["parts"]:
        n = part["name"]
        if hide(n) or (part["hero_only"] and not hero):
            continue
        m = mesh(part)
        off = ev(part, t)
        if np.any(off):
            m = m.translate(off, inplace=False)
        op = part["opacity"] if opacity_over is None else opacity_over.get(n, part["opacity"])
        p.add_mesh(m, color=part["color"], opacity=op, smooth_shading=True, split_sharp_edges=True,
                   feature_angle=35, **mat(n))
        placed[n] = m
    for d in MAN["decals"]:
        if d["explode"] == "display" and hide("display_glass"):
            continue
        if d["explode"].startswith("bat") and (hide(d["explode"] + "_body") or (d["explode"] == "batB" and not hero)):
            continue
        off = np.array(d.get("explode_vec", (0, 0, 0))) * t
        q, tex = quad(np.array(d["corners"]) + off, d["image"])
        glow = d["name"] == "screen"
        p.add_mesh(q, texture=tex, ambient=0.85 if glow else 0.35, diffuse=0.3 if glow else 0.75, specular=0.1)
    if beam and hero and t == 0 and not hide("batA_body") and not hide("scanner_body"):
        src = np.array(MAN["beam"]["src"])
        dst = np.array(MAN["beam"]["dst"])
        pts = np.vstack([src, dst])
        faces = []
        for i in range(4):
            j = (i + 1) % 4
            faces += [4, i, j, j + 4, i + 4]
        b = pv.PolyData(pts, faces=faces)
        p.add_mesh(b, color="#ff3b30", opacity=0.13, ambient=1.0, diffuse=0.0, specular=0.0)
        for i in range(4):
            p.add_mesh(pv.Line(src[i], dst[i]), color="#ff3b30", opacity=0.35, line_width=1.5)
    if desk:
        g = pv.Disc(center=(0, 40, -2.05), inner=0, outer=900, normal=(0, 0, 1), c_res=120)
        p.add_mesh(g, color="#e9ebee", ambient=0.35, diffuse=0.7, specular=0.0)
    return placed


def set_cam(p, pos, foc, up=(0, 0, 1), angle=28):
    p.camera.position = pos
    p.camera.focal_point = foc
    p.camera.up = up
    p.camera.view_angle = angle


def finish(p, fn, ssaa=True, ssao=True):
    if ssao:
        try:
            p.enable_ssao(radius=12, bias=0.6, kernel_size=96, blur=True)
        except Exception as e:  # noqa
            print("ssao off:", e)
    if ssaa:
        p.enable_anti_aliasing("ssaa")
    img = p.screenshot(None, return_img=True)
    return img


def world_to_px(p, pt, H):
    r = p.renderer
    r.SetWorldPoint(pt[0], pt[1], pt[2], 1.0)
    r.WorldToDisplay()
    x, y, _ = r.GetDisplayPoint()
    return x, H - y


# ---------------------------------------------------------------- views
def hero(size=(2200, 1500)):
    p = make_plotter(size)
    build_scene(p, hero=True)
    set_cam(p, (420, -560, 430), (-10, 40, 45), angle=27)
    img = finish(p, None)
    Image.fromarray(img).save(os.path.join(REN, "01_hero.png"))
    p.close()


def front(size=(2200, 1400)):
    p = make_plotter(size)
    build_scene(p, hero=False, beam=False, hide=lambda n: n.startswith("bat"))
    set_cam(p, (0, -720, 300), (0, 60, 52), angle=26)
    Image.fromarray(finish(p, None)).save(os.path.join(REN, "02_front.png"))
    p.close()


def rear(size=(2200, 1400)):
    p = make_plotter(size)
    build_scene(p, hero=False, beam=False, hide=lambda n: n.startswith("bat"))
    set_cam(p, (-520, 700, 380), (0, 110, 45), angle=27)
    Image.fromarray(finish(p, None)).save(os.path.join(REN, "03_rear.png"))
    p.close()


LID_PARTS = ("lid", "display", "scanner", "estop", "lightpipe", "led_", "inserts")


def internals(size=(2200, 1500)):
    p = make_plotter(size)
    build_scene(p, hero=False, beam=False, hide=lambda n: n.startswith("bat") or n.startswith(LID_PARTS))
    set_cam(p, (380, -430, 520), (0, 105, 25), angle=29)
    Image.fromarray(finish(p, None)).save(os.path.join(REN, "04_internals.png"))
    p.close()


def exploded(size=(1800, 2000), legend_w=760):
    p = make_plotter(size)
    placed = build_scene(p, t=1.0, hero=False, beam=False, hide=lambda n: n.startswith("bat"))
    set_cam(p, (760, -900, 760), (0, 25, 150), angle=30)
    img = finish(p, None)
    H = size[1]
    anchors = {}
    for part in MAN["parts"]:
        c = part["callout"]
        if c is None or part["name"] not in placed or c == 19:
            continue
        m = placed[part["name"]]
        ctr = np.array(m.center)
        # nearest surface point to the bbox centre, nudged towards the camera so it is visible
        idx = m.find_closest_point(ctr + np.array([60, -60, 60]))
        if c == 18:
            idx = int(np.argmax(m.points[:, 0] - m.points[:, 1]))
        anchors[c] = world_to_px(p, m.points[idx], H)
    p.close()
    W0 = size[0]
    canvas = Image.new("RGB", (W0 + legend_w, H), "white")
    canvas.paste(Image.fromarray(img), (0, 0))
    d = ImageDraw.Draw(canvas)
    # balloons: place left or right column of the render, spread vertically
    left = sorted([(c, a) for c, a in anchors.items() if a[0] < W0 * 0.5], key=lambda x: x[1][1])
    right = sorted([(c, a) for c, a in anchors.items() if a[0] >= W0 * 0.5], key=lambda x: x[1][1])

    def spread(items, x_col):
        ys = []
        last = -1e9
        for c, (ax, ay) in items:
            y = max(ay, last + 78)
            ys.append(y)
            last = y
        # shift up if overflowing
        over = (ys[-1] + 60) - H if ys else 0
        if over > 0:
            ys = [y - over for y in ys]
            for i in range(len(ys) - 2, -1, -1):
                ys[i] = min(ys[i], ys[i + 1] - 78)
        return [(c, a, (x_col, y)) for (c, a), y in zip(items, ys)]

    ball = spread(left, 70) + spread(right, W0 - 70)
    fnt = ImageFont.truetype(FB, 34)
    for c, (ax, ay), (bx, by) in ball:
        d.line([(bx, by), (ax, ay)], fill="#3d4450", width=3)
        d.ellipse([ax - 7, ay - 7, ax + 7, ay + 7], fill="#3d4450")
        d.ellipse([bx - 30, by - 30, bx + 30, by + 30], fill="#f26b1d", outline="white", width=4)
        d.text((bx, by + 1), str(c), font=fnt, fill="white", anchor="mm")
    # legend
    x0 = W0 + 30
    d.text((x0, 60), "LiPo ID — рознесений вигляд", font=ImageFont.truetype(FB, 44), fill="#14181f")
    d.text((x0, 120), "Розміри: 320 × 220 × 105 мм", font=ImageFont.truetype(FM, 28), fill="#5b6470")
    y = 190
    for c in sorted(int(k) for k in MAN["callouts"]):
        if c == 19:
            continue
        txt = MAN["callouts"][str(c)]
        d.ellipse([x0, y, x0 + 46, y + 46], fill="#f26b1d")
        d.text((x0 + 23, y + 24), str(c), font=ImageFont.truetype(FB, 26), fill="white", anchor="mm")
        d.text((x0 + 62, y + 8), txt, font=ImageFont.truetype(FM, 25), fill="#1f2630")
        y += 70
    canvas.save(os.path.join(REN, "05_exploded.png"))


def anim(n=96, size=(1280, 960)):
    import imageio.v2 as imageio
    frames = []
    ease = lambda u: 0.5 - 0.5 * math.cos(math.pi * u)
    seq = [0.0] * 12 + [ease(i / (n - 1)) for i in range(n)] + [1.0] * 24 + [ease(1 - i / (n - 1)) for i in range(n)] + [0.0] * 8
    for k, t in enumerate(seq):
        p = make_plotter(size)
        build_scene(p, t=t, hero=False, beam=False, hide=lambda n_: n_.startswith("bat"))
        a = math.radians(-50 + 60 * k / len(seq))
        r = 1150 + 300 * t
        foc = (0, 40 + 0 * t, 50 + 110 * t)
        set_cam(p, (r * math.cos(a) * 0.9 + 0, r * math.sin(a) + 60, 560 + 260 * t), foc, angle=30)
        img = finish(p, None, ssao=False)
        frames.append(img)
        p.close()
        if k % 20 == 0:
            print("frame", k, len(seq), flush=True)
    imageio.mimsave(os.path.join(REN, "assembly_animation.mp4"), frames, fps=24, quality=8, macro_block_size=8)
    small = [np.array(Image.fromarray(f).resize((640, 480), Image.LANCZOS)) for f in frames[::2]]
    imageio.mimsave(os.path.join(REN, "assembly_animation.gif"), small, duration=1 / 12, loop=0)


if __name__ == "__main__":
    which = sys.argv[1:] or ["hero", "front", "rear", "internals", "exploded"]
    for w in which:
        globals()[w]()
        print("done", w, flush=True)

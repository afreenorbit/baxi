"""
BAXI 3D-printed shell generator. All sizes are in millimetres.

Run:  python build_shell.py
Makes print-ready STL files in shell/stl/ and preview images in shell/preview/.
Needs: pip install "manifold3d<4" trimesh numpy pillow

Axes when assembled: +x = BAXI's left, -y = front (face), +z = up.
To change a size, edit the settings below and run this again.
"""
import math
import os
import sys

import numpy as np
import trimesh
from manifold3d import CrossSection, JoinType, Manifold
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
SEG = 120

# ------------------------------- settings -------------------------------
WALL = 2.5
BODY_TOP = 92.0            # top of the body
NECK_GAP = 16.0            # height of the glowing neck ring
HEAD_CENTRE = 146.0

PI_BACK_EDGE_Y = 44.0      # the Pi's USB-C edge
PI_PCB_Z = 22.0            # underside of the Pi board
LCD_WINDOW = (60.0, 46.0)  # screen opening, width x height
LCD_PCB = (86.0, 50.0)
PIR_Z = 28.0
PIR_BOARD_Y = -40.0
SPEAKER_Z = 63.5
SPEAKER_DIA = 40.8

NECK_R = 31.9              # 12 LEDs wrap this (2 x pi x 31.9 = 200 mm of strip)
FLANGE_R = 37.0
RING_R_IN, RING_R_OUT = 37.4, 39.4

M3_PILOT, M3_CLEAR, M3_HEAD = 2.6, 3.4, 6.5
M25_PILOT = 2.1


# ------------------------------- helpers -------------------------------
def box(x0, x1, y0, y1, z0, z1):
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def zcyl(r, z0, z1, x=0.0, y=0.0):
    return Manifold.cylinder(z1 - z0, r, circular_segments=SEG // 2).translate((x, y, z0))


def ycyl(r, y0, y1, x=0.0, z=0.0):
    # the cylinder's z axis becomes +y
    return Manifold.cylinder(y1 - y0, r, circular_segments=SEG // 2).rotate((-90, 0, 0)).translate((x, y0, z))


def union(items):
    return Manifold.batch_boolean(items, __import__("manifold3d").OpType.Add)


def pebble(spheres, grow=0.0):
    return Manifold.batch_hull([
        Manifold.sphere(r + grow, SEG).translate((x, y, z)) for x, y, z, r in spheres])


def rounded_slot(w, h, y0, y1, x, z, r=2.5):
    pts = [ycyl(r, y0, y1, x + sx * (w / 2 - r), z + sz * (h / 2 - r)) for sx in (-1, 1) for sz in (-1, 1)]
    return Manifold.batch_hull(pts)


BODY_SPHERES = [(sx * 30, sy * 18, 22, 36) for sx in (-1, 1) for sy in (-1, 1)] + \
               [(sx * 30, sy * 24, 72, 26) for sx in (-1, 1) for sy in (-1, 1)]
HEAD_SPHERES = [(sx * 30, sy * 16, HEAD_CENTRE + sz * 14, 34)
                for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
HEAD_BOTTOM = BODY_TOP + NECK_GAP
FACE_Y = -46.0
BIG = 400


def body_parts():
    outer = pebble(BODY_SPHERES) ^ box(-BIG, BIG, -BIG, BIG, 0, BODY_TOP)
    for side in (-1, 1):  # little arms, like the render
        arm = Manifold.sphere(1, SEG).scale((11, 16, 27)).rotate((0, side * 12, 0)).translate((side * 67, 0, 48))
        outer += arm
    cavity = pebble(BODY_SPHERES, -WALL) ^ box(-BIG, BIG, -BIG, BIG, -5, BODY_TOP - WALL)
    shell = outer - cavity
    shell -= zcyl(NECK_R + 0.4, BODY_TOP - WALL - 1, BODY_TOP + 1)
    # centres the glowing ring
    ridge = zcyl(RING_R_IN - 0.25, BODY_TOP, BODY_TOP + 1.5) - zcyl(RING_R_IN - 1.5, BODY_TOP - 1, BODY_TOP + 3)
    shell += ridge

    front = shell ^ box(-BIG, BIG, -BIG, 0, -BIG, BIG)
    back = shell ^ box(-BIG, BIG, 0, BIG, -BIG, BIG)

    # seam screws (M3): front half has the pilot hole, screw goes in from the back
    for sx in (-1, 1):
        x, z = sx * 49, 70
        front += ycyl(5, -14, 0, x, z) ^ outer
        back += ycyl(5, 0, BIG, x, z) ^ outer
    # base screws: bosses at the seam, screws come up through the base
    base_screws = [(sx * 51, sy * 6) for sx in (-1, 1) for sy in (-1, 1)]
    for sx, half in ((-1, "a"), (1, "b")):
        block_f = box(min(sx * 46, sx * 70), max(sx * 46, sx * 70), -12, 0, 3, 15) ^ outer
        block_b = box(min(sx * 46, sx * 70), max(sx * 46, sx * 70), 0, 12, 3, 15) ^ outer
        front += block_f
        back += block_b
    for x, y in base_screws:
        hole = zcyl(M3_PILOT / 2, 2, 14, x, y)
        if y < 0:
            front -= hole
        else:
            back -= hole
    for sx in (-1, 1):
        x, z = sx * 49, 70
        front -= ycyl(M3_PILOT / 2, -12, 1, x, z)
        back -= ycyl(M3_CLEAR / 2, -1, 10, x, z)
        back -= ycyl(M3_HEAD / 2, 8, BIG, x, z)

    # --- front: PIR opening + posts, speaker grille + cup ---
    front -= ycyl(11.8, -BIG, -30, 0, PIR_Z)
    for sx in (-1, 1):
        post = ycyl(2.0, -BIG, PIR_BOARD_Y, sx * 14, PIR_Z) ^ outer
        front += post
        front -= ycyl(0.8, PIR_BOARD_Y - 8, PIR_BOARD_Y + 1, sx * 14, PIR_Z)
    cup = (ycyl(SPEAKER_DIA / 2 + 2.5, -BIG, -28, 0, SPEAKER_Z) - ycyl(SPEAKER_DIA / 2, -BIG, -27, 0, SPEAKER_Z)) ^ outer
    front += cup
    pitch = 5.2
    for row in range(-5, 6):
        zz = row * pitch * math.sqrt(3) / 2
        offset = pitch / 2 if row % 2 else 0
        for col in range(-6, 7):
            xx = col * pitch + offset
            if xx * xx + zz * zz <= 16.5 ** 2:
                front -= ycyl(1.25, -BIG, -30, xx, SPEAKER_Z + zz)

    # --- back: USB-C opening and vents ---
    usb_x = 42.5 - 11.2
    back -= rounded_slot(17, 11.5, 30, BIG, usb_x, PI_PCB_Z + 1.6 + 1.6)
    pitch = 8.0
    for row in range(0, 7):
        zz = 42 + row * pitch * 0.82
        offset = pitch / 2 if row % 2 else 0
        for col in range(-5, 6):
            xx = col * pitch + offset
            if abs(xx) <= 33 and math.hypot(abs(xx) - 49, zz - 70) > 10 and zz < 86:
                back -= ycyl(2.0, 20, BIG, xx, zz)
    return front, back, cavity, base_screws


PI_HOLES = [(42.5 - hx, PI_BACK_EDGE_Y - hy) for hx in (3.5, 61.5) for hy in (3.5, 52.5)]


def base_part(cavity, base_screws):
    section = cavity.slice(0.0).offset(-0.3, JoinType.Round)
    plate = Manifold.extrude(section, 3.0)
    for x, y in PI_HOLES:
        plate += zcyl(3.2, 3 - 0.5, PI_PCB_Z, x, y)
    # vents under the Pi
    for ix in range(-4, 5):
        for iy in range(-1, 5):
            x, y = ix * 8.5, iy * 8.5
            if all(math.hypot(x - hx, y - hy) > 7.5 for hx, hy in PI_HOLES):
                plate -= zcyl(2.0, -1, 4, x, y)
    for x, y in PI_HOLES:
        plate -= zcyl(M25_PILOT / 2, PI_PCB_Z - 8, PI_PCB_Z + 1, x, y)
    for x, y in base_screws:
        plate -= zcyl(M3_CLEAR / 2, -1, 4, x, y)
        plate -= Manifold.cylinder(1.7, 3.3, 1.7, circular_segments=48).translate((x, y, 0))
    return plate


def head_parts():
    limit = box(-BIG, BIG, FACE_Y, BIG, HEAD_BOTTOM, BIG)
    outer = pebble(HEAD_SPHERES) ^ limit
    cavity = pebble(HEAD_SPHERES, -WALL) ^ box(-BIG, BIG, FACE_Y + WALL, BIG, HEAD_BOTTOM + WALL, BIG)
    shell = outer - cavity
    shell -= zcyl(NECK_R + 0.4, HEAD_BOTTOM - 1, HEAD_BOTTOM + WALL + 1)
    front = shell ^ box(-BIG, BIG, -BIG, 0, -BIG, BIG)
    back = shell ^ box(-BIG, BIG, 0, BIG, -BIG, BIG)

    # seam screws
    screws = [(-57, HEAD_CENTRE), (57, HEAD_CENTRE), (0, HEAD_CENTRE + 42)]
    for x, z in screws:
        front += ycyl(5, -14, 0, x, z) ^ outer
        back += ycyl(5, 0, BIG, x, z) ^ outer
        front -= ycyl(M3_PILOT / 2, -12, 1, x, z)
        back -= ycyl(M3_CLEAR / 2, -1, 10, x, z)
        back -= ycyl(M3_HEAD / 2, 8, BIG, x, z)

    # screen window and the 4 posts for the LCD straps
    w, h = LCD_WINDOW
    front -= rounded_slot(w, h, -60, FACE_Y + WALL + 0.5, 0, HEAD_CENTRE, r=5)
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 30, HEAD_CENTRE + sz * 29
            front += ycyl(3.2, FACE_Y + WALL - 0.5, -34, x, z)
            front -= ycyl(M25_PILOT / 2, -41.5, -33, x, z)
    return front, back


def neck_parts():
    z0 = BODY_TOP - WALL - 2.7
    z_bottom_top = BODY_TOP - WALL - 0.1
    z_head = HEAD_BOTTOM + WALL + 0.1
    core = zcyl(FLANGE_R, z0, z_bottom_top)                       # lower flange
    core += zcyl(NECK_R, z_bottom_top - 0.5, z_head + 0.5)        # the tube the LEDs wrap
    core += Manifold.cylinder(FLANGE_R - NECK_R, NECK_R, FLANGE_R, circular_segments=SEG // 2).translate((0, 0, z_head))
    core -= zcyl(27, z0 - 1, z_head + 8)
    core -= box(-7, 7, 0, 45, BODY_TOP + 2, BODY_TOP + 13)        # LED wires pass through here
    ring = zcyl(RING_R_OUT, BODY_TOP + 0.1, HEAD_BOTTOM - 0.1) - zcyl(RING_R_IN, BODY_TOP - 1, HEAD_BOTTOM + 1)
    return core, ring


def strap_part():
    # flat on the bed, pads pointing up
    bar = box(-4, 4, -33, 33, 0, 3)
    for s in (-1, 1):
        y0, y1 = sorted((s * 22, s * 25.5))
        bar += box(-4, 4, y0, y1, 2.5, 3 + 4.4)
        bar -= zcyl(1.45, -1, 8, 0, s * 29)
    return bar


# ------------------------------- real parts, used only to check the fit -------------------------------
def mock_parts():
    z = PI_PCB_Z
    y = PI_BACK_EDGE_Y
    pi = box(-42.5, 42.5, y - 56, y, z, z + 1.6)
    pi += box(-46, -21, y - 53, y - 3, z + 1.6, z + 18)           # USB + Ethernet block
    pi += box(-26, 26, y - 50, y - 6, z + 1.6, z + 17)            # active cooler
    pi += box(-29, 23.5, y - 55.5, y - 50.5, z + 1.6, z + 10)     # GPIO header
    pi += box(31.3 - 4.5, 31.3 + 4.5, y - 7, y + 1.4, z + 1.6, z + 4.8)
    w, h = LCD_PCB
    lcd = box(-w / 2, w / 2, -40, -38.4, HEAD_CENTRE - h / 2, HEAD_CENTRE + h / 2)
    lcd += box(-34.6, 34.6, FACE_Y + WALL + 0.05, -40, HEAD_CENTRE - 25, HEAD_CENTRE + 25)
    pir = box(-16, 16, PIR_BOARD_Y, PIR_BOARD_Y + 1.6, PIR_Z - 12, PIR_Z + 12)
    pir += ycyl(11.5, PIR_BOARD_Y - 15, PIR_BOARD_Y, 0, PIR_Z)
    pir += box(-14, 14, PIR_BOARD_Y + 1.6, PIR_BOARD_Y + 13, PIR_Z - 10, PIR_Z + 10)
    speaker = ycyl(SPEAKER_DIA / 2 - 0.3, -43.5, -28, 0, SPEAKER_Z)
    led = zcyl(NECK_R + 4, BODY_TOP + 2, BODY_TOP + 14) - zcyl(NECK_R + 0.05, BODY_TOP, BODY_TOP + 16)
    return {"Pi 5 + cooler": pi, "2.8in LCD": lcd, "PIR sensor": pir, "Speaker": speaker, "LED strip": led}


def vol(m):
    return abs(m.volume())


# ------------------------------- preview renderer -------------------------------
def render(parts, path, azim=-32, elev=14, size=(1000, 1100), title=None):
    a, e = math.radians(azim), math.radians(elev)
    R = np.array([[math.cos(a), -math.sin(a), 0],
                  [math.sin(a) * math.sin(e), math.cos(a) * math.sin(e), math.cos(e)],
                  [-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)]])
    # R maps world -> (screen x, screen up, towards... depth)
    allv = []
    data = []
    for man, colour in parts:
        mesh = man.to_mesh()
        v = np.asarray(mesh.vert_properties)[:, :3] @ R.T
        allv.append(v)
        data.append((v, np.asarray(mesh.tri_verts), np.array(colour, float)))
    pts = np.vstack(allv)
    lo, hi = pts.min(0), pts.max(0)
    W, H = size
    scale = min((W - 80) / (hi[0] - lo[0]), (H - 80) / (hi[1] - lo[1]))
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    zbuf = np.full((H, W), -1e18)
    img = np.zeros((H, W, 3))
    img[:] = (247, 243, 236)
    light = np.array([-0.35, 0.55, 0.76])
    light /= np.linalg.norm(light)
    for v, tris, colour in data:
        sx = (v[:, 0] - cx) * scale + W / 2
        sy = H / 2 - (v[:, 1] - cy) * scale
        depth = v[:, 2]
        for t in tris:
            p = v[t]
            n = np.cross(p[1] - p[0], p[2] - p[0])
            l = np.linalg.norm(n)
            if l < 1e-9:
                continue
            n /= l
            xs, ys, zs = sx[t], sy[t], depth[t]
            x0, x1 = max(int(xs.min()), 0), min(int(xs.max()) + 1, W - 1)
            y0, y1 = max(int(ys.min()), 0), min(int(ys.max()) + 1, H - 1)
            if x1 < x0 or y1 < y0:
                continue
            den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
            if abs(den) < 1e-9:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
            w0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
            w1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
            w2 = 1 - w0 - w1
            inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
            if not inside.any():
                continue
            d = w0 * zs[0] + w1 * zs[1] + w2 * zs[2]
            gxi, gyi = gx[inside], gy[inside]
            di = d[inside]
            mask = di > zbuf[gyi, gxi]
            if not mask.any():
                continue
            nv = n
            shade = 0.42 + 0.58 * max(0.0, abs(float(np.dot(nv, light))))
            zbuf[gyi[mask], gxi[mask]] = di[mask]
            img[gyi[mask], gxi[mask]] = np.clip(colour * shade, 0, 255)
    pic = Image.fromarray(img.astype(np.uint8))
    if title:
        ImageDraw.Draw(pic).text((24, 18), title, fill=(70, 55, 40))
    pic.save(path)


CREAM = (240, 232, 218)
CREAM2 = (226, 214, 196)
GLOW = (255, 176, 92)
GREY = (150, 150, 150)
GREEN = (60, 130, 90)
RED = (200, 50, 50)
BLACK = (40, 40, 44)
BLUE = (70, 110, 170)


def main():
    global SEG
    preview_only = "--fast" in sys.argv
    if preview_only:
        SEG = 56
    os.makedirs(os.path.join(HERE, "stl"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "preview"), exist_ok=True)

    body_front, body_back, cavity, base_screws = body_parts()
    base = base_part(cavity, base_screws)
    head_front, head_back = head_parts()
    core, ring = neck_parts()
    strap = strap_part()

    assembled = {
        "body_front": body_front, "body_back": body_back, "base": base,
        "head_front": head_front, "head_back": head_back, "neck_core": core, "neck_ring": ring,
    }
    strap_placed = []
    for sx in (-1, 1):
        # local: y along height, +z towards the LCD
        s = strap.rotate((90, 0, 0)).translate((sx * 30, -34 + 3 + 3.0 - 3, HEAD_CENTRE))
        strap_placed.append(s)

    # ---------- fit checks ----------
    print("\nFit checks (overlap should be about 0):")
    ok = True
    names = list(assembled)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            v = vol(assembled[a] ^ assembled[b])
            if v > 1.0:
                ok = False
                print(f"  PART CLASH {a} / {b}: {v:.1f} mm3")
    mocks = mock_parts()
    for mname, mock in mocks.items():
        for name, part in assembled.items():
            v = vol(mock ^ part)
            if v > 1.0:
                ok = False
                print(f"  CLASH {mname} / {name}: {v:.1f} mm3")
    for s_ in strap_placed:
        for other, part in (("2.8in LCD", mocks["2.8in LCD"]), ("head_front", head_front)):
            v = vol(s_ ^ part)
            if v > 1.0:
                ok = False
                print(f"  CLASH lcd strap / {other}: {v:.1f} mm3")
    print("  all clear" if ok else "  PROBLEMS FOUND")

    # ---------- export, laid out for printing ----------
    to_print = {
        "1_body_front": body_front.rotate((-90, 0, 0)),
        "2_body_back": body_back.rotate((90, 0, 0)),
        "3_base": base,
        "4_head_front": head_front.rotate((-90, 0, 0)),
        "5_head_back": head_back.rotate((90, 0, 0)),
        "6_neck_core": core,
        "7_neck_ring_TRANSLUCENT": ring,
        "8_lcd_strap_PRINT_2": strap,
    }
    print("\nPart                          size mm (x y z)          material  watertight")
    total = 0.0
    for name, part in to_print.items():
        lo, hi = part.bounding_box()[:3], part.bounding_box()[3:]
        part = part.translate((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
        mesh = part.to_mesh()
        tm = trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=True)
        tm.export(os.path.join(HERE, "stl", name + ".stl"))
        size = tuple(round(h - l, 1) for l, h in zip(lo, hi))
        cc = vol(part) / 1000
        qty = 2 if "PRINT_2" in name else 1
        total += cc * qty
        print(f"{name:30s}{str(size):26s}{cc:6.1f}cc  {tm.is_watertight}  genus={part.genus()}")
    print(f"\nPlastic: about {total:.0f} cc = {total * 1.27:.0f} g PETG if solid")

    # ---------- previews ----------
    if "--no-preview" in sys.argv:
        return
    print("\nRendering previews...")
    render([(body_front, CREAM), (body_back, CREAM2), (base, GREY), (head_front, CREAM), (head_back, CREAM2),
            (ring, GLOW), (mocks["2.8in LCD"], BLACK)],
           os.path.join(HERE, "preview", "assembled_front.png"), azim=-30, elev=12)
    render([(body_front, CREAM), (body_back, CREAM2), (base, GREY), (head_front, CREAM), (head_back, CREAM2),
            (ring, GLOW)],
           os.path.join(HERE, "preview", "assembled_back.png"), azim=150, elev=12)
    gap = 62
    render([(body_front.translate((0, -gap, 0)), CREAM), (body_back.translate((0, gap, 0)), CREAM2),
            (base.translate((0, 0, -55)), GREY), (head_front.translate((0, -gap, 95)), CREAM),
            (head_back.translate((0, gap, 95)), CREAM2), (core.translate((0, 0, 40)), BLUE),
            (ring.translate((0, 0, 62)), GLOW)],
           os.path.join(HERE, "preview", "exploded.png"), azim=-58, elev=16, size=(1200, 1200))
    # inside view: front halves removed, real components shown
    render([(body_back, CREAM2), (base, GREY), (head_back, CREAM2), (core, BLUE),
            (mocks["Pi 5 + cooler"], GREEN), (mocks["LED strip"], GLOW), (mocks["2.8in LCD"], BLACK),
            (mocks["PIR sensor"], RED), (mocks["Speaker"], GREY)],
           os.path.join(HERE, "preview", "inside.png"), azim=-20, elev=8)
    print("Done.")


if __name__ == "__main__":
    main()

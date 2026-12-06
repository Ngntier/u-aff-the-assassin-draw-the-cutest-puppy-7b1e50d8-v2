#!/usr/bin/env python3
"""Draw the Cutest Puppy (v2): a tiny chocolate dachshund puppy sitting in
a mint teacup, paws draped over the rim, big sparkling eyes and tongue out.

Stdlib only. Renders at 2x supersampling for smooth edges, then downsamples
to exactly 1024x1024 and writes a deterministic PNG to
$MAKEFUN_OUTPUT_DIR/entry.png (default /output).
"""

import math
import os
import struct
import zlib

W, H = 1024, 1024
SS = 2  # supersampling factor
SW, SH = W * SS, H * SS

buf = bytearray(SW * SH * 3)


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def set_px(x, y, color, alpha=1.0):
    """Blend color (r, g, b) onto supersampled pixel (x, y)."""
    if x < 0 or x >= SW or y < 0 or y >= SH:
        return
    i = (y * SW + x) * 3
    if alpha >= 1.0:
        buf[i] = color[0]
        buf[i + 1] = color[1]
        buf[i + 2] = color[2]
    else:
        a = alpha
        buf[i] = int(buf[i] * (1 - a) + color[0] * a)
        buf[i + 1] = int(buf[i + 1] * (1 - a) + color[1] * a)
        buf[i + 2] = int(buf[i + 2] * (1 - a) + color[2] * a)


def fill_ellipse(cx, cy, rx, ry, color, alpha=1.0):
    """Fill an ellipse in 1024-space coordinates."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    x0 = max(0, int(math.floor(cx - rx)))
    x1 = min(SW - 1, int(math.ceil(cx + rx)))
    y0 = max(0, int(math.floor(cy - ry)))
    y1 = min(SH - 1, int(math.ceil(cy + ry)))
    inv_rx2 = 1.0 / (rx * rx)
    inv_ry2 = 1.0 / (ry * ry)
    for y in range(y0, y1 + 1):
        dy = y - cy
        t = dy * dy * inv_ry2
        if t > 1.0:
            continue
        dx = rx * math.sqrt(1.0 - t)
        xa = max(x0, int(math.ceil(cx - dx)))
        xb = min(x1, int(math.floor(cx + dx)))
        for x in range(xa, xb + 1):
            set_px(x, y, color, alpha)


def fill_circle(cx, cy, r, color, alpha=1.0):
    fill_ellipse(cx, cy, r, r, color, alpha)


def fill_poly(pts, color, alpha=1.0):
    """Scanline-fill a polygon given in 1024-space coordinates."""
    pts = [(x * SS, y * SS) for x, y in pts]
    min_y = max(0, int(math.floor(min(p[1] for p in pts))))
    max_y = min(SH - 1, int(math.ceil(max(p[1] for p in pts))))
    n = len(pts)
    for y in range(min_y, max_y + 1):
        xs = []
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                t = (y - y1) / (y2 - y1)
                xs.append(x1 + t * (x2 - x1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            xa = max(0, int(math.ceil(xs[i])))
            xb = min(SW - 1, int(math.floor(xs[i + 1])))
            for x in range(xa, xb + 1):
                set_px(x, y, color, alpha)


def dot_line(x1, y1, x2, y2, r, color, alpha=1.0, step=1.5):
    """Thick line drawn as a chain of filled circles (round caps)."""
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy)
    n = max(1, int(dist / step))
    for i in range(n + 1):
        t = i / n
        fill_circle(x1 + dx * t, y1 + dy * t, r, color, alpha)


def arc_line(cx, cy, rx, ry, a0, a1, r, color, alpha=1.0):
    """Thick elliptical arc (angles in radians)."""
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev is not None:
            dot_line(prev[0], prev[1], p[0], p[1], r, color, alpha)
        prev = p


def heart(cx, cy, s, color, alpha=1.0):
    """Small heart centred at (cx, cy) with size s."""
    fill_circle(cx - s * 0.32, cy - s * 0.18, s * 0.36, color, alpha)
    fill_circle(cx + s * 0.32, cy - s * 0.18, s * 0.36, color, alpha)
    fill_poly([(cx - s * 0.62, cy - s * 0.05),
               (cx + s * 0.62, cy - s * 0.05),
               (cx, cy + s * 0.75)], color, alpha)


def sparkle(cx, cy, s, color, alpha=1.0):
    fill_poly([(cx, cy - s), (cx + s * 0.22, cy - s * 0.22),
               (cx + s, cy), (cx + s * 0.22, cy + s * 0.22),
               (cx, cy + s), (cx - s * 0.22, cy + s * 0.22),
               (cx - s, cy), (cx - s * 0.22, cy - s * 0.22)], color, alpha)


def daisy(cx, cy, s):
    """Small white daisy with a yellow centre."""
    for k in range(6):
        a = k * math.pi / 3
        fill_ellipse(cx + math.cos(a) * s * 0.62, cy + math.sin(a) * s * 0.62,
                     s * 0.42, s * 0.42, (255, 255, 255))
    fill_circle(cx, cy, s * 0.42, (255, 205, 92))
    fill_circle(cx - s * 0.1, cy - s * 0.12, s * 0.14, (255, 232, 160))


# ---------------------------------------------------------------- palette
CREAM_TOP = (255, 247, 234)
CREAM_BOT = (255, 229, 214)
TABLE = (239, 207, 166)
TABLE_LINE = (214, 178, 132)
MINT = (183, 226, 206)
MINT_DARK = (150, 205, 180)
MINT_PALE = (234, 247, 239)
SAUCER = (217, 239, 226)
TEA = (192, 138, 82)
TEA_LIGHT = (214, 164, 104)
FUR = (138, 90, 51)
FUR_DARK = (107, 68, 35)
TAN = (217, 160, 102)
TAN_LIGHT = (232, 186, 138)
PINK = (242, 139, 160)
NOSE = (217, 106, 126)
TONGUE = (244, 154, 168)
DARK = (58, 38, 24)
WHITE = (255, 255, 255)


def draw_background():
    # vertical cream gradient on the wall
    for y in range(SH):
        t = y / SH
        r = int(CREAM_TOP[0] * (1 - t) + CREAM_BOT[0] * t)
        g = int(CREAM_TOP[1] * (1 - t) + CREAM_BOT[1] * t)
        b = int(CREAM_TOP[2] * (1 - t) + CREAM_BOT[2] * t)
        i = y * SW * 3
        for x in range(SW):
            buf[i] = r
            buf[i + 1] = g
            buf[i + 2] = b
            i += 3
    # soft sun glow, top left
    fill_circle(170, 150, 250, (255, 244, 200), 0.35)
    fill_circle(170, 150, 150, (255, 250, 220), 0.30)
    # dreamy bokeh dots
    for (x, y, r, c, a) in [
            (880, 140, 72, (255, 255, 255), 0.30),
            (820, 300, 50, (255, 200, 205), 0.28),
            (120, 420, 62, (255, 255, 255), 0.26),
            (950, 480, 46, (255, 214, 180), 0.26),
            (210, 560, 40, (255, 255, 255), 0.22),
            (905, 620, 34, (255, 200, 205), 0.24)]:
        fill_circle(x, y, r, c, a)
    # tabletop
    for y in range(int(800 * SS), SH):
        i = y * SW * 3
        for x in range(SW):
            buf[i] = TABLE[0]
            buf[i + 1] = TABLE[1]
            buf[i + 2] = TABLE[2]
            i += 3
    # table plank lines
    for y in (880, 962):
        for x in range(SW):
            set_px(x, int(y * SS), TABLE_LINE, 0.35)
    # soft shadow under the saucer
    fill_ellipse(512, 884, 385, 46, (120, 80, 40), 0.12)


def draw_saucer():
    fill_ellipse(512, 838, 360, 72, MINT_DARK)
    fill_ellipse(512, 834, 348, 68, SAUCER)
    fill_ellipse(512, 830, 302, 56, MINT)


def draw_cup_body():
    # handle (right side), drawn before the body so its ends tuck behind
    arc_line(768, 712, 66, 78, -1.25, 1.25, 15, MINT_DARK)
    arc_line(768, 712, 66, 78, -1.25, 1.25, 10, MINT)
    # body: tapered sides + rounded bottom
    pts = []
    for k in range(21):
        t = k / 20.0
        y = 600 + 200 * t
        x = 262 + 68 * (t ** 1.15)
        pts.append((x, y))
    for k in range(21):
        a = math.pi + k * math.pi / 20.0
        pts.append((512 + 182 * math.cos(a), 800 + 46 * math.sin(a)))
    for k in range(20, -1, -1):
        t = k / 20.0
        y = 600 + 200 * t
        x = 762 - 68 * (t ** 1.15)
        pts.append((x, y))
    fill_poly(pts, MINT)
    # polka dots on the cup
    for (x, y, r) in [(400, 690, 13), (560, 660, 11), (660, 720, 13),
                      (470, 745, 12), (610, 750, 10), (350, 745, 10),
                      (690, 660, 9), (520, 700, 9)]:
        fill_circle(x, y, r, WHITE, 0.75)
    # little pink heart on the cup front
    heart(512, 742, 26, PINK)


def draw_cup_rim():
    # rim + tea surface
    fill_ellipse(512, 600, 264, 54, MINT_PALE)
    fill_ellipse(512, 600, 238, 43, TEA)
    arc_line(512, 598, 150, 26, 0.35, 2.5, 5, TEA_LIGHT, 0.8)


def draw_puppy():
    # ---- floppy ears (behind the head) ----
    fill_poly([(388, 330), (330, 420), (318, 520), (348, 606),
               (398, 612), (424, 520), (432, 420), (424, 348)], FUR_DARK)
    fill_poly([(636, 330), (694, 420), (706, 520), (676, 606),
               (626, 612), (600, 520), (592, 420), (600, 348)], FUR_DARK)
    fill_poly([(392, 380), (356, 470), (356, 540), (388, 576),
               (408, 500), (412, 420)], (140, 92, 52))
    fill_poly([(632, 380), (668, 470), (668, 540), (636, 576),
               (616, 500), (612, 420)], (140, 92, 52))
    # round off the ear tips
    fill_circle(366, 596, 32, FUR_DARK)
    fill_circle(658, 596, 32, FUR_DARK)
    # tiny pink bow on the left ear
    fill_poly([(398, 340), (368, 316), (368, 364)], PINK)
    fill_poly([(398, 340), (428, 316), (428, 364)], PINK)
    fill_circle(398, 340, 9, NOSE)

    # ---- head ----
    fill_ellipse(512, 445, 158, 145, FUR)
    # forehead tuft
    fill_poly([(482, 312), (494, 282), (506, 310)], FUR)
    fill_poly([(506, 306), (518, 276), (530, 306)], FUR)
    fill_poly([(530, 310), (544, 284), (552, 314)], FUR)
    # small tan blaze on the forehead
    fill_ellipse(512, 342, 30, 40, TAN, 0.95)
    fill_ellipse(512, 342, 18, 26, TAN_LIGHT, 0.9)

    # ---- eyes: huge, sparkling ----
    for ex in (448, 576):
        fill_ellipse(ex, 430, 57, 63, DARK)            # outline
        fill_ellipse(ex, 430, 52, 58, WHITE)           # white
        fill_circle(ex, 436, 31, (74, 44, 20))         # iris
        fill_circle(ex, 438, 16, (26, 15, 8))          # pupil
        fill_circle(ex - 11, 420, 11, WHITE)           # big sparkle
        fill_circle(ex + 12, 450, 5, WHITE)            # small sparkle
    # eyebrows
    arc_line(448, 356, 34, 16, math.pi * 1.15, math.pi * 1.85, 5, FUR_DARK)
    arc_line(576, 356, 34, 16, math.pi * 1.15, math.pi * 1.85, 5, FUR_DARK)

    # ---- muzzle, nose, mouth, tongue ----
    fill_ellipse(512, 520, 80, 56, TAN)
    fill_ellipse(512, 534, 58, 38, TAN_LIGHT)
    # nose
    fill_ellipse(512, 490, 37, 25, NOSE)
    fill_ellipse(512, 482, 14, 8, (255, 255, 255), 0.55)
    fill_circle(496, 494, 4, (120, 50, 60))
    fill_circle(528, 494, 4, (120, 50, 60))
    # mouth: philtrum + two little curves
    dot_line(512, 512, 512, 528, 3, DARK)
    arc_line(488, 528, 24, 14, 0.15, math.pi * 0.85, 3, DARK)
    arc_line(536, 528, 24, 14, math.pi * 0.15, math.pi * 0.85, 3, DARK)
    # tongue sticking out
    fill_ellipse(512, 566, 27, 30, TONGUE)
    dot_line(512, 548, 512, 588, 2, (200, 110, 130))

    # ---- blush + whisker dots ----
    fill_ellipse(390, 506, 30, 18, (245, 163, 163), 0.6)
    fill_ellipse(634, 506, 30, 18, (245, 163, 163), 0.6)
    for (x, y) in [(452, 512), (446, 528), (458, 538),
                   (572, 512), (578, 528), (566, 538)]:
        fill_circle(x, y, 2.5, DARK, 0.5)


def draw_paws():
    for px in (398, 626):
        fill_ellipse(px, 614, 48, 30, FUR_DARK)   # outline
        fill_ellipse(px, 610, 44, 27, TAN)        # paw
        dot_line(px - 14, 596, px - 14, 622, 2, (160, 110, 66))
        dot_line(px + 14, 596, px + 14, 622, 2, (160, 110, 66))


def draw_steam():
    # steam rises from the tea behind the puppy's head, so it is drawn
    # before the puppy and peeks out at the sides
    for base_x, drift in ((428, -30), (596, 28)):
        for k in range(26):
            t = k / 25.0
            y = 566 - 190 * t
            x = base_x + drift * t + 16 * math.sin(t * 7.0)
            r = 15 - 7 * t
            fill_circle(x, y, r, WHITE, 0.26 * (1 - t * 0.6))


def draw_decor():
    # floating hearts
    heart(252, 296, 20, PINK, 0.9)
    heart(792, 258, 16, PINK, 0.85)
    heart(862, 520, 14, PINK, 0.8)
    # sparkles
    sparkle(300, 196, 16, (255, 214, 120))
    sparkle(730, 176, 13, (255, 214, 120))
    sparkle(884, 380, 12, (255, 214, 120))
    sparkle(160, 640, 11, (255, 214, 120))
    # daisies on the table
    daisy(182, 922, 22)
    daisy(852, 934, 20)
    daisy(908, 902, 14)


def downsample_png():
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            n = SS * SS
            raw.append(r // n)
            raw.append(g // n)
            raw.append(b // n)
    return raw


def write_png(path, raw):
    def chunk(ctype, data):
        c = struct.pack(">I", len(data)) + ctype + data
        return c + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw_background()
    draw_cup_body()
    draw_saucer()      # saucer overlaps the cup's lower body: cup sits in it
    draw_cup_rim()
    draw_steam()       # behind the puppy's head
    draw_puppy()
    draw_paws()
    draw_decor()
    raw = downsample_png()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    size = write_png(os.path.join(out_dir, "entry.png"), raw)
    print("wrote entry.png:", size, "bytes")


if __name__ == "__main__":
    main()

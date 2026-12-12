"""The Fridge at 3 A.M.: spa night in a watermelon hot tub.

Pure-stdlib PNG rasterizer (zlib + struct). Draws at 2x and box-downsamples
to a deterministic 1024x1024 entry.png. No third-party packages.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor
DW, DH = W * SS, H * SS

# palette
INK = (24, 32, 54)
WALL_D = (18, 32, 62)
WALL_L = (43, 79, 125)
GLOW = (70, 108, 145)
GLOW2 = (96, 132, 160)
SHELF = (188, 217, 232)
SHELF_D = (120, 160, 190)
CREAM = (255, 248, 230)
WHITE = (255, 255, 255)
RIND_D = (20, 110, 62)
RIND_L = (52, 168, 92)
FLESH = (240, 72, 92)
FLESH_L = (255, 118, 135)
BATH = (255, 170, 185)
BUBBLE = (255, 244, 248)
BUBBLE_D = (215, 235, 245)
STRAW = (232, 48, 70)
LEAF = (44, 160, 80)
CHEESE = (250, 196, 64)
CHEESE_D = (222, 158, 40)
MILK_BLUE = (64, 140, 220)
LAMP = (255, 214, 110)
PINK = (255, 150, 175)


class Canvas:
    def __init__(self):
        self.px = bytearray(DW * DH * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= DH:
            return
        x0 = max(0, int(x0))
        x1 = min(DW - 1, int(x1))
        if x1 < x0:
            return
        i = (y * DW + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def fill_gradient(self, top, bottom):
        for y in range(DH):
            t = y / (DH - 1)
            c = tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self._span(y, 0, DW - 1, c)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(y, x0 * SS, x1 * SS, color)

    def ellipse(self, cx, cy, rx, ry, color, outline=None, ow=4):
        if outline:
            self.ellipse(cx, cy, rx + ow, ry + ow, outline)
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            dy = (yy / SS - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self._span(yy, (cx - dx) * SS, (cx + dx) * SS, color)

    def circle(self, cx, cy, r, color, outline=None, ow=4):
        self.ellipse(cx, cy, r, r, color, outline, ow)

    def half_ellipse_down(self, cx, cy, rx, ry, color):
        """Bottom half of an ellipse (a bowl), flat edge at cy."""
        for yy in range(int(cy * SS), int((cy + ry) * SS) + 1):
            dy = (yy / SS - cy) / ry
            if dy > 1:
                continue
            dx = rx * math.sqrt(max(0.0, 1 - dy * dy))
            self._span(yy, (cx - dx) * SS, (cx + dx) * SS, color)

    def polygon(self, pts, color, outline=None, ow=5):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = yy / SS
            xs = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, xs[i] * SS, xs[i + 1] * SS, color)
        if outline:
            for i in range(len(pts)):
                self.line(pts[i], pts[(i + 1) % len(pts)], ow, outline)

    def line(self, a, b, width, color):
        dist = math.hypot(b[0] - a[0], b[1] - a[1])
        steps = max(2, int(dist * 2))
        for i in range(steps + 1):
            t = i / steps
            self.circle(a[0] + (b[0] - a[0]) * t,
                        a[1] + (b[1] - a[1]) * t, width / 2, color)

    def arc(self, cx, cy, r, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) * r / 3))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a),
                        width / 2, color)

    def rrect(self, x0, y0, x1, y1, r, color, outline=None, ow=4):
        if outline:
            self.rrect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, r + ow, outline)
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color)

    def downsample(self):
        out = bytearray(W * H * 3)
        for y in range(H):
            for x in range(W):
                i = ((2 * y) * DW + 2 * x) * 3
                j = (y * W + x) * 3
                for c in range(3):
                    out[j + c] = (self.px[i + c] + self.px[i + 3 + c] +
                                  self.px[i + DW * 3 + c] +
                                  self.px[i + DW * 3 + 3 + c] + 2) // 4
        return bytes(out)


def face(cv, cx, cy, s=1.0, closed=False, mouth="smile"):
    """Simple readable face centred at (cx, cy)."""
    for dx in (-26, 26):
        if closed:
            cv.arc(cx + dx * s, cy - 4 * s, 13 * s, 0.15 * math.pi,
                   0.85 * math.pi, 6 * s, INK)
        else:
            cv.circle(cx + dx * s, cy, 8 * s, INK)
            cv.circle(cx + dx * s + 3 * s, cy - 3 * s, 3 * s, WHITE)
    cv.ellipse(cx - 48 * s, cy + 22 * s, 14 * s, 9 * s, PINK)
    cv.ellipse(cx + 48 * s, cy + 22 * s, 14 * s, 9 * s, PINK)
    if mouth == "smile":
        cv.arc(cx, cy + 12 * s, 20 * s, 0.15 * math.pi, 0.85 * math.pi,
               6 * s, INK)
    elif mouth == "o":
        cv.circle(cx, cy + 28 * s, 10 * s, INK)


def strawberry(cv, cx, cy, s=1.0, cucumber=False, towel=False):
    # teardrop body: wide top ellipse + pointed bottom polygon
    body = [(cx - 62 * s, cy - 30 * s), (cx + 62 * s, cy - 30 * s),
            (cx + 30 * s, cy + 78 * s), (cx, cy + 108 * s),
            (cx - 30 * s, cy + 78 * s)]
    cv.polygon(body, STRAW, INK, 5)
    cv.ellipse(cx, cy - 28 * s, 62 * s, 48 * s, STRAW, INK, 5)
    cv.rect(cx - 60 * s, cy - 34 * s, cx + 60 * s, cy - 20 * s, STRAW)
    # seeds
    for dx, dy in ((-38, 6), (0, 22), (38, 6), (-20, 48), (20, 48), (0, 74)):
        cv.ellipse(cx + dx * s, cy + dy * s, 5 * s, 8 * s, (255, 220, 160))
    # leafy top
    for ang in (-0.9, -0.45, 0.0, 0.45, 0.9):
        tip = (cx + 66 * s * math.sin(ang), cy - 78 * s - 26 * s * math.cos(ang))
        cv.polygon([(cx - 16 * s, cy - 62 * s), (cx + 16 * s, cy - 62 * s), tip],
                   LEAF, INK, 4)
    cv.line((cx, cy - 70 * s), (cx + 10 * s, cy - 108 * s), 8 * s, LEAF)
    if towel:
        cv.ellipse(cx, cy - 58 * s, 58 * s, 30 * s, WHITE, INK, 4)
        cv.circle(cx + 34 * s, cy - 88 * s, 22 * s, WHITE, INK, 4)
        cv.arc(cx, cy - 52 * s, 52 * s, 0.1 * math.pi, 0.9 * math.pi, 5 * s,
               BUBBLE_D)
    if cucumber:
        for dx in (-27, 27):
            cv.circle(cx + dx * s, cy - 6 * s, 21 * s, (190, 235, 180), LEAF, 6)
            cv.circle(cx + dx * s, cy - 6 * s, 7 * s, (225, 248, 210))
        cv.arc(cx, cy + 18 * s, 20 * s, 0.15 * math.pi, 0.85 * math.pi,
               6 * s, INK)
        cv.ellipse(cx - 50 * s, cy + 24 * s, 14 * s, 9 * s, PINK)
        cv.ellipse(cx + 50 * s, cy + 24 * s, 14 * s, 9 * s, PINK)
    else:
        face(cv, cx, cy - 2 * s, s, closed=True)


def draw():
    cv = Canvas()
    cv.fill_gradient(WALL_D, (26, 48, 84))
    # fridge back wall + light glow
    cv.rrect(56, 44, 968, 946, 36, WALL_L)
    cv.ellipse(512, 430, 440, 360, GLOW)
    cv.ellipse(512, 400, 330, 280, GLOW2)
    # side walls
    cv.polygon([(56, 44), (130, 110), (130, 880), (56, 946)], (32, 60, 100))
    cv.polygon([(968, 44), (894, 110), (894, 880), (968, 946)], (32, 60, 100))
    # lamp
    cv.rrect(446, 58, 578, 100, 20, LAMP, INK, 4)
    cv.polygon([(470, 100), (554, 100), (700, 330), (324, 330)],
               (255, 226, 150))
    cv.ellipse(512, 430, 440, 360, GLOW)  # soften beam back into glow
    cv.ellipse(512, 400, 330, 280, GLOW2)
    cv.polygon([(472, 100), (552, 100), (660, 320), (364, 320)],
               (116, 146, 168))  # visible light beam under the lamp
    cv.rrect(446, 58, 578, 100, 20, LAMP, INK, 4)

    # ---- top shelf residents (asleep / watching) ----
    # jam jar
    cv.rrect(150, 196, 238, 302, 16, (214, 64, 84), INK, 4)
    cv.rrect(142, 172, 246, 200, 10, (250, 196, 64), INK, 4)
    face(cv, 194, 240, 0.62, closed=True, mouth="o")
    # pickle jar
    cv.rrect(262, 168, 352, 302, 16, (190, 230, 220), INK, 4)
    for px in (286, 310, 334):
        cv.ellipse(px, 238, 13, 52, (86, 160, 80))
    cv.rrect(254, 144, 360, 172, 10, (120, 180, 200), INK, 4)
    face(cv, 307, 228, 0.58, closed=True)
    # eggs in a bowl, dozing
    cv.half_ellipse_down(700, 268, 92, 40, MILK_BLUE)
    for ex, ey in ((648, 232), (700, 218), (752, 232)):
        cv.ellipse(ex, ey, 34, 42, CREAM, INK, 4)
        face(cv, ex, ey + 2, 0.42, closed=True)
    # clock showing 3:00
    cv.circle(856, 196, 66, CREAM, (214, 64, 84), 12)
    for k in range(12):
        a = k * math.pi / 6
        cv.circle(856 + 50 * math.sin(a), 196 - 50 * math.cos(a), 4, INK)
    cv.line((856, 196), (856, 158), 9, INK)          # minute hand up
    cv.line((856, 196), (892, 196), 11, INK)         # hour hand at 3
    cv.circle(856, 196, 8, (214, 64, 84))
    # Zzz over the jam jar
    for zx, zy, zs in ((212, 138, 10), (242, 108, 14), (278, 74, 18)):
        cv.line((zx - zs, zy - zs), (zx + zs, zy - zs), 7, BUBBLE_D)
        cv.line((zx + zs, zy - zs), (zx - zs, zy + zs), 7, BUBBLE_D)
        cv.line((zx - zs, zy + zs), (zx + zs, zy + zs), 7, BUBBLE_D)
    # top shelf slab
    cv.rrect(96, 302, 928, 330, 10, SHELF, SHELF_D, 3)
    cv.rect(96, 322, 928, 330, SHELF_D)

    # ---- milk carton pouring the bubble bath ----
    cv.rrect(92, 700, 286, 726, 10, SHELF, SHELF_D, 3)  # its little shelf
    carton = [(118, 470), (196, 404), (268, 452), (252, 700), (132, 700)]
    cv.polygon(carton, WHITE, INK, 5)
    cv.polygon([(118, 470), (196, 404), (268, 452), (196, 496)], (225, 240, 250),
               INK, 4)
    cv.polygon([(126, 560), (258, 560), (252, 648), (132, 648)], MILK_BLUE)
    face(cv, 192, 520, 0.72)
    # arm raised, tipping the carton
    cv.line((140, 600), (96, 540), 15, INK)
    cv.circle(94, 536, 13, WHITE, INK, 4)
    # milk stream arcing down into the tub, with droplets
    pts = [(264, 464), (288, 518), (300, 574), (306, 628)]
    for i in range(len(pts) - 1):
        cv.line(pts[i], pts[i + 1], 13, (240, 250, 255))
    for dx, dy, dr in ((282, 492, 7), (306, 546, 6), (292, 604, 7)):
        cv.circle(dx, dy, dr, (240, 250, 255))
    cv.circle(308, 640, 18, WHITE)

    # ---- watermelon hot tub ----
    cv.half_ellipse_down(512, 648, 368, 252, RIND_D)
    cv.half_ellipse_down(512, 648, 344, 232, RIND_L)
    cv.half_ellipse_down(512, 648, 318, 212, (245, 250, 235))
    cv.half_ellipse_down(512, 648, 292, 192, FLESH)
    # seeds on the flesh
    for sx, sy in ((330, 730), (440, 790), (512, 730), (590, 790), (694, 730),
                   (400, 690), (624, 690)):
        cv.ellipse(sx, sy, 8, 13, INK)

    # ---- strawberries soaking (drawn before the bath surface so their
    # lower halves are submerged, not standing in the tub) ----
    strawberry(cv, 356, 542, 0.95)
    strawberry(cv, 512, 518, 1.12, cucumber=True)
    strawberry(cv, 668, 542, 0.95, towel=True)

    # bath surface over the strawberries' lower halves
    cv.ellipse(512, 648, 330, 68, BATH, INK, 4)
    cv.ellipse(512, 642, 300, 54, (255, 196, 208))
    # left strawberry's drink
    cv.polygon([(262, 600), (306, 600), (298, 652), (270, 652)], LAMP, INK, 4)
    cv.line((292, 600), (330, 548), 8, (214, 64, 84))
    cv.circle(266, 596, 17, (250, 220, 90), INK, 4)  # lemon slice
    cv.circle(266, 596, 10, (255, 244, 170))

    # rubber duck floating by
    cv.ellipse(786, 640, 52, 34, (255, 214, 64), INK, 4)
    cv.circle(820, 606, 30, (255, 214, 64), INK, 4)
    cv.polygon([(844, 600), (884, 612), (844, 624)], (245, 140, 40), INK, 4)
    cv.circle(828, 600, 6, INK)
    cv.arc(782, 636, 26, 0.1 * math.pi, 0.9 * math.pi, 5, CHEESE_D)

    # bubbles everywhere on the surface
    bubbles = [(238, 646, 30), (300, 668, 22), (356, 642, 34), (420, 664, 24),
               (478, 646, 30), (548, 668, 22), (606, 644, 32), (668, 666, 24),
               (724, 648, 28), (800, 672, 20), (512, 682, 26), (392, 690, 18),
               (632, 690, 18), (286, 622, 16), (716, 618, 15), (452, 620, 14)]
    for bx, by, br in bubbles:
        cv.circle(bx, by, br, BUBBLE, BUBBLE_D, 3)
        cv.circle(bx - br // 3, by - br // 3, max(4, br // 4), WHITE)

    # steam curls
    for sx in (356, 512, 668):
        cv.arc(sx - 16, 428, 26, -0.4 * math.pi, 0.7 * math.pi, 9, BUBBLE_D)
        cv.arc(sx + 18, 386, 22, 0.3 * math.pi, 1.4 * math.pi, 9, BUBBLE_D)

    # ---- cheese wedge lounging with sunglasses on a spa cushion ----
    cv.rrect(796, 840, 966, 890, 16, PINK, INK, 4)
    cv.line((812, 865), (950, 865), 5, (235, 120, 155))
    cheese = [(800, 844), (960, 844), (960, 684)]
    cv.polygon(cheese, CHEESE, INK, 5)
    for hx, hy, hr in ((900, 800, 16), (934, 742, 11), (862, 826, 9)):
        cv.circle(hx, hy, hr, CHEESE_D)
    cv.rrect(896, 748, 926, 772, 8, INK)   # sunglasses, inside the wedge
    cv.rrect(932, 748, 958, 772, 8, INK)
    cv.line((926, 758), (932, 758), 6, INK)
    cv.arc(927, 776, 15, 0.15 * math.pi, 0.85 * math.pi, 6, INK)
    cv.line((936, 844), (966, 874), 13, INK)  # leg kicked out
    cv.ellipse(972, 880, 16, 9, INK)

    # ice-cube attendant holding a folded towel
    cv.rrect(96, 780, 176, 864, 18, (205, 238, 250), INK, 4)
    face(cv, 136, 816, 0.55)
    cv.line((168, 812), (204, 786), 11, INK)  # arm holding the towel up
    cv.rrect(168, 742, 254, 784, 12, PINK, INK, 4)
    cv.line((178, 763), (244, 763), 5, (235, 120, 155))

    # sparkles
    for sx, sy in ((180, 380), (850, 420), (770, 520), (610, 400)):
        cv.line((sx - 16, sy), (sx + 16, sy), 6, LAMP)
        cv.line((sx, sy - 16), (sx, sy + 16), 6, LAMP)

    # bottom shelf the tub sits on + drawer below
    cv.rrect(76, 888, 948, 918, 10, SHELF, SHELF_D, 3)
    cv.rect(76, 908, 948, 918, SHELF_D)
    cv.rrect(330, 932, 694, 952, 10, SHELF_D)
    # water droplets on the shelf
    for dx, dy in ((300, 900), (720, 902), (512, 904)):
        cv.ellipse(dx, dy, 16, 6, BUBBLE_D)
    return cv


def write_png(path, raw):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    stride = W * 3
    scan = b"".join(b"\x00" + raw[y * stride:(y + 1) * stride]
                    for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(scan, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)


def main():
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, "entry.png")
    write_png(path, draw().downsample())
    print(path)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Builds the SVG graphics of the GitHub profile README in the style of jorven.de.

    pip install fonttools brotli uharfbuzz
    python3 tools/build.py

Everything it needs is in tools/: the fonts of jorven.de (fonts/), the signature (signature.txt)
and the Watertrade valley that draws the contour lines in the hero (valley.min.json).
It writes to assets/. All text is turned into outlines, so the images look the same everywhere
and GitHub does not have to load any font.

Texts and numbers are at the top of this file. They follow jorven.de; when the site changes, change them here.
"""
import base64
import io
import json
import math
import re
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
OUT = ROOT / "assets"
W = 800  # design width; the README is at most 830 px wide on GitHub

# Colours of jorven.de
INK, CARD, DEEP, LINE = "#0f110d", "#191c15", "#12140f", "#2b3024"
LIME, PAPER, MUTE, SOFT = "#d7ff3c", "#efeee6", "#8d927f", "#c8cabd"
LIGHT_TEXT, LIGHT_MUTE, LIGHT_LINE = "#0f110d", "#57606a", "#d0d7de"

HERO = dict(
    left="Abitur student in Berlin",
    right="Browser games and tools",
    lines=["I build games you can play in the", "browser. Nothing to install."],
    button="jorven.de",
)

FEATURED = [
    dict(slug="poly-battle", motif="poly", kicker="Strategy game, low-poly 3D", no="01", title="Poly Battle",
         text="Turn-based conquest on a map of hexagons. Found cities, research technologies and take the whole map, "
              "against the AI, with friends on one device, or online with a link.",
         nums=[("12", "tribes"), ("25", "units"), ("45", "technologies"), ("13", "campaign missions")],
         hard="the 3D models",
         why="There are no model files. Every unit, building and tree is put together in code from simple "
             "Three.js shapes with shared materials and flat shading, so it still runs on a phone.",
         play="Play"),
    dict(slug="hafenmeister", motif="harbour", kicker="Cosy building game, 3D", no="02", title="Hafenmeister",
         text="Start with a small jetty on a lake behind the dunes and build it up, stage by stage, into a seaport "
              "on the Baltic. Give the boats a berth and collect the mooring fee.",
         nums=[("15", "coasts"), ("68", "boat stories"), ("5", "minutes per game day")],
         hard="the rendering",
         why="A full harbour has more than 100 boats, and drawing each one alone cost about 1,800 draw calls on a "
             "phone. Now boats switch between three levels of detail, and moored boats far away share just two calls.",
         play="Play"),
    dict(slug="soundtrail", motif="sound", kicker="Listening stats, beta", no="03", title="Soundtrail",
         text="Connect stats.fm, Last.fm or ListenBrainz, or import your Spotify history. You see your top artists, "
              "tracks, albums and genres, and when you listen. Built on Listening Stats by Xndr.",
         nums=[("4", "data sources")],
         hard="making the APIs work together",
         why="Every source gets the same few questions. If one can't answer, that part is left out and incomplete "
             "data is marked. Last.fm even reports its rate limit inside a normal 200 response.",
         play="Open"),
]

HEADS = [
    dict(slug="featured", title="Featured", spoken="the three I'm proudest of", button="All repositories"),
    dict(slug="more", title="More projects", spoken="smaller things I built", button="jorven.de"),
]

FOOT = dict(text="Found a bug in one of the games, or want to play Poly Battle online? Send me an e-mail.",
            buttons=["jorven@toern.org", "jorven.de"], left="Jorven, Berlin, 2026", right="jorven.de")


# ---------- text as outlines ----------
class Face:
    """One font at fixed axis values. Shapes with HarfBuzz (kerning), draws with fontTools."""

    def __init__(self, key, file, **axes):
        self.key = key
        tt = TTFont(TOOLS / "fonts" / file)
        if "fvar" in tt:
            tt = instancer.instantiateVariableFont(tt, axes)
        tt.flavor = None
        buf = io.BytesIO()
        tt.save(buf)
        self.tt = TTFont(io.BytesIO(buf.getvalue()))
        self.upm = self.tt["head"].unitsPerEm
        self.gs = self.tt.getGlyphSet()
        self.order = self.tt.getGlyphOrder()
        self.hb = hb.Font(hb.Face(buf.getvalue()))

    def _shape(self, s):
        b = hb.Buffer()
        b.add_str(s)
        b.guess_segment_properties()
        hb.shape(self.hb, b, {"kern": True, "liga": True})
        return b.glyph_infos, b.glyph_positions

    def width(self, s, size, track=0.0):
        _, pos = self._shape(s)
        return (sum(p.x_advance for p in pos) / self.upm + track * len(s)) * size

    def glyph(self, gid):
        """Id of the glyph outline in font units; the outline goes into the defs of the current image."""
        gid_name = f"{self.key}{gid}"
        if gid_name not in USED:
            pen = SVGPathPen(self.gs, ntos=lambda v: str(round(v)))
            self.gs[self.order[gid]].draw(pen)
            USED[gid_name] = pen.getCommands()
        return gid_name

    def uses(self, s, x, y, size, track=0.0):
        """The glyphs of s as <use> elements, baseline at y. track: extra space per character in em."""
        infos, pos = self._shape(s)
        k = size / self.upm
        out, cx = [], 0
        for i, p in zip(infos, pos):
            gid = self.glyph(i.codepoint)
            if USED[gid]:
                ox, oy = cx + p.x_offset, p.y_offset
                out.append(f'<use href="#{gid}" x="{round(ox)}"' + (f' y="{round(oy)}"' if oy else "") + "/>")
            cx += p.x_advance + track * self.upm
        return f'<g transform="translate({x:.1f} {y:.1f}) scale({k:.5f} {-k:.5f})">{"".join(out)}</g>'


USED = {}  # glyph outlines used by the image that is being built

DISPLAY = Face("d", "mona.woff2", wdth=75, wght=900)
SERIF = Face("s", "serif-italic.woff2")
INTER = {w: Face(f"i{w // 100}g", "inter-tight.woff2", wght=w) for w in (400, 500, 600, 700)}
TRACK_D = -0.015  # letter-spacing of .d on jorven.de


def text(s, x, y, size, fill, face=None, anchor="start", track=0.0, extra=""):
    face = face or INTER[400]
    if anchor != "start":
        w = face.width(s, size, track)
        x -= w if anchor == "end" else w / 2
    return f'<g fill="{fill}"{extra}>{face.uses(s, x, y, size, track)}</g>'


def wrap(s, face, size, width):
    lines, cur = [], ""
    for word in s.split():
        t = (cur + " " + word).strip()
        if cur and face.width(t, size) > width:
            lines.append(cur)
            cur = word
        else:
            cur = t
    return lines + [cur]


def arrow(x, y, size, color, sw=1.7):
    """The arrow to the top right (↗), drawn as lines. x, y: lower left corner."""
    a = size * .38
    return (f'<path d="M{x:.1f} {y:.1f}L{x + size:.1f} {y - size:.1f}M{x + a:.1f} {y - size:.1f}H{x + size:.1f}V{y - size + (size - a):.1f}" '
            f'fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"/>')


def pill(x, y, label, kind, h=34, size=14, right=False):
    """Pill button like on jorven.de. kind: lime, ink or a colour for an outline. y is the top edge.
    Returns (svg, width); with right=True, x is the right edge."""
    f = INTER[700]
    tw = f.width(label, size)
    w = tw + 18 + 8 + size * .55 + 18
    if right:
        x -= w
    if kind == "lime":
        bg, col = f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" rx="{h / 2}" fill="{LIME}"/>', INK
    elif kind == "ink":
        bg, col = f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" rx="{h / 2}" fill="{INK}"/>', LIME
    else:
        col = kind
        bg = f'<rect x="{x + .75:.1f}" y="{y + .75}" width="{w - 1.5:.1f}" height="{h - 1.5}" rx="{(h - 1.5) / 2}" fill="none" stroke="{col}" stroke-width="1.5"/>'
    s = bg + text(label, x + 18, y + h / 2 + size * .36, size, col, f) + arrow(x + 18 + tw + 8, y + h / 2 + size * .27, size * .55, col)
    return s, w


# ---------- contour lines ----------
def _hash(x, y):
    s = math.sin(x * 127.1 + y * 311.7) * 43758.5453
    return s - math.floor(s)


def _vnoise(x, y):
    xi, yi = math.floor(x), math.floor(y)
    xf, yf = x - xi, y - yi
    u, v = xf * xf * (3 - 2 * xf), yf * yf * (3 - 2 * yf)
    a, b, c, d = _hash(xi, yi), _hash(xi + 1, yi), _hash(xi, yi + 1), _hash(xi + 1, yi + 1)
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v


def fbm(x, y):
    """The same noise as the fallback contours on jorven.de."""
    return _vnoise(x, y) * .6 + _vnoise(x * 2.1, y * 2.1) * .28 + _vnoise(x * 4.3, y * 4.3) * .12


def contours(F, nx, ny, cs, ox, oy, levels):
    """Marching squares over F[j][i] ((ny+1) x (nx+1) points), joined into polylines. Returns path data."""
    segs = []
    for lv in levels:
        for j in range(ny):
            for i in range(nx):
                a, b, c, d = F[j][i], F[j][i + 1], F[j + 1][i + 1], F[j + 1][i]
                k = (a > lv) * 8 | (b > lv) * 4 | (c > lv) * 2 | (d > lv) * 1
                if k in (0, 15):
                    continue
                x, y = ox + i * cs, oy + j * cs
                T = (x + cs * (lv - a) / (b - a), y) if b != a else (x, y)
                R = (x + cs, y + cs * (lv - b) / (c - b)) if c != b else (x + cs, y)
                B = (x + cs * (lv - d) / (c - d), y + cs) if c != d else (x, y + cs)
                L = (x, y + cs * (lv - a) / (d - a)) if d != a else (x, y)
                pairs = {1: [(L, B)], 14: [(L, B)], 2: [(B, R)], 13: [(B, R)], 3: [(L, R)], 12: [(L, R)], 4: [(T, R)], 11: [(T, R)],
                         5: [(L, T), (B, R)], 6: [(T, B)], 9: [(T, B)], 7: [(L, T)], 8: [(L, T)], 10: [(T, R), (L, B)]}[k]
                segs += pairs
    # join segments that share an end point
    key = lambda p: (round(p[0], 2), round(p[1], 2))
    ends = {}
    for n, (p, q) in enumerate(segs):
        ends.setdefault(key(p), []).append(n)
        ends.setdefault(key(q), []).append(n)
    used = [False] * len(segs)
    out = []
    for n in range(len(segs)):
        if used[n]:
            continue
        used[n] = True
        line = [segs[n][0], segs[n][1]]
        for direction in (1, 0):
            while True:
                tip = line[-1] if direction else line[0]
                nxt = next((m for m in ends.get(key(tip), []) if not used[m]), None)
                if nxt is None:
                    break
                used[nxt] = True
                p, q = segs[nxt]
                new = q if key(p) == key(tip) else p
                line.append(new) if direction else line.insert(0, new)
        out.append(_polyline(_simplify(line, .25)))
    return "".join(out)


def _simplify(pts, eps):
    """Ramer-Douglas-Peucker: drop points that lie within eps of the line."""
    if len(pts) < 3:
        return pts
    (ax, ay), (bx, by) = pts[0], pts[-1]
    L = math.hypot(bx - ax, by - ay) or 1e-9
    far, idx = 0, 0
    for n, (x, y) in enumerate(pts[1:-1], 1):
        dist = abs((bx - ax) * (ay - y) - (ax - x) * (by - ay)) / L
        if dist > far:
            far, idx = dist, n
    if far <= eps:
        return [pts[0], pts[-1]]
    return _simplify(pts[:idx + 1], eps)[:-1] + _simplify(pts[idx:], eps)


def _num(v):
    s = f"{v:.1f}".rstrip("0").rstrip(".")
    s = s.replace("-0.", "-.").replace("0.", ".", 1) if s.startswith(("0.", "-0.")) else s
    return "0" if s in ("-0", "") else s


def _polyline(pts):
    """Path data with relative steps, which is about half the size."""
    x0, y0 = round(pts[0][0], 1), round(pts[0][1], 1)
    out = [f"M{_num(x0)} {_num(y0)}l"]
    px, py = x0, y0
    steps = []
    for x, y in pts[1:]:
        x, y = round(x, 1), round(y, 1)
        steps.append(f"{_num(x - px)} {_num(y - py)}")
        px, py = x, y
    return out[0] + " ".join(steps)


def noise_topo(w, h, cs, seed):
    nx, ny = math.ceil(w / cs), math.ceil(h / cs)
    sc = 3.2 / max(w, h)
    F = [[fbm(i * cs * sc + seed, j * cs * sc + 4.7) for i in range(nx + 1)] for j in range(ny + 1)]
    return contours(F, nx, ny, cs, 0, 0, [.3 + k * .045 for k in range(10)])


def valley_topo(w, h):
    """The contour lines of the real Watertrade valley, cut to cover w x h, like the hero of jorven.de."""
    d = json.loads((TOOLS / "valley.min.json").read_text())
    raw = base64.b64decode(d["h"])
    nx, nz = d["nx"], d["nz"]
    H = [[raw[j * nx + i] / d["hs"] + d["h0"] for i in range(nx)] for j in range(nz)]
    cx, cz = nx - 1, nz - 1
    cs = max(w / cx, h / cz)
    ox, oy = (w - cx * cs) / 2, (h - cz * cs) / 2
    flat = [v for row in H for v in row]
    lo, hi = min(flat), max(flat)
    levels = [lo + (hi - lo) * (k / 22) ** 1.35 for k in range(1, 22)]
    lines = contours(H, cx, cz, cs, ox, oy, levels)
    b = d["b"]
    sx, sz = cs * cx / (b["maxX"] - b["minX"]), cs * cz / (b["maxZ"] - b["minZ"])
    rivers = "".join("M" + "L".join(f"{ox + (x - b['minX']) * sx:.1f} {oy + (z - b['minZ']) * sz:.1f}" for x, z in r["pts"])
                     for r in d["rivers"])
    return lines, rivers


# ---------- signature ----------
SIG = [l.strip() for l in (TOOLS / "signature.txt").read_text().split("\n") if l.strip()]
SIG_BOX = (-22, -765, 2734, 910)  # viewBox of the signature on jorven.de


def _path_len(d):
    """Rough length of an M/C path, enough to time the drawing."""
    nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", d)]
    pts = list(zip(nums[0::2], nums[1::2]))
    return sum(math.dist(p, q) for p, q in zip(pts, pts[1:]))


def signature(x, y, width, color, sw, rotate=0, animate=False, start=0.6, dur=1.8):
    k = width / SIG_BOX[2]
    tf = f'translate({x:.1f} {y:.1f}) rotate({rotate} {width / 2:.1f} {SIG_BOX[3] * k / 2:.1f}) scale({k:.5f}) translate({-SIG_BOX[0]} {-SIG_BOX[1]})'
    lens = [_path_len(d) for d in SIG]
    total = sum(lens)
    parts, t = [], start
    for d, l in zip(SIG, lens):
        if animate:
            dt = dur * l / total
            parts.append(f'<path d="{d}" pathLength="1" class="w" style="animation-delay:{t:.2f}s;animation-duration:{dt:.2f}s"/>')
            t += dt
        else:
            parts.append(f'<path d="{d}"/>')
    g = (f'<g transform="{tf}" fill="none" stroke="{color}" stroke-width="{sw / k:.1f}" '
         f'stroke-linecap="round" stroke-linejoin="round">{"".join(parts)}</g>')
    return g


def svg(w, h, body, title, style=""):
    st = f"<style>{style}</style>" if style else ""
    defs = "".join(f'<path id="{k}" d="{d}"/>' for k, d in sorted(USED.items()) if d)
    USED.clear()
    if defs:
        st += f"<defs>{defs}</defs>"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
            f'<title>{title}</title>{st}{body}</svg>\n')


def write(name, content):
    p = OUT / name
    p.write_text(content)
    print(f"  {p.relative_to(ROOT)}  {p.stat().st_size / 1024:.1f} kB")


# ---------- hero ----------
def build_hero():
    w, h, r = W, 420, 26
    lines, rivers = valley_topo(w, h)
    body = [f'<defs><clipPath id="c"><rect width="{w}" height="{h}" rx="{r}"/></clipPath></defs>',
            f'<rect width="{w}" height="{h}" rx="{r}" fill="{INK}"/>',
            f'<g clip-path="url(#c)" fill="none" stroke="{LIME}" stroke-linejoin="round">'
            f'<path d="{lines}" stroke-opacity=".2" stroke-width="1"/>'
            f'<path d="{rivers}" stroke-opacity=".38" stroke-width="1.8" stroke-linecap="round"/></g>']
    pad = 28
    size = 300
    while DISPLAY.width("JORVEN", size, TRACK_D) > w - 2 * 22:
        size -= 1
    body.append(text("JORVEN", 20, h - 92, size, LIME, DISPLAY, track=TRACK_D))
    body.append(text(HERO["left"], pad, 44, 13, "#c9cdbd", INTER[500]))
    body.append(text(HERO["right"], w - pad, 44, 13, "#c9cdbd", INTER[500], anchor="end"))
    for n, line in enumerate(HERO["lines"]):
        body.append(text(line, pad, h - 58 + n * 23, 19, PAPER, INTER[600]))
    p, _ = pill(w - pad, h - 66, HERO["button"], "lime", h=40, size=16, right=True)
    body.append(p)
    # the signature writes itself once, over the name like on jorven.de
    # an ink edge under the line keeps it readable where it crosses the lime letters
    sig = [signature(w * .5, 70, w * .44, col, sw, rotate=-8, animate=True) for col, sw in ((INK, 9), (PAPER, 3.6))]
    body.append(f'<g clip-path="url(#c)">{"".join(sig)}</g>')
    style = (".w{stroke-dasharray:1;stroke-dashoffset:1;animation-name:draw;animation-timing-function:linear;"
             "animation-fill-mode:forwards}@keyframes draw{to{stroke-dashoffset:0}}"
             "@media (prefers-reduced-motion:reduce){.w{animation:none;stroke-dashoffset:0}}")
    write("hero.svg", svg(w, h, "".join(body), "Jorven", style))


# ---------- motifs for the cards, drawn in a box of bw x bh ----------
def hexagon(cx, cy, r):
    pts = [(cx + r * math.cos(math.radians(60 * i - 30)), cy + r * math.sin(math.radians(60 * i - 30))) for i in range(6)]
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + "Z"


def motif_poly(bw, bh):
    r = 34
    dx, dy = r * math.sqrt(3), r * 1.5
    cx, cy = bw / 2, bh / 2
    cells = [(0, 0), (1, 0), (-1, 0), (.5, -1), (-.5, -1), (.5, 1), (-.5, 1), (1.5, -1), (-1.5, 1), (2, 0), (-2, 0), (1.5, 1), (-1.5, -1)]
    s = []
    for n, (i, j) in enumerate(cells):
        x, y = cx + i * dx, cy + j * dy
        if n == 0:
            s.append(f'<path d="{hexagon(x, y, r - 3)}" fill="{LIME}"/>')
        else:
            op = 1 if n < 7 else .45
            s.append(f'<path d="{hexagon(x, y, r - 3)}" fill="none" stroke="{LIME}" stroke-width="2" stroke-opacity="{op}"/>')
    # a city on the filled tile, low-poly trees on two others
    x, y = cx, cy
    s.append(f'<path d="M{x - 13} {y + 10}V{y - 2}L{x - 6} {y - 9}L{x + 1} {y - 2}V{y + 10}ZM{x + 3} {y + 10}V{y - 12}H{x + 13}V{y + 10}Z" fill="{INK}"/>')
    for i, j in ((1, 0), (-.5, 1)):
        tx, ty = cx + i * dx, cy + j * dy
        s.append(f'<path d="M{tx - 9:.1f} {ty + 9:.1f}L{tx:.1f} {ty - 13:.1f}L{tx + 9:.1f} {ty + 9:.1f}Z" fill="none" stroke="{LIME}" stroke-width="2" stroke-linejoin="round"/>')
    return "".join(s)


def boat(x, y, L, ang, fill):
    """A hull seen from above, length L, pointing at angle ang (degrees)."""
    w = L * .34
    d = f"M{-L / 2:.1f} {-w / 2:.1f}H{L * .18:.1f}Q{L / 2:.1f} 0 {L * .18:.1f} {w / 2:.1f}H{-L / 2:.1f}Z"
    if fill:
        return f'<path d="{d}" transform="translate({x:.1f} {y:.1f}) rotate({ang})" fill="{LIME}"/>'
    return f'<path d="{d}" transform="translate({x:.1f} {y:.1f}) rotate({ang})" fill="none" stroke="{LIME}" stroke-width="2" stroke-linejoin="round"/>'


def motif_harbour(bw, bh):
    s = []
    # shore on the left, jetty with fingers into the water
    s.append(f'<path d="M0 {bh * .1:.1f}C{bw * .22:.1f} {bh * .3:.1f} {bw * .08:.1f} {bh * .7:.1f} {bw * .2:.1f} {bh:.1f}" fill="none" stroke="{LIME}" stroke-width="2" stroke-opacity=".55"/>')
    jx0, jy = bw * .12, bh * .5
    jx1 = bw * .8
    s.append(f'<path d="M{jx0:.1f} {jy:.1f}H{jx1:.1f}" stroke="{LIME}" stroke-width="7" stroke-linecap="round"/>')
    berths = [jx0 + (jx1 - jx0) * t for t in (.25, .48, .71, .94)]
    for x in berths:
        s.append(f'<path d="M{x:.1f} {jy - 74:.1f}V{jy + 74:.1f}" stroke="{LIME}" stroke-width="3" stroke-linecap="round"/>')
    # boats at their berths, in three levels of detail (filled, outline, dot)
    for n, x in enumerate(berths):
        s.append(boat(x - 15, jy - 40, 54, 90, fill=n != 3))
        if n == 2:
            s.append(f'<circle cx="{x + 15:.1f}" cy="{jy + 40:.1f}" r="3.6" fill="{LIME}"/>')
        else:
            s.append(boat(x + 15, jy + 40, 48, -90, fill=n != 1))
    # one boat coming in, with its wake
    bx, by = bw * .78, bh * .88
    s.append(f'<path d="M{bx + 18:.1f} {by + 6:.1f}Q{bx + 40:.1f} {by + 22:.1f} {bx + 70:.1f} {by + 26:.1f}M{bx + 14:.1f} {by + 14:.1f}Q{bx + 30:.1f} {by + 34:.1f} {bx + 56:.1f} {by + 44:.1f}" fill="none" stroke="{LIME}" stroke-width="1.6" stroke-dasharray="4 5" stroke-linecap="round"/>')
    s.append(boat(bx, by, 46, 205, fill=True))
    # far boats, drawn as dots
    for x, y in ((bw * .86, bh * .16), (bw * .95, bh * .3), (bw * .78, bh * .24)):
        s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="{LIME}"/>')
    return "".join(s)


def motif_sound(bw, bh):
    s = []
    # four sources on the left flow into one chart
    srcs = [bh * t for t in (.2, .4, .6, .8)]
    jx, jy = bw * .36, bh * .5
    for y in srcs:
        s.append(f'<circle cx="{bw * .08:.1f}" cy="{y:.1f}" r="7" fill="none" stroke="{LIME}" stroke-width="2"/>')
        s.append(f'<path d="M{bw * .08 + 9:.1f} {y:.1f}C{bw * .24:.1f} {y:.1f} {bw * .24:.1f} {jy:.1f} {jx:.1f} {jy:.1f}" fill="none" stroke="{LIME}" stroke-width="2" stroke-opacity=".6"/>')
    s.append(f'<circle cx="{jx:.1f}" cy="{jy:.1f}" r="5" fill="{LIME}"/>')
    # listening hours over a day as bars
    hours = [2, 1, 1, 0, 0, 0, 1, 3, 5, 4, 3, 4, 6, 5, 4, 5, 7, 8, 9, 10, 9, 7, 5, 3]
    x0, x1, base, top = bw * .44, bw * .95, bh * .86, bh * .14
    bwid = (x1 - x0) / len(hours)
    for n, v in enumerate(hours):
        hgt = max(2, (base - top) * v / 10)
        op = 1 if v >= 8 else .55
        s.append(f'<rect x="{x0 + n * bwid + 1.2:.1f}" y="{base - hgt:.1f}" width="{bwid - 2.4:.1f}" height="{hgt:.1f}" rx="1.5" fill="{LIME}" fill-opacity="{op}"/>')
    s.append(f'<path d="M{x0:.1f} {base + 6:.1f}H{x1:.1f}" stroke="{LIME}" stroke-width="1.2" stroke-opacity=".5"/>')
    return "".join(s)


MOTIFS = {"poly": motif_poly, "harbour": motif_harbour, "sound": motif_sound}


# ---------- cards ----------
def build_card(o, i):
    pad, gap = 22, 26
    vw = 300                                  # width of the picture on the left
    tx = pad + vw + gap                       # text column
    tw = W - pad - tx
    body, y = [], pad + 14
    # text column first, so the height follows the content
    ft = INTER[500]
    body.append(text(o["kicker"], tx, y, 12.5, MUTE, ft))
    body.append(text(f"No. {o['no']}", W - pad, y, 12.5, MUTE, ft, anchor="end"))
    y += 52
    body.append(text(o["title"].upper(), tx - 1, y, 54, LIME, DISPLAY, track=TRACK_D))
    y += 28
    for line in wrap(o["text"], INTER[400], 14.5, tw):
        body.append(text(line, tx, y, 14.5, "#d9dacd", INTER[400]))
        y += 21
    # numbers like on the site
    y += 22
    nx = tx
    for num, label in o["nums"]:
        nw = DISPLAY.width(num, 34, TRACK_D)
        lw = INTER[500].width(label, 12.5)
        body.append(text(num, nx, y, 34, PAPER, DISPLAY, track=TRACK_D))
        body.append(text(label, nx + nw + 6, y, 12.5, MUTE, INTER[500]))
        nx += nw + 6 + lw + 20
    y += 20
    body.append(f'<rect x="{tx}" y="{y}" width="{tw}" height="1" fill="{LINE}"/>')
    y += 28
    # "The hard part: ..." with a lime mark behind the key words
    lead = "The hard part:"
    lw = INTER[600].width(lead, 15) + 8
    kw = INTER[700].width(o["hard"], 15)
    body.append(f'<rect x="{tx + lw - 3:.1f}" y="{y - 14}" width="{kw + 6:.1f}" height="20" rx="3" fill="{LIME}"/>')
    body.append(text(lead, tx, y, 15, LIME, INTER[600]))
    body.append(text(o["hard"], tx + lw, y, 15, INK, INTER[700]))
    y += 22
    for line in wrap(o["why"], INTER[400], 14, tw):
        body.append(text(line, tx, y, 14, SOFT, INTER[400]))
        y += 20
    y += 16
    p, pw = pill(tx, y, o["play"], "lime")
    body.append(p)
    p, _ = pill(tx + pw + 8, y, "Code", PAPER)
    body.append(p)
    h = y + 34 + pad
    # picture on the left, as high as the card
    vh = h - 2 * 12
    vl, vt = 12, 12
    topo = noise_topo(vw + pad - 12, vh, 9, seed=3.0 + i * 1.7)
    pic = (f'<defs><clipPath id="v{i}"><rect x="{vl}" y="{vt}" width="{vw + pad - 12}" height="{vh}" rx="14"/></clipPath></defs>'
           f'<rect x="{vl}" y="{vt}" width="{vw + pad - 12}" height="{vh}" rx="14" fill="{DEEP}"/>'
           f'<g clip-path="url(#v{i})"><path transform="translate({vl} {vt})" d="{topo}" fill="none" stroke="{LIME}" stroke-opacity=".22" stroke-width="1"/>'
           f'<g transform="translate({vl} {vt})">{MOTIFS[o["motif"]](vw + pad - 12, vh)}</g></g>')
    frame = f'<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="22" fill="{CARD}" stroke="{LINE}"/>'
    write(f"card-{o['slug']}.svg", svg(W, h, frame + pic + "".join(body), f"{o['title']}"))


# ---------- section heads ----------
def marker_path(x0, x1, y0, y1):
    """The lime stroke behind a word, like .mark on jorven.de (curve M2 25 Q50 2 98 25 in a 100 x 40 box)."""
    X = lambda v: x0 + (x1 - x0) * v / 100
    Y = lambda v: y0 + (y1 - y0) * v / 40
    return f"M{X(2):.1f} {Y(25):.1f}Q{X(50):.1f} {Y(2):.1f} {X(98):.1f} {Y(25):.1f}"


def build_head(hd, theme):
    w, h = W, 132
    dark = theme == "dark"
    fg = PAPER if dark else LIGHT_TEXT
    word = hd["title"].upper()
    size = 76
    tw = DISPLAY.width(word, size, TRACK_D)
    body = []
    if not dark:
        body.append(f'<path d="{marker_path(10, tw - 10, 30, 76)}" fill="none" stroke="{LIME}" stroke-width="34" stroke-linecap="round"/>')
    body.append(text(word, -2, 76, size, LIME if dark else INK, DISPLAY, track=TRACK_D))
    body.append(text(hd["spoken"], 0, 118, 34, fg, SERIF))
    p, _ = pill(w, 88, hd["button"], fg, right=True)
    body.append(p)
    write(f"head-{hd['slug']}-{theme}.svg", svg(w, h, "".join(body), f"{hd['title']}, {hd['spoken']}"))


# ---------- footer ----------
def build_foot(theme):
    w, h = W, 262
    dark = theme == "dark"
    fg = PAPER if dark else LIGHT_TEXT
    body = [f'<rect x="0" y="0" width="{w}" height="1" fill="{LINE if dark else LIGHT_LINE}"/>']
    body.append(signature(0, 26, 210, LIME if dark else INK, 3.2))
    x = 240
    sw = DISPLAY.width("SAY", 64, TRACK_D)
    body.append(text("SAY", x, 108, 64, fg, DISPLAY, track=TRACK_D))
    body.append(text("hi", x + sw + 10, 108, 68, LIME if dark else INK, SERIF))
    yy = 140
    for line in wrap(FOOT["text"], INTER[400], 14.5, w - x):
        body.append(text(line, x, yy, 14.5, SOFT if dark else LIGHT_MUTE, INTER[400]))
        yy += 21
    px = x
    yy += 6
    for n, b in enumerate(FOOT["buttons"]):
        p, pw = pill(px, yy, b, "lime" if n == 0 else fg)
        body.append(p)
        px += pw + 8
    small = MUTE if dark else LIGHT_MUTE
    body.append(text(FOOT["left"], 0, h - 6, 12.5, small, INTER[500]))
    body.append(text(FOOT["right"], w, h - 6, 12.5, small, INTER[500], anchor="end"))
    write(f"foot-{theme}.svg", svg(w, h, "".join(body), "Say hi"))


def main():
    OUT.mkdir(exist_ok=True)
    build_hero()
    for i, o in enumerate(FEATURED):
        build_card(o, i)
    for theme in ("dark", "light"):
        for hd in HEADS:
            build_head(hd, theme)
        build_foot(theme)
    print("Done.")


if __name__ == "__main__":
    main()

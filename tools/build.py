#!/usr/bin/env python3
"""Baut die Grafiken für das GitHub-Profil (README.md) im Stil von jorven.de.

Aufruf aus dem Profil-Repo:
    pip install numpy pillow
    python3 tools/build.py <pfad-zum-portfolio-repo>

Aus dem Portfolio-Repo (hjorven.github.io) kommen die Schriften (fonts/) und die Zeichen-Helfer
aus tools/brand.py: Signatur, Höhenlinien, Mona Sans und Inter Tight.
Geschrieben wird nach assets/: Titelbild (die Signatur zeichnet sich einmal), vier Karten,
zwei Überschriften und die Fußzeile, alles je für das dunkle und das helle GitHub-Thema.

Maßstab: entworfen wird in CSS-Pixeln, gespeichert in doppelter Auflösung.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
S = 2             # Bildpixel pro CSS-Pixel
DW = 800          # Entwurfsbreite. Das README ist auf dem Profil höchstens 846 breit, in der Repo-Ansicht 830
PAD = 3           # Rand links und rechts: ergibt 6 px Abstand zwischen zwei Karten

# Farben wie auf jorven.de
INK, CARD, DEEP, LINE = (15, 17, 13), (25, 28, 21), (18, 20, 15), (43, 48, 36)
LIME, PAPER, MUTE, SOFT = (215, 255, 60), (239, 238, 230), (141, 146, 127), (200, 202, 189)
# Seitenhintergrund von GitHub, damit die runden Ecken im GIF (nur 1 Bit Transparenz) sauber sind
GH_BG = {"dark": (13, 17, 23), "light": (255, 255, 255)}

# Die vier Hauptwerke, Texte wie auf der Seite (Abschnitt "Featured")
OPERA = [
    dict(slug="poly-battle", glyph="hex", kicker="Strategy, JavaScript", no="No. I · live", title="Poly Battle",
         text="Turn-based conquest on a world of hexagons, in low-poly 3D, against AI opponents with their own personality.",
         action="Play"),
    dict(slug="wallpapers", glyph="frames", kicker="Collection, Python", no="No. VII · live", title="Wallpapers",
         text="A growing collection of engraved and generated iPad wallpapers, in landscape and portrait.",
         action="Open"),
    dict(slug="dither-workshop", glyph="dots", kicker="Tool, JavaScript", no="No. VI · live", title="Dither Workshop",
         text="1-bit dither and ASCII art editor in the browser: turn any image into dots, blocks, Braille or characters.",
         action="Open"),
    dict(slug="satisfactory", glyph="power", kicker="iPhone app, Swift", no="No. IV · repository", title="Satisfactory Server",
         text="Native SwiftUI iPhone app for your own Satisfactory server: overview, power monitoring and controls.",
         action="Code"),
]

HEADS = [
    dict(slug="featured", title="Featured", spoken="four things I'm proud of", button="All repositories"),
    dict(slug="index", title="Index", spoken="every project, with commands", button="Install commands"),
]

# Glyphen in einem Feld von 100 x 100, wie die Kacheln auf jorven.de (Linien und Kreise)
GLYPHS = {
    "hex": dict(lines=[[(50, 6), (88, 28), (88, 72), (50, 94), (12, 72), (12, 28), (50, 6)],
                       [(50, 30), (69, 41), (69, 63), (50, 74), (31, 63), (31, 41), (50, 30)]]),
    "frames": dict(lines=[[(4, 22), (30, 22), (30, 76), (4, 76), (4, 22)], [(37, 14), (63, 14), (63, 76), (37, 76), (37, 14)],
                          [(70, 22), (96, 22), (96, 76), (70, 76), (70, 22)],
                          [(8, 64), (15, 52), (19, 58), (26, 48)], [(41, 62), (48, 40), (53, 50), (59, 34)], [(74, 60), (81, 54), (86, 60), (92, 50)],
                          [(0, 88), (100, 88)]]),
    "dots": dict(circles=[(25, 25, 9), (55, 25, 6), (80, 25, 3), (25, 55, 6), (55, 55, 3), (25, 82, 3)]),
    "power": dict(lines=[[(4, 70), (16, 60), (26, 66), (38, 40), (50, 50), (62, 24), (74, 36), (84, 30), (96, 44)], [(4, 88), (96, 88)]],
                  circles=[(62, 24, 4)], dashed=[(4, 14), (96, 14)]),
}


class Brand:
    """Lädt tools/brand.py aus dem Portfolio-Repo und die Schriften von dort."""

    def __init__(self, portfolio):
        sys.path.insert(0, str(portfolio / "tools"))
        import brand  # noqa: E402
        self.b = brand
        self.fonts = portfolio / "fonts"

    def mona(self, px, wdth=75, wght=900):
        return self.b.mona(round(px * S), wdth, wght)

    def inter(self, px, wght=500):
        return self.b.inter(round(px * S), wght)

    def serif(self, px):
        return ImageFont.truetype(str(self.fonts / "instrument-serif-latin-400-italic.woff2"), round(px * S))


# ---------- Zeichenhilfen in CSS-Pixeln ----------
class Canvas:
    def __init__(self, w, h, bg=None):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w * S, h * S), (*bg, 255) if bg else (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def rrect(self, x0, y0, x1, y1, r, fill=None, outline=None):
        self.d.rounded_rectangle((x0 * S, y0 * S, x1 * S - 1, y1 * S - 1), radius=r * S,
                                 fill=fill and (*fill, 255), outline=outline and (*outline, 255), width=S)

    def text(self, x, y, s, font, fill, anchor="ls"):
        self.d.text((x * S, y * S), s, font=font, fill=(*fill, 255), anchor=anchor)
        return font.getlength(s) / S


def arrow(c, x, y, size, color, width=1.6):
    """Der Pfeil nach rechts oben (↗), den Inter Tight nicht hat. x, y: linke untere Ecke."""
    w = width * S
    a, b = (x * S, y * S), ((x + size) * S, (y - size) * S)
    c.d.line((a, b), fill=(*color, 255), width=round(w))
    c.d.line(((x + size * .35) * S, (y - size) * S, b[0], b[1]), fill=(*color, 255), width=round(w))
    c.d.line((b[0], b[1], b[0], (y - size * .35) * S), fill=(*color, 255), width=round(w))


def pill(c, br, x, y, label, kind, h=34, size=14, right=False):
    """Pill-Button wie auf jorven.de: kind lime, ink oder line(Farbe). y ist die Oberkante.
    Gibt die Breite zurück; mit right=True ist x die rechte Kante."""
    f = br.inter(size, 700)
    tw = f.getlength(label) / S
    w = round(tw + 18 + 8 + size * .55 + 18)
    if right:
        x -= w
    if kind == "lime":
        c.rrect(x, y, x + w, y + h, h / 2, fill=LIME)
        col = INK
    elif kind == "ink":
        c.rrect(x, y, x + w, y + h, h / 2, fill=INK)
        col = LIME
    else:
        col = kind[1]
        c.d.rounded_rectangle((x * S, y * S, (x + w) * S - 1, (y + h) * S - 1), radius=h / 2 * S, outline=(*col, 255), width=round(1.5 * S))
    c.text(x + 18, y + h / 2 + size * .36, label, f, col)
    arrow(c, x + 18 + tw + 8, y + h / 2 + size * .27, size * .55, col)
    return w


def topo_layer(br, w, h, cs, alpha, seed):
    return br.b.topo(w * S, h * S, cs * S, alpha, max(1, round(1.1 * S)), seed=seed)


def wrap(s, font, width):
    lines, cur = [], ""
    for word in s.split():
        t = (cur + " " + word).strip()
        if cur and font.getlength(t) / S > width:
            lines.append(cur)
            cur = word
        else:
            cur = t
    return lines + [cur]


def report(path):
    print("  ", path.relative_to(ROOT) if path.is_relative_to(ROOT) else path, f"{path.stat().st_size / 1024:.0f} kB", flush=True)


# ---------- Titelbild ----------
def sig_points(br, box_l, box_t, box_w):
    """Die Signatur wie im Hero von jorven.de: viewBox -22 -765 2734 910, 7 Grad gedreht."""
    k = box_w / 2734
    pts = [((x + 22) * k + box_l, (y + 765) * k + box_t) for x, y in br.b.bezier_points(br.b.SIG, steps=40)]
    cx, cy = box_l + box_w / 2, box_t + 910 * k / 2
    a = np.radians(-7)
    return [(cx + (x - cx) * np.cos(a) - (y - cy) * np.sin(a), cy + (x - cx) * np.sin(a) + (y - cy) * np.cos(a)) for x, y in pts]


def build_hero(br, theme, out):
    W, H = DW - 2 * PAD, 420
    base = Canvas(W, H, GH_BG[theme])
    panel = Canvas(W, H)
    panel.rrect(0, 0, W, H, 26, fill=INK)
    panel.im.alpha_composite(topo_layer(br, W, H, 10, 52, seed=2.1))
    # Name unten, so breit wie das Panel
    f = br.mona(300)
    px = 300
    while f.getlength("JORVEN") / S > W - 2 * 26:
        px -= 2
        f = br.mona(px)
    panel.text(22, H - 92, "JORVEN", f, LIME)
    panel.text(28, 44, "Abitur student in Berlin", br.inter(13, 500), (201, 205, 189))
    t = "Browser games, tools, experiments"
    panel.text(W - 28 - br.inter(13, 500).getlength(t) / S, 44, t, br.inter(13, 500), (201, 205, 189))
    fl = br.inter(19, 600)
    for n, line in enumerate(["I build games you can play in the", "browser. On a laptop and on a phone."]):
        panel.text(28, H - 58 + n * 23, line, fl, PAPER)
    pill(panel, br, W - 28, H - 66, "jorven.de", "lime", h=40, size=16, right=True)
    # Ecken außerhalb des Panels in GitHub-Hintergrundfarbe
    mask = Image.new("L", panel.im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, W * S - 1, H * S - 1), radius=26 * S, fill=255)
    base.im.paste(panel.im, (0, 0), mask)

    pts = sig_points(br, W * .2, H * .31 - 910 * (W * .6 / 2734) / 2, W * .6)
    pts = [(x * S, y * S) for x, y in pts]
    seg = np.hypot(*np.diff(np.array(pts), axis=0).T)
    cum = np.concatenate([[0], np.cumsum(seg)])
    steps = 16
    frames = []
    for i in range(steps + 1):
        im = base.im.copy()
        upto = cum[-1] * i / steps
        part = [p for p, l in zip(pts, cum) if l <= upto]
        if len(part) > 1:
            layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
            br.b.stroke(ImageDraw.Draw(layer), part, 4.2 * S, (*PAPER, 255))
            # der Strich bleibt im Panel
            layer.putalpha(Image.fromarray(np.minimum(np.array(layer.getchannel("A")), np.array(mask))))
            im.alpha_composite(layer)
        frames.append(im.convert("RGB"))

    # Gemeinsame Farbtabelle: 64 Töne reichen für die Kanten, die Flächenfarben bleiben exakt
    table = np.array(frames[-1].quantize(colors=64, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
                     .getpalette()[:64 * 3], int).reshape(-1, 3)
    used = set()
    for key in (INK, LIME, PAPER, GH_BG[theme], (201, 205, 189)):
        dist = np.abs(table - np.array(key)).sum(1)
        dist[list(used)] = 10 ** 6
        table[dist.argmin()] = key
        used.add(int(dist.argmin()))
    pal = Image.new("P", (1, 1))
    pal.putpalette(table.flatten().tolist())
    q = [im.quantize(palette=pal, dither=Image.Dither.NONE) for im in frames]
    path = out / f"hero-{theme}.gif"
    # ohne loop-Angabe spielt das GIF einmal ab und bleibt auf dem letzten Bild stehen
    q[0].save(path, save_all=True, append_images=q[1:], duration=[700] + [70] * (steps - 1) + [1000], disposal=1, optimize=False)
    report(path)


# ---------- Karten ----------
def glyph(c, g, x0, y0, size, color, width=2.6):
    k = size / 100
    P = lambda p: ((x0 + p[0] * k) * S, (y0 + p[1] * k) * S)
    w = round(width * S)
    for line in g.get("lines", []):
        pts = [P(p) for p in line]
        c.d.line(pts, fill=(*color, 255), width=w, joint="curve")
        for x, y in (pts[0], pts[-1]):
            c.d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=(*color, 255))
    for cx, cy, r in g.get("circles", []):
        X, Y = P((cx, cy))
        c.d.ellipse((X - r * k * S, Y - r * k * S, X + r * k * S, Y + r * k * S), outline=(*color, 255), width=w)
    if "dashed" in g:
        (ax, ay), (bx, by) = [P(p) for p in g["dashed"]]
        n = 18
        for i in range(n):
            if i % 2 == 0:
                c.d.line((ax + (bx - ax) * i / n, ay, ax + (bx - ax) * (i + 1) / n, by), fill=(*PAPER, 255), width=max(1, w // 2))


def build_card(br, o, i, theme, out):
    W, H, VH = DW // 2, 372, 160
    c = Canvas(W, H)
    x0, x1 = PAD, W - PAD
    c.rrect(x0, 0, x1, H, 22, fill=CARD, outline=LINE)
    # Bildfläche mit Höhenlinien und Glyphe
    vl, vt, vr, vb = x0 + 12, 12, x1 - 12, 12 + VH
    vis = Canvas(vr - vl, VH)
    vis.rrect(0, 0, vr - vl, VH, 14, fill=DEEP)
    m = Image.new("L", vis.im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, vis.im.size[0] - 1, vis.im.size[1] - 1), radius=14 * S, fill=255)
    t = topo_layer(br, vr - vl, VH, 9, 70, seed=3.0 + i * 1.7)
    t.putalpha(Image.fromarray(np.minimum(np.array(t.getchannel("A")), np.array(m))))
    vis.im.alpha_composite(t)
    gs = 104
    glyph(vis, GLYPHS[o["glyph"]], (vr - vl - gs) / 2, (VH - gs) / 2, gs, LIME)
    c.im.alpha_composite(vis.im, (vl * S, vt * S))
    # Text
    x, xr = x0 + 22, x1 - 22
    fc = br.inter(12, 500)
    c.text(x, vb + 30, o["kicker"], fc, MUTE)
    c.text(xr - fc.getlength(o["no"]) / S, vb + 30, o["no"], fc, MUTE)
    ft = br.mona(40)
    c.text(x - 1, vb + 76, o["title"].upper(), ft, LIME)
    f = br.inter(14, 400)
    for n, line in enumerate(wrap(o["text"], f, xr - x)[:2]):
        c.text(x, vb + 104 + n * 20, line, f, (217, 218, 205))
    yb = H - 56
    c.rrect(x, yb - 12, xr, yb - 11, 0, fill=LINE)
    w = pill(c, br, x, yb, o["action"], "lime")
    if o["action"] != "Code":
        pill(c, br, x + w + 8, yb, "Code", ("line", PAPER))
    path = out / f"opus-{o['slug']}-{theme}.png"
    c.im.save(path, optimize=True)
    report(path)


# ---------- Überschriften ----------
def marker(c, x0, y0, x1, y1):
    """Der Lime-Strich hinter einem Wort wie .mark auf jorven.de (Bogen M2 25 Q50 2 98 25)."""
    pts = []
    for s in np.linspace(0, 1, 60):
        bx = (1 - s) ** 2 * 2 + 2 * (1 - s) * s * 50 + s * s * 98
        by = (1 - s) ** 2 * 25 + 2 * (1 - s) * s * 2 + s * s * 25
        pts.append(((x0 + (x1 - x0) * bx / 100) * S, (y0 + (y1 - y0) * by / 40) * S))
    return pts


def build_head(br, hd, theme, out):
    W, H = DW, 132
    c = Canvas(W, H)
    dark = theme == "dark"
    ft = br.mona(76)
    word = hd["title"].upper()
    tw = ft.getlength(word) / S
    if not dark:
        layer = Image.new("RGBA", c.im.size, (0, 0, 0, 0))
        br.b.stroke(ImageDraw.Draw(layer), marker(c, PAD + 12, 30, PAD + tw - 12, 76), 34 * S, (*LIME, 255))
        c.im.alpha_composite(layer)
    c.text(PAD - 2, 76, word, ft, LIME if dark else INK)
    c.text(PAD, 118, hd["spoken"], br.serif(34), PAPER if dark else INK)
    pill(c, br, W - PAD, 88, hd["button"], ("line", PAPER if dark else INK), right=True)
    path = out / f"head-{hd['slug']}-{theme}.png"
    c.im.save(path, optimize=True)
    report(path)


# ---------- Fußzeile ----------
def build_foot(br, theme, out):
    W, H = DW, 250
    c = Canvas(W, H)
    dark = theme == "dark"
    fg = PAPER if dark else INK
    c.rrect(PAD, 0, W - PAD, 1, 0, fill=LINE if dark else (208, 215, 222))
    # Signatur, groß und in Lime wie im Kontaktbereich (im hellen Thema in Tinte)
    k = 0.2
    pts = [((x + 22) * k * S + 2 * S, (y + 765) * k * S + 16 * S) for x, y in br.b.bezier_points(br.b.SIG, steps=40)]
    layer = Image.new("RGBA", c.im.size, (0, 0, 0, 0))
    br.b.stroke(ImageDraw.Draw(layer), pts, 3.4 * S, (*(LIME if dark else INK), 255))
    c.im.alpha_composite(layer)
    fd = br.mona(64)
    w = c.text(PAD + 230, 150, "SAY", fd, fg)
    c.text(PAD + 230 + w + 10, 150, "hi", br.serif(68), LIME if dark else INK)
    c.text(PAD + 232, 180, "Found a bug, or want a round of Poly Battle online? Write me.", br.inter(14, 400), SOFT if dark else (87, 96, 106))
    x = PAD + 232
    x += pill(c, br, x, 198, "jorven.de", "lime") + 8
    pill(c, br, x, 198, "Portfolio", ("line", fg))
    f = br.inter(12, 500)
    c.text(PAD, H - 6, "Jorven, Berlin, 2026", f, MUTE)
    t = "hjorven.github.io"
    c.text(W - PAD - f.getlength(t) / S, H - 6, t, f, MUTE)
    path = out / f"foot-{theme}.png"
    c.im.save(path, optimize=True)
    report(path)


def main():
    ap = argparse.ArgumentParser(description="Baut die Grafiken für das GitHub-Profil.")
    ap.add_argument("portfolio", type=Path, help="Pfad zum geklonten Repo hjorven.github.io")
    ap.add_argument("--out", type=Path, default=ROOT / "assets")
    args = ap.parse_args()
    portfolio = args.portfolio.resolve()
    if not (portfolio / "tools" / "brand.py").is_file():
        sys.exit(f"{portfolio} sieht nicht nach dem Portfolio-Repo aus (tools/brand.py fehlt).")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    br = Brand(portfolio)
    for theme in ("dark", "light"):
        print(f"Thema {theme}", flush=True)
        build_hero(br, theme, out)
        for i, o in enumerate(OPERA):
            build_card(br, o, i, theme, out)
        for hd in HEADS:
            build_head(br, hd, theme, out)
        build_foot(br, theme, out)
    print("Fertig.")


if __name__ == "__main__":
    main()

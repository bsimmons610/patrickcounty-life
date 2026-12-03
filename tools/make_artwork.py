"""Generate the site's rolling Blue Ridge artwork from one set of curves:
og-image.png, apple-touch-icon.png, favicon.ico, favicon.svg, and the hero
ridge <path>s in index.html / advertise.html.

Usage (from the site root, needs Pillow): python3 tools/make_artwork.py .
"""
import re
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(sys.argv[1])
PINE, PINE_DARK, CREAM, ACCENT = (30, 77, 59), (20, 56, 41), (250, 246, 238), (217, 131, 36)
SERIF = '/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf'
SANS = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'

# Hero ridgelines in a 1200 x 90 box: long, rounded, layered - far to near.
# (control points; a smooth curve passes through each one)
HERO = [
    ([(0, 30), (190, 10), (420, 30), (600, 4), (800, 26), (980, 12), (1200, 22)], 0.14),
    ([(0, 52), (240, 30), (470, 50), (700, 26), (920, 46), (1080, 34), (1200, 42)], 0.28),
    ([(0, 72), (260, 54), (520, 70), (760, 52), (1000, 68), (1200, 58)], 1.0),
]
# Icon ridgelines on a 64 x 64 grid (extend past the edges; clipped)
ICON_SUN = (47, 17, 6)
ICON = [
    ([(-10, 40), (10, 31), (30, 37), (50, 27), (74, 35)], 0.35),
    ([(-10, 52), (14, 43), (34, 49), (54, 41), (74, 47)], 1.0),
]


def segments(pts):
    """Catmull-Rom through pts, as cubic Bezier segments (p1, c1, c2, p2)."""
    P = [pts[0]] + pts + [pts[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        out.append((p1, c1, c2, p2))
    return out


def svg_path(pts, bottom, left, right):
    f = lambda v: ('%.1f' % v).rstrip('0').rstrip('.')
    segs = segments(pts)
    d = 'M%s,%s' % (f(segs[0][0][0]), f(segs[0][0][1]))
    for _, c1, c2, p2 in segs:
        d += ' C%s,%s %s,%s %s,%s' % tuple(f(v) for v in (*c1, *c2, *p2))
    return d + ' L%s,%s L%s,%s Z' % (f(right), f(bottom), f(left), f(bottom))


def polygon(pts, bottom, sx=1.0, sy=1.0, dy=0.0, steps=40):
    poly = []
    for p1, c1, c2, p2 in segments(pts):
        for i in range(steps):
            t = i / steps
            a, b, c, e = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
            x = a * p1[0] + b * c1[0] + c * c2[0] + e * p2[0]
            y = a * p1[1] + b * c1[1] + c * c2[1] + e * p2[1]
            poly.append((x * sx, y * sy + dy))
    last = pts[-1]
    poly.append((last[0] * sx, last[1] * sy + dy))
    poly += [(last[0] * sx, bottom), (pts[0][0] * sx, bottom)]
    return poly


def gradient(w, h):
    img = Image.new('RGB', (w, h))
    px = img.load()
    for y in range(h):
        for x in range(w):
            t = min(1.0, max(0.0, (0.94 * y / h + 0.34 * x / w) / 1.28))  # ~160deg
            px[x, y] = tuple(round(a + (b - a) * t) for a, b in zip(PINE, PINE_DARK))
    return img


def og_image():
    W, H, S = 1200, 630, 2  # draw at 2x, then downsample for smooth edges
    img = gradient(W, H).resize((W * S, H * S)).convert('RGBA')
    band = 190
    for pts, alpha in HERO:
        layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).polygon(
            polygon(pts, H * S, sx=S, sy=band / 90 * S, dy=(H - band) * S),
            fill=CREAM + (round(255 * alpha),))
        img = Image.alpha_composite(img, layer)
    d = ImageDraw.Draw(img)

    title = ImageFont.truetype(SERIF, 112 * S)
    parts = [('Patrick', CREAM), ('County', ACCENT), ('.life', CREAM)]
    widths = [d.textlength(t, font=title) for t, _ in parts]
    x = (W * S - sum(widths)) / 2
    for (t, c), w in zip(parts, widths):
        d.text((x, 190 * S), t, font=title, fill=c, anchor='ls')
        x += w

    def centered(text, size, y, color):
        d.text((W * S / 2, y * S), text, font=ImageFont.truetype(SANS, size * S),
               fill=color, anchor='ms')

    centered('Things to do in Patrick County, Virginia', 44, 290, CREAM)
    centered('Festivals · Live music · Farmers markets · Community events', 28, 350,
             (250, 246, 238, 200))
    img.resize((W, H), Image.LANCZOS).convert('RGB').save(OUT / 'og-image.png', optimize=True)


def icon(size, rounded):
    S = 8
    big = size * S
    k = big / 64
    img = Image.new('RGB', (big, big), PINE)  # RGB base so RGBA fills blend
    d = ImageDraw.Draw(img, 'RGBA')
    cx, cy, r = ICON_SUN
    d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], fill=ACCENT)
    for pts, alpha in ICON:
        d.polygon(polygon(pts, big, sx=k, sy=k), fill=CREAM + (round(255 * alpha),))
    if rounded:
        mask = Image.new('L', (big, big), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, big - 1, big - 1], radius=14 * k, fill=255)
        img = img.convert('RGBA')
        img.putalpha(mask)
    return img.resize((size, size), Image.LANCZOS)


def favicon_svg():
    cx, cy, r = ICON_SUN
    paths = '\n'.join(
        '    <path d="%s" fill="#faf6ee"%s/>' % (
            svg_path(pts, 64, -10, 74), '' if a == 1 else ' fill-opacity="%g"' % a)
        for pts, a in ICON)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">\n'
            '  <clipPath id="c"><rect width="64" height="64" rx="14"/></clipPath>\n'
            '  <g clip-path="url(#c)">\n'
            '    <rect width="64" height="64" fill="#1e4d3b"/>\n'
            '    <circle cx="%d" cy="%d" r="%d" fill="#d98324"/>\n%s\n  </g>\n</svg>\n'
            % (cx, cy, r, paths))


def hero_paths():
    lines = []
    for pts, a in HERO:
        fill = '#faf6ee' if a == 1 else 'rgba(250,246,238,%g)' % a
        lines.append('    <path d="%s" fill="%s"/>' % (svg_path(pts, 90, 0, 1200), fill))
    return '\n'.join(lines)


def update_hero(page):
    p = OUT / page
    s = p.read_text(encoding='utf-8')
    new, n = re.subn(r'(<svg class="ridge"[^>]*>\n)(?:\s*<path [^\n]*\n)+(\s*</svg>)',
                     lambda m: m.group(1) + hero_paths() + '\n' + m.group(2), s)
    assert n == 1, (page, n)
    p.write_text(new, encoding='utf-8')


og_image()
icon(180, rounded=False).convert('RGB').save(OUT / 'apple-touch-icon.png', optimize=True)
icon(48, rounded=True).save(OUT / 'favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)])
(OUT / 'favicon.svg').write_text(favicon_svg(), encoding='utf-8')
for page in ('index.html', 'advertise.html'):
    update_hero(page)
print('done')

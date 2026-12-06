"""Regenerate the whole animated profile README.

    python build.py            # fetch fresh GitHub data, then build everything
    python build.py --offline  # build from the cached data.json

Env overrides (for layout testing): PROFILE_NAME, PROFILE_ROLE, PROFILE_OUT.
"""
import base64
import datetime as dt
import io
import json
import math
import os
import random
import sys
from xml.sax.saxutils import escape

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------- profile ---
ME = {
    "photo": "me.jpg",
    "name": os.environ.get("PROFILE_NAME", "Ayush Rijal"),
    "username": "ayushrijal83-ops",
    "role": os.environ.get("PROFILE_ROLE", "AI/ML & Cybersecurity Dev"),
    "role_short": "AI/ML · Cybersecurity",
    "extra": "Creator of YushaCyber & AgroVision Nepal",
    "phrases": ["training local LLMs", "hunting bugs in CTFs", "shipping AI side projects"],
    "tagline": "Building offline AI assistants, security tools and smart software for Nepal.",
    "links": [
        ("Website", "ayushrijal.com.np", "https://ayushrijal.com.np", "googlechrome"),
    ],
}
# One-line descriptions written for repos that have none on GitHub.
DESC_FALLBACK = {
    "Jarvis-AI-Assistant": "Offline, privacy-first desktop assistant powered by local LLMs, voice and gestures.",
    "ayushrijal.com.np": "My personal site: a working archive of my software, machine-learning and security work.",
}
OUT = os.environ.get("PROFILE_OUT", ".")
ASSETS = os.path.join(OUT, "assets")

# ------------------------------------------------------------------ theme ---
BG0, BG1, BG2 = "#030817", "#08133a", "#0f2160"
ACC, ACC2, GLOW = "#7aa7ff", "#bcd3ff", "#3d6dff"
TXT, MUTED = "#eaf1ff", "#93a6cf"
CHART = ["#56B4E9", "#E69F00", "#CC79A7"]  # Okabe-Ito: colour-blind safe
SANS = "'Segoe UI',Verdana,'DejaVu Sans',Helvetica,Arial,sans-serif"
MONO = "Consolas,'DejaVu Sans Mono',Menlo,monospace"

# ------------------------------------------------------- text measurement ---
_FONTS = {}


def _font(size, bold=False, mono=False):
    key = (size, bold, mono)
    if key not in _FONTS:
        names = (["consolab.ttf", "DejaVuSansMono-Bold.ttf"] if mono and bold else
                 ["consola.ttf", "DejaVuSansMono.ttf"] if mono else
                 ["verdanab.ttf", "DejaVuSans-Bold.ttf"] if bold else
                 ["verdana.ttf", "DejaVuSans.ttf"])
        f = None
        for n in names:
            for d in ["", "C:/Windows/Fonts/", "/usr/share/fonts/truetype/dejavu/"]:
                try:
                    f = ImageFont.truetype(d + n, size)
                    break
                except OSError:
                    pass
            if f:
                break
        _FONTS[key] = f
    return _FONTS[key]


def text_w(s, size, bold=False, mono=False):
    """Conservative width: Verdana/DejaVu are wider than Segoe UI."""
    f = _font(int(round(size)), bold, mono)
    if f is None:
        return len(s) * size * (0.62 if mono else 0.66)
    return f.getlength(s)


def fit_size(s, max_w, start, minimum, bold=False, mono=False):
    size = start
    while size > minimum and text_w(s, size, bold, mono) > max_w:
        size -= 0.5
    return size


def wrap(s, size, max_w, bold=False, max_lines=99):
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if text_w(t, size, bold) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while text_w(lines[-1] + "…", size, bold) > max_w and " " in lines[-1]:
            lines[-1] = lines[-1].rsplit(" ", 1)[0]
        lines[-1] += "…"
    return lines


def e(s):
    return escape(str(s))


# ------------------------------------------------------------ svg helpers ---
def img_b64(im, quality=82):
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=quality, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


def background(w, h, seed):
    """Dark midnight gradient, drifting aurora, dot grid, bokeh and twinkling stars."""
    rnd = random.Random(seed)
    defs = f"""
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
 <stop offset="0" stop-color="{BG0}"/><stop offset=".55" stop-color="{BG1}"/><stop offset="1" stop-color="{BG2}"/></linearGradient>
<radialGradient id="au1"><stop offset="0" stop-color="{GLOW}" stop-opacity=".55"/><stop offset="1" stop-color="{GLOW}" stop-opacity="0"/></radialGradient>
<radialGradient id="au2"><stop offset="0" stop-color="#6c5cff" stop-opacity=".38"/><stop offset="1" stop-color="#6c5cff" stop-opacity="0"/></radialGradient>
<radialGradient id="au3"><stop offset="0" stop-color="#38c6ff" stop-opacity=".28"/><stop offset="1" stop-color="#38c6ff" stop-opacity="0"/></radialGradient>
<radialGradient id="bk"><stop offset="0" stop-color="{ACC2}" stop-opacity=".5"/><stop offset=".6" stop-color="{ACC}" stop-opacity=".12"/><stop offset="1" stop-color="{ACC}" stop-opacity="0"/></radialGradient>
<pattern id="grid" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="11" cy="11" r=".9" fill="{ACC}" fill-opacity=".16"/></pattern>
<filter id="glow" x="-20%" y="-60%" width="140%" height="220%"><feGaussianBlur stdDeviation="3.2" result="b"/>
 <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<filter id="softglow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="6" result="b"/>
 <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<clipPath id="card"><rect width="{w}" height="{h}" rx="18"/></clipPath>"""
    body = [f'<rect width="{w}" height="{h}" rx="18" fill="url(#bg)"/>',
            f'<rect width="{w}" height="{h}" fill="url(#grid)"/>']
    for i, (g, cx, cy, rx, ry, dur) in enumerate([
        ("au1", .2 * w, .25 * h, .45 * w, .7 * h, 17), ("au2", .78 * w, .7 * h, .42 * w, .8 * h, 21),
        ("au3", .55 * w, .05 * h, .35 * w, .5 * h, 25)]):
        body.append(f'<ellipse class="au a{i}" cx="{cx:.0f}" cy="{cy:.0f}" rx="{rx:.0f}" ry="{ry:.0f}" fill="url(#{g})"/>')
    for _ in range(9):
        r = rnd.uniform(10, 34)
        body.append(f'<circle class="bo" cx="{rnd.uniform(0, w):.0f}" cy="{rnd.uniform(0, h):.0f}" r="{r:.0f}" '
                    f'fill="url(#bk)" style="animation-delay:-{rnd.uniform(0, 12):.1f}s;animation-duration:{rnd.uniform(10, 18):.1f}s"/>')
    for _ in range(int(w * h / 9000)):
        body.append(f'<circle class="st" cx="{rnd.uniform(0, w):.0f}" cy="{rnd.uniform(0, h):.0f}" r="{rnd.uniform(.5, 1.4):.1f}" '
                    f'fill="#fff" style="animation-delay:-{rnd.uniform(0, 4):.1f}s;animation-duration:{rnd.uniform(2.5, 5):.1f}s"/>')
    css = """
.au{animation:drift 20s ease-in-out infinite alternate}.a1{animation-duration:26s;animation-direction:alternate-reverse}.a2{animation-duration:31s}
@keyframes drift{from{transform:translate(-30px,-12px) scale(1)}to{transform:translate(40px,18px) scale(1.12)}}
.bo{animation:float 14s ease-in-out infinite alternate}
@keyframes float{from{transform:translateY(-12px);opacity:.5}to{transform:translateY(14px);opacity:1}}
.st{animation:tw 3s ease-in-out infinite alternate}
@keyframes tw{from{opacity:.15}to{opacity:.95}}"""
    return defs, "\n".join(body), css


def svg_doc(w, h, title, defs, body, css, seed=1):
    bdefs, bbody, bcss = background(w, h, seed)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t">
<title id="t">{e(title)}</title>
<style>{bcss}{css}
@media (prefers-reduced-motion:reduce){{*{{animation-duration:.01s!important;animation-delay:0s!important;animation-iteration-count:1!important}}}}
</style>
<defs>{bdefs}{defs}</defs>
<g clip-path="url(#card)">
{bbody}
{body}
</g>
<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="18" fill="none" stroke="{ACC}" stroke-opacity=".22"/>
</svg>"""


# --------------------------------------------------------------- portrait ---
DEEP = np.array([58, 92, 205], float)
LIGHT = np.array([168, 200, 255], float)


def colorize(rgb, lum):
    """Blend photo colour with the theme: dark areas become deep blue, light ones icy."""
    theme = DEEP[None, :] * (1 - lum[:, None]) + LIGHT[None, :] * lum[:, None]
    return np.clip(rgb * 0.5 + theme * 0.68, 0, 255)


def cutout(path):
    img = cv2.imread(path)
    h, w = img.shape[:2]
    m = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
    # Seeds are fractions of the frame for a centred head-and-shoulders photo.
    m[:, int(.75 * w):] = cv2.GC_PR_BGD
    cv2.ellipse(m, (int(.5 * w), int(.625 * h)), (int(.275 * w), int(.375 * h)), 0, 0, 360, cv2.GC_PR_FGD, -1)
    sub = m[int(.65 * h):, int(.125 * w):int(.875 * w)]
    sub[sub == cv2.GC_PR_BGD] = cv2.GC_PR_FGD
    m[:, :int(.1 * w)] = cv2.GC_BGD
    m[:, -int(.1 * w):] = cv2.GC_BGD
    m[:int(.3 * h), :] = cv2.GC_BGD
    cv2.ellipse(m, (int(.495 * w), int(.54 * h)), (int(.075 * w), int(.105 * h)), 0, 0, 360, cv2.GC_FGD, -1)
    m[int(.725 * h):, int(.325 * w):int(.7 * w)] = cv2.GC_FGD
    bgm, fgm = np.zeros((1, 65)), np.zeros((1, 65))
    cv2.grabCut(img, m, None, bgm, fgm, 8, cv2.GC_INIT_WITH_MASK)
    mask = np.where((m == 1) | (m == 3), 255, 0).astype(np.uint8)
    # Bright backdrop leaking in at the bottom edge between the arms.
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    bottom = slice(int(.85 * h), h)
    mask[bottom][gray[bottom] > 165] = 0
    # Keep the largest blob, remove specks, fill holes, smooth the edge.
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask)
    mask = np.where(lab == 1 + np.argmax(st[1:, 4]), 255, 0).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    inv = cv2.bitwise_not(mask)
    n, lab, st, _ = cv2.connectedComponentsWithStats(inv)
    for i in range(1, n):
        x, y, ww, hh, area = st[i]
        if x > 0 and y > 0 and x + ww < w and y + hh < h and area < 0.01 * w * h:
            mask[lab == i] = 255
    mask = cv2.GaussianBlur(mask, (7, 7), 0)
    mask = np.where(mask > 127, 255, 0).astype(np.uint8)
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    return rgb, mask


def hex_points(w, h, s):
    pts, row, y = [], 0, s / 2
    while y < h:
        x = s / 2 + (s / 2 if row % 2 else 0)
        while x < w:
            pts.append((x, y))
            x += s
        y += s * math.sqrt(3) / 2
        row += 1
    return np.array(pts)


def make_portrait(box_w, box_h):
    rgb, mask = cutout(ME["photo"])
    ys, xs = np.nonzero(mask)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    pad = 6
    y0 = max(0, y0 - pad)
    crop_rgb, crop_m = rgb[y0:y1, x0:x1], mask[y0:y1, x0:x1]
    ch, cw = crop_m.shape
    scale = min(box_w / cw, box_h / ch)
    dw, dh = int(cw * scale), int(ch * scale)

    # Fine dot portrait, rendered at 2x then supersampled.
    S = 2
    W2, H2 = dw * S, dh * S
    big_rgb = cv2.resize(crop_rgb, (W2, H2), interpolation=cv2.INTER_CUBIC).astype(float)
    big_rgb = cv2.GaussianBlur(big_rgb, (0, 0), 1.2 * S)
    big_m = cv2.resize(crop_m, (W2, H2), interpolation=cv2.INTER_LINEAR)
    lum_img = (0.299 * big_rgb[..., 0] + 0.587 * big_rgb[..., 1] + 0.114 * big_rgb[..., 2]) / 255
    lum_img = np.clip((lum_img - 0.05) / 0.85, 0, 1) ** 0.85
    spacing = 3.4 * S
    pts = hex_points(W2, H2, spacing)
    xi, yi = pts[:, 0].astype(int), pts[:, 1].astype(int)
    keep = big_m[yi, xi] > 127
    pts, xi, yi = pts[keep], xi[keep], yi[keep]
    lum = lum_img[yi, xi]
    cols = colorize(big_rgb[yi, xi], lum)
    radii = spacing * 0.5 * (0.42 + 0.55 * lum)
    SS = 3
    layer = Image.new("RGBA", (W2 * SS, H2 * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for (x, y), r, c in zip(pts, radii, cols):
        d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=(int(c[0]), int(c[1]), int(c[2]), 255))
    layer = layer.resize((W2, H2), Image.LANCZOS)
    bloom = layer.filter(ImageFilter.GaussianBlur(7 * S))
    ba = np.array(bloom).astype(float)
    ba[..., 3] *= 0.75
    edge = cv2.morphologyEx(big_m, cv2.MORPH_GRADIENT, np.ones((5, 5), np.uint8))
    edge = cv2.GaussianBlur(edge.astype(float), (0, 0), 5 * S)
    rim = np.zeros((H2, W2, 4))
    rim[..., :3] = (125, 175, 255)
    rim[..., 3] = np.clip(edge * 1.6, 0, 200)
    # Fade the flat crop at the bottom so the portrait melts into the card.
    fade = np.clip((H2 - np.arange(H2)) / (0.08 * H2), 0, 1)[:, None]
    rim[..., 3] *= fade
    out = Image.alpha_composite(Image.fromarray(rim.astype(np.uint8)), Image.fromarray(ba.astype(np.uint8)))
    out = Image.alpha_composite(out, layer)

    # Coarse intro dots (display coordinates), ~7,000 of them.
    disp_m = cv2.resize(crop_m, (dw, dh), interpolation=cv2.INTER_LINEAR)
    area = (disp_m > 127).sum()
    s = math.sqrt(area / (7200 * 0.866))
    ipts = hex_points(dw, dh, s)
    ix, iy = ipts[:, 0].astype(int), ipts[:, 1].astype(int)
    k = disp_m[iy, ix] > 127
    ipts = ipts[k]
    sx, sy = (ipts[:, 0] * S).astype(int).clip(0, W2 - 1), (ipts[:, 1] * S).astype(int).clip(0, H2 - 1)
    ilum = lum_img[sy, sx]
    icols = colorize(big_rgb[sy, sx], ilum)
    intro = [(float(x), float(y), float(s * 0.5 * (0.5 + 0.45 * l)), "#%02x%02x%02x" % tuple(int(v) for v in c))
             for (x, y), l, c in zip(ipts, ilum, icols)]

    # Face crop for the ID card: head is the top of the mask.
    top = ys.min()
    head_rows = mask[top:top + int(0.2 * (y1 - top))]
    hx = int(np.nonzero(head_rows)[1].mean())
    side = int(0.66 * (y1 - top))
    cy = top + int(0.46 * side)
    fx0, fy0 = max(0, hx - side // 2), max(0, cy - side // 2)
    face = rgb[fy0:fy0 + side, fx0:fx0 + side].astype(float)
    fm = (mask[fy0:fy0 + side, fx0:fx0 + side] / 255.0)
    fm = cv2.GaussianBlur(fm, (0, 0), 1.5)[..., None]
    grad = np.linspace(0, 1, face.shape[0])[:, None, None]
    bgc = np.array([40, 70, 170]) * (1 - grad) + np.array([12, 24, 70]) * grad
    face = face * np.array([0.92, 0.96, 1.08]) * fm + bgc * (1 - fm)
    face_im = Image.fromarray(np.clip(face, 0, 255).astype(np.uint8)).resize((260, 260), Image.LANCZOS)
    return out, (dw, dh), intro, face_im


# ------------------------------------------------------------------- hero ---
def build_hero(portrait, psize, intro):
    W, H = 1000, 480
    dw, dh = psize
    px, py = 770 - dw // 2, H - dh
    rnd = random.Random(7)
    css = [f"""
.d{{animation:fly 2.6s cubic-bezier(.16,.84,.3,1) var(--d) both,out .9s ease 3.3s forwards}}
@keyframes fly{{from{{transform:translate(var(--x),var(--y));opacity:0}}12%{{opacity:1}}to{{transform:none;opacity:1}}}}
@keyframes out{{from{{opacity:1}}to{{opacity:0}}}}
.pt{{animation:pin 1.1s ease 2.8s both}}
@keyframes pin{{from{{opacity:0;filter:brightness(2.2)}}to{{opacity:1;filter:brightness(1)}}}}
.sw{{animation:sweep 1.4s ease-in-out 3.4s both}}
@keyframes sweep{{from{{transform:translateX(-{dw + 200}px)}}to{{transform:translateX({dw + 200}px)}}}}
.c{{animation:on .01s steps(1) both}}
@keyframes on{{from{{fill-opacity:0}}to{{fill-opacity:1}}}}
.breathe{{animation:br 6s ease-in-out 4.5s infinite alternate}}
@keyframes br{{from{{transform:translateY(0)}}to{{transform:translateY(-4px)}}}}
"""]
    dots = []
    for x, y, r, c in intro:
        tx, ty = rnd.uniform(0, W) - (px + x), rnd.uniform(0, H) - (py + y)
        dots.append(f'<circle class="d" cx="{x:.1f}" cy="{y:.1f}" r="{r:.2f}" fill="{c}" '
                    f'style="--x:{tx:.0f}px;--y:{ty:.0f}px;--d:{rnd.uniform(0, .7):.2f}s"/>')

    # Left column: letters type in one by one.
    t = [0.5]
    col_w = px - 70

    def typed(s, x, y, size, fill, bold=False, extra="", step=0.045, mono=False):
        spans = []
        for ch in s:
            ch_x = e(ch) if ch != " " else "\u00a0"
            spans.append(f'<tspan class="c" style="animation-delay:{t[0]:.2f}s">{ch_x}</tspan>')
            t[0] += step
        t[0] += 0.15
        fam = MONO if mono else SANS
        return (f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{size}" fill="{fill}" '
                f'font-weight="{700 if bold else 400}" {extra}>{"".join(spans)}</text>')

    name_size = fit_size(ME["name"], col_w, 62, 26, bold=True)
    role_size = fit_size(ME["role"], col_w, 27, 15, bold=True)
    extra_size = fit_size(ME["extra"], col_w, 18, 12)
    tag_lines = wrap(ME["tagline"], 16.5, col_w, max_lines=2)
    text = [
        typed("HI, I'M", 56, 112, 17, ACC, bold=True, extra='letter-spacing="5"'),
        typed(ME["name"], 54, 112 + 14 + name_size * 0.95, name_size, TXT, bold=True, extra='filter="url(#glow)" class="name"'),
    ]
    y = 112 + 14 + name_size * 0.95 + 18 + role_size
    text.append(typed(ME["role"], 56, round(y), role_size, ACC2, bold=True, extra='filter="url(#glow)"'))
    y += 14 + extra_size
    text.append(typed(ME["extra"], 56, round(y), extra_size, MUTED, step=0.03))
    y += 20
    for line in tag_lines:
        y += 25
        text.append(typed(line, 56, round(y), 16.5, TXT, extra='fill-opacity=".9"', step=0.022))

    # Looping phrases "> phrase" with a cursor.
    start = t[0] + 0.3
    slot = 4.2
    cycle = slot * len(ME["phrases"])
    p_size = fit_size(max(ME["phrases"], key=len), col_w - 40, 20, 13, mono=True)
    py_line = max(round(y) + 58, 368)
    text.append(f'<text x="56" y="{py_line}" font-family="{MONO}" font-size="{p_size}" fill="{ACC}" font-weight="700" '
                f'class="c" style="animation-delay:{start - .2:.2f}s" filter="url(#glow)">&gt;</text>')
    kf = []
    for k, ph in enumerate(ME["phrases"]):
        n = len(ph)
        spans = []
        for i, ch in enumerate(ph):
            a = k * slot + 0.25 + i * 0.06
            b = k * slot + slot - 0.2 - (n - 1 - i) * 0.025
            pa, pb = 100 * a / cycle, 100 * b / cycle
            name = f"p{k}_{i}"
            kf.append(f"@keyframes {name}{{0%,{pa - .01:.3f}%{{fill-opacity:0}}{pa:.3f}%,{pb - .01:.3f}%{{fill-opacity:1}}{pb:.3f}%,100%{{fill-opacity:0}}}}")
            spans.append(f'<tspan style="fill-opacity:0;animation:{name} {cycle:.1f}s linear {start:.2f}s infinite">'
                         f'{e(ch) if ch != " " else chr(160)}</tspan>')
        a = k * slot + 0.25 + n * 0.06
        b = k * slot + slot - 0.2 - n * 0.025
        pa, pb = 100 * a / cycle, 100 * b / cycle
        kf.append(f"@keyframes cu{k}{{0%,{pa - .01:.3f}%{{fill-opacity:0}}{pa:.3f}%,{pb - .01:.3f}%{{fill-opacity:1}}{pb:.3f}%,100%{{fill-opacity:0}}}}")
        spans.append(f'<tspan class="blink" style="fill-opacity:0;animation:cu{k} {cycle:.1f}s linear {start:.2f}s infinite,blink .9s steps(1) infinite">_</tspan>')
        text.append(f'<text x="{56 + text_w("> ", p_size, True, True):.0f}" y="{py_line}" font-family="{MONO}" '
                    f'font-size="{p_size}" fill="{ACC2}" font-weight="700" filter="url(#glow)">{"".join(spans)}</text>')
    kf.append("@keyframes blink{50%{opacity:0}}")
    css.append("\n".join(kf))

    body = f"""
<g transform="translate({px},{py})">
 <g class="breathe">
  <g>{"".join(dots)}</g>
  <image id="pimg" class="pt" width="{dw}" height="{dh}" href="{img_b64(portrait, 84)}"/>
  <mask id="pm" style="mask-type:alpha" maskUnits="userSpaceOnUse" x="0" y="0" width="{dw}" height="{dh}"><use href="#pimg"/></mask>
  <g mask="url(#pm)"><rect class="sw" x="-120" y="0" width="140" height="{dh}" fill="url(#swg)"/></g>
 </g>
</g>
{chr(10).join(text)}"""
    defs = f"""<linearGradient id="swg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/>
<stop offset=".5" stop-color="#fff" stop-opacity=".75"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>"""
    title = f"{ME['name']} — {ME['role']}. {ME['tagline']}"
    return svg_doc(W, H, title, defs, body, "\n".join(css), seed=11)


# ------------------------------------------------------------------ about ---
ICON_BOOK = "M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.71 1.71.75.75 0 0 1-1.06 1.06A2.49 2.49 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.71A2.5 2.5 0 0 1 4.5 9h8ZM5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.09a.25.25 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z"
ICON_STAR = "M8 .25a.75.75 0 0 1 .67.42l1.88 3.8 4.2.61a.75.75 0 0 1 .41 1.28l-3.04 2.96.72 4.18a.75.75 0 0 1-1.09.79L8 12.31l-3.75 1.98a.75.75 0 0 1-1.09-.79l.72-4.18L.84 6.36a.75.75 0 0 1 .41-1.28l4.2-.61L7.33.67A.75.75 0 0 1 8 .25Z"
ICON_FORK = "M5 5.37v.88A1.75 1.75 0 0 0 6.75 8h2.5A1.75 1.75 0 0 0 11 6.25v-.88a2.25 2.25 0 1 1 1.5 0v.88A3.25 3.25 0 0 1 9.25 9.5h-.5v1.13a2.25 2.25 0 1 1-1.5 0V9.5h-.5A3.25 3.25 0 0 1 3.5 6.25v-.88a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.75.75a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z"
LANG_COLORS = {"Python": "#3572A5", "HTML": "#e34c26", "CSS": "#663399", "JavaScript": "#f1e05a", "Rust": "#dea584",
               "Jupyter Notebook": "#DA5B0B", "TypeScript": "#3178c6", "Kotlin": "#A97BFF", "Astro": "#ff5a03"}


def fmt_date(iso):
    d = dt.date.fromisoformat(iso[:10])
    return d.strftime("%b %d, %Y").replace(" 0", " ")


def top_repos(data):
    """Own public non-fork repos, most-starred first, ties broken by most recent push."""
    return sorted(data["repos"], key=lambda r: (r["stars"], r["pushed_at"]), reverse=True)[:4]


def repo_desc(r):
    return r["description"].strip() or DESC_FALLBACK.get(r["name"], "")


def build_about(data, face_im):
    W, H = 1000, 540
    css = """
.drop{animation:drop 1.3s cubic-bezier(.3,1.4,.5,1) .2s both}
@keyframes drop{from{transform:translateY(-480px)}to{transform:none}}
.swing{transform-box:view-box;transform-origin:185px 0px;animation:swing 4.5s ease-in-out 1.5s infinite alternate}
@keyframes swing{from{transform:rotate(3deg)}to{transform:rotate(-3deg)}}
.rc{animation:rise .9s cubic-bezier(.2,.8,.3,1) both}
@keyframes rise{from{opacity:0;transform:translateY(24px)}to{opacity:1;transform:none}}
.shine{animation:shine 5s ease-in-out 2s infinite}
@keyframes shine{0%,60%{transform:translateX(-320px)}100%{transform:translateX(320px)}}
"""
    # ID card on a lanyard.
    cx, cw, ch, cy = 185, 250, 372, 112
    x0 = cx - cw // 2
    name_size = fit_size(ME["name"], cw - 36, 24, 13, bold=True)
    extra_lines = wrap(ME["extra"], 12, cw - 40, max_lines=2)
    rnd = random.Random(ME["username"])
    bars, bx = [], x0 + 30
    while bx < x0 + cw - 32:
        bw = rnd.choice([1, 1, 2, 3])
        bars.append(f'<rect x="{bx}" y="{cy + ch - 62}" width="{bw}" height="30" fill="{TXT}" fill-opacity=".85"/>')
        bx += bw + rnd.choice([1, 2, 2, 3])
    extra_svg = "".join(f'<text x="{cx}" y="{cy + 264 + i * 16}" text-anchor="middle" font-family="{SANS}" font-size="12" fill="{MUTED}">{e(l)}</text>'
                        for i, l in enumerate(extra_lines))
    card = f"""
<g class="drop"><g class="swing">
 <path d="M150 -10 L{cx - 14} {cy - 8} M220 -10 L{cx + 14} {cy - 8}" stroke="url(#strap)" stroke-width="12" stroke-linecap="round" fill="none"/>
 <rect x="{cx - 16}" y="{cy - 18}" width="32" height="22" rx="5" fill="#9fb6e6"/>
 <rect x="{cx - 9}" y="{cy - 12}" width="18" height="8" rx="3" fill="{BG1}"/>
 <g filter="url(#softglow)"><rect x="{x0}" y="{cy}" width="{cw}" height="{ch}" rx="16" fill="url(#cardg)" stroke="{ACC}" stroke-opacity=".55"/></g>
 <clipPath id="idc"><rect x="{x0}" y="{cy}" width="{cw}" height="{ch}" rx="16"/></clipPath>
 <g clip-path="url(#idc)"><rect class="shine" x="{x0}" y="{cy}" width="70" height="{ch}" fill="url(#shg)" transform-origin="0 0"/></g>
 <rect x="{cx - 9}" y="{cy + 10}" width="18" height="5" rx="2.5" fill="{BG0}" fill-opacity=".8"/>
 <text x="{cx}" y="{cy + 36}" text-anchor="middle" font-family="{SANS}" font-size="10.5" font-weight="700" letter-spacing="3" fill="{ACC}">DEVELOPER ID</text>
 <clipPath id="face"><rect x="{cx - 65}" y="{cy + 48}" width="130" height="130" rx="65"/></clipPath>
 <circle cx="{cx}" cy="{cy + 113}" r="69" fill="none" stroke="{ACC}" stroke-opacity=".7" stroke-width="2" filter="url(#glow)"/>
 <image x="{cx - 65}" y="{cy + 48}" width="130" height="130" clip-path="url(#face)" href="{img_b64(face_im, 85)}"/>
 <text x="{cx}" y="{cy + 212}" text-anchor="middle" font-family="{SANS}" font-size="{name_size}" font-weight="700" fill="{TXT}">{e(ME["name"])}</text>
 <text x="{cx}" y="{cy + 238}" text-anchor="middle" font-family="{SANS}" font-size="13" font-weight="700" fill="{ACC2}">{e(ME["role_short"])}</text>
 {extra_svg}
 {"".join(bars)}
 <text x="{cx}" y="{cy + ch - 16}" text-anchor="middle" font-family="{MONO}" font-size="11" fill="{MUTED}">@{e(ME["username"])}</text>
</g></g>"""

    cards = []
    gx, gy, cw2, ch2, gap = 370, 34, 295, 226, 18
    for i, r in enumerate(top_repos(data)):
        x = gx + (i % 2) * (cw2 + gap)
        y = gy + (i // 2) * (ch2 + gap)
        nsize = fit_size(r["name"], cw2 - 64, 17, 11, bold=True)
        dlines = wrap(repo_desc(r), 12.5, cw2 - 40, max_lines=5)
        desc = "".join(f'<text x="20" y="{74 + j * 19}" font-family="{SANS}" font-size="12.5" fill="{TXT}" fill-opacity=".82">{e(l)}</text>'
                       for j, l in enumerate(dlines))
        lang = r["language"] or "—"
        lc = LANG_COLORS.get(r["language"], ACC)
        lw = text_w(lang, 12)
        meta_x = 20 + 14 + lw + 16
        cards.append(f"""
<g class="rc" style="animation-delay:{.5 + i * .18:.2f}s"><g transform="translate({x},{y})">
 <rect width="{cw2}" height="{ch2}" rx="14" fill="#13245e" fill-opacity=".55" stroke="{ACC}" stroke-opacity=".35"/>
 <path d="{ICON_BOOK}" transform="translate(20,23) scale(1.05)" fill="{ACC}"/>
 <text x="46" y="37" font-family="{SANS}" font-size="{nsize}" font-weight="700" fill="{ACC2}" class="rn">{e(r["name"])}</text>
 {desc}
 <text x="20" y="{ch2 - 44}" font-family="{SANS}" font-size="11.5" fill="{MUTED}">Updated {fmt_date(r["pushed_at"])}</text>
 <circle cx="26" cy="{ch2 - 22}" r="6" fill="{lc}"/>
 <text x="38" y="{ch2 - 18}" font-family="{SANS}" font-size="12" fill="{TXT}">{e(lang)}</text>
 <path d="{ICON_STAR}" transform="translate({meta_x:.0f},{ch2 - 30}) scale(.95)" fill="{CHART[1]}"/>
 <text x="{meta_x + 19:.0f}" y="{ch2 - 18}" font-family="{SANS}" font-size="12" fill="{TXT}" class="rs">{r["stars"]}</text>
 <path d="{ICON_FORK}" transform="translate({meta_x + 44:.0f},{ch2 - 30}) scale(.95)" fill="{ACC}"/>
 <text x="{meta_x + 63:.0f}" y="{ch2 - 18}" font-family="{SANS}" font-size="12" fill="{TXT}" class="rf">{r["forks"]}</text>
</g></g>""")
    defs = f"""<linearGradient id="strap" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{GLOW}"/><stop offset="1" stop-color="{ACC}"/></linearGradient>
<linearGradient id="cardg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1b3480"/><stop offset="1" stop-color="#0b1640"/></linearGradient>
<linearGradient id="shg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".18"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>"""
    names = ", ".join(r["name"] for r in top_repos(data))
    title = f"ID card for {ME['name']} ({ME['role']}) and featured repositories: {names}"
    return svg_doc(W, H, title, defs, card + "".join(cards), css, seed=23)


# ------------------------------------------------------------------ stats ---
def nice_max(v):
    if v <= 1:
        return 1
    mag = 10 ** math.floor(math.log10(v))
    for m in (1, 2, 2.5, 5, 10):
        if v <= m * mag:
            return m * mag
    return 10 * mag


def line_chart(x, y, w, h, title, series, color, uid):
    pad_l, pad_r, pad_t, pad_b = 46, 20, 50, 38
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    vals = [v for _, v in series]
    top = nice_max(max(vals) if vals else 1)
    n = len(vals)
    pts = [(pad_l + i * pw / (n - 1), pad_t + ph - v / top * ph) for i, v in enumerate(vals)]
    path = "M" + " L".join(f"{a:.1f} {b:.1f}" for a, b in pts)
    area = path + f" L{pts[-1][0]:.1f} {pad_t + ph} L{pts[0][0]:.1f} {pad_t + ph} Z"
    grid = []
    for k in range(5):
        gy = pad_t + ph - k * ph / 4
        lab = f"{top * k / 4:g}"
        grid.append(f'<line x1="{pad_l}" x2="{pad_l + pw}" y1="{gy:.1f}" y2="{gy:.1f}" stroke="{ACC}" stroke-opacity="{.25 if k == 0 else .1}"/>'
                    f'<text x="{pad_l - 8}" y="{gy + 4:.1f}" text-anchor="end" font-family="{SANS}" font-size="10.5" fill="{MUTED}">{lab}</text>')
    xl = []
    for i in (0, n // 2, n - 1):
        d = dt.date.fromisoformat(series[i][0])
        xl.append(f'<text x="{pts[i][0]:.1f}" y="{pad_t + ph + 20}" text-anchor="middle" font-family="{SANS}" font-size="10.5" fill="{MUTED}">{d.strftime("%b %d").replace(" 0", " ")}</text>')
    dots = "".join(f'<circle class="pp" cx="{a:.1f}" cy="{b:.1f}" r="2.6" fill="{color}" style="animation-delay:{.6 + i * 1.8 / n:.2f}s"/>'
                   for i, (a, b) in enumerate(pts))
    total = sum(vals) if uid == "dc" else vals[-1]
    sub = f"{total} total" if uid == "dc" else f"{total} now"
    return f"""
<g transform="translate({x},{y})">
 <rect width="{w}" height="{h}" rx="14" fill="#13245e" fill-opacity=".5" stroke="{ACC}" stroke-opacity=".3"/>
 <text x="20" y="30" font-family="{SANS}" font-size="14" font-weight="700" fill="{TXT}">{e(title)}</text>
 <text x="{w - 20}" y="30" text-anchor="end" font-family="{SANS}" font-size="12.5" font-weight="700" fill="{color}" id="{uid}-sum">{sub}</text>
 {"".join(grid)}{"".join(xl)}
 <linearGradient id="ag{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{color}" stop-opacity=".35"/><stop offset="1" stop-color="{color}" stop-opacity="0"/></linearGradient>
 <path class="ar" d="{area}" fill="url(#ag{uid})"/>
 <path class="ln" d="{path}" pathLength="1" fill="none" stroke="{color}" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round" filter="url(#glow)"/>
 {dots}
</g>"""


def donut(x, y, w, h, title, items, unit, uid):
    """items: list of (label, value) already grouped to at most 3."""
    total = sum(v for _, v in items)
    cx, cy, r, sw = 100, h / 2 + 14, 62, 24
    C = 2 * math.pi * r
    segs, kf, legend = [], [], []
    start = 0.0
    for i, (lab, v) in enumerate(items):
        frac = v / total if total else 0
        L = frac * C
        col = CHART[i % 3]
        kf.append(f"@keyframes {uid}{i}{{from{{stroke-dasharray:0 {C:.1f}}}to{{stroke-dasharray:{max(L - 2, 0):.1f} {C:.1f}}}}}")
        segs.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="{sw}" '
                    f'stroke-dashoffset="{-start:.1f}" transform="rotate(-90 {cx} {cy})" '
                    f'style="stroke-dasharray:{max(L - 2, 0):.1f} {C:.1f};animation:{uid}{i} 1.4s cubic-bezier(.3,.8,.3,1) {.6 + i * .25:.2f}s both"/>')
        start += L
        ly = 70 + i * 40
        pct = f"{100 * frac:.1f}%"
        lab_fit = lab
        while text_w(lab_fit, 13, True) > w - 330 and len(lab_fit) > 4:
            lab_fit = lab_fit[:-2] + "…" if not lab_fit.endswith("…") else lab_fit[:-2] + "…"
        val_txt = (f"{v} {unit[:-1] if v == 1 and unit.endswith('s') else unit}") if unit else pct
        legend.append(f'<g class="rc" style="animation-delay:{.9 + i * .2:.2f}s"><rect x="210" y="{ly - 11}" width="14" height="14" rx="4" fill="{col}"/>'
                      f'<text x="234" y="{ly + 1}" font-family="{SANS}" font-size="13" font-weight="700" fill="{TXT}">{e(lab_fit)}</text>'
                      f'<text x="{w - 20}" y="{ly + 1}" text-anchor="end" font-family="{SANS}" font-size="13" fill="{ACC2}" class="lv">{e(val_txt)}</text></g>')
    center = f"{total}" if unit else f"{len(items)}"
    center_lab = unit if unit else "groups"
    if not total:
        segs = [f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{ACC}" stroke-opacity=".2" stroke-width="{sw}"/>']
        legend = [f'<text x="210" y="{h / 2 + 18}" font-family="{SANS}" font-size="13" fill="{MUTED}">No {e(unit or "data")} yet</text>']
    return f"""
<g transform="translate({x},{y})">
 <rect width="{w}" height="{h}" rx="14" fill="#13245e" fill-opacity=".5" stroke="{ACC}" stroke-opacity=".3"/>
 <text x="20" y="30" font-family="{SANS}" font-size="14" font-weight="700" fill="{TXT}">{e(title)}</text>
 <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{ACC}" stroke-opacity=".08" stroke-width="{sw}"/>
 {"".join(segs)}
 <text x="{cx}" y="{cy + 6}" text-anchor="middle" font-family="{SANS}" font-size="22" font-weight="700" fill="{TXT}" filter="url(#glow)">{center}</text>
 <text x="{cx}" y="{cy + 22}" text-anchor="middle" font-family="{SANS}" font-size="10.5" fill="{MUTED}">{e(center_lab)}</text>
 {"".join(legend)}
</g>""", "\n".join(kf)


def group3(pairs):
    pairs = [p for p in pairs if p[1] > 0]
    if len(pairs) <= 3:
        return pairs
    return pairs[:2] + [("Other", sum(v for _, v in pairs[2:]))]


def build_stats(data):
    W, H = 1000, 680
    T = data["totals"]
    css = [""".rc{animation:rise .9s cubic-bezier(.2,.8,.3,1) both}
@keyframes rise{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:none}}
.ln{stroke-dasharray:1;stroke-dashoffset:1;animation:draw 2.2s cubic-bezier(.4,.1,.2,1) .5s forwards}
@keyframes draw{to{stroke-dashoffset:0}}
.ar{animation:fade 1.2s ease 1.6s both}@keyframes fade{from{opacity:0}to{opacity:1}}
.pp{animation:pop .4s ease both}@keyframes pop{from{opacity:0}to{opacity:1}}"""]
    tiles = [("Stars", T["stars"], "st"), ("Forks", T["forks"], "fk"), ("Followers", T["followers"], "fo"),
             ("Contributions", T["contributions"] if T["contributions"] is not None else "n/a", "co"),
             ("Repositories", T["repos"], "re")]
    subs = {"co": "last year", "re": "public, own"}
    tw, gap = (W - 40 - 4 * 16) / 5, 16
    body = []
    for i, (lab, val, uid) in enumerate(tiles):
        x = 20 + i * (tw + gap)
        body.append(f"""<g class="rc" style="animation-delay:{.2 + i * .12:.2f}s"><g transform="translate({x:.1f},20)">
 <rect width="{tw:.1f}" height="120" rx="14" fill="#13245e" fill-opacity=".55" stroke="{ACC}" stroke-opacity=".35"/>
 <circle cx="{tw - 22:.1f}" cy="24" r="5" fill="{CHART[i % 3]}" filter="url(#glow)"/>
 <text x="18" y="32" font-family="{SANS}" font-size="11" font-weight="700" letter-spacing="1.5" fill="{MUTED}">{lab.upper()}</text>
 <text x="18" y="84" font-family="{SANS}" font-size="38" font-weight="700" fill="{TXT}" filter="url(#glow)" id="tile-{uid}">{val}</text>
 <text x="18" y="106" font-family="{SANS}" font-size="11" fill="{MUTED}">{subs.get(uid, "all repos")}</text>
</g></g>""")
    body.append(line_chart(20, 160, 470, 250, "Daily contributions · last 30 days", data["daily_contributions"], CHART[0], "dc"))
    body.append(line_chart(510, 160, 470, 250, "Cumulative forks · last 30 days", data["cumulative_forks"], CHART[1], "cf"))
    langs = group3(list(data["languages"].items()))
    ltot = sum(v for _, v in langs)
    d1, k1 = donut(20, 430, 470, 230, "Languages by bytes", langs, "", "dl")
    stars = group3(sorted(((r["name"], r["stars"]) for r in data["repos"]), key=lambda p: -p[1]))
    d2, k2 = donut(510, 430, 470, 230, "Stars by repo", stars, "stars", "ds")
    body += [d1, d2]
    css += [k1, k2]
    title = (f"GitHub stats for {ME['username']}: {T['stars']} stars, {T['forks']} forks, {T['followers']} followers, "
             f"{T['contributions']} contributions last year, {T['repos']} repositories")
    return svg_doc(W, H, title, "", "\n".join(body), "\n".join(css), seed=37), langs, ltot


# ------------------------------------------------- headers, divider, footer ---
def build_header(text, sub, seed):
    W, H = 1000, 96
    tw = text_w(text, 30, True)
    css = """.hl{animation:grow 1.4s cubic-bezier(.2,.8,.3,1) .2s both}@keyframes grow{from{transform:scaleX(0)}to{transform:none}}
.ht{animation:rise 1s ease both}@keyframes rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}"""
    left = "".join(f'<circle cx="{W / 2 - tw / 2 - 30 - i * 14:.0f}" cy="44" r="{2.6 - i * .14:.2f}" fill="{ACC}" fill-opacity="{1 - i * .06:.2f}"/>' for i in range(14))
    right = "".join(f'<circle cx="{W / 2 + tw / 2 + 30 + i * 14:.0f}" cy="44" r="{2.6 - i * .14:.2f}" fill="{ACC}" fill-opacity="{1 - i * .06:.2f}"/>' for i in range(14))
    body = f"""
<g class="hl" style="transform-origin:{W / 2 - tw / 2 - 30:.0f}px 44px;transform-box:view-box">{left}</g>
<g class="hl" style="transform-origin:{W / 2 + tw / 2 + 30:.0f}px 44px;transform-box:view-box">{right}</g>
<text class="ht" x="{W / 2}" y="54" text-anchor="middle" font-family="{SANS}" font-size="30" font-weight="700" fill="{TXT}" filter="url(#glow)">{e(text)}</text>
<text class="ht" x="{W / 2}" y="80" text-anchor="middle" font-family="{SANS}" font-size="12.5" fill="{MUTED}" style="animation-delay:.3s">{e(sub)}</text>"""
    return svg_doc(W, H, f"{text}: {sub}", "", body, css, seed=seed)


def build_divider():
    W, H = 1000, 36
    dots = "".join(f'<circle cx="{20 + i * 12}" cy="18" r="1.6" fill="{ACC}" fill-opacity=".45"/>' for i in range(80))
    css = ".tr{animation:trav 6s ease-in-out infinite alternate}@keyframes trav{from{transform:translateX(0)}to{transform:translateX(900px)}}"
    defs = f'<radialGradient id="tg"><stop offset="0" stop-color="{ACC2}" stop-opacity=".9"/><stop offset="1" stop-color="{ACC}" stop-opacity="0"/></radialGradient>'
    body = f'{dots}<ellipse class="tr" cx="50" cy="18" rx="60" ry="14" fill="url(#tg)"/>'
    return svg_doc(W, H, "Divider", defs, body, css, seed=41)


def build_footer(fetched):
    W, H = 1000, 150
    rnd = random.Random(5)
    waves = []
    for row in range(3):
        for i in range(84):
            x = 8 + i * 12
            waves.append(f'<circle cx="{x}" cy="{112 + row * 12}" r="{1.9 - row * .4:.1f}" fill="{ACC}" class="wv" '
                         f'style="animation-delay:-{(i * .08 + row * .4):.2f}s;fill-opacity:{.75 - row * .2:.2f}"/>')
    css = """.wv{animation:wave 3.2s ease-in-out infinite alternate}@keyframes wave{from{transform:translateY(-8px)}to{transform:translateY(8px)}}
.ft{animation:rise 1s ease both}@keyframes rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}"""
    body = f"""{"".join(waves)}
<text class="ft" x="{W / 2}" y="52" text-anchor="middle" font-family="{SANS}" font-size="24" font-weight="700" fill="{TXT}" filter="url(#glow)">Thanks for stopping by</text>
<text class="ft" x="{W / 2}" y="80" text-anchor="middle" font-family="{SANS}" font-size="12.5" fill="{MUTED}" style="animation-delay:.3s">Stats refresh daily · last update {e(fetched)}</text>"""
    return svg_doc(W, H, f"Thanks for stopping by. Stats last updated {fetched}", "", body, css, seed=53)


# ----------------------------------------------------------------- readme ---
def readme(data):
    u = ME["username"]
    badges = [f'<a href="{url}"><img src="https://img.shields.io/badge/{label}-{val.replace("-", "--")}-7aa7ff?style=for-the-badge&amp;logo={logo}&amp;logoColor=white&amp;labelColor=0b1638" alt="{label}: {val}"/></a>'
              for label, val, url, logo in ME["links"]]
    badges.append(f'<a href="https://github.com/{u}?tab=followers"><img src="https://img.shields.io/github/followers/{u}?style=for-the-badge&amp;logo=github&amp;labelColor=0b1638&amp;color=7aa7ff" alt="GitHub followers"/></a>')
    for lang, logo in (("Python", "python"), ("Rust", "rust")):
        badges.append(f'<img src="https://img.shields.io/badge/{lang}-0b1638?style=for-the-badge&amp;logo={logo}&amp;logoColor=7aa7ff" alt="{lang}"/>')
    repos = top_repos(data)
    repo_links = " · ".join(f'<a href="https://github.com/{u}/{r["name"]}">{e(r["name"])}</a>' for r in repos)
    return f"""<p align="center">
  <img src="assets/hero.svg" width="100%" alt="{e(ME['name'])}, {e(ME['role'])}. {e(ME['tagline'])}"/>
</p>

<p align="center">
  {chr(10).join("  " + b for b in badges).strip()}
</p>

<p align="center"><img src="assets/divider.svg" width="100%" alt=""/></p>

<p align="center"><img src="assets/header-about.svg" width="100%" alt="About me and featured projects"/></p>
<p align="center"><img src="assets/about.svg" width="100%" alt="Developer ID card for {e(ME['name'])} next to featured repositories"/></p>
<p align="center">{repo_links}</p>

<p align="center"><img src="assets/divider.svg" width="100%" alt=""/></p>

<p align="center"><img src="assets/header-stats.svg" width="100%" alt="GitHub Stats"/></p>
<p align="center"><img src="assets/stats.svg" width="100%" alt="GitHub stats: {data['totals']['stars']} stars, {data['totals']['forks']} forks, {data['totals']['followers']} followers, {data['totals']['contributions']} contributions last year, {data['totals']['repos']} repositories"/></p>

<p align="center"><img src="assets/footer.svg" width="100%" alt="Thanks for stopping by"/></p>
"""


# ------------------------------------------------------------------- main ---
def main():
    if "--offline" not in sys.argv:
        import fetch_data
        fetch_data.main()
    with open("data.json", encoding="utf-8") as f:
        data = json.load(f)
    os.makedirs(ASSETS, exist_ok=True)
    portrait, psize, intro, face = make_portrait(430, 410)
    files = {
        "hero.svg": build_hero(portrait, psize, intro),
        "about.svg": build_about(data, face),
        "stats.svg": build_stats(data)[0],
        "header-about.svg": build_header("About Me", "who I am and what I'm building", 61),
        "header-stats.svg": build_header("GitHub Stats", f"live from the GitHub API · updated {data['fetched']}", 67),
        "divider.svg": build_divider(),
        "footer.svg": build_footer(data["fetched"]),
    }
    for name, svg in files.items():
        with open(os.path.join(ASSETS, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(svg)
    with open(os.path.join(OUT, "README.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(readme(data))
    print(f"built {len(files)} SVGs, {len(intro)} intro dots ->", os.path.abspath(OUT))


if __name__ == "__main__":
    main()

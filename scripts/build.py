#!/usr/bin/env python3
"""Draws every graphic on the profile README. Needs Python 3.10+ and nothing else.

  python scripts/build.py            redraw the graphics from profile.json
  python scripts/build.py --stats    also fetch live numbers from GitHub
                                     (needs GITHUB_TOKEN; the workflow sets it)

Text is drawn as outlines, because GitHub does not load web fonts inside images.
Each graphic has a desktop version (name.svg) and a phone version (name-mobile.svg).
"""
import datetime as dt
import json
import math
import os
import re
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
CFG = json.loads((ROOT / "profile.json").read_text("utf-8"))
FONTS = json.loads((ROOT / "scripts/glyphs.json").read_text("utf-8"))

DESKTOP, MOBILE = 840, 400
INK, SOFT, FAINT = "#eef2ff", "#a9b4d6", "#7482ab"
CYAN, BLUE, VIOLET = "#22d3ee", "#3b82f6", "#a855f7"
SURFACE = "#0a0e20"


# ---------------------------------------------------------------- text

def n(v):
    return f"{v:.1f}".rstrip("0").rstrip(".") or "0"


def glyph(face, ch):
    g = FONTS[face]["glyphs"]
    return g.get(ch) or g["?"]


def width(s, size, face="body", track=0):
    return sum(glyph(face, c)[0] for c in s) * size / 1000 + track * max(0, len(s) - 1)


def outline(s, x, y, size, face, track=0):
    """Path data for a line of text whose baseline starts at x, y."""
    k, out = size / 1000, []
    for ch in s:
        adv, cmds = glyph(face, ch)
        for c in cmds:
            pts = c[1:]
            out.append(c[0] + " ".join(
                n(x + v * k) if i % 2 == 0 else n(y - v * k) for i, v in enumerate(pts)))
        x += adv * k + track
    return "".join(out)


def text(s, x, y, size, face="body", fill=INK, anchor="start", track=0, extra=""):
    w = width(s, size, face, track)
    x -= {"start": 0, "middle": w / 2, "end": w}[anchor]
    return f'<path fill="{fill}" {extra} d="{outline(s, x, y, size, face, track)}"/>'


def wrap(s, size, limit, face="body"):
    lines, line = [], ""
    for word in re.findall(r"[^\s-]+-?|-", s):
        trial = line + word if line.endswith("-") else f"{line} {word}".strip()
        if line and width(trial, size, face) > limit:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def paragraph(s, x, y, size, limit, lead, fill=SOFT, face="body"):
    lines = wrap(s, size, limit, face)
    body = "".join(text(l, x, y + i * lead, size, face, fill) for i, l in enumerate(lines))
    return body, y + (len(lines) - 1) * lead


# ---------------------------------------------------------------- shared pieces

DEFS = f"""
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#0c1230"/><stop offset=".5" stop-color="#070a1a"/><stop offset="1" stop-color="#110b2c"/></linearGradient>
<linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{CYAN}" stop-opacity=".75"/><stop offset=".35" stop-color="{BLUE}" stop-opacity=".22"/><stop offset=".7" stop-color="{VIOLET}" stop-opacity=".22"/><stop offset="1" stop-color="{VIOLET}" stop-opacity=".75"/></linearGradient>
<linearGradient id="neon"><stop stop-color="{CYAN}"/><stop offset=".5" stop-color="{BLUE}"/><stop offset="1" stop-color="{VIOLET}"/></linearGradient>
<linearGradient id="glass" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#b8c8ff" stop-opacity=".13"/><stop offset="1" stop-color="#8ea2ff" stop-opacity=".04"/></linearGradient>
<radialGradient id="gc"><stop stop-color="{CYAN}" stop-opacity=".2"/><stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></radialGradient>
<radialGradient id="gv"><stop stop-color="{VIOLET}" stop-opacity=".26"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient>
"""


def svg(w, h, title, body, defs="", css="", frame=True):
    back = ""
    if frame:
        back = (f'<clipPath id="round"><rect width="{w}" height="{h}" rx="22"/></clipPath>'
                f'<g clip-path="url(#round)"><rect width="{w}" height="{h}" fill="url(#bg)"/>'
                f'<ellipse cx="{w*.08:.0f}" cy="0" rx="{w*.42:.0f}" ry="{h*.7:.0f}" fill="url(#gc)"/>'
                f'<ellipse cx="{w*.95:.0f}" cy="{h}" rx="{w*.45:.0f}" ry="{h*.8:.0f}" fill="url(#gv)"/></g>'
                f'<rect x=".75" y=".75" width="{w-1.5}" height="{h-1.5}" rx="21.3" fill="none" stroke="url(#edge)" stroke-width="1.5"/>')
    calm = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title, {chr(34): "&quot;"})}">'
            f'<title>{escape(title)}</title><style>{css}{calm}</style><defs>{DEFS}{defs}</defs>{back}{body}</svg>\n')


def save(name, content):
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.svg").write_text(content, "utf-8")


def both(name, draw, *args):
    save(name, draw(DESKTOP, *args))
    save(f"{name}-mobile", draw(MOBILE, *args))


def pad(w):
    return 40 if w == DESKTOP else 24


def heading(s, w):
    p = pad(w)
    return text(s, p, 58 if w == DESKTOP else 50, 28 if w == DESKTOP else 24, "bold")


def tile(x, y, w, h, r=14):
    return (f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{r}" fill="url(#glass)" '
            f'stroke="#aebcff" stroke-opacity=".16"/>')


def chips(items, x, y, limit, size=14.5):
    """Rounded labels that wrap. Returns the markup and the bottom edge."""
    out, cx, h = [], x, size * 2.05
    for s in items:
        cw = width(s, size, "body") + size * 1.7
        if cx > x and cx + cw > x + limit:
            cx, y = x, y + h + 9
        out.append(f'<rect x="{n(cx)}" y="{n(y)}" width="{n(cw)}" height="{n(h)}" rx="{n(h/2)}" '
                   f'fill="#3b82f6" fill-opacity=".13" stroke="{CYAN}" stroke-opacity=".34"/>'
                   + text(s, cx + size * .85, y + h * .66, size, "body", "#d3e4ff"))
        cx += cw + 9
    return "".join(out), y + h


def icon(name, x, y, size, fill=None):
    src = (ROOT / f"scripts/icons/{name}.svg").read_text("utf-8")
    box = re.search(r'viewBox="([^"]+)"', src).group(1)
    inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$|<title>.*?</title>", "", src, flags=re.S)
    key = name + str(int(x)) + "-"
    inner = re.sub(r'\bid="([^"]+)"', lambda m: f'id="{key}{m[1]}"', inner)
    inner = re.sub(r"url\(#([^)]+)\)", lambda m: f"url(#{key}{m[1]})", inner)
    inner = re.sub(r'href="#([^"]+)"', lambda m: f'href="#{key}{m[1]}"', inner)
    paint = f' fill="{fill}"' if fill else ""
    if fill:
        inner = re.sub(r'fill="(?!none)[^"]+"', "", inner)
    return f'<svg x="{n(x)}" y="{n(y)}" width="{size}" height="{size}" viewBox="{box}"{paint}>{inner}</svg>'


# ---------------------------------------------------------------- 3D extrusion

def flatten(s, x, y, size, face="hero", track=0, kern=None):
    """Text as closed polygons, curves cut into short straight edges."""
    k, polys = size / 1000, []
    for i, ch in enumerate(s):
        adv, cmds = glyph(face, ch)
        for c in cmds:
            p = [(x + c[j] * k, y - c[j + 1] * k) for j in range(1, len(c), 2)]
            if c[0] == "M":
                poly = [p[0]]
            elif c[0] == "L":
                poly.append(p[0])
            elif c[0] in "QC":
                a = poly[-1]
                for t in (.2, .4, .6, .8, 1):
                    u = 1 - t
                    if c[0] == "Q":
                        poly.append(tuple(u*u*a[d] + 2*u*t*p[0][d] + t*t*p[1][d] for d in (0, 1)))
                    else:
                        poly.append(tuple(u**3*a[d] + 3*u*u*t*p[0][d] + 3*u*t*t*p[1][d] + t**3*p[2][d] for d in (0, 1)))
            else:
                if math.dist(poly[0], poly[-1]) < .05:
                    poly.pop()
                polys.append(poly)
        x += adv * k + track + (kern or {}).get(s[i:i + 2], 0) * k
    return polys


def path(polys):
    return "".join("M" + "L".join(f"{n(px)} {n(py)}" for px, py in p) + "Z" for p in polys)


def mix(a, b, t):
    ca, cb = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{round(u + (v - u) * t):02x}" for u, v in zip(ca, cb))


def extrude(polys, key, box, layers=15, step=2, sway=16, thick=5):
    """A lit, solid shape built from stacked slices.

    Each slice carries its outline, coloured by which way every edge faces, so the
    stack reads as shaded side walls. The slices slide sideways by depth, which
    turns the solid slightly from left to right.
    """
    sides = 12
    faces = {}
    for p in polys:
        run, last = [], None
        for a, b in zip(p, p[1:] + p[:1]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            if not (dx or dy):
                continue
            side = round(math.atan2(-dx, dy) / (2 * math.pi) * sides) % sides
            if side == last:
                run.append(b)
            else:
                if run:
                    faces.setdefault(last, []).append(run)
                run, last = [a, b], side
        faces.setdefault(last, []).append(run)
    x0, y0, x1, y1 = box
    defs = [f'<path id="{key}f" d="{path(polys)}"/><clipPath id="{key}c"><use href="#{key}f"/></clipPath>'
            f'<linearGradient id="{key}g" gradientUnits="userSpaceOnUse" x1="{n(x0)}" y1="{n(y0)}" x2="{n(x1)}" y2="{n(y1)}">'
            '<stop stop-color="#ecfeff"/><stop offset=".28" stop-color="#7be7fb"/><stop offset=".6" stop-color="#5b9bff"/><stop offset="1" stop-color="#b57bff"/></linearGradient>'
            f'<linearGradient id="{key}s"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".75"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>']
    wall, bevel = {}, {}
    for side, runs in faces.items():
        d = "".join("M" + "L".join(f"{n(px)} {n(py)}" for px, py in r) for r in runs)
        defs.append(f'<path id="{key}{side}" fill="none" stroke-linejoin="round" d="{d}"/>')
        a = side / sides * 2 * math.pi
        nx, ny = math.cos(a), math.sin(a)          # outward, y points down
        # cyan light from the right, violet light from below and left
        c = mix("#141a4a", "#1fc4ea", max(0, nx) ** 1.2 * .95)
        c = mix(c, "#7a2df0", max(0, ny) * .85)
        c = mix(c, "#4a2bd0", max(0, -nx) * .7)
        wall[side] = c
        lit = -(nx * .45 + ny * .9)
        bevel[side] = ("#ffffff", max(0, lit) * .85) if lit > 0 else ("#1b1470", -lit * .6)
    out = []
    for i in range(layers, 0, -1):
        dark = (i / layers) ** 1.1 * .62
        strokes = "".join(f'<use href="#{key}{s}" stroke="{mix(c, "#070a1c", dark)}"/>' for s, c in wall.items())
        out.append(f'<g class="sway" style="--d:{n(i / layers * sway)}px" transform="translate(0 {n(i * step)})">'
                   f'<g class="s"><use href="#{key}f" fill="#0a0d26"/><g stroke-linecap="round" stroke-width="{n(step * 1.35)}">{strokes}</g></g></g>')
    w = x1 - x0
    rim = "".join(f'<use href="#{key}{s}" stroke="{c}" stroke-opacity="{o:.2f}"/>' for s, (c, o) in bevel.items())
    out.append(f'<use href="#{key}f" fill="url(#{key}g)"/>'
               f'<g clip-path="url(#{key}c)"><g stroke-width="{thick}">{rim}</g>'
               f'<g transform="skewX(-18)"><rect class="sheen" style="--w:{n(w * 1.9)}px" x="{n(x0 - w * .25)}" y="{n(y0 - 20)}" width="{n(w * .22)}" height="{n(y1 - y0 + 40)}" fill="url(#{key}s)"/></g></g>'
               f'<use href="#{key}f" fill="none" stroke="#e6fbff" stroke-opacity=".8" stroke-width=".9"/>')
    return "".join(defs), "".join(out)


SOLID_CSS = ("@keyframes sway{from{transform:translateX(calc(var(--d)*-1))}to{transform:translateX(var(--d))}}"
             ".s{animation:sway 5s cubic-bezier(.45,0,.55,1) infinite alternate}"
             "@keyframes sheen{0%,35%{transform:translateX(0)}75%,100%{transform:translateX(var(--w))}}"
             ".sheen{animation:sheen 7s ease-in-out infinite}")


def halo(polys, color, widest, opacity):
    """Neon glow made of stacked soft strokes. Much lighter to animate than a blur."""
    d = path(polys)
    return "".join(f'<path d="{d}" fill="none" stroke="{color}" stroke-linejoin="round" stroke-width="{n(widest * (i / 22) ** 1.4)}" stroke-opacity="{opacity}"/>'
                   for i in range(22, 1, -1))


# ---------------------------------------------------------------- panels

def hero(w):
    big = w == DESKTOP
    span = 640 if big else 328
    top = 128 if big else 104
    kern = {"AL": 0, " R": -20, "RA": -18, "AF": -8, "AH": 0, "SA": -22, "L ": -40}
    polys_all, defs, body, y = [], [], [], top
    boxes = []
    for i, line in enumerate(CFG["name_lines"]):
        natural = max(px for p in flatten(line, 0, 0, 1000, kern=kern) for px, _ in p) - min(
            px for p in flatten(line, 0, 0, 1000, kern=kern) for px, _ in p)
        size = min(span / natural * 1000, 212 if big else 120)
        cap = FONTS["hero"]["cap"] * size / 1000
        polys = flatten(line, 0, y + cap, size, kern=kern)
        lo, hi = min(p[0] for q in polys for p in q), max(p[0] for q in polys for p in q)
        dx = w / 2 - (lo + hi) / 2
        polys = [[(px + dx, py) for px, py in q] for q in polys]
        boxes.append((polys, (lo + dx, y, hi + dx, y + cap)))
        y += cap + (48 if big else 29)
    glow = ""
    for i, (polys, box) in enumerate(boxes):
        d, b = extrude(polys, f"n{i}", box, 24 if big else 16, 1.25 if big else 1.1, 17 if big else 9, 5 if big else 3)
        defs.append(d)
        body.append(b)
        glow += halo(polys, (CYAN, VIOLET)[i % 2], 78 if big else 42, .021)
    base = y + (12 if big else 8)

    # floor: perspective grid that fades toward the horizon
    ty = base + (44 if big else 38)
    h = round(ty + (54 if big else 46))
    hz = base - (70 if big else 50)
    grid = "".join(f'<path d="M{n(w/2 + i*w*.045)} {n(hz)}L{n(w/2 + i*w*.21)} {h}"/>' for i in range(-14, 15))
    grid += "".join(f'<path d="M0 {n(hz + (h-hz)*(j/9)**1.9)}H{w}"/>' for j in range(1, 9))
    defs.append(f'<linearGradient id="fl" gradientUnits="userSpaceOnUse" x1="0" y1="{n(hz)}" x2="0" y2="{h}"><stop stop-color="#4f7cff" stop-opacity="0"/><stop offset="1" stop-color="#6d6bff" stop-opacity=".36"/></linearGradient>')

    stars = ""
    for i in range(34 if big else 18):
        sx, sy = (i * 197.3 + 41) % w, (i * 83.7 + 23) % (hz * .95)
        stars += f'<circle class="star" style="animation-delay:-{i * .7 % 5:.1f}s" cx="{n(sx)}" cy="{n(sy)}" r="{(.8, 1.2, 1.6)[i % 3]}" fill="{("#fff", CYAN, "#c9a6ff")[i % 3]}"/>'

    # welcome label
    ws = 16 if big else 14
    ww = width(CFG["welcome"], ws, "body") + 58
    wx, wy, wh = w / 2 - ww / 2, 40 if big else 32, 38 if big else 34
    welcome = (f'<rect x="{n(wx)}" y="{wy}" width="{n(ww)}" height="{wh}" rx="{wh/2}" fill="url(#glass)" stroke="url(#neon)" stroke-opacity=".7"/>'
               f'<circle class="pulse" cx="{n(wx+21)}" cy="{wy+wh/2}" r="4.5" fill="{CYAN}"/>'
               + text(CFG["welcome"], wx + 37, wy + wh * .645, ws, "body"))

    # typed titles: a clip rectangle opens one character at a time
    ts = 25 if big else 19.5
    cw = .6 * ts
    lines, slot = CFG["typing"], 5
    total, typed, css = slot * len(lines), "", ""
    for i, s in enumerate(lines):
        lw, x = len(s) * cw, w / 2 - len(s) * cw / 2
        a = 100 / len(lines)
        t0, t1, t2, t3 = i * a, i * a + a * .36, i * a + a * .82, i * a + a * .97
        frames = lambda full: (f"0%,{t0:.2f}%{{transform:translateX(0);animation-timing-function:steps({len(s)})}}"
                               f"{t1:.2f}%,{t2:.2f}%{{transform:translateX({full}px);animation-timing-function:steps({len(s)})}}"
                               f"{t3:.2f}%,100%{{transform:translateX(0)}}")
        css += f"@keyframes t{i}{{{frames(n(lw))}}}.t{i}{{animation:t{i} {total}s infinite}}"
        vis0, vis1 = max(0, t0), min(100, (i + 1) * a)
        css += (f"@keyframes v{i}{{0%{{opacity:{int(i == 0)}}}" + (f"{vis0:.2f}%{{opacity:1}}" if i else "")
                + f"{vis1 - .01:.2f}%{{opacity:1}}{vis1:.2f}%,100%{{opacity:{int(vis1 == 100)}}}}}"
                f".v{i}{{animation:v{i} {total}s step-end infinite}}")
        rest = 0 if i == 0 else -lw         # with motion off, only the first title shows
        defs.append(f'<clipPath id="k{i}"><rect class="t{i}" x="{n(x - lw)}" y="{n(ty - ts)}" width="{n(lw)}" height="{n(ts * 1.5)}"/></clipPath>')
        typed += (f'<g class="v{i}" opacity="{int(i == 0)}"><g clip-path="url(#k{i})">{text(s, x, ty, ts, "mono", "#dff6ff")}</g>'
                  f'<rect class="t{i}" x="{n(x + 2)}" y="{n(ty - ts * .86)}" width="{n(ts * .1)}" height="{n(ts * 1.12)}" fill="{CYAN}"/></g>')
    css += "@media (prefers-reduced-motion:reduce){.t0{transform:translateX(" + n(len(lines[0]) * cw) + "px)}}"
    css += (SOLID_CSS + "@keyframes star{50%{opacity:.15}}.star{animation:star 5s ease-in-out infinite}"
            "@keyframes pulse{50%{opacity:.35}}.pulse{animation:pulse 2s ease-in-out infinite}"
            "@keyframes glow{from{opacity:.65}to{opacity:1}}.glow{animation:glow 3.4s ease-in-out infinite alternate}")
    name = " ".join(CFG["name_lines"]).title()
    return svg(w, h, f"{name}. {' and '.join(lines)}.",
               f'<g clip-path="url(#round)"><g stroke="url(#fl)" stroke-width="1" fill="none">{grid}</g>{stars}'
               f'<ellipse cx="{w/2}" cy="{n(base - 6)}" rx="{n(span*.62)}" ry="{26 if big else 16}" fill="url(#gv)"/>'
               f'<g class="glow">{glow}</g></g>{welcome}{"".join(body)}{typed}', "".join(defs), css)


def about(w):
    big, p, a = w == DESKTOP, pad(w), CFG["about"]
    size, lead = (18, 29) if big else (16, 25)
    body = heading("About me", w)
    top = 100 if big else 86
    facts = a["facts"]
    if big:
        para, end = paragraph(a["text"], p, top, size, 400, lead)
        body += para + text("Interests", p, end + 48, 15, "bold", INK)
        c, end = chips(a["interests"], p, end + 62, 400)
        fx, fy, fw = 480, 40, w - 480 - p
        fh = max(end - fy, 0)
        row = fh / len(facts)
        size_v = 20
    else:
        para, end = paragraph(a["text"], p, top, size, w - 2 * p, lead)
        body += para + text("Interests", p, end + 42, 15, "bold", INK)
        c, end = chips(a["interests"], p, end + 56, w - 2 * p, 14)
        fx, fy, fw, row, size_v = p, end + 26, w - 2 * p, 64, 17
        fh = row * len(facts)
        end = fy + fh
    body += c + tile(fx, fy, fw, fh, 18)
    for i, (k, v) in enumerate(facts):
        y = fy + i * row
        if i:
            body += f'<path d="M{n(fx+24)} {n(y)}H{n(fx+fw-24)}" stroke="#aebcff" stroke-opacity=".14"/>'
        body += text(k, fx + 24, y + row / 2 - 7, 14, "body", FAINT) + text(v, fx + 24, y + row / 2 + 18, size_v, "bold")
    return svg(w, round(end + (40 if big else 26)), "About me. " + a["text"] + " Interests: " + ", ".join(a["interests"]) + ".", body)


def skills(w):
    big, p = w == DESKTOP, pad(w)
    body, y = heading("Technical skills", w), 92 if big else 78
    css = "@keyframes float{50%{transform:translateY(-4px)}}.fl{animation:float 5s ease-in-out infinite}"
    k = 0
    cols = 4
    gap = 14 if big else 10
    for name, items in CFG["skills"]:
        body += text(name, p, y + 10, 16 if big else 15, "bold", SOFT)
        y += 28
        tw = (w - 2 * p - gap * (cols - 1)) / cols
        th = 104 if big else 88
        for i, (ic, label) in enumerate(items):
            x = p + i * (tw + gap)
            s = 42 if big else 32
            body += tile(x, y, tw, th)
            body += f'<path d="M{n(x+tw*.3)} {n(y)}H{n(x+tw*.7)}" stroke="url(#neon)" stroke-width="2" stroke-linecap="round"/>'.replace("url(#neon)", (CYAN, BLUE, VIOLET)[k % 3])
            body += f'<g class="fl" style="animation-delay:-{k * .9 % 5:.1f}s">{icon(ic, x + tw/2 - s/2, y + (19 if big else 17), s, "#f5f7ff" if ic == "github" else None)}</g>'
            body += text(label, x + tw / 2, y + th - (17 if big else 15), 15.5 if big else 13, "body", INK, "middle")
            k += 1
        y += th + (34 if big else 30)
    names = ". ".join(f"{g}: {', '.join(l for _, l in it)}" for g, it in CFG["skills"])
    return svg(w, round(y + 4), f"Technical skills. {names}.", body, css=css)


def cup_shape(x, y, k):
    """A coffee cup and saucer as polygons, clockwise like the font outlines."""
    arc = lambda cx, cy, r1, r2, a, b, m: [(cx + r1 * math.cos(math.radians(a + (b - a) * i / m)), cy + r2 * math.sin(math.radians(a + (b - a) * i / m))) for i in range(m + 1)]
    cup = [(0, 0), (70, 0), (70, 9)] + arc(72, 27, 21, 19, -85, 85, 10) + arc(38, 34, 30, 34, 25, 90, 6) + arc(32, 34, 32, 34, 90, 180, 8)
    hole = arc(71, 27, 10, 9, 90, -90, 8)
    dish = [(-10, 78), (82, 78), (72, 89), (0, 89)]
    return [[(x + a * k, y + b * k) for a, b in q] for q in (cup, hole, dish)]


def project(w, pr):
    big, p = w == DESKTOP, pad(w)
    art = 210 if big else 0
    x, limit = p + art + (26 if big else 0), w - 2 * p - art - (26 if big else 0)
    y = 62 if big else 178
    title = text(pr["name"], x, y, 26 if big else 22, "bold")
    para, end = paragraph(pr["text"], x, y + (34 if big else 31), 17 if big else 16, limit, 27 if big else 25)
    c, end = chips(pr["stack"], x, end + 22, limit)
    h = round(max(end + 34, 212 if big else 0))
    ax, ay, aw, ah = (24, 24, art + 6, h - 48) if big else (p, 22, w - 2 * p, 116)
    cx, cy = ax + aw / 2, ay + ah / 2
    if pr["art"] == "cup":
        k = 1.0 if big else .72
        polys = cup_shape(cx - 41 * k, cy - 48 * k, k)
        box = (cx - 50 * k, cy - 48 * k, cx + 52 * k, cy + 42 * k)
    else:
        s, size = {"code": "</>"}.get(pr["art"], pr["art"]), 92 if big else 72
        tw = width(s, size, "hero")
        polys = flatten(s, cx - tw / 2, cy + size * .28, size)
        box = (cx - tw / 2, cy - size * .4, cx + tw / 2, cy + size * .4)
    d, solid = extrude(polys, "p", box, 13, 1.1, 8, 3)
    body = tile(ax, ay, aw, ah, 16) + halo(polys, BLUE, 44, .026) + solid + title + para + c
    return svg(w, h, f"{pr['name']}. {pr['text']} Built with {', '.join(pr['stack'])}.", body, d, SOLID_CSS)


def learning(w):
    big, p = w == DESKTOP, pad(w)
    body, y = heading("Currently learning", w), 88 if big else 76
    items = CFG["learning"]
    gap = 16
    if big:
        tw = (w - 2 * p - gap * 2) / 3
        for i, (t, note, stack) in enumerate(items):
            x = p + i * (tw + gap)
            body += tile(x, y, tw, 172) + text(t, x + 20, y + 40, 16.5, "bold")
            body += paragraph(note, x + 20, y + 68, 15.5, tw - 40, 23)[0] + chips(stack, x + 20, y + 124, tw - 40, 13.5)[0]
        h = y + 172 + 38
    else:
        for t, note, stack in items:
            tw = w - 2 * p
            para, end = paragraph(note, p + 18, y + 60, 15, tw - 36, 22)
            c, end = chips(stack, p + 18, end + 14, tw - 36, 13.5)
            body += tile(p, y, tw, end - y + 18) + text(t, p + 18, y + 35, 18, "bold") + para + c
            y = end + 18 + 12
        h = y + 12
    return svg(w, round(h), "Currently learning. " + " ".join(f"{t}: {note} with {' and '.join(s)}." for t, note, s in items), body)


def divider(w):
    h = 34 if w == DESKTOP else 26
    css = f"@keyframes run{{from{{transform:translateX(-{w*.3:.0f}px)}}to{{transform:translateX({w}px)}}}}.run{{animation:run 5s cubic-bezier(.5,0,.5,1) infinite}}"
    defs = (f'<linearGradient id="ln"><stop stop-color="{CYAN}" stop-opacity="0"/><stop offset=".3" stop-color="{CYAN}" stop-opacity=".55"/><stop offset=".7" stop-color="{VIOLET}" stop-opacity=".55"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></linearGradient>'
            f'<linearGradient id="bm"><stop stop-color="{BLUE}" stop-opacity="0"/><stop offset=".85" stop-color="{CYAN}"/><stop offset="1" stop-color="#fff"/></linearGradient>')
    return svg(w, h, "", f'<rect y="{h/2-.5}" width="{w}" height="1" fill="url(#ln)"/><g class="run"><rect y="{h/2-1.25}" width="{w*.24:.0f}" height="2.5" rx="1.25" fill="url(#bm)"/></g>', defs, css, frame=False)


def footer(w):
    big = w == DESKTOP
    h = 150 if big else 124
    wave = lambda amp, base, ph: f"M0 {h}V{base}" + "".join(
        f"L{x} {n(base + amp * math.sin(x / w * 2 * math.pi + ph))}" for x in range(0, w * 2 + 1, 12)) + f"V{h}Z"
    css = f"@keyframes drift{{to{{transform:translateX(-{w}px)}}}}.w{{animation:drift 14s linear infinite}}.w2{{animation-duration:21s}}"
    body = ('<g clip-path="url(#round)">'
            f'<path class="w w2" d="{wave(13, h*.72, 1)}" fill="{VIOLET}" fill-opacity=".22"/>'
            f'<path class="w" d="{wave(10, h*.8, 3)}" fill="{BLUE}" fill-opacity=".3"/>'
            f'<path class="w w2" d="{wave(7, h*.89, 5)}" fill="{CYAN}" fill-opacity=".3"/></g>'
            + text(CFG["footer"], w / 2, h * .42, 24 if big else 20, "bold", INK, "middle"))
    return svg(w, h, CFG["footer"], body, css=css)


LINKS = [("github", "GitHub"), ("linkedin", "LinkedIn"), ("facebook", "Facebook"), ("instagram", "Instagram"), ("email", "Email"), ("portfolio", "Portfolio")]


def button(key, label):
    w, h = 150, 52
    if key == "email":
        ic = f'<g fill="none" stroke="{INK}" stroke-width="1.9" stroke-linejoin="round" stroke-linecap="round"><rect x="19" y="18" width="22" height="16.5" rx="3"/><path d="M20 20.5l10 7.5 10-7.5"/></g>'
    elif key == "portfolio":
        ic = f'<g fill="none" stroke="{INK}" stroke-width="1.8"><circle cx="30" cy="26" r="10.5"/><ellipse cx="30" cy="26" rx="4.6" ry="10.5"/><path d="M19.5 26h21"/></g>'
    else:
        ic = icon(key, 19, 15, 22, INK)
    body = (f'<rect width="{w}" height="{h}" rx="14" fill="url(#bg)"/><rect x=".75" y=".75" width="{w-1.5}" height="{h-1.5}" rx="13.3" fill="url(#glass)" stroke="url(#edge)" stroke-width="1.5"/>'
            + ic + text(label, 52, 31.5, 16, "bold"))
    return svg(w, h, label, body, frame=False)


# ---------------------------------------------------------------- live GitHub numbers

def ask(query):
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": query}).encode(),
                                 {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "profile-readme"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    if data.get("errors"):
        sys.exit(f"GitHub returned an error: {data['errors']}")
    return data["data"]["user"]


def fetch():
    login = json.dumps(CFG["username"])
    repos, stars, langs, after = 0, 0, {}, "null"
    while True:
        u = ask(f"""{{user(login:{login}){{contributionsCollection{{contributionYears}}
          repositories(first:100,after:{after},ownerAffiliations:OWNER,privacy:PUBLIC){{totalCount pageInfo{{hasNextPage endCursor}}
          nodes{{isFork stargazerCount languages(first:20){{edges{{size node{{name}}}}}}}}}}}}}}""")
        r = u["repositories"]
        repos = r["totalCount"]
        for node in r["nodes"]:
            stars += node["stargazerCount"]
            if not node["isFork"]:
                for e in node["languages"]["edges"]:
                    langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
        if not r["pageInfo"]["hasNextPage"]:
            break
        after = json.dumps(r["pageInfo"]["endCursor"])
    today = dt.datetime.now(dt.timezone.utc).date()
    parts = [f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z"){{...c}}'
             for y in u["contributionsCollection"]["contributionYears"]]
    u = ask(f"{{user(login:{login}){{{' '.join(parts)}}}}} fragment c on ContributionsCollection"
            "{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}")
    days, total = {}, 0
    for c in u.values():
        total += c["contributionCalendar"]["totalContributions"]
        for wk in c["contributionCalendar"]["weeks"]:
            for d in wk["contributionDays"]:
                if d["date"] <= today.isoformat():
                    days[d["date"]] = d["contributionCount"]
    return {"repos": repos, "stars": stars, "langs": langs, "total": total, "days": days, "today": today.isoformat()}


def streaks(days, today):
    """Longest and current runs of days with a contribution, as (length, first, last)."""
    one, best, run, cur = dt.timedelta(1), (0, None, None), (0, None, None), (0, None, None)
    if days:
        d = dt.date.fromisoformat(min(days))
        while d <= today:
            if days.get(d.isoformat()):
                run = (run[0] + 1, run[1] or d, d)
                if run[0] > best[0]:
                    best = run
            else:
                run = (0, None, None)
            if d == today - one or (d == today and run[0]):
                cur = run                      # a day that is still going does not end a streak
            d += one
    return cur, best


def day(d, year=False):
    return f"{d.day} {d:%b}" + (f" {d.year}" if year else "")


def span(run):
    return f"{day(run[1])} – {day(run[2], True)}" if run[0] else "No streak right now"


def figures(w, title, items, alt):
    """Three equal tiles with one large number each."""
    big, p, gap = w == DESKTOP, pad(w), 16
    body, y = heading(title, w), 84 if big else 74
    for i, (value, label, note) in enumerate(items):
        if big:
            tw, th = (w - 2 * p - 2 * gap) / 3, 128
            x = p + i * (tw + gap)
            body += (tile(x, y, tw, th) + text(value, x + 20, y + 56, 40, "bold", "url(#neon)" if len(value) > 1 else CYAN)
                     + text(label, x + 20, y + 84, 16, "bold") + text(note, x + 20, y + 106, 13.5, "body", FAINT))
        else:
            tw, th = w - 2 * p, 78
            body += (tile(p, y, tw, th) + text(label, p + 18, y + 35, 16, "bold") + text(note, p + 18, y + 57, 13.5, "body", FAINT)
                     + text(value, p + tw - 18, y + 51, 34, "bold", CYAN, "end"))
            y += th + 12
    return svg(w, 250 if big else round(y + 12), alt, body)


LANG_COLORS = ["#8b5cf6", "#0d9fbf", "#c2820a", "#d946a6", "#3b82f6"]


def languages(w, langs):
    big, p = w == DESKTOP, pad(w)
    ranked = sorted(langs.items(), key=lambda kv: -kv[1])
    total = sum(langs.values()) or 1
    rows = [(k, v / total, LANG_COLORS[i]) for i, (k, v) in enumerate(ranked[:5])]
    if len(ranked) > 5:
        rows.append(("Other", sum(v for _, v in ranked[5:]) / total, "#65708f"))
    body, y = heading("Most used languages", w), 88 if big else 78
    full, x = w - 2 * p, p
    body += f'<clipPath id="bar"><rect x="{p}" y="{y}" width="{full}" height="16" rx="8"/></clipPath><g clip-path="url(#bar)">'
    for _, share, color in rows:
        body += f'<rect x="{n(x)}" y="{y}" width="{n(max(share * full - 2, 1))}" height="16" fill="{color}"/>'
        x += share * full
    body += "</g>"
    cols = 3 if big else 2
    cw = full / cols
    for i, (name, share, color) in enumerate(rows):
        cx, cy = p + i % cols * cw, y + 54 + i // cols * 38
        body += (f'<circle cx="{n(cx+6)}" cy="{n(cy-5)}" r="6" fill="{color}"/>' + text(name, cx + 22, cy, 16 if big else 15, "bold")
                 + text(f"{share * 100:.1f}%", cx + 30 + width(name, 16 if big else 15, "bold"), cy, 15 if big else 14, "body", SOFT))
    h = 250 if big else y + 54 + (math.ceil(len(rows) / 2) - 1) * 38 + 60
    body += text("By code size in public repositories", p, h - 26, 13.5, "body", FAINT)
    return svg(w, h, "Most used languages: " + ", ".join(f"{k} {s * 100:.1f}%" for k, s, _ in rows) + ".", body)


RAMP = ["#1b2450", "#1d4ed8", "#2f80f5", "#38b6f5", "#8af0ff"]     # one hue, darker to lighter


def activity(w, data):
    """A year (half a year on phones) of contributions as a 3D city, then weekly totals."""
    big, p = w == DESKTOP, pad(w)
    today = dt.date.fromisoformat(data["today"])
    weeks = 53 if big else 27
    start = today - dt.timedelta((today.weekday() + 1) % 7 + 7 * (weeks - 1))
    count = lambda d: data["days"].get(d.isoformat(), 0)
    grid = [[(start + dt.timedelta(7 * i + j)) for j in range(7)] for i in range(weeks)]
    shown = [count(d) for wk in grid for d in wk if d <= today]
    peak = max(shown + [1])
    ux, uy, vx, vy = (13.1, 2.3, -7.6, 6.4) if big else (12, 2.1, -6.2, 5.6)
    ox, oy = p + 7 * -vx, 156 if big else 140
    tall = 74 if big else 58
    body = heading("Contribution activity", w)
    body += text(f"{sum(shown):,} contributions in the last {'12' if big else '6'} months", p, 86 if big else 76, 16 if big else 15, "body", SOFT)
    tops = {}
    for i, wk in enumerate(grid):
        for j, d in enumerate(wk):
            if d > today:
                continue
            c = count(d)
            level = 0 if not c else min(4, 1 + int(3.999 * c / peak))
            z = 2 if not c else 8 + (tall - 8) * math.sqrt(c / peak)
            x, y = ox + i * ux + j * vx, oy + i * uy + j * vy
            g = .84
            A, B = (x, y - z), (x + ux * g, y + uy * g - z)
            C, D = (B[0] + vx * g, B[1] + vy * g), (A[0] + vx * g, A[1] + vy * g)
            quad = lambda *q: "M" + "L".join(f"{n(a)} {n(b)}" for a, b in q) + "Z"
            down = lambda q: (q[0], q[1] + z)
            col = RAMP[level]
            body += (f'<path fill="{mix(col, "#05071a", .62)}" d="{quad(D, C, down(C), down(D))}"/>'
                     f'<path fill="{mix(col, "#05071a", .38)}" d="{quad(B, C, down(C), down(B))}"/>'
                     f'<path fill="{col}" d="{quad(A, B, C, D)}"/>')
    month, lastx = None, -99
    for i, wk in enumerate(grid):
        if wk[0].month != month:
            month = wk[0].month
            x, y = ox + i * ux + 7.6 * vx, oy + i * uy + 7.6 * vy + 14
            if x - lastx > 34 and i < weeks - 2:
                body += text(f"{wk[0]:%b}", x, y, 12.5, "body", FAINT)
                lastx = x

    # weekly totals: one line on one axis
    y0 = oy + weeks * uy + 7 * vy + (62 if big else 54)
    body += text("Contributions per week", p, y0, 16 if big else 15, "bold")
    ch, left, right = (110 if big else 96), p + 30, w - p - 6
    base = y0 + 24 + ch
    totals = [sum(count(d) for d in wk) for wk in grid]
    raw = max(totals + [4])
    mag = 10 ** math.floor(math.log10(raw / 2))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag * 2 >= raw and (m * mag) % 1 == 0)
    peak_y = step * 2
    for k in (0, 1, 2):
        gy = base - ch * k / 2
        body += f'<path d="M{left} {n(gy)}H{right}" stroke="#aebcff" stroke-opacity="{.26 if not k else .1}"/>' + text(f"{step * k:g}", left - 8, gy + 4.5, 12.5, "body", FAINT, "end")
    pts = [(left + i * (right - left) / (weeks - 1), base - ch * t / peak_y) for i, t in enumerate(totals)]
    line = "M" + "L".join(f"{n(a)} {n(b)}" for a, b in pts)
    body += (f'<path d="{line}L{right} {n(base)}L{left} {n(base)}Z" fill="url(#ar)"/>'
             f'<path id="wk" d="{line}" fill="none" stroke="{CYAN}" stroke-width="2" stroke-linejoin="round"/>'
             f'<path class="dash" d="{line}" pathLength="100" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-dasharray="3 97"/>')
    top = max(range(weeks), key=lambda i: totals[i])
    if totals[top]:
        tx, tyy = pts[top]
        anchor = "end" if tx > right - 60 else "start"
        body += (f'<circle cx="{n(tx)}" cy="{n(tyy)}" r="4.5" fill="{CYAN}" stroke="{SURFACE}" stroke-width="2"/>'
                 + text(f"{totals[top]} in one week", tx + (-10 if anchor == "end" else 10), tyy + 5 if tyy < base - ch + 12 else tyy - 8, 13, "body", INK, anchor))
    body += text(day(grid[0][0], True), left, base + 22, 12.5, "body", FAINT) + text(day(today, True), right, base + 22, 12.5, "body", FAINT, "end")
    defs = f'<linearGradient id="ar" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{BLUE}" stop-opacity=".4"/><stop offset="1" stop-color="{BLUE}" stop-opacity="0"/></linearGradient>'
    css = "@keyframes dash{from{stroke-dashoffset:3}to{stroke-dashoffset:-97}}.dash{animation:dash 7s linear infinite}@media (prefers-reduced-motion:reduce){.dash{display:none}}"
    return svg(w, round(base + (50 if big else 42)), f"Contribution activity: {sum(shown)} contributions shown, up to {today}.", body, defs, css)


def waiting(w, title):
    """Shown only until the workflow has run once. Never invents a number."""
    big = w == DESKTOP
    body = heading(title, w) + text("Live numbers appear after the first workflow run.", pad(w), 98 if big else 86, 16 if big else 14, "body", SOFT)
    return svg(w, 140 if big else 118, f"{title}: waiting for the first update.", body)


def draw_stats(data):
    today = dt.date.fromisoformat(data["today"])
    cur, best = streaks(data["days"], today)
    active = sum(1 for v in data["days"].values() if v)
    first = min((d for d, v in data["days"].items() if v), default=None)
    since = f"Since {dt.date.fromisoformat(first):%b %Y}" if first else "All time"
    f = lambda v: f"{v:,}"
    unit = lambda v: f"{v} day" + ("" if v == 1 else "s")
    both("stats", figures, "GitHub statistics", [
        (f(data["total"]), "Contributions", since), (f(data["stars"]), "Stars earned", "Across public repositories"),
        (f(data["repos"]), "Public repositories", f"Updated {day(today, True)}")],
        f"GitHub statistics: {data['total']} contributions, {data['stars']} stars, {data['repos']} public repositories.")
    both("streak", figures, "Contribution streak", [
        (unit(cur[0]), "Current streak", span(cur)), (unit(best[0]), "Longest streak", span(best) if best[0] else "Not started"),
        (unit(active), "Active days", since)],
        f"Contribution streak: current {cur[0]} days, longest {best[0]} days.")
    both("languages", languages, data["langs"])
    both("activity", activity, data)


def main():
    both("hero", hero)
    both("about", about)
    both("skills", skills)
    for pr in CFG["projects"]:
        both(f"project-{pr['id']}", project, pr)
    both("learning", learning)
    both("divider", divider)
    both("footer", footer)
    for key, label in LINKS:
        save(f"link-{key}", button(key, label))
    if "--stats" in sys.argv:
        draw_stats(fetch())
    else:
        for name, title in (("stats", "GitHub statistics"), ("streak", "Contribution streak"), ("languages", "Most used languages"), ("activity", "Contribution activity")):
            if not (OUT / f"{name}.svg").exists():
                both(name, waiting, title)


if __name__ == "__main__":
    main()

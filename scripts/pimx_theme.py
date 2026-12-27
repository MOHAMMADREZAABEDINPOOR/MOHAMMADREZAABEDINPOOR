#!/usr/bin/env python3
"""PIMX painter.

Every SVG on the profile is drawn once in a neutral base palette and kept in theme/src/.
This script paints all of them into assets/pimx/ with the PIMX look: Ink & Paper, night edition.

  python scripts/pimx_theme.py     # repaint assets/pimx from theme/src
"""
import glob, json, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(ROOT, "theme", "src")
OUT = os.path.join(ROOT, "assets", "pimx")
CFG = os.path.join(ROOT, "data", "theme.json")

ROLES = ["bg", "panel", "surf", "line", "text", "text2", "dim", "faint", "a1", "a2", "a3", "a4", "a5", "a6"]
ACC = ["a1", "a2", "a3", "a4", "a5", "a6"]

# The base palette: every source SVG is drawn with exactly these colours.
BASE = {"bg": "#07080B", "panel": "#0D0F14", "surf": "#14181F", "line": "#1C2029", "text": "#EDE6D6", "text2": "#C9C3B6",
        "dim": "#8A8F98", "faint": "#4A505C", "a1": "#7CF5C8", "a2": "#FFB547", "a3": "#FF6B5B", "a4": "#6CC4FF",
        "a5": "#B59CFF", "a6": "#D9CDB4"}

def P(name, label, mode, bg, panel, line, text, accents):
    return {"name": name, "label": label, "mode": mode, "bg": bg, "panel": panel, "line": line, "text": text,
            **{f"a{i+1}": c for i, c in enumerate(accents)}}

PALETTES = [
    # Ink & Paper, inverted for a dark page: black paper, white ink, red and blue pen.
    P("ink-night", "Ink & Paper · Night", "dark", "#0A0A0A", "#111111", "#262626", "#F5F5F5",
      ["#FAFAFA", "#EF4444", "#3B82F6", "#A3A3A3", "#22C55E", "#737373"]),
]
BYNAME = {p["name"]: p for p in PALETTES}

# ------------------------------------------------------------------ colour maths
def rgb(h):
    h = h.lstrip("#")
    if len(h) == 3: h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def hx(c): return "#%02X%02X%02X" % tuple(max(0, min(255, round(v))) for v in c)
def mix(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))

def full(p):
    """Fill in derived roles for a palette."""
    q = dict(p)
    bg, panel, line, text = rgb(q["bg"]), rgb(q["panel"]), rgb(q["line"]), rgb(q["text"])
    q.setdefault("surf", hx(mix(panel, line, .45)))
    q.setdefault("text2", hx(mix(text, bg, .18)))
    q.setdefault("dim", hx(mix(text, bg, .45)))
    q.setdefault("faint", hx(mix(text, bg, .68)))
    q["glint"] = "#FFFFFF" if p["mode"] == "dark" else q["text"]
    q["shade"] = "#000000" if p["mode"] == "dark" else q["bg"]
    return q

_B = {k: rgb(v) for k, v in BASE.items()}
_CACHE = {}

def decompose(h):
    """Express a colour as (roleA, roleB, t): the closest mix of two base roles."""
    h = h.upper()
    if h in _CACHE: return _CACHE[h]
    c = rgb(h)
    if c == (255, 255, 255): r = ("glint", "glint", 0)
    elif c == (0, 0, 0): r = ("shade", "shade", 0)
    else:
        best = None
        anchors = ["bg", "panel", "text"]
        for a in anchors:
            for b in ROLES:
                for i in range(0, 41):
                    t = i / 40
                    m = mix(_B[a], _B[b], t)
                    e = sum((m[j] - c[j]) ** 2 for j in range(3))
                    if best is None or e < best[0] - 1e-9: best = (e, a, b, t)
        for b in ROLES:
            e = sum((_B[b][j] - c[j]) ** 2 for j in range(3))
            if e <= best[0]: best = (e, b, b, 0)
        r = best[1:]
    _CACHE[h] = r
    return r

COLOR_ATTR = re.compile(r'((?:fill|stroke|stop-color|flood-color|lighting-color|color)\s*[=:]\s*"?)(#[0-9A-Fa-f]{6}|#[0-9A-Fa-f]{3})(?![0-9A-Fa-f])')

def recolor(svg, pal):
    q = full(pal)
    Q = {k: rgb(v) for k, v in q.items() if k in ROLES or k in ("glint", "shade")}
    def sub(m):
        a, b, t = decompose(m.group(2))
        return m.group(1) + hx(mix(Q[a], Q[b], t))
    # one single pass: 6-digit hex anywhere, 3-digit hex only as an attribute value (ids like #bc0 stay intact)
    def one(m):
        h = m.group(1) or m.group(3)
        a_, b_, t = decompose(h)
        new = hx(mix(Q[a_], Q[b_], t))
        return (m.group(2) + new) if m.group(3) else new
    return re.sub(r'(?<![\w/])(#[0-9A-Fa-f]{6})(?![0-9A-Fa-f\w])|((?:fill|stroke|stop-color|color)=")(#[0-9A-Fa-f]{3})(?=")', one, svg)

# ------------------------------------------------------------------ gallery
def esc(s): return s.replace("&", "&amp;").replace("<", "&lt;")

def gallery(active):
    q = full(active)
    W, cols = 1200, 4
    cw, ch, gap = 272, 118, 14
    rows = (len(PALETTES) + cols - 1) // cols
    H = 150 + rows * (ch + gap) + 30
    MONO = "'JetBrains Mono',Consolas,Menlo,monospace"
    SANS = "'Space Grotesk','Segoe UI',Inter,Arial,sans-serif"
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Colour themes">',
         f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="14" fill="{q["bg"]}" stroke="{q["line"]}"/>',
         f'<text x="40" y="50" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="1.6" fill="{q["a1"]}">COLOUR THEMES  ·  {len(PALETTES)} PALETTES  ·  ONE CLICK REPAINTS EVERYTHING</text>',
         f'<text x="40" y="92" font-family="{SANS}" font-size="26" font-weight="700" fill="{q["text"]}">Now showing: {esc(active["label"])}</text>',
         f'<text x="40" y="118" font-family="{SANS}" font-size="14" fill="{q["dim"]}">Actions  →  PIMX theme  →  Run workflow  →  pick a palette from the dropdown. Every image on this page is repainted.</text>']
    for i, p in enumerate(PALETTES):
        f = full(p)
        x = 40 + (i % cols) * (cw + gap); y = 146 + (i // cols) * (ch + gap)
        on = p["name"] == active["name"]
        o.append(f'<g transform="translate({x},{y})"><rect width="{cw}" height="{ch}" rx="12" fill="{f["bg"]}" stroke="{q["a1"] if on else q["line"]}" stroke-width="{2.5 if on else 1}"/>')
        o.append(f'<rect x="12" y="12" width="{cw-24}" height="44" rx="8" fill="{f["panel"]}" stroke="{f["line"]}"/>')
        o.append(f'<text x="24" y="40" font-family="{SANS}" font-size="15" font-weight="700" fill="{f["text"]}">{esc(p["label"])}</text>')
        for j, a in enumerate(ACC):
            o.append(f'<circle cx="{24 + j*22}" cy="82" r="8" fill="{f[a]}"/>')
        o.append(f'<rect x="{24+6*22}" y="74" width="16" height="16" rx="4" fill="{f["text"]}"/><rect x="{24+6*22+20}" y="74" width="16" height="16" rx="4" fill="{f["dim"]}" />')
        o.append(f'<text x="24" y="{ch-8}" font-family="{MONO}" font-size="10" fill="{f["dim"]}">{p["name"]}  ·  {p["mode"]}</text>')
        if on:
            o.append(f'<text x="{cw-14}" y="{ch-8}" text-anchor="end" font-family="{MONO}" font-size="10" font-weight="700" fill="{f["a1"]}">ACTIVE</text>')
            o.append(f'<circle cx="{cw-18}" cy="22" r="4" fill="{f["a1"]}"><animate attributeName="opacity" values="1;.2;1" dur="1.4s" repeatCount="indefinite"/></circle>')
        o.append('</g>')
    o.append('</svg>')
    return "".join(o)

# ------------------------------------------------------------------ main
def current():
    try: return json.load(open(CFG, encoding="utf-8")).get("theme", "ink-night")
    except Exception: return "ink-night"

def apply(name):
    if name not in BYNAME:
        sys.exit(f"unknown theme '{name}'. try --list")
    pal = BYNAME[name]
    os.makedirs(OUT, exist_ok=True)
    n = 0
    for f in sorted(glob.glob(os.path.join(SRC, "*.svg"))):
        s = open(f, encoding="utf-8").read()
        open(os.path.join(OUT, os.path.basename(f)), "w", encoding="utf-8").write(recolor(s, pal)); n += 1
    os.makedirs(os.path.dirname(CFG), exist_ok=True)
    json.dump({"theme": name}, open(CFG, "w", encoding="utf-8"), indent=1)
    print(f"theme={name} repainted={n}")

def snake(name):
    q = full(BYNAME[name])
    b, a = rgb(q["panel"]), rgb(q["a1"])
    dots = ",".join(hx(mix(b, a, t)) for t in (0, .25, .5, .75, 1))
    return f"color_snake={q['a2']}&color_dots={dots}"

if __name__ == "__main__":
    a = sys.argv[1:]
    if "--list" in a:
        for p in PALETTES: print(f"{p['name']:14} {p['mode']:5} {p['label']}")
    elif "--snake" in a:
        print(snake(current()))
    elif "--theme" in a:
        apply(a[a.index("--theme") + 1])
    else:
        apply(current())

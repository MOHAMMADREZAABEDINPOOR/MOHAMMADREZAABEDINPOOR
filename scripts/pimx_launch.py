#!/usr/bin/env python3
"""PIMX launch pad — visitors put a satellite into orbit by opening an issue.

Triggered by .github/workflows/pimx-launch.yml when an issue titled "launch | <message>" is opened.
Updates data/orbit.json, re-renders assets/pimx/orbit.svg and the launch log in README.md.
Can also be run with --render to just redraw from data/orbit.json.
"""
import base64, datetime, html, json, math, os, re, sys, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "data", "orbit.json")
SVG = os.path.join(ROOT, "theme", "src", "orbit.svg")
README = os.path.join(ROOT, "README.md")
MAX_SATS = 36

INK, PANEL, LINE, PAPER, DIM, FAINT = "#07080B", "#0D0F14", "#1C2029", "#EDE6D6", "#8A8F98", "#4A505C"
COLS = ["#7CF5C8", "#6CC4FF", "#FFB547", "#FF6B5B", "#EDE6D6"]
MONO = "'JetBrains Mono',Consolas,'SFMono-Regular',Menlo,monospace"
SANS = "'Segoe UI',Inter,Ubuntu,'Helvetica Neue',Arial,sans-serif"

def esc(s): return html.escape(str(s), quote=True)

def clean(msg):
    msg = re.sub(r"[`*_<>\[\]|#\\]", "", msg or "").strip()
    msg = re.sub(r"https?://\S+", "", msg)
    msg = re.sub(r"\s+", " ", msg)
    return msg[:60]

def avatar_b64(login):
    try:
        req = urllib.request.Request(f"https://github.com/{login}.png?size=72", headers={"User-Agent": "pimx-launch"})
        with urllib.request.urlopen(req, timeout=20) as r:
            ct = r.headers.get("content-type", "image/png").split(";")[0]
            return f"data:{ct};base64," + base64.b64encode(r.read()).decode()
    except Exception:
        return None

def load():
    if os.path.exists(DATA):
        return json.load(open(DATA, encoding="utf-8"))
    return {"launches": 0, "sats": []}

def save(d):
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    json.dump(d, open(DATA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def render(d):
    import random
    W, H = 1200, 640
    cx, cy = 470, 330
    sats = d["sats"][:MAX_SATS]
    rnd = random.Random(7)
    o = []
    o.append(f'''<defs>
<radialGradient id="pl" cx="36%" cy="30%" r="75%"><stop offset="0" stop-color="#2B6656"/><stop offset=".5" stop-color="#14181F"/><stop offset="1" stop-color="{INK}"/></radialGradient>
<radialGradient id="at" cx="50%" cy="50%" r="50%"><stop offset=".74" stop-color="#7CF5C8" stop-opacity="0"/><stop offset=".86" stop-color="#7CF5C8" stop-opacity=".3"/><stop offset="1" stop-color="#7CF5C8" stop-opacity="0"/></radialGradient>
<radialGradient id="neb" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#B59CFF" stop-opacity=".16"/><stop offset="1" stop-color="#B59CFF" stop-opacity="0"/></radialGradient>
<radialGradient id="neb2" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#6CC4FF" stop-opacity=".12"/><stop offset="1" stop-color="#6CC4FF" stop-opacity="0"/></radialGradient>
<linearGradient id="beam" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#FFB547" stop-opacity=".7"/><stop offset="1" stop-color="#FFB547" stop-opacity="0"/></linearGradient>
<clipPath id="front"><rect x="0" y="{cy}" width="{W}" height="{H}"/></clipPath><clipPath id="back"><rect x="0" y="0" width="{W}" height="{cy}"/></clipPath>
</defs>''')
    o.append(f'<ellipse cx="200" cy="140" rx="260" ry="160" fill="url(#neb)"/><ellipse cx="760" cy="520" rx="300" ry="170" fill="url(#neb2)"/>')
    for _ in range(170):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H); dur = rnd.uniform(2.5, 7)
        o.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{rnd.choice([.5,.8,1.1,1.4])}" fill="#fff" opacity=".3"><animate attributeName="opacity" values=".08;.8;.08" dur="{dur:.1f}s" begin="{rnd.uniform(0,4):.1f}s" repeatCount="indefinite"/></circle>')
    # shooting star
    o.append('<path d="M0,0 l-70,22" stroke="#fff" stroke-width="1.5" stroke-linecap="round" opacity="0"><animateMotion dur="7s" repeatCount="indefinite" path="M1100,40 L700,165" keyPoints="0;1;1" keyTimes="0;.12;1"/><animate attributeName="opacity" values="0;.8;0;0" keyTimes="0;.06;.12;1" dur="7s" repeatCount="indefinite"/></path>')
    rings = [(190, 60, -8, 26, 8), (275, 92, 6, 40, 12), (360, 126, -4, 58, 16)]
    # planet ring (back half)
    ring = f'<ellipse cx="{cx}" cy="{cy}" rx="150" ry="34" fill="none" stroke="#D9CDB4" stroke-opacity=".35" stroke-width="10"/><ellipse cx="{cx}" cy="{cy}" rx="168" ry="39" fill="none" stroke="#FFB547" stroke-opacity=".25" stroke-width="3"/>'
    o.append(f'<g clip-path="url(#back)" transform="rotate(-12 {cx} {cy})">{ring}</g>')
    for rx, ry, rot, dur, _ in rings:
        o.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" transform="rotate({rot} {cx} {cy})" fill="none" stroke="#7CF5C8" stroke-opacity=".12" stroke-dasharray="2 6"/>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="128" fill="url(#at)"><animate attributeName="r" values="122;134;122" dur="5s" repeatCount="indefinite"/></circle><circle cx="{cx}" cy="{cy}" r="96" fill="url(#pl)"/>')
    # planet surface bands drifting
    o.append(f'<clipPath id="pc"><circle cx="{cx}" cy="{cy}" r="96"/></clipPath><g clip-path="url(#pc)" opacity=".35">' + "".join(
        f'<ellipse cx="{cx}" cy="{cy-60+i*24}" rx="140" ry="6" fill="#7CF5C8" opacity="{.15+.1*(i%2):.2f}"><animate attributeName="cx" values="{cx-30};{cx+30};{cx-30}" dur="{14+i*3}s" repeatCount="indefinite"/></ellipse>' for i in range(6)) + '</g>')
    o.append(f'<text x="{cx}" y="{cy+11}" text-anchor="middle" font-family="{SANS}" font-weight="900" font-size="32" fill="{PAPER}" letter-spacing="3">PIMX</text>')
    o.append(f'<g clip-path="url(#front)" transform="rotate(-12 {cx} {cy})">{ring}</g>')
    idx = 0
    for ri, (rx, ry, rot, dur, per) in enumerate(rings):
        group = sats[idx: idx + per]; idx += per
        n = max(len(group), 1)
        path = f"M{rx},0 A{rx},{ry} 0 1,1 {-rx},0 A{rx},{ry} 0 1,1 {rx},0"
        if not group and ri == 2 and not sats[1:]:
            pass
        for k, s in enumerate(group):
            col = COLS[(ri + k) % len(COLS)]
            begin = -dur * k / n
            av = s.get("avatar")
            clip = f"c{ri}_{k}"
            img = (f'<clipPath id="{clip}"><circle r="15"/></clipPath><image href="{av}" x="-15" y="-15" width="30" height="30" clip-path="url(#{clip})"/>' if av
                   else f'<circle r="15" fill="{PANEL}"/><text y="5" text-anchor="middle" font-family="{MONO}" font-size="13" fill="{col}">{esc(s["login"][0].upper())}</text>')
            o.append(f'''<g transform="translate({cx},{cy}) rotate({rot})"><g><g transform="rotate({-rot})">
<rect x="-34" y="-4" width="14" height="8" rx="1" fill="{col}" opacity=".6"/><rect x="20" y="-4" width="14" height="8" rx="1" fill="{col}" opacity=".6"/>
<circle r="24" fill="{col}" opacity=".12"><animate attributeName="r" values="18;28;18" dur="2s" repeatCount="indefinite"/></circle>
<circle r="17" fill="{INK}" stroke="{col}" stroke-width="2"/>{img}
<rect x="-46" y="22" width="92" height="15" rx="7.5" fill="{INK}" stroke="{col}" stroke-opacity=".5"/>
<text y="33" text-anchor="middle" font-family="{MONO}" font-size="9" font-weight="700" fill="{col}">@{esc(s["login"][:12])}</text></g>
<animateMotion dur="{dur}s" begin="{begin:.2f}s" repeatCount="indefinite" path="{path}"/></g></g>''')
    # empty slots invite visitors
    free = max(0, 6 - len(sats))
    for k in range(free):
        rx, ry, rot, dur, _ = rings[2]
        path = f"M{rx},0 A{rx},{ry} 0 1,1 {-rx},0 A{rx},{ry} 0 1,1 {rx},0"
        o.append(f'<g transform="translate({cx},{cy}) rotate({rot})"><g><g transform="rotate({-rot})"><circle r="16" fill="none" stroke="{DIM}" stroke-dasharray="3 4"/><text y="4" text-anchor="middle" font-family="{MONO}" font-size="12" font-weight="700" fill="{DIM}">?</text>'
                 f'<text y="32" text-anchor="middle" font-family="{MONO}" font-size="8.5" fill="{FAINT}">free slot</text></g><animateMotion dur="{dur}s" begin="{-dur*(k+.5)/free:.2f}s" repeatCount="indefinite" path="{path}"/></g></g>')
    # launch tower + rocket
    tx, ty = 120, 560
    o.append(f'<path d="M0,{ty+10} H{W}" stroke="{LINE}"/><rect x="{tx-50}" y="{ty}" width="100" height="10" fill="{LINE}"/>')
    o.append(f'<g stroke="{DIM}" stroke-opacity=".6" fill="none"><path d="M{tx-34},{ty} V{ty-120} M{tx-20},{ty} V{ty-120}"/>' + "".join(f'<path d="M{tx-34},{ty-i*15} L{tx-20},{ty-i*15-15} M{tx-20},{ty-i*15} L{tx-34},{ty-i*15-15}"/>' for i in range(8)) + f'<path d="M{tx-20},{ty-100} H{tx-6}"/></g>')
    o.append(f'<circle cx="{tx-27}" cy="{ty-124}" r="3" fill="#FF6B5B"><animate attributeName="opacity" values="1;.1;1" dur="1s" repeatCount="indefinite"/></circle>')
    rocket = ('<path d="M0,-30 C9,-18 10,0 8,16 H-8 C-10,0 -9,-18 0,-30Z" fill="#EDE6D6"/><circle cy="-8" r="4" fill="#6CC4FF"/><path d="M-8,6 l-8,14 h8z M8,6 l8,14 h-8z" fill="#FF6B5B"/>'
              '<path d="M-6,17 Q0,46 6,17Z" fill="#FFB547"><animate attributeName="d" values="M-6,17 Q0,46 6,17Z;M-6,17 Q0,34 6,17Z;M-6,17 Q0,52 6,17Z" dur=".2s" repeatCount="indefinite"/></path>')
    lp = f"M{tx},{ty-24} C{tx},{ty-230} {cx-330},{cy-60} {cx-rings[2][0]+20},{cy-20}"
    D = 12
    o.append(f'<path d="{lp}" fill="none" stroke="#FFB547" stroke-opacity=".18" stroke-dasharray="3 7"/>')
    o.append(f'<g><g transform="rotate(90)">{rocket}</g><animateMotion dur="{D}s" repeatCount="indefinite" rotate="auto" path="{lp}" keyPoints="0;0;1;1" keyTimes="0;.35;.75;1" calcMode="spline" keySplines="0 0 1 1;.5 0 .7 1;0 0 1 1"/>'
             f'<animate attributeName="opacity" values="1;1;1;0;0;1" keyTimes="0;.35;.74;.76;.99;1" dur="{D}s" repeatCount="indefinite"/></g>')
    # smoke puffs at liftoff
    for i in range(5):
        o.append(f'<circle cx="{tx+(i-2)*14}" cy="{ty-4}" r="0" fill="#8A8F98" opacity=".5"><animate attributeName="r" values="0;0;{10+i*2};0;0" keyTimes="0;.33;.45;.6;1" dur="{D}s" repeatCount="indefinite"/></circle>')
    # countdown
    for k, t in enumerate(["T-3", "T-2", "T-1", "LIFTOFF"]):
        a0 = .08 * k + .05; a1 = a0 + .08
        o.append(f'<text x="{tx}" y="{ty+38}" text-anchor="middle" font-family="{MONO}" font-size="14" font-weight="800" fill="{"#FFB547" if k < 3 else "#7CF5C8"}" opacity="0">{t}<animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="0;{a0:.2f};{a0+.01:.2f};{a1:.2f};{a1+.01:.2f};1" dur="{D}s" repeatCount="indefinite"/></text>')
    # header
    total = d.get("launches", len(sats))
    o.append(f'<text x="34" y="44" font-family="{MONO}" font-size="12" font-weight="700" letter-spacing="2" fill="#7CF5C8">LAUNCH PAD  ·  {len(d["sats"])} IN ORBIT  ·  {total} LAUNCHES</text>')
    o.append(f'<text x="34" y="66" font-family="{SANS}" font-size="14" fill="{DIM}">Open an issue titled  launch | your message  and a robot puts you up there.</text>')
    # log panel
    px, py, pw = 850, 70, 316
    rows = d["sats"][:6]
    ph = 74 + max(len(rows), 1) * 62 + 20
    o.append(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="14" fill="{PANEL}" stroke="{LINE}"/>')
    o.append(f'<text x="{px+20}" y="{py+32}" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="1.8" fill="#FFB547">MISSION LOG</text><circle cx="{px+pw-24}" cy="{py+28}" r="4" fill="#FF6B5B"><animate attributeName="opacity" values="1;.2;1" dur="1.2s" repeatCount="indefinite"/></circle>')
    o.append(f'<path d="M{px+20},{py+48} H{px+pw-20}" stroke="{LINE}"/>')
    for i, s in enumerate(rows):
        y = py + 66 + i * 62
        col = COLS[i % len(COLS)]
        av = s.get("avatar")
        o.append(f'<g opacity="0"><animate attributeName="opacity" values="0;1" dur=".5s" begin="{.3+i*.25:.2f}s" fill="freeze"/>'
                 f'<clipPath id="lg{i}"><circle cx="{px+40}" cy="{y+18}" r="16"/></clipPath>'
                 + (f'<image href="{av}" x="{px+24}" y="{y+2}" width="32" height="32" clip-path="url(#lg{i})"/>' if av else f'<circle cx="{px+40}" cy="{y+18}" r="16" fill="{INK}"/>')
                 + f'<circle cx="{px+40}" cy="{y+18}" r="16" fill="none" stroke="{col}" stroke-width="1.5"/>'
                 f'<text x="{px+68}" y="{y+13}" font-family="{MONO}" font-size="11" font-weight="700" fill="{col}">@{esc(s["login"][:22])}</text>'
                 f'<text x="{px+68}" y="{y+31}" font-family="{SANS}" font-size="12.5" fill="{PAPER}">{esc((s.get("message") or "launched").strip()[:30])}</text>'
                 f'<text x="{px+pw-20}" y="{y+13}" text-anchor="end" font-family="{MONO}" font-size="9.5" fill="{DIM}">{esc(s["date"][5:])}</text></g>')
    # steps
    sx, sy = 850, py + ph + 24
    for i, (n, t) in enumerate([("01", "open an issue"), ("02", "title: launch | hi"), ("03", "wait ~2 minutes"), ("04", "find yourself here")]):
        y = sy + i * 34
        o.append(f'<rect x="{sx}" y="{y}" width="{pw}" height="28" rx="8" fill="{INK}" stroke="{LINE}"/><text x="{sx+14}" y="{y+19}" font-family="{MONO}" font-size="11" font-weight="800" fill="#FF6B5B">{n}</text>'
                 f'<text x="{sx+46}" y="{y+19}" font-family="{MONO}" font-size="11.5" fill="{PAPER}">{t}</text>')
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Satellites launched by visitors orbiting the PIMX planet">
<clipPath id="fr"><rect width="{W}" height="{H}" rx="14"/></clipPath><g clip-path="url(#fr)"><rect width="{W}" height="{H}" fill="{INK}"/>
{''.join(o)}</g><rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="14" fill="none" stroke="{LINE}"/></svg>'''
    os.makedirs(os.path.dirname(SVG), exist_ok=True)
    open(SVG, "w", encoding="utf-8").write(svg)
    try:
        import subprocess
        subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "pimx_theme.py")], check=False)
    except Exception:
        pass

def update_readme(d):
    if not os.path.exists(README): return
    t = open(README, encoding="utf-8").read()
    cells = [f'<a href="https://github.com/{s["login"]}" title="@{s["login"]}: {esc(s.get("message") or "launched")}"><img src="https://github.com/{s["login"]}.png?size=64" width="40" height="40" alt="@{s["login"]}"/></a>' for s in d["sats"][:24]]
    block = "<!-- PIMX:LAUNCHES:START -->\n<p align=\"center\">" + " ".join(cells) + "</p>\n<!-- PIMX:LAUNCHES:END -->"
    t = re.sub(r"<!-- PIMX:LAUNCHES:START -->.*?<!-- PIMX:LAUNCHES:END -->", block, t, flags=re.S)
    open(README, "w", encoding="utf-8").write(t)

def launch(login, message):
    d = load()
    d["sats"] = [s for s in d["sats"] if s["login"].lower() != login.lower()]
    d["sats"].insert(0, {"login": login, "message": clean(message), "date": datetime.date.today().isoformat(), "avatar": avatar_b64(login)})
    d["sats"] = d["sats"][:MAX_SATS * 2]
    d["launches"] = d.get("launches", 0) + 1
    save(d); render(d); update_readme(d)
    return d

if __name__ == "__main__":
    if "--render" in sys.argv:
        d = load(); render(d); update_readme(d); sys.exit(0)
    if "--seed" in sys.argv:
        i = sys.argv.index("--seed"); launch(sys.argv[i + 1], sys.argv[i + 2]); sys.exit(0)
    ev = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8"))
    issue = ev["issue"]; title = issue["title"]
    m = re.match(r"\s*(?:🛰️\s*)?launch\s*(?:\|\s*(.*))?$", title, re.I)
    if not m:
        print("not a launch issue"); sys.exit(0)
    d = launch(issue["user"]["login"], m.group(1) or "")
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
        f.write(f"count={len(d['sats'])}\n")
    print("launched", issue["user"]["login"])

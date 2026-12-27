#!/usr/bin/env python3
"""PIMX live stats — regenerates animated SVG panels from live GitHub data.

Runs in GitHub Actions every few hours (see .github/workflows/pimx-live.yml).
Uses GITHUB_TOKEN + GraphQL when available, otherwise the public REST API and the
public contributions page. Writes:
  assets/pimx/live-stats.svg      numbers panel
  assets/pimx/live-langs.svg      language orbit bars
  assets/pimx/live-activity.svg   animated 3D-ish contribution skyline (last 52 weeks)
  assets/pimx/live-recent.svg     latest pushed repositories
"""
import math, json, os, re, sys, urllib.request, datetime, html, collections

USER = os.environ.get("PIMX_USER", "MOHAMMADREZAABEDINPOOR")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
OUT = os.environ.get("PIMX_OUT", os.path.join(os.path.dirname(__file__), "..", "assets", "pimx"))
os.makedirs(OUT, exist_ok=True)

SANS = "'Segoe UI','Inter',Ubuntu,'Helvetica Neue',Arial,sans-serif"
MONO = "'JetBrains Mono','Cascadia Code',Consolas,'SFMono-Regular',Menlo,monospace"
MINT, CYAN, VIOLET, PINK, AMBER, BLUE, ORANGE = "#7CF5C8", "#6CC4FF", "#EDE6D6", "#FF6B5B", "#FFB547", "#6CC4FF", "#FFB547"
LANG_COLORS = {"TypeScript": "#3178C6", "JavaScript": "#F1E05A", "Python": "#3572A5", "HTML": "#E34C26", "CSS": "#663399",
               "C++": "#F34B7D", "PHP": "#4F5D95", "Blade": "#F7523F", "Rust": "#DEA584", "Shell": "#89E051"}

def esc(s): return html.escape(str(s), quote=True)

def get(url, data=None, accept="application/vnd.github+json"):
    h = {"User-Agent": "pimx-live-stats", "Accept": accept}
    if TOKEN: h["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")

def repos():
    out, page = [], 1
    while True:
        batch = json.loads(get(f"https://api.github.com/users/{USER}/repos?per_page=100&page={page}&type=owner"))
        out += batch
        if len(batch) < 100: break
        page += 1
    return out

def contributions():
    """Return list of (date, count) for the last ~53 weeks."""
    if TOKEN:
        q = {"query": "query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}", "variables": {"u": USER}}
        d = json.loads(get("https://api.github.com/graphql", json.dumps(q).encode()))
        weeks = d["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        return [(x["date"], x["contributionCount"]) for w in weeks for x in w["contributionDays"]]
    page = get(f"https://github.com/users/{USER}/contributions", accept="text/html")
    days = {}
    for m in re.finditer(r'data-date="(\d{4}-\d\d-\d\d)"[^>]*id="([^"]+)"', page):
        days[m.group(2)] = m.group(1)
    counts = {}
    for m in re.finditer(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)</tool-tip>', page):
        t = m.group(2); n = re.match(r"(\d+) contribution", t)
        if m.group(1) in days: counts[days[m.group(1)]] = int(n.group(1)) if n else 0
    return sorted(counts.items())

def frame(W, H, inner, label):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">
<style>.sans{{font-family:{SANS}}}.mono{{font-family:{MONO}}}
.in{{animation:in .9s ease}}@keyframes in{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:none}}}}
.bl{{animation:bl 1.4s steps(1) infinite}}@keyframes bl{{50%{{opacity:0}}}}</style>
<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="14" fill="#07080B" stroke="#1C2029"/>
{inner}</svg>'''

def stats_svg(rs, contrib):
    own = [r for r in rs if not r["fork"]]
    stars = sum(r["stargazers_count"] for r in rs)
    forks = sum(r["forks_count"] for r in own)
    live = sum(1 for r in own if r.get("homepage"))
    total = sum(c for _, c in contrib)
    pimx = sum(1 for r in own if "pimx" in (r.get("topics") or []) and "learning" not in (r.get("topics") or []))
    # streaks
    cur = best = run = 0
    for _, c in contrib:
        run = run + 1 if c > 0 else 0; best = max(best, run)
    for _, c in reversed(contrib):
        if c > 0: cur += 1
        elif cur == 0: continue
        else: break
    items = [("PUBLIC REPOS", len(rs), MINT), ("PIMX PROJECTS", pimx, CYAN), ("CONTRIBUTIONS · 1Y", total, VIOLET),
             ("LONGEST STREAK", f"{best}d", PINK), ("CURRENT STREAK", f"{cur}d", AMBER), ("STARS · FORKS", f"{stars} · {forks}", BLUE)]
    W, H = 1200, 170
    cells = []
    cw = (W - 60) / 6
    for i, (k, v, c) in enumerate(items):
        x = 30 + i * cw
        cells.append(f'''<g><animate attributeName="opacity" values="0;0;1" keyTimes="0;{(i*.12+.01)/(i*.12+.9):.3f};1" dur="{i*.12+.9:.2f}s"/><rect x="{x+6:.0f}" y="40" width="{cw-12:.0f}" height="96" rx="14" fill="#0D0F14" stroke="{c}" stroke-opacity=".3"/>
<rect x="{x+6:.0f}" y="40" width="4" height="96" rx="2" fill="{c}"><animate attributeName="opacity" values="1;.3;1" dur="{2+i*.3:.1f}s" repeatCount="indefinite"/></rect>
<text x="{x+24:.0f}" y="92" class="sans" font-size="34" font-weight="900" fill="#EDE6D6">{esc(v)}</text>
<text x="{x+24:.0f}" y="118" class="mono" font-size="10.5" letter-spacing="1.5" fill="{c}">{esc(k)}</text></g>''')
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    inner = f'''<circle cx="34" cy="22" r="4" fill="{MINT}" class="bl"/><text x="46" y="26" class="mono" font-size="11" letter-spacing="2" fill="#8A8F98">LIVE · @{esc(USER)} · updated {now}</text>
{''.join(cells)}<text x="{W-30}" y="{H-12}" text-anchor="end" class="mono" font-size="10" fill="#3f4d68">auto-generated by pimx-live · GitHub Actions</text>'''
    open(os.path.join(OUT, "live-stats.svg"), "w").write(frame(W, H, inner, "Live GitHub numbers"))

def langs_svg(rs):
    own = [r for r in rs if not r["fork"] and r.get("language")]
    c = collections.Counter(r["language"] for r in own)
    tot = sum(c.values()); top = c.most_common(8)
    W, H = 590, 330
    rows = []
    for i, (l, n) in enumerate(top):
        y = 70 + i * 30; pct = n / tot; col = LANG_COLORS.get(l, MINT); w = 300 * pct / (top[0][1] / tot)
        rows.append(f'''<text x="30" y="{y+5}" class="sans" font-size="13" font-weight="600" fill="#dfe6f2">{esc(l)}</text>
<rect x="140" y="{y-6}" width="300" height="12" rx="6" fill="#141c30"/>
<rect x="140" y="{y-6}" width="{w:.0f}" height="12" rx="6" fill="{col}"><animate attributeName="width" values="0;{w:.0f}" dur="1.4s" begin="{i*.12:.2f}s" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/></rect>
<circle cx="140" cy="{y}" r="3" fill="#fff"><animate attributeName="cx" values="140;{140+w:.0f};140" dur="{3+i*.4:.1f}s" repeatCount="indefinite"/><animate attributeName="opacity" values="0;1;0" dur="{3+i*.4:.1f}s" repeatCount="indefinite"/></circle>
<text x="455" y="{y+5}" class="mono" font-size="12" fill="#9fb0c8">{n} repos · {pct*100:.0f}%</text>''')
    inner = f'<text x="30" y="38" class="mono" font-size="11" letter-spacing="2" fill="{CYAN}">LANGUAGES · BY REPOSITORY</text>' + "".join(rows)
    open(os.path.join(OUT, "live-langs.svg"), "w").write(frame(W, H, inner, "Languages across repositories"))

def recent_svg(rs):
    own = sorted([r for r in rs if not r["fork"] and r["name"] != USER], key=lambda r: r["pushed_at"], reverse=True)[:7]
    W, H = 590, 330
    rows = []
    for i, r in enumerate(own):
        y = 72 + i * 34
        d = r["pushed_at"][:10]; col = LANG_COLORS.get(r.get("language") or "", MINT)
        rows.append(f'''<g class="in" style="animation-delay:{i*.1:.1f}s"><circle cx="38" cy="{y-4}" r="5" fill="{col}"/>
<text x="54" y="{y}" class="sans" font-size="13.5" font-weight="700" fill="#e8eef8">{esc(r["name"])}</text>
<text x="{W-30}" y="{y}" text-anchor="end" class="mono" font-size="11" fill="#8A8F98">{d}</text>
<line x1="54" y1="{y+12}" x2="{W-30}" y2="{y+12}" stroke="#141c30"/></g>''')
    inner = f'<circle cx="34" cy="34" r="4" fill="{PINK}" class="bl"/><text x="46" y="38" class="mono" font-size="11" letter-spacing="2" fill="{PINK}">RECENTLY PUSHED</text>' + "".join(rows)
    open(os.path.join(OUT, "live-recent.svg"), "w").write(frame(W, H, inner, "Recently pushed repositories"))

def activity_svg(contrib):
    import math
    contrib = contrib[-364:]
    W, H = 1200, 330
    mx = max([c for _, c in contrib] + [1])
    weeks = [contrib[i:i+7] for i in range(0, len(contrib), 7)]
    bars = []
    for di in range(6, -1, -1):          # back rows first (painter's order)
        for wi, wk in enumerate(weeks):
            if di >= len(wk): continue
            d, c = wk[di]
            x = 60 + wi * 19.6 + di * 7; y = 290 - di * 10
            if c == 0:
                bars.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="11" height="4" rx="1" fill="#14181f"/>')
                continue
            t = math.log1p(c) / math.log1p(mx)
            h = 6 + 150 * t
            col = MINT if t > .75 else ("#4FB894" if t > .5 else ("#2B6656" if t > .25 else "#1F3F3A"))
            delay = wi * 0.03
            yt = y - h
            bars.append(f'''<g><rect x="{x:.1f}" y="{yt:.1f}" width="11" height="{h:.1f}" fill="{col}" fill-opacity=".9"><animate attributeName="height" values="0;{h:.1f}" dur=".9s" begin="{delay:.2f}s"/><animate attributeName="y" values="{y:.1f};{yt:.1f}" dur=".9s" begin="{delay:.2f}s"/></rect>
<rect x="{x+11:.1f}" y="{yt+2:.1f}" width="4" height="{h:.1f}" fill="{col}" fill-opacity=".4"><animate attributeName="height" values="0;{h:.1f}" dur=".9s" begin="{delay:.2f}s"/><animate attributeName="y" values="{y+2:.1f};{yt+2:.1f}" dur=".9s" begin="{delay:.2f}s"/></rect>
<rect x="{x+2:.1f}" y="{yt-3:.1f}" width="11" height="3" fill="#fff" fill-opacity=".35"><animate attributeName="y" values="{y-3:.1f};{yt-3:.1f}" dur=".9s" begin="{delay:.2f}s"/></rect><title>{d}: {c}</title></g>''')
    total = sum(c for _, c in contrib)
    active = sum(1 for _, c in contrib if c)
    best = max(contrib, key=lambda x: x[1]) if contrib else ("-", 0)
    first = contrib[0][0] if contrib else ""; last = contrib[-1][0] if contrib else ""
    inner = f'''<text x="30" y="36" class="mono" font-size="11" letter-spacing="2" fill="{MINT}">CONTRIBUTION SKYLINE · {esc(first)} → {esc(last)}</text>
<text x="{W-30}" y="36" text-anchor="end" class="mono" font-size="11" fill="#8A8F98">{total} contributions · {active} active days · peak {best[1]} on {esc(best[0])}</text>
{''.join(bars)}
<rect x="0" y="0" width="90" height="{H}" fill="#fff" opacity=".035"><animate attributeName="x" values="-120;{W}" dur="6s" repeatCount="indefinite"/></rect>'''
    open(os.path.join(OUT, "live-activity.svg"), "w").write(frame(W, H, inner, "Contribution skyline for the last year"))

def grid_svg(contrib):
    """Real contribution calendar, with a snake that eats every day you shipped something."""
    import datetime
    contrib = contrib[-371:]
    if not contrib: return
    # pad so the first column starts on Sunday, like GitHub
    d0 = datetime.date.fromisoformat(contrib[0][0])
    pad = (d0.weekday() + 1) % 7
    cells = [None] * pad + contrib
    W, step, sz, x0, y0 = 1200, 20, 16, 74, 92
    weeks = (len(cells) + 6) // 7
    H = y0 + 7 * step + 74
    mx = max([c for _, c in contrib] + [1])
    order = []
    for wi in range(weeks):
        rows = range(7) if wi % 2 == 0 else range(6, -1, -1)
        for di in rows:
            i = wi * 7 + di
            if i < len(cells): order.append((wi, di, cells[i]))
    N = len(order)
    T = max(24, N * 0.075)
    pts = [(x0 + wi * step + sz / 2, y0 + di * step + sz / 2) for wi, di, _ in order]
    path = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    o = []
    months, last = [], None
    for wi in range(weeks):
        c = cells[min(wi * 7 + 6, len(cells) - 1)] or cells[wi * 7 + 6 if wi * 7 + 6 < len(cells) else -1]
        if not c: continue
        m = c[0][:7]
        if m != last:
            last = m
            o.append(f'<text x="{x0 + wi*step}" y="{y0-12}" class="mono" font-size="10.5" fill="#8A8F98">{datetime.date.fromisoformat(c[0]).strftime("%b").upper()}</text>')
    for di, nm in ((1, "MON"), (3, "WED"), (5, "FRI")):
        o.append(f'<text x="{x0-12}" y="{y0 + di*step + 12}" text-anchor="end" class="mono" font-size="10" fill="#4A505C">{nm}</text>')
    shades = ["#14181F", "#2B6656", "#4FB894", "#7CF5C8"]
    for k, (wi, di, c) in enumerate(order):
        if c is None: continue
        d, n = c
        x, y = x0 + wi * step, y0 + di * step
        if n == 0:
            o.append(f'<rect x="{x}" y="{y}" width="{sz}" height="{sz}" rx="3.5" fill="#14181F"><title>{d}: no contributions</title></rect>')
            continue
        t = math.log1p(n) / math.log1p(mx)
        col = shades[1] if t < .34 else (shades[2] if t < .67 else shades[3])
        if n == mx: col = "#FFB547"
        kt = k / N
        o.append(f'<rect x="{x}" y="{y}" width="{sz}" height="{sz}" rx="3.5" fill="{col}"><title>{d}: {n} contribution{"s" if n != 1 else ""}</title>'
                 f'<animate attributeName="opacity" values="1;1;.12;.12;1" keyTimes="0;{kt:.4f};{min(kt+.004,.96):.4f};.97;1" dur="{T:.1f}s" repeatCount="indefinite"/></rect>')
    # snake: head + fading tail, following the serpentine path
    for j in range(8, -1, -1):
        r = 7 - j * .55
        col = "#FFB547"
        op = 1 if j == 0 else max(.15, .8 - j * .08)
        o.append(f'<circle r="{r:.1f}" fill="{col}" opacity="0"><set attributeName="opacity" to="{op:.2f}" begin="{j*0.09:.2f}s"/>'
                 f'<animateMotion dur="{T:.1f}s" begin="{j*0.09:.2f}s" repeatCount="indefinite" path="{path}" calcMode="linear"/></circle>')
    o.append(f'<circle r="2" fill="#07080B" opacity="0"><set attributeName="opacity" to="1" begin="0s"/><animateMotion dur="{T:.1f}s" repeatCount="indefinite" path="{path}"/></circle>')
    total = sum(n for _, n in contrib); active = sum(1 for _, n in contrib if n)
    best = max(contrib, key=lambda x: x[1])
    s_cur = 0
    for _, n in reversed(contrib):
        if n: s_cur += 1
        else: break
    longest = cur = 0
    for _, n in contrib:
        cur = cur + 1 if n else 0; longest = max(longest, cur)
    o.insert(0, f'<text x="30" y="40" class="mono" font-size="11" letter-spacing="2" fill="#7CF5C8">THE SNAKE · {esc(contrib[0][0])} → {esc(contrib[-1][0])}</text>'
                f'<text x="{W-30}" y="40" text-anchor="end" class="mono" font-size="11" fill="#8A8F98">real data from github.com · redrawn every 6 hours</text>')
    ly = H - 30
    legend = "".join(f'<rect x="{x0 + i*22}" y="{ly-12}" width="14" height="14" rx="3" fill="{c}"/>' for i, c in enumerate(shades + ["#FFB547"]))
    o.append(f'<text x="{x0-12}" y="{ly}" text-anchor="end" class="mono" font-size="10" fill="#4A505C">LESS</text>{legend}'
             f'<text x="{x0 + 5*22 + 4}" y="{ly}" class="mono" font-size="10" fill="#4A505C">MORE · <tspan fill="#FFB547">PEAK DAY</tspan></text>')
    o.append(f'<text x="{W-30}" y="{ly}" text-anchor="end" class="mono" font-size="12" fill="#EDE6D6">{total} contributions  ·  {active} active days  ·  longest streak {longest}d  ·  peak {best[1]} on {esc(best[0])}</text>')
    open(os.path.join(OUT, "live-grid.svg"), "w").write(frame(W, H, "\n".join(o), "Contribution calendar with a snake eating every active day"))

if __name__ == "__main__":
    rs = repos()
    try:
        contrib = contributions()
    except Exception as e:
        print("contributions unavailable:", e, file=sys.stderr); contrib = []
    stats_svg(rs, contrib); langs_svg(rs); recent_svg(rs); activity_svg(contrib); grid_svg(contrib)
    print(f"repos={len(rs)} days={len(contrib)} total={sum(c for _, c in contrib)}")

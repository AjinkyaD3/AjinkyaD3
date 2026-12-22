"""The tiny backend behind this README. Standard library only.

  python scripts/server.py request   handle one visitor request (from an issue title)
  python scripts/server.py refresh   re-check my live services and redraw the skyline
"""
import datetime as dt, html, json, os, re, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "db.json"
OWNER = "AjinkyaD3"
REPO = os.environ.get("GITHUB_REPOSITORY", f"{OWNER}/{OWNER}")
CACHE_SIZE = 5          # visitors kept warm; older ones are evicted (LRU)
RATE_LIMIT = 5          # requests per visitor per hour
SERVICES = [("Linky", "https://linky.ajinkyadhotre.com"), ("LoopLy", "https://looply.codexajinkya.in"),
            ("Splitly", "https://splitly.ajinkyadhotre.com"), ("Portfolio", "https://www.ajinkyadhotre.com")]
ROUTES = {
    "/hello": ("200 OK", "Hi! Thanks for actually clicking."),
    "/chai": ("200 OK", "One cutting chai, coming up."),
    "/coffee": ("418 I'm a teapot", "This server only does chai."),
    "/wake": ("200 OK", "zzz... huh? Oh, hi. You came all the way down here?"),
    "/resume": ("200 OK", "Here you go: https://ajinkyadhotre.com/resume.pdf"),
}


def load():
    return json.loads(DB.read_text()) if DB.exists() else {"total": 0, "visitors": {}, "cache": [], "log": []}


def handle(db, user, title, now):
    """Route one request. Returns (status, body, served_from)."""
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}(\[bot\])?", user):
        return "400 Bad Request", "That is not a GitHub username.", "nowhere"
    m = re.fullmatch(r"GET (/[a-z]{1,12})", title.strip())
    path = m.group(1) if m else "/?"
    row = db["visitors"].setdefault(user, {"count": 0, "recent": []})
    row["recent"] = [t for t in row["recent"] if now - t < 3600]
    if len(row["recent"]) >= RATE_LIMIT:
        return "429 Too Many Requests", "Slow down! Try again in an hour.", "rate limiter"
    row["recent"].append(int(now))
    hit = user in db["cache"]
    db["cache"] = ([user] + [u for u in db["cache"] if u != user])[:CACHE_SIZE]
    row["count"] += 1
    db["total"] += 1
    status, body = ROUTES.get(path, ("404 Not Found", "No such route. Try /chai."))
    source = "cache" if hit else "database"
    db["log"] = ([{"user": user, "path": path, "status": status, "from": source}] + db["log"])[:6]
    return status, body, source


def block(text, name, body):
    return re.sub(rf"(<!-- {name} -->).*?(<!-- /{name} -->)", lambda m: f"{m[1]}\n{body}\n{m[2]}", text, flags=re.S)


# ------------------------------------------------------------------- drawing
# The README is one tall picture cut into slices. A metro line runs down the
# left side of every slice, so each one has to draw its own piece of track.
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
INK, PINK, YELLOW, SKY, ORANGE = "#1d1263", "#ff2e74", "#ffd028", "#a5e3ff", "#ffb765"


def picture(w, h, bg, title, body, css="", rail_from=0):
    x, t = (28, 11) if w == 420 or w == 210 else (56, 14)
    line = "" if rail_from is None else (
        f'<path d="M{x} {rail_from}V{h}" stroke="{PINK}" stroke-width="{t}"/><g class="tr"><g><rect x="-20" y="-10" width="40" height="20" rx="8" fill="{INK}"/>'
        f'<rect x="-13" y="-4.5" width="8" height="9" rx="2" fill="#fff"/><rect x="-2" y="-4.5" width="8" height="9" rx="2" fill="#fff"/><rect x="9" y="-4.5" width="6" height="9" rx="2" fill="{YELLOW}"/>'
        f'<animateMotion path="M{x} {rail_from - 30}V{h + 30}" dur="{max(3, (h - rail_from + 60) / 110):.1f}s" repeatCount="indefinite" rotate="auto"/></g></g>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img"><title>{html.escape(title)}</title>'
            f"<style>text{{fill:{INK};font-family:{FONT}}}{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.tr{{display:none}}}}</style>"
            f'<rect width="{w}" height="{h}" fill="{bg}"/>{line}{body}</svg>')


def save(name, big, small):
    (ROOT / "assets" / f"{name}.svg").write_text(big)
    (ROOT / "assets" / f"{name}-phone.svg").write_text(small)


def show(name, alt, version, width="100%"):
    """One slice. The version changes the address, so browsers fetch the new drawing at once."""
    return (f'<picture><source media="(max-width: 600px)" srcset="assets/{name}-phone.svg?v={version}">'
            f'<img src="assets/{name}.svg?v={version}" width="{width}" align="top" alt="{html.escape(alt)}"></picture>')


def board(db, phone=False):
    """The station departure board: the last few requests."""
    w, x0, x, size, r = (420, 58, (72, 214, 306), 15, 18) if phone else (880, 112, (136, 376, 500, 716), 21, 26)
    rows = db["log"] or [{"user": "nobody yet", "path": "/you?", "status": "be the first", "from": "-"}]
    head = ("VISITOR", "ROUTE", "FROM") if phone else ("VISITOR", "ROUTE", "RESPONSE", "SERVED FROM")
    step, top, end = (36, 88, w - 20) if phone else (48, 108, w - 40)
    h = top + step * len(rows) + (44 if phone else 58)
    cell = lambda cls, i, y, t: f'<text class="{cls}" x="{x[i]}" y="{y}">{html.escape(t)}</text>'
    out = [f'<rect x="{x0}" y="14" width="{end - x0}" height="{h - 40}" rx="{r}" fill="{INK}"/>'] + [cell("h", i, top - (38 if phone else 48), t) for i, t in enumerate(head)]
    for n, row in enumerate(rows):
        y, limit = top + n * step, 14 if phone else 18
        user = row["user"] if len(row["user"]) <= limit else row["user"][:limit - 1] + "…"
        cols = [user, row["path"], row["from"]] if phone else [user, row["path"], row["status"][:16], row["from"]]
        out.append(f'<path d="M{x[0]} {y - step * .66:.0f}H{end - (x[0] - x0)}" stroke="#3a2d8f" stroke-width="2"/>')
        out.append(f'<g class="r" style="animation-delay:{n * .12:.2f}s">' + "".join(cell("y" if i == 1 else "g" if t == "cache" else "t", i, y, t) for i, t in enumerate(cols)) + "</g>")
    n = db["total"]
    out.append(cell("h", 0, h - (40 if phone else 46), f'{n} REQUEST{"" if n == 1 else "S"} SERVED SO FAR'))
    css = (f"text{{font:600 {size}px {MONO}}}.t{{fill:#fff}}.y{{fill:{YELLOW}}}.g{{fill:#8ff0cd}}.h{{font-size:{11 if phone else 15}px;fill:#b9aef5}}"
           "@keyframes f{from{opacity:0;transform:translateY(-8px)}}.r{animation:f .4s ease-out both}")
    return picture(w, h, ORANGE, "Latest requests to this README", "".join(out), css)


def render(db):
    f = ROOT / "README.md"
    save("board", board(db), board(db, phone=True))
    alt = "; ".join(f"{r['user']} asked for {r['path']} and got {r['status']} from the {r['from']}" for r in db["log"]) or "No requests yet"
    text = re.sub(r'(https://github\.com/)[\w.-]+/[\w.-]+(/issues/new\?title=GET)', rf'\g<1>{REPO}\2', f.read_text())
    f.write_text(block(text, "log", show("board", alt, db["total"])))


# ---------------------------------------------------------------- live status
def check(url):
    t = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "readme-health-check"})
        with urllib.request.urlopen(req, timeout=15) as r:
            page = r.read(200_000).decode("utf-8", "replace").lower()
            up = r.status == 200 and "under maintenance" not in page
    except Exception:
        up = False
    return up, round((time.time() - t) * 1000)


def tile(name, note, up, color, left, phone=False):
    w, h, x, tw, k = (210, 92, 58 if left else 5, 148 if left else 185, .72) if phone else (440, 124, 112 if left else 10, 318 if left else 390, 1)
    body = (f'<rect x="{x}" y="8" width="{tw}" height="{h - 16}" rx="{22 * k:.0f}" fill="{color if up else "#ff8a80"}"/>'
            f'<circle class="p" cx="{x + tw - 28 * k:.0f}" cy="{h * .34:.0f}" r="{10 * k:.0f}" fill="{"#00a35c" if up else "#c4001a"}"/>'
            f'<text x="{x + 22 * k:.0f}" y="{h * .42:.0f}" style="font-weight:600;font-size:{26 * k:.0f}px">{name}</text>'
            f'<text x="{x + 21 * k:.0f}" y="{h * .77:.0f}" style="font-weight:800;font-size:{38 * k:.0f}px">{note}</text>')
    return picture(w, h, SKY, f"{name}: {note}", body, "@keyframes p{50%{opacity:.35}}.p{animation:p 1.6s infinite}", 0 if left else None)


def status_sign(now, phone=False):
    """Floor B3: the heading above the live tiles."""
    w, h, x = (420, 128, 58) if phone else (880, 150, 112)
    wave = "M0-1H420V14C360 28 300 4 240 14S120 26 60 12S20 10 0 18z" if phone else "M0-1H880V16C800 30 720 4 620 16S430 28 320 12S120 24 0 14z"
    big, small, y = (34, 17, 72) if phone else (50, 24, 88)
    dot = f'<circle cx="{28 if phone else 56}" cy="{y - big * .32:.0f}" r="{13 if phone else 17}" fill="#fff" stroke="{INK}" stroke-width="{6 if phone else 7}"/>'
    tag = "" if phone else f'<rect x="782" y="64" width="58" height="36" rx="18" fill="{INK}"/><text x="811" y="89" text-anchor="middle" style="font-weight:700;font-size:20px;fill:#fff">B3</text>'
    text = (f'<text x="{x - 2}" y="{y}" style="font-weight:800;font-size:{big}px">Running right now</text>'
            f'<text x="{x}" y="{y + small * 1.6:.0f}" style="font-size:{small}px">{'Checked' if phone else 'Checked by a real request,'} {now:%d %b, %H:%M} IST</text>')
    track = f'<path d="M{28 if phone else 56} 0V40" stroke="{PINK}" stroke-width="{11 if phone else 14}"/>'
    return picture(w, h, SKY, "Running right now", f'<path d="{wave}" fill="{ORANGE}"/>{track}{dot}{tag}{text}')


def status_block():
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    v, rows = f"{now:%m%d%H%M}", []
    save("status", status_sign(now), status_sign(now, phone=True))
    for i, ((name, url), color) in enumerate(zip(SERVICES, (YELLOW, "#8ff0cd", "#ffadcf", "#ffffff"))):
        up, ms = check(url)
        note, file = f"{ms} ms" if up else "down", f"status-{name.lower()}"
        save(file, tile(name, note, up, color, i % 2 == 0), tile(name, note, up, color, i % 2 == 0, phone=True))
        rows.append(f'<a href="{url}">{show(file, f"{name}: {note}", v, "50%")}</a>')
    return show("status", "Running right now", v) + "\n" + "".join(rows[:2]) + "\n" + "".join(rows[2:])


# ------------------------------------------------------------------- skyline
QUERY = """query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount weekday}}}}}}"""


def calendar():
    req = urllib.request.Request("https://api.github.com/graphql", method="POST",
        data=json.dumps({"query": QUERY, "variables": {"u": OWNER}}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": OWNER})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def mix(a, b, t):
    p = lambda h: [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(p(a), p(b)))


MONTHS = ["#2457ff", "#7a3cff", "#c02bff", "#ff2e9a", "#ff2e4d", "#ff6a1f", "#ffa51f", "#ffd028", "#8fd92b", "#1ed39a", "#00b5c9", "#1f8bff"]


def skyline(cal, phone=False):
    """My contributions as a city on the surface. Phones show the last six months."""
    weeks = cal["weeks"][-27:] if phone else cal["weeks"]
    w_, x0, gx = (420, 58, 13.2) if phone else (880, 86, 14.2)
    days = [(w, d["weekday"], d["contributionCount"], d["date"]) for w, wk in enumerate(weeks) for d in wk["contributionDays"]]
    every = [(d["contributionCount"], d["date"]) for wk in cal["weeks"] for d in wk["contributionDays"]]
    top = max(n for n, _ in every) or 1
    k = gx / 14
    ax, ay, bx, by, tilt, out = 12.2 * k, .5, -6.4, 7.4, .6, []
    ground = 262 if not phone else 246
    for w, d, n, date in sorted(days, key=lambda x: (x[1], x[0])):
        x, y = x0 + w * gx - d * 7.4 * k, 172 + w * tilt + d * 8.6
        if not n:
            continue
        h = 8 + 118 * (n / top) ** .5
        c = MONTHS[int(date[5:7]) - 1]
        q = lambda *pts: "M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in pts) + "z"
        roof = q((x, y - h), (x + ax, y + ay - h), (x + ax + bx, y + ay + by - h), (x + bx, y + by - h))
        front = q((x + bx, y + by - h), (x + ax + bx, y + ay + by - h), (x + ax + bx, y + ay + by), (x + bx, y + by))
        side = q((x + ax, y + ay - h), (x + ax + bx, y + ay + by - h), (x + ax + bx, y + ay + by), (x + ax, y + ay))
        out.append(f'<g class="b" style="animation-delay:{w * .022 + d * .03:.2f}s"><path fill="{mix(c, INK, .3)}" d="{side}"/><path fill="{mix(c, INK, .14)}" d="{front}"/><path fill="{mix(c, "#ffffff", .3)}" d="{roof}"/></g>')
    run = best = 0
    for n, _ in sorted(every, key=lambda x: x[1]):
        run = run + 1 if n else 0
        best = max(best, run)
    n, date = max(every)
    day = dt.date.fromisoformat(date)
    stats = [(f"{cal['totalContributions']:,}", "contributions" if phone else "contributions built this city"), (f"{best} days", "best streak" if phone else "longest streak"), (f"{n}", f"on {day.day} {day:%b}" if phone else f"on {day.day} {day:%b}, my tallest day")]
    fs, ss, sy, xs = (27, 14, 322, (58, 196, 320)) if phone else (42, 20, 352, (112, 400, 588))
    txt = "".join(f'<text x="{x}" y="{sy}" style="font-weight:800;font-size:{fs}px">{a}</text><text x="{x}" y="{sy + ss * 1.5:.0f}" style="font-size:{ss}px">{html.escape(b)}</text>' for x, (a, b) in zip(xs, stats))
    # hill, then the metro entrance where the line goes underground
    ex, r = (28, 15) if phone else (56, 24)
    hill = f'<path fill="#7ee05a" d="M0 150C{w_ * .25:.0f} 128 {w_ * .6:.0f} 166 {w_} 158V600H0z"/><path fill="#5fc93b" d="M0 {ground + 26}C{w_ * .3:.0f} {ground + 8} {w_ * .7:.0f} {ground + 40} {w_} {ground + 22}V600H0z"/>'
    sign = (f'<path d="M{ex} {sy - 34}V{sy + 10}" stroke="{INK}" stroke-width="{5 if phone else 7}"/><circle cx="{ex}" cy="{sy - 34 - r * .4:.0f}" r="{r}" fill="#fff" stroke="{PINK}" stroke-width="{6 if phone else 9}"/>'
            f'<rect x="{ex - r * 1.45:.0f}" y="{sy - 34 - r * .75:.0f}" width="{r * 2.9:.0f}" height="{r * .7:.0f}" rx="3" fill="{INK}"/>')
    h = sy + (56 if phone else 74)
    css = ".b{transform-box:fill-box;transform-origin:bottom;animation:g .9s cubic-bezier(.2,.9,.3,1.15) both}@keyframes g{from{transform:scaleY(0)}}"
    return picture(w_, h, YELLOW, f"My year on GitHub as a city: {stats[0][0]} contributions", hill + "".join(out) + txt + sign, css, None).replace(
        "</svg>", f'<path d="M{ex} {sy + 10}V{h}" stroke="{PINK}" stroke-width="{11 if phone else 14}"/></svg>')


def main():
    db, cmd = load(), sys.argv[1]
    if cmd == "request":
        status, body, source = handle(db, os.environ["VISITOR"], os.environ["TITLE"], time.time())
        DB.parent.mkdir(exist_ok=True)
        DB.write_text(json.dumps(db, indent=1) + "\n")
        note = {"cache": "You were already in the cache, so the database stayed asleep.",
                "database": "First time here (or it's been a while), so I had to wake the database. Your next request will come from the cache."}.get(source, "")
        Path("reply.md").write_text(f"```http\nHTTP/2 {status}\nserver: ajinkya\nx-served-from: {source}\n\n{body}\n```\n{note}\n\n[Back to the README](https://github.com/{REPO if REPO.split('/')[0] != REPO.split('/')[1] else OWNER})\n")
    else:
        f = ROOT / "README.md"
        f.write_text(block(f.read_text(), "status", status_block()))
        cal = calendar()
        save("city", skyline(cal), skyline(cal, phone=True))
        f.write_text(block(f.read_text(), "city", show("city", f"My year on GitHub as a city: {cal['totalContributions']:,} contributions", f"{time.time():.0f}")))
    render(db)


if __name__ == "__main__":
    main()

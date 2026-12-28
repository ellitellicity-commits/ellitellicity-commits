"""Draws assets/contributions.svg from live GitHub data.

Runs every day from .github/workflows/contributions.yml. To run it yourself:
    python3 contributions/update.py
It only needs Python and the GitHub CLI (gh), and both come with GitHub Actions.
"""
import datetime as dt
import json
import math
import os
import random
import subprocess
from pathlib import Path

USER = os.environ.get("PROFILE_USER") or "ellitellicity-commits"
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "assets" / "contributions.svg"
ART = json.loads((HERE / "art.json").read_text())
CAL = "contributionCalendar{weeks{contributionDays{date contributionCount}}}"


def ask(query):
    r = subprocess.run(["gh", "api", "graphql", "-f", f"query={query}", "-f", f"login={USER}"], capture_output=True, text=True)
    data = json.loads(r.stdout or "{}")
    if r.returncode or data.get("errors") or not (data.get("data") or {}).get("user"):
        raise SystemExit(f"GitHub did not return any data, so the old picture stays as it is.\n{r.stderr or data}")
    return data["data"]["user"]


def fetch():
    """Returns {date: count} for every day since the account began, and the weeks of the last year."""
    now = ask("query($login:String!){user(login:$login){contributionsCollection{contributionYears %s}}}" % CAL)["contributionsCollection"]
    weeks = [[(d["date"], d["contributionCount"]) for d in w["contributionDays"]] for w in now["contributionCalendar"]["weeks"]]
    today = weeks[-1][-1][0]
    parts = " ".join(f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z"){{{CAL}}}' for y in now["contributionYears"])
    days = {}
    for year in ask("query($login:String!){user(login:$login){%s}}" % parts).values():
        for w in year["contributionCalendar"]["weeks"]:
            days.update({d["date"]: d["contributionCount"] for d in w["contributionDays"] if d["date"] <= today})
    # GitHub leaves out a new year until its first contribution, so fill recent days from the last-year view
    for w in weeks:
        for date, count in w:
            days.setdefault(date, count)
    return dict(sorted(days.items())), weeks


def stats(days):
    longest = run = 0
    for n in days.values():
        run = run + 1 if n else 0
        longest = max(longest, run)
    counts = list(days.values())
    if counts and counts[-1] == 0:  # today is not over yet, so it cannot break a streak
        counts.pop()
    current = 0
    for n in reversed(counts):
        if not n:
            break
        current += 1
    best = max(days, key=lambda d: days[d])
    return {"total": sum(days.values()), "current": current, "longest": longest, "best": days[best], "best_day": best}


def text(s, x, y, size, fill, font="small", anchor="m", extra=""):
    f, k = ART[font], size / 1000
    width = sum(f[c][0] for c in s) * k
    x -= {"m": width / 2, "e": width, "s": 0}[anchor]
    out = []
    for c in s:
        if f[c][1]:
            out.append(f'<path transform="translate({x:.1f} {y}) scale({k:.4f})" d="{f[c][1]}"/>')
        x += f[c][0] * k
    return f'<g fill="{fill}" {extra}>{"".join(out)}</g>'


def odometer(n, cx, y, size):
    """The total, with each digit rolling into place."""
    f, k, s = ART["big"], size / 1000, f"{n:,}"
    wide = max(f[c][0] for c in "0123456789") * k
    x = cx - sum(wide if c != "," else f[","][0] * k for c in s) / 2
    step, out = size * 1.1, []
    for i, c in enumerate(s):
        if c == ",":
            out.append(text(",", x, y, size, "#FFF4E0", "big", "s"))
            x += f[","][0] * k
            continue
        reel = "".join(f'<path transform="translate({(wide - f[str(d)][0] * k) / 2:.1f} {-d * step:.1f}) scale({k:.4f})" d="{f[str(d)][1]}"/>' for d in range(int(c) + 1))
        out.append(f'<svg x="{x:.1f}" y="{y - size * .86:.1f}" width="{wide:.1f}" height="{size:.1f}" overflow="hidden"><g transform="translate(0 {size * .86:.1f})"><g class="reel" style="--to:{int(c) * step:.1f}px;animation-delay:{i * .13:.2f}s" fill="#FFF4E0">{reel}</g></g></svg>')
        x += wide
    return "".join(out)


def ramp(t):
    stops = [(0, (91, 124, 255)), (.35, (110, 214, 255)), (.65, (139, 224, 143)), (1, (255, 209, 102))]
    for (a, c1), (b, c2) in zip(stops, stops[1:]):
        if t <= b:
            u = (t - a) / (b - a)
            return "#%02X%02X%02X" % tuple(round(p + (q - p) * u) for p, q in zip(c1, c2))
    return "#FFD166"


def draw(days, weeks):
    s, W, H, R, cx, top = stats(days), 1280, 600, 1500, 640, 392
    cy, rnd = top + R, random.Random(7)
    plural = lambda n: f"{n:,} Day" + ("" if n == 1 else "s")
    nice = lambda d: f"{dt.date.fromisoformat(d):%b} {int(d[-2:])}"
    label = f"{s['total']:,} total contributions. Current streak: {plural(s['current'])}. Longest streak: {plural(s['longest'])}. Biggest day: {s['best']:,} on {nice(s['best_day'])}."

    stars = "".join(f'<circle cx="{rnd.uniform(0, W):.0f}" cy="{rnd.uniform(0, 420):.0f}" r="{rnd.uniform(.6, 1.9):.1f}" fill="#fff" opacity="{rnd.uniform(.25, .9):.2f}"' + (f' class="tw" style="animation-delay:-{rnd.uniform(0, 4):.1f}s"' if rnd.random() < .35 else "") + "/>" for _ in range(130))

    totals = [sum(n for _, n in w) for w in weeks]
    peak, span = max(totals) or 1, 21.5
    tall = max(range(len(totals)), key=totals.__getitem__)
    city, labels, month = [], [], None
    for i, (w, n) in enumerate(zip(weeks, totals)):
        a = -span + 2 * span * i / max(1, len(weeks) - 1)
        spot = f'transform="rotate({a:.2f} {cx} {cy}) translate({cx} {top})"'
        h, t = 12 + 128 * math.sqrt(n / peak), math.sqrt(n / peak)
        if not n:
            city.append(f'<g {spot}><circle cy="-4" r="4" fill="#6F67C2"/></g>')
        else:
            lights = "".join(f'<rect x="{x}" y="{-y}" width="3.4" height="4.6" rx="1" fill="#fff" opacity=".85"' + (f' class="tw" style="animation-delay:-{rnd.uniform(0, 4):.1f}s"' if rnd.random() < .5 else "") + "/>" for y in range(14, int(h) - 5, 11) for x in (-4.6, 1.2) if rnd.random() < .72)
            rider = f'<g class="bob"><image href="{ART["astro"]}" x="-38" y="{-h - 74:.1f}" width="76" height="76"/></g>' if i == tall else ""
            city.append(f'<g {spot}><title>Week of {nice(w[0][0])}: {n:,}</title><g class="up" style="animation-delay:{i * .025:.2f}s"><rect x="-8" y="{-h:.1f}" width="16" height="{h + 8:.1f}" rx="5" fill="{ramp(t)}"/>{lights}</g>{rider}</g>')
        m = w[0][0][:7]
        if m != month and int(w[0][0][-2:]) <= 7 and 1 < i < len(weeks) - 1:
            labels.append(f'<g {spot}>{text(f"{dt.date.fromisoformat(w[0][0]):%b}", 0, 30, 17, "#C9C3FF")}</g>')
        month = m

    b = math.radians(span + 6)
    r2 = R + 190
    path = f"M{cx - r2 * math.sin(b):.0f} {cy - r2 * math.cos(b):.0f}A{r2} {r2} 0 0 1 {cx + r2 * math.sin(b):.0f} {cy - r2 * math.cos(b):.0f}"
    rh = 92 * ART["rocket_ratio"]
    rocket = f'<g class="fly mo"><g class="fl"><path d="M-40 -10C-62 -11 -78 -5 -98 0C-78 5 -62 11 -40 10Z" fill="#FF7A3C"/><path d="M-40 -6C-54 -6 -64 -3 -76 0C-64 3 -54 6 -40 6Z" fill="#FFD166"/></g><image href="{ART["rocket"]}" x="-46" y="{-rh / 2:.1f}" width="92" height="{rh:.1f}"/></g>'

    facts = ""
    for x, big, small in ((370, plural(s["current"]), "Current Streak"), (640, plural(s["longest"]), "Longest Streak"), (910, f"{s['best']:,}", f"Biggest Day, {nice(s['best_day'])}")):
        facts += text(big, x, 500, 40, "#FFD166") + text(small, x, 532, 20, "#E4E0FF")

    css = """.tw{animation:tw 4s ease-in-out infinite}@keyframes tw{50%{opacity:.12}}
.bob{animation:bob 3s ease-in-out infinite}@keyframes bob{50%{transform:translateY(-7px)}}
.up{animation:up .9s cubic-bezier(.2,1.3,.4,1) both}@keyframes up{from{transform:scaleY(.06)}}
.reel{transform:translateY(var(--to));animation:reel 1.8s cubic-bezier(.15,.8,.2,1) both}@keyframes reel{from{transform:translateY(0)}}
.fly{offset-path:path("PATH");offset-rotate:auto;animation:fly 14s linear infinite}@keyframes fly{to{offset-distance:100%}}
.fl{transform-origin:-40px 0;animation:fl .2s ease-in-out infinite alternate}@keyframes fl{to{transform:scale(.7,.85)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}.mo{display:none}}""".replace("PATH", path)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{label}"><title>{label}</title><style>{css}</style>
<defs><linearGradient id="sky" x1="0" y1="0" x2=".5" y2="1"><stop offset="0" stop-color="#0D0B2B"/><stop offset=".6" stop-color="#1C1650"/><stop offset="1" stop-color="#3B2068"/></linearGradient><clipPath id="c"><rect width="{W}" height="{H}" rx="24"/></clipPath></defs>
<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="url(#sky)"/>{stars}{odometer(s["total"], cx, 128, 118)}{text("Total Contributions", cx, 172, 28, "#FFD166")}{rocket}
{"".join(city)}<circle cx="{cx}" cy="{cy}" r="{R}" fill="#2E2478" stroke="#8C7DF0" stroke-width="5"/>{"".join(labels)}{facts}{text(f"Updated {dt.date.fromisoformat(max(days)):%b} {int(max(days)[-2:])}, {max(days)[:4]}", cx, 576, 16, "#A9A2E6")}</g></svg>
""", s


if __name__ == "__main__":
    picture, numbers = draw(*fetch())
    OUT.write_text(picture)
    print(json.dumps(numbers))

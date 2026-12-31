"""Draws the last 16 weeks of public GitHub contributions as blue 3D hexagons.

Usage: python3 contributions.py <username> <output folder>
Only the standard library is needed.
"""
import math
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

WEEKS = 16
W, H = 1000, 560
R = 29                        # hexagon radius on the ground
TURN = math.radians(-17)      # rotation of the ground
TILT = 0.56                   # how much the ground is flattened
TOP = 200                     # height of the tallest column
BEST = 3                      # how many days to highlight

THEMES = {
    "light": dict(
        bg="#f5f5f7", ink="#1d1d1f", sub="#5f5f64", glow=".16",
        # (top, side): no contributions, three soft blues, and the highlighted days
        levels=[("#eceff4", "#dde2eb"), ("#cfe5ff", "#a9cdf5"), ("#b0d5ff", "#86b9f2"),
                ("#8fc3ff", "#64a4ec"), ("#2f8dff", "#0057d9")],
    ),
    "dark": dict(
        bg="#111113", ink="#f5f5f7", sub="#a1a1a6", glow=".30",
        levels=[("#1c2029", "#15181f"), ("#1c3a63", "#132742"), ("#21497f", "#163257"),
                ("#285a9e", "#1a3d6d"), ("#7cc4ff", "#1f86ff")],
    ),
}


def fetch(user):
    url = f"https://github.com/users/{user}/contributions"
    request = urllib.request.Request(url, headers={"User-Agent": "profile-readme"})
    with urllib.request.urlopen(request, timeout=30) as answer:
        return answer.read().decode()


def parse(html):
    """Returns [(date, count)] in order. Fails if the page is not as expected."""
    counts = {}
    for target, text in re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>([^<]*)', html):
        number = re.match(r"\s*([\d,]+) contribution", text)
        counts[target] = int(number[1].replace(",", "")) if number else 0
    days = []
    for tag in re.findall(r"<td[^>]*data-date=[^>]*>", html):
        day = re.search(r'data-date="([^"]+)"', tag)[1]
        days.append((date.fromisoformat(day), counts[re.search(r'\bid="([^"]+)"', tag)[1]]))
    if len(days) < 360:
        raise SystemExit("Contribution calendar not found: keeping the old pictures")
    return sorted(days)


def shade(color, amount):
    parts = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{max(0, min(255, round(p * amount))):02x}" for p in parts)


def ground(x, y):
    return (x * math.cos(TURN) - y * math.sin(TURN),
            (x * math.sin(TURN) + y * math.cos(TURN)) * TILT)


def draw(days, theme):
    t = THEMES[theme]
    total = sum(c for _, c in days)

    first_sunday = days[0][0].toordinal()
    cells = [((d.toordinal() - first_sunday) // 7, (d.toordinal() - first_sunday) % 7, d, c)
             for d, c in days]
    start = cells[-1][0] - WEEKS + 1
    cells = [(w - start, r, d, c) for w, r, d, c in cells if w >= start]
    peak = max([c for *_, c in cells] + [1])
    best = [d for *_, d, c in sorted(cells, key=lambda x: -x[3])[:BEST] if c]

    ox, oy = 72, 362
    columns = []
    for week, row, day, count in cells:
        gx, gy = ground((week + (row % 2) / 2) * math.sqrt(3) * R, row * 1.5 * R)
        columns.append((gy, gx, week, day, count))
    columns.sort()

    corners = [(math.radians(60 * i + 30)) for i in range(6)]
    ring = [ground(.9 * R * math.cos(a), .9 * R * math.sin(a)) for a in corners]
    faces = []
    for i in range(6):
        (x1, y1), (x2, y2) = ring[i], ring[(i + 1) % 6]
        if (y1 + y2) / 2 > .5:      # only the sides facing the viewer
            faces.append((i, .72 + .34 * (1 - (x1 + x2) / 2 / R) / 2 * 1.6))

    s = [f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t">
<title id="t">{total} contributions in the last year, up to {peak} in one day</title>
<defs>
<radialGradient id="r"><stop offset="0" stop-color="#2997ff" stop-opacity="{t['glow']}"/><stop offset="1" stop-color="#2997ff" stop-opacity="0"/></radialGradient>
<clipPath id="c"><rect width="{W}" height="{H}" rx="24"/></clipPath>''']
    for level, (top, side) in enumerate(t["levels"]):
        for i, light in faces:
            s.append(f'<linearGradient id="s{level}{i}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{shade(side, light * 1.08)}"/><stop offset="1" stop-color="{shade(side, light * .8)}"/></linearGradient>')
    s.append(f'''</defs>
<style>
text{{font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Segoe UI",Helvetica,Arial,sans-serif;fill:{t['sub']}}}
.n{{font-weight:700;fill:{t['ink']}}}
@media (prefers-reduced-motion:no-preference){{
.b{{transform-box:fill-box;transform-origin:50% 100%;animation:up .8s cubic-bezier(.2,.8,.2,1) backwards}}
.p{{animation:show .5s ease-out backwards}}
@keyframes show{{from{{opacity:0}}}}
@keyframes up{{from{{opacity:0;transform:scaleY(.15)}}}}
}}
</style>
<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="{t['bg']}"/>
<ellipse cx="680" cy="250" rx="520" ry="330" fill="url(#r)"/>''')

    labels = []
    for gy, gx, week, day, count in columns:
        x, y = ox + gx, oy + gy
        ratio = count / peak
        level = 0 if not count else 4 if day in best else 1 + min(2, int(ratio * 6))
        height = 4 if not count else 14 + (TOP - 14) * ratio ** .8
        out = []
        for i, _ in faces:
            (x1, y1), (x2, y2) = ring[i], ring[(i + 1) % 6]
            out.append(f'<path d="M{x+x1:.1f} {y+y1-height:.1f}L{x+x2:.1f} {y+y2-height:.1f}V{y+y2:.1f}L{x+x1:.1f} {y+y1:.1f}z" fill="url(#s{level}{i})"/>')
        points = " ".join(f"{x+px:.1f},{y+py-height:.1f}" for px, py in ring)
        out.append(f'<polygon points="{points}" fill="{t["levels"][level][0]}"/>')
        if day in best:
            text = f"{count} on {day:%b} {day.day}" if day == best[0] else str(count)
            labels.append((x, y - height - 34, text, week))
        body = "".join(out)
        s.append(f'<g class="b" style="animation-delay:{week*.03:.2f}s">{body}</g>' if count else body)

    for x, y, text, week in labels:
        width = 24 + 11.5 * len(text)
        s.append(f'<g class="p" style="animation-delay:{.6 + week*.03:.2f}s"><rect x="{x-width/2:.1f}" y="{y-20:.1f}" width="{width:.1f}" height="32" rx="16" fill="{t["ink"]}"/>'
                 f'<text x="{x:.1f}" y="{y+3:.1f}" font-size="20" font-weight="700" text-anchor="middle" style="fill:{t["bg"]}">{text}</text></g>')

    seen = None
    for week, row, day, _ in cells:
        if row == 0 and day.month != seen:
            if seen is not None and week < WEEKS - 1:
                gx, gy = ground(week * math.sqrt(3) * R, 7.6 * 1.5 * R)
                s.append(f'<text x="{ox+gx:.0f}" y="{oy+gy+12:.0f}" font-size="20" text-anchor="middle">{day:%b}</text>')
            seen = day.month

    s.append(f'''<text class="n" x="46" y="92" font-size="60" letter-spacing="-2">{total:,}</text>
<text x="48" y="124" font-size="22">contributions in the last year</text>''')
    s.append("</g></svg>\n")
    return "\n".join(s)


if __name__ == "__main__":
    user, folder = sys.argv[1], Path(sys.argv[2])
    calendar = parse(fetch(user))
    folder.mkdir(parents=True, exist_ok=True)
    for name in THEMES:
        (folder / f"contributions-{name}.svg").write_text(draw(calendar, name), encoding="utf-8")
    print(sum(c for _, c in calendar), "contributions")

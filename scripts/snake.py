"""Draw a year of my public commits: a snake eating through them, and an activity card.

Usage: python scripts/snake.py <github user> <output folder>
Needs only the standard library. GITHUB_TOKEN is optional (raises the rate limit).
"""
import json, os, sys, urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone

USER, OUT = sys.argv[1], sys.argv[2]
EXTRA_REPOS = ["rakibulx33/Snitchd"]  # other people's repos I commit to
BD = timezone(timedelta(hours=6))
WEEKS, STEP, SIZE, LENGTH, MS = 53, 16, 12, 5, 130
THEMES = {
    "light": ("#c8102e", ["#ebedf0", "#c5dfb0", "#8fbf6a", "#5f9440", "#3c6b24"]),
    "dark": ("#f0283f", ["#1d1e21", "#3c5a2a", "#5f8c43", "#8fbf6a", "#b9e29a"]),
}


def get(path):
    req = urllib.request.Request("https://api.github.com" + path, headers={"User-Agent": "profile-snake"})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def commits_per_day(start):
    days, by_repo = Counter(), Counter()
    repos = [r["full_name"] for r in get(f"/users/{USER}/repos?per_page=100") if not r["fork"] and r["size"]]
    for repo in repos + EXTRA_REPOS:
        for page in range(1, 11):
            batch = get(f"/repos/{repo}/commits?author={USER}&since={start}T00:00:00Z&per_page=100&page={page}")
            for c in batch:
                when = datetime.fromisoformat(c["commit"]["author"]["date"].replace("Z", "+00:00"))
                days[when.astimezone(BD).date()] += 1
                by_repo[repo] += 1
            if len(batch) < 100:
                break
    return days, by_repo


def level(n):
    return 0 if n == 0 else 1 if n < 3 else 2 if n < 6 else 3 if n < 10 else 4


def route(targets):
    """Walk to the nearest uneaten day each time, then loop back to the start."""
    path, eaten, left = [(0, -1)], {}, set(targets)

    def walk(x, y, rows_first=False):
        for axis in ((1, 0) if rows_first else (0, 1)):
            while path[-1][axis] != (x, y)[axis]:
                p = list(path[-1])
                p[axis] += 1 if (x, y)[axis] > p[axis] else -1
                path.append(tuple(p))
                if path[-1] in left:
                    left.discard(path[-1])
                    eaten[path[-1]] = len(path) - 1

    while left:
        cx, cy = path[-1]
        walk(*min(left, key=lambda c: (abs(c[0] - cx) + abs(c[1] - cy), c)))
    x = path[-1][0]
    walk(x, -1, rows_first=True)
    walk(0, -1)
    path += [(0, -1)] * LENGTH  # let the tail catch up
    return path, eaten


def draw(cells, path, eaten, theme):
    snake, shades = THEMES[theme]
    n, secs = len(path) - 1, (len(path) - 1) * MS / 1000
    pct = lambda i: f"{100 * i / n:.3f}%"
    css = [f".c{{shape-rendering:geometricPrecision}}.e,.s,.b{{animation:{secs:.2f}s linear infinite}}"]
    body = []
    for (x, y), count in sorted(cells.items()):
        lv, cls = level(count), ""
        if lv:
            i, k = eaten[x, y], f"e{x}_{y}"
            css.append(f"@keyframes {k}{{0%,{pct(i)}{{fill:{shades[lv]}}}{pct(min(i + .5, n))},100%{{fill:{shades[0]}}}}}")
            cls = f' class="e" style="animation-name:{k}"'
        body.append(f'<rect{cls} x="{x * STEP + 2}" y="{y * STEP + 2}" width="{SIZE}" height="{SIZE}" rx="2.5" fill="{shades[lv]}"/>')
    for s in range(LENGTH):
        at = lambda i: path[max(i - s, 0)]
        frames = []
        for i in range(n + 1):
            a, b, c = at(max(i - 1, 0)), at(i), at(min(i + 1, n))
            if i in (0, n) or (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
                frames.append(f"{pct(i)}{{transform:translate({b[0] * STEP}px,{b[1] * STEP}px)}}")
        css.append(f"@keyframes s{s}{{{''.join(frames)}}}")
        w = 15 - s * 1.7
        o = 8 - w / 2
        body.append(f'<rect class="s" style="animation-name:s{s}" x="{o:.2f}" y="{o:.2f}" width="{w:.1f}" height="{w:.1f}" rx="{w * .3:.1f}" transform="translate(0,-16)" fill="{snake}"/>')
    width, total, done = WEEKS * STEP - 4, sum(cells.values()), 0
    frames = ["0%{transform:scaleX(0)}"]
    for cell, i in sorted(eaten.items(), key=lambda e: e[1]):
        frames.append(f"{pct(i)}{{transform:scaleX({done / total:.4f})}}")
        done += cells[cell]
        frames.append(f"{pct(min(i + .5, n))}{{transform:scaleX({done / total:.4f})}}")
    css.append(f"@keyframes bar{{{''.join(frames)}100%{{transform:scaleX(1)}}}}.b{{animation-name:bar;transform-origin:2px 0}}")
    css.append("@media (prefers-reduced-motion:reduce){.e,.s,.b{animation:none}}")
    body.append(f'<rect x="2" y="126" width="{width}" height="8" rx="2" fill="{shades[0]}"/><rect class="b" x="2" y="126" width="{width}" height="8" rx="2" fill="{shades[2]}"/>')
    label = f"{total} public commits in the last year"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -20 {WEEKS * STEP + 4} 160" role="img" aria-label="{label}">'
            f'<title>{label}</title><style>{"".join(css)}</style><g class="c">{"".join(body)}</g></svg>')


def activity(days, by_repo, theme):
    """Totals, commits per month, and the repositories they went to."""
    red, shades = THEMES[theme]
    ink, muted, rule = ("#f4f2ef", "#9a9a9c", "#2b2d31") if theme == "dark" else ("#17181a", "#5d5e62", "#dcdde0")
    total, active = sum(by_repo.values()), sum(1 for n in days.values() if n)
    out = []
    text = lambda x, y, size, fill, s, extra="": out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{s}</text>')
    plural = lambda n, word: f"{word}{'' if n == 1 else 's'}"
    for x, n, word in ((2, total, "public commit"), (190, active, "active day"), (350, len(by_repo), "repositor")):
        text(x, 58, 60, ink, n, 'font-weight="800" letter-spacing="-2"')
        text(x, 84, 16, muted, plural(n, word) if word != "repositor" else ("repository" if n == 1 else "repositories"))
    # commits per month, last 12 months
    now, months = max(days, default=date.today()), Counter()
    now = max(now, datetime.now(BD).date())
    for d, n in days.items():
        months[d.year * 12 + d.month - 1] += n
    keys = list(range(now.year * 12 + now.month - 12, now.year * 12 + now.month))
    top = max(max(months[k] for k in keys), 1)
    for i, k in enumerate(keys):
        x, h = 530 + i * 26.6, max(2, 56 * months[k] / top)
        best = months[k] == top
        out.append(f'<rect class="v" style="transform-origin:0 62px" x="{x:.1f}" y="{62 - h:.1f}" width="19" height="{h:.1f}" rx="2" fill="{red if best else shades[2] if months[k] else rule}"/>')
        text(f"{x + 9.5:.1f}", 84, 14, ink if best else muted, "JFMAMJJASOND"[k % 12], 'text-anchor="middle"')
    y, most = 128, max(by_repo.values())
    rows = by_repo.most_common(6)
    for i, (repo, n) in enumerate(rows):
        name = repo.split("/")[1] if repo.startswith(USER + "/") else repo
        text(2, y + 5, 16, ink, name)
        w = max(6, 500 * n / most)
        out.append(f'<rect class="h" style="transform-origin:290px 0;animation-delay:{i * .12:.2f}s" x="290" y="{y - 6}" width="{w:.0f}" height="12" rx="3" fill="{red if i == 0 else shades[2]}"/>')
        text(f"{290 + w + 10:.0f}", y + 5, 16, muted, n)
        y += 32
    label = f"{total} public commits on {active} days in {len(by_repo)} repositories in the last year. " + ", ".join(f"{r.split('/')[1]}: {n}" for r, n in rows)
    css = ("text{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace}"
           "@media (prefers-reduced-motion:no-preference){.h{animation:h .9s cubic-bezier(.2,.7,.2,1) backwards}.v{animation:v .9s cubic-bezier(.2,.7,.2,1) backwards}}"
           "@keyframes h{from{transform:scaleX(0)}}@keyframes v{from{transform:scaleY(0)}}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 850 {y - 8}" role="img" aria-label="{label}"><title>{label}</title>'
            f'<style>{css}</style>{"".join(out)}</svg>')


today = datetime.now(BD).date()
start = today - timedelta(days=(today.weekday() + 1) % 7 + 7 * (WEEKS - 1))  # a Sunday
days, by_repo = commits_per_day(start)
cells = {(i // 7, i % 7): days[start + timedelta(i)] for i in range((today - start).days + 1)}
if not any(cells.values()):
    sys.exit("No commits found; keeping the previous snake.")
path, eaten = route([c for c, n in cells.items() if n])
os.makedirs(OUT, exist_ok=True)
for theme in THEMES:
    with open(os.path.join(OUT, f"snake-{theme}.svg"), "w") as f:
        f.write(draw(cells, path, eaten, theme))
    with open(os.path.join(OUT, f"activity-{theme}.svg"), "w") as f:
        f.write(activity(days, by_repo, theme))
print(f"{sum(cells.values())} commits on {len(eaten)} days, loop {(len(path) - 1) * MS / 1000:.1f}s")

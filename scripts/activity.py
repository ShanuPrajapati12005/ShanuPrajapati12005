"""Refresh the profile from public GitHub data. Python 3.10+, no dependencies."""
import json
import os
import re
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen

USER = "ShanuPrajapati12005"
ROOT = Path(__file__).resolve().parents[1]


def fetch(url):
    headers = {"User-Agent": "Shanu-profile-refresh"}
    if url.startswith("https://api.github.com/") and os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urlopen(Request(url, headers=headers), timeout=30) as response:
        return response.read().decode()


def load_stats():
    calendar = fetch(f"https://github.com/users/{USER}/contributions")
    total = re.search(r'([\d,]+)\s+contributions?\s+in the last year', calendar)
    days = sorted((date.fromisoformat(day), int(level)) for day, level in
                  re.findall(r'data-date="([0-9-]+)"[^>]+data-level="([0-4])"', calendar))
    if not total or len(days) < 350 or len(days) > 371:
        raise ValueError("Incomplete public contribution calendar. Keeping existing card.")
    repos = []
    for page in range(1, 101):
        data = json.loads(fetch(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&page={page}"))
        repos.extend(repo for repo in data if not repo["fork"] and not repo["private"])
        if len(data) < 100:
            break
    languages = Counter()
    for repo in repos:
        if repo["name"].lower() != USER.lower() and repo["language"]:
            languages.update(json.loads(fetch(repo["languages_url"])))
    if not languages:
        raise ValueError("No public language data")
    return days, total.group(1), repos, languages


def snake_route(active, last_col):
    """Sweep alternating directions, turning just beyond each week's active days."""
    rows = {}
    for col, row in active:
        rows.setdefault(col, []).append(row)
    weeks = sorted(rows)
    y = 3
    turns = {}
    for i, col in enumerate(weeks):
        low, high = min(rows[col]), max(rows[col])
        following = rows[weeks[i + 1]] if i + 1 < len(weeks) else [3]
        enter = low if i % 2 == 0 else high
        leave = max(high, max(following)) if i % 2 == 0 else min(low, min(following))
        if i == 0:
            y = enter
        turns[col] = leave
    route = [(-1, y)]
    for col in range(last_col + 1):
        route.append((col, y))
        end = turns.get(col, y)
        while y != end:
            y += 1 if end > y else -1
            route.append((col, y))
    # The return leg passes below the calendar while the squares regenerate.
    route.extend((last_col + 1, r) for r in range(y, 8))
    route.extend((x, 7) for x in range(last_col, -2, -1))
    route.extend((-1, r) for r in range(6, route[0][1], -1))
    return route


def snake_calendar(days):
    palette = ["#282336", "#743544", "#bf4a39", "#ff783e", "#ffcb72"]
    start = days[0][0]
    cells = {divmod((d - start).days + (start.weekday() + 1) % 7, 7): level
             for d, level in days}
    active = {cell for cell, level in cells.items() if level}
    route = snake_route(active, max(x for x, y in cells))
    arrival = {point: index for index, point in enumerate(route)}
    tick = 0.125
    duration = len(route) * tick
    start_step = 12  # Begin with the entire tail visible, in sync with each bite.
    css = ['@keyframes travel {']
    for i, (x, y) in enumerate(route + route[:1]):
        css.append(f'{100*i/len(route):.3f}%{{transform:translate({47+x*19.7:.1f}px,{124+y*18}px)}}')
    css.append('}')
    css.append(f'.segment{{animation:travel {duration}s linear infinite}}')
    parts = []
    for (x, y), level in cells.items():
        attr = ''
        if level:
            i = arrival[x, y]
            bite = 100 * i / len(route)
            # Refill left-to-right after the last bite.
            refill = 100 * (len(route) - 51 + x * 0.7) / len(route)
            css.append(f'@keyframes bite{i}{{0%,{bite-.15:.3f}%{{fill:{palette[level]}}}'
                       f'{bite:.3f}%,{refill:.3f}%{{fill:{palette[0]}}}100%{{fill:{palette[level]}}}}}')
            attr = f' style="animation:bite{i} {duration}s linear {-start_step*tick}s infinite"'
        parts.append(f'<rect x="{39+x*19.7:.1f}" y="{117+y*18}" width="16" height="15" rx="3" fill="{palette[level]}"{attr}/>')
    css.append('@media(prefers-reduced-motion:reduce){.segment{display:none}rect{animation:none!important}}')
    colors = ['#dbfff4','#7dfed6','#51efc6','#32d3b2','#24bead','#20a7a6','#198d96','#157586','#105c74']
    for i in reversed(range(len(colors))):
        size = 9 - i * 0.55
        parts.append(f'<g class="segment" style="animation-delay:{(i-start_step)*tick}s">'
                     f'<rect x="{-size:.1f}" y="{-size:.1f}" width="{2*size:.1f}" height="{2*size:.1f}" rx="5" fill="{colors[i]}"/>')
        if i == 0:
            parts.append('<path d="M-4-2v4M4-2v4" stroke="#102128" stroke-width="3" stroke-linecap="round"/>')
        parts.append('</g>')
    return ['<style>', *css, '</style>', *parts]




def render(days, total, repos, languages):
    result = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="382" viewBox="0 0 1120 382">
<title>GitHub contribution snake and language use</title>
<style>
text{font-family:Arial,Helvetica,sans-serif;fill:#fff4e3}
.label{font-size:19px;fill:#cdc3d6}.num{font-size:40px;font-weight:bold}
</style>
<rect width="1120" height="382" fill="#100e19" rx="22"/>''']
    for x, count, title in [(39, total, "Contributions · 1 year"), (360, sum(l > 0 for d, l in days), "Active days"),
                            (625, len(repos), "Public repos¹"), (891, sum(r["stargazers_count"] for r in repos), "Stars earned¹")]:
        result.append(f'<text x="{x}" y="61" class="num">{count}</text><text x="{x}" y="92" class="label">{title}</text>')
    result.extend(snake_calendar(days))
    x = 39
    top = languages.most_common(4)
    other = languages.total() - sum(v for k, v in top)
    if other:
        top.append(("Other", other))
    for i, (name, count) in enumerate(top):
        ratio = count / languages.total()
        width = ratio * 1042
        color = ["#ff7842", "#a994ff", "#63d5f6", "#65dbb7", "#ffd579"][i]
        result.append(f'<rect x="{x:.2f}" y="277" width="{width:.2f}" height="10" fill="{color}"/>')
        x += width
        result.append(f'<circle cx="{46+i*216}" cy="317" r="6" fill="{color}"/><text x="{60+i*216}" y="323" font-size="18">{escape(name)} {ratio:.1%}</text>')
    result.append(f'<text x="39" y="360" class="label">¹ Excludes forks · Languages by code size, excluding forks and profile</text><text x="1080" y="360" text-anchor="end" class="label">{days[-1][0]:%d %b %Y}</text></svg>')
    return "\n".join(result)


def streak_card(days):
    current = best = 0
    for day, level in days:
        if level:
            current += 1
            best = max(best, current)
        elif day != days[-1][0]:
            current = 0
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="174" viewBox="0 0 1120 174">
<title>Current streak {current} days · Longest streak in the last year {best} days</title>
<style>
text{{font-family:Arial,Helvetica,sans-serif;fill:#fff4e3}}
@keyframes fire{{50%{{transform:scale(.92,1.07)}}}}.fire{{animation:fire 2.3s ease-in-out infinite;transform-origin:560px 128px}}
@keyframes sparks{{to{{stroke-dashoffset:-80}}}}.ring{{animation:sparks 9s linear infinite}}
@media(prefers-reduced-motion:reduce){{.fire,.ring{{animation:none}}}}
</style>
<rect width="1120" height="174" fill="#100e19" rx="22"/>
<circle cx="560" cy="87" r="66" fill="#2e1b23" stroke="#ff743d" stroke-width="3" stroke-dasharray="16 4" class="ring"/>
<g class="fire"><path d="M557 39Q598 62 593 99C588 144 519 133 527 91Q530 78 541 70L544 87Q565 71 557 39Z" fill="#ff6e35"/>
<path d="M559 128Q532 119 556 94L565 80Q590 122 559 128Z" fill="#ffda8a"/></g>
<g text-anchor="middle">
<text x="262" y="83" font-size="46" font-weight="bold">{current} {'day' if current == 1 else 'days'}</text>
<text x="262" y="121" font-size="22" style="fill:#f9a370">Current streak</text>
<text x="858" y="83" font-size="46" font-weight="bold">{best} {'day' if best == 1 else 'days'}</text>
<text x="858" y="121" font-size="22" style="fill:#f9a370">Longest streak · Past year</text>
</g></svg>'''


if __name__ == "__main__":
    stats = load_stats()
    card = render(*stats)
    streak = streak_card(stats[0])
    (ROOT / "assets" / "activity.svg").write_text(card, encoding="utf-8")
    (ROOT / "assets" / "streak.svg").write_text(streak, encoding="utf-8")

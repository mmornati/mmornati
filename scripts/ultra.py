#!/usr/bin/env python3
"""Real-World Ultra: the last 12 months on foot (from Intervals.icu, which
Garmin syncs into) next to the last 12 months of GitHub contributions.

Weekly D+ is drawn as bars, weekly contributions as a line on the same
53 weeks as the Commit Ultra-Trail. Official races become finisher medals.

Privacy: only aggregates leave Intervals.icu. The list endpoint is called
with an explicit field list (no GPS, no maps, no streams), activity names are
never shown except for races, and wellness is read for fitness (CTL) only.

If the API key is missing or the API fails, the existing SVGs are kept.
Standard library only.

Usage:
  INTERVALS_API_KEY=... GITHUB_TOKEN=... python3 scripts/ultra.py [--out assets/ultra]
  python3 scripts/ultra.py --data fixture.json     # offline: {"activities", "wellness", "weeks"}
  python3 scripts/ultra.py --placeholder           # card shown before the first sync
"""
import argparse
import base64
import json
import math
import os
import sys
import urllib.parse
import urllib.request
from datetime import date, timedelta
from html import escape

from trail import FONT

API = "https://intervals.icu/api/v1/athlete/{athlete}/{path}"
ACTIVITY_FIELDS = ("start_date_local,type,name,distance,moving_time,total_elevation_gain,icu_training_load,"
                   "race,sub_type,tags")
RACE_TAGS = {"race", "course"}                   # Intervals.icu tags that also mark a race
RACE_MARK = "🏁"                                  # ... and so does this in the activity name
FOOT = {"Run", "TrailRun", "VirtualRun", "Hike"}   # sports that count as the "ultra"
RACE_YEARS = 5                                     # how far back races are looked up
MAX_RACES = 5
# Garmin cuts activity names at ~40 characters; give races their real name by date.
RACE_NAMES = {
    "2026-09-13": "Trail de la Côte d'Opale 110K",
}

THEMES = {
    "dark": {"bg": "#0d1117", "frame": "#30363d", "fg": "#e6edf3", "muted": "#8b949e", "grid": "#21262d",
             "bar": "#3fb950", "bar_top": "#7ee787", "line": "#ffb547", "accent": "#ffb547", "race": "#f85149"},
    "light": {"bg": "#ffffff", "frame": "#d1d9e0", "fg": "#1f2328", "muted": "#59636e", "grid": "#d1d9e0",
              "bar": "#1a7f37", "bar_top": "#2da44e", "line": "#bc4c00", "accent": "#bc4c00", "race": "#cf222e"},
}
GOLD, SILVER, BRONZE = "#f2b84b", "#c3cad1", "#cd8a4f"

W, H = 960, 500
L, R = 56, 56
CHART_TOP, CHART_BOTTOM = 100, 262
STATS_Y = 344
MEDALS_Y = 390


# ---------------------------------------------------------------- data

def intervals(path, key, athlete="0", **params):
    url = API.format(athlete=athlete, path=path) + "?" + urllib.parse.urlencode(params)
    auth = base64.b64encode(f"API_KEY:{key}".encode()).decode()
    # Cloudflare in front of Intervals.icu rejects the default Python-urllib agent.
    req = urllib.request.Request(url, headers={"Authorization": f"Basic {auth}",
                                               "User-Agent": "marco-os-profile/1.0 (+github profile cards)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch(key, athlete, user, token):
    today = date.today()
    activities = intervals("activities", key, athlete, fields=ACTIVITY_FIELDS,
                           oldest=(today - timedelta(days=365 * RACE_YEARS)).isoformat(),
                           newest=today.isoformat())
    wellness = intervals("wellness", key, athlete, fields="id,ctl,atl",
                         oldest=(today - timedelta(days=14)).isoformat(), newest=today.isoformat())
    from gh import fetch_profile
    cal = fetch_profile(user, token)["contributionsCollection"]["contributionCalendar"]
    weeks = [[(d["date"], d["contributionCount"]) for d in w["contributionDays"]] for w in cal["weeks"]]
    return activities, wellness, weeks


def race_name(a):
    """The race's proper name: an override by date, else the activity name
    without emoji and stray separators."""
    day = a["start_date_local"][:10]
    if day in RACE_NAMES:
        return RACE_NAMES[day]
    name = "".join(ch for ch in (a.get("name") or "Race") if ord(ch) < 0x2000 or ch in "’–—")
    return " ".join(name.replace(" - ", " · ").split()).strip(" ·") or "Race"


def is_race(a):
    """Intervals.icu's race flag, a race tag, or a chequered flag in the name."""
    tags = {t.lower() for t in (a.get("tags") or [])}
    return (bool(a.get("race")) or a.get("sub_type") == "RACE" or bool(tags & RACE_TAGS)
            or RACE_MARK in (a.get("name") or ""))


def summarise(activities, wellness, weeks):
    """Everything the card shows, and nothing more."""
    first = date.fromisoformat(weeks[0][0][0])
    foot = [a for a in activities if a.get("type") in FOOT and a.get("start_date_local")]
    year = [a for a in foot if date.fromisoformat(a["start_date_local"][:10]) >= first]

    climb = [0.0] * len(weeks)
    for a in year:
        i = (date.fromisoformat(a["start_date_local"][:10]) - first).days // 7
        if 0 <= i < len(weeks):
            climb[i] += a.get("total_elevation_gain") or 0
    commits = [sum(n for _, n in w) for w in weeks]

    race_weeks = sorted({(date.fromisoformat(a["start_date_local"][:10]) - first).days // 7
                         for a in year if is_race(a)} & set(range(len(weeks))))
    races = sorted((a for a in foot if is_race(a)), key=lambda a: a["start_date_local"], reverse=True)[:MAX_RACES]
    ctl = next((w.get("ctl") for w in sorted(wellness, key=lambda w: w.get("id", ""), reverse=True)
                if w.get("ctl") is not None), None)
    best = max(range(len(weeks)), key=lambda i: climb[i])
    return {
        "first": first,
        "climb": climb,
        "commits": commits,
        "km": sum((a.get("distance") or 0) for a in year) / 1000,
        "dplus": sum(climb),
        "outings": len(year),
        "hours": sum((a.get("moving_time") or 0) for a in year) / 3600,
        "load": sum((a.get("icu_training_load") or 0) for a in year),
        "ctl": ctl,
        "best": (weeks[best][0][0], climb[best], commits[best]),
        "r": pearson(climb, commits),
        "race_weeks": race_weeks,
        "races": [{"date": a["start_date_local"][:10], "name": race_name(a),
                   "km": (a.get("distance") or 0) / 1000, "dplus": a.get("total_elevation_gain") or 0}
                  for a in races],
    }


def pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if not sx or not sy:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def verdict(r):
    if r is None:
        return "not enough data to compare yet"
    if r > 0.3:
        return "big climbing weeks are big coding weeks"
    if r < -0.3:
        return "when the mountains call, the keyboard waits"
    return "code and climbs run on separate legs"


# ---------------------------------------------------------------- drawing

def svg_open(a, title):
    a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
      f'role="img" aria-labelledby="t" font-family="{FONT}">')
    a(f'<title id="t">{escape(title)}</title>')


def header(a, c, sub):
    a(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{c["bg"]}" stroke="{c["frame"]}"/>')
    a(f'<text x="{L}" y="34" fill="{c["fg"]}" font-size="16" font-weight="800" letter-spacing="1">REAL-WORLD ULTRA</text>')
    a(f'<text x="{L}" y="52" fill="{c["muted"]}" font-size="11">{escape(sub)}</text>')


def medal(a, c, x, race, metal, delay):
    when = date.fromisoformat(race["date"])
    name = race["name"] if len(race["name"]) <= 32 else race["name"][:31] + "…"
    a(f'<g class="drop" style="animation-delay:{delay:.2f}s">'
      f'<path d="M{x - 12},{MEDALS_Y} L{x - 4},{MEDALS_Y + 26} L{x + 4},{MEDALS_Y + 26} L{x + 12},{MEDALS_Y} Z" fill="{c["race"]}"/>'
      f'<circle cx="{x}" cy="{MEDALS_Y + 44}" r="20" fill="{metal}"/>'
      f'<circle cx="{x}" cy="{MEDALS_Y + 44}" r="15" fill="none" stroke="#1a1200" stroke-opacity=".3" stroke-dasharray="2 2"/>'
      f'<text x="{x}" y="{MEDALS_Y + 48}" fill="#1a1200" font-size="10" font-weight="800" text-anchor="middle">{when:%Y}</text>'
      f'</g>'
      f'<text x="{x + 30}" y="{MEDALS_Y + 36}" fill="{c["fg"]}" font-size="11" font-weight="800">{escape(name)}</text>'
      f'<text x="{x + 30}" y="{MEDALS_Y + 51}" fill="{c["muted"]}" font-size="10">'
      f'{race["km"]:.1f} km · D+ {race["dplus"]:,.0f} m</text>'
      f'<text x="{x + 30}" y="{MEDALS_Y + 64}" fill="{c["muted"]}" font-size="9.5">{when:%d %b %Y}</text>')


def render(s, theme):
    c = THEMES[theme]
    n = len(s["climb"])
    iw = W - L - R
    bw = iw / n
    top_climb = max(s["climb"]) or 1
    top_commits = max(s["commits"]) or 1
    ih = CHART_BOTTOM - CHART_TOP

    out = []
    a = out.append
    svg_open(a, f'Real-World Ultra: {s["km"]:,.0f} km, {s["dplus"]:,.0f} m of climbing and {s["outings"]} outings '
                f'in the last 12 months, drawn against GitHub contributions. '
                + (f'Races: {"; ".join(r["name"] for r in s["races"])}.' if s["races"] else ""))
    a('<style>@keyframes grow{from{transform:scaleY(0)}to{transform:none}}'
      ' @keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}'
      ' @keyframes drop{0%{transform:translateY(-120px);opacity:0}60%{transform:translateY(6px);opacity:1}'
      '80%{transform:translateY(-3px)}100%{transform:none}}'
      ' .bar{transform-box:fill-box;transform-origin:50% 100%} .line{stroke-dasharray:1 1}'
      ' @media (prefers-reduced-motion:no-preference){.bar{animation:grow .9s cubic-bezier(.3,0,.2,1) both}'
      ' .line{animation:draw 2.2s cubic-bezier(.4,0,.2,1) .9s both} .drop{animation:drop .9s cubic-bezier(.3,0,.3,1) both}}</style>')
    header(a, c, f'last 12 months on foot · {s["outings"]} outings · {s["hours"]:,.0f} h moving · synced from Garmin via Intervals.icu')
    a(f'<text x="{W - R}" y="34" fill="{c["bar_top"]}" font-size="16" font-weight="800" text-anchor="end">'
      f'D+ {s["dplus"]:,.0f} m</text>')

    # Legend.
    a(f'<rect x="{L}" y="72" width="10" height="10" rx="2" fill="{c["bar"]}"/>'
      f'<text x="{L + 15}" y="81" fill="{c["muted"]}" font-size="10">D+ per week</text>'
      f'<line x1="{L + 110}" x2="{L + 126}" y1="77" y2="77" stroke="{c["line"]}" stroke-width="2.5"/>'
      f'<text x="{L + 132}" y="81" fill="{c["muted"]}" font-size="10">GitHub contributions</text>'
      f'<path d="M{L + 290},{72} v10 M{L + 290},{72} l8,3 l-8,3" stroke="{c["race"]}" fill="{c["race"]}" stroke-width="1.4"/>'
      f'<text x="{L + 304}" y="81" fill="{c["muted"]}" font-size="10">race</text>')

    for f in (0.25, 0.5, 0.75, 1):
        y = CHART_BOTTOM - f * ih
        a(f'<line x1="{L}" x2="{W - R}" y1="{y:.1f}" y2="{y:.1f}" stroke="{c["grid"]}" stroke-dasharray="2 5"/>')
    a(f'<text x="{L - 6}" y="{CHART_TOP + 4}" fill="{c["bar_top"]}" font-size="9" text-anchor="end">{top_climb:,.0f}</text>'
      f'<text x="{W - R + 6}" y="{CHART_TOP + 4}" fill="{c["line"]}" font-size="9">{top_commits}</text>')

    # Weekly D+ bars.
    for i, v in enumerate(s["climb"]):
        if not v:
            continue
        h = v / top_climb * ih
        x = L + i * bw
        a(f'<rect class="bar" style="animation-delay:{i * 0.012:.2f}s" x="{x + 1:.1f}" y="{CHART_BOTTOM - h:.1f}" '
          f'width="{bw - 2:.1f}" height="{h:.1f}" rx="1.5" fill="{c["bar"]}" fill-opacity=".75"/>')

    # A pennant above every week with a race in it.
    for w in s["race_weeks"]:
        h = s["climb"][w] / top_climb * ih
        x, y = L + (w + .5) * bw, CHART_BOTTOM - h - 6
        a(f'<g class="drop" style="animation-delay:1.2s"><line x1="{x:.1f}" x2="{x:.1f}" y1="{y:.1f}" y2="{y - 14:.1f}" '
          f'stroke="{c["race"]}" stroke-width="1.4"/><path d="M{x:.1f},{y - 14:.1f} l9,3.5 l-9,3.5 z" fill="{c["race"]}"/></g>')

    # Weekly contributions line on top.
    pts = [(L + (i + .5) * bw, CHART_BOTTOM - v / top_commits * ih) for i, v in enumerate(s["commits"])]
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    a(f'<path class="line" pathLength="1" d="{d}" fill="none" stroke="{c["line"]}" stroke-width="2.2" '
      f'stroke-linejoin="round" stroke-linecap="round"/>')
    a(f'<line x1="{L}" x2="{W - R}" y1="{CHART_BOTTOM}" y2="{CHART_BOTTOM}" stroke="{c["grid"]}"/>')

    # Month ticks.
    seen = set()
    for i in range(n):
        day = s["first"] + timedelta(days=7 * i)
        if day.month not in seen and day.day <= 7:
            seen.add(day.month)
            a(f'<text x="{L + i * bw:.1f}" y="{CHART_BOTTOM + 14}" fill="{c["muted"]}" font-size="9">{day:%b}</text>')

    # Best week callout and the correlation verdict.
    bweek, bclimb, bcommits = s["best"]
    r = s["r"]
    a(f'<text x="{L}" y="{CHART_BOTTOM + 34}" fill="{c["muted"]}" font-size="10.5">'
      f'biggest week {date.fromisoformat(bweek):%d %b}: <tspan fill="{c["bar_top"]}" font-weight="700">{bclimb:,.0f} m D+</tspan>'
      f' and <tspan fill="{c["line"]}" font-weight="700">{bcommits} contributions</tspan></text>')
    a(f'<text x="{W - R}" y="{CHART_BOTTOM + 34}" fill="{c["muted"]}" font-size="10.5" text-anchor="end">'
      + (f'r = {r:+.2f} · ' if r is not None else "") + f'{escape(verdict(r))}</text>')

    # Stats strip.
    stats = [("DISTANCE", f'{s["km"]:,.0f} km'), ("ELEVATION", f'{s["dplus"]:,.0f} m'),
             ("OUTINGS", f'{s["outings"]}'), ("TRAINING LOAD", f'{s["load"]:,.0f}'),
             ("FITNESS (CTL)", f'{s["ctl"]:.0f}' if s["ctl"] is not None else "—")]
    a(f'<line x1="{L}" x2="{W - R}" y1="{STATS_Y - 30}" y2="{STATS_Y - 30}" stroke="{c["grid"]}"/>')
    col = (W - L - R) / len(stats)
    for i, (k, v) in enumerate(stats):
        x = L + i * col
        a(f'<text x="{x:.1f}" y="{STATS_Y - 8}" fill="{c["muted"]}" font-size="9.5" letter-spacing="1.2">{k}</text>'
          f'<text x="{x:.1f}" y="{STATS_Y + 16}" fill="{c["fg"]}" font-size="20" font-weight="800">{v}</text>')

    # Race medals.
    a(f'<line x1="{L}" x2="{W - R}" y1="{MEDALS_Y - 12}" y2="{MEDALS_Y - 12}" stroke="{c["grid"]}"/>')
    if s["races"]:
        width = (W - L - R) / len(s["races"])
        metals = [GOLD, SILVER, BRONZE]
        for i, race in enumerate(s["races"]):
            medal(a, c, L + 22 + i * width, race, metals[i % 3], 0.4 + i * 0.2)
    else:
        a(f'<text x="{W / 2}" y="{MEDALS_Y + 48}" fill="{c["muted"]}" font-size="11" text-anchor="middle">'
          f'no race on the calendar yet · the next bib is coming</text>')
    a(f'<text x="{W - R}" y="{H - 10}" fill="{c["muted"]}" font-size="9" text-anchor="end" opacity=".8">'
      f'updated {date.today():%Y-%m-%d}</text>')
    a('</svg>')
    return "\n".join(out)


def render_placeholder(theme):
    c = THEMES[theme]
    out = []
    a = out.append
    svg_open(a, "Real-World Ultra: waiting for the first sync from Intervals.icu")
    header(a, c, "last 12 months on foot · synced from Garmin via Intervals.icu")
    a(f'<text x="{W / 2}" y="{H / 2}" fill="{c["muted"]}" font-size="13" text-anchor="middle">'
      f'warming up at the start line · waiting for the first sync</text>')
    a('</svg>')
    return "\n".join(out)


def write(out_dir, render_fn, *args):
    os.makedirs(out_dir, exist_ok=True)
    for theme in THEMES:
        path = os.path.join(out_dir, f"ultra-{theme}.svg")
        with open(path, "w") as f:
            f.write(render_fn(*args, theme))
        print(f"wrote {path}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--user", default=os.environ.get("GITHUB_USER", "mmornati"))
    p.add_argument("--athlete", default=os.environ.get("INTERVALS_ATHLETE_ID", "0"),
                   help="Intervals.icu athlete id; 0 means the owner of the API key")
    p.add_argument("--out", default="assets/ultra")
    p.add_argument("--data", help="offline JSON with activities, wellness and weeks")
    p.add_argument("--placeholder", action="store_true")
    args = p.parse_args()

    if args.placeholder:
        return write(args.out, render_placeholder)
    if args.data:
        raw = json.load(open(args.data))
        activities, wellness, weeks = raw["activities"], raw["wellness"], raw["weeks"]
    else:
        key = os.environ.get("INTERVALS_API_KEY")
        if not key:
            print("warning: INTERVALS_API_KEY not set, keeping the current ultra card")
            return
        try:
            activities, wellness, weeks = fetch(key, args.athlete, args.user, os.environ["GITHUB_TOKEN"])
        except Exception as e:  # never publish an empty card because an API hiccuped
            print(f"warning: could not refresh the ultra card ({e}), keeping the current one", file=sys.stderr)
            return
    summary = summarise(activities, wellness, weeks)
    print(f"{len(activities)} activities, {summary['outings']} on foot in 12 months, "
          f"{len(summary['races'])} races: {', '.join(r['date'] for r in summary['races']) or 'none'}")
    write(args.out, render, summary)


if __name__ == "__main__":
    main()

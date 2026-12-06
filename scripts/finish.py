#!/usr/bin/env python3
"""Finish line: the README footer. A finish arch whose tape snaps on load,
the race clock since joining GitHub, and one checkpoint button per social link
(separate SVGs, so the README can wrap each in a real link).

Writes dark and light variants. Standard library only; GITHUB_TOKEN is
optional and only used to start the race clock on the real join date.

Usage:
  [GITHUB_TOKEN=...] python3 scripts/finish.py [--user mmornati] [--out assets/finish]
"""
import argparse
import os
from datetime import datetime, timezone
from html import escape

from trail import FONT

MOTTO = "Move People Through the Wonders of Sport"
CLUB = "proudly part of Decathlon Digital"
FALLBACK_START = "2009-01-01T00:00:00Z"
# (file name, label, sub-label). The links themselves live in the README.
CHECKPOINTS = [("linkedin", "LINKEDIN", "career"), ("mastodon", "MASTODON", "toots"),
               ("blog", "BLOG", "deep-dives"), ("medium", "MEDIUM", "articles")]

THEMES = {
    "dark": {"bg": "#0d1117", "frame": "#30363d", "fg": "#e6edf3", "muted": "#8b949e",
             "accent": "#ffb547", "tape": "#f85149", "band": "#3643ba", "chk": "#e6edf3"},
    "light": {"bg": "#ffffff", "frame": "#d1d9e0", "fg": "#1f2328", "muted": "#59636e",
              "accent": "#bc4c00", "tape": "#cf222e", "band": "#3643ba", "chk": "#1f2328"},
}
W, H = 960, 190
POST_L, POST_R, TAPE_Y = 70, 890, 112
BTN_W, BTN_H = 222, 46


def race_clock(created):
    start = datetime.fromisoformat(created.replace("Z", "+00:00"))
    now = datetime.now(timezone.utc)
    months = (now.year - start.year) * 12 + now.month - start.month - (now.day < start.day)
    days = (now - start).days
    return f"{months // 12}y {months % 12:02d}m", f"{days:,} days", start.year


def render_arch(created, theme):
    c = THEMES[theme]
    clock, days, year = race_clock(created)
    mid = (POST_L + POST_R) / 2
    out = []
    a = out.append
    a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
      f'role="img" aria-labelledby="t" font-family="{FONT}">')
    a(f'<title id="t">Finish line. Race clock {clock} since {year}, still running. {escape(MOTTO)}</title>')
    a(f'<style>.tl{{transform-box:view-box;transform-origin:{POST_L}px {TAPE_Y}px}}'
      f' .tr{{transform-box:view-box;transform-origin:{POST_R}px {TAPE_Y}px}}'
      ' @keyframes snapL{0%,30%{transform:none}100%{transform:rotate(68deg)}}'
      ' @keyframes snapR{0%,30%{transform:none}100%{transform:rotate(-68deg)}}'
      ' @keyframes up{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}'
      ' .up{transform-box:fill-box}'
      ' @media (prefers-reduced-motion:no-preference){'
      '.tl{animation:snapL 1.4s cubic-bezier(.5,0,.2,1) .6s both} .tr{animation:snapR 1.4s cubic-bezier(.5,0,.2,1) .6s both}'
      ' .up{animation:up .8s ease-out 1.6s both}}'
      ' @media (prefers-reduced-motion:reduce){.tl{transform:rotate(68deg)} .tr{transform:rotate(-68deg)}}</style>')
    a(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{c["bg"]}" stroke="{c["frame"]}"/>')

    # Arch: two posts and a checkered banner.
    for x in (POST_L, POST_R):
        a(f'<rect x="{x - 4}" y="22" width="8" height="{H - 40}" rx="2" fill="{c["band"]}"/>')
    a(f'<rect x="{POST_L - 4}" y="18" width="{POST_R - POST_L + 8}" height="34" rx="4" fill="{c["band"]}"/>')
    sq = 8
    for k in range(int((POST_R - POST_L) / sq)):
        for j in range(2):
            if (k + j) % 2 == 0:
                a(f'<rect x="{POST_L + k * sq}" y="{52 + j * sq}" width="{sq}" height="{sq}" fill="{c["chk"]}"/>')
    a(f'<text x="{mid}" y="42" fill="#ffffff" font-size="18" font-weight="800" letter-spacing="10" '
      f'text-anchor="middle">FINISH</text>')

    # The tape, in two halves that snap apart.
    for cls, x0, x1 in (("tl", POST_L, mid), ("tr", mid, POST_R)):
        a(f'<g class="{cls}"><rect x="{min(x0, x1)}" y="{TAPE_Y - 3}" width="{abs(x1 - x0)}" height="6" fill="{c["tape"]}"/>'
          f'<path d="M{min(x0, x1)},{TAPE_Y} h{abs(x1 - x0)}" stroke="#ffffff" stroke-width="1" stroke-dasharray="10 10" opacity=".6"/></g>')

    # Race clock and motto, revealed once the tape is gone.
    a(f'<g class="up"><text x="{mid}" y="104" fill="{c["accent"]}" font-size="30" font-weight="800" text-anchor="middle">'
      f'{clock}</text>'
      f'<text x="{mid}" y="126" fill="{c["muted"]}" font-size="11" text-anchor="middle" letter-spacing="1.5">'
      f'RACE CLOCK · {days} SINCE {year} · STILL RUNNING</text>'
      f'<text x="{mid}" y="156" fill="{c["fg"]}" font-size="13" font-style="italic" text-anchor="middle">'
      f'“{escape(MOTTO)}”</text>'
      f'<text x="{mid}" y="174" fill="{c["muted"]}" font-size="10.5" text-anchor="middle">{escape(CLUB)}</text></g>')
    a('</svg>')
    return "\n".join(out)


def render_checkpoint(i, label, sub, theme):
    c = THEMES[theme]
    out = []
    a = out.append
    a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {BTN_W} {BTN_H}" width="{BTN_W}" height="{BTN_H}" '
      f'role="img" aria-labelledby="t" font-family="{FONT}">')
    a(f'<title id="t">Checkpoint {i}: {label.title()}</title>')
    a(f'<rect x="0.5" y="0.5" width="{BTN_W - 1}" height="{BTN_H - 1}" rx="8" fill="{c["bg"]}" stroke="{c["frame"]}"/>')
    a(f'<rect x="8" y="8" width="44" height="{BTN_H - 16}" rx="4" fill="{c["band"]}"/>'
      f'<text x="30" y="{BTN_H / 2 + 4.5}" fill="#ffffff" font-size="12" font-weight="800" text-anchor="middle">CP{i}</text>')
    a(f'<text x="64" y="21" fill="{c["fg"]}" font-size="13" font-weight="800" letter-spacing="1">{escape(label)}</text>'
      f'<text x="64" y="35" fill="{c["muted"]}" font-size="10">{escape(sub)}</text>')
    a(f'<text x="{BTN_W - 16}" y="{BTN_H / 2 + 5}" fill="{c["accent"]}" font-size="15" font-weight="800" '
      f'text-anchor="end">↗</text>')
    a('</svg>')
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--user", default=os.environ.get("GITHUB_USER", "mmornati"))
    p.add_argument("--out", default="assets/finish")
    args = p.parse_args()
    created = FALLBACK_START
    if os.environ.get("GITHUB_TOKEN"):
        from gh import gql
        created = gql("query($l:String!){user(login:$l){createdAt}}", os.environ["GITHUB_TOKEN"],
                      {"l": args.user})["user"]["createdAt"]
    os.makedirs(args.out, exist_ok=True)
    files = {f"finish-{t}.svg": render_arch(created, t) for t in THEMES}
    for i, (name, label, sub) in enumerate(CHECKPOINTS, 1):
        for t in THEMES:
            files[f"cp-{name}-{t}.svg"] = render_checkpoint(i, label, sub, t)
    for name, svg in files.items():
        with open(os.path.join(args.out, name), "w") as f:
            f.write(svg)
    print(f"wrote {len(files)} files to {args.out}")


if __name__ == "__main__":
    main()

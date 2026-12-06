#!/usr/bin/env python3
"""Drop bag: the toolkit as luggage tags packed in a race drop bag.

Static content: edit KIT below. Tags pop into their compartment one by one
on load (CSS, skipped under prefers-reduced-motion). Writes dark and light
variants. Standard library only.

Usage:
  python3 scripts/dropbag.py [--out assets/dropbag]
"""
import argparse
import os
from html import escape

from trail import FONT

# (compartment, [(tool, brand colour)])
KIT = [
    ("BACKEND & ARCHITECTURE", [("Java", "#ED8B00"), ("Spring Boot", "#6DB33F"), ("Quarkus", "#4695EB"),
                                ("Python", "#3776AB"), ("Ruby", "#CC342D")]),
    ("DEVOPS & CLOUD", [("Kubernetes", "#326CE5"), ("Terraform", "#7B42BC"), ("Google Cloud", "#4285F4"),
                        ("AWS", "#FF9900"), ("GitHub Actions", "#2088FF")]),
    ("AI & AUTOMATION", [("Claude Code", "#D97757"), ("Cursor", "#9ca3af"), ("Copilot", "#8957E5"),
                         ("MCP Toolbox", "#6C7CFF"), ("Home Assistant", "#41BDF5")]),
]

THEMES = {
    "dark": {"bg": "#0d1117", "panel": "#161b22", "frame": "#30363d", "fg": "#e6edf3", "muted": "#8b949e",
             "tag": "#1f2630", "accent": "#ffb547", "zip": "#484f58"},
    "light": {"bg": "#ffffff", "panel": "#f6f8fa", "frame": "#d1d9e0", "fg": "#1f2328", "muted": "#59636e",
              "tag": "#ffffff", "accent": "#bc4c00", "zip": "#afb8c1"},
}

W = 960
PAD = 40
TOP = 78          # first compartment top
TAG_H = 30
TAG_GAP = 10


def tag(x, y, w, name, colour, c, delay):
    """A luggage tag: rounded card, punched hole with a loop of string, brand stripe."""
    return (f'<g class="pop" style="animation-delay:{delay:.2f}s">'
            f'<path d="M{x + 14},{y} h{w - 14} a4,4 0 0 1 4,4 v{TAG_H - 8} a4,4 0 0 1 -4,4 h-{w - 14} '
            f'l-14,-{TAG_H / 2 - 4} v-8 z" fill="{c["tag"]}" stroke="{c["frame"]}"/>'
            f'<circle cx="{x + 10}" cy="{y + TAG_H / 2}" r="3" fill="{c["panel"]}" stroke="{c["muted"]}"/>'
            f'<path d="M{x + 7},{y + TAG_H / 2} q-12,-10 -4,-20" fill="none" stroke="{c["muted"]}" stroke-width="1.2"/>'
            f'<rect x="{x + 20}" y="{y + 8}" width="4" height="{TAG_H - 16}" rx="2" fill="{colour}"/>'
            f'<text x="{x + 32}" y="{y + TAG_H / 2 + 4.5}" fill="{c["fg"]}" font-size="12.5" font-weight="700">'
            f'{escape(name)}</text></g>')


def render(theme):
    c = THEMES[theme]
    cols = len(KIT)
    col_w = (W - 2 * PAD - (cols - 1) * 20) / cols
    rows = max(len(items) for _, items in KIT)
    panel_h = 44 + rows * (TAG_H + TAG_GAP)
    h = TOP + panel_h + 34

    out = []
    a = out.append
    a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" '
      f'role="img" aria-labelledby="t" font-family="{FONT}">')
    a('<title id="t">Drop bag: ' + escape("; ".join(f"{k}: {', '.join(n for n, _ in v)}" for k, v in KIT)) + '</title>')
    a('<style>@keyframes pop{0%{opacity:0;transform:translateY(-14px) rotate(-4deg)}'
      '70%{opacity:1;transform:translateY(2px) rotate(1deg)}100%{opacity:1;transform:none}}'
      ' .pop{transform-box:fill-box;transform-origin:0 50%}'
      ' @media (prefers-reduced-motion:no-preference){.pop{animation:pop .55s cubic-bezier(.3,0,.3,1) both}}</style>')
    a(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{h - 1}" rx="12" fill="{c["bg"]}" stroke="{c["frame"]}"/>')
    a(f'<text x="{PAD}" y="36" fill="{c["fg"]}" font-size="16" font-weight="800" letter-spacing="1">DROP BAG · CP 42</text>')
    a(f'<text x="{PAD}" y="54" fill="{c["muted"]}" font-size="11">what I carry from one aid station to the next</text>')
    a(f'<text x="{W - PAD}" y="36" fill="{c["accent"]}" font-size="12" font-weight="800" text-anchor="end">'
      f'MANDATORY KIT ✓</text>')

    delay = 0.2
    for i, (title, items) in enumerate(KIT):
        x = PAD + i * (col_w + 20)
        a(f'<rect x="{x:.1f}" y="{TOP}" width="{col_w:.1f}" height="{panel_h}" rx="10" fill="{c["panel"]}" '
          f'stroke="{c["frame"]}"/>')
        # Zip along the top of each compartment.
        a(f'<line x1="{x + 12:.1f}" x2="{x + col_w - 12:.1f}" y1="{TOP + 30}" y2="{TOP + 30}" stroke="{c["zip"]}" '
          f'stroke-width="3" stroke-dasharray="2 2"/>'
          f'<rect x="{x + col_w - 30:.1f}" y="{TOP + 24}" width="10" height="12" rx="2" fill="{c["accent"]}"/>')
        a(f'<text x="{x + 14:.1f}" y="{TOP + 20}" fill="{c["muted"]}" font-size="10.5" font-weight="700" '
          f'letter-spacing="1.2">{escape(title)}</text>')
        for k, (name, colour) in enumerate(items):
            y = TOP + 44 + k * (TAG_H + TAG_GAP)
            a(tag(x + 22, y, col_w - 44, name, colour, c, delay))
            delay += 0.07
    a('</svg>')
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="assets/dropbag")
    args = p.parse_args()
    os.makedirs(args.out, exist_ok=True)
    for theme in THEMES:
        path = os.path.join(args.out, f"dropbag-{theme}.svg")
        with open(path, "w") as f:
            f.write(render(theme))
        print(f"wrote {path}")


if __name__ == "__main__":
    main()

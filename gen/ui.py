"""What every section of the README shares: the two palettes, text and panel
helpers, and the markup for a themed picture. Dark is github's own primer
tokens, light is the engraved parchment of the orrery.
"""
import json
import os
import random
import sys
import urllib.request
from xml.sax.saxutils import escape

import solar

RAW = "https://raw.githubusercontent.com/shwetankg07/shwetankg07/output/"
USER = "shwetankg07"

MONO = 'ui-monospace,SFMono-Regular,"JetBrains Mono",Menlo,Consolas,monospace'
DARK = {
    # github's own primer tokens (@primer/primitives, dark): fg.default, fg.muted, border.default, ...
    "dark": True, "text": "#f0f6fc", "muted": "#9198a1", "faint": "#3d444d", "bg1": "#0d1117", "bg2": "#151b23",
    "code_bg": "#151b23", "code": "#4493f8", "key": "#4493f8", "prompt": "#3fb950", "add": "#3fb950",
    "rem": "#f85149", "merge": "#ab7df8", "hl": "#ab7df8", "comment": "#9198a1",
    "title": MONO, "body": MONO, "italic": "normal",
}
LIGHT = {
    "dark": False, "text": "#3a2e22", "muted": "#76664f", "faint": "#c9b896", "bg1": "#f7f0df", "bg2": "#ede1c5",
    "code_bg": "#efe4c9", "code": "#6b4f1d", "key": "#8a5a1c", "prompt": "#a8834a", "add": "#4d7a3a",
    "rem": "#a0463c", "merge": "#6f4a8e", "hl": "#6f4a8e", "comment": "#9a8a70",
    "title": 'Georgia,"Times New Roman",serif', "body": '"Courier New",Courier,monospace', "italic": "italic",
}
ROMAN = ["I", "II", "III", "IV", "V", "VI"]
# github's language colours (linguist), for the dots and each card's glow
LINGUIST = {"JavaScript": "#f1e05a", "TypeScript": "#3178c6", "Python": "#3572A5", "C++": "#f34b7d",
            "Shell": "#89e051", "QML": "#44a51c"}


def get(url, raw=False):
    req = urllib.request.Request(url, headers={"User-Agent": "cards", "Accept": "application/json"})
    if url.startswith("https://api.github.com") and os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read().decode()
            return body if raw else json.loads(body)
    except Exception as e:  # noqa: BLE001 - any failure just means "draw a dash"
        print(f"  {url}: {e}", file=sys.stderr)
        return None


def hexmix(a, b, t):
    return "#%02x%02x%02x" % tuple(int(k) for k in solar.mix(solar.rgb(a), solar.rgb(b), t))


def accent(lang, th):
    if th["dark"]:
        return LINGUIST.get(lang, th["muted"])
    return hexmix(solar.WASH.get(lang, "#99938a"), th["text"], .45)


def txt(x, y, s, size, fill, th, weight=400, font=None, anchor="start", extra=""):
    font = font or th["body"]
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family=\'{font}\' font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}"{extra}>{escape(s)}</text>')


def title_txt(x, y, s, size, fill, th, anchor="start"):
    return txt(x, y, s, size, fill, th, weight=700, font=th["title"], anchor=anchor,
               extra=f' font-style="{th["italic"]}"')


def wrap(s, width):
    lines, line = [], ""
    for word in s.split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line] if line else lines


def svg(w, h, body, label, css=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{escape(label, {chr(34): "&quot;"})}"><title>{escape(label)}</title>'
            f'<style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}'
            f'.l,.c{{opacity:1!important}}}}</style>{body}</svg>')


def frame(w, h, th, seed=None, border=None, glow=None):
    """card background: a quiet dark panel with a hairline edge, or plain
    parchment with a single ink rule"""
    if not th["dark"]:
        return (f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" fill="{th["bg1"]}" stroke="{th["text"]}" '
                f'stroke-opacity=".55"/>')
    halo = (f'<radialGradient id="glw" cx="1" cy="0" r="1"><stop offset="0" stop-color="{glow}" stop-opacity=".13"/>'
            f'<stop offset=".6" stop-color="{glow}" stop-opacity="0"/></radialGradient>') if glow else ""
    return (f'<defs><linearGradient id="bgf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#151b23"/>'
            f'<stop offset="1" stop-color="#0d1117"/></linearGradient><linearGradient id="sheen" x1="0" x2="1">'
            f'<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".14"/>'
            f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>{halo}</defs>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" fill="url(#bgf)"/>'
            + (f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" fill="url(#glw)"/>' if glow else "")
            + f'<line x1="20" x2="{w - 20}" y1="1" y2="1" stroke="url(#sheen)"/>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" fill="none" stroke="#3d444d" stroke-opacity=".8"/>')


def slug(s):
    return "".join(c if c.isalnum() or c in "-_." else "-" for c in s)


def pic(stem, alt, size='width="100%"', href=None):
    tag = (f'<picture><source media="(prefers-color-scheme: dark)" srcset="{RAW}{stem}-dark.svg">'
           f'<img alt="{escape(alt, {chr(34): "&quot;"})}" src="{RAW}{stem}-light.svg" {size}></picture>')
    return f'<a href="{href}">{tag}</a>' if href else tag


HALF, CARD = 430, 422  # a half-width picture, and the card inside it


def half(h, body, side, label, css=""):
    """one of two cards on a row. The 16 units between them are transparent
    and part of the pictures, so the README can butt two 50% images together."""
    return svg(HALF, h, f'<g transform="translate({0 if side == "l" else HALF - CARD},0)">{body}</g>', label, css)


def sides(items):
    return [(x, "lr"[i % 2]) for i, x in enumerate(items)]


def grid(pics):
    """50% pictures, two to a row, with no whitespace between them to wrap on"""
    return "<p>\n" + "<!--\n-->".join(pics) + "\n</p>"


def stars(w, h, seed, n, th, keep=None):
    """a quiet field of fixed stars for a panel's background: points of light on
    dark, the small engraved crosses of the orrery on light. keep(x, y) -> False
    leaves a spot empty, for the places that hold text."""
    rnd, out = random.Random(seed), []
    for _ in range(n):
        x, y, m = rnd.uniform(8, w - 8), rnd.uniform(8, h - 8), rnd.random() ** 3
        if keep and not keep(x, y):
            continue
        if th["dark"]:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{.45 + .8 * m:.2f}" fill="#d6e6ff" opacity="{.18 + .5 * m:.2f}"/>')
        else:
            r = 1.2 + 1.6 * m
            out.append(f'<path d="M{x - r:.1f},{y:.1f}h{2 * r:.1f}M{x:.1f},{y - r:.1f}v{2 * r:.1f}" stroke="{th["text"]}" '
                       f'stroke-width=".6" opacity=".28"/>')
    return "".join(out)

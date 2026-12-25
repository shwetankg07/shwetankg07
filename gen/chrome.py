"""Section headings, the solar system's key and the footer links. All of it is
drawn with the solar system's own gradients and parts, so a ring in the key is
the same ring as in the picture above it.
"""
import math
import random

import solar
from ui import ROMAN, frame, stars, svg, title_txt, txt

SPIN = (".o,.c{transform-origin:0 0}.o,.c,.f,.b{animation:0s linear infinite}.o{animation-name:o}.c{animation-name:c}"
        ".f{animation-name:f}.b{animation-name:b}@keyframes o{to{transform:rotate(360deg)}}"
        "@keyframes c{to{transform:rotate(-360deg)}}@keyframes f{0%,49.9%{opacity:1}50%,100%{opacity:0}}"
        "@keyframes b{0%,49.9%{opacity:0}50%,100%{opacity:1}}")


def sky(th):
    return solar.DARK if th["dark"] else solar.LIGHT


def defs(th, more=""):
    return f'<defs>{solar.gradients(sky(th))}{more}</defs>'


def fit(s, x, y, size, fill, th, em=.6, **kw):
    """text held to the width it was planned for, whatever font the reader has"""
    extra = f' textLength="{len(s) * size * em:.1f}"' + kw.pop("extra", "")
    return txt(x, y, s, size, fill, th, extra=extra, **kw)


def planet(r, lang, th, lit=180, ring=False, glow=1.9, shade=1):
    """solar.planet() without its texture and orbit; lit is where its sun is, in degrees"""
    s, k = sky(th), solar.lang_key(lang)
    halves = ["", ""]
    if ring:
        bands = ((1.38, .3), (1.55, .55), (1.72, .35), (1.93, .5), (2.12, .28))
        for b, op in bands if th["dark"] else ((1.7, .9), (2.05, .7)):
            rx, ry = r * b, r * b * solar.TILT
            for i in (0, 1):
                halves[i] += (f'<path d="M{-rx:.1f},0A{rx:.1f},{ry:.1f} 0 0 {1 - i} {rx:.1f},0" fill="none" opacity="{op}" '
                              f'stroke="{"#efe3c4" if th["dark"] else s["ring"]}" stroke-width="{r * .13:.2f}"/>')
    if th["dark"]:
        deep, _, bright, _ = ramp = solar.RAMP[lang]
        waves = "".join(
            f'<path d="M-1,{y}q.3,{d},.7,0t.7,0t.7,0" stroke="{c}" stroke-width="{w}" opacity=".75"/>'
            for y, d, c, w in ((-.72, .2, deep, .2), (-.42, -.18, bright, .16), (-.12, .16, deep, .16), (.12, .2, bright, .12),
                               (.36, -.2, deep, .22), (.66, .14, bright, .14)))
        body = (f'<g transform="scale({r})"><g clip-path="url(#unit)" fill="none"><circle r="1" fill="{ramp[1]}"/>{waves}</g>'
                f'<circle r="1" fill="url(#limb)"/></g><g transform="rotate({lit})">'
                f'<circle r="{r}" fill="url(#shade)" opacity="{shade}"/>'
                f'<circle r="{r - .5:.1f}" fill="none" stroke="url(#rim)" stroke-width="1.2"/></g>')
        halves[0] = f'<circle r="{r * glow:.1f}" fill="url(#glow-{k})"/>' + halves[0]
    else:
        body = (f'<circle r="{r}" fill="url(#p-{k})"/><g transform="rotate({lit})"><path d="M0,{-r}A{r},{r} 0 0 0 0,{r}'
                f'A{r * .4:.1f},{r} 0 0 1 0,{-r}Z" fill="url(#hatch)"/></g><circle r="{r}" fill="none" stroke="{s["label"]}" '
                f'stroke-width=".9"/>')
    return halves[0] + body + halves[1]


def moon(size, th):
    if th["dark"]:
        return f'<circle r="{size}" fill="url(#moon)"/>'
    return f'<circle r="{size}" fill="{solar.LIGHT["moon"]}" stroke="{th["text"]}" stroke-width=".7"/>'


def heading(text, n, th, count=None):
    """a section title whose rule is an orbit. The body on it is that section's
    own kind: merged PRs are moons, packages have rings, the rest are planets."""
    w, h = 860, 56
    dark, base = th["dark"], 37
    if dark:
        tw = len(text) * 12
        body = fit(text, 2, base, 20, th["text"], th, weight=600)
        if count is not None:
            cw = len(str(count)) * 7.8 + 16
            body += (f'<rect x="{tw + 14}" y="19.5" width="{cw:.1f}" height="22" rx="11" fill="#656c76" fill-opacity=".2"/>'
                     + txt(tw + 14 + cw / 2, 35, str(count), 13, th["text"], th, 500, anchor="middle"))
            tw += cw + 14
        x0, x1 = tw + 20, w - 2
    else:
        cap = text.upper()
        tw = len(cap) * 16
        body = fit(cap, 2, base, 16, th["text"], th, em=1, weight=700, font=th["title"])
        it = f' font-style="{th["italic"]}"'
        if count is not None:
            body += txt(tw + 12, base, str(count), 16, th["key"], th, font=th["title"], extra=it)
            tw += len(str(count)) * 10 + 12
        body += txt(w - 2, base, f"Tab. {ROMAN[n]}.", 15, th["text"], th, font=th["title"], anchor="end", extra=it)
        x0, x1 = tw + 18, w - 84

    # a shallow arc of a very big circle: turning the body about its centre keeps it exactly on the line
    end, sag, half = 39, 13, (x1 - x0) / 2
    R = (half ** 2 + sag ** 2) / (2 * sag)
    cx, cy, a = x0 + half, end - sag + R, math.degrees(math.asin(half / R))
    arc = f'M{x0:.1f},{end}A{R:.0f},{R:.0f} 0 0 1 {x1:.1f},{end}'
    lang = ("CSS", "Python", "TypeScript")[(n - 1) % 3]
    top = f'translate({cx:.1f},{cy - R:.1f})'
    if dark:
        colour = solar.RAMP[lang][2]
        more = ('<linearGradient id="ln">' + "".join(
            f'<stop offset="{o}" stop-color="#8b949e" stop-opacity="{op}"/>' for o, op in ((0, .15), (.5, .5), (1, .08)))
                + '</linearGradient>'
                f'<linearGradient id="tr"><stop offset="0" stop-color="{colour}" stop-opacity="0"/>'
                f'<stop offset="1" stop-color="{colour}" stop-opacity=".9"/></linearGradient>')
        body += f'<path d="{arc}" fill="none" stroke="url(#ln)"/>'
        back = 130
        trail = (f'<path d="M{-back},{back ** 2 / 2 / R:.2f}A{R:.0f},{R:.0f} 0 0 1 0,0" fill="none" stroke="url(#tr)" '
                 f'stroke-width="2"/>')
    else:
        more, trail = "", ""
        body += (f'<g fill="none" stroke="{th["text"]}"><path d="{arc}" stroke-width=".8" opacity=".7"/>'
                 f'<path d="{arc}" stroke-width="5" stroke-dasharray=".6 7.4" opacity=".4" transform="translate(0,2.5)"/>'
                 f'<path d="{arc}" stroke-width="8" stroke-dasharray=".8 39.2" opacity=".6" transform="translate(0,4)"/></g>')
    mate = f'<g transform="translate(17,-6)">{moon(2.6, th)}</g>' if n == 1 else ""
    body += (f'<g class="go"><g transform="{top}">{trail}<g transform="rotate({solar.DARK["phi"]})">'
             f'{planet(9.5, lang, th, 90, ring=n == 2, shade=.75)}{mate}</g></g></g>')
    at, T = (.3, .52, .74)[(n - 1) % 3], 70  # further along in every section, so the still page moves too
    css = (f'.go{{transform-origin:{cx:.1f}px {cy:.1f}px;transform:rotate({a * (2 * at - 1):.3f}deg);'
           f'animation:go {T}s linear -{T * at:.1f}s infinite}}@keyframes go{{0%{{transform:rotate({-a:.3f}deg);opacity:0}}'
           f'10%,90%{{opacity:1}}100%{{transform:rotate({a:.3f}deg);opacity:0}}}}')
    return svg(w, h, defs(th, more) + body, text if count is None else f"{text}: {count}", css)


def key(th):
    """the solar system's legend: a slice through it, from the sun outwards.
    Terms alternate above and below the line, so each has two columns to itself."""
    w, h, y0, x0, step = 860, 216, 91, 46, 101.6
    dark, s, ink, mut = th["dark"], sky(th), th["text"], th["muted"]
    tilt = f'rotate({solar.DARK["phi"]})' if dark else ""

    def moons(side):  # half a turn apart, so the second one is behind the planet when the first is in front
        return (solar.orbiting(18, 16, 0, moon(2.4, th), side)
                + f'<g transform="rotate(180)">{solar.orbiting(25, 26, 0, moon(3, th), "bf"[side == "b"])}</g>')

    if dark:
        rnd = random.Random("sun")
        grain = "".join(f'<circle cx="{rnd.uniform(-1, 1):.2f}" cy="{rnd.uniform(-1, 1):.2f}" r="{rnd.uniform(.07, .2):.2f}" '
                        f'fill="{rnd.choice(("#ffca68", "#ffe9b8", "#c44208"))}" opacity=".45"/>' for _ in range(60))
        sun = ('<circle r="28" fill="url(#sunglow)" opacity=".9"/><g transform="scale(16)"><circle r="1" fill="#fa881c"/>'
               f'<g clip-path="url(#unit)">{grain}</g><circle r="1" fill="url(#sunlimb)"/></g>')
    else:
        sun = f'<g transform="scale(.56) translate({-solar.CX},{-solar.CY})">{solar.sun(s)}</g>'
    orbits = "".join(f'<ellipse rx="{r}" ry="{r * solar.TILT:.1f}" fill="none" stroke="{s["orbit"]}" stroke-width=".9" '
                     f'opacity="{.55 if dark else .6}"/>' for r in (14, 24, 34))
    # term, meaning, glyph, and its orbit: a language leaves that planet's trail on it, None has none of its own
    cells = [
        ("the sun", "me", sun, None),
        ("the probe", "the bot that commits daily", f'<g transform="scale(1.45)"><rect x="-13" y="-1.6" width="26" height="3.2" '
         f'fill="{th["bg1"]}"/>{solar.probe_body("", s)}</g>', 0),
        ("a planet", "a public repo, sized by code", planet(13, "TypeScript", th), "TypeScript"),
        ("colour", "its main language", "".join(
            f'<g transform="translate({20 * i - 20},0)">{planet(7, lang, th, glow=1.5)}</g>'
            for i, lang in enumerate(("TypeScript", "JavaScript", "Python"))), 0),
        ("distance", "newer repos orbit closer", f'{orbits}<circle r="4" fill="{"#ffb347" if dark else "url(#brass)"}" '
         f'stroke="{"none" if dark else ink}" stroke-width=".7"/>' + "".join(
             f'<circle cx="{r * math.cos(t):.1f}" cy="{r * solar.TILT * math.sin(t):.1f}" r="2.6" fill="{ink}" opacity="{op}"/>'
             for r, t, op in ((14, .9, 1), (24, 2.6, .7), (34, 5.6, .45))), None),
        ("a ring", "published to a registry", planet(11, "JavaScript", th, ring=True), "JavaScript"),
        ("moons", "sub-projects and merged PRs", moons("b") + planet(11, "Python", th) + moons("f"), "Python"),
        ("a comet", "pushed in the last day", '<g transform="translate(-24,0)"><g transform="scale(.75)">'
         + ('<path d="M0,-1.1L120,0L0,1.1Z" fill="url(#ion)"/>' if dark else "")
         + '<path d="M0,-3C30,-3.4 56,-1 82,6L80,9C54,4 28,3.4 0,3Z" fill="url(#tail)"/></g>'
         + ('<circle r="8" fill="url(#chalo)"/>' if dark else "") + f'<circle r="3" fill="{s["comet"]}"/></g>', None),
    ]
    lines, glyphs, words = [], [], []
    for i, (term, meaning, glyph, trail) in enumerate(cells):
        x, r = x0 + i * step, i * step
        ry = r * solar.TILT
        if trail is not None:
            lines.append(f'<path d="M{x0},{y0 - ry:.1f}A{r:.1f},{ry:.1f} 0 0 1 {x0},{y0 + ry:.1f}" stroke="{s["orbit"]}" '
                         f'opacity="{.4 if dark else .5}"/>')
        if trail and dark:
            t = math.asin(min(1, 36 / ry))
            lines.append(f'<path d="M{x0 + r * math.cos(t):.1f},{y0 - 36}A{r:.1f},{ry:.1f} 0 0 1 {x:.1f},{y0}" '
                         f'stroke="{solar.RAMP[trail][2]}" stroke-width="2" opacity=".8"/>')
        glyphs.append(f'<g transform="translate({x:.1f},{y0}){tilt}">{glyph}</g>')
        up = i % 2 == 0
        ty = 27 if up else 150
        tick = (50, 56) if up else (126, 132)
        words.append(f'<path d="M{x:.1f},{tick[0]}V{tick[1]}" stroke="{mut}" stroke-width=".8"/>'
                     + title_txt(x, ty, term, 14 if dark else 15, s["label"], th, anchor="middle")
                     + (fit(meaning, x, ty + 16.5, 12, mut, th, anchor="middle") if dark else
                        txt(x, ty + 16.5, meaning, 13, mut, th, font=th["title"], anchor="middle")))
    more = ('<linearGradient id="fd" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000"/><stop offset=".5" '
            'stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
            f'<mask id="near" maskUnits="userSpaceOnUse" x="0" y="{y0 - 36}" width="{w}" height="72">'
            f'<rect y="{y0 - 36}" width="{w}" height="72" fill="url(#fd)"/></mask>')
    if dark:
        ground = frame(w, h, th) + stars(w, h, "key", 260, th, lambda x, y: (
            abs(y - y0) < 30 and abs((x - x0 + step / 2) % step - step / 2) > 34))  # only in the gaps between glyphs
        arm = ""
    else:
        ground = (frame(w, h, th) + f'<rect x="6.5" y="6.5" width="{w - 13}" height="{h - 13}" fill="none" stroke="{ink}" '
                  f'stroke-width=".6" opacity=".7"/>')
        arm = f'<path d="M{x0},{y0}H{x0 + 6 * step:.1f}" stroke="{s["brass"]}" stroke-width="1.1" opacity=".85"/>'
    do, rest = "click the system to open it, then any planet", " · orbits follow kepler · glow is stars · redrawn every 6h"
    hint = txt(w / 2, 199, do + rest, 12 if dark else 13, mut, th, font=None if dark else th["title"], anchor="middle",
               extra=f' font-style="{th["italic"]}"').replace(do, f'<tspan fill="{ink}">{do}</tspan>')
    return svg(w, h, defs(th, more) + ground + f'<g fill="none" mask="url(#near)">{"".join(lines)}</g>{arm}'
               + "".join(glyphs + words) + f'<path d="M24,181H{w - 24}" stroke="{th["faint"]}"/>' + hint,
               "key: sun is me, planets are repos sized by code and coloured by language, "
               "newer repos orbit closer, rings mean published, moons are sub-projects and merged PRs, "
               "comets were pushed today, the probe is a daily bot", SPIN)


def pill(label, glyph, th):
    """a link whose outline is an orbit, with one small body going round it"""
    dark, n = th["dark"], len(label)
    w, h = round(62 + n * 7.8), 40
    if glyph == "✉":
        icon = '<rect x="-8" y="-6" width="16" height="12" rx="1.5"/><path d="M-7.5,-5L0,1.5L7.5,-5"/>'
    elif label == "linkedin":
        icon = '<path d="M-6,-1.5V6M-1.5,-1.5V6M-1.5,2C-1.5,-2.5 5.5,-2.5 5.5,2V6"/><path d="M-6,-5.5h.01" stroke-width="2.4"/>'
    else:
        icon = '<circle r="7.5"/><ellipse rx="3.2" ry="7.5"/><path d="M-7.5,0H7.5"/>'
    edge = f'<rect x="4" y="4" width="{w - 8}" height="{h - 8}" rx="16"'
    ring = f'{edge} fill="none" pathLength="100" stroke-linecap="round" class="go"'
    if dark:
        body = (f'{edge} fill="#151b23" stroke="#3d444d"/>'
                + "".join(f'{ring} stroke="#d6e6ff" stroke-width="{sw}" stroke-dasharray="0 {100 - d} {d} 0" opacity="{op}"/>'
                          for sw, d, op in ((1, 9, .3), (1.2, 5, .4)))
                + f'{ring} stroke="#f0f6fc" stroke-width="4" stroke-dasharray=".01 99.99"/>')
    else:
        body = (f'{edge} fill="{th["bg1"]}" stroke="{th["text"]}" stroke-width=".9"/>'
                + "".join(f'{ring} stroke="{c}" stroke-width="{sw}" stroke-dasharray=".01 99.99"/>'
                          for c, sw in ((th["text"], 7), ("#e3c88f", 5.2))))
    body += (f'<g transform="translate(26,20)" fill="none" stroke="{th["muted"] if dark else th["key"]}" stroke-width="1.4" '
             f'stroke-linecap="round" stroke-linejoin="round">{icon}</g>' + fit(label, 43, 24.5, 13, th["text"], th))
    at = n * 37 % 100  # each pill starts somewhere else on its orbit
    css = (f'.go{{stroke-dashoffset:-{at};animation:go 40s linear infinite}}@keyframes go{{to{{stroke-dashoffset:-{at + 100}}}}}')
    return svg(w, h, body, label, css)

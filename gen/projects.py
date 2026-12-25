"""The projects, each with its planet from the solar system seen up close.

Dark planets are the solar system's own texture under a fixed sun. Light ones are engraved: lines run along the
planet's parallels and swell where it is dark, sampled from that same texture, so both plates show one surface.
"""
import base64
import math
import random
import struct
import zlib
from bisect import bisect
from datetime import datetime, timezone

import solar
from ui import CARD, accent, frame, half, hexmix, stars, svg, title_txt, txt, wrap

PROBE, MOON = "great-consolidation", "railpull"  # the two that are not planets
PARENT = {"name": "RailRaag", "lang": "TypeScript", "pr": 19}  # what the moon goes round
ROLL, NOD = -18, math.radians(20)  # every planet leans left and shows a little of its north pole
CX, CY = 362, 66                   # where a half card's planet sits
SUN = (-.62, -.5, .6)              # to the light, up and to the left. y points down, z at the reader
DUSK = (-.8, -.58, -.12)           # behind, for the flyby: most of that planet is in the night


def ramp(lang):
    return solar.RAMP.get(lang, solar.RAMP_OTHER)


def ramp_rgb(lang):
    return [solar.rgb(c) for c in ramp(lang)]


# --- the sphere ------------------------------------------------------------

def spin(x, y, deg):
    a = math.radians(deg)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def project_point(lat, lon):
    """a place on the unit sphere as the reader sees it, before ROLL. z < 0 is the far side"""
    x, y, z = math.cos(lat) * math.sin(lon), -math.sin(lat), math.cos(lat) * math.cos(lon)
    return x, y * math.cos(NOD) + z * math.sin(NOD), z * math.cos(NOD) - y * math.sin(NOD)


def sunlight(sun, x, y, z):
    """-1 at midnight to 1 at noon, for a point before ROLL"""
    lx, ly = spin(sun[0], sun[1], -ROLL)
    return x * lx + y * ly + z * sun[2]


def surface(p):
    """solar.planet_texture unpacked again: how bright the ground is at (lat, lon), 0 to 1 along the language's ramp"""
    raw = zlib.decompress(base64.b64decode(solar.planet_texture(p).split(",")[1])[41:-16])
    stops = ramp_rgb(p["lang"])
    light = [sum(solar.ramp_at(stops, k / 99)) for k in range(100)]
    w, h, rows = 128, 64, []
    for y in range(h):
        row = list(raw[y * (w * 3 + 1) + 1:(y + 1) * (w * 3 + 1)])
        for i in range(3, len(row)):  # undo the Sub filter
            row[i] = (row[i] + row[i - 3]) & 255
        rows.append([bisect(light, sum(row[i:i + 3])) / 100 for i in range(0, len(row), 3)])
    mean = [sum(row) / w for row in rows]

    def at(lat, lon):
        x, y = (.25 + lon / math.tau) % 1 * w - .5, min(max((.5 - lat / math.pi) * h - .5, 0), h - 1.001)
        xi, yi = math.floor(x), int(y)
        a, b = (rows[j][xi % w] + (rows[j][(xi + 1) % w] - rows[j][xi % w]) * (x - xi) for j in (yi, yi + 1))
        pole = solar.clamp((abs(lat) - .95) / .4)  # a flat map pinches there, so fade to one tone
        return (a + (b - a) * (y - yi)) * (1 - pole) + mean[yi] * pole
    return at


def tinted(w, h, tone, stops):
    """a PNG of tone(column, row), each 0 to 1 along the colours in stops. One byte a pixel where solar.png needs
    three, which is what pays for twice the resolution"""
    raw = bytearray()
    for y in range(h):
        row = [int(solar.clamp(tone(x, y)) * 63) for x in range(w)]
        raw += bytes([1, row[0]]) + bytes((b - a) & 255 for a, b in zip(row, row[1:]))
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    colours = bytes(int(v) for k in range(64) for v in solar.ramp_at(stops, k / 63))
    return "data:image/png;base64," + base64.b64encode(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0)) + chunk(b"PLTE", colours)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")).decode()


def texture(p):
    """solar.planet_texture with finer ground on the rocky planets, whose soft clouds look out of focus this big.
    The gas giants have fine streaks already"""
    if p["pr"] >= 15:
        return solar.planet_texture(p)
    at, grain = surface(p), solar.Noise(p["name"] + "grain", 32)
    ground = lambda x, y: at((.5 - (y + .5) / 128) * math.pi, ((x + .5) / 256 - .25) * math.tau)
    rough = lambda x, y: .7 * (solar.fbm(grain, x / 8, y / 8, 3) - .5)
    return tinted(256, 128, lambda x, y: ground(x, y) + rough(x, y), ramp_rgb(p["lang"]))


def engrave(p, r, gap=2.5, on_card=lambda x, y: True):
    """the planet in ink: one line per parallel, cut deeper where the surface or the shadow is dark"""
    at = surface(p)
    tones = sorted(at(a / 10, b / 5) for a in range(-12, 13) for b in range(-7, 8))
    lo, hi = tones[len(tones) // 10], tones[-len(tones) // 10]
    cuts = [[], [], [], []]
    n = round(2 * r / gap)
    for k in range(1, n):
        lat = NOD + math.asin(2 * k / n - 1)  # evenly spaced on the page, not on the sphere
        if lat > 1.5:
            break
        rx, ry = r * math.cos(lat), r * math.cos(lat) * math.sin(NOD)
        run = None
        for d in range(-184, 185, 4):
            x, y, z = project_point(lat, math.radians(d))
            level = 0
            if z > 0:
                land = solar.clamp((hi - at(lat, math.radians(d))) / (hi - lo))
                shade = solar.clamp(.62 - sunlight(SUN, x, y, z)) * 1.15
                level = min(4, int((.34 * land + shade) * 4.6))
            if run and run[0] != level:
                was, since, x0, y0 = run
                if was and (on_card(*spin(x0, y0, ROLL)) or on_card(*spin(x * r, y * r, ROLL))):
                    cuts[was - 1].append(f"M{x0:.1f},{y0:.1f}A{rx:.1f},{ry:.1f} 0 {int(d - since > 180)} 0 "
                                         f"{x * r:.1f},{y * r:.1f}")
                run = None
            run = run or (level, d, x * r, y * r)
    return "".join(f'<path d="{"".join(c)}" stroke-width="{w}"/>' for c, w in zip(cuts, (.4, .7, 1.05, 1.45)) if c)


def flyby(p, r, w, h, step=1.6):
    """the top left w by h of the planet as a photograph: a true sphere under a low sun, where a flat texture
    rolling by would look like a disc this big"""
    at, grain = surface(p), solar.Noise(p["name"] + "grain", 64)
    stops = [(1, 3, 8)] + ramp_rgb(p["lang"])

    def tone(i, j):
        x, y = (i + .5) * step / r - 1, (j + .5) * step / r - 1
        d = math.hypot(x, y)
        if d > 1.03:
            return 0
        x, y = spin(x / max(d, 1) * .999, y / max(d, 1) * .999, -ROLL)
        z = math.sqrt(1 - x * x - y * y)
        sun = sunlight(DUSK, x, y, z)
        lat = math.asin(solar.clamp(.5 - (y * math.cos(NOD) - z * math.sin(NOD)) / 2) * 2 - 1)
        lon = math.atan2(x, z * math.cos(NOD) + y * math.sin(NOD))
        fine = solar.fbm(grain, lon * 9 + 20, lat * 34 + 60, 4) - .5  # streaks the small texture has no room for
        day = solar.clamp((sun + .1) / .8) ** .8
        air = (1 - z) ** 3 * solar.clamp((sun + .3) / .8)
        return .02 + day * (.04 + .95 * at(lat, lon) + .55 * fine * math.cos(lat)) + .3 * air
    return (f'<image x="{-r}" y="{-r}" width="{w}" height="{h}" preserveAspectRatio="none" '
            f'href="{tinted(round(w / step), round(h / step), tone, stops)}"/>')


def rails(r, th, seed, inside):
    """a made-up railway over the night side (the day side in ink), with lamps going up and down its lines.
    decoration, not a map: stations are scattered at random, each joined to its neighbours"""
    rnd, stops = random.Random(seed), []
    for _ in range(4000):
        q = project_point(math.asin(rnd.uniform(-1, 1)), rnd.uniform(-math.pi, math.pi))
        x, y = spin(q[0] * r, q[1] * r, ROLL)
        sun = sunlight(DUSK if th["dark"] else SUN, *q)
        if (q[2] > .3 and (sun < -.03 if th["dark"] else sun > .5) and inside(x, y)
                and all(math.dist(q, s) > .12 for s in stops)):
            stops.append(q)
    near = {}
    for a in stops:  # two stations are joined unless a third one is closer to both
        near[a] = [b for b in stops if a != b and not any(
            max(math.dist(a, c), math.dist(b, c)) < math.dist(a, b) for c in stops if c not in (a, b))]

    def curve(a, b):  # the great circle between two stations, near enough
        mid = [(p + q) / 2 for p, q in zip(a, b)]
        k = 2 / math.hypot(*mid) - 1
        return f"Q{mid[0] * k * r:.1f},{mid[1] * k * r:.1f} {b[0] * r:.1f},{b[1] * r:.1f}"

    start = lambda a: f"M{a[0] * r:.1f},{a[1] * r:.1f}"
    lines = "".join(start(a) + curve(a, b) for a in stops for b in near[a] if a < b)
    dots = "".join(f'<circle cx="{a[0] * r:.1f}" cy="{a[1] * r:.1f}" r="{1.6 if len(near[a]) > 2 else 1.1}"/>'
                   for a in stops)
    if th["dark"]:
        net = (f'<path d="{lines}" stroke="#ffb454" stroke-width="3.5" opacity=".1"/>'
               f'<path d="{lines}" stroke="#ffcf8f" stroke-width=".8" opacity=".5"/>'
               f'<g fill="#ffd9a0" opacity=".8">{dots}</g>')
        lamp = (("#ffb454", 11, .13), ("#ffb454", 6, .3), ("#fff8e8", 2.6, 1))
    else:  # the map-maker's railway: a line with sleepers across it
        net = (f'<g stroke="{th["text"]}"><path d="{lines}" stroke-width=".8"/><path d="{lines}" stroke-width="3" '
               f'stroke-dasharray=".6 3" stroke-linecap="butt"/><g fill="{th["bg1"]}" stroke-width=".9">{dots}</g></g>')
        lamp = ((th["text"], 6.4, 1), ("#f1c667", 4.2, 1))  # round, so nothing kinks at a corner
    trains = []
    for k in range(12):
        a, seen, d = stops[k * len(stops) // 12], [], ""
        for _ in range(6):
            seen.append(a)
            onward = [b for b in near[a] if b not in seen]
            if not onward:
                break
            b = rnd.choice(onward)
            d, a = d + curve(a, b), b
        if d:
            T, d = rnd.uniform(16, 34), start(seen[0]) + d
            trains.append(f'<g class="t" style="stroke-dashoffset:-{rnd.uniform(10, 90):.0f};'
                          f'animation-duration:{T:.0f}s;animation-delay:-{rnd.uniform(0, 2 * T):.0f}s">'
                          + "".join(f'<path d="{d}" pathLength="100" stroke="{c}" stroke-width="{w}" opacity="{o}"/>'
                                    for c, w, o in lamp) + "</g>")
    return (f'<g transform="rotate({ROLL})" fill="none" stroke-linecap="round">{net}'
            f'<g stroke-dasharray="{2 if th["dark"] else .1} 200">{"".join(trains)}</g></g>')


# --- what a card shows -----------------------------------------------------

MOONLIGHT = ('<radialGradient id="moon" cx=".32" cy=".3" r=".75"><stop offset="0" stop-color="#e6ebf1"/>'
             '<stop offset=".5" stop-color="#8b939d"/><stop offset="1" stop-color="#12161c"/></radialGradient>')


def moon(x, y, r, th):
    if th["dark"]:
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="url(#moon)"/>'
    k, q = r * .7, r * 1.25
    return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{th["bg1"]}" stroke="{th["text"]}" stroke-width=".8"/>'
            f'<path d="M{x + k:.1f},{y - k:.1f}A{r},{r} 0 0 1 {x - k:.1f},{y + k:.1f}A{q:.1f},{q:.1f} 0 0 0 '
            f'{x + k:.1f},{y - k:.1f}Z" fill="{th["text"]}" opacity=".75"/>')


def ring(r, th, lang):
    """solar.py's banded ring, tighter so it stays on the card. A band is the gap between two ellipses"""
    def oval(rx):
        return f"M{-rx:.1f},0A{rx:.1f},{rx * .3:.1f} 0 0 1 {rx:.1f},0A{rx:.1f},{rx * .3:.1f} 0 0 1 {-rx:.1f},0"

    def band(k0, k1, fill, o=1):
        return f'<path d="{oval(r * k1)}{oval(r * k0)}" fill-rule="evenodd" fill="{fill}" opacity="{o}"/>'

    if th["dark"]:
        c = hexmix(ramp(lang)[3], "#e8dcc0", .6)
        return "".join(band(a, b, c, o) for a, b, o in (
            (1.3, 1.36, .3), (1.4, 1.55, .5), (1.58, 1.64, .35), (1.67, 1.85, .65), (1.89, 1.93, .3)))
    return band(1.4, 1.84, hexmix(solar.WASH.get(lang, "#99938a"), th["bg1"], .7)) + "".join(
        band(k - w / r, k, th["text"]) for k, w in ((1.42, 1.1), (1.53, .7), (1.6, .7), (1.67, .7), (1.84, 1.3)))


def rim(glow):
    """the sunlit edge of the air"""
    return (f'<linearGradient id="rim" x1=".85" y1=".85" x2=".1" y2=".1"><stop offset=".5" stop-color="{glow}" '
            f'stop-opacity="0"/><stop offset="1" stop-color="#e8f4ff" stop-opacity=".9"/></linearGradient>')


def planet(p, r, th):
    """one planet around 0,0, still turning on dark"""
    lang, out = p["lang"], []
    if th["dark"]:
        glow = ramp(lang)[2]
        out.append(f'<defs><radialGradient id="gl"><stop offset=".55" stop-color="{glow}" stop-opacity=".3"/>'
                   f'<stop offset="1" stop-color="{glow}" stop-opacity="0"/></radialGradient>'
                   '<radialGradient id="sh" cx=".26" cy=".28" r=".86"><stop offset=".25" stop-color="#01030a" '
                   'stop-opacity="0"/><stop offset=".6" stop-color="#01030a" stop-opacity=".55"/>'
                   '<stop offset=".85" stop-color="#01030a" stop-opacity=".95"/></radialGradient>'
                   f'{rim(glow)}<clipPath id="unit"><circle r="1"/></clipPath>'
                   f'<image id="tx" width="4" height="2" preserveAspectRatio="none" href="{texture(p)}"/></defs>'
                   f'<circle cx="{-r * .06:.1f}" cy="{-r * .06:.1f}" r="{r * 1.6:.1f}" fill="url(#gl)"/>')
        ball = (f'<g transform="rotate({ROLL}) scale({r:.1f})" clip-path="url(#unit)"><g class="roll">'
                f'<use href="#tx" x="-1" y="-1"/><use href="#tx" x="3" y="-1"/></g></g>'
                f'<circle r="{r + .3:.1f}" fill="url(#sh)"/>'
                f'<circle r="{r - .5:.1f}" fill="none" stroke="url(#rim)" stroke-width="1.2"/>')
    else:
        out.append(wash(lang))
        ball = (f'<circle r="{r:.1f}" fill="url(#w)"/><g transform="rotate({ROLL})" fill="none" stroke="{th["text"]}">'
                f'{engrave(p, r)}<circle r="{r:.1f}" stroke-width="1.1"/></g>')
    if p["ring"]:
        k = r + .7  # the whole ring, the planet, then the near side of the ring again where it crosses in front
        out.append(f'<defs><clipPath id="near"><path d="M{-k:.1f},0A{k:.1f},{k:.1f} 0 0 0 {k:.1f},0Z"/>'
                   '</clipPath></defs>'
                   f'<g transform="rotate({ROLL})"><g id="rg">{ring(r, th, lang)}</g></g>{ball}'
                   f'<g transform="rotate({ROLL})"><g clip-path="url(#near)"><use href="#rg"/></g></g>')
    else:
        out.append(ball)
    for (x, y, size) in ((-1.12, -.98, 4), (.92, 1.02, 3), (.72, -1.34, 2.4), (-1.5, -.42, 2.4))[:p["moons"]]:
        out.append(moon(x * r, y * r, size, th))  # clear of the ring, which leans the other way
    return "".join(out)


def parent(th):
    """the limb of the planet our moon goes round, behind it"""
    r, lang = 118, PARENT["lang"]
    if th["dark"]:
        deep, mid, bright = solar.RAMP[lang][:3]
        ball = (f'<defs><radialGradient id="pa"><stop offset=".8" stop-color="#050912"/>'
                f'<stop offset=".97" stop-color="{deep}"/><stop offset="1" stop-color="{mid}"/></radialGradient></defs>'
                f'<circle r="{r}" fill="url(#pa)" stroke="{bright}" stroke-width="1.2"/>')
    else:
        lines = engrave(PARENT, r, 3.4, lambda x, y: x < -10 and y < -40)
        ball = (f'{wash(lang, "pa")}<circle r="{r}" fill="url(#pa)"/><g transform="rotate({ROLL})" fill="none" '
                f'stroke="{th["text"]}" opacity=".7">{lines}<circle r="{r}"/></g>')
    return f'<g transform="translate(96,100)">{ball}</g>'


def wash(lang, uid="w"):
    return (f'<defs><radialGradient id="{uid}" cx=".36" cy=".34" r=".75"><stop offset=".1" stop-color="#fbf6ea"/>'
            f'<stop offset="1" stop-color="{solar.WASH.get(lang, "#99938a")}"/></radialGradient></defs>')


def probe(th):
    """the daily bot is a probe, not a planet: solar.py's little satellite with its panels in focus"""
    ink, dark = "#c9d1d9" if th["dark"] else th["text"], th["dark"]
    cells = "#1f4fa8" if dark else "#fbf6ea"
    panel = lambda x: (f'<rect x="{x}" y="-9" width="38" height="18" fill="{cells}" stroke="{ink}"/>'
                       f'<path stroke="{ink}" d="M{x + 9.5},-9v18M{x + 19},-9v18M{x + 28.5},-9v18M{x},0h38" '
                       'stroke-width=".6" opacity=".7"/>')
    return (f'<g class="drift"><g transform="rotate({ROLL})" stroke-width="1" fill="none">{panel(-54)}{panel(16)}'
            f'<path d="M-16,0H16M0,-11V-31" stroke="{ink}" stroke-width="1.6"/>'
            f'<rect x="-11" y="-11" width="22" height="22" rx="2" fill="{ink if dark else th["bg2"]}" stroke="{ink}"/>'
            f'<path d="M-11,-3.5H11M-11,4H11" stroke="{"#0d1117" if dark else ink}" stroke-width=".8" opacity=".6"/>'
            f'<path d="M0,11V28" stroke="{ink}"/>'
            f'<path d="M-10,23A11,9 0 0 1 10,23Z" fill="{ink if dark else th["bg1"]}" stroke="{ink}"/>'
            f'<circle cy="-33" r="3" fill="#ff7b72" stroke="{"none" if dark else ink}"/></g></g>')


def clip(s, n):
    """at most n characters, cut between words where there are any"""
    if len(s) <= n:
        return s
    s = s[:n]
    return (s.rsplit(" ", 1)[0] if " " in s else s[:-1]).rstrip(" .,") + "…"


def note_lines(s, width):
    """two lines at most: a sentence each if they fit, or else about as long as each other"""
    first, _, then = s.partition(". ")
    if then and max(len(first) + 1, len(then)) <= width:
        return [first + ".", then]
    lines = wrap(s, width)
    if len(lines) > 2:
        return [clip(lines[0], width), clip(" ".join(lines[1:]), width)]
    even = next((n for n in range(1, width) if len(wrap(s, n)) <= len(lines)), width)
    return [clip(k, width) for k in wrap(s, even)]


def recent(iso):
    """when the last push was, if that is still news"""
    days = (datetime.now(timezone.utc) - datetime.fromisoformat(iso.replace("Z", "+00:00"))).days if iso else 60
    if days >= 60:
        return None
    return ("pushed today" if days < 1 else "pushed yesterday" if days < 2 else
            f"pushed {days}d ago" if days < 14 else f"pushed {days // 7}w ago")


def foot(x, y, end, pr, meta, th, size, more=()):
    """language, stars, and then whatever else is worth saying and fits before end"""
    out, step = [], size * .63
    lang = meta.get("language")
    if lang:
        dot = ramp(lang)[2] if th["dark"] else accent(lang, th)
        out.append(f'<circle cx="{x + 4.5}" cy="{y - 4}" r="4.5" fill="{dot}"/>'
                   + txt(x + 15, y, lang, size, th["muted"], th))
        x += 15 + len(lang) * step + 18
    if meta.get("stargazers_count"):  # drawn, some mono fonts lack the glyph
        n = meta["stargazers_count"]
        n = str(n) if n < 1000 else f"{n / 1000:.1f}k"
        pts = " ".join(f"{x + 6 + k * math.sin(a):.1f},{y - 4 - k * math.cos(a):.1f}"
                       for a, k in ((math.pi * i / 5, 2.5 if i % 2 else 6) for i in range(10)))
        out.append(f'<polygon points="{pts}" fill="{th["muted"] if th["dark"] else th["key"]}"/>'
                   + txt(x + 16, y, n, size, th["text"], th))
        x += 16 + len(n) * step + 18
    for s in ("private" if pr.get("private") else None, *more, recent(meta.get("pushed_at"))):
        if s and x + len(s) * step < end:
            out.append(txt(x, y, s, size, th["muted"], th))
            x += len(s) * step + 18
    return "".join(out)


def window(w, h, th, body):
    """the sky inside a card's edge"""
    return (f'<defs>{MOONLIGHT}<clipPath id="card"><rect x="1" y="1" width="{w - 2}" height="{h - 2}" '
            f'rx="{11 if th["dark"] else 0}"/></clipPath></defs><g clip-path="url(#card)">{body}</g>')


def body_of(pr, meta):
    """what solar.py needs to draw this repo's planet"""
    return {"name": pr["repo"], "lang": None if pr["repo"] == MOON else meta.get("language"),
            "pr": 6 + 3.6 * math.log10((meta.get("size") or 0) + 10),
            "ring": meta.get("ring"), "moons": meta.get("moons") or 0}


def featured(pr, meta, th):
    """the first project, on a full-width card: a flyby of its planet, night side towards us"""
    w, h, cx, cy, r = 860, 232, 716, 200, 178
    p, ink = body_of(pr, meta), th["text"]
    glow = ramp(p["lang"])[2]
    if th["dark"]:
        globe = (f'<defs><radialGradient id="gl"><stop offset=".74" stop-color="{glow}" stop-opacity=".34"/>'
                 f'<stop offset=".86" stop-color="{glow}" stop-opacity=".1"/><stop offset="1" stop-color="{glow}" '
                 f'stop-opacity="0"/></radialGradient>{rim(glow)}<clipPath id="disc"><circle r="{r}"/></clipPath></defs>'
                 f'<circle cx="-14" cy="-10" r="{r * 1.3:.0f}" fill="url(#gl)"/>'
                 f'<g clip-path="url(#disc)">{flyby(p, r, w - cx + r, h - cy + r)}</g>'
                 f'<circle r="{r - .6}" fill="none" stroke="url(#rim)" stroke-width="1.4"/>')
    else:
        lines = engrave(p, r, 3.7, lambda x, y: x + cx < w + 20 and y + cy < h + 20)
        globe = (f'{wash(p["lang"])}<circle r="{r}" fill="url(#w)"/><g transform="rotate({ROLL})" fill="none" '
                 f'stroke="{ink}">{lines}<circle r="{r}" stroke-width="1.4"/></g>')
    globe += rails(r, th, pr["repo"], lambda x, y: x + cx < w - 8 and 8 < y + cy < h - 6)
    if pr["repo"] == PARENT["name"] and p["moons"]:  # its moon, on an orbit that goes behind and comes back in front
        far, near = (f'<path d="M-255,0A255,70 0 0 {k} 255,0" transform="rotate(20)" fill="none" stroke="{ink}" '
                     f'stroke-opacity="{.2 if th["dark"] else .4}"/>' for k in (1, 0))
        name = txt(-217, -127, MOON, 12, th["muted"], th, 400, th["title"], "middle", f' font-style="{th["italic"]}"')
        globe = far + globe + near + moon(-217, -104.4, 13, th) + name
    sky = stars(w, h, pr["repo"], 90, th, lambda x, y: x > 400 and math.hypot(x - cx, y - cy) > r + 8
                and math.hypot(x - cx + 217, y - cy + 114) > 34)
    out = [frame(w, h, th, glow=glow), window(w, h, th, f'{sky}<g transform="translate({cx},{cy})">{globe}</g>'),
           title_txt(22, 62, clip(pr["repo"], 17), 34, ink, th)]
    out += [txt(22, 96 + 22 * k, s, 15, th["muted"], th) for k, s in enumerate(note_lines(pr["note"], 38))]
    site = (meta.get("homepage") or "").split("://")[-1].rstrip("/")
    out.append(foot(22, h - 26, 480, pr, meta, th, 13, [clip(site, 32)]))
    css = (".t{animation:t 20s ease-in-out infinite alternate}"
           "@keyframes t{from{stroke-dashoffset:0}to{stroke-dashoffset:-100}}")
    return svg(w, h, "".join(out), f"{pr['repo']}: {pr['note']}", css)


def project(pr, meta, th, side):
    h, p = 132, body_of(pr, meta)
    r = min(2.9 * p["pr"], 42 if p["ring"] else 52)  # to the solar system's scale
    glow = ramp(meta.get("language"))[2]
    sky = stars(CARD, h, pr["repo"], 60, th, lambda x, y: x > 300 and math.hypot(x - CX, y - CY) > r + 8)
    body = (parent(th) if pr["repo"] == MOON else "") + (probe(th) if pr["repo"] == PROBE else planet(p, r, th))
    out = [frame(CARD, h, th, glow=glow), window(CARD, h, th, f'{sky}<g transform="translate({CX},{CY})">{body}</g>'),
           title_txt(22, 40, clip(pr["repo"], 22), 18, th["text"], th)]
    out += [txt(22, 65 + 18 * k, s, 13, th["muted"], th) for k, s in enumerate(note_lines(pr["note"], 32))]
    out.append(foot(22, h - 18, 288, pr, meta, th, 12))
    css = (".roll{animation:roll 40s linear infinite}@keyframes roll{to{transform:translateX(-4px)}}"
           ".drift{animation:drift 9s ease-in-out infinite alternate}"
           "@keyframes drift{from{transform:translateY(-3px)}to{transform:translateY(3px)}}")
    return half(h, "".join(out), side, f"{pr['repo']}: {pr['note']}", css)

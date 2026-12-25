#!/usr/bin/env python3
"""Draw the solar system at the bottom of the profile README.

Which repos are planets lives in solar.json. Size, language, age, stars and
last push come from the GitHub API (one call, works without a token).
Writes dist/solar-dark.svg and dist/solar-light.svg. Stdlib only: planet,
sun, corona and sky textures are procedural noise written out as tiny PNGs
and embedded, because an SVG inside an <img> can't load anything.

All motion is CSS (plus SMIL for the belt), because GitHub serves the SVG as
an image. Each body sits on a circle that one animation spins and
scale(1, TILT) squashes into an ellipse. A counter-spin with the same
duration and delay undoes the rotation and the squash for the body itself,
so planets stay round while their path is tilted. Everything that has to stay
in step with the orbit (which half it is on, how big it looks, which side the
sun lights) runs on that same clock.
"""
import base64
import json
import math
import os
import random
import struct
import sys
import urllib.request
import zlib
from xml.sax.saxutils import escape
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "dist")

W, H = 1200, 660
CX, CY = 600, 330
TILT = 0.45             # ry / rx of every orbit: how steeply we look down
R_IN, R_OUT = 125, 470  # innermost and outermost planet orbits
PROBE_R = 84
BELT = (498, 548)
T_IN = 18.0             # seconds per orbit at R_IN, the rest follow Kepler
DEPTH = 0.2             # how much bigger a planet looks on the near side
MILKY = -27             # the slope of the milky way, in degrees
SUN_R = 38

# dark-mode surface colours per language, deep to bright
RAMP = {
    "TypeScript": ("#0a2463", "#1d5bd8", "#62a4ff", "#d8e9ff"),
    "JavaScript": ("#4a2c05", "#b3730f", "#f0bd4f", "#fff1c9"),
    "Python": ("#053833", "#0f7f73", "#58cdbb", "#d6fff6"),
    "HTML": ("#46102c", "#a3336a", "#ec82b4", "#ffdcec"),
    "CSS": ("#211150", "#5a3cc4", "#a68fff", "#e9e0ff"),
    "Java": ("#430c09", "#a33420", "#ea7c5f", "#ffd9cb"),
    "Rust": ("#431c06", "#ad521b", "#ee9b58", "#ffe2c6"),
    "C": ("#1b2029", "#475264", "#97a2b3", "#e6ebf1"),
}
RAMP_OTHER = ("#22262d", "#5b636e", "#a7b0bb", "#eef1f4")
WASH = {  # light-mode watercolour per language
    "TypeScript": "#7d97b8", "JavaScript": "#cfae5c", "Python": "#6fa59c", "HTML": "#bf8aa2",
    "CSS": "#9a8bbd", "Java": "#b36e66", "Rust": "#b98760", "C": "#8f98a3",
}

DARK = {
    "dark": True, "phi": -9,  # the whole system sits at a slight diagonal
    "font": 'ui-monospace,SFMono-Regular,"JetBrains Mono",Menlo,Consolas,monospace',
    "label": "#adbac7", "halo": "#0b1020", "orbit": "#8b949e", "orbit_op": 0.2,
    "belt": "#8b95a3", "moon": "#b9c2cd", "probe": "#c9d1d9", "comet": "#d6e6ff", "shade": "#01030a",
}
LIGHT = {
    "dark": False, "phi": 0,
    "font": 'Georgia,"Times New Roman",serif',
    "label": "#3a2e22", "halo": "#f3ead6", "orbit": "#3a2e22", "orbit_op": 0.32,
    "belt": "#5a4a38", "moon": "#f3ead6", "ring": "#6b5232", "probe": "#3a2e22",
    "comet": "#3a2e22", "shade": "#3a2e22", "brass": "#a8834a",
}


def period(r):
    return T_IN * (r / R_IN) ** 1.5  # Kepler's third law


def clock(T, delay):
    return f'style="animation-duration:{T:.2f}s;animation-delay:{-delay:.2f}s"'


# --- data ------------------------------------------------------------------

def fetch(user):
    req = urllib.request.Request(
        f"https://api.github.com/users/{user}/repos?per_page=100&type=owner",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "solar"},
    )
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    # ponytail: one page of 100 repos, add paging past that
    with urllib.request.urlopen(req, timeout=30) as r:
        return {x["name"]: x for x in json.load(r) if not x["fork"]}


def model(cfg, repos):
    user, probe = cfg["user"], cfg["probe"]
    taken = {user, probe}
    try:  # the one-liners shown on the cards double as hover text here
        notes = {p["repo"]: p["note"] for p in json.load(open(os.path.join(HERE, "cards.json")))["projects"]}
    except (OSError, ValueError, KeyError):
        notes = {}
    planets = []
    for p in cfg["planets"]:
        src = p.get("private") or repos.get(p["repo"])
        if not src:
            print(f"skipping {p['repo']}: not a public repo", file=sys.stderr)
            continue
        moons = p.get("moons", 0)
        if isinstance(moons, list):
            taken.update(moons)
            moons = len(moons)
        taken.add(p["repo"])
        planets.append({
            "name": p["repo"],
            "lang": src.get("language"),
            "kb": src.get("size", 0),
            "stars": src.get("stargazers_count", 0),
            "created": src["created_at"],
            "ring": p.get("ring", False),
            "moons": moons,
            "href": p.get("href") or f"https://github.com/{user}/{p['repo']}",
            "note": notes.get(p["repo"], ""),
        })
    planets.sort(key=lambda p: p["created"], reverse=True)  # newest orbit closest
    n = len(planets)
    for i, p in enumerate(planets):
        p["r"] = R_IN + (R_OUT - R_IN) * i / max(n - 1, 1)
        p["pr"] = 6 + 3.6 * math.log10(p["kb"] + 10)
        # golden-angle start positions: the first frame is always the same, so spread it
        p["phase"] = (i * 137.508 + 25) % 360 / 360

    now = datetime.now(timezone.utc)
    recent = [
        r for name, r in repos.items()
        if name not in taken
        and now - datetime.fromisoformat(r["pushed_at"].replace("Z", "+00:00")) < timedelta(days=1)
    ]
    recent.sort(key=lambda r: r["pushed_at"], reverse=True)
    return {
        "user": user,
        "planets": planets,
        "probe": probe if probe in repos else None,
        "belt": sorted(n for n in repos if n not in taken),
        "comets": [r["name"] for r in recent[:3]],
    }


# --- textures --------------------------------------------------------------

class Noise:
    """value noise that wraps every `period` units in x, so textures tile"""

    def __init__(self, seed, period):
        rnd = random.Random(seed)
        self.p = period
        self.v = [rnd.random() for _ in range(period * 256)]

    def __call__(self, x, y):
        xi, yi = math.floor(x), math.floor(y)
        fx, fy = x - xi, y - yi
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        p, v = self.p, self.v
        x0, x1, y0, y1 = xi % p, (xi + 1) % p, (yi % 256) * p, ((yi + 1) % 256) * p
        a = v[x0 + y0] + (v[x1 + y0] - v[x0 + y0]) * fx
        b = v[x0 + y1] + (v[x1 + y1] - v[x0 + y1]) * fx
        return a + (b - a) * fy


def fbm(n, x, y, octaves):
    total, amp, norm = 0.0, 1.0, 0.0
    for _ in range(octaves):
        total += amp * n(x, y)
        norm += amp
        amp, x, y = amp * 0.5, x * 2, y * 2
    return total / norm


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    return tuple(a[k] + (b[k] - a[k]) * t for k in range(len(a)))


def ramp_at(stops, t):
    t = min(max(t, 0.0), 1.0) * (len(stops) - 1)
    i = min(int(t), len(stops) - 2)
    return mix(stops[i], stops[i + 1], t - i)


def clamp(t):
    return min(max(t, 0.0), 1.0)


def pack(w, h, kind, raw, *extra):
    """a PNG file as a data URI. kind is the colour type, raw the filtered rows, extra any (name, bytes) chunks"""
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, kind, 0, 0, 0))
            + b"".join(chunk(*e) for e in extra) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(data).decode()


def png(w, h, px, channels):
    """px is a flat list of 0-255 values; rows use the Sub filter, which
    smooth noise compresses far better under"""
    stride, raw = w * channels, bytearray()
    for y in range(h):
        row = [min(255, max(0, int(v))) for v in px[y * stride:(y + 1) * stride]]
        raw.append(1)
        raw += bytes(row[:channels])
        raw += bytes((row[i] - row[i - channels]) & 255 for i in range(channels, stride))
    return pack(w, h, 6 if channels == 4 else 2, raw)


def planet_texture(p):
    """one full turn of the surface, 2:1, tiling left to right"""
    w, h = 128, 64
    stops = [rgb(c) for c in RAMP.get(p["lang"], RAMP_OTHER)]
    rnd = random.Random("tex" + p["name"])
    n = Noise(p["name"], 8)
    gas = p["pr"] >= 15
    bands = rnd.uniform(5, 9)
    su, sv = rnd.random(), rnd.uniform(0.3, 0.7)
    storm = mix(stops[3], (235, 110, 80), 0.55)
    px = []
    for y in range(h):
        v = (y + 0.5) / h
        for x in range(w):
            u = (x + 0.5) / w
            if gas:
                t = fbm(n, u * 8, v * 6, 4)
                band = math.sin((v * bands + (t - 0.5) * 2.2) * math.pi * 2)
                fine = fbm(n, u * 32, v * 40 + 50, 3)
                c = ramp_at(stops, 0.5 + 0.17 * band + 0.3 * (t - 0.5) + 0.3 * (fine - 0.5))
                du = min(abs(u - su), 1 - abs(u - su)) * 2
                d = (du / 0.1) ** 2 + ((v - sv) / 0.055) ** 2
                if d < 1:
                    c = mix(c, storm, (1 - d) ** 0.6 * 0.85)
            else:
                e = fbm(n, u * 8, v * 4 + 20, 5)
                if e < 0.5:
                    c = ramp_at(stops[:3], e / 0.5 * 0.75)  # sea
                else:
                    c = ramp_at(stops[1:], 0.3 + (e - 0.5) * 2.4)  # land
                c = mix(c, (236, 243, 250), clamp((abs(v - 0.5) - 0.36) / 0.1) * 0.9)  # ice caps
            px += c
    return png(w, h, px, 3)


def tinted(w, h, tone, stops):
    """a PNG of tone(column, row), each 0 to 1 along the colours in stops. One byte a pixel where png() needs
    three, which is what pays for the finer textures"""
    raw = bytearray()
    for y in range(h):
        row = [int(clamp(tone(x, y)) * 63) for x in range(w)]
        raw += bytes([1, row[0]]) + bytes((b - a) & 255 for a, b in zip(row, row[1:]))
    return pack(w, h, 3, raw, (b"PLTE", bytes(int(v) for k in range(64) for v in ramp_at(stops, k / 63))))


def star_texture(rnd):
    """fifteen hundred faint stars, most of them crowding the milky way. As shapes they cost more to draw on
    every frame than everything else together, so they are one see-through picture"""
    k, tints = 1.5, ((255, 255, 255), (207, 224, 255), (255, 230, 196))
    w, h = int(W * k), int(H * k)
    rows = [bytearray(w) for _ in range(h)]
    lx, ly = math.cos(math.radians(MILKY)), math.sin(math.radians(MILKY))
    for n in range(1500):
        x, y, r = rnd.uniform(0, W), rnd.uniform(0, H), rnd.choice((.35, .45, .45, .6, .85))
        if n < 950:
            t, off = rnd.uniform(-720, 720), rnd.gauss(0, 58)
            x, y, r = W / 2 + t * lx - off * ly, H / 2 + t * ly + off * lx, rnd.choice((.3, .3, .4, .55))
        x, y, r, light, tint = x * k, y * k, r * k, rnd.choice((.35, .6, .85)), rnd.randrange(3)
        for j in range(max(0, int(y) - 2), min(h, int(y) + 3)):
            for i in range(max(0, int(x) - 2), min(w, int(x) + 3)):
                level = int(20 * light * clamp(r + 0.5 - math.hypot(i + 0.5 - x, j + 0.5 - y)))
                if level > rows[j][i] % 21:
                    rows[j][i] = tint * 21 + level
    return pack(w, h, 3, b"".join(b"\0" + r for r in rows), (b"PLTE", bytes(v for t in tints for v in t * 21)),
                (b"tRNS", bytes(255 * v // 20 for _ in tints for v in range(21))))


def sun_texture():
    """boiling granules with dark lanes between them, over broad bright and dim regions"""
    w, h = 256, 128
    n = Noise("sun", 16)

    def tone(x, y):
        u, v = (x + 0.5) / w, (y + 0.5) / h
        cells = fbm(n, u * 80, v * 40, 2)
        lanes = abs(2 * fbm(n, u * 32, v * 16 + 50, 3) - 1)
        broad = fbm(n, u * 8, v * 4 + 90, 3)
        return 0.5 + 0.75 * (cells - 0.5) + 0.5 * (lanes - 0.2) + 1.1 * (broad - 0.5)
    return tinted(w, h, tone, [(206, 72, 6), (248, 128, 22), (255, 184, 66), (255, 226, 150), (255, 250, 226)])


def corona_texture():
    """long rays around the sun, longer on some sides; drawn 10x the sun's radius, spun slowly"""
    s = 176
    c0, R = s / 2, s / 20
    n, sides = Noise("corona", 32), Noise("sides", 8)
    px = []
    for y in range(s):
        for x in range(s):
            dx, dy = x + 0.5 - c0, y + 0.5 - c0
            d = max(math.hypot(dx, dy) / R, 1)
            a = (math.atan2(dy, dx) / (2 * math.pi)) % 1
            ray = clamp((fbm(n, a * 64, d * 0.16, 4) - 0.4) / 0.36) ** 1.6
            reach = 0.55 + 1.5 * clamp(fbm(sides, a * 8, 3, 2) * 1.8 - 0.5)
            rays = ray * math.exp(-(d - 1) / reach / 1.25)
            soft = math.exp(-(d - 1) * 2.2)
            alpha = clamp(rays * 0.85 + soft * 0.75) * clamp((9.4 - d) / 3)
            px += mix((255, 150, 62), (255, 240, 212), clamp(soft + rays * 0.8)) + (alpha * 255,)
    return png(s, s, px, 4)


def sky_texture():
    """the milky way edge on, with its dust lanes, and two nebulae. Baked onto the page colour so the edges
    vanish into GitHub's background; low-res, it's all soft anyway"""
    w, h = 320, 176
    n1, n2, n3 = Noise("sky1", 64), Noise("sky2", 64), Noise("sky3", 64)
    centre, edge = (11, 17, 36), (13, 17, 23)
    clouds = [  # where, how wide, colour
        (-330, 150, 210, (36, 128, 190)), (-150, 205, 150, (70, 92, 214)), (395, -120, 200, (176, 62, 140)),
        (250, -215, 150, (112, 70, 206))]
    lx, ly = math.cos(math.radians(MILKY)), math.sin(math.radians(MILKY))
    px = []
    for y in range(h):
        v = (y + 0.5) / h
        for x in range(w):
            u = (x + 0.5) / w
            X, Y = (u - 0.5) * W, (v - 0.5) * H
            win = clamp(math.sin(math.pi * u) * 1.9) * clamp(math.sin(math.pi * v) * 1.7)
            warp = fbm(n1, u * 4, v * 2.2, 4) - 0.5
            across, along = lx * Y - ly * X + warp * 150, lx * X + ly * Y
            grain = fbm(n2, u * 14 + warp * 4, v * 7.7 + warp * 4, 5)
            ridge = 1 - abs(2 * fbm(n3, u * 9 + warp * 5, v * 5 + warp * 3, 5) - 1)
            lane = clamp((ridge - 0.74) / 0.2) * math.exp(-(across / 62) ** 2)
            bulge = math.exp(-(across / 74) ** 2 - ((along - 60) / 330) ** 2)
            light = (math.exp(-(across / 105) ** 2) * (0.2 + 1.5 * (grain - 0.32)) + bulge * 0.35) * (1 - 0.8 * lane)
            glow = mix((120, 146, 214), (232, 190, 168), clamp(bulge * 1.1))
            c = list(mix(centre, edge, clamp(math.hypot(X, Y * 1.5) / 640)))
            for k in range(3):
                c[k] += glow[k] * max(light, 0) * 0.4 * win
            for cx, cy, size, hue in clouds:
                near = math.exp(-((X - cx) ** 2 + (Y - cy) ** 2) / size ** 2)
                if near > 0.02:
                    gas = near * clamp((grain * 0.6 + ridge * 0.5 - 0.5) / 0.4) ** 1.3 * 0.36 * win
                    for k in range(3):
                        c[k] += hue[k] * gas
            px += c
    return png(w, h, px, 3)


# --- pieces --------------------------------------------------------------

def link(href, tip, inner):
    """only works when the SVG is opened on its own: inside an <img> nothing
    is clickable, so the README links the whole picture to this file"""
    return f'<a href="{escape(href)}"><title>{escape(tip)}</title>{inner}</a>'


def orbiting(r, T, delay, body, layer):
    """body drawn at radius r around the current origin, on the 'f'ront or
    'b'ack half of its orbit (the other half is hidden in this copy)."""
    c = clock(T, delay)
    return (
        f'<g class="{layer}" {c}><g transform="scale(1,{TILT})"><g class="o" {c}>'
        f'<g transform="translate({r:.1f},0)"><g class="c" {c}>'
        f'<g transform="scale(1,{1 / TILT:.4f})">{body}</g></g></g></g></g></g>'
    )


def upright(svg, th):
    """labels live inside the tilted system; turn them back level"""
    return f'<g transform="rotate({-th["phi"]})">{svg}</g>' if th["phi"] else svg


def lang_key(lang):
    return (lang or "other").replace("+", "p").replace("#", "s").replace(" ", "")


def planet(p, i, th):
    pr, key = p["pr"], lang_key(p["lang"])
    rnd = random.Random(p["name"])
    T = period(p["r"])
    delay = p["phase"] * T
    c = clock(T, delay)
    back, front, defs = [], [], []

    if th["dark"]:
        glow, lit = pr * (1.9 + 0.12 * math.sqrt(p["stars"])), RAMP.get(p["lang"], RAMP_OTHER)[2]
        defs.append(f'<radialGradient id="air{i}"><stop offset=".78" stop-color="{lit}" stop-opacity=".75"/>'
                    f'<stop offset="1" stop-color="{lit}" stop-opacity="0"/></radialGradient>')
        back.append(f'<circle r="{glow:.1f}" fill="url(#glow-{key})" opacity="{min(1, .32 + .06 * p["stars"]):.2f}"/>')
    elif p["stars"]:
        g = pr + 3 + 2.2 * math.sqrt(p["stars"])
        back.append(f'<circle r="{g:.1f}" fill="none" stroke="{th["label"]}" '
                    f'stroke-width=".7" stroke-dasharray="1 2.4" opacity=".75"/>')

    if p["ring"]:
        if th["dark"]:  # banded, with a gap, like the real thing
            bands = ((1.36, .8, .25), (1.46, 1.3, .45), (1.57, 1.9, .72), (1.68, 1, .5), (1.88, 2.1, .62), (2, .9, .4),
                     (2.12, .6, .25))
            colour = mix(rgb(RAMP.get(p["lang"], RAMP_OTHER)[3]), (232, 220, 192), .6)
            colour = "#%02x%02x%02x" % tuple(int(k) for k in colour)
        else:
            bands, colour = ((1.7, 1.1, .9), (2.05, .6, .7)), th["ring"]
        for k, w, op in bands:
            rx, ry = pr * k, pr * k * TILT
            for sweep, bucket in ((1, back), (0, front)):
                bucket.append(f'<path d="M{-rx:.1f},0A{rx:.1f},{ry:.1f} 0 0 {sweep} {rx:.1f},0" '
                              f'fill="none" stroke="{colour}" stroke-width="{w}" opacity="{op}"/>')

    for k in range(p["moons"]):
        mr, mT = pr + 8 + 5.5 * k, 3.6 + 1.9 * k
        md, size = rnd.uniform(0, mT), 2.2 + 0.8 * (k % 2)
        m = (f'<circle r="{size}" fill="url(#moon)"/>' if th["dark"] else
             f'<circle r="{size}" fill="{th["moon"]}" stroke="{th["label"]}" stroke-width=".7"/>')
        back.append(orbiting(mr, mT, md, m, "b"))
        front.append(orbiting(mr, mT, md, m, "f"))

    if th["dark"]:
        defs.append(f'<image id="tx{i}" width="4" height="2" preserveAspectRatio="none" href="{planet_texture(p)}"/>')
        day = rnd.uniform(14, 26) if pr >= 15 else rnd.uniform(24, 44)
        body = [
            f'<g class="s" {c}><circle cx="{pr * .09:.1f}" r="{pr * 1.2:.1f}" fill="url(#air{i})"/></g>'
            f'<g transform="scale({pr:.2f})"><g clip-path="url(#unit)">'
            f'<g class="roll" style="animation-duration:{day:.1f}s"><use href="#tx{i}" x="-1" y="-1"/>'
            f'<use href="#tx{i}" x="3" y="-1"/></g></g><circle r="1" fill="url(#limb)"/></g>',
            f'<g class="s" {c}><circle r="{pr:.1f}" fill="url(#shade)"/>'
            f'<circle r="{pr - .6:.1f}" fill="none" stroke="url(#rim)" stroke-width="1.4"/></g>',
        ]
    else:
        # engraved: broken lines along the parallels, and a shadow cut along the meridians that turns with the sun
        cuts = []
        for k in range(1, 9):
            lat = math.radians(-74 + 17 * k)
            y, rx = pr * math.sin(lat) * .94, pr * math.cos(lat) * .98
            cuts.append(f'<path d="M{-rx:.1f},{y:.1f}A{rx:.1f},{rx * .3:.1f} 0 0 0 {rx:.1f},{y:.1f}" stroke-width="'
                        f'{rnd.choice((.35, .5, .8))}" stroke-dasharray="{rnd.uniform(.5, 1.6) * pr:.1f} '
                        f'{rnd.uniform(1, 4):.1f} {rnd.uniform(.2, .7) * pr:.1f} {rnd.uniform(1, 6):.1f}"/>')
        dusk = []
        for k in range(8):
            f, a = .2 + .11 * k, math.radians(38 + 5.6 * k)
            x, y = pr * f * math.cos(a), pr * math.sin(a)
            dusk.append(f'<path d="M{-x:.1f},{-y:.1f}A{pr * f:.1f},{pr:.1f} 0 0 0 {-x:.1f},{y:.1f}" '
                        f'stroke-width="{.35 + .11 * k:.2f}"/>')
        body = [f'<circle r="{pr:.1f}" fill="url(#p-{key})"/><g fill="none" stroke="{th["label"]}">'
                f'<g opacity=".55">{"".join(cuts)}</g><g class="s" {c}>{"".join(dusk)}</g>'
                f'<circle r="{pr:.1f}" stroke-width="1.1"/></g>']

    drop = pr + 17 if th["dark"] or not p["stars"] else pr + 18 + 2.2 * math.sqrt(p["stars"])
    label = upright(f'<text y="{drop:.1f}" class="lb">{p["name"]}</text>', th)
    inner = f'{label}<g class="d" {c}>{"".join(back + body + front)}</g>'
    tip = f"{p['name']}: {p['note']}" if p["note"] else p["name"]
    return "".join(defs), (lambda layer: link(p["href"], tip, orbiting(p["r"], T, delay, inner, layer)))


def trail(p, th):
    """a fading arc that follows each planet round (on light, the arm that carries it),
    drawn in the flat orbit plane so it rides the same spin.
    Every arc starts at the planet and they get longer, so the light piles up there with no seams"""
    colour, r = RAMP.get(p["lang"], RAMP_OTHER)[2], p["r"]
    T, n, span = period(r), 9, 105
    if not th["dark"]:  # the orrery's brass arm
        return (f'<g class="o" {clock(T, p["phase"] * T)}><line x2="{r:.1f}" stroke="{th["brass"]}" stroke-width="1.1" '
                f'vector-effect="non-scaling-stroke" opacity=".85"/></g>')
    arcs = []
    for k in range(1, n + 1):
        a = math.radians(-span * (k / n) ** 1.5)
        arcs.append(f'<path d="M{r * math.cos(a):.1f},{r * math.sin(a):.1f}A{r:.1f},{r:.1f} 0 0 1 {r:.1f},0" '
                    f'stroke-width="{3.2 - 2.4 * k / n:.2f}" vector-effect="non-scaling-stroke"/>')
    return (f'<g class="o" {clock(T, p["phase"] * T)} stroke="{colour}" stroke-opacity=".15" fill="none">'
            f'{"".join(arcs)}</g>')


def probe_body(name, th):
    ink = th["probe"]
    panel = "#1f6feb" if th["dark"] else "none"
    return (
        '<circle r="15" fill="transparent"/>'  # it's tiny, give the cursor something to land on
        f'<rect x="-13" y="-1.6" width="8" height="3.2" fill="{panel}" stroke="{ink}" stroke-width=".6"/>'
        f'<rect x="5" y="-1.6" width="8" height="3.2" fill="{panel}" stroke="{ink}" stroke-width=".6"/>'
        f'<rect x="-3.5" y="-2.5" width="7" height="5" rx="1" fill="{ink}"/>'
        f'<line x1="0" y1="-2.5" x2="0" y2="-7" stroke="{ink}" stroke-width=".7"/>'
        f'<circle cy="-7.5" r="1.4" class="blink" fill="#ff7b72"/>'
    )


def kepler(e, M):
    E = M
    for _ in range(12):
        E -= (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
    return E


def comet(k, name, th):
    """eccentric orbit sampled at equal time steps, so it really does whip
    round the sun and crawl at the far end. Tails always point away from the
    sun, and like the planets it has a front and a back copy so it can pass
    behind the sun instead of over it."""
    rnd = random.Random("comet" + name)
    a, e, w = rnd.uniform(360, 430), 0.62, rnd.uniform(0, 2 * math.pi)
    b = a * math.sqrt(1 - e * e)
    T = rnd.uniform(38, 50)
    n = 120
    pos, tail, near, last = [], [], [], None
    for s in range(n + 1):
        E = kepler(e, 2 * math.pi * s / n)
        x, y = a * (math.cos(E) - e), b * math.sin(E)
        x, y = x * math.cos(w) - y * math.sin(w), (x * math.sin(w) + y * math.cos(w)) * TILT
        ang = math.degrees(math.atan2(y, x))
        if last is not None:
            while ang - last > 180:
                ang -= 360
            while ang - last < -180:
                ang += 360
        last = ang
        pct = f"{100 * s / n:.2f}%"
        pos.append(f"{pct}{{transform:translate({x:.1f}px,{y:.1f}px)}}")
        tail.append(f"{pct}{{transform:rotate({ang:.1f}deg) scale({min(2.4, max(.5, 190 / math.hypot(x, y))):.2f},1)}}")
        near.append(f"{pct}{{{'opacity:1;visibility:visible' if y > 0 else 'opacity:0;visibility:hidden'}}}")
    flip = {"opacity:1;visibility:visible": "opacity:0;visibility:hidden",
            "opacity:0;visibility:hidden": "opacity:1;visibility:visible"}
    far = [k.split("{")[0] + "{" + flip[k.split("{")[1].rstrip("}")] + "}" for k in near]
    css = (f"@keyframes cp{k}{{{''.join(pos)}}}@keyframes ct{k}{{{''.join(tail)}}}"
           f"@keyframes cf{k}{{{''.join(near)}}}@keyframes cb{k}{{{''.join(far)}}}")
    delay = T * (0.9 - 0.3 * k) % T  # the first one is diving at the sun on load
    run = f"{T:.2f}s linear infinite;animation-delay:-{delay:.2f}s"
    head = th["comet"]
    look = (
        f'<g style="animation:ct{k} {run}">'
        + (f'<path d="M0,-1.1L120,-3L120,-1L0,1.1Z" fill="url(#ion)"/>' if th["dark"] else "")
        + "".join(f'<path d="M0,-1.6C30,{-1 - 2 * f:.1f} 56,{3 - 4 * f:.1f} 88,{8 - 7 * f:.1f}L88,{8 + 7 * f:.1f}'
                  f'C54,{4 + 4 * f:.1f} 28,{2 + 2 * f:.1f} 0,1.6Z" fill="url(#tail)" opacity="{o}"/>'
                  for f, o in ((1, .3), (.6, .35), (.25, .5))) + "</g>"
        + (f'<circle r="8" fill="url(#chalo)"/>' if th["dark"] else "")
        + f'<circle r="2.4" fill="{head}"/>'
        + upright(f'<text x="7" y="-8" class="lb sm st">{name}</text>', th)
    )
    copies = {
        side: f'<g style="animation:c{side}{k} {run}"><g style="animation:cp{k} {run}">{look}</g></g>'
        for side in "fb"
    }
    return css, copies


# --- the whole thing -------------------------------------------------------

def keyframes():
    depth = "".join(
        f"{100 * s / 16:.2f}%{{transform:scale({1 + DEPTH * math.sin(2 * math.pi * s / 16):.4f})}}"
        for s in range(17))
    shade, last = [], None
    for s in range(25):
        t = 2 * math.pi * s / 24
        ang = math.degrees(math.atan2(-TILT * math.sin(t), -math.cos(t)))
        if last is not None:
            while ang < last:
                ang += 360
        last = ang
        shade.append(f"{100 * s / 24:.2f}%{{transform:rotate({ang:.2f}deg)}}")
    return f"@keyframes depth{{{depth}}}@keyframes shade{{{''.join(shade)}}}"


def gradients(th):
    ink = th["label"]
    g = [
        '<radialGradient id="shade" cx=".95" r="1">'  # centred on the lit side, so the terminator is curved
        f'<stop offset=".36" stop-color="{th["shade"]}" stop-opacity="0"/>'
        f'<stop offset=".62" stop-color="{th["shade"]}" stop-opacity=".78"/>'
        f'<stop offset=".9" stop-color="{th["shade"]}" stop-opacity=".94"/></radialGradient>',
        f'<pattern id="hatch" width="2.6" height="2.6" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">'
        f'<line y2="2.6" stroke="{ink}" stroke-width=".75"/></pattern>',
        f'<linearGradient id="tail"><stop offset="0" stop-color="{th["comet"]}" stop-opacity=".8"/>'
        f'<stop offset="1" stop-color="{th["comet"]}" stop-opacity="0"/></linearGradient>',
        '<clipPath id="unit"><circle r="1"/></clipPath>',
    ]
    if th["dark"]:
        g += [
            '<linearGradient id="rim"><stop offset=".55" stop-color="#d7ecff" stop-opacity="0"/>'
            '<stop offset="1" stop-color="#e8f4ff" stop-opacity=".9"/></linearGradient>',
            '<radialGradient id="limb"><stop offset=".55" stop-color="#000" stop-opacity="0"/>'
            '<stop offset=".88" stop-color="#000" stop-opacity=".35"/>'
            '<stop offset="1" stop-color="#000" stop-opacity=".7"/></radialGradient>',
            '<linearGradient id="rock" x2=".7" y2="1"><stop offset="0" stop-color="#d8c8ae"/>'
            '<stop offset="1" stop-color="#4c443b"/></linearGradient>'
            '<radialGradient id="galaxy"><stop offset="0" stop-color="#ffeccb" stop-opacity=".6"/>'
            '<stop offset=".35" stop-color="#a9bdf0" stop-opacity=".25"/>'
            '<stop offset="1" stop-color="#7f9be8" stop-opacity="0"/></radialGradient>'
            '<radialGradient id="sunedge"><stop offset=".76" stop-color="#fff0c0" stop-opacity="0"/>'
            '<stop offset=".86" stop-color="#fff0c0" stop-opacity=".5"/>'
            '<stop offset="1" stop-color="#ffdb8a" stop-opacity="0"/></radialGradient>'
            '<radialGradient id="flare"><stop offset="0" stop-color="#ffe9c0" stop-opacity=".75"/>'
            '<stop offset=".4" stop-color="#ffb45e" stop-opacity=".22"/>'
            '<stop offset="1" stop-color="#ffb45e" stop-opacity="0"/></radialGradient>',
            '<radialGradient id="moon" cx=".38" cy=".35"><stop offset="0" stop-color="#e6ebf1"/>'
            '<stop offset="1" stop-color="#5b636e"/></radialGradient>',
            '<linearGradient id="ion"><stop offset="0" stop-color="#8fc3ff" stop-opacity=".75"/>'
            '<stop offset="1" stop-color="#8fc3ff" stop-opacity="0"/></linearGradient>',
            f'<radialGradient id="chalo"><stop offset="0" stop-color="{th["comet"]}" stop-opacity=".7"/>'
            f'<stop offset="1" stop-color="{th["comet"]}" stop-opacity="0"/></radialGradient>',
            '<radialGradient id="sunglow"><stop offset=".55" stop-color="#fff3c4" stop-opacity=".95"/>'
            '<stop offset=".75" stop-color="#ffc766" stop-opacity=".45"/>'
            '<stop offset="1" stop-color="#ff9a3c" stop-opacity="0"/></radialGradient>'
            '<radialGradient id="sunlimb"><stop offset="0" stop-color="#fff6d8" stop-opacity=".6"/>'
            '<stop offset=".55" stop-color="#ffd27a" stop-opacity="0"/>'
            '<stop offset=".84" stop-color="#ff8410" stop-opacity=".34"/>'
            '<stop offset="1" stop-color="#e8590c" stop-opacity=".7"/></radialGradient>',
            '<radialGradient id="bloom"><stop offset="0" stop-color="#ffd08a" stop-opacity=".5"/>'
            '<stop offset=".2" stop-color="#ff9a3c" stop-opacity=".2"/>'
            '<stop offset=".55" stop-color="#ff7a1a" stop-opacity=".05"/>'
            '<stop offset="1" stop-color="#ff7a1a" stop-opacity="0"/></radialGradient>',
        ]
        for lang, stops in list(RAMP.items()) + [(None, RAMP_OTHER)]:
            g.append(f'<radialGradient id="glow-{lang_key(lang)}"><stop offset=".45" stop-color="{stops[2]}" '
                     f'stop-opacity=".5"/><stop offset="1" stop-color="{stops[1]}" stop-opacity="0"/></radialGradient>')
    else:
        for lang in list(WASH) + [None]:
            g.append(f'<radialGradient id="p-{lang_key(lang)}" cx=".5" cy=".5" r=".55">'
                     f'<stop offset="0" stop-color="#fbf6ea"/><stop offset="1" stop-color="{WASH.get(lang, "#99938a")}"/>'
                     f'</radialGradient>')
        g.append('<radialGradient id="bg" cx=".5" cy=".5" r=".7"><stop offset=".6" stop-color="#f3ead6"/>'
                 '<stop offset="1" stop-color="#e4d4b2"/></radialGradient>'
                 '<radialGradient id="brass" cx=".4" cy=".35"><stop offset="0" stop-color="#f1d9a0"/>'
                 '<stop offset="1" stop-color="#a8834a"/></radialGradient>')
    return "".join(g)


def constellation(x, y, size, stars, lines, th):
    """a real one, faint, in a corner the planets never reach. stars: (x, y, magnitude)"""
    at = [(x + a * size, y + b * size, mag) for a, b, mag in stars]
    run = "".join(f"M{at[a][0]:.0f},{at[a][1]:.0f}L{at[b][0]:.0f},{at[b][1]:.0f}" for a, b in lines)
    ink = "#8fb4e8" if th["dark"] else th["label"]
    dots = "".join(f'<circle cx="{a:.0f}" cy="{b:.0f}" r="{max(.9, 2.9 - .55 * mag):.1f}"/>' for a, b, mag in at)
    return (f'<path d="{run}" fill="none" stroke="{ink}" stroke-width=".7" opacity="{.32 if th["dark"] else .5}"'
            f'{"" if th["dark"] else chr(32) + "stroke-dasharray=" + chr(34) + "3 3" + chr(34)}/>'
            f'<g fill="{"#eaf2ff" if th["dark"] else ink}" opacity=".9">{dots}</g>')


# the plough and orion, with the stars' own magnitudes
PLOUGH = ([(0, .32, 1.9), (.2, .18, 2.2), (.36, .27, 1.8), (.55, .33, 3.3), (.62, .56, 2.4), (.93, .52, 2.3),
           (.95, .22, 1.8)], [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 3)])
ORION = ([(.1, .08, .5), (.62, .12, 1.6), (.3, .5, 1.7), (.39, .47, 1.7), (.48, .43, 2.2), (.2, .97, 2.1),
          (.76, .9, .2), (.4, -.12, 3.3)], [(0, 7), (7, 1), (0, 2), (1, 4), (2, 3), (3, 4), (2, 5), (4, 6), (5, 6)])


def sky(th, rnd):
    ink, parts = th["label"], []
    if th["dark"]:
        parts.append(f'<image width="{W}" height="{H}" preserveAspectRatio="none" href="{sky_texture()}"/>')
        parts.append(f'<image width="{W}" height="{H}" href="{star_texture(rnd)}"/>')
        for _ in range(70):
            parts.append(f'<circle class="tw" cx="{rnd.uniform(4, W - 4):.0f}" cy="{rnd.uniform(4, H - 4):.0f}" '
                         f'r="{rnd.uniform(.7, 1.3):.1f}" fill="#fff" '
                         f'style="animation-duration:{rnd.uniform(2, 6):.1f}s;'
                         f'animation-delay:-{rnd.uniform(0, 6):.1f}s"/>')
        parts.append('<g transform="translate(128,92) rotate(-32)"><ellipse rx="34" ry="9" fill="url(#galaxy)"/>'
                     '<ellipse rx="17" ry="5" fill="url(#galaxy)"/><circle r="2.2" fill="#fff4dc" opacity=".9"/></g>')
        for x, y, s in ((286, 34, 9), (1158, 446, 13), (243, 622, 13), (716, 26, 8), (985, 612, 9), (38, 318, 10)):
            spikes = "".join(f'<path d="M0,-.7L{s:.1f},0L0,.7Z" fill="url(#spike)" transform="rotate({a})"/>'
                             for a in (0, 60, 120, 180, 240, 300))
            parts.append(f'<g transform="translate({x:.0f},{y:.0f})">{spikes}<circle r="1.5" fill="#fff"/></g>')
        parts.insert(0, '<defs><linearGradient id="spike"><stop offset="0" stop-color="#fff" stop-opacity=".9"/>'
                        '<stop offset="1" stop-color="#cfe3ff" stop-opacity="0"/></linearGradient></defs>')
    else:
        parts.append(f'<rect width="{W}" height="{H}" fill="url(#bg)"/>')
        for _ in range(36):
            x, y, s = rnd.uniform(30, W - 30), rnd.uniform(30, H - 30), rnd.uniform(2, 4.5)
            parts.append(f'<path d="M{x:.0f},{y - s:.1f}L{x + s * .28:.1f},{y:.0f}L{x:.0f},{y + s:.1f}'
                         f'L{x - s * .28:.1f},{y:.0f}ZM{x - s:.1f},{y:.0f}L{x:.0f},{y + s * .28:.1f}'
                         f'L{x + s:.1f},{y:.0f}L{x:.0f},{y - s * .28:.1f}Z" fill="{ink}" opacity=".55"/>')
        turn = 2 * math.pi * 568 / 72
        parts.append(  # a graduated rim, black and white every five degrees like the edge of a chart
            f'<g transform="translate({CX},{CY}) scale(1,{TILT})" stroke="{ink}" fill="none">'
            f'<circle r="568" stroke-width="9" stroke-dasharray="{turn:.3f}" opacity=".72"/>'
            f'<g stroke-width=".9"><circle r="562" vector-effect="non-scaling-stroke"/>'
            f'<circle r="574" vector-effect="non-scaling-stroke"/></g></g>')
    parts.append(constellation(44, H - 150, 150, *PLOUGH, th) + constellation(W - 142, 62, 92, *ORION, th))
    return "".join(parts)


def belt(m, th, rnd):
    """gravel is dots of a dashed line sliding along each lane, which costs one path for hundreds of grains; the
    near half is bigger and brighter. The proper rocks, one per repo, ride the lanes with SMIL"""
    lanes, dark = 11, th["dark"]
    T = period(sum(BELT) / 2)
    paths, rocks, gravel = [], [], []
    for k in range(lanes):
        r = BELT[0] + (BELT[1] - BELT[0]) * k / (lanes - 1)
        ry = r * TILT
        paths.append(f'<path id="bl{k}" d="M{r:.1f},0A{r:.1f},{ry:.1f} 0 1 1 {-r:.1f},0'
                     f'A{r:.1f},{ry:.1f} 0 1 1 {r:.1f},0"/>')
        mid = 1 - abs(2 * k / (lanes - 1) - 1)  # crowded in the middle of the belt, thin at its edges
        half = math.pi / 2 * (3 * (r + ry) - math.sqrt((3 * r + ry) * (r + 3 * ry)))  # ramanujan's half ellipse
        for w, tint in ((.9, "#8d99a8"), (1.5, "#b8a890")) if dark else ((.8, th["belt"]), (1.4, th["belt"])):
            gaps = [rnd.expovariate(1) * (34 - 20 * mid) * w + 2 for _ in range(26)]
            turn, start = sum(gaps), rnd.uniform(0, 400)
            for a, b, near in ((r, -r, 1), (-r, r, 0)):
                shift = start + (0 if near else half)  # the far half carries on where the near one stopped
                gravel.append(
                    f'<path class="gr" d="M{a:.1f},0A{r:.1f},{ry:.1f} 0 0 1 {b:.1f},0" stroke="{tint}" '
                    f'stroke-width="{w * (1.2 if near else .9):.2f}" stroke-opacity="{.8 if near else .5}" '
                    f'stroke-dasharray="{" ".join(f"0 {g:.1f}" for g in gaps)}" stroke-dashoffset="{shift - turn:.1f}" '
                    f'style="--from:{shift:.1f}px;--to:{shift - turn:.1f}px;'
                    f'animation-duration:{T * (1 + k * .01) * turn / half / 2:.1f}s"/>')
    for name in m["belt"]:
        size, lane = rnd.uniform(2.2, 3.4), rnd.randrange(1, lanes - 1)
        n = rnd.randint(6, 8)
        edge = [(size * rnd.uniform(.72, 1.1), 2 * math.pi * k / n) for k in range(n)]
        shape = "L".join(f"{d * math.cos(a):.1f},{d * math.sin(a) * .85:.1f}" for d, a in edge)
        rocks.append(
            f'<path d="M{shape}Z">'
            f'<animateMotion dur="{T * (1 + lane * .01):.1f}s" begin="-{rnd.uniform(0, T):.1f}s" '
            f'repeatCount="indefinite"><mpath href="#bl{lane}"/></animateMotion></path>')
    dust = ""
    if dark:
        mid, width = sum(BELT) / 2, BELT[1] - BELT[0]
        dust = (f'<g transform="scale(1,{TILT})" fill="none" stroke="#c9ab86">'
                + "".join(f'<circle r="{mid:.1f}" stroke-width="{width * f:.1f}" opacity=".011"/>'
                          for f in (1.9, 1.6, 1.35, 1.1, .9, .7, .5, .3))
                + "</g>")
    return (f'<defs>{"".join(paths)}</defs>{dust}<g fill="none" stroke-linecap="round">{"".join(gravel)}</g>'
            f'<g fill="{"url(#rock)" if dark else th["moon"]}" stroke="{"#e7d9c2" if dark else th["belt"]}" '
            f'stroke-width="{.25 if dark else .8}">{"".join(rocks)}</g>')


def sun(th):
    if not th["dark"]:
        rays = []
        for k in range(24):
            if k % 2:  # a flame: two waves that meet at the tip
                rays.append(f'<path transform="rotate({k * 15})" d="M27,-3.4C33,-7 36,1 42,-3C46,-5 48,-1 52,1'
                            f'C47,2 45,-1 42,1.6C37,6 34,-1 27,3.4Z"/>')
            else:
                rays.append(f'<path transform="rotate({k * 15})" d="M27,-3.6L56,0L27,3.6Z"/>'
                            f'<path transform="rotate({k * 15})" d="M27,0H50" stroke-width=".5"/>')
        ink = th["label"]
        shade = "".join(f'<path d="M{27 * math.sin(a) * f:.1f},{-27 * math.cos(a):.1f}A{27 * f:.1f},27 0 0 1 '
                        f'{27 * math.sin(a) * f:.1f},{27 * math.cos(a):.1f}" stroke-width="{.3 + .1 * k:.1f}"/>'
                        for k, (f, a) in enumerate(((.7, .95), (.78, .8), (.86, .65), (.94, .5))))
        face = ('<path d="M-13,-7.5C-10,-10.5 -6,-10.5 -3.6,-7.6M3.6,-7.6C6,-10.5 10,-10.5 13,-7.5" stroke-width="1.1"/>'
                '<path d="M-11.5,-3.4C-9,-6 -6,-6 -4,-3.2C-6.5,-1.8 -9,-1.8 -11.5,-3.4ZM4,-3.2C6,-6 9,-6 11.5,-3.4'
                'C9,-1.8 6.5,-1.8 4,-3.2Z" fill="#fbf3dc" stroke-width=".8"/>'
                f'<g fill="{ink}" stroke="none"><circle cx="-7.6" cy="-3.7" r="1.5"/>'
                '<circle cx="7.8" cy="-3.7" r="1.5"/></g>'
                '<path d="M-2.4,-6C-1.8,-1 -3.4,3 -3.2,4.8C-2,6.6 2,6.6 3.2,4.8" stroke-width=".8"/>'
                '<path d="M-7.5,10.6C-4,13.6 4,13.6 7.5,10.6M-5.6,11.2C-3,9.6 -1.4,9.8 0,10.6C1.4,9.8 3,9.6 5.6,11.2'
                'M-3,15.6C-1,16.6 1,16.6 3,15.6" stroke-width=".8"/>'
                '<path d="M-17,3.4C-15,6 -12,6.6 -10,5.6M17,3.4C15,6 12,6.6 10,5.6M-3,-17h6M-6,-14.6h12" '
                'stroke-width=".45" opacity=".8"/>')
        return (f'<g transform="translate({CX},{CY})" fill="none" stroke="{ink}" stroke-linejoin="round" '
                f'stroke-linecap="round"><g class="o" {clock(160, 0)}><g fill="url(#brass)" stroke-width=".7">'
                f'{"".join(rays)}</g></g><circle r="27" fill="url(#brass)" stroke-width="1.1"/>'
                f'<circle r="24.6" stroke-width=".4"/>{shade}{face}</g>')
    size = SUN_R * 10
    return (
        f'<defs><image id="corona" x="{-size / 2}" y="{-size / 2}" width="{size}" height="{size}" '
        f'href="{corona_texture()}"/><image id="suntex" width="4" height="2" preserveAspectRatio="none" '
        f'href="{sun_texture()}"/></defs>'
        f'<g transform="translate({CX},{CY})">'
        f'<g class="pulse"><circle r="260" fill="url(#bloom)"/></g>'
        f'<g class="o" {clock(240, 0)}><use href="#corona"/></g>'
        f'<g class="c" {clock(330, 0)} opacity=".55"><use href="#corona" transform="scale(.82) rotate(40)"/></g>'
        f'<ellipse class="pulse" rx="250" ry="1.8" fill="url(#flare)" opacity=".7"/>'
        f'<circle r="{SUN_R * 1.9}" fill="url(#sunglow)"/>'
        f'<g transform="scale({SUN_R})"><g clip-path="url(#unit)"><g class="roll" style="animation-duration:90s">'
        f'<use href="#suntex" x="-1" y="-1"/><use href="#suntex" x="3" y="-1"/></g></g>'
        f'<circle r="1" fill="url(#sunlimb)"/><circle r="1.16" fill="url(#sunedge)"/></g></g>'
    )


def render(m, th):
    rnd = random.Random("sky")
    phi = th["phi"]
    system = f'translate({CX},{CY})' + (f' rotate({phi})' if phi else "")
    defs, extra_css, parts = [gradients(th)], [], []

    parts.append(sky(th, rnd))
    parts.append(f'<g transform="{system}">{belt(m, th, rnd)}</g>')
    ba = math.radians(58)
    bx, by = BELT[1] * math.cos(ba), BELT[1] * TILT * math.sin(ba) + (22 if th["dark"] else 36)
    bx, by = (CX + bx * math.cos(math.radians(phi)) - by * math.sin(math.radians(phi)),
              CY + bx * math.sin(math.radians(phi)) + by * math.cos(math.radians(phi)))
    parts.append(f'<text x="{bx:.0f}" y="{by:.0f}" class="lb sm st">the belt · {len(m["belt"])} more repos</text>')

    # orbits: back halves under the sun, near halves over it; drawn round, then squashed
    radii = [p["r"] for p in m["planets"]] + ([PROBE_R] if m["probe"] else [])
    arcs = {"b": [], "f": []}
    for r in radii:
        arcs["f"].append(f'<path d="M{r:.1f},0A{r:.1f},{r:.1f} 0 0 1 {-r:.1f},0"/>')
        arcs["b"].append(f'<path d="M{-r:.1f},0A{r:.1f},{r:.1f} 0 0 1 {r:.1f},0"/>')

    def orbit_layer(side, op):
        return (f'<g transform="{system} scale(1,{TILT})" fill="none" stroke="{th["orbit"]}" '
                f'opacity="{th["orbit_op"] * op:.2f}">'
                + "".join(a.replace("/>", ' stroke-width=".9" vector-effect="non-scaling-stroke"/>') for a in arcs[side])
                + "</g>")

    parts.append(orbit_layer("b", .7))
    parts.append(f'<g transform="{system} scale(1,{TILT})">{"".join(trail(p, th) for p in m["planets"])}</g>')

    bodies = []
    for i, p in enumerate(m["planets"]):
        d, draw = planet(p, i, th)
        defs.append(d)
        bodies.append(draw)
    if m["probe"]:
        T, body = period(PROBE_R), probe_body(m["probe"], th)
        href, tip = f"https://github.com/{m['user']}/{m['probe']}", f"{m['probe']}: the bot that commits daily"
        bodies.insert(0, lambda layer, T=T, body=body: link(href, tip, orbiting(PROBE_R, T, T * .3, body, layer)))

    comets = []
    for k, name in enumerate(m["comets"]):
        css, copies = comet(k, name, th)
        extra_css.append(css)
        comets.append({side: link(f"https://github.com/{m['user']}/{name}", f"{name}: pushed today", svg)
                       for side, svg in copies.items()})

    back = "".join(b("b") for b in reversed(bodies)) + "".join(c["b"] for c in comets)
    parts.append(f'<g transform="{system}">{back}</g>')
    parts.append(sun(th))
    # only the disc links, the glow and corona would swallow clicks meant for planets behind them
    parts.append(link("https://shwetank.is-a.dev", "the sun is me: shwetank.is-a.dev",
                      f'<circle cx="{CX}" cy="{CY}" r="{SUN_R if th["dark"] else 30}" fill="transparent"/>'))
    parts.append(orbit_layer("f", 1.3))
    front = "".join(b("f") for b in bodies) + "".join(c["f"] for c in comets)
    parts.append(f'<g transform="{system}">{front}</g>')

    if not th["dark"]:
        ink = th["label"]
        parts.append(
            f'<text x="44" y="58" class="title">SYSTEMA SHWETANKIANUM</text>'
            f'<text x="44" y="80" class="lb sub st">orbits after Kepler, drawn from the GitHub API every day</text>'
            f'<text x="{W - 44}" y="{H - 34}" class="lb sub en">Tab. I.</text>'
            f'<rect x="10" y="10" width="{W - 20}" height="{H - 20}" fill="none" stroke="{ink}" stroke-width="2.2"/>'
            f'<rect x="18" y="18" width="{W - 36}" height="{H - 36}" fill="none" stroke="{ink}" stroke-width=".7"/>')

    css = (
        ".o,.c,.d,.s,.pulse{transform-origin:0 0}"
        ".o,.c,.f,.b,.d,.s,.roll{animation-timing-function:linear;animation-iteration-count:infinite}"
        ".o{animation-name:spin}.c{animation-name:unspin}.f{animation-name:front}.b{animation-name:back}"
        ".d{animation-name:depth}.s{animation-name:shade}.roll{animation-name:roll}"
        "@keyframes spin{to{transform:rotate(360deg)}}@keyframes unspin{to{transform:rotate(-360deg)}}"
        "@keyframes front{0%,49.9%{opacity:1;visibility:visible}50%,100%{opacity:0;visibility:hidden}}"
        "@keyframes back{0%,49.9%{opacity:0;visibility:hidden}50%,100%{opacity:1;visibility:visible}}"
        "@keyframes roll{to{transform:translateX(-4px)}}"
        ".tw{animation:tw ease-in-out infinite alternate}@keyframes tw{from{opacity:.1}}"
        ".pulse{animation:pulse 6s ease-in-out infinite alternate}@keyframes pulse{to{transform:scale(1.07)}}"
        ".gr{animation:gr linear infinite}"
        "@keyframes gr{from{stroke-dashoffset:var(--from)}to{stroke-dashoffset:var(--to)}}"
        ".blink{animation:blink 1.6s steps(1) infinite}@keyframes blink{50%{opacity:.15}}"
        f".lb{{font:{'14px' if th['dark'] else 'italic 15px'} {th['font']};fill:{th['label']};text-anchor:middle;"
        f"paint-order:stroke;stroke:{th['halo']};stroke-width:3.5px;stroke-linejoin:round}}"
        f".sm{{font-size:{'11px' if th['dark'] else '12px'};opacity:.8}}"
        ".b .lb{opacity:.72}.sub{font-size:14px}.st{text-anchor:start}.en{text-anchor:end}"
        f".title{{font:600 17px {th['font']};letter-spacing:.32em;fill:{th['label']}}}"
        f"svg{{pointer-events:none;background:{'#0d1117' if th['dark'] else '#e4d4b2'}}}"
        f"a{{pointer-events:auto;cursor:pointer}}a:hover .lb{{fill:{'#79c0ff' if th['dark'] else '#a8834a'}}}"
        "@media (prefers-reduced-motion:reduce){*{animation-play-state:paused!important}}"
        + keyframes() + "".join(extra_css)
    )
    names = ", ".join(p["name"] for p in m["planets"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" '
        f'aria-label="An animated solar system of shwetank\'s GitHub repos: {names}">'
        f"<title>shwetank's repos as a solar system</title>"
        f'<defs>{"".join(defs)}</defs><style>{css}</style>{"".join(parts)}</svg>'
    )


def main():
    cfg = json.load(open(os.path.join(HERE, "solar.json")))
    m = model(cfg, fetch(cfg["user"]))
    os.makedirs(OUT, exist_ok=True)
    for name, th in (("dark", DARK), ("light", LIGHT)):
        path = os.path.join(OUT, f"solar-{name}.svg")
        with open(path, "w") as f:
            f.write(render(m, th))
        print(f"{path}: {os.path.getsize(path) // 1024} KB")
    print(f"{len(m['planets'])} planets, {len(m['belt'])} in the belt, comets: {', '.join(m['comets']) or 'none'}")


if __name__ == "__main__":
    main()

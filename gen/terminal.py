"""The whoami: a terminal that runs pacman -Qi shwetank. It is also the solar
system's ground station, so a planet rises behind it: seen from orbit on dark,
engraved on light. The dish (or the telescope) follows whatever passes over.
"""
import math
import random
from xml.sax.saxutils import escape

import solar
from ui import frame, stars, svg, txt

W, H = 860, 546
PX, PY, PR = 862, 660, 346      # the planet, mostly below and right of the card
ORBIT = PR + 62
RISE, SET, PARK = -76, 6, -27   # the pass, in degrees from straight up. PARK is the still frame
PASS, BACK = 80, .92            # seconds per loop, and the part spent overhead: the dish swings back in the rest
SITE = -19                      # where the station stands on the limb
SUN = (-.42, -.91)              # light comes from up the page, where the sun is
CMDS = [("npx", " shwetank", "# a business card, in your terminal"),
        ("curl", " shwetank.is-a.dev", "# same card, no node needed"),
        ("yay", " -S shwetank", "# it's on the aur"),
        ("git", " clone https://shwetank.is-a.dev", "# the website is also a git repo")]
# the arch logo as a constellation, one unit tall
ARCH = [(0, 0), (-.17, .36), (-.33, .7), (-.5, 1), (-.17, .83), (-.12, .67), (0, .6), (.12, .67), (.17, .83), (.5, 1),
        (.33, .7), (.17, .36)]


def polar(r, deg):
    return PX + r * math.sin(math.radians(deg)), PY - r * math.cos(math.radians(deg))


def ground():
    """how high the planet is at a unit-disc point (above .5 is land), and its cloud cover"""
    n = solar.Noise("ground station", 64)

    def at(x, y):
        z = math.sqrt(max(.01, 1 - x * x - y * y))
        u, v = 20 + 4.2 * math.atan2(x, z), 20 + 4.2 * math.asin(max(-1, min(1, y)))
        q = solar.fbm(n, u + 9, v + 30, 3)
        return solar.fbm(n, u, v, 5), solar.fbm(n, u * 1.2 + q * 3 + 30, v * 2.4 + q * 2, 4)
    return at


def surface(at):
    """the planet from orbit: day only along the limb, then night. Baked small and
    stretched, because it is all soft and an image is cheap to repaint."""
    x0, y0, step = PX - PR, PY - PR, 2.8
    w, h = math.ceil((W - x0) / step), math.ceil((H - y0) / step)
    px = []
    for j in range(h):
        for i in range(w):
            x, y = ((i + .5) * step - PR) / PR, ((j + .5) * step - PR) / PR
            k = max(1, math.hypot(x, y) / .985)  # the last pixels before the edge are all noise otherwise
            x, y = x / k, y / k
            z = math.sqrt(1 - x * x - y * y)
            lit = solar.clamp((.7 * (x * SUN[0] + y * SUN[1]) - .62 * z + .12) / .74)
            high, cloud = at(x, y)
            c = solar.mix((16, 54, 118), (74, 104, 112), solar.clamp((high - .46) / .08))
            c = solar.mix(c, (226, 238, 252), solar.clamp((cloud - .47) / .25) * .85)
            c = solar.mix((9, 13, 21), solar.mix(c, (110, 172, 246), .6 * (1 - z) ** 2), lit ** 1.3)
            px += [k // 3 * 3 for k in c]
    return (f'<image x="{x0}" y="{y0}" width="{w * step:.1f}" height="{h * step:.1f}" preserveAspectRatio="none" '
            f'href="{solar.png(w, h, px, 3)}"/>')


def dots(points, width, colour, op):
    """many round dots in one path. stroke-opacity, as opacity leaves a faint box on the dark sky"""
    return (f'<path d="{"".join(f"M{x:.0f},{y:.0f}h0" for x, y in points)}" stroke="{colour}" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-opacity="{op}"/>')


def cities(at):
    """night-side lights, in clumps and only on land"""
    rnd, near, far = random.Random("cities"), [], []
    while len(near) + len(far) < 210:
        cx, cy = polar(rnd.uniform(110, 275), rnd.uniform(-66, 0))
        s = rnd.uniform(3, 9)
        for _ in range(rnd.randint(3, 16)):
            x, y = cx + rnd.gauss(0, s), cy + rnd.gauss(0, s * .7)
            if at((x - PX) / PR, (y - PY) / PR)[0] > .5:
                (near if math.hypot(x - cx, y - cy) < s else far).append((x, y))
    return dots(near, 1.6, "#ffd9a0", .85) + dots(far, 1.1, "#ffc983", .5)


def coast(at):
    """marching squares round the land, joined into closed outlines"""
    s, x0, y0 = 6, PX - PR - 12, PY - PR - 12
    w, h = (W - x0) // s + 4, (H - y0) // s + 4

    def high(i, j):
        if not (0 < i < w and 0 < j < h):
            return -.2
        x, y = (x0 + i * s - PX) / PR, (y0 + j * s - PY) / PR
        k = max(1, math.hypot(x, y) / .995)
        return at(x / k, y / k)[0] - .5
    z = {(i, j): high(i, j) for i in range(w + 1) for j in range(h + 1)}
    step = {}
    for i in range(w):
        for j in range(h):
            c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            cut = [(c[k], c[(k + 1) % 4]) for k in range(4) if (z[c[k]] > 0) != (z[c[(k + 1) % 4]] > 0)]
            enter, leave = [e for e in cut if z[e[0]] <= 0], [e for e in cut if z[e[0]] > 0]
            for a, b in zip(enter, leave):
                step[frozenset(a)] = frozenset(b)
    out = []
    while step:
        e, pts = next(iter(step)), []
        while e in step:
            nxt = step.pop(e)
            a, b = sorted(e)
            t = z[a] / (z[a] - z[b])
            pts.append(f"{x0 + s * (a[0] + (b[0] - a[0]) * t):.0f},{y0 + s * (a[1] + (b[1] - a[1]) * t):.0f}")
            e = nxt
        if len(pts) > 5:
            out.append("M" + "L".join(pts) + "Z")
    return "".join(out)


def globe(th):
    disc = f'cx="{PX}" cy="{PY}" r="{PR}"'
    at = ground()
    clip = f'<clipPath id="pl"><circle {disc}/></clipPath>'
    if th["dark"]:
        gx, gy, gr = PX + SUN[0] * 14, PY + SUN[1] * 14, PR + 44
        x1, y1 = polar(PR, -84)
        x2, y2 = polar(PR, 4)
        return (f'<defs>{clip}<radialGradient id="air" gradientUnits="userSpaceOnUse" cx="{gx:.0f}" cy="{gy:.0f}" '
                f'r="{gr}">'
                f'<stop offset=".86" stop-color="#4493f8" stop-opacity=".5"/><stop offset=".92" stop-color="#4493f8" '
                f'stop-opacity=".16"/><stop offset="1" stop-color="#4493f8" stop-opacity="0"/></radialGradient>'
                f'<linearGradient id="rim" gradientUnits="userSpaceOnUse" x1="{x1:.0f}" y1="{y1:.0f}" '
                f'x2="{x2:.0f}" y2="{y2:.0f}">'
                f'<stop offset="0" stop-color="#8fc3ff" stop-opacity=".1"/><stop offset=".6" stop-color="#e8f4ff"/>'
                f'<stop offset="1" stop-color="#b9dcff" stop-opacity=".8"/></linearGradient></defs>'
                f'<circle cx="{gx:.0f}" cy="{gy:.0f}" r="{gr}" fill="url(#air)"/>'
                f'<g clip-path="url(#pl)">{surface(at)}{cities(at)}</g>'
                f'<circle {disc} fill="none" stroke="#6cb0ff" stroke-width="4" opacity=".35"/>'
                f'<circle {disc} fill="none" stroke="url(#rim)" stroke-width="1.5"/>')
    ink = th["text"]
    # the burin follows the form: the limb again and again, pushed away from the light and pressed harder
    cuts = "".join(f'<circle cx="{PX - SUN[0] * d}" cy="{PY - SUN[1] * d}" r="{PR}" stroke-width="{.3 + d / 230:.2f}"/>'
                   for d in range(30, 300, 6))
    land = coast(at)
    return (f'<defs>{clip}<pattern id="sea" width="9" height="2.6" patternUnits="userSpaceOnUse"><path d="M0,1H9" '
            f'stroke="{ink}" stroke-width=".7"/></pattern></defs><circle {disc} fill="{th["bg1"]}"/>'
            f'<g clip-path="url(#pl)"><circle {disc} fill="{solar.WASH["TypeScript"]}" opacity=".42"/>'
            f'<path d="{land}" fill="none" stroke="url(#sea)" stroke-width="13" opacity=".55"/>'
            f'<path d="{land}" fill="#efdfb8" stroke="{ink}" stroke-width=".9" stroke-linejoin="round"/>'
            f'<g fill="none" stroke="{ink}" opacity=".5">{cuts}</g></g>'
            f'<circle {disc} fill="none" stroke="{ink}" stroke-width="1.3"/>')


def path_over(th):
    """the orbit: a dotted line on dark, the graduated brass ring of the orrery on light"""
    if th["dark"]:
        return (f'<circle cx="{PX}" cy="{PY}" r="{ORBIT}" fill="none" stroke="#8b949e" stroke-opacity=".5" '
                f'stroke-dasharray="1 7" stroke-linecap="round"/>')
    ticks = []
    for d in range(-80, 6):
        (x1, y1), (x2, y2) = polar(ORBIT, d), polar(ORBIT + (9 if d % 10 == 0 else 6 if d % 5 == 0 else 3.5), d)
        ticks.append(f"M{x1:.1f},{y1:.1f}L{x2:.1f},{y2:.1f}")
    return (f'<g fill="none" stroke="{th["text"]}" opacity=".5"><path d="{"".join(ticks)}" stroke-width=".6"/>'
            f'<circle cx="{PX}" cy="{PY}" r="{ORBIT}" stroke-width=".9"/>'
            f'<circle cx="{PX}" cy="{PY}" r="{ORBIT + 9}" stroke-width=".5"/></g>')


def aim(deg):
    """where the station looks to see something at deg on the orbit, from its own upright. Never into the ground."""
    (sx, sy), (x, y) = polar(PR + 17, SITE), polar(ORBIT, deg)
    return max(-84, min(84, math.degrees(math.atan2(x - sx, sy - y)) - SITE))


def station(th):
    x, y = polar(PR, SITE)
    if th["dark"]:
        look = ('<path d="M-15,-6Q0,13 15,-6Z" fill="#0b1220" stroke="#cfe6ff" stroke-width="1.1" '
                'stroke-linejoin="round"/>'
                '<path d="M-13,-6L0,-17L13,-6M0,2V-17" fill="none" stroke="#9cc4ff" stroke-width=".8"/>'
                '<circle cy="-17" r="1.7" fill="#ffd9a0"/>')
        base = ('<path d="M-8,.5L-2.4,-17H2.4L8,.5Z" fill="#0b1220" stroke="#9cc4ff" stroke-width=".9"/>'
                '<path d="M-5.5,-6H5.5M-4,-11.5H4" stroke="#9cc4ff" stroke-width=".7"/>')
        body = f'{base}<g transform="translate(0,-17)"><g class="aim">{look}</g></g>'
    else:
        ink, paper = f'stroke="{th["text"]}"', th["bg1"]
        body = (f'<g transform="translate(0,-17)"><g class="aim"><path d="M-2.6,4V-21H2.6V4ZM-3.6,-21H3.6V-25H-3.6Z" '
                f'fill="{solar.LIGHT["brass"]}" {ink} stroke-width=".8"/></g></g>'
                f'<path d="M-12,-13A12,12 0 0 1 12,-13Z" fill="{paper}" {ink}/>'
                f'<path d="M4,-24.3A12,12 0 0 1 12,-13H5.5Q6.5,-19 4,-24.3ZM7,-10V0M9.5,-10V0M12,-10V0" '
                f'fill="none" {ink} stroke-width=".7"/>'
                f'<path d="M-14,-13H14V-10H-14ZM-13,-10H13V.5H-13Z" fill="none" {ink}/>')
        body = f'<rect x="-13" y="-13" width="26" height="13" fill="{paper}"/>' + body
    return f'<g transform="translate({x:.1f},{y:.1f}) rotate({SITE})">{body}</g>'


def visitor(th):
    """what goes over: the probe from the key on dark, a moon on light"""
    if th["dark"]:
        look = ('<rect x="-17" y="-2.6" width="11" height="5.2" fill="#1f6feb" stroke="#c9d1d9" stroke-width=".7"/>'
                '<rect x="6" y="-2.6" width="11" height="5.2" fill="#1f6feb" stroke="#c9d1d9" stroke-width=".7"/>'
                '<path d="M-6,0H6" stroke="#c9d1d9"/><rect x="-4" y="-3.5" width="8" height="7" rx="1" fill="#e6edf3"/>'
                '<path d="M0,3.5V7M-2.5,7H2.5" stroke="#c9d1d9" stroke-width=".9"/>')
    else:
        look = (f'<circle r="9" fill="{th["bg1"]}"/>'
                f'<path transform="rotate(91)" d="M0,-9A9,9 0 0 1 0,9A4,9 0 0 0 0,-9Z" '
                f'fill="{th["text"]}" opacity=".75"/>'
                f'<circle r="9" fill="none" stroke="{th["text"]}"/>')
    return (f'<g transform="translate({PX},{PY})"><g class="pass">'
            f'<g transform="translate(0,{-ORBIT})">{look}</g></g></g>')


def constellation(x, y, size, th):
    pts = [(x + a * size, y + b * size) for a, b in ARCH]
    line = "M" + "L".join(f"{a:.1f},{b:.1f}" for a, b in pts) + "Z"
    if th["dark"]:
        return (f'<path d="{line}" fill="none" stroke="#9cc4ff" stroke-width=".8" stroke-opacity=".45"/>'
                + dots(pts, 5, "#4493f8", .22) + dots(pts, 2.2, "#e8f4ff", .95))
    star = "".join(f'<path d="M0,-4.5L1.2,-1.2L4.5,0L1.2,1.2L0,4.5L-1.2,1.2L-4.5,0L-1.2,-1.2Z" '
                   f'transform="translate({a:.1f},{b:.1f})"/>' for a, b in pts)
    return (f'<path d="{line}" fill="none" stroke="{th["text"]}" stroke-width=".7" stroke-dasharray="3 2.5" '
            f'opacity=".6"/>'
            f'<g fill="{th["text"]}" opacity=".8">{star}</g>')


def sky(th):
    def clear(x, y):  # stars keep off the text, the planet and the constellation
        return (x > (590 if y > 150 else 755) and y > 56 and math.hypot(x - PX, y - PY) > ORBIT + 12
                and math.hypot(x - 682, y - 208) > 58)
    return stars(W, H, "ground", 420, th, clear) + constellation(682, 158, 88, th)


def terminal(th, version):
    kv = [("Name", "shwetank"), ("Version", version or "2026.7.30-1"),
          ("Description", "builds products end to end, from the postgres schema to the pixel"),
          ("Architecture", "x86_64 (acer predator, arch btw)"), ("URL", "https://shwetank.is-a.dev"),
          ("Groups", "scaler-school-of-technology  bits-pilani"),
          ("Depends On", "neovim  hyprland  typescript  python  postgres"),
          ("Optional Deps", "rust: learning"), ("", "docker: learning"), ("", "sleep: not installed"),
          ("Install Reason", "Explicitly installed")]
    x0, size, big = 28, 13.5, 18
    ch, tab = size * .6, x0 + 2 * big * .6
    glyph = "❯" if th["dark"] else "$"
    line = lambda y, inner, fs=size, weight=400, x=x0: (
        f'<text x="{x:.1f}" y="{y}" font-family=\'{th["body"]}\' font-size="{fs}" font-weight="{weight}" '
        f'fill="{th["text"]}" xml:space="preserve">{inner}</text>')
    prompt = f'<tspan fill="{th["prompt"]}" font-weight="700">{glyph} </tspan>'

    # what pacman says is there from the first frame, only the commands are typed
    out, y = [line(70, prompt + "pacman -Qi shwetank")], 70
    for key, val in kv:
        y += 19.5
        if key:
            out.append(txt(x0, y, key, size, th["key"], th) + txt(x0 + 15 * ch, y, ":", size, th["muted"], th))
        val = escape(val).replace("arch btw", f'<tspan fill="{th["hl"]}" font-weight="700">arch btw</tspan>')
        out.append(line(y, val, x=x0 + 17 * ch))
    y += 36
    out.append(txt(x0, y, "# that one is real, by the way. so are these:", size, th["muted"], th))

    t, y = .5, y - 10
    for cmd, args, note in CMDS:
        y += 42
        spans = ""
        for i, c in enumerate(cmd + args):  # untyped characters wait as a faint suggestion, like fish does it
            fill = f' fill="{th["code"]}"' if i < len(cmd) else ""
            spans += f'<tspan class="c" style="animation-delay:{t:.2f}s"{fill}>{escape(c)}</tspan>'
            t += .028
        out.append(line(y, prompt + spans, big, 600) + txt(tab, y + 17, note, 12.5, th["muted"], th))
        t += .15
    y += 44
    out.append(f'<g class="l" style="animation-delay:{t:.2f}s">{line(y, prompt, big)}<rect class="blink" '
               f'x="{tab:.1f}" y="{y - 15}" width="{big * .6:.1f}" height="19" fill="{th["text"]}"/></g>')

    head = {} if th["dark"] else {"font": th["title"], "extra": ' font-style="italic"'}
    fs = 12.5 if th["dark"] else 15
    bar = (txt(x0, 28, "shwetank@predator: ~", fs, th["text"], th, **head)
           + txt(W - x0, 28, "kitty", fs, th["muted"], th, anchor="end", **head)
           + f'<line x1="14" x2="{W - 14}" y1="42" y2="42" stroke="{th["faint"]}"/>')
    track = "".join(f"{100 * BACK * i / 16:g}%{{transform:rotate({aim(RISE + (SET - RISE) * i / 16):.1f}deg)}}"
                    for i in range(17)) + f"to{{transform:rotate({aim(RISE):.1f}deg)}}"
    when = f"{PASS}s linear -{PASS * BACK * (PARK - RISE) / (SET - RISE):.1f}s infinite"
    css = (".c{animation:type .01s linear backwards}@keyframes type{from{fill-opacity:.3}}"
           ".l{animation:on .01s linear backwards}@keyframes on{from{opacity:0}}"
           ".blink{animation:blink 1.1s steps(1) infinite}@keyframes blink{50%{opacity:0}}"
           f".pass{{transform:rotate({PARK}deg);animation:pass {when}}}"
           f"@keyframes pass{{from{{transform:rotate({RISE}deg)}}{100 * BACK:g}%,to{{transform:rotate({SET}deg)}}}}"
           f".aim{{transform:rotate({aim(PARK):.1f}deg);animation:aim {when}}}@keyframes aim{{{track}}}")
    scene = (f'<clipPath id="card"><rect x="1" y="1" width="{W - 2}" height="{H - 2}" '
             f'rx="{11.5 if th["dark"] else 0}"/></clipPath>'
             f'<g clip-path="url(#card)">{sky(th)}{path_over(th)}{globe(th)}{station(th)}{visitor(th)}</g>')
    label = "a terminal running pacman -Qi shwetank, then npx shwetank, curl shwetank.is-a.dev, yay -S shwetank"
    return svg(W, H, frame(W, H, th) + scene + bar + "".join(out), label, css)

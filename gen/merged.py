"""Pull requests merged into other people's projects."""
import math
import random
from xml.sax.saxutils import escape

import solar
from ui import CARD, USER, frame, get, half, hexmix, stars, svg, title_txt, txt, wrap


def merge_glyph(cx, cy, colour):
    """the git-merge mark: two branches meeting"""
    return (f'<g transform="translate({cx - 7},{cy - 8})" fill="none" stroke="{colour}" stroke-width="1.8" '
            f'stroke-linecap="round"><circle cx="3" cy="3" r="2.2"/><circle cx="3" cy="13" r="2.2"/>'
            f'<circle cx="12" cy="9" r="2.2"/><path d="M3 5.2v5.6M3 5.4c0 3 3 3.6 6.8 3.6"/></g>')


def fetch(cfg):
    """{repo: {stars, prs}}, newest PR first. If the search fails this raises, the
    Action stops, and the pictures from the last good run stay up."""
    found = get(f"https://api.github.com/search/issues?q=author:{USER}+type:pr+is:merged+is:public&per_page=100")
    if not found or found.get("incomplete_results") or not found.get("items"):
        raise SystemExit("could not list the merged pull requests")
    # ponytail: one page of 100 PRs, add paging past that
    out = {}
    for repo in cfg["featured"] + cfg["others"]:
        prs = [{"number": x["number"], "title": x["title"], "merged_at": x["pull_request"]["merged_at"]}
               for x in found["items"] if x["repository_url"].endswith("/repos/" + repo)]
        prs.sort(key=lambda x: x["merged_at"], reverse=True)
        if repo in cfg["featured"]:
            for p in prs[:2]:
                d = get(f"https://api.github.com/repos/{repo}/pulls/{p['number']}") or {}
                p["additions"], p["deletions"] = d.get("additions"), d.get("deletions")
        meta = get(f"https://api.github.com/repos/{repo}") or {}
        out[repo] = {"stars": meta.get("stargazers_count"), "language": meta.get("language"), "prs": prs}
    return out


def href(repo):
    return f"https://github.com/{repo}/pulls?q=is%3Apr+is%3Amerged+author%3A{USER}"


# --- drawing. Every project is another star system: its sun is as bright as its
# GitHub stars on a log scale, and each merged PR is a body in orbit around it.
WIDE = .636  # em per monospace character, with 6% slack for the reader's own font
STAR = "M0,-8L2.2,-2.8L7.8,-2.4L3.5,1.2L4.8,6.7L0,3.7L-4.8,6.7L-3.5,1.2L-7.8,-2.4L-2.2,-2.8Z"
# dim to bright, as real stars go
HEAT = [solar.rgb(c) for c in ("#ff9d5c", "#ffbe74", "#ffd68f", "#ffecc4", "#8fbcff")]
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
CSS = (".sp,.un,.fr,.bk{animation:sp linear infinite}.un{animation-name:un}.fr{animation-name:fr}.bk{animation-name:bk}"
       "@keyframes sp{to{transform:rotate(360deg)}}@keyframes un{to{transform:rotate(-360deg)}}"
       "@keyframes fr{0%,49.9%{opacity:1}50%,100%{opacity:0}}@keyframes bk{0%,49.9%{opacity:0}50%,100%{opacity:1}}")


def fmt(n):
    if n is None:
        return "–"
    if n < 1000:
        return str(n)
    k, unit = (n / 1000, "k") if n < 999_500 else (n / 1e6, "m")
    return f"{k:.{int(k < 9.95)}f}".removesuffix(".0") + unit


def date(iso):
    return f"{int(iso[8:10])} {MONTHS[int(iso[5:7]) - 1]} {iso[:4]}"


def clip(s, width, n=1):
    """at most n lines of width characters, cut on a word with an ellipsis"""
    lines = wrap(s, width)
    if len(lines) > n:
        last = lines[n - 1]
        while len(last) >= width and " " in last:
            last = last.rsplit(" ", 1)[0]
        lines = lines[:n - 1] + [last + "…"]
    elif len(lines) > 1:  # even lines, so no word is left alone on the last one
        lines = next((x for x in (wrap(s, k) for k in range(len(s) // n, width)) if len(x) <= len(lines)), lines)
    return [x if len(x) <= width else x[:width - 1] + "…" for x in lines]


def fit(s, room, most, least):
    """the biggest size that fits the room, and the text cut if even the least does not"""
    size = max(least, min(most, room / (WIDE * max(1, len(s)))))
    return round(size, 1), clip(s, int(room / (WIDE * size) + 1e-6))[0]


def magnitude(n):
    """0..1 for a GitHub star count, on a log scale that ends at 160k"""
    return min(1, math.log10((n or 0) + 1) / 5.2)


def sun(b, th, big=True):
    """a far star around the origin. Dark: a point of light with webb's spikes, cooler
    and redder when dim. Light: the faceted star of an engraved atlas."""
    if th["dark"]:
        tint = "#%02x%02x%02x" % tuple(int(v) for v in solar.ramp_at(HEAT, b))
        core, halo, ray = (2.6 + 6.4 * b, 26 + 62 * b, 14 + 50 * b) if big else (1.9 + 2.6 * b, 12 + 26 * b, 7 + 9 * b)
        gid = f"{'S' if big else 's'}{round(b * 1000)}"
        spikes = "".join(f'<use href="#{gid}r" transform="rotate({a}) scale({k},1)"/>' for a, k in
                         ((30, 1), (90, 1), (150, 1), (210, 1), (270, 1), (330, 1), (0, .5), (180, .5)))
        hot = hexmix(tint, "#ffffff", .8)
        return (f'<defs><radialGradient id="{gid}"><stop offset="0" stop-color="{tint}" stop-opacity=".95"/>'
                f'<stop offset=".14" stop-color="{tint}" stop-opacity=".5"/><stop offset=".4" stop-color="{tint}" '
                f'stop-opacity=".13"/><stop offset="1" stop-color="{tint}" stop-opacity="0"/></radialGradient>'
                f'<linearGradient id="{gid}l"><stop offset="0" stop-color="#fff"/><stop offset=".3" '
                f'stop-color="{tint}" stop-opacity=".8"/>'
                f'<stop offset="1" stop-color="{tint}" stop-opacity="0"/></linearGradient>'
                f'<radialGradient id="{gid}c"><stop offset=".6" stop-color="{hot}"/><stop offset="1" '
                f'stop-color="{hot}" stop-opacity="0"/></radialGradient>'
                f'<path id="{gid}r" d="M0,{-core * .2:.2f}L{ray:.1f},0L0,{core * .2:.2f}Z" fill="url(#{gid}l)"/></defs>'
                f'<circle r="{halo:.1f}" fill="url(#{gid})"/>{spikes}'
                f'<circle r="{core * 1.35:.1f}" fill="url(#{gid}c)"/>')
    R, ink = (12 + 24 * b if big else 6 + 9 * b), th["text"]
    at = lambda q, turn: f"{R * q * math.cos(turn * math.tau):.1f},{R * q * math.sin(turn * math.tau):.1f}"
    lit, dark = ["".join(f"M0,0L{at(.62 if k % 2 else 1, k / 8)}L{at(.3, k / 8 + side / 16)}Z" for k in range(8))
                 for side in (-1, 1)]
    glory = "".join(f"M{at(.66, k / 48)}L{at(.98 if k % 2 else .86, k / 48)}" for k in range(48 * big) if k % 6)
    return (f'<path d="{glory}" stroke="{ink}" stroke-width=".5" opacity=".6"/><g stroke="{ink}" stroke-width=".6" '
            f'stroke-linejoin="round"><path d="{lit}" fill="{th["bg1"]}"/><path d="{dark}" fill="{ink}"/></g>')


def system(x, y, n, b, th, seed):
    """the star with n bodies in orbit, the newest PR closest in. Each body is drawn
    twice, before and after the star, and only the copy on the right side is shown."""
    rnd, tilt, phi = random.Random(seed), solar.TILT, -9 if th["dark"] else 0
    n = min(n, 21)  # ponytail: three to a lane is all that reads, the badge has the real count
    lanes = min(n, 7)
    r0 = 32 + 16 * b
    step = min(15, (82 - r0) / max(1, lanes - 1))
    first, rings, back, front = rnd.uniform(0, 360), [], [], []
    for k in range(n):
        r = r0 + step * (k % lanes)
        T, a = 16 * (r / 30) ** 1.5, (first + 137.5 * k) % 360
        if k < lanes:
            rings.append(f'<circle r="{r:.1f}"/>')
        t = f'style="animation-duration:{T:.1f}s"'
        size = 3.6 if k < 2 else 2.7
        body = (f'<circle r="{size * 3:.1f}" fill="url(#lit)"/><circle r="{size}" fill="{th["merge"]}"/>'
                f'<circle cx="{-size * .3:.1f}" cy="{-size * .3:.1f}" r="{size * .4:.1f}" fill="#fff" opacity=".7"/>'
                if th["dark"] else
                f'<circle r="{size + .8:.1f}" fill="url(#wash)" stroke="{th["text"]}" stroke-width=".8"/>')
        tail = f'<use href="#tail" transform="scale({r:.1f})"/>' if th["dark"] else ""
        inner = (f'<g transform="rotate({a:.0f})"><g class="sp" {t}>{tail}<g transform="translate({r:.1f},0)">'
                 f'<g class="un" {t}><g transform="rotate({-a:.0f}) scale(1,{1 / tilt:.3f})">{body}'
                 f'</g></g></g></g></g>')
        if not th["dark"]:  # the orrery's brass arm, always under the star
            back.insert(0, f'<g transform="rotate({a:.0f})"><g class="sp" {t}><line x2="{r:.1f}" stroke="#a8834a" '
                           f'vector-effect="non-scaling-stroke" opacity=".85"/></g></g>')
        for cls, to, on in (("bk", back, a >= 180), ("fr", front, a < 180)):
            to.append(f'<g class="{cls}" opacity="{int(on)}" style="animation-duration:{T:.1f}s;'
                      f'animation-delay:-{a / 360 * T:.2f}s">{inner}</g>')
    flat = f'<g transform="scale(1,{tilt})">'
    if th["dark"]:
        ring = 'stroke="#8b949e" stroke-opacity=".32"'
        defs = (f'<linearGradient id="fade" gradientUnits="userSpaceOnUse" y1="-1" x2="1" y2="0">'
                f'<stop offset="0" stop-color="{th["merge"]}" stop-opacity="0"/>'
                f'<stop offset="1" stop-color="{th["merge"]}"/></linearGradient>'
                f'<path id="tail" d="M0,-1A1,1 0 0 1 1,0" fill="none" stroke="url(#fade)" '
                f'stroke-width="1.6" vector-effect="non-scaling-stroke"/><radialGradient id="lit">'
                f'<stop offset=".3" stop-color="{th["merge"]}" stop-opacity=".5"/>'
                f'<stop offset="1" stop-color="{th["merge"]}" stop-opacity="0"/></radialGradient>')
    else:
        ring = f'stroke="{th["text"]}" stroke-opacity=".45"'
        defs = (f'<radialGradient id="wash" cx=".4" cy=".35" r=".7"><stop offset="0" stop-color="#e9dcee"/>'
                f'<stop offset=".8" stop-color="{th["merge"]}"/></radialGradient>')
    return (f'<defs>{defs}</defs><g transform="translate({x},{y}) rotate({phi})">{flat}<g fill="none" {ring} '
            f'stroke-width=".9">{"".join(rings)}</g>{"".join(back)}</g>{sun(b, th)}{flat}{"".join(front)}</g></g>')


def diff(x, y, p, th):
    """number, date and size of one PR, with github's five little diffstat squares"""
    a, d = p.get("additions"), p.get("deletions")
    label = f"#{p['number']}  {date(p['merged_at'])}  "
    if a is None or d is None:
        return txt(x, y, label + "–", 12, th["muted"], th, extra=' xml:space="preserve"')
    plus, minus = f"+{fmt(a)}", f"−{fmt(d)}"
    part = lambda s, c: f'<tspan fill="{c}">{s}</tspan>'
    out = (f'<text x="{x}" y="{y}" font-family=\'{th["body"]}\' font-size="12" fill="{th["muted"]}" '
           f'xml:space="preserve">{label}{part(plus, th["add"])} {part(minus, th["rem"])}</text>')
    if not a + d:
        return out
    x += len(label + plus + minus) * 12 * WIDE + 16
    green = min(4, max(1, round(5 * a / (a + d)))) if a and d else 5 * bool(a)
    return out + "".join(f'<rect x="{x + 10 * i:.1f}" y="{y - 8.5}" width="8" height="8" '
                         f'fill="{th["add" if i < green else "rem"]}"/>' for i in range(5))


def repo_card(repo, info, th, side):
    """one well-known project: how big it is, how many PRs landed there, and the
    newest two in full, laid out like a row of github's own PR list"""
    h, prs, n = 252, info["prs"], len(info["prs"])
    owner, name = repo.split("/")
    b = magnitude(info["stars"]) ** 3  # cubed, so 114k and 36k do not look the same
    out = [frame(CARD, h, th, glow="#ab7df8"), stars(CARD, 112, repo, 34, th, keep=lambda x, y: x > 236),
           f'<clipPath id="card"><rect x="1" y="1" width="{CARD - 2}" height="{h - 2}" rx="{11 * th["dark"]}"/>'
           f'</clipPath><g clip-path="url(#card)">{system(320, 60, n, b, th, repo)}</g>']
    by = f"{owner} · {info['language']}" if info["language"] else owner
    out.append(txt(22, 31, clip(by, 27)[0], 12, th["muted"], th))
    size, name = fit(name, 210, 32, 16)
    out.append(title_txt(22, 64, name, size, th["text"], th))
    much, count = fmt(info["stars"]), f"{n} merged"
    out.append(f'<path d="{STAR}" transform="translate(30,87.5)" fill="{th["text"]}"/>'
               + txt(42, 94, much, 18, th["text"], th, 700))
    x, w = 42 + len(much) * 18 * WIDE + 12, len(count) * 12 * WIDE + 38
    if th["dark"]:
        out.append(f'<rect x="{x:.1f}" y="76" width="{w:.1f}" height="24" rx="12" fill="#8957e5"/>')
    else:
        out.append(f'<g fill="none" stroke="{th["merge"]}"><rect x="{x:.1f}" y="76" width="{w:.1f}" height="24" '
                   f'fill="{th["merge"]}" fill-opacity=".14"/>'
                   f'<rect x="{x + 2.5:.1f}" y="78.5" width="{w - 5:.1f}" height="19" stroke-width=".5"/></g>')
    tone = "#ffffff" if th["dark"] else th["merge"]
    out.append(merge_glyph(x + 17, 88.5, tone) + txt(x + 30, 92.2, count, 12, tone, th, 700))
    out.append(f'<line x1="22" x2="{CARD - 22}" y1="116" y2="116" stroke="{th["faint"]}" stroke-opacity=".7"/>')
    for k, p in enumerate(prs[:2]):
        y = 139 + k * 60
        out.append(merge_glyph(29, y - 4, th["merge"]))
        lines = clip(p["title"], 47, 2)
        out += [txt(44, y + 16 * i, s, 12, th["text"], th) for i, s in enumerate(lines)]
        y += 16 * len(lines) + 1.5
        out.append(diff(44, y, p, th))
    if n > 2:
        out.append(txt(CARD - 22, y, f"+{n - 2} more", 12, th["merge"], th, 700, anchor="end"))
    return half(h, "".join(out), side, f"{n} pull request{'s' * (n != 1)} merged into {repo}", CSS)


def zigzag(n, i, wide, rnd):
    """star i of up to 6: high, low, high. At a high star the line only leaves downwards
    and at a low one upwards, so a name above the high ones and below the low ones, each
    inside its own slot, meets neither the line nor another name."""
    low, step = i % 2, 816 / n
    slot = 816 / (n // 2 if low else (n + 1) // 2)
    left = 22 + slot * (i // 2)
    x = 22 + step * (i + .5 + rnd.uniform(-.2, .2))
    y = 134 - rnd.uniform(0, 10) if low else 88 + rnd.uniform(0, 10)
    return x, y, min(max(x, left + wide / 2), left + slot - wide / 2), y + 28 if low else y - 34, "middle"


def river(n, i, wide, rnd):
    """star i of more: down one column, up the next, names to the right. Where the line
    crosses to the next column it runs under a raised name, or over a lowered one."""
    sizes = [n // 3 + (c < n % 3) for c in range(3)]
    c, k = next((c, i - sum(sizes[:c])) for c in range(3) if i < sum(sizes[:c + 1]))
    up, last = c % 2, k == sizes[c] - 1
    t = k / (sizes[c] - 1)
    y = 64 + 56 * (sizes[0] - 1) * (1 - t if up else t) + (not last) * rnd.uniform(0, 6) * (1 if up else -1)
    x = 34 + 272 * c + rnd.uniform(0, max(0, min(28, 230 - wide)))
    return x, y, x + 21, y + ((16 if up else -24) if last and c < 2 else -2), "start"


def others_card(rows, th):
    """every other project on one full-width card, as a constellation. rows: [(repo, info)]"""
    n, w = len(rows), 860
    place, room = (zigzag, 816 / max(1, (n + 1) // 2) - 12) if n < 7 else (river, 230)
    h = 196 if n < 7 else 98 + 56 * ((n + 2) // 3 - 1)
    pts, suns, labels, boxes = [], [], [], [(0, 0, w, 40)]
    for i, (repo, info) in enumerate(rows):
        owner, name = repo.split("/")
        size, name = fit(name, room, 15, 12)
        tail = f"  ★ {fmt(info['stars'])}  " if info["stars"] else "  "
        count = f"{len(info['prs'])} merged"
        owner = clip(owner, max(6, int(room / (12 * WIDE)) - len(tail + count)))[0]
        wide = max(len(name) * size, len(owner + tail + count) * 12) * WIDE
        x, y, lx, ly, anchor = place(n, i, wide, random.Random(repo))
        pts.append((x, y))
        suns.append(f'<g transform="translate({x:.1f},{y:.1f})">{sun(magnitude(info["stars"]), th, big=False)}</g>')
        labels.append(title_txt(lx, ly, name, size, th["text"], th, anchor=anchor)
                      + f'<text x="{lx:.1f}" y="{ly + 16:.1f}" font-family=\'{th["body"]}\' font-size="12" '
                        f'fill="{th["muted"]}" text-anchor="{anchor}" xml:space="preserve">{escape(owner + tail)}'
                        f'<tspan fill="{th["merge"]}" font-weight="700">{count}</tspan></text>')
        a = lx - (wide / 2 if anchor == "middle" else 0)
        boxes.append((a - 8, ly - 18, a + wide + 8, ly + 26))
    line = ""
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):  # stop short of each star, as charts do
        gx, gy = [12 * d / math.hypot(bx - ax, by - ay) for d in (bx - ax, by - ay)]
        line += f"M{ax + gx:.1f},{ay + gy:.1f}L{bx - gx:.1f},{by - gy:.1f}"
    dark, run = th["dark"], "L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    edge = "" if dark else (  # the graduated border of a chart
        f'<g fill="none" stroke="{th["text"]}">'
        f'<rect x="6.5" y="6.5" width="{w - 13}" height="{h - 13}" stroke-width=".6"/>'
        f'<rect x="3.5" y="3.5" width="{w - 7}" height="{h - 7}" stroke-width="6" '
        f'stroke-dasharray=".7 9.3" opacity=".55"/>'
        + "".join(f'<rect x="{x}" y="{y}" width="6" height="6" fill="{th["text"]}"/>'
                  for x in (.5, w - 6.5) for y in (.5, h - 6.5))
        + "</g>")
    clear = lambda x, y: not any(a < x < c and b < y < d for a, b, c, d in boxes)
    body = (frame(w, h, th, glow="#ab7df8") + edge + stars(w, h, "others", 90, th, keep=clear)
            + txt(22, 32, f"also merged into {n} more", 13, th["muted"], th)
            + f'<g fill="none"><path d="{line}" stroke="{th["muted" if dark else "text"]}" '
              f'stroke-opacity="{.5 if dark else .7}" stroke-width="{1 if dark else .8}"/>'
              f'<path class="run" d="M{run}" stroke="{th["merge"]}" stroke-width="2" pathLength="100" '
              f'stroke-dasharray="5 200" stroke-dashoffset="5"/></g>' + "".join(suns + labels))
    return svg(w, h, body, "also merged into " + ", ".join(f"{r} ({len(i['prs'])})" for r, i in rows),
               ".run{animation:run 24s linear infinite}@keyframes run{to{stroke-dashoffset:-100}}")

"""Published packages, with live download counts. Each one is a launch: the
download curve is the flight path and the horizon is zero."""
import math
from datetime import date, timedelta
from itertools import takewhile

from solar import WASH
from ui import CARD, accent, frame, get, half, stars, title_txt, txt, wrap

H, GREEN, HOT = 204, "#3fb950", "#b4f1be"  # HOT is the bright end of the trail
X0, X1, Y0, Y1 = 22, 386, 94, 142  # the plot: first day, last day, the peak, zero
FOOT = 168  # where the command strip starts
REGISTRY = {"npm": "#cb3837", "pypi": "#3775a9", "aur": "#1793d1"}


def flight(series):
    """7-day average on a scale from zero -> (points, path). The curve
    passes through every day and is monotone between them, so it never overshoots."""
    avg = [sum(week) / len(week) for week in (series[max(0, i - 6):i + 1] for i in range(len(series)))]
    top, dx = max(avg) or 1, (X1 - X0) / max(len(avg) - 1, 1)
    pts = [(X0 + dx * i, Y1 - (Y1 - Y0) * v / top) for i, v in enumerate(avg)]
    rise = [b[1] - a[1] for a, b in zip(pts, pts[1:])]
    slope = [0] + [2 * a * b / (a + b) if a * b > 0 else 0 for a, b in zip(rise, rise[1:])] + [0]
    path = f"M{X0},{pts[0][1]:.1f}" + "".join(
        f"C{x + dx / 3:.1f},{y + slope[i] / 3:.1f} {u - dx / 3:.1f},{v - slope[i + 1] / 3:.1f} {u:.1f},{v:.1f}"
        for i, ((x, y), (u, v)) in enumerate(zip(pts, pts[1:])))
    return pts, path


def craft(pts, th):
    """a small rocket on the last day, pointed the way the curve is going, or resting on the ground at zero"""
    (ax, ay), (x, y) = pts[max(0, len(pts) - 3)], pts[-1]
    a = math.atan2(y - ay, x - ax) if y < Y1 - 1 else 0
    y = min(y, Y1 - 3.4 - 8 * abs(math.sin(a)))
    ink, hull, shade = ("none", "#f0f6fc", "#9198a1") if th["dark"] else (th["text"], th["bg1"], th["text"])
    return (f'<g transform="translate({x:.1f},{y:.1f}) rotate({math.degrees(a):.0f})" stroke="{ink}" stroke-width=".8" '
            f'stroke-linejoin="round"><path d="M-7,0l-3,-3.4h4l3,1zM-7,0l-3,3.4h4l3,-1z" fill="{shade}"/>'
            f'<path d="M-8,-2.2H2Q7,-1.8 10,0Q7,1.8 2,2.2H-8z" fill="{hull}"/>'
            f'<path d="M-8,.5H9Q6,1.9 2,2.2H-8z" fill="{shade}" stroke="none" opacity=".7"/></g>')


def ground(th):
    """the horizon, the ground under it, and the command strip at the foot of the card"""
    w, ink = CARD - 1, th["text"]
    if not th["dark"]:
        return (f'<rect x="1" y="{FOOT}" width="{w - 1}" height="{H - FOOT - 1}" fill="{th["code_bg"]}"/>'
                f'<path d="M1,{FOOT}H{w}M1,{FOOT + 2.5}H{w}" stroke="{ink}" stroke-width=".6" opacity=".7"/>')
    slab = lambda y, fill: (f'<path d="M1,{y}H{w}V{H - 12.5}a11.5,11.5 0 0 1 -11.5,11.5H12.5'
                            f'a11.5,11.5 0 0 1 -11.5,-11.5z" {fill}/>')
    return (f'<defs><radialGradient id="air" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="1" gradientTransform='
            f'"translate({CARD / 2},{Y1}) scale(260,58)"><stop offset="0" stop-color="{GREEN}" stop-opacity=".2"/>'
            f'<stop offset="1" stop-color="{GREEN}" stop-opacity="0"/></radialGradient>'
            f'<linearGradient id="limb"><stop offset="0" stop-color="{GREEN}" stop-opacity=".15"/>'
            f'<stop offset=".5" stop-color="{HOT}" stop-opacity=".75"/>'
            f'<stop offset="1" stop-color="{GREEN}" stop-opacity=".15"/></linearGradient></defs>'
            f'<rect x="1" y="{Y1 - 58}" width="{w - 1}" height="58" fill="url(#air)"/>'  # airglow, which is green
            + slab(Y1, 'fill="#010409" opacity=".6"') + slab(FOOT, 'fill="#151b23"')
            + f'<path d="M1,{FOOT}H{w}" stroke="#3d444d" stroke-opacity=".8"/>'
            f'<rect x="1" y="{Y1 - .5}" width="{w - 1}" height="1" fill="url(#limb)"/>')


def trajectory(pts, path, lang, th):
    """the curve over its scale: one ordinate a day, one graduation a week, counted back from the last day"""
    ink, area, weeks = th["text"], f"{path}L{X1},{Y1}H{X0}z", [x for x, _ in pts[::-1][::7]]
    defs = f'<path id="p" d="{path}" pathLength="1" fill="none" stroke-linejoin="round" stroke-linecap="round"/>'
    if th["dark"]:
        ticks = "".join(f"M{x:.1f},{Y1 + 3}v3" for x in weeks)
        return (f'<defs>{defs}<linearGradient id="trail" gradientUnits="userSpaceOnUse" x1="{X0}" x2="{X1}">'
                f'<stop offset="0" stop-color="{GREEN}" stop-opacity=".35"/><stop offset=".7" stop-color="{GREEN}"/>'
                f'<stop offset="1" stop-color="{HOT}"/></linearGradient><linearGradient id="fill" x2="0" y2="1">'
                f'<stop offset="0" stop-color="{GREEN}" stop-opacity=".28"/>'
                f'<stop offset="1" stop-color="{GREEN}" stop-opacity=".04"/></linearGradient></defs>'
                f'<path d="{area}" fill="url(#fill)"/><path d="{ticks}" stroke="{th["muted"]}" opacity=".6"/>'
                f'<use href="#p" stroke="url(#trail)" stroke-width="1.8"/>'
                f'<use href="#p" class="ping" stroke="{ink}" stroke-width="2.4"/>')
    days = "".join(f"M{x:.1f},{y:.1f}V{Y1}" for x, y in pts if y < Y1 - 1)
    bars = "".join(f"M{b:.1f},{Y1}H{a:.1f}v3.5H{b:.1f}z" for a, b in zip(weeks[::2], weeks[1::2]))
    return (f'<defs>{defs}</defs><path d="{area}" fill="{WASH.get(lang, "#99938a")}" opacity=".45"/>'
            f'<path d="{days}" stroke="{ink}" stroke-width=".5" opacity=".5"/>'
            f'<path d="M{X0},{Y1}H{X1}v3.5H{X0}z" fill="{th["bg1"]}" stroke="{ink}" stroke-width=".7"/>'
            f'<path d="{bars}" fill="{ink}"/><use href="#p" stroke="{ink}" stroke-width="1.2"/>'
            f'<use href="#p" class="ping" stroke="{accent(lang, th)}" stroke-width="4.5"/>')


def package(p, st, th, side):
    dark, ink, mut = th["dark"], th["text"], th["muted"]
    series, total = st.get("series") or [], st.get("total")
    small = lambda x, y, s, anchor="start": txt(x, y, s, 12 if dark else 13, mut, th, font=th["title"], anchor=anchor,
                                                extra=f' font-style="{th["italic"]}"')
    pts, path = flight(series) if len(series) > 1 else ([(X0, Y1), (X1, Y1)], "")  # one day is not a line
    seen = []

    def clear(x, y):
        """above the curve, off the words, away from the craft, and never two stars together"""
        sky = pts[min(len(pts) - 1, max(0, round((x - X0) / (X1 - X0) * (len(pts) - 1))))][1] - 16
        if (y > sky or 20 < y < 72 or not 14 < x < X1 - 14
                or any(math.dist((x, y), s) < 26 for s in seen)):
            return False
        seen.append((x, y))
        return True

    out = [frame(CARD, H, th), stars(CARD, Y1, p["name"], 90, th, clear), ground(th)]
    if path:
        out.append(trajectory(pts, path, p["lang"], th))
        if series[0] == 0 and any(series) and total == f"{sum(series):,}":  # no older downloads: it launched here
            x = pts[len(list(takewhile(lambda n: n == 0, series))) - 1][0] - 7
            out.append(f'<path d="M{x:.1f},{Y1}v-15h5.5m-2.5,0V{Y1}m-3,-1l3,-4l-3,-4l3,-4" fill="none" stroke="{mut}" '
                       f'stroke-width=".9"/>')
        out.append(craft(pts, th))
    else:
        out.append(f'<path d="M{X0},{Y1 - 8}H{X1}" stroke="{mut}" stroke-dasharray="2 5" opacity=".6"/>'
                   + ("" if dark else f'<path d="M{X0},{Y1}H{X1}" stroke="{ink}" stroke-width=".7"/>'))
    out.append(small(X0, Y1 + 18.5, f"last {len(series)} days, 7-day average" if path else "no flight data"))
    out.append(small(400, Y1 + 18.5, f"v{st['version']}" if st.get("version") else "—", "end"))

    note, *more = wrap(p["note"], 39)
    out.append(title_txt(22, 42, p["name"], 21, ink, th) + txt(22, 62, note + ("…" if more else ""), 12, mut, th))
    out.append(txt(400, 42, total or "—", 24, ink, th, 600, font=th["title"], anchor="end"))
    out.append(small(400, 62, "downloads", "end"))

    x, y, code = 400, (FOOT + H) / 2 + 5, ink if dark else th["code"]
    out.append(txt(22, y, "$", 15, GREEN if dark else th["key"], th, 700) + txt(38, y, p["install"], 15, code, th, 600))
    for tag in reversed(p["registries"]):
        out.append(txt(x, y - .5, tag, 12, mut if dark else code, th, anchor="end"))
        x -= len(tag) * 7.2 + 8
        out.append(f'<circle cx="{x:.1f}" cy="{y - 4.5}" r="3.2" fill="{REGISTRY.get(tag, mut)}"/>' if dark else
                   f'<path d="M{x - 3:.1f},{FOOT + 2.5}V{H - 1}" stroke="{ink}" stroke-width=".6" opacity=".7"/>')
        x -= 14
    # a signal runs up the flight path, a short streak on dark and a bead on light. it rests off the path
    css = (f".ping{{stroke-dasharray:{.02 if dark else .001} 2;stroke-dashoffset:.1;animation:ping 11s "
           f"-{len(p['name']) % 11}s linear infinite}}@keyframes ping{{60%,to{{stroke-dashoffset:-1.1}}}}")
    said = f"{p['name']}: {p['note']}. {total or 'unknown'} downloads. install with {p['install']}"
    return half(H, "".join(out), side, said, css)


def package_stats(p):
    st = {}
    if p.get("npm"):
        end = date.today()
        d = get(f"https://api.npmjs.org/downloads/range/{end - timedelta(days=540)}:{end}/{p['npm']}")
        if d and d.get("downloads"):
            days = [x["downloads"] for x in d["downloads"]]
            st["total"] = f"{sum(days):,}"
            st["series"] = days[-90:]
        v = get(f"https://registry.npmjs.org/{p['npm']}/latest")
        st["version"] = v and v.get("version")
    if p.get("pypi"):
        d = get(f"https://img.shields.io/pepy/dt/{p['pypi']}.json")
        v = d and d.get("value")
        st["total"] = v if v and any(c.isdigit() for c in v) else None  # shields says "rate limited" with a 200
        d = get(f"https://pypistats.org/api/packages/{p['pypi']}/overall?mirrors=false")
        if d and d.get("data"):
            rows = sorted((r["date"], r["downloads"]) for r in d["data"] if r["category"] == "without_mirrors")
            st["series"] = [n for _, n in rows][-90:]
        v = get(f"https://pypi.org/pypi/{p['pypi']}/json")
        st["version"] = v and v["info"]["version"]
    return st

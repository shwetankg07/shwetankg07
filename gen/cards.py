#!/usr/bin/env python3
"""Draw the README's cards: the terminal, packages, merged PRs, projects,
section headings, the solar system's key and the footer links. Each gets a
dark SVG (space, to match the solar system) and a light one (engraved
parchment, to match the orrery), written to dist/.

What's shown lives in cards.json, how it looks in one module per section. Live numbers (downloads, stars, last push,
PR sizes, the AUR version) are fetched on every run so the Action keeps them
current. A source that fails draws a dash instead of taking the card down.

    python3 gen/cards.py                       # write dist/*.svg
    python3 gen/cards.py --readme > README.md  # the page itself, after editing cards.json
"""
import json
import os
import sys
from xml.dom.minidom import parseString

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merged  # noqa: E402
import solar  # noqa: E402
from chrome import heading, key, pill  # noqa: E402
from packages import package, package_stats  # noqa: E402
from projects import featured, project  # noqa: E402
from terminal import terminal  # noqa: E402
from ui import DARK, LIGHT, USER, get, grid, pic, sides, slug  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LINKS = [("site", "shwetank.is-a.dev", "↗", "https://shwetank.is-a.dev"),
         ("linkedin", "linkedin", "↗", "https://www.linkedin.com/in/shwetankg07"),
         ("mail", "shwetankg07@gmail.com", "✉", "mailto:shwetankg07@gmail.com")]
HEADINGS = ["merged upstream", "shipped", "~/work"]


def load(name):
    with open(os.path.join(HERE, name)) as f:
        return json.load(f)


def collect():
    """everything the cards need from the network"""
    cfg = load("cards.json")
    aur = get("https://aur.archlinux.org/rpc/v5/info?arg[]=shwetank")
    return {
        "repos": solar.fetch(USER),
        "version": aur and aur.get("results") and aur["results"][0]["Version"],
        "packages": {p["name"]: package_stats(p) for p in cfg["packages"]},
        "merged": merged.fetch(cfg["merged"]),
    }


def draw(data):
    """{file stem: svg}"""
    cfg = load("cards.json")
    sol = {p["repo"]: p for p in load("solar.json")["planets"]}
    up = data["merged"]
    counts = {"merged upstream": sum(len(r["prs"]) for r in up.values()), "shipped": len(cfg["packages"]),
              "~/work": len(cfg["projects"])}

    def meta(repo):
        s = sol.get(repo, {})
        moons = s.get("moons", 0)
        return {**data["repos"].get(repo, {}), "ring": s.get("ring"), "moons": len(moons) if isinstance(moons, list) else moons}

    files = {}
    for name, th in (("dark", DARK), ("light", LIGHT)):
        files[f"terminal-{name}"] = terminal(th, data["version"])
        files[f"key-{name}"] = key(th)
        for i, text in enumerate(HEADINGS, 1):
            files[f"h-{slug(text)}-{name}"] = heading(text, i, th, counts[text])
        for repo, side in sides(cfg["merged"]["featured"]):
            files[f"up-{slug(repo)}-{name}"] = merged.repo_card(repo, up[repo], th, side)
        files[f"up-others-{name}"] = merged.others_card([(r, up[r]) for r in cfg["merged"]["others"]], th)
        for p, side in sides(cfg["packages"]):
            files[f"pkg-{slug(p['name'])}-{name}"] = package(p, data["packages"][p["name"]], th, side)
        first, *rest = cfg["projects"]
        files[f"proj-{slug(first['repo'])}-{name}"] = featured(first, meta(first["repo"]), th)
        for p, side in sides(rest):
            files[f"proj-{slug(p['repo'])}-{name}"] = project(p, meta(p["repo"]), th, side)
        for stem, label, glyph, _ in LINKS:
            files[f"link-{stem}-{name}"] = pill(label, glyph, th)
    return files


def readme():
    cfg = load("cards.json")
    gh = f"https://github.com/{USER}/"
    half = 'width="50%"'
    proj = lambda p, size: pic(f"proj-{slug(p['repo'])}", f"{p['repo']}: {p['note']}", size, p.get("href") or gh + p["repo"])
    h = lambda t: pic(f"h-{slug(t)}", t)
    first, *rest = cfg["projects"]
    others = ", ".join(cfg["merged"]["others"])
    return "\n\n".join([
        "<!-- written by gen/cards.py --readme, edit gen/cards.json instead -->",
        "<p>\n" + pic("solar", "shwetank's public repos drawn as an animated solar system",
                      href=f"https://{USER}.github.io/{USER}/solar-dark.svg") + "\n</p>",
        pic("key", "key: the sun is me, planets are public repos sized by code and coloured by language, "
                   "newer ones orbit closer, rings are published packages, moons are sub-projects and merged "
                   "PRs, comets were pushed today, the probe is a daily bot"),
        '''<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/blank.svg">
    <img alt="" src="assets/light-mode.svg">
  </picture>
</p>''',
        pic("terminal", "$ pacman -Qi shwetank. builds products end to end, from the postgres schema to "
                        "the pixel. try npx shwetank, curl shwetank.is-a.dev or yay -S shwetank"),
        h("merged upstream"),
        grid([pic(f"up-{slug(r)}", f"pull requests merged into {r}", half, merged.href(r)) for r in cfg["merged"]["featured"]]
             + [pic("up-others", f"also merged into {others}",
                    href=f"https://github.com/search?q=is%3Apr+is%3Amerged+author%3A{USER}&amp;type=pullrequests")]),
        h("shipped"),
        grid([pic(f"pkg-{slug(p['name'])}", f"{p['name']}: {p['note']}", half, p["href"]) for p in cfg["packages"]]),
        h("~/work"),
        proj(first, 'width="100%"'),
        grid([proj(p, half) for p in rest]),
        '<p align="center">\n' + "\n".join(pic(f"link-{stem}", label, 'height="40"', url)
                                          for stem, label, _, url in LINKS) + "\n</p>",
    ]) + "\n"


if __name__ == "__main__":
    if "--readme" in sys.argv:
        print(readme(), end="")
    else:
        files = draw(collect())
        for body in files.values():
            parseString(body)  # a broken picture stops the run here, and the last good ones stay up
        os.makedirs(solar.OUT, exist_ok=True)
        for stem, body in files.items():
            with open(os.path.join(solar.OUT, stem + ".svg"), "w") as f:
                f.write(body)
        print(f"{len(files)} cards written")

#!/usr/bin/env python3
"""Draws the contribution heatmap as the pixel-art hotel at night (animated SVG, no JS).

Usage: GH_TOKEN=... python3 scripts/heatmap.py            (writes assets/hotel-heatmap*.svg)
       python3 scripts/heatmap.py --data calendar.json     (offline, saved GraphQL response)
"""
import argparse, datetime as dt, json, os, pathlib, urllib.request

USER = "Lobbyboya"
QUERY = """{user(login:"%s"){contributionsCollection{contributionCalendar{totalContributions
weeks{contributionDays{date contributionCount contributionLevel}}}}}}""" % USER

PINK, GOLD, LILAC, LIME, WHITE = "#ff91ce", "#ffca7b", "#b49afa", "#c2ffa4", "#fff6f7"
INK, PANEL, WALL, TRIM, PURPLE, BERRY = "#1b132f", "#221938", "#4b3585", "#34265a", "#7a55b8", "#b8478a"
OFF = INK
LEVEL = {"NONE": OFF, "FIRST_QUARTILE": PURPLE, "SECOND_QUARTILE": BERRY,
         "THIRD_QUARTILE": PINK, "FOURTH_QUARTILE": GOLD}

# 5x7 pixel font, same letterforms as the other profile cards
F = {k: v.split("/") for k, v in {
 "A": ".###./#...#/#...#/#####/#...#/#...#/#...#", "B": "####./#...#/#...#/####./#...#/#...#/####.",
 "C": "####/#.../#.../#.../#.../#.../####",        "D": "####./#...#/#...#/#...#/#...#/#...#/####.",
 "E": "####/#.../#.../###./#.../#.../####",        "F": "####/#.../#.../###./#.../#.../#...",
 "G": "####./#..../#..../#.###/#...#/#...#/#####",  "H": "#...#/#...#/#...#/#####/#...#/#...#/#...#",
 "I": "###/.#./.#./.#./.#./.#./###",               "J": "..##/...#/...#/...#/...#/#..#/####",
 "K": "#..#/#..#/#.#./##../#.#./#..#/#..#",        "L": "#.../#.../#.../#.../#.../#.../####",
 "M": "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",  "N": "#...#/##..#/##..#/#.#.#/#..##/#..##/#...#",
 "O": ".###./#...#/#...#/#...#/#...#/#...#/.###.",  "P": "####./#...#/#...#/####./#..../#..../#....",
 "Q": ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",  "R": "####./#...#/#...#/####./#.#../#..#./#...#",
 "S": "####/#.../#.../###./...#/...#/####",        "T": "#####/..#../..#../..#../..#../..#../..#..",
 "U": "#...#/#...#/#...#/#...#/#...#/#...#/.###.",  "V": "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
 "W": "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",  "Y": "#...#/#...#/.#.#./..#../..#../..#../..#..",
 "X": "#...#/#...#/.#.#./..#../.#.#./#...#/#...#",  "Z": "####/...#/..#./.#../#.../#.../####",
 "0": "####/#..#/#..#/#..#/#..#/#..#/####",        "1": ".#./##./.#./.#./.#./.#./###",
 "2": "####/...#/...#/####/#.../#.../####",        "3": "####/...#/...#/.###/...#/...#/####",
 "4": "#..#/#..#/#..#/####/...#/...#/...#",        "5": "####/#.../#.../####/...#/...#/####",
 "6": "####/#.../#.../####/#..#/#..#/####",        "7": "####/...#/...#/..#./.#../.#../.#..",
 "8": "####/#..#/#..#/####/#..#/#..#/####",        "9": "####/#..#/#..#/####/...#/...#/####",
 " ": "../../../../../../..",                      "·": "../../../##/##/../..",
}.items()}


def rect(x, y, w, h, fill, extra=""):
    return f'<path fill="{fill}"{extra} d="M{x} {y}h{w}v{h}h-{w}z"/>'


def width(s, bold=False):
    return sum(len(F[c][0]) + 1 + bold for c in s) - 1


def text(x, y, s, fill, bold=False):
    d = ""
    for c in s:
        for j, row in enumerate(F[c]):
            for i, p in enumerate(row):
                if p == "#":
                    d += f"M{x+i} {y+j}h{1+bold}v1h-{1+bold}z"
        x += len(F[c][0]) + 1 + bold
    return f'<path fill="{fill}" d="{d}"/>'


def frame(w, h, color):
    return (rect(2, 1, w-4, h-2, PANEL) + rect(1, 2, w-2, h-4, PANEL)
            + rect(2, 0, w-4, 1, color) + rect(2, h-1, w-4, 1, color)
            + rect(0, 2, 1, h-4, color) + rect(w-1, 2, 1, h-4, color)
            + "".join(rect(x, y, 1, 1, color) for x in (1, w-2) for y in (1, h-2))
            + rect(2, 1, w-4, 1, INK) + rect(2, h-2, w-4, 1, INK)
            + rect(1, 2, 1, h-4, INK) + rect(w-2, 2, 1, h-4, INK))


def star(x, y, color, delay=0):
    return (f'<g class="t" style="animation-delay:-{delay}s">'
            + rect(x+1, y, 1, 3, color) + rect(x, y+1, 3, 1, color) + "</g>")


def wall(x, y, w, h):
    return (rect(x, y, w, h, WALL)
            + "".join(rect(i, y, 1, h, TRIM) for i in range(x+7, x+w, 12))
            + rect(x, y, w, 1, LILAC) + rect(x, y+h-1, w, 1, INK))


def windows(weeks, first, total_weeks, x0, y0, size, best):
    """One block of the facade. Row 0 is Sunday; `first` is the block's week offset."""
    pitch, out = size + 1, ""
    for n, week in enumerate(weeks):
        x = x0 + n * pitch
        cover = ""
        for day in week["contributionDays"]:
            row = dt.date.fromisoformat(day["date"]).isoweekday() % 7
            y = y0 + row * pitch
            color = LEVEL[day["contributionLevel"]]
            out += rect(x, y, size, size, color)
            if color != OFF:
                out += rect(x, y, 1, 1, WHITE, ' opacity=".45"')
                cover += f"M{x} {y}h{size}v{size}h-{size}z"
            if day["date"] == best:
                out_best = (x, y)
                out += f'<path class="t" fill="{WHITE}" d="M{x+1} {y+1}h{size-2}v{size-2}h-{size-2}z"/>'
        if cover:  # dark shutter that lifts when the sweep reaches this week
            out += f'<path class="c w{first+n}" fill="{OFF}" d="{cover}"/>'
    return out


def style(n):
    # Sweep takes 4s of a 12s loop; without animation every window is simply lit.
    css = "".join(f".w{i}{{animation-name:w{i}}}@keyframes w{i}{{0%{{opacity:1}}"
                  f"{3 + i * 32 / n:.2f}%,100%{{opacity:0}}}}" for i in range(n))
    return ("<style>.c{opacity:0}@media (prefers-reduced-motion:no-preference){"
            ".c{animation:12s steps(1) infinite}" + css +
            ".t{animation:t 2.4s steps(1) infinite}@keyframes t{0%,100%{opacity:1}50%{opacity:.25}}}"
            "</style>")


def svg(w, h, n, label, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w*3}" '
            f'height="{h*3}" shape-rendering="crispEdges" role="img" aria-label="{label}">'
            f"<title>{label}</title>{style(n)}{body}</svg>\n")


def legend(x, y):
    out = text(x, y, "QUIET", LILAC)
    x += width("QUIET") + 4
    for color in LEVEL.values():
        out += rect(x, y+1, 5, 5, color)
        x += 6
    return out + text(x+3, y, "BUSY", LILAC)


def month_labels(weeks, x0, y, pitch):
    out, last_x, prev = "", -99, None
    for n, week in enumerate(weeks):
        d = dt.date.fromisoformat(week["contributionDays"][0]["date"])
        x = x0 + n * pitch
        nxt = weeks[n+2]["contributionDays"][0]["date"] if n+2 < len(weeks) else None
        cramped = prev is None and nxt and int(nxt[5:7]) != d.month
        name = d.strftime("%b").upper()
        if d.month != prev and not cramped and x - last_x >= 18 and x + width(name) <= x0 + len(weeks)*pitch:
            out += text(x, y, name, LILAC)
            last_x = x
        prev = d.month
    return out


def build(calendar):
    weeks, total = calendar["weeks"], calendar["totalContributions"]
    days = [d for w in weeks for d in w["contributionDays"]]
    top = max(days, key=lambda d: d["contributionCount"])
    best = top["date"] if top["contributionCount"] else None
    active = sum(1 for d in days if d["contributionCount"])
    n = len(weeks)
    title, count = "NIGHT SHIFT", f"{total} CONTRIBUTIONS"
    peak = f'BEST NIGHT · {top["contributionCount"]}'
    label = (f"Night Shift: pixel-art hotel facade where each window is one day. "
             f"{count.lower()} in the last year, on {active} days.")

    # desktop: one facade, 53 weeks x 7 floors
    w, h = 282, 90
    body = frame(w, h, GOLD)
    body += text(8, 7, title, PINK, bold=True) + text(8, 17, "ONE WINDOW PER DAY · LAST 12 MONTHS", WHITE)
    body += text(w-8-width(count, True), 7, count, LIME, bold=True)
    body += text(w-8-width(peak), 17, peak, GOLD)
    body += star(8 + width(title, True) + 5, 8, LIME) + star(8 + width(title, True) + 13, 6, PINK, 1.2)
    body += wall(3, 27, w-6, 48)
    x0, y0 = 12, 38
    body += month_labels(weeks, x0, 29, 5)
    body += "".join(text(5, y0 + r*5 - 1, c, LILAC) for r, c in ((1, "M"), (5, "F")))
    body += windows(weeks, 0, n, x0, y0, 4, best)
    body += legend(8, 79) + text(w-8-width(f"{active} NIGHTS WITH LIGHTS ON"), 79, f"{active} NIGHTS WITH LIGHTS ON", WHITE)
    desktop = svg(w, h, n, label, body)

    # mobile: same year stacked in three blocks of bigger windows
    w, per = 138, 18
    blocks = [weeks[i:i+per] for i in range(0, n, per)]
    h = 38 + len(blocks)*61 + 25
    body = frame(w, h, GOLD)
    body += text(8, 7, title, PINK, bold=True) + text(8, 17, count, LIME) + text(8, 26, peak, GOLD)
    body += star(w-16, 8, LIME) + star(w-10, 17, PINK, 1.2)
    for i, block in enumerate(blocks):
        y = 36 + i*61
        body += wall(3, y, w-6, 60) + month_labels(block, 6, y+2, 7)
        body += windows(block, i*per, n, 6, y+10, 6, best)
    y = 36 + len(blocks)*61 + 3
    body += legend(8, y) + text(8, y+11, f"{active} NIGHTS WITH LIGHTS ON", WHITE)
    mobile = svg(w, h, n, label, body)
    return desktop, mobile


def fetch():
    token = os.environ.get("GH_TOKEN") or os.environ["GITHUB_TOKEN"]
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": QUERY}).encode(),
                                 {"Authorization": f"bearer {token}", "User-Agent": "heatmap"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data")
    args = ap.parse_args()
    data = json.loads(pathlib.Path(args.data).read_text()) if args.data else fetch()
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    out = pathlib.Path(__file__).resolve().parent.parent / "assets"
    for name, content in zip(("hotel-heatmap.svg", "hotel-heatmap-mobile.svg"), build(cal)):
        (out / name).write_text(content)

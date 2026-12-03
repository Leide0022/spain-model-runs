"""The "Who sets the price" table of the Market > Price tab, and the same by hour of the day, for figures.html.

Reads runs/<RUN>/data.js (the model's price and price setter) and reference/price_setter_2024.js (OMIE's price setter
from the unit bids) and writes reference/setter_figure.js: per period and type, the share of hours in which the type sets
the day-ahead price and the mean price in those hours. Types below 1 % of the hours on both sides are left out.

Usage: python tools/build_setter_figure.py [run id]
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = sys.argv[1] if len(sys.argv) > 1 else "2024-final-active"
PERIODS = [("novdec", "2024-11-01", "2024-12-31"), ("ida", "2024-06-14", "2024-12-31"), ("year", "2024-01-01", "2024-12-31")]

# the chart by hour of the day: fewer, joined types (stacked in this order; all others: "Other")
CHART = ["Reservoir hydro", "Pumped storage", "Imports", "Demand bids", "Gas (CCGT)", "Wind and solar", "Other"]
JOIN = {"Hydro (water value)": 0, "Pumped storage, generating": 1, "Pumped storage, pumping": 1, "CCGT": 4, "Imports": 2,
        "Demand bid": 3, "Wind": 5, "Solar, run-of-river": 5, "Wind, solar, run-of-river": 5}


def load(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        t = f.read()
    return json.JSONDecoder().raw_decode(t[t.index("{"):])[0]


run, real = load(f"runs/{RUN}/data.js"), load("reference/price_setter_2024.js")
R = (real.get("stages") or {}).get("DA") or real
day_r = {d: i for i, d in enumerate(real["days"])}
out = {}
for key, a, b in PERIODS:
    v = {"m": {}, "r": {}}                        # type -> prices in the hours it sets
    H = {s: [[0] * len(CHART) for _ in range(24)] for s in "mr"}   # hour of day -> hours set per joined type
    P = {s: [[0, 0.0] for _ in range(24)] for s in "mr"}           # hour of day -> count, sum of prices
    for i, day in enumerate(run["days"]):
        if not a <= day <= b:
            continue
        for h in range(24):
            k = i * 24 + h
            for side, g, names, price in (
                ("m", run["setter"]["stages"]["DA"]["group"][k], run["setter"]["groups"], run["price"]["DA"][k]),
                ("r", R["group"][day_r[day] * 24 + h], real["groups"], run["real_price"][k]),
            ):
                if g is not None and g >= 0 and price is not None:
                    v[side].setdefault(names[g], []).append(price)
                    H[side][h][JOIN.get(names[g], len(CHART) - 1)] += 1
                    P[side][h][0] += 1
                    P[side][h][1] += price
    n = {s: sum(map(len, v[s].values())) for s in v}
    rows = []
    for name in set(v["m"]) | set(v["r"]):
        row = {"name": name}
        for s in "mr":
            p = v[s].get(name, [])
            row["share_" + s] = round(100 * len(p) / n[s], 1)
            row["price_" + s] = round(sum(p) / len(p), 1) if p else None
        rows.append(row)
    rows = [r for r in rows if max(r["share_m"], r["share_r"]) >= 1]
    rows.sort(key=lambda r: -(r["share_m"] + r["share_r"]))
    out[key] = {"from": a, "to": b, "rows": rows,
                "share": {s: [[round(100 * x / sum(q), 1) for x in q] for q in H[s]] for s in "mr"},
                "price": {s: [round(q[1] / q[0], 1) for q in P[s]] for s in "mr"}}

with open(os.path.join(ROOT, "reference", "setter_figure.js"), "w", encoding="utf-8", newline="\n") as f:
    f.write("// Written by tools/build_setter_figure.py: who sets the day-ahead price, model and OMIE, for figures.html.\n")
    f.write("window.SETTER_FIGURE = " + json.dumps({"run": RUN, "chart": CHART, "periods": out}) + ";\n")
for r in out["year"]["rows"]:
    print("%-28s %5.1f %5.1f  %6s %6s" % (r["name"], r["share_m"], r["share_r"], r["price_m"], r["price_r"]))

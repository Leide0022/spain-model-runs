"""Build reference/grid_figure.js and reference/generators_figure.js for the Figures page (figures.html):
the model's transmission grid, and generator capacity per node for 2024 and the two 2035 scenarios.

Reads the grid (corridors: lines, transformers, border lines with map positions) from one published
run package, by default the newest 2024 main run. All 2024 runs share this grid; the REE-way runs add
one 400 kV line and one 220 kV border line to the older ones.

    python tools/build_grid_figure.py [--run 2024-ree-active-rules]

Also writes reference/latin_modern.js once (the report's body font, Latin Modern Roman, GUST font
licence) so the figures use the same type as the report, when given --font <html or css with the
@font-face data URIs>.
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_pkg(run):
    p = os.path.join(HERE, "runs", run, "data.js")
    s = open(p, encoding="utf8").read()
    return json.loads(s[s.index("(") + 1:s.rindex(")")])


def manifest_entry(run):
    s = open(os.path.join(HERE, "runs", "manifest.js"), encoding="utf8").read()
    m = json.loads(s[s.index("["):s.rindex("]") + 1])
    return next((e for e in m if e["id"] == run), {})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="2024-ree-active-rules")
    ap.add_argument("--trinity", default="2035-trinity-p3-active", help="2035 Trinity run for the generator map")
    ap.add_argument("--necp", default="2035-necp-p3-active", help="2035 NECP Essentials run for the generator map")
    ap.add_argument("--font",help="file holding the Latin Modern @font-face rules (base64 OTF)")
    a = ap.parse_args()

    pkg, info = load_pkg(a.run), manifest_entry(a.run)
    g = pkg["grid"]
    keep = ("names", "kv", "km", "a", "b", "ab", "cls", "t", "lim")
    out = {
        "run": a.run,
        "run_name": info.get("name", a.run),
        "commit": (info.get("info") or {}).get("commit", ""),
        "branch": (info.get("info") or {}).get("branch", ""),
        "frame": g["frame"],
        "corridors": [{k: c.get(k) for k in keep} for c in g["corridors"]],
    }
    dst = os.path.join(HERE, "reference", "grid_figure.js")
    with open(dst, "w", encoding="utf8", newline="\n") as f:
        f.write("// Written by tools/build_grid_figure.py: the model's grid for figures.html.\n")
        f.write("window.GRID_FIGURE = " + json.dumps(out, separators=(",", ":"), ensure_ascii=False) + ";\n")
    print(f"{dst}: {len(out['corridors'])} corridors from {a.run} ({out['commit']})")

    # generators per grid node and technology (the run package's plant groups), for the generator maps
    gens = {}
    for key, run in (("y2024", a.run), ("trinity", a.trinity), ("necp", a.necp)):
        p, e = load_pkg(run), manifest_entry(run)
        gens[key] = {
            "run": run, "run_name": e.get("name", run), "commit": (e.get("info") or {}).get("commit", ""),
            "groups": [{k: g.get(k) for k in ("bus", "f", "x", "y", "cap", "n", "tech")} for g in p["plants"]["groups"]],
        }
    dst = os.path.join(HERE, "reference", "generators_figure.js")
    with open(dst, "w", encoding="utf8", newline="\n") as f:
        f.write("// Written by tools/build_grid_figure.py: generator capacity per grid node and technology for figures.html.\n")
        f.write("window.GEN_FIGURE = " + json.dumps(gens, separators=(",", ":"), ensure_ascii=False) + ";\n")
    print(f"{dst}: " + ", ".join(f"{k} {len(v['groups'])} groups ({v['run']})" for k, v in gens.items()))

    if a.font:
        s = open(a.font, encoding="utf8").read()
        faces = {}
        for m in re.finditer(r"@font-face\s*\{([^}]*)\}", s):
            body = m.group(1)
            if "Latin Modern Roman" not in body:
                continue
            b64 = re.search(r"base64,([A-Za-z0-9+/=]+)", body).group(1)
            w = re.search(r"font-weight:\s*(\d+)", body).group(1)
            it = "italic" in (re.search(r"font-style:\s*(\w+)", body) or [None, ""])[1]
            faces[("italic" if it else "bold" if w == "700" else "regular")] = b64
        if not faces:
            sys.exit("no Latin Modern Roman @font-face found")
        dst = os.path.join(HERE, "reference", "latin_modern.js")
        with open(dst, "w", encoding="utf8", newline="\n") as f:
            f.write("// Latin Modern Roman (OTF, base64), the report's body font. (c) B. Jackowski and J. M. Nowacki,\n")
            f.write("// GUST Font License. Written by tools/build_grid_figure.py --font.\n")
            f.write("window.LM_FONTS = " + json.dumps(faces) + ";\n")
        print(f"{dst}: {', '.join(faces)}")


if __name__ == "__main__":
    main()

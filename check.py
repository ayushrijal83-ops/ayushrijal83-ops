"""Verify the built profile against the makeover checklist. Exits non-zero on failure.

    python check.py [out_dir]
"""
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402  (for ME, top_repos, repo_desc)

NS = "{http://www.w3.org/2000/svg}"
ALLOWED_URLS = {"http://www.w3.org/2000/svg"}
fails = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


data = json.load(open(os.path.join(OUT, "data.json") if os.path.exists(os.path.join(OUT, "data.json")) else "data.json", encoding="utf-8"))
svgs = {os.path.basename(p): p for p in glob.glob(os.path.join(OUT, "assets", "*.svg"))}
trees = {}
for name, path in sorted(svgs.items()):
    raw = open(path, encoding="utf-8").read()
    try:
        trees[name] = ET.fromstring(raw)
        ok = True
    except ET.ParseError as ex:
        ok = False
        print("   ", ex)
    check(ok, f"{name} parses as XML")
    check("<animate" not in raw and "<script" not in raw, f"{name} has no <animate>/<script>")
    urls = set(re.findall(r"https?://[^\s\"')<>]+", raw)) - ALLOWED_URLS
    check(not urls, f"{name} has no external URLs {sorted(urls)[:3] if urls else ''}")
    size = os.path.getsize(path)
    check(size < 2.5 * 1024 * 1024, f"{name} under 2.5 MB ({size / 1024 / 1024:.2f} MB)")
    check("<title" in raw, f"{name} has a <title>")
    low = re.sub(r"data:image/[a-z]+;base64,[A-Za-z0-9+/=]+", "", raw).lower()
    check(not any(w in low for w in ("lorem", "placeholder", "todo", "xxx", "your name")), f"{name} has no placeholder text")

hero = trees.get("hero.svg")
if hero is not None:
    circles = hero.findall(f".//{NS}circle[@class='d']")
    check(len(circles) >= 3000, f"hero has >= 3,000 intro circles ({len(circles)})")
    name_el = hero.find(f".//{NS}text[@class='name']")
    spans = name_el.findall(f"{NS}tspan") if name_el is not None else []
    check(len(spans) == len(build.ME["name"]), f"hero has one <tspan> per letter of the name ({len(spans)}/{len(build.ME['name'])})")

T = data["totals"]
stats = trees.get("stats.svg")
if stats is not None:
    def tile(uid):
        el = stats.find(f".//{NS}text[@id='tile-{uid}']")
        return el.text if el is not None else None
    for uid, key in (("st", "stars"), ("fk", "forks"), ("fo", "followers"), ("co", "contributions"), ("re", "repos")):
        check(tile(uid) == str(T[key]), f"stats tile {key} = {T[key]} (shows {tile(uid)})")
    check(T["stars"] == sum(r["stars"] for r in data["repos"]), "stars total matches repo sum")
    dc = stats.find(f".//{NS}text[@id='dc-sum']").text
    check(dc == f"{sum(v for _, v in data['daily_contributions'])} total", f"30-day contributions label ({dc})")
    cf = stats.find(f".//{NS}text[@id='cf-sum']").text
    check(cf == f"{data['cumulative_forks'][-1][1]} now", f"cumulative forks label ({cf})")

about = trees.get("about.svg")
if about is not None:
    texts = ["".join(t.itertext()) for t in about.iter(f"{NS}text")]
    joined = " ".join(texts)
    for r in build.top_repos(data):
        check(r["name"] in texts, f"repo card for {r['name']}")
        desc = build.repo_desc(r)
        check(bool(desc), f"{r['name']} has a description")
        check(desc.split()[0] in joined, f"{r['name']} description shown")
    rs = [t.text for t in about.iter(f"{NS}text") if t.get("class") == "rs"]
    check(rs == [str(r["stars"]) for r in build.top_repos(data)], f"repo star counts match {rs}")
    rf = [t.text for t in about.iter(f"{NS}text") if t.get("class") == "rf"]
    check(rf == [str(r["forks"]) for r in build.top_repos(data)], f"repo fork counts match {rf}")

readme = open(os.path.join(OUT, "README.md"), encoding="utf-8").read()
for src in re.findall(r'src="(assets/[^"]+)"', readme):
    check(os.path.exists(os.path.join(OUT, src)), f"README image exists: {src}")

print(f"\n{len(fails)} failure(s)")
sys.exit(1 if fails else 0)

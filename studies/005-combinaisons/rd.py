"""Quality gained at equal bitrate: each condition against production's own rate/quality curve, per clip. python rd.py <seed>"""
import json, math, pathlib, statistics as st, sys

rows = [r for r in map(json.loads, open(pathlib.Path(__file__).with_name("raw.jsonl"), encoding="utf-8")) if r["seed"] == int(sys.argv[1]) and "error" not in r]
print("| condition | NEG à débit égal (médiane) | min ; max | clips dans la courbe |\n|---|---|---|---|")
for name in dict.fromkeys(r["condition"] for r in rows if not r["condition"].startswith("prod")):
    gaps, n = [], 0
    for r in (r for r in rows if r["condition"] == name):
        n += 1
        curve = sorted((math.log(p["kbps"]), p["neg"]) for p in rows if p["block"] == r["block"] and p["condition"].startswith("prod"))
        k = math.log(r["kbps"])
        for (a, qa), (b, qb) in zip(curve, curve[1:]):
            if a <= k <= b and b > a:  # no extrapolation outside the measured curve
                gaps.append(r["neg"] - qa - (qb - qa) * (k - a) / (b - a))
                break
    print(f"| {name} | {st.median(gaps):+.2f} | {min(gaps):+.2f} ; {max(gaps):+.2f} | {len(gaps)}/{n} |" if gaps else f"| {name} | hors courbe | | 0/{n} |")

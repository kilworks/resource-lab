"""Verdicts of the preregistration from data/<game>.jsonl. python analyse.py"""
import json, math, pathlib, random, statistics as st

rows = [json.loads(l) for f in sorted(pathlib.Path(__file__).with_name("data").glob("*.jsonl")) for l in open(f, encoding="utf-8")]
games = sorted({r["env"]["game"] for r in rows})
assert games, "aucune donnée"
one, quality, scale = {}, {}, {}
for r in rows:
    g, c = r["env"]["game"], r["condition"]
    if r["kind"] == "seul":
        one.setdefault((g, c), []).append(r)
        if "neg" in r:
            quality[g, c] = r
    else:
        scale.setdefault((g, c, r["per_cpu"]), []).append(r)


def ci(v):
    rng = random.Random(1)
    b = sorted(st.median(rng.choices(v, k=len(v))) for _ in range(4000))
    return f"{st.median(v):+.2f} [{b[100]:+.2f} ; {b[3899]:+.2f}]"


def med(rs, k):
    return st.median(r[k] for r in rs)


print(f"{len(games)} jeux : {', '.join(games)}. Machines : {', '.join(sorted({r['env']['cpu'] + ' x' + str(r['env']['cpus']) for r in rows}))}. {rows[0]['env']['ffmpeg']}\n")
print("| seul | NEG | NEG p5 | CAMBI | débit % | CPU % | mémoire % | durée % | hausse | en-têtes |\n|" + "---|" * 10)
for c in ("D_t1_la20_aq08", "B_t2_la20_aq08", "E_t1_la20", "deploye_crf16", "deploye_crf15"):
    q = [(quality[g, "deploye"], quality[g, c]) for g in games]
    cells = [ci([b[k] - a[k] for a, b in q]) for k in ("neg", "neg_p5", "cambi")] + [ci([100 * (b["kbps"] / a["kbps"] - 1) for a, b in q])]
    cells += [ci([100 * (med(one[g, c], k) / med(one[g, "deploye"], k) - 1) for g in games]) for k in ("cpu_s", "rss_mb", "seconds")]
    print(f"| {c} | " + " | ".join(cells) + f" | {sum(b['neg'] > a['neg'] for a, b in q)}/{len(q)} | {sum(b['identity'] == a['identity'] for a, b in q)}/{len(q)} |")
print("\nÀ débit égal (NEG contre la courbe de la production, sans extrapolation) :")
for c in ("D_t1_la20_aq08", "B_t2_la20_aq08", "E_t1_la20"):
    v = []
    for g in games:
        curve = sorted((math.log(quality[g, k]["kbps"]), quality[g, k]["neg"]) for k in ("deploye", "deploye_crf16", "deploye_crf15"))
        x = math.log(quality[g, c]["kbps"])
        v += [quality[g, c]["neg"] - y0 - (y1 - y0) * (x - x0) / (x1 - x0) for (x0, y0), (x1, y1) in zip(curve, curve[1:]) if x0 <= x < x1]
    print(f"- {c} : " + (f"{ci(v)}, {len(v)}/{len(games)} jeux dans la courbe" if v else "hors courbe"))
print("\n| échelle, encodages par processeur | condition | débit total % | mémoire totale % | CPU % |\n|---|---|---|---|---|")
for n in sorted({k[2] for k in scale}):
    for c in ("D_t1_la20_aq08", "B_t2_la20_aq08"):
        print(f"| {n} | {c} | " + " | ".join(ci([100 * (med(scale[g, c, n], k) / med(scale[g, "deploye", n], k) - 1) for g in games if (g, c, n) in scale]) for k in ("video_s_per_s", "rss_mb", "cpu_s")) + " |")

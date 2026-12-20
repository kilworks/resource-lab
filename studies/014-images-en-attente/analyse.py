"""python analyse.py: cost and computed gain per codec and clip, medians of the repetitions."""
import json, pathlib, statistics as st

KEPT, FULL, RAW, CHAIN = 20, 1.58, 1280 * 720 * 1.5 / 2**20, 168


def gain(ratio):
    return 100 * KEPT * (FULL - RAW / ratio) / CHAIN


assert abs(gain(RAW / FULL)) < 1e-9 and 9.9 < gain(1.8) < 10.2
rows = [json.loads(l) for l in pathlib.Path(__file__).with_name("raw.jsonl").read_text().splitlines()]
clips = sorted({r["clip"] for r in rows})
print("| codec | extrait | taux | mémoire de la chaîne rendue (calcul) | CPU ajouté, en part de x264 |\n|---|---|---|---|---|")
h1, h2 = set(), set()
for codec in ("utvideo", "ffvhuff", "magicyuv", "ffv1"):
    g, c = [], []
    for clip in clips:
        r = [x for x in rows if x["clip"] == clip]
        x264 = st.median(x["x264"] - x["lecture"] for x in r)
        c.append(100 * st.median(x[codec]["comprimer"] + x[codec]["retablir"] - 2 * x["lecture"] for x in r) / x264)
        g.append(gain(r[0][codec]["taux"]))
        print(f"| {codec} | {clip} | {r[0][codec]['taux']:.2f} | {g[-1]:.1f} % | {c[-1]:.1f} % |")
    h1 |= {codec} if min(g) >= 10 else set()
    h2 |= {codec} if max(c) <= 5 else set()
print(f"\nH1 {'confirmée' if h1 else 'rejetée'} {sorted(h1)} ; H2 {'confirmée' if h2 else 'rejetée'} {sorted(h2)} ; prototype : {'oui ' + str(sorted(h1 & h2)) if h1 & h2 else 'non'}")
print("x264, secondes CPU pour 300 images :", {c: round(st.median(x["x264"] - x["lecture"] for x in rows if x["clip"] == c), 2) for c in clips})

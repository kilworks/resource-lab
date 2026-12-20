"""Verdicts of the preregistration. python analyse.py <seed>"""
import json, math, pathlib, random, statistics as st, sys

rows = [json.loads(l) for l in open(pathlib.Path(__file__).with_name("raw.jsonl"), encoding="utf-8")]
rows = [r for r in rows if r["seed"] == int(sys.argv[1])]
bad = [r for r in rows if "error" in r]
at = {(r["block"], r["condition"]): r for r in rows if "error" not in r}
clips = sorted({b for b, c in at if c == "deploye"})
KEYS = {"neg": 0, "neg_p5": 0, "psnr_y": 0, "ssim": 0, "cambi": 0, "kbps": 1, "cpu_s": 1, "private_mb": 1, "ws_mb": 1, "seconds": 1}  # 1 = relative, %


def ci(v):
    rng = random.Random(1)
    b = sorted(st.median(rng.choices(v, k=len(v))) for _ in range(4000))
    return st.median(v), b[100], b[3899]


def equal_rate(name):
    """Quality above production's own rate/quality curve at the same bitrate; clips outside the curve are skipped, not extrapolated."""
    out = []
    for b in clips:
        curve = sorted((math.log(at[b, c]["kbps"]), at[b, c]["neg"]) for c in ("deploye", "deploye_crf16", "deploye_crf15") if (b, c) in at)
        r = at.get((b, name))
        for (x0, y0), (x1, y1) in zip(curve, curve[1:]):
            if r and x0 <= math.log(r["kbps"]) <= x1 and x1 > x0:
                out.append(r["neg"] - y0 - (y1 - y0) * (math.log(r["kbps"]) - x0) / (x1 - x0))
                break
    return out


print(f"{len(rows)} mesures, {len(bad)} erreurs, {len(clips)} vidéos\n")
for r in bad:
    print("- erreur", r["block"], r["condition"], r["error"][:120])
print("| condition | " + " | ".join(KEYS) + " | vidéos en hausse NEG | en-têtes identiques | son identique | pire débit 2 s |\n|" + "---|" * (len(KEYS) + 5))
for c in dict.fromkeys(r["condition"] for r in sorted(rows, key=lambda r: r["condition"])):
    if c == "deploye":
        continue
    pairs = [(at[b, "deploye"], at[b, c]) for b in clips if (b, c) in at]
    cells = []
    for k, rel in KEYS.items():
        m, lo, hi = ci([100 * (n[k] / o[k] - 1) if rel else (n[k] - o[k]) * (1000 if k == "ssim" else 1) for o, n in pairs])
        cells.append(f"{m:+.2f} [{lo:+.2f} ; {hi:+.2f}]" + (" %" if rel else ""))
    n = len(pairs)
    print(f"| {c} | " + " | ".join(cells) + f" | {sum(b['neg'] > a['neg'] for a, b in pairs)}/{n} | {sum(b['identity'] == a['identity'] for a, b in pairs)}/{n} | "
          f"{sum(b['audio'] == a['audio'] and b['frames'] == a['frames'] for a, b in pairs)}/{n} | {max(b['kbps_2s_max'] for _, b in pairs):.0f} |")
print("\nÀ débit égal, NEG contre la courbe de la production :")
for c in ("D_t1_la20_aq08", "B_t2_la20_aq08", "E_t1_la20"):
    v = equal_rate(c)
    print(f"- {c} : " + (f"{st.median(v):+.2f} (de {min(v):+.2f} à {max(v):+.2f}), {len(v)}/{len(clips)} vidéos dans la courbe" if v else "hors courbe"))

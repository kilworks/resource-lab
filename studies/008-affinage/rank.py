"""Each change against D, per game, medians. python rank.py"""
import json, pathlib, statistics as st

rows = [json.loads(l) for f in sorted(pathlib.Path(__file__).with_name("data").glob("*.jsonl")) for l in open(f, encoding="utf-8")]
at = {(r["env"]["game"], r["condition"]): r for r in rows}
games = sorted({g for g, _ in at})
print(f"{len(games)} jeux : {', '.join(games)}. Écarts à D, médianes ; NEG par jeu entre crochets.\n")
print("| changement | NEG | par jeu | NEG p5 | SSIM x1000 | CAMBI | débit % | CPU % | mémoire % | en-têtes |\n|" + "---|" * 10)
out = []
for c in {c for _, c in at} - {"D"}:
    p = [(at[g, "D"], at[g, c]) for g in games]
    m = lambda f: st.median(f(a, b) for a, b in p)
    out.append((m(lambda a, b: b["neg"] - a["neg"]), f"| {c} | {m(lambda a, b: b['neg'] - a['neg']):+.2f} | [{' ; '.join(format(b['neg'] - a['neg'], '+.2f') for a, b in p)}] | {m(lambda a, b: b['neg_p5'] - a['neg_p5']):+.2f} | "
                f"{m(lambda a, b: 1000 * (b['ssim'] - a['ssim'])):+.2f} | {m(lambda a, b: b['cambi'] - a['cambi']):+.3f} | " + " | ".join(f"{m(lambda a, b: 100 * (b[k] / a[k] - 1)):+.1f}" for k in ("kbps", "cpu_s", "rss_mb")) +
                f" | {sum(a['identity'] == b['identity'] for a, b in p)}/{len(p)} |"))
print("\n".join(l for _, l in sorted(out, reverse=True)))

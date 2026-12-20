"""Mean gap to production over the clips: python rank.py <seed>. Wins/total counts the clips where NEG and SSIM both rise."""
import json, pathlib, statistics as st, sys

rows = [r for r in map(json.loads, open(pathlib.Path(__file__).with_name("raw.jsonl"), encoding="utf-8")) if r["seed"] == int(sys.argv[1])]
base = {r["block"]: r for r in rows if r["condition"] == "prod"}
out = []
for name in dict.fromkeys(r["condition"] for r in rows):
    g = [r for r in rows if r["condition"] == name and "error" not in r]
    if not g:
        print(name, "ECHEC", next(r["error"] for r in rows if r["condition"] == name)[:160])
        continue
    d = lambda k: st.mean(r[k] - base[r["block"]][k] for r in g)
    p = lambda k: 100 * (st.mean(r[k] / base[r["block"]][k] for r in g) - 1)
    wins = sum(r["neg"] > base[r["block"]]["neg"] and r["ssim"] > base[r["block"]]["ssim"] for r in g)
    out.append((d("neg"), name, d("neg_p5"), d("psnr_y"), 1000 * d("ssim"), p("kbps"), p("cpu_s"), p("private_mb"), f"{wins}/{len(g)}", "oui" if all(r["identity"] == base[r["block"]]["identity"] for r in g) else "NON"))
print("| condition | NEG | NEG p5 | PSNR-Y dB | SSIM x1000 | débit % | CPU % | RAM % | gagne | en-têtes |\n|---|---|---|---|---|---|---|---|---|---|")
for n, name, a, b, c, k, cpu, ram, w, h in sorted(out, reverse=True):
    print(f"| {name} | {n:+.2f} | {a:+.2f} | {b:+.2f} | {c:+.2f} | {k:+.1f} | {cpu:+.0f} | {ram:+.0f} | {w} | {h} |")

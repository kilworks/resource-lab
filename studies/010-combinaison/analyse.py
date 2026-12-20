"""Hypotheses and decision rule of PREENREGISTREMENT.md. python analyse.py [data folder]"""
import json, pathlib, statistics as st, sys

data = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).with_name("data")
at = {(r["env"]["game"], r["condition"]): r for f in sorted(data.glob("*.jsonl")) for r in map(json.loads, open(f, encoding="utf-8"))}
games = sorted({g for g, _ in at})


def med(c, f):
    return st.median(f(at[g, "D"], at[g, c]) for g in games)


def diff(k):
    return lambda a, b: b[k] - a[k]


def pct(k):
    return lambda a, b: 100 * (b[k] / a[k] - 1)


print(f"{len(games)} jeux : {', '.join(games)}. Écarts à D, médianes.\n")
print("| condition | NEG | par jeu | NEG p5 | SSIM x1000 | CAMBI | débit % | CPU % | mémoire % | en-têtes |\n|" + "---|" * 10)
m = {}
for c in ("prod", "F", "G", "H"):
    m[c] = {**{k: med(c, diff(k)) for k in ("neg", "neg_p5", "ssim", "cambi")}, **{k: med(c, pct(k)) for k in ("kbps", "cpu_s", "rss_mb")},
            "same": all(at[g, c]["identity"] == at[g, "D"]["identity"] for g in games)}
    v = m[c]
    print(f"| {c} | {v['neg']:+.2f} | {' ; '.join(format(diff('neg')(at[g, 'D'], at[g, c]), '+.2f') for g in games)} | {v['neg_p5']:+.2f} | {1000 * v['ssim']:+.2f} | {v['cambi']:+.3f} | "
          f"{v['kbps']:+.1f} | {v['cpu_s']:+.1f} | {v['rss_mb']:+.1f} | {'identiques' if v['same'] else 'DIFFÉRENTS'} |")
print()
for name, ok in (("H1", m["F"]["cpu_s"] <= -6 and m["F"]["neg"] >= -0.15), ("H2", m["G"]["neg"] >= 0.15 and m["G"]["cpu_s"] <= 0),
                 ("H3", m["H"]["neg"] >= 0.30 and m["H"]["cpu_s"] <= 0), ("H4", all(m[c]["same"] for c in "FGH"))):
    print(f"- {name} : {'confirmée' if ok else 'rejetée'}")
for c in "FGH":
    v = m[c]
    bad = [n for n, ok in (("NEG", v["neg"] >= -0.05), ("NEG p5", v["neg_p5"] >= -0.10), ("SSIM", v["ssim"] >= -0.0002), ("CAMBI", v["cambi"] <= 0.05),
                           ("CPU", v["cpu_s"] <= 1), ("mémoire", v["rss_mb"] <= 1), ("en-têtes", v["same"])) if not ok]
    print(f"- décision {c} : {'remplace D' if not bad else 'non, à cause de ' + ', '.join(bad)}")

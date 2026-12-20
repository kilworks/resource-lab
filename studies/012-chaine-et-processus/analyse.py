"""P1 to P4 of PREENREGISTREMENT.md. python analyse.py"""
import collections, json, pathlib, statistics as st

v, errors = collections.defaultdict(list), 0
for l in open(pathlib.Path(__file__).with_name("raw.jsonl"), encoding="utf-8"):
    r = json.loads(l)
    if "error" in r:
        errors += 1
        print("erreur :", r["block"], r["condition"], r["error"])
    else:
        v[r["block"], r["condition"]].append(r["private_mb"])
m = {k: st.median(x) for k, x in v.items()}
names = ["dec1", "dec2", "dec4", "dec8", "chaine", "complet", "synth", "synth_x264", "proc2", "un2", "proc4", "un4"]
print(f"{sum(map(len, v.values()))} mesures, {errors} erreurs. Médianes en Mio, (étendue).\n\n| extrait | " + " | ".join(names) + " |\n|" + "---|" * (len(names) + 1))
blocks = sorted({b for b, _ in m})
for b in blocks:
    print(f"| {b} | " + " | ".join(f"{m[b, c]:.0f} ({max(v[b, c]) - min(v[b, c]):.0f})" for c in names) + " |")
print("\n| extrait | P1 dec8 prédit | écart | P2 complet prédit | écart | P3 gain à 4 | P4 Mio par encodage ajouté, à 2 et à 4 |\n|" + "---|" * 7)
ok = collections.defaultdict(list)
for b in blocks:
    p1 = m[b, "dec4"] + 2 * (m[b, "dec4"] - m[b, "dec2"])
    p2 = m[b, "chaine"] + m[b, "synth_x264"] - m[b, "synth"]
    e1, e2 = 100 * (m[b, "dec8"] / p1 - 1), 100 * (m[b, "complet"] / p2 - 1)
    gain = 100 * (1 - m[b, "un4"] / m[b, "proc4"])
    s2, s4 = m[b, "proc2"] - m[b, "un2"], (m[b, "proc4"] - m[b, "un4"]) / 3
    for k, good in (("P1", abs(e1) <= 10), ("P2", abs(e2) <= 10), ("P3", gain >= 5), ("P4", abs(s2 - s4) <= 5)):
        ok[k].append(good)
    print(f"| {b} | {p1:.0f} | {e1:+.1f} % | {p2:.0f} | {e2:+.1f} % | {gain:.1f} % | {s2:.1f} ; {s4:.1f} |")
print()
for k, x in ok.items():
    print(f"- {k} : {'confirmée' if all(x) else 'rejetée'} ({sum(x)}/{len(x)} extraits)")

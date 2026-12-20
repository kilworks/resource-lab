"""Compare predictions with a run: python test_model.py <seed>. Exit 1 when the model is refuted."""
import json, pathlib, statistics as st, sys

import experiment, model

here = pathlib.Path(__file__).parent
rows = [r for r in map(json.loads, open(here / "raw.jsonl", encoding="utf-8")) if r["seed"] == int(sys.argv[1])]
print("| taille | cas | prédit (Mio) | mesuré (médiane) | min ; max | écart |\n|---|---|---|---|---|---|")
bad = 0
for size in experiment.BLOCKS:
    base = {r["rep"]: r["private_mb"] for r in rows if r["block"] == size and r["condition"] == "base" and "error" not in r}
    for name, c in experiment.CONDITIONS.items():
        if name == "base":
            continue
        d = [r["private_mb"] - base[r["rep"]] for r in rows if r["block"] == size and r["condition"] == name and "error" not in r and r["rep"] in base]
        p = model.extra(*map(int, size.split("x")), **c)
        if len(d) < 4:
            print(f"| {size} | {name} | {p:.1f} | {len(d)} mesures valides | | non tranché |")
            bad += 1
            continue
        m = st.median(d)
        ok = abs(m - p) <= max(0.1 * abs(p), 2)
        bad += not ok
        print(f"| {size} | {name} | {p:+.1f} | {m:+.1f} | {min(d):+.1f} ; {max(d):+.1f} | {100 * (m - p) / p:+.1f} % {'ok' if ok else 'REFUTE'} |")
print(f"\n{bad} cas hors critère sur {len(experiment.BLOCKS) * (len(experiment.CONDITIONS) - 1)}")
sys.exit(bad > 0)

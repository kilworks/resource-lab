"""Analyse a study: python lab/analyse.py studies/<id> <seed>. Prints a Markdown report.

Each condition is paired with the control of the same rep and block (the ratio cancels the drift of the machine). Median of
the ratios, 95 % interval by bootstrap. `identity` fields (hashes) must all equal the control's, otherwise the condition fails."""
import json, pathlib, random, statistics as st, sys


def interval(values, n=4000):
    rng = random.Random(1)
    meds = sorted(st.median(rng.choices(values, k=len(values))) for _ in range(n))
    return meds[int(n * .025)], meds[int(n * .975) - 1]


def report(rows, control, metrics):
    out, base = [], {(r["rep"], r["block"]): r for r in rows if r["condition"] == control}
    for name in dict.fromkeys([control, *sorted({r["condition"] for r in rows})]):
        mine = [r for r in rows if r["condition"] == name]
        good = [r for r in mine if "error" not in r and "error" not in base.get((r["rep"], r["block"]), {"error": 1})]
        same = sum(r.get("identity") == base[r["rep"], r["block"]].get("identity") for r in good)
        cells = [name, f"{len(good)}/{len(mine)}", f"{same}/{len(good)}"]
        for m in metrics:
            if not good:
                cells.append("échec")
                continue
            ratios = [r[m] / base[r["rep"], r["block"]][m] for r in good]
            lo, hi = interval(ratios)
            cells.append(f"{st.median(r[m] for r in good):.1f} ({100 * (st.median(ratios) - 1):+.0f} % [{100 * (lo - 1):+.0f} ; {100 * (hi - 1):+.0f}])")
        out.append("| " + " | ".join(cells) + " |")
    head = ["condition", "valides", "identiques au témoin", *metrics]
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *out])


def selftest():
    rows = [dict(rep=r, block="b", condition=c, m=v + r, identity=h) for r in range(5) for c, v, h in (("ctl", 100, "a"), ("half", 50, "a"), ("other", 50, "z"))]
    rows.append(dict(rep=5, block="b", condition="half", error="boom"))
    text = report(rows, "ctl", ["m"])
    assert "| half | 5/6 | 5/5 | 52.0 (-49 %" in text and "| other | 5/5 | 0/5 |" in text, text


if __name__ == "__main__":
    selftest()
    study, seed = pathlib.Path(sys.argv[1]), int(sys.argv[2])
    rows = [r for r in map(json.loads, open(study / "raw.jsonl", encoding="utf-8")) if r["seed"] == seed]
    conf = json.loads((study / "analysis.json").read_text(encoding="utf-8"))
    for block in dict.fromkeys(r["block"] for r in rows):
        print(f"\n### {block}\n\n" + report([r for r in rows if r["block"] == block], conf["control"], conf["metrics"]))

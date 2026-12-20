"""Analyse study 015 (threads and parallel encodes on the rented InstaBox VM).
Tests H1..H5 from PREENREGISTREMENT.md and prints medians [95% bootstrap CI] and per-clip breakdown."""
import json, pathlib, random, statistics as st, sys

path = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).with_name("raw.jsonl")
rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
seul = [r for r in rows if r.get("kind") == "seul"]
mach = [r for r in rows if r.get("kind") == "machine"]
clips = sorted({r["clip"] for r in seul})
conds = ["auto/auto", "1/auto", "1/4", "1/3", "1/2", "1/1"]


def pct(a, b):
    return 100.0 * (a - b) / b


def boot_ci(vals, n=2000, seed=15):
    if len(vals) < 2:
        return vals[0], vals[0]
    rng = random.Random(seed)
    meds = sorted(st.median(rng.choices(vals, k=len(vals))) for _ in range(n))
    return meds[int(0.025 * n)], meds[int(0.975 * n)]


print(f"Fichier : {path.name} ({len(seul)} seul, {len(mach)} machine, {len(clips)} extraits)")
print("\n## Partie 1 : un encodage seul (médianes par extrait, écarts contre auto/auto)\n")
print("| condition | durée % | CPU % | mémoire % | steal % | dNEG (min..max) |")
print("|---|---|---|---|---|---|")

by_cc = {}
for c in clips:
    for cond in conds:
        sub = [r for r in seul if r["clip"] == c and r["condition"] == cond]
        if sub:
            neg = next((r["neg"] for r in sub if "neg" in r), None)
            by_cc[(c, cond)] = {
                "sec": st.median(r["seconds"] for r in sub),
                "cpu": st.median(r["cpu_s"] for r in sub),
                "rss": st.median(r["rss_mb"] for r in sub),
                "steal": 100.0 * st.median(r["steal"] for r in sub),
                "neg": neg,
            }

h1_all, h2_all, h3_all, h4_all = [], [], [], []
for cond in conds:
    ds, dc, dr, stv, dn = [], [], [], [], []
    for c in clips:
        if (c, cond) not in by_cc or (c, "auto/auto") not in by_cc:
            continue
        a, b = by_cc[(c, cond)], by_cc[(c, "auto/auto")]
        ds.append(pct(a["sec"], b["sec"]))
        dc.append(pct(a["cpu"], b["cpu"]))
        dr.append(pct(a["rss"], b["rss"]))
        stv.append(a["steal"])
        if a["neg"] is not None and b["neg"] is not None:
            dn.append(a["neg"] - b["neg"])
    if not ds:
        continue
    if cond == "1/1":
        h1_all, h2_all, h3_all, h4_all = dr, dc, dn, ds
    neg_s = f"{min(dn):+.3f}..{max(dn):+.3f}" if dn else "n/a"
    print(f"| {cond} | {st.median(ds):+.1f} % | {st.median(dc):+.1f} % | {st.median(dr):+.1f} % | {st.median(stv):.1f} % | {neg_s} |")

if mach:
    print("\n## Partie 2 : la machine (vidéo produite par seconde)\n")
    print("| mode | vidéo s/s | vs 1 x auto/auto | mémoire totale Mio | steal % |")
    print("|---|---|---|---|---|")
    mclips = sorted({r["clip"] for r in mach})
    modes = [(1, "auto/auto"), (2, "auto/auto"), (2, "1/2"), (4, "1/1")]
    base_v = {c: st.median(r["video_s_per_s"] for r in mach if r["clip"] == c and r["n"] == 1 and r["condition"] == "auto/auto")
              for c in mclips if any(r["clip"] == c and r["n"] == 1 and r["condition"] == "auto/auto" for r in mach)}
    h5_vals = []
    for n, cond in modes:
        sub = [r for r in mach if r["n"] == n and r["condition"] == cond]
        if not sub:
            continue
        vs = st.median(r["video_s_per_s"] for r in sub)
        rss = st.median(r["rss_mb"] for r in sub)
        stl = 100.0 * st.median(r["steal"] for r in sub)
        gains = [pct(r["video_s_per_s"], base_v[r["clip"]]) for r in sub if r["clip"] in base_v]
        if (n, cond) == (4, "1/1"):
            h5_vals = gains
        gs = f"{st.median(gains):+.1f} %" if gains else "n/a"
        print(f"| {n} x {cond} | {vs:.3f} | {gs} | {rss:.0f} | {stl:.1f} % |")

print("\n## Détail par extrait (1/1 contre auto/auto)\n")
print("| extrait | auto/auto (durée / CPU / RAM / steal) | 1/1 (durée / CPU / RAM / steal) | dNEG |")
print("|---|---|---|---|")
for c in clips:
    b, a = by_cc[(c, "auto/auto")], by_cc[(c, "1/1")]
    dn_s = f"{a['neg'] - b['neg']:+.3f}" if (a["neg"] is not None and b["neg"] is not None) else "n/a"
    print(f"| {c} | {b['sec']:.2f}s / {b['cpu']:.2f}s / {b['rss']:.1f}M / {b['steal']:.1f}% | {a['sec']:.2f}s ({pct(a['sec'],b['sec']):+.1f}%) / {a['cpu']:.2f}s ({pct(a['cpu'],b['cpu']):+.1f}%) / {a['rss']:.1f}M ({pct(a['rss'],b['rss']):+.1f}%) / {a['steal']:.1f}% | {dn_s} |")

print("\n## Verdicts (preregistres)\n")
print(f"- H1 (1/1 RAM <= -20 % sur 4/4) : {['%.1f%%' % x for x in h1_all]} -> {'CONFIRMEE' if len(h1_all) == 4 and max(h1_all) <= -20 else 'REJETEE/PARTIEL'}")
print(f"- H2 (1/1 CPU <= -5 % sur 4/4)  : {['%.1f%%' % x for x in h2_all]} -> {'CONFIRMEE' if len(h2_all) == 4 and max(h2_all) <= -5 else 'REJETEE/PARTIEL'}")
print(f"- H3 (1/1 dNEG >= -0.05 sur 4/4): {['%+.3f' % x for x in h3_all]} -> {'CONFIRMEE' if len(h3_all) == 4 and min(h3_all) >= -0.05 else 'REJETEE/PARTIEL'}")
print(f"- H4 (1/1 duree >= +100 %)      : {['%+.1f%%' % x for x in h4_all]} -> {'CONFIRMEE' if len(h4_all) == 4 and min(h4_all) >= 100 else 'REJETEE'}")
if mach and h5_vals:
    print(f"- H5 (4x1/1 debit >= +5 %)      : med={st.median(h5_vals):+.1f}% -> {'CONFIRMEE' if st.median(h5_vals) >= 5 else 'REJETEE'}")

#!/usr/bin/env python3
"""Analyse Study 016 (x264-nova SLIM bit-exact RAM architecture). Evaluates H1..H4."""
import json, pathlib, random, statistics as st, sys

RAW = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).with_name("raw.jsonl")
rows = [json.loads(l) for l in RAW.read_text(encoding="utf-8").splitlines() if l.strip()]
clips = sorted({r["clip"] for r in rows})


def pct(a, b):
    return 100.0 * (a - b) / b


def boot_ci(vals, n=2000, seed=16):
    if len(vals) < 2:
        return vals[0], vals[0]
    rng = random.Random(seed)
    meds = sorted(st.median(rng.choices(vals, k=len(vals))) for _ in range(n))
    return meds[int(0.025 * n)], meds[int(0.975 * n)]


# Reference MD5 per (clip, la) from stock
stock_md5 = {}
for r in rows:
    if r["mode"] == "stock":
        stock_md5[(r["clip"], r["la"])] = r["md5"]

slim_rows = [r for r in rows if r["mode"] != "stock"]
bit_exact = sum(1 for r in slim_rows if r["md5"] == stock_md5.get((r["clip"], r["la"])))
print(f"Total mesures : {len(rows)} ({len(slim_rows)} SLIM, bit-exact : {bit_exact}/{len(slim_rows)})\n")

print("## Résumé par profondeur d'anticipation (médianes sur 6 extraits, [IC 95 %])\n")
print("| la | mode | MaxRSS (Mio) | vs stock RAM | vs stock CPU | LRU hit % |")
print("|---|---|---|---|---|---|")

summary = {}
for la in [20, 40, 60, 100]:
    modes = ["stock", "SLIM2", "SLIM3", "SLIM4"] if la in (20, 60) else ["stock", "SLIM3", "SLIM4"]
    for mode in modes:
        rss_vals, drss_vals, dcpu_vals, hit_vals = [], [], [], []
        for c in clips:
            s0 = [r for r in rows if r["clip"] == c and r["la"] == la and r["mode"] == "stock"]
            s1 = [r for r in rows if r["clip"] == c and r["la"] == la and r["mode"] == mode]
            if not s0 or not s1:
                continue
            r0, c0 = st.median(r["rss_mb"] for r in s0), st.median(r["cpu_s"] for r in s0)
            r1, c1 = st.median(r["rss_mb"] for r in s1), st.median(r["cpu_s"] for r in s1)
            rss_vals.append(r1)
            drss_vals.append(pct(r1, r0))
            dcpu_vals.append(pct(c1, c0))
            if s1[0].get("lr_hits") is not None and (s1[0]["lr_hits"] + s1[0]["lr_misses"]) > 0:
                hit_vals.append(100.0 * s1[0]["lr_hits"] / (s1[0]["lr_hits"] + s1[0]["lr_misses"]))
        summary[(la, mode)] = (rss_vals, drss_vals, dcpu_vals)
        ci_r = boot_ci(drss_vals)
        ci_c = boot_ci(dcpu_vals)
        hs = f"{st.median(hit_vals):.1f} %" if hit_vals else "n/a"
        if mode == "stock":
            print(f"| {la} | stock | {st.median(rss_vals):.1f} | 0,0 % | 0,0 % | n/a |")
        else:
            print(f"| {la} | {mode} | {st.median(rss_vals):.1f} | {st.median(drss_vals):+.1f} % [{ci_r[0]:+.1f} ; {ci_r[1]:+.1f}] | {st.median(dcpu_vals):+.1f} % [{ci_c[0]:+.1f} ; {ci_c[1]:+.1f}] | {hs} |")

print("\n## Détail par extrait à la=20 et la=40 (SLIM4 la=40 vs stock la=20)\n")
print("| extrait | stock la=20 | SLIM3 la=20 (RAM / CPU) | SLIM4 la=20 (RAM / CPU) | SLIM4 la=40 (vs stock la=20) | SLIM4 la=60 (vs stock la=60) |")
print("|---|---|---|---|---|---|")
h3_la40_wins = 0
h4_bp16_wins = 0
for c in clips:
    def med(la, m, k):
        return st.median(r[k] for r in rows if r["clip"] == c and r["la"] == la and r["mode"] == m)
    r20_0, c20_0 = med(20, "stock", "rss_mb"), med(20, "stock", "cpu_s")
    r20_3, c20_3 = med(20, "SLIM3", "rss_mb"), med(20, "SLIM3", "cpu_s")
    r20_4, c20_4 = med(20, "SLIM4", "rss_mb"), med(20, "SLIM4", "cpu_s")
    r40_4 = med(40, "SLIM4", "rss_mb")
    r60_0, r60_3, r60_4 = med(60, "stock", "rss_mb"), med(60, "SLIM3", "rss_mb"), med(60, "SLIM4", "rss_mb")
    if r40_4 < r20_0:
        h3_la40_wins += 1
    if r60_4 < r60_3:
        h4_bp16_wins += 1
    print(f"| {c} | {r20_0:.1f} Mio | {r20_3:.1f} ({pct(r20_3,r20_0):+.1f}% / {pct(c20_3,c20_0):+.1f}%) | {r20_4:.1f} ({pct(r20_4,r20_0):+.1f}% / {pct(c20_4,c20_0):+.1f}%) | {r40_4:.1f} ({pct(r40_4,r20_0):+.1f}%) | {r60_4:.1f} ({pct(r60_4,r60_0):+.1f}%) |")

# Verdicts
h1 = (bit_exact == len(slim_rows) and len(slim_rows) > 0)
_, dr20_3, dc20_3 = summary[(20, "SLIM3")]
h2 = (st.median(dr20_3) <= -30.0 and max(dr20_3) <= -25.0 and st.median(dc20_3) <= 5.0)
_, dr60_4, _ = summary[(60, "SLIM4")]
h3 = (h3_la40_wins == len(clips) and st.median(dr60_4) <= -45.0)
h4 = (h4_bp16_wins == len(clips))

print("\n## Verdicts (préenregistrés)\n")
print(f"- H1 (100 % bit-exact) : {bit_exact}/{len(slim_rows)} -> {'CONFIRMEE' if h1 else 'REJETEE'}")
print(f"- H2 (SLIM3 la=20 RAM med <= -30 %, min <= -25 % sur 6/6, CPU med <= +5 %) : RAM med={st.median(dr20_3):+.1f}% (max={max(dr20_3):+.1f}%), CPU med={st.median(dc20_3):+.1f}% -> {'CONFIRMEE' if h2 else 'REJETEE'}")
print(f"- H3 (SLIM4 la=40 < stock la=20 sur 6/6, SLIM4 la=60 <= -45 % vs stock la=60) : la40 {h3_la40_wins}/6, la60 med={st.median(dr60_4):+.1f}% -> {'CONFIRMEE' if h3 else 'REJETEE'}")
print(f"- H4 (SLIM4 < SLIM3 à la=60 sur 6/6) : {h4_bp16_wins}/6 -> {'CONFIRMEE' if h4 else 'REJETEE'}")

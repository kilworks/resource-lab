#!/usr/bin/env python3
"""Analyse Study 021 (AVX-512 SLIM5 BP16-FOR vs SLIM4 vs stock on 6 real IRL clips)."""
import json, pathlib, random, statistics as st, sys

RAW = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).with_name("raw.jsonl")
rows = [json.loads(l) for l in RAW.read_text(encoding="utf-8").splitlines() if l.strip()]
clips = sorted({r["clip"] for r in rows})


def pct(a, b):
    return 100.0 * (a - b) / b


def boot_ci(vals, n=2000, seed=21):
    if len(vals) < 2:
        return vals[0], vals[0]
    rng = random.Random(seed)
    meds = sorted(st.median(rng.choices(vals, k=len(vals))) for _ in range(n))
    return meds[int(0.025 * n)], meds[int(0.975 * n)]


stock_md5 = {(r["clip"], r["la"]): r["md5"] for r in rows if r["mode"] == "stock"}
s5_rows = [r for r in rows if r["mode"] == "SLIM5"]
s5_exact = sum(1 for r in s5_rows if r["md5"] == stock_md5.get((r["clip"], r["la"])))
s4_rows = [r for r in rows if r["mode"] == "SLIM4"]
s4_exact = sum(1 for r in s4_rows if r["md5"] == stock_md5.get((r["clip"], r["la"])))
print(f"Total : {len(rows)} | SLIM5 bit-exact: {s5_exact}/{len(s5_rows)} | SLIM4 bit-exact: {s4_exact}/{len(s4_rows)}\n")

print("## Résumé par profondeur d'anticipation (médianes sur 6 extraits IRL, [IC 95 %])\n")
print("| la | mode | MaxRSS (Mio) | vs stock RAM | vs stock CPU | LRU hit % |")
print("|---|---|---|---|---|---|")
summ = {}
for la in (20, 40, 60, 100):
    for mode in ("stock", "SLIM4", "SLIM5"):
        rv, drv, dcv, hv = [], [], [], []
        for c in clips:
            s0 = [r for r in rows if r["clip"] == c and r["la"] == la and r["mode"] == "stock"]
            s1 = [r for r in rows if r["clip"] == c and r["la"] == la and r["mode"] == mode]
            r0, c0 = st.median(r["rss_mb"] for r in s0), st.median(r["cpu_s"] for r in s0)
            r1, c1 = st.median(r["rss_mb"] for r in s1), st.median(r["cpu_s"] for r in s1)
            rv.append(r1); drv.append(pct(r1, r0)); dcv.append(pct(c1, c0))
            if s1[0].get("lr_hits") is not None and (s1[0]["lr_hits"] + s1[0]["lr_misses"]) > 0:
                hv.append(100.0 * s1[0]["lr_hits"] / (s1[0]["lr_hits"] + s1[0]["lr_misses"]))
        summ[(la, mode)] = (rv, drv, dcv)
        cir, cic = boot_ci(drv), boot_ci(dcv)
        hs = f"{st.median(hv):.1f} %" if hv else "n/a"
        if mode == "stock":
            print(f"| {la} | stock | {st.median(rv):.1f} | 0,0 % | 0,0 % | n/a |")
        else:
            print(f"| {la} | {mode} | {st.median(rv):.1f} | {st.median(drv):+.1f} % [{cir[0]:+.1f} ; {cir[1]:+.1f}] | {st.median(dcv):+.1f} % [{cic[0]:+.1f} ; {cic[1]:+.1f}] | {hs} |")

print("\n## Détail par extrait IRL (`la=20`, `la=40`, `la=60`)\n")
print("| extrait | stock la=20 | SLIM4 la=20 (RAM / CPU) | SLIM5 la=20 (RAM / CPU) | SLIM5 la=40 (vs stock la=20) | SLIM4 -> SLIM5 la=60 |")
print("|---|---|---|---|---|---|")
h2_faster = 0
h3_smaller = 0
h4_under = 0
night_ok = False
for c in clips:
    def med(la, m, k):
        return st.median(r[k] for r in rows if r["clip"] == c and r["la"] == la and r["mode"] == m)
    r20_0, c20_0 = med(20, "stock", "rss_mb"), med(20, "stock", "cpu_s")
    r20_4, c20_4 = med(20, "SLIM4", "rss_mb"), med(20, "SLIM4", "cpu_s")
    r20_5, c20_5 = med(20, "SLIM5", "rss_mb"), med(20, "SLIM5", "cpu_s")
    r40_5 = med(40, "SLIM5", "rss_mb")
    r60_0, r60_4, r60_5 = med(60, "stock", "rss_mb"), med(60, "SLIM4", "rss_mb"), med(60, "SLIM5", "rss_mb")
    if c20_5 < c20_4:
        h2_faster += 1
    if r60_5 < r60_4:
        h3_smaller += 1
        if c == "irl_03_night60":
            night_ok = True
    if r40_5 < r20_0:
        h4_under += 1
    print(f"| {c:16s} | {r20_0:.1f}M | {r20_4:.1f}M ({pct(r20_4,r20_0):+.1f}% / {pct(c20_4,c20_0):+.1f}%) | {r20_5:.1f}M ({pct(r20_5,r20_0):+.1f}% / {pct(c20_5,c20_0):+.1f}%) | {r40_5:.1f}M ({pct(r40_5,r20_0):+.1f}%) | {r60_4:.1f}M -> {r60_5:.1f}M ({pct(r60_5,r60_0):+.1f}%) |")

h1 = (s5_exact == len(s5_rows) and len(s5_rows) > 0)
_, dr20_5, dc20_5 = summ[(20, "SLIM5")]
_, dr60_5, _ = summ[(60, "SLIM5")]
h2 = (h2_faster == len(clips) and st.median(dc20_5) <= 3.5)
h3 = (h3_smaller >= 5 and night_ok and st.median(dr60_5) <= -50.0)
h4 = (h4_under == len(clips))
print("\n## Verdicts (préenregistrés)\n")
print(f"- H1 (SLIM5 100 % bit-exact) : {s5_exact}/{len(s5_rows)} -> {'CONFIRMEE' if h1 else 'REJETEE'}")
print(f"- H2 (SLIM5 < SLIM4 CPU 6/6 et med <= +3,5 %) : {h2_faster}/6, CPU med={st.median(dc20_5):+.1f}% -> {'CONFIRMEE' if h2 else 'REJETEE'}")
print(f"- H3 (SLIM5 < SLIM4 RAM >=5/6 + nuit, med la=60 <= -50 %) : {h3_smaller}/6, night={night_ok}, med={st.median(dr60_5):+.1f}% -> {'CONFIRMEE' if h3 else 'REJETEE'}")
print(f"- H4 (SLIM5 la=40 < stock la=20 6/6) : {h4_under}/6 -> {'CONFIRMEE' if h4 else 'REJETEE'}")

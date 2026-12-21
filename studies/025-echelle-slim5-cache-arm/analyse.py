#!/usr/bin/env python3
"""Analyse Study 025 raw.jsonl: N=1..24 scaling, WSL2 CCD pinning, and ARM64 NEON SLIM5."""
import json
import pathlib
import statistics

HERE = pathlib.Path(__file__).resolve().parent
ROWS = [json.loads(ln) for ln in (HERE / "raw.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]

print("=== PART A: Zen 5 Concurrency Scaling (N=1..24) ===")
pa = [r for r in ROWS if r.get("part") == "A_scaling"]
ns = sorted({r["N"] for r in pa})
md5_checks = []
for n in ns:
    by_cfg = {}
    for cfg in ("D_stock", "NOVA5-20", "NOVA5-40"):
        rs = [r for r in pa if r["N"] == n and r["cfg"] == cfg]
        if rs:
            by_cfg[cfg] = {
                "fps": statistics.median(r["total_fps"] for r in rs),
                "rss": statistics.median(r["total_rss_mb"] for r in rs),
                "p50": statistics.median(r["wall_p50_s"] for r in rs),
                "p99": statistics.median(r["wall_p99_s"] for r in rs),
                "md5s": [r["md5"] for r in rs if r.get("md5")],
            }
    st = by_cfg["D_stock"]
    n20 = by_cfg["NOVA5-20"]
    n40 = by_cfg["NOVA5-40"]
    if st["md5s"] and n20["md5s"]:
        md5_checks.append((n, st["md5s"][0] == n20["md5s"][0]))
    print(
        f"N={n:2d} | D: {st['fps']:6.1f} fps, {st['rss']:7.1f} MiB | "
        f"N20: {n20['fps']:6.1f} fps ({100*(n20['fps']/st['fps']-1):+5.1f}%), {n20['rss']:7.1f} MiB ({100*(n20['rss']/st['rss']-1):+5.1f}%) | "
        f"N40: {n40['fps']:6.1f} fps ({100*(n40['fps']/st['fps']-1):+5.1f}%), {n40['rss']:7.1f} MiB ({100*(n40['rss']/st['rss']-1):+5.1f}%)"
    )
print("Bit-exact MD5 checks (NOVA5-20 vs D_stock):", md5_checks)

print("\n=== PART B: WSL2 CCD Pinning ===")
pb = [r for r in ROWS if r.get("part") == "B_topology"]
for grp in ("N6_phys", "N12_smt"):
    for cfg in ("D_stock", "NOVA5-20"):
        sub = [r for r in pb if r["group"] == grp and r["cfg"] == cfg]
        halves = sorted({r["half"] for r in sub})
        if len(halves) == 2:
            f0 = statistics.median(r["total_fps"] for r in sub if r["half"] == halves[0])
            f1 = statistics.median(r["total_fps"] for r in sub if r["half"] == halves[1])
            print(f"{grp:8s} {cfg:8s} | {halves[0]}={f0:6.1f} fps vs {halves[1]}={f1:6.1f} fps (delta={100*(f0/f1-1):+5.2f}%)")

print("\n=== PART C: Oracle ARM64 Neoverse N1 NEON ===")
pc = [r for r in ROWS if r.get("part") == "C_arm_neon"]
for la in sorted({r["la"] for r in pc}):
    st = [r for r in pc if r["la"] == la and r["mode"] == "stock"]
    st_rss = statistics.median(r["rss_mb"] for r in st)
    st_cpu = statistics.median(r["cpu_s"] for r in st)
    st_md5 = st[0]["md5"]
    for m in ("SLIM4_NEON", "SLIM5_NEON"):
        rs = [r for r in pc if r["la"] == la and r["mode"] == m]
        if not rs:
            continue
        rss = statistics.median(r["rss_mb"] for r in rs)
        cpu = statistics.median(r["cpu_s"] for r in rs)
        exact = all(r["md5"] == st_md5 for r in rs)
        print(
            f"la={la:2d} {m:10s} | RSS={rss:6.2f} vs {st_rss:6.2f} MiB ({100*(rss/st_rss-1):+5.1f}%) | "
            f"CPU={cpu:5.2f} vs {st_cpu:5.2f} s ({100*(cpu/st_cpu-1):+5.1f}%) | bit_exact={exact} ({rs[0]['md5'][:10]})"
        )

#!/usr/bin/env python3
"""Analyse Study 027 raw.jsonl: vbv-init sweep, 10-min long-horizon stability, and 1-decode->N-outputs."""
import json
import pathlib
import statistics

HERE = pathlib.Path(__file__).resolve().parent
ROWS = [json.loads(ln) for ln in (HERE / "raw.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]

print("=== PART A: vbv-init Sweep (2 s rolling peak kbps & quality vs vbv-init=0.90) ===")
pa = [r for r in ROWS if r.get("part") == "A_vbv_sweep"]
for vi in sorted({r["vbv_init"] for r in pa}):
    rs = [r for r in pa if r["vbv_init"] == vi]
    max_2s = max(r["max_2s_kbps"] for r in rs)
    over8k = sum(1 for r in rs if r["max_2s_kbps"] >= 8000.0)
    med_neg = statistics.median(r["neg"] for r in rs if r.get("neg") is not None)
    med_s2 = statistics.median(r["s2"] for r in rs if r.get("s2") is not None)
    med_s2p5 = statistics.median(r["s2_p5"] for r in rs if r.get("s2_p5") is not None)
    print(f"  vbv-init={vi:.2f} | worst_2s={max_2s:7.1f} kbps (over8k={over8k}/{len(rs)}) | med NEG={med_neg:.2f} S2={med_s2:.2f} S2p5={med_s2p5:.2f}")

print("\n=== PART B: Long-Horizon 10-min (36,000 frames) Real IRL Encode ===")
for r in [r for r in ROWS if r.get("part") == "B_long_horizon"]:
    print(
        f"  {r['mode']:16s} | wall={r['wall_s']:6.1f}s cpu={r['cpu_s']:6.1f}s | "
        f"max_rss={r['max_rss_mb']:6.1f} MiB (drift_2m_10m={r['rss_drift_mb']:+5.2f} MiB) | "
        f"worst_2s={r['max_2s_kbps']:7.1f} kbps | sps={r['hdr']} | bad_deltas={r['bad_deltas']}"
    )

print("\n=== PART C: Single-Process Multi-Output (1-decode -> N-outputs) vs N-Processes ===")
for r in [r for r in ROWS if r.get("part") == "C_multi_output"]:
    print(
        f"  N={r['N']} {r['mode']:18s} | total_rss={r['total_rss_mb']:6.1f} MiB | "
        f"wall={r['wall_s']:6.2f}s | cpu_sum={r['cpu_s']:6.2f}s"
    )

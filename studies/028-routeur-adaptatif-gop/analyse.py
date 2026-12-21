#!/usr/bin/env python3
"""Analyse Study 028 raw.jsonl: adaptive 2 s GOP router accuracy, GPU savings, fluidity, and splice hygiene."""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROWS = [json.loads(ln) for ln in (HERE / "raw.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]

gops = [r for r in ROWS if r.get("part") == "gop_classify"]
if gops:
    correct = sum(1 for r in gops if r["pred"] == r["expected"])
    ms = [r["classify_ms"] for r in gops]
    print(f"=== GOP Classification ({len(gops)} GOPs) ===")
    print(f"  Accuracy: {correct}/{len(gops)} ({100*correct/len(gops):.1f}%) | median={sorted(ms)[len(ms)//2]:.2f} ms, max={max(ms):.2f} ms")
    for r in gops:
        if r["pred"] != r["expected"]:
            print(f"  MISMATCH gop={r['gop_idx']} ({r['src']}): pred={r['pred']} exp={r['expected']} frozen={r['frozen_pct']}% mot90={r['motion_p90']}")

print("\n=== Pipeline Comparison (48 s = 24 GOPs Mixed IRL Montage) ===")
for r in [r for r in ROWS if r.get("part") == "pipeline_summary"]:
    print(
        f"  {r['mode']:16s} | wall={r['wall_s']:6.2f}s | rife_s={r['rife_s']:5.2f}s | "
        f"rife_gops={r['rife_gops']:2d}/24 | moving_cv={r['moving_flow_cv']:.3f} | "
        f"sps_unique={r['sps_pps_unique']} | bad_deltas={r['bad_deltas']} | dec_err={r['decode_errors']}"
    )

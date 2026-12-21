#!/usr/bin/env python3
"""Analyse Study 026 raw.jsonl: zero-disk RIFE speed, multi-stream GPU scaling, and HUD mask fix."""
import json
import pathlib
import statistics

HERE = pathlib.Path(__file__).resolve().parent
ROWS = [json.loads(ln) for ln in (HERE / "raw.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]

print("=== PART A: Zero-Disk In-Memory RIFE v4.6 vs Disk PNG CLI (720p, 480 out frames) ===")
pa = [r for r in ROWS if r.get("part") == "A_speed"]
for mode in ("disk_png_cli", "mem_rife_raw", "mem_rife_hud_guard"):
    rs = [r for r in pa if r["mode"] == mode]
    if rs:
        fps = statistics.median(r["out_fps"] for r in rs)
        wall = statistics.median(r["wall_s"] for r in rs)
        print(f"  {mode:20s} | wall={wall:6.2f}s | out_fps={fps:6.1f} fps")

print("\n=== PART B: Multi-Stream GPU Scaling N=1..4 on RTX 3070 Ti ===")
pb = [r for r in ROWS if r.get("part") == "B_multistream"]
for n in sorted({r["N"] for r in pb}):
    rs = [r for r in pb if r["N"] == n]
    fps = statistics.median(r["total_out_fps"] for r in rs)
    vram = max(r["peak_vram_mb"] for r in rs)
    gpu = max(r["peak_gpu_util"] for r in rs)
    print(f"  N={n} | total_out_fps={fps:6.1f} fps ({fps/n:5.1f}/stream) | peak_vram={vram:6.0f} MiB | peak_gpu={gpu:3.0f}%")

print("\n=== PART C: HUD / Scrolling-Chat Anti-Warping Evaluation ===")
pc = [r for r in ROWS if r.get("part") == "C_hud_guard"]
for r in pc:
    print(
        f"  {r['clip']:16s} | hud_cov={r['hud_block_pct']:5.1f}% | "
        f"chat_L1: raw={r['chat_l1_raw']:5.2f} -> guard={r['chat_l1_guard']:5.2f} ({r['chat_l1_delta_pct']:+5.1f}%) | "
        f"scene_cv: dup={r['cv_dup']:.3f} raw={r['cv_raw']:.3f} guard={r['cv_guard']:.3f}"
    )

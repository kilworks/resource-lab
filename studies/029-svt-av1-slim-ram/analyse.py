#!/usr/bin/env python3
"""Analyse Study 029 raw.jsonl: SVT-AV1 v4.3.0 memory anatomy and SLIM-AV1 RAM reduction."""
import json
import pathlib
import statistics

HERE = pathlib.Path(__file__).resolve().parent
ROWS = [json.loads(ln) for ln in (HERE / "raw.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]

print("=== PART A: SVT-AV1 v4.3.0 Memory Anatomy ===")
for r in [r for r in ROWS if r.get("part") == "A_anatomy"]:
    print(f"  {r['label']:28s} | RSS={r['rss_mb']:6.1f} MiB | fps={r['fps']:6.1f} | kbps={r.get('kbps', 0):6.1f}")

print("\n=== PART B: SLIM-AV1 vs Stock SVT-AV1 v4.3.0 (6 IRL clips, 3000k) ===")
pb = [r for r in ROWS if r.get("part") == "B_slim_av1"]
for preset in sorted({r["preset"] for r in pb}):
    print(f"\n  -- Preset {preset} --")
    st_by = {r["clip"]: r for r in pb if r["preset"] == preset and r["mode"] == "stock"}
    for mode in ("SLIM1_bitexact", "SLIM2_dense"):
        rs = [r for r in pb if r["preset"] == preset and r["mode"] == mode]
        if not rs:
            continue
        rss_pcts, cpu_pcts, dneg, ds2, ds2p5, fpss = [], [], [], [], [], []
        exact = 0
        for r in rs:
            st = st_by.get(r["clip"])
            if not st:
                continue
            rss_pcts.append(100.0 * (r["rss_mb"] / st["rss_mb"] - 1.0))
            cpu_pcts.append(100.0 * (r["cpu_s"] / st["cpu_s"] - 1.0))
            if r.get("neg") is not None and st.get("neg") is not None:
                dneg.append(r["neg"] - st["neg"])
            if r.get("s2") is not None and st.get("s2") is not None:
                ds2.append(r["s2"] - st["s2"])
            if r.get("s2_p5") is not None and st.get("s2_p5") is not None:
                ds2p5.append(r["s2_p5"] - st["s2_p5"])
            fpss.append(r["fps"])
            if r["md5"] == st["md5"]:
                exact += 1
        print(
            f"  {mode:15s} | RSS={statistics.median(r['rss_mb'] for r in rs):5.1f} MiB ({statistics.median(rss_pcts):+5.1f}%) | "
            f"CPU={statistics.median(cpu_pcts):+5.1f}% | fps={statistics.median(fpss):5.1f} | "
            f"dNEG={statistics.median(dneg):+5.3f} | dS2={statistics.median(ds2):+5.3f} | "
            f"dS2p5={statistics.median(ds2p5):+5.3f} | MD5_exact={exact}/{len(rs)}"
        )

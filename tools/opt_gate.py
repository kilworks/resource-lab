#!/usr/bin/env python3
"""Automated lossless and Pareto non-regression gate for resource-lab (METHODOLOGIE.md).

Supports:
  --tier 1 : Live WSL2 bit-exact MD5 + RAM + CPU check against stock x264.
  --tier 2 : Multi-metric Pareto + SPS/PPS non-regression check on a study raw.jsonl.
  --self-test : Proves the gate passes on a verified positive control (x264-nova v5.1 SLIM5)
                and fails RED on deliberate negative controls (Tier 1 MD5 mismatch, Tier 2 regression).
"""
import argparse
import hashlib
import json
import os
import pathlib
import re
import statistics
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
BASELINE_PATH = REPO / "baselines" / "gate_baseline.json"
STOCK_BIN = "/home/kil/x264-lab/x264/x264"
NOVA_BIN = "/home/kil/x264-lab/x264-nova/x264"


def to_wsl(p):
    s = str(pathlib.Path(p).resolve())
    return f"/mnt/{s[0].lower()}{s[2:].replace(chr(92), '/')}"


def load_baseline():
    return json.loads(BASELINE_PATH.read_text(encoding="utf-8"))


def run_x264_wsl(binary, y4m_wsl, out_wsl, la=20, env_str="", frames=180):
    """Run x264 inside WSL2 with /usr/bin/time -v to collect exact MD5, MaxRSS (MiB), CPU (s)."""
    cmd = (
        f"{env_str} /usr/bin/time -v {binary} --preset veryfast --ref 3 --subme 6 "
        f"--vbv-maxrate 6000 --vbv-bufsize 12000 --keyint 120 --min-keyint 120 --no-scenecut "
        f"--sar 1:1 --colorprim bt709 --transfer bt709 --colormatrix bt709 "
        f"--crf 17 --sync-lookahead 0 --me dia --trellis 1 --rc-lookahead {la} "
        f"--aq-strength 0.8 --threads 1 --frames {frames} -o '{out_wsl}' '{y4m_wsl}'"
    )
    r = subprocess.run(["wsl", "-e", "bash", "-c", cmd], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"x264 failed ({r.returncode}): {r.stderr[-400:]}")
    m_rss = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)", r.stderr)
    m_usr = re.search(r"User time \(seconds\):\s*([0-9.]+)", r.stderr)
    m_sys = re.search(r"System time \(seconds\):\s*([0-9.]+)", r.stderr)
    rss_mb = int(m_rss.group(1)) / 1024.0 if m_rss else 0.0
    cpu_s = (float(m_usr.group(1)) if m_usr else 0.0) + (float(m_sys.group(1)) if m_sys else 0.0)
    md5_r = subprocess.run(["wsl", "-e", "bash", "-c", f"md5sum '{out_wsl}'"], capture_output=True, text=True, check=True)
    md5 = md5_r.stdout.strip().split()[0]
    return {"md5": md5, "rss_mb": round(rss_mb, 2), "cpu_s": round(cpu_s, 3)}


def ensure_y4m(mkv_path, y4m_wsl, frames=180):
    """Decode first N frames to 720p60 Y4M in WSL2 /tmp for deterministic Tier 1 gating."""
    cmd = (
        f"test -f '{y4m_wsl}' || ffmpeg -hide_banner -loglevel error -y "
        f"-i '{to_wsl(mkv_path)}' -vf 'fps=60,scale=1280:720:flags=lanczos,format=yuv420p' "
        f"-frames:v {frames} -f yuv4mpegpipe '{y4m_wsl}'"
    )
    subprocess.run(["wsl", "-e", "bash", "-c", cmd], check=True)


def check_tier1(binary, env_str, la, max_rss_ratio, max_cpu_ratio, clip_name="irl_01_motion60", frames=180):
    base = load_baseline()
    clip_info = base["tier1_bitexact"]["clips"][clip_name]
    src = pathlib.Path(clip_info["source_rel"])
    if not src.exists():
        return False, [f"MISSING_SOURCE: {src}"]
    y4m_wsl = f"/tmp/opt_gate_{clip_name}_{frames}.y4m"
    ensure_y4m(src, y4m_wsl, frames=frames)
    out_stock = f"/tmp/opt_gate_stock_{la}.264"
    out_cand = f"/tmp/opt_gate_cand_{la}.264"
    st = run_x264_wsl(STOCK_BIN, y4m_wsl, out_stock, la=la, env_str="", frames=frames)
    ca = run_x264_wsl(binary, y4m_wsl, out_cand, la=la, env_str=env_str, frames=frames)
    rss_ratio = ca["rss_mb"] / st["rss_mb"] if st["rss_mb"] > 0 else 999.0
    cpu_ratio = ca["cpu_s"] / st["cpu_s"] if st["cpu_s"] > 0 else 999.0
    errs = []
    if ca["md5"] != st["md5"]:
        errs.append(f"BITEXACT_FAIL: cand={ca['md5']} != stock={st['md5']}")
    if rss_ratio > max_rss_ratio:
        errs.append(f"RSS_FAIL: ratio={rss_ratio:.3f} > {max_rss_ratio:.3f} ({ca['rss_mb']} vs {st['rss_mb']} MiB)")
    if cpu_ratio > max_cpu_ratio:
        errs.append(f"CPU_FAIL: ratio={cpu_ratio:.3f} > {max_cpu_ratio:.3f} ({ca['cpu_s']} vs {st['cpu_s']} s)")
    detail = {
        "clip": clip_name, "la": la, "stock": st, "candidate": ca,
        "rss_ratio": round(rss_ratio, 4), "cpu_ratio": round(cpu_ratio, 4),
        "bit_exact": ca["md5"] == st["md5"],
    }
    return (len(errs) == 0), (errs if errs else [json.dumps(detail)])


def check_tier2_rows(rows, cand_cfg, ref_cfg, guards):
    """Evaluate paired Tier 2 Pareto non-regression across all clips in rows."""
    by_clip = {}
    for r in rows:
        if r.get("part") == "witness":
            continue
        clip = r.get("clip")
        cfg = r.get("cfg")
        if clip and cfg in (cand_cfg, ref_cfg):
            by_clip.setdefault(clip, {}).setdefault(cfg, []).append(r)

    if not by_clip:
        return False, [f"NO_PAIRED_DATA for {cand_cfg} vs {ref_cfg}"]

    errs = []
    deltas = {"neg": [], "s2": [], "s2_p5": [], "xpsnr_y": [], "cambi": [], "rss_ratio": []}
    for clip, d in sorted(by_clip.items()):
        if cand_cfg not in d or ref_cfg not in d:
            errs.append(f"MISSING_PAIR: {clip}")
            continue
        c_rows, r_rows = d[cand_cfg], d[ref_cfg]
        if guards.get("require_identical_sps_pps", True):
            c_hdr = c_rows[0].get("hdr")
            r_hdr = r_rows[0].get("hdr")
            if c_hdr and r_hdr and c_hdr != r_hdr:
                errs.append(f"SPS_PPS_MISMATCH on {clip}: {c_hdr} != {r_hdr}")
        for k in ("neg", "s2", "s2_p5", "xpsnr_y", "cambi"):
            cv = [x[k] for x in c_rows if x.get(k) is not None]
            rv = [x[k] for x in r_rows if x.get(k) is not None]
            if cv and rv:
                deltas[k].append(statistics.median(cv) - statistics.median(rv))
        cr = [x["rss_mb"] for x in c_rows if x.get("rss_mb") is not None]
        rr = [x["rss_mb"] for x in r_rows if x.get("rss_mb") is not None]
        if cr and rr and statistics.median(rr) > 0:
            deltas["rss_ratio"].append(statistics.median(cr) / statistics.median(rr))

    med = {k: round(statistics.median(v), 4) for k, v in deltas.items() if v}
    if "neg" in med and med["neg"] < guards["min_delta_neg"]:
        errs.append(f"NEG_REGRESSION: med dNEG={med['neg']} < {guards['min_delta_neg']}")
    if "s2" in med and med["s2"] < guards["min_delta_s2"]:
        errs.append(f"S2_REGRESSION: med dS2={med['s2']} < {guards['min_delta_s2']}")
    if "s2_p5" in med and med["s2_p5"] < guards["min_delta_s2_p5"]:
        errs.append(f"S2_P5_REGRESSION: med dS2_p5={med['s2_p5']} < {guards['min_delta_s2_p5']}")
    if "xpsnr_y" in med and med["xpsnr_y"] < guards["min_delta_xpsnr_y"]:
        errs.append(f"XPSNR_REGRESSION: med dXPSNR={med['xpsnr_y']} < {guards['min_delta_xpsnr_y']}")
    if "cambi" in med and med["cambi"] > guards["max_delta_cambi"]:
        errs.append(f"CAMBI_REGRESSION: med dCAMBI={med['cambi']} > {guards['max_delta_cambi']}")
    if "rss_ratio" in med and med["rss_ratio"] > guards["max_rss_ratio_vs_ref"]:
        errs.append(f"RSS_REGRESSION: med ratio={med['rss_ratio']} > {guards['max_rss_ratio_vs_ref']}")
    return (len(errs) == 0), (errs if errs else [json.dumps({"clips": len(by_clip), "medians": med})])


def self_test():
    base = load_baseline()
    guards = base["tier2_pareto_guards"]
    print("[1/4] Positive control Tier 1: x264-nova v5.1 SLIM5 la=20 vs stock...")
    ok1, msg1 = check_tier1(NOVA_BIN, "X264_NOVA_SLIM=5", la=20, max_rss_ratio=0.68, max_cpu_ratio=1.15, frames=180)
    print("   ->", "PASS" if ok1 else "FAIL", msg1)
    assert ok1, f"Positive Tier 1 failed unexpectedly: {msg1}"

    print("[2/4] Negative control Tier 1: deliberate bitstream-changing flag (X264_NOVA_QPADAPT=1) must FAIL bit-exact gate...")
    ok2, msg2 = check_tier1(NOVA_BIN, "X264_NOVA_SLIM=5 X264_NOVA_QPADAPT=1", la=20, max_rss_ratio=0.68, max_cpu_ratio=1.15, frames=180)
    print("   ->", "CAUGHT_RED (expected)" if not ok2 else "MISSED_BUG", msg2)
    assert not ok2 and any("BITEXACT_FAIL" in m for m in msg2), f"Negative Tier 1 control failed to catch MD5 drift: {msg2}"

    print("[3/4] Positive control Tier 2: Study 022 NOVA5-40 vs D_stock...")
    rows022 = [json.loads(ln) for ln in (REPO / "studies/022-irl-adaptme-nova5/raw.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    ok3, msg3 = check_tier2_rows(rows022, "NOVA5-40", "D_stock", guards)
    print("   ->", "PASS" if ok3 else "FAIL", msg3)
    assert ok3, f"Positive Tier 2 failed unexpectedly: {msg3}"

    print("[4/4] Negative control Tier 2: synthetic SPS/PPS break + S2_p5 drop must FAIL Pareto gate...")
    bad_rows = [dict(r) for r in rows022]
    for r in bad_rows:
        if r.get("cfg") == "NOVA5-40":
            r["hdr"] = "deadbeef0000:badc0ffee000"
            r["s2_p5"] = (r.get("s2_p5") or 70.0) - 2.0
    ok4, msg4 = check_tier2_rows(bad_rows, "NOVA5-40", "D_stock", guards)
    print("   ->", "CAUGHT_RED (expected)" if not ok4 else "MISSED_BUG", msg4[:2])
    assert not ok4 and any("SPS_PPS_MISMATCH" in m for m in msg4) and any("S2_P5_REGRESSION" in m for m in msg4)
    print("OPT_GATE_SELF_TEST: PASS (4/4 controls verified: 2 GREEN + 2 RED)")


def main():
    ap = argparse.ArgumentParser(description="resource-lab lossless and Pareto non-regression gate")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--tier", type=int, choices=[1, 2])
    ap.add_argument("--binary", default=NOVA_BIN)
    ap.add_argument("--env", default="")
    ap.add_argument("--la", type=int, default=20)
    ap.add_argument("--frames", type=int, default=180)
    ap.add_argument("--clip", default="irl_01_motion60")
    ap.add_argument("--max-rss-ratio", type=float, default=0.68)
    ap.add_argument("--max-cpu-ratio", type=float, default=1.10)
    ap.add_argument("--candidate-json")
    ap.add_argument("--cfg")
    ap.add_argument("--ref-cfg", default="D_stock")
    args = ap.parse_args()

    if args.self_test:
        self_test()
        return
    if args.tier == 1:
        ok, msg = check_tier1(args.binary, args.env, args.la, args.max_rss_ratio, args.max_cpu_ratio, args.clip, args.frames)
        print("TIER1_GATE:", "PASS" if ok else "FAIL", msg)
        sys.exit(0 if ok else 1)
    if args.tier == 2:
        if not args.candidate_json or not args.cfg:
            ap.error("--candidate-json and --cfg are required for --tier 2")
        rows = [json.loads(ln) for ln in pathlib.Path(args.candidate_json).read_text(encoding="utf-8").splitlines() if ln.strip()]
        ok, msg = check_tier2_rows(rows, args.cfg, args.ref_cfg, load_baseline()["tier2_pareto_guards"])
        print("TIER2_GATE:", "PASS" if ok else "FAIL", msg)
        sys.exit(0 if ok else 1)
    ap.print_help()


if __name__ == "__main__":
    main()

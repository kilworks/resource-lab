#!/usr/bin/env python3
"""Aggregate multi-observer blind test JSON exports from docs/blind-test/ (Study 030).

Features:
  - Filters out any observer session failing embedded CRF 34 attention checks.
  - Computes exact two-sided binomial p-value and 95% Wilson score confidence intervals per pair.
  - Includes --self-test proving valid sessions pass and attention-failing/random sessions are rejected.
"""
import argparse
import json
import math
import pathlib
import sys


def binom_p_two_sided(k, n, p=0.5):
    if n == 0:
        return 1.0
    from math import comb
    pk = comb(n, k) * (p ** k) * ((1 - p) ** (n - k))
    total = 0.0
    for i in range(n + 1):
        pi = comb(n, i) * (p ** i) * ((1 - p) ** (n - i))
        if pi <= pk + 1e-12:
            total += pi
    return min(1.0, total)


def wilson_ci95(k, n):
    if n == 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    ph = k / n
    denom = 1.0 + z * z / n
    center = (ph + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((ph * (1.0 - ph) + z * z / (4.0 * n)) / n)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def aggregate_sessions(sessions, key_map):
    """Aggregate list of session dicts against key_map (trial_id -> {track, clip, pair, left, right, is_control, expected_winner})."""
    valid_sessions = 0
    rejected_sessions = 0
    counts = {}  # (track, pair_label) -> {winner_a: int, total: int, a_name: str, b_name: str}

    for sess in sessions:
        ans = sess.get("answers", [])
        ctrl_seen = 0
        ctrl_pass = 0
        for a in ans:
            tid = a.get("trial_id")
            if tid not in key_map:
                continue
            meta = key_map[tid]
            if meta.get("is_control"):
                ctrl_seen += 1
                chosen_side = a.get("choice")  # "A" or "B"
                chosen_cond = a.get("left_cond") if chosen_side == "A" else a.get("right_cond")
                if chosen_cond == meta["expected_winner"]:
                    ctrl_pass += 1
        if ctrl_seen == 0 or ctrl_pass < ctrl_seen:
            rejected_sessions += 1
            continue
        valid_sessions += 1
        for a in ans:
            tid = a.get("trial_id")
            if tid not in key_map:
                continue
            meta = key_map[tid]
            if meta.get("is_control"):
                continue
            chosen_side = a.get("choice")
            chosen_cond = a.get("left_cond") if chosen_side == "A" else a.get("right_cond")
            key = (meta["track"], meta["pair"])
            entry = counts.setdefault(key, {"target": meta["target"], "wins": 0, "total": 0})
            entry["total"] += 1
            if chosen_cond == meta["target"]:
                entry["wins"] += 1

    summary = {
        "valid_sessions": valid_sessions,
        "rejected_sessions": rejected_sessions,
        "pairs": {},
    }
    for (track, pair), d in sorted(counts.items()):
        w, n = d["wins"], d["total"]
        lo, hi = wilson_ci95(w, n)
        summary["pairs"][f"{track}::{pair}"] = {
            "target": d["target"],
            "wins": w,
            "total": n,
            "rate": round(w / n, 4) if n else 0.0,
            "ci95_wilson": [lo, hi],
            "p_binomial": round(binom_p_two_sided(w, n), 6),
        }
    return summary


def self_test():
    key_map = {
        "t_ctrl": {"track": "A", "pair": "ctrl", "is_control": True, "expected_winner": "clean"},
        "t_1": {"track": "A", "pair": "rife_hud_vs_dup", "is_control": False, "target": "rife_hud"},
        "t_2": {"track": "A", "pair": "rife_hud_vs_dup", "is_control": False, "target": "rife_hud"},
    }
    good_sess = {
        "observer": "obs_good",
        "answers": [
            {"trial_id": "t_ctrl", "choice": "A", "left_cond": "clean", "right_cond": "crf34"},
            {"trial_id": "t_1", "choice": "B", "left_cond": "dup", "right_cond": "rife_hud"},
            {"trial_id": "t_2", "choice": "A", "left_cond": "rife_hud", "right_cond": "dup"},
        ],
    }
    bad_sess = {
        "observer": "obs_random_bot",
        "answers": [
            {"trial_id": "t_ctrl", "choice": "B", "left_cond": "clean", "right_cond": "crf34"},
            {"trial_id": "t_1", "choice": "A", "left_cond": "dup", "right_cond": "rife_hud"},
            {"trial_id": "t_2", "choice": "B", "left_cond": "rife_hud", "right_cond": "dup"},
        ],
    }
    res = aggregate_sessions([good_sess, bad_sess], key_map)
    assert res["valid_sessions"] == 1, f"Expected 1 valid session, got {res}"
    assert res["rejected_sessions"] == 1, f"Expected 1 rejected session, got {res}"
    p = res["pairs"]["A::rife_hud_vs_dup"]
    assert p["wins"] == 2 and p["total"] == 2, f"Bad session leaked into counts: {p}"
    print("AGGREGATE_SELF_TEST: PASS", json.dumps(res))


def main():
    ap = argparse.ArgumentParser(description="Aggregate public blind-test submissions (Study 030)")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--manifest", help="Path to docs/blind-test/manifest.json")
    ap.add_argument("--submissions", nargs="*", help="Paths to observer JSON files")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return
    if not args.manifest or not args.submissions:
        ap.error("--manifest and --submissions are required")
    manifest = json.loads(pathlib.Path(args.manifest).read_text(encoding="utf-8"))
    key_map = {t["id"]: t for t in manifest["trials"]}
    sessions = [json.loads(pathlib.Path(p).read_text(encoding="utf-8")) for p in args.submissions]
    print(json.dumps(aggregate_sessions(sessions, key_map), indent=2))


if __name__ == "__main__":
    main()

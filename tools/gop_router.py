#!/usr/bin/env python3
"""Lightweight 2-second GOP regime classifier for adaptive IRL routing (Study 028).

Classifies each 2 s GOP (120 frames at 60 fps) in < 10 ms at 320x180 without any hardcoded
channel or creator logic:
  - STATIC      : low temporal motion (motion_p90 < 2.0) -> NOVA5-40 (ADAPTME=0, DUP=1, skip RIFE)
  - TRUE60      : moving scene with < 35% frozen frames  -> NOVA5-40 (ADAPTME=1, skip RIFE)
  - INTERP_RIFE : moving scene with >= 35% frozen frames (native 30 fps or 30-in-60)
                  -> decimate 30 fps -> zero-disk RIFE v4.6 + hud_guard -> NOVA5-40 (ADAPTME=1)
"""
import time
import cv2
import numpy as np


def classify_gop_frames(frames_rgb, dup_diff_thresh=0.8, static_motion_thresh=2.0, frozen_pct_thresh=35.0):
    """Classify a list of 60 fps RGB frames belonging to one 2 s GOP."""
    t0 = time.perf_counter()
    n = len(frames_rgb)
    if n < 4:
        return {"regime": "STATIC", "frozen_pct": 100.0, "motion_p90": 0.0, "classify_ms": 0.0}

    diffs = []
    prev = cv2.cvtColor(cv2.resize(frames_rgb[0], (320, 180), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY).astype(np.float32)
    for i in range(1, n):
        cur = cv2.cvtColor(cv2.resize(frames_rgb[i], (320, 180), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY).astype(np.float32)
        diffs.append(float(np.abs(cur - prev).mean()))
        prev = cur

    frozen = sum(1 for d in diffs if d < dup_diff_thresh)
    frozen_pct = 100.0 * frozen / len(diffs)
    non_frozen = [d for d in diffs if d >= dup_diff_thresh]
    motion_p90 = float(np.percentile(non_frozen, 90)) if non_frozen else 0.0

    if motion_p90 < static_motion_thresh or len(non_frozen) < 4:
        regime = "STATIC"
    elif frozen_pct >= frozen_pct_thresh:
        regime = "INTERP_RIFE"
    else:
        regime = "TRUE60"

    ms = (time.perf_counter() - t0) * 1000.0
    return {
        "regime": regime,
        "frozen_pct": round(frozen_pct, 2),
        "motion_p90": round(motion_p90, 3),
        "classify_ms": round(ms, 2),
    }

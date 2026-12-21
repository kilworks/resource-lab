#!/usr/bin/env python3
"""Creator-agnostic automatic HUD / scrolling-chat guard for RIFE interpolation (Study 026/028).

Physical invariant:
  A real IRL camera scene moves continuously across frames, whereas a livestream chat or HUD
  overlay is piecewise-static (sharp high-frequency glyphs that remain still for many frames,
  then jump discontinuously when a message scrolls).
  Detecting persistent crisp-and-still 16x16 blocks over a rolling window locates ANY HUD/chat
  widget without hardcoded coordinates, falling back to crisp frame copy (I_t) on HUD blocks
  and static blocks while preserving 100% RIFE interpolation on the moving IRL scene.
"""
import cv2
import numpy as np


def compute_hud_mask(frames_rgb, block=16, diff_thresh=1.8, edge_thresh=10.0, persist_frac=0.22):
    """Return boolean block grid (H//block, W//block) marking persistent HUD/chat overlay zones.

    Works on a rolling window (e.g. 60 frames = 2 s at 30 fps) or full clip.
    """
    n = len(frames_rgb)
    if n < 2:
        h, w = frames_rgb[0].shape[:2]
        return np.zeros((h // block, w // block), dtype=bool)

    h, w = frames_rgb[0].shape[:2]
    bh, bw = h // block, w // block
    still_crisp_count = np.zeros((bh, bw), dtype=np.float32)

    prev_g = cv2.cvtColor(frames_rgb[0], cv2.COLOR_RGB2GRAY).astype(np.float32)
    for i in range(1, n):
        cur_g = cv2.cvtColor(frames_rgb[i], cv2.COLOR_RGB2GRAY).astype(np.float32)
        diff = np.abs(cur_g - prev_g)
        gx = cv2.Sobel(prev_g, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(prev_g, cv2.CV_32F, 0, 1, ksize=3)
        emag = np.abs(gx) + np.abs(gy)

        b_diff = diff[: bh * block, : bw * block].reshape(bh, block, bw, block).mean(axis=(1, 3))
        b_edge = emag[: bh * block, : bw * block].reshape(bh, block, bw, block).mean(axis=(1, 3))
        still_crisp_count += ((b_diff < diff_thresh) & (b_edge > edge_thresh)).astype(np.float32)
        prev_g = cur_g

    raw_hud = (still_crisp_count / max(1, n - 1)) >= persist_frac
    # Close tiny gaps inside multi-line chat boxes, then remove isolated 1-block speckles
    k3 = np.ones((3, 3), np.uint8)
    closed = cv2.morphologyEx(raw_hud.astype(np.uint8), cv2.MORPH_CLOSE, k3)
    # Remove single isolated blocks that are not part of a HUD cluster (min 2 adjacent blocks)
    nbrs = cv2.filter2D(closed.astype(np.float32), -1, k3) - closed.astype(np.float32)
    cleaned = (closed > 0) & (nbrs >= 1.0)
    return cleaned


def apply_hud_guard(img0_rgb, img1_rgb, mid_rife_rgb, hud_blocks, block=16, static_thresh=1.5):
    """Blend RIFE midpoint with crisp I_t copy on HUD blocks and currently-static blocks.

    Returns (guarded_mid_rgb, alpha_float_hw) where alpha=1.0 means I_t copy and 0.0 means RIFE.
    """
    h, w = img0_rgb.shape[:2]
    bh, bw = hud_blocks.shape

    g0 = cv2.cvtColor(img0_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    g1 = cv2.cvtColor(img1_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    b_diff = np.abs(g1 - g0)[: bh * block, : bw * block].reshape(bh, block, bw, block).mean(axis=(1, 3))

    copy_blocks = (hud_blocks | (b_diff < static_thresh)).astype(np.float32)
    alpha = cv2.resize(copy_blocks, (w, h), interpolation=cv2.INTER_NEAREST)
    alpha = cv2.GaussianBlur(alpha, (9, 9), 0)
    alpha3 = alpha[:, :, None]

    out = (alpha3 * img0_rgb.astype(np.float32) + (1.0 - alpha3) * mid_rife_rgb.astype(np.float32))
    return np.clip(out + 0.5, 0, 255).astype(np.uint8), alpha

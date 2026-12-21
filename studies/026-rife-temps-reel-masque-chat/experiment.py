#!/usr/bin/env python3
"""Study 026: Zero-disk in-memory GPU RIFE v4.6 + automatic scrolling-chat HUD mask (hud_guard).

Run with the isolated venv python containing rife-ncnn-vulkan-python-tntwise + cv2 + numpy + PIL:
  D:\\resource-lab-tmp\\rife-venv\\Scripts\\python.exe -X utf8 studies/026-rife-temps-reel-masque-chat/experiment.py
"""
import json
import math
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np
from PIL import Image, ImageDraw

REPO = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO / "tools"))
from hud_guard import compute_hud_mask, apply_hud_guard  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw.jsonl"
CROPS_DIR = HERE / "crops"
CROPS_DIR.mkdir(parents=True, exist_ok=True)
WORK = pathlib.Path(r"D:\resource-lab-tmp\026")
WORK.mkdir(parents=True, exist_ok=True)

RIFE_CLI = r"D:\projects\astra\work\rife\rife-ncnn-vulkan-20221029-windows\rife-ncnn-vulkan.exe"
S023_DIR = pathlib.Path(r"D:\resource-lab-tmp\023")
W, H = 1280, 720
N_30 = 240  # 240 input 30 fps frames -> 480 output 60 fps frames


def log_row(row):
    row["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(RAW, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_yuv420_as_rgb(yuv_path, n_frames, w=W, h=H):
    """Read raw yuv420p file into a list of RGB uint8 numpy arrays."""
    frame_sz = w * h * 3 // 2
    frames = []
    with open(yuv_path, "rb") as f:
        for _ in range(n_frames):
            buf = f.read(frame_sz)
            if len(buf) < frame_sz:
                break
            yuv = np.frombuffer(buf, dtype=np.uint8).reshape((h * 3 // 2, w))
            frames.append(cv2.cvtColor(yuv, cv2.COLOR_YUV2RGB_I420))
    return frames


def make_rife_engine(gpuid=0, num_threads=2):
    from rife_ncnn_vulkan_python import Rife
    return Rife(gpuid=gpuid, model="rife-v4.6", num_threads=num_threads)


def rife_pair(rife, rgb0, rgb1):
    """Interpolate midpoint between two RGB uint8 arrays using in-memory Vulkan RIFE."""
    out = rife.process(Image.fromarray(rgb0), Image.fromarray(rgb1))
    return np.asarray(out, dtype=np.uint8)


def measure_flow_step_cv(frames_rgb):
    """Same temporal smoothness metric as Study 023 (optical flow magnitude CV on 320x180)."""
    mags = []
    prev = cv2.cvtColor(cv2.resize(frames_rgb[0], (320, 180)), cv2.COLOR_RGB2GRAY)
    for i in range(1, len(frames_rgb)):
        cur = cv2.cvtColor(cv2.resize(frames_rgb[i], (320, 180)), cv2.COLOR_RGB2GRAY)
        fl = cv2.calcOpticalFlowFarneback(prev, cur, None, 0.5, 2, 11, 2, 5, 1.1, 0)
        mags.append(float(np.hypot(fl[..., 0], fl[..., 1]).mean()))
        prev = cur
    arr = np.array(mags, dtype=np.float64)
    mean = float(arr.mean())
    std = float(arr.std())
    cv = std / mean if mean > 1e-6 else 0.0
    jerk = np.abs(np.diff(arr))
    return {"flow_step_cv": round(cv, 4), "jerk_p95": round(float(np.percentile(jerk, 95)), 4)}


def sample_gpu_monitor(stop_evt, stats):
    stats["vram"] = []
    stats["util"] = []
    while not stop_evt.is_set():
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used,utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True, text=True
        )
        if r.returncode == 0 and r.stdout.strip():
            p = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]
            if len(p) == 2:
                stats["vram"].append(float(p[0]))
                stats["util"].append(float(p[1]))
        time.sleep(0.25)


def run_cli_disk_baseline(frames_30, rep):
    """Measure Study 023 disk-PNG CLI pipeline end-to-end (write 240 PNG -> rife CLI -> read 480 PNG)."""
    d_in = WORK / f"cli_in_{rep}"
    d_out = WORK / f"cli_out_{rep}"
    for d in (d_in, d_out):
        if d.exists():
            for f in d.iterdir():
                f.unlink()
        d.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    for i, fr in enumerate(frames_30):
        cv2.imwrite(str(d_in / f"{i+1:06d}.png"), cv2.cvtColor(fr, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_PNG_COMPRESSION, 1])
    subprocess.run([RIFE_CLI, "-i", str(d_in), "-o", str(d_out), "-m", "rife-v4.6", "-n", str(len(frames_30) * 2), "-j", "2:2:2"],
                   check=True, capture_output=True)
    out_cnt = len(list(d_out.glob("*.png")))
    wall = time.perf_counter() - t0
    for d in (d_in, d_out):
        for f in d.iterdir():
            f.unlink()
    return {"wall_s": round(wall, 3), "out_frames": out_cnt, "out_fps": round(out_cnt / wall, 2)}


def part_a_speed():
    print("=== PART A: Zero-Disk In-Memory RIFE v4.6 vs Disk PNG CLI ===", flush=True)
    frames_30 = load_yuv420_as_rgb(S023_DIR / "B_irl_05_walk30_src30.yuv", N_30)
    rife = make_rife_engine(gpuid=0, num_threads=2)
    # Warmup 2 pairs (Vulkan shader cache)
    _ = rife_pair(rife, frames_30[0], frames_30[1])
    _ = rife_pair(rife, frames_30[1], frames_30[2])

    for rep in range(2):
        # 1. Disk PNG CLI
        m_cli = run_cli_disk_baseline(frames_30, rep)
        log_row({"part": "A_speed", "mode": "disk_png_cli", "rep": rep, **m_cli})
        print(f"  r{rep} disk_png_cli       | wall={m_cli['wall_s']:6.2f}s | out_fps={m_cli['out_fps']:6.1f} fps", flush=True)

        # 2. Zero-disk in-memory raw RIFE
        t0 = time.perf_counter()
        out_frames = []
        for i in range(len(frames_30) - 1):
            out_frames.append(frames_30[i])
            out_frames.append(rife_pair(rife, frames_30[i], frames_30[i + 1]))
        out_frames.append(frames_30[-1])
        out_frames.append(frames_30[-1])
        wall_raw = time.perf_counter() - t0
        row_raw = {"part": "A_speed", "mode": "mem_rife_raw", "rep": rep, "wall_s": round(wall_raw, 3),
                   "out_frames": len(out_frames), "out_fps": round(len(out_frames) / wall_raw, 2)}
        log_row(row_raw)
        print(f"  r{rep} mem_rife_raw       | wall={row_raw['wall_s']:6.2f}s | out_fps={row_raw['out_fps']:6.1f} fps", flush=True)

        # 3. Zero-disk in-memory RIFE + hud_guard
        t0 = time.perf_counter()
        hud_blocks = compute_hud_mask(frames_30[:60])
        out_g = []
        for i in range(len(frames_30) - 1):
            out_g.append(frames_30[i])
            mid = rife_pair(rife, frames_30[i], frames_30[i + 1])
            mid_g, _ = apply_hud_guard(frames_30[i], frames_30[i + 1], mid, hud_blocks)
            out_g.append(mid_g)
        out_g.append(frames_30[-1])
        out_g.append(frames_30[-1])
        wall_g = time.perf_counter() - t0
        row_g = {"part": "A_speed", "mode": "mem_rife_hud_guard", "rep": rep, "wall_s": round(wall_g, 3),
                 "out_frames": len(out_g), "out_fps": round(len(out_g) / wall_g, 2)}
        log_row(row_g)
        print(f"  r{rep} mem_rife_hud_guard | wall={row_g['wall_s']:6.2f}s | out_fps={row_g['out_fps']:6.1f} fps", flush=True)


def _run_gpu_worker_main(yuv_path, n_pairs):
    frames = load_yuv420_as_rgb(yuv_path, n_pairs + 1)
    rife = make_rife_engine(gpuid=0, num_threads=2)
    _ = rife_pair(rife, frames[0], frames[1])  # shader warmup
    hud_blocks = compute_hud_mask(frames[:60])
    t0 = time.perf_counter()
    for i in range(n_pairs):
        mid = rife_pair(rife, frames[i], frames[i + 1])
        _, _ = apply_hud_guard(frames[i], frames[i + 1], mid, hud_blocks)
    wall = time.perf_counter() - t0
    print("WORKER_JSON:" + json.dumps({"wall_s": wall, "out_frames": n_pairs * 2}), flush=True)
    os._exit(0)


def part_b_multistream():
    print("=== PART B: Multi-Stream GPU Scaling N=1..4 on RTX 3070 Ti ===", flush=True)
    yuv_path = str(S023_DIR / "B_irl_05_walk30_src30.yuv")
    n_pairs = 180  # 360 out frames = 6 s per stream
    for n in (1, 2, 3, 4):
        for rep in range(2):
            stop_evt = threading.Event()
            gpu_stats = {}
            mon = threading.Thread(target=sample_gpu_monitor, args=(stop_evt, gpu_stats), daemon=True)
            mon.start()
            t0 = time.perf_counter()
            procs = [
                subprocess.Popen(
                    [sys.executable, "-X", "utf8", str(pathlib.Path(__file__).resolve()), "worker", yuv_path, str(n_pairs)],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
                )
                for _ in range(n)
            ]
            res = []
            for p in procs:
                out, err = p.communicate()
                if p.returncode != 0:
                    raise RuntimeError(f"GPU worker failed ({p.returncode}): {err[-300:]}")
                for ln in out.splitlines():
                    if ln.startswith("WORKER_JSON:"):
                        res.append(json.loads(ln[len("WORKER_JSON:"):]))
            wall_all = time.perf_counter() - t0
            stop_evt.set()
            mon.join(timeout=2)
            max_worker_wall = max(r["wall_s"] for r in res)
            total_out = sum(r["out_frames"] for r in res)
            row = {
                "part": "B_multistream", "N": n, "rep": rep,
                "steady_wall_s": round(max_worker_wall, 3),
                "total_wall_s": round(wall_all, 3),
                "total_out_frames": total_out,
                "total_out_fps": round(total_out / max_worker_wall, 2),
                "per_stream_fps": round((total_out / n) / max_worker_wall, 2),
                "peak_vram_mb": max(gpu_stats["vram"]) if gpu_stats.get("vram") else 0.0,
                "peak_gpu_util": max(gpu_stats["util"]) if gpu_stats.get("util") else 0.0,
            }
            log_row(row)
            print(
                f"  N={n} r{rep} | total={row['total_out_fps']:6.1f} fps ({row['per_stream_fps']:5.1f}/s) | "
                f"VRAM={row['peak_vram_mb']:5.0f} MiB | GPU={row['peak_gpu_util']:3.0f}%",
                flush=True,
            )


def save_hud_comparison_crop(name, frame_idx, dup_fr, raw_fr, guard_fr, alpha_hw, crop_xywh):
    """Save 2x nearest-neighbor visual proof strip: dup | RIFE raw | RIFE + hud_guard | auto mask."""
    x, y, w, h = crop_xywh
    def z2(arr):
        sub = arr[y:y+h, x:x+w]
        return Image.fromarray(sub).resize((w * 2, h * 2), Image.NEAREST)

    mask_rgb = np.zeros_like(dup_fr)
    m_u8 = np.clip(alpha_hw * 255.0, 0, 255).astype(np.uint8)
    mask_rgb[..., 0] = np.clip(dup_fr[..., 0].astype(np.int32) // 2 + m_u8 // 2, 0, 255).astype(np.uint8)
    mask_rgb[..., 1] = (dup_fr[..., 1] // 2).astype(np.uint8)
    mask_rgb[..., 2] = (dup_fr[..., 2] // 2).astype(np.uint8)

    panels = [
        ("1. dup (I_t crisp)", z2(dup_fr)),
        ("2. RIFE v4.6 raw", z2(raw_fr)),
        ("3. RIFE + hud_guard", z2(guard_fr)),
        ("4. Auto HUD mask", z2(mask_rgb)),
    ]
    pw, ph = w * 2, h * 2
    hdr = 34
    canvas = Image.new("RGB", (pw * 4 + 12, ph + hdr), (18, 20, 26))
    draw = ImageDraw.Draw(canvas)
    for i, (lbl, im) in enumerate(panels):
        ox = i * (pw + 4)
        canvas.paste(im, (ox, hdr))
        draw.text((ox + 8, 9), f"{lbl} ({name} f{frame_idx})", fill=(235, 240, 250))
    out_p = CROPS_DIR / f"{name}_f{frame_idx}_hud_guard_2x.png"
    canvas.save(out_p)
    return str(out_p)


def part_c_hud_guard():
    print("=== PART C: HUD / Scrolling-Chat Anti-Warping Proof ===", flush=True)
    rife = make_rife_engine(gpuid=0, num_threads=2)
    _ = rife_pair(rife, np.zeros((H, W, 3), dtype=np.uint8), np.zeros((H, W, 3), dtype=np.uint8))

    cases = [
        # (clip, yuv30_path, chat_box_xywh, visual_odd_idx, crop_xywh)
        ("irl_02_walk60", S023_DIR / "irl_02_walk60_dec30.yuv", (960, 80, 320, 560), 191, (960, 180, 300, 320)),
        ("irl_05_walk30", S023_DIR / "B_irl_05_walk30_src30.yuv", (960, 80, 320, 560), 121, (960, 140, 300, 320)),
        ("irl_06_street30", S023_DIR / "B_irl_06_street30_src30.yuv", (960, 80, 320, 560), 121, (960, 140, 300, 320)),
        ("irl_01_motion60", S023_DIR / "irl_01_motion60_dec30.yuv", (960, 80, 320, 560), 201, None),
    ]
    for clip, yuv_p, (cx, cy, cw, ch), vis_odd, crop_box in cases:
        fr30 = load_yuv420_as_rgb(yuv_p, N_30)
        hud_blocks = compute_hud_mask(fr30)
        hud_pct = round(100.0 * float(hud_blocks.mean()), 2)

        seq_dup, seq_raw, seq_guard = [], [], []
        l1_raw_list, l1_guard_list = [], []
        saved_crop = None
        for i in range(len(fr30) - 1):
            f0, f1 = fr30[i], fr30[i + 1]
            mid_raw = rife_pair(rife, f0, f1)
            mid_guard, alpha = apply_hud_guard(f0, f1, mid_raw, hud_blocks)

            seq_dup.extend([f0, f0])
            seq_raw.extend([f0, mid_raw])
            seq_guard.extend([f0, mid_guard])

            # Chat distortion metric: min L1 against sharp endpoints f0/f1 inside chat region
            c0 = f0[cy:cy+ch, cx:cx+cw].astype(np.float32)
            c1 = f1[cy:cy+ch, cx:cx+cw].astype(np.float32)
            cr = mid_raw[cy:cy+ch, cx:cx+cw].astype(np.float32)
            cg = mid_guard[cy:cy+ch, cx:cx+cw].astype(np.float32)
            l1_raw_list.append(min(float(np.abs(cr - c0).mean()), float(np.abs(cr - c1).mean())))
            l1_guard_list.append(min(float(np.abs(cg - c0).mean()), float(np.abs(cg - c1).mean())))

            odd_idx = 2 * i + 1
            if crop_box is not None and odd_idx == vis_odd:
                saved_crop = save_hud_comparison_crop(clip, vis_odd, f0, mid_raw, mid_guard, alpha, crop_box)

        seq_dup.extend([fr30[-1], fr30[-1]])
        seq_raw.extend([fr30[-1], fr30[-1]])
        seq_guard.extend([fr30[-1], fr30[-1]])

        # Save guarded Y4M for irl_02_walk60 & irl_05_walk30 for Study 030 blind test!
        if clip in ("irl_02_walk60", "irl_05_walk30"):
            y4m_out = WORK / f"{clip}_rife_hud_guard.y4m"
            with open(y4m_out, "wb") as f:
                f.write(f"YUV4MPEG2 W{W} H{H} F60:1 Ip A1:1 C420mpeg2\n".encode("ascii"))
                for fr in seq_guard:
                    f.write(b"FRAME\n")
                    f.write(cv2.cvtColor(fr, cv2.COLOR_RGB2YUV_I420).tobytes())

        cv_dup = measure_flow_step_cv(seq_dup)["flow_step_cv"]
        cv_raw = measure_flow_step_cv(seq_raw)["flow_step_cv"]
        cv_grd = measure_flow_step_cv(seq_guard)["flow_step_cv"]
        l1_r = round(float(np.mean(l1_raw_list)), 3)
        l1_g = round(float(np.mean(l1_guard_list)), 3)
        l1_delta_pct = round(100.0 * (l1_g / l1_r - 1.0), 1) if l1_r > 1e-6 else 0.0
        row = {
            "part": "C_hud_guard", "clip": clip, "hud_block_pct": hud_pct,
            "chat_l1_raw": l1_r, "chat_l1_guard": l1_g, "chat_l1_delta_pct": l1_delta_pct,
            "cv_dup": cv_dup, "cv_raw": cv_raw, "cv_guard": cv_grd,
            "crop": saved_crop,
        }
        log_row(row)
        print(
            f"  {clip:16s} | hud={hud_pct:5.1f}% | chat_L1: {l1_r:5.2f} -> {l1_g:5.2f} ({l1_delta_pct:+5.1f}%) | "
            f"cv: dup={cv_dup:.3f} raw={cv_raw:.3f} guard={cv_grd:.3f}",
            flush=True,
        )


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else "all"
    if only == "worker":
        _run_gpu_worker_main(sys.argv[2], int(sys.argv[3]))
    if only in ("all", "A"):
        part_a_speed()
    if only in ("all", "B"):
        part_b_multistream()
    if only in ("all", "C"):
        part_c_hud_guard()
    print("STUDY 026 COMPLETE.", flush=True)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()

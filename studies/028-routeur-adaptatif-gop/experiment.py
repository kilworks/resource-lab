#!/usr/bin/env python3
"""Study 028: Adaptive 2-second GOP router (STATIC / TRUE60 / INTERP_RIFE) on 48 s mixed IRL montage.

Run with the isolated RIFE venv python:
  D:\\resource-lab-tmp\\rife-venv\\Scripts\\python.exe -X utf8 studies/028-routeur-adaptatif-gop/experiment.py
"""
import hashlib
import json
import math
import os
import pathlib
import subprocess
import sys
import time

import cv2
import numpy as np
from PIL import Image

REPO = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO / "tools"))
from hud_guard import compute_hud_mask, apply_hud_guard  # noqa: E402
from gop_router import classify_gop_frames  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw.jsonl"
WORK = pathlib.Path(r"D:\resource-lab-tmp\028")
WORK.mkdir(parents=True, exist_ok=True)
CLIPS_DIR = pathlib.Path(r"D:\resource-lab-tmp\020\clips")
NOVA_BIN = "/home/kil/x264-lab/x264-nova/x264"
W, H = 1280, 720
GOP_FRAMES = 120  # 2.0 s at 60 fps

# 24 GOPs = 48.0 s heterogeneous IRL montage mixing all 6 anonymized IRL regimes:
# (clip_name, start_frame_in_60fps, expected_regime)
MONTAGE_PLAN = [
    ("irl_04_detail60", 0, "STATIC"),
    ("irl_04_detail60", 120, "STATIC"),
    ("irl_04_detail60", 240, "STATIC"),
    ("irl_01_motion60", 0, "INTERP_RIFE"),
    ("irl_01_motion60", 120, "INTERP_RIFE"),
    ("irl_01_motion60", 240, "INTERP_RIFE"),
    ("irl_05_walk30", 0, "INTERP_RIFE"),
    ("irl_05_walk30", 120, "INTERP_RIFE"),
    ("irl_05_walk30", 240, "INTERP_RIFE"),
    ("irl_04_detail60", 0, "STATIC"),
    ("irl_04_detail60", 120, "STATIC"),
    ("irl_04_detail60", 240, "STATIC"),
    ("irl_02_walk60", 0, "INTERP_RIFE"),
    ("irl_02_walk60", 120, "INTERP_RIFE"),
    ("irl_02_walk60", 240, "INTERP_RIFE"),
    ("irl_03_night60", 0, "INTERP_RIFE"),
    ("irl_03_night60", 120, "INTERP_RIFE"),
    ("irl_03_night60", 240, "INTERP_RIFE"),
    ("irl_06_street30", 0, "INTERP_RIFE"),
    ("irl_06_street30", 120, "INTERP_RIFE"),
    ("irl_06_street30", 240, "INTERP_RIFE"),
    ("irl_04_detail60", 0, "STATIC"),
    ("irl_04_detail60", 120, "STATIC"),
    ("irl_04_detail60", 240, "STATIC"),
]


def to_wsl(p):
    s = str(pathlib.Path(p).resolve())
    return f"/mnt/{s[0].lower()}{s[2:].replace(chr(92), '/')}"


def log_row(row):
    row["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(RAW, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def decode_clip_60fps_rgb(clip_name, n_frames=360):
    raw_yuv = WORK / f"src_{clip_name}_60.yuv"
    if not raw_yuv.exists():
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(CLIPS_DIR / f"{clip_name}.mkv"),
            "-vf", "fps=60,scale=1280:720:flags=lanczos,format=yuv420p",
            "-frames:v", str(n_frames), "-f", "rawvideo", str(raw_yuv),
        ], check=True)
    fsz = W * H * 3 // 2
    frames = []
    with open(raw_yuv, "rb") as f:
        for _ in range(n_frames):
            buf = f.read(fsz)
            if len(buf) < fsz:
                break
            yuv = np.frombuffer(buf, dtype=np.uint8).reshape((H * 3 // 2, W))
            frames.append(cv2.cvtColor(yuv, cv2.COLOR_YUV2RGB_I420))
    return frames


def measure_flow_cv(frames_rgb):
    mags = []
    prev = cv2.cvtColor(cv2.resize(frames_rgb[0], (320, 180)), cv2.COLOR_RGB2GRAY)
    for i in range(1, len(frames_rgb)):
        cur = cv2.cvtColor(cv2.resize(frames_rgb[i], (320, 180)), cv2.COLOR_RGB2GRAY)
        fl = cv2.calcOpticalFlowFarneback(prev, cur, None, 0.5, 2, 11, 2, 5, 1.1, 0)
        mags.append(float(np.hypot(fl[..., 0], fl[..., 1]).mean()))
        prev = cur
    arr = np.array(mags, dtype=np.float64)
    return float(arr.std() / arr.mean()) if arr.mean() > 1e-6 else 0.0


def encode_gop_nova5(frames_rgb, out_mkv, adaptme=1):
    y4m = WORK / "tmp_gop.y4m"
    with open(y4m, "wb") as f:
        f.write(f"YUV4MPEG2 W{W} H{H} F60:1 Ip A1:1 C420mpeg2\n".encode("ascii"))
        for fr in frames_rgb:
            f.write(b"FRAME\n")
            f.write(cv2.cvtColor(fr, cv2.COLOR_RGB2YUV_I420).tobytes())
    env_str = (
        f"X264_NOVA_SLIM=5 X264_NOVA_DUP=1 X264_NOVA_QPADAPT=1 "
        f"X264_NOVA_ADAPTME={adaptme} X264_NOVA_VBVGUARD=1"
    )
    cmd = (
        f"{env_str} {NOVA_BIN} --preset veryfast --ref 3 --subme 6 "
        f"--vbv-maxrate 6000 --vbv-bufsize 12000 --vbv-init 0.60 "
        f"--keyint 120 --min-keyint 120 --no-scenecut "
        f"--sar 1:1 --colorprim bt709 --transfer bt709 --colormatrix bt709 "
        f"--crf 17 --sync-lookahead 0 --me dia --trellis 1 --rc-lookahead 40 "
        f"--aq-strength 0.8 --threads 1 --fps 60/1 -o '{to_wsl(out_mkv)}' '{to_wsl(y4m)}'"
    )
    subprocess.run(["wsl", "-e", "bash", "-c", cmd], capture_output=True, text=True, check=True)
    y4m.unlink(missing_ok=True)


def extract_sps_pps(mkv_path):
    tmp = str(mkv_path) + ".264"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(mkv_path),
                    "-c:v", "copy", "-bsf:v", "h264_mp4toannexb", tmp], check=True)
    data = pathlib.Path(tmp).read_bytes()[:32768]
    pathlib.Path(tmp).unlink(missing_ok=True)
    nals = {}
    i = 0
    while i < len(data) - 4:
        if data[i:i+4] == b"\x00\x00\x00\x01":
            j = i + 4
            while j < len(data) - 3 and data[j:j+3] != b"\x00\x00\x01" and data[j:j+4] != b"\x00\x00\x00\x01":
                j += 1
            nt = data[i+4] & 0x1F
            if nt in (7, 8) and nt not in nals:
                nals[nt] = hashlib.md5(data[i+4:j]).hexdigest()[:12]
            if len(nals) == 2:
                break
            i = j
        else:
            i += 1
    return f"{nals.get(7, 'none')}:{nals.get(8, 'none')}"


def verify_concat_stream(mkv_paths, out_mp4):
    lst = WORK / "splice.txt"
    lst.write_text("\n".join(f"file '{p.as_posix()}'" for p in mkv_paths) + "\n", encoding="utf-8", newline="\n")
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "concat", "-safe", "0", "-i", str(lst),
        "-c:v", "copy", "-movflags", "+faststart", str(out_mp4)
    ], check=True)
    # Check decode errors across full 48 s stream
    r_dec = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out_mp4), "-f", "null", "-"], capture_output=True, text=True)
    dec_errs = len([ln for ln in r_dec.stderr.splitlines() if ln.strip()])
    # Check frame pacing
    r_pts = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "frame=pts_time", "-of", "csv=p=0", str(out_mp4)
    ], capture_output=True, text=True, check=True)
    lines = [ln.strip() for ln in r_pts.stdout.splitlines() if ln.strip()]
    na_cnt = sum(1 for ln in lines if ln == "N/A")
    pts = [float(ln) for ln in lines if ln != "N/A"]
    dts = [pts[i+1] - pts[i] for i in range(len(pts)-1)]
    bad_deltas = sum(1 for d in dts if abs(d - 1.0/60.0) > 0.002)
    return {"nb_frames": len(lines), "na_count": na_cnt, "bad_deltas": bad_deltas, "decode_errors": dec_errs}


def interpolate_gop_rife_hud(rife, gop_60_frames):
    """Decimate 60->30 (taking even frames) then run zero-disk RIFE v4.6 + hud_guard -> 120 frames."""
    src30 = gop_60_frames[0::2]  # 60 frames = 2.0 s at 30 fps
    hud_blocks = compute_hud_mask(src30)
    out = []
    for i in range(len(src30) - 1):
        out.append(src30[i])
        mid = np.asarray(rife.process(Image.fromarray(src30[i]), Image.fromarray(src30[i + 1])), dtype=np.uint8)
        mid_g, _ = apply_hud_guard(src30[i], src30[i + 1], mid, hud_blocks)
        out.append(mid_g)
    out.append(src30[-1])
    out.append(src30[-1])
    return out[:GOP_FRAMES]


def main():
    from rife_ncnn_vulkan_python import Rife
    rife = Rife(gpuid=0, model="rife-v4.6", num_threads=2)

    print("Loading 6 anonymized IRL source pools...", flush=True)
    cache = {c: decode_clip_60fps_rgb(c, 360) for c in sorted({x[0] for x in MONTAGE_PLAN})}
    # Warmup RIFE shader
    _ = rife.process(Image.fromarray(cache["irl_01_motion60"][0]), Image.fromarray(cache["irl_01_motion60"][2]))

    # Step 1: Classify all 24 GOPs
    gop_frames_list = []
    preds = []
    print("=== Step 1: Classifying 24 GOPs ===", flush=True)
    for idx, (clip, start, expected) in enumerate(MONTAGE_PLAN):
        fr = cache[clip][start : start + GOP_FRAMES]
        gop_frames_list.append(fr)
        res = classify_gop_frames(fr)
        preds.append(res["regime"])
        row = {"part": "gop_classify", "gop_idx": idx, "src": clip, "expected": expected, "pred": res["regime"], **res}
        log_row(row)
        print(f"  GOP {idx:02d} ({clip:15s}) | pred={res['regime']:11s} exp={expected:11s} | frozen={res['frozen_pct']:5.1f}% mot90={res['motion_p90']:5.2f} ({res['classify_ms']:.1f}ms)", flush=True)

    # Step 2: Run 3 full 48 s pipelines (always_dup, always_rife, adaptive_router)
    for mode in ("always_dup", "always_rife", "adaptive_router"):
        print(f"=== Step 2: Running pipeline {mode} ===", flush=True)
        t_start = time.perf_counter()
        rife_s = 0.0
        rife_gops = 0
        moving_cvs = []
        hdrs = set()
        mkv_paths = []
        for idx, ((clip, _, expected), fr) in enumerate(zip(MONTAGE_PLAN, gop_frames_list)):
            use_rife = (mode == "always_rife") or (mode == "adaptive_router" and preds[idx] == "INTERP_RIFE")
            adaptme = 0 if (mode == "adaptive_router" and preds[idx] == "STATIC") else 1
            if use_rife:
                t_r = time.perf_counter()
                out_fr = interpolate_gop_rife_hud(rife, fr)
                rife_s += time.perf_counter() - t_r
                rife_gops += 1
            else:
                out_fr = fr
            if expected == "INTERP_RIFE":
                moving_cvs.append(measure_flow_cv(out_fr))
            mkv_p = WORK / f"{mode}_gop{idx:02d}.mkv"
            encode_gop_nova5(out_fr, mkv_p, adaptme=adaptme)
            hdrs.add(extract_sps_pps(mkv_p))
            mkv_paths.append(mkv_p)

        out_mp4 = WORK / f"montage_48s_{mode}.mp4"
        chk = verify_concat_stream(mkv_paths, out_mp4)
        wall_s = time.perf_counter() - t_start
        for p in mkv_paths:
            p.unlink(missing_ok=True)
        row = {
            "part": "pipeline_summary", "mode": mode,
            "wall_s": round(wall_s, 2), "rife_s": round(rife_s, 2), "rife_gops": rife_gops,
            "moving_flow_cv": round(float(np.mean(moving_cvs)), 4),
            "sps_pps_unique": len(hdrs), "sps_pps_list": sorted(hdrs),
            **chk,
        }
        log_row(row)
        print(
            f"  {mode:16s} | wall={wall_s:6.2f}s | rife_s={rife_s:5.2f}s ({rife_gops}/24) | "
            f"mov_cv={row['moving_flow_cv']:.3f} | sps_uniq={len(hdrs)} | bad_d={chk['bad_deltas']} dec_err={chk['decode_errors']}",
            flush=True,
        )
    print("STUDY 028 COMPLETE.", flush=True)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()

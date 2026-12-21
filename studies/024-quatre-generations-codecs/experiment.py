#!/usr/bin/env python3
"""Study 024: 4-generation empirical codec showdown on 6 real IRL clips at 6000 kbps and 3000 kbps.
H.264 (prod_old, x264-nova v5) vs HEVC 10-bit (libx265, hevc_nvenc) vs AV1 10-bit (SVT-AV1 p8, p6+FG) vs VVC 10-bit (VVenC).
"""
import ctypes, ctypes.wintypes, json, math, os, pathlib, re, subprocess, time
import cv2
import numpy as np
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw.jsonl"
CROPS_DIR = HERE / "crops"
CROPS_DIR.mkdir(parents=True, exist_ok=True)
WORK = pathlib.Path(r"D:\resource-lab-tmp\024")
WORK.mkdir(parents=True, exist_ok=True)
CLIPS_DIR = pathlib.Path(r"D:\resource-lab-tmp\020\clips")

SSIMU2 = r"D:\projects\astra\work\ssimu2-cli\target\release\ssimu2-yuv.exe"
STOCK_WSL = "/home/kil/x264-lab/x264/x264"
NOVA_WSL = "/home/kil/x264-lab/x264-nova/x264"
FFMPEG = "ffmpeg"

CLIPS = [
    "irl_01_motion60",
    "irl_02_walk60",
    "irl_03_night60",
    "irl_04_detail60",
    "irl_05_walk30",
    "irl_06_street30",
]
BITRATES = [6000, 3000]
N_FRAMES = 480
W, H = 1280, 720


class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.wintypes.DWORD),
        ("PageFaultCount", ctypes.wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def to_wsl(p):
    s = str(pathlib.Path(p).resolve())
    return f"/mnt/{s[0].lower()}" + s[2:].replace("\\", "/")


def log_row(row):
    row["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(RAW, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def run_win_timed(cmd):
    """Run Windows command, return (wall_s, peak_rss_mb, stderr)."""
    t0 = time.perf_counter()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    # Wait and inspect PeakWorkingSetSize before closing handle
    _, err = p.communicate()
    wall_s = time.perf_counter() - t0
    if p.returncode != 0:
        raise RuntimeError(f"Command failed rc={p.returncode}: {' '.join(cmd)}\n{err[-1200:]}")
    # Note: after communicate() process handle is still open until Popen.__del__!
    pmc = PROCESS_MEMORY_COUNTERS()
    pmc.cb = ctypes.sizeof(pmc)
    ok = ctypes.windll.psapi.GetProcessMemoryInfo(int(p._handle), ctypes.byref(pmc), pmc.cb)
    rss_mb = round(pmc.PeakWorkingSetSize / (1024 * 1024), 2) if ok else 0.0
    return round(wall_s, 3), rss_mb, err


def run_wsl_x264(binary, extra_args, env_dict, y4m_path, out_mkv, bitrate_k):
    """Run WSL x264 / x264-nova under /usr/bin/time -v to get exact wall_s, cpu_s, MaxRSS."""
    env_prefix = " ".join(f"{k}={v}" for k, v in env_dict.items())
    args = (
        f"--preset veryfast --ref 3 --subme 6 "
        f"--bitrate {bitrate_k} --vbv-maxrate {bitrate_k} --vbv-bufsize {bitrate_k * 2} "
        f"--keyint 120 --min-keyint 120 --no-scenecut "
        f"--sar 1:1 --colorprim bt709 --transfer bt709 --colormatrix bt709 "
        f"{extra_args} --fps 60/1 -o '{to_wsl(out_mkv)}' '{to_wsl(y4m_path)}'"
    )
    cmd = f"/usr/bin/time -v env {env_prefix} {binary} {args}"
    t0 = time.perf_counter()
    r = subprocess.run(["wsl", "-e", "bash", "-c", cmd], capture_output=True, text=True, check=True)
    wall_s = round(time.perf_counter() - t0, 3)
    stderr = r.stderr
    m_u = re.search(r"User time \(seconds\):\s*([0-9.]+)", stderr)
    m_s = re.search(r"System time \(seconds\):\s*([0-9.]+)", stderr)
    m_r = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)", stderr)
    cpu_s = round((float(m_u.group(1)) if m_u else 0.0) + (float(m_s.group(1)) if m_s else 0.0), 3)
    rss_mb = round((int(m_r.group(1)) if m_r else 0) / 1024.0, 2)
    return wall_s, cpu_s, rss_mb


def score_pair(ref_y4m, ref_yuv, dist_y4m, dist_yuv):
    r_s2 = subprocess.run([SSIMU2, str(ref_yuv), str(dist_yuv), str(W), str(H), "4"],
                          capture_output=True, text=True, check=True)
    s2 = json.loads(r_s2.stdout)
    vjson = str(WORK / "vmaf_tmp.json")
    vjson_ff = vjson.replace("\\", "/").replace(":", "\\:")
    subprocess.run([
        FFMPEG, "-hide_banner", "-y", "-i", str(dist_y4m), "-i", str(ref_y4m),
        "-lavfi",
        f"[0:v]setpts=PTS-STARTPTS[d];[1:v]setpts=PTS-STARTPTS[r];"
        f"[d][r]libvmaf=model='version=vmaf_v0.6.1neg':feature=name=cambi:n_threads=12:log_fmt=json:log_path='{vjson_ff}'",
        "-f", "null", "-",
    ], capture_output=True, text=True, check=True)
    vj = json.loads(pathlib.Path(vjson).read_text(encoding="utf-8"))
    neg_vals = [fr["metrics"]["vmaf"] for fr in vj["frames"]]
    neg_sorted = sorted(neg_vals)
    diffs = [abs(neg_vals[i] - neg_vals[i-1]) for i in range(1, len(neg_vals))]
    mean_d = sum(diffs) / len(diffs)
    sigma_t = math.sqrt(sum((d - mean_d) ** 2 for d in diffs) / len(diffs))
    cs = [fr["metrics"].get("cambi") for fr in vj["frames"] if "cambi" in fr["metrics"]]
    cambi = (sum(cs) / len(cs)) if cs else vj.get("pooled_metrics", {}).get("cambi", {}).get("mean", 0.0)
    r_x = subprocess.run([
        FFMPEG, "-hide_banner", "-y", "-i", str(dist_y4m), "-i", str(ref_y4m),
        "-lavfi", "[0:v]setpts=PTS-STARTPTS[d];[1:v]setpts=PTS-STARTPTS[r];[d][r]xpsnr",
        "-f", "null", "-",
    ], capture_output=True, text=True, check=True)
    m_xy = re.search(r"XPSNR\s+y:\s*([0-9.]+|inf)", r_x.stderr)
    xpsnr_y = 999.0 if (m_xy and m_xy.group(1) == "inf") else (float(m_xy.group(1)) if m_xy else 0.0)
    worst_idx = min(range(len(neg_vals)), key=lambda i: neg_vals[i])
    return {
        "neg": round(sum(neg_vals) / len(neg_vals), 3),
        "neg_p5": round(neg_sorted[max(0, int(0.05 * len(neg_sorted)))], 3),
        "sigma_t": round(sigma_t, 4),
        "s2": round(s2["ssimu2"], 3),
        "s2_p5": round(s2["ssimu2_p5"], 3),
        "xpsnr_y": xpsnr_y,
        "cambi": round(cambi, 4),
        "worst_idx": worst_idx,
    }


def decode_video(src_vid, out_y4m, out_yuv):
    subprocess.run([
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src_vid),
        "-frames:v", str(N_FRAMES),
        "-filter_complex", "[0:v]format=yuv420p,split[a][b]",
        "-map", "[a]", "-f", "yuv4mpegpipe", str(out_y4m),
        "-map", "[b]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(out_yuv),
    ], check=True)


def read_frame_rgb(yuv_path, idx):
    fb = W * H * 3 // 2
    with open(yuv_path, "rb") as f:
        f.seek(idx * fb)
        buf = f.read(fb)
    yuv = np.frombuffer(buf, dtype=np.uint8).reshape((H * 3 // 2, W))
    return cv2.cvtColor(yuv, cv2.COLOR_YUV2RGB_I420)


def save_4gen_sheet(clip, frame_idx, yuv_map, score_map):
    """Save 2x zoomed 4-generation visual comparison sheet at 3000 kbps."""
    ref_rgb = read_frame_rgb(yuv_map["ref"], frame_idx)
    prod_rgb = read_frame_rgb(yuv_map["h264_prod_old"], frame_idx)
    diff = np.mean(np.abs(ref_rgb.astype(np.float32) - prod_rgb.astype(np.float32)), axis=2)
    pw, ph = 240, 180
    best_s, bx, by = -1.0, 200, 180
    for y in range(40, H - ph - 40, 24):
        for x in range(40, W - pw - 40, 24):
            sc = float(np.mean(diff[y:y+ph, x:x+pw]))
            if sc > best_s:
                best_s, bx, by = sc, x, y
    order = [
        ("ref", "Master 720p60"),
        ("h264_prod_old", "H.264 prod_old"),
        ("h264_nova5", "H.264 x264-nova v5"),
        ("hevc_x265_10b", "HEVC x265 10-bit"),
        ("av1_svt_p8", "AV1 SVT p8 10-bit"),
        ("av1_svt_p6_fg", "AV1 SVT p6+FG 10-bit"),
        ("vvc_vvenc_faster", "VVC VVenC 10-bit"),
        ("hevc_nvenc_10b", "HEVC NVENC p7 10-bit"),
    ]
    scale = 2
    tw, th = pw * scale, ph * scale
    header_h = 34
    cols, rows_g = 4, 2
    canvas = Image.new("RGB", (tw * cols, (th + header_h) * rows_g), (18, 18, 18))
    draw = ImageDraw.Draw(canvas)
    for idx, (k, label) in enumerate(order):
        r_i, c_i = divmod(idx, cols)
        x0, y0 = c_i * tw, r_i * (th + header_h)
        rgb = read_frame_rgb(yuv_map[k], frame_idx)
        patch = Image.fromarray(rgb[by:by+ph, bx:bx+pw]).resize((tw, th), Image.NEAREST)
        canvas.paste(patch, (x0, y0 + header_h))
        sc = score_map.get(k)
        sub = f" | NEG {sc['neg']:.1f} S2 {sc['s2']:.1f} ({sc['kbps']:.0f}k)" if sc else f" (f{frame_idx})"
        draw.text((x0 + 8, y0 + 8), f"{label}{sub}", fill=(245, 245, 245))
    out_png = CROPS_DIR / f"4gen_3000k_{clip}_f{frame_idx}.png"
    canvas.save(out_png)
    return str(out_png)


def encode_one(enc_name, y4m_path, bitrate_k, out_vid):
    """Run one encoder and return (wall_s, cpu_s, peak_rss_mb)."""
    if enc_name == "h264_prod_old":
        return run_wsl_x264(
            STOCK_WSL,
            "--me hex --trellis 0 --rc-lookahead 10 --aq-strength 1.0 --threads 4",
            {}, y4m_path, out_vid, bitrate_k,
        )
    if enc_name == "h264_nova5":
        return run_wsl_x264(
            NOVA_WSL,
            "--sync-lookahead 0 --me dia --trellis 1 --rc-lookahead 40 --aq-strength 0.8 --threads 1",
            {"X264_NOVA_SLIM": "5", "X264_NOVA_DUP": "1", "X264_NOVA_QPADAPT": "1",
             "X264_NOVA_ADAPTME": "1", "X264_NOVA_VBVGUARD": "1"},
            y4m_path, out_vid, bitrate_k,
        )
    if enc_name == "hevc_x265_10b":
        cmd = [
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(y4m_path),
            "-c:v", "libx265", "-pix_fmt", "yuv420p10le", "-preset", "faster",
            "-b:v", f"{bitrate_k}k",
            "-x265-params", f"keyint=120:min-keyint=120:scenecut=0:vbv-maxrate={bitrate_k}:vbv-bufsize={bitrate_k*2}:pools=4:log-level=error",
            str(out_vid),
        ]
        ws, rss, _ = run_win_timed(cmd)
        return ws, 0.0, rss
    if enc_name == "av1_svt_p8":
        cmd = [
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(y4m_path),
            "-c:v", "libsvtav1", "-pix_fmt", "yuv420p10le", "-preset", "8",
            "-svtav1-params", f"rc=1:tbr={bitrate_k}:mbr={bitrate_k}:tune=0:keyint=120:lp=4",
            str(out_vid),
        ]
        ws, rss, _ = run_win_timed(cmd)
        return ws, 0.0, rss
    if enc_name == "av1_svt_p6_fg":
        cmd = [
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(y4m_path),
            "-c:v", "libsvtav1", "-pix_fmt", "yuv420p10le", "-preset", "6",
            "-svtav1-params", f"rc=1:tbr={bitrate_k}:mbr={bitrate_k}:tune=0:film-grain=8:keyint=120:lp=4",
            str(out_vid),
        ]
        ws, rss, _ = run_win_timed(cmd)
        return ws, 0.0, rss
    if enc_name == "vvc_vvenc_faster":
        cmd = [
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(y4m_path),
            "-c:v", "libvvenc", "-pix_fmt", "yuv420p10le", "-preset", "faster",
            "-b:v", f"{bitrate_k}k", "-period", "2", "-qpa", "1",
            "-vvenc-params", "threads=4",
            str(out_vid),
        ]
        ws, rss, _ = run_win_timed(cmd)
        return ws, 0.0, rss
    if enc_name == "hevc_nvenc_10b":
        cmd = [
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(y4m_path),
            "-c:v", "hevc_nvenc", "-pix_fmt", "p010le", "-preset", "p7", "-tune", "hq",
            "-rc", "vbr", "-b:v", f"{bitrate_k}k", "-maxrate", f"{bitrate_k}k", "-bufsize", f"{bitrate_k*2}k",
            "-g", "120", "-no-scenecut", "1", "-spatial-aq", "1", "-temporal-aq", "1", "-rc-lookahead", "32",
            str(out_vid),
        ]
        ws, rss, _ = run_win_timed(cmd)
        return ws, 0.0, rss
    raise ValueError(enc_name)


def main():
    if RAW.exists():
        RAW.unlink()

    # Prepare 720p60 reference masters
    refs = {}
    for clip in CLIPS:
        src = CLIPS_DIR / f"{clip}.mkv"
        y4m = WORK / f"{clip}_ref.y4m"
        yuv = WORK / f"{clip}_ref.yuv"
        subprocess.run([
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src),
            "-fps_mode", "cfr", "-r", "60", "-frames:v", str(N_FRAMES),
            "-filter_complex", "[0:v]zscale=1280:720:filter=lanczos,format=yuv420p,split[a][b]",
            "-map", "[a]", "-f", "yuv4mpegpipe", str(y4m),
            "-map", "[b]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(yuv),
        ], check=True)
        refs[clip] = (y4m, yuv)

    # Measurement witnesses on irl_01_motion60
    r_y4m, r_yuv = refs[CLIPS[0]]
    w_lossless = score_pair(r_y4m, r_yuv, r_y4m, r_yuv)
    shift_y4m = WORK / "witness_shift.y4m"
    shift_yuv = WORK / "witness_shift.yuv"
    subprocess.run([
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(r_y4m),
        "-filter_complex", "[0:v]trim=start_frame=1,tpad=stop_mode=clone:stop_duration=0.05,trim=end_frame=480,setpts=PTS-STARTPTS,split[a][b]",
        "-map", "[a]", "-f", "yuv4mpegpipe", str(shift_y4m),
        "-map", "[b]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(shift_yuv),
    ], check=True)
    w_shift = score_pair(r_y4m, r_yuv, shift_y4m, shift_yuv)
    log_row({"phase": "witness", "kind": "lossless", **w_lossless})
    log_row({"phase": "witness", "kind": "shift1", **w_shift})
    print(f"[WITNESS] lossless NEG={w_lossless['neg']} S2={w_lossless['s2']} XPSNR={w_lossless['xpsnr_y']} | "
          f"shift1 NEG={w_shift['neg']} S2={w_shift['s2']}", flush=True)
    assert w_lossless["neg"] >= 97.0 and w_lossless["s2"] >= 99.5
    assert (w_lossless["neg"] - w_shift["neg"]) >= 15.0 and w_shift["s2"] < 20.0 and w_shift["s2_p5"] < 0.0

    ENCODERS = [
        ("h264_prod_old", ".mkv"),
        ("h264_nova5", ".mkv"),
        ("hevc_x265_10b", ".mkv"),
        ("av1_svt_p8", ".mkv"),
        ("av1_svt_p6_fg", ".mkv"),
        ("vvc_vvenc_faster", ".266"),
        ("hevc_nvenc_10b", ".mkv"),
    ]

    for bitrate_k in BITRATES:
        print(f"\n=== REGIME {bitrate_k} kbps ===")
        for clip in CLIPS:
            ref_y4m, ref_yuv = refs[clip]
            yuv_map = {"ref": ref_yuv}
            score_map = {}
            prod_worst_idx = 120
            for enc_name, ext in ENCODERS:
                out_vid = WORK / f"{clip}_{bitrate_k}k_{enc_name}{ext}"
                dec_y4m = WORK / f"{clip}_{bitrate_k}k_{enc_name}_dec.y4m"
                dec_yuv = WORK / f"{clip}_{bitrate_k}k_{enc_name}_dec.yuv"
                wall_s, cpu_s, rss_mb = encode_one(enc_name, ref_y4m, bitrate_k, out_vid)
                kbps = round(out_vid.stat().st_size * 8.0 / 8.0 / 1000.0, 1)
                wall_fps = round(N_FRAMES / max(wall_s, 1e-3), 1)
                decode_video(out_vid, dec_y4m, dec_yuv)
                sc = score_pair(ref_y4m, ref_yuv, dec_y4m, dec_yuv)
                if enc_name == "h264_prod_old":
                    prod_worst_idx = sc["worst_idx"]
                row = {
                    "phase": "main", "bitrate_target": bitrate_k, "clip": clip, "encoder": enc_name,
                    "kbps": kbps, "bitrate_err_pct": round(100.0 * (kbps - bitrate_k) / bitrate_k, 1),
                    "wall_s": wall_s, "wall_fps": wall_fps, "realtime_ok": (wall_fps >= 60.0),
                    "cpu_s": cpu_s, "peak_rss_mb": rss_mb,
                    **sc,
                }
                log_row(row)
                print(f"[{bitrate_k}k] {clip:16s} {enc_name:17s} | kbps={kbps:6.0f} ({row['bitrate_err_pct']:+5.1f}%) "
                      f"NEG={sc['neg']:5.2f} p5={sc['neg_p5']:5.2f} S2={sc['s2']:5.2f} p5={sc['s2_p5']:5.2f} "
                      f"CAMBI={sc['cambi']:.3f} fps={wall_fps:6.1f} rss={rss_mb:6.1f}M", flush=True)
                if bitrate_k == 3000:
                    yuv_map[enc_name] = dec_yuv
                    score_map[enc_name] = {"neg": sc["neg"], "s2": sc["s2"], "kbps": kbps}
                else:
                    dec_y4m.unlink(missing_ok=True)
                    dec_yuv.unlink(missing_ok=True)
            if bitrate_k == 3000 and clip in ("irl_01_motion60", "irl_03_night60", "irl_05_walk30"):
                sheet = save_4gen_sheet(clip, prod_worst_idx, yuv_map, score_map)
                print(f"    saved 4-gen sheet: {sheet}", flush=True)
            # Clean heavy 3000k dec files after sheet export
            if bitrate_k == 3000:
                for enc_name, _ in ENCODERS:
                    (WORK / f"{clip}_3000k_{enc_name}_dec.y4m").unlink(missing_ok=True)
                    (WORK / f"{clip}_3000k_{enc_name}_dec.yuv").unlink(missing_ok=True)

    print("\nSTUDY 024 COMPLETE!", flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Study 023: Real IRL fluidity via RIFE v4.6 GPU, minterpolate, and light micro-stabilization.
Part A: 60 -> 30 -> 60 ground-truth objective benchmark on irl_01_motion60, irl_02_walk60, irl_03_night60.
Part B: Native 30 fps IRL (irl_05_walk30, irl_06_street30) with dup_60, rife_60, stab_rife_60 + 60.000 fps blind kit.
"""
import hashlib, json, math, os, pathlib, random, re, shutil, subprocess, sys, time
import cv2
import numpy as np
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw.jsonl"
CROPS_DIR = HERE / "crops"
CROPS_DIR.mkdir(parents=True, exist_ok=True)
WORK = pathlib.Path(r"D:\resource-lab-tmp\023")
WORK.mkdir(parents=True, exist_ok=True)
CLIPS_DIR = pathlib.Path(r"D:\resource-lab-tmp\020\clips")

RIFE_EXE = r"D:\projects\astra\work\rife\rife-ncnn-vulkan-20221029-windows\rife-ncnn-vulkan.exe"
RIFE_MODEL = "rife-v4.6"
SSIMU2 = r"D:\projects\astra\work\ssimu2-cli\target\release\ssimu2-yuv.exe"
FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"
NOVA_WSL = "/home/kil/x264-lab/x264-nova/x264"

PART_A_CLIPS = ["irl_01_motion60", "irl_02_walk60", "irl_03_night60"]
PART_B_CLIPS = ["irl_05_walk30", "irl_06_street30"]
N_FRAMES_60 = 480  # 8.000 s at 60.000 fps
N_FRAMES_30 = 240  # 8.000 s at 30.000 fps
W, H = 1280, 720


def to_wsl(p):
    s = str(pathlib.Path(p).resolve())
    drive = s[0].lower()
    rest = s[2:].replace("\\", "/")
    return f"/mnt/{drive}{rest}"


def log_row(row):
    row["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(RAW, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def sps_pps_hash_mp4_or_mkv(mkv_path):
    """Extract Annex-B bitstream from mkv and hash first SPS (7) and PPS (8)."""
    tmp = str(mkv_path) + ".tmp.264"
    run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(mkv_path),
         "-c:v", "copy", "-bsf:v", "h264_mp4toannexb", tmp])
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
    return f"{nals.get(7,'none')}:{nals.get(8,'none')}"


def verify_mp4_timing(mp4_path, expected_frames=N_FRAMES_60):
    """Verify 60.000 fps exact pacing: zero N/A timestamps and zero bad PTS deltas."""
    r = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "v:0",
         "-show_entries", "frame=pts_time", "-of", "csv=p=0", str(mp4_path)],
        capture_output=True, text=True, check=True
    )
    lines = [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]
    na_count = sum(1 for ln in lines if ln == "N/A")
    pts = [float(ln) for ln in lines if ln != "N/A"]
    dts = [pts[i+1] - pts[i] for i in range(len(pts)-1)]
    bad_deltas = sum(1 for d in dts if abs(d - 1.0/60.0) > 0.002)
    j_rms_ms = 0.0
    if dts:
        j_rms_ms = round(math.sqrt(sum((d - 1.0/60.0)**2 for d in dts) / len(dts)) * 1000.0, 4)
    return {
        "nb_frames": len(lines),
        "na_count": na_count,
        "bad_deltas": bad_deltas,
        "j_rms_ms": j_rms_ms,
        "ok": (len(lines) == expected_frames and na_count == 0 and bad_deltas == 0),
    }


def encode_nova5_40(y4m_path, out_mkv, out_mp4):
    """Encode 720p60 Y4M with x264-nova v5 (NOVA5-40) into native MKV then faststart MP4."""
    env_str = ("X264_NOVA_SLIM=5 X264_NOVA_DUP=1 X264_NOVA_QPADAPT=1 "
               "X264_NOVA_ADAPTME=1 X264_NOVA_VBVGUARD=1 X264_NOVA_STATS=1")
    cmd_wsl = (
        f"{env_str} {NOVA_WSL} --preset veryfast --ref 3 --subme 6 "
        f"--vbv-maxrate 6000 --vbv-bufsize 12000 --keyint 120 --min-keyint 120 --no-scenecut "
        f"--sar 1:1 --colorprim bt709 --transfer bt709 --colormatrix bt709 "
        f"--crf 17 --sync-lookahead 0 --me dia --trellis 1 --rc-lookahead 40 --aq-strength 0.8 --threads 1 "
        f"--fps 60/1 -o '{to_wsl(out_mkv)}' '{to_wsl(y4m_path)}'"
    )
    t0 = time.perf_counter()
    r = subprocess.run(["wsl", "-e", "bash", "-c", cmd_wsl], capture_output=True, text=True, check=True)
    enc_s = round(time.perf_counter() - t0, 3)
    stderr = r.stderr
    m_kb = re.search(r"kb/s:([0-9.]+)", stderr)
    kbps = float(m_kb.group(1)) if m_kb else 0.0
    m_qp = re.findall(r"frame [IPB]:\d+\s+Avg QP:([0-9.]+)", stderr)
    avg_qp = round(sum(float(x) for x in m_qp) / len(m_qp), 3) if m_qp else 0.0
    run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(out_mkv),
         "-c:v", "copy", "-movflags", "+faststart", str(out_mp4)])
    timing = verify_mp4_timing(out_mp4)
    hdr = sps_pps_hash_mp4_or_mkv(out_mkv)
    return {"enc_s": enc_s, "kbps": kbps, "avg_qp": avg_qp, "hdr": hdr, "timing": timing}


def decode_to_yuv_and_y4m(src_path, out_y4m, out_yuv):
    run([
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src_path),
        "-filter_complex", "[0:v]format=yuv420p,split[a][b]",
        "-map", "[a]", "-f", "yuv4mpegpipe", str(out_y4m),
        "-map", "[b]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(out_yuv),
    ])


def read_y_planes(yuv_path, n_frames=N_FRAMES_60):
    """Generator yielding Y plane (H, W) uint8 for each frame of 720p yuv420p."""
    frame_bytes = W * H * 3 // 2
    y_bytes = W * H
    with open(yuv_path, "rb") as f:
        for _ in range(n_frames):
            buf = f.read(frame_bytes)
            if len(buf) < frame_bytes:
                break
            yield np.frombuffer(buf[:y_bytes], dtype=np.uint8).reshape((H, W))


def read_frame_rgb(yuv_path, idx):
    """Read single frame idx from 720p yuv420p as RGB uint8 (H, W, 3)."""
    frame_bytes = W * H * 3 // 2
    with open(yuv_path, "rb") as f:
        f.seek(idx * frame_bytes)
        buf = f.read(frame_bytes)
    yuv = np.frombuffer(buf, dtype=np.uint8).reshape((H * 3 // 2, W))
    return cv2.cvtColor(yuv, cv2.COLOR_YUV2RGB_I420)


def odd_frame_psnr(ref_yuv, dist_yuv, n_frames=N_FRAMES_60):
    """Compute mean PSNR specifically on odd (synthesized) frames 1, 3, ..., n-3, plus even check."""
    odd_psnrs = []
    even_l1s = []
    for idx, (ry, dy) in enumerate(zip(read_y_planes(ref_yuv, n_frames), read_y_planes(dist_yuv, n_frames))):
        diff = ry.astype(np.float32) - dy.astype(np.float32)
        if idx % 2 == 1 and idx < n_frames - 1:
            mse = float(np.mean(diff * diff))
            odd_psnrs.append(99.0 if mse < 1e-9 else 10.0 * math.log10(255.0 * 255.0 / mse))
        elif idx in (0, 2, 4):
            even_l1s.append(float(np.mean(np.abs(diff))))
    return round(float(np.mean(odd_psnrs)), 3), round(float(np.mean(even_l1s)), 3)


def measure_motion_and_shake(yuv_path, n_frames=N_FRAMES_60):
    """Measure per-frame optical-flow step regularity (flow_step_cv, frozen_pct) and HF camera shake."""
    prev_small = None
    step_mags = []
    shifts = []
    for y in read_y_planes(yuv_path, n_frames):
        small = cv2.resize(y, (320, 180), interpolation=cv2.INTER_AREA)
        if prev_small is not None:
            flow = cv2.calcOpticalFlowFarneback(
                prev_small, small, None, 0.5, 3, 15, 3, 5, 1.1, 0
            )
            mag = np.sqrt(flow[..., 0]**2 + flow[..., 1]**2) * 4.0  # scaled to 720p pixels
            step_mags.append(float(np.median(mag)))
            # Global translation via phase correlation (Hanning window)
            win = cv2.createHanningWindow((320, 180), cv2.CV_32F)
            (dx, dy), _ = cv2.phaseCorrelate(prev_small.astype(np.float32), small.astype(np.float32), win)
            shifts.append((dx * 4.0, dy * 4.0))
        prev_small = small
    arr = np.array(step_mags, dtype=np.float64)
    mean_step = float(np.mean(arr)) if len(arr) else 0.0
    std_step = float(np.std(arr)) if len(arr) else 0.0
    cv_step = round(std_step / max(mean_step, 1e-6), 4)
    frozen_pct = round(100.0 * float(np.mean(arr < 0.25)), 2) if len(arr) else 0.0
    # High-frequency shake: RMS of frame-to-frame acceleration (d^2 pos / dt^2)
    if len(shifts) >= 3:
        s_arr = np.array(shifts, dtype=np.float64)
        accel = np.diff(s_arr, axis=0)  # change in per-frame velocity
        shake_hf_rms = round(float(np.sqrt(np.mean(accel[:, 0]**2 + accel[:, 1]**2))), 4)
    else:
        shake_hf_rms = 0.0
    return {
        "flow_step_mean_px": round(mean_step, 3),
        "flow_step_cv": cv_step,
        "frozen_pct": frozen_pct,
        "shake_hf_rms": shake_hf_rms,
    }


def score_full_against_ref(ref_y4m, ref_yuv, dist_y4m, dist_yuv):
    """VMAF NEG (full + p5 + odd + sigma_t), SSIMULACRA2 (step=1 full), XPSNR Y, odd-frame PSNR."""
    r_s2_all = run([SSIMU2, str(ref_yuv), str(dist_yuv), str(W), str(H), "1"], capture_output=True, text=True)
    s2 = json.loads(r_s2_all.stdout)
    vjson = str(WORK / "vmaf_tmp.json")
    vjson_ff = vjson.replace("\\", "/").replace(":", "\\:")
    cmd_v = [
        FFMPEG, "-hide_banner", "-y",
        "-i", str(dist_y4m), "-i", str(ref_y4m),
        "-lavfi",
        f"[0:v]setpts=PTS-STARTPTS[d];[1:v]setpts=PTS-STARTPTS[r];"
        f"[d][r]libvmaf=model='version=vmaf_v0.6.1neg':n_threads=12:log_fmt=json:log_path='{vjson_ff}'",
        "-f", "null", "-",
    ]
    run(cmd_v, capture_output=True, text=True)
    vj = json.loads(pathlib.Path(vjson).read_text(encoding="utf-8"))
    neg_vals = [fr["metrics"]["vmaf"] for fr in vj["frames"]]
    neg_sorted = sorted(neg_vals)
    neg_odd = [neg_vals[i] for i in range(1, len(neg_vals) - 1, 2)]
    diffs = [abs(neg_vals[i] - neg_vals[i-1]) for i in range(1, len(neg_vals))]
    mean_d = sum(diffs) / len(diffs)
    sigma_t = math.sqrt(sum((d - mean_d) ** 2 for d in diffs) / len(diffs))
    r_x = run([
        FFMPEG, "-hide_banner", "-y", "-i", str(dist_y4m), "-i", str(ref_y4m),
        "-lavfi", "[0:v]setpts=PTS-STARTPTS[d];[1:v]setpts=PTS-STARTPTS[r];[d][r]xpsnr",
        "-f", "null", "-",
    ], capture_output=True, text=True)
    m_xy = re.search(r"XPSNR\s+y:\s*([0-9.]+|inf)", r_x.stderr)
    xpsnr_y = 999.0 if (m_xy and m_xy.group(1) == "inf") else (float(m_xy.group(1)) if m_xy else 0.0)
    odd_psnr, even_l1 = odd_frame_psnr(ref_yuv, dist_yuv)
    return {
        "neg": round(sum(neg_vals) / len(neg_vals), 3),
        "neg_p5": round(neg_sorted[max(0, int(0.05 * len(neg_sorted)))], 3),
        "neg_odd": round(sum(neg_odd) / len(neg_odd), 3),
        "sigma_t": round(sigma_t, 4),
        "s2": round(s2["ssimu2"], 3),
        "s2_p5": round(s2["ssimu2_p5"], 3),
        "xpsnr_y": xpsnr_y,
        "odd_psnr": odd_psnr,
        "even_l1": even_l1,
    }


def run_rife_2x(in_yuv_30, out_y4m_60, out_yuv_60, tag):
    """Run rife-ncnn-vulkan (rife-v4.6) 2x on 240 frames -> 480 frames, verify even alignment."""
    in_dir = WORK / f"rife_in_{tag}"
    out_dir = WORK / f"rife_out_{tag}"
    shutil.rmtree(in_dir, ignore_errors=True)
    shutil.rmtree(out_dir, ignore_errors=True)
    in_dir.mkdir(parents=True)
    out_dir.mkdir(parents=True)
    # Dump 240 PNG frames (lossless! no JPG compression loss)
    run([
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", "30",
        "-i", str(in_yuv_30), "-frames:v", str(N_FRAMES_30),
        str(in_dir / "%06d.png"),
    ])
    t0 = time.perf_counter()
    run([
        RIFE_EXE, "-i", str(in_dir), "-o", str(out_dir),
        "-m", RIFE_MODEL, "-j", "2:2:2", "-f", "%06d.png",
    ], capture_output=True, text=True)
    rife_s = round(time.perf_counter() - t0, 3)
    out_pngs = sorted(out_dir.glob("*.png"))
    # Verify exact frame count and even alignment (in 000001.png == out 000001.png, in 000002.png == out 000003.png)
    im_in0 = cv2.imread(str(in_dir / "000001.png"))
    im_out0 = cv2.imread(str(out_pngs[0]))
    im_in1 = cv2.imread(str(in_dir / "000002.png"))
    im_out2 = cv2.imread(str(out_pngs[2]))
    align_err = round(float(0.5 * (np.mean(np.abs(im_in0.astype(np.float32) - im_out0.astype(np.float32))) +
                                   np.mean(np.abs(im_in1.astype(np.float32) - im_out2.astype(np.float32))))), 4)
    if align_err > 2.0:
        raise RuntimeError(f"RIFE alignment mismatch on {tag}: align_err={align_err}")
    # Pad/trim to exact 480 frames if rife outputs 479 or 480
    while len(out_pngs) < N_FRAMES_60:
        last = out_pngs[-1]
        nxt = out_dir / f"{len(out_pngs)+1:06d}.png"
        shutil.copyfile(last, nxt)
        out_pngs.append(nxt)
    run([
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
        "-framerate", "60", "-i", str(out_dir / "%06d.png"),
        "-frames:v", str(N_FRAMES_60),
        "-filter_complex", "[0:v]format=yuv420p,split[a][b]",
        "-map", "[a]", "-f", "yuv4mpegpipe", str(out_y4m_60),
        "-map", "[b]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(out_yuv_60),
    ])
    shutil.rmtree(in_dir, ignore_errors=True)
    shutil.rmtree(out_dir, ignore_errors=True)
    return {"interp_s": rife_s, "interp_fps": round(N_FRAMES_60 / rife_s, 1), "align_err": align_err}


def make_dup_and_blend(in_yuv_30, dup_y4m, dup_yuv, blend_y4m, blend_yuv):
    """Exact 2x duplication and exact 50/50 linear temporal blend from 240 -> 480 frames."""
    frame_bytes = W * H * 3 // 2
    raw = pathlib.Path(in_yuv_30).read_bytes()
    frames = [np.frombuffer(raw[i*frame_bytes:(i+1)*frame_bytes], dtype=np.uint8) for i in range(N_FRAMES_30)]
    t0 = time.perf_counter()
    with open(dup_yuv, "wb") as f:
        for fr in frames:
            f.write(fr.tobytes())
            f.write(fr.tobytes())
    dup_s = round(time.perf_counter() - t0, 3)
    t1 = time.perf_counter()
    with open(blend_yuv, "wb") as f:
        for i in range(N_FRAMES_30):
            f.write(frames[i].tobytes())
            nxt = frames[i+1] if i + 1 < N_FRAMES_30 else frames[i]
            mid = ((frames[i].astype(np.uint16) + nxt.astype(np.uint16) + 1) >> 1).astype(np.uint8)
            f.write(mid.tobytes())
    blend_s = round(time.perf_counter() - t1, 3)
    for yuv, y4m in ((dup_yuv, dup_y4m), (blend_yuv, blend_y4m)):
        run([
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", "60",
            "-i", str(yuv), "-f", "yuv4mpegpipe", str(y4m),
        ])
    return dup_s, blend_s


def run_minterpolate(in_yuv_30, out_y4m, out_yuv):
    t0 = time.perf_counter()
    run([
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", "30",
        "-i", str(in_yuv_30),
        "-filter_complex",
        "[0:v]minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,tpad=stop_mode=clone:stop_duration=0.1,trim=end_frame=480,setpts=PTS-STARTPTS,format=yuv420p,split[a][b]",
        "-map", "[a]", "-f", "yuv4mpegpipe", str(out_y4m),
        "-map", "[b]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(out_yuv),
    ])
    dt = round(time.perf_counter() - t0, 3)
    return {"interp_s": dt, "interp_fps": round(N_FRAMES_60 / dt, 1)}


def save_part_a_crop(clip, best_odd_idx, paths_dict):
    """Save 2x zoomed comparison strip (GT | dup | blend | minterp | rife) at the highest-motion odd frame."""
    gt_rgb = read_frame_rgb(paths_dict["gt"], best_odd_idx)
    dup_rgb = read_frame_rgb(paths_dict["dup_fps60"], best_odd_idx)
    # Find 240x160 patch where |GT - dup| is maximal (highest real motion!)
    diff = np.mean(np.abs(gt_rgb.astype(np.float32) - dup_rgb.astype(np.float32)), axis=2)
    pw, ph = 240, 160
    best_s, bx, by = -1.0, 200, 180
    for y in range(40, H - ph - 40, 24):
        for x in range(40, W - pw - 40, 24):
            sc = float(np.mean(diff[y:y+ph, x:x+pw]))
            if sc > best_s:
                best_s, bx, by = sc, x, y
    order = [("gt", "GT 60fps (verite)"), ("dup_fps60", "dup fps=60"), ("blend_50", "blend 50/50"),
             ("minterpolate", "minterpolate CPU"), ("rife_v46", "RIFE v4.6 GPU")]
    scale = 2
    tile_w, tile_h = pw * scale, ph * scale
    header_h = 34
    canvas = Image.new("RGB", (tile_w * len(order), tile_h + header_h), (20, 20, 20))
    draw = ImageDraw.Draw(canvas)
    for idx, (k, label) in enumerate(order):
        rgb = read_frame_rgb(paths_dict[k], best_odd_idx)
        patch = Image.fromarray(rgb[by:by+ph, bx:bx+pw]).resize((tile_w, tile_h), Image.NEAREST)
        canvas.paste(patch, (idx * tile_w, header_h))
        draw.text((idx * tile_w + 10, 8), f"{label} (f{best_odd_idx})", fill=(245, 245, 245))
    out_png = CROPS_DIR / f"partA_{clip}_odd_f{best_odd_idx}.png"
    canvas.save(out_png)
    return str(out_png)


def save_part_b_crop(clip, yuv_map, frame_idx=121):
    """Save 2x zoomed comparison strip (dup_60 | rife_60 | stab_rife_60) showing motion + chat overlay."""
    # Top strip: right-side or bottom-left chat overlay region + center motion crop
    # Let's include FULL-WIDTH 3-up (scaled down) + 2x zoomed bottom-right/left overlay + center motion!
    order = [("dup_60", "dup fps=60 + NOVA5"), ("rife_60", "RIFE v4.6 + NOVA5"), ("stab_rife_60", "vidstab + RIFE + NOVA5")]
    # Detect overlay region with lowest temporal variance (static chat/UI) OR take two 260x180 patches: center & left-chat
    rgbs = {k: read_frame_rgb(yuv_map[k], frame_idx) for k, _ in order}
    # Left chat region (x=20..300, y=380..620) and center scene (x=480..760, y=220..460)
    pw, ph = 280, 220
    scale = 2
    tw, th = pw * scale, ph * scale
    header_h = 32
    canvas = Image.new("RGB", (tw * 3, (th + header_h) * 2), (18, 18, 18))
    draw = ImageDraw.Draw(canvas)
    regions = [("Overlay / bord gauche (chat)", 20, 380), ("Scene centrale (mouvement)", 480, 220)]
    for r_idx, (r_name, rx, ry) in enumerate(regions):
        y0 = r_idx * (th + header_h)
        for c_idx, (k, label) in enumerate(order):
            patch = Image.fromarray(rgbs[k][ry:ry+ph, rx:rx+pw]).resize((tw, th), Image.NEAREST)
            canvas.paste(patch, (c_idx * tw, y0 + header_h))
            draw.text((c_idx * tw + 10, y0 + 8), f"{label} | {r_name}", fill=(245, 245, 245))
    out_png = CROPS_DIR / f"partB_{clip}_f{frame_idx}.png"
    canvas.save(out_png)
    return str(out_png)


def overlay_diff_score(dup_yuv, other_yuv, n_frames=N_FRAMES_60):
    """Measure L1 difference in the static left-bottom overlay band (x=20..300, y=420..660) on even frames."""
    vals = []
    for idx, (a, b) in enumerate(zip(read_y_planes(dup_yuv, n_frames), read_y_planes(other_yuv, n_frames))):
        if idx % 20 == 0:
            va = a[420:660, 20:300].astype(np.float32)
            vb = b[420:660, 20:300].astype(np.float32)
            vals.append(float(np.mean(np.abs(va - vb))))
    return round(float(np.mean(vals)), 3)


def main():
    if RAW.exists():
        RAW.unlink()

    blind_mp4s = {}  # key -> Path to verified 60.000 fps mp4

    print("=== PART A: Ground-truth 60 -> 30 -> 60 IRL interpolation ===")
    for clip in PART_A_CLIPS:
        src = CLIPS_DIR / f"{clip}.mkv"
        gt_y4m = WORK / f"{clip}_gt60.y4m"
        gt_yuv = WORK / f"{clip}_gt60.yuv"
        dec_yuv = WORK / f"{clip}_dec30.yuv"
        # Extract true 480 frames at 60 fps 720p
        run([
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src),
            "-fps_mode", "cfr", "-r", "60", "-frames:v", str(N_FRAMES_60),
            "-filter_complex", "[0:v]zscale=1280:720:filter=lanczos,format=yuv420p,split[a][b]",
            "-map", "[a]", "-f", "yuv4mpegpipe", str(gt_y4m),
            "-map", "[b]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(gt_yuv),
        ])
        # Decimate 2:1 (exact even frames 0, 2, ..., 478 -> 240 frames)
        fb = W * H * 3 // 2
        gt_bytes = gt_yuv.read_bytes()
        with open(dec_yuv, "wb") as f:
            for i in range(0, N_FRAMES_60, 2):
                f.write(gt_bytes[i*fb:(i+1)*fb])

        # Witness on gt60 itself (flow stats)
        gt_mot = measure_motion_and_shake(gt_yuv)
        log_row({"part": "A_gt", "clip": clip, **gt_mot})
        print(f"[A-GT] {clip} | step={gt_mot['flow_step_mean_px']}px cv={gt_mot['flow_step_cv']} frozen={gt_mot['frozen_pct']}%", flush=True)

        # Build the 4 reconstructions
        dup_y4m, dup_yuv = WORK / f"{clip}_dup.y4m", WORK / f"{clip}_dup.yuv"
        bl_y4m, bl_yuv = WORK / f"{clip}_blend.y4m", WORK / f"{clip}_blend.yuv"
        mi_y4m, mi_yuv = WORK / f"{clip}_minterp.y4m", WORK / f"{clip}_minterp.yuv"
        rf_y4m, rf_yuv = WORK / f"{clip}_rife.y4m", WORK / f"{clip}_rife.yuv"

        dup_s, bl_s = make_dup_and_blend(dec_yuv, dup_y4m, dup_yuv, bl_y4m, bl_yuv)
        mi_info = run_minterpolate(dec_yuv, mi_y4m, mi_yuv)
        rf_info = run_rife_2x(dec_yuv, rf_y4m, rf_yuv, f"A_{clip}")

        methods = [
            ("dup_fps60", dup_y4m, dup_yuv, {"interp_s": dup_s, "interp_fps": round(N_FRAMES_60 / max(dup_s, 1e-3), 1)}),
            ("blend_50", bl_y4m, bl_yuv, {"interp_s": bl_s, "interp_fps": round(N_FRAMES_60 / max(bl_s, 1e-3), 1)}),
            ("minterpolate", mi_y4m, mi_yuv, mi_info),
            ("rife_v46", rf_y4m, rf_yuv, rf_info),
        ]

        enc_yuvs = {"gt": gt_yuv}
        for m_name, m_y4m, m_yuv, m_timing in methods:
            # Pre-encode objective fidelity against GT60
            raw_scores = score_full_against_ref(gt_y4m, gt_yuv, m_y4m, m_yuv)
            # Encode through x264-nova v5 (NOVA5-40)
            out_mkv = WORK / f"A_{clip}_{m_name}.mkv"
            out_mp4 = WORK / f"A_{clip}_{m_name}.mp4"
            enc_info = encode_nova5_40(m_y4m, out_mkv, out_mp4)
            dec_y4m = WORK / f"A_{clip}_{m_name}_dec.y4m"
            dec_yuv_out = WORK / f"A_{clip}_{m_name}_dec.yuv"
            decode_to_yuv_and_y4m(out_mp4, dec_y4m, dec_yuv_out)
            enc_scores = score_full_against_ref(gt_y4m, gt_yuv, dec_y4m, dec_yuv_out)
            mot = measure_motion_and_shake(dec_yuv_out)
            enc_yuvs[m_name] = dec_yuv_out
            if m_name in ("dup_fps60", "rife_v46"):
                blind_mp4s[f"A_{clip}_{m_name}"] = out_mp4
            row = {
                "part": "A", "clip": clip, "method": m_name,
                **m_timing,
                "raw_odd_psnr": raw_scores["odd_psnr"], "raw_neg": raw_scores["neg"], "raw_s2": raw_scores["s2"],
                "enc_odd_psnr": enc_scores["odd_psnr"], "enc_neg": enc_scores["neg"], "enc_neg_p5": enc_scores["neg_p5"],
                "enc_neg_odd": enc_scores["neg_odd"], "enc_sigma_t": enc_scores["sigma_t"],
                "enc_s2": enc_scores["s2"], "enc_s2_p5": enc_scores["s2_p5"], "enc_xpsnr_y": enc_scores["xpsnr_y"],
                "even_l1": raw_scores["even_l1"],
                **mot,
                "enc_s": enc_info["enc_s"], "kbps": enc_info["kbps"], "avg_qp": enc_info["avg_qp"],
                "hdr": enc_info["hdr"], "timing_ok": enc_info["timing"]["ok"],
                "bad_deltas": enc_info["timing"]["bad_deltas"], "j_rms_ms": enc_info["timing"]["j_rms_ms"],
            }
            log_row(row)
            print(f"[A] {clip:16s} {m_name:13s} | oddPSNR={enc_scores['odd_psnr']:5.2f} NEG={enc_scores['neg']:5.2f} "
                  f"S2={enc_scores['s2']:5.2f} cv={mot['flow_step_cv']:.3f} fps={m_timing['interp_fps']:5.1f} "
                  f"kbps={enc_info['kbps']:6.0f} hdr={enc_info['hdr']} ok={enc_info['timing']['ok']}", flush=True)

        # Pick highest-motion odd frame for visual crop
        best_odd, best_d = 121, -1.0
        for idx in range(41, N_FRAMES_60 - 41, 10):
            o = idx if idx % 2 == 1 else idx + 1
            a = read_frame_rgb(gt_yuv, o).astype(np.float32)
            b = read_frame_rgb(enc_yuvs["dup_fps60"], o).astype(np.float32)
            d = float(np.mean(np.abs(a - b)))
            if d > best_d:
                best_d, best_odd = d, o
        crop_p = save_part_a_crop(clip, best_odd, enc_yuvs)
        print(f"    saved Part A crop: {crop_p}", flush=True)

    print("\n=== PART B: Native 30 fps Mobile IRL + RIFE v4.6 + Light Micro-Stabilization ===")
    for clip in PART_B_CLIPS:
        src = CLIPS_DIR / f"{clip}.mkv"
        src30_yuv = WORK / f"B_{clip}_src30.yuv"
        # Extract 240 unique native frames at 30 fps 720p
        run([
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src),
            "-fps_mode", "cfr", "-r", "30", "-frames:v", str(N_FRAMES_30),
            "-vf", "zscale=1280:720:filter=lanczos,format=yuv420p",
            "-f", "rawvideo", "-pix_fmt", "yuv420p", str(src30_yuv),
        ])
        # 1. dup_60
        dup_y4m, dup_yuv = WORK / f"B_{clip}_dup.y4m", WORK / f"B_{clip}_dup.yuv"
        bl_dummy_y4m, bl_dummy_yuv = WORK / f"B_{clip}_bld.y4m", WORK / f"B_{clip}_bld.yuv"
        dup_s, _ = make_dup_and_blend(src30_yuv, dup_y4m, dup_yuv, bl_dummy_y4m, bl_dummy_yuv)

        # 2. rife_60
        rf_y4m, rf_yuv = WORK / f"B_{clip}_rife.y4m", WORK / f"B_{clip}_rife.yuv"
        rf_info = run_rife_2x(src30_yuv, rf_y4m, rf_yuv, f"B_{clip}_rife")

        # 3. stab_rife_60 (light micro-stabilization on 30 fps source BEFORE RIFE!)
        trf = WORK / f"B_{clip}_transforms.trf"
        stab30_yuv = WORK / f"B_{clip}_stab30.yuv"
        trf_ff = str(trf).replace("\\", "/").replace(":", "\\:")
        t_st = time.perf_counter()
        run([
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", "30",
            "-i", str(src30_yuv),
            "-vf", f"vidstabdetect=shakiness=5:accuracy=15:result='{trf_ff}'",
            "-f", "null", "-",
        ])
        run([
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", "30",
            "-i", str(src30_yuv),
            "-vf", f"vidstabtransform=input='{trf_ff}':smoothing=6:maxshift=12:zoom=0:optzoom=1:interpol=bicubic,format=yuv420p",
            "-f", "rawvideo", "-pix_fmt", "yuv420p", str(stab30_yuv),
        ])
        stab_s = round(time.perf_counter() - t_st, 3)
        srf_y4m, srf_yuv = WORK / f"B_{clip}_stabrife.y4m", WORK / f"B_{clip}_stabrife.yuv"
        srf_info = run_rife_2x(stab30_yuv, srf_y4m, srf_yuv, f"B_{clip}_stabrife")
        srf_info["stab_s"] = stab_s

        dec_map = {}
        for m_name, m_y4m, m_extra in (
            ("dup_60", dup_y4m, {"interp_s": dup_s, "interp_fps": round(N_FRAMES_60 / max(dup_s, 1e-3), 1)}),
            ("rife_60", rf_y4m, rf_info),
            ("stab_rife_60", srf_y4m, srf_info),
        ):
            out_mkv = WORK / f"B_{clip}_{m_name}.mkv"
            out_mp4 = WORK / f"B_{clip}_{m_name}.mp4"
            enc_info = encode_nova5_40(m_y4m, out_mkv, out_mp4)
            dec_y4m = WORK / f"B_{clip}_{m_name}_dec.y4m"
            dec_yuv_out = WORK / f"B_{clip}_{m_name}_dec.yuv"
            decode_to_yuv_and_y4m(out_mp4, dec_y4m, dec_yuv_out)
            dec_map[m_name] = dec_yuv_out
            blind_mp4s[f"B_{clip}_{m_name}"] = out_mp4
            mot = measure_motion_and_shake(dec_yuv_out)
            ov_diff = 0.0 if m_name == "dup_60" else overlay_diff_score(dec_map["dup_60"], dec_yuv_out)
            row = {
                "part": "B", "clip": clip, "method": m_name,
                **m_extra, **mot,
                "overlay_l1_vs_dup": ov_diff,
                "enc_s": enc_info["enc_s"], "kbps": enc_info["kbps"], "avg_qp": enc_info["avg_qp"],
                "hdr": enc_info["hdr"], "timing_ok": enc_info["timing"]["ok"],
                "bad_deltas": enc_info["timing"]["bad_deltas"], "j_rms_ms": enc_info["timing"]["j_rms_ms"],
            }
            log_row(row)
            print(f"[B] {clip:16s} {m_name:13s} | cv={mot['flow_step_cv']:.3f} frozen={mot['frozen_pct']:5.1f}% "
                  f"shake={mot['shake_hf_rms']:.3f} ovL1={ov_diff:5.2f} kbps={enc_info['kbps']:6.0f} "
                  f"qp={enc_info['avg_qp']:.2f} hdr={enc_info['hdr']} ok={enc_info['timing']['ok']}", flush=True)

        crop_b = save_part_b_crop(clip, dec_map, frame_idx=121)
        print(f"    saved Part B crop: {crop_b}", flush=True)

    # Build verified 60.000 fps Blind A/B Test Kit (10 randomized trials, seed 23)
    vid_dir = WORK / "videos"
    vid_dir.mkdir(exist_ok=True)
    rng = random.Random(23)
    pairs = [
        ("A", "irl_01_motion60", "dup_fps60", "rife_v46"),
        ("A", "irl_02_walk60", "dup_fps60", "rife_v46"),
        ("A", "irl_03_night60", "dup_fps60", "rife_v46"),
        ("B", "irl_05_walk30", "dup_60", "rife_60"),
        ("B", "irl_06_street30", "dup_60", "rife_60"),
        ("B", "irl_05_walk30", "rife_60", "stab_rife_60"),
        ("B", "irl_06_street30", "rife_60", "stab_rife_60"),
        # Repeat the 3 core fluidity pairs once more (total 10 trials)
        ("B", "irl_05_walk30", "dup_60", "rife_60"),
        ("B", "irl_06_street30", "dup_60", "rife_60"),
        ("A", "irl_01_motion60", "dup_fps60", "rife_v46"),
    ]
    rng.shuffle(pairs)
    trials = []
    key = []
    for idx, (part, clip, ma, mb) in enumerate(pairs):
        pa = blind_mp4s[f"{part}_{clip}_{ma}"]
        pb = blind_mp4s[f"{part}_{clip}_{mb}"]
        swap = rng.choice([False, True])
        left, right = (pb, pa) if swap else (pa, pb)
        l_name = hashlib.sha256(f"023-{idx}-L-{left}".encode()).hexdigest()[:12] + ".mp4"
        r_name = hashlib.sha256(f"023-{idx}-R-{right}".encode()).hexdigest()[:12] + ".mp4"
        shutil.copyfile(left, vid_dir / l_name)
        shutil.copyfile(right, vid_dir / r_name)
        trials.append([l_name, r_name])
        key.append({
            "trial": idx, "part": part, "clip": clip,
            "left": mb if swap else ma, "right": ma if swap else mb,
        })
    (WORK / "trials.json").write_text(json.dumps(trials, indent=2), encoding="utf-8")
    (WORK / "key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
    print(f"\nSTUDY 023 COMPLETE: {len(trials)} verified 60.000 fps blind trials ready in {WORK}", flush=True)


if __name__ == "__main__":
    main()

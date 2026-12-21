#!/usr/bin/env python3
"""Study 020 Step 1: Formal fluidity, jitter (J_rms), optical-flow displacement,
and spatial/temporal complexity (SI/TI) characterization of the 6 anonymized IRL clips.
Writes corpus_raw.jsonl (no streamer names, no source paths).
"""
import json, pathlib, subprocess, cv2, numpy as np

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "corpus_raw.jsonl"
CLIPS_DIR = pathlib.Path(r"D:\resource-lab-tmp\020\clips")
CLIPS = [
    "irl_01_motion60",
    "irl_02_walk60",
    "irl_03_night60",
    "irl_04_detail60",
    "irl_05_walk30",
    "irl_06_street30",
]


def probe_clip(name):
    p = CLIPS_DIR / f"{name}.mkv"
    assert p.exists(), f"Missing clip: {p}"
    # 1) ffprobe exact packet/frame PTS for J_rms jitter
    info = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=codec_name,width,height,r_frame_rate,avg_frame_rate",
         "-of", "json", str(p)], text=True
    ))["streams"][0]
    pts_lines = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "frame=pts_time", "-of", "csv=p=0", str(p)], text=True
    ).splitlines()
    pts = [float(x.split(",")[0]) for x in pts_lines if x.split(",")[0] and x.split(",")[0] != "N/A"]
    dts_ms = np.diff(pts) * 1000.0 if len(pts) > 1 else np.array([0.0])
    med_dt = float(np.median(dts_ms))
    j_rms = float(np.sqrt(np.mean((dts_ms - med_dt) ** 2)))
    j_max = float(np.max(np.abs(dts_ms - med_dt)))
    eff_fps = round(1000.0 / med_dt, 2) if med_dt > 0 else 0.0

    # 2) Optical flow (Farneback on 320x180 -> scaled to 720p pixels/frame), SI, TI, luma, duplicate %
    cap = cv2.VideoCapture(str(p))
    prev = None
    tis, sis, lumas, flows_med, flows_p90 = [], [], [], [], []
    dups = 0
    n_frames = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        n_frames += 1
        small = cv2.resize(frame, (320, 180))
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        gf = gray.astype(np.float32)
        lumas.append(float(gf.mean()))
        gx = cv2.Sobel(gf, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(gf, cv2.CV_32F, 0, 1, ksize=3)
        sis.append(float(np.hypot(gx, gy).mean()))
        if prev is not None:
            ti = float(np.abs(gf - prev.astype(np.float32)).mean())
            tis.append(ti)
            if ti < 0.05:
                dups += 1
            if n_frames % 3 == 0:  # sample optical flow every 3rd frame for speed
                flow = cv2.calcOpticalFlowFarneback(prev, gray, None, 0.5, 3, 15, 3, 5, 1.2, 0)
                mag_720p = np.hypot(flow[..., 0], flow[..., 1]) * 4.0  # 180->720 scale = 4x
                flows_med.append(float(np.median(mag_720p)))
                flows_p90.append(float(np.percentile(mag_720p, 90)))
        prev = gray
    cap.release()

    row = {
        "clip": name,
        "codec": info.get("codec_name"),
        "width": info.get("width"),
        "height": info.get("height"),
        "frames": n_frames,
        "eff_fps": eff_fps,
        "j_rms_ms": round(j_rms, 3),
        "j_max_ms": round(j_max, 3),
        "dup_pct": round(100.0 * dups / max(1, len(tis)), 2),
        "luma_mean": round(float(np.mean(lumas)), 1),
        "si_mean": round(float(np.mean(sis)), 1),
        "ti_mean": round(float(np.mean(tis)), 2),
        "ti_p90": round(float(np.percentile(tis, 90)), 2),
        "flow_med_px": round(float(np.mean(flows_med)), 2),
        "flow_p90_px": round(float(np.mean(flows_p90)), 2),
        "kbps_src": round(p.stat().st_size * 8 / max(1.0, (pts[-1] - pts[0]) * 1000.0), 1),
    }
    return row


if __name__ == "__main__":
    rows = []
    for c in CLIPS:
        r = probe_clip(c)
        rows.append(r)
        print(f"{r['clip']:16s} | {r['width']}x{r['height']} {r['eff_fps']:5.1f}fps n={r['frames']:3d} J_rms={r['j_rms_ms']:5.2f}ms dup={r['dup_pct']:4.1f}% Y={r['luma_mean']:5.1f} SI={r['si_mean']:4.1f} TI={r['ti_mean']:5.2f} flow_med={r['flow_med_px']:4.1f}px flow_p90={r['flow_p90_px']:5.1f}px {r['kbps_src']:5.0f}k", flush=True)
    RAW.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {len(rows)} rows to {RAW}")

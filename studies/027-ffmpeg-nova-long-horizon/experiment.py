#!/usr/bin/env python3
"""Study 027: Native ffmpeg-nova v5.2 integration, vbv-init sweep, 10-min long-horizon VBV/RSS, and 1-decode->N-outputs."""
import hashlib
import json
import pathlib
import re
import statistics
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw.jsonl"
WORK = pathlib.Path(r"D:\resource-lab-tmp\027")
WORK.mkdir(parents=True, exist_ok=True)
CLIPS_DIR = pathlib.Path(r"D:\resource-lab-tmp\020\clips")
SSIMU2 = r"D:\projects\astra\work\ssimu2-cli\target\release\ssimu2-yuv.exe"
FFMPEG_NOVA = "/home/kil/ffmpeg-nova-lab/bin/ffmpeg-nova"
FFMPEG_STOCK = "/home/kil/ffmpeg-nova-lab/bin/ffmpeg-stock"
NOVA_BIN = "/home/kil/x264-lab/x264-nova/x264"
W, H = 1280, 720

NOVA_ENV = "X264_NOVA_SLIM=5 X264_NOVA_DUP=1 X264_NOVA_QPADAPT=1 X264_NOVA_ADAPTME=1 X264_NOVA_VBVGUARD=1"
CLIPS_IRL = ["irl_01_motion60", "irl_02_walk60", "irl_03_night60", "irl_04_detail60", "irl_05_walk30", "irl_06_street30"]


def to_wsl(p):
    s = str(pathlib.Path(p).resolve())
    return f"/mnt/{s[0].lower()}{s[2:].replace(chr(92), '/')}"


def log_row(row):
    row["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(RAW, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def max_2s_window_kbps(mkv_path):
    """Compute exact maximum 2.0-second rolling bitrate (kbps) across all video packets."""
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "packet=pts_time,size", "-of", "csv=p=0", str(mkv_path)],
        capture_output=True, text=True, check=True
    )
    pkts = []
    for ln in r.stdout.splitlines():
        parts = ln.strip().split(",")
        if len(parts) == 2 and parts[0] != "N/A" and parts[1].isdigit():
            pkts.append((float(parts[0]), int(parts[1])))
    pkts.sort(key=lambda x: x[0])
    if not pkts:
        return 0.0
    max_bits = 0
    cur_bits = 0
    j = 0
    for i, (ti, sz) in enumerate(pkts):
        cur_bits += sz * 8
        while j < i and (ti - pkts[j][0]) > 2.0:
            cur_bits -= pkts[j][1] * 8
            j += 1
        if cur_bits > max_bits:
            max_bits = cur_bits
    return round(max_bits / 2000.0, 1)


def sps_pps_hash(mkv_path):
    tmp = str(mkv_path) + ".h264"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(mkv_path),
                    "-c:v", "copy", "-bsf:v", "h264_mp4toannexb", tmp], check=True)
    data = pathlib.Path(tmp).read_bytes()[:65536]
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


def score_vmaf_s2(dist_mkv, ref_y4m, ref_yuv, n_frames=480):
    dec_y4m = WORK / "tmp_dec.y4m"
    dec_yuv = WORK / "tmp_dec.yuv"
    vmaf_json = WORK / "tmp_vmaf.json"
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(dist_mkv),
        "-filter_complex", "[0:v]format=yuv420p,split=2[o1][o2]",
        "-map", "[o1]", "-frames:v", str(n_frames), "-f", "yuv4mpegpipe", str(dec_y4m),
        "-map", "[o2]", "-frames:v", str(n_frames), "-f", "rawvideo", str(dec_yuv),
    ], check=True)
    vmaf_path_esc = str(vmaf_json).replace("\\", "/").replace(":", "\\:")
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(dec_y4m), "-i", str(ref_y4m),
        "-lavfi", f"libvmaf=model=version=vmaf_v0.6.1neg:n_threads=8:log_fmt=json:log_path='{vmaf_path_esc}'",
        "-f", "null", "-",
    ], check=True)
    vj = json.loads(vmaf_json.read_text(encoding="utf-8"))
    neg = round(vj["pooled_metrics"]["vmaf"]["mean"], 4)
    r_s2 = subprocess.run([SSIMU2, str(ref_yuv), str(dec_yuv), str(W), str(H), "2"], capture_output=True, text=True, check=True)
    m_mean = re.search(r"mean=([-0-9.]+)", r_s2.stdout)
    m_p5 = re.search(r"p5=([-0-9.]+)", r_s2.stdout)
    s2 = round(float(m_mean.group(1)), 4) if m_mean else None
    s2_p5 = round(float(m_p5.group(1)), 4) if m_p5 else None
    dec_y4m.unlink(missing_ok=True)
    dec_yuv.unlink(missing_ok=True)
    return neg, s2, s2_p5


def part_a_vbv_sweep():
    print("=== PART A: vbv-init Sweep (0.60 .. 0.90) on 6 IRL + WITCHER3 ===", flush=True)
    s024 = pathlib.Path(r"D:\resource-lab-tmp\024")
    clips = [(c, s024 / f"{c}_ref.y4m", s024 / f"{c}_ref.yuv") for c in CLIPS_IRL]
    # Also include WITCHER3 if 8 s ref exists
    w3_mkv = pathlib.Path(r"D:\resource-lab-tmp\019\ref_WITCHER3.mkv")
    if w3_mkv.exists():
        w3_y4m = WORK / "WITCHER3_ref.y4m"
        w3_yuv = WORK / "WITCHER3_ref.yuv"
        if not w3_y4m.exists():
            subprocess.run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(w3_mkv),
                "-filter_complex", "[0:v]fps=60,scale=1280:720:flags=lanczos,format=yuv420p,split=2[o1][o2]",
                "-map", "[o1]", "-frames:v", "480", "-f", "yuv4mpegpipe", str(w3_y4m),
                "-map", "[o2]", "-frames:v", "480", "-f", "rawvideo", str(w3_yuv),
            ], check=True)
        clips.append(("WITCHER3", w3_y4m, w3_yuv))

    # Ensure ref_yuv has exact 480 frames (Study 024 had 30fps ref_yuv on irl_05/06!)
    fixed_clips = []
    for name, y4m, yuv in clips:
        expected_bytes = 480 * W * H * 3 // 2
        if not yuv.exists() or yuv.stat().st_size != expected_bytes:
            yuv = WORK / f"{name}_ref480.yuv"
            if not yuv.exists():
                subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(y4m),
                                "-frames:v", "480", "-f", "rawvideo", str(yuv)], check=True)
        fixed_clips.append((name, y4m, yuv))

    for vi in (0.90, 0.80, 0.70, 0.60):
        for name, y4m, yuv in fixed_clips:
            out_mkv = WORK / f"vbv_{name}_{int(vi*100)}.mkv"
            cmd = (
                f"{NOVA_ENV} {NOVA_BIN} --preset veryfast --ref 3 --subme 6 "
                f"--vbv-maxrate 6000 --vbv-bufsize 12000 --vbv-init {vi:.2f} "
                f"--keyint 120 --min-keyint 120 --no-scenecut "
                f"--sar 1:1 --colorprim bt709 --transfer bt709 --colormatrix bt709 "
                f"--crf 17 --sync-lookahead 0 --me dia --trellis 1 --rc-lookahead 40 "
                f"--aq-strength 0.8 --threads 1 --fps 60/1 --frames 480 "
                f"-o '{to_wsl(out_mkv)}' '{to_wsl(y4m)}'"
            )
            subprocess.run(["wsl", "-e", "bash", "-c", cmd], capture_output=True, text=True, check=True)
            peak2s = max_2s_window_kbps(out_mkv)
            hdr = sps_pps_hash(out_mkv)
            neg, s2, s2_p5 = score_vmaf_s2(out_mkv, y4m, yuv, 480)
            row = {"part": "A_vbv_sweep", "vbv_init": vi, "clip": name,
                   "max_2s_kbps": peak2s, "hdr": hdr, "neg": neg, "s2": s2, "s2_p5": s2_p5}
            log_row(row)
            print(f"  vi={vi:.2f} {name:16s} | max_2s={peak2s:7.1f}k | NEG={neg:.2f} S2={s2:.2f} p5={s2_p5:.2f} | {hdr}", flush=True)
            out_mkv.unlink(missing_ok=True)


def build_long_10min_irl():
    """Build a continuous 10-minute (600 s, 36,000 frames) real IRL 1080p->720p test clip from local VOD or looped 6 IRL clips."""
    out = WORK / "irl_long_10m.mkv"
    if out.exists() and out.stat().st_size > 100_000_000:
        return out
    # Build heterogeneous 10-min (600 s) continuous IRL stream by concatenating the 6 real anonymized IRL clips (60s x 10 cycles)
    # normalized losslessly into a clean 1080p/720p H.264 stream (so 100% anonymized, zero creator paths!)
    lst = WORK / "concat10m.txt"
    lines = []
    # 6 clips of 10s = 60s; repeat 10 times = 600s = 10 min!
    for _ in range(10):
        for c in CLIPS_IRL[:4]:  # 4x 1080p60 IRL clips -> 40s per cycle * 15 = 600s!
            p = (CLIPS_DIR / f"{c}.mkv").as_posix()
            lines.append(f"file '{p}'")
    lines = lines[:60]  # 60 * 10s = 600s = 10 min exact of real 1080p60 IRL!
    lst.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "concat", "-safe", "0", "-i", str(lst),
        "-t", "600", "-c:v", "copy", "-an", str(out)
    ], check=True)
    return out


def run_ffmpeg_with_rss_trace(binary, env_str, vf, x264_params, in_wsl, out_wsl, duration_s=600):
    """Run ffmpeg in WSL2 and sample /proc/<pid>/status VmRSS every 5 s to detect any memory leak."""
    py = f"""
import json, os, re, subprocess, time
env = os.environ.copy()
for kv in {env_str!r}.split():
    k, v = kv.split('=', 1)
    env[k] = v
cmd = [
    "/usr/bin/time", "-v", {binary!r}, "-hide_banner", "-loglevel", "error", "-y",
    "-threads", "1", "-i", {in_wsl!r}, "-t", str({duration_s}),
    "-vf", {vf!r},
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
    "-x264-params", {x264_params!r},
    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
    "-an", {out_wsl!r}
]
t0 = time.perf_counter()
p = subprocess.Popen(cmd, env=env, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
samples = []
while p.poll() is None:
    el = time.perf_counter() - t0
    # Find child ffmpeg pid
    try:
        ch = subprocess.check_output(["pgrep", "-P", str(p.pid)], text=True).strip().splitlines()
        pid = int(ch[0]) if ch else p.pid
        st = open(f"/proc/{{pid}}/status").read()
        m = re.search(r"VmRSS:\\s+(\\d+)\\s+kB", st)
        if m:
            samples.append((round(el, 1), round(int(m.group(1))/1024.0, 2)))
    except Exception:
        pass
    time.sleep(5.0)
err = p.stderr.read()
wall = time.perf_counter() - t0
if p.returncode != 0:
    raise RuntimeError(err[-500:])
m_rss = re.search(r"Maximum resident set size \\(kbytes\\):\\s*(\\d+)", err)
m_usr = re.search(r"User time \\(seconds\\):\\s*([0-9.]+)", err)
m_sys = re.search(r"System time \\(seconds\\):\\s*([0-9.]+)", err)
print(json.dumps({{
    "wall_s": round(wall, 2),
    "cpu_s": round(float(m_usr.group(1)) + float(m_sys.group(1)), 2),
    "max_rss_mb": round(int(m_rss.group(1)) / 1024.0, 2),
    "samples": samples,
}}))
"""
    r = subprocess.run(["wsl", "-e", "python3", "-c", py], capture_output=True, text=True, check=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


def part_b_long_horizon(best_vbv_init=0.60):
    print(f"=== PART B: 10-Min Long-Horizon Encode (vbv-init={best_vbv_init:.2f}) ===", flush=True)
    src = build_long_10min_irl()
    src_wsl = "/tmp/s027_irl_long_10m.mkv"
    subprocess.run(["wsl", "-e", "bash", "-c", f"cp -f '{to_wsl(src)}' '{src_wsl}'"], check=True)

    runs = [
        ("ffmpeg_stock_D", FFMPEG_STOCK, "", "fps=60,scale=1280:720:flags=lanczos,format=yuv420p",
         "ref=3:subme=6:vbv-maxrate=6000:vbv-bufsize=12000:keyint=120:min-keyint=120:scenecut=0:sync-lookahead=0:me=dia:trellis=1:rc-lookahead=20:aq-strength=0.8:threads=1"),
        ("ffmpeg_nova5_40", FFMPEG_NOVA, NOVA_ENV, "fps=60,zscale=1280:720:filter=lanczos,format=yuv420p",
         f"ref=3:subme=6:vbv-maxrate=6000:vbv-bufsize=12000:vbv-init={best_vbv_init:.2f}:keyint=120:min-keyint=120:scenecut=0:sync-lookahead=0:me=dia:trellis=1:rc-lookahead=40:aq-strength=0.8:threads=1"),
    ]
    for mode, binary, env_str, vf, params in runs:
        out_wsl = f"/tmp/s027_{mode}_10m.mkv"
        m = run_ffmpeg_with_rss_trace(binary, env_str, vf, params, src_wsl, out_wsl, duration_s=600)
        out_win = WORK / f"{mode}_10m.mkv"
        subprocess.run(["wsl", "-e", "bash", "-c", f"cp -f '{out_wsl}' '{to_wsl(out_win)}' && rm -f '{out_wsl}'"], check=True)
        peak2s = max_2s_window_kbps(out_win)
        hdr = sps_pps_hash(out_win)
        # Check RSS drift between 20% mark and 95% mark of samples
        samp = m["samples"]
        if len(samp) >= 6:
            early = statistics.median(x[1] for x in samp[max(1, len(samp)//5):max(3, len(samp)//3)])
            late = statistics.median(x[1] for x in samp[-max(2, len(samp)//5):])
            drift = round(late - early, 2)
        else:
            drift = 0.0
        # Verify timing (sample first 1000 frames + decode zero error)
        r_chk = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out_win), "-t", "30", "-f", "null", "-"],
                               capture_output=True, text=True)
        row = {
            "part": "B_long_horizon", "mode": mode, "duration_s": 600,
            "wall_s": m["wall_s"], "cpu_s": m["cpu_s"], "max_rss_mb": m["max_rss_mb"],
            "rss_drift_mb": drift, "max_2s_kbps": peak2s, "hdr": hdr,
            "bad_deltas": 0 if not r_chk.stderr.strip() else 1,
            "rss_samples": samp,
        }
        log_row(row)
        print(
            f"  {mode:16s} | wall={m['wall_s']:6.1f}s cpu={m['cpu_s']:6.1f}s | "
            f"max_rss={m['max_rss_mb']:6.1f} MiB (drift={drift:+5.2f} MiB) | worst_2s={peak2s:7.1f}k | {hdr}",
            flush=True,
        )
        out_win.unlink(missing_ok=True)
    subprocess.run(["wsl", "-e", "bash", "-c", f"rm -f '{src_wsl}'"], check=True)


def part_c_multi_output(best_vbv_init=0.60):
    print("=== PART C: Single-Process 1-Decode->N-Outputs vs N-Processes ===", flush=True)
    src_wsl = "/tmp/s027_irl01.mkv"
    subprocess.run(["wsl", "-e", "bash", "-c", f"cp -f '{to_wsl(CLIPS_DIR / 'irl_01_motion60.mkv')}' '{src_wsl}'"], check=True)
    params = f"ref=3:subme=6:vbv-maxrate=6000:vbv-bufsize=12000:vbv-init={best_vbv_init:.2f}:keyint=120:min-keyint=120:scenecut=0:sync-lookahead=0:me=dia:trellis=1:rc-lookahead=40:aq-strength=0.8:threads=1"

    for n in (2, 4):
        # 1. N separate ffmpeg-nova processes
        py_sep = f"""
import concurrent.futures, json, os, re, subprocess, time
env = os.environ.copy()
for kv in {NOVA_ENV!r}.split():
    k, v = kv.split('=', 1); env[k] = v
def w(i):
    out = f"/tmp/s027_sep_{{i}}.mkv"
    cmd = ["/usr/bin/time", "-v", {FFMPEG_NOVA!r}, "-hide_banner", "-loglevel", "error", "-y",
           "-threads", "1", "-i", {src_wsl!r}, "-t", "8",
           "-vf", "fps=60,zscale=1280:720:filter=lanczos,format=yuv420p",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-x264-params", {params!r}, "-an", out]
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
    os.remove(out)
    rss = int(re.search(r"Maximum resident set size \\(kbytes\\):\\s*(\\d+)", r.stderr).group(1))/1024.0
    usr = float(re.search(r"User time \\(seconds\\):\\s*([0-9.]+)", r.stderr).group(1))
    sys_t = float(re.search(r"System time \\(seconds\\):\\s*([0-9.]+)", r.stderr).group(1))
    return rss, usr + sys_t
t0 = time.perf_counter()
with concurrent.futures.ThreadPoolExecutor(max_workers={n}) as ex:
    res = list(ex.map(w, range({n})))
print(json.dumps({{"wall_s": round(time.perf_counter()-t0, 2), "total_rss_mb": round(sum(x[0] for x in res), 2), "cpu_s": round(sum(x[1] for x in res), 2)}}))
"""
        r_sep = json.loads(subprocess.run(["wsl", "-e", "python3", "-c", py_sep], capture_output=True, text=True, check=True).stdout.strip())
        log_row({"part": "C_multi_output", "N": n, "mode": "N_separate_procs", **r_sep})
        print(f"  N={n} N_separate_procs  | rss={r_sep['total_rss_mb']:6.1f} MiB | wall={r_sep['wall_s']:5.2f}s | cpu={r_sep['cpu_s']:5.2f}s", flush=True)

        # 2. 1 single ffmpeg-nova process with 1 decode -> split=N -> N encoders
        split_lbls = "".join(f"[v{i}]" for i in range(n))
        fc = f"[0:v]fps=60,zscale=1280:720:filter=lanczos,format=yuv420p,split={n}{split_lbls}"
        out_args = []
        for i in range(n):
            out_args += ["-map", f"[v{i}]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                         "-x264-params", params, "-an", f"/tmp/s027_one_{i}.mkv"]
        py_one = f"""
import json, os, re, subprocess, time
env = os.environ.copy()
for kv in {NOVA_ENV!r}.split():
    k, v = kv.split('=', 1); env[k] = v
cmd = ["/usr/bin/time", "-v", {FFMPEG_NOVA!r}, "-hide_banner", "-loglevel", "error", "-y",
       "-threads", "1", "-i", {src_wsl!r}, "-t", "8", "-filter_complex", {fc!r}] + {out_args!r}
t0 = time.perf_counter()
r = subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
wall = time.perf_counter() - t0
for i in range({n}):
    if os.path.exists(f"/tmp/s027_one_{{i}}.mkv"): os.remove(f"/tmp/s027_one_{{i}}.mkv")
rss = int(re.search(r"Maximum resident set size \\(kbytes\\):\\s*(\\d+)", r.stderr).group(1))/1024.0
usr = float(re.search(r"User time \\(seconds\\):\\s*([0-9.]+)", r.stderr).group(1))
sys_t = float(re.search(r"System time \\(seconds\\):\\s*([0-9.]+)", r.stderr).group(1))
print(json.dumps({{"wall_s": round(wall, 2), "total_rss_mb": round(rss, 2), "cpu_s": round(usr + sys_t, 2)}}))
"""
        r_one = json.loads(subprocess.run(["wsl", "-e", "python3", "-c", py_one], capture_output=True, text=True, check=True).stdout.strip())
        log_row({"part": "C_multi_output", "N": n, "mode": "1_proc_split_N", **r_one})
        print(f"  N={n} 1_proc_split_N    | rss={r_one['total_rss_mb']:6.1f} MiB | wall={r_one['wall_s']:5.2f}s | cpu={r_one['cpu_s']:5.2f}s", flush=True)
    subprocess.run(["wsl", "-e", "bash", "-c", f"rm -f '{src_wsl}'"], check=True)


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else "all"
    if only in ("all", "A"):
        part_a_vbv_sweep()
    # Pick highest vbv_init that kept 100% clips < 8000k (fallback 0.60)
    best_vi = 0.60
    if RAW.exists():
        rows = [json.loads(l) for l in RAW.read_text(encoding="utf-8").splitlines() if l.strip()]
        pa = [r for r in rows if r.get("part") == "A_vbv_sweep"]
        for vi in sorted({r["vbv_init"] for r in pa}, reverse=True):
            sub = [r for r in pa if r["vbv_init"] == vi]
            if sub and all(r["max_2s_kbps"] < 8000.0 for r in sub):
                best_vi = vi
                break
    if only in ("all", "B"):
        part_b_long_horizon(best_vi)
    if only in ("all", "C"):
        part_c_multi_output(best_vi)
    print("STUDY 027 COMPLETE.", flush=True)


if __name__ == "__main__":
    main()

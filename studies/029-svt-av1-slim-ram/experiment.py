#!/usr/bin/env python3
"""Study 029: SVT-AV1 v4.3.0 memory anatomy and SLIM-AV1 RAM reduction on 6 real IRL clips."""
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw.jsonl"
WORK = pathlib.Path(r"D:\resource-lab-tmp\029")
WORK.mkdir(parents=True, exist_ok=True)
S024_DIR = pathlib.Path(r"D:\resource-lab-tmp\024")
SSIMU2 = r"D:\projects\astra\work\ssimu2-cli\target\release\ssimu2-yuv.exe"
CLIPS = ["irl_01_motion60", "irl_02_walk60", "irl_03_night60", "irl_04_detail60", "irl_05_walk30", "irl_06_street30"]
W, H = 1280, 720


def to_wsl(p):
    s = str(pathlib.Path(p).resolve())
    return f"/mnt/{s[0].lower()}{s[2:].replace(chr(92), '/')}"


def log_row(row):
    row["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(RAW, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def find_svt_bin():
    for p in (
        "/home/kil/svt-av1-lab/SVT-AV1-slim/Bin/Release/SvtAv1EncApp",
        "/home/kil/svt-av1-lab/build-slim/Bin/Release/SvtAv1EncApp",
    ):
        r = subprocess.run(["wsl", "-e", "bash", "-c", f"test -x '{p}' && echo OK"], capture_output=True, text=True)
        if "OK" in r.stdout:
            return p
    raise FileNotFoundError("SvtAv1EncApp not built yet")


def ensure_10bit_y4m(clip):
    """Convert Study 024 480-frame 720p60 ref.y4m to 10-bit yuv420p10le y4m in WSL2 /tmp for SvtAv1EncApp."""
    y4m10_wsl = f"/tmp/s029_{clip}_10b.y4m"
    src_y4m = to_wsl(S024_DIR / f"{clip}_ref.y4m")
    cmd = (
        f"test -f '{y4m10_wsl}' || ffmpeg -hide_banner -loglevel error -y -i '{src_y4m}' "
        f"-pix_fmt yuv420p10le -strict -1 -frames:v 480 -f yuv4mpegpipe '{y4m10_wsl}'"
    )
    subprocess.run(["wsl", "-e", "bash", "-c", cmd], check=True)
    return y4m10_wsl


def run_svt(svt_bin, y4m10_wsl, out_ivf_wsl, preset, lp, extra_args="", env_str="SVT_SLIM_STATS=1"):
    cmd = (
        f"{env_str} /usr/bin/time -v {svt_bin} -i '{y4m10_wsl}' -b '{out_ivf_wsl}' "
        f"--preset {preset} --rc 1 --tbr 3000 --keyint 120 --lp {lp} --input-depth 10 "
        f"--color-primaries 1 --transfer-characteristics 1 --matrix-coefficients 1 {extra_args}"
    )
    t0 = time.perf_counter()
    r = subprocess.run(["wsl", "-e", "bash", "-c", cmd], capture_output=True, text=True)
    wall = time.perf_counter() - t0
    if r.returncode != 0:
        raise RuntimeError(f"SVT failed: {r.stderr[-600:]}")
    err = r.stderr
    m_rss = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)", err)
    m_usr = re.search(r"User time \(seconds\):\s*([0-9.]+)", err)
    m_sys = re.search(r"System time \(seconds\):\s*([0-9.]+)", err)
    m_pool = re.search(r"SVT_SLIM_POOLS\s+(.+)", err)
    rss_mb = round(int(m_rss.group(1)) / 1024.0, 2) if m_rss else 0.0
    cpu_s = round((float(m_usr.group(1)) if m_usr else 0.0) + (float(m_sys.group(1)) if m_sys else 0.0), 3)
    md5_r = subprocess.run(["wsl", "-e", "bash", "-c", f"md5sum '{out_ivf_wsl}' && stat -c%s '{out_ivf_wsl}'"],
                           capture_output=True, text=True, check=True)
    lines = md5_r.stdout.strip().splitlines()
    md5 = lines[0].split()[0]
    nbytes = int(lines[1])
    kbps = round(nbytes * 8.0 / 8000.0, 1)
    return {
        "rss_mb": rss_mb, "cpu_s": cpu_s, "wall_s": round(wall, 3),
        "fps": round(480.0 / wall, 2), "kbps": kbps, "md5": md5,
        "pools": m_pool.group(1).strip() if m_pool else "",
    }


def score_av1_ivf(ivf_wsl, clip):
    """Decode AV1 IVF in Windows FFmpeg to yuv420p and score VMAF NEG + SSIMULACRA2 + p5."""
    ivf_win = WORK / f"tmp_{clip}.ivf"
    subprocess.run(["wsl", "-e", "bash", "-c", f"cp -f '{ivf_wsl}' '{to_wsl(ivf_win)}'"], check=True)
    ref_y4m = S024_DIR / f"{clip}_ref.y4m"
    ref_yuv = WORK / f"{clip}_ref480.yuv"
    if not ref_yuv.exists():
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(ref_y4m),
                        "-frames:v", "480", "-f", "rawvideo", str(ref_yuv)], check=True)
    dec_y4m = WORK / "dec.y4m"
    dec_yuv = WORK / "dec.yuv"
    vmaf_json = WORK / "vmaf.json"
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(ivf_win),
        "-filter_complex", "[0:v]format=yuv420p,split=2[o1][o2]",
        "-map", "[o1]", "-frames:v", "480", "-f", "yuv4mpegpipe", str(dec_y4m),
        "-map", "[o2]", "-frames:v", "480", "-f", "rawvideo", str(dec_yuv),
    ], check=True)
    vmaf_esc = str(vmaf_json).replace("\\", "/").replace(":", "\\:")
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(dec_y4m), "-i", str(ref_y4m),
        "-lavfi", f"libvmaf=model=version=vmaf_v0.6.1neg:n_threads=8:log_fmt=json:log_path='{vmaf_esc}'",
        "-f", "null", "-",
    ], check=True)
    vj = json.loads(vmaf_json.read_text(encoding="utf-8"))
    neg = round(vj["pooled_metrics"]["vmaf"]["mean"], 4)
    r_s2 = subprocess.run([SSIMU2, str(ref_yuv), str(dec_yuv), str(W), str(H), "2"], capture_output=True, text=True, check=True)
    s2 = round(float(re.search(r"mean=([-0-9.]+)", r_s2.stdout).group(1)), 4)
    s2_p5 = round(float(re.search(r"p5=([-0-9.]+)", r_s2.stdout).group(1)), 4)
    ivf_win.unlink(missing_ok=True)
    dec_y4m.unlink(missing_ok=True)
    dec_yuv.unlink(missing_ok=True)
    return neg, s2, s2_p5


def part_a_anatomy(svt_bin):
    print("=== PART A: SVT-AV1 v4.3.0 Memory Anatomy (irl_01_motion60, 720p60 10-bit 3000k) ===", flush=True)
    y4m = ensure_10bit_y4m("irl_01_motion60")
    out = "/tmp/s029_anat.ivf"
    probes = [
        ("stock_p8_lp0_auto24", 8, 0, "", "SVT_SLIM_STATS=1"),
        ("stock_p8_lp4_default", 8, 4, "", "SVT_SLIM_STATS=1"),
        ("stock_p8_lp2", 8, 2, "", "SVT_SLIM_STATS=1"),
        ("stock_p8_lp1", 8, 1, "", "SVT_SLIM_STATS=1"),
        ("stock_p8_lp4_lad16", 8, 4, "--lookahead 16", "SVT_SLIM_STATS=1"),
        ("stock_p8_lp4_h4_mg16", 8, 4, "--hierarchical-levels 4", "SVT_SLIM_STATS=1"),
        ("SLIM1_p8_lp4_bitexact", 8, 4, "", "SVT_SLIM_MODE=1 SVT_SLIM_STATS=1"),
        ("SLIM2_p8_lp4_h4_lad16", 8, 4, "--hierarchical-levels 4 --lookahead 16", "SVT_SLIM_MODE=2 SVT_SLIM_STATS=1"),
        ("SLIM2_p8_lp2_h4_lad16", 8, 2, "--hierarchical-levels 4 --lookahead 16", "SVT_SLIM_MODE=2 SVT_SLIM_STATS=1"),
        ("stock_p6_lp4_default", 6, 4, "", "SVT_SLIM_STATS=1"),
        ("SLIM1_p6_lp4_bitexact", 6, 4, "", "SVT_SLIM_MODE=1 SVT_SLIM_STATS=1"),
        ("SLIM2_p6_lp4_h4_lad16", 6, 4, "--hierarchical-levels 4 --lookahead 16", "SVT_SLIM_MODE=2 SVT_SLIM_STATS=1"),
    ]
    for label, preset, lp, extra, env_s in probes:
        m = run_svt(svt_bin, y4m, out, preset, lp, extra, env_s)
        row = {"part": "A_anatomy", "label": label, "preset": preset, "lp": lp, "extra": extra, **m}
        log_row(row)
        print(f"  {label:24s} | RSS={m['rss_mb']:6.1f} MiB | fps={m['fps']:6.1f} | md5={m['md5'][:10]} | {m['pools']}", flush=True)
    subprocess.run(["wsl", "-e", "bash", "-c", f"rm -f '{out}'"], check=True)


def part_b_corpus(svt_bin):
    print("=== PART B: SLIM-AV1 vs Stock across all 6 IRL Clips (preset 8 and 6, lp=4, 3000k) ===", flush=True)
    out = "/tmp/s029_corp.ivf"
    modes = [
        ("stock", "", "SVT_SLIM_MODE=0 SVT_SLIM_STATS=1"),
        ("SLIM1_bitexact", "", "SVT_SLIM_MODE=1 SVT_SLIM_STATS=1"),
        ("SLIM2_dense", "--hierarchical-levels 4 --lookahead 16", "SVT_SLIM_MODE=2 SVT_SLIM_STATS=1"),
    ]
    for preset in (8, 6):
        for clip in CLIPS:
            y4m = ensure_10bit_y4m(clip)
            for mname, extra, env_s in modes:
                m = run_svt(svt_bin, y4m, out, preset, 4, extra, env_s)
                neg, s2, s2_p5 = score_av1_ivf(out, clip)
                row = {"part": "B_slim_av1", "preset": preset, "clip": clip, "mode": mname,
                       "neg": neg, "s2": s2, "s2_p5": s2_p5, **m}
                log_row(row)
                print(
                    f"  p{preset} {clip:15s} {mname:14s} | RSS={m['rss_mb']:5.1f} MiB | fps={m['fps']:5.1f} | "
                    f"NEG={neg:.2f} S2={s2:.2f} p5={s2_p5:.2f} | md5={m['md5'][:10]}",
                    flush=True,
                )
    subprocess.run(["wsl", "-e", "bash", "-c", f"rm -f '{out}' /tmp/s029_*_10b.y4m"], check=True)


def main():
    svt_bin = find_svt_bin()
    only = sys.argv[1] if len(sys.argv) > 1 else "all"
    if only in ("all", "A"):
        part_a_anatomy(svt_bin)
    if only in ("all", "B"):
        part_b_corpus(svt_bin)
    print("STUDY 029 COMPLETE.", flush=True)


if __name__ == "__main__":
    main()

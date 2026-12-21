#!/usr/bin/env python3
"""Study 022 confirmation experiment: x264-nova v5 (SLIM5 + ADAPTME + VBVGUARD) on 6 real IRL clips.
5 configs x 6 IRL clips (8s = 480 frames = 4 GOPs) x 3 reps randomized + RD curve (D crf 16, 15).
Includes temporal stability metric sigma_t = std(VMAF[t] - VMAF[t-1]).
"""
import hashlib, json, math, os, pathlib, random, re, subprocess, time

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw.jsonl"
WORK = pathlib.Path("/mnt/d/resource-lab-tmp/022")
WORK.mkdir(parents=True, exist_ok=True)
WORK_WIN = r"D:\resource-lab-tmp\022"
CLIPS_DIR = pathlib.Path("/mnt/d/resource-lab-tmp/020/clips")

STOCK = "/home/kil/x264-lab/x264/x264"
NOVA = "/home/kil/x264-lab/x264-nova/x264"
SSIMU2 = "/mnt/d/projects/astra/work/ssimu2-cli/target/release/ssimu2-yuv.exe"
FFMPEG_WIN = "ffmpeg.exe"

CLIPS = [
    "irl_01_motion60",
    "irl_02_walk60",
    "irl_03_night60",
    "irl_04_detail60",
    "irl_05_walk30",
    "irl_06_street30",
]

COMMON_CLI = [
    "--preset", "veryfast", "--ref", "3", "--subme", "6",
    "--vbv-maxrate", "6000", "--vbv-bufsize", "12000",
    "--keyint", "120", "--min-keyint", "120", "--no-scenecut",
    "--sar", "1:1", "--colorprim", "bt709", "--transfer", "bt709", "--colormatrix", "bt709",
]

CONFIGS = {
    "prod_old": (STOCK, ["--crf", "17", "--me", "hex", "--trellis", "0", "--rc-lookahead", "10", "--aq-strength", "1.0", "--threads", "4"], {}),
    "D_stock":  (STOCK, ["--crf", "17", "--sync-lookahead", "0", "--me", "dia", "--trellis", "1", "--rc-lookahead", "20", "--aq-strength", "0.8", "--threads", "1"], {}),
    "NOVA5-20": (NOVA,  ["--crf", "17", "--sync-lookahead", "0", "--me", "dia", "--trellis", "1", "--rc-lookahead", "20", "--aq-strength", "0.8", "--threads", "1"],
                 {"X264_NOVA_SLIM": "5", "X264_NOVA_DUP": "1", "X264_NOVA_QPADAPT": "1", "X264_NOVA_ADAPTME": "1", "X264_NOVA_STATS": "1"}),
    "NOVA5-40": (NOVA,  ["--crf", "17", "--sync-lookahead", "0", "--me", "dia", "--trellis", "1", "--rc-lookahead", "40", "--aq-strength", "0.8", "--threads", "1"],
                 {"X264_NOVA_SLIM": "5", "X264_NOVA_DUP": "1", "X264_NOVA_QPADAPT": "1", "X264_NOVA_ADAPTME": "1", "X264_NOVA_VBVGUARD": "1", "X264_NOVA_STATS": "1"}),
    "NOVA5-60": (NOVA,  ["--crf", "17", "--sync-lookahead", "0", "--me", "dia", "--trellis", "1", "--rc-lookahead", "60", "--aq-strength", "0.8", "--threads", "1"],
                 {"X264_NOVA_SLIM": "5", "X264_NOVA_DUP": "1", "X264_NOVA_QPADAPT": "1", "X264_NOVA_ADAPTME": "2", "X264_NOVA_VBVGUARD": "1", "X264_NOVA_STATS": "1"}),
}


def log_row(row):
    row["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(RAW, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def sps_pps_hash(path_str):
    data = open(path_str, "rb").read(16384)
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


def score_pair(ref_y4m_win, ref_yuv_win, dist_y4m_win, dist_yuv_win, s2_step=4, with_cambi=True):
    r_s2 = subprocess.run([SSIMU2, ref_yuv_win, dist_yuv_win, "1280", "720", str(s2_step)],
                          capture_output=True, text=True, check=True)
    s2 = json.loads(r_s2.stdout)
    feat = ":feature=name=cambi" if with_cambi else ""
    cmd_v = [
        FFMPEG_WIN, "-hide_banner", "-y",
        "-i", dist_y4m_win, "-i", ref_y4m_win,
        "-lavfi",
        f"[0:v]split[a1][a2];[1:v]split[b1][b2];"
        f"[a1][b1]libvmaf=model=version=vmaf_v0.6.1neg{feat}:log_fmt=json:log_path=vmaf.json:n_threads=8[v1];"
        f"[a2][b2]xpsnr[v2]",
        "-map", "[v1]", "-f", "null", "-",
        "-map", "[v2]", "-f", "null", "-",
    ]
    r_v = subprocess.run(cmd_v, cwd=str(WORK), capture_output=True, text=True, check=True)
    vj = json.loads((WORK / "vmaf.json").read_text(encoding="utf-8"))
    seq = [f["metrics"]["vmaf"] for f in vj["frames"]]
    diffs = [seq[i+1] - seq[i] for i in range(len(seq) - 1)]
    sigma_t = math.sqrt(sum(d * d for d in diffs) / max(1, len(diffs)))
    negs = sorted(seq)
    neg = sum(negs) / len(negs)
    neg_p5 = negs[max(0, int(0.05 * len(negs)))]
    cambi = None
    if with_cambi:
        cs = [f["metrics"].get("cambi") for f in vj["frames"] if "cambi" in f["metrics"]]
        if cs:
            cambi = sum(cs) / len(cs)
    m = re.search(r"XPSNR\s+y:\s*([\d.]+|inf)\s+u:\s*([\d.]+|inf)\s+v:\s*([\d.]+|inf)", r_v.stderr)
    xpy = 999.0 if (m and m.group(1) == "inf") else (float(m.group(1)) if m else 0.0)
    return {
        "neg": round(neg, 4), "neg_p5": round(neg_p5, 4), "sigma_t": round(sigma_t, 4),
        "s2": round(s2["ssimu2"], 4), "s2_p5": round(s2["ssimu2_p5"], 4),
        "xpsnr_y": round(xpy, 4),
        "cambi": round(cambi, 4) if cambi is not None else None,
    }


def run_witnesses():
    print("=== WITNESSES ===", flush=True)
    ref_y4m, ref_yuv = WORK / "w_ref.y4m", WORK / "w_ref.yuv"
    shf_y4m, shf_yuv = WORK / "w_shf.y4m", WORK / "w_shf.yuv"
    src = CLIPS_DIR / "irl_01_motion60.mkv"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-t", "2",
                    "-filter_complex", "[0:v]fps=60,zscale=1280:720:filter=lanczos,format=yuv420p,split[o1][o2]",
                    "-map", "[o1]", "-f", "yuv4mpegpipe", str(ref_y4m),
                    "-map", "[o2]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(ref_yuv)], check=True)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-t", "2",
                    "-filter_complex", "[0:v]fps=60,zscale=1280:720:filter=lanczos,select='gte(n,1)',setpts=PTS-STARTPTS,format=yuv420p,split[o1][o2]",
                    "-map", "[o1]", "-f", "yuv4mpegpipe", str(shf_y4m),
                    "-map", "[o2]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(shf_yuv)], check=True)
    ok_id = score_pair(f"{WORK_WIN}\\w_ref.y4m", f"{WORK_WIN}\\w_ref.yuv",
                       f"{WORK_WIN}\\w_ref.y4m", f"{WORK_WIN}\\w_ref.yuv", s2_step=4, with_cambi=False)
    ok_sh = score_pair(f"{WORK_WIN}\\w_ref.y4m", f"{WORK_WIN}\\w_ref.yuv",
                       f"{WORK_WIN}\\w_shf.y4m", f"{WORK_WIN}\\w_shf.yuv", s2_step=4, with_cambi=False)
    print(f"Identity: {ok_id}\nShift-1 : {ok_sh}", flush=True)
    log_row({"part": "witness", "kind": "identity", **ok_id})
    log_row({"part": "witness", "kind": "shift1", **ok_sh})
    assert ok_id["neg"] >= 97.0 and ok_id["s2"] >= 99.5 and ok_id["xpsnr_y"] >= 99.0
    assert ok_sh["neg"] <= ok_id["neg"] - 15.0 and ok_sh["s2"] < 20.0 and ok_sh["s2_p5"] < 0.0 and ok_sh["xpsnr_y"] < 50.0


def encode_once(cfg_name, y4m, out_264, crf_override=None):
    binp, extra, envx = CONFIGS[cfg_name]
    args = list(extra)
    if crf_override is not None:
        args[args.index("--crf") + 1] = str(crf_override)
    env = os.environ.copy(); env.update(envx)
    cmd = ["/usr/bin/time", "-f", "U=%U S=%S RSS=%M WALL=%e", binp,
           *COMMON_CLI, *args, "--quiet", "-o", str(out_264), str(y4m)]
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
    tl = [l for l in r.stderr.splitlines() if l.startswith("U=")][-1]
    p = dict(kv.split("=") for kv in tl.split())
    u, s = float(p["U"]), float(p["S"])
    ma = re.search(r"adaptme_hits=(\d+)\s+vbvguard_hits=(\d+)", r.stderr)
    ah, vh = (int(ma.group(1)), int(ma.group(2))) if ma else (0, 0)
    return round(u + s, 4), round(int(p["RSS"]) / 1024.0, 2), round(float(p["WALL"]), 4), ah, vh


def main():
    if RAW.exists():
        RAW.unlink()
    run_witnesses()
    rng = random.Random(2201)
    cfg_names = list(CONFIGS.keys())
    for cname in CLIPS:
        src = CLIPS_DIR / f"{cname}.mkv"
        ref_y4m, ref_yuv = WORK / f"{cname}_ref.y4m", WORK / f"{cname}_ref.yuv"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-t", "8",
                        "-filter_complex", "[0:v]fps=60,zscale=1280:720:filter=lanczos,format=yuv420p,split[o1][o2]",
                        "-map", "[o1]", "-f", "yuv4mpegpipe", str(ref_y4m),
                        "-map", "[o2]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(ref_yuv)], check=True)
        scored = {}
        for rep in range(3):
            order = list(cfg_names)
            rng.shuffle(order)
            for cfg in order:
                out = WORK / f"{cname}_{cfg}.264"
                cpu_s, rss_mb, wall_s, ah, vh = encode_once(cfg, ref_y4m, out)
                kbps = round(out.stat().st_size * 8 / 8000.0, 1)
                row = {"part": "irl", "clip": cname, "cfg": cfg, "rep": rep,
                       "cpu_s": cpu_s, "rss_mb": rss_mb, "wall_s": wall_s, "kbps": kbps,
                       "adaptme_hits": ah, "vbvguard_hits": vh}
                if cfg not in scored:
                    hdr = sps_pps_hash(str(out))
                    dy4m, dyuv = WORK / "d.y4m", WORK / "d.yuv"
                    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(out),
                                    "-filter_complex", "[0:v]format=yuv420p,split[o1][o2]",
                                    "-map", "[o1]", "-f", "yuv4mpegpipe", str(dy4m),
                                    "-map", "[o2]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(dyuv)], check=True)
                    sc = score_pair(f"{WORK_WIN}\\{cname}_ref.y4m", f"{WORK_WIN}\\{cname}_ref.yuv",
                                    f"{WORK_WIN}\\d.y4m", f"{WORK_WIN}\\d.yuv", s2_step=4, with_cambi=True)
                    scored[cfg] = {"hdr": hdr, **sc}
                row.update(scored[cfg])
                log_row(row)
                print(f"[022] {cname:16s} {cfg:8s} r{rep} | cpu={cpu_s:5.2f}s rss={rss_mb:5.1f}M {kbps:5.0f}k NEG={row['neg']:5.2f} p5={row['neg_p5']:5.2f} sig={row['sigma_t']:.3f} S2={row['s2']:5.2f} p5={row['s2_p5']:5.2f} XP={row['xpsnr_y']:5.2f} ah={ah} vh={vh}", flush=True)
        for crf in (16, 15):
            out = WORK / f"{cname}_D_crf{crf}.264"
            encode_once("D_stock", ref_y4m, out, crf_override=crf)
            kbps = round(out.stat().st_size * 8 / 8000.0, 1)
            dy4m, dyuv = WORK / "d.y4m", WORK / "d.yuv"
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(out),
                            "-filter_complex", "[0:v]format=yuv420p,split[o1][o2]",
                            "-map", "[o1]", "-f", "yuv4mpegpipe", str(dy4m),
                            "-map", "[o2]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(dyuv)], check=True)
            sc = score_pair(f"{WORK_WIN}\\{cname}_ref.y4m", f"{WORK_WIN}\\{cname}_ref.yuv",
                            f"{WORK_WIN}\\d.y4m", f"{WORK_WIN}\\d.yuv", s2_step=4, with_cambi=False)
            log_row({"part": "rd", "clip": cname, "cfg": f"D_crf{crf}", "crf": crf, "kbps": kbps, **sc})
            out.unlink(missing_ok=True)
        ref_y4m.unlink(missing_ok=True)
        ref_yuv.unlink(missing_ok=True)
    print("\nSTUDY 022 COMPLETE!", flush=True)


if __name__ == "__main__":
    main()

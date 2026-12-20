#!/usr/bin/env python3
"""Study 018 confirmation experiment: x264-nova Pareto frontier vs D_stock and prod_old.
Part 1: 8 clips (8s = 480 frames = 4 GOPs) x 5 configs x 3 reps randomized + RD curve (D crf=16, 15).
Part 2: Parallel scaling N = 1, 2, 4 simultaneous encodes (D_stock, NOVA-20, NOVA-40) on 2 clips x 2 reps.
"""
import hashlib, json, os, pathlib, random, re, subprocess, time

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw.jsonl"
WORK = pathlib.Path("/mnt/d/resource-lab-tmp/018")
WORK.mkdir(parents=True, exist_ok=True)
WORK_WIN = r"D:\resource-lab-tmp\018"

STOCK = "/home/kil/x264-lab/x264/x264"
NOVA = "/home/kil/x264-lab/x264-nova/x264"
SSIMU2 = "/mnt/d/projects/astra/work/ssimu2-cli/target/release/ssimu2-yuv.exe"
FFMPEG_WIN = "ffmpeg.exe"

CLIPS = {
    "WITCHER3": ("/mnt/d/projects/astra/clips/WITCHER3.mkv", True),
    "CSGO":     ("/mnt/d/projects/astra/clips/CSGO.mkv", True),
    "DOTA2":    ("/mnt/d/projects/astra/clips/DOTA2.mkv", True),
    "RUST":     ("/mnt/d/projects/astra/clips/RUST.mkv", True),
    "cx_ZVFS":  ("/mnt/d/resource-lab-tmp/006/ref-cx_ZVFS.mkv", False),
    "na_IpEW":  ("/mnt/d/resource-lab-tmp/006/ref-na_IpEW.mkv", False),
    "na_Ns5v":  ("/mnt/d/resource-lab-tmp/006/ref-na_Ns5v.mkv", False),
    "ka_DVcc":  ("/mnt/d/resource-lab-tmp/006/ref-ka_DVcc.mkv", False),
}

COMMON_CLI = [
    "--preset", "veryfast", "--ref", "3", "--subme", "6",
    "--vbv-maxrate", "6000", "--vbv-bufsize", "12000",
    "--keyint", "120", "--min-keyint", "120", "--no-scenecut",
    "--sar", "1:1", "--colorprim", "bt709", "--transfer", "bt709", "--colormatrix", "bt709",
]

CONFIGS = {
    "prod_old": (STOCK, ["--crf", "17", "--me", "hex", "--trellis", "0", "--rc-lookahead", "10", "--aq-strength", "1.0", "--threads", "4"], {}),
    "D_stock":  (STOCK, ["--crf", "17", "--sync-lookahead", "0", "--me", "dia", "--trellis", "1", "--rc-lookahead", "20", "--aq-strength", "0.8", "--threads", "1"], {}),
    "NOVA-20":  (NOVA,  ["--crf", "17", "--sync-lookahead", "0", "--me", "dia", "--trellis", "1", "--rc-lookahead", "20", "--aq-strength", "0.8", "--threads", "1"],
                 {"X264_NOVA_SLIM": "3", "X264_NOVA_DUP": "1", "X264_NOVA_QPADAPT": "1"}),
    "NOVA-40":  (NOVA,  ["--crf", "17", "--sync-lookahead", "0", "--me", "dia", "--trellis", "1", "--rc-lookahead", "40", "--aq-strength", "0.8", "--threads", "1"],
                 {"X264_NOVA_SLIM": "3", "X264_NOVA_DUP": "1", "X264_NOVA_QPADAPT": "1"}),
    "NOVA-60":  (NOVA,  ["--crf", "17", "--sync-lookahead", "0", "--me", "dia", "--trellis", "1", "--rc-lookahead", "60", "--aq-strength", "0.8", "--threads", "1"],
                 {"X264_NOVA_SLIM": "4", "X264_NOVA_DUP": "1", "X264_NOVA_QPADAPT": "1"}),
}


def log_row(row):
    row["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(RAW, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def sps_pps_hash_annexb(path_str):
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


def worst_2s_kbps(h264_path):
    """Exact sliding 120-frame (2.0 s at 60 fps) peak bitrate via ffprobe packet sizes."""
    mkv = WORK / "tmp_peak.mkv"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-r", "60",
                    "-i", str(h264_path), "-c:v", "copy", str(mkv)], check=True)
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "packet=size", "-of", "csv=p=0", str(mkv)],
                       capture_output=True, text=True, check=True)
    sizes = [int(x) for x in r.stdout.splitlines() if x.strip().isdigit()]
    mkv.unlink(missing_ok=True)
    if len(sizes) < 120:
        return round(sum(sizes) * 8 / max(1, len(sizes) / 60.0) / 1000.0, 1)
    win = sum(sizes[:120])
    mx = win
    for i in range(120, len(sizes)):
        win += sizes[i] - sizes[i - 120]
        if win > mx:
            mx = win
    return round(mx * 8 / 2000.0, 1)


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
    negs = sorted(f["metrics"]["vmaf"] for f in vj["frames"])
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
        "neg": round(neg, 4), "neg_p5": round(neg_p5, 4),
        "s2": round(s2["ssimu2"], 4), "s2_p5": round(s2["ssimu2_p5"], 4),
        "xpsnr_y": round(xpy, 4),
        "cambi": round(cambi, 4) if cambi is not None else None,
    }


def run_witnesses():
    print("=== WITNESSES ===", flush=True)
    ref_y4m = WORK / "w_ref.y4m"
    ref_yuv = WORK / "w_ref.yuv"
    shf_y4m = WORK / "w_shf.y4m"
    shf_yuv = WORK / "w_shf.yuv"
    src = "/mnt/d/resource-lab-tmp/006/ref-cx_ZVFS.mkv"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-t", "2",
                    "-filter_complex", "[0:v]format=yuv420p,split[o1][o2]",
                    "-map", "[o1]", "-f", "yuv4mpegpipe", str(ref_y4m),
                    "-map", "[o2]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(ref_yuv)], check=True)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-t", "2",
                    "-filter_complex", "[0:v]select='gte(n,1)',setpts=PTS-STARTPTS,format=yuv420p,split[o1][o2]",
                    "-map", "[o1]", "-f", "yuv4mpegpipe", str(shf_y4m),
                    "-map", "[o2]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(shf_yuv)], check=True)
    ok_id = score_pair(f"{WORK_WIN}\\w_ref.y4m", f"{WORK_WIN}\\w_ref.yuv",
                       f"{WORK_WIN}\\w_ref.y4m", f"{WORK_WIN}\\w_ref.yuv", s2_step=4, with_cambi=False)
    ok_sh = score_pair(f"{WORK_WIN}\\w_ref.y4m", f"{WORK_WIN}\\w_ref.yuv",
                       f"{WORK_WIN}\\w_shf.y4m", f"{WORK_WIN}\\w_shf.yuv", s2_step=4, with_cambi=False)
    print(f"Identity: {ok_id}\nShift-1 : {ok_sh}", flush=True)
    log_row({"part": "witness", "kind": "identity", **ok_id})
    log_row({"part": "witness", "kind": "shift1", **ok_sh})
    assert ok_id["neg"] >= 97.0 and ok_id["s2"] >= 99.5 and ok_id["xpsnr_y"] >= 99.0, f"Identity witness failed: {ok_id}"
    assert ok_sh["neg"] <= ok_id["neg"] - 15.0 and ok_sh["s2"] < 0.0 and ok_sh["xpsnr_y"] < 50.0, f"Shift witness failed: {ok_sh}"


def encode_once(cfg_name, y4m, out_264, crf_override=None):
    binp, extra, envx = CONFIGS[cfg_name]
    args = list(extra)
    if crf_override is not None:
        idx = args.index("--crf")
        args[idx + 1] = str(crf_override)
    env = os.environ.copy()
    env.update(envx)
    cmd = ["/usr/bin/time", "-f", "U=%U S=%S RSS=%M WALL=%e", binp,
           *COMMON_CLI, *args, "--quiet", "-o", str(out_264), str(y4m)]
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
    tl = [l for l in r.stderr.splitlines() if l.startswith("U=")][-1]
    p = dict(kv.split("=") for kv in tl.split())
    u, s = float(p["U"]), float(p["S"])
    return round(u + s, 4), round(int(p["RSS"]) / 1024.0, 2), round(float(p["WALL"]), 4)


def run_part1(reps=3, seed=1801):
    print("\n=== PART 1: FRONTIER (8 clips x 5 configs x 3 reps + RD curve) ===", flush=True)
    rng = random.Random(seed)
    cfg_names = list(CONFIGS.keys())
    for cname, (src, need_scale) in CLIPS.items():
        ref_y4m = WORK / f"{cname}_ref.y4m"
        ref_yuv = WORK / f"{cname}_ref.yuv"
        vf = "fps=60,scale=1280:720:flags=lanczos,format=yuv420p" if need_scale else "format=yuv420p"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-t", "8",
                        "-filter_complex", f"[0:v]{vf},split[o1][o2]",
                        "-map", "[o1]", "-f", "yuv4mpegpipe", str(ref_y4m),
                        "-map", "[o2]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(ref_yuv)], check=True)
        scored = {}
        for rep in range(reps):
            order = list(cfg_names)
            rng.shuffle(order)
            for cfg in order:
                out = WORK / f"{cname}_{cfg}.264"
                cpu_s, rss_mb, wall_s = encode_once(cfg, ref_y4m, out)
                kbps = round(out.stat().st_size * 8 / 8000.0, 1)
                row = {"part": "frontier", "clip": cname, "cfg": cfg, "rep": rep,
                       "cpu_s": cpu_s, "rss_mb": rss_mb, "wall_s": wall_s, "kbps": kbps}
                if cfg not in scored:
                    hdr = sps_pps_hash_annexb(str(out))
                    pk2 = worst_2s_kbps(out)
                    dy4m = WORK / "tmp_d.y4m"
                    dyuv = WORK / "tmp_d.yuv"
                    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(out),
                                    "-filter_complex", "[0:v]format=yuv420p,split[o1][o2]",
                                    "-map", "[o1]", "-f", "yuv4mpegpipe", str(dy4m),
                                    "-map", "[o2]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(dyuv)], check=True)
                    sc = score_pair(f"{WORK_WIN}\\{cname}_ref.y4m", f"{WORK_WIN}\\{cname}_ref.yuv",
                                    f"{WORK_WIN}\\tmp_d.y4m", f"{WORK_WIN}\\tmp_d.yuv", s2_step=4, with_cambi=True)
                    scored[cfg] = {"hdr": hdr, "peak2s_kbps": pk2, **sc}
                row.update(scored[cfg])
                log_row(row)
                print(f"[P1] {cname:8s} {cfg:8s} r{rep} | cpu={cpu_s:5.2f}s rss={rss_mb:5.1f}M {kbps:5.0f}k pk2={row['peak2s_kbps']:5.0f}k NEG={row['neg']:5.2f} p5={row['neg_p5']:5.2f} S2={row['s2']:5.2f} p5={row['s2_p5']:5.2f} XP={row['xpsnr_y']:5.2f}", flush=True)
        # RD yardstick: D_stock at CRF 16 and CRF 15 (once)
        for crf in (16, 15):
            out = WORK / f"{cname}_D_crf{crf}.264"
            cpu_s, rss_mb, wall_s = encode_once("D_stock", ref_y4m, out, crf_override=crf)
            kbps = round(out.stat().st_size * 8 / 8000.0, 1)
            dy4m = WORK / "tmp_d.y4m"
            dyuv = WORK / "tmp_d.yuv"
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(out),
                            "-filter_complex", "[0:v]format=yuv420p,split[o1][o2]",
                            "-map", "[o1]", "-f", "yuv4mpegpipe", str(dy4m),
                            "-map", "[o2]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(dyuv)], check=True)
            sc = score_pair(f"{WORK_WIN}\\{cname}_ref.y4m", f"{WORK_WIN}\\{cname}_ref.yuv",
                            f"{WORK_WIN}\\tmp_d.y4m", f"{WORK_WIN}\\tmp_d.yuv", s2_step=4, with_cambi=False)
            log_row({"part": "rd", "clip": cname, "cfg": f"D_crf{crf}", "crf": crf, "kbps": kbps, **sc})
            out.unlink(missing_ok=True)
        # Keep WITCHER3 and na_Ns5v refs for Part 2; unlink others to save disk
        if cname not in ("WITCHER3", "na_Ns5v"):
            ref_y4m.unlink(missing_ok=True)
            ref_yuv.unlink(missing_ok=True)


def run_part2(reps=2, seed=1802):
    print("\n=== PART 2: PARALLEL SCALING (N=1,2,4 x D_stock, NOVA-20, NOVA-40) ===", flush=True)
    rng = random.Random(seed)
    for cname in ("WITCHER3", "na_Ns5v"):
        ref_y4m = WORK / f"{cname}_ref.y4m"
        for n in (1, 2, 4):
            for rep in range(reps):
                cfgs = ["D_stock", "NOVA-20", "NOVA-40"]
                rng.shuffle(cfgs)
                for cfg in cfgs:
                    binp, extra, envx = CONFIGS[cfg]
                    env = os.environ.copy()
                    env.update(envx)
                    t0 = time.monotonic()
                    procs = []
                    for i in range(n):
                        out = WORK / f"par_{cname}_{cfg}_{i}.264"
                        cmd = ["/usr/bin/time", "-f", "U=%U S=%S RSS=%M WALL=%e", binp,
                               *COMMON_CLI, *extra, "--quiet", "-o", str(out), str(ref_y4m)]
                        procs.append((out, subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)))
                    tot_rss = 0.0
                    tot_cpu = 0.0
                    for out, pr in procs:
                        _, err = pr.communicate()
                        assert pr.returncode == 0, f"Parallel encode failed: {err}"
                        tl = [l for l in err.splitlines() if l.startswith("U=")][-1]
                        p = dict(kv.split("=") for kv in tl.split())
                        tot_cpu += float(p["U"]) + float(p["S"])
                        tot_rss += int(p["RSS"]) / 1024.0
                        out.unlink(missing_ok=True)
                    wall = time.monotonic() - t0
                    vid_per_s = round((n * 8.0) / wall, 4)
                    row = {"part": "scale", "clip": cname, "n": n, "cfg": cfg, "rep": rep,
                           "wall_s": round(wall, 4), "video_s_per_s": vid_per_s,
                           "tot_cpu_s": round(tot_cpu, 4), "tot_rss_mb": round(tot_rss, 2)}
                    log_row(row)
                    print(f"[P2] {cname:8s} N={n} {cfg:7s} r{rep} | {vid_per_s:5.3f} vid_s/s wall={wall:5.2f}s tot_rss={tot_rss:6.1f}M", flush=True)
        ref_y4m.unlink(missing_ok=True)
        (WORK / f"{cname}_ref.yuv").unlink(missing_ok=True)


if __name__ == "__main__":
    if RAW.exists():
        RAW.unlink()
    run_witnesses()
    run_part1()
    run_part2()
    print("\nSTUDY 018 COMPLETE!", flush=True)

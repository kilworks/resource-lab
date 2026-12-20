#!/usr/bin/env python3
"""Study 017 confirmation experiment:
Part A: zscale=filter=lanczos vs scale=flags=lanczos on 5 real 1080p clips (3 reps randomized)
Part B: X264_NOVA_DUP=1 vs stock x264 on 4 real 30fps->60fps + 4 native 60fps clips (3 reps randomized)
Runs inside WSL2; invokes Windows ffmpeg.exe (libvmaf+xpsnr+cambi) and ssimu2-yuv.exe for scoring.
"""
import hashlib, json, os, pathlib, random, re, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw.jsonl"
WORK = pathlib.Path("/mnt/d/resource-lab-tmp/017")
WORK.mkdir(parents=True, exist_ok=True)
WORK_WIN = r"D:\resource-lab-tmp\017"

STOCK = "/home/kil/x264-lab/x264/x264"
NOVA = "/home/kil/x264-lab/x264-nova/x264"
SSIMU2 = "/mnt/d/projects/astra/work/ssimu2-cli/target/release/ssimu2-yuv.exe"
FFMPEG_WIN = "ffmpeg.exe"

CLIPS_1080P = {
    "cx_ZVFS": "/mnt/d/resource-lab-tmp/006/cx_ZVFS.mkv",
    "na_IpEW": "/mnt/d/resource-lab-tmp/006/na_IpEW.mkv",
    "na_xquf": "/mnt/d/resource-lab-tmp/006/na_xquf.mkv",
    "na_Ns5v": "/mnt/d/resource-lab-tmp/006/na_Ns5v.mkv",
    "na_KbhS": "/mnt/d/resource-lab-tmp/006/na_KbhS.mkv",
}

CLIPS_DUP_30 = {
    "na_Ns5v": ("/mnt/d/resource-lab-tmp/006/ref-na_Ns5v.mkv", False),
    "na_KbhS": ("/mnt/d/resource-lab-tmp/006/ref-na_KbhS.mkv", False),
    "ka_c564": ("/mnt/d/resource-lab-tmp/006/ref-ka_c564.mkv", False),
    "cx_XAV9": ("/mnt/d/resource-lab-tmp/006/ref-cx_XAV9.mkv", False),
}

CLIPS_DUP_60 = {
    "cx_ZVFS":  ("/mnt/d/resource-lab-tmp/006/ref-cx_ZVFS.mkv", False),
    "ka_DVcc":  ("/mnt/d/resource-lab-tmp/006/ref-ka_DVcc.mkv", False),
    "WITCHER3": ("/mnt/d/projects/astra/clips/WITCHER3.mkv", True),
    "CSGO":     ("/mnt/d/projects/astra/clips/CSGO.mkv", True),
}

D_X264_PARAMS = (
    "ref=3:subme=6:crf=17:vbv-maxrate=6000:vbv-bufsize=12000:"
    "keyint=120:min-keyint=120:scenecut=0:sync-lookahead=0:"
    "me=dia:trellis=1:rc-lookahead=20:aq-strength=0.8:threads=1:"
    "colorprim=bt709:transfer=bt709:colormatrix=bt709"
)

D_X264_CLI = [
    "--preset", "veryfast", "--ref", "3", "--subme", "6", "--crf", "17",
    "--vbv-maxrate", "6000", "--vbv-bufsize", "12000",
    "--keyint", "120", "--min-keyint", "120", "--no-scenecut",
    "--sync-lookahead", "0", "--me", "dia", "--trellis", "1",
    "--rc-lookahead", "20", "--aq-strength", "0.8", "--threads", "1",
    "--sar", "1:1", "--colorprim", "bt709", "--transfer", "bt709", "--colormatrix", "bt709",
]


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


def sps_pps_hash_mkv(mkv_path):
    h264 = WORK / "tmp_hdr.264"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(mkv_path),
         "-c:v", "copy", "-bsf:v", "h264_mp4toannexb", "-frames:v", "1", str(h264)],
        check=True,
    )
    return sps_pps_hash_annexb(str(h264))


def score_pair(ref_y4m_win, ref_yuv_win, dist_y4m_win, dist_yuv_win, w, h, s2_step=4, with_cambi=True):
    r_s2 = subprocess.run([SSIMU2, ref_yuv_win, dist_yuv_win, str(w), str(h), str(s2_step)],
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
    print("=== WITNESSES (lossless identity + 1-frame shift) ===", flush=True)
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
                       f"{WORK_WIN}\\w_ref.y4m", f"{WORK_WIN}\\w_ref.yuv", 1280, 720, s2_step=4, with_cambi=False)
    ok_sh = score_pair(f"{WORK_WIN}\\w_ref.y4m", f"{WORK_WIN}\\w_ref.yuv",
                       f"{WORK_WIN}\\w_shf.y4m", f"{WORK_WIN}\\w_shf.yuv", 1280, 720, s2_step=4, with_cambi=False)
    print(f"Identity witness: {ok_id}", flush=True)
    print(f"Shifted  witness: {ok_sh}", flush=True)
    log_row({"part": "witness", "kind": "identity", **ok_id})
    log_row({"part": "witness", "kind": "shift1", **ok_sh})
    assert ok_id["neg"] >= 97.0 and ok_id["s2"] >= 99.5 and ok_id["xpsnr_y"] >= 99.0, f"Identity witness failed: {ok_id}"
    assert ok_sh["neg"] <= ok_id["neg"] - 15.0 and ok_sh["s2"] < 0.0 and ok_sh["xpsnr_y"] < 50.0, f"Shift witness failed: {ok_sh}"


def run_part_a(reps=3, seed=1701):
    print("\n=== PART A: zscale vs scale (5 real 1080p clips, 10s, 3 reps) ===", flush=True)
    rng = random.Random(seed)
    for cname, src in CLIPS_1080P.items():
        # Build true 1080p60 lossless reference once
        ref1080_y4m = WORK / f"a_{cname}_1080.y4m"
        ref1080_yuv = WORK / f"a_{cname}_1080.yuv"
        if not ref1080_y4m.exists():
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-t", "10",
                            "-filter_complex", "[0:v]fps=60,format=yuv420p,split[o1][o2]",
                            "-map", "[o1]", "-f", "yuv4mpegpipe", str(ref1080_y4m),
                            "-map", "[o2]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(ref1080_yuv)], check=True)
        scored_once = {}
        for rep in range(reps):
            conds = ["scale", "zscale"]
            rng.shuffle(conds)
            for cond in conds:
                out_mkv = WORK / f"a_{cname}_{cond}.mkv"
                vf = "fps=60,scale=1280:720:flags=lanczos,setsar=1" if cond == "scale" else "fps=60,zscale=1280:720:filter=lanczos,setsar=1"
                cmd = [
                    "/usr/bin/time", "-f", "U=%U S=%S RSS=%M WALL=%e",
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-threads", "1", "-i", src, "-t", "10", "-an",
                    "-vf", vf, "-pix_fmt", "yuv420p",
                    "-c:v", "libx264", "-preset", "veryfast", "-x264-params", D_X264_PARAMS,
                    str(out_mkv),
                ]
                r = subprocess.run(cmd, capture_output=True, text=True, check=True)
                tl = [l for l in r.stderr.splitlines() if l.startswith("U=")][-1]
                p = dict(kv.split("=") for kv in tl.split())
                cpu_s = round(float(p["U"]) + float(p["S"]), 4)
                rss_mb = round(int(p["RSS"]) / 1024.0, 2)
                wall_s = round(float(p["WALL"]), 4)
                kbps = round(out_mkv.stat().st_size * 8 / 10000.0, 1)
                row = {"part": "A", "clip": cname, "cond": cond, "rep": rep,
                       "cpu_s": cpu_s, "rss_mb": rss_mb, "wall_s": wall_s, "kbps": kbps}
                if cond not in scored_once:
                    hdr = sps_pps_hash_mkv(out_mkv)
                    up_y4m = WORK / "a_up.y4m"
                    up_yuv = WORK / "a_up.yuv"
                    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(out_mkv),
                                    "-filter_complex", "[0:v]zscale=1920:1080:filter=spline36,format=yuv420p,split[o1][o2]",
                                    "-map", "[o1]", "-f", "yuv4mpegpipe", str(up_y4m),
                                    "-map", "[o2]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(up_yuv)], check=True)
                    sc = score_pair(f"{WORK_WIN}\\a_{cname}_1080.y4m", f"{WORK_WIN}\\a_{cname}_1080.yuv",
                                    f"{WORK_WIN}\\a_up.y4m", f"{WORK_WIN}\\a_up.yuv", 1920, 1080, s2_step=10, with_cambi=False)
                    scored_once[cond] = {"hdr": hdr, **sc}
                row.update(scored_once[cond])
                log_row(row)
                print(f"[A] {cname:8s} {cond:6s} r{rep} | cpu={cpu_s:5.2f}s rss={rss_mb:5.1f}M {kbps:5.0f}k NEG={row['neg']:.2f} S2={row['s2']:.2f} XP={row['xpsnr_y']:.2f} hdr={row['hdr']}", flush=True)
        # Clean huge 1080p uncompressed intermediates per clip
        ref1080_y4m.unlink(missing_ok=True)
        ref1080_yuv.unlink(missing_ok=True)


def run_part_b(reps=3, seed=1702):
    print("\n=== PART B: X264_NOVA_DUP=1 vs stock (4x 30fps + 4x 60fps, 8s, 3 reps) ===", flush=True)
    rng = random.Random(seed)
    all_clips = [(k, v[0], v[1], "30to60") for k, v in CLIPS_DUP_30.items()] + \
                [(k, v[0], v[1], "native60") for k, v in CLIPS_DUP_60.items()]
    for cname, src, need_scale, group in all_clips:
        ref_y4m = WORK / f"b_{cname}.y4m"
        ref_yuv = WORK / f"b_{cname}.yuv"
        if not ref_y4m.exists():
            vf = "fps=60,scale=1280:720:flags=lanczos,format=yuv420p" if need_scale else "format=yuv420p"
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-t", "8",
                            "-filter_complex", f"[0:v]{vf},split[o1][o2]",
                            "-map", "[o1]", "-f", "yuv4mpegpipe", str(ref_y4m),
                            "-map", "[o2]", "-f", "rawvideo", "-pix_fmt", "yuv420p", str(ref_yuv)], check=True)
        scored_once = {}
        for rep in range(reps):
            conds = ["stock", "nova_dup"]
            rng.shuffle(conds)
            for cond in conds:
                out_264 = WORK / f"b_{cname}_{cond}.264"
                binp = STOCK if cond == "stock" else NOVA
                env = os.environ.copy()
                if cond == "nova_dup":
                    env["X264_NOVA_DUP"] = "1"
                cmd = ["/usr/bin/time", "-f", "U=%U S=%S RSS=%M WALL=%e", binp,
                       *D_X264_CLI, "--quiet", "-o", str(out_264), str(ref_y4m)]
                r = subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
                tl = [l for l in r.stderr.splitlines() if l.startswith("U=")][-1]
                p = dict(kv.split("=") for kv in tl.split())
                cpu_s = round(float(p["U"]) + float(p["S"]), 4)
                rss_mb = round(int(p["RSS"]) / 1024.0, 2)
                wall_s = round(float(p["WALL"]), 4)
                kbps = round(out_264.stat().st_size * 8 / 8000.0, 1)
                row = {"part": "B", "group": group, "clip": cname, "cond": cond, "rep": rep,
                       "cpu_s": cpu_s, "rss_mb": rss_mb, "wall_s": wall_s, "kbps": kbps}
                if cond not in scored_once:
                    hdr = sps_pps_hash_annexb(str(out_264))
                    dy4m = WORK / "b_dist.y4m"
                    dyuv = WORK / "b_dist.yuv"
                    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(out_264),
                                    "-f", "yuv4mpegpipe", str(dy4m),
                                    "-f", "rawvideo", "-pix_fmt", "yuv420p", str(dyuv)], check=True)
                    sc = score_pair(f"{WORK_WIN}\\b_{cname}.y4m", f"{WORK_WIN}\\b_{cname}.yuv",
                                    f"{WORK_WIN}\\b_dist.y4m", f"{WORK_WIN}\\b_dist.yuv", 1280, 720, s2_step=4, with_cambi=True)
                    scored_once[cond] = {"hdr": hdr, **sc}
                row.update(scored_once[cond])
                log_row(row)
                print(f"[B:{group:8s}] {cname:8s} {cond:8s} r{rep} | cpu={cpu_s:5.2f}s rss={rss_mb:5.1f}M {kbps:5.0f}k NEG={row['neg']:.2f} S2={row['s2']:.2f} XP={row['xpsnr_y']:.2f} hdr={row['hdr']}", flush=True)
        ref_y4m.unlink(missing_ok=True)
        ref_yuv.unlink(missing_ok=True)


if __name__ == "__main__":
    if RAW.exists():
        RAW.unlink()
    run_witnesses()
    run_part_a()
    run_part_b()
    print("\nSTUDY 017 COMPLETE!", flush=True)

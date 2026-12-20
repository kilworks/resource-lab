#!/usr/bin/env python3
"""Study 016 confirmation experiment: x264-nova SLIM (SIMD fenc packing + LRU lowres[1..3]).
162 main randomized runs (6 clips x 3 lookaheads x 3 modes x 3 reps)
+ 30 ablation/scaling runs (SLIM2 at la=20,60; stock/SLIM3/SLIM4 at la=100) = 192 runs.
"""
import hashlib, json, os, pathlib, random, re, subprocess, time

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw.jsonl"
WORK = pathlib.Path("/mnt/d/resource-lab-tmp/016")
WORK.mkdir(parents=True, exist_ok=True)

STOCK = "/home/kil/x264-lab/x264/x264"
NOVA = "/home/kil/x264-lab/x264-nova/x264"

CLIPS = {
    "cx_ZVFS":  ("/mnt/d/resource-lab-tmp/006/ref-cx_ZVFS.mkv", False),
    "na_Ns5v":  ("/mnt/d/resource-lab-tmp/006/ref-na_Ns5v.mkv", False),
    "ka_DVcc":  ("/mnt/d/resource-lab-tmp/006/ref-ka_DVcc.mkv", False),
    "WITCHER3": ("/mnt/d/projects/astra/clips/WITCHER3.mkv", True),
    "CSGO":     ("/mnt/d/projects/astra/clips/CSGO.mkv", True),
    "DOTA2":    ("/mnt/d/projects/astra/clips/DOTA2.mkv", True),
}

BASE_CLI = [
    "--preset", "veryfast", "--ref", "3", "--subme", "6", "--crf", "17",
    "--vbv-maxrate", "6000", "--vbv-bufsize", "12000",
    "--keyint", "120", "--min-keyint", "120", "--no-scenecut",
    "--sync-lookahead", "0", "--me", "dia", "--trellis", "1",
    "--aq-strength", "0.8", "--threads", "1",
    "--sar", "1:1", "--colorprim", "bt709", "--transfer", "bt709", "--colormatrix", "bt709",
]


def log_row(row):
    row["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(RAW, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def run_one(kind, clip, y4m, la, mode, rep):
    out = WORK / f"{clip}_{mode}_{la}.264"
    binp = STOCK if mode == "stock" else NOVA
    env = os.environ.copy()
    if mode.startswith("SLIM"):
        env["X264_NOVA_SLIM"] = mode[4:]
        env["X264_NOVA_STATS"] = "1"
    cmd = [
        "/usr/bin/time", "-f", "U=%U S=%S RSS=%M WALL=%e", binp,
        *BASE_CLI, "--rc-lookahead", str(la), "--quiet", "-o", str(out), str(y4m),
    ]
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
    tl = [l for l in r.stderr.splitlines() if l.startswith("U=")][-1]
    p = dict(kv.split("=") for kv in tl.split())
    u, s = float(p["U"]), float(p["S"])
    rss_mb = round(int(p["RSS"]) / 1024.0, 2)
    wall_s = round(float(p["WALL"]), 4)
    md5 = hashlib.md5(out.read_bytes()).hexdigest()
    hits = misses = slots = None
    m = re.search(r"lr_hits=(\d+)\s+lr_misses=(\d+)\s+slots=(\d+)", r.stderr)
    if m:
        hits, misses, slots = int(m.group(1)), int(m.group(2)), int(m.group(3))
    out.unlink(missing_ok=True)
    row = {
        "kind": kind, "clip": clip, "la": la, "mode": mode, "rep": rep,
        "user_s": round(u, 4), "sys_s": round(s, 4), "cpu_s": round(u + s, 4),
        "wall_s": wall_s, "rss_mb": rss_mb, "md5": md5,
        "lr_hits": hits, "lr_misses": misses, "lr_slots": slots,
    }
    log_row(row)
    return row


def main():
    if RAW.exists():
        RAW.unlink()
    rng = random.Random(1601)
    for cname, (src, need_scale) in CLIPS.items():
        y4m = WORK / f"{cname}_5s.y4m"
        if not y4m.exists():
            vf = "fps=60,scale=1280:720:flags=lanczos,format=yuv420p" if need_scale else "format=yuv420p"
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-t", "5",
                            "-vf", vf, "-f", "yuv4mpegpipe", str(y4m)], check=True)
        # Main randomized matrix: la=20, 40, 60 x stock, SLIM3, SLIM4 x 3 reps
        for la in [20, 40, 60]:
            for rep in range(3):
                modes = ["stock", "SLIM3", "SLIM4"]
                rng.shuffle(modes)
                for mode in modes:
                    row = run_one("main", cname, y4m, la, mode, rep)
                    print(f"[main] {cname:8s} la={la:3d} {mode:5s} r{rep} | cpu={row['cpu_s']:5.2f}s (s={row['sys_s']:.2f}) rss={row['rss_mb']:6.1f}M md5={row['md5'][:10]}", flush=True)
        # Ablation: SLIM2 at la=20, 60
        for la in [20, 60]:
            row = run_one("ablation", cname, y4m, la, "SLIM2", 0)
            print(f"[abl ] {cname:8s} la={la:3d} SLIM2 r0 | cpu={row['cpu_s']:5.2f}s rss={row['rss_mb']:6.1f}M md5={row['md5'][:10]}", flush=True)
        # Scaling: la=100
        modes100 = ["stock", "SLIM3", "SLIM4"]
        rng.shuffle(modes100)
        for mode in modes100:
            row = run_one("scale100", cname, y4m, 100, mode, 0)
            print(f"[s100] {cname:8s} la=100 {mode:5s} r0 | cpu={row['cpu_s']:5.2f}s rss={row['rss_mb']:6.1f}M md5={row['md5'][:10]}", flush=True)
        y4m.unlink(missing_ok=True)
    print("\nSTUDY 016 COMPLETE!", flush=True)


if __name__ == "__main__":
    main()

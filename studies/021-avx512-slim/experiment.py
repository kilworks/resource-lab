#!/usr/bin/env python3
"""Study 021 confirmation experiment: Zen 5 AVX-512 SLIM5 (BP16-FOR) vs SLIM4 vs stock
across all 6 real IRL clips (5s = 300 frames), la = 20, 40, 60 (3 reps randomized) + la = 100 (1 rep).
"""
import hashlib, json, os, pathlib, random, re, subprocess, time

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw.jsonl"
WORK = pathlib.Path("/mnt/d/resource-lab-tmp/021")
WORK.mkdir(parents=True, exist_ok=True)
CLIPS_DIR = pathlib.Path("/mnt/d/resource-lab-tmp/020/clips")

STOCK = "/home/kil/x264-lab/x264/x264"
NOVA = "/home/kil/x264-lab/x264-nova/x264"

CLIPS = [
    "irl_01_motion60",
    "irl_02_walk60",
    "irl_03_night60",
    "irl_04_detail60",
    "irl_05_walk30",
    "irl_06_street30",
]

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
    rng = random.Random(2101)
    for cname in CLIPS:
        src = CLIPS_DIR / f"{cname}.mkv"
        y4m = WORK / f"{cname}_5s.y4m"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-t", "5",
                        "-vf", "fps=60,zscale=1280:720:filter=lanczos,format=yuv420p",
                        "-f", "yuv4mpegpipe", str(y4m)], check=True)
        for la in (20, 40, 60):
            for rep in range(3):
                modes = ["stock", "SLIM4", "SLIM5"]
                rng.shuffle(modes)
                for mode in modes:
                    row = run_one("main", cname, y4m, la, mode, rep)
                    print(f"[main] {cname:16s} la={la:3d} {mode:5s} r{rep} | cpu={row['cpu_s']:5.2f}s rss={row['rss_mb']:6.1f}M md5={row['md5'][:10]}", flush=True)
        modes100 = ["stock", "SLIM4", "SLIM5"]
        rng.shuffle(modes100)
        for mode in modes100:
            row = run_one("scale100", cname, y4m, 100, mode, 0)
            print(f"[s100] {cname:16s} la=100 {mode:5s} r0 | cpu={row['cpu_s']:5.2f}s rss={row['rss_mb']:6.1f}M md5={row['md5'][:10]}", flush=True)
        y4m.unlink(missing_ok=True)
    print("\nSTUDY 021 COMPLETE!", flush=True)


if __name__ == "__main__":
    main()

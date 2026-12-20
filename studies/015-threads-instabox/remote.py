"""Runs on the rented VM: python3 remote.py v/*.mkv ; kick.json = production's options. One JSON line per measure in result.jsonl"""
import json, os, pathlib, random, subprocess, sys, time

KICK, CPUS, S = json.load(open("kick.json")), os.cpu_count(), 20
VMAF = os.environ["FF_VMAF"]  # an ffmpeg with libvmaf, for the score only: the encodes use the machine's own
CONDS = {"auto/auto": (None, None), "1/auto": (1, None), "1/4": (1, 4), "1/3": (1, 3), "1/2": (1, 2), "1/1": (1, 1)}
TAG = "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,settb=1/60,setpts=N"
out, rng = open("result.jsonl", "w"), random.Random(15)


def encode(c, clip, dst):
    dec, enc = CONDS[c]
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *(["-threads", str(dec)] if dec else []), "-t", str(S), "-i", clip,
            "-map", "0:v:0", "-map", "0:a:0?", *KICK, *(["-threads", str(enc)] if enc else []), dst]


def stat():
    v = [int(x) for x in open("/proc/stat").readline().split()[1:9]]
    return sum(v), v[7]


def run(commands):
    a, t0, cpu, rss = stat(), time.perf_counter(), 0, 0
    for p in [subprocess.Popen(c) for c in commands]:
        _, status, u = os.wait4(p.pid, 0)
        assert status == 0, commands[0]
        cpu, rss = cpu + u.ru_utime + u.ru_stime, rss + u.ru_maxrss / 1024
    b = stat()
    return {"seconds": time.perf_counter() - t0, "cpu_s": cpu, "rss_mb": rss, "steal": (b[1] - a[1]) / max(1, b[0] - a[0])}


def score(path, ref):
    subprocess.run([VMAF, "-v", "error", "-nostdin", "-i", path, "-i", ref, "-lavfi", f"[0:v]{TAG}[d];[1:v]{TAG}[r];[d][r]libvmaf=model='version=vmaf_v0.6.1neg':"
                    f"feature='name=psnr|name=float_ssim':n_threads={CPUS}:log_fmt=json:log_path=score.json", "-f", "null", "-"], check=True)
    f = [r["metrics"] for r in json.load(open("score.json"))["frames"]]
    v, mean = sorted(r["vmaf"] for r in f), lambda k: sum(r[k] for r in f) / len(f)
    return {"neg": mean("vmaf"), "neg_p5": v[len(v) // 20], "psnr_y": mean("psnr_y"), "ssim": mean("float_ssim"), "compared": len(v)}


def write(**row):
    out.write(json.dumps(row) + "\n")
    out.flush()


clips, quick = sys.argv[1:], "QUICK" in os.environ
for clip in clips:
    name = pathlib.Path(clip).stem
    vf = KICK[KICK.index("-vf") + 1]
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-t", str(S), "-i", clip, "-an", "-vf", vf, "-c:v", "libx264", "-preset", "ultrafast", "-qp", "0", "ref.mkv"], check=True)
    control = score("ref.mkv", "ref.mkv")
    assert control["psnr_y"] >= 60 and control["compared"] >= S * 60 - 2, control
    for rep in range(1 if quick else 3):
        for c in rng.sample(list(CONDS), len(CONDS)):
            m = run([encode(c, clip, "out.mkv")])
            if rep == 0:
                m.update(score("out.mkv", "ref.mkv"), kbps=os.path.getsize("out.mkv") * 8 / 1000 / S)
                assert m["compared"] == control["compared"], (m, control)
            write(kind="seul", clip=name, rep=rep, condition=c, **m)
for rep in range(0 if quick else 2):
    for clip in [c for c in clips if pathlib.Path(c).stem in ("na_Ns5v", "cx_ZVFS")]:
        for n, c in rng.sample([(1, "auto/auto"), (2, "auto/auto"), (2, "1/2"), (4, "1/1")], 4):
            m = run([encode(c, clip, f"n{i}.mkv") for i in range(n)])
            write(kind="machine", clip=pathlib.Path(clip).stem, rep=rep, n=n, condition=c, video_s_per_s=n * S / m["seconds"], **m)
print("fini")

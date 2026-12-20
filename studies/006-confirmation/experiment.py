"""Confirmation on videos no earlier study touched, with production's whole chain: demux, decode, scale, corner mark, audio."""
import hashlib, json, os, pathlib, subprocess, sys, time

import psutil

VODLOOP = pathlib.Path(os.environ.get("VODLOOP", "C:/Users/kil/Downloads/02 - Projects/vodloop"))
sys.path.insert(0, str(VODLOOP / "v2" / "pc"))
import pc_feed  # noqa: E402

KICK = list(pc_feed.regop.kick("/home/ubuntu/v2/nanatty247"))
BASELINE = ("ref=3:keyint=120:min-keyint=120:scenecut=0:sar=1/1:colorprim=bt709:transfer=bt709:colormatrix=bt709:range=tv:subme=6")  # production until the result of 006 was deployed
WORK = pathlib.Path("D:/resource-lab-tmp/006")
WORK.mkdir(parents=True, exist_ok=True)
SOURCES = json.loads(pathlib.Path(__file__).with_name("sources.json").read_text(encoding="utf-8"))  # name: [file, second]
SECONDS, REPS, BLOCKS, CPUS = 40, 1, list(SOURCES), [8, 9, 10, 11]
NEW = ":sync-lookahead=0:me=dia:trellis=1:rc-lookahead=20"
CONDITIONS = {
    "deploye": dict(dec=2, enc=4, x=""),
    "D_t1_la20_aq08": dict(dec=1, enc=1, x=NEW + ":aq-strength=0.8"),
    "B_t2_la20_aq08": dict(dec=1, enc=2, x=NEW + ":aq-strength=0.8"),
    "E_t1_la20": dict(dec=1, enc=1, x=NEW),
    "deploye_crf16": dict(dec=2, enc=4, x="", crf="16"),  # production's rate/quality curve: a yardstick, its headers differ
    "deploye_crf15": dict(dec=2, enc=4, x="", crf="15"),
}
META = {"ffmpeg": subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split("\n")[0][:60],
        "kick_sha": hashlib.sha256(" ".join(KICK).encode()).hexdigest()[:12]}
RUN = dict(cwd=WORK, check=True, capture_output=True, creationflags=psutil.IDLE_PRIORITY_CLASS)


def clip(name):
    out = WORK / f"{name}.mkv"
    if not out.exists():
        src, at = SOURCES[name]
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", str(at), "-i", src, "-t", str(SECONDS), "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy", str(out)], **RUN)
    return out


def command(name, p, out):
    """Production's command line, with the thread counts and x264 options of the condition."""
    (WORK / f"{name}.txt").write_text(f"file '{clip(name).as_posix()}'\n")
    k = list(KICK)
    k[k.index("-x264-params") + 1] = BASELINE + p["x"]
    k[k.index("-crf") + 1] = p.get("crf", k[k.index("-crf") + 1])
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-filter_threads", "1", "-threads", str(p["dec"]),
            "-f", "concat", "-safe", "0", "-i", f"{name}.txt", "-map", "0:v:0", "-map", "0:a:0?", *k, "-threads", str(p["enc"]), str(out)]


def run(commands, cpus):
    """Run the commands together on CPUS; totals of peak memory and CPU, wall time."""
    t0, procs = time.perf_counter(), []
    for c in commands:
        q = subprocess.Popen(c, cwd=WORK, stderr=subprocess.PIPE, creationflags=psutil.IDLE_PRIORITY_CLASS)
        z = psutil.Process(q.pid)
        z.cpu_affinity(cpus)
        procs.append((q, z, {}))
    while any(q.poll() is None for q, *_ in procs):
        for _, z, s in procs:
            try:
                m, c = z.memory_info(), z.cpu_times()
                s.update(private=m.peak_pagefile, ws=m.peak_wset, cpu=c.user + c.system)
            except psutil.Error:
                pass
        time.sleep(0.03)
    seconds = time.perf_counter() - t0
    for q, *_ in procs:
        if q.returncode:
            raise RuntimeError(q.stderr.read().decode(errors="replace")[:250])
    return {"private_mb": sum(s["private"] for *_, s in procs) / 2**20, "ws_mb": sum(s["ws"] for *_, s in procs) / 2**20, "cpu_s": sum(s["cpu"] for *_, s in procs), "seconds": seconds}


def reference(name):
    out = WORK / f"ref-{name}.mkv"
    if not out.exists():
        c = command(name, CONDITIONS["deploye"], "x")
        subprocess.run([*c[:c.index("-map")], "-map", "0:v:0", "-vf", KICK[KICK.index("-vf") + 1], "-c:v", "libx264", "-preset", "ultrafast", "-qp", "0", "-threads", "4", str(out)], **RUN)
    return out


def score(path, ref):
    """Frames paired by index. cambi = banding (higher is worse), which VMAF barely sees and a lower AQ strength could cause."""
    tag = "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,settb=1/60,setpts=N"
    graph = (f"[0:v]{tag}[d];[1:v]{tag}[r];[d][r]libvmaf=model='version=vmaf_v0.6.1neg':"
             "feature='name=psnr|name=float_ssim|name=cambi':n_threads=12:log_fmt=json:log_path=score.json")
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "2", "-i", str(path), "-threads", "2", "-i", str(ref), "-lavfi", graph, "-f", "null", "-"], **RUN)
    f = [r["metrics"] for r in json.loads((WORK / "score.json").read_text())["frames"]]
    v, mean = sorted(r["vmaf"] for r in f), lambda k: sum(r[k] for r in f) / len(f)
    return {"neg": mean("vmaf"), "neg_p5": v[len(v) // 20], "neg_min": v[0], "psnr_y": mean("psnr_y"), "ssim": mean("float_ssim"), "cambi": mean("cambi"), "compared": len(v)}


def packets(path):
    """Frame count, mean rate and worst 2 s rate (Kick takes at most 8000 kb/s)."""
    sizes = [int(x.strip(",")) for x in subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=size", "-of", "csv=p=0", str(path)], **RUN).stdout.decode().split()]
    total, worst, w = sum(sizes), 0, 0
    for i, s in enumerate(sizes):
        w += s - (sizes[i - 120] if i >= 120 else 0)
        worst = max(worst, w)
    return {"frames": len(sizes), "kbps": total * 8 / 1000 / (len(sizes) / 60), "kbps_2s_max": worst * 8 / 2000}


def headers(path):
    h = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-c", "copy", "-bsf:v", "h264_mp4toannexb,filter_units=pass_types=7-8", "-frames:v", "1", "-f", "h264", "-"], **RUN).stdout
    return hashlib.md5(h).hexdigest()[:8]


def measure(block, p):
    out = WORK / "out.mkv"
    s = run([command(block, p, out)], CPUS)
    audio = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-map", "0:a?", "-c", "copy", "-f", "md5", "-"], **RUN).stdout.decode().strip()[-8:]
    got, q = packets(out), score(out, reference(block))
    if got["frames"] != q["compared"] or got["frames"] != packets(reference(block))["frames"]:
        raise RuntimeError(f"images: {got['frames']} encodees, {q['compared']} comparees")
    return {**s, **got, **q, "identity": headers(out), "audio": audio}

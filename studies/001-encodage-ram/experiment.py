"""Peak memory, CPU, duration and output identity of vodloop's PC encode, by thread and lookahead settings."""
import hashlib, json, os, pathlib, re, subprocess, sys, time

import psutil

VODLOOP = pathlib.Path(os.environ.get("VODLOOP", "C:/Users/kil/Downloads/02 - Projects/vodloop"))
sys.path.insert(0, str(VODLOOP / "v2" / "pc"))
import pc_feed  # noqa: E402  the production command, not a copy of it

KICK = list(pc_feed.regop.kick("/home/ubuntu/v2/nanatty247"))
BASELINE = ("ref=3:keyint=120:min-keyint=120:scenecut=0:sar=1/1:colorprim=bt709:transfer=bt709:colormatrix=bt709:range=tv:subme=6")  # production until the result of 006 was deployed
CLIPS = pathlib.Path(__file__).with_name("clips")  # gitignored, made by make_clips.py, sha256 in clips.json
WORK = pathlib.Path("D:/resource-lab-tmp/001")  # C: is nearly full
WORK.mkdir(parents=True, exist_ok=True)
CORES = [8, 9, 10, 11]  # the PC is in use: four logical CPUs, idle priority
REPS = 5
BLOCKS = ["h264x1", "av1x1", "vp9x1", "h264x3"]
# defaut24 = what ffmpeg and x264 pick on 24 logical CPUs at 720p (x264 caps at height/16/2 = 22), written out because the
# affinity above would change their choice. The pilot of 2026-12-20 wrongly used 36.
CONDITIONS = {
    "deploye": dict(filt=1, dec=2, enc=4, x=""),
    "defaut24": dict(filt=24, dec=16, enc=22, x=""),
    "dec1": dict(filt=1, dec=1, enc=4, x=""),
    "dec1_sync0": dict(filt=1, dec=1, enc=4, x=":sync-lookahead=0"),
}
META = {"ffmpeg": subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split("\n")[0][:60],
        "kick_sha": hashlib.sha256(" ".join(KICK).encode()).hexdigest()[:12]}
_quality = {}


def md5(path, stream):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", stream, "-c", "copy", "-f", "md5", "-"], capture_output=True, text=True, check=True)
    return r.stdout.strip().split("=")[1]


def reference(clip):
    """Lossless picture the encoder receives: same demuxer, same filters, corner mark included."""
    out = WORK / f"ref-{clip.stem}.mkv"
    if not out.exists():
        (WORK / "ref.txt").write_text(f"file '{clip.as_posix()}'\n")
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "2", "-f", "concat", "-safe", "0", "-i", "ref.txt", "-map", "0:v:0", "-vf", KICK[KICK.index("-vf") + 1],
                        "-c:v", "libx264", "-preset", "ultrafast", "-qp", "0", "-threads", "4", str(out)], cwd=WORK, check=True, creationflags=psutil.IDLE_PRIORITY_CLASS)
    return out


def vmaf(path, ref, shift=0):
    """Frames are paired by index. `shift` drops that many frames of the encode, for the control of the instrument."""
    graph = (f"[0:v]trim=start_frame={shift},setpts=N/60/TB,format=yuv420p[d];[1:v]setpts=N/60/TB,format=yuv420p[r];"
             "[d][r]libvmaf=shortest=1:n_threads=4:log_fmt=json:log_path=vmaf.json")
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "2", "-i", str(path), "-threads", "2", "-i", str(ref), "-lavfi", graph, "-f", "null", "-"],
                   cwd=WORK, check=True, capture_output=True, creationflags=psutil.IDLE_PRIORITY_CLASS)
    frames = sorted(f["metrics"]["vmaf"] for f in json.loads((WORK / "vmaf.json").read_text())["frames"])
    return {"vmaf_mean": sum(frames) / len(frames), "vmaf_p1": frames[len(frames) // 100], "vmaf_min": frames[0], "vmaf_frames": len(frames)}


def quality(path, clip, key):
    if key not in _quality:
        _quality[key] = vmaf(path, reference(clip))
    return _quality[key]


def measure(block, p):
    codec, n = block.split("x")
    clip, n = CLIPS / f"{codec}.mkv", int(n)
    if psutil.virtual_memory().available < 1.8 * 2**30:
        raise RuntimeError("moins de 1,8 Go libres")
    (WORK / "parts.txt").write_text(f"file '{clip.as_posix()}'\n")
    k = list(KICK)
    k[k.index("-x264-params") + 1] = BASELINE + p["x"]
    t0, procs = time.perf_counter(), []
    for j in range(n):
        q = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-filter_threads", str(p["filt"]), "-threads", str(p["dec"]),
                              "-f", "concat", "-safe", "0", "-i", "parts.txt", "-map", "0:v:0", "-map", "0:a:0?", *k, "-threads", str(p["enc"]), f"{j}.mkv"],
                             cwd=WORK, stderr=subprocess.PIPE, creationflags=psutil.IDLE_PRIORITY_CLASS)
        z = psutil.Process(q.pid)
        z.cpu_affinity(CORES)
        procs.append((q, z, {}))
    while any(q.poll() is None for q, _, _ in procs):
        for q, z, s in procs:
            try:
                m, c = z.memory_info(), z.cpu_times()
                s.update(private=m.peak_pagefile, ws=m.peak_wset, cpu=c.user + c.system, threads=max(s.get("threads", 0), z.num_threads()))
            except psutil.Error:
                pass
        time.sleep(0.03)
    seconds = time.perf_counter() - t0
    for q, _, _ in procs:
        if q.returncode:
            raise RuntimeError(q.stderr.read().decode(errors="replace")[:200])
    out = WORK / "0.mkv"
    info = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets,r_frame_rate,width,height", "-of", "csv=p=0", str(out)],
                          capture_output=True, text=True, check=True).stdout.strip()
    video = md5(out, "0:v")
    return {"private_mb": sum(s["private"] for *_, s in procs) / 2**20, "ws_mb": sum(s["ws"] for *_, s in procs) / 2**20,
            "cpu_s": sum(s["cpu"] for *_, s in procs), "seconds": seconds, "threads": procs[0][2]["threads"], "kb": out.stat().st_size >> 10,
            "identity": [video, md5(out, "0:a"), re.sub(r"\s", "", info)], **quality(out, clip, video)}

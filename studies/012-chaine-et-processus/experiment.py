"""Peak committed memory of the chain part by part, and of N encodes in one process or in N."""
import pathlib, subprocess, time

import psutil

REPS = 3
CLIPS = pathlib.Path(__file__).parents[1] / "001-encodage-ram" / "clips"
BLOCKS = ["h264", "av1", "vp9"]
CONDITIONS = {"dec1": ("dec", 1), "dec2": ("dec", 2), "dec4": ("dec", 4), "dec8": ("dec", 8), "chaine": ("chain", 1), "complet": ("full", 1),
              "synth": ("synth", 0), "synth_x264": ("synth", 1), "proc2": ("many", 2), "proc4": ("many", 4), "un2": ("one", 2), "un4": ("one", 4)}
META = {"ffmpeg": subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split("\n")[0][:60]}
N = ["-frames:v", "600"]
VF = ["-vf", "scale=1280:720:flags=lanczos,fps=60,setsar=1,format=yuv420p"]
X = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-profile:v", "high", "-level:v", "3.2", "-maxrate", "6000k", "-bufsize", "12000k", "-x264-params",
     "ref=3:keyint=120:min-keyint=120:scenecut=0:subme=6:sync-lookahead=0:me=dia:trellis=1:rc-lookahead=20:aq-strength=0.8", "-threads", "1"]
NULL = ["-f", "null", "-"]


def commands(block, kind, n):
    src = next(CLIPS.glob(block + ".*"))
    head = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-filter_threads", "1"]
    if kind == "synth":
        return [head + ["-f", "lavfi", "-i", "testsrc2=s=1280x720:r=60", *N, "-pix_fmt", "yuv420p", *(X if n else []), *NULL]]
    read = ["-threads", str(n if kind == "dec" else 1), "-i", str(src)]
    if kind == "one":
        return [head + read * n + [a for i in range(n) for a in ("-map", f"{i}:v:0", *VF, *N, *X, *NULL)]]
    tail = {"dec": N, "chain": VF + N}.get(kind, VF + N + X)
    return [head + read + ["-map", "0:v:0", *tail, *NULL]] * (n if kind == "many" else 1)


def measure(block, c):
    if psutil.virtual_memory().available < 2.5 * 2**30:
        raise RuntimeError("moins de 2,5 Go libres")
    t0 = time.perf_counter()
    ps = [subprocess.Popen(x, stderr=subprocess.PIPE, creationflags=psutil.IDLE_PRIORITY_CLASS) for x in commands(block, *c)]
    peak = {p.pid: 0 for p in ps}
    z = {p.pid: psutil.Process(p.pid) for p in ps}
    for x in z.values():
        x.cpu_affinity([8, 9, 10, 11])
    while any(p.poll() is None for p in ps):
        for pid, x in z.items():
            try:
                peak[pid] = max(peak[pid], x.memory_info().peak_pagefile)
            except psutil.Error:
                pass
        time.sleep(0.01)
    for p in ps:
        if p.returncode:
            raise RuntimeError(p.stderr.read().decode(errors="replace")[:200])
    return {"private_mb": sum(peak.values()) / 2**20, "seconds": time.perf_counter() - t0}

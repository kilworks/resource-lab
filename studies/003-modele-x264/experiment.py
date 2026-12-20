"""Measure the peak committed memory of x264 (through ffmpeg, synthetic source) for the configurations model.py predicts."""
import subprocess, time

import psutil

REPS = 5
BLOCKS = ["640x360", "1280x720", "1920x1080"]
CONDITIONS = {"base": {}, "T2": dict(threads=2), "T8": dict(threads=8), "T16": dict(threads=16), "T22": dict(threads=22),
              "S0": dict(sync=0), "L20": dict(lookahead=20), "L40": dict(lookahead=40)}
META = {"ffmpeg": subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split("\n")[0][:60]}


def measure(block, c):
    if psutil.virtual_memory().available < 1.5 * 2**30:
        raise RuntimeError("moins de 1,5 Go libres")
    x = f"ref=3:keyint=120:min-keyint=120:scenecut=0:subme=6:sync-lookahead={c.get('sync', 4)}:rc-lookahead={c.get('lookahead', 10)}"
    t0 = time.perf_counter()
    q = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-filter_threads", "1", "-f", "lavfi", "-i", f"testsrc2=s={block}:r=60",
                          "-frames:v", "240", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-profile:v", "high", "-maxrate", "6000k",
                          "-bufsize", "12000k", "-x264-params", x, "-threads", str(c.get("threads", 4)), "-f", "null", "-"],
                         stderr=subprocess.PIPE, creationflags=psutil.IDLE_PRIORITY_CLASS)
    z, peak = psutil.Process(q.pid), 0
    z.cpu_affinity([8, 9, 10, 11])
    while q.poll() is None:
        try:
            peak = z.memory_info().peak_pagefile
        except psutil.Error:
            pass
        time.sleep(0.01)
    if q.returncode:
        raise RuntimeError(q.stderr.read().decode(errors="replace")[:200])
    return {"private_mb": peak / 2**20, "seconds": time.perf_counter() - t0}

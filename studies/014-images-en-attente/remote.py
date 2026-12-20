"""On the VM: CPU and size of lossless codecs against x264 at setting D, same 300 frames, one thread. Prints JSON lines."""
import json, os, pathlib, resource, subprocess, sys

D = ("-c:v libx264 -preset veryfast -crf 17 -profile:v high -level:v 3.2 -maxrate 6000k -bufsize 12000k -threads 1 -x264-params "
     "ref=3:keyint=120:min-keyint=120:scenecut=0:subme=6:sync-lookahead=0:me=dia:trellis=1:rc-lookahead=20:aq-strength=0.8").split()
CODECS = {"utvideo": [], "ffvhuff": [], "magicyuv": [], "ffv1": ["-level", "3", "-slices", "4"]}
RAW = "-f rawvideo -pix_fmt yuv420p -s 1280x720 -r 60 -i".split()
CLIP, N, REPS = pathlib.Path(sys.argv[1]), *map(int, sys.argv[2:4])
W = CLIP.parent


def cpu(*args):
    """User plus system seconds of one ffmpeg."""
    a = resource.getrusage(resource.RUSAGE_CHILDREN)
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)], check=True)
    b = resource.getrusage(resource.RUSAGE_CHILDREN)
    return b.ru_utime + b.ru_stime - a.ru_utime - a.ru_stime


def md5(path, *pre):
    return subprocess.run(["ffmpeg", "-v", "error", "-nostdin", *pre, "-i", str(path), "-pix_fmt", "yuv420p", "-f", "md5", "-"], capture_output=True, check=True).stdout


for clip in [CLIP]:
    raw = W / "raw.yuv"
    cpu("-ss", 10, "-i", clip, "-an", "-vf", "scale=1280:720,fps=60,format=yuv420p", "-frames:v", N, "-f", "rawvideo", raw)
    assert os.path.getsize(raw) == N * 1280 * 720 * 3 // 2
    null = ["-f", "null", "-"]
    for rep in range(REPS):
        row = {"clip": clip.stem, "rep": rep, "lecture": cpu("-threads", 1, *RAW, raw, "-c:v", "wrapped_avframe", *null),
               "x264": cpu("-threads", 1, *RAW, raw, *D, *null)}
        for name, opt in CODECS.items():
            out = W / "c.nut"
            c = cpu("-threads", 1, *RAW, raw, "-c:v", name, *opt, "-threads", 1, "-f", "nut", out)
            d = cpu("-threads", 1, "-i", out, *null)
            row[name] = {"comprimer": c, "retablir": d, "taux": os.path.getsize(raw) / os.path.getsize(out)}
            if not rep:
                assert md5(out) == md5(raw, *RAW[:-1]), name  # lossless, or it does not count
        print(json.dumps(row), flush=True)

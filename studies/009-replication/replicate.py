"""Replication on a rented Linux machine with public videos: one game per run. python replicate.py <game>

Quality, CPU and resident memory of each setting alone, then N encodes at once below, at and above the CPU count."""
import hashlib, json, math, os, random, subprocess, sys, time

game, cpus = sys.argv[1], os.cpu_count()
URL = f"https://media.xiph.org/video/derf/twitch/y4m/{game}.y4m"
# production's picture chain without its corner mark (a private image)
VF = "scale=1280:720:flags=lanczos,fps=60,setsar=1,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"
BASE = "ref=3:keyint=120:min-keyint=120:scenecut=0:sar=1/1:colorprim=bt709:transfer=bt709:colormatrix=bt709:range=tv:subme=6"
NEW = ":sync-lookahead=0:me=dia:trellis=1:rc-lookahead=20"
SCALE_S = 15  # seconds of video per encode in the scale part
CONDITIONS = {  # decoder threads, encoder threads, x264 additions, CRF
    "deploye": (2, 4, "", 17), "D_t1_la20_aq08": (1, 1, NEW + ":aq-strength=0.8", 17), "B_t2_la20_aq08": (1, 2, NEW + ":aq-strength=0.8", 17),
    "E_t1_la20": (1, 1, NEW, 17), "deploye_crf16": (2, 4, "", 16), "deploye_crf15": (2, 4, "", 15)}


def sh(*a):
    return subprocess.run(a, check=True, capture_output=True, text=True).stdout


def encode(c, out, seconds=None):
    dec, enc, x, crf = CONDITIONS[c]
    return ["ffmpeg", "-v", "error", "-nostdin", "-y", "-filter_threads", "1", "-threads", str(dec), "-i", "source.mkv", "-vf", VF, "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
            "-profile:v", "high", "-level:v", "3.2", "-maxrate", "6000k", "-bufsize", "12000k", "-x264-params", BASE + x, "-threads", str(enc), *(["-t", str(seconds)] if seconds else []), out]


def run(commands):
    t0 = time.perf_counter()
    cpu = rss = 0
    for p in [subprocess.Popen(c) for c in commands]:
        _, status, u = os.wait4(p.pid, 0)
        assert status == 0, commands[0]
        cpu, rss = cpu + u.ru_utime + u.ru_stime, rss + u.ru_maxrss / 1024
    return {"seconds": time.perf_counter() - t0, "cpu_s": cpu, "rss_mb": rss}


def score(path):
    tag = "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,settb=1/60,setpts=N"
    sh("ffmpeg", "-v", "error", "-nostdin", "-i", path, "-i", "ref.mkv", "-lavfi",
       f"[0:v]{tag}[d];[1:v]{tag}[r];[d][r]libvmaf=model='version=vmaf_v0.6.1neg':feature='name=psnr|name=float_ssim|name=cambi':n_threads={cpus}:log_fmt=json:log_path=score.json", "-f", "null", "-")
    f = [r["metrics"] for r in json.load(open("score.json"))["frames"]]
    v, mean = sorted(r["vmaf"] for r in f), lambda k: sum(r[k] for r in f) / len(f)
    return {"neg": mean("vmaf"), "neg_p5": v[len(v) // 20], "psnr_y": mean("psnr_y"), "ssim": mean("float_ssim"), "cambi": mean("cambi"), "compared": len(v)}


subprocess.run(["curl", "-sSfL", "--retry", "3", "-o", "raw.y4m", URL], check=True)
# production receives compressed videos, so the source is compressed too (near transparent), and judged against what the encoder receives
sh("ffmpeg", "-v", "error", "-y", "-i", "raw.y4m", *(["-t", os.environ["CLIP_S"]] if "CLIP_S" in os.environ else []), "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", "source.mkv")
os.remove("raw.y4m")
sh("ffmpeg", "-v", "error", "-y", "-i", "source.mkv", "-vf", VF, "-c:v", "libx264", "-preset", "ultrafast", "-qp", "0", "ref.mkv")
frames = int(sh("ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", "ref.mkv").strip().strip(","))
control = score("ref.mkv")
assert control["psnr_y"] >= 60 and control["compared"] == frames, f"le mesureur ne retrouve pas une copie parfaite : {control}"

env = {"game": game, "cpus": cpus, "cpu": next(l.split(":")[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "ffmpeg": sh("ffmpeg", "-version").split("\n")[0][:70],
       "commit": os.environ.get("GITHUB_SHA", "")[:7], "frames": frames}
out, rng = open("result.jsonl", "w"), random.Random(game)


def write(**row):
    out.write(json.dumps({**row, "env": env}) + "\n")
    out.flush()


if __name__ == "__main__":  # study 008 imports what is above
    for rep in range(1):  # alone, whole clip: on the trial three runs differed by less than 1 %
        for c in rng.sample(list(CONDITIONS), len(CONDITIONS)):
            r = run([encode(c, "out.mkv")])
            if rep == 0:
                head = subprocess.run(["ffmpeg", "-v", "error", "-i", "out.mkv", "-c", "copy", "-bsf:v", "h264_mp4toannexb,filter_units=pass_types=7-8", "-frames:v", "1", "-f", "h264", "-"], check=True, capture_output=True).stdout
                r.update(score("out.mkv"), kbps=os.path.getsize("out.mkv") * 8 / 1000 / (frames / 60), identity=hashlib.md5(head).hexdigest()[:8])
                assert r["compared"] == frames
            write(kind="seul", rep=rep, condition=c, **r)
    for rep in range(2):
        for n in rng.sample([max(1, cpus // 2), cpus, 2 * cpus], 3):
            for c in rng.sample(["deploye", "D_t1_la20_aq08", "B_t2_la20_aq08"], 3):
                r = run([encode(c, f"n{i}.mkv", SCALE_S) for i in range(n)])
                write(kind="echelle", rep=rep, n=n, per_cpu=n / cpus, condition=c, video_s_per_s=n * SCALE_S / r["seconds"], **r)

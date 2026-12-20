"""Screening on short clips: quality, CPU and memory of the encoder alone. Exploratory: it ranks ideas, it proves nothing.

The encoder is fed the raw 720p60 picture production hands to x264 (same filters), so decode and scaling are not counted."""
import hashlib, json, os, pathlib, subprocess, sys, time

import psutil

VODLOOP = pathlib.Path(os.environ.get("VODLOOP", "C:/Users/kil/Downloads/02 - Projects/vodloop"))
sys.path.insert(0, str(VODLOOP / "v2" / "pc"))
import pc_feed  # noqa: E402

KICK = list(pc_feed.regop.kick("/home/ubuntu/v2/nanatty247"))
WORK = pathlib.Path("D:/resource-lab-tmp/004")  # C: is nearly full
WORK.mkdir(parents=True, exist_ok=True)
SOURCES = json.loads(pathlib.Path(__file__).with_name("sources.json").read_text(encoding="utf-8"))  # name: [file, second]
FRAMES, REPS, BLOCKS = 240, 1, list(SOURCES)
BASE = "ref=3:keyint=120:min-keyint=120:scenecut=0:sar=1/1:colorprim=bt709:transfer=bt709:colormatrix=bt709:range=tv"


def x(extra="", threads=2, sync=0, preset="veryfast", subme=6):
    return ["-c:v", "libx264", "-preset", preset, "-crf", "17", "-profile:v", "high", "-level:v", "3.2", "-maxrate", "6000k", "-bufsize", "12000k",
            "-x264-params", f"{BASE}:subme={subme}:sync-lookahead={sync}" + (":" + extra if extra else ""), "-threads", str(threads)]


def nv(*extra, preset="p7", cq="19"):
    return ["-c:v", "h264_nvenc", "-preset", preset, "-tune", "hq", "-profile:v", "high", "-rc", "vbr", "-cq", cq, "-b:v", "0", "-maxrate", "6000k", "-bufsize", "12000k",
            "-g", "120", "-no-scenecut", "1", *extra]


CONDITIONS = {
    "prod": x(threads=4, sync=4), "t2s0": x(), "t1": x(threads=1),
    "la20": x("rc-lookahead=20"), "la40": x("rc-lookahead=40"), "la5": x("rc-lookahead=5"),
    "aq2": x("aq-mode=2"), "aq3": x("aq-mode=3"), "aq_08": x("aq-strength=0.8"), "qcomp70": x("qcomp=0.7"), "qcomp80": x("qcomp=0.8"),
    "psy_off": x("psy=0"), "deblock-1": x("deblock=-1,-1"), "weightp2": x("weightp=2"), "badapt2": x("b-adapt=2"), "bf5": x("bframes=5"),
    "mixed": x("mixed-refs=1"), "trellis1": x("trellis=1"), "umh": x("me=umh"), "subme7": x(subme=7), "subme8": x(subme=8), "dia": x("me=dia"),
    "medium": x(preset="medium"), "slow": x(preset="slow"), "slower": x(preset="slower", subme=9),
    "nv_p4": nv(preset="p4"), "nv_p7": nv(), "nv_p7_full": nv("-multipass", "fullres", "-rc-lookahead", "20", "-spatial-aq", "1", "-temporal-aq", "1", "-bf", "3", "-b_ref_mode", "middle"),
    "nv_p7_full_b1": nv("-multipass", "fullres", "-rc-lookahead", "20", "-spatial-aq", "1", "-temporal-aq", "1", "-bf", "1"),
    "nv_p7_full_cq22": nv("-multipass", "fullres", "-rc-lookahead", "20", "-spatial-aq", "1", "-temporal-aq", "1", "-bf", "3", "-b_ref_mode", "middle", cq="22"),
    "nv_p7_full_cq25": nv("-multipass", "fullres", "-rc-lookahead", "20", "-spatial-aq", "1", "-temporal-aq", "1", "-bf", "3", "-b_ref_mode", "middle", cq="25"),
    "nv_p7_full_cq28": nv("-multipass", "fullres", "-rc-lookahead", "20", "-spatial-aq", "1", "-temporal-aq", "1", "-bf", "3", "-b_ref_mode", "middle", cq="28"),
    "nv_p4_full_cq25": nv("-multipass", "fullres", "-rc-lookahead", "20", "-spatial-aq", "1", "-temporal-aq", "1", "-bf", "3", "-b_ref_mode", "middle", preset="p4", cq="25"),
    "nv_p7_full_cq16": nv("-multipass", "fullres", "-rc-lookahead", "20", "-spatial-aq", "1", "-temporal-aq", "1", "-bf", "3", "-b_ref_mode", "middle", cq="16"),
}
META = {"ffmpeg": subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split("\n")[0][:60]}
RUN = dict(cwd=WORK, check=True, capture_output=True, creationflags=psutil.IDLE_PRIORITY_CLASS)
psutil.Process().cpu_affinity([8, 9, 10, 11])  # children inherit it: every thread count is therefore written out


def raw(name):
    out = WORK / f"{name}.nut"
    if not out.exists():
        src, at = SOURCES[name]
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "4", "-ss", str(at), "-i", src, "-map", "0:v:0", "-vf", KICK[KICK.index("-vf") + 1],
                        "-frames:v", str(FRAMES), "-c:v", "rawvideo", str(out)], **RUN)
    return out


def score(path, ref):
    graph = ("[0:v]setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,settb=1/60,setpts=N[d];[1:v]setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,settb=1/60,setpts=N[r];[d][r]libvmaf=model='version=vmaf_v0.6.1neg':"
             "feature='name=psnr|name=float_ssim':n_threads=4:log_fmt=json:log_path=score.json")
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "2", "-i", str(path), "-i", str(ref), "-lavfi", graph, "-f", "null", "-"], **RUN)
    f = [r["metrics"] for r in json.loads((WORK / "score.json").read_text())["frames"]]
    if len(f) != FRAMES:
        raise RuntimeError(f"{len(f)} images comparees")
    v = sorted(r["vmaf"] for r in f)
    return {"neg": sum(v) / len(v), "neg_p5": v[len(v) // 20], "psnr_y": sum(r["psnr_y"] for r in f) / len(f), "ssim": sum(r["float_ssim"] for r in f) / len(f)}


def measure(block, args):
    ref, out = raw(block), WORK / "out.mkv"
    t0 = time.perf_counter()
    q = subprocess.Popen(["ffmpeg", "-v", "error", "-nostdin", "-y", "-filter_threads", "1", "-threads", "1", "-i", str(ref), *args, str(out)], cwd=WORK, stderr=subprocess.PIPE, creationflags=psutil.IDLE_PRIORITY_CLASS)
    z, s = psutil.Process(q.pid), {}
    while q.poll() is None:
        try:
            m, c = z.memory_info(), z.cpu_times()
            s = {"private_mb": m.peak_pagefile / 2**20, "ws_mb": m.peak_wset / 2**20, "cpu_s": c.user + c.system}
        except psutil.Error:
            pass
        time.sleep(0.01)
    seconds = time.perf_counter() - t0
    if q.returncode:
        raise RuntimeError(q.stderr.read().decode(errors="replace")[:250])
    head = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-c", "copy", "-bsf:v", "h264_mp4toannexb,filter_units=pass_types=7-8", "-frames:v", "1", "-f", "h264", "-"], **RUN).stdout
    return {**s, "seconds": seconds, "kbps": out.stat().st_size * 8 / 1000 / (FRAMES / 60), **score(out, ref), "identity": hashlib.md5(head).hexdigest()[:8]}

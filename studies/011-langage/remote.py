"""Share of x264's time already in assembly, asm on and off, and the colour planes the other studies left out. x264 with symbols is in ./x264src."""
import hashlib, os, pathlib, re, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "009-replication"))
import replicate as r  # downloads the game, builds source and reference, checks the instrument

D = ":sync-lookahead=0:me=dia:trellis=1:rc-lookahead=20:aq-strength=0.8"
r.CONDITIONS = {"prod": (2, 4, "", 17), "D": (1, 1, D, 17), "no_chroma_me": (1, 1, D + ":chroma-me=0", 17)}
ASM = re.compile(r"_(mmx\w*|sse\w*|ssse3\w*|avx\w*|bmi\w*|lzcnt\w*|fma\w*|xop\w*)$")

r.sh("ffmpeg", "-v", "error", "-y", "-i", "ref.mkv", "-pix_fmt", "yuv420p", "ref.y4m")


def cli(extra, threads, out, *more):
    opts = [x for kv in (r.BASE + extra).split(":") for k, _, v in [kv.partition("=")] for x in ("--" + k, v)]
    return ["./x264src/x264", "--preset", "veryfast", "--crf", "17", "--profile", "high", "--level", "3.2", "--vbv-maxrate", "6000", "--vbv-bufsize", "12000",
            "--quiet", "--no-progress", "--threads", str(threads), *opts, *more, "-o", out, "ref.y4m"]


def md5(path):
    return hashlib.md5(pathlib.Path(path).read_bytes()).hexdigest()


for name, extra, threads in (("prod", "", 4), ("D", D, 1)):
    subprocess.run(["perf", "record", "-q", "-e", "cpu-clock", "-F", "999", "-o", "perf.data", *cli(extra, threads, "p.264")], check=True)
    text = r.sh("perf", "report", "-i", "perf.data", "--stdio", "--no-children", "-g", "none", "-F", "overhead,dso,symbol", "--percent-limit", "0")
    rows = [(float(m[1]), m[2], m[3], m[4].strip()) for m in re.finditer(r"^\s*([\d.]+)%\s+(\S+)\s+\[(.)\]\s+(.+)$", text, re.M)]
    mine = [x for x in rows if x[1] == "x264"]
    asm = sum(x[0] for x in mine if ASM.search(x[3]))
    c = sorted((x for x in mine if not ASM.search(x[3])), reverse=True)
    assert 95 < sum(x[0] for x in rows) < 101 and asm > 0, text[:2000]
    r.write(kind="profil", condition=name, asm=asm, c=sum(x[0] for x in c), other=sum(x[0] for x in rows if x[1] != "x264"),
            top_c=[(x[3], x[0]) for x in c[:15]], top_asm=[(x[3], x[0]) for x in sorted((x for x in mine if ASM.search(x[3])), reverse=True)[:15]])
for rep in range(2):
    for name, more in (("asm", ()), ("no_asm", ("--no-asm",))):
        r.write(kind="langage", rep=rep, condition=name, **r.run([cli(D, 1, name + ".264", *more)]), md5=md5(name + ".264"))
for name in r.CONDITIONS:
    m = r.run([r.encode(name, "out.mkv")])
    m.update(r.score("out.mkv"), kbps=os.path.getsize("out.mkv") * 8 / 1000 / (r.frames / 60))
    f = [x["metrics"] for x in r.json.load(open("score.json"))["frames"]]
    r.write(kind="couleur", condition=name, **{k: sum(x[k] for x in f) / len(f) for k in ("psnr_cb", "psnr_cr")}, **m)

"""Controls of the quality instrument: the reference against itself, one frame late, and two degraded encodes."""
import subprocess

import experiment as e

for codec in ("h264", "av1", "vp9"):
    ref = e.reference(e.CLIPS / f"{codec}.mkv")
    same, late = e.vmaf(ref, ref), e.vmaf(ref, ref, shift=1)
    bad = {}
    for crf in (23, 35):
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(ref), "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-threads", "4", "bad.mkv"], cwd=e.WORK, check=True)
        bad[crf] = e.vmaf(e.WORK / "bad.mkv", ref)
    print(codec, {k: {m: round(v, 2) for m, v in d.items()} for k, d in {"identique": same, "decale": late, "crf23": bad[23], "crf35": bad[35]}.items()}, flush=True)
    assert same["vmaf_mean"] > 95 and same["vmaf_mean"] > bad[23]["vmaf_mean"] > bad[35]["vmaf_mean"] and late["vmaf_mean"] < same["vmaf_mean"] - 1, codec
print("instrument ok")

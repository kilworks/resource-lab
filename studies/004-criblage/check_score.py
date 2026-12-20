"""Controls of the score: a lossless encode must match its reference exactly, tagged or not; one frame late must not."""
import subprocess

import experiment as e

ref = e.raw("nanatty60")
for name, tags in (("sans etiquette", []), ("etiquette bt709", ["-x264-params", e.BASE])):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(ref), "-c:v", "libx264", "-qp", "0", "-preset", "ultrafast", *tags, "-threads", "4", "lossless.mkv"], **e.RUN)
    s = e.score(e.WORK / "lossless.mkv", ref)
    print(name, {k: round(v, 3) for k, v in s.items()}, flush=True)
    assert s["psnr_y"] >= 60, f"{name}: a lossless copy does not match its reference"
subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(ref), "-vf", "tpad=start=1:start_mode=clone,trim=end_frame=240", "-c:v", "libx264", "-qp", "0", "-preset", "ultrafast", "-threads", "4", "late.mkv"], **e.RUN)
late = e.score(e.WORK / "late.mkv", ref)
print("decale", {k: round(v, 3) for k, v in late.items()})
assert late["psnr_y"] < 50
print("instrument ok")

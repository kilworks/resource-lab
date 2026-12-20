"""Cut the test clips (stream copy, 12 s): python make_clips.py h264=<file> av1=<file> vp9=<file>. Writes clips.json (sha256)."""
import hashlib, json, pathlib, subprocess, sys

here = pathlib.Path(__file__).parent
(here / "clips").mkdir(exist_ok=True)
meta = {}
for arg in sys.argv[1:]:
    name, src = arg.split("=", 1)
    out = here / "clips" / f"{name}.mkv"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "20", "-t", "12", "-i", src, "-map", "0:v:0", "-map", "0:a:0", "-c", "copy", str(out)], check=True)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,r_frame_rate", "-of", "csv=p=0", str(out)], capture_output=True, text=True, check=True).stdout.split()
    meta[name] = {"sha256": hashlib.sha256(out.read_bytes()).hexdigest(), "streams": probe}
(here / "clips.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
print(json.dumps(meta, indent=1))

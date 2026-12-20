"""Candidates of study 008 combined, on the six games it did not use. Run by the replicate workflow (clip_s = 20)."""
import hashlib, os, pathlib, random, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "009-replication"))
import replicate as r  # downloads the game, builds source and reference, checks the instrument

D = ":sync-lookahead=0:me=dia:trellis=1:rc-lookahead=20:aq-strength=0.8"
F = D + ":dct-decimate=0:partitions=p8x8,i8x8"
G = F + ":subme=7"
r.CONDITIONS = {"prod": (2, 4, "", 17), "D": (1, 1, D, 17), "F": (1, 1, F, 17), "G": (1, 1, G, 17), "H": (1, 1, G + ":psy-rd=0.7,0", 17)}
for c in random.Random("010" + r.game).sample(list(r.CONDITIONS), len(r.CONDITIONS)):
    m = r.run([r.encode(c, "out.mkv")])
    m.update(r.score("out.mkv"), kbps=os.path.getsize("out.mkv") * 8 / 1000 / (r.frames / 60))
    head = subprocess.run(["ffmpeg", "-v", "error", "-i", "out.mkv", "-c", "copy", "-bsf:v", "h264_mp4toannexb,filter_units=pass_types=7-8", "-frames:v", "1", "-f", "h264", "-"], check=True, capture_output=True).stdout
    assert m["compared"] == r.frames
    r.write(kind="seul", rep=0, condition=c, identity=hashlib.md5(head).hexdigest()[:8], **m)

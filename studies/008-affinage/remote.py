"""Exploratory: one change at a time around the winner, on clips study 009 has already used. It ranks ideas, it proves nothing.
Run by the replicate workflow (script = this file, clip_s = 20)."""
import hashlib, os, pathlib, random, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "009-replication"))
import replicate as r  # downloads the game, builds source and reference, checks the instrument


def d(extra="", la=20, aq="0.8"):  # x264 keeps the last value of a repeated option
    return (1, 1, f":sync-lookahead=0:me=dia:trellis=1:rc-lookahead={la}:aq-strength={aq}" + (":" + extra if extra else ""), 17)


r.CONDITIONS = {
    "prod": (2, 4, "", 17), "D": d(), "aq05": d(aq="0.5"), "aq06": d(aq="0.6"), "aq07": d(aq="0.7"), "aq2_08": d("aq-mode=2"),
    "psy07": d("psy-rd=0.7,0"), "psy04": d("psy-rd=0.4,0"), "ip12": d("ipratio=1.2"), "qc65": d("qcomp=0.65"), "la25": d(la=25), "ba2": d("b-adapt=2"),
    "subme7": d("subme=7"), "no_chroma_me": d("chroma-me=0"), "part_p8i8": d("partitions=p8x8,i8x8"), "no_decimate": d("dct-decimate=0")}
for c in random.Random(r.game).sample(list(r.CONDITIONS), len(r.CONDITIONS)):
    m = r.run([r.encode(c, "out.mkv")])
    m.update(r.score("out.mkv"), kbps=os.path.getsize("out.mkv") * 8 / 1000 / (r.frames / 60))
    head = subprocess.run(["ffmpeg", "-v", "error", "-i", "out.mkv", "-c", "copy", "-bsf:v", "h264_mp4toannexb,filter_units=pass_types=7-8", "-frames:v", "1", "-f", "h264", "-"], check=True, capture_output=True).stdout
    assert m["compared"] == r.frames
    r.write(kind="seul", rep=0, condition=c, identity=hashlib.md5(head).hexdigest()[:8], **m)

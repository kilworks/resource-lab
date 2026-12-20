"""Encode the pairs and shuffle them. The viewer's folder holds coded names only; the key stays in key.json, which the page never loads."""
import importlib.util, json, pathlib, random, secrets, shutil, subprocess, sys

HERE = pathlib.Path(__file__).parent
spec = importlib.util.spec_from_file_location("e6", HERE.parent / "006-confirmation" / "experiment.py")
e6 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e6)
WORK = pathlib.Path("D:/resource-lab-tmp/013")
CLIPS = ["na_IpEW", "na_KbhS", "na_Ns5v", "na_xquf", "cx_iyq9", "cx_XAV9", "cx_ZVFS", "ka_DVcc"]  # the eight videos study 006 measured
SETTINGS = {"ancien": e6.CONDITIONS["deploye"], "nouveau": e6.CONDITIONS["D_t1_la20_aq08"], "abime": dict(dec=2, enc=2, x="", crf="34")}
WITNESS = ["na_Ns5v", "cx_ZVFS"]
SECONDS = 12


def encode(clip, setting):
    out = WORK / "enc" / f"{clip}-{setting}.mp4"
    if not out.exists():
        c = e6.command(clip, SETTINGS[setting], "x")[:-1]
        e6.run([[*c, "-t", str(SECONDS), "-an", "-movflags", "+faststart", str(out)]], e6.CPUS)
    return out


def plan(rng):
    """Each clip twice, sides swapped the second time; two witnesses, old setting against a damaged one."""
    trials = [(c, *sides) for c in CLIPS for sides in (("ancien", "nouveau"), ("nouveau", "ancien"))]
    trials += [(WITNESS[0], "abime", "ancien"), (WITNESS[1], "ancien", "abime")]
    while True:
        rng.shuffle(trials)
        if all(a[0] != b[0] for a, b in zip(trials, trials[1:])):  # never the same clip twice in a row
            return trials


if __name__ == "__main__":
    t = plan(random.Random(1))
    assert len(t) == 18 and sum(x[1] == "nouveau" for x in t) == 8 and sum("abime" in x for x in t) == 2
    (WORK / "enc").mkdir(parents=True, exist_ok=True)
    view = WORK / "videos"
    if view.exists():
        sys.exit("déjà préparé : ranger D:/resource-lab-tmp/013/videos avant de refaire un tirage")
    view.mkdir()
    key = []
    for clip, one, two in plan(random.Random(secrets.randbits(64))):
        row = {"clip": clip, "1": one, "2": two, "files": []}
        for s in (one, two):
            name = secrets.token_hex(6) + ".mp4"
            shutil.copyfile(encode(clip, s), view / name)
            row["files"].append(name)
        key.append(row)
    (WORK / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
    (WORK / "trials.json").write_text(json.dumps([r["files"] for r in key]), encoding="utf-8")
    print(len(key), "essais,", sum(f.stat().st_size for f in view.iterdir()) >> 20, "Mo")

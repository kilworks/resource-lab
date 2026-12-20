"""Studies 015, 014 and 011 (second game) in one go on the InstaBox VM, as soon as it is free: python lab/vm.py [015 014 011]
The tools are in /data/home/lab (ffmpeg with libvmaf, x264 with its symbols). Each result comes back as soon as it is made."""
import os, pathlib, sys, time

ROOT = pathlib.Path(__file__).resolve().parents[1] / "studies"
sys.path.insert(0, "C:/Users/kil/Downloads/02 - Projects/instabox-farm")
os.environ.setdefault("IBX_PRIO", "1")
import ibx  # noqa: E402

L = "/data/home/lab"
JOBS = {  # folder on the VM, command, files brought back
    "015": ("r015", "cp ../kick.json . && FF_VMAF=$L/ff/bin/ffmpeg python3 ../remote015.py ../v/na_Ns5v.mkv ../v/cx_ZVFS.mkv ../v/na_xquf.mkv ../v/ka_DVcc.mkv",
            {"result.jsonl": "015-threads-instabox/raw.jsonl"}),
    "014": ("r014", "for c in na_Ns5v cx_ZVFS ka_DVcc; do python3 ../remote014.py ../v/$c.mkv 300 3 || exit 1; done > result.jsonl",
            {"result.jsonl": "014-images-en-attente/raw.jsonl"}),
    "011": ("r011", "ln -sfn ../x264src x264src; which perf || (sudo apt-get update -qq; sudo apt-get install -y -qq linux-perf); "
            "sudo sysctl -q kernel.perf_event_paranoid=-1 kernel.kptr_restrict=0; PATH=$L/bin:$L/ff/bin:$PATH CLIP_S=20 python3 ../011-langage/remote.py WITCHER3",
            {"result.jsonl": "011-langage/data/WITCHER3.jsonl"}),
}


def study(mid, name):
    d, cmd, files = JOBS[name]
    ibx.must(mid, f"mkdir -p {L}/{d}; rm -f {L}/{d}/rc")
    ibx.must(mid, f"cd {L}/{d}; printf '%s' {ibx.shlex.quote(cmd)} > go.sh; L={L} setsid nohup sh -c 'sh go.sh > log 2>&1; echo $? > rc' > /dev/null 2>&1 < /dev/null &")
    t0, rc = time.time(), ""
    while not rc and time.time() - t0 < 2 * 3600:
        time.sleep(20)
        rc = ibx.sh(mid, f"cat {L}/{d}/rc 2>/dev/null", 30)["stdout"].strip()
    print(time.strftime("%T"), name, f"code {rc or 'trop long'}, {time.time() - t0:.0f} s", ibx.sh(mid, f"tail -c 600 {L}/{d}/log", 30)["stdout"], flush=True)
    for src, dst in files.items():
        tmp = ROOT / (dst if rc == "0" else dst + ".partiel")
        tmp.parent.mkdir(exist_ok=True)
        ibx.pull(mid, f"{L}/{d}/{src}", tmp)
    if rc == "0":
        ibx.sh(mid, f"rm -rf {L}/{d}", 60)
    else:
        ibx.sh(mid, f"pkill -f '{L}/[r]0' ; pkill -f '[r]emote0'", 30)


if __name__ == "__main__":
    for name in sys.argv[1:] or list(JOBS):  # the VM is given back between two studies
        while True:
            with ibx.hold([ibx.ONE]) as m:
                if m:
                    print(time.strftime("%T"), name, "VM obtenue", flush=True)
                    try:
                        study(ibx.up(m), name)
                    except (Exception, SystemExit) as e:
                        print(time.strftime("%T"), name, "echec", str(e)[:400], flush=True)
                    break
            time.sleep(3)

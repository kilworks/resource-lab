"""python run.py: borrow the InstaBox VM, measure, write raw.jsonl"""
import os, pathlib, sys, time

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, "C:/Users/kil/Downloads/02 - Projects/instabox-farm")
os.environ.setdefault("IBX_PRIO", "1")
import ibx  # noqa: E402

CLIPS, DIR = ["na_Ns5v", "cx_ZVFS", "ka_DVcc"], "/data/home/lab014"
while True:
    with ibx.hold([ibx.ONE]) as name:
        if name:
            mid = ibx.up(name)
            print(name, "obtenue", flush=True)
            try:
                for c in CLIPS:
                    ibx.push(mid, f"D:/resource-lab-tmp/006/{c}.mkv", f"{DIR}/v/{c}.mkv")
                ibx.push(mid, str(HERE / "remote.py"), f"{DIR}/remote.py")
                print(ibx.must(mid, "lscpu | grep 'Model name'; nproc; uptime; ffmpeg -version | head -1"), flush=True)
                out = "".join(ibx.must(mid, f"python3 {DIR}/remote.py {DIR}/v/{c}.mkv 300 3", 600) for c in CLIPS)  # one call holds 600 s at most
                (HERE / "raw.jsonl").write_text(out, encoding="utf-8", newline="\n")
                print(len(out.splitlines()), "lignes")
            finally:
                ibx.sh(mid, f"rm -rf {DIR}", 60)
            break
    time.sleep(3)

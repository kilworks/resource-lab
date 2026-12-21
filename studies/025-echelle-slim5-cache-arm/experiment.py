#!/usr/bin/env python3
"""Study 025: Massive concurrency scaling N=1..24, WSL2 CCD pinning, and ARM64 NEON SLIM5 on Oracle A1."""
import json
import os
import pathlib
import random
import re
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw.jsonl"
SRC_MKV = pathlib.Path(r"D:\resource-lab-tmp\020\clips\irl_01_motion60.mkv")
STOCK_BIN = "/home/kil/x264-lab/x264/x264"
NOVA_BIN = "/home/kil/x264-lab/x264-nova/x264"
Y4M_300 = "/tmp/s025_irl01_300.y4m"
Y4M_180 = "/tmp/s025_irl01_180.y4m"
N_FRAMES_A = 300
N_FRAMES_C = 180
SEED = 2026025

CONFIGS = {
    "D_stock": (STOCK_BIN, "", 20),
    "NOVA5-20": (NOVA_BIN, "X264_NOVA_SLIM=5", 20),
    "NOVA5-40": (
        NOVA_BIN,
        "X264_NOVA_SLIM=5 X264_NOVA_DUP=1 X264_NOVA_QPADAPT=1 X264_NOVA_ADAPTME=1 X264_NOVA_VBVGUARD=1",
        40,
    ),
}


def to_wsl(p):
    s = str(pathlib.Path(p).resolve())
    return f"/mnt/{s[0].lower()}{s[2:].replace(chr(92), '/')}"


def log_row(row):
    row["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(RAW, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def ensure_y4m():
    cmd = (
        f"test -f '{Y4M_300}' || ffmpeg -hide_banner -loglevel error -y -i '{to_wsl(SRC_MKV)}' "
        f"-vf 'fps=60,scale=1280:720:flags=lanczos,format=yuv420p' -frames:v {N_FRAMES_A} -f yuv4mpegpipe '{Y4M_300}'; "
        f"test -f '{Y4M_180}' || ffmpeg -hide_banner -loglevel error -y -i '{to_wsl(SRC_MKV)}' "
        f"-vf 'fps=60,scale=1280:720:flags=lanczos,format=yuv420p' -frames:v {N_FRAMES_C} -f yuv4mpegpipe '{Y4M_180}'"
    )
    subprocess.run(["wsl", "-e", "bash", "-c", cmd], check=True)


def run_parallel_wsl(cfg_name, n_procs, cpuset=None, verify_md5=False):
    """Launch n_procs concurrent x264 encodes inside a single WSL2 bash coordinator."""
    binary, env_str, la = CONFIGS[cfg_name]
    task_prefix = f"taskset -c {cpuset} " if cpuset else ""
    out_dir = f"/tmp/s025_run_{cfg_name}_{n_procs}"
    py_runner = f"""
import concurrent.futures, hashlib, json, os, re, shutil, subprocess, time
out_dir = {out_dir!r}
shutil.rmtree(out_dir, ignore_errors=True)
os.makedirs(out_dir, exist_ok=True)
env = os.environ.copy()
for kv in {env_str!r}.split():
    k, v = kv.split('=', 1)
    env[k] = v

def worker(i):
    out_f = f"{{out_dir}}/w{{i}}.264"
    cmd = (
        f"{task_prefix}/usr/bin/time -v {binary} --preset veryfast --ref 3 --subme 6 "
        f"--vbv-maxrate 6000 --vbv-bufsize 12000 --keyint 120 --min-keyint 120 --no-scenecut "
        f"--sar 1:1 --colorprim bt709 --transfer bt709 --colormatrix bt709 "
        f"--crf 17 --sync-lookahead 0 --me dia --trellis 1 --rc-lookahead {la} "
        f"--aq-strength 0.8 --threads 1 --frames {N_FRAMES_A} -o '{{out_f}}' '{Y4M_300}'"
    )
    t0 = time.perf_counter()
    r = subprocess.run(["bash", "-c", cmd], env=env, capture_output=True, text=True)
    w = time.perf_counter() - t0
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-300:])
    m_rss = re.search(r"Maximum resident set size \\(kbytes\\):\\s*(\\d+)", r.stderr)
    m_usr = re.search(r"User time \\(seconds\\):\\s*([0-9.]+)", r.stderr)
    m_sys = re.search(r"System time \\(seconds\\):\\s*([0-9.]+)", r.stderr)
    rss = int(m_rss.group(1)) / 1024.0 if m_rss else 0.0
    cpu = (float(m_usr.group(1)) if m_usr else 0.0) + (float(m_sys.group(1)) if m_sys else 0.0)
    md5 = hashlib.md5(open(out_f, 'rb').read()).hexdigest() if ({verify_md5!r} and i == 0) else None
    os.remove(out_f)
    return {{"wall_s": round(w, 4), "cpu_s": round(cpu, 4), "rss_mb": round(rss, 2), "md5": md5}}

t_start = time.perf_counter()
with concurrent.futures.ThreadPoolExecutor(max_workers={n_procs}) as ex:
    res = list(ex.map(worker, range({n_procs})))
wall_total = time.perf_counter() - t_start
shutil.rmtree(out_dir, ignore_errors=True)
walls = sorted(x["wall_s"] for x in res)
p99_idx = min(len(walls) - 1, int(0.99 * len(walls)))
print(json.dumps({{
    "wall_total_s": round(wall_total, 4),
    "total_fps": round(({n_procs} * {N_FRAMES_A}) / wall_total, 2),
    "total_rss_mb": round(sum(x["rss_mb"] for x in res), 2),
    "mean_rss_mb": round(sum(x["rss_mb"] for x in res) / len(res), 2),
    "cpu_sum_s": round(sum(x["cpu_s"] for x in res), 3),
    "wall_p50_s": round(walls[len(walls)//2], 4),
    "wall_p99_s": round(walls[p99_idx], 4),
    "md5": res[0]["md5"],
}}))
"""
    r = subprocess.run(["wsl", "-e", "python3", "-c", py_runner], capture_output=True, text=True, check=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


def part_a_scaling():
    rng = random.Random(SEED)
    ns = [1, 2, 4, 8, 12, 16, 24]
    cfgs = ["D_stock", "NOVA5-20", "NOVA5-40"]
    print("=== PART A: Zen 5 Concurrency Scaling N=1..24 ===", flush=True)
    for n in ns:
        for blk in range(2):
            order = list(cfgs)
            rng.shuffle(order)
            for cfg in order:
                m = run_parallel_wsl(cfg, n, verify_md5=(blk == 0 and n in (1, 16, 24)))
                row = {"part": "A_scaling", "N": n, "block": blk, "cfg": cfg, **m}
                log_row(row)
                print(
                    f"  N={n:2d} b{blk} {cfg:9s} | fps={m['total_fps']:7.1f} | "
                    f"rss_sum={m['total_rss_mb']:7.1f} MiB | p50={m['wall_p50_s']:.2f}s p99={m['wall_p99_s']:.2f}s | md5={m['md5']}",
                    flush=True,
                )


def part_b_topology():
    rng = random.Random(SEED + 1)
    pairs = [
        ("N6_phys", 6, [("ccd0_phys", "0,2,4,6,8,10"), ("ccd1_phys", "12,14,16,18,20,22")]),
        ("N12_smt", 12, [("ccd0_smt", "0-11"), ("ccd1_smt", "12-23")]),
    ]
    print("=== PART B: WSL2 CCD Pinning Topology ===", flush=True)
    for label, n, halves in pairs:
        for cfg in ("D_stock", "NOVA5-20"):
            for blk in range(3):
                order = list(halves)
                rng.shuffle(order)
                for h_name, cpuset in order:
                    m = run_parallel_wsl(cfg, n, cpuset=cpuset)
                    row = {"part": "B_topology", "group": label, "N": n, "cfg": cfg, "block": blk, "half": h_name, "cpuset": cpuset, **m}
                    log_row(row)
                    print(f"  {label} {cfg:8s} b{blk} {h_name:10s} | fps={m['total_fps']:6.1f} | rss={m['total_rss_mb']:6.1f} MiB", flush=True)


def run_oracle_bash(cmd_str, timeout=600):
    git_bash = r"C:\Program Files\Git\bin\bash.exe"
    r = subprocess.run([git_bash, "-lc", cmd_str], capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"Oracle cmd failed ({r.returncode}): {r.stderr[-500:]}\n{r.stdout[-300:]}")
    return r.stdout


def part_c_oracle_arm_neon():
    print("=== PART C: Oracle ARM64 Neoverse N1 NEON SLIM5 ===", flush=True)
    # 1. Measure vmstat BEFORE touching anything (hard rule!)
    vm_before = run_oracle_bash("ssh oracle 'vmstat 2 3'").strip()
    print("Oracle vmstat BEFORE:\n" + vm_before, flush=True)
    steals = []
    for ln in vm_before.splitlines()[2:]:
        parts = ln.split()
        if len(parts) >= 17 and parts[15].isdigit():
            steals.append(int(parts[15]))
    max_steal = max(steals) if steals else 0
    if max_steal > 30:
        raise RuntimeError(f"ABORT Part C: Oracle steal={max_steal}% > 30%")

    # 2. Copy nova.h, build_nova.py, and tiny 180-frame y4m (compressed) to Oracle ~/nova-arm-test
    wsl_y4m_gz = "/tmp/s025_irl01_180.y4m.gz"
    subprocess.run(["wsl", "-e", "bash", "-c", f"test -f '{wsl_y4m_gz}' || gzip -c -1 '{Y4M_180}' > '{wsl_y4m_gz}'"], check=True)
    subprocess.run(["wsl", "-e", "bash", "-c", f"cp '{wsl_y4m_gz}' /mnt/d/resource-lab-tmp/s025_irl01_180.y4m.gz"], check=True)

    run_oracle_bash("ssh oracle 'mkdir -p ~/nova-arm-test'")
    run_oracle_bash("scp /d/projects/resource-lab/nova/nova.h /d/projects/resource-lab/nova/build_nova.py /d/resource-lab-tmp/s025_irl01_180.y4m.gz oracle:~/nova-arm-test/")

    # 3. Clone & build vanilla x264 + x264-nova v5.2 under strict CPUQuota=35% Nice=19 (or nice -n 19 -j1)
    build_script = r"""set -euo pipefail
cd ~/nova-arm-test
gzip -dc s025_irl01_180.y4m.gz > clip180.y4m
if [ ! -d x264-src ]; then
  git clone --depth 1 https://code.videolan.org/videolan/x264.git x264-src
fi
if [ ! -x x264-stock/x264 ]; then
  rm -rf x264-stock
  cp -a x264-src x264-stock
  cd x264-stock
  nice -n 19 ./configure --disable-opencl --enable-static --disable-shared --extra-cflags="-O3 -ffp-contract=off"
  nice -n 19 make -j1
  cd ~/nova-arm-test
fi
nice -n 19 python3 build_nova.py ~/nova-arm-test/x264-src ~/nova-arm-test/x264-nova
ls -lh x264-stock/x264 x264-nova/x264
"""
    # Wrap build in systemd-run user scope if available, else nice -n 19 -j1
    run_oracle_bash("ssh oracle 'cat > ~/nova-arm-test/build_arm.sh' << 'EOF'\n" + build_script + "\nEOF\nssh oracle 'chmod +x ~/nova-arm-test/build_arm.sh && (systemd-run --user --scope -p CPUQuota=40% -p Nice=19 ~/nova-arm-test/build_arm.sh || nice -n 19 ~/nova-arm-test/build_arm.sh)'", timeout=900)

    # 4. Run 180-frame bit-exact MD5 + RAM + CPU benchmark across la=20, 40, 60 (2 reps)
    bench_script = r"""import hashlib, json, os, random, re, subprocess, time
rng = random.Random(2026025)
stock = os.path.expanduser("~/nova-arm-test/x264-stock/x264")
nova = os.path.expanduser("~/nova-arm-test/x264-nova/x264")
y4m = os.path.expanduser("~/nova-arm-test/clip180.y4m")
out = os.path.expanduser("~/nova-arm-test/tmp.264")

def run_one(mode, la):
    env = os.environ.copy()
    binary = stock if mode == "stock" else nova
    if mode == "SLIM4_NEON":
        env["X264_NOVA_SLIM"] = "4"
    elif mode == "SLIM5_NEON":
        env["X264_NOVA_SLIM"] = "5"
    cmd = [
        "nice", "-n", "19", "/usr/bin/time", "-v", binary,
        "--preset", "veryfast", "--ref", "3", "--subme", "6",
        "--vbv-maxrate", "6000", "--vbv-bufsize", "12000",
        "--keyint", "120", "--min-keyint", "120", "--no-scenecut",
        "--sar", "1:1", "--colorprim", "bt709", "--transfer", "bt709", "--colormatrix", "bt709",
        "--crf", "17", "--sync-lookahead", "0", "--me", "dia", "--trellis", "1",
        "--rc-lookahead", str(la), "--aq-strength", "0.8", "--threads", "1",
        "--frames", "180", "-o", out, y4m
    ]
    t0 = time.perf_counter()
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
    w = time.perf_counter() - t0
    m_rss = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)", r.stderr)
    m_usr = re.search(r"User time \(seconds\):\s*([0-9.]+)", r.stderr)
    m_sys = re.search(r"System time \(seconds\):\s*([0-9.]+)", r.stderr)
    md5 = hashlib.md5(open(out, "rb").read()).hexdigest()
    os.remove(out)
    return {
        "part": "C_arm_neon", "arch": "aarch64_neoverse_n1", "la": la, "mode": mode,
        "rss_mb": round(int(m_rss.group(1)) / 1024.0, 2),
        "cpu_s": round(float(m_usr.group(1)) + float(m_sys.group(1)), 3),
        "wall_s": round(w, 3), "md5": md5,
    }

rows = []
for la in (20, 40, 60):
    for rep in range(2):
        modes = ["stock", "SLIM4_NEON", "SLIM5_NEON"]
        rng.shuffle(modes)
        for m in modes:
            row = run_one(m, la)
            row["rep"] = rep
            print("ARM_ROW:" + json.dumps(row), flush=True)
"""
    out = run_oracle_bash("ssh oracle 'cat > ~/nova-arm-test/bench_arm.py' << 'EOF'\n" + bench_script + "\nEOF\nssh oracle '(systemd-run --user --scope -p CPUQuota=35% -p Nice=19 python3 ~/nova-arm-test/bench_arm.py || nice -n 19 python3 ~/nova-arm-test/bench_arm.py)'", timeout=900)
    for ln in out.splitlines():
        if ln.startswith("ARM_ROW:"):
            row = json.loads(ln[len("ARM_ROW:"):])
            log_row(row)
            print(f"  ARM la={row['la']:2d} r{row['rep']} {row['mode']:10s} | rss={row['rss_mb']:6.2f} MiB | cpu={row['cpu_s']:5.2f}s | md5={row['md5']}", flush=True)

    vm_after = run_oracle_bash("ssh oracle 'vmstat 2 3'").strip()
    print("Oracle vmstat AFTER:\n" + vm_after, flush=True)
    log_row({"part": "C_vmstat", "before": vm_before, "after": vm_after})
    # Cleanup large uncompressed y4m on Oracle
    run_oracle_bash("ssh oracle 'rm -f ~/nova-arm-test/clip180.y4m ~/nova-arm-test/s025_irl01_180.y4m.gz'")


def main():
    ensure_y4m()
    only = sys.argv[1] if len(sys.argv) > 1 else "all"
    if only in ("all", "A"):
        part_a_scaling()
    if only in ("all", "B"):
        part_b_topology()
    if only in ("all", "C"):
        part_c_oracle_arm_neon()
    print("STUDY 025 COMPLETE.", flush=True)


if __name__ == "__main__":
    main()

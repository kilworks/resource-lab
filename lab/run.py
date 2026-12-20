"""Run a study: python lab/run.py studies/<id> [--seed N]. Every block holds each condition once, in random order.

A study's experiment.py gives REPS, BLOCKS (clip, workload...), CONDITIONS {name: params} and measure(block, params) -> dict.
One JSON line per measurement is appended to raw.jsonl, failures included: nothing is dropped by hand."""
import importlib.util, json, pathlib, platform, random, subprocess, sys, time

import psutil


def env(root):
    git = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    dirty = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--", "*.py", "*.md"], capture_output=True, text=True).stdout
    return {"commit": git.stdout.strip() + ("+dirty" if dirty.strip() else ""), "os": platform.platform(), "cpu": psutil.cpu_count()}


def schedule(blocks, conditions, reps, seed):
    rng, plan = random.Random(seed), []
    for rep in range(reps):
        for block in blocks:
            names = list(conditions)
            rng.shuffle(names)
            plan += [(rep, block, name) for name in names]
    return plan


def main():
    study = pathlib.Path(sys.argv[1]).resolve()
    seed = int(sys.argv[sys.argv.index("--seed") + 1]) if "--seed" in sys.argv else int(time.time())
    spec = importlib.util.spec_from_file_location("experiment", study / "experiment.py")
    exp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exp)
    plan, meta = schedule(exp.BLOCKS, exp.CONDITIONS, exp.REPS, seed), {**env(study), **getattr(exp, "META", {})}
    with open(study / "raw.jsonl", "a", encoding="utf-8", newline="\n") as out:
        for n, (rep, block, name) in enumerate(plan, 1):
            row = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "seed": seed, "rep": rep, "block": block, "condition": name,
                   "ram_free_mb": psutil.virtual_memory().available >> 20, "cpu_before": psutil.cpu_percent(0.5)}
            try:
                row.update(exp.measure(block, exp.CONDITIONS[name]))
            except Exception as e:  # a failed run is a result: it is written, and analyse.py reports it
                row["error"] = repr(e)[:300]
            out.write(json.dumps({**row, "env": meta}) + "\n")
            out.flush()
            print(f"{n}/{len(plan)}", block, name, {k: row[k] for k in row if k in ("private_mb", "seconds", "error")}, flush=True)


if __name__ == "__main__":
    a = schedule(["x", "y"], {"p": 1, "q": 2}, 3, 7)
    assert a == schedule(["x", "y"], {"p": 1, "q": 2}, 3, 7) and len(a) == 12 and len(set(a)) == 12
    main()

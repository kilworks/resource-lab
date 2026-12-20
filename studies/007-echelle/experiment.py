"""Scale: N whole encodes at once on the 12 logical CPUs production gives them. Which setting does the most video per second, per GB?"""
import importlib.util, pathlib

import psutil

spec = importlib.util.spec_from_file_location("confirm", pathlib.Path(__file__).parents[1] / "006-confirmation" / "experiment.py")
e = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e)
REPS, META = 3, e.META
BLOCKS = ["1", "2", "4", "8", "12"]
CONDITIONS = {k: e.CONDITIONS[k] for k in ("deploye", "D_t1_la20_aq08", "B_t2_la20_aq08")}
CPUS = list(range(12, 24))


def measure(block, p):
    n = int(block)
    if psutil.virtual_memory().available < (n * 0.25 + 1.5) * 2**30:
        raise RuntimeError("pas assez de memoire libre")
    names = [e.BLOCKS[i % len(e.BLOCKS)] for i in range(n)]
    r = e.run([e.command(b, p, e.WORK / f"n{i}.mkv") for i, b in enumerate(names)], CPUS)
    return {**r, "video_s_per_s": n * e.SECONDS / r["seconds"], "mb_per_x": r["private_mb"] / (n * e.SECONDS / r["seconds"])}

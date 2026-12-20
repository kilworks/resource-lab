"""Exploratory: one change at a time around the winner of study 005, on the exploratory clips only (never those of 006)."""
import importlib.util, json, pathlib

here = pathlib.Path(__file__).parent
spec = importlib.util.spec_from_file_location("bench", here.parent / "004-criblage" / "experiment.py")
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)
bench.SOURCES = {k: v for s in ("004-criblage", "005-combinaisons") for k, v in json.loads((here.parent / s / "sources.json").read_text(encoding="utf-8")).items()}
REPS, BLOCKS, META, measure = 1, list(bench.SOURCES), bench.META, bench.measure


def d(extra="", la=20, aq="0.8", **kw):
    return bench.x(f"me=dia:trellis=1:rc-lookahead={la}:aq-strength={aq}" + (":" + extra if extra else ""), threads=1, **kw)


CONDITIONS = {
    "prod": bench.x(threads=4, sync=4), "D": d(),
    "aq05": d(aq="0.5"), "aq06": d(aq="0.6"), "aq07": d(aq="0.7"), "aq2_08": d("aq-mode=2"), "aq3_08": d("aq-mode=3"),
    "psy07": d("psy-rd=0.7,0"), "psy04": d("psy-rd=0.4,0"), "ip12": d("ipratio=1.2"), "pb12": d("pbratio=1.2"), "qc65": d("qcomp=0.65"),
    "la15": d(la=15), "la25": d(la=25), "ba2": d("b-adapt=2"), "subme7": d(subme=7),
    "no_chroma_me": d("chroma-me=0"), "part_p8i8": d("partitions=p8x8,i8x8"), "part_none": d("partitions=none"), "no_decimate": d("dct-decimate=0"),
    "nopyr": d("b-pyramid=none"), "bf2": d("bframes=2"),
}

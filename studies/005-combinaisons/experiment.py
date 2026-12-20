"""Second round: the winners of study 004 combined, on videos that study never saw. Same bench, imported."""
import importlib.util, json, pathlib

here = pathlib.Path(__file__).parent
spec = importlib.util.spec_from_file_location("bench", here.parent / "004-criblage" / "experiment.py")
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)
bench.SOURCES = json.loads((here / "sources.json").read_text(encoding="utf-8"))
REPS, BLOCKS, META, measure, x = 1, list(bench.SOURCES), bench.META, bench.measure, bench.x


def prod_crf(v):
    """Production at another CRF: its rate/quality curve (the headers change, so it is a yardstick, not a candidate)."""
    a = x(threads=4, sync=4)
    a[a.index("-crf") + 1] = str(v)
    return a


C = "me=dia:trellis=1:rc-lookahead="
CONDITIONS = {"prod": x(threads=4, sync=4), "prod_crf16": prod_crf(16), "prod_crf15": prod_crf(15), "prod_crf14": prod_crf(14),
              "tr_dia_t1": x("me=dia:trellis=1", threads=1), "A_t2_la20": x(C + "20"), "B_t2_la20_aq08": x(C + "20:aq-strength=0.8"),
              "C_t2_la20_qc70": x(C + "20:qcomp=0.7"), "E_t1_la20": x(C + "20", threads=1), "D_t1_la20_aq08": x(C + "20:aq-strength=0.8", threads=1),
              "F_t1_la30": x(C + "30", threads=1), "G_t1_la40": x(C + "40", threads=1), "H_t1_la20_ba2": x(C + "20:b-adapt=2", threads=1)}

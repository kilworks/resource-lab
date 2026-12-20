"""python show.py [data folder]: the three hypotheses, the colour check and the raw shares."""
import json, pathlib, sys

data = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).with_name("data")
for f in sorted(data.rglob("*.jsonl")):
    rows = [json.loads(l) for l in open(f, encoding="utf-8")]
    print(f"\n## {rows[0]['env']['game']}, {rows[0]['env']['cpu']}\n")
    for r in (r for r in rows if r["kind"] == "profil"):
        late = sum(v for n, v in r["top_c"] if n.endswith("_asm"))  # remote.py counted CABAC's *_asm functions as C
        r["asm"], r["c"], r["top_c"] = r["asm"] + late, r["c"] - late, [x for x in r["top_c"] if not x[0].endswith("_asm")]
        print(f"- {r['condition']} : assembleur {r['asm']:.1f} %, C {r['c']:.1f} %, hors x264 {r['other']:.1f} % ; C le plus lourd : " + ", ".join(f"`{n}` {v:.1f}" for n, v in r["top_c"][:6]))
    l = {(r["condition"], r["rep"]): r for r in rows if r["kind"] == "langage"}
    a, n = l["asm", 0], l["no_asm", 0]
    print(f"- sans assembleur : CPU x{n['cpu_s'] / a['cpu_s']:.2f}, mémoire {100 * (n['rss_mb'] / a['rss_mb'] - 1):+.1f} %, flux {'identique' if len({r['md5'] for r in l.values()}) == 1 else 'DIFFÉRENT'}")
    c = {r["condition"]: r for r in rows if r["kind"] == "couleur"}
    for k in ("D", "no_chroma_me"):
        b = c["prod" if k == "D" else "D"]
        print(f"- {k} contre {'prod' if k == 'D' else 'D'} : Cb {c[k]['psnr_cb'] - b['psnr_cb']:+.2f} dB, Cr {c[k]['psnr_cr'] - b['psnr_cr']:+.2f} dB, Y {c[k]['psnr_y'] - b['psnr_y']:+.2f} dB, NEG {c[k]['neg'] - b['neg']:+.2f}, CPU {100 * (c[k]['cpu_s'] / b['cpu_s'] - 1):+.1f} %")

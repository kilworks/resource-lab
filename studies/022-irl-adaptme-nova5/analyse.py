#!/usr/bin/env python3
"""Analyse Study 022 (x264-nova v5 on 6 real IRL clips). Evaluates H1..H4."""
import json, pathlib, random, statistics as st, sys

RAW = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).with_name("raw.jsonl")
rows = [json.loads(l) for l in RAW.read_text(encoding="utf-8").splitlines() if l.strip()]


def pct(a, b):
    return 100.0 * (a - b) / b


def boot_ci(vals, n=2000, seed=22):
    if len(vals) < 2:
        return vals[0], vals[0]
    rng = random.Random(seed)
    meds = sorted(st.median(rng.choices(vals, k=len(vals))) for _ in range(n))
    return meds[int(0.025 * n)], meds[int(0.975 * n)]


pf = [r for r in rows if r.get("part") == "irl"]
prd = [r for r in rows if r.get("part") == "rd"]
clips = sorted({r["clip"] for r in pf})
cfgs = ["prod_old", "D_stock", "NOVA5-20", "NOVA5-40", "NOVA5-60"]

by = {}
for c in clips:
    for cfg in cfgs:
        sub = [r for r in pf if r["clip"] == c and r["cfg"] == cfg]
        by[(c, cfg)] = {
            "cpu": st.median(r["cpu_s"] for r in sub),
            "rss": st.median(r["rss_mb"] for r in sub),
            "kbps": sub[0]["kbps"], "hdr": sub[0]["hdr"],
            "neg": sub[0]["neg"], "neg_p5": sub[0]["neg_p5"], "sig": sub[0]["sigma_t"],
            "s2": sub[0]["s2"], "s2_p5": sub[0]["s2_p5"], "xp": sub[0]["xpsnr_y"],
            "ah": sub[0]["adaptme_hits"], "vh": sub[0]["vbvguard_hits"],
        }

print("## Médianes sur 6 extraits IRL contre D_stock [IC 95 %]\n")
print("| config | dNEG | dNEG p5 | dsigma_t | dS2 | dS2 p5 | dXPSNR | CPU % | MaxRSS % | débit % | SPS/PPS |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
agg = {}
for cfg in cfgs:
    dn, dnp5, dsig, ds2, ds2p5, dxp, dcpu, drss, dkb, hok = [], [], [], [], [], [], [], [], [], []
    for c in clips:
        a, b = by[(c, cfg)], by[(c, "D_stock")]
        dn.append(a["neg"] - b["neg"]); dnp5.append(a["neg_p5"] - b["neg_p5"])
        dsig.append(a["sig"] - b["sig"]); ds2.append(a["s2"] - b["s2"])
        ds2p5.append(a["s2_p5"] - b["s2_p5"]); dxp.append(a["xp"] - b["xp"])
        dcpu.append(pct(a["cpu"], b["cpu"])); drss.append(pct(a["rss"], b["rss"]))
        dkb.append(pct(a["kbps"], b["kbps"])); hok.append(a["hdr"] == by[(c, "prod_old")]["hdr"])
    agg[cfg] = {"dn": dn, "dnp5": dnp5, "dsig": dsig, "ds2": ds2, "ds2p5": ds2p5, "dxp": dxp, "dcpu": dcpu, "drss": drss, "hok": hok}
    cic, cir = boot_ci(dcpu), boot_ci(drss)
    print(f"| {cfg:8s} | {st.median(dn):+.2f} | {st.median(dnp5):+.2f} | {st.median(dsig):+.3f} | {st.median(ds2):+.2f} | {st.median(ds2p5):+.2f} | {st.median(dxp):+.2f} | {st.median(dcpu):+.1f}% [{cic[0]:+.1f};{cic[1]:+.1f}] | {st.median(drss):+.1f}% [{cir[0]:+.1f};{cir[1]:+.1f}] | {st.median(dkb):+.1f}% | {sum(hok)}/{len(hok)} |")

print("\n## Détail par extrait IRL (NOVA5-40 et NOVA5-60 vs D_stock)\n")
print("| extrait | cfg | dNEG | dp5 | dS2 | dS2p5 | dXP | CPU % | RSS (Mio/%) | ah/vh |")
print("|---|---|---|---|---|---|---|---|---|---|")
for c in clips:
    b = by[(c, "D_stock")]
    for cfg in ("NOVA5-20", "NOVA5-40", "NOVA5-60"):
        a = by[(c, cfg)]
        print(f"| {c:16s} | {cfg:8s} | {a['neg']-b['neg']:+.2f} | {a['neg_p5']-b['neg_p5']:+.2f} | {a['s2']-b['s2']:+.2f} | {a['s2_p5']-b['s2_p5']:+.2f} | {a['xp']-b['xp']:+.2f} | {pct(a['cpu'],b['cpu']):+.1f}% | {a['rss']:.1f} ({pct(a['rss'],b['rss']):+.1f}%) | {a['ah']}/{a['vh']} |")

rd_gains = []
print("\n## Qualité à débit égal (NOVA5-40 sur courbe RD de D_stock CRF 17/16/15)\n")
for c in clips:
    pts = [(by[(c, "D_stock")]["kbps"], by[(c, "D_stock")]["neg"])] + [(r["kbps"], r["neg"]) for r in prd if r["clip"] == c]
    pts.sort()
    xk, yn = by[(c, "NOVA5-40")]["kbps"], by[(c, "NOVA5-40")]["neg"]
    if xk <= pts[0][0]:
        dg = yn - pts[0][1]; rd_gains.append(dg)
        print(f"- {c}: débit <= D CRF17 ({xk:.0f}k <= {pts[0][0]:.0f}k) -> RD >= {dg:+.3f} NEG")
    else:
        interp = None
        for (k1, n1), (k2, n2) in zip(pts, pts[1:]):
            if k1 <= xk <= k2 and k2 > k1:
                interp = n1 + (n2 - n1) * (xk - k1) / (k2 - k1); break
        if interp is not None:
            dg = yn - interp; rd_gains.append(dg)
            print(f"- {c}: {xk:.0f}k vs D interpolé -> {dg:+.3f} NEG")

# Verdicts
h1 = all(all(agg[k]["hok"]) for k in ("NOVA5-20", "NOVA5-40", "NOVA5-60"))
c30 = [pct(by[(c, "NOVA5-20")]["cpu"], by[(c, "D_stock")]["cpu"]) for c in ("irl_05_walk30", "irl_06_street30")]
h2 = (st.median(agg["NOVA5-20"]["drss"]) <= -32.0 and all(x < 0 for x in agg["NOVA5-20"]["drss"])
      and max(c30) <= -12.0 and st.median(agg["NOVA5-20"]["dn"]) >= -0.02
      and st.median(agg["NOVA5-20"]["ds2"]) >= -0.02 and st.median(agg["NOVA5-20"]["dxp"]) >= -0.02)
h3 = (st.median(agg["NOVA5-40"]["dn"]) >= 0.10 and st.median(agg["NOVA5-40"]["ds2"]) >= 0.10
      and st.median(agg["NOVA5-40"]["drss"]) <= -10.0 and len(rd_gains) > 0 and st.median(rd_gains) > 0
      and st.median(agg["NOVA5-40"]["dsig"]) <= 0.05)
vs_p_neg = [by[(c, "NOVA5-60")]["neg"] - by[(c, "prod_old")]["neg"] for c in clips]
vs_p_s2p5 = [by[(c, "NOVA5-60")]["s2_p5"] - by[(c, "prod_old")]["s2_p5"] for c in clips]
max_r60 = max(by[(c, "NOVA5-60")]["rss"] for c in clips)
h4 = (st.median(vs_p_neg) >= 1.50 and st.median(vs_p_s2p5) >= 2.50 and max_r60 <= 125.0)
print("\n## Verdicts (préenregistrés)\n")
print(f"- H1 (SPS/PPS 6/6) : -> {'CONFIRMEE' if h1 else 'REJETEE'}")
print(f"- H2 (NOVA5-20 RAM<=-32%, 30fps CPU<=-12%, qualité) : RAM={st.median(agg['NOVA5-20']['drss']):+.1f}%, 30fps={c30} -> {'CONFIRMEE' if h2 else 'REJETEE'}")
print(f"- H3 (NOVA5-40 frontière IRL) : dNEG={st.median(agg['NOVA5-40']['dn']):+.2f}, dS2={st.median(agg['NOVA5-40']['ds2']):+.2f}, RAM={st.median(agg['NOVA5-40']['drss']):+.1f}%, RD={st.median(rd_gains) if rd_gains else 0:+.3f}, dsig={st.median(agg['NOVA5-40']['dsig']):+.3f} -> {'CONFIRMEE' if h3 else 'REJETEE'}")
print(f"- H4 (NOVA5-60 vs prod_old : NEG>=+1.5, S2p5>=+2.5, RSS<=125M) : NEG={st.median(vs_p_neg):+.2f}, S2p5={st.median(vs_p_s2p5):+.2f}, maxRSS={max_r60:.1f}M -> {'CONFIRMEE' if h4 else 'REJETEE'}")

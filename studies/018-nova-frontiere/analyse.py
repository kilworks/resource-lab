#!/usr/bin/env python3
"""Analyse Study 018 (x264-nova Pareto frontier vs D_stock and prod_old). Evaluates H1..H5."""
import json, pathlib, random, statistics as st, sys

RAW = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).with_name("raw.jsonl")
rows = [json.loads(l) for l in RAW.read_text(encoding="utf-8").splitlines() if l.strip()]


def pct(a, b):
    return 100.0 * (a - b) / b


def boot_ci(vals, n=2000, seed=18):
    if len(vals) < 2:
        return vals[0], vals[0]
    rng = random.Random(seed)
    meds = sorted(st.median(rng.choices(vals, k=len(vals))) for _ in range(n))
    return meds[int(0.025 * n)], meds[int(0.975 * n)]


print("## Témoins\n")
for r in rows:
    if r.get("part") == "witness":
        print(f"- {r['kind']}: NEG={r['neg']:.2f}, S2={r['s2']:.2f}, XPSNR_Y={r['xpsnr_y']:.2f}")

pf = [r for r in rows if r.get("part") == "frontier"]
prd = [r for r in rows if r.get("part") == "rd"]
psc = [r for r in rows if r.get("part") == "scale"]
clips = sorted({r["clip"] for r in pf})
cfgs = ["prod_old", "D_stock", "NOVA-20", "NOVA-40", "NOVA-60"]

by = {}
for c in clips:
    for cfg in cfgs:
        sub = [r for r in pf if r["clip"] == c and r["cfg"] == cfg]
        if sub:
            by[(c, cfg)] = {
                "cpu": st.median(r["cpu_s"] for r in sub),
                "rss": st.median(r["rss_mb"] for r in sub),
                "kbps": sub[0]["kbps"],
                "pk2": sub[0]["peak2s_kbps"],
                "hdr": sub[0]["hdr"],
                "neg": sub[0]["neg"], "neg_p5": sub[0]["neg_p5"],
                "s2": sub[0]["s2"], "s2_p5": sub[0]["s2_p5"],
                "xp": sub[0]["xpsnr_y"], "cambi": sub[0]["cambi"],
            }

print("\n## Partie 1 : médianes sur 8 extraits contre D_stock [IC 95 %]\n")
print("| config | dNEG | dNEG p5 | dS2 | dS2 p5 | dXPSNR | CPU % | MaxRSS % | débit % | max pk2s | SPS/PPS |")
print("|---|---|---|---|---|---|---|---|---|---|---|")

agg = {}
for cfg in cfgs:
    dn, dnp5, ds2, ds2p5, dxp, dcpu, drss, dkb, pks, hok = [], [], [], [], [], [], [], [], [], []
    for c in clips:
        a, b = by[(c, cfg)], by[(c, "D_stock")]
        dn.append(a["neg"] - b["neg"])
        dnp5.append(a["neg_p5"] - b["neg_p5"])
        ds2.append(a["s2"] - b["s2"])
        ds2p5.append(a["s2_p5"] - b["s2_p5"])
        dxp.append(a["xp"] - b["xp"])
        dcpu.append(pct(a["cpu"], b["cpu"]))
        drss.append(pct(a["rss"], b["rss"]))
        dkb.append(pct(a["kbps"], b["kbps"]))
        pks.append(a["pk2"])
        hok.append(a["hdr"] == by[(c, "prod_old")]["hdr"])
    agg[cfg] = {"dn": dn, "dnp5": dnp5, "ds2": ds2, "ds2p5": ds2p5, "dxp": dxp, "dcpu": dcpu, "drss": drss, "pks": pks, "hok": hok}
    ci_r = boot_ci(drss)
    ci_c = boot_ci(dcpu)
    print(f"| {cfg:8s} | {st.median(dn):+.2f} | {st.median(dnp5):+.2f} | {st.median(ds2):+.2f} | {st.median(ds2p5):+.2f} | {st.median(dxp):+.2f} | {st.median(dcpu):+.1f}% [{ci_c[0]:+.1f};{ci_c[1]:+.1f}] | {st.median(drss):+.1f}% [{ci_r[0]:+.1f};{ci_r[1]:+.1f}] | {st.median(dkb):+.1f}% | {max(pks):.0f}k | {sum(hok)}/{len(hok)} |")

print("\n## Détail par extrait : NOVA-40 et NOVA-60 contre D_stock (et contre prod_old)\n")
print("| extrait | cfg | dNEG vs D | dp5 vs D | dS2 vs D | dS2p5 vs D | dS2p5 vs prod | dXP vs D | CPU % | RSS (Mio / %) | kbps % |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for c in clips:
    b = by[(c, "D_stock")]
    p0 = by[(c, "prod_old")]
    for cfg in ("NOVA-20", "NOVA-40", "NOVA-60"):
        a = by[(c, cfg)]
        print(f"| {c:8s} | {cfg:7s} | {a['neg']-b['neg']:+.2f} | {a['neg_p5']-b['neg_p5']:+.2f} | {a['s2']-b['s2']:+.2f} | {a['s2_p5']-b['s2_p5']:+.2f} | {a['s2_p5']-p0['s2_p5']:+.2f} | {a['xp']-b['xp']:+.2f} | {pct(a['cpu'],b['cpu']):+.1f}% | {a['rss']:.1f} ({pct(a['rss'],b['rss']):+.1f}%) | {pct(a['kbps'],b['kbps']):+.1f}% |")

# Equal-bitrate RD interpolation for NOVA-40 vs D_stock curve (CRF 17, 16, 15)
rd_gains = []
print("\n## Qualité à débit égal (NOVA-40 sur la courbe RD de D_stock CRF 17/16/15)\n")
for c in clips:
    pts = [(by[(c, "D_stock")]["kbps"], by[(c, "D_stock")]["neg"])]
    for r in prd:
        if r["clip"] == c:
            pts.append((r["kbps"], r["neg"]))
    pts.sort()
    xk, yn = by[(c, "NOVA-40")]["kbps"], by[(c, "NOVA-40")]["neg"]
    # If NOVA-40 has <= D_stock CRF17 bitrate and higher NEG, it strictly dominates RD even below curve!
    if xk <= pts[0][0]:
        dg = yn - pts[0][1]
        rd_gains.append(dg)
        print(f"- {c}: NOVA-40 à débit <= D CRF17 ({xk:.0f}k <= {pts[0][0]:.0f}k) -> gain RD >= {dg:+.3f} NEG")
    else:
        interp = None
        for (k1, n1), (k2, n2) in zip(pts, pts[1:]):
            if k1 <= xk <= k2 and k2 > k1:
                interp = n1 + (n2 - n1) * (xk - k1) / (k2 - k1)
                break
        if interp is not None:
            dg = yn - interp
            rd_gains.append(dg)
            print(f"- {c}: NOVA-40 ({xk:.0f}k) vs D interpolé -> {dg:+.3f} NEG")
        else:
            print(f"- {c}: hors courbe RD ({xk:.0f}k vs {pts[0][0]:.0f}..{pts[-1][0]:.0f}k)")

if psc:
    print("\n## Partie 2 : passage à l'échelle parallèle (N = 1, 2, 4)\n")
    print("| extrait | N | cfg | vid_s/s | vs D débit % | tot RSS (Mio) | vs D RSS % |")
    print("|---|---|---|---|---|---|---|")
    for c in sorted({r["clip"] for r in psc}):
        for n in (1, 2, 4):
            d_sub = [r for r in psc if r["clip"] == c and r["n"] == n and r["cfg"] == "D_stock"]
            d_v = st.median(r["video_s_per_s"] for r in d_sub)
            d_r = st.median(r["tot_rss_mb"] for r in d_sub)
            for cfg in ("D_stock", "NOVA-20", "NOVA-40"):
                sub = [r for r in psc if r["clip"] == c and r["n"] == n and r["cfg"] == cfg]
                v = st.median(r["video_s_per_s"] for r in sub)
                rm = st.median(r["tot_rss_mb"] for r in sub)
                print(f"| {c:8s} | {n} | {cfg:7s} | {v:.3f} | {pct(v,d_v):+.1f}% | {rm:.1f} | {pct(rm,d_r):+.1f}% |")

# Verdicts
h1 = all(all(agg[k]["hok"]) and max(agg[k]["pks"]) < 8000.0 for k in ("NOVA-20", "NOVA-40", "NOVA-60"))
ns5_cpu = pct(by[("na_Ns5v", "NOVA-20")]["cpu"], by[("na_Ns5v", "D_stock")]["cpu"])
h2 = (st.median(agg["NOVA-20"]["drss"]) <= -30.0 and all(x < 0 for x in agg["NOVA-20"]["drss"])
      and st.median(agg["NOVA-20"]["dn"]) >= -0.02 and st.median(agg["NOVA-20"]["ds2"]) >= -0.02
      and st.median(agg["NOVA-20"]["dxp"]) >= -0.02 and ns5_cpu <= -15.0)
w_np5 = by[("WITCHER3", "NOVA-40")]["neg_p5"] - by[("WITCHER3", "D_stock")]["neg_p5"]
c_np5 = by[("CSGO", "NOVA-40")]["neg_p5"] - by[("CSGO", "D_stock")]["neg_p5"]
w_s2p5 = by[("WITCHER3", "NOVA-40")]["s2_p5"] - by[("WITCHER3", "D_stock")]["s2_p5"]
c_s2p5 = by[("CSGO", "NOVA-40")]["s2_p5"] - by[("CSGO", "D_stock")]["s2_p5"]
h3 = (st.median(agg["NOVA-40"]["dn"]) >= 0.10 and w_np5 >= 0.50 and c_np5 >= 0.50
      and w_s2p5 >= 2.0 and c_s2p5 >= 2.0 and st.median(agg["NOVA-40"]["drss"]) <= -4.0
      and len(rd_gains) > 0 and st.median(rd_gains) > 0)
w6_d = by[("WITCHER3", "NOVA-60")]["s2_p5"] - by[("WITCHER3", "D_stock")]["s2_p5"]
c6_d = by[("CSGO", "NOVA-60")]["s2_p5"] - by[("CSGO", "D_stock")]["s2_p5"]
w6_p = by[("WITCHER3", "NOVA-60")]["s2_p5"] - by[("WITCHER3", "prod_old")]["s2_p5"]
max_r60 = max(by[(c, "NOVA-60")]["rss"] for c in clips)
h4 = (w6_d >= 3.5 and c6_d >= 3.5 and w6_p >= 8.0 and max_r60 <= 135.0)

h5 = False
if psc:
    p4_ok = True
    for c in ("WITCHER3", "na_Ns5v"):
        d_sub = [r for r in psc if r["clip"] == c and r["n"] == 4 and r["cfg"] == "D_stock"]
        n20 = [r for r in psc if r["clip"] == c and r["n"] == 4 and r["cfg"] == "NOVA-20"]
        n40 = [r for r in psc if r["clip"] == c and r["n"] == 4 and r["cfg"] == "NOVA-40"]
        dv, dr = st.median(r["video_s_per_s"] for r in d_sub), st.median(r["tot_rss_mb"] for r in d_sub)
        v20, r20 = st.median(r["video_s_per_s"] for r in n20), st.median(r["tot_rss_mb"] for r in n20)
        r40 = st.median(r["tot_rss_mb"] for r in n40)
        if pct(r20, dr) > -30.0 or pct(v20, dv) < -5.0 or r40 >= dr:
            p4_ok = False
    h5 = p4_ok

print("\n## Verdicts (préenregistrés)\n")
print(f"- H1 (SPS/PPS 8/8 et pk2s < 8000k) : -> {'CONFIRMEE' if h1 else 'REJETEE'}")
print(f"- H2 (NOVA-20 RAM <= -30%, qualite non inferieure, na_Ns5v CPU <= -15%) : RAM={st.median(agg['NOVA-20']['drss']):+.1f}%, na_Ns5v CPU={ns5_cpu:+.1f}% -> {'CONFIRMEE' if h2 else 'REJETEE'}")
print(f"- H3 (NOVA-40 frontiere : dNEG>={0.10}, p5, S2p5, RAM<=-4%, RD>0) : dNEG={st.median(agg['NOVA-40']['dn']):+.2f}, W/C S2p5={w_s2p5:+.2f}/{c_s2p5:+.2f}, RAM={st.median(agg['NOVA-40']['drss']):+.1f}%, RD med={st.median(rd_gains) if rd_gains else 0:+.3f} -> {'CONFIRMEE' if h3 else 'REJETEE'}")
print(f"- H4 (NOVA-60 S2p5 >= +3.5 vs D, >= +8 vs prod, RSS <= 135M) : W/C vs D={w6_d:+.2f}/{c6_d:+.2f}, W vs prod={w6_p:+.2f}, maxRSS={max_r60:.1f}M -> {'CONFIRMEE' if h4 else 'REJETEE'}")
print(f"- H5 (Echelle N=4) : -> {'CONFIRMEE' if h5 else 'REJETEE'}")

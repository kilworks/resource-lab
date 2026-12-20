#!/usr/bin/env python3
"""Analyse Study 017 (zscale + X264_NOVA_DUP=1). Reads raw.jsonl and evaluates H1..H4."""
import json, pathlib, random, statistics as st, sys

RAW = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).with_name("raw.jsonl")
rows = [json.loads(l) for l in RAW.read_text(encoding="utf-8").splitlines() if l.strip()]


def pct(a, b):
    return 100.0 * (a - b) / b


def boot_ci(vals, n=2000, seed=17):
    if len(vals) < 2:
        return vals[0], vals[0]
    rng = random.Random(seed)
    meds = sorted(st.median(rng.choices(vals, k=len(vals))) for _ in range(n))
    return meds[int(0.025 * n)], meds[int(0.975 * n)]


print("## Témoins\n")
for r in rows:
    if r.get("part") == "witness":
        print(f"- {r['kind']}: NEG={r['neg']:.2f}, S2={r['s2']:.2f}, XPSNR_Y={r['xpsnr_y']:.2f}")

# Part A
ra = [r for r in rows if r.get("part") == "A"]
clips_a = sorted({r["clip"] for r in ra})
print("\n## Partie A : zscale=filter=lanczos contre scale=flags=lanczos (5 extraits 1080p)\n")
print("| extrait | CPU % | RAM % | débit % | dNEG | dS2 | dXPSNR | SPS/PPS |")
print("|---|---|---|---|---|---|---|---|")
dcpu_a, drss_a, dneg_a, ds2_a, dxp_a, hdr_a = [], [], [], [], [], []
for c in clips_a:
    s0 = [r for r in ra if r["clip"] == c and r["cond"] == "scale"]
    s1 = [r for r in ra if r["clip"] == c and r["cond"] == "zscale"]
    dc = pct(st.median(r["cpu_s"] for r in s1), st.median(r["cpu_s"] for r in s0))
    dr = pct(st.median(r["rss_mb"] for r in s1), st.median(r["rss_mb"] for r in s0))
    dk = pct(s1[0]["kbps"], s0[0]["kbps"])
    dn = s1[0]["neg"] - s0[0]["neg"]
    ds = s1[0]["s2"] - s0[0]["s2"]
    dx = s1[0]["xpsnr_y"] - s0[0]["xpsnr_y"]
    ho = (s1[0]["hdr"] == s0[0]["hdr"])
    dcpu_a.append(dc); drss_a.append(dr); dneg_a.append(dn); ds2_a.append(ds); dxp_a.append(dx); hdr_a.append(ho)
    print(f"| {c} | {dc:+.1f} % | {dr:+.1f} % | {dk:+.1f} % | {dn:+.3f} | {ds:+.3f} | {dx:+.3f} | {'OK' if ho else 'DIFF'} |")

ci_ca = boot_ci(dcpu_a)
print(f"\nMédiane Partie A : CPU {st.median(dcpu_a):+.1f} % [{ci_ca[0]:+.1f} ; {ci_ca[1]:+.1f}], RAM {st.median(drss_a):+.1f} %, dNEG {st.median(dneg_a):+.3f}, dS2 {st.median(ds2_a):+.3f}, dXPSNR {st.median(dxp_a):+.3f}, SPS/PPS {sum(hdr_a)}/{len(hdr_a)}")

# Part B
rb = [r for r in rows if r.get("part") == "B"]
for grp, title in [("30to60", "Partie B1 : X264_NOVA_DUP=1 sur 30 -> 60 i/s (4 extraits)"),
                   ("native60", "Partie B2 : X264_NOVA_DUP=1 sur 60 i/s natifs (4 témoins)")]:
    sub = [r for r in rb if r.get("group") == grp]
    clips_b = sorted({r["clip"] for r in sub})
    print(f"\n## {title}\n")
    print("| extrait | CPU % | RAM % | débit % | dNEG | dNEG p5 | dS2 | dS2 p5 | dXPSNR | dCAMBI | SPS/PPS |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    dc_l, dn_l, ds_l, dx_l, ho_l = [], [], [], [], []
    for c in clips_b:
        s0 = [r for r in sub if r["clip"] == c and r["cond"] == "stock"]
        s1 = [r for r in sub if r["clip"] == c and r["cond"] == "nova_dup"]
        dc = pct(st.median(r["cpu_s"] for r in s1), st.median(r["cpu_s"] for r in s0))
        dr = pct(st.median(r["rss_mb"] for r in s1), st.median(r["rss_mb"] for r in s0))
        dk = pct(s1[0]["kbps"], s0[0]["kbps"])
        dn = s1[0]["neg"] - s0[0]["neg"]
        dnp5 = s1[0]["neg_p5"] - s0[0]["neg_p5"]
        ds = s1[0]["s2"] - s0[0]["s2"]
        dsp5 = s1[0]["s2_p5"] - s0[0]["s2_p5"]
        dx = s1[0]["xpsnr_y"] - s0[0]["xpsnr_y"]
        dca = (s1[0]["cambi"] - s0[0]["cambi"]) if (s1[0]["cambi"] is not None and s0[0]["cambi"] is not None) else 0.0
        ho = (s1[0]["hdr"] == s0[0]["hdr"])
        dc_l.append(dc); dn_l.append(dn); ds_l.append(ds); dx_l.append(dx); ho_l.append(ho)
        print(f"| {c} | {dc:+.1f} % | {dr:+.1f} % | {dk:+.1f} % | {dn:+.3f} | {dnp5:+.3f} | {ds:+.3f} | {dsp5:+.3f} | {dx:+.3f} | {dca:+.3f} | {'OK' if ho else 'DIFF'} |")
    ci_cb = boot_ci(dc_l)
    print(f"\nMédiane {grp} : CPU {st.median(dc_l):+.1f} % [{ci_cb[0]:+.1f} ; {ci_cb[1]:+.1f}], dNEG {st.median(dn_l):+.3f}, dS2 {st.median(ds_l):+.3f}, dXPSNR {st.median(dx_l):+.3f}, SPS/PPS {sum(ho_l)}/{len(ho_l)}")
    if grp == "30to60":
        h3 = (len(dc_l) == 4 and max(dc_l) <= -15.0 and min(dn_l) >= -0.05 and min(ds_l) >= -0.15 and all(ho_l))
    else:
        h4 = (len(dc_l) == 4 and min(dn_l) >= -0.02 and min(ds_l) >= -0.05 and st.median(dc_l) <= 2.0 and all(ho_l))

h1 = (len(dcpu_a) == 5 and st.median(dcpu_a) <= -5.0)
h2 = (len(dneg_a) == 5 and st.median(dneg_a) >= -0.05 and st.median(ds2_a) >= -0.10 and all(hdr_a))
print("\n## Verdicts (préenregistrés)\n")
print(f"- H1 (zscale CPU <= -5 % médiane) : {st.median(dcpu_a):+.1f} % -> {'CONFIRMEE' if h1 else 'REJETEE'}")
print(f"- H2 (zscale dNEG >= -0,05, dS2 >= -0,10, SPS/PPS 5/5) : -> {'CONFIRMEE' if h2 else 'REJETEE'}")
print(f"- H3 (NOVA_DUP 30->60 CPU <= -15 % 4/4, qualité, SPS/PPS) : -> {'CONFIRMEE' if h3 else 'REJETEE'}")
print(f"- H4 (NOVA_DUP 60 natif inocuité, SPS/PPS 4/4) : -> {'CONFIRMEE' if h4 else 'REJETEE'}")

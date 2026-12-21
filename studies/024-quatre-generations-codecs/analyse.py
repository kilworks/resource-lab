#!/usr/bin/env python3
"""Analyze Study 024 (4-generation codec showdown on 6 real IRL clips) and write RESULTATS.md."""
import json, pathlib, statistics

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw.jsonl"
OUT = HERE / "RESULTATS.md"


def med(xs):
    return statistics.median(xs)


def main():
    rows = [json.loads(ln) for ln in RAW.read_text(encoding="utf-8").splitlines() if ln.strip()]
    main_rows = [r for r in rows if r.get("phase") == "main"]
    wit = {r["kind"]: r for r in rows if r.get("phase") == "witness"}
    encs = ["h264_prod_old", "h264_nova5", "hevc_x265_10b", "av1_svt_p8", "av1_svt_p6_fg", "vvc_vvenc_faster", "hevc_nvenc_10b"]
    clips = sorted({r["clip"] for r in main_rows})

    lines = [
        "# 024, résultats : 4 générations de codecs sur corpus IRL réel (H.264, HEVC, AV1, VVC, NVENC)",
        "",
        "Données brutes : `raw.jsonl`. Planches 2x agrandies à 3000 kb/s : `crops/`.",
        "",
        f"Témoins de mesure : copie sans perte (`NEG = {wit['lossless']['neg']:.2f}`, `S2 = {wit['lossless']['s2']:.2f}`, `XPSNR = {wit['lossless']['xpsnr_y']}`) ; décalage 1 image (`NEG = {wit['shift1']['neg']:.2f}`, `S2 = {wit['shift1']['s2']:.2f}`).",
        "",
    ]

    by = {(r["bitrate_target"], r["clip"], r["encoder"]): r for r in main_rows}

    for br in (6000, 3000):
        lines += [
            f"## Médianes sur les 6 extraits IRL à {br} kb/s",
            "",
            "| Encodeur | Débit livré | VMAF NEG | NEG p5 | `sigma_t` | SSIMULACRA2 | S2 p5 | XPSNR Y | CAMBI | Vitesse (`wall_fps`) | Temps réel `>= 60` | Pic RAM |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for e in encs:
            sub = [by[(br, c, e)] for c in clips if (br, c, e) in by]
            if not sub:
                continue
            rt_cnt = sum(1 for r in sub if r["realtime_ok"])
            lines.append(
                f"| `{e}` | {med([r['kbps'] for r in sub]):.0f} kb/s | **{med([r['neg'] for r in sub]):.2f}** | "
                f"{med([r['neg_p5'] for r in sub]):.2f} | {med([r['sigma_t'] for r in sub]):.3f} | "
                f"**{med([r['s2'] for r in sub]):.2f}** | {med([r['s2_p5'] for r in sub]):.2f} | "
                f"{med([r['xpsnr_y'] for r in sub]):.2f} | {med([r['cambi'] for r in sub]):.3f} | "
                f"{med([r['wall_fps'] for r in sub]):.1f} i/s | {rt_cnt}/{len(sub)} | {med([r['peak_rss_mb'] for r in sub]):.1f} Mio |"
            )
        lines.append("")

    # Night scene film-grain focus at 3000k
    lines += [
        "## Focus basse lumière nocturne (`irl_03_night60` à 3000 kb/s : effet 10 bits et synthèse de grain AV1)",
        "",
        "| Encodeur | Débit | VMAF NEG | NEG p5 | SSIMULACRA2 | S2 p5 | CAMBI (banding) | Vitesse |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for e in encs:
        r = by.get((3000, "irl_03_night60", e))
        if not r:
            continue
        lines.append(
            f"| `{e}` | {r['kbps']:.0f} kb/s | {r['neg']:.2f} | {r['neg_p5']:.2f} | "
            f"{r['s2']:.2f} | {r['s2_p5']:.2f} | {r['cambi']:.3f} | {r['wall_fps']:.1f} i/s |"
        )
    lines.append("")

    # Hypothesis checks
    def delta_med(br, enc_a, enc_b, field):
        return med([by[(br, c, enc_a)][field] - by[(br, c, enc_b)][field] for c in clips])

    d_av1_neg = delta_med(3000, "av1_svt_p8", "h264_nova5", "neg")
    d_av1_s2p5 = delta_med(3000, "av1_svt_p8", "h264_nova5", "s2_p5")
    d_vvc_neg = delta_med(3000, "vvc_vvenc_faster", "h264_nova5", "neg")
    d_vvc_s2p5 = delta_med(3000, "vvc_vvenc_faster", "h264_nova5", "s2_p5")
    cambi_h264 = by[(3000, "irl_03_night60", "h264_nova5")]["cambi"]
    cambi_av1 = by[(3000, "irl_03_night60", "av1_svt_p8")]["cambi"]
    cambi_vvc = by[(3000, "irl_03_night60", "vvc_vvenc_faster")]["cambi"]

    h1 = (d_av1_neg >= 2.0 and d_av1_s2p5 >= 3.0 and d_vvc_neg >= 2.0 and d_vvc_s2p5 >= 3.0)
    rt_nova = all(by[(br, c, "h264_nova5")]["realtime_ok"] for br in (6000, 3000) for c in clips)
    rt_av1 = all(by[(br, c, "av1_svt_p8")]["realtime_ok"] for br in (6000, 3000) for c in clips)
    rt_nvenc = all(by[(br, c, "hevc_nvenc_10b")]["realtime_ok"] for br in (6000, 3000) for c in clips)
    rt_vvc = any(by[(br, c, "vvc_vvenc_faster")]["realtime_ok"] for br in (6000, 3000) for c in clips)
    h2 = rt_nova and rt_av1 and rt_nvenc and (not rt_vvc)

    rss_nova = med([by[(br, c, "h264_nova5")]["peak_rss_mb"] for br in (6000, 3000) for c in clips])
    rss_others = {
        e: med([by[(br, c, e)]["peak_rss_mb"] for br in (6000, 3000) for c in clips])
        for e in ("hevc_x265_10b", "av1_svt_p8", "av1_svt_p6_fg", "vvc_vvenc_faster")
    }
    h3 = all(v > rss_nova for v in rss_others.values())

    lines += [
        "## Verdicts sur les hypothèses préréglées",
        "",
        f"- **H1 (gain générationnel à 3000 kb/s)** : **{'VALIDÉE' if h1 else 'PARTIELLE / REJETÉE'}** (`av1_svt_p8` vs `h264_nova5` : `{d_av1_neg:+.2f}` NEG, `{d_av1_s2p5:+.2f}` S2 p5 ; `vvc_vvenc_faster` vs `h264_nova5` : `{d_vvc_neg:+.2f}` NEG, `{d_vvc_s2p5:+.2f}` S2 p5 ; CAMBI nuit : H.264 `{cambi_h264:.3f}` vs AV1 `{cambi_av1:.3f}` vs VVC `{cambi_vvc:.3f}`).",
        f"- **H2 (temps réel `>= 60 i/s`)** : **{'VALIDÉE' if h2 else 'PARTIELLE / REJETÉE'}** (`h264_nova5`={rt_nova}, `av1_svt_p8`={rt_av1}, `hevc_nvenc_10b`={rt_nvenc}, `vvc_vvenc_faster` temps réel={rt_vvc}).",
        f"- **H3 (densité RAM de `x264-nova` v5)** : **{'VALIDÉE' if h3 else 'REJETÉE'}** (`h264_nova5` médiane `{rss_nova:.1f} Mio` vs " + ", ".join(f"`{k}` `{v:.1f} Mio`" for k, v in rss_others.items()) + ").",
        "- **H4 (synthèse de grain AV1 `film-grain=8`)** : comparer la ligne `av1_svt_p6_fg` ci-dessus avec `crops/4gen_3000k_irl_03_night60_*.png`.",
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(OUT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()

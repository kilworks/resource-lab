#!/usr/bin/env python3
"""Analyze Study 023 (RIFE v4.6 GPU, minterpolate, light micro-stabilization) and write RESULTATS.md."""
import json, pathlib, statistics

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw.jsonl"
OUT = HERE / "RESULTATS.md"


def main():
    rows = [json.loads(ln) for ln in RAW.read_text(encoding="utf-8").splitlines() if ln.strip()]
    gt_a = {r["clip"]: r for r in rows if r["part"] == "A_gt"}
    rows_a = [r for r in rows if r["part"] == "A"]
    rows_b = [r for r in rows if r["part"] == "B"]

    lines = [
        "# 023, résultats : fluidité IRL (RIFE v4.6 GPU, `minterpolate`, micro-stabilisation)",
        "",
        "Données brutes : `raw.jsonl`. Recadrages agrandis 2x : `crops/`.",
        "",
        "## Partie A : vérité terrain objective 60 -> 30 -> 60 i/s (après encodage `NOVA5-40`)",
        "",
        "| Extrait | Méthode | PSNR impair (dB) | VMAF NEG complet | VMAF NEG impair | SSIMULACRA2 | `sigma_t` | `flow_step_cv` | Images figées | Vitesse interp. | Débit | SPS/PPS | `bad_deltas` |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows_a:
        lines.append(
            f"| `{r['clip']}` | `{r['method']}` | {r['enc_odd_psnr']:.2f} | {r['enc_neg']:.2f} | {r['enc_neg_odd']:.2f} | "
            f"{r['enc_s2']:.2f} | {r['enc_sigma_t']:.3f} | {r['flow_step_cv']:.3f} | {r['frozen_pct']:.1f} % | "
            f"{r['interp_fps']:.1f} i/s | {r['kbps']:.0f} kb/s | `{r['hdr']}` | {r['bad_deltas']} |"
        )

    # Summary gains Part A
    by_a = {(r["clip"], r["method"]): r for r in rows_a}
    clips_a = sorted({r["clip"] for r in rows_a})
    d_psnr_dup = [by_a[(c, "rife_v46")]["enc_odd_psnr"] - by_a[(c, "dup_fps60")]["enc_odd_psnr"] for c in clips_a]
    d_neg_dup = [by_a[(c, "rife_v46")]["enc_neg"] - by_a[(c, "dup_fps60")]["enc_neg"] for c in clips_a]
    d_psnr_mi = [by_a[(c, "rife_v46")]["enc_odd_psnr"] - by_a[(c, "minterpolate")]["enc_odd_psnr"] for c in clips_a]
    spd_ratio = [by_a[(c, "rife_v46")]["interp_fps"] / max(by_a[(c, "minterpolate")]["interp_fps"], 0.1) for c in clips_a]
    cv_red_a = [100.0 * (1.0 - by_a[(c, "rife_v46")]["flow_step_cv"] / max(by_a[(c, "dup_fps60")]["flow_step_cv"], 1e-6)) for c in clips_a]

    lines += [
        "",
        "### Synthèse Partie A (`rife_v46` vs témoins)",
        "",
        f"- Gain médian PSNR impair vs `dup_fps60` : **`+{statistics.median(d_psnr_dup):.2f} dB`** (min `+{min(d_psnr_dup):.2f}`, max `+{max(d_psnr_dup):.2f}`)",
        f"- Gain médian VMAF NEG complet vs `dup_fps60` : **`+{statistics.median(d_neg_dup):.2f} pts`** (min `+{min(d_neg_dup):.2f}`, max `+{max(d_neg_dup):.2f}`)",
        f"- Écart médian PSNR impair vs `minterpolate` : **`{statistics.median(d_psnr_mi):+.2f} dB`** pour un rapport de vitesse médian **`{statistics.median(spd_ratio):.1f}x`**",
        f"- Réduction médiane du coefficient de saccade `flow_step_cv` (Partie A) : **`-{statistics.median(cv_red_a):.1f} %`**",
        "",
        "## Partie B : streams IRL mobiles natifs 30 i/s (`dup_60` vs `rife_60` vs `stab_rife_60`)",
        "",
        "| Extrait | Chaîne | `flow_step_cv` | Images figées | Tremblement `shake_hf_rms` | Diff. bande chat L1 | Vitesse RIFE | Débit `NOVA5-40` | QP moyen | SPS/PPS | `bad_deltas` |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows_b:
        lines.append(
            f"| `{r['clip']}` | `{r['method']}` | {r['flow_step_cv']:.3f} | {r['frozen_pct']:.1f} % | "
            f"{r['shake_hf_rms']:.3f} px | {r['overlay_l1_vs_dup']:.2f} | {r['interp_fps']:.1f} i/s | "
            f"{r['kbps']:.0f} kb/s | {r['avg_qp']:.2f} | `{r['hdr']}` | {r['bad_deltas']} |"
        )

    by_b = {(r["clip"], r["method"]): r for r in rows_b}
    clips_b = sorted({r["clip"] for r in rows_b})
    cv_red_b = [100.0 * (1.0 - by_b[(c, "rife_60")]["flow_step_cv"] / max(by_b[(c, "dup_60")]["flow_step_cv"], 1e-6)) for c in clips_b]
    shake_red = [100.0 * (1.0 - by_b[(c, "stab_rife_60")]["shake_hf_rms"] / max(by_b[(c, "rife_60")]["shake_hf_rms"], 1e-6)) for c in clips_b]
    all_ok = all(r["timing_ok"] and r["bad_deltas"] == 0 for r in rows_a + rows_b)
    hdrs = sorted({r["hdr"] for r in rows_a + rows_b})

    h1 = all(x >= 4.0 for x in d_psnr_dup) and all(x >= 8.0 for x in d_neg_dup) and statistics.median(spd_ratio) >= 5.0 and statistics.median(d_psnr_mi) >= 0.0
    h2 = all(x >= 35.0 for x in cv_red_a + cv_red_b)
    h3 = all_ok and len(hdrs) == 1
    h4_shake = all(x >= 25.0 for x in shake_red)

    lines += [
        "",
        "## Verdicts sur les hypothèses préréglées",
        "",
        f"- **H1 (supériorité objective RIFE sur vérité terrain impaire)** : **{'VALIDÉE' if h1 else 'PARTIELLE / REJETÉE'}** (PSNR impair `+{min(d_psnr_dup):.2f}..+{max(d_psnr_dup):.2f} dB`, NEG `+{min(d_neg_dup):.2f}..+{max(d_neg_dup):.2f}`, vitesse `{statistics.median(spd_ratio):.1f}x` vs `minterpolate`).",
        f"- **H2 (disparition de la saccade mesurée `flow_step_cv <= -35 %`)** : **{'VALIDÉE' if h2 else 'PARTIELLE / REJETÉE'}** (réductions sur les 5 extraits : {', '.join(f'-{x:.1f} %' for x in cv_red_a + cv_red_b)}).",
        f"- **H3 (diffusion 60,000 i/s exact + SPS/PPS uniques)** : **{'VALIDÉE' if h3 else 'REJETÉE'}** (`bad_deltas = 0` partout = `{all_ok}`, empreintes SPS/PPS = `{hdrs}`).",
        f"- **H4 (micro-stabilisation `shake_hf_rms <= -25 %` + vérification visuelle chat)** : réduction tremblement `{', '.join(f'-{x:.1f} %' for x in shake_red)}` (`{'seuil atteint' if h4_shake else 'seuil non atteint'}`), à confirmer par inspection visuelle des recadrages `crops/partB_*.png`.",
        "",
        "## Kit de test en aveugle (port 8844)",
        "",
        "Lancer `python studies/023-fluidite-rife-stabilisation/serve.py` puis ouvrir `http://127.0.0.1:8844` (10 essais aléatoires, MP4 60,000 i/s vérifiés `bad_deltas = 0`).",
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(OUT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()

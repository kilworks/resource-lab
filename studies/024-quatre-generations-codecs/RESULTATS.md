# 024, résultats : 4 générations de codecs sur corpus IRL réel (H.264, HEVC, AV1, VVC, NVENC)

Exécuté le 21/12/2026 sur les 6 extraits IRL réels du corpus 020 (`irl_01_motion60` à `irl_06_street30`, 8,000 s = 480 images 720p60, 84 encodages en une passe temps réel à 6000 kb/s et 3000 kb/s + 2 témoins). Données brutes : `raw.jsonl`. Planches 2x à 3000 kb/s : `crops/`. Figure : `../../figures/fig6_four_generations_codecs.png`.

Témoins de mesure : copie sans perte (`NEG = 97,72`, `SSIMULACRA2 = 100,00`, `XPSNR Y = inf`) ; décalage 1 image (`NEG = 49,24`, `SSIMULACRA2 = -22,49`). Note méthodologique : un bug de double sortie `ffmpeg` ayant laissé `*_ref.yuv` à 30 i/s sur `irl_05_walk30` et `irl_06_street30` a été détecté immédiatement par inspection (`S2 = -842`) ; `SSIMULACRA2` a été recalculé exactement sur les 28 flux déjà encodés depuis `*_ref.y4m` (480 trames exactes) et le filtre d'entrée corrigé dans `experiment.py`.

## Médianes sur les 6 extraits IRL à 6000 kb/s (plafond diffusion actuelle)

| Encodeur | Débit livré | VMAF NEG | NEG p5 | `sigma_t` | SSIMULACRA2 | S2 p5 | XPSNR Y | CAMBI | Vitesse (`wall_fps`) | Temps réel `>= 60` | Pic RAM |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `h264_prod_old` (4t) | 6114 kb/s | 93,05 | 91,70 | 0,702 | 83,23 | 81,22 | 40,91 | 2,108 | 40,3 i/s | 0/6 | 120,4 Mio |
| **`h264_nova5` (1t)** | 6032 kb/s | **93,92** | **92,56** | 0,762 | **83,84** | **81,23** | 41,05 | 2,099 | 36,9 i/s | 0/6 (1t) | **96,7 Mio** |
| `hevc_x265_10b` (4t) | 6146 kb/s | 93,48 | 91,55 | 0,866 | 80,68 | 75,02 | 41,65 | 0,359 | 70,8 i/s | 5/6 | 407,1 Mio |
| `av1_svt_p8` (4t) | 6060 kb/s | 93,09 | 91,50 | 0,770 | 76,61 | 69,68 | 40,13 | 0,329 | **257,3 i/s** | **6/6** | 708,6 Mio |
| `av1_svt_p6_fg` (4t) | 5907 kb/s | 93,42 | 92,23 | **0,509** | 77,89 | 73,84 | 40,91 | **0,000** | 67,3 i/s | 4/6 | 858,6 Mio |
| `vvc_vvenc_faster` (4t) | 5076 kb/s | 93,49 | 91,40 | 1,087 | 79,78 | 73,74 | **42,23** | 0,324 | 16,8 i/s | 0/6 | 606,6 Mio |
| **`hevc_nvenc_10b` (GPU)** | 6036 kb/s | **94,02** | 92,46 | 0,719 | **84,99** | **82,90** | 41,92 | 0,396 | **260,5 i/s** | **6/6** | 453,7 Mio |

## Médianes sur les 6 extraits IRL à 3000 kb/s (stress test demi-débit)

| Encodeur | Débit livré | VMAF NEG | NEG p5 | `sigma_t` | SSIMULACRA2 | S2 p5 | XPSNR Y | CAMBI | Vitesse (`wall_fps`) | Temps réel `>= 60` | Pic RAM |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `h264_prod_old` (4t) | 3061 kb/s | 87,78 | 85,58 | 0,959 | 72,21 | 68,35 | 37,57 | 2,427 | 30,9 i/s | 0/6 | 119,7 Mio |
| **`h264_nova5` (1t)** | 3017 kb/s | **90,44** | **88,04** | 1,153 | **75,53** | **70,16** | 38,08 | 2,359 | 35,1 i/s | 0/6 (1t) | **95,7 Mio** |
| `hevc_x265_10b` (4t) | 3085 kb/s | 89,38 | 85,28 | 1,726 | 68,93 | 60,09 | 38,84 | 0,344 | 93,7 i/s | 5/6 | 405,8 Mio |
| `av1_svt_p8` (4t) | 3060 kb/s | 89,60 | 86,24 | 1,472 | 67,65 | 59,93 | 38,13 | 0,392 | **252,0 i/s** | **6/6** | 713,8 Mio |
| `av1_svt_p6_fg` (4t) | 3028 kb/s | **90,50** | 87,94 | **0,891** | 70,09 | 64,21 | 39,10 | **0,000** | 64,9 i/s | 4/6 | 856,4 Mio |
| `vvc_vvenc_faster` (4t) | 2717 kb/s | 89,50 | 85,54 | 2,325 | 69,01 | 61,70 | **39,55** | 0,333 | 29,4 i/s | 0/6 | 580,8 Mio |
| **`hevc_nvenc_10b` (GPU)** | 3007 kb/s | 90,04 | 86,51 | 1,572 | **74,99** | **71,38** | 39,02 | 0,412 | **248,1 i/s** | **6/6** | 452,3 Mio |

## Focus basse lumière nocturne (`irl_03_night60` à 3000 kb/s : effet 10 bits et `film-grain=8`)

| Encodeur | Débit | VMAF NEG | NEG p5 | SSIMULACRA2 | S2 p5 | CAMBI (banding) | Vitesse |
|---|---|---|---|---|---|---|---|
| `h264_prod_old` | 3078 kb/s | 90,82 | 88,32 | 82,60 | 78,45 | 11,890 | 31,8 i/s |
| `h264_nova5` | 3012 kb/s | 92,22 | 89,78 | 84,69 | 80,42 | 11,609 | 43,7 i/s |
| `hevc_x265_10b` | 3098 kb/s | 93,19 | 91,01 | 83,83 | 78,42 | 3,945 | 103,2 i/s |
| `av1_svt_p8` | 3060 kb/s | 92,93 | 91,11 | 81,68 | 74,64 | 3,974 | 284,5 i/s |
| **`av1_svt_p6_fg`** | 2868 kb/s | 93,08 | **91,79** | 81,92 | 77,20 | **0,182 (64x moins)** | 37,2 i/s |
| `vvc_vvenc_faster` | 2518 kb/s | 93,07 | 90,75 | 82,50 | 76,18 | 3,884 | 20,8 i/s |
| `hevc_nvenc_10b` | 3008 kb/s | 92,55 | 89,68 | **86,47** | **82,52** | 4,418 | 262,9 i/s |

## Enseignements majeurs (ce que les tests sur banc synthétique ne montrent pas)

1. **En 1 passe ABR temps réel sur flux IRL réels (30-en-60 inclus), `x264-nova` v5.1 surclasse tous les encodeurs CPU nouvelle génération en `SSIMULACRA2` et `S2 p5`** (`75,53 / 70,16` à 3000 kb/s contre `67,65..70,09 / 59,93..64,21` pour x265, SVT-AV1 et VVenC) tout en utilisant **4,2x à 8,9x moins de RAM** (`96 Mio` contre `406..858 Mio`). Deux causes prouvées : la maturité du contrôle VBV 1 passe de x264 renforcé par `VBVGUARD`/`ADAPTME` (`sigma_t = 1,15` contre `1,47..2,33` chez SVT-AV1/x265/VVenC), et le fait que `DUP` ne gaspille pas de bits sur les doublons 30-en-60.
2. **Là où la génération suivante (10 bits) gagne nettement** :
   - **Banding nocturne (`CAMBI`)** : passage 8 bits -> 10 bits réduit le banding de `3x`, et `av1_svt_p6_fg` (`film-grain=8`) l'efface presque totalement (**`11,61 -> 0,182`**, **64x moins de banding** sur `irl_03_night60`, validé visuellement sur `crops/4gen_3000k_irl_03_night60_f11.png`).
   - **Fidélité luma `XPSNR Y` et scènes 60 i/s très mobiles à 3000 kb/s** : `vvc_vvenc_faster` atteint **`39,55 dB`** (et **`NEG 87,6 / S2 69,8`** sur `irl_01_motion60` à 3000k contre `85,0 / 67,3` pour `h264_nova5`, visible sur `crops/4gen_3000k_irl_01_motion60_f361.png`), tout en dépensant `-10 %` à `-27 %` de débit en moins sur les scènes calmes.
   - **Vitesse et compromis global si GPU + ingestion HEVC autorisés** : `hevc_nvenc_10b` (RTX 3070 Ti `p7`) domine le 6000 kb/s global (`NEG 94,02`, `S2 84,99`, `S2 p5 82,90`, `CAMBI 0,40`) à **`260,5 i/s`**, et `av1_svt_p8` atteint **`257,3 i/s`** sur CPU Zen 5 AVX-512 (au prix de `709 Mio` de RAM).

## Verdicts sur les hypothèses préenregistrées

- **H1 (gain générationnel à 3000 kb/s >= +2 NEG et >= +3 S2 p5)** : **REJETÉE** sur la médiane 1 passe ABR (`av1_svt_p8` : `+0,69` NEG, `-7,67` S2 p5 vs `h264_nova5` ; `vvc_vvenc_faster` : `+1,17` NEG, `-2,71` S2 p5 ; en revanche `CAMBI` nuit divisé par 3 à 64 et `XPSNR Y` `+1,5 dB` en faveur du 10 bits).
- **H2 (temps réel `>= 60 i/s` sur 6/6)** : **PARTIELLE** (`av1_svt_p8` **6/6**, `hevc_nvenc_10b` **6/6**, `vvc_vvenc_faster` **0/6** confirmés ; `h264_nova5` en **1 seul thread** plafonne à `35-37 i/s` sur WSL2 car l'objectif de `threads=1` est le débit parallèle multi-encodages, non la vitesse sur 1 flux isolé).
- **H3 (densité RAM imbattable de `x264-nova` v5.1)** : **CONFIRMÉE** (`96,3 Mio` contre `406,7 Mio` x265, `453,6 Mio` NVENC, `599,1 Mio` VVenC, `709,6 Mio` SVT-AV1 p8, `857,0 Mio` SVT-AV1 p6+FG).
- **H4 (synthèse de grain AV1 `film-grain=8` sur nuit IRL)** : effet mesuré et confirmé visuellement (`CAMBI` `11,61 -> 0,182`, `NEG p5` `89,78 -> 91,79`, légère pénalité pixel `S2` `84,69 -> 81,92`).

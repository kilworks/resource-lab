# 024, affrontement empirique de 4 générations de codecs sur corpus IRL réel (H.264, HEVC, AV1, VVC, NVENC)

Écrit le 21/12/2026 sur la branche `irl-fluidite` avant toute mesure de confirmation. Repart de zéro pour situer `x264-nova` v5 face aux générations suivantes (H.265/HEVC 10 bits, AV1 10 bits avec et sans synthèse de grain, H.266/VVC 10 bits, et encodage matériel GPU HEVC 10 bits).

## Protocole

Six extraits IRL réels du corpus 020 (`irl_01_motion60` à `irl_06_street30`), 8,000 s (480 images 720p60 via `zscale=1280:720:filter=lanczos`), testés à **deux régimes de débit en une passe temps réel** (GOP 2 s = 120 images) :
- **6000 kb/s** : plafond actuel de diffusion en direct (VBV 6000 / 12000 kb/s).
- **3000 kb/s** : stress test à demi-débit (VBV 3000 / 6000 kb/s), là où l'écart entre générations de codecs se creuse fortement.

**Témoins de mesure** en début de séance : copie sans perte (`VMAF NEG >= 97,0`, `SSIMULACRA2 >= 99,5`, `XPSNR Y = inf`) et décalage d'une image (`chute >= 15 pts NEG`, `SSIMULACRA2 < 0`).

**Sept encodeurs confrontés à débit cible identique** (84 encodages complets) :
1. `h264_prod_old` : H.264 8 bits x264 stock (`veryfast`, 4 threads, `me=hex`, `trellis=0`, `la=10`, `aq=1.0`, ABR VBV).
2. `h264_nova5` : **H.264 8 bits `x264-nova` v5** (`NOVA5-40`, 1 thread, `SLIM5+DUP+QPADAPT+ADAPTME=1+VBVGUARD=1`, ABR VBV).
3. `hevc_x265_10b` : **H.265 / HEVC 10 bits `libx265`** (`preset=faster`, `pools=4`, `yuv420p10le`, VBV).
4. `av1_svt_p8` : **AV1 10 bits `libsvtav1` temps réel** (`preset=8`, `tune=0`, `rc=1`, `lp=4`, `yuv420p10le`).
5. `av1_svt_p6_fg` : **AV1 10 bits `libsvtav1` qualité + synthèse de grain** (`preset=6`, `tune=0`, `film-grain=8`, `rc=1`, `lp=4`, `yuv420p10le`).
6. `vvc_vvenc_faster` : **H.266 / VVC 10 bits `libvvenc`** (`preset=faster`, `qpa=1`, `period=2`, 4 threads, `yuv420p10le`) : plafond théorique 2026.
7. `hevc_nvenc_10b` : **HEVC 10 bits matériel `hevc_nvenc`** (RTX 3070 Ti, `preset=p7`, `tune=hq`, `rc=vbr`, `spatial-aq=1`, `temporal-aq=1`, `rc-lookahead=32`, `p010le`).

Toutes les sorties (8 bits et 10 bits) sont décodées vers le même référentiel `yuv420p` BT.709 pour mesurer de manière strictement comparable : débit livré réel (`kbps`), VMAF NEG, VMAF NEG p5, stabilité temporelle `sigma_t`, SSIMULACRA2, SSIMULACRA2 p5, XPSNR Y, CAMBI (banding), vitesse temps réel (`wall_fps`, faisabilité `>= 60 i/s`), et pic RAM (`peak_rss_mb`). Des planches de comparaison agrandies 2x sur les pires trames (`p5`) à 3000 kb/s sont sauvegardées dans `crops/`.

## Hypothèses (réfutables)

- **H1 (gain générationnel à demi-débit 3000 kb/s)** : à 3000 kb/s, `av1_svt_p8` et `vvc_vvenc_faster` dépassent `h264_nova5` d'au moins `+2,0 pts` en VMAF NEG et `+3,0 pts` en SSIMULACRA2 p5 en médiane sur les 6 extraits IRL, tout en réduisant le banding CAMBI sur `irl_03_night60` (10 bits vs 8 bits).
- **H2 (faisabilité temps réel `>= 60 i/s`)** : `h264_nova5` (1 thread), `av1_svt_p8` (4 threads) et `hevc_nvenc_10b` (GPU) tiennent `>= 60 i/s` sur 6/6 extraits, tandis que `vvc_vvenc_faster` reste nettement sous le temps réel (`< 60 i/s`) et sert de plafond théorique hors ligne.
- **H3 (empreinte mémoire)** : aucun encodeur nouvelle génération (x265, SVT-AV1, VVenC) ne descend sous le pic RAM de `h264_nova5` (`~85-100 Mio` grâce à `SLIM5`) à 720p60 ; `x264-nova` v5 reste champion de la densité RAM sur petit serveur CPU.
- **H4 (synthèse de grain AV1 sur nuit IRL)** : sur `irl_03_night60` à 3000 kb/s, mesurer honnêtement l'effet de `film-grain=8` sur VMAF NEG, SSIMULACRA2, CAMBI et l'aspect visuel (les métriques pixel-à-pixel pénalisent parfois le grain synthétisé alors que l'oeil le préfère : l'inspection des recadrages `crops/` tranchera).

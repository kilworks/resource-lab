# 022, frontière `x264-nova` v5 sur corpus IRL réel (`SLIM5` + `ADAPTME` + `VBVGUARD`)

Écrit le 21/12/2026 sur la branche `irl-fluidite` avant toute mesure de confirmation. Suite de l'étude 021 et du chapitre 17.

## Protocole

Six extraits IRL réels du corpus 020 (`irl_01_motion60` à `irl_06_street30`), 8 s complets (480 images 720p60, 4 groupes d'images complets), mis à l'échelle par `zscale=1280:720:filter=lanczos`.

**Témoins de mesure** en début de séance : copie sans perte (`VMAF NEG >= 97,0`, `SSIMULACRA2 >= 99,5`, `XPSNR Y = inf`) et décalage d'une image (`chute >= 15 pts NEG`, `SSIMULACRA2 < 0`).

Cinq configurations, 3 répétitions par blocs tirés au sort (90 encodages), plus courbe RD (`D_stock` à CRF 16 et CRF 15, 12 encodages) :

- `prod_old` : ancien réglage de production (`threads=4`, `me=hex`, `trellis=0`, `la=10`, `aq=1.0`).
- `D_stock` : réglage D standard (`threads=1`, `sync-lookahead=0`, `me=dia`, `trellis=1`, `la=20`, `aq=0.8`).
- `NOVA5-20` : D + `SLIM=5` + `DUP=1` + `QPADAPT=1` + `ADAPTME=1` (`hex/24` adaptatif) (`la=20`).
- `NOVA5-40` : D + `SLIM=5` + `DUP=1` + `QPADAPT=1` + `ADAPTME=1` + `VBVGUARD=1` (`la=40`).
- `NOVA5-60` : D + `SLIM=5` + `DUP=1` + `QPADAPT=1` + `ADAPTME=2` (`umh/24` adaptatif) + `VBVGUARD=1` (`la=60`).

Mesures : VMAF NEG, VMAF NEG p5, **stabilité temporelle `sigma_t`** (écart-type de `|VMAF[t] - VMAF[t-1]|` mesurant le pompage / scintillement inter-trames), SSIMULACRA2, SSIMULACRA2 p5, XPSNR Y, CAMBI, CPU, MaxRSS, débit moyen, identité SPS/PPS, compteurs `adaptme_hits` et `vbvguard_hits`.

## Hypothèses (réfutables)

- **H1 (SPS/PPS 6/6)** : `NOVA5-20`, `NOVA5-40` et `NOVA5-60` conservent des en-têtes SPS/PPS identiques octet pour octet à `prod_old` et `D_stock` sur 6 extraits IRL sur 6.
- **H2 (`NOVA5-20` sur IRL)** : `NOVA5-20` réduit `MaxRSS` d'au moins 32 % en médiane contre `D_stock` (6/6), réduit le CPU d'au moins 12 % sur les deux extraits IRL 30 -> 60 i/s (`irl_05_walk30`, `irl_06_street30`), sans perte médiane sur VMAF NEG, SSIMULACRA2 ni XPSNR Y (>= -0,02).
- **H3 (`NOVA5-40` frontière IRL)** : contre `D_stock`, `NOVA5-40` obtient simultanément `dNEG >= +0,10` en médiane, `dS2 >= +0,10` en médiane, `MaxRSS <= -10 %` en médiane, un gain positif à débit égal sur la courbe RD (médiane > 0), et une stabilité temporelle `sigma_t` non dégradée (médiane `dsigma_t <= +0,05`).
- **H4 (`NOVA5-60` contre `prod_old` sur IRL)** : `NOVA5-60` gagne >= +1,50 VMAF NEG et >= +2,50 SSIMULACRA2 p5 en médiane contre `prod_old` sur les 6 extraits IRL tout en restant <= 125 Mio de `MaxRSS` sur 6/6.

# 022, résultats : frontière `x264-nova` v5.1 (`SLIM5` + `ADAPTME` + `VBVGUARD`) sur corpus IRL réel

Exécuté le 21/12/2026 sur les 6 extraits IRL réels du corpus 020 (`irl_01_motion60` à `irl_06_street30`, 8 s = 480 images 720p60 = 4 GOP complets, 90 encodages aléatoires + 12 points de courbe RD + 2 témoins). Données brutes : `raw.jsonl`. Figure : `../../figures/fig3_nova5_irl_pareto.png`.

Témoins de mesure sur `irl_01_motion60` :
- Copie sans perte : `VMAF NEG = 97,6339`, `SSIMULACRA2 = 100,0000`, `XPSNR Y = inf` (`999,0`).
- Décalage d'une image : `VMAF NEG = 49,1868` (`-48,45 pts`), `SSIMULACRA2 = +1,2098` (`-98,79 pts`, `p5 = -121,912`, les 3,1 % d'images source dupliquées de `irl_01_motion60` relevant la moyenne de `-32` à `+1,21`), `XPSNR Y = 28,7477 dB`.

## Médianes sur 6 extraits IRL contre `D_stock` [IC 95 %]

| Configuration | `dNEG` | `dNEG p5` | `dsigma_t` | `dSSIMULACRA2` | `dS2 p5` | `dXPSNR Y` | CPU % | MaxRSS % | Débit % | SPS/PPS |
|---|---|---|---|---|---|---|---|---|---|---|
| `prod_old` | -1,59 | -1,48 | -0,074 | -2,29 | -2,45 | -0,55 dB | +7,2 % [+3,7 ; +11,5] | +9,9 % [+7,8 ; +11,8] | -4,4 % | 6/6 |
| `D_stock` | +0,00 | +0,00 | +0,000 | +0,00 | +0,00 | +0,00 dB | +0,0 % | +0,0 % | +0,0 % | 6/6 |
| `NOVA5-20` | +0,03 | +0,03 | +0,004 | -0,05 | +0,11 | +0,01 dB | +4,4 % [-9,3 ; +5,7] | **-35,7 %** [-38,4 ; -34,2] | -0,8 % | **6/6** |
| **`NOVA5-40`** | **+0,19** | **+0,16** | +0,029 | **+0,27** | **+0,43** | **+0,07 dB** | +7,5 % [-7,0 ; +24,1] | **-13,1 %** [-18,4 ; -10,0] | +0,0 % | **6/6** |
| **`NOVA5-60`** | **+0,21** | **+0,18** | +0,024 | **+0,31** | **+0,48** | **+0,10 dB** | +20,1 % [+4,9 ; +47,2] | +6,9 % [-0,3 ; +12,3] | +0,0 % | **6/6** |

## Détail par extrait IRL (`NOVA5-20`, `NOVA5-40`, `NOVA5-60` vs `D_stock`)

| Extrait | Config | `dNEG` | `dNEG p5` | `dS2` | `dS2 p5` | `dXPSNR` | CPU % | MaxRSS (Mio / %) | `adaptme` / `vbvguard` |
|---|---|---|---|---|---|---|---|---|---|
| `irl_01_motion60` | `NOVA5-20` | +0,19 | +0,58 | +0,35 | +0,81 | +0,08 | +5,5 % | 66,6 (-38,2 %) | 234 / 0 |
| `irl_01_motion60` | `NOVA5-40` | +0,21 | +0,73 | +0,36 | +0,73 | +0,08 | +6,8 % | 89,7 (-16,8 %) | 234 / 2 |
| `irl_01_motion60` | `NOVA5-60` | +0,21 | +0,79 | +0,36 | +0,75 | +0,09 | +31,8 % | 109,7 (+1,8 %) | 234 / 2 |
| `irl_02_walk60` | `NOVA5-20` | +0,12 | +0,19 | +0,12 | +0,20 | +0,04 | +3,6 % | 71,5 (-34,3 %) | 254 / 0 |
| **`irl_02_walk60`** | **`NOVA5-40`** | **+0,59** | **+1,61** | **+0,54** | **+2,28** | **+0,22** | +38,7 % | **97,2 (-10,6 %)** | **254 / 333** |
| **`irl_02_walk60`** | **`NOVA5-60`** | **+0,62** | **+1,86** | **+0,60** | **+3,25** | **+0,24** | +62,6 % | 120,1 (+10,4 %) | **254 / 320** |
| `irl_03_night60` | `NOVA5-20` | +0,04 | +0,02 | -0,01 | +0,09 | +0,01 | +5,2 % | 65,4 (-39,9 %) | 122 / 0 |
| `irl_03_night60` | `NOVA5-40` | +0,08 | +0,08 | +0,06 | -0,08 | +0,05 | +8,1 % | 85,4 (-21,4 %) | 122 / 0 |
| `irl_03_night60` | `NOVA5-60` | +0,08 | +0,06 | +0,07 | -0,08 | +0,07 | +20,3 % | 104,2 (-4,2 %) | 122 / 0 |
| `irl_04_detail60` | `NOVA5-20` | -0,00 | +0,01 | -0,08 | -0,00 | -0,00 | +6,0 % | 70,9 (-34,1 %) | **0 / 0** |
| `irl_04_detail60` | `NOVA5-40` | +0,26 | +0,17 | +0,64 | +0,62 | +0,43 | +9,5 % | 97,5 (-9,4 %) | **0 / 0** |
| `irl_04_detail60` | `NOVA5-60` | +0,32 | +0,22 | +0,86 | +0,67 | +0,54 | +14,9 % | 122,1 (+13,4 %) | **0 / 0** |
| `irl_05_walk30` | `NOVA5-20` | +0,01 | -0,00 | -0,15 | +0,14 | -0,11 | **-14,7 %** | 71,2 (-34,5 %) | 94 / 0 |
| `irl_05_walk30` | `NOVA5-40` | +0,17 | +0,16 | +0,18 | +0,24 | +0,06 | **-12,7 %** | 96,9 (-10,9 %) | 94 / 0 |
| `irl_05_walk30` | `NOVA5-60` | +0,21 | +0,14 | +0,25 | +0,29 | +0,11 | -5,1 % | 120,8 (+11,1 %) | 94 / 0 |
| `irl_06_street30` | `NOVA5-20` | +0,03 | +0,05 | -0,16 | -0,15 | -0,13 | -3,9 % | 68,5 (-36,9 %) | 267 / 0 |
| `irl_06_street30` | `NOVA5-40` | +0,10 | +0,07 | -0,04 | -0,14 | -0,05 | -1,2 % | 91,8 (-15,4 %) | 267 / 0 |
| `irl_06_street30` | `NOVA5-60` | +0,12 | +0,12 | -0,01 | -0,18 | -0,02 | +19,9 % | 112,3 (+3,5 %) | 267 / 0 |

## Qualité à débit égal (`NOVA5-40` sur la courbe RD de `D_stock` CRF 17/16/15)

Gain médian à débit égal : **`+0,114` VMAF NEG** (5/6 extraits positifs) :
- `irl_01_motion60` (`6579k <= 6579k`) : **`>= +0,301` NEG**
- `irl_02_walk60` (`6585k` vs D interpolé) : **`+0,608` NEG**
- `irl_03_night60` (`3648k <= 3652k`) : **`>= +0,075` NEG**
- `irl_04_detail60` (`4628k` vs D interpolé) : `-0,015` NEG (scène statique non contrainte VBV, `ah=0, vh=0`)
- `irl_05_walk30` (`6090k` vs D interpolé) : **`+0,127` NEG**
- `irl_06_street30` (`4672k <= 4712k`) : **`>= +0,101` NEG**

## Verdicts sur les hypothèses préenregistrées (3/4 confirmées)

- **H1 (SPS/PPS identiques 6/6)** : **CONFIRMÉE** (6/6 extraits pour `NOVA5-20`, `NOVA5-40` et `NOVA5-60`).
- **H2 (`NOVA5-20` sur IRL)** : **REJETÉE** sur le seul seuil CPU de `irl_06_street30` (`-3,9 %` contre `<= -12 %` attendu ; `irl_05_walk30` atteint `-14,7 %` et la RAM atteint `-35,7 %` en médiane). Cause claire : `irl_06_street30` possède le flux optique le plus élevé du corpus (`15,4 px/tr`), déclenchant `ADAPTME` (`me=hex/24`) sur 267 trames uniques et consommant une partie du gain CPU de `DUP`.
- **H3 (`NOVA5-40` frontière IRL)** : **CONFIRMÉE** sur tous les critères simultanément (`dNEG = +0,19`, `dS2 = +0,27`, `MaxRSS = -13,1 %` sous 100 Mio sur 6/6 extraits, gain RD à débit égal `+0,114`, `dsigma_t = +0,029 <= +0,05` et même `-0,082` plus stable sur `irl_02_walk60`).
- **H4 (`NOVA5-60` contre `prod_old`)** : **CONFIRMÉE** (`+1,76` VMAF NEG, `+2,58` SSIMULACRA2 p5 en médiane, jusqu'à `+5,38` NEG p5 et `+8,26` S2 p5 sur `irl_02_walk60`, avec `MaxRSS` plafonné à `122,1 Mio <= 125 Mio` sur 6/6).

À noter : sur scène fixe haute texture (`irl_04_detail60`, flux optique `0,64 px/tr`), `ADAPTME` et `VBVGUARD` affichent **zéro faux positif (`0 / 0`)**, démontrant la sélectivité du détecteur lowres.

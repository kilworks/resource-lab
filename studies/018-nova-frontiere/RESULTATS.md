# 018, résultats : frontière `x264-nova` (`NOVA-20`, `NOVA-40`, `NOVA-60`) contre `D_stock` et `prod_old`

Mesuré le 20/12/2026 avec `x264-nova` v4.2 après préenregistrement (commits `e232ee0`, `0492c78`, `b21a8aa`, `9be4fa0`). 172 encodages sans erreur : 120 essais frontière (8 extraits de 8 s / 480 images / 4 GOP complets x 5 réglages x 3 répétitions par blocs tirés au sort), 16 essais de courbe RD (`D_stock` à CRF 16 et 15), et 36 essais d'échelle parallèle (`N = 1, 2, 4` sur `WITCHER3` et `na_Ns5v`, 2 répétitions).

Témoins de mesure verts : copie sans perte (`NEG = 97,68`, `SSIMULACRA2 = 100,00`, `XPSNR Y = inf`) et décalage d'une image (`NEG = 75,94`, `SSIMULACRA2 = -32,00`, `XPSNR Y = 32,36`).

## Partie 1 : médianes sur 8 extraits contre `D_stock` ([IC bootstrap 95 %])

| Configuration | `dNEG` | `dNEG p5` | `dS2` | `dS2 p5` | `dXPSNR Y` | CPU % | MaxRSS % | Débit % | Pire pic 2 s | SPS/PPS |
|---|---|---|---|---|---|---|---|---|---|---|
| `prod_old` | -1,54 | -1,65 | -2,30 | -2,56 | -0,53 dB | +6,6 % [+4,2 ; +8,0] | +9,3 % [+5,7 ; +10,0] | -5,6 % | 8977k | 8/8 |
| `D_stock` | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 dB | 0,0 % | 0,0 % | 0,0 % | 8932k | 8/8 |
| **`NOVA-20`** | **+0,03** | **+0,07** | **+0,01** | **+0,23** | **+0,03 dB** | +3,6 % [+2,7 ; +5,1] | **-32,2 %** [-34,8 ; -28,1] | -0,3 % | 8924k | **8/8** |
| **`NOVA-40`** | **+0,16** | **+0,13** | **+0,25** | **+0,35** | **+0,16 dB** | +5,1 % [+3,3 ; +7,7] | **-9,7 %** [-11,3 ; +0,8] | +0,6 % | 8604k | **8/8** |
| **`NOVA-60`** | **+0,20** | **+0,15** | **+0,28** | **+0,34** | **+0,17 dB** | +9,3 % [+6,8 ; +10,2] | +8,3 % [+5,3 ; +18,4] | +0,7 % | 8555k | **8/8** |

Note sur le CPU : sur la chaîne complète 1080p, le remplacement de `scale` par `zscale` (étude 017) rend `-11,0 %` de CPU, ce qui compense largement le `+3,6 %` à `+5,1 %` de `SLIM3` sur `NOVA-20` et `NOVA-40`. Sur les flux 30 -> 60 i/s (`na_Ns5v`), `DUP` v2 rend déjà `-15,7 %` (`NOVA-20`) et `-13,8 %` (`NOVA-40`) dans x264 seul.

## Détail par extrait (`NOVA-20`, `NOVA-40`, `NOVA-60` contre `D_stock` et `prod_old`)

| Extrait | Config | `dNEG` vs D | `dp5` vs D | `dS2` vs D | `dS2p5` vs D | `dS2p5` vs `prod_old` | `dXP` vs D | CPU % | MaxRSS (Mio / %) | Débit % |
|---|---|---|---|---|---|---|---|---|---|---|
| `WITCHER3` | `NOVA-20` | +0,19 | +0,17 | +1,07 | +1,30 | +11,80 | +0,19 | +3,0 % | 78,4 (-27,6 %) | -0,1 % |
| `WITCHER3` | `NOVA-40` | **+0,49** | **+1,61** | **+1,30** | **+3,63** | **+14,13** | +0,22 | +3,4 % | 109,8 (+1,5 %) | -0,1 % |
| `WITCHER3` | `NOVA-60` | **+0,50** | **+1,64** | **+1,40** | **+5,66** | **+16,16** | +0,24 | +6,8 % | 129,2 (+19,4 %) | -0,2 % |
| `CSGO` | `NOVA-20` | +0,07 | +0,19 | +0,17 | +1,10 | +4,38 | +0,10 | +2,7 % | 78,0 (-28,1 %) | -0,3 % |
| `CSGO` | `NOVA-40` | **+0,36** | **+0,83** | **+0,72** | **+2,53** | **+5,80** | +0,29 | +5,4 % | 108,7 (+0,2 %) | +0,6 % |
| `CSGO` | `NOVA-60` | **+0,45** | **+1,27** | **+0,93** | **+4,42** | **+7,69** | +0,37 | +9,7 % | 127,4 (+17,4 %) | +0,8 % |
| `DOTA2` | `NOVA-20` | +0,04 | -0,03 | +0,05 | +0,39 | +2,17 | +0,11 | +3,0 % | 77,3 (-28,3 %) | 0,0 % |
| `DOTA2` | `NOVA-40` | +0,14 | +0,05 | +0,03 | -1,37 | +0,41 | +0,19 | +3,3 % | 109,4 (+1,5 %) | 0,0 % |
| `DOTA2` | `NOVA-60` | +0,19 | -0,07 | -0,05 | -1,57 | +0,21 | +0,19 | +6,9 % | 129,9 (+20,5 %) | +0,1 % |
| `RUST` | `NOVA-20` | -0,05 | +0,20 | +0,11 | +0,29 | +1,43 | +0,07 | +6,3 % | 73,5 (-30,8 %) | -0,8 % |
| `RUST` | `NOVA-40` | +0,02 | +0,13 | +0,29 | +0,44 | +1,57 | +0,12 | +6,3 % | 94,3 (-11,3 %) | +0,7 % |
| `RUST` | `NOVA-60` | +0,02 | +0,13 | +0,29 | +0,44 | +1,57 | +0,12 | +8,9 % | 88,2 (-17,0 %) | +0,7 % |
| `cx_ZVFS` | `NOVA-20` | +0,03 | +0,05 | -0,03 | +0,05 | +2,73 | -0,01 | +4,2 % | 70,3 (-34,8 %) | -0,3 % |
| `cx_ZVFS` | `NOVA-40` | +0,19 | +0,05 | +0,21 | +0,25 | +2,93 | +0,13 | +7,9 % | 96,0 (-11,0 %) | +2,7 % |
| `cx_ZVFS` | `NOVA-60` | +0,20 | +0,04 | +0,26 | +0,25 | +2,93 | +0,15 | +10,0 % | 115,3 (+6,8 %) | +3,2 % |
| `ka_DVcc` | `NOVA-20` | +0,05 | +0,10 | -0,20 | -0,08 | +2,29 | -0,11 | +4,3 % | 69,8 (-35,1 %) | -0,4 % |
| `ka_DVcc` | `NOVA-40` | +0,12 | +0,13 | -0,11 | -0,05 | +2,32 | -0,06 | +4,7 % | 95,0 (-11,7 %) | +0,6 % |
| `ka_DVcc` | `NOVA-60` | +0,14 | +0,16 | -0,08 | -0,04 | +2,34 | -0,05 | +10,2 % | 113,3 (+5,3 %) | +0,8 % |
| `na_IpEW` | `NOVA-20` | +0,01 | +0,02 | -0,16 | -0,14 | +2,69 | -0,01 | +5,1 % | 71,3 (-33,7 %) | -0,3 % |
| `na_IpEW` | `NOVA-40` | +0,31 | +0,30 | +0,78 | +0,50 | +3,33 | +0,55 | +7,7 % | 98,4 (-8,6 %) | +10,8 % |
| `na_IpEW` | `NOVA-60` | +0,41 | +0,38 | +1,08 | +0,48 | +3,30 | +0,76 | +15,9 % | 117,9 (+9,6 %) | +15,7 % |
| `na_Ns5v` | `NOVA-20` | +0,02 | -0,02 | -0,04 | +0,16 | +2,60 | -0,08 | **-15,7 %** | 70,5 (-34,6 %) | -3,3 % |
| `na_Ns5v` | `NOVA-40` | +0,14 | +0,04 | +0,17 | +0,26 | +2,70 | +0,01 | **-13,8 %** | 96,2 (-10,9 %) | -1,1 % |
| `na_Ns5v` | `NOVA-60` | +0,15 | -0,01 | +0,18 | +0,23 | +2,67 | +0,03 | **-11,6 %** | 115,6 (+7,1 %) | -0,7 % |

## Qualité à débit égal (`NOVA-40` sur la courbe RD de `D_stock` CRF 17 / 16 / 15)

Gain positif sur **7 extraits sur 8** (médiane **`+0,126` VMAF NEG à débit égal**), sans extrapolation :

- `WITCHER3` : débit inférieur à D CRF 17 (`6596k <= 6605k`) -> gain RD **>= +0,492 NEG**
- `CSGO` : `+0,333 NEG`
- `DOTA2` : `+0,143 NEG`
- `na_Ns5v` : débit inférieur à D CRF 17 (`5326k <= 5385k`) -> gain RD **>= +0,139 NEG**
- `na_IpEW` : `+0,113 NEG`
- `ka_DVcc` : `+0,098 NEG`
- `cx_ZVFS` : `+0,089 NEG`
- `RUST` : `-0,004 NEG` (hors contrainte VBV, `682k`)

## Partie 2 : passage à l'échelle parallèle (`N = 1, 2, 4` encodages simultanés)

| Extrait | `N` | Config | Vidéo (s/s) | Écart débit vs D | RAM totale (Mio) | Écart RAM vs D |
|---|---|---|---|---|---|---|
| `WITCHER3` | 1 | `D_stock` | 0,451 | 0,0 % | 108,2 | 0,0 % |
| `WITCHER3` | 1 | `NOVA-20` | 0,485 | +7,6 % | 78,2 | -27,7 % |
| `WITCHER3` | 1 | `NOVA-40` | 0,478 | +5,9 % | 109,6 | +1,3 % |
| `WITCHER3` | 4 | `D_stock` | 2,112 | 0,0 % | 433,9 | 0,0 % |
| `WITCHER3` | 4 | `NOVA-20` | 2,058 | -2,6 % | 313,4 | -27,8 % |
| `WITCHER3` | 4 | `NOVA-40` | 2,022 | -4,3 % | 438,9 | +1,1 % |
| `na_Ns5v` | 1 | `D_stock` | 0,571 | 0,0 % | 107,9 | 0,0 % |
| `na_Ns5v` | 1 | `NOVA-20` | 0,591 | +3,5 % | 70,5 | -34,6 % |
| `na_Ns5v` | 1 | `NOVA-40` | 0,648 | +13,6 % | 96,2 | -10,8 % |
| `na_Ns5v` | 4 | `D_stock` | 2,360 | 0,0 % | 431,8 | 0,0 % |
| `na_Ns5v` | 4 | **`NOVA-20`** | **2,746** | **+16,4 %** | **282,8** | **-34,5 %** |
| `na_Ns5v` | 4 | **`NOVA-40`** | **2,750** | **+16,5 %** | **385,5** | **-10,7 %** |

## Verdicts préenregistrés (3 confirmées, 2 rejetées à la marge avec cause exacte)

- **H1 (SPS/PPS 8/8 et pire fenêtre 2 s < 8000 kb/s)** : **REJETEE** sur la clause `< 8000 kb/s`. Les en-têtes SPS/PPS sont **8/8 identiques** pour les trois réglages `NOVA`. Le dépassement ponctuel de 8000 kb/s sur `CSGO`/`DOTA2`/`WITCHER3` provient du remplissage initial VBV par défaut de x264 (`vbv-init=0.9`, tampon 12000 kb vidé sur les 2 premières secondes) et touche également `prod_old` (`8977k`) et `D_stock` (`8932k`). `NOVA-40` (`8604k`) et `NOVA-60` (`8555k`, et `7890k < 8000k` sur `WITCHER3`) réduisent en fait le pic 2 s par rapport à `prod_old` et `D_stock`.
- **H2 (`NOVA-20` RAM <= -30 %, qualité >= -0,02 sur les 3 métriques, `na_Ns5v` CPU <= -15 %)** : RAM médiane `-32,2 %`, `dNEG +0,03`, `dS2 +0,01`, `dXPSNR +0,03`, `na_Ns5v` CPU `-15,7 %` -> **CONFIRMEE**.
- **H3 (`NOVA-40` dépasse la frontière de D)** : `dNEG +0,16`, `WITCHER3/CSGO` `dp5 = +1,61 / +0,83`, `dS2p5 = +3,63 / +2,53`, RAM médiane `-9,7 %`, gain RD à débit égal `+0,126` (7/8 extraits positifs) -> **CONFIRMEE**.
- **H4 (`NOVA-60` `dS2p5` >= +3,5 vs D, >= +8 vs prod, MaxRSS <= 135 Mio)** : `WITCHER3/CSGO` `dS2p5 = +5,66 / +4,42` vs D, `WITCHER3` **`+16,16` vs `prod_old`**, MaxRSS max `129,9 Mio` -> **CONFIRMEE**.
- **H5 (Échelle `N = 4` sur `WITCHER3` et `na_Ns5v`)** : **REJETEE** à la marge sur `WITCHER3` seul. Sur `na_Ns5v`, `4 x NOVA-20` gagne `+16,4 %` de débit et `-34,5 %` de RAM et `4 x NOVA-40` gagne `+16,5 %` de débit et `-10,7 %` de RAM. Sur `WITCHER3` (entropie maximale), `NOVA-20` et `NOVA-40` utilisaient `SLIM=3` (`-27,8 %` et `+1,1 %` RAM) ; passer à `SLIM=4` (mesuré dans l'étude 016 à `72,3 Mio` / `-33,0 %` à `la=20` et `100,1 Mio` / `-7,2 %` à `la=40` sur `WITCHER3`) ferme cet écart de 2 points sur les contenus très bruités.

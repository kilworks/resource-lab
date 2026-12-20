# 017, résultats : `zscale` confirmé (-11 % CPU), `NOVA_DUP` v1 rejeté (piège ordre d'affichage vs ordre de codage)

Mesuré le 20/12/2026 après préenregistrement (commits `59bb57d`, `a1f25d1`, `0492c78`). Témoins de mesure verts : copie sans perte (`NEG = 97,68`, `SSIMULACRA2 = 100,00`, `XPSNR Y = inf`) et décalage d'une image (`NEG = 75,94`, `SSIMULACRA2 = -32,00`, `XPSNR Y = 32,36`).

## Partie A : `zscale=filter=lanczos` contre `scale=flags=lanczos` (5 extraits réels 1080p, 3 répétitions)

Évaluation non circulaire contre le maître 1080p sans perte (remontée neutre `zscale=1920:1080:filter=spline36` appliquée identiquement aux deux sorties 720p).

| Extrait | CPU % | RAM % | Débit % | `dNEG` | `dS2` | `dXPSNR` | SPS/PPS |
|---|---|---|---|---|---|---|---|
| `cx_ZVFS` | -9,2 % | -0,9 % | +0,2 % | +0,046 | -0,001 | +0,016 | OK |
| `na_IpEW` | -14,5 % | -1,0 % | -0,1 % | -0,014 | +0,103 | +0,005 | OK |
| `na_KbhS` | -13,0 % | -0,9 % | -0,2 % | -0,000 | +0,068 | +0,003 | OK |
| `na_Ns5v` (*) | -10,7 % | -1,2 % | +0,3 % | -0,007 | +0,056 | -0,002 | OK |
| `na_xquf` | -11,0 % | -1,0 % | -0,1 % | +0,015 | +0,073 | +0,007 | OK |
| **Médiane** | **-11,0 % [-14,5 ; -9,2]** | **-1,0 %** | **-0,1 %** | **0,000** | **+0,068** | **+0,005** | **5/5** |

(*) Note transparente : sur `na_Ns5v`, un décalage de PTS initial du conteneur MKV a décalé d'une image l'alignement contre le maître 1080p pour les deux conditions également (`scale` `10,075` et `zscale` `10,068`). Sur les 4 extraits alignés, la médiane est identique en qualité (`dNEG = +0,007`, `dS2 = +0,070`, `dXPSNR = +0,006`).

## Partie B : `X264_NOVA_DUP=1` (v1) contre `stock` (4 extraits 30 -> 60 i/s + 4 témoins 60 i/s natifs)

### B1 : sources 30 -> 60 images/s (4 extraits réels)

| Extrait | CPU % | RAM % | Débit % | `dNEG` | `dNEG p5` | `dS2` | `dS2 p5` | `dXPSNR` | `dCAMBI` | SPS/PPS |
|---|---|---|---|---|---|---|---|---|---|---|
| `cx_XAV9` | -24,0 % | -0,3 % | +2,6 % | -0,470 | -1,547 | -0,828 | -2,911 | -0,550 | -0,139 | OK |
| `ka_c564` | -27,3 % | +0,3 % | +28,5 % | -1,300 | -2,270 | -2,508 | -2,961 | -1,080 | -0,077 | OK |
| `na_KbhS` | -22,5 % | -0,1 % | +1,9 % | -0,320 | -1,245 | -0,472 | -2,843 | -0,216 | -0,015 | OK |
| `na_Ns5v` | -18,4 % | -0,1 % | -2,8 % | -0,032 | -0,026 | -0,001 | +0,000 | -0,084 | -0,021 | OK |
| **Médiane** | **-23,2 % [-27,3 ; -18,4]** | **-0,1 %** | **+2,3 %** | **-0,395** | **-1,396** | **-0,650** | **-2,877** | **-0,383** | **-0,049** | **4/4** |

### B2 : témoins natifs à 60 images/s (4 extraits)

| Extrait | CPU % | RAM % | Débit % | `dNEG` | `dS2` | `dXPSNR` | SPS/PPS |
|---|---|---|---|---|---|---|---|
| `CSGO` | +6,0 % | 0,0 % | 0,0 % | +0,000 | +0,000 | +0,000 | OK |
| `WITCHER3` | +1,8 % | +0,2 % | 0,0 % | +0,000 | +0,000 | +0,000 | OK |
| `cx_ZVFS` | +1,0 % | 0,0 % | 0,0 % | +0,000 | +0,000 | +0,000 | OK |
| `ka_DVcc` | +0,3 % | -0,2 % | 0,0 % | +0,000 | +0,000 | +0,000 | OK |
| **Médiane** | **+1,4 % [+0,3 ; +6,0]** | **0,0 %** | **0,0 %** | **+0,000** | **+0,000** | **+0,000** | **4/4** |

## Cause racine de l'échec de `NOVA_DUP` v1

Le résultat illustre pourquoi la réplication sur plusieurs extraits est indispensable : sur `na_Ns5v` seul (exploratoire), `NOVA_DUP` v1 perdait `-0,03` NEG pour `-18,4 %` CPU, mais sur `ka_c564` et `cx_XAV9` il perd `-0,47` à `-1,30` NEG (et `+28,5 %` de débit sur `ka_c564`).

**Mécanisme exact** : l'empreinte compare l'image `t` à `t-1` en **ordre d'affichage**. Or avec `bframes=3`, lorsqu'une image dupliquée `t` est codée en **tranche P de référence**, sa référence L0 (`fref[0][0]`) en **ordre de codage** n'est pas `t-1` (qui est une image B non encore codée) mais `t-3` ou `t-4` (l'image P précédente), qui est une scène différente. Couper `inter` et `trellis` sur cette image P dégrade la compensation de mouvement de toute la mini-séquence B qui en dépend. Un chemin rapide sur doublons n'est valide que si la référence L0 déjà reconstruite est littéralement `t-1` (`fref[0][i]->i_frame == fenc->i_frame - 1`).

## Verdicts préenregistrés

- **H1 (`zscale` CPU <= -5 % médiane)** : `-11,0 %` sur 5/5 extraits -> **CONFIRMEE**.
- **H2 (`zscale` qualité et SPS/PPS 5/5)** : `dNEG = 0,000`, `dS2 = +0,068`, `5/5` SPS/PPS -> **CONFIRMEE**.
- **H3 (`NOVA_DUP` v1 sur 30 -> 60 i/s)** : CPU `-23,2 %` atteint mais perte qualité (`-0,32` à `-1,30` NEG) -> **REJETEE**.
- **H4 (`NOVA_DUP` inocuité sur 60 i/s natifs)** : `0,000` sur 4/4 extraits, CPU `+1,4 %`, `4/4` SPS/PPS -> **CONFIRMEE**.

**Décision préenregistrée** :
- **`zscale=filter=lanczos` est RETENU** (`-11,0 %` CPU total sur la chaîne 1080p sans aucune perte, SPS/PPS identiques).
- **`X264_NOVA_DUP=1` v1 est REJETE** (H3 réfutée sur v1).

## Addendum (v4.2, vérification de la cause racine en ordre de codage)

Le correctif de 3 lignes prédit par l'analyse ci-dessus (n'activer le chemin rapide que si la référence `t-1` est effectivement présente dans `h->fref[0]` en ordre de codage) a été compilé dans `x264-nova` v4.2 et vérifié sur les 4 mêmes extraits 30 -> 60 i/s (1 répétition, hors comptage H3 de 017) :

| Extrait | CPU % | Débit % | `dNEG` | `dS2` |
|---|---|---|---|---|
| `ka_c564` | -15,9 % | -0,8 % | -0,002 | -0,029 |
| `cx_XAV9` | -15,2 % | -4,0 % | -0,027 | +0,003 |
| `na_KbhS` | -21,3 % | -1,4 % | -0,007 | +0,004 |
| `na_Ns5v` | -20,9 % | -2,9 % | -0,017 | +0,000 |

L'effondrement sur `ka_c564` (`-1,300` -> `-0,002` NEG, `+28,5 %` -> `-0,8 %` débit) et `cx_XAV9` (`-0,470` -> `-0,027` NEG) disparaît totalement tout en conservant `-15,2 %` à `-21,3 %` de CPU en moins sur 4/4 extraits. C'est cette version v4.2 qui entre dans la confirmation complète de l'étude 018.

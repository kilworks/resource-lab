# 016, résultats : compression SIMD en mémoire et cache LRU des plans réduits (`SLIM`)

Mesuré le 20/12/2026 après préenregistrement (commit `59bb57d`). 192 encodages exécutés sans erreur sur 6 extraits 720p60 (3 flux réels de production : `cx_ZVFS`, `na_Ns5v`, `ka_DVcc` ; 3 jeux exigeants : `WITCHER3`, `CSGO`, `DOTA2`), 3 répétitions en blocs tirés au sort pour la matrice principale (`la = 20, 40, 60`) et 1 répétition pour l'ablation (`SLIM2`) et la loi d'échelle (`la = 100`).

## Résumé (médianes sur 6 extraits, [IC bootstrap 95 %])

| `rc-lookahead` | Mode | MaxRSS (Mio) | Écart RAM vs `stock` | Écart CPU vs `stock` | Succès LRU | Bit-exact |
|---|---|---|---|---|---|---|
| 20 | `stock` | 107,7 | 0,0 % | 0,0 % | n/a | référence |
| 20 | `SLIM2` (compactage seul) | 83,2 | -22,8 % [-26,5 ; -17,1] | +4,8 % [+3,5 ; +9,0] | n/a | 6/6 |
| 20 | `SLIM3` (`P2_16` + LRU) | 70,3 | **-34,7 %** [-38,2 ; -28,9] | **+4,3 %** [+3,5 ; +5,0] | 96,9 % | 18/18 |
| 20 | `SLIM4` (`BP16` + LRU) | 68,3 | **-36,6 %** [-39,2 ; -32,3] | +6,7 % [+6,5 ; +8,6] | 96,9 % | 18/18 |
| 40 | `stock` | 171,3 | 0,0 % | 0,0 % | n/a | référence |
| 40 | `SLIM3` | 96,4 | -43,7 % [-48,0 ; -37,4] | +4,8 % [+1,3 ; +5,3] | 95,1 % | 18/18 |
| 40 | `SLIM4` | 92,6 | **-45,9 %** [-49,2 ; -41,0] | +7,0 % [+6,3 ; +9,9] | 95,1 % | 18/18 |
| 60 | `stock` | 234,8 | 0,0 % | 0,0 % | n/a | référence |
| 60 | `SLIM2` (compactage seul) | 168,2 | -28,5 % [-33,1 ; -21,6] | +4,2 % [+3,3 ; +7,1] | n/a | 6/6 |
| 60 | `SLIM3` | 120,0 | -49,0 % [-53,4 ; -42,0] | +5,2 % [+4,2 ; +7,4] | 94,1 % | 18/18 |
| 60 | `SLIM4` | 114,9 | **-51,1 %** [-54,7 ; -45,9] | +7,7 % [+6,9 ; +10,2] | 94,1 % | 18/18 |
| 100 | `stock` | 360,8 | 0,0 % | 0,0 % | n/a | référence |
| 100 | `SLIM3` | 168,4 | -53,3 % [-58,4 ; -46,0] | +3,9 % [+2,8 ; +5,4] | 92,1 % | 6/6 |
| 100 | `SLIM4` | 160,2 | **-55,6 %** [-59,7 ; -50,2] | +8,6 % [+7,0 ; +9,4] | 92,1 % | 6/6 |

## Détail par extrait (`la = 20, 40, 60`)

| Extrait | `stock la=20` | `SLIM3 la=20` (RAM / CPU) | `SLIM4 la=20` (RAM / CPU) | `SLIM4 la=40` (vs `stock la=20`) | `SLIM4 la=60` (vs `stock la=60`) |
|---|---|---|---|---|---|
| `CSGO` | 107,8 Mio | 63,5 (-41,1 % / +5,2 %) | 62,9 (-41,6 % / +10,2 %) | 82,0 (-23,9 %) | 99,4 (-57,6 %) |
| `DOTA2` | 107,7 Mio | 77,4 (-28,1 % / +3,3 %) | 73,7 (-31,5 % / +6,7 %) | 102,1 (-5,1 %) | 128,6 (-45,3 %) |
| `WITCHER3` | 107,9 Mio | 75,7 (-29,8 % / +4,6 %) | 72,3 (-33,0 % / +7,0 %) | 100,1 (-7,2 %) | 126,0 (-46,5 %) |
| `cx_ZVFS` | 107,8 Mio | 70,0 (-35,1 % / +3,7 %) | 68,2 (-36,7 % / +6,5 %) | 92,3 (-14,4 %) | 114,2 (-51,3 %) |
| `ka_DVcc` | 107,2 Mio | 69,4 (-35,3 % / +4,0 %) | 67,8 (-36,8 % / +6,6 %) | 91,2 (-15,0 %) | 112,3 (-51,8 %) |
| `na_Ns5v` | 107,6 Mio | 70,6 (-34,4 % / +4,8 %) | 68,4 (-36,5 % / +6,6 %) | 92,8 (-13,8 %) | 115,6 (-51,0 %) |

## Décomposition du mécanisme (ablation)

L'ablation `SLIM2` contre `SLIM3` sépare exactement les deux contributions à `la=60` :

1. **Compactage SIMD des pixels pleine résolution + annexes (`SLIM2`)** : `-28,5 %` de RAM (`234,8 -> 168,2 Mio`, `+4,2 %` CPU).
2. **Cache LRU de 10 emplacements sur `lowres[1..3]` (`SLIM3`)** : ajoute `-20,5 %` d'économie (`168,2 -> 120,0 Mio`, total `-49,0 %`), pour seulement `+1,0 %` de CPU supplémentaire grâce à un taux de succès LRU de `94,1 %` (`96,9 %` à `la=20` avec 8 emplacements).
3. **Passage de 4 largeurs `P2_16` à 9 largeurs `BP16` (`SLIM4`)** : économise encore 5 à 10 Mio sur les scènes texturées (`DOTA2`, `WITCHER3`), portant la réduction totale à `-51,1 %` à `la=60` et `-55,6 %` à `la=100`.

Par rapport à la borne de l'étude 014 (codecs génériques de ffmpeg, pronostic non rentable), un codec SIMD spécialisé intégré dans x264 et couplé au cache LRU `lowres[1..3]` dépasse simultanément les deux seuils : `-34,7 %` de RAM x264 (soit environ `-22 %` sur une chaîne complète ffmpeg de 168 Mio) pour `+4,3 %` de CPU en `SLIM3`, à flux strictement identique au bit près.

## Verdicts préenregistrés (4 sur 4 confirmées)

- **H1 (100 % bit-exact)** : `132/132` empreintes MD5 identiques -> **CONFIRMEE**.
- **H2 (`SLIM3 la=20` RAM <= -30 % médiane, <= -25 % sur 6/6, CPU <= +5 %)** : RAM médiane `-34,7 %` (pire cas `-28,1 %`), CPU médian `+4,3 %` -> **CONFIRMEE**.
- **H3 (`SLIM4 la=40` < `stock la=20` sur 6/6 ; `SLIM4 la=60` <= -45 % vs `stock la=60`)** : `la=40` inférieur à `stock la=20` sur `6/6` extraits (`-5,1 %` à `-23,9 %`), `la=60` médiane `-51,1 %` -> **CONFIRMEE**.
- **H4 (`SLIM4` < `SLIM3` à `la=60` sur 6/6)** : `6/6` extraits -> **CONFIRMEE**.

**Décision** : `SLIM3` (profil faible surcoût CPU) et `SLIM4` (profil densité maximale) sont retenus pour l'architecture `x264-nova` (étude 018).

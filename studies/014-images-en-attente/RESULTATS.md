# 014, résultats : les codecs sans perte génériques de `ffmpeg` ne paient pas

Mesuré le 20/12/2026 sur `ibx-w5` (3 extraits réels de 5 s / 300 images en 720p60, 4 codecs sans perte de `ffmpeg` sur 1 thread, 3 répétitions). Temps CPU de référence x264 au réglage D pour 300 images : `cx_ZVFS` 6,76 s, `ka_DVcc` 6,37 s, `na_Ns5v` 7,67 s.

## Mesures

| Codec | Extrait | Taux | Mémoire chaîne rendue (calcul) | CPU ajouté (en part de x264) |
|---|---|---|---|---|
| `utvideo` | `cx_ZVFS` | 3,43 | 14,2 % | +16,8 % |
| `utvideo` | `ka_DVcc` | 3,06 | 13,7 % | +18,7 % |
| `utvideo` | `na_Ns5v` | 3,55 | 14,4 % | +14,4 % |
| `ffvhuff` | `cx_ZVFS` | 2,93 | 13,5 % | +18,6 % |
| `ffvhuff` | `ka_DVcc` | 2,70 | 13,0 % | +21,0 % |
| `ffvhuff` | `na_Ns5v` | 3,00 | 13,6 % | +15,9 % |
| `magicyuv` | `cx_ZVFS` | 3,36 | 14,1 % | +19,9 % |
| `magicyuv` | `ka_DVcc` | 3,04 | 13,6 % | +21,2 % |
| `magicyuv` | `na_Ns5v` | 3,46 | 14,3 % | +17,4 % |
| `ffv1` | `cx_ZVFS` | 6,29 | 16,3 % | +106,5 % |
| `ffv1` | `ka_DVcc` | 5,13 | 15,8 % | +124,3 % |
| `ffv1` | `na_Ns5v` | 6,64 | 16,4 % | +88,4 % |

## Verdicts préenregistrés

- **H1 (>= 10 % de la mémoire chaîne sur les 3 extraits)** : **CONFIRMEE** pour les 4 codecs (`13,0 %` à `16,4 %`).
- **H2 (<= 5 % du CPU de x264 sur les 3 extraits)** : **REJETEE** pour tous les codecs (le plus rapide, `utvideo`, coûte encore `+14,4 %` à `+18,7 %`, près du triple du seuil ; `ffv1` dépasse `+88 %`).
- **Décision sur les codecs génériques** : pronostic confirmé, aucun codec générique de `ffmpeg` ne satisfait H1 et H2 ensemble.

## Suite directe (étude 016)

Comme le préenregistrement de 014 l'anticipait en limite (« un codec écrit pour cet usage pourrait coûter moins que ceux de ffmpeg »), le goulot d'étranglement des codecs génériques est leur codage entropique (Huffman / range coder) et le fait qu'ils laissent intacts les quatre plans `lowres[0..3]` (1,24 Mio par image). L'étude 016 lève les deux limites directement dans `x264-nova` (`SLIM3`/`SLIM4`) par un empaquetage SIMD pur par blocs fixes (sans entropie) couplé à un cache LRU des plans `lowres[1..3]` : `-34,7 %` de RAM x264 (~`-22 %` de la chaîne complète) pour `+4,3 %` de CPU, 100 % identique au bit près.

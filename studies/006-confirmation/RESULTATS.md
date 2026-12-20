# 006, résultats

**Les sept hypothèses tiennent pour `D_t1_la20_aq08`.** Une meilleure image avec moins de CPU et moins de mémoire, sur 8 vidéos sur 8.

| Hypothèse | Mesure, médiane [intervalle 95 %] | Verdict |
|---|---|---|
| H1 NEG d'au moins +1 | +1,54 [+1,35 ; +1,60], 8/8 en hausse | confirmée |
| H2 CPU plus bas | -20 % [-23 ; -15] | confirmée |
| H3 mémoire engagée plus basse | -13 % [-22 ; -11] | confirmée |
| H4 SPS/PPS identiques | 8/8 | confirmée |
| H5 son et nombre d'images identiques | 8/8 | confirmée |
| H6 pas plus de bandes (CAMBI) | -0,08 | confirmée |
| H7 gain à débit égal | +1,01 (de +0,77 à +1,48), 8/8 | confirmée |

Le prix : un encodage seul dure 2,5 fois plus longtemps, et le débit moyen monte de 9 %. Environ un tiers du gain vient de ce débit, deux tiers de bits mieux dépensés.

## Écarts au plan

- **8 vidéos au lieu de 11.** cx_milL et cx_VWL3 ont été effacées par la production pendant la mesure (pièces livrées). ka_c564 n'a pas été mesurée : série arrêtée. Aucune n'a été écartée pour son résultat. Les extraits doivent être copiés avant la publication du plan.
- **Machine partagée à partir de 11 h 10.** La production a repris sur les mêmes processeurs. Les durées et le CPU de ka_DVcc sont contaminés ; ils restent dans le tableau. Sans cette vidéo, voir ci-dessous. Les notes de qualité ne dépendent pas de la charge.
- **L'étude 007 n'a pas été lancée** pour la même raison.

La limite de 8000 kb/s sur 2 s est respectée par le candidat (pire cas 7900). Elle ne l'est pas par l'étalon CRF 15 (8433).

## Tableau complet

60 mesures, 12 erreurs, 8 vidéos

- erreur cx_milL E_t1_la20 CalledProcessError(4294967294, ['ffmpeg', '-v', 'error', '-nostdin', '-y', '-ss', '60', '-i', 'D:/pcfeed-cx247vods/milL_
- erreur cx_milL B_t2_la20_aq08 CalledProcessError(4294967294, ['ffmpeg', '-v', 'error', '-nostdin', '-y', '-ss', '60', '-i', 'D:/pcfeed-cx247vods/milL_
- erreur cx_milL deploye_crf15 CalledProcessError(4294967294, ['ffmpeg', '-v', 'error', '-nostdin', '-y', '-ss', '60', '-i', 'D:/pcfeed-cx247vods/milL_
- erreur cx_milL D_t1_la20_aq08 CalledProcessError(4294967294, ['ffmpeg', '-v', 'error', '-nostdin', '-y', '-ss', '60', '-i', 'D:/pcfeed-cx247vods/milL_
- erreur cx_milL deploye CalledProcessError(4294967294, ['ffmpeg', '-v', 'error', '-nostdin', '-y', '-ss', '60', '-i', 'D:/pcfeed-cx247vods/milL_
- erreur cx_milL deploye_crf16 CalledProcessError(4294967294, ['ffmpeg', '-v', 'error', '-nostdin', '-y', '-ss', '60', '-i', 'D:/pcfeed-cx247vods/milL_
- erreur cx_VWL3 E_t1_la20 CalledProcessError(4294967294, ['ffmpeg', '-v', 'error', '-nostdin', '-y', '-ss', '60', '-i', 'D:/pcfeed-cx247vods/VWL3h
- erreur cx_VWL3 deploye_crf16 CalledProcessError(4294967294, ['ffmpeg', '-v', 'error', '-nostdin', '-y', '-ss', '60', '-i', 'D:/pcfeed-cx247vods/VWL3h
- erreur cx_VWL3 deploye CalledProcessError(4294967294, ['ffmpeg', '-v', 'error', '-nostdin', '-y', '-ss', '60', '-i', 'D:/pcfeed-cx247vods/VWL3h
- erreur cx_VWL3 D_t1_la20_aq08 CalledProcessError(4294967294, ['ffmpeg', '-v', 'error', '-nostdin', '-y', '-ss', '60', '-i', 'D:/pcfeed-cx247vods/VWL3h
- erreur cx_VWL3 B_t2_la20_aq08 CalledProcessError(4294967294, ['ffmpeg', '-v', 'error', '-nostdin', '-y', '-ss', '60', '-i', 'D:/pcfeed-cx247vods/VWL3h
- erreur cx_VWL3 deploye_crf15 CalledProcessError(4294967294, ['ffmpeg', '-v', 'error', '-nostdin', '-y', '-ss', '60', '-i', 'D:/pcfeed-cx247vods/VWL3h
| condition | neg | neg_p5 | psnr_y | ssim | cambi | kbps | cpu_s | private_mb | ws_mb | seconds | vidéos en hausse NEG | en-têtes identiques | son identique | pire débit 2 s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B_t2_la20_aq08 | +1.54 [+1.35 ; +1.60] | +1.69 [+1.24 ; +1.79] | +1.03 [+0.68 ; +1.31] | +0.44 [+0.35 ; +0.56] | -0.08 [-0.14 ; -0.05] | +8.98 [+2.29 ; +12.44] % | -11.20 [-13.45 ; +3.63] % | -6.59 [-16.50 ; -4.67] % | -3.76 [-11.39 ; -1.20] % | +73.89 [+64.30 ; +252.93] % | 8/8 | 8/8 | 8/8 | 7901 |
| D_t1_la20_aq08 | +1.54 [+1.35 ; +1.60] | +1.71 [+1.29 ; +1.79] | +1.03 [+0.69 ; +1.31] | +0.43 [+0.35 ; +0.56] | -0.08 [-0.14 ; -0.05] | +8.99 [+2.29 ; +12.44] % | -20.04 [-23.39 ; -15.35] % | -12.97 [-22.24 ; -11.44] % | -9.45 [-16.72 ; -7.10] % | +146.60 [+125.33 ; +169.48] % | 8/8 | 8/8 | 8/8 | 7900 |
| E_t1_la20 | +1.25 [+1.13 ; +1.39] | +1.40 [+1.00 ; +1.53] | +0.75 [+0.68 ; +0.96] | +0.52 [+0.47 ; +0.62] | -0.10 [-0.16 ; -0.08] | +11.51 [+8.27 ; +15.87] % | -19.28 [-20.98 ; -17.51] % | -13.41 [-21.88 ; -11.57] % | -9.46 [-15.62 ; -7.20] % | +146.43 [+127.45 ; +162.12] % | 8/8 | 8/8 | 8/8 | 7778 |
| deploye_crf15 | +1.09 [+0.64 ; +1.30] | +1.39 [-0.21 ; +1.52] | +1.15 [+0.76 ; +1.23] | +0.54 [+0.38 ; +0.76] | -0.07 [-0.09 ; -0.02] | +24.34 [+15.18 ; +28.52] % | +4.59 [+1.20 ; +6.48] % | +0.40 [-1.01 ; +1.09] % | -0.03 [-1.48 ; +1.01] % | +6.62 [-3.30 ; +10.33] % | 8/8 | 0/8 | 8/8 | 8433 |
| deploye_crf16 | +0.60 [+0.36 ; +0.69] | +0.77 [-0.24 ; +0.82] | +0.58 [+0.41 ; +0.64] | +0.30 [+0.20 ; +0.40] | -0.04 [-0.05 ; -0.01] | +11.77 [+8.15 ; +14.25] % | +1.24 [-0.43 ; +6.63] % | +0.06 [-1.27 ; +0.48] % | -0.37 [-1.48 ; +0.02] % | +2.93 [-0.41 ; +8.06] % | 8/8 | 0/8 | 8/8 | 7987 |

À débit égal, NEG contre la courbe de la production :
- D_t1_la20_aq08 : +1.01 (de +0.77 à +1.48), 8/8 vidéos dans la courbe
- B_t2_la20_aq08 : +1.01 (de +0.77 à +1.48), 8/8 vidéos dans la courbe
- E_t1_la20 : +0.72 (de +0.48 à +1.07), 8/8 vidéos dans la courbe

## CPU, mémoire et durée sans ka_DVcc

- D_t1_la20_aq08 : cpu_s -21.4 % (-24.3 à -15.3), private_mb -13.2 % (-23.4 à -10.4), seconds +141.0 % (+122.5 à +169.5)
- B_t2_la20_aq08 : cpu_s -11.5 % (-13.5 à +3.9), private_mb -7.1 % (-17.3 à -2.8), seconds +73.6 % (+57.8 à +33726.6)
- E_t1_la20 : cpu_s -18.6 % (-21.0 à -8.5), private_mb -14.1 % (-22.3 à -10.4), seconds +149.7 % (+127.4 à +236.3)

# 009, résultats

**Les huit hypothèses tiennent, sur 10 jeux et 4 modèles de processeur que l'étude ne choisissait pas.** `D_t1_la20_aq08` contre la production :

| N° | Mesure, médiane [intervalle 95 %] | Verdict |
|---|---|---|
| R1 NEG d'au moins +1 | +1,90 [+1,49 ; +2,83], 10/10 en hausse | confirmée |
| R2 CPU plus bas, seul | -12 % [-16 ; -10] | confirmée |
| R3 mémoire plus basse, seul | -12 % [-13 ; -11] | confirmée |
| R4 SPS/PPS identiques | 10/10 | confirmée |
| R5 à débit égal | +1,86 [+0,84 ; +2,88] sur les 8 jeux couverts par la courbe | confirmée |
| S1 machine saturée, débit total | +3,6 % [+2,5 ; +4,6] | confirmée |
| S2 machine saturée, mémoire totale | -10,7 % [-11,9 ; -10,1] | confirmée |
| S3 machine à moitié pleine : plus lent | -4,3 % [-5,8 ; -2,9] de débit | confirmée |

Les 5 % d'images les plus abîmées gagnent 4,5 points [2,1 ; 5,3]. C'est le résultat le plus proche de ce qu'un spectateur peut voir, si on retient le seuil de 2 points de Kah (2021).

À 2 threads (`B_t2_la20_aq08`), même image, et plus aucune perte à moitié pleine (+1,4 %), mais un gain de mémoire deux fois plus faible (-6 %).

À machine saturée, le gain de CPU tombe de 12 % à 3,5 %. La production souffre donc surtout de ses threads quand elle est seule sur la machine ; saturée, elle en perd moins. Cause non établie.

## Écarts au plan

Le débit moyen est proche d'une production déjà au plafond sur plusieurs jeux : l'étalon CRF y bouge peu, et 2 jeux sur 10 sortent de la courbe (pas d'extrapolation). Chaque jeu tourne sur sa propre machine louée : les comparaisons se font à l'intérieur d'un jeu.

## Tableau complet

10 jeux : CSGO, DOTA2, EuroTruckSimulator2, Fallout4, GTAV, Hearthstone, MINECRAFT, RUST, STARCRAFT, WITCHER3. Machines : AMD EPYC 7763 64-Core Processor x2, AMD EPYC 9V45 96-Core Processor x2, AMD EPYC 9V74 80-Core Processor x2, INTEL(R) XEON(R) PLATINUM 8573C x2. ffmpeg version n8.1.4-43-gfc652537fd-20261219 Copyright (c) 2000-2026 

| seul | NEG | NEG p5 | CAMBI | débit % | CPU % | mémoire % | durée % | hausse | en-têtes |
|---|---|---|---|---|---|---|---|---|---|
| D_t1_la20_aq08 | +1.90 [+1.49 ; +2.83] | +4.53 [+2.11 ; +5.32] | -0.02 [-0.07 ; +0.02] | +0.77 [+0.00 ; +6.93] | -12.03 [-15.80 ; -10.45] | -12.43 [-13.09 ; -11.24] | +5.71 [+3.07 ; +7.70] | 10/10 | 10/10 |
| B_t2_la20_aq08 | +1.90 [+1.49 ; +2.83] | +4.56 [+2.08 ; +5.42] | -0.02 [-0.07 ; +0.01] | +0.74 [-0.02 ; +6.90] | -3.63 [-4.72 ; -3.11] | -6.88 [-7.59 ; -5.80] | -1.98 [-2.15 ; +1.39] | 10/10 | 10/10 |
| E_t1_la20 | +1.58 [+1.23 ; +2.42] | +4.07 [+1.80 ; +4.80] | -0.07 [-0.11 ; -0.04] | +2.12 [+0.41 ; +7.57] | -11.61 [-15.32 ; -9.71] | -12.33 [-13.03 ; -11.12] | +7.47 [+4.38 ; +9.55] | 10/10 | 10/10 |
| deploye_crf16 | +0.06 [-0.00 ; +0.34] | +0.14 [-0.05 ; +0.46] | -0.03 [-0.06 ; -0.01] | +2.35 [+0.35 ; +8.16] | +0.69 [-0.08 ; +1.85] | -0.16 [-0.26 ; +0.19] | +0.68 [+0.05 ; +2.02] | 7/10 | 0/10 |
| deploye_crf15 | +0.08 [-0.01 ; +0.58] | +0.05 [-0.15 ; +0.46] | -0.04 [-0.12 ; -0.01] | +4.11 [+0.66 ; +16.17] | +1.23 [-0.23 ; +2.85] | +0.22 [-0.01 ; +0.73] | +1.17 [-0.15 ; +3.21] | 7/10 | 0/10 |

À débit égal (NEG contre la courbe de la production, sans extrapolation) :
- D_t1_la20_aq08 : +1.86 [+0.84 ; +2.88], 8/10 jeux dans la courbe
- B_t2_la20_aq08 : +1.94 [+0.83 ; +2.84], 7/10 jeux dans la courbe
- E_t1_la20 : +1.45 [+1.03 ; +2.40], 10/10 jeux dans la courbe

| échelle, encodages par processeur | condition | débit total % | mémoire totale % | CPU % |
|---|---|---|---|---|
| 0.5 | D_t1_la20_aq08 | -4.30 [-5.78 ; -2.85] | -11.55 [-12.34 ; -10.77] | -10.18 [-14.35 ; -9.38] |
| 0.5 | B_t2_la20_aq08 | +1.43 [+0.08 ; +2.21] | -5.97 [-6.66 ; -5.41] | -4.12 [-4.77 ; -2.66] |
| 1.0 | D_t1_la20_aq08 | +3.96 [+2.67 ; +5.09] | -11.13 [-12.19 ; -10.90] | -4.17 [-5.07 ; -2.82] |
| 1.0 | B_t2_la20_aq08 | +2.89 [+1.70 ; +3.34] | -5.67 [-6.75 ; -5.27] | -2.79 [-3.30 ; -1.75] |
| 2.0 | D_t1_la20_aq08 | +3.61 [+2.51 ; +4.61] | -10.68 [-11.87 ; -10.06] | -3.48 [-4.70 ; -2.60] |
| 2.0 | B_t2_la20_aq08 | +2.04 [+1.13 ; +2.82] | -5.30 [-6.35 ; -4.68] | -1.93 [-2.84 ; -1.12] |

4 jeux : CSGO, GTAV, RUST, WITCHER3. Écarts à D, médianes ; NEG par jeu entre crochets.

| changement | NEG | par jeu | NEG p5 | SSIM x1000 | CAMBI | débit % | CPU % | mémoire % | en-têtes |
|---|---|---|---|---|---|---|---|---|---|
| aq05 | +0.73 | [+0.43 ; +0.67 ; +0.79 ; +0.80] | +0.51 | -0.86 | +0.039 | -0.0 | -0.6 | -0.2 | 4/4 |
| aq06 | +0.51 | [+0.32 ; +0.47 ; +0.56 ; +0.57] | +0.42 | -0.54 | +0.029 | -0.0 | -0.7 | +0.1 | 4/4 |
| subme7 | +0.36 | [+0.08 ; +0.36 ; +0.37 ; +0.41] | +0.55 | -0.52 | -0.245 | -0.0 | +6.6 | +0.1 | 4/4 |
| psy04 | +0.29 | [+0.29 ; +0.30 ; +0.18 ; +0.29] | +0.41 | +0.68 | +0.179 | -0.0 | +0.0 | -0.2 | 4/4 |
| aq07 | +0.27 | [+0.16 ; +0.25 ; +0.29 ; +0.29] | +0.12 | -0.24 | +0.009 | -0.0 | -0.3 | +0.1 | 4/4 |
| psy07 | +0.16 | [+0.18 ; +0.17 ; +0.09 ; +0.16] | +0.14 | +0.38 | +0.050 | -0.0 | -0.0 | -0.0 | 4/4 |
| no_decimate | +0.14 | [+0.14 ; +0.14 ; +0.12 ; +0.17] | +0.06 | +0.11 | -0.018 | -0.0 | -0.2 | +0.0 | 4/4 |
| la25 | +0.07 | [+0.07 ; +0.07 ; +0.05 ; +0.10] | -0.20 | +0.04 | -0.006 | -0.0 | -0.2 | +8.3 | 4/4 |
| ba2 | +0.00 | [+0.00 ; -0.00 ; +0.05 ; +0.00] | -0.55 | +0.09 | -0.010 | -0.1 | +6.3 | -0.1 | 4/4 |
| no_chroma_me | +0.00 | [+0.00 ; -0.00 ; -0.00 ; +0.00] | -0.11 | +0.01 | -0.002 | -0.0 | -2.0 | -0.1 | 4/4 |
| ip12 | -0.00 | [-0.00 ; +0.01 ; +0.00 ; -0.03] | -0.00 | +0.06 | +0.009 | -0.0 | -0.1 | +0.0 | 4/4 |
| aq2_08 | -0.00 | [-0.22 ; -0.16 ; +0.15 ; +0.15] | -0.43 | +0.12 | +0.009 | -0.0 | -1.0 | +0.1 | 4/4 |
| qc65 | -0.12 | [-0.15 ; -0.23 ; -0.10 ; -0.09] | -0.32 | -0.16 | -0.003 | -0.0 | -0.3 | +0.0 | 4/4 |
| part_p8i8 | -0.13 | [-0.11 ; -0.26 ; -0.15 ; -0.09] | -0.35 | -0.17 | -0.012 | -0.0 | -9.8 | -0.2 | 4/4 |
| prod | -3.00 | [-2.92 ; -3.09 ; -2.56 ; -3.80] | -5.23 | -1.49 | +0.009 | +0.1 | +14.6 | +13.3 | 4/4 |

## Lecture (exploratoire, ne prouve rien)

- **`aq05` et `aq06` ne sont pas retenus.** Ils gagnent au VMAF NEG mais perdent en SSIM et en CAMBI sur la médiane. Baisser l'AQ retire des bits aux zones plates et sombres, que ce score pèse peu : un gain sur une seule mesure ne suffit pas.
- **`no_decimate`** s'améliore sur toutes les mesures, un peu, sans coût.
- **`part_p8i8`** coûte 0,13 point et rend 10 % de CPU.
- **`subme7`** gagne en NEG et en CAMBI, perd en SSIM, coûte 6,6 % de CPU : `part_p8i8` peut le payer.
- **`no_chroma_me`** paraît gratuit, mais NEG et SSIM sont lus ici comme des mesures de luminance : une perte de couleur passerait inaperçue. Écarté tant que la couleur n'est pas mesurée.
- Une seule exécution par jeu : les écarts de CPU sous 1 % ne veulent rien dire.

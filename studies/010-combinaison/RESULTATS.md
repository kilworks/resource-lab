# 010, résultats

**D reste en production.** Deux hypothèses sur quatre sont rejetées : les gains vus à l'affinage (008) ne se retrouvent pas sur des jeux neufs.

- **F** rend 6,3 % de CPU (H1 confirmée) mais perd 0,06 point de NEG, pour une tolérance fixée d'avance à 0,05. Refusé : le seuil ne bouge pas après la mesure. C'est le meilleur candidat si le CPU devient le facteur limitant, la perte étant très loin du seuil visible.
- **G** gagne 0,05 point au lieu des 0,15 annoncés, et perd en SSIM. Refusé.
- **H** remplit les conditions de la règle, qui sont nécessaires et non suffisantes. Non déployé : 0,10 point ne se voit pas, et il vient surtout de `psy-rd`, une option visuelle que NEG et SSIM pénalisent par construction. À trancher par un test en aveugle (chapitre 11).

Ce que l'étude apprend : autour de D, ces options n'apportent plus rien de visible à coût égal. Le gros du gain vient de l'anticipation, du treillis et des threads, déjà déployés.

## Sortie de l'analyse

6 jeux : DOTA2, EuroTruckSimulator2, Fallout4, Hearthstone, MINECRAFT, STARCRAFT. Écarts à D, médianes.

| condition | NEG | par jeu | NEG p5 | SSIM x1000 | CAMBI | débit % | CPU % | mémoire % | en-têtes |
|---|---|---|---|---|---|---|---|---|---|
| prod | -1.42 | -1.29 ; -1.55 ; -1.98 ; -1.25 ; -3.26 ; -1.21 | -1.72 | -0.37 | +0.004 | -0.7 | +14.0 | +12.7 | identiques |
| F | -0.06 | -0.06 ; -0.06 ; -0.17 ; +0.09 ; -0.43 ; +0.04 | +0.01 | -0.05 | -0.007 | +0.2 | -6.3 | -0.0 | identiques |
| G | +0.05 | +0.03 ; -0.05 ; +0.03 ; +0.10 ; +0.17 ; +0.07 | +0.16 | -0.28 | -0.057 | +0.2 | -0.2 | +0.2 | identiques |
| H | +0.10 | +0.09 ; +0.11 ; +0.19 ; +0.10 ; +0.46 ; +0.08 | +0.26 | +0.01 | -0.041 | +0.1 | +0.3 | -0.0 | identiques |

- H1 : confirmée
- H2 : rejetée
- H3 : rejetée
- H4 : confirmée
- décision F : non, à cause de NEG
- décision G : non, à cause de SSIM
- décision H : remplace D

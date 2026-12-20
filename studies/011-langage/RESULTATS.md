# 011, résultats partiels : un jeu sur deux

WITCHER3 n'a pas tourné : GitHub a refusé la série, quota privé du compte atteint. Les verdicts ci-dessous valent pour CSGO seul et restent à répliquer.

| Hypothèse | Mesure | Verdict sur CSGO |
|---|---|---|
| H1 au moins 50 % du temps en assembleur | 63 à 64 % | tient |
| H2 sans assembleur : CPU au moins triplé | x4,68 | tient |
| H2 flux identique | différent | **réfutée** |
| H2 mémoire à 2 % près | -2,5 % | **réfutée**, de peu |
| H3 aucune fonction C au-dessus de 15 % | la plus lourde fait 8 % | tient |
| C1 couleur | Cb +0,69 dB, Cr +0,49 dB | tient |

## Réponse à la question

- **Réécrire x264 en assembleur** : c'est déjà fait pour 64 % du temps. Sur les 35 % restés en C, rendre gratuite la fonction la plus lourde (`me_search_ref`) rapporterait 8 % au mieux.
- **Réécrire en Rust** : aucun gain à attendre du langage seul. `rav1d`, portage Rust du décodeur `dav1d`, est environ 5 % plus lent que l'original en C selon ses auteurs (memorysafety.org, « rav1d AV1 Decoder Performance Bounty »). C'est un décodeur, pas un encodeur : indice, pas preuve.
- **Mémoire** : couper l'assembleur ne la change que de 2,5 %. Elle dépend du nombre d'images retenues (étude 003), donc des réglages.
- À comparer : le réglage D rend 12 à 20 % de CPU et environ 13 % de mémoire sans une ligne de x264 modifiée.

Le document AVX2 de x264 (liste x264-devel, avril 2013) situe la borne dans le même ordre : environ la moitié du temps hors SIMD, et 33 % de vitesse au plus si toutes les fonctions SIMD doublaient.

`chroma-me=0` rend 1,3 % de CPU pour 0,03 à 0,04 dB de couleur. Non retenu.

## Corrections

- Les fonctions CABAC en `_asm` étaient comptées comme du C par `remote.py`. `show.py` les reclasse (0,9 à 1 point), parmi les 15 fonctions C enregistrées seulement.
- La cause du flux différent sans assembleur n'est pas établie.

## Sortie

## CSGO, AMD EPYC 9V45 96-Core Processor

- prod : assembleur 63.4 %, C 34.8 %, hors x264 1.8 % ; C le plus lourd : `x264_8_me_search_ref` 8.2, `refine_subpel` 6.4, `slicetype_mb_cost` 2.3, `x264_8_macroblock_cache_load_progressive` 1.6, `macroblock_size_cabac` 1.4, `x264_8_macroblock_analyse` 1.1
- D : assembleur 64.0 %, C 35.1 %, hors x264 0.4 % ; C le plus lourd : `x264_8_me_search_ref` 7.9, `refine_subpel` 6.8, `slicetype_mb_cost` 1.7, `x264_8_macroblock_cache_load_progressive` 1.5, `macroblock_size_cabac` 1.3, `x264_8_macroblock_analyse` 1.0
- sans assembleur : CPU x4.68, mémoire -2.5 %, flux DIFFÉRENT
- D contre prod : Cb +0.69 dB, Cr +0.49 dB, Y +0.65 dB, NEG +2.92, CPU -12.4 %
- no_chroma_me contre D : Cb -0.03 dB, Cr -0.04 dB, Y +0.01 dB, NEG +0.00, CPU -1.3 %

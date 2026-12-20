# 011, résultats complets : deux jeux sur deux (`CSGO` et `WITCHER3`)

Répliqué sur `WITCHER3` le 20/12/2026 sur `ibx-w5` (AMD EPYC, Linux), levant la réserve partielle due au quota GitHub. Tous les verdicts de `CSGO` se confirment à l'identique sur `WITCHER3`.

| Hypothèse | `CSGO` | `WITCHER3` | Verdict (2/2) |
|---|---|---|---|
| H1 au moins 50 % du temps en assembleur | 63,4 à 64,0 % | 64,2 à 65,9 % | **confirmée** |
| H2 sans assembleur : CPU au moins triplé | x4,68 | x4,63 | **confirmée** |
| H2 sans assembleur : flux identique | différent | différent | **réfutée** |
| H2 sans assembleur : mémoire à +-2 % | -2,5 % | -2,9 % | **réfutée**, de peu |
| H3 aucune fonction C au-dessus de 15 % | 7,9 à 8,2 % (`me_search_ref`) | 7,4 à 9,0 % (`me_search_ref`) | **confirmée** |
| C1 couleur (D contre prod) | Cb +0,69 dB, Cr +0,49 dB | Cb +0,43 dB, Cr +0,33 dB | **confirmée** |

## Réponse à la question

- **Réécrire x264 en assembleur** : c'est déjà fait pour 63 à 66 % du temps. Sur les 33 à 35 % restés en C, rendre gratuite la fonction la plus lourde (`x264_8_me_search_ref`) rapporterait 7 à 9 % au mieux.
- **Réécrire en Rust** : aucun gain à attendre du langage seul (`rav1d`, portage Rust de `dav1d`, est environ 5 % plus lent que le C selon ses auteurs).
- **Mémoire** : couper l'assembleur ne la change que de 2,5 à 2,9 %. Elle dépend de la durée de vie des tampons d'images (études 003, 014 et 016), pas du langage.
- `chroma-me=0` rend 1,3 % (`CSGO`) à 2,1 % (`WITCHER3`) de CPU pour 0,03 à 0,04 dB de couleur perdus. Non retenu.

## Corrections

- Les fonctions CABAC en `_asm` étaient comptées comme du C par `remote.py`. `show.py` les reclasse (0,9 à 1 point), parmi les 15 fonctions C enregistrées seulement.
- La cause du flux différent sans assembleur n'est pas établie (flottants ou arrondis d'estimation de mouvement).

## Sortie (`show.py`)

### CSGO, AMD EPYC 9V45 96-Core Processor

- prod : assembleur 63,4 %, C 34,8 %, hors x264 1,8 % ; C le plus lourd : `x264_8_me_search_ref` 8,2, `refine_subpel` 6,4, `slicetype_mb_cost` 2,3, `x264_8_macroblock_cache_load_progressive` 1,6, `macroblock_size_cabac` 1,4, `x264_8_macroblock_analyse` 1,1
- D : assembleur 64,0 %, C 35,1 %, hors x264 0,4 % ; C le plus lourd : `x264_8_me_search_ref` 7,9, `refine_subpel` 6,8, `slicetype_mb_cost` 1,7, `x264_8_macroblock_cache_load_progressive` 1,5, `macroblock_size_cabac` 1,3, `x264_8_macroblock_analyse` 1,0
- sans assembleur : CPU x4,68, mémoire -2,5 %, flux DIFFÉRENT
- D contre prod : Cb +0,69 dB, Cr +0,49 dB, Y +0,65 dB, NEG +2,92, CPU -12,4 %
- `no_chroma_me` contre D : Cb -0,03 dB, Cr -0,04 dB, Y +0,01 dB, NEG +0,00, CPU -1,3 %

### WITCHER3, AMD EPYC

- prod : assembleur 64,2 %, C 33,2 %, hors x264 2,4 % ; C le plus lourd : `x264_8_me_search_ref` 9,0, `refine_subpel` 6,1, `slicetype_mb_cost` 1,4, `x264_8_macroblock_cache_load_progressive` 1,4, `macroblock_size_cabac` 1,3, `mb_analyse_intra` 1,0
- D : assembleur 65,9 %, C 33,5 %, hors x264 0,4 % ; C le plus lourd : `x264_8_me_search_ref` 7,4, `refine_subpel` 6,0, `slicetype_mb_cost` 1,4, `x264_8_macroblock_cache_load_progressive` 1,2, `macroblock_size_cabac` 1,2, `mb_analyse_intra` 1,1
- sans assembleur : CPU x4,63, mémoire -2,9 %, flux DIFFÉRENT
- D contre prod : Cb +0,43 dB, Cr +0,33 dB, Y +0,22 dB, NEG +3,75, CPU -6,4 %
- `no_chroma_me` contre D : Cb -0,04 dB, Cr -0,04 dB, Y +0,00 dB, NEG +0,01, CPU -2,1 %

# 006, confirmation : mieux, avec moins

Écrit le 20/12/2026 avant toute mesure de ce corpus. Les réglages viennent des études exploratoires 004 et 005 ; aucune des 11 vidéos n'y figure.

Question : le réglage `D_t1_la20_aq08` (1 thread, anticipation de 20 images, trellis 1, recherche en losange, force AQ 0,8) donne-t-il une meilleure image que la production, avec moins de CPU et moins de mémoire, dans la chaîne complète (lecture, décodage, mise à l'échelle, marque, audio) ?

Candidat principal : `D_t1_la20_aq08` contre `deploye`. Secondaires : `B_t2_la20_aq08` (2 threads), `E_t1_la20` (force AQ inchangée). `deploye_crf16` et `deploye_crf15` servent d'étalon débit/qualité.

Chaque hypothèse porte sur la médiane des écarts par vidéo, intervalle à 95 % par bootstrap sur les vidéos.

| N° | Hypothèse | Réfutée si |
|---|---|---|
| H1 | VMAF NEG moyen augmente d'au moins 1 point | médiane sous 1, ou plus d'une vidéo en baisse |
| H2 | le temps CPU baisse | borne haute de l'intervalle au-dessus de 0 |
| H3 | la mémoire engagée baisse | borne haute au-dessus de 0 |
| H4 | SPS/PPS identiques à la production sur toutes les vidéos | une empreinte diffère |
| H5 | son identique au bit près, même nombre d'images | une différence |
| H6 | pas plus de bandes dans les dégradés (CAMBI) | médiane de l'écart au-dessus de +0,1 |
| H7 | le gain n'est pas seulement du débit en plus : à débit égal, NEG reste supérieur | médiane nulle ou négative sur la courbe de la production |

Le pire débit sur 2 s doit rester sous 8000 kb/s, la limite publiée par Kick.

Limites connues d'avance : VMAF est un modèle, pas un spectateur. La littérature place la différence visible entre 2 et 6 points (Amirpour 2022) ou à 2 (Kah 2021) : un gain de 1 à 2 points peut rester invisible à l'œil. Seul un test en aveugle tranchera.

Durée : `seconds` est rapporté mais ne décide rien ici, un encodage à 1 thread seul est forcément plus lent. C'est l'étude 007 qui en juge.

Transparence : avant la publication de ce texte, un essai du banc a mesuré deux vidéos du corpus (cx_iyq9 et na_KbhS) avec `deploye` et le candidat. Les critères étaient déjà écrits et n'ont pas bougé. Les mesures seront refaites.

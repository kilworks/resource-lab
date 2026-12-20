# 015, combien de threads et combien d'encodages à la fois sur la machine louée ?

Écrit le 20/12 avant toute mesure. Question ouverte n° 2 du dossier.

En production, la machine louée (4 processeurs, 8 Go) encode une pièce à la fois au réglage D **sans nombre de threads imposé**, ni au décodeur ni à x264. x264 en choisit alors 6. Aucune étude n'a mesuré cette combinaison. Les réglages de qualité sont ceux de la production, pris dans `regop.KICK`, sans le logo.

**Partie 1, un encodage seul.** Quatre extraits réels (20 premières secondes ; 1080p60 H.264, 1080p30 H.264, 1080p60 AV1, 720p60 H.264). Six conditions, notées décodeur/x264 : `auto/auto` (production), `1/auto`, `1/4`, `1/3`, `1/2`, `1/1`. Trois répétitions, ordre tiré au sort dans chaque bloc. Mesures : durée, temps processeur, mémoire résidente, temps volé, et une fois par flux VMAF NEG contre l'image reçue par l'encodeur.

**Partie 2, la machine.** Vidéo produite par seconde avec 1 x `auto/auto`, 2 x `auto/auto`, 2 x `1/2`, 4 x `1/1`, sur deux extraits (`na_Ns5v`, `cx_ZVFS`), deux répétitions.

- **H1** `1/1` prend au moins 20 % de mémoire en moins que `auto/auto` sur les quatre extraits.
- **H2** `1/1` prend au moins 5 % de temps processeur en moins sur les quatre extraits.
- **H3** `1/1` ne perd pas plus de 0,05 point de VMAF NEG sur chacun des quatre extraits.
- **H4** Un encodage seul dure au moins deux fois plus longtemps en `1/1`.
- **H5** 4 x `1/1` produit au moins 5 % de vidéo de plus par seconde que 1 x `auto/auto` (médiane).

**Décision, fixée d'avance.** On impose des threads en production si une condition reste à 5 % de la durée médiane de `auto/auto`, perd au plus 0,05 point de NEG, et rend au moins 5 % de processeur ou 10 % de mémoire. On propose plusieurs encodages à la fois seulement si H5 tient.

Limites : une seule machine, partagée par l'hébergeur ; les durées se lisent avec le temps volé relevé à chaque mesure. Quatre extraits déjà vus par les études 004 à 006 : le choix porte ici sur les threads, pas sur les réglages d'image.

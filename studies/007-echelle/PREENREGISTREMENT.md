# 007, passage à l'échelle

Écrit le 20/12/2026 avant toute mesure.

Question : un encodage à 1 thread dure plus longtemps. À machine pleine, rend-il quand même plus de vidéo par seconde avec moins de mémoire ?

1, 2, 4, 8 puis 12 encodages complets en même temps, sur les 12 processeurs logiques que la production utilise (12 encodages à la fois). 3 répétitions, ordre aléatoire.

Mesures : secondes de vidéo produites par seconde réelle, mémoire engagée totale, mémoire par unité de débit, CPU.

| N° | Hypothèse, à 12 encodages | Réfutée si |
|---|---|---|
| H1 | `D_t1_la20_aq08` ne produit pas moins de vidéo par seconde que `deploye` | médiane des rapports sous 0,97 |
| H2 | il engage moins de mémoire au total | rapport de 1 ou plus |
| H3 | en dessous de la saturation (1 à 4 encodages), il est plus lent et sa mémoire par unité de débit est plus élevée | le contraire |

H3 est le prix attendu : s'il se confirme, le réglage ne vaut que pour une machine pleine, et il faut le dire.

Limite : chaque lot se termine avec l'encodage le plus long, donc la fin du lot n'est pas saturée. L'effet touche toutes les conditions.

## Reportée, 20/12

Non exécutée : la production a repris le PC. La question a reçu une réponse sur machine louée (étude 009, S1 à S3). À refaire ici sur 12 processeurs quand le PC sera libre.

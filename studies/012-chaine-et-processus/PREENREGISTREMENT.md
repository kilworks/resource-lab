# 012, la mémoire hors x264, et un seul processus au lieu de plusieurs

Écrit le 20/12 avant la série. Chapitres 4 et 6. Mesure : mémoire privée de pointe (`peak_pagefile`), 600 images de chacun des extraits réels de l'étude 001 (H.264, AV1, VP9, 1080p60), 3 répétitions, ordre tiré au sort, processeurs 8 à 11.

- **P1** Au-delà de 2 threads, chaque thread de décodage ajoute une quantité fixe : la droite tracée entre 2 et 4 threads prédit 8 threads à 10 % près, pour chaque codec.
- **P2** Les parts s'additionnent : chaîne sans encodeur + part de x264 mesurée seule sur une source synthétique 720p prédit la chaîne complète à 10 % près.
- **P3** Quatre encodages dans un seul processus prennent au moins 5 % de mémoire de moins que quatre processus. Réfutée en dessous.
- **P4** À deux encodages, le gain par encodage ajouté est le même qu'à quatre, à 5 Mio près (la part économisée est une part fixe par processus).

Non mesuré : CPU et durée, le PC travaille pendant la série. Le son est laissé de côté (moins de 1 % attendu, non vérifié).

Précision ajoutée avant la série : l'extrait AV1 ne compte que 326 images, il est lu en entier. La pointe est atteinte dès que l'anticipation (20 images) et les références sont pleines. Un essai à blanc de 5 mesures a précédé, sur AV1 surtout ; ses valeurs ne sont pas dans les données.

# 012, résultats

**Trois hypothèses sur quatre tiennent.** 108 mesures, aucune erreur, étendue de 3 Mio au plus.

- **P1 rejetée.** La droite prédit 8 threads de décodage en H.264 (-6 %) et en VP9 (0 %), pas en AV1 (+24 %) : entre 2 et 4 threads, sa mémoire ne bouge presque pas. Le modèle par thread ne vaut donc pas pour tous les décodeurs. Cause non établie.
- **P2 confirmée.** Les parts s'additionnent à 5 % près, toujours en surestimant (2 à 5 %). Au réglage D, x264 pèse environ 120 Mio sur 160 à 176. Le reste tient au décodeur et à la part fixe de ffmpeg.
- **P3 confirmée.** Quatre encodages dans un seul processus : 8 à 9 % de mémoire en moins.
- **P4 confirmée.** Le gain est de 19 Mio par encodage ajouté, à deux comme à quatre.

## Ce que cela change pour la production

Rien n'est appliqué. Réunir les encodages rendrait 19 Mio chacun, mais :

- une erreur sur une vidéo peut arrêter tous les encodages du processus ;
- les pièces ne démarrent pas au même moment, et un processus ffmpeg reçoit toutes ses entrées au lancement.

Passer le décodeur de 2 à 1 thread, déjà fait le 20/12, rend selon ces mesures 8 Mio en H.264, 20 en VP9 et 32 en AV1 sans ces risques.

## Sortie de l'analyse

108 mesures, 0 erreurs. Médianes en Mio, (étendue).

| extrait | dec1 | dec2 | dec4 | dec8 | chaine | complet | synth | synth_x264 | proc2 | un2 | proc4 | un4 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| av1 | 55 (0) | 87 (0) | 88 (0) | 110 (3) | 60 (0) | 176 (0) | 24 (0) | 144 (0) | 352 (0) | 333 (1) | 704 (0) | 647 (1) |
| h264 | 46 (0) | 54 (0) | 68 (3) | 90 (0) | 55 (0) | 167 (0) | 24 (0) | 144 (0) | 333 (0) | 314 (0) | 666 (0) | 608 (0) |
| vp9 | 39 (0) | 59 (0) | 83 (0) | 131 (0) | 49 (0) | 160 (0) | 24 (0) | 144 (0) | 320 (0) | 301 (0) | 641 (0) | 582 (0) |

| extrait | P1 dec8 prédit | écart | P2 complet prédit | écart | P3 gain à 4 | P4 Mio par encodage ajouté, à 2 et à 4 |
|---|---|---|---|---|---|---|
| av1 | 89 | +23.9 % | 180 | -2.2 % | 8.1 % | 19.2 ; 19.0 |
| h264 | 96 | -6.2 % | 175 | -4.7 % | 8.6 % | 19.2 ; 19.2 |
| vp9 | 131 | -0.1 % | 168 | -4.9 % | 9.1 % | 19.3 ; 19.5 |

- P1 : rejetée (2/3 extraits)
- P2 : confirmée (3/3 extraits)
- P3 : confirmée (3/3 extraits)
- P4 : confirmée (3/3 extraits)

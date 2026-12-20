# Étude 001 : encodage de production, mémoire et qualité

Écrit avant la série de confirmation, après un pilote d'une mesure par condition (h264 seul). Graine 20261221, 5 répétitions, 4 blocs (h264, av1, vp9 seuls, puis trois h264 simultanés), 4 processeurs logiques, priorité basse.

- `deploye` (témoin) : décodeur 2 threads, filtres 1, x264 4, en production depuis le 20/12.
- `defaut24` : ce que ffmpeg et x264 choisissent seuls (16, 24, 22).
- `dec1` : décodeur 1 thread. `dec1_sync0` : de plus, anticipation synchrone 0.

Hypothèses :

1. `dec1_sync0` engage au moins 10 % de mémoire de moins que `deploye` sur chaque bloc. Réfutée si un bloc est sous 10 %.
2. `dec1` et `dec1_sync0` donnent les mêmes empreintes vidéo et audio que `deploye`. Réfutée à la première différence.
3. `deploye` n'est pas inférieur à `defaut24` : perte de VMAF d'au plus 0,5 en moyenne et 1 au premier centile, sur chaque codec.
4. Coût attendu de `dec1_sync0` : durée plus longue pour un encodage seul, écart réduit à trois. Pas de seuil, mesure descriptive.

Instrument : `check_vmaf.py` (référence contre elle-même, décalage d'une image, CRF 23 et 35). Une référence identique donne 97,5 à 97,8 et non 100 avec ce modèle VMAF.

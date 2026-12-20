# 014, comprimer les images en attente paierait-il ?

Écrit le 20/12 avant toute mesure. Chapitre 7, seconde moitié.

Au réglage D, x264 garde 20 images d'anticipation. D'après son source (étude 003), chacune occupe 3,25 Mio en 720p : 1,58 de pixels en taille réelle, 1,24 de versions réduites et 0,43 d'annexes. L'anticipation travaille sur les versions réduites ; les pixels en taille réelle attendent leur tour. On pourrait les comprimer sans perte à l'entrée et les rétablir juste avant l'encodage : même flux, moins de mémoire, un peu de calcul.

Avant de modifier x264, on borne le gain. Trois extraits de 5 s en 720p60, quatre codecs sans perte de ffmpeg sur un thread, trois répétitions, sur la VM InstaBox. Coût = temps processeur pour comprimer et rétablir, lecture et écriture nulles déduites, rapporté au temps processeur de x264 au réglage D sur les mêmes images. Gain de mémoire calculé : 20 × (1,58 - 1,32 / taux), rapporté aux 168 Mio de la chaîne (milieu des valeurs de l'étude 012).

- **H1** Au moins un codec rend 10 % de la mémoire de la chaîne sur les trois extraits (il faut un taux d'environ 1,8).
- **H2** Au moins un codec coûte 5 % du CPU de x264 ou moins sur les trois extraits.
- **Décision** On écrit un prototype dans x264 seulement si un même codec satisfait H1 et H2. Pronostic : aucun.

Limites : le gain est un calcul, pas une mesure ; le calcul de l'AQ lit les pixels à l'entrée, avant l'attente ; un codec écrit pour cet usage pourrait coûter moins que ceux de ffmpeg.

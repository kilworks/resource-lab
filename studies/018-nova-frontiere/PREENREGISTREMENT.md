# 018, frontière `x264-nova` : qualité perceptuelle multi-métriques, CPU, mémoire et passage à l'échelle

Écrit le 20/12/2026 avant toute mesure de confirmation. Synthèse confirmatoire de l'architecture `x264-nova` (études 016 et 017) contre le réglage D (études 006 et 009) et l'ancien réglage de production (`prod_old`).

## Architecture testée

`x264-nova` v4.2 (compilé dans `/home/kil/x264-lab/x264-nova/x264` à partir de `nova/nova.h` et `nova/build_nova.py`) réunit trois briques orthogonales, toutes compatibles octet pour octet avec les en-têtes SPS/PPS de production :

1. **`X264_NOVA_SLIM` (étude 016)** : compression SIMD sans perte des plans pleine résolution en attente (`P2_16` pour `SLIM=3`, `BP16` 9 largeurs pour `SLIM=4`) + cache LRU des plans demi-pixellaires `lowres[1..3]` + annexes réduites. Identique au bit près à x264 standard.
2. **`X264_NOVA_DUP=1` v2 (correctif d'ordre de codage issu de l'étude 017)** : détection AVX2 sur 128 bits des images exactement dupliquées (sources 30 -> 60 i/s) et chemin rapide par tranche activé uniquement lorsque la référence reconstruite `t-1` est présente dans `h->fref[0]`.
3. **`X264_NOVA_QPADAPT=1`** : adaptation par tranche sur les seules images fortement contraintes par le VBV (`i_global_qp >= 25`) : `deblock=-1:-1` et `psy-rd=0.5:0.0` (avec mise à jour et restauration de `h->mb.i_psy_rd`), sans toucher au PPS (`b_deblocking_filter_control=1` et `chroma-qp-offset=-2` fixés à l'ouverture). Sur les images aisées (`QP < 25`), les paramètres restent identiques au réglage D.

Trois points de la frontière `NOVA` sont confrontés à `prod_old` et `D_stock` :

- **`NOVA-20`** : réglage D + `SLIM=3` + `DUP=1` + `QPADAPT=1` (`rc-lookahead=20`, point d'économie mémoire maximale).
- **`NOVA-40`** : réglage D + `SLIM=3` + `DUP=1` + `QPADAPT=1` + `rc-lookahead=40` (point d'équilibre qualité / mémoire).
- **`NOVA-60`** : réglage D + `SLIM=4` + `DUP=1` + `QPADAPT=1` + `rc-lookahead=60` (point qualité maximale sur les 5 % d'images les plus abîmées).

## Protocole

**Témoins de mesure** en début de séance : copie sans perte (VMAF NEG >= 97,0 ; SSIMULACRA2 >= 99,5 ; XPSNR Y = inf) et décalage d'une image (chute >= 15 points en VMAF NEG ; SSIMULACRA2 < 0 ; XPSNR Y < 50 dB).

**Partie 1 : frontière qualité / CPU / mémoire.** Huit extraits 720p60 de 8 s complets (480 images, 4 groupes d'images complets) :

- 4 jeux Twitch Xiph exigeants : `WITCHER3`, `CSGO`, `DOTA2`, `RUST` ;
- 4 extraits réels de production : `cx_ZVFS` (1080p60), `na_IpEW` (1080p60), `na_Ns5v` (1080p30 -> 60), `ka_DVcc` (720p60).

Cinq conditions (`prod_old`, `D_stock`, `NOVA-20`, `NOVA-40`, `NOVA-60`), 3 répétitions par blocs tirés au sort (`120` encodages). Mesures : temps CPU (`user + sys`), mémoire résidente maximale (`MaxRSS`), débit moyen, pire fenêtre de 2 s (calculée sur les tailles d'unités d'accès H.264 par pas de 120 images), empreinte SPS/PPS, VMAF NEG, VMAF NEG p5, SSIMULACRA2 (pas 4, soit 120 images par extrait), SSIMULACRA2 p5, XPSNR Y, CAMBI. Pour l'évaluation à débit égal, `D_stock` est également encodé à `CRF 16` et `CRF 15` une fois par extrait (interpolation linéaire sans extrapolation).

**Partie 2 : passage à l'échelle parallèle (`N = 1, 2, 4` encodages simultanés).** Deux extraits (`WITCHER3` 60 i/s contraint VBV, `na_Ns5v` 30 -> 60 i/s réel), trois configurations (`D_stock`, `NOVA-20`, `NOVA-40`), `N` processus indépendants lancés ensemble, 2 répétitions par blocs tirés au sort. Mesures : débit agrégé (secondes de vidéo produites par seconde murale) et somme des `MaxRSS` des `N` processus.

## Hypothèses (réfutables)

- **H1 (Contraintes de production)** : `NOVA-20`, `NOVA-40` et `NOVA-60` conservent des en-têtes SPS/PPS identiques octet pour octet à `prod_old` et `D_stock` sur 8 extraits sur 8, et une pire fenêtre de 2 s strictement inférieure à 8000 kb/s sur 8 extraits sur 8.
- **H2 (`NOVA-20` domine D en mémoire sans perte)** : `NOVA-20` réduit `MaxRSS` d'au moins 30 % en médiane contre `D_stock` (8/8 extraits), sans perte médiane en VMAF NEG, SSIMULACRA2 ni XPSNR Y (chaque écart médian >= -0,02), et réduit le CPU d'au moins 15 % sur le flux 30 -> 60 i/s `na_Ns5v`.
- **H3 (`NOVA-40` dépasse la frontière de D)** : contre `D_stock`, `NOVA-40` obtient simultanément : (a) une médiane VMAF NEG >= +0,10 sur les 8 extraits, (b) sur les deux jeux contraints VBV (`WITCHER3`, `CSGO`), un gain >= +0,50 en VMAF NEG p5 et >= +2,0 points en SSIMULACRA2 p5, (c) une mémoire `MaxRSS` médiane strictement inférieure à `D_stock` (<= -4 % malgré le doublement de l'anticipation), et (d) un gain positif de VMAF NEG à débit égal sur les extraits dans la courbe RD.
- **H4 (`NOVA-60` maximise les pires 5 % sous la moitié de la mémoire de `la=60` standard)** : sur `WITCHER3` et `CSGO`, `NOVA-60` gagne >= +3,5 points de SSIMULACRA2 p5 contre `D_stock` (et >= +8,0 points contre `prod_old` sur `WITCHER3`), tout en restant <= 135 Mio de `MaxRSS` sur 8 extraits sur 8.
- **H5 (Passage à l'échelle à `N = 4`)** : à 4 encodages simultanés, `4 x NOVA-20` réduit la mémoire totale d'au moins 30 % contre `4 x D_stock` pour un débit agrégé dans +-5 % (et supérieur sur `na_Ns5v`), et `4 x NOVA-40` consomme moins de mémoire totale que `4 x D_stock`.

## Décision fixée d'avance

La nouvelle frontière `NOVA` (`NOVA-20` pour la densité mémoire maximale, `NOVA-40` comme nouveau réglage équilibré, `NOVA-60` pour la qualité p5 maximale) est établie si H1, H2, H3 et H5 tiennent toutes.

Limites : encodage mesuré sur x264 seul (entrée y4m préparée), sous Linux WSL2 sur le poste principal (processus de fond présents ; blocs tirés au sort). La validation visuelle humaine des pires 5 % fait l'objet de l'étude 019.

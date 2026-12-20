# 016, compression SIMD en mémoire et cache LRU des plans réduits dans x264 (`SLIM`)

Écrit le 20/12/2026 avant toute mesure de confirmation. Suite directe du chapitre 7 (étude 014).

## Problème et mécanisme

L'étude 003 a établi que chaque image en attente dans l'anticipation de x264 occupe 3,25 Mio en 720p : 1,58 Mio de pixels en pleine résolution (`fenc->plane[0..1]`), 1,24 Mio de quatre plans réduits demi-résolution (`lowres[0..3]`, utilisés pour l'estimation de mouvement demi-pixellaire), et 0,43 Mio d'annexes (`lowres_costs`, vecteurs). L'étude 014 borne le gain accessible par des codecs génériques de `ffmpeg`.

L'extension `X264_NOVA_SLIM` de `x264-nova` s'attaque directement à la durée de vie de ces tampons dans le code source de x264, sans changer un seul bit du flux produit :

1. **Compression SIMD sans perte en mémoire des pixels pleine résolution (`SLIM >= 1`)** : dès que l'image entrante a alimenté `x264_frame_init_lowres` et `x264_adaptive_quant_frame`, ses plans Y et UV pleine résolution ne sont plus lus avant l'encodage final. Ils sont compactés par différence verticale entre lignes adjacentes, repliage zigzag et empaquetage de largeur minimale par blocs de 16 pixels en SIMD pur (`P2_16` à 4 largeurs 0/2/4/8 bits pour `SLIM=2..3`, ou `BP16` à 9 largeurs 0..8 bits pour `SLIM=4`), avec réutilisation du tampon par slot d'image (zéro `mmap/munmap` en régime établi). Les pixels sont décompactés dans un unique tampon partagé juste avant `slices_write`.
2. **Cache LRU des plans demi-pixellaires `lowres[1..3]` (`SLIM >= 3`)** : les plans `lowres[1..3]` (0,93 Mio par image) ne sont lus qu'à trois endroits de `encoder/slicetype.c` (`weight_cost_init_luma` et les deux références de `slicetype_mb_cost`). Au lieu d'en allouer 4 plans pour chacune des `la` images en attente, chaque `fenc` n'alloue que `lowres[0]` (entier), et un cache LRU partagé de 8 à 12 emplacements détient `lowres[1..3]`. En cas de défaut de cache (rare, < 5 %), le plan luma est décompacté et `frame_init_lowres_core` régénère exactement `lowres[1..3]`.
3. **Réduction des annexes fixes (`SLIM >= 1`)** : triangle supérieur seul de `lowres_costs[j][i]` (`j + i <= bframes + 1`), dimensionnement de `out.i_bitstream` / `nal_buffer` borné au tampon VBV, et `mallopt(M_MMAP_THRESHOLD, 65536)`.

## Protocole

Six extraits 720p60 de 5 s (300 images) : trois flux réels de production (`cx_ZVFS`, `na_Ns5v`, `ka_DVcc`) et trois jeux exigeants (`WITCHER3`, `CSGO`, `DOTA2`). Base commune : réglage D (`veryfast`, `ref=3`, `subme=6`, `crf=17`, `maxrate=6000k`, `bufsize=12000k`, `keyint=120:min-keyint=120:scenecut=0`, `sync-lookahead=0`, `me=dia`, `trellis=1`, `aq-strength=0.8`, `threads=1`).

- **Matrice principale (3 répétitions, ordre tiré au sort dans chaque bloc)** : 6 extraits x 3 profondeurs d'anticipation (`rc-lookahead = 20, 40, 60`) x 3 modes (`stock`, `SLIM3`, `SLIM4`) = 162 encodages.
- **Ablation et loi d'échelle (1 répétition)** : 6 extraits x (`SLIM2` à `la=20, 60` pour isoler l'apport du cache LRU de celui du compactage pleine résolution ; et `stock`, `SLIM3`, `SLIM4` à `la=100`) = 30 encodages.
- Total : 192 encodages. Pour chaque encodage : empreinte MD5 complète du flux H.264, temps CPU (`user + sys`), durée murale, mémoire résidente maximale (`MaxRSS` via `/usr/bin/time`), taux de succès du cache LRU (`lr_hits`, `lr_misses`). Aucune mesure n'est écartée.

## Hypothèses (réfutables)

- **H1 (Identité au bit près)** : 100 % des encodages `SLIM2`, `SLIM3` et `SLIM4` produisent la même empreinte MD5 que `stock` à même extrait et même profondeur d'anticipation (zéro écart toléré sur 138 flux SLIM).
- **H2 (Mémoire et CPU à `la=20`)** : à `rc-lookahead=20`, `SLIM3` réduit `MaxRSS` de x264 d'au moins 30 % en médiane (et au moins 25 % sur 6 extraits sur 6), pour un surcoût CPU médian <= 5,0 %.
- **H3 (Déblocage de l'anticipation longue sous le budget mémoire de D)** : `SLIM4` à `rc-lookahead=40` consomme strictement moins de `MaxRSS` que `stock` à `rc-lookahead=20` sur 6 extraits sur 6 ; et à `rc-lookahead=60`, `SLIM4` réduit `MaxRSS` d'au moins 45 % en médiane par rapport à `stock` à `la=60`.
- **H4 (Gain du codage 9 largeurs `BP16`)** : à `rc-lookahead=60`, `SLIM4` consomme strictement moins de `MaxRSS` que `SLIM3` sur 6 extraits sur 6.

## Décision fixée d'avance

On retient `SLIM3` / `SLIM4` comme brique de base de l'architecture `x264-nova` (étude 018) seulement si H1, H2 et H3 tiennent toutes les trois.

Limites : mesures sur x264 seul (entrée y4m), sous Linux WSL2 sur la machine principale (processus de fond présents ; blocs tirés au sort pour la validité interne). La RAM de la chaîne complète ffmpeg (décodeur + filtres + x264) ajoute une constante de ~45 Mio déjà mesurée par l'étude 012.

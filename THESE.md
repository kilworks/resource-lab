# Mieux encoder avec moins : qualité, CPU et mémoire d'un encodage H.264 en direct sous en-têtes imposés

## Question centrale

Un flux H.264 doit garder des en-têtes identiques octet pour octet, un débit plafonné et sa cadence. Peut-on quand même améliorer l'image **et** réduire à la fois le CPU et la mémoire ? Qu'est-ce qui paie ce gain ?

La question de départ (quelle mémoire est nécessaire à flux identique) devient la première partie. Le changement vient de kil, le 20/12/2026 : supérieur, pas égal.

## Thèse défendue, réfutable

Le réglage courant d'un encodeur dépense mal trois ressources :

1. **la mémoire**, en images retenues par le parallélisme ; elle se prédit depuis le code source sans ajustement ;
2. **le CPU**, en attente et en travail refait entre threads, et en recherche de mouvement peu utile ;
3. **les bits**, parce que l'anticipation est trop courte et la quantification trop simple.

Supprimer le parallélisme interne à un encodage libère assez de mémoire et de CPU pour payer une anticipation deux fois plus longue et une quantification par treillis. Le parallélisme se reprend entre encodages. Le prix est la durée d'un encodage isolé, pas le débit d'une machine pleine.

La thèse tombe si, sur une autre machine et d'autres images, la qualité à débit égal ne monte pas, ou si une machine pleine rend moins de vidéo par seconde.

## Trois axes, une frontière

Un réglage n'est « meilleur » que s'il gagne sur un axe (qualité à débit égal, CPU, mémoire) sans perdre sur les autres. Mesuré sur les études 004 à 006 :

| Réglage | Qualité | CPU | Mémoire | Domine la production ? |
|---|---|---|---|---|
| `x264-nova` v5.1 (`SLIM5` AVX-512 + `QPADAPT` + `DUP` v2 + `ADAPTME` + `VBVGUARD`) + `zscale` | mieux que D (surtout p5 : `+16,16` S2 p5 `WITCHER3`, `+2,28` `irl_02`) | -11 % (`zscale`), -15 à -21 % (`DUP` v2) ; +3,4 % `SLIM5`, +7,5 % méd. `NOVA5-40` | -36 à -56 % x264 bit-exact (`NOVA5-40` -13,1 % vs D) | **oui, dépasse D** (études 016 à 022) |
| 1 thread, anticipation 20, treillis, losange, AQ 0,8 (D) | mieux que prod | moins | moins | oui (dépassé par `x264-nova`) |
| préréglages `medium`, `slow`, `slower` | mieux | plus | plus | non |
| puce vidéo NVENC | mieux, avec plus de débit | presque rien | plus du triple | non, et en-têtes différents |
| CRF plus bas | mieux, avec plus de débit | un peu plus | égal | non |

## État de l'art lu

| Source | Ce qu'elle établit |
|---|---|
| x264, `encoder/encoder.c`, `common/frame.c`, `common/macroblock.c` (miroir master, lu le 20/12/2026) | images retenues = max(images B, anticipation) + threads - 1 + anticipation synchrone ; taille de chaque allocation |
| J. Garrett-Glaser, liste x264-devel, 18/08/2011 | aux réglages ordinaires, l'anticipation est le premier poste de mémoire |
| Liste x264-devel, août 2015 | un utilisateur réduit la mémoire en réduisant les threads et suppose une image de plus par thread |
| FFmpeg, `fftools/ffmpeg_sched.h`, `libavcodec/pthread_frame.c` (master) | files de 2 éléments entre étapes ; décodeur : processeurs + 1 threads, plafonné |
| microsoft/playwright-mcp, ticket 1636 (fermé) | un utilisateur rapporte une croissance de mémoire sur 21 h |

| J. Garrett-Glaser, x264-devel, 04/08/2009 (« Macroblock-tree ratecontrol ») | une anticipation plus longue coûte du temps et de la mémoire et donne de meilleurs résultats ; gain de 2 à 70 % selon le contenu, d'après l'auteur |
| Amirpour, Schatz, Timmerer, QoMEX 2022 | l'écart de VMAF visible est donné entre 2 et 6 selon les sources, et dépend du contenu |
| Kah et coll., SPIE 2021 | deux vidéos à 2 points de VMAF d'écart sont jugées à peu près égales ; 95 est indistinguable de l'original |
| « Hacking VMAF and VMAF NEG », arXiv 2107.04510 | VMAF NEG reste trompable par un prétraitement ; il ne doit pas être la seule mesure |
| J. Garrett-Glaser, « A novel macroblock-tree algorithm » | jusqu'à +1,2 dB PSNR à très faible coût de calcul ; gains plus grands sur du contenu réel varié que sur de courts extraits |
| Wei, Yu, Li, ComSIS 2010 | découper chaque image en tranches accélère mais coûte du débit : près de 15 % à 8 tranches |
| Franche et Coulombe, CECNet 2012 | parallélisme par images et tranches : 7,2 fois plus vite sur 8 cœurs, 0,22 dB perdus |
| p264, NOSSDAV 2010 | le parallélisme entre groupes d'images garde qualité et débit, mais la mémoire monte beaucoup : chaque encodeur a ses propres images de référence |
| Prossimo, « rav1d AV1 Decoder Performance Bounty » | portage Rust de dav1d : environ 5 % plus lent que le C |
| « Introduction to AVX2 optimizations in x264 », x264-devel 2013 | environ la moitié du temps hors SIMD ; doubler toute la SIMD ne donnerait que 33 % de vitesse |

Ces textes ont été lus par extraits et résumés, pas en entier. À compléter avant toute publication.

### Où se place ce travail

La littérature oppose deux choix : paralléliser **dans** l'encodage (rapide, peu de mémoire en plus, un peu de qualité perdue) ou **entre** encodages (qualité intacte, beaucoup de mémoire). L'étude 009 nuance la seconde moitié pour x264. Ses threads travaillent par images : chacun retient aussi une image entière, donc la mémoire qu'ils coûtent n'est pas négligeable. À nombre d'encodages égal et machine saturée, passer de 4 threads à 1 réduit la mémoire totale de 10,7 % et augmente le débit total de 3,6 %, malgré une anticipation deux fois plus longue.

Ce que cela ne montre pas : qu'il faille multiplier les encodages. À débit voulu égal sur une machine non saturée, un encodage à 4 threads reste le choix le moins gourmand en mémoire.

À lire avant de conclure : parallélisme par images et par tranches en H.264, encodage à mémoire bornée, mesure de la mémoire sous Windows (engagée, résidente, partagée), réglages mémoire de V8.

## Chapitres

| N° | Objet | Hypothèse | Réfutée si | État |
|---|---|---|---|---|
| 1 | Modèle mémoire de x264 | la mémoire ajoutée par thread et par image d'anticipation se calcule depuis le source | un cas sort de ±10 % (ou ±2 Mio) | étude 003 : 21 cas sur 21 |
| 2 | Identité | passer l'anticipation synchrone à 0 et le décodeur à 1 thread ne change aucun bit | une empreinte diffère sur le corpus | confirmée, étude 001 |
| 3 | Qualité quand le flux change | 4 threads au lieu de 22 n'est pas inférieur | perte au-delà de la marge fixée | mesureur réparé ; dépassé par le chapitre 10 |
| 4 | Décodage, filtres, ffmpeg | même modèle pour la part hors x264 | résidu supérieur à 10 % | étude 012 : les parts s'additionnent à 5 % près ; le modèle par thread est rejeté pour le décodeur AV1 (+24 %) |
| 5 | Débit sous charge | à mémoire totale égale, moins de threads par encodage et plus d'encodages ne perd pas de débit | débit total inférieur | confirmée sur machine louée, étude 009 ; 007 reportée |
| 6 | Architecture | un seul processus à plusieurs encodages économise les parts fixes | gain sous 5 % | confirmée, étude 012 : 8 à 9 % à quatre encodages ; non appliqué, une erreur toucherait tout le lot |
| 7 | Langage | réécrire les boucles en assembleur ne change pas la mémoire ; changer la durée de vie des tampons si | un prototype montre l'inverse | **confirmée** : 011 répliquée sur 2/2 jeux (mémoire à 2,5-2,9 % près) ; 014 borne les codecs génériques (+14 à +124 % CPU) ; 016 prouve la compression SIMD interne + cache LRU (-34,7 à -55,6 % RAM x264, 132/132 bit-exact) |
| 8 | Playwright MCP | l'essentiel est de la duplication entre sessions | un serveur commun ne réduit pas d'au moins 50 % à 3 sessions, ou mélange les pages | confirmée, étude 002 |
| 9 | Réplication | les résultats tiennent sur une autre machine et d'autres sources | un verdict change | confirmée, étude 009 : 10 jeux, 4 processeurs |
| 10 | Supérieur avec moins | un réglage à en-têtes identiques gagne en qualité, CPU et mémoire à la fois | un des trois axes perd sur un corpus neuf | confirmée, études 006 (8 vidéos sur 8) et 009 (10 jeux sur 10) |
| 11 | Ce que l'œil voit | des spectateurs préfèrent le nouveau réglage en aveugle | pas de préférence au-delà du hasard | rejetée, étude 013 : 9 choix sur 16, un seul spectateur ; suite ciblée sur p5 en cours (étude 019) |
| 12 | Loi du `steal` hyperviseur | sur une VM partagée bridée, réduire les threads à `1/1` réduit aussi le temps volé et accélère l'encodage seul | `1/1` dure plus longtemps ou perd en qualité | **confirmée** (H1-H3 confirmées, H4 renversée), étude 015 : `steal` 59,1 % -> 7,5 %, durée -4,2 % sur 4/4, CPU -13,3 %, RAM -27,5 % |
| 13 | Architecture mémoire SIMD dans x264 (`SLIM`) | compacter les `fenc` en attente en SIMD pur + cache LRU `lowres[1..3]` réduit la RAM x264 >= 30 % à flux identique au bit près et débloque `la=40` sous la RAM de D | un flux diverge ou RAM/CPU hors seuil | **confirmée (4/4)**, étude 016 : 132/132 bit-exact, `SLIM3 la=20` -34,7 % RAM / +4,3 % CPU (LRU 96,9 %), `SLIM4 la=40` < `stock la=20` sur 6/6, `la=60` -51,1 %, `la=100` -55,6 % |
| 14 | Pipeline (`zscale`) et doublons 30 -> 60 i/s (`DUP`) | `libzimg` (`zscale`) réduit le CPU chaîne >= 5 % sans perte ; `DUP` accélère les flux 30 -> 60 i/s sans dégrader | perte qualité ou gain CPU insuffisant | étude 017 : `zscale` **confirmée** (-11,0 % CPU sur 5/5, `dS2 +0,068`, SPS/PPS 5/5) ; `DUP` v1 **rejetée** (piège ordre de codage), cause racine corrigée en v4.2 (-15,2 à -21,3 % CPU, `dNEG >= -0,027`) |
| 15 | Frontière `x264-nova` et preuve visuelle p5 | `SLIM` + `DUP` v2 + `QPADAPT` + anticipation longue (`la=40..60`) domine D sur qualité multi-métriques (VMAF NEG, SSIMULACRA2, XPSNR), RAM et échelle | perte sur un axe ou SPS/PPS modifiés | **étude 018 terminée** (3/5 : H2, H3, H4 confirmées ; `NOVA-20` -32,2 % RAM, `NOVA-40` +0,16 NEG / +0,126 RD à débit égal / -9,7 % RAM, `NOVA-60` +5,66 S2p5 vs D et +16,16 vs prod sur `WITCHER3`, 8/8 SPS/PPS ; H1 rejetée sur `vbv-init` partagé avec prod/D ; H5 rejetée de 2 pts sur `WITCHER3` en `SLIM3`, résolue par `SLIM4`). **Étude 019** : planches 2x `p5` produites (`+3,15` à `+5,24` NEG vs D), kit aveugle 18 essais prêt pour kil |
| 16 | Fluidité temporelle IRL (30 i/s et 30-en-60 -> 60 i/s) | remplacer `fps=60` (duplication) par `RIFE v4.6` GPU et micro-stabilisation supprime la saccade tout en préservant les surimpressions et SPS/PPS | artefacts sur chat, `flow_step_cv` non réduit, ou SPS/PPS cassés | **étude 023 terminée + test aveugle 10/10 (`p = 0,00098`)** : découverte que les 3 flux IRL « 1080p60 » contiennent 49,9 % à 72,4 % d'images figées (H1 rejetée sur faux 60 i/s) ; **H2 confirmée 5/5** (`flow_step_cv` `-44 %` à `-65 %`, à-coups `-84 %` à `-93 %`, chat fixe net `L1=1,53..1,81`, SPS/PPS 18/18) ; **préférence humaine aveugle `8/8` pour `RIFE v4.6` vs duplication (`p = 0,39 %`) et `2/2` contre `vidstab`** (H4 rejetée, rogne le chat) |
| 17 | Encodage spécialisé IRL (`x264-nova` v5.1 : `ADAPTME` + `VBVGUARD`) | basculer `me=dia` vers `hex/24` ou `umh/24` par tranche via `lowres_mvs` + garde VBV améliore la frontière IRL sans faux positifs sur plans fixes | perte sur un axe, faux positifs ou SPS/PPS modifiés | **étude 022 terminée (3/4)** : H1 SPS/PPS 6/6, H3 `NOVA5-40` confirmée (`+0,19` NEG, `+0,27` S2, `+0,43` S2p5, `-13,1 %` RAM sous 100 Mio sur 6/6, RD `+0,114`, `irl_02_walk60` `+1,61` NEG p5 / `+2,28` S2p5, zéro faux positif sur `irl_04_detail60`), H4 `NOVA5-60` vs `prod_old` confirmée (`+1,76` NEG, `+2,58` S2p5, `<= 122,1 Mio`) ; H2 rejetée sur CPU de `irl_06_street30` (`-3,9 %` vs `<= -12 %` avec 267 trames `ADAPTME`) |
| 18 | Noyaux SIMD dédiés (AVX-512 Zen 5 `SLIM5`) et 4 générations de codecs | `SLIM5` (`BP16-FOR` AVX-512) divise le surcoût CPU de `SLIM4` à flux bit-exact ; l'étude 024 situe `x264-nova` v5.1 face à HEVC 10-bit, AV1 SVT (`p8`, `p6+FG`), VVC (`VVenC`) et HEVC NVENC | surcoût ou divergence MD5 ; ou déclassement complet face aux générations suivantes | **étude 021 terminée (H3/H4 confirmées, H1 v5.0 rejetée `46/60`, H2 rejetée de 0,4 pt à `+3,9 %` vs `+3,5 %`)** : `SLIM5` bat `SLIM4` en CPU et RAM sur 6/6 IRL (`+6,4 %` -> `+3,9 %` à `la=20`, `+3,4 %` à `la=40`, `-51,2 %` RAM à `la=60`, `-55,9 %` à `la=100`) ; piège GCC `-mavx512f` FMA isolé et corrigé en v5.1 (100 % bit-exact restauré). **Étude 024 terminée (H3 confirmée, H1 rejetée en 1 passe ABR, H2 partielle, H4 mesurée)** : en 1 passe ABR IRL, `x264-nova` v5.1 (`96,3 Mio`) bat x265/SVT-AV1/VVenC en `SSIMULACRA2` (`75,53` / `p5 70,16` à 3000k) avec 4,2x à 8,9x moins de RAM ; le 10-bit écrase le banding nocturne `CAMBI` (64x avec `film-grain=8`) et `XPSNR Y` (`39,55 dB` VVC) ; `hevc_nvenc_10b` domine le 6000k global (`NEG 94,02`, `S2 84,99`, `260,5 i/s`) |

## Menaces à la validité

La qualité intra-codec est jugée par des modèles, pas démontrée en mouvement par des spectateurs : `9/16` dans l'étude 013 et séance incomplète `15/18` (`4/8` vs `prod_old`, `2/6` vs `D_stock`, interrompue sur 4 essais `RUST` tronqués à 0,6 s) dans l'étude 019. À l'inverse, la fluidité temporelle `RIFE v4.6` sur IRL (étude 023) a été choisie **`10/10` (`p = 0,00098`)** en aveugle (1 spectateur : `8/8` contre duplication, `2/2` contre `vidstab`), à répliquer sur plusieurs observateurs. Le pic initial `vbv-init=0.9` dépasse 8000 kb/s sur les 2 premières secondes des scènes très denses (partagé par `prod_old`, `D` et `NOVA`). `SLIM5` requiert AVX-512 F/BW/VL (repli `SLIM4` sur AVX2). Dans l'étude 024, H.264 tourne sous WSL2 (`MaxRSS`) tandis que x265/SVT-AV1/VVenC/NVENC tournent sous Windows FFmpeg (`PeakWorkingSetSize`), introduisant une asymétrie mineure sur `wall_fps` et la RAM de référence. La mémoire engagée n'est pas la mémoire physique occupée : les deux se rapportent toujours ensemble.

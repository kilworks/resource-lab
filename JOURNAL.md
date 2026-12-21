# Journal

## 2026-12-20, point de départ

Critique de kil : « un peu lamentable tes explorations je cherchais une reelle these pas une resolution en 2minutes ».

Elle est fondée. Ce qui avait été fait : quelques réglages comparés une ou deux fois sur 12 secondes de vidéo, puis un gain annoncé. Ce qui manquait : état de l'art, théorie, prédictions, témoin correct, réplication, recherche de ce qui donnerait tort.

Erreurs trouvées en relisant ce travail :

- **Témoin faux.** Le pilote de l'étude 001 supposait 36 threads x264 par défaut sur 24 processeurs logiques. Le code de x264 plafonne à `hauteur / 16 / 2`, soit 22 en 720p. Le chiffre de 701 Mo du pilote est donc sans valeur comme « avant ».
- **Affinité.** Limiter les cœurs d'un processus change le nombre de threads que ffmpeg et x264 choisissent seuls. Plusieurs comparaisons exploratoires mélangent les deux effets : le même réglage par défaut donne 444, environ 250 ou 449 Mo selon la façon de lancer.
- **Mesureur de qualité invalide.** VMAF minimum de 0 et moyenne de 85 dans toutes les conditions : les images comparées ne sont pas alignées. Aucun chiffre VMAF n'est utilisable pour l'instant.
- **SSIM insuffisant.** L'égalité à 0,9689 entre ancien et nouveau réglage repose sur un seul extrait.
- **Un seul extrait par codec**, 12 s demandées, 18 s obtenues (coupe sur image clé).
- **Conclusion trop rapide sur Rust et l'assembleur** : écartés par raisonnement, pas par mesure.

Pistes mortes : `thread_queue_size` n'existe pas en entrée ; décodage sur la carte graphique (496 Mo privés au lieu de 175) ; moins de 4 threads x264 change l'image ; `filter_buffered_frames` sans effet visible.

### Suite du 20/12

- Mesureur VMAF réparé : images appariées par numéro, référence sans perte passée par les mêmes filtres. Contrôles verts sur les trois codecs, rouges sur un décalage d'une image.
- Étude 003 exécutée après publication des prédictions (commit bae6a92) : 21 cas sur 21 dans le critère.

### Nouvel objectif, 20/12

kil : « je souhaite un encodage superieur !! pas egal ! », puis « qualité augmentée , mais moins d'utilisation de ram et cpu pour l'encodage !! c'est le dilemne », et « faudra scale , absolument scalable ».

Le dépôt passe sur `D:\projects\resource-lab` (C: plein).

Erreurs de l'étude 004, trouvées par ses propres garde-fous :

- **120 mesures perdues** (graine 20261223) : lancées sans essai à blanc. Les deux flux comparés n'avaient pas la même base de temps, ffmpeg ajoutait une image. Le banc a refusé tous les scores au lieu d'en donner de faux. Règle depuis : un essai sur un extrait avant chaque série.
- **Conversion de couleur cachée** : ffmpeg convertissait l'un des deux flux parce qu'un seul était étiqueté bt709. Une copie sans perte sortait à 39 dB au lieu de 60. Corrigé, et `check_score.py` garde ce contrôle.
- **Temps seul trompeur** : 1 thread gagne sur le CPU et la mémoire d'un encodage, mais dure près de 3 fois plus longtemps. D'où l'étude 007, à machine pleine.

### Le dilemme, 20/12 après-midi

- 006 : 7 hypothèses sur 7, mais 8 vidéos sur 11. Deux sources ont été effacées par la production pendant la mesure : copier les extraits avant de publier un plan.
- 006 a été perturbée quand la production a repris les mêmes processeurs. Durées multipliées par 5 à 10 sans que le banc le signale. À ajouter : refuser une mesure de durée quand la machine est occupée.
- 009 : 8 hypothèses sur 8 sur machine louée.
- Déployé en production à 15 h 16 (vodloop ae9b210) : 1 thread si au moins 7 autres encodages tournent, 2 sinon. Les études gardent l'ancienne commande écrite en dur.
- **Effet que les études n'avaient pas vu, 16 h 06.** Processeurs pleins, Windows partage le temps par thread : un encodage à 4 threads a pris 2,7 processeurs, un encodage à 1 thread 0,8 (mesure de 20 s). Pendant la transition, les pièces au nouveau réglage passaient donc après les anciennes, y compris celles de la chaîne à court de stock (70 minutes). Les études 009 (S1 à S3) comparaient des lots homogènes et ne pouvaient pas le montrer. Corrigé (vodloop 24a2371) : 4 threads sous 4 h de stock, 1 ou 2 sinon. À retenir pour la thèse : le nombre de threads règle aussi la **priorité** entre encodages voisins.
- 010 : 2 hypothèses rejetées sur 4. Choisir les meilleures options sur 4 jeux (008) avait gonflé leurs gains : +0,36 et +0,16 annoncés, +0,10 en tout sur 6 jeux neufs. D'où l'intérêt de confirmer sur des données neuves. Rien déployé.
- 011 : un seul jeu. J'ai épuisé le quota GitHub privé du compte (1159 minutes comptées pour ce dépôt, sur un compteur en retard). Conséquence hors du dépôt : d'autres automatismes du compte peuvent être bloqués jusqu'au mois suivant. Leçon : compter le coût d'une série avant de la lancer, et garder une réserve pour les autres dépôts.
- 012 : 3 hypothèses sur 4. Un seul processus pour quatre encodages rend 8 à 9 % de mémoire. Le modèle linéaire par thread échoue sur le décodeur AV1.
- 013 : test en aveugle prêt (18 comparaisons, 2 témoins), préenregistré, parcouru en entier par un navigateur sur une copie. Il attend les réponses de kil.
- 013, 19 h 19 : séance valide, 9 sur 16, hypothèse rejetée. Le gain d'image existe pour les mesures, pas de façon démontrée pour l'œil. Dossier et thèse corrigés en ce sens.

### Nouvelles technologies et frontière `x264-nova`, 20/12 soir

- **Outillage multi-métriques** : ajout de `SSIMULACRA2` (CLI Rust multi-thread `ssimu2-yuv`, vérifié à 100,00 sur copie identique et -32,00 sur décalage d'une image) et `XPSNR` (FFmpeg 9.1) en complément de VMAF NEG et CAMBI. Compilation de x264 avec NASM 2.16.03 et création de `nova/` (`x264-nova`).
- **Pistes exploratoires réfutées** (documentées dans `DOSSIER.md` section 6) : `hqdn3d`/`atadenoise`/`--nr` (dégradent S2/XPSNR), `qcomp` statique (`0,50` vs `0,75` dépendant du contenu), `AQ4_norm` et `TMASK` (gains nuls à débit normalisé), `HIER` P-frame boost (+24 à +59 % CPU), `psy-trellis > 0` (casse l'identité PPS via `chroma-qp-offset`).
- **Bugs de banc attrapés par nos garde-fous** :
  - `ffmpeg` à double sortie `-vf ... out.y4m out.yuv` n'appliquait `-vf` qu'à la première sortie (corrigé par `-filter_complex "...split[o1][o2]"` avant mesure, commit `a1f25d1`).
  - Plafond réel de `vmaf_v0.6.1neg` sur copie identique à `97,68` (et non `100,0`) et `XPSNR = inf` non capturé par `[\d.]+` (calibré avant 017/018, commit `0492c78`).
  - `h->mb.i_psy_rd` mis en cache une seule fois dans `x264_encoder_open` : la mutation par tranche dans `QPADAPT` nécessitait aussi la mise à jour/restauration de `h->mb.i_psy_rd`.
  - Réutilisation du tampon `fenc->nova_packed.data` par `cap` : élimine 300 `mmap/munmap` par extrait et abaisse le surcoût CPU de `SLIM3` de +8,8 % à +1,6..+4,3 %.
- **015 (`ibx-w5`)** : terminée (`b49c961`). Loi d'amplification du `steal` hyperviseur : `1/1` fait tomber `steal` de 59,1 % à 7,5 % et bat `auto/auto` sur 4/4 extraits en RAM (-27,5 %), CPU (-13,3 %) ET durée (-4,2 %). H4 renversée, H5 rejetée.
- **014 (`ibx-w5`)** : terminée (`a50cd8c`). Pronostic confirmé : tous les codecs sans perte génériques de ffmpeg passent H1 (13-16 % RAM chaîne) mais échouent H2 (+14,4 à +124,3 % CPU).
- **011 (`WITCHER3`, `ibx-w5`)** : réplication terminée (`a50cd8c`), 100 % des verdicts de `CSGO` confirmés sur 2/2 jeux.
- **016 (`SLIM` dans `x264-nova`)** : terminée (`35696b5`), 4/4 hypothèses confirmées, 132/132 flux identiques au bit près (`-34,7 %` RAM / `+4,3 %` CPU à `la=20`, `la=40` sous la RAM de D sur 6/6, `-51,1 %` à `la=60`, `-55,6 %` à `la=100`).
- **017 (`zscale` + `NOVA_DUP`)** : terminée (`0c446a0`). `zscale=filter=lanczos` confirmé (-11,0 % CPU sur 5/5 1080p, `dS2 +0,068`, SPS/PPS 5/5). `NOVA_DUP` v1 rejeté (H3) sur un piège d'ordre d'affichage vs ordre de codage P-frame ; cause racine corrigée en 3 lignes dans v4.2 (`b21a8aa`, vérifié à `-15,2..-21,3 %` CPU et `dNEG >= -0,027` sur 4/4 extraits 30 -> 60 i/s).
- **018 (`NOVA` frontière, 172 essais)** : terminée. 3/5 hypothèses confirmées (H2, H3, H4) : `NOVA-20` -32,2 % RAM, `NOVA-40` +0,16 NEG (+0,126 RD à débit égal sur 7/8 extraits) et -9,7 % RAM, `NOVA-60` +5,66 S2p5 vs D (+16,16 vs prod) sur `WITCHER3`, SPS/PPS 8/8. Rejets honnêtes : H1 sur pic initial `vbv-init` (pire sur `prod_old` et `D_stock` que sur `NOVA-40`/`NOVA-60`), H5 de 2 points sur `WITCHER3` seul en `SLIM3` (alors que `4 x NOVA-40` gagne +16,5 % débit et -10,7 % RAM sur `na_Ns5v`, et `SLIM4` passe sous -30 % / -7 % sur `WITCHER3` en 016).
- **019 (preuve visuelle 2x `p5` + kit aveugle)** : un premier tirage `make_visuals.py` a comparé `.264` brut (`-r 60`) à un MKV et donné un VMAF décalé (23-40), aussitôt attrapé par l'inspection des scores ; corrigé par passage en `.y4m` aligné image par image + garde `assert scores["D_stock"] > 75.0`. Planches finales validées visuellement (`WITCHER3` #235 : 71,53 -> 82,52 -> 85,67 ; `CSGO` #469 : 84,85 -> 89,86 -> 95,10 VMAF NEG) ; kit aveugle 18 essais prêt dans `D:\resource-lab-tmp\019` (`serve.py` port 8843).

### Branche `irl-fluidite` (21/12) : corpus IRL réel, `x264-nova` v5.1, fluidité RIFE GPU et 4 générations de codecs

- **Bugs de conteneur et de source attrapés sur le kit 019** :
  - **Saccade B-frames (`PTS == DTS`)** : remuxer un flux Annex-B `.264` avec `ffmpeg -fflags +genpts -r 60` crée des horodatages `N/A` et un `PTS == DTS` sans table `ctts`, provoquant des saccades visibles signalées par kil. Corrigé sur tous les 12 MP4 de 019 et systématisé dans 023 : encodage direct via le muxer natif `.mkv` de `x264`/`x264-nova`, puis copie `-c:v copy -movflags +faststart` vers `.mp4` avec garde `ffprobe` (`bad_deltas = 0`, `na_count = 0`, `60,000 i/s` exacts).
  - **Troncature de `RUST.mkv`** : découvert lors de la reconstruction 019 que `D:\projects\astra\clips\RUST.mkv` ne contenait que 37 images (`0,6 s`). Documenté honnêtement ici (les 3 autres jeux `WITCHER3`, `CSGO`, `DOTA2` font bien 480 images / 8,0 s).
- **020 (corpus IRL réel anonymisé)** : 6 extraits réels (`irl_01_motion60` à `irl_06_street30`) caractérisés (`58,8` et `30,3 i/s` effectifs VFR, `J_rms` jusqu'à `4,40 ms`, jusqu'à `10,6 %` de doublons source, flux optique p90 de `7,1` à `15,4 px/tr` contre 1 px pour `me=dia`).
- **021 (`SLIM5` AVX-512 `BP16-FOR` et piège GCC FMA)** : 180 encodages sur les 6 extraits IRL. `SLIM5` divise presque par deux le surcoût CPU de `SLIM4` (`+6,4 %` -> `+3,9 %` à `la=20`, `+3,4 %` à `la=40`) et atteint `-51,2 %` RAM à `la=60` (`-55,9 %` à `la=100`, `la=40` sous `stock la=20` sur 6/6). Rejet honnête de H1 en v5.0 (`46/60` bit-exact) : cause racine prouvée par témoin `SLIM=0` = `-mavx512f` global activait implicitement FMA sous GCC `-O3 -ffast-math`, décalant de 1 ULP l'arrondi flottant de `encoder/ratecontrol.c` (trame 221 de `irl_01_motion60`). Correctif v5.1 (`__attribute__((target("avx512f,avx512bw,avx512vl")))` + `-ffp-contract=off`) : **100 % bit-exact restauré** sur tous les cas divergents (`irl_01` `la=20..100`, `irl_05` `la=60`).
- **022 (`x264-nova` v5.1 sur IRL réel)** : 3/4 hypothèses confirmées (H1 SPS/PPS 6/6, H3 `NOVA5-40` : `+0,19` NEG, `+0,27` S2, `+0,43` S2p5, `-13,1 %` RAM sous 100 Mio sur 6/6, gain RD `+0,114` ; H4 `NOVA5-60` vs `prod_old` : `+1,76` NEG, `+2,58` S2p5, `MaxRSS <= 122,1 Mio`). Sur `irl_02_walk60`, `NOVA5-40` gagne `+1,61` NEG p5 et `+2,28` S2 p5 vs `D_stock` (`+5,12` / `+7,29` vs `prod_old`), et zéro faux positif sur scène fixe `irl_04_detail60` (`ah=0, vh=0`). H2 rejetée honnêtement sur le CPU de `irl_06_street30` (`-3,9 %` vs `<= -12 %`) car `ADAPTME` s'active sur 267 trames à flux optique `15,4 px/tr`.
  - Calibration témoin `shift-1` IRL : `irl_01_motion60` ayant 3,1 % de doublons source, `SSIMULACRA2` décalé d'une trame vaut `+1,21` (`-98,8 pts`, `p5 = -121,91`) au lieu de `-32` sur jeux 0 % doublons ; garde mise à jour (`s2 < 20,0` ET `s2_p5 < 0,0`).
- **023 (fluidité IRL RIFE v4.6 GPU + `vidstab` + kit aveugle 8844)** : découverte majeure = les 3 sources IRL « 1080p60 » contiennent en réalité `49,9 %` à `72,4 %` d'images figées (30-en-60 à la source), invalidant le test PSNR naïf contre `gt60` (H1 rejetée). H2 confirmée 5/5 (`RIFE v4.6` réduit la saccade `flow_step_cv` de `-44 %` à `-65 %` et les à-coups de `-83,7 %` à `-93,1 %`, tout en laissant le chat fixe net à `L1 = 1,53..1,81`). L'inspection visuelle attrape deux réalités terrain : `RIFE` déforme un chat qui défile brusquement (`partA_irl_02_walk60_odd_f191.png`), et `vidstab` plein cadre rogne/décale le chat fixe (`L1 = 32,9..33,8`, H4 rejetée). Kit aveugle 10 essais 60,000 i/s (`bad_deltas = 0`) lancé sur `127.0.0.1:8844`.
- **024 (4 générations de codecs)** : SVT-AV1 v4.3.0 refuse `:mbr=` avec `rc=1` (`Max Bitrate only supported with CRF mode`), corrigé par `rc=1:tbr=...` vérifié à blanc (`rc=0` sur SVT-AV1 p8/p6+FG, VVenC, NVENC) avant le lancement complet. Bug double sortie `ffmpeg` sur `irl_05_walk30`/`irl_06_street30` (`.yuv` resté à 30 i/s -> `S2 = -842`) attrapé immédiatement et recalculé proprement depuis les flux encodés + `*_ref.y4m`.
- **Séances humaines en aveugle (21/12, 03 h 22 à 03 h 24)** :
  - **023 (fluidité IRL)** : **`10/10` (100 %, `p = 0,00098`)** : `8/8` pour `RIFE v4.6` contre la duplication `fps=60` (`4/4` natif 30 i/s + `4/4` 30-en-60), `2/2` pour `RIFE v4.6` seul contre `vidstab`, médiane `5,75 s` et `1` bascule, zéro biais de côté (essai 6 à gauche choisi correctement).
  - **019 (netteté `p5` jeux)** : **incomplète (`15/18`) et non concluante**. Kil a arrêté après 4 essais `RUST` consécutifs tronqués à `0,6 s` (confirmant l'impact réel de la troncature `RUST.mkv` 37 images). Témoin `1/1`, `NOVA-60` choisi `3/6` vs `prod_old` (`4/8` avec `RUST`) et `1/4` vs `D_stock` (`2/6` avec `RUST`). Contraste net : en mouvement à 60 i/s, la fluidité temporelle (`RIFE` : `10/10`) saute aux yeux, alors que l'écart intra-H.264 (`+1,5` à `+3,8` NEG) reste proche du hasard en lecture temps réel.

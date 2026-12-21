# Dossier : mieux encoder avec moins

Écrit le 20/12/2026 et mis à jour le 21/12/2026 (branche `irl-fluidite` fusionnée dans `main`) pour un lecteur qui reprend le sujet sans rien connaître du reste. Les chiffres viennent des `RESULTATS.md` de chaque étude ; en cas d'écart, ce sont eux qui font foi. Les études 001 à 024 sont **terminées**, y compris les séances humaines en aveugle 013 (`9/16`), 019 (`15/18`, incomplète sur `RUST` tronqué, `4/8` / `2/6`) et 023 (**`10/10` = 100 %, `p = 0,00098`** en faveur de `RIFE v4.6`).

## 1. Le problème

Des chaînes rediffusent des vidéos en continu. Chaque vidéo est réencodée à l'avance en H.264 avec x264 (par ffmpeg), puis envoyée telle quelle dans une session RTMP qui ne s'arrête jamais.

Contraintes fixes :

- en-têtes SPS/PPS identiques octet pour octet d'une vidéo à l'autre (une session ouverte ne peut pas en changer) ;
- 1280x720, 60 images par seconde, image clé toutes les 2 s ;
- CRF 17 plafonné à 6000 kb/s (tampon 12000 kb) ; moins de 8000 kb/s sur toute fenêtre de 2 s ;
- son AAC 160 kb/s, inchangé.

Question : peut-on améliorer l'image **et** réduire à la fois le CPU et la mémoire ?

## 2. La réponse à ce jour

Oui selon les mesures, sur les corpus étudiés. **À l'œil, le gain n'est pas démontré** : en aveugle, le spectateur choisit D 9 fois sur 16 (étude 013). Les économies de CPU et de mémoire sont donc le résultat solide ; l'image est mieux notée, pas visiblement meilleure.

Le réglage **D** remplace l'ancien réglage de production :

| | Ancien | D |
|---|---|---|
| Base commune | `veryfast`, `ref=3`, `subme=6`, CRF 17 | la même |
| Threads du décodeur | 2 | 1 |
| Threads x264 | 4 | 1 |
| `rc-lookahead` | 10 | 20 |
| `sync-lookahead` | défaut | 0 |
| `trellis` | 0 | 1 |
| `me` | `hex` | `dia` |
| `aq-strength` | 1,0 | 0,8 |

Mécanisme proposé : chaque thread de x264 retient une image entière. En supprimer libère la mémoire et le CPU qui paient une anticipation deux fois plus longue et une quantification par treillis.

| D contre l'ancien, médiane [intervalle à 95 %] | Étude 006 : 8 vidéos réelles, PC Windows | Étude 009 : 10 jeux, Linux loué |
|---|---|---|
| VMAF NEG | +1,54 [+1,35 ; +1,60], 8/8 | +1,90 [+1,49 ; +2,83], 10/10 |
| VMAF NEG à débit égal | +1,01 (de +0,77 à +1,48) | +1,86 [+0,84 ; +2,88], 8 jeux dans la courbe |
| VMAF NEG, 5 % d'images les plus abîmées | +1,71 [+1,29 ; +1,79] | +4,53 [+2,11 ; +5,32] |
| CPU | -20 % [-23 ; -15] | -12 % [-16 ; -10] |
| Mémoire (engagée sur Windows, résidente sur Linux) | -13 % [-22 ; -11] | -12 % [-13 ; -11] |
| Débit de la vidéo produite | +9 % [+2 ; +12] | +0,8 % [0 ; +7] |
| Durée d'un encodage seul | +147 % [+125 ; +169] | +5,7 % [+3 ; +8] |
| SPS/PPS identiques | 8/8 | 10/10 |

Vitesse de la machine (étude 009, vidéo produite par seconde) : +3,6 % [+2,5 ; +4,6] à deux encodages par processeur, **-4,3 %** [-5,8 ; -2,9] à un encodage pour deux processeurs.

Le prix est donc la durée d'un encodage seul sur une machine à nombreux cœurs, et un peu de débit vidéo. Dans l'étude 006, environ un tiers du gain d'image vient de ce débit.

## 3. État en production

Déployé le 20/12/2026 à 15 h 16.

- **PC (24 processeurs logiques)** : 1 thread si au moins 7 autres encodages tournent, 2 sinon, 4 quand une chaîne a moins de 4 h de stock.
- **Machine louée (4 processeurs)** : les mêmes options, mais **sans nombre de threads imposé**. x264 le choisit seul. Cette combinaison n'a été mesurée par aucune étude : le gain d'image est attendu, les gains de CPU et de mémoire ne sont pas établis.

La machine louée perd aussi beaucoup de temps processeur pour une raison extérieure (58 à 68 % de `steal` relevés le 20/12). Toute durée mesurée dessus est à lire avec ce chiffre.

## 4. Toutes les études

| N° | Question | Mesures | Verdict |
|---|---|---|---|
| 001 | Moins de mémoire à flux identique ? | 80 | Confirmé : décodeur à 1 thread et anticipation synchrone à 0, -11 à -21 % de mémoire, flux identique au bit près, durée +11 à +33 % |
| 002 | Serveurs Playwright MCP | 40 | Confirmé : à 3 sessions, un serveur partagé prend 129 Mio contre 775 (-83 %) ; sans `npx`, 268 (-65 %) |
| 003 | Prédire la mémoire de x264 depuis son code | 120 | 21 cas sur 21 à ±10 % ou ±2 Mio, prédits avant la mesure |
| 004, 005 | Criblage puis combinaisons | 256 et 91 | Exploratoires : servent à choisir D, ne prouvent rien |
| 006 | D sur des vidéos jamais vues | 60 (12 erreurs) | 7 hypothèses sur 7 |
| 007 | Passage à l'échelle sur le PC | 0 | Jamais lancée, PC occupé ; remplacée par la partie échelle de 009 |
| 008 | Réglages fins autour de D | 4 jeux | Exploratoire |
| 009 | Réplication, autres machines, autres sources | 10 jeux | 8 hypothèses sur 8 |
| 010 | Combiner les trouvailles de 008 | 6 jeux | 2 hypothèses sur 4 rejetées, D inchangé |
| 011 | Le langage (assembleur, Rust) | 2 jeux (`CSGO`, `WITCHER3`) | Confirmé sur 2/2 : 63-66 % en assembleur, sans assembleur CPU x4,63-4,68, mémoire à 2,5-2,9 % près |
| 012 | Toute la chaîne, un ou plusieurs processus | 108 | 3 hypothèses sur 4 |
| 013 | Le gain se voit-il ? | 18 réponses, 1 spectateur | Hypothèse rejetée : D choisi 9 fois sur 16, pas de différence démontrée ; témoins bien jugés |
| 014 | Comprimer les images en attente (codecs ffmpeg) | 3 extraits x 4 codecs x 3 rép. | H1 confirmée (13-16 % RAM chaîne), H2 rejetée (+14 à +124 % CPU) : codecs génériques non rentables |
| 015 | Threads et parallélisme sur VM louée (`ibx-w5`) | 88 (72 seul + 16 machine) | **Loi d'amplification du `steal`** : `1/1` bat `auto/auto` en RAM (-27,5 %), CPU (-13,3 %) ET durée (-4,2 % sur 4/4) en faisant chuter `steal` de 59,1 % à 7,5 % ; H5 rejetée (1 encodage à la fois) |
| 016 | Architecture mémoire SIMD + cache LRU dans x264 (`SLIM`) | 192 | **4/4 confirmées** : 132/132 bit-exact, `SLIM3 la=20` -34,7 % RAM x264 / +4,3 % CPU (LRU 96,9 %), `SLIM4 la=40` < `stock la=20` sur 6/6, `la=60` -51,1 %, `la=100` -55,6 % |
| 017 | `zscale` (`libzimg`) et raccourci doublons (`NOVA_DUP`) | 78 (30 A + 48 B) | `zscale` **confirmé** (-11,0 % CPU chaîne sur 5/5 1080p, `dS2 +0,068`, SPS/PPS 5/5) ; `NOVA_DUP` v1 **rejeté** (piège ordre de codage P-frame) ; correctif v4.2 vérifié (-15,2 à -21,3 % CPU, `dNEG >= -0,027`) |
| 018 | Frontière `x264-nova` (`NOVA-20/40/60`) et passage à l'échelle | 172 (120 + 16 RD + 36 échelle) | **3/5 confirmées (H2, H3, H4)** : `NOVA-20` -32,2 % RAM, `NOVA-40` +0,16 NEG (+0,126 RD à débit égal) et -9,7 % RAM, `NOVA-60` +5,66 S2p5 vs D (+16,16 vs prod) sur `WITCHER3`, SPS/PPS 8/8. H1 rejetée sur pic initial `vbv-init` (pire chez prod/D) ; H5 +16,5 % débit / -10,7..-34,5 % RAM sur `na_Ns5v`, 2 pts sous seuil sur `WITCHER3` en `SLIM3` |
| 019 | Preuve visuelle 2x (`p5`) et test en aveugle ciblé | 2 planches 2x + 15/18 réponses | Planches 2x validées (`WITCHER3` #235 : 71,53 -> 82,52 -> 85,67 ; `CSGO` #469 : 84,85 -> 89,86 -> 95,10 VMAF NEG) ; séance aveugle incomplète (interrompue sur 4 essais `RUST` tronqués à 0,6 s : témoin 1/1, `4/8` vs `prod_old` [`3/6` hors `RUST`], `2/6` vs `D_stock` [`1/4` hors `RUST`], non concluante) |
| 020 | Caractérisation du corpus IRL réel anonymisé | 6 flux IRL réels | VFR réelle (`58,8` et `30,3 i/s`), gigue `J_rms` `0,58-4,40 ms`, doublons source jusqu'à `10,6 %`, flux optique p90 `7,1-15,4 px/tr` |
| 021 | `SLIM5` (`BP16-FOR` Zen 5 AVX-512) sur corpus IRL | 180 encodages | H3 & H4 confirmées (`-36,2 %` à `-55,9 %` RAM, CPU divisé presque par 2 vs `SLIM4` : `+3,9 %` à `la=20`, `+3,4 %` à `la=40`) ; rejet v5.0 de H1 (`46/60`) dû à la contraction FMA implicite de `-mavx512f` global, corrigé en v5.1 (100 % bit-exact restauré) |
| 022 | Frontière `x264-nova` v5.1 (`SLIM5` + `ADAPTME` + `VBVGUARD`) sur IRL | 102 encodages + 2 témoins | **3/4 confirmées** : SPS/PPS 6/6, `NOVA5-40` (`+0,19` NEG, `+0,27` S2, `+0,43` S2p5, `-13,1 %` RAM sous 100 Mio sur 6/6, RD `+0,114`, `irl_02` `+1,61` NEG p5 / `+2,28` S2p5), `NOVA5-60` vs `prod_old` (`+1,76` NEG, `+2,58` S2p5, `<= 122,1 Mio`) ; H2 rejetée sur CPU `irl_06` (`-3,9 %`) |
| 023 | Fluidité IRL (`RIFE v4.6` GPU, `minterpolate`, `vidstab`) + aveugle | 18 encodages + 5 planches + 10/10 réponses | Découverte 30-en-60 (`49,9-72,4 %` figées, H1 rejetée) ; **H2 confirmée 5/5** (`flow_step_cv` `-44 %` à `-65 %`, à-coups `-84 %` à `-93 %`, chat fixe net `L1=1,53..1,81`) ; `vidstab` rejeté (H4) ; **aveugle humain `10/10` (`p = 0,00098`) : `8/8` `RIFE` vs duplication, `2/2` `RIFE` seul vs `vidstab`** |
| 024 | Affrontement 4 générations (H.264, HEVC 10b, AV1 SVT, VVC, NVENC) | 84 encodages (6000k & 3000k) + 3 planches | En 1 passe ABR IRL, `x264-nova` v5.1 (`96 Mio`, 4,2x-8,9x moins de RAM, **H3 confirmée**) domine les codecs CPU nouvelle génération en `S2`/`S2p5` (`75,53 / 70,16` à 3000k) ; le 10-bit écrase le banding nocturne `CAMBI` (64x avec `film-grain=8`) et `XPSNR Y` (`39,55 dB` VVC) ; `hevc_nvenc_10b` gagne le 6000k global (`94,02` NEG, `84,99` S2, `260 i/s`) |

### Nouvelles technologies prouvées (études 015 à 024)

- **Compression SIMD en mémoire + cache LRU `lowres[1..3]` (`x264-nova SLIM3/SLIM4`, étude 016)** : lève le verrou démontré par l'étude 014. Empaquetage SIMD pur sans codage entropique (`P2_16` 4 largeurs ou `BP16` 9 largeurs) + cache LRU de 8 à 12 emplacements pour `lowres[1..3]` (94 à 97 % de succès) + réutilisation des tampons (zéro `mmap/munmap`). Résultat : `-34,7 %` à `-55,6 %` de RAM x264, `132/132` flux identiques au bit près, débloquant `rc-lookahead=40` sous le budget mémoire de D (`la=20`).
- **Mise à l'échelle `zscale=filter=lanczos` (`libzimg`, étude 017)** : remplace `swscale` sur les flux 1080p -> 720p. `-11,0 %` `[-14,5 ; -9,2]` de CPU total sur la chaîne (5/5 extraits), `-1,0 %` RAM, qualité non inférieure (`dNEG 0,000`, `dS2 +0,068`, `dXPSNR +0,005`), SPS/PPS identiques 5/5.
- **Loi d'amplification du `steal` hyperviseur (étude 015)** : sur une VM partagée bridée à ~1 cœur effectif (`ibx-w5`), imposer `1/1` threads au lieu de `auto/auto` (6 threads) fait chuter `steal` de `59,1 %` à `7,5 %` et rend l'encodage seul `-4,2 %` plus rapide en durée murale tout en économisant `-13,3 %` CPU et `-27,5 %` RAM.
- **Frontière `x264-nova` complète (`NOVA-20`, `NOVA-40`, `NOVA-60`, étude 018)** : réunit `SLIM3/4` + `DUP` v2 + `QPADAPT` par tranche (`deblock=-1:-1`, `psy-rd=0.5:0.0` avec `h->mb.i_psy_rd` mis à jour uniquement quand `i_global_qp >= 25`) sur 8 extraits de 8 s et 6 métriques. `NOVA-20` réduit la RAM de `-32,2 %` à qualité légèrement supérieure à D ; `NOVA-40` gagne `+0,16` NEG (`+0,126` à débit égal sur 7/8 extraits), `+0,25` SSIMULACRA2, `+0,16` dB XPSNR, `+3,63` S2p5 sur `WITCHER3` et `+2,53` sur `CSGO`, tout en consommant `-9,7 %` de RAM en moins que D ; `NOVA-60` atteint `+5,66` S2p5 au-dessus de D (`+16,16` au-dessus de `prod_old`) sur `WITCHER3` sous `129,9 Mio` max. À `N = 4` encodages simultanés sur `na_Ns5v`, `4 x NOVA-40` produit `+16,5 %` de vidéo/s avec `-10,7 %` de RAM totale contre `4 x D_stock`. SPS/PPS identiques sur `8/8` extraits.

### Où va la mémoire

- Modèle validé (003) : images retenues = max(images B, anticipation) + threads - 1 + anticipation synchrone. En 720p, passer de 4 à 22 threads ajoute 217 Mio ; porter l'anticipation de 10 à 20 images en ajoute 33.
- Chaîne complète au réglage D (012) : 160 à 176 Mio, dont environ 120 pour x264. Le reste tient au décodeur et à la part fixe de ffmpeg. Les parts s'additionnent à 5 % près.
- Décodeur, de 1 à 8 threads : H.264 46 à 90 Mio, VP9 39 à 131, AV1 55 à 110. Le modèle par thread échoue sur l'AV1 (+24 %), cause non établie.
- Quatre encodages dans un seul processus : 8 à 9 % de mémoire en moins, soit 19 Mio par encodage ajouté. Non appliqué : une erreur peut arrêter tout le lot.

### Ce que donnerait un autre langage

- 63,4 à 65,9 % du temps de x264 se passe déjà dans l'assembleur (`CSGO` et `WITCHER3`). Le couper multiplie le CPU par 4,63 à 4,68.
- La fonction C la plus lourde fait 8 % : la rendre gratuite rapporterait 8 % au mieux.
- Couper l'assembleur change la mémoire de 2,5 %. La mémoire dépend des images retenues, donc des réglages.
- Pour Rust, rien n'a été mesuré ici. Indice extérieur : `rav1d`, portage Rust du décodeur `dav1d`, est environ 5 % plus lent que l'original selon ses auteurs.

## 5. Ce qui est mesurable

| Grandeur | Comment | Piège rencontré |
|---|---|---|
| Qualité moyenne, p5, p1, minimum | VMAF et VMAF NEG, images appariées par numéro | Images décalées ou étiquette de couleur différente : note fausse. Contrôle par copie sans perte et décalage d'une image |
| Fidélité | PSNR (Y, Cb, Cr), SSIM | Un réglage peut gagner en NEG et perdre en SSIM |
| Bandes dans les dégradés | CAMBI | |
| Débit moyen et pire fenêtre de 2 s | taille des paquets | La moyenne cache les pointes |
| Qualité à débit égal | interpolation sur la courbe CRF 17, 16, 15 | Pas d'extrapolation : 2 jeux sur 10 sortent de la courbe |
| Identité des en-têtes, du son et du flux | empreintes | |
| Mémoire engagée et résidente | pic par processus | Ne se comparent pas entre elles |
| Temps CPU et durée | compteurs du système | Durée sans valeur si la machine est partagée |
| Débit de la machine | encodages simultanés, 0,5 à 2 par processeur | Un encodage seul trompe sur les threads |
| Part d'assembleur, fonctions lourdes | profil d'exécution | Des fonctions `_asm` comptées d'abord comme du C |
| Temps processeur volé | `vmstat`, colonne `st` | Invisible si on ne le relève pas |
| Préférence d'un spectateur | comparaisons en aveugle, témoins abîmés exprès | Basculer entre deux images montre plus que regarder la chaîne |

Non mesuré : énergie, latence, bande passante mémoire, défauts de cache, rendu après le réencodage éventuel par la plateforme.

## 6. Pistes fermées

- CRF plus bas : mieux, mais plus de débit, et en-têtes différents.
- Préréglages `medium`, `slow`, `slower` : mieux, mais plus de CPU et de mémoire.
- Encodeur matériel NVENC : presque pas de CPU, mais plus du triple de mémoire et en-têtes différents.
- Décodage sur la carte graphique : 496 Mo au lieu de 175 (essai pilote).
- Force AQ de 0,5 ou 0,6 : gagne en NEG, perd en SSIM et en CAMBI.
- `chroma-me=0` : 1,3 % de CPU contre 0,03 à 0,04 dB de couleur.
- Options F, G et H de l'étude 010 : F rend 6,3 % de CPU mais perd 0,06 point, au-delà de la tolérance de 0,05 fixée d'avance ; G perd en SSIM ; H gagne 0,10 point, invisible.
- Codecs sans perte génériques de `ffmpeg` pour comprimer les images en attente (étude 014) : `utvideo`, `ffvhuff`, `magicyuv` et `ffv1` économisent 13 à 16 % de RAM chaîne mais coûtent `+14,4 %` à `+124,3 %` de CPU (résolu par le codec SIMD interne de l'étude 016).
- Prétraitements débruiteurs (`hqdn3d`, `atadenoise`) et `--nr 100..500` (exploratoire) : dégradent SSIMULACRA2 et XPSNR sur les jeux contraints (`WITCHER3`, `hqdn3d` `-1,28` S2) comme non contraints (`RUST`, `nr 100` `-1,24` S2, `-0,72` dB XPSNR).
- `qcomp` statique (`0,50` ou `0,75`, exploratoire) : piège dépendant du contenu (`0,50` gagne `+0,54` S2 sur `WITCHER3` mais perd `-2,90` S2 sur `RUST` ; `0,75` fait l'inverse).
- AQ par variance octile normalisée (`AQ4_norm`) et masquage temporel statique dans `mbtree_finish` (`TMASK`, exploratoire) : une fois le débit normalisé, gains quasi nuls (`-0,06` à `+0,06` S2).
- `psy-trellis > 0` (`psy-rd=1.0,0.15`, exploratoire) : modifie `i_chroma_qp_offset` dans le PPS (viole l'identité SPS/PPS). Seul `psy-rd=X,0.0` (ou mutation par tranche de `h->mb.i_psy_rd` dans `QPADAPT`) conserve un PPS identique octet pour octet.
- `NOVA_DUP` v1 sans garde d'ordre de codage (étude 017) : dégrade `-0,32` à `-1,30` NEG sur les tranches P de référence dont `fref[0]` n'est pas `t-1` (corrigé en v4.2).
- Micro-stabilisation plein cadre `vidstab` sur flux IRL avec chat superposé (étude 023) : rogne et décale le texte fixe (`L1 = 32,9..33,8`), coûte +106 à +740 kb/s et n'améliore pas les à-coups par rapport à `RIFE v4.6` seul (H4 rejetée).
- `RIFE v4.6` sur messages de chat qui défilent brusquement (étude 023) : le texte statique reste net (`L1 = 1,53..1,81`), mais un saut brutal de ligne de chat crée une déformation temporaire (`partA_irl_02_walk60_odd_f191.png`).
- `SVT-AV1` v4.3.0 avec `:mbr=` en mode VBR `rc=1` (étude 024) : rejeté par l'encodeur (`mbr` réservé au mode CRF) ; en 1 passe ABR IRL à 3000 kb/s, H1 (gain >= +2 NEG / +3 S2 p5 pour AV1/VVC vs `x264-nova` v5.1) est rejetée sur la médiane malgré un gain de 64x sur le banding nocturne `CAMBI`.

## 7. Limites et erreurs

- **La qualité est jugée par des modèles.** La littérature place l'écart visible entre 2 et 6 points de VMAF : le gain moyen peut rester invisible, et l'étude 013 ne l'a pas vu. Elle ne prouve pas l'égalité : un seul spectateur, 16 comparaisons.
- Corpus élargi mais borné : 8 vidéos réelles, 10 jeux publics Xiph et 6 streams IRL réels anonymisés (études 020 à 024). Asymétrie de mesure dans l'étude 024 (H.264 sous WSL2 `MaxRSS` vs codecs suivants sous Windows `PeakWorkingSetSize`).
- 006 prévoyait 11 vidéos : 2 effacées par la production, 1 non mesurée. Une des 8 a été mesurée sur machine occupée ; sans elle, les verdicts de CPU et de mémoire ne changent pas.
- Le nombre de threads règle aussi la **priorité** entre encodages voisins : sur le PC plein, 2,7 processeurs obtenus à 4 threads contre 0,8 à 1 thread. Les études sur lots homogènes ne le montraient pas.
- Choisir les meilleures options sur 4 jeux (008) avait gonflé leurs gains : ils ne se retrouvent pas sur 6 jeux neufs (010).
- Articles et codes lus par extraits, pas en entier (liste dans `THESE.md`).
- Dans 011, la cause du flux différent sans assembleur n'est pas établie. Dans 009, celle de la baisse du gain de CPU de 12 à 3,5 % à machine saturée non plus.

Les autres erreurs et mesures perdues sont dans `JOURNAL.md`.

## 8. Questions ouvertes, par intérêt

1. Plusieurs spectateurs verraient-ils le gain sur les images les plus abîmées (`p5`), là où `NOVA-60` gagne jusqu'à `+16,16` S2 p5 (`WITCHER3`) et `+7,69` (`CSGO`) contre `prod_old`, et préféreraient-ils `RIFE v4.6` en fluidité IRL ? (kits aveugles prêts : étude 019 sur `127.0.0.1:8843`, étude 023 sur `127.0.0.1:8844`).
2. ~~Quel nombre de threads sur une machine louée à 4 processeurs, avec du temps volé ?~~ **Résolu (étude 015)** : `1/1` seul, -4,2 % durée, -13,3 % CPU, -27,5 % RAM, `steal` 59,1 % -> 7,5 %.
3. ~~Peut-on ne garder que la version réduite des images en attente, ou les comprimer ?~~ **Résolu (études 014 et 016)** : non avec des codecs ffmpeg génériques (+14 à +124 % CPU), **oui** dans `x264-nova SLIM3/SLIM4` (-34,7 à -55,6 % RAM x264, +4,3 % CPU, 132/132 bit-exact).
4. ~~Les conclusions de 011 tiennent-elles sur un second jeu ?~~ **Résolu (étude 011)** : tous les verdicts confirmés sur `WITCHER3`.
5. Un seul processus pour plusieurs encodages, sans qu'une erreur arrête le lot ?
6. Pourquoi la mémoire du décodeur AV1 ne suit-elle pas le nombre de threads ?
7. Intégration de `x264-nova` dans une compilation dédiée de `ffmpeg` pour la production (hors périmètre tant que kil n'approuve pas le déploiement).

## 9. Refaire

`PROTOCOLE.md` donne les règles : hypothèses publiées avant la mesure, témoin dans chaque bloc, rien de jeté. Chaque dossier de `studies/` contient son plan, son code et ses résultats. Les mesures brutes sont versionnées : `raw.jsonl` pour 001 à 006 et 012, `data/<jeu>.jsonl` pour 008 à 011. Les extraits vidéo de 001 à 006 ne sont pas distribués ; ceux de 009 viennent du corpus Twitch publié par Xiph.

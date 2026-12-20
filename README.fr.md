# resource-lab

[English version](README.md)

**Avis et pistes de recherche bienvenus :** je recherche des retours critiques, des contre-exemples et de nouvelles pistes sur cette thèse, et je suis ouvert à tout (méthodologie, code C/SIMD, évaluation perceptuelle ou approches totalement différentes). Passe par les [Discussions](https://github.com/kilworks/resource-lab/discussions) ou ouvre une [Issue](https://github.com/kilworks/resource-lab/issues/new?template=peer-review.md).

Thèse empirique d'encodage vidéo H.264 / x264 autour d'une question unique : sous contraintes strictes de production en direct (en-têtes SPS/PPS identiques octet pour octet d'une pièce à l'autre dans une session RTMP continue, 1280x720p60, image clé fixe toutes les 2 s, CRF 17 plafonné à 6000 kb/s / tampon VBV 12000 kb, son AAC 160 kb/s inchangé), peut-on augmenter la qualité perceptuelle tout en consommant moins de CPU et moins de mémoire, et passer à l'échelle sur plusieurs encodages simultanés ?

Chaque étude dans `studies/` suit [PROTOCOLE.md](PROTOCOLE.md) : hypothèses et seuils de réfutation préenregistrés et versionnés dans git avant toute mesure, témoins de mesure (copie sans perte et décalage d'une image), blocs tirés au sort, médianes appariées avec intervalles de confiance bootstrap à 95 %, et journaux bruts JSONL conservés intégralement sans écarter d'échec.

## Technologies prouvées et résultats clés

### 1. `x264-nova SLIM` : compression SIMD en mémoire de l'anticipation + cache LRU `lowres[1..3]` (Étude 016)

L'étude 003 a modélisé depuis le source la mémoire de x264 en 720p : 3,25 Mio par image en attente (1,58 Mio de pixels pleine résolution, 1,24 Mio de quatre plans réduits `lowres[0..3]`, 0,43 Mio d'annexes). L'étude 014 a démontré que les codecs sans perte génériques de FFmpeg (`utvideo`, `ffvhuff`, `magicyuv`, `ffv1`) coûtent `+14,4 %` à `+124,3 %` de CPU et ne sont pas rentables.

`x264-nova` ([nova/nova.h](nova/nova.h), [nova/build_nova.py](nova/build_nova.py)) lève les deux verrous directement dans x264 sans codage entropique :

- Compactage SIMD pur sans perte par différence verticale et repliage zigzag des images `fenc` en attente (`P2_16` 4 largeurs pour `SLIM=3` ; `BP16` 9 largeurs 0..8 bits pour `SLIM=4`) avec réutilisation des tampons par emplacement (zéro `mmap/munmap` en régime établi).
- Cache LRU de 8 à 12 emplacements pour les plans demi-pixellaires `lowres[1..3]` (92 à 97 % de succès), n'allouant que `lowres[0]` par image en attente et régénérant `lowres[1..3]` au bit près en cas de défaut.
- Triangle supérieur seul de `lowres_costs` et bornage VBV de `out.i_bitstream` / `nal_buffer`.

Confirmé sur 192 encodages et 6 extraits (3 flux réels de production, 3 jeux Twitch Xiph), **132/132 empreintes MD5 identiques au bit près** à x264 standard (4 hypothèses sur 4 confirmées) :

| `rc-lookahead` | Mode | MaxRSS x264 (Mio) | RAM vs standard | CPU vs standard | Succès LRU | Bit-exact |
|---|---|---|---|---|---|---|
| 20 | `stock` | 107,7 | 0,0 % | 0,0 % | n/a | réf. |
| 20 | `SLIM3` (`P2_16` + LRU) | 70,3 | **-34,7 %** [-38,2 ; -28,9] | **+4,3 %** [+3,5 ; +5,0] | 96,9 % | 18/18 |
| 20 | `SLIM4` (`BP16` + LRU) | 68,3 | **-36,6 %** [-39,2 ; -32,3] | +6,7 % [+6,5 ; +8,6] | 96,9 % | 18/18 |
| 40 | `SLIM4` | 92,6 | **-45,9 %** (inférieur à `stock la=20` sur 6/6) | +7,0 % [+6,3 ; +9,9] | 95,1 % | 18/18 |
| 60 | `SLIM4` | 114,9 | **-51,1 %** [-54,7 ; -45,9] | +7,7 % [+6,9 ; +10,2] | 94,1 % | 18/18 |
| 100 | `SLIM4` | 160,2 | **-55,6 %** [-59,7 ; -50,2] | +8,6 % [+7,0 ; +9,4] | 92,1 % | 6/6 |

### 2. Loi d'amplification du `steal` hyperviseur sur VM partagée (Étude 015)

Mesuré sur une VM louée 4 vCPU (`ibx-w5`, 88 essais, 4 extraits réels). À rebours de l'hypothèse préenregistrée H4 (qui prévoyait une durée doublée), imposer `1/1` (décodeur/x264) au lieu de `auto/auto` (6 threads x264) rend l'encodage seul **plus rapide en durée murale sur 4 extraits sur 4** :

| Condition (décodeur/x264) | Durée murale | CPU | MaxRSS | `steal` hyperviseur | `dVMAF NEG` |
|---|---|---|---|---|---|
| `auto/auto` (6 threads x264) | 0,0 % | 0,0 % | 0,0 % | 59,1 % | 0,000 |
| `1/2` | -1,1 % | -7,4 % | -23,7 % | 25,9 % | -0,003..-0,001 |
| **`1/1`** | **-4,2 %** (-3,8 à -5,2 %, 4/4) | **-13,3 %** (4/4) | **-27,5 %** (4/4) | **7,5 %** | -0,004..-0,001 |

Lorsque l'hôte bride une VM autour d'un équivalent d'un cœur physique, le multi-threading réveille tous les vCPU ensemble et déclenche 59 % de temps volé (`steal`) en plus du surcoût de synchronisation. Passer à `1/1` ramène le `steal` à 7,5 % et gagne à la fois sur la durée, le CPU et la mémoire.

### 3. Mise à l'échelle `zscale` (`libzimg`) et raccourci doublons en ordre de codage (Étude 017)

- **`zscale=1280:720:filter=lanczos` contre `scale=1280:720:flags=lanczos`** sur 5 flux réels 1080p (évaluation non circulaire contre le maître 1080p sans perte via remontée neutre `spline36`) : **-11,0 % de CPU total chaîne** `[-14,5 ; -9,2]` (5/5), -1,0 % RAM, `dNEG = 0,000`, `dSSIMULACRA2 = +0,068`, `dXPSNR = +0,005`, SPS/PPS identiques 5/5. Confirmé et retenu.
- **`X264_NOVA_DUP=1`** : l'étude 017 a rejeté la v1 (test en ordre d'affichage) après avoir détecté une perte de -0,32 à -1,30 VMAF NEG sur les tranches P de référence dont `fref[0]` en ordre de codage était `t-3`/`t-4` au lieu de `t-1`. La vérification de présence en ordre de codage (`fref[0][ri]->i_frame == fenc->i_frame - 1`) dans `x264-nova` v4.2 supprime la régression (`dNEG = -0,027..-0,002`, `dSSIMULACRA2 = -0,029..+0,004`) tout en conservant **-15,2 % à -21,3 % de CPU** et **-0,8 % à -4,0 % de débit** sur 4/4 flux 30 -> 60 i/s.

### 4. Réglage de base `D` et bornes du langage (Études 001 à 013)

- **Réglage `D`** (`threads=1`, `sync-lookahead=0`, `rc-lookahead=20`, `trellis=1`, `me=dia`, `aq-strength=0.8`) contre l'ancien réglage 4 threads : VMAF NEG +1,54 (8/8 extraits réels, étude 006) et +1,90 / p5 +4,53 (10/10 jeux, étude 009), CPU -12 à -20 %, RAM -12 à -13 %, SPS/PPS identiques 100 %. Test en aveugle généraliste (étude 013, 1 spectateur, 16 comparaisons) : 9/16, pas de différence visible démontrée en moyenne.
- **Assembleur et Rust (Étude 011, 2/2 jeux `CSGO` et `WITCHER3`)** : 63,4 à 65,9 % du temps est déjà en assembleur ; le couper multiplie le CPU par 4,63 à 4,68 mais ne change la RAM que de 2,5 à 2,9 %. La fonction C la plus lourde (`x264_8_me_search_ref`) pèse 7,4 à 9,0 %.

### 5. Frontière `x264-nova` et preuve visuelle sur les pires 5 % (`p5`) (Études 018 et 019)

**Étude 018** (172 essais sur 8 extraits de 8 s / 4 GOP complets, 6 métriques perceptuelles, courbe RD à débit égal et échelle parallèle `N = 1, 2, 4`) réunit `SLIM3/4`, `DUP` v2 en ordre de codage et `QPADAPT` par tranche (`deblock=-1:-1`, `psy-rd=0.5:0.0` avec `h->mb.i_psy_rd` mis à jour uniquement sur les images contraintes VBV `QP >= 25`) :

| Config (médiane sur 8 extraits vs `D_stock`) | `dVMAF NEG` | `dNEG p5` | `dSSIMULACRA2` | `dS2 p5` | `dXPSNR Y` | MaxRSS % | SPS/PPS |
|---|---|---|---|---|---|---|---|
| `prod_old` (ancien 4 threads) | -1,54 | -1,65 | -2,30 | -2,56 | -0,53 dB | +9,3 % | 8/8 |
| `D_stock` (référence) | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 dB | 0,0 % | 8/8 |
| **`NOVA-20`** (`SLIM3`, `la=20`) | **+0,03** | **+0,07** | **+0,01** | **+0,23** | **+0,03 dB** | **-32,2 %** [-34,8 ; -28,1] | **8/8** |
| **`NOVA-40`** (`SLIM3`, `la=40`) | **+0,16** (+0,126 RD) | **+0,13** | **+0,25** | **+0,35** | **+0,16 dB** | **-9,7 %** [-11,3 ; +0,8] | **8/8** |
| **`NOVA-60`** (`SLIM4`, `la=60`) | **+0,20** | **+0,15** | **+0,28** | **+0,34** | **+0,17 dB** | +8,3 % (max 129,9 Mio) | **8/8** |

- **Qualité à débit égal (`NOVA-40` sur courbe RD de `D_stock` CRF 17/16/15)** : positive sur 7/8 extraits, médiane **+0,126 VMAF NEG** (`WITCHER3 >= +0,492`, `CSGO +0,333`, `DOTA2 +0,143`, `na_Ns5v >= +0,139`).
- **Jeux contraints VBV sur les pires 5 % (`p5`)** : `NOVA-60` gagne **+5,66 SSIMULACRA2 p5 contre `D_stock`** et **+16,16 contre `prod_old`** sur `WITCHER3` (à débit -0,2 % plus bas et pic 2 s réduit de `8182k` à `7890k`), et **+4,42 contre `D_stock`** (+7,69 contre `prod_old`) sur `CSGO`.
- **Passage à l'échelle (`N = 4` encodages simultanés)** : sur `na_Ns5v` (30 -> 60 i/s), `4 x NOVA-20` atteint **+16,4 % de débit pour -34,5 % de RAM totale** et `4 x NOVA-40` atteint **+16,5 % de débit pour -10,7 % de RAM totale** contre `4 x D_stock`.
- **Verdicts préenregistrés** : H2, H3 et H4 confirmées ; H1 rejetée sur la pointe initiale `vbv-init=0.9` des 2 premières secondes (également présente sur `prod_old` à `8977k` et `D_stock` à `8932k`, réduite à `8604k`/`8555k` par `NOVA-40`/`NOVA-60`) ; H5 manquée de 2 points sur le seul `WITCHER3` en `SLIM3` (comblé par `SLIM4` dans l'étude 016).

**Étude 019** (planches zoomées 2x sans interpolation sur les pires 5 % + banc en aveugle 18 essais prêt via `studies/019-preuve-visuelle-p5/serve.py`) :

| `WITCHER3` image #235 (`prod_old` 71,53 -> `D` 82,52 -> `NOVA-60` 85,67 VMAF NEG) | `CSGO` image #469 (`prod_old` 84,85 -> `D` 89,86 -> `NOVA-60` 95,10 VMAF NEG) |
|---|---|
| ![WITCHER3 p5 zoom 2x](studies/019-preuve-visuelle-p5/crops/WITCHER3_p5_zoom2x.png) | ![CSGO p5 zoom 2x](studies/019-preuve-visuelle-p5/crops/CSGO_p5_zoom2x.png) |

## Structure du dépôt

- [THESE.md](THESE.md) : question centrale, état de l'art, chapitres 1 à 15, conditions de réfutation
- [DOSSIER.md](DOSSIER.md) : synthèse autonome de tous les résultats, pistes fermées et questions ouvertes
- [PROTOCOLE.md](PROTOCOLE.md) : règles suivies par chaque étude
- [JOURNAL.md](JOURNAL.md) : critiques, erreurs de banc attrapées par les témoins et pistes mortes
- [nova/](nova/README.md) : code C/SIMD de `x264-nova` (`nova.h`) et script de compilation (`build_nova.py`)
- [tools/ssimu2-yuv/](tools/ssimu2-yuv/README.md) : CLI Rust multi-thread SSIMULACRA2 utilisé dans les études 017 et 018
- `studies/001-*` à `studies/019-*` : `PREENREGISTREMENT.md`, scripts, données brutes (`raw.jsonl` / `data/*.jsonl`) et `RESULTATS.md`
- `lab/` : moteur d'exécution (`run.py`), analyse (`analyse.py`) et orchestrateur VM (`vm.py`)
- [CITATION.cff](CITATION.cff) et [LICENSE](LICENSE) (`MITNC-1.0`, code source disponible)

## Reproduire

Compiler `x264-nova` sous Linux / WSL2 (`gcc`, `nasm >= 2.13` et un clone de `x264`) :

```bash
python3 nova/build_nova.py /chemin/vers/x264 /chemin/vers/x264-nova
```

Relancer les analyses à partir des données brutes versionnées :

```bash
python studies/015-threads-instabox/analyse.py
python studies/016-slim-lookahead/analyse.py
python studies/017-zscale-et-doublons/analyse.py
python studies/018-nova-frontiere/analyse.py
python studies/011-langage/show.py
```

Les extraits de jeux publics viennent du corpus Twitch publié par Xiph ; les extraits privés de production des études 001, 004 à 006, 015 et 017 ne sont pas redistribués.

## Relecture critique et réplication

Les critiques méthodologiques, contre-exemples et réplications indépendantes sur d'autres processeurs ou corpus vidéo sont les bienvenus via GitHub Discussions ou le modèle [Peer Review](.github/ISSUE_TEMPLATE/peer-review.md). Les résultats négatifs et hypothèses réfutées sont conservés au même titre que les confirmations.

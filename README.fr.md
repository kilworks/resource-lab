# resource-lab : mieux encoder avec moins (thèse empirique H.264 / x264, `x264-nova`, fluidité IRL et 4 générations de codecs)

[English](README.md) | [Français](README.fr.md) | [简体中文](README.zh-CN.md)

> **Appel à retours critiques, contre-exemples et nouvelles pistes de recherche**
>
> Je cherche activement des revues méthodologiques, des critiques techniques, des contre-exemples reproductibles, des réplications sur d'autres architectures CPU/GPU et de nouvelles directions de recherche autour de cette thèse. Tout angle est bienvenu : protocole expérimental, code C/SIMD AVX2/AVX-512, contrôle de débit VBV, évaluation perceptuelle humaine, prétraitement temporel ou approches radicalement différentes.
>
> - Ouvrir un échange ouvert : [GitHub Discussions](https://github.com/kilworks/resource-lab/discussions)
> - Signaler un biais, un bug ou partager une réplication : [modèle d'issue Peer Review](.github/ISSUE_TEMPLATE/peer-review.md)
>
> Les résultats négatifs, hypothèses rejetées, erreurs de mesure et pistes mortes sont conservés intégralement dans le dépôt au même titre que les confirmations.

---

Thèse empirique d'ingénierie système et de compression vidéo autour d'une question unique : **sous contraintes strictes de diffusion H.264 en continu** (en-têtes SPS/PPS identiques octet pour octet d'une pièce à l'autre dans une session RTMP ouverte, 1280x720 à 60 images par seconde, image clé fixe toutes les 2 s, CRF 17 plafonné à 6000 kb/s avec tampon VBV 12000 kb, son AAC 160 kb/s inchangé), peut-on **augmenter la qualité perceptuelle** tout en consommant **moins de CPU et moins de mémoire**, et **passer à l'échelle** sur des encodages concurrents ainsi que sur des flux IRL mobiles réels ?

Ce document rassemble l'intégralité des résultats vérifiés des **24 études (`001` à `024`)**, les **10 figures matplotlib générées directement depuis les journaux bruts**, l'ensemble des **planches visuelles 2x** (jeux `p5`, interpolation RIFE/vidstab, affrontement 4 générations à 3000 kb/s), l'architecture complète de `x264-nova` v5.1, les hypothèses rejetées, les bugs de banc interceptés par nos témoins et un guide complet de reproduction.

### Synthèse exécutive en un coup d'oeil

| Axe de résultat | Configuration mesurée | Gain principal vérifié (contre la référence) | Contrepartie / limite connue | Source |
|---|---|---|---|---|
| **Réglage de base `D`** | `threads=1`, `sync-lookahead=0`, `la=20`, `trellis=1`, `me=dia`, `aq=0.8` | `+1,54` NEG (8/8 vidéos), `+1,90` NEG / `+4,53` p5 (10/10 jeux), `-12 à -20 %` CPU, `-12 à -13 %` RAM, SPS/PPS 100 % identiques | Durée d'un encodage isolé `+147 %` (PC 24 threads) / `+5,7 %` (Linux) ; gain moyen non démontré à l'oeil en aveugle (`9/16`) | Études `006`, `009`, `013` |
| **Loi du `steal` hyperviseur** | `1/1` threads (décodeur/x264) vs `auto/auto` (6 threads) sur VM 4 vCPU | `steal` `59,1 % -> 7,5 %`, durée murale **`-4,2 %` (4/4)**, CPU **`-13,3 %`**, RAM **`-27,5 %`**, `dNEG >= -0,004` | Au-delà de 1 encodage, la VM sature le même plafond physique (`4 x 1/1` : `steal = 74,6 %`, débit `+3,2 %` pour 875 Mio) | Étude `015` |
| **Mémoire `SLIM5` bit-exact** | `BP16-FOR` AVX-512 Zen 5 + cache LRU `lowres[1..3]` (`x264-nova` v5.1) | RAM x264 **`-36,2 %` (`la=20`), `-45,8 %` (`la=40`), `-51,2 %` (`la=60`), `-55,9 %` (`la=100`)**, CPU `+3,4 à +4,1 %`, **100 % MD5 identique** | Nécessite AVX-512 F/BW/VL pour le surcoût minimal (`SLIM4` SSE4.1 reste à `+6,4..+7,5 %`) ; `-ffp-contract=off` obligatoire | Études `016`, `021` |
| **Pipeline `zscale` + `DUP` v2** | `zscale=filter=lanczos` (`libzimg`) + garde L0 `fref[0]` en ordre de codage | `zscale` : **`-11,0 %` CPU chaîne (5/5 1080p)**, `dS2 +0,068` ; `DUP` v2 : **`-15,2 à -21,3 %` CPU (4/4 30->60)**, `dNEG >= -0,027` | `DUP` v1 sans garde d'ordre de codage perdait `-0,32` à `-1,30` NEG (corrigé en v4.2) | Étude `017` |
| **Frontière `NOVA-40 / NOVA-60`** | `SLIM3/4` + `DUP` v2 + `QPADAPT` sur 8 extraits (jeux + prod) | `NOVA-40` : `+0,16` NEG (`+0,126` RD sur 7/8), `+0,25` S2, `-9,7 %` RAM ; `NOVA-60` : **`+5,66` S2 p5 vs D (`+16,16` vs `prod_old`)** sur `WITCHER3` | Pic initial `vbv-init=0.9` > 8000 kb/s sur 3 jeux (également chez `prod_old` 8977k et `D_stock` 8932k, abaissé à 8555k par `NOVA-60`) | Études `018`, `019` |
| **Échelle parallèle `N = 4`** | 4 encodages simultanés sur `na_Ns5v` (30 -> 60 i/s) | `4 x NOVA-20` : **`+16,4 %` débit / `-34,5 %` RAM** ; `4 x NOVA-40` : **`+16,5 %` débit / `-10,7 %` RAM** | Sur `WITCHER3` bruité en `SLIM3`, écart de 2 pts sur H5 (comblé par `SLIM4`/`SLIM5`) | Études `016`, `018` |
| **Frontière IRL `x264-nova` v5.1** | `SLIM5` + `DUP` v2 + `QPADAPT` + `ADAPTME` + `VBVGUARD` sur 6 IRL réels | `NOVA5-40` : `+0,19` NEG, `+0,27` S2, `+0,43` S2 p5, **`-13,1 %` RAM (< 100 Mio sur 6/6)**, RD `+0,114`, `0/0` faux positif scène fixe | CPU `NOVA5-40` `+7,5 %` médiane (jusqu'à `+38,7 %` sur `irl_02_walk60`, `NOVA5-60` `+20,1 %` / `+62,6 %`) ; `irl_06_street30` CPU `NOVA5-20` `-3,9 %` (H2 rejetée sur seuil `-12 %`) | Études `020`, `022` |
| **Fluidité IRL `RIFE v4.6` GPU** | `rife-ncnn-vulkan` v4.6 vs `fps=60` (duplication) et `vidstab` | Découverte **30-en-60** (`49,9 à 72,4 %` figées sur sources « 60 i/s ») ; `flow_step_cv` **`-44,2 à -64,8 %` (5/5)**, à-coups **`-83,7 à -93,1 %`**, chat fixe net `L1=1,53..1,81` ; **aveugle humain `10/10` (`p = 0,00098` : `8/8` vs dup, `2/2` vs vidstab)** | Déformation temporaire du chat défilant (`irl_02_walk60`) ; `vidstab` plein cadre rejeté (`L1=32,90..33,76`, rogne le chat) | Étude `023` |
| **4 générations de codecs (IRL)** | H.264, HEVC 10b, AV1 SVT (`p8`, `p6+FG`), VVC (`VVenC`), NVENC 10b | En 1 passe ABR 3000k : `x264-nova` v5.1 **`95,7 Mio`** (4,2x à 8,9x moins de RAM) et **#1 CPU en S2/S2 p5** (`75,53 / 70,16`) ; 10-bit réduit `CAMBI` nuit **64x** (`11,61 -> 0,182`) ; NVENC 10b #1 global à 6000k (`94,02` NEG, `260,5 i/s`) | `vvc_vvenc_faster` reste hors temps réel (`16,8 à 29,4 i/s`) ; SVT-AV1 exige `709 à 859 Mio` de RAM | Étude `024` |

---

## Table des matières

- [1. Problème industriel, contraintes fixes et méthodologie](#1-problème-industriel-contraintes-fixes-et-méthodologie)
  - [1.1 Contraintes de production non négociables](#11-contraintes-de-production-non-négociables)
  - [1.2 Protocole expérimental et témoins instrumentaux](#12-protocole-expérimental-et-témoins-instrumentaux)
  - [1.3 Arsenal de métriques mesurées et non mesurées](#13-arsenal-de-métriques-mesurées-et-non-mesurées)
- [2. Tableau maître des 24 études (001 à 024)](#2-tableau-maître-des-24-études-001-à-024)
- [3. Anatomie mémoire de x264, bornes du langage et codecs génériques (Études 001, 002, 003, 011, 012, 014)](#3-anatomie-mémoire-de-x264-bornes-du-langage-et-codecs-génériques-études-001-002-003-011-012-014)
  - [3.1 Identité binaire à mémoire réduite (Étude 001)](#31-identité-binaire-à-mémoire-réduite-étude-001)
  - [3.2 Étude satellite : duplication des serveurs Playwright MCP (Étude 002)](#32-étude-satellite--duplication-des-serveurs-playwright-mcp-étude-002)
  - [3.3 Modèle analytique de mémoire x264 prédit depuis le source (Étude 003)](#33-modèle-analytique-de-mémoire-x264-prédit-depuis-le-source-étude-003)
  - [3.4 Décomposition chaîne complète, décodeurs et multi-flux (Étude 012)](#34-décomposition-chaîne-complète-décodeurs-et-multi-flux-étude-012)
  - [3.5 Le langage : assembleur, C et Rust ne résolvent pas la mémoire (Étude 011)](#35-le-langage--assembleur-c-et-rust-ne-résolvent-pas-la-mémoire-étude-011)
  - [3.6 Pourquoi les codecs sans perte génériques de FFmpeg échouent (Étude 014)](#36-pourquoi-les-codecs-sans-perte-génériques-de-ffmpeg-échouent-étude-014)
- [4. Du réglage historique au profil `D`, réplication multi-CPU et test en aveugle (Études 004 à 010, 013)](#4-du-réglage-historique-au-profil-d-réplication-multi-cpu-et-test-en-aveugle-études-004-à-010-013)
  - [4.1 Criblage et combinaisons exploratoires (Études 004 et 005)](#41-criblage-et-combinaisons-exploratoires-études-004-et-005)
  - [4.2 Confirmation sur flux réels de production (Étude 006)](#42-confirmation-sur-flux-réels-de-production-étude-006)
  - [4.3 Réplication multi-machines et passage à l'échelle (Études 007 et 009)](#43-réplication-multi-machines-et-passage-à-léchelle-études-007-et-009)
  - [4.4 Effet de priorité des threads sous Windows (incident de production)](#44-effet-de-priorité-des-threads-sous-windows-incident-de-production)
  - [4.5 Affinage autour de `D` et échec instructif du sur-ajustement (Études 008 et 010)](#45-affinage-autour-de-d-et-échec-instructif-du-sur-ajustement-études-008-et-010)
  - [4.6 Ce que l'oeil voit en moyenne : test en aveugle généraliste (Étude 013)](#46-ce-que-loeil-voit-en-moyenne--test-en-aveugle-généraliste-étude-013)
- [5. Loi d'amplification du `steal` hyperviseur sur VM partagée (Étude 015)](#5-loi-damplification-du-steal-hyperviseur-sur-vm-partagée-étude-015)
- [6. Architecture `x264-nova` : `SLIM1..5`, AVX-512 `BP16-FOR` et piège GCC FMA (Études 016 et 021)](#6-architecture-x264-nova--slim15-avx-512-bp16-for-et-piège-gcc-fma-études-016-et-021)
  - [6.1 Vue d'ensemble des 5 générations `SLIM` et gestion mémoire interne](#61-vue-densemble-des-5-générations-slim-et-gestion-mémoire-interne)
  - [6.2 Validation et ablation `SLIM2`, `SLIM3`, `SLIM4` (Étude 016)](#62-validation-et-ablation-slim2-slim3-slim4-étude-016)
  - [6.3 Prédicteur hybride `BP16-FOR` AVX-512 Zen 5 (`SLIM5`, Étude 021)](#63-prédicteur-hybride-bp16-for-avx-512-zen-5-slim5-étude-021)
  - [6.4 Autopsie du piège GCC `-mavx512f` FMA dans `ratecontrol.c` (v5.0 vers v5.1)](#64-autopsie-du-piège-gcc--mavx512f-fma-dans-ratecontrolc-v50-vers-v51)
- [7. Pipeline `zscale`, piège `DUP` en ordre de codage et extensions par tranche (Étude 017)](#7-pipeline-zscale-piège-dup-en-ordre-de-codage-et-extensions-par-tranche-étude-017)
  - [7.1 `zscale=filter=lanczos` (`libzimg`) contre `scale=flags=lanczos` (Partie A)](#71-zscalefilterlanczos-libzimg-contre-scaleflagslanczos-partie-a)
  - [7.2 `X264_NOVA_DUP` : rejet de la v1 et correctif de 3 lignes v4.2 (Partie B)](#72-x264_nova_dup--rejet-de-la-v1-et-correctif-de-3-lignes-v42-partie-b)
  - [7.3 Extensions perceptuelles par tranche : `QPADAPT`, `ADAPTME`, `VBVGUARD`](#73-extensions-perceptuelles-par-tranche--qpadapt-adaptme-vbvguard)
- [8. Frontière de Pareto `x264-nova`, passage à l'échelle et preuve visuelle `p5` (Études 018 et 019)](#8-frontière-de-pareto-x264-nova-passage-à-léchelle-et-preuve-visuelle-p5-études-018-et-019)
  - [8.1 Résultats agrégés, détail par extrait et courbes RD (Étude 018)](#81-résultats-agrégés-détail-par-extrait-et-courbes-rd-étude-018)
  - [8.2 Passage à l'échelle parallèle `N = 1, 2, 4` (Étude 018, Partie 2)](#82-passage-à-léchelle-parallèle-n--1-2-4-étude-018-partie-2)
  - [8.3 Planches zoomées 2x sur les 5 % d'images les plus abîmées (Étude 019)](#83-planches-zoomées-2x-sur-les-5--dimages-les-plus-abîmées-étude-019)
- [9. Streams IRL réels : caractérisation du corpus et frontière `x264-nova` v5.1 (Études 020 et 022)](#9-streams-irl-réels--caractérisation-du-corpus-et-frontière-x264-nova-v51-études-020-et-022)
  - [9.1 Profil physique des 6 extraits IRL anonymisés (Étude 020)](#91-profil-physique-des-6-extraits-irl-anonymisés-étude-020)
  - [9.2 Frontière `NOVA5-20`, `NOVA5-40`, `NOVA5-60` sur IRL (Étude 022)](#92-frontière-nova5-20-nova5-40-nova5-60-sur-irl-étude-022)
- [10. Découverte du « faux 60 i/s » IRL, fluidité `RIFE v4.6` GPU et rejet de `vidstab` (Étude 023)](#10-découverte-du--faux-60-is--irl-fluidité-rife-v46-gpu-et-rejet-de-vidstab-étude-023)
  - [10.1 Découverte majeure : 50 % à 72 % d'images figées dans les sources « 60 i/s »](#101-découverte-majeure--50--à-72--dimages-figées-dans-les-sources--60-is-)
  - [10.2 Partie A : décimation 60 -> 30 -> 60 i/s (`dup`, `blend_50`, `minterpolate`, `RIFE v4.6`)](#102-partie-a--décimation-60---30---60-is-dup-blend_50-minterpolate-rife-v46)
  - [10.3 Partie B : flux mobiles natifs 30 i/s et piège des surimpressions chat](#103-partie-b--flux-mobiles-natifs-30-is-et-piège-des-surimpressions-chat)
  - [10.4 Inspection visuelle des recadrages 2x (5 planches)](#104-inspection-visuelle-des-recadrages-2x-5-planches)
- [11. Affrontement de 4 générations de codecs sur corpus IRL réel (Étude 024)](#11-affrontement-de-4-générations-de-codecs-sur-corpus-irl-réel-étude-024)
  - [11.1 Régime 6000 kb/s (plafond diffusion actuelle)](#111-régime-6000-kbs-plafond-diffusion-actuelle)
  - [11.2 Régime 3000 kb/s (stress test demi-débit)](#112-régime-3000-kbs-stress-test-demi-débit)
  - [11.3 Focus basse lumière nocturne (`irl_03_night60` : 10 bits et `film-grain=8`)](#113-focus-basse-lumière-nocturne-irl_03_night60--10-bits-et-film-grain8)
  - [11.4 Planches comparatives visuelles à 3000 kb/s](#114-planches-comparatives-visuelles-à-3000-kbs)
- [12. Catalogue complet des hypothèses rejetées, pistes fermées et bugs de banc attrapés](#12-catalogue-complet-des-hypothèses-rejetées-pistes-fermées-et-bugs-de-banc-attrapés)
  - [12.1 Hypothèses préenregistrées rejetées ou partielles](#121-hypothèses-préenregistrées-rejetées-ou-partielles)
  - [12.2 Pistes exploratoires et techniques définitivement fermées](#122-pistes-exploratoires-et-techniques-définitivement-fermées)
  - [12.3 Bugs de banc, de conteneur et de compilateur interceptés par nos témoins](#123-bugs-de-banc-de-conteneur-et-de-compilateur-interceptés-par-nos-témoins)
- [13. État en production, menaces à la validité et questions ouvertes](#13-état-en-production-menaces-à-la-validité-et-questions-ouvertes)
- [14. Guide complet de reproduction et référence technique](#14-guide-complet-de-reproduction-et-référence-technique)
  - [14.1 Compilation de `x264-nova` v5.1 et de `ssimu2-yuv`](#141-compilation-de-x264-nova-v51-et-de-ssimu2-yuv)
  - [14.2 Référence des variables d'environnement `x264-nova`](#142-référence-des-variables-denvironnement-x264-nova)
  - [14.3 Régénération des 10 figures et exécution des analyses](#143-régénération-des-10-figures-et-exécution-des-analyses)
  - [14.4 Serveurs de tests en aveugle (ports `8843` et `8844`)](#144-serveurs-de-tests-en-aveugle-ports-8843-et-8844)
  - [14.5 Structure du dépôt, sources, licence et citation](#145-structure-du-dépôt-sources-licence-et-citation)

---

## 1. Problème industriel, contraintes fixes et méthodologie

### 1.1 Contraintes de production non négociables

Des chaînes de rediffusion continue envoient des morceaux préencodés H.264 dans une session RTMP persistante qui ne redémarre pas entre deux vidéos. Toute optimisation doit respecter simultanément cinq invariants stricts :

1. **En-têtes SPS et PPS identiques octet pour octet** entre toutes les vidéos (une session RTMP ouverte ne tolère pas de changement de profil, de `chroma_qp_offset` ou de paramètre SPS/PPS).
2. **Format de sortie figé** : `1280x720`, `60,000` images par seconde constantes, image clé forcée toutes les 2 s (`keyint=120`, `no-scenecut`).
3. **Contrôle de débit VBV** : `CRF 17` plafonné à `maxrate=6000k`, `bufsize=12000k` ; débit cible inférieur à `8000 kb/s` sur toute fenêtre glissante de 2 s.
4. **Audio inchangé** : AAC `160 kb/s`, empreinte strictement préservée lors des tests à flux identique.
5. **Base commune x264** : `veryfast`, `ref=3`, `subme=6`, `bframes=3`, `CRF 17`, `yuv420p` 8 bits (`BT.709`).

La thèse défendue dans [THESE.md](THESE.md) s'énonce ainsi : **le réglage classique d'un encodeur H.264 gaspille trois ressources simultanément** : la mémoire (tampons d'images retenus par le parallélisme interne et les plans demi-pixellaires non compressés), le CPU (synchronisation inter-threads, recherche de mouvement sous-optimale, `swscale` et doublons 30-en-60) et les bits (anticipation trop courte et quantification trop fruste). Supprimer le parallélisme interne et compresser l'anticipation en SIMD pur sans perte libère assez de mémoire et de CPU pour payer une anticipation 2x à 3x plus longue, une quantification par treillis et une adaptation par tranche, sans toucher aux en-têtes SPS/PPS.

### 1.2 Protocole expérimental et témoins instrumentaux

Toutes les études de confirmation appliquent les 10 règles de [PROTOCOLE.md](PROTOCOLE.md) :

- **Préenregistrement** : chaque dossier `studies/NNN-*/PREENREGISTREMENT.md` fixe les hypothèses chiffrées, les seuils de réfutation et la règle de décision dans un commit git **antérieur** à la première mesure.
- **Séparation exploration / confirmation** : un résultat exploratoire (études `004`, `005`, `008`) formule une hypothèse ; il ne la prouve jamais.
- **Blocs aléatoires appariés** : chaque bloc contient toutes les conditions en ordre tiré au sort (graine consignée). Les écarts sont calculés par rapport au témoin du même bloc, en médiane avec intervalle de confiance bootstrap à 95 %.
- **Conservation intégrale** : les échecs, erreurs système et hypothèses réfutées restent dans `raw.jsonl` ou `data/*.jsonl`.
- **Témoins de mesure systématiques** : avant chaque série de qualité, le banc contrôle deux bornes connues :
  - **Copie sans perte (témoin vert)** : `VMAF NEG` plafonne en réalité à **`97,63` à `97,72`** (et non `100,0`), `SSIMULACRA2 = 100,0000`, `XPSNR Y = inf` (encodé `999,0`).
  - **Décalage volontaire d'une trame (`shift-1`, témoin rouge)** : doit effondrer les notes. Sur jeux à 0 % de doublons (`cx_ZVFS`), `VMAF NEG = 75,94`, `SSIMULACRA2 = -32,00`, `XPSNR Y = 32,36 dB`. **Calibration spécifique IRL** : sur `irl_01_motion60` (qui contient 3,1 % d'images dupliquées à la source), `SSIMULACRA2` décalé d'une trame remonte à `+1,2098` (`-98,79 pts`, `p5 = -121,912`) et `VMAF NEG` chute à `49,1868` (`-48,45 pts`), `XPSNR Y = 28,7477 dB`. La garde automatique a donc été durcie en `s2 < 20,0 ET s2_p5 < 0,0` pour les flux IRL.

### 1.3 Arsenal de métriques mesurées et non mesurées

| Grandeur | Outil / définition | Piège méthodologique rencontré |
|---|---|---|
| Qualité moyenne, `p5`, `p1`, min | `libvmaf` (`vmaf_v0.6.1neg`) | Images décalées d'une trame ou tag `bt709` asymétrique (`39 dB` au lieu de `60 dB`) |
| Qualité perceptuelle haute précision | `SSIMULACRA2` (`tools/ssimu2-yuv`, Rust multi-thread) | Plafond `100,00` ; `shift-1` IRL positif en moyenne à cause des doublons source |
| Fidélité luminance pondérée spatio-temporellement | `XPSNR Y` (FFmpeg 9.1) | Sortie `inf` sur copie sans perte (ratée par un regex `[\d.]+`) |
| Bandes dans les dégradés | `CAMBI` (modèle intégré VMAF) | Un `aq-strength` trop bas (`0,5`) gagne en NEG mais dégrade SSIM et CAMBI |
| Fidélité géométrique / couleur | `PSNR` (Y, Cb, Cr) et `SSIM` | Mesurer `no_chroma_me` sur Y seul cache `-0,03` à `-0,04 dB` en Cb/Cr |
| Stabilité temporelle (pompage VBV) | `sigma_t` = écart-type de `\|VMAF[t] - VMAF[t-1]\|` | Indispensable sur 1 passe ABR entre codecs de générations différentes |
| Fluidité et saccade IRL | `flow_step_cv` (CV du flux optique inter-trames), `% figées`, `shake_hf_rms` (px/tr^2), `J_rms` (ms) | Sur source « faux 60 i/s » (30-en-60), PSNR/NEG contre `gt60` récompense la copie figée |
| Qualité à débit égal (RD) | Interpolation sur la courbe `CRF 17 / 16 / 15` | Aucune extrapolation autorisée (les clips hors courbe sont signalés) |
| Mémoire et CPU | `MaxRSS` (Linux) / `private_mb` + `ws_mb` (Windows), `cpu_s`, durée murale | `private_mb` et `MaxRSS` ne se comparent pas directement entre OS |
| Temps processeur volé | `vmstat`, colonne `st` | Invisible si non journalisé : renverse l'ordre des durées sur VM partagée |
| Identité flux / en-têtes | Empreintes SHA/MD5 sur flux, audio AAC et SPS/PPS | Un flag `psy-trellis > 0` altère `i_chroma_qp_offset` dans le PPS |
| Préférence humaine | Comparaison A/B en aveugle + témoins `CRF 34` | Un seul spectateur et 16 essais limitent fortement la puissance statistique |

**Non mesuré dans cette thèse** : consommation énergétique (watts/frame), latence bout en bout, bande passante mémoire DRAM, défauts de cache L1/L2/L3, et rendu final après réencodage éventuel par une plateforme tierce.

---

## 2. Tableau maître des 24 études (001 à 024)

| N° | Sujet / question | Corpus / machine | Volume mesuré | Résultat clé verbatim | Verdict |
|---|---|---|---|---|---|
| `001` | Mémoire minimale à flux strictement identique ? | H.264, AV1, VP9 (1x et 3x), Windows | `80` essais | Décodeur 1t + `sync-lookahead=0` : `-11` à `-21 %` RAM, identité **5/5** sur 4 scénarios, durée `+11` à `+33 %` | **Confirmée** |
| `002` | Serveurs Playwright MCP (étude satellite RAM) | 1 et 3 sessions MCP, Windows | `40` essais | À 3 sessions : serveur HTTP partagé `129,1 Mio` vs `774,9 Mio` (`-83 %`) ; direct sans `npx` `268,3 Mio` (`-65 %`) | **Confirmée** |
| `003` | Prédire la mémoire de x264 depuis son code source | `640x360`, `1280x720`, `1920x1080` | `120` essais (`21` cas) | **21/21** cas prédits dans `+-10 %` (ou `+-2 Mio`), écart maximal `-5,5 %` (`1080p T8`) | **Confirmée** |
| `004` | Criblage large d'options x264 | 1 extrait, Windows | `256` lignes (`120` erreurs) | Exploratoire ; 120 mesures perdues sur écart de base de temps attrapé par le garde-fou | Exploratoire |
| `005` | Combinaisons d'options retenues après criblage | 1 extrait, `13` cond. x `7` rép. | `91` lignes (`0` erreur) | Exploratoire ; sert à sélectionner le réglage candidat `D_t1_la20_aq08` | Exploratoire |
| `006` | Confirmation de `D` sur vidéos réelles jamais vues | `8/11` vidéos prod, Windows | `60` lignes (`12` erreurs) | NEG **`+1,54`** (`8/8`), RD **`+1,01`**, p5 **`+1,71`**, CPU **`-20 %`**, RAM **`-13 %`**, SPS/PPS **`8/8`** | **7/7 confirmées** |
| `007` | Passage à l'échelle sur PC 12 processeurs | PC Windows | `0` mesure | Reportée (production active sur le PC) ; répondue sur Linux loué par `009` (`S1` à `S3`) | Reportée |
| `008` | Affinage fin de 15 options autour de `D` | 4 jeux (`CSGO`, `GTAV`, `RUST`, `WITCHER3`) | 4 jeux x 15 opt. | Exploratoire ; montre le piège `aq05`/`aq06` (NEG monte, SSIM/CAMBI baissent) | Exploratoire |
| `009` | Réplication multi-CPU et passage à l'échelle | `10` jeux Xiph, 4 modèles CPU (AMD/Intel) | 10 jeux (seul + échelle) | NEG **`+1,90`** (`10/10`), p5 **`+4,53`**, RD **`+1,86`** (`8/10`), CPU `-12 %`, RAM `-12 %`, `2 enc/CPU` débit **`+3,6 %`**, `0,5 enc/CPU` **`-4,3 %`** | **8/8 confirmées** |
| `010` | Combiner `F`, `G`, `H` issus de `008` sur jeux neufs | 6 jeux neufs Xiph | 6 jeux x 5 cond. | `F` CPU `-6,3 %` mais NEG `-0,06` (> tol. `0,05`) ; `G` perd SSIM ; `H` `+0,10` NEG invisible | **2/4 rejetées** (`D` gardé) |
| `011` | Plafond du langage (ASM, C, Rust, couleur) | `CSGO` et `WITCHER3`, Linux EPYC | `2/2` jeux répliqués | **63,4 à 65,9 %** déjà en ASM ; sans ASM CPU **`x4,63` à `x4,68`**, RAM `-2,5` à `-2,9 %`, flux différent | **Confirmée 2/2** (sauf égalité flux/RAM `+-2 %`) |
| `012` | Décomposition chaîne, décodeurs et multi-processus | AV1, H.264, VP9, `1..8` threads | `108` mesures (`0` erreur) | Additivité à 5 % (`P2`) ; 4 encodages/1 processus `-8,1 à -9,1 %` (`P3`, `19 Mio/enc` `P4`) ; modèle linéaire AV1 échoue (`+23,9 %`, `P1`) | **3/4 confirmées** |
| `013` | Test en aveugle généraliste (`D` vs `prod_old`) | 8 vidéos x 2 côtés + 2 témoins, 1 humain | `18` réponses | `D` choisi **9 fois sur 16** (12 requis, `p=40 %`) ; 2 témoins bien jugés | **H1 rejetée** |
| `014` | Comprimer les `fenc` via codecs sans perte FFmpeg | 3 extraits x 4 codecs x 3 rép., `ibx-w5` | `36` mesures codec | RAM chaîne **`13,0` à `16,4 %`** (H1 ok) mais CPU **`+14,4` à `+124,3 %`** (H2 ko) | **H1 ok, H2 rejetée** |
| `015` | Threads et parallélisme sur VM partagée (`ibx-w5`) | 4 extraits réels, 4 vCPU / 8 Go | `88` mesures (`72 + 16`) | `1/1` fait chuter `steal` de **`59,1 %` à `7,5 %`** : durée **`-4,2 %`** (4/4), CPU **`-13,3 %`**, RAM **`-27,5 %`** | **H1-H3 ok, H4 renversée, H5 rejetée** |
| `016` | Architecture `SLIM2/3/4` SIMD + LRU dans x264 | 6 extraits (3 prod + 3 jeux) | `192` encodages | **132/132 bit-exact MD5** ; `SLIM3 la=20` **`-34,7 %`** RAM / **`+4,3 %`** CPU ; `SLIM4 la=40` < `stock la=20` (6/6) ; `la=60` **`-51,1 %`**, `la=100` **`-55,6 %`** | **4/4 confirmées** |
| `017` | `zscale` (`libzimg`) et raccourci `NOVA_DUP` | 5x 1080p (A) + 4x 30->60 + 4x 60 (B) | `80` lignes (`78 + 2 témoins`) + add. v4.2 | `zscale` **`-11,0 %` CPU (5/5)**, `dS2 +0,068` ; `DUP` v1 rejeté (`-0,32` à `-1,30` NEG) ; v4.2 corrigé **`-15,2` à `-21,3 %` CPU**, `dNEG >= -0,027` | **H1, H2, H4 ok ; H3 rejetée sur v1** |
| `018` | Frontière `x264-nova` v4.2 et échelle `N = 1, 2, 4` | 8 extraits (8 s / 4 GOP), RD + échelle | `174` lignes (`172 + 2 témoins`) | `NOVA-20` `-32,2 %` RAM ; `NOVA-40` **`+0,16` NEG (`+0,126` RD)** / `-9,7 %` RAM ; `NOVA-60` **`+5,66` S2 p5 vs D (`+16,16` vs prod)** ; `4 x NOVA-40` `+16,5 %` débit / `-10,7 %` RAM | **3/5 confirmées** (`H1`, `H5` à la marge) |
| `019` | Preuve visuelle 2x `p5` + kit aveugle ciblé | `WITCHER3 #235`, `CSGO #469` + 14 MP4 | `2` planches + `15/18` réponses | `WITCHER3` `71,53 -> 82,52 -> 85,67` NEG ; `CSGO` `84,85 -> 89,86 -> 95,10` NEG ; aveugle `15/18` (4 `RUST` tronqués à `0,6 s` : témoin `1/1`, hors `RUST` `3/6` vs `prod_old` et `1/4` vs `D`, brut `4/8` et `2/6`) | **Planches validées ; aveugle incomplet / non concluant** |
| `020` | Caractérisation du corpus IRL réel anonymisé | 6 flux IRL réels (`irl_01` à `irl_06`) | `6` profils | VFR (`58,8` et `30,3 i/s`), gigue `J_rms` `0,58-4,40 ms`, doublons `0-10,6 %`, flux optique p90 **`7,1-15,4 px/tr`** | Caractérisation |
| `021` | `SLIM5` (`BP16-FOR` AVX-512 Zen 5) sur IRL | 6 extraits IRL, `la = 20, 40, 60, 100` | `180` encodages | RAM **`-36,2 %` à `-55,9 %`**, CPU **`+3,9 %` (`la=20`), `+3,4 %` (`la=40`)** ; bug FMA v5.0 (`46/60`) corrigé en v5.1 (**100 % bit-exact**) | **H3, H4 ok ; H1 rejetée v5.0 (fix v5.1) ; H2 à 0,4 pt** |
| `022` | Frontière `x264-nova` v5.1 (`ADAPTME` + `VBVGUARD`) | 6 extraits IRL (8 s / 4 GOP), RD | `104` lignes (`90 + 12 + 2`) | SPS/PPS `6/6` ; `NOVA5-40` **`+0,19` NEG, `+0,27` S2, `+0,43` S2 p5, `-13,1 %` RAM (< 100 Mio 6/6), RD `+0,114`** ; `irl_04` `0/0` faux positif | **3/4 confirmées** (`H2` sur CPU `irl_06`) |
| `023` | Fluidité IRL (`RIFE v4.6`, `minterpolate`, `vidstab`) | 5 extraits IRL (3 « 60 i/s » + 2 « 30 i/s ») | `21` lignes (`18 + 3 gt`) + `5` planches + `10/10` aveugle | Sources « 60 i/s » = **`49,9-72,4 %` figées** ; `flow_step_cv` **`-44,2 à -64,8 %` (5/5)**, à-coups **`-83,7 à -93,1 %`** ; **aveugle humain `10/10` (`p = 0,00098` : `8/8` RIFE vs dup, `2/2` vs `vidstab`)** ; `vidstab` rogne chat (`L1=32,9..33,8`) | **H2 et aveugle confirmés (`10/10`), H3 partielle, H1 & H4 rejetées** |
| `024` | Affrontement 4 générations de codecs sur IRL | 6 IRL x 7 encodeurs x 2 débits (6000k/3000k) | `86` lignes (`84 + 2 témoins`) + `3` planches | `x264-nova` v5.1 **`95,7 Mio`** (#1 RAM **4,2x-8,9x**) et **#1 CPU S2/S2 p5** à 3000k ; `film-grain=8` **`CAMBI` nuit 64x moins** ; NVENC 10b #1 à 6000k (`260,5 i/s`) | **H3 ok, H2 partielle, H1 rejetée, H4 mesurée** |

---

## 3. Anatomie mémoire de x264, bornes du langage et codecs génériques (Études 001, 002, 003, 011, 012, 014)

![Anatomie mémoire 720p de x264, surcoût des codecs sans perte génériques et part d'assembleur](figures/fig7_x264_ram_anatomy_and_asm.png)

*Figure 7 : (a) Décomposition source-vers-mesure de l'empreinte mémoire par image en attente en 720p (modèle analytique `003` à `3,25 Mio/image` contre les pentes OLS mesurées dans `016` et `021` : `stock` `3,147`, `SLIM2` `2,125`, `SLIM3` `1,221`, `SLIM4` `1,129`, `SLIM5` `1,115 Mio/image`, soit `-64,6 %` par image avec `R^2 > 0,9995`). (b) Surcoût CPU des codecs sans perte génériques de FFmpeg (étude `014`) face à `SLIM5` AVX-512 (`+3,9 %` à `la=20`, étude `021`), avec encadré de profilage assembleur/C (étude `011`).*

### 3.1 Identité binaire à mémoire réduite (Étude 001)

Avant d'altérer le flux, l'étude `001` mesure ce que l'on peut récupérer **à flux vidéo et audio identiques au bit près** (`80` exécutions, `5` répétitions par condition sur Windows) en réduisant les threads du décodeur à `1` (`dec1`) puis en désactivant l'anticipation synchrone (`sync-lookahead=0`, `dec1_sync0`) :

| Scénario | Condition | Identiques au témoin | `private_mb` (écart) | `ws_mb` (écart) | `cpu_s` | Durée murale | VMAF moyen |
|---|---|---|---|---|---|---|---|
| `h264x1` | `deploye` (réf.) | 5/5 | 199,4 (0 %) | 187,3 (0 %) | 37,9 (0 %) | 10,1 s (0 %) | 93,2 |
| `h264x1` | `dec1` | 5/5 | 191,1 (-4 %) | 179,6 (-4 %) | 37,9 (+1 %) | 10,3 s (+1 %) | 93,2 |
| `h264x1` | **`dec1_sync0`** | **5/5** | **176,4 (-12 %)** | **165,9 (-11 %)** | **36,3 (-4 %)** | 13,5 s (+33 %) | 93,2 |
| `h264x1` | `defaut24` | 0/5 | 529,6 (+166 %) | 463,9 (+148 %) | 48,2 (+27 %) | 5,9 s (-41 %) | 93,2 |
| `av1x1` | `deploye` | 5/5 | 231,9 (0 %) | 205,2 (0 %) | 12,0 (0 %) | 3,1 s (0 %) | 93,3 |
| `av1x1` | `dec1` | 5/5 | 196,8 (-16 %) | 178,9 (-13 %) | 11,8 (-0 %) | 3,1 s (-3 %) | 93,3 |
| `av1x1` | **`dec1_sync0`** | **5/5** | **182,1 (-21 %)** | **166,8 (-19 %)** | **11,3 (-6 %)** | 4,2 s (+32 %) | 93,3 |
| `vp9x1` | `deploye` | 5/5 | 203,3 (0 %) | 186,8 (0 %) | 15,0 (0 %) | 3,5 s (0 %) | 94,9 |
| `vp9x1` | `dec1` | 5/5 | 183,1 (-10 %) | 170,0 (-9 %) | 15,0 (-2 %) | 3,5 s (-4 %) | 94,9 |
| `vp9x1` | **`dec1_sync0`** | **5/5** | **168,4 (-17 %)** | **157,2 (-16 %)** | **14,1 (-7 %)** | 4,4 s (+26 %) | 94,9 |
| `h264x3` | `deploye` | 5/5 | 596,4 (0 %) | 561,7 (0 %) | 145,7 (0 %) | 17,0 s (0 %) | 93,2 |
| `h264x3` | **`dec1_sync0`** | **5/5** | **528,8 (-11 %)** | **497,3 (-11 %)** | **136,9 (-5 %)** | 18,8 s (+11 %) | 93,2 |

On constate que `defaut24` (l'auto-configuration de ffmpeg sur 24 processeurs logiques) monte à `529,6 Mio` sur un seul flux H.264 (`+166 %`) et `1589,2 Mio` en 3x parallèle, pour un VMAF strictement inchangé (`93,2`). À l'opposé, `dec1_sync0` libère `11 %` à `21 %` de mémoire et `4 %` à `7 %` de CPU sans altérer un seul bit.

### 3.2 Étude satellite : duplication des serveurs Playwright MCP (Étude 002)

En parallèle de la vidéo, l'étude `002` teste la même hypothèse de duplication sur l'outillage agentique (`40` exécutions sous Windows, 1 et 3 sessions simultanées) :

| Sessions | Configuration | `private_mb` (écart) | `ws_mb` (écart) | `private_after_mb` | Temps lancement | Temps usage |
|---|---|---|---|---|---|---|
| 1 | `npx` (réf.) | 258,3 (0 %) | 269,8 (0 %) | 299,2 (0 %) | 0,9 s | 0,8 s |
| 1 | `direct` (sans `npx`) | 89,1 (-66 %) | 120,8 (-55 %) | 129,9 (-57 %) | 0,2 s (-73 %) | 0,9 s (+3 %) |
| 1 | `direct_petit` | 57,5 (-78 %) | 103,6 (-62 %) | 71,5 (-76 %) | 0,3 s (-65 %) | 0,8 s (-1 %) |
| 1 | `http_partage` | 123,9 (-52 %) | 124,3 (-54 %) | 131,4 (-56 %) | 0,3 s (-60 %) | 0,9 s (+1 %) |
| 3 | `npx` (réf.) | 774,9 (0 %) | 810,1 (0 %) | 857,4 (0 %) | 1,1 s | 1,7 s |
| 3 | `direct` | 268,3 (-65 %) | 362,9 (-55 %) | 350,4 (-59 %) | 0,3 s (-74 %) | 1,7 s (-3 %) |
| 3 | `direct_petit` | 174,8 (-77 %) | 311,3 (-62 %) | 201,1 (-77 %) | 0,4 s (-67 %) | 1,7 s (0 %) |
| 3 | **`http_partage`** | **129,1 (-83 %)** | **127,9 (-84 %)** | **132,8 (-85 %)** | 0,4 s (-63 %) | **1,6 s (-11 %)** |

### 3.3 Modèle analytique de mémoire x264 prédit depuis le source (Étude 003)

En lisant directement `encoder/encoder.c`, `common/frame.c` et `common/macroblock.c` dans x264, l'étude `003` publie ses prédictions **avant** la mesure (`120` essais, commit `bae6a92`) :

```text
images_retenues = max(bframes, rc_lookahead) + threads - 1 + sync_lookahead
```

En `1280x720` (`bframes=3`), chaque image `fenc` en attente dans la file d'anticipation occupe exactement **`3,25 Mio`** répartis en trois blocs :
- **`1,58 Mio`** : pixels pleine résolution YUV (luma + chroma NV12/I420 avec marges `PADH`/`PADV` et alignement de stride `1024`).
- **`1,24 Mio`** : quatre plans demi-pixellaires `lowres[0..3]` (un plan plein et trois plans décalés H/V/HV pour la recherche sous-pixellaire en anticipation).
- **`0,43 Mio`** : tableaux d'analyse (`lowres_mvs`, `lowres_mv_costs`, `i_propagate_cost`, matrice carrée `lowres_costs[b+2][b+2]`).

La validation couvre **21 cas sur 21** dans la marge fixée d'avance (`+-10 %` ou `+-2 Mio`) :

| Taille | Cas (`T`=threads, `S`=sync, `L`=lookahead) | Prédit (Mio) | Mesuré (médiane) | [Min ; Max] | Écart |
|---|---|---|---|---|---|
| `640x360` | `T2` / `T8` / `T16` / `T22` | -7,9 / +15,7 / +47,1 / +70,7 | -8,3 / +15,7 / +49,3 / +74,1 | -8,4..-8,2 à 73,8..74,2 | +5,3 % / +0,2 % / +4,5 % / +4,8 % |
| `640x360` | `S0` / `L20` / `L40` | -4,5 / +10,1 / +30,3 | -4,6 / +10,5 / +31,1 | -4,6..-4,5 à 31,0..31,2 | +3,2 % / +3,6 % / +2,7 % |
| `1280x720` | `T2` / `T8` / `T16` / `T22` | -24,0 / +47,9 / +143,8 / +215,7 | -24,4 / +45,8 / +144,0 / +217,5 | -24,4..-24,3 à 217,3..217,5 | +1,8 % / -4,4 % / +0,1 % / +0,8 % |
| `1280x720` | `S0` / `L20` / `L40` | -14,5 / +32,5 / +97,6 | -14,8 / +32,9 / +98,5 | -14,8..-14,7 à 98,5..98,6 | +2,3 % / +1,2 % / +0,9 % |
| `1920x1080` | `T2` / `T8` / `T16` / `T22` | -52,7 / +105,5 / +316,4 / +474,7 | -53,3 / +99,7 / +313,6 / +473,5 | -53,4..-53,2 à 473,2..473,6 | +1,0 % / -5,5 % / -0,9 % / -0,2 % |
| `1920x1080` | `S0` / `L20` / `L40` | -31,1 / +69,9 / +209,6 | -31,5 / +70,3 / +210,8 | -31,6..-31,4 à 210,7..210,8 | +1,1 % / +0,7 % / +0,6 % |

### 3.4 Décomposition chaîne complète, décodeurs et multi-flux (Étude 012)

Sur `108` mesures sans erreur (étendue maximale `3 Mio`), l'étude `012` mesure les parts hors x264 (décodeur 1 à 8 threads, part fixe FFmpeg `24 Mio`, et mutualisation de `2` ou `4` encodages dans un même processus) :

| Extrait | `dec1` | `dec2` | `dec4` | `dec8` (prédit / écart) | `complet` (prédit / écart) | `un4` vs `proc4` (gain / Mio par enc.) |
|---|---|---|---|---|---|---|
| **AV1** | 55 Mio | 87 Mio | 88 Mio | 110 Mio (89 / **`+23,9 %`**, **P1 rejetée**) | 176 Mio (180 / `-2,2 %`) | 647 vs 704 Mio (**`-8,1 %`**, `19,2 / 19,0 Mio`) |
| **H.264** | 46 Mio | 54 Mio | 68 Mio | 90 Mio (96 / `-6,2 %`) | 167 Mio (175 / `-4,7 %`) | 608 vs 666 Mio (**`-8,6 %`**, `19,2 / 19,2 Mio`) |
| **VP9** | 39 Mio | 59 Mio | 83 Mio | 131 Mio (131 / `-0,1 %`) | 160 Mio (168 / `-4,9 %`) | 582 vs 641 Mio (**`-9,1 %`**, `19,3 / 19,5 Mio`) |

Verdicts : **P2 confirmée** (additivité à 5 % près : x264 pèse `~120 Mio` sur `160 à 176 Mio`), **P3 et P4 confirmées** (`19,0` à `19,5 Mio` économisés par encodage regroupé dans un même processus, non déployé car une erreur sur une vidéo arrêterait tout le lot et toutes les entrées doivent démarrer ensemble). **P1 rejetée** sur AV1 (`dav1d`/décodeur ne suit pas la droite entre 2 et 4 threads, cause non établie).

### 3.5 Le langage : assembleur, C et Rust ne résolvent pas la mémoire (Étude 011)

Répliquée sur `2/2` jeux (`CSGO` sur AMD EPYC 9V45 et `WITCHER3` sur AMD EPYC via `ibx-w5`), l'étude `011` teste empiriquement la question « faut-il réécrire x264 en assembleur ou en Rust ? » :

| Mesure | `CSGO` (`prod` / `D`) | `WITCHER3` (`prod` / `D`) | Verdict |
|---|---|---|---|
| Temps en **assembleur** (après reclassement CABAC `*_asm`) | **63,4 % / 64,0 %** | **64,2 % / 65,9 %** | H1 confirmée (>= 50 %) |
| Temps en **C** | 34,8 % / 35,1 % | 33,2 % / 33,5 % | |
| Fonction C la plus lourde (`x264_8_me_search_ref`) | **8,2 % / 7,9 %** | **9,0 % / 7,4 %** | H3 confirmée (<= 15 %) |
| 2e et 3e fonctions C (`refine_subpel`, `slicetype_mb_cost`) | 6,4-6,8 % / 1,7-2,3 % | 6,0-6,1 % / 1,4 % | |
| Sans assembleur (`--disable-asm`) : **CPU** | **`x4,68`** | **`x4,63`** | H2 CPU confirmée (>= x3) |
| Sans assembleur : **mémoire** | **`-2,5 %`** | **`-2,9 %`** | H2 RAM réfutée de peu (`+-2 %`) |
| Sans assembleur : **flux identique ?** | **DIFFÉRENT** | **DIFFÉRENT** | H2 flux réfutée (arrondis flottants/ME ?) |
| Gain couleur `D` vs `prod` (`Cb` / `Cr` / `Y` dB) | `+0,69 / +0,49 / +0,65` | `+0,43 / +0,33 / +0,22` | C1 confirmée |
| `chroma-me=0` vs `D` (`CPU` / `Cb` / `Cr`) | `-1,3 %` / `-0,03` / `-0,04` | `-2,1 %` / `-0,04` / `-0,04` | Écarté |

Réécrire les boucles en Rust n'apporte aucun gain mémoire (la mémoire dépend de la durée de vie des tampons, non du langage) ni CPU (l'indice extérieur `rav1d`, portage Rust de `dav1d`, tourne ~5 % plus lentement que le C selon ses auteurs).

### 3.6 Pourquoi les codecs sans perte génériques de FFmpeg échouent (Étude 014)

Avant d'écrire du SIMD sur mesure dans x264, l'étude `014` mesure la borne des codecs sans perte prêts à l'emploi de FFmpeg (sur 1 thread, `3` extraits de 5 s / 300 images 720p60, `3` répétitions sur `ibx-w5` ; temps CPU x264 `D` : `cx_ZVFS` `6,76 s`, `ka_DVcc` `6,37 s`, `na_Ns5v` `7,67 s`) :

| Codec | Taux de compression (3 extraits) | RAM chaîne rendue (calcul) | CPU ajouté vs x264 `D` | Verdicts `014` |
|---|---|---|---|---|
| `utvideo` | `3,06` à `3,55` | `13,7 %` à `14,4 %` | `+14,4 %` à `+18,7 %` | H1 ok / **H2 rejetée** |
| `ffvhuff` | `2,70` à `3,00` | `13,0 %` à `13,6 %` | `+15,9 %` à `+21,0 %` | H1 ok / **H2 rejetée** |
| `magicyuv` | `3,04` à `3,46` | `13,6 %` à `14,3 %` | `+17,4 %` à `+21,2 %` | H1 ok / **H2 rejetée** |
| `ffv1` | `5,13` à `6,64` | `15,8 %` à `16,4 %` | `+88,4 %` à `+124,3 %` | H1 ok / **H2 rejetée** |

Tous échouent massivement le budget CPU `<= +5 %` pour deux raisons structurelles : leur codage entropique (Huffman / range coder) et leur incapacité à toucher aux quatre plans réduits `lowres[0..3]` (`1,24 Mio/image`). C'est exactement ce double verrou que brisera `x264-nova SLIM` dans la section 6.

---

## 4. Du réglage historique au profil `D`, réplication multi-CPU et test en aveugle (Études 004 à 010, 013)

### 4.1 Criblage et combinaisons exploratoires (Études 004 et 005)

- **Étude `004` (`256` lignes, `34` conditions sur 1 extrait)** : `120` premières exécutions (graine `20261223`) perdues par un écart de base de temps créant une trame supplémentaire ; le garde-fou les a rejetées en bloc plutôt que de produire de faux scores. Les `136` mesures valides isolent les leviers utiles.
- **Étude `005` (`91` lignes, `13` conditions x `7` répétitions, `0` erreur)** : identifie le réglage **`D_t1_la20_aq08`** (abréviation **`D`**) qui conserve exactement les en-têtes SPS/PPS de l'ancien réglage de production :

| Paramètre | Ancien (`prod_old`) | Réglage `D` |
|---|---|---|
| Base commune | `veryfast`, `ref=3`, `subme=6`, `bframes=3`, CRF 17, VBV 6000/12000, `keyint=120` | identique |
| Threads décodeur / x264 | `2` / `4` | **`1` / `1`** |
| `rc-lookahead` / `sync-lookahead` | `10` / défaut | **`20` / `0`** |
| `trellis` | `0` | **`1`** |
| `me` | `hex` | **`dia`** |
| `aq-strength` | `1,0` | **`0,8`** |

### 4.2 Confirmation sur flux réels de production (Étude 006)

`60` mesures (`12` erreurs : `cx_milL` et `cx_VWL3` supprimées par la production pendant le tirage ; `ka_c564` non mesurée). **7 hypothèses sur 7 confirmées** sur les `8` vidéos restantes (PC Windows 24 processeurs logiques) :

| Condition | `dNEG` | `dNEG p5` | `dPSNR Y` | `dSSIM` | `dCAMBI` | Débit % | CPU % | `private_mb` % | `ws_mb` % | Durée % | Pire 2 s | SPS/PPS |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `B_t2_la20_aq08` | +1,54 | +1,69 | +1,03 | +0,44 | -0,08 | +8,98 % | -11,20 % | -6,59 % | -3,76 % | +73,89 % | 7901k | 8/8 |
| **`D_t1_la20_aq08`** | **+1,54** [+1,35 ; +1,60] | **+1,71** | **+1,03** | **+0,43** | **-0,08** | +8,99 % | **-20,04 %** [-23,39 ; -15,35] | **-12,97 %** [-22,24 ; -11,44] | -9,45 % | +146,60 % | **7900k** | **8/8** |
| `E_t1_la20` (`aq=1.0`) | +1,25 | +1,40 | +0,75 | +0,52 | -0,10 | +11,51 % | -19,28 % | -13,41 % | -9,46 % | +146,43 % | 7778k | 8/8 |
| `deploye_crf16` | +0,60 | +0,77 | +0,58 | +0,30 | -0,04 | +11,77 % | +1,24 % | +0,06 % | -0,37 % | +2,93 % | 7987k | **0/8** |
| `deploye_crf15` | +1,09 | +1,39 | +1,15 | +0,54 | -0,07 | +24,34 % | +4,59 % | +0,40 % | -0,03 % | +6,62 % | 8433k | **0/8** |

Note de transparence : la production ayant repris le PC pendant `ka_DVcc`, le sous-ensemble propre sans `ka_DVcc` donne pour `D` : `cpu_s -21,4 %` `[-24,3 ; -15,3]`, `private_mb -13,2 %` `[-23,4 ; -10,4]`, `seconds +141,0 %` `[+122,5 ; +169,5]`. À débit égal (courbe RD), `D` gagne **`+1,01` VMAF NEG** (`+0,77` à `+1,48`, `8/8`) : deux tiers du gain proviennent d'une meilleure allocation des bits, un tiers de la hausse de débit de `+9 %`.

### 4.3 Réplication multi-machines et passage à l'échelle (Études 007 et 009)

L'étude `007` (PC Windows 12 coeurs) a été reportée à cause de la charge de production ; l'étude **`009`** répond à la question sur **10 jeux du corpus public Xiph Twitch** (`CSGO`, `DOTA2`, `EuroTruckSimulator2`, `Fallout4`, `GTAV`, `Hearthstone`, `MINECRAFT`, `RUST`, `STARCRAFT`, `WITCHER3`) répartis sur **4 modèles de processeurs loués** (`AMD EPYC 7763 64-Core` x2, `AMD EPYC 9V45 96-Core` x2, `AMD EPYC 9V74 80-Core` x2, `Intel Xeon Platinum 8573C` x2, FFmpeg `n8.1.4-43`). **8 hypothèses sur 8 confirmées** :

| Mode seul | `dNEG` | `dNEG p5` | `dCAMBI` | Débit % | CPU % | RAM % | Durée % | RD égal | SPS/PPS |
|---|---|---|---|---|---|---|---|---|---|
| **`D_t1_la20_aq08`** | **+1,90** [+1,49 ; +2,83] | **+4,53** [+2,11 ; +5,32] | -0,02 | +0,77 % | **-12,03 %** | **-12,43 %** | +5,71 % | **+1,86** (8/10) | **10/10** |
| `B_t2_la20_aq08` | +1,90 | +4,56 | -0,02 | +0,74 % | -3,63 % | -6,88 % | -1,98 % | +1,94 (7/10) | 10/10 |
| `E_t1_la20` | +1,58 | +4,07 | -0,07 | +2,12 % | -11,61 % | -12,33 % | +7,47 % | +1,45 (10/10) | 10/10 |

Passage à l'échelle (encodages homogènes simultanés par processeur) :

| Encodages / CPU | Réglage | Débit machine (vidéo/s) | Mémoire totale | CPU |
|---|---|---|---|---|
| `0,5` (machine à moitié pleine) | `D_t1_la20_aq08` | **`-4,30 %`** [-5,78 ; -2,85] | -11,55 % | -10,18 % |
| `0,5` | `B_t2_la20_aq08` | `+1,43 %` [+0,08 ; +2,21] | -5,97 % | -4,12 % |
| `1,0` (saturée) | `D_t1_la20_aq08` | **`+3,96 %`** [+2,67 ; +5,09] | -11,13 % | -4,17 % |
| `1,0` | `B_t2_la20_aq08` | `+2,89 %` [+1,70 ; +3,34] | -5,67 % | -2,79 % |
| `2,0` (sursaturée) | `D_t1_la20_aq08` | **`+3,61 %`** [+2,51 ; +4,61] | **`-10,68 %`** | -3,48 % |
| `2,0` | `B_t2_la20_aq08` | `+2,04 %` [+1,13 ; +2,82] | -5,30 % | -1,93 % |

### 4.4 Effet de priorité des threads sous Windows (incident de production)

Le 20/12 à 16 h 06, pendant la bascule progressive en production, un phénomène invisible dans les lots homogènes de `009` est apparu : **Windows ordonnance le temps processeur par thread**. Lorsqu'un encodage à `4 threads` (ancien réglage) et un encodage à `1 thread` (`D`) coexistent sur un PC saturé, l'encodage à 4 threads a capté **`2,7` processeurs logiques** contre **`0,8`** pour celui à 1 thread (mesure sur 20 s). Le nombre de threads fixe donc aussi la **priorité relative** entre voisins. La production a aussitôt adopté une règle adaptative (4 threads sous 4 h de stock, 2 threads à faible charge, 1 thread dès 7 autres encodages actifs).

### 4.5 Affinage autour de `D` et échec instructif du sur-ajustement (Études 008 et 010)

L'étude exploratoire `008` (4 jeux : `CSGO`, `GTAV`, `RUST`, `WITCHER3`, 15 variantes) avait suggéré des gains pour `no_decimate` (`+0,14` NEG), `part_p8i8` (`-9,8 %` CPU, `-0,13` NEG), `subme7` (`+0,36` NEG) et `psy07` (`+0,16` NEG), et révélé le piège d'`aq05`/`aq06` (`+0,73`/`+0,51` NEG mais `-0,86`/`-0,54` SSIM x1000 et `+0,039`/`+0,029` CAMBI).

Testées à l'aveugle dans l'étude **`010`** sur **6 jeux neufs** (`DOTA2`, `EuroTruckSimulator2`, `Fallout4`, `Hearthstone`, `MINECRAFT`, `STARCRAFT`) :

| Réglage | Composition (delta sur `D`) | `dNEG` | `dNEG p5` | `dSSIM x1000` | `dCAMBI` | CPU % | Décision préenregistrée |
|---|---|---|---|---|---|---|---|
| `prod` | ancien réglage 4t | -1,42 | -1,72 | -0,37 | +0,004 | +14,0 % | témoin |
| **`F`** | `D` + `dct-decimate=0` + `partitions=p8x8,i8x8` | **-0,06** | +0,01 | -0,05 | -0,007 | **-6,3 %** | H1 ok, **refusé** (tol. `-0,05`) |
| **`G`** | `F` + `subme=7` | +0,05 | +0,16 | **-0,28** | -0,057 | -0,2 % | **H2 rejetée** (SSIM baisse) |
| **`H`** | `G` + `psy-rd=0.7,0` | +0,10 | +0,26 | +0,01 | -0,041 | +0,3 % | **H3 rejetée** (seuil `+0,30`), non déployé |

Les gains annoncés à l'affinage (`+0,36` et `+0,16`) se sont évaporés à `+0,10` au total sur données neuves. `D` est donc resté inchangé.

### 4.6 Ce que l'oeil voit en moyenne : test en aveugle généraliste (Étude 013)

Le 20/12/2026 (19 h 13 à 19 h 19), un spectateur unique a passé 18 comparaisons A/B en aveugle (8 vidéos x 2 côtés inversés + 2 témoins volontairement dégradés). **H1 est rejetée** : `D` n'est choisi que **`9 fois sur 16`** (`12` requis ; `>= 9/16` survient par hasard `40 %` du temps). Les deux témoins ont été jugés correctement. Sur 5 vidéos sur 8, le choix s'inversait selon la gauche/droite (temps médian `15 s`, `4` bascules en médiane, étendue `1` à `24`). Conclusion sobre : **sur une moyenne de vidéo, le gain de `+1,5` VMAF NEG est mesuré, pas démontré visible à l'oeil**. C'est pourquoi l'étude `019` cible spécifiquement les pires 5 % (`p5`) où l'écart de `NOVA-60` atteint `+16,16` SSIMULACRA2.

---

## 5. Loi d'amplification du `steal` hyperviseur sur VM partagée (Étude 015)

![Loi d'amplification du steal hyperviseur sur VM partagée 4 vCPU](figures/fig2_hypervisor_steal_law.png)

*Figure 2 : Étude `015` sur `ibx-w5` (4 vCPU, 8 Go, `88` exécutions). (a) Le temps processeur volé (`steal`) s'effondre de `59,1 %` (`auto/auto`, 6 threads x264) à `7,5 %` (`1/1` décodeur/x264). (b) À rebours de l'hypothèse préenregistrée H4, `1/1` bat `auto/auto` simultanément sur la durée murale (`-4,2 %`), le CPU (`-13,3 %`) et la RAM (`-27,5 %`) sur 4 extraits sur 4.*

### Partie 1 : encodage seul (médianes sur 4 extraits réels contre `auto/auto`)

| Configuration (décodeur / x264) | Durée murale | CPU | `MaxRSS` | `steal` hyperviseur | `dNEG` (min..max) |
|---|---|---|---|---|---|
| `auto/auto` (prod VM) | 0,0 % | 0,0 % | 0,0 % | **59,1 %** | 0,000..0,000 |
| `1/auto` | -1,8 % | -1,5 % | -9,2 % | 59,1 % | 0,000..0,000 |
| `1/4` | -0,8 % | -3,4 % | -15,9 % | 40,2 % | -0,004..0,000 |
| `1/3` | +0,9 % | -3,6 % | -19,6 % | 35,0 % | -0,003..0,000 |
| `1/2` | -1,1 % | -7,4 % | -23,7 % | 25,9 % | -0,003..-0,001 |
| **`1/1`** | **`-4,2 %`** (-3,8 à -5,2 %) | **`-13,3 %`** | **`-27,5 %`** | **`7,5 %`** | -0,004..-0,001 |

Détail par extrait (`1/1` contre `auto/auto`) :

| Extrait | `auto/auto` (durée / CPU / RAM / `steal`) | `1/1` (durée / CPU / RAM / `steal`) | `dNEG` |
|---|---|---|---|
| `cx_ZVFS` | 34,10 s / 36,45 s / 315,6 Mio / 60,2 % | 32,63 s (`-4,3 %`) / 32,29 s (`-11,4 %`) / 222,8 Mio (`-29,4 %`) / `9,8 %` | -0,003 |
| `ka_DVcc` | 29,70 s / 32,68 s / 269,4 Mio / 58,1 % | 28,57 s (`-3,8 %`) / 27,97 s (`-14,4 %`) / 198,3 Mio (`-26,4 %`) / `3,7 %` | -0,004 |
| `na_Ns5v` | 36,17 s / 39,68 s / 301,8 Mio / 59,7 % | 34,72 s (`-4,0 %`) / 34,18 s (`-13,9 %`) / 215,8 Mio (`-28,5 %`) / `5,2 %` | -0,001 |
| `na_xquf` | 29,22 s / 31,16 s / 304,1 Mio / 58,5 % | 27,69 s (`-5,2 %`) / 27,19 s (`-12,7 %`) / 223,4 Mio (`-26,6 %`) / `10,6 %` | -0,001 |

### Partie 2 : débit machine (vidéo produite par seconde murale)

| Mode | Vidéo (s/s) | Écart vs `1 x auto/auto` | RAM totale (Mio) | `steal` |
|---|---|---|---|---|
| `1 x auto/auto` | 0,576 | 0,0 % | 309 | 58,8 % |
| `2 x auto/auto` | 0,570 | +0,1 % | 614 | 72,5 % |
| `2 x 1/2` | 0,570 | -0,2 % | 462 | 58,4 % |
| `4 x 1/1` | 0,591 | `+3,2 %` (**H5 rejetée**, seuil `+5 %`) | 875 | **74,6 %** |

**Mécanisme** : l'hyperviseur limite la VM autour d'un équivalent de ~1 coeur physique soutenu. Lancer 6 threads x264 (+ décodeur multi-thread) réveille les 4 vCPU ensemble : l'hôte les préempte à 59,1 %, s'ajoutant au coût de synchronisation et de tampons. Avec `1/1`, un seul vCPU demande du temps à la fois ; `steal` tombe à `7,5 %` et tout le budget physique part dans l'encodage utile.

---

## 6. Architecture `x264-nova` : `SLIM1..5`, AVX-512 `BP16-FOR` et piège GCC FMA (Études 016 et 021)

![Échelle RAM et CPU de x264-nova SLIM5 AVX-512 vs SLIM4 vs stock](figures/fig1_slim_ram_cpu_scaling.png)

*Figure 1 : Étude `021` (`180` encodages sur 6 streams IRL réels). (a) `MaxRSS` selon `rc-lookahead` (`20, 40, 60, 100`) : `SLIM5` à `la=40` (`93,1 Mio`) consomme `-13,8 %` de moins que `stock` à `la=20` (`108,0 Mio`) ; à `la=100`, `158,6 Mio` contre `359,9 Mio` (`-55,9 %`). (b) `SLIM5` (AVX-512 sans branchement) divise presque par deux le surcoût CPU de `SLIM4` (`+6,4 %` -> `+3,9 %` à `la=20`, `+6,1 %` -> `+3,4 %` à `la=40`, `+7,1 %` -> `+4,0 %` à `la=60`, `+7,5 %` -> `+4,1 %` à `la=100`).*

### 6.1 Vue d'ensemble des 5 générations `SLIM` et gestion mémoire interne

Implémenté dans [nova/nova.h](nova/nova.h) et appliqué sur une copie propre de x264 par [nova/build_nova.py](nova/build_nova.py), le moteur mémoire `X264_NOVA_SLIM` conserve un flux H.264 **100 % identique au bit près** à `x264` standard, sans aucun codage entropique (Huffman/ANS). Il combine quatre mécanismes :

1. **Compactage SIMD pur sans perte des plans `fenc` Y et UV en attente** (différence verticale + repliage zigzag `vz = (vd << 1) ^ (vd >> 7)` ou Frame-of-Reference non signé `vp - min(vp)` en mode 5), stockés dans `fenc->nova_packed.data` avec **réutilisation par capacité (`cap`)** (réallocation seulement si la taille déborde ou excède de `131072` octets, éliminant ~300 `mmap/munmap` par extrait et abaissant le surcoût CPU de `SLIM3` de `+8,8 %` à `+1,6..+4,3 %`). Deux tampons de travail `nova_stage_buf[2]` remplacent les buffers pleine résolution individuels des dizaines d'images en attente.
2. **Cache LRU des plans demi-pixellaires `lowres[1..3]`** (`SLIM >= 3`) : chaque image `fenc` ne conserve que `lowres[0]` (divisant par 4 l'allocation de `buffer_lowres`) ; `lowres[1..3]` résident dans un anneau LRU de `8` (`la<=24`), `10` (`la<=64`) ou `12` (`la>64`) emplacements (configurable de `4` à `32` via `X264_NOVA_LR_SLOTS`). Sur défaut de cache rare (3 % à 9 %), `x264_nova_lr_ensure` décompresse `fenc->nova_packed.data` vers le staging et rappelle `frame_init_lowres_core` à l'identique.
3. **Allocation triangulaire supérieure de `lowres_costs`** : ne réserve que les paires `(j, i)` telles que `j + i <= bframes + 1` (plus jamais les paires impossibles).
4. **Bornage VBV de `out.i_bitstream` / `nal_buffer`** (`max(524288, vbv_buffer_size * 48)`) et réglage `mallopt(M_MMAP_THRESHOLD, 65536)` / `M_TRIM_THRESHOLD` sous glibc.

| Mode `X264_NOVA_SLIM` | Largeur bloc / ISA | Codage entête / classes | Cache LRU `lowres[1..3]` | Identité MD5 |
|---|---|---|---|---|
| `1` | 32 px, AVX2 (`P2_32`) | 2 bits/bloc : `0`, `2`, `4`, `8` bits (delta vertical) | non | 100 % bit-exact |
| `2` | 16 px, SSE4.1 (`P2_16`) | 2 bits/bloc : `0`, `2`, `4`, `8` bits (delta vertical) | non | 100 % bit-exact |
| `3` | 16 px, SSE4.1 (`P2_16`) | idem mode 2 | oui (8/10/12 emplacements) | 100 % bit-exact |
| `4` | 16 px, SSE4.1 (`BP16`) | 4 bits/bloc : 9 largeurs `0..8` bits (`switch(b)`) | oui (8/10/12 emplacements) | 100 % bit-exact |
| **`5`** | **4x16 px (64 px), AVX-512 F+BW+VL (`BP16-FOR`)** | **4 bits/bloc : `0..7` = delta V, `8` = brut 16o, `9..15` = `FOR` (min + `0..6` bits)** | **oui (8/10/12 emplacements)** | **100 % bit-exact (v5.1)** |

### 6.2 Validation et ablation `SLIM2`, `SLIM3`, `SLIM4` (Étude 016)

`192` encodages sur `6` extraits (`cx_ZVFS`, `na_Ns5v`, `ka_DVcc`, `WITCHER3`, `CSGO`, `DOTA2`), **132/132 empreintes MD5 strictement identiques**, **4 hypothèses sur 4 confirmées** :

| `la` | Mode | `MaxRSS` (Mio) | Écart RAM vs `stock` | Écart CPU vs `stock` | Succès LRU | Bit-exact |
|---|---|---|---|---|---|---|
| 20 | `stock` | 107,7 | 0,0 % | 0,0 % | n/a | réf. |
| 20 | `SLIM2` (compactage seul) | 83,2 | -22,8 % [-26,5 ; -17,1] | +4,8 % [+3,5 ; +9,0] | n/a | 6/6 |
| 20 | **`SLIM3`** (`P2_16` + LRU) | **70,3** | **`-34,7 %`** [-38,2 ; -28,9] | **`+4,3 %`** [+3,5 ; +5,0] | **96,9 %** | **18/18** |
| 20 | **`SLIM4`** (`BP16` + LRU) | **68,3** | **`-36,6 %`** [-39,2 ; -32,3] | +6,7 % [+6,5 ; +8,6] | 96,9 % | **18/18** |
| 40 | `stock` | 171,3 | 0,0 % | 0,0 % | n/a | réf. |
| 40 | `SLIM3` | 96,4 | -43,7 % [-48,0 ; -37,4] | +4,8 % [+1,3 ; +5,3] | 95,1 % | 18/18 |
| 40 | **`SLIM4`** | **92,6** | **`-45,9 %`** [-49,2 ; -41,0] (< `stock la=20` 6/6) | +7,0 % [+6,3 ; +9,9] | 95,1 % | **18/18** |
| 60 | `stock` | 234,8 | 0,0 % | 0,0 % | n/a | réf. |
| 60 | `SLIM2` (compactage seul) | 168,2 | -28,5 % [-33,1 ; -21,6] | +4,2 % [+3,3 ; +7,1] | n/a | 6/6 |
| 60 | `SLIM3` | 120,0 | -49,0 % [-53,4 ; -42,0] | +5,2 % [+4,2 ; +7,4] | 94,1 % | 18/18 |
| 60 | **`SLIM4`** | **114,9** | **`-51,1 %`** [-54,7 ; -45,9] | +7,7 % [+6,9 ; +10,2] | 94,1 % | **18/18** |
| 100 | `stock` | 360,8 | 0,0 % | 0,0 % | n/a | réf. |
| 100 | `SLIM3` | 168,4 | -53,3 % [-58,4 ; -46,0] | +3,9 % [+2,8 ; +5,4] | 92,1 % | 6/6 |
| 100 | **`SLIM4`** | **160,2** | **`-55,6 %`** [-59,7 ; -50,2] | +8,6 % [+7,0 ; +9,4] | 92,1 % | **6/6** |

Décomposition exacte à `la=60` :
1. Compactage `fenc` + annexes (`SLIM2`) : **`-28,5 %`** (`234,8 -> 168,2 Mio`, `+4,2 %` CPU).
2. Ajout cache LRU `lowres[1..3]` (`SLIM3`) : **`-20,5 %`** supplémentaires (`168,2 -> 120,0 Mio`, total `-49,0 %`) pour seulement **`+1,0 %` CPU** grâce à `94,1 %` de succès LRU.
3. Passage de 4 largeurs à 9 largeurs (`SLIM4`) : gagne encore 5 à 10 Mio sur scènes très texturées (`WITCHER3 la=20` : `75,7 -> 72,3 Mio`, `la=40` : `100,1 Mio`, sous les `107,9 Mio` de `stock la=20`).

Détail par extrait (`016`) : `CSGO` (`SLIM4 la=60` `99,4 Mio`, `-57,6 %`), `DOTA2` (`128,6 Mio`, `-45,3 %`), `WITCHER3` (`126,0 Mio`, `-46,5 %`), `cx_ZVFS` (`114,2 Mio`, `-51,3 %`), `ka_DVcc` (`112,3 Mio`, `-51,8 %`), `na_Ns5v` (`115,6 Mio`, `-51,0 %`).

### 6.3 Prédicteur hybride `BP16-FOR` AVX-512 Zen 5 (`SLIM5`, Étude 021)

Sur grain nocturne et transitions horizontales, le delta vertical a une variance `2 * sigma^2`. `SLIM5` réutilise les **7 codes inutilisés `9..15`** de l'en-tête 4 bits pour encoder au choix par bloc de 16 pixels soit le delta vertical (`0..7`), soit le brut (`8`), soit **`FOR` (`base_min + 0..6` bits non signés, variance `1 * sigma^2`)**. Quatre blocs (64 pixels) sont traités en parallèle dans un seul registre ZMM Zen 5 (Ryzen 9 9900X3D), avec extraction des 7 plans de bits par `_mm512_movepi8_mask` et écritures/lectures masquées sans branchement.

Résultats sur `180` encodages (6 extraits IRL réels) :

| `la` | Mode | `MaxRSS` (Mio) | vs `stock` RAM | vs `stock` CPU | Succès LRU |
|---|---|---|---|---|---|
| 20 | `stock` | 108,0 | 0,0 % | 0,0 % | n/a |
| 20 | `SLIM4` | 69,2 | -35,8 % [-39,6 ; -34,0] | +6,4 % [+4,7 ; +9,5] | 96,2 % |
| 20 | **`SLIM5`** | **68,9** | **`-36,2 %`** [-39,9 ; -34,3] | **`+3,9 %`** [+3,5 ; +5,7] | **96,2 %** |
| 40 | `stock` | 171,4 | 0,0 % | 0,0 % | n/a |
| 40 | `SLIM4` | 93,8 | -45,4 % [-49,8 ; -42,9] | +6,1 % [+5,3 ; +9,0] | 94,8 % |
| 40 | **`SLIM5`** | **93,1** | **`-45,8 %`** [-49,8 ; -43,5] | **`+3,4 %`** [+2,2 ; +4,5] | **94,8 %** |
| 60 | `stock` | 234,6 | 0,0 % | 0,0 % | n/a |
| 60 | `SLIM4` | 115,2 | -50,9 % [-55,2 ; -48,1] | +7,1 % [+5,8 ; +8,3] | 93,3 % |
| 60 | **`SLIM5`** | **114,5** | **`-51,2 %`** [-55,4 ; -48,5] | **`+4,0 %`** [+2,7 ; +5,3] | **93,3 %** |
| 100 | `stock` | 359,9 | 0,0 % | 0,0 % | n/a |
| 100 | `SLIM4` | 160,1 | -55,5 % [-60,1 ; -52,2] | +7,5 % [+4,7 ; +9,1] | 90,5 % |
| 100 | **`SLIM5`** | **158,6** | **`-55,9 %`** [-60,4 ; -52,8] | **`+4,1 %`** [+2,2 ; +5,1] | **90,5 %** |

Détail par extrait IRL (`021`) :

| Extrait IRL | `stock la=20` | `SLIM4 la=20` (RAM / CPU) | `SLIM5 la=20` (RAM / CPU) | `SLIM5 la=40` (vs `stock la=20`) | `SLIM4 -> SLIM5 la=60` |
|---|---|---|---|---|---|
| `irl_01_motion60` | 107,8 Mio | 65,8 (-39,0 % / +3,7 %) | **65,5 (-39,3 % / +3,2 %)** | **87,1 (-19,3 %)** | 106,7 -> 106,3 (-54,6 %) |
| `irl_02_walk60` | 108,2 Mio | 71,4 (-34,0 % / +7,7 %) | **71,1 (-34,3 % / +4,1 %)** | **96,0 (-11,3 %)** | 119,2 -> 118,5 (-49,5 %) |
| `irl_03_night60` | 108,2 Mio | 64,7 (-40,2 % / +6,4 %) | **64,5 (-40,4 % / +3,8 %)** | **84,6 (-21,9 %)** | 103,4 -> **102,8 (-56,3 %)** |
| `irl_04_detail60` | 107,5 Mio | 71,1 (-33,9 % / +11,3 %) | **70,6 (-34,3 % / +5,8 %)** | **97,2 (-9,7 %)** | 122,1 -> 121,2 (-48,3 %) |
| `irl_05_walk30` | 108,5 Mio | 71,5 (-34,1 % / +6,5 %) | **70,8 (-34,8 % / +5,6 %)** | **96,8 (-10,8 %)** | 121,9 -> 120,5 (-48,8 %) |
| `irl_06_street30` | 107,7 Mio | 67,4 (-37,4 % / +5,8 %) | **67,1 (-37,7 % / +3,8 %)** | **90,3 (-16,2 %)** | 111,3 -> 110,4 (-52,9 %) |

Sur `irl_03_night60`, `SLIM5` à `la=60` (`102,8 Mio`) tient même **en dessous** de `stock` à `la=20` (`108,2 Mio`) ! Verdicts bruts de la séance v5.0 : **H3 et H4 confirmées**, H2 manquée de `0,4 pt` (`+3,9 %` vs seuil `+3,5 %` à `la=20`, bien que `SLIM5 < SLIM4` sur `6/6` extraits et `+3,4 %` à `la=40`), et **H1 rejetée sur v5.0** (`46/60`), conduisant à la découverte ci-dessous.

### 6.4 Autopsie du piège GCC `-mavx512f` FMA dans `ratecontrol.c` (v5.0 vers v5.1)

Signature anormale observée sur les `14/60` flux divergents (`irl_01_motion60` pour tout `la`, et `irl_05_walk30` à `la >= 60`) : `SLIM4` et `SLIM5` produisaient exactement le **même MD5 entre eux sur 60/60**, et un témoin `X264_NOVA_SLIM=0` (toute logique `nova` éteinte) reproduisait exactement l'écart (`f9a01ae2f3` contre `358a8f12ba` pour `stock`, décalage de `0,01 QP` à la trame 221 de `irl_01_motion60`).

**Cause racine** : passer `-mavx512f` globalement dans `--extra-cflags` active implicitement les instructions FMA (`vfmadd213sd`) sous GCC `-O3 -ffast-math`. Le compilateur contracte alors `a * b + c` en une seule opération dans `encoder/ratecontrol.c`, décalant de 1 ULP l'arrondi virgule flottante par rapport à `x264` d'origine.

**Correctif propre (`x264-nova` v5.1)** :
1. Isoler l'ISA AVX-512 uniquement sur les fonctions entières de `SLIM5` via `NOVA_AVX512_ATTR = __attribute__((target("avx512f,avx512bw,avx512vl")))`.
2. Compiler tout le reste avec `--extra-cflags=-O3 -mavx2 -ffp-contract=off` (qui garantit aussi la portabilité sur CPU AVX2 sans AVX-512 quand `SLIM <= 4`).

**Vérification MD5 post-correctif v5.1** (100 % bit-exact restauré sur tous les cas divergents) :

| Cas divergent en v5.0 | MD5 `x264-nova` v5.1 (`SLIM5`) | MD5 `x264` d'origine (`stock`) | Résultat |
|---|---|---|---|
| `irl_01_motion60 la=20` | `358a8f12ba443eaeeea09923b084de54` | `358a8f12ba443eaeeea09923b084de54` | **IDENTIQUE** |
| `irl_01_motion60 la=40` | `008475e0aab5a412ac28cf72da4fa7a6` | `008475e0aab5a412ac28cf72da4fa7a6` | **IDENTIQUE** |
| `irl_01_motion60 la=60` | `d6173ccb5788a8ac20e1a0048272f35a` | `d6173ccb5788a8ac20e1a0048272f35a` | **IDENTIQUE** |
| `irl_01_motion60 la=100` | `db02a569f81260688837a1d9e6ef1ada` | `db02a569f81260688837a1d9e6ef1ada` | **IDENTIQUE** |
| `irl_05_walk30 la=60` | `2e7cf8d5b2d154be196ea9398bfdffbc` | `2e7cf8d5b2d154be196ea9398bfdffbc` | **IDENTIQUE** |

Conformément à `PROTOCOLE.md`, le rejet initial v5.0 de H1 est maintenu intact dans `studies/021-avx512-slim/raw.jsonl`.

---

## 7. Pipeline `zscale`, piège `DUP` en ordre de codage et extensions par tranche (Étude 017)

![Économies CPU de zscale et NOVA_DUP v2 et passage à l'échelle parallèle N=1,2,4](figures/fig9_parallel_scaling_and_zscale.png)

*Figure 9 : (a) Étude `017` : `zscale=filter=lanczos` économise `-11,0 %` de CPU total chaîne en médiane sur 5 flux 1080p, et `NOVA_DUP` v2 (correctif v4.2) économise `-15,2 %` à `-21,3 %` sur 4 flux 30 -> 60 i/s (`dNEG` de `-0,027` à `-0,002`). (b) et (c) Étude `018` : passage à l'échelle `N = 1, 2, 4` en débit total (`i/s`) et mémoire totale (`MaxRSS`) ; `4 x NOVA-40` atteint `165,0 i/s` (`+16,5 %`) à `385,5 Mio` (`-10,7 %`) sur `na_Ns5v`.*

### 7.1 `zscale=filter=lanczos` (`libzimg`) contre `scale=flags=lanczos` (Partie A)

Évaluation non circulaire sur `5` extraits réels `1080p` (`3` répétitions) : les deux sorties `720p` subissent une remontée neutre identique `zscale=1920:1080:filter=spline36` avant comparaison au maître `1080p` sans perte.

| Extrait `1080p` | CPU % | RAM % | Débit % | `dNEG` | `dS2` | `dXPSNR Y` | SPS/PPS |
|---|---|---|---|---|---|---|---|
| `cx_ZVFS` | -9,2 % | -0,9 % | +0,2 % | +0,046 | -0,001 | +0,016 | OK |
| `na_IpEW` | -14,5 % | -1,0 % | -0,1 % | -0,014 | +0,103 | +0,005 | OK |
| `na_KbhS` | -13,0 % | -0,9 % | -0,2 % | -0,000 | +0,068 | +0,003 | OK |
| `na_Ns5v` (*) | -10,7 % | -1,2 % | +0,3 % | -0,007 | +0,056 | -0,002 | OK |
| `na_xquf` | -11,0 % | -1,0 % | -0,1 % | +0,015 | +0,073 | +0,007 | OK |
| **Médiane** | **`-11,0 %`** [-14,5 ; -9,2] | **`-1,0 %`** | -0,1 % | **0,000** | **`+0,068`** | **`+0,005`** | **5/5** |

(*) Sur `na_Ns5v`, un décalage de PTS initial du conteneur MKV a décalé les deux conditions d'une trame face au maître 1080p (`scale` `10,075` vs `zscale` `10,068`). Sur les 4 extraits alignés : `dNEG = +0,007`, `dS2 = +0,070`, `dXPSNR = +0,006`. **H1 et H2 confirmées : `zscale` retenu.**

### 7.2 `X264_NOVA_DUP` : rejet de la v1 et correctif de 3 lignes v4.2 (Partie B)

`X264_NOVA_DUP=1` calcule une empreinte AVX2 128 bits (~`0,04 ms` en 720p) sur les plans Y et UV pour repérer les images strictement dupliquées (cas des flux `30 -> 60 i/s`) et court-circuiter `subme`/`trellis`/`inter` (`subme=1, trellis=0, me=dia, fast-pskip=1, chroma-me=0, inter=0, psy-rd=0`).

- **Rejet de la v1 (H3 réfutée)** : la v1 vérifiait seulement la duplication en **ordre d'affichage**. Or avec `bframes=3`, lorsqu'un doublon `t` est codé en **tranche P de référence**, sa référence L0 (`fref[0][0]`) en **ordre de codage** n'est pas `t-1` (qui est une image B non encore codée) mais `t-3` ou `t-4` ! Résultat catastrophique sur `ka_c564` (`-1,300` NEG, **`+28,5 %` débit**) et `cx_XAV9` (`-0,470` NEG) : médiane B1 = `-23,2 %` CPU, `-0,395` NEG, `-1,396` NEG p5, `-0,650` S2, `-2,877` S2 p5.
- **Témoins natifs 60 i/s (B2, H4 confirmée)** : `dNEG/dS2/dXPSNR = +0,000` sur `4/4` (`CSGO`, `WITCHER3`, `cx_ZVFS`, `ka_DVcc`), CPU `+1,4 %` (`+0,3 %` à `+6,0 %`), SPS/PPS `4/4`.
- **Addendum v4.2 (correctif de 3 lignes en ordre de codage)** : activer le raccourci **uniquement** si `h->fref[0][ri]->i_frame == h->fenc->i_frame - 1` est présent dans L0. Vérifié sur les 4 mêmes flux 30 -> 60 i/s (1 répétition, avant entrée dans `018`) :

| Extrait 30 -> 60 | v1 `dNEG` / débit % | **v4.2 CPU %** | **v4.2 débit %** | **v4.2 `dNEG`** | **v4.2 `dS2`** |
|---|---|---|---|---|---|
| `ka_c564` | `-1,300` / `+28,5 %` | **`-15,9 %`** | `-0,8 %` | **`-0,002`** | `-0,029` |
| `cx_XAV9` | `-0,470` / `+2,6 %` | **`-15,2 %`** | `-4,0 %` | **`-0,027`** | `+0,003` |
| `na_KbhS` | `-0,320` / `+1,9 %` | **`-21,3 %`** | `-1,4 %` | **`-0,007`** | `+0,004` |
| `na_Ns5v` | `-0,032` / `-2,8 %` | **`-20,9 %`** | `-2,9 %` | **`-0,017`** | `+0,000` |

### 7.3 Extensions perceptuelles par tranche : `QPADAPT`, `ADAPTME`, `VBVGUARD`

Toutes trois mutent `h->param` et les champs cachés (`h->mb.i_psy_rd`, `i_me_method`, `i_subpel_refine`) **juste avant `slice_init`** et les restaurent **juste après `slices_write`**, garantissant des en-têtes SPS/PPS identiques octet pour octet :

- **`X264_NOVA_QPADAPT=1`** : sur les tranches contraintes VBV (`i_global_qp >= 25`), passe `deblock=-1:-1` et `psy-rd=0.5:0.0` (en mettant aussi à jour `h->mb.i_psy_rd = FIX8(0.5f)`, mis en cache une seule fois à l'ouverture dans x264 standard).
- **`X264_NOVA_ADAPTME=1|2`** : analyse les vecteurs `lowres_mvs[0][d0-1]` et le ratio `inter_cost / i_cost_est[0][0]` déjà calculés en anticipation. Sur une image de référence, déclenche `me=hex/24` (mode 1) ou `me=umh/24` (mode 2) si mouvement cohérent `coh_l1 >= 10`, moyen `mean_l1 >= 14`, grands vecteurs `big_pct >= 20 %` ou échec inter (`>= 15 %` intra MBs ou `inter/intra >= 0,55` en P, `>= 0,50` en B). Seuils durcis sur images non référencées (`14 / 20 / 30 %`).
- **`X264_NOVA_VBVGUARD=1`** : détecte le stress VBV (`i_global_qp >= 28` ou `>= 24` avec saut `qp_jump >= +4` vs tranche de même type) et le stress sévère (`>= 32` ou `>= 28` avec saut `>= +4`). Applique un `deblock` adapté (`0:-1` ou `1:0`), adoucit `psy-rd` (`0,50` ou `0,25`), et booste la précision RD des trames de référence : P/I `subme=8, trellis=2` (+ `mixed-references=1, fast-pskip=0` sur P), B de référence `subme=7`.

---

## 8. Frontière de Pareto `x264-nova`, passage à l'échelle et preuve visuelle `p5` (Études 018 et 019)

![Preuve taux-distorsion RD et qualité p5 SSIMULACRA2 de l'étude 018](figures/fig8_rd_curves_and_p5_games.png)

*Figure 8 : Étude `018` (`172` encodages, `8` extraits de 8 s / 4 GOP complets). (a) Courbes RD zoomées `D_stock` (`CRF 17 / 16 / 15`) sur `WITCHER3`, `CSGO` et `DOTA2` : `NOVA-40` et `NOVA-60` se placent strictement au-dessus de la frontière stock. (b) `SSIMULACRA2 p5` sur les 8 extraits : `NOVA-60` atteint **`+16,16` vs `prod_old`** sur `WITCHER3` et **`+7,69`** sur `CSGO`.*

![Matrice par extrait des gains multi-métriques de l'étude 018](figures/fig10_per_clip_heatmap_018.png)

*Figure 10 : Matrice exhaustive par extrait des écarts médians bruts (`raw.jsonl`, étude `018`) : (a) `NOVA-40` contre `D_stock` et (b) `NOVA-60` contre `prod_old`. Bleu = amélioration, rouge = dégradation (normalisation par colonne).*

### 8.1 Résultats agrégés, détail par extrait et courbes RD (Étude 018)

`174` lignes (`120` frontière + `16` RD + `36` échelle + `2` témoins) avec `x264-nova` v4.2 (`SLIM3` pour `NOVA-20`/`NOVA-40`, `SLIM4` pour `NOVA-60`) :

| Configuration | `dNEG` | `dNEG p5` | `dS2` | `dS2 p5` | `dXPSNR Y` | CPU % | `MaxRSS` % | Débit % | Pire pic 2 s | SPS/PPS |
|---|---|---|---|---|---|---|---|---|---|---|
| `prod_old` | -1,54 | -1,65 | -2,30 | -2,56 | -0,53 dB | +6,6 % | +9,3 % | -5,6 % | 8977k | 8/8 |
| `D_stock` | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 dB | 0,0 % | 0,0 % | 0,0 % | 8932k | 8/8 |
| **`NOVA-20`** | **+0,03** | **+0,07** | **+0,01** | **+0,23** | **+0,03 dB** | +3,6 % | **`-32,2 %`** [-34,8 ; -28,1] | -0,3 % | 8924k | **8/8** |
| **`NOVA-40`** | **+0,16** | **+0,13** | **+0,25** | **+0,35** | **+0,16 dB** | +5,1 % | **`-9,7 %`** [-11,3 ; +0,8] | +0,6 % | 8604k | **8/8** |
| **`NOVA-60`** | **+0,20** | **+0,15** | **+0,28** | **+0,34** | **+0,17 dB** | +9,3 % | +8,3 % (max `129,9 Mio`) | +0,7 % | 8555k | **8/8** |

**Qualité à débit égal (`NOVA-40` sur courbe RD `D_stock` CRF 17/16/15, médiane `+0,126` VMAF NEG, 7/8 positifs)** :
`WITCHER3 >= +0,492` (`6596k <= 6605k`), `CSGO +0,333`, `DOTA2 +0,143`, `na_Ns5v >= +0,139` (`5326k <= 5385k`), `na_IpEW +0,113`, `ka_DVcc +0,098`, `cx_ZVFS +0,089`, `RUST -0,004` (non contraint VBV à `682k`).

Détail complet par extrait (`NOVA-20` / `NOVA-40` / `NOVA-60` vs `D_stock`, et `dS2 p5` vs `prod_old`) :

| Extrait | Config | `dNEG` | `dp5` | `dS2` | `dS2 p5` | `dS2 p5` vs `prod_old` | `dXPSNR` | CPU % | `MaxRSS` (Mio / %) | Débit % |
|---|---|---|---|---|---|---|---|---|---|---|
| `WITCHER3` | `NOVA-20` | +0,19 | +0,17 | +1,07 | +1,30 | +11,80 | +0,19 | +3,0 % | 78,4 (-27,6 %) | -0,1 % |
| `WITCHER3` | `NOVA-40` | **+0,49** | **+1,61** | **+1,30** | **+3,63** | **+14,13** | +0,22 | +3,4 % | 109,8 (+1,5 %) | -0,1 % |
| `WITCHER3` | `NOVA-60` | **+0,50** | **+1,64** | **+1,40** | **+5,66** | **+16,16** | +0,24 | +6,8 % | 129,2 (+19,4 %) | -0,2 % |
| `CSGO` | `NOVA-20` | +0,07 | +0,19 | +0,17 | +1,10 | +4,38 | +0,10 | +2,7 % | 78,0 (-28,1 %) | -0,3 % |
| `CSGO` | `NOVA-40` | **+0,36** | **+0,83** | **+0,72** | **+2,53** | **+5,80** | +0,29 | +5,4 % | 108,7 (+0,2 %) | +0,6 % |
| `CSGO` | `NOVA-60` | **+0,45** | **+1,27** | **+0,93** | **+4,42** | **+7,69** | +0,37 | +9,7 % | 127,4 (+17,4 %) | +0,8 % |
| `DOTA2` | `NOVA-20` | +0,04 | -0,03 | +0,05 | +0,39 | +2,17 | +0,11 | +3,0 % | 77,3 (-28,3 %) | 0,0 % |
| `DOTA2` | `NOVA-40` | +0,14 | +0,05 | +0,03 | -1,37 | +0,41 | +0,19 | +3,3 % | 109,4 (+1,5 %) | 0,0 % |
| `DOTA2` | `NOVA-60` | +0,19 | -0,07 | -0,05 | -1,57 | +0,21 | +0,19 | +6,9 % | 129,9 (+20,5 %) | +0,1 % |
| `RUST` | `NOVA-20` | -0,05 | +0,20 | +0,11 | +0,29 | +1,43 | +0,07 | +6,3 % | 73,5 (-30,8 %) | -0,8 % |
| `RUST` | `NOVA-40` | +0,02 | +0,13 | +0,29 | +0,44 | +1,57 | +0,12 | +6,3 % | 94,3 (-11,3 %) | +0,7 % |
| `RUST` | `NOVA-60` | +0,02 | +0,13 | +0,29 | +0,44 | +1,57 | +0,12 | +8,9 % | 88,2 (-17,0 %) | +0,7 % |
| `cx_ZVFS` | `NOVA-20` | +0,03 | +0,05 | -0,03 | +0,05 | +2,73 | -0,01 | +4,2 % | 70,3 (-34,8 %) | -0,3 % |
| `cx_ZVFS` | `NOVA-40` | +0,19 | +0,05 | +0,21 | +0,25 | +2,93 | +0,13 | +7,9 % | 96,0 (-11,0 %) | +2,7 % |
| `cx_ZVFS` | `NOVA-60` | +0,20 | +0,04 | +0,26 | +0,25 | +2,93 | +0,15 | +10,0 % | 115,3 (+6,8 %) | +3,2 % |
| `ka_DVcc` | `NOVA-20` | +0,05 | +0,10 | -0,20 | -0,08 | +2,29 | -0,11 | +4,3 % | 69,8 (-35,1 %) | -0,4 % |
| `ka_DVcc` | `NOVA-40` | +0,12 | +0,13 | -0,11 | -0,05 | +2,32 | -0,06 | +4,7 % | 95,0 (-11,7 %) | +0,6 % |
| `ka_DVcc` | `NOVA-60` | +0,14 | +0,16 | -0,08 | -0,04 | +2,34 | -0,05 | +10,2 % | 113,3 (+5,3 %) | +0,8 % |
| `na_IpEW` | `NOVA-20` | +0,01 | +0,02 | -0,16 | -0,14 | +2,69 | -0,01 | +5,1 % | 71,3 (-33,7 %) | -0,3 % |
| `na_IpEW` | `NOVA-40` | +0,31 | +0,30 | +0,78 | +0,50 | +3,33 | +0,55 | +7,7 % | 98,4 (-8,6 %) | +10,8 % |
| `na_IpEW` | `NOVA-60` | +0,41 | +0,38 | +1,08 | +0,48 | +3,30 | +0,76 | +15,9 % | 117,9 (+9,6 %) | +15,7 % |
| `na_Ns5v` | `NOVA-20` | +0,02 | -0,02 | -0,04 | +0,16 | +2,60 | -0,08 | **`-15,7 %`** | 70,5 (-34,6 %) | -3,3 % |
| `na_Ns5v` | `NOVA-40` | +0,14 | +0,04 | +0,17 | +0,26 | +2,70 | +0,01 | **`-13,8 %`** | 96,2 (-10,9 %) | -1,1 % |
| `na_Ns5v` | `NOVA-60` | +0,15 | -0,01 | +0,18 | +0,23 | +2,67 | +0,03 | **`-11,6 %`** | 115,6 (+7,1 %) | -0,7 % |

Note sur `WITCHER3` : le pic glissant de 2 s descend de `8185,0 kb/s` (`prod_old`) et `8181,8 kb/s` (`D_stock`) à `8179,5 kb/s` (`NOVA-20`), `8067,6 kb/s` (`NOVA-40`) et **`7890,5 kb/s`** (`NOVA-60`, sous la barre des `8000 kb/s`).

### 8.2 Passage à l'échelle parallèle `N = 1, 2, 4` (Étude 018, Partie 2)

| Extrait | `N` | Config | Vidéo (`s/s`) | Débit (`i/s`) | Écart débit vs `D` | RAM totale (Mio) | Écart RAM vs `D` |
|---|---|---|---|---|---|---|---|
| `WITCHER3` | 1 | `D_stock` / `NOVA-20` / `NOVA-40` | 0,451 / 0,485 / 0,478 | 27,1 / 29,1 / 28,7 | 0 % / +7,6 % / +5,9 % | 108,2 / 78,2 / 109,6 | 0 % / -27,7 % / +1,3 % |
| `WITCHER3` | 2 | `D_stock` / `NOVA-20` / `NOVA-40` | - | 66,5 / 64,7 / 63,2 | - | 217,0 / 156,8 / 218,9 | - |
| `WITCHER3` | 4 | `D_stock` / `NOVA-20` / `NOVA-40` | 2,112 / 2,058 / 2,022 | 126,7 / 123,5 / 121,3 | 0 % / -2,6 % / -4,3 % | 433,9 / 313,4 / 438,9 | 0 % / -27,8 % / +1,1 % |
| `na_Ns5v` | 1 | `D_stock` / `NOVA-20` / `NOVA-40` | 0,571 / 0,591 / 0,648 | 34,2 / 35,5 / 38,9 | 0 % / +3,5 % / +13,6 % | 107,9 / 70,5 / 96,2 | 0 % / -34,6 % / -10,8 % |
| `na_Ns5v` | 2 | `D_stock` / `NOVA-20` / `NOVA-40` | - | 74,0 / 87,3 / 87,9 | - | 216,1 / 141,3 / 193,2 | - |
| `na_Ns5v` | 4 | `D_stock` / **`NOVA-20`** / **`NOVA-40`** | 2,360 / **2,746** / **2,750** | 141,6 / **164,8** / **165,0** | 0 % / **`+16,4 %`** / **`+16,5 %`** | 431,8 / **282,8** / **385,5** | 0 % / **`-34,5 %`** / **`-10,7 %`** |

Verdicts `018` : **H2, H3 et H4 confirmées**. H1 rejetée sur le pic froid initial `vbv-init=0.9` (pire chez `prod_old` `8977k` et `D_stock` `8932k` que chez `NOVA-40` `8604k` et `NOVA-60` `8555k` ; SPS/PPS **8/8**). H5 rejetée de 2 points sur le seul `WITCHER3` en `SLIM3` (`SLIM4` ramène `WITCHER3` à `-33,0 %` à `la=20` et `-7,2 %` à `la=40` dans `016`).

### 8.3 Planches zoomées 2x sur les 5 % d'images les plus abîmées (Étude 019)

Recadrages plus proche voisin `2x` (`240x240` agrandi sans lissage) générés depuis les flux alignés `.y4m` de `018` :

| Jeu | Image | Recadrage `(x, y, w, h)` | `prod_old` (NEG) | `D_stock` (NEG) | `NOVA-60` (NEG) | Gain vs `D` / `prod_old` |
|---|---|---|---|---|---|---|
| `WITCHER3` | `#235` | `(80, 280, 240, 240)` | 71,53 | 82,52 | **85,67** | **`+3,15` / `+14,14`** |
| `CSGO` | `#469` | `(120, 160, 240, 240)` | 84,85 | 89,86 | **95,10** | **`+5,24` / `+10,25`** |

**`WITCHER3` image #235 (zoom 2x sans interpolation)** : `prod_old` réduit les roseaux et racines sombres en aplats avec halos autour du texte « Game Saved » ; `D_stock` rend le texte propre mais lisse les tiges ; `NOVA-60` restaure les arêtes verticales et le grain à débit `-0,2 %` plus bas que `D_stock`.

![WITCHER3 image #235 zoom 2x p5](studies/019-preuve-visuelle-p5/crops/WITCHER3_p5_zoom2x.png)

**`CSGO` image #469 (zoom 2x sans interpolation)** : `prod_old` gomme la maçonnerie du mur de pierre et l'herbe ; `D_stock` reste mou sur les joints ; `NOVA-60` (`95,10` NEG, `+5,24` au-dessus de `D`) retrouve les joints de pierre, les plis et le feuillage près de la référence sans perte.

![CSGO image #469 zoom 2x p5](studies/019-preuve-visuelle-p5/crops/CSGO_p5_zoom2x.png)

**Résultat de la séance humaine en aveugle (`15/18` réponses archivées dans `studies/019-preuve-visuelle-p5/answers.jsonl` + `key.json`)** : séance **incomplète et non concluante** après que l'observateur a rencontré 4 essais `RUST` consécutifs tronqués à `37 trames = 0,6 s` (source locale `RUST.mkv` incomplète) et a arrêté au 15e essai. Le témoin de qualité vu (essai 3, `CSGO` vs `CRF 34`) est réussi (`1/1` en `3,1 s`). Sur les essais valides de 8 s hors `RUST` (`WITCHER3`, `CSGO`, `DOTA2`), `NOVA-60` est choisi **`3/6` contre `prod_old`** (`CSGO 2/2`, `DOTA2 1/2`, `WITCHER3 0/2`) et **`1/4` contre `D_stock`** (`CSGO 1/2`, `DOTA2 0/1`, `WITCHER3 0/1`) ; total brut incluant les 4 essais `RUST` tronqués : `4/8` vs `prod_old` et `2/6` vs `D_stock`. À lecture continue 60 i/s, les gains H.264 intra-codec de `+1,5` à `+3,8` VMAF NEG restent donc proches du hasard (comme en `013`, `9/16`) : le gain opérationnel irréfutable de `x264-nova` est la réduction RAM/CPU et la marge `p5` métrique, pas une différence évidente en lecture fluide.

---

## 9. Streams IRL réels : caractérisation du corpus et frontière `x264-nova` v5.1 (Études 020 et 022)

![Profil du corpus IRL réel anonymisé](figures/fig4_irl_corpus_profile.png)

*Figure 4 : Étude `020` (`6` streams IRL réels anonymisés). (a) Flux optique `p90` en 720p (`7,1` à `15,4 px/tr` sur les scènes mobiles, soit 7x à 15x le rayon 1 pixel de `me=dia`). (b) Complexité spatio-temporelle `SI` / `TI` (taille du marqueur proportionnelle à la gigue `J_rms` allant jusqu'à `4,40 ms`).*

### 9.1 Profil physique des 6 extraits IRL anonymisés (Étude 020)

| Extrait | Résolution | Cadence effective | Gigue `J_rms` | Doublons source | Luma `Y` | `SI` | `TI` | Flux médian | Flux `p90` (720p) | Débit source |
|---|---|---|---|---|---|---|---|---|---|---|
| `irl_01_motion60` | 1920x1080 | 58,8 i/s | 0,99 ms | 3,1 % | 86,7 | 50,2 | 5,04 | 4,1 px/tr | **7,9 px/tr** | 5040 kb/s |
| `irl_02_walk60` | 1920x1080 | 58,8 i/s | 1,69 ms | 3,5 % | 119,5 | 79,2 | 7,08 | 3,2 px/tr | **7,6 px/tr** | 6302 kb/s |
| `irl_03_night60` | 1920x1080 | 58,8 i/s | **2,50 ms** | **10,5 %** | **32,9** | 32,9 | 3,25 | 1,7 px/tr | **7,1 px/tr** | 3453 kb/s |
| `irl_04_detail60` | 1920x1080 | 58,8 i/s | 0,58 ms | 10,6 % | 120,5 | **95,7** | 1,57 | 0,4 px/tr | 0,6 px/tr | 3422 kb/s |
| `irl_05_walk30` | 1280x720 | 30,3 i/s | **2,67 ms** | 0,0 % | 131,5 | **93,4** | **10,85** | **6,6 px/tr** | **13,2 px/tr** | 2134 kb/s |
| `irl_06_street30` | 1280x720 | 30,3 i/s | **4,40 ms** | 0,0 % | 115,3 | 73,3 | **11,10** | **6,8 px/tr** | **15,4 px/tr** | 2172 kb/s |

Trois constats qui manquent aux bancs synthétiques de jeux : (1) **VFR réelle et gigue 4G/5G** (aucun flux n'est 60,000 ou 30,000 constant) ; (2) **déplacements globaux de caméra** jusqu'à `15,4 px/tr` ; (3) **basse lumière nocturne** (`Y=32,9`) et **surimpressions chat** (piège naturel pour les interpolateurs et stabilisateurs).

### 9.2 Frontière `NOVA5-20`, `NOVA5-40`, `NOVA5-60` sur IRL (Étude 022)

![Frontière de Pareto x264-nova v5.1 sur 6 streams IRL réels](figures/fig3_nova5_irl_pareto.png)

*Figure 3 : Étude `022` (`104` lignes : `90` IRL + `12` RD + `2` témoins, 8 s / 4 GOP par extrait, `x264-nova` v5.1 `SLIM5 + DUP v2 + QPADAPT + ADAPTME + VBVGUARD`). `NOVA5-40` et `NOVA5-60` dominent `prod_old` et `D_stock` en `VMAF NEG p5`, `SSIMULACRA2 p5` et `MaxRSS` avec SPS/PPS 6/6.*

Médianes sur les 6 extraits IRL contre `D_stock` (`[IC 95 %]`) :

| Configuration | `dNEG` | `dNEG p5` | `dsigma_t` | `dS2` | `dS2 p5` | `dXPSNR Y` | CPU % | `MaxRSS` % | Débit % | SPS/PPS |
|---|---|---|---|---|---|---|---|---|---|---|
| `prod_old` | -1,59 | -1,48 | -0,074 | -2,29 | -2,45 | -0,55 dB | +7,2 % [+3,7 ; +11,5] | +9,9 % [+7,8 ; +11,8] | -4,4 % | 6/6 |
| `D_stock` | +0,00 | +0,00 | +0,000 | +0,00 | +0,00 | +0,00 dB | +0,0 % | +0,0 % | +0,0 % | 6/6 |
| `NOVA5-20` (`ADAPTME=1`) | +0,03 | +0,03 | +0,004 | -0,05 | +0,11 | +0,01 dB | +4,4 % [-9,3 ; +5,7] | **`-35,7 %`** [-38,4 ; -34,2] | -0,8 % | **6/6** |
| **`NOVA5-40`** (`ADAPTME=1`+`VBVGUARD`) | **`+0,19`** | **`+0,16`** | +0,029 | **`+0,27`** | **`+0,43`** | **`+0,07 dB`** | +7,5 % [-7,0 ; +24,1] | **`-13,1 %`** [-18,4 ; -10,0] | +0,0 % | **6/6** |
| **`NOVA5-60`** (`ADAPTME=2`+`VBVGUARD`) | **`+0,21`** | **`+0,18`** | +0,024 | **`+0,31`** | **`+0,48`** | **`+0,10 dB`** | +20,1 % [+4,9 ; +47,2] | +6,9 % [-0,3 ; +12,3] | +0,0 % | **6/6** |

Détail par extrait IRL (incluant les déclenchements `adaptme_hits / vbvguard_hits`) :

| Extrait IRL | Config | `dNEG` | `dNEG p5` | `dS2` | `dS2 p5` | `dXPSNR` | CPU % | `MaxRSS` (Mio / %) | `adaptme` / `vbvguard` |
|---|---|---|---|---|---|---|---|---|---|
| `irl_01_motion60` | `NOVA5-20` / `40` / `60` | +0,19 / +0,21 / +0,21 | +0,58 / +0,73 / +0,79 | +0,35 / +0,36 / +0,36 | +0,81 / +0,73 / +0,75 | +0,08 / +0,08 / +0,09 | +5,5 % / +6,8 % / +31,8 % | 66,6 (-38,2 %) / 89,7 (-16,8 %) / 109,7 (+1,8 %) | `234 / 0` ; `234 / 2` ; `234 / 2` |
| **`irl_02_walk60`** | `NOVA5-20` / **`40`** / **`60`** | +0,12 / **`+0,59`** / **`+0,62`** | +0,19 / **`+1,61`** / **`+1,86`** | +0,12 / **`+0,54`** / **`+0,60`** | +0,20 / **`+2,28`** / **`+3,25`** | +0,04 / **`+0,22`** / **`+0,24`** | +3,6 % / +38,7 % / +62,6 % | 71,5 (-34,3 %) / **97,2 (-10,6 %)** / 120,1 (+10,4 %) | `254 / 0` ; **`254 / 333`** ; **`254 / 320`** |
| `irl_03_night60` | `NOVA5-20` / `40` / `60` | +0,04 / +0,08 / +0,08 | +0,02 / +0,08 / +0,06 | -0,01 / +0,06 / +0,07 | +0,09 / -0,08 / -0,08 | +0,01 / +0,05 / +0,07 | +5,2 % / +8,1 % / +20,3 % | 65,4 (-39,9 %) / 85,4 (-21,4 %) / 104,2 (-4,2 %) | `122 / 0` |
| `irl_04_detail60` | `NOVA5-20` / `40` / `60` | -0,00 / +0,26 / +0,32 | +0,01 / +0,17 / +0,22 | -0,08 / +0,64 / +0,86 | -0,00 / +0,62 / +0,67 | -0,00 / +0,43 / +0,54 | +6,0 % / +9,5 % / +14,9 % | 70,9 (-34,1 %) / 97,5 (-9,4 %) / 122,1 (+13,4 %) | **`0 / 0`** (zéro faux positif) |
| `irl_05_walk30` | `NOVA5-20` / `40` / `60` | +0,01 / +0,17 / +0,21 | -0,00 / +0,16 / +0,14 | -0,15 / +0,18 / +0,25 | +0,14 / +0,24 / +0,29 | -0,11 / +0,06 / +0,11 | **`-14,7 %`** / **`-12,7 %`** / -5,1 % | 71,2 (-34,5 %) / 96,9 (-10,9 %) / 120,8 (+11,1 %) | `94 / 0` |
| `irl_06_street30` | `NOVA5-20` / `40` / `60` | +0,03 / +0,10 / +0,12 | +0,05 / +0,07 / +0,12 | -0,16 / -0,04 / -0,01 | -0,15 / -0,14 / -0,18 | -0,13 / -0,05 / -0,02 | -3,9 % / -1,2 % / +19,9 % | 68,5 (-36,9 %) / 91,8 (-15,4 %) / 112,3 (+3,5 %) | `267 / 0` |

**Gain RD à débit égal (`NOVA5-40` vs `D_stock` CRF 17/16/15)** : médiane **`+0,114` VMAF NEG** (`5/6` positifs) : `irl_01 >= +0,301` (`6579k <= 6579k`), `irl_02 +0,608` (`6585k`), `irl_03 >= +0,075` (`3648k <= 3652k`), `irl_04 -0,015` (statique `ah=0, vh=0`), `irl_05 +0,127` (`6090k`), `irl_06 >= +0,101` (`4672k <= 4712k`).

**Verdicts `022` (3/4 confirmées)** : **H1** (SPS/PPS 6/6) **confirmée** ; **H3** (`NOVA5-40`, `dsigma_t = +0,029 <= +0,05` et **`-0,082`** sur `irl_02_walk60`) **confirmée** ; **H4** (`NOVA5-60` vs `prod_old` : **`+1,76` NEG**, **`+2,58` S2 p5**, jusqu'à `+5,38` NEG p5 et `+8,26` S2 p5 sur `irl_02`, `MaxRSS <= 122,1 Mio`) **confirmée** ; **H2 rejetée** sur le seul seuil CPU de `irl_06_street30` (`-3,9 %` contre `<= -12 %`), car `15,4 px/tr` déclenche `ADAPTME` sur 267 trames uniques.

---

## 10. Découverte du « faux 60 i/s » IRL, fluidité `RIFE v4.6` GPU et rejet de `vidstab` (Étude 023)

![Découverte du faux 60 i/s IRL et effondrement de la saccade sous RIFE v4.6 GPU](figures/fig5_fluidity_rife_groundtruth.png)

*Figure 5 : Étude `023` (`21` lignes : `18` encodages `NOVA5-40` + `3` références `gt60`). (a) `RIFE v4.6` GPU fait chuter le coefficient de saccade `flow_step_cv` de `-44 %` à `-65 %` sur **5/5** flux IRL. (b) Sur les flux mobiles natifs 30 i/s, `RIFE v4.6` seul réduit les à-coups `shake_hf_rms` de `-83,7 %` à `-93,1 %` en gardant le chat fixe net (`L1 = 1,53..1,81`), tandis que `vidstab` plein cadre déplace/rogne le chat (`L1 = 32,90..33,76`).*

### 10.1 Découverte majeure : 50 % à 72 % d'images figées dans les sources « 60 i/s »

En inspectant la référence `gt60` de la Partie A, l'étude `023` révèle la vraie cause des saccades perçues sur les rediffusions IRL annoncées « 1080p60 » :
- `irl_01_motion60` (`58,8 i/s` conteneur) : **`49,9 %` d'images figées**, `flow_step_cv = 1,221`.
- `irl_02_walk60` (`58,8 i/s` conteneur) : **`50,1 %` d'images figées**, `flow_step_cv = 1,496`.
- `irl_03_night60` (`58,8 i/s` conteneur) : **`72,4 %` d'images figées**, `flow_step_cv = 1,784` (caméra nocturne descendue autour de 16-20 i/s réels).

Conséquence méthodologique directe : les trames impaires de `gt60` étant elles-mêmes des doublons figés de la source, mesurer `PSNR` ou `VMAF NEG` contre `gt60` avantage mécaniquement la copie (`dup_fps60`) et pénalise tout vrai interpolateur (`blend_50`, `minterpolate`, `rife_v46`). Cela provoque le **rejet honnête de H1** tout en mettant en lumière le vrai gisement de fluidité.

### 10.2 Partie A : décimation 60 -> 30 -> 60 i/s (`dup`, `blend_50`, `minterpolate`, `RIFE v4.6`)

| Extrait | Méthode | PSNR impair | VMAF NEG | S2 | `sigma_t` | `flow_step_cv` | Figées | Vitesse | Débit | `bad_deltas` |
|---|---|---|---|---|---|---|---|---|---|---|
| `irl_01_motion60` | `dup_fps60` | 31,62 dB | 61,37 | 28,74 | 39,376 | 1,245 | 50,3 % | 102,0 i/s | 6090k | 0 |
| `irl_01_motion60` | `blend_50` | 31,54 dB | 55,88 | 26,77 | 13,890 | 0,457 | 0,6 % | 174,4 i/s | 5738k | 0 |
| `irl_01_motion60` | `minterpolate` | 30,19 dB | 55,45 | 20,94 | 15,485 | 0,531 | 1,0 % | 11,8 i/s | 6559k | 0 (`479 tr.`) |
| `irl_01_motion60` | **`rife_v46`** | 30,00 dB | 55,39 | 19,73 | **13,859** | **`0,534 (-57,1 %)`** | **0,6 %** | 27,7 i/s* | 6585k | 0 |
| `irl_02_walk60` | `dup_fps60` | 31,97 dB | 74,72 | 33,46 | 32,508 | 1,511 | 50,3 % | 2580,6 i/s | 6546k | 0 |
| `irl_02_walk60` | `blend_50` | 28,20 dB | 65,13 | 19,02 | 17,364 | 0,591 | 0,6 % | 74,6 i/s | 6585k | 0 |
| `irl_02_walk60` | `minterpolate` | 26,13 dB | 63,78 | 8,49 | 17,893 | 0,803 | 1,9 % | 13,1 i/s | 6555k | 0 (`479 tr.`) |
| `irl_02_walk60` | **`rife_v46`** | 25,11 dB | 61,73 | 5,31 | 18,284 | **`0,805 (-46,7 %)`** | **0,6 %** | 21,4 i/s* | 6582k | 0 |
| `irl_03_night60` | `dup_fps60` | 47,30 dB | 92,72 | 83,72 | 1,431 | 1,860 | 73,7 % | 1179,4 i/s | 3352k | 0 |
| `irl_03_night60` | `blend_50` | 33,53 dB | 65,63 | 46,78 | 16,200 | 1,048 | 57,2 % | 79,6 i/s | 3404k | 0 |
| `irl_03_night60` | `minterpolate` | 32,00 dB | 65,55 | 42,06 | 16,869 | 1,051 | 55,3 % | 10,5 i/s | 3773k | 0 (`479 tr.`) |
| `irl_03_night60` | **`rife_v46`** | 31,62 dB | 65,28 | 40,79 | 15,571 | **`1,037 (-44,2 %)`** | **55,1 %** | 63,2 i/s* | 3759k | 0 |

(*) Vitesse CLI `rife-ncnn-vulkan` incluant les écritures/lectures PNG sans perte sur disque (`2,3x` plus rapide que `minterpolate` en médiane, jusqu'à `6,0x` sur `irl_03_night60`). **SPS/PPS identiques sur `18/18` encodages** (`fb6247a28071:b0bb218bdaca`) et `bad_deltas = 0` sur `18/18`.

### 10.3 Partie B : flux mobiles natifs 30 i/s et piège des surimpressions chat

| Extrait | Chaîne | `flow_step_cv` | Figées | `shake_hf_rms` | Bande chat `L1` (/255) | Débit `NOVA5-40` | QP moy. | `bad_deltas` |
|---|---|---|---|---|---|---|---|---|
| `irl_05_walk30` | `dup_60` | 1,163 | 50,3 % | 2,046 px | 0,00 | 5981k | 19,45 | 0 |
| `irl_05_walk30` | **`rife_60`** | **`0,410 (-64,8 %)`** | **1,5 %** | **`0,333 px (-83,7 %)`** | **`1,81`** (net) | 6386k | 21,29 | 0 |
| `irl_05_walk30` | `stab_rife_60` | 0,408 | 1,0 % | 0,357 px | **`32,90` (rogné)** | 6492k | 21,58 | 0 |
| `irl_06_street30` | `dup_60` | 1,427 | 50,5 % | 8,347 px | 0,00 | 4656k | 18,76 | 0 |
| `irl_06_street30` | **`rife_60`** | **`0,701 (-50,9 %)`** | **1,0 %** | **`0,580 px (-93,1 %)`** | **`1,53`** (net) | 5776k | 19,70 | 0 |
| `irl_06_street30` | `stab_rife_60` | 0,706 | 1,0 % | 0,699 px | **`33,76` (rogné)** | 6516k | 19,89 | 0 |

Verdicts `023` : **H2 confirmée `5/5`** (`-57,1 %`, `-46,7 %`, `-44,2 %`, `-64,8 %`, `-50,9 %`), **H3 partielle** (`18/18` SPS/PPS et `bad_deltas = 0` ; `minterpolate` rend `479` trames au lieu de `480`), **H1 rejetée** (artefact des sources 30-en-60) et **H4 rejetée** (`vidstab` dégrade le chat fixe et ajoute `+106` à `+740 kb/s` sans améliorer `shake_hf_rms`).

### 10.4 Inspection visuelle des recadrages 2x (5 planches)

**1. Mouvement de marche (`irl_01_motion60`, trame impaire `f201`)** : `blend_50` crée une double exposition nette des chaussures ; `minterpolate` adoucit les contours ; `RIFE v4.6` reconstruit un volume cohérent au point médian.

![Étude 023 Partie A irl_01_motion60 f201](studies/023-fluidite-rife-stabilisation/crops/partA_irl_01_motion60_odd_f201.png)

**2. Mode de défaillance réel sur chat défilant (`irl_02_walk60`, trame impaire `f191`)** : à l'extrême droite, lorsqu'un message de chat saute brutalement pendant un mouvement de caméra, le flux optique `RIFE v4.6` tord et dédouble temporairement les lettres du chat (contrairement à `dup`/`blend`/`minterpolate`). Une mise en production sur flux avec chat défilant doit masquer le HUD ou retomber sur la copie lors d'un saut de texte.

![Étude 023 Partie A irl_02_walk60 f191](studies/023-fluidite-rife-stabilisation/crops/partA_irl_02_walk60_odd_f191.png)

**3. Basse lumière nocturne (`irl_03_night60`, trame impaire `f131`)** : illustration du cas extrême à `72,4 %` d'images figées ; sur les transitions réelles en faible luminosité, `RIFE v4.6` évite le dédoublement de la main et du tissu visible dans `blend_50`.

![Étude 023 Partie A irl_03_night60 f131](studies/023-fluidite-rife-stabilisation/crops/partA_irl_03_night60_odd_f131.png)

**4. Surimpression chat fixe et scène centrale (`irl_05_walk30`, `f121`)** : `RIFE v4.6 + NOVA5` (au centre) garde le texte superposé net (`L1 = 1,81`). `vidstab + RIFE + NOVA5` (à droite) zoome et décale l'image, rognant presque tout le chat (`L1 = 32,90`).

![Étude 023 Partie B irl_05_walk30 f121](studies/023-fluidite-rife-stabilisation/crops/partB_irl_05_walk30_f121.png)

**5. Deuxième témoin mobile 30 i/s (`irl_06_street30`, `f121`)** : même constat sans appel (`RIFE v4.6` seul : chat intact `L1 = 1,53` et `-93,1 %` d'à-coups ; `vidstab` : chat hors cadre `L1 = 33,76` et `+740 kb/s` perdus).

![Étude 023 Partie B irl_06_street30 f121](studies/023-fluidite-rife-stabilisation/crops/partB_irl_06_street30_f121.png)

**Résultat de la séance humaine en aveugle (`10/10 = 100,0 %`, `p = 0,00098`, archivé dans `studies/023-fluidite-rife-stabilisation/answers.jsonl` + `key.json`)** :
- **`RIFE v4.6` contre duplication d'images (`dup_60` / `dup_fps60`)** : **`8 / 8` (`100 %`, `p = 1/256 = 0,39 %`)**, soit `4/4` sur les sources 30 i/s natives (`irl_05_walk30`, `irl_06_street30`) et `4/4` sur les sources 30-en-60 (`irl_01_motion60`, `irl_02_walk60`, `irl_03_night60`).
- **`RIFE v4.6` seul contre `vidstab + RIFE`** : **`2 / 2` (`100 %`)**, rejet de `vidstab` en aveugle en `4,2` à `4,3 s` sur les deux extraits.
- **Zéro biais de côté et décision rapide** : l'essai 6 plaçait `rife_v46` à gauche (`1`) contre `dup_fps60` à droite (`2`), choisi côté `1` en `4,3 s` ; temps médian de décision `5,75 s` (plage `2,7` à `15,4 s`), médiane de `1` bascule A/B.
- **Contraste clé de la thèse** : en lecture 60 i/s réelle, corriger la fluidité temporelle (`RIFE v4.6`, **`10/10`** en aveugle) est immédiatement indiscutable pour un humain, alors que les écarts spatiaux H.264 intra-codec (`013` `9/16`, `019` `3/6` / `1/4` hors `RUST`) restent proches du hasard en mouvement.

---

## 11. Affrontement de 4 générations de codecs sur corpus IRL réel (Étude 024)

![Affrontement de 4 générations de codecs à 3000 kb/s sur corpus IRL réel](figures/fig6_four_generations_codecs.png)

*Figure 6 : Étude `024` (`84` encodages en une passe temps réel ABR + `2` témoins sur 6 extraits IRL, 8,000 s / 480 trames). À demi-débit (`3000 kb/s`) : (a) `av1_svt_p8` (`252 i/s`) et `hevc_nvenc_10b` (`248 i/s`) dépassent largement le seuil temps réel `60 i/s` ; `h264_nova5` en **1 seul thread** atteint `35,1 i/s` et devance `vvc_vvenc_faster` (`29,4 i/s`). (b) `h264_nova5` (`95,7 Mio`) surclasse tous les codecs CPU nouvelle génération en `SSIMULACRA2 p5` (`70,16` vs `59,93..64,21`) avec 4,2x à 8,9x moins de RAM.*

Protocole strictement homogène (GOP 2 s = 120 images, décodage final vers `yuv420p` BT.709 commun) opposant :
1. `h264_prod_old` : H.264 8 bits x264 stock (4 threads, `veryfast`, `me=hex`, `trellis=0`, `la=10`, `aq=1.0`).
2. `h264_nova5` : H.264 8 bits `x264-nova` v5.1 (`NOVA5-40`, 1 thread, `SLIM5+DUP+QPADAPT+ADAPTME=1+VBVGUARD=1`).
3. `hevc_x265_10b` : H.265/HEVC 10 bits `libx265` (`preset=faster`, `pools=4`, VBV).
4. `av1_svt_p8` : AV1 10 bits `libsvtav1` (`preset=8`, `tune=0`, `rc=1:tbr=...`, `lp=4`).
5. `av1_svt_p6_fg` : AV1 10 bits `libsvtav1` (`preset=6`, `tune=0`, `film-grain=8`, `rc=1:tbr=...`, `lp=4`).
6. `vvc_vvenc_faster` : H.266/VVC 10 bits `libvvenc` (`preset=faster`, `qpa=1`, `period=2`, 4 threads).
7. `hevc_nvenc_10b` : HEVC 10 bits matériel GPU RTX 3070 Ti (`preset=p7`, `tune=hq`, `rc=vbr`, `spatial-aq=1`, `temporal-aq=1`, `rc-lookahead=32`, `p010le`).

### 11.1 Régime 6000 kb/s (plafond diffusion actuelle)

| Encodeur | Débit livré | VMAF NEG | NEG `p5` | `sigma_t` | `SSIMULACRA2` | `S2 p5` | `XPSNR Y` | `CAMBI` | Vitesse | `>= 60 i/s` | Pic RAM |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `h264_prod_old` (4t) | 6114k | 93,05 | 91,70 | 0,702 | 83,23 | 81,22 | 40,91 | 2,108 | 40,3 i/s | 0/6 | 120,4 Mio |
| **`h264_nova5` (1t)** | 6032k | **93,92** | **92,56** | 0,762 | **83,84** | **81,23** | 41,05 | 2,099 | 36,9 i/s | 0/6 (1t) | **`96,7 Mio`** |
| `hevc_x265_10b` (4t) | 6146k | 93,48 | 91,55 | 0,866 | 80,68 | 75,02 | 41,65 | 0,359 | 70,8 i/s | 5/6 | 407,1 Mio |
| `av1_svt_p8` (4t) | 6060k | 93,09 | 91,50 | 0,770 | 76,61 | 69,68 | 40,13 | 0,329 | **`257,3 i/s`** | **6/6** | 708,6 Mio |
| `av1_svt_p6_fg` (4t) | 5907k | 93,42 | 92,23 | **`0,509`** | 77,89 | 73,84 | 40,91 | **`0,000`** | 67,3 i/s | 4/6 | 858,6 Mio |
| `vvc_vvenc_faster` (4t) | 5076k | 93,49 | 91,40 | 1,087 | 79,78 | 73,74 | **`42,23`** | 0,324 | 16,8 i/s | 0/6 | 606,6 Mio |
| **`hevc_nvenc_10b` (GPU)** | 6036k | **`94,02`** | 92,46 | 0,719 | **`84,99`** | **`82,90`** | 41,92 | 0,396 | **`260,5 i/s`** | **6/6** | 453,7 Mio |

### 11.2 Régime 3000 kb/s (stress test demi-débit)

| Encodeur | Débit livré | VMAF NEG | NEG `p5` | `sigma_t` | `SSIMULACRA2` | `S2 p5` | `XPSNR Y` | `CAMBI` | Vitesse | `>= 60 i/s` | Pic RAM |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `h264_prod_old` (4t) | 3061k | 87,78 | 85,58 | 0,959 | 72,21 | 68,35 | 37,57 | 2,427 | 30,9 i/s | 0/6 | 119,7 Mio |
| **`h264_nova5` (1t)** | 3017k | **90,44** | **`88,04`** | 1,153 | **`75,53`** | **`70,16`** | 38,08 | 2,359 | 35,1 i/s | 0/6 (1t) | **`95,7 Mio`** |
| `hevc_x265_10b` (4t) | 3085k | 89,38 | 85,28 | 1,726 | 68,93 | 60,09 | 38,84 | 0,344 | 93,7 i/s | 5/6 | 405,8 Mio |
| `av1_svt_p8` (4t) | 3060k | 89,60 | 86,24 | 1,472 | 67,65 | 59,93 | 38,13 | 0,392 | **`252,0 i/s`** | **6/6** | 713,8 Mio |
| `av1_svt_p6_fg` (4t) | 3028k | **`90,50`** | 87,94 | **`0,891`** | 70,09 | 64,21 | 39,10 | **`0,000`** | 64,9 i/s | 4/6 | 856,4 Mio |
| `vvc_vvenc_faster` (4t) | 2717k | 89,50 | 85,54 | 2,325 | 69,01 | 61,70 | **`39,55`** | 0,333 | 29,4 i/s | 0/6 | 580,8 Mio |
| **`hevc_nvenc_10b` (GPU)** | 3007k | 90,04 | 86,51 | 1,572 | **74,99** | **`71,38`** | 39,02 | 0,412 | **`248,1 i/s`** | **6/6** | 452,3 Mio |

### 11.3 Focus basse lumière nocturne (`irl_03_night60` : 10 bits et `film-grain=8`)

| Encodeur (`irl_03_night60` @ 3000k) | Débit | VMAF NEG | NEG `p5` | `SSIMULACRA2` | `S2 p5` | **`CAMBI` (banding)** | Vitesse |
|---|---|---|---|---|---|---|---|
| `h264_prod_old` | 3078k | 90,82 | 88,32 | 82,60 | 78,45 | 11,890 | 31,8 i/s |
| `h264_nova5` | 3012k | 92,22 | 89,78 | 84,69 | 80,42 | 11,609 | 43,7 i/s |
| `hevc_x265_10b` | 3098k | 93,19 | 91,01 | 83,83 | 78,42 | 3,945 (`3x` moins) | 103,2 i/s |
| `av1_svt_p8` | 3060k | 92,93 | 91,11 | 81,68 | 74,64 | 3,974 (`3x` moins) | 284,5 i/s |
| **`av1_svt_p6_fg`** (`film-grain=8`) | 2868k | 93,08 | **`91,79`** | 81,92 | 77,20 | **`0,182` (`64x` moins)** | 37,2 i/s |
| `vvc_vvenc_faster` | 2518k | 93,07 | 90,75 | 82,50 | 76,18 | 3,884 (`3x` moins) | 20,8 i/s |
| `hevc_nvenc_10b` | 3008k | 92,55 | 89,68 | **`86,47`** | **`82,52`** | 4,418 | 262,9 i/s |

**Pourquoi `x264-nova` v5.1 bat les encodeurs CPU nouvelle génération en `S2`/`S2 p5` en 1 passe ABR IRL** : deux causes mesurées : (1) la stabilité du contrôle VBV 1 passe de x264 renforcé par `VBVGUARD`/`ADAPTME` (`sigma_t = 1,153` contre `1,472` à `2,325` chez SVT-AV1/x265/VVenC) et (2) `DUP` v2 qui refuse de gaspiller des bits sur les doublons 30-en-60. Sur les 12 encodages principaux, le pic RAM médian est de **`96,3 Mio`** (`h264_nova5`) contre **`406,7 Mio`** (`hevc_x265_10b`), **`453,6 Mio`** (`hevc_nvenc_10b`), **`599,1 Mio`** (`vvc_vvenc_faster`), **`709,6 Mio`** (`av1_svt_p8`) et **`857,0 Mio`** (`av1_svt_p6_fg`).

*Note méthodologique sur l'asymétrie OS/mesure* : les encodages H.264 (`h264_prod_old`, `h264_nova5`) tournent dans WSL2 (`/usr/bin/time -v`, `MaxRSS` Linux natif), tandis que `libx265`, `libsvtav1`, `libvvenc` et `hevc_nvenc` tournent via `ffmpeg` Windows (`GetProcessMemoryInfo` `PeakWorkingSetSize`). Les scores de qualité (`VMAF NEG`, `SSIMULACRA2`, `XPSNR`, `CAMBI`) sont 100 % comparables sur le même maître décodé ; `wall_fps` et `Pic RAM` intègrent ce léger biais de mesure inter-OS, mentionné ici par transparence.

Verdicts `024` : **H3 confirmée** (densité RAM imbattable), **H2 partielle** (`av1_svt_p8` 6/6, `hevc_nvenc_10b` 6/6, `vvc_vvenc_faster` 0/6 ; `h264_nova5` à 1 seul thread reste à `35-37 i/s` sur WSL2), **H1 rejetée** sur la médiane 1 passe ABR (`av1_svt_p8` : `+0,69` NEG, `-7,67` S2 p5 vs `h264_nova5` ; `vvc_vvenc_faster` : `+1,17` NEG, `-2,71` S2 p5), **H4 mesurée et confirmée visuellement** (`CAMBI` `11,609 -> 0,182`, légère pénalité pixel `S2` `84,69 -> 81,92`).

### 11.4 Planches comparatives visuelles à 3000 kb/s

**1. Mouvement 60 i/s intense (`irl_01_motion60`, trame `f361`, 3000 kb/s)** : sur cette trame très mobile, `vvc_vvenc_faster` (`NEG 87,6 / S2 69,8` à `3083k`) et `av1_svt_p6_fg` (`NEG 88,1 / S2 67,2` à `3068k`) détachent `h264_prod_old` (`81,5 / 63,3`), tandis que `h264_nova5` (`85,0 / 67,3` à `3211k`) rattrape `hevc_nvenc_10b` (`85,2 / 67,3`) et dépasse `hevc_x265_10b` (`S2 66,8`) et `av1_svt_p8` (`S2 66,4`).

![Affrontement 4 générations 3000 kb/s irl_01_motion60 f361](studies/024-quatre-generations-codecs/crops/4gen_3000k_irl_01_motion60_f361.png)

**2. Scène nocturne sombre (`irl_03_night60`, trame `f11`, 3000 kb/s)** : les dégradés sombres derrière la grille exposent le banding 8 bits (`CAMBI` `11,61` à `11,89`). Le 10 bits réduit le banding de `3x`, et `av1_svt_p6_fg` (`film-grain=8`, `2868k`) l'efface visuellement (`CAMBI = 0,182`). `hevc_nvenc_10b` conserve la meilleure note `S2` (`86,5`), tandis que `vvc_vvenc_faster` livre `NEG 93,1 / S2 82,5` à seulement `2518k`.

![Affrontement 4 générations 3000 kb/s irl_03_night60 f11](studies/024-quatre-generations-codecs/crops/4gen_3000k_irl_03_night60_f11.png)

**3. Marche 30 i/s haute texture (`irl_05_walk30`, trame `f11`, 3000 kb/s)** : sur cette scène de rue encodée en 1 passe ABR, `h264_nova5` (`NEG 89,8 / S2 72,9` à `2976k`) surpasse en `SSIMULACRA2` tous les concurrents, y compris `av1_svt_p6_fg` (`69,0`), `av1_svt_p8` (`66,4`), `hevc_x265_10b` (`66,3`) et `vvc_vvenc_faster` (`63,1` à `2721k`), et talonne `hevc_nvenc_10b` (`72,5`).

![Affrontement 4 générations 3000 kb/s irl_05_walk30 f11](studies/024-quatre-generations-codecs/crops/4gen_3000k_irl_05_walk30_f11.png)

---

## 12. Catalogue complet des hypothèses rejetées, pistes fermées et bugs de banc attrapés

La crédibilité de cette thèse repose autant sur ce qu'elle réfute que sur ce qu'elle confirme.

### 12.1 Hypothèses préenregistrées rejetées ou partielles

| Étude | Hypothèse | Mesure obtenue vs seuil préenregistré | Cause racine identifiée |
|---|---|---|---|
| `010` | `F` (remplace `D`) | NEG `-0,06` (tolérance `-0,05`), CPU `-6,3 %` | Seuil non déplacé après mesure ; sur-ajustement de `008` |
| `010` | `G` / `H` | `G` : NEG `+0,05` (seuil `+0,15`), SSIM `-0,28` ; `H` : `+0,10` (seuil `+0,30`) | Gains exploratoires sur 4 jeux non retrouvés sur 6 jeux neufs |
| `011` | `H2` (sans ASM : flux identique, RAM `+-2 %`) | Flux **différent**, RAM **`-2,5 %`** (`CSGO`) et **`-2,9 %`** (`WITCHER3`) | Écart d'arrondi flottant/ME probable (cause exacte non tranchée) |
| `012` | `P1` (droite threads décodeur AV1) | AV1 `dec8 = 110 Mio` vs `89 Mio` prédit (**`+23,9 %`**) | Plateau entre `dec2` (`87`) et `dec4` (`88`), cause non établie |
| `013` | `H1` (`D` préféré en aveugle) | `9 / 16` (`12` requis, hasard `40 %`) | Écart moyen `+1,5` NEG insuffisant à l'oeil sur extraits généralistes |
| `014` | `H2` (codecs FFmpeg `<= +5 %` CPU) | `+14,4 %` (`utvideo`) à **`+124,3 %`** (`ffv1`) | Codage entropique + `lowres[0..3]` non compressés (résolu par `016`) |
| `015` | `H4` (`1/1` durée `>= +100 %`) / `H5` (`4x1/1 >= +5 %`) | **`-4,2 %`** (effet opposé !) / **`+3,2 %`** | Loi d'amplification du `steal` (`59,1 -> 7,5 %`) ; plafond hôte à `74,6 %` |
| `017` | `H3` (`NOVA_DUP` v1 30 -> 60 i/s) | **`-0,32` à `-1,30` NEG**, `ka_c564` `+28,5 %` débit | Test en ordre d'affichage au lieu de L0 ordre de codage (corrigé en v4.2) |
| `018` | `H1` (`< 8000 kb/s` sur 2 s) / `H5` (`N=4` sur 2/2) | `8604k` (`NOVA-40`) vs `8932k` (`D_stock`) ; `WITCHER3` `SLIM3` `-27,8 %` / `+1,1 %` | Remplissage initial froid `vbv-init=0.9` ; `SLIM4` comble les 2 pts sur `WITCHER3` |
| `021` | `H1` (v5.0 bit-exact) / `H2` (`la=20 <= +3,5 %`) | `46/60` en v5.0 / **`+3,9 %`** (seuil `+3,5 %`) | Contraction FMA implicite GCC `-mavx512f` (100 % corrigé en v5.1) ; 0,4 pt à `la=20` |
| `022` | `H2` (`NOVA5-20` CPU `<= -12 %` sur `irl_05/06`) | `irl_05 -14,7 %`, **`irl_06 -3,9 %`** | `irl_06_street30` (`15,4 px/tr`) déclenche `ADAPTME` sur 267 trames |
| `023` | `H1` (fidélité `gt60`) / `H3` (partielle) / `H4` (`vidstab`) | Sources « 60 i/s » = `49,9-72,4 %` figées ; `minterpolate` `479 tr.` ; `vidstab` `L1=32,9..33,8` | Faux 60 i/s (30-en-60) ; déformation/rognage manifeste du chat fixe |
| `024` | `H1` (gain générationnel 3000k) / `H2` (temps réel) | `av1_svt_p8` `+0,69` NEG / `-7,67` S2 p5 vs `h264_nova5` ; `nova5` 1t `35-37 i/s` | Maturité VBV x264 + `DUP` v2 vs 1 passe ABR ; `threads=1` vise le multi-encodage |

### 12.2 Pistes exploratoires et techniques définitivement fermées

- **Baisser le CRF (`16` ou `15`)** : débit `+12 %` à `+24 %`, **SPS/PPS différents (`0/8` dans `006`, `0/10` dans `009`)**, pire 2 s `8433k`.
- **Préréglages `medium`, `slow`, `slower`** : meilleure note, mais coûtent plus de CPU **et** plus de mémoire.
- **NVENC pour la chaîne H.264 CPU** : presque pas de CPU, mais plus du triple de mémoire (`453 Mio` en HEVC 10b) et en-têtes SPS/PPS différents.
- **Décodage matériel GPU** : `496 Mio` privés au lieu de `175 Mio` (essai pilote).
- **`aq-strength` à `0,5` ou `0,6`** : favorise VMAF NEG mais dégrade SSIM (`-0,86` / `-0,54`) et CAMBI (`+0,039` / `+0,029`).
- **`chroma-me=0`** : `1,3 %` à `2,1 %` de CPU contre `-0,03` à `-0,04 dB` perdus en Cb et Cr.
- **`thread_queue_size` en entrée et `filter_buffered_frames`** : inexistant en entrée / sans effet mesurable.
- **Débruiteurs (`hqdn3d`, `atadenoise`) et `--nr 100..500`** : dégradent SSIMULACRA2 et XPSNR (`WITCHER3 hqdn3d` : `-1,28` S2 ; `RUST --nr 100` : `-1,24` S2, `-0,72 dB` XPSNR).
- **`qcomp` statique (`0,50` ou `0,75`)** : instable selon le contenu (`0,50` gagne `+0,54` S2 sur `WITCHER3` mais perd `-2,90` S2 sur `RUST` ; `0,75` fait l'inverse).
- **`AQ4_norm`, `TMASK` et `HIER` P-frame boost** : gains nuls à débit normalisé (`-0,06` à `+0,06` S2) ou surcoût CPU prohibitif (`+24 %` à `+59 %`).
- **`psy-trellis > 0` (`psy-rd=1.0,0.15`)** : modifie `i_chroma_qp_offset` dans le PPS (viole l'identité SPS/PPS). Seul `psy-rd=X,0.0` (ou mutation par tranche de `h->mb.i_psy_rd`) préserve le PPS.
- **Micro-stabilisation `vidstab` plein cadre sur streams avec chat fixe** : détruit/rogne la surimpression (`L1 = 32,90..33,76`) et gonfle le débit (`+106` à `+740 kb/s`).

### 12.3 Bugs de banc, de conteneur et de compilateur interceptés par nos témoins

| Moment / Étude | Symptôme intercepté | Cause racine | Garde / correctif durable |
|---|---|---|---|
| Pilote `001` | « Avant » annoncé à `701 Mo` | Supposait 36 threads x264 par défaut sur 24 cœurs ; x264 plafonne à `hauteur / 16 / 2 = 22` en 720p | Témoin recalculé depuis le code source (`003`) |
| `004` | `120` mesures rejetées d'un bloc | Bases de temps divergentes, FFmpeg ajoutait une image | Essai à blanc obligatoire sur 1 extrait avant chaque série |
| `004` | Copie sans perte à `39 dB` | Tag `bt709` présent sur un seul flux : conversion couleur cachée | Contrôle `check_score.py` lossless + `shift-1` |
| `006` | `12` erreurs + durées x5 à x10 | Production a effacé 2 fichiers sources et repris les cœurs | Copie locale des extraits avant préenregistrement |
| `011` | Quota GitHub privé épuisé (`1159 min`) | Compteur Actions retardé | Chiffrer le coût avant lancement |
| `011` | Fonctions `_asm` comptées en C | `remote.py` ignorait le suffixe `_asm` de CABAC | Reclassement explicite dans `show.py` (`0,9..1 pt`) |
| `017` (pré-tirage) | Deux sorties `-vf` asymétriques | `ffmpeg -vf ... out.y4m out.yuv` n'appliquait `-vf` qu'à la 1re sortie | `-filter_complex "...split[o1][o2]"` (commit `a1f25d1`) |
| `017` / `018` | Plafond NEG et `XPSNR = inf` | `vmaf_v0.6.1neg` plafonne à `97,68`, regex `[\d.]+` ratait `inf` | Calibration explicite (commit `0492c78`) |
| `018` (dev `QPADAPT`) | Mutation `psy-rd` sans effet | `h->mb.i_psy_rd` est mis en cache une seule fois dans `x264_encoder_open` | Sauvegarde/mise à jour/restauration par tranche |
| `018` (dev `SLIM3`) | Surcoût CPU `+8,8 %` | ~300 appels `mmap/munmap` par extrait | Réutilisation de `fenc->nova_packed.data` par capacité `cap` |
| `019` (1er tirage) | VMAF `23..40` sur les planches | Comparaison `.264` brut (`-r 60`) vs MKV | Alignement `.y4m` + `assert scores["D_stock"] > 75.0` |
| `019` (MP4 aveugles) | Saccades signalées dans le navigateur | Remux Annex-B `.264` avec `-fflags +genpts` écrasait `ctts` (`PTS == DTS`, `N/A`) | Mux natif `.mkv` par `x264-nova` puis `-c:v copy -movflags +faststart` + garde `bad_deltas = 0` |
| `019` (source) | `RUST.mkv` tronqué | Fichier local de `37` images (`0,6 s`) seulement | Documenté honnêtement (les 3 autres jeux font `480 tr.`) |
| `021` (v5.0) | `46/60` bit-exact (même avec `SLIM=0`) | `-mavx512f` global activait FMA sous GCC `-O3 -ffast-math` dans `ratecontrol.c` | `__attribute__((target(...)))` + `-ffp-contract=off` (v5.1) |
| `022` (témoin `shift-1`) | `SSIMULACRA2` décalé à `+1,21` | `irl_01_motion60` contient `3,1 %` de doublons source | Garde mise à jour : `s2 < 20,0 ET s2_p5 < 0,0` |
| `024` (pré-tirage) | SVT-AV1 v4.3.0 refusé (`rc=1`) | `:mbr=` refusé en mode ABR (`CRF only`) | Remplacé par `rc=1:tbr=...` vérifié à blanc |
| `024` (1re passe S2) | `SSIMULACRA2 = -842` sur `irl_05`/`06` | Bug double sortie FFmpeg laissant `*_ref.yuv` à 30 i/s | Recalcul exact des 28 flux depuis `*_ref.y4m` (`480 tr.`) + filtre corrigé |

---

## 13. État en production, menaces à la validité et questions ouvertes

### État déployé en production (au 20/12/2026)

- **Réglage `D` déployé à 15 h 16** : sur PC (24 processeurs logiques) avec 1 thread si `>= 7` autres encodages, 2 sinon, et 4 quand une chaîne passe sous 4 h de stock.
- **Attention, combinaison non mesurée sur la VM louée (4 vCPU)** : `D` y a été déployé **sans nombre de threads imposé** (`threads=auto`). Les études ne couvrent pas cette combinaison ; l'étude `015` montre que **`1/1` seul** y est strictement meilleur en durée (`-4,2 %`), CPU (`-13,3 %`) et RAM (`-27,5 %`).
- **`x264-nova` v5.1** et **`zscale`** ne sont pas encore intégrés dans le binaire FFmpeg de production (hors périmètre tant que la décision de déploiement n'est pas prise).

### Menaces à la validité

1. **Modèles perceptuels vs oeil humain** : la littérature (Amirpour et coll., QoMEX 2022 ; Kah et coll., SPIE 2021) situe le seuil visible entre `2` et `6` points de VMAF. Sur 1 observateur humain, `013` (`9/16`) et `019` (`15/18` incomplet sur `RUST` tronqué ; `3/6` et `1/4` hors `RUST`) ne démontrent pas de préférence visible en lecture 60 i/s pour les gains intra-H.264, tandis que `023` valide la fluidité `RIFE v4.6` à **`10/10`** (`p = 0,00098`). Une réplication multi-spectateurs (et une source `RUST` complète de 8 s pour `019`) reste nécessaire pour généraliser au-delà de `N = 1`.
2. **Largeur des corpus** : `8` vidéos (`006`), `10` jeux (`009`), `6` IRL (`020..024`). Une version principale de FFmpeg par machine.
3. **Littérature lue par extraits** (liste détaillée dans [THESE.md](THESE.md)) et non intégralement.
4. **Inconnues non résolues** : baisse du gain CPU de `D` à machine saturée (`12 % -> 3,5 %` dans `009`), différence de flux binaire sans assembleur (`011`), plateau mémoire du décodeur AV1 (`012`).

### Questions ouvertes, par priorité

1. **Réplication multi-spectateurs en aveugle** sur `023` (au-delà du `10/10` à `N = 1`) et reprise propre de `019` après remplacement de la source `RUST.mkv` tronquée (`0,6 s`) par un extrait complet de 8 s.
2. **Masquage intelligent des surimpressions chat défilantes** avant `RIFE v4.6` (pour éliminer la déformation capturée sur `partA_irl_02_walk60_odd_f191.png`).
3. **Vérification en flux live temps réel** de `rife-ncnn-vulkan` en mémoire (sans passage PNG disque) pour mesurer le vrai plafond i/s RTX 3070 Ti.
4. **Intégration de `x264-nova` v5.1 dans FFmpeg** (patch `libavcodec/libx264.c` dédié) et déploiement de `1/1` sur les VM louées.
5. **Test de `SLIM5` à l'échelle `N = 4` / `N = 8` encodages simultanés** sur Zen 5 et vérification sur Intel Sapphire Rapids / ARM Neoverse (serveur A1).
6. **Cause exacte** de la non-linéarité du décodeur AV1 (`012`) et de la divergence sans assembleur (`011`).

---

## 14. Guide complet de reproduction et référence technique

### 14.1 Compilation de `x264-nova` v5.1 et de `ssimu2-yuv`

Prérequis sous Linux ou WSL2 : `gcc` (compatible `__attribute__((target("avx512f,avx512bw,avx512vl")))`), `nasm >= 2.13`, `make`, un clone propre de `x264`, Rust (`cargo`) pour `ssimu2-yuv`, et `ffmpeg` avec `libvmaf`, `libzimg`, `xpsnr`.

```bash
# 1. Compiler x264-nova v5.1 (copie propre, patchs automatiques, -O3 -mavx2 -ffp-contract=off)
python3 nova/build_nova.py /chemin/vers/x264 /chemin/vers/x264-nova

# 2. Compiler la CLI Rust multi-thread SSIMULACRA2 (BT.709 / BT.1886, 8-bit 4:2:0)
cd tools/ssimu2-yuv && cargo build --release
# Usage : ./target/release/ssimu2-yuv <ref.yuv> <dist.yuv> <width> <height> [frame_step]
# Témoins attendus : copie identique = 100.0000 ; shift-1 sur cx_ZVFS = -32.0000
```

### 14.2 Référence des variables d'environnement `x264-nova`

Toutes les extensions sont **désactivées par défaut (`0`)** : sans variable positionnée, le binaire se comporte exactement comme `x264` d'origine.

| Variable | Valeurs | Rôle | Garantie sur le flux |
|---|---|---|---|
| `X264_NOVA_SLIM` | `0`, `1` (`P2_32`), `2` (`P2_16`), `3` (`P2_16`+LRU), `4` (`BP16`+LRU), `5` (`BP16-FOR` AVX-512+LRU) | Compactage SIMD sans perte des `fenc`, cache LRU `lowres[1..3]`, triangle supérieur `lowres_costs`, bornage VBV, réutilisation `cap` | **100 % bit-exact (`MD5 == stock`)** |
| `X264_NOVA_LR_SLOTS` | `4..32` | Taille de l'anneau LRU `lowres[1..3]` (défaut : `8` pour `la<=24`, `10` pour `la<=64`, `12` au-delà) | **100 % bit-exact** |
| `X264_NOVA_DUP` | `0`, `1` | Raccourci sur doublons exacts par empreinte AVX2 128 bits, gardé par présence de `t-1` dans `h->fref[0]` en ordre de codage | SPS/PPS identiques |
| `X264_NOVA_QPADAPT` | `0`, `1` | `deblock=-1:-1`, `psy-rd=0.5:0.0` (+ `h->mb.i_psy_rd`) quand `i_global_qp >= 25` | SPS/PPS identiques |
| `X264_NOVA_ADAPTME` | `0`, `1` (`hex/24`), `2` (`umh/24`) | Recherche de mouvement adaptative pilotée par `lowres_mvs` et `i_cost_est` sur forts mouvements IRL | SPS/PPS identiques |
| `X264_NOVA_VBVGUARD` | `0`, `1` | Garde VBV et saut de QP par type de tranche (`deblock`, `subme=8`/`7`, `trellis=2`, `mixed-ref`, `psy-rd` adouci) | SPS/PPS identiques |
| `X264_NOVA_STATS` | `0`, `1` | Imprime `lr_hits`, `lr_misses`, `slots`, `adaptme_hits`, `vbvguard_hits` sur `stderr` | sans effet |

### 14.3 Régénération des 10 figures et exécution des analyses

Toutes les figures de ce README sont recalculées intégralement à partir des fichiers `raw.jsonl` et `corpus_raw.jsonl` versionnés :

```bash
# Figures 1 à 6 (SLIM5, steal, Pareto IRL, corpus IRL, RIFE, 4 générations)
python tools/make_figures.py

# Figures 7 à 10 (anatomie RAM + ASM, courbes RD + p5, zscale + échelle N=1..4, heatmap 018)
python tools/make_figures_ext.py

# Lancer l'analyse statistique de n'importe quelle étude à partir des données brutes versionnées
python studies/011-langage/show.py
python studies/015-threads-instabox/analyse.py
python studies/016-slim-lookahead/analyse.py
python studies/017-zscale-et-doublons/analyse.py
python studies/018-nova-frontiere/analyse.py
python studies/021-avx512-slim/analyse.py
python studies/022-irl-adaptme-nova5/analyse.py
python studies/023-fluidite-rife-stabilisation/analyse.py
python studies/024-quatre-generations-codecs/analyse.py
```

### 14.4 Serveurs de tests en aveugle (ports `8843` et `8844`)

Les deux bancs en aveugle utilisent des MP4 encodés via le muxer natif `.mkv` de `x264-nova` puis copiés en `.mp4` (`-c:v copy -movflags +faststart`, `60,000 i/s`, `bad_deltas = 0`, `na_count = 0`), avec noms hexadécimaux et clé `key.json` hors de la page web :

```bash
# Étude 019 : comparaison ciblée p5 (18 essais : NOVA-60 vs prod_old / D_stock + 2 témoins CRF 34)
python studies/019-preuve-visuelle-p5/serve.py
# Ouvrir http://127.0.0.1:8843, puis analyser :
python studies/019-preuve-visuelle-p5/analyse.py

# Étude 023 : fluidité IRL (10 essais : dup_60 vs rife_60 vs stab_rife_60)
python studies/023-fluidite-rife-stabilisation/serve.py
# Ouvrir http://127.0.0.1:8844, puis analyser :
python studies/023-fluidite-rife-stabilisation/analyse.py
```

### 14.5 Structure du dépôt, sources, licence et citation

- [THESE.md](THESE.md) : thèse centrale, état de l'art lu par extraits, chapitres 1 à 18, menaces à la validité.
- [DOSSIER.md](DOSSIER.md) : synthèse autonome des résultats, pistes fermées et questions ouvertes.
- [PROTOCOLE.md](PROTOCOLE.md) : règles expérimentales appliquées à chaque étude.
- [JOURNAL.md](JOURNAL.md) : chronologie exhaustive des critiques, erreurs de banc, correctifs et découvertes.
- [nova/](nova/README.md) : code C/SIMD `nova.h` et script de build/patch `build_nova.py`.
- [tools/](tools/) : `make_figures.py`, `make_figures_ext.py` et CLI Rust [ssimu2-yuv](tools/ssimu2-yuv/README.md).
- `figures/` : les 10 figures matplotlib PNG haute résolution (`fig1` à `fig10`).
- `studies/001-*` à `studies/024-*` : plans `PREENREGISTREMENT.md`, scripts d'expérience et d'analyse, données brutes (`raw.jsonl`, `corpus_raw.jsonl`, `data/*.jsonl`), `crops/` et `RESULTATS.md`.
- `lab/` : runner partagé (`run.py`), analyseur (`analyse.py`) et orchestrateur VM (`vm.py`).
- **Sources vidéo** : les jeux publics (`CSGO`, `DOTA2`, `EuroTruckSimulator2`, `Fallout4`, `GTAV`, `Hearthstone`, `MINECRAFT`, `RUST`, `STARCRAFT`, `WITCHER3`) proviennent du jeu de données public Twitch publié par Xiph. Les extraits privés de production (`001`, `004..006`, `015`, `017`) et les archives IRL brutes (`020..024`) ne sont pas redistribués.
- **Licence et citation** : code source disponible sous licence [`MITNC-1.0`](LICENSE) (`MIT` hors Anthropic, jamais revendiqué comme open source standard) ; métadonnées bibliographiques dans [CITATION.cff](CITATION.cff).

Pour toute critique, réplication ou proposition de suite : [GitHub Discussions](https://github.com/kilworks/resource-lab/discussions) ou [Issue Peer Review](.github/ISSUE_TEMPLATE/peer-review.md).

# 020, branche IRL et fluidité : streams réels, cadence 60 i/s sans saccade et encodage adaptatif

Écrit le 21/12/2026 sur la branche dédiée `irl-fluidite` avant toute mesure sur le nouveau corpus IRL.

## Constat de départ

1. **Biais de corpus des études 009 à 019** : les études 009, 011, 018 et 019 s'appuient sur des jeux propres à 60 i/s natifs (corpus Twitch Xiph) et sur des extraits majoritairement fixes ou bureau. Elles ne couvrent pas les streams « IRL » réels : caméra tenue en main, marche, panoramiques amples, basse lumière / bruit ISO, source déjà compressée 4G/5G et cadence variable (VFR 24 à 30 i/s).
2. **Fluidité et saccades** : deux sources distinctes de saccades doivent être séparées et mesurées :
   - **Bug de conteneur / horodatage** (trouvé et corrigé sur le kit de l'étude 019 : un muxage `.264` brut avec `-fflags +genpts` écrasait les décalages `ctts` des images B, produisant des `N/A` et sauts temporels ; corrigé par sortie `.mkv` native de x264 puis remux `.mp4`).
   - **Saccades natives des sources 30 i/s et VFR** : le filtre `fps=60` duplique par plus proche voisin (`A, A, B, B` ou `A, A, A, B` sur VFR), créant un effet de judder visible sur les mouvements de caméra IRL.
3. **Limites du réglage D et de `NOVA` v4 sur l'IRL** : `me=dia` (recherche en losange rayon 1) suffit sur les mouvements locaux des jeux/bureaux, mais décroche sur les grands déplacements globaux de caméra portée, forçant des macroblocs intra coûteux qui saturent le tampon VBV de 6000 kb/s.

## Nouvelles métriques ajoutées au banc

En plus de VMAF NEG, SSIMULACRA2, XPSNR Y, CAMBI, CPU, MaxRSS et identité SPS/PPS :

- **Gigue de cadence (`J_rms`)** : écart-type des intervalles `pts[i+1] - pts[i]` en millisecondes (cible `0,00 ms` à 60,000 i/s constant, 0 trame `N/A`).
- **Taux de doublons effectifs** et **cohérence temporelle** (écart de mouvement inter-trame entre images paires et impaires pour quantifier le judder 30 -> 60 i/s).

## Axes expérimentaux de la branche `irl-fluidite`

1. **Corpus IRL (6 à 8 extraits réels de 10 s)** : marche extérieure jour, marche/ville nuit (bruit ISO), panoramique rapide, flux VFR 30 i/s avec pertes réseau, caméra portée intérieur.
2. **Volet A : fluidité temporelle (30 i/s et VFR -> 60 i/s)** :
   - `fps=60` (duplication actuelle, témoin) ;
   - `minterpolate` CPU (`mi_mode=mci:mc_mode=aobmc`, coût CPU mesuré) ;
   - **RIFE (flux optique GPU sur RTX 3070Ti, Vulkan `rife-ncnn-vulkan` / modèle v4.x)** avec détection de coupure de plan (`scd`) pour éviter les déformations de transition, suivi d'encodage `x264-nova` (SPS/PPS 100 % identiques).
3. **Volet B : encodage IRL dans `x264-nova` v5** :
   - **Recherche de mouvement adaptative (`X264_NOVA_ADAPTME=1`)** : `me=dia` sur les tranches calmes, bascule par tranche vers `me=hex` ou `me=umh` (`merange=24`) uniquement quand le coût inter/intra détecté en anticipation dépasse un seuil (SPS/PPS identiques).
   - **Micro-stabilisation en prétraitement** (`vidstab` léger 2 à 4 px) : vérifier si supprimer les micro-vibrations de marche améliore à la fois la fluidité perçue et la qualité sous contrainte VBV 6000 kb/s.
   - **Noyaux AVX-512 natifs** dans `nova/nova.h` (Ryzen 9 9900X3D Zen 5) pour abaisser le surcoût CPU de `SLIM4`.
4. **Volet C : mètre-étalon codec moderne (`SVT-AV1-PSY`)** : mesure de plafond à 6000 kb/s sur le même corpus IRL pour situer `x264-nova` face à l'AV1 moderne (hors contrainte RTMP H.264).

## Hypothèses (réfutables, seuils à figer avant la première mesure dès assemblage du corpus IRL)

- **H1 (Fluidité RIFE vs `fps=60`)** : sur les extraits IRL 30 i/s / VFR, l'interpolation par flux optique GPU (RIFE) réduit le judder mesuré et est préférée en test en aveugle (>= 75 % de choix) sans dépasser un temps de prétraitement compatible avec le temps réel (> 60 i/s sur RTX 3070Ti), à SPS/PPS identiques.
- **H2 (`ADAPTME` sur IRL)** : sur les extraits IRL à fort mouvement global, `X264_NOVA_ADAPTME=1` gagne >= +0,30 VMAF NEG p5 et >= +1,0 SSIMULACRA2 p5 contre `me=dia` fixe, avec un surcoût CPU <= +10 % sur les scènes calmes et SPS/PPS 100 % identiques.
- **H3 (AVX-512 `SLIM4`)** : sur Zen 5, la version AVX-512 de `BP16` réduit le surcoût CPU de `SLIM4` à <= +3,5 % (contre +6,7 % en SSE4.1) en restant 100 % identique au bit près.

Statut : charte et préenregistrement ouverts sur la branche `irl-fluidite` ; attente de sélection des extraits IRL réels avant verrouillage des scripts et lancement des mesures.

# Préenregistrement : Étude 029 (Anatomie mémoire et prototypage SLIM-AV1 sur SVT-AV1 v4.3.0)

Date : 2026-12-21
Branche : `scale-optimisation`
Cible : `SVT-AV1 v4.3.0` (`SvtAv1EncApp`, compilé en WSL2 depuis les sources officielles GitLab).

## Problème issu de l'étude 024

L'étude `024` a montré que `SVT-AV1 v4.3.0` dépasse largement les `60 i/s` à `preset=8` (`252 i/s`) et divise le banding nocturne `CAMBI` par 64 à `preset=6 + film-grain=8`, mais consomme **`709 à 859 Mio` de RAM** pour un seul flux 720p (`7,4x à 8,9x` les `95,7 Mio` de `x264-nova` v5.1). Ce mur mémoire bloque la densité multi-flux sur serveurs contraints (8 à 12 Go RAM).

## Protocole en deux parties

- **Partie A (Anatomie mémoire source-vers-RSS, style étude 003)** :
  - Compiler `SVT-AV1 v4.3.0` en WSL2 et profiler les allocations exactes (`EbPictureBufferDesc`, pools `input_picture`, `reference_picture`, `pa_reference_picture`, `lookahead`, buffers `enc_dec`, `lp=1..4`, `lad`) sur `irl_01_motion60` (720p60, `3000 kb/s`, 10-bit).
  - Quantifier chaque poste de mémoire en Mio et en % du `MaxRSS` total.
- **Partie B (Prototype `SLIM-AV1` dans le code C de `SVT-AV1 v4.3.0`)** :
  - Introduire un drapeau d'environnement `SVT_SLIM_MODE` (`0` par défaut = bit-exact amont) qui :
    1. (`SVT_SLIM_MODE=1`) réduit le sur-dimensionnement statique des pools de tampons et des files d'entrée/référence en 720p temps réel (sans toucher aux décisions d'encodage ni aux paramètres de débit : objectif **100 % bit-exact MD5**),
    2. (`SVT_SLIM_MODE=2`) ajoute un réglage serré de `lookahead_distance` + taille de pool adaptative + décompression/compression sans perte ou libération anticipée des tampons d'entrée inutilisés, évalué par la porte Tier 1 / Tier 2 sur les **6 extraits IRL réels** (`irl_01..06`, `480 trames`, `3000 kb/s`, `preset=8` et `preset=6`).

## Hypothèses chiffrées et critères de rejet

- **H1 (Anatomie explicative `>= 80 %` du `MaxRSS`)** : le modèle source-vers-RSS identifie au moins **`80 %`** des `~700-860 Mio` de `SVT-AV1 v4.3.0` en 720p60. Rejetée si plus de `20 %` restent inexpliqués.
- **H2 (`SLIM-AV1` Mode 1 bit-exact sans perte)** : `SVT_SLIM_MODE=1` produit **6/6 flux 100 % bit-exact MD5** face à `SVT-AV1 v4.3.0` stock à `preset=8`, réduit `MaxRSS` d'au moins **`25 %`** (`-175 Mio` ou plus), avec un surcoût CPU **`<= +5 %`**. Rejetée si une MD5 diverge ou si RAM/CPU sortent des bornes.
- **H3 (`SLIM-AV1` Mode 2 densité maximale Pareto-safe)** : `SVT_SLIM_MODE=2` réduit `MaxRSS` d'au moins **`45 %`** (sous `400 Mio` sur 6/6 extraits IRL) tout en passant les gardes perceptuels non-régression (`dNEG >= -0,25`, `dS2 >= -0,50`, `dS2_p5 >= -0,75`) et en restant **`>= 60 i/s`** temps réel à `preset=8`. Rejetée si la RAM reste `>= 400 Mio`, si la vitesse tombe sous `60 i/s` ou si la qualité sort des bornes.

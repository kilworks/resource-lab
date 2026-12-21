# 021, noyau AVX-512 Zen 5 et prédicteur hybride Frame-of-Reference (`SLIM5`) sur corpus IRL

Écrit le 21/12/2026 sur la branche `irl-fluidite` avant toute mesure de confirmation. Suite directe de l'étude 016 et du chapitre 18.

## Mécanisme (`SLIM5` = `BP16-FOR` AVX-512)

Dans l'étude 016, `SLIM4` (`BP16` SSE4.1, 9 largeurs 0..8 bits par blocs de 16 pixels) économisait `-36,6 %` à `-55,6 %` de RAM x264 au bit près, mais coûtait `+6,7 %` à `+8,6 %` de CPU à cause d'un `switch(b)` à 9 branches et d'opérations 128 bits, et laissait inutilisés les 7 codes `9..15` de l'en-tête 4 bits.

`X264_NOVA_SLIM=5` introduit dans `nova/nova.h` deux avancées complémentaires :

1. **Prédicteur hybride Frame-of-Reference (`FOR`) dans les 7 codes gratuits `9..15`** : pour chaque bloc de 16 pixels, l'encodeur compare le delta vertical zigzag (`predV`, variance `2 * sigma^2` sur du bruit) au décalage non signé par rapport au minimum du bloc (`vp - min(vp)`, variance `1 * sigma^2`, zéro dépendance horizontale). Sans ajouter un seul bit d'en-tête, `FOR` gagne fortement sur le grain nocturne IRL et les transitions horizontales.
2. **Exécution AVX-512 native sans branchement (`-mavx512f -mavx512bw -mavx512vl`)** : 4 blocs de 16 pixels (64 pixels) traités en parallèle dans les registres ZMM de Zen 5 (Ryzen 9 9900X3D), extraction des 7 plans de bits par `_mm512_movepi8_mask`, reconstruction fusionnée sans branchement (`vmovdqu8{k}{z}` + `vpaddb{k}` + `vpsubb{k}`), et entrées/sorties masquées `_mm_mask_storeu_epi8` / `_mm_maskz_loadu_epi8`.

## Protocole

Six extraits IRL réels du corpus 020 (`irl_01_motion60` à `irl_06_street30`), 5 s (300 images 720p60), réglage de base D (`veryfast`, `ref=3`, `subme=6`, `crf=17`, `maxrate=6000k`, `bufsize=12000k`, `keyint=120`, `no-scenecut`, `sync-lookahead=0`, `me=dia`, `trellis=1`, `aq-strength=0.8`, `threads=1`).

- **Matrice principale (3 répétitions par blocs tirés au sort)** : 6 extraits IRL x 3 profondeurs (`la = 20, 40, 60`) x 3 modes (`stock`, `SLIM4`, `SLIM5`) = 162 encodages.
- **Loi d'échelle `la=100` (1 répétition)** : 6 extraits x 3 modes = 18 encodages.
- Total : 180 encodages. Mesures : empreinte MD5 complète, temps CPU (`user + sys`), `MaxRSS`, taux de succès LRU.

## Hypothèses (réfutables)

- **H1 (Identité au bit près)** : 100 % des encodages `SLIM5` produisent une empreinte MD5 strictement identique à `stock` (60/60 flux `SLIM5`, zéro écart).
- **H2 (Gain de vitesse AVX-512 sur `SLIM4`)** : à `la=20`, `SLIM5` a un temps CPU strictement inférieur à `SLIM4` sur 6 extraits sur 6, et un surcoût CPU médian <= +3,5 % contre `stock`.
- **H3 (Gain de compression `FOR` sur `SLIM4`)** : à `la=60`, `SLIM5` consomme strictement moins de `MaxRSS` que `SLIM4` sur au moins 5/6 extraits (dont `irl_03_night60`), et réduit `MaxRSS` d'au moins 50 % en médiane contre `stock la=60`.
- **H4 (`la=40` sous le budget mémoire de D)** : `SLIM5` à `la=40` consomme strictement moins de `MaxRSS` que `stock` à `la=20` sur 6/6 extraits IRL.

**Décision fixée d'avance** : `SLIM5` remplace `SLIM3`/`SLIM4` comme moteur mémoire par défaut de `x264-nova` v5 si H1, H2, H3 et H4 tiennent.

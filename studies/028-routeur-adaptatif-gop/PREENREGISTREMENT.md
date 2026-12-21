# Préenregistrement : Étude 028 (Routeur adaptatif par GOP de 2 s : détection auto 30-en-60, scènes statiques et marche IRL)

Date : 2026-12-21
Branche : `scale-optimisation`
Outil : `tools/gop_router.py` (classifieur léger par GOP de 2 s, sans aucun nom ni règle codée en dur par chaîne).

## Problème

Les études `022` et `023` montrent que les flux IRL alternent constamment entre 3 régimes physiques très différents :
- **Scènes statiques ou quasi-fixes** (`irl_04_detail60`, flux optique `0,6 px/tr`) : `RIFE` et `ADAPTME` n'apportent rien mais coûtent du GPU et du CPU.
- **Mouvement natif 60 i/s véritable** (faible taux de doublons réels, flux élevé) : `RIFE` est inutile, seul `NOVA5-40` (`ADAPTME=1`) est utile.
- **Mouvement à 30 i/s natif ou faux 60 i/s (`30-en-60`)** (`irl_01`, `irl_02`, `irl_03`, `irl_05`, `irl_06`) : `RIFE v4.6 + hud_guard` apporte un gain massif (`10/10` aveugle).

Appliquer `RIFE` en permanence gaspille le GPU sur les moments statiques ; ne pas l'appliquer laisse saccader toute la marche IRL.

## Protocole

Construction d'un **montage IRL hétérogène continu de 48 s (`24` GOPs de `2,0 s`, `2880 trames`)** assemblant des segments réels issus des 6 extraits IRL anonymisés (`irl_04` statique, `irl_01` 30-en-60, `irl_05` 30 i/s, `irl_04` statique, `irl_02` 30-en-60 + chat défilant, `irl_03` nuit, `irl_06` 30 i/s, `irl_04` statique).

Pour chaque GOP de 2 s, le classifieur (`tools/gop_router.py`) mesure en basse résolution (`320x180`, `< 5 ms/GOP`) :
- `frozen_pct` : proportion de paires quasi-identiques (`mean_abs_diff < 0,8`),
- `motion_p90` : 90e centile du mouvement temporel sur les paires non figées.

Il route chaque GOP vers l'une des 3 voies, puis recolle le flux H.264 sans ré-encodage (`-c:v copy`) :
1. **`STATIC`** (`motion_p90 < 2,0`) : pas de RIFE, `NOVA5-40` (`ADAPTME=0`, `DUP=1`).
2. **`TRUE60`** (`frozen_pct < 35 %` et `motion_p90 >= 2,0`) : pas de RIFE, `NOVA5-40` (`ADAPTME=1`).
3. **`INTERP_RIFE`** (`frozen_pct >= 35 %` et `motion_p90 >= 2,0`, incluant les sources 30 i/s) : décimation 30 i/s -> `RIFE v4.6 + hud_guard` zéro-disque -> `NOVA5-40` (`ADAPTME=1`).

## Hypothèses chiffrées et critères de rejet

- **H1 (Exactitude de classification par GOP)** : le classifieur léger identifie correctement **`>= 90 %`** des 24 GOPs (distinction statique vs mouvement bas-fps) avec un temps d'analyse **`< 15 ms` par GOP de 2 s**. Rejetée si `< 90 %` ou `>= 15 ms/GOP`.
- **H2 (Économie de calcul GPU sans perte de fluidité)** : comparé à `RIFE partout`, le routeur adaptatif réduit le temps GPU `RIFE` d'au moins **`25 %`** sur le montage mixte (car tous les GOPs statiques court-circuitent RIFE), tout en conservant **`>= 95 %`** de la réduction de `flow_step_cv` sur les GOPs mobiles par rapport à `dup partout`. Rejetée si économie GPU `< 25 %` ou perte de fluidité `> 5 %`.
- **H3 (Raccord sans couture RTMP/MKV)** : le flux final recollé de 48 s (`2880 trames`) possède **1 seul profil `SPS:PPS` identique sur 24/24 GOPs**, **`bad_deltas == 0`** (`60,000 i/s` exacts), **`na_count == 0`** et décode sans aucune erreur `ffmpeg -v error`. Rejetée si la moindre divergence SPS/PPS ou erreur de décodage apparaît.

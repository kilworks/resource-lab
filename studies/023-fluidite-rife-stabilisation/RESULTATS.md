# 023, résultats : fluidité IRL (RIFE v4.6 GPU, `minterpolate`, micro-stabilisation) et découverte du « faux 60 i/s » IRL

Exécuté le 21/12/2026 sur 5 extraits IRL réels du corpus 020 (Partie A : `irl_01_motion60`, `irl_02_walk60`, `irl_03_night60` ; Partie B : `irl_05_walk30`, `irl_06_street30`, 8,000 s = 480 images 720p60 encodées par `x264-nova` v5.1 `NOVA5-40`). Données brutes : `raw.jsonl`. Planches 2x : `crops/`. Figure : `../../figures/fig5_fluidity_rife_groundtruth.png`.

## Découverte majeure : les streams IRL « 1080p60 » sont en réalité du 30 i/s encapsulé en 60 i/s

L'inspection de la référence `gt60` de la Partie A révèle la cause fondamentale de la saccade perçue sur les rediffusions IRL :
- `irl_01_motion60` (`1080p`, conteneur `58,8 i/s`) : **`49,9 %` d'images figées**, `flow_step_cv = 1,221`.
- `irl_02_walk60` (`1080p`, conteneur `58,8 i/s`) : **`50,1 %` d'images figées**, `flow_step_cv = 1,496`.
- `irl_03_night60` (`1080p`, conteneur `58,8 i/s`) : **`72,4 %` d'images figées**, `flow_step_cv = 1,784` (caméra nocturne descendue autour de 16-20 i/s réels).

Conséquence méthodologique capitale : sur ces flux IRL « faux 60 i/s », les trames impaires de la source `gt60` sont elles-mêmes des doublons d'une trame voisine (et non des instants intermédiaires capturés à `t + 16,67 ms`). Mesurer `PSNR` ou `VMAF NEG` contre `gt60` favorise mécaniquement la duplication (`dup_fps60`) et pénalise tout vrai interpolateur (`blend_50`, `minterpolate`, `rife_v46`), ce qui entraîne un **rejet honnête de H1** sur ce corpus tout en mettant au jour le vrai gisement de fluidité.

## Partie A : reconstruction 60 -> 30 -> 60 i/s après encodage `NOVA5-40`

| Extrait | Méthode | PSNR impair (dB) | VMAF NEG complet | SSIMULACRA2 | `sigma_t` | `flow_step_cv` | Images figées | Vitesse interp. | Débit | SPS/PPS | `bad_deltas` |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `irl_01_motion60` | `dup_fps60` | 31,62 | 61,37 | 28,74 | 39,376 | 1,245 | 50,3 % | 102,0 i/s | 6090 kb/s | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_01_motion60` | `blend_50` | 31,54 | 55,88 | 26,77 | 13,890 | 0,457 | 0,6 % | 174,4 i/s | 5738 kb/s | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_01_motion60` | `minterpolate` | 30,19 | 55,45 | 20,94 | 15,485 | 0,531 | 1,0 % | 11,8 i/s | 6559 kb/s | `fb6247a28071:b0bb218bdaca` | 0 (479 tr.) |
| `irl_01_motion60` | **`rife_v46`** | 30,00 | 55,39 | 19,73 | **13,859** | **0,534 (-57,1 %)** | **0,6 %** | **27,7 i/s** | 6585 kb/s | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_02_walk60` | `dup_fps60` | 31,97 | 74,72 | 33,46 | 32,508 | 1,511 | 50,3 % | 2580,6 i/s | 6546 kb/s | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_02_walk60` | `blend_50` | 28,20 | 65,13 | 19,02 | 17,364 | 0,591 | 0,6 % | 74,6 i/s | 6585 kb/s | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_02_walk60` | `minterpolate` | 26,13 | 63,78 | 8,49 | 17,893 | 0,803 | 1,9 % | 13,1 i/s | 6555 kb/s | `fb6247a28071:b0bb218bdaca` | 0 (479 tr.) |
| `irl_02_walk60` | **`rife_v46`** | 25,11 | 61,73 | 5,31 | 18,284 | **0,805 (-46,7 %)** | **0,6 %** | **21,4 i/s** | 6582 kb/s | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_03_night60` | `dup_fps60` | 47,30 | 92,72 | 83,72 | 1,431 | 1,860 | 73,7 % | 1179,4 i/s | 3352 kb/s | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_03_night60` | `blend_50` | 33,53 | 65,63 | 46,78 | 16,200 | 1,048 | 57,2 % | 79,6 i/s | 3404 kb/s | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_03_night60` | `minterpolate` | 32,00 | 65,55 | 42,06 | 16,869 | 1,051 | 55,3 % | 10,5 i/s | 3773 kb/s | `fb6247a28071:b0bb218bdaca` | 0 (479 tr.) |
| `irl_03_night60` | **`rife_v46`** | 31,62 | 65,28 | 40,79 | 15,571 | **1,037 (-44,2 %)** | **55,1 %** | **63,2 i/s** | 3759 kb/s | `fb6247a28071:b0bb218bdaca` | 0 |

Note : la vitesse `rife_v46` (21,4 à 63,2 i/s) inclut les écritures/lectures PNG sans perte sur disque via `rife-ncnn-vulkan` CLI ; le rapport sur `minterpolate` CPU est de `2,3x` en médiane (jusqu'à `6,0x` sur `irl_03_night60`).

## Partie B : streams IRL mobiles natifs 30 i/s (`dup_60` vs `rife_60` vs `stab_rife_60`)

| Extrait | Chaîne | `flow_step_cv` | Images figées | Accélération / à-coups `shake_hf_rms` | Diff. bande chat L1 | Débit `NOVA5-40` | QP moyen | SPS/PPS | `bad_deltas` |
|---|---|---|---|---|---|---|---|---|---|
| `irl_05_walk30` | `dup_60` | 1,163 | 50,3 % | 2,046 px | 0,00 | 5981 kb/s | 19,45 | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_05_walk30` | **`rife_60`** | **0,410 (-64,8 %)** | **1,5 %** | **0,333 px (-83,7 %)** | **1,81** (texte net) | 6386 kb/s | 21,29 | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_05_walk30` | `stab_rife_60` | 0,408 | 1,0 % | 0,357 px | **32,90 (chat rogné/décalé)** | 6492 kb/s | 21,58 | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_06_street30` | `dup_60` | 1,427 | 50,5 % | 8,347 px | 0,00 | 4656 kb/s | 18,76 | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_06_street30` | **`rife_60`** | **0,701 (-50,9 %)** | **1,0 %** | **0,580 px (-93,1 %)** | **1,53** (texte net) | 5776 kb/s | 19,70 | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_06_street30` | `stab_rife_60` | 0,706 | 1,0 % | 0,699 px | **33,76 (chat rogné/décalé)** | 6516 kb/s | 19,89 | `fb6247a28071:b0bb218bdaca` | 0 |

## Constats visuels directs (`crops/`)

1. **Mouvement de marche sans fantômes (`partA_irl_01_motion60_odd_f201.png`)** : `blend_50` crée une double exposition visible (deux chaussures superposées), `minterpolate` floute le contour, tandis que `RIFE v4.6` synthétise un objet unique et cohérent au point médian.
2. **Surimpression chat fixe intacte sous RIFE seul (`partB_irl_05_walk30_f121.png`, `partB_irl_06_street30_f121.png`)** : sous `rife_60`, le texte du chat superposé reste parfaitement net (`L1 = 1,53..1,81 / 255`) tout en supprimant 84 % à 93 % des à-coups d'accélération et 51 % à 65 % de la saccade.
3. **Mode de défaillance réel capturé sur chat qui défile (`partA_irl_02_walk60_odd_f191.png`)** : quand un message de chat saute brutalement d'une ligne pendant un mouvement de caméra, `RIFE v4.6` déforme temporairement le texte qui défile (un pipeline de production sur flux avec chat défilant devra masquer la zone HUD ou retomber sur copie sur changement brusque de texte).
4. **Rejet net de `vidstab` plein cadre sur flux avec surimpression (`partB_*`)** : `vidstabtransform` zoome et décale le chat fixe hors de l'écran (`L1 = 32,90..33,76`), ajoute +106 à +740 kb/s en forçant l'encodeur à réencoder un texte qui bouge, et n'améliore pas `shake_hf_rms` par rapport à `rife_60` seul.

## Verdicts sur les hypothèses préenregistrées

- **H1 (fidélité impaire 60 -> 30 -> 60 sur IRL)** : **REJETÉE** sur le corpus IRL car les 3 sources « 60 i/s » se sont révélées contenir 49,9 % à 72,4 % d'images déjà dupliquées à la source (`dup_fps60` bat donc mécaniquement les interpolateurs contre une référence elle-même dupliquée).
- **H2 (chute de la saccade `flow_step_cv <= -35 %` sur 5/5)** : **CONFIRMÉE** (`-57,1 %`, `-46,7 %`, `-44,2 %`, `-64,8 %`, `-50,9 %`, 5/5 extraits).
- **H3 (60,000 i/s exact + SPS/PPS uniques)** : **PARTIELLE** (SPS/PPS identiques sur **18/18** encodages `fb6247a28071:b0bb218bdaca` et `bad_deltas = 0` sur **18/18** ; seul `minterpolate` a produit 479 trames au lieu de 480, mettant `timing_ok` à `False` sur 3/18. Tous les 10 essais du kit aveugle `dup`/`rife`/`stab_rife` sont `480 trames`, `bad_deltas = 0`, `60,000 i/s` exacts).
- **H4 (micro-stabilisation `vidstab` + RIFE)** : **REJETÉE** (`shake_hf_rms` non amélioré contre `rife_60` seul qui avait déjà réduit les à-coups de `-83,7 %` à `-93,1 %`, et déformation/rognage manifeste de la bande chat confirmé visuellement).

## Séance de test en aveugle humaine (21/12/2026 : 10 / 10 = 100 %, `p = 0,00098`)

Séance complète enregistrée sur `http://127.0.0.1:8844` (10 essais aléatoires sur MP4 `60,000 i/s` vérifiés `bad_deltas = 0`, 1 spectateur ; `answers.jsonl` et `key.json` archivés dans ce dossier) :

- **`RIFE v4.6` GPU contre duplication `fps=60` (`dup_60` / `dup_fps60`)** : **`8 / 8` (100 %, `p = 1/256 = 0,39 %`)**, dont `4/4` sur les flux IRL mobiles natifs 30 i/s (`irl_05_walk30`, `irl_06_street30`) et `4/4` sur les flux IRL 30-en-60 (`irl_01_motion60`, `irl_02_walk60`, `irl_03_night60`).
- **`RIFE v4.6` seul contre `vidstab + RIFE`** : **`2 / 2` (100 %)**, confirmant en aveugle en `4,2` à `4,3 s` le rejet de `vidstab` plein cadre sur flux avec surimpression chat.
- **Contrôle de biais de côté** : l'essai 6 présentait `RIFE v4.6` à gauche (`1`) et `dup_fps60` à droite (`2`) ; le spectateur a choisi `1` (`RIFE v4.6`) en `4,3 s`.
- **Temps médian par décision** : **`5,75 s`** (plage `2,7` à `15,4 s`), médiane de **`1` bascule** : la supériorité de fluidité de `RIFE v4.6` est immédiatement évidente à l'oeil humain, en contraste net avec les écarts intra-H.264 des études 013 (`9/16`) et 019 (`4/8` / incomplète).

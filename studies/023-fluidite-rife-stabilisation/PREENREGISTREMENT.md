# 023, fluidité réelle sur corpus IRL : RIFE v4.6 GPU, `minterpolate`, micro-stabilisation et test en aveugle 60,000 i/s

Écrit le 21/12/2026 sur la branche `irl-fluidite` avant toute mesure de confirmation. Correspond au chapitre 18 de `THESE.md`.

## Problème mesuré (étude 020)

L'étude 020 a montré que les rediffusions IRL réelles souffrent de deux sources distinctes de saccade :
1. **Flux natifs 30 i/s réencodés à 60 i/s par duplication** (`irl_05_walk30`, `irl_06_street30`, cadence effective `30,3 i/s`, flux optique p90 de `13,2` à `15,4` pixels par image) : une image sur deux est un doublon figé, alternant saut brutal (`~14 px`) et arrêt (`0 px`), soit un coefficient de variation du pas optique proche de `1,0`.
2. **Gigue de capture et tremblement de marche à main levée** (`J_rms` jusqu'à `4,40 ms`, vibrations haute fréquence de caméra tenue à la main).

Par ailleurs, la vérification du kit 019 a révélé un piège de conteneur : remuxer un flux Annex-B `.264` avec `-fflags +genpts` impose `PTS == DTS` sans décalage B-frames (`ctts`), provoquant des saccades dans les navigateurs. Tout MP4 généré ici passe par le muxer natif `.mkv` de `x264-nova` puis copie de flux vers `.mp4` (`-movflags +faststart`), avec vérification systématique `ffprobe` (`bad_deltas = 0`, `na_count = 0`, cadence exacte `60,000 i/s`).

## Protocole en deux parties

### Partie A : vérité terrain objective par décimation 60 -> 30 -> 60 i/s (sans supposition)

Sur les 3 extraits IRL natifs ~60 i/s à fort mouvement (`irl_01_motion60`, `irl_02_walk60`, `irl_03_night60`), on extrait exactement 480 images (`8,000 s` à `60,000 i/s`, `zscale=1280:720:filter=lanczos`) comme **référence vérité terrain `gt60`**. On décime ensuite 1 image sur 2 (240 images paires = 30 i/s exact), puis on reconstruit 480 images à 60 i/s par 4 méthodes, chacune encodée ensuite par `x264-nova` v5 (`NOVA5-40`, CRF 17, VBV 6000/12000, `keyint=120`) :

1. `dup_fps60` : duplication d'image (`fps=60` proche voisin, comportement actuel en production).
2. `blend_50` : fondu linéaire 50/50 entre image `k` et `k+1` (témoin CPU peu coûteux).
3. `minterpolate` : interpolation de mouvement CPU FFmpeg (`mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1`).
4. `rife_v46` : interpolation neuronale par flux optique GPU (`rife-ncnn-vulkan`, modèle `rife-v4.6` sur RTX 3070 Ti).

**Témoins de mesure** :
- Alignement exact des images paires (0, 2, 4) entre entrée décimée et sortie interpolée (erreur L1 vérifiée < 2,0 sur 255).
- Comparaison contre la **vraie image impaire d'origine jamais vue par l'interpolateur** : PSNR impair, SSIMULACRA2 impair, VMAF NEG complet (480 images), SSIMULACRA2 complet, XPSNR Y, régularité du flux optique (`flow_step_cv`), vitesse (i/s temps réel), identité SPS/PPS après `NOVA5-40`.

### Partie B : streams IRL natifs 30 i/s (`irl_05_walk30`, `irl_06_street30`) + micro-stabilisation + kit en aveugle

Sur les 2 extraits IRL mobiles natifs 30 i/s (avec surimpression chat fixe, piège naturel pour le flux optique), on extrait 240 images uniques (8,0 s) puis on compare 3 chaînes complètes vers `NOVA5-40` (CRF 17, VBV 6000/12000) :

1. `dup_60` : `fps=60` (duplication) + `NOVA5-40`.
2. `rife_60` : `rife-v4.6` (GPU 2x) + `NOVA5-40`.
3. `stab_rife_60` : micro-stabilisation légère (`vidstabdetect=shakiness=5:accuracy=15` puis `vidstabtransform=smoothing=6:maxshift=12:zoom=0:optzoom=1:interpol=bicubic`) + `rife-v4.6` (GPU 2x) + `NOVA5-40`.

Mesures :
- Régularité temporelle (`flow_step_cv`, part de pas figés `< 0,25 px`).
- Énergie de tremblement caméra haute fréquence (`shake_hf_rms`, dérivée seconde de la translation globale par corrélation de phase).
- Débit livré (`kbps`) et QP moyen à CRF 17 identique (la stabilisation économise-t-elle des bits ?).
- **Intégrité des surimpressions fixes (chat)** : différence L1 sur la bande chat + recadrages agrandis 2x sauvegardés dans `crops/` pour inspection visuelle honnête (détecter toute déformation du texte par RIFE ou `vidstab`).
- **Kit de test en aveugle A/B** (`serve.py`, port `8844`, 10 essais aléatoires sur MP4 60,000 i/s vérifiés `bad_deltas = 0`) comparant `dup_60` vs `rife_60` et `rife_60` vs `stab_rife_60`.

## Hypothèses (réfutables)

- **H1 (supériorité objective de RIFE sur vérité terrain impaire)** : sur les 3 extraits 60 -> 30 -> 60 i/s, `rife_v46` dépasse `dup_fps60` d'au moins `+4,0 dB` en PSNR impair et d'au moins `+8,0 pts` en VMAF NEG complet sur 3/3, tout en dépassant `minterpolate` en vitesse d'au moins 5x et sans perte en PSNR impair.
- **H2 (disparition de la saccade mesurée)** : sur les 5 extraits (3 décimés + 2 natifs 30 i/s), `rife_v46` réduit le coefficient de variation du pas optique (`flow_step_cv`) d'au moins 35 % contre la duplication (`dup_fps60` / `dup_60`).
- **H3 (compatibilité diffusion 60,000 i/s + SPS/PPS)** : toutes les sorties encodées par `NOVA5-40` conservent des en-têtes SPS/PPS identiques octet pour octet à la référence `NOVA5-40` et exactement `bad_deltas = 0` à `60,000 i/s`.
- **H4 (compromis honnête micro-stabilisation + chat)** : `stab_rife_60` réduit l'énergie de tremblement haute fréquence (`shake_hf_rms`) d'au moins 25 % contre `rife_60`, mais tout artefact de recadrage ou de dérive de la surimpression chat fixe est mesuré et documenté sans masque (acceptation conditionnelle : validé seulement si les surimpressions restent nettes à l'inspection visuelle).

# Préenregistrement : Étude 027 (Intégration native x264-nova v5.2 dans FFmpeg, balayage vbv-init et encodage long-horizon 10 min)

Date : 2026-12-21
Branche : `scale-optimisation`
Cible : binaire autonome `ffmpeg-nova` compilé en WSL2 avec `libx264.a` (`x264-nova` v5.2) + `libzimg` (`zscale`) + décodeurs/muxeurs complets.

## Questions

1. **Balayage `vbv-init` (`0,60 ; 0,70 ; 0,80 ; 0,85 ; 0,90`)** : dans l'étude `018`, le pic glissant de 2 s dépassait `8000 kb/s` au démarrage froid (`vbv-init=0,9` par défaut, `8604k` sur `NOVA-40`, `8932k` sur `D_stock`). Quel seuil `vbv-init` ramène 100 % des fenêtres glissantes 2 s sous `8000 kb/s` sans dégrader `VMAF NEG` ni `SSIMULACRA2 p5` ?
2. **Intégration native FFmpeg + long-horizon (`10 min` = `36 000 trames` IRL réelles)** : sur une pièce continue de `10 min` (chaîne complète : décodage -> `zscale` -> `libx264-nova` v5.2 -> mux MKV), `ffmpeg-nova` (`zscale` + `NOVA5-40` + `vbv-init` retenu) confirme-t-il l'absence totale de fuite mémoire (dérive RSS sur 300 GOPs), la tenue VBV 2 s sur toute la durée, l'identité SPS/PPS octet par octet et le gain CPU/RAM contre `ffmpeg` standard (`scale` + `D_stock`) ?
3. **Mutualisation intra-processus (`1` décodeur -> `N` sorties)** : en encodant `N = 2` et `N = 4` flux dans un seul processus `ffmpeg-nova` contre `N` processus séparés, quel gain RAM supplémentaire obtient-on sur la chaîne complète (prolongement de `012`) ?

## Hypothèses chiffrées et critères de rejet

- **H1 (Suppression du pic froid VBV)** : un `vbv-init <= 0,75` ramène le pic glissant 2 s maximal sous **`8000 kb/s` sur 100 %** des extraits testés (6 IRL + `WITCHER3`) avec `dNEG >= -0,05` et `dS2_p5 >= -0,25` (porte Tier 2). Rejetée si le pic reste `>= 8000 kb/s` ou si la qualité régresse au-delà des bornes.
- **H2 (Stabilité long-horizon 10 min / 36 000 trames)** : sur `10 min` continues d'IRL réel, `ffmpeg-nova` (`zscale` + `NOVA5-40` + `vbv-init` optimal) maintient :
  - `MaxRSS` réduit d'au moins **`10 %`** face à `ffmpeg` stock (`D_stock` + `scale`),
  - dérive RSS entre `t = 2 min` et `t = 10 min` **`<= 5 Mio`** (zéro fuite mémoire dans `nova_packed` et le cache LRU `lowres[1..3]`),
  - `SPS:PPS` 100 % identique, `bad_deltas == 0`, et pic 2 s `< 8000 kb/s` sur les 300 GOPs.
- **H3 (Mutualisation `1` décodeur -> `N = 4` sorties dans `ffmpeg-nova`)** : la sortie multiple intra-processus (`split=4`) réduit la RAM totale d'au moins **`12 %`** par rapport à `4` processus `ffmpeg-nova` indépendants. Rejetée si `< 12 %`.

# Préenregistrement : Étude 026 (Pipeline RIFE temps réel zéro-disque et masque anti-déformation du chat défilant)

Date : 2026-12-21
Branche : `scale-optimisation`
Matériel : NVIDIA RTX 3070 Ti (8 Go VRAM, Vulkan) + Ryzen 9 9900X3D.

## Problème issu de l'étude 023

L'étude `023` a démontré en aveugle (`10/10`, `p = 0,00098`) que `RIFE v4.6` rend les flux IRL `30 i/s` et `30-en-60` immédiatement fluides (`flow_step_cv -44,2 % à -64,8 %`), mais a révélé deux verrous empêchant la mise en production temps réel :
1. **Goulot disque PNG** : `rife-ncnn-vulkan.exe` en CLI écrit et relit 480 fichiers PNG par extrait (~10 à 18 s d'E/S disque pour 8 s de vidéo).
2. **Mode de défaillance visuel sur chat défilant (`irl_02_walk60`, trame impaire `f191`)** : lorsqu'un message de chat saute verticalement dans la bande droite pendant un mouvement de caméra, le flux optique `RIFE v4.6` tord et dédouble temporairement les lettres.

## Solution testée

1. **Moteur RIFE en mémoire zéro-disque** : exécution directe de `rife-v4.6` via liaison Vulkan/NCNN en mémoire (`rife-ncnn-vulkan-python-tntwise`, sans aucun fichier PNG écrit sur disque) sur tableaux NumPy / RGB 720p, comparé à la CLI disque `rife-ncnn-vulkan.exe` et mesuré à `N = 1, 2, 3, 4` flux concurrents GPU.
2. **Masque automatique anti-déformation HUD/chat (`hud_guard`)** : sans position codée en dur pour un créateur, détection automatique par blocs `32x32` des régions à texte / surimpression à fort contraste (densité de contours Sobel élevée + saut temporel brutal de texte ou zone statique à haute fréquence entre `I_t` et `I_{t+1}`), avec repli doux (copie de `I_t` sur les blocs HUD qui sautent ou restent fixes) tandis que la scène IRL garde 100 % de l'interpolation `RIFE v4.6`.

## Hypothèses chiffrées et critères de rejet

- **H1 (Temps réel zéro-disque sur 1 flux 720p)** : le pipeline RIFE v4.6 en mémoire (décodage/RGB -> RIFE Vulkan -> sortie 60 i/s sans PNG disque) atteint **`>= 60,0 i/s` en sortie** (`>= 30` paires interpolées/s) sur RTX 3070 Ti, soit un gain de vitesse d'au moins **`2,0x`** face à la CLI PNG disque (`023`). Rejetée si `< 60,0 i/s` ou `< 2,0x`.
- **H2 (Passage à l'échelle multi-flux GPU `N = 1..4`)** : une seule RTX 3070 Ti soutient **`N >= 2` flux IRL 720p60 simultanés** (`débit total >= 120 i/s`) en restant sous `6,5 Go` de VRAM. Rejetée si le débit total à `N = 2` est `< 120 i/s` ou si VRAM dépasse `6,5 Go`.
- **H3 (Correction quantitative et visuelle du chat défilant `irl_02_walk60` `f191`)** : `RIFE + hud_guard` réduit l'erreur de distorsion `L1` sur la zone chat défilant (`x >= 960` sur `irl_02_walk60`) d'au moins **`35 %`** par rapport à `RIFE` nu, tout en conservant au moins **`90 %`** de la réduction de `flow_step_cv` sur la scène IRL (et en gardant le chat fixe de `irl_05_walk30` / `irl_06_street30` à `L1 <= 1,0`, meilleur que `RIFE` nu `1,53..1,81`). Rejetée si la réduction `L1` chat est `< 35 %` ou si la fluidité scène chute de plus de `10 %`.

## Témoins et preuves exigées

- Témoin visuel obligatoire : planche zoomée 2x sans interpolation côte à côte (`dup` | `RIFE v4.6 nu` | `RIFE v4.6 + hud_guard` | `carte masque`) sur `irl_02_walk60 f191` (le cas exact qui a échoué en `023`) ET `irl_05_walk30 f121`.
- Mesures VRAM et utilisation GPU via `nvidia-smi` pendant chaque tir `N = 1..4`.
- 2 répétitions minimum par condition, toutes les lignes brutes dans `raw.jsonl`.

# 019, résultats : preuve visuelle 2x (`p5`) et kit en aveugle prêt

Généré le 20/12/2026 à partir des flux de l'étude 018 (`make_visuals.py`, alignement image par image vérifié sur `.y4m`).

## Volet 1 : planches zoomées 2x (plus proche voisin, sans flou) sur les 5 % d'images les plus abîmées

| Jeu | Image (`frame`) | Recadrage `(x, y, w, h)` | `prod_old` (VMAF NEG) | `D_stock` (VMAF NEG) | `NOVA-60` (VMAF NEG) | Gain `NOVA-60` vs `D` / `prod_old` |
|---|---|---|---|---|---|---|
| `WITCHER3` | `#235` | `(80, 280, 240, 240)` | 71,53 | 82,52 | **85,67** | **+3,15 / +14,14** |
| `CSGO` | `#469` | `(120, 160, 240, 240)` | 84,85 | 89,86 | **95,10** | **+5,24 / +10,25** |

### `WITCHER3` (image #235, zoom 2x sans interpolation)

![WITCHER3 p5 zoom 2x](crops/WITCHER3_p5_zoom2x.png)

Constat visuel direct : `prod_old` efface les roseaux et les racines sombres en aplats boueux avec halos autour de « Game Saved » ; `D_stock` restaure le texte mais laisse les tiges et racines floutées ; `NOVA-60` restitue les arêtes verticales des roseaux et le grain sombre des racines à débit légèrement inférieur (-0,2 % vs `D_stock`).

### `CSGO` (image #469, zoom 2x sans interpolation)

![CSGO p5 zoom 2x](crops/CSGO_p5_zoom2x.png)

Constat visuel direct : `prod_old` lisse la maçonnerie du mur de pierre et l'herbe en bas à droite ; `D_stock` reste adouci sur les joints de pierre et les plis du pantalon ; `NOVA-60` (95,10 VMAF NEG, +5,24 au-dessus de D) se rapproche très nettement de la référence sans perte sur les joints du mur, l'herbe et le feuillage.

## Volet 2 : séance en aveugle humaine (21/12/2026, incomplète et non concluante)

- Réponses enregistrées : **15 sur 18** (`answers.jsonl`, `key.json` archivés dans ce dossier). Séance interrompue volontairement par le spectateur après 4 essais `RUST` consécutifs (essais 11 à 14) tronqués à `37 images` (`0,6 s`) à cause d'un extrait `RUST.mkv` tronqué dans la source locale, rendant ces comparaisons inutilisables.
- **Témoin CRF 34 vu (essai 3, `CSGO`)** : bien jugé (`1/1`, `D_stock` choisi en `3,1 s`).
- **Résultats sur les 10 essais complets 8 s hors `RUST`** (`WITCHER3`, `CSGO`, `DOTA2`) :
  - `NOVA-60` contre `prod_old` : **`3/6`** (`CSGO` `2/2`, `DOTA2` `1/2`, `WITCHER3` `0/2`).
  - `NOVA-60` contre `D_stock` : **`1/4`** (`CSGO` `1/2`, `DOTA2` `0/1`, `WITCHER3` `0/1`).
- **Total brut avec les 4 essais `RUST` tronqués (0,6 s)** : `4/8` contre `prod_old`, `2/6` contre `D_stock`.
- **Verdicts H1 et H2** : **séance incomplète (invalidée par la troncature `RUST.mkv`) et non concluante** (`4/8` et `2/6`, pas de préférence démontrée en mouvement malgré des gains visibles sur arrêts sur image zoomés 2x). Cela recoupe l'étude 013 (`9/16`) : le gain solide de `x264-nova` reste la réduction CPU/RAM + meilleure réserve de métriques `p5`, contrairement au gain de fluidité temporelle (`RIFE v4.6`, étude 023 : **`10/10` en aveugle**).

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

## Volet 2 : test en aveugle ciblé (en attente de séance humaine)

- Kit généré et vérifié dans `D:\resource-lab-tmp\019` : 18 essais tirés au sort (8 `NOVA-60` vs `prod_old`, 8 `NOVA-60` vs `D_stock`, 2 témoins CRF 34), 14 MP4 codés en empreintes hexadécimales, clé `key.json` hors de la page web, auto-test `analyse.py` validé.
- Lancement par kil : `python studies/019-preuve-visuelle-p5/serve.py` puis ouvrir `http://127.0.0.1:8843`, puis `python studies/019-preuve-visuelle-p5/analyse.py` une fois les 18 réponses enregistrées.
- **Verdicts H1 et H2** : en attente des réponses humaines (non tranchés tant que la séance en aveugle n'est pas jouée).

# 019, preuve visuelle et test en aveugle ciblé sur les 5 % d'images les plus abîmées (`p5`)

Écrit le 20/12/2026 avant toute génération de planches et avant toute réponse humaine. Répond directement à la question ouverte n° 1 de `DOSSIER.md`.

## Pourquoi un second test en aveugle

L'étude 013 n'a pas démontré de préférence visuelle pour D contre l'ancien réglage (9 choix sur 16) sur des extraits généralistes où l'écart moyen (+1,5 point VMAF NEG) reste sous le seuil de visibilité de la littérature (2 à 6 points). En revanche, sur les 5 % d'images les plus contraintes par le tampon VBV (`p5`), `NOVA-60` dépasse l'ancien réglage de plus de 8 à 12 points en SSIMULACRA2 p5 et dépasse D de plus de 3,5 à 5,5 points.

## Protocole en deux volets

1. **Preuve visuelle reproductible (planches 2x sans interpolation)** : pour les jeux contraints VBV (`WITCHER3`, `CSGO`), le script `make_visuals.py` repère automatiquement les images correspondant au 5e centile le plus bas de D, extrait un recadrage 320x320 centré sur la zone d'erreur maximale (MSE locale) agrandi 2x au plus proche voisin (640x640 sans flou), et assemble côte à côte `Référence | prod_old | D_stock | NOVA-60` avec les scores image par image inscrits en légende.
2. **Test en aveugle ciblé (18 comparaisons, 2 témoins)** : quatre jeux (`WITCHER3`, `CSGO`, `DOTA2`, `RUST`), 8 s chacun :
   - 8 comparaisons `NOVA-60` contre `prod_old` (chaque jeu vu 2 fois, côtés inversés) ;
   - 8 comparaisons `NOVA-60` contre `D_stock` (chaque jeu vu 2 fois, côtés inversés) ;
   - 2 témoins dégradés (CRF 34 contre `D_stock`) pour valider l'attention de la séance.
   Ordre tiré au sort, noms codés en empreintes hexadécimales, clé `key.json` hors de la page web (`D:\resource-lab-tmp\019`), entourage gris neutre `#5c5c5c`, sans son, bascule par barre d'espace (`python serve.py` -> `http://127.0.0.1:8843`).

## Hypothèses (réfutables)

- **Validité** : 2 témoins sur 2 correctement jugés ; sinon la séance ne compte pas.
- **H1 (`NOVA-60` contre `prod_old`)** : `NOVA-60` est choisi au moins 7 fois sur 8 (probabilité par hasard : 3,5 %).
- **H2 (`NOVA-60` contre `D_stock`)** : `NOVA-60` est choisi au moins 7 fois sur 8 (probabilité par hasard : 3,5 %).

Limites : le test en aveugle attend le jugement de kil (ou de plusieurs spectateurs) après la fin de l'étude 018 ; seules les planches visuelles `crops/` et la validation automatique du serveur/clé sont produites de manière autonome.

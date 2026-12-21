# Préenregistrement : Étude 030 (Banc public d'évaluation humaine N >= 30 et correctif RUST 8 s)

Date : 2026-12-21
Branche : `scale-optimisation`
Livrable : site statique autonome `docs/blind-test/` (prêt pour GitHub Pages, zéro serveur requis) + script d'agrégation statistique `studies/030-banc-aveugle-public-et-rust8s/aggregate.py`.

## Objectifs

1. **Corriger le défaut `RUST.mkv` (`0,6 s`) de l'étude `019`** : vérifier les sources locales et publiques Xiph pour disposer de `4` jeux complets à `8,000 s` (`480 trames`, `bad_deltas = 0`, `na_count = 0`) ; si la source `RUST` locale ne fait que 37 trames et ne peut être récupérée complète, la remplacer explicitement par un autre jeu Xiph 8 s complet (`GTAV` ou `MINECRAFT`) en documentant le remplacement.
2. **Déployer un banc en aveugle public multi-pistes (`docs/blind-test/`)** permettant à `N >= 30` évaluateurs externes (GitHub Discussions / communauté) de tester en aveugle trois questions clés :
   - **Piste A (Fluidité IRL + masque chat)** : `dup_60` vs `RIFE v4.6 nu` vs `RIFE v4.6 + hud_guard` (études `023` et `026`).
   - **Piste B (4 générations à `3000 kb/s` sur IRL)** : `h264_nova5` vs `av1_svt_p6_fg` vs `hevc_nvenc_10b` sur scène nocturne et marche (étude `024`).
   - **Piste C (Netteté jeux `p5` 8 s complets)** : `prod_old` vs `D_stock` vs `NOVA-60` (étude `019` corrigée, 0 extrait tronqué).
3. **Intégrité statistique et vérification navigateur** :
   - Chaque piste embarque des **témoins d'attention `CRF 34`** (toute séance qui échoue aux témoins est filtrée automatiquement par `aggregate.py`),
   - Randomisation des côtés A/B et de l'ordre des essais par session, clés séparées,
   - Export JSON téléchargeable + résumé copiable pour soumission sur GitHub Discussions,
   - Vérification de bout en bout dans un vrai navigateur (Playwright) : chargement de chaque piste, lecture vidéo sans erreur console, enregistrement des réponses, export JSON valide et analyse par `aggregate.py` (test positif + test négatif de rejet d'une séance aléatoire qui rate le témoin `CRF 34`).

## Critères de validation

- **V1** : 100 % des extraits vidéo du banc public vérifiés `60,000 i/s`, `bad_deltas = 0`, `na_count = 0`, durée homogène (aucun clip tronqué `< 4 s`), poids total compatible GitHub (`< 35 Mio`).
- **V2** : `aggregate.py` calcule test binomial exact, IC 95 % Wilson, taux de réussite des témoins `CRF 34` et rejette automatiquement les séances invalides (prouvé par test témoin négatif).
- **V3** : vérification réelle Playwright (zéro erreur console, clic sur les boutons A/B, export JSON vérifié).

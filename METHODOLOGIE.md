# Méthodologie d'optimisation sans perte et d'amélioration continue

Ce document définit le processus opératoire et automatique appliqué dans `resource-lab` pour toute nouvelle optimisation (encodeur, SIMD, prétraitement, pipeline GPU ou changement de génération de codec) sans jamais régresser en qualité, en conformité de flux ni en empreinte système. Il complète [PROTOCOLE.md](PROTOCOLE.md) par des portes de non-régression exécutables ([tools/opt_gate.py](tools/opt_gate.py)) et un cliquet de référence versionné ([baselines/gate_baseline.json](baselines/gate_baseline.json)).

## 1. Hiérarchie des 4 niveaux d'invariants (Tiers 0 à 3)

Toute modification candidate est classée dans un niveau exact avant sa première mesure :

| Niveau | Périmètre | Invariant strict non négociable | Garde ressource / latence |
|---|---|---|---|
| **Tier 0 : Instruments** | Mesureurs (`vmaf`, `ssimu2-yuv`, `xpsnr`, `ffprobe`) | Témoin identité (`S2 == 100,0`, `NEG >= 97,6`) ET témoin décalé `shift-1` (`S2 < 20,0` et `S2_p5 < 0,0`) | Exécuté avant toute campagne ; échec = arrêt immédiat |
| **Tier 1 : Bit-exact sans perte** | Compactage mémoire, SIMD, caches LRU, ordonnanceur interne (`SLIM1..5`, `SLIM-NEON`, `SLIM-AV1`) | **`MD5(flux_candidat) == MD5(flux_stock)` sur 100 % des extraits et profondeurs `la`** | `MaxRSS <= ratio_cible * stock` et `CPU <= plafond_cible * stock` |
| **Tier 2 : Non-régression Pareto à SPS/PPS identiques** | Contrôle de débit, raccourcis par tranche, filtres (`DUP` v2, `QPADAPT`, `ADAPTME`, `VBVGUARD`, `zscale`, `vbv-init`) | **Empreinte `SPS:PPS` identique 100 %** + cadence exacte (`bad_deltas == 0`, `na_count == 0`) + non-régression multi-métriques (`dNEG >= -0,05`, `dS2 >= -0,10`, `dS2_p5 >= -0,25`, `dXPSNR >= -0,05 dB`, `dCAMBI <= +0,10`) | `max_2s_kbps <= baseline + 50`, `MaxRSS <= budget`, gain mesuré sur l'axe visé |
| **Tier 3 : Rupture pipeline ou génération** | Interpolation temporelle GPU (`RIFE`), masquage HUD, routeur GOP, nouveau codec (`HEVC`, `AV1`, `VVC`) | Fluidité mesurée (`flow_step_cv`, à-coups p95), intégrité HUD (`L1_hud <= 3,0`), débit temps réel (`>= 60 i/s` live), **preuve humaine en aveugle (`p < 0,05` + témoins `CRF 34`)** | VRAM / RAM / watts mesurés à `N` flux concurrents |

Règle anti-Goodhart : **aucune optimisation Tier 2 n'est acceptée sur une seule métrique**. L'étude `008` a démontré qu'un réglage (`aq=0.5`) peut monter `VMAF NEG` tout en dégradant `SSIM` et `CAMBI`. Les 5 métriques (dont le pire 5 % `S2_p5`) doivent passer ensemble.

## 2. Boucle d'amélioration continue en 6 étapes (cliquet sans perte)

```text
[1. Profiler] -> [2. Préenregistrer] -> [3. Isoler] -> [4. Porte auto] -> [5. Visuel & N-flux] -> [6. Cliquet ou Archive]
      ^                                                                                                     |
      +--------------------------- si PASS : nouvelle baseline ; si FAIL : JOURNAL.md ----------------------+
```

1. **Profiler le vrai goulot (jamais d'hypothèse gratuite)** : décomposer la RAM, le CPU ou la VRAM à partir du code source et d'un profil mesuré (exemples : modèle source-vers-RAM `003`, part ASM `011`, anatomie `SVT-AV1` `029`).
2. **Préenregistrer avant confirmation** : écrire `studies/<NNN>-<nom>/PREENREGISTREMENT.md` avec hypothèses numérotées, seuils de rejet fixes et témoins, puis commiter avant la série de confirmation.
3. **Implémentation minimale derrière drapeau désactivé par défaut** : toute extension (`X264_NOVA_*`, `SVT_SLIM_*`) vaut `0` par défaut, garantissant un repli instantané bit-exact vers le code amont. Isoler les ISA récentes (`__attribute__((target(...)))`) et désactiver la contraction FMA implicite (`-ffp-contract=off`) pour préserver le déterminisme binaire.
4. **Porte automatique `tools/opt_gate.py` avec témoin négatif** :
   - Exécuter `python tools/opt_gate.py --self-test` pour prouver que la porte vire au ROUGE sur une régression injectée (bit-flip MD5 ou chute `S2_p5`).
   - Exécuter la porte sur le candidat (`--tier 1` ou `--tier 2`). Un échec bloque l'intégration.
5. **Audit visuel 2x et passage à l'échelle `N` flux** : inspecter les recadrages 2x sans interpolation sur les trames `p5` et les zones HUD/chat (aucune métrique globale n'avait détecté la torsion du chat défilant sur `irl_02_walk60 f191` dans `023`), puis mesurer le passage à l'échelle (`N = 1..24` ou multi-flux GPU) pour révéler les murs L3, RAM ou `steal`.
6. **Cliquet de référence (ratchet) ou archivage intégral** :
   - Si **PASS** : commiter code + `raw.jsonl` + `RESULTATS.md`, et remonter le plancher dans [baselines/gate_baseline.json](baselines/gate_baseline.json) pour que les optimisations suivantes ne puissent jamais revenir en arrière.
   - Si **FAIL** : conserver `raw.jsonl`, expliquer la cause racine dans [JOURNAL.md](JOURNAL.md) et garder l'extension à `0` (ou la rejeter). Un échec documenté empêche toute équipe future de brûler du temps sur la même impasse.

## 3. Commandes de référence

```bash
# 1. Prouver que la porte détecte une vraie régression (contrôles positif + négatifs)
python tools/opt_gate.py --self-test

# 2. Valider un candidat Tier 1 (100 % bit-exact MD5 + RAM/CPU) sur x264-nova
python tools/opt_gate.py --tier 1 --env "X264_NOVA_SLIM=5" --la 20 --max-rss-ratio 0.68 --max-cpu-ratio 1.06

# 3. Valider un candidat Tier 2 à partir d'un fichier de résultats mesurés (raw.jsonl)
python tools/opt_gate.py --tier 2 --candidate-json studies/022-irl-adaptme-nova5/raw.jsonl --cfg NOVA5-40 --ref-cfg D_stock
```

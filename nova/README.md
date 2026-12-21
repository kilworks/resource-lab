# x264-nova

Extensions architecturales expérimentales pour `x264` développées dans le cadre de la thèse `resource-lab` (études 016, 017, 018 et 019). Toutes les options sont désactivées par défaut (comportement identique au bit près à x264 standard) et s'activent par variables d'environnement sans changer les en-têtes SPS/PPS H.264.

## Fichiers

- `nova.h` : codecs SIMD sans perte par différence verticale (`P2_32` AVX2, `P2_16` SSE4.1, `BP16` 9 largeurs 0..8 bits, `BP16-FOR` Zen 5 AVX-512 4x16 px avec Frame-of-Reference isolé par `__attribute__((target("avx512f,avx512bw,avx512vl")))`) et empreinte de contenu AVX2 128 bits.
- `build_nova.py` : applique les patchs sur une copie propre du dépôt `x264` (`/home/kil/x264-lab/x264` -> `/home/kil/x264-lab/x264-nova`) et compile en statique avec `-O3 -mavx2 -ffp-contract=off` (évitant la contraction FMA implicite de `-mavx512f` global dans `ratecontrol.c`, 100 % bit-exact v5.1) et NASM 2.16.03.

## Variables d'environnement

| Variable | Valeurs | Effet | Identité flux |
|---|---|---|---|
| `X264_NOVA_SLIM` | `1` (`P2_32`), `2` (`P2_16`), `3` (`P2_16` + LRU), `4` (`BP16` 9 largeurs + LRU), `5` (`BP16-FOR` AVX-512 hybride delta vertical + Frame-of-Reference + LRU) | Compactage SIMD sans perte des `fenc` en attente + cache LRU `lowres[1..3]` + bornage VBV + triangle supérieur `lowres_costs` + réutilisation tampons | 100 % identique au bit près (`md5 == stock`) |
| `X264_NOVA_LR_SLOTS` | `4..32` | Emplacements du cache LRU `lowres[1..3]` (défaut : 8 pour `la<=24`, 10 pour `la<=64`, 12 au-delà) | 100 % identique au bit près |
| `X264_NOVA_DUP` | `1` | Chemin rapide par tranche sur doublons exacts (30 -> 60 i/s) lorsque `t-1` est présent dans `h->fref[0]` en ordre de codage | SPS/PPS identiques |
| `X264_NOVA_QPADAPT` | `1` | `deblock=-1:-1` et `psy-rd=0.5:0.0` (avec mise à jour `h->mb.i_psy_rd`) sur les tranches contraintes VBV (`i_global_qp >= 25`) | SPS/PPS identiques |
| `X264_NOVA_ADAPTME` | `1` (`hex/24`), `2` (`umh/24`) | Recherche de mouvement adaptative par tranche pilotée par `lowres_mvs` et `i_cost_est` sur les forts mouvements globaux IRL | SPS/PPS identiques |
| `X264_NOVA_VBVGUARD` | `1` | Garde VBV et saut de QP par type de tranche (`deblock` adapté + boost RD sur références + `psy-rd` adouci) | SPS/PPS identiques |
| `X264_NOVA_STATS` | `1` | Affiche `lr_hits`, `lr_misses`, `slots`, `adaptme_hits`, `vbvguard_hits` sur `stderr` | sans effet |

## Compilation (WSL2)

```bash
python3 /mnt/d/projects/resource-lab/nova/build_nova.py
```

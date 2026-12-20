# x264-nova

Extensions architecturales expérimentales pour `x264` développées dans le cadre de la thèse `resource-lab` (études 016, 017, 018 et 019). Toutes les options sont désactivées par défaut (comportement identique au bit près à x264 standard) et s'activent par variables d'environnement sans changer les en-têtes SPS/PPS H.264.

## Fichiers

- `nova.h` : codecs SIMD sans perte par différence verticale (`P2_32` AVX2, `P2_16` SSE4.1, `BP16` 9 largeurs 0..8 bits) et empreinte de contenu AVX2 128 bits.
- `build_nova.py` : applique les patchs sur une copie propre du dépôt `x264` (`/home/kil/x264-lab/x264` -> `/home/kil/x264-lab/x264-nova`) et compile en statique avec `-O3 -mavx2` et NASM 2.16.03.

## Variables d'environnement

| Variable | Valeurs | Effet | Identité flux |
|---|---|---|---|
| `X264_NOVA_SLIM` | `1` (`P2_32`), `2` (`P2_16`), `3` (`P2_16` + LRU `lowres[1..3]`), `4` (`BP16` 9 largeurs + LRU `lowres[1..3]`) | Compactage SIMD sans perte des `fenc` en attente + cache LRU des plans réduits demi-pixellaires + bornage VBV du tampon de sortie + triangle supérieur `lowres_costs` + réutilisation des tampons | 100 % identique au bit près (`md5 == stock`) |
| `X264_NOVA_LR_SLOTS` | `4..32` | Nombre d'emplacements du cache LRU `lowres[1..3]` (défaut : 8 pour `la<=24`, 10 pour `la<=64`, 12 au-delà) | 100 % identique au bit près |
| `X264_NOVA_DUP` | `1` | Chemin rapide par tranche sur images P/B non clés exactement dupliquées (sources 30 -> 60 i/s) lorsque la référence `t-1` est présente dans `h->fref[0]` en ordre de codage | SPS/PPS identiques |
| `X264_NOVA_QPADAPT` | `1` | `deblock=-1:-1` et `psy-rd=0.5:0.0` (avec mise à jour `h->mb.i_psy_rd`) uniquement sur les tranches contraintes VBV (`i_global_qp >= 25`) | SPS/PPS identiques |
| `X264_NOVA_STATS` | `1` | Affiche `lr_hits`, `lr_misses` et `slots` sur `stderr` à la fermeture | sans effet |

## Compilation (WSL2)

```bash
python3 /mnt/d/projects/resource-lab/nova/build_nova.py
```

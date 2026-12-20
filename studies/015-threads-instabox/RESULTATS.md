# 015, résultats : loi d'amplification du `steal` hyperviseur sur la VM louée (InstaBox)

Mesuré le 20/12/2026 sur `ibx-w5` (4 vCPU, 8 Go) après préenregistrement (commit `103e948`). 88 mesures complètes sans erreur : 72 encodages seuls (4 extraits réels x 6 conditions x 3 répétitions par blocs tirés au sort) et 16 essais machine (2 extraits x 4 modes x 2 répétitions).

## Partie 1 : un encodage seul (médianes sur 4 extraits contre `auto/auto`)

| Condition (décodeur / x264) | Durée murale | CPU | Mémoire (MaxRSS) | `steal` hyperviseur | `dNEG` (min..max) |
|---|---|---|---|---|---|
| `auto/auto` (prod actuelle) | +0,0 % | +0,0 % | +0,0 % | 59,1 % | +0,000..+0,000 |
| `1/auto` | -1,8 % | -1,5 % | -9,2 % | 59,1 % | +0,000..+0,000 |
| `1/4` | -0,8 % | -3,4 % | -15,9 % | 40,2 % | -0,004..+0,000 |
| `1/3` | +0,9 % | -3,6 % | -19,6 % | 35,0 % | -0,003..+0,000 |
| `1/2` | -1,1 % | -7,4 % | -23,7 % | 25,9 % | -0,003..-0,001 |
| **`1/1`** | **-4,2 %** | **-13,3 %** | **-27,5 %** | **7,5 %** | **-0,004..-0,001** |

### Détail par extrait (`1/1` contre `auto/auto`)

| Extrait | `auto/auto` (durée / CPU / RAM / `steal`) | `1/1` (durée / CPU / RAM / `steal`) | `dNEG` |
|---|---|---|---|
| `cx_ZVFS` | 34,10 s / 36,45 s / 315,6 Mio / 60,2 % | 32,63 s (-4,3 %) / 32,29 s (-11,4 %) / 222,8 Mio (-29,4 %) / 9,8 % | -0,003 |
| `ka_DVcc` | 29,70 s / 32,68 s / 269,4 Mio / 58,1 % | 28,57 s (-3,8 %) / 27,97 s (-14,4 %) / 198,3 Mio (-26,4 %) / 3,7 % | -0,004 |
| `na_Ns5v` | 36,17 s / 39,68 s / 301,8 Mio / 59,7 % | 34,72 s (-4,0 %) / 34,18 s (-13,9 %) / 215,8 Mio (-28,5 %) / 5,2 % | -0,001 |
| `na_xquf` | 29,22 s / 31,16 s / 304,1 Mio / 58,5 % | 27,69 s (-5,2 %) / 27,19 s (-12,7 %) / 223,4 Mio (-26,6 %) / 10,6 % | -0,001 |

## Partie 2 : la machine (vidéo produite par seconde murale)

| Mode | Vidéo produite (s/s) | Écart vs `1 x auto/auto` | Mémoire totale (Mio) | `steal` |
|---|---|---|---|---|
| `1 x auto/auto` | 0,576 | +0,0 % | 309 | 58,8 % |
| `2 x auto/auto` | 0,570 | +0,1 % | 614 | 72,5 % |
| `2 x 1/2` | 0,570 | -0,2 % | 462 | 58,4 % |
| `4 x 1/1` | 0,591 | +3,2 % | 875 | 74,6 % |

## Mécanisme découvert : loi d'amplification du `steal` hyperviseur

Le résultat renverse l'intuition classique (et l'hypothèse H4) : sur cette VM partagée à 4 vCPU, **passer de 6 threads (`auto/auto`) à 1 thread (`1/1`) accélère la durée murale d'un encodage seul sur 4 extraits sur 4 (`-3,8 %` à `-5,2 %`)**, tout en réduisant le CPU de `-13,3 %` et la RAM de `-27,5 %`.

La colonne `steal` explique le mécanisme : l'hôte bride la VM autour d'un équivalent de ~1 cœur physique permanent. Lorsque `auto/auto` lance 6 threads x264 (+ décodeur multi-thread), les 4 vCPU réclament du temps simultanément ; l'hyperviseur les préempte massivement (`59,1 %` de `steal`) tandis que x264 paie `+13,3 %` de surcoût de synchronisation et `+27,5 %` de mémoire (`sync-lookahead` et tampons par thread). Avec `1/1`, un seul vCPU est actif à la fois : le `steal` chute de `59,1 %` à `7,5 %`, le surcoût multi-thread disparaît, et la totalité du budget physique profite au flux utile. En partie 2, multiplier les processus simultanés (`4 x 1/1`) se heurte au même plafond physique de l'hôte (`steal = 74,6 %`), limitant le gain de débit à `+3,2 %` pour près du triple de mémoire (`875 Mio`).

## Verdicts préenregistrés

- **H1 (`1/1` RAM <= -20 % sur 4/4)** : `-29,4 %`, `-26,4 %`, `-28,5 %`, `-26,6 %` -> **CONFIRMEE**.
- **H2 (`1/1` CPU <= -5 % sur 4/4)** : `-11,4 %`, `-14,4 %`, `-13,9 %`, `-12,7 %` -> **CONFIRMEE**.
- **H3 (`1/1` `dNEG` >= -0,05 sur 4/4)** : `-0,004` à `-0,001` -> **CONFIRMEE**.
- **H4 (`1/1` durée >= +100 %)** : `-4,3 %`, `-3,8 %`, `-4,0 %`, `-5,2 %` -> **REJETEE** (effet opposé : `1/1` est plus rapide).
- **H5 (`4 x 1/1` débit >= +5 %)** : médiane `+3,2 %` -> **REJETEE**.

**Décision préenregistrée** : la règle de décision fixée d'avance est remplie par `1/1` seul (durée `-4,2 % <= +5 %`, `dNEG >= -0,004 >= -0,05`, CPU `-13,3 % <= -5 %`, RAM `-27,5 % <= -10 %`). Recommandation pour la production sur InstaBox : imposer `-threads 1` au décodeur et `threads=1` à x264, en gardant un seul encodage à la fois (H5 rejetée). Non déployé sans l'accord de kil.

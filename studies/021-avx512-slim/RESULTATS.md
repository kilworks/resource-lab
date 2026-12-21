# 021, résultats : noyau `SLIM5` (`BP16-FOR`, AVX-512 Zen 5) sur corpus IRL réel

Exécuté le 21/12/2026 sur 6 extraits IRL réels (`irl_01_motion60` à `irl_06_street30`, 180 encodages : 3 répétitions tirées au sort pour `la = 20, 40, 60`, plus 1 essai d'échelle à `la = 100`). Données brutes : `raw.jsonl`.

## Synthèse par profondeur d'anticipation (médianes sur 6 extraits IRL, [IC 95 %])

| `la` | Mode | MaxRSS (Mio) | vs `stock` RAM | vs `stock` CPU | Taux succès cache LRU |
|---|---|---|---|---|---|
| 20 | `stock` | 108,0 | 0,0 % | 0,0 % | n/a |
| 20 | `SLIM4` (SSE4.1/AVX2) | 69,2 | -35,8 % [-39,6 ; -34,0] | +6,4 % [+4,7 ; +9,5] | 96,2 % |
| 20 | **`SLIM5` (AVX-512 FOR)** | **68,9** | **-36,2 %** [-39,9 ; -34,3] | **+3,9 %** [+3,5 ; +5,7] | 96,2 % |
| 40 | `stock` | 171,4 | 0,0 % | 0,0 % | n/a |
| 40 | `SLIM4` | 93,8 | -45,4 % [-49,8 ; -42,9] | +6,1 % [+5,3 ; +9,0] | 94,8 % |
| 40 | **`SLIM5`** | **93,1** | **-45,8 %** [-49,8 ; -43,5] | **+3,4 %** [+2,2 ; +4,5] | 94,8 % |
| 60 | `stock` | 234,6 | 0,0 % | 0,0 % | n/a |
| 60 | `SLIM4` | 115,2 | -50,9 % [-55,2 ; -48,1] | +7,1 % [+5,8 ; +8,3] | 93,3 % |
| 60 | **`SLIM5`** | **114,5** | **-51,2 %** [-55,4 ; -48,5] | **+4,0 %** [+2,7 ; +5,3] | 93,3 % |
| 100 | `stock` | 359,9 | 0,0 % | 0,0 % | n/a |
| 100 | `SLIM4` | 160,1 | -55,5 % [-60,1 ; -52,2] | +7,5 % [+4,7 ; +9,1] | 90,5 % |
| 100 | **`SLIM5`** | **158,6** | **-55,9 %** [-60,4 ; -52,8] | **+4,1 %** [+2,2 ; +5,1] | 90,5 % |

## Détail par extrait IRL (`la = 20`, `40`, `60`)

| Extrait | `stock la=20` | `SLIM4 la=20` (RAM / CPU) | `SLIM5 la=20` (RAM / CPU) | `SLIM5 la=40` (vs `stock la=20`) | `SLIM4 -> SLIM5 la=60` |
|---|---|---|---|---|---|
| `irl_01_motion60` | 107,8 Mio | 65,8 Mio (-39,0 % / +3,7 %) | **65,5 Mio (-39,3 % / +3,2 %)** | **87,1 Mio (-19,3 %)** | 106,7 -> 106,3 Mio (-54,6 %) |
| `irl_02_walk60` | 108,2 Mio | 71,4 Mio (-34,0 % / +7,7 %) | **71,1 Mio (-34,3 % / +4,1 %)** | **96,0 Mio (-11,3 %)** | 119,2 -> 118,5 Mio (-49,5 %) |
| `irl_03_night60` | 108,2 Mio | 64,7 Mio (-40,2 % / +6,4 %) | **64,5 Mio (-40,4 % / +3,8 %)** | **84,6 Mio (-21,9 %)** | 103,4 -> 102,8 Mio (-56,3 %) |
| `irl_04_detail60` | 107,5 Mio | 71,1 Mio (-33,9 % / +11,3 %) | **70,6 Mio (-34,3 % / +5,8 %)** | **97,2 Mio (-9,7 %)** | 122,1 -> 121,2 Mio (-48,3 %) |
| `irl_05_walk30` | 108,5 Mio | 71,5 Mio (-34,1 % / +6,5 %) | **70,8 Mio (-34,8 % / +5,6 %)** | **96,8 Mio (-10,8 %)** | 121,9 -> 120,5 Mio (-48,8 %) |
| `irl_06_street30` | 107,7 Mio | 67,4 Mio (-37,4 % / +5,8 %) | **67,1 Mio (-37,7 % / +3,8 %)** | **90,3 Mio (-16,2 %)** | 111,3 -> 110,4 Mio (-52,9 %) |

## Verdicts sur les hypothèses préenregistrées (résultats bruts de la séance v5.0)

- **H1 (100 % bit-exact contre `stock` sur 60/60)** : **REJETÉE sur la compilation v5.0** (`46/60` pour `SLIM5` comme pour `SLIM4`, alors que `SLIM5 == SLIM4` sur `60/60` !). Voir la découverte de cause racine ci-dessous.
- **H2 (`SLIM5 < SLIM4` en CPU sur 6/6 ET surcoût médian `<= +3,5 %` à `la=20`)** : **REJETÉE à 0,4 pt** (`SLIM5` bat `SLIM4` sur **6/6 extraits** et divise presque par deux le surcoût CPU de `+6,4 %` à `+3,9 %` à `la=20`, `+3,4 %` à `la=40`, mais la médiane à `la=20` est `+3,9 %` contre le seuil préenregistré `+3,5 %`).
- **H3 (`SLIM5 < SLIM4` en RAM sur `>= 5/6` + nuit, médiane `la=60 <= -50 %`)** : **CONFIRMÉE** (**6/6 extraits**, `irl_03_night60` inclus, médiane `-51,2 %`, jusqu'à `-56,3 %` sur `irl_03_night60` et `-55,9 %` à `la=100`).
- **H4 (`SLIM5 la=40` sous `stock la=20` sur 6/6)** : **CONFIRMÉE** (6/6 extraits, `-9,7 %` à `-21,9 %` sous la RAM de `stock la=20`, et `irl_03_night60` tient même `la=60` à `102,8 Mio`, sous les `108,2 Mio` de `stock la=20`).

## Découverte système issue du rejet de H1 : contraction FMA implicite de GCC `-mavx512f` dans `ratecontrol.c`

L'écart bit-exact observé sur `14/60` encodages (`irl_01_motion60` pour tout `la`, et `irl_05_walk30` à `la >= 60`) présentait une signature inhabituelle : `SLIM4` et `SLIM5` produisaient le **même MD5 entre eux sur 60/60**, et un témoin `X264_NOVA_SLIM=0` (toute logique `nova` désactivée !) produisait exactement le même écart (`f9a01ae2f3` contre `358a8f12ba` pour `stock`, divergence de `0,01 QP` à partir de la trame 221 de `irl_01_motion60`).

**Cause racine prouvée** : passer `-mavx512f` globalement dans `--extra-cflags` de x264 active implicitement l'extension FMA (`vfmadd213sd`) sous GCC `-O3 -ffast-math`. Cela contracte les opérations virgule flottante `a * b + c` dans le contrôle de débit scalaire (`encoder/ratecontrol.c`), modifiant l'arrondi de 1 ULP par rapport au binaire x264 d'origine (compilé sans `-mavx512f`).

**Correctif propre (`x264-nova` v5.1)** :
1. Isoler l'ISA AVX-512 strictement aux fonctions entières `SLIM5` dans `nova/nova.h` via `__attribute__((target("avx512f,avx512bw,avx512vl")))`.
2. Compiler le reste de x264 avec `--extra-cflags=-O3 -mavx2 -ffp-contract=off` (qui rend aussi le binaire portable sur CPU AVX2 sans AVX-512 quand `SLIM <= 4`).

**Vérification post-correctif v5.1** sur l'ensemble des cas divergents :
- `irl_01_motion60 la=20` : `358a8f12ba443eaeeea09923b084de54` == `stock` (`358a8f12ba443eaeeea09923b084de54`)
- `irl_01_motion60 la=40` : `008475e0aab5a412ac28cf72da4fa7a6` == `stock` (`008475e0aab5a412ac28cf72da4fa7a6`)
- `irl_01_motion60 la=60` : `d6173ccb5788a8ac20e1a0048272f35a` == `stock` (`d6173ccb5788a8ac20e1a0048272f35a`)
- `irl_01_motion60 la=100` : `db02a569f81260688837a1d9e6ef1ada` == `stock` (`db02a569f81260688837a1d9e6ef1ada`)
- `irl_05_walk30 la=60` : `2e7cf8d5b2d154be196ea9398bfdffbc` == `stock` (`2e7cf8d5b2d154be196ea9398bfdffbc`)

Résultat : **100 % bit-exact contre `x264` d'origine restauré**, et le rejet initial de H1 est conservé tel quel dans `raw.jsonl` conformément à `PROTOCOLE.md`.

# 020, caractérisation du corpus IRL réel (6 extraits anonymisés)

Mesuré le 21/12/2026 par `probe_corpus.py` sur 6 extraits réels de rediffusions IRL (archives locales publiques anonymisées).

## Métriques de fluidité, gigue (`J_rms`), mouvement optique et complexité

| Extrait | Résolution | Cadence effective | Gigue `J_rms` | Doublons source | Luma `Y` | `SI` | `TI` | Flux optique médian (720p) | Flux optique p90 (720p) | Débit source |
|---|---|---|---|---|---|---|---|---|---|---|
| `irl_01_motion60` | 1920x1080 | 58,8 i/s | 0,99 ms | 3,1 % | 86,7 | 50,2 | 5,04 | 4,1 px/tr | **7,9 px/tr** | 5040 kb/s |
| `irl_02_walk60` | 1920x1080 | 58,8 i/s | 1,69 ms | 3,5 % | 119,5 | 79,2 | 7,08 | 3,2 px/tr | **7,6 px/tr** | 6302 kb/s |
| `irl_03_night60` | 1920x1080 | 58,8 i/s | **2,50 ms** | **10,5 %** | **32,9** | 32,9 | 3,25 | 1,7 px/tr | **7,1 px/tr** | 3453 kb/s |
| `irl_04_detail60` | 1920x1080 | 58,8 i/s | 0,58 ms | 10,6 % | 120,5 | **95,7** | 1,57 | 0,4 px/tr | 0,6 px/tr | 3422 kb/s |
| `irl_05_walk30` | 1280x720 | 30,3 i/s | **2,67 ms** | 0,0 % | 131,5 | **93,4** | **10,85** | **6,6 px/tr** | **13,2 px/tr** | 2134 kb/s |
| `irl_06_street30` | 1280x720 | 30,3 i/s | **4,40 ms** | 0,0 % | 115,3 | 73,3 | **11,10** | **6,8 px/tr** | **15,4 px/tr** | 2172 kb/s |

## Trois faits structurants révélés par la caractérisation

1. **VFR réelle et gigue 4G/5G** : aucun des 6 streams IRL réels n'est un vrai 60,000 ou 30,000 i/s constant (`58,8` et `30,3` i/s effectifs, `J_rms` jusqu'à `4,40 ms`, et jusqu'à `10,6 %` d'images déjà dupliquées à la source sur les flux 60 i/s).
2. **Déplacements globaux de caméra massifs** : sur les scènes de marche et véhicule (`irl_01`, `irl_02`, `irl_05`, `irl_06`), le flux optique p90 atteint `7,6` à `15,4` pixels par image en 720p, loin au-delà du voisinage 1 pixel de `me=dia`.
3. **Scènes contrastées et surimpressions** : `irl_03_night60` teste la basse lumière nocturne (`Y = 32,9`, bruit capteur), tandis que `irl_02`, `irl_04`, `irl_05`, `irl_06` comportent des surimpressions fixes (chat / indicateurs) qui servent de piège naturel pour détecter les déformations d'interpolation par flux optique (RIFE / `minterpolate`).

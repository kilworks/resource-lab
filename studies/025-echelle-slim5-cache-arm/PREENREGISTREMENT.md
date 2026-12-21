# Préenregistrement : Étude 025 (Densité massive N=1..24, topologie cache 3D V-Cache et portage ARM64 NEON de SLIM5)

Date : 2026-12-21
Branche : `scale-optimisation`
Architecture : `x264-nova` v5.2 (AVX-512 `BP16-FOR` sur x86_64 Zen 5 + NEON 128 bits `BP16-FOR` sur ARM64 Neoverse N1).

## Questions

1. **Passage à l'échelle massif (`N = 1, 2, 4, 8, 12, 16, 24`)** : comment évoluent le débit agrégé (`i/s`), la mémoire cumulée (`sum MaxRSS`) et la latence p99 de `D_stock` (`la=20`), `NOVA5-20` (`SLIM5 la=20`) et `NOVA5-40` (`SLIM5+DUP+QPADAPT+ADAPTME+VBVGUARD la=40`) sur 24 threads logiques Zen 5 (Ryzen 9 9900X3D) avec source IRL réelle (`irl_01_motion60`, `300 trames = 5,0 s`, lue depuis le cache page ext4) ?
2. **Topologie cache 3D V-Cache sous WSL2** : l'épinglage `taskset` sur la moitié basse (`0,2,4,6,8,10` ou `0-11`, CCD0 théorique 96 Mio L3) vs la moitié haute (`12,14,16,18,20,22` ou `12-23`, CCD1 théorique 32 Mio L3) produit-il un écart mesurable sous Hyper-V / WSL2, ou l'hyperviseur égalise-t-il les deux moitiés ?
3. **Portage ARM64 NEON (`SLIM5-NEON`) sur serveur de production ARM (Oracle Neoverse N1, `aarch64`, 2 OCPU / 12 Go)** : le codec `BP16-FOR` NEON 128 bits est-il 100 % bit-exact (`MD5 == stock`) sur `aarch64` aux profondeurs `la = 20, 40, 60`, et quel gain RAM / coût CPU obtient-il sous plafond strict (`nice -n 19`, `CPUQuota=30%`, `vmstat` vérifié avant/après) ?

## Hypothèses chiffrées et critères de rejet

- **H1 (Densité mémoire à `N = 16` et `N = 24`)** : `NOVA5-20` maintient la RAM cumulée sous `1,15 Gio` à `N = 16` (`-35 %` vs `D_stock`) et `NOVA5-40` sous `1,60 Gio` à `N = 16` (`-10 %` vs `D_stock`), avec **100 % MD5 bit-exact** entre `NOVA5-20` et `D_stock`. Rejetée si une seule MD5 diverge ou si la réduction RAM est inférieure aux bornes.
- **H2 (Plafond de débit agrégé `N = 1..24`)** : `NOVA5-20` atteint un débit agrégé au moins égal à `94 %` de `D_stock` à saturation (`N = 12, 16, 24`) tout en économisant `>= 35 %` de RAM cumulée. Rejetée si le ratio de débit à `N = 16` ou `N = 24` tombe sous `0,94`.
- **H3 (Topologie CCD sous WSL2)** : si Hyper-V préserve l'affinité physique des CCD, `0-11` (`96 Mio` L3) doit devancer `12-23` (`32 Mio` L3) de `>= 5 %` en débit agrégé à `N = 6` ou `N = 12`. Si l'écart reste dans `+-3 %`, conclure que l'affinité WSL2 ne donne pas accès au 3D V-Cache dédié.
- **H4 (Portage ARM64 NEON bit-exact)** : sur Oracle `aarch64` (Neoverse N1), `x264-nova` v5.2 (`SLIM=5`, NEON `BP16-FOR`) produit **3/3 flux 100 % bit-exact MD5** (`la = 20, 40, 60`), réduit la RAM d'au moins `32 %` (`la=20`) et `45 %` (`la=60`), avec un surcoût CPU `<= +10 %` à `la=20` et `<= +8 %` à `la=60`. Rejetée si une MD5 diverge ou si RAM/CPU sortent des bornes.

## Protocole

- **Partie A** : 2 blocs par `N` (`1, 2, 4, 8, 12, 16, 24`), ordre des 3 configs tiré au hasard par bloc (`seed = 2026025`). Toutes les mesures brutes écrites dans `raw.jsonl`.
- **Partie B** : 3 blocs comparant `0,2,4,6,8,10` vs `12,14,16,18,20,22` (`N=6`) et `0-11` vs `12-23` (`N=12`) sur `D_stock` et `NOVA5-20`.
- **Partie C** : compilation ARM64 sur Oracle sous `systemd-run --user --scope -p CPUQuota=30% -p Nice=19` (ou `nice -n 19` `-j1`), `vmstat 2 3` enregistré avant et après (`steal < 30 %` obligatoire), 2 répétitions à `la = 20, 40, 60` (`180 trames` IRL 720p60).

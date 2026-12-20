# resource-lab

Recherche sur la mémoire consommée par deux charges d'un PC de travail : l'encodage vidéo (ffmpeg et x264) et les serveurs Playwright MCP. Contrainte : ni l'image, ni le son, ni le nombre d'images par seconde ne doivent baisser. Objectif depuis le 20/12/2026 : une image meilleure avec moins de CPU et moins de mémoire.

- `THESE.md` : question centrale, chapitres (1 à 15), hypothèses et conditions de réfutation
- `PROTOCOLE.md` : règles que chaque étude suit
- `JOURNAL.md` : critiques reçues, erreurs, pistes mortes, par date
- `DOSSIER.md` : tout ce qui est mesurable et tout ce qui a été mesuré, lisible sans le reste
- `nova/` : extensions architecturales `x264-nova` (`SLIM` SIMD + cache LRU `lowres[1..3]`, `DUP` v2, `QPADAPT`) et script de compilation reproductible
- `studies/` : une expérience par dossier (001 à 019), préenregistrement, code, données brutes (`raw.jsonl`) et résultats (`RESULTATS.md`)

```
python lab/run.py studies/<étude> --seed <n>
python lab/analyse.py studies/<étude> <n>
```

Études 004 à 006 : `rank.py`, `rd.py` ou `analyse.py` dans leur dossier, avec la même graine. Les études 001 et 004 à 007 lisent la commande de production du dépôt `vodloop` (variable `VODLOOP`) et des extraits vidéo non versionnés (001 : `make_clips.py` et `clips.json` ; 004 à 006 : `sources.json`).

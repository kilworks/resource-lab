# resource-lab

Recherche sur la mémoire consommée par deux charges d'un PC de travail : l'encodage vidéo (ffmpeg et x264) et les serveurs Playwright MCP. Contrainte : ni l'image, ni le son, ni le nombre d'images par seconde ne doivent baisser. Objectif depuis le 20/12/2026 : une image meilleure avec moins de CPU et moins de mémoire.

- `THESE.md` : question centrale, chapitres, hypothèses et conditions de réfutation
- `PROTOCOLE.md` : règles que chaque étude suit
- `JOURNAL.md` : critiques reçues, erreurs, pistes mortes, par date
- `DOSSIER.md` : tout ce qui est mesurable et tout ce qui a été mesuré, lisible sans le reste
- `studies/` : une expérience par dossier, données brutes dans `raw.jsonl`

```
python lab/run.py studies/<étude> --seed <n>
python lab/analyse.py studies/<étude> <n>
```

Études 004 à 006 : `rank.py`, `rd.py` ou `analyse.py` dans leur dossier, avec la même graine. Les études 001 et 004 à 007 lisent la commande de production du dépôt `vodloop` (variable `VODLOOP`) et des extraits vidéo non versionnés (001 : `make_clips.py` et `clips.json` ; 004 à 006 : `sources.json`).

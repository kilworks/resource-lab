# resource-lab

Recherche sur la mémoire consommée par deux charges d'un PC de travail : l'encodage vidéo (ffmpeg et x264) et les serveurs Playwright MCP. Contrainte : ni l'image, ni le son, ni le nombre d'images par seconde ne doivent baisser.

- `THESE.md` : question centrale, chapitres, hypothèses et conditions de réfutation
- `PROTOCOLE.md` : règles que chaque étude suit
- `JOURNAL.md` : critiques reçues, erreurs, pistes mortes, par date
- `DOSSIER.md` : tout ce qui est mesurable et tout ce qui a été mesuré, lisible sans le reste
- `studies/` : une expérience par dossier, données brutes dans `raw.jsonl`

```
python lab/run.py studies/<étude> --seed <n>
python lab/analyse.py studies/<étude> <n>
```

L'étude 001 lit la commande de production du dépôt voisin `vodloop` et des extraits vidéo non versionnés (`make_clips.py`, empreintes dans `clips.json`).

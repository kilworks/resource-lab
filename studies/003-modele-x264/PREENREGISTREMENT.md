# Étude 003 : le modèle tiré du source prédit-il la mémoire ?

Écrit avant la mesure. Le modèle (`model.py`) a été bâti après avoir vu 12 à 13 Mo par thread et environ 14 Mo pour l'anticipation synchrone en 720p, pour 1 à 4 threads. Ces cas (720p, T2 et S0) sont donc des vérifications. Les vraies prédictions sont tout le reste : 8, 16 et 22 threads, anticipation 20 et 40, et les tailles 360p et 1080p.

- Mesure : pic de mémoire engagée du processus (`peak_pagefile`), écart au témoin du même bloc.
- Source synthétique `testsrc2`, 240 images, pour écarter le décodeur.
- Plan : 3 tailles, 8 conditions, 5 répétitions, ordre aléatoire, graine 20261220.
- **Réfuté si** la médiane d'un cas s'écarte de plus de 10 % de la prédiction (tolérance minimale 2 Mio).
- Aucun coefficient ne sera ajusté après coup. Une correction du modèle ouvre une nouvelle étude.

Prédictions, en Mio ajoutés au témoin (4 threads, anticipation synchrone 4, anticipation 10) :

| taille | T2 | T8 | T16 | T22 | S0 | L20 | L40 |
|---|---|---|---|---|---|---|---|
| 640x360 | -7,9 | 15,7 | 47,1 | 70,7 | -4,5 | 10,1 | 30,3 |
| 1280x720 | -24,0 | 47,9 | 143,8 | 215,7 | -14,5 | 32,5 | 97,6 |
| 1920x1080 | -52,7 | 105,5 | 316,4 | 474,7 | -31,1 | 69,9 | 209,6 |

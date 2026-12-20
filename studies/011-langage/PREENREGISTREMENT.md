# 011, une réécriture en Rust ou en assembleur peut-elle faire baisser la consommation ?

Écrit le 20/12 avant toute mesure. x264 compilé depuis son dépôt avec ses symboles, sur machine louée, 20 s de CSGO et de WITCHER3, réglage D et ancienne production.

- **H1** Au moins 50 % du temps processeur de l'encodeur est déjà passé dans des fonctions en assembleur. Réfutée en dessous sur un des deux jeux.
- **H2** Sans assembleur, le flux est identique au bit près, la mémoire de pointe bouge de moins de 2 %, le CPU est au moins triplé. L'assembleur agit donc sur le temps, pas sur la mémoire.
- **H3** Aucune fonction restée en C ne dépasse 15 % du temps : réécrire la plus lourde, même pour un coût nul, ne peut pas rapporter davantage.

Méthode : `perf`, horloge processeur, 999 échantillons par seconde. Une fonction compte comme assembleur si son nom finit par un jeu d'instructions (`_sse2`, `_avx2`...). Le temps passé dans le noyau et les bibliothèques est compté à part.

Contrôle ajouté, sans lien avec le langage : la couleur. Les études précédentes n'ont enregistré que des mesures de luminance.

- **C1** Le réglage D ne perd pas plus de 0,1 dB de PSNR sur Cb et sur Cr contre l'ancienne production. Réfutée sur un seul jeu suffit à le signaler.
- `chroma-me=0` est mesuré pour savoir si son gain de 2 % de CPU se paie en couleur. Sans hypothèse.

Non couvert : un prototype qui change la durée de vie des tampons. C'est la seconde moitié du chapitre 7.

# 009, réplication et échelle sur une autre machine

Écrit le 20/12/2026 avant toute mesure. Chapitres 5 et 9 de la thèse.

Machine louée par GitHub (Linux, autre processeur, autre version de ffmpeg). 10 jeux du corpus Twitch publié par Xiph, 1080p60 sans perte, tous pris, aucun choisi. Jamais utilisés ici.

Différences avec la production : pas de marque dans l'angle, pas de son, source recompressée en CRF 12 pour ressembler à une vidéo reçue. La mémoire mesurée est la mémoire résidente maximale (Linux), pas la mémoire engagée (Windows).

Candidat `D_t1_la20_aq08` contre `deploye`, médiane sur les 10 jeux :

| N° | Hypothèse | Réfutée si |
|---|---|---|
| R1 | VMAF NEG +1 ou plus | médiane sous 1, ou plus d'un jeu en baisse |
| R2 | CPU plus bas, seul | borne haute à 95 % au-dessus de 0 |
| R3 | mémoire plus basse, seul | borne haute au-dessus de 0 |
| R4 | SPS/PPS identiques | une empreinte diffère |
| R5 | à débit égal, NEG supérieur | médiane nulle ou négative |
| S1 | machine saturée (2 encodages par processeur) : débit total au moins égal | médiane des rapports sous 0,97 |
| S2 | machine saturée : mémoire totale plus basse | rapport de 1 ou plus |
| S3 | un encodage pour deux processeurs : plus lent que la production | le contraire |

Un essai du banc sur CSGO précède la série ; ses chiffres de qualité sont vus avant les autres, CSGO est refait avec la série et les critères ne bougent plus.

Un jeu dont le téléchargement ou le contrôle du mesureur échoue est relancé une fois, puis déclaré manquant.

## Modification avant la série, 20/12, 13 h 40

L'essai sur CSGO a dépassé une heure et n'a pas atteint la partie échelle : les extraits durent 60 s. Les trois répétitions d'un même réglage y différaient de moins de 1 %. La série fait donc 1 passage complet par réglage seul, puis 2 répétitions de la partie échelle sur les 15 premières secondes. Vu pendant l'essai : CSGO, NEG 91,6 contre 88,8 à débit égal, CPU -13 %, mémoire -13 %. Les critères ne changent pas.

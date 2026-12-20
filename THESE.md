# Quelle mémoire est nécessaire, et laquelle est seulement réservée ?

Titre de travail : borne inférieure et modèle prédictif de la mémoire d'un encodage H.264 logiciel à flux identique, et application aux serveurs d'outils dupliqués.

## Question centrale

Pour un flux de sortie donné au bit près, quelle est la plus petite mémoire qu'un encodeur doit engager, et d'où vient l'écart avec ce qu'il engage vraiment ?

## Thèse défendue, réfutable

La mémoire de x264 se prédit à partir de son code source, sans ajustement, comme un nombre d'images retenues multiplié par leur taille. L'écart avec le minimum vient surtout du parallélisme et de l'anticipation, pas du langage ni du calcul.

## État de l'art lu

| Source | Ce qu'elle établit |
|---|---|
| x264, `encoder/encoder.c`, `common/frame.c`, `common/macroblock.c` (miroir master, lu le 20/12/2026) | images retenues = max(images B, anticipation) + threads - 1 + anticipation synchrone ; taille de chaque allocation |
| J. Garrett-Glaser, liste x264-devel, 18/08/2011 | aux réglages ordinaires, l'anticipation est le premier poste de mémoire |
| Liste x264-devel, août 2015 | un utilisateur réduit la mémoire en réduisant les threads et suppose une image de plus par thread |
| FFmpeg, `fftools/ffmpeg_sched.h`, `libavcodec/pthread_frame.c` (master) | files de 2 éléments entre étapes ; décodeur : processeurs + 1 threads, plafonné |
| microsoft/playwright-mcp, ticket 1636 (fermé) | un utilisateur rapporte une croissance de mémoire sur 21 h |

À lire avant de conclure : littérature académique sur le parallélisme par images et par tranches en H.264, encodage à mémoire bornée, évaluation de VMAF et de ses limites, mesure de la mémoire sous Windows (engagée, résidente, partagée), réglages mémoire de V8.

## Chapitres

| N° | Objet | Hypothèse | Réfutée si | État |
|---|---|---|---|---|
| 1 | Modèle mémoire de x264 | la mémoire ajoutée par thread et par image d'anticipation se calcule depuis le source | un cas sort de ±10 % (ou ±2 Mio) | étude 003, préenregistrée |
| 2 | Identité | passer l'anticipation synchrone à 0 et le décodeur à 1 thread ne change aucun bit | une empreinte diffère sur le corpus | étude 001, corpus à élargir |
| 3 | Qualité quand le flux change | 4 threads au lieu de 22 n'est pas inférieur | perte au-delà de la marge fixée | bloqué : mesureur à valider |
| 4 | Décodage, filtres, ffmpeg | même modèle pour la part hors x264 | résidu supérieur à 10 % | à écrire |
| 5 | Débit sous charge | à mémoire totale égale, moins de threads par encodage et plus d'encodages ne perd pas de débit | débit total inférieur | à écrire |
| 6 | Architecture | un seul processus à plusieurs encodages économise les parts fixes | gain sous 5 % | à écrire |
| 7 | Langage | réécrire les boucles en assembleur ne change pas la mémoire ; changer la durée de vie des tampons si | un prototype montre l'inverse | à écrire |
| 8 | Playwright MCP | l'essentiel est de la duplication entre sessions | un serveur commun ne réduit pas d'au moins 50 % à 3 sessions, ou mélange les pages | étude 002 |
| 9 | Réplication | les résultats tiennent sur une autre machine et d'autres sources | un verdict change | à écrire |

## Menaces à la validité

Une seule machine, occupée par son utilisateur. Corpus étroit. Une version de ffmpeg, dont le x264 embarqué peut différer du miroir lu. La mémoire engagée n'est pas la mémoire physique occupée : les deux se rapportent toujours ensemble.

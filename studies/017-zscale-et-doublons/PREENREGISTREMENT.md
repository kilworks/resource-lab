# 017, mise à l'échelle `zscale` et raccourci de doublons exacts

Écrit le 20/12/2026 avant toute mesure de confirmation.

Deux coûts indépendants restent cachés dans la chaîne de production au réglage D (études 006 et 012) :

1. **La mise à l'échelle 1080p vers 720p** passe par `swscale` (`scale=1280:720:flags=lanczos`), qui n'est pas vectorisé aussi finement que `libzimg` (`zscale=1280:720:filter=lanczos`).
2. **La duplication des sources à 30 images/s** : la moitié des extraits réels de production (4 sur 8 dans l'étude 006) arrivent à 30 images/s. Le filtre `fps=60` duplique chaque image avant x264, qui réexécute une recherche sous-pixellaire (`subme=6`) et un treillis (`trellis=1`) complets sur une image identique au bit près à la précédente. L'extension `X264_NOVA_DUP=1` de `x264-nova` calcule une empreinte AVX2 sur 128 bits à l'entrée ; lorsqu'une image P ou B non clé est identique au bit près à la précédente, l'encodeur bascule cette seule tranche sur un chemin rapide (`subme=1, trellis=0, fast-pskip=1, inter=0, psy-rd=0`) puis restaure les paramètres avant la tranche suivante, sans modifier SPS ni PPS.

## Protocole

**Témoins de mesure** avant toute mesure : copie sans perte (VMAF NEG >= 97,0, plafond du modèle `v0.6.1neg` ; SSIMULACRA2 >= 99,5 ; XPSNR Y = inf) et flux décalé d'une image (chute >= 15 points en VMAF NEG ; SSIMULACRA2 < 0 ; XPSNR Y < 50 dB). Si un témoin échoue, la mesure s'arrête.

**Partie A : `zscale` contre `scale` (`swscale`).** Cinq extraits réels 1080p (`cx_ZVFS`, `na_IpEW`, `na_xquf`, `na_Ns5v`, `na_KbhS`), 10 premières secondes, encodés au réglage D par `ffmpeg` (Linux WSL2, 1 thread décodeur, 1 thread x264). Deux conditions (`scale=1280:720:flags=lanczos` et `zscale=1280:720:filter=lanczos`), 3 répétitions par blocs tirés au sort. Pour éviter toute évaluation circulaire entre les deux filtres, la qualité est mesurée contre le maître 1080p sans perte : chaque sortie 720p est remontée en 1080p par un filtre neutre identique (`zscale=1920:1080:filter=spline36`) avant le calcul de VMAF NEG, SSIMULACRA2 et XPSNR Y.

**Partie B : `X264_NOVA_DUP=1` contre x264 standard.** Huit extraits de 8 s (480 images, 4 groupes d'images complets au réglage D) : quatre flux réels 30 -> 60 images/s (`na_Ns5v`, `na_KbhS`, `ka_c564`, `cx_XAV9`) et quatre témoins natifs à 60 images/s (`cx_ZVFS`, `ka_DVcc`, `WITCHER3`, `CSGO`). Deux conditions (`stock` et `nova_dup`), 3 répétitions par blocs tirés au sort. Mesures : temps CPU x264, mémoire résidente maximale (MaxRSS), débit moyen, VMAF NEG, VMAF NEG p5, SSIMULACRA2, SSIMULACRA2 p5, XPSNR Y, CAMBI et identité octet pour octet des en-têtes SPS/PPS.

## Hypothèses (réfutables)

- **H1 (`zscale` CPU)** : `zscale=filter=lanczos` réduit le temps CPU total de la chaîne d'au moins 5 % en médiane sur les 5 extraits 1080p.
- **H2 (`zscale` qualité et en-têtes)** : contre la référence neutre 1080p, la médiane de l'écart est >= -0,05 point en VMAF NEG et >= -0,10 point en SSIMULACRA2, avec 5/5 SPS/PPS identiques.
- **H3 (`NOVA_DUP` sur 30 -> 60 i/s)** : sur les 4 extraits 30 -> 60 i/s, `X264_NOVA_DUP=1` réduit le temps CPU de x264 d'au moins 15 % sur 4 extraits sur 4, avec une perte <= 0,05 point en VMAF NEG et <= 0,15 point en SSIMULACRA2 sur chaque extrait, et 4/4 SPS/PPS identiques.
- **H4 (`NOVA_DUP` inocuité sur 60 i/s natifs)** : sur les 4 témoins 60 i/s natifs, `X264_NOVA_DUP=1` reste dans >= -0,02 point en VMAF NEG, >= -0,05 point en SSIMULACRA2, <= +2,0 % de temps CPU en médiane, et 4/4 SPS/PPS identiques.

## Décision fixée d'avance

- On retient `zscale=filter=lanczos` si H1 et H2 tiennent.
- On retient `X264_NOVA_DUP=1` si H3 et H4 tiennent.

Limites : mesures effectuées sous Linux WSL2 sur le poste principal (processus de fond présents ; blocs tirés au sort pour neutraliser toute dérive lente). L'impact sur la RAM globale de la chaîne n'est pas l'objet principal de cette étude (c'est l'objet de l'étude 016).

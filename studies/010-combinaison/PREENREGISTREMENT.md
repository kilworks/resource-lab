# 010, peut-on encore descendre le CPU sans rendre la qualité ?

Écrit le 20/12 avant toute mesure. Jeux : les six que l'étude 008 n'a pas vus (DOTA2, EuroTruckSimulator2, Fallout4, Hearthstone, MINECRAFT, STARCRAFT), 20 s chacun. Ils ont servi à l'étude 009 pour confirmer D, jamais pour choisir les options testées ici.

| Nom | Contenu |
|---|---|
| prod | ancienne commande de production |
| D | réglage déployé le 20/12 |
| F | D + `dct-decimate=0` + `partitions=p8x8,i8x8` |
| G | F + `subme=7` |
| H | G + `psy-rd=0.7,0` |

Hypothèses, médianes sur les six jeux, contre D :

- **H1** F : CPU d'au moins -6 %, NEG d'au moins -0,15.
- **H2** G : NEG d'au moins +0,15, CPU au plus égal à D.
- **H3** H : NEG d'au moins +0,30, CPU au plus égal à D.
- **H4** en-têtes SPS/PPS identiques à D, 6 jeux sur 6, pour F, G et H.

Règle de décision, fixée d'avance. Un candidat remplace D en production seulement si, en médiane : NEG, NEG p5 et SSIM ne baissent pas (tolérances 0,05 ; 0,10 ; 0,0002), CAMBI ne monte pas de plus de 0,05, CPU et mémoire ne montent pas de plus de 1 %, et H4 tient. Sinon D reste, et le résultat est publié quand même.

Limite connue : six jeux et une exécution par condition. Le CPU est comparé à l'intérieur d'une même machine.

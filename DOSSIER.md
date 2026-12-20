# Dossier : mieux encoder avec moins

Écrit le 20/12/2026 pour un lecteur qui reprend le sujet sans rien connaître du reste. Les chiffres viennent des `RESULTATS.md` de chaque étude ; en cas d'écart, ce sont eux qui font foi. Les études 011 et 014 sont **en cours** et marquées comme telles.

## 1. Le problème

Des chaînes rediffusent des vidéos en continu. Chaque vidéo est réencodée à l'avance en H.264 avec x264 (par ffmpeg), puis envoyée telle quelle dans une session RTMP qui ne s'arrête jamais.

Contraintes fixes :

- en-têtes SPS/PPS identiques octet pour octet d'une vidéo à l'autre (une session ouverte ne peut pas en changer) ;
- 1280x720, 60 images par seconde, image clé toutes les 2 s ;
- CRF 17 plafonné à 6000 kb/s (tampon 12000 kb) ; moins de 8000 kb/s sur toute fenêtre de 2 s ;
- son AAC 160 kb/s, inchangé.

Question : peut-on améliorer l'image **et** réduire à la fois le CPU et la mémoire ?

## 2. La réponse à ce jour

Oui selon les mesures, sur les corpus étudiés. **À l'œil, le gain n'est pas démontré** : en aveugle, le spectateur choisit D 9 fois sur 16 (étude 013). Les économies de CPU et de mémoire sont donc le résultat solide ; l'image est mieux notée, pas visiblement meilleure.

Le réglage **D** remplace l'ancien réglage de production :

| | Ancien | D |
|---|---|---|
| Base commune | `veryfast`, `ref=3`, `subme=6`, CRF 17 | la même |
| Threads du décodeur | 2 | 1 |
| Threads x264 | 4 | 1 |
| `rc-lookahead` | 10 | 20 |
| `sync-lookahead` | défaut | 0 |
| `trellis` | 0 | 1 |
| `me` | `hex` | `dia` |
| `aq-strength` | 1,0 | 0,8 |

Mécanisme proposé : chaque thread de x264 retient une image entière. En supprimer libère la mémoire et le CPU qui paient une anticipation deux fois plus longue et une quantification par treillis.

| D contre l'ancien, médiane [intervalle à 95 %] | Étude 006 : 8 vidéos réelles, PC Windows | Étude 009 : 10 jeux, Linux loué |
|---|---|---|
| VMAF NEG | +1,54 [+1,35 ; +1,60], 8/8 | +1,90 [+1,49 ; +2,83], 10/10 |
| VMAF NEG à débit égal | +1,01 (de +0,77 à +1,48) | +1,86 [+0,84 ; +2,88], 8 jeux dans la courbe |
| VMAF NEG, 5 % d'images les plus abîmées | +1,71 [+1,29 ; +1,79] | +4,53 [+2,11 ; +5,32] |
| CPU | -20 % [-23 ; -15] | -12 % [-16 ; -10] |
| Mémoire (engagée sur Windows, résidente sur Linux) | -13 % [-22 ; -11] | -12 % [-13 ; -11] |
| Débit de la vidéo produite | +9 % [+2 ; +12] | +0,8 % [0 ; +7] |
| Durée d'un encodage seul | +147 % [+125 ; +169] | +5,7 % [+3 ; +8] |
| SPS/PPS identiques | 8/8 | 10/10 |

Vitesse de la machine (étude 009, vidéo produite par seconde) : +3,6 % [+2,5 ; +4,6] à deux encodages par processeur, **-4,3 %** [-5,8 ; -2,9] à un encodage pour deux processeurs.

Le prix est donc la durée d'un encodage seul sur une machine à nombreux cœurs, et un peu de débit vidéo. Dans l'étude 006, environ un tiers du gain d'image vient de ce débit.

## 3. État en production

Déployé le 20/12/2026 à 15 h 16.

- **PC (24 processeurs logiques)** : 1 thread si au moins 7 autres encodages tournent, 2 sinon, 4 quand une chaîne a moins de 4 h de stock.
- **Machine louée (4 processeurs)** : les mêmes options, mais **sans nombre de threads imposé**. x264 le choisit seul. Cette combinaison n'a été mesurée par aucune étude : le gain d'image est attendu, les gains de CPU et de mémoire ne sont pas établis.

La machine louée perd aussi beaucoup de temps processeur pour une raison extérieure (58 à 68 % de `steal` relevés le 20/12). Toute durée mesurée dessus est à lire avec ce chiffre.

## 4. Toutes les études

| N° | Question | Mesures | Verdict |
|---|---|---|---|
| 001 | Moins de mémoire à flux identique ? | 80 | Confirmé : décodeur à 1 thread et anticipation synchrone à 0, -11 à -21 % de mémoire, flux identique au bit près, durée +11 à +33 % |
| 002 | Serveurs Playwright MCP | 40 | Confirmé : à 3 sessions, un serveur partagé prend 129 Mio contre 775 (-83 %) ; sans `npx`, 268 (-65 %) |
| 003 | Prédire la mémoire de x264 depuis son code | 120 | 21 cas sur 21 à ±10 % ou ±2 Mio, prédits avant la mesure |
| 004, 005 | Criblage puis combinaisons | 256 et 91 | Exploratoires : servent à choisir D, ne prouvent rien |
| 006 | D sur des vidéos jamais vues | 60 (12 erreurs) | 7 hypothèses sur 7 |
| 007 | Passage à l'échelle sur le PC | 0 | Jamais lancée, PC occupé ; remplacée par la partie échelle de 009 |
| 008 | Réglages fins autour de D | 4 jeux | Exploratoire |
| 009 | Réplication, autres machines, autres sources | 10 jeux | 8 hypothèses sur 8 |
| 010 | Combiner les trouvailles de 008 | 6 jeux | 2 hypothèses sur 4 rejetées, D inchangé |
| 011 | Le langage (assembleur, Rust) | 1 jeu sur 2 | **En cours** : tient sur un jeu, à répliquer |
| 012 | Toute la chaîne, un ou plusieurs processus | 108 | 3 hypothèses sur 4 |
| 013 | Le gain se voit-il ? | 18 réponses, 1 spectateur | Hypothèse rejetée : D choisi 9 fois sur 16, pas de différence démontrée ; témoins bien jugés |
| 014 | Comprimer les images en attente | 0 | **En cours** : préenregistrée, pas encore mesurée |

### Où va la mémoire

- Modèle validé (003) : images retenues = max(images B, anticipation) + threads - 1 + anticipation synchrone. En 720p, passer de 4 à 22 threads ajoute 217 Mio ; porter l'anticipation de 10 à 20 images en ajoute 33.
- Chaîne complète au réglage D (012) : 160 à 176 Mio, dont environ 120 pour x264. Le reste tient au décodeur et à la part fixe de ffmpeg. Les parts s'additionnent à 5 % près.
- Décodeur, de 1 à 8 threads : H.264 46 à 90 Mio, VP9 39 à 131, AV1 55 à 110. Le modèle par thread échoue sur l'AV1 (+24 %), cause non établie.
- Quatre encodages dans un seul processus : 8 à 9 % de mémoire en moins, soit 19 Mio par encodage ajouté. Non appliqué : une erreur peut arrêter tout le lot.

### Ce que donnerait un autre langage

- 63 à 64 % du temps de x264 se passe déjà dans l'assembleur. Le couper multiplie le CPU par 4,7.
- La fonction C la plus lourde fait 8 % : la rendre gratuite rapporterait 8 % au mieux.
- Couper l'assembleur change la mémoire de 2,5 %. La mémoire dépend des images retenues, donc des réglages.
- Pour Rust, rien n'a été mesuré ici. Indice extérieur : `rav1d`, portage Rust du décodeur `dav1d`, est environ 5 % plus lent que l'original selon ses auteurs.

## 5. Ce qui est mesurable

| Grandeur | Comment | Piège rencontré |
|---|---|---|
| Qualité moyenne, p5, p1, minimum | VMAF et VMAF NEG, images appariées par numéro | Images décalées ou étiquette de couleur différente : note fausse. Contrôle par copie sans perte et décalage d'une image |
| Fidélité | PSNR (Y, Cb, Cr), SSIM | Un réglage peut gagner en NEG et perdre en SSIM |
| Bandes dans les dégradés | CAMBI | |
| Débit moyen et pire fenêtre de 2 s | taille des paquets | La moyenne cache les pointes |
| Qualité à débit égal | interpolation sur la courbe CRF 17, 16, 15 | Pas d'extrapolation : 2 jeux sur 10 sortent de la courbe |
| Identité des en-têtes, du son et du flux | empreintes | |
| Mémoire engagée et résidente | pic par processus | Ne se comparent pas entre elles |
| Temps CPU et durée | compteurs du système | Durée sans valeur si la machine est partagée |
| Débit de la machine | encodages simultanés, 0,5 à 2 par processeur | Un encodage seul trompe sur les threads |
| Part d'assembleur, fonctions lourdes | profil d'exécution | Des fonctions `_asm` comptées d'abord comme du C |
| Temps processeur volé | `vmstat`, colonne `st` | Invisible si on ne le relève pas |
| Préférence d'un spectateur | comparaisons en aveugle, témoins abîmés exprès | Basculer entre deux images montre plus que regarder la chaîne |

Non mesuré : énergie, latence, bande passante mémoire, défauts de cache, rendu après le réencodage éventuel par la plateforme.

## 6. Pistes fermées

- CRF plus bas : mieux, mais plus de débit, et en-têtes différents.
- Préréglages `medium`, `slow`, `slower` : mieux, mais plus de CPU et de mémoire.
- Encodeur matériel NVENC : presque pas de CPU, mais plus du triple de mémoire et en-têtes différents.
- Décodage sur la carte graphique : 496 Mo au lieu de 175 (essai pilote).
- Force AQ de 0,5 ou 0,6 : gagne en NEG, perd en SSIM et en CAMBI.
- `chroma-me=0` : 1,3 % de CPU contre 0,03 à 0,04 dB de couleur.
- Options F, G et H de l'étude 010 : F rend 6,3 % de CPU mais perd 0,06 point, au-delà de la tolérance de 0,05 fixée d'avance ; G perd en SSIM ; H gagne 0,10 point, invisible.

## 7. Limites et erreurs

- **La qualité est jugée par des modèles.** La littérature place l'écart visible entre 2 et 6 points de VMAF : le gain moyen peut rester invisible, et l'étude 013 ne l'a pas vu. Elle ne prouve pas l'égalité : un seul spectateur, 16 comparaisons.
- Corpus étroit : 8 vidéos et 10 jeux. Une version de ffmpeg par machine.
- 006 prévoyait 11 vidéos : 2 effacées par la production, 1 non mesurée. Une des 8 a été mesurée sur machine occupée ; sans elle, les verdicts de CPU et de mémoire ne changent pas.
- Le nombre de threads règle aussi la **priorité** entre encodages voisins : sur le PC plein, 2,7 processeurs obtenus à 4 threads contre 0,8 à 1 thread. Les études sur lots homogènes ne le montraient pas.
- Choisir les meilleures options sur 4 jeux (008) avait gonflé leurs gains : ils ne se retrouvent pas sur 6 jeux neufs (010).
- Articles et codes lus par extraits, pas en entier (liste dans `THESE.md`).
- Dans 011, la cause du flux différent sans assembleur n'est pas établie. Dans 009, celle de la baisse du gain de CPU de 12 à 3,5 % à machine saturée non plus.

Les autres erreurs et mesures perdues sont dans `JOURNAL.md`.

## 8. Questions ouvertes, par intérêt

1. Plusieurs spectateurs verraient-ils le gain sur les images les plus abîmées, là où il est le plus fort (+4,5 points dans 009) ? L'étude 013 n'a eu qu'un spectateur et des extraits non choisis pour cela.
2. Quel nombre de threads sur une machine louée à 4 processeurs, avec du temps volé ? Aucune mesure au réglage actuel.
3. Peut-on ne garder que la version réduite des images en attente, ou les comprimer ? (014 borne le gain ; pronostic : non rentable)
4. Les conclusions de 011 tiennent-elles sur un second jeu ?
5. Un seul processus pour plusieurs encodages, sans qu'une erreur arrête le lot ?
6. Pourquoi la mémoire du décodeur AV1 ne suit-elle pas le nombre de threads ?

## 9. Refaire

`PROTOCOLE.md` donne les règles : hypothèses publiées avant la mesure, témoin dans chaque bloc, rien de jeté. Chaque dossier de `studies/` contient son plan, son code et ses résultats. Les mesures brutes sont versionnées : `raw.jsonl` pour 001 à 006 et 012, `data/<jeu>.jsonl` pour 008 à 011. Les extraits vidéo de 001 à 006 ne sont pas distribués ; ceux de 009 viennent du corpus Twitch publié par Xiph.

# Journal

## 2026-12-20, point de départ

Critique de kil : « un peu lamentable tes explorations je cherchais une reelle these pas une resolution en 2minutes ».

Elle est fondée. Ce qui avait été fait : quelques réglages comparés une ou deux fois sur 12 secondes de vidéo, puis un gain annoncé. Ce qui manquait : état de l'art, théorie, prédictions, témoin correct, réplication, recherche de ce qui donnerait tort.

Erreurs trouvées en relisant ce travail :

- **Témoin faux.** Le pilote de l'étude 001 supposait 36 threads x264 par défaut sur 24 processeurs logiques. Le code de x264 plafonne à `hauteur / 16 / 2`, soit 22 en 720p. Le chiffre de 701 Mo du pilote est donc sans valeur comme « avant ».
- **Affinité.** Limiter les cœurs d'un processus change le nombre de threads que ffmpeg et x264 choisissent seuls. Plusieurs comparaisons exploratoires mélangent les deux effets : le même réglage par défaut donne 444, environ 250 ou 449 Mo selon la façon de lancer.
- **Mesureur de qualité invalide.** VMAF minimum de 0 et moyenne de 85 dans toutes les conditions : les images comparées ne sont pas alignées. Aucun chiffre VMAF n'est utilisable pour l'instant.
- **SSIM insuffisant.** L'égalité à 0,9689 entre ancien et nouveau réglage repose sur un seul extrait.
- **Un seul extrait par codec**, 12 s demandées, 18 s obtenues (coupe sur image clé).
- **Conclusion trop rapide sur Rust et l'assembleur** : écartés par raisonnement, pas par mesure.

Pistes mortes : `thread_queue_size` n'existe pas en entrée ; décodage sur la carte graphique (496 Mo privés au lieu de 175) ; moins de 4 threads x264 change l'image ; `filter_buffered_frames` sans effet visible.

### Suite du 20/12

- Mesureur VMAF réparé : images appariées par numéro, référence sans perte passée par les mêmes filtres. Contrôles verts sur les trois codecs, rouges sur un décalage d'une image.
- Étude 003 exécutée après publication des prédictions (commit bae6a92) : 21 cas sur 21 dans le critère.

### Nouvel objectif, 20/12

kil : « je souhaite un encodage superieur !! pas egal ! », puis « qualité augmentée , mais moins d'utilisation de ram et cpu pour l'encodage !! c'est le dilemne », et « faudra scale , absolument scalable ».

Le dépôt passe sur `D:\projects\resource-lab` (C: plein).

Erreurs de l'étude 004, trouvées par ses propres garde-fous :

- **120 mesures perdues** (graine 20261223) : lancées sans essai à blanc. Les deux flux comparés n'avaient pas la même base de temps, ffmpeg ajoutait une image. Le banc a refusé tous les scores au lieu d'en donner de faux. Règle depuis : un essai sur un extrait avant chaque série.
- **Conversion de couleur cachée** : ffmpeg convertissait l'un des deux flux parce qu'un seul était étiqueté bt709. Une copie sans perte sortait à 39 dB au lieu de 60. Corrigé, et `check_score.py` garde ce contrôle.
- **Temps seul trompeur** : 1 thread gagne sur le CPU et la mémoire d'un encodage, mais dure près de 3 fois plus longtemps. D'où l'étude 007, à machine pleine.

### Le dilemme, 20/12 après-midi

- 006 : 7 hypothèses sur 7, mais 8 vidéos sur 11. Deux sources ont été effacées par la production pendant la mesure : copier les extraits avant de publier un plan.
- 006 a été perturbée quand la production a repris les mêmes processeurs. Durées multipliées par 5 à 10 sans que le banc le signale. À ajouter : refuser une mesure de durée quand la machine est occupée.
- 009 : 8 hypothèses sur 8 sur machine louée.
- Déployé en production à 15 h 16 (vodloop ae9b210) : 1 thread si au moins 7 autres encodages tournent, 2 sinon. Les études gardent l'ancienne commande écrite en dur.
- **Effet que les études n'avaient pas vu, 16 h 06.** Processeurs pleins, Windows partage le temps par thread : un encodage à 4 threads a pris 2,7 processeurs, un encodage à 1 thread 0,8 (mesure de 20 s). Pendant la transition, les pièces au nouveau réglage passaient donc après les anciennes, y compris celles de la chaîne à court de stock (70 minutes). Les études 009 (S1 à S3) comparaient des lots homogènes et ne pouvaient pas le montrer. Corrigé (vodloop 24a2371) : 4 threads sous 4 h de stock, 1 ou 2 sinon. À retenir pour la thèse : le nombre de threads règle aussi la **priorité** entre encodages voisins.
- 010 : 2 hypothèses rejetées sur 4. Choisir les meilleures options sur 4 jeux (008) avait gonflé leurs gains : +0,36 et +0,16 annoncés, +0,10 en tout sur 6 jeux neufs. D'où l'intérêt de confirmer sur des données neuves. Rien déployé.
- 011 : un seul jeu. J'ai épuisé le quota GitHub privé du compte (1159 minutes comptées pour ce dépôt, sur un compteur en retard). Conséquence hors du dépôt : d'autres automatismes du compte peuvent être bloqués jusqu'au mois suivant. Leçon : compter le coût d'une série avant de la lancer, et garder une réserve pour les autres dépôts.
- 012 : 3 hypothèses sur 4. Un seul processus pour quatre encodages rend 8 à 9 % de mémoire. Le modèle linéaire par thread échoue sur le décodeur AV1.
- 013 : test en aveugle prêt (18 comparaisons, 2 témoins), préenregistré, parcouru en entier par un navigateur sur une copie. Il attend les réponses de kil.
- 013, 19 h 19 : séance valide, 9 sur 16, hypothèse rejetée. Le gain d'image existe pour les mesures, pas de façon démontrée pour l'œil. Dossier et thèse corrigés en ce sens.

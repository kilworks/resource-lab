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

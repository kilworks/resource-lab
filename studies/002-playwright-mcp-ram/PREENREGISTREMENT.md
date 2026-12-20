# Étude 002 : serveurs Playwright MCP

Écrit avant la série de confirmation, après un pilote d'une mesure par condition. Graine 20261222, 5 répétitions, 1 puis 3 sessions, navigateur sans fenêtre et profil isolé (la configuration réelle utilise un profil persistant et une fenêtre : non couvert).

- `npx` (témoin, lancement actuel), `direct` (node sur le même fichier), `direct_petit` (node avec réglages mémoire), `http_partage` (un serveur commun).
- Mémoire des serveurs seuls, navigateur exclu, au repos puis après navigation, lecture et capture de page dans deux sessions à la fois.

Hypothèses :

1. `direct` engage au moins 50 % de moins que `npx`.
2. À 3 sessions, `http_partage` engage au moins 50 % de moins que `direct`.
3. Dans chaque condition, la liste d'outils est la même et chaque session relit sa propre page. Réfutée à la première erreur.

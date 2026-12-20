# Protocole

1. **Question avant mesure.** Une étude énonce une hypothèse chiffrée et ce qui la réfuterait.
2. **Préenregistrement.** Hypothèses, code et critères sont poussés sur GitHub avant la série de confirmation. Le commit fait foi. Un changement après coup se note dans `JOURNAL.md` et demande une nouvelle série.
3. **Exploration et confirmation sont séparées.** Un chiffre exploratoire sert à formuler une hypothèse, jamais à la confirmer.
4. **Témoin dans chaque bloc.** Toutes les conditions passent une fois par bloc, en ordre aléatoire (graine enregistrée). Les écarts se calculent contre le témoin du même bloc.
5. **Instrument validé d'abord.** Un mesureur doit donner le résultat attendu sur un cas connu et virer au rouge sur un cas cassé exprès.
6. **Rien n'est jeté.** Les échecs restent dans `raw.jsonl` et sont comptés.
7. **Statistiques.** Médiane des rapports appariés et intervalle à 95 % par rééchantillonnage. Avec 5 répétitions l'intervalle est grossier : il décrit la dispersion, il ne remplace pas une réplication.
8. **Qualité.** Deux niveaux : identité du flux vidéo et audio au bit près, ou, si le flux change, non-infériorité sur une mesure perceptuelle validée selon le point 5.
9. **Trois verdicts** : confirmé, réfuté, non tranché. Un résultat ne vaut que pour la machine, les versions et les sources décrites.
10. **Réplication** avant toute règle générale : autre jour, autre machine ou autre source.

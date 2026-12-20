# Briefing quotidien de HAPPY : plan de mise en œuvre

> **Pour les agents :** sous-skill requis : superpowers:executing-plans (exécution dans cette session). Les étapes se suivent avec des cases `- [ ]`.

**Objectif :** HAPPY prend l'initiative comme un majordome. Le matin, il fait le point tout seul au PC (cours, devoirs, notes, météo) et ouvre le briefing visuel. Le soir, il prépare le lendemain.

**Architecture :** on réutilise ce qui existe : `happy_outils.briefing_du_matin` (texte), `happy_emploi.journee/montrer_journee` (briefing visuel), `happy_devoirs` (devoirs et notes) et `happy_proactif.niveau()` (HAPPY se tait en réunion ou en jeu). Un seul nouveau module, `happy_matin.py`, compose le point du matin et le déclenche une fois par jour.

**Technologies :** Python 3 (stdlib), threads démons comme les autres modules, tests `tests/suites/*.py` avec sortie attendue.

**Spec :** les messages de Flo du 19/12 : « pousser au top l'assistant perso », « atteindre le niveau de jarvis », briefing du matin et rappels proposés sur la carte de décision.

## Contraintes globales
- Le projet s'appelle HAPPY. Aucune référence à JARVIS dans le code ni dans l'interface.
- Aucune donnée inventée : une journée vide est dite vide, une source indisponible est omise.
- HAPPY ne fait seul que ce qui se défait ; ici tout est en lecture ou parlé.
- Fins de ligne : LF pour les nouveaux .py ; CHANGELOG en CRLF.
- Tests : `tests/lancer.py <suite>` ; la sortie est figée avec `--maj-attendus` après vérification du diff.

## Points d'attention pour la relecture
1. Si HAPPY démarre à 10 h 55 puis que le PC sort de veille à 11 h 05, le point du matin ne doit sortir qu'une fois, et pas après 11 h.
2. En réunion ou en jeu plein écran, le point du matin attend (via `happy_proactif.differer`) au lieu de parler par-dessus.
3. Le week-end ou pendant les vacances, il n'y a pas de cours : il le dit en une phrase (« Pas de cours, vacances jusqu'au … ») au lieu d'une liste vide.
4. Si EcoleDirecte n'est pas relié, aucune mention des devoirs ni des notes.
5. Si la météo est injoignable, le point continue sans elle.

---

### Tâche 1 : le point du matin, en phrases courtes et au courant de l'école

**Fichiers :**
- Créer : `happy_matin.py`
- Modifier : `happy_emploi.py` (`enregistrer` charge happy_matin), `build_web.bat`, `HappyWeb.spec`
- Test : `tests/suites/t_emploi.py`, section 14

**Interfaces :**
- Produit : `point_du_matin(maintenant=None) -> str`, c'est-à-dire des phrases parlables :
  1. salutation avec prénom ;
  2. météo (`_core.prevision_meteo(None, "aujourd'hui")`), si elle répond ;
  3. cours (« 3 cours aujourd'hui : tu commences à 8 h, SLAM en B204, et tu finis à 16 h. ») ou vacances (« Pas de cours : vacances jusqu'au lundi 4 janvier. ») ou week-end (« Pas de cours aujourd'hui. ») ;
  4. ce qui est à rendre aujourd'hui (non fait) ;
  5. les nouvelles notes des 24 dernières heures ;
  6. les rendez-vous de l'agenda perso et de HAPPY, hors cours et devoirs, 3 au plus.
- Consomme : `happy_emploi.journee(jour, now)` et `happy_devoirs.devoirs()/notes()`.

- [ ] Test, section 14 : un jour de cours avec 1 devoir et 1 note d'hier (avec un faux serveur EcoleDirecte), puis un jour de vacances, puis sans EcoleDirecte. On vérifie les phrases exactes.
- [ ] Écrire `point_du_matin`, lancer `t_emploi`, regarder le diff, figer, commit.

### Tâche 2 : déclenchement automatique, une fois par jour

**Fichiers :** `happy_matin.py`, test section 14.

**Interfaces :**
- `doit_parler(maintenant, cfg) -> bool` renvoie vrai si `matin_auto` (par défaut True), si l'heure est entre `matin_debut` (« 06:00 ») et 11:00, et si `matin_dernier` n'est pas aujourd'hui.
- `lancer_matin(maintenant=None, dire=True) -> str` : écrit `matin_dernier`, ouvre `montrer_journee(aujourd'hui)` et parle (ou `happy_proactif.differer` si `niveau()` n'est pas « normal »).
- Une boucle toutes les 30 s attend 20 s après le démarrage (pour laisser l'emploi du temps se lire), puis vérifie `doit_parler`.
- Phrases : « fais-moi le point », « briefing », « point du matin » donnent `point_du_matin()` et ouvrent le briefing (intercepteur, avant l'IA). « désactive le point du matin » met `matin_auto` à False.

- [ ] Tests : 10 h 55 parle, puis 11 h 05 le même jour ne parle pas ; 7 h le lendemain parle ; 12 h ne parle pas ; jeu en cours, le point est différé ; « fais-moi le point » donne la même phrase ; « désactive le point du matin » le coupe.
- [ ] Coder, tester, figer, commit.

### Tâche 3 : le soir, préparer demain

**Fichiers :** `happy_devoirs.py` (`rappel_veille`), test section 13.
- `rappel_veille` ajoute le premier cours du prochain jour de classe s'il existe : « Demain tu commences à 8 h : SLAM en B204. »
- Le rappel part même sans devoir s'il y a cours le lendemain (une fois par jour, clé `veille|date`), mais jamais pendant les vacances sauf la veille de la rentrée.

- [ ] Tests : veille avec devoirs et cours, veille sans devoir, vendredi soir en période de cours, et un soir de vacances : rien, sauf la veille de la reprise.
- [ ] Coder, tester, figer, CHANGELOG, suite complète, commit, zip.

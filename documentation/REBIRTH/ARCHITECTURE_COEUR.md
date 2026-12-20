# Le cœur de HAPPY, découpé (9.6)

`happy.py` faisait 6 140 lignes. Il en fait maintenant environ 1 900. Le reste vit dans sept modules au nom clair :

| Module | Rôle | Lignes | Fonctions |
|---|---|---|---|
| `happy.py` | Version, réglages (`CONFIG`), branchement des modules, analyse des commandes (`traiter_commande`), boucle principale | ~1 900 | |
| `happy_ia.py` | Appels à l'IA : modèles Groq, remplacement automatique, bascule entre services, économie de jetons | ~950 | 55 |
| `happy_conversation.py` | Conversation avec l'IA, mémoire du fil, choix et exécution des outils | ~1 020 | 76 |
| `happy_voix.py` | Parler, écouter, niveaux audio, lecture en flux | ~1 340 | 64 |
| `happy_commandes.py` | Commandes du PC, météo, devises, minuteurs | ~520 | 31 |
| `happy_personnalite.py` | Salutations, répliques, briefing, petite conversation | ~210 | 13 |
| `happy_surveillance.py` | Alertes spontanées (batterie, disque, charge…) | ~170 | 8 |
| `happy_demarrage.py` | Détection de crash, mode sans échec, mises à jour | ~260 | 14 |

## La règle qui rend le découpage sûr

L'état de HAPPY (réglages, historique, modules branchés, variables globales) reste dans `happy.py`.
Le code déplacé y accède par `_core.NOM`, où `_core` est le module `happy` lui-même. Conséquences :

- `happy.parler`, `core.creer_completion`, etc. restent valables : `happy.py` réimporte chaque fonction déplacée.
- Quand un module ou un test remplace une fonction (`core.parler = ...`, `j.notifier = ...`), le code déplacé
  utilise bien le remplaçant, exactement comme avant.
- Aucune variable n'a été dupliquée : une écriture `_core.X = ...` modifie la seule copie, celle de `happy.py`.

Le déplacement a été fait par un outil (analyse de l'arbre syntaxique et des portées Python), pas à la main.
Les 69 suites de tests donnent les mêmes résultats avant et après.

## Pour la suite

- Une nouvelle fonction liée à la voix va dans `happy_voix.py`, une commande du PC dans `happy_commandes.py`, etc.
- Dans ces modules, toute référence à l'état ou à une fonction de HAPPY s'écrit `_core.NOM`.
- Un nouveau module doit être ajouté à la liste de `build_web.bat` et aux `hiddenimports` de `HappyWeb.spec`.

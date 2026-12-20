# HAPPY REBIRTH — Phase 1.3 : Guardian central

## Objectif
Introduire un contrôle transversal déterministe, indépendant des modèles IA,
et une traçabilité minimale des décisions liées aux outils.

## Fichiers ajoutés
- `happy_guardian.py` : point de contrôle, journal d'audit borné, décisions et suivi des résultats.
- `happy_permissions.py` : rôles, classification des risques et politique d'autorisation.
- `tests/guardian/test_guardian.py` : tests unitaires ciblés.

## Intégrations
- `happy.py::_executer_appel_outil` consulte le Guardian avant l'appel d'un outil. Les refus distants et invités sont appliqués par le Guardian en plus des contrôles historiques.
- `happy.py::_executer_appel_outil` journalise le résultat et la durée sans conserver les valeurs des arguments.
- `happy_mcp.py::_appel` journalise la mise en attente d'un outil MCP sensible.
- `happy_mcp.py::confirmer` ne lance l'outil sensible qu'après le mécanisme de confirmation explicite existant et une validation positive du Guardian.

## Politique actuelle
- Les outils de lecture explicitement répertoriés sont classés `read`.
- Les outils inconnus sont refusés par défaut.
- Les sessions distantes sont limitées à `OUTILS_DISTANT`.
- Une voix invitée ne peut effectuer que des lectures.
- Les écritures et actions restent soumises aux protections propres à leurs modules.
- Les outils critiques sont signalés comme exigeant une confirmation métier. Le Guardian ne remplace pas les confirmations détaillées déjà présentes dans Happy.

## Journal
Le fichier `guardian_audit.jsonl` est écrit dans le dossier de données HAPPY (`~/.happy` ou emplacement configuré par `happy_chemins`).
Il ne contient pas les valeurs des arguments ni les secrets, seulement les noms d'outils et les clés d'arguments. Le journal est borné à environ 1 Mo avec une rotation simple vers `.1`.

## Tests réalisés
- Compilation syntaxique de `happy.py`, `happy_mcp.py`, `happy_guardian.py`, `happy_permissions.py`, `happy_python_isole.py` et `happy_passerelle.py`.
- 8 tests unitaires Guardian/permissions réussis sous Linux.

## Limites connues
- Validation d'intégration Windows non réalisée dans cet environnement.
- Le Guardian est une première couche de contrôle et d'audit, pas une frontière de sécurité OS.
- Les outils métier doivent continuer à appliquer leurs propres confirmations et contrôles d'accès. Une prochaine étape devra inventorier chaque outil et formaliser sa classification exacte plutôt que s'appuyer sur les préfixes.
- La protection du journal dépend encore des permissions du dossier utilisateur ; un mécanisme anti-altération plus fort n'est pas revendiqué.
- La politique de voix invitée conserve le principe restrictif historique : lecture seule.

## Retour arrière
Pour annuler cette phase, restaurer `happy.py` et `happy_mcp.py` depuis la sauvegarde de la version précédente, puis retirer `happy_guardian.py`, `happy_permissions.py`, `tests/guardian/` et ce document. Aucun fichier de données utilisateur n'est migré ou supprimé par cette phase.

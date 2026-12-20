# HAPPY REBIRTH — Phase 1.4 : permissions centralisées

## Objectif

Ajouter une politique de permissions déterministe, persistante et révocable, sans
modifier les confirmations métier existantes ni élargir les accès distants.

## Modifications

- `happy_permissions.py` : règles par rôle (`owner`, `guest`, `remote`, `agent`, `system`), refus explicites, autorisations précises et autorisations temporaires.
- `happy_guardian.py` : façade applicative pour configurer, lister et révoquer les permissions ; les changements sont tracés dans le journal Guardian.
- `happy.py` : enregistrement du registre réel `OUTILS_DISPONIBLES` pour qu'une permission ne puisse pas être créée pour un outil inexistant.
- `tests/permissions/test_permissions_phase14.py` : tests de la nouvelle politique.

## Politique

- Les outils inconnus ne peuvent pas recevoir de permission.
- Les invités restent en lecture seule.
- Les sessions distantes restent bornées par `OUTILS_DISTANT`. Les outils distants historiques d'écriture (par exemple l'ajout de notes) restent utilisables lorsqu'ils figurent dans cette liste ; cela évite une régression de compatibilité.
- Les agents sont en lecture seule par défaut dans l'API de politique. Une autorisation explicite et limitée peut être créée par le propriétaire pour un outil non critique.
- Les outils critiques conservent leur confirmation métier et ne peuvent pas être accordés aux rôles agent/invité/distant.
- Un refus explicite est prioritaire sur toute autorisation positive.
- Les autorisations temporaires expirent au plus tard après 24 heures.
- Les changements et révocations nécessitent `actor_role="owner"` et `owner_confirmed=True`.

## Persistance

Les règles sont stockées dans `permissions.json` sous le dossier de données HAPPY.
L'écriture est atomique (fichier temporaire puis remplacement) et les permissions
POSIX du fichier sont réglées à `0600` lorsque le système le permet. Ce fichier ne
contient aucun secret.

## API applicative

La façade `happy_guardian` expose :
- `configurer_permission(role, tool, access, actor_role="owner", owner_confirmed=False)`
- `accorder_temporaire(role, tool, duree_secondes, actor_role="owner", owner_confirmed=False)`
- `revoquer_permission(role, tool, actor_role="owner", owner_confirmed=False)`
- `lister_permissions()`

Ces fonctions ne sont pas ajoutées au catalogue des outils IA. Elles ne doivent
pas être exposées directement à un modèle ou à un plugin non fiable : le booléen
`owner_confirmed` doit provenir d'une future interface de confirmation contrôlée
par l'application, et non d'une valeur fournie par le modèle.

## Tests exécutés

- 9 tests de permissions phase 1.4 réussis.
- 7 tests Guardian phase 1.3 réussis.
- 5 tests coffre API phase 1.1 réussis.
- 2 tests ciblés Sandbox phase 1.2 réussis.
- `compileall` sur le projet réussi.

Les tests sont des tests unitaires/fonctionnels sous Linux. Ils ne constituent pas
une validation Windows réelle ni un test de sécurité système.

## Limites connues

- Les permissions sont actuellement définies par rôle, pas par identité de compte individuelle : le dépôt ne fournit pas encore un identifiant d'utilisateur authentifié commun à Desktop, Mobile et aux futurs clients Web.
- L'API du rôle `agent` est disponible et testée, mais tous les chemins d'exécution internes de `happy_agent.py` ne sont pas encore reliés à cette identité de rôle. Il ne faut donc pas considérer la restriction agent comme appliquée à tous les chemins tant que cette intégration n'est pas terminée.
- Il n'existe pas encore d'écran de gestion des permissions. La modification est disponible via l'API Python de confiance uniquement.
- Le booléen `owner_confirmed` est un garde-fou applicatif, pas une preuve cryptographique d'identité.
- La sécurité du fichier de permissions dépend aussi des droits du dossier de données et du compte système.

## Retour arrière

Restaurer `happy.py`, `happy_permissions.py` et `happy_guardian.py` depuis l'archive
précédente, puis retirer `tests/permissions/` et ce document. Le fichier utilisateur
`permissions.json` n'est pas supprimé automatiquement.

# HAPPY REBIRTH — Phase 7.1 : identité et isolation

## Objectif

Poser le socle multi-utilisateur de la plateforme : espaces, utilisateurs, sessions, contexte de requête
obligatoire et stockage cloisonné. **Aucun port réseau n'est ouvert** et l'application locale n'est pas modifiée.

## Modifications

- `happy_plateforme.py` (nouveau, bibliothèque standard seule) : identifiants, `ContexteRequete`, `RegistreIdentite`,
  `StockageEspace`, `MagasinDocuments`, `autoriser`, `migrer_donnees_locales`.
- `tests/plateforme/test_plateforme_phase71.py` (nouveau) : 37 tests.
- Aucun fichier existant n'est touché. Le module n'importe ni `happy.py`, ni `happy_serveur.py`, ni `happy_profils.py`,
  ni `happy_permissions.py`, et n'utilise aucun fichier de `~/.happy`.

## Fonctionnement

- **Identifiants** : `esp_`, `usr_`, `ses_`, `doc_` + 32 caractères hexadécimaux (128 bits). Validation stricte (`fullmatch`).
- **Contexte** : `RegistreIdentite.contexte_pour(jeton)` est le seul point qui en crée un. Il est immuable, non dérivable,
  non copiable, non sérialisable, et expire avec la session. Le rôle est relu en base à chaque requête : retirer un membre ou
  changer son rôle agit immédiatement. L'espace vient de la session, jamais d'un paramètre du navigateur.
- **Sessions** : liées à un espace, durée bornée (60 s à 30 jours, 12 h par défaut), révocables, révoquées aussi quand on retire
  le membre ou désactive l'utilisateur/l'espace. Seul le SHA-256 du jeton est stocké.
- **Mots de passe** : scrypt (N=2^15, r=8, p=3, sel aléatoire), paramètres conservés dans le condensat. 12 à 512 caractères.
  Connexion : même erreur et même durée de calcul que l'utilisateur existe ou non.
- **Stockage** : `<racine>/espaces/<espace_id>/…`. La racine est un paramètre obligatoire (pas de valeur par défaut).
  Refus de : chemin absolu, `..`, lecteur Windows, antislash, caractères de contrôle, noms réservés Windows, équivalents
  Unicode pleine chasse, et lien symbolique qui sort de l'espace. Écriture atomique.
- **Documents** : enveloppe JSON avec `espace_id`, revérifié à la lecture. Un identifiant connu ou deviné d'un autre espace
  donne « introuvable » (même message qu'un identifiant inexistant). Les collections `cles_api`, `outils`, `permissions`
  sont réservées au propriétaire.
- **Rôles** : `proprietaire` (tout), `membre` (lire/écrire/supprimer), `lecteur` (lire). Tout le reste est refusé.
- **Migration** : `migrer_donnees_locales(stockage, ctx, source, fichiers, confirme=False)`. Propriétaire obligatoire, liste
  explicite de fichiers, `confirme=True` obligatoire (sinon simple plan). Copie vers `import_local/`, sans écraser,
  source intacte. Clés, jetons, mots de passe, permissions, profils, appareils, cookies, sessions : jamais importés.

## Limites connues (volontaires pour 7.1)

- Le sceau du contexte protège contre les erreurs et les données de requête, pas contre du code hostile déjà dans le
  processus (plugins : isolés en 7.5).
- Pas encore de limitation de tentatives de connexion, de quotas ni de journal d'audit (7.2).
- Un contexte expire avec sa session : les missions asynchrones de longue durée auront un contexte dédié (7.4).
- Les opérations d'administration (créer espace/utilisateur, ajouter un membre) sont de confiance : l'API publique ne les
  exposera qu'après sa propre vérification.
- Rien n'est encore branché sur le cœur IA (`CTRL`, `CODE`, `SYS`, `TEL`) : c'est le rôle de 7.3 et 7.4.

## Tests exécutés

`python -X utf8 tests/plateforme/test_plateforme_phase71.py` : 37 tests réussis (environ 35 s, à cause de scrypt).
Couverts : deux espaces qui ne se lisent/modifient/suppriment pas même en connaissant l'identifiant, refus sans contexte,
contexte expiré, traversée de chemins, liens symboliques, rôles, expiration et révocation de session, mots de passe et
jetons absents de la base, migration opt-in, absence de réseau et d'import de l'application locale.

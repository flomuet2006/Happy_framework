# HAPPY REBIRTH — Phase 7.2 : API plateforme

## Objectif

Fournir l'API serveur (Python, bibliothèque standard) utilisée plus tard par le site Web et l'application Desktop,
authentifiée, limitée et sans aucun lien avec l'API locale du poste.

## Modifications

- `happy_plateforme_api.py` (nouveau) : `ApiPlateforme` (logique pure, testable sans réseau), `creer_serveur` (transport HTTP fin).
- `happy_plateforme.py` : ajout de `StockageEspace.octets_utilises(ctx)` pour les quotas (seule modification de 7.1).
- `tests/plateforme/test_plateforme_api_phase72.py` (nouveau) : 28 tests.
- Aucun fichier de l'application locale n'est touché.

## Routes (préfixe `/api/v1`)

| Route | Rôle |
|---|---|
| `GET /sante` | sans authentification : `{"ok": true}` |
| `POST /session` | `{identifiant, mot_de_passe, espace_id[, duree_s]}` → jeton (seule route de connexion) |
| `DELETE /session` | révoque la session courante |
| `GET /moi` | utilisateur, espace, rôle, expiration |
| `GET/POST /documents/{collection}` | liste / création (`{"donnees": ...}`) |
| `GET/PUT/DELETE /documents/{collection}/{id}` | lecture / mise à jour / suppression |
| `GET /fichiers?dossier=` , `GET/PUT/DELETE /fichiers/{chemin}` | fichiers de l'espace |

## Règles de sécurité

- **Table de routes fermée** : tout chemin hors `/api/v1/` est 404. Le module n'importe ni `happy.py`, ni `happy_serveur.py`,
  ni `happy_mobile.py` : aucun accès à l'API locale.
- **Authentification** : `Authorization: Bearer <jeton>` (pas de cookie, donc pas de CSRF). Sans jeton valide : 401, même pour une
  route inconnue. Le contexte vient de la session ; un `espace_id` / `tenant_id` envoyé en en-tête, paramètre ou corps est ignoré.
- **Connexion** : même réponse pour identifiant inconnu, mauvais mot de passe ou espace non autorisé. Blocage après
  10 échecs par identifiant et 20 par adresse (fenêtre 15 min, `Retry-After`). 4 calculs scrypt simultanés au plus (sinon 503).
- **Limites** : 120 requêtes/min par session, 600/min par adresse, corps 8 Mio, quota 500 Mio par espace, `Transfer-Encoding` refusé,
  délai de 15 s par connexion. Tout est réglable dans `ConfigApi`.
- **Erreurs** : JSON uniforme `{"erreur": {"code", "message"}}` avec des messages fixes (jamais de texte du client, jamais de trace).
  Une erreur interne donne un numéro de référence, journalisé.
- **Journal d'audit** (`chemin_audit`) : connexions, échecs, blocages, déconnexions, créations/suppressions. Jamais de mot de passe,
  de jeton, d'identifiant saisi (empreinte seulement) ni de contenu.
- **CORS** : désactivé par défaut ; liste blanche d'origines exactes (`origines_autorisees`), jamais `*`.
- **Réseau** : `creer_serveur` écoute en `127.0.0.1` ; toute autre adresse exige `exposer=True` (à n'utiliser que derrière un proxy HTTPS).
  Optionnel : `hotes_autorises` (contrôle de `Host`) et `en_tete_adresse` (adresse réelle donnée par un proxy de confiance).

## Limites connues

- Compteurs de limitation en mémoire d'un seul processus (pas partagés entre plusieurs instances).
- Pas d'inscription publique ni de gestion des membres par l'API (opérations de confiance côté `RegistreIdentite`).
- Un blocage par identifiant peut être provoqué par un tiers (compromis classique, à revoir avec une vérification anti-robot en 7.8).
- Le quota recompte l'espace à chaque écriture (suffisant pour le prototype ; index à prévoir si les espaces grossissent).
- HTTPS et exposition publique : revue dédiée en 7.8.

## Lancer en local (exemple)

```python
import happy_plateforme as pf, happy_plateforme_api as api
reg = pf.RegistreIdentite("donnees_plateforme/identite.db")
stock = pf.StockageEspace("donnees_plateforme/espaces")
srv = api.creer_serveur(api.ApiPlateforme(reg, stock, api.ConfigApi(chemin_audit="donnees_plateforme/audit.jsonl")), "127.0.0.1", 8787)
srv.serve_forever()
```

## Tests exécutés

`python -X utf8 tests/plateforme/test_plateforme_api_phase72.py` : 28 tests réussis (~15 s) ; 7.1 : 37 tests réussis.

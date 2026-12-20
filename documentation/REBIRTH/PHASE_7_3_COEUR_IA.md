# HAPPY REBIRTH — Phase 7.3 : cœur IA partagé

## Objectif

Un code IA commun ; clés, modèles, coûts et limites propres à chaque espace.

## Correctif de sécurité (défaut présent en 7.2)

La route `/fichiers` donnait accès au dossier interne `docs/`. Un **lecteur** pouvait lire les collections réservées
au propriétaire (`cles_api`, `permissions`, `outils`) et un **membre** pouvait les écraser. Les dossiers `docs/` et
`ia/` sont maintenant refusés par `/fichiers` (403).
Conséquence : les fichiers copiés par la migration (`import_local/`) restent accessibles, rien d'autre ne change.

## Modifications

- `happy_plateforme_ia.py` (nouveau) : `Coffre` (AES-256-GCM), `CoeurIA` (réglages, limites, coûts, appel).
- `happy_plateforme_api.py` : routes `/ia/...` (actives seulement si `ia=` est fourni) et correctif ci-dessus.
- `requirements-plateforme.txt` : ajoute `cryptography` (gratuit, open source) pour la plateforme seulement.
- L'application locale n'est pas touchée.

## Choix

- Chaque espace apporte sa propre clé. Pas de clé partagée du serveur.
- Fournisseurs : Groq, Mistral, Gemini, OpenRouter ; adresses fixes, redirections refusées.
- Modèle choisi côté serveur selon la tâche (classement de `happy_ai_router`), sinon le modèle `defaut`.
- Limites par jour (requêtes, jetons) et budget par mois, réservés avant l'appel. Jour et mois en heure UTC.
- Coût calculé avec les tarifs saisis par le propriétaire. Sans tarif : coût inconnu, et budget = refus.

## Limites connues

- La collection `documents/cles_api` (7.1) existe toujours et n'est PAS chiffrée : les clés IA vont dans `/ia/cles`.
- Pas de flux mot à mot, pas d'outils (7.5), pas de conversation enregistrée (7.4).
- Pas de bascule automatique vers un autre fournisseur.
- Verrous en mémoire : un seul processus serveur.
- La clé maître est à sauvegarder à part. Perdue : les clés des espaces sont à ressaisir.
- L'API n'est pas un serveur public (HTTPS et revue en 7.8).

## Lancer en local

Créer la clé maître une seule fois et la garder hors du dossier de données :

    python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"

La mettre dans la variable d'environnement `HAPPY_PF_CLE_MAITRE`, puis :

```python
import os, happy_plateforme as pf, happy_plateforme_api as api, happy_plateforme_ia as ia
reg = pf.RegistreIdentite("donnees_plateforme/identite.db")
stock = pf.StockageEspace("donnees_plateforme/espaces")
coeur = ia.CoeurIA(stock, ia.Coffre(os.environ.get("HAPPY_PF_CLE_MAITRE", "")))
api.creer_serveur(api.ApiPlateforme(reg, stock, ia=coeur), "127.0.0.1", 8787).serve_forever()
```

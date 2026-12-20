# HAPPY REBIRTH — Phase 7.4 : mémoire et missions

## Objectif

Conversations, souvenirs, pièces jointes et missions conservés sur disque et cloisonnés par espace, avec reprise
après redémarrage.

## Modifications

- `happy_plateforme_memoire.py` (nouveau) : `Memoire`, `Missions`.
- `happy_plateforme.py` : ajout de `RegistreIdentite.contexte_mission` (seule modification).
- `happy_plateforme_api.py` : nouvelles routes ; le dossier interne `pj/` est fermé à `/fichiers`.
- L'application locale n'est pas touchée. Aucune nouvelle dépendance.

## Fonctionnement

- Une question et sa réponse sont enregistrées ensemble. Si l'IA échoue, rien n'est ajouté.
- Les souvenirs sont ajoutés à la main et joints à chaque demande (8 000 caractères au plus, les plus récents).
- Historique envoyé à l'IA : 30 messages et 30 000 caractères au plus.
- Pièces jointes : 2 Mio. L'IA ne lit que les fichiers texte (40 000 caractères par message).
- Mission : 1 à 10 étapes, faites l'une après l'autre. 3 tentatives sur une panne passagère.
- Après un redémarrage, la mission reprend à la première étape sans résultat.
- Membre retiré ou compte désactivé : la mission s'arrête. Une simple déconnexion ne l'arrête pas.

## Limites connues

- Une coupure pendant une étape la rejoue : elle peut être facturée deux fois.
- Un seul processus serveur et un seul exécuteur : les missions passent une par une, tous espaces confondus.
- Une limite du jour atteinte met la mission en échec ; il faut la relancer.
- Pas de PDF ni d'images lus par l'IA, pas d'outils (7.5).
- Les conversations et souvenirs sont en clair sur le disque du serveur (seules les clés sont chiffrées).

## Lancer en local

Comme en 7.3 (variable `HAPPY_PF_CLE_MAITRE`), puis :

```python
import os, happy_plateforme as pf, happy_plateforme_api as api
import happy_plateforme_ia as ia, happy_plateforme_memoire as mem
reg = pf.RegistreIdentite("donnees_plateforme/identite.db")
stock = pf.StockageEspace("donnees_plateforme/espaces")
coeur = ia.CoeurIA(stock, ia.Coffre(os.environ.get("HAPPY_PF_CLE_MAITRE", "")))
memoire = mem.Memoire(stock, coeur)
missions = mem.Missions(memoire, reg, "donnees_plateforme/missions.db")
missions.demarrer()
serveur = api.creer_serveur(api.ApiPlateforme(reg, stock, ia=coeur, memoire=memoire, missions=missions),
                            "127.0.0.1", 8787)
serveur.serve_forever()
```

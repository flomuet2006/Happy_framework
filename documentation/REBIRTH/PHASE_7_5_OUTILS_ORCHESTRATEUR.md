# HAPPY REBIRTH — Phase 7.5 : outils, plugins, orchestrateur

## Objectif

Un catalogue d'outils commun ; activation, permissions et validations propres à chaque espace.

## Modifications

- `happy_plateforme_outils.py` (nouveau) : `Outil`, `Catalogue`, outils de base, `Orchestrateur`.
- `happy_plateforme_ia.py` : `discuter` accepte les outils et leurs résultats, venant de l'orchestrateur seulement.
- `happy_plateforme_api.py` : routes `/outils` et `/approbations`.
- L'application locale et `happy_orchestrateur.py` ne sont pas touchés. Aucune nouvelle dépendance.

## Règles

- Aucun outil actif par défaut. Seul le propriétaire active les outils.
- Outils : heure, calcul, souvenirs (lire, ajouter, supprimer), tâches (lister, ajouter, supprimer).
- Supprimer demande toujours une validation. Le propriétaire peut l'imposer sur n'importe quel outil.
- Validation : par le propriétaire ou l'auteur de la demande ; une seule fois ; 24 h.
- 4 tours d'outils et 8 appels au plus par demande.
- Conversations et missions passent par l'orchestrateur. `/ia/discussion` reste sans outils.

## Ajouter un plugin

Un fichier Python sur le serveur, qui déclare `OUTILS` :

```python
from happy_plateforme_outils import Outil

def bonjour(ctx, nom):
    return "Bonjour " + nom

OUTILS = (Outil("bonjour", "Salue quelqu'un.", bonjour, (("nom", "prénom"),)),)
```

Puis au démarrage : `catalogue.charger_plugin("mon_plugin")`. Un plugin est du code de confiance :
il a les droits du serveur. Les plugins envoyés par des clients ne sont pas pris en charge.

## Limites connues

- Pas d'outil web, mail ou fichiers PC.
- Chaque tour d'outil compte comme une requête dans la limite du jour.
- Le modèle choisi doit savoir appeler des outils.
- Une étape de mission rejouée après une coupure peut refaire ses actions non sensibles.
- Une mission n'attend pas la validation : l'étape se termine, l'action reste à valider.

## Lancer en local

Comme en 7.4, en remplaçant la création de la mémoire :

```python
import happy_plateforme_outils as out
catalogue = out.Catalogue()
orchestrateur = out.Orchestrateur(coeur, stock, catalogue)
memoire = mem.Memoire(stock, orchestrateur)
catalogue.ajouter(*out.outils_de_base(memoire))
missions = mem.Missions(memoire, reg, "donnees_plateforme/missions.db")
missions.demarrer()
api.creer_serveur(api.ApiPlateforme(reg, stock, ia=coeur, memoire=memoire, missions=missions,
                  orchestrateur=orchestrateur), "127.0.0.1", 8787).serve_forever()
```

# Registre unique des outils

`happy_registre.py` déclare, pour chacun des 110 outils de HAPPY, son niveau de risque et sa règle de confirmation. Le Guardian (`happy_permissions.classify_tool`) lit ce registre en priorité. Le répartiteur (`happy.py`, `_executer_appel_outil`) applique la règle juste après le Guardian.

| Règle | Effet | Exemples |
| --- | --- | --- |
| `aucune` | L'outil s'exécute directement | lire_notes, ajouter_tache, ouvrir_site |
| `module` | Le module a déjà son propre « oui » déterministe | demander_alimentation, preparer_publication, proposer_plan |
| `oui` | L'appel est mis en attente avec la description exacte de l'action, puis exécuté après ton « oui » | envoyer_mail_brouillon, supprimer_note, oublier_souvenir, creer_routine |
| `interne` | L'IA ne peut pas l'appeler | eteindre_pc, ouvrir_projet, lancer_playlist |

## Règles du « oui »

- Il est reconnu par une expression régulière sur ton message, jamais par le modèle.
- Il doit être ton message suivant : tout autre message abandonne l'action en attente.
- Il doit venir du même canal, PC ou téléphone/Telegram, et dans les 5 minutes.
- Il est refusé s'il vient d'une voix inconnue en mode invité.
- Une tâche agent (plan, mode Travail) ne peut pas utiliser un outil à « oui ».

## Autres protections ajoutées

- Une routine lancée depuis le téléphone ne peut plus éteindre le PC. Pour cela, il y a le bouton dédié, qui demande confirmation.

## Ajouter un outil

Déclare-le dans `OUTILS` de `happy_registre.py`. La suite `tests/suites/t_registre.py` échoue si un outil annoncé à l'IA n'y est pas déclaré.

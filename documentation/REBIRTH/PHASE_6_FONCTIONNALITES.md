# HAPPY REBIRTH — Phase 6 : évolution fonctionnelle

## Phase 6.1 livrée — gestion des plugins MCP

- Les serveurs MCP configurés apparaissent maintenant dans une liste, avec
  leur état, le nombre d'outils disponibles, les erreurs éventuelles et leur
  autorisation éventuelle depuis le téléphone.
- Depuis cette liste, l'utilisateur peut activer ou désactiver un serveur, ou
  retirer sa configuration. Activer un serveur demande une confirmation, car
  il peut démarrer un programme local ou contacter une adresse distante.
- La configuration détaillée reste modifiable dans l'éditeur existant. Les
  serveurs intégrés ne peuvent pas être supprimés, mais peuvent être désactivés.
- Les outils MCP continuent de passer par le registre des outils, les
  permissions et le Guardian. Les actions MCP sensibles exigent toujours une
  confirmation explicite. Ce mécanisme de plugin s'appuie sur le protocole MCP
  et ses processus/serveurs dédiés ; il n'importe pas du code Python arbitraire
  dans le processus principal de HAPPY.

## Phase 6.2 livrée — catalogue des outils et permissions par profil

- Les réglages affichent un catalogue filtrable des outils effectivement
  disponibles, avec leur description et leur niveau de risque.
- Pour le propriétaire, l'invité, le téléphone et l'agent, le propriétaire peut
  ajouter un refus ciblé ou rétablir la politique par défaut. Chaque changement
  demande une confirmation dans l'interface et reste limité aux outils présents
  dans le registre réel de HAPPY.
- Les refus existants, les autorisations explicites et temporaires sont
  présentés dans le catalogue. Le panneau ne crée pas d'autorisation d'écriture
  ou d'action et ne peut pas écarter une confirmation métier obligatoire.
- Le registre de permissions est actualisé quand les outils MCP sont ajoutés ou
  retirés, pour que les outils des plugins restent réglables eux aussi.

## Capacités déjà présentes dans le projet

La feuille de route Phase 6 énumérait également le gestionnaire d'outils, la
navigation contrôlée, l'analyse de fichiers, l'interaction avec le système,
la voix et les automatisations. Le dépôt possède déjà des modules dédiés à ces
fonctions (`happy_permissions.py`, `happy_navigateur.py`, `happy_fichiers.py`,
`happy_pc.py`, les moteurs vocaux, `happy_auto.py` et `happy_routines.py`). Les
améliorations de ces domaines seront traitées comme des chantiers ciblés plutôt
que comme des doublons.

## Suite proposée

6.3 — audit et amélioration ciblée de la navigation contrôlée.

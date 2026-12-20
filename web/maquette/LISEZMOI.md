# Maquette de la nouvelle interface

Prototype cliquable, construit à côté de l'interface actuelle. Il ne parle pas au serveur de HAPPY : les données sont
inventées, rien n'est envoyé ni exécuté. Seul le micro est réel, si tu l'autorises, pour que le noyau suive ta voix.

## L'ouvrir

- Dans HAPPY : lien « Essayer la nouvelle interface » en bas du menu de gauche (adresse `/maquette/index.html`).
- Sans HAPPY : double-clic sur `index.html` (Chrome ou Edge). Tout tient dans ce seul fichier.

## Ce qu'elle montre

- **Trois états** autour d'un seul noyau : Repos (noyau + widgets), Conversation (voix d'abord), Travail (panneaux).
  On passe de l'un à l'autre tout seul : toucher le noyau ou taper une lettre ouvre la conversation, Échap revient
  au repos, une demande sur le PC ouvre les panneaux, et 2 minutes sans rien ramènent au repos.
- **Noyau réactif** : la couronne de barres est le spectre de la voix (le micro quand tu parles, la voix de HAPPY
  quand il répond). Couleur et vitesse changent selon l'état : écoute, réflexion, réponse.
- **Cartes vivantes** dans les réponses : minuteur qui décompte, météo, demande d'autorisation MCP, résultats de fichiers.
- **Ctrl+K** : palette de commandes avec recherche sans accents.
- **Centre d'activité** : tâches de fond avec progression et historique.
- **Mode économie** : 15 images/s sans particules quand le PC rame ; arrêt complet quand la fenêtre est cachée.
- **Sessions** avec « Bifurquer ici » sur chaque réponse.
- **Mobile** : la même interface se range en une colonne.

Essais à faire : « Lancer la démo », ou écrire « minuteur 1 min », « météo », « cherche le devis », « mon PC rame ».

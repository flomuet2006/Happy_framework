# HAPPY REBIRTH — Phase 3 : orchestrateur agentique

## Phase 3.1 livrée — registre central du cycle de vie

- happy_orchestrateur.py fournit un registre commun, en mémoire, des tâches
  agentiques suivies par Happy.
- Le registre reçoit l'état et la progression des missions en arrière-plan et
  des plans/travaux soumis à validation. Il expose un instantané au démarrage
  et un endpoint local authentifié /api/orchestrateur.
- Les moteurs existants restent responsables de leur exécution. Le registre
  central ne lance pas d'outil, ne contourne pas le Guardian et ne change pas
  les validations humaines.
- Les données de travail et les rapports ne sont pas copiés dans le registre ;
  il garde seulement un titre court, un état, une étape et des compteurs.
- Ce registre n'est pas encore persistant et ne sait pas reprendre une tâche
  après fermeture. La reprise et la persistance appartiennent aux étapes
  suivantes de la phase 3.
- happy_orchestrateur.py est déclaré dans PyInstaller afin qu'il soit chargé
  aussi dans l'application compilée.

## Étapes suivantes

## Phase 3.2 livrée — contrats communs agents, outils et modèles

- `happy_orchestrateur` fournit un point commun pour choisir le modèle d'une
  tâche à partir du routeur IA, ou respecter un modèle explicitement imposé.
- Les appels de planification, rédaction, vérification et les missions
  utilisent ce point commun. Les limites, reprises et contrôles du cœur IA
  restent en place. Les appels directs à un fournisseur gardent le fournisseur
  demandé et ajoutent leurs mesures de performance.
- Chaque outil appelé par un agent reçoit un périmètre temporaire précis,
  transmis jusqu'au Guardian, y compris dans les exécutions parallèles.
- Une étape de plan n'exécute que son outil validé après le « oui » de
  l'utilisateur. En mode travail, les demandes d'autorisation d'action déjà
  présentes restent actives. Les opérations critiques restent refusées à un
  agent.
- Les missions sont limitées aux outils de leur liste. Les lectures validées
  sont permises ; les outils d'écriture (note/tâche) ne sont pas autorisés par
  le simple lancement d'une mission et nécessitent une permission dédiée.
  Les refus explicites et la liste d'accès distant restent prioritaires.
- Le Guardian journalise la source de la tâche sans enregistrer le contenu
  des arguments. Les secrets, prompts et résultats ne sont pas ajoutés au
  registre d'orchestration.
- Cette étape n'ajoute pas la persistance ni la reprise après fermeture ; ces
  fonctions appartiennent à 3.3.

## Phase 3.3 livrée — checkpoints et reprise contrôlée

- Les missions sauvegardent leur état avant et après les étapes d'outils, ainsi
  que leur progression et leur journal concis, dans le fichier existant écrit
  de façon atomique.
- Après un redémarrage, une mission qui était active est marquée
  « interrompue ». Les anciennes missions sans marqueur de checkpoint sont
  conservées, mais ne sont pas déclarées reprenables automatiquement.
- Une mission récente sans écriture tentée peut être reprise explicitement
  depuis sa carte dans l'interface ou avec `reprendre_mission`. Pour éviter de
  conserver les échanges et résultats complets du modèle, la reprise
  recommence les recherches depuis le début.
- Avant toute tentative d'ajout de note ou de tâche, Happy sauvegarde un
  marqueur qui interdit la reprise automatique. Si cette sauvegarde échoue,
  l'écriture est refusée. Cela évite de répéter une écriture dont le résultat
  aurait été incertain lors d'un arrêt brutal.
- Aucune mission ne repart toute seule au démarrage. L'utilisateur déclenche
  la reprise ; les permissions restent contrôlées par le Guardian.

## Phase 3.4 livrée — vérification des résultats d'action

- `happy_orchestrateur.verifier_resultat_outil` classe les retours de manière
  déterministe. Les erreurs, refus, actions indisponibles et retours vides
  deviennent des échecs au lieu d'être comptés comme des réussites.
- Les plans et le mode travail utilisent cette même décision avant de
  poursuivre. La carte de plan affiche si un résultat a été relu, seulement
  accepté par l'outil, refusé ou non exécuté.
- Un document enregistré par l'agent est relu sur disque : le chemin doit
  rester dans le dossier Plans et le fichier doit exister et ne pas être vide.
- Pour les opérations dont Happy ne peut pas relire l'état réel (par exemple
  ouvrir une application ou envoyer une commande domotique), l'interface
  distingue la réponse positive de l'outil d'une confirmation de l'effet.
- La vérification finale du mode travail échoue maintenant de façon fermée si
  le vérificateur IA est indisponible, renvoie un JSON invalide ou ne confirme
  pas la réponse après les corrections prévues. Les journaux du vérificateur
  sont explicitement traités comme des données non fiables.
- Le Guardian journalise le statut de vérification sans enregistrer le contenu
  des arguments ou des résultats.

## Phase 3.5 livrée — compétences réutilisables contrôlées

- Une compétence n'est enregistrable qu'à partir d'un plan validé dont chaque
  étape a un résultat accepté par le vérificateur déterministe de 3.4.
- La généralisation peut remplacer des valeurs textuelles par des paramètres,
  mais l'exemple rempli doit reproduire exactement les outils, l'ordre et les
  arguments du plan source. Si la généralisation échoue, seule la recette
  source strictement revalidée peut être enregistrée.
- Chaque nouvelle compétence conserve la provenance du plan source, les outils
  et le niveau de preuve observé, avec une empreinte de sa recette. Une
  modification qui ne correspond plus à l'empreinte est écartée du catalogue.
- Les compétences plus anciennes sans provenance restent utilisables si leur
  structure est valide ; elles sont signalées comme anciennes et revalidées à
  chaque utilisation.
- À chaque utilisation, les paramètres sont assainis, les références sont
  contrôlées et le plan complet repasse dans la liste blanche actuelle, y
  compris les restrictions à distance. Le plan est ensuite montré et attend
  toujours le « oui » de l'utilisateur.
- Les noms inclus dans la description de l'outil sont filtrés, et les
  descriptions générées des compétences ne sont plus injectées dans cette
  description dynamique.

## Phase 3.6 livrée — erreurs et reprises cohérentes

- L'orchestrateur normalise les erreurs des fournisseurs en catégories stables
  et fournit des messages sûrs, sans exposer les détails techniques aux
  utilisateurs.
- Les reprises ont des plafonds distincts selon la catégorie et des délais
  exponentiels bornés pour les quotas, le réseau et les pannes de service.
- La planification et le mode travail appliquent ces décisions communes ; les
  requêtes trop volumineuses sont réduites avant une nouvelle tentative.
- Les missions appliquent des reprises limitées aux erreurs temporaires,
  conservent le budget d'attente existant pour les quotas et peuvent être
  annulées pendant une pause.
- Les erreurs de format sont séparées des erreurs de connexion. Les actions
  refusées et les erreurs d'outil ne réinjectent plus leur exception brute dans
  les consignes du modèle ou les résultats présentés.
- Les appels de secours et la logique de quotas déjà en place restent actifs.

## Phase 3.7 livrée — cycle de vie fiable des workers

- Les fils de mission sont surveillés : une exception qui échappe au traitement
  normal clôt la mission en échec et sauvegarde cet état au lieu de la laisser
  indéfiniment « en cours ».
- Un échec au démarrage d'un fil est traité comme un échec de mission enregistré.
  L'utilisateur reçoit un retour clair et l'état ne bloque plus la limite de
  missions simultanées.
- Les agents parallèles d'une mission d'équipe sont eux aussi surveillés ; un
  agent en échec est signalé sans empêcher les autres résultats disponibles
  d'être assemblés.
- Les détails d'exception restent dans les journaux locaux ; l'état persistant
  et le message utilisateur restent génériques.

## Étape suivante

La phase 3 est complète selon la feuille de route actuelle. La suite est la
phase 4 — nouvelle mémoire (voir `PHASE_4_MEMOIRE.md`).

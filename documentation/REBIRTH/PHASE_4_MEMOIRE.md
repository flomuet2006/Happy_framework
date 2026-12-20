# HAPPY REBIRTH — Phase 4 : mémoire

## État des lieux

Avant la phase 4, HAPPY avait déjà plusieurs stockages distincts : les faits
personnels (`souvenirs.json`), les consignes permanentes (`config.json`), les
documents du dossier « À retenir » et les conversations archivées
(`conversations.db`). Cette séparation physique est conservée ; aucune donnée
existante n'est déplacée ni convertie.

## Phase 4.1 livrée — séparation des contextes mémoire

- `contextes_memoire(question, sources)` expose les catégories séparément :
  `faits`, `consignes`, `documents` et `conversations`.
- Sans sélection explicite, seuls les faits, les consignes et les documents
  pertinents sont fournis, dans un ordre stable. Les conversations passées ne
  sont recherchées et ajoutées qu'à la demande via `sources="conversations"`.
- `contexte_memoire(question)` garde sa compatibilité et assemble les trois
  contextes habituels. Les consommateurs existants continuent donc de
  fonctionner sans migration.
- Une panne dans une catégorie laisse les autres catégories disponibles. Les
  archives restent soumises à leur réglage de confidentialité et ne sont pas
  injectées automatiquement dans chaque conversation.

## Phase 4.2 livrée — recherche sémantique partagée

- Le module local `happy_semantique` est désormais chargé après ses sources de
  données. Le même modèle d'embeddings, la même base SQLite et le même cache de
  question servent aux souvenirs, aux documents indexés, au dossier « À retenir »
  et aux conversations archivées.
- Les documents « À retenir » et les conversations sont vectorisés en arrière-
  plan, avec des plafonds de passages. Leurs textes sources restent dans leurs
  bases habituelles ; la base sémantique ne contient que les vecteurs et les
  extraits nécessaires à la recherche.
- La recherche combine les rangs lexicaux et sémantiques. Si le modèle local
  d'embeddings n'est pas disponible, la recherche existante par mots continue.
- Les conversations restent soumises au réglage d'archivage et n'entrent dans
  le contexte que lorsqu'elles sont explicitement demandées.
- Les réglages exposent aussi le nombre de vecteurs créés pour les connaissances
  et les conversations.

## Phase 4.3 livrée — provenance et date des informations

- Les souvenirs transmis à l'IA et listés par l'outil indiquent leur catégorie,
  leur date d'enregistrement et leur origine (« source utilisateur », « extrait automatiquement des échanges utilisateur »
  ou « origine non précisée »). Les anciennes entrées incomplètes ne reçoivent
  pas d'origine inventée.
- Les extraits de « À retenir » citent le fichier, la page lorsqu'elle existe
  et la date de modification du fichier. La recherche d'archives précise la date,
  l'heure et le canal connu.
- Les résultats de recherche de fichiers conservent leur chemin et leur date.
  Ces métadonnées permettent à Happy de distinguer un souvenir, un document et
  une trace de conversation lorsqu'il formule une réponse.

## Phase 4.4 livrée — contradictions prudentes

- Un détecteur déterministe signale les contradictions probables entre souvenirs
  personnels pour quelques relations explicites (préférence, résidence, employeur,
  établissement, identité et âge) et les oppositions « aime / n'aime pas ». Il ne
  modifie pas les données.
- Les deux versions sont conservées et portent un avertissement dans le contexte
  IA, la liste des souvenirs et la page Mémoire. Lorsqu'une paire est pertinente,
  les deux entrées sont présentées ensemble ; l'IA doit demander laquelle est
  correcte au lieu de choisir la plus récente.
- À l'ajout d'une version qui semble incompatible, Happy le signale et demande
  à l'utilisateur de préciser ou de modifier/retirer l'ancienne. Supprimer l'une
  des entrées fait disparaître automatiquement l'avertissement de la version
  restante.
- Les cas non reconnus par les règles restent des faits séparés : le système
  n'infère pas qu'ils sont compatibles ou contradictoires.

## Phase 4.5 livrée — apprentissage contrôlé et révision

- Les faits extraits automatiquement des échanges sont maintenant placés dans
  une file de propositions. Ils ne deviennent des souvenirs durables qu'après
  validation explicite ; ils peuvent aussi être refusés depuis la page Mémoire
  de l'application de bureau ou de l'interface Web.
- Les propositions similaires à un souvenir existant ou à une autre proposition
  sont écartées. La file est limitée à 30 entrées et chaque proposition expire
  après 30 jours.
- La commande explicite de l'utilisateur pour retenir un fait reste immédiate.
  Les souvenirs déjà présents ne sont ni convertis ni supprimés et restent
  modifiables ou supprimables. L'effacement total retire aussi les propositions.

## Phase 4.6 livrée — budgets et mesures de consommation

- Le volume des souvenirs injectés dans le contexte est limité par
  `memoire_budget_contexte` (900 caractères par défaut, minimum 300, maximum
  3 000). Le classement, les souvenirs épinglés et le regroupement des conflits
  continuent de déterminer quelles entrées tiennent dans ce budget.
- Happy mesure en mémoire vive le nombre d'appels, le volume du dernier contexte
  mémoire et les cumuls depuis le démarrage. La page Mémoire Web affiche le
  dernier volume, son estimation indicative en jetons (4 caractères par jeton)
  et le budget actif. Ces mesures n'incluent pas les autres parties du prompt et
  ne prétendent pas remplacer le tokenizer du modèle.
- Les compteurs sont réinitialisés au redémarrage et n'enregistrent pas le texte
  des échanges. Aucun appel réseau supplémentaire n'est ajouté pour mesurer.

## Suite de la phase

Phase 4 terminée. La suite prévue est la phase 5 — optimisation.

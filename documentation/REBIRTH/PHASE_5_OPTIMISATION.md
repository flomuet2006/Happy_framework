# HAPPY REBIRTH — Phase 5 : optimisation

## Phase 5.1 livrée — initialisation vocale différée

- Le moteur vocal Windows `pyttsx3` n'initialise plus son pilote pendant le
  chargement de `happy.py`. L'initialisation et le réglage de la vitesse se font
  au premier besoin de cette voix.
- Le moteur est initialisé une seule fois et reste protégé par le verrou vocal
  existant. Si son initialisation échoue, l'erreur est journalisée et Happy
  poursuit sans cette sortie vocale.
- L'import de `pyttsx3` reste détecté au démarrage afin de préserver la
  compatibilité avec la construction PyInstaller actuelle.

Cette optimisation vise surtout les démarrages de l'interface et les modes
qui utilisent Piper ou ne parlent pas immédiatement. Aucun gain chiffré n'est
annoncé : le démarrage n'a pas été profilé sur la machine cible.

## Phase 5.2 livrée — chargement de Piper à la demande

- Au démarrage, Happy vérifie seulement si le paquet Piper est présent ; le
  moteur Piper et ses composants ONNX ne sont chargés qu'à la première
  synthèse vocale.
- Si le téléchargement automatique d'une voix est activé et qu'aucun modèle
  n'est installé, Piper est chargé après le délai existant de 20 secondes, juste
  avant ce téléchargement. Si une voix est déjà installée, ce chargement
  différé ne se produit pas tant qu'une synthèse n'est pas demandée.
- En cas d'échec du chargement, l'erreur est journalisée et le mécanisme de
  repli vocal existant peut prendre le relais. Les imports restent explicites
  pour que PyInstaller continue à inclure les dépendances.

Cette réduction évite de charger ONNX pour les sessions qui ne demandent pas
de synthèse Piper. Le gain exact dépend de la configuration et n'a pas été
mesuré sur la machine cible.

## Phase 5.3 livrée — concurrence des tâches IA bornée

- Les tâches de génération de l'Atelier, des Projets et du Chat utilisent
  maintenant le gestionnaire central `happy_ressources` au lieu de créer un
  thread dédié à chaque lancement.
- Elles partagent ainsi le plafond de travailleurs et la file bornée déjà
  utilisés par les opérations parallèles. Une saturation de la file ou une
  pression CPU/RAM au-delà des seuils configurés refuse immédiatement le
  nouveau travail et affiche un message de reprise, sans empiler un thread.
- Les événements de début, de progression et de fin sont conservés ; l'arrêt
  demandé continue d'utiliser le signal existant de la tâche.

## Phase 5.4 livrée — files d'attente bornées

- La file de phrases vocales est limitée à huit éléments. Si la synthèse ou la
  lecture ralentit, la génération subit une contre-pression au lieu de remplir
  la mémoire avec des phrases en attente.
- La file Telegram accepte au plus douze demandes en attente (en plus de la
  demande en cours). À saturation, Happy informe l'expéditeur et journalise le
  refus au lieu de laisser croître la file sans limite.
- La file du gestionnaire central reste bornée et conserve son refus immédiat
  à saturation. Les règles de concurrence et d'annulation des tâches restent
  inchangées.

## Phase 5.5 livrée — lectures de souvenirs mises en cache

- Les souvenirs JSON sont chargés en mémoire et réutilisés tant que le fichier
  garde la même date de modification et la même taille. Les écritures de HAPPY
  invalident explicitement le cache ; une modification externe est détectée au
  prochain contrôle du fichier.
- Chaque appel reçoit une copie des entrées pour éviter que ses modifications
  en mémoire ne contaminent le cache avant la sauvegarde. Le fichier reste la
  source de vérité et aucune donnée n'est déplacée.
- La base vectorielle sémantique disposait déjà d'un cache des matrices ; cette
  étape évite de relire et reparser le fichier de souvenirs à chaque accès.

## Phase 5.6 livrée — mesures CPU et mémoire vive

- Le gestionnaire de ressources fournit maintenant un instantané système
  partagé : charge CPU, pourcentage de RAM utilisé, mémoire disponible, RAM
  totale, mémoire résidente du processus HAPPY, ainsi que les nombres de
  processus et de threads. Les valeurs RAM sont exprimées en Mo.
- L'échantillonnage est limité à une lecture par seconde et sert au serveur Web,
  au panneau système holographique et aux contrôles de pression du gestionnaire.
  Cela évite les mesures concurrentes répétées des mêmes indicateurs.
- La page vocale Web affiche en plus la mémoire du seul processus HAPPY. Si
  `psutil` n'est pas disponible, les mesures système restent indisponibles et
  les fonctions de concurrence/file continuent de marcher comme prévu.

## Phase 5.7 livrée — appels météo mutualisés

- Les observations météo identiques pour une même ville et un même format
  sont réutilisées pendant 10 minutes ; les prévisions sont réutilisées pendant
  30 minutes. Les caches sont bornés à 32 villes/format au maximum.
- Le panneau holographique et les commandes météo passent par le même cache
  d'observations. Les réponses valides sont mises en cache ; les erreurs et
  résultats incomplets ne le sont pas, afin qu'une prochaine demande puisse
  réessayer.
- Cela réduit les appels répétés à wttr.in sans changer les fournisseurs ni
  éviter un appel à l'IA explicitement demandé.

## Suite prévue

Phase 5 terminée. La suite prévue est la phase 6 — évolution fonctionnelle.

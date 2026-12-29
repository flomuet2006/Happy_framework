[English](README.md) · **Français**

# HAPPY

**Un assistant personnel IA pour ton PC. Tu lui parles, il agit, et rien d'irréversible ne se fait sans ton « oui ».**

HAPPY répond à la voix ou à l'écrit, retient ce qui compte pour toi, tient ton agenda et tes tâches, et pilote ton ordinateur. Il t'aide aussi à réviser, trouve pourquoi ton PC rame, crée de petites applis et te suit sur ton téléphone. Pour un travail plus long, il écrit un plan, attend ton accord, puis l'exécute étape par étape.

> **État du projet : en développement actif.** HAPPY est le projet personnel d'un étudiant en BTS SIO. Il est développé et utilisé sous Windows. Il reste des imperfections, et il change souvent.

![HAPPY demande l'autorisation avant de lire un dossier](docs/images/conversation.jpg)
<sub>Les captures du PC utilisent des données d'exemple.</sub>

**[Télécharger pour Windows, Mac ou Linux](https://github.com/flomuet2006/happy_release/releases/latest)** · [En bref](#en-bref) · [À la une](#à-la-une) · [Tout ce qu'il sait faire](#ce-que-happy-sait-faire) · [Nouveautés](#nouveautés) · [Lancer depuis le code](#lancer-depuis-le-code) · [Limites](#limites-connues) · [Guide d'utilisation](GUIDE_HAPPY.html)

## En bref

Je suis Florian Muet, étudiant en **BTS SIO, option SLAM**. HAPPY est mon projet personnel : un assistant pour Windows que l'on installe et que l'on utilise au quotidien.

- **Technologies** : Python, HTML, CSS, JavaScript, three.js, API d'IA, protocole MCP, tests automatiques avec GitHub Actions.
- **Comment je l'ai fait** : l'idée et une première base, toute petite, sont de moi. J'ai ensuite développé HAPPY avec des IA, utilisées comme des outils : je décide ce qu'il doit faire, je l'essaie sur mon PC et je fais corriger ce qui ne va pas.

**Trois choses à regarder dans le code**

1. [`happy_registre.py`](happy_registre.py) : une action risquée demandée par l'IA attend le « oui » de l'utilisateur, et l'IA ne peut pas se l'accorder.
2. [`happy_python_isole.py`](happy_python_isole.py) : le code écrit par l'IA s'exécute dans un processus séparé, limité en temps et en accès.
3. [`happy_passerelle.py`](happy_passerelle.py) : si un service d'IA est saturé, la même demande passe au suivant.

**[Architecture et choix techniques](docs/ARCHITECTURE.md)** : un schéma, où trouver quoi, et les raisons de chaque choix.

## À la une

### L'agent qui agit à ta place dans ton PC

<img src="docs/images/agent.jpg" width="100%" alt="Un trait lumineux relie HAPPY à la ligne de code qu'il corrige, et une question attend la réponse avant l'envoi">
<sub>Mise en scène avec un exemple.</sub>

« Prends la main et corrige l'arrondi dans ce code » : HAPPY lit la fenêtre, choisit les gestes, puis clique et écrit pendant que tu regardes. Il sait aussi rédiger dans Word, PowerPoint et Excel. Il demande ton « oui » avant d'envoyer, de payer ou de supprimer, n'écrit jamais dans un champ de mot de passe, et s'arrête avec Échap.

### Des modèles 3D trouvés sur Internet, ou créés sur demande

<img src="docs/images/modeles3d.jpg" width="100%" alt="La recherche « casque de chevalier » affiche des modèles 3D gratuits avec leur auteur et leur licence">

« Trouve-moi un modèle 3D de casque de chevalier » : HAPPY cherche parmi plus de 260 000 modèles gratuits, cite l'auteur et l'installe en hologramme. Tu peux le tourner avec les mains et le démonter pièce par pièce. « Crée une fusée à quatre ailerons en 3D » en fabrique un nouveau, à exporter pour une imprimante 3D.

### HAPPY se présente lui-même

<img src="docs/images/presentation.webp" width="100%" alt="Extraits animés de la présentation : mails, PC, applis, GitHub">

« Happy, présente-toi » : une présentation en plein écran, avec sa voix et sa musique. « Fais la vidéo de ta présentation » l'exporte en MP4.

<sub>Ces trois nouveautés demandent la version 10.2. La recherche parmi 260 000 modèles n'est pas dans ce dépôt : depuis le code, une clé Sketchfab gratuite la remplace.</sub>

<!-- nouveautes:debut -->
## Nouveautés

<!-- nouveautes:v 2026-12-29 3f3be829f8 -->
### 2026-12-29

- « Ma maison » réunit tes appareils (télé LG, PS5, Home Assistant

<!-- nouveautes:v 10.2 91066abdff -->
### 10.2 · Hologrammes 3D, HAPPY agit dans tes applis, cinq modes de vie et cinq langues

- Le menu est rangé en quatre zones : Centre de commande, Laboratoire, Réacteur et Armure.
- L'équipe sait visiter des sites : Iris pilote Edge, montre son étape sur la page Équipe et attend ton « oui » avant un achat ou un envoi.
- L'équipe : une seule demande, et HAPPY la répartit entre six agents (recherche, PC et fichiers, organisation, rédaction, messages, contrôle).
- Des IA gratuites sans compte : un clic dans « Mes IA » et HAPPY branche Kilo.
- HAPPY cherche lui-même d'autres IA gratuites : « Chercher » dans « Mes IA ».
- « Connecter » fait tout : HAPPY ouvre le service, crée la clé, la teste et la range.
- Trois services gratuits de plus : Vaaya, Runcrate et CLōD.
- HAPPY se télécharge aussi sur Mac (`HAPPY-Mac-Apple-Silicon.dmg`, `HAPPY-Mac-Intel.dmg`) et sur Linux (`HAPPY-Linux-x86_64.AppImage`), en bêta : ni Python ni terminal à installer.

<details><summary>Et 52 de plus</summary>

- La présentation a une nouvelle musique : un vrai rock avec guitares et batterie, composé par une IA, qui évolue pendant toute la présentation au lieu de répéter 38 secondes (10.2.1).
- Le code et les versions à télécharger portent la même étiquette, et HAPPY refuse de publier si les deux dépôts ne coïncident pas (10.2.1).
- L'hologramme devient un vrai module : « Hologramme » dans le menu, avec ta collection de modèles 3D, un aperçu qui tourne et une seule barre pour demander ce que tu veux.
- Demande un modèle 3D, HAPPY l'installe : « trouve-moi un modèle 3D de dragon ».
- HAPPY crée aussi ses propres modèles : « crée une fusée à quatre ailerons en 3D ».
- N'importe quel modèle se démonte et s'annote comme les armures.
- HAPPY peut agir dans tes fenêtres, avec la souris et le clavier : « prends la main et corrige l'arrondi dans ce code », « clique sur Suivant », « écris bonjour dans cette fenêtre ».
- « Ouvre Word et explique-moi le modèle OSI » : HAPPY ouvre Word et y écrit l'explication sous tes yeux, avec de vrais titres, listes et tableaux.
- « Happy, présente-toi » : HAPPY se présente en plein écran, comme dans un film.
- « Fais-moi un point » : le noyau se transforme selon ce que HAPPY te dit.
- HAPPY parle partout avec une nouvelle voix d'homme naturelle (Pocket TTS), générée sur ton PC : un vrai narrateur français en français, une voix britannique en anglais.
- « Sors-moi tout ce que tu as sur Iron Man » réunit tes modèles du sujet au présentoir, puis fouille Internet pour en ajouter jusqu'à huit, gratuits, qui arrivent un par un.
- Avec un compte Sketchfab gratuit, HAPPY cherche aussi en direct parmi les modèles les plus récents : colle ta clé dans Hologramme › Sketchfab, caméras, dossier et fluidité.
- HAPPY analyse vraiment un personnage ou une armure avant de le découper : il repère la tête, les bras, chaque doigt, le torse et les jambes par le calcul, sans ton IA, et donne à chaque pièce son vrai nom.
- Mark II et Mark VII : 175 pièces, chacune avec son vrai nom (chaque doigt, masque, visière, avant-bras).
- La webcam voit tes mains dans une pièce sombre : HAPPY efface le grain et éclaircit l'image avant d'y chercher tes mains (hologramme et contrôle par gestes).
- Le présentoir : toute ta collection en hologrammes sur des socles lumineux.
- Les modèles de l'hologramme sont plus beaux : des volumes pleins et lumineux au lieu de fils, des coques transparentes, et tes fichiers se démontent aussi quand ils ont plusieurs pièces.
- Perso, Travail, Concentration, Silence et Nuit ont chacun leurs couleurs, leurs caractères, leurs sons et leur écran d'accueil, sur le PC et le téléphone.
- Chaque mode se règle dans Réglages › Modes : couleurs, caractères, volume, luminosité, notifications, longueur des réponses.
- Le thème clair est refait : un gris bleuté doux, sans blanc éblouissant.
- « Contraste renforcé » aide à lire en plein soleil.
- HAPPY existe en français, anglais, espagnol, allemand et japonais : Réglages › Général › Langue.
- Deux claquements de mains sont reconnus à l'autre bout de la pièce.
- Contrôle par gestes : cinq gestes essentiels, une zone de détection réglable avec ta main, un anneau qui se remplit avant l'action, et la liste des gestes dans Réglages › Système.
- Journal des actions : ce que HAPPY a fait, refusé ou manqué, avec l'heure, dans « Activité ».
- Mes IA montre au même endroit les services, l'état, le modèle, ce que tu as utilisé aujourd'hui et ce qu'il reste chez Groq.
- Projets : tous tes projets au même endroit, en cartes, en liste, en tableau par état ou en chronologie, avec une échéance et une note.
- Projets et l'Atelier ont la même barre : tous les projets, fichiers, éditeur, projet ouvert.
- « Mets à jour le dépôt sur GitHub » ajoute aussi les nouveautés dans le README, en français et en anglais.
- Avant un envoi sur GitHub, HAPPY lance lui-même les tests du projet, sur une copie de ce qui va partir.
- Un visage inconnu se voit proposer son propre profil.
- Un voyant « Caméra active » s'allume dès que HAPPY utilise la webcam (gestes, visage, hologramme, protection du PC) et s'éteint quand il la rend.
- Le HUD est plus lisible par-dessus tes fenêtres : textes plus grands, une taille compacte, et une transparence qui disparaît dès que HAPPY écoute ou répond.
- Le HUD peut se réduire à un petit réacteur Ark posé sur le bureau : Réglages › Système › Forme du HUD, ou « HUD réacteur ».
- Toutes les applications du PC : HAPPY trouve aussi les jeux Steam et Epic, les raccourcis du Bureau et les applications portables, même si le nom est mal entendu ou seulement décrit (« ouvre mon logiciel de montage »).
- Quand HAPPY ne sait pas, il cherche sur Internet, avec la seule clé Groq si aucune clé de recherche n'est réglée.
- « Dis-moi ce qui est marqué sur l'écran » : HAPPY lit le texte exact de ta fenêtre, même si la sienne est devant.
- Il se débrouille aussi dans une application que rien ne prévoyait : « ouvre Paint et prends le pinceau rouge ».
- Il demande ton « oui » avant d'envoyer, publier, payer, supprimer, installer ou lancer une commande, et n'écrit jamais dans un champ de mot de passe ou de carte bancaire.
- Le noyau, le HUD et l'hologramme montrent le vrai niveau de la voix, le geste que tu tiens et l'action faite.
- Vidéos explicatives sur tous les sujets, ou à partir d'un cours que tu colles : HAPPY écrit le scénario et te montre chaque scène.
- Ces vidéos existent en vertical (TikTok, Reels) et en paysage 16:9 (présentations), en trois styles, dans les cinq langues, avec la voix de ton choix.
- Voix naturelle pour ces vidéos, gratuite et sur ton PC : « Installer » sous les réglages de la vidéo, puis « Écouter la voix ».
- Une appli créée par HAPPY est essayée avant d'être montrée.
- « Happy, t'es là ? » allume l'atelier holographique.
- Dans l'atelier, avec les mains : une pince tourne le modèle, deux pinces l'agrandissent, un poing fermé le déplace (ou prend une pièce écartée), deux poings séparent les pièces, et la main ouverte lâche tout.
- Une vraie conversation : HAPPY tient compte de tout ce qui vient d'être dit, y compris ses annonces et ses réponses instantanées, et réagit à une remarque (« logique, je suis en vacances ») au lieu de demander ce qu'elle veut dire.
- « CONGÉS » ou un jour férié dans EcoleDirecte n'est plus annoncé comme un cours à 0 h.
- La présentation se télécharge en vidéo : dis « Fais la vidéo de ta présentation », ou va dans Réglages › Audio.
- L'armure holographique est plus lisible et demande deux fois moins de travail à la carte graphique.
- L'hologramme baisse sa netteté avant de perdre en fluidité, et se calme quand personne n'y touche.

</details>

<!-- nouveautes:v 10.1 8202eb652e -->
### 10.1 · GitHub, tâches de fond et premiers pas sur macOS et Linux

- HAPPY peut analyser, documenter et publier tes dépôts GitHub, toujours après ton « oui ».
- Tu peux lui confier un travail en fond et suivre son avancement.
- HAPPY se lance depuis le code source sous macOS et Linux (expérimental).
- « Mes IA » : un bouton « Déconnecter » pour chaque service.
- Réglages › Système › Sauvegarde : un bouton retire les clés lisibles de tes anciennes sauvegardes.

<!-- nouveautes:fin -->

## Ce que HAPPY sait faire

109 capacités, rangées par domaine. Clique sur un domaine pour l'ouvrir. Tu parles normalement : les phrases sont des exemples, pas des commandes à apprendre.

<sub><sup>10.1</sup> et <sup>10.2</sup> : il faut au moins cette version. La [page des versions](https://github.com/flomuet2006/happy_release/releases) montre celle que l'installeur te donne aujourd'hui. <sup>installeur seulement</sup> : absent de ce dépôt, voir [les différences](#installeur-et-code-source--les-différences).</sub>

<p align="center"><img src="docs/images/journee.jpg" width="49%" alt="La journée : cours, agenda et choses à rendre"> <img src="docs/images/revision.jpg" width="49%" alt="Des cartes mémoire fabriquées à partir du cours"></p>

<details open>
<summary><b>Lui parler</b> : mot de réveil, voix naturelles hors ligne, reconnaissance de ta voix, cinq langues</summary>

| | | Tu peux dire |
|---|---|---|
| **Mot de réveil** | Il attend son nom, puis t'écoute. | « Happy, mets un minuteur de 10 minutes » |
| **Voix naturelles hors ligne** | Pocket TTS, Piper et Kokoro parlent depuis ton PC, sans Internet. |  |
| **Écoute sur le PC** | En option, Whisper ou Parakeet transcrit ta voix sur place : le son ne part pas en ligne. |  |
| **Conversation naturelle** | Coupe-lui la parole : il s'arrête et répond à ta nouvelle demande. | « Attends, et pour samedi ? » |
| **Reconnaître qui parle** | Chacun apprend sa voix à HAPPY, qui passe tout seul sur le bon profil. | « Apprends ma voix » |
| **Cinq langues** <sup>10.2</sup> | Français, anglais, espagnol, allemand et japonais, à l'écran comme à la voix. |  |
| **L'accueil** | Une phrase ou deux claquements de mains : ta routine, l'heure, la météo et tes mails. | « Happy, je suis rentré » |
| **Il se présente** <sup>10.2</sup> | En plein écran, comme dans un film. La présentation s'exporte aussi en vidéo. | « Happy, présente-toi » |
| **Sa personnalité** | Règle son humour, de sobre à très sarcastique. | « Sois plus sarcastique » |

</details>

<details open>
<summary><b>Organiser ta journée</b> : point du matin, agenda, rappels, tâches, courses, minuteurs, bilan de la semaine</summary>

| | | Tu peux dire |
|---|---|---|
| **Point du matin** | Météo, cours, rendez-vous et choses à rendre, dès que tu arrives devant le PC. | « Fais-moi le point » |
| **Agenda et rappels** | À heure précise, répétés si tu veux, et gardés après un redémarrage. | « Rappelle-moi d'appeler le dentiste demain à 9 h » |
| **Tes calendriers réunis** | Google Agenda, Apple et Outlook rejoignent tes cours sur la même journée. | « Qu'est-ce que j'ai jeudi ? » |
| **Rendez-vous repérés** | Tu mentionnes un oral jeudi ? Il propose de l'ajouter. Rien ne s'ajoute sans ton oui. |  |
| **Tâches, notes et courses** | Des listes à remplir à la voix. | « Ajoute du pain à la liste de courses » |
| **Minuteurs et Pomodoro** | Des cycles de travail et de pause, avec HAPPY qui se tait pendant que tu bosses. | « Lance un pomodoro » |
| **Météo, actualités, devises** | Une réponse directe, sans ouvrir dix onglets. | « Il va pleuvoir demain à Nantes ? » |
| **Bilan de la semaine** | Temps passé, concentration, tâches finies et tâches qui traînent. | « Fais le bilan de ma semaine » |
| **Faire un point** <sup>10.2</sup> <!-- cap:970fe4b8 --> | Le noyau se transforme selon ce que HAPPY te dit. |  |

</details>

<details open>
<summary><b>Réussir tes études</b> : questions sur tes cours, quiz, cartes mémoire, notes de cours, emploi du temps, portfolio</summary>

| | | Tu peux dire |
|---|---|---|
| **Questions sur tes documents** | PDF, Word, PowerPoint, Excel ou photo d'un exercice, avec les pages lues. | « Explique-moi la partie 3 du cours » |
| **Quiz et cartes mémoire** | Fabriqués à partir de ton cours. Ce que tu rates revient plus souvent. | « Fais-moi un quiz sur le modèle OSI » |
| **Notes de cours en direct** | Il écoute, écrit, puis prépare une fiche. Avec l'accord du professeur. | « Prends des notes du cours de réseaux » |
| **Vidéos YouTube résumées** | Un résumé ou une fiche à partir des sous-titres. | « Résume cette vidéo » |
| **Emploi du temps** | Le lien iCal de Pronote, d'Hyperplanning ou de ton ENT. Il te prévient d'un cours annulé ou déplacé. | « C'est quoi mon prochain cours ? » |
| **Devoirs et notes EcoleDirecte** | Le rappel de la veille et tes nouvelles notes. La double authentification n'est pas encore gérée. | « Quels sont mes devoirs ? » |
| **Diagrammes** | UML, MCD et schémas dessinés dans la réponse, à glisser dans Word. | « Fais le MCD de ce sujet » |
| **Vidéos explicatives** <sup>10.2</sup> | Un cours collé devient une vidéo animée. Tu valides chaque scène avant l'export. | « Fais une vidéo sur la photosynthèse » |
| **Portfolio BTS SIO** | Le site complet, avec les réalisations et le tableau de synthèse E5. | « Fais-moi un portfolio pour mon BTS SIO » |

</details>

<details>
<summary><b>Piloter ton PC</b> : applis, jeux, fenêtres, fichiers, texte sélectionné, écran, routines</summary>

| | | Tu peux dire |
|---|---|---|
| **Applis et fenêtres** | Ouvrir, fermer, ranger à gauche ou à droite. | « Ouvre Word » |
| **Toutes tes applis et tes jeux** <sup>10.2</sup> | Steam, Epic, raccourcis et applis portables, même si le nom est mal entendu. | « Ouvre mon logiciel de montage » |
| **Retrouver un fichier** | Par son nom ou par ce qu'il contient. | « Retrouve le PDF du contrat de location » |
| **Agir sur le texte sélectionné** | Corriger, résumer ou traduire, dans n'importe quelle appli. | « Traduis ça en anglais et remplace » |
| **Lire ton écran** | Un message d'erreur incompréhensible ? Il le lit et te l'explique. | « Regarde mon écran » |
| **Son, lumière, musique** | Volume, luminosité, pause, morceau suivant. | « Mets le volume à 30 » |
| **Reprendre où tu en étais** | Il rouvre tes applis et tes documents, chaque fenêtre à sa place. | « On reprend » |
| **Routines** | Plusieurs actions en une phrase, ou à heure fixe. | « Lance la routine travail » |
| **Prévenir quand c'est fini** | Fin d'un téléchargement, d'un export ou d'un calcul. | « Préviens-moi quand le téléchargement est fini » |
| **Navigation web sécurisée** <sup>10.2</sup> <!-- cap:64f69ffb --> | HAPPY peut ouvrir des pages web, parcourir le site et attend votre confirmation avant tout achat ou envoi. | « Je peux visiter le site et demander votre accord avant d'agir. » |
| **Compatibilité Mac/Linux** <sup>10.2</sup> <!-- cap:c38c9d40 --> | HAPPY est disponible en version bêta pour Mac (Apple Silicon et Intel) et Linux, sans besoin d’installer Python ou le terminal. | « HAPPY s’installe maintenant sur Mac et Linux. » |

</details>

<details>
<summary><b>Soigner ton PC</b> : scanner en direct, pannes expliquées, réparations, pilotes, mode Boost</summary>

| | | Tu peux dire |
|---|---|---|
| **Scanner en direct** | Processeur, carte graphique, mémoire, disque : qui ralentit quoi, à la seconde. | « Pourquoi mon PC est lent ? » |
| **Pannes expliquées** | Écrans bleus et plantages des 30 derniers jours, avec leur cause probable. | « Analyse mon PC » |
| **Réparations sûres** | Une liste fixe et relue. Tu coches, tu valides, puis il mesure le résultat. |  |
| **Entretien automatique** | Il fait seul les nettoyages sans risque, et te demande pour le reste. | « Entretiens mon PC tout seul » |
| **Pilotes** | Cherchés chez Windows Update et Microsoft, et chez HP sur un PC HP. Il prépare, tu autorises. | « Cherche des pilotes » |
| **Mode Boost** | La priorité au jeu en cours, et tout redevient normal après. | « Active le boost » |
| **Banc d'essai** | Disque, processeur et mémoire testés, comparés à tes mesures d'avant. |  |

</details>

<details>
<summary><b>Lui confier un travail</b> : plans, tâches de fond, recherches, navigation web, surveillance d'un prix</summary>

| | | Tu peux dire |
|---|---|---|
| **Plans en plusieurs étapes** | Il te montre les étapes. Rien ne démarre sans ton accord. | « Prépare une fiche sur le modèle OSI et envoie-la sur mon téléphone » |
| **Tâches de fond** | Il avance pendant que tu joues ou travailles, et s'arrête avant toute action sensible. | « En fond : range mes notes de la semaine » |
| **Missions de recherche** <sup>installeur seulement</sup> | Il lit plusieurs sites, recoupe, puis rend un rapport avec ses sources. | « Compare trois PC portables à moins de 1 000 € » |
| **Agent web** <sup>installeur seulement</sup> | Il navigue sous tes yeux, dans une fenêtre à part. Jamais de mot de passe ni de paiement. | « Trouve-moi les dates des vacances sur le site du lycée » |
| **Veille sur une page** | Un prix, un résultat, une sortie : il revérifie et t'alerte. | « Préviens-moi quand le prix passe sous 300 € » |
| **Il cherche quand il ne sait pas** <sup>10.2</sup> | Il se renseigne sur Internet, essaie autrement, et te dit franchement s'il n'y arrive pas. |  |
| **Surveille pour moi** | Tes propres règles : disque, batterie, mails, agenda. | « Préviens-moi si mon prof m'envoie un mail » |
| **Demandes programmées** | Une question posée chaque jour à ta place. | « Chaque matin à 7 h, résume-moi l'actualité tech » |
| **Compétences** | Un plan réussi devient une recette que tu peux relancer. | « Enregistre ce plan comme compétence » |

</details>

<details>
<summary><b>Créer et coder</b> : mini-applis, atelier de code, images, calculs et graphiques, GitHub, projets</summary>

| | | Tu peux dire |
|---|---|---|
| **Mini-applis** | Tu décris, il écrit l'appli et te l'ouvre. Tu peux ensuite la faire évoluer. | « Crée-moi un suivi de mes notes avec la moyenne » |
| **Applis testées avant de s'ouvrir** <sup>10.2</sup> | Il l'essaie, corrige ce qui plante, et te dit franchement s'il n'y arrive pas. |  |
| **Atelier de code** | Il lit ton projet, l'explique, le corrige et le complète. |  |
| **Images** | Un logo, une affiche, une illustration, rangés dans tes documents. | « Dessine-moi un logo rond bleu avec un éclair » |
| **Calculs et graphiques** | Un petit programme Python isolé analyse ton tableau et trace la courbe. | « Fais un graphique de ce fichier » |
| **GitHub** <sup>10.1</sup> | Analyse, README et mise en ligne de tes projets, toujours après ton oui. | « Prépare ce projet pour un recruteur » |
| **Tests avant l'envoi** <sup>10.2</sup> | Il teste ton code avant GitHub, corrige ce qui échoue et n'envoie rien qui reste en erreur. | « Mets à jour le dépôt Happy_framework » |
| **Tous tes projets** <sup>10.2</sup> | En cartes, en tableau ou en chronologie, avec une échéance. | « Crée un projet appelé Site du lycée » |

</details>

<details>
<summary><b>Se souvenir de toi</b> : souvenirs modifiables, conversations retrouvables, dossier À retenir, profils</summary>

| | | Tu peux dire |
|---|---|---|
| **Souvenirs** | Tu les vois, tu les corriges, tu les supprimes. | « Retiens que je préfère le thé » |
| **Constellation** | Une carte en 3D de ce qu'il a retenu, par thème. |  |
| **Conversations retrouvables** | Il cherche dans vos anciens échanges. | « De quoi on a parlé mardi ? » |
| **Dossier « À retenir »** | Dépose un fichier : il s'en sert ensuite tout seul. | « C'est quand mon partiel de réseaux ? » |
| **Consignes permanentes** | Tes règles, appliquées à chaque réponse. | « Ajoute une consigne : réponds court le matin » |
| **Un profil par personne** | Chacun sa mémoire et sa conversation. | « Passe sur le profil Léa » |
| **Il apprend de ses erreurs** | La nuit, il relit la journée et te propose des améliorations. Tu acceptes ou non. |  |

</details>

<details>
<summary><b>L'avoir sur ton téléphone</b> : appli reliée au PC, notifications, écran du PC en direct, Telegram, Discord</summary>

| | | Tu peux dire |
|---|---|---|
| **Appli reliée à ton PC** <sup>installeur seulement</sup> | La même conversation et la même mémoire, même hors de chez toi. Le PC doit être allumé. |  |
| **Photos et documents** <sup>installeur seulement</sup> | Prends un exercice en photo et pose ta question. | « Corrige mon exercice » |
| **Notifications** <sup>installeur seulement</sup> | Rappels, minuteurs et alertes, même appli fermée. |  |
| **Écran du PC en direct** <sup>installeur seulement</sup> | Regarde ce qui se passe sur ton PC depuis ton téléphone. |  |
| **Télécommande** <sup>installeur seulement</sup> | Musique, volume, verrouillage du PC. |  |
| **Réveil à distance** <sup>installeur seulement</sup> | Rallume l'écran du PC depuis l'appli. | « Mode repos » |
| **Telegram et Discord** | Écris à ton HAPPY en privé. Il ne répond qu'à toi. |  |

</details>

<details>
<summary><b>Se brancher à tes services</b> : Gmail, Google Agenda, WhatsApp, Discord, Instagram, Spotify, maison, outils MCP</summary>

| | | Tu peux dire |
|---|---|---|
| **Gmail et tes mails** | Il cherche, lit et rédige. L'envoi attend ton oui. | « Des mails de Paul cette semaine ? » |
| **WhatsApp** | Le message s'ouvre déjà écrit. C'est toi qui appuies sur Entrée. | « Écris à maman que j'arrive dans 10 minutes » |
| **Discord et Instagram** | Il prépare la publication, te la montre, et attend ton accord. | « Annonce sur Discord que la soirée est à 21 h » |
| **Spotify** | Tes playlists à la voix, avec un compte Premium. | « Lance ma playlist de sport » |
| **Maison connectée** | Lumières, chauffage et volets avec Home Assistant. Il ne déverrouille jamais une porte. | « Éteins le salon » |
| **Outils MCP** | Notion, bases de données, recherche scientifique : un catalogue à brancher. |  |
| **Relié à d'autres IA** | Une IA comme Claude peut lire ton agenda dans HAPPY, si tu l'actives. |  |
| **IA gratuite sans compte** <sup>10.2</sup> <!-- cap:05bce749 --> | Ajoutez une IA tierce gratuite d’un simple clic dans « Mes IA » sans créer de compte. | « Vous pouvez connecter une IA gratuite sans compte. » |
| **Recherche d’IA gratuites** <sup>10.2</sup> <!-- cap:c64d9568 --> | HAPPY explore automatiquement les IA gratuites disponibles et les propose dans « Mes IA ». | « Je cherche les IA gratuites pour vous. » |
| **Nouveaux services gratuits** <sup>10.2</sup> <!-- cap:ac355c0c --> | Accédez aux services gratuits Vaaya, Runcrate et CLōD directement depuis HAPPY. | « Vous avez maintenant Vaaya, Runcrate et CLōD. » |

</details>

<details>
<summary><b>Le voir en grand</b> : globe satellite, hologrammes 3D à démonter, lieux autour de toi, gestes, cinq ambiances</summary>

| | | Tu peux dire |
|---|---|---|
| **Globe en relief** | De l'espace jusqu'à la montagne, en photos satellite. | « Montre-moi le Mont Blanc » |
| **Lieux autour de toi** | Pharmacie, gare ou magasin, affichés sur le globe. | « Où est la pharmacie la plus proche ? » |
| **Objets 3D dans les mains** | Saisis, tourne et agrandis tes modèles devant la webcam. | « Affiche l'hologramme » |
| **Présentoir 3D** <sup>10.2</sup> | Ta collection sur des socles lumineux. Tu la parcours avec les mains, la souris ou la voix. | « Montre ma collection » |
| **Trouver un modèle 3D** <sup>10.2</sup> | Parmi plus de 260 000 modèles gratuits, ou en direct sur Sketchfab avec une clé gratuite. | « Trouve-moi un modèle 3D de dragon » |
| **Créer un objet 3D** <sup>10.2</sup> | Assemblé pièce par pièce : tu peux le modifier, puis l'exporter pour une imprimante 3D. | « Crée une fusée à quatre ailerons en 3D » |
| **Démonter un modèle** <sup>10.2</sup> | Il repère les pièces, les nomme et explique leur rôle. Les noms peuvent être corrigés. | « Isole la main gauche » |
| **Contrôle par gestes** | Pause, volume ou silence d'un geste. Les images ne quittent pas le PC. | « Active le contrôle par gestes » |
| **Petit panneau flottant** | L'heure, la météo et ta conversation, par-dessus tes fenêtres. | « Affiche le HUD » |
| **Réacteur Ark** <sup>10.2</sup> | Le HUD réduit à un petit réacteur sur le bureau. Un clic pour écrire à HAPPY. | « HUD réacteur » |
| **Agir à l'écran** <sup>10.2</sup> | HAPPY clique et écrit dans tes fenêtres. Ton « oui » avant tout envoi, Échap pour l'arrêter. | « Prends la main et corrige l'arrondi dans ce code » |
| **Écrire dans Word** <sup>10.2</sup> | Aussi dans PowerPoint, Excel et le Bloc-notes, avec titres et tableaux. | « Ouvre Word et explique-moi le modèle OSI » |
| **Cinq modes de vie** <sup>10.2</sup> | Perso, Travail, Concentration, Silence, Nuit : couleurs, sons et façon de répondre. | « Mode concentration pendant 50 minutes » |
| **Thème clair reposant** <sup>10.2</sup> | Un gris bleuté doux, avec un contraste renforcé si besoin. |  |

</details>

<details>
<summary><b>Garder le contrôle</b> : ton oui, clés chiffrées, protection du PC, choix de l'IA, sauvegardes</summary>

| | | Tu peux dire |
|---|---|---|
| **Ton oui d'abord** | Envoyer, publier, supprimer ou éteindre attend ton accord. |  |
| **Journal des actions** <sup>10.2</sup> | Ce qu'il a fait, refusé ou manqué, avec l'heure. |  |
| **Clés chiffrées** <sup>10.1</sup> | Toutes tes clés dans un coffre lié à ton compte Windows. |  |
| **Protocole sécurité** | Quelqu'un touche ton PC ? Une photo sur ton Telegram, et la session se verrouille. | « Active le protocole sécurité » |
| **Reconnaître ton visage** | Il ouvre ton profil. L'empreinte reste sur le PC. | « Apprends mon visage » |
| **Plusieurs IA** | Groq, Gemini, Mistral, OpenRouter et d'autres. Quand l'une atteint sa limite, une autre prend le relais. |  |
| **IA sur ton PC** | Un modèle local avec Ollama, en option. |  |
| **Sauvegardes** | Chaque semaine, tout seul. Tu peux revenir en arrière. |  |
| **Plusieurs PC** | Deux PC reliés partagent souvenirs, tâches et agenda, sans serveur au milieu. |  |

</details>

<p align="center"><img src="docs/images/documents.jpg" width="49%" alt="Une question sur un PDF"> <img src="docs/images/memoire.jpg" width="49%" alt="La carte de la mémoire"></p>
<p align="center"><img src="docs/images/scanner.jpg" width="49%" alt="Le scanner du PC en direct"> <img src="docs/images/globe.jpg" width="49%" alt="Le globe 3D"></p>
<p align="center"><img src="docs/images/modes.jpg" width="98%" alt="Quatre des cinq modes de la version 10.2 : Travail, Concentration, Nuit et Silence"></p>
<p align="center"><img src="docs/images/gestes.jpg" width="49%" alt="Les gestes reconnus par la webcam"> <img src="docs/images/video.jpg" width="49%" alt="Une scène de vidéo explicative, version 10.2"></p>

## Tu gardes la main

Ces règles sont appliquées par le code, pas seulement écrites dans un prompt :

- Envoyer un mail, publier, supprimer ou éteindre le PC exige ton « oui ». L'IA n'a aucun outil pour se valider elle-même.
- Un plan validé est figé : l'IA ne peut ni ajouter ni changer une étape pendant l'exécution.
- Les pages web, les mails et les documents sont traités comme des données, jamais comme des ordres.
- Les réparations du PC viennent d'une liste fixe et relue. L'IA n'écrit jamais de script de réparation.
- Une voix non reconnue n'a accès qu'aux outils sans risque.

**Ce qui sort de ton PC :** HAPPY utilise des services d'IA en ligne (Groq par défaut). Tes demandes, et le contenu nécessaire pour y répondre, sont envoyés au service que tu as connecté. Les réglages, la mémoire et les clés sont stockés sur ton PC. Sous Windows, les clés et les empreintes de visage et de voix sont chiffrées par ton compte ; ailleurs, elles sont dans un fichier lisible par toi seul. Un modèle local avec Ollama est possible, désactivé par défaut.

## Installer

Tout tient en une page dans le [guide court](documentation/GUIDE_COURT.md) : installer, régler, utiliser.

### Windows 10 ou 11

1. Télécharge `Happy-Setup.exe` dans la [dernière version](https://github.com/flomuet2006/happy_release/releases/latest) et lance-le.
2. Crée une clé gratuite sur [console.groq.com/keys](https://console.groq.com/keys).
3. L'assistant de démarrage demande ton prénom, la clé, ton micro et une voix.

### Mac (bêta)

1. Télécharge le fichier de ton Mac dans la [dernière version](https://github.com/flomuet2006/happy_release/releases/latest) : `HAPPY-Mac-Apple-Silicon.dmg` (puce M1 ou plus récente) ou `HAPPY-Mac-Intel.dmg`. Le menu Pomme › **À propos de ce Mac** dit lequel tu as.
2. Ouvre-le et fais glisser HAPPY dans **Applications**.
3. Ouvre HAPPY. macOS le bloque la première fois, car l'appli n'est pas enregistrée chez Apple : va dans **Réglages Système › Confidentialité et sécurité**, descends jusqu'à **Sécurité**, puis clique sur **Ouvrir quand même**. Ce bouton reste affiché environ une heure.
4. Accepte le micro quand macOS le demande.

### Linux (bêta)

1. Télécharge `HAPPY-Linux-x86_64.AppImage` dans la [dernière version](https://github.com/flomuet2006/happy_release/releases/latest). Il faut un PC 64 bits (Intel ou AMD) sous Ubuntu 22.04 ou un système aussi récent.
2. Autorise-le à se lancer : clic droit › **Propriétés** › **Exécutable comme un programme**, ou `chmod +x HAPPY-Linux-x86_64.AppImage`.
3. Double-clique dessus.

Les versions Mac et Linux arrivent avec la 10.2.1, un peu après celle de Windows. Elles démarrent sur les machines de GitHub avant d'être publiées, mais la voix, le micro et la caméra n'y sont pas essayés : dis-moi ce qui coince dans les [Issues](https://github.com/flomuet2006/Happy_framework/issues). La réparation du PC, les pilotes, Windows Hello et l'agent qui clique dans tes fenêtres n'existent que sous Windows.

Chaque fichier est livré avec une empreinte SHA-256 pour le vérifier.

## Lancer depuis le code

Il faut Python 3.10 à 3.12.

**Windows**

```bat
git clone https://github.com/flomuet2006/Happy_framework.git
cd Happy_framework
pip install -r requirements.txt
python happy_web.py
```

**macOS et Linux**

```bash
./installer.sh
./lancer_happy.sh
```

Les modules de `requirements-options.txt` sont facultatifs. S'il en manque un, seule la fonction concernée est désactivée.

## Installeur et code source : les différences

Ce dépôt contient le cœur de HAPPY. Les versions à télécharger, publiées dans [happy_release](https://github.com/flomuet2006/happy_release/blob/main/README.fr.md), sont complètes.

| | Ce dépôt | Versions à télécharger |
|---|:-:|:-:|
| Voix, mémoire, plans, tâches de fond, contrôle du PC, connexions | ✅ | ✅ |
| Appli téléphone | ❌ | ✅ |
| Agent qui navigue seul sur le web | ❌ | ✅ |
| Missions de recherche autonomes | ❌ | ✅ |
| Catalogue de 260 000 modèles 3D et armures de l'hologramme | ❌ (fichiers trop lourds pour ce dépôt) | ✅ (10.2) |

Ces trois modules sont privés (`happy_mobile.py`, `happy_cerveau_agent.py`, `happy_missions.py`). Quelques gros fichiers tiers ne sont pas non plus dans le dépôt : les diagrammes et le suivi des mains dans le navigateur demandent donc l'installeur. Pour les mêmes raisons, `build_web.bat` (Windows) et `construire_app.py --complet` (Mac et Linux) ne peuvent pas fabriquer la version complète à partir de ce seul dépôt. Sans `--complet`, `construire_app.py` fabrique l'appli sans ces fonctions.

Chaque version à télécharger vient du code qui porte la même étiquette ici (par exemple `v10.2.1`). Entre deux versions, le code peut être en avance. Par exemple, les fonctions GitHub sont arrivées avec la version 10.1 : un installeur plus ancien ne les a pas. La [page des versions](https://github.com/flomuet2006/happy_release/releases) montre l'installeur actuel.

<p align="center"><img src="docs/images/telephone.jpg" width="240" alt="L'appli téléphone, version complète seulement"></p>

## Limites connues

- À partir de la version 10.2, l'interface, l'écoute et les réponses existent en français, anglais, espagnol, allemand et japonais. Les trois dernières langues sont traduites automatiquement et relues en partie. La voix dépend des voix installées sur ton PC.
- Les services d'IA gratuits ont des quotas par jour. HAPPY passe à un autre service connecté quand l'un est épuisé, mais les réponses peuvent ralentir ou échouer.
- Comme tout assistant IA, il peut mal comprendre ou se tromper. Vérifie ce qui est important.
- La prise en charge de macOS et Linux est récente. GitHub lance les tests sous Linux et macOS à chaque envoi, mais la voix et la caméra n'y sont pas vérifiées. La connexion à Google y demande de créer ton propre accès.
- EcoleDirecte : la double authentification n'est pas encore gérée. Si ton compte l'exige, les devoirs et les notes ne se chargent pas.
- L'appli téléphone passe par ton PC : il doit rester allumé.
- Le diagnostic et les réparations du PC, les pilotes et Windows Hello n'existent que sous Windows.

## Technique

Le schéma et les choix sont dans [Architecture et choix techniques](docs/ARCHITECTURE.md).

Un cœur en Python et un module par fonction, chargé séparément : une panne n'arrête pas le reste. L'interface est en HTML, CSS et JavaScript dans une fenêtre pywebview, avec three.js pour la 3D.

```bash
python tests/lancer.py
```

Le dépôt compte plus de 90 suites de tests. Environ 70 tournent ici avec des services d'IA simulés ; les autres sont ignorées car elles demandent un module privé ou Internet. GitHub Actions les lance sous Windows, Linux et macOS à chaque envoi.

Historique des versions : [`CHANGELOG.md`](CHANGELOG.md).

## Licence

[GNU AGPL v3](LICENSE) pour le code de ce dépôt. Si tu diffuses une version modifiée ou la proposes comme service en ligne, tu dois publier son code source sous la même licence. Une licence commerciale est disponible sur demande via le [profil GitHub de l'auteur](https://github.com/flomuet2006).

En ouvrant une pull request, tu acceptes que ta contribution soit publiée sous AGPL v3 et puisse aussi être proposée sous la licence commerciale.

Code tiers et crédits : [`LICENCES_TIERCES.md`](LICENCES_TIERCES.md).

Copyright (C) 2026 Florian Muet

<!-- capacites:vues 01004941 016c3e52 05bce749 08c7567b 0d2522eb 11e7008e 147b4032 1bf7817f 1f0c59b6 206fa7a9 21038c8f 23bc3f52 241f372b 2c67b4d2 3042b4e5 35a5e9d4 3e86fe83 42ae4314 4aeaa2d2 4fa20fec 54f4f25c 5642f219 5ab54343 5ce3af30 5d7f61e3 5dd6958a 648ed55a 64f69ffb 6d6ed67c 7488eb02 7621dcfd 7d8b5bae 7d9b9f8c 7e618ac6 7f898b17 7fca1e94 84ac714d 8660816b 8c057b6a 970fe4b8 9f65d95a a308779f a3206706 a6851912 ac355c0c b2857c85 b36dff1b b86a76d3 bb25959c bc84d481 c17af329 c38c9d40 c64d9568 c7e92d90 c87cfd5b ce702a57 cfe8c2f2 d4ae6cf0 de60310b de8f8346 e11c6b2d e643f638 e6efd898 e6fa4472 f201d18d f81d7947 fb1e15bb -->

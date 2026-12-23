[English](README.md) · **Français**

# HAPPY

**Un assistant personnel IA pour ton PC. Tu lui parles, il agit, et rien d'irréversible ne se fait sans ton « oui ».**

HAPPY répond à la voix ou à l'écrit, retient ce qui compte pour toi, tient ton agenda et tes tâches, et pilote ton ordinateur. Il t'aide aussi à réviser, trouve pourquoi ton PC rame, crée de petites applis et te suit sur ton téléphone. Pour un travail plus long, il écrit un plan, attend ton accord, puis l'exécute étape par étape.

> **État du projet : en développement actif.** HAPPY est le projet personnel d'un étudiant en BTS SIO. Il est développé et utilisé sous Windows. Il reste des imperfections, et il change souvent.

![HAPPY demande l'autorisation avant de lire un dossier](docs/images/conversation.jpg)
<sub>Les captures du PC utilisent des données d'exemple.</sub>

**[Télécharger pour Windows](https://github.com/flomuet2006/happy_release/releases/latest)** · [Tout ce qu'il sait faire](#ce-que-happy-sait-faire) · [Nouveautés](#nouveautés) · [Lancer depuis le code](#lancer-depuis-le-code) · [Limites](#limites-connues) · [Guide d'utilisation](GUIDE_HAPPY.html)

## Ce que HAPPY sait faire

92 capacités, rangées par domaine. Clique sur un domaine pour l'ouvrir. Tu parles normalement : les phrases sont des exemples, pas des commandes à apprendre.

<sub><sup>10.1</sup> et <sup>10.2</sup> : il faut au moins cette version. La [page des versions](https://github.com/flomuet2006/happy_release/releases) montre celle que l'installeur te donne aujourd'hui. <sup>installeur seulement</sup> : absent de ce dépôt, voir [les différences](#installeur-et-code-source--les-différences).</sub>

<p align="center"><img src="docs/images/journee.jpg" width="49%" alt="La journée : cours, agenda et choses à rendre"> <img src="docs/images/revision.jpg" width="49%" alt="Des cartes mémoire fabriquées à partir du cours"></p>

<details open>
<summary><b>Lui parler</b> : mot de réveil, voix naturelles hors ligne, reconnaissance de ta voix, cinq langues</summary>

| | | Tu peux dire |
|---|---|---|
| **Mot de réveil** | Il attend son nom, puis t'écoute. | « Happy, mets un minuteur de 10 minutes » |
| **Voix naturelles hors ligne** | Piper et Kokoro parlent depuis ton PC, sans Internet. |  |
| **Écoute sur le PC** | En option, Whisper ou Parakeet transcrit ta voix sur place : le son ne part pas en ligne. |  |
| **Conversation naturelle** | Coupe-lui la parole : il s'arrête et répond à ta nouvelle demande. | « Attends, et pour samedi ? » |
| **Reconnaître qui parle** | Chacun apprend sa voix à HAPPY, qui passe tout seul sur le bon profil. | « Apprends ma voix » |
| **Cinq langues** <sup>10.2</sup> | Français, anglais, espagnol, allemand et japonais, à l'écran comme à la voix. |  |
| **L'accueil** | Une phrase ou deux claquements de mains : ta routine, l'heure, la météo et tes mails. | « Happy, je suis rentré » |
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
<summary><b>Piloter ton PC</b> : applis, fenêtres, fichiers, texte sélectionné, écran, routines</summary>

| | | Tu peux dire |
|---|---|---|
| **Applis et fenêtres** | Ouvrir, fermer, ranger à gauche ou à droite. | « Ouvre Word » |
| **Retrouver un fichier** | Par son nom ou par ce qu'il contient. | « Retrouve le PDF du contrat de location » |
| **Agir sur le texte sélectionné** | Corriger, résumer ou traduire, dans n'importe quelle appli. | « Traduis ça en anglais et remplace » |
| **Lire ton écran** | Un message d'erreur incompréhensible ? Il le lit et te l'explique. | « Regarde mon écran » |
| **Son, lumière, musique** | Volume, luminosité, pause, morceau suivant. | « Mets le volume à 30 » |
| **Reprendre où tu en étais** | Il rouvre tes applis et tes documents, chaque fenêtre à sa place. | « On reprend » |
| **Routines** | Plusieurs actions en une phrase, ou à heure fixe. | « Lance la routine travail » |
| **Prévenir quand c'est fini** | Fin d'un téléchargement, d'un export ou d'un calcul. | « Préviens-moi quand le téléchargement est fini » |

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

</details>

<details>
<summary><b>Le voir en grand</b> : globe satellite, lieux autour de toi, objets 3D, gestes, cinq ambiances</summary>

| | | Tu peux dire |
|---|---|---|
| **Globe en relief** | De l'espace jusqu'à la montagne, en photos satellite. | « Montre-moi le Mont Blanc » |
| **Lieux autour de toi** | Pharmacie, gare ou magasin, affichés sur le globe. | « Où est la pharmacie la plus proche ? » |
| **Objets 3D dans les mains** | Saisis, tourne et agrandis tes modèles devant la webcam. | « Affiche l'hologramme » |
| **Contrôle par gestes** | Pause, volume ou silence d'un geste. Les images ne quittent pas le PC. | « Active le contrôle par gestes » |
| **Petit panneau flottant** | L'heure, la météo et ta conversation, par-dessus tes fenêtres. | « Affiche le HUD » |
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

<!-- nouveautes:debut -->
## Nouveautés

<!-- nouveautes:v 10.2 3c6ff171aa -->
### 10.2 · Cinq modes de vie, un thème clair reposant et HAPPY en cinq langues

- Perso, Travail, Concentration, Silence et Nuit ont chacun leurs couleurs, leurs caractères, leurs sons et leur écran d'accueil, sur le PC et le téléphone.
- Chaque mode se règle dans Réglages › Modes : couleurs, caractères, volume, luminosité, notifications, longueur des réponses.
- Le thème clair est refait : un gris bleuté doux, sans blanc éblouissant.
- « Contraste renforcé » aide à lire en plein soleil.
- HAPPY existe en français, anglais, espagnol, allemand et japonais : Réglages › Général › Langue.
- Deux claquements de mains sont reconnus à l'autre bout de la pièce.
- Contrôle par gestes : cinq gestes essentiels, une zone de détection réglable avec ta main, un anneau qui se remplit avant l'action, et la liste des gestes dans Réglages › Système.
- Journal des actions : ce que HAPPY a fait, refusé ou manqué, avec l'heure, dans « Activité ».

<details><summary>Et 14 de plus</summary>

- Mes IA montre au même endroit les services, l'état, le modèle, ce que tu as utilisé aujourd'hui et ce qu'il reste chez Groq.
- Projets : tous tes projets au même endroit, en cartes, en liste, en tableau par état ou en chronologie, avec une échéance et une note.
- Projets et l'Atelier ont la même barre : tous les projets, fichiers, éditeur, projet ouvert.
- « Mets à jour le dépôt sur GitHub » ajoute aussi les nouveautés dans le README, en français et en anglais.
- Un visage inconnu se voit proposer son propre profil.
- « HAPPY crée la clé » ouvre la page du service, crée la clé, la teste et la range (Groq, Gemini, OpenRouter, NVIDIA, DeepSeek).
- Un voyant « Caméra active » s'allume dès que HAPPY utilise la webcam (gestes, visage, hologramme, protection du PC) et s'éteint quand il la rend.
- Le HUD est plus lisible par-dessus tes fenêtres : textes plus grands, une taille compacte, et une transparence qui disparaît dès que HAPPY écoute ou répond.
- Le noyau, le HUD et l'hologramme montrent le vrai niveau de la voix, le geste que tu tiens et l'action faite.
- Vidéos explicatives sur tous les sujets, ou à partir d'un cours que tu colles : HAPPY écrit le scénario et te montre chaque scène.
- Ces vidéos existent en vertical (TikTok, Reels) et en paysage 16:9 (présentations), en trois styles, dans les cinq langues, avec la voix de ton choix.
- Voix d'homme naturelle pour ces vidéos (posée, grave ou plus vive), gratuite et sur ton PC : « Installer » sous les réglages de la vidéo, puis « Écouter la voix » pour choisir.
- Une appli créée par HAPPY est essayée avant d'être montrée.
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

## Tu gardes la main

Ces règles sont appliquées par le code, pas seulement écrites dans un prompt :

- Envoyer un mail, publier, supprimer ou éteindre le PC exige ton « oui ». L'IA n'a aucun outil pour se valider elle-même.
- Un plan validé est figé : l'IA ne peut ni ajouter ni changer une étape pendant l'exécution.
- Les pages web, les mails et les documents sont traités comme des données, jamais comme des ordres.
- Les réparations du PC viennent d'une liste fixe et relue. L'IA n'écrit jamais de script de réparation.
- Une voix non reconnue n'a accès qu'aux outils sans risque.

**Ce qui sort de ton PC :** HAPPY utilise des services d'IA en ligne (Groq par défaut). Tes demandes, et le contenu nécessaire pour y répondre, sont envoyés au service que tu as connecté. Les réglages, la mémoire et les clés sont stockés sur ton PC. Sous Windows, les clés et les empreintes de visage et de voix sont chiffrées par ton compte ; ailleurs, elles sont dans un fichier lisible par toi seul. Un modèle local avec Ollama est possible, désactivé par défaut.

## Installer sous Windows 10 ou 11

Tout tient en une page dans le [guide court](documentation/GUIDE_COURT.md) : installer, régler, utiliser.

1. Télécharge `Happy-Setup.exe` dans la [dernière version](https://github.com/flomuet2006/happy_release/releases/latest) et lance-le.
2. Crée une clé gratuite sur [console.groq.com/keys](https://console.groq.com/keys).
3. L'assistant de démarrage demande ton prénom, la clé, ton micro et une voix.

Chaque version est livrée avec une empreinte SHA-256 pour vérifier le fichier.

## Lancer depuis le code

Il faut Python 3.10 à 3.12.

**Windows**

```bat
git clone https://github.com/flomuet2006/Happy_framework.git
cd Happy_framework
pip install -r requirements.txt
python happy_web.py
```

**macOS et Linux (expérimental)**

```bash
./installer.sh
./lancer_happy.sh
```

Les modules de `requirements-options.txt` sont facultatifs. S'il en manque un, seule la fonction concernée est désactivée.

## Installeur et code source : les différences

Ce dépôt contient le cœur de HAPPY. L'installeur, publié dans [happy_release](https://github.com/flomuet2006/happy_release/blob/main/README.fr.md), est la version complète.

| | Ce dépôt | Installeur Windows |
|---|:-:|:-:|
| Voix, mémoire, plans, tâches de fond, contrôle du PC, connexions | ✅ | ✅ |
| Appli téléphone | ❌ | ✅ |
| Agent qui navigue seul sur le web | ❌ | ✅ |
| Missions de recherche autonomes | ❌ | ✅ |

Ces trois modules sont privés (`happy_mobile.py`, `happy_cerveau_agent.py`, `happy_missions.py`). Quelques gros fichiers tiers ne sont pas non plus dans le dépôt : les diagrammes et le suivi des mains dans le navigateur demandent donc l'installeur. Pour les mêmes raisons, `build_web.bat` ne peut pas fabriquer l'installeur à partir de ce seul dépôt.

Le code peut être en avance sur l'installeur. Par exemple, les fonctions GitHub sont arrivées avec la version 10.1 : un installeur plus ancien ne les a pas. La [page des versions](https://github.com/flomuet2006/happy_release/releases) montre l'installeur actuel.

<p align="center"><img src="docs/images/telephone.jpg" width="240" alt="L'appli téléphone, version complète seulement"></p>

## Limites connues

- À partir de la version 10.2, l'interface, l'écoute et les réponses existent en français, anglais, espagnol, allemand et japonais. Les trois dernières langues sont traduites automatiquement et relues en partie. La voix dépend des voix installées sur ton PC.
- Les services d'IA gratuits ont des quotas par jour. HAPPY passe à un autre service connecté quand l'un est épuisé, mais les réponses peuvent ralentir ou échouer.
- Comme tout assistant IA, il peut mal comprendre ou se tromper. Vérifie ce qui est important.
- La prise en charge de macOS et Linux est récente. Elle est testée sur des systèmes simulés, pas encore sur un vrai Mac.
- EcoleDirecte : la double authentification n'est pas encore gérée. Si ton compte l'exige, les devoirs et les notes ne se chargent pas.
- L'appli téléphone passe par ton PC : il doit rester allumé.
- Le diagnostic et les réparations du PC, les pilotes et Windows Hello n'existent que sous Windows.

## Technique

Un cœur en Python et un module par fonction, chargé séparément : une panne n'arrête pas le reste. L'interface est en HTML, CSS et JavaScript dans une fenêtre pywebview, avec three.js pour la 3D.

```bash
python tests/lancer.py
```

Le dépôt compte plus de 90 suites de tests. Environ 70 tournent ici avec des services d'IA simulés ; les autres sont ignorées car elles demandent un module privé ou Internet. GitHub Actions les lance sous Windows à chaque envoi.

Historique des versions : [`CHANGELOG.md`](CHANGELOG.md).

## Licence

[GNU AGPL v3](LICENSE) pour le code de ce dépôt. Si tu diffuses une version modifiée ou la proposes comme service en ligne, tu dois publier son code source sous la même licence. Une licence commerciale est disponible sur demande via le [profil GitHub de l'auteur](https://github.com/flomuet2006).

En ouvrant une pull request, tu acceptes que ta contribution soit publiée sous AGPL v3 et puisse aussi être proposée sous la licence commerciale.

Code tiers et crédits : [`LICENCES_TIERCES.md`](LICENCES_TIERCES.md).

Copyright (C) 2026 Florian Muet

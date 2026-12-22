[English](README.md) · **Français**

# HAPPY

**Un assistant personnel IA pour ton PC. Tu lui parles, il agit, et rien d'irréversible ne se fait sans ton « oui ».**

HAPPY répond à la voix ou à l'écrit, retient ce qui compte pour toi, tient ton agenda et tes tâches, et pilote ton ordinateur. Pour un travail plus long, il écrit un plan, attend ton accord, puis l'exécute étape par étape.

> **État du projet : en développement actif.** HAPPY est le projet personnel d'un étudiant en BTS SIO. Il est développé et utilisé sous Windows. Il reste des imperfections, et il change souvent.

![HAPPY demande l'autorisation avant de lire un dossier](docs/images/conversation.jpg)
<sub>Les captures du PC utilisent des données d'exemple.</sub>

**[Télécharger pour Windows](https://github.com/flomuet2006/happy_release/releases/latest)** · [Lancer depuis le code](#lancer-depuis-le-code) · [Limites](#limites-connues) · [Guide d'utilisation](GUIDE_HAPPY.html)

## Ce qu'il sait faire

| | |
|---|---|
| **Voix** | Mot de réveil, voix naturelles hors ligne (Piper, Kokoro), reconnaissance vocale sur le PC (Whisper) ou en ligne |
| **Plans** | Découpe une demande en étapes, te les montre, et ne les lance qu'après ton accord |
| **Tâches de fond** | Avance sur un travail long pendant que tu fais autre chose, et s'arrête pour demander avant toute action sensible |
| **Mémoire** | Des souvenirs que tu peux voir, modifier et supprimer, et des conversations retrouvables |
| **Quotidien** | Agenda, rappels, tâches, notes, minuteurs, météo, briefing du matin |
| **Études** | Questions sur tes documents de cours, fiches de révision, QCM et cartes mémoire |
| **PC** | Ouvre applis et fichiers, gère fenêtres et volume, diagnostique les lenteurs, propose des réparations |
| **Connexions** | Gmail et Google Agenda, Telegram, Discord, Spotify, Home Assistant, GitHub, outils MCP |

<p align="center"><img src="docs/images/documents.jpg" width="49%" alt="Une question sur un PDF"> <img src="docs/images/memoire.jpg" width="49%" alt="La carte de la mémoire"></p>
<p align="center"><img src="docs/images/scanner.jpg" width="49%" alt="Le scanner du PC en direct"> <img src="docs/images/globe.jpg" width="49%" alt="Le globe 3D"></p>

## Tu gardes la main

Ces règles sont appliquées par le code, pas seulement écrites dans un prompt :

- Envoyer un mail, publier, supprimer ou éteindre le PC exige ton « oui ». L'IA n'a aucun outil pour se valider elle-même.
- Un plan validé est figé : l'IA ne peut ni ajouter ni changer une étape pendant l'exécution.
- Les pages web, les mails et les documents sont traités comme des données, jamais comme des ordres.
- Les réparations du PC viennent d'une liste fixe et relue. L'IA n'écrit jamais de script de réparation.
- Une voix non reconnue n'a accès qu'aux outils sans risque.

**Ce qui sort de ton PC :** HAPPY utilise des services d'IA en ligne (Groq par défaut). Tes demandes, et le contenu nécessaire pour y répondre, sont envoyés au service que tu as connecté. Les réglages, la mémoire et les clés sont stockés sur ton PC. Un modèle local avec Ollama est possible, désactivé par défaut.

## Installer sous Windows 10 ou 11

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

- L'interface et les commandes vocales sont en français uniquement.
- Les services d'IA gratuits ont des quotas par jour. HAPPY passe à un autre service connecté quand l'un est épuisé, mais les réponses peuvent ralentir ou échouer.
- Comme tout assistant IA, il peut mal comprendre ou se tromper. Vérifie ce qui est important.
- La prise en charge de macOS et Linux est récente. Elle est testée sur des systèmes simulés, pas encore sur un vrai Mac.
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

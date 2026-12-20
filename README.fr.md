[English](README.md) · **Français**

# H.A.P.P.Y. 9.9

**Un assistant personnel vocal en français, pour Windows, macOS et Linux, qui tourne sur ton PC.**
Il parle, il écoute, il s'occupe de ton agenda, de tes tâches, de tes révisions, de ton PC et de ta maison, et il se pilote aussi depuis ton téléphone. Projet personnel d'un étudiant en BTS SIO.

> **Version 9.9.** Le quotidien sans IA (rappels, réveil, agenda, tâches, notes, liste de courses, brief du matin), la reconnaissance du visage à l'ouverture (profil de chacun), la qualité de la connexion, HAPPY CORE sur le téléphone et des confirmations plus sûres pour les outils MCP. Les installations existantes peuvent recevoir les mises à jour depuis Réglages › Système › Mises à jour.

![La console de HAPPY](docs/captures/console.jpg)

---

## Ce qu'il sait faire

| | |
|---|---|
| 🎙️ **Voix** | « Happy » pour le réveiller (ou **le nom que tu lui donnes** : Max, Nova…), conversation en temps réel, voix naturelles sur le PC (Piper, Kokoro), transcription locale (Whisper), reconnaissance de qui parle |
| 🧠 **Cerveau** | Groq en ligne + **passerelle multi-fournisseurs** (Gemini, Mistral, OpenRouter, NVIDIA, Cloudflare, Cohere, Z.ai, Ollama Cloud et autres services compatibles). HAPPY bascule si un service est saturé ou indisponible, puis le réessaie quand il revient. Ollama est un moteur local facultatif, désactivé par défaut. Les clés de la passerelle sont protégées par le coffre du système |
| 🧭 **Plans en plusieurs étapes** | « Prépare-moi une fiche sur le modèle OSI et envoie-la sur mon téléphone » : HAPPY propose un plan, **tu valides**, il l'exécute étape par étape. Un plan réussi devient une **compétence** réutilisable |
| 🛠 **Mode Travail** | Pour un objectif ouvert, HAPPY agit, regarde le résultat, se corrige et **vérifie** (un 2e modèle relit) ; il demande avant toute action sur le PC. **Bac à sable Python** pour calculer, analyser un Excel, tracer un graphique |
| 🧠 **Conseil de modèles** | « Réfléchis bien » : un modèle rédige, un **autre** le critique, le premier corrige. Gratuit |
| ▦ **Mini-applis** | « Crée-moi un suivi de mes notes » : HAPPY code une petite appli isolée (ni réseau, ni accès à HAPPY) qui garde ses données |
| ⚕ **Docteur PC** | Mesure le disque, la mémoire, le démarrage, le Wi-Fi, le DNS et l'alimentation, propose des réparations **vérifiées** avec le gain attendu, crée un point de restauration, re-mesure l'avant / après, annulable. **Pilotes** : cherche seul chez Windows Update, dans le catalogue Microsoft et chez le fabricant (HP), télécharge, **vérifie la signature**, installe après ton « oui » |
| ❖ **Révision** | QCM et cartes mémoire générés depuis **tes cours**, répétition espacée (les cartes ratées reviennent vite), sur le PC et le téléphone |
| 📌 **Personnalisation** | Mémoire visible et modifiable, souvenirs épinglés, **consignes permanentes**, heures calmes, **bilan de la semaine**, **conversations retrouvables** (« de quoi on a parlé mardi ? »), **vigie** (« surveille pour moi : si mon disque passe sous 20 Go ») |
| 🗓️ **Quotidien** | Agenda et rappels, tâches, notes, minuteurs, Pomodoro, briefing du matin, météo, actualités, veilles (« préviens-moi quand le prix baisse ») |
| 📚 **Études** | Chat IA avec tes documents de cours, fiches de révision, résumés de vidéos YouTube, dossier « À retenir », diagrammes UML |
| 🖥️ **PC** | Ouvrir des applis et des sites, fenêtres, volume, médias, lecture de l'écran, modes (« lance le mode travail »), protocole sécurité |
| 🌍 **Hologramme** | Globe 3D façon Google Earth, objets 3D, pilotage aux mains (webcam), à la voix ou à la souris |
| 📱 **Téléphone** | Appli web (iPhone, Android) : discussion, voix, photos et documents, télécommande, réveil du PC à distance, armurerie cinématique HAPPY et ses commandes PC, **notifications à boutons**, « **Dis Siri, demande à HAPPY** ». **Plusieurs PC** reliés : un seul lien sur le téléphone (il passe sur le PC allumé), et les mêmes souvenirs, tâches, agenda et notes sur chacun |
| 🔌 **Connexions** | Gmail et Google Agenda, Telegram, Discord, Instagram, Home Assistant, Spotify, outils MCP (recherche Consensus et actions Zapier facultatives) |
| 🎬 **Mode démo** | HAPPY se filme tout seul et monte une vidéo verticale (sous-titres, musique, miniature) |
| ✨ **Vidéos explicatives** | « Fais une vidéo explicative sur… » : une vidéo animée façon vulgarisation (illustrations animées, titres, sous-titres mot à mot, voix, musique), dessinée sur ton PC |

<p align="center"><img src="docs/captures/plan.jpg" width="49%" alt="Un plan à valider"> <img src="docs/captures/atelier.jpg" width="49%" alt="L'Atelier"></p>
<p align="center"><img src="docs/captures/diagnostic.jpg" width="49%" alt="Santé du cerveau"> <img src="docs/captures/outils.jpg" width="49%" alt="Outils et GitHub Manager"></p>
<p align="center"><img src="docs/captures/docteur.jpg" width="49%" alt="Docteur PC"> <img src="docs/captures/mes-ia.jpg" width="49%" alt="Mes IA"></p>
<p align="center"><img src="docs/captures/telephone.jpg" width="260" alt="L'appli téléphone"></p>

---

## Sous contrôle humain, par construction

Les règles de sécurité sont **dans le code**, pas seulement dans un prompt :

- **Rien d'irréversible sans toi.** Un mail n'est envoyé, une publication n'est postée, le PC n'est éteint qu'après **ton** « oui ». L'IA n'a aucun outil pour se valider elle-même.
- **Réparations du PC écrites à l'avance.** L'IA ne fabrique jamais de script : le Docteur PC n'exécute que des réparations relues, validées par toi et par la fenêtre d'autorisation de Windows, après un point de restauration.
- **Outils externes (MCP) bridés.** Un outil qui peut modifier ou supprimer n'est jamais lancé par l'IA : il attend ton « oui ».
- **Pilotes vérifiés.** Seulement depuis Microsoft ou HP, en HTTPS, signature et empreinte contrôlées, et contrôlées à nouveau au moment d'installer.
- **Plans figés.** Un plan validé s'exécute tel quel. Seuls les résultats des étapes précédentes y sont insérés, et ils sont traités comme des données. Une liste blanche interdit les envois, suppressions et extinctions dans un plan.
- **Téléphone et voix inconnue.** Depuis le téléphone, Telegram ou une voix non reconnue, seuls les outils sans risque sont permis.
- **Ton contenu reste une donnée.** Pages web, mails et documents ne peuvent pas donner d'ordres à HAPPY.
- **Tes réglages t'appartiennent.** Tes consignes ne peuvent ni modifier les protections ni être changées par l'IA.
- **Tes clés restent sur ton PC.** Les notifications sont chiffrées de bout en bout vers ton téléphone. Les boutons des notifications utilisent une clé à usage unique.

---

## Installation (Windows 10 / 11)

**Le plus simple :** télécharge `Happy-Setup.exe` dans les [Releases](../../releases) et lance-le. Au premier démarrage, un **assistant** t'accompagne en 2 minutes : prénom, clé Groq, micro et voix, couleurs, consignes.

**Depuis le code source :**

1. Installe **Python 3.10 à 3.12** depuis python.org, en cochant « Add python.exe to PATH ».
2. Lance `build_web.bat`. Il crée l'environnement, installe les dépendances et fabrique l'exécutable.
   Pour un essai rapide sans exécutable : `pip install -r requirements.txt`, puis double-clic sur `Lancer_HAPPY_Web.pyw`.
3. Crée une clé gratuite sur [console.groq.com/keys](https://console.groq.com/keys) et colle-la dans l'assistant de démarrage.

Les modules de `requirements-options.txt` sont facultatifs : si l'un manque, seule la fonction concernée est désactivée.

## Installation (macOS et Linux)

Depuis le code source, sans droit administrateur :

```bash
./installer.sh        # crée .venv, installe les modules, ajoute HAPPY au menu des applications
./lancer_happy.sh     # lance HAPPY (fenêtre WebKit sous macOS, Qt sous Linux, sinon le navigateur)
```

Sous Linux, quelques outils du système rendent le contrôle du PC complet (tous facultatifs) :
`sudo apt install xdg-utils playerctl brightnessctl wmctrl xdotool xprintidle libnotify-bin espeak-ng portaudio19-dev`.
Le raccourci clavier global passe par `pynput` (installé par `installer.sh`).

| | Windows | macOS | Linux |
|---|:-:|:-:|:-:|
| Interface, cerveau, mémoire, agenda, révisions, téléphone, voix (Piper, Kokoro, Whisper, Parakeet) | ✅ | ✅ | ✅ |
| Ouvrir fichiers, dossiers et applis, volume, musique, luminosité, verrouiller, éteindre (après ton « oui ») | ✅ | ✅ | ✅ |
| Fenêtres (lister, premier plan, minimiser, fermer) | ✅ | ✅ | ✅ X11 (wmctrl) |
| Démarrage avec la session, raccourci global, écran du PC sur le téléphone, protocole sécurité | ✅ | ✅ | ✅ |
| Icône dans la barre des tâches | ✅ | ❌ | ✅ |
| Docteur PC, pilotes, Windows Hello, agir sur la sélection | ✅ | ❌ | ❌ |

Sous macOS, accepte la demande « Accessibilité » la première fois que HAPPY pilote une fenêtre ou verrouille l'écran.

**Le téléphone :** Réglages › Téléphone, puis scanne le QR code. Hors de chez toi, passe par Tailscale (gratuit).

Le guide complet est dans [`GUIDE_HAPPY.html`](GUIDE_HAPPY.html).

---

## Tests

```bash
python tests/lancer.py
```

Plus de 90 suites automatiques, lancées aussi par GitHub Actions sous Windows à chaque envoi. La plupart tournent hors réseau et sans clé : l'IA, Groq et les fournisseurs sont simulés. La suite `t_reveil` nécessite Internet ; pour la sauter, définis `JARVIS_SANS_RESEAU=1`. Les suites couvrent les protections, les plans, le secours multi-fournisseurs, le téléphone, les pilotes, la voix, les rappels et le cerveau local Ollama.

---

## Technique

- **Python** : le cœur, et un module par fonction, chargé indépendamment. Un module en panne ne fait pas tomber HAPPY.
- **Interface** : HTML/CSS/JS dans pywebview. La 3D est faite avec three.js.
- **IA** : Groq et des fournisseurs compatibles OpenAI, avec bascule entre services connectés. Ollama est facultatif et désactivé par défaut ; active-le dans Réglages › Happy IA, puis redémarre Happy. Il privilégie le modèle local pour les demandes simples et le modèle principal pour le code, la recherche et le raisonnement. Les téléchargements de modèles demandent un clic explicite. L'IA maison expérimentale de Happy reste un composant séparé. La transcription vocale locale Whisper reste disponible.
- **Téléphone** : PWA avec Web Push (RFC 8030/8291/8292), mises en œuvre avec le seul module `cryptography`.

Le dossier `docs/` contient les captures ; `CHANGELOG.md` contient l'historique des versions.

### Charge processeur

Whisper se charge lors de sa première utilisation. Le nombre de threads se règle dans `~/.happy/config.json` avec `whisper_threads`. Lorsque le routeur facultatif est activé, Ollama utilise le réglage `ollama_threads`, limité au nombre de cœurs disponibles. Happy n'installe pas Ollama et ne télécharge aucun modèle sans action de l'utilisateur.

## Licence

HAPPY est un **logiciel libre** sous licence **GNU AGPL version 3** (voir [`LICENSE`](LICENSE)).

    Copyright (C) 2026 Florian Muet

    Ce programme est libre : vous pouvez le redistribuer et/ou le modifier selon les termes
    de la Licence Publique Générale Affero GNU (AGPL) publiée par la Free Software Foundation,
    version 3 de la licence, ou (à votre choix) toute version ultérieure.
    Ce programme est distribué dans l'espoir qu'il sera utile, mais SANS AUCUNE GARANTIE.

En résumé : tu peux utiliser, étudier, modifier et redistribuer HAPPY. Si tu diffuses une version modifiée, **ou si tu la proposes comme service en ligne**, tu dois publier son code source complet sous AGPL v3.

**Licence commerciale disponible sur demande** : pour intégrer HAPPY dans un produit ou un service sans les obligations de l'AGPL, contacte l'auteur via son profil GitHub.

Ce dépôt contient le cœur de HAPPY. Trois modules de la version complète restent privés : le cerveau agent qui planifie seul (`happy_cerveau_agent.py`), les missions de fond (`happy_missions.py`) et l'accès depuis le téléphone (`happy_mobile.py`). Sans eux, HAPPY démarre et fonctionne ; ces fonctions sont simplement désactivées.

Contributions : en proposant une modification (pull request), tu acceptes qu'elle soit publiée sous AGPL v3 et que l'auteur puisse aussi la proposer sous sa licence commerciale.

Le code tiers garde sa propre licence : voir [`LICENCES_TIERCES.md`](LICENCES_TIERCES.md). Le routeur et le cerveau local s'inspirent de l'architecture d'OpenJarvis (Stanford, Apache 2.0, compatible avec l'AGPL v3 ; voir `LICENCE_OpenJarvis_Apache-2.0.txt`).

*License (EN): HAPPY is free software under the GNU AGPL v3. A commercial license is available on request. Three modules of the full version (autonomous agent brain, background missions, phone access) are kept private.*

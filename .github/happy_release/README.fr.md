[English](README.md) · **Français**

# HAPPY : téléchargements et mises à jour

**HAPPY est un assistant personnel IA pour Windows, avec des versions Mac et Linux en bêta. Tu lui parles, il agit, et rien d'irréversible ne se fait sans ton « oui ».**

**[Télécharger la dernière version](../../releases/latest)** · [Ce que HAPPY sait faire, en images](https://github.com/flomuet2006/Happy_framework/blob/main/README.fr.md)

> **État du projet : en développement actif.** HAPPY est le projet personnel d'un étudiant en BTS SIO. Il reste des imperfections, et il change souvent.

![HAPPY demande l'autorisation avant de lancer une action](https://raw.githubusercontent.com/flomuet2006/Happy_framework/main/docs/images/conversation.jpg)

## Ce que HAPPY fait pour toi

| | |
|---|---|
| **Lui parler** | Mot de réveil, voix naturelles hors ligne, reconnaissance de ta voix, cinq langues |
| **Organiser ta journée** | Point du matin, agenda, rappels, tâches, courses, minuteurs, bilan de la semaine |
| **Réussir tes études** | Questions sur tes cours, quiz, cartes mémoire, notes de cours, emploi du temps, portfolio |
| **Piloter ton PC** | Applis, fenêtres, fichiers, texte sélectionné, écran, routines |
| **Soigner ton PC** | Scanner en direct, pannes expliquées, réparations, pilotes, mode Boost |
| **Lui confier un travail** | Plans, tâches de fond, recherches, navigation web, surveillance d'un prix |
| **Créer et coder** | Mini-applis, atelier de code, images, calculs et graphiques, GitHub, projets |
| **Se souvenir de toi** | Souvenirs modifiables, conversations retrouvables, dossier À retenir, profils |
| **L'avoir sur ton téléphone** | Appli reliée au PC, notifications, écran du PC en direct, Telegram, Discord |
| **Se brancher à tes services** | Gmail, Google Agenda, WhatsApp, Discord, Instagram, Spotify, maison, outils MCP |
| **Le voir en grand** | Globe satellite, lieux autour de toi, objets 3D, gestes, cinq ambiances |
| **Garder le contrôle** | Ton oui, clés chiffrées, protection du PC, choix de l'IA, sauvegardes |

Le [détail des 92 capacités](https://github.com/flomuet2006/Happy_framework/blob/main/README.fr.md#ce-que-happy-sait-faire), avec des phrases à dire et des captures, est dans Happy_framework. Les plus récentes y sont marquées 10.1 ou 10.2 : elles demandent un installeur de cette version ou plus récent.

## Deux dépôts

| | Ce qu'il contient |
|---|---|
| **happy_release** (celui-ci) | Les fichiers à installer pour Windows, Mac et Linux. Les HAPPY déjà installés y cherchent aussi leurs mises à jour. |
| **[Happy_framework](https://github.com/flomuet2006/Happy_framework/blob/main/README.fr.md)** | Le code source, les fonctions, les limites connues et les tests. |

Chaque version publiée ici est faite avec le code qui porte la même étiquette dans Happy_framework (par exemple `v10.2.1`). Entre deux versions, le code peut être en avance. La [page des versions](../../releases) montre ce que tu peux installer aujourd'hui.

## Installer

### Windows 10 ou 11

1. Télécharge `Happy-Setup.exe` dans la [dernière version](../../releases/latest) et lance-le.
2. Crée une clé gratuite sur [console.groq.com/keys](https://console.groq.com/keys).
3. L'assistant de démarrage demande ton prénom, la clé, ton micro et une voix.

### Mac (bêta)

1. Télécharge le fichier de ton Mac dans la [dernière version](../../releases/latest) : `HAPPY-Mac-Apple-Silicon.dmg` (puce M1 ou plus récente) ou `HAPPY-Mac-Intel.dmg`. Le menu Pomme › **À propos de ce Mac** dit lequel tu as.
2. Ouvre-le et fais glisser HAPPY dans **Applications**.
3. Ouvre HAPPY. macOS le bloque la première fois, car l'appli n'est pas enregistrée chez Apple : va dans **Réglages Système › Confidentialité et sécurité**, descends jusqu'à **Sécurité**, puis clique sur **Ouvrir quand même**. Ce bouton reste affiché environ une heure.
4. Accepte le micro quand macOS le demande.

### Linux (bêta)

1. Télécharge `HAPPY-Linux-x86_64.AppImage` dans la [dernière version](../../releases/latest). Il faut un PC 64 bits (Intel ou AMD) sous Ubuntu 22.04 ou un système aussi récent.
2. Autorise-le à se lancer : clic droit › **Propriétés** › **Exécutable comme un programme**, ou `chmod +x HAPPY-Linux-x86_64.AppImage`.
3. Double-clique dessus.

Les versions Mac et Linux arrivent avec la 10.2.1, un peu après celle de Windows. Elles démarrent sur les machines de GitHub avant d'être publiées, mais la voix, le micro et la caméra n'y sont pas essayés : dis-moi ce qui coince dans les [Issues](https://github.com/flomuet2006/Happy_framework/issues). La réparation du PC, les pilotes, Windows Hello et l'agent qui clique dans tes fenêtres n'existent que sous Windows.

### Ensuite

Si HAPPY est déjà installé, il propose la mise à jour de lui-même. Sous Windows il l'installe ; sur Mac et Linux il ouvre le téléchargement, et tu remplaces l'ancien fichier.

Pour vérifier ton téléchargement, compare ce résultat avec l'empreinte SHA-256 de la version :

```
Windows   Get-FileHash .\Happy-Setup.exe -Algorithm SHA256
Mac       shasum -a 256 HAPPY-Mac-Apple-Silicon.dmg
Linux     sha256sum HAPPY-Linux-x86_64.AppImage
```

Le fichier `fichiers-pour-la-fabrication.zip` ne s'installe pas : il sert à fabriquer les versions Mac et Linux.

## À savoir

- **Tes données :** les réglages, la mémoire et les clés sont stockés sur ton PC. Tes demandes, et le contenu nécessaire pour y répondre, sont envoyés au service d'IA en ligne que tu as connecté (Groq par défaut).
- **Licence :** le code publié dans Happy_framework est sous [GNU AGPL v3](https://github.com/flomuet2006/Happy_framework/blob/main/LICENSE). Les versions à installer contiennent aussi trois modules privés dont le code n'est pas publié : l'appli téléphone, l'agent qui navigue sur le web et les missions de recherche autonomes.
- **Anciens noms :** HAPPY a porté d'autres noms avant la version 6.4, et d'anciens fichiers peuvent encore les contenir.

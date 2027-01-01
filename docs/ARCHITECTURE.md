[English](ARCHITECTURE.en.md) · **Français**

# Architecture et choix techniques

HAPPY est un programme Python qui tourne sur le PC. Son interface est une page web affichée dans une fenêtre, et chaque fonction vit dans son propre module.

## Le chemin d'une demande

```mermaid
flowchart TD
    U["Tu parles ou tu écris"] --> I["Interface web<br/>dossier web/"]
    I --> S["Serveur local<br/>happy_serveur.py"]
    S --> C["Conversation<br/>happy_conversation.py"]
    C <--> P["Services d'IA<br/>happy_ia.py, happy_passerelle.py"]
    C -->|"l'IA demande un outil"| G["Guardian<br/>happy_guardian.py"]
    G -->|refusé| C
    G -->|autorisé| R["Registre des outils<br/>happy_registre.py"]
    R -->|"action risquée"| O{"Ton « oui » ?"}
    R -->|"sans risque"| M["Module de la fonction"]
    O -->|oui| M
    O -->|non| C
    M -->|résultat| C
    C --> U
```

L'IA propose une action, mais c'est du code ordinaire qui décide si elle a lieu. Certains modules, comme les plans de l'agent, gèrent eux-mêmes leur demande de « oui ».

## Où trouver quoi

Les modules sont tous au premier niveau du dépôt, avec un nom qui dit leur rôle.

| Je cherche | Fichiers |
|---|---|
| Le point de départ et les réglages | `happy.py` |
| La conversation et les appels à l'IA | `happy_conversation.py`, `happy_ia.py`, `happy_passerelle.py` |
| Les autorisations | `happy_guardian.py`, `happy_permissions.py`, `happy_registre.py` |
| L'agent et ses plans | `happy_agent.py`, `happy_copilote.py` (souris et clavier) |
| La voix | `happy_voix.py`, `happy_ecoute.py` |
| La mémoire | `happy_memoire.py`, `happy_semantique.py` |
| Les modèles 3D | `happy_modeles3d.py`, `happy_forge.py`, `web/holo-*.js` |
| Les secrets | `happy_coffre.py`, `happy_secrets.py` |
| L'interface | `web/` |
| Les tests | `tests/lancer.py`, `tests/suites/` |

## Les choix, et pourquoi

### Le code décide, pas l'IA

**Problème.** Une IA peut se tromper, ou suivre un ordre caché dans une page web ou un mail.

**Choix.** Chaque outil a un niveau de risque déclaré dans `happy_registre.py`. Une action risquée est mise en attente avec sa description exacte, et seul un message de l'utilisateur la débloque. Un plan validé garde une empreinte : s'il a changé entre-temps, `happy_agent.py` le refuse.

**Limite.** L'utilisateur doit lire avant de dire « oui ».

### Isoler le code écrit par l'IA

**Problème.** HAPPY peut écrire un petit programme pour faire un calcul ou un graphique. Ce programme n'est pas sûr par nature.

**Choix.** `happy_python_isole.py` le lance dans un processus séparé, arrêté au bout de 30 secondes. Des crochets d'audit Python refusent les accès interdits. Sous Windows, un « objet Job » limite aussi la mémoire et empêche de lancer d'autres programmes.

**Limite.** Ce n'est pas une machine virtuelle, et l'isolation est moins forte hors de Windows.

### Plusieurs services d'IA

**Problème.** Les offres gratuites ont des quotas, et un service peut tomber en panne.

**Choix.** `happy_passerelle.py` classe l'erreur (quota, clé refusée, réseau), met le service en pause et envoie la même demande au suivant. L'idée vient du projet 9router, réécrite en Python.

**Limite.** Deux services ne répondent pas de la même façon : la qualité peut changer en cours de route.

### Une interface web dans une application de bureau

**Problème.** Il fallait de la 3D et des animations, sur le PC comme sur le téléphone.

**Choix.** L'interface est en HTML, CSS et JavaScript, sans framework, dans une fenêtre pywebview. Le serveur n'écoute que sur le PC (`127.0.0.1`), sur un port tiré au hasard. Il demande un jeton et vérifie l'en-tête `Host`. L'accès depuis le téléphone passe par un module à part, qui n'est pas dans ce dépôt.

**Limite.** Il faut tenir deux langages, et l'interface compte beaucoup de fichiers JavaScript.

### Un module par fonction

**Problème.** `happy.py` avait dépassé 6 000 lignes.

**Choix.** Il a été découpé, et il en fait environ 1 900 aujourd'hui. Un module qui ne se charge pas est noté dans le journal, et les autres continuent.

**Limite.** Le premier niveau du dépôt contient beaucoup de fichiers. Les ranger en dossiers est une amélioration possible.

### Les secrets chiffrés par Windows

**Problème.** Les clés d'API et les mots de passe étaient en clair dans le fichier de réglages.

**Choix.** `happy_coffre.py` les chiffre avec le compte Windows (DPAPI). Copié sur un autre PC, le fichier est illisible.

**Limite.** Sous macOS et Linux, le fichier est seulement réservé à l'utilisateur, sans chiffrement.

## Les tests

`python tests/lancer.py` lance les suites avec des services d'IA simulés et compare chaque résultat à celui attendu. GitHub Actions les lance sous Windows, Linux et macOS à chaque envoi.

HAPPY les lance aussi avant l'envoi (`happy_essais.py`), sur une copie de ce que GitHub recevra et sur le seul système du PC. En cas d'échec, une IA peut proposer une correction du code, gardée seulement si tous les tests passent. Si elle n'y arrive pas, la plus forte des IA gratuites déjà connectées essaie à son tour. Elle n'a pas le droit de modifier les tests.

## Publier une version

**Problème.** Le code est dans un dépôt, les fichiers à installer dans un autre : ils peuvent finir par ne plus dire la même chose.

**Choix.** `publier_github.py` refuse de publier l'installeur Windows si le code en ligne n'est pas exactement le sien, puis pose la même étiquette (`v10.2.1`) des deux côtés. GitHub fabrique alors les versions Mac et Linux à partir de ce code (`construire_app.py`), les démarre une fois, et ne les publie que si elles répondent. Les consignes de happy_release sont rangées ici, dans `.github/happy_release/`, et recopiées à chaque publication.

« Publie l'installateur » enchaîne le tout depuis le PC du créateur (`happy_publication.py`) : numéro, envoi du code après les tests et le « oui », fusion si tous les tests de GitHub réussissent, puis une fenêtre séparée (`publier_tout.bat`) pour la fabrication, la signature et la mise en ligne. L'installeur Windows est fabriqué par GitHub (`publier_windows.py`) et passe par une Release en brouillon ; si GitHub n'y arrive pas, le PC le fabrique lui-même. La signature se fait toujours sur le PC. Chaque étape est notée : une publication interrompue reprend où elle s'est arrêtée. L'IA n'y a pas accès, et la phrase de passe n'est tapée que dans cette fenêtre.

**Limite.** Ce démarrage ne vérifie ni la voix, ni le micro, ni la caméra.

Le code repris d'autres projets est cité dans [`LICENCES_TIERCES.md`](../LICENCES_TIERCES.md).

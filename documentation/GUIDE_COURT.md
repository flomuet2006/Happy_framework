# HAPPY en une page

Installer, régler, utiliser. Le guide complet, avec les images, est dans `GUIDE_HAPPY.html`.

## 1. Installer (10 minutes)

Il faut un PC sous Windows 10 ou 11 (ou un Mac, ou Linux : versions bêta), Internet, et environ 2 Go libres. Un micro est utile, pas obligatoire.

**Sous Windows, avec l'installeur**

1. Double-clique sur `Happy-Setup.exe`. Si Windows affiche « Windows a protégé votre ordinateur », clique sur **Informations complémentaires**, puis **Exécuter quand même**.
2. Clique sur **Suivant** jusqu'à la fin et laisse **Lancer HAPPY** coché.

**Sur Mac (bêta)** : ouvre `HAPPY-Mac-Apple-Silicon.dmg` (puce M1 ou plus récente) ou `HAPPY-Mac-Intel.dmg`, et fais glisser HAPPY dans **Applications**. La première fois, macOS le bloque : **Réglages Système › Confidentialité et sécurité › Ouvrir quand même**.

**Sous Linux (bêta)** : clic droit sur `HAPPY-Linux-x86_64.AppImage` › **Propriétés** › **Exécutable comme un programme**, puis double-clique dessus.

**Avec le dossier du code (fichier .zip)**

1. Installe Python 3.12 depuis [python.org](https://www.python.org/downloads/) et coche **Add python.exe to PATH**.
2. Décompresse le .zip dans un dossier simple, par exemple `Documents\HAPPY`.
3. Ferme HAPPY s'il tourne, puis double-clique sur `build_exe.bat`. Il prépare un Python réservé à HAPPY, puis fabrique l'installeur. Le dossier `.venv` est recréé à chaque fois.
4. Double-clique sur `Lancer_HAPPY_Web.pyw`, ou installe `installateur\Happy-Setup.exe`. Cet installeur n'est créé que si le logiciel gratuit [Inno Setup](https://jrsoftware.org/isinfo.php) est sur le PC.

**Le code sur macOS ou Linux** : `./installer.sh`, puis `./lancer_happy.sh`. Sous Ubuntu, `sudo apt install libxcb-cursor0 portaudio19-dev` avant l'installation donne la fenêtre et le micro.

**Changer de version** : décompresse le nouveau .zip dans un dossier neuf, pas par-dessus l'ancien, et lance HAPPY depuis ce dossier. S'il en restait un ouvert près de l'horloge, le nouveau le ferme. La date de la version est en bas du menu de gauche.

Une nouvelle version garde tes réglages, ta mémoire et tes clés : ils sont dans ton dossier personnel, pas dans celui du programme.

## 2. Régler (5 minutes)

| Ordre | À faire | Où |
|---|---|---|
| 1 | Suis l'accueil : ton prénom, l'IA, le micro, une voix | s'ouvre au premier démarrage |
| 2 | Connecte une IA. Groq est gratuit : crée une clé sur [console.groq.com/keys](https://console.groq.com/keys) et colle-la | **Mes IA** |
| 3 | Choisis ta langue : français, anglais, espagnol, allemand ou japonais | Réglages › Général › Langue |
| 4 | Installe une voix dans cette langue | Réglages › Audio |
| 5 | Règle tes modes : Perso, Travail, Concentration, Silence, Nuit | Réglages › Modes |

Facultatif, et éteint tant que tu ne l'allumes pas :

- **Claquements** : Réglages › Audio › « Régler sur mes claquements ».
- **Gestes** : Réglages › Système › Contrôle par gestes, puis « Régler la zone avec ma main ».
- **Visage** : Réglages › Profils. Rien n'est enregistré sans un nom et ton « oui ».

## 3. Utiliser

Dis « Happy », puis ta demande. Tu peux aussi l'écrire.

| Tu veux | Dis |
|---|---|
| Un rappel | « Mets-moi un rappel pour 19 h 10 » |
| Du calme pour travailler | « Mode concentration pendant 50 minutes » |
| Un projet | « Crée un projet appelé Site du lycée » |
| Le petit panneau, l'hologramme | « Affiche le HUD », « Affiche l'hologramme » |
| L'atelier d'Iron Man | « Happy, t'es là ? », puis « Ouvre un nouveau projet, appelle-le Mark 2 » |
| Qu'il se présente | « Happy, présente-toi » |
| Sa présentation en vidéo | « Fais la vidéo de ta présentation » |
| Éteindre le PC plus tard | « Éteins le PC dans 30 minutes » |
| Une vidéo | « Fais une vidéo sur la photosynthèse en format paysage » |
| Le faire taire | « Stop » |

**Une vidéo sur un cours** : Réglages › Système › Vidéo explicative animée › « Partir d'un cours ». Colle ton texte, clique sur « Préparer l'aperçu », relis chaque scène, corrige ou retire ce qui ne va pas, puis « Oui, exporter la vidéo ». Elle arrive dans `Documents\HAPPY\Démos`. HAPPY ne publie rien. Pour une voix d'homme naturelle, clique une fois sur « Installer » sous les réglages de la vidéo (gratuit, 130 Mo), puis sur « Écouter la voix » pour choisir.

**Une appli** : page Applis, décris-la et clique sur « Créer l'appli ». HAPPY l'écrit, l'essaie, la corrige si elle plante ou n'affiche rien, puis l'ouvre (1 à 3 minutes avec Groq seul). « Réparer » refait un essai.

**Ce que HAPPY a fait** : le bouton **Activité**, onglet Journal. Les actions sensibles attendent toujours ton « oui ».

## 4. Tes données

Réglages, mémoire, journal, empreintes de visage et de voix restent sur ton PC. Tes demandes partent vers l'IA que tu as connectée. La webcam ne sert que si tu l'allumes : le voyant « Caméra active » le montre, et un clic la coupe.

## 5. Si ça ne marche pas

| Problème | Solution |
|---|---|
| « IA hors ligne » | Mes IA : vérifie la clé avec « Tester » |
| Il n'entend rien | Réglages › Audio : choisis le bon micro |
| Il répond par écrit seulement | Installe une voix dans la langue choisie : Réglages › Audio |
| L'hologramme rame | Réglages › Système affiche les images par seconde ; ferme les jeux, la netteté baisse toute seule |
| Autre chose | **Entretien › Diagnostic**, ou `REPARER_HAPPY.bat` |

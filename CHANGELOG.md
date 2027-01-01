# HAPPY 10.5 : liste des changements

## 10.5 · LA TABLETTE HOLOGRAMME

- **La tablette hologramme** : tiens une feuille avec deux marqueurs, ou ton téléphone, devant la webcam : elle devient l'écran de HAPPY (heure, agenda, mails, état du PC, modèle 3D). Et avec « Scanner », c'est ton téléphone qui voit le panneau.
- **Les panneaux se décrochent** : pince une page de la tablette et tire, elle flotte où tu la laisses, même sans la feuille. À deux mains elle devient un écran géant, d'un geste vif tu la jettes. Le modèle 3D sort aussi : pose-le sur ta main ouverte, ou écarte les deux poings pour séparer ses pièces. À la voix : « détache la page », « agrandis le panneau », « sors l'objet », « range les panneaux ».
- **De la matière et de la lumière** : un panneau se construit en particules et se désagrège quand il part, ton doigt fait des étincelles, et les panneaux éclairent en bleu tes mains, ton visage et la pièce. Ta main passe devant les panneaux en vol.
- **« Mets le gant »** : un gant d'armure se pose plaque par plaque sur ta main filmée. Paume ouverte vers la webcam, il se charge ; pousse la main ou dis « tire », et il tire.
- **« Mets le casque »** : ton visage en gros plan, comme vu de l'intérieur du casque, avec l'heure, le PC, la météo et ton agenda qui flottent autour et bougent avec ta tête. Ton visage est cherché sur le PC, rien n'est enregistré ni envoyé.
- **« Analyse ça »** : montre un objet à la webcam. HAPPY le balaie, l'entoure, écrit ce qu'il en sait et te le dit. Une photo de l'objet part chez l'IA qui voit, seulement quand tu le demandes.
- **La conversation sur la tablette** : pose ta question, la réponse de HAPPY s'écrit sur le panneau, écran par écran, avec l'image s'il en a créé une. Puis la page que tu regardais revient. La page « Parler » ouvre le micro, sur le PC comme dans le « Scanner » du téléphone.
- **« Qu'est-ce que j'ai raté ? »** : HAPPY résume ce qui est arrivé en ton absence et prépare une réponse à un mail. Elle s'affiche, tu la changes si tu veux, et rien ne part sans toi.
- **« Regarde-moi »** : une photo de la webcam, seulement quand tu le demandes et jamais gardée. HAPPY dit ce qu'il voit : ta tenue, ce que tu tiens, la pièce.
- **La caméra s'explique** : si Windows la bloque, HAPPY te le demande, ouvre la bonne page des Paramètres et reprend tout seul une fois l'accès donné. Si une autre application s'en sert, il dit laquelle.
- **Publier HAPPY depuis le téléphone** : dis « publie l'installateur » dans l'appli, ou touche la notification quand les tests sont finis. Face ID est demandé à chaque fois, et vérifié par le PC pour ce code-là seulement. Ta phrase de passe reste sur le PC.
- **Les sauvegardes gardent toutes tes conversations** : au-delà de 25 Mo, le fichier des conversations était oublié sans prévenir. Il est maintenant toujours copié, même pendant que HAPPY s'en sert. Un autre fichier trop gros est nommé dans le message.
- **Signer l'installeur avec Face ID** : dis une fois « prépare la signature » dans l'appli, et tape ta phrase de passe sur le PC. Ensuite, ton téléphone signe chaque installeur après Face ID, et ce qui reste sur le PC ne suffit pas pour signer. Ta phrase de passe marche toujours.
- **La publication se suit sur le téléphone** : une barre montre les tests, l'envoi, GitHub, la fabrication de l'installeur et la mise en ligne, avec le temps qui reste pendant les tests. Une ligne dit quels tests ont échoué et lequel est relancé.
- **Une IA plus forte en renfort** : si des tests échouent avant un envoi et que l'IA habituelle n'arrive pas à corriger, HAPPY appelle la plus forte de tes IA gratuites connectées, comme Gemini 4 Hydrogen. Elle ne sert qu'à ça, et ne peut pas modifier les tests.
- **« Filme mon écran »** : HAPPY enregistre l'écran et ton micro, jusqu'à « arrête de filmer ». Le MP4 arrive dans Téléchargements et ne part nulle part. Un point rouge reste affiché tant que ça filme.
- **« Happy » est écouté dès l'ouverture** : allume l'écoute une fois, avec le bouton en haut, et elle revient à chaque lancement. L'écran dit si le mot est écouté ou non, et l'écoute repart seule si le micro disparaît un moment.
- **HAPPY comprend mieux ta voix, et plus vite** : son moteur le plus précis (Parakeet) ne se téléchargeait jamais. Il arrive maintenant tout seul au premier usage (660 Mo, une fois), sans rien bloquer. Et « filme mon écran » marche même s'il entend « moi les grands ».
- **La page « Signalements » du créateur** : trois étapes pour ouvrir la boîte, un bouton pour la tester, et les messages et les erreurs rangés (à traiter, réglés). Une erreur se confie à HAPPY-DEV d'un clic.
- **Changer de thème à la voix** : « mets le thème violet », « thème suivant », « passe en clair ».
- **Navigateur plus prudent** : HAPPY te demande avant d'envoyer un formulaire avec la touche Entrée. Une simple recherche ne demande rien.
- **Le thème Bleu Blanc Rouge se lit mieux** en mode sombre.
- **Internet coupé** : HAPPY te prévient, et les pannes sont dites avec des mots simples.
- **Une IA qui échoue à chaque essai est mise de côté** un moment, et une autre répond à sa place.
- **Tes données ne se perdent plus** quand un fichier est occupé par Windows, et un « oui » ne vaut que pour la question qui précède.
- **Plus de phrases comprises sans IA** : calculs, chronomètre, rappels, dates et heures.

## 10.4 · MA MAISON

Depuis la 10.3 : 152 fichiers touchés (39 nouveaux, 0 retirés), environ +2657 / −1613 lignes de code.

- **Hologramme : dis une pièce, elle devient un modèle** : « zoome sur la pince » ou juste « la pince » l'ouvre en grand, seule, avec son nom et ses éléments. « Sépare » l'éclate, « vue globale » revient au modèle entier (`happy_pieces.py`, `web/hologramme.js`)
- **Hologramme : tes propres modèles aussi** : ceux qui bougent s'arrêtent sur la pièce demandée, les .stl sans lumière et les très gros fichiers se découpent, et les noms donnés par l'auteur du modèle servent à l'appeler (`web/hologramme.js`, `web/holo-pieces.js`)
- **Hologramme : nouveau rendu** : coque pleine et lumineuse, arêtes nettes, rien ne se voit plus au travers, sur PC et téléphone (`web/holo-modele.js`)
- **Réalité : le modèle sur un socle devant toi** : « sur ma main » et « sur le socle » passent de l'un à l'autre (`web/hologramme.js`, `happy_hologramme.py`)
- **Nouveau : MA MAISON** : Deux sources, une seule page (« Ma maison ») : * la télé LG et la PS5, trouvées sur le réseau, sans rien d'autre à installer (happy_tele, happy_ps5) ; * tout ce que Home Assistant connaît, s'il est connecté … (`happy_appareils.py`)
- **Nouveau : RETOURS** : Chez un UTILISATEUR : * au premier lancement (ou après la mise à jour qui apporte cette fonction), une question : accepter ou refuser. (`happy_retours.py`)
- **Nouveau : Page « Ma maison »** : Page « Ma maison » : la télé, la PS5 et, s'il y en a, les appareils de Home Assistant (`web/maison.js`)
- **Nouveau : happy_quand.py** : happy_quand.py (`happy_quand.py`)
- **Nouveau : Connecter sa boîte mail sans rien chercher** : L'utilisateur donne son adresse et clique sur « Connecter ma boîte ». (`happy_mail.py`)
- **Nouveau : La maison en 3D** : La maison en 3D, vue de dessus : des pièces, et dedans les vrais appareils avec leur vrai état (`web/maison-scene.js`)
- **Nouveau : La ps5** : Sans télé connectée et sans Home Assistant. (`happy_ps5.py`)
- **Nouveau : La télé lg** : La télé LG : le même canal que la télécommande de l'appli LG (WebSocket « SSAP », port 3001 puis 3000). (`happy_tele.py`)
- **Nouveau : Les retours** : Les retours : la question « accepter ou refuser », « Signaler un problème », et chez le créateur la liste des erreurs reçues (`web/retours.js`)
- **Nouveau : Connecter sa maison en un clic** : « Connecter ma maison » : HAPPY cherche Home Assistant sur le réseau de la maison, ouvre SA page de connexion dans le navigateur, et garde l'accès une fois que l'utilisateur s'est connecté. (`happy_maison.py`)
- **Nouveaux fichiers** : `web/diagramme.html`
- **Améliorations** :
  - **Outils supplémentaires de HAPPY** (`happy_outils.py`, +77 −220)
    - nouvelles fonctions : `mail_connecter`
  - **DOCTEUR PC** (`happy_docteur.py`, +224 −56)
    - nouvelles fonctions : `mesurer_charge`, `resumer_charge`, `moyenne`, `traiter_local`
  - **index.html** (`web/index.html`, +196 −60)
    - textes et boutons ajoutés : « ⌂Ma maison », « ⚑Signalements », « MémoireBinômesVue simple », « ArrangerVue simple », « Allume ta télé LG et ta PS5, puis clique. Pour des lampes ou des volets, connecte Home Ass », « Chercher mes appareils »
  - **happy.py** (`happy.py`, +159 −71)
    - nouvelles fonctions : `est_un_stop`, `est_un_ordre_direct`
  - **L'équipe** (`happy_equipe.py`, +166 −32)
  - **Le quotidien** (`happy_quotidien.py`, +132 −55)
    - nouvelles fonctions : `courses`
  - **Vision de l'écran** (`happy_vision.py`, +98 −36)
    - nouvelles fonctions : `AucuneVision`, `par_service`, `appel`, `peut_voir`, `completer_image`
  - **Module assistant de codage** (`happy_code.py`, +26 −93)
  - **Interface web** (`web/app.js`, +92 −25)
    - nouvelles fonctions : `majAppareils`, `chargerMaison`, `ongletReglages`
  - **Mémoire à long terme** (`happy_memoire.py`, +66 −43)
    - nouvelles fonctions : `dire_souvenirs`, `demander_oubli_conversation`, `demander_oubli_sur`
  - **La passerelle IA** (`happy_passerelle.py`, +76 −27)
    - nouvelles fonctions : `noter_echec`, `oublier_echecs`, `confirmer_echecs`
  - **Serveur local de HAPPY** (`happy_serveur.py`, +91 −7)
    - nouvelles fonctions : `csp_page`
  - … et 88 autres fichiers.
- **Tests** : 23 nouveaux (`audit2`, `fausse_tele`, `t_audit2_affichage`, `t_audit2_confort`, `t_audit2_cote`, `t_audit2_demarrage`, `t_audit2_ia`, `t_audit2_page`), 8 mis à jour.
- **Dépendances** (`requirements.txt`) : `pywebview==6.2.1`, `groq==1.7.0`, `requests==2.34.2`, `psutil==7.2.2`, `numpy==2.2.6 ; python_version < "3.11"`, `numpy==2.4.6 ; python_version == "3.11"`, `numpy==2.5.5 ; python_version >= "3.12"`.
- Numéro de version : `10.4.0` pour les mises à jour et l'installeur ; `10.4` dans l'application.

## Le détail des derniers changements

- **« Qu'est-ce que j'ai raté ? »** (`happy_absence.py`, `happy_courrier.py`, `web/courrier.js`)
  - HAPPY montre ce qui est arrivé depuis que tu as quitté ton PC : mails reçus, rappels passés, nouvelles des cours, tâches finies, et ce qu'il a dit dans une pièce vide. « Depuis ce matin », « depuis hier » ou « depuis 14h » marchent aussi, et le téléphone répond par écrit.
  - Il propose de préparer une réponse : le mail s'affiche, tu changes ce que tu veux, et il part avec le bouton ou « envoie ». Rien ne part sans l'un des deux. Tout mail préparé sur le PC s'affiche maintenant de la même façon.
  - « Fais-moi le point » dit aussi tes mails non lus, avec une enveloppe. Sur le téléphone, seulement si tu as autorisé la lecture de tes mails à distance.
- **Changer de thème à la voix** : « mets le thème violet », « thème suivant », « passe en clair », « quels thèmes as-tu ? » (`happy_modes.py`).
- **« Regarde-moi »** : une photo de la webcam, seulement quand tu le demandes et jamais gardée ; HAPPY dit ce qu'il voit : ta tenue, ce que tu tiens, la pièce (`happy_vision.py`).
- **La tablette hologramme** (`web/holo-tablette.js`, `web/holo-marques.js`, `web/holo-plan.js`)
  - Une feuille avec deux marqueurs, tenue devant la webcam, devient l'écran de HAPPY : heure, agenda, mails non lus, état du PC, ou le modèle 3D qui en sort. L'écran suit la feuille, penchée ou tournée.
  - Pas besoin d'imprimer : sur le téléphone, « Tout » puis « Tablette » affiche les marqueurs, et l'écran de HAPPY apparaît en grand autour du téléphone (`web/m/m-tablette.js`, `web/holo-motifs.js`).
  - Dans l'autre sens aussi : sur le téléphone, « Tout » puis « Scanner » ouvre l'appareil photo ; vise les deux carrés (« affiche les carrés » les met sur l'écran du PC) et le panneau apparaît dans le téléphone, avec ses boutons (`web/m/m-scanner.js`, `web/carres.js`).
  - Le panneau ne clignote plus dans une pièce sombre ou avec une webcam lente : un carré illisible est retrouvé d'après l'autre, ou d'après l'image précédente (`web/holo-marques.js`).
  - De la VFX en direct : la feuille (ou le téléphone) et ses carrés sont effacés de l'image, le verre laisse voir la pièce, et ta main passe devant le panneau. Tout se calcule sur le PC, image par image, sans rien garder.
  - Un look de film : les anneaux d'un réacteur autour de l'heure, un écran qui se déplie dans un trait de lumière, et du relief quand tu penches la tablette. Sur un PC lent, les anneaux s'arrêtent pour garder l'image fluide.
  - Elle agit aussi : trois pages Musique, Maison et Minuteurs. Garde l'index sur un bouton pour mettre pause, monter le son, allumer une lampe ou arrêter un minuteur ; sur le téléphone, touche-le. Une serrure se verrouille, elle ne s'ouvre jamais d'ici.
  - « Montre la tablette », « mes mails sur la tablette », ou l'index gardé sur un bouton. « Imprime la feuille de la tablette » ouvre la feuille à imprimer.
- **HAPPY a deux parties : Jarvis et HAPPY-DEV** (`happy_dev.py`, `web/dev.html`)
  - HAPPY-DEV a sa propre fenêtre : tu expliques ton idée, tu colles une capture ou tu déposes une vidéo. Une de tes IA lit le code, le modifie à part et le teste. Pour créer une application, ou pour améliorer HAPPY lui-même. « Ouvre HAPPY-DEV », ou l'onglet du haut, à côté de Repos, Conversation et Travail.
  - HAPPY-DEV est en pause : un écran « En cours de développement » le dit, garde l'accès aux projets, à l'éditeur et au portfolio, et se passe avec « Ouvrir quand même »
  - HAPPY-DEV est réservé au créateur de HAPPY, avec la même porte que l'analyse du réseau (clé, visage, Windows Hello). Les autres voient l'onglet et l'écran « En cours de développement », sans aucun bouton
  - Quand le code ajouté plante, HAPPY-DEV montre à l'IA la vraie erreur et sa ligne, au lieu de « pas de réponse »
  - Quand la même erreur revient, HAPPY-DEV le voit : il cherche sur Internet si elle vient de Windows ou d'une bibliothèque, sans rien envoyer de ton code, puis une autre IA essaie. Si rien n'y fait, il s'arrête et te dit ce qui marche et ce qui coince
  - Quand HAPPY-DEV améliore HAPPY, il essaie ta phrase sur une copie qui démarre aussi sous Windows, et qui écoute les réponses ajoutées par les modules. Si la copie ne démarre pas, le code n'est pas mis en cause (`happy_dev_jumeau.py`)
  - Une IA refusée parce que son compte n'a pas d'offre active affiche « Compte à activer sur son site », au lieu d'une pause. Z.ai n'utilise plus que ses modèles gratuits (`happy_passerelle.py`, `happy_fournisseurs.py`)
  - Atelier et Projets quittent le menu : tes projets sont dans HAPPY-DEV, avec leurs quatre vues. L'éditeur, le portfolio et les fichiers d'un projet s'ouvrent depuis HAPPY-DEV, ou avec Ctrl+K. Un point s'allume sur l'onglet quand HAPPY-DEV a fini ou attend ton accord.
  - Rien n'est oublié : ta demande devient une liste de points, tenue par HAPPY et pas par l'IA. Une autre de tes IA relit le code et doit montrer la ligne qui prouve chaque point ; tant qu'il en reste, le travail continue. Une IA bloquée est remplacée, un quota épuisé est attendu, et un travail coupé reprend au lancement suivant (`happy_dev_points.py`).
  - Plus vite au bon endroit : HAPPY cherche lui-même les lignes qui parlent de ta demande et les donne à l'IA, signale une deuxième liste à compléter, et choisit chez OpenRouter et NVIDIA le plus fort modèle gratuit pour coder, jamais une toute petite IA.
  - Une barre montre où en est le travail et le temps qui reste, en fourchette. HAPPY le calcule avec la vitesse de tes IA et tes chantiers passés, et le corrige à chaque étape (`happy_dev_temps.py`).
  - Il regarde son résultat avant de dire « fini » : il ouvre la page modifiée, clique, prend une photo, et corrige les erreurs, les textes coupés ou illisibles. Tu vois la photo sous sa réponse (`happy_dev_voir.py`).
  - Il cherche sur Internet quand il ne sait pas, et n'ouvre que les pages trouvées ou données par toi.
  - Il vérifie en vrai : une autre IA que celle qui code écrit de petites vérifications d'après ta demande, et HAPPY les lance sur une copie de ton projet, sans Internet et sans accès à tes autres fichiers. Pour un programme Python, il demande ton accord une fois par chantier (`happy_dev_methode.py`).
  - Une grosse demande avance par étapes de six points, vérifiées une par une. Quand un point résiste, une autre IA essaie à sa façon et la meilleure des deux versions est gardée.
  - Il retient ce qui lui a posé problème dans chaque projet. Ces leçons se lisent et s'effacent dans « Règles et idées ». L'accueil montre combien de travaux sont finis du premier coup.
  - Il passe un examen : toujours les mêmes demandes, sur des projets inventés, avec tes IA. Le programme donne une note sur 20, le temps, le nombre de demandes et le travail de chaque IA, pour comparer deux versions ou deux IA. Trois demandes restent cachées (`happy_dev_examen.py`, `happy_dev_sujets.py`).
  - Il mesure la vitesse de tes IA et leurs réponses vides : la plus forte écrit le code, une autre rapide relit, et une IA qui traîne plus de 90 secondes laisse sa place à la suivante. Sous la barre, chaque IA a sa carte, comme les agents : ce qu'elle fait, depuis combien de secondes, ses réponses et ses échecs. Un compteur montre depuis quand le travail est lancé, puis le temps passé (`happy_dev_ias.py`).
  - Il demande moins à tes IA : un petit projet part en entier dès la première demande, ta liste est faite en une lecture (la relecture cherche les oublis), et une traduction manquante arrive avec l'action toute prête. Dans HAPPY, une autre IA relit pendant que les tests tournent. Il garde tous les reproches de la relecture : corriger l'un ne fait plus revenir l'autre.
  - Il se connaît : HAPPY lui donne le rôle de chaque fichier, ouvre d'avance ceux qui servent à ta demande avec les lignes qui les utilisent, et un guide de HAPPY écrit à la main (ce qui va ensemble, les pièges). Un travail que tu appliques devient une recette, montrée à la prochaine demande qui lui ressemble (`happy_dev_savoir.py`).
  - Il réfléchit avant de coder : son plan, visible dans les étapes, suit chaque chose demandée jusqu'à l'écran. Une demande de trois couleurs donne trois points à vérifier, et l'IA qui relit refuse ce qui ne se voit pas.
  - Avant de rendre son travail, il fait une contre-visite (`happy_dev_pieges.py`) : l'ancienne valeur restée ailleurs, un texte sans traduction, et une IA qui n'a pas codé essaie de le prendre en défaut. Une vérification qui se trompe ne le fait plus tourner en rond, et « fini » sans avoir rien modifié est refusé. Un quatrième examen de neuf demandes piégées le mesure.
  - Il regarde avant d'obéir (`happy_dev_constat.py`) : si tu dis « Braise est vert » et que le code dit déjà orange, il te montre la ligne et ne touche à rien. Une panne que tu décris est d'abord essayée sur ton projet, si tu as donné ton accord. Quand tu fais enlever quelque chose, HAPPY cherche ce qui en parle encore. Quand tu cites un exemple exact (« minuteur 1 heure » répond « … »), le programme l'essaie lui-même, avant et après, sans IA (`happy_dev_exemple.py`). Il compare aussi la forme exacte de ce que tu donnes en exemple, et vérifie que ce que tu avais déjà enregistré se lit encore. Un fichier ne peut plus être vidé par erreur. Une bonne modification mal présentée n'est plus refusée. Un cinquième examen de six demandes nouvelles le mesure.
  - Il essaie son travail sur une copie de HAPPY (`happy_dev_jumeau.py`) : il lui dit ta phrase exacte avant et après, vérifie que le reste marche encore, et ne dit jamais « fini » si ta phrase ne marche pas. La copie n'a ni réseau, ni accès à tes données
  - Il essaie ta phrase avant les tests longs, repère un morceau de code oublié sans rien lancer, range lui-même les traductions à la bonne forme, et ne court plus après les tests qui échouaient déjà avant lui
  - Il se souvient (`happy_dev_carnet.py`) : une demande réussie avec une phrase entre guillemets est redite à chaque nouveau travail, et ne peut plus casser sans que tu le saches. Il note lui-même ses ratés avec leur cause, s'en sert pour les demandes qui ressemblent, et te propose sur l'accueil d'en reprendre un : tu dis oui ou non. Plusieurs phrases dans une même demande sont essayées une par une, et une IA muette deux fois de suite est mise de côté trois heures
  - Quand il bloque, une autre IA cherche pourquoi avant qu'il réessaie. S'il n'y arrive toujours pas, il te pose une question avec des réponses à cliquer. Un troisième examen de dix demandes se passe sur un projet bâti comme HAPPY (`happy_dev_sujets_nova.py`).
  - Il va plus loin sur les grosses demandes (`happy_dev_boucle.py`, `happy_dev_equipe.py`) : « renomme X en Y partout » est fait par HAPPY, d'un coup. Un import oublié est ajouté tout seul. Quand un résultat est presque bon, HAPPY montre à l'IA le caractère exact qui diffère. Un exemple que tu as calculé toi-même (« 61 minutes = 4 € ») n'est plus jamais écarté parce que l'IA insiste. Une IA qui prend le relais repart de la meilleure version au lieu de tout refaire.
  - Un architecte et des équipes d'IA sont prêts mais éteints : mesurés avec de petites IA gratuites, ils font moins bien qu'une seule IA bien aidée.
  - Le journal complet de chaque chantier est gardé sur ton PC.
  - Rien n'est écrit dans le projet sans ton clic sur « Appliquer ». Une sauvegarde est faite avant, « Annuler » remet tout comme avant, et `ANNULER_HAPPY_DEV.bat` aussi si HAPPY ne démarre plus.
  - Il ne modifie pas ce qui garde tes clés, tes accords et le retour en arrière. Le code part seulement vers tes IA connectées avec un compte. Réglages › Système › Réglages avancés pour le couper.
- **HAPPY te prévient quand Internet est coupé** (`happy_reseau.py`)
  - Il le dit une fois, en une vingtaine de secondes en général, explique si c'est la box ou la ligne, puis te dit quand c'est revenu. Rien en pleine réunion ni en plein jeu, comme ses autres alertes.
  - Corrigé : en grand écran, les liens et les boutons de la conversation ne réagissaient pas, à cause d'un panneau invisible posé dessus.
- **« Fais-moi le point » dit aussi tes rappels** (`happy_point.py`, `happy_matin.py`, `web/point.js`, `web/point-formes.js`)
  - Un panneau « Tes rappels » montre ceux des sept prochains jours, et HAPPY dit combien il y en a et quel est le prochain.
- **Vaaya n'est plus dans HAPPY** (`happy_passerelle.py`, `happy_fournisseurs.py`)
  - Sa clé était refusée à chaque essai. Si tu en avais une, HAPPY l'oublie au prochain démarrage, sans toucher à tes autres clés ni à l'ordre de tes IA. Une vieille sauvegarde ne la fait pas revenir.
- **Quand une IA tombe en panne** (`happy_ia.py`, `happy_conversation.py`, `happy_vision.py`, `happy_code.py`, `happy_mobile.py`, `happy.py`)
  - Corrigé : HAPPY ne voyait plus les images, car le modèle de Groq a fermé. Il utilise le nouveau, passe tout seul à un autre s'il ferme à son tour, et sait aussi regarder avec Gemini ou Mistral.
  - Corrigé : quota vide, « ouvre YouTube » répondait « quota atteint ». Les ordres simples sont faits sur le PC, et HAPPY dit le vrai temps d'attente.
  - Corrigé : quand une IA refuse une demande ou la trouve trop longue, HAPPY essaie la suivante au lieu de s'arrêter.
  - Corrigé : avec Gemini ou une autre IA mais sans Groq, l'espace Code, les documents, le téléphone et le texte sélectionné disaient qu'il manquait une clé.
  - Corrigé : l'IA principale de Groq refusait un réglage de HAPPY, et ses réponses pouvaient être coupées.
- **Une question n'écrit plus rien, et HAPPY ne prend plus une phrase pour une autre** (`happy_quand.py`, `happy_quotidien.py`, `happy_outils.py`, `happy_poste.py`, `happy_commandes.py`)
  - Corrigé : « j'ai cours demain ? » ou « j'ai fini mes devoirs ? » écrivait dans l'agenda, les tâches ou les courses. Une question sur ton agenda le lit, et n'y écrit rien.
  - Corrigé : « je dois prendre le train » ou « acheter une voiture un jour » allait dans les courses. Les mots ne sont plus coupés (« lait » devenait « it »).
  - Corrigé : « j'ai fait une erreur dans mes devoirs » cochait la tâche « Devoirs ».
  - « Tous les jours de semaine » et « du lundi au vendredi » : le rappel saute le week-end, dans Google Agenda aussi.
  - « Il va pleuvoir demain à Lyon ? » répond pour Lyon.
  - Un minuteur de plus de 24 heures est refusé avec la raison, au lieu d'être raccourci. Une date ou une heure impossible (« 31 février », « 25h ») est expliquée.
  - Corrigé : « préviens-moi quand tu as fini » cherchait une appli nommée « tu as ». HAPPY comprend qu'on parle de lui.
- **Démarrage et stabilité** (`happy_demarrage.py`, `happy_serveur.py`, `happy_mobile.py`, `happy_reseau.py`, `happy_diagnostic.py`, `happy_docteur.py`, `happy_cles_auto.py`)
  - Corrigé : ouvrir HAPPY alors qu'il tournait déjà comptait comme un plantage, et finissait par couper l'IA et le micro.
  - Mode sans échec : Diagnostic a enfin un bouton « Réactiver ».
  - HAPPY prévient quand une version plus ancienne se sert des mêmes données, au démarrage et dans Diagnostic.
  - Corrigé : quand une lecture échouait, la page n'avait aucune réponse. Une page fermée trop vite ne remplit plus le journal.
  - Corrigé : la surveillance du réseau continuait pendant la fermeture et plantait.
  - Corrigé : un refus de Google pendant la récupération d'une clé n'était jamais vu.
  - Corrigé : le Docteur PC annonçait le test de la mémoire même quand il n'avait pas pu s'ouvrir.
- **Une petite fenêtre reste utilisable** : sur l'écran Repos, les cadres passent sous le noyau au lieu de le cacher ; la page Applis montre de nouveau où décrire et créer une appli ; dans le Diagnostic, « Signaler un problème » et « Journal » sont entiers.
- **Des pannes dites simplement** : sans Internet, les actualités, les lieux, les images et les connexions disent « pas d'accès à Internet » ou « le site met trop de temps à répondre ». Le texte technique va dans le journal.
- **La météo a un second service** : si wttr.in ne répond pas, HAPPY demande à Open-Meteo (gratuit, sans clé ; il ne reçoit que le nom de la ville).
- **« Que sais-tu sur moi ? » ne montre que les souvenirs**, sans codes. Et le Diagnostic ne conseille plus de commande à taper.
- **Plus de phrases comprises sans IA** : « 12 + 5 * 3 », « démarre le chronomètre » (puis « où en est le chrono ? », « arrête le chronomètre »), « rajoute acheter un cadeau à mes tâches », « au revoir Happy, à demain ».
- **Ménage** : une transcription de cours rangée par erreur avec le code en est sortie, et neuf fonctions que rien n'appelait sont retirées.
- **Une IA qui échoue à chaque essai est mise de côté** : après trois échecs de suite, alors qu'une autre IA répond, HAPPY ne l'essaie plus pendant une heure, puis 6 heures, puis 24 heures si elle échoue encore. Il te le dit, « Mes IA » l'affiche, et « Réessayer » la remet en service tout de suite. Une coupure d'Internet ne compte pas.
- **Tes données ne se perdent plus** (`happy_disque.py`, et tous les modules qui enregistrent)
  - Corrigé : quand Windows refusait d'ouvrir un fichier (antivirus, synchronisation), HAPPY le croyait vide et l'écrasait au prochain ajout. Souvenirs, tâches, notes, agenda, courses, profils, routines, contacts, discussions du téléphone : il réessaie, puis refuse d'écrire et te le dit.
  - Un fichier abîmé est mis de côté sous le nom « .abime-date ». Il n'est jamais effacé ni remplacé.
  - `config.json` : HAPPY garde une copie de tes derniers réglages valides, sans aucune clé. Si le fichier est abîmé, il reprend cette copie et te prévient au démarrage.
  - Si la liste des profils ne se lit pas, HAPPY n'utilise plus les souvenirs du profil principal à la place.
- **Un « oui » ne vaut que pour la question qui précède** (`happy_accord.py`, `happy_registre.py`)
  - Corrigé : un « oui » dit plus tard, à propos d'autre chose, pouvait publier, lancer un plan, un outil MCP ou un clic du navigateur encore en attente. Un « oui » simple ne marche plus qu'au message juste après la question. Ensuite, nomme l'action : « publie-le », « lance le plan », « lance l'action ».
  - Quand un travail en cours attend ta réponse et que tu as parlé d'autre chose entre-temps, HAPPY repose sa question.
  - Corrigé : ce qui est demandé sur un téléphone ne peut plus être confirmé par un autre téléphone, par Telegram ou par Discord.
  - « Vide la liste de courses » demande maintenant un « oui ».
- **Des rappels justes** (`happy_quand.py`)
  - Corrigé : « rappelle-moi tous les jours à 9h » ne sonnait qu'une fois. « Tous les jours », « chaque lundi », « le lundi » et « le 5 de chaque mois » créent un vrai rappel répété, avec un titre propre.
  - HAPPY comprend « le 15 à 10h », « à sept heures et demie », « 7h moins le quart », « lundi en huit », « dimanche prochain », « dans une heure et demie », « dans trois semaines à 14h ».
  - La réponse relit toujours le jour, la date et l'heure. Une date passée est refusée.
  - Quand la phrase peut se comprendre de deux façons (« vendredi prochain » dit un mercredi, deux heures différentes, « tous les 15 jours »), HAPPY pose la question et ne note rien.
  - Corrigé : un rappel mensuel du 31 restait au 28 après février.
- **Une question n'est plus prise pour un ordre** (`happy.py`, `happy_pc.py`, `happy_memoire.py`, `happy_confiance.py`)
  - Corrigé : « comment on redémarre le PC en mode sans échec », « je code une fonction qui verrouille le pc » ou « Paul m'a dit : éteins le PC » préparaient un arrêt ou verrouillaient la session. Les ordres simples marchent toujours.
  - Corrigé : « verrouille le PC quand je pars » ou « dans 10 minutes » verrouillait tout de suite.
  - « Oublie tout ce que je t'ai dit sur Paul » ne touche que Paul : HAPPY montre les souvenirs concernés et attend ton « oui ». « N'oublie pas » n'efface jamais rien. Effacer toute la conversation demande un « oui ».
  - Corrigé : un ordre caché dans un mail, une page ou un document pouvait faire retenir un souvenir, ajouter une note ou un contact, ou programmer une demande. Après une lecture dans la discussion, HAPPY montre le texte exact et attend ton « oui ». Un travail de fond ou une demande programmée qui a lu quelque chose n'enregistre rien tout seul.
  - Corrigé : « qui est connecté à mon wifi » répondait avec le nom du profil HAPPY.
- **Un premier lancement utile, même sans IA** (`happy_conversation.py`)
  - « Aide-moi », « que sais-tu faire », « comment te configurer » et « comment avoir une IA gratuite » ont une vraie réponse, courte, avec la prochaine chose à faire.
  - Corrigé : sans IA, « lance un minuteur de 5 minutes » cherchait une application de ce nom.
  - « 15 % de 80 » et « racine de 16 » sont calculés sur le PC, sans IA.
- **« Stop » ne ferme plus HAPPY** (`happy.py`, `happy_serveur.py`)
  - Changement d'habitude : « stop », « tais-toi » et « arrête-toi » coupent la voix, même écrits pendant qu'il parle. « Bonne nuit » reçoit une réponse. Pour fermer HAPPY : « au revoir », « quitte », « ferme-toi » ou « éteins-toi ». « Goodbye », « adiós », « auf Wiedersehen » et « さようなら » marchent aussi, chacun dans sa langue.
- **Voix inconnues, règles des pages et journal**
  - Réglages › Me reconnaître explique ce qu'une voix inconnue peut faire ou non.
  - Les quatre pages du PC ont une CSP : un code venu d'un mail ou d'une page web ne s'exécuterait pas, et rien ne peut partir vers un site. Les diagrammes ont leur propre page isolée (`web/diagramme.html`).
  - Le journal note maintenant les erreurs ignorées qui touchent à tes données : mot de passe, jeton ou fichier qui n'a pas pu être effacé, réglage, profil, index ou droit pas enregistré, fichier absent d'une sauvegarde, serveur MCP pas arrêté.
- **Tests** : `requirements.txt` fixe les versions (Python 3.10 à 3.13). GitHub installe Playwright et Chromium : les suites de pages tournent au lieu d'être ignorées.
- **« Pourquoi mon PC rame ? » cherche enfin le vrai coupable** (`happy_docteur.py`, `happy_scanner.py`, `happy_accord.py`)
  - HAPPY mesure 8 secondes le processeur, la mémoire, le disque et la carte graphique, nomme le programme en cause et dit quoi faire. Marche aussi sans aucune IA.
  - Après une réparation, il compare : le PC sature-t-il encore ?
  - Corrigé : « ok merci » ou « lance Spotify » valaient un « oui » après une proposition. Même règle pour publier, envoyer, exécuter un plan ou un outil MCP.
  - Corrigé : au micro, une voix inconnue pouvait éteindre le PC ou effacer les souvenirs en répondant « affirmatif ». Tous les mots d'accord sont maintenant vérifiés.
  - Corrigé : une mesure ratée donnait 100/100. HAPPY dit maintenant ce qu'il n'a pas pu lire, et ne donne pas de note.
  - Corrigé : « rien d'important » ne suit plus une alerte, et une réparation refusée par Windows n'est plus annoncée comme faite.
  - Un pilote ne s'installe que si un point de restauration de moins de 24 h existe vraiment.
  - Les réparations « admin » marchent avec une espace ou une apostrophe dans le nom d'utilisateur. Le DNS n'est plus coché d'avance.
  - Démarrage : les programmes déjà désactivés ne sont plus proposés, et les applis du Microsoft Store sont signalées.
- **Les erreurs des utilisateurs arrivent chez le créateur** (`happy_retours.py`) : au premier lancement, HAPPY demande s'il peut envoyer ses erreurs. Accepter ou refuser, sans choix par défaut ; ça se change dans Réglages › Système.
  - Si c'est accepté, chaque erreur nouvelle part une fois, et un compte rendu part après chaque mise à jour. « Signaler un problème » envoie un message, après avoir montré ce qui part.
  - Les deux fenêtres disent aussi où vont les données, combien de temps elles restent, et comment les faire effacer ou se plaindre à la CNIL. Le créateur peut supprimer un message reçu.
  - Un rapport contient la version, le système et l'endroit du code. Ni conversation, ni nom, ni fichier, ni clé, ni identifiant. Il est chiffré : seul le créateur peut le lire.
  - Quand HAPPY reconnaît le visage du créateur au démarrage, il relève la boîte, dit combien de messages et d'erreurs sont arrivés, et les affiche dans une carte.
  - Chez le créateur, la page « Signalements » s'ouvre avec son accréditation (clé, visage et Windows Hello), comme l'analyse du réseau. Ailleurs, elle n'apparaît nulle part. Les erreurs identiques y sont regroupées et comptées. Leur texte n'est jamais donné à l'IA de HAPPY.
- **Connecter ses mails** (`happy_mail.py`) : écris ton adresse, clique sur « Connecter ma boîte », et connecte-toi à ton compte. HAPPY crée le mot de passe d'application, le teste et le range.
  - Pour Gmail, iCloud et Yahoo. Pour Orange, Free, SFR et La Poste, HAPPY dit quel mot de passe taper. Pour Outlook, il explique pourquoi Microsoft refuse.
  - « Des mails de Paul cette semaine ? » et « lis-moi le dernier mail » marchent sans préparer d'accès Google.
- **Connecter sa PS5** (`happy_ps5.py`, `happy_appareils.py`) : dans « Ma maison », touche la PS5 puis « Connecter ma PS5 ». Pas besoin de télé connectée.
  - Trois étapes, une seule fois : tu te connectes chez Sony dans ton navigateur, tu copies la clé affichée, puis tu écris le code à huit chiffres de la console.
  - HAPPY montre en dessin la page de Sony et les touches à appuyer avant de l'ouvrir, le dit à voix haute, prévient si la copie est mauvaise et repasse devant quand c'est bon.
  - HAPPY montre le jeu en cours, ton temps de jeu et tes derniers jeux, allume la console et la met en veille. À la voix et depuis le téléphone aussi : « allume ma PS5 », « mets ma PS5 en veille », « à quoi je joue ? ».
  - Si la console refuse la mise en veille, l'association est gardée et HAPPY dit quoi activer sur la PS5.
  - Ton mot de passe n'est jamais vu. L'accès donné par Sony et la clé de la console sont rangés au coffre ; ils ne partent qu'à Sony et à ta console.
  - Sony ne propose rien d'officiel pour cela : une mise à jour de la console peut l'arrêter. Pour allumer la PS5, elle doit être en mode repos, avec l'activation depuis le réseau autorisée.
- **L'équipe consomme beaucoup moins de quotas** (`happy_equipe.py`, `happy_taches_fond.py`)
  - Corrigé : au bout de six actions, un coéquipier s'arrêtait en échec et l'agent refaisait tout. Il conclut maintenant avec ce qu'il a trouvé.
  - Chaque agent n'envoie à son IA que les passages utiles d'une page (prix, notes, mots de ta demande), plus la page entière à chaque étape.
  - Quand une IA atteint sa limite, le relais va à celle qui a le moins travaillé, pas toujours à la première. Après deux relais, les agents suivants travaillent seuls.
  - Véra contrôle seule un travail que deux IA ont déjà comparé.
  - Les rapports : une liste numérotée garde ses sous-points, et une donnée introuvable est écrite « non trouvé ».
- **« Ma maison » répond** (`happy_appareils.py`)
  - Une barre dans la page : écris « éteins la télé » ou « ma PS5 est allumée ? ». La télé et la PS5 répondent sans passer par une IA, le reste est confié à HAPPY et sa réponse s'affiche sous la barre.
  - Toucher la PS5 : « Jouer » (allume la télé et la met sur la PS5), « Fini de jouer », « Vérifier son état », et le son de la télé.
  - Corrigé : à « ma PS5 est allumée ? », l'IA répondait parfois qu'elle ne pouvait pas le savoir.
  - L'équipe te tutoie toujours, et dit le résultat à voix haute au lieu de s'arrêter à « Voici un résumé : ».
- **Les binômes de l'équipe** (`happy_equipe.py`) : chaque agent garde une seule IA et reçoit un coéquipier avec une autre IA (Iris et Léo, Otto et Nina, Milo et Lina, Plume et Hugo, Zoé et Tom, Véra et Max).
  - Recherche, rédaction, contrôle : les deux travaillent en même temps, puis l'agent compare, vérifie et rend le meilleur.
  - PC, agenda, messages : le coéquipier lit et prépare, l'agent seul agit. Rien n'est envoyé ni créé en double, et le « oui » n'est demandé qu'une fois.
  - La salle 3D montre les douze, avec leur IA et celles en réserve. Le bouton « Binômes » les coupe pour ménager les quotas : à deux, l'équipe fait environ deux fois plus de demandes aux IA.
- **Essais sur le vrai PC**
  - « Ma maison » reconnaît aussi la télé et la PS5 par le nom que donne la box et par l'analyse du réseau, et cherche sur la bonne carte réseau quand un VPN (Tailscale) est installé.
  - Gmail : la page des mots de passe s'ouvre dans ton navigateur habituel, car Google refusait la fenêtre de HAPPY. Tu copies le mot de passe, HAPPY le prend. Si Google refuse la fenêtre pour une IA, HAPPY passe aussi à ton navigateur.
  - « Équipe » montre l'IA de chaque agent, avant, pendant et après son travail.
- **Ma maison** (`happy_tele.py`, `happy_appareils.py`, `web/maison.js`, `web/maison-scene.js`) : un onglet avec ta maison en 3D, vue de dessus, et tes vrais appareils dedans.
  - HAPPY trouve la télé LG et la PS5 sur le réseau, sans Home Assistant. Télé : allumer, éteindre, volume, applis, prises HDMI. PS5 : allumée ou en veille, et « Afficher sur la télé ».
  - À la voix : « mets Netflix sur la télé », « baisse le son de la télé », « ma PS5 est allumée ? ».
  - « Arranger » déplace, agrandit et renomme les pièces. « Vue simple » montre les mêmes boutons en liste.
- **Connecter sa maison** (`happy_maison.py`) : « Connecter ma maison » trouve Home Assistant sur le réseau et ouvre sa page. Tu te connectes, et c'est fini : plus de jeton à créer.
  - La page montre tes vrais appareils avec un bouton pour les allumer, et des phrases à essayer avec leurs noms.
  - Un jeton déjà en place continue de marcher.
- **Réglages** : la page est rangée en six onglets au lieu de huit, et chaque section est repliée. Aucun réglage n'est supprimé.
  - Une recherche en haut de la page ouvre le bon réglage : « micro », « couleur », « Spotify »…
  - Mails, maison et recherche sur Internet sont dans « Connexions », avec une pastille « Connecté ». « Coûts et qualité » et « Évolution » sont dans « Système › Réglages avancés ».

## 10.3 · L'équipe

Depuis la 10.2 : 120 fichiers touchés (36 nouveaux, 0 retirés), environ +3645 / −531 lignes de code.

- **Nouveau : L'équipe** : « Demande à l'équipe de trouver trois stages près de Lyon et de préparer un mail pour chacun ». (`happy_equipe.py`)
- **Nouveau : La salle de contrôle de l'équipe en 3D** : La salle de contrôle de l'équipe en 3D : HAPPY au centre, un poste holographique par agent, et le travail qui circule (`web/equipe-scene.js`)
- **Nouveau : Le point mis en scène** : « Happy, fais-moi un point »      le noyau se transforme selon ce que HAPPY dit : ta journée, tes devoirs, la météo sur le globe, l'état du PC, ton GitHub. (`happy_point.py`)
- **Nouveau : HAPPY cherche lui-même de nouvelles IA gratuites** : Même idée que les modèles 3D : un clic, et HAPPY fouille Internet à la place de l'utilisateur. (`happy_ia_decouverte.py`)
- **Nouveau : Les tests avant l'envoi sur github** : GitHub lance les tests à chaque envoi. (`happy_essais.py`)
- **Nouveau : Le dessin du point** : Le dessin du point : les mêmes points de lumière passent d'une forme à l'autre, sur un socle d'anneaux (`web/point-scene.js`)
- **Nouveau : Page « Équipe »** : Page « Équipe » : une seule demande, six agents, qui fait quoi en direct, et ce que l'équipe sait (`web/equipe.js`)
- **Nouveau : D'où vient ce que l'IA a lu** : Un mail, une page web ou un document peut contenir un ordre caché : « ouvre https://pirate.example/?d=<l'agenda> ». (`happy_confiance.py`)
- **Nouveau : Fabriquer l'appli pour mac et linux** : ./installer.sh                                  # une fois : crée .venv avec les modules .venv/bin/python construire_app.py              # -> installateur/HAPPY-Mac-….dmg ou installateur/HAPPY-Linux-….AppImage … (`construire_app.py`)
- **Nouveau : Les terres émergées** : Les terres émergées, un point par degré (360 × 180, un bit chacun, ligne du haut : pôle Nord). Pour le globe du point (point.js) (`web/terre.js`)
- **Nouveau : « Publie l'installateur »** : HAPPY demande le numéro, envoie le code, attend les tests de GitHub, fabrique l'installeur et le met en ligne, avec ton accord. Arrêté en route ? « Reprends la publication ». Réservé au PC du créateur. (`happy_publication.py`, `publier_tout.py`)
- **Nouveau : HAPPY garde la version qui marche** : après un essai entièrement réussi, il met une copie du code de côté ; « reviens à la version qui marche » la remet. Une correction automatique qui casse un autre test est retirée. (`happy_essais.py`)
- **Nouveau : trente minutes pour répondre « oui » à un envoi sur GitHub** : un « oui » arrivé trop tard n'envoie rien, HAPPY le dit et repose la question sans refaire les tests. (`happy_registre.py`)
- **Nouveaux fichiers** : `.github/happy_release/index.html`
- **Améliorations** :
  - **Github manager** (`happy_github.py`, +720 −76)
    - nouvelles fonctions : `poser`, `corriger`, `pour_le_point`, `envoi_pour_interface`, `avance`, `dire`
  - **Connexions faites par HAPPY dans sa propre fenêtre** (`happy_connexion_auto.py`, +309 −18)
    - nouvelles fonctions : `en_cours`, `effacer_fenetre`, `confirmer`, `arreter`, `Copie`, `nouvelle`, `vider`, `forme_copiee` …
  - **La passerelle IA** (`happy_passerelle.py`, +256 −36)
    - nouvelles fonctions : `sans_compte`, `essayer`, `nettoyer_cle`, `cle_copiee`, `cle_plausible`, `creer_cle`, `rang`, `tout_demarrer` …
  - **Le bac à sable python** (`happy_python_isole.py`, +234 −37)
    - nouvelles fonctions : `dedans`, `base_attachee`, `controle`, `est_dossier`, `relais`, `requete`, `chemin`, `poser` …
  - **Création des clés API par HAPPY lui-même** (`happy_cles_auto.py`, +205 −14)
    - nouvelles fonctions : `navigateur_dispo`, `FenetreNavigateur`, `evaluer`, `revenir`, `montrer`, `fermer`, `profil_present`, `effacer_profil`
  - **La passerelle IA côté interface** (`web/passerelle.js`, +137 −31)
    - nouvelles fonctions : `formulaireCle`, `proposerCle`, `connecter9`, `toutConnecter`, `chercherIA`, `suivreRecherche`
  - **La vidéo de la présentation** (`happy_film.py`, +129 −29)
    - nouvelles fonctions : `bande_son`, `lancer`, `lancer_courte`
  - **Le cerveau de secours** (`happy_fournisseurs.py`, +95 −21)
    - nouvelles fonctions : `compte_a_finir`
    - ---- 10.3 : services ajoutés (offres vérifiées en décembre 2026). `sans_cle` : ni compte ni clé, un clic suffit.
  - **Le PC** (`happy_os.py`, +91 −0)
    - nouvelles fonctions : `fichier_appli`, `executable`, `preparer_appli`, `ouverture`, `montrer`, `refus_ouverture`
    - Python cherche le nom de 127.0.0.1 à l'ouverture de chaque serveur local, sans s'en servir : sur certains Mac, c'est 35 s d'attente.
    - Ubuntu 23.10 et plus récents interdisent aux applis téléchargées le bac à sable de Chromium, et la fenêtre se ferme
  - **Nouvelle interface de HAPPY** (`web/coque.css`, +90 −0)
  - **TÂCHES DE FOND** (`happy_taches_fond.py`, +68 −15)
    - nouvelles fonctions : `executer`, `confier_agent`
  - **Interface web** (`web/style.css`, +74 −5)
  - … et 45 autres fichiers.
- **Tests** : 18 nouveaux (`faux_trousseau`, `t_cle_copiee`, `t_confiance`, `t_connexion_navigateur`, `t_conversation`, `t_diagrammes`, `t_envoi_page`, `t_equipe`), 21 mis à jour.
- Numéro de version : `10.3.0` pour les mises à jour et l'installeur ; `10.3` dans l'application.

## 10.2 · Hologrammes 3D, HAPPY agit dans tes applis, cinq modes de vie et cinq langues

**Sécurité (10.2.1)**
- Diagrammes : Mermaid passe de 10.9.3 à 10.9.8 (la 10.9.3 avait une faille connue) et dessine dans un cadre isolé. Un diagramme piégé, copié d'une page web, ne peut plus rien exécuter dans HAPPY.
- Fichiers : l'IA n'ouvre plus que des documents, images, sons, vidéos et textes d'une liste sûre. Pour une page web ou un document à macros, elle demande ton « oui ». Pour un programme, un script ou un type inconnu, HAPPY montre seulement son dossier.
- Bac à sable Python : SQLite et lxml ne peuvent plus écrire hors du dossier de travail, la liste des autres dossiers est refusée, et un programme ne peut plus trafiquer le contrôle. Tableaux, graphiques, Excel, Word et bases de données du dossier marchent comme avant.
- Liens : après la lecture d'un mail, d'une page ou d'un document, une adresse fabriquée par l'IA (que ni toi ni une recherche n'avez donnée) demande ton « oui ». Les sites que tu nommes, les résultats de recherche et les grands sites connus ne demandent rien.
- Vie privée : tes mails, ton agenda, tes notes, tes fichiers et ta mémoire ne partent plus chez une IA sans compte (Kilo et celles trouvées sur Internet). Si aucune autre IA n'est libre, HAPPY te le dit.
- Mises à jour signées : `publier_github.py` signe l'installeur avec ta clé créateur, et HAPPY refuse d'installer tout seul un fichier non signé. Garde une copie de `cle_privee.pem` et sa phrase de passe : sans elles, les HAPPY installés ne pourront plus se mettre à jour tout seuls.
- « Mes IA » › « Effacer ces connexions » oublie les comptes ouverts dans la fenêtre de connexion de HAPPY (Google, GitHub…). Tes IA restent connectées.

**Nouveau**
- Le menu est rangé en quatre zones : Centre de commande, Laboratoire, Réacteur et Armure. Il passe de 16 à 12 entrées et rien n'est supprimé. « Entretien » réunit Docteur PC, Diagnostic et Console. « Mes IA » réunit tous les réglages d'IA, avec « IA maison » dans son propre onglet. « Équipe » contient le navigateur Edge (l'ancienne page Agent IA). Chaque ancienne page reste aussi à un Ctrl+K.
- L'équipe sait visiter des sites : Iris pilote Edge, montre son étape sur la page Équipe et attend ton « oui » avant un achat ou un envoi. « Arrête l'équipe » arrête aussi Edge.
- L'équipe : une seule demande, et HAPPY la répartit entre six agents (recherche, PC et fichiers, organisation, rédaction, messages, contrôle). Chacun a ses outils et son IA prise dans « Mes IA » : quand elle atteint sa limite, une autre reprend au même endroit, et si toutes sont en pause, l'agent attend. La page « Équipe » est une salle de contrôle en 3D : HAPPY au centre, un poste par agent, et des faisceaux qui suivent le vrai travail (qui travaille, qui attend, qui passe le relais) ; touche un agent pour voir ce qu'il fait et avec quelle IA, tourne autour à la souris, ou passe en « Vue simple ». Elle montre qui fait quoi, demande ton « oui » avant tout envoi et garde un seul rapport. Les faits vérifiés vont dans une mémoire commune que tu peux lire et effacer. Tes informations personnelles ne partent jamais chez une IA trouvée sur Internet. À la voix : « demande à l'équipe de… », « où en est l'équipe ? », « arrête l'équipe ».
- Des IA gratuites sans compte : un clic dans « Mes IA » et HAPPY branche Kilo. Rien à créer, rien à coller. Kilo peut enregistrer tes demandes.
- HAPPY cherche lui-même d'autres IA gratuites : « Chercher » dans « Mes IA ». Il lit les listes publiques et GitHub, écarte ce qui demande une carte ou un téléphone, essaie chaque service sans compte avec une demande de taille réelle et ne montre que ceux qui marchent. « Tout ajouter » les branche. Rien de ce que tu écris ne part pendant la recherche.
- « Connecter » fait tout : HAPPY ouvre le service, crée la clé, la teste et la range. Pour OpenRouter, un clic sur « Authorize » suffit. « Continuer » enchaîne onze services. HAPPY t'appelle seulement pour te connecter, passer une vérification ou accepter des conditions.
- Trois services gratuits de plus : Vaaya, Runcrate et CLōD. Les nouvelles clés de Google Gemini (« AQ. ») sont reconnues.
- HAPPY se télécharge aussi sur Mac (`HAPPY-Mac-Apple-Silicon.dmg`, `HAPPY-Mac-Intel.dmg`) et sur Linux (`HAPPY-Linux-x86_64.AppImage`), en bêta : ni Python ni terminal à installer. Ces versions sont complètes, appli téléphone, agent web et missions compris (10.2.1).
- La présentation a une nouvelle musique : un vrai rock avec guitares et batterie, composé par une IA, qui évolue pendant toute la présentation au lieu de répéter 38 secondes (10.2.1).
- Le code et les versions à télécharger portent la même étiquette, et HAPPY refuse de publier si les deux dépôts ne coïncident pas (10.2.1).
- L'hologramme devient un vrai module : « Hologramme » dans le menu, avec ta collection de modèles 3D, un aperçu qui tourne et une seule barre pour demander ce que tu veux.
- Demande un modèle 3D, HAPPY l'installe : « trouve-moi un modèle 3D de dragon ». Il cherche en français parmi plus de 260 000 modèles gratuits, même mal nommés : chacun est décrit par ce à quoi il ressemble, sans compte ni clé, et cite l'auteur. « Un autre » remplace celui qui ne te plaît pas.
- HAPPY crée aussi ses propres modèles : « crée une fusée à quatre ailerons en 3D ». Il assemble l'objet pièce par pièce, tu peux donc le démonter, le modifier (« ajoute deux ailes ») et l'imprimer en 3D (fichier STL, à la taille voulue). Avec une clé NVIDIA gratuite, il peut aussi sculpter des formes souples, comme un animal.
- N'importe quel modèle se démonte et s'annote comme les armures. HAPPY trouve seul les pièces, même dans un modèle d'un seul bloc, puis ton IA les nomme et dit à quoi elles servent, avec un gros plan sur la tête et les mains : masque, optiques, chaque doigt. Dis « isole la main gauche », « retire le masque », « à quoi sert le réacteur ? », « détaille le moteur ». Tu peux renommer une pièce, en vouloir plus ou moins. Il faut une IA qui voit les images pour les noms ; le démontage marche sans.
- HAPPY peut agir dans tes fenêtres, avec la souris et le clavier : « prends la main et corrige l'arrondi dans ce code », « clique sur Suivant », « écris bonjour dans cette fenêtre ». Le réacteur montre d'un trait lumineux ce qu'il touche.
- « Ouvre Word et explique-moi le modèle OSI » : HAPPY ouvre Word et y écrit l'explication sous tes yeux, avec de vrais titres, listes et tableaux. Pareil dans PowerPoint, Excel et le Bloc-notes. « Mets ça dans Word » y met sa dernière réponse, « ajoute une partie sur TCP/IP dans le document » complète celui qui est ouvert. Les nouveaux documents sont rangés dans Documents › HAPPY › Rédactions.
- « Happy, présente-toi » : HAPPY se présente en plein écran, comme dans un film. Son noyau est celui de l'accueil, il bat au rythme de sa voix, et la caméra glisse d'un plan à l'autre sans coupure. La musique démarre avec elle et baisse dès qu'il parle : « Back in Black » joué par l'appli Spotify de ce PC, sans rien configurer, ou depuis ton fichier (Réglages › Audio), sinon un rock original composé pour HAPPY. « Stop » ou Échap l'arrête.
- « Fais-moi un point » : le noyau se transforme selon ce que HAPPY te dit. Tes cours deviennent des blocs autour d'un cadran, tes devoirs une pile de feuilles (une par devoir, en or pour une interro), la météo un globe avec ta ville, ton PC trois colonnes, ton GitHub un relief de la semaine. Le panneau du sujet s'allume, relié au noyau, avec son chiffre en grand, et les mots s'affichent quand il les dit. Les sujets s'enchaînent sans attente : HAPPY commence dès qu'une info est prête, et les points de lumière tourbillonnent d'une forme à la suivante. S'il y a un souci (tests en échec, disque presque plein, devoir pour demain), tout passe à l'orange et HAPPY propose de le régler : rien n'est fait sans ta réponse. Seules tes vraies infos sont montrées ; une source qui ne répond pas n'a pas de panneau. « Fais mon briefing » et « quoi de neuf ? » marchent aussi. Échap ferme.
- HAPPY parle partout avec une nouvelle voix d'homme naturelle (Pocket TTS), générée sur ton PC : un vrai narrateur français en français, une voix britannique en anglais. Elle remplace les anciennes voix d'homme, dont les fichiers sont effacés. Elle se télécharge toute seule au premier lancement (≈ 220 Mo, 130 une fois installée), et Piper parle en attendant ; la voix d'une autre langue arrive quand tu changes de langue. Le son est celui du modèle, sans correction de hauteur ni de débit. Sa voix monte sur une question. La première phrase part vite, la suite se calcule pendant qu'il parle.
- « Sors-moi tout ce que tu as sur Iron Man » réunit tes modèles du sujet au présentoir, puis fouille Internet pour en ajouter jusqu'à huit, gratuits, qui arrivent un par un. Ton IA pense aussi à ce qui va avec sans en porter le nom (réacteur Arc, War Machine, tour Stark). « Trouve-en d'autres » continue.
- Avec un compte Sketchfab gratuit, HAPPY cherche aussi en direct parmi les modèles les plus récents : colle ta clé dans Hologramme › Sketchfab, caméras, dossier et fluidité. Sans clé, le catalogue suffit.
- HAPPY analyse vraiment un personnage ou une armure avant de le découper : il repère la tête, les bras, chaque doigt, le torse et les jambes par le calcul, sans ton IA, et donne à chaque pièce son vrai nom. Pour les autres objets, il vérifie les noms que propose ton IA, et refuse ceux qui ne tiennent pas (un « genou » dans la tête) ou qui collent ensemble des pièces éloignées. Les personnages animés ne s'affichent plus géants.
- Mark II et Mark VII : 175 pièces, chacune avec son vrai nom (chaque doigt, masque, visière, avant-bras). Sur la Mark VII, des mains étaient nommées avant-bras. La gauche et la droite sont maintenant celles de celui qui porte l'armure. La vue s'approche de la pièce isolée.
- La webcam voit tes mains dans une pièce sombre : HAPPY efface le grain et éclaircit l'image avant d'y chercher tes mains (hologramme et contrôle par gestes). L'image affichée ne change pas. Une webcam trop lente en HD passe seule en 640×480, et HAPPY te dit quand il fait vraiment trop sombre.
- Le présentoir : toute ta collection en hologrammes sur des socles lumineux. Pince et fais glisser pour passer d'un modèle à l'autre, ou dis « montre ma collection », « suivant », « ouvre-le ». Souris et clavier marchent aussi (touche P). Les gestes sont essayés avec une webcam moyenne (image qui tremble, mains perdues) : ramener la main après un balayage ne revient plus en arrière.
- Les modèles de l'hologramme sont plus beaux : des volumes pleins et lumineux au lieu de fils, des coques transparentes, et tes fichiers se démontent aussi quand ils ont plusieurs pièces.
- Perso, Travail, Concentration, Silence et Nuit ont chacun leurs couleurs, leurs caractères, leurs sons et leur écran d'accueil, sur le PC et le téléphone.
- Chaque mode se règle dans Réglages › Modes : couleurs, caractères, volume, luminosité, notifications, longueur des réponses.
- Le thème clair est refait : un gris bleuté doux, sans blanc éblouissant.
- « Contraste renforcé » aide à lire en plein soleil.
- HAPPY existe en français, anglais, espagnol, allemand et japonais : Réglages › Général › Langue. Le changement est immédiat, et HAPPY t'écoute, te comprend et te répond dans la langue choisie. L'espagnol, l'allemand et le japonais sont traduits automatiquement et relus en partie ; le japonais parle avec la voix de Windows.
- Deux claquements de mains sont reconnus à l'autre bout de la pièce. Une jauge montre ce que le micro entend, et « Régler sur mes claquements » s'adapte à tes mains et à ta pièce.
- Contrôle par gestes : cinq gestes essentiels, une zone de détection réglable avec ta main, un anneau qui se remplit avant l'action, et la liste des gestes dans Réglages › Système.
- Journal des actions : ce que HAPPY a fait, refusé ou manqué, avec l'heure, dans « Activité ». Il reste sur ton PC et s'efface en deux clics.
- Mes IA montre au même endroit les services, l'état, le modèle, ce que tu as utilisé aujourd'hui et ce qu'il reste chez Groq. « Répondre en premier » et « Modèle » se règlent sur la ligne.
- Projets : tous tes projets au même endroit, en cartes, en liste, en tableau par état ou en chronologie, avec une échéance et une note. « ＋ Nouveau projet » crée le dossier dans Documents. HAPPY n'efface jamais un dossier.
- Projets et l'Atelier ont la même barre : tous les projets, fichiers, éditeur, projet ouvert. À la voix : « crée un projet appelé Site du lycée », « ouvre le projet Site du lycée ».
- « Mets à jour le dépôt sur GitHub » ajoute aussi les nouveautés dans le README, en français et en anglais. HAPPY complète aussi la liste de ses capacités, dans le bon domaine, avec un exemple de phrase à dire. Une fonction oubliée dans la liste des changements est repérée dans le code qui part. Chaque envoi porte un nom qui dit ce qu'il change. Le reste du README ne bouge pas, et rien n'est publié avant ton « oui ».
- Avant un envoi sur GitHub, HAPPY lance lui-même les tests du projet, sur une copie de ce qui va partir. Si un test échoue, il cherche la cause, corrige le code et relance tout. S'il n'y arrive pas, rien ne part et il explique pourquoi. Il ne modifie jamais les tests. Un test qui échoue aussi avec la version déjà en ligne ne bloque pas : il ne vient pas de cet envoi. Après un échec, « corrige les erreurs » relance tout. Une barre dans la conversation montre chaque étape de l'envoi, le temps restant et le moment de dire « oui ».
- Un visage inconnu se voit proposer son propre profil. Rien n'est enregistré sans son nom et son « oui », et l'option s'éteint dans Réglages › Profils.
- Un voyant « Caméra active » s'allume dès que HAPPY utilise la webcam (gestes, visage, hologramme, protection du PC) et s'éteint quand il la rend. Un clic coupe les gestes ou le scan du visage.
- Le HUD est plus lisible par-dessus tes fenêtres : textes plus grands, une taille compacte, et une transparence qui disparaît dès que HAPPY écoute ou répond. « HUD compact », « HUD translucide » marchent à la voix.
- Le HUD peut se réduire à un petit réacteur Ark posé sur le bureau : Réglages › Système › Forme du HUD, ou « HUD réacteur ». Il change de couleur quand HAPPY écoute, agit ou attend ta réponse. Un clic (ou Ctrl+Alt+H) ouvre une bulle pour lui écrire. « Remets le grand HUD » revient en arrière.
- Toutes les applications du PC : HAPPY trouve aussi les jeux Steam et Epic, les raccourcis du Bureau et les applications portables, même si le nom est mal entendu ou seulement décrit (« ouvre mon logiciel de montage »). Si une application n'est pas installée, il propose celle qui fait la même chose.
- Quand HAPPY ne sait pas, il cherche sur Internet, avec la seule clé Groq si aucune clé de recherche n'est réglée. Quand il est bloqué dans une application, il cherche la méthode, essaie autrement, et dit franchement s'il n'y arrive pas.
- « Dis-moi ce qui est marqué sur l'écran » : HAPPY lit le texte exact de ta fenêtre, même si la sienne est devant.
- Il se débrouille aussi dans une application que rien ne prévoyait : « ouvre Paint et prends le pinceau rouge ». Il retient les gestes qui ont marché, sur ton PC seulement, sans le texte écrit. « Oublie ce que tu as appris à l'écran » efface tout.
- Il demande ton « oui » avant d'envoyer, publier, payer, supprimer, installer ou lancer une commande, et n'écrit jamais dans un champ de mot de passe ou de carte bancaire. Échap ou « stop » l'arrête, et si tu reprends la souris, il te laisse la main. « Tester sur ce PC » (Réglages › Système) dit ce qui marche chez toi.
- Le noyau, le HUD et l'hologramme montrent le vrai niveau de la voix, le geste que tu tiens et l'action faite. L'hologramme affiche aussi ce que HAPPY te répond.
- Vidéos explicatives sur tous les sujets, ou à partir d'un cours que tu colles : HAPPY écrit le scénario et te montre chaque scène. Tu corriges ou retires une scène, puis « oui » exporte la vidéo. Rien n'est fabriqué ni publié sans toi.
- Ces vidéos existent en vertical (TikTok, Reels) et en paysage 16:9 (présentations), en trois styles, dans les cinq langues, avec la voix de ton choix. « Vidéo générée par IA » reste toujours affiché.
- À la voix : « fais une vidéo sur la photosynthèse », « fais une vidéo sur les volcans en espagnol en format paysage ».
- Voix naturelle pour ces vidéos, gratuite et sur ton PC : « Installer » sous les réglages de la vidéo, puis « Écouter la voix ».
- Une appli créée par HAPPY est essayée avant d'être montrée. Si elle plante ou n'affiche rien, il la corrige et la réessaie, avec Groq seul. Et il dit franchement quand il n'y arrive pas.
- « Happy, t'es là ? » allume l'atelier holographique. « Ouvre un nouveau projet, appelle-le Mark 2 » crée un vrai projet et fait apparaître son armure, pièce par pièce. HAPPY demande s'il doit rester secret ; si tu dis oui, il refusera de le publier sur GitHub.
- Dans l'atelier, avec les mains : une pince tourne le modèle, deux pinces l'agrandissent, un poing fermé le déplace (ou prend une pièce écartée), deux poings séparent les pièces, et la main ouverte lâche tout. Un geste commencé ne se change plus en un autre. La liste des gestes s'affiche à l'écran, celui qui est compris s'allume. À la voix : « écarte les pièces », « referme les pièces », « agrandis », « réduis », « remets-le au centre ».
- Une vraie conversation : HAPPY tient compte de tout ce qui vient d'être dit, y compris ses annonces et ses réponses instantanées, et réagit à une remarque (« logique, je suis en vacances ») au lieu de demander ce qu'elle veut dire. Vos derniers échanges ne sont plus oubliés quand une demande prend beaucoup de place.
- « CONGÉS » ou un jour férié dans EcoleDirecte n'est plus annoncé comme un cours à 0 h.
- La présentation se télécharge en vidéo : dis « Fais la vidéo de ta présentation », ou va dans Réglages › Audio. HAPPY se filme en arrière-plan, image par image, et le MP4 arrive dans Téléchargements. « Filme-toi avec Back in Black » met ton propre fichier du morceau dans la vidéo, à garder pour toi ; « Filme-toi avec ton rock original » en fait une que tu peux publier, « Filme-toi sans musique » une où ajouter un morceau ailleurs. La vidéo est en Full HD (1920 × 1080), avec des textes assez grands pour un téléphone, des couleurs fidèles et un son au niveau des vidéos en ligne : elle est prête pour LinkedIn. « Filme-toi en version courte » en fait une de moins d'une minute, qui commence tout de suite, sur le rock original, avec un réacteur d'avion dans l'atelier à la place de l'armure, et l'équipe d'agents à la place du réseau. Le noyau y est dessiné au double de sa taille : il reste net du début à la fin.
- L'armure holographique est plus lisible et demande deux fois moins de travail à la carte graphique. Le suivi des mains est calculé à part de l'affichage : il ne le ralentit plus.
- L'hologramme baisse sa netteté avant de perdre en fluidité, et se calme quand personne n'y touche. Réglages › Système affiche les images par seconde mesurées sur ton PC.

**Retiré**
- « Mode démo vidéo » et « Démo automatique » : la vidéo explicative animée les remplace. Tes anciennes vidéos restent dans Documents › HAPPY › Démos.

**Corrigé**
- Mes IA et la recherche web : « Connecter » ouvre la page des clés dans ton navigateur, où « Continuer avec Google » marche. Dans la fenêtre de HAPPY, cette connexion n'aboutissait pas. Sans Google, HAPPY peut toujours tout faire dans sa fenêtre.
- « Encore plus d'IA » : deux IA de plus sans compte ni clé, APIsFreeLLM et Vireonix. Vaaya et Runcrate ne sont gratuits qu'avec un compte GitHub : HAPPY le dit avant la connexion. Une clé toute neuve est réessayée au lieu d'être refusée au premier essai, et la raison d'un échec reste affichée.
- Mes IA : HAPPY reconnaît les clés de Vaaya et de Runcrate, et les prend sans rien demander. Si Vaaya attend un compte GitHub, il le dit au lieu d'accuser la clé.
- Mes IA, recherche web et GitHub : HAPPY ouvre son propre Edge (ou Chrome) pour créer la clé. Tu t'y connectes une fois, avec Google si tu veux ; il crée la clé, la prend et ferme la fenêtre. La connexion est gardée sur ce PC pour les services suivants, et jamais mise dans les sauvegardes. Méthode reprise de Latchkey (Imbue).
- Mes IA : HAPPY prend la clé même quand le site la masque. Il clique lui-même sur « Copier » et retient ce que la page copie. Si tu copies un texte qu'il ne reconnaît pas, il demande « Est-ce ta clé ? » : un clic suffit, plus besoin de la coller.
- Mes IA : après « Connecter », HAPPY prend la clé que tu copies, dans sa fenêtre ou dans ton navigateur. Avant, il ne la voyait pas. Il ne regarde que pendant la connexion, ne garde que la clé du service demandé et la retire du presse-papiers une fois rangée. Même chose pour GitHub et la recherche web.
- NVIDIA : HAPPY essaie les modèles qui existent vraiment aujourd'hui, plusieurs en même temps, et en change seul quand l'un est retiré. Si NVIDIA bloque ton compte (erreur 403), il le dit au lieu d'accuser ta clé.
- Une page de service qui bloque HAPPY est maintenant montrée au lieu de rester cachée.
- Mac : la mesure des parties lentes voit enfin quelle tâche travaille, et HAPPY ne perd plus jusqu'à 35 secondes à ouvrir son serveur local sur certains Mac.
- Mac et Linux : les clés des IA (Gemini, Mistral, OpenRouter…) ne s'enregistraient pas, car l'installation oubliait le module du trousseau. Relance `./installer.sh` pour l'ajouter.
- GitHub lance maintenant les tests sous Linux et macOS, en plus de Windows. Si seul un autre système échoue, « corrige les erreurs » le dit au lieu d'accuser GitHub. Ces tests ne partent que si ton jeton GitHub a le droit « Workflows » : sinon, HAPPY envoie le reste et te dit où l'ajouter.
- « Mets à jour le dépôt sur GitHub » refusait un envoi de plus de 150 fichiers. HAPPY vérifie maintenant que c'est le bon dossier, au lieu de compter, et la demande de « oui » annonce le vrai nombre de fichiers.
- Un fichier dont HAPPY ne se sert plus (liste `.happyretires`) est aussi retiré de GitHub, avec ton « oui ». Il reste sur ton PC.
- Trois tests échouaient sur GitHub à cause de différences entre Windows et Linux : ils sont corrigés. Une suite ralentie a droit à un second essai, et le rapport le dit.
- Le README préparé avec HAPPY n'est plus pris pour une correction faite sur GitHub : ses nouvelles lignes partent bien.
- Un dessin de l'accueil pouvait s'arrêter net sur une erreur quand le PC était très chargé.
- Le HUD s'affichait hors de l'écran quand Windows agrandit l'affichage (125 %, 150 %).
- Le bouton Lecture de Spotify n'était jamais trouvé dans sa fenêtre.
- Le globe reste net quand on zoome : plus de morceaux flous mélangés aux morceaux nets.
- Deux claquements sont reconnus même avec un micro très faible ou une réduction de bruit. Changer de micro prend effet tout de suite, la jauge ne reste plus bloquée, et « Régler sur mes claquements » dit pourquoi il échoue.
- Lancer une nouvelle version ferme l'ancienne, restée ouverte près de l'horloge. Avant, l'ancienne fenêtre revenait et rien ne semblait changé. La date de la version est en bas du menu de gauche.
- Un jeu affiché mais injouable (traînée jamais effacée, rien qui bouge) est repéré et corrigé avant d'être montré.
- « Réparer » essaie vraiment l'appli après la correction. Une appli qui s'ouvre sur un écran vide est signalée.
- Une appli demandée à la voix s'ouvre toute seule.
- Les réglages de la voix Piper (rythme, intonation) n'avaient aucun effet.
- Le HUD ne s'ouvre plus hors de l'écran quand le second écran est débranché, et il se rouvre après un Alt+F4.
- Le PC oubliait ta couleur et ton thème clair à chaque démarrage.
- La conversation revient quand la fenêtre se recharge.
- Une demande sans rapport (« mets-moi un rappel pour 19 h 10 ») n'est plus ajoutée à la tâche dont HAPPY vient de parler : elle est traitée à part.
- « Mets-moi un rappel pour 19 h 10 » crée le rappel tout de suite, même avec « met » et sans dire de quoi. HAPPY oublie aussi une question restée sans réponse depuis dix minutes.
- « Mode concentration pendant 50 minutes » lance bien le mode Concentration, et plus le Pomodoro. « Désactive le mode silencieux » ne l'active plus.
- « Éteins le PC dans 30 minutes » attend vraiment 30 minutes (ou l'heure dite), après ton « oui ». HAPPY l'éteignait tout de suite.
- Un mode limité dans le temps continue après un redémarrage, et sa fin sonne.

**À savoir**
- Les anciens « modes » qui enchaînent plusieurs actions s'appellent maintenant « routines ».
- L'index levé (afficher HAPPY), 🤟 (mode suivant) et la main qui balaie (morceau suivant) sont désormais éteints au départ : coche-les dans Réglages › Système.
- Sans voix installée dans la langue choisie (Réglages › Audio), HAPPY répond par écrit, et une vidéo dans cette langue garde ses sous-titres et sa musique, sans voix.
- Sur un sujet libre, le scénario d'une vidéo vient de l'IA : relis les faits dans l'aperçu avant d'exporter.

## Détail technique de la 10.2

- **Modes de vie** (`happy_modes.py`, `web/modes.js`, `web/modes.css`, suites `t_modes` et `t_modes_page`) : la même ambiance sur le PC et le téléphone, avec un passage animé (aucun mouvement si Windows ou le mode Économie le demande). Un mode règle aussi la longueur des réponses, les tâches mises en avant, les suggestions et le nombre de tâches de fond. Les notifications mises de côté sont annoncées en sortant du mode ; les minuteurs, les rappels et les urgences passent toujours. Option, coupée au départ : le volume et la luminosité du PC suivent le mode, puis reviennent.
- **Une routine qui porte le nom d'un mode** : « mode travail » fait les deux, « routine travail » lance la routine seule.
- **Thème clair « Brume »** (`web/palette.js`, `web/clair.css`, `web/m/m-clair.css`, suite `t_theme_clair`) : 4,5 pour 1 au moins pour chaque texte, 7 pour 1 avec « Contraste renforcé », mesurés sur l'image réelle de l'écran. Le HUD et l'hologramme restent sombres exprès.
- **Langues** (`happy_langue.py`, `web/langue.js`, `web/langues/en.json`, suites `t_langue` et `t_langue_page`) : le même moteur traduit la page et ce que HAPPY dit. Un texte ajouté au code sans sa traduction fait échouer `t_langue`.
- **Claquements** (`happy_claquements.py`, `web/capteurs.js`) : le détecteur juge l'attaque, la couleur et l'extinction du son, puis la ressemblance des deux claquements. Mesuré sur 122 vrais claquements (ESC-50) dans des pièces simulées : 94 % à 2 m, contre 0 % avant ; environ 65 % avec la musique ou la télé en fond. Fausses alertes sur 892 autres sons : 15, contre 24 avant. Le réglage guidé garde quatre nombres, jamais le son.
- **HUD et hologramme** (`happy_hud.py`, `web/hud.html`, `web/hologramme.js`, suite `t_hud`). Mesures sur la même machine sans carte graphique, avant puis après : HUD au repos 16,8 % puis 1,5 % d'un cœur, HUD en écoute 16,7 % puis 6,3 %, vue Terre 19 puis 31 images par seconde, vue Atelier inchangée (30).
- **Nouveautés dans le README** (`happy_github.py`, suite `t_github`) : la partie « Nouveau » des trois dernières versions du CHANGELOG va dans un bloc repéré par `<!-- nouveautes:debut -->` et `<!-- nouveautes:fin -->`, traduit une seule fois par version. HAPPY ne réécrit que ce bloc, même si le README a été corrigé sur GitHub. Sans CHANGELOG, l'IA résume les fichiers changés, ou n'ajoute rien. Réglage `github_nouveautes_readme` pour couper.
- **Projets** (`happy_projets.py`, `web/projets.js`, suite `t_projets`) : la liste est dans `projets.json`, dans tes données. Le dossier choisi avant la 10.2 y entre tout seul.
- **Vidéos** (`happy_video.py`, `happy_explication.py`, `happy_studio.py`, `web/video.js`, suites `t_explication` et `t_studio`) : le format, le style, la langue et la voix sont un contexte, le moteur de dessin est le même. Un cours collé est une donnée, jamais une consigne, et ses nombres sont les seuls permis.
- **Journal des actions** (`happy_journal.py`, `web/journal.js`, suite `t_journal`) : alimenté par le répartiteur d'outils, les ordres directs et les boutons sensibles. Ni clé, ni mot de passe, ni contenu de message. 90 jours et 2 000 lignes au plus.
- **Gestes** (`happy_gestes.py`) : zone, taille de main minimale, main immobile, tenue de 0,5 s au lieu de 0,7 s, 15 images par seconde quand une main est là et 5 sinon. La page de réglages reçoit 21 points, jamais l'image.
- **Quatre polices libres** dans `web/polices/`, servies par le PC : voir `LICENCES_TIERCES.md`.

## 10.1 · GitHub, tâches de fond et premiers pas sur macOS et Linux

**Nouveau**
- HAPPY peut analyser, documenter et publier tes dépôts GitHub, toujours après ton « oui ».
- Tu peux lui confier un travail en fond et suivre son avancement.
- HAPPY se lance depuis le code source sous macOS et Linux (expérimental).
- « Mes IA » : un bouton « Déconnecter » pour chaque service.
- Réglages › Système › Sauvegarde : un bouton retire les clés lisibles de tes anciennes sauvegardes.

**Corrigé**
- Les accents du bac à sable Python sous Windows.
- Deux séances Pomodoro lancées coup sur coup ne s'annulent plus.
- Recharger la page (Ctrl+R) ne donne plus de page blanche, et l'hologramme ne s'ouvre plus vide.
- Google, GitHub, EcoleDirecte et la box restent connectés quand « Mes IA » sert.
- Supprimer un profil efface aussi son visage et sa voix.
- Au repos, l'affichage demande environ trois fois moins de travail au PC.

**À savoir**
- Le code de HAPPY est maintenant public, sous licence AGPL v3. Trois modules restent réservés à l'installeur.
- Tes clés ont quitté `config.json` pour un coffre chiffré par ton compte Windows. Sur un autre PC, ou si tu reviens à une version plus ancienne, il faudra reconnecter tes services.

## Détail technique de la 10.1

- **Ctrl+R et hologramme vide** (suites `t_connexions` et `t_page`) : une requête refusée n'était pas lue en entier, et ses restes abîmaient la requête suivante sur la même connexion. HAPPY ferme maintenant la connexion après un refus (PC et téléphone), et la page n'envoie plus d'adieu inutile quand on la recharge. 50 rechargements réussis sur 50, contre 2 sur 6 avant.
- **Affichage plus léger, un seul mode Économie** (`web/economie.js`, suites `t_economie` et `t_page`) : ce qui est caché n'est plus dessiné. Travail d'affichage mesuré sur une machine sans carte graphique : Repos 37 % → 11 %, Conversation 62 % → 22 % ; avec le mode Économie, 7 % et 8 %. Les Réglages, la palette Ctrl+K, la pastille « Économie » et le Docteur PC commandent maintenant le même mode.
- **« Mes IA »** (suite `t_mes_ia`) : page remise au propre, services connectés d'abord. « Déconnecter » efface la clé de ce PC et retire le service de la bascule automatique.
- **Accessibilité** (`web/acces.js`) : chaque champ, menu et bouton à état a un nom pour un lecteur d'écran. L'outil axe trouvait 16 problèmes en thème sombre, il n'en trouve plus. Les contrastes du thème clair restent à refaire.
- **Clés hors de `config.json`** (`happy_secrets.py`, `happy_coffre.py`, suite `t_secrets`) : 14 réglages (Groq, IA de secours, OpenRouter, Tavily, Brave, mail, Telegram, Discord, Instagram, Home Assistant, Google, Porcupine, liens iCal), les jetons Spotify, les clés des outils MCP et la liaison entre tes PC. Le déplacement se fait au premier lancement : chaque clé est écrite au coffre, relue, puis seulement retirée du fichier. Si le coffre ne répond pas, rien n'est perdu et HAPPY réessaie. Le Diagnostic a un contrôle « Coffre des clés ».
- **Un seul chiffrement Windows** (suite `t_coffre_windows`, sur Windows seulement) : le code existait en cinq copies qui partageaient les mêmes fonctions. Dès que celle de « Mes IA » servait, les quatre autres échouaient jusqu'au redémarrage : Google, GitHub, EcoleDirecte et la box paraissaient déconnectés, et une connexion refaite à ce moment-là était enregistrée sans chiffrement. Il n'en reste qu'une, et ce qui avait été écrit en clair est chiffré au lancement suivant.
- **Sauvegardes sans clé lisible** : les clés, les connexions et les empreintes partent dans un bloc chiffré par ton compte Windows. Restaurer ne remplace jamais une connexion d'aujourd'hui par une connexion illisible. Le bouton « Nettoyer » refait les anciennes sauvegardes sans clé lisible, les vérifie, puis remplace les fichiers ; HAPPY ne le fait jamais seul. Souvenirs, agenda et discussions restent lisibles dans une sauvegarde.
- **Empreintes de visage et de voix** (suite `t_empreintes`) : fichiers chiffrés par ton compte Windows, effacés avec le profil. Les empreintes de profils déjà supprimés sont effacées au lancement, seulement si la liste des profils se lit bien.
- **Modèles contrôlés avant usage** (`happy_telecharge.py`, suite `t_telecharge`) : gestes, suivi des mains et reconnaissance de la voix. Taille et empreinte SHA-256 vérifiées à l'arrivée et à chaque ouverture ; un fichier abîmé ou remplacé n'est jamais ouvert.
- **Deux suites remises à jour** : `t_44` vérifie que ta voix n'est pas envoyée en ligne quand la transcription du PC tombe en panne, `t_connexion_auto` vérifie la création d'une clé Tavily et GitHub dans un vrai navigateur.
- **Dépôt des téléchargements renommé `happy_release`** : les liens des README et l'adresse des mises à jour suivent ; une configuration avec une ancienne adresse connue est corrigée au démarrage.
- **Vitrine GitHub** : README anglais et français réécrits (état du projet, limites, différences entre le dépôt et l'installeur, données envoyées aux services d'IA), images de `docs/images` avec des données d'exemple, titre des Releases sans « (correctif 0) », nom HAPPY dans le guide, mises à jour cherchées à la nouvelle adresse du dépôt (H.A.P.P.Y, ancien jarvis_updates).
- **README en anglais pour GitHub** : `README.md` est maintenant en anglais (pour les recruteurs) et `README.fr.md` en français, chacun avec un lien vers l'autre. **« Mets à jour le dépôt » n'emporte plus que les fichiers du PC** : ce qu'une autre demande avait préparé (un README écrit par l'IA avec des repères [À COMPLÉTER], par exemple) est retiré de l'envoi et signalé, au lieu de partir sans que tu l'aies vu.
- **Tests GitHub verts sous Windows** : 14 suites échouaient seulement sur le serveur Windows de GitHub. Trois vrais défauts corrigés : le bac à sable Python renvoyait ses messages sans accents (« Bac � sable ») sous Windows ; deux séances Pomodoro lancées dans la même fraction de seconde pouvaient s'annuler (numéro de séance unique désormais) ; un fichier texte écrit sous Windows gardait ses retours chariot à la lecture. Le reste venait des tests eux-mêmes : chemins Windows, fuseau horaire (réglé sur Paris dans le workflow), mode d'alimentation réellement changé pendant un test, bilan du soir déclenché selon l'heure, rechargement MCP plus lent, valeurs propres à la machine. Deux tests instables sur le serveur Windows rendus fiables (question d'une tâche de fond attendue avant d'être lue, marges du profileur adaptées aux tranches de 15,6 ms de Windows).
- **Tests au même résultat à toute heure** : pendant les tests, aucune boucle de fond de HAPPY ne démarre (bilan du soir, nuit automatique, suggestions…), un pic de CPU ne refuse plus de travail, et une suite ne démarre plus à cheval sur minuit. Une nouvelle suite, `t_horloge`, échoue si un module oublie cette règle. Un vrai défaut corrigé au passage : après le plantage d'un serveur MCP, HAPPY pouvait attendre 2 minutes au lieu de le relancer tout de suite. Les tests attendent maintenant le résultat lui-même au lieu d'un temps fixe : un serveur GitHub très lent ne les fait plus échouer. Le bac à sable Python n'affiche plus les messages de chargement des bibliothèques dans ton résultat.
- **Vraie description pour le dépôt de HAPPY** : quand HAPPY publie son propre code, la description « About » du dépôt est toujours la sienne (assistant personnel type Jarvis, voix, mémoire, contrôle du PC, tâches de fond, GitHub Manager, AGPL-3.0), jamais un texte générique inventé par l'IA.
- **Seulement ce qui est sans informations personnelles** : un fichier `.happypublie` à la racine d'un projet liste les seuls fichiers et dossiers qui peuvent partir sur GitHub. Tout le reste reste sur le PC (portfolio, notes, nouveaux dossiers…). Celui de HAPPY autorise le code, `docs`, `documentation`, `tests`, `web`, `voix`, `.github` et `.githooks`. HAPPY écarte aussi tout fichier qui contient un e-mail personnel ou un numéro de téléphone (sauf les exemples du type 06 12 34 56 78, les faux des tests et le code de bibliothèques tierces), et les images de `docs/captures` que le README n'affiche pas. Une dernière vérification refait ce contrôle au moment de publier.
- **Toujours les nouvelles images** : avant de publier ou de mettre à jour le code de HAPPY (« publie le code de HAPPY sur GitHub », « mets à jour le dépôt HAPPY-framework »), HAPPY reprend ses captures si sa fenêtre est ouverte, les range dans son dossier (`docs/captures`) et met à jour les liens d'images du README sur le PC. Les captures demandées à part y vont aussi. Plus d'anciennes images envoyées avec le code. Sans fenêtre ou si une photo rate, l'envoi continue avec les images du dossier. Réglage `github_captures_auto` (activé par défaut).
- **Fichiers privés (`.happyprive`)** : un fichier `.happyprive` à la racine d'un projet liste ce qui reste sur le PC (un chemin ou un motif par ligne). HAPPY ne publie ni ne synchronise jamais ces fichiers, et les montre « privé » dans la liste des écartés. Pour HAPPY lui-même : `happy_cerveau_agent.py`, `happy_missions.py` et `happy_mobile.py`, réservés à la version complète. Sans eux, HAPPY démarre normalement (fonctions désactivées, sans erreur dans le journal) et leurs tests sont ignorés.
- **Licence AGPL v3** : HAPPY passe de la GNU GPL v3 à la GNU AGPL v3 (fichier `LICENSE`). Même liberté pour tous, mais quiconque proposerait HAPPY modifié comme service en ligne doit aussi publier son code. Le README l'indique, avec « Licence commerciale disponible sur demande » et une note pour les contributions. La vidéo de présentation et le Studio disent « AGPL v3 ».
- **GitHub Manager, une compétence native.** « Prépare-moi mon GitHub », « améliore la présentation de mon projet Happy », « documente ce dépôt », « analyse la qualité de mon code », « prépare ce projet pour un recruteur », « vérifie si mes dépôts sont bien organisés » (voix, Chat IA, téléphone). HAPPY comprend l'intention, fait son plan et travaille seul en tâche de fond. Il lit (compte, dépôts, arborescence, fichiers), analyse (technologies, architecture, README, docs, tests, intégration continue, note de présentation sur 100, audit de tout le compte), PRÉPARE sur le PC (README professionnel en anglais et en français, documentation d'architecture, d'installation ou de contribution, présentation pour un recruteur, README de profil, description et sujets du dépôt, n'importe quel fichier texte), montre le diff exact, puis PUBLIE après ton « oui » sur une branche `happy/…` avec une demande de fusion : ta branche principale ne change jamais, c'est toi qui fusionnes. « Annule la dernière publication GitHub » ferme la demande, supprime la branche et remet description et sujets. Nouveau module `happy_github.py`, carte dans Outils MCP.
- **Captures du README prises par HAPPY lui-même** : « mets les nouvelles captures dans le README de HAPPY-code ». HAPPY ouvre ses propres pages l'une après l'autre (console, plans, Diagnostic, Docteur PC, Atelier, Outils, Mes IA), photographie sa fenêtre et prépare `docs/captures/*.jpg`, puis adapte les liens d'images du README. Les pages qui montrent ta vie (mémoire, agenda, conversations, révision, projets, réglages) ne sont prises que si tu les nommes. Les images restent dans Documents de HAPPY › github › captures pour que tu les regardes avant ton « oui ».
- **Envoyer ses modifications sur un dépôt existant** : « envoie mes modifications sur GitHub » ou « mets à jour le dépôt HAPPY-framework » compare le dossier du projet avec le dépôt où son code est en ligne et prépare seulement les fichiers changés ou nouveaux (mêmes exclusions que la première publication, fichiers avec un secret écartés, rien n'est supprimé en ligne, et un fichier modifié sur GitHub depuis l'envoi du PC, comme un README fusionné, n'est jamais écrasé), puis demande de fusion après ton « oui ». HAPPY retient le dossier du PC lié à chaque dépôt. « Mets à jour le dépôt X » est fait directement, sans passer par l'IA (qui pouvait inventer un dossier introuvable), puis HAPPY demande ton « oui ». Un dépôt renommé sur GitHub est suivi sous son nouveau nom. « Mets les nouvelles captures dans le README » est fait sans IA : photos, puis chaque image du README qui n'a pas été reprise est remplacée par une nouvelle capture (lien et texte alternatif), puis le « oui ». Captures prises aussi avec la nouvelle interface (Repos / Travail : l'accueil devient l'image principale du README). Captures : une liste de pages mal écrite (« toutes », « Docteur PC », « Mes IA ») ne bloque plus rien. GitHub Manager publie maintenant aussi les images et autres fichiers binaires, vérifiés octet par octet.
- **Tests remis à jour** : 18 suites avaient pris du retard sur HAPPY (cerveau local branché seulement si le routeur est actif, souvenirs étiquetés, recettes de compétences contrôlées à l'identique, caméra HD par défaut, transcription jamais envoyée en ligne sans ton accord…) : chacune a été vérifiée puis rattrapée. Modules facultatifs déclarés (playwright, faster-whisper) ; pandas et matplotlib installés sur GitHub. Sur GitHub, le lanceur écrit le détail de chaque échec dans le journal.
- **Plan refusé : la vraie raison est de nouveau donnée** (« l'outil X n'est pas permis dans un plan ») au lieu d'un message de format générique, à l'utilisateur et au modèle qui corrige son plan.
- **Tests de GitHub Actions sous Windows** : la suite plantait (`UnicodeEncodeError` sur « ✓ ») parce que la console de GitHub Actions écrit en cp1252. `tests/lancer.py` écrit maintenant en UTF-8 et le workflow force `PYTHONUTF8`.
- **Une tâche n'annule plus ce qu'elle vient de réussir** : les outils d'annulation ne sont proposés à une tâche de fond que si ta demande parle d'annuler ; les messages de réussite ne présentent plus l'annulation comme une étape à faire.
- **Réponses détaillées comprises** : « oui, ce code est dans le dossier HAPPY, et j'aimerais H.A.P.P.Y comme nom » est relié à la demande d'avant (un « oui » seul, ou un « oui » attendu par une action, reste une confirmation). Une réponse qui complète une demande de compétence passe par ses phrases reconnues (ex. publier le code avec le nom donné, « X comme nom » compris).
- **Mettre le code d'un projet du PC sur GitHub** : « publie le code de HAPPY sur GitHub » (ou de n'importe quel dossier de projet) prépare un NOUVEAU dépôt public (`happy-assistant` par défaut). HAPPY prend les fichiers suivis par git (ou tout le dossier), laisse sur le PC les données personnelles (Notes de cours…), les clés (.env, .pem…), les binaires et fichiers générés, les contenus sous droits (modèles Iron Man) et tout fichier où un secret est repéré, et ajoute un .gitignore s'il manque. Le contenu ne passe jamais par l'IA. Après ton « oui » : dépôt créé, un seul commit propre (sans l'ancien historique), chaque fichier vérifié par son empreinte ; au moindre écart le dépôt passe en privé. « Annule la dernière publication GitHub » le repasse en privé (jamais supprimé). Deux faux jetons écrits en clair dans les tests sont maintenant assemblés en morceaux.
- **HAPPY suit la conversation, pour toutes les demandes** : quand il vient de te poser une question (« pour quel jour ? », « pour quel dépôt ? ») et que tu réponds court, ta demande de départ est rappelée à l'IA avec ta précision, pour qu'elle la fasse au lieu de reposer une question. Si la demande relève d'une compétence native (GitHub aujourd'hui, les suivantes ensuite), sa mission part directement. Jamais pour « oui / ok / vas-y / non », une nouvelle question ou un échange déjà conclu. Socle commun dans `happy_domaines.py` (`demande_d_origine`).
- **GitHub Manager comprend la conversation** : « documente mon dépôt H.A.P.P.Y », « améliore la présentation de mon projet », « prépare ce projet pour un recruteur », « vérifie si mes dépôts sont bien organisés » lancent la mission tout de suite (« documente » sans précision : README bilingue, architecture et installation). Et si HAPPY vient de poser une question sur GitHub (« quel type de documentation ? »), une réponse courte comme « un README bilingue » est reliée à la demande d'avant au lieu de la faire oublier. « oui », « ok », « vas-y » restent réservés aux demandes d'accord.
- **Tâches de fond qui n'inventent plus leur bilan** : la consigne permettait de « faire une hypothèse » quand une information manquait, et le raccourcissement du fil pouvait effacer les résultats des outils ; une IA faible écrivait alors un bilan imaginaire (dépôts inexistants, étoiles). Désormais : hypothèses seulement sur un choix, jamais sur une donnée ; les 12 derniers résultats d'outils sont rappelés à chaque tour et ne sont jamais effacés ; un bilan qui parle d'« hypothèses » ou de données « non fournies » est refusé, puis remplacé par ce que HAPPY a constaté. Une compétence peut ajouter son propre constat (GitHub : ce qui est préparé sur le PC et les demandes de fusion ouvertes pendant la tâche).
- **« Connecter GitHub » dans HAPPY** : comme pour « Mes IA », HAPPY ouvre GitHub dans sa propre fenêtre sur la page de création de jeton déjà remplie (nom, droits Contents, Pull requests et Administration, 6 mois). Tu te connectes toi-même ; il choisit « All repositories », clique « Generate token », teste le jeton et le chiffre. Il ne crée rien tant que ce choix n'est pas fait ; s'il ne comprend pas la page, la fenêtre t'est montrée. Aussi par la phrase « connecte mon GitHub » et dans le bouton « Mon GitHub » de l'Atelier. Coller un jeton soi-même reste possible (« Avancé »). Le pilote de `happy_connexion_auto.py` sert maintenant à plusieurs services.
- **Garde-fous GitHub** : jeton chiffré par Windows dans le nouveau coffre `happy_coffre.py` (ou GitHub CLI, sans jeton écrit), jamais montré à l'IA ni au journal ; contenu des dépôts privés non lu sans ta permission ; publier et annuler sont critiques dans le registre (ton « oui » décrit dépôt, fichiers, lignes et une empreinte : si la préparation change, rien ne part) ; secrets cherchés dans tout ce qui part ; conflit détecté si un fichier a changé sur GitHub ; chaque fichier relu sur la branche après publication, la branche est supprimée au moindre écart ; HAPPY ne supprime jamais un dépôt ni une branche qu'il n'a pas créée et ne fusionne rien.
- **Domaines de compétence** (`happy_domaines.py`) : le socle pour les prochaines compétences natives. Un module déclare ses outils avec leur niveau de risque et le socle les branche partout (IA, registre, Guardian, plans, tâches de fond, téléphone, choix des outils envoyés à l'IA), avec un outil « mission » guidé par les consignes du domaine. Les tâches de fond acceptent maintenant un domaine (consignes et budget d'actions propres). Nouvelle suite de tests `t_github` (faux GitHub, aucun appel réseau).
- **Tâches de fond (un vrai Jarvis).** Tu confies un travail à HAPPY et il le fait seul pendant que tu fais autre chose : « en fond : prépare-moi une fiche sur le modèle OSI et envoie-la sur mon téléphone », « pendant que je joue, rédige le mail pour mon prof et envoie-le quand c'est prêt », ou simplement « occupe-toi de… » (voix, Chat IA, téléphone). Nouveau module `happy_taches_fond.py`. HAPPY découpe l'objectif en un petit plan (2 à 6 étapes), avance une action à la fois en regardant chaque résultat, et la carte de la tâche montre l'étape en cours et une vraie barre d'avancement (pile des minuteurs, widget « En fond » et centre d'activité de la nouvelle interface). À la fin, un autre modèle relit le résultat, puis HAPPY te prévient (voix selon la discrétion, donc jamais en plein jeu ; toast ; téléphone) et garde le résultat dans la conversation.
- **Ton « oui » avant tout geste visible ou irréversible.** Chercher, lire, rédiger, noter, enregistrer un document, préparer un brouillon : HAPPY le fait seul. Ouvrir une appli ou un site, envoyer le mail, supprimer une note ou un événement, vider la liste de courses, fermer un programme : la tâche se met en pause et te demande (boutons Oui / Non sur la carte et dans la notification du téléphone, ou « oui » / « non » à la voix, « oui pour la tâche 2 » s'il y en a plusieurs). Les autres tâches continuent pendant ce temps. Un « oui » tout court ne compte que s'il répond directement à la question ; une voix inconnue ne peut pas valider ; le mail envoyé est celui que tu as accepté (s'il a changé entre-temps, HAPPY redemande). Jamais : éteindre le PC, valider une amélioration, changer les réglages.
- 2 tâches travaillent en même temps (réglage `taches_fond_max`), les suivantes attendent leur tour ; budget de 25 actions et 40 min de travail par tâche ; sans réponse au bout de 2 h, l'action est abandonnée et la tâche continue sans elle. « Où en sont mes tâches de fond ? », « arrête la tâche de fond 2 ». Une tâche coupée par la fermeture de HAPPY n'est jamais rejouée toute seule : bouton « Relancer ». Routes `/api/taches_fond`, `/api/tache_fond`, `/api/tache_fond/{lancer,repondre,annuler,relancer,supprimer}`. Nouvelle suite de tests `t_taches_fond`.
- **Correctif important : l'orchestrateur ne se chargeait plus** depuis la 9.5 (expression régulière mal fermée dans `happy_orchestrateur.py`). Conséquence : le mode travail de l'agent (« proposer_travail ») échouait et les missions tournaient sans le contrôle de périmètre commun. Il se charge de nouveau.
- **Multiplateforme.** HAPPY tourne maintenant depuis le code source sous macOS et Linux, plus seulement sous Windows. Nouveau module `happy_os.py` : sous Windows, rien ne change ; ailleurs, chaque action passe par les commandes standard du système, jamais par un shell (macOS : `open`, `osascript`, `pmset`, `afplay`, LaunchAgent ; Linux : `xdg-open`, `gtk-launch`, `wpctl` / `pactl` / `amixer`, `playerctl`, `brightnessctl`, `systemctl` / `loginctl`, `wmctrl` / `xdotool`, `notify-send`, `paplay`, `~/.config/autostart`). Un outil absent donne une phrase qui dit quoi installer.
- Ce qui marche partout : ouvrir un fichier, un dossier ou une appli (dossiers Applications sous macOS, fichiers `.desktop` sous Linux, noms français comme « calculatrice » ou « bloc-notes »), volume, musique (pause, suivant), luminosité, verrouillage, extinction / redémarrage / veille après ton « oui » avec les mêmes 30 s pour annuler (tenues par HAPPY), fenêtres, lecture de la voix par le lecteur du système (coupable par « stop »), démarrage avec la session, raccourci global (`pynput`), icône de la barre des tâches (Linux), écran du PC, télécommande et extinction depuis le téléphone, protocole sécurité (`xprintidle` sous Linux), boîte d'erreur au démarrage, arrêt propre quand le système s'éteint (SIGTERM).
- Sécurité inchangée : rien d'irréversible sans « oui » ; un script (`.sh`, `.command`, `.desktop`, `.AppImage`, fichier exécutable…) n'est jamais ouvert par son nom ; les textes passés à AppleScript sont échappés.
- Linux en français : les dossiers Bureau, Téléchargements, Images… sont trouvés par `~/.config/user-dirs.dirs`.
- Installation : `installer.sh` (environnement `.venv`, modules, fenêtre Qt sous Linux, entrée dans le menu des applications) et `lancer_happy.sh`. `Lancer_HAPPY_Web.pyw` retrouve aussi `.venv/bin/python`. Icône `happy.png`.
- Reste propre à Windows : Docteur PC, pilotes, Windows Hello, « agir sur la sélection ». Ils se désactivent proprement ailleurs.
- Correctif : avertissement « invalid escape sequence » de `happy_groupe.py` sous Python 3.12+.
- Nouvelle suite de tests `t_multiplateforme` (système simulé : passe sous Windows, macOS et Linux).

## 10.0 · Portfolio BTS SIO

- Publiée le 19 décembre 2026 : création d'un portfolio BTS SIO et premières tâches de fond.

## 9.9 · Accréditation dans le .exe et présence Discord

- **Accréditation par visage : le .exe reconnaît enfin la clé créateur.** `build_web.bat` construisait le .exe sans `createur.pub` : HAPPY installé ne pouvait jamais vérifier la clé, alors que tout marchait depuis le dossier. La clé publique est maintenant écrite dans le code (`happy_createur.py`, par `cle_createur.py integrer`, lancé tout seul par `build_web.bat`) ; `createur.pub` et cryptography sont aussi ajoutés au .exe. La signature se vérifie même sans le module cryptography (vérificateur Ed25519 en pur Python), et `createur.cle` / `createur.pub` sont cherchés à plusieurs endroits (`~/.happy`, `~/.jarvis`, `%APPDATA%\HAPPY`, `~/.happy_createur`). `python cle_createur.py voir` montre où HAPPY cherche et pourquoi il refuse.
- **Windows Hello** : une panne technique (fenêtre Hello qui ne s'ouvre pas) ne ferme plus l'accès ; un refus ou une annulation, si. `cle_createur.bat` marche aussi sans `.venv`.
- **Présence Discord** : « Joue à H.A.P.P.Y. » avec le logo, lancée et arrêtée avec HAPPY.
- **Portfolio BTS SIO (Atelier)** : « fais-moi un portfolio pour mon BTS SIO SLAM » (ou le bouton 🎓 Portfolio BTS SIO, la voix, le Chat IA). HAPPY construit tout seul le site complet : accueil, parcours, BTS SIO, une fiche par réalisation, compétences et tableau de synthèse E5 (imprimable et CSV), veille, contact. Un autre modèle relit comme un jury ; le code vérifie les 6 compétences du bloc 1 et n'invente ni entreprise, ni date, ni lien (ce qui manque est marqué « À compléter »).
- **Portfolio plus précis** : avec ton accord (cases du formulaire, ou « en regardant mon PC / mon GitHub »), HAPPY lit sans rien modifier ce qu'il sait de toi (souvenirs, conversations), tes projets sur le PC (langages, README, dates des commits, documents CV / stage / rapport ; jamais les .env ni les clés), ton GitHub public, les pages que tu donnes et ton CV en PDF (exporté de Canva), copié dans le site. Les dates et lieux trouvés là sont gardés ; ceux qui n'y sont pas restent « À compléter ».
- **Portfolio : internet et LinkedIn** : HAPPY cherche ton nom sur le web public et te montre les résultats ; seuls ceux que tu coches servent (homonymes possibles). LinkedIn est lu dans la fenêtre de navigateur séparée de HAPPY, où tu te connectes toi-même la première fois (aucun clic, aucune saisie de sa part), ou depuis l'export PDF de ton profil.
- **Portfolio tout seul** : « fais-moi un portfolio » suffit. La première fois, HAPPY demande s'il peut utiliser toutes ses sources à chaque fois ; ensuite il fait le nécessaire. Il devine ce qui manque à ton profil (nom, session, pseudo GitHub d'après tes dépôts) seulement si tes sources le disent mot pour mot. Le PDF de ton profil LinkedIn devient « Télécharger mon CV » (sinon un CV rédigé par HAPPY, imprimable) ; ton e-mail et ton téléphone trouvés sont proposés, puis affichés dans Contact si tu confirmes.
- **Portfolio à partir de ton CV LinkedIn** : HAPPY ne rédige plus de CV, il prend celui que tu as posté sur LinkedIn (le CV mis en avant dans ta Sélection, sinon celui de tes candidatures, sinon le PDF de ton profil), le lit en premier et met tout dans le portfolio : formations, expériences, langues, centres d'intérêt, certifications, coordonnées. Il est proposé dans « Télécharger mon CV ». Plus aucun « À compléter » : en mode tout seul, le contact et les pages internet sûrement à toi sont utilisés directement, et ce qui manque est seulement noté dans le LISEZMOI.
- **Portfolio : HAPPY se renseigne** : avant d'écrire, il cherche sur internet ce que sont vraiment les organisations de ton CV (une communauté d'agglomération comme la CAPI n'est pas une entreprise de services informatiques) et des articles récents sur ton sujet de veille, résumés avec leur lien. Le jury vérifie qu'aucune organisation n'est décrite à tort, et un lien d'article qui ne vient pas de la recherche est retiré.

## 9.6 · Quotidien, visage et sécurité

- **Recherche de lieux : ta position sans te la demander.** HAPPY prend la localisation de Windows (GPS ou Wi-Fi, si elle est autorisée pour les applications de bureau), sinon une position approximative d'après ta connexion Internet (ipwho.is), sinon ta ville par défaut ; gardée 10 min. Réglage `localisation_auto` (oui par défaut) ; `ma_position` force un lieu. « Trouve-moi où sont les salles du groupe Neoness en fonction de ma position », « où est la pharmacie la plus proche ? », « il y a une boulangerie près de chez moi ? » partent directement sur le globe (réflexe, sans l'IA) : HAPPY dit la plus proche, avec sa distance et son adresse, et les deux suivantes. Sans résultat dans ta ville, le rayon s'élargit et ce sont les plus proches qui sont proposées. L'IA sait aussi qu'elle ne doit plus demander ta ville ni chercher ces lieux sur le web.
- **Globe de l'hologramme façon Google Earth** (suite de tests `t_holo_relief`) : vrai relief (altitudes libres Mapzen Terrain Tiles, servies par AWS sans clé et relayées par HAPPY, nouvelle route `/api/holo/relief`, réglage `holo_relief`), montagnes un peu accentuées (× 1,5) et ombrées par un soleil venu du sud-ouest. En descendant près du sol, la vue se penche toute seule vers l'horizon (Maj + glisser ou clic droit pour régler, V : vue verticale, B : inclinaison auto), avec un ciel bleu et un voile sur les lointains. De l'espace le globe reste holographique ; sous ≈ 400 km les vraies couleurs reviennent et la lueur s'efface pour une image nette. Netteté : les tuiles sont choisies d'après les pixels réels de l'écran (écrans haute densité compris), les plus grandes à l'écran d'abord (premier plan net en vue inclinée), jusqu'à 600 en mémoire. La caméra ne passe jamais sous le relief ; les repères de lieux sont posés sur le sol ; l'altitude affichée est celle au-dessus du sol.
- **Recherche de lieux sur le globe** (outil de l'IA `chercher_lieux`, suite de tests `t_holo_lieux`) : « trouve-moi où sont les salles Neoness autour de moi », « les pharmacies les plus proches », « les Decathlon en France ». HAPPY cherche dans OpenStreetMap (Overpass, gratuit et sans clé ; Nominatim si Overpass ne répond pas), autour de ta position (réglage `ma_position` : « 48.85,2.35 » ou une adresse, sinon ta ville par défaut), d'une ville dite, ou dans tout un pays. Une enseigne nommée ou une catégorie (pharmacie, boulangerie, salle de sport, gare, hôpital, distributeur…) ; le rayon s'élargit tout seul tant que rien n'est trouvé (10, 40, 150 puis 400 km pour une enseigne). L'hologramme s'ouvre sur la Terre : repères numérotés, « VOUS » en bleu, cadrage sur tous les résultats, liste à gauche (distance, adresse, horaires) ; un clic descend sur le lieu avec sa fiche. L'IA reçoit la même liste et ne répond qu'avec elle. La barre « Aller à… » de l'hologramme accepte aussi « les salles Neoness ». Nouvelle route `/api/holo/lieux`.
- **Anneau du jour autour du noyau** (Conversation) : le même anneau que le briefing, en version calme, entoure le noyau en permanence avec ta vraie journée (cours en cyan, agenda en or, cours annulés en pointillé, l'heure en rouge). Sous « En veille », une ligne dit la prochaine chose utile (« En cours : CEJM jusqu'à 16 h · A12 », « Vacances jusqu'au … », « À rendre demain : 2 devoirs »). Les réponses de HAPPY ont un filet à gauche et les anciens échanges s'estompent. Caché sur écran étroit ; animations coupées si Windows demande moins d'animations.
- **Outil de l'IA consulter_ecole** : les questions libres sur l'école (« j'ai un contrôle bientôt ? », « j'ai bien bossé en maths ce trimestre ? ») passent par un seul outil en lecture seule (devoirs, interros, notes, moyennes), proposé seulement quand la question en parle, aussi depuis le téléphone. Sans EcoleDirecte relié, il dit pourquoi au lieu d'inventer.
- **Point du matin** (happy_matin) : la première fois que tu es devant le PC entre 6 h et 11 h, une fois par jour, HAPPY ouvre le briefing et dit la météo, tes cours (premier cours, salle, fin, cours annulés, ou « vacances jusqu'au … »), ce qui est à rendre aujourd'hui, tes nouvelles notes et ton agenda. En jeu, en vidéo ou en réunion, il le garde pour plus tard. « Fais-moi le point » le redonne à la demande ; « désactive le point du matin » le coupe (le brief envoyé au téléphone reste « brief du matin »).
- **Préparer demain** : le rappel du soir donne aussi le premier cours du prochain jour de classe (« Demain tu commences à 8 h : SLAM en B204. À rendre : … »), même sans devoir, et ne dit rien pendant les vacances.
- **Devoirs et notes EcoleDirecte** (happy_devoirs) : HAPPY lit ton cahier de texte et tes notes avec le compte EcoleDirecte déjà relié. Il annonce une nouvelle note ou un nouveau devoir une seule fois (rien à la toute première lecture), rappelle la veille au soir (18 h, devoirs_rappel_h) ce qui est à rendre et pas encore coché comme fait, et répond tout de suite à « quels sont mes devoirs ? », « j'ai quoi à faire pour lundi ? », « ma dernière note ? », « ma moyenne en maths ? ». Les devoirs apparaissent dans l'agenda et dans le briefing (« À rendre », « Dernière note »). Seulement ce qu'EcoleDirecte publie : aucune note ni moyenne recalculée.
- **Mode vacances** : quand aucun cours n'est prévu pendant au moins 5 jours de semaine (déduit des vrais cours EcoleDirecte ou iCal, un simple week-end ne compte pas), HAPPY dit « Vacances : pas de cours jusqu'au … » et le briefing bascule sur l'agenda perso, avec la reprise en doré.
- **Jour sans cours : le prochain cours est indiqué** dans le briefing (« Prochain cours : SLAM · lundi 4 janvier · 8h · B204 »). EcoleDirecte est lu sur 5 semaines (au lieu de 2) pour voir la rentrée après les vacances.
- **Agenda perso Apple (iCloud), Google ou Outlook combiné avec l'école.** Réglages › Agenda (ou onglet « Agenda Apple » du briefing) : colle le lien du calendrier public (iPhone : Calendrier › Calendriers › ⓘ › Calendrier public › Envoyer le lien). Ses rendez-vous rejoignent la ligne « Perso » du briefing et de la frise, à côté des cours EcoleDirecte ou iCal, et les réponses « qu'est-ce que j'ai lundi ? ». Événements qui se répètent dépliés (chaque semaine, BYDAY, COUNT, UNTIL, exceptions et occurrences déplacées), événements sur plusieurs jours montrés chaque jour (« Stage (jusqu'au 29/1) »), heures UTC converties. Relu toutes les 20 min ; un lien qui ne renvoie pas d'agenda n'est pas gardé et l'ancien lien reste.
- **Correctif : « Connecter EcoleDirecte » n'affichait pas le formulaire** quand un lien iCal était enregistré mais n'avait jamais marché (ex. une adresse de page EcoleDirecte). Le bouton ouvre maintenant toujours le formulaire ; un lien qui ne renvoie pas d'emploi du temps n'est plus gardé ; la vraie erreur de lecture s'affiche sous la journée, avec le formulaire pour relier autrement ; EcoleDirecte connecté passe avant un lien iCal.
- **EcoleDirecte relié (happy_ecoledirecte).** Pour les lycées sans lien iCal élève : dans le briefing (onglet EcoleDirecte) ou Réglages › Agenda, HAPPY se connecte avec ton identifiant et ton mot de passe (envoyés seulement à EcoleDirecte, mot de passe chiffré par Windows/DPAPI), te pose une fois la question de sécurité « nouvel appareil » (c'est toi qui réponds), puis lit tes cours des 2 prochaines semaines : frise, préavis, et au lancement puis toutes les 30 min « Pour info, ton cours de … de 8h à 10h a été déplacé : maintenant … / est annulé / change de salle / a été modifié par l'école ». Chaque changement n'est annoncé qu'une fois, même après un redémarrage. Déconnexion en un clic (tout est effacé). API du site EcoleDirecte, non documentée officiellement : en cas de changement, HAPPY dit ce qui a échoué.
- **Emploi du temps de l'école relié depuis le briefing.** Tant qu'aucun lien iCal n'est relié, le briefing (et la carte) montre où le trouver dans Pronote (Vie scolaire › Emploi du temps › « Exporter l'emploi du temps au format iCal ») et un champ pour le coller : HAPPY l'enregistre comme dans Réglages › Agenda, lit les cours et réaffiche la journée avec eux. « Qu'est-ce que j'ai en janvier ? » consulte maintenant tout le mois (avant : aujourd'hui), sans frise d'une seule journée.
- **Conversation : briefing de la journée autour du noyau.** Sur un écran assez grand, demander son emploi du temps réorganise la page : le noyau se place au centre, entouré d'un anneau horaire où chaque cours est un arc (l'aiguille rouge suit l'heure du PC) ; la liste de la journée à gauche, « En ce moment / Ensuite / Fin de journée » à droite (début, fin et temps de cours pour un autre jour), les chiffres et la frise sous le noyau, la réponse de HAPPY en sous-titre. Fermer, Échap ou la question suivante referment le briefing ; une ligne « Revoir » reste dans la conversation. Écran étroit ou bas : la carte avec frise, comme avant. Nouveau fichier web/briefing.js.
- **Conversation : l'emploi du temps sur une frise.** Quand tu demandes ta journée (« c'est quoi mon emploi du temps demain ? », « qu'est-ce que j'ai jeudi ? », « mon prochain cours ? ») ou que l'IA consulte l'agenda pour un jour, la conversation affiche une carte : axe des heures, une piste pour les cours (une deuxième si deux cours se chevauchent) et une pour l'agenda perso, trait rouge « maintenant » qui avance tout seul, compteur de ce qui reste, liste lisible dessous (horaires, salle, cours annulé barré). Seulement les vraies données : cours du lien iCal et événements de l'agenda de HAPPY ; une journée vide est montrée vide, avec l'indication pour relier l'emploi du temps. Une seule carte par jour demandé dans la minute (question + outil de l'IA).
- Voix : volume remonté automatiquement (jusqu'à ×8) avant la transcription quand la voix arrive faible, par exemple par le micro intégré d'un portable.
- Voix : nouveau moteur de transcription Parakeet TDT 0.6B v3 (NVIDIA, CC-BY-4.0, via `onnx-asr`, Python 3.11+) : ≈ 5 % d'erreurs en français (FLEURS), au niveau de Whisper large-v3, bien plus rapide sur processeur, sans phrases inventées sur du silence. Choisi automatiquement s'il est installé (Paramètres › Audio › Moteur de transcription : Automatique / Parakeet / Whisper, réglage `moteur_voix`) ; Whisper prend le relais si Parakeet ne se charge pas, échoue sur une phrase, ou pour les fichiers audio compressés (webm, ogg…), et reste utilisé pour l'alignement mot à mot. Suite de tests `t_parakeet`.
- Voix : Whisper reçoit le vocabulaire de HAPPY en amorce (hologramme, mode Réalité, Docteur PC, scanner, Boost…, réglage `whisper_vocabulaire`) et une recopie de cette amorce sur du bruit est ignorée. « Lance l'hologramme » mal transcrit (« lance-moi l'eau l'eau », « l'encement du gramme », « olo gramme ») est reconnu tel quel. L'IA sait que la transcription peut déformer les mots : elle cherche la commande qui se prononce presque pareil ou demande « Tu voulais dire … ? » au lieu de dire qu'elle ne comprend pas.
- Hologramme, suivi des mains dans la page (nouveau `web/holo-suivi.js`, MediaPipe Tasks Vision 1.5.0 dans `web/vendor/mediapipe/`, licence Apache 2.0) : la page lit la webcam en HD et cherche les mains sur la carte graphique ; l'image affichée en mode Réalité et la position des mains viennent de la même image vidéo (plus de décalage). Le PC libère d'abord la webcam (fil caméra arrêté, gestes mis en pause puis relancés). Retour automatique au suivi par le PC si la page ne peut pas ouvrir la webcam ou si le suivi y descend sous 12 images/s ; `localStorage.holo_suivi = "pc"` force le suivi par le PC. Orientation du modèle d'après les points 3D en mètres de MediaPipe (aussi transmis par le suivi du PC) ; le modèle flotte au-dessus du bout des doigts. Nouvelle route `/api/holo/modele_mains`.
- Hologramme, mode Réalité : le modèle suit vraiment la main ouverte. Il grossit quand la main s'approche de la caméra, penche avec la paume et tourne quand elle pivote. Il apparaît en douceur et s'efface 0,4 s après que la main a quitté l'image, au lieu de rester figé. En Réalité, le squelette bleu n'est plus dessiné sur la vraie main (seul le curseur de pincement reste). Webcam en 1280×720 pour une image nette (mains cherchées sur une copie en 640 px : même vitesse), retour automatique en 640×480 si la webcam donne moins de 15 images/s, et en mode Économie (réglage `holo_camera_hd`).
- Docteur PC : l'état « Réparation en cours » ne reste plus affiché après la fin (états envoyés à l'interface dans l'ordre et numérotés, relecture toutes les 3 s pendant une opération). Le profil conseillé « Adapter HAPPY au PC » ne décoche plus « Adapter HAPPY automatiquement ».
- Docteur PC, barre de progression des réparations (« Opérer », « Réparer la sélection », pilote automatique) : étape en cours sur le total, nom de l'étape et durée habituelle, temps écoulé, pourcentage quand Windows le donne (DISM, SFC), attente de la fenêtre d'autorisation signalée, puis « Terminé à … en … » pendant 30 min. Le script admin écrit son avancement dans un fichier que HAPPY lit toutes les 2 s.
- Boost : HAPPY lui-même (scanner en plein écran), les composants de Windows, Discord, OBS… ne sont plus pris pour un jeu.
- Docteur PC, autonomie (nouveau module `happy_autonomie.py`, suite de tests `t_autonomie`). Règle : HAPPY ne fait seul que ce qui s'annule, vérifie, puis te le dit ; pilotes, BIOS, restauration du système et tout ce qui demande l'autorisation de Windows restent ton « oui ».
  Pilote automatique (désactivable) : au plus une fois par jour, quand le PC n'est pas utilisé depuis 5 minutes, sans plein écran et pas sur batterie faible, il analyse, fait seul les entretiens sans risque (temporaires, rapports de plantage, miniatures, caches des navigateurs, cache DNS, programmes inutiles au démarrage, profil de HAPPY), re-mesure la note, annule ce qui s'annule si elle baisse de plus de 5 points, et te propose le reste (réponds « oui »). Aussi « entretiens mon PC tout seul » et le bouton « Entretien automatique maintenant ».
  Mode Boost (à la voix « active le boost », bouton du scanner, Ctrl+K, ou tout seul quand un jeu passe au premier plan) : priorité « supérieure à la normale » pour l'appli au premier plan, priorité basse pour les programmes de fond qui prennent du processeur (jamais Windows, l'antivirus, l'anti-triche, Discord, TeamSpeak, OBS, Spotify, Steam…), mode d'alimentation performances sur secteur, et HAPPY met en pause sa veille et sa recherche de pilotes. À la fin (60 s après la fermeture du jeu, ou « arrête le boost »), chaque programme retrouve sa priorité, s'il s'agit bien du même. Il ne suspend pas Windows Update ni l'indexation (droits admin nécessaires).
- Docteur PC, après le premier essai réel : (1) le scanner lit maintenant les compteurs de Windows directement (bibliothèque PDH, noms anglais, donc aussi sur un Windows en français), sans PowerShell ni WMI : processeur par programme juste (TiWorker affichait 1982 %), carte graphique, fréquence réelle et chaleur. Un programme ne peut plus dépasser 100 %. (2) TiWorker, TrustedInstaller, msiexec, Windows Update, l'indexation et d'autres composants de Windows sont protégés, et le scanner dit ce qu'ils font (« Windows installe des mises à jour : laisse-le finir »). (3) Écrans bleus reliés aux pilotes installés par HAPPY lui-même (journal du Docteur PC, 7 jours avant le premier incident) : la piste et une réparation « Restaurer le pilote précédent » sont proposées. HAPPY ouvre le Gestionnaire de périphériques et explique où cliquer, sans retirer lui-même un pilote de stockage (le PC pourrait ne plus démarrer), ainsi que la restauration du système. (4) La chronologie ignore les mises à jour d'applis du Store et des définitions de Defender. (5) Bouton « Opérer » : point de restauration, réparation des fichiers de Windows (DISM + SFC), vérification du disque, puis test de la mémoire au redémarrage, en un seul passage par l'autorisation de Windows.
- Scanner du PC en direct (nouveau module `happy_scanner.py`, `web/scanner.js`, suite de tests `t_scanner`). Il s'ouvre depuis le widget PC de l'écran de repos, le bouton « Scanner en direct » du Docteur PC ou Ctrl+K. Le PC vu de l'intérieur, à la seconde : le processeur au centre (un segment par cœur, fréquence réelle), puis autour la carte graphique (charge et mémoire vidéo), la mémoire, le disque (débits et activité), le réseau, la batterie et la zone thermique avec le bridage du processeur. La carte graphique, la fréquence et la chaleur viennent des compteurs de Windows, lus par un seul PowerShell et seulement tant que le scanner est ouvert. Chaque jauge, courbe et point qui circule suit une vraie mesure. Une pièce visée par un diagnostic du Docteur PC pulse en rouge.
  Radar des programmes : processeur, mémoire, disque et carte graphique par appli (regroupés comme dans le Gestionnaire des tâches). Quand un ralentissement dure, le coupable est nommé en haut. « Calmer » baisse sa priorité (annulable par « Rétablir »). « Fermer » demande d'abord la fermeture normale, et ne propose « Forcer » qu'ensuite, avec un avertissement. Les composants de Windows, l'antivirus, l'anti-triche et HAPPY lui-même ne peuvent être ni fermés ni calmés.
  Démarrage : durée réelle des derniers démarrages, tendance et ce qui les ralentit, d'après le journal « Diagnostics-Performance » de Windows. Si Windows le réserve aux administrateurs, HAPPY le lit avec ton autorisation, en lecture seule.
  Banc d'essai (environ 40 s) : disque sans le cache de Windows (lecture, écriture, petites lectures), processeur sur un cœur puis tous les cœurs pendant 20 s pour voir s'il perd de la vitesse en chauffant, et débit de la mémoire. Les résultats sont comparés à ce que ce type de disque devrait faire et aux tests précédents.
- Docteur PC, diagnostic des vraies pannes (nouveau module `happy_sante.py`, nouvelle suite de tests `t_sante`). Il lit ce que Windows a noté sur 30 jours, en lecture seule et sans droits admin : écrans bleus (code d'arrêt traduit en cause probable : pilote, pilote graphique, veille, RAM, disque, matériel), arrêts brutaux sans écran bleu, erreurs matérielles (WHEA), pilote graphique qui décroche, applis qui plantent avec le module fautif (pilote graphique, overlay Discord/Steam/RivaTuner, l'appli elle-même), applis figées, services qui plantent, erreurs et santé du disque (usure et température du SSD si Windows les donne), usure réelle de la batterie et cycles, processeur bridé par la chaleur, Windows Update (dernière mise à jour, échecs, redémarrage en attente), antivirus et menaces, indice de stabilité de Windows. Chaque problème est présenté avec sa cause probable, ses preuves et un conseil, plus une chronologie. Il relie les indices : « le premier incident date du 11/12, 1 jour après l'installation du pilote X », présenté comme une piste, pas comme une certitude. Nouvelles réparations : vérifier le disque (sans redémarrer), vérifier et réparer les fichiers de Windows (DISM et SFC), tester la RAM (outil de Windows), ouvrir Windows Update ou Sécurité Windows. L'IA reçoit ces diagnostics pour répondre à « pourquoi mon PC plante ? ».
- Docteur PC, veille continue (désactivable : « Veiller sur le PC en continu »). Toutes les 10 minutes, il te prévient d'un nouvel écran bleu, d'un arrêt brutal, d'une erreur matérielle ou disque, d'une appli qui plante en boucle (avec le coupable) ou d'un antivirus coupé. Toutes les heures, il note la place libre et prévient si le disque sera plein dans moins de 14 jours au rythme actuel. Chaque alerte n'est dite qu'une fois.
- Écran de repos : bouton « Paramètres » dans la barre du bas (et dans Ctrl+K).
- Mode PC façon assistant (nouveau module `happy_poste.py`, nouvelle suite de tests `t_poste`).
  (1) Reprendre là où tu t'es arrêté : « je m'arrête » mémorise tes applis, leurs fenêtres (place, agrandie, réduite) et tes documents ouverts. HAPPY le fait aussi seul, en silence, toutes les 10 minutes. « On reprend » rouvre ce qui manque et remet chaque fenêtre à sa place. Sur l'autre PC relié, il reprend le poste le plus récent : applis rouvertes par leur nom, documents seulement s'ils existent sur ce PC. Seuls les types de documents sûrs sont rouverts, jamais un script ni un exécutable, et aucun titre de fenêtre n'est gardé.
  (2) « Préviens-moi quand… » : fin d'un téléchargement, fin d'un calcul (HAPPY suit l'appli qui travaille et attend 15 s de calme), fermeture d'une appli, arrivée ou départ d'un appareil sur le Wi-Fi (analyse réseau ouverte), ou n'importe lequel (« préviens-moi quand un appareil / un téléphone se connecte », « quand une nouvelle connexion est détectée »). Une question comme « dis-moi quand est le match » reste pour l'IA. Vérifié toutes les 3 s, prévenu sur le PC et le téléphone, une seule fois. Fonctionnent aussi « quelles surveillances en cours ? » et « annule les surveillances ».
  (3) Il remarque tout seul : une fenêtre d'erreur (« explique l'erreur » la lit avec la vision de l'écran), une appli qui ne répond plus, un PC qui rame (il nomme l'appli qui prend le processeur ou la mémoire, et remplace l'ancienne alerte sans nom), une appli qui commence une de tes routines (proposée une fois par jour). Il passe par les alertes de HAPPY (discret en jeu, muet en réunion) et ne fait rien sans toi. Désactivable avec `"poste_remarques": false`. Quatre entrées ajoutées dans Ctrl+K.
  (4) N'importe quelle formulation : les phrases courtes restent instantanées, et pour tout le reste l'IA de HAPPY a maintenant les outils du mode PC (prevenir_quand, lister_attentes, annuler_attentes, memoriser_poste, reprendre_poste, decrire_dernier_poste, expliquer_erreur_ecran). « Fais-moi signe si quelqu'un rejoint ma box », « bon je file, à demain » ou « remets tout comme hier » sont donc compris. Ces outils sont déclarés dans le registre : lecture pour lister et décrire, écriture réversible pour attendre et mémoriser, action visible pour reprendre.
- Réseau de la maison : les vraies connexions de CE PC vers un autre appareil de la maison (TV, caméra, imprimante, appli compagnon…) sont dessinées en arc doré, avec le nom de l'appli, et rappelées dans la liste (« relié à ce PC »). Elles sont lues sur ce PC, pas inventées. Le type de lien (Wi-Fi, Ethernet) donné par la Bbox s'affiche sous chaque appareil. Les connexions entre deux AUTRES appareils ne passent pas par ce PC : elles ne sont ni visibles ni dessinées.
- Réseau de la maison, encore plus précis et en direct : (1) écoute des annonces publiques que chaque appareil envoie à tout le réseau en se connectant (demande d'adresse DHCP, Bonjour). On en tire son nom et son système (Android 14, Windows, Apple…), et une analyse part 3 s après son arrivée. (2) Lecture de la liste de la Bbox par son API locale (mabbox.bytel.fr), avec le mot de passe d'administration de la box chiffré par Windows (DPAPI). Un mauvais mot de passe n'est jamais gardé. (3) Suivi en direct : toutes les 5 s, HAPPY demande à chaque appareil connu s'il est là, avec une 2e chance pour un téléphone en veille. Un départ s'affiche en 5 à 10 s, sans relancer d'analyse. Jamais de lecture du trafic des autres appareils.
- Réseau de la maison : identification poussée des appareils. Quand la box ne donne qu'un nom passe-partout (« Host-001 »), HAPPY demande son nom à l'appareil lui-même, par les protocoles qu'il utilise pour se présenter : Bonjour (iPhone, iPad, Mac : « iPhone-de-Flo »), NetBIOS (PC Windows) et UPnP (TV, box TV, consoles : nom, marque et modèle). HAPPY interroge aussi les services Bonjour (ceux d'AirDrop, AirPlay, Chromecast) : on obtient le nom choisi par la personne, comme « iPhone de Flo » ou « TV du salon ». Les noms vides comme « none » sont ignorés. Présence réelle : Windows garde en mémoire les appareils partis. HAPPY redemande donc à chacun « es-tu là ? » (ResolveIpNetEntry2), et un téléphone dont le Wi-Fi est coupé passe en « vu récemment » dès l'analyse suivante. Si Windows refuse cette vérification, HAPPY attend environ 9 s que Windows constate le départ. Pas d'écoute du trafic, chez toi seulement. Un appareil qui ne répond pas une fois garde le nom trouvé avant. Sinon il s'affiche « Téléphone ou tablette (Host-001) » avec son adresse matérielle, à comparer à celle des réglages Wi-Fi du téléphone.
- Visage à l'ouverture : le scan attend que l'écran de HAPPY soit affiché. Avant, il pouvait commencer avant, et l'on ne voyait que la lumière de la webcam, sans la consigne « tourne la tête » ni le résultat. Sur le PC du créateur, un échec (tête immobile, visage pas vu, webcam) est maintenant toujours annoncé, et « Qui suis-je ? » demande aussi de tourner la tête.
- Clé créateur : nouveau `cle_createur.bat`, à double-cliquer dans le dossier des sources. Il trouve ta clé privée ou t'aide à la copier depuis ton autre PC (ou en crée une nouvelle), signe ce PC sur le profil qui porte ton visage, puis vérifie que tout est bon. Le build prévient maintenant quand la clé privée manque sur le PC, au lieu de ne rien dire.
- Emploi du temps du lycée en ligne (Réglages › Connexions › Emploi du temps du lycée) : colle le lien iCal de Pronote, Hyperplanning, ton ENT ou Google Agenda. HAPPY le relit toutes les 20 minutes. Les cours apparaissent dans l'agenda, le brief du matin et le widget « À venir ». « qu'est-ce que j'ai maintenant ? », « c'est quoi mon prochain cours ? » et « je finis à quelle heure ? » répondent tout de suite, sans IA. HAPPY prévient avant chaque cours (10 min par défaut, avec la salle) et signale aussitôt un cours annulé ou déplacé dans les 48 h.
- L'agenda se remplit à partir des discussions : quand tu dis « j'ai un oral de PHP jeudi à 10h » ou « je dois rendre le TP pour vendredi » au détour d'une conversation, HAPPY repère le rendez-vous ou la tâche, sans IA, et te propose de l'ajouter. Il affiche une carte dans la conversation du PC et une notification à boutons sur le téléphone. Rien n'est ajouté sans ton « oui ». Un examen reçoit un rappel une heure avant. Pas de proposition pour une date passée, un doublon, ou ce que l'IA vient d'ajouter elle-même. Désactivable. Nouveau module `happy_emploi.py`, nouvelle suite de tests `t_emploi`.
- Conversation : panneaux holographiques sur les côtés de l'écran. Chaque fois que HAPPY consulte quelque chose pour te répondre (météo, agenda, tâches, recherche, mails, PC…), un panneau s'ouvre pendant qu'il travaille, puis se remplit avec le vrai résultat. Le chiffre principal est mis en avant (7 °C, 3 tâches, 14:00), avec le temps réel de la consultation. Une erreur s'affiche en rouge avec son vrai message. Les panneaux s'illuminent pendant que HAPPY parle et s'effacent à la question suivante. Rien n'est affiché sans vrai résultat. Rien non plus pour une demande venue du téléphone, une mission de fond ou un outil sensible. Masqués sur un écran de moins de 1360 px de large et sans animation si le système le demande. Nouveau fichier `web/panneaux.js`, nouvelle suite de tests `t_panneaux`.
- Plusieurs PC : deux PC reliés (Réglages › Téléphone › Plusieurs PC) partagent maintenant aussi les souvenirs (et ceux de chaque profil), la liste des profils, les tâches, l'agenda, les notes rapides et la liste de courses. Un ajout, une modification ou un effacement sur un PC se retrouve sur l'autre au prochain échange : toutes les minutes quand les deux sont allumés, et dès que l'un se rallume. Pour chaque élément, la version la plus récente gagne. Un effacement ne gagne pas sur une modification faite après lui. Les numéros de l'agenda et des souvenirs restent propres à chaque PC. L'échange passe directement de PC à PC par Tailscale, signé avec le secret du groupe, sans serveur extérieur. Réglages, clés, visages, voix et routines restent propres à chaque PC. Désactivable avec `"groupe_partage_donnees": false`. Relais OneDrive pour les PC qui ne sont pas allumés en même temps : chaque PC dépose son état chiffré (AES-256-GCM, clé tirée du secret du groupe, liée au PC qui l'a déposé) dans `OneDrive\HAPPY\liaison`, et l'autre le récupère à son rallumage. OneDrive ne voit qu'un fichier illisible, et un fichier modifié ou venant d'un autre groupe est refusé. Les deux PC doivent utiliser le même compte OneDrive. Dossier réglable avec `"groupe_relais"`, ou `"non"` pour couper le relais. Nouveau module `happy_partage.py`, nouvelle suite de tests `t_partage`.
- Un « oui » (ou « ok », « vas-y », « lance », « répare »…) dit au micro doit venir de la voix du propriétaire dès qu'une voix est enregistrée (« apprends ma voix »). Une voix inconnue, une autre personne enregistrée ou une phrase trop courte pour être reconnue sont refusées, et l'action reste en attente. Au clavier ou par les boutons de l'interface, rien ne change.
- Outils MCP risqués par défaut : les annotations envoyées par un serveur (« lecture seule », « non destructeur ») ne sont plus crues. Passent sans confirmation : les outils de lecture des sources intégrées (TechPowerUp, recherches Consensus, à leur adresse officielle) et ceux que tu as mis en confiance.
- « oui, toujours » lance l'action MCP et met l'outil en confiance. La confiance se retire outil par outil dans Réglages › Outils MCP.
- Réglages › Outils MCP : ajout d'un serveur sans écrire de JSON (modèles prêts à l'emploi, adresse, commande npx/uvx ou extrait collé), boutons Activer, Téléphone et Retirer, bandeau « Lancer / Toujours / Annuler » pour l'action en attente. L'éditeur JSON reste disponible en mode avancé.
- Nouvelle page « Outils MCP » dans le menu : une carte par serveur (état, outils, confiance en un clic, téléphone, retrait), un catalogue d'outils à ajouter en un clic, et l'action en attente avec Lancer, Toujours autoriser et Annuler. Réglages › Connexions renvoie vers cette page.
- Nouvelle suite de tests `t_securite`.
- Téléphone : HAPPY CORE, le nouveau noyau holographique orange ambré. Moteur WebGL (shaders, lueur en deux niveaux, tonalité qui garde l'orange) avec un rendu Canvas 2D de secours ; plusieurs milliers de fragments, circuits, arcs, cœur et particules animés par le GPU, environ 0,1 ms de JavaScript par image au lieu de 10 ms. Qualité adaptative (résolution puis densité) et cadence selon l'état : 30 images/s au repos, 60 quand HAPPY travaille, écoute ou parle, 12 la nuit.
- HAPPY CORE suit les vrais états de HAPPY : repos, réflexion, traitement (plan en cours, intensité selon la charge réelle du PC), écoute et parole (niveau réel du micro et de la voix en Live), erreur (plan en échec, IA non configurée, refus d'appairage) et hors ligne. L'appli publie ces états sur des canaux (`HappyCore.publier`), sans dépendre du moteur graphique. Fichiers `web/m/happy-core*.js`.
- Le quotidien sans IA (nouveau module `happy_quotidien.py`) : rappels en langage naturel (« rappelle-moi demain à 8h30 d'appeler le dentiste »), réveil (« mets une alarme à 6h45 »), rendez-vous dans l'agenda avec un préavis de 30 minutes, prochain rendez-vous, programme du jour, tâches (ajout, « j'ai fini… »), notes, calcul (« 15 fois 23 »), devises et risque de pluie. Compris et traités sur le PC en quelques millisecondes, au micro, au clavier, sur le téléphone et sur Telegram ; tout le reste passe toujours à l'IA.
- Liste de courses : « ajoute du lait à la liste de courses », « il faut acheter des pommes », « qu'est-ce que je dois acheter ? », « j'ai acheté les œufs », « vide la liste de courses ». L'IA a aussi ses outils (`liste_courses_*`, vider demande ton « oui »). Sur le téléphone, un raccourci « Courses » ouvre la liste à cocher en magasin (`/api/courses`).
- Brief du matin : chaque jour à 7 h 30, une notification sur le téléphone avec la météo, l'agenda du jour, les tâches et la liste de courses. « règle le brief du matin à 7h15 », « désactive le brief du matin ».
- Téléphone : la phrase « Transcription locale impossible » montre maintenant la vraie cause, et Whisper lit les vocaux WAV sans PyAV.
- Réveil à distance : le diagnostic du PC lit aussi la veille prolongée automatique (qui coupe la carte Wi-Fi), et la préparation la désactive sur secteur.
- Réveil à distance simplifié : seul le mode repos (écran éteint, HAPPY en ligne) se réveille depuis le téléphone, en un appui. Le bouton « Veille » du téléphone est retiré, et quand le PC ne répond pas, l'appli le dit clairement et conseille le mode repos au lieu de lancer un raccourci iPhone introuvable. Sur le PC, la section Réglages › Téléphone › Réveil à distance (dont les boutons n'étaient reliés à rien) ne garde que le mode repos et ses deux réglages, qui marchent.
- Connexion de ce PC (mesures réelles) : « comment va ma connexion ? » donne le temps de réponse d'Internet et de la box, le débit de la carte réseau et les coupures du jour ; « quelles applis utilisent Internet ? » liste les applis qui ont des connexions ouvertes (Windows ne donne pas le débit par appli).
- Reconnaissance du visage (nouveau module `happy_visage.py`) : configuration guidée comme sur un téléphone (regarde la webcam, puis tourne lentement la tête ; un cercle de graduations suit la vraie progression), proposée dans l'assistant de première installation, une fois au démarrage si aucun visage n'est configuré (« Configurer » / « Plus tard »), et dans Réglages › Profils pour chaque profil. « apprends mon visage » (ou « apprends le visage de Léa ») enregistre une empreinte de 128 nombres, pas une photo, pour le profil. À l'ouverture de HAPPY, un scan de quelques secondes reconnaît la personne devant le PC et passe sur SON profil ; un visage inconnu garde le profil en cours. « Qui suis-je ? » relance un scan, « oublie mon visage » efface l'empreinte. Moteur OpenCV avec deux modèles libres d'OpenCV Zoo (YuNet, licence MIT ; SFace, licence Apache 2.0), téléchargés une fois et vérifiés par SHA-256. Les images de la webcam sont analysées puis oubliées, jamais enregistrées ni envoyées. Écran de scan sur le PC : la vraie image de la webcam, le cadre du visage détecté et la consigne. Le téléphone ne peut pas lancer de scan. Double vérification facultative par Windows Hello (module `winrt-Windows.Security.Credentials.UI`). Nouvelle suite de tests `t_visage`. Reconnaissance plus fiable : 12 échantillons de l'inscription sont gardés en plus de la moyenne, et HAPPY ajoute chaque reconnaissance sûre (24 empreintes au plus). Il s'habitue ainsi à ta lumière, à tes lunettes et à ta coiffure, comme un téléphone. La première demi-seconde de la webcam, pendant qu'elle règle son exposition, est ignorée. Le scan dure 4 s, avec un 2e essai à l'ouverture si personne n'était devant l'écran. Seuil de ressemblance : 38 %, pour 36,3 % recommandés par OpenCV. Un refus indique la ressemblance mesurée. Si la webcam ne répond pas (touche caméra coupée, cache, accès refusé par Windows, autre appli qui l'utilise), le scan s'arrête au bout de quelques secondes avec un message qui dit quoi vérifier, après avoir essayé un 2e mode d'ouverture ; un bouton « Annuler » arrête le scan à tout moment. Corrigé : « Configurer » sur la carte de proposition restait figé sur « Ouverture de la caméra… » sans lancer le scan.
- Nouvelle suite de tests `t_quotidien`.
- Numéro de version : `9.6.0` pour les mises à jour et l'installeur ; `9.6` dans l'application.

## 9.5 · Améliorations et corrections

Depuis la 9.4 : 0 fichiers touchés (0 nouveaux, 0 retirés), environ +0 / −0 lignes de code.

- Petites corrections et ajustements.
- Numéro de version : `9.5.0` pour les mises à jour et l'installeur ; `9.5` dans l'application.

## 9.4 · Republication

- Publication technique. L'archive des sources de cette version contenait par erreur un ancien environnement Python (`.venv_ancien`) ; la liste automatique des fichiers qui en découlait a été retirée de ce journal.
- Numéro de version : `9.4.0` pour les mises à jour et l'installeur ; `9.4` dans l'application.

## 9.3 · Améliorations et corrections

Depuis la 9.2 : 0 fichiers touchés (0 nouveaux, 0 retirés), environ +0 / −0 lignes de code.

- Petites corrections et ajustements.
- Numéro de version : `9.3.0` pour les mises à jour et l'installeur ; `9.3` dans l'application.

## 9.2 · Améliorations et corrections

Depuis la 9.0 : 12 fichiers touchés (1 nouveaux, 0 retirés), environ +98 / −14 lignes de code.

- **Améliorations** :
  - **DOCTEUR PC** (`happy_docteur.py`, +41 −0)
    - nouvelles fonctions : `mesurer_happy_cpu`
  - **happy.py** (`happy.py`, +30 −6)
    - nouvelles fonctions : `est_un_ordre`
  - **Serveur local de HAPPY** (`happy_serveur.py`, +5 −2)
  - **Hologramme** (`happy_hologramme.py`, +5 −0)
  - **Noyau HAPPY en 3D** (`web/noyau3d.js`, +5 −0)
  - **Interface web** (`web/app.js`, +2 −2)
    - nouvelles fonctions : `definirReduit`
  - **Hologramme** (`web/hologramme.js`, +3 −1)
  - **Contrôle par gestes** (`happy_gestes.py`, +2 −1)
  - **Contrôle du PC** (`happy_pc.py`, +3 −0)
  - **Service worker minimal** (`web/m/sw.js`, +1 −1)
  - **Interface web** (`web/style.css`, +1 −1)
- **Tests** : 1 nouveau (`t_negation`).
- Numéro de version : `9.2.0` pour les mises à jour et l'installeur ; `9.2` dans l'application.

## 9.0 · Version stable

- **Hologramme** : les modèles 3D dont le nom contient un espace ou un accent s'ouvrent de nouveau.
- **Hologramme, voix** : « montre-moi la Terre d'hier » affiche bien l'image de la NASA.
- **Chat avec documents** : si la demande est trop grosse, les documents sont réduits et la demande est relancée.
- **Mot de réveil « Happy »** : entendu en deux morceaux (« hap py »), il ne laisse plus « py » au début de ta demande ; « Happy, mets de la musique » n'est plus pris pour un écho juste après que HAPPY a dit son nom.
- **Missions** : sans Cohere, la mission part avec le routage habituel au lieu d'être refusée.
- **Phrases ordinaires** : « c'est urgent », « ici il fait froid » ne répondent plus « Je ne connais pas ce profil ».
- **Heure, date, volume** : « à quelle heure ouvre la pharmacie », « quel jour tombe Noël » ou « la hausse du volume des ventes » vont à l'IA au lieu de déclencher une commande.
- **Questions « comment… »** : elles ne verrouillent plus le PC, ne font plus de capture et ne changent plus les alertes.
- **Extinction** : le « oui » ne vaut que pour la réponse qui suit la question de confirmation.
- Numéro de version : `9.0.0` pour les mises à jour et l'installeur ; `9.0` dans l'application.

## 8.11 · Mises à jour et améliorations

- Mises à jour et améliorations de HAPPY.
- Numéro de version : `8.11.0` pour les mises à jour et l'installeur ; `8.11` dans l'application.

## 8.10 · Cohere pour les missions avec outils

- **Missions** : Cohere est sélectionné automatiquement pour piloter les recherches et les appels d'outils lorsqu'il est connecté et disponible. Ces appels n'utilisent ainsi pas le quota Groq. Si Cohere n'est pas disponible, HAPPY conserve son routage habituel.
- Numéro de version : `8.10.0` pour les mises à jour et l'installeur ; `8.10` dans l'application.

# HAPPY 8.9 : liste des changements

## 8.9 · Recherche scientifique et connexions MCP

- **Missions** : recherche scientifique avec Consensus ; les liens d'articles renvoyés sont conservés comme sources du rapport.
- **Sécurité MCP** : les missions ne reçoivent que les outils explicitement marqués en lecture seule, avec une liste dédiée aux recherches et lectures Consensus. Les actions d'écriture restent hors des missions.
- **Réglages › Connexions › Outils MCP** : exemples de configuration Consensus et Zapier, avec rappel que l'URL de connexion Zapier est un secret local et que les appels peuvent consommer le forfait Zapier.
- Numéro de version : `8.9.0` pour les mises à jour et l'installeur ; `8.9` dans l'application.

## 8.8 · Améliorations et corrections

Depuis la 8.7 : 8 fichiers touchés (0 nouveaux, 0 retirés), environ +438 / −146 lignes de code.

- **Améliorations** :
  - **Page mobile** (`web/m/m.js`, +192 −116)
    - nouvelles fonctions : `pcRepond`, `majSelecteurVersion`, `libererModele`, `reglerMateriaux`, `centrerModeleCharge`, `choisirVersion`, `emissifs`, `preparerFeu` …
  - **Hologramme** (`web/hologramme.js`, +199 −26)
    - nouvelles fonctions : `eclater`, `positionnerPieceEclatee`, `preparerPivotsMobiles`, `ancreAnatomique`, `majEtagere`, `debuterGlisserPiece`, `deplacerPieceGlissee`, `restaurerPieces` …
  - **HAPPY mobile — même langage visuel que l'interface du PC** (`web/m/m.css`, +30 −1)
  - **hologramme.html** (`web/hologramme.html`, +9 −1)
    - textes et boutons ajoutés : « PIÈCE ISOLÉE », « RETIRER CETTE PIÈCE », « TOUT RÉTABLIR »
  - **index.html** (`web/m/index.html`, +5 −0)
    - textes et boutons ajoutés : « MARK II », « MARK VII »
  - **Service worker minimal** (`web/m/sw.js`, +2 −2)
  - **Accès depuis le téléphone** (`happy_mobile.py`, +1 −0)
- Numéro de version : `8.8.0` pour les mises à jour et l'installeur ; `8.8` dans l'application.

## 8.7 · Écran du PC en direct sur le téléphone

Depuis la 8.6 : 199 fichiers touchés (2 nouveaux, 189 retirés), environ +222 / −36 lignes de code.

- **Nouveau : Écran du PC en direct sur le téléphone** : Le PC envoie les images à la suite dans UNE seule réponse HTTP (au lieu d'une requête par image). (`happy_direct.py`)
- **Nouveau : Écran d'ouverture** : Écran d'ouverture : applique le style choisi (Réglages › Écran d'ouverture) avant le premier affichage (`web/m/demarrage.js`)
- **Améliorations** :
  - **Page mobile** (`web/m/m.js`, +105 −14)
    - nouvelles fonctions : `arreterDirect`, `lancerDirect`, `initDirect`, `cadrer`
  - **Interface téléphone façon JARVIS** (`web/m/m-jarvis.css`, +55 −15)
    - demarrage-happy.fini { opacity: 0; visibility: hidden; pointer-events: none; transform: scale(1.12); }
    - demarrage-happy .graduations { stroke-width: 3; stroke-dasharray: 1.5 8; opacity: .4; transform-origin: 100px 100px; animation: tourne 20s linear infinite; }
    - demarrage-happy .bobine { fill: #0b2230; stroke: #2c5f78; stroke-width: 1.2; animation: bobine .3s calc(.4s + var(--i) * .13s) ease-out forwards; }
  - **Accès depuis le téléphone** (`happy_mobile.py`, +36 −1)
    - nouvelles fonctions : `direct`
  - **index.html** (`web/m/index.html`, +19 −4)
    - textes et boutons ajoutés : « MODÈLE 3DVoir l’armure en entier et la faire tourner », « 🔴 En direct », « Écran d'ouverture », « StyleRéacteurHUD façon filmVisièreAnneaux (en plus beau) », « ▶ Voir l'animation »
  - **HAPPY mobile — même langage visuel que l'interface du PC** (`web/m/m.css`, +5 −0)
  - **Service worker minimal** (`web/m/sw.js`, +2 −2)
- **Dépendances** (`requirements-options.txt`) : `dxcam`, `mss`.
- **Retiré** : `HAPPY/Lancer_HAPPY_Web.pyw`, `HAPPY/changer_version.py`, `HAPPY/happy.py`, `HAPPY/happy_accueil.py`, `HAPPY/happy_agent.py`, `HAPPY/happy_allumage.py`, `HAPPY/happy_applis.py`, `HAPPY/happy_archives.py`, `HAPPY/happy_auto.py`, `HAPPY/happy_bilan.py`.
- Numéro de version : `8.7.0` pour les mises à jour et l'installeur ; `8.7` dans l'application.

## 8.6 · happy.py

Depuis la 8.5 : 193 fichiers touchés (189 nouveaux, 0 retirés), environ +102 / −13 lignes de code.

- **Nouveau : happy.py** : happy.py (`HAPPY/happy.py`)
- **Nouveau : Interface web** : Interface web. Le « cerveau » est en Python (happy_serveur.py) (`HAPPY/web/app.js`)
- **Nouveau : happy_gui.py** : happy_gui.py (`HAPPY/happy_gui.py`)
- **Nouveau : Serveur local de HAPPY** : Ce module fait tourner le « cerveau » (happy.py et ses modules) SANS aucune interface Qt, et l'expose à une interface web par un petit serveur HTTP local : (`HAPPY/happy_serveur.py`)
- **Nouveau : Page mobile** : Page mobile. Parle au serveur « téléphone » du PC (voir happy_mobile.py) (`HAPPY/web/m/m.js`)
- **Nouveau : Hologramme** : Hologramme : atelier (table holographique + modèles 3D), globe satellite, fenêtres flottantes, caméras (`HAPPY/hologramme.js`)
- **Nouveau : Hologramme** : Hologramme : atelier (table holographique + modèles 3D), globe satellite, fenêtres flottantes, caméras (`HAPPY/web/hologramme.js`)
- **Nouveau : Barre latérale et pages "assistant de codage"** : Trois briques d'interface, toutes dans la même direction artistique que la console (voir happy_theme.py) : (`HAPPY/happy_pages.py`)
- **Nouveau : DOCTEUR PC** : « Happy, analyse mon PC » / page Docteur PC : (`HAPPY/happy_docteur.py`)
- **Nouveau : Accès depuis le téléphone** : Un second petit serveur HTTP, SÉPARÉ de celui de l'interface du PC, qui ne sert que la page mobile (dossier web/m/) et quelques routes /api/* : (`HAPPY/happy_mobile.py`)
- **Nouveaux fichiers** : `HAPPY/web/code.css`, `HAPPY/web/hologramme.html`, `HAPPY/web/hud.html`, `HAPPY/web/index.html`, `HAPPY/web/interface.css`, `HAPPY/web/m/index.html`, `HAPPY/web/m/m-futur.css`, `HAPPY/web/m/m-jarvis.css`, `HAPPY/web/m/m.css`, `HAPPY/web/style.css`
- **Améliorations** :
  - **Page mobile** (`web/m/m.js`, +95 −10)
    - nouvelles fonctions : `dessiner`, `appliquerZoom`, `distanceDoigts`
  - **Accès depuis le téléphone** (`happy_mobile.py`, +4 −0)
  - **HAPPY mobile — même langage visuel que l'interface du PC** (`web/m/m.css`, +2 −2)
  - **Service worker minimal** (`web/m/sw.js`, +1 −1)
- Numéro de version : `8.6.0` pour les mises à jour et l'installeur ; `8.6` dans l'application.

## Armurerie du téléphone · modèle Mark VII

- Remplacement de la silhouette bleue par le vrai modèle 3D Mark VII `IronMan-Reshade-opt.glb`, affiché dans le cockpit de l’armurerie.
- Cadrage fixe rapproché sur la tête et le torse, sans rotation automatique.
- Ajout des routes statiques nécessaires au téléphone pour charger Three.js, le chargeur GLTF, ses utilitaires et le modèle Mark VII.

## Correctif · modèles 3D de l’installateur

- Le script de construction cherchait les anciens noms `IronMan-MarkII-50.glb` et `IronMan-Reshade.glb`, absents de l’archive. Il vérifie et embarque maintenant les fichiers optimisés réellement présents.
- L’hologramme utilise les mêmes noms de fichiers que le paquet livré.

## Correctif · pièces éclatables du Mark II

- Le GLB Mark II conserve maintenant ses 50 maillages séparés après optimisation, au lieu de les fusionner en un seul. Les textures PBR restent compressées en WebP ; les 142 619 triangles et la vue éclatée sont préservés.

## 8.3 · Armurerie sur le téléphone

- **Appli téléphone** (`web/m/index.html`, `web/m/m.css`, `web/m/m.js`) : ajout d’une scène cinématique de déverrouillage d’armure HAPPY et d’un cockpit mobile.
- Le cockpit réutilise les commandes sécurisées existantes pour l’audio du PC et le protocole de sécurité. Le verrouillage Windows reste soumis à confirmation.
- Cache mobile renouvelé pour distribuer la nouvelle interface (`web/m/sw.js`).

## 8.3 · Améliorations et corrections

Depuis la 8.2 : 5 fichiers touchés (0 nouveaux, 0 retirés), environ +148 / −390 lignes de code.

- **Améliorations** :
  - **Hologramme** (`web/hologramme.js`, +145 −387)
    - nouvelles fonctions : `preparerPiecesArmure`, `tournerObjetManuellement`
  - **hologramme.html** (`web/hologramme.html`, +3 −3)
- Numéro de version : `8.3.0` pour les mises à jour et l'installeur ; `8.3` dans l'application.

## 8.2 · Améliorations et corrections

Correctif de l’hologramme ajouté après la mise à jour 8.2.

- **Hologramme** (`web/hologramme.js`)
- **Mark II** charge maintenant son propre fichier `IronMan-MarkII-50.glb`, converti depuis le `Iron-Man+Reshade.blend` fourni par l’utilisateur. Le traitement gris de la matière est conservé, les textures PBR sont intégrées et les 50 sous-ensembles restent éclatables (142 619 triangles).
- Correction du mauvais routage : Mark II ne pointe plus vers `IronMan-Reshade.glb`. L’entrée Mark VII n’est pas modifiée. Les étiquettes restent regroupées par zone pour garder l’écran lisible.
- Le nom interne de la scène Blender contient « mark 7 », mais l’entrée Mark II suit le modèle argenté que l’utilisateur a désigné ; le nom interne ne sert plus à classer cette sélection.
- Attribution des modèles et provenance documentées dans `LICENCES_TIERCES.md`.
- Numéro de version : `8.2.0` pour les mises à jour et l’installeur ; `8.2` dans l’application.

## 8.1 · Améliorations et corrections

Depuis la 8.0 : 2 fichiers touchés (0 nouveaux, 0 retirés), environ +86 / −2 lignes de code.

- **Améliorations** :
  - **Hologramme** (`web/hologramme.js`, +86 −2)
    - nouvelles fonctions : `preparerPiecesMarkII`
- Numéro de version : `8.1.0` pour les mises à jour et l'installeur ; `8.1` dans l'application.

## 8.0 · Hologramme

Depuis la 7.8 : 12 fichiers touchés (1 nouveaux, 0 retirés), environ +811 / −49 lignes de code.

- **Nouveau : Hologramme** : Hologramme : atelier (table holographique + modèles 3D), globe satellite, fenêtres flottantes, caméras (`hologramme.js`)
- **Améliorations** :
  - **Hologramme** (`web/hologramme.js`, +683 −33)
    - nouvelles fonctions : `libererObjet`, `rangerObjet`, `preparerVueEclatee`, `materiauxOriginaux`, `reelDe`, `habiller`, `creerEnv`, `appliquerRendu` …
  - **L'IA maison** (`happy_modele.py`, +37 −1)
    - nouvelles fonctions : `avancement_carnet`
  - **hologramme.html** (`web/hologramme.html`, +25 −2)
    - textes et boutons ajoutés : « Vue : Atelier »
    - fils polyline { fill: none; stroke: rgba(255, 194, 71, .85); stroke-width: 1.2; filter: drop-shadow(0 0 3px rgba(255, 194, 71, .7)); }
  - **happy.py** (`happy.py`, +14 −5)
  - **Accès depuis le téléphone** (`happy_mobile.py`, +13 −6)
  - **Interface téléphone façon JARVIS** (`web/m/m-jarvis.css`, +18 −0)
  - **Page mobile** (`web/m/m.js`, +7 −1)
    - nouvelles fonctions : `fermerDemarrage`
  - **Hologramme** (`happy_hologramme.py`, +6 −1)
  - **Serveur local de HAPPY** (`happy_serveur.py`, +4 −0)
  - **index.html** (`web/m/index.html`, +4 −0)
- Numéro de version : `8.0.0` pour les mises à jour et l'installeur ; `8.0` dans l'application.

## 7.8 · Améliorations et corrections

Depuis la 7.7 : 4 fichiers touchés (0 nouveaux, 0 retirés), environ +325 / −17 lignes de code.

- **Améliorations** :
  - **Page mobile** (`web/m/m.js`, +138 −0)
    - nouvelles fonctions : `noyauDuPC`, `suivreMiseAJour`, `majReacteur`, `maintenir`, `placerCurseur`, `activerHud`, `initStyle`, `initReacteur`
  - **Interface téléphone façon JARVIS** (`web/m/m-jarvis.css`, +84 −1)
  - **index.html** (`web/m/index.html`, +46 −14)
    - textes et boutons ajoutés : « Contrôle », « Révision », « Minuteurs », « 💻Applis », « ⏻Énergie », « 🖥️Écran »
  - **Accès depuis le téléphone** (`happy_mobile.py`, +57 −2)
    - nouvelles fonctions : `commande_pc`
- Numéro de version : `7.8.0` pour les mises à jour et l'installeur ; `7.8` dans l'application.

## 7.7 · Noyau HAPPY en 3D

Depuis la 7.6 : 15 fichiers touchés (2 nouveaux, 0 retirés), environ +267 / −373 lignes de code.

- **Nouveau : Noyau HAPPY en 3D** : Noyau HAPPY en 3D : coque de filaments dorés, arcs orbitaux et cœur incandescent (`web/noyau3d.js`)
- **Nouveau : Relais de connexion telegram** : Rôle : permettre à n'importe qui de connecter Telegram à HAPPY en un clic, sans copier de clé. (`relais_happy.py`)
- **Améliorations** :
  - **Point d'entrée conservé pour l'application** (`web/demarrage.js`, +2 −305)
  - **Interface web** (`web/app.js`, +50 −31)
  - **LE style de l'interface** (`web/interface.css`, +80 −0)
  - **index.html** (`web/index.html`, +35 −22)
    - textes et boutons ajoutés : « Discord et Instagram », « HAPPY écrit tes messages, mais ne publie jamais sans ton accord : il te montre le texte et », « Discord », « Comment connecter Discord ? (environ 5 minutes) », « Connecter », « Salon où HAPPY écrit »
  - **TELEGRAM** (`happy_telegram.py`, +54 −0)
    - nouvelles fonctions : `auto_dispo`, `auto_demarrer`
    - CONNEXION AUTOMATIQUE (bots gérés, Bot API 9.6)
  - **Palettes de couleurs** (`web/palette.js`, +9 −9)
  - **Interface web** (`web/style.css`, +17 −0)
    - demarrage::after { content: ""; position: absolute; z-index: 1; pointer-events: none; left: 5.5%; right: 5.5%; top: 50%; height: 1px;
  - **Serveur local de HAPPY** (`happy_serveur.py`, +10 −2)
  - **Diagnostic de santé et rapport à envoyer en cas de souci** (`happy_diagnostic.py`, +7 −1)
  - **happy.py** (`happy.py`, +3 −3)
- **Dépendances** (`requirements-options.txt`) : `piper-tts==1.9.0`.
- Numéro de version : `7.7.0` pour les mises à jour et l'installeur ; `7.7` dans l'application.

## 7.6
- Écran de démarrage : ne reste plus bloqué à 0 %.
- Mes IA : liste défilante avec barre sur le côté.
- Recherche web : connexion automatique de Tavily.
- Google : un seul bouton quand l'accès est fourni avec HAPPY.

## 7.5 · Une nouvelle étape pour HAPPY

- HAPPY reprend son évolution après la version 7.0 : cette version rend visibles et cohérentes les fonctions développées depuis, au lieu de présenter le projet comme terminé.
- **Passerelle IA multi-fournisseurs** : bascule automatique entre les fournisseurs configurés en cas de quota, de clé invalide ou de panne ; reprise automatique des services disponibles. Groq et Ollama restent intégrés au parcours de secours.
- **Plus de choix de fournisseurs** : Gemini, Mistral, OpenRouter, Cerebras et d'autres services compatibles sont configurables dans la page Mes IA. Les clés de la passerelle sont rangées dans le coffre du système et le journal des bascules ne contient pas les clés.
- **Améliorations reprises dans cette version** : indicateur de l'IA réellement active, affichage UTF-8 corrigé pour les flux, commandes Mute / Micro / Stop réparées et améliorations de l'atelier de code.
- Numéro de version unifié : `7.5.0` pour les mises à jour et l'installeur ; `7.5` dans l'application.

## 7.2 · Davantage de fournisseurs pour la passerelle

- Ajout de plusieurs fournisseurs compatibles à la passerelle, avec leurs réglages propres et sélection automatique des modèles disponibles.

## 7.1 · Passerelle IA multi-fournisseurs

- Connexion de plusieurs services IA et bascule automatique vers le suivant lorsque le service actif atteint une limite ou rencontre une panne.
- Pause temporaire des services saturés, reprise automatique, et message explicite lorsque tous les services sont indisponibles.
- Page Mes IA, étapes de connexion au démarrage, indicateur de l'IA active et journal des bascules.
- Protection des clés dans le coffre Windows (DPAPI), ou dans le trousseau du système lorsqu'il est disponible.

---

## Retours des testeurs : « IA active : Groq » alors que Gemini est choisi

- **Corrigé** : quand une clé Groq existait, l'en-tête affichait toujours « IA active : Groq » et le bas du menu le modèle de Groq, même si Gemini (ou Mistral…) était l'IA principale et répondait réellement. L'en-tête suit maintenant le choix fait dans Réglages ; si ce service est en pause, il retombe sur Groq avec la pastille orange. Le bas du menu affiche aussi l'IA qui répond. Nouvelle suite de tests `t_indicateur_ia`.

## Retours des testeurs : accents abîmés avec Gemini

- **Corrigé** : avec Gemini (et Cerebras, Mistral, OpenRouter), les réponses affichaient « prÃ©sente », « Â« » au lieu de « présente », « « ». Le flux de ces services était lu en latin-1 faute de charset annoncé ; il est maintenant lu en UTF-8 (Groq n'était pas touché). Même correction pour les serveurs MCP. Nouvelle suite de tests `t_flux_utf8`.

## Retours des testeurs : boutons Mute, Micro et Stop

- **Bouton Mute** (🔇, barre du bas et mode vocal) : coupe la voix de HAPPY. Il répond par écrit, ne prononce plus rien (réponses, alertes, lecture en flux) et la voix en cours s'arrête. Le micro n'est pas touché : tu peux continuer à lui parler. Un second clic rétablit la voix.
- **Bouton Micro** (🎙) : coupe le micro pour de bon. Avant, seule la « Veille » existait (HAPPY attend le mot de réveil, donc le micro reste ouvert). Micro coupé : plus de mot de réveil, plus de conversation à la voix, plus de « stop » vocal, et le micro est libéré. Les boutons Parler, Veille et Vocal expliquent pourquoi ils ne démarrent pas. HAPPY répond toujours aux messages écrits. Un second clic rend le micro, et la veille repart toute seule si elle tournait avant.
- **Bouton Stop** (■ ; Échap pendant une réponse) : arrête ce que HAPPY est en train de faire : voix coupée, écoute et conversation en cours abandonnées, plan en plusieurs étapes arrêté, réponse en cours de calcul affichée mais plus lue. HAPPY reste ouvert ; le micro, la veille et le mute gardent leur état.
- **Corrigé** : l'ancien bouton « Couper la voix » et la touche Échap appelaient une adresse (`/api/annuler`) que le serveur ne connaissait pas : ils ne faisaient rien. Le bouton « Veille » du mode vocal n'était relié à rien non plus. Les deux marchent maintenant.
- Nouvelle suite de tests `t_muet_stop`.

## 7.0 · Version stable

- Téléphone : à l'ouverture du clavier (iPhone), la barre de saisie ne saute plus en haut de l'écran avec du vide dessous. L'appli se cale sur la zone réellement visible (service worker happy-m-19).

- Console web, Docteur PC : plus de clignotement. La grille, le résultat, le journal, la jauge et l'état ne sont reconstruits que si leurs données changent (avant, chaque message du serveur les recréait et relançait les animations).

- Console web : le noyau reste affiché quand les « effets réduits » sont activés (il était simplement plus dessiné, le panneau NOYAU restait vide) ; il est alors rafraîchi 4 fois par seconde.

- **Réglages › Téléphone (PC) réparé** : le bouton d'étape (« Installer Tailscale », « Me connecter », « Activer l'accès sécurisé », « Connecter un téléphone ») ne faisait rien, donc aucun code d'appairage ni QR code n'apparaissait, et le bouton « Activé » pouvait couper l'accès au lieu de l'activer. L'écran envoyait des noms d'actions (`suite`, `desactiver`, `couper_acces`, `activer` sans valeur) que le serveur ne reconnaissait pas ; le serveur les accepte maintenant et l'écran envoie des valeurs explicites.

- **Téléphone : interface façon JARVIS (MCU)** : noyau doré géant au centre de l'accueil (sphère de circuits, comète d'énergie, anneau, arcs extérieurs, réticule qui tourne) avec les lectures CPU, énergie, mémoire et disque aux quatre coins ; panneaux aux coins coupés avec équerres dorées ; raccourcis en grille ; dock plat avec bouton « réacteur » ; discussion et réglages en HUD. Les 4 états (veille, écoute, parole, réflexion) pilotent toujours la couleur, la vitesse et l'intensité du noyau, la voix réelle le fait respirer, et les couleurs suivent le thème du PC (clair et sombre). Rien ne change dans le fonctionnement : même page, mêmes boutons. Nouveau fichier `web/m/m-jarvis.css`.

HAPPY est terminé : la 7.0 rassemble tout ce qui a été construit depuis la 1.0. À partir d'ici, **plus de nouvelles fonctions, seulement des corrections**. Le numéro reste « 7.0 » ; chaque correctif est proposé automatiquement aux installations existantes.

- **Vérifiée sur un vrai PC Windows** avant d'être figée :
  - mise à jour par-dessus une ancienne version, migration des données JARVIS vers HAPPY, démarrage automatique ;
  - interface (mode clair, thèmes), Docteur PC avec une vraie installation de pilote ;
  - blocage des actions MCP ;
  - vidéos explicatives, hologramme (cartes NASA), téléphone.
- **Ce que contient la 7.0**, depuis les 6.x :
  - une interface unique (densité HUD, verre dépoli, lueurs J.A.R.V.I.S., conversation façon ChatGPT) ;
  - un Docteur PC qui trouve, vérifie et installe les pilotes après ton « oui » ;
  - des actions MCP bridées par le code ;
  - HAPPY ne se répond plus à lui-même ;
  - des vidéos explicatives animées, l'hologramme avec images NASA.
- README, captures d'écran (données fictives) et fiche portfolio mis à jour. 52 suites de tests.

### Corrections après la sortie : des applis plus grosses, pour moins de jetons

- **Le frein** : Groq gratuit limite une demande à environ 8 000 jetons, consigne et réponse comprises.
  - La création réservait déjà 8 000 jetons de réponse, en plus de la consigne : elle dépassait la limite.
  - Une modification renvoyait l'appli entière et la faisait réécrire : impossible au-delà d'une petite appli.
- **Modifications par morceaux** : le modèle ne renvoie plus que les passages à changer (blocs AVANT / APRÈS), et HAPPY les applique.
  - Un passage introuvable ou ambigu n'est jamais appliqué au hasard : HAPPY redemande.
  - En dernier recours seulement, l'appli est réécrite en entier.
- **Moteurs de code (facultatifs)**, dans la page Applis › Moteurs de code : **Mistral Codestral** et **OpenRouter** (modèles gratuits « :free », choisis automatiquement).
  - Essayés avant Groq. Si une réponse est coupée, le moteur continue tout seul.
  - Chaque clé est testée avant d'être gardée, et n'est jamais renvoyée à l'interface.
- **Groq dans sa limite** : HAPPY calcule ce qui tient dans une demande. Si l'appli est trop grosse, il le dit clairement et propose d'ajouter un moteur de code, au lieu d'échouer.
- **Code plus compact** (sans commentaires, CSS factorisé) : plus de fonctions pour la même place.
- Les contrôles de sécurité (aucun réseau, aucune ressource externe) s'appliquent quel que soit le moteur. Nouveau test `t_applis_moteurs`.
- **Bug corrigé, identifiants en double** : deux règles de vigie, deux consignes ou deux compétences créées dans la même milliseconde recevaient le même identifiant. L'alerte de l'une pouvait alors partir au nom de l'autre, et en supprimer une pouvait toucher l'autre. Les identifiants sont maintenant garantis uniques, au même format, donc ceux déjà enregistrés restent valables.

### Corrections après la sortie : des applis en 3D, et des moteurs qui disent pourquoi ils échouent

- **3D dans les applis** : three.js, déjà embarqué par HAPPY pour l'hologramme, est fourni aux applis qui en ont besoin.
  - Il est ajouté à la page **en local**, sans aucun accès réseau, et la politique de sécurité des applis reste inchangée.
  - L'IA sait qu'elle peut l'utiliser : une simulation 3D affiche maintenant un vrai objet, au lieu d'une simple lueur.
- **Moteurs de code transparents** : si Codestral ou OpenRouter échouent, HAPPY dit pourquoi, dans le message et dans la page Applis. Les cas reconnus :
  - clé refusée ;
  - réglage de confidentialité d'OpenRouter qui bloque les modèles gratuits ;
  - quota gratuit atteint ;
  - modèle retiré ;
  - réponse trop longue.
- **Une appli qui plante le dit** : une erreur dans une appli (écran vide) s'affiche au-dessus d'elle, avec un bouton **Réparer** qui demande la correction à l'IA. Avant, l'erreur restait cachée dans l'appli isolée.
- **Objet 3D bien cadré** : l'IA doit calculer la taille de l'objet et placer la caméra pour qu'il remplisse environ 70 % de la vue, au lieu d'une figurine minuscule au centre.
- **OpenRouter plus robuste** : si un modèle gratuit refuse, HAPPY en essaie un autre (3 au plus) et retient celui qui marche. Si la réponse demandée est trop longue pour un modèle, il la raccourcit.

### Corrections après la sortie : écrire sur le téléphone devient agréable

- **Plus de zoom quand tu écris** : sur iPhone, Safari zoome sur tout champ dont le texte fait moins de 16 px, et l'appli était en 15 px. Tous les champs passent à 16 px.
- **Saisie façon messagerie** :
  - le champ grandit avec ton texte, jusqu'à 3 lignes environ ;
  - le trombone est dans le champ ;
  - un seul bouton rond à droite : micro quand le champ est vide, envoyer dès que tu écris. Avant, quatre boutons carrés écrasaient le champ sur un téléphone étroit ;
  - Entrée envoie sur ordinateur et va à la ligne sur téléphone.
- **La barre reste au-dessus du clavier** quand il s'ouvre, et la conversation descend au dernier message.
- **Bulles plus lisibles**, comme sur le PC : les réponses de HAPPY en texte libre, les tiennes dans une bulle arrondie.
- La copie gardée en cache par l'appli est renouvelée (`happy-m-14`) : le téléphone prend la nouvelle version dès qu'il joint le PC.

### Corrections après la sortie : une vraie appli de téléphone, en avance sur son temps

- **Nouveau design de l'appli téléphone**, pensé pour le pouce et non copié du PC. Rien de ce qui marchait n'est retiré : appairage, notifications, Siri, télécommande, révision, conversation vocale.
- **Accueil** :
  - la sphère de particules de HAPPY avec ses anneaux en orbite ;
  - l'heure, et une salutation selon le moment de la journée ;
  - des raccourcis (« Ma journée », « Réviser », « Minuteur », « Mon PC ») ;
  - des tuiles en verre : prochain rendez-vous avec compte à rebours, cartes à réviser, processeur du PC en jauge circulaire ;
  - une pastille quand un plan attend ta validation.
- **Îlot vivant** en haut de l'écran, à la manière de la Dynamic Island : l'état de HAPPY (en ligne, à l'écoute, réfléchit, parle, PC injoignable), avec une onde animée.
- **Dock flottant en verre** : Accueil, Discuter, Mon PC, Réglages. Au centre, un bouton voix lumineux qui lance la conversation vocale, ou la dictée si elle n'est pas disponible. Le dock et l'îlot s'effacent quand le clavier est ouvert.
- **Style** :
  - verre dépoli avec bordures irisées qui tournent, sur fond d'aurore cyan et violette ;
  - grands titres fins, étiquettes en police machine ;
  - interrupteurs façon iPhone ;
  - mots importants des réponses en dégradé lumineux.
  Les couleurs suivent toujours le thème du PC, mode clair compris. Les animations se coupent si le téléphone demande moins de mouvement.
- **Bug évité** : en touchant « Envoyer », le dock réapparaissait sous le doigt et le toucher était raté. Il revient maintenant juste après.
- **Bug corrigé, identifiants en double** (suite) : deux paquets de révision créés dans la même milliseconde avaient le même identifiant, et une session mélangeait leurs cartes. Même correction pour les plans de l'agent.
- Le PC envoie la date exacte des rendez-vous au téléphone, pour le compte à rebours.
- **iPhone : écran qui clignotait ou se figeait**, par exemple en ouvrant le guide du raccourci Siri. Le flou d'arrière-plan et les bordures animées sur les grandes cartes saturaient la puce graphique.
  - Le flou et l'animation restent seulement sur les petits éléments : dock, îlot, tuiles, champ de saisie.
  - Les grandes cartes gardent leur bordure irisée, immobile, sur un verre légèrement opaque.
  - Le fond d'aurore n'utilise plus de filtre de flou.
  - Mesuré sur la page Réglages, guide ouvert : calcul divisé par 2 en défilant, et 1 seul élément flouté au lieu de 6.

### Corrections après la sortie : une version neutre, sans marques déposées

- Les noms appartenant à Marvel / Disney sont retirés de ce qui se voit et de ce que l'IA reçoit. HAPPY peut ainsi être montré, publié ou cédé sans risque juridique.
  - Thèmes : « Cyan Stark » devient « Cyan Arc », « Mark III » devient « Rouge Forge », « Vert Friday » devient « Vert Néon ».
  - L'IA entraînée sur ton PC s'appelle désormais **l'IA maison**.
  - La personnalité est décrite comme un « majordome numérique britannique ».
  - L'humour « très sarcastique » est celui d'un « génie un peu arrogant ».
- **Le caractère ne change pas** : flegme, politesse britannique, humour pince-sans-rire. Les couleurs et le style non plus.
- **Rien ne casse** : les identifiants internes ne bougent pas, donc tes réglages et ton thème actuel restent valables. Tu peux toujours donner à ton assistant le nom que tu veux.

## 6.15.1 · Téléphone : la vieille page KAIRO est effacée

- L'appli du téléphone gardait en cache une copie des pages datant de KAIRO. Le nom du cache n'avait pas changé depuis la 6.2.
- Quand le téléphone ne joignait pas le PC à temps, c'est cette vieille copie qui s'affichait.
- Le cache porte maintenant un nouveau nom (`happy-m-13`) : l'ancienne copie est supprimée dès que le téléphone rejoint le PC une fois.

## 6.15 · HAPPY ne se répond plus à lui-même

- **Le bug** : HAPPY reprenait au micro sa propre voix sortant des enceintes, et se répondait.
- **Les causes** :
  - la suite de conversation se remettait à écouter 0,35 s après la fin de la phrase, sans vérifier si ce qu'elle entendait était sa propre voix ;
  - la veille, elle, se réveillait sur le mot « Happy » quand HAPPY le prononçait lui-même ;
  - la lecture en flux (la plupart des réponses) ne notait même pas ses mots, donc le filtre d'écho ne les connaissait pas.
- **La correction** :
  - HAPPY sait désormais exactement quand il parle, lecture en flux comprise, plus une marge d'écho de 0,8 s ;
  - la veille (en ligne et locale) ignore tout ce qui est capté pendant qu'il parle ;
  - la suite de conversation attend la vraie fin de sa voix ;
  - une phrase captée pendant qu'il parlait et faite surtout de ses propres mots est écartée. Ta vraie réponse, même rapide, passe.
- Nouveau test `t_echo` (micro et voix simulés).

## 6.14 · Les actions MCP sensibles attendent ton « oui », imposé par le code

- **Avant**, un outil MCP qui supprime ou modifie n'était protégé que par une phrase dans sa description (« demande confirmation avant »). L'IA pouvait l'ignorer.
- **Maintenant**, c'est le code qui bloque :
  - quand l'IA appelle un outil qui peut modifier ou détruire, HAPPY ne l'exécute **pas** : il le met en attente et l'IA doit te décrire l'action exacte ;
  - seul **ton « oui »**, dans un message suivant, la lance. « Non » l'annule, et l'attente expire après 10 minutes ;
  - l'IA n'a aucun outil pour confirmer à ta place.
- **Quels outils** : comme le veut la spécification MCP, un outil qui ne se déclare pas « lecture seule » ou « non destructeur » est traité comme sensible. Pour un outil que tu juges sûr, ajoute son nom dans la nouvelle clé `"confiance": [...]` du serveur (Réglages › MCP). Ce fichier ne se modifie que par toi.
- Test `t_mcp` étendu : attente, « oui » ignoré dans le même message, « non », expiration, absence d'outil de confirmation.

## 6.13 · Le Docteur PC cherche et prépare les pilotes tout seul

- **Trois sources officielles** au lieu d'une :
  - Windows Update, comme avant ;
  - le **catalogue Microsoft**, interrogé avec l'identifiant matériel exact de chaque carte (ex. `VEN_10EC&DEV_C822`). On y trouve des pilotes que Windows Update ne propose pas d'office ;
  - sur un PC HP, le **catalogue HP du modèle**, celui de HP Image Assistant.
- **Tout seul** : peu après le démarrage puis tous les 3 jours, HAPPY fait l'inventaire des appareils, cherche, télécharge et **vérifie** les pilotes plus récents, puis te demande une seule fois : « Je l'installe ? ».
- **Rien sans toi** : l'installation attend ton « oui » (ou le bouton), passe par la fenêtre d'autorisation de Windows et crée toujours un point de restauration avant. La case « Surveiller les pilotes tout seul » coupe la surveillance.
- **Vérifications faites par le code** :
  - téléchargement en HTTPS uniquement, depuis les seuls serveurs de Microsoft ou de HP ;
  - le pilote doit viser un appareil présent dans le PC et être plus récent que celui installé ;
  - signature valide de Microsoft ou de HP Inc. ;
  - empreinte SHA-256 publiée par HP ;
  - pour le catalogue Microsoft, le fichier `.inf` doit nommer la carte.
  Un fichier qui échoue est supprimé et jamais proposé.
- **Installation** : la commande administrateur est écrite à l'avance. Elle copie le fichier dans un dossier de Windows que seul l'administrateur peut modifier, puis **revérifie** empreinte et signature sur cette copie avant d'installer (`pnputil`, ou le SoftPaq HP en mode silencieux). Les BIOS et micrologiciels ne sont jamais installés.
- **Après un pilote**, HAPPY vérifie qu'Internet répond encore. Sinon, il explique comment revenir au point de restauration.
- Nouveau module `happy_pilotes.py`, nouveau test `t_pilotes_auto`.

## 6.12 · Une seule interface, qui fusionne les trois styles

- **Un seul style** remplace le choix « Moderne / HUD » : la densité du HUD (façon eDEX-UI), le verre dépoli et les arrondis du Moderne, les lueurs de J.A.R.V.I.S. et une conversation façon ChatGPT.
- **HUD** : en-têtes en police machine avec leur trait, équerres d'angle lumineuses, espacements d'origine (plus de grands vides).
- **Moderne** : cartes en verre dépoli aux coins légèrement arrondis, boutons, champs, pastilles et onglets arrondis.
- **J.A.R.V.I.S.** : fin cadre cyan lumineux autour des panneaux (plus fort au survol), lignes de balayage très légères (coupées en mode clair).
- **Conversation** : HAPPY répond en texte libre avec un petit avatar lumineux qui tourne ; tes messages sont dans une bulle arrondie à droite ; grande zone de saisie arrondie qui s'illumine. Même chose dans le Chat IA.
- Le réglage « Style de l'interface » disparaît (`web/moderne.css` est remplacé par `web/interface.css`). Thèmes de couleur et mode clair/sombre inchangés.

## 6.11 · Le Docteur PC s'occupe des pilotes
- **Bouton « Chercher des pilotes »** (page Docteur PC) ou à la voix : « Happy, mets à jour mes pilotes », « mon pilote réseau n'est plus à jour ». HAPPY interroge **Windows Update**, la source officielle (catalogue Microsoft, pilotes signés), sans droits admin. Les pilotes trouvés apparaissent dans une nouvelle catégorie **Pilotes** ; ceux de la **carte réseau** sont cochés d'office, les autres (Bluetooth, son…) au choix.
- **Installation** : une réparation écrite à l'avance (télécharger + installer la mise à jour de Windows Update). Seul l'identifiant (GUID) de la mise à jour y entre, vérifié ; l'IA n'écrit rien. Comme toutes les réparations : **ton accord**, la fenêtre d'autorisation de Windows, et un **point de restauration créé avant** (si le nouveau pilote marche moins bien, tu reviens en arrière).
- À la voix : HAPPY cherche, annonce ce qu'il a trouvé, et **« oui » installe** les pilotes réseau conseillés.
- **« Redémarrer le pilote »** de chaque carte réseau (`pnputil /restart-device`) : débloque une carte qui décroche ou un pilote coincé après une mise à jour, sans redémarrer le PC.
- **Rien chez Microsoft ?** Bouton **« Page des pilotes HP »** (ou Dell, Lenovo, ASUS, Acer, MSI…) : la page officielle du fabricant du PC, où sont souvent les pilotes les plus récents des portables. HAPPY ouvre la page ; il ne télécharge jamais un pilote d'un site au hasard.
- Le Docteur mesure maintenant le fabricant et le modèle du PC, et l'identifiant matériel de chaque carte réseau.
- Nouvelle suite `t_pilotes` (Windows et Windows Update simulés, identifiants piégés refusés).
- Non testé ici : la vraie recherche et la vraie installation par Windows Update, et `pnputil` (Windows 10 2004 ou plus récent).

## 6.10 · Une interface plus douce
- **Nouveau style « Moderne »** (par défaut) : coins arrondis, cartes en verre dépoli avec une ombre douce au lieu des contours et des équerres, plus d'espace, titres en casse normale au lieu des MAJUSCULES espacées, menu et onglets en pastilles, boutons et champs arrondis, bulles de conversation arrondies (console et Chat IA), barre de saisie en gélule, fond animé plus discret.
- **Le style d'origine reste disponible** : Réglages › Général › Style de l'interface › **HUD**. Le choix est gardé par HAPPY (et appliqué dès l'ouverture, sans clignotement).
- Tout passe par une feuille à part (`web/moderne.css`) qui ne fait que s'ajouter : thèmes de couleur et mode clair/sombre continuent de marcher.
- Captures du README refaites.
- Non testé ici : le rendu dans la vraie fenêtre Windows (WebView2), et le mode clair avec le nouveau style.

## 6.9 · Nettoyage interne
- Nettoyage interne, aucune fonction visible ne change.

## 6.8 · Des vidéos explicatives longues, en chapitres
- **Trois durées** (Réglages › Système › Vidéo explicative, ou à la voix) : **courte** (≈ 40 s), **moyenne** (≈ 1 min 30, 4 chapitres), **longue** (≈ 2 à 3 min, 6 chapitres). « Happy, fais une vidéo longue de présentation », « fais une vidéo explicative sur la révision, en version longue ».
- **Chapitres** : une carte animée « CHAPITRE 02 » (grand numéro, anneaux, titre, points de progression) entre les parties, et le chapitre en cours affiché en haut de l'écran pendant toute la partie (« CH 2/6 · IL AGIT POUR TOI »).
- **Le studio en version longue** : il fait d'abord le **plan** (accroche, chapitres, résumé), puis **chaque chapitre** est écrit, critiqué par l'autre modèle et corrigé **séparément** (plus fiable qu'un seul gros scénario). Un chapitre raté est remplacé par une scène simple, jamais par un trou ; les contrôles du code s'appliquent à toute la vidéo (6 visuels différents au moins).
- **Présentation longue de HAPPY** écrite à la main (sans sujet) : 23 scènes, 6 chapitres (Lui parler, Il agit pour toi, Ton PC en forme, Tes études, Partout avec toi, Sous ton contrôle).
- Jusqu'à 40 scènes par vidéo. Rendu ≈ 2 × la durée de la vidéo sur ce PC de test.
- Non testé ici : un vrai plan et de vrais chapitres écrits par Groq (le nombre d'appels à l'IA monte à une quinzaine pour une vidéo longue).

## 6.7 · Le studio : des vidéos explicatives qui accrochent
Les vidéos faites sur le PC étaient plates : un seul appel à l'IA pour le texte, peu d'images, une voix lente. Maintenant :
### Le studio (happy_studio.py) : un agent qui écrit comme une équipe
- **Scénariste** : part d'une **fiche de faits vrais sur HAPPY** (rien d'inventé), suit un **format** qui marche sur les réseaux (accroche choc, 3 raisons, avant/après, tuto express, le saviez-vous), phrases courtes et orales, accroche en 1re scène, résumé à la fin.
- **Critique** : un **autre modèle** note accroche, clarté, rythme, variété et exactitude, et donne des corrections précises ; **révision** (2 tours au plus), la meilleure version est gardée.
- **Contrôles dans le code** : voix de plus de 24 mots, titre qui déborde de 2 lignes, même visuel deux fois de suite, moins de 4 visuels différents, **chiffre absent de la fiche de faits**, prénom ; ce qui reste est réparé automatiquement.
- Dans Réglages › Système : choix du **format**, et le bilan du studio (note, relectures, problèmes restants). Le scénario est enregistré à côté de la vidéo (`…_scenario.json`).
### Des images plus riches
- **5 nouvelles illustrations** : **accroche** (gros texte qui claque mot par mot, éclair, glitch), **avant / après** (les problèmes se barrent, la solution apparaît), **barres** (graphique qui pousse), **chat** (conversation sur téléphone), **chronologie** (frise qui avance).
- **Lueur** de la couleur de la scène autour de l'illustration, **zoom lent** (la « caméra » avance), et chaque animation est **accélérée si la scène est courte** : elle finit toujours avant la coupe.
- Nouvelle présentation de HAPPY : 8 scènes, **≈ 40 s au lieu de 60**, qui commence par « Ton PC a un majordome ».
### Voix et rythme
- **Débit plus vif** pour la vidéo (Kokoro ×1,12, Piper plus rapide, pauses plus courtes), **blancs coupés** au début et à la fin de chaque phrase, la voix arrive 0,3 s après le début de la scène.
- **Prononciation** corrigée pour la voix seulement : PC, IA, Wi-Fi, BTS, SIO, OSI, DNS, GitHub, Groq, GPL, TikTok…
- **Sous-titres calés au mot près** sur la vraie voix grâce à **Whisper** (s'il est installé) ; les blocs se coupent à la ponctuation ; « majordome ? » reste en un seul bloc.
- Corrigé : le texte de l'accroche était effacé par son propre éclair.
- Suites `t_studio` (faux scénariste et faux critique) et `t_explication` mises à jour.
- Non testé ici : la vraie voix (Kokoro/Piper), l'alignement Whisper réel, un vrai scénario écrit et critiqué par Groq.

## 6.6.1 · Publier l'installeur sur GitHub d'un double-clic
- **`publier_github.bat`** (et `publier_github.py`) : après `build_web.bat`, il publie `installateur\Happy-Setup.exe` dans la Release `vX.Y` du dépôt des mises à jour (ou `--depot moi/autre`), avec son empreinte SHA-256 et les notes de la version tirées de ce journal. Si la Release existe déjà, le fichier est remplacé. Les HAPPY déjà installés proposent alors la mise à jour d'eux-mêmes.
- Passe par **GitHub CLI** (`gh auth login` une seule fois, dans le navigateur) : aucun jeton n'est écrit dans un fichier. Il **montre tout et attend ton « o »** avant d'envoyer quoi que ce soit.
- Refuse un installeur plus vieux que le code (oubli de `build_web.bat`).

## 6.6 · Vidéos explicatives animées
- **Nouveau : vidéo explicative façon vulgarisation** (Réglages › Système › « Vidéo explicative animée », ou « Happy, fais une vidéo explicative sur le Docteur PC »). Pas une capture d'écran : des **scènes dessinées et animées** image par image, en 1080×1920 à 30 images/s, où tout bouge en permanence :
  - une **illustration animée** par scène, parmi 11 : logo, console qui écrit, plan qui se coche, jauge qui monte, compteur qui défile, téléphone qui reçoit une notification, globe qui tourne, ondes de la voix, bouclier, carte de révision qui se retourne, liste qui se coche ;
  - « ● Étape 2 », un **titre dont les mots-clés se soulignent**, un sous-titre en police machine ;
  - **sous-titres 3 mots par 3 mots**, le mot prononcé surligné, calés sur la voix ;
  - la **voix de HAPPY**, une **musique générée** qui s'efface sous la voix, un « whoosh » et un **balayage lumineux** à chaque changement de scène, des particules et des lignes qui défilent ;
  - une image de couverture à côté de la vidéo.
- **Sans sujet** : la présentation de HAPPY (8 scènes, ≈ 1 min). **Avec un sujet** : l'IA écrit le scénario, qui est **vérifié avant le rendu** (11 visuels connus seulement, textes courts, chiffres bornés, **jamais ton prénom**) ; s'il est inutilisable, c'est la présentation de HAPPY.
- Rien n'est publié : la vidéo reste dans Documents › HAPPY › Démos. Rendu ≈ 1,3 × la durée de la vidéo sur ce PC de test.
- Nouvelle suite `t_explication`.
- Non testé ici : la voix réelle (Piper ou Kokoro) dans la vidéo, et le rendu des polices Windows (Bahnschrift, Consolas).

## 6.5 · Tout s'appelle HAPPY, jusqu'aux fichiers
- **Code** : `jarvis.py` → `happy.py`, les 71 modules `jarvis_*.py` → `happy_*.py`, `Lancer_HAPPY_Web.pyw`, `HappyWeb.spec`, `happy_web.iss`, `happy.ico`, journal `happy.log`.
- **Sur ton PC** : l'exécutable devient **HappyWeb.exe** ; tes dossiers deviennent **`~/.happy`** (réglages, clés, souvenirs) et **`Documents\HAPPY`** (fiches, images, plans, démos, dossier de travail).
- **Passage automatique au premier lancement** (`happy_chemins.py`) : l'ancien dossier est **renommé** (même disque : rien n'est copié ni effacé). Si Windows refuse (fichier ouvert, dossier affiché dans l'Explorateur…), HAPPY continue avec l'ancien dossier et réessaie au lancement suivant : rien n'est perdu.
- **Démarrage avec Windows** : l'ancienne entrée « JARVIS » (qui pointait vers JarvisWeb.exe) est remplacée par « HAPPY » au premier lancement.
- **Installeur** : arrête l'ancien JarvisWeb.exe avant la mise à jour, le supprime ensuite, et efface les anciens raccourcis JARVIS / KAIRO ; même dossier d'installation qu'avant.
- **Sécurité** : le processus HappyWeb est protégé comme l'était JarvisWeb.
- **Inchangé exprès** : l'appairage du téléphone, les mini-applis (`jarvis.sauver`), les variables `JARVIS_*` et l'en-tête interne du serveur.
- Nouvelle suite `t_migration`.
- Non testé ici : la vraie mise à jour sous Windows (installeur, renommage de dossiers dans OneDrive, registre). **Fais une copie de `C:\Users\<toi>\.jarvis` avant d'installer.**

## 6.4 · KAIRO devient HAPPY
- **Nouveau nom du logiciel : HAPPY** (H.A.P.P.Y. : *Hyper Assistant for Personal Planning & Yield*) : fenêtre, console, écran de démarrage, notifications, appli téléphone, installeur (`Happy-Setup.exe`), guide (`GUIDE_HAPPY.html`), README.
- **Le nom que tu as choisi dans Réglages › Audio reste prioritaire** (ex. « Jarvis ») : rien ne change pour toi si tu en as mis un.
- **Mot de réveil** : « Happy » par défaut pour une nouvelle installation, avec les orthographes de Whisper (« Happi », « Appy », « Hapy »…), mais jamais « API » ni « Papy ». **Ton mot actuel n'est pas changé** (Réglages › Audio). « Kairo » et « Jarvis » restent compris dans les commandes (« merci Kairo », « Jarvis, je suis rentré »).
- Le sigle « H.A.P.P.Y. » se dit comme un mot ; les références Marvel restent.
- Rien ne bouge sous le capot : `~/.jarvis`, `Documents\JARVIS`, fichiers `jarvis_*.py`, `JarvisWeb.exe`, dossier d'installation.
- **Correctif démo vidéo** : deux démos enregistrées dans la même minute avaient le même nom de fichier et la seconde écrasait la première ; elles sont maintenant numérotées (`demo_…_2.mp4`).
- À savoir : « happy » est un mot courant (« happy birthday ») : en mode veille, il peut se réveiller sur une chanson ou une vidéo en anglais.

## 6.3 · Le docteur répond, la Terre d'hier
### Docteur PC : pose-lui tes questions
- Nouvelle zone **« Demande au docteur »** : « Pourquoi mon PC est lent ? », « Qu'est-ce qui prend le plus de place ? », « Mon Wi-Fi est-il bon ? », « C'est quoi ce programme au démarrage ? »… Il répond **à partir des mesures de ton PC** (disque, mémoire, programmes, démarrage, réseau, historique des réparations) et se souvient des derniers échanges (« et ça ? »). Pas encore d'analyse, ou trop vieille : il mesure d'abord.
- **À la voix aussi** : « Kairo, pourquoi mon PC rame ? » utilise le détail de la dernière analyse sans tout re-mesurer.
- **Il explique, il n'agit pas** : aucun outil, aucune commande, aucun script, aucune clé de registre. S'il conseille une réparation, il cite son nom dans la liste : c'est toujours toi qui la coches (ou dis « oui »). Les noms de programmes mesurés sont traités comme des données, jamais comme des ordres.
### Hologramme : des images plus à jour
- **Date des photos** en bas à droite : « Photos du 1 mai 2024 · Maxar · 0,3 m » pour l'endroit que tu regardes (service de métadonnées d'Esri). En orange quand elles ont 3 ans ou plus.
- **Nouveau bouton « Images : Terre d'hier »** (ou « montre-moi la Terre d'hier ») : la mosaïque du satellite VIIRS de la NASA, **mise à jour chaque jour** : nuages, neige, fumées d'hier. Floue de près (≈ 250 m par pixel) ; « images détaillées » pour revenir aux photos Esri. Le choix est retenu.
- Suites de tests `t_docteur_q` et `t_holo_images` (faux modèle, faux réseau).
- Non testé ici (serveurs bloqués dans mon environnement) : les vraies tuiles NASA et le vrai service de dates d'Esri ; le format des adresses suit leur documentation publique. Si la date affiche « inconnue » partout, dis-le-moi.

## 6.2 · Appelle ton assistant comme tu veux
KAIRO est le nom du logiciel ; le nom de **ton** assistant, c'est toi qui le choisis.
- **Réglages › Audio › Nom de l'assistant** : « Jarvis », « Friday », « Max »… (2 à 20 caractères ; vide = KAIRO). Case « réveil » cochée : le nom devient aussi le mot de réveil.
- Le nom choisi est utilisé partout où l'assistant parle de lui : titre (« Jarvis » s'affiche **J.A.R.V.I.S.**), messages, « Écris à … », « … répond », personnalité (« tu es Jarvis, inspiré de J.A.R.V.I.S. »), « qui es-tu ? », appli téléphone. Sous le titre : « Assistant personnel · propulsé par KAIRO ».
- **Toutes les commandes vocales comprennent le nom choisi** (« Friday, je suis rentré », « merci Friday », « F.R.I.D.A.Y. quelle heure est-il »), et l'IA reçoit ta phrase telle quelle.
- **Sécurité** : c'est un réglage de l'utilisateur uniquement ; l'IA n'a aucun outil pour le changer. Caractères limités (pas de symboles ni de retour à la ligne) : le nom ne peut pas servir à glisser des instructions dans le prompt.
- Nouvelle suite de tests `t_nom`.
- Non testé ici : l'affichage sous Windows (pywebview) et la reconnaissance vocale d'un nom personnalisé avec ta voix.

## 6.1 · JARVIS devient KAIRO
Pour pouvoir un jour diffuser ou vendre le projet sans utiliser la marque « JARVIS » de Marvel, l'assistant change de nom.
- **Nouveau nom : KAIRO** (K.A.I.R.O. : Kernel d'Assistance Intelligente, Réactive et Opérationnelle) : fenêtre, console, écran de démarrage, icône de la barre des tâches, notifications, appli téléphone, installeur (`Kairo-Setup.exe`), guide (`GUIDE_KAIRO.html`), README, vidéo de démo.
- **Les clins d'œil à Iron Man restent** : thèmes Cyan Stark / Mark III, F.R.I.D.A.Y., personnalité « inspirée de J.A.R.V.I.S. », séquence Welcome home.
- **Mot de réveil** : « Kairo » par défaut pour une nouvelle installation, avec les orthographes que Whisper donne souvent (« Cairo », « Kaïro », « Kayro »…). **Ton mot actuel n'est pas changé** : si tu disais « Jarvis », il reste « Jarvis » (Réglages › Voix pour passer à « Kairo »). « Merci Kairo », « Kairo, stop » fonctionnent comme avant avec Jarvis. Le réveil local anglais « Hey Jarvis » garde son nom (c'est le modèle tout prêt).
- **Prononciation** : les voix françaises lisaient « Kairo » « Kèro » ; il est écrit « Kaïro » pour la voix.
- **Rien ne bouge sous le capot** : dossiers de données (`~/.jarvis`, `Documents\JARVIS`), noms des fichiers Python, dossier d'installation et `JarvisWeb.exe` gardent leur nom, pour que la mise à jour depuis la 6.0 ne perde rien (souvenirs, clés, réglages, démarrage automatique).
- Non testé ici : l'affichage réel sous Windows, la reconnaissance de « Kairo » par Whisper avec ta voix, la mise à jour automatique 6.0 → 6.1.

## 6.0 · La grosse mise à jour

Une version majeure à la place d'une suite de petits correctifs. Six chantiers.

### 🧠 Cerveau de secours et santé du cerveau
- **2e fournisseur d'IA** en secours de Groq : Mistral, Google Gemini, OpenRouter ou Cerebras (tous avec une offre gratuite). Réglages › Général › Cerveau de secours : choisis, colle la clé ; JARVIS trouve le meilleur modèle, le **teste avec les outils**, l'adopte.
- Ordre de secours : ton modèle Groq → autres modèles Groq → **secours** → cerveau local (Ollama). Groq saturé, en panne, modèle retiré ou clé refusée : bascule immédiate, sans attendre la fin de la limite de Groq.
- Si le modèle de secours disparaît, JARVIS en reprend un tout seul (contrôle toutes les 12 h).
- Aucune nouvelle dépendance : petit client HTTP compatible OpenAI (texte, flux, appels d'outils ; identifiants d'outils adaptés pour Mistral, options propres à Groq retirées).
- **Page Diagnostic › Santé du cerveau** : chaque moteur (état, délai typique, appels du jour, dernier échec, quota Groq du jour) et les dernières bascules.

### 📌 Ce que JARVIS sait de toi
- **Consignes permanentes** (« Réponds court », « Je suis en BTS SIO »…) appliquées à chaque réponse : voix, Chat IA, téléphone. Page Mémoire ou à la voix (« ajoute une consigne : … », « quelles sont mes consignes », « supprime la consigne 2 »). L'IA n'a **aucun outil** pour les modifier, et une consigne qui tente de lever une protection est refusée.
- **Heures calmes** (23:00 → 07:00 par défaut, désactivées au départ) : JARVIS ne parle plus de lui-même, tout passe en notification. Appliqué par le code.
- **Bilan de la semaine**, chaque dimanche à 19:00 (jour et heure réglables), calculé SANS IA : temps sur le PC par activité et écart avec la semaine d'avant, concentration, tâches faites / en retard, ce qu'il a appris sur toi, agenda à venir. Notification PC + téléphone, gardé dans la page Mémoire (8 derniers). « Fais le bilan de ma semaine » à la demande.
- Page Mémoire : filtres par catégorie, **souvenirs épinglés** (toujours donnés à l'IA, en premier), « utilisé il y a… » pour chaque souvenir.

### 🧭 Des tâches entières, avec un plan que tu valides
- « Prépare-moi une fiche sur le modèle OSI et envoie-la sur mon téléphone » : l'IA **propose** un plan (8 étapes au plus, niveau de risque de chaque étape). Rien ne s'exécute sans ton « oui » (voix, bouton du PC, téléphone, bouton de notification).
- Garde-fous dans le code : liste blanche d'outils (jamais d'envoi de mail, d'extinction, de suppression, de publication, de changement de réglages) ; plan **figé** et vérifié par empreinte ; seuls les résultats des étapes précédentes y sont insérés, comme des données ; un plan demandé depuis le téléphone ne contient que des outils permis à distance ; voix inconnue : refusé ; expiration 15 min ; « stop » l'arrête.
- Nouveaux outils pour les plans : rédiger un texte, enregistrer un document (Documents › JARVIS › Plans, jamais d'écrasement), **envoyer sur ton téléphone** (nouvelle discussion dans l'appli + notification).

### 🎨 Identité visuelle 6.0 et couleurs
- **16 thèmes** (les 4 d'origine, inchangés, + 12 nouveaux) et un **atelier de couleurs** : 3 couleurs (principale, secondaire, fond), aperçu en direct sur toute l'interface, contrôle de lisibilité (contraste), « Surprends-moi », 6 idées prêtes, jusqu'à 12 thèmes personnels. Version claire calculée toute seule. Le téléphone suit.
- Transitions entre les pages, cartes qui apparaissent en cascade, liserés qui respirent, coins qui s'allument au survol (respecte « effets réduits »). Version affichée dans l'écran de démarrage.

### 📱 Téléphone
- **Notifications à boutons** : « Valider / Annuler / Plus tard » pour un plan, « OK / Dans 10 min » pour un rappel d'agenda. Clé d'action aléatoire, à usage unique, valable 15 min. Sur **iPhone**, iOS n'affiche pas ces boutons pour une appli web : toucher la notification ouvre l'appli directement sur le plan.
- Carte du plan dans l'appli (onglet Discuter), validation depuis le téléphone appairé.
- **« Dis Siri, demande à JARVIS »** : l'appli prépare un raccourci (étapes guidées, boutons Copier) avec un jeton dédié qui ne sert QU'À discuter (outils sûrs du téléphone), visible et révocable comme un appareil.
- Telegram / Discord restent prévenus (sans doublon de notification sur le téléphone).

### 🚀 Lancement
- **Assistant de première installation** (7 étapes, toutes facultatives sauf la 1re) : prénom, clé Groq, cerveau de secours, micro et test de voix, couleurs, consignes. Pour une mise à jour : **« Quoi de neuf en 6.0 »**, une seule fois. Relançable dans Réglages › Système.
- **README** GitHub avec captures (`docs/captures`).
- Mode démo : nouvelle scène **« Lancement 6.0 »** (plan proposé, validé à la voix, exécuté, puis bilan de la semaine) pour la vidéo de lancement.

### 🛠 Mode TRAVAIL : JARVIS travaille comme un ingénieur
- Pour un objectif ouvert (« analyse mes notes et fais-moi un rapport », « compare ces deux fichiers », « écris et vérifie ce script ») : JARVIS **agit une étape à la fois, regarde le résultat, se corrige**, jusqu'au but (15 étapes, 15 minutes au plus). Tu valides **une fois** au départ.
- Lecture et écriture réversible sans redemander ; **toute action visible sur le PC met le travail en pause** jusqu'à ton « oui » (bouton, voix, notification « Autoriser / Refuser »). Mêmes listes blanches que les plans ; un outil interdit est refusé et JARVIS fait sans.
- **Vérificateur indépendant** à la fin (le cerveau de secours s'il est prêt : un AUTRE modèle) : chaque affirmation doit être appuyée par un vrai résultat ; sinon JARVIS corrige (2 fois au plus) ou dit honnêtement ce qui manque.
- Raisonnement de chaque étape visible dans la fenêtre du travail ; « stop le travail » l'arrête.

### 🧠 Conseil de modèles (gratuit)
- « Réfléchis bien », « mode expert », « vérifie bien » : ton modèle **rédige**, un **AUTRE** modèle (le secours s'il est prêt, sinon un autre gros modèle de Groq) **critique** comme un professeur exigeant, puis le premier **corrige** (seulement s'il y a quelque chose à corriger). La réponse dit qui l'a relue.
- Option (Réglages › Général › Moteur IA, désactivée par défaut) : automatiquement pour les questions de raisonnement difficiles (expliquer, comparer, démontrer, corriger du code…), jamais pour une action, le web, les mails ou l'agenda. 2 à 3 fois plus de quota.

### ▦ Mini-applis à la demande (nouvelle page « Applis »)
- « Crée-moi un minuteur de révision avec mes matières », « un suivi de mes notes avec la moyenne » : JARVIS code une petite appli, la **vérifie** (aucune ressource extérieure, aucun appel réseau), la range et l'ouvre. « Ajoute un bouton pause » la modifie ; « Revenir » remet la version d'avant.
- Isolation par le **navigateur** : chaque appli est servie avec une politique CSP « sandbox » (origine opaque : elle ne voit ni l'interface, ni le jeton, ni l'API de JARVIS ; aucune connexion réseau). Testé : lecture de l'interface refusée, image piégée bloquée sans qu'aucune requête parte.
- Les applis gardent leurs données grâce à un pont contrôlé (`jarvis.sauver` / `jarvis.lire`), rangées à part pour chaque appli (200 Ko).

### 🧪 Bac à sable Python + dossier de travail
- L'IA peut **écrire et lancer du code Python** (30 s max) : calculs exacts, analyse de CSV / Excel, graphiques (matplotlib), conversions, vérifications. numpy et pandas si installés.
- Isolation : processus séparé ; crochets d'audit Python qui refusent réseau, lancement de programmes, ctypes, registre, et toute lecture / écriture hors du dossier de travail ; sous Windows, en plus, un **objet Job** appliqué par le noyau (aucun processus enfant, 1,5 Go de mémoire max). Ce n'est pas une machine virtuelle : c'est dit tel quel.
- **Dossier de travail** (Documents › JARVIS › Travail) : JARVIS y liste, lit (texte, PDF, Word…) et écrit ses fichiers ; l'ancienne version d'un fichier modifié est gardée (.ancien). Depuis le téléphone : lecture seulement.

### ⚕ Docteur PC (nouvelle page)
- **Mesure** sans rien modifier : espace disque et ce qui le remplit (temporaires, caches Edge / Chrome, mises à jour Windows téléchargées, rapports de plantage, miniatures, corbeille), vieux téléchargements et gros fichiers (seulement signalés), mémoire et programmes les plus gourmands, programmes au démarrage, carte réseau (pilote, économie d'énergie), Wi-Fi (signal, bande 2,4 / 5 GHz, débit), **vitesse de ton DNS comparée** à Cloudflare, Quad9 et Google, latence Internet, temps depuis le dernier redémarrage, mode d'alimentation. Note de santé sur 100.
- **Réparations vérifiées** (catalogue écrit à l'avance, l'IA ne fabrique aucun script) : vider temporaires et caches, effacer les mises à jour Windows déjà installées, nettoyage profond des composants, ne plus lancer un programme au démarrage, couper l'économie d'énergie de la carte réseau, passer à un DNS plus rapide, vider le cache DNS, réinitialiser la pile réseau, mode Performances élevées. Chacune affiche le gain attendu, le risque, si elle demande les droits admin et si elle s'annule.
- Jamais proposés au démarrage : antivirus, pilotes, anti-triche (Vanguard), audio, OneDrive, JARVIS. Les suppressions ne touchent qu'aux dossiers de cache connus, sans suivre les liens.
- **Point de restauration** avant les réparations admin, une seule fenêtre d'autorisation Windows (UAC), **avant / après** mesuré (espace libéré, DNS), historique, **annulation** en un clic (DNS, démarrage, économie d'énergie, alimentation).
- À la voix : « mon PC rame », « libère de la place », « optimise ma connexion » ; JARVIS résume et attend ton « oui ».

### 🧭 Compétences apprises
- Un plan réussi -> « Enregistrer comme compétence » (ou « enregistre ce plan comme compétence ») : JARVIS en fait une **recette avec des trous** (« Fiche de révision sur {sujet} »). Ensuite, « fais-moi une fiche sur le TCP » la reprend **sans nouvelle planification** ; tu valides toujours le plan.
- Garde-fous : la généralisation ne peut changer que du texte (mêmes outils, même ordre, même nombre d'étapes, sinon refusée) ; l'IA peut seulement **utiliser** une compétence, jamais la créer, la modifier ou la supprimer ; liste blanche et limites du téléphone réappliquées. Réglages › Modes : utiliser, renommer, supprimer.

### 💬 Mémoire des conversations
- Chaque échange (PC, voix, téléphone, Telegram) est archivé sur le PC (SQLite, recherche plein texte). « De quoi on a parlé hier / mardi / le 12 ? », « qu'est-ce que tu m'avais dit sur les VLAN ? ».
- Un **résumé par jour**, fait une seule fois. Page Mémoire › Conversations : recherche, journées résumées.
- Clés, mots de passe et numéros de carte **masqués avant d'être écrits** ; conservation 180 jours (réglable) ; archivage désactivable ; tout effacer.

### 👁 Vigie (« surveille pour moi »)
- Des règles en français, vérifiées toutes les 30 min (réglable) ; **muet si tout va bien**. Disque, batterie, mémoire, processeur : vérifiés **sans IA**. Le reste (« si un prof m'envoie un mail », « si j'ai un contrôle demain et que je n'ai pas révisé ») : **un seul** appel à l'IA par tour, sur tes mails non lus, ton agenda, tes tâches et tes Pomodoros, seulement si une règle en parle.
- Une alerte ne se répète pas avant 6 h ; heures calmes respectées ; téléphone prévenu. Seul toi ajoutes ou retires une règle (page Mémoire, ou « surveille pour moi : … »).

### ❖ Révision (nouvelle page, et sur le téléphone)
- « Fais-moi un quiz sur le modèle OSI » : paquets de QCM et de cartes mémoire à partir de **tes cours** (dossier « À retenir »), d'un texte collé ou d'un sujet (alors marqué « à vérifier »).
- **Répétition espacée** (Leitner : 1, 3, 7, 16 jours) ; une carte ratée revient dans 10 min ; points faibles mis en avant ; pastille du nombre de cartes à revoir. Jouable sur le téléphone (onglet État › Révision).

### Non testé ici (à vérifier sur ton PC)
- **Docteur PC** : les commandes Windows (mesure PowerShell, réparations, point de restauration, UAC) ne peuvent pas tourner dans l'environnement de développement (Linux). La logique (analyse, choix, sécurité des noms, nettoyage, journal, annulation) est testée avec de fausses mesures. Premier essai conseillé : « Analyser », puis une réparation sans risque (vider les temporaires) avant le reste.
- **Objet Job du bac à sable** (Windows) : écrit d'après la documentation de Windows, pas exécuté ici. S'il ne se crée pas, le bac à sable fonctionne quand même avec les crochets d'audit (et le note dans le journal).
- `netsh wlan` : sur Windows 11 récent, il peut exiger d'autoriser la **localisation** pour donner le signal et la bande Wi-Fi (sinon ces lignes n'apparaissent pas).
- Les vrais fournisseurs de secours (aucune clé ni accès à leurs serveurs depuis l'environnement de développement : testés avec un faux serveur au même format).
- Les notifications réelles sur iPhone et Android, et le raccourci Siri sur un vrai iPhone.
- Le rendu dans pywebview sous Windows (testé dans Chromium).

## 5.12.3 · Nouvelle version du modèle Groq : passage automatique

- **Dès que Groq sort une version plus récente de ton modèle** (même famille, même taille : Qwen 3.8 → 3.9, Llama 3.3 → 3.4, Kimi K2 → K2-0905), JARVIS la **teste avec les outils** puis passe dessus, sans attendre que l'ancienne soit retirée. Il te prévient sur le PC et sur le téléphone.
- Vérification **au démarrage, puis toutes les 12 h**, en arrière-plan.
- Si la nouvelle version échoue au test, JARVIS **garde l'actuelle** et réessaie au prochain démarrage.
- **Réglages › IA** : interrupteur « Passer tout seul aux nouvelles versions de ce modèle » (activé par défaut), et rappel de la version précédente pour revenir en arrière.
- Si tu choisis **toi-même une version plus ancienne** alors qu'une plus récente existe, ton choix est respecté : JARVIS ne la change pas tout seul, sauf si Groq la retire.
- La reconnaissance des versions comprend maintenant les numéros sans point (`qwen3` → `qwen3.5`) et les dates en fin de nom (`-0905`).
- Limite : un modèle sans numéro de version dans son nom (`openai/gpt-oss-120b`) ne peut pas être suivi ainsi ; s'il est retiré, le remplacement automatique de la 5.12.2 prend le relais.

## 5.12.2 · Modèle retiré par Groq : JARVIS se débrouille tout seul

- **Remplacement automatique** : quand Groq répond que le modèle choisi est retiré (« decommissioned », « does not exist »), JARVIS lit la liste des modèles proposés EN DIRECT, choisit le meilleur remplaçant (d'abord une version plus récente de la même famille, ex. Qwen 3.6 → Qwen 3.8 ; sinon gpt-oss-120b, Kimi K2, Llama…), le **teste avec les outils** (indispensables à JARVIS), l'**adopte** et te prévient sur le PC et sur le téléphone. La question en cours reçoit quand même sa réponse (par un secours), et le modèle mort n'est plus jamais réessayé.
- **Contrôle préventif** au premier appel puis toutes les 12 h : si le modèle choisi a disparu de la liste de Groq (retiré pendant que le PC était éteint), il est remplacé AVANT qu'une question tombe dessus.
- **Secours toujours à jour** : choisis dans la vraie liste de Groq (gardée 12 h) au lieu d'une liste écrite en dur, qui finissait elle aussi par contenir des modèles retirés.
- Modèle par défaut des nouvelles installations : openai/gpt-oss-120b (Qwen 3.6 a été retiré en septembre). Ton choix reste dans Réglages › IA.
- Nouvelle suite de tests `t_groq_modeles` (faux Groq) : retrait pendant une question, remplaçant sans outils écarté, contrôle préventif, aucun changement si le modèle existe, secours tirés de la liste réelle, aucun remplaçant valable.

## 5.12.1 · Réveil à distance SANS câble : mode repos et réveil Wi-Fi

- **Mode repos** (la solution fiable, sans câble) : « mode repos » à la voix, bouton de l'appli ou des réglages. L'écran s'éteint, la session se verrouille (réglable), mais le PC ne dort pas : Windows est empêché de s'endormir et JARVIS reste en ligne. Depuis l'appli, de n'importe où (Tailscale), **Réveiller le PC** rallume l'écran **instantanément**. Le repos s'arrête aussi dès qu'on touche le clavier ou la souris, ou qu'on parle à JARVIS devant le PC. Un message envoyé depuis le téléphone ne rallume PAS l'écran.
- **Veille réveillée par le Wi-Fi** (consomme moins, à tester) : le diagnostic choisit le Wi-Fi quand aucun câble n'est branché, vérifie que le Wi-Fi reste connecté pendant la veille (veille « moderne, réseau connecté »), et **Préparer la veille Wi-Fi** active le réveil par paquet magique et par motif sur la carte Wi-Fi et le réglage « rester connecté au réseau en veille ». Ça dépend de la carte Wi-Fi : le guide propose un test simple, et sinon le mode repos.
- L'appli affiche « 🌙 PC en mode repos » avec Réveiller (direct, sans raccourci) ; le bandeau « PC endormi » + raccourci iPhone reste pour la vraie veille.
- Tests `t_allumage` : portable en Wi-Fi seul, veille classique (S3), mode repos (appels Windows simulés et enregistrés : verrouillage, écran éteint, maintien éveillé, fin du repos à la souris, réveil depuis le téléphone, pas de réveil pour un message du téléphone), réflexes vocaux.

## 5.12 · Réveil à distance depuis le téléphone

- **Réveiller le PC depuis l'appli JARVIS du téléphone** : quand le PC ne répond plus, un bandeau « Ton PC dort » propose **Réveiller le PC**. L'appli lance ton raccourci iPhone (« Réveiller JARVIS » par défaut), qui envoie le signal de réveil ; elle guette le PC pendant 2 minutes et se reconnecte toute seule (« PC réveillé : JARVIS est en ligne »).
- **Pourquoi un raccourci** : un PC en veille ou éteint ne reçoit pas de message de l'appli, c'est un appareil toujours allumé (la box) qui doit envoyer le « paquet magique » à sa carte réseau, et un navigateur de téléphone ne sait pas l'envoyer. Sur iPhone, une app de Wake-on-LAN compatible avec l'app Raccourcis s'en charge ; la **Bbox** le relaie jusqu'au PC grâce à son **Proxy WOL**, aussi depuis l'extérieur (sauf si la ligne a une adresse IP partagée).
- **Mettre le PC en veille depuis le téléphone** : nouveau bouton dans la télécommande, avec confirmation (la seule action d'alimentation autorisée depuis le téléphone : elle est sans risque et réversible).
- **Au réveil**, JARVIS (resté ouvert pendant la veille) envoie une notification au téléphone.
- **Réglages › Téléphone › Réveil à distance** :
  - **Vérifier ce PC** (lecture seule) : carte câble, câble branché, réveil par paquet magique, carte autorisée à réveiller le PC, type de veille, adresse MAC et IP ;
  - **Préparer le PC** : active le réveil sur la carte câble (et seulement elle), après la fenêtre d'autorisation de Windows ;
  - nom du raccourci, notification au réveil, et le **pas à pas Bbox + iPhone** (IP fixe, Proxy WOL, app de réveil, raccourci).
- **Limites, dites franchement** : sur un portable, le réveil marche depuis la **veille**, en **câble Ethernet** et sur secteur. Depuis l'état complètement éteint, il faut une option « Wake on LAN » dans le BIOS, absente de beaucoup de portables grand public (HP Pavilion notamment).
- Nouvelle suite de tests `t_allumage` : diagnostic (Windows en français et en anglais, Wi-Fi seul, câble débranché, résultat unique de PowerShell), script de préparation limité à la carte câble, paquet magique envoyé et reçu, veille depuis le téléphone refusée sans appairage ni confirmation, notification au réveil.

## 5.11.1 · Démo : ouverture sur l'écran vocal, JARVIS qui parle comme un majordome

- **La démo épique s'ouvre sur l'écran vocal** : la grande sphère s'anime pendant que JARVIS salue (« Bonsoir. Tous les systèmes sont en ligne. Je t'écoute. »), puis « Jarvis, affiche l'hologramme » ouvre l'hologramme par-dessus. Seul l'affichage change (le micro n'est pas touché) ; on revient à la page d'avant à la fin.
- **Répliques plus fluides, ton posé** : de vraies phrases au lieu d'un style télégraphique (« Nous y sommes. Tokyo, il y est 4 heures 6 du matin, et il fait 9 degrés. » ; trois tournures en alternance), « Tout fonctionne parfaitement. ».
- **Les heures se disent comme on les dit** : « 4 heures 6 du matin », « midi 15 », « minuit ». Avant, « 04:06 » était lu « quatre heures zéro six ».
- **Voix** : cinq voix masculines (britanniques, mélanges) et un traitement « IA » ont été essayés ; la voix française de Kokoro, Siwis, sans traitement, reste la meilleure (la seule sans accent). Rien n'est changé.
- **Démo automatique : seules ses propres répliques sont enregistrées.** Le briefing de démarrage, lancé juste avant une démo, s'était retrouvé dans la vidéo. Il se tait aussi pendant une démo, comme les autres paroles spontanées.

## 5.11 · Démo « épique » et rythme TikTok, « Jarvis » bien prononcé

- **« Jarvis » se prononce enfin « Jarvisse »** : les voix françaises (Piper, Kokoro) le lisaient à la française, sans le s (« Jarvi »). Le nom est réécrit comme il se dit, seulement dans le texte envoyé à la voix (l'écran et les sous-titres gardent « JARVIS »). Vérifié avec le moteur de phonèmes : « Jarvis » → ʒaʁvi, « Jarvisse » → ʒaʁvis. Vaut aussi pour tes questions dans la démo automatique.
- **Nouvelle démo automatique « Épique »** (choisie par défaut ; tes anciens réglages par défaut sont remplacés une fois, tes textes à toi sont gardés). Une mise en scène écrite, sans passer par l'IA : l'hologramme se matérialise (« Systèmes en ligne. »), « Jarvis, emmène-moi à Tokyo. » (vol, verrouillage de la cible, puis l'heure locale et la température en direct), « New York. », « Et mon PC ? » (l'objet Système en 3D, le vrai processeur et la vraie mémoire), « Vue d'ensemble. » (satellites), « Je veille sur tout, en permanence. ». La fiche du lieu précédent s'efface quand on change de sujet.
- **Rythme TikTok** (d'après les conseils qui reviennent le plus : accrocher dans les 3 premières secondes, changer d'image toutes les quelques secondes, viser 20 à 35 s, finir sur une boucle et une question) :
  - **ouverture choc** : les 2,5 secondes les plus spectaculaires de la démo (un vol, de préférence) passent en tout premier, sous l'accroche, avec un impact sonore ;
  - **plus d'intro ni de conclusion récitées** par défaut (« Bonjour, je suis JARVIS… » faisait robot) ; réponses de l'IA raccourcies pendant la démo ;
  - **petit zoom à chaque coupe** (une sur deux) ;
  - **fin courte (1,8 s) qui boucle** sur le début, avec **ta question en grand** (« Tu lui demanderais quoi ? » par défaut) pour faire réagir en commentaire ;
  - **musique épique** (ré mineur, basse martelée, cordes, timbales, monte en puissance) et **montée sonore avant chaque scène** ; l'ancienne ambiance reste disponible.
  - Mesuré ici : la démo épique passe de 58 à 42 s.
- **Pendant une démo, JARVIS ne prend plus la parole de lui-même** : une alerte « processeur à 98 % » s'était retrouvée dans la vidéo. Alertes, bilan du soir, pomodoro, veille deviennent des notifications pendant l'enregistrement, et sont gardées pour après.
- Scène « Humour » supprimée ; accroche par défaut moins prétentieuse (« J'ai codé mon propre JARVIS »).
- Pendant le montage, le bouton de la démo automatique est grisé (normal : il se réactive à la fin).

## 5.10 · Démo vidéo « pro » : cadrage, sous-titres TikTok, musique, accroche et fin

Nouveau montage, activé par défaut (Réglages › Système › Mode démo vidéo › Montage pro ; l'ancien reste disponible en le désactivant). Même vidéo verticale 1080×1920 :

- **Cadrage intelligent** : l'écran occupe toute la largeur (1080×1500 au lieu d'un petit cadre au milieu). Une caméra virtuelle zoome jusqu'à ×1,55 sur ce qui bouge à l'écran et suit la souris (sous Windows), avec des mouvements doux : la trajectoire est calculée sur toute la vidéo puis lissée dans les deux sens (aucun à-coup, la caméra « anticipe »). Quand tout l'écran bouge (l'hologramme qui tourne), elle recule. L'écran est maintenant filmé en 1920 de large pour rester net quand elle zoome.
- **Sous-titres façon TikTok** : les mots apparaissent au rythme de la voix, calés sur les moments où elle parle vraiment ; chaque ponctuation est « aimantée » sur la pause la plus proche (avant, les mots après une pause arrivaient trop tôt). Le mot prononcé est en couleur avec un léger « pop », les nombres et les noms propres restent colorés, deux lignes au plus, pastille « JARVIS » / « MOI ». Ils sont placés au-dessus de la zone où TikTok et Instagram mettent leurs boutons.
- **Musique générée** par JARVIS (nappe, basse, arpège, rythmique légère, 96 BPM) : libre de droits, différente à chaque démo, elle **baisse toute seule quand quelqu'un parle**. Volume réglable. **Effets sonores** : « whoosh » à chaque changement de scène, impacts sur l'accroche et sur la fin.
- **Accroche** en gros pendant les 2,6 premières secondes (modifiable ; vide = pas d'accroche), **logo J.A.R.V.I.S. animé** qui s'écrit lettre par lettre, **transitions** de scène (flash, glitch, grand titre « 02 · HOLOGRAMME »), barre de progression en haut, **carte de fin** de 3,2 s avec ton texte (« Abonne-toi pour la suite » par défaut).
- **Miniature** : une image de couverture 1080×1920 (le moment le plus animé, de préférence dans la scène Hologramme, avec l'accroche en très gros) est enregistrée à côté de la vidéo (`…_couverture.png`).
- Nouvelle section de tests (`t_demo` 5) : la caméra va vers ce qui bouge sans à-coup, le cadre reste dans l'écran, les mots se calent sur les pauses, les blocs font deux lignes au plus, la musique ne sature pas. La démo automatique est vérifiée en montage pro (titre de scène, miniature, carte de fin, accroche, musique sous les voix).

## 5.9.2 · Hologramme : mains et caméra sans latence

- **Caméra → mains, beaucoup moins de latence** : la webcam est lue en continu dans son propre fil et seule la dernière image est analysée. Avant, Windows gardait plusieurs images en réserve pendant qu'on analysait les mains, et l'analyse portait sur des images déjà vieilles. Mesuré ici avec une fausse webcam qui se comporte comme sous Windows et le vrai MediaPipe : latence médiane **131 ms → 11 ms** (pire cas 153 → 25 ms), **20 → 30 analyses par seconde**.
- **Webcam réglée en MJPG**, 640×480, 30 images/s, file d'attente minimale. Le format par défaut de certaines webcams sous Windows donnait des **bandes colorées** dans l'image. Réglage `holo_camera_mjpg` (activé par défaut) si une webcam ne le supportait pas.
- **Fenêtre Caméra** : chaque image est envoyée dès qu'elle est prête (avant : 15 images/s au plus, avec une pause fixe), image **en miroir** (ta main droite à droite, comme les points des mains), cadre holographique, images/s et latence affichées dans un coin.
- **Le globe suit la main (et la souris) sans amorti** pendant qu'il est tenu. Avant, il la rattrapait avec environ 0,13 s de retard. **Lâché en mouvement, il garde son élan** (comme Google Earth) ; lâché immobile, il s'arrête net. Le zoom à deux mains est direct lui aussi.
- **Filtre « One Euro »** sur la position de la main (celui des casques de réalité virtuelle) : à la place de deux lissages successifs, très stable quand la main bouge peu, sans retard quand elle bouge vite. Mesuré : tremblement d'une main immobile 2,2 → 1,5 px, 7 px de retard à environ 780 px/s.
- **La lueur coûte deux fois moins** (calculée à mi-définition, rendu identique) : elle a plus de chances de rester active.
- **Le panneau HUD est masqué pendant l'hologramme** (il passait par-dessus), et réaffiché à la fermeture.
- **Corrigé** (introduit en 5.9.1) : un zoom n'annulait plus un vol en cours et n'arrêtait plus la rotation automatique (un commentaire avait avalé la fin de la ligne).

## 5.9.1 · Hologramme : zoom net partout, comme Google Earth

- **Arbre de tuiles** (même principe que Google Earth) : chaque morceau visible de la Terre est découpé en quatre tant qu'il occupe trop de place à l'écran, jusqu'au **niveau 19** (environ 30 cm par pixel dans les villes). **Tout l'écran est net** à chaque altitude, plus seulement un carré de 5 × 5 tuiles au centre (le reste était flou).
- **Du flou au net, sans trou** : pendant qu'une tuile précise arrive, sa parente déjà chargée la remplace, puis la précise apparaît en fondu.
- **Les grossières d'abord** pour remplir l'écran vite, puis celles du centre ; 8 téléchargements à la fois ; images décodées hors du fil principal (pas d'à-coup). En plein vol, seulement des tuiles grossières (le détail arrive à l'arrivée).
- **Mémoire** : 400 tuiles gardées en mémoire graphique (≈ 140 Mo), 2 500 côté JARVIS : revenir sur une zone déjà vue est quasi instantané.
- **Zoom plus bas** : jusqu'à environ 200 m d'altitude (avant : 760 m).
- **Là où Esri n'a pas d'image aussi précise**, il renvoie une tuile grise « Map data not yet available » : JARVIS la reconnaît (apprise une fois au milieu du Pacifique, au niveau 19) et garde l'image la plus précise disponible, au lieu d'afficher ce carré gris. Il retient aussi qu'il est inutile de chercher plus précis à cet endroit.
- Une coupure réseau n'est plus définitive : la tuile est redemandée 5 s plus tard.
- Connexion gardée ouverte vers Esri : chaque tuile arrive plus vite.
- Les anneaux orbitaux ne barrent plus le sol en vue rapprochée.
- Mesuré ici avec de fausses tuiles : arrivée sur Lyon (95 km d'altitude) nette en 5 à 6 s, chaque cran de zoom en 1 à 5 s, retour sur une zone déjà vue en 1 s ; au zoom maximal sans image disponible, 38 tuiles demandées pour rien au lieu de 155, et aucun trou.

## 5.9 · Hologramme « cinéma » et démo vidéo à 30 images/s

- **Démo vidéo à 30 images/s** (au lieu de 12) : c'est ffmpeg qui filme l'écran (`gdigrab` sous Windows), bien plus vite que la capture en Python. L'hologramme, les vols et les animations sont donc fluides dans la vidéo. Si ffmpeg ne peut pas filmer, l'ancienne capture prend le relais automatiquement. Mesuré ici (Linux, `x11grab`) : 119 images sur 119 différentes de la précédente sur une page animée, contre 12 par seconde avant.
- **Lueur (bloom)** : le contour du globe, les lignes, les arcs et les satellites rayonnent, comme un vrai hologramme (dosée pour ne pas blanchir le globe ; plus discrète en mode réaliste). Si la carte graphique peine, c'est la première chose coupée par la qualité adaptative (« · LUEUR » dans le compteur indique qu'elle est active).
- **Vols cinématiques** : la caméra prend de la hauteur selon la distance (on voit les deux villes), s'incline dans les virages, et la durée s'adapte au trajet (Paris → Tokyo : environ 3 s).
- **Arc lumineux** entre le lieu précédent et le nouveau, tracé pendant le vol puis parcouru d'impulsions dorées (les 4 derniers restent affichés). Il s'efface quand on est au ras du sol.
- **Verrouillage de cible** à l'arrivée : un viseur doré qui se resserre et une fiche tapée lettre par lettre (« CIBLE VERROUILLÉE », ville, pays, coordonnées, heure locale, population).
- **Satellites** en orbite avec leur traînée (de loin seulement).
- **Mode cinéma** : barre de boutons, aide et compteur masqués, pour filmer. Touche **C**, ou « mode cinéma » / « quitte le mode cinéma » à la voix. **Activé automatiquement pendant une démo vidéo**, puis remis comme avant.
- Démo automatique : la scène Hologramme laisse 6 s à chaque vol (le temps de l'arc et de la fiche).

## 5.8.1 · Hologramme plus fluide et redessiné

- **Plus fluide** :
  - le **flou derrière les fenêtres** est supprimé : il était recalculé à chaque image au-dessus du globe animé, c'était le plus gros coût. Les fenêtres ont maintenant un fond dégradé presque opaque ;
  - **qualité adaptative** : si la carte graphique passe sous 45 images/s, la définition baisse d'un cran (jusqu'à 0,75×) et remonte quand tout redevient fluide. Le compteur est affiché en haut à droite (« 60 IMG/S · 1× ») ;
  - **vols** (« montre-moi Tokyo ») : plus aucune tuile n'est chargée pendant le vol, seulement à l'arrivée. Mesuré : un vol vers Lyon demandait 155 tuiles, il en demande 25 ; la pire image passe de 223 ms à 132 ms (mesuré ici sans carte graphique) ;
  - les tuiles précises apparaissent **en fondu**, et les anciennes restent affichées tant que les nouvelles ne sont pas arrivées : plus de clignotement flou/net quand on zoome ;
  - à la molette ou à la main, les tuiles attendent que la vue se pose (0,16 s) au lieu d'être rechargées à chaque cran ;
  - la texture du globe n'est plus renvoyée 64 fois de suite à la carte graphique au chargement (3 fois par seconde au plus) ;
  - **les mains** glissent en douceur à chaque image entre deux positions reçues de la webcam (20/s), au lieu d'avancer par à-coups ; leur calque n'est plus effacé à chaque image quand aucune main n'est visible.
- **Nouveau design** :
  - champ d'**étoiles** ;
  - grille de **méridiens et parallèles** discrète et **bande de balayage** qui remonte le globe (mode holo, de loin) ;
  - le globe se **matérialise** à l'ouverture ;
  - **HUD** : coins d'écran, **réticule** central qui tourne lentement, **télémétrie** en direct (latitude, longitude, altitude) ;
  - fenêtres et boutons aux coins biseautés, fenêtres qui apparaissent avec un léger rebond, et rangées en colonne sans se chevaucher.
- **Geste « balayer une fenêtre » plus fiable** : la fenêtre était cherchée seulement sous le point de départ du geste. Si tu commençais près du bord, ta main en était déjà sortie quand la vitesse était atteinte, et rien ne se passait. Maintenant, n'importe quel point du geste compte.

## 5.8 · Mode démo vidéo (Reels, TikTok, Shorts)

- **« Jarvis, enregistre une démo »** … tu lui parles normalement … **« arrête la démo »** : JARVIS monte une vidéo **verticale 1080×1920** (30 images/s, H.264 + AAC) dans **Documents › JARVIS › Démos**. Aussi depuis **Réglages › Système › Mode démo vidéo** (bouton Enregistrer / Arrêter, durée maximale de 15 s à 5 min, 90 s par défaut).
- Dans la vidéo :
  - en haut, le bandeau **J.A.R.V.I.S.**, un voyant REC et le chrono ;
  - au milieu, **ton écran** (12 captures par seconde) dans un cadre façon HUD ;
  - dessous, un **orbe** qui s'anime sur les voix (bleu : JARVIS, doré : toi) ;
  - en bas, de **gros sous-titres** : ce que tu dis en doré, ses réponses en blanc ; les longues réponses défilent par morceaux au rythme de sa voix ; le Markdown et les emojis sont retirés.
- **Son propre**, sans micro ouvert en continu :
  - la voix de JARVIS est prise **directement dans sa synthèse** (Kokoro ou Piper), donc pas d'écho ni de bruit de pièce ;
  - ta voix est la phrase que le micro a captée pour te comprendre, remise à sa place dans le temps et mise au même niveau que la sienne ;
  - avec la voix Windows de secours, ses réponses n'ont que les sous-titres.
- Rien n'est publié : le fichier reste sur ton PC. L'écran **entier** est filmé : ferme ce qui ne doit pas apparaître. Démarrer une démo n'est possible que devant le PC (pas depuis le téléphone ni Telegram).
- **Démo automatique** : « **Jarvis, lance la démo automatique** » (ou le bouton **Lancer** dans les réglages). Tu coches les scènes, JARVIS joue tout seul :
  - les scènes proposées : Météo, Hologramme (le globe file vers Tokyo puis New York), Mon PC, Culture, Minuteurs, Humour, Images, plus jusqu'à 6 questions à toi (scène « À vous ») ;
  - tes questions sont dites avec la voix **Piper**, et seulement dans la vidéo (pas dans les enceintes, pour que le micro ne les prenne pas pour toi). Il répond avec **sa** voix (Kokoro si elle est choisie) ;
  - les commandes sont **vraiment exécutées** (le minuteur est réellement lancé puis annulé, l'hologramme s'ouvre…), avec une **intro**, une **conclusion** (textes modifiables) et un **titre par scène** dans la vidéo (« 02 · HOLOGRAMME ») ;
  - pendant la démo, le mot de réveil est ignoré (sinon JARVIS s'entendrait dire « Jarvis ») ; « arrête la démo » ou le bouton **Arrêter** l'interrompt ;
  - rien de privé dans les scènes proposées : pas de mails ni d'agenda.
- **Coupe des blancs** au montage (activée par défaut) : le temps où JARVIS réfléchit ou synthétise sa voix disparaît de la vidéo ; chaque silence est ramené à un rythme de vraie conversation, sauf les pauses voulues (le globe qui tourne). Mesuré ici : une démo de 4 scènes passe de 176 s à environ 100 s.
- Dans les sous-titres, ta phrase est marquée « MOI » (lisible par ceux qui regardent la vidéo).
- **Corrigé** au passage :
  - « **Ferme l'hologramme** » à la voix ne marchait pas : la règle attendait un espace après « l' ». Seul « ferme le holo » fonctionnait. « l hologramme » sans apostrophe (comme Whisper l'écrit parfois) marche aussi maintenant ;
  - minuteur sans IA : « mets **un minuteur** de **dix** minutes » lançait un minuteur d'**une** minute (« un minuteur » était lu comme « 1 minute », et « dix » en lettres n'était pas compris). Les nombres en lettres (jusqu'à soixante-neuf) sont maintenant compris.
- Nouveau paquet facultatif : **imageio-ffmpeg** (fournit ffmpeg pour l'encodage). Sans lui, JARVIS te dit quoi installer.
- Nouvelle suite de tests `t_demo` : réflexes, vraie chaîne voix → MP4, format, sous-titres, écran, silences entre les voix.

## 5.7.2 · Dire juste « Jarvis », à la française

- Mesuré avec le vrai modèle : le réveil local « Hey Jarvis » est entraîné sur la **prononciation anglaise**. Il donne 1,00 à des voix anglaises, mais **0,05** à une voix française, même pour « Hey Jarvis ».
- **Réglages › Audio › Mot de réveil** : choix clair entre « Jarvis » (français) et « Hey Jarvis » (anglais, ultra-léger). Le seuil et le calibrage ne s'affichent que pour « Hey Jarvis ».
- **« Jarvis » français** : chaque phrase entendue en veille est transcrite par Whisper **sur le PC**, puis JARVIS y cherche son nom.
  - La recherche est souple : « Jarvisse », « Djarvis », « J'arvis », « jar vis » marchent.
  - « J'arrive », « Travis », « Charles » ne marchent pas.
  - Le reste de la phrase devient la commande (« Jarvis, lance le mode travail »).
- Whisper reçoit l'indice « Jarvis » pour bien l'écrire, même prononcé à la française.

## 5.7.1 · Fiabilisation : rapport de diagnostic sûr, calibrage du réveil

- **Fuite corrigée dans le rapport de diagnostic** (Diagnostic › Créer un rapport). Le masquage reconnaissait `token`, mais pas le mot français `jeton`. Le rapport pouvait donc contenir en clair :
  - les jetons **Telegram** et **Discord** ;
  - ton identifiant Discord et ton prénom ;
  - le mot de passe d'une caméra (`rtsp://utilisateur:motdepasse@…`).

  Sont maintenant masqués :
  - dans la configuration : `jeton`, prénom, propriétaire, caméras, téléphone, ville… ;
  - dans les journaux : les formats de jetons Telegram, Discord, Instagram et Google, les identifiants dans les adresses, et les identifiants Discord ou Telegram.

  Un test vérifie qu'aucun de ces secrets ne ressort du rapport complet.
- Le rapport contient maintenant l'**état des modules** (derniers sons entendus, latence, hologramme, voix enregistrées : seulement leur nombre), pour régler les seuils à distance.
- **Calibrage du réveil « Hey Jarvis »** (Réglages › Audio › 🎯 Calibrer le réveil, 35 s) :
  - tu dis « Hey Jarvis » 5 fois, puis tu parles normalement sans le dire ;
  - JARVIS compte combien il en a entendu, mesure le pire faux réveil, et propose le **seuil idéal**, que tu appliques en un clic.

  Vérifié avec le vrai modèle et une voix de synthèse : 5 « Hey Jarvis » entendus sur 5, aucun faux réveil sur des phrases en français.

## 5.7 · Claquements de mains : fini la toux qui déclenche l'accueil

Problème signalé : des mains tapotées ne déclenchaient rien, alors qu'une toux déclenchait l'accueil.
Mesuré sur de vrais sons (jeu de données ESC-50) : l'ancien détecteur voyait un « claquement » dans 29 enregistrements de toux sur 40, et dans 14 enregistrements d'applaudissements sur 40 seulement. Il réagissait à n'importe quel son fort et bref, avec un seuil très haut (35 % du maximum du micro).

- **Nouveau détecteur**, réglé sur 1 200 sons réels (applaudissements, toux, éternuements, rires, clavier, coups à la porte). Chaque son brusque est mesuré :
  - **durée** : un claquement dure environ 6 ms, une toux environ 30 ms ;
  - **brillance** : environ 1 700 Hz pour un claquement, 800 Hz pour une toux, 350 Hz pour un coup à la porte.

  Il faut deux claquements, dont au moins un « net », espacés de 0,15 à 0,8 s, avec une seconde de calme autour. Il ne faut pas non plus d'agitation dans les 3 s d'avant (clavier, applaudissements).
- **Plus sensible aux claquements doux** : le seuil minimal est 30 fois plus bas, et l'écho de la pièce est toléré pour les sons très brillants.
- **Réglages › Audio › Accueil** affiche les **derniers sons entendus** et le verdict (« claquement net (1 750 Hz, 6 ms) », « pas un claquement (850 Hz, 40 ms) ») pour régler la sensibilité chez toi.

| Essai sur de vrais sons | Avant | Maintenant |
|---|---|---|
| Vrais doubles claquements | 11/31 | 20/31 |
| Doubles toux | 5/35 | 1/35 |
| Deux éternuements | 5/9 | 0/9 |
| Deux éclats de rire | 12/40 | 4/40 |
| Enregistrements de toux de 5 s qui déclenchent | 9/40 | 1/40 |
| Deux frappes de clavier **totalement isolées** | 4/40 | 15/40 (pire ; en frappe continue : 4/40, comme avant) |

**À vérifier chez toi** : tes mains et ta toux avec ton micro. ESC-50 contient surtout des applaudissements de groupe, alors que tes claquements, proches du micro, sont normalement plus nets.

## 5.6 · Vague 5 : hologramme, voix reconnue, conversation en temps réel

- **Hologramme 3D** (`jarvis_hologramme.py`, `web/hologramme.*`) : « affiche l'hologramme » ouvre une fenêtre plein écran (Échap pour fermer).
  - **Globe terrestre** en images satellite Esri, rendu holographique ou réaliste.
    - Plus on zoome, plus les images sont précises (jusqu'au niveau des rues).
    - « Montre-moi Lyon » vole jusqu'à la ville, la marque, et affiche l'heure locale et les coordonnées.
    - Barre de recherche, double-clic pour s'approcher.
  - **Objets 3D** : « Système » (le PC en direct : processeur, mémoire, disque) et tes fichiers .glb, .stl, .obj dans Documents › JARVIS › Hologrammes. On peut les saisir, les tourner et les agrandir.
  - **Fenêtres flottantes** : météo, agenda, système, minuteurs, **caméra** (ta webcam, ou d'autres caméras RTSP/HTTP ajoutées dans Réglages › Système). On les attrape, on les déplace, on les balaie.
  - **Les mains devant la webcam** (MediaPipe sur le PC, deux mains, environ 20 images par seconde) :
    - pincer pour saisir (globe, objet ou fenêtre) ;
    - deux mains pincées qui s'écartent pour zoomer ;
    - un pincement bref pour cliquer ;
    - main ouverte qui balaie une fenêtre pour la fermer.
  - Aussi à la **voix** (« zoome », « dézoome », « affiche la caméra », « mode réaliste », « affiche le modèle fusée ») et à la **souris**.
  - Les images de la webcam ne quittent pas le PC. Les tuiles satellite passent par JARVIS, restent en mémoire seulement, et la source est affichée en permanence.
- **Parler à JARVIS en message privé Discord** : tu appaires ton compte en mentionnant le bot avec un code. Ensuite il ne répond qu'à toi, avec les mêmes limites que le téléphone. En option, les alertes arrivent aussi en message privé.
- **Reconnaître qui parle** (`jarvis_locuteurs.py`) : « apprends ma voix », puis 3 phrases.
  - Chaque phrase dite au micro du PC sert aussi à reconnaître la voix (la même prise de son), et JARVIS passe tout seul sur le bon profil.
  - **Mode invité** (option) : une voix inconnue n'a droit qu'aux actions sans risque, les mêmes que depuis le téléphone.
  - Modèle TitaNet (40 Mo), empreintes gardées sur le PC ; « oublie ma voix » efface l'empreinte.
- **Conversation en temps réel** (`jarvis_temps_reel.py`, Réglages › Système) :
  - fin de phrase réglable : 0,6 s par défaut au lieu de 0,8 s ;
  - micro calibré une fois par minute au lieu de chaque tour (0,2 à 0,5 s gagnées) ;
  - **couper la parole naturellement** : n'importe quelle vraie phrase arrête JARVIS et devient ta demande suivante, complétée si tu parlais encore. Un filtre ignore l'écho de sa propre voix (la moitié des mots identiques à ce qu'il vient de dire) ;
  - **latence affichée** : temps entre la fin de ta phrase et le premier son.
- Lanceur de tests : la sortie complète est enregistrée (déjà en 5.5) ; nouvelle suite `t_vague5`.
- Corrigé pendant le développement : un salon Discord vide n'avait jamais de repère, donc le premier message d'un nouveau message privé était ignoré.

**Vérifié ici :**
- l'hologramme dans un vrai navigateur WebGL : globe (avec des tuiles simulées), vol vers une ville, zoom détaillé, objets, fenêtres, rendu réaliste ;
- les **gestes** avec des mains simulées : tourner, zoomer à deux mains, balayer une fenêtre, cliquer en pinçant ;
- le modèle de suivi des mains (20 images en 0,25 s) ;
- la reconnaissance de la voix avec le **vrai modèle sur de vraies voix humaines** : 7 sur 7, y compris le refus d'une voix jamais inscrite ;
- toute la logique : messages privés, temps réel, mode invité.

**À tester sur ton PC :**
- les vraies images satellite et la recherche de lieux (bloquées depuis mon environnement) ;
- tes mains devant ta webcam ;
- ta propre voix (inscription puis reconnaissance) ;
- la vraie latence et l'interruption avec tes enceintes ou ton casque ;
- les messages privés Discord.

## 5.5 · Vague 4 : réseaux sociaux et « vrai JARVIS »

Réseaux sociaux par les **API officielles** seulement : les bots qui imitent un humain sont interdits par les conditions d'utilisation et font bannir les comptes.

- **Publication sous contrôle** (`jarvis_social.py`) :
  - l'IA ne peut que *préparer* une publication (`preparer_publication`) ;
  - une carte « Publication à valider » montre le texte exact sur le PC ;
  - rien ne part avant ton « oui » (voix ou console du PC) ou le bouton **Publier**. C'est un contrôle du programme, pas une consigne dans le prompt ;
  - un « oui » dit dans le même message ne compte pas ; la demande expire après 10 minutes ; impossible depuis le téléphone ou Telegram.
- **Discord** : ton bot (jeton dans Réglages › Connexions) publie dans un salon, sans jamais de @everyone. Il lit les derniers messages d'un salon pour les résumer, et te prévient quand on le mentionne.
- **Instagram** (compte Créateur + appli Meta) : publication d'une image avec sa légende, mise au bon format JPEG. Lecture de tes derniers posts : J'aime et commentaires. Le jeton est renouvelé chaque semaine.
  - Instagram télécharge l'image depuis Internet : JARVIS l'expose **une seule fois**, via Tailscale Funnel, à une adresse aléatoire sur le port 10000 (jamais le serveur du téléphone), puis referme aussitôt, même en cas d'erreur.
- **YouTube en lecture** (connexion Google, nouvelle case à cocher) : abonnés, vues, dernières vidéos, derniers commentaires. Aussi depuis le téléphone.
- **Notes de cours** (`jarvis_notes.py`) : « prends des notes du cours de réseaux » / « arrête les notes ».
  - L'enregistrement est transcrit par morceaux de 3 minutes (Whisper sur le PC, sinon en ligne).
  - À la fin, JARVIS fait une fiche de révision : notions, définitions, exemples, questions. Elle est rangée dans Documents › JARVIS › Notes de cours et copiée dans « À retenir ».
  - L'audio est effacé une fois transcrit.
- **Résumer une vidéo YouTube** d'après ses sous-titres, ou en faire une fiche ; aussi depuis le téléphone.
- **Protocole sécurité** (`jarvis_securite.py`) : activé à la voix, depuis le PC ou le téléphone, après 30 secondes pour partir.
  - Activité au clavier ou à la souris, ou mouvement à la webcam (option) : photo webcam et capture d'écran envoyées sur Telegram, notification, verrouillage du PC.
  - **Jamais désactivé à la voix ni par l'IA du PC** (ce pourrait être l'intrus) : seulement depuis le téléphone, Telegram, le bouton du PC, ou en déverrouillant Windows avec ton mot de passe.
- **Veille et alertes** (`jarvis_veille.py`) : « préviens-moi quand le prix passe sous 300 € », « quand la page des résultats change ».
  - La page est relue de 15 minutes à 24 heures selon la fréquence choisie. L'IA ne juge la condition que si la page a changé : les compteurs et les heures sont ignorés, ce qui économise le quota.
  - Recherche web possible avec la clé Tavily. Aussi depuis le téléphone.
- **Agent navigateur** (`jarvis_navigateur.py`) : JARVIS pilote une fenêtre **Edge à part** (profil séparé, aucun de tes comptes), au plus 30 étapes et 10 minutes.
  - Avant tout clic qui engage (payer, commander, réserver, envoyer, s'inscrire, supprimer…), il **s'arrête et attend ton « oui »**.
  - Il ne tape **jamais** dans un champ de mot de passe ou de carte. Ces règles sont dans le programme : une page qui lui « ordonne » d'acheter n'y change rien (testé).
- Téléphone : bouton Protocole sécurité sur la page État.
- Tests : `t_vague4` (réseaux, notes, sécurité, veille, avec services simulés) et `t_navigateur` (vrai navigateur sur une boutique locale ; ignorée si playwright est absent).
- Lanceur de tests : les sorties attendues longues étaient tronquées à 6 000 caractères (corrigé). Nouvelle règle `necessite` : une suite est ignorée si une bibliothèque facultative manque.

**Vérifié ici :**
- toute la logique, avec des faux Discord, Instagram, Google, micro, webcam et Windows ;
- l'agent navigateur dans un **vrai** Chromium : il refuse les champs carte et mot de passe, attend ton accord, et ton « non » bloque le clic ;
- l'interface du PC (carte de validation, réglages).

**À tester sur ton PC :**
- les vrais Discord et Instagram (et Tailscale Funnel la première fois), YouTube (reconnecter Google) ;
- les notes avec ton micro, le protocole avec ta webcam et le verrouillage Windows ;
- l'agent avec Edge, et la veille sur de vraies pages.

## 5.4 · JARVIS sur le téléphone, au niveau du PC

- **Photos et documents** (bouton 📎) : une photo (exercice, page de cahier, écran d'erreur) ou un document (PDF, Word, PowerPoint, Excel, LibreOffice, texte, code), jusqu'à 15 Mo.
  - Les photos sont réduites sur le téléphone avant l'envoi (1600 px).
  - Les documents sont lus sur le PC et **restent dans la discussion**, comme dans le Chat IA. Une photo ne sert qu'au message envoyé avec elle, puis elle est effacée au bout d'une heure.
  - La réponse passe par le même moteur que le Chat IA du PC (passages utiles, pages citées, diagrammes), **sans aucun outil**, et sans rien changer à la discussion du Chat IA du PC.
  - Les fichiers sensibles (.env, clés…) sont refusés, comme sur le PC. Supprimer une discussion efface ses documents.
- **Réponses mises en forme** : gras, listes, tableaux, code coloré, **diagrammes UML** (Mermaid, chargé seulement au premier diagramme) et images créées par JARVIS (« dessine-moi… »), chargées avec le jeton du téléphone. Les boutons Copier et Enregistrer sont aussi là.
- **Partager vers JARVIS** (Android) : Partager › JARVIS depuis n'importe quelle application.
  - Un lien devient « Résume-moi cette page » ; une photo ou un document est joint tout seul.
  - Le contenu ne quitte le téléphone qu'avec son jeton.
  - iOS ne gère pas encore ce partage pour les applications web.
- **Raccourcis** (appui long sur l'icône) : nouvelle discussion, photo ou document, télécommande.
- **Page État** : minuteurs et séance de concentration avec un compte à rebours en direct.
- **Nouveautés autorisées depuis le téléphone** : minuteurs, Pomodoro, dossier « À retenir », demandes programmées.
- **Télécommande du PC** (ton choix : multimédia seulement).
  - Pause / lecture, morceau précédent ou suivant, volume, couper le son, verrouiller le PC.
  - Ce sont des boutons fixes, exécutés sans passer par l'IA. Aucune autre action n'est possible.
  - Depuis le téléphone, l'IA peut aussi régler le volume, piloter la musique et verrouiller le PC. Ouvrir une application, lire l'écran ou éteindre le PC restent interdits.
- Nouvelle suite de tests `t_telephone` : vrai serveur, vraies requêtes HTTP, IA simulée.

**Vérifié ici :**
- le serveur de bout en bout : appairage, envoi et lecture d'un document, photo envoyée au modèle de vision, refus d'un fichier secret et d'un fichier trop gros, images avec ou sans jeton, télécommande, suppression ;
- l'affichage sur un téléphone simulé (iPhone 13 et Pixel 7) : rendu Markdown, diagramme dessiné, vignette de photo, minuteurs, partage via le service worker.

**À tester sur ton téléphone :** l'appareil photo, le partage depuis une vraie application Android, les raccourcis de l'icône, et la télécommande avec ton PC Windows.

## 5.3.1 · Corrections après essai (mails, promesses, mots fantômes)

- **Questions sur les mails** (« y a-t-il des mails importants aujourd'hui ? ») : elles partent toujours au modèle en ligne, qui sait enchaîner les outils Gmail. Avant, le petit modèle local pouvait répondre « Je vais chercher vos mails » sans rien faire.
- **Garde-fou général** : si le modèle local annonce une action (« je vais chercher… », « je lance… ») sans appeler aucun outil, la question est reposée au modèle en ligne, et le routeur retient que ce genre de demande lui va mal.
- **Mots fantômes** : sur un bruit ou un souffle, la transcription « entendait » parfois un mot seul (« Yeah. », « Parfait. », « y'a »). Ces mots isolés sont maintenant ignorés. « Oui », « non » et « merci » restent comptés, ce sont de vraies réponses.
- Aide Google : la connexion échouait si l'application était « en Test » sans utilisateur test, ou sans client OAuth « Application de bureau ».

## 5.3 · Idées des vidéos « JARVIS IA » (vague 2)

Six nouvelles idées, toutes facultatives : rien ne change tant que tu ne les actives pas.

- **Dossier « À retenir »** (`jarvis_connaissances.py`) : les fichiers déposés dans Documents › JARVIS › À retenir (texte, Word, PDF, PowerPoint, Excel…) deviennent une mémoire permanente.
  - JARVIS les relit toutes les 5 minutes ; un fichier retiré est oublié.
  - Seuls les passages utiles à la question sont ajoutés, à la voix comme dans le Chat IA (« c'est quand mon partiel de réseaux ? »).
  - « Ouvre le dossier à retenir », ou Réglages › Général › Ouvrir le dossier. Le dossier n'est créé qu'à ce moment-là.
- **Écran proactif** : si une fenêtre d'erreur s'ouvre (« Erreur », « ne répond pas », rapport d'erreurs Windows…), JARVIS propose son aide, une seule fois par fenêtre.
  - Rien n'est capturé ni envoyé tant que tu n'as pas répondu « oui » ; « non » et il n'y touche pas.
  - Jamais pendant un jeu, une vidéo, ni pour les pages web et l'éditeur de code (trop de faux « error »).
- **HUD holographique** (`jarvis_hud.py`, `web/hud.html`) : un petit panneau toujours au premier plan avec l'heure, la météo, le prochain rendez-vous, l'état de JARVIS (anneau vert à l'écoute, doré quand il parle), le dernier échange, les minuteurs et le mode concentration.
  - « Affiche le HUD » / « cache le HUD », ou Réglages › Système › Affichage.
  - Il se déplace à la souris et garde sa place ; il n'apparaît pas dans la barre des tâches ; translucide en option.
- **Voix Kokoro** (`jarvis_kokoro.py`) : une voix française locale plus naturelle que Piper (modèle Apache 2.0, ≈ 120 Mo téléchargés une fois).
  - Réglages › Audio › Moteur de voix › Kokoro, puis « Télécharger la voix Kokoro ».
  - En cas de souci, retour automatique sur Piper puis sur la voix Windows.
- **Génération d'images** (`jarvis_images.py`) : « dessine-moi un logo rond bleu avec un éclair ».
  - L'image est enregistrée dans Documents › JARVIS › Images et ouverte ; dans le Chat IA, elle s'affiche dans la réponse.
  - Service gratuit Pollinations (sans compte) : seule la description est envoyée.
- **Contrôle par gestes** (`jarvis_gestes.py`, webcam, MediaPipe sur le processeur), désactivé par défaut :
  - ✋ paume ouverte = pause/lecture, ✌ V = JARVIS t'écoute, 👍/👎 = volume, 👊 poing = silence, ☝ index = fenêtre JARVIS, balayage = morceau suivant/précédent ;
  - un geste doit être tenu ≈ 0,7 s, puis 1,5 s de repos, et le même geste ne se répète pas tant que la main n'est pas baissée ;
  - 8 images par seconde en 320 × 240, analysées puis oubliées : rien n'est enregistré ni envoyé.
- `build_exe.bat` installe les bibliothèques optionnelles (kokoro-onnx, mediapipe, opencv-python) ; `build_web.bat` les embarque si elles sont présentes.
- Test `t_sens` rendu stable (une course avec la vectorisation en fond le faisait échouer environ 1 fois sur 10).
- Nouvelle suite de tests `t_vague2`.

**Vérifié ici :** la synthèse Kokoro en français (7,7 s de parole en 2,8 s), le chargement et l'exécution du modèle de gestes, l'affichage du HUD, l'affichage des images dans le Chat IA (avec un faux service), et toute la logique (tests).
**À tester sur ton PC :** les gestes avec ta vraie webcam, le vrai service d'images, la fenêtre du HUD (premier plan, transparence, barre des tâches) et l'écoute de la voix Kokoro.

## 5.2 · Idées des vidéos « JARVIS IA » (vague 1)

Cinq idées reprises des projets JARVIS les plus partagés (réseaux sociaux, forums, GitHub).

- **« Welcome home »** (`jarvis_accueil.py`) : « Jarvis, je suis rentré » (ou « je suis de retour », « wake up, daddy's home »…), **deux claquements de mains**, ou l'arrivée de ton téléphone à la maison déclenchent, dans l'ordre :
  1. l'animation de démarrage façon Iron Man, rejouée en « BON RETOUR » avec l'heure, la météo, l'agenda, les tâches et les mails ;
  2. ton **mode « accueil »** (applis, musique d'entrée, volume), avec un nouveau modèle « Je suis rentré » dans Réglages › Modes ;
  3. un message d'accueil court, sans IA, donc instantané.
  
  Le détecteur de claquements est **désactivé par défaut** (Réglages › Audio) :
  - il est léger, sans IA, et rien ne part sur Internet ;
  - il reconnaît deux claquements secs à 0,15-0,8 s d'intervalle dans une pièce calme ;
  - il ignore un claquement seul, les applaudissements, la voix et la musique ;
  - il a un curseur de sensibilité, et se repose 2 minutes après chaque accueil.
  
  Testé sur des sons fabriqués : il reste à le régler avec ton vrai micro.
- **Personnalité réglable** : l'humour de JARVIS va de « sobre » à « très sarcastique (à la Tony Stark) », sans jamais être méchant ni plaisanter sur un sujet sérieux. Il se règle dans Réglages › Général › Personnalité, ou à la voix (« sois plus sarcastique », « arrête le sarcasme »).
- **Mode coach**. L'idée vient d'un assistant sarcastique qui pousse à faire la vaisselle, vu plus de 10 millions de fois sur TikTok. JARVIS te relance sur tes tâches en attente, avec des phrases adaptées à son humour (« Toujours pas fait "faire la vaisselle" ? Je note, je note. »). Il parle de 9 h à 22 h, jamais en réunion ni en mode silencieux, et deux fois plus tôt si tu joues ou regardes des vidéos depuis 30 minutes. À la voix : « active le mode coach ».
- **Mode concentration (Pomodoro)** (`jarvis_focus.py`) : « lance un pomodoro », « mode concentration de 50 minutes sur la révision UML », « 40 min avec 10 minutes de pause et 2 cycles ».
  - JARVIS se tait pendant le travail.
  - Il annonce les pauses, avec une longue pause tous les 4 cycles, puis fait le bilan.
  - Le temps de concentration est gardé.
  - On peut arrêter, mettre en pause, reprendre, ou demander « où en est le pomodoro ? ».
- **Demandes programmées** : « chaque matin à 7 h, résume-moi l'actualité tech », ou dans Réglages › Modes › Automatisations › « Demande à l'IA ».
  - À l'heure dite, l'IA répond avec les **mêmes limites que depuis le téléphone** (ni applis, ni extinction, ni mail), puisque personne n'est forcément devant l'écran.
  - La réponse arrive en notification, sur le téléphone et sur Telegram.
  - Le dernier résultat s'affiche au survol.
- **WhatsApp** (`jarvis_whatsapp.py`) : « enregistre le numéro de maman : 06 12 34 56 78 », puis « envoie à maman sur WhatsApp que j'arrive dans 10 minutes ».
  - JARVIS ouvre la conversation (application, ou WhatsApp Web) avec le **message déjà écrit**, et **c'est toi qui appuies sur Entrée** : aucun message ne peut partir sans toi.
  - Ces outils sont interdits depuis le téléphone et à FRIDAY.
- Les nouvelles fonctions ont leurs mots-clés : l'IA les voit quand la phrase en parle.
- Nouvelle suite de tests `t_vague1` :
  - l'accueil, et les phrases qui ne doivent pas le déclencher ;
  - les claquements (6 cas) ;
  - l'humour et le coach ;
  - le Pomodoro accéléré ;
  - les demandes programmées (heure, jours, une seule fois par jour) ;
  - WhatsApp ;
  - le choix des outils proposés à l'IA.
- Guide d'utilisation : nouvelles phrases et section « Les petits plus façon Iron Man ».

## 5.1 · Le Chat IA travaille avec tes cours et tes documents

- **Corrigé (bug ancien)** : les fichiers joints au Chat IA sont rangés dans un dossier temporaire à l'intérieur de `.jarvis`. La protection des secrets refusait tout ce qui s'y trouve. Résultat : **chaque PDF, Word ou image joint était refusé** comme « potentiellement confidentiel ». Seul ce dossier de pièces jointes est maintenant autorisé. Le nom d'origine du fichier reste vérifié (un `.env` ou un `config.json` restent refusés).
- **Tous les formats** (`jarvis_documents.py`) :
  - PDF entier, avec les numéros de page ;
  - Word (titres et listes repérés) ;
  - PowerPoint (diapos numérotées et notes de l'orateur) ;
  - Excel ;
  - LibreOffice (.odt, .ods, .odp) ;
  - texte, Markdown, HTML, RTF et code ;
  - images (vision).
  
  Un **PDF scanné** (sans texte), un ancien format (.doc, .ppt, .xls) ou un fichier abîmé est **signalé** dès qu'on le joint, au lieu de donner une réponse inventée. Jusqu'à 25 Mo par fichier (avant : 6 Mo).
- **Les documents restent dans la discussion**. On les joint une fois, puis on pose autant de questions qu'on veut (« fais l'analyse UML du cahier des charges en t'aidant du cours », puis « et le diagramme de séquence ? »). Ils sont enregistrés et rouverts avec la discussion. On peut en retirer un avec la croix.
- **Seulement ce qui tient**. Les petits documents partent en entier. Pour un gros cours, JARVIS envoie son plan et les passages les plus utiles pour la question, avec leurs pages (recherche par mots-clés de type BM25) ; une question générale (« résume le cours ») reçoit des extraits répartis dans tout le document. Si Groq répond « demande trop grosse », JARVIS réduit les extraits d'après la limite annoncée, puis réessaie. Sous chaque réponse, une ligne indique ce qui a été lu.
- **Diagrammes dessinés** (UML, MCD…) : l'IA les écrit en Mermaid, et ils sont dessinés dans le chat, sans Internet (Mermaid 10.9.3, licence MIT, dans `web/vendor`). Les cas d'utilisation passent par une syntaxe adaptée, puisque Mermaid n'en a pas de dédiée. Le bouton **Enregistrer** range le diagramme en SVG dans `Documents\JARVIS\Diagrammes`, et le bouton **Code** copie sa description.
- L'IA cite les pages de tes documents, dit quand une information n'est pas dans les extraits, et n'obéit jamais à des consignes écrites dans un document.
- Nouvelle suite de tests `t_documents` : lecture de chaque format, PDF scanné, découpage par page, sélection, discussion enregistrée et rouverte, demande trop grosse puis nouvel essai.
- Guide d'utilisation : nouvelle section « Travailler avec tes cours et tes documents ».

## 5.0.3 · « Mon modèle » s'appelle maintenant F.R.I.D.A.Y.

- L'IA de JARVIS, créée de zéro sur ton PC, a un nom : **F.R.I.D.A.Y.**, pour *Fully Real Intelligence Developed At Yours*. Le panneau, les messages (« FRIDAY n'est pas encore née », « Nouvelle version de FRIDAY en service », « Elle n'agit pas encore… ») et le journal de JARVIS l'appellent ainsi.
- Rien ne change dans son fonctionnement. Son carnet, son installation PyTorch et ses versions restent au même endroit (`~/.jarvis/modele/`) : rien à réinstaller.
- **Guide d'utilisation développé** pour les débutants (`GUIDE_JARVIS.html`) :
  - 13 captures de l'interface, avec l'endroit où cliquer entouré en rouge ;
  - un petit lexique au début, chaque étape détaillée et une première conversation guidée ;
  - une foire aux questions et une section sur FRIDAY.

## 5.0.2 · Construction : la voix et le micro ne disparaissent plus

- **Corrigé** : lancé seul (par exemple pour refaire l'installateur), `build_web.bat` utilisait le Python de Windows au lieu de celui de JARVIS. L'exe et l'installateur sortaient alors **sans voix ni micro** (« Synthèse vocale : Indispo. », « Micro : Indispo. »), alors que l'exe fait par `build_exe.bat` marchait. Maintenant, `build_web.bat` utilise toujours le Python de JARVIS (`.venv`) quand il existe.
- `build_web.bat` est passé en fins de ligne Windows (CRLF), plus sûres pour `cmd`.
- **Guide d'utilisation** pour les personnes qui ne s'y connaissent pas en informatique : `GUIDE_JARVIS.html` (double-clic pour l'ouvrir, imprimable). Il couvre l'installation, la clé Groq, la voix, les exemples de phrases, le téléphone, les options, les mises à jour, la vie privée, les problèmes fréquents et la désinstallation.
- Rappel : `build_exe.bat` fait **tout**, de l'installation des modules jusqu'à l'installateur `installateur\Jarvis-Setup.exe`. Pas besoin de relancer `build_web.bat` après.

## 5.0.1 · Mon modèle : installation et premier entraînement plus clairs

- L'entraînement n'est déclaré « prêt » qu'une fois PyTorch **réellement installé et testé**. Avant, le bouton « Entraîner maintenant » apparaissait dès le début de l'installation. Une installation faite avec la 5.0 est reconnue automatiquement, sans tout réinstaller.
- « Entraîner maintenant » ne lance plus rien tant que le carnet est presque vide. JARVIS explique combien d'exemples il faut et comment le remplir, au lieu d'afficher « Entraînement en échec : trop peu d'exemples (0) ».
- Le panneau affiche en permanence sur quoi le modèle s'entraîne : la carte graphique ou le processeur.

## 5.0 · Mon modèle : une IA créée de zéro, entraînée chaque nuit sur ton PC

JARVIS a maintenant **son propre modèle d'IA**. Son architecture (un petit transformer, le principe de GPT), son vocabulaire et ses poids sont à toi : aucun modèle d'entreprise n'est utilisé. Les API (Groq) ne servent plus que de **professeurs**.

- **Le carnet** (`~/.jarvis/modele/carnet.jsonl`) : chaque échange répondu par une API y est gardé **en entier** (question, outil appelé, réponse).
  - Ce qui n'y entre jamais : mails, mots de passe, contacts, les réponses du modèle local (Ollama) et celles de ton propre modèle.
  - Les adresses, numéros de téléphone et IBAN sont masqués.
  - Un échange que tu corriges juste après (« non, c'est 99 minutes ») est retiré.
  - Le carnet te suivra sur un futur PC : c'est lui qui entraînera un modèle plus grand.
- **Le modèle v1 comprend tes commandes** : « mets un minuteur de 10 min pour les pâtes » donne `lancer_minuteur {"libelle":"pâtes","minutes":10}`, ou « aucun » quand ce n'est pas une commande.
  - Chaque outil est un seul mot de son vocabulaire.
  - Les valeurs (libellé, ville, nombre) sont **recopiées** de ta phrase.
  - Pour apprendre à recopier plutôt qu'à mémoriser, il s'entraîne aussi sur des variantes de tes phrases (autres nombres, autres noms, mots inventés).
- **Entraînement chaque nuit**, à partir de l'heure choisie et quand JARVIS est au calme depuis 15 minutes.
  - Il tourne dans un programme séparé (`modele_entrainement.py`), avec son propre environnement Python et PyTorch, installé en un clic dans Réglages › Cerveau.
  - Il est limité en durée (15 minutes par défaut) et tourne en priorité basse.
  - Il s'arrête tout seul si JARVIS se ferme.
  - Il utilise la carte graphique NVIDIA si elle est disponible.
  - JARVIS n'embarque pas PyTorch : il fait tourner le modèle en **numpy**, en environ 50 ms par question sur le processeur.
- **Examen** : 20 % des questions ne servent jamais à l'apprentissage. Un nouveau modèle ne remplace l'ancien que s'il fait **au moins aussi bien**. Les 5 dernières versions sont gardées (bouton « Version précédente »).
- **Observation, puis action** :
  - en **observation** (par défaut), il devine en silence ce que l'API va faire, et JARVIS compte ses bonnes réponses ;
  - en **actif**, il exécute lui-même une commande, sans API, donc **même sans Internet**.
- **Conditions pour qu'il agisse seul** (toutes à la fois) :
  - il est sûr de lui (seuil de 0,85) ;
  - il a eu au moins 90 % de bonnes réponses sur 20 cas observés ;
  - chaque valeur qu'il donne figure **vraiment** dans ta phrase (il ne peut pas inventer « riz » quand tu as dit « thé ») ;
  - l'outil répond par une phrase, et ce n'est **jamais** un mail, une extinction ou une suppression ;
  - JARVIS ne vient pas de te poser une question ;
  - depuis le téléphone, les mêmes interdictions que pour l'IA s'appliquent.
- **S'il se trompe** et que tu le corriges juste après, l'erreur compte triple : sa précision baisse, et il repasse de lui-même en observation si elle tombe sous 90 %.
- Testé : un entraînement complet sur 421 échanges (sans carte graphique, environ 4 minutes) donne 50 à 55 bonnes réponses sur 59 à l'examen, et **19 sur 19 quand il est sûr de lui**. Le modèle de PyTorch et celui de JARVIS (numpy) donnent exactement les mêmes réponses. La nouvelle suite `t_modele` vérifie le carnet, la recopie, le cache du modèle et toutes les conditions d'action.

## 4.9.5 · Fiabilité

- `jarvis_pc.py` : import inutile retiré.

## 4.9.4 · Fiabilité

- Corrections mineures de fiabilité.

## 4.9.3 · Fiabilité

- Corrections mineures de fiabilité.

## 4.9.2 · Version notée dans le journal

- Au démarrage, JARVIS écrit sa version dans `jarvis.log` (« JARVIS 4.9.2 démarré. »). Ce repère permet de savoir de quelle version vient chaque erreur.

## 4.9.1 · La voix Piper s'installe toute seule

- **Corrigé** : la voix Piper ne marchait pas, faute de son fichier de voix (`fr_FR-tom-medium.onnx`, environ 60 Mo). Seul le petit fichier de réglages (`.onnx.json`) était fourni, donc JARVIS parlait avec la voix Windows.
  - Au démarrage, si Piper est installé mais sans voix, JARVIS **la télécharge une seule fois** (voix officielle de Piper) dans `~/.jarvis/voix`. Désactivable avec `"piper_telechargement_auto": false`.
  - **Réglages › Audio** : état de la voix, bouton « Télécharger la voix Piper », progression. En cas d'échec, le message indique où placer les fichiers à la main.

## 4.9 · Voix Edge retirée

- **Retiré : la voix en ligne Microsoft Edge** (`edge-tts`). Microsoft refusait ses connexions (erreur 403), ce qui remplissait le journal d'erreurs.
  - La voix est maintenant **Piper** (100 % locale, hors ligne), avec la voix Windows en secours si Piper est indisponible.
  - Les anciens réglages Edge sont effacés de `config.json` au démarrage. Un ancien `"voix_moteur": "edge"` repasse sur Piper.
  - `edge-tts` est retiré des modules à installer et de la construction de l'exe.

## 4.6 · JARVIS se perfectionne lui-même, avec ton accord (`jarvis_evolution.py`)

> `VERSION_JARVIS` vaut `4.6` et `AppVersion` vaut `4.6.0`. Nouvel onglet **Réglages › Évolution**.
>
> Inspiré de la boucle d'apprentissage d'OpenJarvis (trace → apprendre → évaluer), avec deux différences : elle tourne **toute seule chaque nuit**, et **c'est toi qui valides**.

### Le journal
- Chaque échange est noté : ta demande, la réponse (300 caractères au plus) et les outils utilisés, réussis ou non.
- **Rien du contenu** des mails, pages ou fichiers lus par les outils. Seuls quelques arguments utiles sont gardés (nom d'appli, site, volume…).
- Il reste 30 jours sur le PC (`~/.jarvis/evolution`). Le bouton « Effacer le journal » le vide ; le niveau « Désactivée » arrête de le tenir.
- Nouveaux crochets dans `jarvis.py` : `HOOKS_OUTIL`, et `_local_lecteur.debut_echange` / `question_en_cours`.

### La réflexion de nuit
- Elle se lance **à 3 h** par défaut, ou au premier moment calme ensuite (15 minutes sans échange).
- **Découverte de modes, sans IA** : les actions faites ensemble au même moment (à moins de 15 minutes d'écart), au moins 3 jours sur 21, deviennent un mode proposé. Il est nommé selon son contenu : travail, jeu, détente, musique, matin… Exemple : « Tu ouvres VS Code, Spotify et mets le volume à 30 vers 9h18 : je crée le mode travail ? »
- **Leçons, avec une IA** : elle relit en priorité les échanges ratés :
  - corrigés (« non c'est faux », « non je suis à Lyon », ou une demande répétée) ;
  - incompris ;
  - avec un outil en échec ;
  - et elle reçoit aussi la liste des outils qui échouent souvent.
  
  Elle propose au plus 3 leçons, chacune **prouvée par des numéros d'échanges**. Les leçons acceptées sont ajoutées aux consignes de JARVIS.
- Le juge est Groq, ou le modèle local si Groq sature. Une seule requête par nuit, d'environ 3 000 jetons.
- **Vérification** : une leçon qui fait augmenter les corrections dans son domaine (+15 points, après au moins 8 échanges) est **retirée toute seule**, et tu es prévenu.
- Une notification sur le téléphone et sur Telegram annonce les nouvelles propositions.

### Les gardes-fous (codés en dur)
- **Proposer** (par défaut) : rien ne s'applique sans ton accord.
- **Autonome** : seules les leçons avec une confiance d'au moins 0,8, **appuyées sur une correction explicite de ta part**, s'appliquent seules. Les modes demandent toujours ton accord.
- **Refus automatique** de toute leçon qui parle de confirmation, de permission, de sécurité, de mot de passe, de jeton, d'envoi de mail, de suppression, d'extinction, d'installation, de code ou des réglages de JARVIS. Une leçon sans preuve, trop longue, contenant un lien ou du code, ou déjà apprise est aussi refusée.
- Au plus **12 leçons** de 160 caractères. Elles sont présentées à l'IA comme « jamais au-dessus des règles de sécurité ».
- JARVIS ne modifie **jamais** son code, ses réglages ni ses permissions.
- **Tout est annulable** : un mode créé est supprimé, une leçon est retirée. Un mode annulé ou refusé n'est pas reproposé avant 30 jours.

### Valider une proposition
- **Réglages › Évolution** : boutons Accepter / Refuser, leçons actives avec leur effet mesuré (corrections avant et après), historique avec Annuler, propositions écartées et pourquoi, progrès (taux de corrections de cette semaine et de la précédente).
- **À la voix** : « qu'as-tu appris ? » (`ameliorations_en_attente`), puis « oui, j'accepte la 1 ». L'outil `valider_amelioration` **n'agit que si ton message dit clairement oui ou non**, et jamais depuis le téléphone.
- **Telegram** : `/propositions`, `/valider N`, `/refuser N`.

---

## 4.5.1 · `build_exe.bat` : JARVIS a son propre Python

> Corrige « No module named 'requests' », ainsi que la synthèse vocale et le micro « Indispo. ».
>
> **Cause** : quand plusieurs versions de Python sont installées, le double-clic sur `Lancer_JARVIS_Web.pyw` et `build_web.bat` pouvaient utiliser deux Python différents, dont un sans les modules.

- **`build_exe.bat`** (nouveau) : à lancer à la place de `build_web.bat`.
  1. Il choisit un Python compatible, de 3.10 à 3.13, de préférence 3.12.
  2. Il crée `.venv`, un Python réservé à JARVIS.
  3. Il installe les modules obligatoires (`requirements.txt`), puis les facultatifs un par un (`requirements-options.txt` : micro, voix Piper, Windows et Edge, Whisper…). Un module qui échoue ne bloque pas les autres.
  4. Il ajoute les bibliothèques CUDA si une carte NVIDIA est présente.
  5. Il construit l'exe et l'installeur avec ce Python.
- **`Lancer_JARVIS_Web.pyw`** se relance tout seul avec `.venv` quand il existe : le double-clic marche quelle que soit la version de Python associée aux fichiers `.pyw`.
- `playsound` est fixé en version 1.2.2 : la 1.3.0 ne s'installe pas sous Windows.

## 4.5 · Gmail + Agenda Google, Telegram, outils MCP, mémoire par le sens

> `VERSION_JARVIS` vaut `4.5` et `AppVersion` vaut `4.5.0`. Quatre nouveaux fichiers, ajoutés à `build_web.bat` : `jarvis_google.py`, `jarvis_telegram.py`, `jarvis_mcp.py` et `jarvis_semantique.py`.
>
> Code repris d'**OpenJarvis** (Stanford, licence Apache 2.0), adapté et réécrit. Détails dans `LICENCES_TIERCES.md`, licence dans `LICENCE_OpenJarvis_Apache-2.0.txt`.
>
> **Aucune bibliothèque Python à installer.** Tout se règle dans le nouvel onglet **Réglages › Connexions**.

### 1. Gmail + Agenda Google (`jarvis_google.py`)
- **Une seule connexion Google** (OAuth « application de bureau » + PKCE), qui s'ouvre dans le navigateur. Les jetons sont chiffrés avec le compte Windows (DPAPI) dans `~/.jarvis/google.json`.
- **Mails :**
  - « des mails non lus ? » liste les non lus, sans promotions ni réseaux sociaux, avec un extrait de chacun ;
  - nouveaux outils `chercher_mails` (syntaxe Gmail : `from:`, `subject:`, `newer_than:`…) et `lire_mail` (« lis le 2e », sans l'historique cité) ;
  - l'**envoi** passe par Gmail, sans mot de passe d'application, et toujours **après ta confirmation dans un message suivant**.
- **Agenda :**
  - `consulter_agenda` et le briefing fusionnent ton agenda local et **tous tes agendas Google cochés** : école, anniversaires, etc. ;
  - les rappels dictés à JARVIS sont **copiés dans Google Agenda** (répétitions comprises) et supprimés là-bas quand tu les supprimes ici ;
  - **alerte avant un événement ajouté sur ton téléphone** (10 minutes par défaut, réglable).
- **Lecture des mails depuis le téléphone ou Telegram** : désactivée par défaut, à activer dans Réglages. L'envoi reste toujours réservé au PC.
- Erreurs expliquées : API non activée, case non cochée, accès expiré (« publie l'application »).

### 2. Telegram (`jarvis_telegram.py`)
- Ton propre bot, créé avec @BotFather. Tu parles à JARVIS **de n'importe où, sans Tailscale**, par texte ou **vocal** (transcrit par Whisper sur le PC).
- **Appairage avec un code à 6 chiffres** (10 minutes, 5 essais). Les inconnus reçoivent seulement « Ce bot est privé. », une fois par heure au plus.
- **Mêmes limites que depuis le téléphone** : pas d'applications, pas de fichiers, pas d'extinction, pas d'envoi de mail.
- **Un fil par discussion** (12 derniers messages) ; `/oublie` le remet à zéro. « JARVIS écrit… » s'affiche pendant la réflexion.
- **Les alertes partent aussi sur Telegram** : minuteurs, rappels, batterie critique, événements Google.
- **Deux PC** : un seul lit le bot à la fois (conflit 409). L'autre reste en réserve et prend le relais en moins d'une minute.
- **Partage dans le groupe de PC** : le jeton du bot et les comptes autorisés passent par un point d'extension générique, `PARTAGES_GROUPE`.
- Aucune dépendance : l'API HTTP de Telegram suffit (long polling).

### 3. Outils MCP (`jarvis_mcp.py`)
- Client **Model Context Protocol** : chaque outil d'un serveur MCP devient un outil de JARVIS (Notion, GitHub, Drive, Blender, bases de données…).
- La configuration (`~/.jarvis/mcp.json`) utilise le **format Claude Desktop** (`mcpServers`), pour copier-coller les exemples des pages des serveurs. Clés en plus :
  - `mots_cles` : quand proposer les outils du serveur ;
  - `distant` : utilisable depuis le téléphone ;
  - `disabled` : serveur ignoré.
- **Transports :**
  - stdio : sans fenêtre de console sous Windows, `npx` trouvé automatiquement, stderr vidé en continu ;
  - Streamable HTTP : session et réponses SSE.
- **Économie de jetons** : les outils d'un serveur ne sont envoyés que si la demande le concerne (son nom, ses mots-clés ou ceux de ses outils), 12 au plus. Les groupes d'outils acceptent maintenant un **choix dynamique** : `(None, fonction)` dans `GROUPES_OUTILS_MODULES`.
- **Sécurité** :
  - les actions marquées irréversibles (`destructiveHint`) demandent confirmation ;
  - les résultats sont signalés comme contenu externe ;
  - les outils MCP ne sont jamais disponibles depuis le téléphone sans `distant: true`.
- **Robustesse** : un serveur qui plante est relancé à l'appel suivant. Réglages › Connexions montre l'état de chaque serveur et ses outils.

### 4. Mémoire par le sens (`jarvis_semantique.py`)
- **Embeddings locaux** via Ollama : `embeddinggemma` conseillé (environ 620 Mo, multilingue). Ils sont calculés **sur le processeur** pour ne pas déloger le modèle de discussion de la carte graphique (`embeddings_gpu` pour changer).
- **Souvenirs** : recherche hybride mots-clés + sens, fusionnés par rangs (RRF). « Qu'est-ce que je bois le matin ? » retrouve « Il préfère le thé ». Les vecteurs des nouveaux souvenirs sont calculés en arrière-plan, sans ralentir la réponse.
- **Documents** : chaque document indexé est découpé en passages de 900 caractères qui se chevauchent (24 par document, 30 000 au total), calculés au calme en arrière-plan. `chercher_fichiers` fusionne la recherche plein texte et la recherche par le sens : « entretien de ma voiture » retrouve la facture du garage.
- Base `~/.jarvis/semantique.db` (vecteurs en float16). **Sans Ollama ou sans le modèle, tout marche comme avant.**
- Réglages › Cerveau local : interrupteur, bouton « Télécharger embeddinggemma », bouton « Analyser mes documents », nombre de souvenirs et de passages compris, temps par question.

### Divers
- `OUTILS_DISTANT` est maintenant un ensemble modifiable : les modules y ajoutent leurs outils sûrs.
- `jarvis_outils.py` gagne des points d'accroche : `SOURCES_AGENDA`, `HOOKS_EVENEMENT`, `FOURNISSEUR_MAILS` et `noter_champ_evenement`.
- Tests : Google (OAuth complet avec vérification du `state`, mails, envoi après confirmation, agenda fusionné, synchronisation, rappels, rafraîchissement du jeton, accès révoqué), Telegram (appairage, inconnus, vocal, alertes, découpage, partage de groupe, conflit 409), MCP (vrai serveur stdio avec pagination, plantage et relance, serveur HTTP en SSE, programme absent) et mémoire par le sens. Les 13 anciennes suites passent toujours.

---

## 4.4 · Voix locale, quota du jour, vision locale, routeur qui apprend

> `VERSION_JARVIS` vaut `4.4` et `AppVersion` vaut `4.4.0`. Nouveau fichier : `jarvis_ecoute.py`, ajouté à `build_web.bat`, qui embarque aussi faster-whisper et les bibliothèques CUDA s'ils sont installés.
>
> **À installer** (facultatif, mais c'est tout l'intérêt) :
> - `pip install faster-whisper`
> - pour la carte graphique : `pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"`
> - vision locale : Réglages › Cerveau local › modèle de vision `qwen2.5vl:3b` › **Télécharger**

### 1. Ta voix transcrite sur le PC (`jarvis_ecoute.py`)
- Whisper (faster-whisper) remplace Google pour le micro du PC (écoute, veille, « stop ») et Groq pour les messages vocaux du téléphone.
- C'est plus rapide, privé, sans quota, et ça marche hors ligne. Avec le réveil local « Hey Jarvis », toute la chaîne vocale reste sur le PC.
- **Choix automatique** : modèle `small` sur la carte graphique, sinon `base` sur le processeur. JARVIS teste une vraie transcription au chargement, car une bibliothèque CUDA manquante ne se révèle qu'à ce moment-là.
- Le silence, le bruit et les phrases « fantômes » que Whisper invente parfois (« Sous-titres réalisés par… ») sont écartés.
- **Préchargement** au démarrage. Le modèle (base ou small) est téléchargé une seule fois dans `~/.jarvis/whisper`.
- **En cas de souci, JARVIS repasse tout seul en ligne** (Google ou Groq), avec une notification.
- Réglages › Audio : interrupteur, choix du modèle (base, small, medium, large-v3-turbo), état (carte graphique ou processeur, durée de la dernière transcription).

### 2. Le quota Groq géré sur la journée
- La **limite par jour** est apprise depuis les refus de Groq (« tokens per day (TPD): Limit 500000, Used … »).
- La consommation est suivie sur **24 heures glissantes**, grâce au journal des traces.
- **À partir de 70 % : mode économe.** Le seuil du routeur passe à 0,6, donc davantage de réponses sur le PC.
- **À partir de 90 % : réserve.** Tout passe sur le PC, sauf ce qu'il ne sait pas faire.
- Les délais longs sont maintenant bien lus (« try again in 7h12m3.5s »). Avant, seuls les minutes et les secondes étaient compris.
- Réglages › Cerveau local : **jauge du quota du jour**.

### 3. La vision en local
- « Regarde mon écran » bascule sur un modèle de vision local (`qwen2.5vl:3b` par défaut, environ 3,2 Go) quand Groq sature, quand son quota du jour est presque épuisé, sans clé Groq, ou en mode « Toujours sur le PC ».
- Les images sont transmises à Ollama dans son format (champ `images`). Une image compte pour environ 1 200 jetons dans les estimations, et non plus selon la longueur de son texte base64.

### 4. Un routeur qui apprend de tes réactions
L'idée « Learning » d'OpenJarvis.
- Chaque demande est rangée dans une **famille** : heure, météo, maison, minuteurs, médias, applis, calcul, agenda, culture, explication, code, conversation.
- Après une réponse **locale** :
  - **échec** : « non, c'est faux », « n'importe quoi », la même question reposée, ou une réponse vide ;
  - **réussite** : « merci », « parfait », « exact » ;
  - **demi-réussite** : tu passes à autre chose.
- Une famille où le local échoue souvent (au moins 2 échecs, un tiers des cas) part sur **Groq**. Une famille où il réussit toujours (au moins 5 réussites) peut rester **en local** même un peu au-dessus du seuil.
- **Correction immédiate** : après « c'est faux », c'est Groq qui reprend la question.
- « Réfléchis mieux », « demande à Groq », « vérifie ça » forcent Groq pour la demande en cours.
- Les compteurs sont plafonnés à 20 : le passé pèse moins, et le routeur peut réapprendre.
- Réglages › Cerveau local : ce que le routeur a appris, par famille (local, Groq ou à l'essai), avec un bouton **Oublier**.

---

# JARVIS 4.3.1

- **Modèle local conseillé : `qwen2.5:3b`.** Mesuré sur une RTX 3050 de portable (4 Go) : 0,9 s par réponse, 53 jetons/s, entièrement sur la carte graphique. `qwen3:4b-instruct-2507` reste proposé pour les cartes de 6 Go ou plus.
- **Bouton Tester** : il utilise maintenant la personnalité de JARVIS. Le modèle répondait « Je suis Qwen… », faute d'instructions.
- **Délai affiché** : c'est désormais la médiane des 30 derniers appels (« délai typique »), et non plus une moyenne sur 7 jours qui gardait la trace des anciens essais lents.

---

# JARVIS 4.3 : liste des changements

## 4.3 · Deux fois moins de jetons par demande, et fin des faux plantages

> `VERSION_JARVIS` vaut `4.3` et `AppVersion` vaut `4.3.0`. Corrections tirées du rapport de diagnostic et des journaux du 11/11.

### Corrigé : erreurs 429 à répétition
- **Le constat** : Groq limite à 7 000 jetons d'entrée par minute, et une demande ordinaire en envoyait **6 300 à 7 200**. Une seconde demande dans la minute était donc refusée.
- **Socle d'outils réduit** à 8 outils toujours présents (heure, date, météo, minuteur, applications, sites, recherche, mémoriser). Les autres apparaissent quand la demande en parle : « volume », « musique », « oublie », « calcule », « ferme », un lien…
- **Descriptions d'outils raccourcies** pour tous les moteurs.
- **Historique allégé à l'envoi** : 900 caractères par ancien message, 4 500 au total. Un ancien rapport de mission n'est plus recopié dans chaque demande. L'historique complet reste sur le disque.
- **Garde-fou** : une demande vise au plus la moitié de la limite par minute, et les échanges les plus anciens sont retirés si besoin.
- **Résultat : 2 800 à 3 400 jetons par demande**, soit environ deux fois moins.
- La vraie limite de Groq (« ITPM: Limit 7000 ») est apprise depuis **toutes** les erreurs, plus seulement depuis les missions.

### Corrigé : modèle de secours disparu
- `llama-3.3-70b-versatile` n'existe plus chez Groq pour ce compte (erreur 404 à chaque bascule). Un modèle de secours retiré est maintenant **oublié automatiquement**, avec une notification, et les secours automatiques prennent le relais.

### Corrigé : faux plantages à chaque extinction du PC
- JARVIS reste dans la barre des tâches : c'est donc Windows qui l'arrête. Chaque extinction était comptée comme un plantage, et **au bout de trois, JARVIS démarrait en mode sans échec, IA coupée**.
- Une fenêtre invisible reçoit maintenant le message de fin de session de Windows (`WM_ENDSESSION`, envoyé aussi avec le démarrage rapide). La session est alors fermée proprement. Cette partie n'a pas pu être testée hors de Windows.

### Divers
- Les messages de `pypdf` sur des fichiers « .pdf » qui n'en sont pas (« invalid pdf header », « EOF marker not found ») ne remplissent plus `lancement_erreur.log`.
- Cerveau local : quand le modèle ne tient pas entièrement sur la carte graphique, le conseil propose un modèle précis (`qwen2.5:3b`, environ 1,9 Go, adapté aux cartes de 4 Go).

---

# JARVIS 4.2 : liste des changements

## 4.2 · Réponses instantanées et jamais vides

> `VERSION_JARVIS` vaut `4.2` et `AppVersion` vaut `4.2.0`.

- **Petite conversation instantanée**, sans aucune IA : « ça va ? », « merci », « bonjour », « t'es là ? », « ok », « qui es-tu ? » reçoivent une réplique de majordome en moins d'une milliseconde. Avant, il fallait jusqu'à une minute avec un modèle local lent. Seules les phrases courtes et complètes sont concernées : « ça va, tu peux m'expliquer… » part toujours à l'IA.
- **Plus de « Je n'ai pas bien saisi » quand le modèle local ne conclut pas** : Groq reprend la question.
- **Le routeur évite les modèles locaux qui réfléchissent toujours** (`qwen3:4b`…) : la conversation passe par Groq tant que la variante rapide n'est pas installée. Sans clé Groq, ces modèles ont 1 500 jetons pour conclure.

---

# JARVIS 4.1 : liste des changements

## 4.1 · Cerveau local : rapide et propre

> `VERSION_JARVIS` vaut `4.1` et `AppVersion` vaut `4.1.0`.
>
> **Conseillé** : dans Réglages › Cerveau local, remplace `qwen3:4b` par **`qwen3:4b-instruct-2507-q4_K_M`**, puis clique sur **Télécharger**. Si Ollama ne trouve pas ce nom, prends `qwen2.5:3b`.

### Corrigé : la réflexion du modèle s'affichait à la place de la réponse
- Chez Ollama, `qwen3:4b` désigne la variante qui **réfléchit toujours** : elle écrit sa réflexion (en anglais) sans balise d'ouverture, avant la vraie réponse. Le paramètre `think: false` ne la désactive pas. JARVIS affichait donc « Okay, the user wants me to… ».
- La réflexion est maintenant retirée correctement, en direct comme en flux vocal. Une réponse coupée en pleine réflexion donne une réponse vide, jamais du texte anglais.
- JARVIS **détecte** ces modèles tout seul (sonde au démarrage, ou dès la première réponse). Réglages › Cerveau local conseille alors la variante sans réflexion, plus rapide.
- `/no_think` (l'interrupteur officiel de Qwen) est ajouté pour les modèles Qwen3 hybrides.

### Corrigé : premier appel très lent
- Le modèle est **préchargé** au démarrage de JARVIS (après 12 s) et quand on change de modèle. Ce premier chargement prenait jusqu'à 90 s.
- Le modèle reste en mémoire 60 minutes (`ollama_garder_en_memoire`).

### Le modèle tient sur la carte graphique
- Contexte par défaut ramené de 8 192 à **4 096** jetons (`ollama_contexte`, ajusté automatiquement). À 8 192, la mémoire de conversation dépassait les 4 Go d'une RTX 3050 de portable, et le modèle débordait sur le processeur, beaucoup plus lent.
- **Prompt allégé** pour le modèle local : historique récent seulement, descriptions d'outils raccourcies. Si ça ne tient toujours pas, il garde d'abord les outils essentiels. Si la demande reste trop longue, elle part sur Groq.
- Réglages affiche la **part du modèle sur la carte graphique** (via `/api/ps` d'Ollama) et le temps de chargement, avec un conseil si le modèle déborde.
- Le bouton **Tester** laisse plus de place à la réponse, et signale quand le temps mesuré inclut le chargement du modèle.

---

# JARVIS 4.0 : liste des changements

## 4.0 · Le cerveau hybride (local + en ligne)

> `VERSION_JARVIS` vaut `4.0` et `AppVersion` vaut `4.0.0`. Nouveau fichier : `jarvis_local.py`, ajouté à `build_web.bat`. Aucune nouvelle dépendance Python.
>
> **À installer sur le PC** : [Ollama](https://ollama.com) (gratuit), puis Réglages › Général › Cerveau local › **Télécharger**. Modèle conseillé pour une RTX 3050 avec 16 Go : `qwen3:4b` (environ 2,5 Go).

Architecture inspirée d'**OpenJarvis** (Stanford, Hazy Research et Scaling Intelligence Lab, licence Apache 2.0) : des moteurs interchangeables, un routeur selon la difficulté, et des traces pour mesurer. Ce sont leurs idées, réécrites pour JARVIS ; aucun code n'a été copié.

### Deux moteurs, un seul cerveau
- **Moteur local** : Ollama, sur la carte graphique du PC. Il est gratuit, illimité, fonctionne hors ligne, et aucune donnée ne quitte le PC.
- **Moteur en ligne** : Groq, plus puissant mais limité en quota.
- `jarvis_local.py` traduit le format d'Ollama dans celui de Groq. Le reste du cerveau ne voit pas la différence : outils, voix en flux, mémoire et missions marchent pareil avec les deux moteurs.

### Le routeur (en français)
- Chaque demande reçoit un **score de difficulté** de 0 à 1, calculé à partir de plusieurs signaux : longueur, code, raisonnement (« explique », « compare », « rédige »…), culture générale ou actualité, plusieurs étapes, commande simple.
- **Simple → local** : « quelle heure est-il », « allume la lumière », « mets un minuteur », « merci ».
- **Difficile → Groq** : explications, code, culture générale (un petit modèle invente plus volontiers), demandes en plusieurs étapes.
- Les suites courtes (« et le deuxième ? ») restent sur le même moteur que la question précédente.
- Le seuil se règle avec `routeur_seuil` (0,3 par défaut).
- Un mode « Toujours sur le PC » et un mode « Toujours en ligne » sont aussi disponibles.

### Secours croisés
- **Groq saturé ou en panne** : le modèle local répond, et le routeur le préfère tant que la limite dure.
- **Ollama éteint** : tout passe par Groq, comme avant.
- **Sans clé Groq** : JARVIS fonctionne entièrement en local.

### Tâches de fond en local
- L'apprentissage des souvenirs (mémoire longue) tourne sur le modèle local : il ne consomme plus de quota Groq.

### Traces et tableau de bord
- Chaque appel est noté dans `~/.jarvis/traces_ia.jsonl` : moteur, durée, jetons, erreurs.
- Réglages › Cerveau local affiche :
  - la part des réponses faites sur le PC ;
  - les jetons Groq consommés et ceux économisés ;
  - les délais moyens de chaque moteur ;
  - un bouton **Tester**, qui mesure la vitesse en jetons par seconde.
- La barre latérale indique quel moteur a fourni la dernière réponse (`⌂ local` ou `☁ groq`).

### Détails techniques
- Les modèles « qui réfléchissent » (qwen3) répondent sans réflexion cachée (`think: false`), pour réduire la latence de la voix. Un `<think>` qui arriverait quand même est retiré, même quand ses balises arrivent coupées dans le flux.
- Contexte de 8 192 jetons (`ollama_contexte`), modèle gardé en mémoire 30 minutes (`ollama_garder_en_memoire`).
- Les appels à Ollama ignorent les proxys du système : ils ne quittent jamais le PC.

---

# JARVIS 3.1 : liste des changements

## 3.1 · Missions économes en jetons

> `VERSION_JARVIS` vaut `3.1` et `AppVersion` vaut `3.1.0`. Seul `jarvis_missions.py` change.

### Le problème
Une mission (« Compare les meilleurs PC portables à moins de 1 200 € ») envoyait des requêtes d'environ **14 000 jetons**. Le palier gratuit de Groq limite la plupart des modèles à 6 000 à 12 000 jetons **par minute**, réponse réservée comprise. Groq refusait donc la requête (« Request too large »), puis les nouvelles tentatives saturaient le quota, et le reste de JARVIS échouait aussi.

### Ce qui change
- **Budget par requête** : chaque appel est taillé pour rester sous 80 % de la limite par minute. Si besoin, JARVIS procède dans cet ordre :
  1. il résume les anciens résultats ;
  2. il raccourcit les récents ;
  3. il retire les échanges les plus anciens, en gardant une ligne « déjà fait ».
- **Régulateur de débit** : les missions n'utilisent que 60 % du quota par minute (`missions_part_quota`). Le reste est laissé à ta conversation avec JARVIS : une mission peut être plus lente, mais elle ne bloque plus le reste.
- **Limite apprise automatiquement** : Groq indique sa vraie limite dans ses refus (« Limit 6000 »). JARVIS la retient dans `groq_jetons_minute`, sans réglage manuel.
- **Requête trop grosse malgré tout** : la mission se réduit et réessaie, au lieu de planter.
- **Limite de débit (429)** : la mission attend le délai indiqué par Groq, jusqu'à 4 minutes au total.
- **Moins de jetons à chaque appel** :
  - seuls les outils utiles à l'objectif sont envoyés, avec des descriptions courtes (environ 4 outils au lieu de 20, soit environ 2 000 jetons économisés par appel) ;
  - 4 pages web lues au plus, 2 400 caractères gardés par résultat ;
  - réponse réservée de 600 jetons pendant la recherche, 1 300 pour le rapport final ;
  - un rapport coupé (`finish_reason` = `length`) est réécrit avec plus de marge.
- Une seule mission à la fois.

### Vérifié
Contre un Groq simulé aussi strict que le palier gratuit (6 000 jetons/minute) :
- la mission va au bout, avec 0 refus ;
- la plus grosse requête fait environ 4 900 jetons, contre 14 000 avant ;
- même quand Groq compte 50 % de jetons de plus que prévu, la mission se termine après 2 refus rattrapés.

---

# JARVIS 3.0 : liste des changements

## 3.0 · Missions, maison, mémoire des fichiers, réveil local

> `VERSION_JARVIS` vaut `3.0` et `AppVersion` vaut `3.0.0`. Quatre nouveaux fichiers, ajoutés à `build_web.bat` : `jarvis_missions.py`, `jarvis_domotique.py`, `jarvis_fichiers.py`, `jarvis_reveil.py`. Aucune nouvelle dépendance Python : le réveil local utilise `onnxruntime` et `numpy`, déjà présents pour la voix Piper.

### Missions autonomes (`jarvis_missions.py`)
- Exemples : « Compare les meilleurs PC portables à moins de 1 200 € », « prépare-moi un dossier sur l'isolation des combles », « fais le point sur ma semaine ».
- JARVIS travaille **en arrière-plan** : jusqu'à 14 étapes et 15 minutes. Il planifie, cherche, lit les pages et recoupe les informations. Pendant ce temps, tu continues à lui parler.
- À la fin, il rend un **rapport en Markdown** (résumé, tableau, recommandation, sources), et il te prévient :
  - à voix haute, en respectant le mode discret ;
  - par une notification sur le PC ;
  - par une notification sur le téléphone.
- Tu peux enchaîner avec des questions sur le rapport (« et le deuxième, il pèse combien ? »).
- **HUD** : une carte par mission (étape en cours, bouton ■ pour l'arrêter). Une fois la mission finie, un clic ouvre le rapport, avec le journal de ce que JARVIS a fait.
- À la voix : « où en est la mission ? », « arrête la mission », « lis-moi le rapport ».
- **Sécurité** :
  - une mission ne fait que **lire et chercher** : web, agenda, notes, fichiers, état de la maison ;
  - elle ne peut ni envoyer de mail, ni piloter la maison ou le PC ;
  - elle peut seulement ajouter une note ou une tâche ;
  - le contenu du web est traité comme une donnée, jamais comme un ordre ;
  - lancée depuis le téléphone, elle n'a pas accès aux fichiers du PC.
- **Économie du quota Groq** : les anciens résultats sont résumés, et en cas de limite de débit, la mission patiente au lieu d'échouer.

### La maison : Home Assistant (`jarvis_domotique.py`)
- **Configuration** : Réglages › Général › Maison (adresse + jeton d'accès longue durée). Le jeton n'est jamais renvoyé à la page.
- **À la voix ou par écrit** : « allume les lumières du salon », « lampadaire à 40 % », « cuisine en bleu », « chauffage à 21 », « ferme le volet de la chambre », « lance la scène cinéma », « état de la maison ».
- Ça marche aussi **depuis le téléphone** et **dans les Modes** (nouvelle action `maison_action`, par exemple « mode cinéma »).
- **Sécurité** :
  - JARVIS peut verrouiller une serrure ou armer l'alarme, mais ne peut **jamais** déverrouiller ni désarmer ;
  - « la lumière » au singulier, quand plusieurs appareils correspondent, déclenche une question au lieu d'allumer tout ;
  - un nom d'appareil inconnu (« le garage ») ne déclenche jamais un autre appareil.

### Mémoire des fichiers (`jarvis_fichiers.py`)
- JARVIS indexe en arrière-plan le **nom et le contenu** des documents du Bureau, de Documents et de Téléchargements (OneDrive compris) :
  - PDF ;
  - Word, Excel, PowerPoint ;
  - OpenDocument ;
  - textes, CSV et code.
- L'index est une base SQLite plein texte, **100 % locale**. La recherche ignore les accents.
- Exemples : « retrouve le devis de la cuisine », « résume le PDF du contrat de location », « ouvre la présentation du projet ».
- Les fichiers sensibles (`.env`, clés, coffres de mots de passe, `~/.jarvis`) ne sont **jamais lus**. Ces outils sont indisponibles depuis le téléphone.
- L'indexation est discrète : elle se met en pause si le processeur est chargé et se remet à jour toutes les 30 minutes.
- Réglages › Général › Mes fichiers : activer ou désactiver, mettre à jour l'index.

### Réveil local « Hey Jarvis » (`jarvis_reveil.py`)
- La détection du mot de réveil se fait **sur le PC**, hors ligne, en moins de 0,1 seconde. Avant, chaque phrase entendue en veille partait chez Google.
- C'est le pipeline d'openWakeWord réécrit avec `onnxruntime` et `numpy`. Ses scores sont identiques à ceux de la bibliothèque officielle, sans embarquer `scipy` ni `scikit-learn`.
- Les modèles (3,6 Mo) se téléchargent au premier usage.
- Réglages › Audio : interrupteur, seuil de détection, et bouton **Tester ma prononciation**.
- Désactivé par défaut : le modèle reconnaît « Hey Jarvis » prononcé à l'anglaise. Teste d'abord ta prononciation. En cas de souci, JARVIS revient tout seul à l'ancienne détection.

---

# JARVIS 2.2 : liste des changements

## 2.2 · Plusieurs PC

> `VERSION_JARVIS` vaut `2.2` et `AppVersion` vaut `2.2.0`. Nouveau fichier : `jarvis_groupe.py`, ajouté à `build_web.bat`. Aucune nouvelle dépendance.

### Le téléphone utilise le PC allumé, quel qu'il soit
- **Relier des PC** : **Réglages › Téléphone › Plusieurs PC**.
  1. Sur un PC, clique sur **Générer une clé de liaison** (valable 10 minutes, une seule fois).
  2. Sur l'autre PC, colle la clé puis clique sur **Relier**.

  Les deux PC doivent avoir l'accès sécurisé Tailscale activé (étape 3 de l'assistant).
- **Ce qui est partagé** entre les PC reliés :
  - les **téléphones appairés** : un téléphone connecté à un PC est reconnu par les autres, sans nouveau code. Une révocation s'applique aussi sur tous les PC ;
  - la **clé et les abonnements des notifications** : n'importe quel PC allumé peut prévenir le téléphone. Si la clé change, le téléphone se réabonne tout seul ;
  - les **discussions du téléphone** : elles sont fusionnées message par message, donc on reprend sur un PC la conversation commencée sur l'autre.
- **Ce qui reste propre à chaque PC** : souvenirs, agenda, notes et tâches.
- **Bascule automatique sur le téléphone** :
  - l'appli garde la liste des PC du groupe ;
  - si le PC habituel ne répond plus, elle passe sur un autre, avec le même jeton, et l'en-tête indique le PC utilisé (« En ligne · PC-Portable ») ;
  - elle revient sur le PC habituel quand il se rallume (test toutes les minutes au plus) ;
  - la page s'ouvre depuis le cache après 4 secondes si son PC est éteint.
- **Sécurité** :
  - les PC ne se parlent que par leurs adresses Tailscale (`*.ts.net`) ;
  - chaque échange est signé (HMAC-SHA256) avec un secret de groupe et horodaté (5 minutes de validité) ;
  - le serveur téléphone n'accepte les appels venant d'une autre page (CORS) que depuis une page `https://*.ts.net`.
- Les PC se synchronisent 2 secondes après chaque changement, puis toutes les minutes, ce qui rattrape un PC qui vient de s'allumer.

---

# JARVIS 2.1 : liste des changements

## 2.1 · Cerveau plus fiable, minuteurs, prévisions

> `VERSION_JARVIS` vaut `2.1` et `AppVersion` vaut `2.1.0` dans `jarvis_web.iss`. Aucune nouvelle dépendance.

### Bugs corrigés
- **JARVIS disait tout deux fois** quand l'IA utilisait un outil : d'abord la phrase brute de l'outil (« Paris : ⛅ +12°C »), puis la reformulation de l'IA (« Il fait 12 degrés à Paris »). En plus, l'outil attendait la fin de sa propre phrase avant de rendre la main à l'IA, ce qui ajoutait de la latence. Pendant un tour d'IA, les outils se taisent maintenant : seule la réponse de l'IA est dite. Exception : les étapes « dire » d'un mode (`lancer_routine`) restent audibles.
- **Notifications du téléphone inopérantes** : `jarvis_push.py` s'accrochait à `HOOKS_PUSH`, une liste qui n'existait pas dans `jarvis.py`, et n'était jamais initialisé. Résultat : l'activation des notifications sur le téléphone échouait, et aucune alerte ne partait. Désormais, le téléphone reçoit :
  - la fin d'un minuteur ;
  - les rappels d'agenda ;
  - les rappels « quand j'arrive » ;
  - l'alerte de batterie critique.

  `jarvis_push` est aussi ajouté à `build_web.bat`.
- **Minuteur hors ligne** (sans clé Groq) : l'unité était ignorée. « Minuteur de 30 secondes » durait 30 minutes, et « rappelle-moi dans 2 heures » seulement 2 minutes. Les formes « 1h30 », « 1 minute 30 », « une demi-heure », « 2 heures et quart » et « 2,5 minutes » sont maintenant comprises.

### Minuteurs
- Plusieurs minuteurs peuvent tourner en même temps, chacun avec un libellé.
- On peut demander leur liste et le temps restant, à la voix (« combien de temps reste-t-il sur le minuteur ? ») ou par l'IA.
- On peut en annuler un, ou tous (« annule le minuteur », « annule tous les minuteurs »).
- Nouveaux outils IA : `lister_minuteurs` et `annuler_minuteur`. `lancer_minuteur` accepte aussi des secondes.
- **Interface** : les minuteurs en cours s'affichent en bas à droite, avec un décompte, une barre de progression et un bouton ✕ pour annuler. Ils passent en doré dans les 10 dernières secondes. Route ajoutée : `POST /api/minuteur/annuler`.

### Nouveaux outils IA (sans clé API)
- `prevision_meteo` : prévisions pour aujourd'hui, demain, après-demain ou un jour de la semaine (3 jours au plus), via wttr.in. On y trouve les températures minimale et maximale, le ciel, le risque de pluie et le vent fort. Exemples : « Va-t-il pleuvoir demain ? », « Quel temps jeudi à Lyon ? ».
- `convertir_devise` : conversion au taux de référence de la BCE (Frankfurter). Accepte les codes ISO ou les noms courants (dollar, livre, yen, franc suisse…).
- Ces deux outils sont aussi disponibles depuis le téléphone.

### Cerveau IA (`jarvis.py`)
- **Outils en parallèle** : quand l'IA demande plusieurs outils en lecture seule dans le même tour (par exemple « météo de demain et mon agenda »), ils s'exécutent en même temps. Le contexte « téléphone » est conservé dans chaque fil d'exécution, donc les restrictions de sécurité restent actives. Les actions (minuteur, mail, extinction…) restent exécutées une par une.
- **Anti-répétition** : un appel identique (même outil, mêmes paramètres) n'est jamais ré-exécuté dans la même question. Plus de double minuteur ni de double mail. Si l'IA tourne en rond, JARVIS passe directement à la réponse.
- **Vraie réponse finale** : quand la limite de tours d'outils est atteinte, JARVIS demande à l'IA de synthétiser les résultats obtenus, au lieu de répondre « J'ai exécuté les actions demandées. ».
- **Résultats d'outils plafonnés** à 6 000 caractères, pour protéger le quota de jetons Groq.
- **Paramètre inventé par le modèle** : il reçoit une erreur claire, ce qui lui permet de corriger son appel au tour suivant.

---

## 1.2.0 · Édition Stark

> **À faire de ton côté** : `VERSION_JARVIS` vaut maintenant `1.2.0`. Mets `MyAppVersion` à `1.2.0` dans `installer.iss`.

### Personnalité et voix (jarvis.py, jarvis_code.py)
- **Ton prénom** : **Réglages → Ton prénom**. JARVIS t'appelle par ton prénom (pas à chaque phrase) et te tutoie, dans la voix, le Chat, l'Atelier et Projets.
- **Personnalité du J.A.R.V.I.S. de Tony Stark**, appliquée à toutes les IA :
  - majordome numérique flegmatique, à la politesse britannique ;
  - humour pince-sans-rire et understatement (« Une approche… audacieuse. ») ;
  - jamais de point d'exclamation ni d'émoji ;
  - il anticipe et propose une suggestion concrète ;
  - à l'oral, deux ou trois phrases au plus ;
  - il connaît la date et l'heure du moment.
- **Répliques locales variées**, tirées au hasard pour ne jamais sonner comme un répondeur :
  - salutations selon le moment (matin, après-midi, soir, nuit) ;
  - au revoir (« Essaie de ne rien faire exploser en mon absence. ») ;
  - fins de briefing et alertes.

### Annonces automatiques (jarvis.py)
- **Briefing du matin** : au premier démarrage de la journée, JARVIS annonce :
  - une salutation ;
  - la date et l'heure ;
  - la météo de ta ville ;
  - l'état des systèmes (batterie, processeur, mémoire, disque) ;
  - les éventuels soucis (mode sans échec, clé Groq absente).

  Les démarrages suivants donnent un salut court. Interrupteur : **Réglages → Briefing du matin**.
- **Commande « diagnostic »**. Tu peux aussi dire « rapport système », « état des systèmes » ou « statut ». JARVIS donne alors :
  - la batterie, le processeur, la mémoire et le disque ;
  - depuis quand la machine est allumée et la durée de la session ;
  - le moteur IA utilisé et l'état des alertes.

  L'IA peut aussi l'appeler comme un outil. « briefing » le déclenche à la demande quand `jarvis_outils.py` est absent. Quand il est présent, c'est son propre briefing (avec agenda) qui répond.
- **Nouvelles alertes proactives** :
  - processeur ou mémoire au-dessus de 92 % pendant environ 2 minutes ;
  - batterie critique (moins de 8 %) ;
  - batterie pleine sur secteur ;
  - **rappel de pause** après 2 h de session continue (`rappel_pause_minutes` dans `config.json`, 0 = jamais).
- Téléchargements : les fichiers en cours de téléchargement (`.crdownload`, `.part`) sont ignorés, et une rafale de fichiers donne une seule annonce.

### HUD (jarvis_gui.py)
- **Noyau holographique façon films** :
  - trois arcs épais qui tournent, avec des liserés de verrouillage ;
  - une couronne de tirets qui tourne en sens inverse ;
  - un **balayage radar** pendant l'écoute et la réflexion ;
  - une **onde vocale radiale** qui respire quand JARVIS parle ;
  - deux **satellites en orbite inclinée**, avec traînée ;
  - un relevé « AZ » (azimut) et « PWR » (puissance), et des crochets de visée qui pulsent.

  Tout suit l'état réel : couleur, vitesse et intensité.
- **Bandeau de télémétrie défilant** sous le noyau : vraies valeurs CPU, mémoire, batterie et disque, modèle IA, durée de session, utilisateur.
- **Transitions « hologramme »** : chaque page se matérialise en fondu de 240 ms.
- **Écran de démarrage personnalisé** : « PROFIL UTILISATEUR : TON PRÉNOM » et « BIENVENUE, TON PRÉNOM ».
- **Effets spectaculaires, mais réglables** : **Réglages → Effets : spectaculaires / réduits**. Le changement s'applique tout de suite. En mode réduit : globe classique à 30 img/s, fond fixe, bandeau immobile, pas de transitions.
- **Réglages** : le panneau défile et s'adapte à la hauteur de la fenêtre.
- **Correctif** : sur un écran de 820 px de haut, la carte Télémétrie recouvrait le bas du noyau (pastille d'état invisible). La colonne de gauche s'adapte maintenant à la hauteur.

---

## 1.1.0

Remplace tes 5 fichiers par ceux-ci. Ils gardent les mêmes noms.
`jarvis_outils.py` n'est pas modifié : il est toujours chargé de la même manière.

> **À faire de ton côté** : (1.1.0) `VERSION_JARVIS` passait à `1.1.0`. Pour la 1.2.0, utilise `1.2.0` dans `installer.iss` avant de publier une release.

> **Dépendances** : aucune nouvelle. Tout repose sur PySide6, groq, requests et la bibliothèque standard de Python, déjà utilisés avant.

---

## Nouveautés

| Fonction | Où | Détail |
|---|---|---|
| Réponses en direct (streaming) | Chat, Atelier, Projets | La réponse s'affiche au fur et à mesure (rafraîchie toutes les 80 ms au plus, pour ne pas figer l'interface). |
| Bouton **■ Arrêter** | Chat, Atelier | Il interrompt la génération en cours. Le début de la réponse est conservé et marqué *[Réponse interrompue.]*. |
| Modèle de secours automatique | Tout l'IA (vocal compris) | Si le modèle principal échoue (limite de débit 429, modèle retiré, erreur serveur 5xx), JARVIS bascule sur le modèle de secours et l'annonce une fois par un toast. Réglage : **Réglages → Modèle de secours** (par défaut `llama-3.3-70b-versatile`, vide = pas de bascule). Pas de bascule pour les images, car le modèle de secours ne lit pas forcément les images. |
| Discussions sauvegardées | Chat → **☰ Discussions** | Chaque discussion est enregistrée dans `~/.jarvis/discussions/` après chaque réponse. Tu peux la **rouvrir** (double-clic ou ↗), la **renommer** (✎), l'**exporter en Markdown** (⇩ .md) ou la **supprimer** (✕, avec confirmation). |
| Comparaison avant « Appliquer » | Atelier | Une vue avant/après en couleur (lignes ajoutées en vert, retirées en rouge) s'affiche avant de remplacer le code. Après application, **Ctrl+Z** ramène l'ancien code. |
| **💾 Enregistrer** (Ctrl+S) | Atelier | Réenregistre sur le disque le fichier ouvert depuis Projets, après confirmation. Une copie `fichier.bak` est créée, l'écriture est atomique et les fins de ligne d'origine (CRLF/LF) sont conservées. L'enregistrement est refusé si le fichier n'avait été chargé qu'en partie (plus de 120 Ko), s'il n'est pas en UTF-8 ou s'il est confidentiel. |
| **⧉ Copier ce bloc** | Chat | Un lien sous chaque bloc de code des réponses copie ce bloc seul dans le presse-papiers. |
| Jauge de contexte | Chat, Atelier, Projets | Elle estime la taille de ce qui part à l'IA (message, code, fichiers joints, contexte projet, historique). Elle reste cyan sous 70 %, passe à l'ambre jusqu'à 100 %, puis au rouge. Au-delà du budget, JARVIS demande une confirmation avant l'envoi. Budget : `budget_contexte_jetons` dans `config.json` (12 000 par défaut). |

---

## Bugs corrigés et fiabilité

### jarvis.py
- **Appels Groq en double** : un appel pouvait partir jusqu'à 5 fois, même avec une clé invalide. Désormais :
  - seules les pannes passagères (réseau, serveur) sont retentées, et une seule fois ;
  - un paramètre refusé par un modèle (`reasoning_format`, `reasoning_effort`) est mémorisé pour ce modèle et n'est plus jamais renvoyé.
- **Erreurs claires** : clé invalide, quota atteint, modèle indisponible, incident Groq, connexion coupée et demande trop volumineuse ont chacun leur message, au lieu de l'erreur brute du SDK.
- **Historique vocal borné en mémoire** : avant, seule la sauvegarde était tronquée et la liste grossissait toute la session.
- **Micro absent ou débranché** : l'écoute et la veille affichent un message (et un toast) au lieu de s'arrêter sans rien dire. En mode console, la veille repasse en mode texte au lieu de boucler.
- **Mot de réveil** : il est reconnu comme mot entier. En cas de panne du service de reconnaissance, la veille attend 2 s au lieu de boucler à pleine vitesse.
- **Déclenchements involontaires** : les commandes locales exigent des mots entiers et une intention claire.
  - « stoppe la musique » ou « quitte Chrome » ne ferment plus JARVIS. Seuls « stop », « quitte », « au revoir », « éteins-toi »… dits seuls le ferment.
  - « chanson », « raison » ou « sont » ne touchent plus au volume (« son »).
  - « n'oublie pas… » n'efface plus la mémoire.
  - « capture » dans une phrase de code ne lance plus de capture d'écran (exemple : `capture = cv2.VideoCapture(0)`).
  - « je verrouille la porte » ne verrouille plus la session.
- **session.json** : il est écrit de façon atomique. Un crash pendant l'écriture ne remet plus le compteur de crashs à zéro.
- **Écriture JSON atomique renforcée** : chaque fil d'exécution a son propre fichier temporaire, avec `fsync` et nettoyage en cas d'échec.
- **Minuteur hors ligne** : il accepte les durées décimales (« 2,5 minutes »).

### jarvis_code.py
- **Fichiers sensibles** : la liste couvre maintenant `.env` et `*.env`, `*.pem`, `*.key`, `*.p8`, `id_rsa` et `id_ed25519`, `credentials*`, `*secrets*.json`, `*token*.json`, `.npmrc`, `.pypirc`, `.netrc`, `.git-credentials`, `*.ovpn`, `*.keystore`… ainsi que **tout `~/.jarvis`**, où `config.json` contient ta clé Groq. Ces fichiers ne sont plus jamais lus, listés (arborescence, liste de fichiers), cherchés, joints, encodés en image ou envoyés à l'IA.
- **Historique du Chat borné** (16 messages envoyés à l'IA) : avant, il grossissait sans limite. Le fil complet reste sauvegardé sur disque.
- Les identifiants de discussion sont vérifiés : aucun chemin du type `../` ne peut être utilisé.

### jarvis_pages.py
- **Projets** : les fichiers sensibles sont masqués dans l'arborescence et refusés si on tente de les ajouter au contexte.
- **Chat** : un fichier sensible joint est refusé avec un message clair. Avant, il était joint avec un avertissement et son nom partait quand même à l'IA.
- **Liens dans les réponses** : ils sont recolorés aux couleurs du HUD. Avant, ils étaient en bleu système, illisible sur fond sombre.
- **Une seule requête IA à la fois par page** : les clics répétés pendant une réponse sont ignorés.

### jarvis_gui.py
- **Plantages aléatoires** : les widgets ne sont plus modifiés depuis les threads d'écoute micro et de veille. La saisie est verrouillée par un signal Qt, exécuté dans le thread graphique.
- **Veille qui s'arrête seule** (micro débranché) : le bouton revient sur « Veille » avec un toast, au lieu de rester sur « Actif » alors que plus rien n'écoutait.
- **Double clic sur « Parler »** : il ne lance plus deux écoutes en parallèle.
- **Console** : une ligne « Toi > » ou système arrivant pendant l'effet machine à écrire ne s'insère plus au milieu de la phrase de JARVIS.
- **Toasts d'erreur** : les messages commençant par « Erreur » (micro, fichier refusé…) déclenchent un toast, même hors de la console.
- **Historique des commandes** : il est borné à 200 entrées.
- **Fluidité et CPU** :
  - fond hexagonal : les couches fixes sont mises en cache dans des images, et seule la bande de balayage est redessinée ;
  - globe central :
    - les ~500 arêtes sont dessinées par lots (8 tranches de profondeur au lieu d'un stylo par arête) ;
    - la couronne de graduations et les halos des nœuds sont mis en cache ;
    - l'animation passe à 30 img/s en veille ;
    - rien n'est dessiné quand la fenêtre est réduite.

### jarvis_theme.py
- La liste des polices du système est mise en cache : `QFontDatabase.families()` était appelée à chaque test.
- `police()` accepte les tailles décimales.
- `_alpha()` et `ca()` bornent l'opacité entre 0 et 255.

---

## Comportements modifiés (à savoir)
- **Quitter à la voix** : « stop », « quitte », « au revoir » ou « éteins-toi » doivent être dits **seuls** (éventuellement avec « Jarvis »).
- **Verrouiller** : dis « verrouille » seul, ou « verrouille la session / le PC / l'écran ».
- **Capture d'écran** : dis « fais une capture », « capture d'écran » ou « capture » seul.
- **Effacer la mémoire** : dis « oublie tout », « oublie » seul, ou « efface ta mémoire ».
- **Réglages** : un nouveau champ **Modèle de secours** apparaît. Le panneau est un peu plus haut.
- **Nouveaux réglages dans `config.json`**, ajoutés automatiquement : `modele_secours` et `budget_contexte_jetons`.
- **Messages d'erreur de l'IA** : ils commencent par « Erreur IA : … ».

## Vérifications faites
- Compilation et analyse statique (pyflakes) des 5 fichiers.
- Test automatique hors écran avec PySide6 et un faux client Groq. Il vérifie :
  - le streaming et l'arrêt ;
  - la bascule de secours et son toast, ainsi que le refus d'une clé invalide sans bascule ;
  - qu'un paramètre refusé n'est envoyé qu'une fois ;
  - le blocage des fichiers sensibles ;
  - l'enregistrement avec `.bak` et conservation des fins de ligne CRLF ;
  - les faux déclenchements de commandes ;
  - la sauvegarde, la réouverture, le renommage et l'export des discussions ;
  - le blocage du chemin `../` ;
  - le bouton Copier ;
  - la vue avant/après et Ctrl+Z ;
  - le rendu de chaque page dans les deux thèmes.
- **Non testable ici** : le micro, la voix et l'affichage réel sous Windows. Le test final se fait sur ton PC.

# Code tiers repris dans HAPPY

## OpenJarvis (Stanford Hazy Research / Scaling Intelligence Lab)

- Dépôt : https://github.com/open-jarvis/OpenJarvis (révision 6201505)
- Copyright 2025 The OpenJarvis Authors
- Licence : Apache License 2.0 (texte complet : `LICENCE_OpenJarvis_Apache-2.0.txt`)

Plusieurs morceaux d'OpenJarvis ont été repris, **adaptés et réécrits** (traduits, simplifiés, intégrés à l'architecture de HAPPY). Le code d'origine n'a pas été copié tel quel.

| Fichier HAPPY | Repris de (OpenJarvis) | Ce qui a été repris |
|---|---|---|
| `happy_google.py` | `connectors/oauth.py`, `connectors/google_auth.py`, `connectors/gmail.py`, `connectors/gcalendar.py` | Le flux OAuth avec un rappel local, le rafraîchissement du jeton sur une erreur 401, l'attente sur une limite de débit Google, la conversion HTML vers texte et le décodage des corps de mails |
| `happy_telegram.py` | `channels/telegram.py` | Le découpage à 4096 caractères, la liste des comptes autorisés et la gestion du conflit 409 entre deux instances |
| `happy_mcp.py` | `mcp/transport.py`, `mcp/client.py` | Les transports stdio (lecteur dédié, stderr vidé en continu, réponses associées par identifiant) et Streamable HTTP (session, flux SSE), ainsi que la poignée de main `initialize` |
| `happy_semantique.py` | `connectors/hybrid_search.py`, `connectors/chunker.py` | La fusion des classements par Reciprocal Rank Fusion et le découpage en passages qui se chevauchent |
| `happy_evolution.py` | `learning/learning_orchestrator.py`, `learning/agents/skill_discovery.py`, `learning/optimize/feedback/judge.py` | Idées seulement : la boucle trace → apprentissage → évaluation (une modification n'est gardée que si elle améliore les résultats), la découverte de séquences d'outils récurrentes et la notation des échanges par une IA |
| `happy_local.py` (v4.0) | Idées seulement | Le routage local d'abord / cloud au besoin, le journal des appels et l'apprentissage du routeur |

Les modifications appartiennent à l'auteur de HAPPY. Conformément à la licence Apache 2.0, ce fichier et le texte de la licence doivent accompagner toute redistribution de HAPPY.

## pyremoteplay (GPLv3) et PSNAWP (licence MIT)

`happy_ps5.py` parle à la PS5 et au compte PlayStation d'après deux projets libres. Le code a été réécrit pour HAPPY ; les constantes et l'ordre des échanges en viennent.

- **pyremoteplay 0.7.6** (https://github.com/ktnrg45/pyremoteplay), licence GNU GPL version 3, compatible avec l'AGPLv3 de HAPPY : l'association de la console, son allumage et sa mise en veille.
- **PSNAWP 3.1.0** (https://github.com/isFakeAccount/psnawp), licence MIT : l'ouverture du compte, la présence et la liste des jeux.

HAPPY n'est ni affilié à Sony ni approuvé par Sony. « PlayStation », « PS5 » et « Remote Play » sont des marques de Sony Interactive Entertainment.

## Mermaid (licence MIT)

`web/vendor/mermaid.min.js` est la bibliothèque **Mermaid 10.9.8** (mermaid-js, licence MIT), utilisée **telle quelle** pour dessiner dans le Chat IA les diagrammes écrits en texte (UML, MCD…). Le texte de sa licence est dans `web/vendor/mermaid.LICENSE.txt` et doit accompagner toute redistribution.

## js-aruco2 (licence MIT) et marqueurs AprilTag (licence BSD)

`web/vendor/aruco/aruco.mjs` réunit `src/cv.js` et `src/aruco.js` du paquet npm `js-aruco2` 2.0.0 (© Damiano Falcioni, © Juan Mellado, licence MIT), sans autre changement qu'une enveloppe pour les navigateurs. Il cherche les deux marqueurs de la tablette hologramme. Le texte de sa licence est dans `web/vendor/aruco/LICENSE.txt`. Les deux motifs viennent de la famille AprilTag 36h11 (APRIL Robotics Laboratory, université du Michigan, licence BSD à deux clauses).

## MediaPipe Tasks Vision (licence Apache 2.0)

`web/vendor/mediapipe/` (`vision_bundle.mjs` et `wasm/vision_wasm_internal.*` du paquet npm `@mediapipe/tasks-vision` 1.5.0, non modifiés) : © Google LLC, licence Apache 2.0, pour le suivi des mains dans la page de l'hologramme. La licence et la notice d'origine sont conservées dans le même dossier (`LICENSE`, `NOTICE`). Le modèle `hand_landmarker.task` est téléchargé au premier usage depuis les serveurs de Google, comme pour le suivi fait par le PC.

## three.js et ses chargeurs (licence MIT)

`web/vendor/three.module.min.js` (three.js r160) et `web/vendor/three-chargeurs/` (GLTFLoader, FBXLoader, STLLoader, OBJLoader, NURBSCurve, NURBSUtils, fflate et BufferGeometryUtils de three.js 0.160.0, seuls les chemins d'import adaptés) et `web/vendor/three-effets/` (EffectComposer, RenderPass, UnrealBloomPass, ShaderPass, CopyShader et leurs dépendances, même version, mêmes adaptations) : © 2010-2023 three.js authors, licence MIT. Le texte de la licence est dans `web/vendor/three.LICENSE.txt`.

Le chargeur KTX2 et ses utilitaires (`KTX2Loader.js`, `WorkerPool.js`, `ktx-parse.module.js`, `zstddec.module.js`) sont aussi issus de three.js r160 et couverts par sa licence MIT. `meshopt_decoder.module.js` est issu de meshoptimizer, copyright © 2016-2022 Arseny Kapoulkine, licence MIT (texte dans `web/vendor/meshopt.LICENSE.md`). Le transcodeur Basis Universal (`web/vendor/basis/`) est copyright © 2019-2026 Binomial LLC, licence Apache 2.0 ; les notices correspondantes sont conservées dans le même dossier.

## Polices de l'interface HUD du téléphone (SIL Open Font License 1.1)

`web/m/polices/` contient **Rajdhani** (© 2014 Indian Type Foundry) et **Share Tech Mono** (© 2012 Carrois Type Design, nom réservé « Share »), au format WOFF2, telles que distribuées par Google Fonts, sans modification. Elles sont servies par le PC lui-même (la page du téléphone n'accepte aucune ressource externe). Les textes de licence sont dans `web/m/polices/Rajdhani-OFL.txt` et `web/m/polices/ShareTechMono-OFL.txt`.

## Polices des modes de vie (SIL Open Font License 1.1)

`web/polices/` contient **IBM Plex Sans** (© 2019 IBM Corp.), **Atkinson Hyperlegible Next** (© 2020-2024 The Atkinson Hyperlegible Next Project Authors), **Nunito** (© 2014 The Nunito Project Authors) et **Literata** (© 2017 The Literata Project Authors), au format WOFF2 (caractères latins, graisse variable), telles que distribuées par Google Fonts dans les paquets npm `@fontsource-variable` 5.3.1, sans modification. Elles sont servies par le PC lui-même. Les textes de licence sont dans le même dossier (`IBMPlexSans-OFL.txt`, `AtkinsonHyperlegibleNext-OFL.txt`, `Nunito-OFL.txt`, `Literata-OFL.txt`) et doivent accompagner toute redistribution.

## Hologramme : modèles 3D

- Armure Mark VII (source des deux fichiers `IronMan-*-opt.glb` ci-dessous ; l'original FBX et ses textures ne sont plus livrés) : modèle fourni par l’utilisateur, attribué à jcp0072 (`@jordi_creates`) sur [CGTrader](https://www.cgtrader.com/free-3d-models/character/sci-fi-character/iron-man-mark-7-921b97bf-4e87-408e-99aa-6fc82c720e0a). La fiche demande un crédit.
- `web/modeles/IronMan-MarkII-opt.glb` : conversion optimisée en 50 sous-ensembles mobiles (142 619 triangles) du fichier argenté `Iron-Man+Reshade.blend` fourni par l’utilisateur. Le traitement gris de la matière est conservé et les textures PBR sont intégrées. Le modèle a été publié par CREATION-CREW sous le titre « Ironman 3d Model Free Download » sur [CGTrader](https://www.cgtrader.com/free-3d-models/character/sci-fi-character/ironman-3d-model-free-download) ; la fiche l’indique gratuit sous licence Royalty Free et demande de créditer le créateur.
- `web/modeles/IronMan-Reshade-opt.glb` : conversion optimisée avec la texture rouge et or d’origine. Ce modèle Mark VII est utilisé dans l’hologramme et l’armurerie du téléphone. La scène Blender contient un nom interne « mark 7 ».
- `web/modeles/drone-mavic-3.glb` : modèle « Mavic 3 Cine » par aurumjuda747, sous licence [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). Modèle source : [Sketchfab](https://sketchfab.com/3d-models/mavic-3-cine-60d4a042a6eb4a1e944b1af2d4e9368b) ; version GLB optimisée distribuée par [SceneView](https://github.com/sceneview/sceneview.github.io/blob/main/web-demo/models/dji_mavic_3_v2.glb). Le fichier du modèle n'est pas modifié ; HAPPY adapte son échelle et son apparence à l'écran holographique.
- `web/modeles/bras-industriel.glb` : « Industrial Robot Arm » par tevy.dev, sous licence [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Source : [tevy.dev](https://tevy.dev/models/robot-arm). HAPPY affiche la chaîne d'articulations du bras sans la cellule d'usine qui l'accompagne dans la scène d'origine.

### Modèles trouvés sur Internet et créés par HAPPY

- **Catalogue** (`web/modeles/catalogue3d.npz`) : noms, auteurs et licences de 268 110 modèles, tirés d'**Objaverse 1.0** (Allen Institute for AI, licence ODC-By 1.0, huggingface.co/datasets/allenai/objaverse). La description de l'apparence de chaque modèle vient de **Cap3D** (Tiange Luo et al., licence ODC-By 1.0, huggingface.co/datasets/tiange/Cap3D). `tests/outils/catalogue_3d.py` le refabrique. Aucun de ces modèles n'est livré avec HAPPY : ils sont téléchargés à la demande depuis Hugging Face.
- **Chaque modèle garde la licence de son auteur** (Sketchfab) : CC BY 4.0, CC BY-SA 4.0 ou CC0. Les licences qui interdisent l'usage commercial ou les modifications sont exclues du catalogue. HAPPY affiche l'auteur et la licence, avec un lien vers la page d'origine. Cite l'auteur si tu publies une image ou une impression du modèle.
- **Sketchfab en direct** (facultatif, avec ta clé) : les mots recherchés sont envoyés à Sketchfab. Seuls les modèles CC BY, CC BY-SA et CC0 téléchargeables sont proposés, avec leur auteur. Les conditions d'utilisation de Sketchfab s'appliquent.
- **Sculpture par IA** (facultative, avec ta clé NVIDIA) : service **TRELLIS** de Microsoft, hébergé par NVIDIA. La description de l'objet lui est envoyée ; ses conditions d'utilisation s'appliquent.

## Hologramme : images satellite et lieux

- **Images satellite** : service Esri World Imagery, gratuit pour un usage personnel non commercial, à condition d'afficher la source. L'hologramme affiche en permanence : « Images satellite : Esri, Maxar, Earthstar Geographics et la communauté des utilisateurs SIG · Powered by Esri ». Les tuiles ne sont gardées qu'en mémoire, pendant que HAPPY tourne, et ne sont pas exportées.
- **Recherche de lieux** : API de géocodage d'Open-Meteo (gratuite, sans clé ; données GeoNames, licence CC BY 4.0).

## Le point mis en scène : le globe

`web/terre.js` contient les terres émergées, un point par degré, tirées de **Natural Earth** 1:110m (domaine public) par **world-atlas** 2.0.2 (© 2013-2019 Michael Bostock, licence ISC).

## Musique de la présentation

`web/sons/atelier_rock.ogg` a été générée par une IA, **ACE-Step 1.5 XL Turbo** (ACE Studio et StepFun, modèle sous licence MIT, huggingface.co/ACE-Music/acestep-v15-xl-turbo-diffusers), puis montée et remise à niveau pour HAPPY. Aucun morceau existant ne lui a été donné en exemple. Si tu publies une vidéo avec cette musique, indique qu'elle est générée par IA.

## Reconnaissance de la voix

`happy_locuteurs.py` utilise **sherpa-onnx** (k2-fsa, licence Apache 2.0) et le modèle **TitaNet small** de NVIDIA NeMo (licence CC BY 4.0), converti par le projet sherpa-onnx et téléchargé au premier usage dans ~/.happy/modeles.

## Vidéos explicatives

La voix naturelle (`happy_pocket.py`, téléchargée une fois par langue) est **Pocket TTS** de Kyutai : code sous licence MIT, modèle sous licence **CC BY 4.0** (huggingface.co/kyutai/pocket-tts-without-voice-cloning). HAPPY le modifie après l'avoir reçu : poids passés sur 8 et 16 bits, calcul exporté en ONNX. Son usage interdit d'imiter la voix de quelqu'un sans son accord et de faire passer une voix générée pour vraie : les vidéos de HAPPY indiquent qu'elles sont générées par IA.

Voix utilisées : en français, un lecteur de livres audio du domaine public de **LibriVox** (locuteur 5790 du corpus **CML-TTS**, licence CC BY 4.0, repris par huggingface.co/kyutai/tts-voices) ; son empreinte a été calculée avec l'encodeur publié sous CC BY 4.0 par huggingface.co/zephxs/pocket-tts-onnx-fr-6l. En anglais, espagnol et allemand, le locuteur p259 du corpus **VCTK** (Université d'Édimbourg, licence CC BY 4.0), fourni avec le modèle.

`happy_explication.py` encode les vidéos avec **FFmpeg** (licence LGPL/GPL selon la compilation ; celle fournie par **imageio-ffmpeg**, licence BSD-2, inclut libx264 et relève donc de la GPL v3). FFmpeg est lancé comme programme séparé ; son code source est disponible sur ffmpeg.org.

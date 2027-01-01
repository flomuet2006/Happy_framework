"""
H.A.P.P.Y. -- MODÈLES 3D : CHERCHER, INSTALLER, CRÉER
======================================================
« Trouve-moi un modèle 3D de dragon », « crée une fusée en 3D », « ajoute des ailes au modèle fusée », « montre ma collection ».

  * CHERCHER : un catalogue de 268 000 modèles libres (web/modeles/catalogue3d.npz : Objaverse, des modèles publiés sur
    Sketchfab par leurs auteurs en licence Creative Commons). La recherche se fait sur le PC ; seul le modèle choisi est téléchargé.
  * CRÉER : l'IA écrit un plan pièce par pièce et happy_forge en fait un vrai modèle démontable, qu'on peut modifier ensuite.
    Avec une clé NVIDIA (page Mes IA), la « sculpture » TRELLIS fait les formes organiques qu'on ne peut pas assembler.
  * LA COLLECTION : le dossier Documents › HAPPY › Hologrammes, avec un fichier collection.json (auteur, licence, plan).

Un fichier téléchargé n'est gardé que si c'est un .glb complet et autonome ; un plan ne contient que des nombres. Rien n'est exécuté.
"""
import base64
import concurrent.futures
import hashlib
import itertools
import json
import math
import os
import re
import sys
import threading
import time
import unicodedata
import urllib.parse
import urllib.request

import happy_disque
import happy_forge
import happy_os

_core = None
MODELE_URL = "https://huggingface.co/datasets/allenai/objaverse/resolve/main/glbs/000-{lot:03d}/{uid}.glb"
APERCU_URL = "https://media.sketchfab.com/models/{uid}/thumbnails/{a}/{b}.{ext}"
FICHE_URL = "https://api.sketchfab.com/v3/models/{uid}"
PAGE_URL = "https://sketchfab.com/3d-models/{uid}"
LICENCES = ["CC BY 4.0", "CC BY-SA 4.0", "CC0 (domaine public)"]
TRELLIS = "https://ai.api.nvidia.com/v1/genai/microsoft/trellis"
TRELLIS_SUIVI = "https://api.nvcf.nvidia.com/v2/nvcf/pexec/status/"
OCTETS_MAX = 40_000_000
# Les modèles livrés avec HAPPY, dessinés par la page de l'hologramme
INTEGRES = [("reacteur", "Réacteur"), ("mark2", "Iron Man Mark II"), ("mark7", "Iron Man Mark VII"), ("drone", "Drone"), ("bras", "Bras robotique"),
            ("moteur", "Moteur"), ("chasseur", "Chasseur"), ("turbine", "Turbine"), ("satellite", "Satellite"), ("adn", "ADN")]

_verrou = threading.RLock()
_cat = {"d": None, "t": 0.0, "minuteur": None}
_travail = {"en_cours": None, "dernier": None}
_suite = {"t": 0.0, "demande": "", "reste": [], "fichier": ""}       # la dernière recherche, pour « un autre »
_directs, _direct_requetes = {}, {}     # Sketchfab en direct : identifiant -> (fiche, photo) ; recherche -> (heure, fiches)
_attente = {"sketchfab": 0.0}
_idees = {}                       # sujet -> recherches liées
_requetes = {}                    # demande en français -> mots anglais déjà trouvés


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn").replace("’", "'").replace("œ", "oe").replace("æ", "ae")).strip()


# ============================================================ le catalogue : chargé à la première recherche, rendu après 10 minutes
def _catalogue() -> dict:
    with _verrou:
        if _cat["d"] is None:
            import numpy as np
            chemin = os.path.join(getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__)), "web", "modeles", "catalogue3d.npz")
            if not os.path.isfile(chemin):                         # code pris sur GitHub : le catalogue n'est que dans l'installeur
                return {}
            with np.load(chemin, allow_pickle=False) as z:
                d = {c: z[c] for c in z.files}
            for c in ("nom", "auteur", "vignette"):
                d[c] = d[c].tobytes().decode("utf-8").split("\n")
            d["texte"] = b"\n" + d["texte"].tobytes() + b"\n"     # une ligne par modèle : « nom | étiquette | mots-clés | à quoi il ressemble »
            brut = np.frombuffer(d["texte"], np.uint8)
            d["debuts"] = np.flatnonzero(brut == 10)[:-1]
            d["barres"] = np.flatnonzero(brut == 124).reshape(-1, 3)
            _cat["d"] = d
        _cat["t"] = time.time()
        if _cat["minuteur"] is None:
            _cat["minuteur"] = threading.Timer(600, _liberer)
            _cat["minuteur"].daemon = True
            _cat["minuteur"].start()
        return _cat["d"]


def _liberer():
    with _verrou:
        _cat["minuteur"] = None
        if time.time() - _cat["t"] > 590:
            _cat["d"] = None
        elif _cat["d"] is not None:
            _cat["minuteur"] = threading.Timer(600, _liberer)
            _cat["minuteur"].daemon = True
            _cat["minuteur"].start()


def _mots(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _norm(t)).strip()


# ============================================================ du français à l'anglais (les modèles sont décrits en anglais)
_LEXIQUE = dict(x.split("=") for x in re.sub(r"\s*\n\s*", ";", """
chat=cat;chien=dog;cheval=horse;loup=wolf;ours=bear;lion=lion;tigre=tiger;oiseau=bird;aigle=eagle;hibou=owl;chouette=owl;poisson=fish;requin=shark;baleine=whale
dauphin=dolphin;serpent=snake;araignee=spider;papillon=butterfly;abeille=bee;fourmi=ant;souris=mouse;lapin=rabbit;renard=fox;singe=monkey;gorille=gorilla;elephant=elephant
girafe=giraffe;vache=cow;cochon=pig;mouton=sheep;poule=chicken;coq=rooster;canard=duck;grenouille=frog;tortue=turtle;crocodile=crocodile;dinosaure=dinosaur;dragon=dragon
licorne=unicorn;pieuvre=octopus;meduse=jellyfish;crabe=crab;scorpion=scorpion;corbeau=raven;pingouin=penguin;panda=panda;cerf=deer;dino=dinosaur;tyrannosaure=tyrannosaurus
voiture=car;camion=truck;moto=motorcycle;velo=bicycle;bus=bus;train=train;locomotive=locomotive;avion=airplane;helicoptere=helicopter;fusee=rocket;navette=shuttle
bateau=boat;navire=ship;voilier=sailboat;sous marin=submarine;tracteur=tractor;char=tank;tank=tank;ambulance=ambulance;scooter=scooter;soucoupe=ufo;ovni=ufo;vaisseau=spaceship
vaisseau spatial=spaceship;station spatiale=space station;satellite=satellite;planete=planet;terre=earth;lune=moon;mars=mars planet;soleil=sun;astronaute=astronaut;telescope=telescope
robot=robot;drone=drone;moteur=engine;turbine=turbine;engrenage=gear;ordinateur=computer;ordinateur portable=laptop;clavier=keyboard;ecran=monitor;telephone=phone;casque=helmet
casque audio=headphones;appareil photo=camera;camera=camera;montre=watch;horloge=clock;lampe=lamp;ampoule=light bulb;television=television;radio=radio;console=console;manette=gamepad
maison=house;chateau=castle;tour=tower;tour eiffel=eiffel tower;immeuble=building;gratte ciel=skyscraper;eglise=church;cathedrale=cathedral;temple=temple;pont=bridge;phare=lighthouse
moulin=windmill;pyramide=pyramid;statue=statue;colonne=column;cabane=cabin;ville=city;usine=factory;gare=station;stade=stadium;piscine=pool;porte=door;fenetre=window
chaise=chair;table=table;bureau=desk;lit=bed;canape=sofa;fauteuil=armchair;armoire=wardrobe;etagere=shelf;tabouret=stool;tapis=rug;vase=vase;miroir=mirror;tasse=cup;verre=glass
bouteille=bottle;assiette=plate;fourchette=fork;couteau=knife;cuillere=spoon;theiere=teapot;cafetiere=coffee maker;four=oven;frigo=refrigerator;refrigerateur=refrigerator;ventilateur=fan
arbre=tree;fleur=flower;rose=rose;plante=plant;cactus=cactus;champignon=mushroom;montagne=mountain;rocher=rock;pierre=stone;volcan=volcano;ile=island;foret=forest;sapin=pine tree
palmier=palm tree;feuille=leaf;herbe=grass;nuage=cloud;pomme=apple;banane=banana;orange=orange;fraise=strawberry;citron=lemon;pasteque=watermelon;pain=bread;gateau=cake;burger=burger
pizza=pizza;glace=ice cream;donut=donut;fromage=cheese;oeuf=egg;sushi=sushi;cafe=coffee;biere=beer
epee=sword;bouclier=shield;hache=axe;arc=bow;fleche=arrow;lance=spear;marteau=hammer;pistolet=pistol;fusil=rifle;canon=cannon;armure=armor;couronne=crown;poignard=dagger;sabre=katana
sabre laser=lightsaber;chevalier=knight;samourai=samurai;ninja=ninja;pirate=pirate;sorcier=wizard;roi=king;reine=queen;soldat=soldier;viking=viking;zombie=zombie;squelette=skeleton
crane=skull;main=hand;coeur=heart;cerveau=brain;oeil=eye;dent=tooth;os=bone;poumon=lung;poumons=lungs;corps humain=human body;homme=man;femme=woman;enfant=child;bebe=baby;visage=face
tete=head;ange=angel;demon=demon;monstre=monster;extraterrestre=alien;fantome=ghost;sirene=mermaid;fee=fairy;gobelin=goblin;geant=giant;adn=dna;atome=atom;molecule=molecule
guitare=guitar;piano=piano;violon=violin;batterie=drums;trompette=trumpet;micro=microphone;tambour=drum;saxophone=saxophone;flute=flute;harpe=harp
humain=human;humaine=human;electrique=electric;acoustique=acoustic;fer=iron;bois=wooden;trone de fer=iron throne;moteur de voiture=car engine;moteur v8=v8 engine;medieval=medieval
ballon=ball;ballon de foot=soccer ball;ballon de basket=basketball;raquette=racket;planche=board;skateboard=skateboard;trophee=trophy;medaille=medal;chaussure=shoe;basket=sneaker
baskets=sneakers;botte=boot;chapeau=hat;casquette=cap;sac=bag;sac a dos=backpack;lunettes=glasses;bague=ring;collier=necklace;chemise=shirt;veste=jacket;masque=mask;parapluie=umbrella
livre=book;crayon=pencil;stylo=pen;cle=key;cadenas=lock;coffre=chest;coffre au tresor=treasure chest;boite=box;tonneau=barrel;panier=basket;bougie=candle;lanterne=lantern;torche=torch
ancre=anchor;boussole=compass;sablier=hourglass;balance=scale;outil=tool;tournevis=screwdriver;scie=saw;perceuse=drill;echelle=ladder;roue=wheel;pneu=tire;volant=steering wheel
echiquier=chess board;echecs=chess;puzzle=puzzle;jouet=toy;ours en peluche=teddy bear;poupee=doll;cadeau=gift;sapin de noel=christmas tree;pere noel=santa claus
bonhomme de neige=snowman;citrouille=pumpkin;feu=fire;eau=water;diamant=diamond;cristal=crystal;or=gold;tresor=treasure;portail=portal;trone=throne;fontaine=fountain;banc=bench
rouge=red;bleu=blue;vert=green;noir=black;blanc=white;jaune=yellow;petit=small;grand=big;vieux=old;vieille=old;ancien=ancient;ancienne=ancient;futuriste=futuristic;medieval=medieval
medievale=medieval;spatial=space;spatiale=space;volant=flying;geante=giant;japonais=japanese;japonaise=japanese;romain=roman;grec=greek;egyptien=egyptian;de course=racing;de sport=sports
""".strip()).split(";"))
_VIDES = set("le la les l un une des du de d au aux a en et avec pour mon ma mes ton ta tes son sa ses ce cette modele modeles 3d objet hologramme beau belle joli jolie style genre sur dans qui".split())


def _vers_anglais(demande: str) -> tuple:
    """(mots anglais, tout est connu ?) avec le petit lexique : les expressions les plus longues d'abord."""
    mots, sortie, connu, i = _mots(demande).split(), [], True, 0
    while i < len(mots):
        for n in (4, 3, 2, 1):
            bout = " ".join(mots[i:i + n])
            seul = bout if bout in _LEXIQUE else re.sub(r"s\b", "", bout)
            if len(mots) - i >= n and (seul in _LEXIQUE) and not (n == 1 and bout in _VIDES):
                sortie.append(_LEXIQUE[seul])
                i += n
                break
        else:
            if mots[i] not in _VIDES:
                sortie.append(mots[i])
                connu = connu and mots[i].isdigit()
            i += 1
    return " ".join(sortie), connu and bool(sortie)


def _demander_ia(consigne: str, texte: str, jetons: int = 400) -> str:
    rep, _m = _core.creer_completion(_core.MODELE_IA, [{"role": "system", "content": consigne}, {"role": "user", "content": texte[:400]}],
                                     max_tokens=jetons, temperature=0.1, optionnels={"reasoning_effort": "low"}, description="Modèles 3D : mots de recherche")
    return re.sub(r"<think>.*?</think>", "", rep.choices[0].message.content or "", flags=re.S).strip()


def requetes(demande: str) -> list:
    """Les recherches à faire en anglais, de la plus précise à la plus large."""
    cle = _mots(demande)
    if cle in _requetes:
        return _requetes[cle]
    anglais, connu = _vers_anglais(demande)
    liste, brut = [anglais] if anglais else [], " ".join(m for m in cle.split() if m not in _VIDES)
    if not connu and cle:
        try:
            r = _demander_ia("Tu traduis la demande d'un modèle 3D en mots de recherche anglais pour une bibliothèque de modèles. Réponds par 1 à 3 "
                             "recherches de 1 à 4 mots, de la plus précise à la plus large, séparées par des points-virgules. Garde les noms propres. "
                             "Rien d'autre.", demande)
            ia = [x for x in (_mots(p) for p in re.split(r"[;\n]", r)) if x and len(x.split()) <= 5][:3]
            if ia:
                liste = ia + liste
                _requetes[cle] = liste = list(dict.fromkeys(liste + [brut]))
        except Exception:
            _core.logger.info("Modèles 3D : IA indisponible, recherche avec les mots tels quels.")
    return list(dict.fromkeys(x for x in liste + [brut] if x))


# ============================================================ version du Microsoft Store : ni sang, ni nudité, même dans une statue
_SANG = re.compile(r"\b(?:blood(?:y|ied|stain\w*|bath|shed|soaked|splatter\w*)?|gor[ey]|corpses?|cadavers?|carcass(?:es)?|dead bod(?:y|ies)|severed|decapitat\w*|behead\w*|dismember\w*|mutilat\w*|"
                   r"disembowel\w*|impaled?|entrails|guts|viscera\w*|intestin\w*|flayed|skinned (?:man|human|body|head)|massacre\w*|slaughter\w*|tortur\w*|guillotin\w*|wounds|wounded|zombies?|undead)\b")
_ETUDE = re.compile(r"\b(?:anatom\w*|medic(?:al|ine)|biolog\w*|histolog\w*|surg(?:ery|ical)|blood (?:cells?|vessels?|pressure|bank|donat\w*|moon|orange|types?|sugar|test)|red blood|white blood)\b")
_NU = re.compile(r"\b(?:nud(?:e|es|ity|ist)|naked|topless|undress\w*|bare (?:breast\w*|chest\w*|butt\w*)|breasts?|boobs?|nipples?|buttocks?|sex|sexy|sexual\w*|erotic\w*|porn\w*|hentai|nsfw|lewd|lingerie|underwear|"
                 r"bikinis?|thongs?|stripper\w*|pin ?up|fetish\w*|bdsm|genital\w*|penis|phall\w*|vagina\w*|aphrodite)\b|^(?!.*\b(?:planets?|solar|mars|jupiter|nasa|space|flytrap|fly trap)\b).*\bvenus\b")


def _ecarte(texte: str) -> bool:
    """Dans la version du Store, ce modèle est-il mis de côté ? L'anatomie et la médecine restent, pour réviser."""
    if not happy_os.paquet_store():
        return False
    t = _mots(texte)
    return bool(_NU.search(t) or _SANG.search(t) and not _ETUDE.search(t))


def _ligne_ecartee(d: dict, i: int) -> bool:
    if not happy_os.paquet_store():
        return False
    debut = int(d["debuts"][i]) + 1
    return _ecarte(d["nom"][i] + " " + d["texte"][debut:d["texte"].index(b"\n", debut)].decode("utf-8", "ignore"))


# ============================================================ chercher
_LOURDS = re.compile(r" (?:pack|set|collection|scene|diorama|environment|bundle|assets|level|kit) ")


def _presence(d: dict, mot: str):
    """(les modèles dont le texte contient ce mot, au singulier ou au pluriel, et ce que vaut l'endroit : nom, étiquette, mots-clés, apparence)."""
    import numpy as np
    formes = {mot, mot + "s" if not mot.endswith("s") else mot[:-1]}
    ou = np.sort(np.array([m.start() for f in formes if f for m in re.finditer(re.escape(f" {f} ".encode()), d["texte"])], np.int64))
    if not len(ou):
        return ou, ou.astype(np.float64)
    lignes = np.searchsorted(d["debuts"], ou, "right") - 1
    lignes, premiers = np.unique(lignes, return_index=True)      # le premier endroit est le meilleur
    return lignes, np.array([10.0, 9.0, 4.0, 3.0])[(ou[premiers, None] > d["barres"][lignes]).sum(1)]


def _chercher_mots(d: dict, requete: str, tous: bool, combien: int) -> list:
    import numpy as np
    mots = [m for m in dict.fromkeys(requete.split()) if m not in ("the", "a", "of", "and")]
    if not mots:
        return []
    n = len(d["debuts"])
    note, trouves = np.zeros(n), np.zeros(n, np.int16)
    for m in mots:
        lignes, valeur = _presence(d, m)
        note[lignes] += valeur
        trouves[lignes] += 1
    ids = np.flatnonzero(trouves >= (len(mots) if tous else 1))
    if not len(ids):
        return []
    note = note[ids] / len(mots) + 2.2 * np.log10(1 + d["aime"][ids]) + 1.2 * np.minimum(4.5, np.log10(d["faces"][ids]))   # aimé, et détaillé
    note -= 1.5 * (d["faces"][ids] > 120_000)
    # Le nom se lit seulement pour les mieux placés : les bonus ci-dessous ajoutent 7 points au plus, et le rayon 6.
    garde = np.argsort(-note, kind="stable")[:3000]
    ids, note = ids[garde], note[garde]
    phrase, lourd = " ".join(mots), bool(_LOURDS.search(f" {requete} "))
    for k, i in enumerate(ids):
        nom = _mots(d["nom"][i])
        if phrase in nom:
            note[k] += 3
        mots_nom = nom.split()
        note[k] += 4 * sum(1 for m in mots_nom if m in mots or m.rstrip("s") in mots) / max(len(mots_nom), 1)
        if not lourd and _LOURDS.search(f" {nom} "):
            note[k] -= 4
    # « dragon » : un vase nommé Dragon est rangé dans le patrimoine, les dragons dans les créatures. Le rayon où l'on en trouve
    # le plus est le bon, on y prend d'abord.
    cat = d["categorie"][ids]
    rayons = np.bincount(cat[(note > 10) & (cat >= 0)], minlength=64)
    note += np.where(cat >= 0, 6 * rayons[cat] / max(1, int((note > 10).sum())), 0)
    ordre = np.argsort(-note, kind="stable")[:combien]
    return [(float(note[k]), int(ids[k])) for k in ordre]


def _fiche(d: dict, i: int) -> dict:
    uid = d["uid"][i].tobytes().hex()
    return {"id": uid, "nom": d["nom"][i], "auteur": d["auteur"][i], "licence": LICENCES[int(d["licence"][i])], "faces": int(d["faces"][i]),
            "ko": int(d["ko"][i]), "aime": int(d["aime"][i]), "lien": PAGE_URL.format(uid=uid), "apercu": True}


def chercher(demande: str, combien: int = 24, idees: list = ()) -> list:
    """Les meilleurs modèles du catalogue pour cette demande, en français ou en anglais. `idees` : recherches liées, glissées entre les
    résultats (« iron man » → « arc reactor », « war machine »), pour trouver ce qui ne porte pas le nom demandé."""
    d, vus = _catalogue(), set()
    liste = requetes(demande)

    def prendre(recherches, tous, maxi):
        sortie = []
        for r in recherches if d else ():
            for _note, i in _chercher_mots(d, r, tous, combien * 2):
                cle = (d["nom"][i].lower(), d["auteur"][i])
                if cle not in vus and len(sortie) < maxi and not _ligne_ecartee(d, i):
                    vus.add(cle)
                    sortie.append(_fiche(d, i))
        return sortie
    lignes = {}                                                    # recherches en direct chez Sketchfab, toutes en même temps
    if sketchfab_connecte() and liste:
        voulues = [liste[0]] + list(idees)[:4]
        with concurrent.futures.ThreadPoolExecutor(5) as ex:
            lignes = dict(zip(voulues, ex.map(_chercher_sketchfab, voulues)))
    directs = _meler(prendre(_formes(liste), True, combien) or ([] if lignes.get(liste[0] if liste else "") else prendre(liste, False, combien)), lignes.get(liste[0] if liste else "", []))
    colle = lambda t: _mots(t).replace(" ", "")
    lies = [[f for f in _meler(prendre(_formes([r]), True, 12), lignes.get(r, [])) if colle(r) in colle(f["nom"])][:3] for r in idees]      # une idée doit se lire dans le nom
    lies = [l[k] for k in range(3) for l in lies if len(l) > k]
    if not lies:
        return directs[:combien]
    sortie = []
    while (directs or lies) and len(sortie) < combien:             # deux résultats directs, une idée liée
        sortie += directs[:2] + lies[:1]
        directs, lies = directs[2:], lies[1:]
    return sortie[:combien]


def _meler(a: list, b: list) -> list:
    """Un résultat du catalogue, un résultat en direct, sans doublon."""
    vus, sortie = set(), []
    for f in (x for paire in itertools.zip_longest(a, b) for x in paire if x):
        if f["id"] not in vus and (f["nom"].lower(), f["auteur"]) not in vus:
            vus |= {f["id"], (f["nom"].lower(), f["auteur"])}
            sortie.append(f)
    return sortie


def _formes(liste: list) -> list:
    """« iron man » s'écrit aussi « ironman » dans bien des noms."""
    return list(dict.fromkeys(liste + [r.replace(" ", "") for r in liste if len(r.split()) == 2]))


def idees(sujet: str) -> list:
    """Ce qui va avec un sujet sans en porter le nom, demandé à ton IA. Sans IA : rien, la recherche directe suffit."""
    cle = _mots(sujet)
    if cle not in _idees:
        try:
            r = _demander_ia("On cherche des modèles 3D sur un sujet. Donne 10 recherches en anglais, de 1 à 3 mots, sur ce qui va avec ce sujet sans en porter "
                             "le nom : personnages, variantes, objets, véhicules, lieux précis et connus. Séparées par des points-virgules, rien d'autre.", sujet, 700)
            _idees[cle] = list(dict.fromkeys(x for x in (_mots(p) for p in re.split(r"[;\n]", r)) if len(x) > 2 and len(x.split()) <= 4 and x != cle))[:10]
        except Exception:
            _core.logger.info("Modèles 3D : IA indisponible, recherche sans les idées liées.")
            return []
    return _idees[cle]


def _ligne(ident: str) -> int:
    d, ident = _catalogue(), str(ident)
    k = d["uid"].tobytes().find(bytes.fromhex(ident)) if re.fullmatch(r"[0-9a-f]{32}", ident) else -1
    if k < 0 or k % 16 or _ligne_ecartee(d, k // 16):
        raise LookupError("ce modèle n'est pas dans le catalogue")
    return k // 16


def apercu(ident: str) -> tuple:
    """(image, type) : la photo du modèle. L'adresse vient du catalogue, ou de Sketchfab pour les modèles moins connus, jamais de la page."""
    if ident in _directs:
        return _image(_directs[ident][1])
    i, d = _ligne(ident), _catalogue()
    v = d["vignette"][i] if i < len(d["vignette"]) else ""
    if v:
        ids = base64.urlsafe_b64decode(v.rstrip("!") + "=" * (-len(v.rstrip("!")) % 4)).hex()
        url = APERCU_URL.format(uid=ident, a=ids[:32], b=ids[32:], ext="png" if v.endswith("!") else "jpeg")
    else:
        images = json.loads(_telecharger(FICHE_URL.format(uid=ident), 1_000_000, 10)).get("thumbnails", {}).get("images", [])
        url = next((x["url"] for x in sorted(images, key=lambda x: abs(x["width"] - 400)) if x["url"].startswith("https://media.sketchfab.com/")), "")
    return _image(url)


def _image(url: str) -> tuple:
    if not url:
        raise LookupError("pas d'aperçu")
    return _telecharger(url, 3_000_000, 15), "image/png" if url.endswith("png") else "image/jpeg"


def _telecharger(url: str, maxi: int, delai: int = 60, suivi=None) -> bytes:
    recu = bytearray()
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "HAPPY"}), timeout=delai) as r:
        total = int(r.headers.get("Content-Length") or 0)
        while True:
            bloc = r.read(1 << 17)
            if not bloc:
                break
            recu += bloc
            if len(recu) > maxi:
                raise ValueError("le fichier est trop gros")
            if suivi and total:
                suivi(min(99, 100 * len(recu) // total))
    if total and len(recu) != total:
        raise ValueError("le téléchargement a été coupé")
    return bytes(recu)


# ============================================================ Sketchfab en direct (facultatif, avec ta clé gratuite) : les modèles récents
def sketchfab_connecte() -> bool:
    return bool(_core.CONFIG.get("sketchfab_cle"))


def _sketchfab(chemin: str, delai: int = 12, cle: str = "", **q) -> dict:
    url = f"https://api.sketchfab.com/v3/{chemin}" + ("?" + urllib.parse.urlencode(q) if q else "")
    entetes = {"User-Agent": "HAPPY", "Accept": "application/json", "Authorization": "Token " + (cle or _core.CONFIG.get("sketchfab_cle") or "")}
    with urllib.request.urlopen(urllib.request.Request(url, headers=entetes), timeout=delai) as r:
        return json.loads(r.read(6_000_000))


def _licence_sketchfab(l) -> str:
    """Les mêmes licences que le catalogue ; "" pour les autres (usage non commercial, modification interdite, usage éditorial)."""
    n = _mots(l.get("label") or l.get("slug") or "" if isinstance(l, dict) else l)
    if n in ("cc attribution", "by"):
        return LICENCES[0]
    if n in ("cc attribution sharealike", "by sa"):
        return LICENCES[1]
    return LICENCES[2] if n.startswith("cc0") else ""


def _chercher_sketchfab(requete: str) -> list:
    """Une panne ici ne casse jamais la recherche : il reste le catalogue."""
    if (requete in _direct_requetes) and time.time() - _direct_requetes[requete][0] < 900:
        return _direct_requetes[requete][1]
    try:
        brut = []
        for debut in (0, 24):                                      # 24 modèles par page, pas plus
            page = _sketchfab("search", type="models", q=requete, downloadable="true", max_face_count=300_000, count=24, archives_flavours="false", **({"cursor": debut} if debut else {}))
            brut += page.get("results") or []
            if not page.get("next"):
                break
    except Exception as e:
        _core.logger.info("Modèles 3D : Sketchfab ne répond pas (%s).", _panne(e))
        return []
    sortie = []
    for v in brut:
        licence, uid = _licence_sketchfab(v.get("license")), str(v.get("uid"))
        if not licence or v.get("isAgeRestricted") or v.get("isDownloadable") is False or not re.fullmatch(r"[0-9a-f]{32}", uid):
            continue
        if _ecarte(" ".join([str(v.get("name") or ""), *(str(x.get("name") or "") for x in v.get("tags") or []), str(v.get("description") or "")])):
            continue
        ko = int(((v.get("archives") or {}).get("glb") or {}).get("size") or 0) // 1024
        if ko * 1024 > OCTETS_MAX:
            continue
        images = [x for x in (v.get("thumbnails") or {}).get("images") or [] if str(x.get("url")).startswith("https://media.sketchfab.com/")]
        qui = v.get("user") or {}
        f = {"id": uid, "nom": re.sub(r"\s+", " ", str(v.get("name") or "")).strip()[:70] or "Sketchfab", "auteur": str(qui.get("displayName") or qui.get("username") or "?")[:40], "licence": licence,
             "faces": int(v.get("faceCount") or 0), "ko": ko, "aime": int(v.get("likeCount") or 0), "lien": PAGE_URL.format(uid=uid), "apercu": bool(images), "direct": True}
        _directs[uid] = (f, min(images, key=lambda x: abs((x.get("width") or 0) - 400))["url"] if images else "")
        sortie.append(f)
    _direct_requetes[requete] = (time.time(), sortie)
    return sortie


def _adresse_sketchfab(uid: str) -> str:
    """L'adresse temporaire du fichier. Un refus pour CE modèle le fait sauter, le suivant est essayé."""
    import urllib.error
    if time.time() < _attente["sketchfab"]:
        raise ValueError("Sketchfab demande d'attendre un peu avant d'autres téléchargements")
    try:
        url = str((_sketchfab(f"models/{uid}/download").get("glb") or {}).get("url") or "")
    except urllib.error.HTTPError as e:
        if e.code == 429:
            _attente["sketchfab"] = time.time() + 300        # on n'insiste pas
        raise ValueError("Sketchfab refuse ta clé : vérifie-la dans les réglages de la page Hologramme" if e.code == 401 else
                         "Sketchfab demande d'attendre un peu avant d'autres téléchargements" if e.code == 429 else "Sketchfab ne laisse pas télécharger ce modèle")
    if not url.startswith("https://"):
        raise ValueError("Sketchfab ne laisse pas télécharger ce modèle")
    return url


def connecter_sketchfab(cle: str) -> dict:
    """Essaie la clé avant de la garder (rangée au coffre avec les autres, voir happy_secrets). Vide : on l'oublie."""
    import urllib.error
    cle = cle.strip()
    if cle:
        if not re.fullmatch(r"[A-Za-z0-9]{20,80}", cle):
            return {"ok": False, "message": "Cette clé n'a pas la bonne forme. Copie le « API token » en entier."}
        try:
            _sketchfab("me", cle=cle)
        except urllib.error.HTTPError as e:
            return {"ok": False, "message": "Sketchfab refuse cette clé." if e.code in (401, 403) else f"Sketchfab : {_panne(e)}."}
        except OSError as e:
            return {"ok": False, "message": f"Sketchfab : {_panne(e)}."}
    _core.CONFIG["sketchfab_cle"] = cle
    _core.sauvegarder_config()
    _direct_requetes.clear()
    return {"ok": True, "message": "Sketchfab est connecté : je cherche aussi parmi les modèles récents." if cle else "Sketchfab est déconnecté, ta clé est effacée."}


# ============================================================ la collection
def _dossier() -> str:
    import happy_hologramme
    return happy_hologramme.dossier_modeles()


def _fiches() -> dict:
    return happy_disque.lire_json(os.path.join(_dossier(), "collection.json"), {}, dict)


def _garder_fiches(d: dict):
    happy_disque.ecrire_json(os.path.join(_dossier(), "collection.json"), d, indent=1)


def _nom_fichier(nom: str) -> str:
    propre = re.sub(r"\s+", " ", re.sub(r"[^\w\s().+'-]", " ", str(nom))).strip(" .")[:60].strip(" .") or "Modèle"
    if re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", propre):
        propre = "Modèle " + propre
    pris = {f.lower() for f in os.listdir(_dossier())}
    essai, n = propre + ".glb", 1
    while essai.lower() in pris:
        n += 1
        essai = f"{propre} {n}.glb"
    return essai


def _ranger(donnees: bytes, nom: str, fiche: dict, fichier: str = "") -> str:
    """Écrit le modèle dans la collection ; `fichier` : remplace ce modèle-là (modification)."""
    with _verrou:
        fichier = fichier or _nom_fichier(nom)
        chemin = os.path.join(_dossier(), fichier)
        with open(chemin + ".part", "wb") as f:
            f.write(donnees)
        os.replace(chemin + ".part", chemin)
        d = _fiches()
        d[fichier] = {**fiche, "nom": nom, "date": time.strftime("%Y-%m-%d")}
        _garder_fiches(d)
        _oublier_vignette(fichier)
    return fichier


def collection() -> list:
    """Tous les modèles : ceux de HAPPY, puis les tiens, du plus récent au plus ancien."""
    import happy_hologramme
    d, base, miens = _fiches(), _dossier(), []
    for f in happy_hologramme.modeles():
        try:
            s = os.stat(os.path.join(base, f))
        except OSError:
            continue
        i = d.get(f) or {}
        miens.append({"fichier": f, "nom": i.get("nom") or os.path.splitext(f)[0], "type": i.get("type") or "fichier", "auteur": i.get("auteur", ""),
                      "licence": i.get("licence", ""), "lien": i.get("lien", ""), "faces": i.get("faces", 0), "pieces": i.get("pieces", 0), "ko": s.st_size // 1024,
                      "modifiable": bool(i.get("plan")), "vignette": int(os.path.getmtime(_vignette(f))) if os.path.isfile(_vignette(f)) else 0, "t": s.st_mtime})
    miens.sort(key=lambda m: -m["t"])
    return [{"fichier": k, "nom": n, "type": "happy", "vignette": 1} for k, n in INTEGRES] + miens


def _vignette(fichier: str) -> str:
    return os.path.join(_core.DOSSIER_DONNEES, "holo_vignettes", hashlib.sha1(fichier.encode()).hexdigest()[:20] + ".webp")


def _oublier_vignette(fichier: str):
    """Le fichier a changé ou n'est plus là : son image et le nom de ses pièces ne valent plus."""
    import happy_pieces
    happy_pieces.oublier(fichier)
    try:
        os.remove(_vignette(fichier))
    except OSError:
        pass


def garder_vignette(fichier: str, image: str):
    """La page a dessiné le modèle : son image sert ensuite au présentoir et à la collection."""
    import happy_hologramme
    if not happy_hologramme.chemin_modele(fichier):
        return
    b = base64.b64decode(re.sub(r"^data:image/webp;base64,", "", str(image)), validate=True)
    if len(b) > 150_000 or b[:4] != b"RIFF" or b[8:12] != b"WEBP":
        return
    os.makedirs(os.path.dirname(_vignette(fichier)), exist_ok=True)
    with open(_vignette(fichier), "wb") as f:
        f.write(b)


def trouver(nom: str) -> dict:
    """Le modèle de la collection qui correspond à ce nom (dit à la voix), ou None."""
    n = _mots(re.sub(r"^(?:le |la |les |l'|un |une |mon |ma |mes |ton |ta |du |de la |de |d')+", "", _norm(nom)))
    if not n:
        return None
    d, tous = _fiches(), collection()
    noms = [(m, {_mots(m["nom"]), _mots(os.path.splitext(m["fichier"])[0]), _mots((d.get(m["fichier"]) or {}).get("demande", ""))} - {""}) for m in tous]
    miens = noms[len(INTEGRES):] + noms[:len(INTEGRES)]
    for test in (lambda x: x == n, lambda x: f" {n} " in f" {x} ", lambda x: len(x) > 3 and f" {x} " in f" {n} "):
        for m, l in miens:
            if any(test(x) for x in l):
                return m
    return None


def supprimer(fichier: str) -> str:
    import happy_hologramme
    chemin = happy_hologramme.chemin_modele(fichier)
    if not chemin:
        return "Ce modèle n'est plus là."
    with _verrou:
        os.remove(chemin)
        d = _fiches()
        nom = (d.pop(os.path.basename(chemin), None) or {}).get("nom") or os.path.splitext(fichier)[0]
        _garder_fiches(d)
        _oublier_vignette(os.path.basename(chemin))
    return f"« {nom} » est supprimé."


def renommer(fichier: str, nom: str) -> str:
    nom = re.sub(r"\s+", " ", str(nom or "")).strip()[:60]
    import happy_hologramme
    if not nom or not happy_hologramme.chemin_modele(fichier):
        return "Donne un nom."
    with _verrou:
        d = _fiches()
        d.setdefault(fichier, {})["nom"] = nom
        _garder_fiches(d)
    return "C'est renommé."


def exporter_stl(fichier: str, taille_mm: float = 100.0) -> str:
    """Prépare le modèle pour une imprimante 3D : un .stl posé à plat, à la bonne taille."""
    import happy_hologramme
    chemin = happy_hologramme.chemin_modele(fichier)
    if not chemin:
        raise LookupError("les modèles livrés avec HAPPY ne s'exportent pas, choisis un modèle de ta collection")
    if not chemin.lower().endswith(".glb"):
        raise ValueError("ce fichier est déjà lisible par un logiciel d'impression 3D")
    with open(chemin, "rb") as f:
        stl = happy_forge.en_stl(happy_forge.triangles_glb(f.read()), min(1000.0, max(5.0, float(taille_mm))))
    dossier = os.path.join(_dossier(), "Impression 3D")
    os.makedirs(dossier, exist_ok=True)
    sortie = os.path.join(dossier, os.path.splitext(os.path.basename(chemin))[0] + ".stl")
    with open(sortie, "wb") as f:
        f.write(stl)
    return sortie


# ============================================================ le travail en cours (un seul à la fois), suivi par les pages
def _dire(etape: str, pct: int = 0, **d):
    t = _travail["en_cours"]
    if t is not None:
        t.update(etape=etape, pct=pct)
        _core.evenement_interface("modele3d", **t, **d)


def _lancer(genre: str, quoi: str, faire) -> dict:
    """Fait `faire()` en arrière-plan ; il renvoie (fichier, phrase). Le modèle s'affiche dès qu'il est prêt si l'hologramme est ouvert."""
    with _verrou:
        if _travail["en_cours"]:
            return {"ok": False, "message": f"Je travaille déjà sur « {_travail['en_cours']['quoi']} ». Laisse-moi finir."}
        _travail["en_cours"] = {"genre": genre, "quoi": quoi[:80], "etape": "Je commence", "pct": 0}

    def fil():
        fichier = ""
        try:
            fichier, message = faire()
            ok = True
        except Exception as e:
            ok, message = False, f"« {quoi[:80]} » : {_panne(e)}"
            _core.logger.warning("Modèles 3D : %s", message, exc_info=not isinstance(e, (ValueError, LookupError)))
        with _verrou:
            _travail["en_cours"] = None
            _travail["dernier"] = {"ok": ok, "message": message, "fichier": fichier, "genre": genre, "quoi": quoi[:80], "t": time.time()}
        _core.evenement_interface("modele3d", fini=True, **_travail["dernier"])
        if ok and fichier:
            import happy_hologramme
            if happy_hologramme.page_prete():
                happy_hologramme.montrer(fichier)
        _core.notifier(message, "info" if ok else "alerte")

    threading.Thread(target=fil, daemon=True, name="modeles3d").start()
    return {"ok": True, "message": ""}


def _panne(e: Exception) -> str:
    import urllib.error
    if isinstance(e, urllib.error.HTTPError):
        return f"le site a répondu par une erreur ({e.code})"
    if isinstance(e, OSError):
        return "pas de connexion, ou le site ne répond pas"
    return str(e)[:220] or "ça n'a pas marché"


# ============================================================ installer
def _installer(f: dict, demande: str) -> tuple:
    _dire(f"Je télécharge « {f['nom']} »")
    url = _adresse_sketchfab(f["id"]) if f.get("direct") else MODELE_URL.format(lot=_catalogue()["lot"][_ligne(f["id"])], uid=f["id"])
    b = _telecharger(url, OCTETS_MAX, 60, lambda p: _dire(f"Je télécharge « {f['nom']} »", p))
    happy_forge.ouvrir_glb(b)
    fichier = _ranger(b, f["nom"], {"type": "internet", "auteur": f["auteur"], "licence": f["licence"], "lien": f["lien"], "faces": f["faces"], "demande": demande[:80]})
    return fichier, f"« {f['nom']} » de {f['auteur']} est dans ta collection."


def installer(ident: str) -> dict:
    f = _directs[ident][0] if ident in _directs else _fiche(_catalogue(), _ligne(ident))
    return _lancer("installer", f["nom"], lambda: _installer(f, ""))


def trouver_et_installer(demande: str) -> dict:
    """« Trouve-moi un modèle 3D de… » : le meilleur du catalogue ; si son fichier est inutilisable, le suivant."""
    def faire():
        _dire("Je cherche sur Internet")
        trouves = chercher(demande, 12)
        if not trouves:
            raise LookupError("je n'ai rien trouvé. Demande-moi de le créer, ou dis-le autrement")
        for n, f in enumerate(trouves):
            try:
                fichier, message = _installer(f, demande)
                _suite.update(t=time.time(), demande=demande, reste=trouves[n + 1:], fichier=fichier)
                return fichier, message + " Si ce n'est pas le bon, dis « un autre »."
            except ValueError as e:                              # fichier abîmé ou dans un format non lu
                _core.logger.info("Modèles 3D : %s écarté (%s).", f["nom"], e)
                if n == len(trouves) - 1:
                    raise
    return _lancer("installer", demande, faire)


def un_autre() -> dict:
    """« Pas celui-là, un autre » : le résultat suivant prend la place du modèle qu'on vient d'installer."""
    demande, refuse = _suite["demande"], _suite["fichier"]

    def faire():
        while _suite["reste"]:
            f = _suite["reste"].pop(0)
            try:
                fichier, message = _installer(f, demande)
            except ValueError as e:
                _core.logger.info("Modèles 3D : %s écarté (%s).", f["nom"], e)
                continue
            supprimer(refuse)
            _suite.update(t=time.time(), fichier=fichier)
            return fichier, message
        raise LookupError("je n'en ai pas trouvé d'autre")
    return _lancer("installer", demande, faire)



# ============================================================ tout sur un sujet
THEME_LOT, THEME_ASSEZ = 8, 12                                # modèles ajoutés d'Internet à chaque demande ; à partir de combien on ne cherche plus sans le « trouve-en d'autres »
_theme = {"t": 0.0, "sujet": ""}
_IRON_MAN = {"reacteur", "mark2", "mark7"}


def sur_le_sujet(sujet: str) -> list:
    """Les modèles de la collection qui parlent de ce sujet : leur nom, ou ce que tu avais demandé (« ironman » vaut « iron man »)."""
    serre = lambda x: re.sub(r"s?(?: |$)", "", _mots(x))
    cles = {serre(" ".join(m for m in _mots(sujet).split() if m not in _VIDES)), serre(_vers_anglais(sujet)[0])} - {""}
    d = _fiches()
    return [m for m in collection() if any(
        c in serre(m["nom"]) or c in serre((d.get(m["fichier"]) or {}).get("demande", "")) or (c == "ironman" and m["fichier"] in _IRON_MAN) for c in cles)]


def tout_sur(sujet: str, encore: bool = False) -> str:
    """« Sors-moi tout ce que tu as sur Iron Man » : tes modèles du sujet au présentoir, puis d'autres d'Internet, qui arrivent un par un."""
    import happy_hologramme as H
    la = [m["fichier"] for m in sur_le_sujet(sujet)]
    if la:
        H.presentoir(sujet, la)
    _theme.update(t=time.time(), sujet=sujet)
    if len(la) >= THEME_ASSEZ and not encore:
        return f"Voici ce que j'ai sur {sujet} : {len(la)} modèle{'s' if len(la) > 1 else ''}. Dis « trouve-en d'autres » pour continuer sur Internet."

    def faire():
        _dire("Je cherche sur Internet")
        connus = {m["lien"] for m in collection() if m.get("lien")}
        noms, ajoutes, panne = {_mots(m["nom"]) for m in sur_le_sujet(sujet)}, [], None
        for f in chercher(sujet, 120, idees(sujet)):
            if len(ajoutes) >= THEME_LOT:
                break
            if f["lien"] in connus or _mots(f["nom"]) in noms or f["ko"] > (35_000 if f["aime"] >= 100 else 15_000):         # lourd : seulement s'il est très apprécié
                continue
            try:
                fichier, _m = _installer(f, sujet)
            except ValueError as e:
                _core.logger.info("Modèles 3D : %s écarté (%s).", f["nom"], e)
                continue
            except OSError as e:                              # la connexion tombe : on garde ce qui est déjà là
                panne = e
                break
            noms.add(_mots(f["nom"]))
            ajoutes.append(fichier)
            if len(la) + len(ajoutes) == 1:                    # rien à montrer jusqu'ici : le présentoir s'ouvre sur le premier arrivé
                H.presentoir(sujet, list(ajoutes))
            else:
                H.presentoir_ajouter(sujet, la + ajoutes)
        if not ajoutes:
            raise panne or LookupError("je n'ai rien trouvé de plus sur Internet" if la else "je n'ai rien trouvé. Demande-moi de le créer, ou dis-le autrement")
        return "", f"J'ai ajouté {len(ajoutes)} modèle{'s' if len(ajoutes) > 1 else ''} sur {sujet}."
    r = _lancer("installer", sujet, faire)
    if not la or (encore and not r["ok"]):
        return r["message"] or f"Je n'ai encore rien sur {sujet} : je cherche sur Internet et je te montre."
    return f"Voici ce que j'ai sur {sujet} : {len(la)} modèle{'s' if len(la) > 1 else ''}." + (" J'en cherche d'autres sur Internet, ils arrivent un par un." if r["ok"] else "")


# ============================================================ créer
def _sculpture_possible() -> bool:
    try:
        import happy_passerelle
        return happy_passerelle.connecte("nvidia")
    except Exception:
        return False


def _forger(quoi: str, plan: dict = None) -> tuple:
    """(objets, plan) : l'IA écrit le plan ; s'il est faux, elle reçoit les erreurs et le corrige."""
    import happy_applis
    messages = happy_forge.demande(quoi, plan)
    for essai in range(3):
        _dire("Je dessine le plan, pièce par pièce" if not essai else "Je corrige le plan", 15 + 25 * essai)
        reponse, moteur = happy_applis._repondre(messages, 9000, patient=bool(essai))
        try:
            nouveau = happy_forge.lire_plan(reponse)
            objets = happy_forge.fabriquer(nouveau)
            _core.logger.info("Modèles 3D : plan de %d pièces écrit par %s.", len(objets), moteur)
            return objets, nouveau
        except happy_forge.PlanInvalide as e:
            _core.logger.info("Modèles 3D : plan refusé (%s).", e)
            erreur = str(e)
            messages = messages[:2] + [{"role": "assistant", "content": reponse[:9000]},
                                       {"role": "user", "content": f"Ce plan est refusé : {erreur}. Renvoie le plan complet corrigé, seulement le JSON."}]
    raise ValueError("l'IA n'a pas réussi à écrire un plan correct. Réessaie en décrivant l'objet plus simplement")


def _sculpter(quoi: str) -> bytes:
    """TRELLIS (NVIDIA) : un modèle généré d'un bloc à partir d'une phrase en anglais de 77 caractères au plus."""
    import urllib.error
    import happy_passerelle
    _dire("Je prépare la sculpture", 10)
    anglais, connu = _vers_anglais(quoi)
    if not connu:
        anglais = _demander_ia("Décris cet objet en anglais pour un générateur de modèle 3D : moins de 70 caractères, un seul objet, rien d'autre.", quoi).strip('" .')
    entetes = {"Authorization": "Bearer " + happy_passerelle.coffre_lire("nvidia"), "Accept": "application/json", "Content-Type": "application/json", "User-Agent": "HAPPY"}
    corps = json.dumps({"mode": "text", "prompt": (anglais or quoi)[:76], "output_format": "glb", "samples": 1, "seed": 0,
                        "ss_sampling_steps": 25, "slat_sampling_steps": 25}).encode()
    requete, fin = urllib.request.Request(TRELLIS, corps, entetes), time.time() + 300
    while True:
        _dire("L'IA sculpte ton modèle", 45)
        with urllib.request.urlopen(requete, timeout=180) as r:
            statut, suivi, b = r.status, r.headers.get("NVCF-REQID"), r.read(OCTETS_MAX * 2)
        if statut != 202:
            break
        if not suivi or time.time() > fin:
            raise ValueError("la sculpture est trop longue, réessaie plus tard")
        time.sleep(3)
        requete = urllib.request.Request(TRELLIS_SUIVI + suivi, headers=entetes)
    if b[:4] != b"glTF":
        d = json.loads(b)
        a = (d.get("artifacts") or [{}])[0]
        b = base64.b64decode(a.get("base64") or "")
    happy_forge.ouvrir_glb(b)
    return b


def creer(quoi: str, methode: str = "auto") -> dict:
    """methode : « pieces » (démontable, modifiable), « sculpture » (NVIDIA), « auto » (la sculpture pour le vivant, si elle est là)."""
    quoi = re.sub(r"\s+", " ", str(quoi or "")).strip(" .!?")[:300]
    if len(quoi) < 2:
        return {"ok": False, "message": "Dis-moi quoi créer, par exemple : une fusée avec quatre ailerons."}
    organique = re.search(r"\b(?:animal|chat|chien|cheval|loup|ours|lion|tigre|oiseau|aigle|requin|dragon|dinosaure|visage|tete|crane|personnage|monstre|creature|main|"
                          r"arbre|fleur|plante|statue|squelette|heros|guerrier|poisson|serpent)s?\b", _norm(quoi))
    sculpter = _sculpture_possible() and (methode == "sculpture" or (methode == "auto" and bool(organique)))
    if methode == "sculpture" and not sculpter:
        return {"ok": False, "message": "La sculpture par IA a besoin d'une clé NVIDIA gratuite, dans la page Mes IA."}
    nom = quoi[0].upper() + quoi[1:]
    nom = re.sub(r"^(?:(?:Une?|Le|La|Des|Mon|Ma)\s+|L')(\w)", lambda m: m.group(1).upper(), nom)
    nom = nom if len(nom) <= 48 else nom[:48].rsplit(" ", 1)[0]

    def faire():
        if sculpter:
            try:
                b = _sculpter(quoi)
                return _ranger(b, nom, {"type": "creation", "auteur": "HAPPY (NVIDIA TRELLIS)", "demande": quoi[:80]}), f"« {nom} » est sculpté."
            except Exception as e:
                if methode == "sculpture":
                    raise
                _core.logger.warning("Modèles 3D : sculpture impossible (%s), création pièce par pièce.", e)
        return _finir(*_forger(quoi), nom, quoi)
    return _lancer("creer", quoi, faire)


def _finir(objets: list, plan: dict, nom: str, demande: str, fichier: str = "") -> tuple:
    _dire("J'assemble les pièces", 90)
    f = _ranger(happy_forge.en_glb(objets, nom), nom, {"type": "creation", "auteur": "HAPPY", "demande": demande[:80], "pieces": len(objets),
                                                        "faces": sum(len(o["triangles"]) for o in objets), "plan": plan}, fichier)
    return f, (f"« {nom} » est modifié." if fichier else f"« {nom} » est prêt, en {len(objets)} pièces.")


def modifier(fichier: str, changement: str) -> dict:
    fiche = _fiches().get(fichier) or {}
    if not fiche.get("plan"):
        return {"ok": False, "message": "Je ne peux modifier que les modèles que j'ai créés pièce par pièce."}
    changement = re.sub(r"\s+", " ", str(changement or "")).strip()[:300]
    if not changement:
        return {"ok": False, "message": "Dis-moi ce qu'il faut changer."}
    nom = fiche.get("nom") or os.path.splitext(fichier)[0]
    return _lancer("modifier", nom, lambda: _finir(*_forger(changement, fiche["plan"]), nom, fiche.get("demande", ""), fichier))


def etat() -> dict:
    d = _travail["dernier"]
    return {"modeles": collection(), "en_cours": _travail["en_cours"], "dernier": d if d and time.time() - d["t"] < 120 else None,
            "sculpture": _sculpture_possible(), "sketchfab": sketchfab_connecte(), "dossier": _dossier()}


# ============================================================ appelé par happy_hologramme (mêmes adresses, même jeton)
def http_get(handler, chemin: str, q):
    if chemin == "/api/holo/collection":
        return handler._json(etat())
    if chemin == "/api/holo/chercher3d":
        return handler._json({"resultats": chercher(q("q")[:200]) if q("q").strip() else []})
    if chemin == "/api/holo/apercu":
        b, genre = apercu(q("id"))
        return handler._repondre(200, b, genre, {"Cache-Control": "private, max-age=604800"})
    if chemin == "/api/holo/vignette":
        with open(_vignette(q("nom")), "rb") as f:
            return handler._repondre(200, f.read(), "image/webp", {"Cache-Control": "private, max-age=604800"})
    return handler._json({"erreur": "introuvable"}, 404)


def regler(cle: str, v) -> dict:
    v = v if isinstance(v, dict) else {}
    nom = str(v.get("nom") or "")
    try:
        if cle in ("3d_pieces", "3d_nommer", "3d_detailler", "3d_renommer_piece", "3d_niveau", "3d_ecran", "3d_vue"):
            import happy_pieces
            return happy_pieces.regler(cle, v)
        if cle == "3d_vignette":
            garder_vignette(nom, v.get("image", ""))
            return {"ok": True}
        if cle == "3d_installer":
            return installer(str(v.get("id")))
        if cle == "3d_creer":
            return creer(v.get("quoi", ""), str(v.get("methode") or "auto"))
        if cle == "3d_modifier":
            return modifier(nom, v.get("quoi", ""))
        if cle == "3d_sketchfab":
            return connecter_sketchfab(str(v.get("cle") or ""))
        if cle == "3d_supprimer":
            return {"ok": True, "message": supprimer(nom)}
        if cle == "3d_renommer":
            return {"ok": True, "message": renommer(nom, v.get("nouveau"))}
        if cle == "3d_stl":
            sortie = exporter_stl(nom, v.get("mm") or 100)
            import happy_os
            happy_os.ouvrir(os.path.dirname(sortie))
            return {"ok": True, "message": f"« {os.path.basename(sortie)} » est prêt pour l'imprimante 3D."}
        if cle == "3d_afficher":
            import happy_hologramme
            return {"ok": True, "message": happy_hologramme.montrer(nom)}
        if cle == "3d_presentoir":
            import happy_hologramme
            return {"ok": True, "message": happy_hologramme.presentoir()}
    except (LookupError, ValueError, OSError) as e:
        return {"ok": False, "message": _panne(e) if isinstance(e, OSError) else str(e)[:220]}
    return {"ok": False, "message": "Action inconnue."}


# ============================================================ à la voix
_VERBE_CHERCHER = r"(?:cherche|recherche|trouve|telecharge|installe|importe|recupere|va chercher)(?:[- ]moi)?"
_VERBE_CREER = r"(?:cree|fabrique|construis|concois|genere|sculpte|modelise|dessine|fais)(?:[- ]moi)?"
_OBJET3D = r"(?:un |une |le |la |des |les |l'|d'autres )?(?:modeles?(?: en)? 3 ?d|hologrammes?|objets? (?:en )?3 ?d|modelisations?(?: 3 ?d)?)"
_DE = r"(?: (?:de la |de l'|du |des |de |d'|pour |avec ))"
_RE_CHERCHER = re.compile(rf"^{_VERBE_CHERCHER} {_OBJET3D}{_DE}(.+?)(?: (?:sur|depuis) (?:internet|le web))?$|^{_VERBE_CHERCHER} (.+?) en (?:3 ?d|hologramme)(?: sur internet)?$")
_RE_CREER = re.compile(rf"^{_VERBE_CREER} {_OBJET3D}{_DE}(.+)$|^{_VERBE_CREER} (.+?) en (?:3 ?d|hologramme)$|^modelise(?:[- ]moi)? (.+)$")
_RE_COLLECTION = re.compile(r"^(?:ouvre|affiche|montre|lance|va (?:a|dans|sur))(?:[- ]moi)? (?:le presentoir|la galerie(?: 3 ?d)?|(?:ma |la )collection(?: (?:d'hologrammes|3 ?d|de modeles(?: 3 ?d)?))?|"
                            r"(?:mes|les|tous mes) (?:hologrammes|modeles(?: 3 ?d)?|armures))$")
_RE_AFFICHER = re.compile(r"^(?:affiche|ouvre|montre|projette)(?:[- ]moi)? (?:(?:le |mon )?modele(?: 3 ?d)?(?: de la| de| du| des)? (?:de l'|d'|l')?(?!en |sur |dans |sans )(.+?)|"
                          r"(?:l'|un |mon )?hologramme (?:de la |de l'|du |des |de |d')(?!(?:la )?terre$)(.+?)|(?:le |la |l'|un |une |mon |ma )?(.+?) en (?:3 ?d|hologramme))$")
_RE_MODIFIER = re.compile(r"^(?:ajoute|enleve|retire|change|remplace|mets|modifie|agrandis|allonge|raccourcis|peins|colorie|deplace)(?:[- ](?:lui|moi|y))?\b.+")
_RE_STL = re.compile(r"\b(?:stl|imprimante 3 ?d|impression 3 ?d|imprime(?:[- ]l[ea]| (?:le |mon )?(?:modele|hologramme)).* 3 ?d)\b")
_RE_AUTRE = re.compile(r"^(?:non,? )?(?:pas (?:celui|celle)[- ](?:la|ci)|(?:(?:trouve|montre|cherche|essaie|prends|mets|donne)(?:[- ]m'?en|[- ]en|[- ]moi)? )?(?:un|une) autre(?: modele)?)(?:,? (?:un|une) autre)?$")
_RE_PAS_3D = re.compile(r"\b(?:liste|courses|taches?|agenda|notes?|rappel|minuteur|appli|site|page|musique|playlist|routine|volume|dossier|fichier)\b")
_RE_TOUT_SUR = re.compile(r"^(?:sor[st]|ressor[st]|montre|affiche|projette|donne|ouvre|trouve|cherche|fais voir)(?:[- ]moi)? (?:tout ce (?:que (?:tu as|t'as|tu trouves|tu peux trouver|on a|j'ai)|qu'on a|qu'il y a)|"
                          r"(?:tous |toutes )?(?:tes|les|mes) (?P<troisd>modeles(?: 3 ?d)?|hologrammes|objets 3 ?d)(?: que tu as)?) (?:sur |de |d'|du |des |avec )(?:la |le |les |l')?(?P<sujet>.+?)(?P<fin> en (?:3 ?d|hologrammes?))?$")
_RE_ENCORE = re.compile(r"^(?:(?:trouve|cherche|montre|ajoute|donne|sor[st]|rajoute)(?:[- ]m'en|[- ]en|[- ]moi)? )?(?:d'autres|encore plus|(?:en )?encore(?: d'autres)?|plus)(?: modeles?)?(?: sur internet)?$")
_NAVIGUER = {"suivant": (r"(?:modele |le )?suivante?|(?:passe )?au suivant|a droite|avance", 1), "precedent": (r"(?:modele |le )?precedente?|(?:reviens )?au precedent|a gauche|recule", -1)}


def _brut(original: str, morceau: str) -> str:
    """Le même morceau de phrase, avec ses accents."""
    o = re.sub(r"\s+", " ", original).strip(" .!?")
    p = _norm(o).find(morceau)
    return (o[p:p + len(morceau)] if p >= 0 and len(_norm(o)) == len(o) else morceau).strip()


def traiter_reflexe(t: str, original: str = ""):
    import happy_hologramme as H
    o = original or t
    n = re.sub(r"^(?:(?:dis|hey|ok) )?(?:jarvis|kairo|happy)[ ,]+", "", _norm(o).strip(" .!?"))
    n = re.sub(r"^(?:est-ce que )?(?:tu peux|peux[- ]tu|tu pourrais|pourrais[- ]tu)(?: me| m')? ?(\w+)", lambda m: _imperatif(m.group(1)), n)
    n = re.sub(r"(?:,? s'il (?:te|vous) plait|,? stp| maintenant)$", "", n)
    if _RE_COLLECTION.match(n):
        return H.presentoir()
    m = _RE_TOUT_SUR.match(n)
    if _RE_ENCORE.match(n) and time.time() - _theme["t"] < 1800:
        return tout_sur(_theme["sujet"], True)
    if m and not _RE_PAS_3D.search(n):
        sujet = _brut(o, m.group("sujet"))
        # sans « 3D » ni hologramme ouvert, « tout ce que tu as sur l'ADN » peut viser tes cours : il faut un modèle à toi, ou une armure
        if m.group("troisd") or m.group("fin") or H.page_prete() or any(x["type"] != "happy" or x["fichier"] in _IRON_MAN - {"reacteur"} for x in sur_le_sujet(sujet)):
            return tout_sur(sujet)
    if H.presentoir_ouvert():
        for motif, sens in _NAVIGUER.values():
            if re.fullmatch(motif, n):
                H.commande("presentoir", action="aller", sens=sens)
                return "Voilà."
        if re.fullmatch(r"(?:ouvre|prends|choisis|selectionne|affiche)(?:[- ](?:le|la|celui-ci|celui-la|celle-ci|ca))|celui-ci|celui-la", n):
            H.commande("presentoir", action="ouvrir")
            return "Voilà."
    if time.time() - _suite["t"] < 600 and _RE_AUTRE.match(n):
        r = un_autre()
        return r["message"] if not r["ok"] else "J'en cherche un autre."
    if _RE_PAS_3D.search(n):
        return None
    m = _RE_CREER.match(n)
    if m:
        quoi = _brut(o, next(g for g in m.groups() if g))
        r = creer(quoi, "sculpture" if n.startswith("sculpte") and _sculpture_possible() else "auto")
        return r["message"] if not r["ok"] else f"Je crée {_article(quoi)} en 3D. Je te préviens quand c'est prêt."
    m = _RE_CHERCHER.match(n)
    if m:
        quoi = _brut(o, next(g for g in m.groups() if g))
        r = trouver_et_installer(quoi)
        return r["message"] if not r["ok"] else f"Je cherche {_article(quoi)} sur Internet. Je te préviens quand c'est installé."
    if _RE_STL.search(n) and re.search(r"\b(?:exporte|prepare|convertis|enregistre|imprime|mets)", n):
        return _stl_voix(n)
    m = _RE_AFFICHER.match(n)
    if m and not re.match(r"(?:suivante?|precedente?)$", next(g for g in m.groups() if g)):
        quoi = _brut(o, next(g for g in m.groups() if g))
        trouve = trouver(quoi)
        if trouve:
            H.montrer(trouve["fichier"])
            return f"Voici {trouve['nom']}."
        r = trouver_et_installer(quoi)
        H.ouvrir(True) if r["ok"] and not H.page_prete() else None
        return r["message"] if not r["ok"] else "Je ne l'ai pas encore : je le cherche sur Internet et je l'affiche."
    if _RE_MODIFIER.match(n):
        cible = _modele_vise(n, H)
        if cible:
            r = modifier(cible["fichier"], _brut(o, n))
            return r["message"] if not r["ok"] else f"Je modifie « {cible['nom']} »."
    return None


def _imperatif(verbe: str) -> str:
    """« tu peux créer… » se lit comme « crée… »."""
    return {"faire": "fais", "construire": "construis", "concevoir": "concois", "mettre": "mets"}.get(verbe) or re.sub(r"er$", "e", verbe)


def _article(quoi: str) -> str:
    return quoi if re.match(r"(?i)(?:un|une|des|le|la|les|mon|ma|mes|l')\b", quoi) else f"« {quoi} »"


def _modele_vise(n: str, H) -> dict:
    """Le modèle créé dont parle la phrase : nommé (« à ma fusée »), ou « le modèle », affiché dans l'hologramme."""
    miens = [m for m in collection() if m.get("modifiable")]
    if re.search(r"\b(?:au|du|le|ce|mon) (?:modele|hologramme)\b", n) or (H.page_prete() and re.match(r"\w+[- ]lui\b", n)):
        affiche = H.objet_affiche()                          # rien d'affiché : le dernier créé
        return next((m for m in miens if m["fichier"] == affiche or not affiche), None)
    for m in miens:
        premier = _mots(m["nom"]).split()[0]
        if len(premier) > 3 and re.search(rf"\b(?:a |au |a la |a l'|a ma |a mon |sur |du |de la |de l'|de ma |de mon |la |le |l'|ma |mon ){premier}\b", n):
            return m
    return None


def _stl_voix(n: str) -> str:
    import happy_hologramme as H
    m = re.search(r"\b(?:exporte|prepare|convertis|enregistre|imprime|mets)(?:[- ]moi)? (?:le modele |l'hologramme |le |la |l'|ma |mon )?(.+?) (?:en stl|pour|sur|a |dans)", n)
    trouve = trouver(m.group(1)) if m else None
    fichier = trouve["fichier"] if trouve else H.objet_affiche()
    taille = re.search(r"(\d+(?:[.,]\d+)?) ?(cm|centimetres?|mm|millimetres?)", n)
    mm = float(taille.group(1).replace(",", ".")) * (10 if taille.group(2).startswith("c") else 1) if taille else 100.0
    if not fichier:
        return "Affiche d'abord ton modèle dans l'hologramme, ou dis son nom."
    r = regler("3d_stl", {"nom": fichier, "mm": mm})
    return r["message"] if r["ok"] else r["message"][0].upper() + r["message"][1:] + "."


def outil(action: str = "chercher", quoi: str = "", modele: str = "", **_) -> str:
    import happy_hologramme as H
    if action == "collection":
        return tout_sur(quoi) if quoi.strip() else H.presentoir()
    if action == "creer":
        r = creer(quoi)
        return r["message"] or f"Création de « {quoi} » lancée : une notification dira quand c'est prêt (une minute environ)."
    if action == "chercher":
        r = trouver_et_installer(quoi)
        return r["message"] or f"Recherche et installation de « {quoi} » lancées : une notification dira quand c'est prêt."
    m = trouver(modele or quoi) or next((x for x in collection() if x["fichier"] == H.objet_affiche()), None)
    if m is None:
        return "Ce modèle n'est pas dans la collection. Utilise l'action chercher ou creer."
    if action == "modifier":
        r = modifier(m["fichier"], quoi)
        return r["message"] or f"Modification de « {m['nom']} » lancée."
    if action == "exporter_stl":
        return regler("3d_stl", {"nom": m["fichier"]})["message"]
    H.montrer(m["fichier"])
    return f"« {m['nom']} » est affiché dans l'hologramme."


def enregistrer(core):
    global _core
    _core = core
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])          # chargé avant happy_hologramme : « affiche le modèle X » passe d'abord ici
    core.OUTILS_DISPONIBLES["modele_3d"] = outil
    if "modele_3d" not in {t["function"]["name"] for t in core.TOOLS}:
        core.TOOLS.append({"type": "function", "function": {
            "name": "modele_3d",
            "description": "Modèles 3D de l'hologramme : chercher et installer un modèle depuis Internet, en créer un nouveau, modifier un modèle créé, "
                           "l'afficher, l'exporter en STL pour une imprimante 3D, ou ouvrir la collection.",
            "parameters": {"type": "object", "properties": {
                "action": {"type": "string", "enum": ["chercher", "creer", "modifier", "afficher", "exporter_stl", "collection"]},
                "quoi": {"type": "string", "description": "L'objet (« un dragon »), ou le changement à faire pour modifier (« ajoute deux ailes »). Avec collection : un sujet (« Iron Man »), pour tout montrer dessus."},
                "modele": {"type": "string", "description": "Nom du modèle de la collection, pour modifier, afficher ou exporter_stl."}},
                "required": ["action"]}}})
    if isinstance(getattr(core, "GROUPES_OUTILS_MODULES", None), list):
        core.GROUPES_OUTILS_MODULES.append((r"\b3 ?d\b|mod[ée]lis|hologram|sculpt|\bstl\b|\bma collection\b|\btout ce (?:que|qu')", {"modele_3d"}))

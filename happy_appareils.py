"""
H.A.P.P.Y. -- MA MAISON : les appareils que HAPPY pilote lui-même, et la maison en 3D
======================================================================================
Deux sources, une seule page (« Ma maison ») :
    * la télé LG et la PS5, trouvées sur le réseau, sans rien d'autre à installer (happy_tele, happy_ps5) ;
    * tout ce que Home Assistant connaît, s'il est connecté (happy_domotique).

La page ne fait jamais attendre : elle montre le dernier état connu, relu en arrière-plan tant qu'elle est ouverte.
Le plan (pièces, et appareil par pièce) est à l'utilisateur ; tant qu'il n'y touche pas, HAPPY propose des pièces toutes faites.
"""
import json
import re
import sys
import threading
import time

from concurrent.futures import ThreadPoolExecutor

import happy_connexion_auto as connexion
import happy_maison
import happy_ps5
import happy_tele

_core = None
_dom = None                                              # happy_domotique
_tele = None                                             # la connexion à la télé, gardée ouverte
_verrou = threading.RLock()
_etat = {"tele": None, "ps5": None, "vu": 0.0, "en_cours": False}       # dernier état lu ; vu = quand
_fixe = {"applis": [], "entrees": [], "vu": 0.0}                        # ce qui ne bouge presque pas : lu toutes les cinq minutes
_ha = {"liste": [], "zones": None, "vu": 0.0, "en_cours": False}
_recherche = {"actif": False, "message": "", "trouves": [], "fini": False, "numero": 0}
FRAIS_S = 2.0
REVEIL_S = 25                                            # une télé met jusqu'à vingt secondes à répondre après l'allumage
PAS_REVEIL_S = 1.0
_reveil = {"fin": 0.0}
PIECES_DE_BASE = (("Salon", 5, 4), ("Coin bureau", 3, 4), ("Chambre", 4, 3), ("Cuisine", 4, 3))
# un mot du nom d'un appareil -> sa pièce, quand Home Assistant ne la donne pas
MOTS_PIECES = (("salon", "Salon"), ("sejour", "Salon"), ("tele", "Salon"), ("canape", "Salon"), ("cuisine", "Cuisine"), ("cafe", "Cuisine"),
               ("four", "Cuisine"), ("chambre", "Chambre"), ("lit", "Chambre"), ("bureau", "Coin bureau"), ("pc", "Coin bureau"),
               ("bain", "Salle de bain"), ("douche", "Salle de bain"), ("entree", "Entrée"), ("porte", "Entrée"), ("couloir", "Couloir"),
               ("garage", "Garage"), ("jardin", "Jardin"), ("terrasse", "Jardin"))
TAILLE = (2.0, 9.0)                                      # côté d'une pièce, en mètres
PIECES_MAX, HA_MAX = 14, 60
ETEINTE = "La télé est éteinte ou ne répond pas."


def _norm(t):
    return _dom._norm(t)


# ------------------------------------------------------------------ ce qui est enregistré
RE_LG, RE_PS5 = re.compile(r"webos|^\[lg\]|\blg.{0,12}\btv\b", re.I), re.compile(r"\bps ?5\b|playstation ?5", re.I)


def _voisins(reseau: list) -> dict:
    """{adresse: nom} des appareils allumés sur le réseau : la table de Windows, les noms que donne la box, et ceux de l'analyse
    du réseau quand elle est ouverte. Sert à reconnaître la télé et la console ; le reste est oublié aussitôt."""
    import happy_reseau as R
    miens = set(reseau)
    noms = {a["ip"]: "" for a in R.analyser_arp(R._table_arp()) if a["ip"] in miens}
    with ThreadPoolExecutor(max_workers=24) as pool:
        noms.update(zip(list(noms), pool.map(R._nom, list(noms))))
    analyse = getattr(_core, "_reseau", None)
    for a in (analyse.liste().get("appareils") or []) if analyse else []:       # vide tant que l'analyse est verrouillée
        if a.get("present") and a.get("ip") in miens and not a.get("moi"):
            noms[a["ip"]] = a["nom"]
    return noms


def _chercher_partout() -> tuple:
    """(télés, consoles). Trois façons : elles répondent à l'appel, elles ouvrent leur port, ou la box connaît leur nom."""
    reseau = happy_maison._mon_reseau()
    with ThreadPoolExecutor(max_workers=2) as pool:
        lg, ps = pool.submit(happy_tele.chercher_lg), pool.submit(happy_tele.chercher_ps5, reseau)
        teles, consoles = lg.result(), ps.result()
    try:
        noms = _voisins(reseau)                          # après l'appel à chaque adresse : la table de Windows est remplie
    except Exception:
        _core.logger.exception("Lecture des voisins du réseau impossible")
        noms = {}
    vues = {a["ip"] for a in teles + consoles}
    reste = [ip for ip in noms if ip not in vues]
    consoles += [{"type": "ps5", "ip": ip, "nom": noms[ip][:40], "silencieuse": True} for ip in reste if RE_PS5.search(noms[ip])]
    with ThreadPoolExecutor(max_workers=24) as pool:
        ouvertes = dict(zip(reste, pool.map(happy_tele.est_lg, reste)))
    teles += [{"type": "tele_lg", "ip": ip, "nom": re.sub(r"^\[[^\]]*\]\s*", "", noms[ip])[:40] if RE_LG.search(noms[ip]) else "Télé LG"}
              for ip in reste if ouvertes[ip] or RE_LG.search(noms[ip])]
    _core.logger.info("Recherche des appareils : %d adresses, %d voisins, %d télé(s), %d console(s).", len(reseau), len(noms), len(teles), len(consoles))
    return teles, consoles


def _connus() -> dict:
    d = _core.CONFIG.get("maison_appareils")
    return d if isinstance(d, dict) else {}


def _garder(cle: str, valeur):
    d = dict(_connus())
    if valeur is None:
        d.pop(cle, None)
    else:
        d[cle] = valeur
    _core.CONFIG["maison_appareils"] = d
    _core.sauvegarder_config()


def _la_tele():
    global _tele
    c = _connus().get("tele")
    cle = str(_core.CONFIG.get("tele_lg_jeton") or "")
    if not (c and cle):
        return None
    with _verrou:
        if _tele is None or _tele.ip != c["ip"]:
            _tele = happy_tele.TeleLG(c["ip"], cle, c.get("mac", ""))
        return _tele


def presents() -> bool:
    return bool(_connus().get("tele") or _connus().get("ps5"))


# ------------------------------------------------------------------ l'état, relu en arrière-plan
def _relire():
    try:
        t, c = _la_tele(), _connus()
        if t:
            avant = t.cle
            try:
                e = t.etat()
            except happy_tele.Refus:
                e = {"allume": True, "oubliee": True}
            if e.get("allume") and not e.get("oubliee"):
                _reveil["fin"] = 0.0
                if time.time() - _fixe["vu"] > 300:
                    _fixe.update(applis=t.applis(), entrees=t.entrees(), vu=time.time())
                if not t.mac:
                    t.mac = t.adresse_mac()
                    if t.mac:
                        _garder("tele", {**_connus()["tele"], "mac": t.mac})
            if t.cle != avant:
                _core.CONFIG["tele_lg_jeton"] = t.cle
                _core.sauvegarder_config()
            _etat["tele"] = e
        if c.get("ps5"):
            e, avant = happy_tele.etat_ps5(c["ps5"]["ip"]), _etat["ps5"] or {}
            if e is None and avant.get("allume") and not avant.get("ratee") and avant.get("ip") == c["ps5"]["ip"]:
                e = {**avant, "ratee": True}             # une seule réponse perdue ne veut pas dire « éteinte »
            _etat["ps5"] = {**e, "ip": c["ps5"]["ip"]} if e else {"allume": False, "muette": True}
            _suivre_ps5(_etat["ps5"])
            if c["ps5"].get("silencieuse") and not _etat["ps5"].get("muette"):       # elle répond enfin : son état est de nouveau sûr
                _garder("ps5", {k: v for k, v in _connus()["ps5"].items() if k != "silencieuse"})
    except Exception:
        _core.logger.exception("Lecture des appareils impossible")
    finally:
        _etat.update(vu=time.time(), en_cours=False)


def rafraichir(attendre: bool = False):
    fin = time.time() + 8
    while attendre and _etat["en_cours"] and time.time() < fin:      # une lecture déjà partie date d'avant la question : on la laisse finir
        time.sleep(0.05)
    with _verrou:
        if _etat["en_cours"] or not presents() or (not attendre and time.time() - _etat["vu"] < FRAIS_S):
            return
        _etat["en_cours"] = True
    if attendre:
        _relire()
    else:
        threading.Thread(target=_relire, daemon=True, name="happy-appareils").start()


ZONES = ("{% set ns = namespace(l=[]) %}{% for a in areas() %}{% set ns.l = ns.l + [{'nom': area_name(a), 'entites': area_entities(a)}] %}"
         "{% endfor %}{{ ns.l | to_json }}")


def _relire_ha():
    try:
        l = [e for e in _dom._etats() if e["entity_id"].split(".")[0] in _dom.DOMAINES_PILOTABLES - {"scene", "script"}
             or (e["entity_id"].startswith("sensor.") and (e.get("attributes") or {}).get("device_class") == "temperature")]
        if _ha["zones"] is None:
            try:
                z = _dom._requete("POST", "/api/template", {"template": ZONES})
                _ha["zones"] = [x for x in z if isinstance(x, dict) and x.get("nom")] if isinstance(z, list) else []
            except Exception:                            # vieille version de Home Assistant : les noms suffiront
                _ha["zones"] = []
        _ha["liste"] = l[:HA_MAX]
    except Exception as e:
        _core.logger.info("Maison : Home Assistant ne répond pas (%s).", str(e)[:120])
    finally:
        _ha.update(vu=time.time(), en_cours=False)


def _rafraichir_ha():
    if not _dom.configure():
        _ha.update(liste=[], zones=None)
        return
    with _verrou:
        if _ha["en_cours"] or time.time() - _ha["vu"] < 3:
            return
        _ha["en_cours"] = True
    threading.Thread(target=_relire_ha, daemon=True, name="happy-maison-etats").start()


# ------------------------------------------------------------------ ce que la page et la voix voient
def _nom_app(app: str) -> str:
    for liste, cle in ((_fixe["entrees"], "app"), (_fixe["applis"], "id")):
        for x in liste:
            if x[cle] == app:
                return x["nom"]
    return ""


def _entree_ps5() -> str:
    """La prise HDMI de la console : celle que l'utilisateur a choisie, sinon celle que la télé nomme."""
    voulue = (_connus().get("ps5") or {}).get("entree", "")
    return voulue or next((e["id"] for e in _fixe["entrees"] if re.search(r"ps ?5|playstation", e["nom"], re.I)), "")


# ------------------------------------------------------------------ la PS5 connectée : le compte, le jeu, allumer, mettre en veille
JEU_S, JEUX_S, REVEIL_PS5_S, VEILLE_S, PAS_PS5_S = 60, 900, 45, 40, 4.0
_ps = {"compte": None, "jeu": {}, "jeux": [], "vu_jeu": 0.0, "vu_jeux": 0.0, "en_cours": False, "perdu": False, "reveil": 0.0, "veille": 0.0, "conseil": False, "refus": False, "page": ""}
A_CONNECTER = "Connecte d'abord ta PS5 : page « Ma maison », touche-la, puis « Connecter ma PS5 »."
A_TOI_PS5 = "Connecte-toi à ton compte PlayStation dans ton navigateur."
SONY_MUET = "Sony ne répond pas. Vérifie ta connexion à Internet, puis réessaie."


def _compte():
    garde = str(_core.CONFIG.get("ps5_compte_jeton") or "")
    if not garde:
        return None
    with _verrou:                                        # un seul compte ouvert : deux renouvelleraient l'accès chacun de leur côté
        if _ps["compte"] is None:
            _ps["compte"] = happy_ps5.Compte(garde, _ranger_compte)
        return _ps["compte"]


def _ranger_compte(texte: str):
    _core.CONFIG["ps5_compte_jeton"] = texte
    _core.sauvegarder_config()


def _cle_ps5() -> dict:
    """La clé que la console a donnée : {"cle", "secret"}, ou {}."""
    try:
        d = json.loads(_core.CONFIG.get("ps5_console_cle") or "{}")
        return d if d.get("cle") and d.get("secret") else {}
    except (ValueError, AttributeError):
        return {}


def _ranger_cle(d):
    _core.CONFIG["ps5_console_cle"] = json.dumps(d) if d else ""
    _core.sauvegarder_config()


def connecter_ps5() -> dict:
    """Étape 1 : l'utilisateur se connecte chez Sony, dans son navigateur."""
    if not _connus().get("ps5"):
        return {"ok": False, "message": "Aucune console connectée : page « Ma maison », puis « Chercher mes appareils »."}
    if not connexion._presse_dispo():
        return {"ok": False, "message": "Cette connexion se fait depuis HAPPY sur ton PC Windows."}

    def enregistrer(jeton):
        garde = []
        c = happy_ps5.Compte("", garde.append)           # rangé seulement une fois le compte ouvert en entier
        try:
            c.ouvrir(jeton)
        except happy_ps5.Erreur as e:
            _ps["page"] = ""                             # retour à « connecte-toi », avec la raison
            return {"ok": False, "message": str(e)}
        except Exception as e:
            _core.logger.info("Compte PlayStation : %s.", type(e).__name__)      # jamais le détail : il contiendrait l'adresse avec le code
            return {"ok": False, "message": SONY_MUET}
        with _verrou:
            _ps.update(compte=c, perdu=False, vu_jeu=0.0, vu_jeux=0.0)
            c.garder = _ranger_compte
            _ranger_compte(garde[-1])
        _etat["vu"] = 0.0
        _revenir("C'est bon, j'ai la clé. Il reste le code de ta PS5." if not _cle_ps5() else "C'est bon, ton compte PlayStation est connecté.")
        return "Ton compte PlayStation est connecté."

    def extraire(texte):
        jeton = happy_ps5.extraire(texte)
        if not jeton and _ps["page"] == "page" and str(texte or "").strip():       # copié autre chose : le dire, au lieu d'attendre en silence
            if re.search(r'"error', str(texte)[:500]):
                _ps["page"] = ""
                connexion._noter("ps5", message=happy_ps5.PAS_CONNECTE)
            else:
                connexion._noter("ps5", message="Ce n'est pas la bonne ligne. Clique une fois dans la page de Sony, puis refais Ctrl + A et Ctrl + C.")
        return jeton
    _ps["page"] = ""
    return connexion.par_navigateur("ps5", happy_ps5.SITE, enregistrer, extraire, "Je n'ai pas reçu la page de Sony. Réessaie.",
                                    happy_ps5.PAS_CONNECTE, a_toi=A_TOI_PS5)


def _dire(texte: str):
    threading.Thread(target=_core.parler, args=(texte,), daemon=True, name="happy-ps5-voix").start()


def _revenir(texte: str):
    """La clé est prise : HAPPY repasse devant le navigateur et le dit."""
    ctrl = getattr(sys.modules.get("happy_serveur"), "CTRL", None)
    if ctrl is not None:
        ctrl.montrer()
    _dire(texte)


def avant_page_ps5() -> dict:
    """« J'ai fini » : montrer d'abord à quoi ressemble la page de Sony. Une fois ouverte, elle cache HAPPY et ses explications."""
    if not connexion.etat("ps5").get("actif"):
        return connecter_ps5()
    _ps["page"] = "avant"
    return {"ok": True, "message": ""}


def page_ps5() -> dict:
    """La page de Sony dont l'utilisateur copie la ligne."""
    if not connexion.etat("ps5").get("actif"):
        return connecter_ps5()
    try:
        connexion._ouvrir_navigateur(happy_ps5.PAGE_COOKIE)
    except Exception:
        return {"ok": False, "message": "Impossible d'ouvrir ton navigateur."}
    _ps["page"] = "page"
    connexion._noter("ps5", message="J'attends ta copie…")
    _dire("Clique une fois dans la page, appuie sur contrôle A, puis sur contrôle C. Je m'occupe du reste.")
    return {"ok": True, "message": ""}


def associer_ps5(code) -> dict:
    """Étape 2 : le code à huit chiffres affiché par la console."""
    c, compte = _connus().get("ps5"), _compte()
    if not c or not compte:
        return {"ok": False, "message": A_CONNECTER}
    try:
        _ranger_cle(happy_ps5.associer(c["ip"], code, compte.numero))
    except happy_ps5.Erreur as e:
        return {"ok": False, "message": str(e)}
    _ps.update(conseil=False, refus=False)
    return {"ok": True, "message": "C'est fait : HAPPY peut allumer ta PS5 et la mettre en veille."}


def deconnecter_ps5() -> dict:
    connexion.arreter("ps5")
    _core.CONFIG["ps5_compte_jeton"] = ""
    _ranger_cle(None)
    _ps.update(compte=None, jeu={}, jeux=[], vu_jeu=0.0, vu_jeux=0.0, perdu=False, conseil=False, refus=False, page="", reveil=0.0, veille=0.0)
    return {"ok": True, "message": "Ta PS5 est déconnectée de HAPPY."}


def _suivre_ps5(e: dict):
    """Après chaque lecture de l'état : l'allumage est-il fini, et quel jeu tourne ?"""
    if e.get("allume"):
        _ps.update(reveil=0.0, conseil=False)
        if _compte() and not _ps["en_cours"] and time.time() - _ps["vu_jeu"] > JEU_S:
            _ps["en_cours"] = True
            threading.Thread(target=_relire_jeu, daemon=True, name="happy-ps5-jeu").start()
    else:
        _ps.update(jeu={}, vu_jeu=0.0, veille=0.0)


def _relire_jeu():
    c = _compte()
    try:
        if c:
            jeu = c.en_cours()
            if c is _ps["compte"]:                       # déconnecté pendant la lecture : rien à montrer
                _ps["jeu"] = jeu
            if time.time() - _ps["vu_jeux"] > JEUX_S:
                _ps.update(jeux=c.jeux(), vu_jeux=time.time())
    except happy_ps5.Perdu:
        if c is _ps["compte"]:
            _core.CONFIG["ps5_compte_jeton"] = ""
            _core.sauvegarder_config()
            _ps.update(compte=None, jeu={}, jeux=[], perdu=True)
    except Exception as e:
        _core.logger.info("Jeu en cours sur la PS5 illisible (%s).", type(e).__name__)
    finally:
        _ps.update(vu_jeu=time.time(), en_cours=False)


def _minutes_de(jeu: dict) -> int:
    return next((x["minutes"] for x in _ps["jeux"] if jeu.get("nom") and (x["id"] == jeu.get("id") or _norm(x["nom"]) == _norm(jeu["nom"]))), 0)


def _heures(minutes: int) -> str:
    return f"{minutes // 60} h" if minutes >= 60 else f"{minutes} min"


def _le_jeu(e: dict) -> str:
    """« : GTA VI (12 h de jeu) », ou « »."""
    if e.get("allume") and _compte() and not _ps["en_cours"] and time.time() - _ps["vu_jeu"] > 15:
        _ps["en_cours"] = True
        _relire_jeu()
    nom, m = _ps["jeu"].get("nom") or e.get("jeu", ""), _minutes_de(_ps["jeu"])
    return (f" : {nom}" + (f" ({_heures(m)} de jeu)" if m else "")) if nom else ""


def allumer_ps5() -> str:
    c, d = _connus().get("ps5"), _cle_ps5()
    if not c or not d:
        return A_CONNECTER
    e = happy_tele.etat_ps5(c["ip"])
    if e and e["allume"]:
        return "Ta PS5 est déjà allumée."
    try:
        happy_ps5.reveiller(c["ip"], d["cle"])
    except (happy_ps5.Erreur, OSError, ValueError):
        return happy_ps5.MUETTE
    if time.time() >= _ps["reveil"]:
        threading.Thread(target=_attendre_ps5, args=(c["ip"], d["cle"]), daemon=True, name="happy-ps5-reveil").start()
    _ps.update(reveil=time.time() + REVEIL_PS5_S, veille=0.0, conseil=False)
    return "J'allume ta PS5." if e else "J'envoie le signal d'allumage à ta PS5. Si elle est éteinte complètement, appuie sur son bouton."


def _attendre_ps5(ip: str, cle: str):
    time.sleep(PAS_PS5_S)
    while time.time() < _ps["reveil"]:
        try:
            e = happy_tele.etat_ps5(ip)
            if e and e["allume"]:
                break
            happy_ps5.reveiller(ip, cle)                 # la console en veille peut manquer un signal
        except Exception:
            pass
        time.sleep(PAS_PS5_S)
    else:
        _ps["conseil"] = _ps["reveil"] > 0
    _ps["reveil"], _etat["vu"] = 0.0, 0.0


def veille_ps5() -> str:
    c, d = _connus().get("ps5"), _cle_ps5()
    if not c or not d:
        return A_CONNECTER
    e = happy_tele.etat_ps5(c["ip"])
    if e and not e["allume"]:
        return "Ta PS5 est déjà en veille."
    _ps["reveil"] = 0.0
    try:
        happy_ps5.veille(c["ip"], d["cle"], d["secret"])
    except happy_ps5.Refusee as x:                       # la clé est gardée : le refus peut passer, et elle sert aussi à l'allumer
        _core.logger.info("PS5 : %s", x)
        _ps["refus"] = True
        return str(x)
    except happy_ps5.Erreur as x:
        return str(x)
    except Exception as x:
        _core.logger.info("Mise en veille de la PS5 impossible (%s).", type(x).__name__)
        return "La PS5 a refusé la mise en veille."
    _ps["refus"] = False
    _ps["veille"], _etat["vu"] = time.time() + VEILLE_S, 0.0
    return "Je mets ta PS5 en veille."


def _vue_ps5() -> dict:
    """Ce que la page montre de la connexion. Ni clé, ni numéro de compte."""
    co, compte, la = connexion.etat("ps5"), bool(_compte()), time.time()
    jeu = _ps["jeu"]
    return {"compte": compte, "associee": bool(_cle_ps5()), "perdu": _ps["perdu"], "etape": (_ps["page"] or "site") if co.get("actif") else "",
            "suivi": "" if co.get("ok") or co.get("annule") or co.get("message") == A_TOI_PS5 else str(co.get("message") or ""), "reveil": la < _ps["reveil"], "endort": la < _ps["veille"], "conseil": _ps["conseil"], "refus": _ps["refus"],
            "jeu": {"nom": jeu["nom"], "image": jeu["image"], "minutes": _minutes_de(jeu)} if jeu else None,
            "jeux": [{k: x[k] for k in ("nom", "image", "minutes")} for x in _ps["jeux"] if x["nom"] != jeu.get("nom")][:4]}


def _locaux() -> list:
    c, sortie = _connus(), []
    if c.get("tele"):
        e = _etat["tele"] or {}
        reveil = not e.get("allume") and time.time() < _reveil["fin"]
        app = _nom_app(e.get("app", "")) if e.get("allume") else ""
        sortie.append({"id": "tele", "type": "tele", "nom": c["tele"]["nom"], "allume": bool(e.get("allume")), "lu": _etat["tele"] is not None,
                       "reveil": reveil, "oubliee": bool(e.get("oubliee")), "detail": app, "volume": e.get("volume"), "muet": bool(e.get("muet")),
                       "app": e.get("app", ""), "applis": _fixe["applis"], "entrees": _fixe["entrees"], "reglable": bool(c["tele"].get("mac"))})
    if c.get("ps5"):
        e = _etat["ps5"] or {}
        sortie.append({"id": "ps5", "type": "ps5", "nom": c["ps5"]["nom"], "allume": bool(e.get("allume")), "lu": _etat["ps5"] is not None,
                       "muette": bool(e.get("muette")), "silencieuse": bool(c["ps5"].get("silencieuse")), "detail": _ps["jeu"].get("nom") or e.get("jeu", ""), "entree": _entree_ps5(), **_vue_ps5()})
    return sortie


def _de_ha(e: dict) -> dict:
    a, dom = e.get("attributes") or {}, e["entity_id"].split(".")[0]
    s = str(e.get("state", ""))
    r = {"id": e["entity_id"], "type": dom, "nom": _dom._nom(e), "lu": True, "absent": s in ("unavailable", "unknown"),
         "allume": s in ("on", "open", "opening", "playing", "heat", "cool", "heat_cool", "auto", "cleaning", "unlocked")}
    if dom == "light" and a.get("brightness") is not None:
        r["niveau"] = round(int(a["brightness"]) / 2.55)
    if dom == "climate":
        r.update(mesure=a.get("current_temperature"), consigne=a.get("temperature"))
    if dom == "sensor":
        r.update(mesure=s, allume=False)
    if dom == "cover":
        r["ouverture"] = a.get("current_position", 100 if s == "open" else 0)
    return r


def _piece_de(app: dict, pieces: list, zones: dict) -> str:
    noms = {_norm(p["nom"]): p["nom"] for p in pieces}
    if zones.get(app["id"]):
        return zones[app["id"]]
    texte = " " + _norm(app["nom"] + " " + app["id"].replace("_", " ").replace(".", " ")) + " "
    for n, vrai in noms.items():                         # « Lampe salon » va dans « Salon »
        if f" {n} " in texte:
            return vrai
    for mot, piece in MOTS_PIECES:
        if f" {mot} " in texte and _norm(piece) in noms:
            return piece
    return pieces[0]["nom"]


def _ranger_pieces(noms: list) -> list:
    """Des pièces posées l'une à côté de l'autre, en rangées, comme un plan simple."""
    tailles, sortie, x, z, haut = {n: (l, p) for n, l, p in PIECES_DE_BASE}, [], 0.0, 0.0, 0.0
    largeur = max(8.0, 4.0 * round(max(1, len(noms)) ** 0.5))
    for n in noms:
        l, p = tailles.get(n, (4, 3))
        if x and x + l > largeur:
            x, z, haut = 0.0, z + haut, 0.0
        sortie.append({"nom": n, "x": x, "z": z, "l": float(l), "p": float(p)})
        x, haut = x + l, max(haut, float(p))
    return sortie


def _plan() -> dict:
    d = _core.CONFIG.get("maison_plan")
    return d if isinstance(d, dict) else {}


def vue() -> dict:
    """Tout ce que la page montre, d'après le dernier état connu."""
    rafraichir()
    _rafraichir_ha()
    zones, noms_zones = {}, []
    for z in _ha["zones"] or []:
        noms_zones.append(str(z["nom"])[:30])
        zones.update({str(i): str(z["nom"])[:30] for i in z.get("entites") or []})
    plan, apps = _plan(), _locaux() + [_de_ha(e) for e in _ha["liste"]]
    pieces = plan.get("pieces") or _ranger_pieces(noms_zones[:PIECES_MAX] or [n for n, _, _ in PIECES_DE_BASE])
    noms, places = {p["nom"] for p in pieces}, plan.get("places") or {}
    for a in apps:
        p = places.get(a["id"]) or _piece_de(a, pieces, zones)
        a["piece"] = p if p in noms else pieces[0]["nom"]
    r = {k: _recherche[k] for k in ("actif", "message", "trouves", "fini")}
    return {"dispo": True, "ok": True, "appareils": apps, "pieces": pieces, "recherche": r, "ha": _dom.configure()}


# ------------------------------------------------------------------ chercher, connecter
def _noter(numero: int, **kw) -> bool:
    with _verrou:
        if _recherche["numero"] != numero:
            return False
        _recherche.update(kw)
        return True


def _nouvelle(message: str, **kw) -> int:
    with _verrou:
        _recherche.update(actif=True, fini=False, message=message, numero=_recherche["numero"] + 1, **kw)
        return _recherche["numero"]


def annuler():
    with _verrou:
        _recherche.update(actif=False, fini=False, message="", trouves=[], numero=_recherche["numero"] + 1)
    return {"ok": True, "message": ""}


def chercher() -> dict:
    if _recherche["actif"]:
        return {"ok": True, "message": _recherche["message"]}
    numero = _nouvelle("Je cherche ta télé et ta console…", trouves=[])

    def faire():
        trouves, message = [], ""
        try:
            teles, consoles = _chercher_partout()
            if _recherche["numero"] != numero:
                return
            connus = _connus()
            for a in consoles:
                # rien à accepter sur la console : elle est ajoutée tout de suite (et retrouvée si la box a changé son adresse)
                if not connus.get("ps5"):
                    _garder("ps5", {k: a[k] for k in ("ip", "nom", "silencieuse") if a.get(k)})
                elif len(consoles) == 1:
                    _garder("ps5", {**connus["ps5"], "ip": a["ip"]})
                trouves.append({**a, "connecte": True})
            for a in teles:
                deja = connus.get("tele")
                if deja and len(teles) == 1 and deja["ip"] != a["ip"]:
                    _garder("tele", {**deja, "ip": a["ip"]})
                trouves.append({**a, "connecte": bool(deja)})
            _etat["vu"] = 0.0
            if not trouves:
                message = "Je n'ai rien trouvé. Allume ta télé et ta console, vérifie qu'elles sont sur la même box que ce PC, puis réessaie."
        except Exception:
            _core.logger.exception("Recherche des appareils impossible")
            message = "La recherche n'a pas marché. Réessaie."
        _noter(numero, actif=False, fini=True, trouves=trouves, message=message)
    threading.Thread(target=faire, daemon=True, name="happy-appareils-recherche").start()
    return {"ok": True, "message": _recherche["message"]}


def connecter_tele(ip: str) -> dict:
    ip = str(ip or "").strip()
    if not happy_tele.prive(ip):
        return {"ok": False, "message": "Cette adresse n'est pas sur ton réseau."}
    if _recherche["actif"]:
        return {"ok": True, "message": _recherche["message"]}
    nom = next((a["nom"] for a in _recherche["trouves"] if a["ip"] == ip and a["type"] == "tele_lg"), "Télé LG")
    numero = _nouvelle("Je me connecte à la télé…")

    def faire():
        global _tele
        message, t = "Je n'arrive pas à joindre la télé. Vérifie qu'elle est allumée, puis réessaie.", happy_tele.TeleLG(ip)
        ok = False
        try:
            t.connecter(question=lambda: _noter(numero, message="Regarde ta télé : une question s'affiche. Choisis « Oui » avec la télécommande."),
                        annule=lambda: _recherche["numero"] != numero)
            if not _noter(numero):
                return
            _core.CONFIG["tele_lg_jeton"] = t.cle
            _garder("tele", {"ip": ip, "nom": nom, "mac": t.adresse_mac()})
            with _verrou:
                _tele, t = t, None
            _etat.update(tele=None, vu=0.0)
            _fixe["vu"] = 0.0
            ok, message = True, "Ta télé est connectée."
        except happy_tele.Refus:
            message = "La télé n'a pas donné son accord. Réessaie, puis choisis « Oui » sur la télé."
        except OSError:
            pass
        except Exception:
            _core.logger.exception("Connexion à la télé impossible")
        finally:
            if t:
                t.fermer()
            _noter(numero, actif=False, fini=False, message="" if ok else message, trouves=[] if ok else _recherche["trouves"])
    threading.Thread(target=faire, daemon=True, name="happy-tele-connexion").start()
    return {"ok": True, "message": _recherche["message"]}


def oublier(quoi: str) -> dict:
    global _tele
    if quoi not in ("tele", "ps5"):
        return {"ok": False, "message": "Appareil inconnu."}
    _garder(quoi, None)
    _etat[quoi] = None
    if quoi == "tele":
        _core.CONFIG["tele_lg_jeton"] = ""
        _core.sauvegarder_config()
        with _verrou:
            t, _tele = _tele, None
        if t:
            t.fermer()
        _fixe.update(applis=[], entrees=[], vu=0.0)
    else:
        deconnecter_ps5()
    return {"ok": True, "message": "Appareil retiré."}


# ------------------------------------------------------------------ agir
def _plus_proche(voulu: str, liste: list):
    q = _norm(voulu)
    if not q:
        return None
    for juste in (lambda n: n == q, lambda n: n.startswith(q), lambda n: q in n or (len(n) > 2 and n in q)):
        for x in liste:
            if juste(_norm(x["nom"])) or x["id"] == voulu:
                return x
    return None


def tele(action: str, valeur: str = "") -> str:
    """Pilote la télé LG."""
    t = _la_tele()
    if not t:
        return "Aucune télé connectée : page « Ma maison », puis « Chercher mes appareils »."
    act, v = _norm(action), _dom._nombre(valeur)
    try:
        if re.search(r"allum|reveil", act):
            if t.etat()["allume"]:
                return "La télé est déjà allumée."
            t.allumer()
            _reveil["fin"] = time.time() + REVEIL_S
            texte = "J'allume la télé. Si elle reste éteinte, active « Allumer la télé avec le mobile » (ou « via le Wi-Fi ») dans ses réglages."
        elif re.search(r"etein|coupe la tele|arret", act):
            if not t.etat()["allume"]:
                return "La télé est déjà éteinte."
            t.demander("system/turnOff")
            t.fermer()
            _etat["tele"] = {"allume": False}
            _reveil["fin"] = 0.0
            return "Télé éteinte."
        elif re.search(r"muet|coupe|(remet|retabli|reactiv).*son", act):
            muet = not re.search(r"remet|retabli|reactiv|desactiv|non", act + " " + _norm(valeur))
            t.demander("audio/setMute", mute=muet)
            texte = "Son de la télé coupé." if muet else "Son de la télé remis."
        elif re.search(r"volume|son|monte|baisse", act):
            if v is None:
                sens = 5 if re.search(r"mont|plus|fort|augment", act + " " + _norm(valeur)) else -5
                v = (t.etat().get("volume") or 0) + sens
            v = max(0, min(100, int(v)))
            t.demander("audio/setVolume", volume=v)
            texte = f"Volume de la télé à {v}."
        elif re.search(r"pause", act):
            t.demander("media.controls/pause")
            texte = "Télé en pause."
        elif re.search(r"lecture|reprend|play", act):
            t.demander("media.controls/play")
            texte = "Lecture."
        elif re.search(r"lance|ouvr|appli|source|entree|hdmi|passe|mets|affiche", act):
            _charger_listes(t)
            if re.search(r"ps ?5|playstation|console", _norm(valeur)) and _entree_ps5():
                e = next((x for x in _fixe["entrees"] if x["id"] == _entree_ps5()), None)
            else:
                e = _plus_proche(valeur, _fixe["entrees"])
            if e:
                t.demander("tv/switchInput", inputId=e["id"])
                texte = f"La télé affiche {e['nom']}."
            else:
                a = _plus_proche(valeur, _fixe["applis"])
                if not a:
                    return f"Je ne trouve pas « {valeur} » sur la télé."
                t.demander("system.launcher/launch", id=a["id"])
                texte = f"{a['nom']} est lancé sur la télé."
        else:
            return f"Je ne sais pas faire « {action} » sur la télé."
    except happy_tele.Refus:
        return "La télé a oublié HAPPY : reconnecte-la dans « Ma maison »."
    except OSError:
        return ETEINTE
    except RuntimeError as e:
        if str(e).startswith("Je ne connais"):           # l'adresse manque pour l'allumer : la phrase dit quoi faire
            return str(e)
        _core.logger.info("Télé : %s refusé (%s).", act, str(e)[:120])
        return "La télé n'a pas voulu."
    finally:
        _etat["vu"] = 0.0                                # la page relit tout de suite
    return texte


def _charger_listes(t):
    if not _fixe["entrees"] and not _fixe["applis"]:
        _fixe.update(applis=t.applis(), entrees=t.entrees(), vu=time.time())


def ps5(action: str) -> str:
    c = _connus().get("ps5")
    if not c:
        return "Aucune console connectée : page « Ma maison », puis « Chercher mes appareils »."
    if re.search(r"fini", _norm(action)):
        return fini_de_jouer()
    if re.search(r"^allume(r|)\b|reveil|demarr", _norm(action)):
        return allumer_ps5()
    if re.search(r"etein|en veille|arret|endor", _norm(action)):
        return veille_ps5()
    if re.search(r"jou|affich|tele|source|mets", _norm(action)):
        return jouer()
    e = happy_tele.etat_ps5(c["ip"])
    if e is None and c.get("silencieuse"):
        return "Ta PS5 est sur ton réseau, mais elle ne me dit pas si elle est allumée."
    if e is None:
        return "Ta PS5 ne répond pas : elle est éteinte, ou en veille sans réseau."
    return f"Ta PS5 est allumée{_le_jeu(e)}." if e["allume"] else "Ta PS5 est en veille."


def _bouton_ps() -> str:
    """La console aussi, quand elle est connectée ; sinon, ce qu'il reste à faire à la main."""
    if _cle_ps5():
        return " J'allume aussi la console." if allumer_ps5().startswith("J'") else ""
    e = happy_tele.etat_ps5(_connus()["ps5"]["ip"])
    return " Allume la console avec ta manette." if e and not e["allume"] else ""


def jouer() -> str:
    """La télé sur la PS5, en l'allumant d'abord s'il le faut."""
    t = _la_tele()
    if not t:
        return "Connecte d'abord ta télé LG : page « Ma maison », puis « Chercher mes appareils »."
    try:
        allumee = t.etat().get("allume")
        if allumee:
            _charger_listes(t)
    except happy_tele.Refus:
        return "La télé a oublié HAPPY : reconnecte-la dans « Ma maison »."
    except (OSError, RuntimeError):
        allumee = False
    if not _entree_ps5():
        return "Dis-moi d'abord sur quelle prise HDMI est ta PS5 : touche-la dans « Ma maison »."
    if allumee:
        texte = tele("source", "PS5")
        return texte + _bouton_ps() if texte.startswith("La télé affiche") else texte
    texte = tele("allumer")
    if not texte.startswith("J'allume"):
        return texte
    threading.Thread(target=_passer_sur_ps5, args=(t,), daemon=True, name="happy-jouer").start()
    return "J'allume la télé et je la mets sur ta PS5." + _bouton_ps()


def _passer_sur_ps5(t):
    fin = time.time() + REVEIL_S
    while time.time() < fin and t is _tele:
        time.sleep(PAS_REVEIL_S)
        try:
            if t.etat().get("allume") and tele("source", "PS5").startswith("La télé affiche"):
                return
        except Exception:                                # elle démarre : on réessaie jusqu'à la fin du délai
            continue


def fini_de_jouer() -> str:
    if _cle_ps5():
        console = veille_ps5()
        return console + " " + tele("éteindre") if _la_tele() else console
    texte = tele("éteindre")
    if not texte.startswith("Télé éteinte"):
        return texte
    return "Télé éteinte. Ta PS5 se met en veille avec elle si la liaison HDMI est activée dans ses paramètres."


# ------------------------------------------------------------------ une phrase, sans passer par l'IA
_PS5 = re.compile(r"\bps ?5\b|\bplay ?station\b|\bplay ?5\b|\b(ma|la) console\b")
_TELE = re.compile(r"\b(tele|television|tv)\b")
# une condition, un délai, une question d'achat, deux ordres dans la phrase : c'est à l'IA de comprendre
_TROP = re.compile(r"\b(si|quand|lorsque|puis|ensuite|apres|avant|demain|minutes?|heures?|prix|coute|acheter|vendre|pourquoi|comment|conseil\w*|meilleur\w*)\b"
                   r"|\b(dans|a|vers) \d+ ?(h|min)|\bet (allume|eteins|mets|lance|ouvre|ferme|baisse|monte|envoie|dis)\b")
_SUITE = r"( (moi|la|ma|le|mon|ta|cette|console|(ps|play) ?5|play ?station( ?5)?|s.il te plait|stp|maintenant|tout de suite|a distance))*"
_POINT = re.compile(r"\b(est|es|elle|etat)\b.*\b(allume\w*|eteint\w*|veille|marche|connecte\w*|tourne)\b|\betat\b|\b(allumee|eteinte)s? ?\?|a quoi .*\bjou|quel jeu")
_ORDRES_TELE = ((r"\b(remets?|retablis|reactive) (le |du )?son\b", "remettre le son"), (r"\b(coupe|enleve) (le |du )?son\b|\bmuet", "muet"),
                (r"\b(monte|augmente)\b|\bplus fort", "volume plus"), (r"\b(baisse|diminue)\b|\bmoins fort", "volume moins"),
                (r"^(allume|reveille)\b", "allumer"), (r"^(eteins|arrete|coupe la)\b", "éteindre"),
                (r"\bpause\b", "pause"), (r"^(reprends|relance)\b|\blecture\b", "lecture"))


def comprendre(texte: str, sur: str = ""):
    """La réponse à une phrase simple sur la télé ou la PS5, ou None. `sur` : l'appareil touché dans la page, quand la phrase ne le nomme pas."""
    n = re.sub(r"\s+", " ", _norm(texte)).strip(" .!")
    n = re.sub(r"^((dis|ok|hey) )?(happy|kairo)\b[ ,:]*|^(est-ce que|est ce que|tu peux|peux-tu|peux tu) ", "", n)
    n = re.sub(r"\b(allum|coup|baiss|mont|lanc)er\b", r"\1e", re.sub(r"^eteindre\b", "eteins", re.sub(r"^mettre\b", "mets", n)))
    if not presents() or len(n) > 90 or _TROP.search(n):
        return None
    console, tele_dite = bool(_PS5.search(n)), bool(_TELE.search(n))
    if not console and not tele_dite:
        console, tele_dite = sur == "ps5", sur == "tele"
        if _compte() and re.fullmatch(r"(a )?(quoi|quel jeu)( est-ce que| est ce que)? je joue( en ce moment)? ?\??", n):
            console = True
    if console and (_connus().get("ps5") or _connus().get("tele")):
        if re.search(r"\b(fini|arrete) de jouer", n):
            return fini_de_jouer()
        if re.fullmatch(r"(eteins|arrete|coupe)" + _SUITE + r"|(mets|passe|eteins)" + _SUITE + r" en (mode )?(veille|repos)" + _SUITE, n):
            return ps5("éteindre")
        if re.fullmatch(r"(allume|reveille|demarre)" + _SUITE, n):
            return ps5("allumer")
        if _POINT.search(n):
            return ps5("état")
        if re.search(r"^(mets|passe|affiche|montre|bascule|va|on joue|je (veux|vais) jouer|jouer|lance)\b", n) and re.fullmatch(
                r"(mets|passe|affiche|montre|bascule|va|on joue|je (veux|vais) jouer|jouer|lance)?[ -]*(moi )?((sur|a|avec) )?((la|ma) )?"
                r"(ps ?5|play ?station( 5)?|play ?5|console)?( (sur|a) (la|ma) (tele|television|tv))?", n):
            return jouer()
        if sur != "ps5" or tele_dite or _PS5.search(n):
            return None
        tele_dite = bool(re.search(r"\bson\b|volume|fort|muet", n))          # « monte le son » devant la PS5 : c'est celui de la télé
    if not tele_dite or not _connus().get("tele"):
        return None
    if _POINT.search(n) and not re.match(r"allume\b(?!e)|eteins", n):
        return piloter_tele("état")
    v = re.search(r"\b(?:volume|son)\b.*?\ba (\d{1,3})\b", n)
    if v:
        return tele("volume", v.group(1))
    for motif, ordre in _ORDRES_TELE:
        if re.search(motif, n):
            if ordre in ("allumer", "éteindre") and not re.fullmatch(r"(allume|reveille|eteins|arrete|coupe)( (la|ma|le|cette))?( (tele|television|tv))?( (lg|du salon|s'il te plait|stp))*", n):
                return None                              # « allume la lampe à côté de la télé »
            return tele(*ordre.split(" ")) if ordre.startswith("volume ") else tele(ordre)
    m = re.fullmatch(r"(?:mets|lance|ouvre|passe(?: sur)?|affiche) (?:moi )?(.{2,40}?)(?: (?:sur|a) (?:la |ma )?(?:tele|television|tv))?", n)
    if m and not re.fullmatch(r"(la |ma )?(tele|television|tv)", m.group(1)):
        return tele("lancer", m.group(1))
    return None


def traiter_reflexe(t: str, original: str = ""):
    if getattr(getattr(_core, "_local_lecteur", None), "distant", False):
        return None
    return comprendre(original or t)


def demander(texte: str, sur: str = "") -> dict:
    """La barre de la page. inconnu=True : la page passe la phrase à HAPPY, comme dans la conversation."""
    texte = str(texte or "").strip()[:300]
    if not texte:
        return {"ok": False, "message": "Écris ce que tu veux faire."}
    reponse = comprendre(texte, sur if sur in ("tele", "ps5") else "")
    return {"ok": True, "message": reponse} if reponse else {"ok": True, "message": "", "inconnu": True}


def piloter_tele(action: str, valeur: str = "", appareil: str = "tele") -> str:
    """Outil de l'IA : la télé et la PS5."""
    if re.search(r"ps ?5|playstation|console", _norm(appareil)):
        return ps5(action)
    if re.search(r"etat|allumee ", _norm(action) + " "):
        rafraichir(attendre=True)
        a = next((x for x in _locaux() if x["id"] == "tele"), None)
        if not a:
            return tele(action)
        return (f"Télé allumée, {a['detail'] or 'sans appli connue'}, volume {a['volume']}." if a["allume"] else "Télé éteinte.")
    return tele(action, valeur)


def agir(ident: str, action: str, valeur="") -> dict:
    """Un bouton de la page."""
    ident, action, valeur = str(ident), str(action)[:30], str(valeur)[:80]
    if ident == "tele":
        texte = tele(action, valeur)
        return {"ok": bool(re.match(r"(J'allume|Télé (éteinte|en pause)|Son de|Volume de|La télé affiche|Lecture)|.* est lancé sur la télé", texte)), "message": texte}
    if ident == "ps5":
        if not _connus().get("ps5"):
            return {"ok": False, "message": "Appareil inconnu."}
        if action == "entree":
            _garder("ps5", {**_connus()["ps5"], "entree": valeur})
            return {"ok": True, "message": "C'est noté."}
        texte = ps5(action)
        return {"ok": bool(re.match(r"La télé affiche|J'|Télé éteinte|Ta PS5 est|Je mets", texte)), "message": texte}
    if not re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", ident):
        return {"ok": False, "message": "Appareil inconnu."}
    texte = _dom.maison_action(ident, action, valeur)
    _ha["vu"] = 0.0
    return {"ok": texte.startswith("Fait") and "Non fait" not in texte, "message": texte}


# ------------------------------------------------------------------ le plan
def definir_plan(plan) -> dict:
    """Le plan envoyé par la page : tout est borné, et un nom de pièce est unique."""
    if plan is None:
        _core.CONFIG["maison_plan"] = {}
        _core.sauvegarder_config()
        return {"ok": True, "message": "Pièces remises comme au départ."}
    pieces, vus = [], set()
    try:
        for p in list(plan["pieces"])[:PIECES_MAX]:
            nom = re.sub(r"[\x00-\x1f<>]", "", str(p["nom"])).strip()[:30]
            if not nom or nom in vus:
                continue
            vus.add(nom)
            x, z, l, q = (float(p[k]) for k in ("x", "z", "l", "p"))
            if not all(abs(n) < 1000 for n in (x, z, l, q)):
                raise ValueError("hors limites")
            pieces.append({"nom": nom, "x": round(max(-40, min(40, x)), 2), "z": round(max(-40, min(40, z)), 2),
                           "l": round(max(TAILLE[0], min(TAILLE[1], l)), 2), "p": round(max(TAILLE[0], min(TAILLE[1], q)), 2)})
        places = {str(k)[:120]: str(v)[:30] for k, v in list(dict(plan.get("places") or {}).items())[:200] if str(v)[:30] in vus}
    except (KeyError, TypeError, ValueError, AttributeError):
        return {"ok": False, "message": "Plan illisible."}
    if not pieces:
        return {"ok": False, "message": "Garde au moins une pièce."}
    _core.CONFIG["maison_plan"] = {"pieces": pieces, "places": places}
    _core.sauvegarder_config()
    return {"ok": True, "message": ""}


def http(c: dict) -> dict:
    """POST /api/domotique."""
    action = str(c.get("action", ""))
    if action == "ps5":
        faire = {"connecter": connecter_ps5, "fini": avant_page_ps5, "page": page_ps5, "associer": lambda: associer_ps5(c.get("code", "")), "deconnecter": deconnecter_ps5,
                 "annuler": lambda: (connexion.arreter("ps5"), {"ok": True, "message": ""})[1]}.get(str(c.get("quoi", "")))
        r = faire() if faire else {"ok": False, "message": "Action inconnue."}
    elif action == "agir":
        r = agir(c.get("id", ""), c.get("quoi", ""), c.get("valeur", ""))
    elif action == "plan":
        r = definir_plan(c.get("plan"))
    else:
        faire = {"demander": lambda: demander(c.get("texte"), str(c.get("sur", ""))), "chercher": chercher, "annuler": annuler, "connecter": lambda: connecter_tele(c.get("ip")), "oublier": lambda: oublier(str(c.get("id", "")))}.get(action)
        r = faire() if faire else {"ok": False, "message": "Action inconnue."}
    return {**vue(), **r}


def contexte() -> str:
    return " Télé LG et PS5 de la maison : piloter_tele, aussi pour savoir si elles sont allumées et quel jeu tourne (jamais pour l'écran du PC)." if presents() else ""


def enregistrer(core, domotique):
    global _core, _dom
    _core, _dom = core, domotique
    for cle, vide in (("maison_appareils", {}), ("maison_plan", {}), ("tele_lg_jeton", ""), ("ps5_compte_jeton", ""), ("ps5_console_cle", "")):
        core.CONFIG.setdefault(cle, vide)
    core.OUTILS_DISPONIBLES["piloter_tele"] = domotique._tolerant(piloter_tele)
    if "piloter_tele" not in {t["function"]["name"] for t in core.TOOLS}:
        core.TOOLS.append(domotique._schema(
            "piloter_tele", "Pilote la télé LG du salon : allumer, éteindre, volume, couper le son, pause, lecture, lancer une appli (Netflix, YouTube…), "
            "changer de source (HDMI 1, PS5). Pour la PS5 : allumer, mettre en veille, état et jeu en cours. Jamais pour l'ordinateur.",
            {"action": {"type": "string", "description": "allumer, éteindre, volume, muet, remettre le son, pause, lecture, lancer, source, état"},
             "valeur": {"type": "string", "description": "Volume ('20', 'plus', 'moins'), nom de l'appli ou de la source ('Netflix', 'HDMI 1', 'PS5')."},
             "appareil": {"type": "string", "description": "'tele' (par défaut) ou 'ps5'."}}, ["action"]))
    modules = getattr(core, "MODULES", None)
    if isinstance(modules, list) and sys.modules[__name__] not in modules:
        modules.append(sys.modules[__name__])            # « ma PS5 est allumée ? » : une réponse sûre et immédiate, sans IA
    groupes = getattr(core, "GROUPES_OUTILS_MODULES", None)
    if groupes is not None:
        groupes.append((r"\bt[ée]l[ée]\b|t[ée]l[ée]vision|\btv\b|\blg\b|ps ?5|playstation|console|netflix|hdmi", {"piloter_tele"}))
    contextes = getattr(core, "CONTEXTES_VOIX", None)
    if contextes is not None:
        contextes.append(lambda question="": contexte())

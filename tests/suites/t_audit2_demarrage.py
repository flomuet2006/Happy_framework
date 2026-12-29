import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Audit n° 2, points 15 à 21 : faux plantages, mode sans échec, lectures qui échouent, fermeture, deux versions, clés de Google, test de mémoire.
import http.client, json, os, socket, subprocess, sys, tempfile, threading, time
from types import SimpleNamespace as NS
from audit2 import preparer, verifie, fin
preparer("demarrage", RACINE)

CODE = ("import sys,time;sys.path.insert(0,%r);import happy as j;print(j.CRASH_PRECEDENT_DETECTE, j.SAFE_MODE_ACTIF, flush=True);"
        "sys.stdin.readline() if sys.argv[1]=='attend' else None;"
        "import os; os._exit(1) if sys.argv[1]=='plante' else None") % RACINE
MAISON = tempfile.mkdtemp(prefix="home_audit2_double_")


def lancer(quoi, maison=MAISON):
    return subprocess.Popen([sys.executable, "-X", "utf8", "-c", CODE, quoi], env=dict(os.environ, HOME=maison, USERPROFILE=maison), stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")


def dit(p):
    for ligne in p.stdout:
        if ligne.startswith(("True", "False")):
            return ligne.strip()
    return "(rien)"


def session(maison=MAISON):
    for d, _, noms in os.walk(maison):
        if "session.json" in noms:
            return json.load(open(os.path.join(d, "session.json"), encoding="utf-8"))
    return {}


print("=== n° 15) ouvrir HAPPY une deuxième fois n'est pas un plantage")
premier = lancer("attend"); r = dit(premier)
verifie("premier lancement", r == "False False", r)
for i in range(4):
    p = lancer("normal"); r = dit(p); p.wait()
    if i in (0, 3):
        verifie(f"lancement en plus n° {i + 1} : pas de plantage, pas de mode sans échec", r == "False False", r)
verifie("la session du premier est toujours ouverte", session().get("session_ouverte") is True and not session().get("crashs_consecutifs"), session())
premier.stdin.write("\n"); premier.stdin.close(); premier.wait()
verifie("fermé proprement", session().get("session_ouverte") is False, session())
print("  un vrai plantage est toujours compté")
for i, bon in enumerate(("False False", "True False", "True False", "True True")):
    p = lancer("plante"); r = dit(p); p.wait()
    verifie(f"plantage n° {i + 1} : {bon}", r == bon, r)

import happy as j
import happy_demarrage as D
import happy_serveur as S
import happy_systeme as SY
j.parler = lambda *a, **k: None
j.sauvegarder_config = lambda *a, **k: None

print("=== n° 16) quitter le mode sans échec")
serveur, _ = S.lancer_serveur()


def appel(methode, chemin, corps=None):
    c = http.client.HTTPConnection("127.0.0.1", serveur.server_address[1], timeout=8)
    c.request(methode, chemin, None if corps is None else json.dumps(corps), {"X-Jarvis-Token": serveur.jeton, "Content-Type": "application/json"})
    r = c.getresponse()
    return r.status, json.loads(r.read() or b"{}")


j.SAFE_MODE_ACTIF, j.client_ia, j.CLE_API, j.IA_DISPONIBLE = True, None, "gsk_essai", True
vrai_client, j._creer_client_ia = j._creer_client_ia, lambda cle: NS(cle=cle)
j._ecrire_etat_session({**j._lire_etat_session(), "crashs_consecutifs": 3})
safe = [c for c in S.diag.controles(j, S.CTRL, None, reseau=False) if c["id"] == "safe"]
verifie("le Diagnostic propose un bouton", bool(safe) and safe[0].get("action") == "reactiver", safe)
s, r = appel("POST", "/api/diagnostic", {"action": "reactiver"})
verifie("le bouton réactive l'IA et la voix", r.get("ok") and not j.SAFE_MODE_ACTIF and getattr(j.client_ia, "cle", "") == "gsk_essai", (s, r))
verifie("le compteur de plantages est remis à zéro", j._lire_etat_session()["crashs_consecutifs"] == 0)
verifie("la page le sait", appel("GET", "/api/etat")[1]["stats"]["safe"] is False)
page = open(os.path.join(RACINE, "web", "app.js"), encoding="utf-8").read()
verifie("la page affiche le bouton", "c.action" in page and "action: c.action" in page)
j._creer_client_ia, j.client_ia, j.CLE_API = vrai_client, None, ""

print("=== n° 17) une lecture qui échoue reçoit une réponse")
vrai, GARDE = S.Gestionnaire._api_get, []


def casse(*a):
    raise ValueError("panne simulée")


S.Gestionnaire._api_get = casse
try:
    s, r = appel("GET", "/api/etat")
except Exception as e:
    s, r = type(e).__name__, {}
verifie("erreur 500 et un message", s == 500 and r.get("erreur"), (s, r))
S.Gestionnaire._api_get = vrai
verifie("la suivante marche", appel("GET", "/api/etat")[0] == 200)
import happy_mobile as M
import logging


class Note(logging.Handler):
    def emit(self, rec):
        GARDE.append(rec.getMessage())


j.logger.addHandler(Note())
for nom, classe in (("PC", S.Gestionnaire), ("téléphone", M.GestionnaireMobile)):
    for erreur in (ConnectionAbortedError, BrokenPipeError, ConnectionResetError):
        class Ferme(classe):
            def __init__(self):
                self.close_connection, self.request_version, self.requestline, self.headers = False, "HTTP/1.1", "GET / HTTP/1.1", {}
                self.server, self.client_address = NS(service=None), ("127.0.0.1", 1)
                self.wfile = NS(write=self._refuse, flush=lambda: None)

            def _refuse(self, *a):
                raise erreur(10053, "page fermée")
        try:
            f = Ferme(); f._repondre(200, "{}"); r = f.close_connection
        except Exception as e:
            r = repr(e)
        verifie(f"{nom} : page fermée trop vite ({erreur.__name__}), rien dans le journal", r is True and not GARDE, (r, GARDE))

print("=== n° 18) rien de nouveau ne part à la fermeture")
import concurrent.futures.thread as F
import happy_reseau as N
presents = [{"ip": "192.0.2.10", "mac": "aa:bb:cc:dd:ee:01"}]
APPELS = []


def resoudre(ip):
    APPELS.append(ip)
    return True, "aa:bb:cc:dd:ee:01"


N._outils()._ecrire(N.FICHIER, {"appareils": {"aa:bb:cc:dd:ee:01": {"mac": "aa:bb:cc:dd:ee:01", "ip": "192.0.2.10", "present": True, "dernier": time.time()}}})
verifie("avant : l'appareil est interrogé", N.verifier_presence(presents, resoudre) == presents and N.suivre_une_fois(resoudre=resoudre) == [] and len(APPELS) == 2, APPELS)
APPELS.clear(); F._shutdown = True                      # ce que fait Python quand il se ferme
try:
    r = (N.verifier_presence(presents, resoudre), N.suivre_une_fois(resoudre=resoudre))
except Exception as e:
    r = repr(e)
F._shutdown = False
verifie("Python se ferme : pas d'erreur, la liste est gardée", r == (presents, []), r)
fil = threading.Thread(target=N._suivre, args=(N._FIN,) if hasattr(N, "_FIN") else (threading.Event(),), daemon=True)
N.accredite, N._resoudre, N._box_ip = (lambda: True), resoudre, (lambda: "")
fil.start(); time.sleep(0.3)
S.CTRL.arreter(); fil.join(2)
verifie("« Quitter » arrête la surveillance du réseau", not fil.is_alive())
APPELS.clear()
verifie("et plus rien ne part ensuite", N.verifier_presence(presents, resoudre) == presents and N.suivre_une_fois(resoudre=resoudre) == [] and not APPELS, APPELS)

print("=== n° 19) une version plus ancienne utilise les mêmes données")
AVIS = []
etat = lambda **k: j._ecrire_etat_session({"session_ouverte": False, "crashs_consecutifs": 0, **k})


def ouvrir():
    j.AUTRE_VERSION = ""
    D.marquer_session_demarree()
    r = j.AUTRE_VERSION
    D.marquer_session_terminee()
    return r


try:
    etat(); verifie("premier lancement : rien à dire", ouvrir() == "")
    verifie("même version : rien à dire", ouvrir() == "")
    vraie, j.VERSION_JARVIS = j.VERSION_JARVIS, "99.1.0"
    verifie("mise à jour : rien à dire", ouvrir() == "")
    j.VERSION_JARVIS = vraie
    r = ouvrir()
    verifie("l'ancien prévient, avec les deux numéros", "99.1" in r and j.VERSION_AFFICHEE in r and "plus ancien" in r, r)
    verifie("il le redit tant que rien ne change", "99.1" in ouvrir())
    etat(); ouvrir()
    vieux = json.load(open(j.CHEMIN_ETAT_SESSION, encoding="utf-8"))
    json.dump(vieux, open(j.CHEMIN_ETAT_SESSION, "w", encoding="utf-8"))
    os.utime(j.CHEMIN_ETAT_SESSION, (time.time() + 600, time.time() + 600))          # la 10.2 réécrit ce fichier sans dire qui elle est
    r = ouvrir()
    verifie("une 10.2 ouverte entre-temps est signalée", "plus ancien" in r, r)
    verifie("... une seule fois", ouvrir() == "")
    j.AUTRE_VERSION = "Deux HAPPY"
    d = [c for c in S.diag.controles(j, S.CTRL, None, reseau=False) if c["id"] == "autre_version"]
    verifie("le Diagnostic le montre", bool(d) and d[0]["statut"] == "attention", d)
    j.AUTRE_VERSION = ""
except AttributeError as e:
    verifie("deux versions", False, e)

print("=== n° 20) un refus de Google est vu")
import happy_cles_auto as K
nav = K.__dict__
classe = next(c for c in nav.values() if isinstance(c, type) and hasattr(c, "refusee"))
o = classe.__new__(classe); o._nav = object()
for url, bon in (("https://accounts.google.com/v3/signin/rejected?x=1", True), ("https://accounts.google.com/v3/signin/identifier", False), ("https://exemple.fr/signin/rejected", False)):
    o._pages = lambda: [NS(url=url)]
    verifie(f"{url} -> {bon}", o.refusee() is bon)

print("=== n° 21) le test de mémoire annonce son vrai résultat")
import happy_docteur as DR
DITS = []
DR._annoncer = lambda r: DITS.append(r)


def operer(resultats, recos=("test_memoire",)):
    DITS.clear()
    DR._etat.update(en_cours="", analyse={"t": time.time(), "categories": {"x": {"recos": [{"id": i, "titre": i} for i in recos]}}})
    DR.appliquer = lambda ids: resultats[ids[0]]
    DR.operer()
    for _ in range(50):
        if DITS:
            break
        time.sleep(.02)
    return DITS[0] if DITS else {}


r = operer({"test_memoire": {"ok": True, "message": "0 réparation", "entrees": [{"id": "test_memoire", "ok": False, "resultat": "mdsched.exe introuvable"}]}})
verifie("raté : HAPPY le dit", r.get("ok") is False and "Redémarrer maintenant" not in r["message"] and "n'a pas pu" in r["message"], r)
r = operer({"test_memoire": {"ok": False, "message": "Une opération est déjà en cours."}})
verifie("refusé : HAPPY dit pourquoi", r.get("ok") is False and "déjà en cours" in r["message"], r)
r = operer({"test_memoire": {"ok": True, "message": "1 réparation", "entrees": [{"id": "test_memoire", "ok": True, "resultat": "ouvert"}]}})
verifie("réussi : la fenêtre de Windows est expliquée", r.get("ok") is True and "Redémarrer maintenant" in r["message"], r)
r = operer({"verifier_disque": {"ok": True, "message": "1 réparation sur 1 réussie."}, "test_memoire": {"ok": False, "message": "non"}}, ("verifier_disque", "test_memoire"))
verifie("le disque réussi, la mémoire non : les deux sont dits", r.get("ok") is False and "1 réparation sur 1" in r["message"], r)
fin()

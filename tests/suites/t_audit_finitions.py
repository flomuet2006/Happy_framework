import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.4 (audit, points 11, 14, 15 et 17) : « stop » ne ferme plus HAPPY, une voix inconnue, les règles des pages, les erreurs
# écrites dans le journal, les versions fixées et le navigateur des tests.
import base64, hashlib, json, logging, os, re, sys, tempfile, threading, time, urllib.request
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_audit_finitions_")
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_pc as P
import happy_locuteurs as L
import happy_serveur as S
j._prononcer = lambda *a: None
dit, ecrit, coupes, faits = [], [], [], []
vrai_parler, j.parler = j.parler, lambda x, *a, **k: dit.append(str(x))
j._sortie = lambda x: ecrit.append(str(x))
j.arreter_parole = lambda: coupes.append(1)
j.monter_volume = lambda *a: faits.append("volume"); j.verrouiller_session = lambda *a: faits.append("verrou")
P.lancer_application = P.ouvrir_application = lambda *a, **k: faits.append("application") or "ouvert"


def verifie(nom, vrai):
    print("  ", "ok  " if vrai else "FAUX", nom)


def dire(p, vocal=False):
    for l in (dit, ecrit, coupes, faits):
        l.clear()
    return j.traiter_commande(p, vocal=vocal)


print("=== 1) « stop » coupe la parole, « au revoir » ferme (point 14)")
for p in ("stop", "Stop !", "Happy, stop", "arrête-toi", "tais-toi", "silence"):
    reste = dire(p)
    verifie(f"« {p} » : la voix est coupée, HAPPY reste ouvert", reste and bool(coupes) and not dit)
verifie("il dit par écrit comment le fermer", any("au revoir" in x for x in ecrit))
verifie("« bonne nuit » : il répond et reste ouvert", dire("bonne nuit") and "onne nuit" in " ".join(dit))
for p in ("au revoir", "Au revoir Happy", "quitte", "ferme-toi", "éteins-toi"):
    verifie(f"« {p} » : HAPPY se ferme", dire(p) is False)

import happy_polyglotte as POLY
for langue, p in (("en", "goodbye"), ("es", "adiós"), ("de", "auf Wiedersehen"), ("ja", "さようなら")):
    verifie(f"« {p} » ({langue}) : compris comme « au revoir »", POLY.en_francais(p, langue) == "au revoir")

C = S.Controleur(); C.publier = lambda *a, **k: None; C._sortie = lambda m: None
fermetures, prets, finir = [], threading.Event(), threading.Event()
C.sur_fermeture = lambda: fermetures.append(1)
vraie = j.traiter_commande
j.traiter_commande = lambda t, vocal=False: (prets.set(), finir.wait(20), True)[2]
C.envoyer_texte("raconte une longue histoire"); prets.wait(20); coupes.clear()
passe = C.envoyer_texte("stop"); verifie("« stop » écrit pendant qu'il parle : pris tout de suite", bool(passe) and bool(coupes) and j.ARRET_TOUR.is_set())
verifie("le reste attend toujours son tour", not C.envoyer_texte("quelle heure est-il"))
finir.set(); time.sleep(1.5); j.traiter_commande = vraie
verifie("la fenêtre n'a pas été fermée", not fermetures)

print("=== 2) une voix inconnue : ce que disent les réglages est vrai (point 15)")
page = open(os.path.join(RACINE, "web", "index.html"), encoding="utf-8").read()
bloc = page[page.find('id="rg-reconnaitre"'):page.find('id="rg-cours"')]
verifie("l'explication est dans Réglages › Me reconnaître", 'id="lo-explication"' in bloc)
for mot in ("tant qu'aucune voix n'est enregistrée", "son « oui » est refusé", "Le bouton Parler, lui, écoute toutes les voix", "elle peut seulement lire", "les ordres simples sans confirmation"):
    verifie(f"elle dit : {mot}", mot in bloc)
voix = {}
L._lire = lambda: voix


def inconnue():
    L._etat["dernier"] = {"inconnu": True, "t": time.time(), "score": 0.1}; L._etat["phrase"] = {"t": time.time(), "statut": "inconnue"}


j.CONFIG["locuteurs_invite"] = False
inconnue(); verifie("sans voix enregistrée : rien n'est filtré", not L.confirmation_vocale() and not L.phrase_etrangere())
voix["principal"] = {"n": 3}
inconnue(); dire("éteins le PC", vocal=True); inconnue(); dire("oui", vocal=True)
verifie("voix enregistrée : le « oui » d'une voix inconnue est refusé", "Je ne reconnais pas cette voix" in " ".join(dit))
dire("non")
inconnue(); verifie("en veille et en conversation : ignorée", L.phrase_etrangere())
j.CONFIG["ecoute_voix_connues"] = False; inconnue(); verifie("option coupée : écoutée", not L.phrase_etrangere()); j.CONFIG["ecoute_voix_connues"] = True
j.CONFIG["locuteurs_invite"] = True
from types import SimpleNamespace as NS
appel = lambda nom, args: (inconnue(), j._executer_appel_outil(NS(id="1", function=NS(name=nom, arguments=json.dumps(args)))))[1]
verifie("mode invité, par l'IA : lire les notes, oui", "refusée" not in str(appel("lire_notes", {})))
verifie("mode invité, par l'IA : ajouter une note, non", "refusée" in str(appel("ajouter_note", {"texte": "x"})))
for p, f in (("monte le son", "volume"), ("verrouille le PC", "verrou"), ("ouvre la calculatrice", "application")):
    inconnue(); dire(p, vocal=True); verifie(f"« {p} » reste possible, comme écrit", faits == [f])
j.CONFIG["locuteurs_invite"] = False; voix.clear(); L._etat["dernier"] = {}; L._etat["phrase"] = {}

print("=== 3) les règles des pages du PC (point 17)")
serveur, url = S.lancer_serveur()
for nom in ("", "index.html", "hud.html", "bulle.html", "hologramme.html", "dev.html"):
    with urllib.request.urlopen(url.split("?")[0].rstrip("/") + "/" + nom) as r:
        corps, csp = r.read(), r.headers.get("Content-Security-Policy") or ""
    regles = dict((x.strip().split(" ", 1) + [""])[:2] for x in csp.split(";") if x.strip())
    ecrits = re.findall(rb"<script>(.*?)</script>", corps, re.S)
    empreintes = ["'sha256-" + base64.b64encode(hashlib.sha256(s.replace(b"\r\n", b"\n")).digest()).decode() + "'" for s in ecrits]
    script = regles.get("script-src", "")
    verifie(f"/{nom} : scripts de HAPPY seulement ({len(ecrits)} écrit(s) dans la page, reconnu(s))",
            "'self'" in script and "'unsafe-inline'" not in script and "http" not in script and all(e in script for e in empreintes))
    verifie(f"/{nom} : rien ne part vers un site", regles.get("connect-src") == "'self' data: blob:" and regles.get("form-action") == "'none'" and regles.get("object-src") == "'none'" and regles.get("base-uri") == "'none'")
serveur.shutdown()

print("=== 4) une erreur qui touche tes données est écrite dans le journal (point 17)")
lignes = []


class Oreille(logging.Handler):
    def emit(self, r):
        lignes.append(r.getMessage())


j.logger.addHandler(Oreille()); vrai_remove, vrai_ecrire = os.remove, j._ecrire_json_atomique


def refus(*a, **k):
    raise PermissionError(13, "refusé")


def journal(nom, action, module=None, fonction=None):
    lignes.clear(); os.remove = refus; j._ecrire_json_atomique = refus
    if module:
        avant = getattr(module, fonction); setattr(module, fonction, refus)
    try:
        action()
    except Exception as e:
        lignes.append("")
        print("      ", type(e).__name__, e)
    finally:
        os.remove, j._ecrire_json_atomique = vrai_remove, vrai_ecrire
        if module:
            setattr(module, fonction, avant)
    verifie(f"{nom} : {[x[:90] for x in lignes if x][:1]}", any(re.search(r"n'(?:a|ont) pas|pas effacé|absent", x) for x in lignes))


import happy_ecoledirecte as ED, happy_emploi as EM, happy_spotify as SP, happy_google as G, happy_local as LO, happy_connaissances as K, happy_memoire as M, happy_sauvegarde as SA, happy_copilote as CO
D = j.DOSSIER_DONNEES
LO._core = LO._core or j
for m in (ED, EM, SP, G, LO):
    open((getattr(m, "_chemin", None) or m._chemin_appris)(), "w").write("{}")
j.sauvegarder_config = lambda *a, **k: None; SP.happy_coffre.ranger = lambda *a, **k: None
journal("EcoleDirecte : mot de passe à effacer", ED.oublier)
journal("Spotify : jeton à effacer", SP.deconnecter)
journal("Google : jeton à effacer", G.deconnecter)
journal("apprentissage local à effacer", LO.oublier_apprentissage)
M._VUS_ECRIT[0] = 0
journal("date d'usage des souvenirs à enregistrer", lambda: M._noter_usage([{"id": "1", "texte": "x"}]))
os.makedirs(D, exist_ok=True); open(os.path.join(D, "notes.json"), "w").write("[]")
vrai_write = SA.zipfile.ZipFile.write; SA.zipfile.ZipFile.write = refus
journal("un fichier refusé pendant la sauvegarde", lambda: SA.creer("essai")); SA.zipfile.ZipFile.write = vrai_write
lignes.clear(); LO.oublier_apprentissage(); LO.oublier_apprentissage()
verifie("un fichier déjà absent n'est pas une erreur", not lignes)

print("=== 5) les versions et le navigateur des tests (point 11)")
req = [l.strip() for l in open(os.path.join(RACINE, "requirements.txt"), encoding="utf-8") if l.strip() and not l.startswith("#")]
verifie(f"les {len(req)} lignes de requirements.txt fixent une version", all(re.match(r"[\w-]+==[\d.]+(?: ; .+)?$", l) for l in req))
verifie("les cinq modules obligatoires y sont", {re.split("==| ", l)[0] for l in req} == {"pywebview", "groq", "requests", "psutil", "numpy"})
yml = open(os.path.join(RACINE, ".github", "workflows", "tests.yml"), encoding="utf-8").read()
i, k, n = yml.find("playwright==" ), yml.find("playwright install --with-deps chromium"), yml.find("tests/lancer.py")
verifie("GitHub installe Playwright, puis son navigateur, avant de lancer les suites", 0 < i < k < n)
import happy_essais as E
verifie("l'essai avant envoi installe la même version", "playwright==1.66.1" in E.bibliotheques(RACINE)[1])
sys.stdout.flush(); os._exit(0)

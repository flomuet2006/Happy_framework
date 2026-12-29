import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.4 (audit, points 4, 9 et 12) : un « oui » ne vaut que pour la question qui précède, et sur l'appareil où elle a été posée.
import os, sys, tempfile, threading, time
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_audit_accords_")
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_agent as A, happy_copilote as CO, happy_mcp as M, happy_memoire as S, happy_mobile as T, happy_navigateur as N, happy_outils as O
import happy_portfolio as PF, happy_quotidien as Q, happy_registre as R, happy_social as P, happy_telegram as TG
dit, fait = [], []
j.parler = lambda x, *a, **k: dit.append(str(x))
j.ia_disponible = lambda: True
j._repondre_par_ia = lambda t, v=False: j.parler("(IA)")
P.confirmer = lambda: fait.append("publié") or "ok"
M.confirmer = lambda toujours=False: fait.append("toujours" if toujours else "outil") or "ok"
A.valider = lambda i="": fait.append("plan") or "ok"
AUTRES = ("quelle est la capitale du Pérou", "raconte-moi une histoire")


def verifie(nom, vrai):
    print("  ", "ok  " if vrai else "FAUX", nom)


def dire(*phrases):
    for x in phrases:
        j.traiter_commande(x)
    return dit[-1] if dit else ""


POSER = {
    "publication": (P, lambda **k: P._attente.update(reseau="discord", texte="x", t=time.time(), tour=P._etat["tour"], **k), P._attente.clear, "publie-le", "publié"),
    "outil MCP": (M, lambda **k: M._attente.update(t=time.time(), tour=M._tour[0], serveur="s", nom="n", outil="o", **k), M._attente.clear, "lance l'action", "outil"),
    "plan": (A, lambda **k: A._plan.update(id="p", etat="propose", t=time.time(), tour=A._tour[0], etapes=[], **k), A._plan.clear, "lance le plan", "plan")}

print("=== 1) publication, outil MCP, plan")
for nom, (module, poser, vider, nomme, effet) in POSER.items():
    def essai(*phrases, **k):
        vider(); fait.clear(); poser(**k); dire(*phrases); r = list(fait); vider()
        return r
    verifie(f"{nom} : « oui » au message juste après", essai("oui") == [effet])
    verifie(f"{nom} : « oui » deux messages plus tard, rien", essai(*AUTRES, "oui") == [])
    verifie(f"{nom} : « ok vas-y » un message plus tard, rien", essai(AUTRES[0], "ok vas-y") == [])
    verifie(f"{nom} : « {nomme} » plus tard", essai(*AUTRES, nomme) == [effet] and essai(*AUTRES, "oui, " + nomme) == [effet])
    verifie(f"{nom} : « ne {nomme.split('-')[0].split()[0]} pas » plus tard, rien", essai(*AUTRES, "ne " + nomme.replace("-le", "") + " pas") == [])
    verifie(f"{nom} : demandé au téléphone, un « oui » du PC ne suffit pas", essai("oui", distant=True) == [])
verifie("outil MCP : « oui, toujours » plus tard, rien", (POSER["outil MCP"][1](), fait.clear(), dire(*AUTRES, "oui, toujours"), M._attente.clear(), list(fait))[-1] == [])

print("=== 2) navigateur et pilotage : la question est reposée")
def attente(tour):
    return {"description": "cliquer sur « Payer »", "accord": None, "evt": threading.Event(), "tour": tour}
N._etat["attente"] = a = attente(N._etat["tour"]); dire("oui"); verifie("navigateur : « oui » juste après", a["accord"] is True)
N._etat["attente"] = a = attente(N._etat["tour"]); r = dire(*AUTRES, "oui")
verifie("navigateur : « oui » tardif, aucun clic et la question revient", a["accord"] is None and "Payer" in r)
dire("oui"); verifie("navigateur : « oui » à la question reposée", a["accord"] is True)
N._etat["attente"] = None
CO._m.update(actif=True, attente={"genre": "accord", "texte": "Je clique sur « Envoyer » ?", "tour": CO._m["tour"], "reponse": None, "evt": threading.Event()})
a = CO._m["attente"]; r = dire(*AUTRES, "oui"); verifie("pilotage : « oui » tardif, rien et la question revient", a["reponse"] is None and "Envoyer" in r)
dire("oui"); verifie("pilotage : « oui » à la question reposée", a["reponse"] is True); CO._m.update(actif=False, attente=None)
A._plan.update(etat="en_cours", autorisation={"libelle": "ouvrir Word", "tour": A._tour[0], "t": time.time()}); A._decision.update(ok=False); A._autorisation.clear()
r = dire(*AUTRES, "oui"); verifie("travail en cours : « oui » tardif, rien et la question revient", not A._decision["ok"] and "ouvrir Word" in r)
dire("oui"); verifie("travail en cours : « oui » à la question reposée", A._decision["ok"]); A._plan.clear()

print("=== 3) portfolio et souvenirs")
PF.lancer = lambda *a, **k: {"ok": True, "message": "lancé"}
def question():
    PF._etat["question_auto"] = {"demande": "fais mon portfolio", "t": time.time(), "tour": getattr(PF, "_tour", [0])[0]}
    PF.enregistrer_profil(PF.nettoyer_profil({}))
question(); dire(*AUTRES, "oui"); verifie("portfolio : « oui » tardif, rien n'est retenu", PF.lire_profil()["auto"] == "")
question(); dire("ok merci"); verifie("portfolio : « ok merci » n'est pas un oui", PF.lire_profil()["auto"] == "")
question(); PF.reponse_en_attente("quelle heure est-il"); PF.reponse_en_attente("oui"); verifie("portfolio, dans l'Atelier : « oui » tardif, rien", PF.lire_profil()["auto"] == "")
question(); dire("oui"); verifie("portfolio : « oui » juste après", PF.lire_profil()["auto"] == "oui")
S.retenir("mon chat s'appelle Pixel"); dire("efface tes souvenirs", "quelle heure est-il", "oui"); verifie("souvenirs : « oui » tardif, rien n'est effacé", len(S._charger()) == 1)

print("=== 4) liste de courses")
Q.courses_ajouter(["lait", "œufs"])
r = dire("vide la liste de courses"); verifie("« vide la liste de courses » demande un oui", len(Q.courses()) == 2 and "Dis oui" in r)
dire("non"); verifie("« non » : la liste reste", len(Q.courses()) == 2)
dire("vide la liste de courses", AUTRES[0], "oui"); verifie("« oui » à une autre question : la liste reste", len(Q.courses()) == 2)
r = dire("vide la liste de courses", "oui"); verifie("« oui » juste après : elle est vidée", Q.courses() == [])
verifie("liste déjà vide : rien à confirmer", "déjà vide" in dire("vide la liste de courses"))

print("=== 5) un autre appareil ne confirme pas")
j.demander_a_lia = lambda texte, **k: next((r for f in j.INTERCEPTEURS_QUESTION for r in [f(texte)] if r), "(IA)")
def tel(appareil, texte):
    j._local_lecteur.appareil = appareil
    return j.repondre_a_distance(texte, [])
def remplir():
    R._attente.clear(); O._ecrire("courses.json", [{"id": "1", "texte": "lait"}])
A1, B1, TEL = "tel:aaa/chat1", "tel:bbb/chat1", "telegram:7"
remplir(); tel(A1, "vide la liste de courses"); tel(B1, "oui"); verifie("un autre téléphone ne confirme pas", len(Q.courses()) == 1)
tel(TEL, "oui"); verifie("Telegram ne confirme pas à sa place", len(Q.courses()) == 1)
dire("oui"); verifie("le PC non plus", len(Q.courses()) == 1)
tel(A1, "oui"); verifie("le téléphone qui a demandé confirme", Q.courses() == [])
remplir(); tel(A1, "vide la liste de courses"); tel("tel:aaa/chat2", "oui"); verifie("une autre discussion du même téléphone ne confirme pas", len(Q.courses()) == 1)
remplir(); dire("vide la liste de courses"); tel(A1, "oui"); verifie("demandé sur le PC : le téléphone ne confirme pas", len(Q.courses()) == 1)
remplir(); tel(A1, "vide la liste de courses"); tel(B1, "bonjour"); tel(B1, "salut"); tel(A1, "oui"); verifie("les messages d'un autre appareil n'annulent pas la question", Q.courses() == [])

print("=== 6) chaque canal dit qui il est")
vus = []
j.repondre_a_distance = lambda texte, historique=None: vus.append(getattr(j._local_lecteur, "appareil", "")) or "ok"
TG.envoyer = lambda *a, **k: None
class _E:
    def __init__(self, *a): pass
    __enter__ = lambda s: s
    __exit__ = lambda s, *a: None
TG._Ecrit = _E
j.CONFIG["discord_mp"], P._jeton_discord, P._proprietaire = True, (lambda: "x"), (lambda: {"id": "9", "mp": "1"})
P._nouveaux_messages = lambda *a: [{"author": {"id": "9"}, "content": "bonjour"}]
P._discord = P._envoyer_mp = lambda *a, **k: None
P.tour_mp()
verifie("Discord", vus == ["discord"])
source = open(os.path.join(RACINE, "happy_mobile.py"), encoding="utf-8").read() + open(os.path.join(RACINE, "happy_telegram.py"), encoding="utf-8").read()
verifie("téléphone et Telegram", 'f"tel:{appareil[\'id\']}/{chat}"' in source and 'f"telegram:{chat_id}"' in source)
sys.stdout.flush()
os._exit(0)

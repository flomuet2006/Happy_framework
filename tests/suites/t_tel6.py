import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.0 : téléphone -- notifications à boutons (clé d'action à usage unique), plan validé depuis le téléphone,
# rappels « Dans 10 min », jeton du raccourci Siri (discussion seulement). Vraies requêtes HTTP sur 127.0.0.1.
import sys, os, time, json, socket, threading
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_tel6_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import requests
import happy as j
import happy_mobile as M
import happy_push as PP
j.parler = lambda *a, **k: None
j._prononcer = lambda *a: None
j._local = None


class FauxCtrl:
    def __init__(self):
        self._verrou = threading.Lock(); self.traitement_en_cours = False; self.etat = "veille"; self.notifs = []
    def stats(self): return {"ia": True, "modele": "x", "cpu": 1, "ram": 2, "disque": 3, "batterie": None, "minuteurs": []}
    def agenda_donnees(self): return {"agenda": [], "taches": []}
    def routines(self): return []
    def publier(self, *a, **k): pass
    def definir_etat(self, e): self.etat = e
    def _sortie(self, *a): pass
    def _terminer_traitement(self): self.traitement_en_cours = False
    def _toast(self, *a): pass


ENVOIS = []                                                   # ce qui part vers le service de notification
PP.envoyer = lambda titre, corps, appareils=None, attendre=False, extra=None: ENVOIS.append((corps, extra or {})) or 1
PP._lire = lambda: {"tel": {}}
AUTRES = []
j.HOOKS_PUSH[:] = [PP.pousser_alerte, lambda t: AUTRES.append(t)]           # (le 2e : comme Telegram / Discord)

s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
j.CONFIG["telephone_port"] = port
T = M.Telephone(FauxCtrl())
T.demarrer()
B = f"http://127.0.0.1:{port}"
jeton = requests.post(B + "/api/appairer", json={"code": T.nouveau_code()["brut"], "nom": "iPhone"}).json()["jeton"]
H = {"Authorization": "Bearer " + jeton}


def attendre(cond, s=3):
    t0 = time.time()
    while time.time() - t0 < s and not cond():
        time.sleep(0.03)


print("=== 1) une question avec boutons : clé à usage unique")
j.ACTIONS_NOTIF["essai"] = lambda ref, action: f"reçu {action} pour {ref}"
cle = j.pousser_question("🧪 Question de test", "essai", "R1", [("oui", "Valider"), ("non", "Annuler")], lien="/?x=1")
attendre(lambda: ENVOIS)
corps, extra = ENVOIS[-1]
print("   notification :", corps, "| boutons :", [a["title"] for a in extra["actions"]], "| lien :", extra["url"],
      "| clé fournie :", extra["cle"] == cle and len(cle) >= 20)
print("   mauvaise clé :", requests.post(B + "/api/notif_action", json={"cle": "x" * 22, "action": "oui"}).json())
print("   action hors liste :", requests.post(B + "/api/notif_action", json={"cle": cle, "action": "eteindre"}).json())
cle = j.pousser_question("🧪 Question de test", "essai", "R2", [("oui", "Valider"), ("non", "Annuler")])
print("   bouton « Valider » :", requests.post(B + "/api/notif_action", json={"cle": cle, "action": "oui"}).json())
print("   la même clé une 2e fois :", requests.post(B + "/api/notif_action", json={"cle": cle, "action": "oui"}).json()["ok"])
cle = j.pousser_question("🧪 Question", "essai", "R3", [("oui", "Valider")])
PP._questions[cle]["exp"] = time.time() - 1
print("   clé expirée :", requests.post(B + "/api/notif_action", json={"cle": cle, "action": "oui"}).json()["ok"])

print("\n=== 2) « Plus tard » : la question revient")
ENVOIS.clear()
cle = j.pousser_question("⏰ Rappel : réviser", "rappel", "", [("ok", "OK"), ("plus_tard", "Dans 10 min")], plus_tard_min=10)
attendre(lambda: ENVOIS); ENVOIS.clear()
MINUTEURS = []
vrai_timer = threading.Timer
PP.threading.Timer = lambda d, f, args=(), kwargs=None: MINUTEURS.append(d) or NS(start=lambda: f(*args), daemon=True)
print("  ", requests.post(B + "/api/notif_action", json={"cle": cle, "action": "plus_tard"}).json(), "| délai :", MINUTEURS)
attendre(lambda: ENVOIS)
print("   reposée avec une NOUVELLE clé :", ENVOIS[-1][0], ENVOIS[-1][1]["cle"] != cle)
PP.threading.Timer = vrai_timer

print("\n=== 3) rappel d'agenda : boutons sur le téléphone, Telegram/Discord prévenus sans doublon")
ENVOIS.clear(); AUTRES.clear()
j.CONFIG["proactif_actif"] = False
j._alerter("Rappel : réviser le SQL", urgent=True, pousser=False)
print("   autres canaux :", AUTRES, "| push simple en plus :", len(ENVOIS))
j._alerter("Batterie critique", urgent=True)
attendre(lambda: ENVOIS)
print("   alerte normale : push", len(ENVOIS), "| autres canaux :", AUTRES[-1])

print("\n=== 4) plan de l'agent : notification à boutons + validation depuis le téléphone")
PLAN = {"titre": "Météo sur le téléphone", "etapes": [{"outil": "donner_heure", "arguments": {}},
                                                      {"outil": "envoyer_au_telephone", "arguments": {"texte": "Il est {{1}}"}}]}
j.client_ia = NS(chat=NS(completions=NS(create=lambda **k: NS(choices=[NS(message=NS(content=json.dumps(PLAN), tool_calls=None))], usage=None))),
                 models=NS(list=lambda: NS(data=[])))
j._REMPLACEMENT["dernier_controle"] = time.time()
ENVOIS.clear()
j._agent.proposer_plan("donne-moi l'heure sur mon téléphone")
attendre(lambda: ENVOIS)
corps, extra = ENVOIS[-1]
pid = j._agent.etat_plan()["id"]
print("   notification :", corps, "| boutons :", [a["title"] for a in extra["actions"]], "| lien :", extra["url"] == "/?plan=" + pid)
etat = requests.get(B + "/api/etat", headers=H).json()["plan"]
print("   dans l'appli :", etat["etat"], etat["titre"], [e["niveau"] for e in etat["etapes"]])
print("   sans jeton :", requests.post(B + "/api/agent", json={"action": "valider", "id": pid}).status_code)
r = requests.post(B + "/api/agent", headers=H, json={"action": "valider", "id": pid}).json()
print("   validé depuis le téléphone :", r["message"])
attendre(lambda: j._agent.etat_plan()["etat"] != "en_cours")
print("   résultat :", j._agent.etat_plan()["etat"], "| discussion déposée dans l'appli :",
      [c["titre"] for c in T.chats.liste(T.appareils.liste()[0]["id"])])
ENVOIS.clear()
j._agent.proposer_plan("encore"); attendre(lambda: ENVOIS)
print("   bouton « Annuler » de la notification :", requests.post(B + "/api/notif_action", json={"cle": ENVOIS[-1][1]["cle"], "action": "non"}).json()["message"])

print("\n=== 5) raccourci Siri : jeton limité à la discussion")
r = requests.post(B + "/api/siri/jeton", headers=H, json={}).json()
HS = {"Authorization": "Bearer " + r["jeton"]}
print("   créé :", r["ok"], r["nom"], "| visible dans les appareils :", any(a["portee"] == "siri" for a in T.appareils.liste()))
j.repondre_a_distance = lambda texte, contexte=None: "Il est 14 h 02."
rep = requests.post(B + "/api/discuter", headers=HS, json={"texte": "quelle heure est-il"}).json()
print("   « Dis Siri, demande à HAPPY » :", rep.get("reponse"))
for chemin, corps_ in (("/api/etat", None), ("/api/agent", {"action": "valider"}), ("/api/allumage", {"action": "reveiller"}),
                       ("/api/siri/jeton", {}), ("/api/securite", {"action": "desactiver"})):
    rr = requests.get(B + chemin, headers=HS) if corps_ is None else requests.post(B + chemin, headers=HS, json=corps_)
    print(f"   {chemin:16} avec le jeton Siri ->", rr.status_code)
r2 = requests.post(B + "/api/siri/jeton", headers=H, json={}).json()
print("   nouveau jeton : l'ancien est révoqué ->", requests.post(B + "/api/discuter", headers=HS, json={"texte": "x"}).status_code,
      "| un seul jeton Siri :", sum(1 for a in T.appareils.liste() if a["portee"] == "siri"))

print("\n=== 6) batterie de l'iPhone : une adresse qui ne sait faire que ça")
def bat(jeton_, **q): return requests.get(B + "/api/batterie/" + jeton_, params=q)
b1 = requests.post(B + "/api/batterie/jeton", headers=H, json={}).json()["jeton"]; etat_bat = lambda: requests.get(B + "/api/batterie", headers=H).json()
print("   avant le premier envoi :", etat_bat())
for q in ({"niveau": "84"}, {"niveau": "0,37", "charge": "Oui"}, {"niveau": "12 %", "charge": "Non"}, {"niveau": "1"}, {"niveau": "100"}):
    r = bat(b1, **q); d = etat_bat()["derniere"]; print("  ", q, "->", r.json()["message"], d["niveau"], d["charge"])
print("   refusés :", [bat(b1, niveau=x).status_code for x in ("", "abc", "140", "-3", "٣")], "| le dernier bon reste :", etat_bat()["derniere"]["niveau"])
HB = {"Authorization": "Bearer " + b1}
print("   le jeton de l'adresse n'ouvre rien d'autre :", {requests.get(B + c, headers=HB).status_code for c in ("/api/etat", "/api/batterie", "/api/f/notes")}, {requests.post(B + c, headers=HB, json={}).status_code for c in ("/api/discuter", "/api/batterie/jeton", "/api/siri/jeton")})
print("   ni celui du téléphone, ni celui de Siri dans l'adresse :", bat(jeton, niveau=5).status_code, bat(r2["jeton"], niveau=5).status_code)
b2 = requests.post(B + "/api/batterie/jeton", headers=H, json={}).json()["jeton"]; print("   adresse refaite :", bat(b1, niveau=50).status_code, bat(b2, niveau=50).status_code)
autre = M.Appareils(os.path.join(os.environ["HOME"], "autre_pc.json")); autre.fusionner(T.appareils.exporter(), {})
print("   sur un autre PC du groupe, un jeton limité le reste :", sorted(a["portee"] for a in autre.liste()))
T.appareils.revoquer(T.appareils.verifier(jeton)["id"]); print("   téléphone retiré : son adresse ne marche plus :", bat(b2, niveau=50).status_code)
T.arreter()

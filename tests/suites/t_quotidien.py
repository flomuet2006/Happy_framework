import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.1 : le quotidien sans IA. Rappels, réveil, agenda, tâches, notes, liste de courses, calcul et brief du matin
# sont compris et traités sur place, en quelques millisecondes ; le reste passe toujours à l'IA.
import sys, os, re, time
os.environ["HOME"] = os.path.abspath("home_quotidien_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BRIEF"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_quotidien as Q

j.CONFIG.update(voix_streaming=False, memoire_auto=False)
j._prononcer = lambda texte: None
DIT = []
j.parler = lambda texte, *a, **k: DIT.append(str(texte))
IA = {"n": 0}


def fausse_ia(*a, **k):
    IA["n"] += 1
    return "(réponse de l'IA)"


j.demander_a_lia = fausse_ia
j.client_ia = None

# Les dates et heures calculées dépendent du jour du test : on les masque.
DATES = [(re.compile(r"\b\d{1,2}[:h]\d{2}\b"), "HH:MM"),
         (re.compile(r"\b(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\b", re.I), "QUAND"),
         (re.compile(r"\b\d{1,2}(er)? (janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)( 20\d\d)?\b", re.I), "DATE"),
         (re.compile(r"\b\d{1,2}/\d{1,2}(/\d{2,4})?\b"), "DATE"),
         (re.compile(r"\b(aujourd'hui|demain|ce soir|après-demain)\b", re.I), "QUAND")]


def masquer(t: str) -> str:
    for motif, rempl in DATES:
        t = motif.sub(rempl, t)
    return t.replace("QUAND DATE", "QUAND")          # le jour même ou la semaine suivante : « jeudi 7 janvier »


jour = "jeudi"


def dire(phrase: str):
    DIT.clear(); IA["n"] = 0
    j.traiter_commande(phrase)
    rep = " | ".join(DIT) or "(rien)"
    print(f"{phrase.replace(' ' + jour + ' ', ' jeudi ')}\n   -> {'[IA] ' if IA['n'] else ''}{masquer(rep)[:220]}")


print("=== 1. Module branché")
print("dans MODULES :", Q in j.MODULES, "| intercepteur :", Q.repondre in j.INTERCEPTEURS_QUESTION)
print("outils IA :", sorted(n for n in j.OUTILS_DISPONIBLES if n.startswith("liste_courses")))
print("téléphone :", sorted(n for n in j.OUTILS_DISTANT if n.startswith("liste_courses")))

print("\n=== 2. Liste de courses")
for p in ("ajoute du lait à la liste de courses", "ajoute pain et œufs à ma liste de courses", "il faut acheter des pommes",
          "qu'est-ce que je dois acheter ?", "enlève le lait de la liste de courses", "j'ai acheté les œufs"):
    dire(p)
print("fichier :", [a["texte"] for a in Q.courses()])
ident = Q.courses()[0]["id"]
print("coché sur le téléphone :", Q.courses_retirer_id(ident), "| encore :", Q.courses_retirer_id(ident))
dire("j'ai acheté une voiture")
dire("vide la liste de courses"); dire("oui")          # 10.4 : tout vider demande un « oui »
print("fichier :", Q.courses())

print("\n=== 3. Tâches")
dire("ajoute une tâche : payer le loyer")
dire("ajoute appeler la banque à ma liste de tâches")
dire("qu'est-ce que j'ai à faire ?")
dire("j'ai fini payer le loyer")
dire("j'ai payé l'électricité")

print("\n=== 4. Notes")
dire("note que le code du portail est 4521")

print("\n=== 5. Rappels, réveil, agenda")
dire("rappelle-moi demain à 8h30 d'appeler le dentiste")
dire("mets une alarme à 6h45")
dire("c'est quand mon prochain rendez-vous ?")
jour = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")[(time.localtime().tm_wday + 3) % 7]          # jamais aujourd'hui : 18 h peut être passé
dire(f"j'ai rendez-vous chez le coiffeur {jour} à 18h")
dire("rappelle-moi de truc quand ça me chante")

print("\n=== 6. Calcul et questions générales")
dire("combien font 15 fois 23 ?")
dire("c'est quoi la capitale de l'Australie ?")

print("\n=== 7. Brief du matin")
dire("règle le brief du matin à 7h15")
print("heure :", j.CONFIG["brief_matin_heure"], "| actif :", j.CONFIG["brief_matin_actif"])
dire("désactive le brief du matin")
print("actif :", j.CONFIG["brief_matin_actif"])
dire("active le brief du matin")
j.prevision_meteo = lambda ville, quand: "Paris aujourd'hui, ciel dégagé, 4 à 11 °C."   # pas de réseau pendant le test
b = Q.brief_matin()
print("brief :", b.split(". ")[0], "| tâches :", b.split(". ")[-1])   # (l'agenda du jour dépend de l'heure du test)

print("\n=== 8. Feuille « Courses » du téléphone (vraies requêtes HTTP sur 127.0.0.1)")
import socket, threading, requests
import happy_mobile as M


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


s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
j.CONFIG["telephone_port"] = port
T = M.Telephone(FauxCtrl()); T.demarrer()
B = f"http://127.0.0.1:{port}"
H = {"Authorization": "Bearer " + requests.post(B + "/api/appairer", json={"code": T.nouveau_code()["brut"], "nom": "iPhone"}).json()["jeton"]}
print("sans jeton :", requests.get(B + "/api/courses").status_code)
r = requests.post(B + "/api/courses", headers=H, json={"action": "ajouter", "texte": "beurre, du café et des œufs"}).json()
print("ajouter :", r["ok"], [a["texte"] for a in r["articles"]])
r = requests.post(B + "/api/courses", headers=H, json={"action": "retirer", "id": r["articles"][1]["id"]}).json()
print("cocher le café :", r["message"], [a["texte"] for a in r["articles"]])
print("lire :", [a["texte"] for a in requests.get(B + "/api/courses", headers=H).json()["articles"]])
dire("qu'est-ce qu'il y a sur ma liste de courses ?")
print("vider :", requests.post(B + "/api/courses", headers=H, json={"action": "vider"}).json()["articles"])
print("action inconnue :", requests.post(B + "/api/courses", headers=H, json={"action": "x"}).json())
T.arreter() if hasattr(T, "arreter") else None

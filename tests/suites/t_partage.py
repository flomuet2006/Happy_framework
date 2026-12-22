import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Mêmes données sur tous les PC reliés (happy_partage) : deux PC simulés dans deux dossiers de données,
# qui s'échangent ce que happy_groupe leur ferait échanger (exporter -> fusionner, dans les deux sens).
import sys, os, time, json, shutil
os.environ["HOME"] = os.path.abspath("home_partage_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BRIEF"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_partage as P
import happy_outils as O
import happy_memoire as M
import happy_profils as PR

j._prononcer = lambda texte: None
j.parler = lambda *a, **k: None
j.notifier = lambda *a, **k: None

BASE = os.path.join(os.environ["HOME"], "deux_pc")
PC = {n: os.path.join(BASE, n) for n in ("pavilion", "asus")}
for d in PC.values():
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)


def sur(nom):
    j.DOSSIER_DONNEES = PC[nom]


def echange(a="pavilion", b="asus"):
    """Comme happy_groupe : a envoie son état, b fusionne et répond, a fusionne la réponse."""
    sur(a); envoi = P.exporter()
    envoi = json.loads(json.dumps(envoi))                 # passe par le réseau (JSON)
    sur(b); nb = P.fusionner(envoi); reponse = json.loads(json.dumps(P.exporter()))
    sur(a); na = P.fusionner(reponse)
    return na, nb


def lire(nom, f):
    sur(nom)
    return O._lire(f, [])


def textes(nom, f, champ="texte"):
    return sorted(str(x.get(champ)) for x in lire(nom, f))


print("=== 1. Chaque PC a déjà ses données avant d'être relié")
sur("pavilion")
O.ajouter_tache("réviser le SQL")
O.ajouter_note("code du portail 4521")
O.ajouter_evenement("dentiste", "demain 10h")
M.retenir("je préfère le thé")
sur("asus")
O.ajouter_tache("rendre le TP PHP")
O.ajouter_note("code du portail 4521")                  # la même note des deux côtés
O.ajouter_evenement("partiel de réseau", "demain 14h")
M.retenir("je suis en BTS SIO SLAM")
print("changements (pavilion, asus) :", echange())
for f, champ in (("taches.json", "texte"), ("notes.json", "texte"), ("agenda.json", "titre"), ("souvenirs.json", "texte")):
    print(f"{f:15} identiques :", textes("pavilion", f, champ) == textes("asus", f, champ), textes("asus", f, champ))
ids = [e["id"] for e in lire("asus", "agenda.json")]
print("numéros d'agenda distincts sur l'ASUS :", len(ids) == len(set(ids)), "| souvenirs :",
      len({s["id"] for s in lire("asus", "souvenirs.json")}) == len(lire("asus", "souvenirs.json")))
print("2e échange sans rien changer :", echange())

print("\n=== 2. Modifier, ajouter, effacer sur un PC")
sur("asus")
print(O.terminer_tache(2)[:30])
O.ajouter_tache("acheter une clé USB")
O.supprimer_note(1)
print("changements :", echange("asus", "pavilion"))
print("tâches faites sur le Pavilion :", sorted(t["texte"] for t in lire("pavilion", "taches.json") if t.get("fait")))
print("tâches :", textes("pavilion", "taches.json"))
print("notes du Pavilion :", textes("pavilion", "notes.json"))

print("\n=== 3. Conflit : la version la plus récente gagne ; effacer ne gagne pas sur une modification plus récente")
def priorite(nom, valeur=None):
    sur(nom); t = O._lire("taches.json", []); x = [x for x in t if x["texte"] == "rendre le TP PHP"][0]
    if valeur:
        x["priorite"] = valeur; O._ecrire("taches.json", t)
    return x.get("priorite")
priorite("asus", "basse"); time.sleep(0.05); priorite("pavilion", "haute")   # le Pavilion modifie en dernier…
echange()                                           # …même si l'ASUS fait son relevé après lui
print("priorité de « rendre le TP PHP » (Pavilion, ASUS) :", priorite("pavilion"), priorite("asus"))
sur("pavilion"); P.exporter()                            # le Pavilion relève la suppression…
sur("pavilion"); O._ecrire("notes.json", []); P.exporter()
time.sleep(0.02)
sur("asus"); O.ajouter_note("note écrite ensuite sur l'ASUS")
echange()
print("notes après effacement (Pavilion) puis ajout (ASUS) :", textes("pavilion", "notes.json"), textes("asus", "notes.json"))

print("\n=== 4. Profils et leurs souvenirs")
sur("asus")
ok, _m = PR.creer("Léa")
lea = [p for p in PR._lire()["liste"] if p["nom"] == "Léa"][0]["id"]
os.makedirs(os.path.join(PC["asus"], "profils", lea), exist_ok=True)
j._ecrire_json_atomique(os.path.join(PC["asus"], "profils", lea, "souvenirs.json"),
                        [{"id": 1, "texte": "Léa aime le basket", "categorie": "fait", "date": "2026-12-18", "source": "utilisateur"}])
echange("asus", "pavilion")
sur("pavilion")
print("profil reçu :", [p["nom"] for p in PR._lire()["liste"]], "| profil actif inchangé :", PR._lire()["actif"])
print("souvenirs de Léa :", [s["texte"] for s in O._lire(os.path.join("profils", lea, "souvenirs.json"), [])])

print("\n=== 5. Ce qui n'est pas partagé, et ce qui est refusé")
sur("pavilion"); j.CONFIG["cle_test"] = "secret"
paquet = P.exporter()
print("fichiers envoyés :", sorted(f.replace(lea, "<Léa>") for f in paquet["fichiers"]))
print("config, conversation, visages absents :", not any(f in paquet["fichiers"] for f in ("config.json", "memoire.json", "visages.json")))
piege = {"fichiers": {"config.json": {"elements": [["id:abcdef", 9e12, {"id": "abcdef", "x": 1}]]},
                      "../hors.json": {"elements": [["id:abcdef", 9e12, {"id": "abcdef"}]]},
                      "taches.json": {"elements": [["id:faux123", 9e12, {"id": "autre99", "texte": "clé qui ne correspond pas"}],
                                                   ["id:gros1234", 9e12, {"id": "gros1234", "texte": "x" * 30000}], "n'importe quoi"]}}}
print("changements acceptés d'un paquet piégé :", P.fusionner(piege), "| hors.json créé :", os.path.exists(os.path.join(BASE, "hors.json")))
j.CONFIG["groupe_partage_donnees"] = False
print("désactivé :", P.exporter(), P.fusionner(paquet))
j.CONFIG["groupe_partage_donnees"] = True
print("branché dans le groupe :", "donnees" in j.PARTAGES_GROUPE)

print("\n=== 6. Relais OneDrive chiffré : l'ASUS récupère ce que le Pavilion a fait, Pavilion éteint")
import happy_groupe as G
class _Liste:
    def exporter(self, *a): return []
    def fusionner(self, *a): pass
class _Tel:
    appareils = _Liste()
    chats = _Liste()
RELAIS = os.path.join(BASE, "OneDrive", "HAPPY", "liaison")
j.CONFIG["groupe_relais"] = RELAIS
SECRET = G._b64(b"s" * 32)
groupes = {}
for nom, autre in (("pavilion", "asus"), ("asus", "pavilion")):
    sur(nom); G.CHEMIN = os.path.join(PC[nom], "groupe.json")
    g = G.Groupe(_Tel())
    g._d.update(secret=SECRET, moi={"id": "id" + nom, "nom": nom, "url": f"https://{nom}.exemple.ts.net/"},
                membres=[{"id": "id" + autre, "nom": autre, "url": f"https://{autre}.exemple.ts.net/"}])
    groupes[nom] = g
def relayer(nom):
    sur(nom); G.CHEMIN = os.path.join(PC[nom], "groupe.json"); groupes[nom].relayer()
sur("pavilion"); O.ajouter_tache("imprimer le dossier E5")
relayer("pavilion")                                      # le soir, puis le Pavilion s'éteint
depot = open(os.path.join(RELAIS, "idpavilion.happy"), "rb").read()
print("dépôt chiffré (aucun texte lisible) :", depot.startswith(G.ENTETE_RELAIS), b"dossier E5" not in depot and "dossier E5".encode("utf-16-le") not in depot)
relayer("asus")                                          # le lendemain matin, au lycée
print("tâche reçue sur l'ASUS :", "imprimer le dossier E5" in textes("asus", "taches.json"), "|", groupes["asus"].etat()["relais"]["message"] or "relais OK")
sur("asus"); O.ajouter_note("salle B204 pour l'oral")
relayer("asus"); relayer("pavilion")
print("note reçue sur le Pavilion :", "salle B204 pour l'oral" in textes("pavilion", "notes.json"))
avant = os.path.getmtime(os.path.join(RELAIS, "idpavilion.happy")); time.sleep(0.05); relayer("pavilion")
print("rien de changé -> pas de nouveau dépôt :", os.path.getmtime(os.path.join(RELAIS, "idpavilion.happy")) == avant)
try:
    G.dechiffrer_relais(G._b64(b"x" * 32), "idpavilion", depot); print("autre groupe : lu (FAUX)")
except Exception:
    print("autre groupe : illisible")
abime = depot[:-5] + bytes(5)
try:
    G.dechiffrer_relais(SECRET, "idpavilion", abime); print("fichier modifié : accepté (FAUX)")
except Exception:
    print("fichier modifié : refusé")
try:
    G.dechiffrer_relais(SECRET, "idasus", depot); print("dépôt d'un PC présenté comme un autre : accepté (FAUX)")
except Exception:
    print("dépôt d'un PC présenté comme un autre : refusé")
j.CONFIG["groupe_relais"] = "non"
print("relais coupé :", groupes["pavilion"].dossier_relais() == "")

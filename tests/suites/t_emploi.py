import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Emploi du temps en ligne (iCal) et agenda rempli depuis les discussions (happy_emploi).
import sys, os, time, datetime, types
os.environ["HOME"] = os.path.abspath("home_emploi_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BRIEF"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_emploi as E
import happy_outils as O
import requests
os.environ["TZ"] = "Europe/Paris"                         # comme le PC de l'utilisateur
if hasattr(time, "tzset"):
    time.tzset()                                          # Windows : le fuseau est réglé par le workflow (tzutil)

j._prononcer = lambda texte: None
j.parler = lambda *a, **k: None
ALERTES, QUESTIONS, EVTS = [], [], []
j._alerter = lambda texte, **k: ALERTES.append(texte)
j.pousser_question = lambda texte, genre, ref, actions, *a, **k: QUESTIONS.append((texte, genre, ref))
j.HOOKS_INTERFACE.append(lambda t, d: EVTS.append(d) if t == "agenda_propose" else None)

now = datetime.datetime.now().replace(second=0, microsecond=0)
demain = (now + datetime.timedelta(days=1)).date()
def h(jour, hh, mm=0):
    return datetime.datetime.combine(jour, datetime.time(hh, mm))
def ics(cours):
    lignes = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Index Education//PRONOTE//FR"]
    for uid, d, f, titre, lieu, statut in cours:
        lignes += ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTART;TZID=Europe/Paris:{d:%Y%m%dT%H%M%S}", f"DTEND;TZID=Europe/Paris:{f:%Y%m%dT%H%M%S}",
                   f"SUMMARY:{titre}", f"LOCATION:{lieu}"] + ([f"STATUS:{statut}"] if statut else []) + ["END:VEVENT"]
    lignes += ["BEGIN:VEVENT", "UID:ferie", f"DTSTART;VALUE=DATE:{demain:%Y%m%d}", "SUMMARY:Journée pédagogique", "END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(lignes).replace("SUMMARY:Développement", "SUMMARY:Développement\r\n  web")
COURS = [("c1", h(demain, 8), h(demain, 10), "Développement", "B204", ""),
         ("c2", h(demain, 10, 15), h(demain, 12, 15), "Réseaux", "A101", ""),
         ("c3", h(demain, 14), h(demain, 16), "Maths", "C12", "")]
REPONSE = {"texte": ics(COURS)}
requests.get = lambda url, **k: types.SimpleNamespace(text=REPONSE["texte"], content=REPONSE["texte"].encode(), raise_for_status=lambda: None)

print("=== 1. Lien et lecture")
print("liens :", [bool(E.url_valide(u)) for u in ("https://exemple-pronote.index-education.net/pronote/ical/x.ics?id=1", "webcal://ent.exemple.fr/ical", "http://pas-chiffre.fr/a.ics", "file:///c:/x.ics", "")])
r = E.regler("lien", "webcal://ent.exemple.fr/ical/abc")
print(r["message"], "| hôte :", r["hote"], "| lien gardé en https :", j.CONFIG["emploi_ical"].startswith("https://"))
c = E.cours(); c1 = [x for x in c if x["uid"] == "c1"][0]
print("titre replié :", c1["titre"], "| salle :", c1["lieu"], "| 8h de Paris :", c1["debut"][11:], "| journée entière :", [x["titre"] for x in c if x["journee"]])
print(O.consulter_agenda("demain"))

print("\n=== 2. Maintenant, ensuite, fin de journée")
pendant = h(demain, 9, 20)
for q in ("qu'est-ce que j'ai maintenant ?", "c'est quoi mon prochain cours ?", "je finis à quelle heure ?", "je suis en quelle salle ?", "quel temps fait-il ?"):
    print(f"{q:36} ->", E.repondre(q, maintenant=pendant))
print("entre deux cours :", E.repondre("qu'est-ce que j'ai maintenant", maintenant=h(demain, 12, 30)))

print("\n=== 3. Préavis avant le cours, une seule fois")
print(E._preavis(maintenant=h(demain, 7, 52)), E._preavis(maintenant=h(demain, 7, 55)))

print("\n=== 4. Cours annulé ou déplacé : signalé tout de suite")
COURS[2] = ("c3", h(demain, 14), h(demain, 16), "Maths", "C12", "CANCELLED")
COURS[1] = ("c2", h(demain, 10, 15), h(demain, 12, 15), "Réseaux", "Labo 2", "")
REPONSE["texte"] = ics(COURS)
avant = len(ALERTES)
E.actualiser()
print(ALERTES[avant:])
print("annulé dans l'agenda :", [l for l in O.consulter_agenda("demain").splitlines() if "Maths" in l])

print("\n=== 5. L'agenda se remplit à partir des discussions (avec ton accord)")
for phrase in ("au fait j'ai un oral de PHP jeudi à 10h, je stresse un peu", "je dois rendre le TP de SQL pour vendredi",
               "mardi prochain j'ai rendez-vous chez le dentiste à 17h30", "j'ai eu un oral hier", "ajoute un oral jeudi à 10h",
               "il fait beau demain", "j'ai cours de Réseaux demain à 10h15"):
    p = E.detecter(phrase)
    print(f"{phrase[:52]:54} ->", p and (p["genre"], p["titre"], datetime.datetime.fromisoformat(p["quand"]).strftime("%a %H:%M")))
# un jour nommé, trois jours plus loin : ni « demain » ni « la semaine prochaine », quel que soit le jour du test (affiché « jeudi »)
JOUR_ORAL = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"][(now + datetime.timedelta(days=3)).weekday()]
ORAL = f"au fait j'ai un oral de PHP {JOUR_ORAL} à 10h"
E.apres_echange(ORAL, "Bon courage !")
print("proposé (téléphone) :", QUESTIONS[-1][0].replace(JOUR_ORAL, "jeudi")[:60], "| écran du PC :", EVTS[-1]["titre"], "/", EVTS[-1]["quand"].replace(JOUR_ORAL, "jeudi"))
E.apres_echange(ORAL, "…")
print("pas reproposé :", len(QUESTIONS) == 1)
ident = QUESTIONS[-1][2]
print("« Ajouter » :", j.ACTIONS_NOTIF["emploi"](ident, "oui").replace(JOUR_ORAL, "jeudi").split(" jeudi")[0], "jeudi")     # 10.4 : la réponse relit la date entière
print("dans l'agenda :", any("oral de php" in e["titre"].lower() for e in O._lire("agenda.json", [])), "| préavis 1 h (examen) :", [e["avant"] for e in O._lire("agenda.json", []) if "oral" in e["titre"].lower()])
print("2e clic :", j.ACTIONS_NOTIF["emploi"](ident, "oui"))
E.apres_echange(ORAL, "…")
print("déjà dans l'agenda -> rien :", len(QUESTIONS) == 1)
E.apres_echange("je dois rendre le TP de SQL pour vendredi", "ok")
r = E.regler("non", QUESTIONS[-1][2])
print("« Non merci » :", r["message"], "| tâches :", O._lire("taches.json", []))
E._apres_outil("ajouter_evenement", {}, "ok", True, 5)
E.apres_echange("j'ai un partiel lundi à 8h", "")
print("l'IA vient de l'ajouter -> pas de doublon :", len(QUESTIONS) == 2)
print("\nbranché :", E in j.MODULES, "| source d'agenda :", E.source_agenda in O.SOURCES_AGENDA, "| serveur :", getattr(j, "_emploi", None) is E)
import happy_quotidien as Q
print("le quotidien laisse passer « maintenant » / « prochain cours » :", [Q.repondre(q) for q in ("qu'est-ce que j'ai maintenant ?", "c'est quoi mon prochain cours ?", "je finis à quelle heure ?")])

print("\n=== 6. Frise de la journée dans la conversation (vraies données seulement)")
FRISES = []
j.HOOKS_INTERFACE.append(lambda t, d: FRISES.append(d) if t == "emploi_journee" else None)
O.ajouter_evenement("Dentiste", (h(demain, 17, 30)).strftime("%Y-%m-%d %H:%M"))
d = E.journee(demain, maintenant=h(demain, 11))
print("jour :", d["nom"], "| axe :", d["debut_h"], "h ->", d["fin_h"], "h | restants :", d["restants"], "| cours :", d["nb_cours"], "| agenda :", d["nb_agenda"])
print("éléments :", [(e["genre"], e["titre"][:16], e["debut"][11:], e["fin"][11:], e["annule"], e["journee"]) for e in d["elements"]])
for q in ("c'est quoi mon emploi du temps demain ?", "qu'est-ce que j'ai jeudi", "montre mon planning", "qu'est-ce que j'ai aujourd'hui",
          "il fait beau demain", "ajoute un oral demain à 10h", "mon emploi du temps c'est https://x.fr/a.ics", "mon emploi du temps de la semaine"):
    jr = E.jour_demande(q, maintenant=h(demain, 11))
    print(f"{q:44} ->", jr and ("jeudi" if "jeudi" in q and jr.weekday() == 3 and 0 <= (jr - demain).days < 7 else (jr - demain).days))
E._derniere_frise.update(jour="", t=0)
E.repondre("qu'est-ce que j'ai maintenant ?", maintenant=h(demain, 9, 20))
print("réponse rapide -> carte :", len(FRISES), FRISES[-1]["jour"] == demain.isoformat(), "| restants à 9h20 :", FRISES[-1]["restants"])
E._apres_outil("consulter_agenda", {"periode": "demain"}, "Agenda…", True, 3)
print("même jour dans la minute -> pas de 2e carte :", len(FRISES))
E._apres_outil("consulter_agenda", {"periode": "la semaine"}, "Agenda…", True, 3)
print("semaine -> pas de frise :", len(FRISES))
vide = E.journee(demain + datetime.timedelta(days=30), maintenant=now)
print("journée vide montrée vide :", vide["elements"], vide["restants"], vide["debut_h"], vide["fin_h"])

print("\n=== 7. « En janvier » : tout le mois, pas aujourd'hui ; le briefing redemande sa journée")
ref = datetime.datetime(2026, 12, 19, 12, 30)
for q in ("janvier", "en janvier", "mars 2027", "le 4 janvier", "décembre", "aujourd'hui"):
    r = O._mois_seul(O._norm(q), ref)
    print(f"{q:14} ->", r and (r[0].strftime("%Y-%m-%d"), r[1].strftime("%Y-%m-%d"), r[2]))
print("frise pour « janvier » :", E.jour_de_periode("en janvier", ref))
O.ajouter_evenement("Stage", (now + datetime.timedelta(days=40)).replace(hour=9, minute=0).strftime("%Y-%m-%d %H:%M"))
mois = O._MOIS_FR[(now + datetime.timedelta(days=40)).month - 1]
print("agenda du mois du stage :", [l.split(" : ")[-1] for l in O.consulter_agenda(mois).splitlines() if "Stage" in l])
avant = len(FRISES)
E.regler("journee", demain.isoformat())
print("journée renvoyée au briefing :", len(FRISES) == avant + 1, FRISES[-1]["jour"] == demain.isoformat(), "| lien :", FRISES[-1]["lien"])

print("\n=== 8. EcoleDirecte : connexion, question de sécurité, cours, « pour info » une seule fois")
import json as _json, base64 as _b64, urllib.parse as _up
import happy_ecoledirecte as ED
b = lambda t: _b64.b64encode(t.encode()).decode()
SERVEUR = {"edt": [], "fa_ok": False, "appels": [], "cdt": {}, "cdt_jour": {}, "notes": {"notes": [], "periodes": []}}
class Rep:
    def __init__(self, j, h=None): self._j, self.headers, self.status_code = j, h or {}, 200
    def json(self): return self._j
class FausseSession:
    def __init__(self): self.headers, self.cookies = {}, {}
    def get(self, url, params=None, **k):
        SERVEUR["appels"].append(("GET", url.split("/v3/")[1], dict(params or {}))); self.cookies["GTK"] = "gtk-123"; return Rep({})
    def post(self, url, params=None, data=None, headers=None, **k):
        chemin, corps = url.split("/v3/")[1], _json.loads(data["data"])
        SERVEUR["appels"].append(("POST", chemin, {"gtk": (headers or {}).get("X-Gtk"), "token": bool((headers or {}).get("X-Token")), "verbe": (params or {}).get("verbe")}))
        if chemin == "login.awp":
            if corps["motdepasse"] != "bon-mdp": return Rep({"code": 505, "message": "Mot de passe invalide !", "data": {}})
            if not corps.get("fa"): return Rep({"code": 250, "token": "t-provisoire", "data": {"totp": False}})
            return Rep({"code": 200, "token": "t-ok", "data": {"accounts": [{"typeCompte": "E", "id": 4242, "prenom": "Flo", "nomEtablissement": "Lycée Test"}]}})
        if chemin == "connexion/doubleauth.awp" and params["verbe"] == "get":
            return Rep({"code": 200, "data": {"question": b("Quel est votre mois de naissance ?"), "propositions": [b("Mars"), b("Juin"), b("Octobre")]}})
        if chemin == "connexion/doubleauth.awp" and params["verbe"] == "post":
            return Rep({"code": 200, "data": {"cn": "CN", "cv": "CV"}} if _b64.b64decode(corps["choix"]).decode() == "Juin" else {"code": 520, "data": {}})
        if chemin == "E/4242/emploidutemps.awp":
            return Rep({"code": 200, "data": SERVEUR["edt"]})
        if chemin == "Eleves/4242/cahierdetexte.awp":
            return Rep({"code": 200, "data": SERVEUR["cdt"]})
        if chemin.startswith("Eleves/4242/cahierdetexte/"):
            date = chemin.rsplit("/", 1)[1][:10]
            return Rep({"code": 200, "data": {"date": date, "matieres": SERVEUR["cdt_jour"].get(date, [])}})
        if chemin == "eleves/4242/notes.awp":
            return Rep({"code": 200, "data": SERVEUR["notes"]})
        return Rep({"code": 404})
ED._session = FausseSession
def ed_cours(i, jour, h1, h2, mat, salle, annule=False, modifie=False):
    return {"id": i, "text": mat, "matiere": mat, "start_date": f"{jour} {h1}", "end_date": f"{jour} {h2}", "salle": salle, "prof": "M. X", "isAnnule": annule, "isModifie": modifie, "typeCours": "COURS"}
J = demain.isoformat()
SERVEUR["edt"] = [ed_cours(1, J, "08:00", "10:00", "SLAM", "B204"), ed_cours(2, J, "10:15", "12:15", "SISR", "Labo 2", modifie=True),
                  ed_cours(3, J, "14:00", "16:00", "CEJM", "A12", annule=True)]
E.regler("lien", "")                                   # plus de lien iCal : EcoleDirecte prend le relais
r = E.regler("ed_connecter", {"identifiant": "flo.eleve", "mdp": "mauvais"})
print("mauvais mot de passe :", r["ed"]["etat"], "|", r["message"], "| gardé :", ED.relie())
r = E.regler("ed_connecter", {"identifiant": "flo.eleve", "mdp": "bon-mdp"})
print("question :", r["ed"]["etat"], "|", r["ed"]["question"], r["ed"]["propositions"])
print("cookie GTK renvoyé au login :", [a[2]["gtk"] for a in SERVEUR["appels"] if a[1] == "login.awp"][-1])
avant = len(ALERTES)
r = E.regler("ed_repondre", 1)
print("réponse « Juin » :", r["ed"]["etat"], "|", r["message"])
print("annoncé tout de suite :", ALERTES[avant:])
print("relié :", ED.relie(), "| compte :", j.CONFIG.get("ed_compte"), "| mot de passe dans config.json :", "bon-mdp" in _json.dumps(j.CONFIG))
print("cours lus :", [(c["titre"], c["debut"][11:], c["lieu"], c["annule"], c["modifie"]) for c in E.cours()])
print("frise reliée :", E.journee(demain, maintenant=h(demain, 7))["lien"])
avant = len(ALERTES)
E.actualiser()
print("relancé (HAPPY redémarré) -> rien de répété :", ALERTES[avant:])
SERVEUR["edt"][0] = ed_cours(1, J, "13:00", "15:00", "SLAM", "B204")
SERVEUR["edt"][2] = ed_cours(3, J, "14:00", "16:00", "CEJM", "A12", annule=True)
E.actualiser()
print("cours déplacé :", ALERTES[avant:])
ED._etat["token"] = ""; n = len(SERVEUR["appels"]); ED._etat["session"] = None
E.actualiser()
print("reconnexion sans reposer la question :", [a[1] for a in SERVEUR["appels"][n:]])
print("préavis :", E._preavis(maintenant=h(demain, 12, 52)))
r = E.regler("ed_repondre", 0)
print("question expirée :", r["message"])
r = E.regler("ed_oublier")
print(r["message"], "| relié :", ED.relie(), "| cours gardés :", len(E.cours()))

print("\n=== 9. Lien iCal qui n'a jamais marché : le formulaire reste proposé, avec la vraie erreur")
os.remove(E._chemin()) if os.path.exists(E._chemin()) else None
REPONSE["texte"] = "<html>Page de connexion</html>"
r = E.regler("lien", "https://www.ecoledirecte.com/Eleve/123/EmploiDuTemps")
print("lien gardé :", bool(j.CONFIG.get("emploi_ical")), "| message :", r["message"])
j.CONFIG["emploi_ical"] = "https://ancien-lien.exemple.fr/pas-un-ical"; E._etat["message"] = ""   # lien collé avec une ancienne version
E.regler("journee", "")
d = E.journee(demain, maintenant=h(demain, 7))
print("compte comme relié :", d["lien"], "| erreur montrée :", d["erreur"])
avant = len(FRISES)
E.regler("journee_relier", "")
print("bouton « Connecter EcoleDirecte » -> briefing avec formulaire :", len(FRISES) == avant + 1, FRISES[-1]["relier"])
E.regler("lien", "")

print("\n=== 10. Agenda Apple (lien iCal) combiné avec l'école : répétitions, plusieurs jours, exceptions")
lundi = demain - datetime.timedelta(days=demain.weekday()) + datetime.timedelta(days=7)      # lundi prochain (+1 semaine)
def d8(x): return f"{x:%Y%m%d}"
APPLE = "\r\n".join(["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Apple Inc.//iCloud//FR",
    "BEGIN:VEVENT", "UID:sport", f"DTSTART;TZID=Europe/Paris:{d8(lundi)}T180000", f"DTEND;TZID=Europe/Paris:{d8(lundi)}T193000",
    "RRULE:FREQ=WEEKLY;BYDAY=MO,WE;COUNT=6", f"EXDATE;TZID=Europe/Paris:{d8(lundi + datetime.timedelta(days=2))}T180000", "SUMMARY:Basket", "LOCATION:Gymnase", "END:VEVENT",
    "BEGIN:VEVENT", "UID:sport", f"RECURRENCE-ID;TZID=Europe/Paris:{d8(lundi + datetime.timedelta(days=7))}T180000",
    f"DTSTART;TZID=Europe/Paris:{d8(lundi + datetime.timedelta(days=7))}T190000", f"DTEND;TZID=Europe/Paris:{d8(lundi + datetime.timedelta(days=7))}T203000", "SUMMARY:Basket (match)", "END:VEVENT",
    "BEGIN:VEVENT", "UID:stage", f"DTSTART;VALUE=DATE:{d8(lundi)}", f"DTEND;VALUE=DATE:{d8(lundi + datetime.timedelta(days=5))}", "SUMMARY:Stage", "END:VEVENT",
    "BEGIN:VEVENT", "UID:dentiste-utc", f"DTSTART:{d8(lundi)}T080000Z", f"DTEND:{d8(lundi)}T083000Z", "SUMMARY:Dentiste", "END:VEVENT",
    "END:VCALENDAR"])
ECOLE = ics([("e1", h(lundi, 8), h(lundi, 10), "SLAM", "B204", ""), ("e2", h(lundi, 14), h(lundi, 16), "Maths", "C12", "")])
requests.get = lambda url, **k: types.SimpleNamespace(text="<html>connexion</html>" if url.endswith(".html") else APPLE if "icloud" in url else ECOLE, content=b"x", raise_for_status=lambda: None)
O._ecrire("agenda.json", [])                               # agenda de HAPPY vidé : seuls l'école et Apple comptent ici
rel = lambda iso: f"J{(datetime.date.fromisoformat(iso[:10]) - lundi).days:+d} {iso[11:16]}"
print(E.regler("lien", "https://ecole.exemple.fr/edt.ics")["message"])
r = E.regler("perso_lien", "webcal://p42-caldav.icloud.com/published/2/abc")
print(r["message"], "| hôte :", r["perso"]["hote"])
print("basket :", [rel(e["debut"]) for e in E.perso() if e["titre"].startswith("Basket")])
for k in (0, 2, 3):
    d = E.journee(lundi + datetime.timedelta(days=k), maintenant=h(demain, 7))
    fin_stage = lundi + datetime.timedelta(days=4)
    print(f"jour +{k} :", [(e["genre"], e["titre"].replace(f"{fin_stage.day}/{fin_stage.month}", "J+4"), e["debut"][11:], e["fin"][11:], e["journee"]) for e in d["elements"]], "| cours :", d["nb_cours"], "| perso :", d["nb_agenda"])
print("« qu'est-ce que j'ai lundi » (outil) :", [l.split(" : ")[-1] for l in O.consulter_agenda(f"le {lundi.day}/{lundi.month}").splitlines()[1:]])
print("mauvais lien perso :", E.regler("perso_lien", "https://exemple.fr/agenda/page.html")["message"], "| nouveau gardé :", "page.html" in j.CONFIG.get("agenda_perso_ical", ""))
print("l'ancien lien reste :", bool(E.url_valide(j.CONFIG.get("agenda_perso_ical"))))
print(E.regler("perso_lien", "")["message"], len(E.perso()))
E.regler("lien", "")

print("\n=== 11. Jour sans cours (week-end, vacances) : le prochain cours est indiqué")
requests.get = lambda url, **k: types.SimpleNamespace(text=ECOLE, content=b"x", raise_for_status=lambda: None)
E.regler("lien", "https://ecole.exemple.fr/edt.ics")
d = E.journee(lundi - datetime.timedelta(days=1), maintenant=h(lundi - datetime.timedelta(days=1), 13))
print("veille :", d["nb_cours"], "cours | prochain :", d["prochain_cours"]["titre"], d["prochain_cours"]["quand"], d["prochain_cours"]["lieu"])
E.regler("lien", "")

print("\n=== 12. Vacances déduites des vrais cours : HAPPY le dit et passe sur l'agenda perso")
rentree = lundi + datetime.timedelta(days=14)
VAC = ics([("r1", h(rentree, 8), h(rentree, 10), "SLAM", "B204", ""), ("r2", h(rentree, 10), h(rentree, 12), "SISR", "Labo 2", "")])
requests.get = lambda url, **k: types.SimpleNamespace(text=APPLE if "icloud" in url else VAC, content=b"x", raise_for_status=lambda: None)
E.regler("lien", "https://ecole.exemple.fr/edt.ics"); E.regler("perso_lien", "webcal://p42-caldav.icloud.com/published/2/abc")
d = E.journee(lundi, maintenant=h(lundi, 7))
v = d["vacances"]
print("vacances :", v and (v["jusqua"] == rentree.isoformat(), v["cours"], v["lieu"]), "| perso ce jour :", [e["titre"] for e in d["elements"]])
print("dit par HAPPY :", [l.split(" : ", 1)[-1].replace(E._nom_jour(rentree, h(lundi, 7))[1], "<rentrée>") for l in O.consulter_agenda(f"le {lundi.day}/{lundi.month}").splitlines()[1:2]])
samedi = rentree - datetime.timedelta(days=2)
print("simple week-end avant la rentrée :", E.journee(samedi, maintenant=h(samedi, 9))["vacances"])
print("jour de cours :", E.journee(rentree, maintenant=h(rentree, 7))["vacances"])
E.regler("lien", ""); E.regler("perso_lien", "")
print("sans emploi du temps : rien de déduit :", E.journee(lundi, maintenant=h(lundi, 7))["vacances"])

print("\n=== 13. Devoirs et notes EcoleDirecte : rien d'inventé, nouveautés dites une fois, rappel la veille")
import happy_devoirs as D
D.enregistrer(j) if D._core is None else None
REF = datetime.datetime(2027, 1, 6, 16, 30)                  # mercredi 6 janvier 2027
def devoir(i, date, mat, contenu, fait=False, interro=False):
    SERVEUR["cdt"].setdefault(date, []).append({"matiere": mat, "codeMatiere": mat[:5], "aFaire": True, "idDevoir": i, "documentsAFaire": False,
                                               "donneLe": "2027-01-04", "effectue": fait, "interrogation": interro, "rendreEnLigne": False})
    SERVEUR["cdt_jour"].setdefault(date, []).append({"matiere": mat, "id": i, "nomProf": "Mme Y", "interrogation": interro,
                                                     "aFaire": {"idDevoir": i, "contenu": b(contenu), "documents": [], "effectue": fait}})
def note(i, mat, devoir_, valeur, saisie, classe="12,30", coef="1.00"):
    return {"id": i, "devoir": devoir_, "codePeriode": "A002", "codeMatiere": mat[:5], "libelleMatiere": mat, "valeur": valeur, "noteSur": "20",
            "coef": coef, "date": saisie, "dateSaisie": saisie, "nonSignificatif": False, "moyenneClasse": classe, "typeDevoir": "CONTROLE"}
PERIODES = [{"idPeriode": "A001", "codePeriode": "A001", "periode": "1er Semestre", "annuel": False, "dateDebut": "2026-09-01", "dateFin": "2027-01-17", "cloture": False,
             "ensembleMatieres": {"moyenneGenerale": "13,42", "moyenneClasse": "11,90", "disciplines": [
                 {"codeMatiere": "MATHS", "discipline": "MATHEMATIQUES", "moyenne": "12,50", "moyenneClasse": "10,80", "groupeMatiere": False},
                 {"codeMatiere": "SLAM", "discipline": "SLAM", "moyenne": "15,75", "moyenneClasse": "13,10", "groupeMatiere": False}]}},
            {"idPeriode": "A999Z", "codePeriode": "A999Z", "periode": "Année", "annuel": True, "dateDebut": "2026-09-01", "dateFin": "2027-07-04", "ensembleMatieres": {}}]
devoir(501, "2027-01-07", "MATHEMATIQUES", "<p>Exercices 3 et 4 page 45</p>")
devoir(502, "2027-01-07", "ANGLAIS LV1", "<p>Apprendre le vocabulaire</p>", fait=True)
devoir(503, "2027-01-11", "SLAM", "<p>Finir le TP&nbsp;PHP <b>(formulaire)</b></p>", interro=True)
SERVEUR["notes"] = {"notes": [note(901, "SLAM", "TP PHP", "15,50", "2026-12-15"), note(902, "MATHEMATIQUES", "Suites", "Abs", "2026-12-16")], "periodes": PERIODES}
j.CONFIG.pop("ed_compte", None)
E.regler("ed_connecter", {"identifiant": "flo.eleve", "mdp": "bon-mdp"})
avant = len(ALERTES)
r = E.regler("ed_repondre", 1)
print("relié :", r["ed"]["etat"], "| première lecture :", r["message"].split(". ", 1)[-1])
print("rien annoncé à la première lecture :", [x for x in ALERTES[avant:] if not x.startswith("Pour info")])
print("notes lues :", [(n["matiere"], n["valeur"], n["sur"], n["devoir"]) for n in D.notes()])
print("matières :", [ED._joli(x) for x in ("CULTURE GENERALE ET EXPRESSION", "ANGLAIS LV1", "SLAM", "Maths approfondies", "ED.PHYSIQUE & SPORT.")])
devoir(504, "2027-01-08", "CEJM", "<p>Lire le chapitre 4</p>")
SERVEUR["notes"]["notes"].append(note(903, "MATHEMATIQUES", "Probabilités", "17,00", "2027-01-06", classe="11,20", coef="2.00"))
avant = len(ALERTES)
D.actualiser(maintenant=REF)
print("nouveautés :", ALERTES[avant:])
avant = len(ALERTES)
D.actualiser(maintenant=REF)
print("relu -> rien de répété :", ALERTES[avant:])
print("devoirs lus :", [(d["date"], d["matiere"], d["contenu"], d["fait"], d["interro"], d["prof"]) for d in D.devoirs()])
print("rappel à 16h30 :", D.rappel_veille(maintenant=REF))
print("rappel à 18h :", D.rappel_veille(maintenant=REF.replace(hour=18)))
print("une seule fois :", D.rappel_veille(maintenant=REF.replace(hour=21)))
print("vendredi soir -> lundi :", D.rappel_veille(maintenant=datetime.datetime(2027, 1, 8, 19)))
for q in ("quels sont mes devoirs ?", "j'ai quoi à faire pour demain", "mes devoirs de maths", "j'ai des devoirs pour lundi ?", "j'ai des devoirs pour mardi ?",
          "ma dernière note ?", "mes dernières notes en slam", "ma moyenne", "ma moyenne en maths", "c'est quoi mes notes",
          "note que je dois appeler Léo", "rappelle-moi de faire mes devoirs à 18h"):
    print(f"{q:40} ->", D.repondre(q, maintenant=REF))
jeudi = datetime.date(2027, 1, 7)
print("agenda (consulter_agenda) :", [(t[0].date().isoformat(), t[1], t[2]) for t in D.source_agenda(datetime.datetime(2027, 1, 7), datetime.datetime(2027, 1, 9))])
bj = D.pour_journee(jeudi, REF)
print("briefing jeudi :", bj["devoirs"], "| suite :", bj["devoirs_suite"], "| note :", bj["derniere_note"])
fr = E.journee(jeudi, maintenant=REF)
print("frise : devoirs à part :", [e["titre"] for e in fr["elements"] if "rendre" in e["titre"]], len(fr["devoirs"]), fr["devoirs_suite"]["quand"])
r = E.regler("ed_oublier")
print("oublié :", D.devoirs(), D.notes(), "| réponse :", D.repondre("mes devoirs", maintenant=REF))

print("\n=== 14. Point du matin (une fois par jour, discret si occupé) et préparation de la veille")
import happy_matin as M
M._core is None and M.enregistrer(j)
JOUR = demain + datetime.timedelta(days=1)
while JOUR.weekday() not in (1, 2, 3, 4):                 # mardi..vendredi : la veille est un jour de semaine
    JOUR += datetime.timedelta(days=1)
JJ = JOUR.isoformat(); VEILLE = JOUR - datetime.timedelta(days=1)
SERVEUR["edt"] = [ed_cours(11, JJ, "08:00", "10:00", "SLAM", "B204"), ed_cours(12, JJ, "10:15", "12:15", "SISR", "Labo 2"),
                  ed_cours(13, JJ, "14:00", "16:00", "CEJM", "A12"), ed_cours(14, JJ, "16:00", "17:00", "EPS", "Gymnase", annule=True)]
SERVEUR["cdt"], SERVEUR["cdt_jour"] = {}, {}
devoir(601, JJ, "MATHEMATIQUES", "<p>Exercices 3 et 4 page 45</p>")
devoir(602, JJ, "ANGLAIS LV1", "<p>Vocabulaire</p>", fait=True)
SERVEUR["notes"] = {"notes": [note(911, "SLAM", "TP PHP", "15,50", VEILLE.isoformat()), note(912, "CEJM", "QCM", "11,00", "2026-09-30")], "periodes": PERIODES}
E.regler("ed_connecter", {"identifiant": "flo.eleve", "mdp": "bon-mdp"}); E.regler("ed_repondre", 1)
D.actualiser(signaler=False, maintenant=h(VEILLE, 12))
O._ecrire("agenda.json", [{"id": "b1", "titre": "Basket", "quand": h(JOUR, 18).strftime("%Y-%m-%dT%H:%M"), "repete": "aucune"}])
print(M.point_du_matin(h(JOUR, 7, 30)))
print("vacances :", M._ecole({"lien": True, "elements": [], "vacances": {"reprise": "lundi 4 janvier · 8h"}}))
print("week-end :", M._ecole({"lien": True, "elements": [], "vacances": None}), "| sans emploi du temps :", repr(M._ecole({"lien": False, "elements": [], "vacances": None})))
cfg = {"matin_auto": True, "matin_debut": "06:00", "matin_dernier": ""}
print("5h50, 6h, 10h55, 11h05, 12h :", [M.doit_parler(h(JOUR, a, b), cfg) for a, b in ((5, 50), (6, 0), (10, 55), (11, 5), (12, 0))])
DITS, DIFF = [], []
j.parler = lambda t, *a, **k: DITS.append(t)
avant = len(FRISES)
j.CONFIG["matin_dernier"] = ""
M.lancer_matin(h(JOUR, 7, 30))
print("dit :", len(DITS) == 1 and DITS[-1].startswith("Bonjour"), "| briefing ouvert :", len(FRISES) == avant + 1, FRISES[-1]["jour"] == JJ,
      "| refait le même jour :", M.doit_parler(h(JOUR, 9)), "| lendemain :", M.doit_parler(h(JOUR + datetime.timedelta(days=1), 7)))
sys.modules["happy_proactif"], ancien_pro = types.SimpleNamespace(niveau=lambda: "discret", differer=lambda t, urgent=False: DIFF.append(t)), sys.modules.get("happy_proactif")
j.CONFIG["matin_dernier"] = ""
M.lancer_matin(h(JOUR, 8))
print("en jeu : mis de côté :", len(DIFF) == 1, "| pas dit :", len(DITS) == 1)
sys.modules.pop("happy_proactif") if ancien_pro is None else sys.modules.__setitem__("happy_proactif", ancien_pro)
for q in ("fais-moi le point", "Happy, le point du jour", "briefing", "le point sur la situation au Moyen-Orient", "désactive le point du matin", "active le point du matin", "désactive le brief du matin"):
    r = M.repondre(q, maintenant=h(JOUR, 7, 30))
    print(f"{q:42} ->", (r[:60] + "…") if r and len(r) > 60 else r)
j.CONFIG["devoirs_rappel_h"] = 18
print("veille 19h :", D.rappel_veille(maintenant=h(VEILLE, 19)))
SERVEUR["cdt"], SERVEUR["cdt_jour"] = {}, {}
D.actualiser(signaler=False, maintenant=h(VEILLE, 12))
print("pas de cours ni de devoir le lendemain : rien :", D.rappel_veille(maintenant=h(JOUR, 19)))
print("\n=== 15. Outil de l'IA « consulter_ecole » (questions libres) : choisi au bon moment, données réelles seulement")
outil = j.OUTILS_DISPONIBLES["consulter_ecole"]
for q in ("est-ce que j'ai un contrôle bientôt ?", "j'ai bien bossé en maths ce trimestre ?", "mets de la musique"):
    print(f"{q:42} -> proposé :", "consulter_ecole" in [t["function"]["name"] for t in j._outils_pour([{"role": "user", "content": q}])])
print("interros :", outil(sujet="interros"))
print("notes :", "SLAM : 15,50/20 (TP PHP)" in outil(sujet="notes"), "| moyenne maths :", outil(sujet="moyennes", matiere="maths"))
print("paramètre inconnu ignoré :", outil(sujet="moyennes", inutile=1))
E.regler("ed_oublier")
print("non relié :", outil(sujet="devoirs"))
ap = E.regler("apercu")
print("anneau du jour : sans ouvrir le briefing :", sorted(ap), "| journée :", ap["jour"]["jour"] == datetime.date.today().isoformat())

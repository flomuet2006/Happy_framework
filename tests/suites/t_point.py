import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Fais-moi un point » : les vraies données, les phrases, le souci en dernier, les mots minutés, la réponse à la question de la fin,
# et le point sans la scène quand la page ne peut pas la montrer.
import datetime, json, math, os, shutil, struct, sys, threading, time, types, wave
os.environ["HOME"] = os.path.abspath("home_point"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_RESEAU"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import psutil
import happy as j
import happy_devoirs as D
import happy_emploi as E
import happy_github as G
import happy_matin as M
import happy_point as P

j.CONFIG.update(prenom_utilisateur="Flo", ville_par_defaut="Lyon")
j.VOIX_COUPEE.set(); P.LECTURE, P.ACCUEIL_S, P.SUJET_S, P.PAGE_S = 4000.0, 0.05, 0.05, 0.4
LUNDI = datetime.datetime(2027, 1, 11, 7, 30)
jour = LUNDI.date()
el = lambda genre, titre, a, b="", **k: dict({"genre": genre, "titre": titre, "lieu": "", "debut": f"{jour}T{a}", "fin": b and f"{jour}T{b}", "annule": False, "journee": False}, **k)
JOURNEE = {"lien": True, "debut_h": 7, "fin_h": 20, "elements": [el("cours", "Maths", "08:10", "09:05", lieu="B204"), el("cours", "Anglais", "10:00", "11:00", annule=True),
                                                                   el("cours", "NSI", "13:30", "15:20"), el("agenda", "Dentiste", "18:00")]}
E.journee = lambda j_=None, m=None: JOURNEE
DEVOIRS = [{"matiere": "Maths", "date": "2027-01-12", "fait": False, "interro": True}, {"matiere": "Anglais", "date": "2027-01-14", "fait": True, "interro": False},
           {"matiere": "NSI", "date": "2027-01-15", "fait": False, "interro": False}, {"matiere": "Histoire", "date": "2027-02-15", "fait": False, "interro": False}]
D.relie, D.devoirs, D.notes = lambda: True, lambda: DEVOIRS, lambda: [{"matiere": "NSI", "valeur": "16", "sur": "20", "saisie": "2027-01-11"}]
METEO = {"current_condition": [{"temp_C": "7", "lang_fr": [{"value": "Partiellement nuageux"}], "windspeedKmph": "14"}], "nearest_area": [{"latitude": "45.76", "longitude": "4.84"}],
         "weather": [{"mintempC": "3", "maxtempC": "9", "hourly": [{"time": "600", "chanceofrain": "20"}, {"time": "1500", "chanceofrain": "80"}]}]}
j.previsions_brutes = lambda ville: METEO
PC = {"cpu": 18.0, "ram": 54.0, "libre": 138, "batterie": None}
psutil.cpu_percent = lambda interval=None: PC["cpu"]
psutil.virtual_memory = lambda: types.SimpleNamespace(percent=PC["ram"])
psutil.sensors_battery = lambda: PC["batterie"]
P.shutil = types.SimpleNamespace(rmtree=shutil.rmtree, disk_usage=lambda c: types.SimpleNamespace(total=500 * P.GO, free=PC["libre"] * P.GO))
HUB = {"depots": [{"depot": "flo-dev/carnet", "nom": "carnet", "commits": 9, "tests": "ok", "lien": "", "corrigeable": False}], "jours": [[0, 2, 0, 4, 3, 0, 0]], "commits": 9, "demandes": 1, "bloque": ""}
G.pour_le_point = lambda maintenant=None: HUB
FAIT = []
G.corriger = lambda depot: FAIT.append(("corrige", depot)) or f"Je corrige {depot}."
P._voir = lambda lien: FAIT.append(("voir", lien)) or "Voilà."
P._rappeler = lambda matieres: FAIT.append(("rappel", matieres)) or "C'est noté."
P._analyser_pc = lambda: FAIT.append(("pc",)) or "J'analyse."

EVT, PAGE = [], {"reponse": "prete"}


def page(t, d):                                    # la fausse page répond comme la vraie
    if t == "point":
        EVT.append(d)
        if d["acte"] == "ouvrir" and PAGE["reponse"]:
            threading.Thread(target=P.regler, args=(PAGE["reponse"], d["id"])).start()


def attendre(acte, s=60.0):
    fin = time.time() + s
    while time.time() < fin and not any(e["acte"] == acte for e in EVT):
        time.sleep(0.02)
    time.sleep(0.2)
    return time.time() < fin


j.HOOKS_INTERFACE.append(page)
_jouer = P.jouer; P.jouer = lambda now=None: _jouer(now or LUNDI)
dire = lambda t: P.traiter_reflexe(t.lower(), t)
# les panneaux s'affichent quand leur source répond, les phrases suivantes d'un sujet sont des « dire » : l'ordre des sujets seul compte ici
actes = lambda: [e["acte"] + (f" {noms()[e['n']]}" if e.get("n", -1) >= 0 else "") for e in EVT if e["acte"] not in ("sujets", "dire")]
noms = lambda: [s["cle"] for s in [e for e in EVT if e["acte"] == "sujets"][-1]["sujets"]]

print("=== 1) les sujets, avec les vraies données")
for s in P.rassembler(LUNDI):
    print(f"[{s['cle']}] {s['chiffre']} {s['unite']} · {s['sous']} | souci : {bool(s.get('alerte'))}\n   {s['dit']}\n   {s['lignes']}\n   {json.dumps(s['forme'])}")
print("le soir :", [s["dit"] for s in P.rassembler(LUNDI.replace(hour=19)) if s["cle"] == "journee"], P.rassembler(LUNDI.replace(hour=19))[-1]["alerte"]["dit"])
print("\n=== 2) rien d'inventé : une source muette ou cassée n'a pas de panneau")
sauve = (j.previsions_brutes, G.pour_le_point, D.relie, E.journee)
j.previsions_brutes = lambda ville: 1 / 0; G.pour_le_point = lambda maintenant=None: None; D.relie = lambda: False; E.journee = lambda *a: {"lien": False, "elements": []}
print([s["cle"] for s in P.rassembler(LUNDI)])
j.previsions_brutes = lambda ville: time.sleep(3); t0 = time.time(); print("trop lente :", [s["cle"] for s in P.rassembler(LUNDI, 1.0)], "| en moins de deux secondes :", time.time() - t0 < 2)
j.previsions_brutes, G.pour_le_point, D.relie, E.journee = sauve

print("\n=== 2 bis) les rappels des sept jours, le plus proche d'abord")
import happy_outils as O
rappel = lambda titre, jours, h, mn=0: {"id": 1, "titre": titre, "quand": (LUNDI.replace(hour=h, minute=mn) + datetime.timedelta(days=jours)).isoformat(timespec="minutes"), "avant": 0, "repete": "aucune", "alerte": False}
_lire = O._lire; AGENDA = [rappel("Rendre le livre", 2, 14), rappel("Dentiste", 0, 18), rappel("Déjà passé", 0, 6), rappel("Dans dix jours", 10, 9), {"titre": "abîmé"}]
O._lire = lambda nom, defaut, **k: AGENDA if nom == "agenda.json" else _lire(nom, defaut, **k)
s = {x["cle"]: x for x in P.rassembler(LUNDI)}; print(s["rappels"]["chiffre"], "|", s["rappels"]["dit"].replace("18h", "dix-huit heures"), "|", [x[1] for x in s["rappels"]["lignes"]])
print("pas dit deux fois :", "Dentiste" not in s["journee"]["dit"], "| toujours dans la journée :", any("Dentiste" in x[1] for x in s["journee"]["lignes"]))
print("sans la scène, ceux des jours suivants :", M._rappels(LUNDI).split(". ")[-1].split(",")[0]); O._lire = _lire

print("\n=== 3) la scène, sans souci")
r = dire("Fais-moi un point"); print(actes()); print("tout est dit :", r)
print("déjà entendu, affiché seulement :", P.deja_dite(r), "| une seule fois :", P.deja_dite(r)); print("fin :", {k: v for k, v in EVT[-1].items() if k != "acte"})
s0 = [e for e in EVT if e["acte"] == "sujets"][-1]["sujets"][0]; print("envoyé à la page :", sorted(s0))
print("comprises :", [bool(P._RE_POINT.match(P.happy_scene._norm(t)) or P._RE_OU.match(P.happy_scene._norm(t))) for t in
      ("fais-moi un point", "Fais le point", "tu peux me faire un point ?", "fais mon briefing", "quoi de neuf ?", "où on en est ?", "le point")])
print("laissées aux autres :", [bool(P._RE_POINT.match(P.happy_scene._norm(t)) or P._RE_OU.match(P.happy_scene._norm(t))) for t in
      ("fais un point sur la guerre froide", "quoi de neuf en F1 ?", "mets un point à la fin", "mise à jour de Windows")])

print("\n=== 4) un souci : il passe en dernier, avec ses boutons")
HUB["depots"][0].update(tests="echec", corrigeable=True, lien="https://github.com/flo-dev/carnet/actions/runs/1"); PC["libre"] = 5
EVT.clear(); r = dire("fais le point"); print(actes(), "|", r.split(". ")[-1]); a = next(e for e in EVT if e["acte"] == "alerte"); print("souci sur :", noms()[a["n"]]); print([b["nom"] for b in a["boutons"]], EVT[-1]["question"])
print("rien n'est fait avant ta réponse :", FAIT)
print("« oui » :", dire("oui"), FAIT, "| la page se ferme :", actes()[-1]); print("une seule fois :", dire("oui"))
dire("fais le point"); print("« montre-moi l'erreur » :", dire("Montre-moi l'erreur"), FAIT[-1])
dire("fais le point"); print("« non » :", dire("non"), len(FAIT))
dire("fais le point"); print("autre chose efface la question :", dire("quelle heure est-il"), dire("oui"))
dire("fais le point"); P._attente["t"] -= 999; print("trop tard :", dire("oui"), len(FAIT))
HUB["bloque"] = "flo-dev/HAPPY"; print("envoi bloqué :", P._github(LUNDI)["alerte"]["dit"]); HUB["bloque"] = ""; HUB["depots"][0]["corrigeable"] = False
print("pas corrigeable d'ici :", [x["nom"] for x in P._github(LUNDI)["alerte"]["actions"]]); HUB["depots"][0]["tests"] = "ok"
print("disque :", P._pc(LUNDI)["alerte"]["dit"]); PC.update(libre=138, ram=95.0); print("mémoire :", P._pc(LUNDI)["alerte"]["dit"])
PC.update(ram=54.0, batterie=types.SimpleNamespace(percent=9, power_plugged=False)); x = P._pc(LUNDI)["alerte"]; print("batterie :", x["dit"], x["actions"]); PC["batterie"] = None

print("\n=== 5) couper la parole, et la page qui ne peut pas")
P.LECTURE = 15.0; fil = threading.Timer(0.5, P.regler, ("fermer",)); fil.start(); t0 = time.time(); EVT.clear(); r = dire("fais le point")
print("fermé en route :", time.time() - t0 < 2, "| fini :", EVT[-1]["fini"], "| seulement ce qui a été dit :", r); P.LECTURE = 4000.0
HUB["depots"][0].update(tests="echec", corrigeable=True); fil = threading.Thread(target=lambda: P.regler("repondre") if attendre("alerte") else None); EVT.clear(); P.SUJET_S = 0.6; fil.start(); dire("fais le point"); P.SUJET_S = 0.05
print("un bouton pendant la question :", dire("oui")); HUB["depots"][0].update(tests="ok"); P.LECTURE = 4000.0
PAGE["reponse"] = "impossible"; print("trop petite :", P.jouer(LUNDI) == "", "| laissé au briefing :", dire("fais le point"))
PAGE["reponse"] = ""; print("aucune page :", P.jouer(LUNDI) == "", "| en cours :", P.en_cours()); PAGE["reponse"] = "prete"
j._local_lecteur.distant = True; EVT.clear(); print("depuis le téléphone :", dire("fais le point"), EVT); j._local_lecteur.distant = False

print("\n=== 6) les mots tombent quand la voix les dit")
with wave.open("essai.wav", "wb") as f:            # une seconde de voix, une de silence, une de voix
    f.setnchannels(1); f.setsampwidth(2); f.setframerate(16000)
    f.writeframes(b"".join(struct.pack("<h", int((0 if 16000 <= i < 32000 else 12000) * math.sin(i / 8))) for i in range(48000)))
m = P.minuter("un deux trois quatre", "essai.wav", 3.0); print([x[0] for x in m], "| croissants :", m == sorted(m, key=lambda x: x[1]), "| rien dans le silence :", not [x for x in m if 1.15 < x[1] < 1.85])
print("en japonais, par petits groupes :", [x[0] for x in P.minuter("今日の授業は五コマあります。", "", 2.0)], repr(P._morceaux("今日の授業は五コマあります。")[1]))
print("\n=== 7) sans trou entre deux sujets")
print("une phrase à la fois :", P._phrases("Il fait 7,5 degrés à Lyon. Clair. Aujourd'hui, de 3 à 9 degrés. Prends un parapluie, la pluie est probable."), P._phrases("今日の授業は五コマあります、午前八時に始まります。宿題はまだ三件残っています、来週の金曜日までです。"))
shutil.copy("essai.wav", "rogne.wav")
with wave.open("rogne.wav", "rb") as f:
    son = f.readframes(48000)
with wave.open("rogne.wav", "wb") as f:
    f.setnchannels(1); f.setsampwidth(2); f.setframerate(16000); f.writeframes(b"\0" * 16000 + son + b"\0" * 32000)
P._rogner("rogne.wav"); d = P.happy_scene._duree_wav("rogne.wav"); print("le blanc du début et de la fin est enlevé, celui du milieu reste :", 3.0 <= d <= 3.25)
HUB["depots"][0].update(tests="ok"); lente = G.pour_le_point; P.SOURCES = [(c, (lambda now, f=f: (time.sleep(1.2), f(now))[1]) if c == "github" else f) for c, f in P.SOURCES]
QUAND = []; j.HOOKS_INTERFACE.append(lambda t, d: QUAND.append((time.time(), d["acte"], d.get("n"))) if t == "point" and d["acte"] in ("dire", "sujet", "calme", "fin") else None); EVT.clear(); t0 = time.time(); dire("fais le point")
print("une source lente ne retient pas les autres :", actes()); print("le premier sujet vient aussitôt :", next(t for t, a, _n in QUAND if a == "sujet") - t0 < 1.1)
print("aucun trou :", max(b[0] - a[0] for a, b in zip(QUAND, QUAND[1:])) < 1.0)
G.pour_le_point = lambda maintenant=None: time.sleep(30); P.SILENCE_S = 0.5; EVT.clear(); t0 = time.time(); dire("fais le point"); print("une source muette n'est pas attendue :", actes()[-3:], time.time() - t0 < 15)
os._exit(0)

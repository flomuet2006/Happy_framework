import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Autonomie du Docteur PC (happy_autonomie) : pilote automatique et mode Boost.
# Le Docteur PC et les processus sont simulés : aucun programme réel n'est touché, aucune réparation réelle n'est lancée.
import sys, os, time, types
os.environ["HOME"] = os.path.abspath("home_autonomie_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_autonomie as AU
import happy_docteur as DR

print("=== 1) ce que le pilote automatique fait seul, ce qu'il propose, ce qu'il laisse")
def reco(i, coche=True, admin=False, risque="aucun"):
    return {"id": i, "titre": "titre " + i, "coche": coche, "admin": admin, "risque": risque}
analyse = {"categories": {
    "nettoyage": {"recos": [reco("vider_temp"), reco("vider_dumps"), reco("vider_cache_chrome", coche=False)]},
    "demarrage": {"recos": [reco("demarrage:OneDrive"), reco("demarrage:Spotify", risque="faible")]},
    "reseau": {"recos": [reco("vider_dns"), reco("reinitialiser_winsock", admin=True, risque="faible")]},
    "sante": {"recos": [reco("restaurer_pilote:VMD"), reco("verifier_disque", admin=True), reco("test_memoire"),
                        reco("restauration_systeme", risque="faible")]},
    "pilotes": {"recos": [reco("pilote_wu:Intel", risque="moyen"), reco("pilote_cat:Realtek")]},
    "affichage": {"recos": [reco("adapter_happy:reduit")]},
    "inconnu": {"recos": [reco("formater_disque", risque="eleve")]}}}
seul, proposer = AU.choisir_auto(analyse)
print("   seul     :", [r["id"] for r in seul])
print("   proposé  :", [r["id"] for r in proposer])
print("   analyse vide :", AU.choisir_auto(None), AU.choisir_auto({}))

print("\n=== 2) quand il a le droit de passer")
H = 3600
cas = [("tout est bon", dict(maintenant=100 * H, derniere=70 * H, inactif_s=900, plein_ecran=False, secteur=True, batterie_pct=80, occupe=False)),
       ("déjà passé il y a 3 h", dict(maintenant=100 * H, derniere=97 * H, inactif_s=900, plein_ecran=False, secteur=True, batterie_pct=80, occupe=False)),
       ("jamais passé", dict(maintenant=100 * H, derniere=0, inactif_s=900, plein_ecran=False, secteur=True, batterie_pct=80, occupe=False)),
       ("plein écran", dict(maintenant=100 * H, derniere=0, inactif_s=900, plein_ecran=True, secteur=True, batterie_pct=80, occupe=False)),
       ("tu tapes encore", dict(maintenant=100 * H, derniere=0, inactif_s=40, plein_ecran=False, secteur=True, batterie_pct=80, occupe=False)),
       ("batterie 30 %", dict(maintenant=100 * H, derniere=0, inactif_s=900, plein_ecran=False, secteur=False, batterie_pct=30, occupe=False)),
       ("batterie 70 %", dict(maintenant=100 * H, derniere=0, inactif_s=900, plein_ecran=False, secteur=False, batterie_pct=70, occupe=False)),
       ("analyse en cours", dict(maintenant=100 * H, derniere=0, inactif_s=900, plein_ecran=False, secteur=True, batterie_pct=80, occupe=True))]
for nom, k in cas:
    print("   %-24s -> %r" % (nom, AU.peut_tourner(**k)))
AU._boost.etat["actif"] = True
print("   %-24s -> %r" % ("Boost actif", AU.peut_tourner(**cas[0][1])))
AU._boost.etat["actif"] = False

print("\n=== 3) compte rendu")
print("  ", AU.phrase_auto({}))
print("  ", AU.phrase_auto({"faits": ["Vider les temporaires (1,2 Go libérés)"], "avant": 61, "apres": 64, "proposes": []}))
print("  ", AU.phrase_auto({"faits": ["A (ok)", "B (ok)"], "avant": 61, "apres": 50, "annules": ["B"], "proposes": ["Réinitialiser Winsock"]}))
print("  ", AU.phrase_auto({"faits": [], "proposes": ["P1", "P2", "P3", "P4", "P5"]}))

print("\n=== 4) un passage complet avec un Docteur PC simulé")
class Core:
    CONFIG = {}
    logger = j.logger if hasattr(j, "logger") else None
    def sauvegarder_config(self): pass
core = Core()
if core.logger is None:
    import logging; core.logger = logging.getLogger("t")
annonces = []
def faux_docteur(score_apres, annulable=True):
    d = types.SimpleNamespace()
    d._etat = {"analyse": None}
    d._tour = [7]
    d.annules = []
    def analyser_maintenant():
        d._etat["analyse"] = dict(analyse, score=60, t=time.time())
        return {"ok": True, "score": 60}
    def appliquer(ids):
        d._etat["analyse"] = dict(d._etat["analyse"], score=score_apres)
        return {"ok": True, "entrees": [{"id": "restauration", "ok": True, "titre": "point", "resultat": "ok"}] +
                [{"id": i, "ok": True, "titre": "titre " + i, "resultat": "fait", "annulable": annulable and i == "demarrage:OneDrive", "seq": "s-" + i} for i in ids]}
    def annuler(seq):
        d.annules.append(seq); return {"ok": True}
    d.analyser_maintenant, d.appliquer, d.annuler = analyser_maintenant, appliquer, annuler
    d._annoncer = lambda r: annonces.append(r["message"])
    return d
for score in (63, 48):
    AU._core, AU._DR = core, faux_docteur(score)
    core.CONFIG.clear()
    f = AU.tour_auto()
    print("   note après %d :" % score, {k: f[k] for k in ("faits", "annules", "proposes", "avant", "apres")})
    print("     annulés côté Docteur :", AU._DR.annules, "| attente :", AU._DR._etat.get("attente", {}).get("ids"), "| tour :", AU._DR._etat.get("attente", {}).get("tour"))
    print("     dernier passage noté :", bool(core.CONFIG.get("autopilote_dernier")))
print("   annonces :", len(annonces))
core.CONFIG["docteur_autopilote"] = False
print("   désactivé :", AU.tour_auto()["message"], "| forcé :", AU.tour_auto(force=True)["ok"])

print("\n=== 5) Boost : qui est ralenti")
N, B = AU.NORMALE, AU.BASSE
procs = [{"pid": 1, "nom": "Game.exe", "cpu": 80, "nice": N}, {"pid": 2, "nom": "chrome.exe", "cpu": 14, "nice": N},
         {"pid": 3, "nom": "Discord.exe", "cpu": 9, "nice": N}, {"pid": 4, "nom": "MsMpEng.exe", "cpu": 6, "nice": N},
         {"pid": 5, "nom": "python.exe", "cpu": 12, "nice": N}, {"pid": 6, "nom": "notepad.exe", "cpu": 0.5, "nice": N},
         {"pid": 7, "nom": "OneDrive.exe", "cpu": 4, "nice": N}, {"pid": 8, "nom": "dejabas.exe", "cpu": 30, "nice": B},
         {"pid": 9, "nom": "TiWorker.exe", "cpu": 40, "nice": N}, {"pid": 10, "nom": "obs64.exe", "cpu": 20, "nice": N}]
import happy_scanner as SC
print("  ", [p["nom"] for p in AU.a_calmer(procs, "game.exe", SC.est_protege, {5})])

print("\n=== 5 bis) Boost automatique : qu'est-ce qu'un jeu au premier plan ?")
import happy_proactif as PR
for pp, plein in [((500, "HappyWeb.exe", "HAPPY"), True), ((501, "msedgewebview2.exe", "HAPPY"), True), ((42, "explorer.exe", ""), True),
                  ((43, "Discord.exe", "Discord"), True), ((44, "VALORANT-Win64-Shipping.exe", "VALORANT"), False),
                  ((45, "UnJeuInconnu.exe", "Mon jeu"), True), ((46, "UnJeuInconnu.exe", "Mon jeu"), False), ((47, "code.exe", "x"), True), (None, False)]:
    print("   %-45s -> %s" % (pp, AU.est_jeu(pp, plein, {500, 501}, SC.est_protege, PR.classer)))

print("\n=== 6) Boost : activer puis tout remettre (processus simulés)")
class Err(Exception): pass
class FauxP:
    def __init__(s, pid, nom, cpu, nice=N): s.pid, s._nom, s._cpu, s._nice, s.info = pid, nom, cpu, nice, {"pid": pid, "name": nom}
    def name(s): return s._nom
    def create_time(s): return 1000.0 + s.pid
    def cpu_percent(s, _): return s._cpu
    def nice(s, v=None):
        if v is None: return s._nice
        s._nice = v
TABLE = {p.pid: p for p in [FauxP(11, "chrome.exe", 25), FauxP(12, "Discord.exe", 9), FauxP(13, "Updater.exe", 7), FauxP(14, "calme.exe", 0.1)]}
vrai_psutil = AU.psutil
AU.psutil = types.SimpleNamespace(process_iter=lambda _=None: list(TABLE.values()), Process=lambda pid: TABLE[pid], Error=Err,
                                  sensors_battery=lambda: None)
vrai_fam = SC._famille_happy
SC._famille_happy = lambda: set()
try:
    AU._boost._performances = lambda: ""          # le test ne touche pas au mode d'alimentation de la machine
    r = AU._boost.activer("à ta demande")
    print("  ", r["message"])
    print("   priorités pendant :", {p._nom: ("basse" if p._nice == B else "normale") for p in TABLE.values()}, "| HAPPY en pause :", core._boost_actif if hasattr(core, "_boost_actif") else None)
    print("   état :", {k: AU._boost.etat[k] for k in ("actif", "auto", "calmes")})
    print("   deux fois :", AU._boost.activer()["message"])
    TABLE[13] = FauxP(13, "Autre.exe", 7, B)      # le pid 13 a été réutilisé par un autre programme : on n'y touche pas
    r = AU._boost.desactiver("à ta demande")
    print("  ", r["message"].split(" après ")[0], "| rendus :", r["message"].split("(")[-1])
    print("   priorités après :", {p._nom: ("basse" if p._nice == B else "normale") for p in TABLE.values()})
    print("   arrêter sans Boost :", AU._boost.desactiver()["message"])
finally:
    AU.psutil, SC._famille_happy = vrai_psutil, vrai_fam

print("\n=== 7) à la voix")
for t in ("active le boost", "boost", "mode boost", "booste mon pc", "arrête le boost", "coupe le boost", "désactive le mode boost",
          "entretiens mon pc tout seul", "répare mon ordi toi-même", "c'est quoi un boost de carrière ?", "nettoie mon bureau"):
    on, off, auto = bool(AU._RE_BOOST_ON.search(t)), bool(AU._RE_BOOST_OFF.search(t)), bool(AU._RE_AUTO.search(t))
    print("   %-40s -> %s" % (t, "arrêt" if off else "boost" if on else "entretien" if auto else "-"))

print("\n=== 8) réglages et état exposés à l'interface")
core.CONFIG.clear()
AU.enregistrer(core, AU._DR)
print("   défauts :", {k: v for k, v in AU.etat().items() if k != "boost"}, "| boost :", AU.etat()["boost"]["actif"])
print("  ", AU.regler("autopilote", False), AU.regler("boost_auto", False), AU.regler("inconnu"))
print("   après :", AU.etat()["autopilote"], AU.etat()["boost_auto"])
print("   délégué par le Docteur :", DR.regler("autopilote", True).get("ok"), DR.etat().get("autopilote"))
print("   un réflexe sans rapport ne passe pas :", AU.traiter_reflexe("quelle heure est-il ?"))

import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
import sys, os, time, json, threading
os.environ["HOME"] = os.path.abspath("home_v1_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import numpy as np
import happy as j
import happy_accueil as A, happy_focus as F, happy_auto as AU, happy_whatsapp as W, happy_proactif as P, happy_modele as MO
DIT, EVTS, TOASTS = [], [], []
j.parler = lambda t, *a, **k: DIT.append(t)
j._prononcer = lambda *a: None
j.notifier = lambda t, *a, **k: TOASTS.append(t)
j.HOOKS_INTERFACE.append(lambda type_, d: EVTS.append((type_, d)))
j.meteo_texte = lambda ville: f"À {ville}, 12 degrés, ciel couvert"
j.CONFIG["ville_par_defaut"] = "Rennes"
j.prenom_utilisateur = lambda: "Alex"

print("=== 1) séquence d'accueil « Welcome home »")
j._extras.ajouter_tache("faire la vaisselle")
lignes, phrases = A.lignes_accueil()
print("  lignes :", [l[0] for l in lignes])
print("  phrases :", [p for p in phrases if not p.startswith(("Bon", "Il est"))])
for t in ["Happy, je suis rentré", "je suis de retour", "me revoilà", "wake up daddy's home", "lance la séquence d'accueil",
          "je suis rentré à la maison, Happy", "je suis rentré dans les détails", "je suis là pour t'aider"]:
    EVTS.clear(); DIT.clear()
    r = A.traiter_reflexe(t.lower(), t)
    print(f"  {t!r:36} -> {'accueil' if r else 'rien'}{' | animation' if EVTS and EVTS[0][0] == 'accueil' else ''}"
          f"{' | dit 2 fois !' if DIT else ''}")
j._routines.creer_routine("accueil", [{"outil": "dire", "arguments": {"texte": "Musique d'entrée."}}])
def jusqua(f, s=30):                       # attend un résultat au lieu d'un temps fixe (serveur de tests parfois très lent)
    fin = time.time() + s
    while time.time() < fin and not f():
        time.sleep(0.03)


DIT.clear(); A.accueillir("test", dire=True); jusqua(lambda: "Musique d'entrée." in DIT and any("degrés" in d for d in DIT))
print("  mode « accueil » lancé et message dit :", "Musique d'entrée." in DIT, "|", any("degrés" in d for d in DIT))
print("  outil pour l'IA :", "sequence_accueil" in j.OUTILS_DISPONIBLES, "| groupe :", any("sequence_accueil" in o for _, o in j.GROUPES_OUTILS_MODULES if not callable(o)))

print("=== 2) détecteur de claquements (sons fabriqués)")
SR, rng = 16000, np.random.default_rng(0)
fond = lambda s, a=0.002: rng.normal(0, a, int(s * SR))
def clap(a=0.7):
    n = int(0.05 * SR); t = np.arange(n) / SR
    return rng.normal(0, 1, n) * a * np.exp(-t / 0.012) * np.minimum(1, t / 0.001)
def voix(s=0.6):
    t = np.arange(int(s * SR)) / SR
    return 0.25 * np.sin(2 * np.pi * 180 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 4 * t))
def compter(sig, sens=50):
    x = (np.clip(sig, -1, 1) * 32767).astype(np.int16); d = A.DetecteurClaquements(sens)
    return sum(d.ajouter(x[i:i + 480]) for i in range(0, len(x) - 480, 480))
c = np.concatenate
for nom, sig in [("deux claquements", c([fond(1), clap(), fond(0.4), clap(), fond(1.5)])),
                 ("un seul", c([fond(1), clap(), fond(2)])),
                 ("trois (applaudissements)", c([fond(1), clap(), fond(0.3), clap(), fond(0.3), clap(), fond(1.5)])),
                 ("trop espacés", c([fond(1), clap(), fond(1.2), clap(), fond(1.5)])),
                 ("voix", c([fond(1), voix(), fond(0.3), voix(), fond(1.5)])),
                 ("musique forte", c([fond(1, 0.12), clap(), fond(0.4, 0.12), clap(), fond(1.5, 0.12)]))]:
    print(f"  {nom:26} -> {compter(sig)}")

print("=== 3) personnalité et mode coach")
for t in ["sois plus sarcastique", "sois encore plus sarcastique", "arrête le sarcasme", "active le mode coach"]:
    print(f"  {t!r:32} -> {P.traiter_reflexe(t.lower(), t)}")
for h in P.NIVEAUX_HUMOUR:
    j.CONFIG["personnalite_humour"] = h
    print(f"  {h:17} | {P.phrase_coach([{'texte': 'faire la vaisselle', 'date': '2026-11-10'}], 0)}")
print("  consigne d'humour dans la personnalité :", "génie un peu arrogant" in j.contexte_personnalite(), "(très sarcastique)")
j.CONFIG["personnalite_humour"] = "pince-sans-rire"; print("  ton normal sans consigne :", "sarcastique" not in j.contexte_personnalite())
DIT.clear(); P._etat.update(cat="jeu", serie_cat="jeu", serie_debut=time.time() - 40 * 60, dernier_coach=0.0)
P._coach(time.time(), heure=15)
print("  coach pendant un jeu à 15 h : une relance qui cite la tâche :", len(DIT) == 1 and "faire la vaisselle" in DIT[0])
DIT.clear(); P._coach(time.time(), heure=15); print("  pas deux relances d'affilée :", DIT == [])
P._etat["dernier_coach"] = 0.0; P._coach(time.time(), heure=23); print("  silence à 23 h :", DIT == [])

print("=== 4) Pomodoro")
for t in ["mode concentration de 50 minutes sur la révision UML", "lance une session de travail de 40 min avec 10 minutes de pause et 2 cycles"]:
    print(f"  {F.traiter_reflexe(t.lower(), t)}"); print(f"    état : {F.etat_pomodoro()}"); F.arreter_pomodoro()
DIT.clear()
s = {"id": 1, "travail": 0.01, "pause": 0.01, "pause_longue": 0.01, "cycles": 2, "tache": "UML", "minutes_faites": 0,
     "cycle": 1, "phase": "travail", "fin": 0.0, "arret": threading.Event(), "gel_depuis": 0.0}
F._session.update(s); F._deroulement(s)
print("  déroulé :", [d.split(".")[0] for d in DIT], "| séance close :", F._session == {})

print("=== 5) demandes programmées")
AU._core = j
print(" ", AU.programmer_demande("résume-moi l'actualité tech en 3 points", "7h", "en semaine"))
r = [x for x in AU.regles() if x.get("demande")][0]
print("  règle :", AU.decrire(r))
AU.enregistrer(j)                         # dans HAPPY, c'est le serveur qui branche les automatisations
class Ctrl:
    def _toast(self, t, g="info"): TOASTS.append(t)
auto = AU.Automatisations(Ctrl())
POUSSE = []; j.pousser_alerte = lambda t: POUSSE.append(t)
QUESTIONS = []; j.repondre_a_distance = lambda q, historique=None: (QUESTIONS.append(q), "1. Sortie de X. 2. Mise à jour Y. 3. Rachat de Z.")[1]
auto.maintenant = lambda: time.struct_time((2026, 11, 16, 7, 2, 0, 0, 320, -1))      # lundi 7 h 02
auto.tick_heure(); jusqua(lambda: POUSSE and any(x.get("resultat") for x in AU.regles()))
print("  posée à l'IA :", QUESTIONS[-1][-45:] if QUESTIONS else "NON", "| envoyée au téléphone :", bool(POUSSE),
      "| gardée :", bool([x for x in AU.regles() if x.get("resultat")]))
auto.tick_heure(); time.sleep(0.5); print("  pas deux fois le même jour :", len(QUESTIONS) == 1)
auto.maintenant = lambda: time.struct_time((2026, 11, 21, 7, 2, 0, 5, 325, -1)); n = len(QUESTIONS)   # samedi
auto.tick_heure(); time.sleep(0.5); print("  pas le week-end :", len(QUESTIONS) == n)
print("  à l'arrivée, refusée :", AU.creer_regle("", "arrivee", demande="x")[1])

print("=== 6) WhatsApp (envoyé par l'utilisateur)")
for n in ["06 12 34 56 78", "+44 7700 900123", "0033612345678", "123"]:
    print(f"  {n!r:18} -> {W.numero_international(n) or 'invalide'}")
print(" ", W.enregistrer_contact("Maman", "06 12 34 56 78"))
OUVERT = []; W._ouvrir = lambda num, msg: (OUVERT.append((num, msg)), "application")[1]
print(" ", W.preparer_whatsapp("ma maman", "J'arrive dans 10 minutes"))
print("  ouvert :", OUVERT)
print(" ", W.preparer_whatsapp("Paul", "Salut"))
print("  jamais depuis le téléphone :", "preparer_whatsapp" not in j.OUTILS_DISTANT,
      "| jamais par l'IA maison :", bool(MO._JAMAIS.search("preparer_whatsapp")) and bool(MO._PRIVE.search("preparer_whatsapp")))
print("=== 7) outils proposés à l'IA selon la phrase")
def outils(phrase):
    return sorted({t["function"]["name"] for t in j._outils_pour([{"role": "user", "content": phrase}])} &
                  {"sequence_accueil", "demarrer_pomodoro", "programmer_demande", "regler_personnalite", "preparer_whatsapp"})
for p in ["je suis rentré", "lance un pomodoro", "chaque matin à 7h résume l'actu", "sois plus sarcastique", "envoie un whatsapp à maman"]:
    print(f"  {p!r:36} -> {outils(p)}")

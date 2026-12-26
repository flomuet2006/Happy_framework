import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.2 : une vraie conversation : l'IA voit aussi les annonces et les réponses instantanées, à leur place ; « CONGÉS » n'est pas un cours.
import datetime, os, sys, time, types
os.environ["HOME"] = os.path.abspath("home_conversation_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j

ENVOYE, REPONSES = [], []
def fausse_completion(messages, *a, **k):
    ENVOYE[:] = [(m["role"], m["content"]) for m in messages if m["role"] != "system"]
    return types.SimpleNamespace(choices=[types.SimpleNamespace(message=types.SimpleNamespace(content=REPONSES.pop(0) if REPONSES else "Profite bien.", tool_calls=None))])
j._completion_outils = fausse_completion
j.ia_disponible = lambda: True
j.CONFIG["voix_streaming"] = False
j._prononcer = lambda t: None
DIT = []; j.sortie_callback = DIT.append
class Reflexe:
    __name__ = "faux_reflexe"
    @staticmethod
    def traiter_reflexe(t, original=""):
        return {"publie mon projet": "Publié sur GitHub.", "ma clé": "Clé notée : sk-" + "abcdefghijklmnopqrstuvwxyz123456"}.get(t)
j.MODULES.insert(0, Reflexe)
def montre(titre):
    print(f"   {titre}")
    for r, c in ENVOYE:
        print("     ", "Flo  " if r == "user" else "HAPPY", "|", c.replace("\n\n", " // "))

print("=== 1) l'annonce est dans la conversation")
j.traiter_commande("raconte-moi une histoire de robot")
j.parler("Lundi tu commences à 8 h : SLAM.")                # une annonce, sans question
dernier = j.historique_conversation[-1]["content"]
j.traiter_commande("logique j'suis en vacances")
montre("ce que l'IA reçoit :")
print("   l'historique des modules n'a pas bougé :", dernier == "Profite bien.", "| la réponse n'y est qu'une fois :", sum(c.count("Profite bien.") for _, c in ENVOYE) == 1)

print("=== 2) une réponse instantanée aussi, avec la demande")
j.traiter_commande("publie mon projet")
j.traiter_commande("et du coup il est où ?")
montre("ce que l'IA reçoit :")
j.traiter_commande("ma clé"); j.traiter_commande("ok et après ?")
print("   une clé dite par un réflexe ne part pas à l'IA :", not any("sk-abc" in c for _, c in ENVOYE))
roles = [r for r, _ in ENVOYE]
print("   chacun son tour :", all(a != b for a, b in zip(roles, roles[1:])), "| commence et finit par Flo :", roles[0] == roles[-1] == "user")

print("=== 2 bis) beaucoup d'outils : les derniers échanges restent")
j.traiter_commande("une histoire de robot"); outils = j._outils_envoyes
j._outils_envoyes = lambda m: [{"function": {"name": "x", "description": "d" * 9000}}]
REPONSES[:] = ["Réponse numéro un. " + "mot " * 300, "Réponse numéro deux.", "Réponse numéro trois.", "Réponse numéro quatre."]
for t in ("premier sujet", "deuxième sujet", "troisième sujet", "quatrième sujet", "tu te souviens ?"):
    j.traiter_commande(t)
print("   messages envoyés :", len(ENVOYE), "|", " / ".join(c[:22] for _, c in ENVOYE))
m = [{"role": "system", "content": "s"}] + [{"role": r, "content": "x" * 900} for r in ("user", "assistant") * 4] + [{"role": "user", "content": "fin"}]
j._tenir_dans_le_budget(m, j._outils_envoyes(m), 1)
print("   raccourcis plutôt qu'oubliés :", len(m) - 1, max(len(x["content"]) for x in m) <= j.HISTO_COURT + 4, "| le message en cours est entier :", m[-1]["content"] == "fin")
m = [{"role": "system", "content": "s" * 16000}] + [{"role": r, "content": "x" * 900} for r in ("user", "assistant") * 4] + [{"role": "user", "content": "fin"}]
j._tenir_dans_le_budget(m, [], 1); print("   s'il n'y a vraiment plus la place, seul le message en cours part :", len(m) - 1)
j._outils_envoyes = outils

noms = lambda *m: [t["function"]["name"] for t in j._outils_pour([{"role": r, "content": c} for r, c in m])]
avant = ("assistant", "Publié sur GitHub.")
tous = len(noms(("user", "publie mon projet sur github")))
print("   GitHub cité juste avant : peu d'outils pour une remarque", len(noms(avant, ("user", "logique j'suis en vacances"))) < tous - 8, "| tous pour un « oui »", len(noms(avant, ("user", "oui"))) >= tous)

print("=== 3) oublier")
import happy_conversation as HC
for x in HC._fil: x["t"] -= 2 * HC.FIL_DUREE_S
j.traiter_commande("alors ?")
print("   au bout d'une heure, une annonce n'est plus renvoyée :", not any("SLAM" in c for _, c in ENVOYE))
j.parler("Il pleut."); j.effacer_memoire(); j.traiter_commande("dis-moi un truc drôle")
print("   mémoire effacée :", not any("pleut" in c or "SLAM" in c for _, c in ENVOYE))
j.parler("Rappel : dentiste."); r = j.repondre_a_distance("coucou, une idée de film ?", [])
print("   le téléphone garde sa propre discussion :", not any("dentiste" in c for _, c in ENVOYE))
j.parler("Rappel : piscine."); j.oublier_fil(); j.traiter_commande("une idée de livre ?")
print("   un autre profil ne voit pas les annonces :", not any("piscine" in c for _, c in ENVOYE))

print("=== 4) « CONGÉS » de minuit à minuit n'est pas un cours")
import happy_ecoledirecte as ED, happy_emploi as E, happy_devoirs as DV
vendredi = datetime.datetime(2026, 12, 25, 18, 30)
def edt(debut, fin, titre, genre="COURS"):
    return {"id": titre, "text": titre, "start_date": debut, "end_date": fin, "typeCours": genre}
def lire(*lignes):
    ED._demander = lambda *a, **k: {"data": list(lignes)}
    return ED.cours(vendredi.date(), vendredi.date())
for l in (edt("2026-12-28 00:00", "2026-12-28 23:59", "CONGÉS"), edt("2026-12-28 08:00", "2026-12-28 18:00", "Noël", "CONGE"), edt("2026-12-28 08:00", "2026-12-28 10:00", "SLAM")):
    c = lire(l)
    E.cours = lambda: c
    DV._cache = lambda: {}; DV._chemin = lambda: os.path.join(os.environ["HOME"], "devoirs.json"); DV.devoirs = lambda *a, **k: []; DV._alerter = lambda t: None
    print(f"   {l['text']:7} toute la journée : {c[0]['journee']} | la veille : {DV.rappel_veille(vendredi)}")
sys.stdout.flush(); os._exit(0)

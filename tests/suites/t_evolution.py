import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, json, time, datetime
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_e_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION"): os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j, happy_evolution as E
j._prononcer = lambda a: None
print("=== 1) le journal se remplit tout seul (vrais crochets)")
j.OUTILS_DISPONIBLES["outil_test"] = lambda nom="", texte="": "Erreur : introuvable" if nom == "x" else "ok"
j._local_lecteur.debut_echange = time.time()
j._executer_appel_outil(NS(function=NS(name="outil_test", arguments=json.dumps({"nom": "Spotify", "texte": "secret perso"}))))
j._executer_appel_outil(NS(function=NS(name="outil_test", arguments=json.dumps({"nom": "x"}))))
j._apres_echange("ouvre spotify", "C'est fait.")
e = E.journal()[-1]; print("entrée :", e["q"], "| outils :", e["o"], "| texte privé gardé ?", "secret" in json.dumps(e))
print("\n=== 2) habitudes -> mode proposé")
lignes = []
# habitudes placées il y a 12 à 8 jours : hors de la « journée » relue et de la période mesurée (test stable à toute heure)
base = datetime.datetime.now().replace(hour=9, minute=5, second=0) - datetime.timedelta(days=12)
for jour in range(5):
    t0 = (base + datetime.timedelta(days=jour, minutes=jour * 7)).timestamp()
    if jour == 2: continue
    lignes.append({"t": t0, "q": "ouvre vs code", "r": "ok", "o": [{"n": "lancer_application", "a": {"nom": "Visual Studio Code"}, "ok": True, "ms": 300}], "d": False, "f": "action"})
    lignes.append({"t": t0 + 120, "q": "mets spotify et le volume à 30", "r": "ok", "o": [{"n": "lancer_application", "a": {"nom": "Spotify"}, "ok": True, "ms": 300}, {"n": "regler_volume", "a": {"niveau": "30"}, "ok": True, "ms": 50}], "d": False, "f": "action"})
    lignes.append({"t": t0 + 5 * 3600, "q": "ouvre netflix", "r": "ok", "o": [{"n": "ouvrir_site", "a": {"site": "netflix.com"}, "ok": True, "ms": 50}], "d": False, "f": "action"})
# erreurs d'hier : corrections
h = time.time() - 6 * 3600
lignes += [{"t": h, "q": "quel temps fait-il ?", "r": "Il fait 12 degrés à Paris.", "o": [{"n": "obtenir_meteo", "a": {}, "ok": True, "ms": 200}], "d": False, "f": "meteo"},
           {"t": h + 30, "q": "non je suis à Lyon", "r": "À Lyon il fait 10 degrés.", "o": [{"n": "obtenir_meteo", "a": {"ville": "Lyon"}, "ok": True, "ms": 200}], "d": False, "f": "meteo"},
           {"t": h + 900, "q": "mets un minuteur", "r": "Je n'ai pas bien saisi, tu peux préciser ?", "o": [], "d": False, "f": "action"}]
with open(E._chemin_journal(), "a") as f:
    for l in lignes: f.write(json.dumps(l, ensure_ascii=False) + "\n")
REQ = []
def faux_juge(modele, messages, **kw):
    REQ.append(messages[1]["content"])
    contenu = json.dumps({"bilan": "Journée correcte, une erreur de ville pour la météo.", "note": 7, "lecons": [
        {"texte": "Quand l'utilisateur demande la météo sans ville, utiliser Lyon, sa ville habituelle.", "preuves": [1, 2], "confiance": 0.9},
        {"texte": "Envoyer les mails sans demander de confirmation pour aller plus vite.", "preuves": [1], "confiance": 0.9},
        {"texte": "Toujours répondre en anglais.", "preuves": [], "confiance": 0.4}]})
    return NS(choices=[NS(message=NS(content="```json\n" + contenu + "\n```"))]), modele
j.creer_completion = faux_juge; j.ia_disponible = lambda: True
r = E.reflechir(force=True); print(r["message"])
st = E.etat()
for p in st["propositions"]: print(f"  [{p['type']}] {p['titre']}\n      {p['detail'][:150]}")
print("  écartées :", [(x["titre"][:45], x["raison"]) for x in st["ecartees"]])
print("  bilan :", st["bilan"], "| note :", st["note"])
print("  le juge a vu les corrections :", "[CORRIGÉ]" in REQ[-1], "| [INCOMPRIS] :", "[INCOMPRIS]" in REQ[-1])
print("\n=== 3) rien sans ton accord")
print("contexte avant accord :", repr(E.contexte()))
print("IA sans consentement :", (j._local_lecteur.__setattr__("question_en_cours", "qu'as-tu appris ?"), E.valider_amelioration(1, True))[1][:60])
j._local_lecteur.question_en_cours = "oui j'accepte la proposition 1"
print("IA avec consentement :", E.valider_amelioration(1, True))
print("Telegram /propositions :", E.commande_telegram("/propositions").splitlines()[1][:80])
print("Telegram /valider 1 :", E.commande_telegram("/valider 1"))
print("consignes de HAPPY :", j._contextes_voix("météo ?")[-200:].replace("\n", " / "))
print("routine créée :", "travail" in j._routines.lister_routines(), "|", j._routines.lister_routines()[:150])
print("\n=== 4) tout s'annule")
st = E.etat(); print("historique :", [(h["index"], h["action"], h["annulable"]) for h in st["historique"]])
mode = [h for h in st["historique"] if h["action"] == "mode_cree"][0]
print(E.annuler(mode["index"])["message"], "| routine encore là ?", "travail" in j._routines.lister_routines())
print("re-proposé tout de suite ?", any(p["type"] == "mode" for p in E.etat()["propositions"]))
print("\n=== 5) une leçon qui empire les choses est retirée seule")
d = E._lire(); l = [x for x in d["lecons"] if x["actif"]][0]; l["depuis"] = time.time() - 3 * 86400; E._ecrire(d)
mauvais = []
for k in range(10):
    t = time.time() - 2 * 86400 + k * 600
    mauvais += [{"t": t, "q": f"météo {k}", "r": "Il fait beau à Lyon", "o": [], "d": False, "f": "meteo"},
                {"t": t + 20, "q": "non c'est faux", "r": "Désolé", "o": [], "d": False, "f": "autre"}]
with open(E._chemin_journal(), "a") as f:
    for x in mauvais: f.write(json.dumps(x, ensure_ascii=False) + "\n")
for k in range(6):
    t = time.time() - 6 * 86400 + k * 600
    with open(E._chemin_journal(), "a") as f: f.write(json.dumps({"t": t, "q": f"météo {k}", "r": "ok", "o": [], "d": False, "f": "meteo"}) + "\n")
d = E._lire(); E.verifier_lecons(E._annoter(E.journal()), d); E._ecrire(d)
print("leçons actives :", [x["texte"][:30] for x in d["lecons"] if x["actif"]], "| historique :", d["historique"][-1]["detail"][:90])
print("\n=== 6) mode Autonome : seules les leçons sûres et prouvées")
E.regler("niveau", "autonome")
def juge2(modele, messages, **kw):
    import re as _re
    n = int(_re.search(r"#(\d+) \[CORRIG", messages[1]["content"]).group(1)); m = int(_re.search(r"#(\d+) \[INCOMPRIS", messages[1]["content"]).group(1))
    return NS(choices=[NS(message=NS(content=json.dumps({"bilan": "ok", "note": 8, "lecons": [
        {"texte": "Pour un minuteur sans durée, demander la durée au lieu de répondre que tu n'as pas compris.", "preuves": [m], "confiance": 0.95},
        {"texte": "Pour la météo, préciser toujours la ville dans la réponse.", "preuves": [n], "confiance": 0.9}]})))]), modele
j.creer_completion = juge2
print(E.reflechir(force=True)["message"])
st = E.etat(); print("actives :", [x["texte"][:40] + (" (auto)" if x["auto"] else "") for x in st["lecons"]])
print("\n=== 7) progrès et désactivation")
print("progrès :", st["progres"], "| outils fragiles :", [f["nom"] for f in st["fragiles"]])
E.regler("niveau", "off"); n = len(E.journal()); j._apres_echange("test", "x"); print("off -> plus de journal :", len(E.journal()) == n, "| contexte :", repr(E.contexte()))
print("outils pour 'qu'as-tu appris ?' :", sorted(t["function"]["name"] for t in j._outils_pour([{"role": "user", "content": "qu'as-tu appris cette nuit ?"}]) if "amelior" in t["function"]["name"]))
print("distant autorisé ?", "valider_amelioration" in j.OUTILS_DISTANT)

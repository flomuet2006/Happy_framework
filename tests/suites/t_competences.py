import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.0 : compétences apprises. Un plan réussi -> recette (seul le TEXTE des arguments peut devenir un paramètre),
# réutilisée sans nouvelle planification, toujours validée par l'utilisateur. Faux modèle : aucun appel réseau.
import sys, os, time, json
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_comp_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
A, C = j._agent, j._competences
j._local = None
REPONSES = []                                   # ce que le faux modèle répond, dans l'ordre
APPELS = []


def creer(model, messages, **k):
    sys_ = messages[0]["content"]
    if "planificateur" in sys_ or "recette réutilisable" in sys_:
        APPELS.append("planification" if "planificateur" in sys_ else "generalisation")
        contenu = json.dumps(REPONSES.pop(0))
    else:
        contenu = "# Fiche\n- contenu"
    return NS(choices=[NS(message=NS(content=contenu, tool_calls=None), finish_reason="stop")], usage=None)


j.client_ia = NS(chat=NS(completions=NS(create=creer)), models=NS(list=lambda: NS(data=[])))
j._REMPLACEMENT["dernier_controle"] = time.time()
j.pousser_alerte = lambda t, **k: None; j.pousser_question = lambda *a, **k: None; j.notifier = lambda *a, **k: None
j._mobile_boite = lambda texte, titre="": 1
j.OUTILS_DISPONIBLES["rechercher_web"] = lambda requete="", **_: APPELS.append(("recherche", requete)) or f"Résultats pour {requete}."


def finir():
    t0 = time.time()
    while time.time() - t0 < 5 and A.etat_plan().get("etat") == "en_cours":
        time.sleep(0.05)


def tour(phrase):
    for m in j.MODULES:
        f = getattr(m, "nouveau_tour", None)
        f and f()
    return A.traiter_reflexe(A._norm(phrase), phrase)


# La recette, remplie avec son exemple, doit redonner EXACTEMENT le plan réussi (contrôle de happy_competences).
PLAN = {"titre": "Fiche OSI sur le téléphone", "etapes": [
    {"outil": "rechercher_web", "arguments": {"requete": "modèle OSI"}},
    {"outil": "rediger", "arguments": {"consigne": "fiche de révision courte sur modèle OSI", "donnees": "{{1}}"}},
    {"outil": "envoyer_au_telephone", "arguments": {"texte": "{{2}}", "titre": "Fiche modèle OSI"}}]}
RECETTE = {"nom": "Fiche de révision sur le téléphone", "description": "Faire une fiche de révision sur un sujet et l'envoyer sur le téléphone",
           "parametres": [{"nom": "sujet", "exemple": "modèle OSI"}],
           "etapes": [{"outil": "rechercher_web", "arguments": {"requete": "{sujet}"}},
                      {"outil": "rediger", "arguments": {"consigne": "fiche de révision courte sur {sujet}", "donnees": "{{1}}"}},
                      {"outil": "envoyer_au_telephone", "arguments": {"texte": "{{2}}", "titre": "Fiche {sujet}"}}]}

print("=== 1) rien à enregistrer tant qu'aucun plan n'a réussi")
print("  ", C.depuis_plan()["message"])

print("\n=== 2) un plan réussi -> compétence avec un paramètre")
REPONSES.append(PLAN); A.proposer_plan("fiche OSI sur mon téléphone"); tour("oui"); finir()
print("   plan :", A.etat_plan()["etat"])
REPONSES.append(RECETTE)
r = C.depuis_plan()
print("  ", r["message"])
c = r["competence"]
print("   étapes :", [(e["outil"], e["arguments"]) for e in c["etapes"]])
print("   même plan une 2e fois :", C.depuis_plan()["message"], "| compétences :", len(C.lister()))

print("\n=== 3) généralisations refusées (structure du plan réussi intouchable)")
reussi = A._reussis[0]
for nom_cas, mod in [("étape ajoutée", lambda r: r["etapes"].append({"outil": "envoyer_mail_brouillon", "arguments": {}})),
                     ("outil changé", lambda r: r["etapes"].__setitem__(0, {"outil": "lancer_application", "arguments": {"requete": "cmd"}})),
                     ("argument ajouté", lambda r: r["etapes"][0]["arguments"].update(url="http://x")),
                     ("paramètre inconnu", lambda r: r["etapes"][0]["arguments"].update(requete="{commande}"))]:
    rec = json.loads(json.dumps(RECETTE)); mod(rec)
    try:
        C.verifier_recette(rec, reussi); print(f"   {nom_cas:18} -> FAUX : acceptée")
    except ValueError as e:
        print(f"   {nom_cas:18} -> refusée ({e})")
print("   modèle qui ne répond pas : compétence gardée telle quelle (sans paramètre) :", end=" ")
REPONSES.append({"pas": "de recette"}); A._reussis.insert(0, dict(reussi, id="autre"))
r2 = C.depuis_plan("autre"); print(r2["ok"], r2["competence"]["parametres"]); C.supprimer(r2["competence"]["id"])

print("\n=== 4) réutiliser : PAS de nouvelle planification, mais toujours le « oui »")
APPELS.clear()
r = C.utiliser_competence("fiche de révision", {"sujet": "le protocole TCP"})
print("  ", r.splitlines()[0], "| planification par l'IA :", "planification" in APPELS)
p = A.etat_plan()
print("   titre :", p["titre"], "| étape 1 :", p["etapes"][0]["arguments"], "| état :", p["etat"])
print("   rien d'exécuté avant le oui :", not any(a[0] == "recherche" for a in APPELS if isinstance(a, tuple)))
tour("oui"); finir()
print("   après le oui :", A.etat_plan()["etat"], "| recherche faite :", [a for a in APPELS if isinstance(a, tuple)])
print("   compteur d'utilisation :", C.lister()[0]["utilisations"])
print("   un plan venu d'une compétence ne se ré-enregistre pas :", C.depuis_plan()["message"])

print("\n=== 5) paramètre manquant, valeur piégée, compétence inconnue")
print("  ", C.utiliser_competence("fiche de révision", {}))
C.utiliser_competence("fiche de révision", {"sujet": "{{1}} {sujet} " + "x" * 400})
print("   valeur nettoyée (pas d'accolades, 200 caractères max) :", len(A.etat_plan()["etapes"][0]["arguments"]["requete"]) <= 200,
      "{" not in A.etat_plan()["etapes"][0]["arguments"]["requete"])
A.annuler()
print("  ", C.utiliser_competence("pirater la NASA", {})[:60])

print("\n=== 6) depuis le téléphone : la liste blanche du téléphone s'applique aussi")
comp = {"id": "t1", "nom": "Ouvrir mon IDE", "description": "x", "parametres": [], "etapes": [{"outil": "lancer_application", "arguments": {"nom": "Code"}}],
        "cree": 0, "utilisations": 0}
C._sauver(C.lister() + [comp])
j._local_lecteur.distant = True
print("  ", C.utiliser_competence("Ouvrir mon IDE"))
j._local_lecteur.distant = False
C.supprimer("t1")

print("\n=== 7) l'IA les connaît, mais ne peut que les UTILISER")
outil = next(t for t in j.TOOLS if t["function"]["name"] == "utiliser_competence")
print("   listée dans l'outil :", "Fiche de révision sur le téléphone" in outil["function"]["description"])
print("   aucun outil pour créer / modifier / supprimer :", not any(n in j.OUTILS_DISPONIBLES for n in
      ("creer_competence", "modifier_competence", "supprimer_competence", "enregistrer_competence")))
noms = lambda texte: {t["function"]["name"] for t in j.choisir_outils([{"role": "user", "content": texte}])} if hasattr(j, "choisir_outils") else set()
print("\n=== 8) à la voix")
print("  ", C.traiter_reflexe("quelles sont mes compétences", "quelles sont mes compétences"))
REPONSES.append(PLAN); A.proposer_plan("x"); tour("oui"); finir()
REPONSES.append(RECETTE)
print("  ", C.traiter_reflexe("", "enregistre ce plan comme compétence appelée Fiche express"))
print("   envoyé à l'IA quand la demande y ressemble :", any(re.search(m, "fais-moi une fiche de révision sur le tcp") for m, o in j.GROUPES_OUTILS_MODULES
                                                      if isinstance(o, set) and "utiliser_competence" in o) if (re := __import__("re")) else None)

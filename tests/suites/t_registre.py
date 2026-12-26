import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Registre unique des outils : déclaration de chaque outil, « oui » exigé, outils internes, canal, rôle agent.
import sys, os, time, json
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_registre_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_registre as R
import happy_permissions as P
import happy_outils as O
j.parler = lambda *a, **k: None
j._prononcer = lambda *a: None
j.notifier = lambda *a, **k: None


def appel(_outil, **arguments):
    """Comme si l'IA appelait l'outil (passe par le Guardian et le registre)."""
    return j._executer_appel_outil(NS(function=NS(name=_outil, arguments=json.dumps(arguments, ensure_ascii=False))))


def message(texte):
    """Comme si tu le disais à HAPPY sur le PC : nouveaux tours puis réflexes."""
    for m in j.MODULES:
        if hasattr(m, "nouveau_tour"):
            m.nouveau_tour()
    for m in j.MODULES:
        if hasattr(m, "traiter_reflexe"):
            r = m.traiter_reflexe(texte.lower(), texte)
            if r:
                return r
    return None


print("1. Déclarations")
annonces = sorted({t["function"]["name"] for t in j.TOOLS})
print("   outils annoncés non déclarés :", [n for n in annonces if R.declaration(n) is None])
print("   registre chargé :", j._registre is R, "| premier réflexe :", j.MODULES[0] is R)
print("   regler_volume :", P.classify_tool("regler_volume"), "| supprimer_note :", P.classify_tool("supprimer_note"),
      "| lire_notes :", P.classify_tool("lire_notes"), "| outil non déclaré :", P.classify_tool("lire_truc_mcp"))

print("2. Suppression de toutes les notes : « oui » exigé")
O.ajouter_note("acheter du pain"); O.ajouter_note("réviser le modèle OSI")
r = appel("supprimer_note", toutes=True)
print("   réponse à l'IA :", r[:95])
print("   notes encore là :", "pain" in O.lire_notes() and "OSI" in O.lire_notes())
print("   attente :", R.en_attente()["description"])
print("   « oui » dans le même tour ignoré :", R._repondre("oui", distant=False))
print("   message « oui » :", message("Oui"))
print("   notes après :", O.lire_notes()[:60])

print("3. « non » annule")
O.ajouter_note("garder cette note")
appel("supprimer_note", numero=1)
print("   message « non » :", message("non merci"))
print("   note gardée :", "garder" in O.lire_notes(), "| attente vide :", R.en_attente() == {})

print("4. Un autre message abandonne l'action en attente")
appel("supprimer_note", numero=1)
rep = message("lis mes notes")                       # 10.1 : lu sur place par happy_quotidien, sans IA
print("   message « lis mes notes » :", rep.splitlines()[0] if rep else rep)
print("   attente vide :", R.en_attente() == {}, "| un « oui » plus tard :", message("oui"), "| note gardée :", "garder" in O.lire_notes())

print("5. Outils internes")
print("   eteindre_pc :", appel("eteindre_pc", delai=30)[:80])
print("   ouvrir_projet :", appel("ouvrir_projet", dossier="x")[:80])

print("6. Routine : création confirmée, extinction refusée depuis le téléphone")
etapes = [{"outil": "dire", "arguments": {"texte": "bonne nuit"}}, {"outil": "eteindre_pc", "arguments": {"delai": 60}}]
r = appel("creer_routine", nom="nuit", etapes=etapes)
print("   réponse à l'IA :", r[:60], "|", R.en_attente()["description"])
print("   message « ok vas-y » :", message("ok vas-y"))
print("   routines :", j.OUTILS_DISPONIBLES["lister_routines"]())
j._local_lecteur.distant = True
try:
    print("   lancée depuis le téléphone :", j.OUTILS_DISPONIBLES["lancer_routine"](nom="nuit"))
finally:
    j._local_lecteur.distant = False

print("7. Canal : une demande du téléphone se confirme au téléphone")
import happy_memoire as M
M.retenir("j'aime le chocolat noir") if hasattr(M, "retenir") else None
j._local_lecteur.distant = True
try:
    R.traiter_distant("oublie le chocolat")
    r = appel("oublier_souvenir", recherche="chocolat noir")
finally:
    j._local_lecteur.distant = False
print("   réponse à l'IA :", r[:45])
print("   « oui » sur le PC ignoré :", message("oui"))
print("   « oui » au téléphone :", j.repondre_a_distance("oui"))
print("   attente vide :", R.en_attente() == {})

print("8. Mail : l'envoi attend le « oui » et décrit le destinataire")
O.rediger_mail("prof@example.org", "Devoir", "Voici mon devoir.")
r = appel("envoyer_mail_brouillon")
print("   réponse à l'IA :", r[:45], "|", R.en_attente()["description"])
R.annuler()

print("9. Une tâche agent ne peut pas utiliser un outil à « oui »")
j._local_lecteur.orchestration_role = "agent"
j._local_lecteur.orchestration_scope = {"outils": ["supprimer_note"], "lecture_seule": [], "confirme": True}
try:
    print("   ", appel("supprimer_note", numero=1)[:80])
finally:
    j._local_lecteur.orchestration_role = None
    j._local_lecteur.orchestration_scope = None
print("   rien en attente :", R.en_attente() == {})

print("10. Un « oui » trop tard n'exécute jamais rien")
FAITS = []
j.OUTILS_DISPONIBLES["github_publier"] = lambda **k: FAITS.append(k) or "envoyé"


def vieillir(minutes):
    R._attente["t"] -= minutes * 60


O.ajouter_note("note à garder")
appel("supprimer_note", numero=1); vieillir(6)
print("   note, 6 minutes :", R.en_attente() == {}, "| gardée pour en reparler :", R.expiree() != {}, "| « oui » :", message("oui"))
appel("github_publier", depot="flo-dev/carnet", titre="x"); vieillir(6)
print("   envoi GitHub, 6 minutes :", R.en_attente().get("nom"))
print("   « j'ai dit oui, tu peux publier » :", message("j'ai dit oui, tu peux publier"), "| fait :", FAITS)
vieillir(25)
print("   31 minutes :", R.en_attente() == {}, "| « oui » n'envoie rien :", message("oui"), FAITS, "| on peut le dire :", R.expiree().get("nom"), R.expiree()["juste_apres"])
message("quelle heure est-il")
print("   un message plus tard :", R.expiree()["juste_apres"])
appel("supprimer_note", numero=1)
print("   une autre demande la remplace :", R.expiree() == {}, "| ce « oui » est pour la note :", message("oui")[:40], "| envoi :", FAITS)
appel("github_publier", depot="flo-dev/carnet", titre="x"); vieillir(31)
j._local_lecteur.distant = True
print("   pas depuis un autre canal :", R.expiree() == {})
j._local_lecteur.distant = False
R._expiree["t"] -= 3 * 3600
print("   oubliée après trois heures :", R.expiree() == {})
sys.stdout.flush()           # os._exit ne vide pas le tampon (sortie vide sous Windows)
os._exit(0)

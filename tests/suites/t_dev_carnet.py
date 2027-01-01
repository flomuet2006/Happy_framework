import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY-DEV se souvient : tes demandes réussies sont redites à chaque travail, ses ratés sont notés avec leur cause, une IA muette est mise de côté.
# Les IA sont jouées d'avance.
import os, sys, tempfile, time
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_dev_carnet_")
if os.name == "nt": os.makedirs(os.path.join(os.environ["USERPROFILE"], "AppData", "Local"), exist_ok=True)      # Edge refuse de s'ouvrir sans ce dossier
for v in ("JARVIS_TEST", "JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_dev as D
_OUVERT, D._ouvert_ici = D._ouvert_ici, lambda: True
import happy_dev_carnet as K
import happy_dev_constat as G
import happy_dev_exemple as X
import happy_dev_ias as I
import happy_dev_methode as M
import happy_dev_points as P

print("=== 1) plusieurs exemples dans une demande")
for d in ("quand je dis « lance un dé » il doit répondre « Tu as fait 4. » et quand je dis « pile ou face » il doit répondre « Pile ! » ou « Face ! »",
          "« mes notes » il me répond « Aucune note. », je veux « Rien. ». Et « mes tâches » répond « Aucune tâche. », je veux « Tout est fait. »",
          "« mes notes » affiche « A bc. »\nje veux que « mes tâches » dise « Rien du tout. »", "quand je dis « dé » il doit dire :\n« Un »\nou « Deux »",
          "quand je dis « lance un dé » il doit répondre « Tu as fait 4. »\nnon, « lance un dé » il répond « Tu as fait 9. », il doit dire « Tu as eu 4. »", "ajoute un bouton rouge"):
    print([(x["dite"], x["plainte"], x["voulu"]) for x in X.exemples(d)])

print("\n=== 2) un vrai travail : deux phrases demandées, une seule faite, puis les deux")
DEMANDES, CODEUR, VU = {}, [], []


def appeler(f, m):
    c = m[0]["content"]
    if c == P.LISTE:
        return DEMANDES["liste"]
    if c == P.RELECTURE:
        return "\n".join(f"{n}: OUI | return" for n in range(1, 9))
    if c in (P.MANQUE, M.EPREUVES_PY, M.EPREUVES_JS, M.JUGE, M.LECON, G.DIT, G.CONSTAT) or "ACTION" not in c:
        return "RIEN"
    VU.append(c + "\n" + m[-1]["content"])
    return CODEUR.pop(0) if CODEUR else "ACTION: tester\nACTION: fini Fait."


D.ias = lambda: [{"id": "a", "nom": "IA A"}, {"id": "b", "nom": "IA B"}]
D._appeler = appeler
AVANT = 'def repondre(phrase):\n    if phrase == "salut":\n        return "Bonjour."\n    return "Pas compris."\n'


def attendre(ident):
    fin = time.time() + 90
    while time.time() < fin and (ident in D._travaux or D._charger(ident)["etat"] not in ("libre", "autorisation")):
        time.sleep(0.05)
    return D._charger(ident)


def travail(texte, liste, *codes, ident=""):
    DEMANDES["liste"], CODEUR[:] = liste, list(codes)
    VU.clear()
    if not ident:
        ident = D.regler("nouveau", {"projet": PROJET})["chantier"]["id"]
        D._charger(ident)["tests_permis"] = True
    D.regler("envoyer", {"id": ident, "texte": texte})
    return attendre(ident)


def change(avant, apres):
    return f"ACTION: remplacer jeu.py\n<<<<<<< AVANT\n{avant}\n=======\n{apres}\n>>>>>>> APRES\nACTION: tester\nACTION: fini Fait."


def montrer(c):
    print("  ", [(e["verbe"], e["texte"], (e.get("detail") or "")[:170]) for e in c["messages"][-1].get("etapes") or [] if e["verbe"] in ("verifier", "acquis")])
    print("  ", c["messages"][-1]["texte"], "|", (c["messages"][-1].get("detail") or "")[:160], "|", c["messages"][-1].get("choix"), "|", [p["etat"] for p in c["points"]])


r = D.regler("nouveau_projet", "Jeu")
PROJET = r["chantier"]["projet"]["id"]
D.regler("supprimer", {"id": r["chantier"]["id"]})
DOSSIER = r["chantier"]["projet"]["chemin"]
with open(os.path.join(DOSSIER, "jeu.py"), "w", encoding="utf-8") as f:
    f.write(AVANT)
FIN = '    return "Pas compris."'
DE, PILE = '    if phrase == "lance un dé":\n        return "Tu as fait 3."\n', '    if phrase == "pile ou face":\n        return "Face !"\n'
c = travail("quand je dis « lance un dé » il doit répondre « Tu as fait 4. » et quand je dis « pile ou face » il doit répondre « Pile ! » ou « Face ! »",
            "- « lance un dé » répond « Tu as fait 4. »\n- « pile ou face » répond « Pile ! » ou « Face ! »", change(FIN, DE + FIN), change(FIN, PILE + FIN))
montrer(c)
print("   gardées avant d'appliquer :", D._acquis(PROJET), "|", D.appliquer(c)["ok"], "| après :", [(a["x"]["dite"], a["x"]["voulu"]) for a in D._acquis(PROJET)], "| carnet :", D._ses_rates())

print("\n=== 3) le travail suivant casse une ancienne demande : vu tout de suite, corrigé")
c = travail("quand je dis « salut » il doit répondre « Coucou toi ! »", "- « salut » répond « Coucou toi ! »",
            change(DE.rstrip("\n"), '    if "u" in phrase:\n        return "Coucou toi !"'), change('    if "u" in phrase:\n        return "Coucou toi !"', DE + '    if phrase == "salut ":\n        return ""'),
            change('return "Bonjour."', 'return "Coucou toi !"'))
montrer(c)
print("  ", D.appliquer(c)["ok"], [a["x"]["dite"] for a in D._acquis(PROJET)])

print("\n=== 4) deux demandes se contredisent : il te le demande, et le note")
MAL = change('return "Tu as fait 3."', 'return "Perdu."')
c = travail("le dé est truqué, je veux perdre à chaque fois", "- Le dé fait toujours perdre", MAL)
montrer(c)
print("   carnet :", [(f["cause"], f["detail"], f["fois"]) for f in D._ses_rates()])
e = D.etat()
print("   proposé :", {k: v for k, v in e["a_reprendre"].items() if k != "id"}, "|", e["causes"])
D.regler("rate_laisser", {"id": c["id"]})
print("   « non » :", D.etat()["a_reprendre"], D.etat()["causes"])
c = travail(D.OUBLIER, "", ident=c["id"])
montrer(c)
print("  ", D.appliquer(c)["ok"], [a["x"]["dite"] for a in D._acquis(PROJET)])
nom = c["messages"][-1]["sauvegarde"]

print("\n=== 5) une nouvelle façon de répondre remplace l'ancienne ; annulée, l'ancienne revient")
c = travail("quand je dis « salut » il doit répondre « Yo ! Ça va ? »", "- « salut » répond « Yo ! Ça va ? »", change('return "Coucou toi !"', 'return "Yo ! Ça va ?"'))
print("  ", D.appliquer(c)["ok"], [(a["x"]["dite"], a["x"]["voulu"]) for a in D._acquis(PROJET)])
print("  ", D.regler("annuler", {"id": c["id"], "nom": c["messages"][-1]["sauvegarde"]})["ok"], [(a["x"]["dite"], a["x"]["voulu"]) for a in D._acquis(PROJET)], "|", D._ses_rates()[-1]["cause"], "| proposé :", D.etat()["a_reprendre"])
D.regler("acquis_retirer", {"projet": PROJET, "dite": "salut"})
print("   retirée par toi :", [a["x"]["dite"] for a in D._acquis(PROJET)])

print("\n=== 6) ce qui a raté sert à la demande suivante, et « oui, retente » relance")
c = travail("quand je dis « raconte une blague courte » il doit répondre « Toc toc toc. »", "- « raconte une blague courte » répond « Toc toc toc. »", *[change(FIN, f'    if phrase == "blague {n}":\n        return ""\n' + FIN) for n in range(30)])
montrer(c)
rate = D.etat()["a_reprendre"]
print("   proposé :", rate.get("cause"), "|", rate.get("detail"))
CODEUR[:] = [change(FIN, '    if phrase == "raconte une blague courte":\n        return "Toc toc toc."\n' + FIN)]
VU.clear()
D.regler("rate_reprendre", {"id": c["id"]})
c = attendre(c["id"])
montrer(c)
print("   il sait pourquoi :", "L'essai d'avant a raté." in VU[0], "| plus proposé :", D.etat()["a_reprendre"], "|", D._ses_rates()[-1].get("resolu"))
travail("quand je dis « raconte une blague longue » il doit répondre « Il était une fois. »", "- « raconte une blague longue » répond « Il était une fois. »")
print("   une demande qui ressemble :", "CE QUI A DÉJÀ RATÉ SUR CE PROJET" in VU[0], "| une autre :", bool(K.dire(D._ses_rates(), PROJET, "x", "change la couleur du fond", M._mots)))

print("\n=== 7) plantage, IA en panne, arrêt : la cause est la bonne")
vrai = D._tour


def casse(*a, **k):
    raise KeyError("tests")


D._tour = casse
c = travail("ajoute un score", "- Il y a un score")
f = D._ses_rates()[-1]
print("  ", f["cause"], "|", f["detail"].split("(")[0])


def muettes(*a, **k):
    raise D.Refus("Tes IA ne répondent pas pour l'instant.")


D._tour = muettes
c = travail("continue", "", ident=c["id"])
print("  ", D._ses_rates()[-1]["cause"], D._ses_rates()[-1]["fois"], "| un examen n'est pas noté :", D._noter_travail({**c, "examen": "x"}, "ias"))
D._tour = vrai

print("\n=== 8) une IA muette deux fois de suite est mise de côté")
ch = os.path.join(tempfile.mkdtemp(), "ias.json")
suite = []
for bon in (False, False, True):
    I.noter(ch, "nvidia lente", 90, bon)
    suite.append(I.muette(ch, "nvidia lente"))
print("  ", suite, I.muette(ch, "nvidia jamais vue"))
D._modeles_vus["nvidia"] = (time.monotonic(), ["forte", "lente", "autre"])
for n in ("lente", "autre"):
    for _ in range(2):
        I.noter(D._ias_chemin(), "nvidia " + n, 90, False)
print("   pour coder :", D._modeles_code("nvidia"))
D._modele_vu.pas = "forte"
print("   pour relire ce que « forte » a écrit :", D._modeles_code("nvidia"))

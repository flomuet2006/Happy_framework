import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY-DEV fait des travaux entiers sur une copie de HAPPY, du message à la réponse, sans réseau, sans matériel et sans tes données (suite de t_dev_jumeau.py).
import os, sys, tempfile, time
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_dev_jumeau_travail_")
if os.name == "nt": os.makedirs(os.path.join(os.environ["USERPROFILE"], "AppData", "Local"), exist_ok=True)      # Edge refuse de s'ouvrir sans ce dossier
for v in ("JARVIS_TEST", "JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_dev as D
_OUVERT, D._ouvert_ici = D._ouvert_ici, lambda: True
import happy_essais as E

__import__("happy_dev_methode").DUREE_MAX_S = 160           # on vérifie ce que la copie répond, pas la vitesse du PC : 40 s ne suffisent pas toujours sous Windows


def lire(n):
    with open(os.path.join(RACINE, n), encoding="utf-8", newline="") as f:
        return f.read()


def attendre(c):
    """Le résultat n'est lu qu'une fois le travail fini, même sur un PC lent. Sans fin au bout de 15 minutes, c'est un blocage, et le test le dit."""
    fin = time.time() + 900
    while c["id"] in D._travaux or D._charger(c["id"])["etat"] not in ("libre", "autorisation"):
        if time.time() > fin:
            raise TimeoutError("le travail n'est pas fini après 15 minutes")
        time.sleep(0.05)
    return D._charger(c["id"])


N1 = "« mes notes » il me répond « Aucune note enregistrée. », je veux « Tu n'as rien noté. »"
RIEN = ("Aucune note enregistrée.", "Tu n'as rien noté.")
print("\n=== un travail entier sur HAPPY : raté d'abord, puis corrigé")
import happy_dev_constat as G
import happy_dev_methode as M
import happy_dev_points as P
VU, REPONSES = [], {P.LISTE: "- « mes notes » répond « Tu n'as rien noté. »", P.RELECTURE: "1: OUI | rien noté"}


def morceau(a, b):
    return f"ACTION: remplacer happy_outils.py\n<<<<<<< AVANT\n        return \"{a}\"\n=======\n        return \"{b}\"\n>>>>>>> APRES\nACTION: tester\nACTION: fini Fait."


D.ias = lambda: [{"id": "a", "nom": "IA A"}, {"id": "b", "nom": "IA B"}]
CODEUR = [morceau(RIEN[0], "Pas de note."), "Je lis.\nACTION: fini Fait.", morceau(RIEN[0], "Pas de note."), morceau("Pas de note.", RIEN[1])]


def appeler(f, m):
    if m[0]["content"] in REPONSES or m[0]["content"] in (P.MANQUE, M.EPREUVES_PY, M.EPREUVES_JS, M.JUGE, M.LECON, G.DIT, G.CONSTAT):
        return REPONSES.get(m[0]["content"], "RIEN")
    VU.append(m[-1]["content"])
    return CODEUR.pop(0) if CODEUR else "ACTION: fini Fait."


def sans_suites(c, voulues=(), complet=False):
    c["tests"] = {"etat": "ok", "signature": D._signature(c), "resume": "ok", "echecs": [], "date": 0, "complet": complet}
    return "ok"


vrai_tester = D._tester
D._appeler, D._tester = appeler, sans_suites
c = D.regler("nouveau", {"projet": "happy"})["chantier"]
D._charger(c["id"])["tests_permis"] = True
r = D.regler("envoyer", {"id": c["id"], "texte": N1})
c = attendre(c)
print([(e["verbe"], e["texte"], (e.get("detail") or "")[:120]) for m in c["messages"] for e in m.get("etapes") or [] if e["verbe"] == "verifier"])
print(c["messages"][-1]["texte"][:80], "|", [q["etat"] for q in c["points"]], "| il a su pourquoi :", any("et répond : Pas de note." in v for v in VU), "| ton HAPPY, lui, n'a pas bougé :", RIEN[0] in lire("happy_outils.py"))
print("\n=== une demande au hasard, comme sur ton PC : un nom oublié, une traduction de travers, un test déjà en échec")
import json
SUITES = []
D._tester, E.preparer_python = vrai_tester, lambda *a, **k: sys.executable
E._lancer_suites = lambda python, copie, suites=(), ligne=None, **k: SUITES.append(1) or {"bilan": {"ok": 1}, "resultats": []}
DE = 'def _de(c: str, n: str, question: bool = False):\n    if not _RE_DE.match(n):\n        return None\n    import random\n    return f"Tu as fait {random.randint(1, 6)}."\n\n\n'
BRANCHE = "_note, _chrono, _pratique)"
PLUS = next(l for l in lire("happy_quotidien.py").split("\n") if BRANCHE in l)
FIN = next(l for l in lire("happy_quotidien.py").split("\n") if l.startswith("def _pratique("))
rempl = lambda a, b: f"ACTION: remplacer happy_quotidien.py\n<<<<<<< AVANT\n{a}\n=======\n{b}\n>>>>>>> APRES\n"
trad = lambda k: "ACTION: traduire\n<<<<<<< CONTENU\n" + json.dumps({k: {"en": k.replace("Tu as fait", "You rolled"), "es": k.replace("Tu as fait", "Has sacado"), "de": k.replace("Tu as fait", "Du hast") + "", "ja": k.replace("Tu as fait", "出た目は")}}, ensure_ascii=False) + "\n>>>>>>> FIN\n"
ENTIER = rempl(PLUS, PLUS.replace("_chrono, _pratique", "_chrono, _de, _pratique")) + rempl(FIN, DE + FIN) + trad("Tu as fait {n}.") + "ACTION: tester\nACTION: fini Fait."
CODEUR[:] = [ENTIER, ENTIER, rempl("def _de(c: str", '_RE_DE = re.compile(r"lance la toupie magique$")\n\n\ndef _de(c: str') + "ACTION: tester\nACTION: fini Fait."]
REPONSES.update({P.LISTE: "- « lance la toupie magique » répond « Tu as fait 4. »", P.RELECTURE: "1: OUI | random.randint(1, 6)"})
VU.clear()
c = D.regler("nouveau", {"projet": "happy"})["chantier"]
D._charger(c["id"])["tests_permis"] = True
D.regler("envoyer", {"id": c["id"], "texte": "quand je dis « lance la toupie magique », il doit répondre « Tu as fait 4. » avec un chiffre au hasard entre 1 et 6"})
c = attendre(c)
print([(e["verbe"], e["texte"], (e.get("detail") or "")[:90]) for m in c["messages"] for e in m.get("etapes") or [] if e["verbe"] in ("verifier", "tester")])
print(c["messages"][-1]["texte"][:80], "|", [q["etat"] for q in c["points"]], "| le nom oublié lui est dit :", any("« _RE_DE » est utilisé, mais rien ne le crée" in v for v in VU), "| tests lancés :", len(SUITES))
print("traduction bien rangée :", [k for k in json.loads(D._lire(c, "web/langues/en.json"))["textes"] if "Tu as fait" in k])
D._traduire(c, json.dumps({"Il reste {n} points sur {total}.": dict.fromkeys(("en", "es", "de", "ja"), "{n} of {total} left.")}))
print("trous numérotés :", {k: v for k, v in json.loads(D._lire(c, "web/langues/en.json"))["textes"].items() if "Il reste {0} points sur" in k})
X1 = {"suite": "t_a", "raison": "la sortie a changé", "ecarts": ["--- attendu", "+++ obtenu", "@@ -1 +1 @@", "-tout va bien", "+finir.py sans traduction"], "brut": "vieux bruit"}
X2 = {**X1, "ecarts": X1["ecarts"] + ["+de : 1 problème"]}
print("test déjà en échec :", D._sans_l_ancien(X1, E._signature(X1)), D._sans_l_ancien(X2, E._signature(X1))["ecarts"], D._sans_l_ancien(X2, "") is X2)

print("\n=== la même erreur revient : il s'en rend compte, change d'IA, puis rend la main")
import happy_recherche
import happy_dev_boucle as B
SUITES.clear(); VU.clear()
CHERCHES = []
happy_recherche.peut_chercher = happy_recherche.cle_definie = lambda: True
happy_recherche.rechercher_web = lambda q: CHERCHES.append(q) or "[1] La solution (https://doc.exemple.fr)."
RATE = {"suite": "t_registre", "statut": "ratée", "raison": "la sortie a changé", "ecarts": ["-ok", "+PermissionError : [WinError 5] Access is denied: 'C:\\\\Users\\\\moi\\\\secret.txt'"], "brut": ""}
E._lancer_suites = lambda python, copie, suites=(), ligne=None, **k: SUITES.append(1) or ({"bilan": {"ok": 1}, "resultats": []} if "def _de(" not in open(os.path.join(copie, "happy_quotidien.py"), encoding="utf-8").read() else {"bilan": {"ok": 1}, "resultats": [dict(RATE)]})
BON = ENTIER.replace("_RE_DE.match(n)", '"lance la toupie magique" in n').replace("ACTION: fini Fait.", "")
CODEUR[:] = [BON, BON] + [rempl('    return f"Tu as fait {random', f'    essai_{k} = {k}\n    return f"Tu as fait {{random') + "ACTION: tester" for k in range(9)]
c = D.regler("nouveau", {"projet": "happy"})["chantier"]
D._charger(c["id"])["tests_permis"] = True
D.regler("envoyer", {"id": c["id"], "texte": "quand je dis « lance la toupie magique », il doit répondre « Tu as fait 4. » avec un chiffre au hasard entre 1 et 6"})
c = attendre(c)
print([(e["verbe"], e["texte"]) for m in c["messages"] for e in m.get("etapes") or [] if e["verbe"] in ("tester", "internet", "reprendre", "relayer")])
print(c["messages"][-1]["texte"], "|", c["messages"][-1].get("detail"), "|", c["messages"][-1].get("choix"), "| à reprendre :", c.get("reprendre"))
print("cherché :", CHERCHES, "| il le lit :", any("La solution" in v for v in VU), "| fichier protégé dit :", any("Ces fichiers sont protégés" in v and "happy_registre.py" in v for v in VU))
s = {}
print("compter :", [B.compter(s, v, {"t": e}) for v, e in (("a", "ligne 3"), ("a", "ligne 3"), ("b", "ligne 9"), ("c", "autre chose"), ("d", "ligne 3"), ("e", "autre chose"), ("f", ""))], B.compter(s, "g", {}))
a_moi = lambda m: m.lower() in ("mon_module", "secret_de_flo", "happy")
for e in ("AttributeError : module 'pygame' has no attribute 'Colour' (jeu.py, ligne 3 : x)", "AttributeError : module 'mon_module' has no attribute 'x'", "AssertionError : [WinError 5] non", "TypeError : lire() missing 1 required argument",
          "OSError : [WinError 193] %1 is not a valid Win32 application: 'C:/Users/moi/a.dll'", "requests.exceptions.ConnectionError: Max retries exceeded with url: https://prive.exemple/cle=1 secret_de_flo", "File \"/x/site-packages/PIL/Image.py\", line 3\nValueError: unknown resampling filter 'moi et moi'", "NameError : name 'x'"):
    print(repr(B.recherche(e, a_moi)))
sys.stdout.flush()
os._exit(0)

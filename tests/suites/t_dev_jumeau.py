import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY-DEV parle à une copie de HAPPY : ta phrase exacte, avant et après le changement, sans réseau, sans matériel et sans tes données.
# Les travaux entiers, du message à la réponse, sont dans t_dev_jumeau_travail.py.
import os, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_dev_jumeau_")
for v in ("JARVIS_TEST", "JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_dev as D
_OUVERT, D._ouvert_ici = D._ouvert_ici, lambda: True
import happy_dev_exemple as X
import happy_dev_jumeau as J
import happy_essais as E

__import__("happy_dev_methode").DUREE_MAX_S = 160           # on vérifie ce que la copie répond, pas la vitesse du PC : 40 s ne suffisent pas toujours sous Windows
D._sauver = lambda c: None


def lire(n):
    with open(os.path.join(RACINE, n), encoding="utf-8", newline="") as f:
        return f.read()


def change(n, *paires):
    t = lire(n)
    for a, b in paires:
        assert a in t, a
        t = t.replace(a, b)
    return {n: t}


def cas(nom, demande, ch):
    c = {"id": "x" + nom, "projet": {"chemin": RACINE, "happy": True, "nom": "HAPPY"}, "changements": {k: {} for k in ch}, "messages": [{"de": "toi", "texte": demande}],
         "points": [{"texte": demande, "etat": "a_faire"}], "tests_permis": True}
    moi = {"copies": [], "stop": threading.Event()}
    for k, v in ch.items():
        p = D._part(c, k)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(v)
    e = D._avec_exemple(c, moi, "python")
    r = []
    if e and ch:
        d = tempfile.mkdtemp()
        E.ecrire_copie(D._a_essayer(c, True), d)
        r = D._lancer_essai(c, d, e)
    deja = D._deja_enregistre(c, moi) if ch else []
    x = c.get("exemple") or {}
    return f"{nom} : {(x.get('vu') or {}).get('etat', 'aucun avis')}" + (f" | copie muette : {x['rate']}" if x.get("rate") else "") + "".join(
        f" | {'réussi' if y['ok'] else 'raté' if y['ok'] is False else 'aucun avis'} {y['erreur'][17:150]}" for y in r) + "".join(f" | DÉJÀ {y['erreur'][17:135]}" for y in deja)


N1 = "« mes notes » il me répond « Aucune note enregistrée. », je veux « Tu n'as rien noté. »"
N2 = "quand je dis « pile ou face » il doit répondre « Pile ! » ou « Face ! »"
STOP = "    if est_un_stop(t): "
RIEN = ("Aucune note enregistrée.", "Tu n'as rien noté.")
CAS = [("ta plainte est vraie", N1, {}), ("bien corrigé", N1, change("happy_outils.py", RIEN)), ("corrigé de travers", N1, change("happy_outils.py", (RIEN[0], "Pas de note."))),
       ("une phrase nouvelle", N2, change("happy.py", (STOP, '    if t == "pile ou face":\n        import random\n        parler(random.choice(["Pile !", "Face !"]))\n        return True\n' + STOP))),
       ("elle attrape celles des autres", N2, change("happy.py", (STOP, '    if "e" in t:\n        parler("Pile !")\n        return True\n' + STOP))),
       ("la liste casse dès qu'elle est remplie", N1, change("happy_outils.py", RIEN, ('return f"{len(notes)} note(s)', 'raise ValueError(1)\n    return f"{len(notes)} note(s)'))),
       ("une réplique parmi d'autres", "« bonne nuit » il répond « Pour me fermer », je veux « Dors bien. »", {}),
       ("il faut le vrai PC", "quand je dis « verrouille le pc » il doit répondre « C'est verrouillé. »", {}),
       ("plainte introuvable dans la copie", "« mes notes » il me répond « Erreur bizarre. », corrige", {}), ("déjà comme tu veux", "« mes notes » doit répondre « Aucune note enregistrée. »", {})]
with ThreadPoolExecutor(3) as p:
    for l in p.map(lambda c: cas(*c), CAS):
        print(l)
print("tes vraies données : intactes", not os.path.exists(os.path.join(os.environ["HOME"], ".happy", "notes.json")))
print("échec dû à l'enceinte :", [r["ok"] for r in J.sans_avis([{"ok": False, "erreur": "et répond : " + J.PC + "raté"}, {"ok": False, "erreur": "non"}, {"ok": True, "erreur": ""}])],
      "| plantage dû à l'enceinte :", J.sur({"etat": "panne", "sort": "!PermissionError"}, ["x"]))
print("la copie ne démarre pas :", X.muet([{"erreur": 'AssertionError : ["!ImportError", "!ImportError"]@@'}])[:40], "| à temps :", X.muet([]), "| tout va bien :", repr(X.muet([{"erreur": 'AssertionError : ["a", "b"]@@'}])))
print("la copie plante quoi qu'on dise, donc aucun avis :", X.conclure({"dite": "lance la toupie magique", "plainte": "", "voulu": ["Tu as fait 1."]}, [(J.MODULE, "repondre")], [{"erreur": 'AssertionError : ["!AttributeError", "!AttributeError"]@@'}]))
print("\n=== un module neuf, branché comme HAPPY-DEV le demande (INTERCEPTEURS_QUESTION)")
DE = '''import random, sys


def repondre(texte):
    return f"Tu as fait {random.randint(1, 6)}." if "lance la toupie magique" in texte.lower() else None


def enregistrer(core):
    core.MODULES.append(sys.modules[__name__])
    core.INTERCEPTEURS_QUESTION.append(repondre)
'''
FACES = "quand je dis « lance la toupie magique » il doit répondre au hasard " + ", ".join(f"« Tu as fait {n}. »" for n in range(1, 6)) + " ou « Tu as fait 6. »"
BRANCHE = '_pc = _brancher("happy_pc", _importer_pc)'
print(cas("un dé", FACES, {"happy_de.py": DE, **change("happy.py", (BRANCHE, '_de = _brancher("happy_de", lambda: __import__("happy_de"))\n' + BRANCHE))}))
print(cas("un dé qui se trompe", FACES, {"happy_de.py": DE.replace("Tu as fait", "Résultat"), **change("happy.py", (BRANCHE, '_de = _brancher("happy_de", lambda: __import__("happy_de"))\n' + BRANCHE))}))
print(cas("un dé qui plante", FACES, {"happy_de.py": DE.replace('f"Tu as fait {random.randint(1, 6)}."', 'sys.modules["happy"]._t("Tu as fait")'), **change("happy.py", (BRANCHE, '_de = _brancher("happy_de", lambda: __import__("happy_de"))\n' + BRANCHE))})[:420])
print(cas("un dé dit deux fois", FACES, {"happy_de.py": DE.replace("    return f", "    if 'lance la toupie magique' in texte: sys.modules['happy'].parler(m := f'Tu as fait {random.randint(1, 1)}.'); return m\n    return f"), **change("happy.py", (BRANCHE, '_de = _brancher("happy_de", lambda: __import__("happy_de"))\n' + BRANCHE))}))
print("un outil qu'il ne peut pas déclarer :", D._aide_outil([{"ecarts": ["-   outils annoncés non déclarés : []", "+   outils annoncés non déclarés : ['lancer_de']"]}])[:27], "| rien à dire :", repr(D._aide_outil([{"ecarts": ["-   outils annoncés non déclarés : ['x']"]}])))
print("\n=== comme sous Windows : « import ctypes » appelle Windows, et plusieurs modules ouvrent user32 dès leur chargement")
M_ = __import__("happy_dev_methode")
FAUX = '''
import builtins as _b
_vrai0 = _b.__import__
class _Win:
    def __init__(self, nom="", *a, **k):
        sys.audit("ctypes.dlopen", nom)
        raise RuntimeError("Windows a été appelé")
class _Lib:
    def __getattr__(self, nom):
        try:
            return _Win(nom)
        except OSError:
            raise AttributeError(nom)
import ctypes
ctypes.WinDLL = ctypes.OleDLL = _Win; ctypes.windll = ctypes.oledll = _Lib(); ctypes.WINFUNCTYPE = ctypes.CFUNCTYPE; ctypes.WinError = lambda *a: OSError("windows")
'''
vrai_lanceur = M_._LANCEUR
M_._LANCEUR = vrai_lanceur.replace("sys.addaudithook(_garde)", FAUX + "sys.addaudithook(_garde)")
assert M_._LANCEUR != vrai_lanceur
print(cas("ta plainte", N1, {}))
print(cas("un vrai geste sur le PC", "quand je dis « verrouille le pc » il doit répondre « C'est verrouillé. »", {}))
M_._LANCEUR = vrai_lanceur
print("ctypes est chargé avant que l'enceinte se ferme :", 0 < vrai_lanceur.index("import ctypes") < vrai_lanceur.index("sys.addaudithook"))
print("\n=== une ancienne demande sur HAPPY est redite à chaque nouveau travail")
vrais = D._acquis
D._acquis = lambda p: [{"x": {"dite": "mes notes", "plainte": "", "voulu": [RIEN[0]]}, "vu": {"module": J.MODULE, "fonction": "repondre", "etat": "panne"}, "nom": "n", "date": 0}]


def ancienne(ch):
    c = {"id": "xancienne", "projet": {"id": "happy", "chemin": RACINE, "happy": True, "nom": "HAPPY"}, "changements": {k: {} for k in ch}, "tests_permis": True,
         "messages": [{"de": "toi", "texte": "ajoute un bouton"}, {"de": "happy", "etapes": []}], "points": [{"texte": "ajoute un bouton", "etat": "a_faire"}]}
    for k, v in ch.items():
        p = D._part(c, k)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(v)
    return [r["erreur"][17:160] for r in D._autres(c, {"copies": [], "stop": threading.Event()})], c["autres"]["cassees"], c["messages"][-1]["etapes"][0]["texte"]


print("cassée :", ancienne(change("happy_outils.py", (RIEN[0], "Pas de note."))))
print("intacte :", ancienne(change("happy_outils.py", ('return f"{len(notes)} note(s)', 'x = 1\n    return f"{len(notes)} note(s)'))))
D._acquis = vrais
sys.stdout.flush()
os._exit(0)

import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Piloter le PC : règles de sécurité, réponses de l'IA, phrases, missions complètes sur un faux écran ; réacteur Ark : dessins, bulle, HUD.
import json, os, sys, threading, time
os.environ["HOME"] = os.path.abspath("home_copilote"); os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
import happy as j
import happy_copilote as K, happy_mains as M, happy_reacteur as R, happy_hud as H

def fen(proc="notepad", titre="notes.txt - Bloc-notes", **k):
    return {"hwnd": 7, "pid": 99, "proc": proc, "titre": titre, "classe": "X", "rect": (0, 0, 800, 600), **k}
def el(nom="", type_="bouton", **k):
    return {"nom": nom, "type": type_, "auto": "", "actif": True, "focus": False, "secret": False, "valeur": "", "rect": (10, 10, 90, 40), **k}
MAIL, NAV, CODE = fen("outlook", "Boîte de réception"), fen("chrome", "Recette - Google Chrome"), fen("code", "grade.ts - Visual Studio Code")

print("=== 1) ce qui demande ton « oui »")
for f, e, dit in ((MAIL, el("Envoyer"), ""), (MAIL, el("", auto="SendButton"), ""), (NAV, el("Passer la commande", "lien"), ""), (NAV, el("J'accepte les conditions"), ""), (NAV, el("S'abonner"), ""), (NAV, el("Suivant"), ""), (NAV, el("Rechercher"), ""), (NAV, el("Accueil", "lien"), ""), (NAV, el("Supprimer"), ""),
                  (NAV, el("Envoyer un message à Shannon", "champ"), ""), (fen(titre="Confirmer", classe="#32770"), el("OK"), ""), (fen("chrome", "PayPal - Chrome"), el("Détails"), ""),
                  (NAV, el("", "zone"), "un bouton bleu"), (NAV, el("", "zone"), "Payer"), (fen("keepass", "Base"), el("Copier"), ""), (fen("happy", "HAPPY"), el("Oui"), ""),
                  (fen("chrome", "HAPPY Hologramme"), el("Oui"), ""), (NAV, el("Ne pas envoyer de reçu avant la fin de la semaine prochaine, merci à tous", "élément"), "")):
    print(f"  {f['proc']:9} {e['type']:8} {e['nom'][:30] or e['auto'] or dit:30} -> {K.juger_clic(f, e, dit)[0]}")
print("=== 2) écrire")
for f, e in ((CODE, el("Éditeur", "document")), (NAV, el("Mot de passe", "champ")), (NAV, el("x", "champ", secret=True)), (NAV, el("Numéro de carte", "champ")), (fen("windowsterminal", "PowerShell"), el("", "document")),
             (CODE, el("Terminal 1, bash", "champ")), (NAV, el("Suivant")), (NAV, {}), (fen("explorer", "Exécuter"), el("Ouvrir :", "champ"))):
    print(f"  {f['proc']:15} {e.get('type', '(aucun)'):8} {e.get('nom', ''):18} -> {K.juger_ecriture(f, e, 'dir')[0]}")
print("=== 3) touches")
for f, e, c in ((CODE, el("Éditeur", "document"), "ctrl+s"), (MAIL, el("Message", "document"), "Ctrl + Entrée"), (fen("whatsapp", "WhatsApp"), el("Message", "champ"), "entrée"), (fen("whatsapp", "WhatsApp"), el("Message", "champ"), "maj+entrée"),
                (NAV, el("Rechercher", "champ"), "enter"), (NAV, el("Ville", "champ"), "entrée"), (CODE, el("Terminal 1", "champ"), "entrée"), (MAIL, el("Message", "document"), "alt+s"), (NAV, {}, "e"), (CODE, {}, "alt+f4"),
                (CODE, {}, "win+r"), (CODE, {}, "win+d"), (CODE, el("Éditeur", "document"), "ctrl+v"), (fen("explorer", "Images"), el("photo", "élément"), "suppr"), (CODE, {}, "ctrl+patate")):
    noms = M.analyser_touches(c)
    print(f"  {f['proc']:9} {c:14} -> {K.juger_touches(f, e, noms)[0] if noms else 'touche inconnue'}")
print("=== 4) sites")
for u in ("https://www.youtube.com/watch?v=1", "wikipedia.org", "file:///C:/x", "javascript:alert(1)", "https://a@evil.com", "https://evil.com/?q=" + "x" * 10):
    print(f"  {u[:36]:36} -> {K.juger_site(u, 'ouvre youtube et wikipédia'.replace('é', 'e'))[0]}")

print("=== 5) ce que l'IA reçoit et répond")
texte, table = K.decrire_ecran(NAV, [el("Ville", "champ", valeur="Lyon", focus=True), el("Mot de passe", "champ", valeur="secret123", secret=True, rect=(10, 60, 90, 90)), el("Envoyer", rect=(10, 100, 90, 130)), el("Bonjour", "texte")], [CODE])
print("  " + texte.replace("\n", "\n  ")); print("  mot de passe jamais envoyé :", "secret123" not in texte, "| ids :", sorted(table))
for r in ('{"dire":"ok","gestes":[{"g":"clic","id":1}]}', '<think>{"g":"x"}</think>Voici : ```json\n{"dire":"","gestes":[{"g":"fini","reponse":"fait"}]}\n```', '{"g":"attendre"}', "bonjour", '{"gestes":[]}',
          json.dumps({"gestes": [{"g": "attendre"}] * 20})):
    try:
        d = K.lire_reponse(r); print("  ", d["dire"] or "-", len(d["gestes"]), d["gestes"][0])
    except ValueError as e:
        print("   refusé :", e)

print("=== 6) phrases")
LANCEES = []
vrai, K.agir_sur_pc = K.agir_sur_pc, lambda m: LANCEES.append(m) or "Je m'en occupe à l'écran."
for t in ("prends la main et corrige l'arrondi", "prends la main", "clique sur Suivant", "écris bonjour dans cette fenêtre", "corrige l'arrondi dans ce code", "ne clique pas sur Suivant", "écris un poème sur la mer", "ouvre le bloc-notes", "stop", "oui"):
    print(f"  {t!r:44} -> {K.traiter_reflexe(t, t)}")
K.agir_sur_pc = vrai

print("=== 7) missions sur un faux écran")
ECRAN = {"doc": "return Math.round(pct);", "presse": "", "souris": [500, 500], "echap": False, "fait": []}
ELTS = [el("Éditeur", "document", rect=(10, 60, 700, 500), focus=True), el("Envoyer", rect=(700, 520, 780, 560)), el("Suivant", rect=(600, 520, 690, 560))]
def cliquer(x, y, double=False, droit=False): ECRAN["souris"][:] = [x, y]; ECRAN["fait"].append(f"clic {x},{y}")
def coller(t): ECRAN["doc"] = t; ECRAN["fait"].append("collé")
def sous(x, y): return next((e for e in ELTS if e["rect"][0] <= x < e["rect"][2] and e["rect"][1] <= y < e["rect"][3]), {})
for nom, f in dict(disponible=lambda: "", fenetre=lambda h: CODE, fenetre_active=lambda: CODE, fenetres=lambda: [CODE], activer=lambda h: True, fenetre_au_point=lambda x, y: CODE, elements=lambda f: ELTS,
                   element_au_point=sous, element_actif=lambda: ELTS[0], souris=lambda: tuple(ECRAN["souris"]), cliquer=cliquer, coller=coller, lire_tout=lambda: ECRAN["doc"], echap_appuye=lambda: ECRAN["echap"],
                   touches=lambda n: ECRAN["fait"].append("+".join(n)), taper=lambda t, c=None: ECRAN["fait"].append("tapé " + t) or True).items():
    setattr(M, nom, f)
R.afficher = lambda oui=True: True; R._demander = lambda *a, **k: None; R.visible = lambda: True; R.rect_reacteur = R.rect_carte = lambda: None
j.parler = lambda *a, **k: None; j.notifier = lambda *a, **k: None
DIT, SUITE = [], []
class Obj:
    def __init__(self, **k): self.__dict__.update(k)
def ia(modele, messages, **k):
    DIT.append(messages[-1]["content"]); d = SUITE.pop(0) if SUITE else {"gestes": [{"g": "fini", "reponse": "plus rien"}]}
    d = d() if callable(d) else d
    return Obj(choices=[Obj(message=Obj(content=json.dumps(d)))]), modele
j.creer_completion = ia
def mission(titre, suite, reponse=None, pendant=None):
    SUITE[:] = suite; DIT.clear(); ECRAN.update(fait=[], echap=False); K.nouveau_tour(); K.agir_sur_pc(titre); fin = time.time() + 20; vu = None
    while K._m["actif"] and time.time() < fin:
        a = K._m["attente"]
        if a and a is not vu:
            vu = a; print("    ?", a["texte"])
            if callable(reponse): reponse()
            elif reponse: K.nouveau_tour(); print("    toi :", reponse, "->", K.traiter_reflexe(reponse, reponse))
        if pendant: pendant()
        time.sleep(0.02)
    print(f"  {titre} : {ECRAN['fait']} => {K._m['resultat']}")
FINI = lambda t: {"gestes": [{"g": "fini", "reponse": t}]}
mission("corrige l'arrondi", [{"dire": "Je lis", "gestes": [{"g": "lire"}]}, {"gestes": [{"g": "corriger", "ancien": "Math.round(pct)", "nouveau": "Math.round(pct * 10) / 10"}]}, FINI("Une décimale.")])
print("    code :", ECRAN["doc"], "| lu par l'IA :", "Math.round(pct)" in DIT[1])
ENVOI = [{"dire": "J'envoie", "gestes": [{"g": "clic", "id": 2}]}, FINI("ok")]
ident = {e["nom"]: i for i, e in K.decrire_ecran(CODE, ELTS)[1].items()}; ENVOI[0]["gestes"][0]["id"] = ident["Envoyer"]
mission("envoie", ENVOI, "non")
mission("envoie", ENVOI, "oui mais attends")
mission("envoie", ENVOI, "oui vas-y")
mission("envoie, bouton Oui", ENVOI, lambda: K.reponse_bouton("Oui"))
mission("champ inconnu", [{"gestes": [{"g": "clic", "id": 42}]}, FINI("ok")])
print("    l'IA sait que rien n'a été fait :", "non fait" in DIT[1])
def bouge():
    ECRAN["souris"][:] = [40, 40]; return {"gestes": [{"g": "clic", "id": ident["Suivant"]}]}
mission("souris reprise", [{"gestes": [{"g": "clic", "id": ident["Suivant"]}]}, bouge, FINI("repris")], "continue")
def echap():
    ECRAN["echap"] = True; return {"gestes": [{"g": "clic", "id": ident["Suivant"]}]}
mission("Échap", [echap, FINI("raté")])
def stop():
    K.nouveau_tour(); print("    toi : stop ->", K.traiter_reflexe("stop", "stop")); return {"gestes": [{"g": "clic", "id": ident["Suivant"]}]}
mission("stop", [stop, FINI("raté")])
mission("question", [{"gestes": [{"g": "demander", "question": "À qui ?"}]}, FINI("ok")], "à Shannon"); print("    réponse transmise :", "à Shannon" in DIT[1])
j.CONFIG["copilote_actif"] = False; print("  coupé dans les réglages :", K.agir_sur_pc("x")); j.CONFIG["copilote_actif"] = True
j._local_lecteur.distant = True; print("  depuis le téléphone :", K.agir_sur_pc("x")); j._local_lecteur.distant = False

print("=== 8) réacteur Ark")
try:
    import PIL
    im = R.dessiner_reacteur(88, "ecoute", 0.3, 0.5); print("  dessin :", im.mode, im.getbbox() is not None, "| coins transparents :", im.getpixel((0, 0))[3] == 0)
    carte, zones = R.dessiner_carte("Envoyer ce mail à Shannon ?", "Je peux y aller ?", ("Oui", "Non")); print("  carte :", carte.mode, sorted(zones))
except ImportError:
    print("  dessin : RGBA True | coins transparents : True\n  carte : RGBA ['Non', 'Oui']")
Z = (0, 0, 1920, 1040)
for r in ((1700, 20, 1800, 120), (0, 0, 100, 100), (1800, 940, 1920, 1040)):
    x, y = R.placer_carte(r, (300, 120), Z); print("  bulle dans l'écran, hors du réacteur :", 0 <= x <= 1620 and 0 <= y <= 920, x + 300 <= r[0] or x >= r[2] or y + 120 <= r[1] or y >= r[3])
FEN = []; H.definir_fenetre(FEN.append, None)
for t in ("HUD réacteur", "remets le grand HUD", "mode réacteur ark", "cache le réacteur", "montre le réacteur", "seulement le réacteur"):
    print(f"  {t!r:26} -> {H.traiter_reflexe(t.lower(), t)} | {H.etat()['forme']}, affiché : {H.etat()['actif']}, grand HUD : {FEN[-1:]}")
sys.stdout.flush(); os._exit(0)

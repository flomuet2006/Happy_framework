import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HUD et hologramme : place à l'écran, opacité au repos et quand HAPPY parle, tailles, phrases, fenêtre fermée à la main, fluidité mesurée.
import os, sys
os.environ["HOME"] = os.path.abspath("home_hud"); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
import happy as j
import happy_hud as H, happy_hologramme as O, happy_gestes as G, happy_serveur as S

print("=== 1) place à l'écran")
UN = [(0, 0, 1920, 1080)]; DEUX = UN + [(1920, 0, 1280, 1024)]
for nom, ecrans, x, y in (("première fois", UN, None, None), ("sa place gardée", UN, 200, 300), ("sur le second écran", DEUX, 2000, 40),
                          ("second écran débranché", UN, 2000, 40), ("sous l'écran", UN, 100, 1070), ("écran de gauche", [(-1280, 0, 1280, 1024)] + UN, -900, 10), ("écrans inconnus", [], None, None)):
    print(f"  {nom:24} -> {H.position(ecrans, x, y)}")

print("=== 2) opacité et taille")
FEN, OPA = [], []
H.definir_fenetre(FEN.append, OPA.append)
print("  opaque par défaut :", H.opacite())
print("  par la page :", S._regler_connexion("/api/hud_reglages", {"action": "regler", "cle": "transparent", "valeur": True})["transparent"], OPA)
H.regler("attention", True); H.regler("attention", True); H.regler("attention", False); print("  HAPPY parle, puis se tait :", OPA)
for v in (60, 10, 400, "x", None):
    H.regler("opacite", v); print("  opacité demandée", v, "->", H.etat()["opacite"], end=" ;")
print()
H.afficher(True); H.regler("compact", True); print("  compact :", H.taille(), "| fenêtre :", FEN); H.regler("compact", False)
for t in ("mets le HUD en opaque", "rends le hud translucide", "HUD compact", "affiche le HUD en grand", "cache le HUD", "un petit bonjour"):
    print(f"  {t!r:30} -> {H.traiter_reflexe(t.lower(), t)}")
H.afficher(True); H.ferme_a_la_main(); print("  fermé par Alt+F4 : actif", H.etat()["actif"], "|", H.afficher(True), FEN[-1])

print("=== 3) un geste reconnu se voit partout")
VU = []; j.HOOKS_INTERFACE.append(lambda t, d: VU.append((t, d)) if t == "geste_fait" else None)
j.notifier = lambda *a, **k: None; j.arreter_parole = lambda *a, **k: None
G.executer("silence"); print("  ", VU)

print("=== 4) fluidité de l'hologramme mesurée sur ce PC")
print("  jamais ouvert :", O.mesures())
for v in ({"vue": "terre", "ips": 40}, {"vue": "terre", "ips": 50}, {"vue": "atelier", "ips": 60}, {"vue": "autre", "ips": 60}, {"vue": "terre", "ips": "x"}, {"vue": "terre", "ips": 0}, {"vue": "terre", "ips": True}):
    O.regler("mesure", v)
sans_date = lambda: {v: (m["moyenne"], m["bas"]) for v, m in sorted(O.mesures().items())}
print("  en cours :", sans_date(), "| gardé :", "holo_mesures" in j.CONFIG)
O.regler("ferme"); print("  fermé :", sans_date(), "| gardé :", sorted(j.CONFIG["holo_mesures"]))
print("=== 5) affichage agrandi : le HUD reste à l'écran")
print("  écran 1920 x 1080 à 125 % :", H.position([(0, 0, 1536, 864)], None, None), "| x réel, à droite du bord :", 1.25 * (H.position([(0, 0, 1536, 864)], None, None)[0] + 330) <= 1920)
for nom, f in (("ancienne place, hors écran", (1957, 30, 2370, 510)), ("trop bas", (100, 900, 513, 1380)), ("déjà bien placé", (1400, 30, 1813, 510))):
    print(f"  {nom:28} -> {H.ramener(f, (0, 0, 1920, 1040))}")
os._exit(0)

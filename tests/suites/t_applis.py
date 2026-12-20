import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.0 : mini-applis à la demande. Contrôle du code généré, CSP « sandbox » à la livraison, stockage limité par appli.
import sys, os, time, json
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_applis_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
AP = j._applis
j._local = None
REP = []
j.client_ia = NS(chat=NS(completions=NS(create=lambda **k: NS(choices=[NS(message=NS(content=REP.pop(0), tool_calls=None))], usage=None))),
                 models=NS(list=lambda: NS(data=[])))
j._REMPLACEMENT["dernier_controle"] = time.time()
j.evenement_interface = lambda *a, **k: None
BON = "```html\n<!doctype html><html><head><title>Minuteur BTS</title></head><body><button>Go</button><script>let t=25*60</script></body></html>\n```"

print("=== 1) contrôle du code généré")
for nom, html in [("ok", "<!doctype html><html><body><canvas></canvas></body></html>"),
                  ("script externe", '<script src="https://cdn.example/x.js"></script>'),
                  ("police en ligne", "<style>@import url('https://fonts.example/f.css')</style>"),
                  ("adresse sans protocole", '<img src="//pirate.example/a.png">'),
                  ("fetch", "<script>fetch('/api/etat')</script>"),
                  ("websocket", "<script>new WebSocket('ws://x')</script>"),
                  ("trop gros", "<p>" + "x" * 300000 + "</p>")]:
    print(f"   {nom:22} ->", AP.verifier(html) or "accepté")

print("\n=== 2) création : 1er essai refusé, 2e accepté")
REP[:] = ["<!doctype html><html><body><script>fetch('https://x')</script></body></html>", BON]
print("  ", AP.creer_appli("un minuteur de révision"))
a = AP.liste()[0]
print("   titre lu dans la page :", a["titre"], "| fichier :", os.path.exists(AP._chemin(a["id"])))

print("\n=== 3) livraison : CSP sandbox + pont de stockage injecté")
octets, entetes = AP.page(a["id"])
csp = entetes["Content-Security-Policy"]
print("   sandbox sans allow-same-origin :", csp.startswith("sandbox allow-scripts") and "allow-same-origin" not in csp)
print("   aucun réseau :", "connect-src 'none'" in csp and "default-src 'none'" in csp, "| pont présent :", b"window.jarvis=" in octets)
for mauvais in ("../../etc/passwd", "abc", "1a2b3c/../x"):
    try:
        AP.page(mauvais); print("   FAUX :", mauvais)
    except (ValueError, OSError):
        print(f"   identifiant « {mauvais} » refusé")

print("\n=== 4) stockage par appli, limité")
print("  ", AP.stocker(a["id"], "notes", [{"m": "SQL", "n": 9}]), AP.regler("lire", {"id": a["id"], "cle": "notes"})["valeur"])
print("   trop gros :", AP.stocker(a["id"], "gros", "x" * 250000)["message"])
print("   appli inconnue :", AP.stocker("abcdef1234", "x", 1)["message"])

print("\n=== 5) modifier, revenir, supprimer")
REP[:] = [BON.replace("Minuteur BTS", "Minuteur BTS v2")]
print("  ", AP.modifier_appli("ajoute un bouton pause", "minuteur"))
print("   titre :", AP.liste()[0]["titre"], "|", AP.revenir(a["id"])["message"][:30], "| titre du fichier :", "v2" not in open(AP._chemin(a["id"])).read())
print("  ", AP.supprimer(a["id"])["message"], "| données effacées :", not os.path.exists(AP._chemin(a["id"], ".donnees.json")))
print("   outils de l'IA :", sorted(n for n in ("creer_appli", "modifier_appli") if n in j.OUTILS_DISPONIBLES), "| dans les plans (écriture) :", "creer_appli" in j._agent.ECRITURE)

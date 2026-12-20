# Rapports adaptatifs : pages marchandes FICTIVES, IA et recherche simulées (aucun réseau).
import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
import io, json, os, sys, time, urllib.request
from email.message import Message
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_rapports_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, RACINE)
import happy as j, happy_recherche as r, happy_rapports as rp
j._prononcer = lambda a: None; j.sortie_callback = lambda m: None
mi = j._missions

# --- A : comprendre la demande
for o in ["Compare des PC gamer à 1500 €", "Trouve-moi un PC gamer pour 1200 euros", "Compare des logiciels de montage vidéo",
          "Quel logiciel pour mon PC gamer ?", "Compare des PC portables gamer à 1000 €", "Prépare un dossier sur l'isolation"]:
    print("A", rp.type_mission(o), "|", o)

# --- B : lecture d'une fiche (données produit, prix dans un <form>, catégorie)
def page(nom, prix, extra=""):
    ld = {"@type": "Product", "name": nom, "offers": {"@type": "Offer", "price": str(prix), "priceCurrency": "EUR",
                                                      "itemCondition": "https://schema.org/NewCondition"}}
    return (f'<html><head><title>{nom}</title><script type="application/ld+json">{json.dumps(ld)}</script></head><body>'
            + "<div>Menu</div>" * 900 + f"<form><h1>{nom}</h1><p>{extra}</p></form></body></html>")
PAGES = {"https://www.ldlc.com/pc-a": page("PC Alpha", 1399.95, "Windows 11. Socket AM5. Livraison 19,90 €"),
         "https://www.materiel.net/pc-b": page("PC Beta", 1299, "Livraison offerte"),
         "https://www.topachat.com/pc-c": "<html><head><title>PC Gamma</title></head><body><form>1 449,00 €</form></body></html>"}
CATS = [c for c, _ in rp.CATEGORIES]
for i, c in enumerate(CATS):
    PAGES[f"https://www.ldlc.com/{c}"] = page("Piece " + c, 100 + i, "AM5 DDR5 ATX 750 W 650 W 300 mm 360 mm 155 mm 170 mm")
class Rep(io.BytesIO):
    headers = Message(); headers["Content-Type"] = "text/html; charset=utf-8"
    def __enter__(s): return s
    def __exit__(s, *a): return False
class Ouvreur:
    def open(s, req, timeout=None): return Rep(PAGES[req.full_url].encode())
urllib.request.build_opener = lambda *a: Ouvreur(); r._adresse_publique = lambda h: True
lu = r.lire_page("https://www.ldlc.com/pc-a")
print("B prix en tête :", lu.split("\n")[1])
print("B form lu :", "Menu" in lu, "| sous 2400 car. :", lu.find("1399.95") < 2400)
print("B form sans données :", "Extrait : 1 449,00 €" in r.lire_page("https://www.topachat.com/pc-c"))

# --- C : mission PC complète
specs = {"processeur": {"socket": "AM5"}, "carte_mere": {"socket": "AM5", "ram": "DDR5", "format": "ATX"},
         "memoire": {"ram": "DDR5"}, "carte_graphique": {"watts_recommandes": 650, "longueur_mm": 300},
         "alimentation": {"watts": 750}, "boitier": {"formats": ["ATX"], "longueur_max_mm": 360, "hauteur_max_mm": 170},
         "refroidissement": {"sockets": "AM5", "hauteur_mm": 155}}
def pc(nom, url, prix, frais=None):
    return {"nom": nom, "boutique": url.split(".")[1], "url": url, "prix": prix, "livraison": frais, "windows": "oui",
            "processeur": "CPU", "carte_graphique": "GPU", "memoire": "32 Go", "stockage": "1 To"}
donnees = {"pcs": [pc("PC Alpha", "https://www.ldlc.com/pc-a", 999, 19.9), pc("PC Beta", "https://www.materiel.net/pc-b", 1299, 0),
                   pc("PC Inventé", "https://www.fnac.com/jamais-ouvert", 1111)],
           "recommande": 0, "pourquoi": "Bon équilibre, à seulement 999 €.",
           "pieces": [{"categorie": c, "nom": "Piece " + c, "boutique": "LDLC", "url": f"https://www.ldlc.com/{c}",
                       "prix": 100 + i, "specs": specs.get(c, {})} for i, c in enumerate(CATS)]}
urls = [u for u in PAGES]
def tc(i, nom, args): return NS(id=f"c{i}", function=NS(name=nom, arguments=json.dumps(args)))
def rep(content="", calls=None): return NS(choices=[NS(message=NS(content=content, tool_calls=calls), finish_reason="stop")])
def lancer(objectif, script):
    appels = []
    def service(f, messages, **kw):
        appels.append(kw); return script.pop(0)
    j._passerelle.utilisables = lambda: ["cohere"]; j._passerelle.completion_service = service
    mi._recherche_gratuite_disponible = lambda: True
    j.OUTILS_DISPONIBLES["rechercher_web"] = lambda requete, nombre=5: "1. https://www.ldlc.com/pc-a — extrait : 500 €"
    n = mi._compteur + 1
    mi.lancer_mission(objectif)
    for _ in range(200):
        d = mi.detail(n)
        if d.get("etat") != "en_cours": break
        time.sleep(0.1)
    return d, appels
d, appels = lancer("Compare des PC gamer à 1500 €", [
    rep(calls=[tc(1, "rechercher_web", {"requete": "pc gamer"})]),
    rep(calls=[tc(10 + i, "lire_page", {"url": u}) for i, u in enumerate(urls)]),
    rep("fini"), rep("```json\n" + json.dumps(donnees) + "\n```")])
t = d["rapport"]
assert "Aucune offre confirmée" in t and "Aucun classement ni recommandation" in t
print("C état :", d["etat"], d["erreur"], "| pages lues :", sum(u in d["sources"] for u in urls))
print("C réponse réservée au rapport :", appels[-1]["max_tokens"])
print(t)
# --- D : JSON illisible deux fois -> repli sans recommandation
d, _ = lancer("Trouve-moi un PC gamer à 1500 euros", [
    rep(calls=[tc(1, "rechercher_web", {"requete": "pc"}), tc(2, "lire_page", {"url": urls[0]})]),
    rep("fini"), rep("pas du JSON"), rep("toujours pas")])
print("D", d["etat"], "|", d["resume"][:40], "|", "1 399,95 €" in d["rapport"])
# --- E : achat hors PC : le rapport reste entier, les montants non lus sont masqués
d, _ = lancer("Compare le prix de deux logiciels de montage", [
    rep(calls=[tc(1, "rechercher_web", {"requete": "montage"}), tc(2, "lire_page", {"url": urls[1]})]),
    rep("RÉSUMÉ : Logiciel A conseillé.\n\n## Fonctions\nExport 4K.\n\n| Offre | Prix |\n|---|---|\n"
        "| A https://www.materiel.net/pc-b | 1 299 € |\n| B https://exemple.fr/b | 59 € |\n\n## Sources\n- https://www.materiel.net/pc-b " + "x" * 80)])
print("E", d["etat"], "| gardé :", "Export 4K" in d["rapport"], "1 299 €" in d["rapport"],
      "| masqué :", "| prix non vérifié |" in d["rapport"], "| composants PC :", "Carte mère" in d["rapport"])

import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.11 : Docteur PC et pilotes. Windows et Windows Update SIMULÉS : aucune commande système lancée.
import sys, os, time, json, datetime
os.environ["HOME"] = os.path.abspath("home_pilotes_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_docteur as DR

GO = DR.GO
INSTANCE = "PCI\\VEN_10EC&DEV_C822&SUBSYS_85F7103C&REV_00\\4&1A2B3C4D&0&00E4"
MESURE = {"t": time.time(), "windows": True, "disques": [{"lettre": "C", "libre": 200 * GO, "total": 476 * GO}],
          "memoire": {"totale": 16 * GO, "libre": 8 * GO}, "pc": {"fabricant": "HP", "modele": "HP Pavilion Gaming Laptop 15-dk2xxx"},
          "cartes": [{"nom": "Wi-Fi", "description": "Realtek RTL8822CE 802.11ac PCIe Adapter", "vitesse": "433.3 Mbps", "media": "Native 802.11",
                      "pilote_date": "2021-03-04", "pilote_version": "2024.0.10.137", "instance": INSTANCE, "economie": "False", "dns": []}]}
DR.WINDOWS = True
DR.mesurer = lambda: dict(MESURE, t=time.time())
REPONSE = {"v": json.dumps({"ok": True, "pilotes": [
    {"titre": "Realtek Semiconductor Corp. - Net - 2024.10.231.0", "id": "3f2504e0-4f89-11d3-9a0c-0305e82c3301", "classe": "Net",
     "fabricant": "Realtek Semiconductor Corp.", "modele": "Realtek 8822CE Wireless LAN 802.11ac PCI-E NIC", "date": "2024-06-12"},
    {"titre": "Intel - Bluetooth - 22.250.1.2", "id": "7d1f1e2a-0b3c-4d5e-8f90-a1b2c3d4e5f6", "classe": "Bluetooth",
     "fabricant": "Intel", "modele": "Intel Wireless Bluetooth", "date": "2024-05-02"},
    {"titre": "piège", "id": "x'; Remove-Item C:\\ -Recurse; '", "classe": "Net", "modele": "piège"}]})}
SCRIPTS = []
DR._powershell = lambda script, timeout=120: SCRIPTS.append(script) or REPONSE["v"]
MAINTENANT = datetime.datetime(2026, 11, 21, 15, 0)

print("=== 1) l'analyse voit le vieux pilote et propose de le redémarrer (non coché)")
DR.analyser_maintenant()
a = DR._etat["analyse"]
print("  ", [k["texte"][:70] for k in a["categories"]["reseau"]["constats"] if "Pilote" in k["texte"]])
r = next(x for x in a["categories"]["reseau"]["recos"] if x["id"].startswith("pilote_redemarrer:"))
print("   ", r["titre"], "| admin :", r["admin"], "| coché :", r["coche"])
print("   avant la recherche :", a["categories"]["pilotes"]["constats"][0]["texte"][:60])

print("\n=== 2) recherche chez Windows Update (sans droits admin), le pilote réseau est coché, l'identifiant piégé est écarté")
print("  ", DR.chercher_pilotes())
print("   la recherche n'installe rien :", not any("Install()" in x for x in SCRIPTS) and any("Search(" in x for x in SCRIPTS))
P = DR._etat["analyse"]["categories"]["pilotes"]
for x in P["recos"]:
    print(f"   - {x['titre'][:70]} | coché : {x['coche']} | admin : {x['admin']} | risque : {x['risque']}")
print("   page du fabricant :", [k["texte"][:60] for k in P["constats"] if k.get("page")])

print("\n=== 3) commandes admin : écrites à l'avance, seul un GUID vérifié y entre")
wu = next(x for x in P["recos"] if "Realtek" in x["titre"])
cmd = DR.commandes_admin(wu, {})[0]
print("   GUID dans la commande :", "UpdateID='3f2504e0-4f89-11d3-9a0c-0305e82c3301'" in cmd, "| installe :", "Install()" in cmd)
for nom, rec in (("GUID piégé", {"id": "pilote_wu:x", "maj": "x'); Remove-Item C:\\ ; ('"}),
                 ("carte piégée", {"id": "pilote_redemarrer:Wi-Fi", "instance": "PCI\\x'; Stop-Computer; '"})):
    try:
        DR.commandes_admin(rec, {}); print(f"   {nom} -> accepté ?!")
    except ValueError as e:
        print(f"   {nom} -> refusé ({e})")
print("   redémarrage du pilote :", DR.commandes_admin(r, {})[0][:60])

print("\n=== 4) le script admin : point de restauration AVANT le pilote")
sc = DR.script_admin([(wu["id"], cmd)], "journal.json", restauration=True)
print("   restauration puis pilote :", sc.index("Checkpoint-Computer") < sc.index("UpdateID="))

print("\n=== 5) Windows Update en panne : message honnête")
REPONSE["v"] = "pas du json"
print("  ", DR.chercher_pilotes())
print("  ", DR._etat["analyse"]["categories"]["pilotes"]["constats"][0]["texte"])

print("\n=== 6) page officielle du fabricant (ouverte, rien n'est téléchargé)")
OUVERT = []
import webbrowser
webbrowser.open = lambda u: OUVERT.append(u)
print("  ", DR.regler("page_fabricant"), OUVERT)
for fab in ("Dell Inc.", "LENOVO", "ASUSTeK COMPUTER INC.", "Micro-Star International Co., Ltd.", "Maison du PC"):
    print(f"   {fab!r:38} ->", (DR.page_fabricant({"pc": {"fabricant": fab}}) or ("aucune page connue",))[0])

print("\n=== 7) à la voix : « mets à jour mes pilotes » -> recherche, proposition, « oui » installe")
REPONSE["v"] = json.dumps({"ok": True, "pilotes": [{"titre": "Realtek - Net", "id": "3f2504e0-4f89-11d3-9a0c-0305e82c3301", "classe": "Net",
                                                   "modele": "Realtek 8822CE Wireless LAN"}]})
ANNONCES, APPLIQUES = [], []
DR._annoncer = lambda r: ANNONCES.append(r["message"])
DR.appliquer = lambda ids: APPLIQUES.append(ids) or {"ok": True, "message": "fait"}
for phrase in ("mon pilote réseau n'est plus à jour", "cherche un pilote plus récent pour ma carte wifi", "quel temps fait-il ?"):
    print(f"   compris : {phrase!r:52} ->", bool(DR._RE_PILOTES.search(phrase)))
print("   « Happy, mets à jour mes pilotes » ->", DR.traiter_reflexe("happy, mets à jour mes pilotes", "Happy, mets à jour mes pilotes")[:70])
for _ in range(600):
    if ANNONCES and DR._etat.get("attente"):
        break
    time.sleep(0.05)
print("   annonce :", ANNONCES[-1][:150] if ANNONCES else "?")
DR.nouveau_tour()
print("   « oui » ->", DR.traiter_reflexe("oui", "oui"))
for _ in range(600):
    if APPLIQUES:
        break
    time.sleep(0.05)
print("   installé :", APPLIQUES)

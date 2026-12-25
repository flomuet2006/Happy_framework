import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Modèles 3D : la forge (plan → modèle fermé et bien tourné), la recherche dans le catalogue, l'installation contrôlée, la création,
# la modification, l'impression 3D et les phrases dites à la voix. Sans réseau : les téléchargements et l'IA sont joués.
import json, os, shutil, sys, time, types
os.environ["HOME"] = os.path.abspath("home_3d"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
if not os.path.isfile(os.path.join(RACINE, "web", "modeles", "catalogue3d.npz")):
    print("le catalogue 3D n'est que dans l'installeur (fichier trop lourd pour GitHub)")
    sys.exit(77)
sys.path.insert(0, RACINE)
import numpy as np
import happy as j
import happy_applis as A
import happy_forge as F
import happy_hologramme as H
import happy_modeles3d as M
import happy_registre as R


def refus(f, *a):
    try:
        f(*a)
        return "accepté"
    except (ValueError, LookupError) as e:
        return str(e)


print("=== 1) la forge : chaque forme est fermée, tournée vers l'extérieur")
MESURES = {"revolution": {"profil": [[0, 0], [1, 0], [.8, 1], [0, 1.5]]}, "extrusion": {"contour": [[0, 0], [2, 0], [2, 1], [1, .4], [0, 1]]}, "tuyau": {"points": [[0, 0, 0], [0, 1, 0], [1, 2, 0]]}}
for forme in F.FORMES:
    o = F.fabriquer({"pieces": [{"forme": forme, **MESURES.get(forme, {})}]})[0]
    s, t = o["sommets"], o["triangles"]
    a, b, c = (s[t[:, k]] for k in range(3))
    aretes = {}
    for x, y in np.round(np.concatenate([np.stack(p, 1) for p in ((a, b), (b, c), (c, a))]), 5) + 0.0:
        aretes[tuple(x), tuple(y)] = aretes.get((tuple(x), tuple(y)), 0) + 1
    print(f"{forme} : fermée", all(aretes.get((y, x), 0) == n for (x, y), n in aretes.items()), "| volume positif", float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) > 0,
          "| lumière du bon côté", bool((np.einsum("ij,ij->i", np.cross(b - a, c - a), o["normales"][t[:, 0]]) > 0).all()))
objets = F.fabriquer(F.EXEMPLE); glb = F.en_glb(objets, "Lampe"); tri = F.triangles_glb(glb); stl = F.en_stl(tri, 150)
v = np.frombuffer(stl[84:], np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))["v"]
print("l'exemple :", len(objets), "pièces | relu sans perte :", len(tri) == sum(len(o["triangles"]) for o in objets), "| STL : posé sur le plateau", abs(float(v[..., 2].min())) < 1e-3, "| 15 cm", round(float((v.max((0, 1)) - v.min((0, 1))).max())))
print("miroir :", [round(float(o["sommets"][:, 0].mean()), 2) for o in F.fabriquer({"pieces": [{"forme": "boite", "position": [2, 0, 0], "miroir": "x"}]})])
print("toutes les erreurs d'un coup :", refus(F.fabriquer, {"pieces": [{"forme": "cube"}, {"forme": "boite", "taille": [1]}, {"forme": "sphere", "rayon": -1}]}))
print("trop lourd :", refus(F.fabriquer, {"pieces": [{"forme": "sphere", "repeter": {"nombre": 60}}] * 5}))

print("\n=== 2) un fichier abîmé ou dépendant n'est jamais gardé")
print([refus(F.ouvrir_glb, b) for b in (b"<html>", glb[:-10], F.en_glb(objets).replace(b'"asset":{"version":"2.0","generator":"HAPPY"}', b'"extensionsRequired":["KHR_draco"],"a":{} '))])

print("\n=== 3) chercher en français")
sans_ia = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("hors ligne"))
j.creer_completion = sans_ia
for q in ("un dragon", "casque de chevalier", "la tour Eiffel", "crâne humain", "Millennium Falcon", "sabre laser", "zzzqx"):
    print(f"{q} :", [x["nom"] for x in M.chercher(q, 3)])
r = M.chercher("casque de chevalier", 1)[0]
print("de quoi citer l'auteur :", r["auteur"], "|", r["licence"], "|", r["lien"].startswith("https://sketchfab.com/3d-models/"), "| tout est libre :", len(M._catalogue()["licence"]) > 250_000 and set(M._catalogue()["licence"].tolist()) == {0, 1, 2})
r = M.chercher("yellow robotic spider with claws", 5); print("trouvé par son apparence, sans que le nom le dise :", [x["nom"] for x in r if not set(M._mots(x["nom"]).split()) & {"yellow", "spider", "claws"}][:3])
reponse = types.SimpleNamespace(choices=[types.SimpleNamespace(message=types.SimpleNamespace(content="<think>x</think>War Machine; arc reactor; Hulkbuster; "))])
j.creer_completion = lambda *a, **k: (reponse, "essai") if "ce qui va avec" in str(a) else sans_ia()
print("les idées de l'IA :", M.idees("Iron Man"), [x["nom"] for x in M.chercher("Iron Man", 9, M.idees("Iron Man"))]); j.creer_completion = sans_ia
print("une adresse inventée :", refus(M.apercu, "../../x"), "|", refus(M._ligne, "0" * 32))

print("\n=== 4) installer")
dire = lambda t: M.traiter_reflexe(t.lower(), t)
ADRESSES, FICHIERS = [], [b"pas un modele", glb, glb]


def telecharger(url, maxi, delai=60, suivi=None):
    ADRESSES.append(url)
    return FICHIERS.pop(0)


def fini():
    fin = time.time() + 20
    while M._travail["en_cours"] and time.time() < fin:
        time.sleep(.02)
    return M._travail["dernier"]["message"]


M._telecharger = telecharger
EVT = []
j.HOOKS_INTERFACE.append(lambda t, d: EVT.append((t, d)) if t in ("modele3d", "holo_cmd") else None)
print(dire("Happy, trouve-moi un modèle 3D de dragon")); fini()
print("le premier était abîmé, le suivant est installé :", len(ADRESSES) == 2, "|", all(u.startswith("https://huggingface.co/datasets/allenai/objaverse/") for u in ADRESSES), "|", [m["nom"] for m in M.collection() if m["type"] == "internet"])
avant = M.trouver("dragon")["fichier"]; print(dire("pas celui-là, un autre")); fini()
print("il prend la place du premier :", len([m for m in M.collection() if m["type"] == "internet"]), "| la page a suivi :", any(d.get("fini") and d["ok"] for t, d in EVT if t == "modele3d"))

print("\n=== 5) créer, modifier, imprimer")
RECUS = []


def ia(messages, sortie, patient=False):
    RECUS.append(messages)
    if len(RECUS) == 1:
        return '<think>hum</think>{"pieces": [{"nom": "Socle", "forme": "cube"}]}', "essai"
    plan = json.loads(json.dumps(F.EXEMPLE))
    if "Modifie-le" in messages[1]["content"]:
        plan["pieces"].append({"nom": "Aile", "forme": "boite", "miroir": "x", "position": [1, 1, 0]})
    return "Voici :\n```json\n" + json.dumps(plan) + "\n```", "essai"


A._repondre = ia
print(dire("Tu peux me créer une lampe de bureau en 3D ?"), "->", fini())
print("le plan refusé est renvoyé avec ses erreurs :", "« forme » inconnue" in RECUS[1][-1]["content"])
print(dire("ajoute deux ailes à ma lampe"), "->", fini(), "| le même fichier :", [m["fichier"] for m in M.collection() if m["type"] == "creation"])
M._travail["en_cours"] = {"quoi": "une fusée"}; print("un travail à la fois :", M.creer("un robot")["message"]); M._travail["en_cours"] = None
import happy_os
happy_os.ouvrir = lambda c: None
print(dire("exporte ma lampe en STL de 15 cm"), os.path.isfile(os.path.join(H.dossier_modeles(), "Impression 3D", "Lampe de bureau.stl")))
print("un fichier hors du dossier :", M.supprimer("../../config.json"), "|", refus(M.exporter_stl, "mark2"))
print("sans clé NVIDIA :", M.creer("un chat", "sculpture")["message"])
M.garder_vignette("Lampe de bureau.glb", "data:image/webp;base64,PHN2Zz4="); print("une fausse vignette est refusée :", M.trouver("lampe")["vignette"] == 0)
print(M.regler("3d_supprimer", {"nom": "Lampe de bureau.glb"})["message"], M.trouver("lampe"))

print("\n=== 6) à la voix")
LANCES = []
M.trouver_et_installer = lambda q: LANCES.append(("chercher", q)) or {"ok": True, "message": ""}
M.creer = lambda q, m="auto": LANCES.append(("créer", q)) or {"ok": True, "message": ""}
H.definir_fenetre(lambda oui: LANCES.append(("fenêtre", oui)))
for p in ("télécharge un hologramme de la tour Eiffel", "cherche une voiture de course en 3D", "crée une fusée à quatre ailerons en 3D", "modélise un château fort", "montre ma collection",
          "affiche le modèle drone", "montre-moi un requin en 3D", "affiche l'hologramme", "affiche l'hologramme de la terre", "ajoute du lait à la liste de courses", "crée une appli de notes en 3D",
          "suivant", "un autre café", "dessine-moi un logo", "mets de la musique", "ouvre le dossier"):
    LANCES.clear(); print(f"« {p} » :", dire(p), LANCES)
print("la page s'ouvrira sur :", H.etat()["ouverture"]); H._etat["ouverture"] = None
H.regler("vivant", {}); H.regler("pret"); H.regler("affiche", {"objet": "", "presentoir": True}); EVT.clear()
print("au présentoir :", [dire(p) for p in ("suivant", "précédent", "ouvre-le")], [(d["action"], d.get("sens")) for t, d in EVT if t == "holo_cmd"])
H.regler("ferme"); print("présentoir fermé, « suivant » repart vers la musique :", dire("suivant"))

print("\n=== 7) tout sur un sujet")
M._suite["t"] = 0; H.regler("ferme"); LANCES.clear(); H._etat["ouverture"] = None; ADRESSES.clear(); M._telecharger = lambda url, maxi, delai=60, suivi=None: ADRESSES.append(url) or glb
print(dire("Sors-moi tout ce que tu as sur Iron Man")); print("  ouvre :", H.etat()["ouverture"], "|", fini())
sujet = M.sur_le_sujet("ironman"); print("  réunis :", len(sujet), "| aucun nom en double :", len({m["nom"].lower() for m in sujet}) == len(sujet), "| auteurs cités :", all(m["auteur"] and m["licence"] for m in sujet if m["type"] == "internet"))
print(dire("sors tout ce que tu as sur Iron Man")); H.regler("vivant", {}); H.regler("pret"); H.regler("affiche", {"objet": "", "presentoir": True}); EVT.clear()
fini(); print(dire("montre-moi tous tes modèles sur Iron Man")); EVT.clear(); print("puis « trouve-en d'autres » :", dire("trouve-en d'autres")); print(" ", fini(), "| sans jamais reprendre le même :", len(set(ADRESSES)) == len(ADRESSES))
print("  ils arrivent un par un :", [len(d["fichiers"]) for t, d in EVT if t == "holo_cmd" and d.get("action") == "ajouter"])
H.regler("ferme"); print("sans rien d'avance :", dire("sors-moi tous tes hologrammes de Star Wars")); print(" ", fini())
M._telecharger = lambda *a, **k: (_ for _ in ()).throw(OSError()); print("sans Internet :", dire("montre tout ce que tu as sur Iron Man en 3D")[:40], "|", M.tout_sur("Batman")); print(" ", fini())
print("un cours n'est pas un hologramme :", [dire(p) for p in ("sors-moi tout ce que tu as sur l'ADN", "donne-moi tout ce que tu as sur Napoléon", "montre tout ce que tu as sur ma liste de courses")])
print("\n=== 8) Sketchfab en direct")
import io, urllib.error
CLE, APPELS, REFUS = "a1" * 16, [], {}


def modele(n, nom, licence="CC Attribution", **d):
    return {"uid": f"{n:032x}", "name": nom, "license": {"label": licence}, "user": {"displayName": "Zoé"}, "faceCount": 5000, "likeCount": 9, "isDownloadable": True,
            "thumbnails": {"images": [{"url": f"https://media.sketchfab.com/{n}.jpeg", "width": 400}]}, **d}


def faux_sketchfab(chemin, delai=12, cle="", **q):
    APPELS.append((chemin, q.get("q", "")))
    code = 401 if (cle or j.CONFIG["sketchfab_cle"]) != CLE else REFUS.get(chemin.split("/")[-1])
    if code:
        raise urllib.error.HTTPError("https://api.sketchfab.com", code, "", {}, io.BytesIO())
    if chemin == "search":
        return {"results": [modele(1, "Iron Man 2026"), modele(2, "Iron Man payant", "Editorial"), modele(3, "Iron Man perso", "CC Attribution-NonCommercial"), modele(4, "Iron Man enorme", archives={"glb": {"size": 90_000_000}}),
                            modele(5, "Iron Man libre", "CC0 Public Domain"), modele(6, "Iron Man adulte", isAgeRestricted=True)]} if q["q"] == "iron man" else {"results": []}
    return {"glb": {"url": "https://exemple.invalid/" + chemin.split("/")[1], "expires": 300}} if chemin.endswith("download") else {"username": "zoe"}


M._sketchfab = faux_sketchfab; M._telecharger = lambda url, maxi, delai=60, suivi=None: ADRESSES.append(url) or glb
M.chercher("Iron Man"); print("sans clé, rien n'est demandé :", APPELS)
print([M.regler("3d_sketchfab", {"cle": c})["message"] for c in ("abc", "b" * 32, f" {CLE} ")], "|", M.etat()["sketchfab"], "| clé jamais en clair dans config.json :", CLE not in open(os.path.join(j.DOSSIER_DONNEES, "config.json"), encoding="utf-8").read())
r = M.chercher("Iron Man", 12); print("mêlés au catalogue :", [x["nom"] for x in r][:4], "| les autres licences sont écartées :", sorted(x["nom"] for x in r if x.get("direct")))
M.apercu(f"{1:032x}"); print("la photo :", ADRESSES[-1])
M.regler("3d_installer", {"id": f"{1:032x}"}); print(fini(), ADRESSES[-1][:24], M.trouver("Iron Man 2026")["lien"])
REFUS["download"] = 429; M.regler("3d_installer", {"id": f"{5:032x}"}); print(fini()); n = len(APPELS); M.regler("3d_installer", {"id": f"{5:032x}"}); fini(); print("il n'insiste pas :", len(APPELS) == n)
REFUS["search"] = 500; M._direct_requetes.clear(); print("en panne, le catalogue répond quand même :", len(M.chercher("Iron Man", 12)))
print(M.regler("3d_sketchfab", {"cle": ""})["message"], M.etat()["sketchfab"])
print("déclaré :", R.declaration("modele_3d"), "| avant l'hologramme :", j.MODULES.index(M) < j.MODULES.index(H))

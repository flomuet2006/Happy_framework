"""Construit web/modeles/catalogue3d.npz : les modèles 3D libres que HAPPY sait chercher et installer sans compte.

Sources : Objaverse 1.0 (Allen Institute for AI, base sous licence ODC-By 1.0), des modèles publiés sur Sketchfab par leurs auteurs
sous licence Creative Commons, et Cap3D (Tiange Luo et al., ODC-By 1.0), une phrase qui dit à quoi ressemble chaque modèle : c'est
elle qui fait trouver un modèle mal nommé. On garde CC BY, CC BY-SA et CC0 (pas les licences « usage non commercial »), sans contenu
réservé aux adultes, assez légers pour un PC portable, et que quelqu'un a déjà aimés ou regardés.
À relancer seulement pour refaire le catalogue : télécharge environ 900 Mo.   python catalogue_3d.py <dossier de travail> <sortie>
"""
import base64
import concurrent.futures
import csv
import gzip
import io
import json
import os
import re
import sys
import unicodedata
import urllib.request
import zipfile

import numpy as np

BASE = "https://huggingface.co/datasets/allenai/objaverse/resolve/main/"
CAP3D = "https://huggingface.co/datasets/tiange/Cap3D/resolve/main/Cap3D_automated_Objaverse_full.csv"
LICENCES = ["by", "by-sa", "cc0"]
CATEGORIES = ["architecture", "characters-creatures", "cultural-heritage-history", "furniture-home", "art-abstract", "science-technology",
              "weapons-military", "electronics-gadgets", "nature-plants", "animals-pets", "cars-vehicles", "places-travel", "people",
              "food-drink", "fashion-style", "sports-fitness", "music", "news-politics"]
ADULTES = re.compile(r"nsfw|nude|naked|sexy|hentai|erotic|porn|lingerie|boobs?|bikini|thicc|genital|penis|vagina|fetish|bdsm|gore\b|nazi|swastika|hitler", re.I)


def lire(dossier, nom):
    chemin = os.path.join(dossier, nom.replace("/", "_"))
    if not os.path.exists(chemin):
        urllib.request.urlretrieve(BASE + nom, chemin + ".part")
        os.replace(chemin + ".part", chemin)
    with gzip.open(chemin) as f:
        return json.load(f)


def court(hexa):
    return base64.urlsafe_b64encode(bytes.fromhex(hexa)).decode().rstrip("=")


def vignette(v):
    """Les deux identifiants d'une image d'environ 256 à 720 px de large : l'adresse complète se refait avec l'uid du modèle."""
    for i in sorted((v.get("thumbnails") or {}).get("images") or [], key=lambda i: abs(i["width"] - 400)):
        m = re.fullmatch(r"https://media\.sketchfab\.com/models/([0-9a-f]{32})/thumbnails/([0-9a-f]{32})/([0-9a-f]{32})\.(jpeg|png)", i["url"])
        if m and m.group(1) == v["uid"]:
            return court(m.group(2) + m.group(3)) + ("" if m.group(4) == "jpeg" else "!")
    return ""


def mots(t):
    """La même lecture que happy_modeles3d._mots : minuscules, sans accents, des mots séparés par une espace."""
    t = unicodedata.normalize("NFD", str(t or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn").replace("œ", "oe").replace("æ", "ae")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


VIDES = set("a an the of and with on in its it is at to by for from or two three one single model 3d object featuring features feature various several multiple "
            "small large low poly colored color design shape shaped style surface appears resembling has have attached including set".split())


def garder(v, etiquette, phrase):
    a = (v.get("archives") or {}).get("glb") or {}
    aime, vues = v.get("likeCount") or 0, v.get("viewCount") or 0
    if not re.fullmatch(r"[0-9a-f]{32}", v["uid"]):              # quelques très vieux modèles ont un autre identifiant
        return None
    if v.get("license") not in LICENCES or v.get("isAgeRestricted") or not (a.get("size") and 60 <= (v.get("faceCount") or 0) <= 300_000 and a["size"] < 30_000_000):
        return None
    if not (aime or etiquette or vues >= 100):
        return None
    nom = re.sub(r"\s+", " ", v["name"]).strip()[:70]
    tags = " ".join(dict.fromkeys(t["slug"].replace("_", "-")[:24] for t in v.get("tags") or []))[:110]
    if not re.search(r"[A-Za-z]{2}", nom) or ADULTES.search(nom + " " + tags + " " + phrase):
        return None
    cat = next((CATEGORIES.index(c["name"]) for c in v.get("categories") or [] if c["name"] in CATEGORIES), -1)
    n, e, m = mots(nom), mots(etiquette), mots(tags)
    deja = set(f"{n} {e} {m}".split()) | VIDES
    p = " ".join(x for x in dict.fromkeys(mots(phrase).split()) if x not in deja)[:120]
    return {"nom": nom, "auteur": re.sub(r"\s+", " ", v["user"]["displayName"] or v["user"]["username"])[:40], "texte": f" {n} | {e} | {m} | {p} ", "categorie": cat,
            "licence": LICENCES.index(v["license"]), "faces": v["faceCount"], "ko": a["size"] // 1024, "aime": aime, "uid": v["uid"],
            "vignette": vignette(v) if aime >= 10 else ""}


def un_lot(args):
    dossier, n, chemins, etiquettes, phrases = args
    sortie = []
    for uid, v in lire(dossier, f"metadata/000-{n:03d}.json.gz").items():
        ligne = garder(v, etiquettes.get(uid, ""), phrases.get(uid, "")) if uid in chemins else None
        if ligne:
            ligne["lot"] = int(chemins[uid].split("/")[1].split("-")[1])
            sortie.append(ligne)
    return sortie


def main(dossier, sortie):
    os.makedirs(dossier, exist_ok=True)
    chemins = lire(dossier, "object-paths.json.gz")
    etiquettes = {u: k for k, l in lire(dossier, "lvis-annotations.json.gz").items() for u in l}
    if not os.path.exists(os.path.join(dossier, "cap3d.csv")):
        urllib.request.urlretrieve(CAP3D, os.path.join(dossier, "cap3d.csv"))
    with open(os.path.join(dossier, "cap3d.csv"), encoding="utf-8", newline="") as f:
        phrases = {l[0]: l[1] for l in csv.reader(f) if len(l) == 2 and l[0] in chemins}
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        lignes = [l for lot in ex.map(un_lot, ((dossier, n, chemins, etiquettes, phrases) for n in range(160))) for l in lot]
    lignes.sort(key=lambda l: (-l["aime"], l["uid"]))
    vus, uniques = set(), []
    for l in lignes:                                             # le même modèle republié par le même auteur : une seule fois
        cle = (l["nom"].lower(), l["auteur"], l["faces"])
        if cle not in vus:
            vus.add(cle)
            uniques.append(l)
    lignes = uniques
    octets = lambda c, sep: np.frombuffer(sep.join(l[c].replace(sep, " ") for l in lignes).encode(), np.uint8)
    tables = {"texte": octets("texte", "\n"), "nom": octets("nom", "\n"), "auteur": octets("auteur", "\n"), "vignette": octets("vignette", "\n"),
              "uid": np.frombuffer(bytes.fromhex("".join(l["uid"] for l in lignes)), np.uint8).reshape(-1, 16)}
    for c, genre in (("categorie", np.int8), ("licence", np.int8), ("faces", np.int32), ("ko", np.int32), ("aime", np.int32), ("lot", np.uint8)):
        tables[c] = np.array([l[c] for l in lignes], genre)
    with zipfile.ZipFile(sortie, "w", zipfile.ZIP_LZMA) as z:
        for nom, t in tables.items():
            b = io.BytesIO()
            np.save(b, t, allow_pickle=False)
            z.writestr(zipfile.ZipInfo(nom + ".npy", (2026, 1, 1, 0, 0, 0)), b.getvalue(), zipfile.ZIP_LZMA)
            print(nom, z.getinfo(nom + ".npy").compress_size // 1024, "Ko")
    print(len(lignes), "modèles,", os.path.getsize(sortie) // 1024, "Ko")


if __name__ == "__main__":
    main(*sys.argv[1:3])

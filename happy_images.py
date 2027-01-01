"""
H.A.P.P.Y. -- GÉNÉRATION D'IMAGES
===================================
« Dessine-moi un logo pour mon projet BTS », « génère une image d'un chat astronaute » :
    * à la voix ou dans la console : l'image est créée, enregistrée dans Documents\\HAPPY\\Images, et ouverte ;
    * dans le Chat IA : elle s'affiche directement dans la réponse.

Service : Pollinations (gratuit, sans compte ni clé). Ta description lui est envoyée (rien d'autre) : n'y mets
rien de personnel. L'adresse du service est réglable (« images_service » dans config.json).
"""
import datetime
import os
import random
import re
import unicodedata
from urllib.parse import quote

import happy_os
import happy_pannes

_core = None
SERVICE = "https://image.pollinations.ai/prompt/"
_RE_NOM = re.compile(r"^[A-Za-z0-9-]{1,80}\.(?:png|jpg|jpeg|webp)$")
_RE_DEMANDE = re.compile(r"^\s*(?:(?:jarvis|kairo|happy)[ ,]+)?(?:peux[- ]tu |tu peux |pourrais[- ]tu )?(?:dessine|g[ée]n[èe]re|cr[ée]e|fais|imagine|produis)"
                         r"(?:[- ]moi)? (?:une |un |l'|des )?(?:image|dessin|illustration|logo|photo|affiche|fond d'[ée]cran|"
                         r"portrait|ic[ôo]ne)\b(.*)$", re.I)

MSG_SANS_IMAGES = "La version du Microsoft Store ne crée pas d'images."      # le Store interdit certains contenus, aucun filtre ne les arrête tous


def dossier() -> str:
    d = os.path.join(__import__("happy_chemins").dossier_documents(), "Images")
    os.makedirs(d, exist_ok=True)
    return d


def _slug(texte: str) -> str:
    t = unicodedata.normalize("NFD", texte.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:40] or "image"


def generer(description: str, largeur: int = 1024, hauteur: int = 1024) -> dict:
    """{"ok", "nom", "chemin", "message"} : crée l'image et l'enregistre."""
    if happy_os.paquet_store():                          # dernier verrou : quel que soit le chemin, rien ne part vers le service
        return {"ok": False, "message": MSG_SANS_IMAGES}
    description = re.sub(r"\s+", " ", str(description or "")).strip()[:500]
    if len(description) < 3:
        return {"ok": False, "message": "Décris l'image que tu veux (par exemple : un logo rond bleu avec un éclair)."}
    import requests
    base = str(_core.CONFIG.get("images_service") or SERVICE)
    try:
        r = requests.get(base + quote(description, safe=""), timeout=120,
                         params={"width": int(largeur), "height": int(hauteur), "nologo": "true",
                                 "seed": random.randint(1, 10 ** 6)})
    except Exception as e:
        return {"ok": False, "message": f"Le service d'images ne répond pas ({happy_pannes.raison(e)}). Réessaie dans un moment."}
    type_ = (r.headers.get("Content-Type") or "").lower()
    if r.status_code != 200 or not type_.startswith("image/") or len(r.content) < 1000:
        return {"ok": False, "message": f"Le service d'images a refusé la demande (code {r.status_code}). Reformule ou réessaie."}
    ext = {"image/png": ".png", "image/webp": ".webp"}.get(type_.split(";")[0], ".jpg")
    nom = f"{_slug(description)}-{datetime.datetime.now():%Y%m%d-%H%M%S}{ext}"
    chemin = os.path.join(dossier(), nom)
    with open(chemin, "wb") as f:
        f.write(r.content)
    return {"ok": True, "nom": nom, "chemin": chemin, "message": f"Image enregistrée : {nom}"}


def chemin_image(nom: str) -> str:
    """Chemin d'une image générée (nom contrôlé : pas de « ../ »), ou "" ."""
    if not _RE_NOM.match(str(nom or "")):
        return ""
    c = os.path.join(dossier(), nom)
    return c if os.path.isfile(c) else ""


def generer_image(description: str) -> str:
    """Outil (voix, console) : crée l'image, l'enregistre et l'ouvre."""
    r = generer(description)
    if not r["ok"]:
        return r["message"]
    try:
        import happy_os
        happy_os.ouvrir(r["chemin"])
    except OSError:
        pass
    return f"C'est fait : l'image est dans Documents › HAPPY › Images ({r['nom']}), je l'ai ouverte."


def demande_chat(message: str):
    """Chat IA : « dessine-moi… » -> réponse Markdown avec l'image, sinon None."""
    m = _RE_DEMANDE.match(message or "")
    if not m:
        return None
    description = message.strip()
    r = generer(description)
    if not r["ok"]:
        return r["message"]
    return (f"![{r['nom']}](/api/images/{r['nom']})\n\n"
            f"*Image enregistrée dans Documents › HAPPY › Images. Pour une variante, redemande en précisant "
            "(couleurs, style : dessin, photo réaliste, pixel art…).*")


def enregistrer(core):
    global _core
    _core = core
    if happy_os.paquet_store():                          # l'IA ne voit même pas l'outil
        return
    core.OUTILS_DISPONIBLES["generer_image"] = lambda description="", **_: generer_image(description)
    if "generer_image" not in {t["function"]["name"] for t in core.TOOLS}:
        core.TOOLS.append({"type": "function", "function": {
            "name": "generer_image",
            "description": "Crée une image à partir d'une description (dessin, logo, illustration, photo imaginaire), "
                           "l'enregistre et l'ouvre. Décris précisément le sujet, le style et les couleurs.",
            "parameters": {"type": "object", "properties": {
                "description": {"type": "string", "description": "Description détaillée de l'image (de préférence en anglais)."}},
                "required": ["description"]}}})
    if isinstance(getattr(core, "GROUPES_OUTILS_MODULES", None), list):
        core.GROUPES_OUTILS_MODULES.append((r"dessin|dessine|image|illustr|logo|photo|g[ée]n[èe]re|affiche|fond d'[ée]cran",
                                            {"generer_image"}))

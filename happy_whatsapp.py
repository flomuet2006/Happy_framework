"""
H.A.P.P.Y. -- MESSAGES WHATSAPP (préparés par HAPPY, envoyés par TOI)
========================================================================
« Envoie à maman sur WhatsApp que j'arrive dans 10 minutes » :
    HAPPY ouvre WhatsApp (l'application si elle est installée, sinon WhatsApp Web dans le navigateur)
    sur la conversation, avec le message DÉJÀ ÉCRIT. Tu n'as plus qu'à appuyer sur Entrée.

Pourquoi pas d'envoi automatique : WhatsApp n'offre pas d'accès officiel gratuit pour les comptes
personnels, et un message ne doit jamais partir sans toi. Ici, c'est techniquement impossible : c'est
ton doigt sur Entrée qui envoie.

Contacts : « enregistre le numéro de maman : 06 12 34 56 78 » (~/.happy/contacts_whatsapp.json, sur ce
PC uniquement). Ces outils ne sont jamais utilisables depuis le téléphone ni par « Mon modèle ».
"""
import json
import os
import re
import sys
import threading
import unicodedata
import webbrowser
from urllib.parse import quote

_core = None
_verrou = threading.RLock()


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def _chemin() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, "contacts_whatsapp.json")


def contacts() -> dict:
    try:
        with open(_chemin(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def numero_international(numero: str, indicatif: str = "33") -> str:
    """« 06 12 34 56 78 » -> « 33612345678 » ; « +44 7700 900123 » -> « 447700900123 » ; "" si invalide."""
    brut = str(numero or "").strip()
    chiffres = re.sub(r"\D", "", brut)
    if brut.startswith("+"):
        n = chiffres
    elif chiffres.startswith("00"):
        n = chiffres[2:]
    elif chiffres.startswith("0") and len(chiffres) == 10:
        n = indicatif + chiffres[1:]
    else:
        n = chiffres
    return n if 8 <= len(n) <= 15 else ""


def enregistrer_contact(nom: str, numero: str) -> str:
    nom = re.sub(r"\s+", " ", str(nom or "")).strip()[:40]
    n = numero_international(numero, str(_core.CONFIG.get("whatsapp_indicatif", "33")))
    if not nom or not n:
        return "Il me faut un nom et un numéro valide (ex : 06 12 34 56 78)."
    with _verrou:
        d = contacts()
        d[nom] = n
        _core._ecrire_json_atomique(_chemin(), d)
    return f"C'est noté : {nom}, +{n}."


def trouver(qui: str):
    """(nom, numéro) : un numéro donné directement, ou un contact (nom approché : « maman », « ma mère »…)."""
    n = numero_international(qui, str(_core.CONFIG.get("whatsapp_indicatif", "33")))
    if n and re.fullmatch(r"[\d\s+().-]{8,}", str(qui).strip()):
        return f"+{n}", n
    cible = _norm(qui)
    cible = re.sub(r"^(?:a |au |aux |ma |mon |mes |la |le )", "", cible)
    d = contacts()
    for nom, num in d.items():
        if _norm(nom) == cible:
            return nom, num
    for nom, num in d.items():
        if cible and (cible in _norm(nom) or _norm(nom) in cible):
            return nom, num
    return "", ""


def _ouvrir(numero: str, message: str) -> str:
    """Ouvre la conversation avec le message prêt ; renvoie « application » ou « navigateur »."""
    texte = quote(message, safe="")
    if sys.platform == "win32":
        try:
            os.startfile(f"whatsapp://send?phone={numero}&text={texte}")          # WhatsApp Desktop
            return "application"
        except OSError:
            pass
    webbrowser.open(f"https://wa.me/{numero}?text={texte}")                    # WhatsApp Web
    return "navigateur"


def preparer_whatsapp(contact: str, message: str) -> str:
    """Prépare un message WhatsApp : la conversation s'ouvre avec le texte écrit, l'utilisateur appuie sur Entrée."""
    message = str(message or "").strip()[:2000]
    if not message:
        return "Quel message dois-je préparer ?"
    nom, numero = trouver(contact)
    if not numero:
        connus = ", ".join(sorted(contacts())) or "aucun"
        return (f"Je ne connais pas le numéro de « {contact} ». Dis-moi par exemple « enregistre le numéro de "
                f"{contact} : 06 12 34 56 78 ». Contacts WhatsApp connus : {connus}.")
    ou = _ouvrir(numero, message)
    return (f"Le message pour {nom} est prêt dans WhatsApp{' Web' if ou == 'navigateur' else ''} : "
            f"« {message[:120]} ». Appuie sur Entrée pour l'envoyer.")


def lister_contacts_whatsapp() -> str:
    d = contacts()
    return ("Contacts WhatsApp : " + ", ".join(f"{k} (+{v})" for k, v in sorted(d.items())) + ".") if d \
        else "Aucun contact WhatsApp enregistré."


def oublier_contact_whatsapp(nom: str) -> str:
    with _verrou:
        d = contacts()
        cle = next((k for k in d if _norm(k) == _norm(nom)), None)
        if not cle:
            return f"Je n'ai pas de contact « {nom} »."
        del d[cle]
        _core._ecrire_json_atomique(_chemin(), d)
    return f"Contact « {cle} » oublié."


def _schema(nom, description, props, requis):
    return {"type": "function", "function": {"name": nom, "description": description,
                                             "parameters": {"type": "object", "properties": props, "required": requis}}}


def enregistrer(core):
    global _core
    _core = core
    core.CONFIG.setdefault("whatsapp_indicatif", "33")
    S = {"type": "string"}
    outils = [
        (preparer_whatsapp, _schema("preparer_whatsapp",
                                    "Prépare un message WhatsApp : ouvre la conversation avec le texte déjà écrit ; "
                                    "l'UTILISATEUR appuie lui-même sur Entrée pour l'envoyer.",
                                    {"contact": {**S, "description": "Nom du contact (« maman ») ou numéro."},
                                     "message": {**S, "description": "Le texte du message, rédigé à la 1re personne."}},
                                    ["contact", "message"])),
        (enregistrer_contact, _schema("enregistrer_contact_whatsapp", "Enregistre le numéro WhatsApp d'un contact.",
                                      {"nom": S, "numero": S}, ["nom", "numero"])),
        (lister_contacts_whatsapp, _schema("lister_contacts_whatsapp", "Liste les contacts WhatsApp enregistrés.", {}, [])),
        (oublier_contact_whatsapp, _schema("oublier_contact_whatsapp", "Supprime un contact WhatsApp.", {"nom": S}, ["nom"])),
    ]
    deja = {t["function"]["name"] for t in core.TOOLS}
    for f, schema in outils:
        nom = schema["function"]["name"]
        core.OUTILS_DISPONIBLES[nom] = (lambda _f=f, **kw: _f(**{k: v for k, v in kw.items()
                                                               if k in _f.__code__.co_varnames[:_f.__code__.co_argcount]}))
        if nom not in deja:
            core.TOOLS.append(schema)
    groupes = getattr(core, "GROUPES_OUTILS_MODULES", None)
    if groupes is not None:
        groupes.append((r"whats\s?app|wa\b|texto|sms|message (?:a|à)|[ée]cris (?:a|à)|envoie (?:a|à)",
                        {"preparer_whatsapp", "enregistrer_contact_whatsapp", "lister_contacts_whatsapp", "oublier_contact_whatsapp"}))

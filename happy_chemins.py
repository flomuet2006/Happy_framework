"""
H.A.P.P.Y. 6.5 -- OÙ SONT TES DONNÉES (et passage des anciens dossiers JARVIS vers HAPPY)

    ~/.happy            tes réglages, clés, souvenirs, journaux (avant : ~/.jarvis)
    Documents/HAPPY     tes fiches, images, plans, démos, dossier de travail (avant : Documents/JARVIS)

Au premier lancement, l'ancien dossier est RENOMMÉ (rien n'est copié ni effacé : même disque, une seule opération).
Si Windows refuse (un fichier ouvert, un autre programme dessus), on continue simplement avec l'ancien dossier :
rien n'est perdu, et le renommage sera retenté au lancement suivant.
Ce module ne dépend de rien d'autre : il est lu avant tout le reste (journal d'erreurs de démarrage compris).
"""
import os

_cache = {}


def _migrer(ancien: str, nouveau: str) -> str:
    """Le dossier à utiliser : le nouveau s'il existe ; sinon l'ancien, renommé si possible ; sinon le nouveau (installation neuve)."""
    if os.path.isdir(nouveau) or not os.path.isdir(ancien):
        return nouveau
    try:
        os.rename(ancien, nouveau)
        return nouveau
    except OSError:
        return ancien


def dossier_donnees() -> str:
    if "donnees" not in _cache:
        # Sous Windows, expanduser privilégie USERPROFILE et ignore HOME.
        # Les suites isolent leur maison en redéfinissant HOME ; respecter
        # cette valeur pendant les tests évite d'écrire dans le profil réel.
        maison = os.environ.get("HOME") if os.environ.get("JARVIS_TEST") else os.path.expanduser("~")
        maison = maison or os.path.expanduser("~")
        _cache["donnees"] = _migrer(os.path.join(maison, ".jarvis"), os.path.join(maison, ".happy"))
    return _cache["donnees"]


def dossier_documents() -> str:
    if "documents" not in _cache:
        maison = os.environ.get("HOME") if os.environ.get("JARVIS_TEST") else os.path.expanduser("~")
        docs = os.path.join(maison or os.path.expanduser("~"), "Documents")
        _cache["documents"] = _migrer(os.path.join(docs, "JARVIS"), os.path.join(docs, "HAPPY"))
    return _cache["documents"]


def migration() -> dict:
    """Pour le diagnostic : où sont les données, et l'ancien dossier traîne-t-il encore (renommage refusé) ?"""
    maison = os.environ.get("HOME") if os.environ.get("JARVIS_TEST") else os.path.expanduser("~")
    maison = maison or os.path.expanduser("~")
    return {"donnees": dossier_donnees(), "documents": dossier_documents(),
            "ancien_donnees_restant": os.path.isdir(os.path.join(maison, ".jarvis")) and dossier_donnees().endswith(".happy"),
            "en_attente": dossier_donnees().endswith(".jarvis") or dossier_documents().endswith("JARVIS")}

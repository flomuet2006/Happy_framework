"""
H.A.P.P.Y. -- HAPPY-DEV : LA BONNE IA AU BON RÔLE
=================================================
Les IA gratuites n'ont ni la même force, ni la même vitesse, ni le même nombre de demandes par jour. HAPPY mesure celles que tu as :
combien de secondes elles mettent, et combien de fois elles rendent une réponse vide. Ensuite :
    - écrire le code revient à la plus forte ; si elle traîne ou rend du vide, une autre forte passe devant pendant quelques heures ;
    - relire, lister, vérifier revient à une autre IA rapide, pour garder les demandes de celles qui en ont peu par jour ;
    - une IA qui ne finit pas de répondre est coupée, et la suivante prend le relais ; deux fois de suite, elle est mise de côté trois heures.
Les mesures restent sur ce PC, sans aucun texte.

    noter        une réponse reçue, vide ou coupée
    ordonner     les IA prêtes, dans l'ordre à essayer pour ce rôle
    avec_limite  un appel qui s'arrête au bout d'un temps donné
"""
import threading
import time

import happy_disque

OUBLI_S = 3 * 3600                 # une IA lente ce matin peut aller mieux cet après-midi : elle retrouve sa place
INCONNUE_S, RAPIDE_S, LENTE_S = 25.0, 30.0, 60.0
SILENCES = 2                       # réponses manquées de suite avant d'être mise de côté
LIMITE_S, LIMITE_SEULE_S, LIMITE_ESSAI_S = 90, 240, 45  # par appel ; plus long s'il n'y a personne d'autre ; plus court pour relire avec une IA jamais mesurée
RARES = ("gemini",)                # une vingtaine de demandes par jour : gardées pour écrire le code
_verrou, _mesures, _lu_dans = threading.Lock(), {}, ""


class TropLent(RuntimeError):
    """L'IA n'a pas fini à temps."""


def _tout(chemin: str) -> dict:
    global _mesures, _lu_dans
    if _lu_dans != chemin:
        lues = happy_disque.lire_json(chemin, {}, dict)
        _mesures = {k: v for k, v in lues.items() if isinstance(v, dict) and all(isinstance(v.get(x), (int, float)) for x in ("s", "bon", "date"))}
        _lu_dans = chemin
    return _mesures


def noter(chemin: str, cle: str, secondes: float, bon: bool):
    """Les dernières réponses comptent plus que les anciennes."""
    with _verrou:
        tout, maintenant = _tout(chemin), time.time()
        a = tout.get(cle)
        if not a or maintenant - a["date"] > OUBLI_S:
            a = {"s": float(secondes), "bon": float(bon), "rates": 0}
        else:
            a = {"s": 0.6 * a["s"] + 0.4 * secondes, "bon": 0.6 * a["bon"] + 0.4 * bon, "rates": a.get("rates", 0)}
        tout[cle] = {"s": round(a["s"], 1), "bon": round(a["bon"], 2), "date": round(maintenant), "rates": 0 if bon else a["rates"] + 1}
        for k in [k for k, v in tout.items() if maintenant - v["date"] > OUBLI_S]:
            del tout[k]
        try:
            happy_disque.ecrire_json(chemin, tout, prive=True, indent=1)
        except OSError:                                                  # la mesure sert quand même jusqu'à la fermeture
            pass


def attente(chemin: str, cle: str) -> float:
    """Les secondes à prévoir pour obtenir une VRAIE réponse : une IA qui rend du vide une fois sur deux coûte le double."""
    with _verrou:
        a = _tout(chemin).get(cle)
        return a["s"] / max(0.2, a["bon"]) if a and time.time() - a["date"] <= OUBLI_S else INCONNUE_S


def muette(chemin: str, cle: str) -> bool:
    """Deux fois de suite sans réponse : inutile de l'attendre encore. Elle retrouve sa chance quand la mesure s'oublie (OUBLI_S)."""
    with _verrou:
        a = _tout(chemin).get(cle)
        return bool(a) and a.get("rates", 0) >= SILENCES and time.time() - a["date"] <= OUBLI_S


def connue(chemin: str, cle: str) -> bool:
    with _verrou:
        return cle in _tout(chemin)


def palier(secondes: float) -> int:
    """0 rapide, 1 moyenne, 2 lente : deux IA proches gardent leur ordre, sinon elles s'échangeraient à chaque réponse."""
    return 0 if secondes <= RAPIDE_S else 1 if secondes <= LENTE_S else 2


def ordonner(prets: list, role: str, eviter, voulu, fort, combien, double) -> list:
    """`fort(id)` : sait bien coder. `combien(id)` : secondes à prévoir. `double(id)` : ce service a un autre modèle que celui qui a écrit le code."""
    def rang(x):
        i = x["id"]
        lente = palier(combien(i))
        if role == "code":                                               # une forte déjà essayée vaut mieux qu'une faible toute fraîche
            return i != voulu if voulu else 0, not fort(i), i in eviter, lente == 2
        return i in eviter and not double(i), i == voulu, not fort(i), lente == 2, i in RARES, lente
    return sorted(prets, key=rang)


def avec_limite(faire, secondes: float):
    """Le délai du réseau ne suffit pas : un service peut envoyer un signe de vie toutes les 10 secondes sans jamais finir."""
    sortie = {}

    def corps():
        try:
            sortie["bon"] = faire()
        except BaseException as e:
            sortie["erreur"] = e
    fil = threading.Thread(target=corps, daemon=True, name="happy-dev-ia")
    fil.start()
    fil.join(secondes)
    if fil.is_alive():
        raise TropLent(f"pas de réponse complète en {round(secondes)} s")
    if "erreur" in sortie:
        raise sortie["erreur"]
    return sortie["bon"]

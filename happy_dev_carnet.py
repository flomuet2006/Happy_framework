"""
HAPPY-DEV, treizième morceau : ce qu'il garde d'un travail à l'autre.

    acquis    tes demandes réussies : la phrase que tu dis, et ce qui doit sortir. Quand tu appliques un travail, ses exemples entrent dans la liste. Chaque
              nouveau travail sur le même projet les redit toutes, avant et après : ce qui marchait et ne marche plus est un échec, même si aucune IA ne l'a vu.
    carnet    ses ratés : ce que tu demandais, où il en était, et la cause. Aucune IA ne l'écrit, le programme la voit. Il s'en sert pour ne pas refaire la
              même erreur sur une demande qui ressemble, et te propose de reprendre un travail raté : tu dis oui ou non.

Ici, rien que des listes et des règles : les fichiers, les copies et les essais restent dans happy_dev.py.
"""
import re
import time

ACQUIS_MAX, CARNET_MAX, DITS_MAX = 60, 80, 3
JOURS = 14                                                               # au-delà, un raté n'est plus proposé : tu es passé à autre chose
# L'ordre compte : la première cause vue est la plus précise. Le texte est ce que tu lis.
CAUSES = {
    "exemple": "Ta phrase exacte ne donne toujours pas la bonne réponse.",
    "ancienne": "Une ancienne demande ne marchait plus.",
    "plantage": "HAPPY-DEV a planté.",
    "ias": "Tes IA ne répondaient pas.",
    "tests": "Des tests échouaient.",
    "relecture": "Un point n'était pas fini.",
    "boucle": "Il tournait en rond.",
    "annule": "Tu as annulé le travail une fois appliqué.",
    "arrete": "Tu l'as arrêté.",
}


# ================================================================ tes demandes réussies
def _cle(x: dict) -> str:
    return x["dite"].strip().lower()


def valides(liste) -> list:
    return [a for a in liste if isinstance(a, dict) and isinstance(a.get("x"), dict) and isinstance(a.get("vu"), dict) and all(k in a["x"] for k in ("dite", "plainte", "voulu"))
            and all(re.fullmatch(r"[A-Za-z_]\w*", str(a["vu"].get(k))) for k in ("module", "fonction"))]


def ajouter(acquis: list, neufs: list, nom: str, titre: str, partis=()) -> list:
    """Le travail `nom` est appliqué. La même phrase demandée autrement remplace l'ancienne, gardée au cas où tu annulerais."""
    vieux, partis = {_cle(a["x"]): a for a in acquis}, {p.lower() for p in partis}
    neufs = [{"x": x, "vu": vu, "nom": nom, "titre": titre[:70], "date": round(time.time()), "avant": {k: v for k, v in vieux[_cle(x)].items() if k != "avant"} if _cle(x) in vieux else None} for x, vu in neufs]
    ici = partis | {_cle(a["x"]) for a in neufs}
    return ([a for a in acquis if _cle(a["x"]) not in ici] + neufs)[-ACQUIS_MAX:]


def retirer(acquis: list, nom: str) -> list:
    """Le travail `nom` est annulé : ses demandes ne valent plus, celles qu'il remplaçait reviennent."""
    return [b for a in acquis for b in ([a] if a["nom"] != nom else [a["avant"]] if a.get("avant") else [])]


def a_tenir(acquis: list, exemples: list, partis=()) -> list:
    """Celles que ce travail ne doit pas casser : pas celles que tu demandes justement de changer."""
    demandes, partis = {_cle(x): x for x in exemples}, {p.lower() for p in partis}
    return [a for a in acquis if _cle(a["x"]) not in partis and (_cle(a["x"]) not in demandes or demandes[_cle(a["x"])]["voulu"] == a["x"]["voulu"])]


# ================================================================ ses ratés
def noter(carnet: list, fiche: dict) -> list:
    """Un seul raté par chantier : le dernier dit où il en est vraiment."""
    vieux = next((f for f in carnet if f["id"] == fiche["id"]), {})
    fiche = {**fiche, "date": round(time.time()), "fois": vieux.get("fois", 0) + 1, "detail": " ".join(fiche.get("detail", "").split())[:400], "demande": " ".join(fiche.get("demande", "").split())[:500]}
    return ([f for f in carnet if f["id"] != fiche["id"]] + [fiche])[-CARNET_MAX:]


def resoudre(carnet: list, ident: str, comment: str = "fini") -> list:
    """Repris et réussi, ou « non, laisse » : il reste dans le carnet pour servir de repère, mais n'est plus proposé."""
    return [{**f, "resolu": comment} if f["id"] == ident and not f.get("resolu") else f for f in carnet]


def valide(carnet) -> list:
    return [f for f in carnet if isinstance(f, dict) and f.get("cause") in CAUSES and all(isinstance(f.get(k), str) for k in ("id", "projet", "demande", "detail")) and isinstance(f.get("date"), (int, float))]


def dire(carnet: list, projet: str, ident: str, demande: str, mots) -> str:
    """Pour l'IA qui code : ce qui a déjà raté ici, sur une demande qui ressemble. "" si rien ne ressemble. `mots` : happy_dev_methode._mots."""
    ici = mots(demande)
    proches = [(len(ici & mots(f["demande"])), f) for f in carnet if f["projet"] == projet and f["id"] != ident and f["detail"] and f["cause"] not in ("ias", "arrete")]
    proches = sorted((p for p in proches if p[0] >= 2), key=lambda p: (-p[0], -p[1]["date"]))[:DITS_MAX]
    return "\n".join(f"- « {f['demande'][:160]} » : {CAUSES[f['cause']]} {f['detail'][:300]}" for _, f in proches)


def a_reprendre(carnet: list, vivants) -> dict:
    """Le raté à te proposer : le plus récent que personne n'a repris, dont le chantier existe encore. Pas celui que tu as arrêté ou annulé toi-même."""
    limite = time.time() - JOURS * 86400
    f = next((f for f in reversed(carnet) if not f.get("resolu") and f["id"] in vivants and f["date"] > limite and f["cause"] not in ("arrete", "annule")), None)
    return {"id": f["id"], "demande": f["demande"][:140], "cause": CAUSES[f["cause"]], "detail": f["detail"][:220]} if f else {}


def frequentes(carnet: list) -> list:
    """[(cause, combien)] des ratés pas encore repris, la plus fréquente d'abord : c'est par là qu'il faut commencer."""
    compte = {}
    for f in carnet:
        if not f.get("resolu"):
            compte[f["cause"]] = compte.get(f["cause"], 0) + 1
    return sorted(((CAUSES[k], n) for k, n in compte.items()), key=lambda x: -x[1])

"""
H.A.P.P.Y. -- HAPPY-DEV : L'EXAMEN
==================================
Pour savoir si HAPPY-DEV progresse au lieu de le croire. Il fait toujours les mêmes demandes, sur de petits projets inventés
(happy_dev_sujets.py), avec TES IA et exactement comme pour un vrai chantier. Puis le programme note le résultat, sans IA.

    lancer / arreter   un seul examen à la fois, en arrière-plan ; un quota atteint le met en pause, HAPPY fermé aussi
    corriger           les vérifications d'un sujet, lancées sur une copie, sans Internet et sans accès à tes fichiers
    public             ce que montre la page : la note, le temps, le nombre de demandes, IA par IA

Rien ne part de tes projets : seuls les projets inventés sont envoyés. Les résultats et les journaux restent dans ~/.happy/dev/examens.
"""
import hashlib
import os
import re
import secrets
import shutil
import tempfile
import threading
import time

import happy_disque

APPELS_MAX = 45                      # demandes aux IA pour un sujet : au-delà, la copie est ramassée comme elle est
GARDES, JOURNAUX, RELANCES = 30, 6, 3
_fil = None                          # {"id", "stop"} de l'examen en cours


def _D():
    import happy_dev
    return happy_dev


def _S():
    import happy_dev_sujets
    return happy_dev_sujets


def _sujets() -> dict:
    """Tous les sujets : les petits projets, et ceux de Nova, bâti comme HAPPY."""
    import happy_dev_sujets_nova
    return {**_S().SUJETS, **happy_dev_sujets_nova.SUJETS, **happy_dev_sujets_nova.PIEGES, **happy_dev_sujets_nova.NEUFS}


def _chemin(*suite) -> str:
    return _D()._dossier("examens", *suite)


def _lire(i: str) -> dict:
    return happy_disque.lire_json(_chemin(i + ".json"), {}, dict) if re.fullmatch(r"[0-9a-f]{10}", str(i or "")) else {}


def _sauver(x: dict):
    happy_disque.ecrire_json(_chemin(x["id"] + ".json"), x, prive=True, indent=1)
    core = _D()._core
    if core is not None:
        core.evenement_interface("dev", id="examen", etat=x["etat"])


def _tous() -> list:
    try:
        noms = [n[:-5] for n in os.listdir(_chemin()) if re.fullmatch(r"[0-9a-f]{10}\.json", n)]
    except OSError:
        return []
    return sorted((x for x in map(_lire, noms) if x.get("sujets")), key=lambda x: -x["numero"])


def sujets(genre: str) -> list:
    S = _S()
    if genre == "nova":
        import happy_dev_sujets_nova
        return list(happy_dev_sujets_nova.SUJETS)
    if genre == "pieges":
        import happy_dev_sujets_nova
        return list(happy_dev_sujets_nova.PIEGES)
    if genre == "neufs":
        import happy_dev_sujets_nova
        return list(happy_dev_sujets_nova.NEUFS)
    return [k for k in S.SUJETS if genre != "rapide" or k in S.RAPIDE]


def empreinte_sujets(noms: list) -> str:
    """Deux notes ne se comparent que si l'examen est le même."""
    S = _sujets()
    return hashlib.sha256(repr([(k, S[k]) for k in noms]).encode()).hexdigest()[:12]


# ================================================================ la correction
def _epreuves(s: dict) -> dict:
    if s["genre"] == "python":
        code = s["avant"] + "\n" + "".join(f"\n\ndef point_{k}():\n    assert ({v}), 'raté'" for k, v in enumerate(s["verifs"], 1))
        return {"genre": "python", "code": code + "\n", "noms": [f"point_{k}" for k in range(1, len(s["verifs"]) + 1)]}
    code = "(() => { " + s["avant"] + "\nreturn { " + ",\n".join(f"point_{k}: async () => {{ {v} }}" for k, v in enumerate(s["verifs"], 1)) + " }; })()"
    return {"genre": "page", "code": code, "noms": [f"point_{k}" for k in range(1, len(s["verifs"]) + 1)]}


def corriger(s: dict, dossier: str) -> dict:
    """{points, total, rates}. total 0 : la correction n'a pas pu tourner sur ce PC, le sujet n'est pas compté."""
    import happy_dev_methode as M
    import happy_essais as E
    epreuves = _epreuves(s)
    if s["genre"] == "python":
        resultats = M.lancer_python(E.python_du_pc(_D().racine_happy()), dossier, epreuves)
    else:
        def lire(n):
            chemin = os.path.realpath(os.path.join(dossier, *_D()._normal(n).split("/")))
            if not chemin.startswith(os.path.realpath(dossier) + os.sep):
                return None
            with open(chemin, "rb") as f:
                return f.read()
        resultats = M.lancer_page(lire, "index.html", epreuves)
    rates = [k for k, r in enumerate(resultats) if r["ok"] is not True]
    return {"points": len(resultats) - len(rates), "total": len(resultats), "rates": [] if s["cache"] else [s["verifs"][k] for k in rates]}


# ================================================================ l'examen
def _un_sujet(x: dict, fiche: dict, stop) -> bool:
    """Un vrai chantier sur le projet inventé, puis la note. Faux si l'examen est arrêté."""
    D, s = _D(), _sujets()[fiche["id"]]
    projet = os.path.realpath(tempfile.mkdtemp(prefix="happy_examen_"))
    c = {"id": secrets.token_hex(5), "titre": s["nom"], "projet": {"id": "examen-" + secrets.token_hex(4), "nom": "Examen", "chemin": projet, "happy": False},
         "ia": "auto", "codeur_voulu": "" if x["ia"] == "auto" else x["ia"], "examen": True, "appels_max": APPELS_MAX, "messages": [], "etat": "libre", "info": "", "grand": bool(s.get("grand")),
         "changements": {}, "tests": None, "tests_permis": True, "attend_tests": None, "travail": [], "points": [], "reprendre": False, "date": time.time()}
    try:
        for n, texte in s["fichiers"].items():
            os.makedirs(os.path.dirname(os.path.join(projet, *n.split("/"))), exist_ok=True)
            with open(os.path.join(projet, *n.split("/")), "w", encoding="utf-8", newline="\n") as f:
                f.write(texte)
        with D._verrou:
            D._chantiers[c["id"]] = c
            c["messages"].append({"de": "toi", "texte": s["demande"], "pieces": [], "date": time.time()})
            D._lancer(c)
            moi = D._travaux[c["id"]]
        fiche.update(etat="en_cours", debut=time.time())
        vu = None
        while D._travaux.get(c["id"]) is moi:
            if stop.is_set():
                moi["stop"].set()
            ici = (c["etat"], c.get("info", ""), sum(p["etat"] != "a_faire" for p in c.get("points") or []), len(c.get("points") or []), c.get("qui"))
            if ici != vu:
                vu = ici
                x["ici"] = {"attend": c["etat"] == "attend", "info": c.get("info", "") if c["etat"] == "attend" else "", "faits_points": ici[2], "nb_points": ici[3], "equipe": D._equipe(c), "titre": s["nom"]}
                _sauver(x)
            time.sleep(0.2)
        secondes = moi["temps"].ecoule()
        if stop.is_set():
            return False
        fin = c["messages"][-1]
        copie = tempfile.mkdtemp(prefix="happy_examen_")
        try:
            import happy_essais
            happy_essais.ecrire_copie({**D._fichiers(c["projet"]), **{r: D._octets(c, r) for r in c["changements"]}}, copie)
            try:
                note = corriger(s, copie)
            except Exception as e:
                D._core.logger.warning("HAPPY-DEV, examen : « %s » non corrigé (%s).", fiche["id"], str(e)[:200])
                note = {"points": 0, "total": 0, "rates": []}
        finally:
            shutil.rmtree(copie, ignore_errors=True)
        appels = c.get("appels") or {}
        fiche.update(note, etat="note", secondes=round(secondes), appels=sum(a["code"] + a["lecture"] for a in appels.values()), ias=appels,
                     fini=not fin.get("reste") and not c.get("reprendre"), fin=str(fin.get("texte") or "")[:300])
        if not appels:                                                   # aucune IA n'a répondu : ce n'est pas une mauvaise note, c'est une absence
            fiche.update(points=0, total=0)
        return True
    finally:
        try:
            os.makedirs(_chemin(x["id"]), exist_ok=True)
            shutil.copyfile(D._journal_ia(c), _chemin(x["id"], fiche["id"] + ".jsonl"))
        except OSError:
            pass
        with D._verrou:
            D._chantiers.pop(c["id"], None)
        shutil.rmtree(D._dossier(c["id"]), ignore_errors=True)
        shutil.rmtree(projet, ignore_errors=True)


def _ranger():
    """Les vieux examens et leurs journaux s'effacent ; un chantier d'examen coupé par la fermeture de HAPPY aussi."""
    D = _D()
    for k, x in enumerate(_tous()):
        if k >= GARDES:
            happy_disque.effacer(_chemin(x["id"] + ".json"))
        if k >= JOURNAUX:
            shutil.rmtree(_chemin(x["id"]), ignore_errors=True)
    for c in [c for c in D._tous(examens=True) if c.get("examen") and c["id"] not in D._travaux]:
        D._chantiers.pop(c["id"], None)
        shutil.rmtree(D._dossier(c["id"]), ignore_errors=True)
        if os.path.basename(c["projet"]["chemin"]).startswith("happy_examen_"):
            shutil.rmtree(c["projet"]["chemin"], ignore_errors=True)


def _demarrer(x: dict):
    global _fil
    stop = threading.Event()
    _fil = {"id": x["id"], "stop": stop}
    x.update(etat="en_cours", ici={}, lance=time.time() - x.get("mis", 0))
    _sauver(x)

    def corps():
        global _fil
        try:
            for fiche in x["sujets"]:
                if fiche["etat"] == "note":
                    continue
                if stop.is_set() or not _un_sujet(x, fiche, stop):
                    fiche["etat"] = "a_faire"
                    break
                _sauver(x)
            x["etat"] = "arrete" if stop.is_set() else "fini"
        except Exception as e:
            _D()._core.logger.exception("HAPPY-DEV : examen en échec.")
            x.update(etat="arrete", erreur=type(e).__name__)
        x.update(ici={}, fin=time.time(), mis=round(time.time() - x["lance"]))
        try:
            _sauver(x)                                                   # avant de libérer : sinon il paraît encore en cours, et repart tout seul
        finally:
            _fil = None
    threading.Thread(target=corps, daemon=True, name="happy-dev-examen").start()


def lancer(ia: str = "auto", genre: str = "rapide") -> dict:
    D = _D()
    if _fil is not None:
        raise D.Refus("Un examen est déjà en cours.")
    pretes = D.ias()
    if not pretes:
        raise D.Refus("Aucune IA prête pour HAPPY-DEV. Connecte Gemini ou Mistral (gratuit, avec ton compte) dans « Mes IA ».")
    choisie = next((p for p in pretes if p["id"] == ia), None)
    if ia != "auto" and choisie is None:
        raise D.Refus("Cette IA n'est pas prête.")
    _ranger()
    genre = genre if genre in ("rapide", "nova", "pieges", "neufs") else "complet"
    noms = sujets(genre)
    x = {"id": secrets.token_hex(5), "numero": 1 + max((y["numero"] for y in _tous()), default=0), "date": time.time(), "genre": genre, "ia": ia, "ia_nom": choisie["nom"] if choisie else "",
         "version": D.VERSION, "code": empreinte_code(), "examen": empreinte_sujets(noms), "relances": 0, "sujets": [{"id": k, "etat": "a_faire"} for k in noms]}
    _demarrer(x)
    return {"ok": True}


def arreter() -> dict:
    if _fil is not None:
        _fil["stop"].set()
    return {"ok": True}


def continuer(i: str) -> dict:
    """Reprend un examen arrêté, au premier sujet pas encore noté."""
    D, x = _D(), _lire(i)
    if _fil is not None:
        raise D.Refus("Un examen est déjà en cours.")
    if x.get("etat") != "arrete" or not all(s["id"] in _sujets() for s in x["sujets"]):
        raise D.Refus("Cet examen ne peut pas reprendre.")
    if x["code"] != empreinte_code() or x["examen"] != empreinte_sujets([s["id"] for s in x["sujets"]]):
        raise D.Refus("HAPPY-DEV a changé depuis cet examen. Lances-en un nouveau.")
    _ranger()
    _demarrer(x)
    return {"ok": True}


def reprendre_seul():
    """HAPPY a été fermé pendant l'examen : il continue à la réouverture."""
    if _fil is not None:
        return
    for x in _tous():
        if x["etat"] != "en_cours":
            continue
        x["relances"] = x.get("relances", 0) + 1
        change = x["code"] != empreinte_code() or x["examen"] != empreinte_sujets([s["id"] for s in x["sujets"] if s["id"] in _sujets()])
        if x["relances"] > RELANCES or change or _fil is not None:       # mélanger deux versions fausserait la note
            x.update(etat="arrete", ici={})
            _sauver(x)
        else:
            _ranger()
            _demarrer(x)


def empreinte_code() -> str:
    """Le code de HAPPY-DEV au moment de l'examen."""
    ici, h = os.path.dirname(os.path.abspath(__file__)), hashlib.sha256()
    for n in ("happy_dev.py", "happy_dev_points.py", "happy_dev_methode.py", "happy_dev_ias.py", "happy_dev_voir.py", "happy_dev_savoir.py"):
        try:
            with open(os.path.join(ici, n), "rb") as f:
                h.update(f.read().replace(b"\r\n", b"\n"))
        except OSError:                                                  # application installée sans ses sources
            h.update(_D().VERSION.encode())
    return h.hexdigest()[:12]


# ================================================================ la note
def bilan(x: dict) -> dict:
    """La note sur 20 : chaque demande compte autant, courte ou longue."""
    notes = [s for s in x["sujets"] if s["etat"] == "note" and s.get("total")]
    return {"note": round(20 * sum(s["points"] / s["total"] for s in notes) / len(notes), 1) if notes else None, "notes": len(notes), "parfaits": sum(s["points"] == s["total"] for s in notes),
            "points": sum(s["points"] for s in notes), "total": sum(s["total"] for s in notes), "secondes": sum(s.get("secondes", 0) for s in x["sujets"]),
            "appels": sum(s.get("appels", 0) for s in x["sujets"])}


def par_ia(x: dict) -> list:
    """Qui a répondu, et combien de fois : pour écrire le code, ou pour relire."""
    total = {}
    for s in x["sujets"]:
        for nom, a in (s.get("ias") or {}).items():
            t = total.setdefault(nom, {"nom": nom, "code": 0, "lecture": 0, "refus": 0, "secondes": 0.0})
            for k in ("code", "lecture", "refus", "secondes"):
                t[k] += a.get(k, 0)
    return sorted(({**t, "secondes": round(t["secondes"] / max(1, t["code"] + t["lecture"]), 1)} for t in total.values()), key=lambda t: -(t["code"] + t["lecture"]))


def _ligne(x: dict, autres: list) -> dict:
    b = bilan(x)
    avant = next((y for y in autres if y["numero"] < x["numero"] and y["etat"] == "fini" and (y["examen"], y["ia"]) == (x["examen"], x["ia"]) and bilan(y)["notes"] == b["notes"]), None)
    return {**{k: x[k] for k in ("id", "date", "genre", "ia_nom", "version", "etat")}, **b, "sujets": len(x["sujets"]), "faits": sum(s["etat"] == "note" for s in x["sujets"]),
            "ecart": round(b["note"] - bilan(avant)["note"], 1) if avant and x["etat"] == "fini" and b["note"] is not None else None}


def public() -> dict:
    tous = _tous()
    ici = next((x for x in tous if x["etat"] == "en_cours"), None)
    return {"en_cours": {**_ligne(ici, tous), **(ici.get("ici") or {}), "lance": ici.get("lance", 0)} if ici else None, "passes": [_ligne(x, tous) for x in tous if x is not ici][:8]}


def lire(i: str) -> dict:
    x, S = _lire(i), _sujets()
    if not x:
        raise _D().Refus("Examen introuvable.")
    return {"ok": True, "copie": {**_ligne(x, _tous()), "ias": par_ia(x), "details": [
        {"nom": S[s["id"]]["nom"] if s["id"] in S else s["id"], **{k: s.get(k) for k in ("etat", "points", "total", "secondes", "appels", "fini")}} for s in x["sujets"]]}}

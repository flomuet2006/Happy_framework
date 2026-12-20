"""
H.A.P.P.Y. -- COMPTEUR DE COÛTS ET TABLEAU DE QUALITÉ DES IA
=============================================================
Une ligne par appel réel à un fournisseur d'IA (Groq, Mistral, Gemini, OpenRouter...,
ou le modèle sur le PC) : qui a répondu, combien de jetons, en combien de temps, et si
l'appel a échoué (avec la raison : limite atteinte, panne, réseau...).

Rien du contenu des conversations n'est enregistré : seulement des nombres.

Les appels sont notés là où ils partent vraiment :
    * happy_ia._creer_avec_options      -> Groq (chaque tentative)
    * happy_fournisseurs.completion_vers -> les autres services (passerelle « Mes IA »)
    * happy_ia.creer_completion          -> le modèle sur le PC (Ollama), s'il est activé

Le quota Groq restant vient des en-têtes que Groq renvoie à chaque réponse
(x-ratelimit-remaining-requests : requêtes restantes sur la journée ;
x-ratelimit-remaining-tokens : jetons restants sur la minute). La limite de jetons
par JOUR n'est pas dans ces en-têtes : on la compare à nos propres comptes.

« Ce que ça coûterait en payant » : tarifs publics constatés en décembre 2026 (en
dollars US par million de jetons), remplacés par ceux que tu saisis dans Réglages
(« tarifs_ia » de config.json). C'est une estimation, pas une facture.
"""
import json
import os
import re
import statistics
import sys
import threading
import time

FICHIER = "compteur_ia.jsonl"
FICHIER_GROQ = "compteur_groq.json"
MAX_OCTETS = 3_000_000
MAX_LIGNES = 20_000
TARIFS_VERIFIES = "décembre 2026"

# (motif sur le nom du modèle, entrée $/1M, sortie $/1M). Premier motif qui correspond.
TARIFS_PUBLICS = [
    (r":free$", 0.0, 0.0),
    (r"glm-[\d.]+-flash|glm-.*flash", 0.0, 0.0),
    (r"gpt-oss[-:]?20b|gpt-oss-safeguard", 0.075, 0.30),
    (r"gpt-oss", 0.15, 0.60),
    (r"qwen", 0.80, 4.00),
    (r"llama-3\.1-8b", 0.05, 0.08),
    (r"llama-3\.3-70b", 0.59, 0.79),
    (r"llama-4-scout", 0.11, 0.34),
    (r"llama-4-maverick", 0.20, 0.60),
    (r"kimi", 1.00, 3.00),
    (r"mistral-large", 0.70, 2.10),
    (r"mistral-medium", 0.40, 2.00),
    (r"mistral-small|ministral", 0.15, 0.60),
    (r"gemini.*flash-lite", 0.10, 0.40),
    (r"gemini.*flash", 0.30, 2.50),
    (r"gemini.*pro", 1.25, 10.00),
    (r"deepseek", 0.30, 1.20),
    (r"command-r7b", 0.0375, 0.15),
    (r"command-a|command-r-plus", 2.50, 10.00),
    (r"command-r", 0.15, 0.60),
]
# Limites gratuites Groq connues (jetons par jour), quand Groq ne nous l'a pas encore dite.
TPD_GROQ_DEFAUT = 200_000

NOMS = {"groq": "Groq", "ollama": "Sur le PC"}
RAISONS = ("quota", "serveur", "reseau", "modele", "cle", "contexte", "requete", "autre")

_core = None
_verrou = threading.Lock()
_groq = {}                      # modèle -> dernière mesure des en-têtes de limite
_groq_charge = False


def enregistrer(core):
    global _core
    _core = core
    _charger_groq()


def _c():
    """Le cœur de HAPPY, même si enregistrer() n'a pas encore été appelé."""
    return _core or sys.modules.get("happy")


def _dossier():
    return getattr(_c(), "DOSSIER_DONNEES", None)


def _cfg(cle, defaut=None):
    try:
        return getattr(_c(), "CONFIG", {}).get(cle, defaut)
    except Exception:
        return defaut


def _log_exception(msg):
    lg = getattr(_c(), "logger", None)
    if lg:
        lg.exception(msg)


# ------------------------------------------------------------------ jetons
def _estimer(texte_ou_objet) -> int:
    """~4 caractères par jeton : utilisé seulement quand le service ne donne pas le compte."""
    try:
        n = len(texte_ou_objet) if isinstance(texte_ou_objet, str) else \
            len(json.dumps(texte_ou_objet, ensure_ascii=False, default=lambda o: getattr(o, "__dict__", str(o))))
    except Exception:
        return 0
    return max(0, int(n / 4))


def _usage(u) -> tuple:
    """(entrée, sortie) depuis un objet usage (SDK Groq, réponse JSON...) ou (0, 0)."""
    if u is None:
        return 0, 0
    lire = (lambda k: u.get(k)) if isinstance(u, dict) else (lambda k: getattr(u, k, None))
    try:
        e = int(lire("prompt_tokens") or lire("input_tokens") or 0)
        s = int(lire("completion_tokens") or lire("output_tokens") or 0)
        if not (e or s):
            t = int(lire("total_tokens") or 0)
            return t, 0
        return e, s
    except (TypeError, ValueError):
        return 0, 0


def _texte_sortie(message) -> str:
    if message is None:
        return ""
    morceaux = [getattr(message, "content", None) or ""]
    for t in getattr(message, "tool_calls", None) or []:
        f = getattr(t, "function", None)
        morceaux.append(str(getattr(f, "name", "") or "") + str(getattr(f, "arguments", "") or ""))
    return "".join(m if isinstance(m, str) else str(m) for m in morceaux)


# ------------------------------------------------------------------ enregistrement
def _ecrire(ligne: dict):
    dossier = _dossier()
    if not dossier:
        return
    chemin = os.path.join(dossier, FICHIER)
    try:
        with _verrou:
            with open(chemin, "a", encoding="utf-8") as f:
                f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
            if os.path.getsize(chemin) > MAX_OCTETS:
                with open(chemin, "r", encoding="utf-8") as f:
                    lignes = f.readlines()[-MAX_LIGNES // 2:]
                with open(chemin + ".tmp", "w", encoding="utf-8") as f:
                    f.writelines(lignes)
                os.replace(chemin + ".tmp", chemin)
    except Exception:
        _log_exception("Compteur IA : appel non enregistré.")
    # Le même appel alimente « Performances observées » (Diagnostic › Santé du cerveau).
    routeur = getattr(_c(), "_ai_router", None)
    if routeur is not None and hasattr(routeur, "enregistrer_resultat"):
        try:
            routeur.enregistrer_resultat(ligne["m"], "generale", ligne["ms"], ligne["je"] + ligne["js"],
                                         ligne["ok"], ligne["je"], ligne["js"])
        except Exception:
            pass


def _noter(fournisseur, modele, debut, ok, entree=0, sortie=0, estime=False, categorie="", premier_ms=None, usage=""):
    ligne = {"t": round(time.time(), 1), "f": str(fournisseur or "?")[:24],
             "m": str(modele or "")[:120], "ms": max(0, int((time.time() - debut) * 1000)),
             "je": max(0, int(entree or 0)), "js": max(0, int(sortie or 0)), "ok": bool(ok)}
    if estime:
        ligne["est"] = True
    if categorie:
        ligne["cat"] = categorie if categorie in RAISONS else "autre"
    if premier_ms is not None:
        ligne["pm"] = max(0, int(premier_ms))
    if usage:
        ligne["u"] = str(usage)[:40]
    _ecrire(ligne)


def categorie_erreur(e) -> str:
    c = _c()
    try:
        if c is not None and hasattr(c, "classer_erreur_ia"):
            return str(c.classer_erreur_ia(e))
    except Exception:
        pass
    m = str(e).lower()
    if "429" in m or "rate limit" in m or "quota" in m:
        return "quota"
    if "timeout" in m or "connection" in m:
        return "reseau"
    return "autre"


def echec(fournisseur: str, modele: str, debut: float, erreur, description: str = ""):
    """Un appel qui n'a rien rendu (l'exception est relancée par l'appelant)."""
    try:
        _noter(fournisseur, modele, debut, False, categorie=categorie_erreur(erreur), usage=description)
    except Exception:
        pass


def reussite(fournisseur: str, modele: str, debut: float, reponse, messages=None, outils=None,
             description: str = "", flux: bool = False):
    """Note un appel réussi et renvoie la réponse. Un flux est enveloppé : il est compté à la fin."""
    try:
        if flux:
            return _FluxCompte(reponse, fournisseur, modele, debut, messages, outils, description)
        entree, sortie = _usage(getattr(reponse, "usage", None))
        estime = False
        if not (entree or sortie):
            estime = True
            entree = _estimer(messages or []) + (_estimer(outils) if outils else 0)
            choix = getattr(reponse, "choices", None) or []
            sortie = _estimer(_texte_sortie(getattr(choix[0], "message", None)) if choix else "")
        _noter(fournisseur, modele, debut, True, entree, sortie, estime, usage=description)
    except Exception:
        _log_exception("Compteur IA : réponse non comptée.")
    return reponse


class _FluxCompte:
    """Enveloppe un flux (SDK Groq ou passerelle) : compte les jetons quand il se termine."""

    def __init__(self, flux, fournisseur, modele, debut, messages, outils, description):
        self._flux = flux
        self._info = (fournisseur, modele, debut, messages, outils, description)

    def __getattr__(self, nom):
        return getattr(self._flux, nom)

    def __iter__(self):
        fournisseur, modele, debut, messages, outils, description = self._info
        usage, premier, texte, ok, cat = None, None, [], True, ""
        try:
            for paquet in self._flux:
                if premier is None:
                    premier = (time.time() - debut) * 1000
                usage = getattr(paquet, "usage", None) or \
                    getattr(getattr(paquet, "x_groq", None), "usage", None) or usage
                for c in getattr(paquet, "choices", None) or []:
                    texte.append(_texte_sortie(getattr(c, "delta", None)))
                yield paquet
        except Exception as e:
            ok, cat = False, categorie_erreur(e)
            raise
        finally:
            try:
                usage = usage or getattr(self._flux, "usage", None)
                entree, sortie = _usage(usage)
                estime = not (entree or sortie)
                if estime:
                    entree = _estimer(messages or []) + (_estimer(outils) if outils else 0)
                    sortie = _estimer("".join(texte))
                _noter(fournisseur, modele, debut, ok, entree, sortie, estime, cat, premier, description)
            except Exception:
                pass

    def close(self):
        fermer = getattr(self._flux, "close", None)
        if callable(fermer):
            fermer()


# ------------------------------------------------------------------ quota Groq (en-têtes)
def _duree_s(texte) -> float:
    """« 2m59.56s », « 7.66s », « 1h2m », « 250ms » -> secondes."""
    m = re.fullmatch(r"\s*(?:(\d+)h)?(?:(\d+)m(?!s))?(?:([\d.]+)(ms|s))?\s*", str(texte or ""))
    if not m or not any(m.groups()):
        return 0.0
    v = float(m.group(3) or 0) / (1000.0 if m.group(4) == "ms" else 1.0)
    return v + 60 * int(m.group(2) or 0) + 3600 * int(m.group(1) or 0)


def noter_entetes_groq(entetes, modele: str = ""):
    """Lit les en-têtes x-ratelimit-* d'une réponse Groq (réussie ou refusée)."""
    try:
        if entetes.get("x-ratelimit-limit-requests") is None:
            return
        entier = lambda k: int(float(entetes.get(k))) if entetes.get(k) not in (None, "") else None
        mesure = {"t": time.time(),
                  "requetes_limite": entier("x-ratelimit-limit-requests"),
                  "requetes_restantes": entier("x-ratelimit-remaining-requests"),
                  "jetons_minute_limite": entier("x-ratelimit-limit-tokens"),
                  "jetons_minute_restants": entier("x-ratelimit-remaining-tokens"),
                  "reset_requetes_s": _duree_s(entetes.get("x-ratelimit-reset-requests")),
                  "reset_jetons_s": _duree_s(entetes.get("x-ratelimit-reset-tokens"))}
        cle = str(modele or "?")[:120]
        _charger_groq()
        with _verrou:
            _groq[cle] = mesure
            _groq["_dernier"] = cle
        _sauver_groq()
    except Exception:
        pass


def _modele_requete(requete) -> str:
    try:
        return str(json.loads(requete.content or b"{}").get("model") or "")
    except Exception:
        return ""


def crochet_httpx(reponse):
    """Event hook httpx du client Groq : ne lit que les en-têtes, jamais le corps."""
    try:
        if "chat/completions" in str(reponse.request.url):
            noter_entetes_groq(reponse.headers, _modele_requete(reponse.request))
    except Exception:
        pass


def client_http_groq():
    """Client httpx par défaut du SDK Groq + lecture des en-têtes de limite. None si indisponible."""
    try:
        import groq
        return groq.DefaultHttpxClient(event_hooks={"response": [crochet_httpx]})
    except Exception:
        return None


def _sauver_groq():
    dossier = _dossier()
    if not dossier:
        return
    try:
        with _verrou:
            contenu = json.dumps(_groq, ensure_ascii=False)
        with open(os.path.join(dossier, FICHIER_GROQ + ".tmp"), "w", encoding="utf-8") as f:
            f.write(contenu)
        os.replace(os.path.join(dossier, FICHIER_GROQ + ".tmp"), os.path.join(dossier, FICHIER_GROQ))
    except Exception:
        pass


def _charger_groq():
    global _groq_charge
    dossier = _dossier()
    if not dossier or _groq_charge:
        return
    _groq_charge = True
    try:
        with open(os.path.join(dossier, FICHIER_GROQ), "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            with _verrou:
                _groq.update(d)
    except (OSError, ValueError):
        pass


# ------------------------------------------------------------------ tarifs
def tarif(modele: str):
    """(entrée $/1M, sortie $/1M, « perso » | « public ») ou None si inconnu."""
    nom = str(modele or "")
    if nom.startswith("secours:"):
        nom = nom[len("secours:"):]
    perso = _cfg("tarifs_ia", {})
    if isinstance(perso, dict):
        for cle in (str(modele or ""), nom):
            t = perso.get(cle)
            if isinstance(t, dict):
                try:
                    return float(t["entree_usd_million"]), float(t["sortie_usd_million"]), "perso"
                except (KeyError, TypeError, ValueError):
                    pass
    bas = nom.lower()
    for motif, e, s in TARIFS_PUBLICS:
        if re.search(motif, bas):
            return e, s, "public"
    return None


def _cout(fournisseur, modele, entree, sortie):
    if fournisseur == "ollama":
        return 0.0
    t = tarif(modele)
    if t is None:
        return None
    return (entree * t[0] + sortie * t[1]) / 1_000_000


# ------------------------------------------------------------------ lecture et résumés
def _lire(depuis: float) -> list:
    dossier = _dossier()
    if not dossier:
        return []
    sortie = []
    try:
        with _verrou:
            with open(os.path.join(dossier, FICHIER), "r", encoding="utf-8") as f:
                lignes = f.readlines()
    except OSError:
        return []
    for brut in lignes:
        try:
            d = json.loads(brut)
            if float(d.get("t", 0)) >= depuis:
                sortie.append(d)
        except (ValueError, TypeError, AttributeError):
            continue
    return sortie


def nom_fournisseur(f: str) -> str:
    if f in NOMS:
        return NOMS[f]
    four = sys.modules.get("happy_fournisseurs")
    try:
        return four.FOURNISSEURS[f]["nom"]
    except Exception:
        return f


def _debut_jour(t: float) -> float:
    return time.mktime(time.localtime(t)[:3] + (0, 0, 0, 0, 0, -1))


def _mediane(v):
    return int(statistics.median(v)) if v else 0


def _p90(v):
    if not v:
        return 0
    v = sorted(v)
    return int(v[min(len(v) - 1, int(round(0.9 * (len(v) - 1))))])


def quota_groq(lignes_24h=None) -> dict:
    """Ce qu'il reste chez Groq : requêtes du jour (en-têtes), jetons de la minute, jetons des 24 h."""
    _charger_groq()
    with _verrou:
        dernier = _groq.get("_dernier")
        modele = str(getattr(_c(), "MODELE_IA", "") or dernier or "")
        mesure = dict(_groq.get(modele) or (_groq.get(dernier) if dernier else None) or {})
        if mesure and modele not in _groq:
            modele = dernier
    if lignes_24h is None:
        lignes_24h = _lire(time.time() - 86400)
    utilises = sum(d.get("je", 0) + d.get("js", 0) for d in lignes_24h if d.get("f") == "groq" and d.get("ok"))
    try:
        limite_jour = int(_cfg("groq_jetons_jour", 0) or 0)
    except (TypeError, ValueError):
        limite_jour = 0
    limite_connue = limite_jour > 0
    limite_jour = limite_jour or TPD_GROQ_DEFAUT
    r = {"modele": modele, "cle": bool(getattr(_c(), "client_ia", None)),
         "jetons_24h": utilises, "jetons_jour_limite": limite_jour, "jetons_jour_limite_apprise": limite_connue,
         "jetons_jour_restants": max(0, limite_jour - utilises),
         "jetons_jour_pourcent": min(100, int(round(100 * utilises / limite_jour))) if limite_jour else None}
    if mesure:
        age = max(0.0, time.time() - float(mesure.get("t", 0)))
        restantes = mesure.get("requetes_restantes")
        # Passé le délai de remise à zéro annoncé, le compteur de Groq est reparti au maximum.
        if restantes is not None and mesure.get("reset_requetes_s") and age > mesure["reset_requetes_s"]:
            restantes = mesure.get("requetes_limite")
        r.update(mesure_t=mesure.get("t"), requetes_limite=mesure.get("requetes_limite"),
                 requetes_restantes=restantes,
                 jetons_minute_limite=mesure.get("jetons_minute_limite"),
                 jetons_minute_restants=mesure.get("jetons_minute_restants") if age < 60 else mesure.get("jetons_minute_limite"))
    return r


def resume(jours: int = 7) -> dict:
    """Tout ce que montre la page Réglages › Coûts et qualité."""
    jours = max(1, min(30, int(jours or 7)))
    maintenant = time.time()
    aujourd_hui = _debut_jour(maintenant)
    depuis = _debut_jour(maintenant - (jours - 1) * 86400)
    lignes = _lire(min(depuis, maintenant - 86400))
    dans_periode = [d for d in lignes if d.get("t", 0) >= depuis]

    # --- coûts : par jour et par fournisseur
    par_jour = {}
    for d in dans_periode:
        if not d.get("ok"):
            continue
        jour = time.strftime("%Y-%m-%d", time.localtime(d["t"]))
        f = d.get("f", "?")
        g = par_jour.setdefault(jour, {}).setdefault(f, {"appels": 0, "entree": 0, "sortie": 0,
                                                       "cout_usd": 0.0, "sans_tarif": 0, "estime": 0})
        g["appels"] += 1
        g["entree"] += d.get("je", 0)
        g["sortie"] += d.get("js", 0)
        g["estime"] += 1 if d.get("est") else 0
        c = _cout(f, d.get("m", ""), d.get("je", 0), d.get("js", 0))
        if c is None:
            g["sans_tarif"] += 1
        else:
            g["cout_usd"] += c
    liste_jours = []
    for i in range(jours):
        t = maintenant - i * 86400
        cle = time.strftime("%Y-%m-%d", time.localtime(t))
        four = par_jour.get(cle, {})
        lignes_f = sorted(({"fournisseur": f, "nom": nom_fournisseur(f), **{k: (round(v, 6) if k == "cout_usd" else v)
                                                                            for k, v in g.items()}}
                           for f, g in four.items()), key=lambda x: -(x["entree"] + x["sortie"]))
        liste_jours.append({"date": cle, "aujourdhui": i == 0, "fournisseurs": lignes_f,
                            "jetons": sum(x["entree"] + x["sortie"] for x in lignes_f),
                            "cout_usd": round(sum(x["cout_usd"] for x in lignes_f), 6)})
    total_periode = round(sum(j["cout_usd"] for j in liste_jours), 6)

    # --- qualité : par fournisseur, sur la période
    groupes = {}
    for d in dans_periode:
        g = groupes.setdefault(d.get("f", "?"), {"appels": 0, "echecs": 0, "ms": [], "pm": [], "raisons": {},
                                                 "modeles": {}})
        g["appels"] += 1
        if d.get("ok"):
            g["ms"].append(d.get("ms", 0))
            if d.get("pm") is not None:
                g["pm"].append(d["pm"])
            g["modeles"][d.get("m", "")] = g["modeles"].get(d.get("m", ""), 0) + 1
        else:
            g["echecs"] += 1
            r = d.get("cat") or "autre"
            g["raisons"][r] = g["raisons"].get(r, 0) + 1
    reussis_total = sum(g["appels"] - g["echecs"] for g in groupes.values())
    qualite = []
    for f, g in groupes.items():
        reussis = g["appels"] - g["echecs"]
        qualite.append({"fournisseur": f, "nom": nom_fournisseur(f), "appels": g["appels"], "echecs": g["echecs"],
                        "taux_echec_pct": round(100 * g["echecs"] / g["appels"], 1) if g["appels"] else 0,
                        "part_reponses_pct": round(100 * reussis / reussis_total) if reussis_total else 0,
                        "mediane_ms": _mediane(g["ms"]), "p90_ms": _p90(g["ms"]),
                        "premier_mot_ms": _mediane(g["pm"]) if g["pm"] else None,
                        "raisons": g["raisons"],
                        "modele_principal": max(g["modeles"], key=g["modeles"].get) if g["modeles"] else "",
                        "echantillon_suffisant": g["appels"] >= 5})
    qualite.sort(key=lambda x: -x["appels"])
    tous = len(dans_periode)
    echecs = sum(g["echecs"] for g in groupes.values())
    ms_ok = [d.get("ms", 0) for d in dans_periode if d.get("ok")]

    derniers = [{"t": d["t"], "fournisseur": d.get("f"), "nom": nom_fournisseur(d.get("f", "")),
                 "modele": d.get("m", ""), "ms": d.get("ms", 0), "ok": bool(d.get("ok")),
                 "raison": d.get("cat", ""), "jetons": d.get("je", 0) + d.get("js", 0)}
                for d in reversed(lignes[-12:])]

    return {"jours": jours, "maintenant": maintenant, "aujourdhui": liste_jours[0],
            "par_jour": liste_jours, "cout_periode_usd": total_periode,
            "budget_journalier_usd": float(_cfg("budget_ia_journalier_usd", 0) or 0),
            "groq": quota_groq([d for d in lignes if d.get("t", 0) >= maintenant - 86400]),
            "qualite": {"appels": tous, "echecs": echecs,
                        "taux_echec_pct": round(100 * echecs / tous, 1) if tous else 0,
                        "mediane_ms": _mediane(ms_ok), "p90_ms": _p90(ms_ok),
                        "fournisseurs": qualite},
            "derniers": derniers,
            "tarifs": {"verifies": TARIFS_VERIFIES,
                       "liste": [{"motif": m, "entree": e, "sortie": s} for m, e, s in TARIFS_PUBLICS]}}

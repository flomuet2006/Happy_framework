"""
H.A.P.P.Y. REBIRTH -- Phase 7.3 : cœur IA partagé (un code commun, un état par espace).

  - Chaque espace a SES clés, SES modèles, SES tarifs, SES limites et SON compteur : rien n'est mutualisé.
    Il n'y a pas de clé « de secours » du serveur.
  - Les clés sont chiffrées (AES-256-GCM, paquet « cryptography ») avec une clé maître fournie par le serveur,
    hors du dossier de données. Le chiffré est lié à l'espace et au fournisseur : copié ailleurs, il ne
    s'ouvre pas. Sans clé maître ou sans « cryptography » : refus, jamais de stockage en clair.
  - Les adresses des fournisseurs sont fixées ICI : un client ne peut pas faire appeler une autre adresse.
  - Aucune mémoire de conversation (7.4), aucun outil (7.5) : le client envoie ses messages à chaque fois.
  - N'importe ni happy.py, ni happy_fournisseurs.py, ni happy_passerelle.py (états globaux du poste).
    Seul le classement de tâche de happy_ai_router (fonction pure) est réutilisé.

Limite assumée : le verrou des compteurs vaut pour UN processus serveur.
"""
import base64
import dataclasses
import json
import math
import os
import re
import threading
import time
import urllib.error
import urllib.request

import happy_plateforme as pf
from happy_ai_router import classer_tache

FOURNISSEURS = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "mistral": "https://api.mistral.ai/v1/chat/completions",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
}
TACHES = ("defaut", "simple", "generale", "raisonnement", "code", "recherche", "multi_etapes", "action_outil")
_MODELE = re.compile(r"[A-Za-z0-9._:/\-]{1,120}")
_CLE = re.compile(r"[\x21-\x7e]{8,400}")  # pas d'espace ni de retour à la ligne (en-tête HTTP)
MAX_MESSAGES, MAX_CARACTERES, MAX_REPONSE_OCTETS = 100, 100_000, 2 * 1024 * 1024
_CHEMIN_CLES, _CHEMIN_REGLAGES = "ia/cles.json", "ia/reglages.json"


class ErreurIA(pf.ErreurPlateforme):
    """Erreur avec un code HTTP et un message FIXE (jamais le texte renvoyé par le fournisseur)."""

    def __init__(self, statut: int, code: str, message: str, *, facturable: bool = False):
        super().__init__(message)
        self.statut, self.code, self.message, self.facturable = statut, code, message, facturable


@dataclasses.dataclass(frozen=True)
class ConfigIA:
    """Plafonds du SERVEUR : le propriétaire d'un espace peut descendre, jamais dépasser."""
    requetes_jour_max: int = 500
    jetons_jour_max: int = 500_000
    max_jetons_reponse: int = 4096
    appels_simultanes: int = 8
    delai_s: int = 60


# -- chiffrement ----------------------------------------------------------------------------------

class Coffre:
    def __init__(self, cle_maitre_b64: str):
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        except ImportError:
            raise RuntimeError("paquet « cryptography » absent : pip install cryptography") from None
        try:
            cle = base64.b64decode(cle_maitre_b64 or "", validate=True)
        except ValueError:
            cle = b""
        if len(cle) != 32:
            raise RuntimeError("clé maître absente ou invalide (32 octets en base64)")
        self._aes = AESGCM(cle)

    def __repr__(self):
        return "<Coffre>"

    def chiffrer(self, espace_id: str, fournisseur: str, secret: str) -> str:
        nonce = os.urandom(12)
        lien = f"{espace_id}|{fournisseur}".encode()
        return base64.b64encode(nonce + self._aes.encrypt(nonce, secret.encode(), lien)).decode()

    def dechiffrer(self, espace_id: str, fournisseur: str, texte: str) -> str:
        try:
            brut = base64.b64decode(texte, validate=True)
            return self._aes.decrypt(brut[:12], brut[12:], f"{espace_id}|{fournisseur}".encode()).decode()
        except Exception:  # noqa: BLE001 -- fichier abîmé, copié d'un autre espace, ou mauvaise clé maître
            raise ErreurIA(409, "cle_illisible", "Clé illisible : enregistre-la de nouveau.") from None


# -- appel réseau ---------------------------------------------------------------------------------

class _SansRedirection(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # une redirection emporterait la clé vers une autre adresse
        return None


def transport_http(url: str, cle: str, charge: dict, delai_s: int) -> dict:
    req = urllib.request.Request(url, json.dumps(charge).encode(), method="POST",
                                 headers={"Authorization": "Bearer " + cle, "Content-Type": "application/json",
                                          "User-Agent": "HappyPlateforme"})
    try:
        with urllib.request.build_opener(_SansRedirection).open(req, timeout=delai_s) as r:
            brut = r.read(MAX_REPONSE_OCTETS + 1)
        if len(brut) > MAX_REPONSE_OCTETS:
            raise ValueError
        return json.loads(brut)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise ErreurIA(502, "cle_refusee", "Le fournisseur refuse la clé.") from None
        if e.code == 429:
            raise ErreurIA(502, "fournisseur_sature", "Limite du fournisseur atteinte.") from None
        raise ErreurIA(502, "fournisseur_erreur", "Le fournisseur a répondu par une erreur.") from None
    except (OSError, ValueError):  # délai dépassé, coupure : la demande a pu être traitée (et facturée)
        raise ErreurIA(502, "fournisseur_injoignable", "Fournisseur injoignable.", facturable=True) from None


# -- le cœur ----------------------------------------------------------------------------------------

def _jour() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(pf._maintenant()))


def _entier(v, mini, maxi) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not mini <= v <= maxi:
        raise pf.DonneesInvalides("nombre hors limites")
    return v


def _montant(v) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 1_000_000:
        raise pf.DonneesInvalides("montant invalide")
    return float(v)


class CoeurIA:
    def __init__(self, stockage: pf.StockageEspace, coffre: Coffre, config: ConfigIA = None,
                 transport=transport_http):
        self._s, self._coffre, self._transport = stockage, coffre, transport
        self.cfg = config or ConfigIA()
        self._verrous, self._verrou = {}, threading.Lock()
        self._places = threading.BoundedSemaphore(self.cfg.appels_simultanes)

    def _verrou_de(self, ctx):
        with self._verrou:
            return self._verrous.setdefault(ctx.espace_id, threading.RLock())

    def _lire(self, ctx, chemin: str, defaut: dict) -> dict:
        try:
            d = json.loads(self._s.lire_octets(ctx, chemin).decode("utf-8"))
        except pf.RessourceIntrouvable:
            return defaut
        except ValueError:  # compteur ou réglage abîmé : on refuse, on ne repart pas de zéro
            raise ErreurIA(500, "etat_illisible", "État IA illisible pour cet espace.") from None
        if not isinstance(d, dict):
            raise ErreurIA(500, "etat_illisible", "État IA illisible pour cet espace.")
        return d

    def _ecrire(self, ctx, chemin: str, d: dict):
        self._s.ecrire_octets(ctx, chemin, json.dumps(d, ensure_ascii=False).encode("utf-8"))

    # -- clés (propriétaire) -----------------------------------------------------------------------

    def definir_cle(self, ctx, fournisseur: str, cle: str):
        pf.autoriser(ctx, "administrer")
        if fournisseur not in FOURNISSEURS:
            raise pf.RessourceIntrouvable("introuvable")
        if not isinstance(cle, str) or not _CLE.fullmatch(cle):
            raise pf.DonneesInvalides("clé invalide")
        with self._verrou_de(ctx):
            cles = self._lire(ctx, _CHEMIN_CLES, {})
            cles[fournisseur] = self._coffre.chiffrer(ctx.espace_id, fournisseur, cle)
            self._ecrire(ctx, _CHEMIN_CLES, cles)

    def effacer_cle(self, ctx, fournisseur: str):
        pf.autoriser(ctx, "administrer")
        with self._verrou_de(ctx):
            cles = self._lire(ctx, _CHEMIN_CLES, {})
            if cles.pop(fournisseur, None) is None:
                raise pf.RessourceIntrouvable("introuvable")
            self._ecrire(ctx, _CHEMIN_CLES, cles)

    # -- réglages (propriétaire) ---------------------------------------------------------------------

    def reglages(self, ctx) -> dict:
        base = {"modeles": {}, "tarifs": {}, "requetes_jour": self.cfg.requetes_jour_max,
                "jetons_jour": self.cfg.jetons_jour_max, "cout_mois_usd": None, "max_jetons_reponse": 1024}
        base.update(self._lire(ctx, _CHEMIN_REGLAGES, {}))
        return base

    @staticmethod
    def _valider_modele(nom) -> str:
        if not isinstance(nom, str) or not _MODELE.fullmatch(nom):
            raise pf.DonneesInvalides("modèle invalide")
        f, _, m = nom.partition(":")
        if f not in FOURNISSEURS or not m:
            raise pf.DonneesInvalides("modèle attendu sous la forme fournisseur:modele")
        return nom

    def definir_reglages(self, ctx, nouveaux: dict):
        pf.autoriser(ctx, "administrer")
        with self._verrou_de(ctx):
            r = self.reglages(ctx)
            if not isinstance(nouveaux, dict) or set(nouveaux) - set(r):
                raise pf.DonneesInvalides("réglage inconnu")
            r.update(nouveaux)
            if not isinstance(r["modeles"], dict) or set(r["modeles"]) - set(TACHES):
                raise pf.DonneesInvalides("tâche inconnue")
            for nom in r["modeles"].values():
                self._valider_modele(nom)
            if not isinstance(r["tarifs"], dict) or len(r["tarifs"]) > 50:
                raise pf.DonneesInvalides("tarifs invalides")
            for nom, t in r["tarifs"].items():
                self._valider_modele(nom)
                if not isinstance(t, dict) or set(t) != {"entree_usd_million", "sortie_usd_million"}:
                    raise pf.DonneesInvalides("tarif invalide")
                for v in t.values():
                    _montant(v)
            _entier(r["requetes_jour"], 0, self.cfg.requetes_jour_max)
            _entier(r["jetons_jour"], 0, self.cfg.jetons_jour_max)
            _entier(r["max_jetons_reponse"], 1, self.cfg.max_jetons_reponse)
            if r["cout_mois_usd"] is not None:
                _montant(r["cout_mois_usd"])
            self._ecrire(ctx, _CHEMIN_REGLAGES, r)

    # -- consommation ----------------------------------------------------------------------------

    def consommation(self, ctx) -> dict:
        jour = _jour()
        mois = self._lire(ctx, f"ia/usage-{jour[:7]}.json", {"jours": {}})
        du_jour = mois["jours"].get(jour, {"requetes": 0, "jetons": 0})
        return {"jour": du_jour, "cout_mois_usd": round(mois.get("cout_usd", 0.0), 6),
                "appels_sans_tarif": mois.get("sans_tarif", 0)}

    def _compter(self, ctx, jour, requetes, jetons, cout, sans_tarif=0):
        chemin = f"ia/usage-{jour[:7]}.json"
        mois = self._lire(ctx, chemin, {"jours": {}})
        d = mois["jours"].setdefault(jour, {"requetes": 0, "jetons": 0})
        d["requetes"] += requetes
        d["jetons"] = max(0, d["jetons"] + jetons)
        mois["cout_usd"] = max(0.0, mois.get("cout_usd", 0.0) + cout)
        mois["sans_tarif"] = mois.get("sans_tarif", 0) + sans_tarif
        self._ecrire(ctx, chemin, mois)

    @staticmethod
    def _cout(tarif, entree, sortie) -> float:
        if not tarif:
            return 0.0
        return (entree * tarif["entree_usd_million"] + sortie * tarif["sortie_usd_million"]) / 1_000_000

    # -- discussion --------------------------------------------------------------------------------

    def discuter(self, ctx, messages, *, outils=None, suite=()) -> dict:
        """outils (schémas) et suite (appels d'outils et résultats) viennent de l'orchestrateur (7.5),
        jamais du client : « messages » n'accepte toujours que system, user et assistant."""
        pf.autoriser(ctx, "ecrire")  # un lecteur ne dépense pas l'argent de l'espace
        if not isinstance(messages, list) or not 1 <= len(messages) <= MAX_MESSAGES:
            raise pf.DonneesInvalides("messages invalides")
        propres = []
        for m in messages:
            if (not isinstance(m, dict) or m.get("role") not in ("system", "user", "assistant")
                    or not isinstance(m.get("content"), str) or not m["content"]):
                raise pf.DonneesInvalides("message invalide")
            propres.append({"role": m["role"], "content": m["content"]})
        if sum(len(m["content"]) for m in propres) > MAX_CARACTERES or propres[-1]["role"] != "user":
            raise pf.DonneesInvalides("conversation invalide")

        tache = classer_tache(propres[-1]["content"])[0]
        if tache == "vision":  # pas d'images ici : une question qui parle d'une photo reste du texte
            tache = "generale"
        r = self.reglages(ctx)
        nom = r["modeles"].get(tache) or r["modeles"].get("defaut")
        if not nom:
            raise ErreurIA(409, "aucun_modele", "Aucun modèle configuré pour cet espace.")
        fournisseur, _, modele = nom.partition(":")
        chiffre = self._lire(ctx, _CHEMIN_CLES, {}).get(fournisseur)
        if not chiffre:
            raise ErreurIA(409, "aucune_cle", "Aucune clé enregistrée pour ce fournisseur.")
        cle = self._coffre.dechiffrer(ctx.espace_id, fournisseur, chiffre)
        tarif = r["tarifs"].get(nom)
        sortie_max = r["max_jetons_reponse"]
        # Estimation volontairement haute (1 jeton pour 2 caractères) : réservée AVANT l'appel.
        envoi = propres + list(suite)
        extra = {"tools": outils} if outils else {}
        entree = (sum(len(m.get("content") or "") // 2 + 8 for m in envoi)
                  + len(json.dumps([list(suite), extra])) // 2 * bool(outils or suite))
        reserve, cout_reserve = entree + sortie_max, self._cout(tarif, entree, sortie_max)

        if not self._places.acquire(timeout=2):
            raise ErreurIA(503, "occupe", "Service occupé, réessaie dans un instant.")
        try:
            with self._verrou_de(ctx):
                jour, conso = _jour(), self.consommation(ctx)
                if (conso["jour"]["requetes"] >= r["requetes_jour"]
                        or conso["jour"]["jetons"] + reserve > r["jetons_jour"]):
                    raise ErreurIA(429, "limite_jour", "Limite du jour atteinte pour cet espace.")
                if r["cout_mois_usd"] is not None:
                    if not tarif:  # on ne peut pas tenir un budget sans connaître le prix
                        raise ErreurIA(409, "tarif_manquant", "Budget actif : indique le tarif de ce modèle.")
                    if conso["cout_mois_usd"] + cout_reserve > r["cout_mois_usd"]:
                        raise ErreurIA(429, "budget_mois", "Budget du mois atteint pour cet espace.")
                self._compter(ctx, jour, 1, reserve, cout_reserve, 0 if tarif else 1)
            try:
                rep = self._transport(FOURNISSEURS[fournisseur], cle,
                                      {"model": modele, "messages": envoi, "max_tokens": sortie_max, **extra},
                                      self.cfg.delai_s)
            except ErreurIA as e:
                if not e.facturable:  # refus net du fournisseur : jetons et coût rendus, la requête reste comptée
                    with self._verrou_de(ctx):
                        self._compter(ctx, jour, 0, -reserve, -cout_reserve)
                raise
        finally:
            self._places.release()

        try:
            message = rep["choices"][0]["message"]
            appels = (message.get("tool_calls") or []) if outils else []
            texte = message.get("content") or ("" if appels else message["content"])
            if not isinstance(texte, str) or not all(
                    isinstance(a["id"], str) and isinstance(a["function"]["name"], str) for a in appels):
                raise TypeError
        except (KeyError, IndexError, TypeError, AttributeError):
            texte = None
        usage = rep.get("usage") if isinstance(rep.get("usage"), dict) else {}
        e, s = usage.get("prompt_tokens"), usage.get("completion_tokens")
        if all(type(x) is int and 0 <= x <= 10_000_000 for x in (e, s)):
            with self._verrou_de(ctx):  # on remplace l'estimation par la mesure
                self._compter(ctx, jour, 0, e + s - reserve, self._cout(tarif, e, s) - cout_reserve)
        else:  # pas de mesure : l'estimation reste comptée
            e, s = entree, sortie_max
        if texte is None:
            raise ErreurIA(502, "reponse_invalide", "Réponse du fournisseur illisible.")
        return {**({"appels": appels[:16]} if outils or suite else {}), "reponse": texte, "modele": nom, "tache": tache, "jetons_entree": e, "jetons_sortie": s,
                "cout_estime_usd": round(self._cout(tarif, e, s), 6) if tarif else None}

    def etat(self, ctx) -> dict:
        """Jamais les clés, ni même un morceau : seulement « configurée ou non »."""
        cles = self._lire(ctx, _CHEMIN_CLES, {})
        return {"fournisseurs": {f: f in cles for f in FOURNISSEURS}, "reglages": self.reglages(ctx),
                "consommation": self.consommation(ctx)}

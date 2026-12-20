"""
H.A.P.P.Y. REBIRTH -- Phase 7.2 : API de la plateforme.

API HTTP/JSON AUTHENTIFIÉE, séparée du serveur local (happy_serveur.py). Bibliothèque standard seule.

  - Aucun lien avec l'API du poste : ce module n'importe ni happy.py, ni happy_serveur.py, ni happy_mobile.py,
    et sa table de routes est FERMÉE (/api/v1/... uniquement : tout le reste est refusé).
  - Chaque requête (sauf /sante et la connexion) exige « Authorization: Bearer <jeton> ». Le contexte
    (utilisateur, espace, rôle) vient de la SESSION côté serveur ; un espace_id envoyé par le client
    (en-tête, paramètre, corps) n'a aucun effet.
  - Pas de cookie : pas de CSRF. CORS : liste blanche explicite d'origines, jamais « * ».
  - Limites : tentatives de connexion (par adresse et par identifiant), requêtes par session et par adresse,
    taille des corps, quota de stockage par espace, connexions simultanées (scrypt est coûteux en mémoire).
  - Erreurs uniformes {"erreur": {"code", "message"}} ; une erreur interne ne montre jamais de trace.
  - Journal d'audit en lignes JSON : jamais de mot de passe, de jeton, d'identifiant saisi ni de contenu.

Routes (préfixe /api/v1) :
    GET    /sante                             sans authentification : {"ok": true}
    POST   /session                           {identifiant, mot_de_passe, espace_id[, duree_s]} -> jeton
    DELETE /session                           révoque la session courante
    GET    /moi                               utilisateur, espace, rôle, expiration
    GET    /documents/{collection}            identifiants
    POST   /documents/{collection}            {"donnees": ...} -> {"id"}
    GET|PUT|DELETE /documents/{collection}/{id}
    GET    /fichiers?dossier=x                noms
    GET|PUT|DELETE /fichiers/{chemin}         contenu brut (PUT : octets du corps)
    GET    /ia/etat                           fournisseurs configurés, réglages, consommation   (7.3)
    PUT    /ia/reglages                       modèles, tarifs, limites (propriétaire)
    PUT|DELETE /ia/cles/{fournisseur}         {"cle": ...} (propriétaire ; jamais relue)
    POST   /ia/discussion                     {"messages": [...]} -> réponse

    GET|POST /conversations  ;  GET|DELETE /conversations/{id}                     (7.4)
    POST   /conversations/{id}/messages       {"texte", "pieces_jointes": [ids]}
    GET|POST /souvenirs      ;  DELETE /souvenirs/{id}
    GET    /pieces-jointes   ;  POST /pieces-jointes?nom=x (octets)  ;  GET|DELETE /pieces-jointes/{id}
    GET|POST /missions       ;  GET|DELETE /missions/{id}  ;  POST /missions/{id}/annuler|relancer

    GET    /outils           ;  PUT /outils/reglages {"actifs": [], "validation": []}   (7.5)
    GET    /approbations     ;  POST /approbations/{id}/accepter|refuser

Les dossiers internes « docs », « ia » et « pj » de l'espace ne sont PAS accessibles par /fichiers.

Limites assumées : les compteurs de limitation sont en mémoire d'UN processus (un frein, pas une garantie
distribuée) ; l'inscription publique n'existe pas encore ; HTTPS est assuré par le serveur frontal
(proxy inverse) : ce serveur écoute en local par défaut et refuse une autre adresse sans demande explicite.
"""
import dataclasses
import hashlib
import ipaddress
import json
import os
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

import happy_plateforme as pf

PREFIXE = "/api/v1"


@dataclasses.dataclass(frozen=True)
class ConfigApi:
    quota_espace_octets: int = 500 * 1024 * 1024
    max_corps: int = 8 * 1024 * 1024
    requetes_par_minute_session: int = 120
    requetes_par_minute_adresse: int = 600
    echecs_connexion_adresse: int = 20        # par fenêtre
    echecs_connexion_identifiant: int = 10    # par fenêtre
    fenetre_echecs_s: int = 900
    connexions_simultanees: int = 4           # calculs scrypt en parallèle
    origines_autorisees: tuple = ()           # ex. ("https://happy.example") ; jamais "*"
    hotes_autorises: tuple = ()               # vide = pas de contrôle de l'en-tête Host
    en_tete_adresse: str = ""                 # ex. "cf-connecting-ip" derrière un proxy de confiance
    chemin_audit: str = ""                    # vide = pas de journal


# --------------------------------------------------------------------------------------------------
# Réponses et erreurs
# --------------------------------------------------------------------------------------------------

@dataclasses.dataclass
class Reponse:
    statut: int
    corps: bytes = b""
    type: str = "application/json; charset=utf-8"
    en_tetes: dict = dataclasses.field(default_factory=dict)

    def json(self):
        return json.loads(self.corps.decode("utf-8")) if self.corps else None


class ErreurHttp(Exception):
    def __init__(self, statut, code, message, en_tetes=None):
        super().__init__(code)
        self.statut, self.code, self.message, self.en_tetes = statut, code, message, en_tetes or {}


def _json(statut, objet, en_tetes=None) -> Reponse:
    return Reponse(statut, json.dumps(objet, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                   en_tetes=en_tetes or {})


_CORRESPONDANCE = (  # (exception plateforme, statut, code, message fixe) : jamais de texte venu du client
    (pf.AuthentificationRefusee, 401, "connexion_refusee", "Connexion refusée."),
    (pf.SessionInvalide, 401, "non_authentifie", "Authentification requise ou session expirée."),
    (pf.ContexteManquant, 401, "non_authentifie", "Authentification requise ou session expirée."),
    (pf.AccesRefuse, 403, "interdit", "Action non autorisée."),
    (pf.RessourceIntrouvable, 404, "introuvable", "Introuvable."),
    (pf.IdentifiantInvalide, 404, "introuvable", "Introuvable."),
    (pf.CheminInterdit, 400, "chemin_invalide", "Chemin invalide."),
    (pf.ConflitIdentite, 409, "conflit", "Conflit."),
    (pf.DonneesInvalides, 422, "donnees_invalides", "Données invalides."),
)


# --------------------------------------------------------------------------------------------------
# Limitation (fenêtre glissante, en mémoire)
# --------------------------------------------------------------------------------------------------

class Limiteur:
    def __init__(self, maximum: int, fenetre_s: float):
        self.maximum, self.fenetre = maximum, fenetre_s
        self._t = {}
        self._verrou = threading.Lock()

    def _purger(self, cle, maintenant):
        liste = [t for t in self._t.get(cle, ()) if maintenant - t < self.fenetre]
        if liste:
            self._t[cle] = liste
        else:
            self._t.pop(cle, None)
        return liste

    def atteint(self, cle) -> bool:
        with self._verrou:
            return len(self._purger(cle, pf._maintenant())) >= self.maximum

    def compter(self, cle) -> bool:
        """Enregistre un événement ; renvoie True si la limite est DÉPASSÉE (l'événement n'est alors pas gardé)."""
        with self._verrou:
            maintenant = pf._maintenant()
            liste = self._purger(cle, maintenant)
            if len(liste) >= self.maximum:
                return True
            if len(self._t) > 20000:  # borne mémoire : on repart de zéro plutôt que de grossir sans fin
                self._t.clear()
            self._t.setdefault(cle, []).append(maintenant)
            return False

    def attente(self, cle) -> int:
        with self._verrou:
            liste = self._purger(cle, pf._maintenant())
            return max(1, int(self.fenetre - (pf._maintenant() - liste[0]))) if liste else 1


class Audit:
    """Journal JSON lignes : évènements et identifiants techniques seulement."""

    def __init__(self, chemin: str):
        self._chemin, self._verrou = chemin, threading.Lock()
        if chemin:
            os.makedirs(os.path.dirname(os.path.abspath(chemin)), mode=0o700, exist_ok=True)

    def ecrire(self, evenement: str, **champs):
        if not self._chemin:
            return
        ligne = json.dumps({"t": round(pf._maintenant(), 3), "evt": evenement, **champs}, ensure_ascii=False)
        with self._verrou, open(self._chemin, "a", encoding="utf-8") as f:
            f.write(ligne + "\n")


def _empreinte(texte: str) -> str:
    return hashlib.sha256(str(texte).encode("utf-8")).hexdigest()[:12]


# --------------------------------------------------------------------------------------------------
# L'API (logique pure : testable sans réseau)
# --------------------------------------------------------------------------------------------------

class ApiPlateforme:
    def __init__(self, registre: pf.RegistreIdentite, stockage: pf.StockageEspace, config: ConfigApi = None,
                 ia=None, memoire=None, missions=None, orchestrateur=None):
        self.orchestrateur = orchestrateur  # happy_plateforme_outils (7.5)
        self.memoire, self.missions = memoire, missions  # happy_plateforme_memoire (7.4)
        self.registre, self.stockage, self.ia = registre, stockage, ia  # ia : happy_plateforme_ia.CoeurIA
        self.docs = pf.MagasinDocuments(stockage)
        self.cfg = config or ConfigApi()
        self.audit = Audit(self.cfg.chemin_audit)
        self._lim_adresse = Limiteur(self.cfg.requetes_par_minute_adresse, 60)
        self._lim_session = Limiteur(self.cfg.requetes_par_minute_session, 60)
        self._echecs_adresse = Limiteur(self.cfg.echecs_connexion_adresse, self.cfg.fenetre_echecs_s)
        self._echecs_ident = Limiteur(self.cfg.echecs_connexion_identifiant, self.cfg.fenetre_echecs_s)
        self._connexions = threading.BoundedSemaphore(self.cfg.connexions_simultanees)

    # -- point d'entrée -------------------------------------------------------------------------

    def traiter(self, methode: str, url: str, en_tetes: dict, corps: bytes = b"", ip: str = "?") -> Reponse:
        """en_tetes : noms en minuscules. Ne lève jamais : toute erreur devient une Reponse JSON."""
        origine = self._origine_ok(en_tetes)
        try:
            rep = self._traiter(methode.upper(), url, en_tetes, corps, ip, origine)
        except ErreurHttp as e:
            rep = _json(e.statut, {"erreur": {"code": e.code, "message": e.message}}, e.en_tetes)
        except pf.ErreurPlateforme as e:
            if hasattr(e, "statut"):  # ErreurIA : code et message fixes
                return self._entetes_securite(
                    _json(e.statut, {"erreur": {"code": e.code, "message": e.message}}), origine, en_tetes)
            for classe, statut, code, message in _CORRESPONDANCE:
                if isinstance(e, classe):
                    rep = _json(statut, {"erreur": {"code": code, "message": message}},
                                {"WWW-Authenticate": "Bearer"} if statut == 401 else {})
                    break
            else:
                rep = self._erreur_interne(ip)
        except Exception:  # noqa: BLE001 -- rien ne doit sortir en clair
            rep = self._erreur_interne(ip)
        return self._entetes_securite(rep, origine, en_tetes)

    def _erreur_interne(self, ip):
        incident = secrets.token_hex(6)
        self.audit.ecrire("erreur_interne", incident=incident, ip=ip)
        return _json(500, {"erreur": {"code": "erreur_interne",
                                      "message": "Erreur interne. Référence : " + incident}})

    # -- enveloppe commune -----------------------------------------------------------------------

    def _origine_ok(self, en_tetes):
        origine = en_tetes.get("origin", "")
        return origine if origine and origine in self.cfg.origines_autorisees and origine != "*" else ""

    @staticmethod
    def _entetes_securite(rep: Reponse, origine: str, en_tetes_requete: dict) -> Reponse:
        rep.en_tetes.update({"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                             "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
                             "Referrer-Policy": "no-referrer"})
        if origine:
            rep.en_tetes.update({"Access-Control-Allow-Origin": origine, "Vary": "Origin"})
        return rep

    def _adresse(self, en_tetes, ip):
        brute = en_tetes.get(self.cfg.en_tete_adresse.lower(), "") if self.cfg.en_tete_adresse else ""
        try:
            return str(ipaddress.ip_address(brute.strip())) if brute else ip
        except ValueError:
            return ip

    def _traiter(self, methode, url, en_tetes, corps, ip, origine) -> Reponse:
        ip = self._adresse(en_tetes, ip)
        if self.cfg.hotes_autorises:
            hote = en_tetes.get("host", "").lower()
            if hote not in self.cfg.hotes_autorises and hote.rsplit(":", 1)[0] not in self.cfg.hotes_autorises:
                raise ErreurHttp(400, "hote_refuse", "Hôte non autorisé.")
        if self._lim_adresse.compter(ip):
            raise ErreurHttp(429, "trop_de_requetes", "Trop de requêtes.",
                             {"Retry-After": str(self._lim_adresse.attente(ip))})
        morceaux = urlsplit(url)
        chemin, requete = morceaux.path, parse_qs(morceaux.query)
        if not chemin.startswith(PREFIXE + "/"):
            raise ErreurHttp(404, "introuvable", "Introuvable.")  # table de routes fermée
        route = chemin[len(PREFIXE):]

        if methode == "OPTIONS":  # pré-vérification CORS : uniquement pour une origine autorisée
            if not origine:
                raise ErreurHttp(403, "origine_refusee", "Origine non autorisée.")
            return Reponse(204, b"", en_tetes={"Access-Control-Allow-Methods": "GET, POST, PUT, DELETE",
                                               "Access-Control-Allow-Headers": "Authorization, Content-Type",
                                               "Access-Control-Max-Age": "600"})
        if len(corps) > self.cfg.max_corps:
            raise ErreurHttp(413, "corps_trop_gros", "Corps trop gros.")

        if route == "/sante":
            self._methodes(methode, "GET")
            return _json(200, {"ok": True})
        if route == "/session" and methode == "POST":
            return self._connexion(en_tetes, corps, ip)

        ctx = self._authentifier(en_tetes)
        if self._lim_session.compter(ctx.session_id):
            raise ErreurHttp(429, "trop_de_requetes", "Trop de requêtes.",
                             {"Retry-After": str(self._lim_session.attente(ctx.session_id))})
        segments = [unquote(s) for s in route.strip("/").split("/")] if route.strip("/") else []
        if route == "/session":
            self._methodes(methode, "DELETE")
            self.registre.revoquer_session(ctx.session_id)
            self.audit.ecrire("deconnexion", ip=ip, usr=ctx.utilisateur_id, esp=ctx.espace_id)
            return Reponse(204)
        if route == "/moi":
            self._methodes(methode, "GET")
            return _json(200, {"utilisateur_id": ctx.utilisateur_id, "espace_id": ctx.espace_id,
                               "role": ctx.role, "expire_a": ctx.expire_a})
        if segments and segments[0] == "documents" and len(segments) in (2, 3):
            return self._documents(methode, ctx, segments[1:], en_tetes, corps, ip)
        if self.memoire and segments and segments[0] in ("conversations", "souvenirs", "pieces-jointes"):
            return self._memoire(methode, ctx, segments, requete, en_tetes, corps, ip)
        if self.missions and segments and segments[0] == "missions":
            return self._missions(methode, ctx, segments[1:], en_tetes, corps, ip)
        if self.orchestrateur and segments and segments[0] in ("outils", "approbations"):
            return self._outils(methode, ctx, segments, en_tetes, corps)
        if segments and segments[0] == "ia" and self.ia:
            return self._ia(methode, ctx, segments[1:], en_tetes, corps, ip)
        if segments and segments[0] == "fichiers":
            return self._fichiers(methode, ctx, route, requete, corps, ip)
        raise ErreurHttp(404, "introuvable", "Introuvable.")

    @staticmethod
    def _methodes(methode, *permises):
        if methode not in permises:
            raise ErreurHttp(405, "methode_interdite", "Méthode non permise.", {"Allow": ", ".join(permises)})

    # -- authentification -------------------------------------------------------------------------

    def _authentifier(self, en_tetes) -> pf.ContexteRequete:
        m = re.fullmatch(r"Bearer ([A-Za-z0-9_\-]{20,200})", en_tetes.get("authorization", ""))
        if not m:
            raise pf.SessionInvalide("jeton absent")
        return self.registre.contexte_pour(m.group(1))

    def _connexion(self, en_tetes, corps, ip) -> Reponse:
        donnees = self._json_objet(en_tetes, corps)
        identifiant, mdp, espace = donnees.get("identifiant"), donnees.get("mot_de_passe"), donnees.get("espace_id")
        cle_ident = _empreinte(str(identifiant or "").strip().lower())
        for lim, cle in ((self._echecs_adresse, ip), (self._echecs_ident, cle_ident)):
            if lim.atteint(cle):
                self.audit.ecrire("connexion_bloquee", ip=ip, ident=cle_ident)
                raise ErreurHttp(429, "trop_de_tentatives", "Trop de tentatives. Réessaie plus tard.",
                                 {"Retry-After": str(lim.attente(cle))})
        if not self._connexions.acquire(timeout=2):  # scrypt consomme ~32 Mio : on borne le parallélisme
            raise ErreurHttp(503, "occupe", "Service occupé, réessaie dans un instant.", {"Retry-After": "2"})
        try:
            duree = donnees.get("duree_s", pf.SESSION_DUREE_DEFAUT_S)
            if isinstance(duree, bool) or not isinstance(duree, int):
                duree = pf.SESSION_DUREE_DEFAUT_S
            session = self.registre.ouvrir_session(identifiant, mdp, espace, duree)
        except pf.AuthentificationRefusee:
            self._echecs_adresse.compter(ip)
            self._echecs_ident.compter(cle_ident)
            self.audit.ecrire("connexion_echec", ip=ip, ident=cle_ident)
            raise
        finally:
            self._connexions.release()
        self.audit.ecrire("connexion_ok", ip=ip, ident=cle_ident, esp=espace, ses=session.session_id)
        return _json(201, {"jeton": session.jeton, "session_id": session.session_id,
                           "espace_id": espace, "expire_a": session.expire_a})

    # -- corps ---------------------------------------------------------------------------------------

    @staticmethod
    def _json_objet(en_tetes, corps) -> dict:
        if not en_tetes.get("content-type", "").lower().startswith("application/json"):
            raise ErreurHttp(415, "type_non_supporte", "Content-Type application/json requis.")
        try:
            donnees = json.loads(corps.decode("utf-8"))
        except (ValueError, RecursionError):
            raise ErreurHttp(400, "json_invalide", "JSON illisible.") from None
        if not isinstance(donnees, dict):
            raise ErreurHttp(400, "json_invalide", "Un objet JSON est attendu.")
        return donnees

    def _quota(self, ctx, octets: int):
        if octets and self.stockage.octets_utilises(ctx) + octets > self.cfg.quota_espace_octets:
            raise ErreurHttp(413, "quota_depasse", "Espace de stockage plein.")

    # -- documents ---------------------------------------------------------------------------------

    def _documents(self, methode, ctx, segments, en_tetes, corps, ip) -> Reponse:
        collection = segments[0]
        if collection not in pf.COLLECTIONS:
            raise ErreurHttp(404, "introuvable", "Introuvable.")
        if len(segments) == 1:
            self._methodes(methode, "GET", "POST")
            if methode == "GET":
                return _json(200, {"ids": self.docs.lister(ctx, collection)})
            donnees = self._json_objet(en_tetes, corps)
            if "donnees" not in donnees:
                raise ErreurHttp(422, "donnees_invalides", "Champ « donnees » manquant.")
            self._quota(ctx, len(corps))
            doc = self.docs.creer(ctx, collection, donnees["donnees"])
            self.audit.ecrire("document_cree", usr=ctx.utilisateur_id, esp=ctx.espace_id, col=collection, doc=doc)
            return _json(201, {"id": doc})
        doc = segments[1]
        self._methodes(methode, "GET", "PUT", "DELETE")
        if methode == "GET":
            return _json(200, {"id": doc, "donnees": self.docs.lire(ctx, collection, doc)})
        if methode == "PUT":
            donnees = self._json_objet(en_tetes, corps)
            if "donnees" not in donnees:
                raise ErreurHttp(422, "donnees_invalides", "Champ « donnees » manquant.")
            self._quota(ctx, len(corps))
            self.docs.mettre_a_jour(ctx, collection, doc, donnees["donnees"])
            return Reponse(204)
        self.docs.supprimer(ctx, collection, doc)
        self.audit.ecrire("document_supprime", usr=ctx.utilisateur_id, esp=ctx.espace_id, col=collection, doc=doc)
        return Reponse(204)

    # -- IA (7.3) ------------------------------------------------------------------------------------

    def _ia(self, methode, ctx, segments, en_tetes, corps, ip) -> Reponse:
        qui = {"usr": ctx.utilisateur_id, "esp": ctx.espace_id}
        if segments == ["etat"]:
            self._methodes(methode, "GET")
            return _json(200, self.ia.etat(ctx))
        if segments == ["reglages"]:
            self._methodes(methode, "PUT")
            self.ia.definir_reglages(ctx, self._json_objet(en_tetes, corps))
            self.audit.ecrire("ia_reglages", **qui)
            return Reponse(204)
        if len(segments) == 2 and segments[0] == "cles":
            self._methodes(methode, "PUT", "DELETE")
            if methode == "PUT":
                self._quota(ctx, len(corps))
                self.ia.definir_cle(ctx, segments[1], self._json_objet(en_tetes, corps).get("cle"))
            else:
                self.ia.effacer_cle(ctx, segments[1])
            self.audit.ecrire("ia_cle_ecrite" if methode == "PUT" else "ia_cle_effacee", **qui)
            return Reponse(204)
        if segments == ["discussion"]:
            self._methodes(methode, "POST")
            self._quota(ctx, 4096)  # le compteur de consommation doit pouvoir s'écrire
            rep = self.ia.discuter(ctx, self._json_objet(en_tetes, corps).get("messages"))
            self.audit.ecrire("ia_appel", modele=rep["modele"], entree=rep["jetons_entree"],
                              sortie=rep["jetons_sortie"], **qui)
            return _json(200, rep)
        raise ErreurHttp(404, "introuvable", "Introuvable.")

    # -- mémoire et missions (7.4) -----------------------------------------------------------------

    def _memoire(self, methode, ctx, segments, requete, en_tetes, corps, ip) -> Reponse:
        m, genre, reste = self.memoire, segments[0], segments[1:]
        qui = {"usr": ctx.utilisateur_id, "esp": ctx.espace_id}
        if not reste:
            self._methodes(methode, "GET", "POST")
            if methode == "GET":
                liste = {"conversations": m.conversations, "souvenirs": m.souvenirs, "pieces-jointes": m.pieces}[genre]
                return _json(200, {"elements": liste(ctx)})
            self._quota(ctx, len(corps))
            if genre == "pieces-jointes":
                ident = m.ajouter_piece(ctx, (requete.get("nom") or [""])[0], corps)
            elif genre == "souvenirs":
                ident = m.ajouter_souvenir(ctx, self._json_objet(en_tetes, corps).get("texte"))
            else:
                ident = m.creer_conversation(ctx, self._json_objet(en_tetes, corps).get("titre"))
            self.audit.ecrire("memoire_creee", genre=genre, doc=ident, **qui)
            return _json(201, {"id": ident})
        ident = reste[0]
        if genre == "conversations" and reste[1:] == ["messages"]:
            self._methodes(methode, "POST")
            donnees = self._json_objet(en_tetes, corps)
            self._quota(ctx, len(corps) + 100_000)  # la question ET la réponse seront écrites
            rep = m.envoyer(ctx, ident, donnees.get("texte"), donnees.get("pieces_jointes"))
            self.audit.ecrire("ia_appel", modele=rep["modele"], entree=rep["jetons_entree"],
                              sortie=rep["jetons_sortie"], **qui)
            return _json(200, rep)
        if len(reste) != 1:
            raise ErreurHttp(404, "introuvable", "Introuvable.")
        if genre == "souvenirs":
            self._methodes(methode, "DELETE")
            m.docs.supprimer(ctx, "souvenirs", ident)
        elif genre == "conversations":
            self._methodes(methode, "GET", "DELETE")
            if methode == "GET":
                return _json(200, m.conversation(ctx, ident))
            m.supprimer_conversation(ctx, ident)
        else:
            self._methodes(methode, "GET", "DELETE")
            if methode == "GET":
                _, contenu = m.lire_piece(ctx, ident)
                return Reponse(200, contenu, "application/octet-stream",
                               {"Content-Disposition": 'attachment; filename="piece"'})
            m.supprimer_piece(ctx, ident)
        self.audit.ecrire("memoire_supprimee", genre=genre, doc=ident, **qui)
        return Reponse(204)

    def _missions(self, methode, ctx, reste, en_tetes, corps, ip) -> Reponse:
        qui = {"usr": ctx.utilisateur_id, "esp": ctx.espace_id}
        if not reste:
            self._methodes(methode, "GET", "POST")
            if methode == "GET":
                return _json(200, {"elements": self.missions.lister(ctx)})
            donnees = self._json_objet(en_tetes, corps)
            self._quota(ctx, len(corps))
            ident = self.missions.creer(ctx, donnees.get("titre"), donnees.get("etapes"))
            self.audit.ecrire("mission_creee", doc=ident, **qui)
            return _json(201, {"id": ident})
        if len(reste) == 1:
            self._methodes(methode, "GET", "DELETE")
            if methode == "GET":
                return _json(200, self.missions.lire(ctx, reste[0]))
            self.missions.supprimer(ctx, reste[0])
        elif len(reste) == 2 and reste[1] in ("annuler", "relancer"):
            self._methodes(methode, "POST")
            getattr(self.missions, reste[1])(ctx, reste[0])
        else:
            raise ErreurHttp(404, "introuvable", "Introuvable.")
        self.audit.ecrire("mission_modifiee", doc=reste[0], action=(reste[1:] or ["supprimer"])[0], **qui)
        return Reponse(204)

    # -- outils et validations (7.5) ---------------------------------------------------------------

    def _outils(self, methode, ctx, segments, en_tetes, corps) -> Reponse:
        o, qui = self.orchestrateur, {"usr": ctx.utilisateur_id, "esp": ctx.espace_id}
        if segments == ["outils"]:
            self._methodes(methode, "GET")
            return _json(200, {"elements": o.liste(ctx)})
        if segments == ["outils", "reglages"]:
            self._methodes(methode, "PUT")
            o.definir_reglages(ctx, self._json_objet(en_tetes, corps))
            self.audit.ecrire("outils_reglages", **qui)
            return Reponse(204)
        if segments == ["approbations"]:
            self._methodes(methode, "GET")
            return _json(200, {"elements": o.approbations(ctx)})
        if len(segments) == 3 and segments[0] == "approbations" and segments[2] in ("accepter", "refuser"):
            self._methodes(methode, "POST")
            d = o.decider(ctx, segments[1], segments[2] == "accepter")
            self.audit.ecrire("approbation", doc=d["id"], outil=d["outil"], statut=d["statut"], **qui)
            return _json(200, d)
        raise ErreurHttp(404, "introuvable", "Introuvable.")

    # -- fichiers ------------------------------------------------------------------------------------

    @staticmethod
    def _hors_zones_internes(chemin: str):
        """docs/ (documents, soumis à des rôles) et ia/ (clés, limites, compteurs) ne sont pas des fichiers
        utilisateur. Comparaison sans casse : sous Windows, « DOCS » et « docs » sont le même dossier."""
        if pf._segments_surs(chemin)[0].casefold() in ("docs", "ia", "pj"):
            raise pf.AccesRefuse("zone interne")

    def _fichiers(self, methode, ctx, route, requete, corps, ip) -> Reponse:
        if route.strip("/") == "fichiers":
            self._methodes(methode, "GET")
            dossier = (requete.get("dossier") or [""])[0]
            if dossier:
                self._hors_zones_internes(dossier)
            return _json(200, {"noms": self.stockage.lister(ctx, dossier)})
        chemin = unquote(route[len("/fichiers/"):]) if route.startswith("/fichiers/") else ""
        self._methodes(methode, "GET", "PUT", "DELETE")
        self._hors_zones_internes(chemin)
        if methode == "GET":
            contenu = self.stockage.lire_octets(ctx, chemin)
            return Reponse(200, contenu, "application/octet-stream",
                           {"Content-Disposition": 'attachment; filename="fichier"'})
        if methode == "PUT":
            self._quota(ctx, len(corps))
            self.stockage.ecrire_octets(ctx, chemin, corps)
            self.audit.ecrire("fichier_ecrit", usr=ctx.utilisateur_id, esp=ctx.espace_id, octets=len(corps))
            return Reponse(204)
        self.stockage.supprimer(ctx, chemin)
        self.audit.ecrire("fichier_supprime", usr=ctx.utilisateur_id, esp=ctx.espace_id)
        return Reponse(204)


# --------------------------------------------------------------------------------------------------
# Transport HTTP (fin : toute la logique est dans ApiPlateforme.traiter)
# --------------------------------------------------------------------------------------------------

def _gestionnaire(api: ApiPlateforme):
    class Gestionnaire(BaseHTTPRequestHandler):
        server_version = "HappyPlateforme"
        sys_version = ""
        timeout = 15  # une connexion qui traîne est coupée

        def log_message(self, *a):  # rien sur stderr : adresses et URL sont gérées par le journal d'audit
            pass

        def _repondre(self):
            en_tetes = {k.lower(): v for k, v in self.headers.items()}
            if "transfer-encoding" in en_tetes:
                rep = _json(411, {"erreur": {"code": "longueur_requise", "message": "Content-Length requis."}})
                rep = api._entetes_securite(rep, "", en_tetes)
            else:
                try:
                    longueur = int(en_tetes.get("content-length") or 0)
                except ValueError:
                    longueur = -1
                if longueur < 0 or longueur > api.cfg.max_corps:
                    rep = api._entetes_securite(_json(413 if longueur > 0 else 400, {"erreur": {
                        "code": "corps_trop_gros" if longueur > 0 else "requete_invalide",
                        "message": "Corps refusé."}}), "", en_tetes)
                    self.close_connection = True
                else:
                    corps = self.rfile.read(longueur) if longueur else b""
                    rep = api.traiter(self.command, self.path, en_tetes, corps, self.client_address[0])
            self.send_response(rep.statut)
            if rep.statut not in (204, 304):
                self.send_header("Content-Type", rep.type)
            self.send_header("Content-Length", str(len(rep.corps)))
            for k, v in rep.en_tetes.items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD" and rep.corps:
                self.wfile.write(rep.corps)

        do_GET = do_POST = do_PUT = do_DELETE = do_OPTIONS = _repondre

    return Gestionnaire


def creer_serveur(api: ApiPlateforme, hote: str = "127.0.0.1", port: int = 0, *, exposer: bool = False):
    """Serveur HTTP de la plateforme. Écoute en LOCAL par défaut ; toute autre adresse exige exposer=True
    (à n'utiliser que derrière un proxy HTTPS). Cette fonction ne démarre rien : appeler serve_forever()."""
    try:
        local = ipaddress.ip_address(hote).is_loopback
    except ValueError:
        local = hote == "localhost"
    if not local and not exposer:
        raise ValueError("adresse non locale : passer exposer=True explicitement (derrière un proxy HTTPS)")
    serveur = ThreadingHTTPServer((hote, port), _gestionnaire(api))
    serveur.daemon_threads = True
    return serveur

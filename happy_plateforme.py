"""
H.A.P.P.Y. REBIRTH -- Phase 7.1 : identité et isolation (socle multi-utilisateur).

Module de PLATEFORME, volontairement séparé de l'application locale :
  - il n'importe ni happy.py ni happy_serveur.py, et n'utilise aucun fichier global de l'installation
    (pas de ~/.happy, pas de permissions.json, pas de profils.json) ;
  - il n'ouvre AUCUN port réseau (l'API externe vient en 7.2) ;
  - il n'est lu par aucun module existant : l'application locale se comporte exactement comme avant.

Ce qu'il apporte :
  1. des identifiants d'espace, d'utilisateur, de session et de document non ambigus (préfixe + 32 hex) ;
  2. un ContexteRequete immuable, créé UNIQUEMENT côté serveur après authentification
     (jamais à partir d'un « espace_id » envoyé par le navigateur) ;
  3. un registre d'identité (SQLite) : espaces, utilisateurs, membres, sessions expirables et révocables,
     mots de passe dérivés avec scrypt (jamais en clair), jetons de session stockés sous forme de condensat ;
  4. un stockage par espace qui EXIGE ce contexte, refuse tout chemin hors de l'espace et n'a pas de racine par défaut ;
  5. un magasin de documents (conversations, souvenirs, missions...) où chaque lecture/écriture est vérifiée,
     même quand l'identifiant du document est connu ou deviné ;
  6. une migration explicite et opt-in des données locales vers un espace (rien n'est importé par défaut).

Limite assumée : le sceau du contexte protège contre les erreurs et contre toute donnée venue d'une requête ;
il ne protège pas contre du code hostile déjà exécuté DANS le processus (les plugins non fiables seront
isolés en 7.5). Rien ici ne rend l'application locale multi-utilisateur.
"""
import contextlib
import dataclasses
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import tempfile
import time
import unicodedata

# --------------------------------------------------------------------------------------------------
# Erreurs : messages volontairement génériques (rien qui aide à deviner qu'une ressource existe ailleurs)
# --------------------------------------------------------------------------------------------------


class ErreurPlateforme(Exception):
    """Racine de toutes les erreurs de la plateforme."""


class IdentifiantInvalide(ErreurPlateforme):
    pass


class ContexteManquant(ErreurPlateforme):
    """Pas de contexte de requête valide : tout est refusé."""


class SessionInvalide(ErreurPlateforme):
    """Jeton inconnu, expiré, révoqué, ou compte/espace désactivé (même message dans tous les cas)."""


class AuthentificationRefusee(ErreurPlateforme):
    """Identifiant, mot de passe ou appartenance à l'espace incorrects (même message dans tous les cas)."""


class AccesRefuse(ErreurPlateforme):
    pass


class RessourceIntrouvable(ErreurPlateforme):
    """Inexistante OU appartenant à un autre espace : le message est identique."""


class CheminInterdit(ErreurPlateforme):
    pass


class ConflitIdentite(ErreurPlateforme):
    pass


class DonneesInvalides(ErreurPlateforme):
    pass


# --------------------------------------------------------------------------------------------------
# Identifiants
# --------------------------------------------------------------------------------------------------

PREFIXES = {"espace": "esp_", "utilisateur": "usr_", "session": "ses_", "document": "doc_"}
_MOTIFS = {g: re.compile(re.escape(p) + r"[0-9a-f]{32}") for g, p in PREFIXES.items()}


def nouvel_id(genre: str) -> str:
    """Un identifiant aléatoire (128 bits) : « esp_ » + 32 caractères hexadécimaux minuscules."""
    if genre not in PREFIXES:
        raise IdentifiantInvalide("genre d'identifiant inconnu")
    return PREFIXES[genre] + secrets.token_hex(16)


def valider_id(genre: str, valeur) -> str:
    """Renvoie l'identifiant s'il est EXACTEMENT de la bonne forme ; sinon IdentifiantInvalide."""
    motif = _MOTIFS.get(genre)
    if motif is None or not isinstance(valeur, str) or not motif.fullmatch(valeur):
        raise IdentifiantInvalide(f"identifiant {genre} invalide")
    return valeur


# --------------------------------------------------------------------------------------------------
# Rôles et autorisations
# --------------------------------------------------------------------------------------------------

PROPRIETAIRE, MEMBRE, LECTEUR = "proprietaire", "membre", "lecteur"
ROLES = (PROPRIETAIRE, MEMBRE, LECTEUR)
ACTIONS = ("lire", "ecrire", "supprimer", "administrer")
_MATRICE = {
    PROPRIETAIRE: frozenset(ACTIONS),
    MEMBRE: frozenset({"lire", "ecrire", "supprimer"}),
    LECTEUR: frozenset({"lire"}),
}


def _maintenant() -> float:
    """Horloge unique du module (les tests la remplacent pour simuler l'expiration)."""
    return time.time()


_SCEAU = object()  # seul RegistreIdentite.contexte_pour() le connaît : sans lui, pas de contexte


class ContexteRequete:
    """Qui fait la requête et dans quel espace. Immuable, non copiable, non sérialisable.

    On ne le construit pas soi-même : il sort de RegistreIdentite.contexte_pour(jeton).
    Il expire avec la session ; chaque opération de stockage revérifie son expiration."""
    __slots__ = ("_utilisateur_id", "_espace_id", "_session_id", "_role", "_expire_a")

    def __init_subclass__(cls, **kw):
        raise TypeError("ContexteRequete ne se dérive pas")

    def __init__(self, *, _sceau=None, utilisateur_id, espace_id, session_id, role, expire_a):
        if _sceau is not _SCEAU:
            raise ContexteManquant("un contexte de requête ne se fabrique pas à la main")
        if role not in ROLES:
            raise ContexteManquant("rôle inconnu")
        for nom, valeur in (("_utilisateur_id", valider_id("utilisateur", utilisateur_id)),
                            ("_espace_id", valider_id("espace", espace_id)),
                            ("_session_id", valider_id("session", session_id)),
                            ("_role", role), ("_expire_a", float(expire_a))):
            object.__setattr__(self, nom, valeur)

    utilisateur_id = property(lambda s: s._utilisateur_id)
    espace_id = property(lambda s: s._espace_id)
    session_id = property(lambda s: s._session_id)
    role = property(lambda s: s._role)
    expire_a = property(lambda s: s._expire_a)

    def __setattr__(self, nom, valeur):
        raise AttributeError("ContexteRequete est immuable")

    def __delattr__(self, nom):
        raise AttributeError("ContexteRequete est immuable")

    def __copy__(self):
        return self

    def __deepcopy__(self, memo):
        return self

    def __reduce__(self):
        raise TypeError("ContexteRequete ne se sérialise pas")

    def __repr__(self):
        return f"<ContexteRequete espace={self._espace_id} role={self._role}>"


def exiger_contexte(ctx) -> ContexteRequete:
    """Refus par défaut : sans contexte authentique et encore valide, rien ne passe."""
    if not isinstance(ctx, ContexteRequete):
        raise ContexteManquant("contexte de requête obligatoire")
    if _maintenant() >= ctx.expire_a:
        raise ContexteManquant("contexte expiré")
    return ctx


@dataclasses.dataclass(frozen=True)
class Ressource:
    """Référence à une ressource avec son espace propriétaire."""
    genre: str
    identifiant: str
    espace_id: str


def autoriser(ctx, action: str, ressource: Ressource = None) -> None:
    """Lève AccesRefuse sauf si le rôle permet l'action ET que la ressource est dans l'espace du contexte."""
    exiger_contexte(ctx)
    if action not in ACTIONS or action not in _MATRICE.get(ctx.role, ()):
        raise AccesRefuse("action non autorisée pour ce rôle")
    if ressource is not None and ressource.espace_id != ctx.espace_id:
        raise AccesRefuse("ressource d'un autre espace")


# --------------------------------------------------------------------------------------------------
# Registre d'identité : espaces, utilisateurs, membres, sessions
# --------------------------------------------------------------------------------------------------

SESSION_DUREE_DEFAUT_S = 12 * 3600
SESSION_DUREE_MIN_S = 60
SESSION_DUREE_MAX_S = 30 * 24 * 3600
MDP_MIN, MDP_MAX = 12, 512  # le maximum borne le coût d'un envoi abusif (scrypt est volontairement lent)
_SCRYPT = (2 ** 15, 8, 3)   # N, r, p (recommandation OWASP : N=2^15, r=8, p=3, soit ~32 Mio)
_SCRYPT_MAXMEM = 2 ** 26
_faux_hash = []


def _hacher(mot_de_passe: str, sel: bytes = None, params=_SCRYPT) -> str:
    n, r, p = params
    sel = sel or os.urandom(16)
    h = hashlib.scrypt(mot_de_passe.encode("utf-8"), salt=sel, n=n, r=r, p=p, dklen=32, maxmem=_SCRYPT_MAXMEM)
    return f"scrypt${n}${r}${p}${sel.hex()}${h.hex()}"


def _verifier_mdp(mot_de_passe: str, stocke: str) -> bool:
    try:
        algo, n, r, p, sel, h = stocke.split("$")
        n, r, p = int(n), int(r), int(p)
        if algo != "scrypt" or n > 2 ** 17 or r > 16 or p > 8:
            return False
        recalcule = _hacher(mot_de_passe, bytes.fromhex(sel), (n, r, p)).rsplit("$", 1)[1]
        return hmac.compare_digest(recalcule, h)
    except (ValueError, TypeError):
        return False


def _jeton_hash(jeton: str) -> str:
    return hashlib.sha256(jeton.encode("utf-8")).hexdigest()


def _normaliser_identifiant(valeur) -> str:
    v = unicodedata.normalize("NFKC", str(valeur or "")).strip().lower()
    if not 3 <= len(v) <= 254 or any(ord(c) < 32 or c.isspace() for c in v):
        raise DonneesInvalides("identifiant de connexion invalide (3 à 254 caractères, sans espace)")
    return v


@dataclasses.dataclass(frozen=True)
class SessionOuverte:
    """Ce que reçoit le client après connexion. Le jeton n'apparaît jamais dans repr()."""
    jeton: str = dataclasses.field(repr=False)
    session_id: str
    expire_a: float


class RegistreIdentite:
    """Registre SQLite des identités. Les méthodes d'administration (création d'espace, d'utilisateur,
    ajout de membre) sont des opérations de CONFIANCE : l'API publique (7.2) ne les exposera qu'après
    sa propre vérification. Les jetons ne sont jamais stockés, seulement leur SHA-256."""

    def __init__(self, chemin_db: str):
        self._chemin = os.path.abspath(chemin_db)
        os.makedirs(os.path.dirname(self._chemin), mode=0o700, exist_ok=True)
        with self._cx() as cx:
            cx.executescript("""
                CREATE TABLE IF NOT EXISTS espaces(
                    id TEXT PRIMARY KEY, nom TEXT NOT NULL, cree_a REAL NOT NULL, actif INTEGER NOT NULL DEFAULT 1);
                CREATE TABLE IF NOT EXISTS utilisateurs(
                    id TEXT PRIMARY KEY, identifiant TEXT NOT NULL UNIQUE, mdp TEXT NOT NULL,
                    cree_a REAL NOT NULL, actif INTEGER NOT NULL DEFAULT 1);
                CREATE TABLE IF NOT EXISTS membres(
                    espace_id TEXT NOT NULL REFERENCES espaces(id), utilisateur_id TEXT NOT NULL REFERENCES utilisateurs(id),
                    role TEXT NOT NULL CHECK(role IN ('proprietaire','membre','lecteur')),
                    PRIMARY KEY(espace_id, utilisateur_id));
                CREATE TABLE IF NOT EXISTS sessions(
                    id TEXT PRIMARY KEY, utilisateur_id TEXT NOT NULL REFERENCES utilisateurs(id),
                    espace_id TEXT NOT NULL REFERENCES espaces(id), jeton_hash TEXT NOT NULL UNIQUE,
                    cree_a REAL NOT NULL, expire_a REAL NOT NULL, revoquee INTEGER NOT NULL DEFAULT 0);
            """)
        with contextlib.suppress(OSError):
            os.chmod(self._chemin, 0o600)

    @contextlib.contextmanager
    def _cx(self):
        cx = sqlite3.connect(self._chemin, timeout=10)
        try:
            cx.execute("PRAGMA foreign_keys=ON")
            with cx:  # transaction : validée si tout va bien, annulée sinon
                yield cx
        finally:
            cx.close()

    # -- administration (opérations de confiance) ------------------------------------------------

    def creer_espace(self, nom: str) -> str:
        nom = str(nom or "").strip()
        if not 1 <= len(nom) <= 80:
            raise DonneesInvalides("nom d'espace invalide (1 à 80 caractères)")
        espace_id = nouvel_id("espace")
        with self._cx() as cx:
            cx.execute("INSERT INTO espaces(id, nom, cree_a) VALUES(?,?,?)", (espace_id, nom, _maintenant()))
        return espace_id

    def creer_utilisateur(self, identifiant: str, mot_de_passe: str) -> str:
        ident = _normaliser_identifiant(identifiant)
        if not isinstance(mot_de_passe, str) or not MDP_MIN <= len(mot_de_passe) <= MDP_MAX:
            raise DonneesInvalides(f"mot de passe invalide ({MDP_MIN} à {MDP_MAX} caractères)")
        usr = nouvel_id("utilisateur")
        mdp = _hacher(mot_de_passe)
        try:
            with self._cx() as cx:
                cx.execute("INSERT INTO utilisateurs(id, identifiant, mdp, cree_a) VALUES(?,?,?,?)",
                           (usr, ident, mdp, _maintenant()))
        except sqlite3.IntegrityError:
            raise ConflitIdentite("identifiant déjà utilisé") from None
        return usr

    def ajouter_membre(self, espace_id: str, utilisateur_id: str, role: str) -> None:
        valider_id("espace", espace_id)
        valider_id("utilisateur", utilisateur_id)
        if role not in ROLES:
            raise DonneesInvalides("rôle inconnu")
        try:
            with self._cx() as cx:
                cx.execute("INSERT OR REPLACE INTO membres(espace_id, utilisateur_id, role) VALUES(?,?,?)",
                           (espace_id, utilisateur_id, role))
        except sqlite3.IntegrityError:
            raise DonneesInvalides("espace ou utilisateur inconnu") from None

    def retirer_membre(self, espace_id: str, utilisateur_id: str) -> None:
        """Retire l'accès ET révoque les sessions de cet utilisateur dans cet espace."""
        valider_id("espace", espace_id)
        valider_id("utilisateur", utilisateur_id)
        with self._cx() as cx:
            cx.execute("DELETE FROM membres WHERE espace_id=? AND utilisateur_id=?", (espace_id, utilisateur_id))
            cx.execute("UPDATE sessions SET revoquee=1 WHERE espace_id=? AND utilisateur_id=?",
                       (espace_id, utilisateur_id))

    def desactiver_utilisateur(self, utilisateur_id: str) -> None:
        valider_id("utilisateur", utilisateur_id)
        with self._cx() as cx:
            cx.execute("UPDATE utilisateurs SET actif=0 WHERE id=?", (utilisateur_id,))
            cx.execute("UPDATE sessions SET revoquee=1 WHERE utilisateur_id=?", (utilisateur_id,))

    def desactiver_espace(self, espace_id: str) -> None:
        valider_id("espace", espace_id)
        with self._cx() as cx:
            cx.execute("UPDATE espaces SET actif=0 WHERE id=?", (espace_id,))
            cx.execute("UPDATE sessions SET revoquee=1 WHERE espace_id=?", (espace_id,))

    # -- sessions ------------------------------------------------------------------------------------

    def ouvrir_session(self, identifiant: str, mot_de_passe: str, espace_id: str,
                       duree_s: int = SESSION_DUREE_DEFAUT_S) -> SessionOuverte:
        """Authentifie et ouvre une session LIÉE à un espace. Échec : toujours AuthentificationRefusee,
        sans dire si c'est l'identifiant, le mot de passe ou l'appartenance qui a échoué."""
        try:
            ident = _normaliser_identifiant(identifiant)
            valider_id("espace", espace_id)
            if not isinstance(mot_de_passe, str) or not 1 <= len(mot_de_passe) <= MDP_MAX:
                raise ValueError
        except (ErreurPlateforme, ValueError):
            raise AuthentificationRefusee("connexion refusée") from None
        with self._cx() as cx:
            ligne = cx.execute("SELECT id, mdp, actif FROM utilisateurs WHERE identifiant=?", (ident,)).fetchone()
            role = None
            if ligne:
                r = cx.execute("SELECT m.role FROM membres m JOIN espaces e ON e.id=m.espace_id "
                               "WHERE m.espace_id=? AND m.utilisateur_id=? AND e.actif=1",
                               (espace_id, ligne[0])).fetchone()
                role = r[0] if r else None
        if not _faux_hash:  # même durée de calcul que l'utilisateur existe ou non
            _faux_hash.append(_hacher("utilisateur-inexistant"))
        mdp_ok = _verifier_mdp(mot_de_passe, ligne[1] if ligne else _faux_hash[0])
        if not (ligne and mdp_ok and ligne[2] == 1 and role):
            raise AuthentificationRefusee("connexion refusée")
        duree = max(SESSION_DUREE_MIN_S, min(int(duree_s), SESSION_DUREE_MAX_S))
        jeton = "hps_" + secrets.token_urlsafe(32)
        sid = nouvel_id("session")
        maintenant = _maintenant()
        with self._cx() as cx:
            cx.execute("INSERT INTO sessions(id, utilisateur_id, espace_id, jeton_hash, cree_a, expire_a) "
                       "VALUES(?,?,?,?,?,?)", (sid, ligne[0], espace_id, _jeton_hash(jeton), maintenant, maintenant + duree))
        return SessionOuverte(jeton=jeton, session_id=sid, expire_a=maintenant + duree)

    def contexte_pour(self, jeton) -> ContexteRequete:
        """LE point d'entrée de chaque requête : jeton -> contexte, ou SessionInvalide.
        Le rôle est relu à chaque appel : retirer un membre ou changer son rôle agit tout de suite."""
        if not isinstance(jeton, str) or not jeton.startswith("hps_") or not 20 <= len(jeton) <= 200:
            raise SessionInvalide("session invalide")
        maintenant = _maintenant()
        with self._cx() as cx:
            ligne = cx.execute(
                "SELECT s.id, s.utilisateur_id, s.espace_id, s.expire_a, m.role "
                "FROM sessions s "
                "JOIN utilisateurs u ON u.id=s.utilisateur_id AND u.actif=1 "
                "JOIN espaces e ON e.id=s.espace_id AND e.actif=1 "
                "JOIN membres m ON m.espace_id=s.espace_id AND m.utilisateur_id=s.utilisateur_id "
                "WHERE s.jeton_hash=? AND s.revoquee=0 AND s.expire_a>?", (_jeton_hash(jeton), maintenant)).fetchone()
        if not ligne:
            raise SessionInvalide("session invalide")
        return ContexteRequete(_sceau=_SCEAU, session_id=ligne[0], utilisateur_id=ligne[1],
                               espace_id=ligne[2], expire_a=ligne[3], role=ligne[4])

    def contexte_mission(self, espace_id: str, utilisateur_id: str, duree_s: int = 600) -> ContexteRequete:
        """7.4 : contexte court pour une mission en arrière-plan. Opération de CONFIANCE (jamais à partir
        d'une requête) : le compte, l'espace et le rôle sont relus en base à chaque appel."""
        valider_id("espace", espace_id)
        valider_id("utilisateur", utilisateur_id)
        with self._cx() as cx:
            ligne = cx.execute(
                "SELECT m.role FROM membres m "
                "JOIN utilisateurs u ON u.id=m.utilisateur_id AND u.actif=1 "
                "JOIN espaces e ON e.id=m.espace_id AND e.actif=1 "
                "WHERE m.espace_id=? AND m.utilisateur_id=?", (espace_id, utilisateur_id)).fetchone()
        if not ligne:
            raise SessionInvalide("droits retirés")
        return ContexteRequete(_sceau=_SCEAU, session_id=nouvel_id("session"), utilisateur_id=utilisateur_id,
                               espace_id=espace_id, expire_a=_maintenant() + max(60, min(int(duree_s), 3600)),
                               role=ligne[0])

    def revoquer_session(self, session_id: str) -> None:
        valider_id("session", session_id)
        with self._cx() as cx:
            cx.execute("UPDATE sessions SET revoquee=1 WHERE id=?", (session_id,))

    def purger_sessions_expirees(self) -> int:
        with self._cx() as cx:
            return cx.execute("DELETE FROM sessions WHERE expire_a<=? OR revoquee=1", (_maintenant(),)).rowcount


# --------------------------------------------------------------------------------------------------
# Stockage par espace
# --------------------------------------------------------------------------------------------------

MAX_FICHIER_OCTETS = 50 * 1024 * 1024
_MAX_CHEMIN, _MAX_SEGMENT = 240, 120
_RESERVES_WINDOWS = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def _segments_surs(chemin) -> list:
    """Découpe un chemin RELATIF logique (séparateur « / » uniquement) ou lève CheminInterdit.
    Refuse : absolu, « .. », lecteur Windows, antislash, caractères de contrôle, noms réservés Windows."""
    if not isinstance(chemin, str) or not chemin:
        raise CheminInterdit("chemin invalide")
    chemin = unicodedata.normalize("NFKC", chemin)  # « ．． » ou « ／ » pleine chasse deviennent « .. » ou « / »
    if len(chemin) > _MAX_CHEMIN or chemin.startswith("/"):
        raise CheminInterdit("chemin invalide")
    if any(ord(c) < 32 or c == "\x7f" or c in '\\:*?"<>|' for c in chemin):
        raise CheminInterdit("chemin invalide")
    segments = chemin.split("/")
    for s in segments:
        if (not s or s in (".", "..") or len(s) > _MAX_SEGMENT or s != s.rstrip(" .")
                or s.split(".")[0].upper() in _RESERVES_WINDOWS or s.startswith(".tmp_")):
            raise CheminInterdit("chemin invalide")
    return segments


def _dans(base: str, cible: str) -> bool:
    base, cible = os.path.normcase(base), os.path.normcase(cible)
    return cible == base or cible.startswith(base.rstrip(os.sep) + os.sep)


class StockageEspace:
    """Fichiers d'un espace : <racine>/espaces/<espace_id>/... Pas de racine par défaut (elle est passée
    explicitement, donc jamais ~/.happy par accident). Toute opération exige un ContexteRequete valide ;
    l'espace est celui du CONTEXTE, jamais un paramètre."""

    def __init__(self, racine: str):
        if not racine:
            raise ValueError("racine de stockage obligatoire")
        os.makedirs(racine, mode=0o700, exist_ok=True)
        self._racine = os.path.realpath(racine)

    def _base(self, ctx) -> str:
        exiger_contexte(ctx)
        base = os.path.join(self._racine, "espaces", ctx.espace_id)
        os.makedirs(base, mode=0o700, exist_ok=True)
        reel = os.path.realpath(base)
        if not _dans(self._racine, reel):
            raise CheminInterdit("espace hors de la racine")
        return reel

    def _resoudre(self, ctx, chemin) -> tuple:
        base = self._base(ctx)
        reel = os.path.realpath(os.path.join(base, *_segments_surs(chemin)))
        if reel == base or not _dans(base, reel):  # un lien symbolique qui sort de l'espace est refusé
            raise CheminInterdit("chemin hors de l'espace")
        return base, reel

    def ecrire_octets(self, ctx, chemin: str, donnees: bytes) -> None:
        autoriser(ctx, "ecrire")
        if not isinstance(donnees, (bytes, bytearray)) or len(donnees) > MAX_FICHIER_OCTETS:
            raise DonneesInvalides("contenu invalide ou trop gros")
        _, reel = self._resoudre(ctx, chemin)
        dossier = os.path.dirname(reel)
        os.makedirs(dossier, mode=0o700, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=dossier, prefix=".tmp_")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(donnees)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, reel)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            raise

    def lire_octets(self, ctx, chemin: str) -> bytes:
        autoriser(ctx, "lire")
        _, reel = self._resoudre(ctx, chemin)
        if not os.path.isfile(reel):
            raise RessourceIntrouvable("introuvable")
        with open(reel, "rb") as f:
            return f.read()

    def existe(self, ctx, chemin: str) -> bool:
        autoriser(ctx, "lire")
        _, reel = self._resoudre(ctx, chemin)
        return os.path.isfile(reel)

    def supprimer(self, ctx, chemin: str) -> None:
        autoriser(ctx, "supprimer")
        _, reel = self._resoudre(ctx, chemin)
        if not os.path.isfile(reel):
            raise RessourceIntrouvable("introuvable")
        os.unlink(reel)

    def lister(self, ctx, dossier: str = "") -> list:
        """Noms des fichiers d'un dossier de l'espace (un niveau, sans liens symboliques)."""
        autoriser(ctx, "lire")
        base = self._base(ctx)
        if dossier:
            _, cible = self._resoudre(ctx, dossier)
        else:
            cible = base
        if not os.path.isdir(cible):
            return []
        with os.scandir(cible) as it:
            return sorted(e.name for e in it
                          if e.is_file(follow_symlinks=False) and not e.name.startswith(".tmp_"))

    def octets_utilises(self, ctx) -> int:
        """Taille totale des fichiers de l'espace du contexte (pour les quotas ; liens symboliques ignorés)."""
        autoriser(ctx, "lire")
        total = 0
        for racine, _, noms in os.walk(self._base(ctx), followlinks=False):
            for nom in noms:
                with contextlib.suppress(OSError):
                    chemin = os.path.join(racine, nom)
                    if not os.path.islink(chemin):
                        total += os.path.getsize(chemin)
        return total


# --------------------------------------------------------------------------------------------------
# Magasin de documents : conversations, souvenirs, missions, tâches, paramètres, clés...
# --------------------------------------------------------------------------------------------------

COLLECTIONS = ("conversations", "souvenirs", "pieces_jointes", "missions", "taches", "parametres",
               "cles_api", "outils", "permissions")
COLLECTIONS_SENSIBLES = frozenset({"cles_api", "outils", "permissions"})  # réservées au propriétaire
MAX_DOCUMENT_OCTETS = 1024 * 1024


class MagasinDocuments:
    """Documents JSON rattachés à un espace. Chaque enregistrement porte son espace_id, revérifié à la
    lecture : un identifiant connu ou deviné d'un autre espace donne « introuvable »."""

    def __init__(self, stockage: StockageEspace):
        self._s = stockage

    @staticmethod
    def _chemin(collection: str, doc_id: str) -> str:
        if collection not in COLLECTIONS:
            raise DonneesInvalides("collection inconnue")
        return f"docs/{collection}/{valider_id('document', doc_id)}.json"

    @staticmethod
    def _droit(ctx, collection: str, action: str) -> None:
        autoriser(ctx, "administrer" if collection in COLLECTIONS_SENSIBLES else action)

    def _lire_enveloppe(self, ctx, collection, doc_id) -> dict:
        try:
            brut = self._s.lire_octets(ctx, self._chemin(collection, doc_id))
            env = json.loads(brut.decode("utf-8"))
        except (RessourceIntrouvable, ValueError):
            raise RessourceIntrouvable("introuvable") from None
        if not isinstance(env, dict) or env.get("espace_id") != ctx.espace_id or env.get("id") != doc_id:
            raise RessourceIntrouvable("introuvable")
        return env

    def _ecrire_enveloppe(self, ctx, collection, env) -> None:
        brut = json.dumps(env, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(brut) > MAX_DOCUMENT_OCTETS:
            raise DonneesInvalides("document trop gros")
        self._s.ecrire_octets(ctx, self._chemin(collection, env["id"]), brut)

    def creer(self, ctx, collection: str, donnees) -> str:
        self._droit(ctx, collection, "ecrire")
        try:
            json.dumps(donnees)
        except (TypeError, ValueError):
            raise DonneesInvalides("données non sérialisables") from None
        doc_id, t = nouvel_id("document"), _maintenant()
        self._ecrire_enveloppe(ctx, collection, {"id": doc_id, "espace_id": ctx.espace_id,
                                                 "cree_par": ctx.utilisateur_id, "cree_a": t, "maj_a": t,
                                                 "donnees": donnees})
        return doc_id

    def lire(self, ctx, collection: str, doc_id: str):
        self._droit(ctx, collection, "lire")
        return self._lire_enveloppe(ctx, collection, doc_id)["donnees"]

    def mettre_a_jour(self, ctx, collection: str, doc_id: str, donnees) -> None:
        self._droit(ctx, collection, "ecrire")
        env = self._lire_enveloppe(ctx, collection, doc_id)
        env["donnees"], env["maj_a"] = donnees, _maintenant()
        self._ecrire_enveloppe(ctx, collection, env)

    def supprimer(self, ctx, collection: str, doc_id: str) -> None:
        self._droit(ctx, collection, "supprimer")
        self._lire_enveloppe(ctx, collection, doc_id)  # vérifie l'appartenance avant de supprimer
        self._s.supprimer(ctx, self._chemin(collection, doc_id))

    def lister(self, ctx, collection: str) -> list:
        self._droit(ctx, collection, "lire")
        if collection not in COLLECTIONS:
            raise DonneesInvalides("collection inconnue")
        ids = []
        for nom in self._s.lister(ctx, f"docs/{collection}"):
            if nom.endswith(".json") and _MOTIFS["document"].fullmatch(nom[:-5]):
                ids.append(nom[:-5])
        return ids


# --------------------------------------------------------------------------------------------------
# Migration explicite et opt-in des données personnelles locales
# --------------------------------------------------------------------------------------------------

MIGRATION_MAX_OCTETS = 20 * 1024 * 1024
_SECRETS = re.compile(r"(cle|key|secret|token|jeton|passw|mdp|coffre|credential|permission|profils|appareils|"
                      r"\.env|\.pem|\.p12|\.pfx|id_rsa|id_ed25519|cookie|session)", re.IGNORECASE)


def migrer_donnees_locales(stockage: StockageEspace, ctx, source: str, fichiers, *, confirme: bool = False) -> dict:
    """Copie (jamais déplace) des fichiers PRÉCIS d'un dossier local vers import_local/ de l'espace du contexte.

    Opt-in à trois niveaux : le propriétaire de l'espace, une liste explicite de fichiers (pas de « tout
    importer »), et confirme=True. Sans confirmation, on renvoie seulement le plan (simulation).
    Jamais importés : clés, jetons, mots de passe, permissions, profils, appareils, cookies, sessions.
    La source n'est jamais modifiée et rien n'est écrasé."""
    autoriser(ctx, "administrer")
    if not os.path.isdir(source):
        raise DonneesInvalides("dossier source introuvable")
    if isinstance(fichiers, (str, bytes)) or not fichiers:
        raise DonneesInvalides("liste explicite de fichiers obligatoire")
    src = os.path.realpath(source)
    plan, refuses = [], []
    for rel in fichiers:
        try:
            segs = _segments_surs(rel)
        except CheminInterdit:
            refuses.append({"fichier": str(rel)[:80], "raison": "chemin interdit"})
            continue
        logique = "/".join(segs)
        chemin = os.path.join(src, *segs)
        if _SECRETS.search(logique):
            refuses.append({"fichier": logique, "raison": "contenu sensible (clés, jetons, permissions...)"})
        elif os.path.islink(chemin) or not os.path.isfile(chemin) or not _dans(src, os.path.realpath(chemin)):
            refuses.append({"fichier": logique, "raison": "pas un fichier régulier de la source"})
        elif os.path.getsize(chemin) > MIGRATION_MAX_OCTETS:
            refuses.append({"fichier": logique, "raison": "trop gros"})
        else:
            plan.append(logique)
    rapport = {"applique": False, "a_copier": plan, "refuses": refuses, "copies": [], "deja_presents": []}
    if confirme is not True:
        return rapport
    for logique in plan:
        cible = f"import_local/{logique}"
        if stockage.existe(ctx, cible):
            rapport["deja_presents"].append(logique)
            continue
        with open(os.path.join(src, *logique.split("/")), "rb") as f:
            stockage.ecrire_octets(ctx, cible, f.read())
        rapport["copies"].append(logique)
    rapport["applique"] = True
    return rapport

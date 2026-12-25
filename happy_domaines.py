"""
H.A.P.P.Y. -- DOMAINES DE COMPÉTENCE NATIFS (le socle commun : GitHub aujourd'hui, d'autres demain)
=====================================================================================================
Un DOMAINE est une compétence native de HAPPY dans un pan de ton environnement numérique (GitHub, plus tard
un site web, un cloud, un serveur…). À ne pas confondre avec happy_competences, qui garde les plans réussis
comme recettes : un domaine apporte de NOUVEAUX outils, et la façon de s'en servir.

Un module de domaine ne fait que DÉCLARER ce qu'il sait faire :

    import happy_domaines as D
    D.declarer(core, D.Domaine(
        nom="github", titre="GitHub Manager",
        description="…",
        motif=r"github|d[ée]p[ôo]t|readme",            # quand proposer ses outils à l'IA
        consignes="…",                                  # comment mener une mission complète dans ce domaine
        outils=[
            D.Outil(lister_depots, "Liste tes dépôts…", niveau=D.LECTURE, distant=True),
            D.Outil(publier, "Publie…", {"depot": D.texte("owner/nom")}, ["depot"],
                    niveau=D.CRITIQUE, confirmation=D.OUI, libelle="publier sur GitHub", decrire=decrire_publication),
        ],
        reflexes=[(re.compile(r"pr[ée]pare[- ]moi mon github", re.I), lambda m, texte: …)],
    ))

et le socle le branche PARTOUT où HAPPY contrôle un outil, sans rien dupliquer :

    * core.TOOLS / OUTILS_DISPONIBLES : l'IA voit les outils, chacun protégé contre les plantages (une erreur
      devient « Erreur : … » pour l'IA, sans secret dedans) ;
    * happy_registre : niveau de risque + règle de confirmation (« oui » obligatoire pour les outils CRITIQUES ;
      le texte exact de la confirmation vient de `decrire`) ;
    * happy_agent / happy_taches_fond : les lectures et écritures réversibles sont permises dans les plans et les
      tâches de fond ; les outils à « oui » mettent la tâche en pause jusqu'à TON accord, jamais dans un plan figé ;
    * OUTILS_DISTANT : seulement les outils marqués distant=True ;
    * GROUPES_OUTILS_MODULES : les outils ne partent vers l'IA que si la demande parle du domaine (quota de jetons) ;
    * un outil « <domaine>_mission » : « Prépare-moi mon GitHub » devient une tâche de fond guidée par les
      consignes du domaine (plan, avancement, vérification, « oui » avant publication, compte rendu).
"""
import inspect
import re
import sys
import time
import unicodedata
import threading
from dataclasses import dataclass, field

LECTURE, ECRITURE, ACTION, CRITIQUE = "lecture", "ecriture", "action", "critique"
AUCUNE, OUI = "aucune", "oui"

_core = None
_verrou = threading.RLock()
DOMAINES = {}                 # nom -> Domaine


class ErreurDomaine(Exception):
    """Erreur attendue d'un domaine (pas connecté, dépôt inconnu, refus d'un garde-fou) : son message est montré tel quel."""


def texte(description: str) -> dict:
    return {"type": "string", "description": description}


def entier(description: str) -> dict:
    return {"type": "integer", "description": description}


def booleen(description: str) -> dict:
    return {"type": "boolean", "description": description}


@dataclass
class Outil:
    fonction: object
    description: str
    parametres: dict = field(default_factory=dict)
    requis: list = field(default_factory=list)
    niveau: str = LECTURE
    confirmation: str = AUCUNE
    distant: bool = False
    libelle: str = ""                  # « publier sur GitHub » : pour la demande de « oui »
    decrire: object = None             # f(arguments) -> description EXACTE de ce qui sera fait (demande de « oui »)
    nom: str = ""                      # par défaut : le nom de la fonction

    def __post_init__(self):
        self.nom = self.nom or self.fonction.__name__
        if self.niveau not in (LECTURE, ECRITURE, ACTION, CRITIQUE):
            raise ValueError(f"niveau inconnu pour {self.nom}")
        if self.confirmation not in (AUCUNE, OUI):
            raise ValueError(f"confirmation inconnue pour {self.nom}")
        if self.niveau == CRITIQUE and self.confirmation != OUI:
            raise ValueError(f"{self.nom} est critique : il doit exiger le « oui »")


@dataclass
class Domaine:
    nom: str
    titre: str
    description: str
    motif: str
    outils: list
    consignes: str = ""
    max_actions: int = 25
    reflexes: list = field(default_factory=list)     # [(regex compilée, f(match, texte) -> réponse | None)]
    mission: bool = True
    masquer: object = None                           # f(texte) -> texte sans secret (messages d'erreur)
    bilan: object = None                             # f(depuis) -> état réel constaté par le module, ajouté à la fin d'une tâche


# ---------------------------------------------------------------- utilitaires
def _tolerant(fonction, domaine: Domaine):
    acceptes = set(inspect.signature(fonction).parameters)
    libre = any(p.kind == p.VAR_KEYWORD for p in inspect.signature(fonction).parameters.values())

    def appel(*args, **kwargs):
        try:
            return fonction(*args, **(kwargs if libre else {k: v for k, v in kwargs.items() if k in acceptes}))
        except ErreurDomaine as ex:                   # refus ou erreur prévue : le message suffit
            message = str(ex)
            if domaine.masquer:
                message = domaine.masquer(message)
            return f"{domaine.titre} : {message[:400]}."
        except Exception as ex:                       # jamais de plantage du tour : l'IA voit l'erreur et s'adapte
            message = f"{type(ex).__name__} : {ex}"
            if domaine.masquer:
                try:
                    message = domaine.masquer(message)
                except Exception:
                    message = type(ex).__name__
            if _core is not None:
                _core.logger.warning("%s : %s a échoué (%s).", domaine.titre, getattr(fonction, "__name__", "?"), message[:200])
            return f"Erreur inattendue ({domaine.titre}) : {message[:400]}. Rien n'a été publié."
    appel.__name__ = getattr(fonction, "__name__", "outil")
    return appel


def _schema(o: Outil) -> dict:
    return {"type": "function", "function": {
        "name": o.nom, "description": o.description[:1500],
        "parameters": {"type": "object", "properties": dict(o.parametres), "required": list(o.requis)}}}


def _ajouter_tool(core, schema: dict):
    nom = schema["function"]["name"]
    for i, t in enumerate(core.TOOLS):
        if t.get("function", {}).get("name") == nom:
            core.TOOLS[i] = schema
            return
    core.TOOLS.append(schema)


def _mission_pour(domaine: Domaine):
    def mission(objectif: str = "") -> str:
        T = sys.modules.get("happy_taches_fond")
        if T is None:
            return "Les tâches de fond ne sont pas disponibles : je ne peux pas mener une mission complète."
        return T.confier_tache_fond(objectif, domaine=domaine.nom)
    mission.__name__ = f"{domaine.nom}_mission"
    return mission


# ---------------------------------------------------------------- déclaration
def declarer(core, domaine: Domaine) -> Domaine:
    """Branche un domaine sur HAPPY. Peut être rappelé (rechargement) : rien n'est ajouté deux fois."""
    global _core
    _core = core
    try:
        import happy_coffre
        happy_coffre._dossier_force = getattr(core, "DOSSIER_DONNEES", None) or happy_coffre._dossier_force
    except Exception:
        pass
    outils = list(domaine.outils)
    if domaine.mission:
        outils.append(Outil(
            _mission_pour(domaine),
            f"MISSION COMPLÈTE dans le domaine {domaine.titre} : pour une intention générale ou un travail en plusieurs "
            f"étapes ({domaine.description}). HAPPY établit le plan, choisit les outils, travaille seul en fond, montre "
            "l'avancement et demande le « oui » de l'utilisateur avant toute publication. Pour une simple question, "
            "utilise plutôt l'outil direct.",
            {"objectif": texte("La demande complète de l'utilisateur, avec tous ses détails (dépôt, public visé, langue…).")},
            ["objectif"], niveau=ECRITURE, distant=True))
    with _verrou:
        DOMAINES[domaine.nom] = domaine
        if not isinstance(getattr(core, "DOMAINES", None), dict):
            core.DOMAINES = {}
        core.DOMAINES[domaine.nom] = domaine

    registre = sys.modules.get("happy_registre")
    if registre is None:
        import happy_registre as registre
    agent = sys.modules.get("happy_agent")
    if agent is None:
        try:
            import happy_agent as agent
        except Exception:
            agent = None
    taches = sys.modules.get("happy_taches_fond")
    if taches is None:
        try:
            import happy_taches_fond as taches
        except Exception:
            taches = None

    noms = set()
    for o in outils:
        noms.add(o.nom)
        core.OUTILS_DISPONIBLES[o.nom] = _tolerant(o.fonction, domaine)
        _ajouter_tool(core, _schema(o))
        registre.OUTILS[o.nom] = (o.niveau, o.confirmation, o.libelle)
        if o.decrire is not None:
            registre.DESCRIPTIONS[o.nom] = o.decrire
        if agent is not None:
            for ensemble in (agent.LECTURE, agent.ECRITURE, agent.ACTION, agent.INTERDITS, agent.AUTORISES):
                ensemble.discard(o.nom)
            if o.confirmation == OUI:
                agent.INTERDITS.add(o.nom)          # jamais dans un plan figé : seulement avec un « oui » au moment même
            elif o.niveau == LECTURE:
                agent.LECTURE.add(o.nom)
                agent.AUTORISES.add(o.nom)
            elif o.niveau == ECRITURE:
                agent.ECRITURE.add(o.nom)
                agent.AUTORISES.add(o.nom)
            else:
                agent.ACTION.add(o.nom)
                agent.AUTORISES.add(o.nom)
        if taches is not None:
            if o.confirmation == OUI:
                taches.AVEC_OUI[o.nom] = o.libelle or o.nom
            else:
                taches.AVEC_OUI.pop(o.nom, None)
        distants = getattr(core, "OUTILS_DISTANT", None)
        if isinstance(distants, set):
            if o.distant and o.confirmation != OUI:
                distants.add(o.nom)
            else:
                distants.discard(o.nom)
    if taches is not None:
        taches.EXCLUS.add(f"{domaine.nom}_mission")   # une mission ne s'en lance pas une autre
        taches.DOMAINES_TACHES[domaine.nom] = {"consignes": domaine.consignes, "max_actions": int(domaine.max_actions),
                                               "motif": domaine.motif, "titre": domaine.titre, "bilan": domaine.bilan}
    groupes = getattr(core, "GROUPES_OUTILS_MODULES", None)
    if isinstance(groupes, list):
        groupes[:] = [g for g in groupes if not (isinstance(g[1], set) and g[1] & noms)]
        groupes.append((domaine.motif, noms))
    permissions = sys.modules.get("happy_permissions")
    if permissions is not None and getattr(permissions, "_KNOWN_TOOLS", None):
        try:
            permissions.enregistrer_outils_connus(set(permissions._KNOWN_TOOLS) | noms)
        except Exception:
            pass
    modules = getattr(core, "MODULES", None)
    if isinstance(modules, list) and sys.modules[__name__] not in modules:
        modules.append(sys.modules[__name__])
    return domaine


# ---------------------------------------------------------------- réflexes (voix, chat) de tous les domaines
def traiter_reflexe(t: str, original: str = ""):
    texte_ = (original or t or "").strip()
    for d in list(DOMAINES.values()):
        for motif, f in d.reflexes:
            m = motif.search(texte_)
            if m:
                try:
                    r = f(m, texte_)
                except Exception:
                    if _core is not None:
                        _core.logger.exception("%s : réflexe en échec.", d.titre)
                    r = f"{d.titre} : je n'ai pas pu traiter la demande (erreur interne, rien n'a été publié)."
                if r:
                    return r
    try:
        return suite_mission(texte_)
    except Exception:
        if _core is not None:
            _core.logger.exception("Suite de conversation : réflexe en échec.")
        return None


# ---------------------------------------------------------------- suite de conversation (toutes les compétences)
# HAPPY pose une question (« quel type de documentation ? »), tu réponds court (« un README bilingue ») : la réponse est
# reliée à ta demande de départ. Pas pour « oui / ok / vas-y / non » (réservés aux demandes d'accord), ni pour une
# nouvelle question, ni après un échange déjà conclu.
NON_SUITE = re.compile(r"^\W*(?:non|nan|annule|stop|merci|laisse tomber|oublie|plus tard|c'est bon)\b", re.I)
ACCORD = re.compile(r"^\W*(?:oui|ouais|ok|okay|d'accord|vas[- ]y|go|parfait|exactement|c'est [çc]a)\b", re.I)


def _accord_attendu() -> bool:
    """Une action attend-elle un « oui » (registre, tâche de fond) ? Alors « oui, … » lui revient."""
    try:
        registre = sys.modules.get("happy_registre")
        if registre is not None and registre.en_attente():
            return True
        taches = sys.modules.get("happy_taches_fond")
        if taches is not None and any(t.get("etat") == "attend_oui" for t in list(getattr(taches, "_taches", {}).values())):
            return True
    except Exception:
        return True
    return False


def _texte_msg(msg) -> str:
    c = msg.get("content") if isinstance(msg, dict) else ""
    return c if isinstance(c, str) else " ".join(str(x.get("text", "")) for x in c or [] if isinstance(x, dict))


def _est_question(msg) -> bool:
    return isinstance(msg, dict) and msg.get("role") == "assistant" and _texte_msg(msg).rstrip(" .»*_)").endswith("?")


# Une demande qui se suffit à elle-même : « mets-moi un rappel pour 19 h 10 » n'est pas la réponse à « quel dépôt ? ».
_DEBUT = r"^\W*(?:(?:dis|hey|ok|et|sinon|au fait|happy|jarvis|kairo|tu peux|peux[- ]tu|est[- ]ce que tu peux|s'il te pla[iî]t|stp)\W+)*"
_ORDRE = re.compile(_DEBUT + r"(?:ouvr|ferm|lanc|d[ée]marr|arr[êe]t|coup|jou|cherch|rappel|r[ée]veill|envoi|envoy|appel|[ée]teins|[ée]teindre|allum|mont|baiss|affich|"
                    r"montr|cach|tradui|calcul|racont|lis\b|lire\b|supprim|dessin|dis[- ]moi|donn|note\b|noter\b|active|d[ée]sactiv|"
                    r"quel|qui\b|que\b|qu'|combien|comment|pourquoi|quand\b|o[uù] (?:est|sont|en)\b|c'est (?:quoi|qui|quand|o[uù])\b|il est quelle)", re.I)
_QUOTIDIEN = re.compile(r"\b(?:rappels?|minuteurs?|minuterie|alarmes?|r[ée]veil|chrono(?:m[èe]tre)?|m[ée]t[ée]o|musique|chanson|playlist|volume|luminosit[ée]|"
                        r"agenda|rendez[- ]vous|rdv|courses|mails?|sms|heure|actualit[ée]s?|spotify|youtube|hud|hologramme|mode (?:nuit|travail|silence|concentration|perso\w*))\b", re.I)
_VIDES = {"pour", "dans", "avec", "cette", "faire", "fais", "veux", "peux", "quel", "quelle", "quels", "quelles", "moi", "donne", "montre", "tout", "tous", "plus",
          "mets", "tache", "fond", "reponds"}


def _mots_forts(t: str) -> set:
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
    return {m[:6] for m in re.findall(r"[a-z][a-z0-9_.-]{3,}", t) if m not in _VIDES}


def nouvelle_demande(texte: str, question: str, demandes=()) -> bool:
    """Vrai si `texte` est une demande à part, sans rapport avec la question que HAPPY vient de poser."""
    sujet = " ".join([question, *demandes])
    quotidien = {m.group(0).lower()[:6] for m in _QUOTIDIEN.finditer(texte)}
    if quotidien and not quotidien & {m.group(0).lower()[:6] for m in _QUOTIDIEN.finditer(sujet)}:
        return True
    return bool(_ORDRE.match(texte)) and not _mots_forts(texte) & _mots_forts(sujet)


# Un bout de phrase (« un README bilingue », « les deux », « pour le premier ») complète une demande ; une phrase entière, non.
_FRAGMENT = re.compile(r"^\W*(?:l['’]|(?:le|la|les|un|une|des|du|de|en|pour|sur|avec|sans|juste|seulement|plut[ôo]t|tout|toute?s?|tous|celui|celle|ceux|"
                       r"plus|moins|public|priv[ée]|\d+)\b)", re.I)
_PHRASE = re.compile(r"^\W*(?:j['’]|(?:je|tu|il|elle|on|nous|vous|ils|elles|y a|c['’]est|[çc]a)\b)|^\W*\w+[- ](?:moi|nous)\b", re.I)
_suivi = {"fin": None, "t": 0.0, "question": True}      # la question de HAPPY est-elle encore fraîche ?
QUESTION_VALABLE_S = 600


def nouveau_tour():
    """Au début de chaque demande faite au PC. La question de HAPPY n'attend une réponse que si elle vient d'être posée : passé
    dix minutes, ou après une autre demande traitée entre-temps, le message suivant est lu pour lui-même."""
    hist = getattr(_core, "historique_conversation", None) or [None]
    maintenant, fin = time.monotonic(), hist[-1]
    _suivi["question"] = fin is not _suivi["fin"] and _suivi["t"] > 0 and maintenant - _suivi["t"] < QUESTION_VALABLE_S
    _suivi.update(fin=fin, t=maintenant)


def question_fraiche(historique) -> bool:
    """Vrai si on ne sait rien (téléphone, chat à part) ou si la question vient d'être posée."""
    if historique is not getattr(_core, "historique_conversation", None) or not _suivi["t"]:
        return True
    return _suivi["question"] or bool(historique) and historique[-1] is not _suivi["fin"]


def _complete(texte: str, sujet: str, motif) -> bool:
    """Assez sûr pour lancer SEUL un travail : le message parle du même sujet, ou n'est qu'un bout de phrase."""
    if motif.search(texte) or _mots_forts(texte) & _mots_forts(sujet):
        return True
    return not _PHRASE.match(texte) and (bool(_FRAGMENT.match(texte)) or len(texte.split()) <= 2)


def demande_d_origine(historique, texte: str):
    """Si `texte` répond à la question que HAPPY vient de poser : {"question", "demandes"} (la demande de départ et les
    précisions déjà données, dans l'ordre). Sinon None. `historique` : la conversation AVANT `texte`."""
    texte = (texte or "").strip()
    if not texte or len(texte.split()) > 30 or texte.endswith("?") or NON_SUITE.match(texte):
        return None
    if ACCORD.match(texte) and (len(texte.split()) <= 3 or _accord_attendu()):
        return None                                  # un simple « oui » (ou un « oui » attendu) reste une confirmation
    hist = [m for m in list(historique or [])[-10:] if isinstance(m, dict) and m.get("role") in ("user", "assistant")]
    if not hist or not _est_question(hist[-1]) or not question_fraiche(historique):
        return None
    demandes, miettes = [], []
    for i in range(len(hist) - 2, -1, -1):
        msg, dit = hist[i], _texte_msg(hist[i]).strip()[:600]
        if msg.get("role") == "assistant" and not _est_question(msg):
            break                                   # échange déjà conclu : on ne remonte pas plus loin
        if msg.get("role") == "user" and dit:
            if len(dit.split()) <= 3 and (ACCORD.match(dit) or NON_SUITE.match(dit) or dit.endswith("?")):
                miettes.append(dit)                 # « C'est ça. », un bout de voix mal compris : rien à faire de plus
                continue
            demandes.insert(0, dit)
            if len(demandes) >= 3 or (i and _est_question(hist[i - 1]) and nouvelle_demande(dit, _texte_msg(hist[i - 1]))):
                break                               # la demande de départ est trouvée
    demandes = demandes or miettes[-1:]
    if not demandes or nouvelle_demande(texte, _texte_msg(hist[-1]), demandes):
        return None
    return {"question": _texte_msg(hist[-1]).strip()[:600], "demandes": demandes}


def suite_mission(texte: str):
    """Réflexe commun : la réponse complète une demande qui relève d'une compétence native -> sa mission part."""
    if _core is None:
        return None
    o = demande_d_origine(getattr(_core, "historique_conversation", None), texte)
    if not o:
        return None
    for d in list(DOMAINES.values()):
        if not d.mission:
            continue
        motif = re.compile(d.motif, re.I)
        if (motif.search(o["question"]) and any(motif.search(x) for x in o["demandes"])
                and _complete(texte, " ".join([o["question"], *o["demandes"]]), motif)):
            objectif = " ; ".join(o["demandes"]) + " ; précision : " + texte.strip()
            for motif_r, f_r in d.reflexes:          # un réflexe du domaine reconnaît la demande complète ?
                m = motif_r.search(objectif)
                if m:
                    r = f_r(m, objectif)
                    if r:
                        return r
            f = getattr(_core, "OUTILS_DISPONIBLES", {}).get(f"{d.nom}_mission")
            if f:
                return f(objectif=objectif)
    return None


def outils_distants() -> set:
    """Outils des domaines permis depuis le téléphone (lectures et préparations ; jamais un outil à « oui »)."""
    return {o.nom for d in DOMAINES.values() for o in d.outils if o.distant and o.confirmation != OUI} | \
        {f"{d.nom}_mission" for d in DOMAINES.values() if d.mission}


def domaine_de(objectif: str) -> str:
    """Le domaine dont parle une demande (ou "")."""
    for d in DOMAINES.values():
        if re.search(d.motif, str(objectif or ""), re.I):
            return d.nom
    return ""


def etat() -> dict:
    return {"domaines": [{"nom": d.nom, "titre": d.titre, "description": d.description,
                          "outils": [o.nom for o in d.outils]} for d in DOMAINES.values()]}

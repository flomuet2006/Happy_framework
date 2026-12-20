"""
H.A.P.P.Y. REBIRTH -- Phase 7.5 : outils, plugins et orchestrateur de la plateforme.

  - Le catalogue d'outils (le CODE) est commun ; chaque espace choisit ceux qu'il ACTIVE. Rien par défaut.
  - Un outil s'exécute avec le contexte de la requête : il ne voit que son espace, avec les droits du rôle.
  - Un outil sensible n'est jamais lancé par l'IA : il devient une demande d'approbation, avec les arguments
    exacts, à usage unique, valable 24 h.
  - Un plugin est un module Python installé par l'ADMINISTRATEUR DU SERVEUR. Un client ne peut pas
    envoyer de code : ce processus ne sait pas isoler du code non fiable.
  - Aucun outil fourni ne touche au PC, au réseau ou à l'application locale.

L'orchestrateur a la même méthode « discuter » que le cœur IA : la mémoire et les missions (7.4) l'utilisent
sans changement. Il n'importe pas happy_orchestrateur.py, lié aux états globaux du poste.
"""
import ast
import dataclasses
import importlib
import json
import logging
import operator
import re
import threading
import time

import happy_plateforme as pf
import happy_plateforme_ia as ia_mod

_log = logging.getLogger("happy.plateforme.outils")

MAX_TOURS, MAX_APPELS = 4, 8
MAX_RESULTAT, MAX_ARGUMENT = 4_000, 2_000
MAX_APPROBATIONS_ATTENTE, DUREE_APPROBATION_S = 20, 24 * 3600
_REGLAGES, _APPROBATIONS = "ia/outils.json", "ia/approbations.json"
_NOM = re.compile(r"[a-z][a-z0-9_]{2,40}")


@dataclasses.dataclass(frozen=True)
class Outil:
    nom: str
    description: str
    fonction: object            # fonction(ctx, **arguments) -> texte ou données JSON
    parametres: tuple = ()      # tuple de (nom, description) : tous des textes, tous obligatoires
    action: str = "lire"        # droit exigé : lire, ecrire, supprimer
    sensible: bool = False      # True : validation humaine obligatoire

    def schema(self) -> dict:
        return {"type": "function", "function": {"name": self.nom, "description": self.description, "parameters": {
            "type": "object", "properties": {n: {"type": "string", "description": d} for n, d in self.parametres},
            "required": [n for n, _ in self.parametres]}}}


class Catalogue:
    def __init__(self):
        self._outils = {}

    def ajouter(self, *outils):
        for o in outils:
            if not isinstance(o, Outil) or not _NOM.fullmatch(o.nom) or o.action not in pf.ACTIONS:
                raise ValueError("outil invalide")
            if o.nom in self._outils:  # un plugin ne remplace jamais un outil existant
                raise ValueError("outil déjà déclaré : " + o.nom)
            if o.action == "supprimer" and not o.sensible:
                raise ValueError("un outil de suppression doit être sensible : " + o.nom)
            self._outils[o.nom] = o

    def charger_plugin(self, module: str):
        """Appelé par le code de démarrage du serveur uniquement, jamais depuis une requête."""
        self.ajouter(*importlib.import_module(module).OUTILS)

    def get(self, nom):
        return self._outils.get(nom)

    def tous(self) -> list:
        return [self._outils[n] for n in sorted(self._outils)]


# -- outils fournis -----------------------------------------------------------------------------------

_OPERATIONS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
               ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}


def _calculer(expression: str):
    """Arithmétique seulement : pas d'eval, pas de puissance (un nombre géant bloquerait le serveur)."""
    def valeur(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            r = n.value
        elif isinstance(n, ast.BinOp) and type(n.op) in _OPERATIONS:
            r = _OPERATIONS[type(n.op)](valeur(n.left), valeur(n.right))
        elif isinstance(n, ast.UnaryOp) and type(n.op) in _OPERATIONS:
            r = _OPERATIONS[type(n.op)](valeur(n.operand))
        else:
            raise ValueError("expression non permise")
        if not abs(r) < 1e18:
            raise ValueError("nombre trop grand")
        return r

    if len(expression) > 200:
        raise ValueError("expression trop longue")
    return valeur(ast.parse(expression.replace(",", "."), mode="eval").body)


def outils_de_base(memoire) -> tuple:
    docs = memoire.docs
    verrou = threading.Lock()

    def heure(ctx):
        return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(pf._maintenant()))

    def calcul(ctx, expression):
        return str(_calculer(expression))

    def taches_lister(ctx):
        res = []
        for i in docs.lister(ctx, "taches"):
            d = docs.lire(ctx, "taches", i)
            if isinstance(d, dict):
                res.append({"id": i, "titre": str(d.get("titre", ""))[:200]})
        return res

    def tache_ajouter(ctx, titre):
        titre = titre.strip()
        if not 1 <= len(titre) <= 200:
            raise ValueError("titre vide ou trop long")
        with verrou:
            if len(docs.lister(ctx, "taches")) >= 500:
                raise ValueError("trop de tâches")
            return {"id": docs.creer(ctx, "taches", {"titre": titre})}

    def tache_supprimer(ctx, id):  # noqa: A002 -- nom du paramètre vu par l'IA
        docs.supprimer(ctx, "taches", id)
        return "Tâche supprimée."

    return (
        Outil("heure", "Donne la date et l'heure (UTC).", heure),
        Outil("calcul", "Calcule une expression arithmétique.", calcul, (("expression", "ex. (12+3)*4"),)),
        Outil("souvenirs_lire", "Liste les souvenirs de l'espace.", lambda ctx: memoire.souvenirs(ctx)),
        Outil("souvenir_ajouter", "Enregistre un souvenir, seulement si l'utilisateur le demande.",
              lambda ctx, texte: {"id": memoire.ajouter_souvenir(ctx, texte)}, (("texte", "à retenir"),), "ecrire"),
        Outil("souvenir_supprimer", "Supprime un souvenir.",
              lambda ctx, id: docs.supprimer(ctx, "souvenirs", id) or "Souvenir supprimé.",  # noqa: A006
              (("id", "identifiant du souvenir"),), "supprimer", True),
        Outil("taches_lister", "Liste les tâches.", taches_lister),
        Outil("tache_ajouter", "Ajoute une tâche.", tache_ajouter, (("titre", "intitulé"),), "ecrire"),
        Outil("tache_supprimer", "Supprime une tâche.", tache_supprimer, (("id", "identifiant de la tâche"),),
              "supprimer", True),
    )


# -- orchestrateur ----------------------------------------------------------------------------------------

class Orchestrateur:
    def __init__(self, coeur: ia_mod.CoeurIA, stockage: pf.StockageEspace, catalogue: Catalogue,
                 journal=None):
        self.coeur, self._s, self.catalogue = coeur, stockage, catalogue
        self._journal = journal or (lambda evt, **k: None)
        self._verrous, self._verrou = {}, threading.Lock()

    def _verrou_de(self, ctx):
        with self._verrou:
            return self._verrous.setdefault(ctx.espace_id, threading.RLock())

    def _lire(self, ctx, chemin, defaut):
        try:
            d = json.loads(self._s.lire_octets(ctx, chemin).decode("utf-8"))
        except pf.RessourceIntrouvable:
            return defaut
        except ValueError:
            raise ia_mod.ErreurIA(500, "etat_illisible", "État des outils illisible.") from None
        return d if isinstance(d, type(defaut)) else defaut

    def _ecrire(self, ctx, chemin, d):
        self._s.ecrire_octets(ctx, chemin, json.dumps(d, ensure_ascii=False).encode("utf-8"))

    # -- réglages (propriétaire) -----------------------------------------------------------------------

    def reglages(self, ctx) -> dict:
        r = self._lire(ctx, _REGLAGES, {})
        return {"actifs": list(r.get("actifs", [])), "validation": list(r.get("validation", []))}

    def definir_reglages(self, ctx, nouveaux):
        pf.autoriser(ctx, "administrer")
        if not isinstance(nouveaux, dict) or set(nouveaux) - {"actifs", "validation"}:
            raise pf.DonneesInvalides("réglage inconnu")
        with self._verrou_de(ctx):
            r = self.reglages(ctx)
            for cle, noms in nouveaux.items():
                if not isinstance(noms, list) or not all(isinstance(n, str) and self.catalogue.get(n) for n in noms):
                    raise pf.DonneesInvalides("outil inconnu")
                r[cle] = sorted(set(noms))
            self._ecrire(ctx, _REGLAGES, r)

    def liste(self, ctx) -> list:
        r = self.reglages(ctx)
        return [{"nom": o.nom, "description": o.description, "actif": o.nom in r["actifs"],
                 "validation": o.sensible or o.nom in r["validation"]} for o in self.catalogue.tous()]

    def _actifs(self, ctx) -> dict:
        """Outils activés ET permis au rôle : l'IA ne voit pas les autres."""
        res = {}
        for nom in self.reglages(ctx)["actifs"]:
            o = self.catalogue.get(nom)
            if o:
                try:
                    pf.autoriser(ctx, o.action)
                except pf.AccesRefuse:
                    continue
                res[nom] = o
        return res

    # -- exécution ---------------------------------------------------------------------------------------

    @staticmethod
    def _arguments(outil: Outil, brut) -> dict:
        args = json.loads(brut or "{}") if isinstance(brut, str) else brut
        noms = {n for n, _ in outil.parametres}
        if (not isinstance(args, dict) or set(args) != noms
                or not all(isinstance(v, str) and len(v) <= MAX_ARGUMENT for v in args.values())):
            raise ValueError("arguments invalides")
        return args

    def _executer(self, ctx, outil: Outil, args: dict) -> tuple:
        """(réussi, texte). Le droit est revérifié ici, au moment d'agir."""
        try:
            pf.autoriser(ctx, outil.action)
            res = outil.fonction(ctx, **args)
            texte = res if isinstance(res, str) else json.dumps(res, ensure_ascii=False)
            ok = True
        except pf.ErreurPlateforme as e:
            ok, texte = False, "Refusé : " + type(e).__name__
        except Exception:  # noqa: BLE001 -- un outil défaillant ne casse pas la demande
            _log.exception("Outil %s en échec", outil.nom)
            ok, texte = False, "L'outil a échoué."
        self._journal("outil", usr=ctx.utilisateur_id, esp=ctx.espace_id, outil=outil.nom, ok=ok)
        return ok, texte[:MAX_RESULTAT]

    def discuter(self, ctx, messages) -> dict:
        outils = self._actifs(ctx)
        if not outils:
            return self.coeur.discuter(ctx, messages)
        schemas = [o.schema() for o in outils.values()]
        suite, actions, demandes, total = [], [], [], {"e": 0, "s": 0, "cout": 0.0, "sans_tarif": False}
        rep, appels_faits = None, 0
        for tour in range(MAX_TOURS + 1):
            try:  # au dernier tour, aucun outil proposé : l'IA doit répondre
                rep = self.coeur.discuter(ctx, messages, outils=schemas if tour < MAX_TOURS else None, suite=suite)
            except ia_mod.ErreurIA as e:
                if not actions and not demandes:
                    raise
                # Quelque chose a déjà été fait : on le dit, plutôt que de faire recommencer (et doubler).
                rep = dict(rep, reponse=f"Des actions ont été faites, mais la réponse finale a échoué ({e.code}).",
                           appels=[])
                break
            total["e"] += rep["jetons_entree"]
            total["s"] += rep["jetons_sortie"]
            if rep["cout_estime_usd"] is None:
                total["sans_tarif"] = True
            else:
                total["cout"] += rep["cout_estime_usd"]
            if not rep["appels"] or tour >= MAX_TOURS:
                break
            suite.append({"role": "assistant", "content": rep["reponse"], "tool_calls": rep["appels"]})
            for appel in rep["appels"]:
                appels_faits += 1
                texte = self._traiter_appel(ctx, outils, appel, appels_faits, actions, demandes)
                suite.append({"role": "tool", "tool_call_id": appel["id"], "content": texte})
        reponse = rep["reponse"] or "Je n'ai pas pu terminer la demande."
        if demandes:
            reponse += "\n\nEn attente de ta validation : " + ", ".join(d["outil"] for d in demandes)
        rep.pop("appels", None)
        return dict(rep, reponse=reponse, jetons_entree=total["e"], jetons_sortie=total["s"],
                    cout_estime_usd=None if total["sans_tarif"] else round(total["cout"], 6),
                    actions=actions, approbations=demandes)

    def _traiter_appel(self, ctx, outils, appel, numero, actions, demandes) -> str:
        nom = appel["function"]["name"]
        outil = self._actifs(ctx).get(nom) if nom in outils else None  # désactivé entre-temps = refusé
        if numero > MAX_APPELS:
            return "Refusé : trop d'appels d'outils pour une demande."
        if not outil:
            return "Refusé : outil indisponible."
        try:
            args = self._arguments(outil, appel["function"].get("arguments"))
        except (ValueError, TypeError, RecursionError):
            return "Refusé : arguments invalides."
        if outil.sensible or nom in self.reglages(ctx)["validation"]:
            try:
                ident = self._demander(ctx, nom, args)
            except ia_mod.ErreurIA as e:
                return "Refusé : " + e.message
            demandes.append({"id": ident, "outil": nom, "arguments": args})
            return "Action NON exécutée : elle attend la validation d'un humain."
        ok, texte = self._executer(ctx, outil, args)
        actions.append({"outil": nom, "ok": ok})
        return texte

    # -- approbations -----------------------------------------------------------------------------------

    def _charger_demandes(self, ctx) -> list:
        maintenant = pf._maintenant()
        demandes = self._lire(ctx, _APPROBATIONS, [])
        for d in demandes:
            if d["statut"] == "en_attente" and maintenant >= d["expire_a"]:
                d["statut"] = "expiree"
        return demandes

    def _demander(self, ctx, nom, args) -> str:
        with self._verrou_de(ctx):
            demandes = self._charger_demandes(ctx)
            attente = [d for d in demandes if d["statut"] == "en_attente"]
            if len(attente) >= MAX_APPROBATIONS_ATTENTE:
                raise ia_mod.ErreurIA(429, "trop_de_demandes", "Trop de validations en attente.")
            ident = pf.nouvel_id("document")
            finies = [d for d in demandes if d["statut"] != "en_attente"][-50:]
            self._ecrire(ctx, _APPROBATIONS, finies + attente + [{
                "id": ident, "outil": nom, "arguments": args, "demandeur": ctx.utilisateur_id,
                "statut": "en_attente", "expire_a": pf._maintenant() + DUREE_APPROBATION_S, "resultat": ""}])
        return ident

    def approbations(self, ctx) -> list:
        pf.autoriser(ctx, "lire")
        return self._charger_demandes(ctx)

    def decider(self, ctx, ident: str, accepter: bool) -> dict:
        """Le propriétaire, ou l'auteur de la demande s'il a toujours le droit d'agir. Une seule fois."""
        pf.autoriser(ctx, "ecrire")
        with self._verrou_de(ctx):
            demandes = self._charger_demandes(ctx)
            d = next((x for x in demandes if x["id"] == ident), None)
            if not d:
                raise pf.RessourceIntrouvable("introuvable")
            if ctx.role != pf.PROPRIETAIRE and d["demandeur"] != ctx.utilisateur_id:
                raise pf.AccesRefuse("demande d'un autre membre")
            if d["statut"] != "en_attente":
                raise pf.ConflitIdentite("demande déjà traitée ou expirée")
            outil = self.catalogue.get(d["outil"])
            if accepter:
                if not outil or d["outil"] not in self.reglages(ctx)["actifs"]:
                    raise pf.ConflitIdentite("outil désactivé")
                pf.autoriser(ctx, outil.action)
                d["statut"] = "lancee"  # écrit AVANT d'agir : un plantage ne permet pas de la rejouer
                self._ecrire(ctx, _APPROBATIONS, demandes)
                ok, d["resultat"] = self._executer(ctx, outil, d["arguments"])
                d["statut"] = "executee" if ok else "echec"
            else:
                d["statut"] = "refusee"
            self._ecrire(ctx, _APPROBATIONS, demandes)
        return d

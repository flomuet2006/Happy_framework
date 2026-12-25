"""
H.A.P.P.Y. 6.0 -- MINI-APPLIS À LA DEMANDE
=============================================
« Crée-moi une appli de minuteur de révision avec mes matières », « un suivi de mes notes avec la moyenne »,
« un générateur de mots de passe », « un quiz sur les ports TCP »… HAPPY écrit une petite appli (une page HTML
autonome), la VÉRIFIE, la range dans la page « Applis », et l'ouvre. « Ajoute un bouton pause à mon minuteur » la modifie
(la version précédente est gardée).

Sécurité (appliquée par le serveur, pas par le prompt) :
    * chaque appli est servie avec une politique CSP « sandbox » : origine opaque (elle ne voit NI l'interface de HAPPY,
      NI son jeton, NI son API), AUCUNE connexion réseau (connect-src 'none'), aucune ressource externe ;
    * le code généré est contrôlé : rien qui charge une adresse extérieure ; taille limitée ;
    * pour garder ses données (un suivi de notes…), l'appli a un pont : jarvis.sauver(cle, valeur) / jarvis.lire(cle),
      relayé par l'interface de HAPPY, rangé à part pour CETTE appli seulement (200 Ko max).
"""
import json
import os
import re
import threading
import time

import requests

import happy_applis_essai as _essai

_core = None
_verrou = threading.Lock()
TAILLE_MAX = 250_000
DONNEES_MAX = 200_000
MAX_APPLIS = 40

CSP = ("sandbox allow-scripts allow-forms allow-modals; default-src 'none'; script-src 'unsafe-inline'; "
       "style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; font-src data:; connect-src 'none'; "
       "frame-src 'none'; form-action 'none'; base-uri 'none'")

MAX_ESSAIS = 3                 # essai, correction par morceaux, puis réécriture : au-delà on garde la meilleure version et on le dit

# Petit pont injecté dans chaque appli : stockage par postMessage (la page parente vérifie la source et la taille).
PONT = "<script>(()=>{" + _essai.JS_MESURE + """
const att={};let n=0;addEventListener("message",e=>{const d=e.data||{};if(d&&d.jarvisRep&&att[d.id]){att[d.id](d.valeur);delete att[d.id];}});
const dem=(type,cle,valeur)=>new Promise(r=>{const id=++n;att[id]=r;parent.postMessage({jarvis:type,id,cle:String(cle),valeur},"*");setTimeout(()=>{if(att[id]){delete att[id];r(null);}},4000);});
window.jarvis={sauver:(c,v)=>dem("sauver",c,v),lire:c=>dem("lire",c),dire:t=>parent.postMessage({jarvis:"dire",texte:String(t).slice(0,300)},"*")};
let nErr=0;const err=t=>{if(nErr++<3)parent.postMessage({jarvis:"erreur",texte:String(t).slice(0,300)},"*");};
addEventListener("load",()=>setTimeout(()=>{if(!nErr&&!document.hidden&&mesurer().vide)parent.postMessage({jarvis:"vide"},"*");},3000));
addEventListener("error",e=>{if(!/ResizeObserver loop/.test(e.message||""))err(e.message||(e.error&&e.error.message)||"erreur inconnue");});
addEventListener("unhandledrejection",e=>err("promesse rejetée : "+((e.reason&&e.reason.message)||e.reason)));})();</script>"""

_SYSTEME = (
    "Tu crées une MINI-APPLI web pour l'utilisateur (étudiant en BTS SIO) : UN SEUL fichier HTML complet et autonome "
    "(<!doctype html>, CSS et JavaScript dans la page). Contraintes STRICTES : aucune ressource externe (pas de CDN, pas de "
    "police en ligne, pas d'image distante : dessine en CSS / SVG / canvas), aucun appel réseau (pas de fetch, XMLHttpRequest, "
    "WebSocket), pas de localStorage (il ne marche pas ici) : pour garder des données, utilise "
    "await jarvis.sauver('cle', valeur) et await jarvis.lire('cle') (valeur JSON, null si absente). Interface en français, "
    "soignée, sombre, moderne, lisible, adaptée à une petite fenêtre et au téléphone ; code correct et testé mentalement. "
    "ELLE DOIT MARCHER DU PREMIER COUP : « await » seulement dans une fonction « async » ; chaque variable et fonction définie "
    "avant son usage ; n'utilise un élément de la page qu'une fois qu'il existe (script à la fin du body). Dès l'ouverture, "
    "l'écran montre le titre, la zone principale DÉJÀ dessinée et les commandes, jamais une page vide. Pour un jeu : un bouton "
    "« Jouer », la grille ou le <canvas> visible avant même de cliquer (attributs width et height fixes, taille CSS max-width:100%), "
    "clavier ET boutons ou glissement au doigt, score, « Rejouer » à la fin ; à chaque image, tout le fond est repeint AVANT de dessiner (sinon tout laisse une traînée) ; les cartes d'une grille forment des rangées "
    "complètes. "
    "Code COMPACT : aucun commentaire, CSS factorisé (variables, classes communes), fonctions courtes, pas de code mort. "
    "Pour de la 3D, la bibliothèque three.js (version 0.160) est DÉJÀ chargée dans la page : utilise directement l'objet global "
    "THREE (THREE.Scene, THREE.WebGLRenderer, THREE.Mesh…), SANS aucun import ni balise <script src>. Pas d'OrbitControls "
    "(non inclus) : fais la rotation à la souris / au doigt toi-même. Construis les objets avec plusieurs formes simples "
    "assemblées (boîtes, cylindres, sphères), éclairées, pour un rendu vraiment reconnaissable. CADRAGE OBLIGATOIRE : après "
    "avoir construit l'objet, calcule sa boîte englobante (new THREE.Box3().setFromObject(objet)), centre-le, et place la caméra "
    "pour qu'il occupe environ 70 % de la hauteur de la vue ; recalcule au redimensionnement (renderer.setSize sur la taille "
    "réelle du conteneur, camera.aspect). "
    "Réponds UNIQUEMENT par le fichier HTML, sans explication."
)

# 7.0.1 -- MODIFIER SANS TOUT RÉÉCRIRE : le modèle ne renvoie que les morceaux à changer (blocs AVANT / APRÈS).
_SYSTEME_MODIF = (
    "Tu modifies une MINI-APPLI web existante (un seul fichier HTML). Mêmes contraintes STRICTES que pour la créer : aucune "
    "ressource externe, aucun appel réseau, pas de localStorage (utilise jarvis.sauver / jarvis.lire). Code compact.\n"
    "Réponds UNIQUEMENT par un ou plusieurs blocs de remplacement, au format EXACT :\n"
    "<<<<<<< AVANT\n(texte COPIÉ À L'IDENTIQUE du fichier actuel, assez long pour être unique)\n=======\n(nouveau texte)\n>>>>>>> APRES\n"
    "Pour AJOUTER du code, prends comme AVANT une ligne existante voisine et remets-la dans le nouveau texte avec l'ajout. "
    "Aucun autre texte, aucune explication."
)
_RE_BLOC = re.compile(r"<{5,}\s*AVANT\s*\n(.*?)\n={5,}\s*\n(.*?)\n?>{5,}\s*APR[EÈ]S", re.S)

# 7.0.1 -- MOTEURS DE CODE dédiés (facultatifs) : essayés AVANT Groq, dont le palier gratuit limite UNE demande à ~8 000
# jetons (consigne + réponse), ce qui bridait la taille des applis. Clés dans Réglages (page Applis), jamais renvoyées.
MOTEURS = {
    "codestral": {"nom": "Mistral Codestral", "url": "https://codestral.mistral.ai/v1", "modele": "codestral-latest",
                  "cle_url": "https://console.mistral.ai/codestral", "sortie": 16000,
                  "aide": "console.mistral.ai › Codestral : crée la clé (gratuite pour l'instant, numéro de téléphone demandé)."},
    "openrouter": {"nom": "OpenRouter", "url": "https://openrouter.ai/api/v1", "modele": "",
                   "cle_url": "https://openrouter.ai/keys", "sortie": 12000, "entetes": {"X-Title": "HAPPY"},
                   "aide": "openrouter.ai › Keys › Create Key. Seuls les modèles gratuits « :free » sont utilisés."},
}
_PREFERES_OPENROUTER = (r"qwen.*coder.*:free$", r"coder.*:free$", r"devstral.*:free$", r"deepseek.*:free$", r"gpt-oss-120b:free$",
                        r"llama.*70b.*:free$", r":free$")
GROQ_PLAFOND = 8000            # jetons par minute du palier gratuit = taille maximale d'UNE demande (consigne + réponse)
DELAI_MOTEUR_S = 240
_GROQ = {"t": 0.0, "jetons": 0}      # dernière demande faite à Groq, pour ne pas dépasser sa limite par minute en corrigeant


class TropGros(ValueError):
    pass


def estimer(texte: str) -> int:
    """Jetons approximatifs (HTML et français : ~3,2 caractères par jeton, arrondi prudent)."""
    return int(len(texte or "") / 3.2) + 1


def _cle(m: str) -> str:
    cle = str(_core.CONFIG.get(f"applis_{m}_cle", "") or "").strip()
    if not cle and m == "openrouter" and _core.CONFIG.get("secours_fournisseur") == "openrouter":
        cle = str(_core.CONFIG.get("secours_cle", "") or "").strip()     # même compte OpenRouter que le secours
    return cle


def moteurs_prets() -> list:
    return [m for m in MOTEURS if _cle(m)]


def _candidats_openrouter() -> list:
    """Modèles gratuits « :free », du plus adapté au code au moins adapté (le dernier qui a marché d'abord)."""
    r = requests.get(MOTEURS["openrouter"]["url"] + "/models", headers={"Authorization": "Bearer " + _cle("openrouter")}, timeout=20)
    r.raise_for_status()
    ids = [str(x.get("id", "")) for x in (r.json().get("data") or []) if isinstance(x, dict)]
    ordre = []
    for motif in _PREFERES_OPENROUTER:
        ordre += [i for i in sorted(ids) if re.search(motif, i, re.I) and i not in ordre]
    choisi = str(_core.CONFIG.get("applis_openrouter_modele", "") or "")
    if choisi in ordre:
        ordre.remove(choisi)
    return ([choisi] if choisi else []) + ordre


def _modele(m: str) -> str:
    if m != "openrouter":
        return MOTEURS[m]["modele"]
    choisi = str(_core.CONFIG.get("applis_openrouter_modele", "") or "")
    if choisi:
        return choisi
    c = _candidats_openrouter()
    if not c:
        raise ValueError("aucun modèle gratuit disponible chez OpenRouter")
    return c[0]


def expliquer_erreur(m: str, code: int, corps: str) -> str:
    """Une phrase claire à partir de l'erreur du service (pour savoir quoi régler)."""
    t = (corps or "").lower()
    nom = MOTEURS[m]["nom"]
    if code in (401, 403):
        return f"{nom} : clé refusée (recrée-la et recolle-la)"
    if m == "openrouter" and ("data policy" in t or "no endpoints found" in t or "privacy" in t):
        return ("OpenRouter : tes réglages de confidentialité bloquent les modèles gratuits ; sur openrouter.ai › Settings › "
                "Privacy, autorise les modèles gratuits (« free endpoints »)")
    if code == 429 or "rate limit" in t or "quota" in t:
        return f"{nom} : quota gratuit atteint pour le moment (minute ou jour)"
    if code == 402 or "credit" in t:
        return f"{nom} : crédits insuffisants pour ce modèle"
    if code == 404 or "not found" in t or "is not a valid model" in t:
        return f"{nom} : modèle introuvable ou retiré"
    if code == 400 and ("max_tokens" in t or "context" in t or "too long" in t):
        return f"{nom} : réponse demandée trop longue pour ce modèle"
    if code >= 500:
        return f"{nom} : service surchargé ou en panne (erreur {code})"
    return f"{nom} : erreur {code} ({(corps or '')[:100]})"


class ErreurMoteur(ValueError):
    def __init__(self, message, code=0, corps=""):
        super().__init__(message)
        self.code, self.corps = code, corps


def _appel_moteur(m: str, messages: list, max_tokens: int) -> tuple:
    """(texte, fini). OpenRouter : si un modèle gratuit refuse (retiré, quota, trop long), on essaie le suivant (3 au plus)
    et on retient celui qui marche."""
    modeles = _candidats_openrouter()[:3] if m == "openrouter" else [MOTEURS[m]["modele"]]
    derniere = None
    for modele in modeles:
        longueur = max_tokens
        for _ in range(2):
            try:
                resultat = _appel_un_modele(m, modele, messages, longueur)
                if m == "openrouter" and _core.CONFIG.get("applis_openrouter_modele") != modele:
                    _core.CONFIG["applis_openrouter_modele"] = modele
                    _core.sauvegarder_config()
                return resultat
            except ErreurMoteur as e:
                derniere = e
                if e.code == 400 and longueur > 2000 and re.search(r"max_tokens|context|too long|maximum", e.corps, re.I):
                    longueur //= 2                       # ce modèle n'accepte pas une réponse si longue
                    continue
                if e.code in (401, 403) or (m == "openrouter" and re.search(r"data policy|privacy", e.corps, re.I)):
                    raise                                # même cause pour tous les modèles : inutile d'insister
                break
    raise derniere or ErreurMoteur(f"{MOTEURS[m]['nom']} : aucun modèle disponible")


def _appel_un_modele(m: str, modele: str, messages: list, max_tokens: int) -> tuple:
    """(texte, fini) chez un moteur de code ; continue tout seul si la réponse est coupée (2 fois au plus)."""
    info, cle = MOTEURS[m], _cle(m)
    entetes = {"Authorization": "Bearer " + cle, "Content-Type": "application/json", **info.get("entetes", {})}
    morceaux, conv = [], list(messages)
    for _ in range(3):
        r = requests.post(info["url"] + "/chat/completions", headers=entetes, timeout=DELAI_MOTEUR_S,
                          json={"model": modele, "messages": conv, "max_tokens": max_tokens, "temperature": 0.3})
        if r.status_code >= 400:
            raise ErreurMoteur(expliquer_erreur(m, r.status_code, r.text[:600]), r.status_code, r.text[:600])
        choix = (r.json().get("choices") or [{}])[0]
        texte = str((choix.get("message") or {}).get("content") or "")
        morceaux.append(texte)
        if choix.get("finish_reason") != "length":
            return "".join(morceaux), True
        conv = conv + [{"role": "assistant", "content": texte},
                       {"role": "user", "content": "Continue EXACTEMENT là où tu t'es arrêté, sans rien répéter ni commenter."}]
    return "".join(morceaux), False


def _attente_groq(entree: int, budget: int, plafond: int) -> float:
    """Secondes à patienter pour qu'une demande tienne dans la limite par minute de Groq gratuit (elle se libère peu à peu)."""
    reste = _GROQ["jetons"] - (time.time() - _GROQ["t"]) * plafond / 60
    return max(0.0, min(60.0, (reste + entree + budget - plafond) * 60 / plafond)) if reste > 0 else 0.0


def _repondre(messages: list, sortie_voulue: int, patient: bool = False) -> tuple:
    """Texte de la réponse et moteur utilisé : moteurs de code d'abord, Groq ensuite, dans SA limite par demande.
    « patient » (corrections, juste après l'écriture) : attend que Groq gratuit accepte une nouvelle demande."""
    erreurs = []
    for m in moteurs_prets():
        try:
            texte, _fini = _appel_moteur(m, messages, min(sortie_voulue, MOTEURS[m]["sortie"]))
            _ERREURS.pop(m, None)
            if texte.strip():
                return texte, MOTEURS[m]["nom"]
        except Exception as e:
            raison = str(e) if isinstance(e, ErreurMoteur) else f"{MOTEURS[m]['nom']} : {str(e)[:120]}"
            erreurs.append(raison)
            _ERREURS[m] = {"t": time.time(), "message": raison}
            _core.logger.warning("Applis : moteur %s indisponible (%s).", m, e)
    entree = sum(estimer(str(x.get("content", ""))) for x in messages)
    plafond = int(_core.CONFIG.get("applis_groq_plafond", GROQ_PLAFOND) or GROQ_PLAFOND)
    budget = min(sortie_voulue, plafond - entree - 300)
    if budget < 1200:
        raise TropGros("trop gros pour Groq gratuit (une demande y est limitée à ~8 000 jetons)"
                       + (" ; moteurs de code en échec : " + " ; ".join(erreurs) if erreurs else
                          " : ajoute Codestral ou OpenRouter dans la page Applis › Moteurs de code"))
    if patient and not _core.ia_principale():
        time.sleep(_attente_groq(entree, budget, plafond))
    rep, _m = _core.creer_completion(_core.MODELE_IA, messages, max_tokens=budget, temperature=0.4, description="Applis : génération")
    texte = rep.choices[0].message.content or ""
    _GROQ.update(t=time.time(), jetons=entree + estimer(texte))
    return texte, ("Groq (" + " ; ".join(erreurs) + ")" if erreurs else "Groq")


def appliquer_blocs(html: str, reponse: str) -> tuple:
    """Applique les blocs AVANT / APRÈS. Renvoie (nouveau html, nb appliqués, blocs introuvables)."""
    blocs = _RE_BLOC.findall(reponse or "")
    rates = []
    for avant, apres in blocs:
        if not avant.strip():
            rates.append("(bloc vide)")
            continue
        n = html.count(avant)
        if n == 0:                                  # tolère des espaces de fin de ligne différents
            souple = re.compile(r"[ \t]*\n[ \t]*".join(re.escape(l.strip()) for l in avant.strip().split("\n")))
            trouves = list(souple.finditer(html))
            if len(trouves) == 1:
                html = html[:trouves[0].start()] + apres + html[trouves[0].end():]
                continue
        if n != 1:
            rates.append(avant.strip().split("\n")[0][:60])
            continue
        html = html.replace(avant, apres, 1)
    return html, len(blocs) - len(rates), rates


def _dossier() -> str:
    d = os.path.join(_core.DOSSIER_DONNEES, "applis")
    os.makedirs(d, exist_ok=True)
    return d


def liste() -> list:
    try:
        with open(os.path.join(_dossier(), "applis.json"), encoding="utf-8") as f:
            l = json.load(f)
        return [a for a in l if isinstance(a, dict) and re.fullmatch(r"[0-9a-f]{6,20}", str(a.get("id", "")))] if isinstance(l, list) else []
    except (OSError, ValueError):
        return []


def _sauver_liste(l):
    _core._ecrire_json_atomique(os.path.join(_dossier(), "applis.json"), l)


def _chemin(ident: str, ext: str = ".html") -> str:
    if not re.fullmatch(r"[0-9a-f]{6,20}", str(ident or "")):
        raise ValueError("identifiant invalide")
    return os.path.join(_dossier(), ident + ext)


# ------------------------------------------------------------------ contrôle du code généré
_RE_EXTERNE = re.compile(r"""(?:src|href|action|poster|data)\s*=\s*["']?\s*(?:https?:)?//|@import\s+url\(\s*["']?(?:https?:)?//|url\(\s*["']?(?:https?:)?//""", re.I)
_RE_RESEAU = re.compile(r"\b(fetch\s*\(|XMLHttpRequest|WebSocket|EventSource|navigator\.sendBeacon|importScripts|import\s*\()", re.I)


def extraire_html(texte: str) -> str:
    t = re.sub(r"^```(?:html)?\s*|\s*```\s*$", "", (texte or "").strip(), flags=re.I)
    debut = t.lower().find("<!doctype")
    if debut < 0:
        debut = t.lower().find("<html")
    return t[debut:] if debut >= 0 else ""


def verifier(html: str) -> list:
    problemes = []
    if not html or "<" not in html:
        problemes.append("pas de HTML")
    if len(html) > TAILLE_MAX:
        problemes.append("trop gros")
    if _RE_EXTERNE.search(html):
        problemes.append("ressource externe")
    if _RE_RESEAU.search(html):
        problemes.append("appel réseau")
    return problemes


_DERNIER = {"moteur": ""}
_ERREURS = {}                  # moteur -> dernière raison d'échec (affichée dans la page Applis)


def _generer(messages: list, patient: bool = False) -> str:
    erreur = ""
    for _ in range(2):
        if erreur:
            messages = messages + [{"role": "user", "content": f"Refusé ({erreur}). Recommence en respectant STRICTEMENT les contraintes."}]
        texte, _DERNIER["moteur"] = _repondre(messages, 16000, patient)
        html = _essai.rendre_async(extraire_html(texte))
        if html and "</html>" not in html.lower():
            erreur = "fichier coupé avant la fin"
            continue
        p = verifier(html)
        if not p:
            return html
        erreur = ", ".join(p)
    raise ValueError(f"appli refusée par les contrôles ({erreur})")


def _titre(html: str, defaut: str) -> str:
    m = re.search(r"<title>(.*?)</title>", html, re.I | re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip()[:60] if m and m.group(1).strip() else defaut[:60]


# ------------------------------------------------------------------ essai et correction avant de montrer l'appli
def _etape(texte: str):
    try:
        _core.evenement_interface("appli_etape", texte=texte)
    except Exception:
        pass


def _injecter(html: str, pont: str) -> tuple:
    """(page complète, nombre de lignes ajoutées avant le code de l'appli). three.js local suit le pont si l'appli s'en sert."""
    ajout = pont
    if _RE_UTILISE_THREE.search(html):
        try:
            ajout += three_local()                # le pont d'abord : il attrape aussi une erreur au chargement
        except Exception as e:
            _core.logger.warning("Applis : three.js local indisponible (%s).", e)
    i = html.lower().find("<head>")
    return (html[:i + 6] + ajout + html[i + 6:]) if i >= 0 else ajout + html, ajout.count("\n")


def essayer(html: str, demande: str = ""):
    """Défauts trouvés en faisant tourner l'appli dans la page de HAPPY ; None si aucune page ouverte ne peut l'essayer."""
    if not _core.HOOKS_INTERFACE:
        return None
    servi, lignes = _injecter(html, _essai.PONT_ESSAI)
    rapport = _essai.demander(servi, lambda jeton: _core.evenement_interface("appli_essai", jeton=jeton))
    return _essai.bilan(rapport, html, lignes, demande) if rapport else None


def _corriger(html: str, defauts: list, demande: str, tour: int) -> str:
    """1er tour : seulement les morceaux fautifs. Ensuite : réécriture depuis la demande, en évitant ces défauts."""
    details = "\n".join("- " + d["detail"] for d in defauts)
    if tour == 0:
        try:
            return _modifier(html, "L'appli a été essayée et ne marche pas. Corrige TOUS ces défauts, sans rien retirer d'autre :\n" + details, True)
        except ValueError:                        # trop gros pour Groq, ou blocs inutilisables : on réécrit
            pass
    return _generer([{"role": "system", "content": _SYSTEME},
                     {"role": "user", "content": f"APPLI DEMANDÉE : {demande}\n\nUne première version ne marchait pas :\n{details[:1500]}\n"
                                                 "Réécris-la entièrement, plus simplement, sans ces défauts."}], True)


def _finaliser(html: str, demande: str, connus: list = None) -> tuple:
    """Essaie l'appli et la corrige tant qu'elle ne marche pas. Renvoie (meilleure version, défauts restants, essayée ?).
    « connus » : défauts déjà constatés (bouton « Réparer »), à corriger même si l'essai ne les retrouve pas."""
    meilleur, essayee = None, False
    for tour in range(MAX_ESSAIS):
        _etape("HAPPY essaie l'appli avant de te la montrer…")
        defauts = essayer(html, demande)
        if defauts is not None:
            essayee = True
        if tour == 0 and connus:
            defauts = (defauts or []) + [c for c in connus if not any(c["texte"] in d["texte"] or d["texte"] in c["texte"] for d in defauts or [])]
        if not defauts:
            return html, [], essayee
        if meilleur is None or _essai.gravite(defauts) < _essai.gravite(meilleur[1]):
            meilleur = (html, defauts)
        if tour == MAX_ESSAIS - 1:
            break
        _etape("Un défaut trouvé : HAPPY corrige l'appli… (une minute environ)")
        try:
            html = _corriger(html, defauts, demande, tour)
        except Exception as e:
            _core.logger.warning("Applis : correction impossible (%s).", e)
            break
    return meilleur[0], meilleur[1], essayee


def _restes(defauts: list) -> str:
    return " ; ".join(d["texte"] for d in defauts[:2])


def creer_appli(description: str) -> str:
    return _creer(description)["message"]


def _creer(description: str) -> dict:
    description = str(description or "").strip()
    if len(description) < 4:
        return {"message": "Décris l'appli voulue."}
    if len(liste()) >= MAX_APPLIS:
        return {"message": f"{MAX_APPLIS} applis au maximum : supprimes-en une (page Applis)."}
    try:
        html = _generer([{"role": "system", "content": _SYSTEME}, {"role": "user", "content": "APPLI DEMANDÉE : " + description[:1500]}])
        moteur = _DERNIER["moteur"]
        html, defauts, _essayee = _finaliser(html, description[:1500])
    except Exception as e:
        return {"message": f"Je n'ai pas réussi à créer l'appli ({str(e)[:120]})."}
    ident = _core.nouvel_id()
    with open(_chemin(ident), "w", encoding="utf-8") as f:
        f.write(html)
    a = {"id": ident, "titre": _titre(html, description), "description": description[:300],
         "demande": description[:1500], "cree": time.time(), "modifie": time.time()}
    with _verrou:
        l = liste()
        l.append(a)
        _sauver_liste(l)
    try:
        _core.evenement_interface("appli", id=ident, ouvrir=True)
    except Exception:
        pass
    if defauts:
        return {"id": ident, "message": f"J'ai écrit l'appli « {a['titre']} », mais elle a encore un défaut après mes corrections : "
                                        f"{_restes(defauts)}. Clique « Réparer » dans une minute, ou décris-la autrement."}
    return {"id": ident, "message": f"Appli « {a['titre']} » créée et ouverte (page Applis, écrite avec {moteur}). "
                                    f"Pour la modifier : « ajoute … à mon appli {a['titre']} »."}


def _trouver(nom: str):
    n = str(nom or "").lower()
    l = liste()
    return next((a for a in l if a["id"] == nom or a["titre"].lower() == n), None) or \
        next((a for a in reversed(l) if n and (n in a["titre"].lower() or n in a["description"].lower())), None) or \
        (l[-1] if not n and l else None)


def _modifier(actuel: str, demande: str, patient: bool = False) -> str:
    """Demande seulement les morceaux à changer (bien moins de jetons) ; réécriture complète si les blocs ne collent pas."""
    messages = [{"role": "system", "content": _SYSTEME_MODIF},
                {"role": "user", "content": f"FICHIER ACTUEL :\n{actuel}\n\nMODIFICATION DEMANDÉE : {demande}"}]
    for essai in range(2):
        reponse, _DERNIER["moteur"] = _repondre(messages, 6000, patient)
        html, faits, rates = appliquer_blocs(actuel, reponse)
        html = _essai.rendre_async(html)
        if faits and not rates:
            p = verifier(html)
            if not p and "</html>" in html.lower():
                return html
            rates = [", ".join(p) or "fichier abîmé"]
        complet = extraire_html(reponse)
        if not faits and complet and "</html>" in complet.lower() and not verifier(complet):
            return _essai.rendre_async(complet)     # le modèle a renvoyé le fichier entier : accepté s'il passe les contrôles
        messages = messages + [{"role": "assistant", "content": reponse},
                               {"role": "user", "content": "Ces blocs ne correspondent pas au fichier : " + " | ".join(rates or ["aucun bloc"])
                                + ". Recopie le texte AVANT exactement à l'identique, puis renvoie tous les blocs."}]
    if patient:
        raise ValueError("correction par morceaux impossible")     # la réécriture depuis la demande coûte moins cher
    return _generer([{"role": "system", "content": _SYSTEME},
                     {"role": "user", "content": f"VOICI L'APPLI ACTUELLE :\n{actuel}\n\nMODIFICATION DEMANDÉE : {demande}\n"
                                                 "Renvoie le fichier HTML COMPLET modifié (garde tout ce qui marche)."}])


def modifier_appli(demande: str, nom: str = "") -> str:
    a = _trouver(nom)
    if not a:
        return "Appli introuvable. Applis : " + (", ".join(x["titre"] for x in liste()) or "aucune") + "."
    with open(_chemin(a["id"]), encoding="utf-8") as f:
        actuel = f.read()
    demande = str(demande)[:1500]
    voulu = (str(a.get("demande") or a.get("description") or "") + "\nPuis : " + demande)[-2500:]
    try:
        html = _modifier(actuel, demande)
        moteur = _DERNIER["moteur"]
        html, defauts, _essayee = _finaliser(html, voulu)
    except Exception as e:
        return f"Modification impossible ({str(e)[:160]})."
    _remplacer(a, html, voulu)
    if defauts:
        return (f"Appli « {a['titre']} » modifiée, mais elle a encore un défaut : {_restes(defauts)}. "
                "Clique « Réparer » dans une minute, ou « Revenir » pour retrouver l'ancienne version.")
    return f"Appli « {a['titre']} » modifiée avec {moteur} (l'ancienne version est gardée : bouton « Revenir »)."


def reparer(ident: str, erreur: str = "") -> dict:
    """Bouton « Réparer » : essaie l'appli, corrige, réessaie. Ne remplace l'appli que si c'est mieux qu'avant."""
    a = next((x for x in liste() if x["id"] == ident), None)
    if not a:
        return {"ok": False, "message": "Appli introuvable."}
    with open(_chemin(ident), encoding="utf-8") as f:
        actuel = f.read()
    erreur = str(erreur or "").strip()[:300]
    connus = [{"genre": "erreur", "texte": erreur, "detail": f"Constaté à l'ouverture : « {erreur} »."}] if erreur else []
    voulu = str(a.get("demande") or a.get("description") or "")
    html, defauts, essayee = _finaliser(_essai.rendre_async(actuel), voulu, connus)
    if defauts and html == actuel:
        return {"ok": False, "message": f"Je n'ai pas réussi à réparer « {a['titre']} » : {_restes(defauts)}. Décris-la autrement, plus simplement."}
    _remplacer(a, html, voulu)
    if defauts:
        return {"ok": False, "message": f"« {a['titre']} » va un peu mieux, mais il reste un défaut : {_restes(defauts)}."}
    return {"ok": True, "message": f"« {a['titre']} » est réparée : je l'ai essayée, elle marche." if essayee
            else f"« {a['titre']} » est corrigée, mais je n'ai pas pu l'essayer moi-même."}


def _remplacer(a: dict, html: str, voulu: str):
    os.replace(_chemin(a["id"]), _chemin(a["id"], ".ancien.html"))
    with open(_chemin(a["id"]), "w", encoding="utf-8") as f:
        f.write(html)
    with _verrou:
        l = liste()
        for x in l:
            if x["id"] == a["id"]:
                x["modifie"] = time.time()
                x["titre"] = _titre(html, x["titre"])
                x["demande"] = voulu
        _sauver_liste(l)
    try:
        _core.evenement_interface("appli", id=a["id"], ouvrir=True)
    except Exception:
        pass


# ------------------------------------------------------------------ service des applis + stockage
_BIBLIOS = {}
_RE_UTILISE_THREE = re.compile(r"\bTHREE\s*\.")


def three_local() -> str:
    """three.js (déjà embarqué par HAPPY pour l'hologramme) en script classique : objet global THREE, AUCUN réseau.
    Le module ESM est enfermé dans une fonction (ses variables ne gênent pas l'appli) et son « export {a as B} »
    devient window.THREE = {B: a}."""
    if "three" not in _BIBLIOS:
        import sys
        base = os.path.join(sys._MEIPASS, "web") if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS") \
            else os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
        with open(os.path.join(base, "vendor", "three.module.min.js"), encoding="utf-8") as f:
            src = f.read()
        m = re.search(r"export\s*\{([^}]*)\}\s*;?\s*$", src)
        if not m or re.search(r"^\s*import\b|\bimport\.meta\b", src, re.M):
            raise ValueError("three.js local illisible")
        paires = []
        for morceau in m.group(1).split(","):
            a, _, b = morceau.strip().partition(" as ")
            paires.append(f"{(b or a).strip()}:{a.strip()}")
        code = src[:m.start()] + "window.THREE=Object.freeze({" + ",".join(paires) + "});"
        _BIBLIOS["three"] = "<script>(function(){" + code.replace("</script", "<\\/script") + "\n})();</script>"
    return _BIBLIOS["three"]


def page(ident: str):
    """(octets, en-têtes) de l'appli, avec le pont injecté et la politique CSP sandbox. Si l'appli utilise THREE,
    three.js local est injecté AVANT son code (rien n'est chargé d'Internet)."""
    html = _essai.html_essai(ident)               # une appli à l'essai, pas encore rangée
    if html is None:
        with open(_chemin(ident), encoding="utf-8") as f:
            html = _injecter(f.read(), PONT)[0]
    return html.encode("utf-8"), {"Content-Security-Policy": CSP, "Referrer-Policy": "no-referrer", "X-Frame-Options": "SAMEORIGIN"}


def donnees(ident: str) -> dict:
    try:
        with open(_chemin(ident, ".donnees.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def stocker(ident: str, cle: str, valeur) -> dict:
    if not any(a["id"] == ident for a in liste()):
        return {"ok": False, "message": "Appli inconnue."}
    cle = re.sub(r"[^\w\-.]", "", str(cle or ""))[:60]
    if not cle:
        return {"ok": False, "message": "Clé invalide."}
    with _verrou:
        d = donnees(ident)
        d[cle] = valeur
        brut = json.dumps(d, ensure_ascii=False)
        if len(brut) > DONNEES_MAX:
            return {"ok": False, "message": "Stockage de l'appli plein (200 Ko)."}
        _core._ecrire_json_atomique(_chemin(ident, ".donnees.json"), d)
    return {"ok": True}


def supprimer(ident: str) -> dict:
    with _verrou:
        l = liste()
        reste = [a for a in l if a["id"] != ident]
        if len(reste) == len(l):
            return {"ok": False, "message": "Appli introuvable."}
        for ext in (".html", ".ancien.html", ".donnees.json"):
            try:
                os.remove(_chemin(ident, ext))
            except OSError:
                pass
        _sauver_liste(reste)
    return {"ok": True, "message": "Appli supprimée."}


def revenir(ident: str) -> dict:
    try:
        if not os.path.exists(_chemin(ident, ".ancien.html")):
            return {"ok": False, "message": "Pas de version précédente."}
        os.replace(_chemin(ident), _chemin(ident, ".tmp"))
        os.replace(_chemin(ident, ".ancien.html"), _chemin(ident))
        os.replace(_chemin(ident, ".tmp"), _chemin(ident, ".ancien.html"))
    except (OSError, ValueError) as e:
        return {"ok": False, "message": str(e)[:100]}
    return {"ok": True, "message": "Version précédente remise (re-clique pour revenir à la dernière)."}


def etat() -> dict:
    return {"applis": list(reversed(liste())), "max": MAX_APPLIS,
            "moteurs": [{"id": m, "nom": i["nom"], "pret": bool(_cle(m)), "cle_url": i["cle_url"], "aide": i["aide"],
                         "modele": (str(_core.CONFIG.get("applis_openrouter_modele", "") or "auto") if m == "openrouter" else i["modele"]),
                         "erreur": (_ERREURS.get(m) or {}).get("message", "") if time.time() - (_ERREURS.get(m) or {}).get("t", 0) < 86400 else ""}
                        for m, i in MOTEURS.items()]}


def configurer_moteur(m: str, cle: str) -> dict:
    """Enregistre la clé d'un moteur de code et la TESTE (une toute petite demande). Clé vide = moteur retiré."""
    if m not in MOTEURS:
        return {"ok": False, "message": "Moteur inconnu."}
    cle = str(cle or "").strip()
    ancien = _core.CONFIG.get(f"applis_{m}_cle", "")
    _core.CONFIG[f"applis_{m}_cle"] = cle
    if m == "openrouter":
        _core.CONFIG["applis_openrouter_modele"] = ""
    if not cle:
        _core.sauvegarder_config()
        return {"ok": True, "message": f"{MOTEURS[m]['nom']} retiré.", **etat()}
    try:
        texte, _f = _appel_moteur(m, [{"role": "user", "content": "Réponds juste : OK"}], 5)
    except Exception as e:
        _core.CONFIG[f"applis_{m}_cle"] = ancien
        return {"ok": False, "message": f"Clé refusée ou service injoignable : {str(e)[:160]}", **etat()}
    _core.sauvegarder_config()
    return {"ok": True, "message": f"{MOTEURS[m]['nom']} prêt ({_modele(m)}) : les applis l'utiliseront en premier.", **etat()}


def regler(cle: str, valeur=None) -> dict:
    v = valeur if isinstance(valeur, dict) else {}
    if cle == "creer":
        return {"ok": True, **_creer(str(v.get("description", "")))}
    if cle == "modifier":
        return {"ok": True, "message": modifier_appli(str(v.get("demande", "")), str(v.get("id", "")))}
    if cle == "reparer":
        return reparer(str(v.get("id", "")), str(v.get("erreur", "")))
    if cle == "essai":
        return {"ok": _essai.rapporter(str(v.get("jeton", "")), v.get("rapport"))}
    if cle == "supprimer":
        return supprimer(str(valeur or ""))
    if cle == "revenir":
        return revenir(str(valeur or ""))
    if cle == "lire":
        return {"ok": True, "valeur": donnees(str(v.get("id", ""))).get(re.sub(r"[^\w\-.]", "", str(v.get("cle", "")))[:60])}
    if cle == "sauver":
        return stocker(str(v.get("id", "")), str(v.get("cle", "")), v.get("valeur"))
    if cle == "moteur":
        return configurer_moteur(str(v.get("moteur", "")), str(v.get("cle", "")))
    return {"ok": False, "message": "Action inconnue."}


def enregistrer(core):
    global _core
    _core = core
    outils = [
        (lambda description="", **_: creer_appli(description), {"type": "function", "function": {
            "name": "creer_appli", "description": "Crée une MINI-APPLI (petite page interactive autonome : minuteur, suivi de notes, "
            "calculatrice spéciale, quiz, convertisseur, tableau de bord…) et l'ouvre dans la page Applis. Sans réseau, isolée.",
            "parameters": {"type": "object", "properties": {"description": {"type": "string", "description": "L'appli voulue, avec tous les détails donnés."}},
                           "required": ["description"]}}}),
        (lambda demande="", nom="", **_: modifier_appli(demande, nom), {"type": "function", "function": {
            "name": "modifier_appli", "description": "Modifie une mini-appli existante (ajouter un bouton, changer les couleurs…).",
            "parameters": {"type": "object", "properties": {"demande": {"type": "string"}, "nom": {"type": "string", "description": "Nom (ou mot du nom) de l'appli ; vide = la dernière."}},
                           "required": ["demande"]}}}),
    ]
    deja = {t["function"]["name"] for t in core.TOOLS}
    for f, s in outils:
        core.OUTILS_DISPONIBLES[s["function"]["name"]] = f
        if s["function"]["name"] not in deja:
            core.TOOLS.append(s)
    if isinstance(getattr(core, "GROUPES_OUTILS_MODULES", None), list):
        core.GROUPES_OUTILS_MODULES.append((r"\bappli|application (de|pour)|cr[ée]e[- ]moi (un|une)|petit (outil|programme)|mon (minuteur|suivi|quiz|tableau)",
                                            {"creer_appli", "modifier_appli"}))

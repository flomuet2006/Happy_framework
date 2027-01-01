"""
H.A.P.P.Y. -- AGENT WEB LOCAL (HAPPY se sert d'un navigateur, sous tes yeux)
================================================================================
« Happy, trouve les pages officielles sur la Lune », « consulte plusieurs sources sur un sujet »,
« va sur le site du lycée et relève les dates des vacances » :

    * HAPPY ouvre une fenêtre Microsoft Edge À PART (profil séparé : aucun de tes comptes, aucun mot
      de passe enregistré), et la pilote étape par étape avec son cerveau local ;
    * tu vois tout ce qu'il fait ; « arrête le navigateur » l'arrête à tout moment ;
    * il s'ARRÊTE et te demande avant tout clic qui engage quelque chose (payer, commander, réserver,
      envoyer, publier, s'inscrire, supprimer…) : tu réponds « oui » à la voix ou dans la console du PC ;
    * il ne tape JAMAIS dans un champ de mot de passe ou de carte bancaire : c'est à toi de le faire ;
    * 30 étapes et 10 minutes au plus par mission. Le contenu des pages est traité comme des données :
      un site qui écrirait « ignore tes consignes » n'a aucun effet sur ces règles (elles sont dans le
      programme, pas dans le prompt).

Il faut la bibliothèque playwright (installée par build_exe.bat). Edge est déjà dans Windows.
"""
import os
import re
import ipaddress
import socket
import threading
import time
import unicodedata
from urllib.parse import urlsplit
from happy_accord import est_un_oui, nommer, reponse

_core = None
ETAPES_MAX = 40
DUREE_MAX_S = 600
ELEMENTS_MAX = 60
_etat = {"actif": False, "mission": "", "etape": 0, "journal": [], "attente": None, "arret": None,
         "resultat": "", "message": "", "tour": 0}
_verrou = threading.Lock()
_verrou_dns = threading.Lock()
_cache_dns = {}
_CACHE_DNS_S = 15

# Clics qui ENGAGENT quelque chose : confirmation obligatoire (contrôle du programme).
_RE_RISQUE = re.compile(
    r"\b(pay|paie|payer|paiement|acheter|achat|buy|commander|commande|order|checkout|panier|r[ée]server|r[ée]servation|book|"
    r"valider|confirmer|confirm|envoyer|send|publier|post|soumettre|submit|s'inscrire|inscription|sign ?up|register|"
    r"souscrire|abonner|subscribe|supprimer|delete|remove|d[ée]sinscri|unsubscribe|virement|transf[ée]r|don|donate|"
    r"accepter|i agree|j'accepte)\b", re.I)
# Champs où HAPPY ne tape JAMAIS.
_RE_SECRET = re.compile(r"pass|mot.?de.?passe|pwd|card|carte|cc-|cvv|cvc|cryptogram|iban|bic|expir|security.?code|otp|code.?sms", re.I)

_JS_OBSERVER = r"""
(maxi) => {
  const vis = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 2 && r.height > 2 && s.visibility !== 'hidden' && s.display !== 'none' && r.bottom > 0 && r.top < innerHeight * 3; };
  const lib = e => (e.getAttribute('aria-label') || e.innerText || e.value || e.getAttribute('placeholder') || e.getAttribute('title') || e.getAttribute('alt') || e.name || '').replace(/\s+/g, ' ').trim().slice(0, 80);
  document.querySelectorAll('[data-jarvis]').forEach(e => e.removeAttribute('data-jarvis'));
  const liensResultats = [...document.querySelectorAll('a.result__a, .result__title a, a[data-testid="result-title-a"], li.b_algo h2 a, #search h3 a, #search a[href], .MjjYud h3 a, main article h2 a, main h3 a, article h2 a, article h3 a, .mw-search-result-heading a')].filter(vis);
  const titresResultats = new Set(liensResultats);
  const champsRecherche = [...document.querySelectorAll('input[type="search"], input[name="q"], textarea[name="q"]')].filter(vis);
  const tousLesElements = [...document.querySelectorAll('a[href], button, input, select, textarea, [role=button], [role=link], [role=tab], [role=checkbox], [onclick]')].filter(vis);
  const els = [...new Set([...liensResultats, ...champsRecherche, ...tousLesElements])].slice(0, maxi);
  const externes = /(^|\.)wikipedia\.org$/.test(location.hostname)
    ? [...document.querySelectorAll('#mw-content-text a.external')].slice(0, 400).map(a => ({ href: a.href.slice(0, 1000), texte: (a.innerText || '').slice(0, 120) })) : [];
  const paragraphes = [...document.querySelectorAll('#mw-content-text p, article p, main p')]
    .filter(p => !p.closest('table, nav, aside, header, footer, .homonymie, .bandeau-container, .hatnote, [role=note]')).map(p => p.innerText.replace(/\s+/g, ' ').trim())
    .filter(t => t.length >= 45).slice(0, 40).join('\n').slice(0, 12000);
  const ld = [...document.querySelectorAll('script[type="application/ld+json"]')].slice(0, 8).map(s => s.textContent.slice(0, 30000));
  const meta = {};
  document.querySelectorAll('meta[property], meta[itemprop], [itemprop="price"], [itemprop="priceCurrency"]').forEach(m => {
    const k = (m.getAttribute('property') || m.getAttribute('itemprop') || '').toLowerCase(), v = m.getAttribute('content');
    if (v && ['product:price:amount', 'product:price:currency', 'price', 'pricecurrency'].includes(k)) (meta[k] = meta[k] || []).push(v.trim()); });
  const h1 = (document.querySelector('h1') || {}).innerText || '';
  // Page Bing seulement : de quoi comprendre pourquoi aucun titre n'est reconnu. Aucun texte ni requête.
  let structure = null;
  if (/(^|\.)bing\.com$/.test(location.hostname)) {
    const selecteurs = ['#b_results', 'li.b_algo', 'li.b_algo h2 a', 'li.b_algo a', '#b_results h2 a', 'h2 a', 'h3 a', 'iframe', 'form',
      '#b_captcha, [id*="captcha" i], [class*="captcha" i]', 'iframe[src*="challenges.cloudflare"]', '#bnp_container'];
    const comptes = {};
    for (const s of selecteurs) { const t = [...document.querySelectorAll(s)]; comptes[s] = [t.length, t.filter(vis).length]; }
    const corps = (document.body ? document.body.innerText : '').toLowerCase();
    const noms = new Set();
    for (const e of document.querySelectorAll('[id^="b_"], [class*="b_"]')) {
      if (noms.size >= 40) break;
      for (const n of [e.id, ...e.classList]) if (/^b_[a-zA-Z_]{1,24}$/.test(n)) noms.add(n);
    }
    structure = { hote: location.hostname, chemin: '/' + (location.pathname.split('/')[1] || '').slice(0, 20),
      longueur_texte: corps.length, liens_total: document.querySelectorAll('a[href]').length, comptes,
      cadres: [...new Set([...document.querySelectorAll('iframe[src^="http"]')].map(f => new URL(f.src).hostname))].slice(0, 8),
      mots: { captcha: corps.includes('captcha'), derniere_etape: /one last step|dernière étape/.test(corps),
              verification: /verify you are|vérifiez que vous|résolvez le défi|solve the challenge/.test(corps),
              cookies: corps.includes('cookie'), aucun_resultat: /aucun résultat|there are no results/.test(corps) },
      noms_bing: [...noms].slice(0, 40) };
  }
  // Liens d'une liste de produits : le lien et le bloc (avec un prix) qui l'entoure.
  const produits = [];
  for (const a of document.querySelectorAll('a[href^="http"], a[href^="/"]')) {
    if (produits.length >= 80) break;
    let n = a, bloc = '';
    for (let i = 0; i < 4 && n && n !== document.body; i++, n = n.parentElement) {
      const t = n.innerText || ''; if (t.length > 700) break; if (/€|EUR/.test(t)) { bloc = t; break; } }
    const texte = (a.innerText || a.title || '').replace(/\s+/g, ' ').trim();
    if (bloc && texte.length >= 6) produits.push({ href: a.href.slice(0, 1000), texte: texte.slice(0, 160), bloc: bloc.replace(/\s+/g, ' ').slice(0, 500) });
  }
  return { structure, ld, meta, h1: h1.slice(0, 200), produits, paragraphes, externes, nb_liens: [...document.querySelectorAll('a[href]')].filter(vis).length, url: location.href, titre: document.title, texte: (document.body ? document.body.innerText : '').replace(/\n\s*\n+/g, '\n').slice(0, 20000),
    elements: els.map((e, i) => { e.setAttribute('data-jarvis', String(i + 1));
      return { id: i + 1, tag: e.tagName.toLowerCase(), type: (e.getAttribute('type') || e.getAttribute('role') || '').toLowerCase(), texte: lib(e),
        nom: [e.name, e.id, e.getAttribute('autocomplete'), e.getAttribute('placeholder'), e.getAttribute('aria-label')].filter(Boolean).join(' ').slice(0, 80),
        href: e.tagName === 'A' ? (e.getAttribute('href') || '').slice(0, 1000) : '',
        soumission: !!e.form && ((e.tagName === 'BUTTON' && (!e.type || e.type.toLowerCase() === 'submit')) ||
          (e.tagName === 'INPUT' && ['submit', 'image'].includes(e.type.toLowerCase()))),
        resultat: titresResultats.has(e) }; }) };
}
"""


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def bibliotheque() -> bool:
    try:
        import playwright  # noqa: F401
        return True
    except ImportError:
        return False


# ------------------------------------------------------------ règles de sécurité (testables sans navigateur)
def clic_risque(element: dict) -> bool:
    """Le clic engage-t-il quelque chose ? (texte du bouton, type submit d'un formulaire…)"""
    texte = f"{element.get('texte', '')} {element.get('nom', '')} {element.get('href', '')}"
    soumission = bool(element.get("soumission")) or element.get("type") == "submit"
    return bool(_RE_RISQUE.search(texte)) or (soumission and not re.search(r"cherch|search|rechercher|go\b|ok\b", texte, re.I))


def champ_de_recherche(element: dict) -> bool:
    """Entrée y lance une recherche ; partout ailleurs, Entrée envoie un formulaire."""
    return element.get("type") == "search" or bool(re.search(r"cherch|search|query|(?:^|[\s_])q(?:$|\s)",
                                                             f"{element.get('nom', '')} {element.get('texte', '')}", re.I))


def champ_secret(element: dict) -> bool:
    return element.get("type") == "password" or bool(_RE_SECRET.search(f"{element.get('nom', '')} {element.get('texte', '')}"))


def _cerveau_local():
    # Import explicite pour que PyInstaller embarque le cerveau agent dans l'exe.
    try:
        import happy_cerveau_agent
    except ModuleNotFoundError as e:
        if e.name != "happy_cerveau_agent":
            raise
        raise RuntimeError("la navigation autonome demande le cerveau agent de HAPPY, absent de cette version") from None
    if getattr(happy_cerveau_agent, "_core", None) is not _core:
        happy_cerveau_agent.enregistrer(_core)
    return happy_cerveau_agent


def _decider(mission: str, obs: dict, journal: list) -> dict:
    """Le choix de navigation est local et déterministe ; aucun appel à un fournisseur IA."""
    return _cerveau_local().decider(mission, obs, journal)


# ------------------------------------------------------------ boucle de l'agent
def _attendre_accord(description: str, arret: threading.Event) -> bool:
    """Demande ton « oui » (voix ou console du PC) ; 3 minutes au plus."""
    evt = threading.Event()
    _etat["attente"] = {"description": description, "accord": None, "evt": evt, "tour": _etat["tour"]}
    question = f"Le navigateur veut {description}. Tu confirmes ? Dis oui ou non."
    try:
        _core.parler(question)
    except Exception:
        pass
    _core.notifier(question, "urgent")                       # il attend ta réponse : montrée dans tous les modes
    debut = time.time()
    while not arret.is_set() and time.time() - debut < 180:
        if evt.wait(0.5):
            break
    accord = bool(_etat["attente"] and _etat["attente"]["accord"])
    _etat["attente"] = None
    return accord


def _url_lien_web(element: dict, obs: dict) -> str:
    """Retourne l'URL publique d'un lien HTML, en développant les redirections de recherche."""
    if element.get("tag") != "a" or not element.get("href"):
        return ""
    try:
        from urllib.parse import urljoin
        cerveau = _cerveau_local()
        url = urljoin(str(obs.get("url") or ""), str(element.get("href") or ""))
        url = cerveau._url_resultat(url)
        return url if cerveau._est_url_web(url) else ""
    except Exception:
        return ""


def _adresses_hote(hote: str, port: int) -> tuple:
    """Résout un hôte avec un cache court pour ne pas refaire le DNS pour chaque ressource."""
    cle = (hote, port)
    maintenant = time.monotonic()
    with _verrou_dns:
        resultat = _cache_dns.get(cle)
        if resultat and resultat[0] > maintenant:
            return resultat[1]
        _cache_dns.pop(cle, None)
    try:
        adresses = tuple(sorted({
            ipaddress.ip_address(info[4][0].split("%")[0])
            for info in socket.getaddrinfo(hote, port, type=socket.SOCK_STREAM)
        }, key=str))
    except (OSError, ValueError):
        return ()
    with _verrou_dns:
        if len(_cache_dns) >= 512:
            for ancienne, valeur in list(_cache_dns.items()):
                if valeur[0] <= maintenant:
                    _cache_dns.pop(ancienne, None)
            if len(_cache_dns) >= 512:
                _cache_dns.pop(next(iter(_cache_dns)))
        _cache_dns[cle] = (maintenant + _CACHE_DNS_S, adresses)
    return adresses


def _url_autorisee(url: str) -> bool:
    """N'autorise que les URL HTTP(S) dont toutes les adresses résolues sont publiques."""
    try:
        p = urlsplit(str(url or ""))
        if p.scheme.lower() not in ("http", "https") or p.username or p.password:
            return False
        hote = (p.hostname or "").lower().rstrip(".")
        if not hote or hote in {"localhost", "localhost.localdomain"} or hote.endswith((".local", ".internal", ".localhost")):
            return False
        port = p.port if p.port is not None else (443 if p.scheme.lower() == "https" else 80)
        if not 1 <= port <= 65535:
            return False
        try:
            adresses = (ipaddress.ip_address(hote),)
        except ValueError:
            try:
                hote = hote.encode("idna").decode("ascii")
            except UnicodeError:
                return False
            adresses = _adresses_hote(hote, port)
        return bool(adresses) and all(adresse.is_global for adresse in adresses)
    except (TypeError, ValueError):
        return False


def _filtrer_requete(route):
    """Filtre les chargements, redirections et sous-ressources du navigateur."""
    url = route.request.url
    if _url_autorisee(url):
        route.continue_()
    else:
        route.abort("blockedbyclient")


_RAISONS_HTTP = {401: "le site exige une connexion", 403: "le site refuse l'accès", 404: "page introuvable",
                 410: "page supprimée", 429: "le site limite les demandes"}


def _ouvrir_adresse(page, url: str, mission: str) -> str:
    """Ouvre une adresse. Renvoie "" si le site l'a bien servie, sinon « échec (raison) »."""
    if not _url_autorisee(url):
        return "adresse refusée (destination non publique ou invalide)"
    statut, raison = 0, ""
    try:
        reponse = page.goto(url, timeout=30000, wait_until="domcontentloaded")
        statut = reponse.status if reponse else 0
        if statut >= 400:
            raison = f"{_RAISONS_HTTP.get(statut, 'le site répond par une erreur')} (HTTP {statut})"
    except Exception as e:
        detail = str(e)
        raison = ("destination refusée par la politique de navigation" if "BLOCKED_BY_CLIENT" in detail else
                  "délai dépassé" if "Timeout" in detail else
                  "adresse introuvable" if "NAME_NOT_RESOLVED" in detail else
                  "fichier à télécharger, non lu" if "Download is starting" in detail else
                  "page impossible à charger")
    if not raison:
        return ""
    _cerveau_local().signaler_echec(mission, url, page.url if statut else "", raison, statut)
    return f"échec ({raison})"


def _observer_page(page) -> dict:
    """Lit la page ; une page qui ne se laisse pas lire ne doit pas arrêter toute la mission."""
    for essai in (1, 2):
        try:
            return page.evaluate(_JS_OBSERVER, ELEMENTS_MAX)
        except Exception:
            if page.is_closed():
                raise
            if essai == 1:
                page.wait_for_timeout(1500)
    return {"url": page.url, "titre": "", "texte": "", "elements": [], "nb_liens": 0}


def _ligne_journal(etape: int, d: dict, fait: str, adresse: str, cerveau) -> str:
    """Distingue la recherche lancée du lien ouvert ; les vérifications suivent sur leurs propres lignes."""
    echec = fait.startswith(("échec", "adresse refusée"))
    raison = fait[fait.find("(") + 1:-1] if echec and "(" in fait else fait
    if adresse and cerveau._est_recherche(adresse):
        moteur = cerveau.nom_moteur_url(adresse)
        return f"{etape}. 🔎 RECHERCHE {'ÉCHOUÉE' if echec else 'LANCÉE'} : {moteur}" + (f" — {raison}" if echec else "")
    if adresse and cerveau._est_url_web(adresse):
        if echec:
            return f"{etape}. ⛔ LIEN NON OUVERT : {adresse[:100]} — {raison}"
        return f"{etape}. 🔗 LIEN OUVERT : {adresse[:100]}" + (f" — {d.get('pourquoi', '')[:80]}" if d.get("pourquoi") else "")
    return f"{etape}. {d.get('action')} : {fait}" + (f" — {d.get('pourquoi', '')[:80]}" if d.get("pourquoi") else "")


def _executer(page, d: dict, obs: dict, arret: threading.Event) -> str:
    act = str(d.get("action", ""))
    elements = {e["id"]: e for e in obs.get("elements", [])}
    if act == "aller":
        url = str(d.get("url", ""))
        if not re.match(r"^https?://", url):
            return "adresse refusée (http/https seulement)"
        return _ouvrir_adresse(page, url, _etat["mission"]) or f"ouvert {url[:80]}"
    if act == "retour":
        page.go_back(timeout=20000)
        return "retour"
    if act == "attendre":
        page.wait_for_timeout(3500)
        return "attente"
    if act == "defiler":
        page.mouse.wheel(0, 900)
        return "défilement"
    try:
        n = int(d.get("id"))
    except (TypeError, ValueError):
        return "élément manquant"
    e = elements.get(n)
    if e is None:
        return f"élément {n} introuvable"
    cible = page.locator(f'[data-jarvis="{n}"]').first
    if act == "cliquer":
        if clic_risque(e) and not _attendre_accord(f"cliquer sur « {e.get('texte') or e.get('nom')} » ({obs.get('url', '')[:60]})", arret):
            return f"clic sur « {e.get('texte')} » REFUSÉ par l'utilisateur (ne réessaie pas)"
        # Pour un lien web, naviguer vers sa destination évite les timeouts causés
        # par les bandeaux et couches qui interceptent les clics des moteurs de recherche.
        destination = _url_lien_web(e, obs)
        if destination:
            erreur = _ouvrir_adresse(page, destination, _etat["mission"])
            if erreur:
                return erreur
            return f"page ouverte depuis le lien « {e.get('texte', '')[:50]} »"
        href = str(e.get("href") or "").strip()
        if e.get("tag") == "a" and href and not href.startswith("#"):
            return "adresse refusée (lien hors HTTP/HTTPS ou destination non publique)"
        cible.click(timeout=10000)
        return f"clic sur « {e.get('texte', '')[:50]} »"
    if act in ("ecrire", "choisir"):
        if champ_secret(e):
            return "REFUSÉ : champ de mot de passe ou de paiement, l'utilisateur doit le remplir lui-même"
        texte = str(d.get("texte", ""))[:300]
        if act == "choisir":
            cible.select_option(label=texte, timeout=10000)
            return f"choisi « {texte} »"
        cible.fill(texte, timeout=10000)
        if d.get("entree"):
            if not champ_de_recherche(e) and not _attendre_accord(f"envoyer le formulaire où j'ai écrit « {texte[:50]} » ({obs.get('url', '')[:60]})", arret):
                return "texte saisi, mais envoi du formulaire REFUSÉ par l'utilisateur"
            cible.press("Enter")
        return f"écrit « {texte[:50]} »" + (" + Entrée" if d.get("entree") else "")
    return f"action inconnue : {act}"


def _ouvrir_navigateur(p):
    profil = os.path.join(_core.DOSSIER_DONNEES, "navigateur_profil")
    os.makedirs(profil, exist_ok=True)
    options = {"headless": bool(_core.CONFIG.get("navigateur_invisible", False)), "viewport": {"width": 1280, "height": 860},
               "locale": "fr-FR", "accept_downloads": False, "service_workers": "block"}
    canal = str(_core.CONFIG.get("navigateur_canal", "msedge") or "")
    essais = ([{"channel": canal}] if canal else []) + [{}]
    chemin = os.environ.get("JARVIS_NAVIGATEUR_EXE")
    if chemin:
        essais.insert(0, {"executable_path": chemin})
    erreur = None
    for e in essais:
        try:
            ctx = p.chromium.launch_persistent_context(profil, **options, **e)
            ctx.route("**/*", _filtrer_requete)
            return ctx
        except Exception as ex:
            erreur = ex
    raise RuntimeError(f"Navigateur introuvable ({str(erreur)[:120]}).")


def _mission(mission: str, arret: threading.Event, discret: bool = False):
    from playwright.sync_api import sync_playwright
    journal, debut = _etat["journal"], time.time()
    reponse = ""
    cerveau = None
    try:
        cerveau = _cerveau_local()
        cerveau.demarrer(mission)
        with sync_playwright() as p:
            ctx = _ouvrir_navigateur(p)
            try:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                # Chaque mission repart d'un onglet neutre : elle ne réutilise pas
                # une page ou une session laissée par une mission précédente.
                page.goto("about:blank", wait_until="domcontentloaded", timeout=10000)
                for etape in range(1, ETAPES_MAX + 1):
                    if arret.is_set() or time.time() - debut > DUREE_MAX_S:
                        reponse = reponse or ("Mission arrêtée." if arret.is_set() else "Mission trop longue : je m'arrête là.")
                        if cerveau.etat()["sources"]:
                            reponse += "\n\n" + cerveau.rapport(mission)
                        break
                    _etat["etape"] = etape
                    try:
                        page.wait_for_load_state("domcontentloaded", timeout=15000)
                    except Exception:
                        pass
                    if ctx.pages and page not in ctx.pages:
                        page = ctx.pages[-1]
                    if len(ctx.pages) > 1:                       # un lien a ouvert un nouvel onglet : on le suit
                        page = ctx.pages[-1]
                    obs = _observer_page(page)
                    d = _decider(mission, obs, journal)
                    journal.extend(cerveau.evenements())
                    if d.get("action") == "terminer":
                        reponse = str(d.get("reponse") or cerveau.rapport(mission))
                        journal.append(f"{etape}. terminé")
                        break
                    adresse = str(d.get("url", "")) if d.get("action") == "aller" else ""
                    if d.get("action") == "cliquer":
                        element = next((e for e in obs.get("elements", []) if e["id"] == d.get("id")), {})
                        adresse = _url_lien_web(element, obs)
                    try:
                        fait = _executer(page, d, obs, arret)
                    except Exception as e:
                        fait = f"échec ({str(e).splitlines()[0][:100]})"
                    avant_journal = list(journal)
                    try:
                        page.wait_for_timeout(800)
                        try:
                            page.wait_for_load_state("domcontentloaded", timeout=10000)
                        except Exception:
                            pass
                        if len(ctx.pages) > 1:
                            page = ctx.pages[-1]
                        elif ctx.pages and page not in ctx.pages:
                            page = ctx.pages[-1]
                        if d.get("action") in ("aller", "cliquer"):
                            try:                                 # laisse aux pages lentes le temps d'afficher
                                page.wait_for_load_state("load", timeout=6000)
                            except Exception:
                                pass
                        apres = _observer_page(page)
                        cerveau.observer(mission, apres)
                        cerveau.noter_transition(mission, obs, d, fait, apres, avant_journal)
                    except Exception:
                        apres = obs
                    journal.append(_ligne_journal(etape, d, fait, adresse, cerveau))
                    journal.extend(cerveau.evenements())
                    _etat["message"] = journal[-1]
                else:
                    reponse = "Rapport partiel : limite d'étapes atteinte.\n\n" + cerveau.rapport(mission)
            finally:
                if not _core.CONFIG.get("navigateur_garder_ouvert", False):
                    ctx.close()
    except Exception as e:
        _core.logger.exception("Agent navigateur en échec")
        detail = str(e).splitlines()[0][:160] if str(e).splitlines() else "erreur inconnue"
        rapport = cerveau.rapport(mission) if cerveau is not None else "Aucune preuve n'a pu être collectée."
        reponse = f"Le navigateur s'est arrêté : {detail}\n\n{rapport}"
    if cerveau is not None:
        try:
            cerveau.terminer_mission(mission, reponse)
        except Exception:
            _core.logger.exception("Résumé du diagnostic de navigation impossible")
    _etat.update(actif=False, resultat=reponse, arret=None, attente=None)
    if discret:                                              # mission d'un agent de l'équipe : elle rend un seul rapport, à la fin
        return
    try:
        _core.parler(reponse)
    except Exception:
        pass
    _core.notifier("Navigateur : " + reponse[:200], "info")


def _demarrer(mission: str, discret: bool = False):
    """Lance la mission. Renvoie (fil, "") ou (None, raison du refus)."""
    mission = re.sub(r"\s+", " ", str(mission or "")).strip()[:500]
    if not mission:
        return None, "Quelle mission pour le navigateur ?"
    if not bibliotheque():
        return None, "Il manque la bibliothèque playwright : relance build_exe.bat (le navigateur Edge de Windows suffit ensuite)."
    with _verrou:
        if _etat["actif"]:
            return None, f"Le navigateur est déjà occupé : « {_etat['mission'][:80]} » (étape {_etat['etape']}). Dis « arrête le navigateur » pour l'interrompre."
        arret = threading.Event()
        _etat.update(actif=True, mission=mission, etape=0, journal=[], attente=None, arret=arret, resultat="", message="Ouverture…")
    fil = threading.Thread(target=_mission, args=(mission, arret, discret), daemon=True, name="jarvis-navigateur")
    fil.start()
    return fil, ""


def naviguer_pour_agent(mission: str, annuler: threading.Event) -> str:
    """Un agent de l'équipe se sert du navigateur : même fenêtre, mêmes garde-fous et même « oui » que « naviguer », mais il
    attend le rapport au lieu de le faire lire à voix haute. L'arrêt de l'équipe arrête la mission."""
    fil, refus = _demarrer(mission, discret=True)
    if fil is None:
        return "Erreur : " + refus
    arret = _etat["arret"]
    while fil.is_alive():
        if annuler.is_set() and arret is not None:
            arret.set()
        fil.join(0.3)
    return _etat["resultat"] or "Erreur : le navigateur n'a rien rapporté."


def naviguer(mission: str) -> str:
    """Outil : lance une mission dans un navigateur à part (en arrière-plan)."""
    fil, refus = _demarrer(mission)
    if fil is None:
        return refus
    return ("Je m'en occupe dans une fenêtre de navigateur à part : tu peux me regarder faire. "
            "Je te demanderai avant tout paiement ou envoi, et je te donne la réponse à la fin. "
            "(Réponds juste ça à l'utilisateur : la réponse arrivera toute seule.)")


def arreter() -> str:
    if not _etat["actif"] or _etat["arret"] is None:
        return "Le navigateur ne fait rien en ce moment."
    _etat["arret"].set()
    return "J'arrête la mission du navigateur."


def nouveau_tour():
    _etat["tour"] += 1


_RE_STOP = re.compile(r"\b(?:arrete|stoppe|stop|coupe|annule)(?: le| la)? (?:navigateur|mission(?: du navigateur)?)\b")
_NOMME = nommer("clique|cliquer|confirme|valide|autorise", "clic|dessus|navigateur|navigation|bouton", seul=False)
_RE_NON = re.compile(r"^\W*(?:non|annule|refuse|surtout pas|stop)\b")


def traiter_reflexe(t: str, original: str = ""):
    n = _norm(original or t)
    a = _etat.get("attente")
    if a:
        ecart = _etat["tour"] - a["tour"]
        dit = reponse(original or t, ecart, _NOMME, _RE_NON)
        if dit:
            a["accord"] = dit == "oui"
            a["evt"].set()
            return "D'accord, je continue." if a["accord"] else "Très bien, je ne clique pas."
        if ecart > 1 and est_un_oui(original or t, strict=True):       # la mission attend cette réponse : on repose la question
            a["tour"] = _etat["tour"]
            return f"Le navigateur veut {a['description']}. Tu confirmes ? Dis oui ou non."
    if _RE_STOP.search(n):
        return arreter()
    return None


def etat() -> dict:
    return {"actif": _etat["actif"], "mission": _etat["mission"], "etape": _etat["etape"], "journal": _etat["journal"][-150:],
            "attente": (_etat["attente"] or {}).get("description", ""), "resultat": _etat["resultat"], "message": _etat["message"],
            "bibliotheque": bibliotheque(), "invisible": bool(_core.CONFIG.get("navigateur_invisible", False)),
            "cerveau": _cerveau_local().etat()}


def diagnostic() -> dict:
    """Retourne le bilan local des moteurs, pages contrôlées et actions observées."""
    try:
        return {"ok": True, "rapport": _cerveau_local().rapport_diagnostic()}
    except Exception as e:
        _core.logger.exception("Rapport de diagnostic de l'agent indisponible")
        return {"ok": False, "rapport": "Impossible de produire le diagnostic : " + str(e).splitlines()[0][:180]}


def regler(cle: str, valeur) -> dict:
    if cle == "arreter":
        arreter()
    elif cle in ("accord", "refus") and _etat.get("attente"):
        _etat["attente"]["accord"] = cle == "accord"
        _etat["attente"]["evt"].set()
    elif cle == "invisible":
        _core.CONFIG["navigateur_invisible"] = bool(valeur)
        _core.sauvegarder_config()
    return etat()


def enregistrer(core):
    import sys
    global _core
    _core = core
    _cerveau_local().enregistrer(core)
    core.CONFIG.setdefault("navigateur_canal", "msedge")
    core.CONFIG.setdefault("navigateur_invisible", False)
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
    core.OUTILS_DISPONIBLES["naviguer"] = lambda mission="", **_: naviguer(mission)
    if "naviguer" not in {t["function"]["name"] for t in core.TOOLS}:
        core.TOOLS.append({"type": "function", "function": {
            "name": "naviguer",
            "description": "Confie une recherche Web au cerveau local de HAPPY : ouvre des pages, relève leurs extraits et rédige un rapport avec les sources consultées. "
                           "Pour une simple question, préfère rechercher_web.",
            "parameters": {"type": "object", "properties": {
                "mission": {"type": "string", "description": "La mission complète, avec tous les détails donnés par l'utilisateur."}},
                "required": ["mission"]}}})
    if isinstance(getattr(core, "GROUPES_OUTILS_MODULES", None), list):
        core.GROUPES_OUTILS_MODULES.append((r"navigat|site|compar|moins cher|trouve[- ]moi|r[ée]serv|billet|train|formulaire|va sur",
                                            {"naviguer"}))

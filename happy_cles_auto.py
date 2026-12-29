"""
H.A.P.P.Y. 7.3 -- CRÉATION DES CLÉS API PAR HAPPY LUI-MÊME (fenêtre pilotée)
============================================================================
Pour « Mes IA » : au lieu de faire créer dix clés à la main, HAPPY ouvre SA PROPRE fenêtre (Edge ou Chrome avec un profil à lui,
qui garde les connexions, comme le fait Latchkey ; sinon pywebview, comme le HUD) sur la
page de clés du service et fait la manipulation : clic sur « Create key », nom de la clé, confirmation, lecture de la clé
affichée. Dès qu'il faut un humain (connexion, captcha, code reçu par SMS ou e-mail, choix inattendu), la fenêtre est
MONTRÉE à l'utilisateur ; HAPPY reprend tout seul quand c'est fait. Si l'utilisateur copie lui-même sa clé, dans cette fenêtre
ou dans son navigateur, happy_connexion_auto la prend dans le presse-papiers.

Garde-fous (le pilote est un petit script, relancé à chaque tour, sans mémoire : tout l'état est ici, en Python) :
    * il n'agit que sur le site du service (liste d'hôtes) ; ailleurs (page de connexion Google, par exemple) il ne fait rien
      et la fenêtre est montrée ;
    * il ne clique que sur des boutons « créer / générer / confirmer » ; jamais sur ce qui parle de supprimer, révoquer,
      payer, s'abonner, changer d'offre ;
    * il ne coche que le choix que HAPPY lui donne (un bouton radio, une fois) ;
    * il n'accepte jamais des conditions d'utilisation : la fenêtre est montrée, c'est à l'utilisateur de décider ;
    * il ne remplit qu'un champ de nom (valeur « HAPPY ») ; jamais un mot de passe ; les champs « mot de passe » ne sont pas lus ;
    * beaucoup de sites masquent la clé et ne la donnent que par leur bouton « Copier » : après avoir demandé une clé, il clique
      dessus et retient ce que la page copie ;
    * il ne retient qu'un texte qui a la forme d'une clé ET qui est apparu après son passage ; la clé est ensuite TESTÉE chez
      le service lui-même (happy_passerelle) avant d'être gardée ;
    * au bout de quelques clics sans résultat, il s'arrête et passe la main (« bloqué »).
Les sites changent : ce pilote cherche les boutons par leur TEXTE, pas par leur position, et abandonne proprement s'il ne
comprend pas la page.
"""
import importlib.util
import json
import os
import re
import subprocess
import time
from urllib.parse import urlparse

NOM_CLE = "HAPPY"

# Le pilote. Appelé avec (config, état) en JSON ; renvoie un JSON {phase, etat, url, [cle], [raison], [action]}.
# phase : « attente » (rien à faire pour l'instant), « humain » (à toi), « cle » (une clé est apparue).
AGENT_JS = r"""
function (cfgS, etatS) {
  const cfg = JSON.parse(cfgS), st = JSON.parse(etatS || "{}");
  st.clics = st.clics || []; st.pas = (st.pas || 0) + 1;
  const sortie = (phase, plus) => {
    plus = plus || {};
    if (phase === "humain" && plus.raison !== "bloque") st.pas = 0;       // l'humain prend le temps qu'il lui faut
    return JSON.stringify(Object.assign({ phase: phase, etat: st, url: location.href }, plus));
  };
  if (!cfg.hotes.some(h => location.hostname === h || location.hostname.endsWith("." + h))) return sortie("humain", { raison: "page" });

  const vis = el => { if (!el || !el.getBoundingClientRect) return false; const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none"; };
  const txt = el => String(el.innerText || el.value || el.getAttribute("aria-label") || el.title || "").trim().replace(/\s+/g, " ");

  // 0) ce que la page copie elle-même (son bouton « Copier ») : retenu ici, dans la page
  const copies = window.__happyCopies = window.__happyCopies || [];
  if (!window.__happyEcoute) {
    window.__happyEcoute = true;
    const noter = t => { t = String(t || "").trim(); if (t.length >= 20 && t.length <= 2000 && copies.indexOf(t) < 0) copies.push(t); };
    try {
      const cb = navigator.clipboard;
      if (cb) {
        const texte = cb.writeText && cb.writeText.bind(cb), ecrire = cb.write && cb.write.bind(cb);
        cb.writeText = t => { noter(t); return texte ? texte(t).catch(() => {}) : Promise.resolve(); };
        cb.write = l => { Array.from(l || []).forEach(i => { try { i.getType("text/plain").then(b => b.text()).then(noter).catch(() => {}); } catch (e) {} });
          return ecrire ? ecrire(l).catch(() => {}) : Promise.resolve(); };
      }
    } catch (e) {}
    window.addEventListener("copy", e => {
      const a = document.activeElement, champ = a && a.type !== "password" && typeof a.selectionStart === "number" ? a.value.slice(a.selectionStart, a.selectionEnd) : "";
      noter((e.clipboardData && e.clipboardData.getData("text/plain")) || champ || String(getSelection() || "")); });
  }

  // toute la page, y compris les composants (shadow DOM) et les cadres du même site
  const racines = [document];
  for (let i = 0; i < racines.length && racines.length < 200; i++) racines[i].querySelectorAll("*").forEach(e => {
    if (e.shadowRoot) racines.push(e.shadowRoot);
    else if (e.tagName === "IFRAME") try { if (e.contentDocument && e.contentDocument.body) racines.push(e.contentDocument); } catch (x) {} });
  const tous = sel => racines.reduce((l, r) => l.concat(Array.from(r.querySelectorAll(sel))), []);

  // 1) une clé vient-elle d'apparaître ? (un champ « mot de passe » n'est lu que si la page l'a verrouillé APRÈS notre demande : une clé masquée)
  const forme = new RegExp("^(?:" + cfg.forme + ")$");
  const bruts = [document.body.innerText || ""];
  racines.slice(1).forEach(r => bruts.push(r.body ? r.body.innerText : Array.from(r.children).filter(e => !/^(STYLE|SCRIPT)$/.test(e.tagName)).map(e => e.innerText || "").join("\n")));
  tous("input:not([type=password]),textarea,code,pre" + (st.clics.length && !cfg.faible ? ",input[type=password][readonly]" : "")).forEach(e => bruts.push(e.value || "", e.textContent || ""));
  const jetons = [];
  const EXEMPLE = /your|example|exemple|placeholder|key_?here|x{6,}|0{10,}/i;          // « sk_your_key_here » dans un exemple de code
  const refuses = cfg.refuses || [];
  bruts.join("\n").split(/[\s"'`<>(),;=:]+/).forEach(t => { if (t.length >= 20 && t.length <= 300 && forme.test(t) && !EXEMPLE.test(t) && jetons.indexOf(t) < 0 && refuses.indexOf(t) < 0) jetons.push(t); });
  // copié par la page : la bonne forme, ou n'importe quel jeton si les clés de ce service n'ont pas de début connu (le service tranche)
  for (const c of copies) for (const t of c.split(/[\s"'`<>(),;=]+/))
    if (t.length >= 20 && t.length <= 300 && refuses.indexOf(t) < 0 && (forme.test(t) || (cfg.faible && /[0-9]/.test(t) && /[A-Za-z]/.test(t) && !/[:\/]/.test(t))))
      return sortie("cle", { cle: t });
  if (!st.avant) st.avant = jetons.slice();                         // premier passage : ce qui est déjà là n'est pas à nous
  else if (!cfg.faible || st.clics.some(x => x !== "menu") || st.pas > 12) {         // forme peu reconnaissable : seulement après avoir demandé une clé
    const neuf = jetons.filter(t => st.avant.indexOf(t) < 0); if (neuf.length) return sortie("cle", { cle: neuf[0] }); }

  // 2) faut-il un humain ?
  const corps = (document.body.innerText || "").toLowerCase();
  if (document.querySelector('iframe[src*="recaptcha"],iframe[src*="hcaptcha"],iframe[src*="challenges.cloudflare"],.g-recaptcha,.h-captcha,.cf-turnstile')
      || /verify (that )?you are (a )?human|are you human|captcha|code de v[ée]rification|verification code|enter the code|v[ée]rifiez que vous/.test(corps))
    return sortie("humain", { raison: "verification" });
  if (Array.from(document.querySelectorAll("input[type=password]")).some(vis)) return sortie("humain", { raison: "connexion" });
  if (st.clics.length > 14) return sortie("humain", { raison: "bloque" });

  // 2b) un choix demandé par HAPPY sur la page (bouton radio, par exemple « All repositories » chez GitHub), une seule fois
  if (cfg.cocher && !st.coche) {
    const voulu = new RegExp(cfg.cocher, "i");
    const libelle = r => { const l = r.closest("label") || (r.id && document.querySelector('label[for="' + r.id + '"]')); return l ? txt(l) : txt(r); };
    const radio = Array.from(document.querySelectorAll("input[type=radio]")).find(r => !r.disabled && voulu.test(libelle(r)));
    if (radio) {
      st.coche = true;
      if (!radio.checked) { radio.click(); return sortie("attente", { action: "cocher" }); }
    }
  }

  // 3) agir : uniquement créer / confirmer
  const INTERDIT = /delete|remove|revoke|regenerate|rotate|supprim|r[ée]voqu|upgrade|subscribe|billing|payment|checkout|abonn|paiement/i;
  const CREER = /^(\+\s*)?(create|generate|get|add|new)\b.{0,30}\b(keys?|tokens?)\b|^(cr[ée]er|g[ée]n[ée]rer|obtenir|ajouter|nouvelle).{0,30}\b(cl[ée]s?|jeton|token)\b|^(create|generate|new)$/i;
  const CONFIRMER = /^(create|generate|cr[ée]er|g[ée]n[ée]rer|submit|continue|confirm|valider|save|enregistrer|next|suivant)\b.{0,20}$/i;
  const BOUTON = "button,a,[role=button],input[type=submit]";
  const boutons = racine => (racine === document ? tous(BOUTON) : Array.from(racine.querySelectorAll(BOUTON)))
    .filter(e => vis(e) && !e.disabled && e.getAttribute("aria-disabled") !== "true");
  // ce qui est affiché AVANT de demander la clé (numéros de compte...) n'est pas la clé
  const cliquer = (el, etiquette) => { if (cfg.faible) st.avant = st.avant.concat(jetons); st.clics.push(etiquette); st.depuis = 0; el.click(); };
  const nb = e => st.clics.filter(x => x === e).length;

  const dlg = tous("[role=dialog],[aria-modal=true],dialog[open],.modal.show,.modal.open").find(vis);
  // 3b) la clé est demandée mais ne se lit pas : le bouton « Copier » de la page (celui de la boîte de dialogue d'abord)
  st.depuis = (st.depuis || 0) + 1;
  const demandee = st.clics.some(x => /^(page|dlg):/.test(x));
  if (demandee && (dlg || st.depuis > 2) && nb("copier") < 4) {
    const COPIER = /^(copy|copier|copi[ée]|content_copy|clipboard)\b|\bcopy\b.{0,12}\b(key|token|secret|clipboard)\b|copier la cl[ée]/i;
    const nom = b => [txt(b), b.getAttribute("aria-label"), b.title, b.getAttribute("data-testid"), b.getAttribute("data-tooltip"), (b.querySelector("svg title") || {}).textContent]
      .concat(Array.from(b.querySelectorAll("svg,i,span")).map(x => (x.getAttribute("class") || "").split(/\s+/).filter(c => /copy|clipboard/i.test(c)).length ? "copy" : ""));
    const AUTRE = /\b(organi[sz]ation|org|project|account|user|name|e-?mail|url|link|endpoint|model|curl|command|snippet|code|projet|compte|nom|lien|mod[eè]le)\b/i;
    const vus = window.__happyBoutons = window.__happyBoutons || new WeakSet();
    const c = boutons(dlg || document).find(b => !vus.has(b) && nom(b).some(n => n && COPIER.test(n)) && !nom(b).slice(0, 5).some(n => n && AUTRE.test(n)) && !INTERDIT.test(txt(b)));
    if (c) { vus.add(c); st.clics.push("copier"); st.depuis = 0; c.click(); return sortie("attente", { action: "copier" }); }
  }
  if (demandee && st.depuis > 8) return sortie("humain", { raison: "copier" });
  if (dlg) {
    // conditions d'utilisation à accepter : c'est à l'utilisateur de le faire, jamais à HAPPY
    if (/terms (of|and)|privacy policy|i (agree|accept)|you agree|conditions (d'utilisation|g[ée]n[ée]rales)|j'accepte/i.test(dlg.innerText || "")) return sortie("humain", { raison: "conditions" });
    const champs = Array.from(dlg.querySelectorAll("input:not([type]),input[type=text],input[type=search],textarea")).filter(e => vis(e) && !e.value && !e.readOnly);
    if (champs.length) {
      const c = champs[0], proto = c.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(proto, "value").set.call(c, cfg.nom || "HAPPY");       // compatible React / Vue
      c.dispatchEvent(new Event("input", { bubbles: true })); c.dispatchEvent(new Event("change", { bubbles: true }));
      return sortie("attente", { action: "nom" });
    }
    if (nb("copier")) return sortie("attente", {});                  // la clé est dans cette boîte : « Continuer » la fermerait pour de bon
    const ok = boutons(dlg).find(b => CONFIRMER.test(txt(b)) && !INTERDIT.test(txt(b)));
    if (ok && nb("dlg:" + txt(ok)) < 2) { cliquer(ok, "dlg:" + txt(ok)); return sortie("attente", { action: "confirmer" }); }
    return sortie("attente");
  }
  const creer = boutons(document).find(b => CREER.test(txt(b)) && !INTERDIT.test(txt(b)));
  if (creer && (!cfg.cocher || st.coche) && nb("page:" + txt(creer)) < 2) { cliquer(creer, "page:" + txt(creer)); return sortie("attente", { action: "creer" }); }
  // connecté, mais sur l'accueil : l'entrée « API keys » du menu (CLōD n'a pas d'adresse connue pour cette page)
  const menu = st.pas > 3 && !st.clics.length && boutons(document).find(b => /^(api[ -]?keys?|cl[ée]s? (d')?api)$/i.test(txt(b)));
  if (menu) { st.clics.push("menu"); st.pas = 0; menu.click(); return sortie("attente", { action: "menu" }); }
  if (boutons(document).some(b => /^(sign ?in|log ?in|se connecter|connexion|continue with|continuer avec|sign ?up|s'inscrire|get started)/i.test(txt(b))))
    return sortie("humain", { raison: "connexion" });
  // connecté, mais arrivé sur l'accueil du service au lieu de la page des clés : HAPPY y retourne (sauf si un formulaire attend l'utilisateur)
  const ici = u => String(u).split(/[?#]/)[0].replace(/\/$/, "");
  if (cfg.url && st.pas > 6 && !st.clics.length && (st.retours || 0) < 2 && ici(location.href) !== ici(cfg.url)
      && !Array.from(document.querySelectorAll("input,textarea,select")).some(e => vis(e) && e.type !== "search")) {
    st.retours = (st.retours || 0) + 1; st.pas = 0;
    setTimeout(() => { location.href = cfg.url; }, 50);
    return sortie("attente", { action: "retour" });
  }
  if (st.pas > 45) return sortie("humain", { raison: "bloque" });
  return sortie("attente");
}
"""


def config(url_cle: str, forme: str) -> dict:
    """Réglages du pilote pour un service : hôtes autorisés (le site de la page de clés), forme d'une clé, nom de la clé créée."""
    hote = urlparse(url_cle).hostname or ""
    return {"hotes": [hote] if hote else [], "forme": forme, "nom": NOM_CLE, "url": url_cle}


def script(cfg: dict, etat: dict) -> str:
    donnees = {k: v for k, v in cfg.items() if k != "agent"}     # « agent » : un autre pilote que celui des clés (happy_mail)
    return "(%s)(%s, %s)" % (cfg.get("agent") or AGENT_JS, json.dumps(json.dumps(donnees)), json.dumps(json.dumps(etat or {})))


def pas(nav, cfg: dict, etat: dict) -> dict:
    """Un tour du pilote dans la fenêtre `nav`. Ne lève jamais : une page qui charge ou une erreur donne « attente »."""
    try:
        brut = nav.evaluer(script(cfg, etat))
        r = json.loads(brut) if isinstance(brut, str) else None
        if isinstance(r, dict) and r.get("phase") in ("attente", "humain", "cle"):
            r.setdefault("etat", etat or {})
            return r
    except Exception:
        pass
    return {"phase": "attente", "etat": etat or {}, "muet": True}


# ---------------------------------------------------------------- la vraie fenêtre (pywebview)
class FenetreWebview:
    """Fenêtre de HAPPY, cachée tant que le pilote travaille seul, montrée quand il faut l'humain."""

    def __init__(self, titre: str, url: str):
        import webview
        self._w = webview.create_window(titre, url, width=1000, height=760, hidden=True)
        self._direct = False
        self.fermee = False
        self._w.events.closed += self._noter_fermee

    def _noter_fermee(self, *a):
        self.fermee = True

    def evaluer(self, js: str):
        if not self._direct:
            try:
                return self._w.evaluate_js(js)
            except Exception as e:
                # evaluate_js passe par eval(), que certains sites interdisent (CSP) : le script n'a alors pas tourné
                if "EvalError" not in str(e):
                    raise
                self._direct = True
        return self._w.run_js(js)

    def montrer(self):
        self._w.show()

    def fermer(self):
        self._w.destroy()


# ---------------------------------------------------------------- un vrai navigateur, avec un profil à HAPPY
PROFIL = "connexions_profil"      # sous DOSSIER_DONNEES ; jamais dans les sauvegardes (happy_sauvegarde)
ARGS_NAVIGATEUR = ["--no-first-run", "--no-default-browser-check", "--remote-debugging-port=0", "--new-window"]
DEMARRAGE_S = 20


def _exe() -> str:
    import happy_portfolio
    return os.environ.get("JARVIS_NAVIGATEUR_EXE") or happy_portfolio._navigateur_exe()


def navigateur_dispo() -> bool:
    """Edge ou Chrome est installé et HAPPY sait lui parler."""
    try:
        return dispo() and importlib.util.find_spec("playwright") is not None and bool(_exe())
    except Exception:
        return False


class FenetreNavigateur:
    """Edge (ou Chrome) lancé normalement, dans une fenêtre visible et un profil réservé à HAPPY : l'utilisateur s'y connecte lui-même,
    Google compris, et reste connecté la fois suivante. Rien n'est maquillé : un site peut voir que c'est un navigateur piloté.
    `evaluer`, `montrer`, `revenir` et `fermer` doivent être appelées du même fil (contrainte de Playwright)."""

    def __init__(self, url: str):
        profil = _profil()
        os.makedirs(profil, exist_ok=True)
        self._url, self._hotes = url, config(url, "")["hotes"]
        self._port = os.path.join(profil, "DevToolsActivePort")
        if os.path.exists(self._port):
            os.remove(self._port)                        # reste d'une ancienne fenêtre
        self._pw = self._nav = self._page = None
        self._debut, self.fermee, self._retours = time.time(), False, 0
        self._proc = subprocess.Popen([_exe(), "--user-data-dir=" + profil, *ARGS_NAVIGATEUR, url],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _relier(self):
        try:
            with open(self._port, encoding="utf-8") as f:
                port = int(f.readline())
        except (OSError, ValueError):
            if time.time() - self._debut > DEMARRAGE_S:
                self.fermee = True                       # injoignable : il reste la clé que l'utilisateur copie
            raise ConnectionError()                      # il démarre encore
        from playwright.sync_api import sync_playwright
        self._pw = self._pw or sync_playwright().start()
        self._nav = self._pw.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=8000)

    def _du_service(self, page) -> bool:
        h = urlparse(page.url).hostname or ""
        return any(h == x or h.endswith("." + x) for x in self._hotes)

    def _pages(self) -> list:
        return [p for c in self._nav.contexts for p in c.pages if not p.is_closed()] if self._nav.is_connected() else []

    def evaluer(self, js: str):
        if self._nav is None:
            self._relier()
        pages = self._pages()
        if not pages:
            self.fermee = True
            raise ConnectionError()
        if self._page not in pages or not self._du_service(self._page):   # « Continuer avec Google » ouvre parfois un autre onglet
            self._page = next((p for p in pages if self._du_service(p)), self._page if self._page in pages else pages[-1])
        cdp = self._page.context.new_cdp_session(self._page)              # marche aussi sur les pages qui interdisent eval()
        try:
            r = cdp.send("Runtime.evaluate", {"expression": js, "returnByValue": True, "userGesture": True, "timeout": 5000})
        finally:
            cdp.detach()
        if r.get("exceptionDetails"):
            raise ConnectionError()
        return r["result"].get("value")

    def refusee(self) -> bool:
        """Google affiche « Ce navigateur ou cette application ne sont peut-être pas sécurisés »."""
        try:
            return any(re.match(r"https://accounts\.google\.[a-z.]+/.*signin/rejected", p.url) for p in self._pages()) if self._nav else False
        except Exception:
            return False

    def revenir(self):
        """Après une connexion, beaucoup de sites renvoient à leur accueil : retour à la page des clés, une seule fois."""
        if self._retours or self._page is None or len(self._pages()) != 1 or not self._du_service(self._page):
            return
        if urlparse(self._page.url).path.rstrip("/") != urlparse(self._url).path.rstrip("/"):
            self._retours += 1
            self._page.goto(self._url, wait_until="commit", timeout=15000)

    def montrer(self):
        if self._page is not None:
            self._page.bring_to_front()

    def fermer(self):
        try:
            if self._nav is not None and self._nav.is_connected():
                self._nav.new_browser_cdp_session().send("Browser.close")
        except Exception:
            pass                                         # il se ferme pendant la réponse
        try:
            if self._pw is not None:
                self._pw.stop()
        except Exception:
            pass
        try:
            self._proc.wait(timeout=8)                   # le profil doit être libre avant le service suivant
        except subprocess.TimeoutExpired:
            self._proc.terminate()


def _profil() -> str:
    import happy_passerelle
    return os.path.join(happy_passerelle._core.DOSSIER_DONNEES, PROFIL)


def profil_present() -> bool:
    return os.path.isdir(_profil())


def effacer_profil() -> bool:
    """Efface le profil de la fenêtre de connexion : les comptes ouverts dedans (Google, GitHub…) sont oubliés sur ce PC.
    Il est d'abord renommé : si la fenêtre est encore ouverte, Windows refuse et rien n'est effacé à moitié."""
    import shutil
    profil = _profil()
    if os.path.islink(profil):
        os.unlink(profil)
        return True
    if not os.path.isdir(profil):
        return True
    poubelle = f"{profil}.efface-{int(time.time())}"
    try:
        os.rename(profil, poubelle)
    except OSError:
        return False
    shutil.rmtree(poubelle, ignore_errors=True)
    return not os.path.exists(poubelle)


def dispo() -> bool:
    """Vrai si HAPPY tourne dans sa fenêtre d'application (pywebview) : seul cas où il peut ouvrir une fenêtre à lui."""
    try:
        import webview
        return bool(webview.windows)
    except Exception:
        return False


def ouvrir(nom_service: str, url: str):
    if navigateur_dispo():
        try:
            return FenetreNavigateur(url)
        except Exception:
            pass                                         # Edge n'a pas démarré : la fenêtre de l'application
    return FenetreWebview("HAPPY : connexion de " + nom_service, url)

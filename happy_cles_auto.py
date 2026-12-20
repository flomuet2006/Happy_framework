"""
H.A.P.P.Y. 7.3 -- CRÉATION DES CLÉS API PAR HAPPY LUI-MÊME (fenêtre pilotée)
============================================================================
Pour « Mes IA » : au lieu de faire créer dix clés à la main, HAPPY ouvre SA PROPRE fenêtre (pywebview, comme le HUD) sur la
page de clés du service et fait la manipulation : clic sur « Create key », nom de la clé, confirmation, lecture de la clé
affichée. Dès qu'il faut un humain (connexion, captcha, code reçu par SMS ou e-mail, choix inattendu), la fenêtre est
MONTRÉE à l'utilisateur ; HAPPY reprend tout seul quand c'est fait. Si rien ne marche, l'ancien geste (copier la clé) reste
valable : le presse-papiers est surveillé en parallèle par happy_passerelle.

Garde-fous (le pilote est un petit script, relancé à chaque tour, sans mémoire : tout l'état est ici, en Python) :
    * il n'agit que sur le site du service (liste d'hôtes) ; ailleurs (page de connexion Google, par exemple) il ne fait rien
      et la fenêtre est montrée ;
    * il ne clique que sur des boutons « créer / générer / confirmer » ; jamais sur ce qui parle de supprimer, révoquer,
      payer, s'abonner, changer d'offre ;
    * il ne coche que le choix que HAPPY lui donne (un bouton radio, une fois) ;
    * il ne remplit qu'un champ de nom (valeur « HAPPY ») ; jamais un mot de passe ; les champs « mot de passe » ne sont pas lus ;
    * il ne retient qu'un texte qui a la forme d'une clé ET qui est apparu après son passage ; la clé est ensuite TESTÉE chez
      le service lui-même (happy_passerelle) avant d'être gardée ;
    * au bout de quelques clics sans résultat, il s'arrête et passe la main (« bloqué »).
Les sites changent : ce pilote cherche les boutons par leur TEXTE, pas par leur position, et abandonne proprement s'il ne
comprend pas la page.
"""
import json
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

  // 1) une clé vient-elle d'apparaître ? (les champs « mot de passe » ne sont jamais lus)
  const forme = new RegExp("^(?:" + cfg.forme + ")$");
  const bruts = [document.body.innerText || ""];
  document.querySelectorAll("input:not([type=password]),textarea,code,pre").forEach(e => bruts.push(e.value || "", e.textContent || ""));
  const jetons = [];
  bruts.join("\n").split(/[\s"'`<>(),;=:]+/).forEach(t => { if (t.length >= 20 && t.length <= 300 && forme.test(t) && jetons.indexOf(t) < 0) jetons.push(t); });
  if (!st.avant) st.avant = jetons.slice();                         // premier passage : ce qui est déjà là n'est pas à nous
  else { const neuf = jetons.filter(t => st.avant.indexOf(t) < 0); if (neuf.length) return sortie("cle", { cle: neuf[0] }); }

  // 2) faut-il un humain ?
  const corps = (document.body.innerText || "").toLowerCase();
  if (document.querySelector('iframe[src*="recaptcha"],iframe[src*="hcaptcha"],iframe[src*="challenges.cloudflare"],.g-recaptcha,.h-captcha,.cf-turnstile')
      || /verify (that )?you are (a )?human|are you human|captcha|code de v[ée]rification|verification code|enter the code|v[ée]rifiez que vous/.test(corps))
    return sortie("humain", { raison: "verification" });
  if (Array.from(document.querySelectorAll("input[type=password]")).some(vis)) return sortie("humain", { raison: "connexion" });
  if (st.clics.length > 10) return sortie("humain", { raison: "bloque" });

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
  const boutons = racine => Array.from(racine.querySelectorAll("button,a,[role=button],input[type=submit]"))
    .filter(e => vis(e) && !e.disabled && e.getAttribute("aria-disabled") !== "true");
  const cliquer = (el, etiquette) => { st.clics.push(etiquette); el.click(); };
  const nb = e => st.clics.filter(x => x === e).length;

  const dlg = Array.from(document.querySelectorAll("[role=dialog],[aria-modal=true],dialog[open],.modal.show,.modal.open")).find(vis);
  if (dlg) {
    const champs = Array.from(dlg.querySelectorAll("input:not([type]),input[type=text],input[type=search],textarea")).filter(e => vis(e) && !e.value && !e.readOnly);
    if (champs.length) {
      const c = champs[0], proto = c.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(proto, "value").set.call(c, cfg.nom || "HAPPY");       // compatible React / Vue
      c.dispatchEvent(new Event("input", { bubbles: true })); c.dispatchEvent(new Event("change", { bubbles: true }));
      return sortie("attente", { action: "nom" });
    }
    const ok = boutons(dlg).find(b => CONFIRMER.test(txt(b)) && !INTERDIT.test(txt(b)));
    if (ok && nb("dlg:" + txt(ok)) < 2) { cliquer(ok, "dlg:" + txt(ok)); return sortie("attente", { action: "confirmer" }); }
    return sortie("attente");
  }
  const creer = boutons(document).find(b => CREER.test(txt(b)) && !INTERDIT.test(txt(b)));
  if (creer && (!cfg.cocher || st.coche) && nb("page:" + txt(creer)) < 2) { cliquer(creer, "page:" + txt(creer)); return sortie("attente", { action: "creer" }); }
  if (boutons(document).some(b => /^(sign ?in|log ?in|se connecter|connexion|continue with|continuer avec|sign ?up|s'inscrire|get started)/i.test(txt(b))))
    return sortie("humain", { raison: "connexion" });
  if (st.pas > 45) return sortie("humain", { raison: "bloque" });
  return sortie("attente");
}
"""


def config(url_cle: str, forme: str) -> dict:
    """Réglages du pilote pour un service : hôtes autorisés (le site de la page de clés), forme d'une clé, nom de la clé créée."""
    hote = urlparse(url_cle).hostname or ""
    return {"hotes": [hote] if hote else [], "forme": forme, "nom": NOM_CLE}


def script(cfg: dict, etat: dict) -> str:
    return "(%s)(%s, %s)" % (AGENT_JS, json.dumps(json.dumps(cfg)), json.dumps(json.dumps(etat or {})))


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
    return {"phase": "attente", "etat": etat or {}}


# ---------------------------------------------------------------- la vraie fenêtre (pywebview)
class FenetreWebview:
    """Fenêtre de HAPPY, cachée tant que le pilote travaille seul, montrée quand il faut l'humain."""

    def __init__(self, titre: str, url: str):
        import webview
        self._w = webview.create_window(titre, url, width=1000, height=760, hidden=True)

    def evaluer(self, js: str):
        return self._w.evaluate_js(js)

    def montrer(self):
        self._w.show()

    def fermer(self):
        self._w.destroy()


def dispo() -> bool:
    """Vrai si HAPPY tourne dans sa fenêtre d'application (pywebview) : seul cas où il peut ouvrir une fenêtre à lui."""
    try:
        import webview
        return bool(webview.windows)
    except Exception:
        return False


def ouvrir(nom_service: str, url: str):
    return FenetreWebview("HAPPY : connexion de " + nom_service, url)

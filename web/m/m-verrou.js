/* HAPPY — téléphone : ouvrir l'appli avec Face ID (ou le visage / l'empreinte sur Android).
   Le téléphone reconnaît son propriétaire et signe un défi du PC (norme WebAuthn) ; aucune image ne sort d'ici.
   Le vrai verrou est sur le PC (happy_mobile.py, classe Verrou) : sans cette signature, il ne répond à rien. Cet écran ne fait que demander.
   API : HAPPY_VERROU.preparer(requete, jeton, reprise) · actif() · demander(ouverture) → promesse · oublier() */
(() => {
  "use strict";
  const CLE = "happy.m.verrou", APPLE = /iPhone|iPad|Macintosh/.test(navigator.userAgent), PAUSE = 300e3;
  const $ = s => document.querySelector(s), attendre = ms => new Promise(ok => setTimeout(ok, ms));
  const lire = () => { try { return JSON.parse(localStorage.getItem(CLE)); } catch { return null; } };       // {id, site} : de quoi demander Face ID, même sans le PC
  const garder = v => { try { v ? localStorage.setItem(CLE, JSON.stringify(v)) : localStorage.removeItem(CLE); } catch {} };
  const octets = t => Uint8Array.from(atob(t.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
  const texte = b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  let requete = null, jeton = () => null, reprise = () => {}, ecran = null, attente = null, finir = null, enCours = false, parti = 0, debut = false, relance = false;
  const envoyer = corps => requete("verrou", corps, 12000);

  /** Demande au téléphone de reconnaître son propriétaire. Rend ce que le PC doit vérifier. */
  async function signer(d) {
    const c = await navigator.credentials.get({ publicKey: { challenge: octets(d.defi), rpId: d.site, userVerification: "required", timeout: 60000,
      allowCredentials: [{ type: "public-key", id: octets(d.cle), transports: ["internal"] }],
      ...(d.sel ? { extensions: { prf: { eval: { first: octets(d.sel) } } } } : {}) } });
    const secret = d.sel && c.getClientExtensionResults().prf?.results?.first;      // signer l'installeur : ce que seul ce téléphone sait refaire
    return { client: texte(c.response.clientDataJSON), donnees: texte(c.response.authenticatorData), signature: texte(c.response.signature), ...(secret ? { secret: texte(secret) } : {}) };
  }

  function dessiner() {
    ecran = document.createElement("div"); ecran.id = "hb-verrou"; ecran.setAttribute("role", "dialog"); ecran.setAttribute("aria-modal", "true"); ecran.setAttribute("aria-labelledby", "vr-titre"); ecran.hidden = true;
    ecran.innerHTML = `<div class="vr-scan" aria-hidden="true"><svg viewBox="0 0 200 200">
      <path class="coin" d="M14 52V14h38M148 14h38v38M186 148v38h-38M52 186H14v-38"/>
      <g class="maille"><path d="M100 34 70 42 54 66 52 98 62 130 82 156 100 164 118 156 138 130 148 98 146 66 130 42z"/>
      <path d="M70 42 100 58 130 42M54 66 80 74 100 58 120 74 146 66M52 98 62 88 74 82 86 88 74 93 62 88M148 98 138 88 126 82 114 88 126 93 138 88M80 74 74 82M120 74 126 82M86 88 100 58 114 88M100 58v50M86 88 92 112 100 117 108 112 114 88M62 130 74 93 92 112M138 130 126 93 108 112M84 135 100 130 116 135 100 142zM62 130 84 135 82 156M138 130 116 135 118 156M92 112 84 135M108 112 116 135M100 142v22"/></g>
      <g class="points"><circle cx="74" cy="87.500" r="3"/><circle cx="126" cy="87.500" r="3"/><circle cx="100" cy="117" r="3"/><circle cx="84" cy="135" r="2.500"/><circle cx="116" cy="135" r="2.500"/></g>
      <path class="coche" pathLength="100" d="M66 102l24 24 46-52"/></svg><i></i></div>
      <h2 id="vr-titre">Identification</h2><p class="vr-mot" role="status"></p>
      <button type="button" class="vr-ouvrir">${APPLE ? "Ouvrir avec Face ID" : "Ouvrir avec mon visage ou mon empreinte"}</button>
      <button type="button" class="vr-aide">Ça ne marche pas ?</button>`;
    document.body.appendChild(ecran);
    ecran.querySelector(".vr-ouvrir").onclick = () => essayer(false);
    ecran.querySelector(".vr-aide").onclick = () => dire("Sur ton PC, dans Réglages › Téléphone, retire ce téléphone, puis relie-le avec un nouveau code.");
  }
  const dire = t => { ecran.querySelector(".vr-mot").textContent = t; };
  function montrer(oui) { if (!ecran) dessiner(); ecran.hidden = !oui; ecran.className = ""; $("#vue-app").inert = oui; document.body.toggleAttribute("data-verrou", oui); if (oui) document.activeElement?.blur(); }

  async function essayer(seul) {
    if (enCours) return; enCours = true; ecran.className = "cherche"; dire("");
    try {
      if (debut) await envoyer({ action: "fermer" });                             // l'appli vient de s'ouvrir : le PC oublie la fois d'avant
      const d = await envoyer({ action: "defi" }), garde = lire();
      if (d.statut === 401) { oublier(); return; }                               // téléphone retiré sur le PC : la page d'appairage prend la suite
      if (d.ok && !d.actif) { garder(null); return ouvrir(); }                    // verrou retiré depuis
      if (d.ok) garder({ id: d.cle, site: d.site });
      else if (!d.reseau && d.statut < 500) { dire(d.message || d.erreur || "Réessaie."); ecran.className = "non"; return; }
      const s = await signer(d.ok ? d : { defi: texte(crypto.getRandomValues(new Uint8Array(32))), site: garde.site, cle: garde.id });
      if (d.ok) {
        const r = await envoyer({ action: "ouvrir", ...s });
        if (!r.ok) { ecran.className = "non"; dire(r.message || "PC injoignable : réessaie."); return; }
      }                                                                          // PC éteint : on ouvre les pages gardées ; il redemandera à son retour
      await ouvrir();
    } catch (e) {
      ecran.className = "non"; dire(seul ? "" : e?.name === "NotAllowedError" ? "Pas reconnu, ou annulé. Réessaie." : "Le téléphone n'a pas pu te reconnaître. Réessaie.");
    } finally { enCours = false; if (relance) { relance = false; if (attente && !document.hidden) essayer(true); } }
  }
  async function ouvrir() {
    const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
    ecran.className = "oui"; dire("Accès autorisé"); debut = false; await attendre(calme ? 150 : 650);
    parti = 0; const f = finir; finir = attente = null; f?.();                     // l'appli démarre derrière, pendant que le visage devient le noyau
    window.dispatchEvent(new Event("happy:ouvert"));
    const noyau = $("#hb-noyau"), n = noyau?.getBoundingClientRect(), v = ecran.querySelector(".vr-scan").getBoundingClientRect();
    if (!calme && !document.hidden && n?.width) {
      ecran.style.setProperty("--vx", n.left + n.width / 2 - v.left - v.width / 2 + "px"); ecran.style.setProperty("--vy", n.top + n.height / 2 - v.top - v.height / 2 + "px"); ecran.style.setProperty("--vz", n.width / v.width);
      $("#vue-app").inert = false; ecran.className = "envol"; noyau.classList.add("nait"); await attendre(750); noyau.classList.remove("nait");
    }
    if (!attente) montrer(document.hidden); dire(""); if (document.hidden) parti = Date.now();      // parti pendant l'animation : l'aperçu du téléphone reste caché
  }
  function demander(ouverture) {
    if (attente) return attente;
    debut = !!ouverture; montrer(true); if (debut) $("#demarrage-happy")?.remove();                 // le scan est l'ouverture : pas deux animations à la suite
    attente = new Promise(ok => { finir = () => { ok(); if (!ouverture) reprise(); }; });
    if (enCours) relance = true; else if (!document.hidden) essayer(true);        // redemandé pendant l'animation d'ouverture : on recommence juste après
    return attente;
  }
  function oublier() { garder(null); if (ecran) montrer(false); finir = attente = null; reglage(); }

  // ---------- l'appli passe derrière : rien ne se lit dans l'aperçu du téléphone ; au retour, Face ID si elle est restée fermée plus de cinq minutes ----------
  document.addEventListener("visibilitychange", () => {
    if (!jeton() || !lire()) return;
    if (document.hidden) { parti ||= Date.now(); if (!attente && !enCours) montrer(true); return; }
    if (attente) { if (!enCours) essayer(true); return; }
    if (parti && Date.now() - parti > PAUSE) { montrer(false); demander(); } else if (!enCours) { montrer(false); parti = 0; }
  });

  // ---------- Réglages › Verrouillage ----------
  function reglage() {
    const o = $("#opt-verrou"), i = $("#info-verrou"); if (!o) return; const possible = window.PublicKeyCredential && isSecureContext;
    if (!APPLE) $("#nom-verrou").textContent = "Ouvrir HAPPY avec mon visage ou mon empreinte";
    o.checked = !!lire(); o.disabled = !possible;
    i.textContent = possible ? "Ton téléphone te reconnaît lui-même : ton visage n'est jamais envoyé, ni à HAPPY ni ailleurs. Le code du téléphone marche aussi. Siri et les notifications restent ouverts."
      : "Ouvre HAPPY par son adresse Tailscale (https://….ts.net) pour pouvoir l'activer.";
    o.onchange = async () => {
      const mettre = o.checked; o.disabled = true;
      const dit = t => window.HAPPY_M.alerte(t);
      try {
        const d = await envoyer({ action: "defi" }); if (!d.ok) throw d;
        let r;
        if (mettre && d.actif) r = { ok: true };
        else if (mettre) {
          const c = await navigator.credentials.create({ publicKey: { challenge: octets(d.defi), rp: { id: d.site, name: "HAPPY" }, user: { id: crypto.getRandomValues(new Uint8Array(16)), name: "HAPPY", displayName: "HAPPY" },
            pubKeyCredParams: [{ type: "public-key", alg: -7 }, { type: "public-key", alg: -257 }], timeout: 60000, attestation: "none", extensions: { prf: {} },
            authenticatorSelection: { authenticatorAttachment: "platform", userVerification: "required", residentKey: "preferred" } } });
          r = await envoyer({ action: "activer", id: texte(c.rawId), cle: texte(c.response.getPublicKey()), client: texte(c.response.clientDataJSON), donnees: texte(c.response.getAuthenticatorData()) });
          d.cle = texte(c.rawId);
        } else r = d.actif ? await envoyer({ action: "retirer", ...await signer(d) }) : { ok: true };
        if (!r.ok) throw r;
        garder(mettre ? { id: d.cle, site: d.site } : null); dit(mettre ? "Verrou posé : HAPPY s'ouvre avec ton visage." : "Verrou retiré.");
      } catch (e) { dit(e?.message && e.statut ? e.message : e?.reseau ? "PC injoignable : réessaie." : "Annulé : rien n'a changé."); }
      reglage();
    };
  }
  window.HAPPY_VERROU = { preparer(r, j, suite) { requete = r; jeton = j; reprise = suite; reglage(); }, actif: () => !!lire(), demander, oublier, signer };
})();

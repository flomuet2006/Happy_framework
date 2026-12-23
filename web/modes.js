// H.A.P.P.Y. 10.2 -- l'ambiance des modes de vie (commun au PC et au téléphone) : couleurs, petits sons, passage d'un mode à
// l'autre et réglages de chaque mode. Ce qu'un mode change dans le comportement de HAPPY est dans happy_modes.py ; caractères
// et mise en page, dans modes.css.
//
// Sur <html> : data-vie (le mode), data-calme (Concentration, Silence, Nuit), data-police (« mode » ou « mienne »), data-voile et
// --vie-voile (ce que la fenêtre perd en luminosité).
(function (racine) {
  "use strict";
  const html = document.documentElement, P = () => racine.JarvisPalette;

  // Accent, seconde couleur, fond : palette.js calcule le reste. Perso garde ton thème.
  const COULEURS = {
    travail: { accent: "#8fb8de", second: "#e3b866", fond: "#070b10" },            // acier
    concentration: { accent: "#8fd0a8", second: "#e6cf8a", fond: "#060a08" },      // sauge
    silence: { accent: "#aab0ea", second: "#d8b4d8", fond: "#08080f" },            // lavande
    nuit: { accent: "#e0a06a", second: "#d98b7a", fond: "#0a0604" },               // braise : presque pas de bleu
  };
  const POLICES = { travail: ["IBM Plex Sans"], concentration: ["Atkinson Hyperlegible Next"], silence: ["Nunito"], nuit: ["Literata", "Atkinson Hyperlegible Next"] };
  const BRAISE = { text: "#e3cfb9", soft: "#ecc9a0", muted: "#c2ab93" };           // la nuit, même le texte n'est pas blanc

  // Petits sons : forme d'onde, hauteur, force, montée (s), longueur, sons que le mode ne joue pas, et l'air joué en y entrant.
  const TIMBRES = {
    perso: { onde: "sine", ton: 1, force: 1, montee: .012, longueur: 1, sans: [], entree: [[523, 0, .12], [659, .08, .12], [784, .16, .22]] },
    travail: { onde: "triangle", ton: 1.26, force: .7, montee: .004, longueur: .6, sans: [], entree: [[440, 0, .08], [587, .07, .12]] },
    concentration: { onde: "sine", ton: .75, force: .6, montee: .03, longueur: 1.3, sans: ["ecoute", "fin"], entree: [[523, 0, .3], [698, .22, .5]] },
    silence: { onde: "sine", ton: .75, force: .6, montee: .05, longueur: 1.4, sans: [], entree: [[523, 0, .4]] },
    nuit: { onde: "sine", ton: .5, force: .8, montee: .08, longueur: 1.8, sans: [], entree: [[440, 0, .5], [330, .4, .7]] },
  };

  const HABITUDE = { volume: 100, luminosite: 100, couleur: "mienne", police: "mienne", sons: true };
  let etat = { actuel: "perso", nom: "Perso", icone: "◉", modes: [], fin: null, valeurs: HABITUDE };
  let recu = "";
  const ecouteurs = [];

  // ---------- couleurs ----------
  /** Clair ou sombre : ton choix, sauf la nuit, toujours sombre. */
  const lumiere = (choix, m = etat) => m.actuel === "nuit" ? "sombre" : choix;
  const voile = (m = etat) => 1 - Math.min(100, Math.max(60, m.valeurs.luminosite ?? 100)) / 100;       // sous 60 %, plus rien ne se lirait bien

  /** `couleur`, éclaircie (ou foncée) jusqu'à se lire sur toutes les surfaces de `t`, même la fenêtre assombrie. */
  function lisible(couleur, t, clair, seuil, v = voile()) {
    const p = P(), vu = c => p.melange(c, "#000000", v);
    for (let i = 0; i < 30 && ["bg", "bg2", "card", "card2"].some(s => p.contraste(vu(couleur), vu(t[s])) < seuil); i++)
      couleur = p.melange(couleur, clair ? "#000000" : "#ffffff", .07);
    return couleur;
  }

  const mini = fort => fort ? 7.6 : 5.4;            // un peu plus que la règle (7 et 4,5) : certaines surfaces sont teintées par-dessus

  /** Les couleurs à appliquer : ton thème en Perso, celles du mode ailleurs (ou les tiennes, si tu l'as choisi). `m` : le mode en cours. */
  function palette(theme, choix, fort, m = etat) {
    const c = m.valeurs.couleur, mode = c === "mode" ? COULEURS[m.actuel] : null, clair = lumiere(choix, m) === "clair", v = voile(m);
    const t = { ...P().palette(!mode && c !== "mienne" && P().existe(c) ? c : theme, lumiere(choix, m), mode, fort) };
    if (mode && clair) for (const k of ["bg", "bg2", "card", "card2", "grille", "line"]) t[k] = P().melange(t[k], mode.accent, .06);
    if (mode && m.actuel === "nuit" && !fort) Object.assign(t, BRAISE);
    if (mode || v > 0) for (const k of ["text", "soft", "muted", "accent", "gold", "amber"]) t[k] = lisible(t[k], t, clair, mini(fort), v);
    return t;
  }
  /** Couleurs écrites dans une feuille de style (sur `el`) : quand la fenêtre est assombrie, elles sont éclaircies ou foncées d'autant.
      `t` : les fonds sur lesquels elles doivent se lire. */
  function ajuster(el, cles, t, fort) {
    for (const k of cles) el.style.removeProperty(k);
    if (!(voile() > 0)) return;
    const s = getComputedStyle(el), lues = cles.map(k => s.getPropertyValue(k).trim());
    cles.forEach((k, i) => { if (P().hexOk(lues[i])) el.style.setProperty(k, lisible(lues[i], t, html.dataset.mode === "clair", mini(fort))); });
  }
  /** Pose la palette sur la page, puis ajuste le rouge et le vert (alertes, réussites). */
  function appliquer(t, el = html, fort = false) { P().appliquer(t, el); ajuster(el, ["--red", "--green"], t, fort); }
  /** La couleur du cœur du noyau quand le mode a ses propres couleurs ; sinon null : il garde son orange. */
  const coeur = () => etat.valeurs.couleur === "mode" && COULEURS[etat.actuel] ? COULEURS[etat.actuel].second : null;

  // ---------- sons ----------
  /** Le timbre du mode et sa force. `toujours` : un minuteur ou une urgence, qui s'entend dans tous les modes. null : ne rien jouer. */
  function timbre(son, toujours) {
    const t = TIMBRES[etat.actuel] || TIMBRES.perso, v = etat.valeurs;
    if (!toujours && (v.sons === false || t.sans.includes(son))) return null;
    const force = t.force * (v.volume ?? 100) / 100;
    return { ...t, force: toujours ? Math.max(.5, force) : force };
  }

  // ---------- passage d'un mode à l'autre ----------
  const calme = matchMedia("(prefers-reduced-motion: reduce)");
  function animer() {                       // rien si l'ordinateur ou le mode Économie demande moins d'animations (sauf la Nuit, qui l'allume)
    const eco = document.body && document.body.dataset.eco;
    return !calme.matches && (!eco || eco === "nuit") && !document.hidden && !!document.startViewTransition;
  }
  function poser(avant) {
    html.dataset.vie = etat.actuel; html.toggleAttribute("data-calme", ["concentration", "silence", "nuit"].includes(etat.actuel));
    html.dataset.police = etat.valeurs.police === "mode" ? "mode" : "mienne";
    html.style.setProperty("--vie-voile", voile().toFixed(2)); html.toggleAttribute("data-voile", voile() > 0);
    for (const f of ecouteurs) f(etat, avant);
  }

  /** Les caractères du mode sont chargés avant le passage (0,4 s au plus) : le texte ne change pas de forme après coup. */
  function polices() {
    if (etat.valeurs.police !== "mode" || !document.fonts) return Promise.resolve();
    const p = (POLICES[etat.actuel] || []).flatMap(n => [`400 14px "${n}"`, `600 14px "${n}"`]).map(x => document.fonts.load(x));
    return Promise.race([Promise.allSettled(p), new Promise(ok => setTimeout(ok, 400))]);
  }

  let attente = false, passage = null;      // un passage va commencer (ses caractères se chargent) ; le passage en cours
  /** L'état envoyé par HAPPY (ou la réponse à un changement). `telephone` : les valeurs du mode, sans ce que l'écran du PC fait lui-même. */
  function recevoir(e, telephone = false) {
    if (!e || !e.actuel) return;
    const cle = JSON.stringify({ ...e, ok: 0, message: 0, type: 0 }); if (cle === recu) return;
    const avant = recu ? etat.actuel : null, m = (e.modes || []).find(x => x.id === e.actuel);
    recu = cle;
    etat = { ...etat, ...e, valeurs: { ...HABITUDE, ...((telephone && m ? m.reglages : e.valeurs) || {}) } };
    if (attente) return;                     // la même nouvelle arrive deux fois (réponse, puis annonce) : le passage posera la dernière
    if (avant === null || avant === etat.actuel || !animer()) { poser(avant); return; }
    attente = true;
    polices().then(() => {
      html.dataset.passage = etat.actuel;
      const v = passage = document.startViewTransition(() => { attente = false; poser(avant); });
      v.ready.catch(() => {});               // interrompu par un autre changement de mode
      return v.finished.catch(() => {}).then(() => { if (passage === v) delete html.dataset.passage; });
    }).catch(() => { if (attente) { attente = false; poser(avant); } });
  }

  // ---------- réglages de chaque mode ----------  (PC : Réglages › Modes ; téléphone : Réglages, « Modes de vie »)
  const propre = x => String(x).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  /** Dessine les réglages dans `zone`. `o.envoyer(corps)` les envoie à HAPPY et rend sa réponse, `o.dire(texte, ok)` affiche un message,
      `o.theme()` donne [thème, clair ou sombre, contraste renforcé]. `o.mienne()`, facultatif : les couleurs habituelles de cet écran,
      si elles ne viennent pas du thème (interface HUD du téléphone). */
  function reglages(zone, o) {
    let vu = etat.actuel;
    const cat = P().catalogue(), themes = P().ORDRE.concat(Object.keys(cat).filter(n => cat[n].perso));
    const choix = l => l.map(([v, nom]) => `<option value="${propre(v)}">${propre(nom)}</option>`).join("");
    const ligne = (cle, titre, note, champ) => `<label class="mv-l" data-l="${cle}"><span>${titre}<small>${note}</small></span>${champ}</label>`;
    const liste = (cle, titre, note, options) => ligne(cle, titre, note, `<select data-cle="${cle}">${options}</select>`);
    const curseur = (cle, titre, note, mini) => ligne(cle, titre, note, `<b aria-hidden="true"></b><input type="range" data-cle="${cle}" min="${mini}" max="100" step="5">`);
    const oui = (cle, titre, note) => ligne(cle, titre, note, `<input type="checkbox" role="switch" data-cle="${cle}">`);
    zone.classList.add("mv");
    zone.innerHTML = `<div class="mv-choix" role="group" aria-label="Mode à régler"></div>
      <div class="mv-tete"><p></p><button type="button" data-mv="passer">Passer dans ce mode</button></div>
      ${liste("couleur", "Couleurs", "", choix([["mode", "Celles du mode"], ["mienne", "Ma couleur habituelle"]])
        + `<optgroup label="Toujours ce thème">${choix(themes.map(n => [n, cat[n].libelle]))}</optgroup>`)}
      ${liste("police", "Caractères", "", choix([["mode", "Ceux du mode"], ["mienne", "Mes caractères habituels"]]))}
      ${liste("detail", "Longueur des réponses", "", choix([["tres_court", "Très courtes"], ["court", "Courtes"], ["normal", "Normales"], ["detaille", "Détaillées"]]))}
      ${liste("notifications", "Notifications affichées", "Les autres attendent dans Activité. Minuteurs et rappels sonnent toujours.",
        choix([["toutes", "Toutes"], ["importantes", "Importantes"], ["urgentes", "Urgentes"]]))}
      ${curseur("volume", "Volume de HAPPY", "Sa voix et ses petits sons.", 0)}
      ${curseur("luminosite", "Luminosité", "Les écrans de HAPPY, sur le PC et le téléphone.", 60)}
      ${oui("sons", "Petits sons", "Clics, réussites, entrée dans le mode.")}
      ${oui("voix", "HAPPY répond à voix haute", "Sinon, il répond par écrit.")}
      ${oui("proactif_actif", "HAPPY propose des choses de lui-même", "")}
      <div class="mv-bas"><button type="button" data-mv="origine">Remettre les réglages d'origine de ce mode</button></div>
      <p class="mv-titre">Pour tous les modes</p>
      ${oui("nuit_auto", "Passer en mode Nuit tout seul", `<b data-mv="plage" translate="no"></b> Tes heures calmes, à changer dans Mémoire › Mes consignes.`)}
      ${oui("pc", "Régler aussi le volume et la luminosité du PC", "En proportion de ce qu'ils étaient ; ils reviennent avec le mode Perso.")}`;
    const $ = s => zone.querySelector(s), $$ = s => zone.querySelectorAll(s), GENERAUX = ["nuit_auto", "pc"];

    function remplir() {
      const m = (etat.modes || []).find(x => x.id === vu); if (!m) return;
      const [theme, clair, fort] = o.theme();
      $(".mv-choix").innerHTML = etat.modes.map(x => {
        const t = (x.reglages.couleur === "mienne" && o.mienne && o.mienne()) || palette(theme, clair, fort, { actuel: x.id, valeurs: { ...x.reglages, luminosite: 100 } });
        return `<button type="button" data-vu="${propre(x.id)}" aria-pressed="${x.id === vu}" style="--f:${t.bg};--t:${t.text};--c:${t.accent};--d:${t.gold}"><i aria-hidden="true"></i><b>${propre(x.nom)}</b>${x.id === etat.actuel ? "<small>actif</small>" : ""}</button>`;
      }).join("");
      $(".mv-tete p").textContent = m.description; $('[data-mv="passer"]').hidden = vu === etat.actuel;
      $('[data-mv="origine"]').hidden = !m.change; $('[data-mv="plage"]').textContent = etat.plage || "";
      for (const c of $$("[data-cle]")) {
        const general = GENERAUX.includes(c.dataset.cle), v = general ? etat[c.dataset.cle] : m.reglages[c.dataset.cle];
        c.closest(".mv-l").hidden = v === undefined || (vu === "perso" && ["couleur", "police", "voix", "proactif_actif"].includes(c.dataset.cle));
        if (c.type === "checkbox") c.checked = !!v; else if (c !== document.activeElement || c.type !== "range") c.value = v;
        if (c.type === "range") chiffre(c);
      }
    }
    const chiffre = c => { c.previousElementSibling.textContent = c.value + " %"; c.setAttribute("aria-valuetext", c.value + " %"); };
    async function envoyer(corps) {
      const r = await o.envoyer(corps);
      if (!r || !r.ok) o.dire((r && r.message) || "Réglage impossible.", false); else if (r.message) o.dire(r.message, true);
      remplir();
    }
    zone.addEventListener("click", e => {
      const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.vu) { vu = b.dataset.vu; remplir(); $(`[data-vu="${vu}"]`).focus(); }
      else if (b.dataset.mv === "passer") envoyer({ mode: vu });
      else if (b.dataset.mv === "origine") envoyer({ action: "origine", mode: vu });
    });
    zone.addEventListener("input", e => { if (e.target.type === "range") chiffre(e.target); });
    zone.addEventListener("change", e => {
      const c = e.target, cle = c.dataset.cle; if (!cle) return;
      const valeur = c.type === "checkbox" ? c.checked : c.type === "range" ? +c.value : c.value;
      envoyer(GENERAUX.includes(cle) ? { action: cle, valeur } : { action: "regler", mode: vu, cle, valeur });
    });
    ecouteurs.push((e, avant) => { if (!avant || vu === avant) vu = e.actuel; remplir(); });
    remplir();
    return { remplir, montrer(mode) { vu = mode || etat.actuel; remplir(); } };
  }

  /** L'heure en grand (mode Nuit) : « 14:47 », ou « 02:47 » suivi d'un petit « PM », selon la langue. */
  const grandeHeure = () => new Intl.DateTimeFormat(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" }).formatToParts(new Date())
    .map(p => p.type === "dayPeriod" ? `<small>${propre(p.value)}</small>` : propre(p.value.trim())).join("");

  racine.HappyModes = {
    lumiere, palette, appliquer, ajuster, coeur, timbre, recevoir, reglages, grandeHeure,
    get etat() { return etat; },
    /** Appelle f(etat, modeDavant) à chaque changement ; `modeDavant` est vide à l'ouverture. */
    suivre(f) { ecouteurs.push(f); if (recu) f(etat, null); },
  };
})(window);

/* HAPPY — téléphone : la scène. « Fais-moi le point », « mon emploi du temps », « le diagnostic » : HAPPY parle, et le noyau se transforme
   selon ce qu'il dit (le même moteur 3D que le point du PC, m-point.js) : le chiffre en grand, les mots qui s'allument avec la voix, le
   panneau relié par un trait de lumière, l'orange pour un souci ; puis tout ensemble à la fin. Sans 3D, un anneau dessine les mesures. Le PC envoie les vraies données
   (/api/f/scene, ou dans la réponse d'une discussion) ; ici, on les dessine et on les dit. Rien n'est inventé ni calculé par l'IA.
   API : HAPPY_SCENE.demander("point" | "emploi" | "diagnostic") · jouer(scene, dire) → promesse · fermer() · ouverte() */
(() => {
  "use strict";
  const M = () => window.HAPPY_M, esc = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const attendre = ms => new Promise(ok => setTimeout(ok, ms)), calme = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const TITRES = { point: "Le point", emploi: "Ma journée", diagnostic: "Le diagnostic", pc: "Ton PC", telephone: "Ton téléphone" };
  let e = null, sc = null, tour = 0, suivant = null, retour = null;
  const $ = s => e.querySelector(s), signaler = () => window.dispatchEvent(new Event("happy:scene"));        // le geste « retour » ferme la scène

  function dessiner() {
    e = document.createElement("div"); e.id = "hb-scene"; e.hidden = true; e.setAttribute("role", "dialog"); e.setAttribute("aria-modal", "true"); e.setAttribute("aria-labelledby", "sc-titre"); e.tabIndex = -1;
    e.innerHTML = `<div class="sc-vue"><svg class="sc-anneau" viewBox="0 0 240 240" aria-hidden="true"></svg></div><svg class="sc-lien" aria-hidden="true"><path class="halo"/><path/><circle r="3"/></svg>
      <header><div><h2 id="sc-titre"></h2><small></small></div><button type="button" class="sc-x" aria-label="Fermer"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button></header>
      <main><p class="sc-grand"><b></b><i></i></p><small class="sc-sous"></small><p class="sc-dit" translate="no" aria-live="polite"></p><section class="sc-carte"><h3></h3><ul class="sc-lignes"></ul></section><ul class="sc-tout"></ul></main>
      <div class="sc-boutons"></div><footer><div class="sc-puces"></div><button type="button" class="sc-passer">Passer</button></footer>`;
    document.body.appendChild(e);
    $(".sc-x").onclick = fermer; $(".sc-passer").onclick = () => suivant?.();
    $(".sc-tout").addEventListener("click", ev => { const b = ev.target.closest("button[data-i]"); if (b) revoir(+b.dataset.i); });
    $(".sc-puces").addEventListener("click", ev => { const b = ev.target.closest("button[data-i]"); if (b) aller(+b.dataset.i); });
    $(".sc-boutons").addEventListener("click", ev => { const b = ev.target.closest("button[data-b]"); if (b) choisir(b); });
    e.addEventListener("keydown", ev => { if (ev.key === "Escape") fermer(); });
  }

  // ---------- la 3D du PC ----------
  let mod = null, trois = null, voulue = null, image = 0;
  const charger = () => mod ||= import("/m-point.js").catch(x => { console.warn("Scène : 3D indisponible.", x?.message); mod = null; });
  /** La forme de chaque sujet, si ses mesures la permettent ; sinon le noyau. */
  function forme(s) {
    const f = s?.forme || {}, h = /^(\d{1,2})h(\d\d)?$/.exec(s?.chiffre || "");
    const bonne = { journee: Array.isArray(f.blocs) && f.fin > f.debut, rappels: true, devoirs: Array.isArray(f.feuilles), meteo: true, pc: Array.isArray(f.niveaux), github: Array.isArray(f.jours) && f.jours.every(Array.isArray) }[s?.cle];
    return bonne ? [s.cle, f] : s?.cle === "suite" && h ? ["horloge", { minutes: +h[1] * 60 + +(h[2] || 0) }] : s?.cle === "telephone" ? ["telephone", { controles: f.controles || [] }] : s?.cle === "sante" ? ["bouclier", { note: f.note || 0 }] : ["noyau", null];
  }
  function former(nom, donnees, souci = false) { voulue = [nom, donnees, souci]; if (!trois) return; if (nom === "bouclier" || nom === "horloge" || nom === "telephone") trois.oublier(nom); trois.devenir(nom, donnees, souci); }
  async function monter() {
    if (trois || e.querySelector("canvas")) return;
    const cv = document.createElement("canvas"); cv.setAttribute("aria-hidden", "true"); $(".sc-vue").prepend(cv); animer();
    const m = await charger(); if (e.hidden || !cv.isConnected) return cv.remove();
    try { trois = new m.PointMobile(cv); e.dataset.trois = ""; } catch (x) { console.warn("Scène : 3D indisponible.", x?.message); trois = null; return; }      // la toile reste, vide : on n'essaie pas deux fois
    prevoir(); if (voulue && voulue[0] !== "noyau") former(...voulue); replacer();
  }
  const prevoir = () => { if (!trois || !sc) return; trois.preparer("alerte"); trois.preparer("noyau"); for (const s of sc.sujets) trois.preparer(...forme(s)); };
  function demonter() { cancelAnimationFrame(image); image = 0; trois?.fermer(); trois = voulue = null; delete e.dataset.trois; e.querySelector("canvas")?.remove(); }

  // ---------- les mots s'allument quand HAPPY les dit ; le noyau bat avec sa voix ----------
  let mots = null;
  function ecrire(texte, suivre = false) {
    const z = $(".sc-dit"); let n = 0; z.classList.remove("entre"); void z.offsetWidth; z.classList.add("entre");
    const l = phrase(texte).split(/(\s+)/).filter(Boolean).map(m => { const s = document.createElement("span"); s.textContent = m; if (/\d/.test(m)) s.className = "nb"; s.dataset.c = n; n += m.length; return s; });
    z.replaceChildren(...l); mots = { l, n: n || 1, vu: 0, t: 0, duree: Math.max(2200, n * 62) }; if (!suivre || calme()) allumer(1);
  }
  function allumer(part) { if (!mots) return; const c = part >= 1 ? Infinity : part * mots.n; while (mots.vu < mots.l.length && +mots.l[mots.vu].dataset.c <= c) mots.l[mots.vu++].classList.add("dit"); }
  function animer(t = 0) {
    image = requestAnimationFrame(animer); const v = M().voix(); if (trois) trois.niveau = v.niveau;
    if (!mots || mots.vu >= mots.l.length || !mots.suit) return;
    if (v.part !== null) { mots.t = 0; if (v.niveau || v.part) allumer(v.part); }
    else { mots.t ||= t; allumer((t - mots.t) / mots.duree); }                                              // voix du téléphone, ou pas de voix : au rythme de la lecture
  }
  function compter(b, texte) {
    b.dataset.vers = texte; const cible = /^\d+$/.test(texte) ? +texte : 0; if (!cible || calme()) { b.textContent = texte; return; }
    const t0 = performance.now(), pas = t => { if (b.dataset.vers !== texte) return; const k = Math.max(0, Math.min(1, (t - t0) / 650)); b.textContent = Math.round(cible * (1 - Math.pow(1 - k, 3))); if (k < 1) requestAnimationFrame(pas); };
    b.textContent = "0"; requestAnimationFrame(pas);
  }
  /** Le trait de lumière, du socle au panneau dont HAPPY parle. */
  function relier() {
    const l = $(".sc-lien"); l.classList.remove("trace"); if (!trois || e.dataset.vue !== "sujet") return;
    const R = e.getBoundingClientRect(), v = $(".sc-vue").getBoundingClientRect(), c = $(".sc-carte").getBoundingClientRect(), [bx, by] = trois.bord(-1, e.dataset.etat !== "souci");
    const x0 = c.left - R.left, y0 = Math.min(c.top + 22, c.bottom - 8) - R.top, x1 = Math.max(x0 + 8, bx + v.left - R.left), y1 = by + v.top - R.top, g = Math.max(6, x0 - 11); if (y0 < y1 + 20) return;
    const d = `M${x1} ${y1}H${g + 9}L${g} ${y1 + 9}V${y0 - 7}L${Math.min(x0, g + 7)} ${y0}H${x0}`;
    l.querySelectorAll("path").forEach(p => p.setAttribute("d", d)); l.querySelector("circle").style.offsetPath = `path("${d}")`; void l.getBoundingClientRect(); l.classList.add("trace");
  }
  const replacer = () => { if (e && !e.hidden) relier(); };
  window.addEventListener("resize", replacer);

  // ---------- sans 3D : un anneau dessiné seulement avec ce que le PC a mesuré ----------
  const pt = (r, a) => { const t = (a - 90) * Math.PI / 180; return [(120 + r * Math.cos(t)).toFixed(1), (120 + r * Math.sin(t)).toFixed(1)]; };
  const arc = (r, a, b, c = "") => { b = Math.min(b, a + 359.9); const [x, y] = pt(r, a), [u, v] = pt(r, b); return `<path class="${c}" pathLength="100" d="M${x} ${y}A${r} ${r} 0 ${b - a > 180 ? 1 : 0} 1 ${u} ${v}"/>`; };
  const piste = r => `<circle class="piste" cx="120" cy="120" r="${r}"/>`;
  function anneau(s) {
    const f = s.forme || {}; let d = `<g class="graduations">${piste(112)}</g>`;
    if (Array.isArray(f.blocs) && f.fin > f.debut) {                                                        // la journée : un tour d'anneau, le trait est l'heure qu'il est
      const a = m => 20 + 320 * Math.max(0, Math.min(1, (m - f.debut) / (f.fin - f.debut)));
      d += arc(98, 20, 340, "piste") + f.blocs.map(([x, y, g]) => arc(98, a(x), Math.max(a(x) + 3, a(y) - 1.5), g === "cours" ? "vif gros" : "or gros")).join("");
      if (f.maintenant >= f.debut && f.maintenant <= f.fin) { const [x, y] = pt(84, a(f.maintenant)), [u, v] = pt(111, a(f.maintenant)); d += `<path class="trait" d="M${x} ${y}L${u} ${v}"/>`; }
    } else if (Array.isArray(f.niveaux)) [98, 88, 78].forEach((r, i) => { d += piste(r) + arc(r, 0, 3.6 * Math.max(1, f.niveaux[i] || 0), f.niveaux[i] >= 90 ? "or" : "vif"); });
    else if (typeof f.note === "number") d += piste(98) + arc(98, 0, 3.6 * Math.max(1, f.note), "vif gros");
    else if (Array.isArray(f.jours) && f.jours.length) { const j = f.jours.every(Array.isArray) ? f.jours[0].map((_, i) => f.jours.reduce((s, r) => s + r[i], 0)) : f.jours, m = Math.max(1, ...j); d += j.map((n, i) => { const w = 360 / j.length; return arc(98, i * w + 3, (i + 1) * w - 3, "piste gros") + (n ? arc(98, i * w + 3, i * w + 3 + (w - 6) * n / m, "vif gros") : ""); }).join(""); }
    else if (Array.isArray(f.feuilles) && f.feuilles.length) d += piste(98) + f.feuilles.map((k, i) => { const w = 360 / f.feuilles.length; return arc(98, i * w + 4, (i + 1) * w - 4, k ? "or gros" : "vif gros"); }).join("");
    else if (f.nombre) d += piste(98) + Array.from({ length: Math.min(12, f.nombre) }, (_, i) => { const [x, y] = pt(98, i * 360 / Math.min(12, f.nombre)); return `<circle class="bille" cx="${x}" cy="${y}" r="5"/>`; }).join("");
    else d += arc(98, 20, 160, "vif") + arc(98, 200, 340, "vif");
    return d;
  }

  const rangee = ([a, b], k, etat = "") => `<li class="${etat}" style="--i:${k}"><span>${esc(a)}</span><b>${esc(b)}</b></li>`;
  /** Un sujet. `souci` : la deuxième moitié, quand HAPPY dit ce qui ne va pas ; tout passe à l'orange. */
  function montrer(s, i, souci = !!s.souci && !s.alerte) {
    const [nom, donnees] = forme(s), grand = $(".sc-grand"), mot = souci && s.alerte ? phrase(s.souci) : "";
    e.dataset.etat = s.attend ? "attend" : souci ? "souci" : "ok"; e.dataset.vue = "sujet";
    former(souci && (s.alerte || nom === "noyau") ? "alerte" : nom, donnees, souci); $(".sc-anneau").innerHTML = anneau(s);
    grand.classList.remove("entre"); void grand.offsetWidth; grand.classList.add("entre"); grand.classList.toggle("mots", !!mot || !/\d/.test(s.chiffre));
    compter(grand.querySelector("b"), mot || phrase(s.chiffre)); grand.querySelector("i").textContent = mot ? "" : s.unite; $(".sc-sous").textContent = mot ? "" : s.sous;
    $(".sc-carte h3").textContent = souci && !mot ? s.souci : s.titre; $(".sc-carte").hidden = !s.lignes.length && !souci;
    $(".sc-lignes").innerHTML = s.lignes.map((l, k) => rangee(l, k, l[2])).join("");
    puces(i); $("main").scrollTop = 0; boutons(souci || !s.alerte ? s.boutons : []); requestAnimationFrame(relier); try { navigator.vibrate?.(souci ? [14, 60, 14] : 8); } catch {}
  }
  /** Tous les sujets en bas, avec leur chiffre : celui dont HAPPY parle s'allume ; on les touche pour y aller. */
  function puces(i) {
    const z = $(".sc-puces"); if (i === null || sc.sujets.length < 2) { z.innerHTML = ""; return; }
    if (z.childElementCount !== sc.sujets.length) z.innerHTML = sc.sujets.map((s, k) => `<button type="button" data-i="${k}" style="--i:${k}"><b></b><span></span></button>`).join("");
    [...z.children].forEach((b, k) => { const s = sc.sujets[k]; b.className = (k === i ? "ici" : "") + (s.souci ? " souci" : ""); b.querySelector("b").textContent = s.chiffre; b.querySelector("span").textContent = s.titre; });
    const b = z.children[i]; z.scrollTo({ left: b.offsetLeft - (z.clientWidth - b.offsetWidth) / 2, behavior: calme() ? "auto" : "smooth" });
  }
  function aller(i) { if (sc.joue) { sc.vers = i; suivant?.(); } else revoir(i); }
  let choix = [];
  function boutons(l) { choix = l || []; $(".sc-boutons").innerHTML = choix.map((b, k) => `<button type="button" data-b="${k}">${esc(b.nom)}</button>`).join(""); }
  async function choisir(b) {
    const c = choix[+b.dataset.b]; if (!c) return;
    if (c.scene) return demander(c.scene);
    if (c.revoir) return jouer(sc);
    b.disabled = true; const r = await M().api("f/scene", { action: c.action }, 15000); if (!r.ok) b.disabled = false; else b.remove(); M().alerte(r.message || r.erreur || "PC injoignable : réessaie.");
  }

  /** Tout ensemble, à la fin : chaque sujet se touche pour le revoir. */
  const finir = () => { const t = Date.now(); $(".sc-passer").textContent = "Fermer"; suivant = () => Date.now() - t > 700 && fermer(); };      // « Passer » vient de devenir « Fermer » : un second toucher trop rapide ne ferme pas
  function bilan() {
    sc.joue = false; allumer(1);
    if (sc.sujets.length === 1) { const s = sc.sujets[0]; montrer(s, 0, !!s.souci); ecrire(s.alerte || s.dit); return boutons([...s.boutons, { nom: "Réécouter", revoir: true }]); }      // un seul sujet : il reste à l'écran
    e.dataset.vue = "tout"; e.dataset.etat = "ok"; former("noyau", null); $(".sc-anneau").innerHTML = anneau({}); vider(); relier();
    $(".sc-tout").innerHTML = sc.sujets.map((s, i) => `<li style="--i:${i}"><button type="button" data-i="${i}" class="${s.souci ? "souci" : ""}"><b>${esc(s.chiffre)}<i>${esc(s.unite)}</i></b><span>${esc(s.titre)}</span><small>${esc(s.souci || s.sous)}</small></button></li>`).join("");
    ecrire(sc.fin); $("main").scrollTop = 0; boutons([...sc.sujets.flatMap(s => s.boutons), { nom: "Réécouter", revoir: true }]);
  }
  function vider() { compter($(".sc-grand b"), ""); $(".sc-grand i").textContent = $(".sc-sous").textContent = ""; $(".sc-carte").hidden = true; $(".sc-lignes").innerHTML = $(".sc-tout").innerHTML = $(".sc-puces").innerHTML = ""; }
  function revoir(i) { const s = sc.sujets[i]; montrer(s, i, !!s.souci); const t = [s.dit, s.alerte].filter(Boolean).join(" "); ecrire(t, true); mots.suit = true; $(".sc-passer").textContent = "Retour"; suivant = () => { M().taire(); bilan(); finir(); }; M().lire(phrase(t)); }

  const phrase = t => window.HappyLangue?.t(t) || t;
  const temps = t => attendre(Math.max(2200, t.length * 62));                                               // sans la voix : le temps de lire
  /** Dit une phrase et l'écrit. Se termine quand elle est dite, ou quand on touche « Passer ». Rend false si la scène a été quittée. */
  async function dire(t, dit, n) {
    if (n !== tour) return false;
    if (!t) return true; ecrire(t, true); const moi = mots, texte = phrase(t); let passe = false;
    const passer = new Promise(ok => { suivant = () => { passe = true; ok(); M().taire(); }; });
    const voix = (async () => {
      moi.suit = true; const r = await dit(texte); if (passe) return r;
      if (r === "bloque") { $(".sc-dit").classList.add("muette"); sc.muette = true; }                          // le téléphone attend un toucher : on lit, et « Écouter » apparaît
      if (r === "bloque" || r === "muet") await Promise.race([temps(texte), passer]);
      return r;
    })();
    const r = await voix; if (mots === moi) allumer(1);
    return n === tour && !(r === false && !passe);
  }

  /** Le téléphone se mesure lui-même : chaque contrôle s'affiche dès qu'il est fait. */
  async function examiner(n) {
    e.dataset.etat = "attend"; ecrire("J'examine ton téléphone…"); suivant = () => {}; let k = 0;
    const b = await window.HAPPY_SANTE.mesurer(c => { if (n !== tour) return; $(".sc-carte").hidden = false; $(".sc-grand b").textContent = ++k; $(".sc-grand i").textContent = k > 1 ? "contrôles" : "contrôle"; if (k === 1) relier(); const l = $(".sc-lignes"); l.insertAdjacentHTML("beforeend", rangee([c.nom, c.detail], 0, c.etat)); l.lastChild.scrollIntoView({ block: "nearest", behavior: calme() ? "auto" : "smooth" }); });
    const voir = b.controles.filter(c => c.etat !== "ok"), bons = b.controles.length - voir.length;
    const dit = voir.length ? voir.slice(0, 2).map(c => phrase(c.dit)).join(" ") : phrase("Ton téléphone va bien : tout ce que j'ai pu contrôler est bon.");
    return { cle: "telephone", titre: "Ton téléphone", chiffre: String(bons), unite: `sur ${b.controles.length}`, sous: "contrôles réussis", dit, souci: "", alerte: "", boutons: [],
      lignes: [...voir, ...b.controles.filter(c => c.etat === "ok")].map(c => [c.nom, c.etat === "ok" ? c.detail : phrase(c.detail) + (c.aide ? " · " + phrase(c.aide) : ""), c.etat]), forme: { controles: b.controles.map(c => c.etat === "ok") } };
  }

  async function jouer(scene, dit = t => M().dire(t)) {
    if (!e) dessiner(); const n = ++tour; M().taire(); sc = scene; sc.muette = false; retour ||= document.activeElement;
    ouvrir(scene.noms.length === 1 ? TITRES[scene.noms[0]] : "Le point complet"); $(".sc-passer").textContent = "Passer"; $(".sc-dit").classList.remove("muette");
    e.dataset.vue = "accueil"; e.dataset.etat = "ok"; sc.joue = true; sc.vers = null; former("noyau", null); $(".sc-anneau").innerHTML = anneau({}); vider(); boutons([]); prevoir(); e.focus({ preventScroll: true });
    if (!await dire(scene.accueil, dit, n)) return fini(n);
    const parler = async t => await dire(t, dit, n);
    for (let i = 0; i < scene.sujets.length; i++) {
      if (sc.vers !== null) { i = sc.vers; sc.vers = null; }
      let s = scene.sujets[i]; montrer(s, i);
      if (s.mesurer) { s = scene.sujets[i] = await examiner(n); if (n !== tour) return false; montrer(s, i); }
      if (!await parler(s.dit)) return fini(n);
      if (s.alerte && sc.vers === null) { montrer(s, i, true); if (!await parler(s.alerte)) return fini(n); }
      if (s.attend && sc.vers === null) {                                                                   // l'analyse du PC continue : on attend son résultat, sans bloquer « Passer »
        let passe = false; suivant = () => { passe = true; };
        for (let k = 0; k < 45 && n === tour && !passe; k++) {
          await attendre(k < 3 ? 1200 : 2500); if (n !== tour || passe) break;
          const r = await M().api("f/scene", { action: "jouer", suite: true }, 12000);
          if (r.ok && r.sujet) { s = scene.sujets[i] = r.sujet; break; }
        }
        if (n !== tour) return fini(n);
        if (s.attend) { s.attend = false; s.sous = "analyse en cours"; } else { montrer(s, i); if (!await parler(s.dit)) return fini(n); }
      }
      if (sc.vers !== null) i = -1; else if (!calme()) await attendre(180);
    }
    if (n !== tour) return false;
    if (scene.fin && !scene.sujets.some(s => s.souci)) { e.dataset.vue = "accueil"; former("noyau", null); vider(); relier(); boutons([]); if (!await dire(scene.fin, dit, n)) return fini(n); }
    if (n !== tour) return false;
    bilan(); finir(); return true;
  }
  const fini = n => { if (n === tour) { bilan(); finir(); } return false; };      // coupé à la voix : on garde l'essentiel à l'écran

  function ouvrir(titre) {
    e.hidden = false; document.body.toggleAttribute("data-scene", true); signaler(); $("#sc-titre").textContent = titre;
    $("header small").textContent = new Date().toLocaleDateString(window.HappyLangue?.locale() || "fr-FR", { weekday: "long", day: "numeric", month: "long" }); monter();
  }
  async function demander(nom) {
    M().ouvrirVoix(); if (!e) dessiner(); const n = ++tour; M().taire();                                     // dans le toucher : la voix aura le droit de partir quand le PC aura répondu
    retour ||= document.activeElement; sc = null; e.dataset.vue = "attente"; e.dataset.etat = "attend"; ouvrir(TITRES[nom]);
    former("noyau", null); $(".sc-anneau").innerHTML = anneau({}); vider(); boutons([]); relier(); ecrire("Je rassemble tout ça…"); $(".sc-passer").textContent = "Fermer"; suivant = fermer;
    const r = await M().api("f/scene", { action: "jouer", noms: [nom] }, 30000); if (n !== tour) return;
    if (r.ok && r.sujets) return jouer(r);
    if (r.statut === 401 || r.statut === 423) return fermer();
    if (!r.statut && (nom === "telephone" || nom === "diagnostic")) return jouer({ noms: [nom], accueil: nom === "telephone" ? "Je regarde ton téléphone." : "Ton PC ne répond pas. Je regarde ton téléphone.", fin: "",
      sujets: [{ cle: "telephone", titre: "Ton téléphone", chiffre: "…", unite: "", sous: "", dit: "", souci: "", alerte: "", lignes: [], boutons: [], forme: {}, mesurer: true }] });
    e.dataset.etat = "souci"; former("alerte", null, true); ecrire(r.message || (r.statut ? r.erreur : "") || "Ton PC ne répond pas : réessaie quand il est allumé."); boutons([{ nom: "Réessayer", scene: nom }]);
  }
  function fermer() { if (!e || e.hidden) return; tour++; suivant = null; M().taire(); mots = null; demonter(); e.hidden = true; signaler(); document.body.toggleAttribute("data-scene", false); suivant = null; try { retour?.focus({ preventScroll: true }); } catch {} retour = null; window.dispatchEvent(new Event("happy:scene-finie")); }

  // ---------- les trois boutons de l'accueil ----------
  const ancre = document.querySelector("#hb-mot") || document.querySelector("#hb-salut");
  if (ancre) {
    const z = document.createElement("div"); z.id = "hb-trois"; z.setAttribute("role", "group"); z.setAttribute("aria-label", "Demander à HAPPY");
    z.innerHTML = `<button type="button" data-scene="point">Le point</button><button type="button" data-scene="emploi">Ma journée</button><button type="button" data-scene="diagnostic">Diagnostic</button>`;
    z.onclick = ev => { const b = ev.target.closest("button[data-scene]"); if (b) demander(b.dataset.scene); }; ancre.after(z);
    z.addEventListener("pointerdown", () => { charger(); }, { passive: true });                               // la 3D arrive pendant que le PC rassemble
  }
  document.addEventListener("visibilitychange", () => { if (document.hidden && e && !e.hidden) M().taire(); });
  window.HAPPY_SCENE = { demander, jouer, fermer, ouverte: () => !!e && !e.hidden, _trois: () => trois };      // _trois : pour les tests et les images
})();

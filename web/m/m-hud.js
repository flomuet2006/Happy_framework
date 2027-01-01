// HAPPY — téléphone : interface HUD (refonte 10.0).
// Une appli centrée sur la discussion : barre du haut (discussions, mode de vie, PC), accueil avec le noyau HAPPY CORE,
// zone de saisie toujours en bas, conversation vocale « Live » plein écran, feuilles pour le PC, les réglages et les modes.
// S'ajoute PAR-DESSUS m.js : aucune fonction n'est remplacée, on réutilise ses éléments (mêmes identifiants) et le pont window.HAPPY_M.
// Désactivable : Réglages › Apparence › « Interface HUD » (l'ancienne interface revient telle quelle).
(() => {
  "use strict";
  const CLE = "happy.m.hud";
  const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const TAU = Math.PI * 2;
  const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const echapper = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const M = () => window.HAPPY_M;
  const actif = document.documentElement.classList.contains("hud"), epure = document.documentElement.classList.contains("epure");

  // ---------- réglage : interface HUD ou ancienne ----------
  const reglages = $("#page-reglages .grille");
  const apparence = $("#carte-apparence");
  if (apparence) {
    const l = document.createElement("label"); l.className = "ligne";
    l.innerHTML = `<span>Style de l'appli</span><select id="opt-style"><option value="futuriste">Jarvis</option><option value="epure">Épuré</option><option value="ancien">Ancienne interface</option></select>`;
    apparence.insertBefore(l, apparence.querySelector("p"));
    const choix = l.querySelector("select"); choix.value = !actif ? "ancien" : epure ? "epure" : "futuriste";
    choix.onchange = () => { try { localStorage.setItem(CLE, choix.value === "ancien" ? "off" : "on"); if (choix.value !== "ancien") localStorage.setItem("happy.m.style", choix.value); } catch {} location.reload(); };
    if (actif && $("#aide-theme")) $("#aide-theme").textContent = "Épuré et Jarvis ont leurs propres couleurs. L'ancienne interface reprend le thème choisi sur ton PC.";
  }
  if (!actif) return;

  // Garde-fou : si la feuille de styles HUD n'a pas pu être chargée (PC pas à jour, ancien cache…), on garde
  // l'ancienne interface plutôt qu'une page cassée, et on dit pourquoi.
  if (getComputedStyle(document.documentElement).getPropertyValue("--hb-ok").trim() !== "1") {
    document.documentElement.classList.remove("hud");
    fetch("/m-hud.css", { cache: "no-store" }).then(r => r.status).catch(() => "réseau").then(st => {
      const dire = () => M()?.alerte?.(`Interface HUD indisponible (styles : ${st}). Relance HAPPY sur le PC puis recharge cette page.`);
      setTimeout(dire, 1500);
    });
    return;
  }

  const app = $("#vue-app");
  if (!app) return;
  const SVG = {
    menu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="square"><path d="M4 7h16M4 12h10M4 17h16"/></svg>',
    pc: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 4h18v12H3zM8 20h8M12 16v4"/></svg>',
    live: '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="square"><path d="M5 10v4M9 7v10M13 4v16M17 8v8M21 11v2"/></svg>',
    clavier: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="square"><path d="M3 6h18v12H3zM7 10h1M11 10h1M15 10h1M8 14h8"/></svg>',
    fin: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="square"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  };

  // ---------- fond : trame hexagonale fine + bande de balayage (dessinée une fois, la bande à 20 images/s) ----------
  const grille = document.createElement("canvas"); grille.id = "hb-grille"; grille.setAttribute("aria-hidden", "true");
  grille.style.cssText = "position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:0";
  document.body.insertBefore(grille, document.body.firstChild);
  (() => {
    const g = grille.getContext("2d"); let W = 0, H = 0, motif = null, prochain = 0, enCours = false;
    if (epure) { grille.remove(); return; }                                                         // style épuré : un fond uni
    const bande = () => !calme && !document.documentElement.hasAttribute("data-calme");            // Concentration, Silence, Nuit : rien ne bouge derrière le texte
    // teinte de la trame et fond de page, lus dans la feuille de style : le thème clair n'a rien à redire ici
    let trait = "63,228,255", bord = "2,7,12", force = .06;
    function teintes() {
      const s = getComputedStyle(document.body), h = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(s.getPropertyValue("--bg").trim());
      trait = s.getPropertyValue("--hb").trim() || trait; if (h) bord = h.slice(1).map(x => parseInt(x, 16)).join(",");
      force = document.documentElement.dataset.mode === "clair" ? .11 : .06;
    }
    function taille() {
      teintes(); const d = Math.min(devicePixelRatio || 1, 2); W = Math.round(innerWidth * d); H = Math.round(innerHeight * d); grille.width = W; grille.height = H;
      motif = document.createElement("canvas"); motif.width = W; motif.height = H; const m = motif.getContext("2d");
      const r = 16 * d, h = r * Math.sqrt(3); m.strokeStyle = `rgba(${trait},${force})`; m.lineWidth = d;
      for (let y = -h, l = 0; y < H + h; y += h / 2, l++) for (let x = (l % 2) * r * 1.5 - r * 3; x < W + r * 3; x += r * 3) {
        m.beginPath(); for (let k = 0; k < 6; k++) { const a = k * TAU / 6; m.lineTo(x + r * Math.cos(a), y + r * Math.sin(a)); } m.closePath(); m.stroke(); }
      const v = m.createRadialGradient(W / 2, H * .3, 0, W / 2, H * .3, Math.max(W, H) * .8); v.addColorStop(0, `rgba(${bord},0)`); v.addColorStop(1, `rgba(${bord},.95)`);
      m.fillStyle = v; m.fillRect(0, 0, W, H); dessiner(0);
      if (!enCours && bande()) { enCours = true; requestAnimationFrame(boucle); }
    }
    function dessiner(t) {
      g.clearRect(0, 0, W, H); g.drawImage(motif, 0, 0); if (!bande()) return;
      const y = (t / 9000 % 1) * H * 1.3 - H * .15, b = g.createLinearGradient(0, y - 60, 0, y);
      b.addColorStop(0, `rgba(${trait},0)`); b.addColorStop(1, `rgba(${trait},.06)`); g.fillStyle = b; g.fillRect(0, y - 60, W, 60);
    }
    function boucle(t) { enCours = bande(); if (!enCours) return; requestAnimationFrame(boucle); if (document.hidden || t < prochain) return; prochain = t + 50; dessiner(t); }
    taille(); addEventListener("resize", taille); addEventListener("happy:theme", taille);           // clair ou sombre, mode de vie, contraste
  })();

  // ---------- le noyau : HAPPY CORE (happy-core-*.js), piloté par les vrais états de HAPPY ----------
  // Le pont ci-dessous est le seul endroit qui traduit les événements de l'appli en états du noyau ; le moteur
  // graphique ne connaît que les canaux « app » (accueil), « live » (conversation) et « appairage ».
  const etatIle = () => ($("#ile")?.dataset.etat) || "veille";
  const HC = window.HappyCore && window.HappyCore.creer ? window.HappyCore : null;
  const creerNoyau = (cv, canal, densite, audio) => HC ? HC.creer(cv, { canal, densite, audio }) : null;
  const VERS_CORE = { veille: "repos", ecoute: "ecoute", reflexion: "reflexion", parle: "parole", hors: "hors" };
  let etatPC = null, planVu = null, erreurJusqua = 0;
  function publierApp() {
    if (!HC) return;
    const r = etatPC || {}, d = {};
    let e = VERS_CORE[etatIle()] || "repos";                       // état du PC (sondé) + attente locale d'une réponse
    if (e !== "hors") {
      if (Date.now() < erreurJusqua) e = "erreur";                 // une tâche vient d'échouer
      else if ((e === "repos" || e === "reflexion") && r.plan && r.plan.etat === "en_cours") e = "traitement";   // HAPPY exécute un plan
      else if (e === "repos" && r.ia === false) e = "erreur";       // aucune IA configurée sur le PC
    }
    if (e === "traitement" && r.pc && typeof r.pc.cpu === "number") d.charge = r.pc.cpu / 100;   // intensité = charge réelle du PC
    HC.publier("app", e, d);
  }
  // m.js publie chaque réponse de /api/etat ; un plan qui passe en échec déclenche l'état erreur quelques secondes
  window.addEventListener("happy:etat", ev => {
    const r = ev.detail; if (!r || !r.ok) return;
    const cle = r.plan ? `${r.plan.id}:${r.plan.etat}` : "";
    if (planVu !== null && cle !== planVu && r.plan && r.plan.etat === "echec") { erreurJusqua = Date.now() + 6000; setTimeout(publierApp, 6100); }
    planVu = cle; etatPC = r; publierApp();
  });
  const ile = $("#ile"); if (ile) new MutationObserver(publierApp).observe(ile, { attributes: true, attributeFilter: ["data-etat"] });
  publierApp();

  // ---------- écran d'appairage (après le scan du QR code, ou code tapé à la main) ----------
  const vueApp = $("#vue-appairage");
  if (vueApp) {
    const champ = $("#code"), nom = $("#nom"), bouton = $("#btn-appairer"), msg = $("#msg-appairage"), carte = vueApp.querySelector(".carte");
    vueApp.querySelector("#sphere-app")?.remove();
    vueApp.querySelector("h1")?.remove(); vueApp.querySelector(".surtitre")?.remove();
    const tete = document.createElement("div"); tete.id = "hb-app-tete";
    tete.innerHTML = `<div class="hb-app-tele"><span>Liaison <b>sécurisée</b></span><span>Tailscale</span><span id="hb-app-heure">--:--</span></div>
      <button type="button" id="hb-app-noyau" aria-hidden="true" tabindex="-1"><canvas></canvas></button>
      <b class="hb-app-marque">HAPPY</b><p class="hb-app-sous">Relie cet iPhone à ton PC</p>
      <ol class="hb-etapes" aria-hidden="true"><li data-e="1"><i>1</i>Code</li><li data-e="2"><i>2</i>Nom</li><li data-e="3"><i>3</i>Liaison</li></ol>`;
    vueApp.insertBefore(tete, vueApp.firstChild);
    creerNoyau(tete.querySelector("canvas"), "appairage", 900);
    if (carte) {
      carte.classList.add("hb-pan");
      const h2 = carte.querySelector("h2"); if (h2) h2.textContent = "Appairage";
      const sousC = carte.querySelector(".sous"); if (sousC) sousC.innerHTML = "Scanne le QR code affiché sur le PC, ou tape son code.<br>Sur le PC : <b>Réglages › Téléphone › Générer un code</b>.";
      const puce = document.createElement("span"); puce.id = "hb-qr"; puce.hidden = true; puce.textContent = "✓ Code reçu du QR code";
      champ.before(puce);
      bouton.textContent = "Établir la liaison";
      const pied = document.createElement("p"); pied.className = "hb-app-pied";
      pied.innerHTML = "Le code est valable quelques minutes et ne sert qu'une fois.<br>Tailscale doit être actif sur le PC et sur ce téléphone.";
      carte.after(pied);
    }
    const majEtapes = () => {
      const ok = champ.value.replace(/-/g, "").length === 8, enCours = bouton.disabled;
      const e = enCours ? 3 : ok ? 2 : 1;
      tete.querySelectorAll(".hb-etapes li").forEach(li => { const n = +li.dataset.e; li.className = n < e ? "fait" : n === e ? "actuel" : ""; });
      champ.classList.toggle("hb-complet", ok);
      if (HC) HC.publier("appairage", enCours ? "traitement" : msg.dataset.erreur ? "erreur" : ok ? "ecoute" : "repos");
    };
    champ.addEventListener("input", majEtapes);
    new MutationObserver(majEtapes).observe(msg, { childList: true, characterData: true, subtree: true });
    new MutationObserver(majEtapes).observe(bouton, { attributes: true, attributeFilter: ["disabled"] });
    // code arrivé par le QR code : on le signale et on passe directement au nom (ou à la liaison)
    setTimeout(() => {
      if (champ.value.replace(/-/g, "").length === 8) { $("#hb-qr").hidden = false; }
      majEtapes();
    }, 0);
    const heure = () => { const h = $("#hb-app-heure"); if (h) h.textContent = new Date().toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" }); };
    heure(); setInterval(heure, 15000);
  }

  let mode = HappyModes.etat;                                          // mode de vie en cours (modes.js) : voir « modes de vie » plus bas

  // ---------- barre du haut + télémétrie ----------
  const barre = document.createElement("header"); barre.id = "hb-barre";
  barre.innerHTML = `<button type="button" class="hb-hex hex" id="hb-menu" aria-label="Mes discussions">${SVG.menu}</button>
    <button type="button" id="hb-mode" aria-label="Changer de mode de vie"><b>HAPPY</b><span><i></i>Mode <em id="hb-mode-nom">Perso</em><em id="hb-mode-fin"></em></span></button>
    <button type="button" class="hb-hex hex" id="hb-pc" aria-label="Contrôler le PC">${SVG.pc}</button>`;
  const tele = document.createElement("div"); tele.id = "hb-tele"; tele.setAttribute("aria-hidden", "true");
  tele.innerHTML = `<span>Liaison <b id="hb-lien">PC</b></span><span>État <b class="hb-etat" id="hb-etat">—</b></span><span id="hb-heure">--:--</span>`;
  app.insertBefore(tele, app.firstChild); app.insertBefore(barre, app.firstChild);
  $("#hb-menu").onclick = () => $("#btn-liste")?.click();
  // dans une discussion : revenir à l'accueil, voir son titre, en ouvrir une autre (la télémétrie laisse sa place au texte)
  const teteFil = document.createElement("div"); teteFil.id = "hb-fil-tete";
  teteFil.innerHTML = `<button type="button" id="hb-retour" aria-label="Revenir à l'accueil"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>Accueil</button><b id="hb-fil-titre"></b>
    <button type="button" id="hb-nouvelle" aria-label="Nouvelle discussion"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg></button>`;
  tele.after(teteFil);
  const majTitre = () => { $("#hb-fil-titre").textContent = M()?.S?.chat?.titre || ""; };
  new MutationObserver(majTitre).observe($("#titre-chat"), { childList: true, characterData: true, subtree: true });
  $("#hb-retour").onclick = () => { $("#saisie").blur(); M()?.allerPage("accueil"); };
  $("#hb-nouvelle").onclick = () => M()?.nouvelle();

  function majTele() {
    const e = etatIle(), hors = e === "hors";
    document.body.dataset.hbLien = hors ? "hors" : "ok";
    $("#hb-etat").textContent = $("#ile-texte")?.textContent || "—";
    const st = ($("#sous-titre")?.textContent || "").split("·").map(s => s.trim()).filter(Boolean);
    $("#hb-lien").textContent = hors ? "perdue" : (st[1] || "PC");
    $("#hb-heure").textContent = new Date().toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" });
    const sous = $("#hb-sous"); if (sous) sous.innerHTML = hors ? "Liaison avec le PC <i>perdue</i>" : e !== "veille" ? `HAPPY <i>${echapper($("#ile-texte")?.textContent || "")}</i>`
      : mode.actuel === "silence" ? "Écris-moi, je réponds sans un bruit." : "Tous les systèmes <i>en ligne</i> · à ton écoute";
    if ($("#hb-n-heure")) {
      const d = new Date(); $("#hb-n-heure").innerHTML = HappyModes.grandeHeure();
      $("#hb-n-date").textContent = d.toLocaleDateString(HappyLangue.locale(), { weekday: "long", day: "numeric", month: "long" });
    }
  }
  new MutationObserver(majTele).observe($("#ile"), { attributes: true, subtree: true, childList: true, characterData: true });
  new MutationObserver(majTele).observe($("#sous-titre"), { childList: true, characterData: true, subtree: true });
  setInterval(majTele, 15000);
  HappyLangue.quand(() => { dessine = ""; majTele(); dessinerAvant(); });                                     // les dates suivent la langue

  // ---------- accueil : le noyau, le salut, l'essentiel ----------
  const accueil = $("#page-accueil");
  const zoneNoyau = document.createElement("button"); zoneNoyau.type = "button"; zoneNoyau.id = "hb-noyau"; zoneNoyau.setAttribute("aria-label", "Parler à HAPPY");
  zoneNoyau.innerHTML = "<canvas></canvas>";
  const salut = document.createElement("h1"); salut.id = "hb-salut";
  const sous = document.createElement("p"); sous.id = "hb-sous";
  const vie = document.createElement("section"); vie.id = "hb-vie"; vie.setAttribute("aria-label", "Mode de vie");      // ce que montre chaque mode : voir plus bas
  vie.innerHTML = `<div id="hb-nuit"><time id="hb-n-heure">--:--</time><p id="hb-n-date"></p><p id="hb-n-suite"></p></div>
    <div id="hb-focus"><b id="hb-f-reste" role="timer"></b><h2 id="hb-f-tache"></h2><p id="hb-f-info"></p><div id="hb-f-actions"></div></div>
    <div id="hb-avant" class="hb-pan"><h2 id="hb-a-titre"></h2><ul id="hb-a-liste"></ul><button type="button" data-avant="toutes">Toutes mes tâches</button></div>`;
  accueil.insertBefore(vie, accueil.firstChild); accueil.insertBefore(sous, vie); accueil.insertBefore(salut, sous); accueil.insertBefore(zoneNoyau, salut);
  zoneNoyau.onclick = () => $("#btn-voix")?.click();
  creerNoyau(zoneNoyau.querySelector("canvas"), "app", 1600);
  let nomPC = "";                                                                                             // le prénom réglé sur le PC, si le téléphone n'en porte pas
  const prenom = () => { const n = M()?.S?.nom || ""; const m = n.match(/\b(?:de|d')\s*([A-ZÀ-Ý][\wÀ-ÿ-]{1,20})/); return m ? m[1] : nomPC; };
  function majSalut() { const s = $("#acc-salut")?.textContent || "Bonjour", p = prenom(); salut.textContent = p ? `${s}, ${p}` : s; }
  new MutationObserver(majSalut).observe($("#acc-salut"), { childList: true, characterData: true, subtree: true }); majSalut();
  // après le scan du visage : HAPPY t'accueille avec l'essentiel, comme le ferait Jarvis (textes tirés de l'état du PC, sans passer par l'IA)
  const mot = document.createElement("button"); mot.type = "button"; mot.id = "hb-mot"; mot.hidden = true; salut.after(mot);
  const CLE_VU = "happy.m.vu", CLE_DIT = "happy.m.dit", garde = k => { try { return Number(localStorage.getItem(k)) || 0; } catch { return 0; } }, noter = (k, v) => { try { localStorage.setItem(k, v); } catch {} };
  let accueillir = 0;
  let dit = [];                                                                                             // la voix dit tout ; l'écran ne répète pas l'agenda et les tâches affichés juste en dessous
  const phraseMot = () => [salut.textContent + ".", ...dit.map(t => window.HappyLangue?.t(t) || t)].join(" ");
  function essentiel(r) {
    if (!r.ok) return [[], ["Ton PC ne répond pas : voici ce que j'ai gardé."]];
    const jour = [], l = [], a = (r.agenda || [])[0], retard = (r.taches || []).filter(t => t.en_retard && !t.fait).length, pc = r.pc || {}, b = pc.batterie, vu = garde(CLE_VU);
    jour.push(a ? `Prochain rendez-vous : ${a.titre}, ${a.quand}.` : "Rien de prévu.");
    if (retard) jour.push(retard > 1 ? `${retard} tâches en retard.` : "Une tâche en retard.");
    if (b && b.pct <= 20 && !b.secteur) l.push(`Ton PC n'a plus que ${b.pct} % de batterie.`); else if (pc.disque >= 90) l.push(`Le disque de ton PC est plein à ${pc.disque} %.`); else l.push("Ton PC va bien.");
    const neuf = vu && r.maintenant - vu > 600 ? (r.notifs || []).filter(n => n.t > vu).length : 0;
    if (neuf) l.push(neuf > 1 ? `${neuf} alertes en ton absence.` : "Une alerte en ton absence.");
    return [jour, l];
  }
  /** Dit le bonjour. L'iPhone peut refuser qu'une appli parle avant qu'on la touche : il part alors au premier toucher, dans les trente secondes. */
  async function saluer() {
    const r = await M().dire(phraseMot()); if (r === "dit" || r === "coupe") return noter(CLE_DIT, Date.now()); if (r !== "bloque") return;
    const suite = e => { clearTimeout(fin); document.removeEventListener("click", suite, true); if (!mot.hidden && !e.target.closest("#hb-mot")) { noter(CLE_DIT, Date.now()); M().lire(phraseMot()); } };
    const fin = setTimeout(() => document.removeEventListener("click", suite, true), 30000); document.addEventListener("click", suite, true);
  }
  window.addEventListener("happy:ouvert", () => { accueillir = Date.now(); });
  window.addEventListener("happy:etat", ev => {
    const r = ev.detail; if (!r || r.statut === 401 || r.statut === 423) return;
    if (r.ok && r.prenom && r.prenom !== nomPC) { nomPC = String(r.prenom).slice(0, 40); majSalut(); }
    if (accueillir && Date.now() - accueillir < 20000 && !accueil.hidden) {
      const [jour, reste] = essentiel(r); dit = [...jour, ...reste]; mot.textContent = ""; reste.forEach((t, i) => { const s = document.createElement("span"); s.style.setProperty("--i", i); s.textContent = t; mot.appendChild(s); });
      mot.hidden = false;
      // à voix haute au plus une fois par heure ; lire() respecte la lecture coupée et les modes silencieux
      if (localStorage.getItem("happy.m.bonjour") !== "0" && getComputedStyle(salut).display !== "none" && Date.now() - garde(CLE_DIT) > 3600e3) setTimeout(saluer, 700);   // le temps que la langue de l'appareil s'applique
    }
    accueillir = 0; if (r.ok && r.maintenant && !document.hidden) noter(CLE_VU, r.maintenant);
  });
  mot.onclick = () => { noter(CLE_DIT, Date.now()); M().lire(phraseMot()); };                                                                      // l'iPhone peut refuser de parler tout seul : un toucher suffit
  new MutationObserver(() => { if (accueil.hidden) mot.hidden = true; }).observe(accueil, { attributes: true, attributeFilter: ["hidden"] });
  const optBonjour = $("#opt-bonjour"); if (optBonjour) { optBonjour.checked = localStorage.getItem("happy.m.bonjour") !== "0"; optBonjour.onchange = () => { try { localStorage.setItem("happy.m.bonjour", optBonjour.checked ? "1" : "0"); } catch {} }; }
  // jauges segmentées sous « À réviser » et « PC » (valeurs lues dans les tuiles que m.js remplit)
  for (const [id, src] of [["#t-pc", "#t-pc-arc"], ["#t-revision", "#t-rv-arc"]]) {
    const t = $(id); if (!t) continue; const j = document.createElement("i"); j.className = "hb-jauge"; j.innerHTML = "<u></u>"; t.appendChild(j);
    const copier = () => { const v = parseFloat(getComputedStyle($(src)).getPropertyValue("--p")) || 0; j.style.setProperty("--p", Math.max(0, Math.min(100, v))); };
    new MutationObserver(copier).observe($(src), { attributes: true, attributeFilter: ["style"] }); copier();
  }
  const rvN = $("#t-rv-n"); if (rvN) new MutationObserver(() => { const n = parseInt(rvN.textContent) || 0; $("#t-revision .hb-jauge")?.style.setProperty("--p", Math.min(100, n * 5)); }).observe(rvN, { childList: true, characterData: true, subtree: true });

  // ---------- zone de saisie : toujours en bas, sur l'accueil comme dans la discussion ----------
  const form = $("#form-saisie");
  if (form) {
    for (const el of [$("#pieces"), $("#fichier"), form]) if (el) app.appendChild(el);
    const conv = $("#btn-conv"); if (conv) conv.innerHTML = SVG.live;
    $("#btn-envoyer").textContent = "➤";
    $("#saisie").placeholder = "Commande…";
    // depuis l'accueil, envoyer ouvre la discussion (m.js ajoute la bulle dans le fil)
    form.addEventListener("submit", () => { if (!accueil.hidden && $("#saisie").value.trim()) M()?.allerPage?.("chat"); }, true);
  }
  // une discussion vide n'a pas d'intérêt : on montre l'accueil à la place
  const fil = $("#fil");
  if (fil) new MutationObserver(() => {
    const vide = fil.children.length === 1 && fil.firstElementChild.classList.contains("accueil");
    if (vide && !$("#page-chat").hidden) M()?.allerPage?.("accueil");
  }).observe(fil, { childList: true });

  // sous la dernière réponse (et sous celle que tu touches) : la copier ou l'écouter ; un bouton ramène en bas quand on a remonté le fil
  if (fil) {
    const actes = b => {
      if (!b._texte || b.querySelector(".hb-actes")) return;
      const z = document.createElement("div"); z.className = "hb-actes";
      z.innerHTML = `<button type="button" data-acte="copier">Copier</button>${window.Audio ? '<button type="button" data-acte="lire">Écouter</button>' : ""}`;
      b.appendChild(z);
    };
    const bas = document.createElement("button"); bas.type = "button"; bas.id = "hb-bas"; bas.hidden = true; bas.setAttribute("aria-label", "Aller au dernier message");
    bas.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 9l7 7 7-7"/></svg>'; fil.after(bas);
    const reste = () => fil.scrollHeight - fil.scrollTop - fil.clientHeight;
    let colle = true;                                                    // tu lis le bas du fil : il y reste quand le clavier ou l'en-tête changent la hauteur
    const majBas = () => { bas.hidden = reste() < 160; };
    new ResizeObserver(() => { if (colle) fil.scrollTop = fil.scrollHeight; majBas(); }).observe(fil);
    bas.onclick = () => fil.scrollTo({ top: fil.scrollHeight, behavior: calme ? "auto" : "smooth" });
    fil.addEventListener("scroll", () => { colle = reste() < 90; majBas(); }, { passive: true });
    new MutationObserver(() => {
      const enBas = reste() < 90, l = [...fil.querySelectorAll(".bulle.jarvis:not(.reflexion)")];
      l.forEach((b, i) => { actes(b); b.classList.toggle("derniere", i === l.length - 1); }); if (enBas) fil.scrollTop = fil.scrollHeight; majBas();
    }).observe(fil, { childList: true });
    let lue = null;
    const finir = () => { if (lue) lue.textContent = "Écouter"; lue = null; };
    fil.addEventListener("click", async e => {
      const b = e.target.closest("button[data-acte]");
      if (!b) { if (!e.target.closest("a, button") && !String(getSelection())) e.target.closest(".bulle.jarvis")?.classList.toggle("ouverte"); return; }     // toucher une réponse plus ancienne montre ses boutons
      const texte = b.closest(".bulle")._texte;
      if (b.dataset.acte === "copier") { try { await navigator.clipboard.writeText(texte); M().alerte("Copié."); } catch { M().alerte("Copie impossible sur ce téléphone."); } return; }
      const encore = lue === b; M().taire(); finir(); if (encore) return;
      lue = b; b.textContent = "Arrêter"; await M().lire(texte); if (lue === b) finir();
    });
  }

  // ---------- feuilles ----------
  const voile = document.createElement("div"); voile.id = "hb-voile"; voile.hidden = true; document.body.appendChild(voile);
  const feuilles = [];
  function preparerFeuille(el, titre, legende, extraTitre = "") {
    if (!el) return;
    el.classList.add("hb-feuille"); el.setAttribute("role", "dialog"); el.setAttribute("aria-label", titre);
    const t = document.createElement("div"); t.className = "hb-feuille-tete";
    t.innerHTML = `<div class="hb-poignee"></div><h2>${echapper(titre)}${extraTitre}</h2>${legende ? `<p>${echapper(legende)}</p>` : ""}`;
    el.insertBefore(t, el.firstChild); feuilles.push(el);
    animerTete(el, t);
  }
  // la tête d'une feuille : une croix, et la feuille suit le doigt vers le bas avant de se fermer
  function animerTete(el, t) {
    const x = document.createElement("button"); x.type = "button"; x.className = "hb-croix"; x.setAttribute("aria-label", "Fermer");
    x.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>'; x.onclick = fermer; t.appendChild(x);
    let y0 = null, dy = 0;
    const lacher = () => { if (y0 == null) return; y0 = null; el.style.transition = "transform .18s"; el.style.transform = ""; if (dy > 70) { el.style.transition = ""; fermer(); } dy = 0; };
    t.addEventListener("touchstart", e => { if (e.target.closest("button")) return; y0 = e.touches[0].clientY; dy = 0; el.style.animation = el.style.transition = "none"; }, { passive: true });
    t.addEventListener("touchmove", e => { if (y0 == null) return; dy = Math.max(0, e.touches[0].clientY - y0); el.style.transform = `translateY(${dy}px)`; if (e.cancelable) e.preventDefault(); }, { passive: false });
    t.addEventListener("touchend", lacher); t.addEventListener("touchcancel", () => { dy = 0; lacher(); });
    // la page est tout en haut : la tirer vers le bas la ferme aussi (sans viser la poignée), sauf sur un réglage qui glisse
    let c0 = null, dx0 = 0;
    el.addEventListener("touchstart", e => { c0 = e.touches.length === 1 && el.scrollTop <= 0 && !t.contains(e.target) && !e.target.closest("input, textarea, select, canvas, .hf-jours") ? e.touches[0].clientY : null; dx0 = e.touches[0].clientX; }, { passive: true });
    el.addEventListener("touchmove", e => {
      if (c0 == null) return; const d = e.touches[0].clientY - c0;
      if (y0 == null) { if (d < -6 || Math.abs(e.touches[0].clientX - dx0) > 24 || el.scrollTop > 0) { c0 = null; return; } if (d < 14) return; y0 = c0 + 14; el.style.animation = el.style.transition = "none"; }
      dy = Math.max(0, e.touches[0].clientY - y0); el.style.transform = `translateY(${dy}px)`; if (e.cancelable) e.preventDefault();
    }, { passive: false });
    el.addEventListener("touchend", () => { if (c0 != null && y0 != null) lacher(); c0 = null; }); el.addEventListener("touchcancel", () => { if (c0 != null) { dy = 0; lacher(); } c0 = null; });
  }
  function ouvrir(el) {
    fermer(); if (!el) return;
    voile.hidden = false; el.style.animation = el.style.transition = el.style.transform = ""; el.hidden = false; el.scrollTop = 0;
    if (el.id === "page-etat") M()?.sonder?.();
  }
  function fermer() { voile.hidden = true; feuilles.forEach(f => { f.hidden = true; }); }
  voile.onclick = fermer;
  document.addEventListener("keydown", e => { if (e.key === "Escape") fermer(); });
  const etat = $("#page-etat"), reg = $("#page-reglages");
  // ces deux pages deviennent des feuilles : m.js les masque déjà quand on change de page
  // (on les sort de #vue-app, qui forme son propre empilement, pour qu'elles passent au-dessus du voile)
  [etat, reg].forEach(p => { if (p) { p.classList.remove("page"); p.hidden = true; document.body.appendChild(p); } });
  preparerFeuille(etat, "PC", "Commandes fixes, jamais passées par l'IA", ` <small id="hb-pc-etat">◆ EN LIGNE</small>`);
  preparerFeuille(reg, "Réglages", "Ce téléphone · voix, alertes, Siri, apparence");
  $("#hb-pc").onclick = () => ouvrir(etat);
  // tout ce qui menait aux anciennes pages « Mon PC » / « Réglages » (tuile CPU, notifications, liens) ouvre la feuille
  if (M()) M().intercepter = nom => nom === "etat" ? (ouvrir(etat), true) : nom === "reglages" ? (ouvrir(reg), true) : false;
  // un seul accès au PC : le bouton en haut à droite (le raccourci « Mon PC » de l'accueil fait doublon)
  $$('#page-accueil .acc-raccourcis [data-aller="etat"]').forEach(b => { b.hidden = true; b.classList.add("hb-doublon"); });
  // l'armurerie (ajoutée par Flo) reste accessible, rangée dans les réglages
  if (reg && reglages) {
    const c = document.createElement("div"); c.className = "carte"; c.innerHTML = "<h2>Extras</h2>";
    for (const id of ["#btn-armure", "#btn-armure-3d"]) { const b = $(id); if (b) { b.classList.add("bouton"); c.appendChild(b); } }
    if (c.children.length > 1) reglages.appendChild(c);
  }
  // Réglages : un sommaire pour aller droit à la bonne carte
  if (reg && reglages) {
    const som = document.createElement("nav"); som.id = "hb-sommaire"; som.setAttribute("aria-label", "Sommaire des réglages");
    const carteDe = s => { const e = reglages.querySelector(s); return e && e.closest(".carte"); };
    const cibles = [["Voix", "#opt-lecture"], ["Alertes", "#opt-notifs"], ["Apparence", "#carte-apparence h2"], ["Modes", "#carte-vie h2"], ["Verrou", "#opt-verrou"], ["Langue", "#opt-langue"], ["Siri", "#btn-siri"], ...(window.HAPPY_SANTE?.iphone ? [["Batterie", "#btn-batterie"]] : []), ["Ouverture", "#opt-ouverture"], ["Appareil", "#btn-oublier"]]
      .map(([nom, s]) => [nom, carteDe(s)]).filter(([, c]) => c);
    for (const [nom, c] of cibles) {
      const b = document.createElement("button"); b.type = "button"; b.textContent = nom;
      b.onclick = () => { const h = reg.querySelector(".hb-feuille-tete").offsetHeight; reg.scrollTo({ top: c.offsetTop - h, behavior: calme ? "auto" : "smooth" }); };
      som.appendChild(b);
    }
    reg.querySelector(".hb-feuille-tete").appendChild(som);
  }
  // état du lien dans la tête de la feuille PC
  setInterval(() => { const s = $("#hb-pc-etat"); if (s) { const h = etatIle() === "hors"; s.textContent = h ? "◆ INJOIGNABLE" : "◆ EN LIGNE"; s.style.color = h ? "var(--red)" : ""; } }, 2000);

  // ---------- tiroir des discussions : pied avec l'appareil et les réglages ----------
  const panneau = $("#panneau-chats");
  if (panneau) {
    const h2 = panneau.querySelector(".entete-panneau h2"); if (h2) h2.textContent = "Archives";
    const n2 = $("#btn-nouveau2"); if (n2) n2.textContent = "＋ Nouvelle session";
    const pied = document.createElement("div"); pied.id = "hb-pied";
    pied.innerHTML = `<span class="hb-avatar hex" id="hb-avatar">H</span><div><b id="hb-appareil">Ce téléphone</b><small>Réglages · voix · Siri</small></div><button type="button" class="hex" id="hb-reglages" aria-label="Réglages">⚙︎</button>`;
    panneau.appendChild(pied);
    const majPied = () => { const n = M()?.S?.nom || "Ce téléphone"; $("#hb-appareil").textContent = n; $("#hb-avatar").textContent = (prenom() || n).charAt(0).toUpperCase(); };
    setTimeout(majPied, 800);
    pied.onclick = () => { $("#btn-fermer-liste")?.click(); setTimeout(() => ouvrir(reg), 120); };
  }

  // ---------- Live : la conversation vocale plein écran ----------
  const conv = $("#conv");
  if (conv) {
    const orbe = $("#conv-orbe"), cvLive = document.createElement("canvas"); cvLive.className = "hb-noyau-live";
    orbe.appendChild(cvLive);
    const publierLive = () => {
      if (!HC) return; const c = conv.className || "", app = HC.lire("app").etat;
      HC.publier("live", app === "hors" ? "hors" : /parle/.test(c) ? "parole" : /reflexion/.test(c) ? "reflexion" : /ecoute/.test(c) ? "ecoute" : "repos");
    };
    new MutationObserver(publierLive).observe(conv, { attributes: true, attributeFilter: ["class"] }); if (HC) HC.abonner("app", publierLive);
    creerNoyau(cvLive, "live", 1800, () => { const s = M()?.S?.sphConv; return s && typeof s.externe === "number" ? s.externe : null; });
    const texte = document.createElement("p"); texte.id = "hb-live-texte"; texte.setAttribute("aria-hidden", "true");
    $("#conv-jarvis").after(texte);
    const ctrl = document.createElement("div"); ctrl.id = "hb-live-ctrl";
    ctrl.innerHTML = `<div><button type="button" id="hb-live-clavier" aria-label="Écrire plutôt">${SVG.clavier}</button><small>Clavier</small></div>
      <div><button type="button" class="fin" id="hb-live-fin" aria-label="Terminer la conversation">${SVG.fin}</button><small>Terminer</small></div>`;
    conv.appendChild(ctrl);
    $("#hb-live-fin").onclick = () => $("#conv-fin")?.click();
    $("#hb-live-clavier").onclick = () => { $("#conv-fin")?.click(); M()?.allerPage?.("chat"); setTimeout(() => $("#saisie")?.focus(), 200); };
    // la réponse s'affiche en grand et se surligne au rythme de la lecture (≈ 14 caractères par seconde)
    let phrase = "", debut = 0, minuterie = null;
    const rendre = () => {
      const parle = /parle/.test(conv.className), n = parle ? Math.min(phrase.length, Math.round((performance.now() - debut) / 1000 * 14)) : phrase.length;
      texte.innerHTML = `<span class="lu">${echapper(phrase.slice(0, n))}</span><span class="alire">${echapper(phrase.slice(n))}</span>`;
      if (n >= phrase.length) { clearInterval(minuterie); minuterie = null; }
    };
    const suivre = () => {
      const p = $("#conv-jarvis").textContent || "";
      if (p !== phrase) { phrase = p; debut = performance.now(); }
      if (/parle/.test(conv.className) && !minuterie && phrase) { debut = performance.now(); minuterie = setInterval(rendre, 80); }
      rendre();
    };
    new MutationObserver(suivre).observe($("#conv-jarvis"), { childList: true, characterData: true, subtree: true });
    new MutationObserver(suivre).observe(conv, { attributes: true, attributeFilter: ["class"] });
  }

  // ---------- modes de vie ----------
  // L'état du mode et son ambiance (couleurs, caractères, luminosité, passage animé) sont dans modes.js ; ici, l'écran d'accueil et la feuille.
  const fm = document.createElement("div"); fm.id = "hb-modes"; fm.hidden = true; fm.setAttribute("role", "dialog"); fm.setAttribute("aria-label", "Modes de vie");
  fm.innerHTML = `<div class="hb-feuille-tete"><div class="hb-poignee"></div><h2>Mode de vie</h2><p>Change d'un coup les couleurs, la voix, les alertes et les suggestions, sur le PC et ici.</p></div><div id="hb-modes-liste"></div>`;
  document.body.appendChild(fm); feuilles.push(fm);
  function majMode(e) {
    mode = e; document.body.dataset.mqMode = e.actuel;
    if (HC) HC.teinter(HappyModes.coeur());
    if ($("#saisie")) $("#saisie").placeholder = e.actuel === "silence" ? "Écris-moi…" : epure ? "Demande à HAPPY…" : "Commande…";
    $("#hb-mode-nom").textContent = e.nom || "Perso"; majFin(); majTele(); dessinerAvant();
    $("#hb-modes-liste").innerHTML = (mode.modes || []).map(m => `
      <button type="button" class="hb-mode hb-pan ${m.id === mode.actuel ? "actif" : ""}" data-mode="${echapper(m.id)}"><i class="hex">${echapper(m.icone)}</i><span><b>${echapper(m.nom)}</b><small>${echapper(m.description)}</small></span>${m.id === mode.actuel ? '<span class="hb-actif">◆ ACTIF</span>' : ""}</button>
      ${m.id === "concentration" ? `<div class="hb-durees"><button type="button" data-mode="concentration" data-min="25">25 MIN</button><button type="button" data-mode="concentration" data-min="50">50 MIN</button><button type="button" data-mode="concentration" data-min="90">1 H 30</button></div>` : ""}`).join("") + `
      <div class="hb-section">Automatique</div>
      <label class="hb-mode hb-pan"><i class="hex">☾</i><span><b>Nuit auto</b><small>${echapper(mode.plage || "23:00 → 07:00")} · retour au mode d'avant le matin</small></span><input type="checkbox" id="hb-nuit-auto" ${mode.nuit_auto ? "checked" : ""}></label>
      <button type="button" class="hb-mode hb-pan" id="hb-regler-modes"><i class="hex">⚙︎</i><span><b>Régler les modes</b><small>Couleurs, caractères, volume, luminosité, notifications</small></span></button>
      <p class="hb-note">Minuteurs, réveils et rappels sonnent dans tous les modes.</p>`;
  }

  // Accueil : minuteurs en cours, discussion du jour à reprendre, tâches à faire (la première, et combien d'autres)
  const direct = document.createElement("div"); direct.id = "hb-direct"; accueil.insertBefore(direct, vie);
  const enCours = document.createElement("button"); enCours.type = "button"; enCours.id = "hb-minuteurs"; enCours.hidden = true;
  const reprendre = document.createElement("button"); reprendre.type = "button"; reprendre.id = "hb-reprendre"; reprendre.hidden = true;
  reprendre.innerHTML = '<small>Reprendre</small><b translate="no"></b>'; direct.append(enCours, reprendre);
  reprendre.onclick = () => M()?.allerPage("chat");
  const majReprendre = () => { const c = M()?.S?.chat; reprendre.hidden = !(c && M().S.messages.length); reprendre.querySelector("b").textContent = c ? c.titre || "" : ""; majTitre(); };
  if (fil) new MutationObserver(majReprendre).observe(fil, { childList: true });
  new MutationObserver(majReprendre).observe($("#titre-chat"), { childList: true });
  const tuileTaches = document.createElement("button"); tuileTaches.type = "button"; tuileTaches.className = "tuile verre"; tuileTaches.id = "t-taches";
  tuileTaches.innerHTML = '<span class="mono">À faire <em id="t-taches-n"></em></span><b id="t-taches-une"></b><small id="t-taches-info"></small>';
  $("#t-revision").before(tuileTaches);
  const voirTaches = () => { ouvrir(etat); $('#vues-pc [data-vue="infos"]').click(); };
  tuileTaches.onclick = voirTaches;
  const minuteurs = { liste: [], recu: 0 };
  function majMinuteurs() {
    const ec = (Date.now() - minuteurs.recu) / 1000, l = minuteurs.liste.map(m => ({ id: m.id, nom: m.libelle || "Minuteur", s: m.reste_s - ec })).filter(m => m.s > 0).sort((a, b) => a.s - b.s);
    // la feuille Minuteur : ceux qui tournent, avec de quoi les arrêter (la liste ne se redessine que si elle change, sinon le doigt rate le bouton)
    const z = $("#hb-minuteur-cours"), cle = l.map(m => m.id + m.nom).join("|");
    if (z) {
      if (z.dataset.cle !== cle) { z.dataset.cle = cle; z.innerHTML = l.map(m => `<li class="hb-pan"><span translate="no">${echapper(m.nom)}</span><b></b>${m.id == null ? "" : `<button type="button" data-stop="${echapper(m.id)}">Arrêter</button>`}</li>`).join(""); }
      z.querySelectorAll("b").forEach((b, i) => { b.textContent = M().hms(l[i].s); });
    }
    enCours.hidden = !l.length; if (!l.length) return;
    enCours.innerHTML = `<small>${echapper(l[0].nom)}</small><b>${M().hms(l[0].s)}</b>${l.length > 1 ? `<i>+${l.length - 1}</i>` : ""}`;
  }
  setInterval(() => { if (!document.hidden && minuteurs.liste.length) majMinuteurs(); }, 1000);
  window.addEventListener("happy:etat", ev => {
    const r = ev.detail; if (!r || !r.ok) return;
    minuteurs.liste = r.minuteurs || []; minuteurs.recu = Date.now(); majMinuteurs(); majReprendre();
    const l = (r.taches || []).filter(t => !t.fait), t = l[0];
    $("#t-taches-n").textContent = l.length || "";
    $("#t-taches-une").textContent = t ? t.texte : "Rien à faire"; $("#t-taches-une").translate = !t;
    const quand = t && t.echeance ? (t.en_retard ? "en retard" : M().jourCourt(t.echeance)) : "";
    $("#t-taches-info").textContent = quand; tuileTaches.classList.toggle("retard", !!(t && t.en_retard));
  });
  // à réviser : la tuile ne prend de la place que s'il y a des cartes à revoir
  const majTuileRv = () => $("#t-revision").classList.toggle("rien", !(parseInt($("#t-rv-n").textContent) > 0));
  new MutationObserver(majTuileRv).observe($("#t-rv-n"), { childList: true, characterData: true, subtree: true }); majTuileRv();

  // Travail : ce qu'il faut faire en premier. Concentration : une seule tâche, et le temps qui reste. Nuit : ce qui t'attend demain.
  const enAvant = { taches: [], max: 0, rang: 0, suite: null };
  let dessine = "";
  window.addEventListener("happy:etat", ev => {
    const r = ev.detail; if (!r || !r.ok) return;
    const parId = new Map((r.taches || []).map(t => [t.id, t])), a = r.en_avant || { ids: [], max: 0 };
    Object.assign(enAvant, { max: a.max, taches: a.ids.map(i => parId.get(i)).filter(t => t && !t.fait), suite: (r.agenda || [])[0] || null });
    dessinerAvant();
  });
  const precisions = t => [t.priorite === "haute" ? "priorité haute" : "", t.en_retard ? "en retard" : t.echeance ? M().jourCourt(t.echeance) : ""].filter(Boolean).join(" · ");
  function dessinerAvant() {
    const cle = JSON.stringify([mode.actuel, mode.fin, enAvant]); if (cle === dessine) return;                  // rien n'a changé : on ne retouche pas l'affichage
    dessine = cle;
    const l = enAvant.taches, montrees = l.slice(0, enAvant.max), t = l[enAvant.rang % (l.length || 1)];
    $("#hb-a-titre").textContent = mode.actuel === "nuit" ? "Pour demain" : "À faire en premier";
    $("#hb-avant").classList.toggle("rien", !montrees.length);
    $("#hb-a-liste").innerHTML = montrees.map(t => `<li${t.en_retard ? ' class="retard"' : ""}><button type="button" class="hb-coche" data-avant="fait" data-id="${echapper(t.id)}" aria-label="C'est fait"></button><span><b translate="no">${echapper(t.texte)}</b><small>${echapper(precisions(t))}</small></span></li>`).join("")
      || `<li class="vide">Rien ne presse : aucune tâche en attente.</li>`;
    $("#hb-n-suite").textContent = enAvant.suite ? `${enAvant.suite.quand} · ${enAvant.suite.titre}` : "Rien de prévu";
    $("#hb-f-tache").textContent = t ? t.texte : "Une seule chose à la fois"; $("#hb-f-tache").translate = !t;
    $("#hb-f-info").textContent = t ? precisions(t) : "Aucune tâche en attente";
    $("#hb-f-actions").innerHTML = (t ? `<button type="button" class="fait" data-avant="fait" data-id="${echapper(t.id)}">C'est fait</button>` : "")
      + (l.length > 1 ? `<button type="button" data-avant="autre">Une autre tâche</button>` : "")
      + (mode.fin ? `<button type="button" data-avant="fin">Arrêter</button>` : `<button type="button" data-avant="25">25 min</button><button type="button" data-avant="50">50 min</button><button type="button" data-avant="90">1 h 30</button>`);
    majReste();
  }
  function majReste() { $("#hb-f-reste").textContent = mode.actuel === "concentration" && mode.fin ? M().hms(mode.fin - Date.now() / 1000) : ""; }
  setInterval(() => { if (!document.hidden && mode.actuel === "concentration") majReste(); }, 1000);
  async function changer(corps) {
    const r = await M().changerMode(corps);
    if (!r || !r.actuel) M().alerte((r && r.message) || "Changement de mode impossible.");
    return r;
  }
  vie.addEventListener("click", async e => {
    const b = e.target.closest("[data-avant]"), a = b && b.dataset.avant; if (!a) return;
    if (a === "toutes") voirTaches();
    else if (a === "autre") { enAvant.rang++; dessinerAvant(); }
    else if (a === "fin") changer({ mode: "perso" });
    else if (a !== "fait") changer({ mode: "concentration", minutes: +a });
    else {
      b.disabled = true; b.closest("li")?.classList.add("fait");
      const r = await M().api("taches", { action: "basculer", id: b.dataset.id });
      if (r && r.ok) setTimeout(() => M().sonder(), 350); else { M().alerte((r && (r.message || r.erreur)) || "Impossible de cocher cette tâche."); dessine = ""; dessinerAvant(); }
    }
  });
  function majFin() {
    const z = $("#hb-mode-fin");
    if (!mode.fin) { z.textContent = ""; return; }
    const reste = Math.max(0, mode.fin * 1000 - Date.now()) / 60000;
    z.textContent = reste >= 60 ? ` · ${Math.floor(reste / 60)} h ${String(Math.round(reste % 60)).padStart(2, "0")}` : ` · ${Math.ceil(reste)} min`;
  }
  $("#hb-mode").onclick = () => { ouvrir(fm); M()?.sonder(); };
  fm.addEventListener("click", e => {
    if (e.target.closest("#hb-regler-modes")) { ouvrir(reg); M().S.reglagesModes.montrer(); $("#carte-vie").scrollIntoView({ block: "start" }); return; }
    const b = e.target.closest("button[data-mode]"); if (!b) return;
    fermer(); changer({ mode: b.dataset.mode, minutes: +(b.dataset.min || 0) });
  });
  fm.addEventListener("change", async e => {
    if (e.target.id !== "hb-nuit-auto") return;
    const r = await M().changerMode({ action: "nuit_auto", valeur: e.target.checked });
    if (r && r.ok) { if (r.message) M().alerte(r.message); }
    else { e.target.checked = !e.target.checked; M().alerte("Réglage impossible."); }
  });
  HappyModes.suivre(majMode);
  // ---------- liste de courses : à remplir à la voix (« ajoute du lait à la liste de courses »), à cocher en magasin ----------
  const fc = document.createElement("div"); fc.id = "hb-courses"; fc.hidden = true; fc.setAttribute("role", "dialog"); fc.setAttribute("aria-label", "Liste de courses");
  fc.innerHTML = `<div class="hb-feuille-tete"><div class="hb-poignee"></div><h2>Courses <small id="hb-courses-n"></small></h2><p>Touche un article quand il est dans le panier. À la voix : « ajoute du pain à la liste de courses ».</p></div>
    <form id="hb-courses-form" class="hb-pan" autocomplete="off"><input id="hb-courses-champ" type="text" maxlength="120" placeholder="Ajouter (pain, œufs, café…)" enterkeyhint="done"><button type="submit" aria-label="Ajouter">＋</button></form>
    <p id="hb-courses-hors" hidden>Hors ligne : voici la dernière liste lue. Tu pourras cocher quand le PC répondra.</p><ul id="hb-courses-liste"></ul><button type="button" id="hb-courses-vider" hidden>Vider la liste</button>`;
  document.body.appendChild(fc); feuilles.push(fc);
  function majCourses(r) {
    if (!r || !Array.isArray(r.articles)) return;
    const l = r.articles;
    $("#hb-courses-n").textContent = l.length ? `${l.length} ARTICLE${l.length > 1 ? "S" : ""}` : "";
    $("#hb-courses-liste").innerHTML = l.length ? l.map(a => `<li><button type="button" class="hb-pan" data-id="${echapper(a.id)}"><i></i><span>${echapper(a.texte)}</span></button></li>`).join("")
      : `<li class="hb-vide">La liste est vide.</li>`;
    $("#hb-courses-vider").hidden = !l.length;
  }
  // au fond du magasin, sans réseau : la dernière liste lue s'affiche quand même
  const chargerCourses = async () => {
    const r = M() && await M().api("courses"), msg = $("#hb-courses-hors"); let vue = r && Array.isArray(r.articles) ? r : null;
    if (vue) { try { localStorage.setItem("happy.f.courses", JSON.stringify(vue.articles)); } catch {} }
    else { try { vue = { articles: JSON.parse(localStorage.getItem("happy.f.courses")) }; } catch {} }
    msg.hidden = !!(r && Array.isArray(r.articles)); majCourses(vue);
  };
  const boutonCourses = document.createElement("button"); boutonCourses.type = "button"; boutonCourses.className = "verre"; boutonCourses.id = "hb-btn-courses";
  boutonCourses.innerHTML = `<svg viewBox="0 0 24 24" class="trait" aria-hidden="true"><path d="M3 5h3l2.2 10h10.3L21 8H7"/><circle cx="10" cy="19.5" r="1.3"/><circle cx="17" cy="19.5" r="1.3"/></svg><span>Courses</span>`;   // même gabarit que les autres raccourcis
  const raccourcis = $("#page-accueil .acc-raccourcis");
  if (raccourcis) {
    // « Réviser » a déjà sa tuile (à réviser) : sa place va à la liste de courses
    raccourcis.querySelectorAll('[data-aller="reviser"]').forEach(x => { x.hidden = true; x.classList.add("hb-doublon"); });
    raccourcis.insertBefore(boutonCourses, raccourcis.children[1] || null);
  }
  const voirCourses = () => { ouvrir(fc); chargerCourses(); };
  boutonCourses.onclick = voirCourses;
  $("#hb-courses-form").addEventListener("submit", async e => {
    e.preventDefault(); const champ = $("#hb-courses-champ"), texte = champ.value.trim(); if (!texte) return;
    champ.value = ""; const r = await M().api("courses", { action: "ajouter", texte }); if (r && r.ok) majCourses(r); else M().alerte((r && r.message) || "Ajout impossible.");
  });
  $("#hb-courses-liste").addEventListener("click", async e => {
    const b = e.target.closest("button[data-id]"); if (!b || b.classList.contains("pris")) return;
    b.classList.add("pris");                                   // barré tout de suite, retiré une fois le PC d'accord
    const r = await M().api("courses", { action: "retirer", id: b.dataset.id });
    setTimeout(() => { if (r && r.ok) majCourses(r); else { b.classList.remove("pris"); M().alerte("PC injoignable : réessaie."); } }, 450);
  });
  $("#hb-courses-vider").onclick = async () => { if (!confirm("Vider toute la liste de courses ?")) return; majCourses(await M().api("courses", { action: "vider" })); };

  // ---------- minuteur : choisir la durée (le raccourci lançait toujours 25 minutes) ----------
  const fmin = document.createElement("div"); fmin.hidden = true; fmin.id = "hb-minuteur"; document.body.appendChild(fmin);
  fmin.innerHTML = `<ul id="hb-minuteur-cours"></ul><div class="hb-durees">${[1, 3, 5, 10, 15, 25, 45, 60].map(n => `<button type="button" data-min="${n}"><b>${n}</b> min</button>`).join("")}</div>
    <form id="hb-minuteur-form" class="hb-pan" autocomplete="off"><input id="hb-minuteur-champ" type="number" inputmode="numeric" min="1" max="600" placeholder="Autre durée, en minutes" aria-label="Autre durée, en minutes"><button type="submit">Lancer</button></form>`;
  preparerFeuille(fmin, "Minuteur", "Il sonne sur le PC, et ici si les alertes sont activées.");
  const lancerMinuteur = n => { if (!(n >= 1 && n <= 600)) return M().alerte("Choisis entre 1 et 600 minutes."); fermer(); M().allerPage("chat"); M().envoyer(n === 1 ? "Lance un minuteur de 1 minute." : `Lance un minuteur de ${n} minutes.`); };
  fmin.addEventListener("click", e => { const b = e.target.closest("[data-min]"); if (b) lancerMinuteur(+b.dataset.min); });
  $("#hb-minuteur-cours").addEventListener("click", async e => {
    const b = e.target.closest("[data-stop]"); if (!b) return; b.disabled = true;
    const r = await M().api("f/minuteurs", { action: "annuler", id: +b.dataset.stop }); M().alerte((r && (r.message || r.erreur)) || "PC injoignable : réessaie."); b.disabled = false; M().sonder();
  });
  $("#hb-minuteur-form").addEventListener("submit", e => { e.preventDefault(); lancerMinuteur(Math.round(+$("#hb-minuteur-champ").value)); $("#hb-minuteur-champ").value = ""; });
  const raccourciMin = $('#page-accueil [data-dire*="minuteur"]'); if (raccourciMin) raccourciMin.onclick = () => ouvrir(fmin);
  enCours.onclick = () => ouvrir(fmin);

  // ---------- réseau de la maison : appareils connectés, inconnus à confirmer (10.1) ----------
  const fr = document.createElement("div"); fr.id = "hb-reseau"; fr.hidden = true; fr.setAttribute("role", "dialog"); fr.setAttribute("aria-label", "Réseau de la maison");
  fr.innerHTML = `<div class="hb-feuille-tete"><div class="hb-poignee"></div><h2>Réseau <small id="hb-reseau-n"></small></h2><p>Les appareils connectés à ta box. Je te préviens quand un inconnu arrive. À la voix : « qui est connecté au Wi-Fi ? »</p></div>
    <button type="button" id="hb-reseau-scan" class="hb-pan">Analyser maintenant</button>
    <div id="hb-reseau-maison" hidden><p><b>Le PC est-il bien chez toi, sur le Wi-Fi de ta propre box ?</b> Je n'analyse que le réseau de ta maison, jamais au lycée, au travail ou ailleurs.</p>
      <div><button type="button" data-m="oui" class="hb-ok">Oui, chez moi</button><button type="button" data-m="non">Non</button></div></div>
    <p id="hb-reseau-cnx"></p><p id="hb-reseau-msg"></p><ul id="hb-reseau-liste"></ul>
    <button type="button" id="hb-reseau-effacer" hidden>Ce n'est pas mon réseau : tout effacer</button>`;
  document.body.appendChild(fr); feuilles.push(fr);
  const depuis = t => { if (!t) return ""; const m = Math.round((Date.now() / 1000 - t) / 60); return m < 1 ? "à l'instant" : m < 60 ? `il y a ${m} min` : m < 1440 ? `il y a ${Math.round(m / 60)} h` : `il y a ${Math.round(m / 1440)} j`; };
  function majReseau(r) {
    const visible = !!(r && Array.isArray(r.appareils));     // sans accréditation : le PC répond « introuvable »
    boutonReseau.hidden = !visible;
    if (!visible) { if (!fr.hidden) fermer(); return; }
    const l = r.appareils, presents = l.filter(a => a.present), inconnus = presents.filter(a => !a.connu);
    // connexion du PC (mesures réelles : temps de réponse d'Internet et de la box, coupures du jour)
    const c = r.connexion, z = $("#hb-reseau-cnx");
    if (z) {
      const n = c && (c.coupures_jour || []).length;
      z.textContent = !c || !c.mesure ? "" : c.coupure_en_cours ? `⚠ Internet coupé (${c.coupure_en_cours.cause === "box" ? "la box ne répond pas" : "ligne Internet"})`
        : `Internet ${c.net_ms != null ? Math.round(c.net_ms) + " ms" : "muet"} · box ${c.box_ms != null ? Math.round(c.box_ms) + " ms" : "muette"} · ${n ? n + " coupure" + (n > 1 ? "s" : "") + " aujourd'hui" : "aucune coupure aujourd'hui"}`;
      z.classList.toggle("ko", !!(c && (c.coupure_en_cours || c.net_ok === false)));
    }
    const q = !!r.confirmer && !r.en_cours, v = !!r.verrouille;
    $("#hb-reseau-maison").hidden = !q || v; $("#hb-reseau-scan").hidden = q || v; $("#hb-reseau-effacer").hidden = q || v || !l.length;
    $("#hb-reseau-maison button[data-m=non]").textContent = "Non";
    $("#hb-reseau-n").textContent = presents.length ? `${presents.length} CONNECTÉ${presents.length > 1 ? "S" : ""}` : "";
    $("#hb-reseau-msg").textContent = r.en_cours ? "Analyse en cours…" : inconnus.length ? `${inconnus.length} appareil${inconnus.length > 1 ? "s" : ""} inconnu${inconnus.length > 1 ? "s" : ""} : est-ce à toi ou à un invité ?` : v ? "Analyse fermée : réservée au créateur de HAPPY, elle s'ouvre quand le PC reconnaît son visage." : q ? "" : (r.message || "");
    $("#hb-reseau-liste").innerHTML = l.length ? l.map(a => `<li class="hb-pan${a.present ? "" : " absent"}${a.connu ? "" : " inconnu"}" data-mac="${echapper(a.mac)}">
        <span class="hb-app"><b>${echapper(a.nom)}</b><small>${echapper(a.ip)} · ${a.present ? "connecté" : "vu " + depuis(a.dernier)}</small></span>
        ${a.connu ? (a.moi ? "" : `<button type="button" data-r="nommer">Renommer</button>`)
          : `<button type="button" data-r="moi" class="hb-ok">C'est à moi</button><button type="button" data-r="oublier">Oublier</button>`}</li>`).join("")
      : v ? "" : `<li class="hb-vide">${q ? "Rien d'enregistré." : "Pas encore d'analyse. Touche « Analyser maintenant »."}</li>`;
    const t = $("#hb-btn-reseau small"); if (t) t.textContent = inconnus.length ? `${inconnus.length} inconnu${inconnus.length > 1 ? "s" : ""}` : presents.length ? `${presents.length} appareils` : "";
    const b = $("#hb-btn-reseau"); if (b) b.classList.toggle("alerte", inconnus.length > 0);
  }
  const chargerReseau = async () => majReseau(M() && await M().api("reseau"));
  $("#hb-reseau-scan").onclick = async e => {
    const b = e.currentTarget; b.disabled = true; b.textContent = "Analyse en cours…";
    const r = await M().api("reseau", { action: "scanner" }); b.disabled = false; b.textContent = "Analyser maintenant";
    if (r) majReseau(r); else M().alerte("PC injoignable : réessaie.");
  };
  $("#hb-reseau-maison").addEventListener("click", async e => {
    const b = e.target.closest("button[data-m]"); if (!b) return;
    if (b.dataset.m === "non") return fermer();
    b.disabled = true; $("#hb-reseau-msg").textContent = b.dataset.m === "oui" ? "Analyse en cours…" : "";
    const r = await M().api("reseau", { action: b.dataset.m === "oui" ? "confirmer" : "effacer" }); b.disabled = false;
    if (r) { majReseau(r); if (r.message) M().alerte(r.message); } else M().alerte("PC injoignable : réessaie.");
  });
  $("#hb-reseau-effacer").onclick = async () => {
    if (!confirm("Effacer la liste des appareils de ce réseau ? HAPPY ne le surveillera plus.")) return;
    const r = await M().api("reseau", { action: "effacer" });
    if (r) { majReseau(r); if (r.message) M().alerte(r.message); } else M().alerte("PC injoignable : réessaie.");
  };
  $("#hb-reseau-liste").addEventListener("click", async e => {
    const b = e.target.closest("button[data-r]"); if (!b) return;
    const li = b.closest("li"), mac = li.dataset.mac, nom = li.querySelector("b").textContent;
    let r = null;
    if (b.dataset.r === "oublier") r = await M().api("reseau", { action: "oublier", mac });
    else {
      const n = prompt(b.dataset.r === "moi" ? "Quel est cet appareil ? (ex. « Tablette de Léo ». Laisse vide pour garder le nom.)" : "Nouveau nom :", b.dataset.r === "moi" ? "" : nom);
      if (n === null) return;
      r = await M().api("reseau", { action: "nommer", mac, nom: n.trim() });
    }
    if (r) { majReseau(r); if (r.message) M().alerte(r.message); } else M().alerte("PC injoignable : réessaie.");
  });
  // l'entrée : en haut de la feuille PC
  const boutonReseau = document.createElement("button"); boutonReseau.type = "button"; boutonReseau.id = "hb-btn-reseau"; boutonReseau.className = "hb-pan";
  boutonReseau.innerHTML = `<svg viewBox="0 0 24 24" class="trait" aria-hidden="true"><path d="M2 9a15 15 0 0 1 20 0M5.5 12.5a10 10 0 0 1 13 0M9 16a5 5 0 0 1 6 0"/><circle cx="12" cy="19.5" r="1"/></svg><span>Réseau de la maison</span><small></small>`;
  const grillePc = etat && etat.querySelector(".grille");
  if (grillePc) grillePc.parentNode.insertBefore(boutonReseau, grillePc);
  boutonReseau.hidden = true;
  const voirReseau = async () => { ouvrir(fr); majReseau(M() && await M().api("reseau", { action: "ouvrir" })); };
  boutonReseau.onclick = voirReseau;
  setTimeout(() => { if (M() && M().S && M().S.jeton) chargerReseau(); }, 4000);

  // ---------- la barre du bas (styles Épuré et Jarvis) : les cinq endroits de l'appli, sous le pouce, toujours au même endroit ----------
  {
    const nav = document.createElement("nav"); nav.id = "hb-nav"; nav.setAttribute("aria-label", "Navigation");
    const icone = d => `<svg viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
    nav.innerHTML = [["accueil", "Accueil", '<path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z"/>'], ["chats", "Discussions", '<path d="M4 5h16v11H11l-5 4v-4H4z"/>'], ["modeles", "3D", '<path d="M12 3l8 4.500v9L12 21l-8-4.500v-9zM4 7.500l8 4.500 8-4.500M12 12v9"/>'],
      ["pc", "Mon PC", '<path d="M3 4h18v12H3zM8 20h8M12 16v4"/>'], ["tout", "Tout", '<path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z"/>']].map(([k, n, d]) => `<button type="button" data-nav="${k}">${icone(d)}<span>${n}</span></button>`).join("");
    document.body.appendChild(nav);
    const F = () => window.HAPPY_FONCTIONS, tiroir = $("#panneau-chats");
    nav.addEventListener("click", e => {
      const k = e.target.closest("[data-nav]")?.dataset.nav; if (!k) return;
      if (k !== "chats" && !tiroir.hidden) $("#btn-fermer-liste").click();
      if (k === "accueil") { fermer(); M()?.allerPage("accueil"); accueil.scrollTo({ top: 0, behavior: calme ? "auto" : "smooth" }); }
      if (k === "chats") { fermer(); if (tiroir.hidden) $("#btn-liste").click(); }
      if (k === "pc") ouvrir(etat); if (k === "modeles") F()?.ouvrir("modeles"); if (k === "tout") F()?.tout();
    });
    const situer = () => {
      const f = feuilles.find(x => !x.hidden), ici = f === etat ? "pc" : f?.id === "hf" && f.dataset.ouverte === "modeles" ? "modeles" : f ? "tout" : !tiroir.hidden && tiroir.classList.contains("ouvert") ? "chats" : "accueil";
      nav.querySelectorAll("button").forEach(b => b.dataset.nav === ici ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current"));
    };
    const veille = new MutationObserver(situer); veille.observe(tiroir, { attributes: true, attributeFilter: ["hidden", "class"] });
    addEventListener("happy:fonctions", () => feuilles.forEach(x => veille.observe(x, { attributes: true, attributeFilter: ["hidden", "data-ouverte"] }))); situer();
    // un réglage à portée : la roue remplace le bouton du PC, qui est maintenant en bas
    const roue = document.createElement("button"); roue.type = "button"; roue.id = "hb-roue"; roue.setAttribute("aria-label", "Réglages");
    roue.innerHTML = icone('<path d="M4 7h9M19 7h1M4 17h1M11 17h9"/><circle cx="16" cy="7" r="2.800"/><circle cx="8" cy="17" r="2.800"/>'); roue.onclick = () => ouvrir(reg); barre.appendChild(roue);
    if (epure) {
    const h2 = tiroir.querySelector("h2"); if (h2) h2.textContent = "Discussions"; $("#btn-nouveau2").textContent = "＋ Nouvelle discussion";
    // l'accueil dit bonjour et montre la journée en une seule liste
    const bento = $("#page-accueil .bento"), tete = document.createElement("div"), resume = $('#page-accueil .acc-raccourcis [data-dire^="Résume"]'); direct.after(bento); tete.id = "hb-jour";
    tete.innerHTML = `<b></b><button type="button">Résumer</button>`; bento.prepend(tete); tete.querySelector("button").onclick = () => resume?.click();
    const dater = () => { const t = $("#hb-n-date").textContent, b = tete.querySelector("b"); if (t && b.textContent !== t) b.textContent = t; }; new MutationObserver(dater).observe($("#hb-n-date"), { childList: true, characterData: true, subtree: true }); dater(); $("#saisie").placeholder = "Demande à HAPPY…";
    }
  }

  // ---------- le geste « retour » du téléphone ferme ce qui est ouvert, au lieu de quitter l'appli ----------
  (() => {
    const visible = s => { const e = $(s); return !!e && !e.hidden; };
    const reculer = () => {
      if (visible("#vue-tablette")) $("#vue-tablette button").click(); else if (visible("#vue-scanner")) $("#vue-scanner .sc-fin").click(); else if (visible("#hb-scene")) window.HAPPY_SCENE.fermer(); else if (visible("#rv")) $("#rv-fermer").click(); else if (visible("#conv")) $("#conv-fin").click(); else if (visible("#vue-armure")) $("#btn-armure-fermer").click();
      else if (visible("#hf-3d")) $('#hf-3d [data-t="fermer"]').click(); else if (visible("#hf-lecture")) $('#hf-lecture [data-l="fermer"]').click(); else if (visible("#hf-appli")) $('#hf-appli [data-l="fermer"]').click();
      else if (visible("#hf") && visible("#hf-retour")) $("#hf-retour").click(); else if (feuilles.some(f => !f.hidden)) fermer();
      else if (visible("#panneau-chats")) $("#btn-fermer-liste").click(); else if (visible("#page-chat")) { $("#saisie").blur(); M()?.allerPage("accueil"); }
    };
    const ouvert = () => ["#vue-tablette", "#vue-scanner", "#hb-scene", "#rv", "#conv", "#vue-armure", "#hf-3d", "#hf-lecture", "#hf-appli", "#page-chat"].some(visible) || feuilles.some(f => !f.hidden) || $("#panneau-chats").classList.contains("ouvert");
    let pose = false, attendu = false, t = 0;
    const accorder = () => { clearTimeout(t); t = setTimeout(() => { const o = ouvert(); if (o && !pose) { pose = true; history.pushState({ happy: 1 }, ""); } else if (!o && pose) { pose = false; attendu = true; history.back(); } }, 120); };
    addEventListener("popstate", () => { if (attendu) { attendu = false; accorder(); return; } pose = false; reculer(); accorder(); });
    const suivre = () => { const o = new MutationObserver(accorder); for (const s of ["#rv", "#conv", "#vue-armure", "#hf-3d", "#hf-lecture", "#hf-appli", "#page-chat", "#panneau-chats"]) { const e = $(s); if (e) o.observe(e, { attributes: true, attributeFilter: ["hidden", "class"] }); } feuilles.forEach(f => o.observe(f, { attributes: true, attributeFilter: ["hidden"] })); };
    addEventListener("happy:fonctions", suivre, { once: true }); addEventListener("happy:scene", accorder); addEventListener("happy:tablette", accorder);
  })();

  [fm, fc, fr].forEach(f => animerTete(f, f.querySelector(".hb-feuille-tete")));
  setInterval(majFin, 15000);
  // les pages du PC (m-fonctions.js) réutilisent ces feuilles et ces entrées
  window.HAPPY_HUD = { preparerFeuille, ouvrir, fermer, taches: voirTaches, courses: voirCourses, reseau: voirReseau, reseauVisible: () => !boutonReseau.hidden, minuteur: () => ouvrir(fmin),
    pc: () => { ouvrir(etat); $('#vues-pc [data-vue="controle"]').click(); }, modes: () => { ouvrir(fm); M()?.sonder(); }, reglages: () => ouvrir(reg) };
  const attendre = setInterval(() => { if (M() && M().S && M().S.jeton) { clearInterval(attendre); majTele(); majSalut(); } }, 500);
  majTele(); dessinerAvant();
})();

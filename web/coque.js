// Nouvelle interface de HAPPY : la « coque ».
// Trois états autour d'un seul noyau : Repos (noyau + widgets), Conversation (voix d'abord) et Travail
// (les écrans existants, sous la nouvelle barre). Elle se branche sur app.js par window.HAPPY et
// l'événement « happy:flux » (copie de chaque message du serveur) : aucune logique n'est dupliquée.
// Désactivable : palette Ctrl+K → « Revenir à l'interface classique » (mémorisé dans ce navigateur).

import { monterJournal } from "./journal.js";
import { rendreMarkdown } from "./md.js";
import { economie, planifier } from "./economie.js";
import { ouvrirConstellation } from "./constellation.js";
import { ouvrirReseau, rafraichirReseau } from "./reseau.js";
import { recevoirCamera } from "./camera.js";
import { ouvrirScan, finScan, scanOuvert, configurerVisage, proposerProfil } from "./visage.js";
import { brancherPanneaux } from "./panneaux.js";
import { svgAnneau, apercu } from "./anneau.js";
import { ouvrirBriefing, fermerBriefing, briefingOuvert, peutFermerSurQuestion, sousTitre, preparer, htmlFrise, htmlListe, htmlVide, htmlSuite, brancherRelier, majTemps, LARGEUR_MIN, HAUTEUR_MIN } from "./briefing.js";
import { recevoirFilme } from "./filme.js";
import { brancherCourrier, recevoirCourrier } from "./courrier.js";
import { brancherPoint, recevoirPoint, pointOuvert, quitterPoint, fermer as fermerPoint } from "./point.js";
import { ouvrirScanner } from "./scanner.js";
import { choisirLangue, languesPretes } from "./choix-langue.js";

const H = window.HAPPY;
const CLE = "happy.coque";
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const TAU = Math.PI * 2;
const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
const echapper = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const sansAccent = s => String(s).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
const fmt = s => { s = Math.max(0, Math.round(s)); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, x = s % 60;
  return (h ? h + ":" + String(m).padStart(2, "0") : String(m).padStart(2, "0")) + ":" + String(x).padStart(2, "0"); };

const actif = localStorage.getItem(CLE) !== "off";
const lienClassique = $("#essai-coque");
if (lienClassique) {
  lienClassique.textContent = actif ? "" : "Passer à la nouvelle interface ↗";
  lienClassique.hidden = actif;
  lienClassique.onclick = e => { e.preventDefault(); localStorage.removeItem(CLE); location.reload(); };
}
if (H && actif) { if (H.pret) demarrer(); else document.addEventListener("happy:pret", demarrer, { once: true }); }

function demarrer() {
  /* ================= Structure ================= */
  const racine = document.createElement("div");
  racine.id = "coque";
  racine.innerHTML = `
  <div id="cq-fond"></div>
  <div id="cq-noyau" title="Parler à HAPPY"><canvas></canvas></div>
  <div id="cq-anneau"></div>
  <header id="cq-barre">
    <div class="cq-marque" id="cq-marque">HAPPY</div>
    <nav id="cq-etats" aria-label="Affichage">
      <button data-cq-vers="repos">Repos</button><button data-cq-vers="conversation">Conversation</button><button data-cq-vers="travail">Travail</button><button data-cq-vers="dev" title="Développer en discutant, y compris HAPPY lui-même" translate="no">HAPPY-DEV</button>
    </nav>
    <div class="cq-droite">
      <div id="cq-mode-zone">
        <button id="cq-mode" class="cq-puce" title="Mode de vie : change d'un coup les couleurs, la voix, les alertes et les suggestions de HAPPY"><span id="cq-mode-ic">◉</span><span id="cq-mode-nom">Perso</span><em id="cq-mode-fin"></em></button>
        <div id="cq-modes" hidden></div>
      </div>
      <button id="cq-pal-bouton" class="cq-puce" title="Palette de commandes"><kbd>Ctrl</kbd><kbd>K</kbd></button>
      <button id="cq-eco" class="cq-puce" type="button" hidden>Économie</button>
      <button id="cq-reveil" class="cq-puce" aria-pressed="false"></button>
      <button id="cq-muet" class="cq-puce" title="Couper ou rétablir la voix de HAPPY">Voix</button>
      <button id="cq-act-bouton" class="cq-puce" title="Centre d'activité">Activité <i id="cq-nb"></i></button>
      <time id="cq-heure">--:--</time>
    </div>
  </header>
  <section id="cq-repos" class="cq-vue">
    <div class="cq-salut"><h1 id="cq-salut">Bonjour</h1><p id="cq-phrase">Touche le noyau pour me parler.</p></div>
    <div id="cq-nuit"><time id="cq-n-heure">--:--</time><p id="cq-n-date"></p><p id="cq-n-suite"></p></div>
    <div id="cq-avant" class="cq-cadre"><h3 id="cq-a-titre"></h3><ul id="cq-a-liste"></ul><button class="cq-lien" data-avant="toutes">Toutes mes tâches</button></div>
    <div id="cq-focus"><b id="cq-f-reste" role="timer"></b><h2 id="cq-f-tache"></h2><p id="cq-f-info"></p><div id="cq-f-actions"></div></div>
    <form id="cq-ecrire" autocomplete="off"><input id="cq-e-champ" aria-label="Écrire à HAPPY" placeholder="Écris-moi, je réponds sans un bruit…"><button class="cq-rond" title="Envoyer">➤</button></form>
    <div class="cq-widgets">
      <button class="cq-w cq-cadre" data-w="meteo"><h3>Météo</h3><b id="cq-w-meteo">—</b><p id="cq-w-meteo2">…</p><small id="cq-w-meteo3"></small></button>
      <button class="cq-w cq-cadre" data-w="agenda"><h3>À venir</h3><b id="cq-w-ag">—</b><p id="cq-w-ag2">…</p><small id="cq-w-ag3"></small></button>
      <button class="cq-w cq-cadre" data-w="minuteur"><h3>Minuteur</h3><b id="cq-w-min">--:--</b><p id="cq-w-min2">Aucun en cours</p><small>« mets un minuteur de 10 min »</small></button>
      <button class="cq-w cq-cadre" data-w="pc"><h3>PC</h3><b id="cq-w-pc">—</b><p id="cq-w-pc2">…</p><small id="cq-w-pc3"></small></button>
      <button class="cq-w cq-cadre" data-w="reseau" hidden><h3>Réseau</h3><b id="cq-w-re">—</b><p id="cq-w-re2">…</p><small id="cq-w-re3"></small></button>
      <button class="cq-w cq-cadre" data-w="missions"><h3>En fond</h3><b id="cq-w-mi">0</b><p id="cq-w-mi2">Rien en cours</p><small id="cq-w-mi3"></small></button>
    </div>
    <div class="cq-dock">
      <button class="gros" data-a="parler"><i></i>Parler</button><button data-a="ecrire">Écrire</button><button data-a="memoire" title="Tes souvenirs dans le cerveau de HAPPY, en 3D">Ma mémoire</button><button data-a="travail">Mes écrans</button><button data-a="reglages" title="Paramètres de HAPPY (voix, micro, IA, comptes, sécurité…)">⚙ Paramètres</button>
    </div>
  </section>
  <section id="cq-conversation" class="cq-vue">
    <div class="cq-voix"><span id="cq-voix">En veille</span><em id="cq-voix2"></em></div>
    <div id="cq-fil" aria-live="polite"></div>
    <div id="cq-docs" hidden></div>
    <section id="cq-envoi" aria-label="Envoi sur GitHub" hidden><header><h4></h4><time></time><button type="button" class="cq-lien">Masquer</button></header><small hidden></small><ol></ol><p aria-live="polite"></p><a target="_blank" rel="noopener" hidden>Ouvrir la demande de fusion</a></section>
    <form id="cq-saisie" autocomplete="off">
      <button type="button" id="cq-micro" class="cq-rond" title="Écouter maintenant (Ctrl+Espace)">●</button>
      <button type="button" id="cq-joindre" class="cq-rond" title="Joindre un document : HAPPY le lit et répond ici (ou glisse-le dans la conversation)">📎</button>
      <input type="file" id="cq-fichiers" multiple hidden>
      <input id="cq-champ" placeholder="Écris à HAPPY, ou parle…" spellcheck="false">
      <button type="button" id="cq-stop" class="cq-rond stop" title="Stop (Échap)" hidden>■</button>
      <button type="submit" class="cq-rond" title="Envoyer">➤</button>
    </form>
  </section>
  <div id="cq-palette" hidden>
    <div class="cq-boite" role="dialog" aria-label="Palette de commandes">
      <input id="cq-pal-champ" placeholder="Que veux-tu faire ? Un écran, une action, ou une phrase pour HAPPY…" spellcheck="false">
      <ul id="cq-pal-liste" role="listbox" tabindex="0" aria-label="Commandes"></ul>
      <footer><span><kbd>↑</kbd><kbd>↓</kbd> choisir</span><span><kbd>Entrée</kbd> lancer</span><span><kbd>Échap</kbd> fermer</span></footer>
    </div>
  </div>
  <aside id="cq-centre" hidden>
    <header><h2>Activité</h2><button class="cq-lien" id="cq-centre-fermer">Fermer</button></header>
    <div class="cq-onglets" role="tablist"><button type="button" role="tab" id="cq-t-moment" aria-controls="cq-moment" aria-selected="true">En ce moment</button><button type="button" role="tab" id="cq-t-journal" aria-controls="cq-journal" aria-selected="false">Journal des actions</button></div>
    <div id="cq-journal" role="tabpanel" aria-labelledby="cq-t-journal" hidden></div>
    <div id="cq-moment" role="tabpanel" aria-labelledby="cq-t-moment">
    <h4>En attente de toi</h4><ul class="cq-taches" id="cq-c-attente"></ul>
    <h4>En cours</h4><ul class="cq-taches" id="cq-c-cours"></ul>
    <h4>Récemment</h4><ul class="cq-taches" id="cq-c-histo"></ul>
    </div>
  </aside>`;
  document.body.appendChild(racine);
  document.body.classList.add("cq");
  const fen = $("#fen-ctrl"); if (fen) $(".cq-droite").appendChild(fen);   // plus de chevauchement en plein écran

  brancherPanneaux($("#cq-conversation"));   // ce que HAPPY consulte, en vrai, sur les côtés
  const app = { apercu: "", jour: null, etat: "", voix: "repos", derniere: performance.now(), mcp: null, stats: H.S.stats || {}, histo: [] };

  /* ================= États ================= */
  const devActif = () => document.body.classList.contains("dev-actif");
  /** HAPPY-DEV (dev.html) est chargé au premier passage, puis gardé : la discussion et ce que tu écris restent là. */
  let versDev = "";
  function cadreDev(vers) {
    let f = $("#cq-dev");
    if (vers) versDev = vers;
    if (!f) { f = document.createElement("iframe"); f.id = "cq-dev"; f.title = "HAPPY-DEV"; f.src = "dev.html"; f.onload = () => cadreDev(); document.body.appendChild(f); }
    else if (f.contentWindow.HAPPY_DEV?.coupe) { if (devActif()) f.contentWindow.location.reload(); }      // il était coupé, tu viens de le remettre
    else if (versDev && f.contentWindow.HAPPY_DEV) { f.contentWindow.HAPPY_DEV.aller(versDev); versDev = ""; }
  }
  /** La session du créateur se referme : sa page s'en va, l'écran sans bouton prend sa place. */
  function devFermer() { const f = $("#cq-dev"); if (f && !f.contentWindow.HAPPY_DEV?.coupe) { f.remove(); if (app.etat === "dev") cadreDev(); } }
  function allerA(etat, vers) {
    if (etat === "dev") { $('#cq-etats [data-cq-vers="dev"]').classList.remove("neuf"); cadreDev(vers); }
    if (etat !== "conversation") { fermerBriefing(true); if (pointOuvert()) quitterPoint(); }
    if (app.etat === etat) return;
    const avant = app.etat;
    app.etat = etat; document.body.dataset.cq = etat;
    $$("#cq-etats button").forEach(b => b.classList.toggle("actif", b.dataset.cqVers === etat));
    noyau.onde();
    if (etat === "conversation") { setTimeout(() => $("#cq-champ").focus({ preventScroll: true }), 350); majAnneau(true); }
    if (etat === "travail" && H.S.page === "vocal") H.quitterVocal();
    if (etat === "travail" && (H.S.page === "chat" || H.S.page === "vocal")) H.aller("agenda");
    if (avant === "travail" && etat !== "travail") H.redim && H.redim();
    sessionStorage.setItem("happy.coque.etat", etat);
    activite();
  }
  const activite = () => { app.derniere = performance.now(); };
  brancherPoint({ api: H.api, envoyer: H.envoyer, occupe: () => H.S.traitement, conteneur: $("#cq-conversation"), avant: () => { fermerBriefing(true); allerA("conversation"); },
    niveau: () => app.voix === "reponse" || H.S.traitement ? Math.min(1, (H.S.niveau || 0) * 1.4) : 0 });
  H.coque = { allerA, devActif, devPret: () => cadreDev(), devFermer, etat: () => app.etat };      // pour les captures de GitHub Manager (HAPPY se photographie)

  /* ================= Anneau du jour autour du noyau (Conversation, au repos) ================= */
  let anneauLu = 0;
  async function majAnneau(relire) {
    if (relire || Date.now() - anneauLu > 5 * 60000) {           // la journée : relue toutes les 5 min au plus
      anneauLu = Date.now();
      try { const r = await H.api("emploi", { action: "regler", cle: "apercu" }); app.jour = r && r.jour && r.lien ? r.jour : null; }
      catch { app.jour = null; }
    }
    const zone = $("#cq-anneau"), premier = !zone.firstChild;
    zone.innerHTML = svgAnneau(app.jour);
    zone.classList.toggle("dessin", premier);
    app.apercu = apercu(app.jour);
    majVoix();
  }
  setInterval(() => { if (app.etat === "conversation") majAnneau(false); }, 60000);

  const VOIX = { repos: ["Au repos", ""], ecoute: ["Je t'écoute", "Parle normalement, je coupe quand tu t'arrêtes."],
    reflexion: ["Je réfléchis", "Échap pour m'arrêter."], reponse: ["Je réponds", "Échap pour me couper."] };
  // un geste vient d'agir (son nom, sous le noyau, une seconde et demie) ; le lien avec HAPPY est coupé (noyau éteint)
  let geste = "", finGeste = 0, coupe = false;
  document.addEventListener("happy:flux", ({ detail: m }) => {
    if (m.type !== "geste_fait") return;
    geste = m.libelle; noyau.onde(); impulsion(); majVoix();
    clearTimeout(finGeste); finGeste = setTimeout(() => { geste = ""; majVoix(); }, 1500);
  });
  document.addEventListener("happy:lien", ({ detail }) => { if (coupe !== detail.coupe) { coupe = detail.coupe; majVoix(); } });
  function impulsion() {                                 // l'anneau qui part du noyau, même quand c'est HAPPY CORE qui dessine
    const o = document.createElement("i"); o.className = "cq-impulsion"; $("#cq-noyau").appendChild(o);
    setTimeout(() => o.remove(), 900);
  }
  // elle ne propose de dire « Happy » que si le mot est vraiment écouté
  const INVITES = ["Dis « HAPPY » ou touche le noyau pour me parler.", "Touche le noyau pour me parler."], invite = () => INVITES[H.S.veille && !H.S.micro ? 0 : 1]; let invitee = "";
  function majVoix() {
    if (HappyModes.etat?.actuel === "perso" && invite() !== invitee) $("#cq-phrase").textContent = invitee = invite();
    const e = doc.enCours ? (doc.recu ? "parle" : "reflexion") : H.etatEffectif ? H.etatEffectif() : H.S.etat;
    const v = e === "ecoute" ? "ecoute" : e === "reflexion" ? "reflexion" : e === "parle" ? "reponse" : "repos";
    if (v !== app.voix) { app.voix = v; noyau.onde(); }
    document.body.dataset.cqvoix = v;
    publierCore(v);
    const t = VOIX[v];
    if (geste) { $("#cq-voix").textContent = geste; $("#cq-voix2").textContent = "Geste reconnu"; }
    else if (coupe) { $("#cq-voix").textContent = "Reconnexion…"; $("#cq-voix2").textContent = "HAPPY ne répond plus, j'essaie de le rejoindre."; }
    else $("#cq-voix").textContent = v === "repos" && H.S.micro ? "Micro coupé" : v === "repos" && H.S.veille ? `Dis « ${H.S.motReveil || "Happy"} »` : t[0];
    if (!geste && !coupe) $("#cq-voix2").textContent = v === "repos" ? app.apercu : t[1];
    $("#cq-stop").hidden = !(H.S.traitement || doc.enCours || v === "reponse");
    $("#cq-micro").classList.toggle("on", v === "ecoute");
    const nom = H.S.motReveil || "Happy", attend = !!H.S.veille && !H.S.micro, b = $("#cq-reveil");      // le mot de réveil : écouté, ou non
    b.classList.toggle("actif", attend); b.setAttribute("aria-pressed", attend); b.textContent = attend ? `« ${nom} » écouté` : `« ${nom} » coupé`; b.title = attend ? "Ne plus écouter le mot de réveil" : "Écouter le mot de réveil, maintenant et à chaque ouverture";
    $("#cq-muet").classList.toggle("on", !!H.S.muet);
    $("#cq-muet").textContent = H.S.muet ? "Voix coupée" : "Voix";
  }

  /* ================= Audio : vrai niveau du micro envoyé par HAPPY ================= */
  const audio = { spectre: new Float32Array(48), niveau: 0 };
  function majAudio(t) {
    const n = audio.spectre.length, v = app.voix;
    let cible;
    if (H.S.niveau != null && (v === "ecoute" || v === "reponse")) cible = Math.min(1, H.S.niveau * 1.4);
    else if (v === "reponse") { const s = Math.max(0, Math.sin(t / 95) * .6 + Math.sin(t / 37) * .4); cible = .25 + s * .6 * (Math.sin(t / 410) > -.6 ? 1 : .15); }
    else if (v === "ecoute") cible = .06 + Math.random() * .04;
    else if (v === "reflexion") cible = .18 + Math.sin(t / 160) * .08;
    else cible = 0;
    audio.niveau += (cible - audio.niveau) * .22;
    for (let i = 0; i < n; i++) {
      const forme = Math.exp(-Math.pow((i / n - .28) * 3.2, 2));
      const x = audio.niveau * forme * (.55 + Math.random() * .6);
      audio.spectre[i] += (x - audio.spectre[i]) * .35;
    }
  }

  /* ================= Noyau (Canvas 2D, couleurs du thème) ================= */
  const noyau = (() => {
    const cv = $("#cq-noyau canvas"), ctx = cv.getContext("2d");
    let L = 0, ondes = [], rot = 0, rot2 = 0, dernier = performance.now(), coul = null;
    const particules = Array.from({ length: 46 }, () => ({ a: Math.random() * TAU, r: .5 + Math.random() * .32, v: (.08 + Math.random() * .25) * (Math.random() < .5 ? -1 : 1), t: .6 + Math.random() * 1.6 }));
    const hex = h => { h = String(h).trim().replace("#", ""); if (h.length === 3) h = h.replace(/./g, "$&$&"); const n = parseInt(h, 16); return isNaN(n) ? [90, 216, 255] : [n >> 16 & 255, n >> 8 & 255, n & 255]; };
    let teintes = {}, OR = [255, 170, 56];            // le cœur : doré en Perso, à la couleur du mode ailleurs
    function lireTheme() {
      const cs = getComputedStyle(document.documentElement), v = n => hex(cs.getPropertyValue(n));
      teintes = { repos: v("--accent"), ecoute: v("--soft"), reflexion: v("--gold"), reponse: v("--amber"), or: v("--gold") };
      if (!coul) coul = teintes.repos.slice();
      const duMode = HappyModes.coeur(); OR = duMode ? hex(duMode) : [255, 170, 56];
      if (duMode && document.documentElement.dataset.mode === "clair") OR = OR.map((x, i) => x + (teintes.or[i] - x) * .3);      // plus dense sur un fond clair
    }
    lireTheme(); new MutationObserver(lireTheme).observe(document.documentElement, { attributes: true });        // thème, clair ou sombre, contraste : tout de suite
    const rgba = (k, a) => `rgba(${k[0] | 0},${k[1] | 0},${k[2] | 0},${a})`;
    function taille() {
      const d = Math.min(devicePixelRatio || 1, economie.actif ? 1 : 2), w = Math.round(cv.clientWidth * d);
      if (w && w !== L) { L = w; cv.width = cv.height = w; }
    }
    function dessiner(t) {
      taille(); if (L < 24) return;                    // caché, ou pas encore dessiné par la page
      const dt = Math.min(.05, (t - dernier) / 1000); dernier = t;
      const R = L / 2, n = audio.niveau, v = app.voix, c = coul;
      const cible = teintes[v] || teintes.repos; for (let i = 0; i < 3; i++) c[i] += (cible[i] - c[i]) * .06;
      const vie = HappyModes.etat.actuel, sobre = app.etat === "repos" && (vie === "concentration" || vie === "nuit");    // rien qui attire l'œil
      const vitesse = (v === "reflexion" ? 2.6 : v === "reponse" ? 1.4 : v === "ecoute" ? 1 : .45) * (vie === "silence" || sobre ? .5 : 1);
      rot += dt * .35 * vitesse; rot2 -= dt * .22 * vitesse;
      ctx.clearRect(0, 0, L, L); ctx.save(); ctx.translate(R, R); ctx.globalCompositeOperation = "lighter";
      const halo = ctx.createRadialGradient(0, 0, 0, 0, 0, R * .62);
      halo.addColorStop(0, rgba(OR, .22 + n * .25)); halo.addColorStop(.35, rgba(c, .07 + n * .08)); halo.addColorStop(1, rgba(c, 0));
      ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(0, 0, R * .62, 0, TAU); ctx.fill();
      const rc = R * (.11 + n * .035 + Math.sin(t / 700) * .004), coeur = ctx.createRadialGradient(0, 0, 0, 0, 0, rc * 1.6);
      coeur.addColorStop(0, rgba(OR.map(x => x + (255 - x) * .82), .95)); coeur.addColorStop(.35, rgba(OR, .85)); coeur.addColorStop(1, rgba(OR, 0));
      ctx.fillStyle = coeur; ctx.beginPath(); ctx.arc(0, 0, rc * 1.6, 0, TAU); ctx.fill();
      ctx.lineWidth = Math.max(1, L / 400);
      for (let i = 0; i < 6; i++) { const a = rot * 1.7 + i * TAU / 6, r = R * (.17 + (i % 2) * .025 + n * .02); ctx.strokeStyle = rgba(OR, .55); ctx.beginPath(); ctx.arc(0, 0, r, a, a + .7); ctx.stroke(); }
      // couronne-visualiseur : le spectre de la voix (en miroir)
      const nb = 96, r1 = R * .3; ctx.lineWidth = Math.max(1, L / 260); ctx.lineCap = "round";
      for (let i = 0; i < nb; i++) {
        const k = i % (nb / 2), idx = Math.floor((k < nb / 4 ? k : nb / 2 - k) / (nb / 4) * (audio.spectre.length - 1));
        const s = audio.spectre[idx] || 0, a = i / nb * TAU - Math.PI / 2, h = R * (.012 + s * .2);
        ctx.strokeStyle = rgba(c, .35 + s * .6); ctx.beginPath(); ctx.moveTo(Math.cos(a) * r1, Math.sin(a) * r1); ctx.lineTo(Math.cos(a) * (r1 + h), Math.sin(a) * (r1 + h)); ctx.stroke();
      }
      ctx.lineCap = "butt";
      const r2 = R * .5; ctx.strokeStyle = rgba(c, .35); ctx.lineWidth = Math.max(1, L / 600); ctx.beginPath(); ctx.arc(0, 0, r2, 0, TAU); ctx.stroke();
      if (!sobre) for (let i = 0; i < 120; i++) {
        const a = i / 120 * TAU + rot2 * .3, g = i % 10 === 0 ? .035 : .014; ctx.strokeStyle = rgba(c, i % 10 === 0 ? .7 : .3);
        ctx.beginPath(); ctx.moveTo(Math.cos(a) * r2, Math.sin(a) * r2); ctx.lineTo(Math.cos(a) * (r2 - R * g), Math.sin(a) * (r2 - R * g)); ctx.stroke();
      }
      ctx.lineWidth = Math.max(2, L / 150);
      for (let i = 0; i < 3; i++) { const a = rot + i * TAU / 3; ctx.strokeStyle = rgba(c, .75); ctx.beginPath(); ctx.arc(0, 0, R * .42, a, a + .9 + n * .5); ctx.stroke(); }
      ctx.lineWidth = Math.max(1, L / 320);
      if (!sobre) for (let i = 0; i < 4; i++) { const a = rot2 * 1.3 + i * TAU / 4; ctx.strokeStyle = rgba(OR, v === "reflexion" ? .8 : .4); ctx.beginPath(); ctx.arc(0, 0, R * .58, a, a + .35); ctx.stroke(); }
      ctx.strokeStyle = rgba(c, .16); ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(0, 0, R * .66, 0, TAU); ctx.stroke();
      const reste = vie === "concentration" ? partRestante() : null;
      if (reste !== null) {                            // Concentration : ce qui reste du temps choisi
        ctx.lineWidth = Math.max(3, L / 70); ctx.lineCap = "round";
        ctx.strokeStyle = rgba(c, .16); ctx.beginPath(); ctx.arc(0, 0, R * .84, 0, TAU); ctx.stroke();
        ctx.strokeStyle = rgba(c, .95); ctx.beginPath(); ctx.arc(0, 0, R * .84, -Math.PI / 2, -Math.PI / 2 + TAU * reste); ctx.stroke();
        ctx.lineCap = "butt";
      }
      if (L > 220 && !sobre) {
        ctx.fillStyle = rgba(c, .5); ctx.font = `${Math.round(L / 64)}px Consolas, monospace`; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        for (let i = 0; i < 12; i++) { const a = i / 12 * TAU - Math.PI / 2 + rot2 * .1; ctx.fillText(String(i * 30).padStart(3, "0"), Math.cos(a) * R * .72, Math.sin(a) * R * .72); }
      }
      if (!economie.actif && !sobre) for (const p of particules) {
        p.a += p.v * dt * vitesse; const r = R * (p.r + n * .06);
        ctx.fillStyle = rgba(p.r > .7 ? c : OR, .55); ctx.fillRect(Math.cos(p.a) * r, Math.sin(p.a) * r, p.t * L / 500, p.t * L / 500);
      }
      ondes = ondes.filter(o => t - o < 1200);
      for (const o of ondes) { const k = Math.max(0, t - o) / 1200; ctx.strokeStyle = rgba(c, (1 - k) * .6); ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(0, 0, R * (.2 + k * .5), 0, TAU); ctx.stroke(); }
      ctx.restore();
    }
    // 30 i/s au repos, 60 quand HAPPY écoute, réfléchit ou parle, 15 en économie ou en Travail (petit noyau),
    // rien quand la fenêtre est cachée ou le démarrage affiché
    const mesures = [], debut = performance.now();
    function boucle(t) {
      // caché, pendant le démarrage, ou en Conversation (là, c'est HAPPY CORE qui dessine) : on attend sans rien demander
      if (document.hidden || $("#demarrage")?.offsetParent || (core && app.etat === "conversation")) {
        mesures.length = 0; planifier(boucle, 120, false); return;
      }
      const lent = economie.actif || app.etat === "travail";
      planifier(boucle, lent ? 66 : app.voix === "repos" && !ondes.length ? 33 : 16);
      // mesure de fluidité : seulement après le démarrage (les 10 premières secondes sont toujours chargées) ;
      // moins de 17 images/s sur 90 images, alors qu'on en demande 30 à 60 : le PC rame
      if (lent) mesures.length = 0;
      else if (t - debut > 10000) {
        mesures.push(t); if (mesures.length > 90) mesures.shift();
        if (mesures.length === 90 && (t - mesures[0]) / 89 > 60) {
          mesures.length = 0;
          if (economie.rame()) H.toast("Le PC rame : je passe en mode Économie.", "info");
        }
      }
      majAudio(t); dessiner(t);
    }
    if (calme) setInterval(() => { if (core && app.etat === "conversation") return; majAudio(performance.now()); dessiner(performance.now()); }, 250);
    else requestAnimationFrame(boucle);
    return { onde: () => ondes.push(performance.now()) };
  })();
  /* ================= HAPPY CORE en Conversation : le même noyau que sur le téléphone ================= */
  // Moteur partagé avec l'appli téléphone (web/m/happy-core-*.js) : WebGL, sinon Canvas 2D. Il suit les vrais
  // états de HAPPY (canal « pc », publié par majVoix) et le vrai niveau du micro. Repos et Travail gardent le
  // noyau 2D ci-dessus ; si le moteur manque, Conversation le garde aussi.
  const VERS_CORE = { repos: "repos", ecoute: "ecoute", reflexion: "reflexion", reponse: "parole" };
  const core = (() => {
    const HC = window.HappyCore;
    if (!HC || !HC.creer) return null;
    const cv = document.createElement("canvas"); cv.id = "cq-core"; cv.setAttribute("aria-hidden", "true");
    $("#cq-noyau").appendChild(cv);
    try {
      const c = HC.creer(cv, { canal: "pc", densite: 1600, economie: () => economie.actif, audio: () => typeof H.S.niveau === "number" ? Math.min(1, H.S.niveau * 1.4) : null });
      $("#cq-noyau").classList.add("core");
      return c;
    } catch (e) { console.warn("HAPPY CORE indisponible, noyau 2D gardé", e); cv.remove(); return null; }
  })();
  function publierCore(v) {
    if (!core) return;
    const e = coupe ? "hors" : v === "reflexion" && H.S.traitement ? "traitement" : VERS_CORE[v] || "repos";
    window.HappyCore.publier("pc", e);
  }

  /* ================= Mode Économie (economie.js : le même que dans Réglages › Système) ================= */
  const basculerEco = () => H.toast(economie.basculer() ? "Mode Économie activé." : "Animations complètes.", "info");
  economie.suivre((actif, pourquoi) => {
    $("#cq-eco").hidden = !actif;
    $("#cq-eco").title = `Mode Économie : animations ralenties (${pourquoi}). Clique pour tout réactiver.`;
  });
  $("#cq-eco").onclick = basculerEco;

  /* ================= Conversation ================= */
  const fil = $("#cq-fil");
  let collé = true, sugg = null, demande = false;            // demande : tu as déjà parlé à HAPPY, les idées de commandes ne reviennent plus
  fil.addEventListener("scroll", () => { collé = fil.scrollHeight - fil.scrollTop - fil.clientHeight < 60; });
  const enBas = () => { if (collé) fil.scrollTop = fil.scrollHeight; };
  const file = [];
  function ajouter(role, texte, instant) {
    const d = document.createElement("div");
    d.className = "cq-msg " + (role === "toi" ? "toi" : role === "jarvis" ? "jarvis" : "systeme");
    const p = document.createElement("div"); d.appendChild(p);
    if (sugg) fil.insertBefore(d, sugg); else fil.appendChild(d);
    while (fil.children.length > 200) fil.firstChild.remove();
    if (role === "toi") { collé = true; demande = true; retirerSugg(); }
    if (instant || role !== "jarvis") { p.textContent = texte; if (role === "jarvis") outils(d, texte); }
    else { p.classList.add("cq-curseur"); file.push({ p, d, texte, pos: 0 }); }
    enBas();
    return d;
  }
  setInterval(() => {   // effet « tapé » comme l'interface classique
    const it = file[0]; if (!it) return;
    it.pos = Math.min(it.pos + 3, it.texte.length); it.p.textContent = it.texte.slice(0, it.pos); enBas();
    if (it.pos >= it.texte.length) { it.p.classList.remove("cq-curseur"); outils(it.d, it.texte); file.shift(); }
  }, 14);
  function outils(d, texte) {
    const o = document.createElement("div"); o.className = "cq-outils";
    o.innerHTML = `<button data-o="copier">Copier</button>`;
    o.onclick = e => {
      const b = e.target.dataset.o;
      if (b === "copier") { navigator.clipboard?.writeText(texte); H.toast("Copié.", "info"); }
    };
    d.appendChild(o);
  }
  function retirerSugg() { if (sugg) { sugg.remove(); sugg = null; } }
  function suggestions(liste) {
    retirerSugg(); if (!liste || !liste.length) return;
    sugg = document.createElement("div"); sugg.className = "cq-sugg";
    liste.forEach(t => { const b = document.createElement("button"); b.textContent = t; b.onclick = () => H.envoyer(t); sugg.appendChild(b); });
    fil.appendChild(sugg); enBas();
  }
  const idees = () => suggestions(HappyModes.etat.suggestions || H.S.suggestions);
  // reprend les derniers échanges de la session
  (H.messagesInitiaux || []).slice(-12).forEach(m => { if (m && m.texte) ajouter(m.role, m.texte, true); });
  if (!fil.children.length) { ajouter("systeme", "Les échanges avec HAPPY s'affichent ici, à l'oral comme à l'écrit.", true); idees(); }

  $("#cq-saisie").addEventListener("submit", async e => {
    e.preventDefault(); const v = $("#cq-champ").value.trim();
    if (!doc.actif) { if (!v) return; $("#cq-champ").value = ""; H.envoyer(v); return; }
    if (doc.enCours) return;
    if (!v && !doc.pieces.length) return;
    $("#cq-champ").value = "";
    ajouter("toi", v || "(lis le document joint)", true);
    doc.local = true;
    const r = await H.api("chat/envoyer", { message: v });
    if (!r || r.ok === false) { doc.local = false; H.toast((r && r.erreur) || "Envoi impossible.", "alerte"); }
  });

  /* ---- Documents : HAPPY lit les fichiers joints et répond dans la même conversation ---- */
  const doc = { actif: false, pieces: [], docs: [], enCours: false, recu: false, local: false, bulle: null };
  const lireBase64 = f => new Promise((ok, ko) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1] || ""); r.onerror = ko; r.readAsDataURL(f); });
  async function joindre(f) {
    if (f.size > 25_000_000) { H.toast(`« ${f.name} » dépasse 25 Mo.`, "alerte"); return; }
    H.toast(`Lecture de « ${f.name} »…`, "info");
    const r = await H.api("chat/piece", { nom: f.name, donnees: await lireBase64(f) });
    if (!r || !r.ok) { H.toast((r && r.erreur) || "Fichier non joint.", "alerte"); return; }
    doc.actif = true; doc.pieces = r.pieces || [];
    const p = doc.pieces.find(x => x.nom === f.name); if (p && p.avertissement) H.toast(`« ${f.name} » : ${p.avertissement}.`, "alerte");
    if (app.etat !== "conversation") allerA("conversation");
    majDocs(); $("#cq-champ").focus();
  }
  async function rechargerDocs() {
    const e = await H.api("chat/etat"); if (!e) return;
    doc.pieces = e.pieces || []; doc.docs = e.documents || []; majDocs();
  }
  function majDocs() {
    const z = $("#cq-docs");
    z.hidden = !doc.actif;
    if (!doc.actif) { z.innerHTML = ""; $("#cq-champ").placeholder = "Écris à HAPPY, ou parle…"; return; }
    const puce = (x, genre) => `<span class="cq-doc">📄 ${echapper(x.nom)}<button data-genre="${genre}" data-id="${echapper(x.id)}" title="Retirer">✕</button></span>`;
    z.innerHTML = `<em>Questions sur :</em>` + [...doc.docs.map(x => puce(x, "document")), ...doc.pieces.map(x => puce(x, "piece"))].join("")
      + `<button class="cq-doc-fin" title="Revenir aux demandes normales (minuteurs, applis, MCP…)">Terminer</button>`;
    $("#cq-champ").placeholder = "Pose ta question sur le document…";
  }
  $("#cq-docs").addEventListener("click", async e => {
    const b = e.target.closest("button"); if (!b || doc.enCours) return;
    if (b.classList.contains("cq-doc-fin")) { doc.actif = false; majDocs(); return; }
    await H.api(b.dataset.genre === "piece" ? "chat/piece/retirer" : "chat/document/retirer", { id: b.dataset.id });
    await rechargerDocs();
    if (!doc.pieces.length && !doc.docs.length) { doc.actif = false; majDocs(); }
  });
  $("#cq-joindre").onclick = () => $("#cq-fichiers").click();
  $("#cq-fichiers").onchange = async e => { for (const f of e.target.files) await joindre(f); e.target.value = ""; };
  const zoneDepot = $("#cq-conversation");
  zoneDepot.addEventListener("dragover", e => { if (e.dataTransfer && [...e.dataTransfer.types].includes("Files")) { e.preventDefault(); zoneDepot.classList.add("depot"); } });
  zoneDepot.addEventListener("dragleave", e => { if (e.target === zoneDepot) zoneDepot.classList.remove("depot"); });
  zoneDepot.addEventListener("drop", async e => { e.preventDefault(); zoneDepot.classList.remove("depot"); for (const f of e.dataTransfer.files) await joindre(f); });
  function evenementDoc(m) {   // réponses du moteur de lecture de documents (événements « ia », k = chat)
    if (m.k !== "chat" || !doc.local) return;
    if (m.phase === "debut") {
      doc.enCours = true; doc.recu = false;
      doc.bulle = ajouter("jarvis", "", true); doc.bulle.firstChild.className = "md cq-curseur";
    } else if (m.phase === "morceau") {
      doc.recu = true; if (doc.bulle) { doc.bulle.firstChild.innerHTML = rendreMarkdown(m.texte || ""); enBas(); }
    } else if (m.phase === "fin") {
      if (!doc.bulle) doc.bulle = ajouter("jarvis", "", true);
      doc.bulle.firstChild.className = "md"; doc.bulle.firstChild.innerHTML = rendreMarkdown(m.texte || "");
      doc.bulle.querySelector(".cq-outils")?.remove(); outils(doc.bulle, m.texte || "");
      doc.enCours = false; doc.local = false; doc.bulle = null; enBas(); rechargerDocs();
    }
    majVoix();
  }
  $("#cq-micro").onclick = () => H.api("ecouter", {});
  $("#cq-stop").onclick = () => doc.enCours ? H.api("ia/arreter", { k: "chat" }) : H.arreter();
  $("#cq-reveil").onclick = async () => { const actif = !!H.S.micro || !H.S.veille; if (H.S.micro) await H.api("micro", { actif: false }); H.api("veille", { actif }); };
  $("#cq-muet").onclick = () => $("#b-muet")?.click();

  /* ---- Cartes vivantes ---- */
  function el(html) { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstChild; }
  let carteMcp = null;
  function majAttenteMcp(a) {
    app.mcp = a && a.outil ? a : null;
    if (!app.mcp) { if (carteMcp && !carteMcp.classList.contains("fait")) { carteMcp.classList.add("fait"); carteMcp.querySelector(".cq-actions")?.remove(); carteMcp.querySelector("h4 span:last-child").textContent = "traité"; } carteMcp = null; majCentre(); return; }
    if (carteMcp) carteMcp.remove();
    const args = JSON.stringify(a.arguments || {});
    carteMcp = el(`<div class="cq-carte cq-cadre confirmer"><h4><span>Autorisation demandée</span><span>MCP · ${echapper(a.serveur || "")}</span></h4>
      <div>Utiliser l'outil <code>${echapper(a.outil)}</code>${args !== "{}" ? ` avec <code>${echapper(args.slice(0, 240))}</code>` : ""}</div>
      <div class="garde">À l'oral, seul un « oui » dit avec ta voix est accepté.</div>
      <div class="cq-actions"><button class="primaire" data-a="confirmer">Oui, cette fois</button><button data-a="toujours">Oui, toujours</button><button class="danger" data-a="annuler">Non</button></div></div>`);
    carteMcp.querySelector(".cq-actions").onclick = async e => {
      const action = e.target.dataset.a; if (!action) return;
      const c = carteMcp; c.classList.add("fait"); c.querySelector(".cq-actions").remove();
      c.querySelector("h4 span:last-child").textContent = action === "annuler" ? "refusé" : action === "toujours" ? "autorisé · toujours" : "autorisé";
      const r = await H.api("mcp", { action }); if (r && r.message) H.toast(r.message, "info");
    };
    fil.appendChild(carteMcp); collé = true; enBas();
    if (app.etat === "repos") allerA("conversation");
    majCentre();
  }
  // Rendez-vous repéré dans la discussion (happy_emploi) : ajouté seulement si tu dis oui
  function carteAgenda(m) {
    if (fil.querySelector(`[data-prop="${CSS.escape(m.id)}"]`)) return;
    const c = el(`<div class="cq-carte cq-cadre agenda" data-prop="${echapper(m.id)}"><h4><span>${m.genre === "tache" ? "Tâche repérée" : "Rendez-vous repéré"}</span><span>proposition</span></h4>
      <div class="grand">${echapper(m.titre)}</div><div>${m.genre === "tache" ? "pour " + echapper(String(m.quand).split(" à ")[0]) : echapper(m.quand)}</div>
      <div class="cq-actions"><button class="primaire" data-a="oui">${m.genre === "tache" ? "Ajouter à mes tâches" : "Ajouter à l'agenda"}</button><button data-a="non">Non merci</button></div></div>`);
    c.querySelector(".cq-actions").onclick = async e => {
      const action = e.target.dataset.a; if (!action) return;
      c.querySelector(".cq-actions").remove(); c.classList.add("fait");
      const r = await H.api("emploi", { action: "regler", cle: action, valeur: m.id });
      c.querySelector("h4 span:last-child").textContent = action === "oui" ? "ajouté" : "ignoré";
      if (r && r.message) { const d = document.createElement("div"); d.className = "garde"; d.textContent = r.message; c.appendChild(d); }
    };
    fil.appendChild(c); collé = true; enBas();
  }
  // Un mail à relire avant l'envoi (happy_courrier, web/courrier.js)
  brancherCourrier({ api: H.api, poser: c => { if (app.etat !== "conversation") allerA("conversation"); $("#cq-conversation").appendChild(c); }, ranger: c => { fil.appendChild(c); collé = true; enBas(); } });
  // Emploi du temps de la journée (happy_emploi, web/briefing.js) : briefing autour du noyau sur grand écran,
  // carte avec frise dans la conversation sinon ; une ligne dans le fil permet de rouvrir le briefing.
  const frises = new Map();
  // emploi du temps relié depuis le briefing (lien iCal ou EcoleDirecte), comme dans Réglages › Connexions
  const relierEmploi = (cle, valeur) => H.api("emploi", { action: "regler", cle, valeur });
  function carteJournee(d) {
    fil.querySelectorAll(`[data-jour="${CSS.escape(d.jour)}"]`).forEach(x => { x.classList.add("fait"); frises.delete(x); });
    if (app.etat !== "conversation") allerA("conversation");
    if (innerWidth >= LARGEUR_MIN && innerHeight >= HAUTEUR_MIN) {
      ouvrirBriefing(d, $("#cq-conversation"), relierEmploi);
      const l = el(`<div class="cq-msg systeme cq-br-lien" data-jour="${echapper(d.jour)}">Emploi du temps · ${echapper(d.date_fr)} <button class="cq-lien">Revoir</button></div>`);
      l.querySelector("button").onclick = () => ouvrirBriefing(d, $("#cq-conversation"), relierEmploi);
      fil.appendChild(l); collé = true; enBas();
      return;
    }
    const P = preparer(d), corps = (P.horaires.length ? htmlFrise(P) + htmlListe(P) : htmlVide(d)) + htmlSuite(d);
    const resume = [d.nb_cours ? `${d.nb_cours} cours` : "", d.nb_agenda ? `${d.nb_agenda} rendez-vous` : ""].filter(Boolean).join(" · ") || "rien de prévu";
    const c = el(`<div class="cq-carte cq-cadre frise" data-jour="${echapper(d.jour)}">
      <h4><span>Emploi du temps · ${echapper(d.nom)}</span><span>${String(d.debut_h).padStart(2, "0")}:00 – ${String(d.fin_h).padStart(2, "0")}:00</span></h4>
      <div class="fr-tete"><div><b>${echapper(d.date_fr)}</b><small>${resume}</small></div><div class="fr-reste"><b>${d.restants}</b><small>restant${d.restants > 1 ? "s" : ""}</small></div></div>
      ${P.entiers.map(e => `<div class="fr-entier ${e.annule ? "annule" : ""}">Toute la journée · ${echapper(e.titre)}</div>`).join("")}${corps}</div>`);
    brancherRelier(c, d, relierEmploi);
    fil.appendChild(c); frises.set(c, P); majCarte(c); collé = true; enBas();
  }
  function majCarte(c) {
    const reste = majTemps(c, frises.get(c)), r = c.querySelector(".fr-reste");
    r.querySelector("b").textContent = reste; r.querySelector("small").textContent = reste > 1 ? "restants" : "restant";
  }
  setInterval(() => { for (const c of frises.keys()) { if (!c.isConnected) frises.delete(c); else majCarte(c); } }, 30000);
  const cartesMinuteurs = new Map();
  function majMinuteursCartes(liste) {
    const vus = new Set();
    for (const m of liste) {
      vus.add(m.id);
      if (!cartesMinuteurs.has(m.id) && m.duree_s - m.reste_s < 20) {   // minuteur qui vient d'être lancé
        const c = el(`<div class="cq-carte cq-cadre"><h4><span>Minuteur · ${echapper(m.libelle || "")}</span><span>en cours</span></h4><div class="grand">--:--</div><div class="barre"><i></i></div></div>`);
        fil.appendChild(c); collé = true; enBas(); cartesMinuteurs.set(m.id, c);
      }
    }
    for (const [id, c] of cartesMinuteurs) if (!vus.has(id)) { c.classList.add("fait"); c.querySelector("h4 span:last-child").textContent = "terminé"; c.querySelector(".grand").textContent = "00:00"; c.querySelector(".barre i").style.width = "0"; cartesMinuteurs.delete(id); }
  }

  /* ================= Repos : widgets sur les vraies données ================= */
  const minuteurs = { liste: [], t: 0 };
  /* L'envoi sur GitHub, du début à la fin : une barre par étape, au-dessus du champ de saisie. */
  const NOMS_ENVOI = { preparation: "Préparation", outils: "Outils de test", tests: "Tests", verification: "Second essai", correction: "Correction", accord: "Ton « oui »", envoi: "Envoi", github: "Tests GitHub" };
  const AIDE_ENVOI = { preparation: "Je compare avec GitHub et je refais les photos.", outils: "Je prépare les outils de test.", tests: "Je lance les tests de GitHub sur une copie.",
    verification: "Je relance un par un les tests qui ont échoué.", correction: "Je corrige l'erreur trouvée.", accord: "Tout est prêt : réponds « oui » pour publier.", envoi: "J'envoie sur GitHub et je vérifie chaque fichier.",
    github: "GitHub refait les tests. Je fusionne s'ils réussissent tous." };
  const envoiActif = () => app.stats.envoi && app.stats.envoi.etat === "en_cours";
  const partEnvoi = e => e.etape === "tests" && e.total ? e.fait / e.total : null;       // null : durée inconnue
  function texteEnvoi(e) {
    if (e.etat === "fini") return e.detail || "Envoyé : il reste à fusionner sur GitHub.";
    if (e.detail) return e.detail;
    if (e.etape === "tests" && e.total) {
      const n = `${e.fait} tests sur ${e.total}`;
      return e.reste_s >= 60 ? `${n} · encore ${Math.round(e.reste_s / 60)} min environ` : n;
    }
    return AIDE_ENVOI[e.etape] || "";
  }
  let envoiFerme = 0;
  function majEnvoi() {
    const e = app.stats.envoi, zone = $("#cq-envoi"), cache = !e || e.id === envoiFerme;
    economie.essais(envoiActif() && ["tests", "verification", "correction"].includes(e.etape));      // le processeur pour les tests, pas pour les animations
    if (zone.hidden !== cache) { zone.hidden = cache; if (!cache) enBas(); }
    if (cache) return;
    zone.dataset.etat = e.etat === "en_cours" && e.etape === "accord" ? "accord" : e.etat;
    const ici = e.etapes.findIndex(x => x.cle === e.etape), cles = e.etapes.map(x => x.cle).join();
    const ol = zone.querySelector("ol");
    if (ol.dataset.cles !== cles) { ol.dataset.cles = cles; ol.innerHTML = e.etapes.map(x => `<li><i><b></b></i><span>${NOMS_ENVOI[x.cle]}</span></li>`).join(""); }
    // après une correction, les tests repartent : les étapes d'après ne comptent plus comme faites
    [...ol.children].forEach((li, n) => {
      const x = e.etapes[n], fini = e.etat === "fini" || n < ici || (["verification", "correction"].includes(x.cle) && x.vue && n !== ici);
      li.className = e.etat === "echec" && n === ici ? "rate" : fini ? (x.vue ? "fait" : "fait passe") : n === ici ? "ici" : "";
      const part = n === ici && e.etat === "en_cours" ? partEnvoi(e) : null;
      li.classList.toggle("indet", li.classList.contains("ici") && part === null && x.cle !== "accord");
      li.querySelector("b").style.width = part === null ? "" : Math.max(3, part * 100) + "%";
      if (n === ici) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
    });
    zone.querySelector("h4").textContent = `Envoi de ${e.nom} sur GitHub`;
    zone.querySelector("time").textContent = fmt(e.duree_s);
    const l = zone.querySelector("small"); l.hidden = !e.tests; if (l.textContent !== (e.tests || "")) l.title = l.textContent = e.tests || "";
    const p = zone.querySelector("p"), t = texteEnvoi(e); if (p.textContent !== t) p.textContent = t;
    const a = zone.querySelector("a"); a.hidden = !e.lien; if (e.lien) a.href = e.lien;
    zone.querySelector("button").hidden = e.etat === "en_cours";
  }
  function majWidgets() {
    const s = app.stats;
    // minuteurs (décompte local, resynchronisé à chaque « stats »)
    const ecoule = (Date.now() - minuteurs.t) / 1000;
    const liste = minuteurs.liste.map(m => ({ ...m, reste: Math.max(0, m.reste_s - ecoule) }));
    const w = $('.cq-w[data-w="minuteur"]');
    if (liste.length) { w.classList.add("chaud"); $("#cq-w-min").textContent = fmt(liste[0].reste); $("#cq-w-min2").textContent = liste[0].libelle || "Minuteur"; }
    else { w.classList.remove("chaud"); $("#cq-w-min").textContent = "--:--"; $("#cq-w-min2").textContent = "Aucun en cours"; }
    for (const m of liste) { const c = cartesMinuteurs.get(m.id); if (c) { c.querySelector(".grand").textContent = fmt(m.reste); c.querySelector(".barre i").style.width = (m.duree_s ? m.reste / m.duree_s * 100 : 0) + "%"; } }
    // PC
    if (s.cpu != null) {
      const alerte = s.cpu > 88 || s.ram > 88;
      $("#cq-w-pc").textContent = alerte ? "Chargé" : "Sain";
      $('.cq-w[data-w="pc"]').classList.toggle("chaud", alerte);
      $("#cq-w-pc2").textContent = `CPU ${s.cpu} % · RAM ${s.ram ?? "—"} %`;
      $("#cq-w-pc3").textContent = s.ia ? "Moteur IA en ligne" : "Moteur IA hors ligne";
    }
    // missions
    const tf = (s.taches_fond || []).filter(t => ["file", "en_cours", "attend_oui"].includes(t.etat));
    const mi = [...(envoiActif() ? [{ objectif: `Envoi de ${s.envoi.nom} sur GitHub`, etape: texteEnvoi(s.envoi) }] : []),
                ...tf.map(t => ({ objectif: `${t.titre || t.objectif} · ${t.pct || 0} %`, etape: t.etat === "attend_oui" ? "Attend ton « oui »" : t.etape })),
                ...(s.missions || []).filter(m => m.etat === "en_cours")];
    $("#cq-w-mi").textContent = mi.length;
    $("#cq-w-mi2").textContent = mi[0] ? mi[0].objectif : "Rien en cours";
    $("#cq-w-mi3").textContent = mi[1] ? mi[1].objectif : mi[0] ? (mi[0].etape || "") : "";
    $('.cq-w[data-w="missions"]').classList.toggle("chaud", tf.some(t => t.etat === "attend_oui"));
  }
  $("#cq-envoi button").onclick = () => { envoiFerme = app.stats.envoi ? app.stats.envoi.id : 0; majEnvoi(); };
  setInterval(() => { majWidgets(); if (!$("#cq-centre").hidden) majCentre(); }, 1000);
  async function majMeteo() {
    const m = await H.api("meteo"); if (!m) return;
    $("#cq-w-meteo").textContent = m.temp || "—";
    $("#cq-w-meteo2").textContent = m.cond || "Indisponible";
    $("#cq-w-meteo3").textContent = [m.ville, m.detail].filter(Boolean).join(" · ");
  }
  async function majAgendaWidget(d) {
    d = d || await H.api("agenda"); if (!d || !d.dispo) { $("#cq-w-ag2").textContent = "Agenda non chargé"; return; }
    const prochains = [...(d.agenda || []).filter(e => !e.passe), ...(d.cours || [])].sort((a, b) => String(a.quand).localeCompare(String(b.quand)));
    const taches = (d.taches || []).filter(t => !t.fait);
    $("#cq-w-ag").textContent = prochains.length;
    $("#cq-w-ag2").textContent = prochains[0] ? `${prochains[0].quand_fr} · ${prochains[0].titre}` : "Rien de prévu";
    $("#cq-w-ag3").textContent = prochains[1] ? `${prochains[1].quand_fr} · ${prochains[1].titre}` : taches.length ? `${taches.length} tâche${taches.length > 1 ? "s" : ""} à faire` : "";
    majAvant(d, prochains[0]);
  }
  majMeteo(); setInterval(majMeteo, 30 * 60 * 1000);
  // réseau de la maison : vraie dernière analyse (happy_reseau, toutes les 10 min sur le PC)
  function majReseauWidget(d) {
    reseauVisible = !!(d && d.dispo !== false);           // sans accréditation : rien ne montre que l'analyse existe
    $('.cq-w[data-w="reseau"]').hidden = !reseauVisible;
    if (!reseauVisible) return;
    const presents = (d.appareils || []).filter(a => a.present), inconnus = presents.filter(a => !a.connu);
    $("#cq-w-re").textContent = d.verrouille ? "🔒" : presents.length || "—";
    $("#cq-w-re2").textContent = inconnus.length ? `${inconnus.length} inconnu${inconnus.length > 1 ? "s" : ""} : ${inconnus[0].nom}` : presents.length ? "appareils connectés" : d.verrouille ? "Analyse verrouillée" : d.confirmer ? "À lancer chez toi" : "Pas encore analysé";
    $("#cq-w-re3").textContent = d.verrouille ? "Réservée au créateur" : d.actif === false ? "Surveillance coupée" : "Surveillance active";
    $('.cq-w[data-w="reseau"]').classList.toggle("chaud", inconnus.length > 0);
  }
  const chargerReseauWidget = async () => majReseauWidget(await H.api("reseau"));
  chargerReseauWidget(); setInterval(chargerReseauWidget, 5 * 60 * 1000);
  // Reconnaissance du visage : proposée une fois, comme sur un téléphone neuf (aucun visage configuré sur ce PC)
  H.api("gestes").then(r => { if (r?.acces) recevoirCamera(r.acces, H.api); }).catch(() => { });      // posée avant que l'écran soit prêt
  let visagePermis = false;                                  // réservée au créateur (happy_visage.permise)
  H.api("visage").then(e => { visagePermis = !!e && e.dispo !== false && !e.reservee; });
  setTimeout(async () => {
    const e = await H.api("visage");
    if (!e || e.dispo === false || !e.proposer || document.getElementById("bienvenue")) return;
    const c = document.createElement("div"); c.id = "cq-visage-propose"; c.className = "cq-visage-carte"; c.setAttribute("role", "dialog");
    c.innerHTML = `<b>Reconnaissance du visage</b><p>Je peux te reconnaître à chaque ouverture et passer sur ton profil, comme un téléphone.
      Une empreinte de 128 nombres, pas de photo, gardée sur ce PC.</p><div><button type="button" class="oui">Configurer</button><button type="button" class="non">Plus tard</button></div>`;
    document.body.appendChild(c);
    c.querySelector(".non").onclick = () => { c.remove(); H.api("visage", { action: "regler", cle: "plus_tard" }); };
    c.querySelector(".oui").onclick = () => { c.remove(); configurerVisage(H); };
  }, 6000);
  let reseauVisible = false;
  const reseau = () => { if (reseauVisible) ouvrirReseau(H, { maj: majReseauWidget }); };
  majAgendaWidget();

  function horloge() {
    const d = new Date(), h = d.getHours();
    $("#cq-heure").textContent = d.toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" });
    const nom = H.S.prenom || "";
    $("#cq-salut").textContent = (h < 5 || h >= 18 ? "Bonsoir" : h < 12 ? "Bonjour" : "Bon après-midi") + (nom ? " " + nom : "");
    $("#cq-marque").textContent = (H.S.nom || "HAPPY").toUpperCase();
    $("#cq-n-heure").innerHTML = HappyModes.grandeHeure();
    $("#cq-n-date").textContent = d.toLocaleDateString(HappyLangue.locale(), { weekday: "long", day: "numeric", month: "long" });
  }
  setInterval(horloge, 10000); horloge(); HappyLangue.quand(() => { horloge(); dessinerAvant(); });      // les dates suivent la langue

  /* ================= Modes de vie ================= */
  // L'état du mode et son ambiance (couleurs, caractères, sons, passage animé) sont dans modes.js ; ici, l'écran d'accueil et le sélecteur.
  let mode = HappyModes.etat;
  function majMode(e, avant) {
    mode = e;
    $("#cq-mode-ic").textContent = e.icone || "◉"; $("#cq-mode-nom").textContent = e.nom || "Perso";
    $("#cq-phrase").textContent = e.actuel === "perso" ? invite() : `Mode ${e.nom} · ${e.description}`;
    if (window.HappyCore) window.HappyCore.teinter(HappyModes.coeur());
    if (avant && avant !== e.actuel) {
      noyau.onde(); majAgendaWidget();                                // ses tâches à mettre en avant
      if (!demande) idees();
    }
    majFinMode(); dessinerModes(); dessinerAvant();
  }
  /** Part du temps choisi qui reste (0 à 1), ou null sans limite de temps. */
  const partRestante = () => mode.fin && mode.duree ? Math.max(0, Math.min(1, (mode.fin * 1000 - Date.now()) / 1000 / mode.duree)) : null;

  // Travail : ce qu'il faut faire en premier. Concentration : une seule tâche, et le temps qui reste. Nuit : ce qui t'attend demain.
  const enAvant = { taches: [], max: 0, rang: 0, suite: null };
  function majAvant(d, prochain) {
    const parId = new Map((d.taches || []).map(t => [t.id, t])), a = d.en_avant || { ids: [], max: 0 };
    Object.assign(enAvant, { max: a.max, taches: a.ids.map(i => parId.get(i)).filter(Boolean), suite: prochain || null });
    dessinerAvant();
  }
  const precisions = t => [t.priorite === "haute" ? "priorité haute" : "", t.en_retard ? "en retard" : t.echeance ? H.jourCourt(t.echeance) : ""].filter(Boolean).join(" · ");
  function dessinerAvant() {
    const l = enAvant.taches, montrees = l.slice(0, enAvant.max);
    $("#cq-a-titre").textContent = mode.actuel === "nuit" ? "Pour demain" : "À faire en premier";
    $("#cq-avant").classList.toggle("rien", !montrees.length);
    $("#cq-a-liste").innerHTML = montrees.map(t => `<li${t.en_retard ? ' class="retard"' : ""}><button class="cq-coche" data-avant="fait" data-id="${echapper(t.id)}" title="C'est fait" aria-label="C'est fait"></button><span translate="no">${echapper(t.texte)}</span><small>${echapper(precisions(t))}</small></li>`).join("")
      || `<li class="rien">Rien ne presse : aucune tâche en attente.</li>`;
    $("#cq-n-suite").textContent = enAvant.suite ? `${enAvant.suite.quand_fr} · ${enAvant.suite.titre}` : "Rien de prévu";
    if (mode.actuel !== "concentration") return;
    const t = l[enAvant.rang % (l.length || 1)];
    $("#cq-f-tache").textContent = t ? t.texte : "Une seule chose à la fois"; $("#cq-f-tache").translate = !t;
    $("#cq-f-info").textContent = t ? precisions(t) : "Aucune tâche en attente";
    $("#cq-f-actions").innerHTML = (t ? `<button data-avant="fait" data-id="${echapper(t.id)}">C'est fait</button>` : "")
      + (l.length > 1 ? `<button data-avant="autre">Une autre tâche</button>` : "")
      + (mode.fin ? `<button data-avant="fin">Arrêter</button>` : `<button data-avant="25">25 min</button><button data-avant="50">50 min</button><button data-avant="90">1 h 30</button>`);
    majReste();
  }
  function majReste() { $("#cq-f-reste").textContent = mode.actuel === "concentration" && mode.fin ? fmt(mode.fin - Date.now() / 1000) : ""; }
  $("#cq-repos").addEventListener("click", async e => {
    const b = e.target.closest("[data-avant]"), a = b && b.dataset.avant; if (!a) return;
    if (a === "toutes") { allerA("travail"); H.aller("agenda"); }
    else if (a === "autre") { enAvant.rang++; dessinerAvant(); }
    else if (a === "fin") choisirMode("perso");
    else if (a !== "fait") choisirMode("concentration", +a);
    else {
      b.disabled = true; b.closest("li")?.classList.add("fait");
      const r = await H.api("agenda", { action: "tache_basculer", id: b.dataset.id });
      if (r && r.ok) setTimeout(() => majAgendaWidget(r), 350); else { H.toast((r && r.message) || "Impossible de cocher cette tâche.", "alerte"); dessinerAvant(); }
    }
  });
  $("#cq-ecrire").addEventListener("submit", e => {
    e.preventDefault(); const v = $("#cq-e-champ").value.trim(); if (!v) return;
    $("#cq-e-champ").value = ""; allerA("conversation"); H.envoyer(v);
  });

  function majFinMode() {
    const z = $("#cq-mode-fin");
    if (!mode.fin) { z.textContent = ""; return; }
    const reste = Math.max(0, mode.fin * 1000 - Date.now()) / 60000;
    z.textContent = reste >= 60 ? ` · ${Math.floor(reste / 60)} h ${String(Math.round(reste % 60)).padStart(2, "0")}` : ` · ${Math.ceil(reste)} min`;
  }
  setInterval(majFinMode, 15000);
  function dessinerModes() {
    $("#cq-modes").innerHTML = mode.modes.map(m => `
      <div class="cq-mode-ligne ${m.id === mode.actuel ? "actif" : ""}" data-mode="${m.id}">
        <button data-mode="${m.id}"><b>${m.icone}</b><span><strong>${echapper(m.nom)}</strong><small>${echapper(m.description)}</small></span></button>
        ${m.id === "concentration" ? `<div class="cq-durees"><button data-mode="concentration" data-min="25">25 min</button><button data-mode="concentration" data-min="50">50 min</button><button data-mode="concentration" data-min="90">1 h 30</button></div>` : ""}
      </div>`).join("") + `
      <label class="cq-nuit-auto" title="Pendant tes heures calmes (réglables dans Mémoire › Mes consignes), HAPPY passe en Nuit puis revient le matin au mode d'avant">
        <input type="checkbox" id="cq-nuit-auto" ${mode.nuit_auto ? "checked" : ""}><span><strong>🌙 Nuit automatique</strong><small>${echapper(mode.plage || "23:00 → 07:00")} · retour au mode d'avant le matin</small></span>
      </label>
      <p class="cq-mode-note">Minuteurs, réveils et rappels sonnent dans tous les modes. Le micro reste actif.</p>
      <button class="cq-lien" id="cq-modes-regler">Personnaliser les modes</button>`;
  }
  async function choisirMode(id, minutes = 0) {
    $("#cq-modes").hidden = true;
    const r = await H.api("modes", { mode: id, minutes });
    if (r && r.actuel) { HappyModes.recevoir(r); if (r.message) H.toast(r.message, "info"); }
    else H.toast((r && r.message) || "Changement de mode impossible.", "alerte");
  }
  $("#cq-mode").onclick = e => { e.stopPropagation(); $("#cq-modes").hidden = !$("#cq-modes").hidden; };
  $("#cq-modes").addEventListener("click", e => {
    const b = e.target.closest("button[data-mode]"); if (b) choisirMode(b.dataset.mode, +(b.dataset.min || 0));
    if (e.target.id === "cq-modes-regler") { $("#cq-modes").hidden = true; allerA("travail"); H.reglages("modes", "#rg-modes"); }
  });
  $("#cq-modes").addEventListener("change", async e => {
    if (e.target.id !== "cq-nuit-auto") return;
    const r = await H.api("modes", { action: "nuit_auto", valeur: e.target.checked });
    if (r && r.actuel) { HappyModes.recevoir(r); if (r.message) H.toast(r.message, "info"); }
    else { e.target.checked = !e.target.checked; H.toast((r && r.message) || "Réglage impossible.", "alerte"); }
  });
  document.addEventListener("click", e => { if (!e.target.closest("#cq-mode-zone")) $("#cq-modes").hidden = true; });
  HappyModes.suivre(majMode);
  setInterval(majReste, 1000);

  /* ================= Centre d'activité ================= */
  function noter(texte) {
    const h = new Date().toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" });
    app.histo.unshift({ h, texte }); app.histo.length = Math.min(app.histo.length, 30);
    if (!$("#cq-centre").hidden) majCentre();
  }
  function majCentre() {
    const att = [];
    if (app.mcp) att.push(`<li>Action MCP « ${echapper(app.mcp.outil)} » <em>serveur ${echapper(app.mcp.serveur || "")} · réponds dans la conversation</em></li>`);
    const tfs = app.stats.taches_fond || [];
    for (const t of tfs.filter(x => x.etat === "attend_oui" && x.question))
      att.push(`<li>Tâche ${t.id} · ${echapper(t.titre || t.objectif)}<em>Je peux ${echapper(t.question.libelle)} ?</em><span class="cq-tf-q"><button data-tf="${t.id}" data-oui="1">Oui</button><button data-tf="${t.id}" data-oui="0">Non</button></span></li>`);
    $("#cq-c-attente").innerHTML = att.join("") || `<li class="vide">Rien</li>`;
    const ecoule = (Date.now() - minuteurs.t) / 1000;
    const envoi = envoiActif() ? app.stats.envoi : null, part = envoi && partEnvoi(envoi);
    const cours = [
      ...(envoi ? [`<li>Envoi de ${echapper(envoi.nom)} sur GitHub<em>${echapper(texteEnvoi(envoi))}</em><div class="prog${part === null ? " indet" : ""}"><i style="width:${(part || 0) * 100}%"></i></div></li>`] : []),
      ...minuteurs.liste.map(m => { const r = Math.max(0, m.reste_s - ecoule); return `<li>Minuteur · ${echapper(m.libelle || "")}<small>${fmt(r)}</small><div class="prog"><i style="width:${m.duree_s ? 100 - r / m.duree_s * 100 : 0}%"></i></div></li>`; }),
      ...tfs.filter(t => t.etat === "en_cours" || t.etat === "file").map(t => `<li>Tâche ${t.id} · ${echapper(t.titre || t.objectif)}<em>${echapper(t.etape || "en cours")}</em><small>${t.pct || 0} %</small><div class="prog"><i style="width:${t.pct || 0}%"></i></div></li>`),
      ...(app.stats.missions || []).filter(m => m.etat === "en_cours").map(m => `<li>${echapper(m.objectif)}<em>${echapper(m.etape || "en cours")}</em><div class="prog indet"><i></i></div></li>`),
    ];
    if (H.S.traitement) cours.unshift(`<li>HAPPY travaille sur ta demande<div class="prog indet"><i></i></div></li>`);
    $("#cq-c-cours").innerHTML = cours.join("") || `<li class="vide">Rien en cours</li>`;
    const finies = [...tfs.filter(t => !["file", "en_cours", "attend_oui"].includes(t.etat)).map(t => ({ h: "", texte: `Tâche de fond ${t.etat === "terminee" ? "terminée" : t.etat} : ${t.titre || t.objectif}${t.resume ? " · " + t.resume : ""}` })),
      ...(app.stats.missions || []).filter(m => m.etat !== "en_cours").map(m => ({ h: "", texte: `Mission ${m.etat === "terminee" ? "terminée" : m.etat} : ${m.objectif}` }))];
    $("#cq-c-histo").innerHTML = [...app.histo, ...finies].slice(0, 30).map(x => `<li>${x.h ? `<b>${x.h}</b>` : ""}${echapper(x.texte)}</li>`).join("") || `<li class="vide">Rien pour l'instant</li>`;
    const n = (app.mcp ? 1 : 0) + (envoi ? 1 : 0) + minuteurs.liste.length + (app.stats.missions || []).filter(m => m.etat === "en_cours").length
      + tfs.filter(t => ["file", "en_cours", "attend_oui"].includes(t.etat)).length;
    $("#cq-nb").textContent = n || "";
  }
  $("#cq-c-attente").addEventListener("click", async e => {
    const b = e.target.closest("button[data-tf]"); if (!b) return;
    const r = await H.api("tache_fond/repondre", { id: +b.dataset.tf, oui: b.dataset.oui === "1" });
    if (r && r.message) H.toast(r.message, r.ok ? "info" : "alerte");
  });
  const basculerCentre = ouvrir => { $("#cq-centre").hidden = ouvrir === undefined ? !$("#cq-centre").hidden : !ouvrir; majCentre(); };
  const journal = monterJournal(H, $("#cq-journal"));
  const ongletCentre = nom => {
    for (const x of ["moment", "journal"]) { $("#cq-" + x).hidden = x !== nom; $("#cq-t-" + x).setAttribute("aria-selected", String(x === nom)); }
    if (nom === "journal") journal.charger();
  };
  $("#cq-t-moment").onclick = () => ongletCentre("moment");
  $("#cq-t-journal").onclick = () => ongletCentre("journal");
  const ouvrirJournal = () => { basculerCentre(true); ongletCentre("journal"); };
  document.addEventListener("happy:flux", ({ detail: m }) => {
    if (m.type !== "journal") return;
    if (m.ouvrir) ouvrirJournal(); else if (m.ligne && !$("#cq-journal").hidden) journal.ajouter(m.ligne);
  });
  $("#cq-act-bouton").onclick = () => basculerCentre();
  $("#cq-centre-fermer").onclick = () => basculerCentre(false);

  /* ================= Constellation de la mémoire ================= */
  const constellation = () => ouvrirConstellation(H, { eco: () => economie.actif, allerMemoire: () => { allerA("travail"); H.aller("memoire"); } });
  const teteMemoire = $("#p-memoire .tete");
  if (teteMemoire) {
    const b = document.createElement("button");
    b.className = "cq-vers-ciel"; b.textContent = "✦ Cerveau 3D"; b.title = "Voir tes souvenirs dans le cerveau de HAPPY";
    b.onclick = constellation; teteMemoire.appendChild(b);
  }

  /* ================= Palette Ctrl+K ================= */
  const clic = sel => () => $(sel)?.click();
  function commandes() {
    const nom = b => [...b.childNodes].filter(n => n.nodeType === 3).map(n => n.data).join("").trim() || b.title || b.dataset.page;        // sans l'icône ni la pastille
    const ecrans = $$(".nav button[data-page]").filter(b => b.dataset.page !== "chat" && !b.hidden && !(b.dataset.page === "projets" && devActif())).map(b => ({
      t: nom(b), g: "écran",
      f: () => { allerA("travail"); H.aller(b.dataset.page); },
    }));
    // les vues rangées dans une page restent à un Ctrl+K : Docteur PC, Diagnostic, Console, IA maison, Navigateur Edge
    for (const [p, t] of H.vues.flat()) if (!ecrans.some(e => e.t === t)) ecrans.push({ t, g: "écran", f: () => { allerA("travail"); H.aller(p); } });
    return [
      { t: "Parler à HAPPY (écouter maintenant)", g: "voix", f: () => { allerA("conversation"); H.api("ecouter", {}); } },
      { t: "Repos", g: "affichage", f: () => allerA("repos") },
      { t: "Paramètres de HAPPY (réglages)", g: "affichage", f: () => { allerA("travail"); H.aller("reglages"); } },
      { t: "Conversation", g: "affichage", f: () => allerA("conversation") },
      { t: "Travail (tous mes écrans)", g: "affichage", f: () => allerA("travail") },
      ...ecrans,
      ...(devActif() ? [{ t: "HAPPY-DEV", g: "affichage", f: () => allerA("dev") }, { t: "HAPPY-DEV dans sa propre fenêtre", g: "affichage", f: clic("#nav-dev") }, { t: "Projets", g: "écran", f: () => allerA("dev", "projets") }] : []),
      ...(mode.modes || []).map(m => ({ t: `Mode ${m.nom}`, g: "mode", f: () => choisirMode(m.id) })),
      { t: "Mode Concentration pendant 25 min", g: "mode", f: () => choisirMode("concentration", 25) },
      { t: "Mode Concentration pendant 50 min", g: "mode", f: () => choisirMode("concentration", 50) },
      { t: "Cerveau de la mémoire (mes souvenirs en 3D, constellation)", g: "écran", f: () => constellation() },
      ...(reseauVisible ? [{ t: "Réseau de la maison (appareils connectés au Wi-Fi, inconnus)", g: "écran", f: () => reseau() }] : []),
      ...(visagePermis ? [{ t: "Apprendre mon visage (reconnaissance à l'ouverture de HAPPY)", g: "visage", f: () => H.api("visage", { action: "regler", cle: "apprendre" }) },
      { t: "Qui suis-je ? (scanner mon visage)", g: "visage", f: () => H.api("visage", { action: "regler", cle: "reconnaitre" }) }] : []),
      { t: "Je m'arrête (HAPPY mémorise mes applis et mes fenêtres)", g: "pc", f: () => { allerA("conversation"); H.envoyer("Je m'arrête"); } },
      { t: "On reprend (rouvre mes applis et remet mes fenêtres en place)", g: "pc", f: () => { allerA("conversation"); H.envoyer("On reprend"); } },
      { t: "Scanner du PC en direct (processeur, carte graphique, programmes, démarrage, banc d'essai)", g: "pc", f: () => ouvrirScanner(H) },
      { t: "Boost : priorité au jeu ou à l'appli au premier plan", g: "pc", f: () => H.api("docteur", { action: "regler", cle: "boost", valeur: true }).then(r => r && H.toast && H.toast(r.message, "info")) },
      { t: "Arrêter le Boost (tout revient comme avant)", g: "pc", f: () => H.api("docteur", { action: "regler", cle: "boost", valeur: false }).then(r => r && H.toast && H.toast(r.message, "info")) },
      { t: "Entretien automatique du PC maintenant (pilote automatique)", g: "pc", f: () => H.api("docteur", { action: "regler", cle: "auto_maintenant" }).then(r => r && H.toast && H.toast(r.message, "info")) },
      { t: "Explique l'erreur affichée à l'écran", g: "pc", f: () => { allerA("conversation"); H.envoyer("Explique l'erreur"); } },
      { t: "Surveillances en cours (« préviens-moi quand… »)", g: "pc", f: () => { allerA("conversation"); H.envoyer("Quelles surveillances en cours ?"); } },
      { t: "Journal des actions (ce que HAPPY a fait, refusé ou manqué)", g: "écran", f: () => ouvrirJournal() },
      { t: "Joindre un document", g: "action", f: () => { allerA("conversation"); $("#cq-fichiers").click(); } },
      { t: "Discussions enregistrées (historique, export)", g: "écran", f: () => { allerA("travail"); H.aller("chat"); } },
      { t: "Couper / rétablir la voix de HAPPY", g: "voix", f: clic("#b-muet") },
      { t: "Couper / rétablir le micro", g: "voix", f: clic("#b-micro") },
      { t: "Veille", g: "voix", f: clic("#b-veille") },
      { t: "Arrêter ce que fait HAPPY", g: "action", f: () => H.arreter() },
      { t: "Centre d'activité", g: "affichage", f: () => basculerCentre(true) },
      { t: "Plein écran", g: "affichage", f: clic("#b-plein") },
      { t: "Mode économie (activer / couper)", g: "affichage", f: basculerEco },
      ...languesPretes().map(l => ({ t: `Langue : ${l.nom}`, g: "langue", f: () => choisirLangue(l.code) })),
      { t: "Revenir à l'interface classique", g: "affichage", f: () => { localStorage.setItem(CLE, "off"); location.reload(); } },
    ];
  }
  let liste = [], filtrees = [], sel = 0, mots = [];
  function ouvrirPalette() {
    liste = commandes().map(c => ({ ...c, t: HappyLangue.t(c.t), g: HappyLangue.t(c.g) })); $("#cq-palette").hidden = false; $("#cq-pal-champ").value = ""; filtrer(""); $("#cq-pal-champ").focus(); }
  const fermerPalette = () => { $("#cq-palette").hidden = true; };
  function filtrer(q) { mots = sansAccent(q).split(/\s+/).filter(Boolean); filtrees = liste.filter(c => mots.every(m => sansAccent(c.t + " " + c.g).includes(m))); sel = 0; dessiner(); }
  function dessiner() {
    const q = $("#cq-pal-champ").value.trim();
    $("#cq-pal-liste").innerHTML = filtrees.slice(0, 40).map((c, i) => {
      let t = echapper(c.t);
      for (const m of mots) { const k = sansAccent(c.t).indexOf(m); if (k >= 0) { t = echapper(c.t.slice(0, k)) + "<mark>" + echapper(c.t.slice(k, k + m.length)) + "</mark>" + echapper(c.t.slice(k + m.length)); break; } }
      return `<li class="${i === sel ? "sel" : ""}" data-i="${i}" role="option"><span>${t}</span><small>${c.g}</small></li>`;
    }).join("") + (q ? `<li class="${filtrees.length ? "" : "sel"}" data-i="dire"><span>Demander à HAPPY : « ${echapper(q)} »</span><small>phrase</small></li>` : "");
  }
  function lancer(i) {
    const q = $("#cq-pal-champ").value.trim(); fermerPalette();
    if (i === "dire" || !filtrees[i]) { if (q) { allerA("conversation"); H.envoyer(q); } return; }
    filtrees[i].f();
  }
  $("#cq-pal-champ").addEventListener("input", e => filtrer(e.target.value));
  $("#cq-pal-champ").addEventListener("keydown", e => {
    if (e.key === "ArrowDown") { sel = Math.min(filtrees.length - 1, sel + 1); dessiner(); e.preventDefault(); }
    if (e.key === "ArrowUp") { sel = Math.max(0, sel - 1); dessiner(); e.preventDefault(); }
    if (e.key === "Enter") { e.preventDefault(); lancer(filtrees.length ? sel : "dire"); }
  });
  $("#cq-pal-liste").addEventListener("click", e => { const li = e.target.closest("li[data-i]"); if (li) lancer(li.dataset.i === "dire" ? "dire" : +li.dataset.i); });
  $("#cq-palette").addEventListener("click", e => { if (e.target.id === "cq-palette") fermerPalette(); });
  $("#cq-pal-bouton").onclick = ouvrirPalette;

  /* ================= Flux du serveur ================= */
  document.addEventListener("happy:flux", ({ detail: m }) => {
    if (!m) return;
    if (m.type === "message") {
      const { type, ...msg } = m.message || m;
      ajouter(msg.role, msg.texte || "", msg.role !== "jarvis");
      if (msg.role === "toi" && app.etat === "repos") allerA("conversation");
      if (msg.role === "toi") fermerPoint();
      if (msg.role === "toi" && peutFermerSurQuestion()) fermerBriefing();
      else if (msg.role === "jarvis" && briefingOuvert()) sousTitre(msg.texte);
    } else if (m.type === "suggestions") suggestions(m.liste);
    else if (m.type === "effacer") { fil.innerHTML = ""; sugg = null; frises.clear(); fermerBriefing(); fermerPoint(); }
    else if (m.type === "point") recevoirPoint(m);
    else if (m.type === "courrier") recevoirCourrier(m);
    else if (m.type === "filme") recevoirFilme(m, () => H.api("hologramme", { action: "regler", cle: "filmer_stop" }));
    else if (m.type === "camera_acces") recevoirCamera(m, H.api);
    else if (m.type === "visage") { if (m.nouveau) proposerProfil(H); else if (m.ouvrir && !scanOuvert()) ouvrirScan(H, { titre: m.apprendre ? "J'apprends ton visage" : "Qui est là ?" }); else if (m.fin) { finScan(m.ok, m.message); setTimeout(chargerReseauWidget, 400); } }
    else if (m.type === "reseau") { if (m.ouvrir) reseau(); else { rafraichirReseau(); chargerReseauWidget(); } }
    else if (m.type === "stats") {
      app.stats = m.stats || m; minuteurs.liste = app.stats.minuteurs || []; minuteurs.t = Date.now();
      majMinuteursCartes(minuteurs.liste); majWidgets(); majCentre(); majEnvoi();
    } else if (m.type === "agenda") majAgendaWidget(m.agenda);
    else if (m.type === "ia") evenementDoc(m);
    else if (m.type === "mcp") majAttenteMcp(m.attente);
    else if (m.type === "agenda_propose") carteAgenda(m);
    else if (m.type === "emploi_journee") carteJournee(m);
    else if (m.type === "toast" || m.type === "notification") noter(m.texte);
    else if (m.type === "vocal" || (m.type === "etat" && m.vocal !== undefined)) {
      const v = m.type === "vocal" ? !!m.actif : !!m.vocal;
      if (v && app.etat !== "conversation") allerA("conversation");
    }
    if (m.type === "etat" && m.etat === "ecoute" && app.etat === "repos") allerA("conversation");
    if (["etat", "traitement", "muet", "micro", "veille", "message"].includes(m.type)) majVoix();
    if (m.type === "dev_ouvrir" && devActif()) allerA("dev");
    if (m.type === "dev" && app.etat !== "dev" && (m.etat === "libre" || m.etat === "autorisation")) $('#cq-etats [data-cq-vers="dev"]').classList.add("neuf");   // il a fini, ou il attend ton accord
    activite();
  });
  setInterval(majVoix, 400);   // l'effet « tapé » de HAPPY change l'état sans événement

  /* ================= Navigation ================= */
  $$("[data-cq-vers]").forEach(b => b.addEventListener("click", () => allerA(b.dataset.cqVers)));
  $("#cq-noyau").addEventListener("click", () => {
    if (app.etat === "travail" || app.etat === "dev") return allerA("conversation");
    allerA("conversation"); H.api("ecouter", {});
  });
  $(".cq-dock").addEventListener("click", e => {
    const a = e.target.closest("button")?.dataset.a;
    if (a === "parler") { allerA("conversation"); H.api("ecouter", {}); }
    if (a === "ecrire") allerA("conversation");
    if (a === "travail") allerA("travail");
    if (a === "memoire") constellation();
    if (a === "reglages") { allerA("travail"); H.aller("reglages"); }
  });
  $(".cq-widgets").addEventListener("click", e => {
    const w = e.target.closest(".cq-w")?.dataset.w;
    if (w === "meteo") { allerA("conversation"); H.envoyer("Quel temps fera-t-il aujourd'hui ?"); }
    if (w === "agenda") { allerA("travail"); H.aller("agenda"); }
    if (w === "minuteur") { allerA("conversation"); $("#cq-champ").value = "Mets un minuteur de "; $("#cq-champ").focus(); }
    if (w === "pc") ouvrirScanner(H);
    if (w === "missions") { allerA("travail"); H.aller("equipe"); }
    if (w === "reseau") reseau();
  });
  $("#app").addEventListener("click", e => { if (e.target.closest(".nav button[data-page]") && app.etat !== "travail") allerA("travail"); }, true);

  document.addEventListener("keydown", e => {
    activite();
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); $("#cq-palette").hidden ? ouvrirPalette() : fermerPalette(); return; }
    if (e.key === "Escape") {
      if (!$("#cq-palette").hidden) { fermerPalette(); return; }
      if (pointOuvert()) { quitterPoint(); return; }
      if (briefingOuvert()) { fermerBriefing(); return; }
      if (!$("#cq-modes").hidden) { $("#cq-modes").hidden = true; return; }
      if (!$("#cq-centre").hidden) { basculerCentre(false); return; }
      if (app.etat === "conversation" && !H.S.traitement && app.voix !== "reponse" && !(H.modaleActive && H.modaleActive())) allerA("repos");
      return;
    }
    // Au repos, taper une lettre ouvre directement la conversation.
    const cible = e.target, saisie = cible && (cible.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(cible.tagName));
    if (app.etat === "repos" && !saisie && e.key.length === 1 && !e.ctrlKey && !e.altKey && !e.metaKey && $("#cq-palette").hidden) {
      allerA("conversation"); $("#cq-champ").focus();
    }
  });
  ["pointermove", "pointerdown"].forEach(t => document.addEventListener(t, activite, { passive: true }));
  // Retour au repos après 3 minutes sans rien en conversation
  setInterval(() => { if (app.etat === "conversation" && app.voix === "repos" && !H.S.traitement && !app.mcp && performance.now() - app.derniere > 180000) allerA("repos"); }, 5000);

  minuteurs.liste = app.stats.minuteurs || []; minuteurs.t = Date.now(); majWidgets();
  allerA(sessionStorage.getItem("happy.coque.etat") || "repos");
  majVoix(); majCentre();
}

// H.A.P.P.Y. 10.2 -- claquements de mains, contrôle par gestes et voyant de la webcam.
// Le PC envoie ses mesures (« claquement », « geste », « camera ») ; il ne les envoie en continu que si la carte est à l'écran.
// Ni le son ni l'image n'arrivent ici : un volume, et 21 points pour dessiner la main.
const $ = (s, r = document) => r.querySelector(s);
const api = (...a) => window.HAPPY.api(...a), toast = (...a) => window.HAPPY.toast(...a);
const ouiNon = (b, v) => { b.textContent = v ? "Activé" : "Désactivé"; b.dataset.v = v ? "1" : ""; b.setAttribute("aria-pressed", v ? "true" : "false"); };

// ---- Accueil « Welcome home » et claquements de mains ----
export function majAccueil(r) {
  if (!r || r.dispo === false) return;
  ouiNon($("#ac-claps"), r.claquements); $("#ac-val").textContent = r.detections ? `· ${r.detections} détection(s)` : "";
  if (document.activeElement !== $("#ac-sens")) $("#ac-sens").value = r.sensibilite;
  $("#ac-sens-val").textContent = r.sensibilite < 35 ? "faible" : r.sensibilite > 65 ? "forte" : "normale";
  if (document.activeElement !== $("#ac-mode")) $("#ac-mode").value = r.mode || "accueil";
  const guide = r.guide || {}, vivant = !!(r.claquements || r.essai || guide.etape);
  $("#ac-jauge").hidden = !vivant; Capteurs.claps = vivant;
  $("#ac-oublier").hidden = !r.personnel; $("#ac-calibrer").disabled = !!guide.etape;
  $("#ac-msg").textContent = r.message || (r.claquements ? "" : "Claquements désactivés : la phrase « je suis rentré » marche toujours.");
  const sons = (r.sons || []).slice().reverse();
  $("#ac-sons").textContent = vivant && sons.length ? "Derniers sons entendus : " + sons.map(x => `${x.heure} ${["pas un claquement", "claquement moins franc", "claquement net"][x.niveau]}${x.raison ? ` (${x.raison})` : ""}`).join(" · ") : "";
}
export function initAccueil() {
  const ac = (cle, valeur) => api("accueil", { action: "regler", cle, valeur }).then(majAccueil);
  $("#ac-claps").onclick = () => ac("claquements", !$("#ac-claps").dataset.v);
  $("#ac-sens").onchange = e => ac("sensibilite", parseInt(e.target.value, 10));
  $("#ac-mode-ok").onclick = () => ac("mode", $("#ac-mode").value.trim());
  $("#ac-test").onclick = () => ac("tester", true);
  $("#ac-calibrer").onclick = () => ac("calibrer", true);
  $("#ac-essayer").onclick = () => ac("essayer", true);
  $("#ac-oublier").onclick = () => ac("oublier", true);
}
let silence = 0, muette = false;
function jaugeMuette() {                      // plus de mesures : la jauge retombe au lieu de rester bloquée sur la dernière
  $("#ac-niveau").style.width = "0%"; $("#ac-niveau").classList.remove("fort");
  muette = true;
  if (Capteurs.claps) $("#ac-direct").textContent = "Le micro n'envoie plus de son. Choisis-en un autre dans la liste des micros, ou attends quelques secondes.";
}
function majClaquement(m) {
  clearTimeout(silence); silence = setTimeout(jaugeMuette, 1500);
  if (m.muet) { clearTimeout(silence); jaugeMuette(); return api("accueil").then(majAccueil); }
  if (m.volume !== undefined) {
    $("#ac-niveau").style.width = m.volume + "%"; $("#ac-seuil").style.left = m.seuil + "%";
    $("#ac-niveau").classList.toggle("fort", m.volume >= m.seuil);
    const g = m.guide || {};
    if (muette) { muette = false; $("#ac-direct").textContent = "Claque des mains : la barre doit dépasser le trait."; }
    if (g.etape) $("#ac-direct").textContent = g.etape === "silence" ? "Silence, j'écoute ta pièce…" : `Claque deux fois des mains, trois fois de suite, de là où tu seras : ${g.entendus} sur ${g.voulus}.`;
    if (Capteurs.guide && !g.etape) api("accueil").then(majAccueil);
    Capteurs.guide = !!g.etape;
  } else if (m.son !== undefined) {
    if (!Capteurs.guide) $("#ac-direct").textContent = m.son ? "Claquement entendu." : m.raison ? `Pas un claquement : ${m.raison}.` : "Pas un claquement.";
    if (m.son) allumerMain($("#ac-un").classList.contains("on") ? "#ac-deux" : "#ac-un");
  } else if (m.double) {
    allumerMain("#ac-un"); allumerMain("#ac-deux");
    $("#ac-direct").textContent = m.double === "repos" ? "Deux claquements reconnus, mais l'accueil vient d'avoir lieu." : "Deux claquements reconnus.";
  }
}
function allumerMain(id) {
  const e = $(id); e.classList.add("on"); clearTimeout(e._t); e._t = setTimeout(() => e.classList.remove("on"), 1200);
}

// ---- Contrôle par gestes ----
export function majGestes(r) {
  if (!r || r.dispo === false) return;
  ouiNon($("#ge-actif"), r.actif); Capteurs.gestes = r.actif;
  $("#ge-info").textContent = r.actif ? (r.message ? "· " + r.message : "") + (r.dernier ? ` · dernier : ${r.dernier}` : "") : "";
  $("#ge-apercu").hidden = !r.actif; $("#ge-oublier").hidden = !r.zone_personnelle; $("#ge-calibrer").disabled = !!(r.guide && r.guide.en_cours);
  majVoyant(r.camera);
  const z = $("#ge-liste"), cle = JSON.stringify(r.gestes); if (!r.gestes || z.dataset.cle === cle) return;
  z.dataset.cle = cle; z.innerHTML = "";
  for (const essentiel of [true, false]) {
    const t = document.createElement("h4"); t.textContent = essentiel ? "Les essentiels" : "En plus, si tu veux"; z.appendChild(t);
    for (const g of r.gestes.filter(x => x.essentiel === essentiel)) {
      const l = document.createElement("label"); l.innerHTML = `<input type="checkbox"><i aria-hidden="true"></i><span><b></b><small></small></span>`;
      l.querySelector("i").textContent = g.signe; l.querySelector("b").textContent = g.comment; l.querySelector("small").textContent = g.effet;
      const c = l.querySelector("input"); c.checked = g.actif;
      c.onchange = () => api("gestes", { action: "regler", cle: "choix", valeur: { geste: g.cle, actif: c.checked } }).then(majGestes);
      z.appendChild(l);
    }
  }
}
export function initGestes() {
  const ge = (cle, valeur) => api("gestes", { action: "regler", cle, valeur }).then(r => { majGestes(r); return r; });
  $("#ge-actif").onclick = () => { $("#ge-info").textContent = "· démarrage…"; ge("actif", !$("#ge-actif").dataset.v); };
  $("#ge-calibrer").onclick = () => ge("calibrer", true);
  $("#ge-oublier").onclick = () => ge("oublier", true);
  $("#voyant-couper").onclick = async () => {
    const qui = $("#voyant-camera").dataset.qui.split(",");
    if (qui.includes("visage")) await api("visage", { action: "regler", cle: "annuler" });
    if (qui.includes("gestes")) { await ge("actif", false); toast("Contrôle par gestes désactivé, webcam éteinte.", "info"); }
  };
}
const DOIGTS = [[0, 1, 2, 3, 4], [0, 5, 6, 7, 8], [5, 9, 13, 17], [9, 10, 11, 12], [13, 14, 15, 16], [0, 17, 18, 19, 20]];
const PLACES = { aucune: "Montre ta main à la webcam.", loin: "Trop loin : rapproche ta main.", pres: "Trop près : recule un peu ta main.", dehors: "Mets ta main dans la zone." };
function majGeste(m) {
  const a = $("#anneau-geste"); a.hidden = !m.signe;
  if (m.signe) {
    const [signe, ...mots] = m.signe.split(" ");
    a.querySelector("b").textContent = signe; a.querySelector("span").textContent = mots.join(" ");
    a.querySelector(".fait").style.strokeDashoffset = 119.4 * (1 - m.progres);
  }
  if (!m.apercu) return;
  const t = $("#ge-toile"), c = t.getContext("2d"), L = t.width, H = t.height, z = m.zone, css = getComputedStyle(document.documentElement);
  const bon = m.points.length && !m.place, couleur = css.getPropertyValue(bon ? "--green" : m.points.length ? "--amber" : "--muted").trim() || "#888";
  const X = x => (1 - x) * L, Y = y => y * H;                     // comme dans un miroir
  c.clearRect(0, 0, L, H); c.strokeStyle = c.fillStyle = couleur; c.lineWidth = 2;
  c.setLineDash([7, 5]); c.strokeRect(X(z.x1) + 1, Y(z.y0) + 1, (z.x1 - z.x0) * L - 2, (z.y1 - z.y0) * H - 2); c.setLineDash([]);
  if (m.points.length) {
    c.lineWidth = 4; c.lineCap = c.lineJoin = "round"; c.beginPath();
    for (const d of DOIGTS) d.forEach((n, i) => c[i ? "lineTo" : "moveTo"](X(m.points[n][0]), Y(m.points[n][1])));
    c.stroke();
    for (const [x, y] of m.points) { c.beginPath(); c.arc(X(x), Y(y), 4, 0, 7); c.fill(); }
  }
  const g = m.guide || {};
  const texte = g.en_cours ? `Tiens ta paume ouverte là où tu commanderas HAPPY : ${g.vues} %` : PLACES[m.place] || (m.vu ? `Je vois : ${m.vu}` : "Main vue : fais un geste.");
  if ($("#ge-direct").textContent !== texte) $("#ge-direct").textContent = texte;
  if (Capteurs.zone && !g.en_cours) api("gestes").then(majGestes);
  Capteurs.zone = !!g.en_cours;
}

// ---- Voyant de la webcam ----
function majVoyant(qui) {
  qui = qui || []; const v = $("#voyant-camera"); v.hidden = !qui.length;
  v.dataset.qui = qui.join(",");
  v.title = qui.map(x => ({ gestes: "Contrôle par gestes", visage: "Reconnaissance du visage", hologramme: "Hologramme", securite: "Protection du PC" }[x] || x)).join(", ");
  // l'hologramme coupe la sienne avec ses propres boutons ; la protection du PC, seulement en la désarmant
  $("#voyant-couper").hidden = !qui.includes("gestes") && !qui.includes("visage");
}

const Capteurs = { claps: false, gestes: false, guide: false, zone: false };
const aLEcran = id => { const e = $(id); return !document.hidden && !!e && e.offsetParent !== null && e.checkVisibility(); };
document.addEventListener("happy:flux", e => {
  const m = e.detail;
  if (m.type === "claquement") majClaquement(m);
  else if (m.type === "geste") majGeste(m);
  else if (m.type === "camera") majVoyant(m.qui);
});
setInterval(() => {
  if (Capteurs.claps && aLEcran("#ac-claps")) api("accueil", { action: "regler", cle: "jauge" }).then(majAccueil);
  if (Capteurs.gestes && aLEcran("#ge-actif")) api("gestes", { action: "regler", cle: "apercu" }).then(majGestes);
}, 2000);

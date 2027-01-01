// H.A.P.P.Y. — « Fais-moi un point » : le noyau se transforme selon ce que HAPPY dit (point-scene.js), le panneau du sujet s'allume,
// relié au noyau par un trait, avec son chiffre en grand ; les sous-titres suivent sa voix mot à mot. Un souci : tout passe à l'orange,
// avec des boutons pour décider. Les données et la voix viennent de happy_point.py (événements « point ») ; rien n'est inventé ici.
import { ScenePoint } from "./point-scene.js";

const echapper = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
export const LARGEUR_MIN = 940, HAUTEUR_MIN = 560;            // en dessous, HAPPY fait le point sans la scène
const APRES_S = 15;                                           // sans question : le point s'efface tout seul
let O = null, racine = null, scene = null, sujets = [], minuteries = [], image = 0, effacer = 0;
const $ = s => racine.querySelector(s);

/** options : api, envoyer(phrase), occupe() : HAPPY traite encore ta demande, niveau() 0..1 de la voix, conteneur, avant() pour afficher la conversation */
export function brancherPoint(options) { O = options; }
export const pointOuvert = () => !!racine;

function ouvrir(id, titre) {
  const possible = innerWidth >= LARGEUR_MIN && innerHeight >= HAUTEUR_MIN && !document.hidden;
  if (possible) {
    fermer(true); O.avant();
    racine = document.createElement("section"); racine.id = "cq-point"; racine.setAttribute("aria-label", "Le point");
    racine.innerHTML = `<canvas aria-hidden="true"></canvas><svg class="pt-lien" aria-hidden="true"><path class="halo"/><path/><circle r="3"/></svg>
      <header><span>${echapper(titre || "Le point")}</span><b>${echapper(new Date().toLocaleDateString(window.HappyLangue.locale(), { weekday: "long", day: "numeric", month: "long" }))}</b></header>
      <div class="pt-col g"></div><div class="pt-col d"></div>
      <div class="pt-centre"><div class="pt-etat"></div><div class="pt-grand"><b translate="no"></b><small></small></div><p class="pt-sous"></p><p class="pt-dit" translate="no" aria-live="polite"></p><div class="pt-boutons"></div></div>
      <button class="pt-fermer" title="Fermer le point (Échap)">Fermer ✕</button>`;
    O.conteneur.appendChild(racine);
    try { scene = new ScenePoint($("canvas")); } catch (e) { console.warn("Point : 3D indisponible", e); racine.remove(); racine = null; }
  }
  if (racine) {
    scene.preparer("alerte"); scene.preparer("noyau"); document.body.classList.add("cq-point"); setTimeout(() => racine && document.body.classList.add("cq-point-seul"), 400); $(".pt-fermer").onclick = quitter;
    const suivre = () => { if (!racine) return; scene.niveau = O.niveau(); image = requestAnimationFrame(suivre); }; suivre();
  }
  O.api("point", { action: "regler", cle: racine ? "prete" : "impossible", valeur: id });
}

function panneau(s, n) {
  const p = document.createElement("article"); p.className = "pt-panneau cq-cadre" + (s.souci ? " souci" : ""); p.dataset.n = n; p.style.setProperty("--i", 0);
  p.innerHTML = `<h4><span>${echapper(s.titre)}</span>${s.souci ? `<em>${echapper(s.souci)}</em>` : ""}</h4><div class="pt-chiffre"><b>${echapper(s.chiffre)}</b><small>${echapper([s.unite, s.sous].filter(Boolean).join(" · "))}</small></div>
    <ul>${s.lignes.map(([g, d]) => `<li><span>${echapper(g)}</span><b>${echapper(d)}</b></li>`).join("")}</ul>`;
  return p;
}

// Les infos arrivent une par une : chaque panneau garde sa place, et sa forme se prépare d'avance.
const ORDRE = ["journee", "rappels", "devoirs", "ecole", "taches", "messages", "mails", "github", "meteo", "pc"], GAUCHE = new Set(["journee", "rappels", "devoirs"]);
const DROITE = new Set(["meteo", "pc"]);                      // les autres vont du côté le moins rempli
function montrer(liste) {
  const g = $(".pt-col.g"), d = $(".pt-col.d");
  liste.slice(sujets.length).forEach((s, i) => {
    const p = panneau(s, sujets.length + i), rang = ORDRE.indexOf(s.cle), cote = GAUCHE.has(s.cle) || (!DROITE.has(s.cle) && g.childElementCount <= d.childElementCount) ? g : d;
    p.dataset.rang = rang; cote.insertBefore(p, [...cote.children].find(x => +x.dataset.rang > rang) || null); scene.preparer(s.cle, s.forme);
  });
  sujets = liste; replacer();
}

/** Les mots s'allument quand HAPPY les dit ; les chiffres ressortent. */
function dire(m) {
  minuteries.forEach(clearTimeout); minuteries = [];
  const z = $(".pt-dit");
  z.classList.remove("entre"); void z.offsetWidth; z.classList.add("entre");
  z.replaceChildren(...m.mots.flatMap(([mot]) => { const s = document.createElement("span"); s.textContent = mot; if (/\d/.test(mot)) s.className = "nb"; return [s, document.createTextNode(m.colle)]; }));
  const mots = [...z.querySelectorAll("span")];
  if (calme) mots.forEach(s => s.classList.add("dit")); else mots.forEach((s, i) => minuteries.push(setTimeout(() => s.classList.add("dit"), m.mots[i][1] * 1000 + 40)));
}

function compter(b, texte) {
  b.dataset.vers = texte;                                     // le décompte précédent s'arrête là
  const cible = /^-?\d+$/.test(texte) ? +texte : null; if (cible === null || calme || !cible) { b.textContent = texte; return; }
  const t0 = performance.now(), pas = t => { if (!b.isConnected || b.dataset.vers !== texte) return; const k = Math.min(1, (t - t0) / 650); b.textContent = Math.round(cible * (1 - Math.pow(1 - k, 3))); if (k < 1) requestAnimationFrame(pas); };
  b.textContent = "0"; requestAnimationFrame(pas);
}

/** Un panneau arrivé après a décalé celui dont HAPPY parle : son trait le suit. */
function replacer() { const p = $(".pt-panneau.on"); if (p) relier(p, !racine.classList.contains("souci")); }

function relier(p, socle) {
  const svg = $(".pt-lien"), R = racine.getBoundingClientRect(), r = p.getBoundingClientRect(), t = $("canvas").getBoundingClientRect(), gauche = r.left < R.width / 2;
  const x0 = (gauche ? r.right : r.left) - R.left, y0 = Math.min(r.top + 26, r.bottom - 8) - R.top, [bx, by] = scene.bord(gauche ? -1 : 1, socle), x1 = bx + t.left - R.left, y1 = by + t.top - R.top;
  const coude = x0 + (x1 - x0) * .38, d = `M${x0} ${y0}H${coude}L${coude + (x1 - coude) * .55} ${y1}H${x1}`, traits = svg.querySelectorAll("path"), point = svg.querySelector("circle");
  traits.forEach(t => t.setAttribute("d", d)); point.style.offsetPath = `path("${d}")`; svg.classList.remove("trace"); void svg.getBoundingClientRect(); svg.classList.add("trace");
}

function sujet(m, souci) {
  const s = sujets[m.n]; if (!s) return;
  racine.classList.toggle("souci", souci); racine.classList.add("parle");
  racine.querySelectorAll(".pt-panneau").forEach(p => p.classList.toggle("on", +p.dataset.n === m.n));
  scene.devenir(souci ? "alerte" : s.cle, s.forme, souci);
  const p = $(`.pt-panneau[data-n="${m.n}"]`); p.scrollIntoView({ block: "nearest" }); relier(p, !souci);
  const grand = $(".pt-grand"); grand.classList.remove("entre"); void grand.offsetWidth; grand.classList.add("entre");
  $(".pt-etat").textContent = "";
  if (souci) { grand.querySelector("b").dataset.vers = ""; grand.querySelector("b").textContent = window.HappyLangue.t(s.souci); grand.querySelector("small").textContent = ""; }
  else { compter(grand.querySelector("b"), window.HappyLangue.t(s.chiffre)); grand.querySelector("small").textContent = s.unite; }
  grand.classList.toggle("mots", souci || !/\d/.test(s.chiffre)); $(".pt-sous").textContent = souci ? "" : s.sous; dire(m);
}

function boutons(liste) {
  const z = $(".pt-boutons"); if (!liste.length) return;
  z.innerHTML = liste.map((b, i) => `<button type="button" class="${i ? "" : "primaire"}" data-phrase="${echapper(b.phrase)}">${echapper(b.nom)}</button>`).join("") + `<button type="button" data-phrase="Plus tard">Plus tard</button>`;
  z.onclick = async e => {
    const phrase = e.target.closest("button")?.dataset.phrase; if (!phrase) return;
    z.querySelectorAll("button").forEach(b => b.disabled = true);
    if (O.occupe()) {                                         // HAPPY pose encore la question : il se tait, puis reçoit la réponse
      await O.api("point", { action: "regler", cle: "repondre" });
      for (let i = 0; i < 100 && O.occupe(); i++) await new Promise(r => setTimeout(r, 50));
    }
    O.envoyer(phrase);
  };
}

function calmer(m) {
  racine.classList.remove("parle", "souci"); racine.classList.add("calme"); racine.querySelectorAll(".pt-panneau").forEach(p => p.classList.remove("on"));
  $(".pt-lien").classList.remove("trace"); scene.devenir("noyau"); $(".pt-sous").textContent = ""; $(".pt-grand b").dataset.vers = ""; $(".pt-grand b").textContent = $(".pt-grand small").textContent = ""; dire(m);
}

/** Un événement « point » de HAPPY. */
export function recevoirPoint(m) {
  if (m.acte === "ouvrir") return ouvrir(m.id, m.titre);
  if (!racine) return;
  if (m.acte === "sujets") montrer(m.sujets);
  else if (m.acte === "dire") dire(m);
  else if (m.acte === "sujet") sujet(m, false);
  else if (m.acte === "alerte") { sujet(m, true); boutons(m.boutons || []); }
  else if (m.acte === "calme") calmer(m);
  else if (m.acte === "fermer") fermer();
  else if (m.acte === "fin") { if (!m.fini) fermer(); else { clearTimeout(effacer); effacer = setTimeout(() => fermer(), (m.question ? 180 : APRES_S) * 1000); } }
}

const quitter = () => { fermer(); O.api("point", { action: "regler", cle: "fermer" }); };
export { quitter as quitterPoint };
export function fermer(immediat) {
  if (!racine) return;
  minuteries.forEach(clearTimeout); minuteries = []; clearTimeout(effacer); cancelAnimationFrame(image);
  const r = racine, s = scene; racine = scene = null; sujets = []; document.body.classList.remove("cq-point", "cq-point-seul");
  const fin = () => { s?.fermer(); r.remove(); }; if (immediat || calme) fin(); else { r.classList.add("part"); setTimeout(fin, 450); }
}
export const _scene = () => scene;                            // pour les tests et les images

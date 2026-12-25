// H.A.P.P.Y. — La page Hologramme : la collection de modèles 3D, la recherche sur Internet et la création par HAPPY.
// L'aperçu n'est dessiné que si la page est affichée ; les vignettes viennent de lui et servent aussi au présentoir.
import * as THREE from "./vendor/three.module.min.js";
import { chargerFichier, garderVignette, HOLO, holographier, imageDuSocle, liberer, VIGNETTE } from "./holo-modele.js";
import { planifier } from "./economie.js";

const $ = s => document.querySelector(s), JETON = document.querySelector('meta[name="jarvis-jeton"]').content;
const esc = x => String(x ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
let O = null, modeles = [], trouves = null, vue = "collection", choisi = "", sculpture = false, sketchfab = false, demande = "", recherche = 0;
const regler = (cle, valeur) => O.api("hologramme", { action: "regler", cle, valeur });
const adresse = (chemin, params) => `/api/holo/${chemin}?${new URLSearchParams({ ...params, t: JETON })}`;
const vignette = m => m.type === "happy" ? `modeles/apercus/${m.fichier}.webp` : m.vignette ? adresse("vignette", { nom: m.fichier, v: m.vignette }) : "";
const nombre = n => n.toLocaleString(window.HappyLangue.locale());

// ---------------------------------------------------------------- l'aperçu : un modèle sur son socle
const A = { rendu: null, objet: null, film: null, tourne: -0.5, ici: false, tir: null, generation: 0, t: 0, prevu: false };
function preparer() {
  if (A.rendu) return true;
  try { A.rendu = new THREE.WebGLRenderer({ canvas: $("#hg-toile"), antialias: true, alpha: true }); } catch { return false; }       // pas de carte graphique : la page marche sans aperçu
  A.rendu.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  A.scene = new THREE.Scene(); A.camera = new THREE.PerspectiveCamera(32, 1, 0.05, 20); A.camera.position.set(0, 0.95, 2.75); A.camera.lookAt(0, 0.42, 0);
  A.socle = new THREE.Mesh(new THREE.PlaneGeometry(1.7, 1.7).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: imageDuSocle(), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
  A.pivot = new THREE.Group(); A.scene.add(A.socle, A.pivot); return true;
}
function dessiner() {
  const c = $("#hg-toile"), l = c.clientWidth, h = c.clientHeight; if (!l || !h) return;
  if (A.l !== l || A.h !== h) { A.l = l; A.h = h; A.rendu.setSize(l, h, false); A.camera.aspect = l / h; A.camera.fov = l / h < 0.9 ? 32 * 0.9 / (l / h) : 32; A.camera.updateProjectionMatrix(); }
  A.pivot.rotation.y = A.plat ? 0 : A.tourne; A.socle.rotation.y = HOLO.temps.value * 0.2; A.rendu.render(A.scene, A.camera);
}
function boucle() {
  A.prevu = false; if (!A.ici || document.hidden || !A.rendu) return;
  const maintenant = performance.now(), dt = Math.min(0.1, (maintenant - A.t) / 1000); A.t = maintenant;
  if (!O.eco()) { HOLO.temps.value += dt; if (!A.tir) A.tourne += dt * 0.3; if (A.film) A.film.update(dt); }
  dessiner(); continuer();
}
function continuer() { if (!A.prevu && A.ici && !document.hidden) { A.prevu = true; planifier(boucle, O.eco() && !A.tir ? 400 : 33); } }
function vider() { if (A.objet) { A.pivot.remove(A.objet); liberer(A.objet); A.objet = A.film = null; } }
/** Lit un modèle de la collection, prêt à poser sur le socle : habillé en hologramme, plus grande dimension 1, base à zéro. */
async function lire(m) {
  const { objet, animations } = await chargerFichier(m.fichier, JETON); holographier(objet);
  if (!m.vignette) garderVignette(A.rendu, objet, m.fichier, regler).then(() => charger());
  const g = new THREE.Group(); g.add(objet); g.updateMatrixWorld(true);
  const b = new THREE.Box3().setFromObject(objet, true), t = b.getSize(new THREE.Vector3()), c = b.getCenter(new THREE.Vector3());
  objet.position.sub(new THREE.Vector3(c.x, b.min.y, c.z)); g.scale.setScalar(1 / Math.max(t.x, t.y, t.z, 1e-9)); return { g, objet, animations };
}
async function montrer(m) {
  const n = ++A.generation; if (!preparer()) return;
  if (m.type === "happy") {                                               // dessinés par l'atelier : ici, leur image suffit
    const map = await new THREE.TextureLoader().loadAsync(vignette(m)).catch(() => null); if (n !== A.generation || !map) return; map.colorSpace = THREE.SRGBColorSpace; vider();
    A.objet = new THREE.Mesh(new THREE.PlaneGeometry(VIGNETTE.cote, VIGNETTE.cote).translate(0, VIGNETTE.cote / 2 - VIGNETTE.bas, 0), new THREE.MeshBasicMaterial({ map, transparent: true, toneMapped: false })); A.plat = true;
  } else {
    let r; try { r = await lire(m); } catch { if (n === A.generation) { vider(); $("#hg-detail").textContent = "Ce fichier ne s'ouvre pas."; } return; }
    if (n !== A.generation) { liberer(r.g); return; } vider(); A.objet = r.g; A.plat = false; A.tourne = -0.5;
    if (r.animations.length) { A.film = new THREE.AnimationMixer(r.objet); A.film.clipAction(r.animations[0]).play(); }
  }
  A.pivot.add(A.objet); A.t = performance.now(); continuer();
}

// ---------------------------------------------------------------- la fiche du modèle choisi
const courant = () => modeles.find(m => m.fichier === choisi);
function fiche() {
  const m = courant(); if (!m) return;
  $("#hg-nom").textContent = m.nom;
  $("#hg-detail").innerHTML = m.type === "happy" ? "Livré avec HAPPY" : m.type === "creation" ? `Créé par HAPPY${m.pieces ? ` · ${m.pieces} pièces` : ""}`
    : m.type === "internet" ? `<span translate="no"><a href="${esc(m.lien)}" target="_blank" rel="noopener">${esc(m.auteur)}</a> · ${esc(m.licence)}</span> · ${nombre(m.faces)} triangles` : "Ton fichier";
  $("#hg-plus").innerHTML = (m.modifiable ? '<button class="btn" type="button" data-a="modifier">Modifier</button>' : "") + (/\.glb$/i.test(m.fichier) ? '<button class="btn" type="button" data-a="stl">Imprimer en 3D</button>' : "")
    + (m.type !== "happy" ? '<button class="btn" type="button" data-a="renommer">Renommer</button><button class="btn danger" type="button" data-a="supprimer">Supprimer</button>' : "");
  $("#hg-modifier").hidden = true;
}
function choisir(fichier) { const m = modeles.find(x => x.fichier === fichier); if (!m) return; choisi = fichier; fiche(); rendre(); montrer(m); }

// ---------------------------------------------------------------- la grille
const image = (src, nom) => src ? `<img src="${esc(src)}" alt="" loading="lazy">` : `<span class="hg-vide" aria-hidden="true">◬</span>`;
function rendre() {
  document.querySelectorAll(".hg-onglets [data-vue]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.vue === vue)));
  const z = $("#hg-grille");
  if (vue === "collection") {
    const miens = modeles.filter(m => m.type !== "happy"), happy = modeles.filter(m => m.type === "happy");
    const carte = m => `<button type="button" class="hg-carte${m.fichier === choisi ? " on" : ""}" data-modele="${esc(m.fichier)}">${image(vignette(m))}<b translate="no">${esc(m.nom)}</b></button>`;
    z.innerHTML = (miens.length ? `<div class="hg-cartes">${miens.map(carte).join("")}</div>` : `<p class="sous">Demande un modèle ci-dessus : HAPPY le trouve sur Internet ou le crée.</p>`) + `<h3>Livrés avec HAPPY</h3><div class="hg-cartes">${happy.map(carte).join("")}</div>`;
  } else z.innerHTML = trouves === null ? `<div class="vide">Plus de 260 000 modèles gratuits.<br>Écris ce que tu cherches, en français.</div>` + (sketchfab ? "" : `<div class="vide"><button type="button" class="btn pt" data-sketchfab>Ajouter les modèles récents de Sketchfab</button></div>`) : trouves === "…" ? `<div class="vide">Recherche…</div>`
    : !trouves.length ? `<div class="vide">Rien trouvé pour « ${esc(demande)} ».<br>HAPPY peut le créer : bouton « Créer ».</div>`
      : `<div class="hg-cartes">${trouves.map(m => `<article class="hg-carte photo">${image(m.apercu ? adresse("apercu", { id: m.id }) : "")}<b translate="no">${esc(m.nom)}</b><small translate="no">${esc(m.auteur)} · ${esc(m.licence)}</small>
        <button type="button" class="btn pt" data-installer="${esc(m.id)}" aria-label="Installer ${esc(m.nom)}">Installer</button></article>`).join("")}</div>`;
  z.querySelectorAll("img").forEach(i => i.onerror = () => { i.outerHTML = `<span class="hg-vide" aria-hidden="true">◬</span>`; });
}
function travail(t) {
  const z = $("#hg-travail"); z.hidden = !t; if (!t) return;
  z.querySelector("span").textContent = t.etape + "…"; z.querySelector("b").style.width = Math.max(4, t.pct) + "%";
}
async function charger(fichier) {
  const r = await O.api("holo/collection"); if (!r || !r.modeles) return;
  ({ modeles, sculpture, sketchfab } = r); travail(r.en_cours);
  $("#hg-sk-oublier").hidden = !sketchfab; $("#hg-sketchfab input").hidden = $("#hg-sketchfab input + button").hidden = sketchfab;
  if (fichier || !courant()) choisir(fichier && modeles.some(m => m.fichier === fichier) ? fichier : modeles[0].fichier); else { fiche(); rendre(); }
  completer();
}
/** Les modèles déposés à la main n'ont pas encore de vignette : on les dessine un par un, page ouverte. */
let complete = false;
async function completer() {
  const m = modeles.find(x => x.type !== "happy" && !x.vignette && x.fichier !== choisi && x.ko < 30000 && !completer.vus.has(x.fichier));
  if (!m || complete || !A.ici || !preparer()) return;
  complete = true; completer.vus.add(m.fichier);
  try { const r = await lire(m); setTimeout(() => liberer(r.g), 1500); } catch { }
  complete = false;
}
completer.vus = new Set();

async function lancer(cle, valeur) {
  const r = await regler(cle, valeur);
  if (r && r.message) O.toast(r.message, r.ok ? "info" : "alerte");
  return !!(r && r.ok);
}
async function chercher() {
  demande = $("#hg-champ").value.trim(); if (!demande) { $("#hg-champ").focus(); return; }
  const n = ++recherche; vue = "internet"; trouves = "…"; rendre();
  const r = await O.api("holo/chercher3d?q=" + encodeURIComponent(demande)); if (n !== recherche) return;
  trouves = (r && r.resultats) || []; rendre();
}
async function creer() {
  const quoi = $("#hg-champ").value.trim(); if (!quoi) { $("#hg-champ").focus(); return; }
  let methode = "pieces";
  if (sculpture) methode = await O.modale({ titre: "Comment le créer ?", corps: "Pièce par pièce : précis, démontable et modifiable, idéal pour un objet ou une machine. Sculpté : des formes souples, idéal pour un animal ou un personnage.",
    boutons: [{ lib: "Annuler", valeur: null }, { lib: "Sculpté", valeur: "sculpture" }, { lib: "Pièce par pièce", classe: "primaire", valeur: "pieces" }] });
  if (methode && await lancer("3d_creer", { quoi, methode })) travail({ etape: "Je commence", pct: 0 });
}
const ACTIONS = {
  modifier() { const f = $("#hg-modifier"); f.hidden = !f.hidden; if (!f.hidden) f.querySelector("input").focus(); },
  stl: m => lancer("3d_stl", { nom: m.fichier, mm: 100 }),
  async renommer(m) { const nouveau = await O.modale({ titre: "Renommer le modèle", champ: m.nom, boutons: [{ lib: "Annuler", valeur: null }, { lib: "Renommer", classe: "primaire", valeur: true }] }); if (nouveau && await lancer("3d_renommer", { nom: m.fichier, nouveau })) charger(); },
  async supprimer(m) {
    if (await O.modale({ titre: "Supprimer ce modèle ?", corps: `« ${m.nom} » sera effacé du dossier Hologrammes.`, boutons: [{ lib: "Annuler", valeur: null }, { lib: "Supprimer", classe: "danger", valeur: "oui" }] }) !== "oui") return;
    if (await lancer("3d_supprimer", { nom: m.fichier })) { choisi = ""; charger(); }
  },
};

export function pageHologramme(oui) {
  const avant = A.ici; A.ici = oui; if (!O || !oui) return;
  if (!avant) charger(); A.t = performance.now(); continuer();
}
export function initHologrammes(outils) {
  O = outils;
  $("#hg-demande").onsubmit = e => { e.preventDefault(); chercher(); };
  $("#hg-creer").onclick = creer;
  $("#hg-sketchfab").onsubmit = async e => { e.preventDefault(); const c = e.target.querySelector("input"); if (c.value.trim() && await lancer("3d_sketchfab", { cle: c.value })) { c.value = ""; await charger(); rendre(); } };
  $("#hg-sk-oublier").onclick = async () => { if (await lancer("3d_sketchfab", { cle: "" })) { await charger(); rendre(); } };
  $("#hg-afficher").onclick = () => choisi && lancer("3d_afficher", { nom: choisi });
  $("#hg-presentoir").onclick = () => lancer("3d_presentoir");
  document.querySelectorAll(".hg-onglets [data-vue]").forEach(b => b.onclick = () => { vue = b.dataset.vue; rendre(); });
  $("#hg-plus").onclick = e => { const b = e.target.closest("[data-a]"), m = courant(); if (b && m) ACTIONS[b.dataset.a](m); };
  $("#hg-modifier").onsubmit = async e => { e.preventDefault(); const c = e.target.querySelector("input"); if (c.value.trim() && await lancer("3d_modifier", { nom: choisi, quoi: c.value })) { c.value = ""; e.target.hidden = true; } };
  $("#hg-grille").onclick = e => { if (e.target.closest("[data-sketchfab]")) { const d = document.querySelector(".hg-reglages"); d.open = true; d.querySelector("#hg-sketchfab input").focus(); return; }
    const b = e.target.closest("[data-modele], [data-installer]"); if (!b) return; if (b.dataset.modele) choisir(b.dataset.modele); else lancer("3d_installer", { id: b.dataset.installer }); };
  const toile = $("#hg-toile");
  toile.onpointerdown = e => { A.tir = e.clientX; toile.setPointerCapture(e.pointerId); };
  toile.onpointermove = e => { if (A.tir === null) return; A.tourne += (e.clientX - A.tir) * 0.01; A.tir = e.clientX; };
  toile.onpointerup = toile.onpointercancel = () => { A.tir = null; }; A.tir = null;
  document.addEventListener("visibilitychange", continuer);
  document.addEventListener("happy:flux", ({ detail: m }) => {
    if (m.type !== "modele3d") return;
    if (!m.fini) { travail(m); return; }
    travail(null); if (!m.ok) return;
    if (A.ici) { vue = "collection"; charger(m.fichier); } else modeles = [];          // la page se remettra à jour à son ouverture
  });
  if (A.ici) charger();
}

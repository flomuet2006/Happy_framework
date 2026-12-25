// H.A.P.P.Y. — pages Atelier, Projets et Chat IA (assistant de codage).
// Le cerveau est en Python (happy_serveur.py / happy_code.py) : ici, uniquement l'interface.
import { initListeProjets, dossierAjoute, pageProjets } from "./projets.js";
import { esc, colorier, rendreMarkdown, diffLignes, premierBloc, normaliserLangage } from "./md.js";

let C = null;                                   // { api, $, $$, toast, S, aller } fournis par app.js
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const api = (...a) => C.api(...a);
const toast = (...a) => C.toast(...a);
const prochaineImage = () => new Promise(r => requestAnimationFrame(r));
const jetons = n => Math.round(Math.max(0, n) / 3.5);
const nombre = n => new Intl.NumberFormat(HappyLangue.locale()).format(n);
const dateCourte = iso => { const d = new Date(iso); return isNaN(d) ? "" : d.toLocaleString(HappyLangue.locale(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }); };

const M = { dispo: true, pret: false, avant: [], ia_prete: false, indispo: "", actions: [], langages: ["auto"], budget: 12000, dossier: "" };

// ============================================================
// FENÊTRE MODALE (à la place des alert / confirm du navigateur)
// ============================================================
export function modale({ titre, corps, boutons, large = false, champ = null }) {
  return new Promise(resolve => {
    const fond = document.createElement("div"); fond.className = "modale";
    const bo = document.createElement("div"); bo.className = "modale-boite" + (large ? " large" : "");
    bo.setAttribute("role", "dialog"); bo.setAttribute("aria-modal", "true"); bo.setAttribute("aria-label", titre);
    const h = document.createElement("h3"); h.textContent = titre; bo.appendChild(h);
    const zone = document.createElement("div"); zone.className = "modale-corps";
    if (typeof corps === "string") zone.textContent = corps; else if (corps) zone.appendChild(corps);
    bo.appendChild(zone);
    let saisie = null;
    if (champ !== null) { saisie = document.createElement("input"); saisie.className = "champ"; saisie.value = champ; saisie.setAttribute("aria-label", titre); zone.appendChild(saisie); }
    const bar = document.createElement("div"); bar.className = "modale-actions";
    const fin = v => { document.removeEventListener("keydown", touche, true); fond.remove(); resolve(v); };
    (boutons || [{ lib: "OK", classe: "primaire", valeur: true }]).forEach(b => {
      const el = document.createElement("button"); el.className = "btn " + (b.classe || ""); el.textContent = b.lib;
      el.onclick = () => fin(saisie && b.valeur === true ? saisie.value : b.valeur); bar.appendChild(el);
    });
    bo.appendChild(bar); fond.appendChild(bo); document.body.appendChild(fond);
    const touche = e => {
      if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); fin(null); }
      else if (e.key === "Enter" && saisie && e.target === saisie) { e.preventDefault(); fin(saisie.value); }
    };
    document.addEventListener("keydown", touche, true);
    fond.addEventListener("mousedown", e => { if (e.target === fond) fin(null); });
    (saisie || bar.lastChild).focus(); if (saisie) saisie.select();
  });
}
const confirmer = (titre, texte, lib = "Continuer", danger = false) =>
  modale({ titre, corps: texte, boutons: [{ lib: "Annuler", valeur: false }, { lib, classe: danger ? "danger" : "primaire", valeur: true }] }).then(v => v === true);

// ============================================================
// JAUGE DE CONTEXTE
// ============================================================
function majJauge(el, caracteres) {
  const j = jetons(caracteres), r = j / M.budget;
  el.querySelector("i").style.width = Math.min(100, r * 100) + "%";
  el.style.setProperty("--c", r > 1 ? "var(--red)" : r > .7 ? "var(--gold)" : "var(--green)");
  el.querySelector("span").textContent = `Contexte ≈ ${nombre(j)} / ${nombre(M.budget)} jetons`;
  el.classList.toggle("depasse", r > 1);
  return r > 1;
}
const creerJauge = el => { el.classList.add("jauge-ctx"); el.innerHTML = `<div class="jc-barre"><i></i></div><span></span>`; };
async function accepterDepassement(depasse) {
  if (!depasse) return true;
  return confirmer("Contexte volumineux", "Le contexte dépasse le budget conseillé : la réponse peut être tronquée ou refusée par le modèle. Envoyer quand même ?", "Envoyer");
}

// ============================================================
// ÉDITEUR (textarea + calque de coloration + numéros de ligne)
// ============================================================
const HAUT_LIGNE = 12.5 * 1.6;
function deviner(code) {
  if (/^\s*<(!doctype|html|div|head|body)/i.test(code)) return "html";
  if (/^\s*[{[]\s*["\w]/.test(code) && /":\s/.test(code)) return "json";
  if (/\b(def |import \w+|from \w+ import|elif |print\()/.test(code)) return "python";
  if (/\b(function |const |let |=>|console\.log)/.test(code)) return "javascript";
  if (/\b(SELECT|INSERT INTO|CREATE TABLE)\b/i.test(code)) return "sql";
  if (/^\s*#include|\bint main\(/.test(code)) return "c";
  return "";
}
class Editeur {
  constructor(racine, { lectureSeule = false, surChangement = null, nom = "Code" } = {}) {
    racine.classList.add("ed");
    racine.innerHTML = `<div class="ed-num"><div></div></div><div class="ed-corps"><pre class="ed-hl" aria-hidden="true"><code></code></pre><textarea class="ed-ta" spellcheck="false" wrap="off" autocapitalize="off" autocomplete="off" autocorrect="off"></textarea></div>`;
    this.num = $(".ed-num", racine); this.numInt = $(".ed-num div", racine); this.hl = $(".ed-hl", racine); this.code = $(".ed-hl code", racine); this.ta = $(".ed-ta", racine); this.ta.setAttribute("aria-label", nom);
    this.langage = ""; this.nbLignes = 0; this.surChangement = surChangement; this.planifie = false;
    if (lectureSeule) { this.ta.readOnly = true; racine.classList.add("lecture"); }
    this.ta.addEventListener("input", () => this.planifier());
    this.ta.addEventListener("scroll", () => { this.hl.scrollTop = this.ta.scrollTop; this.hl.scrollLeft = this.ta.scrollLeft; this.num.scrollTop = this.ta.scrollTop; });
    this.ta.addEventListener("keydown", e => {
      if (e.key === "Tab" && !this.ta.readOnly) { e.preventDefault(); document.execCommand("insertText", false, "    "); }
    });
    this.rafraichir();
  }
  get valeur() { return this.ta.value; }
  set valeur(v) { this.ta.value = v ?? ""; this.ta.scrollTop = this.ta.scrollLeft = 0; this.rafraichir(); }
  definirLangage(l) { this.langage = normaliserLangage(l); this.rafraichir(); }
  planifier() { if (this.planifie) return; this.planifie = true; requestAnimationFrame(() => { this.planifie = false; this.rafraichir(); }); }
  rafraichir() {
    const v = this.ta.value, l = this.langage || deviner(v);
    this.code.innerHTML = colorier(v, l) + "\n";
    const n = v.split("\n").length;
    if (n !== this.nbLignes) { this.nbLignes = n; this.numInt.textContent = Array.from({ length: n }, (_, i) => i + 1).join("\n"); this.num.style.minWidth = (String(n).length * 8 + 22) + "px"; }
    this.hl.scrollTop = this.ta.scrollTop; this.hl.scrollLeft = this.ta.scrollLeft;
    if (this.surChangement) this.surChangement();
  }
  remplacer(texte) {                                    // garde l'historique d'annulation (Ctrl+Z)
    this.ta.focus(); this.ta.select();
    if (!document.execCommand("insertText", false, texte)) { this.ta.value = texte; }
    this.rafraichir();
  }
  allerA(ligne) {
    const lignes = this.ta.value.split("\n"); ligne = Math.max(1, Math.min(lignes.length, ligne));
    let deb = 0; for (let i = 0; i < ligne - 1; i++) deb += lignes[i].length + 1;
    this.ta.focus({ preventScroll: true }); this.ta.setSelectionRange(deb, deb + lignes[ligne - 1].length);
    this.ta.scrollTop = Math.max(0, (ligne - 5) * HAUT_LIGNE);
  }
}

// ============================================================
// ATELIER
// ============================================================
const AT = { ed: null, rel: "", derniere: "", enCours: false };
function initAtelier() {
  AT.ed = new Editeur($("#at-ed"), { nom: "Code de l'Atelier" });
  creerJauge($("#at-jauge")); AT.ed.surChangement = majAtelier;
  const sel = $("#at-langage"); M.langages.forEach(l => { const o = document.createElement("option"); o.value = l; o.textContent = l === "auto" ? "Langage : auto" : l; sel.appendChild(o); });
  sel.onchange = () => AT.ed.definirLangage(sel.value === "auto" ? "" : sel.value);
  const zone = $("#at-actions"); zone.innerHTML = "";
  M.actions.forEach(a => { const b = document.createElement("button"); b.className = "btn"; b.textContent = a.libelle; b.title = a.infobulle; b.dataset.cle = a.cle; b.onclick = () => lancerAtelier(a.cle); zone.appendChild(b); });
  const pf = document.createElement("button"); pf.className = "btn"; pf.id = "at-portfolio"; pf.textContent = "🎓 Portfolio BTS SIO";
  pf.title = "HAPPY construit tout seul ton portfolio BTS SIO (site complet + tableau de synthèse E5)."; pf.onclick = ouvrirPortfolio; zone.appendChild(pf);
  const gh = document.createElement("button"); gh.className = "btn"; gh.id = "at-github"; gh.textContent = "⌥ Mon GitHub";
  gh.title = "HAPPY audite tes dépôts et prépare README (anglais + français), présentation et documentation. Rien n'est publié sans ton « oui »."; gh.onclick = ouvrirGithub; zone.appendChild(gh);
  $("#at-go").onclick = () => lancerAtelier("");
  $("#at-consigne").addEventListener("keydown", e => { if (e.key === "Enter") lancerAtelier(""); });
  $("#at-stop").onclick = () => api("ia/arreter", { k: "atelier" });
  $("#at-vider").onclick = () => { AT.ed.valeur = ""; definirFichierAtelier("", ""); };
  $("#at-coller").onclick = async () => {
    try { const t = await navigator.clipboard.readText(); if (t) { AT.ed.remplacer(t); } else toast("Le presse-papiers est vide.", "alerte"); }
    catch { AT.ed.ta.focus(); toast("Colle avec Ctrl+V dans l'éditeur.", "info"); }
  };
  $("#at-charger").onclick = () => $("#at-fichier-entree").click();
  $("#at-fichier-entree").onchange = async e => {
    const f = e.target.files[0]; e.target.value = ""; if (!f) return;
    if (f.size > 400_000) { toast("Fichier trop gros pour l'atelier (400 Ko max).", "alerte"); return; }
    ouvrirDansAtelier("", await f.text(), (f.name.split(".").pop() || ""), f.name);
  };
  $("#at-enreg").onclick = async () => {
    if (!AT.rel) return;
    const r = await api("code/enregistrer", { rel: AT.rel, contenu: AT.ed.valeur });
    toast(r ? r.message : "Enregistrement impossible.", r && r.ok ? "info" : "erreur");
  };
  $("#at-appliquer").onclick = appliquerReponse;
  $("#at-copier").onclick = () => { if (AT.derniere) copierTexte(AT.derniere).then(() => toast("Réponse copiée.", "info")); };
  $("#at-consigne").addEventListener("input", majAtelier);
  vueVide($("#at-vue"), "Colle ou ouvre du code à gauche, puis choisis une action ou écris une consigne.");
  majAtelier();
}
function vueVide(el, texte) { el.innerHTML = `<div class="vide" translate="yes">${esc(texte)}</div>`; }
function definirFichierAtelier(rel, nom) {
  AT.rel = rel; $("#at-fichier").textContent = nom || rel || ""; $("#at-enreg").disabled = !rel;
}
export function ouvrirDansAtelier(rel, contenu, langage, nom) {
  AT.ed.valeur = contenu; $("#at-langage").value = "auto";
  AT.ed.definirLangage(langage || ""); definirFichierAtelier(rel, nom || rel);
  C.aller("atelier"); AT.ed.ta.focus({ preventScroll: true });
}
function majAtelier() {
  const v = AT.ed.valeur;
  $("#at-compteur").textContent = `${nombre(AT.ed.nbLignes)} ligne${AT.ed.nbLignes > 1 ? "s" : ""} · ${nombre(v.length)} car.`;
  AT._depasse = majJauge($("#at-jauge"), v.length + $("#at-consigne").value.length + 1500);
}
async function lancerAtelier(cle) {
  if (AT.enCours) return;
  const code = AT.ed.valeur, consigne = $("#at-consigne").value.trim();
  if (!code.trim() && !consigne) { $("#at-vue").innerHTML = rendreMarkdown("Rien à analyser : colle du code dans l'éditeur."); return; }
  if (!await accepterDepassement(AT._depasse)) return;
  const r = await api("code/analyser", { code, action: cle || "expliquer", langage: $("#at-langage").value, consigne: cle ? "" : consigne });
  if (r && r.portfolio) { PF.suivi = true; $("#at-consigne").value = ""; if (r.ok) afficherPortfolio(r.question ? { question: r.message } : { en_cours: true, progression: 0.05, etape: r.message }); else $("#at-vue").innerHTML = rendreMarkdown(r.message || "Portfolio impossible."); return; }
  if (!r || !r.ok) $("#at-vue").innerHTML = rendreMarkdown((r && r.erreur) || "Liaison avec HAPPY impossible.");
}

// ============================================================
// PORTFOLIO BTS SIO : l'Atelier construit le site complet (happy_portfolio.py)
// ============================================================
const PF = { suivi: false };
const CHAMPS_PF = [
  ["prenom", "Prénom"], ["nom", "Nom"], ["option", "Option", ["SLAM", "SISR"]], ["session", "Session d'examen (ex : 2027)"],
  ["etablissement", "Établissement (lycée, CFA…)"], ["ville", "Ville"], ["email", "E-mail"], ["telephone", "Téléphone (affiché sur le site, qui est public)"], ["github", "GitHub (pseudo ou lien)"],
  ["linkedin", "LinkedIn (lien)"], ["objectif", "Projet professionnel (alternance, licence, premier emploi…)"],
  ["projets", "Projets et réalisations, un par ligne : titre — technos et ce que tu as fait (ajoute « perso » pour un projet personnel)", "zone"],
  ["stages", "Stages, un par ligne : entreprise et sujet — missions (précise « 2e année » pour le second)", "zone"],
  ["certifications", "Certifications (Pix, SecNumacadémie, MOOC CNIL…)"], ["veille_sujet", "Sujet de ta veille technologique"],
  ["couleur", "Couleur du site", ["bleu", "vert", "violet", "orange", "cyan"]],
  ["titre", "Pour être plus précis, HAPPY peut lire (sans rien modifier) :"],
  ["auto", "Fais le nécessaire tout seul à chaque fois : toutes les sources ci-dessous, sans me redemander", "case"],
  ["src_memoire", "Ce que HAPPY sait de moi : souvenirs et conversations", "case"],
  ["src_pc", "Mes projets sur ce PC : langages, README, dates des commits, documents CV / stage / rapport", "case"],
  ["dossiers", "Dossiers à regarder, un par ligne (vide : Documents, Bureau, source/repos, Projets…)", "zone", "dossier"],
  ["src_web", "Mon GitHub public et les pages ci-dessous", "case"],
  ["liens", "Pages à lire, une par ligne (ancien site, page Canva publiée, profil en ligne…)", "zone"],
  ["src_recherche", "Chercher sur internet ce qui parle de moi : je valide chaque résultat avant qu'il serve (homonymes possibles)", "case"],
  ["recherche", ""],
  ["src_linkedin", "Lire mon profil LinkedIn avec le navigateur de HAPPY (je me connecte moi-même la première fois, aucun clic de sa part)", "case"],
  ["connexion_li", ""],
  ["linkedin_pdf", "Ou : l'export PDF de mon profil LinkedIn (Plus › Enregistrer au format PDF)", "", "pdf"],
  ["cv", "Mon CV en PDF (exporté de Canva ou autre) : il est lu et mis dans le site", "", "pdf"],
];
async function ouvrirPortfolio() {
  const e = await api("portfolio");
  if (!e || e.dispo === false) { toast("Le module portfolio (happy_portfolio.py) est absent de cette version.", "erreur"); return; }
  const prof = e.profil || {}, corps = document.createElement("div"); corps.className = "pf-form";
  corps.innerHTML = `<p class="pf-intro">HAPPY écrit le contenu, le fait relire par un autre modèle comme un jury, vérifie le référentiel (les 6 compétences du bloc 1) puis construit le site : accueil, parcours, BTS SIO, réalisations, tableau de synthèse E5, veille, contact. Laisse vide ce que tu ne sais pas : rien n'est inventé, ce qui manque est marqué « À compléter ».</p>`;
  const pont = window.pywebview && window.pywebview.api;
  CHAMPS_PF.forEach(([cle, lib, genre, choix]) => {
    if (cle === "titre") { const h = document.createElement("h4"); h.className = "pf-titre"; h.textContent = lib; corps.appendChild(h); return; }
    if (cle === "connexion_li") {
      const b = document.createElement("button"); b.type = "button"; b.className = "btn pt"; b.textContent = "Me connecter à LinkedIn (une seule fois)";
      b.title = "Une fenêtre normale s'ouvre : connecte-toi, puis ferme-la. HAPPY ne voit pas ton mot de passe.";
      b.onclick = async () => { const r = await api("portfolio", { action: "regler", cle: "connecter_linkedin" }); toast((r && r.message) || "Liaison avec HAPPY impossible.", r && r.ok ? "info" : "erreur"); };
      const z = document.createElement("div"); z.className = "pf-champ large"; z.appendChild(b); corps.appendChild(z); return;
    }
    if (cle === "recherche") {                     // « Chercher maintenant » : résultats à cocher, rien de coché d'avance
      const z = document.createElement("div"); z.className = "pf-champ large"; const b = document.createElement("button");
      b.type = "button"; b.className = "btn pt"; b.textContent = "🔎 Chercher maintenant"; const liste = document.createElement("div"); liste.className = "pf-resultats";
      const deja = new Set((prof.valides || "").split("\n").map(x => x.trim()).filter(Boolean));
      deja.forEach(u => liste.appendChild(ligneResultat({ titre: u, url: u, extrait: "" }, true)));
      b.onclick = async () => {
        const vu = {}; corps.querySelectorAll("[data-cle]").forEach(x => { vu[x.dataset.cle] = x.dataset.case ? (x.checked ? "oui" : "") : x.value.trim(); });
        b.disabled = true; b.textContent = "Recherche…";
        const r = await api("portfolio", { action: "regler", cle: "chercher_moi", valeur: vu });
        b.disabled = false; b.textContent = "🔎 Chercher maintenant"; toast((r && r.message) || "Recherche impossible.", r && r.ok ? "info" : "alerte");
        ((r && r.resultats) || []).forEach(x => { if (!deja.has(x.url)) { deja.add(x.url); liste.appendChild(ligneResultat(x, false)); } });
      };
      z.appendChild(b); z.appendChild(liste); corps.appendChild(z); return;
    }
    const l = document.createElement("label"); l.className = "pf-champ" + (genre === "zone" || genre === "case" || choix ? " large" : "") + (genre === "case" ? " case" : "");
    let x;
    if (genre === "case") {
      x = document.createElement("input"); x.type = "checkbox"; x.checked = prof[cle] === "oui"; x.dataset.cle = cle; x.dataset.case = "1";
      l.appendChild(x); l.appendChild(document.createTextNode(" " + lib)); corps.appendChild(l); return;
    }
    l.textContent = lib;
    if (Array.isArray(genre)) { x = document.createElement("select"); genre.forEach(v => { const o = document.createElement("option"); o.value = o.textContent = v; x.appendChild(o); }); }
    else if (genre === "zone") { x = document.createElement("textarea"); x.rows = cle === "projets" || cle === "stages" ? 4 : 2; }
    else x = document.createElement("input");
    x.className = "champ"; x.dataset.cle = cle; x.value = prof[cle] || (Array.isArray(genre) ? genre[0] : "");
    if (choix && pont && (choix === "pdf" ? pont.choisir_pdf : pont.choisir_dossier)) {
      const ligne = document.createElement("div"); ligne.className = "rangee"; const b = document.createElement("button");
      b.type = "button"; b.className = "btn pt"; b.textContent = "Choisir…";
      b.onclick = async () => { try { const d = choix === "pdf" ? await pont.choisir_pdf() : await pont.choisir_dossier();
        if (d) x.value = choix === "pdf" ? d : (x.value.trim() ? x.value.trim() + "\n" : "") + d; } catch { toast("Sélecteur indisponible.", "erreur"); } };
      ligne.appendChild(x); ligne.appendChild(b); l.appendChild(ligne);
    } else l.appendChild(x);
    corps.appendChild(l);
  });
  const ok = await modale({ titre: "🎓 Portfolio BTS SIO", corps, large: true,
    boutons: [{ lib: "Annuler", valeur: false }, { lib: "🎓 Construire le portfolio", classe: "primaire", valeur: true }] });
  if (ok !== true) return;
  const profil = {}; corps.querySelectorAll("[data-cle]").forEach(x => { profil[x.dataset.cle] = x.dataset.case ? (x.checked ? "oui" : "") : x.value.trim(); });
  profil.valides = [...corps.querySelectorAll(".pf-resultats input:checked")].map(x => x.value).join("\n");
  const r = await api("portfolio", { action: "regler", cle: "lancer", valeur: { profil } });
  if (!r || !r.ok) { toast((r && r.message) || "Liaison avec HAPPY impossible.", "erreur"); return; }
  PF.suivi = true; afficherPortfolio({ en_cours: true, progression: 0.05, etape: r.message });
}
// ============================================================
// MON GITHUB (happy_github.py) : audit, préparation, publication après ton « oui »
// ============================================================
async function ouvrirGithub() {
  const etat = await api("github"), vue = $("#at-vue");
  if (!etat || etat.dispo === false) { toast("GitHub Manager absent de cette version.", "erreur"); return; }
  const corps = document.createElement("div");
  const qui = document.createElement("p"); qui.className = "sous";
  qui.textContent = etat.connecte ? `Connecté en tant que ${etat.login} : je peux lire, préparer et publier (après ton « oui »).`
    : etat.pseudo ? `Sans connexion, je lis les dépôts publics de ${etat.pseudo} (trouvé dans : ${etat.pseudo_origine}). Pour publier, clique « Connecter GitHub ».`
    : "Je ne connais pas encore ton pseudo GitHub : écris-le ici.";
  corps.appendChild(qui);
  
  if (!etat.connecte && etat.auto_dispo !== false) {
    const bc = document.createElement("button"); bc.type = "button"; bc.className = "btn pt"; bc.textContent = "Connecter GitHub";
    bc.title = "HAPPY ouvre GitHub dans sa fenêtre : tu te connectes, il crée le jeton, le teste et le chiffre.";
    bc.onclick = async () => { const r = await api("github", { action: "regler", cle: "connecter_auto" }); toast((r && r.message) || "Liaison avec HAPPY impossible.", r && r.ok ? "info" : "erreur"); };
    corps.appendChild(bc);
  }const lp = document.createElement("label"); lp.className = "pf-champ"; lp.textContent = "Pseudo GitHub";
  const champ = document.createElement("input"); champ.className = "champ"; champ.value = etat.login || etat.pseudo || ""; champ.disabled = !!etat.connecte;
  lp.appendChild(champ); corps.appendChild(lp);
  const liste = document.createElement("div"); liste.className = "pf-resultats"; corps.appendChild(liste);
  const charger = async () => {
    liste.textContent = "Lecture de tes dépôts…";
    if (!etat.connecte && champ.value.trim() && champ.value.trim() !== etat.pseudo) await api("github", { action: "regler", cle: "pseudo", valeur: champ.value.trim() });
    const r = await api("github", { action: "regler", cle: "depots" }); liste.textContent = "";
    if (!r || !r.ok) { liste.textContent = (r && r.message) || "Liaison avec HAPPY impossible."; return; }
    (r.depots || []).forEach((d, i) => {
      const l = document.createElement("label"); l.className = "pf-resultat";
      const c = document.createElement("input"); c.type = "checkbox"; c.value = d.nom; c.checked = i < 3 && !d.prive; c.dataset.depot = "1";
      const t = document.createElement("div");
      t.innerHTML = `<b>${esc(d.nom)}</b> <small>${esc(d.langage)}${d.prive ? " · privé" : ""} · ${esc(d.maj)}</small><br><small>${esc(d.description || "sans description")}</small>`;
      l.appendChild(c); l.appendChild(t); liste.appendChild(l);
    });
  };
  champ.addEventListener("change", charger);
  const lpub = document.createElement("label"); lpub.className = "pf-champ"; lpub.textContent = "Pour qui";
  const pub = document.createElement("select"); pub.className = "champ";
  ["un recruteur", "un jury de BTS SIO", "des développeurs"].forEach(v => { const o = document.createElement("option"); o.value = o.textContent = v; pub.appendChild(o); });
  lpub.appendChild(pub); corps.appendChild(lpub);
  [["readme", "README en anglais et en français", true], ["metadonnees", "Description et sujets du dépôt", true],
   ["presentation", "Présentation du projet pour un recruteur", false], ["architecture", "Documentation d'architecture", false],
   ["profil", "README de mon profil GitHub", false]].forEach(([cle, lib, coche]) => {
    const l = document.createElement("label"); l.className = "pf-champ case";
    const c = document.createElement("input"); c.type = "checkbox"; c.checked = coche; c.dataset.action = cle;
    l.appendChild(c); l.appendChild(document.createTextNode(" " + lib)); corps.appendChild(l);
  });
  charger();
  const choix = await modale({ titre: "⌥ Mon GitHub", corps, large: true,
    boutons: [{ lib: "Annuler", valeur: false }, { lib: "🔍 Audit seulement", valeur: "audit" }, { lib: "⌥ Préparer", classe: "primaire", valeur: "preparer" }] });
  if (!choix) return;
  if (!etat.connecte && champ.value.trim() && champ.value.trim() !== etat.pseudo) await api("github", { action: "regler", cle: "pseudo", valeur: champ.value.trim() });
  $("#at-etat").textContent = "GITHUB";
  if (choix === "audit") {
    vue.innerHTML = rendreMarkdown("_Audit de ton GitHub en cours…_");
    const r = await api("github", { action: "regler", cle: "audit" });
    vue.innerHTML = `<div class="pf-suivi"><b>⌥ Audit GitHub</b><pre style="white-space:pre-wrap">${esc((r && r.message) || "Liaison avec HAPPY impossible.")}</pre></div>`;
    return;
  }
  const depots = [...corps.querySelectorAll("[data-depot]:checked")].map(x => x.value);
  const actions = [...corps.querySelectorAll("[data-action]:checked")].map(x => x.dataset.action);
  const r = await api("github", { action: "regler", cle: "lancer", valeur: { depots, actions, public: pub.value } });
  if (!r || !r.ok) { toast((r && r.message) || "Liaison avec HAPPY impossible.", "erreur"); return; }
  afficherGithub(r.message);
}
function afficherGithub(message) {
  const vue = $("#at-vue");
  vue.innerHTML = `<div class="pf-suivi"><b>⌥ Mon GitHub</b><p>${esc(message)}</p><p class="sous">Je travaille en fond (avancement dans Activité). Avant de publier quoi que ce soit, je te demande ton « oui ».</p>
    <div class="rangee"><button class="btn primaire" id="gh-at-voir">Voir ce qui est préparé</button><button class="btn" id="gh-at-refaire">Changer la sélection</button></div><pre id="gh-at-diff" style="white-space:pre-wrap"></pre></div>`;
  vue.querySelector("#gh-at-voir").onclick = async () => {
    const r = await api("github", { action: "regler", cle: "voir", valeur: "" });
    vue.querySelector("#gh-at-diff").textContent = (r && r.message) || "";
  };
  vue.querySelector("#gh-at-refaire").onclick = ouvrirGithub;
}
function ligneResultat(r, coche) {
  const l = document.createElement("label"); l.className = "pf-resultat";
  const c = document.createElement("input"); c.type = "checkbox"; c.value = r.url; c.checked = !!coche;
  const t = document.createElement("div");
  t.innerHTML = `<b>${esc(r.titre || r.url)}</b>${r.nom_present === false ? ' <small class="pf-doute">ton nom n\'apparaît pas</small>' : ""}<br><small>${esc(r.extrait || "")}</small><br><small class="pf-url">${esc(r.url)}</small>`;
  l.appendChild(c); l.appendChild(t); return l;
}
function afficherPortfolio(e) {
  const vue = $("#at-vue"); if (!vue) return;
  $("#at-etat").textContent = e.en_cours ? "PORTFOLIO · EN COURS" : "PORTFOLIO";
  if (e.question && !e.en_cours) {
    vue.innerHTML = `<div class="pf-suivi"><b>🎓 Portfolio BTS SIO</b><p>${esc(e.question)}</p><div class="rangee"><button class="btn primaire" id="pf-oui">Oui, fais tout tout seul</button><button class="btn" id="pf-non">Non, seulement ta mémoire</button></div></div>`;
    const rep = async oui => { const r = await api("portfolio", { action: "regler", cle: "auto", valeur: oui ? "oui" : "non" });
      if (!r || !r.ok) { toast((r && r.message) || "Liaison avec HAPPY impossible.", "erreur"); return; }
      PF.suivi = true; afficherPortfolio({ en_cours: true, progression: 0.05, etape: r.message }); };
    vue.querySelector("#pf-oui").onclick = () => rep(true); vue.querySelector("#pf-non").onclick = () => rep(false);
    return;
  }
  if (e.en_cours) {
    vue.innerHTML = `<div class="pf-suivi"><b>🎓 Portfolio BTS SIO</b><div class="pf-barre"><i style="width:${Math.round((e.progression || 0) * 100)}%"></i></div><p>${esc(e.etape || "…")}</p></div>`;
    return;
  }
  const rap = e.rapport || {}, couv = rap.couverture || {}, reste = rap.reste || [];
  const comp = (e.competences || []).map(c => `<li><span class="pf-c${couv[c.n] ? " ok" : ""}">C${c.n}</span> ${esc(c.titre)} <small>(${couv[c.n] || 0} réalisation${(couv[c.n] || 0) > 1 ? "s" : ""})</small></li>`).join("");
  vue.innerHTML = `<div class="pf-suivi"><b>🎓 ${esc(e.message || "")}</b>${e.dossier ? `<p class="pf-chemin">${esc(e.dossier)}</p>` : ""}
    <div class="rangee"><button class="btn primaire" id="pf-ouvrir">Ouvrir le site</button><button class="btn" id="pf-dossier">Ouvrir le dossier</button><button class="btn" id="pf-refaire">Modifier et refaire</button></div>
    ${Object.keys(e.contact_trouve || {}).length ? `<h4>Coordonnées trouvées : les afficher sur la page Contact ?</h4><div class="pf-resultats" id="pf-contact">${Object.entries(e.contact_trouve).map(([k, v]) => `<label class="pf-resultat"><input type="checkbox" data-k="${esc(k)}" value="${esc(v)}" checked><div><b>${k === "email" ? "E-mail" : "Téléphone"} :</b> ${esc(v)}</div></label>`).join("")}</div><small>Le site est public : tout le monde pourra les voir.</small><div class="rangee"><button class="btn primaire" id="pf-contact-ok">Afficher ceux que j'ai cochés et refaire</button></div>` : ""}
    ${(e.a_valider || []).length ? `<h4>Trouvé sur internet : coche ce qui est vraiment toi</h4><div class="pf-resultats" id="pf-a-valider"></div><div class="rangee"><button class="btn primaire" id="pf-valider">Utiliser ceux que j'ai cochés et refaire</button></div>` : ""}
    ${(rap.sources || []).length ? `<h4>Ce que j'ai utilisé</h4><ul class="pf-liste">${rap.sources.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
    ${comp ? `<h4>Compétences du bloc 1</h4><ul class="pf-liste">${comp}</ul>` : ""}
    ${reste.length && !(e.profil && e.profil.auto === "oui") ? `<h4>Remarques</h4><ul class="pf-liste">${reste.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}</div>`;
  const o = vue.querySelector("#pf-ouvrir"), d = vue.querySelector("#pf-dossier");
  if (o) o.onclick = async () => { const r = await api("portfolio", { action: "regler", cle: "ouvrir" }); if (r && !r.ok) toast(r.message, "alerte"); };
  if (d) d.onclick = async () => { const r = await api("portfolio", { action: "regler", cle: "ouvrir_dossier" }); if (r && !r.ok) toast(r.message, "alerte"); };
  vue.querySelector("#pf-refaire").onclick = ouvrirPortfolio;
  const pc = vue.querySelector("#pf-contact-ok");
  if (pc) pc.onclick = async () => {
    const v = {}; vue.querySelectorAll("#pf-contact input:checked").forEach(x => { v[x.dataset.k] = x.value; });
    if (!Object.keys(v).length) { toast("Coche au moins une coordonnée.", "alerte"); return; }
    const r = await api("portfolio", { action: "regler", cle: "contact", valeur: v });
    if (!r || !r.ok) { toast((r && r.message) || "Liaison avec HAPPY impossible.", "erreur"); return; }
    PF.suivi = true; afficherPortfolio({ en_cours: true, progression: 0.05, etape: r.message });
  };
  const av = vue.querySelector("#pf-a-valider");
  if (av) {
    (e.a_valider || []).forEach(x => av.appendChild(ligneResultat(x, false)));
    vue.querySelector("#pf-valider").onclick = async () => {
      const urls = [...av.querySelectorAll("input:checked")].map(x => x.value);
      if (!urls.length) { toast("Coche au moins un résultat qui parle de toi.", "alerte"); return; }
      const r = await api("portfolio", { action: "regler", cle: "valider", valeur: urls });
      if (!r || !r.ok) { toast((r && r.message) || "Liaison avec HAPPY impossible.", "erreur"); return; }
      PF.suivi = true; afficherPortfolio({ en_cours: true, progression: 0.05, etape: r.message });
    };
  }
}
export function evenementPortfolio(e) {
  if (!M.dispo || !e || AT.enCours) return;
  afficherPortfolio(e);
  if (!e.en_cours && PF.suivi && C.S.page !== "atelier") toast("Ton portfolio BTS SIO est prêt (page Atelier).", "info");
  if (!e.en_cours) PF.suivi = false;
}
function etatAtelier(m) {
  const vue = $("#at-vue"), bas = vue.scrollTop + vue.clientHeight >= vue.scrollHeight - 30;
  if (m.phase === "debut") {
    AT.enCours = true; $("#at-etat").textContent = "ANALYSE · EN COURS"; vue.innerHTML = rendreMarkdown("_…_");
    $("#at-go").classList.add("cache"); $("#at-stop").classList.remove("cache"); $("#at-appliquer").disabled = true;
    $$("#at-actions .btn").forEach(b => b.disabled = true);
  } else if (m.phase === "morceau") {
    vue.innerHTML = rendreMarkdown(m.texte || "_…_"); if (bas) vue.scrollTop = vue.scrollHeight;
  } else {
    AT.enCours = false; AT.derniere = m.texte; $("#at-etat").textContent = "";
    vue.innerHTML = rendreMarkdown(m.texte); $("#at-go").classList.remove("cache"); $("#at-stop").classList.add("cache");
    $$("#at-actions .btn").forEach(b => b.disabled = false); $("#at-consigne").value = ""; majAtelier();
    $("#at-copier").disabled = false; $("#at-appliquer").disabled = !premierBloc(m.texte);
    if (C.S.page !== "atelier") toast("L'analyse de l'Atelier est terminée.", "info");
  }
}
async function appliquerReponse() {
  const bloc = premierBloc(AT.derniere); if (!bloc) return;
  const d = diffLignes(AT.ed.valeur, bloc), corps = document.createElement("div");
  corps.innerHTML = `<div class="diff-r">${d.lignes.length ? `${d.ajouts} ligne(s) ajoutée(s) · ${d.retraits} ligne(s) retirée(s)` : "Aucune différence : le code proposé est identique."}</div>` +
    `<div class="diff">${d.lignes.map(([t, l]) => `<div class="d${t === "+" ? "p" : t === "-" ? "m" : t === "@" ? "h" : ""}"><b>${t === " " ? "&nbsp;" : esc(t)}</b>${esc(l) || "&nbsp;"}</div>`).join("")}</div>`;
  const ok = await modale({ titre: "Comparer avant d'appliquer", corps, large: true,
    boutons: [{ lib: "Annuler", valeur: false }, { lib: "⤓ Appliquer", classe: "primaire", valeur: true }] });
  if (ok !== true || !d.lignes.length) return;
  AT.ed.remplacer(bloc); toast("Code appliqué dans l'éditeur (Ctrl+Z pour annuler).", "info");
}

// ============================================================
// PROJETS
// ============================================================
const PR = { ed: null, rel: "", langage: "", contenu: "", tronque: false, contexte: [], enCours: false, dossier: "", ouverts: new Set(), minuteur: 0 };
function initProjets() {
  PR.ed = new Editeur($("#pr-ed"), { lectureSeule: true, nom: "Aperçu du fichier" });
  creerJauge($("#pr-jauge"));
  $("#pr-choisir").onclick = choisirDossier;
  $("#pr-recherche").addEventListener("keydown", e => { if (e.key === "Enter") chercher(); });
  $("#pr-recherche").addEventListener("input", e => { if (!e.target.value.trim()) afficherArbre(); });
  $("#pr-atelier").onclick = () => { if (PR.rel) ouvrirDansAtelier(PR.rel, PR.contenu, PR.langage, PR.rel); };
  $("#pr-ajouter").onclick = () => { if (PR.rel) ajouterContexte(PR.rel); };
  $("#pr-vider").onclick = () => { PR.contexte = []; rafraichirContexte(); };
  $("#pr-go").onclick = poserQuestion;
  $("#pr-question").addEventListener("keydown", e => { if (e.key === "Enter") poserQuestion(); });
  $("#pr-stop").onclick = () => api("ia/arreter", { k: "projets" });
  $("#pr-nouvelle").onclick = async () => { await api("projet/reinit", {}); vueVide($("#pr-vue"), "Nouvelle discussion : l'historique des questions est effacé."); };
  $("#pr-question").addEventListener("input", planifierJaugeProjet);
  vueVide($("#pr-vue"), "Ajoute des fichiers au contexte (+ Contexte), puis pose ta question sur le projet.");
  vueVide($("#pr-liste"), "Aucun dossier de projet.");
  definirFichierProjet(null);
  rafraichirContexte();
}
async function choisirDossier() {
  const pont = window.pywebview && window.pywebview.api && window.pywebview.api.choisir_dossier;
  if (pont) {
    try { const d = await window.pywebview.api.choisir_dossier(); if (d) definirDossier(d); } catch { toast("Sélecteur de dossier indisponible.", "erreur"); }
  } else {                                           // navigateur : on saisit le chemin à la main
    const d = await modale({ titre: "Dossier du projet", corps: "Colle le chemin complet du dossier, par exemple C:\\Users\\moi\\Documents\\MonSite.", champ: M.dossier || "", boutons: [{ lib: "Annuler", valeur: null }, { lib: "Ouvrir", classe: "primaire", valeur: true }] });
    if (d) definirDossier(d);
  }
}
async function definirDossier(chemin) {
  chemin = (chemin || "").trim(); if (!chemin) return;
  const r = await api("projet/dossier", { chemin });
  if (!r || !r.ok) { toast((r && r.erreur) || "Dossier invalide.", "erreur"); return; }
  prendreDossier(r.dossier); dossierAjoute();
}
function prendreDossier(dossier) {                     // le projet ouvert change : l'explorateur repart de zéro
  M.dossier = dossier; PR.contexte = []; PR.ouverts.clear(); definirFichierProjet(null);
  vueVide($("#pr-vue"), "Ajoute des fichiers au contexte (+ Contexte), puis pose ta question sur le projet.");
  majDossier(); afficherArbre(); rafraichirContexte();
}
function majDossier() {
  const el = $("#pr-chemin"), d = M.dossier || "";
  el.textContent = !d ? "Aucun dossier choisi" : d.length > 30 ? d.slice(0, 10) + "…" + d.slice(-19) : d;   // le nom du projet (fin du chemin) reste visible
  el.title = d; el.classList.toggle("vide-c", !d);
}
async function afficherArbre() {
  const zone = $("#pr-liste"); $("#pr-recherche").value = "";
  if (!M.dossier) { vueVide(zone, "Choisis un dossier de projet pour commencer."); return; }
  zone.innerHTML = ""; await remplirDossier(zone, "", 0);
  if (!zone.children.length) vueVide(zone, "Dossier vide ou sans fichier de code.");
}
async function remplirDossier(zone, sous, niveau) {
  const liste = await api("projet/arbre?sous=" + encodeURIComponent(sous));
  for (const e of liste || []) {
    const ligne = document.createElement("div"); ligne.className = "n " + (e.dir ? "d" : "f"); ligne.style.paddingLeft = (10 + niveau * 14) + "px"; ligne.dataset.rel = e.rel;
    ligne.innerHTML = `<i>${e.dir ? "▸" : "·"}</i><span></span>`; ligne.querySelector("span").textContent = e.nom; zone.appendChild(ligne);
    if (e.dir) {
      const enfants = document.createElement("div"); enfants.className = "enfants cache"; zone.appendChild(enfants);
      const basculer = async () => {
        const ouvert = !enfants.classList.contains("cache");
        if (ouvert) { enfants.classList.add("cache"); ligne.firstChild.textContent = "▸"; PR.ouverts.delete(e.rel); return; }
        if (!enfants.dataset.charge) { enfants.dataset.charge = "1"; await remplirDossier(enfants, e.rel, niveau + 1); }
        enfants.classList.remove("cache"); ligne.firstChild.textContent = "▾"; PR.ouverts.add(e.rel);
      };
      ligne.onclick = basculer;
    } else ligne.onclick = () => ouvrirFichierProjet(e.rel);
    if (e.rel === PR.rel) ligne.classList.add("actif");
  }
}
async function chercher() {
  const motif = $("#pr-recherche").value.trim(); if (!motif) return afficherArbre();
  if (!M.dossier) { toast("Choisis d'abord un dossier de projet.", "alerte"); return; }
  const r = await api("projet/chercher", { motif }), zone = $("#pr-liste"); zone.innerHTML = "";
  const liste = (r && r.resultats) || [];
  if (!liste.length) { vueVide(zone, "Aucun résultat."); return; }
  const tete = document.createElement("div"); tete.className = "res-tete"; tete.textContent = `${liste.length}${liste.length >= 300 ? "+" : ""} résultat(s)`; zone.appendChild(tete);
  liste.forEach(x => {
    const l = document.createElement("div"); l.className = "res";
    l.innerHTML = `<b></b><small></small>`; l.querySelector("b").textContent = `${x.rel}:${x.ligne}`; l.querySelector("small").textContent = x.texte;
    l.onclick = () => ouvrirFichierProjet(x.rel, x.ligne); zone.appendChild(l);
  });
}
function definirFichierProjet(f) {
  const ok = !!f; $("#pr-fichier").textContent = ok ? f.rel : ""; $("#pr-atelier").disabled = !ok; $("#pr-ajouter").disabled = !ok;
}
async function ouvrirFichierProjet(rel, ligne = 0) {
  const r = await api("projet/fichier?rel=" + encodeURIComponent(rel));
  if (!r || !r.ok) { toast((r && r.erreur) || "Lecture impossible.", "alerte"); return; }
  PR.rel = rel; PR.contenu = r.contenu; PR.langage = r.langage; PR.tronque = r.tronque;
  PR.ed.definirLangage(r.langage); PR.ed.valeur = r.contenu; definirFichierProjet(r);
  $$("#pr-liste .n").forEach(n => n.classList.toggle("actif", n.dataset.rel === rel));
  if (ligne) setTimeout(() => PR.ed.allerA(ligne), 30);
  if (r.tronque) toast("Fichier volumineux : il est tronqué (l'enregistrer depuis l'Atelier sera refusé).", "alerte");
}
function ajouterContexte(rel) {
  if (!PR.contexte.includes(rel)) PR.contexte.push(rel);
  rafraichirContexte(); toast(`« ${rel.split("/").pop()} » ajouté au contexte.`, "info");
}
function rafraichirContexte() {
  const zone = $("#pr-contexte"); zone.innerHTML = "";
  if (!PR.contexte.length) zone.innerHTML = `<div class="ctx-vide">Aucun fichier dans le contexte.</div>`;
  PR.contexte.forEach(rel => {
    const l = document.createElement("div"); l.className = "ctx"; l.innerHTML = `<span></span><button type="button" title="Retirer">×</button>`;
    l.querySelector("span").textContent = rel; l.querySelector("span").title = rel;
    l.querySelector("button").onclick = () => { PR.contexte = PR.contexte.filter(x => x !== rel); rafraichirContexte(); };
    l.querySelector("span").onclick = () => ouvrirFichierProjet(rel); zone.appendChild(l);
  });
  $("#pr-vider").disabled = !PR.contexte.length; planifierJaugeProjet();
}
function planifierJaugeProjet() {
  clearTimeout(PR.minuteur);
  PR.minuteur = setTimeout(async () => {
    const q = $("#pr-question").value;
    const r = PR.contexte.length ? await api("projet/contexte", { fichiers: PR.contexte, question: q }) : { caracteres: q.length };
    PR._depasse = majJauge($("#pr-jauge"), (r ? r.caracteres : q.length) + 1500);
  }, 250);
}
async function poserQuestion() {
  if (PR.enCours) return;
  const q = $("#pr-question").value.trim(); if (!q) return;
  if (!await accepterDepassement(PR._depasse)) return;
  const r = await api("projet/question", { question: q, fichiers: PR.contexte });
  if (!r || !r.ok) $("#pr-vue").innerHTML = rendreMarkdown((r && r.erreur) || "Liaison avec HAPPY impossible.");
}
function etatProjets(m) {
  const vue = $("#pr-vue"), bas = vue.scrollTop + vue.clientHeight >= vue.scrollHeight - 30;
  if (m.phase === "debut") { PR.enCours = true; vue.innerHTML = rendreMarkdown("_…_"); $("#pr-go").classList.add("cache"); $("#pr-stop").classList.remove("cache"); }
  else if (m.phase === "morceau") { vue.innerHTML = rendreMarkdown(m.texte || "_…_"); if (bas) vue.scrollTop = vue.scrollHeight; }
  else {
    PR.enCours = false; vue.innerHTML = rendreMarkdown(m.texte); $("#pr-go").classList.remove("cache"); $("#pr-stop").classList.add("cache");
    $("#pr-question").value = ""; planifierJaugeProjet();
    if (C.S.page !== "projets") toast("La réponse de Projets est prête.", "info");
  }
}

// ============================================================
// CHAT IA
// ============================================================
const CH = { id: null, base: 0, pieces: [], docs: [], enCours: false, bulle: null, collé: true, selection: null, nom: "HAPPY" };
function initChat() {
  creerJauge($("#ch-jauge"));
  const fil = $("#ch-fil"); fil.addEventListener("scroll", () => { CH.collé = fil.scrollTop + fil.clientHeight >= fil.scrollHeight - 50; });
  const champ = $("#ch-champ");
  champ.addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); envoyerChat(); } });
  champ.addEventListener("input", () => { champ.style.height = "auto"; champ.style.height = Math.min(180, champ.scrollHeight) + "px"; majJaugeChat(); });
  $("#ch-envoyer").onclick = envoyerChat;
  $("#ch-stop").onclick = () => api("ia/arreter", { k: "chat" });
  $("#ch-nouvelle").onclick = nouvelleDiscussion;
  $("#ch-discussions").onclick = () => { $("#ch-liste-carte").classList.toggle("cache"); if (!$("#ch-liste-carte").classList.contains("cache")) rafraichirDiscussions(); };
  $("#ch-joindre").onclick = () => $("#ch-fichiers").click();
  $("#ch-fichiers").onchange = async e => { const fs = [...e.target.files]; e.target.value = ""; for (const f of fs) await joindre(f); };
  const carte = $("#ch-carte");
  ["dragenter", "dragover"].forEach(t => carte.addEventListener(t, e => { if ([...(e.dataTransfer?.types || [])].includes("Files")) { e.preventDefault(); carte.classList.add("depot"); } }));
  ["dragleave", "drop"].forEach(t => carte.addEventListener(t, e => { if (t === "drop" || e.target === carte) carte.classList.remove("depot"); }));
  carte.addEventListener("drop", async e => { e.preventDefault(); for (const f of [...(e.dataTransfer?.files || [])]) await joindre(f); });
  $("#ch-ouvrir").onclick = () => { if (CH.selection) ouvrirDiscussion(CH.selection); };
  $("#ch-renommer").onclick = renommerDiscussion; $("#ch-exporter").onclick = exporterDiscussion; $("#ch-supprimer").onclick = supprimerDiscussion;
}
function versLeBasChat(force) { const f = $("#ch-fil"); if (force || CH.collé) f.scrollTop = f.scrollHeight; }
function bulleChat(role, texte) {
  const rang = document.createElement("div"); rang.className = "cm-rang " + role;
  const b = document.createElement("div"); b.className = "cm " + role;
  b.innerHTML = `<div class="cm-nom"><span></span><button type="button" data-copier-msg title="Copier le message">⧉</button></div><div class="cm-corps md"></div>`;
  b.querySelector("span").textContent = role === "user" ? "TOI" : CH.nom.toUpperCase();
  b.querySelector(".cm-corps").innerHTML = rendreMarkdown(texte); imagesIA(b);
  rang.appendChild(b); $("#ch-fil").appendChild(rang); versLeBasChat(true); return b;
}
// ---- Images générées : le jeton est ajouté à l'adresse au moment de l'affichage ----
function imagesIA(racine) {
  const jeton = document.querySelector('meta[name="jarvis-jeton"]').content;
  racine.querySelectorAll("img.img-ia[data-src]").forEach(i => { i.src = i.dataset.src + "?t=" + encodeURIComponent(jeton); i.removeAttribute("data-src"); });
}
// ---- Diagrammes (Mermaid, chargé seulement au premier diagramme, sans Internet) ----
let mermaidPret = null, nDiag = 0;
function chargerMermaid() {
  if (!mermaidPret) mermaidPret = new Promise((ok, ko) => {
    const s = document.createElement("script"); s.src = "vendor/mermaid.min.js";
    s.onload = () => { window.mermaid.initialize({ startOnLoad: false, securityLevel: "strict",
      theme: document.documentElement.dataset.mode === "clair" ? "default" : "dark", fontFamily: "Segoe UI, Arial, sans-serif" }); ok(window.mermaid); };
    s.onerror = () => { mermaidPret = null; ko(new Error("mermaid introuvable")); }; document.head.appendChild(s);
  });
  return mermaidPret;
}
async function dessinerDiagrammes(racine) {
  const blocs = [...(racine || document).querySelectorAll(".bloc.diag:not([data-fait])")];
  if (!blocs.length) return;
  let mm; try { mm = await chargerMermaid(); } catch { return; }
  for (const b of blocs) {
    b.dataset.fait = "1"; const id = "jdiag" + (++nDiag), zone = b.querySelector(".diag-zone");
    try { const { svg } = await mm.render(id, b.querySelector(".diag-code code").textContent); zone.innerHTML = svg; b.classList.add("dessine"); }
    catch (e) { zone.innerHTML = `<div class="diag-err">Diagramme non dessiné (syntaxe à corriger) : demande « corrige le diagramme ». Le code est ci-dessous.</div>`; }
    finally { const tmp = document.getElementById("d" + id); if (tmp && tmp.parentElement === document.body) tmp.remove(); }   // conteneur temporaire de Mermaid seulement
  }
}
// 9.6 : écran d'accueil de la discussion (remplace la bulle de bienvenue) : salutation et raccourcis.
const RACCOURCIS_ACCUEIL = [
  { i: "☀", titre: "Mon briefing", desc: "Météo, agenda et tâches du jour", texte: "Fais-moi le briefing du jour", envoyer: true },
  { i: "◷", titre: "Ma journée", desc: "Ce qui est prévu aujourd'hui", texte: "Qu'est-ce que j'ai de prévu aujourd'hui ?", envoyer: true },
  { i: "◎", titre: "Chercher sur le web", desc: "Une question, des sources", texte: "Cherche sur le web : " },
  { i: "❖", titre: "Réviser un cours", desc: "Explications, quiz, fiches", texte: "Aide-moi à réviser : " },
  { i: "⚕", titre: "Santé de mon PC", desc: "Disque, mémoire, démarrage", texte: "Comment va mon PC ?", envoyer: true },
  { i: "📎", titre: "Analyser un document", desc: "PDF, Word, Excel, images, code", joindre: true },
];
function afficherAccueilChat() {
  const h = new Date().getHours(), salut = h >= 5 && h < 18 ? "Bonjour" : "Bonsoir";
  const rang = document.createElement("div"); rang.className = "cm-rang accueil";
  const bloc = document.createElement("div"); bloc.className = "acc-chat";
  const titre = document.createElement("div"); titre.className = "acc-salut"; titre.textContent = `${salut}. Que puis-je faire pour toi ?`;
  const sous = document.createElement("p"); sous.className = "acc-sous";
  sous.textContent = `Écris à ${CH.nom || "HAPPY"}, parle-lui avec le bouton Vocal, ou glisse des documents ici.`;
  const grille = document.createElement("div"); grille.className = "acc-grille";
  RACCOURCIS_ACCUEIL.forEach(r => {
    const b = document.createElement("button"); b.type = "button"; b.className = "acc-carte";
    const ic = document.createElement("span"); ic.className = "acc-ic"; ic.textContent = r.i;
    const tx = document.createElement("span"); tx.className = "acc-tx";
    const t = document.createElement("b"); t.textContent = r.titre; const s = document.createElement("small"); s.textContent = r.desc;
    tx.append(t, s); b.append(ic, tx);
    b.onclick = () => {
      if (r.joindre) { $("#ch-joindre").click(); return; }
      const champ = $("#ch-champ"); champ.value = r.texte; champ.dispatchEvent(new Event("input"));
      if (r.envoyer) envoyerChat(); else { champ.focus(); champ.setSelectionRange(champ.value.length, champ.value.length); }
    };
    grille.appendChild(b);
  });
  bloc.append(titre, sous, grille); rang.appendChild(bloc); $("#ch-fil").appendChild(rang);
}
function afficherFil(fil) {
  $("#ch-fil").innerHTML = ""; CH.bulle = null;
  if (!fil.length) afficherAccueilChat();
  fil.forEach(m => bulleChat(m.role === "user" ? "user" : "assistant", m.contenu));
  versLeBasChat(true); dessinerDiagrammes($("#ch-fil"));
}
function majJaugeChat() { CH._depasse = majJauge($("#ch-jauge"), CH.base + $("#ch-champ").value.length); }
function appliquerEtatChat(e) {
  CH.id = e.id; CH.base = e.base; CH.pieces = e.pieces || []; M.budget = e.budget || M.budget; CH.nom = e.nom || CH.nom;
  CH.docs = e.documents || []; rafraichirPieces(); rafraichirDocs(); majJaugeChat();
}
async function chargerChat() {
  const e = await api("chat/etat"); if (!e) return;
  appliquerEtatChat(e); if (!CH.enCours) afficherFil(e.fil || []);
}
function rafraichirDocs() {
  const zone = $("#ch-docs"); zone.innerHTML = ""; zone.classList.toggle("cache", !CH.docs.length);
  if (!CH.docs.length) return;
  const t = document.createElement("span"); t.className = "docs-titre"; t.textContent = "📚 Documents de la discussion"; zone.appendChild(t);
  CH.docs.forEach(d => {
    const c = document.createElement("span"); c.className = "chip" + (d.avertissement ? " alerte" : "");
    c.innerHTML = `<em>${d.avertissement ? "⚠" : "📄"}</em><span></span><button type="button" title="Retirer de la discussion">×</button>`;
    c.querySelector("span").textContent = d.nom + (d.pages ? ` · ${d.pages} ${d.format === "pptx" ? "diapos" : "p."}` : "");
    c.title = d.avertissement || "Gardé dans la discussion : sert à toutes les questions suivantes.";
    c.querySelector("button").onclick = async () => { const r = await api("chat/document/retirer", { id: d.id }); if (r && r.ok) appliquerEtatChat(r); else toast((r && r.erreur) || "Impossible.", "alerte"); };
    zone.appendChild(c);
  });
}
function rafraichirPieces() {
  const zone = $("#ch-pieces"); zone.innerHTML = ""; zone.classList.toggle("cache", !CH.pieces.length);
  CH.pieces.forEach(p => {
    const c = document.createElement("span"); c.className = "chip" + (p.avertissement ? " alerte" : ""); c.innerHTML = `<em>${p.avertissement ? "⚠" : p.type === "image" ? "🖼" : "📎"}</em><span></span><button type="button" title="Retirer">×</button>`;
    c.querySelector("span").textContent = p.nom + (p.pages ? ` · ${p.pages} p.` : ""); if (p.avertissement) c.title = p.avertissement;
    c.querySelector("button").onclick = async () => { const r = await api("chat/piece/retirer", { id: p.id }); if (r) { CH.pieces = r.pieces; CH.base = r.base; rafraichirPieces(); majJaugeChat(); } };
    zone.appendChild(c);
  });
}
function lireBase64(f) {
  return new Promise((ok, ko) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1] || ""); r.onerror = ko; r.readAsDataURL(f); });
}
async function joindre(f) {
  if (f.size > 25_000_000) { toast(`« ${f.name} » dépasse 25 Mo.`, "alerte"); return; }
  toast(`Lecture de « ${f.name} »…`, "info");
  const r = await api("chat/piece", { nom: f.name, donnees: await lireBase64(f) });
  if (!r || !r.ok) { toast((r && r.erreur) || "Fichier non joint.", "alerte"); return; }
  CH.pieces = r.pieces; CH.base = r.base; rafraichirPieces(); majJaugeChat();
  const p = (r.pieces || []).find(x => x.nom === f.name); if (p && p.avertissement) toast(`« ${f.name} » : ${p.avertissement}.`, "alerte");
}
async function envoyerChat() {
  if (CH.enCours) return;
  const champ = $("#ch-champ"), message = champ.value.trim();
  if (!message && !CH.pieces.length) return;
  if (!await accepterDepassement(CH._depasse)) return;
  const noms = CH.pieces.map(p => p.nom).join(", ");
  const apercu = (message || "_(fichiers joints)_") + (noms ? `\n\n\`📎 ${noms}\`` : "");
  $$("#ch-fil .accueil").forEach(e => e.remove());                  // l'accueil disparaît
  const bulleUtilisateur = bulleChat("user", apercu);              // afficher la question avant le démarrage du flux IA
  const r = await api("chat/envoyer", { message });
  if (!r || !r.ok) {
    bulleUtilisateur.closest(".cm-rang")?.remove();
    bulleChat("assistant", (r && r.erreur) || "Liaison avec HAPPY impossible.");
    return;
  }
  champ.value = ""; champ.style.height = "auto"; CH.pieces = []; rafraichirPieces();
  CH.collé = true; versLeBasChat(true);
}
function etatChat(m) {
  if (m.phase === "debut") {
    $$("#ch-fil .accueil").forEach(e => e.remove());
    CH.enCours = true; $("#ch-etat").textContent = "HAPPY RÉFLÉCHIT…"; $("#ch-envoyer").classList.add("cache"); $("#ch-stop").classList.remove("cache");
    $("#ch-champ").disabled = true; CH.bulle = bulleChat("assistant", "_…_");
  } else if (m.phase === "morceau") {
    if (!CH.bulle) return; $("#ch-etat").textContent = "HAPPY RÉPOND…";
    CH.bulle.querySelector(".cm-corps").innerHTML = rendreMarkdown(m.texte || "_…_"); versLeBasChat();
  } else {
    CH.enCours = false; $("#ch-etat").textContent = ""; $("#ch-envoyer").classList.remove("cache"); $("#ch-stop").classList.add("cache");
    $("#ch-champ").disabled = false;
    if (!CH.bulle) CH.bulle = bulleChat("assistant", "");
    CH.bulle.querySelector(".cm-corps").innerHTML = rendreMarkdown(m.texte); imagesIA(CH.bulle); dessinerDiagrammes(CH.bulle); CH.bulle = null; versLeBasChat();
    if (C.S.page === "chat") $("#ch-champ").focus(); else toast("La réponse du Chat IA est prête.", "info");
    api("chat/etat").then(e => { if (e) { appliquerEtatChat(e); if (Array.isArray(e.fil)) afficherFil(e.fil); } });
    if (!$("#ch-liste-carte").classList.contains("cache")) rafraichirDiscussions();
  }
}
async function nouvelleDiscussion() {
  if (CH.enCours) return;
  const r = await api("chat/nouvelle", {}); if (!r || !r.ok) { toast((r && r.erreur) || "Impossible.", "alerte"); return; }
  appliquerEtatChat(r); afficherFil([]); CH.selection = null; rafraichirDiscussions(); $("#ch-champ").focus();
}
async function rafraichirDiscussions() {
  const liste = (await api("chat/discussions")) || [], zone = $("#ch-liste"); zone.innerHTML = "";
  if (!liste.length) zone.innerHTML = `<div class="ctx-vide">Aucune discussion enregistrée.</div>`;
  liste.forEach(d => {
    const l = document.createElement("div"); l.className = "disc" + (d.id === CH.id ? " courante" : "") + (d.id === CH.selection ? " sel" : "");
    l.innerHTML = `<b></b><small></small>`; l.querySelector("b").textContent = d.titre; l.querySelector("small").textContent = `${dateCourte(d.modifie)} · ${d.nb_messages} msg`;
    l.onclick = () => { CH.selection = d.id; CH._titre = d.titre; $$("#ch-liste .disc").forEach(x => x.classList.remove("sel")); l.classList.add("sel"); majBoutonsDisc(); };
    l.ondblclick = () => ouvrirDiscussion(d.id); zone.appendChild(l);
  });
  majBoutonsDisc(liste);
}
function majBoutonsDisc() { const a = !!CH.selection; ["#ch-renommer", "#ch-exporter", "#ch-supprimer", "#ch-ouvrir"].forEach(s => $(s).disabled = !a || (CH.enCours && s !== "#ch-exporter")); }
async function ouvrirDiscussion(id) {
  const r = await api("chat/ouvrir", { id }); if (!r || !r.ok) { toast((r && r.erreur) || "Impossible d'ouvrir.", "alerte"); return; }
  appliquerEtatChat(r); afficherFil(r.fil); rafraichirDiscussions();
}
async function renommerDiscussion() {
  if (!CH.selection) return;
  const t = await modale({ titre: "Renommer la discussion", champ: CH._titre || "", corps: "", boutons: [{ lib: "Annuler", valeur: null }, { lib: "Renommer", classe: "primaire", valeur: true }] });
  if (t) { await api("chat/renommer", { id: CH.selection, titre: t }); rafraichirDiscussions(); }
}
async function supprimerDiscussion() {
  if (!CH.selection) return;
  if (!await confirmer("Supprimer la discussion", "Cette discussion sera définitivement supprimée.", "Supprimer", true)) return;
  const r = await api("chat/supprimer", { id: CH.selection }); CH.selection = null;
  if (r && r.ok) { appliquerEtatChat(r); afficherFil(r.fil || []); } rafraichirDiscussions();
}
async function exporterDiscussion() {
  if (!CH.selection) return;
  const r = await api("chat/export?id=" + encodeURIComponent(CH.selection)); if (!r || !r.ok) { toast((r && r.erreur) || "Export impossible.", "erreur"); return; }
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([r.markdown], { type: "text/markdown;charset=utf-8" })); a.download = r.nom;
  document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000); toast("Discussion exportée.", "info");
}

// ============================================================
// OUTILS COMMUNS
// ============================================================
async function copierTexte(t) {
  try { await navigator.clipboard.writeText(t); }
  catch { const a = document.createElement("textarea"); a.value = t; document.body.appendChild(a); a.select(); document.execCommand("copy"); a.remove(); }
}
function delegations() {
  document.addEventListener("click", e => {
    const lien = e.target.closest("a[data-externe]");
    if (lien) { e.preventDefault(); api("lien", { url: lien.getAttribute("href") }); return; }
    const bc = e.target.closest("button[data-copier]");
    if (bc) { const code = bc.closest(".bloc").querySelector("code").textContent; copierTexte(code).then(() => { const t = bc.textContent; bc.textContent = "✓ Copié"; setTimeout(() => bc.textContent = t, 1400); }); return; }
    const bs = e.target.closest("button[data-diag-svg]");
    if (bs) { const svg = bs.closest(".bloc").querySelector(".diag-zone svg");
      if (!svg) { toast("Ce diagramme n'est pas dessiné.", "alerte"); return; }
      // nom du fichier : le titre qui précède le diagramme dans la réponse (« Diagramme de classes »…)
      const blocD = bs.closest(".bloc"), corps = blocD.closest(".cm-corps"); let titre = "";
      if (corps) for (const h of corps.querySelectorAll("h1,h2,h3,h4,h5,h6")) { if (h.compareDocumentPosition(blocD) & Node.DOCUMENT_POSITION_FOLLOWING) titre = h.textContent; }
      titre = (titre || "Diagramme").replace(/^[\d.\s]+/, "").replace(/[^\p{L}\p{N} '-]/gu, " ").replace(/\s+/g, " ").trim().slice(0, 50);
      api("chat/diagramme", { svg: new XMLSerializer().serializeToString(svg), nom: titre }).then(r => toast(r && r.ok ? `Diagramme enregistré : ${r.chemin}` : ((r && r.erreur) || "Enregistrement impossible."), r && r.ok ? "info" : "alerte")); return; }
    const bm = e.target.closest("button[data-copier-msg]");
    if (bm) { const t = bm.closest(".cm").querySelector(".cm-corps").innerText; copierTexte(t).then(() => toast("Message copié.", "info")); }
  });
}

// ============================================================
// API PUBLIQUE
// ============================================================
export async function initCode(ctx) {
  C = ctx;
  const meta = await api("code/meta");
  if (meta && meta.dispo !== false) Object.assign(M, meta);
  else { M.dispo = false; }
  delegations();
  if (!M.dispo) {
    ["atelier", "projets", "chat"].forEach(p => { const s = $("#p-" + p); s.innerHTML = `<div class="carte" style="flex:1;display:grid;place-items:center"><div class="vide">Le module de codage (happy_code.py) est introuvable : cette page est indisponible.</div></div>`; });
    return;
  }
  initAtelier(); initProjets(); initChat(); majDossier();
  initListeProjets({ api, toast, aller: C.aller, modale, choisirDossier, dossierOuvert: prendreDossier, rafraichirEditeur: () => PR.ed.rafraichir() });
  if (M.dossier) afficherArbre();
  // les trois pages existent : on applique ce qui est arrivé pendant le chargement, puis on ouvre la page demandée
  M.pret = true; etatInitialIA(C.ia); M.avant.splice(0).forEach(evenementIA); ouvrirPage(C.S.page);
  if (!M.ia_prete) { /* le message d'indisponibilité est donné par le serveur à la première demande */ }
}
export function evenementIA(m) {
  if (!M.dispo) return;
  if (!M.pret) { M.avant.push(m); return; }
  if (m.k === "atelier") etatAtelier(m); else if (m.k === "projets") etatProjets(m); else if (m.k === "chat") etatChat(m);
}
export function ouvrirPage(page) {
  if (!M.dispo || !M.pret) return;               // pas encore construite : initCode l'ouvrira
  if (page === "chat") { chargerChat(); if (!CH.enCours) setTimeout(() => $("#ch-champ").focus(), 50); }
  if (page === "atelier") setTimeout(() => AT.ed && AT.ed.rafraichir(), 20);
  if (page === "projets") { pageProjets(); setTimeout(() => PR.ed && PR.ed.rafraichir(), 20); }
}
function etatInitialIA(enCours) {
  if (!enCours) return;
  if (enCours.atelier) etatAtelier({ phase: "debut" });
  if (enCours.projets) etatProjets({ phase: "debut" });
  if (enCours.chat) etatChat({ phase: "debut" });
}
export function modaleActive() { return !!document.querySelector(".modale"); }


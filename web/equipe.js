// H.A.P.P.Y. 10.2 -- page « Équipe » : une seule demande, six agents, qui fait quoi en direct, et ce que l'équipe sait.
// Deux vues des mêmes données et des mêmes boutons : la salle de contrôle en 3D (equipe-scene.js) et la vue simple.
// Tout passe par /api/equipe. Le travail continue si la page est fermée : elle ne fait que le montrer.
import { rendreMarkdown } from "./md.js";
import { modale } from "./code.js";

const esc = x => String(x ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const $ = s => document.querySelector(s);
const ETAT_AGENT = { libre: "Libre", travaille: "Au travail", pause: "Attend une IA", oui: "Attend ton accord" };
const ETAT_PARTIE = { attente: "Attend son tour", en_cours: "En cours", ok: "Fait et vérifié", a_verifier: "Fait, à vérifier", echec: "Pas réussi",
  annule: "Arrêté", interrompu: "Interrompu" };
const ETAT_PROJET = { file: "En attente", en_cours: "En cours", fini: "Terminé", partiel: "Terminé en partie", echec: "Pas réussi", annule: "Arrêté", interrompu: "Interrompu" };
const PHASE = { repartition: "HAPPY répartit le travail…", rapport: "HAPPY rédige le rapport…" };
const ACTIFS = ["file", "en_cours"], vivante = x => x.etat === "attente" || x.etat === "en_cours";      // une partie finie ne montre que son résultat
const EXEMPLES = ["Trouve trois idées de sortie ce week-end et prépare un message pour mes amis",
  "Lis mes mails non lus et mets les dates importantes dans mon agenda", "Cherche les nouveautés en cybersécurité et écris une fiche d'une page"];

let etat = null, vu = "", choisi = 0, agentChoisi = "", memoire = false, minuterie = 0, scene = null, sansWebgl = false, options = null;
let simple = false; try { simple = localStorage.getItem("happy_equipe_vue") === "simple"; } catch {}
const boutons = new Map();
const agent = id => (etat?.agents || []).find(a => a.id === id) || { nom: "", couleur: "var(--muted)" };
const pastille = (a, classe = "") => `<span class="eq-rond ${classe}" style="--c:${esc(a.couleur)}" aria-hidden="true">${esc((a.nom || "?")[0])}</span>`;

const bilan = a => { const n = a.bilan.ok + a.bilan.a_verifier + a.bilan.echec; return `${n ? `${a.bilan.ok} sur ${n} vérifiés` : "Pas encore de travail"}${a.bilan.echec ? ` · ${a.bilan.echec} pas réussi` : ""}`; };
/** Un bouton par agent, gardé d'un rafraîchissement à l'autre : la 3D le déplace, la vue simple le range. */
function etiquettes() {
  for (const a of etat.agents) {
    let b = boutons.get(a.id);
    if (!b?.isConnected) { b = document.createElement("button"); b.type = "button"; b.dataset.agent = a.id; b.style.setProperty("--c", a.couleur); $("#eq-agents").append(b); boutons.set(a.id, b); }
    b.className = `eq-agent ${a.etat}`; b.setAttribute("aria-pressed", agentChoisi === a.id);
    b.innerHTML = `<b translate="no">${esc(a.nom)}</b><span>${esc(a.metier)}</span>${a.ia || a.prevue ? `<span class="eq-ia" translate="no">${esc(a.ia || a.prevue)}</span>` : ""}${a.duo ? `<span class="eq-second" translate="no">+ ${esc(a.duo.nom)} <i>${esc(a.duo.ia)}</i></span>` : ""}${a.etat === "libre" ? "" : `<span class="eq-etat">${ETAT_AGENT[a.etat] || ""}</span>`}<span class="eq-fait">${a.etat === "travaille" ? esc(a.etape || "") : ""}</span>`;
  }
}

function accords() {
  return etat.agents.filter(a => a.question).map(a => `<div class="eq-accord" style="--c:${esc(a.couleur)}" role="alert">${pastille(a)}
    <p><b>${esc(a.nom)} demande ton accord</b><span>${esc(a.question.libelle)}</span></p>
    <div class="mia-actions"><button class="btn primaire" type="button" data-oui="1" data-id="${a.question.id}">Oui</button><button class="btn" type="button" data-oui="0" data-id="${a.question.id}">Non</button></div></div>`).join("");
}

function projet(p) {
  if (!p) return "";
  const parties = p.parties.map((x, i) => {
    const a = agent(x.agent), avant = (x.apres || []).map(n => agent(p.parties[n - 1]?.agent).nom).filter(Boolean);
    return `<li class="eq-partie ${esc(x.etat)}" style="--c:${esc(a.couleur)}">${pastille(a)}
      <div><p><b>${esc(a.nom)}</b><span class="eq-tag">${x.etat === "en_cours" && x.attend_ia ? "Attend une IA" : ETAT_PARTIE[x.etat] || ""}</span></p>
        ${x.resume && !vivante(x) ? `<p class="eq-resume">${esc(x.resume)}</p>` : `<p class="eq-consigne">${esc(x.consigne)}</p>`}
        <small>${(vivante(x) ? [x.ia ? `Avec ${esc(x.ia)}` : "", x.relais ? (x.relais > 1 ? `${x.relais} changements d'IA` : "1 changement d'IA") : "", avant.length && x.etat === "attente" ? `Après ${esc(avant.join(", "))}` : ""] : [x.ia ? `Avec ${esc(x.ia)}` : ""]).concat(x.duo?.ok ? `En binôme avec ${esc(x.duo.nom)} (${esc(x.duo.ia)})` : []).filter(Boolean).map(t => `<span>${t}</span>`).join("")}</small></div></li>`;
  }).join("");
  const actif = ACTIFS.includes(p.etat);
  return `<div class="eq-projet"><div class="mia-tete"><div class="mia-nom"><b translate="no">${esc(p.titre)}</b><small>${actif && PHASE[p.phase] ? PHASE[p.phase] : ETAT_PROJET[p.etat] || ""}</small></div>
      <div class="mia-actions">${p.rapport ? `<button class="btn primaire" type="button" data-rapport="${p.id}">Lire le rapport</button>` : ""}${actif ? `<button class="btn" type="button" data-arreter>Arrêter</button>` : ""}</div></div>
    ${p.resume && !actif ? `<p class="eq-conclusion" translate="no">${esc(p.resume)}</p>` : ""}
    ${parties ? `<ol class="eq-parties">${parties}</ol>` : ""}</div>`;
}

/** Le panneau de droite : l'agent touché, ou toute la mémoire commune. */
function cerveau() {
  const a = etat.agents.find(x => x.id === agentChoisi), partie = a && courant()?.parties.filter(x => x.agent === a.id) || [];
  const pages = etat.cerveau.map(p => ({ ...p, faits: p.faits.filter(f => !a || f.agent === a.id) })).filter(p => p.faits.length);
  const liste = pages.map(p => `<details class="eq-page"><summary><b translate="no">${esc(p.titre)}</b><small>${p.faits.length > 1 ? `${p.faits.length} faits` : "1 fait"}</small></summary>
      <ul>${p.faits.map(f => `<li style="--c:${esc(agent(f.agent).couleur)}" translate="no">${esc(f.texte)}</li>`).join("")}</ul>
      <button class="btn" type="button" data-oublier="${esc(p.id)}">Oublier cette page</button></details>`).join("");
  const fermer = `<button class="btn pt" type="button" data-fermer>Fermer</button>`;
  if (a) return `<div class="eq-fiche" style="--c:${esc(a.couleur)}">${pastille(a)}<div><b translate="no">${esc(a.nom)}</b><small>${esc(a.metier)}</small></div>${fermer}</div>
    <p class="eq-ligne"><span>${ETAT_AGENT[a.etat] || ""}</span>${a.etat === "travaille" && a.etape ? esc(a.etape) : ""}</p>
    ${partie.map(x => `<p class="eq-ligne"><span>${ETAT_PARTIE[x.etat] || ""}</span>${esc(x.consigne)}</p>`).join("")}
    ${a.ia || a.prevue ? `<p class="eq-ligne"><span>Son IA</span>${esc(a.ia || a.prevue)}</p>` : ""}
    ${a.duo ? `<p class="eq-ligne"><span>Son coéquipier</span><b translate="no">${esc(a.duo.nom)} · ${esc(a.duo.ia)}</b></p><p class="mia-texte">${a.ensemble ? "Ils travaillent en même temps, puis comparent et gardent le meilleur." : "Le coéquipier lit et prépare, un seul agit : rien n'est fait en double."}</p>` : ""}
    ${a.reserve.length ? `<p class="eq-ligne"><span>En réserve</span>${esc(a.reserve.join(", "))}</p>` : ""}<p class="eq-ligne"><span>Son bilan</span>${bilan(a)}</p>
    ${liste ? `<h3 class="si-titre">Ce qu'il sait</h3>${liste}` : ""}`;
  return `<div class="eq-fiche"><div style="grid-column: 1 / 3"><b>Ce que l'équipe sait</b></div>${fermer}</div>
    <p class="mia-texte">${etat.cerveau.length ? "Seuls les faits vérifiés entrent ici. Les agents les relisent avant de travailler. Touche un agent pour voir les siens." : "Vide pour l'instant. Les faits que tes agents vérifient viendront ici, et ils les reliront avant de travailler."}</p>${liste}`;
}

function anciens() {
  const autres = etat.projets.filter(p => p.id !== courant()?.id);
  return autres.length ? `<h3 class="si-titre">Autres demandes</h3><div class="eq-anciens">${autres.map(p => `<button type="button" data-projet="${p.id}"><b translate="no">${esc(p.titre)}</b><small>${ETAT_PROJET[p.etat] || ""}</small></button>`).join("")}</div>` : "";
}

const courant = () => etat.projets.find(p => p.id === choisi) || etat.projets.find(p => p.etat === "en_cours") || etat.projets[0];

/** Ce que la scène doit montrer, tiré de l'état réel : rien n'y bouge « pour faire joli » en laissant croire à un travail. */
function versScene(p) {
  const parties = p?.parties || [], fait = x => x.etat === "ok" || x.etat === "a_verifier";
  return {
    agents: etat.agents.map(a => { const l = parties.filter(x => x.agent === a.id); return { id: a.id, couleur: a.couleur, ia: a.ia, etat: a.etat, duo: !!a.duo, second: !!a.duo?.travaille, avance: l.length ? l.filter(fait).length / l.length : 0, ton: l.some(x => x.etat === "echec") ? "echec" : "" }; }),
    phase: p && ACTIFS.includes(p.etat) && p.phase !== "travail" ? p.phase : "", retour: parties.filter(fait).map(x => x.agent),
    passages: parties.flatMap(x => (x.apres || []).map(n => ({ de: parties[n - 1]?.agent, vers: x.agent, vif: x.etat === "en_cours" }))),
    faits: etat.cerveau.flatMap(c => c.faits.map(f => f.agent)).reverse(),
  };
}

function placerPanneaux() {
  const salle = $("#p-equipe .eq-salle"), l = salle.clientWidth, large = l > 0 && !matchMedia("(max-width: 860px)").matches, pris = e => e.hidden || !large ? 0 : e.offsetWidth + 14;
  const g = pris($("#eq-projet")), d = pris($("#eq-cerveau"));
  scene?.reserver(g, d, large ? 40 : 30, large ? $(".eq-commande").offsetHeight + (etat?.duo ? 50 : 34) : 30);
}

/** `si` changé seulement : réécrire un panneau identique ferait perdre le défilement et le bouton sous la souris. */
const poser = (e, html) => { if (e._html !== html) { e._html = html; e.innerHTML = html; return true; } return false; };

function rendre(o) {
  const p = courant(), droite = $("#eq-cerveau"), ouvert = memoire || !!agentChoisi;
  etiquettes(); poser($("#eq-accords"), accords());
  $("#eq-projet").hidden = !p; poser($("#eq-projet"), projet(p) + anciens());
  poser($("#eq-idees"), p ? "" : EXEMPLES.map(e => `<button class="btn" type="button" data-exemple>${esc(e)}</button>`).join(""));
  const ouverts = new Set([...droite.querySelectorAll("details[open] [data-oublier]")].map(b => b.dataset.oublier));
  droite.hidden = !ouvert; droite.style.setProperty("--c", agentChoisi ? agent(agentChoisi).couleur : "var(--gold)");
  if (poser(droite, ouvert ? cerveau() : "")) droite.querySelectorAll("details").forEach(d => { d.open = ouverts.has(d.querySelector("[data-oublier]").dataset.oublier); });
  $("#eq-memoire").setAttribute("aria-pressed", memoire);
  const actifs = etat.agents.filter(a => a.etat === "travaille" || a.etat === "pause").length;
  $("#eq-resume").textContent = actifs ? `${actifs} au travail` : "";
  const duo = $("#eq-duo"); duo.hidden = etat.ias.length < 2; duo.setAttribute("aria-pressed", etat.duo); duo.textContent = etat.duo ? "Binômes activés" : "Binômes";
  $("#eq-ias").textContent = etat.ias.length > 1 ? `${etat.ias.length} IA disponibles. Chaque agent a la sienne ; si elle tombe, une autre prend le relais.`
    : etat.ias.length ? "Une seule IA disponible : les agents passent chacun leur tour. Connectes-en d'autres dans « Mes IA » pour aller plus vite."
    : "Aucune IA disponible pour l'instant. Connecte-en une dans « Mes IA ».";
  scene?.maj(versScene(p)); scene?.choisir(agentChoisi); placerPanneaux();
}

function choisirAgent(id, basculer = true) {
  if (id === "coeur") { memoire = !(memoire && !agentChoisi); agentChoisi = ""; } else { agentChoisi = basculer && agentChoisi === id ? "" : id; memoire = false; }
  if (etat) rendre(options);
}

/** Passe d'une vue à l'autre. La 3D n'est chargée que si elle sert ; sans carte graphique utilisable, la vue simple prend le relais. */
async function montrerVue() {
  const salle = $("#p-equipe .eq-salle"), b = $("#eq-vue");
  b.hidden = sansWebgl; b.textContent = simple ? "Vue 3D" : "Vue simple";
  salle.classList.toggle("eq-3d", !simple && !sansWebgl);
  if (simple || sansWebgl) { scene?.activer(false); return; }
  if (!scene) {
    try {
      const { SceneEquipe } = await import("./equipe-scene.js");
      scene ||= new SceneEquipe($("#eq-scene"), {
        placer: (id, x, y, dessus, vue) => { const e = boutons.get(id); if (e) { e.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) translate(-50%, ${dessus ? -100 : 0}%)`; e.style.opacity = vue.toFixed(2); } },
        choisir: id => choisirAgent(id, false), visible: () => !simple && !sansWebgl && options.visible(),
        perdu: () => { sansWebgl = true; scene = null; montrerVue(); },
      });
    } catch (e) { console.warn("Équipe en 3D indisponible :", e?.message); sansWebgl = true; return montrerVue(); }
    if (etat) rendre(options);
  }
  scene.activer(!simple && options.visible()); placerPanneaux();
}

async function actualiser(o) {
  const r = await o.api("equipe");
  if (!r || !$("#eq-agents")) return;
  if (!r.dispo) { $("#eq-ias").textContent = "L'équipe n'est pas disponible dans cette version."; return; }
  const texte = JSON.stringify(r);
  if (texte === vu) return;
  etat = r; vu = texte; rendre(o); if (scene) scene.activer(!simple && o.visible());
}

export function chargerEquipe(o) {
  options = o;
  const page = $("#p-equipe"), champ = $("#eq-champ"), dire = t => { const m = $("#eq-msg"); m.textContent = t || ""; clearTimeout(m._fin); if (t) m._fin = setTimeout(() => { m.textContent = ""; }, 9000); };
  const agir = async (action, valeur) => { const r = await o.api("equipe", { action, valeur }); vu = ""; await actualiser(o); return r || { ok: false, message: "Erreur." }; };
  const confier = async () => {
    const t = champ.value.trim(); if (!t) { champ.focus(); return; }
    dire(""); choisi = 0;
    const r = await agir("confier", t);
    dire(r.message); if (r.ok) champ.value = "";
  };
  $("#eq-go").onclick = confier;
  champ.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); confier(); } };
  $("#eq-duo").onclick = () => agir("duo", !etat?.duo);
  $("#eq-memoire").onclick = () => choisirAgent("coeur");
  $("#eq-vue").onclick = () => { simple = !simple; try { localStorage.setItem("happy_equipe_vue", simple ? "simple" : "3d"); } catch {} montrerVue(); };
  page.onkeydown = e => { if (e.key === "Escape" && (agentChoisi || memoire)) { e.stopPropagation(); fermer(); } };
  const fermer = () => { const b = boutons.get(agentChoisi) || $("#eq-memoire"); memoire = false; choisirAgent("", false); b.focus(); };
  page.onclick = async e => {
    const b = e.target.closest("[data-oui],[data-exemple],[data-rapport],[data-arreter],[data-projet],[data-oublier],[data-agent],[data-fermer]"); if (!b) return;
    const d = b.dataset;
    if (d.exemple !== undefined) { champ.value = b.textContent; champ.focus(); }
    else if (d.agent) choisirAgent(d.agent);
    else if (d.fermer !== undefined) fermer();
    else if (d.projet) { choisi = +d.projet; rendre(o); }
    else if (d.oui) { b.disabled = true; dire((await agir("repondre", { id: d.id === "edge" ? d.id : +d.id, oui: d.oui === "1" })).message); }
    else if (d.arreter !== undefined) { b.disabled = true; dire((await agir("arreter")).message); }
    else if (d.oublier) { if (d.sur) dire((await agir("oublier", d.oublier)).message); else { d.sur = "1"; b.textContent = "Oui, oublier"; } }
    else if (d.rapport) {
      const r = await o.api("equipe", { action: "rapport", valeur: +d.rapport }); if (!r || !r.rapport) return;
      const corps = document.createElement("div"); corps.className = "md"; corps.setAttribute("translate", "no"); corps.innerHTML = rendreMarkdown(r.rapport); modale({ titre: r.titre, corps, large: true, boutons: [{ lib: "Fermer", classe: "primaire", valeur: null }] });
    }
  };
  const suivre = () => {
    clearInterval(minuterie); if (!o.visible()) return;
    vu = ""; actualiser(o); montrerVue();
    minuterie = setInterval(() => { if (o.visible()) actualiser(o); else clearInterval(minuterie); }, 1500);
  };
  if (!page.dataset.suivi) { page.dataset.suivi = "1"; document.addEventListener("visibilitychange", suivre); new ResizeObserver(placerPanneaux).observe(page); }
  suivre();
}

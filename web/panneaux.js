// Panneaux holographiques de la conversation (coque) : ce que HAPPY consulte VRAIMENT pendant qu'il répond.
// Chaque outil appelé par l'IA ouvre un panneau sur un côté de l'écran (« Météo », « Agenda »…) : il se remplit
// avec le vrai résultat de l'outil, le chiffre principal mis en avant, puis s'efface à la question suivante.
// Rien n'est inventé : pas d'outil -> pas de panneau ; un outil en échec -> panneau rouge avec son vrai message.
// Données : événements « outil » du serveur (happy_conversation._panneau), phase "debut" puis "fin".

const SUJETS = [
  [/meteo|prevision/, "Météo", "☁"], [/agenda|evenement|rendez/, "Agenda", "◷"], [/tache/, "Tâches", "☑"],
  [/note/, "Notes", "✎"], [/course/, "Courses", "⊕"], [/rechercher_web|recherche|actualite|wiki/, "Recherche", "⌕"],
  [/mail|gmail/, "Mails", "✉"], [/souvenir|retenir|memoire|oublier/, "Mémoire", "◈"],
  [/diagnostic|batterie|systeme|processus|disque|docteur/, "PC", "▣"], [/minuteur|alarme|reveil/, "Minuteur", "⏱"],
  [/devise|convert/, "Conversion", "⇄"], [/spotify|musique|media|volume/, "Musique", "♪"],
  [/fichier|document|dossier|pdf/, "Documents", "▤"], [/heure|date/, "Heure", "◔"], [/domotique|maison|lumiere/, "Maison", "⌂"],
  [/revision|quiz|carte/, "Révision", "✦"], [/image|dessin/, "Image", "◐"], [/mcp/, "Outil externe", "⬡"],
];
const sujet = nom => { const n = String(nom || "").toLowerCase(); const s = SUJETS.find(([re]) => re.test(n)); return s ? [s[1], s[2]] : ["Action", "◆"]; };
const echapper = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
// premier vrai chiffre du résultat, avec son unité (12 °C, 3 tâches, 45 %, 14:30, 1 234,50 €)
const RE_CHIFFRE = /(\d{1,2}[:h]\d{2}|-?\d[\d\s\u202f.,]*\d|\d)\s?(°C|°|%|€|\$|km\/h|km|Mo|Go|ms|min|h\b|[a-zà-ÿ]{2,12})?/i;

let racine = null, cotes = null, n = 0, enCours = new Map();

function construire(conteneur) {
  racine = document.createElement("div");
  racine.id = "cq-panneaux"; racine.setAttribute("aria-hidden", "true");
  racine.innerHTML = `<div class="cq-pn-col g"></div><div class="cq-pn-col d"></div>`;
  conteneur.appendChild(racine);
  cotes = [racine.querySelector(".g"), racine.querySelector(".d")];
}

function lignes(texte) {
  return String(texte || "").replace(/\*\*|__|`/g, "").split(/\n+|(?<=[.;])\s+(?=[A-ZÀ-Ý•\-])/)
    .map(l => l.replace(/^[\s•\-–*]+/, "").trim()).filter(Boolean).slice(0, 5);
}

function ouvrir(m) {
  const [titre, ic] = sujet(m.nom);
  const p = document.createElement("section");
  p.className = "cq-pn cq-cadre attente";
  p.innerHTML = `<header><i>${ic}</i><h4>${echapper(titre)}</h4><span class="cq-pn-etat">en cours</span></header>
    <div class="cq-pn-scan"><i></i></div><div class="cq-pn-corps"></div><footer>${echapper(String(m.nom || "").replace(/_/g, " "))}</footer>`;
  const col = cotes[n++ % 2];
  col.prepend(p);
  while (col.children.length > 3) col.lastChild.remove();
  enCours.set(m.id, p);
  return p;
}

function remplir(m) {
  const p = enCours.get(m.id) || ouvrir(m);
  enCours.delete(m.id);
  p.classList.remove("attente"); p.classList.add(m.ok ? "ok" : "ko");
  p.querySelector(".cq-pn-etat").textContent = (m.ok ? "✓ " : "✕ ") + (m.ms >= 1000 ? (m.ms / 1000).toFixed(1) + " s" : (m.ms | 0) + " ms");
  const ls = lignes(m.extrait);
  const corps = p.querySelector(".cq-pn-corps");
  const c = m.ok && ls.length ? RE_CHIFFRE.exec(ls.join(" ")) : null;
  const unite = c && !/[:h]\d{2}$/.test(c[1]) ? (c[2] || "") : "";    // une heure (08:30) n'a pas d'unité
  corps.innerHTML = (c ? `<b class="cq-pn-grand">${echapper(c[1].trim())}<small>${echapper(unite)}</small></b>` : "")
    + `<ul>${(ls.length ? ls : [m.ok ? "Fait." : "Aucun résultat."]).map((l, k) => `<li style="--k:${k}">${echapper(l.length > 140 ? l.slice(0, 139) + "…" : l)}</li>`).join("")}</ul>`;
}

function effacer() {
  if (!racine) return;
  for (const p of racine.querySelectorAll(".cq-pn")) { p.classList.add("part"); setTimeout(() => p.remove(), 500); }
  enCours.clear();
}

export function brancherPanneaux(conteneur) {
  if (!racine) construire(conteneur);
  document.addEventListener("happy:flux", ({ detail: m }) => {
    if (!m) return;
    if (m.type === "outil") { if (m.phase === "debut") ouvrir(m); else if (m.phase === "fin") remplir(m); }
    else if (m.type === "message" && (m.message || m).role === "toi") effacer();
    else if (m.type === "effacer") effacer();
  });
}

// pour l'aperçu et les tests : rejoue un événement comme s'il venait du serveur
export const _evenement = m => (m.phase === "debut" ? ouvrir(m) : remplir(m));

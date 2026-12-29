// H.A.P.P.Y. 10.4 — la page Réglages : des sections repliées, et une recherche qui ouvre la bonne.
// Chaque section est un <details class="rg-pli"> de index.html ; `data-mots` ajoute les mots que quelqu'un pourrait taper.
const $ = s => document.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const simple = t => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ");
const DEMENAGES = { couts: ["systeme", "#rg-couts"], evolution: ["systeme", "#rg-evolution"] };   // anciens onglets, devenus des sections

const contient = (texte, mots) => { const t = " " + simple(texte); return mots.every(m => t.includes(" " + m)); };   // au début d'un mot : « clé » ne trouve pas « déclencher »

/** Où est un onglet, même s'il a déménagé : [onglet, section à ouvrir]. */
export function trouver(nom, cible) {
  const [onglet, section] = DEMENAGES[nom] || [nom, null];
  return [$(`.rg-onglets [data-rg="${onglet}"]`) ? onglet : "general", cible || section];
}

/** Ouvre la section qui contient `cible`, et y va. */
export function montrer(cible) {
  const e = cible && $(cible); if (!e) return;
  for (let p = e.closest("details"); p; p = p.parentElement.closest("details")) p.open = true;
  (e.closest(".rg-pli") || e).scrollIntoView({ block: "start" });
}

/** La pastille « Connecté » d'une section repliée. */
export function connecte(section, oui) { const e = $(`#rg-${section} .rg-etat`); if (e) e.hidden = !oui; }

export const ouverte = section => { const e = $(`#rg-${section}`); return !!e && e.open && e.checkVisibility(); };

// Ce qui compte pour trouver une section : 3 son titre, 2 le nom d'un réglage, 1 une explication
function note(pli, mots) {
  const textes = [(pli.querySelector("h3")?.textContent || "") + " " + (pli.dataset.mots || ""),
    (pli.querySelector("small")?.textContent || "") + " " + $$(".bascule > span, .bascule > label, .btn, h4, option", pli).map(e => e.textContent).join(" "),
    pli.textContent];
  let vu = "";
  for (let i = 0; i < 3; i++) { vu += " " + textes[i]; if (contient(vu, mots)) return 3 - i; }
  return 0;
}

function chercher(texte) {
  const mots = simple(texte).trim().split(" ").filter(Boolean), corps = $("#p-reglages .rg-corps"), actif = mots.length > 0;
  corps.classList.toggle("cherche", actif); $(".rg-onglets").classList.toggle("cherche", actif); $("#rg-rien").hidden = true;
  $$(".trouve", corps).forEach(e => e.classList.remove("trouve"));
  const ailleurs = $$(".rg-lien", corps).filter(l => !(l.hidden = !actif || !contient(l.dataset.mots + " " + l.textContent, mots)));   // rangé sur une autre page
  const plis = $$(".rg-pli, .rg-fixe", corps), volets = $$(".rg-vol", corps);
  if (!actif) { [...plis, ...volets].forEach(p => p.classList.remove("hors")); return; }
  const notes = plis.map(p => p.hidden ? 0 : note(p, mots));
  const seuil = Math.min(2, Math.max(...notes));                          // les explications, seulement si rien d'autre ne correspond
  let seule = null, nb = 0;
  plis.forEach((p, i) => { const oui = seuil > 0 && notes[i] >= seuil; p.classList.toggle("hors", !oui); if (oui) { nb++; seule = p; } });
  $$(".rg-avance", corps).forEach(d => { const oui = !!d.querySelector(".rg-pli:not(.hors)"); d.classList.toggle("vide", !oui); if (oui) d.open = true; });
  volets.forEach(v => v.classList.toggle("hors", !v.querySelector(".rg-pli:not(.hors), .rg-fixe:not(.hors)")));
  $$(".rg-pli:not(.hors) .bascule", corps).forEach(b => {
    if (!contient(b.textContent, mots)) return;
    b.classList.add("trouve"); const d = b.closest("details"); if (!d.matches(".rg-pli")) d.open = true;
  });
  if (nb === 1 && seule.matches("details")) seule.open = true;
  $("#rg-rien").hidden = nb + ailleurs.length > 0; corps.scrollTop = 0;
}
export function viderRecherche() { const c = $("#rg-cherche"); if (c && c.value) { c.value = ""; chercher(""); } }

export function initPagesReglages(quandOuvre) {
  const c = $("#rg-cherche");
  c.oninput = () => chercher(c.value);
  c.onkeydown = e => { if (e.key === "Escape" && c.value) { e.stopPropagation(); e.preventDefault(); viderRecherche(); } };
  $$(".rg-lien").forEach(l => l.onclick = () => { viderRecherche(); window.HAPPY.aller(l.dataset.page); });
  $$(".rg-pli").forEach(p => p.addEventListener("toggle", () => { if (p.open) quandOuvre(p.id.slice(3)); }));
}

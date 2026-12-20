// L'anneau du jour, autour du noyau (page Conversation, au repos).
// C'est le même anneau que le briefing, en version calme : la journée réelle (cours en cyan, agenda en or),
// une graduation toutes les heures, l'heure du PC en trait rouge. Sous le noyau, une seule ligne dit la prochaine
// chose utile (cours en cours, cours suivant, vacances, devoirs à rendre). Données : happy_emploi « apercu ».
// Rien n'est inventé : sans emploi du temps, l'anneau ne montre que l'heure ; une journée vide reste vide.

const deux = n => String(n).padStart(2, "0");
const hm = iso => iso ? iso.slice(11, 16) : "";
const minutesDe = iso => { const [h, m] = hm(iso).split(":").map(Number); return h * 60 + m; };
const echapper = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const heureFr = m => `${Math.floor(m / 60)} h${m % 60 ? " " + deux(m % 60) : ""}`;

const SWEEP = 270, R = 138;
const pt = (deg, r) => { const t = (deg - 90) * Math.PI / 180; return [Math.cos(t) * r, Math.sin(t) * r]; };
function arc(a0, a1, r) {
  const [x0, y0] = pt(a0, r), [x1, y1] = pt(a1, r);
  return `M${x0.toFixed(1)} ${y0.toFixed(1)} A${r} ${r} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${x1.toFixed(1)} ${y1.toFixed(1)}`;
}

function echelle(d) {
  const h0 = d ? d.debut_h : 8, h1 = d ? Math.max(d.fin_h, h0 + 1) : 20;
  const ax0 = h0 * 60, ax1 = h1 * 60;
  return { h0, h1, ax0, ax1, angle: m => -SWEEP / 2 + (Math.max(ax0, Math.min(ax1, m)) - ax0) / (ax1 - ax0) * SWEEP };
}

/** SVG de l'anneau pour la journée `d` (résultat de happy_emploi.journee) ou null (heure seule). */
export function svgAnneau(d, maintenant = new Date()) {
  const E = echelle(d), aujourdhui = d && d.jour === `${maintenant.getFullYear()}-${deux(maintenant.getMonth() + 1)}-${deux(maintenant.getDate())}`;
  const traits = [];
  for (let h = E.h0; h <= E.h1; h++) {
    const g = E.angle(h * 60), long = h % 2 === 0, [x0, y0] = pt(g, R + 7), [x1, y1] = pt(g, R + (long ? 13 : 10));
    traits.push(`<line x1="${x0.toFixed(1)}" y1="${y0.toFixed(1)}" x2="${x1.toFixed(1)}" y2="${y1.toFixed(1)}"/>`);
    if (long) { const [tx, ty] = pt(g, R + 23); traits.push(`<text x="${tx.toFixed(1)}" y="${(ty + 3).toFixed(1)}">${deux(h)}</text>`); }
  }
  const arcs = (d ? d.elements : []).filter(e => !e.journee && aujourdhui).map((e, i) => {
    const a = minutesDe(e.debut), b = e.fin ? (minutesDe(e.fin) || 24 * 60) : a;
    const a0 = E.angle(a), a1 = b > a ? E.angle(b) : a0 + 1.5;
    const r = e.genre === "cours" ? R : R - 7;
    return `<path class="an-arc ${e.genre === "cours" ? "cours" : "agenda"}${e.annule ? " annule" : ""}" style="--i:${i}" pathLength="100" d="${arc(a0, Math.max(a1 - .8, a0 + 1), r)}"><title>${echapper(e.titre)} ${hm(e.debut)}${e.fin ? "–" + hm(e.fin) : ""}</title></path>`;
  }).join("");
  const m = maintenant.getHours() * 60 + maintenant.getMinutes();
  const dedans = m >= E.ax0 && m <= E.ax1;
  const g = E.angle(m), [nx0, ny0] = pt(g, R - 12), [nx1, ny1] = pt(g, R + 15);
  const aiguille = dedans ? `<line class="an-maint" x1="${nx0.toFixed(1)}" y1="${ny0.toFixed(1)}" x2="${nx1.toFixed(1)}" y2="${ny1.toFixed(1)}"/>` : "";
  return `<svg viewBox="-170 -170 340 340" aria-hidden="true">
    <path class="an-rail" d="${arc(-SWEEP / 2, SWEEP / 2, R)}"/>
    <g class="an-grad">${traits.join("")}</g>${arcs}${aiguille}</svg>`;
}

/** La ligne sous le noyau : la prochaine chose utile, ou "" (rien de vrai à dire). */
export function apercu(d, maintenant = new Date()) {
  if (!d) return "";
  const m = maintenant.getHours() * 60 + maintenant.getMinutes();
  const aujourdhui = d.jour === `${maintenant.getFullYear()}-${deux(maintenant.getMonth() + 1)}-${deux(maintenant.getDate())}`;
  const cours = aujourdhui ? d.elements.filter(e => !e.journee && !e.annule).map(e => ({ ...e, a: minutesDe(e.debut), b: e.fin ? minutesDe(e.fin) : minutesDe(e.debut) })) : [];
  const lieu = e => e.lieu ? ` · ${e.lieu}` : "";
  const enCours = cours.find(e => e.a <= m && m < e.b);
  if (enCours) return `En cours : ${enCours.titre} jusqu'à ${heureFr(enCours.b)}${lieu(enCours)}`;
  const suite = cours.filter(e => e.a > m).sort((x, y) => x.a - y.a)[0];
  if (suite) return `Ensuite : ${suite.titre} à ${heureFr(suite.a)}${lieu(suite)}`;
  if (d.vacances) return `Vacances jusqu'au ${d.vacances.reprise.split(" · ")[0]}`;
  const s = d.devoirs_suite;
  if (s && s.nb) return `À rendre ${s.quand} : ${s.nb} devoir${s.nb > 1 ? "s" : ""}`;
  const pc = d.prochain_cours;
  if (pc) return `Prochain cours : ${pc.titre}, ${pc.quand}`;
  return "";
}

// H.A.P.P.Y. -- le journal des actions, deuxième onglet du panneau « Activité ». Les lignes viennent de /api/journal (sur ce PC).
const esc = x => String(x ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const STATUT = { fait: "Fait", refuse: "Refusé", attente: "Attend ton oui", echec: "Échec" };
const CANAL = { pc: "", telephone: "Téléphone", fond: "Tâche de fond" };
const FILTRES = [["", "Tout"], ["echec", "Échecs"], ["refuse", "Refusés"], ["telephone", "Téléphone"]];

export function monterJournal(H, zone) {
  let lignes = [], filtre = "", info = {};
  zone.innerHTML = `<div class="jr-filtres" role="group" aria-label="Filtrer le journal">${FILTRES.map(([v, t]) => `<button type="button" data-f="${v}" aria-pressed="${!v}">${t}</button>`).join("")}</div>
    <div class="jr-liste" tabindex="0" role="log" aria-label="Journal des actions"></div>
    <p class="jr-note"></p><div class="jr-pied"><button type="button" class="cq-lien" data-a="effacer">Effacer le journal</button></div>`;
  const $ = s => zone.querySelector(s);
  const locale = () => window.HappyLangue.locale();
  const jour = t => {
    const d = new Date(t * 1000), auj = new Date(), hier = new Date(); hier.setDate(auj.getDate() - 1);
    if (d.toDateString() === auj.toDateString()) return "Aujourd'hui";
    return d.toDateString() === hier.toDateString() ? "Hier" : d.toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" });
  };
  function rendre() {
    const vues = lignes.filter(l => !filtre || l.statut === filtre || l.canal === filtre);
    let dernier = "";
    $(".jr-liste").innerHTML = vues.map(l => {
      const j = jour(l.t), titre = j === dernier ? "" : `<h5>${esc(j)}</h5>`; dernier = j;
      const h = new Date(l.t * 1000).toLocaleTimeString(locale(), { hour: "2-digit", minute: "2-digit" });
      return `${titre}<div class="jr-ligne ${esc(l.statut)}"><time>${h}</time><div><b>${esc(l.quoi)}</b>${l.detail ? `<em>${esc(l.detail)}</em>` : ""}</div>
        <span>${STATUT[l.statut] || ""}${CANAL[l.canal] ? `<small>${CANAL[l.canal]}</small>` : ""}</span></div>`;
    }).join("") || `<p class="jr-vide">${filtre ? "Rien de ce genre dans le journal." : "Rien pour l'instant. Chaque action de HAPPY s'écrira ici."}</p>`;
    $(".jr-note").textContent = `Gardé sur ce PC pendant ${info.jours || 90} jours. Aucune clé ni aucun mot de passe n'y est écrit.`;
  }
  async function charger() {
    const r = await H.api("journal");
    if (!r || r.dispo === false) { $(".jr-liste").textContent = "Module absent de cette version."; return; }
    info = r; lignes = r.lignes; rendre();
  }
  zone.addEventListener("click", async e => {
    const f = e.target.closest("[data-f]");
    if (f) {
      filtre = f.dataset.f;
      zone.querySelectorAll("[data-f]").forEach(b => b.setAttribute("aria-pressed", String(b === f)));
      return rendre();
    }
    const b = e.target.closest('[data-a="effacer"]'); if (!b) return;
    if (!b.dataset.sur) {                                  // deuxième clic demandé : l'effacement ne se rattrape pas
      b.dataset.sur = "1"; b.textContent = "Clique encore pour tout effacer";
      setTimeout(() => { delete b.dataset.sur; b.textContent = "Effacer le journal"; }, 4000); return;
    }
    await H.api("journal", { action: "regler", cle: "effacer" }); charger();
  });
  return {
    charger,
    ajouter(l) { lignes.unshift(l); lignes.length = Math.min(lignes.length, 300); rendre(); },
  };
}

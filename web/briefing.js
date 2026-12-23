// Briefing de la journée (coque, page Conversation) : le noyau de HAPPY au centre, la journée tout autour.
// Quand tu demandes ton emploi du temps, l'écran se réorganise : le noyau se met au milieu, un anneau horaire
// l'entoure (les cours sont des arcs, le trait rouge est l'heure du PC), la liste des cours à gauche,
// « maintenant / ensuite / fin » à droite, les chiffres et la frise sous le noyau, la réponse de HAPPY en sous-titre.
// Données : l'événement « emploi_journee » de happy_emploi (vrais cours iCal + vrai agenda). Rien n'est inventé :
// une journée vide est montrée vide. Écran trop étroit -> carte dans la conversation (même frise).

const echapper = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const hm = iso => iso ? iso.slice(11, 16) : "";
const minutesDe = iso => { const [h, m] = hm(iso).split(":").map(Number); return h * 60 + m; };
const deux = n => String(n).padStart(2, "0");
const hhmm = m => `${deux(Math.floor(m / 60) % 24)}:${deux(m % 60)}`;
const aujourdhui = () => { const d = new Date(); return `${d.getFullYear()}-${deux(d.getMonth() + 1)}-${deux(d.getDate())}`; };
const minuteNow = () => { const d = new Date(); return d.getHours() * 60 + d.getMinutes(); };
export const LARGEUR_MIN = 1100, HAUTEUR_MIN = 680;    // en dessous : carte dans la conversation

// ---------------------------------------------------------------- données communes (frise + anneau)
export function preparer(d) {
  const ax0 = d.debut_h * 60, ax1 = Math.max(d.fin_h * 60, ax0 + 60);
  const horaires = d.elements.filter(e => !e.journee).map(e => {
    const a = minutesDe(e.debut), b = e.fin ? (minutesDe(e.fin) || 24 * 60) : a;
    return { ...e, a, b };
  });
  const pistes = [];
  for (const genre of ["cours", "agenda"]) {
    const miennes = [];
    for (const e of horaires.filter(x => x.genre === genre)) {
      let p = miennes.find(p => p.fin <= e.a);
      if (!p) { p = { genre, fin: 0, items: [] }; miennes.push(p); }
      p.items.push(e); p.fin = Math.max(e.b, e.a + 1);
    }
    miennes.forEach((p, i) => { p.nom = (genre === "cours" ? "Cours" : "Perso") + (miennes.length > 1 ? " " + (i + 1) : ""); pistes.push(p); });
  }
  return { d, ax0, ax1, horaires, entiers: d.elements.filter(e => e.journee), pistes,
           pos: m => Math.max(0, Math.min(100, (m - ax0) / (ax1 - ax0) * 100)) };
}

// ---------------------------------------------------------------- frise horaire (carte et bas du briefing)
export function htmlFrise(P) {
  const { d, horaires, pistes, pos } = P;
  const heures = []; for (let h = d.debut_h; h <= d.fin_h; h++) heures.push(h);
  let n = 0;
  const bloc = e => {
    const lieu = e.lieu ? ` · ${echapper(e.lieu)}` : "", duree = e.b > e.a;
    const style = `left:${pos(e.a)}%;${duree ? `width:${pos(e.b) - pos(e.a)}%` : ""};--i:${n++}`;
    return `<div class="fr-bloc ${duree ? "" : pos(e.a) > 70 ? "point gauche" : "point"} ${e.annule ? "annule" : ""}" data-a="${e.a}" data-b="${e.b}" style="${style}" title="${echapper(e.titre)} ${hm(e.debut)}${e.fin ? "–" + hm(e.fin) : ""}${lieu}"><b>${echapper(e.titre)}</b></div>`;
  };
  if (!horaires.length) return "";
  return `<div class="fr-frise">
    <div class="fr-heures">${heures.map(h => `<span style="left:${pos(h * 60)}%">${deux(h)}</span>`).join("")}</div>
    ${pistes.map(p => `<div class="fr-piste ${p.genre}"><span class="fr-nom">${p.nom}</span><div class="fr-rail">${heures.map(h => `<i style="left:${pos(h * 60)}%"></i>`).join("")}${p.items.map(bloc).join("")}</div></div>`).join("")}
    <div class="fr-rails-maint"><i class="fr-maintenant" hidden></i></div>
  </div>`;
}

export function htmlListe(P) {
  return `<ol class="fr-liste">${P.horaires.map(e => `<li data-a="${e.a}" data-b="${e.b}" class="${e.genre} ${e.annule ? "annule" : ""}"><time>${hm(e.debut)}${e.fin ? "–" + hm(e.fin) : ""}</time><b>${echapper(e.titre)}</b><span>${e.annule ? "annulé" : echapper(e.lieu || "")}</span></li>`).join("")}</ol>`;
}

export function htmlVide(d) {
  if (d.vacances) return `<div class="garde">Vacances : pas de cours jusqu'au ${echapper(d.vacances.reprise)}. Rien dans ton agenda perso ce jour-là.</div>`;
  return `<div class="garde">${d.lien ? "Rien de prévu ce jour-là." : "Rien de prévu dans l'agenda de HAPPY."}</div>`;
}
// sous la journée : la vraie erreur de lecture s'il y en a une, et le formulaire si rien n'est relié, si la lecture échoue, ou s'il est demandé
export function htmlSuite(d) {
  return (d.erreur ? `<p class="br-erreur">${echapper(d.erreur)}</p>` : "") + (!d.lien || d.relier || d.erreur ? htmlRelier() : "");
}

// Emploi du temps de l'école pas encore relié : on le relie ici, sans passer par les réglages.
// EcoleDirecte (connexion avec ton compte) ou n'importe quel lien iCal (Pronote, Hyperplanning, Google Agenda…).
export function htmlRelier() {
  return `<div class="br-relier">
    <h5>Relie ton école et ton agenda perso</h5>
    <div class="br-onglets"><button type="button" data-o="ed" class="on">EcoleDirecte</button><button type="button" data-o="ical">Pronote / lien iCal</button><button type="button" data-o="perso">Agenda Apple</button></div>
    <form data-f="ed" autocomplete="off">
      <input name="identifiant" placeholder="Identifiant EcoleDirecte" spellcheck="false" autocomplete="off">
      <div><input name="mdp" type="password" placeholder="Mot de passe" autocomplete="new-password"><button type="submit">Connecter</button></div>
      <small>Envoyés seulement à EcoleDirecte. Le mot de passe est chiffré par Windows sur ce PC. HAPPY lit tes cours (rien d'autre) et te prévient quand un cours est déplacé ou annulé.</small>
    </form>
    <form data-f="question" hidden><p class="br-q"></p><div class="br-choix"></div><button type="submit">Valider</button></form>
    <form data-f="ical" autocomplete="off" hidden>
      <ol><li>Pronote › <b>Vie scolaire › Emploi du temps</b></li><li>en haut à droite : <b>Exporter l'emploi du temps au format iCal</b></li><li>copie le lien donné et colle-le ici</li></ol>
      <div><input name="lien" placeholder="https://… ou webcal://…" spellcheck="false"><button type="submit">Relier</button></div>
      <small>Hyperplanning, Google Agenda… : leur lien iCal marche aussi. Le lien reste sur ton PC.</small>
    </form>
    <form data-f="perso" autocomplete="off" hidden>
      <ol><li>iPhone : app <b>Calendrier › Calendriers</b></li><li>touche <b>ⓘ</b> à côté de ton calendrier, active <b>Calendrier public</b></li><li><b>Envoyer le lien</b> › copie-le et colle-le ici</li></ol>
      <div><input name="lien" placeholder="webcal://…icloud.com/published/…" spellcheck="false"><button type="submit">Relier</button></div>
      <small>Tes rendez-vous s'ajoutent à la ligne « Perso », à côté de tes cours. Lecture seule. Le lien donne accès à ce calendrier : il reste sur ton PC.</small>
    </form>
    <p class="br-relier-msg" aria-live="polite"></p>
  </div>`;
}

// appel(cle, valeur) -> promesse de la réponse de HAPPY (api « emploi ») ; une fois relié, la journée revient avec les cours
export function brancherRelier(racine, d, appel) {
  const z = racine.querySelector(".br-relier"); if (!z || !appel) return;
  const msg = z.querySelector(".br-relier-msg"), forms = f => z.querySelector(`form[data-f="${f}"]`);
  const montrer = f => { z.querySelectorAll("form").forEach(x => x.hidden = x.dataset.f !== f); z.querySelectorAll(".br-onglets button").forEach(b => b.classList.toggle("on", b.dataset.o === f)); };
  z.querySelector(".br-onglets").onclick = e => { const o = e.target.dataset.o; if (o) { montrer(o); msg.textContent = ""; } };
  const envoyer = async (form, cle, valeur, attente) => {
    const b = form.querySelector("button[type=submit]"); b.disabled = true; msg.textContent = attente;
    const r = await appel(cle, valeur); b.disabled = false;
    msg.textContent = (r && r.message) || "Pas de réponse de HAPPY.";
    return r;
  };
  const fini = async r => { if (r && r.relie) await appel("journee", d.jour); };
  forms("ical").onsubmit = async e => {
    e.preventDefault(); const champ = e.target.lien, v = champ.value.trim();
    if (!v) { msg.textContent = "Colle d'abord le lien."; return; }
    const r = await envoyer(e.target, "lien", v, "Lecture de ton emploi du temps…"); if (r && r.lien) { champ.value = ""; await appel("journee", d.jour); }
  };
  forms("perso").onsubmit = async e => {
    e.preventDefault(); const champ = e.target.lien, v = champ.value.trim();
    if (!v) { msg.textContent = "Colle d'abord le lien de ton agenda."; return; }
    const r = await envoyer(e.target, "perso_lien", v, "Lecture de ton agenda perso…");
    if (r && r.perso && r.perso.lien) { champ.value = ""; await appel("journee", d.jour); }
  };
  forms("ed").onsubmit = async e => {
    e.preventDefault(); const f = e.target, identifiant = f.identifiant.value.trim(), mdp = f.mdp.value;
    if (!identifiant || !mdp) { msg.textContent = "Il faut ton identifiant et ton mot de passe EcoleDirecte."; return; }
    const r = await envoyer(f, "ed_connecter", { identifiant, mdp }, "Connexion à EcoleDirecte…");
    f.mdp.value = "";                                           // le mot de passe ne reste pas dans la page
    if (r && r.ed && r.ed.etat === "question") {
      const q = forms("question");
      q.querySelector(".br-q").textContent = r.ed.question;
      q.querySelector(".br-choix").innerHTML = r.ed.propositions.map((p, i) => `<label><input type="radio" name="choix" value="${i}"> ${echapper(p)}</label>`).join("");
      montrer("question"); z.querySelector(".br-onglets").hidden = true;
    } else await fini(r);
  };
  forms("question").onsubmit = async e => {
    e.preventDefault(); const c = e.target.querySelector("input[name=choix]:checked");
    if (!c) { msg.textContent = "Choisis une réponse."; return; }
    const r = await envoyer(e.target, "ed_repondre", Number(c.value), "Vérification…");
    if (!(r && r.ed && r.ed.etat === "ok")) { montrer("ed"); z.querySelector(".br-onglets").hidden = false; }
    await fini(r);
  };
}

// passé / en cours / trait « maintenant » / restants, recalculés sur l'heure du PC ; renvoie le nombre restant
export function majTemps(racine, P) {
  const auj = aujourdhui(), m = minuteNow(), jourMeme = P.d.jour === auj, passe = P.d.jour < auj;
  const trait = racine.querySelector(".fr-maintenant");
  if (trait) { trait.hidden = !(jourMeme && m >= P.ax0 && m <= P.ax1); trait.style.left = P.pos(m) + "%"; trait.dataset.h = hhmm(m); }
  racine.querySelectorAll(".fr-bloc, .fr-liste li, .br-arc").forEach(x => {
    const a = +x.dataset.a, b = +x.dataset.b, fini = passe || (jourMeme && Math.max(a, b) <= m), encours = jourMeme && a <= m && m < b;
    x.classList.toggle("passe", fini); x.classList.toggle("encours", encours && !x.classList.contains("annule"));
  });
  return P.horaires.filter(e => !e.annule && !(passe || (jourMeme && Math.max(e.a, e.b) <= m))).length;
}

// ---------------------------------------------------------------- briefing plein écran autour du noyau
let racine = null, P = null, minuterie = 0, ouvertA = 0;
const SWEEP = 270, R = 250;                                  // anneau : 270° (ouvert en bas, au-dessus des chiffres)
const angle = (m) => -SWEEP / 2 + (m - P.ax0) / (P.ax1 - P.ax0) * SWEEP;      // 0° = en haut, sens horaire
const pt = (deg, r) => { const t = (deg - 90) * Math.PI / 180; return [Math.cos(t) * r, Math.sin(t) * r]; };
function arc(a0, a1, r) {
  const [x0, y0] = pt(a0, r), [x1, y1] = pt(a1, r);
  return `M${x0.toFixed(1)} ${y0.toFixed(1)} A${r} ${r} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${x1.toFixed(1)} ${y1.toFixed(1)}`;
}

function svgAnneau() {
  const heures = []; for (let h = P.d.debut_h; h <= P.d.fin_h; h++) heures.push(h);
  const graduations = heures.map(h => {
    const g = angle(h * 60), [x0, y0] = pt(g, R + 26), [x1, y1] = pt(g, R + 36), [tx, ty] = pt(g, R + 52);
    return `<line x1="${x0}" y1="${y0}" x2="${x1}" y2="${y1}"/><text x="${tx}" y="${ty}">${deux(h)}</text>`;
  }).join("");
  const fines = []; for (let m = P.ax0; m <= P.ax1; m += 15) { const [x0, y0] = pt(angle(m), R + 30), [x1, y1] = pt(angle(m), R + 34); fines.push(`<line x1="${x0}" y1="${y0}" x2="${x1}" y2="${y1}"/>`); }
  let k = 0;
  const arcs = P.pistes.map((p, i) => {
    const r = R - i * 16;
    return `<path class="br-rail" d="${arc(-SWEEP / 2, SWEEP / 2, r)}"/>` + p.items.map(e => {
      const a0 = angle(e.a), a1 = e.b > e.a ? angle(e.b) : a0 + 1.2;
      return `<path class="br-arc ${p.genre} ${e.annule ? "annule" : ""}" data-a="${e.a}" data-b="${e.b}" style="--i:${k++}" pathLength="100" d="${arc(a0, Math.max(a1 - .6, a0 + .8), r)}"><title>${echapper(e.titre)} ${hm(e.debut)}${e.fin ? "–" + hm(e.fin) : ""}</title></path>`;
    }).join("");
  }).join("");
  return `<svg class="br-anneau" viewBox="-330 -330 660 660" aria-hidden="true">
    <g class="br-grad">${fines.join("")}${graduations}</g>${arcs}
    <g class="br-aiguille" style="display:none"><line x1="0" y1="${-(R - P.pistes.length * 16 - 6)}" x2="0" y2="${-(R + 40)}"/><circle cx="0" cy="${-(R + 40)}" r="3.5"/></g>
  </svg>`;
}

function panneauDroite() {
  return panneauJour() + blocsEcole();
}

// devoirs (EcoleDirecte) : ceux du jour tant qu'il est temps, sinon les prochains ; et la dernière note de la semaine
function blocsEcole() {
  const d = P.d, sortie = [];
  const bloc = (titre, grand, detail, classe) => `<div class="br-info br-ecole ${classe || ""}"><h5>${titre}</h5><b>${grand}</b><p>${detail}</p></div>`;
  const pluriel = n => `${n} devoir${n > 1 ? "s" : ""}`;
  const duJour = (d.devoirs || []).filter(x => !x.fait), jourMeme = d.jour === aujourdhui();
  if (duJour.length && (!jourMeme || new Date().getHours() < 17))
    sortie.push(bloc(jourMeme ? "À rendre aujourd'hui" : "À rendre ce jour-là", pluriel(duJour.length),
                     echapper(duJour.map(x => x.matiere + (x.interro ? " (interro)" : "")).join(" · ")), "br-urgent"));
  else if (d.devoirs_suite)
    sortie.push(bloc(`À rendre ${echapper(d.devoirs_suite.quand)}`, pluriel(d.devoirs_suite.nb), echapper(d.devoirs_suite.matieres.join(" · "))));
  else if (d.scolaire)
    sortie.push(bloc("Devoirs", "Rien à rendre", "d'après EcoleDirecte"));
  const n = d.derniere_note;
  if (n) sortie.push(bloc("Dernière note", echapper(n.note), echapper([n.matiere, n.devoir, n.classe ? "classe " + n.classe : ""].filter(Boolean).join(" · "))));
  return sortie.join("");
}

function panneauJour() {
  const auj = aujourdhui(), m = minuteNow(), jourMeme = P.d.jour === auj;
  const actifs = P.horaires.filter(e => !e.annule);
  const bloc = (titre, grand, detail) => `<div class="br-info"><h5>${titre}</h5><b>${grand}</b><p>${detail}</p></div>`;
  const pc = P.d.prochain_cours;
  const v = P.d.vacances;
  const prochain = v ? "" : pc ? bloc("Prochain cours", echapper(pc.titre), `${echapper(pc.quand)}${pc.lieu ? " · " + echapper(pc.lieu) : ""}`) : "";
  const vac = v ? `<div class="br-info br-vacances"><h5>Vacances</h5><b>Reprise ${echapper(v.reprise.split(" · ")[0].replace(/^\w+ /, ""))}</b><p>${echapper(v.reprise)} · ${echapper(v.cours)}${v.lieu ? " · " + echapper(v.lieu) : ""}</p></div>` : "";
  if (!actifs.length) return vac + bloc(v ? "Agenda perso" : "Journée", "Libre", P.entiers.length ? echapper(P.entiers.map(e => e.titre).join(" · ")) : v ? "Rien dans ton agenda perso ce jour-là." : "Rien d'horaire ce jour-là.") + prochain;
  const fin = Math.max(...actifs.map(e => Math.max(e.a, e.b))), premier = Math.min(...actifs.map(e => e.a));
  if (v) return vac + panneauPerso(actifs, m, jourMeme, bloc, hhmm);
  if (!jourMeme) {
    const cours = actifs.filter(e => e.genre === "cours" && e.b > e.a), total = cours.reduce((s, e) => s + e.b - e.a, 0);
    return bloc("Début", hhmm(premier), echapper(actifs.find(e => e.a === premier).titre))
      + bloc("Fin", hhmm(fin), echapper(actifs.find(e => Math.max(e.a, e.b) === fin).titre))
      + bloc("Temps de cours", total ? `${Math.floor(total / 60)} h${total % 60 ? deux(total % 60) : ""}` : "—", `${cours.length} cours`);
  }
  const encours = actifs.find(e => e.a <= m && m < e.b), suite = actifs.filter(e => e.a > m).sort((x, y) => x.a - y.a)[0];
  const dans = x => { const r = x - m; return r < 60 ? `dans ${r} min` : `dans ${Math.floor(r / 60)} h${r % 60 ? deux(r % 60) : ""}`; };
  return bloc("En ce moment", encours ? echapper(encours.titre) : "Pas de cours", encours ? `jusqu'à ${hhmm(encours.b)}${encours.lieu ? " · " + echapper(encours.lieu) : ""}` : "&nbsp;")
    + bloc("Ensuite", suite ? echapper(suite.titre) : "Plus rien", suite ? `${hhmm(suite.a)} · ${dans(suite.a)}${suite.lieu ? " · " + echapper(suite.lieu) : ""}` : "pour aujourd'hui")
    + bloc("Fin de journée", hhmm(fin), fin <= m ? "c'est fini pour aujourd'hui" : dans(fin));
}

// vacances : la journée, c'est l'agenda perso (prochain rendez-vous, nombre)
function panneauPerso(actifs, m, jourMeme, bloc) {
  const suite = actifs.filter(e => !jourMeme || Math.max(e.a, e.b) > m).sort((x, y) => x.a - y.a);
  const p = suite[0];
  return bloc(jourMeme ? "Prochain rendez-vous" : "Premier rendez-vous", p ? echapper(p.titre) : "Plus rien",
              p ? `${hhmm(p.a)}${p.lieu ? " · " + echapper(p.lieu) : ""}` : "pour aujourd'hui")
    + bloc("Agenda perso", `${actifs.length}`, actifs.length > 1 ? "rendez-vous ce jour-là" : "rendez-vous ce jour-là");
}

function rafraichir() {
  if (!racine || !P) return;
  const reste = majTemps(racine, P);
  racine.querySelector(".br-reste b").textContent = reste;
  racine.querySelector(".br-reste small").textContent = reste > 1 ? "restants" : "restant";
  racine.querySelector(".br-d").innerHTML = panneauDroite();
  const g = racine.querySelector(".br-aiguille"), m = minuteNow();
  if (g) { const visible = P.d.jour === aujourdhui() && m >= P.ax0 && m <= P.ax1; g.style.display = visible ? "" : "none"; if (visible) g.setAttribute("transform", `rotate(${angle(m)})`); }
}

export function ouvrirBriefing(d, conteneur, relier) {
  fermerBriefing(true);
  P = preparer(d); ouvertA = Date.now();
  const resume = [d.nb_cours ? `${d.nb_cours} cours` : "", d.nb_agenda ? `${d.nb_agenda} rendez-vous` : ""].filter(Boolean).join(" · ") || "rien de prévu";
  racine = document.createElement("div");
  racine.id = "cq-briefing";
  racine.innerHTML = `${svgAnneau()}
    <div class="br-titre"><span>${d.vacances ? "Vacances · agenda perso" : "Emploi du temps"}${d.nom !== d.date_fr ? " · " + echapper(d.nom) : ""}</span><b>${echapper(d.date_fr)}</b></div>
    <aside class="br-g cq-cadre"><h4><span>${d.vacances ? "Ton agenda perso" : "La journée"}</span><span>${deux(d.debut_h)}:00 – ${deux(d.fin_h)}:00</span></h4>
      ${P.entiers.map(e => `<div class="fr-entier ${e.annule ? "annule" : ""}">Toute la journée · ${echapper(e.titre)}</div>`).join("")}
      ${P.horaires.length ? htmlListe(P) : htmlVide(d)}${htmlSuite(d)}</aside>
    <aside class="br-d cq-cadre" tabindex="0" aria-label="Suite de la journée"></aside>
    <section class="br-bas cq-cadre">
      <div class="br-chiffres"><div><b>${d.nb_cours}</b><small>cours</small></div><div><b>${d.nb_agenda}</b><small>rendez-vous</small></div><div class="br-reste"><b>${d.restants}</b><small>restants</small></div></div>
      ${htmlFrise(P)}
      <p class="br-dit"></p>
    </section>
    <button class="br-fermer" title="Revenir à la conversation (Échap)">Fermer ✕</button>`;
  conteneur.appendChild(racine);
  racine.querySelector(".br-fermer").onclick = () => fermerBriefing();
  brancherRelier(racine, d, relier);
  document.body.classList.add("cq-briefing");
  rafraichir();
  minuterie = setInterval(rafraichir, 30000);
  return racine;
}

export function fermerBriefing(immediat) {
  clearInterval(minuterie); minuterie = 0;
  document.body.classList.remove("cq-briefing");
  const r = racine; racine = null;
  if (!r) return;
  if (immediat) r.remove(); else { r.classList.add("part"); setTimeout(() => r.remove(), 450); }
}

export const briefingOuvert = () => !!racine;
// ta question suivante referme le briefing (pas celle qui vient de l'ouvrir)
export const peutFermerSurQuestion = () => !!racine && Date.now() - ouvertA > 2500;
// la réponse de HAPPY s'affiche en sous-titre sous les chiffres
export function sousTitre(texte) {
  const p = racine && racine.querySelector(".br-dit"); if (!p) return;
  p.textContent = String(texte || "").replace(/\*\*|__|`|#+\s/g, "").slice(0, 400);
}

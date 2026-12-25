// H.A.P.P.Y. 7.1 -- la passerelle IA côté interface : assistant « ton IA gratuite » (3 étapes), page « Mes IA », indicateur.
// Chargé par app.js et bienvenue.js. Tout passe par /api/passerelle (le PC) ; aucune clé n'est gardée dans la page.
const esc = x => String(x ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

const LIBELLE = { ok: "Connecté", pause: "En pause", reconnecter: "À reconnecter", absent: "Pas connecté" };
const COULEUR = { ok: "var(--green)", pause: "var(--amber)", reconnecter: "var(--red)", absent: "var(--muted)" };

function minutes(s) { const m = Math.max(1, Math.ceil((s || 0) / 60)); return m >= 120 ? `${Math.round(m / 60)} h` : `${m} min`; }

// ---------------------------------------------------------------- indicateur discret (en-tête)
export function indicateur(etat, enLigne) {
  if (!etat || etat.dispo === false) return { texte: enLigne ? "IA en ligne" : "IA hors ligne", couleur: enLigne ? "var(--green)" : "var(--red)" };
  if (!etat.actif) return { texte: "IA en pause", couleur: "var(--red)" };
  return { texte: "IA active : " + etat.actif, couleur: etat.pastille === "vert" ? "var(--green)" : etat.pastille === "orange" ? "var(--amber)" : "var(--red)" };
}

// ---------------------------------------------------------------- connexion d'un service (même geste partout)
// Un clic sur « Connecter » ouvre la page du service ; on y crée la clé (1 minute), on la colle ici, c'est fini.
function panneauConnexion(l, zone, o, apres) {
  zone.innerHTML = `<div class="mia-pas">${l.creation && l.creation.possible ? `
      <div class="rangee bv-rangee"><button class="btn primaire" type="button" data-a="creer">HAPPY crée la clé</button>
        <span class="mia-texte">Une fenêtre s'ouvre sur ${esc(l.nom)}. Tu te connectes si besoin, HAPPY crée la clé, la teste et la range.</span></div>
      <p class="bv-msg creation" role="status"></p><p class="mia-texte">Ou fais-le toi-même :</p>` : ""}
      <p class="bv-intro">① Ouvre la page du service et connecte-toi (compte gratuit).<br>② Crée ta clé, copie-la.<br>③ Colle-la ici.</p>
      <div class="rangee bv-rangee"><a class="btn" href="${esc(l.cle_url)}" target="_blank" rel="noopener">Ouvrir ${esc(l.nom)}</a>
        <input class="champ" type="password" placeholder="Colle ici" aria-label="Clé de ${esc(l.nom)}" autocomplete="off" spellcheck="false"><button class="btn${l.creation && l.creation.possible ? "" : " primaire"}" type="button" data-a="valider">Valider</button></div>
      <p class="bv-msg saisie" role="status"></p></div>`;
  const champ = zone.querySelector("input"), msg = zone.querySelector(".bv-msg.saisie"), bouton = zone.querySelector('[data-a="valider"]');
  const dire = (t, ok) => { msg.textContent = t || ""; msg.className = "bv-msg saisie " + (ok === false ? "ko" : ok ? "ok" : ""); };
  const valider = async () => {
    const cle = champ.value.trim(); if (!cle) return; dire("Vérification…"); bouton.disabled = true;
    const r = l.id === "groq" ? await o.api("cle", { cle }) : await o.api("passerelle", { action: "regler", cle: "connecter", valeur: { fournisseur: l.id, cle } });
    bouton.disabled = false;
    const ok = !!(r && r.ok);
    dire(ok ? "✓ Connecté." : (r && r.message) || "Ça n'a pas marché : vérifie que la clé est copiée en entier.", ok);
    if (ok) { champ.value = ""; if (apres) apres(); }
  };
  bouton.onclick = valider;
  champ.onkeydown = e => { if (e.key === "Enter") valider(); };
  const creer = zone.querySelector('[data-a="creer"]');
  if (!creer) { champ.focus(); return; }
  creer.focus();
  creer.onclick = async () => {
    const m = zone.querySelector(".creation"), noter = (t, ok) => { m.textContent = t || ""; m.className = "bv-msg creation " + (ok === false ? "ko" : ok ? "ok" : ""); };
    creer.disabled = true;
    const r = await o.api("passerelle", { action: "regler", cle: "creer_cle", valeur: l.id });
    noter(r && r.message, r && r.ok ? undefined : false);
    while (r && r.ok && zone.isConnected && creer.isConnected) {           // suivi jusqu'à la fin, ou jusqu'à ce que la page soit quittée
      await new Promise(f => setTimeout(f, 1500));
      const e = await o.api("passerelle");
      const c = e && [e.groq, ...e.fournisseurs].find(x => x.id === l.id)?.creation;
      if (!c) continue;
      noter(c.message, c.actif ? undefined : c.ok);
      if (!c.actif) { if (c.ok && apres) apres(); break; }
    }
    creer.disabled = false;
  };
}

// ---------------------------------------------------------------- modèle d'un service connecté
async function choisirModele(l, o, zone, apres) {
  if (zone.querySelector(".mia-modele")) { zone.innerHTML = ""; return; }
  zone.innerHTML = `<p class="bv-msg" role="status">Je demande la liste à ${esc(l.nom)}…</p>`;
  const r = await o.api("passerelle", { action: "regler", cle: "modeles", valeur: l.id });
  if (!r || !r.ok || !r.modeles.length) { zone.innerHTML = `<p class="bv-msg ko" role="status">${esc((r && r.message) || "Aucun modèle proposé.")}</p>`; return; }
  const liste = r.modeles.includes(l.modele) || !l.modele ? r.modeles : [l.modele, ...r.modeles];
  zone.innerHTML = `<div class="mia-pas mia-modele"><div class="rangee bv-rangee"><select class="champ" aria-label="Modèle de ${esc(l.nom)}">${liste.map(m => `<option translate="no"${m === l.modele ? " selected" : ""}>${esc(m)}</option>`).join("")}</select>
      <button class="btn primaire" type="button">Utiliser</button></div><p class="bv-msg" role="status">Les plus adaptés à HAPPY sont en haut. Le modèle est essayé avant d'être gardé.</p></div>`;
  const bouton = zone.querySelector("button"), msg = zone.querySelector(".bv-msg");
  bouton.onclick = async () => {
    bouton.disabled = true; msg.textContent = "Essai en cours…"; msg.className = "bv-msg";
    const x = await o.api("passerelle", { action: "regler", cle: "modele", valeur: { fournisseur: l.id, modele: zone.querySelector("select").value } });
    bouton.disabled = false;
    if (x && x.ok) { dire(x.message); if (apres) apres(); return; }
    msg.className = "bv-msg ko"; msg.textContent = (x && x.message) || "Le changement n'a pas marché. Réessaie.";
  };
}

// Ce qui a été utilisé depuis minuit, et ce qu'il reste chez Groq (le seul qui l'annonce).
function usage(l) {
  const u = l.aujourdhui; if (!u) return "";
  const n = x => Number(x || 0).toLocaleString(window.HappyLangue ? window.HappyLangue.locale() : "fr-FR");
  const morceaux = [u.appels ? `${n(u.appels)} demande${u.appels > 1 ? "s" : ""} aujourd'hui` : "Pas encore utilisée aujourd'hui"];
  if (u.jetons) morceaux.push(`${n(u.jetons)} jetons`);
  if (u.echecs) morceaux.push(`${n(u.echecs)} échec${u.echecs > 1 ? "s" : ""}`);
  const q = l.quota || {};
  if (q.restantes != null && q.limite) morceaux.push(`${n(q.restantes)} demandes restantes sur ${n(q.limite)}`);
  const jauge = q.pourcent == null ? "" : `<span class="mia-quota" role="meter" aria-label="Part de la limite du jour utilisée" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${q.pourcent}" title="${q.pourcent} % de la limite du jour"><i style="width:${q.pourcent}%"></i></span>`;
  return `<small class="mia-usage">${morceaux.map(m => `<span>${m}</span>`).join(" · ")}</small>${jauge}`;
}

// `grand` : l'assistant de démarrage (gros boutons, rien d'autre que « Connecter »). `seule` : c'est la seule IA connectée.
function ligneService(l, o, apres, grand, seule) {
  const d = document.createElement("div"); d.className = "mia-ligne" + (grand ? " grand" : ""); d.dataset.service = l.id;
  const etat = `<span style="color:${COULEUR[l.etat]}">${LIBELLE[l.etat]}${l.etat === "pause" ? ` · revient dans ${minutes(l.restant_s)}` : ""}</span>`;
  const detail = l.etat === "absent" ? (grand ? etat : esc(l.aide)) : etat + (l.modele && !grand ? ` · ${esc(l.modele)}` : "");
  d.innerHTML = `<div class="mia-tete"><i class="mia-point" style="background:${COULEUR[l.etat]}"></i>
      <div class="mia-nom"><b>${esc(l.nom)}${l.premier && !grand ? ' <span class="mia-premier">répond en premier</span>' : ""}</b><small>${detail}</small>${grand ? "" : usage(l)}</div>
      <div class="mia-actions"></div></div><div class="mia-zone"></div>`;
  const zone = d.querySelector(".mia-zone");
  const bouton = (texte, classe, action, clic) => {
    const b = document.createElement("button"); b.type = "button"; b.className = "btn" + classe; b.textContent = texte;
    b.dataset.a = action; b.setAttribute("aria-label", `${texte} ${l.nom}`); b.onclick = clic;
    d.querySelector(".mia-actions").appendChild(b);
  };
  if (l.etat === "absent" || l.etat === "reconnecter") {
    bouton(l.etat === "reconnecter" ? "Reconnecter" : "Connecter", grand || l.recommande || l.etat === "reconnecter" ? " primaire" : "", "connecter",
      () => l.cle_facultative ? connecter9(l, o, zone, apres) : panneauConnexion(l, zone, o, apres));
  } else if (l.etat === "pause") {
    bouton("Réessayer", "", "reprendre", async () => { await o.api("passerelle", { action: "regler", cle: "reprendre", valeur: l.id }); if (apres) apres(); });
  }
  if (l.etat === "ok" && !grand) {
    if (!l.premier && !l.avance) bouton("Répondre en premier", "", "premier", async e => {
      e.target.disabled = true; dire("Essai en cours…");
      const r = await o.api("modele_ia", { ia_principale: l.id }); dire(r && r.ok ? "C'est elle qui répond en premier." : (r && r.message) || "Le changement n'a pas marché. Réessaie."); if (apres) apres();
    });
    if (!l.avance) bouton("Modèle", "", "modele", () => choisirModele(l, o, zone, apres));
  }
  if (l.etat !== "absent" && !grand) bouton("Déconnecter", "", "deconnecter", () => confirmerDeconnexion(l, zone, o, apres, seule));
  return d;
}

// Déconnexion : la clé est effacée de ce PC. Elle existe toujours chez le service, d'où le lien pour la supprimer aussi là-bas.
function confirmerDeconnexion(l, zone, o, apres, seule) {
  zone.innerHTML = `<div class="mia-pas"><p class="bv-intro">Déconnecter ${esc(l.nom)} ? HAPPY efface sa clé de ce PC et ne l'utilise plus.${seule ? " <b>C'est ta seule IA connectée.</b>" : ""}</p>
      ${l.cle_facultative ? "" : `<p class="mia-texte">La clé reste valable chez ${esc(l.nom)} : tu peux aussi la supprimer sur <a href="${esc(l.cle_url)}" target="_blank" rel="noopener">sa page de clés</a>.</p>`}
      <div class="rangee bv-rangee"><button class="btn danger" type="button" data-a="oui">Déconnecter</button><button class="btn" type="button" data-a="non">Garder</button></div>
      <p class="bv-msg" role="status"></p></div>`;
  const rendre = () => { zone.innerHTML = ""; };
  zone.querySelector('[data-a="non"]').onclick = rendre;
  zone.querySelector('[data-a="non"]').focus();
  zone.querySelector('[data-a="oui"]').onclick = async e => {
    e.target.disabled = true;
    const r = await o.api("passerelle", { action: "regler", cle: "deconnecter", valeur: l.id });
    if (r && r.ok) { dire(r.message); if (apres) apres(); return; }
    e.target.disabled = false;
    const m = zone.querySelector(".bv-msg"); m.className = "bv-msg ko"; m.textContent = (r && r.message) || "La déconnexion n'a pas marché. Réessaie.";
  };
}
const dire = t => { const m = document.querySelector("#mia-msg"); if (m) m.textContent = t; };

async function connecter9(l, o, zone, apres) {          // 9router déjà lancé sur le PC : pas de clé à coller
  zone.innerHTML = `<p class="bv-msg">Connexion…</p>`;
  const r = await o.api("passerelle", { action: "regler", cle: "connecter", valeur: { fournisseur: l.id, cle: "" } });
  zone.innerHTML = `<p class="bv-msg ${r && r.ok ? "ok" : "ko"}">${esc(r ? r.message : "Erreur.")}</p>`;
  if (r && r.ok && apres) apres();
}

// ---------------------------------------------------------------- assistant : 3 étapes
export function etapesIA(o, etat) {
  const dire = (corps, t, ok) => { const m = corps.querySelector(".bv-msg.principal"); if (m) { m.textContent = t || ""; m.className = "bv-msg principal " + (ok === false ? "ko" : ok ? "ok" : ""); } };
  return [
    { titre: "Bienvenue", html: () => `<p class="bv-intro">Bienvenue, on configure ton IA gratuite.</p>
        <p class="bv-note">Moins d'une minute. Tu n'as rien à comprendre : je m'occupe de passer d'un service à l'autre quand l'un est fatigué.</p>` },
    { titre: "Connecte ton IA", html: () => `<p class="bv-intro">Choisis un service et clique sur <b>Connecter</b>. Un seul suffit ; avec deux ou trois, je ne m'arrête jamais.</p>
        <div id="mia-assistant"></div>`,
      apres: async () => {
        const zone = document.querySelector("#mia-assistant"); if (!zone) return;
        const rendre = async () => {
          const r = await o.api("passerelle"); if (!r || r.dispo === false) { zone.textContent = "Cette version n'a pas la passerelle."; return; }
          zone.innerHTML = ""; [r.groq, ...r.fournisseurs.filter(x => x.recommande)].slice(0, 3).forEach(l => zone.appendChild(ligneService(l, o, rendre, true)));
        };
        await rendre();
      } },
    { titre: "On vérifie", html: () => `<p class="bv-intro">Un petit test, et c'est fini.</p>
        <div class="rangee bv-rangee"><button class="btn primaire grand" id="mia-test" type="button">Tester</button></div><p class="bv-msg principal"></p>`,
      apres: () => {
        const corps = document.querySelector(".bv-corps");
        corps.querySelector("#mia-test").onclick = async () => {
          dire(corps, "Test en cours…");
          const r = await o.api("passerelle", { action: "regler", cle: "tester" });
          dire(corps, r && r.ok ? "C'est prêt. " + (r.qui ? `(${r.qui} répond)` : "") : (r && r.message) || "Pas de réponse : reviens à l'étape d'avant et connecte un service.", !!(r && r.ok));
        };
      } },
  ];
}

// ---------------------------------------------------------------- « Tout connecter pour moi » (connexion assistée)
// L'utilisateur autorise une fois ; HAPPY ouvre chaque page de clés, repère la clé copiée (presse-papiers), la teste, la range, passe au suivant.
function assistantTout(o, zone, etat, apres) {
  const a = etat && etat.assistant;
  if (!a || !a.dispo || (!a.actif && !a.a_connecter.length && !a.resultats.length)) { zone.innerHTML = ""; return; }
  const appel = (cle, valeur) => o.api("passerelle", { action: "regler", cle, valeur });
  if (a.actif) {
    zone.innerHTML = `<div class="mia-ligne grand"><p class="bv-intro"><b>Étape ${a.position} sur ${a.total} : ${esc(a.courant_nom)}</b><br>
        Dans la page qui vient de s'ouvrir : connecte-toi, crée ta clé, puis clique sur <b>Copier</b>. Je la repère toute seule.</p>
        <p class="bv-msg ${a.message ? "ko" : ""}">${esc(a.message || "J'attends ta clé… (" + minutes(a.restant_s) + " max)")}</p>
        <div class="rangee bv-rangee"><a class="btn" href="${esc(a.cle_url)}" target="_blank" rel="noopener">Rouvrir la page</a>
          <button class="btn" type="button" data-a="passer">Passer ce service</button><button class="btn" type="button" data-a="stop">Arrêter</button></div></div>`;
    zone.querySelector('[data-a="passer"]').onclick = async () => { await appel("assistant_passer"); apres(); };
    zone.querySelector('[data-a="stop"]').onclick = async () => { await appel("assistant_arreter"); apres(); };
    return;
  }
  const bilan = a.resultats.length ? `<p class="bv-msg ${a.resultats.some(x => x.etat === "ok") ? "ok" : ""}">Dernière session : ${a.resultats.map(x => esc(x.nom) + (x.etat === "ok" ? " ✓" : " (passé)")).join(" · ")}</p>` : "";
  if (!a.a_connecter.length) { zone.innerHTML = bilan; return; }
  zone.innerHTML = `<div class="mia-ligne"><div class="mia-tete"><div class="mia-nom"><b>Tout connecter pour moi</b>
      <small>${a.a_connecter.length} service${a.a_connecter.length > 1 ? "s" : ""} à connecter : tu n'as qu'à cliquer sur « Copier » sur chaque page</small></div>
      <div class="mia-actions"><button class="btn primaire" type="button" data-a="go">Commencer</button></div></div>${bilan}<div class="mia-zone"></div></div>`;
  zone.querySelector('[data-a="go"]').onclick = () => {
    const z = zone.querySelector(".mia-zone");
    z.innerHTML = `<p class="bv-intro">Pour t'éviter de coller chaque clé, HAPPY a besoin de ton autorisation :</p>
      <ul class="sous"><li>il ouvre les pages de clés (${a.a_connecter.map(esc).join(", ")}), une par une ;</li>
        <li>il regarde le presse-papiers <b>uniquement pendant cet assistant</b>, et ne retient qu'un texte qui ressemble à la clé du service en cours ;</li>
        <li>il range la clé dans le coffre, puis <b>vide le presse-papiers</b> ; tu peux arrêter à tout moment.</li></ul>
      <div class="rangee bv-rangee"><button class="btn primaire" type="button" data-a="ok">J'autorise</button><button class="btn" type="button" data-a="non">Annuler</button></div>`;
    z.querySelector('[data-a="non"]').onclick = () => { z.innerHTML = ""; };
    z.querySelector('[data-a="ok"]').onclick = async () => {
      const r = await appel("assistant_demarrer", { autorise: true });
      if (r && r.ok) apres(); else z.insertAdjacentHTML("beforeend", `<p class="bv-msg ko">${esc((r && r.message) || "Impossible de démarrer.")}</p>`);
    };
  };
}

function suivreAssistant(o, zone) {                       // un seul suivi à la fois ; s'arrête quand la page est quittée ou l'assistant fini
  if (zone._suit) return; zone._suit = true;
  const tour = async () => {
    if (!zone.isConnected) { zone._suit = false; return; }
    const r = await o.api("passerelle");
    const avant = zone._nb;
    const nb = r && r.assistant ? r.assistant.resultats.filter(x => x.etat === "ok").length : 0;
    zone._nb = nb;
    if (r && r.assistant && r.assistant.actif) {
      assistantTout(o, zone, r, () => { zone._suit = false; chargerMesIA(o); });
      if (avant !== undefined && nb !== avant) chargerMesIA(o);   // un service vient d'être connecté : la liste se met à jour
      setTimeout(tour, 1500);
    } else { zone._suit = false; chargerMesIA(o); }
  };
  setTimeout(tour, 1500);
}

// ---------------------------------------------------------------- page « Mes IA »
export async function chargerMesIA(o) {
  const liste = document.querySelector("#mia-liste"); if (!liste) return;
  const r = await o.api("passerelle");
  if (!r || r.dispo === false) { liste.textContent = "Module absent de cette version."; return; }
  const rendre = () => chargerMesIA(o);
  const za = document.querySelector("#mia-assistant-tout");
  assistantTout(o, za, r, rendre);
  if (r.assistant && r.assistant.actif) suivreAssistant(o, za);
  // connectées d'abord, puis celles qui restent
  const toutes = [r.groq, ...r.fournisseurs.map(x => x.avance ? { ...x, nom: "9router (sur ce PC)" } : x)];
  const connectees = toutes.filter(l => l.etat !== "absent"), absentes = toutes.filter(l => l.etat === "absent");
  liste.innerHTML = "";
  for (const [titre, lignes, vide] of [["Tes IA", connectees, "Aucune pour l'instant."], ["À connecter", absentes, ""]]) {
    if (!lignes.length && !vide) continue;
    const h = document.createElement("h3"); h.className = "si-titre"; h.textContent = `${titre} (${lignes.length})`; liste.appendChild(h);
    const zone = document.createElement("div"); zone.className = "mia-liste"; liste.appendChild(zone);
    if (!lignes.length) zone.innerHTML = `<p class="mia-texte">${vide}</p>`;
    lignes.forEach(l => zone.appendChild(ligneService(l, o, rendre, false, connectees.length === 1)));
  }
  const pt = indicateur(r, true);
  const resume = document.querySelector("#mia-resume"); if (resume) { resume.textContent = pt.texte; resume.style.color = pt.couleur; }
  // Fonctionnement
  const av = document.querySelector("#mia-avance-corps"); if (!av) return;
  const suite = connectees.filter(l => l.nom !== r.actif && l.etat !== "reconnecter").map(l => l.nom);
  const coffre = { windows: "dans le coffre de Windows, chiffrées pour ton compte", trousseau: "dans le trousseau de ton système" }[r.coffre];
  av.innerHTML = `<div><h3 class="si-titre">Qui répond</h3>
      <p class="mia-texte">${!r.actif ? "Personne pour l'instant : connecte une IA." : `${esc(r.actif)} répond en ce moment. ` + (suite.length
        ? `Ensuite : ${esc(suite.join(", puis "))}.` : "Connecte une deuxième IA pour ne pas être bloqué par une limite.")}</p></div>
    <div><h3 class="si-titre">Quand une IA atteint sa limite</h3>
      <label class="mia-choix"><span class="mia-texte">Elle se repose pendant</span><select class="champ court" id="mia-pause">${[[900, "15 minutes"], [3600, "1 heure"], [21600, "6 heures"], [86400, "24 heures"]].map(([s, t]) => `<option value="${s}" ${s === r.pause_quota_s ? "selected" : ""}>${t}</option>`).join("")}</select></label></div>
    <div><h3 class="si-titre">Où sont tes clés</h3>
      <p class="mia-texte">${coffre ? `Sur ce PC seulement, ${coffre}. Elles ne sont écrites ni dans les réglages, ni dans les journaux.`
        : "Aucun coffre sécurisé sur ce PC : installe le module « keyring » pour pouvoir connecter d'autres IA que Groq."}</p></div>
    <div><h3 class="si-titre">Derniers changements d'IA</h3>
      <div class="si-bascules" tabindex="0" role="log" aria-label="Derniers changements d'IA">${r.journal.length ? r.journal.map(j => `<div><span>${esc(j.t.slice(11, 16))}</span>${esc(j.de)} → ${esc(j.vers)} (${esc(j.raison)})</div>`).join("") : "Aucun pour l'instant."}</div></div>`;
  av.querySelector("#mia-pause").onchange = async e => { await o.api("passerelle", { action: "regler", cle: "pause_quota_s", valeur: Number(e.target.value) }); };
  const t = document.querySelector("#mia-tester");
  if (t) t.onclick = async () => {
    const m = document.querySelector("#mia-msg"); m.textContent = "Test en cours…";
    const x = await o.api("passerelle", { action: "regler", cle: "tester" }); m.textContent = x ? x.message : "Erreur."; rendre();
  };
}

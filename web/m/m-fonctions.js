// HAPPY — téléphone : les pages du PC, adaptées au pouce (« Tout HAPPY »).
// Une feuille avec toutes les fonctions, puis une page par fonction : agenda, notes, mémoire, maison, équipe, tâches de fond, musique,
// météo, IA, entretien, applis, journal. Le PC répond par /api/f/<page> (classe Fonctions de happy_mobile.py) : actions fixes, jamais de clé.
// S'ajoute par-dessus m-hud.js (feuilles) et m.js (connexion). Les dernières pages lues restent lisibles sans réseau.
(() => {
  "use strict";
  const H = window.HAPPY_HUD, M = () => window.HAPPY_M;
  if (!H) return;
  const esc = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const perso = t => `<span translate="no">${esc(t)}</span>`;                     // ce que tu as écrit ne se traduit pas
  const ico = d => `<svg viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
  const locale = () => HappyLangue.locale();
  const heure = iso => String(iso || "").slice(11, 16);
  const jourDe = iso => new Date(String(iso).slice(0, 10) + "T12:00");
  const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const jourMot = (d, o = { weekday: "short", day: "numeric", month: "short" }) => `<time translate="no">${esc(jourDe(d).toLocaleDateString(locale(), o))}</time>`;
  const quand = t => t ? `<time translate="no">${esc(new Date(t * 1000).toLocaleString(locale(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }))}</time>` : "";
  const nombre = n => Number(n || 0).toLocaleString(locale());

  // ---------- la feuille : une seule, son contenu change ----------
  const f = document.createElement("div"); f.id = "hf"; f.hidden = true; document.body.appendChild(f);
  H.preparerFeuille(f, "Tout HAPPY", "Les fonctions du PC, sur ton téléphone.");
  const tete = f.querySelector(".hb-feuille-tete"), h2 = tete.querySelector("h2"), sous = tete.querySelector("p");
  h2.innerHTML = `<button type="button" id="hf-retour" aria-label="Toutes les fonctions" hidden>${ico('<path d="M15 5l-7 7 7 7"/>')}</button><span id="hf-titre"></span>`;
  const info = document.createElement("p"); info.id = "hf-info"; info.setAttribute("role", "status"); f.appendChild(info);
  const corps = document.createElement("div"); corps.id = "hf-corps"; f.appendChild(corps);

  // ---------- petits morceaux communs ----------
  const vide = t => `<p class="hf-vide">${t}</p>`;
  const titre = t => `<h3>${t}</h3>`;
  const bouton = (a, texte, d = {}, classe = "") => `<button type="button" class="${classe}" data-a="${a}"${Object.entries(d).map(([k, v]) => ` data-${k}="${esc(v)}"`).join("")}>${texte}</button>`;
  const croix = (a, d, nom) => `<button type="button" class="hf-x" data-a="${a}"${Object.entries(d).map(([k, v]) => ` data-${k}="${esc(v)}"`).join("")} aria-label="${nom}">${ico('<path d="M6 6l12 12M18 6 6 18"/>')}</button>`;
  const ligne = (gauche, titre_, petit, droite = "", classe = "") => `<li class="hb-pan ${classe}">${gauche}<span class="hf-mots"><b>${titre_}</b>${petit ? `<small>${petit}</small>` : ""}</span>${droite}</li>`;
  const saisie = (id, texte, bouton_, max = 500) => `<form class="hf-saisie hb-pan" data-form="${id}" autocomplete="off"><textarea name="texte" rows="1" maxlength="${max}" placeholder="${texte}" aria-label="${texte}" required></textarea><button type="submit">${bouton_}</button></form>`;
  const question = (a, q) => `<div class="hf-question"><p>${perso(q.libelle)}</p><div>${bouton(a, "Oui, vas-y", { id: q.id, oui: 1 }, "plein")}${bouton(a, "Non", { id: q.id, oui: 0 })}</div></div>`;

  // ---------- les pages ----------
  const S = { page: "", d: null, jour: iso(new Date()), cherche: "", ouvert: "", ajout: false, numero: 0, minuterie: null, voulu: "", trouves: null, fini3d: 0 };
  const PAGES = {
    agenda: {
      nom: "Agenda", dire: "Tes cours, tes rendez-vous et tes rappels.", garder: true, adresse: () => "f/agenda?jour=" + S.jour,
      rendre(d) {
        const jours = Array.from({ length: 14 }, (_, i) => { const x = new Date(); x.setDate(x.getDate() + i); return iso(x); });
        const genre = { cours: "cours", agenda: "rdv" };
        return `<nav class="hf-jours" aria-label="Choisir un jour">${jours.map(j => `<button type="button" data-a="jour" data-jour="${j}" aria-pressed="${j === d.jour}" translate="no"><small>${esc(jourDe(j).toLocaleDateString(locale(), { weekday: "short" }))}</small><b>${jourDe(j).getDate()}</b></button>`).join("")}</nav>
          <ul class="hf-liste hf-journee">${d.journee.map(e => `<li class="hb-pan ${genre[e.genre] || ""}${e.annule ? " annule" : ""}"><time translate="no">${e.journee ? "—" : heure(e.debut)}${e.fin && !e.journee ? `<small>${heure(e.fin)}</small>` : ""}</time><span class="hf-mots"><b translate="no">${esc(e.titre)}</b>${e.annule ? "<small>Annulé</small>" : e.lieu ? `<small translate="no">${esc(e.lieu)}</small>` : e.journee ? "<small>Toute la journée</small>" : ""}</span></li>`).join("") || `<li class="hf-vide">Rien de prévu ce jour-là.</li>`}</ul>
          ${S.ajout ? `<form class="hf-form hb-pan" data-form="rappel" autocomplete="off">
              <input name="titre" maxlength="200" placeholder="Titre du rendez-vous" aria-label="Titre du rendez-vous" required>
              <div><label><span>Jour</span><input type="date" name="jour" value="${d.jour}" required></label><label><span>Heure</span><input type="time" name="heure" value="09:00" required></label></div>
              <div><label><span>Me prévenir</span><select name="avant"><option value="0">À l'heure</option><option value="10">10 min avant</option><option value="30">30 min avant</option><option value="60">1 h avant</option><option value="1440">La veille</option></select></label>
              <label><span>Répéter</span><select name="repete"><option value="aucune">Jamais</option><option value="quotidien">Tous les jours</option><option value="hebdomadaire">Toutes les semaines</option><option value="mensuel">Tous les mois</option></select></label></div>
              <div class="hf-rang"><button type="submit" class="plein">Ajouter</button>${bouton("ajout", "Annuler")}</div></form>` : bouton("ajout", "＋ Nouveau rendez-vous", {}, "hf-large")}
          ${d.devoirs.length ? titre("Devoirs à rendre") + `<ul class="hf-liste">${d.devoirs.map(x => ligne("", `<span translate="no">${esc(x.matiere)}</span>${x.controle ? ' <em>Contrôle</em>' : ""}`, `${jourMot(x.date)}${x.texte ? ` · ${perso(x.texte)}` : ""}`)).join("")}</ul>` : ""}
          ${titre("Prochains rappels")}<ul class="hf-liste">${d.rappels.map(e => ligne("", perso(e.titre), `<span>${esc(e.quand_fr)}</span>${e.repete && e.repete !== "aucune" ? " · <span>se répète</span>" : ""}`, croix("rappel_supprimer", { id: e.id }, "Supprimer ce rappel"))).join("") || `<li class="hf-vide">Aucun rappel.</li>`}</ul>`;
      },
    },
    notes: {
      nom: "Notes", dire: "Tes notes rapides, les mêmes que sur le PC.", garder: true,
      rendre: d => saisie("note", "Nouvelle note…", "Ajouter", 300) + `<ul class="hf-liste">${d.notes.map(n => ligne("", perso(n.texte), n.date ? `<time translate="no">${esc(String(n.date).replace("T", " ").slice(0, 16))}</time>` : "", croix("note_supprimer", { i: n.i, date: n.date }, "Supprimer cette note"))).join("") || `<li class="hf-vide">Aucune note pour l'instant.</li>`}</ul>`,
    },
    memoire: {
      nom: "Mémoire", dire: "Ce que HAPPY sait de toi. Épingle ce qu'il ne doit jamais oublier.",
      rendre(d) {
        const q = S.cherche.toLowerCase(), l = d.souvenirs.filter(s => !q || s.texte.toLowerCase().includes(q));
        return saisie("souvenir", "Retiens que…", "Retenir") + `<input type="search" class="hf-cherche" id="hf-cherche" placeholder="Chercher dans la mémoire" aria-label="Chercher dans la mémoire" value="${esc(S.cherche)}">
          <ul class="hf-liste">${l.slice(0, 80).map(s => ligne(`<button type="button" class="hf-epingle" data-a="epingler" data-id="${esc(s.id)}" data-v="${s.epingle ? 0 : 1}" aria-pressed="${s.epingle}" aria-label="Épingler">${ico('<path d="M9 3h6l-1 6 3 3H7l3-3zM12 12v9"/>')}</button>`,
            perso(s.texte), `<span>${esc(s.categorie === "preference" ? "préférence" : s.categorie)}</span>${s.auto ? " · <span>appris tout seul</span>" : ""}`, croix("souvenir_supprimer", { id: s.id }, "Effacer ce souvenir"), S.ouvert === String(s.id) ? "ouvert" : "")).join("") || `<li class="hf-vide">${d.total ? "Aucun souvenir ne correspond." : "HAPPY n'a encore rien retenu."}</li>`}</ul>${l.length > 80 ? vide("Affine ta recherche pour voir la suite.") : ""}`;
      },
    },
    maison: {
      nom: "Ma maison", dire: "Lampes, volets, télé et console.", suivre: () => 6000,
      rendre(d) {
        if (!d.appareils.length) return vide("Aucun appareil relié. Sur le PC : page « Ma maison », puis « Chercher mes appareils ».");
        return d.pieces.filter(p => d.appareils.some(a => a.piece === p)).map(p => titre(perso(p)) + `<ul class="hf-liste hf-maison">${d.appareils.filter(a => a.piece === p).map(appareil).join("")}</ul>`).join("");
      },
    },
    equipe: {
      nom: "Équipe", dire: "Confie un travail à l'équipe, elle se le répartit.", suivre: d => d.projets.some(p => ["file", "en_cours"].includes(p.etat)) ? 4000 : 15000,
      rendre(d) {
        const noms = Object.fromEntries(d.agents.map(a => [a.id, a.nom])), actifs = d.projets.some(p => ["file", "en_cours"].includes(p.etat));
        const ETAT = { file: "En attente", en_cours: "En cours", termine: "Terminé", terminee: "Terminé", echec: "Échec", annule: "Arrêté", annulee: "Arrêté", interrompu: "Interrompu", interrompue: "Interrompu" };
        return d.agents.filter(a => a.question).map(a => titre(perso(a.nom)) + question("equipe_repondre", a.question)).join("") + saisie("equipe", "Que doit faire l'équipe ?", "Confier", 900)
          + (actifs ? bouton("equipe_arreter", "Arrêter l'équipe", {}, "hf-large danger") : "")
          + d.projets.map(p => `<article class="hb-pan hf-carte"><b translate="no">${esc(p.titre)}</b><small><span>${ETAT[p.etat] || esc(p.etat)}</span> · ${quand(p.debut)}</small>
              ${p.parties.length ? `<div class="hf-parts" translate="no">${p.parties.map(x => `<i class="${x.etat === "ok" || x.etat === "a_verifier" ? "ok" : x.etat === "en_cours" ? "va" : x.etat === "attente" ? "" : "ko"}">${esc(noms[x.agent] || x.agent)}</i>`).join("")}</div>` : ""}
              ${p.resume ? `<p translate="no">${esc(p.resume)}</p>` : ""}${p.rapport ? bouton("rapport", "Lire le rapport", { id: p.id }) : ""}</article>`).join("")
          + titre("Les membres") + `<ul class="hf-liste">${d.agents.map(a => ligne(`<i class="hf-pion ${esc(a.etat)}" style="--c:${/^#[0-9a-f]{3,8}$/i.test(a.couleur) ? a.couleur : "var(--accent)"}"></i>`, perso(a.nom), `<span>${esc(a.metier)}</span>${a.etape ? ` · ${perso(a.etape)}` : ""}`,
            `<em>${{ libre: "Libre", travaille: "Travaille", oui: "Attend ton oui", pause: "En pause" }[a.etat] || ""}</em>`)).join("")}</ul>`;
      },
    },
    taches_fond: {
      nom: "Tâches de fond", dire: "HAPPY y travaille tout seul pendant que tu fais autre chose.", suivre: d => d.taches.some(t => ["file", "en_cours", "attend_oui"].includes(t.etat)) ? 4000 : 15000,
      rendre(d) {
        const ETAT = { file: "En attente", en_cours: "En cours", attend_oui: "Attend ton oui", terminee: "Terminée", echec: "Échec", annulee: "Arrêtée", interrompue: "Interrompue" };
        return saisie("tache_fond", "Ex. : compare trois casques", "Lancer", 600) + (d.taches.map(t => { const vit = ["file", "en_cours", "attend_oui"].includes(t.etat);
          return `<article class="hb-pan hf-carte"><b translate="no">${esc(t.titre)}</b><small><span>${ETAT[t.etat] || esc(t.etat)}</span> · ${quand(t.debut)}</small>${vit ? `<i class="hf-barre" style="--p:${Math.max(3, Math.min(100, +t.pct || 0))}%"></i>${t.etape ? `<p translate="no">${esc(t.etape)}</p>` : ""}` : ""}
            ${t.question ? question("fond_repondre", { ...t.question, id: t.id }) : ""}${!vit && (t.resume || t.erreur) ? `<p translate="no">${esc(t.resume || t.erreur)}</p>` : ""}
            <div class="hf-rang">${vit ? bouton("fond_annuler", "Arrêter", { id: t.id }, "danger") : (t.etat === "terminee" ? bouton("fond_detail", "Voir le résultat", { id: t.id }, "plein") : bouton("fond_relancer", "Relancer", { id: t.id })) + bouton("fond_supprimer", "Supprimer", { id: t.id })}</div></article>`; }).join("") || vide("Aucune tâche de fond."));
      },
    },
    musique: {
      nom: "Musique", dire: "Ce qui joue sur le PC.", suivre: () => 5000,
      rendre: d => `<div class="hb-pan hf-disque">${ico('<path d="M9 18V5l11-2v13"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="17.5" cy="16" r="2.5"/>')}<b translate="no">${esc(d.titre) || "—"}</b><small>${d.titre ? perso(d.source) : "Rien ne joue, ou le lecteur n'est pas reconnu."}</small></div>
        <div class="hf-lecteur">${[["precedent", "Morceau précédent", '<path d="M6 5v14M19 5 9 12l10 7z"/>'], ["lecture", "Pause ou lecture", '<path d="M5 4v16l9-8zM17 5v14M21 5v14"/>'], ["suivant", "Morceau suivant", '<path d="M18 5v14M5 5l10 7-10 7z"/>'],
          ["volume-", "Moins fort", '<path d="M4 9v6h4l5 4V5L8 9zM17 12h5"/>'], ["muet", "Couper le son", '<path d="M4 9v6h4l5 4V5L8 9zM17 9l5 6M22 9l-5 6"/>'], ["volume+", "Plus fort", '<path d="M4 9v6h4l5 4V5L8 9zM17 12h5M19.5 9.5v5"/>']]
          .map(([a, n, d2]) => `<button type="button" data-a="son" data-son="${a}" aria-label="${n}">${ico(d2)}</button>`).join("")}</div>`,
    },
    meteo: {
      nom: "Météo", dire: "Chez toi, aujourd'hui et les deux jours suivants.", garder: true,
      rendre: d => `<div class="hb-pan hf-disque"><b class="hf-temp" translate="no">${esc(d.temp)}</b><small><span>${esc(d.ciel)}</span>${d.ville ? ` · ${perso(d.ville)}` : ""}</small>${d.detail ? `<small>${esc(d.detail)}</small>` : ""}</div>
        <ul class="hf-liste">${d.jours.map(j => ligne("", jourMot(j.date, { weekday: "long", day: "numeric", month: "long" }), `<span>${esc(j.ciel)}</span>${j.pluie ? ` · <span>Pluie ${j.pluie} %</span>` : ""}`, `<em translate="no">${esc(j.min)}° / ${esc(j.max)}°</em>`)).join("") || `<li class="hf-vide">Les prévisions ne répondent pas pour l'instant.</li>`}</ul>`,
    },
    ia: {
      nom: "Mes IA", dire: "Qui répond, et combien tu consommes. Les clés restent sur le PC.",
      rendre(d) {
        const max = Math.max(1, ...d.jours.map(j => j.jetons));
        return `<div class="hb-pan hf-disque"><small>IA active</small><b translate="no">${esc(d.actif) || "—"}</b></div><ul class="hf-liste">${d.ias.map(i => ligne(`<i class="hf-pion ${i.etat === "ok" ? "travaille" : "oui"}"></i>`, perso(i.nom), `${i.modele ? perso(i.modele) + " · " : ""}<span>${nombre(i.jour.appels)} demandes aujourd'hui</span>`,
            `<em>${{ ok: "Prête", pause: "En pause", reconnecter: "À reconnecter" }[i.etat] || ""}</em>`)).join("") || `<li class="hf-vide">Aucune IA connectée : ouvre « Mes IA » sur le PC.</li>`}</ul>
          ${d.jours.some(j => j.jetons) ? titre("Jetons, 7 derniers jours") + `<div class="hf-histo">${[...d.jours].reverse().map(j => `<span><b translate="no">${j.jetons >= 1000 ? Math.round(j.jetons / 1000) + "k" : j.jetons}</b><i style="--p:${Math.round(100 * j.jetons / max)}%"></i><small translate="no">${esc(jourDe(j.date).toLocaleDateString(locale(), { weekday: "narrow" }))}</small></span>`).join("")}</div>` : ""}`;
      },
    },
    entretien: {
      nom: "Entretien", dire: "La santé de ton téléphone, du PC et de HAPPY. Les réparations se valident sur le PC.", suivre: d => d.en_cours ? 3000 : 0,
      rendre(d) {
        const NIV = { ok: "ok", alerte: "moyen", attention: "moyen", ko: "ko", probleme: "ko" };
        const points = l => `<ul class="hf-liste">${l.join("")}</ul>`, souci = d.controles.filter(c => NIV[c.statut] !== "ok");
        const tel = window.HAPPY_SANTE?.derniere(), ordre = tel ? [...tel.controles].sort((a, b) => (a.etat === "ok") - (b.etat === "ok")) : [];
        return `${titre("Ton téléphone")}${tel ? `<p class="hf-mot"><span>Dernier diagnostic</span> : ${quand(tel.t / 1000)}</p>` + points(ordre.map(c => ligne(`<i class="hf-feu ${c.etat === "ok" ? "ok" : "moyen"}"></i>`, esc(c.nom), `<span>${esc(c.detail)}</span>${c.aide ? `<br><span>${esc(c.aide)}</span>` : ""}`))) : ""}${bouton("tel_examiner", "Vérifier mon téléphone", {}, "hf-large plein")}
          ${window.HAPPY_SANTE?.iphone && !ordre.some(c => c.nom === "Batterie") ? `<p class="hf-mot">L'iPhone ne montre pas sa batterie à une appli web, mais un raccourci peut l'envoyer à HAPPY.</p>${bouton("tel_batterie", "Ajouter la batterie", {}, "hf-large")}` : ""}
          ${titre("Ton PC")}<div class="hb-pan hf-disque"><b class="hf-temp" translate="no">${d.score == null ? "—" : d.score + "/100"}</b><small>${d.t ? "<span>Dernière analyse</span> : " + quand(d.t) : "Pas encore d'analyse aujourd'hui."}</small>${d.gain && d.conseils.length ? `<small><span>Place à gagner</span> : ${perso(d.gain)}</small>` : ""}</div>
          ${d.en_cours ? `<p class="hf-attente">${d.en_cours === "analyse" ? "Analyse en cours…" : "Réparation en cours…"}</p>` : bouton("analyser", "Analyser mon PC", {}, "hf-large plein")}
          ${d.constats.length ? titre("Ce que j'ai vu") + points(d.constats.map(c => ligne(`<i class="hf-feu ${NIV[c.niveau] || ""}"></i>`, `<span class="hf-fin">${esc(c.texte)}</span>`, ""))) : ""}
          ${d.conseils.length ? titre("À faire sur le PC") + points(d.conseils.map(c => ligne("", esc(c.titre), esc(c.pourquoi)))) : ""}
          ${titre("HAPPY")}${points((souci.length ? souci : []).map(c => ligne(`<i class="hf-feu ${NIV[c.statut] || ""}"></i>`, esc(c.libelle), `${esc(c.detail)}${c.aide ? `<br>${esc(c.aide)}` : ""}`)).concat(souci.length ? [] : [ligne('<i class="hf-feu ok"></i>', "Tout va bien.", "")]))}`;
      },
    },
    applis: {
      nom: "Applis", dire: "Tes mini-applis, créées par HAPPY. Elles gardent leurs données sur le PC.", suivre: d => d.en_cours ? 3000 : 0,
      rendre: d => (d.en_cours ? `<p class="hf-attente"><span>${esc(d.en_cours)}</span>…</p>` : saisie("appli", "Ex. : un compteur de verres d'eau", "Créer", 600)) + (d.resultat ? `<p class="hf-mot">${esc(d.resultat)}</p>` : "")
        + `<ul class="hf-liste">${d.applis.map(a => `<li class="hb-pan"><button type="button" class="hf-ouvre" data-a="appli_ouvrir" data-id="${esc(a.id)}" data-nom="${esc(a.titre)}"><b translate="no">${esc(a.titre)}</b><small translate="no">${esc(a.demande)}</small></button>${croix("appli_supprimer", { id: a.id, nom: a.titre }, "Supprimer cette appli")}</li>`).join("") || `<li class="hf-vide">Aucune appli pour l'instant : décris celle que tu veux.</li>`}</ul>`,
    },
    modeles: {
      nom: "3D", dire: "Tes hologrammes, à tourner et à démonter du bout du doigt.", garder: false, suivre: d => d.en_cours ? 1500 : 0,
      rendre(d) {
        const carte = (m, a, img, petit) => `<button type="button" class="hf-modele hb-pan" data-a="${a}" data-id="${esc(m.fichier || m.id)}"><span class="hf-image">${img}</span><b translate="no">${esc(m.nom)}</b>${petit ? `<small translate="no">${esc(petit)}</small>` : ""}</button>`;
        const image = u => u ? `<img alt="" ${u.startsWith("/modeles/") ? `src="${esc(u)}"` : `data-img="${esc(u)}"`}>` : ico(I.modeles), photo = m => m.type === "happy" ? `/modeles/apercus/${m.fichier}.webp` : m.vignette ? `3d/vignette?nom=${encodeURIComponent(m.fichier)}&v=${m.vignette}` : "";
        const t = d.en_cours, miens = d.modeles.filter(m => m.type !== "happy"), happy = d.modeles.filter(m => m.type === "happy");
        return `<form class="hf-chercher3d hb-pan" data-form="modele" autocomplete="off"><input name="texte" maxlength="300" placeholder="Une fusée, un dragon…" aria-label="Quel modèle 3D ?" enterkeyhint="search" value="${esc(S.voulu)}"><div>${`<button type="submit">Chercher</button>`}${bouton("modele_creer", "Créer")}</div></form>`
          + (t ? `<div class="hf-carte hb-pan"><b translate="no">${esc(t.quoi)}</b><small>${esc(t.etape)}…</small><i class="hf-barre" style="--p:${+t.pct || 4}%"></i></div>` : "")
          + (S.trouves ? `<div class="hf-entete">${titre("Trouvés sur Internet")}${bouton("modele_oublier", "Fermer")}</div>` + (S.trouves.length ? `<div class="hf-modeles">${S.trouves.map(m => carte(m, "modele_installer", image("3d/apercu?id=" + encodeURIComponent(m.id)), m.auteur)).join("")}</div>` : vide("Rien trouvé. Essaie d'autres mots, ou touche « Créer ».")) : "")
          + (miens.length ? titre("Ma collection") + `<div class="hf-modeles">${miens.map(m => carte(m, "modele_ouvrir", image(photo(m)))).join("")}</div>` : "")
          + titre("Les modèles de HAPPY") + `<div class="hf-modeles">${happy.map(m => carte(m, "modele_ouvrir", image(photo(m)))).join("")}</div>`;
      },
    },
    journal: {
      nom: "Journal", dire: "Ce que HAPPY a fait, sur le PC et depuis le téléphone.",
      rendre: d => `<ul class="hf-liste">${d.lignes.map(l => ligne(`<i class="hf-feu ${/echec/i.test(l.statut) ? "ko" : /fait/i.test(l.statut) ? "ok" : "moyen"}"></i>`, esc(l.quoi), `${quand(l.t)}${l.detail ? ` · ${perso(l.detail)}` : ""}`)).join("") || `<li class="hf-vide">Rien pour l'instant.</li>`}</ul>`,
    },
  };

  /** Un appareil de la maison : l'interrupteur à droite, les réglages dessous. Une serrure se verrouille, elle ne s'ouvre pas d'ici. */
  function appareil(a) {
    const b = (quoi, texte, valeur = "", c = "") => bouton("maison", texte, { id: a.id, quoi, valeur }, c), rang = (...x) => x.join("") ? `<div class="hf-rang">${x.join("")}</div>` : "";
    const inter = `<button type="button" class="hf-inter" role="switch" aria-checked="${!!a.allume}" aria-label="Allumer ou éteindre" data-a="maison" data-id="${esc(a.id)}" data-quoi="${a.allume ? "éteindre" : "allumer"}"><i></i></button>`;
    const regle = (quoi, nom, v) => v == null ? "" : `<label class="hf-regle"><span>${nom}</span><input type="range" min="0" max="100" value="${+v}" data-id="${esc(a.id)}" data-quoi="${quoi}"></label>`;
    let droite = "", dessous = "", dit = a.absent ? "Ne répond pas" : a.allume ? "Allumé" : "Éteint";
    if (a.absent || a.oubliee) dit = a.oubliee ? "À reconnecter sur le PC" : dit;
    else if (["light", "switch", "fan", "input_boolean", "humidifier", "water_heater"].includes(a.type)) { droite = inter; if (a.type === "light" && a.allume) dessous = regle("luminosité", "Lumière", a.niveau); }
    else if (a.type === "tele") { droite = inter; if (a.allume) dessous = regle("volume", "Volume", a.volume) + rang(b(a.muet ? "remettre le son" : "muet", a.muet ? "Remettre le son" : "Couper le son"), b("pause", "Pause"), b("lecture", "Lecture")) + rang(...(a.applis || []).slice(0, 8).map(x => b("lancer", perso(x.nom), x.nom, x.id === a.app ? "plein" : ""))); }
    else if (a.type === "ps5") { droite = a.associee ? inter : ""; dessous = rang(a.entree ? b("jouer", "Jouer", "", "plein") : "", a.entree ? b("fini", "Fini de jouer") : ""); }
    else if (a.type === "cover") { dit = a.ouverture > 0 ? "Ouvert" : "Fermé"; dessous = rang(b("ouvrir", "Ouvrir"), b("stop", "Stop"), b("fermer", "Fermer")); }
    else if (a.type === "climate") { dit = a.mesure != null ? `<span translate="no">${esc(a.mesure)}°</span>` : dit; if (a.consigne != null) droite = `<span class="hf-degres">${b("température", "−", a.consigne - .5)}<b translate="no">${esc(a.consigne)}°</b>${b("température", "+", a.consigne + .5)}</span>`; }
    else if (a.type === "media_player") dessous = rang(b("lecture", "Lecture"), b("pause", "Pause"), b("éteindre", "Éteindre"));
    else if (a.type === "vacuum") dessous = rang(b("lancer", "Nettoyer", "", "plein"), b("base", "Rentrer"));
    else if (a.type === "lock") { dit = a.allume ? "Ouverte" : "Verrouillée"; dessous = a.allume ? rang(b("verrouiller", "Verrouiller", "", "plein")) : ""; }
    else if (a.type === "scene" || a.type === "script") { dit = "Ambiance"; droite = b("allumer", "Lancer"); }
    else if (a.type === "sensor") { dit = ""; droite = `<em translate="no">${esc(a.mesure)}</em>`; }
    return `<li class="hb-pan${a.allume ? " on" : ""}"><div><span class="hf-mots"><b translate="no">${esc(a.nom)}</b><small>${dit ? `<span>${dit}</span>` : ""}${a.detail ? ` · ${perso(a.detail)}` : ""}</small></span>${droite}</div>${dessous}</li>`;
  }

  // ---------- la feuille d'accueil : toutes les fonctions ----------
  const I = {
    agenda: '<path d="M4 6h16v14H4zM4 10h16M8 3v4M16 3v4"/>', notes: '<path d="M5 3h10l4 4v14H5zM9 11h6M9 15h6"/>', courses: '<path d="M3 5h3l2.2 10h10.3L21 8H7"/><circle cx="10" cy="19.5" r="1.3"/><circle cx="17" cy="19.5" r="1.3"/>',
    taches: '<path d="M4 6l2 2 3-4M4 14l2 2 3-4M12 7h8M12 15h8"/>', reviser: '<path d="M4 7l8-4 8 4-8 4zM8 9.5V15c2.500 2 5.500 2 8 0V9.500M20 7v6"/>', minuteur: '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l3 2M9 2h6"/>',
    maison: '<path d="M4 11l8-7 8 7v9H4zM10 20v-6h4v6"/>', reseau: '<path d="M2 9a15 15 0 0 1 20 0M5.500 12.500a10 10 0 0 1 13 0M9 16a5 5 0 0 1 6 0"/><circle cx="12" cy="19.500" r="1"/>', meteo: '<circle cx="9" cy="9" r="3.500"/><path d="M9 2v1.500M2 9h1.500M4 4l1 1M14 4l-1 1M8 19h9a3.500 3.500 0 0 0 0-7 5 5 0 0 0-9.500 1.500A2.800 2.800 0 0 0 8 19z"/>',
    musique: '<path d="M9 18V5l11-2v13"/><circle cx="6.500" cy="18" r="2.500"/><circle cx="17.500" cy="16" r="2.500"/>', pc: '<path d="M3 4h18v12H3zM8 20h8M12 16v4"/>', modes: '<circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 0 0 16z"/>',
    equipe: '<circle cx="8" cy="8" r="3"/><circle cx="17" cy="9" r="2.500"/><path d="M2.500 19c.5-4 2.500-6 5.500-6s5 2 5.500 6M15 14c3 0 5 1.500 5.500 5"/>', taches_fond: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.600 5.600l2.800 2.800M15.600 15.600l2.800 2.800M5.600 18.400l2.800-2.800M15.600 8.400l2.800-2.800"/>',
    memoire: '<path d="M12 4a4 4 0 0 0-7 3 4 4 0 0 0-1 7 4 4 0 0 0 8 4zM12 4a4 4 0 0 1 7 3 4 4 0 0 1 1 7 4 4 0 0 1-8 4zM12 4v14"/>', applis: '<path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM17 14v6M14 17h6"/>', ia: '<path d="M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4"/>',
    scanner: '<path d="M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4"/><path d="M8 9h8v6H8z"/>',
    tablette: '<path d="M3 5h18v14H3z"/><path d="M6 9h4v6H6zM14 9h4v6h-4z"/>',
    modeles: '<path d="M12 3l8 4.500v9L12 21l-8-4.500v-9zM4 7.500l8 4.500 8-4.500M12 12v9"/>',
    entretien: '<path d="M3 12h4l2-6 4 12 2-6h6"/>', journal: '<path d="M5 4h14v16H5zM9 8h6M9 12h6M9 16h3"/>', reglages: '<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.600 5.600l2 2M16.400 16.400l2 2M5.600 18.400l2-2M16.400 7.600l2-2"/>',
  };
  const AILLEURS = { courses: ["Courses", () => H.courses()], taches: ["À faire", () => H.taches()], reviser: ["Réviser", () => { H.fermer(); document.querySelector("#btn-reviser")?.click(); }], minuteur: ["Minuteur", () => H.minuteur()],
    reseau: ["Réseau", () => H.reseau()], pc: ["Mon PC", () => H.pc()], modes: ["Modes", () => H.modes()], reglages: ["Réglages", () => H.reglages()],
    scanner: ["Scanner", () => import("/m-scanner.js").then(m => { H.fermer(); return m.ouvrirScanner(); }).catch(() => M().alerte("PC injoignable : réessaie."))],
    tablette: ["Tablette", () => import("/m-tablette.js").then(m => { H.fermer(); m.ouvrirTablette(); }).catch(() => M().alerte("PC injoignable : réessaie."))] };
  const GROUPES = [["Ma journée", ["agenda", "taches", "notes", "courses", "minuteur", "reviser"]], ["Chez moi", ["maison", "reseau", "meteo", "musique", "pc", "entretien"]], ["HAPPY", ["modeles", "tablette", "scanner", "equipe", "taches_fond", "memoire", "applis", "ia", "journal", "modes", "reglages"]]];
  // les quatre raccourcis de l'accueil (style épuré), au choix dans « Tout » ; le plus ancien cède sa place au nouveau
  const EPURE = document.documentElement.classList.contains("epure"), DE_BASE = ["agenda", "taches", "courses", "minuteur"]; let choix = false;
  function raccourcis() { let l = []; try { l = JSON.parse(localStorage.getItem("happy.m.raccourcis")) || []; } catch {} l = Array.isArray(l) ? l.filter(p => PAGES[p] || AILLEURS[p]) : []; return l.length ? l : DE_BASE; }
  function choisir(p) { let l = raccourcis().slice(); l = l.includes(p) ? l.filter(x => x !== p) : [...l, p].slice(-4); try { localStorage.setItem("happy.m.raccourcis", JSON.stringify(l)); } catch {} poserRaccourcis(); sommaire(); }
  function poserRaccourcis() {
    const z = document.querySelector("#page-accueil .acc-raccourcis"); if (!EPURE || !z) return;
    z.querySelectorAll(".hf-racc").forEach(b => b.remove());
    z.insertAdjacentHTML("beforeend", raccourcis().map(p => `<button type="button" class="hf-racc" data-raccourci="${p}">${ico(I[p])}<span>${PAGES[p] ? PAGES[p].nom : AILLEURS[p][0]}</span></button>`).join(""));
  }
  function sommaire() {
    arreterSuivi(); S.page = ""; S.numero++; f.dataset.ouverte = "";
    f.querySelector("#hf-retour").hidden = true; f.querySelector("#hf-titre").textContent = "Tout HAPPY"; sous.textContent = choix ? "Touche les quatre que tu veux sur l'accueil." : "Les fonctions du PC, sur ton téléphone."; info.textContent = "";
    corps.innerHTML = GROUPES.map(([nom, l]) => titre(nom) + `<div class="hf-tuiles">${l.filter(p => (p !== "reseau" || H.reseauVisible()) && !(!choix && (p === "pc" || p === "modeles"))).map(p => `<button type="button" class="hb-pan" data-page="${p}"${choix ? ` aria-pressed="${raccourcis().includes(p)}"` : ""}>${ico(I[p])}<span>${PAGES[p] ? PAGES[p].nom : AILLEURS[p][0]}</span></button>`).join("")}</div>`).join("")
      + (EPURE ? `<button type="button" class="hf-large" data-choix>${choix ? "C'est bon" : "Choisir les raccourcis de l'accueil"}</button>` : "")
      + vide("L'atelier, les projets de code, les clés et les permissions restent sur le PC : ils ont besoin d'un grand écran ou de ta présence.");
  }

  // ---------- charger, afficher, suivre ----------
  const cleGardee = p => "happy.f." + p;
  const garder = (p, d) => { try { localStorage.setItem(cleGardee(p), JSON.stringify({ t: Date.now() / 1000, d })); } catch {} };
  const garde = p => { try { return JSON.parse(localStorage.getItem(cleGardee(p))); } catch { return null; } };
  function arreterSuivi() { clearTimeout(S.minuterie); S.minuterie = null; }
  const occupe = () => { const a = document.activeElement; return corps.contains(a) && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && a.type !== "range" || S.glisse; };
  function peindre() {
    const p = PAGES[S.page]; if (!p || !S.d) return;
    const haut = f.scrollTop, ecrits = [...corps.querySelectorAll("textarea")].map(t => t.value);
    corps.innerHTML = S.d.dispo === false ? vide("Cette fonction n'est pas disponible sur ce PC.") : p.rendre(S.d);
    corps.querySelectorAll("textarea").forEach((t, i) => { if (ecrits[i]) t.value = ecrits[i]; });          // ce que tu étais en train d'écrire reste là
    f.scrollTop = haut; if (S.page === "modeles") images3d();
  }
  async function charger(silence) {
    const nom = S.page, p = PAGES[nom], n = ++S.numero; if (!p) return;
    arreterSuivi(); if (!silence && !S.d) corps.innerHTML = `<p class="hf-attente">Lecture sur le PC…</p>`;
    const r = await M().api(p.adresse ? p.adresse() : "f/" + nom, undefined, 25000);
    if (n !== S.numero || S.page !== nom || f.hidden) return;
    if (r && r.ok) { S.d = r; info.textContent = ""; if (p.garder) garder(nom, r); if (S.page === "modeles") suite3d(r); if (!silence || !occupe()) peindre(); }
    else {
      const g = p.garder && garde(nom);
      if (g && !S.d) { S.d = g.d; peindre(); }
      if (g && S.d === g.d) info.innerHTML = `<span>Hors ligne, tel que lu le</span> ${quand(g.t)}`;
      else { info.textContent = r && r.statut === 404 && !r.message ? "Ton PC a une version de HAPPY plus ancienne : mets-la à jour." : (r && (r.message || r.erreur)) || "PC injoignable."; if (!S.d) corps.innerHTML = bouton("recharger", "Réessayer", {}, "hf-large"); }
    }
    suivre();
  }
  function suivre() {
    const p = PAGES[S.page], dans = p && p.suivre && S.d ? p.suivre(S.d) : 0; arreterSuivi(); if (!dans) return;
    S.minuterie = setTimeout(() => { if (f.hidden || !S.page) return; if (document.hidden) return suivre(); charger(true); }, dans);
  }
  function ouvrir(nom, duSommaire) {                                                // ouverte par la barre ou un raccourci, une page n'a pas de « retour » vers le sommaire
    if (AILLEURS[nom]) return AILLEURS[nom][1]();
    if (f.hidden) H.ouvrir(f);
    const p = PAGES[nom]; if (!p) return sommaire();
    if (nom === "agenda") S.jour = iso(new Date()); f.dataset.ouverte = nom;
    Object.assign(S, { page: nom, d: null, cherche: "", ouvert: "", ajout: false });
    f.querySelector("#hf-retour").hidden = !duSommaire; f.querySelector("#hf-titre").textContent = p.nom; sous.textContent = p.dire; info.textContent = ""; f.scrollTop = 0;
    charger();
  }
  /** Une action : le PC répond, on dit ce qu'il en est, on relit la page. */
  async function agir(page, c, delai) {
    const r = await M().api("f/" + page, c, delai || 25000);
    if (!r || !r.ok) M().alerte((r && (r.message || r.erreur)) || "PC injoignable : réessaie."); else if (r.message) M().alerte(r.message);
    return r || {};
  }
  const sur = async (b, page, c, delai) => { b.disabled = true; const r = await agir(page, c, delai); b.disabled = false; if (S.page) charger(true); return r; };

  const lecture = document.createElement("div"); lecture.id = "hf-lecture"; lecture.hidden = true; document.body.appendChild(lecture);          // un rapport, un résultat : en grand
  function lire(titre_, texte) {
    lecture.innerHTML = `<header><b translate="no">${esc(titre_)}</b><button type="button" data-l="copier">Copier</button><button type="button" data-l="fermer" aria-label="Fermer">${ico('<path d="M6 6l12 12M18 6 6 18"/>')}</button></header><div class="corps md" translate="no"></div>`;
    const z = lecture.querySelector(".corps"); M().formater(z, texte);
    lecture.hidden = false; lecture._texte = texte;
  }
  lecture.addEventListener("click", async e => { const b = e.target.closest("[data-l]"); if (!b) return; if (b.dataset.l === "fermer") { lecture.hidden = true; return; } try { await navigator.clipboard.writeText(lecture._texte); M().alerte("Copié."); } catch { M().alerte("Copie impossible sur ce téléphone."); } });

  const ACTES = {
    recharger: () => { S.d = null; charger(); },
    jour: b => { S.jour = b.dataset.jour; S.ajout = false; charger(true); },
    ajout: () => { S.ajout = !S.ajout; peindre(); if (S.ajout) corps.querySelector("[name=titre]").focus(); },
    rappel_supprimer: b => confirm("Supprimer ce rappel ?") && sur(b, "agenda", { action: "supprimer", id: +b.dataset.id }),
    note_supprimer: b => confirm("Supprimer cette note ?") && sur(b, "notes", { action: "supprimer", i: +b.dataset.i, date: b.dataset.date }),
    epingler: b => sur(b, "memoire", { action: "epingler", id: id(b.dataset.id), epingle: b.dataset.v === "1" }),
    souvenir_supprimer: b => confirm("Effacer ce souvenir ? HAPPY l'oubliera pour de bon.") && sur(b, "memoire", { action: "supprimer", id: id(b.dataset.id), confirme: true }),
    maison: b => {
      if (b.getAttribute("role") === "switch") b.setAttribute("aria-checked", String(b.dataset.quoi === "allumer"));          // la lampe répond sous le doigt ; le vrai état suit
      return sur(b, "maison", { action: "agir", id: b.dataset.id, quoi: b.dataset.quoi, valeur: b.dataset.valeur || "" });
    },
    equipe_repondre: b => sur(b, "equipe", { action: "repondre", id: b.dataset.id === "edge" ? "edge" : +b.dataset.id, oui: b.dataset.oui === "1" }),
    equipe_arreter: b => confirm("Arrêter l'équipe ? Ce qui est déjà fait reste fait.") && sur(b, "equipe", { action: "arreter" }),
    rapport: async b => { b.disabled = true; const r = await agir("equipe", { action: "rapport", id: +b.dataset.id }); b.disabled = false; if (r.ok) lire(r.titre || "Rapport", r.rapport || ""); },
    fond_repondre: b => sur(b, "taches_fond", { action: "repondre", id: +b.dataset.id, oui: b.dataset.oui === "1" }),
    fond_annuler: b => sur(b, "taches_fond", { action: "annuler", id: +b.dataset.id }),
    fond_relancer: b => sur(b, "taches_fond", { action: "relancer", id: +b.dataset.id }),
    fond_supprimer: b => confirm("Supprimer cette tâche et son résultat ?") && sur(b, "taches_fond", { action: "supprimer", id: +b.dataset.id }),
    fond_detail: async b => { b.disabled = true; const r = await agir("taches_fond", { action: "detail", id: +b.dataset.id }); b.disabled = false; if (r.ok) lire(r.tache.titre, r.tache.resultat || r.tache.resume || ""); },
    modele_creer: async () => {
      const t = corps.querySelector("[data-form=modele] input").value.trim(); if (t.length < 2) return M().alerte("Dis-moi quoi créer, par exemple : une fusée avec quatre ailerons.");
      const r = await agir("modeles", { action: "creer", texte: t }); if (r.ok) { S.attend3d = true; S.voulu = ""; S.trouves = null; charger(true); f.scrollTop = 0; }
    },
    tel_batterie: () => { window.HAPPY_M.allerPage("reglages"); setTimeout(() => document.querySelector("#carte-batterie")?.scrollIntoView({ block: "start" }), 450); },
    tel_examiner: () => { window.HAPPY_SCENE.demander("telephone"); window.addEventListener("happy:scene-finie", () => peindre(), { once: true }); },
    modele_oublier: () => { S.trouves = null; S.voulu = ""; peindre(); },
    modele_installer: async b => { b.disabled = true; const r = await agir("modeles", { action: "installer", id: b.dataset.id }); b.disabled = false; if (r.ok) { S.attend3d = true; f.scrollTop = 0; charger(true); } },
    modele_ouvrir: b => ouvrir3d(S.d.modeles.find(m => m.fichier === b.dataset.id)),
    son: async b => { const r = await M().api("telecommande", { action: b.dataset.son }); if (!r || !r.ok) M().alerte((r && r.erreur) || "PC injoignable."); setTimeout(() => S.page === "musique" && charger(true), 900); },
    analyser: b => sur(b, "entretien", { action: "analyser" }),
    appli_ouvrir: b => ouvrirAppli(b),
    appli_supprimer: b => confirm("Supprimer cette appli et ses données ?") && sur(b, "applis", { action: "supprimer", id: b.dataset.id, confirme: true }),
  };
  const id = v => /^\d+$/.test(v) ? +v : v;                                       // un identifiant peut être un nombre ou un texte
  const FORMES = {
    note: t => agir("notes", { action: "ajouter", texte: t }), souvenir: t => agir("memoire", { action: "ajouter", texte: t }), equipe: t => agir("equipe", { action: "confier", texte: t }),
    modele: async t => { S.voulu = t; const r = await agir("modeles", { action: "chercher", texte: t }, 60000); if (r.ok) { S.trouves = r.resultats; document.activeElement?.blur(); } return r; },
    tache_fond: t => agir("taches_fond", { action: "lancer", texte: t }), appli: t => agir("applis", { action: "creer", texte: t }),
  };
  f.querySelector("#hf-retour").onclick = () => { f.scrollTop = 0; sommaire(); };
  corps.addEventListener("click", e => {
    if (e.target.closest("[data-choix]")) { choix = !choix; sommaire(); if (choix) f.scrollTop = 0; return; }
    const p = e.target.closest("[data-page]"); if (p) return choix ? choisir(p.dataset.page) : ouvrir(p.dataset.page, true);
    const b = e.target.closest("[data-a]"); if (b && ACTES[b.dataset.a]) ACTES[b.dataset.a](b);
  });
  corps.addEventListener("submit", async e => {
    e.preventDefault(); const z = e.target, b = z.querySelector("[type=submit]"), v = Object.fromEntries(new FormData(z)); b.disabled = true;
    const r = z.dataset.form === "rappel" ? await agir("agenda", { action: "ajouter", titre: v.titre, quand: `${v.jour} ${v.heure}`, avant: +v.avant, repete: v.repete }) : await FORMES[z.dataset.form](String(v.texte).trim());
    b.disabled = false; if (!r.ok) return;
    if (z.dataset.form !== "modele") z.reset(); z.querySelector("textarea")?.blur(); if (z.dataset.form === "rappel") { S.ajout = false; S.jour = v.jour; } charger(true);
  });
  corps.addEventListener("input", e => {
    if (e.target.id === "hf-cherche") { S.cherche = e.target.value; const n = e.target.selectionStart; peindre(); const c = corps.querySelector("#hf-cherche"); c.focus(); c.setSelectionRange(n, n); }
    if (e.target.tagName === "TEXTAREA") { e.target.style.height = "auto"; e.target.style.height = Math.min(160, e.target.scrollHeight) + "px"; }
    if (e.target.type === "range") S.glisse = true;
  });
  corps.addEventListener("change", e => { if (e.target.type !== "range") return; S.glisse = false; sur(e.target, "maison", { action: "agir", id: e.target.dataset.id, quoi: e.target.dataset.quoi, valeur: e.target.value }); });

  // ---------- la 3D : les images des modèles, puis la visionneuse (m-3d.js, chargée au premier modèle ouvert) ----------
  const vues3d = new Map();                                                         // adresse → image déjà reçue : le jeton ne passe jamais dans une adresse
  const octets = async chemin => { const m = M().S, r = await fetch((m.base || "") + "/api/" + chemin, { headers: { Authorization: "Bearer " + m.jeton } }); if (!r.ok) throw new Error(String(r.status)); return r; };
  const guetteur = new IntersectionObserver(l => l.forEach(async e => {
    if (!e.isIntersecting) return; const i = e.target, u = i.dataset.img; guetteur.unobserve(i);
    try { if (!vues3d.has(u)) vues3d.set(u, octets(u).then(r => r.blob()).then(b => URL.createObjectURL(b))); i.src = await vues3d.get(u); } catch { vues3d.delete(u); i.remove(); }
  }), { root: f, rootMargin: "300px" });
  function images3d() { corps.querySelectorAll("img[data-img]").forEach(i => guetteur.observe(i)); }
  /** Un modèle vient d'être prêt (ou a échoué) : on le dit une fois, et on l'ouvre s'il est attendu ici. */
  function suite3d(d) {
    const x = d.dernier; if (!x || x.t === S.fini3d) return; const premier = !S.fini3d && !S.attend3d; S.fini3d = x.t; if (premier) return;
    M().alerte(x.message); if (x.ok && !f.hidden) { S.trouves = null; const m = d.modeles.find(m => m.fichier === x.fichier); if (m) ouvrir3d(m); }
  }
  const t3 = document.createElement("div"); t3.id = "hf-3d"; t3.hidden = true; document.body.appendChild(t3);
  t3.innerHTML = `<header><button type="button" data-t="fermer" aria-label="Fermer">${ico('<path d="M15 5l-7 7 7 7"/>')}</button><b translate="no"></b><button type="button" data-t="plus" aria-label="Plus d'actions" aria-expanded="false">${ico('<path d="M5 12h.01M12 12h.01M19 12h.01"/>')}</button></header>
    <div class="t3-plus" hidden><button type="button" data-t="pc">Montrer sur le PC</button><button type="button" data-t="renommer">Renommer</button><button type="button" data-t="supprimer">Supprimer</button><p></p></div>
    <div class="t3-scene"><p class="t3-etat" role="status"></p><p class="t3-piece" aria-live="polite" hidden></p></div>
    <footer><label class="t3-ecart" hidden><span>Écarter</span><input type="range" min="0" max="100" value="0"></label><div><button type="button" data-t="reel" aria-pressed="false">Couleurs</button><button type="button" data-t="demonter" aria-pressed="false">Démonter</button><button type="button" data-t="modifier">Modifier</button></div></footer>`;
  const z3 = s => t3.querySelector(s), b3 = n => z3(`[data-t="${n}"]`); let vue3 = null, m3 = null;
  const plus3 = oui => { z3(".t3-plus").hidden = !oui; b3("plus").setAttribute("aria-expanded", String(oui)); };
  const attente3 = b => { b.disabled = true; b.classList.add("occupe"); return () => { b.disabled = false; b.classList.remove("occupe"); }; };
  async function ouvrir3d(m) {
    if (!m) return; const heureux = m.type === "happy"; m3 = m; fermer3d(true); t3.hidden = false; plus3(false);
    z3("header b").textContent = m.nom; z3(".t3-etat").textContent = "Je prépare le modèle…"; z3(".t3-piece").hidden = true; z3(".t3-ecart").hidden = true;
    for (const n of ["renommer", "supprimer"]) b3(n).hidden = heureux; b3("modifier").hidden = !m.modifiable;
    z3(".t3-plus p").textContent = m.auteur ? `${m.auteur}${m.licence ? " · " + m.licence : ""}` : "";
    for (const n of ["reel", "demonter"]) { b3(n).setAttribute("aria-pressed", "false"); b3(n).disabled = true; b3(n).hidden = false; }
    const toile = document.createElement("canvas"); toile.setAttribute("aria-label", "Le modèle en 3D"); z3(".t3-scene").prepend(toile);
    try {
      const { creerVue } = await import("/m-3d.js"); if (m3 !== m || t3.hidden) return;
      vue3 = creerVue({ toile, dire: n => { z3(".t3-piece").textContent = n; z3(".t3-piece").hidden = !n; }, lireOctets: async n => (await octets("3d/fichier?nom=" + encodeURIComponent(n))).arrayBuffer() });
      const la = vue3, fiche = heureux ? null : (await M().api("f/modeles?fiche=" + encodeURIComponent(m.fichier)))?.fiche; if (la !== vue3) return;
      const r = await la.montrer(m, fiche); if (!r || la !== vue3) return;
      z3(".t3-etat").textContent = ""; b3("reel").hidden = !r.reel; b3("reel").disabled = b3("demonter").disabled = false;
      if (!heureux && !m.vignette) { m.vignette = 1; setTimeout(() => { if (la === vue3) M().api("f/modeles", { action: "vignette", nom: m.fichier, image: la.vignette() }); }, 1800); }
    } catch (e) { console.warn("3D :", e); if (m3 === m) z3(".t3-etat").textContent = navigator.onLine ? "Impossible d'ouvrir ce modèle. Le PC est-il allumé ?" : "Hors ligne : le modèle est sur le PC."; }
  }
  function fermer3d(rouvrir) { vue3?.fermer(); vue3 = null; z3("canvas")?.remove(); if (!rouvrir) { m3 = null; t3.hidden = true; if (S.page === "modeles" && !f.hidden) charger(true); } }
  z3(".t3-ecart input").addEventListener("input", e => vue3?.eclater(e.target.value / 100));
  t3.addEventListener("click", async e => {
    const b = e.target.closest("[data-t]"); if (!b) return plus3(false); const a = b.dataset.t, allume = b.getAttribute("aria-pressed") !== "true";
    if (a === "fermer") return fermer3d(); if (a === "plus") return plus3(z3(".t3-plus").hidden); plus3(false);
    if (a === "reel") { b.setAttribute("aria-pressed", String(allume)); vue3?.rendre(!allume); }
    if (a === "demonter") {
      const fin = attente3(b), r = z3(".t3-ecart input"); await new Promise(ok => setTimeout(ok, 40)); const ok = await vue3?.eclater(allume ? .75 : 0); fin();
      if (!ok) return M().alerte("Ce modèle est d'un seul bloc : rien à démonter."); b.setAttribute("aria-pressed", String(allume)); r.value = 75; z3(".t3-ecart").hidden = !allume;
    }
    if (a === "pc") { const fin = attente3(b); await agir("modeles", { action: "montrer", nom: m3.fichier }); fin(); }
    if (a === "modifier") { const t = prompt("Que faut-il changer dans ce modèle ?"); if (t?.trim() && (S.attend3d = (await agir("modeles", { action: "modifier", nom: m3.fichier, texte: t.trim() })).ok)) fermer3d(); }
    if (a === "renommer") { const t = prompt("Nouveau nom :", m3.nom); if (t?.trim() && (await agir("modeles", { action: "renommer", nom: m3.fichier, texte: t.trim() })).ok) { m3.nom = t.trim(); z3("header b").textContent = m3.nom; } }
    if (a === "supprimer" && confirm("Supprimer ce modèle de ta collection ?") && (await agir("modeles", { action: "supprimer", nom: m3.fichier, confirme: true })).ok) fermer3d();
  });

  // ---------- une mini-appli en plein écran : même cadre isolé que sur le PC, ouvert par un billet à usage unique ----------
  const scene = document.createElement("div"); scene.id = "hf-appli"; scene.hidden = true; document.body.appendChild(scene);
  scene.innerHTML = `<header><b translate="no"></b><button type="button" data-l="modifier">Modifier</button><button type="button" data-l="fermer" aria-label="Fermer">${ico('<path d="M6 6l12 12M18 6 6 18"/>')}</button></header>`;
  let ouverte = "", cadre = null;                                                   // le cadre n'existe que le temps de l'appli
  function poserCadre(url) {
    cadre?.remove(); cadre = null; if (!url) return;
    cadre = document.createElement("iframe"); cadre.sandbox = "allow-scripts allow-forms allow-modals"; cadre.referrerPolicy = "no-referrer"; cadre.title = "Mini-appli"; cadre.src = url; scene.appendChild(cadre);
  }
  async function ouvrirAppli(b) {
    if (M().S.base) return M().alerte("Cette appli est sur l'autre PC : ouvre HAPPY depuis ce PC-là.");
    b.disabled = true; const r = await agir("applis", { action: "ouvrir", id: b.dataset.id }); b.disabled = false; if (!r.ok || !/^\/appli\/[0-9a-f]{6,20}\?b=[\w-]+$/.test(r.url)) return;
    ouverte = b.dataset.id; scene.querySelector("b").textContent = b.dataset.nom; poserCadre(r.url); scene.hidden = false;
  }
  scene.addEventListener("click", async e => {
    const b = e.target.closest("[data-l]"); if (!b) return;
    if (b.dataset.l === "modifier") {
      const t = prompt("Que faut-il changer dans cette appli ?"); if (!t || !t.trim()) return;
      const r = await agir("applis", { action: "modifier", id: ouverte, texte: t.trim() }); if (!r.ok) return;
    }
    scene.hidden = true; ouverte = ""; poserCadre(""); if (S.page === "applis") charger(true);
  });
  addEventListener("message", async e => {                                        // le stockage de l'appli, et rien d'autre : seule la page du cadre ouvert est écoutée
    const d = e.data; if (!cadre || e.source !== cadre.contentWindow || !ouverte || !d || typeof d !== "object") return;
    if (d.jarvis === "dire") return M().alerte(String(d.texte || "").slice(0, 300));
    if (d.jarvis === "erreur" || d.jarvis === "vide") return M().alerte("Cette appli a un souci : « Modifier » demande à HAPPY de la corriger.");
    if (d.jarvis !== "lire" && d.jarvis !== "sauver") return;
    const c = { action: d.jarvis, id: ouverte, cle: String(d.cle).slice(0, 60) }; if (d.jarvis === "sauver") c.valeur = d.valeur;
    const r = await M().api("f/applis", c); if (cadre?.contentWindow === e.source) e.source.postMessage({ jarvisRep: true, id: d.id, valeur: d.jarvis === "sauver" ? !!(r && r.ok) : r && r.ok ? r.valeur ?? null : null }, "*");
  });

  // ---------- l'entrée : un raccourci de l'accueil ; et les liens des raccourcis de l'icône et des notifications ----------
  const entree = document.createElement("button"); entree.type = "button"; entree.className = "verre"; entree.id = "hf-entree";
  entree.innerHTML = `<svg viewBox="0 0 24 24" class="trait" aria-hidden="true"><path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z"/></svg><span>Tout</span>`;
  document.querySelector("#page-accueil .acc-raccourcis")?.appendChild(entree);
  poserRaccourcis(); document.querySelector("#page-accueil .acc-raccourcis")?.addEventListener("click", e => { const b = e.target.closest("[data-raccourci]"); if (b) ouvrir(b.dataset.raccourci); });
  entree.onclick = () => { choix = false; H.ouvrir(f); f.scrollTop = 0; sommaire(); };
  window.HAPPY_FONCTIONS = { ouvrir: n => ouvrir(n), tout: () => entree.onclick(), ouvrir3d, get vue3d() { return vue3; }, connait: n => !!(PAGES[n] || AILLEURS[n]) };
  dispatchEvent(new Event("happy:fonctions"));
})();

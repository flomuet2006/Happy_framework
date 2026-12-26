// H.A.P.P.Y. 6.0 -- assistant de première installation + « Quoi de neuf en 6.0 » (une seule fois après la mise à jour).
// Chargé par app.js : lancerBienvenue(etat, outils). Toutes les étapes sont facultatives, sauf la première ;
// rien n'est envoyé ailleurs que vers le PC (mêmes routes que les Réglages).
import { etapesIA } from "./passerelle.js";
import { configurerVisage } from "./visage.js";
import { dessiner as dessinerLangues } from "./choix-langue.js";
export function lancerBienvenue(etat, o) {
  const { api, P, appliquerTheme, aller, toast } = o;
  if (!etat || !etat.mode || document.getElementById("bienvenue")) return;
  const esc = x => String(x ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const ov = document.createElement("div"); ov.id = "bienvenue"; ov.setAttribute("role", "dialog"); ov.setAttribute("aria-modal", "true");
  ov.innerHTML = `<div class="bv-cadre"><div class="bv-haut"><span class="bv-marque">H.A.P.P.Y. · 6.0</span><div class="bv-points"></div>
    <button class="bv-passer" type="button">${etat.mode === "installation" ? "Passer l'assistant" : "Fermer"}</button></div>
    <div class="bv-corps"></div><div class="bv-bas"><button class="btn bv-prec" type="button">Précédent</button><button class="btn primaire bv-suiv" type="button">Continuer</button></div></div>`;
  document.body.appendChild(ov);
  const corps = ov.querySelector(".bv-corps"), points = ov.querySelector(".bv-points");
  let i = 0;
  const finir = async () => { await api("bienvenue", { action: "terminer" }); ov.classList.add("fin"); setTimeout(() => ov.remove(), 450); };
  const msg = (t, ok) => { const m = corps.querySelector(".bv-msg"); if (m) { m.textContent = t || ""; m.className = "bv-msg " + (ok === false ? "ko" : ok ? "ok" : ""); } };

  // ---------------------------------------------------------------- étapes : installation
  const INSTALLATION = [
    { titre: "Bonjour. Je suis HAPPY.", html: () => `<p class="bv-intro">Ton assistant personnel : je parle, j'écoute, je m'occupe de ton agenda, de tes tâches, de tes révisions, de ton PC et de ta maison. Deux minutes de réglages et on y va.</p>
        <label class="bv-champ">Comment veux-tu que je t'appelle ?<input class="champ" id="bv-prenom" maxlength="40" placeholder="Ton prénom" value="${esc(etat.prenom)}"></label>
        <div class="bv-champ"><span>Dans quelle langue ? <span lang="en" translate="no">(Language)</span></span><div class="lg-choix" role="radiogroup" aria-label="Langue de HAPPY"></div></div>`,
      apres: dessinerLangues,
      avant: async () => { const v = corps.querySelector("#bv-prenom").value.trim(); if (v) await api("bienvenue", { action: "prenom", valeur: v }); return true; } },
    ...etapesIA(o, etat),          // 7.1 : « Bienvenue » → « Connecte ton IA » → « On vérifie » (web/passerelle.js)
    { titre: "Ta voix et la mienne", html: () => `<p class="bv-intro">Choisis le micro que je dois écouter, puis écoute ma voix. Ensuite, dis simplement « Happy » (mode veille) ou clique sur VOCAL.</p>
        <label class="bv-champ">Micro<select class="champ" id="bv-micro"><option value="">Micro par défaut de Windows</option></select></label>
        <div class="rangee bv-rangee"><button class="btn" id="bv-voix" type="button">🔊 Tester ma voix</button></div><p class="bv-msg"></p>`,
      apres: async () => {
        const a = await api("audio"); const sel = corps.querySelector("#bv-micro");
        (a && a.micros || []).forEach(m => { const op = document.createElement("option"); op.value = m.i; op.textContent = m.nom; sel.appendChild(op); });
        if (a && a.micro_index != null) sel.value = String(a.micro_index);
        sel.onchange = async () => { const r = await api("audio", { cle: "micro_index", valeur: sel.value || "defaut" }); msg(r && r.message ? r.message : ""); };
        corps.querySelector("#bv-voix").onclick = async () => { const r = await api("voix/test", {}); msg(r && r.ok ? "Tu m'entends ? Sinon, vérifie le son du PC." : "Pas de voix disponible : Réglages › Audio.", !!(r && r.ok)); };
      } },
    { titre: "Ton visage", html: () => `<p class="bv-intro">Comme sur un téléphone : je retiens ton visage pour te reconnaître à chaque ouverture et passer sur <b>ton</b> profil (ta mémoire, ton prénom).
        Regarde la webcam, puis tourne lentement la tête. Je garde une empreinte de 128 nombres, <b>pas de photo</b>, et rien ne quitte ce PC.</p>
        <div class="rangee bv-rangee"><button class="btn primaire" id="bv-visage" type="button">Configurer mon visage</button></div><p class="bv-msg"></p>
        <p class="bv-note">Facultatif : « Continuer » pour le faire plus tard (Réglages › Profils, ou « apprends mon visage »).</p>`,
      apres: async () => {
        const e = await api("visage");
        if (!e || e.dispo === false || !e.bibliotheque) { msg("La reconnaissance du visage a besoin d'OpenCV (installé par build_exe.bat) : tu pourras la configurer plus tard."); corps.querySelector("#bv-visage").disabled = true; return; }
        corps.querySelector("#bv-visage").onclick = async () => { const r = await configurerVisage(api); msg(r.message || "", !!r.ok); };
      } },
    { titre: "Tes couleurs", html: () => `<p class="bv-intro">Choisis un thème (16 prêts, ou crée le tien plus tard dans Réglages › Général : 3 couleurs et je calcule le reste).</p><div class="themes bv-themes"></div>`,
      apres: () => {
        const z = corps.querySelector(".bv-themes"), cat = P.catalogue();
        P.ORDRE.forEach(n => { const t = P.palette(n, "sombre"), b = document.createElement("button"); b.type = "button"; b.dataset.t = n;
          b.innerHTML = `<i style="--c:${t.accent};--c2:${t.gold};--f:${t.bg}"></i><span>${esc(cat[n].libelle)}</span>`;
          b.onclick = () => { appliquerTheme(n, true); z.querySelectorAll("button").forEach(x => x.classList.toggle("actif", x === b)); }; z.appendChild(b); });
      } },
    { titre: "Tes règles de fond", html: () => `<p class="bv-intro">Des consignes que j'appliquerai à chaque réponse. Coche celles qui te vont (modifiables dans la page Mémoire).</p><div class="bv-consignes"></div>`,
      apres: async () => {
        const r = await api("consignes"); const z = corps.querySelector(".bv-consignes"); if (!r || !r.dispo) return;
        r.exemples.forEach(e => { const l = document.createElement("label"); l.className = "bv-case";
          const deja = r.consignes.some(c => c.texte === e); l.innerHTML = `<input type="checkbox" ${deja ? "checked disabled" : ""}><span>${esc(e)}</span>`; l.dataset.texte = e; z.appendChild(l); });
      },
      avant: async () => { for (const l of corps.querySelectorAll(".bv-case")) { const c = l.querySelector("input"); if (c.checked && !c.disabled) await api("consignes", { action: "regler", cle: "ajouter", valeur: l.dataset.texte }); } return true; } },
    { titre: "Prêt.", html: () => `<p class="bv-intro">Quelques idées pour commencer :</p><ul class="bv-astuces">
        <li>« Happy, quel temps fera-t-il demain ? »</li><li>« Rappelle-moi de réviser le SQL à 18 h »</li>
        <li>« Prépare-moi une fiche sur le modèle OSI et envoie-la sur mon téléphone » <small>(je te propose un plan, tu valides)</small></li>
        <li>« Fais le bilan de ma semaine »</li><li>« Ouvre l'hologramme »</li></ul>
        <p class="bv-note">L'appli téléphone : Réglages › Téléphone. Tu peux relancer cet assistant dans Réglages › Système.</p>`, dernier: "C'est parti" },
  ];

  // ---------------------------------------------------------------- étapes : nouveautés (mise à jour)
  const aussi = (page, rg, cible) => () => { finir(); aller(page); if (rg) setTimeout(() => { const b = document.querySelector(`.rg-onglets [data-rg="${rg}"]`); b && b.click();
    const c = cible && document.querySelector(cible); c && c.scrollIntoView({ block: "center", behavior: "smooth" }); }, 250); };
  const NOUVEAUTES = [
    { titre: "HAPPY 6.0", html: () => `<p class="bv-intro">${etat.prenom ? esc(etat.prenom) + ", la" : "La"} plus grosse mise à jour depuis le début. Voici l'essentiel.</p>
        <div class="bv-grille"><span>🧠 Cerveau de secours</span><span>🛠 Mode Travail + Python</span><span>🧭 Plans et compétences</span><span>⚕ Docteur PC</span><span>❖ Révision (quiz, cartes)</span>
        <span>📌 Consignes, vigie, conversations</span><span>📊 Bilan de la semaine</span><span>🎨 Couleurs à volonté</span><span>📱 Notifications à boutons + Siri</span></div>` },
    { titre: "🧠 Plus jamais en panne", html: () => `<p class="bv-intro">Si Groq est saturé, en panne ou retire ton modèle, je réponds avec un <b>2e fournisseur</b> (Gemini, Mistral, OpenRouter : tous gratuits), sans que tu le remarques. Et je passe tout seul aux nouvelles versions de ton modèle.</p>
        <p class="bv-note">Entretien › Diagnostic montre la santé de chaque moteur et les bascules.</p>`,
      bouton: ["Ouvrir Mes IA", () => { finir(); aller("mesia"); }] },
    { titre: "🧭 Des tâches entières", html: () => `<p class="bv-intro">« Prépare-moi une fiche sur le modèle OSI et envoie-la sur mon téléphone » : je te <b>propose un plan</b> (étapes, niveau de risque), et rien ne se fait sans ton « oui ». Les mails, suppressions et extinctions sont impossibles dans un plan.</p>
        <p class="bv-intro">Un plan réussi peut devenir une <b>compétence</b> : la prochaine fois (« fais-moi une fiche sur le TCP »), je reprends la recette tout de suite. Je ne la modifie jamais sans toi.</p>` },
    { titre: "⚕ Docteur PC", html: () => `<p class="bv-intro">Je mesure ton PC (disque, mémoire, démarrage, Wi-Fi, DNS, alimentation), je te propose des réparations <b>vérifiées</b> avec le gain attendu, tu choisis, je répare (point de restauration d'abord), puis je re-mesure pour prouver le gain. Les réglages changés s'annulent en un clic.</p>`,
      bouton: ["Analyser mon PC", aussi("docteur")] },
    { titre: "❖ Révision", html: () => `<p class="bv-intro">« Fais-moi un quiz sur le modèle OSI » : QCM et cartes mémoire à partir de <b>tes cours</b> (dossier « À retenir ») ou d'un sujet. Les cartes ratées reviennent vite, les cartes sues de plus en plus tard. Sur le PC et le téléphone.</p>`,
      bouton: ["Ouvrir la Révision", aussi("revision")] },
    { titre: "📌 Toi, en permanence", html: () => `<p class="bv-intro"><b>Consignes</b> appliquées à chaque réponse (« Réponds court », « Je suis en BTS SIO »), <b>heures calmes</b> la nuit, <b>souvenirs épinglés</b>, un <b>bilan de la semaine</b> le dimanche, une <b>vigie</b> (« surveille pour moi : si mon disque passe sous 20 Go ») et tes <b>conversations retrouvables</b> (« de quoi on a parlé mardi ? »).</p>`,
      bouton: ["Ouvrir la page Mémoire", aussi("memoire")] },
    { titre: "🎨 Tes couleurs", html: () => `<p class="bv-intro">16 thèmes, et un <b>atelier</b> : 3 couleurs, aperçu en direct, contrôle de lisibilité. Le téléphone suit.</p>`,
      bouton: ["Créer mon thème", aussi("reglages", "general", "#themes")] },
    { titre: "📱 Le téléphone", html: () => `<p class="bv-intro">Les notifications ont des <b>boutons</b> (Valider / Annuler / Plus tard ; sur iPhone, toucher ouvre l'appli sur la question). Et « <b>Dis Siri, demande à HAPPY</b> » : à préparer dans l'appli, Réglages.</p>`, dernier: "Terminé" },
  ];

  const ETAPES = etat.mode === "installation" ? INSTALLATION : NOUVEAUTES;
  points.innerHTML = ETAPES.map(() => "<i></i>").join("");
  async function montrer(n) {
    i = n; const e = ETAPES[i];
    corps.innerHTML = `<h2 class="bv-titre">${esc(e.titre)}</h2>${e.html()}${e.bouton ? `<button class="btn bv-aller" type="button">${esc(e.bouton[0])} →</button>` : ""}`;
    corps.classList.remove("bv-anim"); void corps.offsetWidth; corps.classList.add("bv-anim");
    if (e.bouton) corps.querySelector(".bv-aller").onclick = e.bouton[1];
    points.querySelectorAll("i").forEach((p, k) => p.className = k < i ? "fait" : k === i ? "actif" : "");
    ov.querySelector(".bv-prec").style.visibility = i ? "visible" : "hidden";
    ov.querySelector(".bv-suiv").textContent = e.dernier || (etat.mode === "installation" && i > 0 ? "Continuer" : "Suivant");
    if (e.apres) await e.apres();
    const champ = corps.querySelector("input:not([type=checkbox]),select"); if (champ && etat.mode === "installation") champ.focus();
  }
  ov.querySelector(".bv-suiv").onclick = async () => {
    const e = ETAPES[i]; if (e.avant && !(await e.avant())) return;
    if (i + 1 < ETAPES.length) montrer(i + 1); else { finir(); if (etat.mode === "installation") toast("Bienvenue ! Dis « Happy » ou écris-moi.", "info"); }
  };
  ov.querySelector(".bv-prec").onclick = () => i && montrer(i - 1);
  ov.querySelector(".bv-passer").onclick = finir;
  ov.addEventListener("keydown", ev => { if (ev.key === "Enter" && ev.target.tagName === "INPUT" && ev.target.type !== "checkbox") ov.querySelector(".bv-suiv").click(); });
  montrer(0);
}

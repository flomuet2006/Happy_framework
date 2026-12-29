// H.A.P.P.Y. -- page « Ma maison » : la télé, la PS5 et, s'il y en a, les appareils de Home Assistant.
// Deux vues des mêmes appareils et des mêmes boutons : la maison en 3D (maison-scene.js) et la vue simple. Tout passe par /api/domotique.
const esc = x => String(x ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const $ = s => document.querySelector(s);
const BASCULE = ["light", "switch", "fan", "input_boolean"];
let etat = null, options = null, scene = null, sansWebgl = false, minuterie = 0, choisi = "", piece = "", arrange = false, plan = null, vu = "", glisse = 0;
let simple = false; try { simple = localStorage.getItem("happy_maison_vue") === "simple"; } catch {}
const noms = new Map();
const FAITES = ["Salon", "Coin bureau", "Chambre", "Cuisine"], perso = n => FAITES.includes(n) ? "" : ' translate="no"';     // une pièce toute faite suit la langue, un nom que TU écris jamais

const app = id => etat?.appareils.find(a => a.id === id);
const pieces = () => plan || etat?.pieces || [];
const degres = v => `${String(Math.round(v * 10) / 10).replace(".", ",")} °C`;

/** L'état d'un appareil, en deux ou trois mots. */
function dire(a) {
  if (!a.lu) return "Je regarde…";
  if (a.type === "sensor") return a.absent ? "Pas de réponse" : degres(+a.mesure);
  if (a.absent) return "Pas de réponse";
  if (a.type === "tele") return a.oubliee ? "À reconnecter" : a.reveil ? "S'allume…" : a.allume ? "Allumée" : "Éteinte";
  if (a.type === "ps5") return a.reveil && !a.allume ? "S'allume…" : a.endort && a.allume ? "Se met en veille…" : a.allume ? "Allumée" : a.silencieuse && a.muette ? "Sur ton réseau" : a.muette ? "Éteinte" : "En veille";
  if (a.type === "cover") return a.allume ? "Ouvert" : "Fermé";
  if (a.type === "lock") return a.allume ? "Déverrouillée" : "Verrouillée";
  if (a.type === "climate" && a.mesure != null) return degres(a.mesure);
  if (a.type === "light" && a.allume && a.niveau != null) return `Allumé à ${a.niveau} %`;
  return a.allume ? "Allumé" : "Éteint";
}

const bouton = (id, quoi, texte, { valeur = "", classe = "", actif = null } = {}) =>
  `<button class="btn ${classe}" type="button" data-id="${esc(id)}" data-quoi="${esc(quoi)}" data-valeur="${esc(valeur)}"${actif === null ? "" : ` aria-pressed="${actif}"`}>${texte}</button>`;
const nomme = (id, quoi, x, actif) => bouton(id, quoi, `<span translate="no">${esc(x.nom)}</span>`, { valeur: x.id, classe: "pt", actif });
const reglette = (id, quoi, nom, valeur) => `<label class="ms-reglette"><span>${nom}</span><input type="range" min="0" max="100" value="${+valeur || 0}" data-id="${esc(id)}" data-quoi="${quoi}"><output>${+valeur || 0}</output></label>`;

const duree = m => m >= 60 ? `${Math.floor(m / 60)} h de jeu` : `${m} min de jeu`;
const jaquette = (j, titre) => `<div class="ms-jeu">${j.image ? `<img src="${esc(j.image)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : ""}<div>${titre ? `<small>${titre}</small>` : ""}<b translate="no">${esc(j.nom)}</b>${j.minutes ? `<small>${duree(j.minutes)}</small>` : ""}</div></div>`;
/** Connecter la PS5, une étape à la fois : le compte PlayStation, puis le code affiché par la console. */
function connexionPs5(a) {
  const b = (quoi, texte, classe = "") => `<button class="btn ${classe}" type="button" data-ps5="${quoi}">${texte}</button>`, p = t => `<p class="mia-texte">${t}</p>`, rang = (...x) => `<div class="ms-rang">${x.join("")}</div>`;
  const suivi = a.suivi ? `<p class="mia-texte" role="status">${esc(a.suivi)}</p>` : "";
  if (a.etape === "site") return `<h3 class="si-titre">Étape 1 sur 3 : connecte-toi</h3>${p("Le site de PlayStation est ouvert dans ton navigateur. Clique sur « Se connecter » et connecte-toi. HAPPY ne voit jamais ton mot de passe.")}${suivi}${rang(b("fini", "J'ai fini", "primaire"), b("annuler", "Annuler"))}`;
  if (a.etape === "avant" || a.etape === "page") return `<h3 class="si-titre">Étape 2 sur 3 : copie la clé</h3>${p("Une page presque vide va s'ouvrir, avec une ligne bizarre. C'est normal : c'est la clé qui relie HAPPY à ton compte.")}
    <div class="ms-dessin" aria-hidden="true"><div><i></i><i></i><i></i><span translate="no">ca.account.sony.com</span></div><p translate="no"><mark>{"npsso":"Xy7••••••••••••"}</mark></p></div>
    <ol class="ms-touches"><li>Clique une fois dans la page.</li><li><span>Sélectionne tout :</span> <kbd>Ctrl</kbd> + <kbd>A</kbd></li><li><span>Copie :</span> <kbd>Ctrl</kbd> + <kbd>C</kbd></li></ol>
    ${p("Rien à coller : HAPPY prend la clé tout seul et revient devant. Ne montre cette ligne à personne, même en photo.")}${a.etape === "page" ? suivi : ""}${rang(b("page", a.etape === "page" ? "Rouvrir la page" : "Ouvrir la page", a.etape === "page" ? "" : "primaire"), b("annuler", "Annuler"))}`;
  if (!a.compte) return `${p(a.perdu ? "Sony demande de te reconnecter, comme tous les deux mois environ." : a.associee ? "Reconnecte ton compte pour voir ton jeu." : "Connecte ta PS5 pour voir ton jeu, l'allumer et la mettre en veille. Pas besoin de télé connectée.")}${suivi}${rang(b("connecter", a.perdu || a.associee ? "Reconnecter mon compte" : "Connecter ma PS5", "primaire"))}`;
  if (!a.associee || a.refus) return `<h3 class="si-titre">${a.refus ? "Associer de nouveau" : "Étape 3 sur 3 : ta console"}</h3>${p("Sur la PS5 : Paramètres › Système › Lecture à distance. Active-la, puis choisis « Associer le périphérique ». Écris ici le code affiché.")}<div class="ms-rang"><input class="champ" id="ms-code" inputmode="numeric" autocomplete="off" maxlength="11" placeholder="Code à 8 chiffres" aria-label="Code à 8 chiffres">${b("associer", "Associer", "primaire")}</div>`;
  return "";
}
/** Les commandes d'un appareil : les mêmes dans le panneau de la 3D et dans la vue simple. */
function commandes(a, court) {
  const b = (quoi, texte, o) => bouton(a.id, quoi, texte, o), rang = (...x) => `<div class="ms-rang">${x.join("")}</div>`;
  if (a.type === "tele") {
    if (a.oubliee) return `<p class="mia-texte">La télé a oublié HAPPY.</p>${rang(b("reconnecter", "Reconnecter", { classe: "primaire" }))}`;
    if (!a.allume) return rang(b("allumer", a.reveil ? "S'allume…" : "Allumer", { classe: "primaire" })) + (a.reglable ? "" : `<p class="mia-texte">Allume-la une fois avec sa télécommande : HAPPY saura le faire ensuite.</p>`);
    const son = reglette(a.id, "volume", "Volume", a.volume), eteindre = b("éteindre", "Éteindre");
    if (court) return rang(eteindre, b(a.muet ? "remettre le son" : "muet", a.muet ? "Remettre le son" : "Couper le son")) + son;
    const branchees = a.entrees.filter(e => e.branchee), prises = branchees.length ? branchees : a.entrees;
    return rang(eteindre, b(a.muet ? "remettre le son" : "muet", a.muet ? "Remettre le son" : "Couper le son"), b("pause", "Pause"), b("lecture", "Lecture")) + son
      + (a.applis.length ? `<h3 class="si-titre">Applis</h3>${rang(...a.applis.slice(0, 12).map(x => nomme(a.id, "lancer", x, x.id === a.app)))}` : "")
      + (prises.length ? `<h3 class="si-titre">Prises HDMI</h3>${rang(...prises.map(x => nomme(a.id, "source", x, x.app === a.app)))}` : "");
  }
  if (a.type === "ps5") {
    const tele = app("tele"), prete = tele && !tele.oubliee, jouer = prete && a.entree ? b("jouer", "Jouer", { classe: "primaire" }) : "", fini = prete && tele.allume ? b("fini", "Fini de jouer") : "";
    const marche = !a.associee ? "" : a.allume ? b("éteindre", "Mettre en veille") : b("allumer", a.reveil ? "S'allume…" : "Allumer", { classe: jouer ? "" : "primaire" });
    if (court) return jouer || fini || marche ? rang(marche, jouer, fini) : "";
    return (a.jeu ? jaquette(a.jeu, "En cours") : "") + connexionPs5(a) + rang(marche, jouer, fini, a.etape ? "" : b("état", "Vérifier son état"))
      + (a.conseil && !a.allume ? `<p class="mia-texte">Elle ne s'est pas allumée. Sur la PS5 : Paramètres › Système › Économie d'énergie › Fonctions disponibles en mode repos, active « Rester connecté à Internet » et « Autoriser l'activation de la PS5 depuis le réseau ».</p>` : "")
      + (a.jeux?.length ? `<h3 class="si-titre">Derniers jeux</h3><div class="ms-jeux">${a.jeux.map(j => jaquette(j)).join("")}</div>` : "")
      + (jouer ? `<p class="mia-texte">« Jouer » allume la télé et la met sur la PS5. « Fini de jouer » éteint la télé.</p>` : "")
      + (prete && tele.allume ? rang(bouton("tele", tele.muet ? "remettre le son" : "muet", tele.muet ? "Remettre le son" : "Couper le son")) + reglette("tele", "volume", "Volume", tele.volume) : "")
      + (prete && !a.entree && !tele.entrees.length ? `<p class="mia-texte">Allume la télé pour choisir la prise de la PS5.</p>` : "") + (a.silencieuse && a.muette ? `<p class="mia-texte">Je la vois, mais elle ne me dit pas si elle est allumée. Essaie d'activer la « Lecture à distance » dans ses paramètres, rubrique Système.</p>` : "") + (tele?.entrees.length ? `<h3 class="si-titre">Sa prise sur la télé</h3>${rang(...tele.entrees.map(x => nomme(a.id, "entree", x, x.id === a.entree)))}` : "")
      + (a.compte || a.associee ? rang(`<button class="btn" type="button" data-ps5="deconnecter">Déconnecter mon compte</button>`) : "");
  }
  if (a.absent || a.type === "sensor") return "";
  if (BASCULE.includes(a.type)) return rang(b(a.allume ? "éteindre" : "allumer", a.allume ? "Éteindre" : "Allumer", { classe: a.allume ? "" : "primaire" })) + (a.type === "light" && a.allume && a.niveau != null ? reglette(a.id, "luminosité", "Lumière", a.niveau) : "");
  if (a.type === "cover") return rang(b("ouvrir", "Ouvrir"), b("stop", "Stop"), b("fermer", "Fermer"));
  if (a.type === "climate") return a.consigne == null ? "" : rang(b("température", "−", { valeur: a.consigne - .5 }), `<b class="ms-degres">${degres(a.consigne)}</b>`, b("température", "+", { valeur: a.consigne + .5 }));
  if (a.type === "media_player") return rang(b("lecture", "Lecture"), b("pause", "Pause"), b("éteindre", "Éteindre"));
  if (a.type === "vacuum") return rang(b("lancer", "Nettoyer", { classe: "primaire" }), b("base", "Rentrer"));
  if (a.type === "lock") return a.allume ? rang(b("verrouiller", "Verrouiller", { classe: "primaire" })) : `<p class="mia-texte">HAPPY ne déverrouille jamais une porte.</p>`;
  return "";
}
/** Des phrases toutes prêtes, seulement pour ce qui est connecté ; elles partent dans la barre. */
const phrases = () => { const t = app("tele"), p = app("ps5"); return choisi || piece ? [] : [p && (p.associee ? p.allume ? "Mets ma PS5 en veille" : "Allume ma PS5" : "Ma PS5 est allumée ?"), p?.compte && p.allume && "À quoi je joue ?", p?.entree && t && "Mets la PS5 sur la télé", t && (t.allume ? "Éteins la télé" : "Allume la télé")].filter(Boolean); };
const INVITES = { ps5: "Que veux-tu faire avec ta PS5 ?", tele: "Que veux-tu faire avec ta télé ?" };
const fiche = a => `<div class="ms-app${a.allume ? " on" : ""}" data-app="${esc(a.id)}"><div class="ms-nom"><b translate="no">${esc(a.nom)}</b><small><span>${dire(a)}</span>${a.detail ? ` · <span translate="no">${esc(a.detail)}</span>` : ""}</small></div>${commandes(a, true)}</div>`;

/** Le panneau de droite : l'appareil touché, la pièce touchée, ou les réglages du plan. */
function panneau() {
  const fermer = `<button class="btn pt" type="button" data-fermer>Fermer</button>`, a = app(choisi), p = pieces().find(x => x.nom === piece);
  if (arrange) return `<div class="eq-fiche"><div style="grid-column: 1 / 3"><b>Arranger</b><small>Fais glisser une pièce. Le carré du coin change sa taille.</small></div></div>
    ${p ? `<label class="ms-champ"><span>Nom de la pièce</span><input class="champ" id="ms-nom-piece" maxlength="30" value="${esc(p.nom)}"></label><div class="ms-rang"><button class="btn" type="button" data-plan="renommer">Renommer</button>${pieces().length > 1 ? `<button class="btn danger" type="button" data-plan="retirer">Retirer</button>` : ""}</div>` : `<p class="mia-texte">Touche une pièce pour la renommer.</p>`}
    <div class="ms-rang"><button class="btn" type="button" data-plan="ajouter">Ajouter une pièce</button><button class="btn" type="button" data-plan="depart">Tout remettre au départ</button></div>`;
  if (a) return `<div class="eq-fiche"><div style="grid-column: 1 / 3"><b translate="no">${esc(a.nom)}</b><small><span>${dire(a)}</span>${a.detail ? ` · <span translate="no">${esc(a.detail)}</span>` : ""}</small></div>${fermer}</div>${commandes(a)}
    <label class="ms-champ"><span>Pièce</span><select class="champ" id="ms-piece" data-id="${esc(a.id)}">${pieces().map(x => `<option value="${esc(x.nom)}"${perso(x.nom)}${x.nom === a.piece ? " selected" : ""}>${esc(x.nom)}</option>`).join("")}</select></label>
    ${a.type === "tele" || a.type === "ps5" ? `<div class="ms-rang"><button class="btn danger" type="button" data-oublier="${a.id}">Retirer cet appareil</button></div>` : ""}`;
  if (p) { const l = etat.appareils.filter(x => x.piece === p.nom); return `<div class="eq-fiche"><div style="grid-column: 1 / 3"><b${perso(p.nom)}>${esc(p.nom)}</b></div>${fermer}</div>${l.map(fiche).join("") || `<p class="mia-texte">Rien ici pour l'instant.</p>`}`; }
  return "";
}

function recherche() {
  const r = etat.recherche;
  return (r.trouves || []).map(a => `<div class="ms-trouve"><b translate="no">${esc(a.nom)}</b>${a.connecte ? "<small>Connectée</small>" : r.actif ? "" : `<button class="btn primaire" type="button" data-connecter="${esc(a.ip)}">Connecter</button>`}</div>`).join("");
}
/** Réécrit seulement ce qui a changé, et jamais pendant qu'on règle un curseur ou qu'on écrit. */
const poser = (e, html) => { if (e._html === html || (e.contains(document.activeElement) && document.activeElement.matches("input[type=text], input:not([type]), select")) || (glisse && e.querySelector("[type=range]"))) return; const f = document.activeElement?.dataset, garde = e.contains(document.activeElement) && f?.quoi && [f.id, f.quoi, f.valeur]; e._html = html; e.innerHTML = html;
  if (garde) [...e.querySelectorAll("[data-quoi]")].find(b => b.dataset.id === garde[0] && (b.dataset.quoi === garde[1] && b.dataset.valeur === garde[2]))?.focus(); };

function etiquettes() {
  const vues = new Map([...pieces().map(p => ["p:" + p.nom, p]), ...etat.appareils.map(a => ["a:" + a.id, a])]);
  for (const [k, e] of noms) if (!vues.has(k)) { e.remove(); noms.delete(k); }
  for (const [k, x] of vues) {
    let e = noms.get(k); if (!e) { e = document.createElement("button"); e.type = "button"; e.className = k[0] === "p" ? "ms-piece" : "ms-etiquette"; if (k[0] === "p") e.dataset.piece = x.nom; else e.dataset.app = x.id; $("#ms-noms").append(e); noms.set(k, e); }
    const t = k[0] === "p" && etat.appareils.find(a => a.piece === x.nom && a.mesure != null && !a.absent && (a.type === "sensor" || a.type === "climate"));
    poser(e, k[0] === "p" ? `<span${perso(x.nom)}>${esc(x.nom)}</span>${t ? ` <small translate="no">${degres(+t.mesure)}</small>` : ""}` : `<b translate="no">${esc(x.nom)}</b><small>${dire(x)}</small>`); if (k[0] === "a") e.classList.toggle("on", !!x.allume);
  }
}

function rendre() {
  if (!etat) return; if (choisi && !app(choisi)) choisi = ""; if (piece && !pieces().some(p => p.nom === piece)) piece = "";
  const vide = !etat.appareils.length, r = etat.recherche, allumes = etat.appareils.filter(a => a.allume && [...BASCULE, "tele", "ps5", "media_player"].includes(a.type)).length, d = $("#ms-panneau"), en3d = !simple && !sansWebgl;
  $("#ms-resume").textContent = vide ? "" : allumes > 1 ? `${allumes} allumés` : allumes ? "1 allumé" : "Tout est éteint";
  if (en3d) etiquettes(); const html = en3d || arrange ? panneau() : ""; d.hidden = !html; poser(d, html);
  poser($("#ms-liste"), en3d ? "" : pieces().map(p => { const l = etat.appareils.filter(a => a.piece === p.nom); return l.length ? `<section><h3 class="si-titre"${perso(p.nom)}>${esc(p.nom)}</h3>${l.map(fiche).join("")}</section>` : ""; }).join(""));
  poser($("#ms-trouves"), recherche()); $("#ms-aide").hidden = !vide || r.actif || !!r.message || !!r.trouves.length;
  if (r.message || r.actif) message(r.message, true); else if ($("#ms-msg").dataset.suivi) message("");
  const c = $("#ms-chercher"); c.hidden = arrange; c.disabled = false; c.dataset.quoi2 = r.actif ? "annuler" : "chercher"; c.textContent = r.actif ? "Annuler" : "Chercher mes appareils"; c.classList.toggle("primaire", vide && !r.actif);
  const outils = vide || r.actif ? $("#ms-depart") : $("#p-domotique .eq-outils"); if (c.parentNode !== outils) outils.prepend(c); c.classList.toggle("pt", outils.id !== "ms-depart");
  $("#ms-barre").hidden = vide || arrange; const champ = $("#ms-champ"), invite = INVITES[app(choisi)?.type] || "Que veux-tu faire dans la maison ?"; if (champ._invite !== invite) { champ._invite = invite; champ.placeholder = invite; champ.setAttribute("aria-label", invite); }
  poser($("#ms-idees"), vide || arrange || r.actif ? "" : phrases().map(t => `<button class="btn" type="button" data-phrase="${esc(t)}">${t}</button>`).join(""));
  $("#ms-arranger").setAttribute("aria-pressed", arrange); $("#ms-arranger").textContent = arrange ? "Terminé" : "Arranger"; $("#ms-arranger").hidden = !en3d;
  scene?.maj({ pieces: pieces(), appareils: etat.appareils }); scene?.choisir(choisi, piece); placer();
}
function message(t, suivi = false) { const m = $("#ms-msg"); m.textContent = t || ""; m.dataset.suivi = suivi && t ? "1" : ""; clearTimeout(m._fin); if (t && !suivi) m._fin = setTimeout(() => { m.textContent = ""; }, 9000 + 45 * t.length); }
function placer() { const salle = $("#p-domotique .eq-salle"), large = salle.clientWidth > 0 && !matchMedia("(max-width: 860px)").matches, d = $("#ms-panneau"); scene?.reserver(0, d.hidden || !large ? 0 : d.offsetWidth + 14, large ? 46 : 30, large ? $("#ms-commande").offsetHeight + 24 : 30); }

async function montrerVue() {
  const salle = $("#p-domotique .eq-salle"), b = $("#ms-vue"); b.hidden = sansWebgl; b.textContent = simple ? "Vue 3D" : "Vue simple"; salle.classList.toggle("eq-3d", !simple && !sansWebgl);
  if (simple || sansWebgl) { scene?.activer(false); rendre(); return; }
  if (!scene) {
    try {
      const { SceneMaison } = await import("./maison-scene.js");
      scene ||= new SceneMaison($("#ms-scene"), {
        placer: (k, x, y, vue) => { const e = noms.get(k); if (!e) return; e.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) translate(-50%, -100%)`; e.style.opacity = vue; e.style.pointerEvents = vue ? "" : "none"; e.tabIndex = vue ? 0 : -1; },
        toucher: (id, p) => toucher(id, p, true), visible: () => !simple && !sansWebgl && options.visible(), perdu: () => { sansWebgl = true; scene = null; montrerVue(); },
        deplacer: (l, fini) => { if (l) { plan = l; rendre(); } if (fini) garderPlan(plan); },
      });
    } catch (e) { console.warn("Maison en 3D indisponible :", e?.message); sansWebgl = true; arrange = false; return montrerVue(); }
  }
  rendre(); scene.activer(options.visible());
}
/** Toucher une lampe l'allume ; toucher le reste ouvre ses commandes ; toucher le vide referme. */
function toucher(id, p, direct) {
  const a = !arrange && app(id); if (a && direct && BASCULE.includes(a.type) && !a.absent) agir(a.id, a.allume ? "éteindre" : "allumer");
  choisi = a ? a.id : ""; piece = a ? a.piece : p === piece && !arrange ? "" : p; rendre();
}

const demander = async corps => { const r = await options.api("domotique", corps); if (r && r.pieces) { etat = r; vu = ""; } return r || { ok: false, message: "Pas de réponse." }; };
async function agir(id, quoi, valeur = "") {
  if (quoi === "reconnecter") return demander({ action: "chercher" }).then(rendre);
  const a = app(id); if (a && BASCULE.includes(a.type)) { a.allume = quoi === "allumer"; rendre(); }          // la lampe répond sous le doigt ; le vrai état suit
  const r = await demander({ action: "agir", id, quoi, valeur }); if (!r.ok || quoi === "allumer" && id === "tele" || id === "ps5") message(r.message); rendre(); setTimeout(actualiser, 700);
}
async function brancherPs5(quoi) {
  const code = $("#ms-code")?.value || ""; if (quoi === "associer" && code.replace(/\D/g, "").length !== 8) { message("Le code de la PS5 a huit chiffres."); $("#ms-code").focus(); return; }
  if (quoi === "associer") message("Je parle à ta PS5…"); const r = await demander({ action: "ps5", quoi, code }); if (quoi === "associer" && !r.ok) { message(r.message); $("#ms-code")?.select(); return; }
  document.activeElement?.blur(); message(quoi === "connecter" && r.ok ? "" : r.message); rendre();
}
/** La barre : HAPPY répond tout de suite pour la télé et la PS5 ; le reste lui est confié comme dans la conversation, et sa réponse s'affiche ici. */
let attendue = 0;
async function parler(texte) {
  const champ = $("#ms-champ"), t = (texte ?? champ.value).trim(), go = $("#ms-go"); if (!t || go.disabled) return;
  go.disabled = true; message("Je regarde…");
  const r = await demander({ action: "demander", texte: t, sur: app(choisi)?.id || "" }); go.disabled = false;
  if (r.inconnu) {
    const a = app(choisi), complet = a && !t.toLowerCase().includes(a.nom.toLowerCase()) ? `${t} (${a.nom})` : t;
    if (!await options.envoyer(complet)) { message("HAPPY répond déjà à une autre demande. Réessaie dans un instant."); return; }
    attendue = Date.now() + 90000; message("Je réfléchis…", true); $("#ms-msg").dataset.suivi = "";
  } else message(r.message);
  if (texte === undefined) champ.value = ""; rendre(); setTimeout(actualiser, 700);
}
async function garderPlan(l, places) {
  const p = places || Object.fromEntries(etat.appareils.map(a => [a.id, a.piece])); const r = await demander({ action: "plan", plan: l && { pieces: l, places: p } }); plan = null; if (!r.ok) message(r.message); rendre();
}
function changerPlan(quoi) {
  const l = pieces().map(p => ({ ...p })), p = l.find(x => x.nom === piece), places = Object.fromEntries(etat.appareils.map(a => [a.id, a.piece]));
  if (quoi === "depart") { piece = ""; return garderPlan(null); }
  if (quoi === "ajouter") { let n = 1; const nom = () => `Pièce ${n}`; while (l.some(x => x.nom === nom())) n++; const x = Math.max(...l.map(q => q.x + q.l)), z = Math.min(...l.map(q => q.z)); l.push({ nom: nom(), x, z, l: 4, p: 3 }); piece = nom(); }
  if (quoi === "retirer" && p) { l.splice(l.indexOf(p), 1); for (const k in places) if (places[k] === p.nom) delete places[k]; piece = ""; }
  if (quoi === "renommer" && p) { const nom = $("#ms-nom-piece").value.trim(); if (!nom || l.some(x => x !== p && x.nom === nom)) { message(nom ? "Ce nom est déjà pris." : "Écris un nom."); return; } for (const k in places) if (places[k] === p.nom) places[k] = nom; p.nom = piece = nom; }
  document.activeElement?.blur(); garderPlan(l, places);
}

async function actualiser() {
  const r = await options.api("domotique"); if (!r || !$("#ms-noms") || plan) return;
  if (!r.dispo) { message("La page « Ma maison » n'est pas disponible dans cette version."); return; }
  const t = JSON.stringify(r); if (t === vu) return; etat = r; vu = t; rendre(); if (scene) scene.activer(!simple && options.visible());
}

export function chargerMaison3D(o) {
  options = o; const page = $("#p-domotique");
  $("#ms-chercher").onclick = async e => { const quoi = e.currentTarget.dataset.quoi2 || "chercher"; e.currentTarget.disabled = true; const r = await demander({ action: quoi }); if (!r.ok) message(r.message); rendre(); };
  $("#ms-vue").onclick = () => { simple = !simple; if (simple && arrange) { arrange = false; scene?.arranger(false); } try { localStorage.setItem("happy_maison_vue", simple ? "simple" : "3d"); } catch {} montrerVue(); };
  $("#ms-arranger").onclick = () => { arrange = !arrange; choisi = piece = ""; scene?.arranger(arrange); rendre(); };
  $("#ms-ha").onclick = e => { e.preventDefault(); o.reglages("connexions", "#rg-maison"); };
  page.onkeydown = e => { if (e.key === "Escape" && (choisi || piece)) { e.stopPropagation(); choisi = piece = ""; rendre(); } if (e.key === "Enter" && e.target.id === "ms-nom-piece") changerPlan("renommer"); if (e.key === "Enter" && e.target.id === "ms-code") brancherPs5("associer"); if (e.key === "Enter" && !e.shiftKey && e.target.id === "ms-champ") { e.preventDefault(); parler(); } };
  $("#ms-go").onclick = () => parler();
  page.oninput = e => { if (e.target.type === "range") { glisse = 1; e.target.nextElementSibling.textContent = e.target.value; } };
  page.onchange = e => {
    const c = e.target; if (c.type === "range") { glisse = 0; agir(c.dataset.id, c.dataset.quoi, c.value); }
    else if (c.id === "ms-piece") { const places = Object.fromEntries(etat.appareils.map(a => [a.id, a.piece])); places[c.dataset.id] = c.value; piece = c.value; c.blur(); garderPlan(pieces(), places); }
  };
  page.onclick = async e => {
    const b = e.target.closest("[data-quoi],[data-ps5],[data-plan],[data-connecter],[data-oublier],[data-fermer],[data-phrase],[data-piece],.ms-etiquette"); if (!b || b.type === "range") return; const d = b.dataset;
    if (d.quoi) { b.disabled = true; await agir(d.id, d.quoi, d.valeur); b.disabled = false; }
    else if (d.ps5) { b.disabled = true; await brancherPs5(d.ps5); b.disabled = false; }
    else if (d.plan) changerPlan(d.plan);
    else if (d.connecter) { b.disabled = true; const r = await demander({ action: "connecter", ip: d.connecter }); if (!r.ok) message(r.message); rendre(); }
    else if (d.oublier) { if (d.sur) { const r = await demander({ action: "oublier", id: d.oublier }); choisi = ""; message(r.message); rendre(); } else { d.sur = "1"; b.textContent = "Oui, retirer"; } }
    else if (d.phrase) parler(d.phrase);
    else if (d.fermer !== undefined) { choisi = piece = ""; rendre(); }
    else if (d.piece) toucher("", d.piece, false);
    else if (d.app) toucher(d.app, "", false);
  };
  const suivre = () => { clearInterval(minuterie); if (!o.visible()) return; vu = ""; actualiser(); montrerVue(); minuterie = setInterval(() => { if (o.visible()) actualiser(); else clearInterval(minuterie); }, 2000); };
  if (!page.dataset.suivi) { page.dataset.suivi = "1"; document.addEventListener("visibilitychange", suivre); document.addEventListener("happy-message", e => { if (e.detail.role === "jarvis" && Date.now() < attendue) { attendue = 0; message(e.detail.texte); setTimeout(actualiser, 700); } }); new ResizeObserver(placer).observe(page); }
  suivre();
}

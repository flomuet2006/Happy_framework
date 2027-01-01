// H.A.P.P.Y. — Hologramme : la tablette. Un téléphone, ou une feuille avec deux marqueurs, tenu devant la webcam, devient l'écran de HAPPY.
// L'écran est une vraie partie de la page (texte net, boutons), posée sur la feuille par une transformation. Il est placé en même temps que
// l'image de la webcam où les marqueurs ont été trouvés : il ne traîne pas derrière la feuille.
// On change de page, on met pause ou on éteint une lampe à la voix, à la souris, ou en gardant l'index une demi-seconde sur un bouton.
import { mesurerMain } from "./holo-gestes.js";
import { ECRAN, SuiviEcran, supportEntier, matriceCSS, orientation } from "./holo-plan.js";

const PAGES = { accueil: "Accueil", parler: "Parler", agenda: "Agenda", mails: "Mails", systeme: "PC", musique: "Musique", maison: "Maison", minuteurs: "Minuteurs", modele: "Modèle" }, RANG = 5;     // cinq pages par rangée de boutons, et « Plus » passe à l'autre
const POINTER = 550, POINTER_MAISON = 900, REPETER = 450, ECART = 160;      // ms : temps de l'index sur un bouton (plus long quand il agit dans la maison) ; volume répété ; petite absence pardonnée
const ETATS = { ecoute: "Je t'écoute", reflechit: "Je réfléchis", traitement: "Je réfléchis", parle: "Je te réponds" };
const PAR_ECRAN = 6;                                      // appareils montrés à la fois
/** Ce qu'un appareil sait faire d'un seul geste : [éteint ou fermé, allumé ou ouvert], ce qui est écrit, puis l'ordre. Une serrure se verrouille, elle ne s'ouvre jamais d'ici. */
const BASCULE = [["Allumer", "allumer"], ["Éteindre", "éteindre"]];
const GESTES = { tele: BASCULE, ps5: BASCULE, light: BASCULE, switch: BASCULE, fan: BASCULE, input_boolean: BASCULE, humidifier: BASCULE, water_heater: BASCULE, cover: [["Ouvrir", "ouvrir"], ["Fermer", "fermer"]],
  media_player: [["Lecture", "lecture"], ["Pause", "pause"]], vacuum: [["Lancer", "lancer"], ["À la base", "base"]], scene: [["Lancer", "allumer"], ["Lancer", "allumer"]], script: [["Lancer", "allumer"], ["Lancer", "allumer"]], lock: [[], ["Verrouiller", "verrouiller"]] };
const LIGNES = 6, LIRE = 14, RETOUR = 12_000;             // la réponse : lignes par écran, lettres lues par seconde ; puis la page d'avant revient
/** Une réponse de HAPPY sans sa mise en forme, et ses images : [texte, adresses]. Seules les images faites par HAPPY sur ce PC sont montrées. */
export function lireReponse(t) {
  const images = []; t = String(t || "").replace(/!\[[^\]\n]*\]\(([^)\s]+)\)/g, (_, u) => { if (/^\/api\/images\/[A-Za-z0-9-]+\.(?:png|jpe?g|webp)$/.test(u)) images.push(u); return ""; });
  return [t.replace(/^\s*```.*$/gm, "").replace(/\[([^\]\n]+)\]\([^)\s]+\)/g, "$1").replace(/^[ \t]*\|?(?:[ \t]*:?-{3,}:?[ \t]*\|?)+$/gm, "").replace(/^[ \t]*\|(.*)\|[ \t]*$/gm, (_, l) => l.split("|").map(x => x.trim()).filter(Boolean).join(" · "))
    .replace(/^\s*(?:#{1,6}|>)\s+/gm, "").replace(/^\s*[-*]\s+/gm, "• ").replace(/\*\*|__|`/g, "").replace(/\s*\n\s*/g, "\n").trim(), images];
}
/** La réponse découpée en écrans de `lignes` lignes de `large` lettres (une lettre japonaise en vaut deux), de préférence à la fin d'une phrase. */
export function couperEnEcrans(texte, large, lignes = LIGNES) {
  const place = t => t.split("\n").reduce((n, l) => n + Math.max(1, Math.ceil([...l].reduce((k, c) => k + (c > "\u2e7f" ? 2 : 1), 0) / large)), 0), ecrans = []; let reste = texte.trim();
  while (reste && place(reste) > lignes) {
    let n = 0, k = 0; for (const m of reste.matchAll(/[\u2e80-\uffff]|[^\s\u2e80-\uffff]+\s*|\s+/g)) { if (place(reste.slice(0, m.index + m[0].length).trim()) > lignes) break; n = m.index + m[0].length; }
    n ||= Math.min(reste.length, large * lignes); for (const m of reste.slice(0, n).matchAll(/[.!?…。！？]["»)]?(?=\s|$)|\n|[。！？]/g)) k = m.index + m[0].length;
    if (k > n / 2) n = k; ecrans.push(reste.slice(0, n).trim()); reste = reste.slice(n).trim();
  }
  return reste || !ecrans.length ? [...ecrans, reste] : ecrans;
}
const el = (balise, classe, texte) => { const e = document.createElement(balise); if (classe) e.className = classe; if (texte != null) e.textContent = texte; return e; };
const donnee = e => { e.translate = false; return e; };   // un titre, un nom, un objet de mail : jamais traduit

/** Les anneaux du réacteur, un élément par anneau : le navigateur les tourne sans rien redessiner. */
const cercle = (r, epais, tirets, plus = "") => `<circle cx="230" cy="230" r="${r}" fill="none" stroke="currentColor" stroke-width="${epais}" ${tirets ? `pathLength="360" stroke-dasharray="${tirets}"` : ""} ${plus}/>`;
const ANNEAUX = [["a1", cercle(222, 10, "1 4", 'opacity=".55"')], ["a2", cercle(203, 3, "") + cercle(203, 9, "38 12 8 62 70 170")], ["a3", cercle(186, 2, "2 3", 'opacity=".8"') + cercle(180, 6, "4 116")], ["a4", cercle(168, 12, "26 10", 'opacity=".28"')], ["voix", cercle(150, 5, "")], ["fixe", cercle(214, 4, "", 'class="seconde" pathLength="60" stroke-dasharray="0 60" transform="rotate(-90 230 230)"')]]
  .map(([c, d]) => `<i class="${c}"><svg viewBox="0 0 460 460">${d}</svg></i>`).join("");

/** Met à jour `a` d'après `b` sans remplacer ses boutons : l'index ou le doigt posé dessus n'est pas interrompu quand un chiffre change. */
function accorder(a, b) {
  if (a.tagName !== b.tagName || a.children.length !== b.children.length || a.dataset.cle !== b.dataset.cle) return a.replaceWith(b);
  const neufs = [...b.children];   // relevés d'abord : replaceWith() sort les enfants de `b`, et les suivants changeraient de rang
  if (neufs.length) [...a.children].forEach((x, i) => accorder(x, neufs[i])); else if (a.textContent !== b.textContent) a.textContent = b.textContent;
  const vise = a.classList.contains("vise"); a.className = b.className; if (vise) a.classList.add("vise"); else a.style.cssText = b.style.cssText;
  if (a.tagName === "BUTTON") { a.disabled = b.disabled; Object.assign(a.dataset, b.dataset); }
}

/** @param {{ api: Function, agir?: Function, stats: () => object, etat: (t: string) => void, miroir?: boolean, pages?: string[] }} o
 *  `agir(quoi, valeur)` : un bouton de la tablette (musique, maison, minuteur) ; rend { ok, message }.
 *  `image(adresse)` : l'adresse affichable d'une image de HAPPY (elle demande le jeton).
 *  `boite`, `depart` : un panneau en vol (holo-vols.js) a sa propre boîte, et repart de ce que la page montrait. `seule()` : aucun panneau ne vole.
 *  `miroir` : l'image est montrée comme dans une glace (webcam du PC) ; pas celle de l'appareil photo du téléphone. `pages` : les pages proposées. */
export function creerTablette({ api, presse = () => { }, agir = async () => null, stats, etat, image = async u => u, miroir = true, pages = Object.keys(PAGES), boite = document.querySelector("#tablette"), aide = boite.nextElementSibling, depart = null, seule = () => true }) {
  const corps = boite.querySelector(".tb-corps"), menu = boite.querySelector("nav"), dit = boite.querySelector(".tb-dit");
  // le décor, en couches à des hauteurs différentes : la plaque de verre, les anneaux derrière le texte, le cadre devant (--px et --py : l'inclinaison)
  const couche = (classe, html) => { const e = el("div", classe); e.setAttribute("aria-hidden", "true"); e.innerHTML = html; return e; };
  const plaque = couche("tb-plaque", "<i></i>"), anneaux = couche("tb-anneaux", ANNEAUX), cadre = couche("tb-cadre", '<i></i><i></i><i></i><i></i><b class="nom" translate="no">H.A.P.P.Y.</b><b class="page"></b><b class="moment" translate="no"></b><b class="charge" translate="no"></b>');
  boite.querySelector(".tb-verre").before(plaque, anneaux); boite.append(cadre); const seconde = anneaux.querySelector(".seconde");
  const suivi = new SuiviEcran();
  const T = { ouverte: false, page: "accueil", coins: null, format: 9 / 16, vue: 0, aidee: 0 };
  let hud = null, agenda = null, mails = null, tours = 0, dessine = "", vise = null, viseDepuis = 0, viseVu = 0, cliques = 0, dernierClic = 0, media = null, maison = null, luMedia = 0, luMaison = 0, suite = 0, rang = 0, minuterie = 0, ech = null, retour = null; const photos = new Map(), attente = new Map(); if (depart) ({ hud, agenda, mails, media, maison, ech, suite } = depart);

  for (const [cle, nom] of Object.entries(PAGES).filter(([c]) => pages.includes(c))) { const b = el("button", "", nom); b.type = "button"; b.dataset.page = cle; b.onclick = () => T.montrer(cle); menu.append(b); }
  const plus = el("button", "", "Plus"); plus.type = "button"; plus.dataset.rang = "1"; plus.onclick = () => { rang = 1 - rang; ranger(); }; menu.append(plus);
  function ranger() { for (const b of menu.children) if (b !== plus) b.hidden = Math.floor(pages.indexOf(b.dataset.page) / RANG) !== rang; plus.textContent = rang ? "Retour" : "Plus"; }

  // ---------------------------------------------------------------- ce qui est écrit
  const heure = () => new Date().toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" });
  const jour = () => new Date().toLocaleDateString(HappyLangue.locale(), { weekday: "long", day: "numeric", month: "long" });
  const jauge = (nom, v, unite = "%") => { const z = el("div", "tb-jauge"), i = el("i"); i.style.setProperty("--v", (v || 0) / 100); z.append(el("span", "", nom), donnee(el("b", "", v == null ? "—" : `${Math.round(v)} ${unite}`)), i); return z; };
  const ligne = (a, b, classe = "") => { const z = el("div", "tb-ligne " + classe); z.append(el("b", "", a), donnee(el("span", "", b))); return z; };
  const vide = t => el("p", "tb-vide", t);
  const minuteurs = () => (stats()?.minuteurs || []).map(m => ligne(`${Math.floor(m.reste_s / 60)}:${String(m.reste_s % 60).padStart(2, "0")}`, m.libelle, "or"));
  const aVenir = () => [...(agenda?.agenda || []).filter(e => !e.passe), ...(agenda?.cours || [])].sort((a, b) => a.quand < b.quand ? -1 : 1);
  /** Un bouton du panneau : `cle` le reconnaît d'une seconde à l'autre, `quoi` et `valeur` disent l'ordre. */
  const bouton = (nom, quoi, valeur, { classe = "", tenir = 0, repete = false } = {}) => { const b = el("button", classe, nom); b.type = "button"; Object.assign(b.dataset, { cle: quoi + "." + JSON.stringify(valeur ?? ""), quoi, valeur: JSON.stringify(valeur ?? null) }); if (tenir) b.dataset.tenir = tenir; if (repete) b.dataset.repete = "1"; return b; };
  const etatDe = a => a.absent || !a.lu ? "Injoignable" : attente.has(a.id) ? "Un instant…" : a.mesure != null ? "" : a.type === "cover" ? a.allume ? "Ouvert" : "Fermé" : a.type === "lock" ? a.allume ? "Déverrouillée" : "Verrouillée" : ["scene", "script"].includes(a.type) ? "Prête" : a.allume ? "Allumé" : "Éteint";
  function appareil(a) {
    const [nom, quoi] = (GESTES[a.type] || [[], []])[a.allume ? 1 : 0], agit = quoi && !a.absent && a.lu && !attente.has(a.id);
    const b = bouton("", "maison", { id: a.id, quoi: quoi || "" }, { classe: "tb-app" + (a.allume ? " on" : ""), tenir: POINTER_MAISON }), etat = etatDe(a); b.dataset.cle = "app." + a.id; b.disabled = !agit;
    b.append(donnee(el("b", "", a.nom)), etat ? el("span", "", etat) : donnee(el("span", "", `${a.mesure}${a.consigne != null ? " → " + a.consigne : ""}`)), el("em", "", agit ? nom : "")); return b;
  }
  const CONTENU = {
    musique() {
      const h = el("div", "tb-titre"), l = el("div", "tb-lecteur"), v = el("div", "tb-lecteur petit");
      if (media?.titre) h.append(donnee(el("b", "", media.titre)), donnee(el("span", "", media.source || ""))); else h.append(el("b", "", media ? "Je ne vois pas de titre" : "Je regarde…"), el("span", "", "Les boutons marchent quand même."));
      l.append(bouton("⏮", "musique", "precedent"), bouton("⏯", "musique", "lecture", { classe: "grand" }), bouton("⏭", "musique", "suivant")); v.append(bouton("Volume −", "musique", "volume-", { repete: true }), bouton("Volume +", "musique", "volume+", { repete: true })); return [h, l, v];
    },
    maison() {
      if (!maison) return [vide("Je regarde…")];
      const l = (maison.appareils || []).filter(a => a.nom).sort((a, b) => !!GESTES[b.type] - !!GESTES[a.type]); if (!l.length) return [vide("Aucun appareil. Connecte ta maison dans HAPPY, page « Ma maison ».")];
      const n = l.length > PAR_ECRAN ? PAR_ECRAN - 1 : PAR_ECRAN, tours = Math.ceil(l.length / n), g = el("div", "tb-grille"); suite %= tours; g.append(...l.slice(suite * n, suite * n + n).map(appareil));
      if (tours > 1) { const b = bouton("", "suite", 0, { classe: "tb-app suite" }); b.append(el("b", "", "Suite"), donnee(el("span", "", `${suite + 1} / ${tours}`)), el("em", "", "")); g.append(b); } return [g];
    },
    minuteurs() {
      const l = (stats()?.minuteurs || []).slice(0, 3).map(m => { const z = ligne(`${Math.floor(m.reste_s / 60)}:${String(m.reste_s % 60).padStart(2, "0")}`, m.libelle || "", "or"); z.append(bouton("Arrêter", "minuteur", { id: m.id })); z.dataset.cle = "minuteur." + m.id; return z; });
      const g = el("div", "tb-lecteur petit bas"); g.append(...[5, 10, 25].map(n => bouton(`+ ${n} min`, "minuteur", { minutes: n }))); return [...(l.length ? l : [vide("Aucun minuteur. Lance-en un :")]), g];
    },
    accueil() {
      const g = el("div", "tb-accueil"), h = el("div", "tb-heure"), suite = aVenir()[0], s = stats() || {}, bas = el("div", "tb-jauges");
      h.append(donnee(el("b", "", heure()))); const quand = el("div", "tb-jour"); quand.append(donnee(el("span", "", jour()))); if (hud?.meteo) quand.append(el("em", "", hud.meteo));
      bas.append(jauge("Processeur", s.cpu), jauge("Mémoire", s.ram), jauge("Disque", s.disque));
      const cote = el("div", "tb-cote"); cote.append(quand, ...(suite ? [ligne(suite.quand_fr, suite.titre)] : agenda ? [vide("Rien de prévu dans ton agenda.")] : []), ...minuteurs().slice(0, 1), bas); g.append(h, cote); return [g];
    },
    agenda() { const l = aVenir().slice(0, 6); return agenda ? l.length ? l.map(e => ligne(e.quand_fr, e.titre)) : [vide("Rien de prévu dans ton agenda.")] : [vide("Je regarde…")]; },
    mails() {
      if (!mails) return [vide("Je regarde…")];
      if (mails.erreur) return [vide(mails.erreur)];
      return mails.mails.length ? mails.mails.map(m => { const z = ligne(m.de, m.sujet || "(sans objet)"); donnee(z.firstChild); return z; }) : [vide("Aucun mail non lu.")];
    },
    systeme() {
      const s = stats() || {}, z = el("div", "tb-jauges grandes"); z.append(jauge("Processeur", s.cpu), jauge("Mémoire", s.ram), jauge("Disque", s.disque)); if (s.batterie != null) z.append(jauge("Batterie", parseFloat(s.batterie)));
      return [z, ...minuteurs().slice(0, 2)];
    },
    parler() {
      const e = boite.dataset.etat, occupe = ETATS[e], bas = el("div", "tb-lecteur petit bas"), b = bouton(e === "parle" || !occupe ? "Parler" : occupe, "parler", 1, { classe: "grand" }); b.dataset.cle = "parler"; b.disabled = !!occupe && e !== "parle"; bas.append(b);
      if (!ech) return [vide("Dis « Happy », puis ta question, ou garde l'index sur « Parler ». Ma réponse s'écrira ici."), bas];
      const q = donnee(el("p", "tb-question", ech.toi)), z = el("div", "tb-reponse"), src = photos.get(ech.images.at(-1)); if (src) { const i = el("img"); i.src = i.dataset.cle = src; i.alt = ""; z.append(i); }
      const t = ech.ecrans.length ? donnee(el("p", "", ech.ecrans[ech.i])) : el("p", "attend", "Je réfléchis"); t.dataset.cle = ech.debut + "." + ech.i + "." + ech.ecrans.length; z.append(t);
      if (ech.ecrans.length > 1) { const n = donnee(el("span", "tb-rang", `${ech.i + 1} / ${ech.ecrans.length}`)), g = bouton("◀", "ecran", -1), d = bouton("▶", "ecran", 1); g.disabled = !ech.i; d.disabled = ech.i === ech.ecrans.length - 1; bas.append(g, n, d); }
      return [q, z, bas];
    },
    modele: () => [],                                     // le modèle 3D flotte devant la vitre (hologramme.js)
  };
  /** Une animation du panneau, rejouée depuis le début. */
  const jeux = {}; const jouer = (nom, ms) => { clearTimeout(jeux[nom]); boite.classList.remove(nom); void boite.offsetWidth; boite.classList.add(nom); jeux[nom] = setTimeout(() => boite.classList.remove(nom), ms); };
  function dessiner() {
    if (!T.ouverte) return;
    const s = stats(), d = new Date(), ecrire = (q, t) => { const e = cadre.querySelector(q); if (e.textContent !== t) e.textContent = t; };
    seconde.setAttribute("stroke-dasharray", `${d.getSeconds()} 60`); ecrire(".page", PAGES[T.page]); ecrire(".moment", d.toLocaleDateString(HappyLangue.locale(), { weekday: "short", day: "2-digit", month: "short" }) + " · " + heure());
    ecrire(".charge", s ? `CPU ${Math.round(s.cpu || 0)} · RAM ${Math.round(s.ram || 0)}` : "");
    const neuf = CONTENU[T.page](), cle = T.page + neuf.map(e => e.outerHTML).join(""); if (cle === dessine) return;
    dessine = cle;
    if (boite.dataset.page === T.page && corps.children.length === neuf.length) [...corps.children].forEach((a, i) => accorder(a, neuf[i])); else { corps.replaceChildren(...neuf); if (boite.dataset.page && boite.dataset.page !== T.page) jouer("entre", 700); }
    if (vise && !vise.isConnected) viser(null); boite.dataset.page = T.page;
    for (const b of menu.children) if (b !== plus) { b.classList.toggle("on", b.dataset.page === T.page); b.setAttribute("aria-pressed", b.dataset.page === T.page); }
  }
  // ---------------------------------------------------------------- la conversation
  /** Ta dernière question, et la réponse de HAPPY à mesure qu'elle arrive. `retour` : la page à remettre quand elle est lue. */
  function entendre(m) {
    if (m.role === "toi") { ech = { toi: m.texte, texte: "", images: [], ecrans: [], i: 0, vu: Date.now(), debut: Date.now() }; if (T.page === "parler") dessiner(); return; }
    if (!ech || Date.now() - (ech.texte ? ech.recu : ech.debut) > 90_000) return;                // une alerte, un minuteur fini : ce n'est pas une réponse
    const [texte, images] = lireReponse(m.texte), premier = !ech.ecrans.length; ech.texte = (ech.texte + "\n" + texte).trim(); ech.images.push(...images); ech.recu = Date.now(); if (premier) ech.vu = ech.recu;
    const decouper = () => { ech.ecrans = couperEnEcrans(ech.texte, photos.get(ech.images.at(-1)) ? 34 : 54); ech.i = Math.min(ech.i, ech.ecrans.length - 1); }; decouper();
    for (const u of images) { const mien = ech; image(u).then(async s => { const i = new Image(); i.src = s; await i.decode(); photos.set(u, s); if (photos.size > 6) photos.delete(photos.keys().next().value); if (ech === mien) { decouper(); dessiner(); } }).catch(() => { }); }
    if (!depart && T.page !== "parler" && T.page !== "modele" && !ech.ailleurs && (images.length || ech.texte.length > 60)) { retour = T.page; aller("parler"); } else if (T.page === "parler") dessiner();
  }
  /** L'écran suivant quand celui-ci a eu le temps d'être lu ; à la fin, la page d'avant revient. Un écran tourné à la main reste. */
  function tourner() {
    if (!ech?.ecrans.length || vise) return; const passe = Date.now() - ech.vu, lu = Math.max(3000, ech.ecrans[ech.i].length / LIRE * 1000);
    if (ech.i < ech.ecrans.length - 1) { if (!ech.main && passe > lu) { ech.i++; ech.vu = Date.now(); dessiner(); } }
    else if (retour && passe > lu + RETOUR && !ETATS[boite.dataset.etat]) { const p = retour; retour = null; aller(p); }
  }
  // ---------------------------------------------------------------- ce qu'elle commande
  const direIci = texte => { if (!texte) return; dit.textContent = texte; boite.classList.add("repond"); clearTimeout(minuterie); minuterie = setTimeout(() => boite.classList.remove("repond"), 3500); };
  const lireMedia = async () => { luMedia = Date.now(); const r = await api("media"); if (r) { media = r; dessiner(); } };
  const lireMaison = async () => { luMaison = Date.now(); const r = await api("domotique"); if (r) { maison = r; dessiner(); } };
  corps.addEventListener("click", async e => {
    const b = e.target.closest("button[data-quoi]"); if (!b || b.disabled) return;
    const quoi = b.dataset.quoi, valeur = JSON.parse(b.dataset.valeur); if (quoi === "suite") { suite++; return dessiner(); } if (quoi === "ecran") { ech.i = Math.max(0, Math.min(ech.ecrans.length - 1, ech.i + valeur)); ech.vu = Date.now(); ech.main = true; return dessiner(); }
    if (quoi === "maison") { attente.set(valeur.id, 1); dessiner(); }
    const r = await agir(quoi, valeur); direIci(r?.message || (r?.ok ? "" : "Le PC ne répond pas."));
    if (quoi === "musique") setTimeout(lireMedia, 700);
    if (quoi === "maison") { await new Promise(ok => setTimeout(ok, 1200)); await lireMaison(); attente.delete(valeur.id); dessiner(); setTimeout(lireMaison, 2500); }
  });
  /** Chaque chose à son rythme : l'agenda toutes les 20 s, la météo toutes les minutes, les mails toutes les 2 minutes et seulement quand on les regarde.
   *  Pareil pour la musique (3 s) et la maison (5 s). */
  async function rafraichir(tout) {
    if (!T.ouverte) return;
    if (tout || tours % 20 === 0) api("agenda").then(r => { if (r) { agenda = r; dessiner(); } });
    if (tout || tours % 60 === 0) api("hud").then(r => { if (r) { hud = r; dessiner(); } });
    if (T.page === "mails" && (!mails || Date.now() - mails.t > 120_000) && !mails?.demande) {
      const avant = mails; mails = { ...(avant || { mails: [], erreur: "Je regarde…" }), t: Date.now(), demande: true };
      const r = await api("holo/tablette"); mails = r ? { ...r, t: Date.now() } : { ...(avant || { mails: [], erreur: "Ta boîte mail ne répond pas." }), t: Date.now() };
    }
    if (T.page === "parler") tourner();
    if (T.page === "musique" && Date.now() - luMedia > 3000) lireMedia();
    if (T.page === "maison" && Date.now() - luMaison > 5000) lireMaison();
    tours++; dessiner();
  }
  const battement = setInterval(() => { if (!boite.isConnected) return clearInterval(battement); if (T.ouverte && !document.hidden) rafraichir(); }, 1000);

  // ---------------------------------------------------------------- où elle est
  /** Les marqueurs d'une image, et la taille de cette image : la tablette se pose dessus. `largeur`, `hauteur` : l'image, en pixels. */
  T.image = (marques, t, largeur, hauteur) => {
    if (!T.ouverte) return;
    const c = suivi.lire(marques, t); T.format = hauteur / largeur;
    if (!c) { T.coins = T.support = null; boite.classList.remove("la"); if (t - Math.max(T.vue, T.aidee) > 2500 && seule()) { T.aidee = t; etat("Tablette : montre ton téléphone, ou la feuille, à la webcam."); aide.classList.add("la"); } return; }
    // l'image est affichée en miroir et remplit la fenêtre : la droite de la feuille devient la gauche de l'écran, et le texte se lit à l'endroit
    const k = Math.max(innerWidth / largeur, innerHeight / hauteur) * largeur, vers = ([u, v]) => [innerWidth / 2 + (miroir ? 0.5 - u : u - 0.5) * k, innerHeight / 2 + (v - T.format / 2) * k];
    if (!T.coins) { if (t - T.vue > 1500 || !T.vu) jouer("deploie", 1300); T.vu = true; boite.classList.add("la"); aide.classList.remove("la"); etat("Tablette : garde l'index sur un bouton pour changer de page, ou dis « mes mails », « mon agenda »."); }
    T.support = (marques.length && supportEntier(marques)) || T.support;
    T.vue = t; T.coins = (miroir ? [c[1], c[0], c[3], c[2]] : c).map(vers); boite.style.transform = matriceCSS(T.coins);
    pencher(orientation(miroir ? [c[1], c[0], c[3], c[2]].map(([u, v]) => [1 - u, v]) : c, T.format));
    T.sens = () => orientation([c[1], c[0], c[3], c[2]].map(([u, v]) => [1 - u, v]), T.format);
  };
  T.verre = oui => boite.classList.toggle("verre", oui);      // la feuille ne se voit plus derrière
  /** Le PC ne suit plus : les anneaux s'arrêtent de tourner, tout le reste est gardé. */
  T.calmer = oui => boite.classList.toggle("calme", oui);
  /** Une couche à la hauteur h au-dessus du verre se décale de h × (--px, --py) : c'est ce qu'on verrait si elle flottait vraiment. */
  let px = 0, py = 0;
  function pencher(s) {
    if (!s || s.z[2] < .2) return; const borne = v => Math.max(-.8, Math.min(.8, v));
    px += (borne(-s.x[2] / s.z[2]) - px) * .35; py += (borne(s.y[2] / s.z[2]) - py) * .35; boite.style.setProperty("--px", px.toFixed(3)); boite.style.setProperty("--py", py.toFixed(3));
  }
  /** Un panneau en vol dit lui-même comment il penche. */
  T.incliner = (x, y) => { boite.style.setProperty("--px", x.toFixed(3)); boite.style.setProperty("--py", y.toFixed(3)); };
  T.copie = () => ({ hud, agenda, mails: mails && { ...mails, demande: false }, media, maison, ech: ech && { ...ech }, suite });
  T.tenir = oui => boite.classList.toggle("tenu", oui);
  T.renaitre = () => { if (T.coins) jouer("deploie", 1300); aide.classList.remove("la"); };
  T.ouvrir = page => { const deja = T.ouverte; T.ouverte = true; T.vue = T.aidee = performance.now(); boite.hidden = false; if (page && pages.includes(page)) T.page = page; rang = Math.floor(pages.indexOf(T.page) / RANG); ranger(); dessine = ""; dessiner(); if (!deja) { tours = 0; T.vu = false; suivi.oublier(); } rafraichir(!deja); };
  T.fermer = () => { T.ouverte = false; ech = retour = null; T.coins = T.support = null; suivi.oublier(); viser(null); boite.hidden = true; boite.classList.remove("la", "tenu"); if (!depart) aide.classList.remove("la"); };
  T.montrer = page => { retour = null; if (ech && page !== "parler") ech.ailleurs = true; return aller(page); };        // une page demandée : la réponse ne prend pas sa place
  const aller = page => { if (!pages.includes(page)) return false; T.page = page; rang = Math.floor(pages.indexOf(page) / RANG); ranger(); dessine = ""; dessiner(); rafraichir(); return true; };
  T.suivante = sens => { const l = pages; T.montrer(l[(l.indexOf(T.page) + sens + l.length) % l.length]); };

  // ---------------------------------------------------------------- l'index sur un bouton
  const tenue = b => +b.dataset.tenir || POINTER;
  function viser(b, t) {
    if (vise !== b) { vise?.classList.remove("vise"); vise = b; viseDepuis = t; cliques = 0; b?.classList.add("vise"); }
    vise?.style.setProperty("--tenu", cliques ? 1 : Math.min(1, (t - viseDepuis) / tenue(vise)).toFixed(2));
  }
  /** Seule une main qui montre du doigt compte : celle qui tient la feuille ne clique jamais. */
  T.mains = (liste, t = performance.now()) => {
    if (!T.coins) return viser(null, t);
    let b = null, x = 0, y = 0;
    for (const m of liste) {
      const { plis } = mesurerMain(m.p, m.monde); if (plis[0] < 1.5 || plis.slice(1).filter(x => x < 1.35).length < 2) continue;
      x = (1 - m.p[8][0]) * innerWidth; y = m.p[8][1] * innerHeight; const dessus = document.elementsFromPoint(x, y).find(e => e.closest("#tablette, .tb-vol")); b = dessus?.closest("#tablette, .tb-vol") === boite && dessus.closest("button") || null; if (b) break;
    }
    if (b) viseVu = t; else if (vise && t - viseVu < ECART) b = vise;
    viser(b, t); if (b?.disabled && !cliques) viseDepuis = t;                 // la lampe qui vient de s'allumer attend que le doigt se lève avant de pouvoir s'éteindre
    if (b && !b.disabled && (cliques ? b.dataset.repete && t - dernierClic >= REPETER : t - viseDepuis >= tenue(b))) { cliques++; dernierClic = t; b.click(); presse(x, y); }
  };

  /** HAPPY écoute, réfléchit, parle : la même chose que le bandeau de l'hologramme, sur la tablette. */
  T.dire = m => {
    if (m.type === "niveau") return boite.style.setProperty("--n", Math.min(1, (m.v || 0) * 1.4));
    if (m.type === "etat") { boite.dataset.etat = m.traitement && m.etat === "veille" ? "reflechit" : m.etat || ""; if (T.page === "parler") dessiner(); }
    else if (m.type === "message" && (m.role === "toi" || m.role === "jarvis")) { dit.textContent = (m.role === "toi" ? "› " : "") + lireReponse(m.texte)[0]; entendre(m); }
  };
  boite.style.width = ECRAN.l + "px"; boite.style.height = ECRAN.h + "px";
  return T;
}

// H.A.P.P.Y. — Hologramme : la scène de l'atelier. « T'es là ? » : l'atelier s'allume élément par élément, dans le noir.
// « Ouvre un nouveau projet, appelle-le Mark 2 » : la fiche du projet s'écrit et l'armure se matérialise, des bottes au casque.
// Tout ce que la fiche affiche est vrai (dossier créé, nombre de pièces du modèle, accès choisi).

const $ = s => document.querySelector(s);
const borne = v => Math.max(0, Math.min(1, v));
const doux = v => { v = borne(v); return v * v * (3 - 2 * v); };
const sortie = v => 1 - Math.pow(1 - borne(v), 3);
const DUREE = 3.1, DEPART = { d: 5.4, el: 0.86, az: -0.7 }, ARRIVEE = { d: 2.75, el: 0.24, az: 0 };

/** Le son de l'allumage, fabriqué par la page (aucun fichier) : un grondement qui monte, puis une note claire. */
function sonAllumage() {
  try {
    const c = new AudioContext(); if (c.state !== "running") { c.close(); return; }
    const t = c.currentTime, sortieSon = c.createGain(); sortieSon.gain.value = 0.16; sortieSon.connect(c.destination);
    const note = (type, f0, f1, debut, duree, volume) => {
      const o = c.createOscillator(), g = c.createGain(); o.type = type; o.connect(g).connect(sortieSon);
      o.frequency.setValueAtTime(f0, t + debut); o.frequency.exponentialRampToValueAtTime(f1, t + debut + duree * 0.7);
      g.gain.setValueAtTime(0.0001, t + debut); g.gain.exponentialRampToValueAtTime(volume, t + debut + duree * 0.35); g.gain.exponentialRampToValueAtTime(0.0001, t + debut + duree);
      o.start(t + debut); o.stop(t + debut + duree + 0.05);
    };
    note("sine", 38, 92, 0, 2.6, 0.9); note("triangle", 76, 184, 0.15, 2.3, 0.22); note("sine", 660, 880, 1.9, 1.1, 0.12); note("sine", 990, 1320, 2.05, 1.2, 0.06);
    setTimeout(() => c.close(), 4200);
  } catch (e) { /* pas de son : la lumière suffit */ }
}

/**
 * @param {{ atelier: object, geres: object[], ATC: object, HOLO: object,
 *           montrerObjet: (n: string) => Promise<void>, assembler: () => void, objet: () => object, preparer: (n: string) => Promise<any> }} o
 *   `geres` : les éléments dont animerAtelier() choisit déjà la visibilité à chaque image.
 */
export function creerScene(o) {
  const { atelier, ATC, HOLO } = o, geres = new Set(o.geres);
  Object.assign(ATC, ARRIVEE);
  let allumage = null, montee = null, temps = 0, projet = null, frappe = 0;

  const elements = () => atelier.children.map((c, i) => {
    const m = c.material, opacite = m && m.transparent && typeof m.opacity === "number" && !geres.has(c) ? m.opacity : null;
    return { c, i, opacite };
  });
  /** L'interface s'efface ; elle revient dès que la souris va la chercher au bord de l'écran. */
  function nue(oui) { document.body.classList.toggle("scene", oui); }
  addEventListener("pointermove", e => {
    if (document.body.classList.contains("scene") && !e.buttons && e.isTrusted && (e.clientY < 70 || e.clientY > innerHeight - 60 || e.clientX < 24)) nue(false);
  }, { passive: true });

  function allumer(son) {
    finir(); nue(true); fermerFiche();
    allumage = { t0: temps, liste: elements() };
    Object.assign(ATC, DEPART);
    const noir = $("#noir"); noir.style.transition = "none"; noir.style.opacity = 1; void noir.offsetWidth; noir.style.transition = ""; noir.style.opacity = 0;
    if (son) sonAllumage();
  }
  function finir() {
    if (allumage) for (const { c, opacite } of allumage.liste) { c.visible = true; c.scale.setScalar(1); if (opacite != null) c.material.opacity = opacite; }
    allumage = null; Object.assign(ATC, ARRIVEE);
  }
  function animerAllumage() {
    const t = temps - allumage.t0;
    for (const { c, i, opacite } of allumage.liste) {
      const age = t - 0.15 - i * 0.105;                            // le plateau d'abord, puis les anneaux, le faisceau, la grille, les murs
      const vacille = age < 0.3 && Math.sin(age * 90 + i) < -0.1;  // un néon qui accroche
      const la = age > 0 && !vacille;
      c.visible = geres.has(c) ? c.visible && la : la;
      if (opacite != null) c.material.opacity = opacite * borne(age / 0.5) * (1 + 0.9 * Math.exp(-Math.max(0, age - 0.3) * 5));
      if (i < 9 || geres.has(c)) c.scale.setScalar(0.35 + 0.65 * sortie(age / 0.7));
    }
    const k = doux(t / DUREE);
    for (const x of ["d", "el", "az"]) ATC[x] = DEPART[x] + (ARRIVEE[x] - DEPART[x]) * k;
    if (t > DUREE + 0.4) { finir(); o.preparer("mark2").catch(() => { }); }      // l'atelier est allumé : l'armure se prépare en coulisse
  }

  // ------------------------------------------------------------ la fiche du projet
  function fermerFiche() { clearInterval(frappe); $("#projet").classList.remove("la"); projet = null; }
  function ligne(cle, valeur, classe = "") {
    let l = $(`#projet [data-cle="${cle}"]`);
    if (!l) { l = document.createElement("div"); l.className = "ligne"; l.dataset.cle = cle; l.append(document.createElement("span"), document.createElement("b")); $("#projet-lignes").appendChild(l); }
    l.children[0].textContent = cle; l.children[1].textContent = valeur; l.children[1].className = classe;
  }
  async function ouvrirProjet(c) {
    if (allumage) { const reste = (DUREE - (temps - allumage.t0)) * 1000; if (reste > 0) await new Promise(r => setTimeout(r, reste)); }
    nue(true); $("#projet-lignes").textContent = ""; projet = c;
    $("#projet-titre").textContent = c.nouveau ? "Nouveau projet" : "Projet ouvert";
    const nom = $("#projet-nom"); nom.textContent = ""; $("#projet").classList.add("la");
    let i = 0; clearInterval(frappe);
    frappe = setInterval(() => { nom.textContent = c.nom.slice(0, ++i); if (i >= c.nom.length) clearInterval(frappe); }, 75);
    ligne("Dossier", c.dossier); ligne("Modèle", c.modele_nom); ligne("Pièces", "…"); acces(c.secret);
    HOLO.montee.value = -1;                                        // rien n'est encore matérialisé
    try { await o.montrerObjet(c.modele); } catch (e) { /* le message d'erreur est déjà à l'écran */ }
    const u = o.objet() && o.objet().userData;
    if (!u || !u.piecesEclatees) { HOLO.montee.value = 9; return; }
    ligne("Pièces", String(u.piecesEclatees.length));
    o.assembler(); montee = { t0: temps };
  }
  /** null : pas encore choisi ; true : ce PC seulement ; false : tu pourras le publier. */
  function acces(secret) {
    if (!projet && secret != null && !$("#projet").classList.contains("la")) return;
    ligne("Accès", secret == null ? "À choisir" : secret ? "Secret · ce PC uniquement" : "Publication possible, à ta demande", secret ? "secret" : secret == null ? "attente" : "");
  }

  return {
    allumer, ouvrirProjet, acces, fermerFiche, nue,
    get enCours() { return !!(allumage || montee); },
    animer(t) {
      temps = t;
      if (allumage) animerAllumage();
      if (montee) { const k = (temps - montee.t0) / 3.1; HOLO.montee.value = -0.05 + 1.5 * doux(k); if (k >= 1) { montee = null; HOLO.montee.value = 9; } }
    },
    arreter() { finir(); montee = null; HOLO.montee.value = 9; },
  };
}

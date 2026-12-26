// HAPPY CORE · façade : choisit le moteur (WebGL, sinon Canvas 2D), fait tourner la boucle d'animation et adapte
// la qualité à l'appareil.
//
//   const noyau = HappyCore.creer(canvas, { canal: "app", densite: 1600, audio: () => niveau0a1 | null });
//   HappyCore.publier("app", "reflexion");            // n'importe où dans l'appli, sans connaître le moteur
//
// Images par seconde selon l'état : 30 au repos, 60 quand HAPPY travaille, écoute ou parle, 15 hors ligne,
// 12 la nuit ou si l'appareil demande moins d'animations ; rien quand le noyau n'est pas à l'écran.
// Option « largeurMax » : pixels dessinés au plus, quand le noyau remplit l'écran (la carte graphique d'un portable suit alors).
// Option « economie » (fonction -> vrai ou faux) : 12 images au repos, 24 en activité, et une définition réduite.
// Option « film » : HAPPY se filme image par image. Rien ne presse : toute la densité, et deux pixels dessinés pour un à l'écran.
// Qualité adaptative : si les images arrivent en retard, la résolution puis la densité baissent par paliers ;
// elles remontent quand l'appareil suit de nouveau.
(function () {
  "use strict";
  const HC = window.HappyCore = window.HappyCore || {};
  const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const PALIERS = [{ res: 1, dens: 1 }, { res: .82, dens: .82 }, { res: .68, dens: .62 }, { res: .55, dens: .45 }];
  HC.instances = [];
  // Teinte (modes de vie) : HappyCore.teinter("#d98b7a") garde le dessin et la lumière du noyau dans une autre couleur ; sans
  // couleur, il reprend son orange. Le rouge d'une erreur reste rouge.
  let teinte = null;
  HC.teinter = function (couleur) {
    const n = /^#[0-9a-f]{6}$/i.test(couleur || "") ? parseInt(couleur.slice(1), 16) : null;
    const c = n === null ? null : [n >> 16, n >> 8 & 255, n & 255], haut = c && Math.max(...c, 1);
    teinte = c && c.map(x => x / haut);
  };

  HC.creer = function (toile, options) {
    const o = Object.assign({ canal: "app", densite: 1200, largeurMax: Infinity, audio: null, film: false, force2D: false, economie: () => false }, options || {});
    const pilote = new HC.Pilote(o.canal, { audio: o.audio });
    let cv = toile, rendu = null, mode = "", pertes = 0, palier = 0, prochain = 0, precedent = 0, retard = 1, cout = 0, lent = 0, rapide = 0, raf = 0;

    // une toile qui a eu un contexte WebGL ne peut plus donner de contexte 2D : on la remplace à l'identique
    function nouvelleToile() {
      const n = document.createElement("canvas"); n.className = cv.className; n.style.cssText = cv.style.cssText;
      for (const a of cv.getAttributeNames()) if (a !== "width" && a !== "height") n.setAttribute(a, cv.getAttribute(a));
      cv.replaceWith(n); cv = n; return n;
    }
    function demarrer(deux) {
      if (!deux && !o.force2D) {
        try {
          rendu = new HC.RenduGL(cv, o.densite, o.film); mode = "webgl";
          cv.addEventListener("webglcontextlost", e => { e.preventDefault(); rendu = null; pertes++; }, { once: true });
          cv.addEventListener("webglcontextrestored", () => demarrer(pertes > 2), { once: true });
          return;
        } catch (e) { console.warn("HAPPY CORE : WebGL indisponible, rendu 2D.", e && e.message); rendu = null; mode = ""; nouvelleToile(); }
      }
      if (mode === "webgl") nouvelleToile();
      rendu = new HC.Rendu2D(cv, o.densite); mode = "2d";
    }
    demarrer(false);

    function adapter(t, ips) {
      if (o.film) return;                                   // l'horloge du film n'est pas la vraie : elle ferait croire à un appareil lent
      if (precedent) {
        const ecart = (t - precedent) / (1000 / ips);
        retard += (Math.min(4, ecart) - retard) * .05;
      }
      precedent = t;
      if (retard > 1.35 || cout > 14) { lent++; rapide = 0; } else if (retard < 1.1 && cout < 7) { rapide++; lent = 0; } else { lent = Math.max(0, lent - 1); }
      if (lent > 60 && palier < PALIERS.length - 1) { palier++; lent = 0; retard = 1; }
      if (rapide > 900 && palier > 0) { palier--; rapide = 0; }
    }
    const cadence = () => (calme || document.body.dataset.mqMode === "nuit") ? 12 : o.economie() ? (pilote.actif() ? 24 : 12)
      : pilote.etat === "hors" ? 15 : pilote.actif() ? 60 : 30;
    // au double de sa taille affichée, par pas de 64 : assez pour lisser les traits, sans refaire les textures à chaque image
    const largeurFilm = () => Math.max(256, Math.min(2560, Math.ceil(cv.getBoundingClientRect().width * (devicePixelRatio || 1) * 2 / 64) * 64));
    // entre deux dessins, le navigateur dort : demander les 60 images de l'écran pour en sauter la moitié le ferait travailler pour rien
    let sommeil = 0;
    const image = () => { raf = requestAnimationFrame(boucle); };
    function boucle(t) {
      if (!rendu || document.hidden || !cv.isConnected || !cv.offsetParent) {
        pilote.dernier = null; precedent = 0; sommeil = setTimeout(image, 200); return;
      }
      if (t < prochain) { image(); return; }
      const ips = cadence();
      prochain = t + 1000 / ips - 3;
      if (ips < 40) sommeil = setTimeout(image, 1000 / ips - 13); else image();
      const p = PALIERS[o.economie() ? Math.max(palier, 2) : palier], dpr = Math.min(devicePixelRatio || 1, 3) * p.res, w = o.film && mode === "webgl" ? largeurFilm() : Math.max(1, Math.round(Math.min(cv.clientWidth * dpr, o.largeurMax * p.res)));
      if (mode === "webgl") { if (cv.width !== w) cv.width = cv.height = w; rendu.taille(w, w); } else rendu.taille(w);
      const P = pilote.avancer(t), t0 = performance.now();
      P.clair = document.documentElement.dataset.mode === "clair" ? 1 : 0;      // sur fond clair, la lumière se dessine à l'encre
      P.teinte = teinte;
      rendu.dessiner(P, p.dens);
      cout += (performance.now() - t0 - cout) * .1;
      adapter(t, ips);
    }
    raf = requestAnimationFrame(boucle);

    const instance = {
      pilote,
      get toile() { return cv; },
      diagnostic: () => ({ canal: o.canal, mode, palier, etat: pilote.etat, ips: cadence(), retard: +retard.toFixed(2), cout: +cout.toFixed(2) }),
      fermer() { cancelAnimationFrame(raf); clearTimeout(sommeil); pilote.fermer(); if (rendu && rendu.liberer) rendu.liberer(); HC.instances = HC.instances.filter(x => x !== instance); },
    };
    HC.instances.push(instance);
    return instance;
  };
  HC.diagnostic = () => HC.instances.map(i => i.diagnostic());
})();

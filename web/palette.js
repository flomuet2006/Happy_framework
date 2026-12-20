// H.A.P.P.Y. 6.0 -- palettes de couleurs (commun au PC et au téléphone).
// Un thème = 3 couleurs choisies (accent, secondaire, fond) ; tout le reste (cartes, lignes, texte, version claire)
// est calculé, pour que n'importe quel choix reste cohérent et lisible.
(function (racine) {
  "use strict";
  const CLES = ["accent", "soft", "deep", "gold", "amber", "bg", "bg2", "card", "card2", "line", "text", "muted", "grille"];

  // Les 4 thèmes historiques gardent EXACTEMENT leurs couleurs d'origine.
  const HISTORIQUES = {
    stark:  { libelle: "Cyan Arc", accent: "#5ad8ff", soft: "#cdf3ff", deep: "#1b6a8c", gold: "#ffc247", amber: "#ff9c2e",
              bg: "#04070d", bg2: "#0a1a2b", card: "#0b1522", card2: "#070f19", line: "#1a3248", text: "#e8f3fb", muted: "#7d98ad", grille: "#0d1c2b" },
    mark3:  { libelle: "Rouge Forge", accent: "#ff5b45", soft: "#ffe3da", deep: "#8f2f24", gold: "#ffc247", amber: "#ff9c2e",
              bg: "#0a0505", bg2: "#240d0a", card: "#150a0a", card2: "#0e0606", line: "#4a1f1a", text: "#fbece8", muted: "#a8837d", grille: "#1d0d0c" },
    vert:   { libelle: "Vert Néon", accent: "#3dffa0", soft: "#d9ffee", deep: "#18865a", gold: "#e8ff5a", amber: "#ffb347",
              bg: "#030a07", bg2: "#0a2218", card: "#08140f", card2: "#050d0a", line: "#16422f", text: "#e6fbf1", muted: "#78a592", grille: "#0b1f16" },
    violet: { libelle: "Violet Veronica", accent: "#b48cff", soft: "#eadfff", deep: "#5d3d99", gold: "#ffd166", amber: "#ff8fc7",
              bg: "#070510", bg2: "#1a1230", card: "#0f0b1d", card2: "#0a0715", line: "#2f2557", text: "#f0ebff", muted: "#9488b8", grille: "#150f2a" },
  };
  const CLAIR_HISTORIQUE = {
    stark:  { bg: "#f1f4f8", bg2: "#ffffff", card: "#ffffff", card2: "#f5f7fa", line: "#d6dee6", text: "#0f1d29", muted: "#4d6578", grille: "#e6ecf2" },
    mark3:  { bg: "#f7f3f1", bg2: "#ffffff", card: "#ffffff", card2: "#faf6f4", line: "#e2d6d1", text: "#2a1612", muted: "#6e5953", grille: "#eee6e2" },
    vert:   { bg: "#f0f5f2", bg2: "#ffffff", card: "#ffffff", card2: "#f5f9f6", line: "#d3e0d8", text: "#10241b", muted: "#4c6a5b", grille: "#e4ece7" },
    violet: { bg: "#f4f2f9", bg2: "#ffffff", card: "#ffffff", card2: "#f8f6fc", line: "#dcd6ea", text: "#1d1433", muted: "#625880", grille: "#e9e5f2" },
  };
  // Nouveaux thèmes 6.0 : 3 couleurs chacun, le reste est calculé.
  const NOUVEAUX = {
    or:       { libelle: "Or impérial",   accent: "#ffc94a", second: "#ff7a3d", fond: "#0b0803" },
    rouge:    { libelle: "Rouge alerte",  accent: "#ff3b4e", second: "#ffb347", fond: "#0c0305" },
    orange:   { libelle: "Orange fusion", accent: "#ff8a2b", second: "#ffd84a", fond: "#0c0603" },
    rose:     { libelle: "Rose néon",     accent: "#ff5fb4", second: "#7fe8ff", fond: "#0c040a" },
    magenta:  { libelle: "Magenta",       accent: "#e85dff", second: "#ffd166", fond: "#09040d" },
    bleu:     { libelle: "Bleu abysse",   accent: "#4d8dff", second: "#7ff0ff", fond: "#03060e" },
    turquoise:{ libelle: "Turquoise",     accent: "#2ee6d6", second: "#ffcf5c", fond: "#020a0a" },
    emeraude: { libelle: "Émeraude",      accent: "#2fd47a", second: "#d6ff6b", fond: "#030a05" },
    citron:   { libelle: "Citron",        accent: "#d8ff3d", second: "#5ad8ff", fond: "#080a02" },
    arctique: { libelle: "Arctique",      accent: "#dfe9f2", second: "#8fc7ff", fond: "#06080b" },
    sable:    { libelle: "Sable",         accent: "#e8c99a", second: "#ff9c6b", fond: "#0b0906" },
    nuit:     { libelle: "Minuit",        accent: "#8a9cff", second: "#ff9ad5", fond: "#05050d" },
  };
  const ORDRE = ["stark", "mark3", "vert", "violet", ...Object.keys(NOUVEAUX)];

  // ---------- outils couleur ----------
  const hexOk = h => typeof h === "string" && /^#[0-9a-fA-F]{6}$/.test(h);
  function melange(a, b, t) {
    const A = parseInt(a.slice(1), 16), B = parseInt(b.slice(1), 16), c = k => Math.round(((A >> k) & 255) * (1 - t) + ((B >> k) & 255) * t);
    return "#" + [16, 8, 0].map(k => c(k).toString(16).padStart(2, "0")).join("");
  }
  function luminance(h) {
    const n = parseInt(h.slice(1), 16);
    const v = [n >> 16, (n >> 8) & 255, n & 255].map(x => { x /= 255; return x <= .03928 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4); });
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2];
  }
  function contraste(a, b) { const x = luminance(a), y = luminance(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); }
  function hsl(h, s, l) {   // h 0-360, s/l 0-1 -> #rrggbb
    const f = n => { const k = (n + h / 30) % 12, a = s * Math.min(l, 1 - l); return Math.round(255 * (l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))); };
    return "#" + [0, 8, 4].map(n => f(n).toString(16).padStart(2, "0")).join("");
  }
  // Fond trop clair pour un thème sombre : on l'assombrit (sinon le texte clair devient illisible).
  function fondSombre(f) { let x = f; for (let i = 0; i < 12 && luminance(x) > .012; i++) x = melange(x, "#000000", .3); return x; }

  // ---------- calcul d'une palette complète à partir de 3 couleurs ----------
  function deriver(accent, second, fond) {
    accent = hexOk(accent) ? accent.toLowerCase() : "#5ad8ff";
    second = hexOk(second) ? second.toLowerCase() : "#ffc247";
    const bg = fondSombre(hexOk(fond) ? fond.toLowerCase() : melange(accent, "#000000", .96));
    return {
      accent, gold: second, amber: melange(second, "#ff5a2a", .35),
      soft: melange(accent, "#ffffff", .78), deep: melange(accent, "#000000", .55),
      bg, bg2: melange(bg, accent, .11), card: melange(bg, accent, .065), card2: melange(bg, accent, .03),
      line: melange(bg, accent, .2), grille: melange(bg, accent, .075),
      text: melange(accent, "#ffffff", .9), muted: melange(melange(accent, "#8c96a0", .62), bg, .12),
    };
  }
  function versionClaire(t) {   // sur fond clair, l'accent lumineux serait illisible : on part de sa teinte profonde
    const accent = t.deep;
    return { ...t, accent, soft: melange(accent, "#000000", .45), deep: melange(accent, "#ffffff", .25),
             gold: melange(t.gold, "#000000", .55), amber: melange(t.amber, "#000000", .38),
             bg: melange(t.accent, "#ffffff", .94), bg2: "#ffffff", card: "#ffffff", card2: melange(t.accent, "#ffffff", .965),
             line: melange(t.accent, "#ffffff", .8), text: melange(accent, "#000000", .82), muted: melange(accent, "#6a7480", .45),
             grille: melange(t.accent, "#ffffff", .9) };
  }

  // Thèmes personnels : [{id, nom, accent, second, fond}] (envoyés par le PC).
  let perso = [];
  function definirPerso(liste) { perso = Array.isArray(liste) ? liste.filter(p => p && p.id && hexOk(p.accent)) : []; }
  function catalogue() {
    const c = {};
    for (const n of ORDRE) c[n] = HISTORIQUES[n] ? { libelle: HISTORIQUES[n].libelle, accent: HISTORIQUES[n].accent }
                                                : { libelle: NOUVEAUX[n].libelle, accent: NOUVEAUX[n].accent };
    for (const p of perso) c["perso:" + p.id] = { libelle: p.nom || "Mon thème", accent: p.accent, perso: true };
    return c;
  }
  function existe(nom) { return !!(HISTORIQUES[nom] || NOUVEAUX[nom] || perso.some(p => "perso:" + p.id === nom)); }

  function palette(nom, mode, apercu) {
    let t;
    if (apercu) t = { libelle: "Aperçu", ...deriver(apercu.accent, apercu.second, apercu.fond) };
    else if (HISTORIQUES[nom]) {
      t = HISTORIQUES[nom];
      if (mode === "clair") return { ...t, ...CLAIR_HISTORIQUE[nom], accent: t.deep, soft: melange(t.deep, "#000000", .45),
        deep: melange(t.deep, "#ffffff", .25), gold: melange(t.gold, "#000000", .55), amber: melange(t.amber, "#000000", .38) };
      return t;
    } else if (NOUVEAUX[nom]) { const n = NOUVEAUX[nom]; t = { libelle: n.libelle, ...deriver(n.accent, n.second, n.fond) }; }
    else {
      const p = perso.find(x => "perso:" + x.id === nom);
      t = p ? { libelle: p.nom, ...deriver(p.accent, p.second, p.fond) } : HISTORIQUES.stark;
    }
    return mode === "clair" ? versionClaire(t) : t;
  }
  function appliquer(t, el) { const st = (el || document.documentElement).style; for (const k of CLES) st.setProperty("--" + k, t[k]); }

  // « Surprends-moi » : une teinte au hasard, une secondaire complémentaire, un fond assorti.
  function hasard() {
    const h = Math.floor(Math.random() * 360), dec = [150, 180, 210, 35, -35][Math.floor(Math.random() * 5)];
    return { accent: hsl(h, .9, .62), second: hsl((h + dec + 360) % 360, .9, .64), fond: hsl(h, .5, .035) };
  }
  // Lisibilité : l'accent et le texte doivent ressortir sur le fond.
  function lisibilite(p) {
    const t = deriver(p.accent, p.second, p.fond), c = contraste(t.accent, t.bg);
    return { ratio: Math.round(c * 10) / 10, ok: c >= 3, message: c >= 3 ? "" : "Couleur principale trop proche du fond : peu lisible." };
  }

  racine.JarvisPalette = { CLES, ORDRE, catalogue, existe, palette, appliquer, deriver, definirPerso, hasard, lisibilite,
                           contraste, melange, hexOk };
})(typeof window !== "undefined" ? window : globalThis);

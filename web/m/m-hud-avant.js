// HAPPY — téléphone : choisit l'interface HUD avant le premier affichage (Réglages › Apparence ; mémorisé sur ce téléphone).
// Pose aussi le clair ou le sombre et le mode de vie de la dernière fois, pour que l'écran de démarrage soit déjà de la bonne
// teinte et, la nuit, déjà tamisé. (Le reste de l'ambiance du mode est posé juste après par m.js et modes.js.)
(() => {
  const html = document.documentElement;
  let hud = true, epure = false, clair = false, fort = false, mode = null;
  try {
    hud = localStorage.getItem("happy.m.hud") !== "off"; epure = localStorage.getItem("happy.m.style") === "epure"; clair = (localStorage.getItem("happy_theme") || "").endsWith("|clair"); fort = localStorage.getItem("happy_contraste_tel") === "1";
    const e = JSON.parse(localStorage.getItem("happy_vie") || "null"); mode = e && (e.modes || []).find(m => m.id === e.actuel);
  } catch (e) {}
  if (hud) html.classList.add("hud"); if (hud && epure) html.classList.add("epure");       // Jarvis (par défaut) ou épuré : m-epure.css
  if (mode) {
    const voile = 1 - Math.min(100, Math.max(60, mode.reglages.luminosite)) / 100;
    html.dataset.vie = mode.id; html.toggleAttribute("data-calme", ["concentration", "silence", "nuit"].includes(mode.id)); html.dataset.police = mode.reglages.police === "mode" ? "mode" : "mienne";
    html.style.setProperty("--vie-voile", voile.toFixed(2)); html.toggleAttribute("data-voile", voile > 0);
    if (mode.id === "nuit") clair = false;
  }
  html.dataset.mode = clair ? "clair" : "sombre"; html.dataset.contraste = fort ? "fort" : "";
})();

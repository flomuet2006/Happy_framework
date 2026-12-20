// Écran d'ouverture : applique le style choisi (Réglages › Écran d'ouverture) avant le premier affichage.
(() => {
  const STYLES = ["reacteur", "hud", "visiere", "classique"];
  let style = "reacteur";
  try { style = localStorage.getItem("happy_ouverture") || style; } catch (e) {}
  if (!STYLES.includes(style)) style = "reacteur";
  document.getElementById("demarrage-happy").dataset.style = style;
  document.addEventListener("DOMContentLoaded", () => {
    const choix = document.getElementById("opt-ouverture");
    if (!choix) return;
    choix.value = style;
    const garder = () => { try { localStorage.setItem("happy_ouverture", choix.value); } catch (e) {} };
    choix.onchange = garder;
    document.getElementById("btn-ouverture").onclick = () => { garder(); location.reload(); };
  });
})();
// le style « réacteur » garde sa légende d'origine
{ const e = document.getElementById("demarrage-happy"); if (e.dataset.style === "reacteur") e.querySelector("small").textContent = "Réacteur en ligne"; }

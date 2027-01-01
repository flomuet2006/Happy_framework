// L'accès à la caméra (happy_camera.py). Windows bloque sans rien demander : HAPPY pose la question ici, le bouton ouvre la bonne
// page des Paramètres, et la question s'efface d'elle-même quand le PC voit que l'accès est donné.
// Sert à la page principale et à l'hologramme. `api` : la fonction api("gestes", { action, cle }) de la page.
let carte = null;

export function recevoirCamera(m, api) {
  if (!m || !m.demande) { carte?.remove(); carte = null; return; }
  if (!carte?.isConnected) {
    carte = document.createElement("div"); carte.id = "camera-acces"; carte.setAttribute("role", "dialog"); carte.setAttribute("aria-labelledby", "ca-titre");
    carte.innerHTML = `<b id="ca-titre">HAPPY a besoin de la caméra</b><p class="ca-raison"></p><p class="ca-suite" role="status"></p>
      <div><button type="button" class="oui">Autoriser la caméra</button><button type="button" class="non">Plus tard</button></div>`;
    document.body.appendChild(carte);
    const c = carte, regler = cle => api("gestes", { action: "regler", cle });
    c.querySelector(".oui").onclick = async () => {
      let r = null; try { r = await regler("camera_reglages"); } catch { /* PC injoignable */ }
      c.querySelector(".ca-suite").textContent = r?.acces?.ouverte ? "Active l'interrupteur dans la fenêtre de Windows : je reprends tout seul." : "Ouvre Paramètres Windows › Confidentialité et sécurité › Caméra.";
    };
    c.querySelector(".non").onclick = () => { recevoirCamera(null); regler("camera_plus_tard"); };
  }
  carte.querySelector(".ca-raison").textContent = m.message || "";
  carte.querySelector(".ca-suite").textContent = m.reglable ? "Dès que c'est activé, je reprends tout seul." : "";
  carte.querySelector(".oui").hidden = !m.reglable; carte.querySelector(".non").textContent = m.reglable ? "Plus tard" : "Fermer";
}

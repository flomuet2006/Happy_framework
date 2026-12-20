// Scan du visage (happy_visage.py) : écran par-dessus HAPPY pendant un VRAI scan de la webcam du PC.
// L'image affichée est celle que le PC analyse en ce moment (petite, en mémoire seulement, jamais enregistrée) ;
// le cadre suit le visage réellement détecté ; la consigne et la progression viennent du PC.
// Quand le scan de HAPPY est fini mais que la demande attend encore (Windows Hello, 2e vérification),
// l'écran le dit au lieu d'inventer une animation.
// Données : GET /api/visage (sondé ~7 fois par seconde tant que l'écran est ouvert).

// La coque passe son objet H ({ api, … }), Réglages et Bienvenue passent directement la fonction api :
// on accepte les deux (sinon l'appel échoue avant même d'ouvrir la caméra et l'écran reste figé).
const enApi = a => typeof a === "function" ? { api: a } : (a && typeof a.api === "function" ? { api: (...x) => a.api(...x) } : null);

let H = null, racine = null, sonde = 0, ouvert = false, attente = "", fermeture = 0;

function construire() {
  racine = document.createElement("div");
  racine.id = "cq-visage"; racine.hidden = true;
  racine.innerHTML = `
    <div class="cq-visage-boite">
      <h2 id="cq-visage-titre">Reconnaissance du visage</h2>
      <div class="cq-visage-rond">
      <svg class="cq-visage-anneau" viewBox="0 0 300 300" aria-hidden="true">${Array.from({ length: 72 }, (_, k) => {
        const a = k / 72 * Math.PI * 2 - Math.PI / 2, c = Math.cos(a), s = Math.sin(a);
        return `<line x1="${150 + c * 134}" y1="${150 + s * 134}" x2="${150 + c * 146}" y2="${150 + s * 146}"/>`; }).join("")}</svg>
      <div class="cq-visage-cadre">
        <img id="cq-visage-img" alt="" hidden>
        <div id="cq-visage-zone" hidden></div>
        <i class="c1"></i><i class="c2"></i><i class="c3"></i><i class="c4"></i>
        <p id="cq-visage-attente"></p>
      </div></div>
      <div class="cq-visage-barre"><b id="cq-visage-prog"></b></div>
      <p id="cq-visage-consigne">Préparation…</p>
      <button id="cq-visage-annuler" type="button">Annuler</button>
      <small>Les images restent sur ce PC : analysées puis oubliées, jamais enregistrées ni envoyées.</small>
    </div>`;
  document.body.appendChild(racine);
  racine.querySelector("#cq-visage-annuler").onclick = annuler;
}

// Annuler : le PC arrête le scan et rend la caméra ; l'écran se ferme même si le PC ne répond plus.
async function annuler() {
  const b = racine.querySelector("#cq-visage-annuler");
  b.disabled = true; b.textContent = "Annulation…";
  try { await H.api("visage", { action: "regler", cle: "annuler" }); } catch { /* PC injoignable */ }
  setTimeout(() => { if (ouvert && !racine.classList.contains("ok") && !racine.classList.contains("ko")) finScan(false, "Scan annulé."); }, 3000);
}

function rendre(e) {
  if (!ouvert || !e) return;
  const img = racine.querySelector("#cq-visage-img"), zone = racine.querySelector("#cq-visage-zone");
  if (e.en_cours && e.image) {
    img.src = e.image; img.hidden = false;
    racine.querySelector("#cq-visage-attente").textContent = "";
    if (e.cadre) {
      const [x, y, l, h] = e.cadre;
      Object.assign(zone.style, { left: x * 100 + "%", top: y * 100 + "%", width: l * 100 + "%", height: h * 100 + "%" });
      zone.hidden = false;
    } else zone.hidden = true;
  } else if (!e.en_cours) {
    img.hidden = true; zone.hidden = true;
    racine.querySelector("#cq-visage-attente").textContent = attente;
  }
  if (e.en_cours) {
    racine.querySelector("#cq-visage-consigne").textContent = e.consigne || "";
    racine.querySelector("#cq-visage-prog").style.width = Math.round((e.progres || 0) * 100) + "%";
    anneau(e.progres || 0);
  } else if (attente) racine.querySelector("#cq-visage-consigne").textContent = attente;
}

function anneau(p) {
  const n = Math.round(p * 72);
  racine.querySelectorAll(".cq-visage-anneau line").forEach((l, k) => l.classList.toggle("on", k < n));
}

async function sonder() {
  if (!ouvert || !H) return;
  try { rendre(await H.api("visage")); } catch { /* PC momentanément injoignable : on réessaie */ }
}

// titre : ce que l'on fait ; apres : texte à montrer si la demande continue après le scan (ex. Windows Hello)
export function ouvrirScan(api, { titre = "Reconnaissance du visage", apres = "" } = {}) {
  H = enApi(api) || H;
  if (!racine) construire();
  clearTimeout(fermeture);
  ouvert = true; attente = apres; racine.hidden = false; racine.classList.remove("ok", "ko");
  racine.querySelector("#cq-visage-titre").textContent = titre;
  racine.querySelector("#cq-visage-consigne").textContent = "Préparation…";
  const b = racine.querySelector("#cq-visage-annuler"); b.hidden = false; b.disabled = false; b.textContent = "Annuler";
  racine.querySelector("#cq-visage-prog").style.width = "0%"; anneau(0);
  racine.querySelector("#cq-visage-attente").textContent = "";
  clearInterval(sonde); sonde = setInterval(sonder, 150); sonder();
}

// fin du scan : la VRAIE réponse du PC, montrée 1,8 s
export function finScan(ok, message) {
  if (!racine) return;
  clearInterval(sonde);
  racine.querySelector("#cq-visage-annuler").hidden = true;
  racine.classList.toggle("ok", !!ok); racine.classList.toggle("ko", !ok);
  racine.querySelector("#cq-visage-img").hidden = true; racine.querySelector("#cq-visage-zone").hidden = true;
  racine.querySelector("#cq-visage-attente").textContent = ok ? "✓" : "✕";
  racine.querySelector("#cq-visage-consigne").textContent = message || (ok ? "Reconnu." : "Non reconnu.");
  racine.querySelector("#cq-visage-prog").style.width = "100%"; if (ok) anneau(1);
  fermeture = setTimeout(() => { ouvert = false; racine.hidden = true; }, ok ? 1800 : 10000);   // une erreur se lit
}

export const scanOuvert = () => ouvert;

// Configuration guidée (comme sur un téléphone) : lance l'apprentissage du visage du profil actif et attend la vraie fin.
export async function configurerVisage(source, profil = "") {
  const api = enApi(source)?.api;
  if (!api) return { ok: false, message: "Interface incomplète : recharge HAPPY (Ctrl+R)." };
  ouvrirScan(source, { titre: profil ? `Configurer le visage de ${profil}` : "Configurer mon visage" });
  let d = null;
  try { d = (await api("visage", { action: "regler", cle: "apprendre", valeur: profil }))?.demande; } catch { /* PC injoignable */ }
  if (!d) { finScan(false, "Le PC n'a pas répondu : réessaie dans un instant."); return { ok: false, message: "Le PC n'a pas répondu." }; }
  // On attend la réponse de CETTE demande. Tant que le PC avance (consigne, progression, image), on attend ;
  // s'il ne bouge plus pendant 45 s (ou au bout de 5 min), on arrête : rien ne reste bloqué à l'écran.
  const debut = Date.now(); let signe = "", bouge = Date.now();
  for (;;) {
    await new Promise(r => setTimeout(r, 250));
    let e = null;
    try { e = await api("visage"); } catch { /* on réessaie */ }
    if (e?.reponse?.demande === d) {
      if (!racine.classList.contains("ok") && !racine.classList.contains("ko")) finScan(e.reponse.ok, e.reponse.message);
      return e.reponse;
    }
    const s = e ? `${e.en_cours}|${e.consigne}|${e.progres}|${(e.image || "").length}` : "";
    if (s !== signe) { signe = s; bouge = Date.now(); }
    if (Date.now() - bouge > 45000 || Date.now() - debut > 300000) {
      try { await api("visage", { action: "regler", cle: "annuler" }); } catch { /* PC injoignable */ }
      const m = "Le PC ne répond plus pendant le scan. Ferme HAPPY puis rouvre-le, et vérifie que la webcam marche dans l'appli Caméra de Windows.";
      finScan(false, m); return { ok: false, message: m };
    }
  }
}

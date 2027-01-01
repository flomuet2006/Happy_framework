// HAPPY — téléphone : « Scanner ». L'appareil photo vise les deux carrés (sur l'écran du PC, sur la feuille, ou sur un autre téléphone) et le
// panneau de HAPPY apparaît par-dessus, avec ses boutons. Les images restent dans le téléphone : rien n'est envoyé ni gardé.
import { chercheurDeMarques } from "/holo-cherche.js";
import { creerTablette } from "/holo-tablette.js";
import { creerMontage } from "/holo-vfx.js";

const M = () => window.HAPPY_M;
let vue = null, veille = null, flux = null, chercheur = null, panneau = null, montage = null, tour = 0, carres = false, etatPc = null, parle = false;
const suivreConversation = e => panneau?.dire(e.detail);          // tu parles au téléphone, la réponse s'écrit sur le panneau
const video = Object.assign(document.createElement("video"), { muted: true, playsInline: true });
const garderAllume = async () => { try { if (vue && navigator.wakeLock) veille = await navigator.wakeLock.request("screen"); } catch { /* réglage du téléphone */ } };
const lireEtat = async () => { const r = await M().api("etat"); if (r.ok) etatPc = { ...r.pc, minuteurs: r.minuteurs }; };
/** Les boutons du panneau passent par les mêmes portes que les pages Musique, Maison et l'accueil du téléphone. */
const agir = async (quoi, v) => {
  if (quoi === "parler") { if (M().enConversation()) M().toucher(); else { parle = true; await M().converser(true); } return { ok: true, message: M().enConversation() ? "" : "Je n'ai pas pu ouvrir le micro." }; }
  const r = await M().api(...(quoi === "musique" ? ["telecommande", { action: v }] : quoi === "maison" ? ["f/maison", { action: "agir", ...v }] : ["f/minuteurs", v.id != null ? { action: "annuler", id: v.id } : { action: "lancer", minutes: v.minutes }]));
  if (quoi === "minuteur") setTimeout(lireEtat, 300); return r && { ok: r.ok, message: r.message || r.erreur || "" };
};
/** Les mêmes lectures que la tablette du PC : agenda, météo, mails. */
const AILLEURS = { media: "f/musique", domotique: "f/maison" };
const lire = async quoi => { const r = await M().api(AILLEURS[quoi] || "f/tablette?quoi=" + quoi.replace("holo/tablette", "mails")); return r.ok ? r : null; };
const aide = (titre, texte) => { const a = vue?.querySelector("#tablette-aide"); if (!a) return; a.querySelector("b").textContent = titre; a.querySelector("span").textContent = texte; a.classList.add("la"); };

function eteindre() { tour++; flux?.getTracks().forEach(t => t.stop()); flux = video.srcObject = null; chercheur?.fermer(); chercheur = null; }
async function allumer() {
  eteindre(); const moi = tour;
  if (!navigator.mediaDevices?.getUserMedia) return aide("L'appareil photo est bloqué", "Le téléphone ne l'autorise que sur l'adresse sécurisée de HAPPY, celle qui commence par https. Elle est dans HAPPY sur le PC, Réglages, Téléphone.");
  let neuf;
  try { neuf = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 30 } } }); }
  catch (e) { if (moi === tour) aide("L'appareil photo ne s'ouvre pas", e?.name === "NotAllowedError" ? "Autorise l'appareil photo pour HAPPY dans les réglages du téléphone, puis rouvre « Scanner »." : "Une autre appli s'en sert peut-être. Ferme-la, puis rouvre « Scanner »."); return; }
  if (moi !== tour || !vue) return neuf.getTracks().forEach(t => t.stop());
  flux = video.srcObject = neuf; try { await video.play(); } catch { /* la première image lancera la lecture */ }
  if (moi !== tour) return;
  chercheur = chercheurDeMarques(960); if (!chercheur) return aide("Navigateur trop ancien", "Mets ton téléphone à jour pour voir le panneau.");
  suivre(moi);
}
/** Chaque image est montrée avec les carrés trouvés DEDANS : le panneau ne traîne pas derrière. */
async function suivre(moi) {
  const toile = vue.querySelector("canvas"), g = toile.getContext("2d"); let avant = -1;
  while (moi === tour && vue) {
    await new Promise(requestAnimationFrame);
    if (moi !== tour || video.readyState < 2 || video.currentTime === avant) continue;
    avant = video.currentTime;
    let image = null;
    try {
      const [i, r] = await Promise.all([createImageBitmap(video), chercheur.chercher(video)]); image = i; if (moi !== tour) return;
      if (toile.width !== image.width || toile.height !== image.height) { toile.width = image.width; toile.height = image.height; }
      g.drawImage(image, 0, 0); panneau.image(r?.marques || [], performance.now(), image.width, image.height);
      montage ??= creerMontage(208); const pret = !!panneau.support && montage.image(image, image.width, image.height, panneau.support, null); panneau.verre(pret); if (pret) g.drawImage(montage.fond, 0, 0, image.width, image.height);      // les carrés sont effacés de l'image
    } catch { /* une image perdue : la suivante arrive */ } finally { image?.close(); }
  }
}
const visible = () => { if (document.hidden) eteindre(); else { allumer(); garderAllume(); } };      // en veille ou dans une autre appli, l'appareil photo est rendu

const demanderCarres = async actif => { const r = await M().api("f/tablette", { action: "carres", actif }); if (r.ok) carres = actif; return r; };
export function fermerScanner() {
  if (!vue) return;
  eteindre(); panneau.fermer(); clearInterval(vue.etat); vue.remove(); vue = null; dispatchEvent(new Event("happy:tablette")); document.removeEventListener("visibilitychange", visible);
  removeEventListener("happy:conversation", suivreConversation); if (parle) M().converser(false); parle = false;
  if (carres) demanderCarres(false);
  veille?.release?.().catch(() => { }); veille = null;
}
export async function ouvrirScanner() {
  if (vue) return;
  if (!document.querySelector("#css-tablette")) await new Promise(ok => { const c = Object.assign(document.createElement("link"), { id: "css-tablette", rel: "stylesheet", href: "/holo-tablette.css", onload: ok, onerror: ok }); document.head.append(c); });
  if (vue) return;
  vue = document.createElement("div"); vue.id = "vue-scanner"; vue.setAttribute("role", "dialog"); vue.setAttribute("aria-label", "Scanner");
  vue.innerHTML = `<canvas aria-hidden="true"></canvas><section id="tablette" aria-label="Tablette" hidden><i class="tb-lueur"></i><div class="tb-verre"><div class="tb-corps"></div><p class="tb-dit"></p><nav></nav></div></section>
    <div id="tablette-aide" class="la"><b></b><span></span><button type="button" data-carres>Afficher les carrés sur mon PC</button></div><button type="button" class="sc-fin" aria-label="Fermer">✕</button>`;
  document.body.append(vue); dispatchEvent(new Event("happy:tablette"));
  aide("Vise les deux carrés noirs", "Sur l'écran de ton PC, sur la feuille imprimée, ou sur un autre téléphone à la page « Tablette ».");
  vue.querySelector(".sc-fin").onclick = fermerScanner;
  vue.querySelector("[data-carres]").onclick = async e => { const b = e.currentTarget; b.disabled = true; const r = await demanderCarres(true); b.disabled = false; if (!r.ok) M().alerte(r.message || r.erreur || "PC injoignable."); };
  panneau = creerTablette({ api: lire, agir, stats: () => etatPc, etat: () => { }, miroir: false, image: u => M().image(u), pages: ["accueil", "parler", "agenda", "mails", "systeme", "musique", "maison", "minuteurs"] });
  lireEtat(); vue.etat = setInterval(() => { if (!document.hidden) lireEtat(); }, 3000);
  addEventListener("happy:conversation", suivreConversation); panneau.ouvrir("accueil"); document.addEventListener("visibilitychange", visible); garderAllume(); await allumer();
}

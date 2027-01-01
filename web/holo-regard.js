// H.A.P.P.Y. — Hologramme : le lien entre la webcam de la page et holo-voir.js. Une image à la fois, à son rythme ; l'affichage n'attend jamais.
const COTE = 640;
/** @param {{ genre: "visage" | "objets", modele: string, video: () => HTMLVideoElement | null, surVue: (r: object, t: number) => void, repos?: number }} o */
export function creerRegard({ genre, modele, video, surVue, repos = 30 }) {
  let w = null, actif = false, sonnerie = 0;
  const V = { pret: false, calcul: 0 };
  const attendre = ms => new Promise(ok => { sonnerie = setTimeout(ok, ms); });
  const demander = (message, transferts = [], delai = 6000) => new Promise((ok, non) => { const m = setTimeout(() => non(new Error("pas de réponse")), delai); w.onmessage = e => { clearTimeout(m); ok(e.data); }; w.onerror = e => { clearTimeout(m); non(new Error(e.message || "worker")); }; w.postMessage(message, transferts); });
  async function tourner() {
    while (actif) {
      const v = video(); if (document.hidden || !v || v.readyState < 2) { await attendre(200); continue; }
      try {
        const k = Math.min(1, COTE / Math.max(v.videoWidth, v.videoHeight)), image = await createImageBitmap(v, { resizeWidth: Math.round(v.videoWidth * k), resizeHeight: Math.round(v.videoHeight * k), resizeQuality: "medium" }), t = performance.now();
        const r = await demander({ image, t }, [image]); if (!actif) return; V.calcul = V.calcul ? V.calcul * .9 + r.calcul * .1 : r.calcul; surVue(r, t);
      } catch { await attendre(300); }
      await attendre(Math.max(repos, V.calcul * .5));
    }
  }
  /** Rend "" quand tout est prêt, sinon la raison. */
  V.ouvrir = async () => {
    if (actif) return ""; if (typeof OffscreenCanvas === "undefined") return "navigateur trop ancien"; actif = true;
    try { w = new Worker(new URL("holo-voir.js", import.meta.url), { type: "module" }); const r = await demander({ genre, modele: new URL(modele, location.href).href, wasm: new URL("vendor/mediapipe/wasm", location.href).href }, [], 90_000); if (!r.pret) throw new Error(r.erreur); }
    catch (e) { if (actif) V.fermer(); return String(e && e.message || e).slice(0, 80); }
    if (!actif) return "fermé"; V.pret = true; tourner(); return "";
  };
  V.fermer = () => { actif = V.pret = false; clearTimeout(sonnerie); w?.terminate(); w = null; };
  return V;
}

// H.A.P.P.Y. — Hologramme : la recherche des mains, à part de l'affichage (« worker »).
// MediaPipe prend 10 à 30 ms par image : faite dans la page, cette recherche retenait le dessin de l'hologramme et le mouvement saccadait.
// Reçoit { modele, wasm } une fois, puis { image, t } ; répond { pret } ou { erreur }, puis { mains, image, calcul, lumiere, gain }.
import { FilesetResolver, HandLandmarker } from "./vendor/mediapipe/vision_bundle.mjs";
import { Lumiere } from "./holo-lumiere.js";
import { mainsDepuisResultat } from "./holo-resultat.js";

// Un worker « module » n'a pas importScripts : MediaPipe se rabat sur self.import, qui doit charger son script comme un script ordinaire.
self.import = async url => { (0, eval)(await (await fetch(url)).text()); };
let reco = null;
const LUMIERE = new Lumiere();

self.onmessage = async ({ data }) => {
  if (data.modele) {
    try {
      const fichiers = await FilesetResolver.forVisionTasks(data.wasm);
      const options = d => ({ baseOptions: { modelAssetPath: data.modele, delegate: d }, runningMode: "VIDEO", numHands: 2,
        minHandDetectionConfidence: 0.6, minHandPresenceConfidence: 0.5, minTrackingConfidence: 0.5 });
      let gpu = true;
      try { reco = await HandLandmarker.createFromOptions(fichiers, options("GPU")); }
      catch (e) { gpu = false; reco = await HandLandmarker.createFromOptions(fichiers, options("CPU")); }
      self.postMessage({ pret: true, gpu });
    } catch (e) { self.postMessage({ erreur: String(e && e.message || e).slice(0, 80) }); }
    return;
  }
  const debut = performance.now();
  let mains = null;
  try { mains = mainsDepuisResultat(reco.detectForVideo(LUMIERE.preparer(data.image, data.t), data.t)); LUMIERE.retour(mains); } catch (e) { /* image illisible : la suivante */ }
  self.postMessage({ mains, image: data.image, calcul: performance.now() - debut, lumiere: LUMIERE.moyenne, gain: LUMIERE.gain }, [data.image]);
};

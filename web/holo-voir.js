// H.A.P.P.Y. — Hologramme : ce que la webcam montre, cherché à part de l'affichage (« worker ») : ton visage (le casque) ou les objets (l'analyse).
// Reçoit { genre, modele, wasm } une fois, puis { image, t } ; répond { pret } ou { erreur }, puis { visage } ou { objets }, et { calcul }. Rien n'est enregistré ni envoyé.
import { FilesetResolver, FaceLandmarker, ObjectDetector } from "./vendor/mediapipe/vision_bundle.mjs";

self.import = async url => { (0, eval)(await (await fetch(url)).text()); };      // voir holo-mains.js
let reco = null, genre = "";
const GENRES = {
  visage: (f, base) => FaceLandmarker.createFromOptions(f, { baseOptions: base, runningMode: "VIDEO", numFaces: 1, outputFacialTransformationMatrixes: true }),
  objets: (f, base) => ObjectDetector.createFromOptions(f, { baseOptions: base, runningMode: "VIDEO", maxResults: 6, scoreThreshold: .3 }),
};
self.onmessage = async ({ data }) => {
  if (data.modele) {
    try {
      const f = await FilesetResolver.forVisionTasks(data.wasm), base = delegate => ({ modelAssetPath: data.modele, delegate }); genre = data.genre; let gpu = true;
      try { reco = await GENRES[genre](f, base("GPU")); } catch { gpu = false; reco = await GENRES[genre](f, base("CPU")); }
      self.postMessage({ pret: true, gpu });
    } catch (e) { self.postMessage({ erreur: String(e && e.message || e).slice(0, 80) }); }
    return;
  }
  const debut = performance.now(), { image, t } = data, { width: l, height: h } = image; let r = {};
  try {
    const v = reco.detectForVideo(image, t);
    if (genre === "visage") r = { visage: v.faceLandmarks?.[0] ? { points: v.faceLandmarks[0].map(p => [p.x, p.y, p.z]), matrice: v.facialTransformationMatrixes?.[0] ? [...v.facialTransformationMatrixes[0].data] : null } : null };
    else r = { objets: (v.detections || []).filter(d => d.boundingBox && d.categories[0]).map(d => ({ nom: d.categories[0].categoryName, score: d.categories[0].score, x: d.boundingBox.originX / l, y: d.boundingBox.originY / h, l: d.boundingBox.width / l, h: d.boundingBox.height / h })) };
  } catch { /* image illisible : la suivante */ }
  image.close(); self.postMessage({ ...r, calcul: performance.now() - debut });
};

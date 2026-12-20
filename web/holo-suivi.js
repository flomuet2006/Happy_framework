// H.A.P.P.Y. — Hologramme : suivi des mains DANS LA PAGE (webcam lue par la page, MediaPipe sur la carte graphique).
// L'image affichée et la position des mains viennent de la même image vidéo : aucun décalage entre les deux.
// Si la page ne peut pas ouvrir la webcam (autorisation refusée, webcam occupée, navigateur trop ancien),
// demarrerSuivi() répond { ok: false } et l'hologramme garde le suivi fait par le PC (Python), comme avant.
import { FilesetResolver, HandLandmarker } from "./vendor/mediapipe/vision_bundle.mjs";

const attendre = ms => new Promise(r => setTimeout(r, ms));

// Résultat MediaPipe -> mêmes données que celles envoyées par le PC : { cote, points: [[x, y, z]×21], monde: [[x, y, z]×21] }
// (points : 0..1 de l'image NON miroir ; monde : mètres, origine au centre de la main).
export function mainsDepuisResultat(res) {
  return (res.landmarks || []).map((pts, i) => ({
    cote: (res.handedness && res.handedness[i] && res.handedness[i][0] && res.handedness[i][0].categoryName) || "",
    points: pts.map(p => [p.x, p.y, p.z]),
    monde: res.worldLandmarks && res.worldLandmarks[i] ? res.worldLandmarks[i].map(p => [p.x, p.y, p.z]) : null,
  }));
}

async function ouvrirWebcam() {
  // la webcam a pu être libérée par le PC il y a un instant : deux nouvelles tentatives si elle est encore occupée
  let derniere;
  for (let essai = 0; essai < 3; essai++) {
    try {
      return await navigator.mediaDevices.getUserMedia({ audio: false,
        video: { width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 60, min: 15 }, facingMode: "user" } });
    } catch (e) {
      derniere = e;
      if (e && (e.name === "NotAllowedError" || e.name === "SecurityError")) break;       // refus : inutile d'insister
      await attendre(900);
    }
  }
  throw derniere || new Error("webcam indisponible");
}

/**
 * Démarre la webcam et le suivi des mains dans la page.
 * @param {{ modele: string, surMains: (mains: object[], info: object) => void }} o
 * @returns {Promise<{ ok: boolean, raison?: string, video?: HTMLVideoElement, flux?: MediaStream, stats?: object, arreter?: () => void, gpu?: boolean }>}
 */
export async function demarrerSuivi({ modele, surMains }) {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return { ok: false, raison: "webcam inaccessible depuis cette fenêtre" };
  let flux;
  try { flux = await ouvrirWebcam(); }
  catch (e) { return { ok: false, raison: e && e.name === "NotAllowedError" ? "accès à la caméra refusé" : "webcam occupée ou absente" }; }
  const video = document.createElement("video");
  video.muted = true; video.playsInline = true; video.srcObject = flux;
  try { await video.play(); } catch (e) { flux.getTracks().forEach(t => t.stop()); return { ok: false, raison: "vidéo illisible" }; }

  let reco = null, gpu = true;
  try {
    const fichiers = await FilesetResolver.forVisionTasks(new URL("vendor/mediapipe/wasm", location.href).href.replace(/\/$/, ""));
    const options = d => ({ baseOptions: { modelAssetPath: modele, delegate: d }, runningMode: "VIDEO", numHands: 2,
      minHandDetectionConfidence: 0.6, minHandPresenceConfidence: 0.5, minTrackingConfidence: 0.5 });
    try { reco = await HandLandmarker.createFromOptions(fichiers, options("GPU")); }
    catch (e) { gpu = false; reco = await HandLandmarker.createFromOptions(fichiers, options("CPU")); }
  } catch (e) {
    flux.getTracks().forEach(t => t.stop());
    return { ok: false, raison: "suivi des mains impossible dans la page (" + String(e && e.message || e).slice(0, 60) + ")" };
  }

  const stats = { fps: 0, calcul_ms: 0, images: 0, t0: performance.now(), largeur: video.videoWidth, hauteur: video.videoHeight };
  let actif = true, dernierTemps = -1;
  const rvfc = "requestVideoFrameCallback" in HTMLVideoElement.prototype;
  const suivante = () => { if (!actif) return; if (rvfc) video.requestVideoFrameCallback(image); else requestAnimationFrame(() => image(performance.now())); };
  function image(maintenant) {
    if (!actif) return;
    if (video.readyState >= 2 && video.currentTime !== dernierTemps) {
      dernierTemps = video.currentTime;
      const t = performance.now();
      let res = null;
      try { res = reco.detectForVideo(video, t); } catch (e) { res = null; }
      const calcul = performance.now() - t;
      stats.calcul_ms = stats.calcul_ms ? stats.calcul_ms * 0.9 + calcul * 0.1 : calcul;
      stats.images++;
      if (t - stats.t0 >= 1000) { stats.fps = Math.round(stats.images * 1000 / (t - stats.t0)); stats.images = 0; stats.t0 = t; }
      stats.largeur = video.videoWidth; stats.hauteur = video.videoHeight;
      if (res) surMains(mainsDepuisResultat(res), { t, video });
    }
    suivante();
  }
  suivante();
  return {
    ok: true, video, flux, stats, gpu,
    arreter() { actif = false; try { reco.close(); } catch (e) { } flux.getTracks().forEach(t => t.stop()); video.srcObject = null; },
  };
}

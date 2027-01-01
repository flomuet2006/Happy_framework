// H.A.P.P.Y. — Hologramme : suivi des mains DANS LA PAGE (webcam lue par la page, MediaPipe sur la carte graphique, dans un worker).
// En mode Réalité, l'image affichée et la position des mains viennent de la même image vidéo : aucun décalage entre les deux.
// Si la page ne peut pas ouvrir la webcam (autorisation refusée, webcam occupée, navigateur trop ancien),
// demarrerSuivi() répond { ok: false } et l'hologramme garde le suivi fait par le PC (Python), comme avant.
import { chercheurDeMarques } from "./holo-cherche.js";
import { Lumiere } from "./holo-lumiere.js";
import { mainsDepuisResultat } from "./holo-resultat.js";

const attendre = ms => new Promise(r => setTimeout(r, ms));
const LARGEUR_RECHERCHE = 640;            // MediaPipe travaille sur des vignettes de 224 pixels : inutile de lui envoyer toute l'image

const HD = { width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 60, min: 15 } };
const LEGER = { width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 60 } };      // pour les webcams qui ne suivent pas en HD

async function ouvrirWebcam(taille = HD) {
  // la webcam a pu être libérée par le PC il y a un instant : deux nouvelles tentatives si elle est encore occupée
  let derniere;
  for (let essai = 0; essai < 3; essai++) {
    try {
      return await navigator.mediaDevices.getUserMedia({ audio: false, video: { ...taille, facingMode: "user" } });
    } catch (e) {
      derniere = e;
      if (e && (e.name === "NotAllowedError" || e.name === "SecurityError")) break;       // refus : inutile d'insister
      await attendre(900);
    }
  }
  throw derniere || new Error("webcam indisponible");
}

const WASM = new URL("vendor/mediapipe/wasm", location.href).href;

/** La recherche des mains dans un worker : l'affichage garde sa fluidité pendant les calculs. */
async function dansUnWorker(modele) {
  if (typeof OffscreenCanvas === "undefined") throw new Error("OffscreenCanvas absent");
  const w = new Worker(new URL("holo-mains.js", import.meta.url), { type: "module" });
  const reponse = delai => new Promise((ok, non) => {
    const m = setTimeout(() => non(new Error("pas de réponse")), delai);
    w.onmessage = e => { clearTimeout(m); ok(e.data); }; w.onerror = e => { clearTimeout(m); non(new Error(e.message || "worker")); };
  });
  let r;
  try { const attente = reponse(30_000); w.postMessage({ modele: new URL(modele, location.href).href, wasm: WASM }); r = await attente; }
  catch (e) { w.terminate(); throw e; }
  if (!r.pret) { w.terminate(); throw new Error(r.erreur); }
  return {
    gpu: r.gpu, fermer: () => w.terminate(),
    async chercher(video, pleine) {
      const l = video.videoWidth, reduire = !pleine && l > LARGEUR_RECHERCHE;
      const image = await createImageBitmap(video, reduire ? { resizeWidth: LARGEUR_RECHERCHE, resizeHeight: Math.round(video.videoHeight * LARGEUR_RECHERCHE / l), resizeQuality: "low" } : {});
      const attente = reponse(4000); w.postMessage({ image, t: performance.now() }, [image]);
      return attente;
    },
  };
}

async function dansLaPage(modele) {
  const { FilesetResolver, HandLandmarker } = await import("./vendor/mediapipe/vision_bundle.mjs");
  const fichiers = await FilesetResolver.forVisionTasks(WASM);
  const options = d => ({ baseOptions: { modelAssetPath: modele, delegate: d }, runningMode: "VIDEO", numHands: 2,
    minHandDetectionConfidence: 0.6, minHandPresenceConfidence: 0.5, minTrackingConfidence: 0.5 });
  let reco, gpu = true;
  try { reco = await HandLandmarker.createFromOptions(fichiers, options("GPU")); }
  catch (e) { gpu = false; reco = await HandLandmarker.createFromOptions(fichiers, options("CPU")); }
  let lumiere = null; try { lumiere = new Lumiere(); } catch (e) { /* OffscreenCanvas absent : l'image est prise telle quelle */ }
  return {
    gpu, fermer() { try { reco.close(); } catch (e) { } },
    async chercher(video) { 
      const t = performance.now(), mains = mainsDepuisResultat(reco.detectForVideo(lumiere ? lumiere.preparer(video, t) : video, t));
      lumiere?.retour(mains); return { mains, calcul: performance.now() - t, lumiere: lumiere?.moyenne, gain: lumiere?.gain };
    },
  };
}

/**
 * Démarre la webcam et le suivi des mains dans la page.
 * `pleine()` vrai (mode Réalité) : surMains reçoit aussi l'image entière où les mains ont été cherchées.
 * `marques()` vrai (tablette) : chaque image arrive à surImage avec les marqueurs trouvés DEDANS, sans attendre les mains, cherchées à côté.
 * `mainsUtiles()` faux (tablette pas encore en vue) : les mains ne sont pas cherchées, tout le temps va aux marqueurs.
 * `surFlux` est appelé quand la webcam a été rouverte (elle ne suivait pas en HD) : le flux vidéo a changé.
 * @param {{ modele: string, surMains: (mains: object[], info: object) => void, pleine?: () => boolean, surFlux?: () => void, marques?: () => boolean, surImage?: (image: ImageBitmap, marques: object[], t: number) => void, mainsUtiles?: () => boolean }} o
 * @returns {Promise<{ ok: boolean, raison?: string, video?: HTMLVideoElement, flux?: MediaStream, stats?: object, arreter?: () => void, gpu?: boolean }>}
 */
export async function demarrerSuivi({ modele, surMains, pleine, surFlux, marques, surImage, mainsUtiles }) {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return { ok: false, raison: "webcam inaccessible depuis cette fenêtre" };
  let flux;
  try { flux = await ouvrirWebcam(); }
  catch (e) { return { ok: false, raison: e && e.name === "NotAllowedError" ? "accès à la caméra refusé" : "webcam occupée ou absente" }; }
  const video = document.createElement("video");
  video.muted = true; video.playsInline = true; video.srcObject = flux;
  try { await video.play(); } catch (e) { flux.getTracks().forEach(t => t.stop()); return { ok: false, raison: "vidéo illisible" }; }

  let reco;
  try { reco = await dansUnWorker(modele); }
  catch (e) {                                                   // navigateur trop ancien : dans la page, comme avant
    console.warn("Suivi des mains dans la page même :", e);
    try { reco = await dansLaPage(modele); }
    catch (e) {
      flux.getTracks().forEach(t => t.stop());
      return { ok: false, raison: "suivi des mains impossible dans la page (" + String(e && e.message || e).slice(0, 60) + ")" };
    }
  }

  const stats = { fps: 0, webcam: 0, lumiere: 255, gain: 1, perdue: false, calcul_ms: 0, marques_ms: 0, images: 0, t0: performance.now(), largeur: video.videoWidth, hauteur: video.videoHeight };
  let actif = true, dernierTemps = -1, occupe = false, occupeMains = false, finMains = 0, chercheur;
  const rvfc = "requestVideoFrameCallback" in HTMLVideoElement.prototype;
  const suivante = () => { if (!actif) return; if (rvfc) video.requestVideoFrameCallback(image); else requestAnimationFrame(image); };
  // ce que la webcam envoie vraiment, images sautées comprises : une webcam lente n'est pas un calcul lent
  const debit = { t: 0, n: 0, lentes: 0, rouverte: false };
  function compter(infos) {
    if (!infos || infos.presentedFrames == null) return;
    const t = performance.now(), dt = t - debit.t;
    if (!debit.t || infos.presentedFrames < debit.n) { debit.t = t; debit.n = infos.presentedFrames; return; }
    if (dt < 1000) return;
    stats.webcam = Math.round((infos.presentedFrames - debit.n) * 1000 / dt); debit.t = t; debit.n = infos.presentedFrames;
    debit.lentes = !document.hidden && stats.webcam < 18 ? debit.lentes + 1 : 0;
    if (debit.lentes >= 4 && !debit.rouverte && video.videoWidth > 700 && (!(pleine && pleine()) || marques?.())) alleger();      // en Réalité la netteté compte ; pour la tablette, la fluidité
  }
  /** La webcam ne suit pas en HD : rouverte en 640×480. Les mains sont cherchées sur 640 pixels de large, la précision reste la même. */
  async function alleger() {
    debit.rouverte = true; suivi.flux.getTracks().forEach(t => t.stop());
    let neuf = null;
    for (const taille of [LEGER, HD]) { try { neuf = await ouvrirWebcam(taille); break; } catch (e) { /* l'autre taille */ } }
    if (!neuf) { stats.perdue = true; return; }
    if (!actif) { neuf.getTracks().forEach(t => t.stop()); return; }
    suivi.flux = video.srcObject = neuf; debit.t = 0;
    try { await video.play(); } catch (e) { stats.perdue = true; return; }
    surFlux?.();
  }
  function noterMains(r) {
    stats.calcul_ms = stats.calcul_ms ? stats.calcul_ms * 0.9 + r.calcul * 0.1 : r.calcul;
    if (r.gain) { stats.lumiere = r.lumiere; stats.gain = r.gain; }
  }
  function noterImage(t) {
    stats.images++;
    if (t - stats.t0 >= 1000) { stats.fps = Math.round(stats.images * 1000 / (t - stats.t0)); stats.images = 0; stats.t0 = t; }
    stats.largeur = video.videoWidth; stats.hauteur = video.videoHeight;
  }
  /** Tablette : l'image et ses marqueurs partent ensemble à l'écran ; les mains, bien plus longues à trouver, suivent quand elles peuvent. */
  async function imageMarquee() {
    dernierTemps = video.currentTime; occupe = true;
    // au plus la moitié du temps ; et sur un PC qui peine, une recherche de mains toutes les 400 ms suffit à lire un index gardé sur un bouton
    const repos = stats.fps && stats.fps < 20 && stats.fps < stats.webcam * 0.8 ? 400 : Math.min(stats.calcul_ms, 80);
    if (!occupeMains && performance.now() - finMains > repos && (!mainsUtiles || mainsUtiles())) {
      occupeMains = true;
      reco.chercher(video, false).then(r => { r.image?.close?.(); if (!actif) return; noterMains(r); if (r.mains) surMains(r.mains, { t: performance.now(), image: null }); }).catch(() => { }).finally(() => { occupeMains = false; finMains = performance.now(); });
    }
    let entiere = null;
    try {
      const [e, r] = await Promise.all([createImageBitmap(video), chercheur.chercher(video)]); entiere = e;
      if (!actif) return;
      if (r) stats.marques_ms = stats.marques_ms ? stats.marques_ms * 0.9 + r.calcul * 0.1 : r.calcul;
      const t = performance.now(); noterImage(t); surImage(entiere, r?.marques || [], t);
    } catch (e) { /* une image perdue : la suivante arrive */ } finally { entiere?.close(); occupe = false; }
  }
  async function image(_, infos) {
    if (!actif) return;
    suivante(); compter(infos);
    if (occupe || video.readyState < 2 || video.currentTime === dernierTemps) return;      // en retard : on saute des images, on ne les empile pas
    if (marques?.() && (chercheur ??= chercheurDeMarques(LARGEUR_RECHERCHE))) return imageMarquee();
    if (occupeMains) return;
    dernierTemps = video.currentTime; occupe = true;
    try {
      const r = await reco.chercher(video, !!(pleine && pleine()));
      if (!actif) { r.image?.close?.(); return; }
      const t = performance.now();
      noterMains(r); noterImage(t);
      if (r.mains) surMains(r.mains, { t, image: r.image || video });
      r.image?.close?.();
    } catch (e) { /* une image perdue : la suivante arrive */ } finally { occupe = false; }
  }
  const suivi = {
    ok: true, video, flux, stats, gpu: reco.gpu,
    arreter() { actif = false; reco.fermer(); chercheur?.fermer(); suivi.flux.getTracks().forEach(t => t.stop()); video.srcObject = null; },
  };
  suivante();
  return suivi;
}

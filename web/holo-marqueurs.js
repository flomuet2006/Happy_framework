// H.A.P.P.Y. — Hologramme : la recherche des marqueurs de la tablette, à part de l'affichage (« worker »), comme celle des mains.
// Reçoit { image, t } (640 pixels de large suffisent), répond { marques, calcul }.
import { Pisteur } from "./holo-marques.js";

let toile = null, g = null; const pisteur = new Pisteur();
self.onmessage = ({ data: { image } }) => {
  const debut = performance.now(); let marques = [];
  try {
    const l = image.width, h = image.height;
    if (!toile || toile.width !== l || toile.height !== h) { toile = new OffscreenCanvas(l, h); g = toile.getContext("2d", { willReadFrequently: true }); }
    g.drawImage(image, 0, 0); marques = pisteur.lire(g.getImageData(0, 0, l, h));
  } catch (e) { /* image illisible : la suivante */ }
  image.close(); self.postMessage({ marques, calcul: performance.now() - debut });
};

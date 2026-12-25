// H.A.P.P.Y. — Hologramme : l'image donnée à la recherche des mains est éclaircie quand il fait sombre.
// Dans une pièce peu éclairée, une webcam donne une image noire et pleine de grain : MediaPipe n'y voit plus la main.
// Éclaircir seul empire les choses (le grain grossit aussi) ; un léger flou avant d'éclaircir efface le grain et garde la main.
// Seule la copie qui sert à chercher les mains est changée : l'image affichée en mode Réalité reste celle de la webcam.
const LARGEUR = 640, VL = 48, VH = 27;            // vignette où la lumière est mesurée
const MESURE_MS = 250, VISEE = 112, GAIN_MAX = 6;
const borne = g => Math.max(1, Math.min(GAIN_MAX, g));

/** Le flou qui efface le grain : plus il faut éclaircir, plus il y en a. */
export const flouPour = gain => gain < 1.25 ? 0 : gain < 2.6 ? 1 : gain < 3.6 ? 2 : 3;

/**
 * Les éclaircissements à essayer tant qu'aucune main n'est vue. On ne sait pas encore si la main est sombre comme la pièce,
 * ou seule éclairée par l'écran devant un fond noir : chaque réglage a son tour.
 * @param {number[]} lum luminosités de la vignette, de 0 à 255
 */
export function gainsPour(lum) {
  const tri = [...lum].sort((a, b) => a - b), moyenne = Math.max(lum.reduce((a, b) => a + b, 0) / lum.length, 1);
  if (moyenne >= 95) return [1];
  const fort = borne(VISEE / moyenne), doux = borne(Math.min(fort, 235 / Math.max(tri[Math.floor(tri.length * 0.95)], 1)));
  const gains = [doux]; for (const g of [fort, 1]) if (gains.every(x => Math.max(x, g) / Math.min(x, g) > 1.35)) gains.push(g);
  return gains;
}

export class Lumiere {
  constructor() {
    const toile = (l, h, options) => new OffscreenCanvas(l, h).getContext("2d", options);
    Object.assign(this, { gain: 1, gains: [1], tour: 0, moyenne: 255, lum: null, points: null, t: -1e9 });
    this.petite = toile(VL, VH, { willReadFrequently: true }); this.petite.imageSmoothingQuality = "medium";
    this.grande = toile(LARGEUR, 360); this.possible = typeof this.grande.filter === "string";
  }
  mesurer(image, t) {
    this.t = t; this.petite.drawImage(image, 0, 0, VL, VH);
    const p = this.petite.getImageData(0, 0, VL, VH).data, lum = this.lum = new Array(VL * VH);
    for (let i = 0; i < lum.length; i++) lum[i] = 0.299 * p[4 * i] + 0.587 * p[4 * i + 1] + 0.114 * p[4 * i + 2];
    this.moyenne = lum.reduce((a, b) => a + b, 0) / lum.length;
    if (!this.points) { this.gains = gainsPour(lum); return; }
    // une main est suivie : c'est elle qui doit être bien éclairée, pas le reste de l'image
    let s = 0, n = 0;
    for (const [x, y] of this.points) if (x >= 0 && x < 1 && y >= 0 && y < 1) { s += lum[Math.floor(y * VH) * VL + Math.floor(x * VL)]; n++; }
    if (n) { const l = s / n; this.gain += ((l >= 90 ? 1 : borne(VISEE / Math.max(l, 1))) - this.gain) * 0.3; }
  }
  /** L'image où chercher les mains : la même s'il fait assez clair, sinon une copie éclaircie. */
  preparer(image, t) {
    if (!this.possible) return image;
    if (t - this.t >= MESURE_MS) this.mesurer(image, t);
    if (!this.points) this.gain = this.gains[(this.tour++ >> 1) % this.gains.length];
    if (this.gain < 1.1) return image;
    const l = image.videoWidth || image.width, h = image.videoHeight || image.height, g = this.grande, H = Math.round(LARGEUR * h / l);
    if (g.canvas.height !== H) g.canvas.height = H;
    const flou = flouPour(this.gain);
    g.filter = `${flou ? `blur(${flou}px) ` : ""}brightness(${this.gain.toFixed(2)})`; g.drawImage(image, 0, 0, LARGEUR, H); g.filter = "none";
    return g.canvas;
  }
  /** Ce qui a été trouvé dans l'image préparée : le bon réglage est gardé tant que la main est là. */
  retour(mains) { this.points = mains && mains.length ? mains.flatMap(m => m.points) : null; }
}

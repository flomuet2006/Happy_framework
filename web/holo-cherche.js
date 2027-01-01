// H.A.P.P.Y. — La recherche des marqueurs de la tablette dans une vidéo, dans son propre worker : 5 ms environ, sans carte graphique.
// Commun à la webcam du PC (holo-suivi.js) et à l'appareil photo du téléphone (m-scanner.js).

/** `cote` : la recherche se fait sur une image de cette largeur au plus (de cette hauteur, si l'image est debout). null si le navigateur est trop ancien. */
export function chercheurDeMarques(cote = 640) {
  if (typeof OffscreenCanvas === "undefined") return null;
  let w, fini = null; try { w = new Worker(new URL("holo-marqueurs.js", import.meta.url), { type: "module" }); } catch (e) { return null; }
  const rendre = r => { const f = fini; fini = null; f?.(r); };
  w.onmessage = e => rendre(e.data); w.onerror = () => rendre(null);
  return {
    fermer: () => { w.terminate(); rendre(null); },
    async chercher(video) {
      const l = video.videoWidth, h = video.videoHeight, k = Math.min(1, cote / Math.max(l, h));
      const image = await createImageBitmap(video, { resizeWidth: Math.round(l * k), resizeHeight: Math.round(h * k), resizeQuality: "medium" });
      return new Promise(ok => { const m = setTimeout(() => rendre(null), 3000); fini = r => { clearTimeout(m); ok(r); }; w.postMessage({ image }, [image]); });
    },
  };
}

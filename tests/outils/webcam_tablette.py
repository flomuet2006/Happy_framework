"""Une fausse webcam pour la tablette hologramme : la vraie feuille (web/modeles/tablette-feuille.png) photographiée dans une pièce, sous un angle connu."""
import base64
import io
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

RACINE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
L, H = 1280, 720
_FEUILLE = None


def coins(cx=.5, cy=.5, taille=.42, rx=0., ry=0., rz=0., haut=2.1):
    """Les quatre coins de l'objet tenu dans l'image, en pixels (haut gauche, haut droit, bas droit, bas gauche)."""
    f, z, r = .9 * L, .9 * 2.97 / taille, []
    for x, y in ((0, 0), (2.97, 0), (2.97, haut), (0, haut)):
        x, y, p = x - 1.485, y - haut / 2, 0.
        x, p = x * math.cos(ry) + p * math.sin(ry), -x * math.sin(ry) + p * math.cos(ry)
        y, p = y * math.cos(rx) - p * math.sin(rx), y * math.sin(rx) + p * math.cos(rx)
        x, y = x * math.cos(rz) - y * math.sin(rz), x * math.sin(rz) + y * math.cos(rz)
        r.append((cx * L + f * x / (p + z), cy * H + f * y / (p + z)))
    return r


def _plan(de, vers):
    a, b = [], []
    for (x, y), (u, v) in zip(de, vers):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    return np.linalg.solve(np.array(a, float), np.array(b, float))


def ecran(c):
    """Où l'écran de la tablette doit être : le haut de la feuille, jusqu'à 184 mm sur 210, avec 4 mm qui débordent."""
    h = _plan([(0, 0), (297, 0), (297, 210), (0, 210)], c)
    return [[(h[0] * x + h[1] * y + h[2]) / (h[6] * x + h[7] * y + 1), (h[3] * x + h[4] * y + h[5]) / (h[6] * x + h[7] * y + 1)] for x, y in ((-4, -4), (301, -4), (301, 184), (-4, 184))]


def ecran_telephone(c, l, h):
    """Le même, autour d'un téléphone de l × h pixels : la planche de 200 × 100 y est centrée, l'écran de HAPPY va de (-60, -64) à (260, 134,4)."""
    k = min(l / 200, h / 100); x0, y0 = (l - 200 * k) / 2, (h - 100 * k) / 2
    p = _plan([(0, 0), (l, 0), (l, h), (0, h)], c)
    return [[(p[0] * x + p[1] * y + p[2]) / (p[6] * x + p[7] * y + 1), (p[3] * x + p[4] * y + p[5]) / (p[6] * x + p[7] * y + 1)]
            for x, y in ((x0 + a * k, y0 + b * k) for a, b in ((-60, -64), (260, -64), (260, 134.4), (-60, 134.4)))]


def _piece():
    y, x = np.mgrid[0:H, 0:L]
    mur = np.stack([(150 - 60 * (y / H) - 40 * abs(x / L - .4)) * k for k in (1, .93, .86)], -1)
    im = Image.fromarray(mur.clip(0, 255).astype("uint8"))
    d = ImageDraw.Draw(im)
    d.rectangle((90, 60, 330, 330), fill=(196, 208, 214)); d.rectangle((1010, 120, 1230, 640), fill=(74, 58, 46))
    for i in range(5):
        d.rectangle((1024, 140 + i * 98, 1216, 224 + i * 98), fill=(110 + i * 14, 80, 60 + i * 20))
    d.ellipse((520, 60, 760, 370), fill=(186, 146, 122)); d.rounded_rectangle((360, 350, 920, 900), 160, fill=(48, 60, 84))
    return im.filter(ImageFilter.GaussianBlur(7))


def image(feuille=None, lumiere=1., bruit=3., flou=0., graine=1, cache=None, photo=None, main=None):
    """Une image de la webcam. `feuille` : ses coins, ou None (pas de feuille). `photo` : une autre image à la place de la feuille. `cache` : un rectangle posé devant (x0, y0, x1, y1)."""
    global _FEUILLE
    im = _piece()
    if feuille:
        source = photo or _FEUILLE or Image.open(os.path.join(RACINE, "web", "modeles", "tablette-feuille.png")).convert("RGB").resize((1188, 840), Image.LANCZOS)
        _FEUILLE = _FEUILLE if photo else source
        l, h_ = source.size
        grand = _plan([(x * 2, y * 2) for x, y in feuille], [(0, 0), (l, 0), (l, h_), (0, h_)])        # dessinée deux fois plus grand : les bords restent doux
        pose = source.transform((L * 2, H * 2), Image.PERSPECTIVE, tuple(grand), Image.BICUBIC).resize((L, H), Image.BOX)
        masque = Image.new("L", (L * 2, H * 2)); ImageDraw.Draw(masque).polygon([(x * 2, y * 2) for x, y in feuille], fill=255)
        im.paste(Image.eval(pose, lambda v: int(24 + v * .74)), (0, 0), masque.resize((L, H), Image.BOX))
    if cache:
        ImageDraw.Draw(im).rounded_rectangle(cache, 30, fill=(186, 146, 122))
    if main:                                             # une main qui montre du doigt : `main` = le bout de l'index (x, y), en pixels ; l'avant-bras vient du bas
        x, y = main; peau = Image.new("RGB", (L, H), (186, 146, 122)); m = Image.new("L", (L, H)); d = ImageDraw.Draw(m); ombre = ImageDraw.Draw(peau)
        for a, b, e in (((x, y), (x + 34, y + 150), 34), ((x + 60, y + 190), (x + 130, y + 520), 92), ((x + 40, y + 190), (x + 88, y + 180), 100), ((x - 26, y + 210), (x + 30, y + 250), 36)):
            d.line((a, b), fill=255, width=e); [d.ellipse((p - e / 2, q - e / 2, p + e / 2, q + e / 2), fill=255) for p, q in (a, b)]
        ombre.line(((x + 60, y + 190), (x + 140, y + 520)), fill=(140, 100, 82), width=30); ombre.line(((x + 12, y + 12), (x + 46, y + 150)), fill=(156, 114, 94), width=8)
        im.paste(peau.filter(ImageFilter.GaussianBlur(10)), (0, 0), m.filter(ImageFilter.GaussianBlur(1.2)))
    if flou:
        im = im.filter(ImageFilter.GaussianBlur(flou))
    a = np.asarray(im, float) * lumiere + np.random.default_rng(graine).normal(0, bruit, (H, L, 1))
    return Image.fromarray(a.clip(0, 255).astype("uint8"))


def adresse(im):
    b = io.BytesIO(); im.save(b, "JPEG", quality=92); return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


# Dans la page, avant tout le reste : une webcam qui montre FAUSSE.images (30 par seconde), et une recherche des mains, du visage et des objets remplacée par FAUSSE.mains, FAUSSE.visage, FAUSSE.objets.
PAGE = """(() => {
  window.FAUSSE = { images: [], n: 0, mains: [], ips: 30, lent: 12, taille: [1280, 720], demandes: [] };
  const Vrai = window.Worker;
  window.Worker = function (url, o) {
    if (String(url).includes("holo-voir") && !FAUSSE.vraie) { let genre; const v = { postMessage(d) { if (d.modele) genre = d.genre; setTimeout(() => { d.image?.close(); v.onmessage({ data: d.modele ? FAUSSE.sansModele ? { erreur: "modèle absent" } : { pret: true, gpu: true } : { [genre]: FAUSSE[genre] || (genre === "objets" ? [] : null), calcul: 8 } }); }, 8); }, terminate() { } }; return v; }
    if (!String(url).includes("holo-mains")) return new Vrai(url, o);
    const w = { postMessage(d) { setTimeout(() => w.onmessage({ data: d.modele ? { pret: true, gpu: true } : { mains: FAUSSE.mains, image: d.image, calcul: FAUSSE.lent, lumiere: 120, gain: 1 } }), FAUSSE.lent); }, terminate() { } }; return w; };
  FAUSSE.charger = async l => { FAUSSE.images = await Promise.all(l.map(async a => { const i = new Image(); i.src = a; await i.decode(); return createImageBitmap(i); })); FAUSSE.n = 0; };
  const media = navigator.mediaDevices || (Object.defineProperty(navigator, "mediaDevices", { value: {}, configurable: true }), navigator.mediaDevices);
  media.getUserMedia = async voulu => { FAUSSE.demandes.push(voulu); if (FAUSSE.refus) throw new DOMException("", "NotAllowedError");
    const c = document.createElement("canvas"); [c.width, c.height] = FAUSSE.taille; const g = c.getContext("2d", { alpha: false }), flux = c.captureStream(0), piste = flux.getVideoTracks()[0];
    const peindre = () => { const i = FAUSSE.images; if (i.length) g.drawImage(i[FAUSSE.n++ % i.length], 0, 0); g.fillStyle = FAUSSE.n % 2 ? "#777" : "#787878"; g.fillRect(0, 0, 2, 2); piste.requestFrame(); }; peindre();
    const m = setInterval(() => piste.readyState === "ended" ? clearInterval(m) : peindre(), 1000 / FAUSSE.ips); return flux; };
})()"""

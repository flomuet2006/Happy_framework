"""Contraste des textes, lu sur l'image réelle de l'écran : dégradés, halos, transparences et voile des modes compris.
Les outils habituels calculent d'après les styles et se taisent dès qu'un fond est un dégradé ; ici, on cache les textes, on
photographie ce qu'il y a derrière, puis on compare. Emploi : mesurer(page) -> (nombre de textes, défauts)."""
import io
import re

import numpy as np
from PIL import Image

# Les textes visibles : où ils sont, leur couleur, leur opacité, et le contraste qu'il leur faut (4,5 ; 3 pour un grand texte).
TEXTES = r"""() => {
  const L = innerWidth, H = innerHeight, racine = document.documentElement, textes = [];
  const parent = e => e.parentElement || (e.getRootNode() && e.getRootNode().host);
  const opacite = e => { let o = 1; for (let x = e; x && x !== document; x = parent(x)) o *= +getComputedStyle(x).opacity; return o < .02 ? 0 : o; };
  const nom = e => {
    if (e.id) return "#" + e.id;
    const p = e.closest("[id]"), c = typeof e.className === "string" && e.className.trim();
    return (p ? "#" + p.id + " " : "") + e.tagName.toLowerCase() + (c ? "." + c.split(/\s+/).slice(0, 2).join(".") : "");
  };
  // la partie du texte que ses conteneurs laissent voir
  const visible = (e, r) => {
    let [g, h, d, b] = [r.left, r.top, r.right, r.bottom];
    for (let x = e.parentElement; x && x !== racine; x = x.parentElement) {
      const c = getComputedStyle(x); if (c.overflowX === "visible" && c.overflowY === "visible") continue;
      const z = x.getBoundingClientRect(); [g, h, d, b] = [Math.max(g, z.left), Math.max(h, z.top), Math.min(d, z.right), Math.min(b, z.bottom)];
    }
    return b - h < r.height * .7 ? null : [Math.max(0, g), Math.max(0, h), Math.min(L, d), Math.min(H, b)];
  };
  const dessus = (e, x, y) => { const t = document.elementFromPoint(x, y); return !!t && (t.contains(e) || e.contains(t) || getComputedStyle(e).pointerEvents === "none"); };
  const ajouter = (e, r, s, texte, couleur) => {
    const v = visible(e, r); if (!v || v[2] - v[0] < 3 || v[3] - v[1] < 4 || /text/.test(s.webkitBackgroundClip || "")) return;
    const o = opacite(e); if (!o || !dessus(e, (v[0] + v[2]) / 2, (v[1] + v[3]) / 2)) return;
    const px = parseFloat(s.fontSize), grand = px >= 24 || (px >= 18.66 && +s.fontWeight >= 700);
    textes.push({ zone: v, couleur, opacite: o, but: grand ? 3 : 4.5, nom: nom(e), texte: texte.trim().slice(0, 40) });
  };
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) {
    const n = w.currentNode, e = n.parentElement;
    if (!/[\p{L}\p{N}]/u.test(n.data) || !e || !e.checkVisibility() || e.closest("script, style, noscript, option, title, [aria-hidden=true], :disabled, [aria-disabled=true]")) continue;
    const s = getComputedStyle(e); if (s.visibility !== "visible") continue;
    const zone = document.createRange(); zone.selectNodeContents(n); const r = zone.getClientRects()[0];
    if (r) ajouter(e, r, s, n.data, e.ownerSVGElement ? s.fill : s.webkitTextFillColor || s.color);
  }
  for (const e of document.querySelectorAll("input:not([type=range], [type=checkbox], [type=radio], [type=color]), textarea, select")) {
    const s = getComputedStyle(e); if (e.disabled || !e.checkVisibility() || s.visibility !== "visible") continue;
    const r = e.getBoundingClientRect(), vide = e.tagName !== "SELECT" && !e.value;
    if (vide && e.placeholder) ajouter(e, r, s, "(vide) " + e.placeholder, getComputedStyle(e, "::placeholder").color);
    else if (!vide) ajouter(e, r, s, e.tagName === "SELECT" ? (e.selectedOptions[0] || {}).text || "" : e.value, s.color);
  }
  return { textes, voile: racine.hasAttribute("data-voile") ? parseFloat(getComputedStyle(racine).getPropertyValue("--vie-voile")) || 0 : 0 };
}"""
SANS_TEXTE = """*, *::before, *::after { color: transparent !important; -webkit-text-fill-color: transparent !important; text-shadow: none !important;
  caret-color: transparent !important; transition: none !important; } ::placeholder { color: transparent !important; } svg text { fill: transparent !important; }"""


def _luminance(c):
    c = np.asarray(c, float) / 255
    return np.where(c <= .03928, c / 12.92, ((c + .055) / 1.055) ** 2.4) @ np.array([.2126, .7152, .0722])


def _couleur(css: str):
    """« rgb(1, 2, 3) », « rgba(…) » ou « color(srgb .1 .2 .3 / .5) » -> (rouge vert bleu sur 255, opacité)."""
    n = [float(x) for x in re.findall(r"[\d.]+", css.split(" ", 1)[1] if css.startswith("color(") else css)]
    return np.array(n[:3]) * (255 if css.startswith("color(") else 1), n[3] if len(n) > 3 else 1.0


def mesurer(page, marge=.2):
    """`marge` : ce qu'on tolère sous la règle, pour l'arrondi de la photo. Un défaut : (contraste, attendu, élément, texte)."""
    d = page.evaluate(TEXTES)
    style = page.add_style_tag(content=SANS_TEXTE)
    image = np.asarray(Image.open(io.BytesIO(page.screenshot(type="png", scale="css"))).convert("RGB"))
    style.evaluate("e => e.remove()")
    defauts = []
    for t in d["textes"]:
        x1, y1, x2, y2 = (int(v) for v in t["zone"])
        fond = image[y1:max(y1 + 1, y2), x1:max(x1 + 1, x2)].reshape(-1, 3)
        if not len(fond):
            continue
        rvb, opacite = _couleur(t["couleur"])
        rvb, opacite = rvb * (1 - d["voile"]), opacite * t["opacite"]                     # le voile assombrit aussi le texte
        clarte = _luminance(fond)
        clair = _luminance(rvb) > np.median(clarte)
        pire = fond[np.argsort(clarte)[int((len(clarte) - 1) * (.9 if clair else .1))]].astype(float)      # sans les points isolés
        l1, l2 = _luminance(rvb * opacite + pire * (1 - opacite)), _luminance(pire)
        contraste = (max(l1, l2) + .05) / (min(l1, l2) + .05)
        if contraste < t["but"] - marge:
            defauts.append((round(float(contraste), 1), t["but"], t["nom"], t["texte"]))
    return len(d["textes"]), defauts

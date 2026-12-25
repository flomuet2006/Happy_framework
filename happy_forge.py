"""
H.A.P.P.Y. -- LA FORGE : FABRIQUER UN MODÈLE 3D
================================================
L'IA écrit un PLAN (du JSON : une liste de pièces nommées, faites de formes simples) ; ce module le contrôle, puis en fait
un vrai modèle 3D (.glb), pièce par pièce, donc démontable dans l'hologramme. Il sait aussi lire un .glb pour vérifier un
fichier téléchargé et pour l'enregistrer en .stl, le format des imprimantes 3D.

Un plan ne contient que des nombres et des noms : rien n'est jamais exécuté.
    {"nom": "Fusée", "pieces": [{"nom": "Coiffe", "forme": "cylindre", "rayon": 0.4, "rayon_haut": 0, "hauteur": 1,
      "position": [0, 3, 0], "rotation": [0, 0, 0], "couleur": "#d0d4da", "matiere": "metal",
      "repeter": {"nombre": 4, "axe": "y"}}]}
Unités libres, Y vers le haut. Aucune dépendance hors de numpy.
"""
import json
import math
import re
import struct

import numpy as np

PIECES_MAX = 80                  # pièces décrites ; avec les répétitions, 240 objets au plus
OBJETS_MAX = 240
TRIANGLES_MAX = 300_000
MATIERES = {                     # métal, rugosité, transparence, lumière
    "metal": (0.9, 0.32, 1.0, 0.0), "plastique": (0.05, 0.5, 1.0, 0.0), "mat": (0.0, 0.9, 1.0, 0.0), "bois": (0.0, 0.75, 1.0, 0.0),
    "verre": (0.1, 0.05, 0.4, 0.0), "lumiere": (0.0, 0.4, 1.0, 1.0)}
# Ce que la page sait afficher. Tout autre ajout obligatoire (Draco, KTX2…) rend le fichier illisible : il est refusé.
EXTENSIONS_LUES = {"KHR_materials_unlit", "KHR_texture_transform", "KHR_materials_emissive_strength", "KHR_materials_pbrSpecularGlossiness",
                   "KHR_materials_transmission", "KHR_materials_clearcoat", "KHR_materials_ior", "KHR_materials_specular",
                   "KHR_materials_volume", "KHR_materials_sheen", "KHR_lights_punctual", "KHR_mesh_quantization"}


class PlanInvalide(ValueError):
    pass


# ============================================================ formes : chacune est une liste de surfaces lisses
# Une surface = grille (m, n, 3) de points. Deux surfaces qui se touchent gardent une arête vive entre elles.
def _grille(points) -> tuple:
    p = np.asarray(points, float)
    m, n = p.shape[:2]
    a = (np.arange(m - 1)[:, None] * n + np.arange(n - 1)).ravel()
    tri = np.concatenate([np.stack([a, a + 1, a + n], 1), np.stack([a + 1, a + n + 1, a + n], 1)])
    v = p.reshape(-1, 3)
    faces = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
    ok = np.linalg.norm(faces, axis=1) > 1e-14                   # triangles écrasés (pôles d'une sphère)
    tri, faces = tri[ok], faces[ok]
    # les points confondus (couture d'un cylindre, pôle) partagent la même normale
    _, meme = np.unique(np.round(v, 7), axis=0, return_inverse=True)
    meme = np.asarray(meme).ravel()
    somme = np.zeros((int(meme.max()) + 1, 3))
    for k in range(3):
        np.add.at(somme, meme[tri[:, k]], faces)
    nor = somme[meme]
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
    return v, nor, tri


def _plat(contour, normale) -> tuple:
    """Une face plane fermée par ce contour (points 3D), découpée en triangles, tournée vers `normale`."""
    c, normale = np.asarray(contour, float), np.asarray(normale, float)
    axe = int(np.argmax(np.abs(normale)))
    tri = _oreilles(np.delete(c, axe, 1))
    if not len(tri):
        return c, np.tile(normale, (len(c), 1)), np.zeros((0, 3), int)
    if np.dot(np.cross(c[tri[0][1]] - c[tri[0][0]], c[tri[0][2]] - c[tri[0][0]]), normale) < 0:
        tri = tri[:, ::-1]
    return c, np.tile(normale, (len(c), 1)), tri


def _oreilles(p) -> np.ndarray:
    """Triangulation d'un polygone simple (méthode des oreilles)."""
    p = [tuple(map(float, x)) for x in p]
    aire = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    ids = list(range(len(p)))
    if sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in ids) < 0:
        ids.reverse()
    tri, tours = [], 0
    while len(ids) > 3 and tours < 4 * len(p) * len(p):
        for k in range(len(ids)):
            tours += 1
            i, j, l = ids[k - 1], ids[k], ids[(k + 1) % len(ids)]
            s = aire(p[i], p[j], p[l])
            if abs(s) < 1e-14:
                ids.pop(k)
                break
            if s > 0 and not any(aire(p[i], p[j], p[q]) >= 0 and aire(p[j], p[l], p[q]) >= 0 and aire(p[l], p[i], p[q]) >= 0
                                 for q in ids if q not in (i, j, l) and p[q] not in (p[i], p[j], p[l])):
                tri.append((i, j, l))
                ids.pop(k)
                break
        else:
            break
    if len(ids) == 3:
        tri.append(tuple(ids))
    return np.array(tri, int).reshape(-1, 3)


def _tourner(profil, cotes: int, angle: float = 360.0) -> list:
    """Un profil [[rayon, hauteur], …] tourné autour de l'axe Y, coupé là où il fait un angle vif."""
    p = np.asarray(profil, float)
    t = np.radians(np.linspace(0, angle, max(3, int(cotes * angle / 360)) + 1))
    if abs(angle - 360) < 1e-6:
        t[-1] = 0.0
    morceaux, debut = [], 0
    for i in range(1, len(p) - 1):
        u, v = p[i] - p[i - 1], p[i + 1] - p[i]
        c = float(np.dot(u, v) / max(np.linalg.norm(u) * np.linalg.norm(v), 1e-12))
        if c < 0.82:                                                # plus de 35 degrés
            morceaux.append(p[debut:i + 1])
            debut = i
    morceaux.append(p[debut:])
    return [_grille(np.stack([m[:, :1] * np.cos(t), np.repeat(m[:, 1:], len(t), 1), m[:, :1] * np.sin(t)], -1)[:, ::-1]) for m in morceaux]


def _sens(surfaces) -> list:
    """Toutes les faces vers l'extérieur : le volume signé doit être positif."""
    vol = sum(float(np.einsum("ij,ij->i", v[t[:, 0]], np.cross(v[t[:, 1]], v[t[:, 2]])).sum()) for v, _, t in surfaces if len(t))
    return [(v, -n, t[:, ::-1]) for v, n, t in surfaces] if vol < 0 else surfaces


def _tuyau(points, rayon, cotes=16) -> list:
    p = np.asarray(points, float)
    if len(p) > 2:                                                  # virages adoucis (Catmull-Rom)
        q, fin = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]), []
        for i in range(1, len(q) - 2):
            for u in np.linspace(0, 1, 9)[:-1]:
                fin.append(0.5 * (2 * q[i] + (q[i + 1] - q[i - 1]) * u + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * u * u
                                  + (3 * q[i] - q[i - 1] - 3 * q[i + 1] + q[i + 2]) * u ** 3))
        p = np.vstack([fin, p[-1:]])
    d = np.gradient(p, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-12)
    n = np.cross(d[0], [0, 1, 0] if abs(d[0][1]) < 0.9 else [1, 0, 0])
    t, lignes = np.linspace(0, 2 * math.pi, cotes + 1), []
    t[-1] = 0.0
    for c, dd in zip(p, d):
        n = n - dd * np.dot(n, dd)
        n = n / max(np.linalg.norm(n), 1e-12)
        b = np.cross(dd, n)
        lignes.append(c + rayon * (np.cos(t)[:, None] * n + np.sin(t)[:, None] * b))
    return [_grille(lignes), _plat(lignes[0][:-1], -d[0]), _plat(lignes[-1][:-1], d[-1])]


def _extruder(contour, profondeur) -> list:
    c = np.asarray(contour, float)
    if np.linalg.norm(c[0] - c[-1]) < 1e-9:
        c = c[:-1]
    z, faces = profondeur / 2, []
    boucle = np.vstack([c, c[:1]])
    d = np.diff(boucle, axis=0)
    d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-12)
    vifs = [i for i in range(len(c)) if float(np.dot(d[i - 1], d[i])) < 0.82] or [0]
    for a, b in zip(vifs, vifs[1:] + [vifs[0] + len(c)]):
        ligne = c[[i % len(c) for i in range(a, b + 1)]]
        faces.append(_grille([np.column_stack([ligne, np.full(len(ligne), s)]) for s in (-z, z)]))
    faces += [_plat(np.column_stack([c, np.full(len(c), s)]), (0, 0, math.copysign(1, s))) for s in (-z, z)]
    return faces


def _nb(p: dict, cle: str, defaut=None, mini=1e-4, maxi=1000.0) -> float:
    x = p.get(cle, defaut)
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise PlanInvalide(f"« {cle} » doit être un nombre")
    if not mini <= x <= maxi:
        raise PlanInvalide(f"« {cle} » vaut {x}, il doit être entre {mini:g} et {maxi:g}")
    return float(x)


def _points(p: dict, cle: str, dim: int, mini: int, maxi: int = 120) -> list:
    x = p.get(cle)
    if not isinstance(x, list) or not mini <= len(x) <= maxi:
        raise PlanInvalide(f"« {cle} » doit être une liste de {mini} à {maxi} points")
    return [_vec({"v": q}, "v", None, dim, cle) for q in x]


def _vec(p: dict, cle: str, defaut, dim: int = 3, nom: str = "") -> list:
    x = p.get(cle, defaut)
    if isinstance(x, (int, float)) and not isinstance(x, bool) and cle == "echelle":
        x = [x] * dim
    if (not isinstance(x, (list, tuple)) or len(x) != dim
            or any(isinstance(k, bool) or not isinstance(k, (int, float)) or not math.isfinite(k) or abs(k) > 100_000 for k in x)):
        raise PlanInvalide(f"« {nom or cle} » doit contenir {dim} nombres")
    return [float(k) for k in x]


def _boite(p):
    x, y, z = _vec(p, "taille", [1, 1, 1])
    if min(x, y, z) <= 0:
        raise PlanInvalide("« taille » doit être positive")
    r = min(_nb(p, "arrondi", 0, 0), 0.49 * min(x, y))
    if r <= 1e-5:
        contour = [[-x / 2, -y / 2], [x / 2, -y / 2], [x / 2, y / 2], [-x / 2, y / 2]]
    else:
        contour = [[sx * (x / 2 - r) + r * math.cos(a), sy * (y / 2 - r) + r * math.sin(a)]
                   for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270))
                   for a in np.radians(np.linspace(a0, a0 + 90, 7))]
    return _extruder(contour, z)


def _cylindre(p):
    r, h = _nb(p, "rayon", 0.5, 0), _nb(p, "hauteur", 1)
    r2, n = _nb(p, "rayon_haut", r, 0), int(_nb(p, "cotes", 48, 3, 96))
    if max(r, r2) <= 0:
        raise PlanInvalide("« rayon » doit être positif")
    return _tourner([[0, -h / 2], [r, -h / 2], [r2, h / 2], [0, h / 2]], n)


def _tube(p):
    r, h = _nb(p, "rayon", 0.5), _nb(p, "hauteur", 1)
    i = r - min(_nb(p, "epaisseur", 0.05), r * 0.98)
    return _tourner([[i, -h / 2], [r, -h / 2], [r, h / 2], [i, h / 2], [i, -h / 2]], int(_nb(p, "cotes", 48, 3, 96)))


def _sphere(p):
    r, a = _nb(p, "rayon", 0.5), np.radians(np.linspace(-90, 90, 25))
    return _tourner(np.column_stack([np.maximum(r * np.cos(a), 0), r * np.sin(a)]), 40)


def _capsule(p):
    r, h = _nb(p, "rayon", 0.2), _nb(p, "hauteur", 1)
    d, a = max(0.0, h / 2 - r), np.radians(np.linspace(0, 90, 11))
    bas, haut = np.column_stack([r * np.cos(a[::-1]), -d - r * np.sin(a[::-1])]), np.column_stack([r * np.cos(a), d + r * np.sin(a)])
    return _tourner(np.vstack([bas, haut] if d > 1e-9 else [bas, haut[1:]]), 32)


def _tore(p):
    r, s, angle = _nb(p, "rayon", 0.5), _nb(p, "section", 0.05), _nb(p, "angle", 360, 5, 360)
    a = np.radians(np.linspace(0, 360, 17))
    a[-1] = 0.0
    surfaces = _tourner(np.column_stack([r + min(s, r) * np.cos(a), min(s, r) * np.sin(a)]), 64, angle)
    return surfaces


def _revolution(p):
    q = _points(p, "profil", 2, 2)
    if any(x[0] < 0 for x in q) or max(x[0] for x in q) <= 0:
        raise PlanInvalide("« profil » : chaque point est [rayon, hauteur], avec un rayon positif ou nul")
    return _tourner(q, int(_nb(p, "cotes", 48, 3, 96)), _nb(p, "angle", 360, 5, 360))


def _extrusion(p):
    return _extruder(_points(p, "contour", 2, 3), _nb(p, "profondeur", 0.1))


def _engrenage(p):
    r, n = _nb(p, "rayon", 0.5), int(_nb(p, "dents", 16, 4, 60))
    creux, pas = r * (1 - min(0.3, 2.2 / n)), 2 * math.pi / n
    c = [[q * math.cos((k + f) * pas), q * math.sin((k + f) * pas)] for k in range(n) for f, q in ((0, creux), (0.22, creux), (0.32, r), (0.68, r), (0.78, creux))]
    return _extruder(c, _nb(p, "epaisseur", 0.15))


FORMES = {"boite": _boite, "sphere": _sphere, "cylindre": _cylindre, "tube": _tube, "tore": _tore, "capsule": _capsule,
          "revolution": _revolution, "extrusion": _extrusion, "engrenage": _engrenage,
          "tuyau": lambda p: _tuyau(_points(p, "points", 3, 2, 60), _nb(p, "rayon", 0.05))}


# ============================================================ le plan
def lire_plan(texte: str) -> dict:
    """Le JSON du plan dans la réponse d'une IA (avec ou sans bloc ```)."""
    t = re.sub(r"<think>.*?</think>", "", str(texte or ""), flags=re.S)
    debut = t.find("{")
    if debut < 0:
        raise PlanInvalide("la réponse ne contient pas de plan JSON")
    t = re.sub(r",\s*([}\]])", r"\1", t[debut:])
    try:
        plan, _fin = json.JSONDecoder().raw_decode(t)
    except ValueError as e:
        raise PlanInvalide(f"JSON illisible : {str(e)[:120]}")
    return plan


def _matrice(rot, ech=(1, 1, 1)) -> np.ndarray:
    a, b, c = np.radians(rot)
    x = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    z = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return z @ y @ x @ np.diag(ech)


def _couleur(p: dict) -> str:
    c = str(p.get("couleur") or "#9fb4c4").strip()
    c = "#" + "".join(k * 2 for k in c[1:]) if re.fullmatch(r"#[0-9a-fA-F]{3}", c) else c
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", c):
        raise PlanInvalide("« couleur » doit s'écrire #rrggbb")
    return c.lower()


def _copies(p: dict) -> list:
    """Les transformations des copies d'une pièce : [(matrice 3×3, décalage)]."""
    copies, r = [(np.eye(3), np.zeros(3))], p.get("repeter")
    if r is not None:
        if not isinstance(r, dict):
            raise PlanInvalide("« repeter » doit être un objet")
        n = int(_nb(r, "nombre", 2, 1, 60))
        if "pas" in r:
            pas = np.array(_vec(r, "pas", None))
            copies = [(np.eye(3), pas * k) for k in range(n)]
        else:
            axe = str(r.get("axe") or "y").lower()
            if axe not in ("x", "y", "z"):
                raise PlanInvalide("« repeter.axe » doit être x, y ou z")
            copies = [(_matrice([360 * k / n if a == axe else 0 for a in "xyz"]), np.zeros(3)) for k in range(n)]
    m = p.get("miroir")
    if m:
        if m not in ("x", "y", "z"):
            raise PlanInvalide("« miroir » doit être x, y ou z")
        s = np.diag([-1.0 if a == m else 1.0 for a in "xyz"])
        copies += [(s @ mat, s @ d) for mat, d in copies]
    return copies


def fabriquer(plan) -> list:
    """[{nom, sommets, normales, triangles, couleur, matiere}] ; PlanInvalide avec TOUTES les erreurs, pour que l'IA corrige."""
    if not isinstance(plan, dict) or not isinstance(plan.get("pieces"), list) or not plan["pieces"]:
        raise PlanInvalide("le plan doit contenir une liste « pieces » non vide")
    if len(plan["pieces"]) > PIECES_MAX:
        raise PlanInvalide(f"{len(plan['pieces'])} pièces : {PIECES_MAX} au plus (utilise « repeter »)")
    objets, erreurs, total = [], [], 0
    for i, p in enumerate(plan["pieces"], 1):
        nom = re.sub(r"\s+", " ", str((p.get("nom") if isinstance(p, dict) else "") or f"Pièce {i}")).strip()[:50]
        try:
            if not isinstance(p, dict) or p.get("forme") not in FORMES:
                raise PlanInvalide("« forme » inconnue ; formes possibles : " + ", ".join(FORMES))
            matiere, couleur = str(p.get("matiere") or "metal"), _couleur(p)
            if matiere not in MATIERES:
                raise PlanInvalide("« matiere » doit être : " + ", ".join(MATIERES))
            surfaces = _sens(FORMES[p["forme"]](p))
            ech, pos = _vec(p, "echelle", [1, 1, 1]), np.array(_vec(p, "position", [0, 0, 0]))
            if min(abs(e) for e in ech) < 1e-6:
                raise PlanInvalide("« echelle » ne peut pas valoir 0")
            mat, decale, copies = _matrice(_vec(p, "rotation", [0, 0, 0]), ech), 0, _copies(p)
            v, n, t = np.vstack([s[0] for s in surfaces]), np.vstack([s[1] for s in surfaces]), []
            for s in surfaces:
                t.append(s[2] + decale)
                decale += len(s[0])
            t = np.vstack(t)
            total += len(t) * len(copies)
            if total > TRIANGLES_MAX or len(objets) + len(copies) > OBJETS_MAX:
                raise PlanInvalide("le modèle est trop lourd : moins de copies ou de pièces")
            for k, (m2, d2) in enumerate(copies, 1):
                m = m2 @ mat
                nn = n @ np.linalg.inv(m)
                nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-12)
                objets.append({"nom": nom + (f" {k}" if len(copies) > 1 else ""), "sommets": v @ m.T + m2 @ pos + d2, "normales": nn,
                               "triangles": t[:, ::-1] if np.linalg.det(m) < 0 else t, "couleur": couleur, "matiere": matiere})
        except PlanInvalide as e:
            erreurs.append(f"pièce {i} ({nom}) : {e}")
    if erreurs:
        raise PlanInvalide(" ; ".join(erreurs[:12]))
    return objets


# ============================================================ écrire un .glb
def en_glb(objets: list, nom: str = "Modèle") -> bytes:
    j = {"asset": {"version": "2.0", "generator": "HAPPY"}, "scene": 0, "scenes": [{"name": nom[:80], "nodes": list(range(len(objets)))}],
         "nodes": [], "meshes": [], "materials": [], "accessors": [], "bufferViews": []}
    donnees, matieres = bytearray(), {}

    def vue(tableau, cible, genre, bornes=False):
        while len(donnees) % 4:
            donnees.append(0)
        b = tableau.tobytes()
        j["bufferViews"].append({"buffer": 0, "byteOffset": len(donnees), "byteLength": len(b), "target": cible})
        a = {"bufferView": len(j["bufferViews"]) - 1, "componentType": 5126 if tableau.dtype == np.float32 else 5125, "count": len(tableau), "type": genre}
        if bornes:
            a.update(min=[float(x) for x in tableau.min(0)], max=[float(x) for x in tableau.max(0)])
        donnees.extend(b)
        j["accessors"].append(a)
        return len(j["accessors"]) - 1

    for o in objets:
        cle = (o["couleur"], o["matiere"])
        if cle not in matieres:
            metal, rugueux, opacite, lumiere = MATIERES[o["matiere"]]
            rgb = [(int(o["couleur"][k:k + 2], 16) / 255) ** 2.2 for k in (1, 3, 5)]
            m = {"name": o["matiere"], "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [*rgb, opacite], "metallicFactor": metal, "roughnessFactor": rugueux}}
            if opacite < 1:
                m["alphaMode"] = "BLEND"
            if lumiere:
                m["emissiveFactor"] = rgb
            matieres[cle] = len(j["materials"])
            j["materials"].append(m)
        centre = (o["sommets"].min(0) + o["sommets"].max(0)) / 2         # le pivot de la pièce est son milieu : elle s'écarte droit
        pos = vue((o["sommets"] - centre).astype(np.float32), 34962, "VEC3", True)
        nor = vue(o["normales"].astype(np.float32), 34962, "VEC3")
        tri = vue(o["triangles"].astype(np.uint32).ravel(), 34963, "SCALAR")
        j["meshes"].append({"name": o["nom"], "primitives": [{"attributes": {"POSITION": pos, "NORMAL": nor}, "indices": tri, "material": matieres[cle]}]})
        j["nodes"].append({"name": o["nom"], "mesh": len(j["meshes"]) - 1, "translation": [float(x) for x in centre]})
    while len(donnees) % 4:
        donnees.append(0)
    j["buffers"] = [{"byteLength": len(donnees)}]
    texte = json.dumps(j, ensure_ascii=False, separators=(",", ":")).encode()
    texte += b" " * (-len(texte) % 4)
    return (struct.pack("<4sII", b"glTF", 2, 28 + len(texte) + len(donnees)) + struct.pack("<I4s", len(texte), b"JSON") + texte
            + struct.pack("<I4s", len(donnees), b"BIN\0") + bytes(donnees))


# ============================================================ lire un .glb : le contrôler, l'enregistrer en .stl
def ouvrir_glb(b: bytes) -> tuple:
    """(json, données binaires). ValueError si ce n'est pas un .glb complet, autonome et lisible par l'hologramme."""
    if len(b) < 20 or b[:4] != b"glTF" or struct.unpack("<I", b[4:8])[0] != 2:
        raise ValueError("ce n'est pas un modèle 3D .glb")
    if struct.unpack("<I", b[8:12])[0] != len(b):
        raise ValueError("le fichier est incomplet")
    j, binaire, i = None, b"", 12
    while i + 8 <= len(b):
        n, genre = struct.unpack("<I4s", b[i:i + 8])
        if genre == b"JSON" and j is None:
            j = json.loads(b[i + 8:i + 8 + n].decode("utf-8"))
        elif genre == b"BIN\0" and not binaire:
            binaire = b[i + 8:i + 8 + n]
        i += 8 + n
    if not isinstance(j, dict) or not j.get("meshes"):
        raise ValueError("le fichier ne contient aucun modèle")
    if any(x.get("uri") and not str(x["uri"]).startswith("data:") for x in (j.get("buffers") or []) + (j.get("images") or [])):
        raise ValueError("le modèle dépend d'autres fichiers")
    if set(j.get("extensionsRequired") or []) - EXTENSIONS_LUES:
        raise ValueError("ce modèle utilise un format que l'hologramme ne lit pas")
    return j, binaire


_TYPES = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}


def _lire(j, binaire, n, colonnes):
    a = j["accessors"][n]
    if "bufferView" not in a or a.get("sparse"):
        raise ValueError("géométrie compressée")
    v, t = j["bufferViews"][a["bufferView"]], np.dtype(_TYPES[a["componentType"]])
    if v.get("extensions"):
        raise ValueError("géométrie compressée")
    debut, pas, nombre = v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get("byteStride") or t.itemsize * colonnes, a["count"]
    if nombre <= 0 or debut + pas * (nombre - 1) + t.itemsize * colonnes > len(binaire):
        raise ValueError("géométrie incomplète")
    x = np.ndarray((nombre, colonnes), t, binaire, debut, (pas, t.itemsize))
    if a.get("normalized"):
        x = np.maximum(x.astype(float) / np.iinfo(t).max, -1)
    return x


def triangles_glb(b: bytes) -> np.ndarray:
    """Tous les triangles du modèle, posés à leur place : tableau (n, 3, 3)."""
    j, binaire = ouvrir_glb(b)
    sortie, noeuds, vus = [], j.get("nodes") or [], [0]

    def local(n):
        if "matrix" in n:
            return np.array(n["matrix"], float).reshape(4, 4).T
        x, y, z, w = n.get("rotation") or (0, 0, 0, 1)
        r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = r @ np.diag(n.get("scale") or (1, 1, 1)), n.get("translation") or (0, 0, 0)
        return m

    def descendre(i, parent, profondeur=0):
        vus[0] += 1
        if vus[0] > 20_000 or profondeur > 200:
            raise ValueError("modèle trop compliqué")
        n = noeuds[i]
        m = parent @ local(n)
        for p in (j["meshes"][n["mesh"]]["primitives"] if "mesh" in n else []):
            if p.get("mode", 4) != 4 or "POSITION" not in p.get("attributes", {}):
                continue
            v = _lire(j, binaire, p["attributes"]["POSITION"], 3).astype(float) @ m[:3, :3].T + m[:3, 3]
            ids = _lire(j, binaire, p["indices"], 1).ravel().astype(int) if "indices" in p else np.arange(len(v))
            ids = ids[:len(ids) // 3 * 3].reshape(-1, 3)
            sortie.append(v[ids[:, ::-1] if np.linalg.det(m[:3, :3]) < 0 else ids])
        for e in n.get("children") or []:
            descendre(e, m, profondeur + 1)

    scenes = j.get("scenes") or [{"nodes": range(len(noeuds))}]
    for i in scenes[min(j.get("scene", 0), len(scenes) - 1)].get("nodes") or []:
        descendre(i, np.eye(4))
    if not sortie:
        raise ValueError("aucune surface à imprimer")
    return np.concatenate(sortie)


def en_stl(triangles: np.ndarray, taille_mm: float = 100.0) -> bytes:
    """STL binaire, prêt pour une imprimante 3D : Z vers le haut, posé sur le plateau, plus grande dimension = taille_mm."""
    t = np.stack([triangles[..., 0], -triangles[..., 2], triangles[..., 1]], -1)
    bas, haut = t.min((0, 1)), t.max((0, 1))
    t = (t - [(bas[0] + haut[0]) / 2, (bas[1] + haut[1]) / 2, bas[2]]) * (taille_mm / max(float((haut - bas).max()), 1e-9))
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    longueur = np.linalg.norm(n, axis=1)
    t, n = t[longueur > 1e-10], n[longueur > 1e-10] / longueur[longueur > 1e-10][:, None]
    sortie = np.zeros(len(t), np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    sortie["n"], sortie["v"] = n, t
    return b"HAPPY".ljust(80, b"\0") + struct.pack("<I", len(t)) + sortie.tobytes()


# ============================================================ ce qu'on demande à l'IA
EXEMPLE = {"nom": "Lampe de bureau", "pieces": [
    {"nom": "Socle", "forme": "revolution", "profil": [[0, 0], [0.5, 0], [0.5, 0.06], [0.42, 0.12], [0, 0.14]], "couleur": "#2b3340", "matiere": "metal"},
    {"nom": "Bras", "forme": "tuyau", "points": [[0, 0.12, 0], [0, 0.9, -0.1], [0, 1.5, 0.25], [0, 1.6, 0.7]], "rayon": 0.035, "couleur": "#c9a24b", "matiere": "metal"},
    {"nom": "Abat-jour", "forme": "cylindre", "rayon": 0.34, "rayon_haut": 0.12, "hauteur": 0.3, "position": [0, 1.48, 0.78], "couleur": "#2b3340", "matiere": "metal"},
    {"nom": "Ampoule", "forme": "sphere", "rayon": 0.1, "position": [0, 1.33, 0.78], "couleur": "#ffe2a0", "matiere": "lumiere"},
    {"nom": "Vis", "forme": "cylindre", "rayon": 0.03, "hauteur": 0.04, "position": [0.4, 0.12, 0], "repeter": {"nombre": 6, "axe": "y"}, "couleur": "#d9dee5", "matiere": "metal"}]}

CONSIGNE = """Tu es un modeleur 3D. Tu décris un objet en JSON : une liste de pièces nommées en français, faites de formes simples placées avec précision.
Réponds UNIQUEMENT avec le JSON, sans commentaire.

Repère : Y vers le haut, X à droite, Z vers l'avant (la face que l'on regarde). L'objet entier tient dans environ 3 unités et repose sur y = 0.
Chaque pièce : "nom", "forme", "couleur" (#rrggbb), "matiere" (metal, plastique, mat, bois, verre, lumiere), et si besoin
"position" [x,y,z] (centre de la pièce), "rotation" [x,y,z] en degrés, "echelle" [x,y,z],
"repeter" {"nombre": 6, "axe": "y"} (copies en cercle autour de l'axe du monde) ou {"nombre": 5, "pas": [0.2,0,0]} (copies en ligne),
"miroir": "x" (ajoute la même pièce de l'autre côté : ailes, roues, bras, yeux).
Formes et leurs mesures :
- boite : taille [x,y,z], arrondi (rayon des arêtes)
- sphere : rayon (avec echelle : ellipsoïde)
- cylindre : rayon, rayon_haut (0 = cône), hauteur, cotes (6 = hexagone). Axe Y : pour une roue, rotation [0,0,90].
- tube : rayon, epaisseur, hauteur (anneau creux) ; tore : rayon, section ; capsule : rayon, hauteur
- revolution : profil [[rayon,hauteur],...] tourné autour de Y, position [0,0,0] = là où le profil est écrit (fuselages, vases, tuyères, casques, dômes)
- extrusion : contour [[x,y],...] dans l'ordre, profondeur selon Z (ailes, ailerons, lames, plaques découpées, silhouettes)
- tuyau : points [[x,y,z],...], rayon (câbles, bras, tuyaux, cadres) ; engrenage : rayon, dents, epaisseur

Pour un beau modèle : 15 à 45 pièces, de vraies proportions, les pièces se touchent ou s'emboîtent (rien ne flotte), et des détails que l'on reconnaît
(joints, vis, vitres, grilles, tuyères, panneaux). Préfère revolution et extrusion aux boîtes pour les formes principales.
Exemple : """ + json.dumps(EXEMPLE, ensure_ascii=False, separators=(",", ":"))


def demande(quoi: str, plan: dict = None) -> list:
    """Les messages pour l'IA : un nouveau modèle, ou la modification d'un plan existant."""
    if plan:
        texte = (f"Voici le plan d'un modèle existant :\n{json.dumps(plan, ensure_ascii=False, separators=(',', ':'))}\n\nModifie-le : {quoi}\n"
                 "Renvoie le plan COMPLET avec la modification, en gardant tout le reste identique.")
    else:
        texte = f"Modélise : {quoi}"
    return [{"role": "system", "content": CONSIGNE}, {"role": "user", "content": texte}]

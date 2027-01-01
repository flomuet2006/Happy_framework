import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Les pièces d'un modèle 3D : découper n'importe quelle forme, lire la réponse de l'IA, appeler une pièce à la voix, et toute la chaîne
# dans la vraie page (l'IA est jouée). Puis les armures et les modèles livrés : chaque pièce a son vrai nom.
import json, os, shutil, struct, sys
os.environ["HOME"] = os.path.abspath("home_pieces"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from playwright.sync_api import sync_playwright
from page_test import ouvrir
import happy as j, happy_hologramme as H, happy_pieces as X, happy_serveur as SRV

print("=== 1. Ce que dit l'IA")
I = lambda n, x, part=5, y=0, l=0.1: {"n": n, "x": x, "y": y, "z": 0, "taille": [l, .1, .1], "part": part, "noms": []}
P = lambda n, nom, role="": {"n": n, "nom": nom, "role": role}
infos = [I(0, 0, 30, 1), I(1, .9), I(2, -.9), I(3, .8, 8, -1), I(4, -.8, 8, -1), I(5, .3, 10, .5, .6), I(6, -.3, 10, .5, .6), I(7, 0.02, .1, .9)]
rep = {"objet": "Robot", "avant": "A", "detailler": [2], "zones": [{"nom": "Haut", "pieces": [P([1], "Casque", "Protège la tête."), P([2], "Main gauche"), P([3], "Main"), P([6, 7], "Plastron")]}, {"nom": "Bas", "pieces": [P([4, 5], "Roue")]}]}
r = X.comprendre("Voici :\n```json\n" + json.dumps(rep)[:-1] + ",}\n```", infos)
for n, p in r["pieces"].items(): print(" ", n, "|", p["nom"], "|", p["zone"], "|", p["role"])
print("soudées :", r["fusions"], "| gros plans :", r["a_detailler"], "| éclat oublié rangé avec le casque :", [0, 7] in r["fusions"])
m = {"numero": 1, "zone": "Haut", "cote": "côté gauche", "avant": "A"}
d = X.comprendre(json.dumps({"zones": [{"nom": "x", "pieces": [P([1], "Pouce"), P([2], "Index"), P([3], "Paume")]}]}), infos[:3], m)
print("gros plan :", {n: p["nom"] for n, p in d["pieces"].items()})
for faux in ("pas de JSON", '{"zones": []}', '{"zones": [{"nom": "a", "pieces": [{"n": [99], "nom": "Aile"}]}]}'):
    try: X.comprendre(faux, infos); print("accepté ?")
    except ValueError as e: print("refusé :", e)

B = lambda n, x, y: {**I(n, x, 10, y), "boite": [x - .1, y - .1, -.1, x + .1, y + .1, .1]}
corps = [B(0, 0, .9), B(1, 0, .7), B(2, 0, .3), B(3, .5, .3), B(4, -.5, .3), B(5, .2, -.5), B(6, -.2, -.5), B(7, .2, -.9), B(8, -.2, -.9)]
J = lambda *p: json.dumps({"zones": [{"nom": "Corps", "pieces": [P(n, nom) for n, nom in p]}]})
loin = X.comprendre(J(([1, 2], "Tête"), ([3, 8], "Plastron"), ([4], "Bras"), ([5], "Bras"), ([6], "Jambe"), ([7], "Jambe"), ([9], "Pied")), corps)
print("tête et cou se touchent, soudés :", [0, 1] in loin["fusions"], "| torse et pied éloignés, pas soudés :", [2, 7] not in loin["fusions"])
try: X.comprendre(J(([1], "Genou"), ([2], "Semelle"), ([3], "Bras"), ([4], "Visière"), ([5], "Main"), ([6], "Casque"), ([7], "Masque"), ([8], "Réacteur arc"), ([9], "Épaulière")), corps); print("noms au hasard acceptés ?")
except ValueError as e: print("noms au hasard refusés :", e)

print("\n=== 2. À la voix")
H.page_prete = lambda: True; H.presentoir_ouvert = lambda: False; ordres = []; vraie = H.commande; H.commande = lambda c, **k: ordres.append((c, k.get("action"), k.get("pieces")))
main = "Main · côté gauche"
X.regler("3d_ecran", {"nom": "essai", "pieces": [{"i": i, "nom": n, "zone": z, "role": ro, "bloc": b} for i, (n, z, ro, b) in enumerate([("Masque", "Tête", "Cache le visage", "Casque"), ("Calotte", "Tête", "", "Casque"), ("Pouce · côté gauche", "Bras", "", main), ("Index · côté gauche", "Bras", "", main), ("Dos de la main · côté gauche", "Bras", "", main), ("Roue avant · côté gauche", "Bas", "", ""), ("Roue avant · côté droit", "Bas", "", "")])]})
for q in ("isole la main gauche", "Happy, isole l'index gauche s'il te plaît", "retire le casque", "où sont les roues ?", "montre la roue avant droite", "à quoi sert le masque ?", "détaille le masque", "remets tout", "annote le modèle", "retire la moutarde", "montre-moi la météo", "zoome sur la calote", "le pouce gauche", "sépare", "vue globale", "sépare"):
    ordres.clear(); print(f"  {q} -> {X.traiter_reflexe(q.lower(), q)} {ordres}")
H.commande = vraie


def glb(chemin):
    """Six blocs séparés, rangés dans une seule maille sans nom : comme les fichiers trouvés sur Internet."""
    S, T = [], []
    def boite(a, b):
        o = len(S); S.extend([(x, y, z) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])])
        T.extend(o + i for t in ((0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)) for i in t)
    for k in range(6): boite((-3 + k % 3, -.5 + k // 3 * .6, -.5), (-2.2 + k % 3, k // 3 * .6, .5))
    p = b"".join(struct.pack("<3f", *s) for s in S); t = b"".join(struct.pack("<H", i) for i in T); t += b"\0" * (-len(t) % 4)
    J = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "bloc"}], "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
         "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(S), "type": "VEC3", "min": [min(s[i] for s in S) for i in range(3)], "max": [max(s[i] for s in S) for i in range(3)]}, {"bufferView": 1, "componentType": 5123, "count": len(T), "type": "SCALAR"}],
         "bufferViews": [{"buffer": 0, "byteLength": len(p)}, {"buffer": 0, "byteOffset": len(p), "byteLength": len(t)}], "buffers": [{"byteLength": len(p) + len(t)}]}
    j_ = json.dumps(J).encode(); j_ += b" " * (-len(j_) % 4); c = p + t
    open(chemin, "wb").write(struct.pack("<III", 0x46546C67, 2, 28 + len(j_) + len(c)) + struct.pack("<II", len(j_), 0x4E4F534A) + j_ + struct.pack("<II", len(c), 0x004E4942) + c)


def bonhomme(chemin):
    """Une armure debout d'un seul maillage : tête dorée devant, réacteur blanc, deux mains à cinq doigts, deux réacteurs dans le dos. Son avant regarde +x."""
    S, T, C = [], [], []
    def boite(a, b, c=(.6, .1, .1)):
        o = len(S); a, b = (a[2], a[1], -b[0]), (b[2], b[1], -a[0])
        S.extend([(x, y, z) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])]); C.extend([c] * 8)
        T.extend(o + i for t in ((0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)) for i in t)
    boite((-.09, 1.55, -.1), (.09, 1.8, .06)); boite((-.085, 1.56, .055), (.085, 1.76, .1), (.9, .7, .2)); boite((-.05, 1.48, -.06), (.05, 1.56, .03))
    boite((-.2, .95, -.1), (.2, 1.5, .1)); boite((-.04, 1.27, .09), (.04, 1.35, .11), (1, 1, 1)); boite((-.17, 1.1, -.34), (-.11, 1.45, -.09), (.2, .2, .2)); boite((.11, 1.1, -.34), (.17, 1.45, -.09), (.2, .2, .2)); boite((-.17, .85, -.09), (.17, .97, .09))
    for s in (1, -1):
        def b(x0, y0, z0, x1, y1, z1): boite((min(s * x0, s * x1), y0, z0), (max(s * x0, s * x1), y1, z1))
        b(.03, .08, -.08, .17, .87, .06); b(.03, 0, -.09, .17, .1, .2); b(.18, 1.36, -.06, .5, 1.48, .05); b(.49, 1.37, -.05, .67, 1.47, .04); b(.665, 1.395, -.03, .745, 1.445, .03); b(.74, 1.38, -.055, .85, 1.46, .055)
        for k in range(4): b(.845, 1.4, .03 - .026 * k, .95, 1.44, .048 - .026 * k)
        b(.77, 1.4, .045, .81, 1.44, .12)
    p = b"".join(struct.pack("<3f", *s) for s in S); c = b"".join(struct.pack("<3f", *x) for x in C); t = b"".join(struct.pack("<H", i) for i in T); t += b"\0" * (-len(t) % 4)
    couleurs = list(dict.fromkeys(C)); par = {k: [] for k in couleurs}
    for i in range(0, len(T), 3): par[C[T[i]]] += T[i:i + 3]
    vues, acces, prims, corps_, pos = [{"buffer": 0, "byteLength": len(p)}], [{"bufferView": 0, "componentType": 5126, "count": len(S), "type": "VEC3", "min": [min(s[i] for s in S) for i in range(3)], "max": [max(s[i] for s in S) for i in range(3)]}], [], p, len(p)
    for k, coul in enumerate(couleurs):
        q = b"".join(struct.pack("<H", i) for i in par[coul]); q += b"\0" * (-len(q) % 4); vues.append({"buffer": 0, "byteOffset": pos, "byteLength": len(q)}); pos += len(q); corps_ += q
        acces.append({"bufferView": k + 1, "componentType": 5123, "count": len(par[coul]), "type": "SCALAR"}); prims.append({"attributes": {"POSITION": 0}, "indices": k + 1, "material": k})
    J = json.dumps({"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}], "meshes": [{"primitives": prims}], "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [*x, 1]}} for x in couleurs], "accessors": acces, "bufferViews": vues, "buffers": [{"byteLength": len(corps_)}]}).encode(); J += b" " * (-len(J) % 4)
    open(chemin, "wb").write(struct.pack("<III", 0x46546C67, 2, 28 + len(J) + len(corps_)) + struct.pack("<II", len(J), 0x4E4F534A) + J + struct.pack("<II", len(corps_), 0x004E4942) + corps_)


print("\n=== 3. Dans la page")
import happy_vision
_srv, url = SRV.lancer_serveur(); base = url.split("?")[0].rstrip("/")
glb(os.path.join(H.dossier_modeles(), "essai.glb")); bonhomme(os.path.join(H.dossier_modeles(), "Armure test.glb")); demandes = []
def vision(url, consigne, demande, jetons, description):
    demandes.append(url[:23]); n = sum(l[:1].isdigit() for l in demande.split("\n"))
    return json.dumps({"objet": "Essai", "avant": "A", "zones": [{"nom": "Tout", "pieces": [P([i + 1], f"Bloc {'ABCDEFGHIJ'[i]}", "Fait partie de l'essai.") for i in range(n)]}]})
happy_vision.regarder_image = vision
L = "() => __holo.objet.userData.piecesEclatees.map(m => m.userData.nomPiece)"
with sync_playwright() as pw:
    p = ouvrir(pw).new_page(viewport={"width": 1280, "height": 720}); p.set_default_timeout(20000); erreurs = []; p.on("pageerror", lambda e: erreurs.append(str(e)))
    p.goto(base + "/hologramme.html"); p.wait_for_function("window.__holo && __holo.objet"); p.evaluate("() => { __holo.S.qualiteFixe = true; __holo.FX.actif = false; }")
    print("un cube et sa barre, sans rien savoir du modèle :", p.evaluate("""async () => { const { decouper } = await import('./holo-decoupe.js'); const P = [], I = [];
        const grille = (x0, x1, r, n) => { const o = P.length / 3; for (let i = 0; i <= n; i++) for (let k = 0; k < 24; k++) { const a = k / 24 * 2 * Math.PI; P.push(x0 + (x1 - x0) * i / n, r(i / n) * Math.cos(a), r(i / n) * Math.sin(a)); } for (let i = 0; i < n; i++) for (let k = 0; k < 24; k++) { const a = o + i * 24 + k, b = o + i * 24 + (k + 1) % 24; I.push(a, b, a + 24, b, b + 24, a + 24); } };
        grille(-3, 3, t => Math.abs(t - .5) > .2 ? 1 : .15, 60); const f = () => decouper({ positions: Float32Array.from(P), index: Uint32Array.from(I), niveau: 0 }), r = f(), s = f(); const milieu = t => (P[3 * I[3 * t]] + P[3 * I[3 * t + 1]] + P[3 * I[3 * t + 2]]) / 3;
        const g = new Set(), d = new Set(); r.piece.forEach((p, t) => { if (milieu(t) < -1.3) g.add(p); if (milieu(t) > 1.3) d.add(p); }); return "les deux masses n'ont aucune pièce commune : " + ![...g].some(x => d.has(x)) + " | toujours le même résultat : " + (r.piece.join() === s.piece.join()); }"""))
    p.evaluate("() => __holo.montrerObjet('essai.glb')"); p.wait_for_function("(__holo.objet.userData.piecesEclatees || []).some(m => /^Bloc/.test(m.userData.nomPiece))")
    print("nommées :", sorted(p.evaluate(L)), "| demandes à l'IA :", demandes)
    p.keyboard.press("e"); p.wait_for_function("__holo.objet.userData.eclate > .9"); p.wait_for_timeout(300); print("étiquettes :", sorted(p.locator("#notes .note").all_inner_texts()))
    X.traiter_reflexe("isole le bloc b", "isole le bloc B"); p.wait_for_function("__holo.objet.userData.pieceIso"); print("isolée :", p.inner_text("#piece-focus-nom"), "|", p.inner_text("#piece-focus-role"))
    p.click("#piece-focus-renommer"); p.fill("#piece-focus-saisie", "Boulon"); p.press("#piece-focus-saisie", "Enter"); p.wait_for_function("document.querySelector('#piece-focus-nom').textContent === 'Boulon'")
    X.traiter_reflexe("remets tout", "remets tout"); p.wait_for_function("!__holo.objet.userData.pieceIso"); X.traiter_reflexe("retire le boulon", "retire le boulon"); p.wait_for_function("__holo.objet.userData.piecesEclatees.some(m => !m.visible)"); print("retirée :", p.evaluate("() => __holo.objet.userData.piecesEclatees.filter(m => !m.visible).map(m => m.userData.nomPiece)"))
    X.traiter_reflexe("remets tout", "remets tout"); print("ouverte comme un modèle :", X.traiter_reflexe("zoome sur le bloc c", "zoome sur le bloc C")); p.wait_for_function("__holo.mere"); print("  titre :", p.inner_text("#piece-titre-nom"), "| seule à l'écran :", p.evaluate("() => __holo.objet !== __holo.mere.objet && __holo.objet.parent && !__holo.mere.objet.parent"))
    X.traiter_reflexe("le bloc e", "le bloc E"); p.wait_for_function("document.querySelector('#piece-titre-nom').textContent === 'Bloc E'"); print("  d'une pièce à l'autre sans recharger :", p.evaluate("() => __holo.mere.objet.userData.fichier"))
    X.traiter_reflexe("vue globale", "vue globale"); p.wait_for_function("!__holo.mere"); print("  retour :", p.evaluate("() => [__holo.objet.userData.fichier, document.querySelector('#piece-titre').hidden, __holo.objet.userData.piecesEclatees.every(m => m.visible)]"))
    import struct as _st                              # n'importe quel fichier : un .stl aux normales nulles, un .glb qui bouge
    brut = open(os.path.join(H.dossier_modeles(), "essai.glb"), "rb").read(); lj = _st.unpack("<I", brut[12:16])[0]; g = json.loads(brut[20:20 + lj]); bn = brut[28 + lj:] + _st.pack("<2f6f", 0, 1, 0, 0, 0, 0, .2, 0)
    debut = len(bn) - 32; g["bufferViews"] += [{"buffer": 0, "byteOffset": debut, "byteLength": 8}, {"buffer": 0, "byteOffset": debut + 8, "byteLength": 24}]; v = len(g["bufferViews"]); a = len(g["accessors"]); g["buffers"][0]["byteLength"] = len(bn)
    g["accessors"] += [{"bufferView": v - 2, "componentType": 5126, "count": 2, "type": "SCALAR", "min": [0], "max": [1]}, {"bufferView": v - 1, "componentType": 5126, "count": 2, "type": "VEC3"}]
    g["animations"] = [{"samplers": [{"input": a, "output": a + 1}], "channels": [{"sampler": 0, "target": {"node": 0, "path": "translation"}}]}]; t = json.dumps(g).encode(); t += b" " * (-len(t) % 4)
    open(os.path.join(H.dossier_modeles(), "anime.glb"), "wb").write(_st.pack("<III", 0x46546C67, 2, 28 + len(t) + len(bn)) + _st.pack("<II", len(t), 0x4E4F534A) + t + _st.pack("<II", len(bn), 0x4E4942) + bn)
    cube = lambda y: [[(x * .5, y + h * .5, z * .5) for x, h, z in f] for f in (((-1, -1, -1), (1, 1, -1), (1, -1, -1)), ((-1, -1, -1), (-1, 1, -1), (1, 1, -1)), ((-1, -1, 1), (1, -1, 1), (1, 1, 1)), ((-1, -1, 1), (1, 1, 1), (-1, 1, 1)), ((-1, -1, -1), (-1, -1, 1), (-1, 1, 1)), ((-1, -1, -1), (-1, 1, 1), (-1, 1, -1)), ((1, -1, -1), (1, 1, 1), (1, -1, 1)), ((1, -1, -1), (1, 1, -1), (1, 1, 1)), ((-1, 1, -1), (-1, 1, 1), (1, 1, 1)), ((-1, 1, -1), (1, 1, 1), (1, 1, -1)), ((-1, -1, -1), (1, -1, 1), (-1, -1, 1)), ((-1, -1, -1), (1, -1, -1), (1, -1, 1)))]
    tri = cube(0) + cube(3); open(os.path.join(H.dossier_modeles(), "deux cubes.stl"), "wb").write(b"\0" * 80 + _st.pack("<I", len(tri)) + b"".join(_st.pack("<12fH", 0, 0, 0, *[c for q in f for c in q], 0) for f in tri))
    for f in ("anime.glb", "deux cubes.stl"):
        p.evaluate("f => __holo.montrerObjet(f)", f); p.wait_for_function("f => __holo.objet?.userData.fichier === f", arg=f); p.wait_for_timeout(500); bouge = p.evaluate("!!__holo.objet.userData.film"); une = X._ecran["pieces"][0]; nom = une["nom"]
        X.traiter_reflexe("zoome sur " + nom.lower(), "zoome sur " + nom); p.wait_for_function("n => __holo.mere && document.querySelector('#piece-titre-nom').textContent === n", arg=X._liste([une]))
        print("modèle importé :", f, "| bouge :", bouge, "| pièces appelables :", len(X._ecran["pieces"]) > 1, "| ouverte :", True, "| normales justes :", p.evaluate("() => { let bon = true; __holo.objet.traverse(m => { const n = m.isMesh && m.geometry.attributes.normal; if (n && !(Math.hypot(n.getX(0), n.getY(0), n.getZ(0)) > .9)) bon = false; }); return bon; }"))
    p.evaluate("() => __holo.montrerObjet('essai.glb')"); p.wait_for_function("__holo.objet?.userData.fichier === 'essai.glb'"); demandes[:] = [d for d in demandes]
    n = len(demandes); p.reload(); p.wait_for_function("window.__holo && __holo.objet"); p.evaluate("() => __holo.montrerObjet('essai.glb')"); p.wait_for_function("(__holo.objet.userData.piecesEclatees || []).some(m => m.userData.nomPiece === 'Boulon')"); print("rouvert : noms gardés, demandes de plus :", len(demandes) - n)

    print("\n=== 4. Un corps se reconnaît sans IA")
    p.evaluate("() => __holo.montrerObjet('Armure test.glb')"); p.wait_for_function("__holo.objet.userData.fichier === 'Armure test.glb'"); noms = p.evaluate(L); a = lambda q: [x for x in noms if x.startswith(q)]
    print("reconnu :", bool(p.evaluate("() => __holo.objet.userData.decoupe.corps")), "|", [n for n in ("Masque", "Coque du casque", "Réacteur ARC", "Plastron", "Coque dorsale", "Ceinture du bassin") if n in noms], "| réacteurs dorsaux :", bool(a("Équipement dorsal")))
    print("doigts :", {d: len(a(d)) for d in ("Pouce", "Index", "Majeur", "Annulaire", "Auriculaire")}, "| avant-bras :", len(a("Avant-bras")), "| genouillères :", len(a("Genouillère")), "| tous différents :", len(set(noms)) == len(noms))
    print("chaque pièce à sa place :", p.evaluate("""() => { const o = __holo.objet, l = o.userData.piecesEclatees, m = n => { const x = l.find(m => m.userData.nomPiece === n), g = x.geometry; g.computeBoundingBox(); return x.localToWorld(g.boundingBox.min.clone().add(g.boundingBox.max).multiplyScalar(.5)); }; o.updateMatrixWorld(true);
        const y = n => m(n).y; return y("Masque") > y("Réacteur ARC") && y("Réacteur ARC") > y("Ceinture du bassin") && y("Ceinture du bassin") > y("Genouillère · côté gauche") && y("Genouillère · côté gauche") > y("Botte · côté gauche") && m("Pouce · côté gauche").distanceTo(m("Index · côté gauche")) < m("Pouce · côté gauche").distanceTo(m("Auriculaire · côté gauche")); }"""))
    n2 = len(demandes); X.traiter_reflexe("isole la main gauche", "isole la main gauche"); p.wait_for_function("__holo.objet.userData.piecesEclatees.some(m => !m.visible)"); print("main gauche isolée :", sorted(x.split(" · ")[0] for x in p.evaluate("() => __holo.objet.userData.piecesEclatees.filter(m => m.visible).map(m => m.userData.nomPiece)")), "| demandes à l'IA :", len(demandes) - n2)

    print("\n=== 5. Les armures et les modèles livrés")
    for k in ("mark2", "mark7"):
        p.evaluate("k => __holo.montrerObjet(k)", k); p.wait_for_function("k => __holo.objet?.userData.assetKey === k", arg=k); noms = p.evaluate(L)
        print(k, len(noms), "pièces, toutes différentes :", len(set(noms)) == len(noms), "| doigts :", sum(n.split(" · ")[0] in ("Pouce", "Index", "Majeur", "Annulaire", "Auriculaire") for n in noms), "|", [n for n in ("Masque", "Visière", "Mentonnière", "Coque de l'avant-bras · côté gauche") if n in noms])
        print("  la main gauche est bien à la gauche de l'armure, tournée vers nous :", p.evaluate("() => { const l = __holo.objet.userData.piecesEclatees, x = n => { const m = l.find(m => m.userData.nomPiece === n); m.geometry.computeBoundingBox(); return m.geometry.boundingBox.min.x; }; return x('Index · côté gauche') > x('Index · côté droit'); }"))
    for k in ("drone", "bras"):
        p.evaluate("k => __holo.montrerObjet(k)", k); p.wait_for_function("k => __holo.objet?.userData.assetKey === k", arg=k); noms = p.evaluate(L); print(k, len(noms), "pièces | sans vrai nom :", [n for n in noms if n.startswith(("Pièce", "Élément")) or "morceau" in n])
    print("demandes de plus :", len(demandes) - n, "| erreurs de la page :", erreurs)
sys.stdout.flush(); os._exit(0)

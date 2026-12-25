"""H.A.P.P.Y. 10.2 -- LA VIDÉO DE LA PRÉSENTATION

    « Fais la vidéo de ta présentation »      (ou Réglages › Audio › Vidéo de la présentation)

HAPPY rejoue « présente-toi » dans un navigateur invisible et le filme image par image : l'horloge de la page n'avance que d'un trentième de
seconde à la fois. La vidéo est donc parfaitement fluide, même sur un PC lent ; elle demande seulement quelques minutes de plus.

Le MP4 arrive dans Téléchargements. Rien n'est envoyé ni publié. La musique suit Réglages › Audio, ou la phrase :
    « Filme-toi avec Back in Black »     ton fichier du morceau, trouvé sur ce PC (happy_musique). Il est protégé : cette vidéo-là, « perso », se garde pour soi.
    « Filme-toi avec ton rock original » celle qu'on peut partager.      « Filme-toi sans musique » : pour ajouter un morceau ailleurs.
Spotify ne sert pas ici : il se laisse écouter, pas enregistrer.
"""
import base64
import os
import re
import subprocess
import tempfile
import threading
import time

import happy_montage as montage
import happy_musique

_core = None
adresse = ""                                           # http://127.0.0.1:port, donnée par happy_serveur
_etat = {"en_cours": False, "progression": 0.0, "message": "", "chemin": ""}
_verrou = threading.Lock()
_stop = threading.Event()
L, H, IPS = 1280, 720, 30
MUSIQUE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "sons", "atelier_rock.ogg")
VOLUME, VOLUME_BAS = 0.62, 0.16                        # la musique seule, puis sous sa voix (comme dans holo-presentation.js)
FORCE = 0.13                                           # la force moyenne du rock original : ton morceau est ramené au même niveau sous sa voix
FIN = 1.4                                              # secondes de fondu après la dernière étape

# L'horloge de la page devient la nôtre : __pas(ms) fait avancer minuteurs, animations et dessins, et rien ne bouge entre deux appels.
HORLOGE = """(() => {
  let T = 0, n = 1; const timers = new Map(), vus = new Map(); let rafs = [];
  const D0 = Date.now(); performance.now = () => T; Date.now = () => D0 + T;
  Object.defineProperty(document.timeline, "currentTime", { get: () => T });
  window.setTimeout = (f, ms = 0, ...a) => { timers.set(n, { t: T + Math.max(0, ms || 0), f, a }); return n++; };
  window.setInterval = (f, ms, ...a) => { timers.set(n, { t: T + ms, f, a, ms: Math.max(ms || 0, 4) }); return n++; };
  window.clearTimeout = window.clearInterval = i => timers.delete(i);
  let r = 1; window.requestAnimationFrame = f => { rafs.push([r, f]); return r++; }; window.cancelAnimationFrame = i => { rafs = rafs.filter(x => x[0] !== i); };
  window.EventSource = class { addEventListener() {} close() {} };
  window.__pas = dt => {
    T += dt;
    for (const [i, m] of [...timers].sort((a, b) => a[1].t - b[1].t)) if (m.t <= T && timers.has(i)) {
      if (m.ms) m.t = T + m.ms; else timers.delete(i);
      try { typeof m.f === "function" && m.f(...m.a); } catch (e) { console.error(e); }
    }
    const la = rafs; rafs = []; for (const [, f] of la) try { f(T); } catch (e) { console.error(e); }
    for (const a of document.getAnimations()) {
      if (!vus.has(a)) { vus.set(a, T); a.pause(); }
      const fin = a.effect.getComputedTiming().endTime, x = T - vus.get(a);
      if (x >= fin) a.finish(); else a.currentTime = x;
    }
  };
})()"""

FONDU = """ms => { const n = document.createElement("div"); n.style.cssText = "position:fixed;inset:0;z-index:99;background:#000"; document.body.append(n);
  n.animate([{ opacity: 0 }, { opacity: 1 }], { duration: ms, easing: "ease-in", fill: "forwards" }); }"""


def _dossier() -> str:
    d = os.path.join(os.path.expanduser("~"), "Downloads")
    if not os.path.isdir(d):
        d = os.path.join(__import__("happy_chemins").dossier_documents(), "Démos")
        os.makedirs(d, exist_ok=True)
    return d


def _navigateur(pw):
    """Edge, déjà dans Windows, avec la carte graphique ; sinon ce qui est installé."""
    args = ["--ignore-gpu-blocklist", "--enable-gpu", "--mute-audio"]
    if os.name == "nt":
        args.append("--use-angle=d3d11")
    elif hasattr(os, "geteuid") and os.geteuid() == 0:
        args += ["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"]
    chemin, erreur = os.environ.get("JARVIS_NAVIGATEUR_EXE"), None
    for options in ([{"executable_path": chemin}] if chemin else []) + [{"channel": "msedge"}, {"channel": "chrome"}, {}]:
        try:
            return pw.chromium.launch(headless=True, args=args, **options)
        except Exception as e:
            erreur = e
    raise RuntimeError(f"navigateur introuvable ({str(erreur)[:120]})")


def _preparer_voix(scene) -> list:
    """[{e, n, voix, duree}] : les étapes de la présentation et ce qu'il en dit, avec les mêmes durées que la vraie."""
    r, liste = [], scene.etapes()
    for n, e in enumerate(liste):
        if _stop.is_set():
            break
        chemin = scene._fabriquer_voix(e["dit"])
        parle = scene._duree_wav(chemin) if chemin else len(e["dit"]) / 15.0 + 0.6
        r.append({"e": e, "n": n, "voix": chemin, "duree": max(scene.DUREE_MINI.get(e["cle"], 3.6), parle + 0.45)})
        _dire("Je prépare ma voix…", 0.08 * (n + 1) / len(liste))
    return r


def _niveaux(chemin: str):
    """Sa voix, de 0 à 1, à chaque image : le noyau bat avec elle."""
    import numpy as np
    if not chemin:
        return np.zeros(1)
    a, taux = montage.lire_wav(chemin)
    k = max(1, taux // IPS)
    r = np.sqrt((a[:len(a) // k * k].reshape(-1, k) ** 2).mean(1))
    return r / max(1e-6, float(r.max()))


def _attendre(page, condition, delai: float, quoi: str):
    """Laisse la page travailler (chargements, cartes graphiques) sans filmer."""
    limite = time.time() + delai
    while not condition():
        if _stop.is_set():
            raise InterruptedError
        if time.time() > limite:
            raise RuntimeError(quoi)
        page.evaluate("() => __pas(16)")
        page.wait_for_timeout(20)


def _filmer(etapes: list, ouverture: float, atelier_vu: float, ecrire) -> list:
    """Joue la présentation et donne chaque image JPEG à `ecrire`. Renvoie [(seconde, voix)] pour la bande-son, et la durée."""
    from playwright.sync_api import sync_playwright
    dits, sons, images = set(), [], [0]
    total = ouverture + sum(x["duree"] for x in etapes) + FIN

    def reponse(route):
        """La page du film ne règle rien dans HAPPY : ses messages s'arrêtent ici."""
        if route.request.method != "POST":
            return route.continue_()
        m = re.search(r'"cle":"presentation_(prete|vue)"', route.request.post_data or "")
        if m:
            dits.add(m.group(1))
        route.fulfill(status=200, content_type="application/json", body="{}")

    with sync_playwright() as pw:
        nav = _navigateur(pw)
        try:
            page = nav.new_page(viewport={"width": L, "height": H}, device_scale_factor=1)
            page.set_default_timeout(60_000)
            page.add_init_script(HORLOGE)
            page.route("**/api/**", reponse)
            page.goto(adresse + "/hologramme.html")
            page.wait_for_function("() => window.__holo", polling=50)
            page.evaluate("() => { __holo.S.qualiteFixe = true; __holo.commande({cmd: 'presentation', acte: 'prepare'}); }")
            _attendre(page, lambda: "prete" in dits, 120, "l'atelier ne s'est pas chargé")
            cdp = page.context.new_cdp_session(page)

            def image(niveau=0.0):
                if _stop.is_set():
                    raise InterruptedError
                page.evaluate("([d, v]) => { __holo.PRESENTATION.niveau = v; __pas(d); }", [1000 / IPS, float(niveau)])
                ecrire(base64.b64decode(cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 92})["data"]))
                images[0] += 1
                if images[0] % 15 == 0:
                    _dire("Je me filme, image par image…", 0.1 + 0.85 * min(1.0, images[0] / IPS / total))

            page.evaluate("n => { __holo.commande({cmd: 'presentation', acte: 'debut', total: n, musique: ''}); }", len(etapes))
            for _ in range(round(ouverture * IPS)):
                image()
            for x in etapes:
                dits.discard("vue")
                page.evaluate("c => { __holo.commande(c); }", dict(x["e"], cmd="presentation", acte="etape", n=x["n"], duree=round(x["duree"], 2)))
                debut, niveaux, k, reste = images[0], _niveaux(x["voix"]), 0, round(x["duree"] * IPS)
                sons.append((debut / IPS + 0.12, x["voix"]))
                while k < reste:
                    i = k - 4                              # la voix part 0,12 s après l'image
                    image(niveaux[i] if 0 <= i < len(niveaux) else 0.0)
                    k += 1
                    if x["e"]["cle"] == "mark2" and k == 40:       # l'atelier : on ne filme la suite qu'une fois l'armure dessinée
                        _attendre(page, lambda: "vue" in dits, 90, "l'atelier ne s'est pas affiché")
                        reste = max(reste, k + round(atelier_vu * IPS))
            page.evaluate(FONDU, FIN * 900)                # au noir : la fin normale rouvrirait l'atelier et ses boutons
            for _ in range(round(FIN * IPS)):
                image()
        finally:
            nav.close()
    return sons, images[0] / IPS


def _choisir_musique(voulue: str = "") -> str:
    """Le fichier à mettre dans la vidéo, ou "" pour aucune. `voulue` (la phrase) passe avant le réglage. Sans fichier « Back in Black » : le rock original."""
    choix = voulue or happy_musique.choix()
    if choix == "aucune":
        return ""
    return (happy_musique.chercher(6.0) if choix == "auto" else "") or MUSIQUE


def _lire_musique(chemin: str, duree: float, ffmpeg: str):
    """Le début du morceau, en stéréo 48 kHz. Vide si ffmpeg ne sait pas le lire (fichier abîmé ou verrouillé)."""
    import numpy as np
    brut = subprocess.run([ffmpeg, "-loglevel", "error", "-t", f"{duree:.2f}", "-i", chemin, "-map", "0:a:0", "-f", "s16le", "-ac", "2", "-ar", str(montage.TA), "-"],
                          capture_output=True, **montage.options_processus()).stdout
    m = np.frombuffer(brut[:len(brut) // 4 * 4], "<i2").reshape(-1, 2).astype(np.float32) / 32768
    if chemin != MUSIQUE and len(m):
        m = m * min(3.0, FORCE / max(1e-4, float(np.sqrt((m ** 2).mean()))))
    return m


def bande_son(sons: list, duree: float, ffmpeg: str, musique: str = MUSIQUE):
    """Sa voix, et la musique (un fichier, ou "") qui s'efface dessous puis remonte. Stéréo, 48 kHz."""
    import numpy as np
    taux, n = montage.TA, int(duree * montage.TA)
    voix = np.zeros(n, np.float32)
    for t, chemin in sons:
        if not chemin:
            continue
        a = montage.reechantillonner(*montage.lire_wav(chemin))
        i = int(t * taux)
        voix[i:i + len(a)] += a[:max(0, n - i)]
    mix = np.repeat(voix[:, None], 2, 1)
    if musique and os.path.isfile(musique):
        m = _lire_musique(musique, duree, ffmpeg)
        if len(m):
            m = np.tile(m, (n // len(m) + 1, 1))[:n]
            # le volume, dix fois par dixième de seconde : il baisse vite, attend une demi-seconde de silence, puis remonte doucement
            pas = taux // 100
            fort = np.abs(voix[:n // pas * pas]).reshape(-1, pas).max(1) > 0.02
            v, silence, courbe = 0.0, 1.0, []
            for f in fort:
                silence = 0.0 if f else silence + 0.01
                cible = VOLUME_BAS if silence < 0.5 else VOLUME
                v += (cible - v) * (1 - np.exp(-0.01 / (0.12 if cible < v else 0.7)))
                courbe.append(v)
            volume = np.interp(np.arange(n), np.arange(len(courbe)) * pas, courbe)
            volume *= np.clip((duree - np.arange(n) / taux) / (FIN + 0.6), 0, 1)
            mix += m * volume[:, None].astype(np.float32)
    pic = float(np.abs(mix).max()) or 1.0
    return mix * min(1.0, 0.95 / pic)


def _fabriquer(sortie: str, musique: str = MUSIQUE) -> dict:
    import wave
    scene = _core._scene
    ffmpeg = montage.trouver_ffmpeg()
    if not ffmpeg:
        return {"ok": False, "message": "ffmpeg introuvable : installe le paquet « imageio-ffmpeg »."}
    etapes = _preparer_voix(scene)
    if _stop.is_set():
        raise InterruptedError
    with tempfile.TemporaryDirectory(prefix="happy_film_") as d:
        muet, son, erreurs = os.path.join(d, "image.mp4"), os.path.join(d, "son.wav"), os.path.join(d, "ffmpeg.txt")
        _dire("J'allume l'atelier…", 0.09)
        with open(erreurs, "wb") as journal:
            proc = subprocess.Popen([ffmpeg, "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(IPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                                     "-crf", "23", "-pix_fmt", "yuv420p", muet], stdin=subprocess.PIPE, stderr=journal, **montage.options_processus())
            try:
                sons, duree = _filmer(etapes, scene.OUVERTURE, scene.ATELIER_VU, proc.stdin.write)
                proc.stdin.close()
                code = proc.wait(timeout=180)
            except BaseException:
                proc.kill()
                proc.wait()
                raise
        if code:
            with open(erreurs, encoding="utf-8", errors="replace") as f:
                raise RuntimeError("ffmpeg a échoué : " + f.read().strip()[-200:])
        _dire("J'ajoute ma voix et la musique…", 0.96)
        mix = bande_son(sons, duree, ffmpeg, musique)
        with wave.open(son, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(montage.TA)
            w.writeframes((mix * 32767).astype("<i2").tobytes())
        partiel = sortie + ".part"
        r = subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", muet, "-i", son, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-metadata", "title=HAPPY se présente",
                            "-metadata", "comment=Voix générée par IA (HAPPY)", "-movflags", "+faststart", "-f", "mp4", partiel], capture_output=True, **montage.options_processus())
        if r.returncode:
            if os.path.exists(partiel):
                os.remove(partiel)
            raise RuntimeError("ffmpeg a échoué : " + r.stderr.decode("utf-8", "replace").strip()[-200:])
        os.replace(partiel, sortie)
    message = f"La vidéo de ma présentation est prête dans Téléchargements : {os.path.basename(sortie)}."
    if musique not in ("", MUSIQUE):
        message += " « Back in Black » est protégé : garde-la pour toi."
    return {"ok": True, "chemin": sortie, "message": message}


def _dire(message: str, progression: float):
    _etat.update(message=message, progression=round(progression, 3))


def lancer(voulue: str = "") -> dict:
    """En arrière-plan : tu peux continuer à te servir de HAPPY. `voulue` : la musique demandée dans la phrase (auto, originale, aucune), sinon le réglage."""
    nav = getattr(_core, "_navigateur", None)
    if nav is None or not nav.bibliotheque():
        return {"ok": False, "message": "Le navigateur invisible de HAPPY n'est pas installé : relance build_exe.bat pour l'ajouter."}
    if not adresse:
        return {"ok": False, "message": "L'interface de HAPPY doit être ouverte pour filmer la présentation."}
    if _core._scene.en_cours():
        return {"ok": False, "message": "La présentation est en cours : demande-moi la vidéo juste après."}
    if _etat["en_cours"]:
        return {"ok": False, "message": "Je suis déjà en train de filmer ma présentation."}
    musique = _choisir_musique(voulue)
    perso, manque = musique not in ("", MUSIQUE), musique == MUSIQUE and (voulue or happy_musique.choix()) == "auto"
    if perso:                                              # dit tout de suite, pas après cinq minutes de film
        ffmpeg = montage.trouver_ffmpeg()
        if ffmpeg and not len(_lire_musique(musique, 2.0, ffmpeg)):
            return {"ok": False, "message": f"Je n'arrive pas à lire {os.path.basename(musique)} : choisis un autre fichier dans Réglages › Audio › Musique de la présentation."}
    if manque and voulue:                                  # demandé dans la phrase : ne pas filmer autre chose à la place
        return {"ok": False, "message": "Je n'ai pas trouvé « Back in Black » sur ce PC, et Spotify ne se laisse pas enregistrer. Choisis ton fichier dans Réglages › Audio › Musique de la présentation, puis redemande-moi."}
    with _verrou:
        if _etat["en_cours"]:
            return {"ok": False, "message": "Je suis déjà en train de filmer ma présentation."}
        _stop.clear()
        _etat.update(en_cours=True, progression=0.0, message="Je prépare ma voix…", chemin="")

    def tache():
        ok = False
        try:
            r = _fabriquer(os.path.join(_dossier(), time.strftime(f"HAPPY_se_presente{'_perso' if perso else ''}_%Y-%m-%d_%Hh%Mm%S.mp4")), musique)
            message, ok = r["message"], r["ok"]
            _etat["chemin"] = r.get("chemin", "")
        except InterruptedError:
            message = "Vidéo annulée."
        except Exception as e:
            _core.logger.exception("Vidéo de la présentation impossible.")
            message = f"Vidéo de la présentation impossible : {str(e)[:200]}"
        _etat.update(en_cours=False, progression=1.0 if ok else 0.0, message=message)
        try:
            _core.notifier(("🎬 " if ok else "") + message, "info" if ok or _stop.is_set() else "alerte")
        except Exception:
            pass

    threading.Thread(target=tache, daemon=True, name="jarvis-film").start()
    message = "Je me filme en arrière-plan, compte quelques minutes. Je te préviens quand la vidéo est dans Téléchargements."
    if perso:
        message += " Elle sera sur « Back in Black »."
    elif manque:
        message += " Je n'ai pas trouvé ton fichier « Back in Black » : ce sera mon rock original."
    return {"ok": True, "message": message}


def annuler() -> dict:
    _stop.set()
    return {"ok": True, "message": "J'arrête la vidéo."}


def montrer() -> dict:
    """Ouvre la vidéo qui vient d'être faite, et elle seule."""
    if not os.path.isfile(_etat["chemin"]):
        return {"ok": False, "message": "La vidéo n'est plus là : refais-la."}
    import happy_os
    happy_os.ouvrir(_etat["chemin"])
    return {"ok": True, "message": "Voici la vidéo."}


def etat() -> dict:
    return {"en_cours": _etat["en_cours"], "progression": _etat["progression"], "message": _etat["message"], "fichier": os.path.basename(_etat["chemin"])}


# phrases déjà normalisées par happy_scene (minuscules, sans accents)
_FAIRE = r"(?:fais|fait|cree|prepare|enregistre|telecharge|exporte|filme|donne|genere|je veux|je peux avoir|(?:tu peux|j'aimerais que tu|je veux que tu) (?:me )?(?:faire|filmer|enregistrer|telecharger|creer|filmes?|enregistres?|fasses))(?: moi)?"
_BIB = r"(?:ba\w* (?:in|ine|un) bla\w*(?: (?:de |d')?ac ?dc)?|ac ?dc)"          # comme le micro l'entend : bac in black, back in blague…
_ROCK, _MUET = r"(?:rock(?: original)?|musique originale|originale)", r"sans (?:la |aucune )?musique"
_AVEC = r" (?:avec|sur|et mets)(?: (?:la|le|une|ta|ton))?(?: (?:musique|morceau|chanson|son))?(?: (?:de|d))?[ ']"
_RE_FILM = re.compile(rf"^(?:{_FAIRE} (?:(?:la|une|ta) )?(?:video (?:de|avec) (?:ta|la) presentation|(?:ta|la) presentation en video|video ou tu te presentes)"
                      rf"|(?:filme|enregistre|telecharge|exporte) ta presentation|filme toi(?: toi meme)?|(?:tu peux te filmer|(?:je veux|j'aimerais) que tu te filmes)(?: toi meme)?(?: en video)?)"
                      rf"(?:{_AVEC}(?:({_BIB})|({_ROCK}))| ({_MUET}))?$")


def traiter(n: str):
    m = _RE_FILM.match(n)
    if not m:
        return None
    return lancer("auto" if m[1] else "originale" if m[2] else "aucune" if m[3] else "")["message"]


def enregistrer(core):
    global _core
    _core = core

"""
H.A.P.P.Y. 6.7 -- LE STUDIO : un agent qui écrit les vidéos explicatives comme une petite équipe

Un seul appel à l'IA donne un scénario plat. Le studio fait travailler trois rôles, puis vérifie :

    1. SCÉNARISTE  : part d'une fiche de FAITS vrais sur HAPPY (rien d'inventé), choisit un FORMAT qui marche
                     sur les réseaux (accroche choc, 3 raisons, avant/après, tuto, le saviez-vous), écrit des
                     phrases courtes et orales, une accroche en 1re scène, des visuels variés ;
    2. CRITIQUE    : un AUTRE modèle (comme le conseil de modèles) note accroche, clarté, rythme, variété,
                     exactitude, et donne des corrections précises ;
    3. RÉVISION    : le scénariste corrige (2 tours au plus), on garde la meilleure version ;
    4. CONTRÔLES   : dans le CODE, pas dans un prompt : phrases trop longues, titre qui déborde, même visuel
                     deux fois de suite, pas assez de variété, chiffres absents de la fiche de faits, prénom…
                     Ce qui reste est corrigé automatiquement (raccourci) avant le rendu.

Le scénario final passe ensuite par happy_explication.valider (visuels connus, textes bornés), comme avant.
"""
import json
import re

_core = None

FAITS = [
    "HAPPY est un assistant personnel vocal en français qui tourne sur le PC Windows de l'utilisateur.",
    "Il est gratuit et libre (licence GNU AGPL v3).",
    "Il se réveille quand on dit son nom ; la transcription de la voix peut se faire sur le PC (Whisper).",
    "Il parle avec des voix naturelles installées sur le PC (Piper, Kokoro).",
    "Son cerveau principal est Groq (en ligne, gratuit), avec d'autres IA en secours (Gemini, Mistral, OpenRouter, NVIDIA, Cloudflare, Cohere…) et bientôt sa propre IA maison.",
    "Pour une tâche en plusieurs étapes, il propose un plan ; l'utilisateur valide ; il l'exécute étape par étape.",
    "Un plan réussi devient une compétence réutilisable.",
    "Le mode Travail : il agit, regarde le résultat, se corrige, et un deuxième modèle vérifie ; il demande avant toute action sur le PC.",
    "Le conseil de modèles : un modèle rédige, un autre critique, le premier corrige.",
    "Le Docteur PC mesure le disque, la mémoire, le démarrage, le Wi-Fi, le DNS et l'alimentation, propose des réparations vérifiées, crée un point de restauration et montre le gain avant/après.",
    "On peut poser des questions au Docteur PC : il répond à partir des mesures du PC, sans rien exécuter.",
    "Le mode révision crée des quiz et des cartes mémoire à partir des cours, avec répétition espacée.",
    "L'appli téléphone (iPhone, Android) permet de discuter, d'envoyer des photos, et de valider ses propositions par des notifications à boutons ; « Dis Siri, demande à HAPPY ».",
    "Il retrouve les conversations passées (« de quoi on a parlé mardi ? ») et garde une mémoire visible et modifiable.",
    "La vigie surveille ce qu'on lui demande (« si mon disque passe sous 20 Go ») et prévient.",
    "Il crée des mini-applis isolées (sans réseau) à la demande.",
    "L'hologramme affiche un globe 3D pilotable à la voix, à la souris ou aux mains.",
    "Rien d'irréversible (mail, publication, extinction) ne se fait sans le « oui » de l'utilisateur ; les protections sont dans le code, pas seulement dans un prompt.",
    "Les clés restent sur le PC ; les notifications vers le téléphone sont chiffrées de bout en bout.",
    "Il fabrique lui-même des vidéos de démonstration et des vidéos explicatives animées.",
]

FORMATS = {
    "accroche": "Accroche choc : une affirmation ou une question qui surprend, puis 3 à 4 scènes qui la prouvent, puis la conclusion.",
    "raisons": "3 raisons : « 3 raisons de… » annoncé dès l'accroche, une scène par raison (Raison 1, 2, 3), puis la conclusion.",
    "avant_apres": "Avant / après : le problème vécu (avant), la bascule, la solution (après) avec une scène « avant_apres », puis la conclusion.",
    "tuto": "Tuto express : « Comment… en 30 secondes », 3 à 4 étapes concrètes (Étape 1, 2, 3), puis le résultat.",
    "saviez_vous": "Le saviez-vous : un fait étonnant en accroche, l'explication en 3 scènes, puis la conclusion.",
}

_SCENARISTE = (
    "Tu es le scénariste de vidéos verticales de vulgarisation (TikTok, Reels) qui présentent HAPPY, un assistant personnel sur PC. "
    "Tu écris en français, en tutoyant, à l'oral : phrases COURTES (8 à 20 mots), concrètes, sans jargon, sans superlatifs creux "
    "(« révolutionnaire », « incroyable »), sans emoji.\n"
    "FORMAT : {format}\nSUJET : {sujet}\n\n"
    "FAITS AUTORISÉS (n'affirme rien d'autre sur HAPPY ; aucun chiffre qui n'est pas ici) :\n{faits}\n\n"
    "RÈGLES DU SCÉNARIO (JSON, tableau de 5 à 7 scènes, 30 à 50 secondes au total) :\n"
    "- scène 1 : visuel « accroche », params.texte = 3 à 6 mots qui arrêtent le pouce ; sa voix = la même idée en une phrase ;\n"
    "- chaque scène : {{\"etape\", \"titre\" (3 à 6 mots), \"cles\" (1 ou 2 mots EXACTS du titre), \"sous_titre\" (une phrase courte), "
    "\"couleur\" (bleu|rouge|vert|ambre|cyan), \"visuel\", \"params\", \"voix\"}} ;\n"
    "- jamais deux fois le même visuel de suite, au moins 4 visuels différents ;\n"
    "- dernière scène : visuel « liste » (le résumé en 3 ou 4 mots-actions) et une voix qui donne envie d'essayer ;\n"
    "- aucun prénom, aucune donnée personnelle.\n"
    "VISUELS :\n{visuels}\n"
    "Réponds UNIQUEMENT par le tableau JSON."
)

_CRITIQUE = (
    "Tu es le critique exigeant d'un studio de vidéos courtes. Voici le scénario (JSON) d'une vidéo verticale sur HAPPY, "
    "et la liste des FAITS autorisés.\nFAITS :\n{faits}\n\nSCÉNARIO :\n{scenario}\n\n"
    "Note de 0 à 10 : accroche (arrête-t-elle le pouce en 2 secondes ?), clarte, rythme (phrases courtes, orales), "
    "variete (visuels et titres), exactitude (rien en dehors des faits). Puis donne au plus 6 corrections PRÉCISES "
    "(« scène 2 : … »). Réponds UNIQUEMENT en JSON : {{\"notes\": {{\"accroche\": n, \"clarte\": n, \"rythme\": n, "
    "\"variete\": n, \"exactitude\": n}}, \"corrections\": [\"...\"]}}"
)

_REVISION = (
    "Corrige ce scénario selon les remarques, sans rien inventer en dehors des FAITS, en gardant les mêmes règles "
    "(JSON, 5 à 7 scènes, accroche en 1re scène, liste en dernière, visuels variés, phrases courtes).\n"
    "REMARQUES :\n{remarques}\n\nSCÉNARIO :\n{scenario}\n\nRéponds UNIQUEMENT par le tableau JSON corrigé."
)


def _json(texte: str, ouvrant="["):
    fermant = "]" if ouvrant == "[" else "}"
    m = re.search(re.escape(ouvrant) + r".*" + re.escape(fermant), texte or "", re.S)
    if not m:
        raise ValueError("réponse sans JSON")
    return json.loads(m.group(0))


def _appel(modele: str, contenu: str, description: str, max_tokens=3000, temperature=0.7) -> str:
    rep, _m = _core.creer_completion(modele, [{"role": "user", "content": contenu}], max_tokens=max_tokens,
                                     temperature=temperature, description=description)
    return (rep.choices[0].message.content or "").strip()


def _modele_critique() -> str:
    c = getattr(_core, "_conseil", None)
    try:
        return c.critique_modele() if c else _core.MODELE_IA
    except Exception:
        return _core.MODELE_IA


# ---------------------------------------------------------------- contrôles (dans le code)
_CHIFFRES_FAITS = set(re.findall(r"\d+", " ".join(FAITS)))


def controler(scenes: list) -> list:
    """Problèmes concrets d'un scénario déjà validé (happy_explication.valider). Liste de phrases, vide = parfait."""
    import happy_explication as E
    pb = []
    if not scenes:
        return ["aucune scène"]
    if scenes[0]["visuel"] not in ("accroche", "titre"):
        pb.append("scène 1 : il faut une accroche (visuel « accroche ») pour arrêter le pouce")
    if scenes[-1]["visuel"] != "liste":
        pb.append(f"scène {len(scenes)} : finir par un résumé (visuel « liste »)")
    voulu = 4 if len(scenes) <= 8 else 6
    if len({s["visuel"] for s in scenes if s["visuel"] != "chapitre"}) < min(voulu, len(scenes)):
        pb.append(f"pas assez de variété : au moins {voulu} visuels différents")
    prenom = (getattr(_core, "prenom_utilisateur", lambda: "")() or "").strip().lower() if _core else ""
    for i, s in enumerate(scenes, 1):
        if s["visuel"] == "chapitre":
            continue
        if i > 1 and s["visuel"] == scenes[i - 2]["visuel"]:
            pb.append(f"scène {i} : même visuel que la scène précédente ({s['visuel']})")
        n = len(s["voix"].split())
        if n > 24:
            pb.append(f"scène {i} : voix trop longue ({n} mots, 24 au plus)")
        if n < 5:
            pb.append(f"scène {i} : voix trop courte ({n} mots)")
        if len(s["titre"].split()) > 7:
            pb.append(f"scène {i} : titre trop long (7 mots au plus)")
        if E.lignes_titre(s["titre"]) > 2:
            pb.append(f"scène {i} : le titre déborde (plus de 2 lignes à l'écran)")
        for nb in re.findall(r"\d+", s["voix"] + " " + s["titre"]):
            if nb not in _CHIFFRES_FAITS:                       # chiffres DITS ou ÉCRITS (ceux des illustrations sont décoratifs)
                pb.append(f"scène {i} : le chiffre « {nb} » n'est pas dans les faits")
                break
        if prenom and prenom in json.dumps(s, ensure_ascii=False).lower():
            pb.append(f"scène {i} : contient ton prénom")
    return pb


def reparer(scenes: list) -> list:
    """Dernier recours, sans IA : raccourcit, évite les doublons de visuel, assure accroche et résumé."""
    import happy_explication as E
    out = []
    for i, s in enumerate(scenes):
        s = dict(s)
        mots = s["voix"].split()
        if len(mots) > 24:
            coupe = " ".join(mots[:24])
            fin = max(coupe.rfind("."), coupe.rfind(","), coupe.rfind(" et "))
            s["voix"] = (coupe[:fin] if fin > 40 else coupe).rstrip(" ,") + "."
        while E.lignes_titre(s["titre"]) > 2 and len(s["titre"].split()) > 2:
            s["titre"] = " ".join(s["titre"].split()[:-1])
        s["cles"] = [c for c in s["cles"] if c.lower() in s["titre"].lower()]
        if out and s["visuel"] == out[-1]["visuel"] and s["visuel"] not in ("liste", "chapitre"):
            s["visuel"], s["params"] = "titre", {"texte": s["titre"][:16].upper(), "ligne": s["sous_titre"][:50]}
        out.append(s)
    return E.valider(out)


# ---------------------------------------------------------------- l'agent
def ecrire(sujet: str, format_: str = "auto", progression=None) -> dict:
    """Scénario écrit, critiqué, révisé, contrôlé. Renvoie {"scenes", "rapport"} ; lève une exception si rien d'utilisable."""
    import happy_explication as E
    prog = progression or (lambda m: None)
    sujet = re.sub(r"\s+", " ", str(sujet or "")).strip()[:200] or "présenter HAPPY à quelqu'un qui ne le connaît pas"
    if format_ not in FORMATS:
        format_ = "accroche" if "?" not in sujet else "saviez_vous"
    faits = "\n".join("- " + f for f in FAITS)
    visuels = "\n".join(f"- {k} : {v}" for k, v in E.VISUELS.items())
    redacteur, critique = _core.MODELE_IA, _modele_critique()
    rapport = {"format": format_, "redacteur": redacteur, "critique": critique, "tours": []}
    prog("Le scénariste écrit…")
    brut = _appel(redacteur, _SCENARISTE.format(format=FORMATS[format_], sujet=sujet, faits=faits, visuels=visuels),
                  "Studio : scénario")
    scenes = E.valider(_json(brut))
    meilleur, meilleure_note = scenes, -1.0
    for tour in range(2):
        prog(f"Le critique relit (tour {tour + 1})…")
        problemes = controler(scenes)
        try:
            avis = _json(_appel(critique, _CRITIQUE.format(faits=faits, scenario=json.dumps(scenes, ensure_ascii=False)),
                                "Studio : critique", max_tokens=1200, temperature=0.2), "{")
            notes = {k: float(v) for k, v in (avis.get("notes") or {}).items() if isinstance(v, (int, float))}
            corrections = [str(c)[:240] for c in (avis.get("corrections") or [])][:6]
        except Exception:
            notes, corrections = {}, []
        note = (sum(notes.values()) / len(notes)) if notes else 0.0
        note -= 0.5 * len(problemes)                        # un problème mesuré coûte plus qu'un avis
        rapport["tours"].append({"note": round(note, 1), "notes": notes, "problemes": problemes, "corrections": corrections})
        if note > meilleure_note:
            meilleur, meilleure_note = scenes, note
        if not problemes and (not notes or min(notes.values()) >= 8):
            break
        prog(f"Le scénariste corrige (tour {tour + 1})…")
        try:
            brut = _appel(redacteur, _REVISION.format(remarques="\n".join(f"- {r}" for r in problemes + corrections) or "- resserre le rythme",
                                                      scenario=json.dumps(scenes, ensure_ascii=False)), "Studio : révision")
            scenes = E.valider(_json(brut))
        except Exception:
            break
    else:
        if not controler(scenes):
            meilleur = scenes
    final = reparer(meilleur)
    rapport["note"] = round(meilleure_note, 1)
    rapport["problemes_restants"] = controler(final)
    return {"scenes": final, "rapport": rapport}


# ---------------------------------------------------------------- vidéos longues : plan, puis chapitre par chapitre
CHAPITRES = {"moyenne": 4, "longue": 6}

_PLAN = (
    "Tu prépares le PLAN d'une vidéo verticale de vulgarisation en français ({duree}) sur HAPPY, un assistant personnel sur PC. "
    "SUJET : {sujet}\nFORMAT : {format}\nFAITS AUTORISÉS (rien d'autre, aucun chiffre hors de cette liste) :\n{faits}\n\n"
    "Réponds UNIQUEMENT en JSON : {{\"accroche\": \"3 à 6 mots qui arrêtent le pouce\", \"accroche_voix\": \"une phrase\", "
    "\"chapitres\": [{{\"titre\": \"2 à 4 mots\", \"idee\": \"ce que montre le chapitre, en une phrase\"}}] (exactement {n}), "
    "\"resume\": [\"3 ou 4 mots-actions\"], \"resume_voix\": \"une phrase qui donne envie d'essayer\"}}. Tutoie, pas de prénom."
)

_CHAPITRE = (
    "Tu écris le chapitre {num}/{total} « {titre} » d'une vidéo verticale de vulgarisation sur HAPPY (assistant personnel sur PC), "
    "en français, en tutoyant. Idée du chapitre : {idee}\nFAITS AUTORISÉS (rien d'autre, aucun chiffre hors de cette liste) :\n{faits}\n\n"
    "Écris 2 ou 3 scènes (JSON, tableau). Chaque scène : {{\"etape\": \"Chapitre {num}\", \"titre\" (3 à 6 mots), \"cles\" (1 ou 2 mots EXACTS du titre), "
    "\"sous_titre\", \"couleur\" (bleu|rouge|vert|ambre|cyan), \"visuel\", \"params\", \"voix\" (8 à 20 mots, oral)}}. "
    "Visuels différents d'une scène à l'autre, et différents de ceux déjà utilisés juste avant : {deja}. "
    "N'utilise pas les visuels accroche, liste, chapitre.\nVISUELS :\n{visuels}\nRéponds UNIQUEMENT par le tableau JSON."
)


def _chapitre(num, total, titre, idee, faits, visuels, deja, redacteur, critique, prog) -> list:
    import happy_explication as E
    prog(f"Chapitre {num}/{total} : le scénariste écrit…")
    scenes = E.valider(_json(_appel(redacteur, _CHAPITRE.format(num=num, total=total, titre=titre, idee=idee, faits=faits,
                                                                visuels=visuels, deja=", ".join(deja) or "aucun"), "Studio : chapitre")))
    scenes = [s for s in scenes if s["visuel"] not in ("accroche", "liste", "chapitre")][:3] or scenes[:1]
    pb = [p for p in controler(scenes) if "résumé" not in p and "accroche" not in p and "variété" not in p]
    try:
        prog(f"Chapitre {num}/{total} : le critique relit…")
        avis = _json(_appel(critique, _CRITIQUE.format(faits=faits, scenario=json.dumps(scenes, ensure_ascii=False)),
                            "Studio : critique de chapitre", max_tokens=900, temperature=0.2), "{")
        notes = [float(v) for v in (avis.get("notes") or {}).values() if isinstance(v, (int, float))]
        corrections = [str(c)[:240] for c in (avis.get("corrections") or [])][:5]
    except Exception:
        notes, corrections = [], []
    if pb or (notes and min(notes) < 7):
        prog(f"Chapitre {num}/{total} : le scénariste corrige…")
        try:
            rev = E.valider(_json(_appel(redacteur, _REVISION.format(remarques="\n".join(f"- {r}" for r in pb + corrections),
                                                                     scenario=json.dumps(scenes, ensure_ascii=False))
                                         + "\n(Ici c'est UN chapitre : 2 ou 3 scènes, sans accroche ni liste.)", "Studio : révision de chapitre")))
            rev = [s for s in rev if s["visuel"] not in ("accroche", "liste", "chapitre")][:3]
            if rev:
                scenes = rev
        except Exception:
            pass
    return scenes, (sum(notes) / len(notes) if notes else None)


def ecrire_long(sujet: str, format_: str, duree: str, progression=None) -> dict:
    """Vidéo moyenne ou longue : PLAN (accroche, chapitres, résumé), puis chaque chapitre écrit, critiqué et corrigé à part."""
    import happy_explication as E
    prog = progression or (lambda m: None)
    n = CHAPITRES.get(duree, 4)
    sujet = re.sub(r"\s+", " ", str(sujet or "")).strip()[:200] or "présenter HAPPY à quelqu'un qui ne le connaît pas"
    if format_ not in FORMATS:
        format_ = "accroche"
    faits = "\n".join("- " + f for f in FAITS)
    visuels = "\n".join(f"- {k} : {v}" for k, v in E.VISUELS.items() if k not in ("chapitre",))
    redacteur, critique = _core.MODELE_IA, _modele_critique()
    prog("Le scénariste fait le plan…")
    plan = _json(_appel(redacteur, _PLAN.format(duree=E.DUREES.get(duree, ""), sujet=sujet, format=FORMATS[format_], faits=faits, n=n),
                        "Studio : plan", max_tokens=1500), "{")
    chapitres = [c for c in (plan.get("chapitres") or []) if isinstance(c, dict) and str(c.get("titre", "")).strip()][:n]
    if len(chapitres) < 2:
        raise ValueError("plan inutilisable")
    total = len(chapitres)
    scenes = [{"etape": "", "titre": str(plan.get("accroche") or "HAPPY")[:60], "cles": [], "couleur": "cyan", "visuel": "accroche",
               "sous_titre": f"{total} chapitres", "params": {"texte": str(plan.get("accroche") or "HAPPY")[:48]},
               "voix": str(plan.get("accroche_voix") or plan.get("accroche") or "Voici HAPPY.")[:260]}]
    notes, couleurs = [], ["bleu", "ambre", "vert", "cyan", "rouge", "bleu"]
    for i, c in enumerate(chapitres, 1):
        titre = str(c.get("titre"))[:40]
        scenes.append({"etape": "", "titre": titre, "cles": [], "couleur": couleurs[(i - 1) % 6], "visuel": "chapitre", "sous_titre": "",
                       "params": {"numero": i, "total": total, "titre": titre}, "voix": f"Chapitre {i} : {titre}."})
        deja = [s["visuel"] for s in scenes[-4:] if s["visuel"] != "chapitre"]
        try:
            sc, note = _chapitre(i, total, titre, str(c.get("idee", ""))[:240], faits, visuels, deja, redacteur, critique, prog)
        except Exception as e:
            _core.logger.warning("Studio : chapitre %d inutilisable (%s).", i, e)
            sc, note = [], None
        if not sc:                                     # chapitre raté : une scène simple, honnête, plutôt qu'un trou
            sc = E.valider([{"etape": f"Chapitre {i}", "titre": titre, "visuel": "titre", "couleur": couleurs[(i - 1) % 6],
                             "params": {"texte": titre[:16].upper(), "ligne": str(c.get("idee", ""))[:50]}, "voix": f"Chapitre {i}, {titre} : {str(c.get('idee') or titre)}"[:200]}])
        if note is not None:
            notes.append(note)
        scenes += sc
    items = [str(x)[:40] for x in (plan.get("resume") or []) if str(x).strip()][:4] or [c["titre"] for c in chapitres][:4]
    scenes.append({"etape": "En résumé", "titre": "HAPPY, en résumé", "cles": ["résumé"], "couleur": "vert", "visuel": "liste",
                   "sous_titre": "À toi de l'essayer", "params": {"titre": "HAPPY", "items": items},
                   "voix": str(plan.get("resume_voix") or "Ça, c'est HAPPY. À toi de l'essayer.")[:260]})
    final = reparer(E.valider(scenes))
    note = round(sum(notes) / len(notes) - 0.5 * len(controler(final)), 1) if notes else None
    return {"scenes": final, "rapport": {"format": format_, "duree": duree, "redacteur": redacteur, "critique": critique,
                                         "chapitres": total, "tours": [{"note": n_} for n_ in notes], "note": note,
                                         "problemes_restants": controler(final)}}


def enregistrer(core):
    global _core
    _core = core

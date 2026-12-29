import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.4 (audit, points 1 et 2) : un fichier refusé n'est pas un fichier vide, un fichier abîmé est mis de côté, config.json se retrouve.
import builtins, json, os, subprocess, sys, tempfile, time
MAISON = os.environ.get("AUDIT_MAISON") or tempfile.mkdtemp(prefix="home_audit_donnees_")
os.environ["HOME"] = os.environ["USERPROFILE"] = MAISON
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
DONNEES = os.path.join(MAISON, ".happy")
vrai_open, REFUSES = builtins.open, set(filter(None, os.environ.get("AUDIT_REFUSES", "").split(",")))


def ouvrir(p, m="r", *a, **k):
    """Windows : un antivirus ou une synchronisation tient le fichier. La lecture est refusée, le remplacement marche."""
    if "r" in m and isinstance(p, (str, os.PathLike)) and os.path.basename(str(p)) in REFUSES:
        raise PermissionError(13, "fichier utilisé ailleurs", str(p))
    return vrai_open(p, m, *a, **k)


builtins.open = ouvrir


def verifie(nom, vrai):
    print("  ", "ok  " if vrai else "FAUX", nom)


def lu(nom):
    with vrai_open(os.path.join(DONNEES, nom), encoding="utf-8") as f:
        return json.load(f)


def poser(nom, contenu):
    os.makedirs(os.path.dirname(os.path.join(DONNEES, nom)), exist_ok=True)
    with vrai_open(os.path.join(DONNEES, nom), "w", encoding="utf-8") as f:
        f.write(contenu if isinstance(contenu, str) else json.dumps(contenu, ensure_ascii=False))


def de_cote(nom):
    dossier, base = os.path.split(os.path.join(DONNEES, nom))
    return [os.path.join(dossier, f) for f in os.listdir(dossier) if f.startswith(base + ".abime-")]


def relance(code, refuses=""):
    """Un vrai démarrage de HAPPY dans le même dossier d'essai, puis `code`. Renvoie ce qu'il a écrit."""
    prog = f"import runpy, sys; sys.argv = ['x', 'demarrage']; g = runpy.run_path({os.path.abspath(__file__)!r}); globals().update(g)\n{code}\nimport os; sys.stdout.flush(); os._exit(0)"
    r = subprocess.run([sys.executable, "-c", prog], capture_output=True, text=True, encoding="utf-8", timeout=120,
                       env={**os.environ, "AUDIT_MAISON": MAISON, "AUDIT_REFUSES": refuses})
    return r.stdout.strip() or "(rien) " + r.stderr[-300:]


def tente(f):
    """Ce que HAPPY répond, ou le texte de l'erreur."""
    try:
        return str(f())
    except Exception as e:
        return str(e)


import happy as j

if len(sys.argv) < 2:
    import happy_memoire as S, happy_outils as O, happy_profils as P, happy_quotidien as Q, happy_routines as R
    import happy_applis, happy_auto, happy_competences, happy_disque as D, happy_focus, happy_mobile, happy_permissions, happy_projets, happy_revision, happy_whatsapp
    avis = []
    j.parler = lambda *a, **k: None
    D.PAUSE_S = 0.02
    D.brancher(avis.append)

    print("=== 1) lecture refusée : rien n'est écrit, et HAPPY le dit")
    for x in ("j'habite à Lyon", "mon chat s'appelle Pixel", "je suis allergique aux noix"):
        S.retenir(x)
    for i in range(3):
        O.ajouter_tache(f"tâche {i}"); O.ajouter_note(f"note {i}"); O.ajouter_evenement(f"rdv {i}", "demain à 14h"); Q.courses_ajouter([f"article {i}"])
        happy_whatsapp.enregistrer_contact(f"Ami {i}", f"06 12 34 56 7{i}")
    P.creer("Léa")
    poser("routines.json", {"travail": {"nom": "Travail", "etapes": []}, "soir": {"nom": "Soir", "etapes": []}})
    ESSAIS = {
        "souvenirs.json": lambda: S.retenir("j'aime les pâtes"), "taches.json": lambda: O.ajouter_tache("pain"),
        "notes.json": lambda: O.ajouter_note("x"), "agenda.json": lambda: O.ajouter_evenement("coiffeur", "demain à 10h"),
        "courses.json": lambda: Q.courses_ajouter(["lait"]), "contacts_whatsapp.json": lambda: happy_whatsapp.enregistrer_contact("Zoé", "0612345699"),
        "profils.json": lambda: P.creer("Tom"), "routines.json": lambda: R._ecrire({**R._lire(), "neuf": {}})}
    for nom, essai in ESSAIS.items():
        avant = lu(nom)
        REFUSES.add(nom); S._CACHE_SOUVENIRS.update(chemin=None, signature=None, donnees=None)
        r = tente(essai)
        REFUSES.discard(nom)
        verifie(f"{nom} : intact, et la réponse le dit", lu(nom) == avant and "rien enregistré" in r)
        time.sleep(0.01); tente(essai)
        verifie(f"{nom} : l'essai suivant marche", lu(nom) != avant)
    REFUSES.add("courses.json"); r = j.demander_a_lia("ajoute du café à la liste de courses"); tel = j.repondre_a_distance("ajoute du thé à la liste de courses", []); REFUSES.clear()
    verifie("dit par HAPPY, sur le PC et au téléphone, sans passer par l'IA", all("ta liste de courses" in x and "rien enregistré" in x for x in (r, tel)))

    print("=== 2) refus très court : HAPPY réessaie tout seul")
    coups = [0]
    def bref(p, m="r", *a, **k):
        if "r" in m and str(p).endswith("taches.json"):
            coups[0] += 1
            if coups[0] < 3:
                raise PermissionError(13, "occupé", str(p))
        return vrai_open(p, m, *a, **k)
    time.sleep(2.1)
    builtins.open = bref; n = len(lu("taches.json")); O.ajouter_tache("payer le loyer"); builtins.open = ouvrir
    verifie("la tâche est ajoutée aux autres", len(lu("taches.json")) == n + 1)

    print("=== 3) fichier abîmé : mis de côté, jamais écrasé")
    for nom, essai in ESSAIS.items():
        poser(nom, '[{"texte": "tout mon trav'); S._CACHE_SOUVENIRS.update(chemin=None, signature=None, donnees=None); avis.clear(); D._dits.clear()
        tente(essai)
        garde = de_cote(nom)
        verifie(f"{nom} : gardé à côté, et signalé", len(garde) == 1 and vrai_open(garde[0], encoding="utf-8").read() == '[{"texte": "tout mon trav' and any(".abime-" in a for a in avis))
    poser("notes.json", "{cassé"); O.ajouter_note("encore"); verifie("un deuxième fichier abîmé ne remplace pas le premier", len(de_cote("notes.json")) == 2)

    print("=== 4) les autres fichiers lus puis réécrits")
    AUTRES = {
        "revision.json": (happy_revision, [{"id": "p1", "titre": "x"}], lambda: happy_revision._sauver(happy_revision.paquets() + [{"id": "p2"}])),
        "projets.json": (happy_projets, [{"id": "a", "nom": "a", "chemin": "/a"}], lambda: happy_projets._ecrire(happy_projets._lire() + [{"id": "b", "chemin": "/b"}])),
        "automatisations.json": (happy_auto, {"regles": [{"id": "1"}]}, lambda: happy_auto._ecrire({**happy_auto._lire(), "telephone": "x"})),
        "concentration.json": (happy_focus, [{"date": "2099-01-01", "minutes": 5}], lambda: happy_focus._noter(10, "maths")),
        "competences.json": (happy_competences, [], lambda: happy_competences._sauver(happy_competences.lister() + [{"id": "z"}])),
        "applis/applis.json": (happy_applis, [{"id": "abcdef"}], lambda: happy_applis._sauver_liste(happy_applis.liste() + [{"id": "abcde0"}])),
        "permissions.json": (happy_permissions, {"version": 1, "denied": [{"role": "owner", "tool": "x"}], "grants": [], "temporary": []},
                             lambda: happy_permissions._save(happy_permissions._load()))}
    for nom, (module, depart, essai) in AUTRES.items():
        module._core = j if hasattr(module, "_core") else None
        poser(nom, depart); REFUSES.add(os.path.basename(nom)); tente(essai); REFUSES.clear()
        verifie(f"{nom} : intact après un refus", lu(nom) == depart)
        poser(nom, "{cassé"); tente(essai)
        verifie(f"{nom} : abîmé, mis de côté", len(de_cote(nom)) == 1)

    print("=== 5) discussions et téléphones reliés, gardés en mémoire")
    chats = {"tel1": [{"id": "aaa", "titre": "vacances", "cree": 1, "maj": 1, "messages": []}]}
    poser("chats_telephone.json", chats); REFUSES.add("chats_telephone.json")
    c = happy_mobile.Conversations(); neuf = c.creer("tel1", "courses")
    verifie("refusées au démarrage : le fichier n'est pas remplacé", lu("chats_telephone.json") == chats)
    REFUSES.clear(); c.ajouter("tel1", neuf["id"], "toi", "bonjour")
    verifie("dès qu'il se relit : l'ancienne et la nouvelle discussion", sorted(x["titre"] for x in lu("chats_telephone.json")["tel1"]) == ["courses", "vacances"])
    poser("appareils.json", []); a = happy_mobile.Appareils(); jeton = a.creer("Téléphone", "1.2.3.4", "x"); avant = lu("appareils.json")
    REFUSES.add("appareils.json"); b = happy_mobile.Appareils(); refuse = b.verifier(jeton); REFUSES.clear()
    verifie("un téléphone relié le reste après un démarrage refusé", refuse is None and (b.verifier(jeton) or {}).get("nom") == "Téléphone" and lu("appareils.json")[0]["hash"] == avant[0]["hash"])
    poser("chats_telephone.json", "{cassé"); happy_mobile.Conversations().creer("tel1", "neuve"); verifie("discussions abîmées : mises de côté", len(de_cote("chats_telephone.json")) == 1)

    print("=== 6) un profil qu'on ne peut pas lire n'emprunte pas les souvenirs d'un autre")
    P.creer("Léa"); lea = next(p["id"] for p in P.tous() if p["nom"] == "Léa"); P.activer(lea); avant = lu("souvenirs.json")
    REFUSES.add("profils.json"); r = tente(lambda: S.retenir("Léa adore le judo")); getattr(P, "_dernier", {}).clear(); r2 = tente(lambda: S.retenir("Léa aime le vélo")); REFUSES.clear()
    verifie("les souvenirs du profil principal ne bougent pas", lu("souvenirs.json") == avant)
    verifie("le profil actif connu continue de servir", any("judo" in s["texte"] for s in lu(f"profils/{lea}/souvenirs.json")))
    P.activer(P.PRINCIPAL)

    print("=== 7) config.json")
    j.CONFIG["prenom_utilisateur"] = "Camille"; j.CONFIG["cle_api_groq"] = "gsk_fausse_cle_de_test"; j.sauvegarder_config()
    copies = [os.path.join(d, f) for d, _s, fs in os.walk(DONNEES) for f in fs if f != "coffre.json" and "gsk_fausse_cle_de_test" in vrai_open(os.path.join(d, f), encoding="utf-8", errors="replace").read()]
    verifie("la clé n'est écrite en clair nulle part", copies == [])
    vu = relance("j.CONFIG['ville_defaut'] = 'Brest'; j.sauvegarder_config(); print(j.CONFIG['prenom_utilisateur'])", refuses="config.json")
    verifie("refusé au démarrage : réglages repris, fichier intact", vu == "Camille" and lu("config.json")["prenom_utilisateur"] == "Camille")
    poser("config.json", '{"prenom_utilisateur": "Cam')
    vu = relance("import happy_disque as D; a = []; D.brancher(a.append); j.sauvegarder_config(); print(j.CONFIG['prenom_utilisateur'], '|', bool(j.CONFIG['cle_api_groq']), '|', ' '.join(a))")
    verifie("abîmé : la dernière version valide est reprise, clé comprise", vu.startswith("Camille | True"))
    verifie("abîmé : dit au démarrage", "mis de côté" in vu and "derniers réglages" in vu)
    verifie("abîmé : gardé à côté", len(de_cote("config.json")) == 1 and lu("config.json")["prenom_utilisateur"] == "Camille")
    import happy_sauvegarde
    happy_sauvegarde._core = j
    dedans = [rel for _c, rel in happy_sauvegarde._fichiers()]
    verifie("les fichiers abîmés et la copie ne partent pas dans les sauvegardes", "taches.json" in dedans and not [r for r in dedans if ".abime-" in r or "derniere" in r])

    print("=== 8) la conversation")
    poser("memoire.json", [{"role": "user", "content": "bonjour hier"}])
    relance("j.historique_conversation.append({'role': 'user', 'content': 'bonjour'}); j.sauvegarder_memoire()", refuses="memoire.json")
    verifie("refusée au démarrage : l'ancienne reste", [m["content"] for m in lu("memoire.json")] == ["bonjour hier"])
    poser("memoire.json", "[{cassé"); relance("j.historique_conversation.append({'role': 'user', 'content': 'bonjour'}); j.sauvegarder_memoire()")
    verifie("abîmée : mise de côté", len(de_cote("memoire.json")) == 1)
    print("=== 9) une écriture coupée ne laisse rien à moitié")
    try:
        O._ecrire("notes.json", [{"texte": object()}])
    except TypeError:
        pass
    verifie("le fichier est entier et aucun reste ne traîne", isinstance(lu("notes.json"), list) and not [f for f in os.listdir(DONNEES) if f.endswith(".tmp")])
    sys.stdout.flush()
    os._exit(0)

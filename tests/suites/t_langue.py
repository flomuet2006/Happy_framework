import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.2 : HAPPY dans une autre langue. Tous les textes du code sont relevés sans rien exécuter (outils/textes.py) : chacun a sa
# traduction dans web/langues/<langue>.json, ou une raison de ne pas en avoir dans tests/outils/langue_hors.txt. Puis les règles
# (dates, nombres, pluriels), le choix de la langue, la consigne donnée à l'IA et la voix. La page elle-même : t_langue_page.
import sys, os, re, glob, json, time
os.environ["HOME"] = os.path.abspath("home_langue_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))
from outils import textes as T
import happy as j
import happy_langue as L

CATALOGUES = {}
for f in sorted(glob.glob(os.path.join(RACINE, "web", "langues", "*.json"))):
    with open(f, encoding="utf-8") as g:
        CATALOGUES[os.path.basename(f)[:-5]] = json.load(g)


def ecartes():
    """langue_hors.txt : (fichiers entiers, textes exacts, débuts de longs textes)."""
    fichiers, exacts, debuts, section = set(), set(), [], ""
    with open(os.path.join(RACINE, "tests", "outils", "langue_hors.txt"), encoding="utf-8") as f:
        for ligne in f.read().split("\n"):
            m = re.match(r"\[(fichiers|ia|commandes|technique|noms|portfolio|video|developpement)\] ", ligne)
            if m:
                section = m.group(1)
            elif ligne and not ligne.startswith("# "):
                if section == "fichiers":
                    fichiers.add(ligne)
                elif ligne.endswith("…") and len(ligne) > 60:
                    debuts.append(ligne[:-1])
                else:
                    exacts.add(ligne)
    return fichiers, exacts, tuple(debuts)


FICHIERS, EXACTS, DEBUTS = ecartes()


def releve():
    """Les textes du PC et du téléphone (pages, scripts, styles), puis ceux du serveur."""
    for motif, lire in (("*.html", T.page), ("*.js", T.script), ("*.css", T.style)):
        for f in sorted(glob.glob(os.path.join(RACINE, "web", motif)) + glob.glob(os.path.join(RACINE, "web", "m", motif))):
            if ".min." not in f and not f.endswith("portrait-visage.js"):
                yield from lire(os.path.relpath(f, RACINE).replace(os.sep, "/"))
    for f in sorted(glob.glob(os.path.join(RACINE, "*.py"))):
        if os.path.basename(f) not in FICHIERS:
            yield from T.python(os.path.basename(f))


print("=== 1. Chaque texte du code a sa traduction, ou une raison de ne pas en avoir")
oublis, vus = {}, set()
for t in releve():
    vus.add(t.cle)
    if t.cle in EXACTS or t.cle.startswith(DEBUTS):
        continue
    manque = [code for code, cat in CATALOGUES.items() if t.cle not in cat["textes"]]
    if manque:
        oublis.setdefault(t.cle, f"{t.fichier}, ligne {t.ligne} ({', '.join(manque)})")
for cle, ou in list(oublis.items())[:30]:
    print(f"  TEXTE SANS TRADUCTION {ou} : {cle[:160]}")
if oublis:
    print("  -> ajoute sa traduction dans web/langues/<langue>.json. S'il n'est jamais montré à l'utilisateur, ajoute-le à"
          " tests/outils/langue_hors.txt, sous la bonne raison.")
print("langues :", ", ".join(CATALOGUES), "| des milliers de textes relevés :", len(vus) > 5000, "| tous traduits :", not oublis)

print("\n=== 2. Un texte nouveau ne passe pas inaperçu")
source = """toast("Le four est encore chaud", "info"); if (etat === "four chaud") allumer("four-1");
el.innerHTML = `<b title="Couper le gaz">${n} plat${n > 1 ? "s" : ""} au four</b><i class="gaz ${etat}"></i>`;
el.textContent = pret ? "Ajouter du sel" : "sel";"""
print("page    :", [t.cle for t in T.script("essai.js", source)])
source = 'def f(n):\n    """Une explication pour qui lit le code."""\n    if etat == "four chaud":\n        parler(f"Il reste {n} minute{\'s\' if n > 1 else \'\'} de cuisson.")\n    return {"message": "Four éteint."}\n'
nouveaux = [t.cle for t in T.python("essai.py", source)]
print("serveur :", nouveaux, "| refusés sans traduction :", all(c not in CATALOGUES["en"]["textes"] and c not in EXACTS for c in nouveaux))

print("\n=== 3. Les catalogues sont complets et bien formés")
for code, cat in CATALOGUES.items():
    problemes = []
    for cle, vers in cat["textes"].items():
        trous, gardes = set(re.findall(r"\{(\d+)\}", cle)), set(re.findall(r"\{(\d+)[|}]", vers))
        if gardes - trous:
            problemes.append(f"trou inconnu : {cle} -> {vers}")
        # le seul trou que la traduction peut oublier : le « s » du pluriel français, collé à un mot
        if any(not re.search(r"[^\W\d_]\{%s\}" % i, cle) for i in trous - gardes):
            problemes.append(f"trou perdu : {cle} -> {vers}")
        if re.search(r"\{\d", re.sub(r"\{\d+(\|[^|{}]*\|[^|{}]*)?\}", "", vers)):
            problemes.append(f"pluriel mal écrit : {cle} -> {vers}")
        if not vers.strip() or T.cle_de(cle) != cle:
            problemes.append(f"clé ou texte mal formé : {cle!r} -> {vers!r}")
    meta = cat["meta"]
    champs = [c for c in ("nom", "locale", "ia", "date", "a", "decimale", "milliers", "pourcent", "unites", "deux_points", "voix") if c not in meta]
    print(f"{code} : {len(problemes)} problème(s)", problemes[:8], "| champs manquants :", champs, "| jours et mois :", len(meta["jours"]), len(meta["mois"]))
serveur = __import__("happy_serveur").Controleur.catalogue_outils_permissions(None)["outils"]
print("outils décrits sans traduction :", [o["nom"] for o in serveur if L.t(o["description"], "en") == o["description"]])

print("\n=== 4. Les règles : ce qui entoure, dates et heures, nombres, pluriels, morceaux")
for t in ["⚠ Rien de prévu.", "Autres usages", "lundi 4 janvier à 8h", "demain à 17h30", "de 8h à 10h30", "23 décembre 2026", "3,5 Go", "12 800 jetons", "40 %",
          "1 mail non lu", "3 mails non lus", "1 coupure aujourd'hui", "2 coupures aujourd'hui", "Tes IA (3)", "12 souvenirs · 1 lien · 2 contradictions possibles",
          "Internet 18 ms · box muette · aucune coupure aujourd'hui", "Rien de prévu. Aucune tâche.", "Ajouté : Dentiste, demain à 17h",
          "Tu as 3 tâches en attente", "Le dentiste a rappelé", "Télé du salon · vu il y a 2 h",
          # deux valeurs qui se touchent : « … pour {0}{1} », « … de {2}{3}, avec… »
          "Je n'ai pas trouvé la météo pour Paris demain.", "Mode Concentration pendant 50 minutes. Je me tais, je réponds par écrit et je ne propose rien.",
          "C'est parti : 4 cycles de 50 minutes sur « UML », avec 5 minutes de pause entre chaque. Je me fais discret pendant le travail."]:
    print(f"  {t} -> {L.t(t, 'en')}")
print("les heures, à la minute près :", [L.t(t, "en") == v for t, v in (("demain à 17h30", "tomorrow at 17:30"), ("de 8h à 10h30", "from 8:00 to 10:30"), ("à 8h", "at 8:00"))])
print("sans traduction, ou en français, le texte ne change pas :", L.t("Zorglub mange du flan", "en") == "Zorglub mange du flan", L.t("Rien de prévu.", "fr") == "Rien de prévu.")

print("\n=== 5. Choisir la langue")
PUBLIE = []
j.HOOKS_INTERFACE.append(lambda type_, d: PUBLIE.append((type_, d.get("langue"))) if type_ == "langue" else None)
j.voix_piper_presente = lambda: ""                                       # aucune voix sur ce PC
print("au départ :", L.choix(), L.active(), "|", [d["nom"] for d in L.etat()["disponibles"]])
print(L.choisir("en")["message"], "| gardée :", j.CONFIG["langue"], "| page prévenue :", PUBLIE)
r = L.choisir("tlh")
print("inconnue :", r["ok"], r["message"], "| reste :", L.active())
L._systeme = lambda: "en"
L.choisir("auto")
print("automatique, sur un Windows en anglais :", L.choix(), "->", L.active())
L._systeme = lambda: "fr"
print("automatique, sur un Windows en français :", L.active())
for phrase in ("Mets l'interface en anglais", "repasse en français", "switch to English", "traduis ce texte en anglais", "Happy, passe en japonais"):
    print(f"  {phrase!r} -> {L.traiter_reflexe(phrase)!r} | {L.active()}")
print("la page dit sa langue dès l'ouverture :", L.page(b'<!doctype html><html lang="fr" data-mode="clair">'), L.choisir("fr")["ok"], L.page(b'<html lang="fr">'))

print("\n=== 6. L'IA répond dans la langue choisie")
demande = [{"role": "system", "content": "Tu es HAPPY. Réponds en français."}, {"role": "user", "content": "Bonjour"}]
print("en français, rien ne change :", L.pour_ia(demande) is demande)
L.choisir("en")
en = L.pour_ia(demande)
print("en anglais :", en[0]["content"].split("\n\n")[1][:95] + "…", "| une seule fois :", L.pour_ia(en) is en, "| demande intacte :", len(demande[0]["content"]) < 40)

print("\n=== 7. Ce que HAPPY dit et affiche")
DITS, TOASTS = [], []
j._prononcer, j.toast_callback, j.sortie_callback = DITS.append, lambda m, t="alerte": TOASTS.append(m), lambda m: None
j.VOIX_COUPEE.clear(); j.ARRET_TOUR.clear()
j.notifier("Rien de prévu.")
j.parler("Rien de prévu.")
print("alerte :", TOASTS, "| sans voix anglaise, il répond par écrit :", DITS)
j.voix_piper_presente = lambda: "en_GB-alan-medium.onnx"
j.parler("Rien de prévu.")
print("avec une voix anglaise :", DITS, "|", L.voix()["kokoro"], "|", j._texte_pour_voix("Il fait 12°C, 40 % & https://exemple.fr"))
L.choisir("fr")
j.parler("Rien de prévu.")
print("de retour en français :", DITS[-1], "|", L.voix(), "|", j._texte_pour_voix("Il fait 12°C, 40 % & https://exemple.fr"))
print("fini")
sys.stdout.flush()
os._exit(0)

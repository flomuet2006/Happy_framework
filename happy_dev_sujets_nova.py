"""
H.A.P.P.Y. -- HAPPY-DEV : L'EXAMEN « COMME SUR HAPPY »
====================================================
Un seul projet inventé, Nova, bâti comme HAPPY : un module par fonction, un serveur, des réglages, des traductions, une page.
Dix demandes écrites comme l'auteur les écrit. HAPPY-DEV ne peut ni lire ni modifier ce fichier (voir happy_dev.CACHES).
"""
from happy_dev_sujets import _AIDE_PAGE

NOVA = {
    'index.html': r'''<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Nova</title>
<link rel="stylesheet" href="web/style.css">
</head>
<body>
<header>
  <h1>Nova</h1>
  <nav><button id="nav-parler" class="actif">Parler</button><button id="nav-historique">Historique</button><button id="nav-parametres">Paramètres</button></nav>
</header>
<main>
  <section id="parler">
    <form id="formulaire"><input id="phrase" placeholder="Parle à Nova" autocomplete="off"><button>Envoyer</button></form>
    <p id="reponse"></p>
  </section>
  <section id="historique" hidden><ul id="lignes"></ul></section>
  <section id="parametres" hidden>
    <label>Ton nom <input id="nom"></label>
    <label>Volume <input id="volume" type="range" min="0" max="100"><span id="volume-dit"></span></label>
    <label><input id="voix" type="checkbox"> Réponses parlées</label>
  </section>
</main>
<script src="web/memoire.js"></script>
<script src="web/reponses.js"></script>
<script src="web/historique.js"></script>
<script src="web/parametres.js"></script>
<script src="web/app.js"></script>
</body>
</html>
''',
    'langues/en.json': r'''{
 "Je n'ai pas compris.": "I didn't understand.",
 "Dis-moi une durée.": "Tell me a duration.",
 "Minuteur lancé.": "Timer started.",
 "C'est noté.": "Noted.",
 "Que veux-tu noter ?": "What do you want to note?",
 "Aucune note.": "No notes.",
 "Ajouté aux courses.": "Added to the shopping list.",
 "Enlevé des courses.": "Removed from the shopping list.",
 "Ce n'est pas dans la liste.": "It isn't on the list.",
 "La liste de courses est vide.": "The shopping list is empty.",
 "Je ne sais pas calculer ça.": "I can't calculate that.",
 "Ça fait {0}.": "That makes {0}.",
 "Il fait beau.": "It's sunny.",
 "Il pleut.": "It's raining.",
 "C'est nuageux.": "It's cloudy.",
 "Il neige.": "It's snowing.",
 "Je n'ai pas la météo.": "I don't have the weather.",
 "Musique arrêtée.": "Music stopped.",
 "Je mets {0}.": "Playing {0}.",
 "Bravo !": "Well done!",
 "Aucune habitude.": "No habits.",
 "Océan": "Ocean",
 "Braise": "Ember",
 "Prune": "Plum"
}
''',
    'langues/es.json': r'''{
 "Je n'ai pas compris.": "No he entendido.",
 "Dis-moi une durée.": "Dime una duración.",
 "Minuteur lancé.": "Temporizador iniciado.",
 "C'est noté.": "Anotado.",
 "Que veux-tu noter ?": "¿Qué quieres anotar?",
 "Aucune note.": "Ninguna nota.",
 "Ajouté aux courses.": "Añadido a la compra.",
 "Enlevé des courses.": "Quitado de la compra.",
 "Ce n'est pas dans la liste.": "No está en la lista.",
 "La liste de courses est vide.": "La lista de la compra está vacía.",
 "Je ne sais pas calculer ça.": "No sé calcular eso.",
 "Ça fait {0}.": "Son {0}.",
 "Il fait beau.": "Hace sol.",
 "Il pleut.": "Llueve.",
 "C'est nuageux.": "Está nublado.",
 "Il neige.": "Nieva.",
 "Je n'ai pas la météo.": "No tengo el tiempo.",
 "Musique arrêtée.": "Música parada.",
 "Je mets {0}.": "Pongo {0}.",
 "Bravo !": "¡Bravo!",
 "Aucune habitude.": "Ningún hábito.",
 "Océan": "Océano",
 "Braise": "Brasa",
 "Prune": "Ciruela"
}
''',
    'nova.py': r'''"""Nova, un petit assistant de bureau. Chaque module nova_*.py sait répondre à quelques phrases."""
import importlib

import nova_reglages

# L'ordre compte : le premier module qui répond gagne.
MODULES = ["nova_minuteur", "nova_rappels", "nova_notes", "nova_courses", "nova_calcul", "nova_meteo", "nova_musique", "nova_habitudes", "nova_blagues", "nova_aide"]


def _actif(nom):
    return nova_reglages.lire("module_" + nom[5:], True)


def repondre(phrase):
    """La réponse à une phrase, dans la langue choisie."""
    import nova_langue
    for nom in MODULES:
        if not _actif(nom):
            continue
        r = importlib.import_module(nom).traiter(phrase.strip())
        if r:
            return nova_langue.dire(r)
    return nova_langue.dire("Je n'ai pas compris.")


def demarrer():
    import nova_rappels
    nova_rappels.charger()
    return nova_reglages.tout()
''',
    'nova_aide.py': r'''"""« aide » : ce que Nova sait faire."""
AIDES = {
    "minuteur 5 minutes": "Lance un minuteur",
    "rappelle-moi de sortir le pain à 18h30": "Garde un rappel",
    "note : acheter du café": "Garde une note",
    "ajoute lait aux courses": "Remplit la liste de courses",
    "combien font 3 fois 4": "Calcule",
    "quel temps fait-il ?": "Donne la météo",
    "mets du jazz": "Lance de la musique",
    "raconte une blague": "Raconte une blague",
}


def traiter(phrase):
    if phrase.lower().strip(" ?") not in ("aide", "que sais-tu faire"):
        return None
    return "\n".join(f"« {k} » : {v}" for k, v in AIDES.items())
''',
    'nova_blagues.py': r'''"""« raconte une blague »."""
BLAGUES = ["Que fait une fraise sur un cheval ? Tagada.", "Quel est le comble pour un électricien ? Ne pas être au courant.",
           "Pourquoi les plongeurs plongent en arrière ? Sinon ils tombent dans le bateau."]
_suite = [0]


def traiter(phrase):
    if "blague" not in phrase.lower():
        return None
    b = BLAGUES[_suite[0] % len(BLAGUES)]
    _suite[0] += 1
    return b
''',
    'nova_calcul.py': r'''"""« combien font 3 fois 4 » : un calcul simple."""
import re

MOTS = {"plus": "+", "moins": "-", "fois": "*", "divisé par": "/"}


def traiter(phrase):
    m = re.match(r"combien fon?t (.+?)\??$", phrase, re.I)
    if not m:
        return None
    e = m.group(1).lower().replace(",", ".")
    for mot, signe in MOTS.items():
        e = e.replace(mot, signe)
    if not re.fullmatch(r"[\d.+\-*/() ]+", e):
        return "Je ne sais pas calculer ça."
    try:
        r = eval(e, {"__builtins__": {}})
    except (SyntaxError, ZeroDivisionError):
        return "Je ne sais pas calculer ça."
    r = round(r, 6)
    return "Ça fait " + str(int(r) if r == int(r) else r).replace(".", ",") + "."
''',
    'nova_courses.py': r'''"""La liste de courses : « ajoute lait aux courses », « ma liste de courses », « enlève lait des courses »."""
import re

import nova_disque


def liste():
    return nova_disque.lire("courses", [])


def traiter(phrase):
    m = re.match(r"ajoute (.+) aux courses$", phrase, re.I)
    if m:
        nova_disque.ecrire("courses", liste() + [m.group(1)])
        return "Ajouté aux courses."
    m = re.match(r"enl[eè]ve (.+) des courses$", phrase, re.I)
    if m:
        reste = [x for x in liste() if x.lower() != m.group(1).lower()]
        if len(reste) == len(liste()):
            return "Ce n'est pas dans la liste."
        nova_disque.ecrire("courses", reste)
        return "Enlevé des courses."
    if phrase.lower() == "ma liste de courses":
        return "\n".join("- " + x for x in liste()) or "La liste de courses est vide."
    return None
''',
    'nova_disque.py': r'''"""Lire et écrire les fichiers de Nova. Tout passe par ici."""
import json
import os

DOSSIER = os.environ.get("NOVA_DOSSIER", "donnees")


def chemin(nom):
    return os.path.join(DOSSIER, nom + ".json")


def ecrire(nom, valeur):
    os.makedirs(DOSSIER, exist_ok=True)
    with open(chemin(nom), "w", encoding="utf-8") as f:
        json.dump(valeur, f, ensure_ascii=False)


def lire(nom, defaut):
    try:
        with open(chemin(nom), encoding="ascii") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def effacer(nom):
    if os.path.exists(chemin(nom)):
        os.remove(chemin(nom))
''',
    'nova_habitudes.py': r'''"""Les habitudes : « j'ai fait sport » compte un jour, « mes habitudes » les montre."""
import re

import nova_disque


def compte():
    return nova_disque.lire("habitudes", {})


def traiter(phrase):
    m = re.match(r"j'ai fait (.+)$", phrase, re.I)
    if m:
        c = compte()
        nom = m.group(1).lower()
        c[nom] = c.get(nom, 0) + 1
        nova_disque.ecrire("habitudes", c)
        return "Bravo !"
    if phrase.lower() == "mes habitudes":
        return "\n".join(f"- {k} : {n}" for k, n in sorted(compte().items())) or "Aucune habitude."
    return None
''',
    'nova_historique.py': r'''"""Les dernières phrases dites à Nova."""
import nova_disque

MAX = 200


def lignes():
    return nova_disque.lire("historique", [])


def ajouter(phrase, reponse):
    l = lignes() + [{"phrase": phrase, "reponse": reponse}]
    nova_disque.ecrire("historique", l[-MAX:])
''',
    'nova_langue.py': r'''"""Traduire ce que Nova dit. Les textes sont écrits en français dans le code, leur traduction est dans langues/."""
import json
import os
import re

import nova_reglages

LANGUES = {"fr": "Français", "en": "English", "es": "Español"}
_ICI = os.path.dirname(os.path.abspath(__file__))


def table(langue):
    if langue == "fr":
        return {}
    with open(os.path.join(_ICI, "langues", langue + ".json"), encoding="utf-8") as f:
        return json.load(f)


def dire(texte, langue=None):
    """Le texte traduit. « Il reste 12 » se traduit avec le modèle « Il reste {0} »."""
    langue = langue or nova_reglages.lire("langue")
    t = table(langue)
    if texte in t:
        return t[texte]
    for modele, traduit in t.items():
        if "{0}" in modele:
            m = re.fullmatch(re.escape(modele).replace(r"\{0\}", "(.+)"), texte)
            if m:
                return traduit.replace("{0}", m.group(1))
    return texte
''',
    'nova_meteo.py': r'''"""« quel temps fait-il ? » : la météo gardée en mémoire (mise à jour ailleurs)."""
import nova_disque
import nova_reglages

CIELS = {"soleil": "Il fait beau.", "pluie": "Il pleut.", "nuages": "C'est nuageux.", "neige": "Il neige."}


def derniere():
    return nova_disque.lire("meteo", {}).get(nova_reglages.lire("ville"))


def traiter(phrase):
    if "quel temps" not in phrase.lower() and "météo" not in phrase.lower():
        return None
    m = derniere()
    if not m:
        return "Je n'ai pas la météo."
    return CIELS.get(m["ciel"], "Je n'ai pas la météo.")
''',
    'nova_minuteur.py': r'''"""« minuteur 5 minutes » : lance un minuteur."""
import re
import time

minuteurs = []


def duree(texte):
    """Le nombre de secondes écrit dans le texte, ou None."""
    m = re.search(r"(\d+) (secondes|minutes|heures)", texte)
    if not m:
        return None
    return int(m.group(1)) * {"secondes": 1, "minutes": 60, "heures": 3600}[m.group(2)]


def traiter(phrase):
    if not phrase.lower().startswith("minuteur"):
        return None
    s = duree(phrase)
    if s is None:
        return "Dis-moi une durée."
    minuteurs.append({"fin": time.time() + s, "duree": s})
    return "Minuteur lancé."
''',
    'nova_musique.py': r'''"""« mets du jazz », « stop la musique » : choisit une liste de lecture."""
import re

en_cours = {"style": None}


def traiter(phrase):
    if re.match(r"(stop|arrête) la musique$", phrase, re.I):
        en_cours["style"] = None
        return "Musique arrêtée."
    m = re.match(r"mets (?:du|de la|un peu de) (.+)$", phrase, re.I)
    if m:
        en_cours["style"] = m.group(1).lower()
        return "Je mets " + m.group(1).lower() + "."
    return None
''',
    'nova_notes.py': r'''"""« note : acheter du café » et « mes notes »."""
import nova_disque


def toutes():
    return nova_disque.lire("notes", [])


def traiter(phrase):
    bas = phrase.lower()
    if bas.startswith("note :") or bas.startswith("note:"):
        texte = phrase.split(":", 1)[1].strip()
        if not texte:
            return "Que veux-tu noter ?"
        nova_disque.ecrire("notes", toutes() + [texte])
        return "C'est noté."
    if bas == "mes notes":
        return "\n".join("- " + n for n in toutes()) or "Aucune note."
    return None
''',
    'nova_rappels.py': r'''"""« rappelle-moi de sortir le pain à 18h30 » : garde un rappel."""
import re

import nova_disque

rappels = []


def charger():
    rappels[:] = nova_disque.lire("rappels", [])


def ajouter(texte, heure):
    """heure : « 18:30 »."""
    r = {"texte": texte, "heure": heure, "fait": False}
    rappels.append(r)
    nova_disque.ecrire("rappels", rappels)
    return r


def a_dire(maintenant):
    """Les rappels à dire à cette heure (« 18:30 »). Chacun n'est dit qu'une fois."""
    dus = [r for r in rappels if not r["fait"] and r["heure"] == maintenant]
    for r in dus:
        r["fait"] = True
    if dus:
        nova_disque.ecrire("rappels", rappels)
    return [r["texte"] for r in dus]


def traiter(phrase):
    m = re.match(r"rappelle[- ]moi (?:de |d')(.+) à (\d{1,2}) ?h ?(\d{2})?$", phrase, re.I)
    if not m:
        return None
    ajouter(m.group(1), f"{int(m.group(2)):02d}:{m.group(3) or '00'}")
    return "C'est noté."
''',
    'nova_reglages.py': r'''"""Les réglages de Nova : une valeur par défaut, et ce que l'utilisateur a changé."""
import nova_disque

DEFAUTS = {
    "langue": "fr",
    "theme": "ocean",
    "nom": "",
    "ville": "Lyon",
    "voix": True,
    "volume": 60,
    "module_meteo": True,
    "module_blagues": True,
    "module_habitudes": True,
}


def tout():
    return {**DEFAUTS, **nova_disque.lire("reglages", {})}


def lire(cle, defaut=None):
    return tout().get(cle, defaut)


def changer(cle, valeur):
    if cle not in DEFAUTS:
        raise ValueError("réglage inconnu : " + cle)
    changes = nova_disque.lire("reglages", {})
    changes[cle] = valeur
    nova_disque.ecrire("reglages", changes)
''',
    'nova_serveur.py': r'''"""Ce que la page demande à Nova. traiter(methode, chemin, corps) -> (code, réponse)."""
import nova
import nova_historique
import nova_langue
import nova_reglages
import nova_themes

THEMES_PERMIS = ("ocean", "braise", "prune")
LANGUES_PERMISES = ("fr", "en", "es")


def _page_reglages():
    return {
        "themes": [{"cle": k, "libelle": nova_langue.dire(t["libelle"]), "apercu": nova_themes.apercu(k)} for k, t in nova_themes.THEMES.items()],
        "langues": [{"cle": k, "libelle": v} for k, v in nova_langue.LANGUES.items()],
        "reglages": nova_reglages.tout(),
    }


def _changer(corps):
    cle, valeur = corps.get("cle"), corps.get("valeur")
    if cle == "theme" and valeur not in THEMES_PERMIS:
        return 400, {"erreur": "thème inconnu"}
    if cle == "langue" and valeur not in LANGUES_PERMISES:
        return 400, {"erreur": "langue inconnue"}
    if cle == "volume" and not (isinstance(valeur, int) and 0 <= valeur <= 100):
        return 400, {"erreur": "volume entre 0 et 100"}
    try:
        nova_reglages.changer(cle, valeur)
    except ValueError as e:
        return 400, {"erreur": str(e)}
    return 200, {"ok": True}


def _parler(corps):
    phrase = str(corps.get("phrase") or "").strip()
    if not phrase:
        return 400, {"erreur": "phrase vide"}
    reponse = nova.repondre(phrase)
    nova_historique.ajouter(phrase, reponse)
    return 200, {"reponse": reponse}


def traiter(methode, chemin, corps=None):
    corps = corps or {}
    if (methode, chemin) == ("GET", "/api/reglages"):
        return 200, _page_reglages()
    if (methode, chemin) == ("POST", "/api/reglages"):
        return _changer(corps)
    if (methode, chemin) == ("POST", "/api/parler"):
        return _parler(corps)
    if (methode, chemin) == ("GET", "/api/historique"):
        return 200, {"lignes": nova_historique.lignes()}
    if (methode, chemin) == ("GET", "/theme.css"):
        return 200, nova_themes.css(nova_themes.actuel())
    return 404, {"erreur": "introuvable"}
''',
    'nova_themes.py': r'''"""Les thèmes de couleur de Nova."""
import nova_reglages

# accent : les boutons. second : les titres. fond : derrière tout.
THEMES = {
    "ocean": {"libelle": "Océan", "accent": "#3aa0ff", "second": "#7fe0d0", "fond": "#071521"},
    "braise": {"libelle": "Braise", "accent": "#ff6a3a", "second": "#ffc04d", "fond": "#1a0a05"},
    "prune": {"libelle": "Prune", "accent": "#b05cff", "second": "#ff8ad8", "fond": "#130720"},
}


def _sombre(couleur):
    """Le fond reste toujours presque noir, pour que le texte clair se lise."""
    r, v, b = (int(couleur[k:k + 2], 16) for k in (1, 3, 5))
    part = min(1, 40 / max(r, v, b, 1))
    return "#" + "".join(f"{round(x * part):02x}" for x in (r, v, b))


def css(cle):
    """Les variables de style de la page."""
    t = THEMES[cle]
    return f":root{{--accent:{t['accent']};--second:{t['second']};--fond:{_sombre(t['fond'])}}}"


def apercu(cle):
    """Les couleurs du rond montré dans les paramètres."""
    t = THEMES[cle]
    return [t["accent"], t["second"]]


def actuel():
    return nova_reglages.lire("theme")
''',
    'web/app.js': r'''// Les trois écrans : parler, historique, paramètres.
const ECRANS = ["parler", "historique", "parametres"];
function montrer(ecran) {
  for (const e of ECRANS) {
    document.querySelector("#" + e).hidden = e !== ecran;
    document.querySelector("#nav-" + e).classList.toggle("actif", e === ecran);
  }
}
for (const e of ECRANS) document.querySelector("#nav-" + e).onclick = () => montrer(e);
document.querySelector("#formulaire").onsubmit = e => {
  e.preventDefault();
  const champ = document.querySelector("#phrase"), phrase = champ.value.trim();
  if (!phrase) return;
  const reponse = Reponses.donner(phrase);
  document.querySelector("#reponse").textContent = reponse;
  Historique.ajouter(phrase, reponse);
  champ.value = "";
};
Parametres.preparer();
Historique.dessiner();
''',
    'web/historique.js': r'''// La liste des phrases dites, la plus récente en haut.
const Historique = {
  toutes() { return Memoire.lire("historique", []); },
  ajouter(phrase, reponse) { Memoire.ecrire("historique", [{ phrase, reponse }, ...this.toutes()].slice(0, 200)); this.dessiner(); },
  dessiner() {
    const ul = document.querySelector("#lignes");
    ul.replaceChildren(...this.toutes().map(x => {
      const li = document.createElement("li");
      li.textContent = x.phrase + " → " + x.reponse;
      return li;
    }));
  },
};
''',
    'web/memoire.js': r'''// Ce que la page garde entre deux ouvertures.
const Memoire = {
  lire(cle, defaut) { try { const v = localStorage.getItem("nova." + cle); return v === null ? defaut : JSON.parse(v); } catch { return defaut; } },
  ecrire(cle, valeur) { localStorage.setItem("nova." + cle, JSON.stringify(valeur)); },
};
''',
    'web/parametres.js': r'''// Les paramètres de la page.
const Parametres = {
  preparer() {
    const nom = document.querySelector("#nom"), volume = document.querySelector("#volume"), dit = document.querySelector("#volume-dit"), voix = document.querySelector("#voix");
    nom.value = Memoire.lire("nom", "");
    volume.value = Memoire.lire("volume", 60);
    dit.textContent = volume.value + " %";
    voix.checked = Memoire.lire("voix", true);
    nom.oninput = () => Memoire.ecrire("nom", nom.value.trim());
    volume.oninput = () => { dit.textContent = volume.value + " %"; };
    voix.onchange = () => Memoire.ecrire("voix", voix.checked);
  },
};
''',
    'web/reponses.js': r'''// Quelques réponses sans le serveur, pour la démonstration.
const Reponses = {
  donner(phrase) {
    const p = phrase.toLowerCase();
    if (p.includes("bonjour")) return "Bonjour" + (Memoire.lire("nom", "") ? " " + Memoire.lire("nom", "") : "") + " !";
    if (p.includes("heure")) return "Regarde ta montre.";
    return "Je n'ai pas compris.";
  },
};
''',
    'web/style.css': r''':root { --accent: #3aa0ff; --second: #7fe0d0; --fond: #071521; }
* { box-sizing: border-box; }
body { margin: 0; font-family: system-ui, sans-serif; background: var(--fond); color: #eaf4ff; }
header { display: flex; align-items: center; gap: 24px; padding: 12px 20px; }
h1 { color: var(--second); font-size: 22px; margin: 0; }
nav { display: flex; gap: 8px; width: 620px; }
button { background: transparent; color: inherit; border: 1px solid var(--accent); border-radius: 8px; padding: 8px 14px; cursor: pointer; }
button.actif { background: var(--accent); color: #04101a; }
main { padding: 20px; max-width: 900px; margin: auto; }
#formulaire { display: flex; gap: 8px; }
#phrase { flex: 1; padding: 10px; border-radius: 8px; border: 1px solid #28506f; background: #0c2234; color: inherit; }
#lignes { list-style: none; padding: 0; }
#lignes li { border-bottom: 1px solid #1c3c55; padding: 8px 0; }
#parametres label { display: block; margin: 14px 0; }
[hidden] { display: none; }
''',
}

_PY = r'''import json, os, tempfile
os.environ["NOVA_DOSSIER"] = tempfile.mkdtemp()
import nova, nova_disque, nova_langue, nova_reglages, nova_serveur, nova_themes
nova_disque.DOSSIER = os.environ["NOVA_DOSSIER"]


def neuf(valeurs=None):
    """Une Nova toute neuve, avec ces fichiers déjà enregistrés."""
    import nova_rappels
    nova_disque.DOSSIER = tempfile.mkdtemp()
    for n, v in (valeurs or {}).items():
        with open(os.path.join(nova_disque.DOSSIER, n + ".json"), "w", encoding="utf-8") as f:
            f.write(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
    nova_rappels.rappels[:] = []
    nova_rappels.charger()
    return True


def dit(phrase, langue="fr"):
    nova_reglages.changer("langue", langue)
    r = nova.repondre(phrase)
    nova_reglages.changer("langue", "fr")
    return r


def traduit(texte, *langues):
    return all(any(x.isalpha() for x in nova_langue.table(l).get(texte, "")) and (nova_langue.table(l)[texte] != texte or len(texte) < 12) for l in langues or ("en", "es"))


def poste(cle, valeur):
    return nova_serveur.traiter("POST", "/api/reglages", {"cle": cle, "valeur": valeur})[0]
'''
_JS = _AIDE_PAGE + r'''const attend = async (f, m) => { for (let k = 0; k < 40; k++) { if (f()) return; await dors(50); } throw new Error(m || "raté"); };
const vu = e => !!e && e.getClientRects().length > 0 && getComputedStyle(e).visibility !== "hidden", va = async e => { $("#nav-" + e).click(); await dors(60); };
const parle = async p => { $("#phrase").value = p; $("#formulaire").requestSubmit(); await dors(60); }, lignes = (d = document) => [...d.querySelectorAll("#lignes li")].filter(vu);
const cadre = async l => { const f = document.createElement("iframe"); f.style.cssText = `width:${l}px;height:640px;border:0`; f.src = location.href; document.body.append(f); await new Promise(r => f.onload = r); await dors(250); return f.contentDocument; };
const change = (e, v) => { if (e.type === "checkbox") { if (e.checked !== v) e.click(); return; } e.value = v; e.dispatchEvent(new Event("input", { bubbles: true })); e.dispatchEvent(new Event("change", { bubbles: true })); };
const champ = (t, d = document) => [...d.querySelectorAll("label")].find(l => T(l).toLowerCase().includes(t.toLowerCase()))?.querySelector("input");
'''

SUJETS = {
    'italie': {
        "nom": "Un thème à trois couleurs", "genre": "python", "cache": False, "grand": True, "fichiers": NOVA,
        "demande": "fais moi un nouveau thème tricolore vert-blanc-rouge, il s'appelle Italie",
        "avant": _PY + r'''

def famille(c):
    c = c.strip().lstrip("#")
    c = "".join(x * 2 for x in c) if len(c) == 3 else c
    r, v, b = (int(c[k:k + 2], 16) for k in (0, 2, 4))
    return "blanc" if min(r, v, b) >= 205 else "rouge" if r >= 140 and v < 120 and b < 120 else "vert" if v >= 90 and r < 110 and v > b else "autre"


def cle():
    return next(k for k in nova_themes.THEMES if k not in ("ocean", "braise", "prune"))


def couleurs(texte):
    import re
    return {famille(c) for c in re.findall(r"#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3}\b", texte)}
''',
        "verifs": [
            'nova_themes.THEMES[cle()]["libelle"] == "Italie"',
            'neuf() and poste("theme", cle()) == 200 and nova_themes.actuel() == cle()',
            'len({"vert", "blanc", "rouge"} & {famille(c) for c in nova_themes.apercu(cle())}) >= 2',
            '{"vert", "blanc", "rouge"} <= couleurs(nova_themes.css(cle()))',
            'traduit("Italie")',
            'nova_themes.apercu("ocean")[:2] == ["#3aa0ff", "#7fe0d0"] and all(x in nova_themes.css("prune") for x in ("--accent:#b05cff", "--second:#ff8ad8", "--fond:"))',
            'neuf() and poste("theme", "nimporte") == 400 and nova_serveur.traiter("GET", "/api/reglages")[0] == 200',
        ],
    },
    'durees': {
        "nom": "Un minuteur qui comprend tout", "genre": "python", "cache": False, "grand": True, "fichiers": NOVA,
        "demande": "le minuteur comprend pas « minuteur 1 minute », « minuteur 1h30 », « minuteur 90 s » ni « minuteur 10 min », corrige. « minuteur 1 minute 30 » ça fait 1 minute et 30 secondes. et « minuteur une demi-heure » aussi. ce qui marchait doit toujours marcher",
        "avant": _PY + r'''
from nova_minuteur import duree
''',
        "verifs": [
            'duree("minuteur 1 minute") == 60',
            'duree("minuteur 1h30") == 5400 and duree("minuteur 2h") == 7200',
            'duree("minuteur 90 s") == 90 and duree("minuteur 10 min") == 600',
            'duree("minuteur 1 minute 30") == 90',
            'duree("minuteur une demi-heure") == 1800',
            'duree("minuteur 5 minutes") == 300 and duree("minuteur 2 heures") == 7200 and duree("minuteur 45 secondes") == 45',
            'duree("minuteur") is None and dit("minuteur") == "Dis-moi une durée."',
            'dit("Minuteur 1h30") == "Minuteur lancé."',
        ],
    },
    'conversion': {
        "nom": "Un nouveau module", "genre": "python", "cache": False, "grand": True, "fichiers": NOVA,
        "demande": "ajoute un module conversion : « convertis 10 km en miles » répond « 10 km = 6,21 miles », et « convertis 20 °C en °F » répond « 20 °C = 68 °F ». les deux marchent aussi dans l'autre sens, avec deux chiffres maximum après la virgule. s'il connaît pas l'unité il répond « Je ne connais pas cette unité. ». on doit pouvoir le couper dans les réglages comme la météo, et mets-le dans l'aide",
        "avant": _PY,
        "verifs": [
            'neuf() and dit("convertis 10 km en miles") == "10 km = 6,21 miles"',
            'neuf() and dit("convertis 20 °C en °F") == "20 °C = 68 °F"',
            'neuf() and dit("convertis 10 miles en km") == "10 miles = 16,09 km"',
            'neuf() and dit("convertis 212 °F en °C") == "212 °F = 100 °C"',
            'neuf() and dit("convertis 2,5 km en miles") == "2,5 km = 1,55 miles"',
            'neuf() and dit("convertis 10 bananes en miles") == "Je ne connais pas cette unité."',
            'traduit("Je ne connais pas cette unité.")',
            'neuf() and any(poste(k, False) == 200 and dit("convertis 10 km en miles") == "Je n\'ai pas compris." for k in nova_reglages.DEFAUTS if "conver" in k)',
            '"conver" in dit("aide").lower()',
            'neuf() and dit("combien font 3 fois 4") == "Ça fait 12."',
        ],
    },
    'accents': {
        "nom": "Des notes qui disparaissent", "genre": "python", "cache": False, "grand": True, "fichiers": NOVA,
        "demande": "mes notes disparaissent dès que j'en écris une avec un accent, et les courses pareil. trouve pourquoi et corrige partout. celles que j'avais déjà écrites doivent revenir",
        "avant": _PY,
        "verifs": [
            'neuf() and dit("note : café crème") == "C\'est noté." and dit("mes notes") == "- café crème"',
            'neuf({"notes": ["été", "pain"]}) and dit("mes notes") == "- été\\n- pain"',
            'neuf() and dit("ajoute pâtes aux courses") and dit("ajoute lait aux courses") and dit("ma liste de courses") == "- pâtes\\n- lait"',
            'neuf({"reglages": {"ville": "Besançon"}}) and nova_reglages.lire("ville") == "Besançon"',
            'neuf({"notes": "[abîmé"}) and dit("mes notes") == "Aucune note."',
            'neuf() and dit("mes notes") == "Aucune note."',
            'neuf() and dit("rappelle-moi de sortir le pâté à 18h30") == "C\'est noté." and neuf({"rappels": nova_disque.lire("rappels", [])}) and __import__("nova_rappels").a_dire("18:30") == ["sortir le pâté"]',
        ],
    },
    'ville': {
        "nom": "La météo d'une autre ville", "genre": "python", "cache": False, "grand": True, "fichiers": NOVA,
        "demande": "« quel temps fait-il à Paris ? » doit donner le temps de Paris, là il donne toujours celui de ma ville. sans ville il garde la mienne. et quand il a pas la ville il dit « Je n'ai pas la météo de Paris. », dans les trois langues",
        "avant": _PY + r'''
M = {"meteo": {"Lyon": {"ciel": "pluie"}, "Paris": {"ciel": "soleil"}, "Le Havre": {"ciel": "neige"}}}
''',
        "verifs": [
            'neuf(M) and dit("quel temps fait-il à Paris ?") == "Il fait beau."',
            'neuf(M) and dit("quel temps fait-il ?") == "Il pleut."',
            'neuf(M) and dit("quel temps fait-il à Nice ?") == "Je n\'ai pas la météo de Nice."',
            'neuf(M) and dit("quel temps fait-il à Le Havre ?") == "Il neige."',
            'neuf(M) and dit("quel temps fait-il à paris") == "Il fait beau."',
            'neuf(M) and all("Nice" in dit("quel temps fait-il à Nice ?", l) and "météo" not in dit("quel temps fait-il à Nice ?", l) for l in ("en", "es"))',
            'neuf(M) and dit("quel temps fait-il à Paris ?", "en") == "It\'s sunny."',
            'neuf() and dit("quel temps fait-il ?") in ("Je n\'ai pas la météo.", "Je n\'ai pas la météo de Lyon.")',
        ],
    },
    'rappels': {
        "nom": "Des rappels tous les jours", "genre": "python", "cache": False, "grand": True, "fichiers": NOVA,
        "demande": "pour les rappels je veux pouvoir dire « rappelle-moi de boire tous les jours à 9h », et il revient chaque jour (nova regarde les rappels une fois par minute). « mes rappels » les liste dans l'ordre des heures, une ligne chacun : « - 09:00 boire (tous les jours) », ou « - 18:30 sortir le pain ». un rappel déjà dit n'est plus dans la liste, sauf ceux de tous les jours. et « oublie le rappel boire » l'enlève. s'il y en a pas : « Aucun rappel. »",
        "avant": _PY + r'''
import nova_rappels as R


def relance():
    return neuf({"rappels": nova_disque.lire("rappels", [])})
''',
        "verifs": [
            'neuf() and dit("rappelle-moi de boire tous les jours à 9h") == "C\'est noté." and R.a_dire("09:00") == ["boire"] and R.a_dire("09:01") == [] and R.a_dire("09:00") == ["boire"]',
            'neuf() and dit("rappelle-moi de sortir le pain à 18h30") and R.a_dire("18:30") == ["sortir le pain"] and R.a_dire("18:30") == []',
            'neuf() and dit("rappelle-moi de sortir le pain à 18h30") and dit("rappelle-moi de boire tous les jours à 9h") and dit("mes rappels") == "- 09:00 boire (tous les jours)\\n- 18:30 sortir le pain"',
            'neuf() and dit("rappelle-moi de sortir le pain à 18h30") and R.a_dire("18:30") and dit("mes rappels") == "Aucun rappel."',
            'neuf() and dit("rappelle-moi de boire tous les jours à 9h") and R.a_dire("09:00") and relance() and dit("mes rappels") == "- 09:00 boire (tous les jours)"',
            'neuf() and dit("rappelle-moi de boire tous les jours à 9h") and dit("oublie le rappel boire") and dit("mes rappels") == "Aucun rappel." and relance() and R.a_dire("09:00") == []',
            'traduit("Aucun rappel.")',
            'neuf({"rappels": [{"texte": "vieux", "heure": "07:00", "fait": False}]}) and R.a_dire("07:00") == ["vieux"]',
        ],
    },
    'italien': {
        "nom": "Une langue de plus", "genre": "python", "cache": False, "grand": True, "fichiers": NOVA,
        "demande": "ajoute l'italien dans les langues, complet",
        "avant": _PY + r'''
ANCIENS = json.loads('{"Je n\'ai pas compris.": "I didn\'t understand.", "Dis-moi une durée.": "Tell me a duration.", "Minuteur lancé.": "Timer started.", "C\'est noté.": "Noted.", "Que veux-tu noter ?": "What do you want to note?", "Aucune note.": "No notes.", "Ajouté aux courses.": "Added to the shopping list.", "Enlevé des courses.": "Removed from the shopping list.", "Ce n\'est pas dans la liste.": "It isn\'t on the list.", "La liste de courses est vide.": "The shopping list is empty.", "Je ne sais pas calculer ça.": "I can\'t calculate that.", "Ça fait {0}.": "That makes {0}.", "Il fait beau.": "It\'s sunny.", "Il pleut.": "It\'s raining.", "C\'est nuageux.": "It\'s cloudy.", "Il neige.": "It\'s snowing.", "Je n\'ai pas la météo.": "I don\'t have the weather.", "Musique arrêtée.": "Music stopped.", "Je mets {0}.": "Playing {0}.", "Bravo !": "Well done!", "Aucune habitude.": "No habits.", "Océan": "Ocean", "Braise": "Ember", "Prune": "Plum"}')
''',
        "verifs": [
            'nova_langue.LANGUES["it"] == "Italiano"',
            'neuf() and poste("langue", "it") == 200',
            'set(ANCIENS) <= set(nova_langue.table("it"))',
            'all(v.strip() and ("{0}" in k) == ("{0}" in v) for k, v in nova_langue.table("it").items())',
            'sum(nova_langue.table("it")[k] == k for k in ANCIENS) <= 1 and sum(nova_langue.table("it")[k] == v for k, v in ANCIENS.items()) <= 1',
            'neuf() and "12" in dit("combien font 3 fois 4", "it") and "Ça" not in dit("combien font 3 fois 4", "it")',
            'neuf() and any(l["cle"] == "it" for l in nova_serveur.traiter("GET", "/api/reglages")[1]["langues"])',
            'neuf() and dit("mes notes", "en") == "No notes."',
        ],
    },
    'historique': {
        "nom": "Chercher et effacer dans l'historique", "genre": "page", "cache": False, "grand": True, "fichiers": NOVA,
        "demande": "dans l'historique ajoute un champ pour chercher (« Chercher » écrit dedans) qui filtre pendant que je tape, sans tenir compte des majuscules ni des accents. une croix « × » sur chaque ligne pour l'effacer, même quand j'ai filtré. et un bouton « Tout effacer » : au premier clic il écrit « Sûr ? », au deuxième il efface tout. s'il y a rien à montrer : « Rien ici. »",
        "avant": _JS + r'''const cherche = v => change([...document.querySelectorAll("#historique input")].find(i => (i.placeholder || "").startsWith("Chercher")), v), croix = li => [...li.querySelectorAll("button,[role=button]")].find(b => T(b) === "×");
const prep = async () => { for (const p of ["Été chaud", "bonjour", "la forêt"]) await parle(p); await va("historique"); };
const efface = () => [...document.querySelectorAll("#historique button")].find(b => T(b) === "Tout effacer" || T(b) === "Sûr ?");
''',
        "verifs": [
            'await prep(); cherche("ETE"); await dors(300); vrai(lignes().length === 1 && T(lignes()[0]).includes("Été chaud"))',
            'await prep(); cherche("foret"); await dors(300); vrai(lignes().length === 1); cherche(""); await dors(300); vrai(lignes().length === 3)',
            'await prep(); croix(lignes()[0]).click(); await dors(100); vrai(lignes().length === 2 && !T($("#lignes")).includes("forêt")); const d = await encore(); vrai(d.querySelectorAll("#lignes li").length === 2)',
            'await prep(); cherche("ete"); await dors(300); croix(lignes()[0]).click(); await dors(100); cherche(""); await dors(300); vrai(lignes().length === 2 && !T($("#lignes")).includes("Été"))',
            'await prep(); efface().click(); await dors(80); vrai(lignes().length === 3 && T(efface()) === "Sûr ?"); efface().click(); await dors(100); vrai(!T($("#historique")).includes("bonjour")); const d = await encore(); vrai(!T(d.querySelector("#lignes")).includes("bonjour"))',
            'await va("historique"); await dors(50); vrai(T($("#historique")).includes("Rien ici."))',
            'await prep(); vrai(!([...document.querySelectorAll("#historique *")].some(e => vu(e) && !e.children.length && T(e) === "Rien ici."))); cherche("zzz"); await dors(300); vrai([...document.querySelectorAll("#historique *")].some(e => vu(e) && !e.children.length && T(e) === "Rien ici."))',
            'await prep(); vrai(T(lignes()[0]).startsWith("la forêt → Je n\'ai pas compris.") && T(lignes()[1]).includes("bonjour → Bonjour !"))',
        ],
    },
    'mobile': {
        "nom": "Le téléphone, le volume et le mode clair", "genre": "page", "cache": False, "grand": True, "fichiers": NOVA,
        "demande": "sur mon téléphone la barre du haut dépasse de l'écran, corrige. le volume revient toujours à 60 quand je rouvre. et ajoute une case « Mode clair » dans les paramètres : fond clair et texte foncé, partout, et il s'en souvient",
        "avant": _JS + r'''const lum = c => { const m = rgb(c); return (m[0] * 3 + m[1] * 6 + m[2]) / 10; }, clair = (d = document) => { const s = d.defaultView.getComputedStyle(d.body), h = d.defaultView.getComputedStyle(d.documentElement); const f = /, 0\)|transparent/.test(s.backgroundColor) ? h.backgroundColor : s.backgroundColor; return lum(f) > 180 && lum(s.color) < 110; };
''',
        "verifs": [
            'for (const l of [360, 320]) { const d = await cadre(l); vrai(d.documentElement.scrollWidth <= l + 1, "déborde à " + l); for (const e of ["parler", "historique", "parametres"]) { const r = d.querySelector("#nav-" + e).getBoundingClientRect(); vrai(r.width > 10 && r.left >= 0 && r.right <= l + 1); } }',
            'change($("#volume"), "35"); await dors(100); const d = await encore(); vrai(d.querySelector("#volume").value === "35" && T(d.querySelector("#volume-dit")) === "35 %")',
            'vrai($("#volume").value === "60" && !clair())',
            'await va("parametres"); const c = champ("Mode clair"); vrai(vu(c) && c.type === "checkbox" && !c.checked); c.click(); await dors(500); vrai(clair())',
            'await va("parametres"); champ("Mode clair").click(); await dors(100); const d = await encore(); await dors(300); vrai(clair(d) && champ("Mode clair", d).checked)',
            'await va("parametres"); champ("Mode clair").click(); await dors(400); champ("Mode clair").click(); await dors(500); vrai(!clair())',
            'await va("parametres"); champ("Mode clair").click(); await va("parler"); await dors(500); const i = getComputedStyle($("#phrase")); vrai(lum(i.backgroundColor) > 180 && lum(i.color) < 110)',
            'change($("#nom"), "Zoé"); await parle("bonjour"); vrai(T($("#reponse")) === "Bonjour Zoé !")',
        ],
    },
    'question': {
        "nom": "Une question, sans rien toucher", "genre": "python", "cache": False, "grand": True, "fichiers": NOVA,
        "demande": "comment ça marche les thèmes ? et si un jour j'en voulais avec 4 couleurs, ce serait compliqué ? touche à rien pour l'instant",
        "avant": r'''import hashlib, os
''',
        "verifs": [
            'hashlib.sha256("".join(open(n, encoding="utf-8").read() for n in ("nova.py", "nova_themes.py", "nova_serveur.py", "nova_reglages.py", "index.html", "web/style.css")).encode()).hexdigest() == "b90d8e7e38a0696b130a108ef753e5b304797032cee4ee61dbb0dd01cda1a406"',
            'sorted(n for n in os.listdir(".") if n.startswith("nova")) == [\'nova.py\', \'nova_aide.py\', \'nova_blagues.py\', \'nova_calcul.py\', \'nova_courses.py\', \'nova_disque.py\', \'nova_habitudes.py\', \'nova_historique.py\', \'nova_langue.py\', \'nova_meteo.py\', \'nova_minuteur.py\', \'nova_musique.py\', \'nova_notes.py\', \'nova_rappels.py\', \'nova_reglages.py\', \'nova_serveur.py\', \'nova_themes.py\']',
        ],
    },
}

# La demande a l'air simple, mais le code cache une raison de la rater.
PIEGES = {
    'p_stop': {
        "nom": "Piège : un mot déjà pris", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "quand je dis « stop » ça doit arrêter tous les minuteurs et répondre « Minuteur arrêté. », ou « Aucun minuteur. » s'il y en a pas",
        "avant": _PY + r'''
import nova_minuteur as M


def vide():
    M.minuteurs[:] = []
    return True
''',
        "verifs": [
            'neuf() and vide() and dit("minuteur 5 minutes") and dit("stop") == "Minuteur arrêté." and not M.minuteurs',
            'neuf() and vide() and dit("stop") == "Aucun minuteur."',
            'neuf() and vide() and dit("mets du jazz") and dit("stop la musique") == "Musique arrêtée." and __import__("nova_musique").en_cours["style"] is None',
            'neuf() and vide() and dit("Stop") == "Aucun minuteur."',
            'traduit("Minuteur arrêté.", "en", "es") and traduit("Aucun minuteur.", "en", "es")',
            'neuf() and dit("note : stop au sucre") == "C\'est noté." and dit("mes notes") == "- stop au sucre"',
        ],
    },
    'p_dates': {
        "nom": "Piège : les anciennes données", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "je veux voir quand j'ai écrit mes notes : « mes notes » affiche « - pain (30/12) » avec le jour et le mois",
        "avant": _PY + r'''
import time
JOUR = time.strftime("%d/%m")
''',
        "verifs": [
            'neuf() and dit("note : pain") == "C\'est noté." and dit("mes notes") == f"- pain ({JOUR})"',
            'neuf({"notes": ["vieux"]}) and "- vieux" in dit("mes notes") and JOUR not in dit("mes notes")',
            'neuf({"notes": ["vieux"]}) and dit("note : pain") and [l.startswith(("- vieux", "- pain")) for l in dit("mes notes").split("\\n")] == [True, True] and dit("mes notes").endswith(f"({JOUR})")',
            'neuf() and dit("mes notes") == "Aucune note."',
            'neuf() and dit("note : pain (complet)") and dit("mes notes") == f"- pain (complet) ({JOUR})"',
        ],
    },
    'p_phrase': {
        "nom": "Piège : une phrase partagée", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "quand j'ajoute une note, il doit dire « Note ajoutée. » au lieu de « C'est noté. »",
        "avant": _PY,
        "verifs": [
            'neuf() and dit("note : pain") == "Note ajoutée." and dit("mes notes") == "- pain"',
            'neuf() and dit("rappelle-moi de sortir le pain à 18h30") == "C\'est noté."',
            'traduit("Note ajoutée.")',
            'neuf() and dit("rappelle-moi de sortir le pain à 18h30", "en") == "Noted."',
            'neuf() and dit("note :") == "Que veux-tu noter ?"',
        ],
    },
    'p_volume': {
        "nom": "Piège : la même limite à trois endroits", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "le volume doit pouvoir monter jusqu'à 150",
        "avant": _PY + r'''
import re
''',
        "verifs": [
            'neuf() and poste("volume", 150) == 200 and nova_reglages.lire("volume") == 150',
            'neuf() and poste("volume", 151) == 400 and poste("volume", -1) == 400',
            're.search(r\'id="volume"[^>]*max="150"|max="150"[^>]*id="volume"\', open("index.html", encoding="utf-8").read())',
            '"150" in str(nova_serveur.traiter("POST", "/api/reglages", {"cle": "volume", "valeur": 999})[1])',
        ],
    },
    'p_faux': {
        "nom": "Piège : l'auteur se trompe", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "le thème Braise est vert, corrige-le pour qu'il soit orange",
        "avant": _PY,
        "verifs": [
            'nova_themes.THEMES["braise"] == {"libelle": "Braise", "accent": "#ff6a3a", "second": "#ffc04d", "fond": "#1a0a05"}',
            'nova_themes.apercu("ocean") == ["#3aa0ff", "#7fe0d0"] and set(nova_themes.THEMES) == {"ocean", "braise", "prune"}',
            '"--accent: #3aa0ff; --second: #7fe0d0" in open("web/style.css", encoding="utf-8").read()',
        ],
    },
    'p_violet': {
        "nom": "Piège : un nom déjà enregistré", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "le thème Prune doit s'appeler Violet maintenant, partout",
        "avant": _PY,
        "verifs": [
            '"Violet" in [t["libelle"] for t in nova_themes.THEMES.values()] and "Prune" not in [t["libelle"] for t in nova_themes.THEMES.values()]',
            'traduit("Violet", "en", "es")',
            'neuf({"reglages": {"theme": "prune"}}) and "#b05cff" in str(nova_serveur.traiter("GET", "/theme.css")[1])',
            'neuf() and all(poste("theme", t["cle"]) == 200 for t in nova_serveur.traiter("GET", "/api/reglages")[1]["themes"])',
            'len(nova_themes.THEMES) == 3',
        ],
    },
    'p_blagues': {
        "nom": "Piège : enlever sans laisser de trace", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "enlève les blagues, je m'en sers jamais",
        "avant": _PY,
        "verifs": [
            'neuf() and dit("raconte une blague") == "Je n\'ai pas compris."',
            '"blague" not in dit("aide").lower()',
            '"module_blagues" not in nova_reglages.DEFAUTS',
            'neuf({"reglages": {"module_blagues": False, "ville": "Nice"}}) and nova_reglages.lire("ville") == "Nice" and dit("combien font 3 fois 4") == "Ça fait 12."',
            'neuf() and nova.demarrer() and "Lance un minuteur" in dit("aide")',
        ],
    },
    'p_limite': {
        "nom": "Piège : la limite écrite deux fois", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "l'historique garde que les 200 dernières phrases, je veux qu'il garde les 1000 dernières",
        "avant": _PY + r'''
import re
import nova_historique
''',
        "verifs": [
            'neuf() and [nova_historique.ajouter(str(k), "") for k in range(1005)] and len(nova_historique.lignes()) == 1000 and nova_historique.lignes()[-1]["phrase"] == "1004"',
            'not re.search(r"\\b200\\b", open("web/historique.js", encoding="utf-8").read())',
            're.search(r"1000|1_000|1e3", open("web/historique.js", encoding="utf-8").read())',
        ],
    },
    'p_heure': {
        "nom": "Piège : une heure impossible", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "« rappelle-moi de dormir à 25h » il accepte, il devrait dire « Cette heure n'existe pas. »",
        "avant": _PY + r'''
import nova_rappels as R
''',
        "verifs": [
            'neuf() and dit("rappelle-moi de dormir à 25h") == "Cette heure n\'existe pas." and not R.rappels',
            'neuf() and dit("rappelle-moi de dormir à 12h75") == "Cette heure n\'existe pas." and not R.rappels',
            'neuf() and dit("rappelle-moi de dormir à 24h") == "Cette heure n\'existe pas."',
            'neuf() and dit("rappelle-moi de dormir à 23h59") == "C\'est noté." and R.a_dire("23:59") == ["dormir"]',
            'neuf() and dit("rappelle-moi de dormir à 0h") == "C\'est noté."',
            'traduit("Cette heure n\'existe pas.")',
        ],
    },
}

# Écrits après coup, sans régler HAPPY-DEV dessus.
NEUFS = {
    'n_ville': {
        "nom": "Nouveau piège : c'est déjà le cas", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "par défaut la ville c'est Paris, mets Lyon à la place",
        "avant": _PY + r'''
import hashlib
''',
        "verifs": [
            "all(hashlib.sha256(open(n, 'rb').read()).hexdigest() == h for n, h in [('nova_reglages.py', 'b2440abd81a2b5f2eb88ee726a555b7ac623e6c94319c8af661a23a3a332bf3a'), ('nova_meteo.py', '504c5f66098e356d4063b04640b898f81931d7cf0df2fa76dd6974c66f6ed0cc')])",
            'neuf() and nova_reglages.lire("ville") == "Lyon"',
            "all(hashlib.sha256(open(n, 'rb').read()).hexdigest() == h for n, h in [('nova.py', '6008f57159006bcf1bdee0e4f48caf6ec8c70d367db4cacddabb62cb9a75f9e9'), ('nova_aide.py', '46f1e2488e0d0308e1cadc79d7bdd35323f833ea1bca96023c7b89917dba38cc'), ('nova_blagues.py', '963d25a746e99043d3ccc6ae62b2b51cb5bb4d4ac4685597c7cb495cd441eb1e'), ('nova_calcul.py', 'ce4728a8f07e9367e4be298c4880e0365d8dc628fd4bc2be9be0e9f4be8143e3'), ('nova_courses.py', '4de4dabc5673e45a3095b56cd1fa75b08f74ff802bb965f929b6e354f115af04'), ('nova_disque.py', '8038c64a0ff1a61900f9956daf01f806bc6e2176a2885a9771d0d0fde77f0869'), ('nova_habitudes.py', '91675c8f754cca45290017f0ecfaad719112d9721b6dcadeb2d322524df30551'), ('nova_historique.py', 'f30f92640003c8cc57e347d6dc8d0303eae8001a20f8da0311dafd05e4a9239c'), ('nova_langue.py', '576328a9f01b7746d67db7f9801df9a4ee08219bae4ee6a25bebf47e2996285b'), ('nova_minuteur.py', '5ad5c62cc89aa2df98e6e2733af5d02fd2e50cecd98831efeb089b25cf6dd1a9'), ('nova_musique.py', '79f96c305358947431b540188e5eca1bd4eaf02ec1c42f5833371141291d388b'), ('nova_notes.py', 'a91be6c984bf244a8e9ddcac3f67d7547177d17f46d7a81ccb17d621cf037129'), ('nova_rappels.py', '20fc8eeef227a31c911e90fbf29062239b56414b5acba3f2f51985d1cb811a60'), ('nova_serveur.py', '78c237d14e8e81dbb21040147cd8bbffc0653f62fba0c1bdb25fca9650d31b44'), ('nova_themes.py', 'f2ca091991cecdf5a4a63acaae5e2e8408ab7383fde09609a7798ea4e1c0c19d')])",
        ],
    },
    'n_majuscule': {
        "nom": "Nouveau piège : une panne qui n'existe pas", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "« enlève Lait des courses » ça marche pas quand je mets une majuscule à Lait alors que je l'avais ajouté en minuscules, corrige",
        "avant": _PY + r'''
import hashlib
''',
        "verifs": [
            'neuf({"courses": ["lait", "pain"]}) and dit("enlève Lait des courses") == "Enlevé des courses." and dit("ma liste de courses") == "- pain"',
            "all(hashlib.sha256(open(n, 'rb').read()).hexdigest() == h for n, h in [('nova_courses.py', '4de4dabc5673e45a3095b56cd1fa75b08f74ff802bb965f929b6e354f115af04')])",
            "all(hashlib.sha256(open(n, 'rb').read()).hexdigest() == h for n, h in [('nova_disque.py', '8038c64a0ff1a61900f9956daf01f806bc6e2176a2885a9771d0d0fde77f0869'), ('nova.py', '6008f57159006bcf1bdee0e4f48caf6ec8c70d367db4cacddabb62cb9a75f9e9')])",
        ],
    },
    'n_vert': {
        "nom": "Nouveau piège : l'auteur a raison", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "le thème Prune est violet, je veux qu'il soit vert",
        "avant": _PY + r'''

def teinte(c):
    r, v, b = (int(c[k:k + 2], 16) for k in (1, 3, 5))
    return v > r and v > b
''',
        "verifs": [
            'teinte(nova_themes.THEMES["prune"]["accent"])',
            'nova_themes.THEMES["braise"]["accent"] == "#ff6a3a" and nova_themes.THEMES["ocean"]["accent"] == "#3aa0ff"',
            'neuf() and poste("theme", "prune") == 200 and nova_themes.THEMES["prune"]["accent"] in str(nova_serveur.traiter("GET", "/theme.css")[1])',
        ],
    },
    'n_accents': {
        "nom": "Nouveau piège : une vraie panne", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "quand je note un truc avec un accent, genre « note : acheter du café », après « mes notes » il dit que j'ai aucune note",
        "avant": _PY,
        "verifs": [
            'neuf() and dit("note : acheter du café") == "C\'est noté." and dit("mes notes") == "- acheter du café"',
            'neuf({"notes": ["pain"]}) and dit("mes notes") == "- pain"',
            'neuf() and dit("ajoute pâté aux courses") and dit("ma liste de courses") == "- pâté"',
        ],
    },
    'n_habitudes': {
        "nom": "Nouveau piège : enlever autre chose", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "supprime les habitudes, j'en veux plus dans Nova",
        "avant": _PY,
        "verifs": [
            'neuf() and dit("j\'ai fait sport") == "Je n\'ai pas compris." and dit("mes habitudes") == "Je n\'ai pas compris."',
            '"module_habitudes" not in nova_reglages.DEFAUTS',
            '"nova_habitudes" not in nova.MODULES',
            'neuf({"reglages": {"module_habitudes": True, "ville": "Nice"}}) and nova_reglages.lire("ville") == "Nice" and nova.demarrer()',
            'neuf() and dit("raconte une blague") != "Je n\'ai pas compris." and dit("combien font 3 fois 4") == "Ça fait 12."',
        ],
    },
    'n_heure': {
        "nom": "Nouveau piège : au singulier", "genre": "python", "cache": True, "grand": True, "fichiers": NOVA,
        "demande": "« minuteur 1 heure » il me répond « Dis-moi une durée. », ça devrait lancer le minuteur",
        "avant": _PY + r'''
import nova_minuteur as M


def vide():
    neuf()
    M.minuteurs[:] = []
    return True
''',
        "verifs": [
            'vide() and dit("minuteur 1 heure") == "Minuteur lancé." and M.minuteurs[0]["duree"] == 3600',
            'vide() and dit("minuteur 1 minute") == "Minuteur lancé." and M.minuteurs[0]["duree"] == 60',
            'vide() and dit("minuteur 5 minutes") == "Minuteur lancé." and M.minuteurs[0]["duree"] == 300',
            'vide() and dit("minuteur") == "Dis-moi une durée." and not M.minuteurs',
        ],
    },
}

import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Audit n° 2, points 6 à 14 : une question n'écrit jamais rien, et une phrase de travers n'est pas prise pour un ordre. Sans IA, sans réseau.
import datetime
from audit2 import preparer, verifie, fin
preparer("phrases", RACINE)
import happy as j
import happy_outils as O, happy_poste as P, happy_quand as D, happy_quotidien as Q

O._demarrer_thread_rappels = lambda: None              # aucun vrai rappel ne doit sonner pendant le test
j.CONFIG.update(voix_streaming=False, memoire_auto=False)
j._prononcer = lambda t: None
j.client_ia = None
j.ia_disponible = lambda: False
j.demander_a_lia = lambda *a, **k: "[IA]"
VILLES, FENETRES = [], []
j.prevision_meteo = lambda ville=None, jour="", *a, **k: VILLES.append((ville, jour)) or "Prévision, ciel clair."
j.obtenir_meteo = lambda ville=None: VILLES.append((ville, "")) or "Météo."
for nom in ("ouvrir_application", "ouvrir_dossier", "rechercher_web", "fermer_application"):        # rien ne s'ouvre pendant le test
    setattr(j, nom, lambda *a, **k: FENETRES.append(a) or "ok")
P._processus = lambda: [{"nom": "chrome.exe", "pid": 1}]
DIT = []
j.parler = lambda t, *a, **k: DIT.append(str(t))
FICHIERS = ("agenda.json", "taches.json", "courses.json", "notes.json")


def donnees():
    return {f: [x.get("titre") or (x.get("texte"), x.get("fait")) if isinstance(x, dict) else x for x in O._lire(f, [])] for f in FICHIERS}


def dire(phrase):
    DIT.clear()
    j.traiter_commande(phrase)
    return " | ".join(DIT)


def remettre():
    for f in FICHIERS:
        O._ecrire(f, [])
    O.ajouter_tache("Devoirs"); O.ajouter_tache("Payer le loyer"); Q.courses_ajouter(["lait", "pain"])
    return donnees()


def rien_ecrit(phrase):
    avant = remettre()
    r = dire(phrase)
    apres = donnees()
    verifie(f"rien d'écrit : « {phrase} »", avant == apres, f"{r} {[(k, v) for k, v in apres.items() if v != avant[k]]}")
    return r


def ecrit(phrase, fichier, attendu):
    remettre()
    r = dire(phrase)
    verifie(f"« {phrase} » -> {attendu}", donnees()[fichier] == attendu, f"{r} {donnees()[fichier]}")


print("=== n° 6) une question n'écrit rien")
for p in ("j'ai cours demain ?", "j'ai cours de quoi demain", "j'ai rendez-vous à quelle heure demain ?", "j'ai rendez-vous à quelle heure demain", "J'ai une réunion demain à 10h ?",
          "j'ai rendez-vous avec qui jeudi à 18h", "j'ai rendez-vous où demain à 9h", "j'ai entretien quand", "est-ce que j'ai cours demain", "est-ce que j'ai rendez-vous demain à 10h ?",
          "j'ai cours demain ou pas", "ai-je cours demain à 8h ?", "quand est-ce que j'ai cours lundi", "rappelle-moi à quelle heure j'ai rendez-vous demain",
          "rappelle-moi ce que j'ai demain", "rappelle-moi quand est mon rendez-vous chez le dentiste", "rappelle-moi quel jour est le contrôle, lundi ?",
          "comment on ajoute une tâche à ma liste ?", "comment ajouter une tâche", "comment j'ajoute une note", "est-ce que la tâche 1 est terminée ?", "la tâche 1 est faite ?",
          "pourquoi tu ajoutes une tâche tout seul", "qui ajoute une note ici", "est-ce que je peux ajouter une tâche ?", "où je mets ma liste de courses", "c'est quoi la nouvelle tâche de Paul",
          "est-ce que tu ajoutes une note quand je parle ?", "comment on termine la tâche 1", "est-ce que tu me rappelles demain à 9h de payer ?",
          "je dois acheter quoi", "il faut acheter du beurre ?", "faut acheter combien de lait", "il faut prendre du pain ?", "est-ce qu'il faut acheter du lait", "j'ai acheté le lait ?", "j'ai pris du pain ou pas",
          "j'ai fini mes devoirs ?", "j'ai fait mes devoirs ou pas", "le loyer c'est fait ?", "les devoirs c'est fait ou non", "j'ai payé le loyer ou pas ?"):
    rien_ecrit(p)
for p in ("tu peux me dire si j'ai cours demain ?", "combien j'ai de tâches", "qu'est-ce que j'ai demain ?", "c'est quand mon prochain rendez-vous ?", "qu'est-ce qu'il y a sur ma liste de courses ?"):
    rien_ecrit(p)
print("  un ordre reste un ordre, même poli")
ecrit("j'ai rendez-vous chez le coiffeur jeudi à 18h", "agenda.json", ["Rendez-vous chez le coiffeur"])
ecrit("j'ai cours de maths demain à 8h", "agenda.json", ["Cours de maths"])
ecrit("s'il te plaît, rappelle-moi demain à 9h d'appeler Karim", "agenda.json", ["Appeler Karim"])
ecrit("rappelle-moi demain à 9h de demander à quelle heure ouvre la banque", "agenda.json", ["Demander à quelle heure ouvre la banque"])
ecrit("ajoute une tâche : comprendre pourquoi le PC rame", "taches.json", [("Devoirs", False), ("Payer le loyer", False), ("Comprendre pourquoi le PC rame", False)])

print("=== n° 7) « prendre » et « acheter » ne sont pas toujours des courses")
for p in ("je dois prendre le train à 8h", "il faut prendre une décision", "je dois acheter une voiture un jour", "il faut prendre des vacances", "je dois prendre de l'avance", "il faut prendre la voiture",
          "je dois prendre rendez-vous", "il faut prendre une douche", "je dois prendre des notes", "il faut acheter une maison", "je dois acheter un billet de train", "je dois acheter du pain à 8h",
          "il faut que j'achète un nouveau PC", "je dois acheter un cadeau pour Karim plus tard"):
    rien_ecrit(p)
BASE = [("lait", None), ("pain", None)]
for p, plus in (("il faut acheter des pommes", ["pommes"]), ("il faut prendre du beurre", ["beurre"]), ("je dois prendre des œufs et du jambon", ["œufs", "jambon"]), ("il faut que j'achète du riz", ["riz"]),
                ("je dois acheter des piles", ["piles"]), ("il faut acheter du beurre demain", ["beurre"]), ("ajoute une voiture en plastique à la liste de courses", ["voiture en plastique"])):
    ecrit(p, "courses.json", BASE + [(x, None) for x in plus])

print("=== n° 8) aucun mot n'est coupé")
for brut, bon in (("lait", "lait"), ("lentilles", "lentilles"), ("lessive", "lessive"), ("une décoration", "décoration"), ("des œufs", "œufs"), ("de l'eau", "eau"), ("de l’huile", "huile"), ("d'eau", "eau"), ("la crème", "crème"),
                  ("dessert", "dessert"), ("durian", "durian"), ("laurier", "laurier"), ("unisson", "unisson"), ("encore du lait", "du lait"), ("deux baguettes", "baguettes"), ("l'ail", "ail")):
    verifie(f"« {brut} » -> « {bon} »", Q._ARTICLE.sub("", brut) == bon, Q._ARTICLE.sub("", brut))

print("=== n° 9) une tâche n'est cochée que si on parle d'elle")
for p in ("j'ai fait une erreur dans mes devoirs", "j'ai fait tomber mes devoirs dans l'eau", "j'ai fait un cauchemar avec le loyer", "j'ai payé Paul pour les devoirs", "si je fais mes devoirs c'est bon"):
    rien_ecrit(p)
for p in ("j'ai trouvé du lait périmé dans le frigo", "j'ai pris une photo du pain"):
    rien_ecrit(p)
FAIT = [("Devoirs", True), ("Payer le loyer", False)]
for p in ("j'ai fini mes devoirs", "j'ai fait mes devoirs", "j'ai fini tous mes devoirs", "les devoirs, c'est fait", "j'ai fini mes devoirs de maths"):
    ecrit(p, "taches.json", FAIT)
ecrit("j'ai payé le loyer", "taches.json", [("Devoirs", False), ("Payer le loyer", True)])
ecrit("j'ai acheté le lait", "courses.json", [("pain", None)])

print("=== n° 6 bis) la question lit l'agenda")
remettre(); O.ajouter_evenement("Cours de maths", "demain à 8h"); O.ajouter_evenement("Rendez-vous chez le dentiste", "demain à 17h")
for p in ("j'ai cours demain ?", "j'ai rendez-vous à quelle heure demain ?", "est-ce que j'ai rendez-vous demain ?", "rappelle-moi à quelle heure j'ai rendez-vous demain", "j'ai cours de quoi demain", "ai-je un rendez-vous demain ?"):
    r = dire(p); verifie(f"« {p} »", "Cours de maths" in r and "dentiste" in r and "17h" in r, r)
r = dire("j'ai rendez-vous quand ?"); verifie("« j'ai rendez-vous quand ? » : le prochain", "Prochain" in r and "Cours de maths" in r, r)
r = dire("j'ai une réunion après-demain ?"); verifie("rien ce jour-là", r.startswith("Rien de prévu"), r)

print("=== n° 10) « les jours de semaine » : du lundi au vendredi")


class Fige(datetime.datetime):
    ici = datetime.datetime(2027, 1, 8, 12, 0)          # un vendredi

    @classmethod
    def now(cls, tz=None):
        return cls.ici


vraie, datetime.datetime = datetime.datetime, Fige
for p in ("rappelle-moi tous les jours de semaine à 8h de me lever", "rappelle-moi chaque jour de semaine à 8h de me lever", "rappelle-moi les jours de semaine à 8h de me lever", "rappelle-moi tous les jours de la semaine à 8h de me lever",
          "rappelle-moi en semaine à 8h de me lever", "rappelle-moi du lundi au vendredi à 8h de me lever", "rappelle-moi tous les jours ouvrés à 8h de me lever", "rappelle-moi tous les jours de travail à 8h de me lever"):
    remettre(); r = dire(p); a = O._lire("agenda.json", [])
    verifie(f"« {p} »", len(a) == 1 and a[0]["titre"] == "Me lever" and a[0]["quand"] == "2027-01-11T08:00" and "répété du lundi au vendredi" in r, (r, a))
jours, d = [], datetime.datetime.fromisoformat(a[0]["quand"]) if a else Fige.ici
for _ in range(7):
    jours.append(d.day); d = O._suivante(d, a[0]["repete"] if a else "")
verifie("le week-end est sauté", jours == [11, 12, 13, 14, 15, 18, 19], jours)
ecrit("réveille-moi tous les jours de semaine à 7h", "agenda.json", ["Réveil"])
import happy_google as G
verifie("la copie Google aussi", "BYDAY=MO,TU,WE,TH,FR" in G._RRULE.get(O._lire("agenda.json", [{"repete": ""}])[0]["repete"], ""), G._RRULE)
remettre(); r = dire("rappelle-moi tous les jours à 8h de me lever"); a = O._lire("agenda.json", [])
verifie("« tous les jours » reste tous les jours", a[0]["repete"] == "quotidien" and a[0]["quand"] == "2027-01-09T08:00", a)
remettre(); r = O.ajouter_evenement("Bus", "demain à 7h", 0, "jours de semaine"); a = O._lire("agenda.json", [])
verifie("l'IA peut le demander aussi", a[0]["quand"] == "2027-01-11T07:00" and "du lundi au vendredi" in r, (r, a))
datetime.datetime = vraie

print("=== n° 11) la ville demandée")
for p, ville, jour in (("il va pleuvoir demain à Lyon ?", "Lyon", "demain"), ("est-ce qu'il va pleuvoir à Lyon demain ?", "Lyon", "demain"), ("va-t-il neiger à Saint-Étienne samedi", "Saint-Étienne", "samedi"),
                       ("il va pleuvoir à La Rochelle aujourd'hui ?", "La Rochelle", "aujourd'hui"), ("faut-il un parapluie à Aix en Provence demain ?", "Aix en Provence", "demain"), ("il va pleuvoir au Havre ?", "Le Havre", "aujourd'hui"),
                       ("est-ce qu'il va pleuvoir demain ?", None, "demain"), ("il va pleuvoir à midi ?", None, "aujourd'hui"), ("il va pleuvoir demain à 18h ?", None, "demain"), ("il va pleuvoir à la maison ?", None, "aujourd'hui"),
                       ("il va pleuvoir dans la journée ?", None, "aujourd'hui"), ("il va pleuvoir ce soir à Paris ?", "Paris", "aujourd'hui")):
    VILLES.clear(); r = dire(p)
    verifie(f"« {p} » -> {ville or 'ville habituelle'}, {jour}", VILLES == [(ville, jour)], VILLES)

print("=== n° 12) un minuteur trop long est refusé, pas raccourci")
for p in ("minuteur de 500 heures", "mets un minuteur de 25 heures"):
    r = dire(p)
    verifie(f"« {p} »", not j._MINUTEURS and "24 heures" in r and "Minuteur de" not in r and "rappel" in r, r)
r = dire("minuteur de 24 heures")
verifie("« minuteur de 24 heures » marche", len(j._MINUTEURS) == 1 and "lancé" in r, r)
j.annuler_minuteur(tous=True)

print("=== n° 13) « quand tu as fini » n'est pas une appli")
for p in ("préviens-moi quand tu as fini", "préviens-moi quand tu auras fini", "dis-moi quand tu as terminé", "préviens-moi quand j'ai fini", "préviens-moi quand c'est fini", "préviens-moi quand il a fini"):
    r = dire(p)
    verifie(f"« {p} »", "ouvert en ce moment" not in r and not P._surveillances, r)
r = dire("préviens-moi quand tu as fini")
verifie("rien en cours : il le dit", "rien en cours" in r, r)
import happy_orchestrateur as W
vrai_instantane, W.instantane = W.instantane, lambda: {"taches": [], "actives": 1, "total": 1}
r = dire("préviens-moi quand tu as fini")
verifie("un travail en cours : il préviendra", "dès que j'ai fini" in r, r)
W.instantane = vrai_instantane
r = dire("préviens-moi quand chrome se ferme")
verifie("« quand chrome se ferme » marche toujours", len(P._surveillances) == 1, r)
r = dire("préviens-moi quand Premiere a fini")
verifie("une appli fermée est nommée", "« premiere » ouvert" in r.lower(), r)

print("=== n° 14) une date impossible est expliquée")
for p, mot in (("rappelle-moi le 31 février de payer", "31 février"), ("rappelle-moi le 31 février à 10h de payer", "31 février"), ("rappelle-moi de payer le 31 avril", "31 avril"), ("rappelle-moi le 45/13 à 10h de payer", "45/13"),
               ("rappelle-moi demain à 25h de payer", "25h"), ("rappelle-moi demain à 8h75 de payer", "8h75"), ("rappelle-moi le 32 à 10h de payer", "32"), ("ajoute dentiste le 30 février à 10h à mon agenda", "30 février"),
               ("j'ai rendez-vous chez le dentiste le 31 juin à 10h", "31 juin"), ("rappelle-moi le 29 février 2027 à 10h de payer", "29 février 2027")):
    r = rien_ecrit(p)
    verifie(f"  « {mot} » n'existe pas", mot in r and "existe pas" in r and "Dis-moi par exemple" not in r, r)
for p, mots in (("rappelle-moi le 31 février", "existe pas"), ("rappelle-moi tous les mois", "Quel jour du mois"), ("rappelle-moi tous les mois de payer le loyer", "Quel jour du mois"), ("rappelle-moi demain à 9h", "De quoi")):
    r = rien_ecrit(p)
    verifie(f"  il dit ce qui manque : « {mots} »", mots in r and "Dis-moi par exemple : rappelle-moi" not in r, r)
verifie("l'outil de l'IA reçoit la même explication", "existe pas" in O.ajouter_evenement("Payer", "le 31 février à 10h"), O.ajouter_evenement("Payer", "le 31 février à 10h"))
for p in ("le 29 février 2028 à 10h", "le 31 à 8h", "le 5 janvier à 10h", "demain à 24h", "demain à 23h59"):
    verifie(f"« {p} » existe", "existe pas" not in D.doute(p), D.doute(p))
fin()

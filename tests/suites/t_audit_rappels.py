import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.4 (audit, point 3) : des rappels justes, au bon moment, répétés quand on le demande ; dans le doute, HAPPY demande et ne note rien.
import datetime, os, re, sys, tempfile
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_audit_rappels_")
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_outils as O, happy_quotidien as Q
j.parler = lambda *a, **k: None
O._demarrer_thread_rappels = lambda: None              # aucun vrai rappel ne doit sonner pendant le test


class Fige(datetime.datetime):
    """L'heure du test : elle avance à la main."""
    ici = datetime.datetime(2026, 12, 27, 11, 30)       # un dimanche

    @classmethod
    def now(cls, tz=None):
        return cls.ici


datetime.datetime = Fige
DIM = Fige.ici
MER = datetime.datetime(2026, 12, 30, 11, 30)


def verifie(nom, vrai):
    print("  ", "ok  " if vrai else "FAUX", nom)


def rappel(phrase, quand=DIM):
    """(réponse, événement noté ou None)"""
    Fige.ici = quand
    O._ecrire("agenda.json", [])
    r = Q.repondre(phrase) or ""
    a = O._lire("agenda.json", [])
    return r, (a[0] if len(a) == 1 else None)


print("=== 1) les dates")
for phrase, bon in (("le 15 à 10h", "2027-01-15T10:00"), ("le quinze à dix heures", "2027-01-15T10:00"), ("le 31 à 8h", "2026-12-31T08:00"), ("demain à sept heures", "2026-12-28T07:00"),
                    ("demain sept heures et demie", "2026-12-28T07:30"), ("demain à vingt et une heures quinze", "2026-12-28T21:15"), ("demain à 8h et quart", "2026-12-28T08:15"),
                    ("après-demain à 7h moins le quart", "2026-12-29T06:45"), ("demain à huit heures moins dix", "2026-12-28T07:50"), ("demain à midi et demi", "2026-12-28T12:30"),
                    ("demain à sept heures du soir", "2026-12-28T19:00"), ("lundi en huit", "2027-01-04T09:00"), ("lundi en huit à 14h", "2027-01-04T14:00"), ("dimanche prochain à 15h", "2027-01-03T15:00"),
                    ("lundi prochain à 9h", "2026-12-28T09:00"), ("dans trois semaines à 14h", "2027-01-17T14:00"), ("dans deux jours à huit heures", "2026-12-29T08:00"), ("dans un mois à 10h", "2027-01-27T10:00"),
                    ("dans une heure et demie", "2026-12-27T13:00"), ("dans 1h30", "2026-12-27T13:00"), ("dans vingt-cinq minutes", "2026-12-27T11:55"), ("dans trois quarts d'heure", "2026-12-27T12:15"),
                    ("dans une demi-heure", "2026-12-27T12:00"), ("mardi 5 à 10h", "2027-01-05T10:00"), ("le 5 janvier à 10h", "2027-01-05T10:00"), ("le 1er janvier à midi", "2027-01-01T12:00"),
                    ("le 25/01 à 14h", "2027-01-25T14:00"), ("ce soir à minuit", "2026-12-28T00:00"), ("le 5 du mois prochain à 9h", "2027-01-05T09:00"), ("mardi de la semaine prochaine à 9h", "2027-01-05T09:00"),
                    ("ce soir", "2026-12-27T20:00"), ("vendredi 18h", "2027-01-01T18:00"), ("à 18h", "2026-12-27T18:00"), ("à 8h", "2026-12-28T08:00"), ("2027-02-03 14:30", "2027-02-03T14:30")):
    if phrase == "mardi de la semaine prochaine à 9h":
        bon = "2026-12-29T09:00"                        # un dimanche : la semaine prochaine commence demain
    r = O.analyser_quand(phrase, DIM)
    verifie(f"« {phrase} »" + ("" if r and r.isoformat().startswith(bon) else f" -> {r}"), bool(r) and r.isoformat().startswith(bon))
for phrase in ("le 32 à 10h", "demain à 25h", "le 31 février", "quand ça me chante"):
    verifie(f"« {phrase} » n'existe pas", O.analyser_quand(phrase, DIM) is None)

print("=== 2) les rappels répétés")
for phrase, titre, quand, code, regle in (
        ("rappelle-moi tous les jours à 9h de prendre mon médicament", "Prendre mon médicament", "2026-12-28T09:00", "quotidien", "tous les jours"),
        ("rappelle-moi chaque lundi à 8h de sortir les poubelles", "Sortir les poubelles", "2026-12-28T08:00", "hebdomadaire", "chaque lundi"),
        ("rappelle-moi le lundi à 8h de sortir les poubelles", "Sortir les poubelles", "2026-12-28T08:00", "hebdomadaire", "chaque lundi"),
        ("rappelle-moi de sortir les poubelles tous les mardis à vingt heures", "Sortir les poubelles", "2026-12-29T20:00", "hebdomadaire", "chaque mardi"),
        ("rappelle-moi tous les soirs à 21h30 de fermer les volets", "Fermer les volets", "2026-12-27T21:30", "quotidien", "tous les jours"),
        ("rappelle-moi le 5 de chaque mois à 10h de payer le loyer", "Payer le loyer", "2027-01-05T10:00", "mensuel", "le 5 de chaque mois"),
        ("ajoute cours de piano tous les mercredis à 17h à mon agenda", "Cours de piano", "2026-12-30T17:00", "hebdomadaire", "chaque mercredi"),
        ("rappelle-moi lundi à 8h de sortir les poubelles", "Sortir les poubelles", "2026-12-28T08:00", "aucune", ""),
        ("rappelle-moi le lundi 4 janvier à 8h de rendre le livre", "Rendre le livre", "2027-01-04T08:00", "aucune", "")):
    r, ev = rappel(phrase)
    bon = bool(ev) and (ev["titre"], ev["quand"], ev["repete"], ev.get("repetition", "")) == (titre, quand, code, regle)
    verifie(f"« {phrase} »" + ("" if bon else f" -> {r} {ev}"), bon)
    verifie("   la réponse dit la règle", ("répété" in r) == bool(regle) and regle in r)
r, ev = rappel("réveille-moi tous les jours à sept heures")
verifie("le réveil aussi se répète", bool(ev) and ev["repete"] == "quotidien" and ev["quand"] == "2026-12-28T07:00" and r.startswith("Réveil programmé"))
Fige.ici = datetime.datetime(2027, 1, 31, 8, 0)
O._ecrire("agenda.json", [{"id": 1, "titre": "Loyer", "quand": "2027-01-31T08:00", "avant": 0, "repete": "mensuel", "jour_mois": 31, "alerte": False}])
j._alerter = lambda *a, **k: None
suite = []
for _ in range(3):
    O._verifier_rappels(); q = O._lire("agenda.json", [])[0]["quand"]; suite.append(q[:10]); Fige.ici = datetime.datetime.fromisoformat(q)
verifie(f"le 31 de chaque mois revient au 31 après février : {suite}", suite == ["2027-02-28", "2027-03-31", "2027-04-30"])

print("=== 3) un titre propre")
for phrase, titre, quand in (("rappelle-moi demain à sept heures d'appeler Karim", "Appeler Karim", "2026-12-28T07:00"),
                             ("rappelle-moi à sept heures moins le quart d'appeler Karim", "Appeler Karim", "2026-12-28T06:45"),
                             ("rappelle-moi le 15 à 10h de rappeler la banque", "Rappeler la banque", "2027-01-15T10:00"),
                             ("rappelle-moi dans trois semaines à 14h de rendre le livre", "Rendre le livre", "2027-01-17T14:00"),
                             ("rappelle-moi à 18h de préparer la réunion de demain", "Préparer la réunion de demain", "2026-12-27T18:00"),
                             ("rappelle-moi dans 10 minutes de préparer la réunion de 14h", "Préparer la réunion de 14h", "2026-12-27T11:40"),
                             ("rappelle-moi demain à 8h de prendre le 15", "Prendre le 15", "2026-12-28T08:00"),
                             ("ajoute réunion demain de 14h à 16h à mon agenda", "Réunion", "2026-12-28T14:00")):
    r, ev = rappel(phrase)
    bon = bool(ev) and (ev["titre"], ev["quand"]) == (titre, quand)
    verifie(f"« {phrase} »" + ("" if bon else f" -> {r} {ev}"), bon)

print("=== 4) la réponse relit le jour, la date et l'heure")
for phrase, relu in (("rappelle-moi demain à 8h30 d'appeler le dentiste", "demain, lundi 28 décembre à 8h30"), ("rappelle-moi ce soir à 21h d'appeler Léa", "aujourd'hui, dimanche 27 décembre à 21h"),
                     ("rappelle-moi vendredi à 18h de sortir", "vendredi 1er janvier 2027 à 18h")):
    r, ev = rappel(phrase)
    verifie(f"« {phrase} » -> {relu}", bool(ev) and relu in r)

print("=== 5) refusé ou douteux : une question, et rien de noté")
for phrase, jour in (("rappelle-moi hier à 10h d'appeler Karim", DIM), ("rappelle-moi aujourd'hui à 8h d'appeler Karim", DIM), ("rappelle-moi le 3 mars 2020 à 10h d'appeler Karim", DIM), ("rappelle-moi lundi dernier à 10h d'appeler Karim", DIM),
                     ("rappelle-moi vendredi prochain à 10h d'appeler Karim", MER), ("rappelle-moi mercredi en huit à 10h d'appeler Karim", MER), ("rappelle-moi lundi 5 janvier à 10h d'appeler Karim", DIM),
                     ("rappelle-moi demain à 7 d'appeler Karim", DIM), ("rappelle-moi demain à minuit d'appeler Karim", DIM), ("rappelle-moi demain ou mardi à 10h d'appeler Karim", DIM),
                     ("rappelle-moi demain à 9h ou 10h d'appeler Karim", DIM), ("rappelle-moi avant 18h d'appeler Karim", DIM), ("rappelle-moi après 18h d'appeler Karim", DIM), ("rappelle-moi chaque lundi et le 5 à 8h d'appeler Karim", DIM), ("rappelle-moi tous les jours d'appeler Karim", DIM),
                     ("rappelle-moi tous les 15 jours à 8h d'appeler Karim", DIM), ("rappelle-moi un lundi sur deux à 8h d'appeler Karim", DIM),
                     ("rappelle-moi tous les lundis et jeudis à 8h d'appeler Karim", DIM), ("rappelle-moi tous les jours sauf le dimanche à 8h d'appeler Karim", DIM), ("rappelle-moi toutes les deux semaines d'appeler Karim", DIM),
                     ("réveille-moi demain", DIM)):
    r, _ = rappel(phrase, jour)
    vide = O._lire("agenda.json", []) == []
    verifie(f"« {phrase} » -> {r}", bool(r) and vide)
Fige.ici = DIM; O._ecrire("agenda.json", [])
r = O.ajouter_evenement("Sport", "tous les lundis à 18h", 0, "aucune")
verifie("l'IA qui met la répétition dans la date", O._lire("agenda.json", [])[0]["repete"] == "hebdomadaire")
O._ecrire("agenda.json", []); r = O.ajouter_evenement("Sport", "2026-12-28 18:00", 0, "tous les lundis")
verifie("... ou la règle en toutes lettres", O._lire("agenda.json", [])[0]["repete"] == "hebdomadaire" and "chaque lundi" in O.consulter_agenda("demain"))
sys.stdout.flush(); os._exit(0)

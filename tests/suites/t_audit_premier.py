import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.4 (audit, points 10 et 16) : le premier lancement, sans aucune IA. De vraies réponses, la prochaine chose à faire, le minuteur et les calculs simples.
import os, sys, tempfile
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_audit_premier_")
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_pc as P
dit, minuteurs, ouvertes = [], [], []
j.parler = lambda x, *a, **k: dit.append(str(x))
j.lancer_minuteur = lambda minutes=0, libelle="", secondes=0: minuteurs.append((minutes * 60 + secondes, libelle)) or dit.append("Minuteur lancé.")
P.lancer_application = P.ouvrir_application = lambda *a, **k: ouvertes.append(a) or "ouvert"      # aucun vrai programme pendant un test


def verifie(nom, vrai):
    print("  ", "ok  " if vrai else "FAUX", nom)


def dire(p):
    dit.clear(); minuteurs.clear(); ouvertes.clear()
    j.traiter_commande(p)
    return " ".join(dit)


print("=== 1) sans IA :", "aucune" if not j.ia_disponible() else "PROBLÈME : une IA est branchée")
for groupe, phrases in (("aide", ("aide-moi", "Aide", "Happy, à l'aide !", "que sais-tu faire", "qu'est-ce que tu sais faire ?", "tu peux faire quoi", "tu sais faire quoi ?", "que peux-tu faire")),
                        ("configurer", ("comment te configurer", "comment je te configure ?", "comment on te règle", "par quoi je commence ?", "je commence par quoi")),
                        ("ia", ("comment avoir une IA gratuite", "comment avoir une ia gratuite ?", "où trouver une clé gratuite", "comment je connecte une IA", "comment brancher une ia"))):
    vues = {dire(p) for p in phrases}
    r = next(iter(vues))
    verifie(f"{groupe} : la même vraie réponse pour {len(phrases)} façons de demander", len(vues) == 1 and "Je n'ai pas accès à une IA" not in r)
    verifie(f"{groupe} : courte ({len(r)} caractères), avec la prochaine chose à faire", 80 < len(r) < 520 and "Mes IA" in r and "maintenant" in r.lower())
    print("      ", r)
for p in ("aide-moi à écrire une lettre", "quelle est la capitale du Pérou", "comment avoir une bonne note"):
    verifie(f"« {p} » : pas une demande d'aide sur HAPPY", "Je n'ai pas accès à une IA" in dire(p))
vraie = j.demander_a_lia; j.ia_disponible = lambda: True; j.demander_a_lia = lambda q, *a, **k: "(IA)"
verifie("avec une IA, c'est elle qui répond", "Mes IA" not in dire("que sais-tu faire"))
j.ia_disponible = lambda: False; j.demander_a_lia = vraie

print("=== 2) le minuteur")
for p, s in (("lance un minuteur de 5 minutes", 300), ("Happy, lance un minuteur de dix minutes", 600), ("démarre un chrono de 30 secondes", 30), ("mets un minuteur d'une heure et demie", 5400), ("minuteur 3 minutes", 180), ("lance le minuteur pour 1h30", 5400)):
    r = dire(p); verifie(f"« {p} »" + ("" if [m[0] for m in minuteurs] == [s] else f" -> {minuteurs} {r}"), [m[0] for m in minuteurs] == [s] and not ouvertes)
r = dire("lance un minuteur"); verifie("sans durée, il la demande", "durée" in r and not ouvertes and not minuteurs)

print("=== 3) les calculs")
for p, bon in (("15 % de 80", "12"), ("combien font 15 % de 80 ?", "12"), ("15 pour cent de 80", "12"), ("calcule 15% de 80", "12"), ("7,5 % de 200", "15"), ("racine de 16", "4"), ("racine carrée de 16", "4"), ("quelle est la racine carrée de 144 ?", "12"),
               ("combien fait racine de 2,25", "1,5"), ("ça fait combien 20% de 45", "9"), ("combien font 15 fois 23", "345"), ("calcule 17 % 5", "2")):
    r = dire(p); verifie(f"« {p} » -> {r}", r.rstrip(".").endswith("= " + bon))
verifie("outil « calculer » de l'IA", j._extras.calculer("15 % de 80").endswith("= 12") and j._extras.calculer("racine carrée de 16").endswith("= 4") and "pas pu" in j._extras.calculer("racine de -4"))
sys.stdout.flush(); os._exit(0)

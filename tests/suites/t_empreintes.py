import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Empreintes de visage et de voix : illisibles hors du compte Windows, effacées avec le profil, jamais perdues par erreur.
# Le chiffrement de Windows est imité (il dépend d'un « compte ») ; les empreintes sont tirées au hasard.
import sys, os, json, time, hashlib, random
MAISON = os.environ["HOME"] = os.path.abspath("home_empreintes_%d" % int(time.time()))
DONNEES = os.path.join(MAISON, ".happy"); os.makedirs(os.path.join(DONNEES, "profils", "aaaa1111"))
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy_coffre as C

COMPTE = ["Flo sur son PC"]
def faux_dpapi(donnees, chiffrer):
    marque = hashlib.sha256(COMPTE[0].encode()).digest()[:8]
    if chiffrer: return marque + bytes(b ^ 0x5A for b in donnees)
    if donnees[:8] != marque: raise OSError("DPAPI a refusé l'opération.")
    return bytes(b ^ 0x5A for b in donnees[8:])
C._dpapi, C.chiffre = faux_dpapi, lambda: True

def ecrire(nom, contenu):
    with open(os.path.join(DONNEES, nom), "w", encoding="utf-8") as f: f.write(contenu if isinstance(contenu, str) else json.dumps(contenu))
def brut(nom):
    p = os.path.join(DONNEES, nom)
    if not os.path.exists(p): return None
    with open(p, encoding="utf-8") as f: return f.read()
def lisible(nom):
    """Ce qu'un autre programme lirait dans le fichier : un nombre d'une empreinte, ou le nom d'un profil."""
    t = brut(nom) or ""
    return [m for m in (str(FLO[0]), str(LEA[0]), "principal", "aaaa1111") if m in t]

random.seed(3)
FLO, LEA, PARTI = ([round(random.gauss(0, 1), 6) for _ in range(128)] for _ in range(3))
AVANT = {"principal": {"emb": FLO, "t": 1}, "aaaa1111": {"emb": LEA, "t": 1}, "bbbb2222": {"emb": PARTI, "t": 1}}
ecrire("visages.json", AVANT); ecrire("voix_profils.json", AVANT)
ecrire("createur.cle", {})          # le PC du créateur : chez les autres, HAPPY efface le visage (t_visage, partie 0)
ecrire("profils.json", {"liste": [{"id": "aaaa1111", "nom": "Léa", "prenom": "Léa"}], "actif": "principal", "appareils": {}})

print("=== 1) premier lancement après la mise à jour")
print("   avant : lisible dans les fichiers :", lisible("visages.json"), lisible("voix_profils.json"))
import happy as j
import happy_visage as V, happy_locuteurs as L
P = j._profils
print("   après :", lisible("visages.json"), lisible("voix_profils.json"), "| format protégé :", C.protege(json.loads(brut("visages.json"))), C.protege(json.loads(brut("voix_profils.json"))))
print("   profil supprimé autrefois : son empreinte ne traîne plus :", V.connus(), L.connus())
print("   Flo est toujours reconnu :", V.identifier([x + .01 for x in FLO])["profil"], "| Léa aussi :", V.identifier([x + .01 for x in LEA])["profil"])

print("=== 2) supprimer un profil efface son visage et sa voix")
V._etat["dernier"] = {"profil": "aaaa1111", "score": .9, "t": time.time(), "inconnu": False}
print("  ", P.supprimer("aaaa1111")[1], "| restent :", V.connus(), L.connus(), "| dernier reconnu oublié :", V._etat["dernier"]["profil"] == "")
print("   Léa n'est plus reconnue :", V.identifier(LEA)["inconnu"])
ok, _ = P.creer("Tom"); tom = P.trouver_par_nom("Tom")["id"]
print("  ", P.supprimer(tom)[1])
print("   principal :", P.supprimer("principal")[1])

print("=== 3) dossier copié sur un autre PC : illisible là-bas, intact au retour")
COMPTE[0] = "un autre PC"; print("   visages lus :", V.connus(), "| HAPPY s'ouvre sans planter :", V.etat()["visages"])
COMPTE[0] = "Flo sur son PC"; print("   de retour :", V.connus())

print("=== 4) dans le doute, on n'efface rien")
V._ecrire({**V._lire(), "cccc3333": {"emb": LEA, "t": 1}})
ecrire("profils.json", '{"liste": [{"id": "ccc'); P.oublier_disparus(V); print("   liste des profils abîmée :", V.connus())
os.remove(os.path.join(DONNEES, "profils.json")); os.makedirs(os.path.join(DONNEES, "profils", "cccc3333")); P.oublier_disparus(V)
print("   liste absente, dossier encore là :", V.connus())
ecrire("profils.json", {"liste": [], "actif": "principal"}); P.oublier_disparus(V); print("   liste lisible, profil absent :", V.connus())

print("=== 5) Windows refuse de chiffrer un jour : l'empreinte n'est pas perdue, et se protège au lancement suivant")
def refus(donnees, chiffrer):
    if chiffrer: raise OSError("DPAPI a refusé l'opération.")
    return faux_dpapi(donnees, chiffrer)
C._dpapi = refus; V._ecrire({"principal": {"emb": FLO, "t": 2}}); print("   relue :", V.connus(), "| encore lisible :", lisible("visages.json")[:1] != [])
C._dpapi = faux_dpapi; print("   protégée ensuite :", C.proteger(V._chemin()), lisible("visages.json"), V.connus(), "| rien à refaire :", C.proteger(V._chemin()))

vrai, refus_n = os.replace, [2]
def tenu(a, b):
    if refus_n[0]: refus_n[0] -= 1; raise PermissionError("fichier utilisé par un autre programme")
    vrai(a, b)
C.os.replace = tenu; V._ecrire({"principal": {"emb": FLO, "t": 9}}); print("   fichier tenu un instant par un antivirus : enregistré quand même :", V._lire()["principal"]["t"] == 9)
refus_n[0] = 99
try: V._ecrire({"principal": {"emb": LEA, "t": 10}}); print("   tenu pour de bon : écrit !")
except PermissionError: pass
C.os.replace = vrai; print("   tenu pour de bon : l'ancienne empreinte reste :", V._lire()["principal"]["t"] == 9, "| aucun reste :", [f for f in os.listdir(DONNEES) if f.endswith(".tmp")])

print("=== 6) effacer la dernière empreinte ne laisse aucun fichier")
print("  ", V.oublier(), "| fichier :", brut("visages.json"), "|", L.oublier(), "| fichier :", brut("voix_profils.json"))
print("   une deuxième fois :", V.oublier(), L.oublier())

print("=== 7) l'outil du créateur lit le fichier protégé")
V._ecrire({"principal": {"emb": FLO, "t": 3}})
import cle_createur
cle_createur.DONNEES = DONNEES
print("   visages :", list(cle_createur._visages()), "| profil proposé :", cle_createur._profil_du_visage())

print("=== 8) macOS et Linux : pas de chiffrement, fichier lisible par toi seul")
C.chiffre = lambda: False; ecrire("visages.json", {"principal": {"emb": FLO, "t": 3}})
if os.name != "nt": os.chmod(V._chemin(), 0o644); C.proteger(V._chemin())
print("   droits :", oct(os.stat(V._chemin()).st_mode & 0o777) if os.name != "nt" else "0o600", "| relue :", V.connus())
sys.stdout.flush(); os._exit(0)

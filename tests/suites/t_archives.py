import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.0 : mémoire des conversations (SQLite + recherche plein texte, résumés par jour, secrets masqués).
import sys, os, time, json, datetime
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_archives_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
AR = j._archives
j._local = None
RESUMES = []


def creer(model, messages, **k):
    RESUMES.append(messages[-1]["content"][:60])
    return NS(choices=[NS(message=NS(content="- Tu as révisé les VLAN.\n- Tu as préparé l'oral de stage.", tool_calls=None))], usage=None)


j.client_ia = NS(chat=NS(completions=NS(create=creer)), models=NS(list=lambda: NS(data=[])))
j._REMPLACEMENT["dernier_controle"] = time.time()
AUJ = datetime.date.today()
T = lambda jours, h=10: time.mktime((AUJ - datetime.timedelta(days=jours)).timetuple()) + h * 3600

print("=== 1) archivage (et secrets masqués avant d'être écrits)")
AR._resume_lance["jour"] = AUJ.isoformat()                 # (pas de résumé en arrière-plan pendant le remplissage)
AR.archiver("Explique-moi les VLAN sur un switch Cisco", "Un VLAN sépare un switch en réseaux logiques : switchport access vlan 10…", quand=T(2))
AR.archiver("Comment je prépare mon oral de stage ?", "Structure : contexte, missions, compétences, bilan.", quand=T(2, 15))
FAUSSE_CLE = "gs" + "k_" + "ABCDEFGHIJKLMNOPQRSTUV"          # (fausse clé, écrite en morceaux pour le contrôle de publication)
AR.archiver(f"Ma clé c'est {FAUSSE_CLE} et mon mot de passe est Azerty123!", "D'accord.", quand=T(1))
AR.archiver("Quel temps demain ?", "Pluie légère, 9 °C.", quand=T(0, 0))      # minuit : toujours déjà passé, même la nuit
brut = AR._connexion().execute("SELECT question FROM echanges WHERE question LIKE 'Ma clé%'").fetchone()[0]
print("   enregistré :", brut)
print("   total :", AR.etat()["total"], "| FTS5 :", AR.FTS)

print("\n=== 2) recherche par sujet (accents et pluriels tolérés)")
for q in ("vlan", "les vlans cisco", "oral stage", "mot de passe Azerty"):
    print(f"   « {q} » ->", [l["question"][:40] for l in AR.chercher(q)])

print("\n=== 3) les dates en français")
ref = datetime.date(2026, 11, 20)                           # un vendredi
for t in ("hier", "avant-hier", "mardi", "vendredi", "le 12", "le 28", "le 3 octobre", "12/11", "de quoi on a parlé", "aujourd'hui"):
    d = AR.jour_depuis_texte(t, ref)
    print(f"   « {t} » ->", d.isoformat() if d else None)

print("\n=== 4) l'outil de l'IA : par jour (résumé fait une fois) et par sujet")
r = AR.chercher_conversations(jour=(AUJ - datetime.timedelta(days=2)).isoformat())
print("  ", r.splitlines()[0]); print("  ", r.splitlines()[1].split(" :")[0], "|", "révisé les VLAN" in r, "| échanges :", r.count("Utilisateur :"))
n = len(RESUMES); AR.chercher_conversations(jour=(AUJ - datetime.timedelta(days=2)).isoformat())
print("   résumé réutilisé (pas de 2e appel à l'IA) :", len(RESUMES) == n)
print("   pas de résumé pour aujourd'hui (journée en cours) :", AR.resume_du_jour(AUJ.isoformat()) == "")
r = AR.chercher_conversations("VLAN")
print("   par sujet :", r.count("Utilisateur :"), "passage(s) |", "DONNÉES" in r)
print("   « hier » dans la recherche :", AR.chercher_conversations("hier").count("Utilisateur :"), "échange(s)")
print("   rien :", AR.chercher_conversations("photosynthèse"))

print("\n=== 5) branché sur chaque échange, depuis le PC et le téléphone")
avant = AR.etat()["total"]
j._apres_echange("Quelle heure est-il ?", "Il est 14 h.")
j._local_lecteur.distant = True; j._apres_echange("Allume la lumière", "C'est fait."); j._local_lecteur.distant = False
print("   +", AR.etat()["total"] - avant, "| sources :", [l["source"] for l in AR.chercher("", jour=AUJ.isoformat())][-2:])

print("\n=== 6) désactivé / conservation / tout effacer")
AR.regler("actif", False); j._apres_echange("secret", "x"); print("   désactivé : rien d'ajouté :", AR.etat()["total"] == avant + 2)
AR.regler("actif", True)
AR.archiver("Très vieux message", "x", quand=time.time() - 400 * 86400)
AR.regler("jours", 30)
print("   plus de 30 jours supprimés :", AR.chercher("vieux") == [])
print("  ", AR.regler("effacer")["message"], "| reste :", AR.etat()["total"], "| recherche vide :", AR.chercher("vlan") == [])
print("   outil donné à l'IA pour « de quoi on a parlé hier » :",
      any(__import__("re").search(m, "de quoi on a parlé hier ?") for m, o in j.GROUPES_OUTILS_MODULES if isinstance(o, set) and "chercher_conversations" in o),
      "| téléphone :", "chercher_conversations" in j.OUTILS_DISTANT)

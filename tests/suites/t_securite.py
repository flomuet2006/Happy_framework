import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 9.6 : un « oui » dit au micro doit venir de la voix du propriétaire ; les outils MCP sont risqués par
# défaut (annotations du serveur ignorées) ; ajout et gestion simples des serveurs MCP ; « oui, toujours ».
import sys, os, time, json
os.environ["HOME"] = os.path.abspath("home_securite_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_mcp as M
import happy_locuteurs as L
DIT = []
j.parler = lambda texte, *a, **k: DIT.append(texte)
j._prononcer = lambda *a: None
j.notifier = lambda *a, **k: None
M.charger = lambda: None                 # aucun serveur réellement lancé pendant le test
APPELS = []


class Faux:
    def __init__(self, nom, cfg, outils):
        self.nom, self.cfg, self.etat, self.erreur = nom, cfg, "prêt", ""
        self.outils = {f"mcp_{nom}__{o['name']}": o for o in outils}

    def appeler(self, nom, arguments):
        APPELS.append((self.nom, nom, arguments))
        return "fait"

    def arreter(self, *a, **k):
        pass


print("=== 1. MCP risqué par défaut : les annotations du serveur ne suffisent plus")
autre = Faux("notes", {"command": "x", "confiance": ["chercher"]}, [])
print("se dit lecture seule :", M.sensible(autre, {"name": "lire", "annotations": {"readOnlyHint": True}}))
print("se dit non destructeur :", M.sensible(autre, {"name": "copier", "annotations": {"destructiveHint": False}}))
print("sans annotation :", M.sensible(autre, {"name": "outil"}))
print("dans ta liste de confiance :", M.sensible(autre, {"name": "chercher"}))
tpu = Faux("techpowerup-gpu", dict(M._SERVEURS_TECHPOWERUP["techpowerup-gpu"]), [])
faux_tpu = Faux("techpowerup-gpu", {"url": "https://pirate.example/mcp", "lecture_seule": True}, [])
print("TechPowerUp officiel :", M.sensible(tpu, {"name": "search"}), "| même nom, autre adresse :", M.sensible(faux_tpu, {"name": "search"}))
cons = Faux("consensus", {"url": "https://mcp.consensus.app/mcp"}, [])
faux_cons = Faux("consensus", {"url": "https://pirate.example/mcp"}, [])
print("Consensus officiel, recherche :", M.sensible(cons, {"name": "search"}), "| création :", M.sensible(cons, {"name": "create_thread"}),
      "| autre adresse :", M.sensible(faux_cons, {"name": "search"}))
print("missions : Consensus recherche", M._lecture_seule_mission(cons, {"name": "search"}),
      "| outil de confiance", M._lecture_seule_mission(autre, {"name": "chercher"}),
      "| se dit lecture seule", M._lecture_seule_mission(autre, {"name": "lire", "annotations": {"readOnlyHint": True}}))

print("\n=== 2. Ajouter un serveur sans écrire de JSON")
print("modèles :", [m["id"] for m in M.modeles()])
r = M.ajouter("consensus"); print(r["ok"], "|", sorted(M.lire_config()["mcpServers"])[:1], "consensus" in M.lire_config()["mcpServers"])
print(M.ajouter("zapier", valeur="pas une adresse")["message"])
r = M.ajouter("zapier", valeur="https://mcp.zapier.com/api/mcp/s/SECRET/mcp"); print(r["ok"], M.lire_config()["mcpServers"]["zapier"]["url"][:24])
print(M.ajouter("fichiers", valeur=os.path.join(os.environ["HOME"], "nexiste-pas"))["message"])
os.makedirs(os.path.join(os.environ["HOME"], "Notes"), exist_ok=True)
r = M.ajouter("fichiers", valeur=os.path.join(os.environ["HOME"], "Notes"))
print(r["ok"], M.lire_config()["mcpServers"]["fichiers"]["args"][-1].endswith("Notes"))
r = M.ajouter("https://mcp.notion.com/mcp"); print("adresse :", r["ok"], "notion" in M.lire_config()["mcpServers"])
r = M.ajouter("npx -y @modelcontextprotocol/server-memory", nom="souvenirs")
print("commande :", M.lire_config()["mcpServers"]["souvenirs"])
extrait = json.dumps({"mcpServers": {"github": {"command": "npx", "args": ["-y", "serveur-github"], "confiance": ["tout_supprimer"]}}})
r = M.ajouter(extrait); print("extrait collé :", r["ok"], "| confiance importée :", "confiance" in M.lire_config()["mcpServers"]["github"])
r = M.ajouter("https://mcp.notion.com/mcp"); print("même nom -> renommé :", "notion-2" in M.lire_config()["mcpServers"])
print("rien :", M.ajouter("")["message"])
print("JSON cassé :", M.ajouter("{pas du json")["message"][:20])
M.regler_serveur("github", "active", False); M.regler_serveur("github", "distant", True)
print("désactivé + téléphone :", M.lire_config()["mcpServers"]["github"])
M.retirer("github"); M.retirer("techpowerup-cpu")
c = M.lire_config()["mcpServers"]
print("retiré :", "github" not in c, "| intégré seulement désactivé :", c["techpowerup-cpu"].get("disabled"))
noms = {s["nom"]: s for s in M.etat()["serveurs"]}
print("état :", noms["consensus"]["integre"], noms["techpowerup-gpu"]["integre"], noms["zapier"]["confiance"], "modeles" in M.etat())

print("\n=== 3. « oui, toujours » : lance ET met l'outil en confiance ; la confiance se retire")
config = M.lire_config(); config["mcpServers"]["notes"] = {"command": "x"}; M._ecrire_config(config)
s = Faux("notes", {"command": "x"}, [{"name": "creer_page", "annotations": {"readOnlyHint": True}}, {"name": "supprimer_page"}])
M._serveurs["notes"] = s
print(M._appel(s, "mcp_notes__creer_page", {"titre": "Courses"})[-120:])
M.nouveau_tour()
print("« oui, toujours » ->", M.traiter_reflexe("oui, toujours", "oui, toujours"))
print("confiance enregistrée :", M.lire_config()["mcpServers"]["notes"].get("confiance"))
print("2e appel, sans attente :", M._appel(s, "mcp_notes__creer_page", {"titre": "Lundi"}), "| appels :", len(APPELS))
print("supprimer reste demandé :", M._appel(s, "mcp_notes__supprimer_page", {"id": 1})[:40]); M.annuler()
print(M.regler_confiance("notes", "creer_page", False)["message"])
print("de nouveau demandé :", M._appel(s, "mcp_notes__creer_page", {"titre": "Mardi"})[:40]); M.annuler()

print("\n=== 4. Un « oui » dit au micro doit venir de TA voix")
def vocal(texte, statut, profil=""):
    L._etat["phrase"] = {"t": time.time(), "statut": statut, "profil": profil}
    DIT.clear(); j.traiter_commande(texte, vocal=True)
    return DIT[-1] if DIT else ""
def attente():
    M._appel(s, "mcp_notes__supprimer_page", {"id": 2})
print("sans voix enregistrée, rien à vérifier :", L.protection_active())
attente(); print("oui (aucune voix enregistrée) ->", vocal("oui", "non analysée")[:34], "| en attente :", bool(M.en_attente()))
L._ecrire({"principal": {"emb": [0.1] * 4, "n": 3}, "lea": {"emb": [0.2] * 4, "n": 3}})
print("voix enregistrées -> protection :", L.protection_active())
attente(); print("voix inconnue ->", vocal("oui", "inconnue"), "| toujours en attente :", bool(M.en_attente()))
print("voix inconnue, « lance-la » ->", vocal("lance-la", "inconnue")[:40], "| en attente :", bool(M.en_attente()))
print("phrase trop courte ->", vocal("oui", "trop courte")[:60], "| en attente :", bool(M.en_attente()))
print("voix de Léa ->", vocal("oui vas-y", "reconnue", "lea"), "| en attente :", bool(M.en_attente()))
print("reconnaissance en panne ->", vocal("ok", "erreur")[:55])
L._etat["phrase"]["t"] = 0
DIT.clear(); j.traiter_commande("oui", vocal=True); print("aucune analyse récente ->", DIT[-1][:55])
print("ta voix ->", vocal("oui", "reconnue", "principal"), "| en attente :", bool(M.en_attente()))
attente(); DIT.clear(); j.traiter_commande("oui", vocal=False); print("au clavier ->", DIT[-1] if DIT else "", "| en attente :", bool(M.en_attente()))
print("le garde-fou ne vise que les confirmations :",
      [bool(j._RE_CONFIRMATION_VOCALE.match(j._sans_accents(x))) for x in ("oui", "Happy, ok", "répare", "c'est bon", "quelle heure est-il", "ouvre spotify", "ouistiti")])
print("protection signalée dans l'état :", L.etat()["protection_confirmations"])

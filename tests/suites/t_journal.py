import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Le journal des actions et la page « Mes IA » : ce qui est noté, ce qui ne l'est pas, aucune clé écrite, déconnexion qui efface.
import json, os, sys, threading, time
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_journal"); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
import happy as j
import happy_journal as J
import happy_passerelle as G; import happy_connexion_auto; happy_connexion_auto._presse_dispo = lambda: False
j.parler = lambda *a, **k: None
j.demander_a_lia = lambda *a, **k: ""
VU = []
j.HOOKS_INTERFACE.append(lambda t, d: VU.append(d) if t == "journal" else None)


def dernieres(n=1):
    return [(l["quoi"], l["statut"], l["canal"]) for l in J.etat()["lignes"][:n]]


def outil(outil_, **arguments):
    return j._executer_appel_outil(NS(function=NS(name=outil_, arguments=json.dumps(arguments))))


print("=== 1) outils de l'IA")
for nom, rendu in (("regler_volume", "Volume réglé à 30 %."), ("ouvrir_site", "Impossible d'ouvrir ce site."), ("donner_heure", "Il est 10 h.")):
    j.OUTILS_DISPONIBLES[nom] = lambda _r=rendu, **k: _r
outil("regler_volume", niveau=30); print("volume :", dernieres(), "| détail :", J.etat()["lignes"][0]["detail"])
outil("ouvrir_site", site="exemple.fr"); print("site en panne :", dernieres())
avant = J.etat()["total"]
outil("donner_heure"); print("une lecture n'est pas notée :", J.etat()["total"] == avant)
j._registre.nouveau_tour(); outil("supprimer_note", numero=1); print("attend un oui :", dernieres())
j._registre.nouveau_tour(); j._journal.noter_reflexe("happy_registre", "non", j._registre.traiter_reflexe("non", "non")); print("non :", dernieres())
j._local_lecteur.distant = True; outil("fermer_programme", nom="x"); j._local_lecteur.distant = False
print("refusé depuis le téléphone :", dernieres())
j.OUTILS_DISPONIBLES["ajouter_note"] = lambda **k: "Note ajoutée."
outil("ajouter_note", texte="mon secret à moi", titre="journal intime"); print("contenu d'une note jamais repris :", repr(J.etat()["lignes"][0]["detail"]))

print("\n=== 2) ordres directs")
avant = J.etat()["total"]
J.noter_reflexe("happy_pc", "quel est le volume ?", "Le volume est à 30 %.")
J.noter_reflexe("happy_vigie", "surveille", "D'accord.")
print("question et module d'information, rien de noté :", J.etat()["total"] == avant)
J.noter_reflexe("happy_pc", "éteins le pc", "Tu veux vraiment éteindre l'ordinateur ? Dis oui pour confirmer."); print("extinction :", dernieres())

print("\n=== 3) boutons de l'interface, sans aucune clé")
CLE = "gsk_" + "a1B2" * 12
J.noter_api("/api/cle", {"cle": CLE}, {"ok": True}); print("clé Groq :", dernieres())
J.noter_api("/api/github", {"action": "regler", "cle": "jeton", "valeur": CLE}, {"ok": False, "message": f"Jeton refusé : {CLE}"}); print("GitHub :", dernieres())
avant = J.etat()["total"]
J.noter_api("/api/hologramme", {"action": "regler", "cle": "lumiere", "valeur": 3}, {"ok": True}); print("un réglage courant n'est pas noté :", J.etat()["total"] == avant)
J.noter_api("/api/visage", {"action": "regler", "cle": "oublier", "valeur": "x"}, {"ok": True, "message": "Visage effacé."}); print("visage :", dernieres())
print("clé écrite dans le fichier :", CLE in open(J._chemin(), encoding="utf-8").read())

print("\n=== 4) Mes IA : tout au même endroit, et la déconnexion efface la clé")
COFFRE = {}
G.coffre_ecrire = lambda f, c: COFFRE.__setitem__(f, c); G.coffre_lire = lambda f: COFFRE.get(f, ""); G.coffre_effacer = lambda f: COFFRE.pop(f, None)
G._choisir_modele = lambda f, c: "mistral-small-latest"
G._four.lister_modeles = lambda f="", c="": ["autre-modele", "mistral-small-latest", "mistral-medium-latest"]
essais = []
G._four.completion_vers = lambda f, c, m, *a, **k: essais.append(m) if m != "cassé" else (_ for _ in ()).throw(G._four.ErreurSecours("modèle inconnu", 404))
print(G.connecter("mistral", "k" * 32)["message"], dernieres())
G._usage_cache.update(t=time.time(), v={"mistral": {"appels": 3, "echecs": 1, "jetons": 1200}})
l = next(x for x in G.etat()["fournisseurs"] if x["id"] == "mistral")
print("ligne :", {k: l[k] for k in ("etat", "modele", "aujourdhui", "premier")}, "| création possible hors de l'application :", l["creation"]["possible"])
print("modèles :", G.regler("modeles", "mistral"))
print("bon modèle :", G.regler("modele", {"fournisseur": "mistral", "modele": "mistral-medium-latest"})["message"], dernieres())
r = G.regler("modele", {"fournisseur": "mistral", "modele": "cassé"}); print("modèle en panne :", r["ok"], "| gardé :", j.CONFIG["passerelle_modeles"]["mistral"])
print("créer la clé de Cloudflare :", G.regler("creer_cle", "cloudflare")["message"])
print(G.deconnecter("mistral")["message"], dernieres(), "| coffre :", COFFRE)

print("\n=== 5) voix, relecture, limites, effacement")
print(J.traiter_reflexe("montre le journal des actions"), "| page ouverte :", VU[-1].get("ouvrir"))
J._lignes = None; print("relu du fichier :", J.etat()["total"] > 5)
with open(J._chemin(), "a", encoding="utf-8") as f:
    f.write('{"t": 1000, "quoi": "vieux"}\n{"coupé\n')
J._lignes = None; print("vieille ligne et ligne coupée ignorées :", all(x["quoi"] != "vieux" for x in J.etat()["lignes"]))
for i in range(J.MAX_LIGNES + 300): J._charger().append({"t": time.time(), "quoi": "x", "detail": "", "statut": "fait", "canal": "pc"})
J.noter("Dernière"); print("jamais plus de", J.MAX_LIGNES, ":", J.etat()["total"])
print(J.regler("effacer"), J.etat()["total"], os.path.getsize(J._chemin()))
os._exit(0)

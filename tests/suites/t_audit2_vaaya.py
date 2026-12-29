import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Audit n° 2, lot 0 : Vaaya n'existe plus dans HAPPY. Une clé déjà enregistrée est oubliée au démarrage, sans toucher aux autres.
import glob, json, os, re, sys, tempfile
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_audit2_vaaya_")
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import faux_trousseau; faux_trousseau.installer()
import happy as j
import happy_fournisseurs as F, happy_ia_decouverte as D, happy_passerelle as P


def verifie(nom, vrai):
    print("  ", "ok  " if vrai else "FAUX", nom)


def installer(connectee=True):
    """Le PC de quelqu'un qui avait branché Vaaya, avec deux autres IA."""
    for f in ("vaaya", "gemini", "mistral"):
        P.coffre_ecrire(f, "cle-de-" + f)
    j.CONFIG.update(passerelle_connectes={"gemini": True, "mistral": True, **({"vaaya": True} if connectee else {})},
                    passerelle_modeles={"vaaya": "openai/gpt-oss-120b:free", "gemini": "gemini-x"}, passerelle_reconnecter={"vaaya": True},
                    ia_principale="vaaya", passerelle_ordre=["vaaya", "mistral", "gemini"])


def etat_propre():
    return ("vaaya" not in P._lire_fichier() and not any("vaaya" in json.dumps(j.CONFIG.get(k)) for k in j.CONFIG)
            and P.coffre_lire("gemini") == "cle-de-gemini" and P.coffre_lire("mistral") == "cle-de-mistral"
            and P.connecte("gemini") and P.connecte("mistral") and j.CONFIG["passerelle_modeles"] == {"gemini": "gemini-x"}
            and P.ordre()[:2] == ["mistral", "gemini"])


print("=== 1) plus aucune trace dans HAPPY")
verifie("liste des IA et ordre de secours", "vaaya" not in F.FOURNISSEURS and "vaaya" not in P.ORDRE_DEFAUT)
verifie("page Mes IA", "vaaya" not in json.dumps(P.etat()).lower())
verifie("traductions", not any("vaaya" in open(f, encoding="utf-8").read().lower() for f in glob.glob(os.path.join(RACINE, "web", "langues", "*.json"))))
verifie("la recherche d'IA sur Internet ne la repropose pas", "vaaya.ai" in D._connus())
verifie("les autres IA restent", set(P.ORDRE_DEFAUT) == {"gemini", "mistral", "openrouter", "ollamacloud", "nvidia", "cloudflare", "cohere", "zai",
                                                          "runcrate", "clod", "deepseek", "apisfree", "vireonix", "kilo", "9router"})
print("=== 2) une clé Vaaya était enregistrée")
installer(); P.enregistrer(j); verifie("oubliée, les autres clés et réglages intacts", etat_propre())
P.enregistrer(j); verifie("un deuxième démarrage ne change rien", etat_propre())
installer(connectee=False); P.enregistrer(j); verifie("une clé restée au coffre sans être connectée part aussi", etat_propre())
installer(); vrai = P.coffre_effacer
def refus(f): raise OSError("fichier occupé")
P.coffre_effacer = refus; P.enregistrer(j); P.coffre_effacer = vrai
verifie("coffre occupé : HAPPY démarre, Vaaya n'est plus utilisée", not P.connecte("vaaya") if "vaaya" in F.FOURNISSEURS else "vaaya" not in P.ordre())
P.enregistrer(j); verifie("   et la clé part au démarrage suivant", etat_propre())
j.CONFIG.update(secours_fournisseur="vaaya", secours_cle="vieille", secours_modele="m"); P.enregistrer(j)
verifie("très ancien réglage « cerveau de secours » : vidé sans planter", j.CONFIG["secours_fournisseur"] == "" and etat_propre())
print("=== 3) une vieille sauvegarde contient encore la clé")
installer(); ancienne = open(P._fichier_coffre(), "rb").read(); P.enregistrer(j)
import base64
d = json.loads(ancienne); d.update({f: {"t": "clair", "v": base64.b64encode(("cle-de-" + f).encode()).decode()} for f in ("vaaya", "gemini", "mistral")})
P.coffre_reprendre(json.dumps(d).encode()); verifie("la restaurer ne la fait pas revenir", etat_propre())
sys.stdout.flush(); os._exit(0)

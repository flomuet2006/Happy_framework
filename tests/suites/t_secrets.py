import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Les clés hors de config.json : déplacement au premier lancement, connexion, déconnexion, panne du coffre, autre PC,
# sauvegardes neuves et anciennes, Spotify, outils MCP, liaison entre PC. Le chiffrement de Windows est imité (il
# dépend d'un « compte ») : la suite vérifie ainsi la même chose partout. Toutes les clés sont inventées.
import sys, os, json, time, hashlib, zipfile, logging
MAISON = os.environ["HOME"] = os.path.abspath("home_secrets_%d" % int(time.time()))
DONNEES = os.path.join(MAISON, ".happy"); os.makedirs(DONNEES, exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
os.environ.pop("GROQ_API_KEY", None)
sys.path.insert(0, RACINE)
import happy_coffre as C, happy_secrets as S

COMPTE = ["Flo sur son PC"]
def faux_dpapi(donnees, chiffrer):
    marque = hashlib.sha256(COMPTE[0].encode()).digest()[:8]
    if chiffrer: return marque + bytes(b ^ 0x5A for b in donnees)
    if donnees[:8] != marque: raise OSError("DPAPI a refusé l'opération.")
    return bytes(b ^ 0x5A for b in donnees[8:])
C._dpapi, C.chiffre = faux_dpapi, lambda: True

FAUX = {k: ("https://exemple.test/ical/faux-%s.ics" if k.endswith("ical") else "faux-%s-0123456789") % k for k in S.CLES}
FAUX["service_futur_jeton"] = "faux-service-futur-0123456789"      # un réglage ajouté plus tard, absent de la liste
del FAUX["secours_cle"]                                              # ancien réglage : « Mes IA » le reprend ou le vide au lancement

def ecrire(nom, contenu, dossier=DONNEES):
    p = os.path.join(dossier, nom); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f: f.write(contenu if isinstance(contenu, str) else json.dumps(contenu))

def lire(nom):
    with open(os.path.join(DONNEES, nom), encoding="utf-8") as f: return f.read()

AUTRES = {}                                   # secrets hors de config.json, ajoutés plus bas
def souvenir():
    return json.loads(lire("souvenirs.json"))[0]["texte"]

def lisibles(texte):
    return sorted(k for k, v in {**FAUX, **AUTRES}.items() if v in texte)

def dans_le_dossier():
    vus = set()
    for d, sous, noms in os.walk(DONNEES):
        sous[:] = [x for x in sous if x != "sauvegardes"]
        for n in noms:
            with open(os.path.join(d, n), "rb") as f: vus |= {f"{k} ({n})" for k in lisibles(f.read().decode("utf-8", "replace"))}
    return sorted(vus)

def dans_le_zip(nom):
    vus = set()
    with zipfile.ZipFile(os.path.join(DONNEES, "sauvegardes", nom)) as z:
        for n in z.namelist(): vus |= {f"{k} ({n})" for k in lisibles(z.read(n).decode("utf-8", "replace"))}
    return sorted(vus)

print("=== 1) premier lancement après la mise à jour : les clés quittent config.json sans rien redemander")
ecrire("config.json", {**FAUX, "ville_par_defaut": "Lyon", "groq_jetons_jour": 1234, "telegram_jeton_t": 1.5})
print("   avant : clés lisibles dans config.json :", len(lisibles(lire("config.json"))), "sur", len(FAUX))
import happy as j
print("   après : clés lisibles sur le disque :", dans_le_dossier())
print("   en mémoire :", sum(j.CONFIG.get(k) == v for k, v in FAUX.items()), "sur", len(FAUX), "| clé Groq prête :", j.CLE_API == FAUX["cle_api_groq"])
d = json.loads(lire("config.json"))
print("   réglages ordinaires intacts :", d["ville_par_defaut"], d["groq_jetons_jour"], d["telegram_jeton_t"], "| place de la clé :", repr(d["cle_api_groq"]))
print("   relu comme au lancement suivant :", {k: v for k, v in j.charger_config().items() if k in FAUX} == FAUX, "| restait en clair :", S.restes())

print("=== 2) connecter, remplacer, déconnecter")
FAUX["telegram_jeton"] = "faux-telegram-nouveau-0123456789"
j.CONFIG["telegram_jeton"] = FAUX["telegram_jeton"]; j.sauvegarder_config()
print("   remplacée :", C.lire("config.telegram_jeton") == FAUX["telegram_jeton"], "| sur le disque :", dans_le_dossier())
j.CONFIG["discord_jeton"] = ""; j.CONFIG.pop("brave_api_cle"); j.sauvegarder_config()
print("   déconnectées :", C.lire("config.discord_jeton") == "" and C.lire("config.brave_api_cle") == "",
      "| encore là au lancement suivant :", [k for k in ("discord_jeton", "brave_api_cle") if j.charger_config().get(k)])
avant = lire("coffre.json"); j.CONFIG["ville_par_defaut"] = "Nice"; j.sauvegarder_config()
print("   un réglage ordinaire ne touche pas au coffre :", lire("coffre.json") == avant)
ecrire("config.json", {**json.loads(lire("config.json")), "ha_jeton": "faux-ha-ecrit-a-la-main-01234"})
FAUX["ha_jeton"] = "faux-ha-ecrit-a-la-main-01234"
j.CONFIG.update(j.charger_config()); print("   écrite à la main :", j.CONFIG["ha_jeton"] == FAUX["ha_jeton"], S.restes(), end=" ")
j.sauvegarder_config(); print("-> rangée :", dans_le_dossier() == [])

print("=== 3) le coffre refuse : aucune clé perdue, et le journal ne montre pas la clé")
JOURNAL = []
class _J(logging.Handler):
    def emit(self, r): JOURNAL.append(r.getMessage())
j.logger.addHandler(_J())
prive = C._ecrire_prive
def panne(*a): raise PermissionError("coffre.json est verrouillé")
C._ecrire_prive = panne
j.CONFIG["mail_mot_de_passe"] = FAUX["mail_mot_de_passe"] = "faux-mail-pendant-la-panne-01"
j.sauvegarder_config(); j.sauvegarder_config()
print("   gardée dans config.json :", dans_le_dossier(), "| relue :", j.charger_config()["mail_mot_de_passe"] == FAUX["mail_mot_de_passe"])
print("   journal :", JOURNAL, "| une clé dans le journal :", lisibles(" ".join(JOURNAL)))
C._ecrire_prive = prive
j.sauvegarder_config(); print("   panne finie : rangée au prochain enregistrement :", dans_le_dossier() == [], C.lire("config.mail_mot_de_passe") == FAUX["mail_mot_de_passe"])
bon = lire("coffre.json"); ecrire("coffre.json", '{"config.cle_api_groq": {"dpa')
C.ecrire("essai", "x"); print("   coffre abîmé : mis de côté, pas écrasé :", sorted(n for n in os.listdir(DONNEES) if n.startswith("coffre.json")))
os.remove(os.path.join(DONNEES, "coffre.json.abime")); ecrire("coffre.json", bon)

print("=== 4) dossier copié sur un autre PC : illisible là-bas, intact au retour")
COMPTE[0] = "un autre PC"
c = j.charger_config()
print("   clés lues :", [k for k in FAUX if c.get(k)], "| à reconnecter :", len(S.illisibles()))
C.ecrire("config.tavily_api_cle", "faux-tavily-autre-pc"); COMPTE[0] = "Flo sur son PC"
print("   de retour, tout est encore là sauf la clé remplacée :", [k for k in FAUX if not j.charger_config().get(k) and k not in ("discord_jeton", "brave_api_cle")])
C.ecrire("config.tavily_api_cle", FAUX["tavily_api_cle"])
del FAUX["discord_jeton"], FAUX["brave_api_cle"]

print("=== 5) Spotify, outils MCP et liaison entre PC : leurs clés aussi")
import happy_spotify as SP, happy_mcp as M
AUTRES.update(spotify_acces="faux-spotify-acces-0123456789", spotify_renouvellement="faux-spotify-renouv-0123456789",
              notion="ntn_faux0123456789", zapier="https://mcp.zapier.test/s/fauxZapier0123456789/mcp", entete="Bearer faux-entete-0123456789",
              option="faux-option-0123456789", collee="faux-collee-0123456789", groupe="faux-secret-du-groupe-0123456789abcdefghi")
ecrire("spotify.json", {"client_id": "0123456789abcdef0123456789abcdef", "nom": "Flo", "expires_at": 0,
                        "access_token": AUTRES["spotify_acces"], "refresh_token": AUTRES["spotify_renouvellement"]})
ecrire("mcp.json", {"mcpServers": {
    "notion": {"command": "npx", "args": ["-y", "@notionhq/notion-mcp-server"], "env": {"NOTION_TOKEN": AUTRES["notion"]}, "disabled": True},
    "zapier": {"url": AUTRES["zapier"], "headers": {"Authorization": AUTRES["entete"]}, "disabled": True},
    "outil": {"command": "uvx", "args": ["mon-outil", "--api-key", AUTRES["option"], "--token=" + AUTRES["collee"], "--dossier", "/tmp"], "disabled": True},
    "public": {"url": "https://www.exemple.test/mcp", "disabled": True}}})
ecrire("groupe.json", {"secret": AUTRES["groupe"], "moi": {"id": "abc123", "nom": "PC", "url": ""},
                       "membres": [{"id": "def456", "nom": "Portable", "url": "https://portable.reseau.ts.net/"}]})
M._core = SP._core = j; M._SERVEURS_TECHPOWERUP.clear()          # pas de serveur en ligne pendant les tests
import happy_groupe as G
print("   avant :", len(dans_le_dossier()), "clés lisibles")
connecte, attendu = SP.connecte(), json.loads(lire("mcp.json"))
M.charger(); g = G.Groupe(None)
print("   après :", dans_le_dossier(), "| Spotify connecté :", connecte and SP.connecte(), "| groupe actif :", g.actif() and G.Groupe(None)._d["secret"] == AUTRES["groupe"])
relu = {k: v for k, v in M.lire_config()["mcpServers"].items() if k in attendu["mcpServers"]}
print("   outils MCP relus à l'identique :", relu == attendu["mcpServers"], "| repères dans le fichier :", lire("mcp.json").count("coffre:mcp."),
      "| adresse publique lisible :", "https://www.exemple.test/mcp" in lire("mcp.json"))
M.retirer("notion"); print("   outil retiré : sa clé part du coffre :", len(C.noms("mcp.")), "restent"); del AUTRES["notion"]
COMPTE[0] = "un autre PC"
s = M.Serveur("zapier", M.lire_config()["mcpServers"]["zapier"]); s.demarrer(); print("   sur un autre PC :", s.erreur)
M.regler_serveur("zapier", "distant", True); COMPTE[0] = "Flo sur son PC"
print("   de retour, sa clé n'a pas été jetée :", M.lire_config()["mcpServers"]["zapier"]["url"] == AUTRES["zapier"])

print("=== 6) sauvegarde neuve")
import happy_sauvegarde as V
V.enregistrer(j)
ecrire("souvenirs.json", [{"texte": "Flo aime le café"}]); ecrire("visages.json", {"principal": {"emb": [0.123456789]}})
AUTRES["empreinte"] = "0.123456789"; AUTRES["session"] = "faux-cookie-de-session"
ecrire("navigateur_profil/Default/Local Storage/leveldb.txt", AUTRES["session"]); ecrire("instance.json", {"jeton": "faux-jeton-de-fenetre"})
r = V.creer(); print("  ", r["message"], "| clés lisibles dans le zip :", dans_le_zip(r["nom"]))
with zipfile.ZipFile(os.path.join(V.dossier(), r["nom"])) as z: print("   contenu :", sorted(z.namelist()))
print("   à nettoyer :", V.etat()["a_nettoyer"])

print("=== 7) restaurer : les clés d'alors reviennent, celles d'aujourd'hui ne se perdent pas")
j.CONFIG["telegram_jeton"], j.CONFIG["discord_jeton"] = "faux-telegram-suivant-0123", "faux-discord-aujourd-hui-0123"
j.CONFIG["ville_par_defaut"] = "Brest"; j.sauvegarder_config()
import happy_serveur
ctrl = happy_serveur.Controleur.__new__(happy_serveur.Controleur); ctrl.traitement_en_cours = False
e = ctrl.sauvegarde({"action": "restaurer", "nom": r["nom"]})
print("  ", e["ok"], "| ville :", j.CONFIG["ville_par_defaut"], "| Telegram d'alors :", j.CONFIG["telegram_jeton"] == FAUX["telegram_jeton"],
      "| Discord d'aujourd'hui :", j.CONFIG["discord_jeton"][:27], "| sur le disque :", [x for x in dans_le_dossier() if "session" not in x and "empreinte" not in x])
print("   Spotify et outils MCP toujours reliés :", SP.connecte(), M.lire_config()["mcpServers"]["zapier"]["url"] == AUTRES["zapier"])
COMPTE[0] = "un autre PC"
e = ctrl.sauvegarde({"action": "restaurer", "nom": r["nom"]}); print("   sur un autre PC :", e["message"].split("). ")[-1])
print("   souvenirs repris :", souvenir(), "| clé Groq de la fenêtre ouverte gardée :", j.CONFIG["cle_api_groq"] == FAUX["cle_api_groq"])
COMPTE[0] = "Flo sur son PC"; j.CONFIG.update({**FAUX, "discord_jeton": ""}); j.sauvegarder_config()

print("=== 8) sauvegarde d'avant : HAPPY la signale, et ne la nettoie que sur un clic")
VIEUX = "jarvis-2026-01-05_0900-auto.zip"; chemin = os.path.join(V.dossier(), VIEUX)
with zipfile.ZipFile(chemin, "w") as z:
    z.writestr("config.json", json.dumps({**FAUX, "ville_par_defaut": "Lille"})); z.writestr("souvenirs.json", '[{"texte": "vieux souvenir"}]')
    z.writestr("spotify.json", json.dumps({"client_id": "x", "refresh_token": AUTRES["spotify_renouvellement"]})); z.writestr("visages.json", '{"principal": {"emb": [0.123456789]}}')
    z.writestr("profils/ab12/souvenirs.json", "[]"); z.writestr("navigateur_profil/Default/Cookies", AUTRES["session"])
os.utime(chemin, (1767600000, 1767600000))
lisible = len(dans_le_zip(VIEUX)); print("   signalée :", V.etat()["a_nettoyer"], "| clés lisibles :", lisible, "| rien n'a changé tant qu'on n'a pas cliqué :", len(dans_le_zip(VIEUX)) == lisible)
e = ctrl.sauvegarde({"action": "nettoyer"}); print("  ", e["message"], "| reste à nettoyer :", e["a_nettoyer"], "| clés lisibles :", dans_le_zip(VIEUX))
with zipfile.ZipFile(chemin) as z: print("   contenu :", sorted(z.namelist()), "| ville gardée :", json.loads(z.read("config.json"))["ville_par_defaut"], "| date gardée :", int(os.path.getmtime(chemin)) == 1767600000)
j.CONFIG["ha_jeton"] = ""; j.sauvegarder_config()
e = ctrl.sauvegarde({"action": "restaurer", "nom": VIEUX}); print("   encore restaurable :", e["ok"], j.CONFIG["ville_par_defaut"], "| sa clé revient :", j.CONFIG["ha_jeton"] == FAUX["ha_jeton"], "| souvenir :", souvenir())
print("   deuxième clic :", ctrl.sauvegarde({"action": "nettoyer"})["message"])
ecrire("config.json", {"cle_api_groq": "faux-vieille-cle"}, os.path.join(MAISON, ".jarvis"))
print("   ancien dossier signalé :", os.path.basename(V.etat()["ancien_dossier"]), "| pas touché :", os.path.exists(os.path.join(MAISON, ".jarvis", "config.json")))

import happy_diagnostic as D
def controle(): return next((f"{c['statut']} · {c['detail']}" for c in D.controles(j, reseau=False) if c["id"] == "coffre"), "absent")
print("   diagnostic :", controle(), end=" | "); COMPTE[0] = "un autre PC"; print("sur un autre PC :", controle()); COMPTE[0] = "Flo sur son PC"
print("   rapport à envoyer : clés lisibles :", lisibles(D.texte_rapport(j, [])))

print("=== 9) là où le système ne chiffre pas (macOS, Linux)")
C.chiffre = lambda: False
C.ecrire_plusieurs({"config." + k: v for k, v in FAUX.items()}); j.CONFIG.update(j.charger_config()); j.sauvegarder_config()
print("   config.json sans clé :", lisibles(lire("config.json")), "| coffre lisible par toi seul :", oct(os.stat(os.path.join(DONNEES, "coffre.json")).st_mode & 0o777) if os.name != "nt" else "0o600")
r = V.creer(); print("  ", r["message"], "| clés lisibles dans le zip :", dans_le_zip(r["nom"]))
C.chiffre = lambda: True
print("   coffre repris sous Windows : entrées rechiffrées :", C.rechiffrer() > 0, "| encore lisibles :", lisibles(lire("coffre.json")))
print("=== 10) une seule copie du chiffrement de Windows dans HAPPY (des copies se gênaient : voir happy_coffre._bibliotheque_windows)")
import glob
print("  ", [os.path.basename(f) for f in sorted(glob.glob(os.path.join(RACINE, "*.py"))) if "CryptProtectData" in open(f, encoding="utf-8").read()])
sys.stdout.flush(); os._exit(0)

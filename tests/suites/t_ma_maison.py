import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Ma maison » : la télé LG et la PS5 sans Home Assistant (happy_tele, happy_appareils), les commandes à la voix, le plan, puis la page
# dans un vrai Chromium (3D et vue simple). La télé et la console sont FAUSSES (tests/outils/fausse_tele.py) : aucun appareil réel.
import sys, os, time, json
os.environ["HOME"] = os.path.abspath("home_mamaison_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
import happy as j
import happy_tele as T
from fausse_tele import FausseTele, FaussePS5
j._prononcer = lambda a: None; j.CONFIG["proactif_bilan"] = False
D = j._domotique; A = D.happy_appareils
TV, PS = FausseTele(), FaussePS5(); T.PORTS = ((1, True), (TV.port, False)); T.PORT_PS5 = PS.port
vraie_recherche = T.chercher_lg
T.chercher_lg = lambda delai=3: [{"type": "tele_lg", "ip": "127.0.0.1", "nom": "Télé LG"}]
A.happy_maison._mon_reseau = lambda: ["127.0.0.1"]
def paquets(self): REVEILS.append(self.mac); TV.allumee = True
REVEILS = []


def attendre(cond, s=12):
    fin = time.time() + s
    while time.time() < fin and not cond():
        time.sleep(0.03)
    return bool(cond())


def voir(ident):
    A.rafraichir(attendre=True); return next((a for a in A.vue()["appareils"] if a["id"] == ident), None)


print("=== 1) rien de connecté"); v = A.vue(); print("  ", v["appareils"], [(p["nom"], p["x"], p["z"]) for p in v["pieces"]]); print("  ", A.tele("allumer")); print("  ", A.ps5("état"))

print("=== 2) chercher : la console est ajoutée, la télé attend un clic")
print("  ", A.chercher()); print("   fini :", attendre(lambda: A._recherche["fini"]), A._recherche["trouves"], sorted(j.CONFIG["maison_appareils"]))

print("=== 3) connecter la télé : la question s'affiche, l'utilisateur répond")
print("   adresse d'Internet :", A.connecter_tele("8.8.8.8")); print("  ", A.connecter_tele("127.0.0.1")["message"])
attendre(lambda: TV.questions == 1); time.sleep(0.2); print("  ", A._recherche["message"]); TV.accord = "non"; TV.oui.set(); attendre(lambda: not A._recherche["actif"]); print("   refus :", A._recherche["message"], sorted(j.CONFIG["maison_appareils"]))
TV.accord = "oui"; A.connecter_tele("127.0.0.1"); attendre(lambda: TV.questions == 2); time.sleep(0.2); A.annuler(); time.sleep(1.5); print("   annulé :", A._recherche["actif"], "tele" in j.CONFIG["maison_appareils"]); TV.oui.set(); time.sleep(0.2); TV.oui.clear()
A.connecter_tele("127.0.0.1"); attendre(lambda: TV.questions == 3 or "tele" in j.CONFIG["maison_appareils"]); TV.oui.set(); print("   accepté :", attendre(lambda: "tele" in j.CONFIG["maison_appareils"]), j.CONFIG["maison_appareils"]["tele"]); attendre(lambda: not A._recherche["actif"])
CLE = j.CONFIG["tele_lg_jeton"]
print("   clé au coffre :", bool(CLE), __import__("happy_secrets").est_secret("tele_lg_jeton"), "| jamais vers la page :", CLE not in json.dumps(A.vue()),
      "| ni dans config.json :", not [1 for d, _, fs in os.walk(os.environ["HOME"]) for f in fs if f == "config.json" and CLE in open(os.path.join(d, f), encoding="utf-8").read()])

print("=== 4) l'état"); t = voir("tele"); print("  ", {k: t[k] for k in ("allume", "volume", "muet", "detail", "piece")}, [a["nom"] for a in t["applis"]], [e["nom"] for e in t["entrees"]]); p = voir("ps5"); print("  ", {k: p[k] for k in ("nom", "allume", "detail", "entree", "piece")})
PS.code = 620; p = voir("ps5"); print("   en veille :", p["allume"], p["muette"], "|", A.ps5("état")); PS.muette = True; p = voir("ps5"); print("   muette :", p["allume"], p["muette"], "|", A.ps5("état")); PS.muette = False; PS.code = 200

print("=== 5) à la voix"); dire = j.OUTILS_DISPONIBLES["piloter_tele"]
for a, v in (("volume", "20"), ("volume", "plus"), ("baisser le volume", ""), ("volume", "900"), ("muet", ""), ("remettre le son", ""), ("lancer", "netflix"), ("ouvrir", "disney"), ("source", "PS5"), ("source", "hdmi 1"), ("lancer", "inconnue"), ("lecture", ""), ("pause", ""), ("danser", ""), ("état", "")):
    n = len(TV.demandes); print("  ", a, v, "->", dire(action=a, valeur=v), TV.demandes[n:])
print("   PS5 :", dire(action="allumer", appareil="ps5"), "|", dire(action="jouer", appareil="ps5"))
print("   « allume la télé » sans Home Assistant :", j.OUTILS_DISPONIBLES["maison_action"](cible="la télé", action="volume", valeur="15"), "|", j.OUTILS_DISPONIBLES["maison_etat"]())
print("   choisi par l'IA :", all("piloter_tele" in {t["function"]["name"] for t in j._outils_pour([{"role": "user", "content": q}])} for q in ("mets Netflix sur la télé", "baisse le son de la télé", "ma ps5 est allumée ?")), "| téléphone :", "piloter_tele" in j.OUTILS_DISTANT)

print("=== 6) la connexion se coupe : elle est rouverte, sans nouvelle question"); q = TV.questions; TV.coupures = 1; print("  ", dire(action="volume", valeur="10"), TV.questions == q)
print("=== 7) éteindre, puis allumer"); T.TeleLG.allumer = paquets
print("  ", dire(action="éteindre"), voir("tele")["allume"], "|", dire(action="éteindre"), "|", dire(action="volume", valeur="5")); print("  ", dire(action="allumer"), REVEILS); print("   rallumée :", voir("tele")["allume"], "|", dire(action="allumer"))
print("=== 8) la télé a oublié HAPPY"); TV.cles.clear(); A._la_tele().fermer(); TV.oui.set(); print("  ", dire(action="volume", valeur="5"), voir("tele")["oubliee"]); TV.cles.add(CLE); TV.oui.clear(); A._la_tele().fermer(); time.sleep(0.2)
print("=== 9) une télé récente refuse l'inscription signée"); TV2 = FausseTele(signature_refusee=True); TV2.cles.add("k"); P = T.PORTS; T.PORTS = ((TV2.port, False),); t = T.TeleLG("127.0.0.1", "k"); print("  ", t.etat(), t.adresse_mac()); T.PORTS = P
print("=== 10) ce qui n'est pas une PS5 :", T._lire_ps5(b"HTTP/1.1 200 Ok\nhost-type:PS4\nhost-name:x\n"), T._lire_ps5(b"n'importe quoi"), T._lire_ps5(b"HTTP/1.1 200 Ok\nhost-type:PS5\nhost-name:<b>x</b>\n"), [T.prive(x) for x in ("192.168.1.4", "8.8.8.8", "224.0.0.1", "0.0.0.0", "x", "::1")])

print("=== 10 bis) la télé et la console ne répondent pas à l'appel : la box connaît leur nom, la télé a son port ouvert")
import happy_reseau as R
OUBLI = dict(j.CONFIG["maison_appareils"]); vrai_lg, vraie_ps5, vrai_port = T.chercher_lg, T.chercher_ps5, T.est_lg
T.chercher_lg, T.chercher_ps5 = (lambda delai=3: []), (lambda reseau, delai=2: []); A.happy_maison._mon_reseau = lambda: ["192.168.1.%d" % i for i in range(1, 255)]
R._table_arp = lambda: "  192.168.1.187  5c-96-66-00-00-01  dynamique\n  192.168.1.166  0e-82-c1-56-e5-1d  dynamique\n  192.168.1.24  aa-bb-cc-00-00-03  dynamique\n  192.168.1.40  aa-bb-cc-00-00-04  dynamique\n  100.100.1.1  aa-bb-cc-00-00-05  dynamique\n"
R._nom = {"192.168.1.187": "PS5-35AA16", "192.168.1.166": "", "192.168.1.24": "Android-2", "192.168.1.40": "LGwebOSTV"}.get
T.est_lg = lambda ip: ip == "192.168.1.166"; vrai_etat, T.etat_ps5 = T.etat_ps5, lambda ip: None
j.CONFIG["maison_appareils"] = {}; A.chercher(); attendre(lambda: A._recherche["fini"]); print("  ", [(a["type"], a["ip"], a["nom"], a["connecte"]) for a in A._recherche["trouves"]])
p = voir("ps5"); print("   console :", p["nom"], p["silencieuse"], p["muette"], "|", A.ps5("état"))
T.etat_ps5 = lambda ip: {"nom": "PS5", "allume": True, "jeu": ""}; voir("ps5"); p = voir("ps5"); print("   elle répond enfin :", p["silencieuse"], p["allume"], "|", A.ps5("état"))
class Analyse:                                           # l'analyse du réseau, ouverte puis verrouillée
    ouverte = True
    def liste(self): return {"appareils": [{"ip": "192.168.1.24", "nom": "[LG] webOS TV UP75006LF", "present": True}, {"ip": "192.168.1.9", "nom": "PS5 partie", "present": False}] if self.ouverte else []}
vraie_analyse, j._reseau = j._reseau, Analyse()
for ouverte in (True, False):
    Analyse.ouverte = ouverte; print("   analyse ouverte :", ouverte, sorted((a["ip"], a["nom"]) for a in A._chercher_partout()[0]))
j._reseau = vraie_analyse; T.est_lg = vrai_port; print("   un port qui répond comme une télé :", T.est_lg("127.0.0.1")); P = T.PORTS; T.PORTS = ((1, False), (PS.port, False)); print("   pas une télé :", T.est_lg("127.0.0.1")); T.PORTS = P
T.chercher_lg, T.chercher_ps5, T.etat_ps5 = vrai_lg, vraie_ps5, vrai_etat; j.CONFIG["maison_appareils"] = OUBLI; A._etat["vu"] = 0

print("=== 10 ter) une phrase, sans IA : « ma PS5 est allumée ? » a une réponse sûre")
A.PAS_REVEIL_S = 0.1; TV.allumee = True; voir("tele"); A._charger_listes(A._la_tele()); PRISE = A._entree_ps5(); print("   sa prise :", PRISE)
for x in ("ma ps5 est elle allumé ?", "Happy, est-ce que ma PS5 est allumée ?", "à quoi je joue sur la ps5 ?", "allume la ps5", "éteins ma PS5", "mets la ps5 sur la télé", "je veux jouer à la PS5", "la télé est allumée ?",
          "mets le volume de la télé à 12", "baisse le son de la télé", "coupe le son de la télé", "remets le son de la télé", "mets Netflix sur la télé", "éteins la télé", "j'ai fini de jouer à la ps5"):
    n = len(TV.demandes); print("  ", x, "->", A.comprendre(x), TV.demandes[n:]); voir("tele")
print("   laissé à l'IA :", [x for x in ("combien coûte une PS5 ?", "éteins la télé dans 20 minutes", "allume la lampe à côté de la télé", "quand la ps5 est allumée, mets la télé", "quelle télé acheter ?", "elle est allumée ?", "monte le son",
      "éteins la télé et allume la lumière", "ouvre la console de debug", "quoi de neuf à la télé ce soir ?", "raconte-moi une blague", "mon programme tourne sur la ps5 en state") if A.comprendre(x) is None])
print("   devant la PS5 :", A.comprendre("elle est allumée ?", "ps5"), "|", A.comprendre("allume", "tele"), "|", A.comprendre("raconte une blague", "ps5")); TV.allumee = False; A._la_tele().fermer(); voir("tele")
n = len(TV.demandes); r = REVEILS[:]; print("   jouer, télé éteinte :", A.agir("ps5", "jouer"), "| réveillée :", len(REVEILS) - len(r), "| puis sur la PS5 :", attendre(lambda: any("switchInput" in str(d) for d in TV.demandes[n:]))); voir("tele")
print("   la barre :", A.demander("ma ps5 est allumée ?"), A.demander("raconte une blague"), A.demander(" ")); DITS = []; vrai_parler, j.parler = j.parler, lambda t, **k: DITS.append(t); j.traiter_commande("ma ps5 est elle allumé ?"); j.parler = vrai_parler; print("   dans la conversation :", DITS)
print("   l'IA a l'outil aussi :", "piloter_tele" in [t["function"]["name"] for t in j._outils_pour([{"role": "user", "content": "ma ps5 est elle allumé ?"}])])

print("=== 10 quater) connecter la PS5, sans télé : le compte PlayStation, puis le code de la console")
import happy_connexion_auto as C, happy_ps5 as P, happy_secrets as SEC
from fausse_tele import FausseConsole, FauxSony
JET = "Zz" * 32; SONY, CONSOLE = FauxSony(JET, 1234567890123456789), FausseConsole(PS); P.PORT = CONSOLE.port; OUVERTES, PRESSE = [], {"n": 0, "t": ""}
P.AUTORISER, P.JETON, P.MOI, P.PRESENCE, P.JEUX = (SONY.url + x for x in ("/authorize", "/jeton", "/moi", "/presence", "/jeux")); A.PAS_PS5_S = P.PAS_ESSAI_S = 0.05; C.PAS_S = 0.05
C._ouvrir_navigateur = OUVERTES.append; C._presse_numero = lambda: PRESSE["n"]; C._presse_lire = lambda: PRESSE["t"]; C._presse_vider = lambda: PRESSE.update(t="")
copier = lambda t: PRESSE.update(n=PRESSE["n"] + 1, t=t); L = {k: j.CONFIG["maison_appareils"].pop(k) for k in ("tele",)}; REVENU, PAROLES, vraie_voix = [], [], A._dire; A._dire = PAROLES.append; import happy_serveur as SV; SV.CTRL, vrai_ctrl = type("C", (), {"montrer": lambda self: REVENU.append(1)})(), SV.CTRL; vers = lambda **k: {x: y for x, y in A.http({"action": "ps5", **k}).items() if x in ("ok", "message")}
print("   avant :", A.comprendre("allume la ps5"), "|", A.agir("ps5", "éteindre")); C._presse_dispo = lambda: False; print("   ailleurs que sur Windows :", vers(quoi="connecter")); C._presse_dispo = lambda: True
print("  ", vers(quoi="connecter"), voir("ps5")["etape"], vers(quoi="fini"), voir("ps5")["etape"], len(OUVERTES), vers(quoi="page"), voir("ps5")["etape"], OUVERTES); copier("un texte quelconque"); copier("ab" * 32); time.sleep(0.3); print("   autre chose copié : rien n'est envoyé", SONY.demandes, "|", voir("ps5")["suivi"], "|", voir("ps5")["etape"]); copier('{"error":"invalid_grant"}'); time.sleep(0.3); print("   pas connecté chez Sony :", voir("ps5")["etape"], voir("ps5")["suivi"]); vers(quoi="page")
copier('{"npsso":"' + "Xy" * 32 + '"}'); attendre(lambda: "connecté" in C.etat("ps5")["message"]); print("   mauvais jeton :", voir("ps5")["suivi"], "|", voir("ps5")["compte"]); copier('{"npsso":"' + JET + '"}'); print("   connecté :", attendre(lambda: voir("ps5")["compte"]), voir("ps5")["etape"] == "", "| presse-papiers vidé :", attendre(lambda: PRESSE["t"] == ""), "| HAPPY revient devant :", len(REVENU), PAROLES[-1]); SV.CTRL = vrai_ctrl
print("   le jeu :", attendre(lambda: (voir("ps5")["jeu"] or {}).get("minutes")), voir("ps5")["jeu"], voir("ps5")["jeux"], "|", A.comprendre("à quoi je joue ?")); print("   pas encore associée :", voir("ps5")["associee"], A.ps5("allumer"))
print("   le code :", vers(quoi="associer", code="123")); print("    ", vers(quoi="associer", code="99999999")); CONSOLE.montre = False; print("    ", vers(quoi="associer", code="01234567")); CONSOLE.montre = True; print("    ", vers(quoi="associer", code="0123 4567"), voir("ps5")["associee"])
GARDE = [j.CONFIG["ps5_compte_jeton"], j.CONFIG["ps5_console_cle"]]; T_ = json.dumps(A.vue()); print("   au coffre :", all(map(SEC.est_secret, ("ps5_compte_jeton", "ps5_console_cle"))), "| jamais vers la page :", not any(x in T_ for x in (CONSOLE.cle, CONSOLE.secret, "suite1", "1234567890123456789", JET)), "| le jeton copié n'est pas gardé :", JET not in "".join(GARDE),
      "| ni dans config.json :", not [1 for d, _, fs in os.walk(os.environ["HOME"]) for f in fs if f == "config.json" and any(x in open(os.path.join(d, f), encoding="utf-8").read() for x in (CONSOLE.cle, "suite1", CONSOLE.secret))])
print("   en veille :", A.comprendre("mets ma ps5 en veille"), CONSOLE.recu, PS.code, "|", A.comprendre("éteins la ps5"), "|", voir("ps5")["jeu"]); print("   allumer :", A.comprendre("allume ma PS5 s'il te plaît"), PS.reveils[0].split("\n")[1:3], attendre(lambda: not A._ps["reveil"]), "|", A.agir("ps5", "allumer"))
PS.code, PS.obeit, A.REVEIL_PS5_S = 620, False, 0.4; A.agir("ps5", "allumer"); print("   elle ne s'allume pas :", voir("ps5")["reveil"], attendre(lambda: voir("ps5")["conseil"])); PS.obeit, A.REVEIL_PS5_S = True, 45
print("   depuis le téléphone :", j.repondre_a_distance("allume ma ps5"), attendre(lambda: PS.code == 200), "|", j.repondre_a_distance("éteins ma ps5"), attendre(lambda: PS.code == 620), "| l'IA aussi :", dire(action="allumer", appareil="ps5")); attendre(lambda: not A._ps["reveil"])
PS.code = 200; CONSOLE.profil = True; print("   profil avec code :", A.agir("ps5", "éteindre"), PS.code); CONSOLE.profil = False; PS.code = 200; print("   laissé à l'IA :", [x for x in ("allume la lumière de la ps5", "éteins la ps5 et la lampe", "allume la ps5 dans une heure") if A.comprendre(x) is None])
SONY.acces = "périmé"; print("   accès renouvelé :", A._compte().en_cours()["nom"], SONY.suite, json.loads(j.CONFIG["ps5_compte_jeton"])["suite"]); SONY.jeu = False; A._relire_jeu(); print("   aucun jeu :", voir("ps5")["jeu"], A.ps5("état")); SONY.acces, SONY.perdu = "x", True; A._relire_jeu(); print("   Sony redemande :", voir("ps5")["perdu"], voir("ps5")["compte"], "| elle s'allume toujours :", voir("ps5")["associee"]); SONY.perdu, SONY.jeu = False, True
CONSOLE.version = "2.0"; CONSOLE.demandes.clear(); PS.code = 200; print("   une version plus récente :", A.agir("ps5", "éteindre")["ok"], CONSOLE.demandes); CONSOLE.version = "1.0"; PS.code = 200
CONSOLE.fermee = True; CONSOLE.demandes.clear(); print("   elle refuse :", A.agir("ps5", "éteindre"), len(CONSOLE.demandes), "| la clé reste :", voir("ps5")["associee"], voir("ps5")["refus"]); CONSOLE.fermee = False; CONSOLE.fermee = "80108b12"; CONSOLE.demandes.clear(); A._ps["refus"] = False; print("   pas activée pour ce compte :", A.agir("ps5", "éteindre"), len(CONSOLE.demandes), "| associer de nouveau :", voir("ps5")["refus"]); CONSOLE.fermee = False; print("   puis accepte :", A.agir("ps5", "éteindre"), voir("ps5")["refus"]); print("  ", vers(quoi="deconnecter"), j.CONFIG["ps5_compte_jeton"] == j.CONFIG["ps5_console_cle"] == ""); j.CONFIG["maison_appareils"].update(L); PS.code = 200; voir("ps5")

print("=== 11) le plan"); L = [{"nom": "Salon", "x": 0, "z": 0, "l": 50, "p": 1}, {"nom": " Chambre <b> ", "x": 5, "z": 0, "l": 4, "p": 3}, {"nom": "Salon", "x": 9, "z": 9, "l": 4, "p": 3}]
print("  ", A.definir_plan({"pieces": L, "places": {"tele": "Chambre b", "ps5": "Nulle part"}}), j.CONFIG["maison_plan"]); print("  ", {a["id"]: a["piece"] for a in A.vue()["appareils"]})
print("  ", [A.definir_plan(x)["message"] for x in ({}, {"pieces": []}, {"pieces": [{"nom": "x", "x": "nan", "z": 0, "l": 1, "p": 1}]}, "x")], A.definir_plan(None), len(A.vue()["pieces"]))

print("=== 12) avec Home Assistant : ses pièces, ses appareils")
ETATS = [{"entity_id": e, "state": s, "attributes": {"friendly_name": n, **a}} for e, s, n, a in (("light.x", "on", "Lampe", {"brightness": 128}), ("light.y", "off", "Lampe chambre", {}), ("cover.v", "open", "Volet", {"current_position": 30}), ("climate.c", "heat", "Radiateur", {"current_temperature": 19.5, "temperature": 20}), ("sensor.t", "18.2", "Température", {"device_class": "temperature"}), ("sensor.z", "3", "Autre", {}), ("lock.p", "locked", "Porte", {}), ("scene.s", "x", "Film", {}))]
APPELS = []
def requete(m, c, b=None):
    if c == "/api/template": return [{"nom": "Séjour", "entites": ["light.x", "cover.v"]}, {"nom": "Chambre", "entites": []}]
    if c == "/api/states": return ETATS
    APPELS.append((c, b)); return []
D._requete = requete; j.CONFIG.update(ha_url="http://ha", ha_jeton="j"); A.vue(); attendre(lambda: A._ha["liste"]); v = A.vue()
print("  ", [p["nom"] for p in v["pieces"]]); print("  ", [(a["id"], a["piece"], a["allume"], a.get("niveau"), a.get("ouverture"), a.get("mesure")) for a in v["appareils"]])
print("  ", A.agir("light.x", "luminosité", "40"), A.agir("lock.p", "déverrouiller")["ok"], A.agir("../x", "allumer")["message"], APPELS)

print("=== 13) la page")
from playwright.sync_api import sync_playwright
from page_test import ouvrir, page_prete
import happy_serveur as S
_, url = S.lancer_serveur(); ERREURS = []
with sync_playwright() as pw:
    p = page_prete(ouvrir(pw), url, 1440, 900); p.on("pageerror", lambda e: ERREURS.append(str(e)))
    lire = lambda s: " ".join(p.inner_text(s).split())
    p.evaluate("HAPPY.coque.allerA('travail'); HAPPY.aller('domotique')"); p.wait_for_selector(".ms-etiquette[data-app=tele].on", timeout=20000); p.wait_for_timeout(1500)
    print("   3D :", p.evaluate("[document.querySelector('#p-domotique .eq-salle').classList.contains('eq-3d'), document.querySelector('#ms-scene').width > 300]"), "|", lire("#ms-resume"))
    p.evaluate("document.querySelector('.ms-etiquette[data-app=tele]').click()"); p.wait_for_selector("#ms-panneau [data-quoi=volume]"); print("   panneau :", p.locator("#ms-panneau button").all_inner_texts())
    n = len(TV.demandes); p.click("#ms-panneau [data-valeur=netflix]"); p.wait_for_selector("#ms-panneau [data-valeur=netflix][aria-pressed=true]", timeout=9000); print("   Netflix :", TV.demandes[n:])
    p.evaluate("e => { const c = document.querySelector('#ms-panneau [data-quoi=volume]'); c.value = 33; c.dispatchEvent(new Event('input', { bubbles: true })); c.dispatchEvent(new Event('change', { bubbles: true })); }"); print("   volume :", attendre(lambda: (p.wait_for_timeout(50), TV.volume == 33)[1]))
    p.evaluate("document.querySelector('.ms-etiquette[data-app=ps5]').click()"); p.wait_for_selector("#ms-panneau [data-quoi=jouer]"); print("   PS5 :", p.locator("#ms-panneau button").all_inner_texts(), "|", p.get_attribute("#ms-champ", "placeholder"))
    p.fill("#ms-champ", "elle est allumée ?"); p.press("#ms-champ", "Enter"); p.wait_for_function("document.querySelector('#ms-msg').textContent.includes('PS5')"); print("   la barre :", lire("#ms-msg"), "| vidée :", p.input_value("#ms-champ") == "")
    ENVOYES = []; p.route("**/api/envoyer", lambda r: (ENVOYES.append(r.request.post_data_json), r.fulfill(json={"ok": True}))[1]);
    p.fill("#ms-champ", "raconte une blague"); p.click("#ms-go"); p.wait_for_function("document.querySelector('#ms-msg').textContent.includes('réfléchis')"); p.evaluate("document.dispatchEvent(new CustomEvent('happy-message', { detail: { role: 'jarvis', texte: 'Voilà.' } }))"); print("   le reste va à HAPPY :", ENVOYES, "| sa réponse :", lire("#ms-msg")); p.unroute("**/api/envoyer")
    p.evaluate("document.querySelector('.ms-etiquette[data-app=ps5]').click()"); p.click("#ms-panneau [data-ps5=connecter]"); p.wait_for_selector("#ms-panneau [data-ps5=fini]"); print("   connecter la PS5 :", lire("#ms-panneau h3"), "|", OUVERTES[-1]); p.click("#ms-panneau [data-ps5=fini]"); p.wait_for_selector("#ms-panneau .ms-dessin"); print("   avant d'ouvrir :", lire("#ms-panneau h3"), "|", lire("#ms-panneau .ms-touches"), "|", OUVERTES[-1]); p.click("#ms-panneau [data-ps5=page]"); p.wait_for_selector("#ms-panneau :text('Rouvrir')"); copier('{"npsso":"' + JET + '"}')
    p.wait_for_selector("#ms-code", timeout=15000); p.fill("#ms-code", "123"); p.press("#ms-code", "Enter"); print("   puis :", lire("#ms-panneau h3 >> nth=0"), "|", lire("#ms-msg")); p.fill("#ms-code", "01234567"); p.click("#ms-panneau [data-ps5=associer]"); p.wait_for_selector("#ms-panneau [data-quoi='éteindre']", timeout=15000); p.wait_for_selector("#ms-panneau .ms-jeu"); print("   connectée :", lire("#ms-panneau .ms-jeu >> nth=0"), "|", lire("#ms-panneau .ms-jeux"))
    p.click("#ms-panneau [data-quoi='éteindre']"); p.wait_for_selector("#ms-panneau [data-quoi=allumer]", timeout=15000); print("   en veille :", PS.code, "|", lire("#ms-msg")); p.click("#ms-panneau [data-quoi=allumer]"); p.wait_for_selector("#ms-panneau [data-quoi='éteindre']", timeout=15000); print("   rallumée :", PS.code)
    p.keyboard.press("Escape"); p.evaluate("document.activeElement.blur(); document.querySelector('#ms-panneau [data-fermer]')?.click()"); print("   refermé :", p.is_hidden("#ms-panneau"))
    p.click("#ms-arranger"); p.wait_for_timeout(1200); p.evaluate("document.querySelector('.ms-piece[data-piece=Chambre]').click()"); p.fill("#ms-nom-piece", "Chambre de Flo"); p.click("[data-plan=renommer]"); p.wait_for_selector(".ms-piece[data-piece='Chambre de Flo']"); p.click("[data-plan=ajouter]"); p.wait_for_selector(".ms-piece[data-piece='Pièce 1']")
    print("   arrangé :", [x["nom"] for x in j.CONFIG["maison_plan"]["pieces"]], j.CONFIG["maison_plan"]["places"].get("light.y")); p.click("#ms-arranger")
    p.click("#ms-vue"); p.wait_for_selector("#ms-liste .ms-app"); print("   vue simple :", p.locator("#ms-liste h3").all_inner_texts(), p.locator("#ms-liste .ms-app").count(), "| tient à l'écran :", p.evaluate("(e => e.scrollWidth <= e.clientWidth + 1)(document.querySelector('#p-domotique .eq-salle'))"))
    APPELS.clear(); p.click("#ms-liste [data-id='light.y'][data-quoi=allumer]"); print("   lampe :", attendre(lambda: (p.wait_for_timeout(50), APPELS)[1]), APPELS)
    print("   erreurs :", ERREURS)
print("=== 14) oublier"); print("  ", A.oublier("tele"), A.oublier("x")["ok"], j.CONFIG["tele_lg_jeton"] == "", sorted(j.CONFIG["maison_appareils"]))
sys.stdout.flush(); os._exit(0)

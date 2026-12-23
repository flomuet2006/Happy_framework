import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Connexions gardées ouvertes : une requête refusée sans que son corps soit lu ne doit pas abîmer la suivante.
# C'était la cause des « 501 », des pages blanches ou sans style après Ctrl+R.
import sys, os, re, time, socket, threading
os.environ["HOME"] = os.path.abspath("home_cx_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_mobile as M
import happy_serveur as S

CORPS = b'{"texte": "bonjour"}'


def requete(methode, chemin, corps=b"", hote="127.0.0.1", **entetes):
    lignes = [f"{methode} {chemin} HTTP/1.1", f"Host: {hote}"]
    if methode == "POST":
        lignes += ["Content-Type: application/json", f"Content-Length: {len(corps)}"]
    lignes += [f"{k.replace('_', '-')}: {v}" for k, v in entetes.items()]
    return "\r\n".join(lignes).encode() + b"\r\n\r\n" + corps


def envoyer(port, *requetes):
    """Plusieurs requêtes à la suite sur UNE connexion, comme un navigateur qui la réutilise -> codes reçus."""
    with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
        recu, fin = b"", "fermée proprement"
        try:
            s.sendall(b"".join(requetes))
            while True:
                bloc = s.recv(65536)
                if not bloc:
                    break
                recu += bloc
        except ConnectionError:
            fin = "COUPÉE"
        except socket.timeout:
            fin = "restée ouverte"
    return [int(c) for c in re.findall(rb"HTTP/1\.1 (\d{3}) ", recu)], fin


print("=== 1) page du PC")
serveur = S.ServeurJarvis(("127.0.0.1", 0), S.Gestionnaire)
serveur.jeton = "jeton-de-test"
threading.Thread(target=serveur.serve_forever, daemon=True).start()
pc = serveur.server_address[1]
JETON = {"X_Jarvis_Token": "jeton-de-test"}
STYLE = requete("GET", "/style.css", Connection="close")
print("  refus sans jeton, puis style.css   :", *envoyer(pc, requete("POST", "/api/quitter", CORPS), STYLE))
print("  mauvais jeton, puis style.css      :", *envoyer(pc, requete("POST", "/api/etat", CORPS, X_Jarvis_Token="faux"), STYLE))
print("  corps trop gros, puis style.css    :", *envoyer(pc, requete("POST", "/api/etat", b"x" * 300_000, **JETON), STYLE))
print("  corps illisible, puis style.css    :", *envoyer(pc, requete("POST", "/api/etat", b"pas du json", **JETON), STYLE))
print("  demande acceptée, puis style.css   :", *envoyer(pc, requete("POST", "/api/minuteur/annuler", b'{"id": 0}', **JETON), STYLE))
print("  sans corps, puis style.css         :", *envoyer(pc, requete("POST", "/api/minuteur/annuler", **JETON), STYLE))

print("=== 2) page du téléphone")
s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
j.CONFIG["telephone_port"] = port


class FauxCtrl:
    _verrou = threading.Lock(); traitement_en_cours = False; etat = "veille"
    def __getattr__(self, nom): return lambda *a, **k: None


T = M.Telephone(FauxCtrl())
T.demarrer()
T.groupe = None
PAGE = requete("GET", "/m.css", Connection="close")
print("  partage reçu, puis m.css           :", *envoyer(port, requete("POST", "/partage", CORPS), PAGE))
print("  autre site, puis m.css             :", *envoyer(port, requete("POST", "/api/etat", CORPS, Origin="https://exemple.fr"), PAGE))
print("  hôte inconnu, puis m.css           :", *envoyer(port, requete("POST", "/api/etat", CORPS, hote="exemple.fr"), PAGE))
print("  groupe absent, puis m.css          :", *envoyer(port, requete("POST", "/api/groupe/etat", CORPS), PAGE))
print("  sans appareil, puis m.css          :", *envoyer(port, requete("POST", "/api/piece", CORPS), PAGE))
print("  corps trop gros, puis m.css        :", *envoyer(port, requete("POST", "/api/appairer", b"x" * 20_000), PAGE))
print("  code faux, puis m.css              :", *envoyer(port, requete("POST", "/api/appairer", b'{"code": "000"}'), PAGE))

print("=== 3) la page ne demande plus la fermeture de HAPPY à chaque rechargement")
with open(os.path.join(RACINE, "web", "app.js"), encoding="utf-8") as f:
    print("  envoi à la fermeture de la page    :", "sendBeacon" in f.read())
os._exit(0)

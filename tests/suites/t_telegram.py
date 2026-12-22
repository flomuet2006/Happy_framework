import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, json, time, threading, queue
os.environ["HOME"] = os.path.abspath("home_t_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
os.environ["JARVIS_SANS_TELEGRAM"] = "1"
sys.path.insert(0, RACINE)
import happy as j, happy_telegram as T
j._prononcer = lambda a: None
ENVOIS = []; ACTIONS = []; ENTREES = queue.Queue(); MODE = {"conflit": False}
JETON = "123456789:" + "A" * 35
class Rep:
    def __init__(s, code, d, brut=b""): s.status_code = code; s._d = d; s.text = json.dumps(d); s.content = brut
    def json(s): return s._d
    def raise_for_status(s): pass
def post(url, json=None, timeout=None):
    m = url.rsplit("/", 1)[1]
    if "/bot" + JETON not in url: return Rep(401, {"ok": False, "description": "Unauthorized"})
    if m == "getMe": return Rep(200, {"ok": True, "result": {"username": "JarvisFloBot"}})
    if m == "deleteWebhook": return Rep(200, {"ok": True, "result": True})
    if m == "getUpdates":
        if MODE["conflit"]: time.sleep(0.2); return Rep(409, {"ok": False, "description": "Conflict: terminated by other getUpdates request"})
        try: return Rep(200, {"ok": True, "result": [ENTREES.get(timeout=0.5)]})
        except queue.Empty: return Rep(200, {"ok": True, "result": []})
    if m == "sendMessage": ENVOIS.append((json["chat_id"], json["text"])); return Rep(200, {"ok": True, "result": {}})
    if m == "sendChatAction": ACTIONS.append(json["chat_id"]); return Rep(200, {"ok": True, "result": True})
    if m == "getFile": return Rep(200, {"ok": True, "result": {"file_path": "voice/f.oga", "file_size": 1000}})
    return Rep(404, {"ok": False, "description": "Not Found"})
T.requests.post = post
T.requests.get = lambda url, timeout=None: Rep(200, {}, b"OggS faux vocal")
j.repondre_a_distance = lambda texte, historique=None: (time.sleep(0.3), f"Réponse à « {texte} » (contexte {len(historique or [])} msg)")[1]
j.transcrire_audio = lambda octets, mime: "quelle heure est-il" if octets.startswith(b"OggS") else ""
n = [0]
def message(chat, texte=None, **extra):
    n[0] += 1; m = {"chat": {"id": chat, "type": "private"}, "from": {"first_name": "Flo"}, **extra}
    if texte is not None: m["text"] = texte
    ENTREES.put({"update_id": n[0], "message": m})
def jusqua(f, s=30):                       # attend un résultat au lieu d'un temps fixe (serveur de tests parfois très lent)
    fin = time.time() + s
    while time.time() < fin and not f():
        time.sleep(0.03)


def attendre(k, t=30):
    fin = time.time() + t
    while len(ENVOIS) < k and time.time() < fin: time.sleep(0.05)
print(T.definir_jeton("pas un jeton")["message"])
print(T.definir_jeton(JETON)["message"])
jusqua(lambda: "répond depuis ce PC" in T.etat()["message"]); print("état :", T.etat()["message"])
message(999, "salut"); attendre(1); print("inconnu :", ENVOIS[-1])
message(999, "re"); time.sleep(1.2); print("inconnu 2e fois -> rien de plus :", len(ENVOIS) == 1)
c = T.generer_code(); print(c["message"])
message(42, "/start 000000"); attendre(2); print("mauvais code :", ENVOIS[-1][1][:30])
message(42, "/start " + c["code"]); attendre(3); print("bon code :", ENVOIS[-1][1][:40], "| comptes :", T.etat()["comptes"])
message(42, "/start " + c["code"]); attendre(4); print("code réutilisé (déjà appairé -> aide) :", ENVOIS[-1][1][:30])
message(42, "quoi de prévu demain ?"); attendre(5); print("réponse :", ENVOIS[-1], "| 'écrit…' envoyé :", 42 in ACTIONS)
message(42, "et après-demain ?"); attendre(6); print("contexte :", ENVOIS[-1][1])
message(42, None, voice={"file_id": "v1", "mime_type": "audio/ogg", "file_size": 1000}); attendre(8)
print("vocal :", ENVOIS[-2][1], "->", ENVOIS[-1][1])
message(42, None, photo=[{"file_id": "p"}]); attendre(9); print("photo :", ENVOIS[-1][1][:50])
message(42, "/oublie"); attendre(10); print(ENVOIS[-1][1])
print("\nalerte (minuteur) ->", end=" "); k = len(ENVOIS); j.pousser_alerte("⏰ Minuteur terminé : pâtes"); attendre(k + 1); print(ENVOIS[-1])
print("long message découpé :", T.envoyer(42, "x" * 9000), [len(t) for c_, t in ENVOIS[-3:]])
print("\n--- groupe : export / fusion")
exp = T._exporter(); print("export :", exp["bot"], list(exp["autorises"]))
T._fusionner({"jeton": "vieux", "jeton_t": 1, "autorises": {"42": {"nom": "Flo", "t": 1, "retire": True}, "77": {"nom": "Tel2", "t": time.time() + 5}}})
print("après fusion : jeton gardé ?", j.CONFIG["telegram_jeton"] == JETON, "| comptes :", [x["id"] for x in T.etat()["comptes"]])
T.retirer("77"); print("retiré :", [x["id"] for x in T.etat()["comptes"]])
k = len(ENVOIS); message(77, "coucou"); attendre(k + 1); print("compte retiré refusé :", ENVOIS[-1])
print("\n--- deux PC : conflit 409")
MODE["conflit"] = True; T._demarre_a = 0; jusqua(lambda: T.etat()["conflit"]); print("état :", T.etat()["message"], "| conflit :", T.etat()["conflit"])

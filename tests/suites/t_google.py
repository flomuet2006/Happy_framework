import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, json, time, threading, base64, datetime, urllib.parse, urllib.request
os.environ["HOME"] = os.path.abspath("home_g_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, RACINE)
import requests as vrai
import happy as j, happy_google as G, happy_outils as O
j._prononcer = lambda a: None; dits = []; j.sortie_callback = lambda m: dits.append(m)
APPELS = []; ETAT = {"jeton": "A1", "expire401": False, "grant_ok": True}
def b64(t): return base64.urlsafe_b64encode(t.encode()).decode().rstrip("=")
now = datetime.datetime.now().replace(second=0, microsecond=0)
demain9 = (now + datetime.timedelta(days=1)).replace(hour=9, minute=0)
dans8 = now + datetime.timedelta(minutes=8)
EVS = {"primary": [
    {"id": "ev1", "summary": "Dentiste", "start": {"dateTime": demain9.astimezone().isoformat()}},
    {"id": "ev2", "summary": "Anniversaire de Léa", "start": {"date": (now + datetime.timedelta(days=1)).date().isoformat()}},
    {"id": "evJ", "summary": "Créé par HAPPY", "start": {"dateTime": demain9.astimezone().isoformat()}, "extendedProperties": {"private": {"jarvis": "1"}}},
    {"id": "ev3", "summary": "Réunion BTS", "start": {"dateTime": dans8.astimezone().isoformat()}},
], "ecole@group": [{"id": "ev4", "summary": "Cours de réseau", "start": {"dateTime": demain9.astimezone().isoformat()}}]}
MAILS = {"m1": {"id": "m1", "labelIds": ["UNREAD", "INBOX"], "snippet": "Votre relevé de novembre est disponible", "internalDate": str(int(time.time()*1000)),
                "payload": {"headers": [{"name": "From", "value": "Banque <info@banque.fr>"}, {"name": "Subject", "value": "Relevé"}, {"name": "Date", "value": "Tue, 11 Nov 2026"}],
                            "mimeType": "multipart/alternative", "parts": [
                                {"mimeType": "text/html", "body": {"data": b64("<html><head><style>p{}</style></head><body><p>Bonjour,</p><div>Votre relevé est <b>prêt</b>.</div><script>x()</script></body></html>")}}]}},
         "m2": {"id": "m2", "labelIds": ["INBOX"], "snippet": "On se voit demain ?", "internalDate": "1700000000000",
                "payload": {"headers": [{"name": "From", "value": "\"Paul\" <paul@x.fr>"}, {"name": "Subject", "value": "Demain"}],
                            "mimeType": "text/plain", "body": {"data": b64("Salut, on se voit demain ?\n\nLe lun. 10 nov. 2026, Flo a écrit :\n> vieux message\n")}}}}
class Rep:
    def __init__(s, code, d): s.status_code = code; s._d = d; s.content = json.dumps(d).encode() if d is not None else b""; s.text = json.dumps(d)
    def json(s): return s._d
def fausse_requete(methode, url, params=None, json=None, timeout=None, headers=None, data=None):
    APPELS.append((methode, url, params, json))
    auth = (headers or {}).get("Authorization", "")
    if "oauth2.googleapis.com/token" in url:
        if data.get("grant_type") == "authorization_code":
            assert data["code"] == "CODE42" and data["code_verifier"], data
            return Rep(200, {"access_token": "A1", "refresh_token": "R1", "expires_in": 3600, "scope": " ".join(G.PORTEES)})
        if not ETAT["grant_ok"]: return Rep(400, {"error": "invalid_grant"})
        ETAT["jeton"] = "A2"; return Rep(200, {"access_token": "A2", "expires_in": 3600})
    if auth != "Bearer " + ETAT["jeton"]: return Rep(401, {"error": "expired"})
    if "userinfo" in url: return Rep(200, {"email": "moi@gmail.com"})
    if url.endswith("/messages") and methode == "GET":
        q = dict(params)["q"] if isinstance(params, dict) else ""
        ids = [{"id": "m1"}] if "is:unread" in q else [{"id": "m2"}] if "paul" in q else [{"id": "m1"}, {"id": "m2"}]
        return Rep(200, {"messages": ids})
    if "/messages/m" in url:
        mid = url.rsplit("/", 1)[1]; return Rep(200, MAILS[mid])
    if url.endswith("/messages/send"): return Rep(200, {"id": "envoye"})
    if url.endswith("/labels/INBOX"): return Rep(200, {"messagesUnread": 1})
    if url.endswith("/calendarList"): return Rep(200, {"items": [{"id": "primary", "primary": True, "selected": True}, {"id": "ecole@group", "selected": True}, {"id": "cache@x", "selected": False}]})
    if "/events" in url and methode == "GET":
        cal = urllib.parse.unquote(url.split("/calendars/")[1].split("/")[0])
        tmin = datetime.datetime.fromisoformat(params["timeMin"]); tmax = datetime.datetime.fromisoformat(params["timeMax"])
        def debut(e):
            d = e["start"]; return datetime.datetime.fromisoformat(d.get("dateTime") or d["date"] + "T00:00:00").astimezone()
        return Rep(200, {"items": [e for e in EVS.get(cal, []) if tmin <= debut(e) < tmax]})
    if url.endswith("/events") and methode == "POST": return Rep(200, {"id": "gNEW"})
    if "/events/" in url and methode == "DELETE": return Rep(204, None)
    return Rep(404, {"error": "inconnu " + url})
G.requests.request = fausse_requete
G.requests.post = lambda url, data=None, timeout=None: fausse_requete("POST", url, data=data)
print("=== connexion")
print(G.definir_client('{"installed":{"client_id":"123-abc.apps.googleusercontent.com","client_secret":"GOCSPX-x"}}'))
def navigateur(url):
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    assert q["code_challenge_method"] == ["S256"] and "gmail.send" in q["scope"][0]
    def visite():
        time.sleep(0.3)
        # un visiteur sans le bon « state » est ignoré
        try: urllib.request.urlopen(q["redirect_uri"][0] + "/?code=PIRATE&state=faux", timeout=3)
        except Exception as e: print("  state faux ->", getattr(e, "code", e))
        print("  page :", urllib.request.urlopen(q["redirect_uri"][0] + "/?code=CODE42&state=" + q["state"][0], timeout=3).read().decode()[:0] or "ok")
    threading.Thread(target=visite, daemon=True).start(); return True
G.webbrowser.open = navigateur
print(G.connecter()["message"])
for _ in range(300):
    if not G._etat["en_cours"]: break
    time.sleep(0.1)
print("etat :", {k: v for k, v in G.etat().items() if k in ("connecte", "compte", "message")})
with open(G._chemin(), encoding="utf-8") as f:
    jetons_clairs = "clair" in json.load(f)
protection_correcte = (not jetons_clairs) if os.name == "nt" else jetons_clairs
assert protection_correcte, "Les jetons doivent être chiffrés sous Windows et suivent le stockage local sur Linux."
print("fichier jetons protégés pour la plateforme ? ", protection_correcte, "(Linux : normal, DPAPI sous Windows)")
print("\n=== mails")
print(O.lire_mails(5)); print("--"); print(j.OUTILS_DISPONIBLES["lire_mail"](numero=1))
print("--"); print(j.OUTILS_DISPONIBLES["chercher_mails"](recherche="from:paul")); print("--"); print(j.OUTILS_DISPONIBLES["lire_mail"](numero=1))
print("briefing contient mails :", "Relevé" in O.briefing_du_matin())
print("\n=== envoi (après confirmation seulement)")
O.nouveau_tour(); print(O.rediger_mail("paul@x.fr", "Ok", "À demain !")[:40]); print(O.envoyer_mail_brouillon()[:60])
O.nouveau_tour(); print(O.envoyer_mail_brouillon())
envoi = [a for a in APPELS if a[1].endswith("/send")][-1]; brut = base64.urlsafe_b64decode(envoi[3]["raw"]).decode()
print("  To/From :", "To: paul@x.fr" in brut, "From: moi@gmail.com" in brut)
def jusqua(f, s=30):                       # attend un résultat au lieu d'un temps fixe (serveur de tests parfois très lent)
    fin = time.time() + s
    while time.time() < fin and not f():
        time.sleep(0.03)


print("\n=== agenda")
print(O.consulter_agenda("demain"))
print(O.ajouter_evenement("Appeler maman", "demain 18h", 0, "hebdomadaire"))
jusqua(lambda: any(e.get("google_id") for e in O._lire("agenda.json", [])))
post = [a for a in APPELS if a[0] == "POST" and a[1].endswith("/events")][-1][3]
print("  copie Google :", post["summary"], post.get("recurrence"), post["start"])
print("  google_id local :", [e.get("google_id") for e in O._lire("agenda.json", [])])
print(O.supprimer_evenement("maman")); jusqua(lambda: any(a[0] == "DELETE" for a in APPELS))
print("  DELETE :", [a[1].rsplit("/", 1)[1] for a in APPELS if a[0] == "DELETE"])
print("\n=== rappel d'un événement Google (8 min)")
alertes = []; j._alerter = lambda t, urgent=False, differable=True: alertes.append((t, urgent))
G._verifier_rappels(); G._verifier_rappels(); print(alertes)
print("\n=== jeton expiré -> rafraîchi")
ETAT["jeton"] = "A2"; jet = G._lire_jetons(); jet["expire"] = time.time() + 999; jet["access_token"] = "VIEUX"; G._ecrire_jetons(jet)
print(G.tester())
print("\n=== Google révoque l'accès")
ETAT["grant_ok"] = False; jet = G._lire_jetons(); jet["access_token"] = "VIEUX"; G._ecrire_jetons(jet); ETAT["jeton"] = "A9"
print(O.lire_mails(3)); print("connecte :", G.connecte(), "| agenda sans Google :", O.consulter_agenda("demain"))
print("\n=== distant")
print("lire_mail distant ?", "lire_mail" in j.OUTILS_DISTANT); G.regler("mails_distant", True); print("après autorisation :", "lire_mail" in j.OUTILS_DISTANT, "| envoi distant :", "envoyer_mail_brouillon" in j.OUTILS_DISTANT)
print("outils pour 'des mails de paul ?' :", sorted(t["function"]["name"] for t in j._outils_envoyes([{"role":"user","content":"des mails de paul ?"}]) if "mail" in t["function"]["name"]))

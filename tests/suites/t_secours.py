import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.0 : cerveau de secours (2e fournisseur compatible OpenAI) + santé du cerveau.
# Un faux fournisseur tourne sur 127.0.0.1 (format OpenAI : /models, /chat/completions, flux SSE, outils) ;
# un faux Groq tombe en panne à la demande. Aucun appel réseau extérieur.
import sys, os, time, json, threading
from types import SimpleNamespace as NS
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_secours_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)

RECUS = []
FAUX = {"modeles": ["mistral-embed", "mistral-small-latest", "mistral-medium-latest", "codestral-latest", "open-mistral-7b"],
        "sans_outils": set(), "cle": "cle-secours-test", "panne": False}


class Faux(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, code, d):
        b = json.dumps(d).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.headers.get("Authorization") != "Bearer " + FAUX["cle"]:
            return self._json(401, {"message": "Unauthorized"})
        self._json(200, {"object": "list", "data": [{"id": m} for m in FAUX["modeles"]]})

    def do_POST(self):
        corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        RECUS.append(corps)
        if self.headers.get("Authorization") != "Bearer " + FAUX["cle"]:
            return self._json(401, {"message": "Unauthorized"})
        if FAUX["panne"]:
            return self._json(503, {"message": "service unavailable"})
        if corps["model"] in FAUX["sans_outils"] and corps.get("tools"):
            return self._json(400, {"message": "tools not supported"})
        dernier = corps["messages"][-1]["content"]
        appel = "outil" in dernier and corps.get("tools")
        if corps.get("stream"):
            self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
            def env(d):
                self.wfile.write(("data: " + json.dumps(d) + "\n\n").encode()); self.wfile.flush()
            if appel:
                env({"choices": [{"index": 0, "delta": {"role": "assistant", "tool_calls": [{"index": 0, "id": "abcdefghi", "type": "function", "function": {"name": "donner_heure", "arguments": ""}}]}}]})
                env({"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "function": {"arguments": "{}"}}]}}]})
            else:
                for mot in ["Bonjour", " depuis", " le", " secours."]:
                    env({"choices": [{"index": 0, "delta": {"content": mot}}]})
            env({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": {"total_tokens": 42}})
            self.wfile.write(b"data: [DONE]\n\n"); return
        msg = {"role": "assistant", "content": None if appel else "Réponse du secours (" + corps["model"] + ")."}
        if appel:
            msg["tool_calls"] = [{"id": "zyxwvutsr", "type": "function", "function": {"name": "donner_heure", "arguments": {}}}]
        self._json(200, {"id": "x", "choices": [{"index": 0, "message": msg, "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})


serveur = ThreadingHTTPServer(("127.0.0.1", 0), Faux)
threading.Thread(target=serveur.serve_forever, daemon=True).start()

import happy as j
import happy_fournisseurs as F
for f in F.FOURNISSEURS.values():
    f["url"] = "http://127.0.0.1:%d/v1" % serveur.server_port
j._local = None
NOTIFS = []
j.notifier = lambda t, *a, **k: NOTIFS.append(t)
j._REMPLACEMENT["dernier_controle"] = time.time()


class ErreurGroq(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message); self.status_code = status_code


GROQ = {"panne": None}


def creer(model, messages, **k):
    if GROQ["panne"]:
        raise GROQ["panne"]
    return NS(choices=[NS(message=NS(content="Réponse de Groq.", tool_calls=None), finish_reason="stop")], usage=None)


j.client_ia = NS(chat=NS(completions=NS(create=creer)), models=NS(list=lambda: NS(data=[NS(id=j.MODELE_IA, created=1)])))
j.MODELES_SECOURS_AUTO = []

print("=== 1) configuration : clé refusée, puis bonne clé (meilleur modèle choisi ET testé avec outils)")
print("  mauvaise clé :", j._secours.configurer("mistral", "mauvaise-cle"))
print("  prêt après refus :", j._secours.pret(), "| rien d'enregistré :", j.CONFIG.get("secours_cle") == "")
FAUX["sans_outils"].add("mistral-medium-latest")
r = j._secours.configurer("mistral", FAUX["cle"])
print("  bonne clé :", r["ok"], "| modèle :", r.get("modele"), "| (medium écarté : pas d'outils)")
print("  test fait avec un outil :", bool(RECUS[-1].get("tools")), "| prêt :", j._secours.pret(), "| ia_disponible :", j.ia_disponible())
FAUX["sans_outils"].clear()
print("  classement :", F.classer("mistral", F.lister_modeles()))

print("\n=== 2) Groq répond : le secours ne sert pas")
RECUS.clear()
rep, m = j.creer_completion(j.MODELE_IA, [{"role": "user", "content": "salut"}])
print("  ", rep.choices[0].message.content, "| via :", m, "| secours appelé :", len(RECUS))

print("\n=== 3) Groq saturé / en panne / clé refusée / modèle retiré -> secours")
for nom_cas, err in [("limite", ErreurGroq("Rate limit reached. Please try again in 20s.", 429)),
                     ("panne", ErreurGroq("Internal Server Error", 503)),
                     ("clé", ErreurGroq("Invalid API Key", 401))]:
    GROQ["panne"] = err; NOTIFS.clear(); j._SIGNALES.clear(); j._GROQ_SATURE_JUSQUA = 0
    rep, m = j.creer_completion(j.MODELE_IA, [{"role": "user", "content": "salut"}])
    print(f"   {nom_cas:7} -> {rep.choices[0].message.content} | via : {m} | prévenu : {any('je passe par Mistral' in n for n in NOTIFS)}"
          f" | Groq mis en pause : {j.groq_sature()}")
print("   bascules notées :", [(b["de"], b["vers"], b["raison"]) for b in j.SANTE_IA["bascules"][:3]])
print("   requête refusée (erreur de NOTRE demande) : pas de secours :", end=" ")
GROQ["panne"] = ErreurGroq("messages: invalid format", 400)
try:
    j.creer_completion(j.MODELE_IA, [{"role": "user", "content": "x"}]); print("FAUX")
except ErreurGroq:
    print("OK (erreur remontée)")

print("\n=== 4) outils et historique : appels d'outils, identifiants courts (Mistral), objets du SDK")
GROQ["panne"] = ErreurGroq("Internal Server Error", 503)
outils = [{"type": "function", "function": {"name": "donner_heure", "description": "h", "parameters": {"type": "object", "properties": {}}}}]
hist = [{"role": "system", "content": "Tu es HAPPY."},
        NS(role="assistant", content=None, tool_calls=[NS(id="call_groq_tres_long_123", type="function", function=NS(name="donner_heure", arguments="{}"))]),
        {"role": "tool", "tool_call_id": "call_groq_tres_long_123", "content": "14:02"},
        {"role": "user", "content": "utilise un outil"}]
rep, m = j.creer_completion(j.MODELE_IA, hist, tools=outils, tool_choice="auto", reasoning_effort="low")
tc = rep.choices[0].message.tool_calls[0]
envoye = RECUS[-1]
print("  appel d'outil reçu :", tc.function.name, "| arguments en texte :", repr(tc.function.arguments))
print("  identifiants envoyés :", envoye["messages"][1]["tool_calls"][0]["id"], "=", envoye["messages"][2]["tool_call_id"])
print("  option propre à Groq retirée :", "reasoning_effort" not in envoye)

print("\n=== 5) réponse en flux (stream), texte puis outil")
f, m = j.creer_completion(j.MODELE_IA, [{"role": "user", "content": "raconte"}], stream=True)
print("  texte :", "".join(p.choices[0].delta.content or "" for p in f), "| via :", m)
f, m = j.creer_completion(j.MODELE_IA, [{"role": "user", "content": "outil"}], stream=True, tools=outils)
morceaux = [p.choices[0].delta.tool_calls for p in f if p.choices[0].delta.tool_calls]
print("  outil en flux :", morceaux[0][0].function.name, "| index :", morceaux[0][0].index, "| suite des arguments :", morceaux[1][0].function.arguments)

print("\n=== 6) le secours tombe aussi / est désactivé / pas de clé Groq du tout")
FAUX["panne"] = True
try:
    j.creer_completion(j.MODELE_IA, [{"role": "user", "content": "x"}]); print("  FAUX")
except ErreurGroq as e:
    print("  les deux en panne : l'erreur de Groq est remontée :", str(e))
FAUX["panne"] = False
j._secours.regler("actif", False)
try:
    j.creer_completion(j.MODELE_IA, [{"role": "user", "content": "x"}]); print("  FAUX")
except ErreurGroq:
    print("  secours désactivé : pas utilisé, prêt =", j._secours.pret())
j._secours.regler("actif", True)
groq = j.client_ia; j.client_ia = None
rep, m = j.creer_completion(j.MODELE_IA, [{"role": "user", "content": "x"}])
print("  sans clé Groq :", rep.choices[0].message.content, "| via :", m)
j.client_ia = groq

print("\n=== 7) santé du cerveau")
e = j._secours.etat()
print("  secours :", e["nom"], e["modele"], "| prêt :", e["pret"], "| appels :", e["sante"]["appels"] > 0, "| erreurs notées :", e["sante"]["erreurs"] > 0)
print("  dernier état Groq :", j.SANTE_IA["groq"]["ok"], j.SANTE_IA["groq"]["categorie"])
print("  test manuel :", j._secours.regler("tester")["ok"])
print("  retirer :", j._secours.regler("retirer"), "| prêt :", j._secours.pret(), "| clé effacée :", j.CONFIG.get("secours_cle") == "")
serveur.shutdown()

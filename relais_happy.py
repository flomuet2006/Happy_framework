"""
H.A.P.P.Y. -- RELAIS DE CONNEXION TELEGRAM (à héberger UNE fois par le créateur de HAPPY)
==========================================================================================
Rôle : permettre à n'importe qui de connecter Telegram à HAPPY en un clic, sans
copier de clé. Ce programme est le « bot gestionnaire » (Telegram Bot API 9.6) :

  1. HAPPY enregistre un code secret :              POST /pair {"nonce": "..."}
  2. La personne ouvre le lien t.me/newbot/... et confirme la création de SON bot.
  3. Telegram prévient ce programme (mise à jour « managed_bot ») ; il récupère
     la clé du nouveau bot avec getManagedBotToken.
  4. HAPPY la reçoit, une seule fois :              GET /pair/<nonce>

Réglages (variables d'environnement) :
  MANAGER_BOT_TOKEN   clé du bot gestionnaire (créé avec @BotFather, mode « Bot Management » activé)
  PORT                port HTTP (défaut 8080)

Aucune dépendance sauf `requests`. Rien n'est écrit sur disque : les clés restent en mémoire
10 minutes au plus et sont effacées dès qu'elles sont lues. Mettre derrière HTTPS (Caddy,
Cloudflare Tunnel, hébergeur...) : le code secret et la clé circulent par ce canal.
"""
import json
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import requests

API = "https://api.telegram.org"
TOKEN = os.environ.get("MANAGER_BOT_TOKEN", "").strip()
PORT = int(os.environ.get("PORT", "8080"))
DUREE_S = 600
LIMITE_PAR_MIN = 10

_verrou = threading.Lock()
_attente = {}        # nonce (32 hex) -> {"t": float, "token": str|None, "bot": str, "user_id": int|None}
_hits = {}           # ip -> [timestamps]


def _nettoyer():
    limite = time.time() - DUREE_S
    for n in [n for n, v in _attente.items() if v["t"] < limite]:
        _attente.pop(n, None)


def _appel(methode, delai=40, **donnees):
    r = requests.post(f"{API}/bot{TOKEN}/{methode}", json=donnees, timeout=delai)
    corps = r.json()
    if not corps.get("ok"):
        raise RuntimeError(f"{methode} : {corps.get('description', r.status_code)}")
    return corps.get("result")


def _boucle_telegram():
    decalage = None
    while True:
        try:
            for maj in _appel("getUpdates", offset=decalage, timeout=25,
                              allowed_updates=["managed_bot"]) or []:
                decalage = maj["update_id"] + 1
                gere = maj.get("managed_bot")
                if gere:
                    _nouveau_bot(gere)
        except Exception as e:
            print("Telegram :", str(e)[:200], flush=True)     # jamais de clé dans les logs
            time.sleep(5)


def _nouveau_bot(gere):
    bot, createur = gere.get("bot") or {}, gere.get("user") or {}
    nom = (bot.get("username") or "").lower()
    m = re.fullmatch(r"happy_([a-f0-9]{12})_bot", nom)
    if not m:
        return
    try:
        cle = _appel("getManagedBotToken", user_id=bot["id"])
    except Exception as e:
        print("getManagedBotToken a échoué :", str(e)[:200], flush=True)
        return
    with _verrou:
        for nonce, v in _attente.items():
            if nonce.startswith(m.group(1)) and v["token"] is None:
                v.update(token=cle, bot=nom, user_id=createur.get("id"))
                print(f"Bot @{nom} créé, clé prête.", flush=True)
                return


class Gestionnaire(BaseHTTPRequestHandler):
    def _repondre(self, code, corps):
        data = json.dumps(corps).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _trop_de_demandes(self):
        ip = self.headers.get("X-Forwarded-For", self.client_address[0]).split(",")[0].strip()
        maintenant = time.time()
        with _verrou:
            h = [t for t in _hits.get(ip, []) if t > maintenant - 60]
            h.append(maintenant)
            _hits[ip] = h
        return len(h) > LIMITE_PAR_MIN * 20

    def do_POST(self):
        if self.path != "/pair" or self._trop_de_demandes():
            return self._repondre(404, {"ok": False})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            nonce = str(json.loads(self.rfile.read(min(n, 1000))).get("nonce", ""))
        except Exception:
            return self._repondre(400, {"ok": False})
        if not re.fullmatch(r"[a-f0-9]{32}", nonce):
            return self._repondre(400, {"ok": False})
        with _verrou:
            _nettoyer()
            _attente[nonce] = {"t": time.time(), "token": None, "bot": "", "user_id": None}
        self._repondre(201, {"ok": True})

    def do_GET(self):
        m = re.fullmatch(r"/pair/([a-f0-9]{32})", self.path)
        if not m or self._trop_de_demandes():
            return self._repondre(404, {"ok": False})
        with _verrou:
            _nettoyer()
            v = _attente.get(m.group(1))
            if v is None:
                return self._repondre(404, {"status": "expire"})
            if v["token"] is None:
                return self._repondre(404, {"status": "attente"})
            _attente.pop(m.group(1), None)                   # lecture unique
        self._repondre(200, {"token": v["token"], "bot_username": v["bot"], "user_id": v["user_id"]})

    def log_message(self, *a):
        pass                                                 # pas de journal des adresses ni des codes


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("Définis MANAGER_BOT_TOKEN (la clé du bot gestionnaire).")
    threading.Thread(target=_boucle_telegram, daemon=True).start()
    print(f"Relais HAPPY en écoute sur le port {PORT}.", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Gestionnaire).serve_forever()

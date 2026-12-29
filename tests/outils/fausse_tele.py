"""Une FAUSSE télé LG (WebSocket SSAP) et une FAUSSE PS5 (UDP) sur 127.0.0.1, pour les tests : aucun appareil réel."""
import base64
import hashlib
import json
import socket
import struct
import threading


class FausseTele:
    def __init__(self, signature_refusee=False):
        self.cles, self.accord, self.questions, self.demandes = set(), "oui", 0, []
        self.signature_refusee, self.allumee, self.coupures = signature_refusee, True, 0
        self.volume, self.muet, self.app, self.oui = 12, False, "com.webos.app.hdmi1", threading.Event()
        self.s = socket.create_server(("127.0.0.1", 0)); self.port = self.s.getsockname()[1]
        threading.Thread(target=self._servir, daemon=True).start()

    def _servir(self):
        while True:
            c, _ = self.s.accept()
            if not self.allumee:
                c.close(); continue
            threading.Thread(target=self._client, args=(c,), daemon=True).start()

    def _client(self, c):
        f = c.makefile("rb")
        try:
            cle = ""
            while True:
                l = f.readline().decode().strip()
                if not l:
                    break
                if l.lower().startswith("sec-websocket-key:"):
                    cle = l.split(":", 1)[1].strip()
            ok = base64.b64encode(hashlib.sha1((cle + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
            c.sendall(f"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {ok}\r\n\r\n".encode())
            inscrit = False
            while True:
                a, b = f.read(2); n = b & 127
                assert b & 128, "un client doit masquer ses messages"
                n = struct.unpack("!H", f.read(2))[0] if n == 126 else struct.unpack("!Q", f.read(8))[0] if n == 127 else n
                m = f.read(4); d = bytes(x ^ m[i % 4] for i, x in enumerate(f.read(n)))
                if a & 15 != 1:
                    continue
                q = json.loads(d); inscrit = self._repondre(c, q, inscrit)
        except (OSError, TypeError, ValueError):
            pass
        finally:
            c.close()

    def _dire(self, c, o, couper=False):
        d = json.dumps(o).encode()
        def trame(code, x): c.sendall(bytes([code]) + (bytes([len(x)]) if len(x) < 126 else bytes([126]) + struct.pack("!H", len(x))) + x)
        if couper:                                       # un message en deux morceaux, avec un « ping » au milieu : c'est permis par la norme
            trame(1, d[:5]); trame(0x89, b"p"); trame(0x80, d[5:])
        else:
            trame(0x81, d)

    def _repondre(self, c, q, inscrit):
        t, i, p = q["type"], q["id"], q.get("payload") or {}
        if t == "hello":
            self._dire(c, {"type": "hello", "id": i, "payload": {"deviceType": "tv"}}, True); return inscrit
        if t == "register":
            if self.signature_refusee and "signatures" in p["manifest"]:
                self._dire(c, {"type": "error", "id": i, "error": "403 invalid signature"}); return False
            if p.get("client-key") not in self.cles:
                self.questions += 1; self._dire(c, {"type": "response", "id": i, "payload": {"pairingType": "PROMPT", "returnValue": True}})
                self.oui.wait(30); self.oui.clear()
                if self.accord != "oui":
                    self._dire(c, {"type": "error", "id": i, "error": "403 User denied access"}); return False
                self.cles.add("cle-secrete-%d" % self.questions); p["client-key"] = "cle-secrete-%d" % self.questions
            self._dire(c, {"type": "registered", "id": i, "payload": {"client-key": p["client-key"]}}); return True
        uri = q["uri"].replace("ssap://", "")
        if uri == "system/getSystemInfo" and not inscrit:
            self._dire(c, {"type": "response", "id": i, "payload": {"modelName": "TEST"}}); return False
        if not inscrit:
            self._dire(c, {"type": "error", "id": i, "error": "401 insufficient permissions"}); return False
        if self.coupures:
            self.coupures -= 1; raise OSError("coupure")
        lecture = {"com.webos.service.tvpower/power/getPowerState": {"state": "Active"}, "audio/getVolume": {"volumeStatus": {"volume": self.volume, "muteStatus": self.muet}},
                   "com.webos.applicationManager/getForegroundAppInfo": {"appId": self.app},
                   "com.webos.service.connectionmanager/getinfo": {"wiredInfo": {"macAddress": "AA:BB:CC:00:11:22"}, "wifiInfo": {"macAddress": "x"}},
                   "com.webos.applicationManager/listLaunchPoints": {"launchPoints": [{"id": "netflix", "title": "Netflix"}, {"id": "youtube.leanback.v4", "title": "YouTube"}, {"id": "com.disney", "title": "Disney+"}]},
                   "tv/getExternalInputList": {"devices": [{"id": "HDMI_1", "label": "HDMI 1", "appId": "com.webos.app.hdmi1", "connected": True}, {"id": "HDMI_2", "label": "PlayStation 5", "appId": "com.webos.app.hdmi2", "connected": True}, {"id": "HDMI_3", "label": "HDMI 3", "appId": "com.webos.app.hdmi3", "connected": False}]}}.get(uri)
        if lecture is None:
            self.demandes.append((uri, p))
            if uri == "audio/setVolume": self.volume = p["volume"]
            elif uri == "audio/setMute": self.muet = p["mute"]
            elif uri == "tv/switchInput": self.app = "com.webos.app." + p["inputId"].replace("_", "").lower()
            elif uri == "system.launcher/launch": self.app = p["id"]
            elif uri == "media.controls/pause": self._dire(c, {"type": "error", "id": i, "error": "500 Rien à mettre en pause"}); return True
        self._dire(c, {"type": "response", "id": "autre", "payload": {}}); self._dire(c, {"type": "response", "id": i, "payload": {"returnValue": True, **(lecture or {})}})
        if uri == "system/turnOff":
            self.allumee = False; raise OSError("éteinte")
        return True


class FaussePS5:
    def __init__(self):
        self.code, self.jeu, self.muette, self.reveils, self.obeit = 200, "Astro Bot", False, [], True
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); self.s.bind(("127.0.0.1", 0)); self.port = self.s.getsockname()[1]
        threading.Thread(target=self._servir, daemon=True).start()

    def _servir(self):
        while True:
            d, a = self.s.recvfrom(1024)
            if d.startswith(b"WAKEUP"):
                self.reveils.append(d.decode()); self.code = 200 if self.obeit else self.code
            if d.startswith(b"SRCH * HTTP/1.1\n") and b"00030010" in d and not self.muette:
                self.s.sendto((f"HTTP/1.1 {self.code} {'Ok' if self.code == 200 else 'Server Standby'}\nhost-id:001122334455\nhost-type:PS5\nhost-name:PS5 de Flo\nhost-request-port:997\n"
                               + (f"running-app-name:{self.jeu}\nrunning-app-titleid:PPSA00000\n" if self.code == 200 and self.jeu else "") + "device-discovery-protocol-version:00030010\n").encode(), a)


class FausseConsole:
    """La lecture à distance d'une FAUSSE PS5 : le code à associer, la clé, la mise en veille. Le chiffrement est vérifié octet par octet."""

    def __init__(self, ps, code="01234567", compte=1234567890123456789):
        self.ps, self.code, self.compte, self.montre, self.profil, self.recu, self.reveils = ps, code, compte, True, False, [], []
        self.demandes, self.fermee, self.version = [], False, "1.0"
        self.cle, self.secret = b"1d2c3b4a".hex().ljust(32, "0"), bytes(range(0, 256, 17)).hex()
        self.t = socket.create_server(("127.0.0.1", 0)); self.port = self.t.getsockname()[1]
        self.u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); self.u.bind(("127.0.0.1", self.port))
        for f in (self._question, self._servir):
            threading.Thread(target=f, daemon=True).start()

    def _question(self):
        while True:
            d, a = self.u.recvfrom(64)
            if d == b"SRC3" and self.montre:
                self.u.sendto(b"RES3", a)

    def _servir(self):
        while True:
            c, _ = self.t.accept()
            threading.Thread(target=self._client, args=(c,), daemon=True).start()

    def _client(self, c):
        import happy_ps5 as P
        with c:
            recu = b""
            while b"\r\n\r\n" not in recu:
                recu += c.recv(4096)
            tete, _, corps = recu.partition(b"\r\n\r\n")
            champs = {k.lower(): v.strip() for k, _, v in (l.partition(":") for l in tete.decode().split("\r\n")[1:])}
            refus = lambda motif: c.sendall(f"HTTP/1.1 403 Forbidden\r\nRP-Application-Reason: {motif}\r\nContent-Length: 0\r\n\r\n".encode())
            if b"/rgst" in tete:
                while len(corps) < int(champs["content-length"]):
                    corps += c.recv(4096)
                b = corps[401:409] + corps[199:207]; nonce = bytes((((b[i] + 45 - i) % 256) ^ P._ASSO_1[i]) for i in range(16))
                ch = P.Chiffre(P._cles_association(int(self.code), nonce)[0], nonce)
                clair = ch.dechiffrer(corps[480:]).decode("latin-1")
                if "Client-Type: " + P.TYPE_CLIENT not in clair:
                    return refus("80108b09")
                if base64.b64encode(self.compte.to_bytes(8, "little")).decode() not in clair:
                    return refus("80108b02")
                r = ch.chiffrer(f"AP-Ssid: x\r\nPS5-Mac: 001122334455\r\nPS5-RegistKey: {self.cle}\r\nRP-KeyType: 2\r\nRP-Key: {self.secret}\r\n".encode())
                return c.sendall(f"HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Length: {len(r)}\r\n\r\n".encode() + r)
            if b"/init" in tete:
                self.demandes.append(champs["rp-version"])
                if champs["rp-registkey"] != self.cle.rstrip("0") or self.fermee:
                    return refus(self.fermee if isinstance(self.fermee, str) else "80108bff")
                if champs["rp-version"] != self.version:
                    return c.sendall(f"HTTP/1.1 403 Forbidden\r\nRP-Version: {self.version}\r\nRP-Application-Reason: 80108b11\r\nContent-Length: 0\r\n\r\n".encode())
                self.nonce = bytes(range(200, 216))
                return c.sendall(f"HTTP/1.1 200 OK\r\nRP-Nonce: {base64.b64encode(self.nonce).decode()}\r\nContent-Length: 0\r\n\r\n".encode())
            ch = P.Chiffre(*P._cles_session(self.nonce, bytes.fromhex(self.secret)))
            lus = [ch.dechiffrer(base64.b64decode(champs[k])) for k in ("rp-auth", "rp-did", "rp-ostype", "rp-startbitrate", "rp-streamingtype")]
            if lus[0] != bytes.fromhex(self.cle) or lus[2] != b"Win10.0.0\0":
                return refus("80108bff")
            envoyer = lambda genre, t=b"": c.sendall(struct.pack("!IHxx", len(t), genre) + (ch.chiffrer(t) if t else b""))
            c.sendall(f"HTTP/1.1 200 OK\r\nRP-Server-Type: {base64.b64encode(ch.chiffrer(bytes([2, 0, 0, 0]))).decode()}\r\n\r\n".encode() + struct.pack("!IHxx", 0, 0xFE))
            envoyer(0x04) if self.profil else envoyer(0x33, b"\0\x10" + b"session")
            f = c.makefile("rb")
            try:
                while len(m := f.read(8)) == 8:
                    self.recu.append(hex(struct.unpack("!IH", m[:6])[1]))
                    if self.recu[-1] == "0x50":
                        self.ps.code = 620; break         # la vraie raccroche en s'endormant
            except OSError:                              # HAPPY a raccroché
                pass


class FauxSony:
    """Les adresses de Sony que HAPPY lit, sur 127.0.0.1. Rien ne sort du PC."""

    def __init__(self, npsso, compte):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        moi = self; self.npsso, self.suite, self.acces, self.demandes, self.jeu, self.perdu = npsso, 0, "", [], True, False

        class Page(BaseHTTPRequestHandler):
            def log_message(self, *a): pass

            def rendre(self, code, d=None, **tetes):
                self.send_response(code); [self.send_header(k, v) for k, v in tetes.items()]; b = json.dumps(d or {}).encode(); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

            def do_GET(self):
                moi.demandes.append("GET " + self.path.split("?")[0])
                if self.path.startswith("/authorize"):
                    ok = self.headers.get("Cookie") == "npsso=" + moi.npsso
                    return self.rendre(302, Location="com.scee.psxandroid.scecompcall://redirect" + ("?code=v3.abc" if ok else "?error=login_required&error_code=4165"))
                if self.headers.get("Authorization") != "Bearer " + moi.acces:
                    return self.rendre(401)
                if self.path == "/moi":
                    return self.rendre(200, {"accountId": str(compte)})
                if self.path.startswith("/presence"):
                    return self.rendre(200, {"basicPresence": {"availability": "availableToPlay", "gameTitleInfoList": [{"npTitleId": "PPSA01_00", "titleName": "Grand Theft Auto VI", "format": "ps5", "launchPlatform": "PS5", "conceptIconUrl": "https://image.api.playstation.com/gta.png"}] if moi.jeu else []}})
                return self.rendre(200, {"titles": [{"titleId": "PPSA01_00", "name": "Grand Theft Auto VI", "playDuration": "PT12H5M3S", "imageUrl": "https://image.api.playstation.com/gta.png"},
                                                    {"titleId": "CUSA02_00", "name": "Astro Bot", "playDuration": "PT45M", "imageUrl": "https://ailleurs.example/x.png"}]})

            def do_POST(self):
                corps = self.rfile.read(int(self.headers["Content-Length"])).decode(); moi.demandes.append("POST " + self.path)
                if moi.perdu or not ("code=v3.abc" in corps or f"refresh_token=suite{moi.suite}&" in corps):
                    return self.rendre(400, {"error": "invalid_grant"})
                moi.suite += 1; moi.acces = f"acces{moi.suite}"
                self.rendre(200, {"access_token": moi.acces, "expires_in": 3600, "refresh_token": f"suite{moi.suite}"})
        s = ThreadingHTTPServer(("127.0.0.1", 0), Page); self.url = f"http://127.0.0.1:{s.server_address[1]}"; threading.Thread(target=s.serve_forever, daemon=True).start()

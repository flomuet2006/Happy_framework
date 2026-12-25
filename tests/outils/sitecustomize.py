# Chargé automatiquement par Python pendant les tests (PYTHONPATH) : hasard reproductible.
import random
random.seed(1234)

# Sur un vrai PC Windows, un test n'ouvre jamais une appli ni une page : un essai lancé par HAPPY ne doit pas déranger.
import os
if os.name == "nt":
    import webbrowser

    def _rien_ne_s_ouvre(*_a, **_k):
        raise OSError("rien ne s'ouvre pendant les tests")
    os.startfile = _rien_ne_s_ouvre
    webbrowser.open = lambda *_a, **_k: False

# Sur Mac, les faux serveurs s'ouvrent avant HAPPY : même réglage que lui (happy_os), sinon 35 s d'attente chacun.
import sys
if sys.platform == "darwin":
    import http.server
    import socketserver

    def _ouvrir_sans_nom(serveur):
        socketserver.TCPServer.server_bind(serveur)
        serveur.server_name, serveur.server_port = serveur.server_address[:2]
    http.server.HTTPServer.server_bind = _ouvrir_sans_nom

"""Refait la feuille de la tablette hologramme : web/modeles/tablette-feuille.pdf (A4 couché) et tablette-feuille.png (à afficher sur un téléphone).

    python tests/outils/feuille_tablette.py
"""
import functools
import http.server
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from page_test import ouvrir  # noqa: E402

RACINE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


class Pages(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".mjs": "text/javascript", ".js": "text/javascript"}

    def translate_path(self, path):
        return os.path.join(RACINE, "tests", "outils", "feuille_tablette.html") if path == "/" else super().translate_path(path)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Pages, directory=os.path.join(RACINE, "web")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    sortie = os.path.join(RACINE, "web", "modeles", "tablette-feuille")
    with sync_playwright() as pw:
        nav = ouvrir(pw)
        p = nav.new_page(viewport={"width": 1123, "height": 794}, device_scale_factor=2)
        p.goto(f"http://127.0.0.1:{srv.server_port}/")
        p.wait_for_selector("body[data-pret]")
        p.pdf(path=sortie + ".pdf", width="297mm", height="210mm", print_background=True, page_ranges="1")
        p.locator("#f").screenshot(path=sortie + ".png")
        nav.close()
    print("Feuille refaite :", sortie + ".pdf")

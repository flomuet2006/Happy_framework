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

# Une erreur dans la page : sa pile (fichier et ligne) est mise de côté pour le rapport. La suite, elle, n'en garde souvent que le message.
_rapport_page = os.environ.get("JARVIS_ERREURS_PAGE")
if _rapport_page:
    try:
        with open(sys.orig_argv[-1], encoding="utf-8") as _f:
            _page = "playwright" in _f.read()
    except (OSError, ValueError):
        _page = False
    if _page:
        try:
            from playwright.sync_api import Page as _Page
        except ImportError:
            pass
        else:
            _on = _Page.on

            def _noter_la_pile(erreur):
                with open(_rapport_page, "a", encoding="utf-8") as f:
                    f.write((getattr(erreur, "stack", "") or str(erreur))[:1500] + "\n")

            def _on_aussi(self, evenement, f):
                if evenement == "pageerror":
                    _on(self, evenement, _noter_la_pile)
                return _on(self, evenement, f)
            _Page.on = _on_aussi

            # Edge lit à voix haute avec la voix de Windows, même sans fenêtre : pendant les tests, la voix de la page est muette.
            from playwright.sync_api import Browser as _Browser
            MUETTE = """window.speechSynthesis && (speechSynthesis.speak = u => setTimeout(() => { u.dispatchEvent(new Event("start")); setTimeout(() => u.dispatchEvent(new Event("end")), 50); }))"""

            def _muette(f):
                def nouveau(self, *a, **k):
                    x = f(self, *a, **k)
                    x.add_init_script(MUETTE)
                    return x
                return nouveau
            _Browser.new_page, _Browser.new_context = _muette(_Browser.new_page), _muette(_Browser.new_context)

# Second essai d'une suite de page ratée sur un PC lent ou occupé : le temps passe RALENTI fois moins vite, dans la page comme dans la suite. Les gestes
# simulés et les animations sont alors lus aussi souvent que sur un PC rapide. Ce qui est vérifié ne change pas, seule la durée du test augmente.
RALENTI = float(os.environ.get("JARVIS_RALENTI") or 1)
if RALENTI > 1:
    import time
    _dormir = time.sleep
    time.sleep = lambda s: _dormir(s * RALENTI)
    try:
        from playwright.sync_api import Browser, Locator, Page
    except ImportError:
        pass
    else:
        HORLOGE = """(() => { if (window.__ralenti) return; window.__ralenti = true; const K = %s, vrai = performance.now.bind(performance), t0 = vrai(), lent = t => t0 + (t - t0) / K;
          performance.now = () => lent(vrai()); const image = window.requestAnimationFrame.bind(window); window.requestAnimationFrame = f => image(t => f(lent(t)));
          const ligne = Object.getOwnPropertyDescriptor(AnimationTimeline.prototype, "currentTime");       // l'heure de l'image : la même horloge, sinon web/economie.js attend sans fin
          Object.defineProperty(AnimationTimeline.prototype, "currentTime", { ...ligne, get() { const t = ligne.get.call(this); return t === null ? t : lent(t); } });
          for (const nom of ["setTimeout", "setInterval"]) { const f = window[nom].bind(window); window[nom] = (quoi, ms, ...a) => f(quoi, (ms || 0) * K, ...a); } })()""" % RALENTI

        def _avec_horloge(f):
            def nouveau(self, *a, **k):
                x = f(self, *a, **k)
                x.add_init_script(HORLOGE)
                return x
            return nouveau

        def _plus_long(f):
            def nouveau(self, *a, **k):
                if k.get("timeout"):
                    k["timeout"] *= RALENTI
                return f(self, *a, **k)
            return nouveau
        Browser.new_page, Browser.new_context = _avec_horloge(Browser.new_page), _avec_horloge(Browser.new_context)
        Page.set_default_timeout = (lambda f: lambda self, ms: f(self, ms * RALENTI))(Page.set_default_timeout)
        for _classe, _noms in ((Page, ("wait_for_function", "wait_for_selector", "goto", "click")), (Locator, ("wait_for", "click"))):
            for _nom in _noms:
                setattr(_classe, _nom, _plus_long(getattr(_classe, _nom)))
        _attendre_ms = Page.wait_for_timeout
        Page.wait_for_timeout = lambda self, ms: _attendre_ms(self, ms * RALENTI)

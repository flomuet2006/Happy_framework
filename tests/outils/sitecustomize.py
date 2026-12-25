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

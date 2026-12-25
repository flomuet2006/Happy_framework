"""Un trousseau en mémoire, à la place de celui de macOS ou de Linux : une machine de test n'en a pas, et le tien n'est jamais touché.
Sous Windows il ne sert à rien : HAPPY y chiffre avec le compte (DPAPI)."""
import os
import sys
import types


def installer():
    if os.name == "nt":
        return
    cles = {}

    class Trousseau:
        priority = 5
    module = types.ModuleType("keyring")
    module.get_keyring = Trousseau
    module.set_password = lambda service, nom, cle: cles.__setitem__((service, nom), cle)
    module.get_password = lambda service, nom: cles.get((service, nom))
    module.delete_password = lambda service, nom: cles.pop((service, nom))
    sys.modules["keyring"] = module

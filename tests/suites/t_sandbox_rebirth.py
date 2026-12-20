"""Tests unitaires ciblés des protections ajoutées pour Happy REBIRTH 1.2."""
import os
import sys

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, RACINE)
import happy_python_isole as B


def test_sortie_bornee():
    flux = B._SortieBornee(8)
    assert flux.write("12345") == 5
    assert flux.write("67890") == 5
    assert flux.getvalue() == "12345678" + B.SORTIE_TRONQUEE


def test_sortie_sous_limite():
    flux = B._SortieBornee(8)
    flux.write("abc")
    assert flux.getvalue() == "abc"


if __name__ == "__main__":
    test_sortie_bornee()
    test_sortie_sous_limite()
    print("2 tests REBIRTH sandbox réussis")

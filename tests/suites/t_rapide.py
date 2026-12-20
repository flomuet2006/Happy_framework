import os, sys
from types import SimpleNamespace as NS

RACINE = os.environ.get("JARVIS_RACINE") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ["HOME"] = os.path.abspath("home_rapide")
os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, RACINE)

import happy as j
j.CONFIG.update(voix_streaming=False, memoire_auto=False)
j._prononcer = lambda texte: None

print("1) PETITE CONVERSATION")
for q in ["ça va ?", "Ca va ?", "Happy, ça va ?", "comment vas-tu ?", "merci !", "Bonjour", "t'es là ?", "ok", "qui es-tu ?",
          "ça va, tu peux m'expliquer la relativité ?", "merci de m'expliquer ce code", "bonjour, quelle météo demain ?"]:
    r = j.petite_conversation(q)
    print(f"   {q!r:48} -> {r if r else '(IA)'}")

# Une petite conversation doit rester instantanée, sans appel au fournisseur.
APPELS = {"n": 0}
def creer(**kw):
    APPELS["n"] += 1
    return NS(choices=[NS(message=NS(content="Réponse IA.", tool_calls=None), finish_reason="stop")], usage=NS(total_tokens=5))
j.client_ia = NS(chat=NS(completions=NS(create=creer)))
r = j.demander_a_lia("ça va ?")
print("2) conversation via demander_a_lia :", repr(r), "| appels fournisseur :", APPELS["n"])

# Quand aucun fournisseur n'est disponible, l'aide doit pointer vers le réglage actuel.
j.client_ia = None
j.CONFIG["cle_groq"] = ""
j.CONFIG["secours_cle"] = ""
j.CONFIG["fournisseurs"] = {}
r = j.demander_a_lia("Explique pourquoi le ciel est bleu en détail")
print("3) sans fournisseur :", r)
assert "Mes IA" in r

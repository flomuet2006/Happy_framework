import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Flux des IA hors Groq (Gemini, OpenRouter, Mistral…) : les accents doivent arriver intacts même quand le serveur
# n'annonce pas de charset (requests suppose alors du latin-1 : « é » devenait « Ã© »).
import sys, io, json
sys.path.insert(0, RACINE)
import requests
import happy_fournisseurs as F

TEXTE = "Le document présente quatre questions : « tendance générale », prédictions 2024 — ça marche. Ligne coupée en deux 😀"

def reponse_sse(morceaux):
    r = requests.Response()
    r.status_code = 200
    r.headers["Content-Type"] = "text/event-stream"        # sans charset, comme Gemini
    r.encoding = "ISO-8859-1"                                # ce que requests en déduit
    lignes = "".join("data: " + json.dumps({"choices": [{"delta": {"content": m}}]}, ensure_ascii=False) + "\n\n" for m in morceaux)
    r.raw = io.BytesIO((lignes + "data: [DONE]\n\n").encode("utf-8"))
    return r

print("=== 1) le flux garde les accents")
morceaux = [TEXTE[:30], TEXTE[30:70], TEXTE[70:]]
recu = "".join(p.choices[0].delta.content for p in F._Flux(reponse_sse(morceaux)))
print("   identique :", recu == TEXTE)
print("   reçu :", recu)

print("\n=== 2) pas de mojibake")
print("   « Ã » absent :", "Ã" not in recu and "â€" not in recu)
print("FIN")

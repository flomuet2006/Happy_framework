import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Audit n° 2, lot 1 (n° 1 à 5) : les pannes de l'IA. Faux Groq, fausse Gemini : aucun appel extérieur.
import audit2 as A
A.preparer("ia", RACINE)
from audit2 import Groq, Refus, verifie
import faux_trousseau; faux_trousseau.installer()
import happy as j
import happy_code as C, happy_mobile as M, happy_pieces as PI, happy_selection as SE, happy_serveur as S, happy_vision as V
import happy_fournisseurs as F, happy_passerelle as P
dit, minuteurs, ouverts, meteos, notifs = [], [], [], [], []
j.parler = lambda x, *a, **k: dit.append(str(x))
j.lancer_minuteur = lambda minutes=0, libelle="", secondes=0: minuteurs.append(minutes * 60 + secondes) or dit.append("Minuteur lancé.")
j.obtenir_meteo = lambda ville=None, *a, **k: meteos.append(ville) or dit.append("Beau temps.")
j.ouvrir_application = lambda c, *a, **k: ouverts.append(c) or dit.append("J'ouvre " + c) or "ok"
j.ouvrir_dossier = lambda c, *a, **k: "Dossier inconnu"
import webbrowser; webbrowser.open = lambda u, *a, **k: ouverts.append(u) or True
ecrit = []; j._sortie = lambda m, *a, **k: ecrit.append(str(m))
j.controler_modele = lambda *a, **k: None
j.notifier = lambda m, *a, **k: notifs.append(m)
j._local = None
j.time.sleep = lambda s: None
QUOTA = "Rate limit reached for model on tokens per day (TPD): Limit 200000. Please try again in 1h12m3s"
IMAGE = "data:image/jpeg;base64,AAAA"
GEMINI = []


def gemini(repondre):
    """Gemini connectée avec un compte ; `repondre(messages, params)` à la place du service."""
    P.coffre_ecrire("gemini", "cle-gemini")
    j.CONFIG.update(passerelle_connectes={"gemini": True}, passerelle_modeles={"gemini": "gemini-flash-latest"}, passerelle_reconnecter={})
    P._pause.clear(); GEMINI.clear()

    def faux(f, cle, modele, messages, delai=0, **k):
        GEMINI.append((f, messages))
        r = repondre(messages, k)
        return (A.flux(r) if k.get("stream") else A.reponse(r)) if isinstance(r, str) else r
    F.completion_vers = faux


def sans_gemini():
    j.CONFIG["passerelle_connectes"] = {}


def dire(p):
    for l in (dit, minuteurs, ouverts, meteos):
        l.clear()
    j._PARAMS_REFUSES.clear(); j._INDISPONIBLES.clear()
    j.traiter_commande(p)
    return " ".join(dit)


def lever(code, m):
    raise Refus(code, m)


def regarder():
    try:
        return V.regarder_image(IMAGE, "consigne", "que vois-tu ?", 200, "essai")
    except Exception as e:
        return f"EXC {e}"


def demander(modele):
    try:
        return j.creer_completion(modele, [{"role": "user", "content": "x"}])[0].choices[0].message.content
    except Exception as e:
        return f"EXC {e}"


def voit(demande):
    return any(isinstance(m.get("content"), list) for m in demande["messages"])


print("=== n° 1) HAPPY revoit les images")
verifie("le modèle par défaut est celui qui voit chez Groq aujourd'hui", V.modele_vision() == "qwen/qwen3.8-27b", V.modele_vision())
j.CONFIG["modele_vision"] = "qwen/qwen3.6-27b"
verifie("un ancien réglage enregistré est remplacé, et enregistré", V.modele_vision() == "qwen/qwen3.8-27b" and j.CONFIG.get("modele_vision") != "qwen/qwen3.6-27b", j.CONFIG.get("modele_vision"))
VIVANTS = ["openai/gpt-oss-120b", "whisper-large-v3", "qwen/qwen3.9-27b"]
def groq_images(m, d):
    if m not in VIVANTS:
        lever(404, f"The model `{m}` does not exist or you do not have access to it.")
    if voit(d) and "qwen" not in m:
        lever(400, "this model does not support images")
    return "un chat roux" if voit(d) else "ok"
j.client_ia = g = Groq(groq_images, VIVANTS)
r = regarder()
verifie("modèle retiré par Groq : HAPPY prend le suivant qui voit", r == "un chat roux", r)
verifie("   et s'en souvient", V.modele_vision() == "qwen/qwen3.9-27b", V.modele_vision())
g.demandes.clear(); regarder()
verifie("   la fois d'après, un seul appel", [d["model"] for d in g.demandes] == ["qwen/qwen3.9-27b"], [d["model"] for d in g.demandes])
C.encoder_image_base64 = lambda c: IMAGE
j.CONFIG["modele_vision"] = "qwen/qwen3.8-27b"
r = C.discuter_chat("que vois-tu ?", [{"type": "image", "chemin": "x.jpg", "nom": "x.jpg"}]); verifie("photo dans le Chat", "chat roux" in r, r)
j.CONFIG["modele_vision"] = "qwen/qwen3.8-27b"
r = C.repondre_documents("que vois-tu ?", [], [], ["x.jpg"]); verifie("photo envoyée du téléphone", "chat roux" in r, r)
j.CAPTURE_DISPONIBLE = True; V._photographier = lambda *a: None; V.encoder = lambda i: IMAGE; V._devant_happy = lambda: ({}, "")
j.CONFIG["modele_vision"] = "qwen/qwen3.8-27b"
r = V.regarder_ecran("que vois-tu ?"); verifie("« regarde mon écran »", "chat roux" in r, r)
gemini(lambda m, k: "vu par Gemini")
j.client_ia = Groq(lambda m, d: lever(429, QUOTA), VIVANTS)
r = regarder(); verifie("quota Groq vide : Gemini regarde à sa place", r == "vu par Gemini", r)
j.client_ia = None
verifie("sans Groq, Gemini regarde l'écran", "vu par Gemini" in V.regarder_ecran("q"))
r = C.discuter_chat("que vois-tu ?", [{"type": "image", "chemin": "x.jpg", "nom": "x.jpg"}]); verifie("sans Groq, Gemini voit la photo du Chat", "vu par Gemini" in r, r)
sans_gemini()
r = V.regarder_ecran("q"); verifie("aucune IA qui voit : HAPPY dit quoi faire", "Groq ou Gemini" in r, r)

print("=== n° 2) quota vide : les ordres simples marchent")
j.client_ia = g = Groq(lambda m, d: lever(429, QUOTA))
r = dire("mets un minuteur de 5 minutes"); verifie("« mets un minuteur de 5 minutes »", minuteurs == [300] and "Erreur" not in r, r)
verifie("   la demande n'est pas refaite en entier après le refus du flux", len([d for d in g.demandes if not d.get("stream")]) == 0, len(g.demandes))
r = dire("ouvre YouTube"); verifie("« ouvre YouTube »", bool(ouverts) and "Erreur" not in r, r)
r = dire("quel temps fait-il à Lyon ?"); verifie("« quel temps fait-il à Lyon ? »", meteos == ["lyon"] and "Erreur" not in r, (r, meteos))
r = dire("raconte-moi une blague"); verifie("une vraie question donne la vraie attente", "1 h 12" in r and "dans un instant" not in r and len(dit) == 1, dit)
verifie("   et la question n'est posée qu'une fois", len({str(d["messages"][-1]) for d in g.demandes}) >= 1 and dit and dit[0].count("Erreur IA") == 1, dit)
j.client_ia = Groq(lambda m, d: lever(429, "Rate limit reached. Please try again in 45m0s" if "120b" in m else QUOTA))
r = dire("raconte-moi une blague"); verifie("l'attente est celle du premier modèle qui revient", "45 min" in r, r)
for m, attendu in (("try again in 8.2s", "9 s"), ("try again in 3m10s", "4 min"), ("try again in 2h", "2 h"), ("quota", "")):
    v = j.message_erreur_ia(Refus(429, "Rate limit reached, " + m)); verifie(f"   « {m} » -> {attendu or 'pas de durée inventée'}", (f"dans {attendu} " in v) if attendu else "Réessaie plus tard" in v, v)
fait = []
j.OUTILS_DISPONIBLES["ajouter_note"] = lambda **k: fait.append(k) or "Noté."
tour = [0]
def outil_puis_panne(m, d):
    if d.get("stream"):
        raise Refus(400, "stream not available")
    tour[0] += 1
    if tour[0] == 1:
        return A.reponse("", [A.NS(id="1", type="function", function=A.NS(name="ajouter_note", arguments='{"texte": "x"}'))])
    lever(429, QUOTA)
j.client_ia = Groq(outil_puis_panne); r = dire("ouvre YouTube et note x")
verifie("une action déjà faite n'est pas refaite sans IA", len(fait) == 1 and not ouverts, (fait, ouverts, r))

print("=== n° 3) une demande refusée passe à l'IA suivante")
for code, m in ((413, "Request too large for model on tokens per minute (TPM): Limit 8000, Requested 13879"), (400, "Tool choice is none, but model called a tool")):
    gemini(lambda ms, k: "réponse de Gemini")
    j.client_ia = g = Groq(lambda mo, d: lever(code, m)); j._INDISPONIBLES.clear()
    r = demander(j.MODELE_IA)
    verifie(f"« {m[:28]}… »", r == "réponse de Gemini" and len(GEMINI) == 1, r)
    verifie("   les autres modèles de Groq sont essayés aussi", len({d['model'] for d in g.demandes}) > 1, [d["model"] for d in g.demandes])
sans_gemini()
j.client_ia = Groq(lambda mo, d: "petit modèle" if "20b" in mo else lever(413, "Request too large"))
verifie("un autre modèle de Groq peut suffire", demander("openai/gpt-oss-120b") == "petit modèle")

gemini(lambda ms, k: "réponse de Gemini"); j.client_ia = Groq(lambda mo, d: lever(400, "messages: invalid format"))
verifie("une demande que HAPPY a mal construite n'est pas envoyée partout", demander(j.MODELE_IA).startswith("EXC") and not GEMINI)
sans_gemini()

print("=== n° 4) Gemini connectée, pas Groq")
gemini(lambda ms, k: "bonjour de Gemini"); j.client_ia = None
r = C.discuter_chat("raconte-moi une blague"); verifie("le Chat répond", "bonjour de Gemini" in r, r)
r = C.repondre_documents("résume", [], [{"nom": "a.txt", "texte": "salut", "id": "d1"}]); verifie("un document du téléphone est lu", "bonjour de Gemini" in r, r)
S.lancer_serveur()
r = M.Telephone(S.CTRL).discuter({"id": "a1", "nom": "test"}, "raconte-moi une blague"); verifie("le téléphone répond", r.get("ok") and "bonjour de Gemini" in str(r), r)
SE.WINDOWS = True; presse = ["un texte"]
SE._presse_lire = lambda: presse[0]; SE._presse_ecrire = lambda t: presse.__setitem__(0, t) if "__jarvis_" not in t else None; SE._copier = lambda: None
r = SE.traiter_selection("corrige"); verifie("« corrige ma sélection » marche", "bonjour de Gemini" in r, r)
PI._en_arriere_plan = lambda f, travail: {"ok": True}
verifie("les pièces 3D sans image peuvent être nommées", PI.nommer("a.glb", {"infos": [{"n": n, "x": 0, "y": n, "z": 0, "taille": [1, 1, 1], "part": .3} for n in range(3)], "titre": "x"}).get("ok"))
sans_gemini()
r = M.Telephone(S.CTRL).discuter({"id": "a2", "nom": "test"}, "bonjour"); verifie("sans aucune IA, le téléphone dit quoi faire", "Mes IA" in str(r.get("erreur")), r)

print("=== n° 5) les réglages envoyés à l'IA principale sont acceptés")
def strict(m, d):
    """GPT-OSS comme chez Groq : « none » et reasoning_format refusés ; il réfléchit 300 jetons avant de répondre."""
    if "gpt-oss" in m:
        if d.get("reasoning_effort") not in (None, "low", "medium", "high"):
            lever(400, "`reasoning_effort` must be one of `low`, `medium`, or `high`")
        if "reasoning_format" in d:
            lever(400, "reasoning_format is not supported with this model")
        mots = "Voici une réponse de deux cents mots environ " + "bla " * 200 + "fin."
        reste = d.get("max_tokens", 1024) - 300
        return " ".join(mots.split()[:max(0, reste)])
    return "ok"
j.MODELE_IA = "openai/gpt-oss-120b"; j.client_ia = g = Groq(strict)
r = dire("raconte-moi une histoire")
verifie("aucune demande perdue au démarrage", len(g.demandes) == 1 and g.demandes[0]["reasoning_effort"] == "low", [d.get("reasoning_effort") for d in g.demandes])
verifie("la réponse n'est pas coupée", ecrit[-1].rstrip().endswith("fin."), ecrit[-1:])
g.demandes.clear(); C.discuter_chat("explique", [{"type": "document", "nom": "a.txt", "document": {"nom": "a.txt", "texte": "salut"}}])
verifie("le Chat avec un document non plus", len(g.demandes) == 1 and "reasoning_format" not in g.demandes[0], len(g.demandes))
j._creer_avec_options("qwen/qwen3.8-27b", [], {"reasoning_effort": "none"}, "essai", max_tokens=400)
verifie("Qwen garde « none », qu'il accepte, et sa longueur", g.demandes[-1]["reasoning_effort"] == "none" and g.demandes[-1]["max_tokens"] == 400)
A.fin()

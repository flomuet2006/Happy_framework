import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.2 : la voix naturelle de HAPPY et de ses vidéos (Pocket TTS) : installation vérifiée et allégée, ménage, ordre des voix, repli. Sans le vrai modèle.
import hashlib, io, json, os, struct, sys, time, wave
os.environ["HOME"] = os.path.abspath("home_vh_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import numpy as np
import happy as j
import happy_explication as EX
import happy_pocket as PK
import happy_timbre as TB
import happy_video as V

VRAIS = PK._graphes()


def coffre(tableaux):
    """Un petit fichier safetensors, en BF16 comme celui de Kyutai."""
    table, corps = {}, b""
    for nom, x in tableaux.items():
        brut = (x.astype("<f4").view("<u4") >> 16).astype("<u2").tobytes()
        table[nom] = {"dtype": "BF16", "shape": list(x.shape), "data_offsets": [len(corps), len(corps) + len(brut)]}
        corps += brut
    entete = json.dumps(table).encode()
    return struct.pack("<Q", len(entete)) + entete + corps


class Reponse(io.BytesIO):
    headers = {"Content-Length": "10"}


print("=== 1) installation")
print("   graphes livrés :", sorted(os.listdir(VRAIS)), "| voix française :", np.load(os.path.join(VRAIS, "fr.npy")).shape[1:])
print("   recette :", {g: len(l) for g, l in json.load(open(os.path.join(VRAIS, "recette.json"))).items()}, "| langues :", PK.LANGUES, "| empreintes :", {len(e) for _, f in PK.MODELES.values() for e in f.values()})
print("   avant :", V.voix_possibles(j, "fr"), "|", EX.regler("voix", "fr")["homme"], "| en japonais :", EX.regler("voix", "ja")["homme"])
petit = os.path.abspath(os.path.join(os.environ["HOME"], "graphes")); os.makedirs(petit)
for f in ("pas.onnx", "son.onnx"):
    open(os.path.join(petit, f), "wb").write(b"graphe")
json.dump({"pas": [["a", 1, "i8", [3, 2]]], "son": [["b", 0, "f16", [4]]]}, open(os.path.join(petit, "recette.json"), "w"))
np.save(os.path.join(petit, "fr.npy"), np.zeros((5, 4), "<f2"))
PK._graphes = lambda: petit
a = np.array([[1.0, -2.0, 0.5], [0.25, 0.5, -1.0]], np.float32)
communs = {"a": a, "b": np.arange(4.0), "flow_lm.conditioner.embed.weight": np.ones((2, 4)), "flow_lm.input_linear.weight": np.ones((4, 3)), "flow_lm.bos_emb": np.ones(3)}
memoire = {f"transformer.layers.{i}.self_attn/cache": np.full((2, 1, 7, 2, 3), i) for i in range(2)}
SERVEUR = {"model.safetensors": coffre(communs), "tokenizer.json": b"{}", "embeddings/paul.safetensors": coffre(memoire)}
PK.urllib.request.urlopen = lambda r, **k: Reponse(next(v for n, v in SERVEUR.items() if r.full_url.endswith("/" + n)))
def installer(langue):
    PK._telechargement.update(en_cours=True, langue=langue)
    PK._telecharger(langue)
    return PK._telechargement["message"]
base = os.path.join(j.DOSSIER_DONNEES, "voix"); ancien = os.path.join(base, "supertonic"); os.makedirs(ancien); os.makedirs(os.path.join(base, "presentation"))
for f in (ancien + "/voice.bin", ancien + "/tts.json", base + "/presentation/" + "a" * 20 + ".wav", base + "/presentation/a_moi.wav"):
    open(f, "w").write("x")
j.logger.disabled = True
print("   fichier modifié en route :", installer("fr"), "| rien de gardé :", os.listdir(PK._dossier()), "| l'ancienne voix attend :", os.path.isdir(ancien))
PK.MODELES = {l: (n, {f: hashlib.sha256(SERVEUR[f]).hexdigest() for f in e}) for l, (n, e) in PK.MODELES.items()}
print("  ", installer("fr"), "|", sorted(os.listdir(PK._dossier("fr"))), "| l'ancienne voix est effacée :", not os.path.exists(ancien), "| présentation :", os.listdir(base + "/presentation"))
brut = open(os.path.join(PK._dossier("fr"), "pas.bin"), "rb").read()
relu = np.frombuffer(brut[:6], "<i1").reshape(3, 2) * np.frombuffer(brut[64:72], "<f4")
print("   poids allégés, relus à 1 % près :", float(np.abs(relu - a.T).max()) < 0.01, "| anglais :", installer("en"), np.load(PK._empreinte("en")).shape)
print("   après :", V.voix_possibles(j, "fr"), "| en japonais :", PK.parle("ja"), PK.telecharger("ja")["ok"])
os.makedirs(ancien); open(ancien + "/a_moi.txt", "w").write("x"); PK._menage(); print("   un fichier à toi dans l'ancien dossier reste :", os.listdir(ancien))

print("\n=== 2) choix de la voix et repli")
DITS = []
VRAI_DIRE = PK._dire
PK._charger = lambda langue="": {"langue": langue}
son = lambda t: np.full(int((0.35 + 0.062 * len(t)) * 24000), 0.05, np.float32)
PK._dire = lambda m, t, graine=7: (DITS.append((m["langue"], t)), son(t))[1]
PIPER_VRAI = j._synthese_piper_vers
j._synthese_piper_vers = lambda t, c, **k: (DITS.append(("piper", t)), True)[1]
for choix in ("auto", "homme", "piper", "muette"):
    V.CTX.update(langue="fr", voix=choix); DITS.clear()
    print(f"   {choix:12}", V.synthese(j, "Bonjour – voici « OSI »", "a.wav"), DITS)
with wave.open("a.wav") as w:
    a = np.frombuffer(w.readframes(-1), "<i2")
    print("   fichier :", w.getframerate(), "Hz, un son faible remonté à", round(float(a.max()) / 32767, 3))
print("   un ancien choix de vidéo :", V.options({"voix": "homme_grave"})["voix"])
graines = []
def capricieuse(m, t, graine=7):
    graines.append(graine)
    return {7: None, 11: son(t * 4)}.get(graine, son(t))
PK._dire = capricieuse; print("   ne s'arrête pas, puis trop longue, puis juste :", len(PK._lire({}, "Je cherche pourquoi.", "fr")) == len(son("Je cherche pourquoi.")), graines)
def panne(*a):
    raise RuntimeError("panne")
PK._dire = panne; DITS.clear(); V.CTX.update(voix="homme")
print("   modèle en panne :", V.synthese(j, "Bonjour.", "a.wav"), DITS)
long = "Une phrase courte. " + "un très long passage, " * 40 + "fin."
print("   texte long coupé en", len(PK._morceaux(long)), "morceaux de", max(map(len, PK._morceaux(long))), "caractères au plus, rien de perdu :", " ".join(PK._morceaux(long)).split() == long.split())
taux = PK.TAUX
x = np.arange(int(1.5 * taux)) / taux
plat = np.concatenate([np.zeros(4000), sum(np.sin(2 * np.pi * 104 * h * x) / h for h in range(1, 12)) * 0.2, np.zeros(4000)]).astype(np.float32)
hauteur = lambda s: int(np.argmax(np.abs(np.fft.rfft(s[8000:8000 + taux], taux)))) * taux // taux
print("   la vitesse change la durée, pas la hauteur :", [(v, round(len(PK._etirer(plat, v)) / len(plat), 1), abs(hauteur(PK._etirer(plat, v)) - 104) <= 3) for v in (0.7, 1.0, 1.5)])
energie = lambda s: float(np.sqrt((s ** 2).sum()))
effets = {c: TB.traiter(plat, taux, c) for c in TB.CHOIX}
print("   la présence de la voix :", list(effets), "| aucun : le son d'origine :", effets["aucun"] is plat, "| même volume :", all(abs(energie(s) / energie(plat) - 1) < 0.01 for s in effets.values()), "| même durée :", {len(s) for s in effets.values()} == {len(plat)})
print("\n=== 3) écouter un extrait")
PK._dire = lambda m, t, graine=7: son(t)
r = EX.regler("ecouter", {"langue": "fr", "voix": "homme"})
print("  ", r["ok"], r["son"][:30], "| réglages de la vidéo gardés :", V.CTX["voix"])
print("  ", EX.regler("ecouter", {"langue": "fr", "voix": "muette"}))

print("\n=== 4) c'est aussi la voix de HAPPY")
j._synthese_piper_vers = PIPER_VRAI
print("   choisie d'office :", j.CONFIG["voix_moteur"], j.CONFIG["voix_effet"], "| active :", PK.actif(), "| au téléphone :", j.voix_piper_disponible())
j.CONFIG["voix_moteur"] = "piper"; print("   Piper choisi à la place :", PK.actif()); j.CONFIG["voix_moteur"] = "homme"
for t in ("Il est 14h30, il reste 45,5 Go.", "87 mails, 1563 lignes, 80 000 pages, le 1er", "HAPPY range tes applis ; ton PC va bien (vraiment)", "Un document perdu ? Où est-il ? Tu veux que je cherche ?"):
    print("  ", PK._preparer(t))
print("   en anglais :", PK._preparer("87 files at 10.5", "en"), PK._preparer("A lost document? Where is it?", "en"))
print("   une question se dit d'un trait :", PK._morceaux(PK._preparer("Un document perdu ? Je cherche dedans.")))
CALCULS, JOUES = [], []
PK._dire = lambda m, t, graine=7: (CALCULS.append(t), son(t))[1]
j.LECTURE_AUDIO_DISPONIBLE = True
def jouer(chemin):
    JOUES.append(j._TEXTE_WAV[chemin])
    if len(JOUES) == STOP[0]:
        j.arreter_parole()
    return True
j._jouer_fichier_audio = jouer
STOP = [0]
longue = "Tu as trois mails importants ce matin, dont un du lycée sur le conseil de classe, et un autre du transporteur. Le colis arrive demain matin. Veux-tu que je réponde ?"
print("   dit :", j._parler_piper(longue)); [print("     -", x) for x in JOUES]
print("   rien de perdu :", " ".join(JOUES).split() == longue.split())
JOUES.clear(); STOP[0] = 1; j._parler_piper(longue); print("   « stop » après la première :", len(JOUES), "morceau dit")
JOUES.clear(); STOP[0] = 0; lecteur = j.LecteurPhrases(); lecteur.ajouter("C'est fait, Flo."); lecteur.ajouter("Autre chose ?"); lecteur.terminer(); print("   réponse en flux :", JOUES)
CALCULS.clear(); j._parler_piper("C'est fait, Flo."); print("   réponse courte déjà dite, recalculée :", bool(CALCULS))

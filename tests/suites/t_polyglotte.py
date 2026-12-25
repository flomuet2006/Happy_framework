import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Les commandes vocales en anglais, espagnol, allemand et japonais : chacune devient la commande française que les réflexes connaissent,
# le doute part à l'IA, et la reconnaissance vocale écoute la langue affichée.
import os, sys
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_polyglotte"); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
import happy as j
import happy_polyglotte as C, happy_langue as L, happy_ecoute as E, happy_voix as V

PHRASES = {
    "en": ["What time is it?",
           "Happy, remind me to call Mum at 6pm",
           "remind me tomorrow at 8:30 am to take my bag",
           "set a timer for ten minutes",
           "start a 5 minute timer",
           "turn the volume up",
           "set the volume to 30",
           "open Spotify",
           "night mode",
           "what's the weather like in Rome tomorrow?",
           "what do I have tomorrow",
           "shut down the PC in half an hour",
           "yes",
           "please show the hologram",
           "tell me about Rome",
           "open the project Site du lycée",
           "search the web for cheap flights",
           "remind me to breathe",
           "close the window blinds in the living room and then sing",
           "pause",
           "in an hour remind me to eat",
           "speak french",
           "add milk to my to-do list",
           "what have you done today",
           "close it",
           "don't open Spotify"],
    "es": ["¿Qué hora es?",
           "Recuérdame llamar a mamá a las 6 de la tarde",
           "pon un temporizador de diez minutos",
           "sube el volumen",
           "pon el volumen al 30",
           "abre Spotify",
           "modo noche",
           "¿Qué tiempo hará en Roma mañana?",
           "qué tengo mañana",
           "apaga el ordenador en 30 minutos",
           "sí",
           "muestra el holograma",
           "háblame de Roma",
           "recuérdame mañana a las 8 y media coger la mochila",
           "busca vuelos baratos en internet",
           "recuérdame sacar la basura dentro de una hora",
           "cambia a francés",
           "añade leche a mi lista de tareas",
           "cierra Spotify"],
    "de": ["Wie spät ist es?",
           "Erinnere mich um 18 Uhr daran, Mama anzurufen",
           "stell einen Timer auf zehn Minuten",
           "mach lauter",
           "Stelle die Lautstärke auf 30 Prozent",
           "öffne Spotify",
           "Nachtmodus",
           "Wie wird das Wetter morgen in Rom?",
           "was habe ich morgen vor",
           "fahre den PC in 30 Minuten herunter",
           "ja",
           "zeige das Hologramm",
           "Erzähl mir von Rom",
           "Erinnere mich morgen um halb acht an den Zahnarzt",
           "schließe Spotify",
           "Konzentrationsmodus",
           "sprich Französisch",
           "füge Milch zu meiner Aufgabenliste hinzu",
           "suche im Internet nach billigen Flügen"],
    "ja": ["今何時ですか？",
           "ハッピー、午後6時にお母さんに電話するのをリマインドして",
           "10分のタイマーをセットして",
           "十分のタイマー",
           "音量を上げて",
           "音量を30にして",
           "Spotifyを開いて",
           "夜モードにして",
           "明日のローマの天気は？",
           "明日の予定は？",
           "30分後にパソコンをシャットダウンして",
           "はい",
           "ホログラムを表示して",
           "ローマについて教えて",
           "スクリーンショットを撮って",
           "集中モード",
           "フランス語にして",
           "牛乳をタスクに追加して",
           "次の曲",
           "Spotifyを閉じて",
           "明日の朝8時に起きるのをリマインドして"],
}
for langue, phrases in PHRASES.items():
    print(f"=== {langue}")
    for p in phrases:
        print(f"  {p} -> {C.en_francais(p, langue)}")
print("=== le français n'est jamais touché :", C.en_francais("ouvre Spotify", "fr"), "| vide :", C.en_francais("", "en"), "| trop long :", C.en_francais("open " + "a" * 300, "en"))

print("=== une phrase de bout en bout, dans chaque langue")
DIT = []; j.parler = lambda t, *a, **k: DIT.append(str(t)); IA = []
j.demander_a_lia = lambda t, *a, **k: IA.append(t) or ""
j.donner_heure = lambda *a, **k: DIT.append("(l'heure)")
L.disponibles = lambda: list(L.NOMS)
for langue, p in (("fr", "quelle heure est-il ?"), ("en", "What time is it?"), ("es", "¿Qué hora es?"), ("de", "Wie spät ist es?"), ("ja", "今何時ですか？")):
    j.CONFIG["langue"] = langue; DIT.clear()
    j.traiter_commande(p, vocal=True); print(f"  {langue} {p} ->", DIT, "| écoute en", L.code_google(), j._langue_ecoute(), "| amorce de Whisper :", E.amorce(j._langue_ecoute())[:24])
DIT.clear(); j.traiter_commande("ローマについて教えて"); print("  le reste part à l'IA dans sa langue :", IA[-1:], DIT[:1])
for langue, p in (("en", "stop"), ("es", "cállate"), ("de", "sei still"), ("ja", "止めて"), ("de", "erzähl weiter")):
    j.CONFIG["langue"] = langue; print(f"  « {p} » coupe la parole :", j._est_interruption(p), end=" ;")
print("\n  réveil en japonais :", j.trouver_mot_reveil("ハッピー、今何時？"))

print("=== la voix de Windows quand il n'y en a pas d'autre")
j.TTS_DISPONIBLE = True
VOIX = [NS(id="HKEY\\TTS_MS_FR-FR_HORTENSE", name="Microsoft Hortense - French", languages=[]), NS(id="HKEY\\TTS_MS_JA-JP_HARUKA", name="Microsoft Haruka - Japanese", languages=[])]
j._initialiser_moteur_voix = lambda: NS(getProperty=lambda n: VOIX)
print("  ", {l: j._voix_systeme(l)[-12:] for l in ("ja", "de", "es")})
os._exit(0)

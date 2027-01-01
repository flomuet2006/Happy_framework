"""
H.A.P.P.Y. -- LES COMMANDES VOCALES DANS LES CINQ LANGUES
=========================================================
Les réflexes de HAPPY (heure, minuteur, volume, modes, hologramme...) comprennent le français. Quand HAPPY parle une autre
langue, ce module reconnaît la phrase dite et rend sa commande française ; le reste du code ne change pas :

    en_francais("remind me to call mum at 6pm", "en")   -> "rappelle-moi de call mum à 18h"
    en_francais("stell einen timer auf 10 minuten", "de") -> "mets un minuteur de 10 minutes"
    en_francais("tell me about Rome", "en")             -> None : la phrase part telle quelle à l'IA, qui parle toutes les langues

Une phrase entière doit correspondre : un doute part à l'IA, jamais à une action. Rien ne sort du PC.
"""
import re
import unicodedata

CODES_GOOGLE = {"fr": "fr-FR", "en": "en-GB", "es": "es-ES", "de": "de-DE", "ja": "ja-JP"}
_NOMS = {"français": ("french", "frances", "franzosisch", "フランス語"), "anglais": ("english", "ingles", "englisch", "英語"),
         "espagnol": ("spanish", "espanol", "spanisch", "スペイン語"), "allemand": ("german", "aleman", "deutsch", "ドイツ語"),
         "japonais": ("japanese", "japones", "japanisch", "日本語")}
_MODES = ("perso", "travail", "concentration", "silence", "nuit")

# ------------------------------------------------------------------ les mots de chaque langue
_LANGUES = {
    "en": {
        "poli": r"(?:(?:please|hey|okay|ok|can you|could you|would you|will you|i want you to|i'd like you to) )*",
        "poli_fin": r"(?: please| for me| now)*",
        "nombres": "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty",
        "dizaines": {"thirty": 30, "forty": 40, "forty-five": 45, "fifty": 50, "sixty": 60, "ninety": 90},
        "unites": (("secondes", r"seconds?|secs?"), ("minutes", r"minutes?|mins?"), ("heures", r"hours?"), ("jours", r"days?")),
        "un": r"an?", "demi": r"in half (?:an|1) hour|half (?:an|1) hour from now", "dans": r"in (?P<n>\d+) (?P<u>{u})|(?P<n2>\d+) (?P<u2>{u}) from now",
        "heure": r"at (?P<h>\d{1,2})(?:[:.](?P<m>\d{2}))? ?(?P<ap>a\.?m\.?|p\.?m\.?|o'clock)?", "midi": r"at noon", "minuit": r"at midnight",
        "jours": {"demain": r"tomorrow", "ce soir": r"tonight|this evening", "demain matin": r"tomorrow morning", "aujourd'hui": r"today",
                  "lundi": r"on monday", "mardi": r"on tuesday", "mercredi": r"on wednesday", "jeudi": r"on thursday", "vendredi": r"on friday", "samedi": r"on saturday", "dimanche": r"on sunday"},
        "modes": (r"personal|home", r"work", r"focus|concentration", r"silent|silence|quiet", r"night"),
        "commandes": {
            "mets le thème sombre": r"(?:(?:switch|change|turn)(?: it)?(?: to| on)?|use|activate|enable)?(?: the)? ?dark (?:mode|theme)(?: on)?", "mets le thème clair": r"(?:(?:switch|change|turn)(?: it)?(?: to| on)?|use|activate|enable)?(?: the)? ?light (?:mode|theme)(?: on)?", "thème suivant": r"(?:change|switch)(?: the)? theme|next theme", "mets le thème {x}": r"(?:switch to|change to|use|set|put on)(?: the)? (?P<x>.+?) theme|(?:set|change|switch)(?: the)? theme to (?P<x2>.+)", "regarde-moi": r"look at me|(?:can|do) you see me|see me", "qu'est-ce que je tiens dans la main": r"what am i holding(?: in my hand)?|what(?:'s| is) (?:this )?in my hand",
            "oui": r"yes|yeah|yep|yes do it|go ahead|confirm|of course", "non": r"no|nope|no thanks|cancel|never mind|don't",
            "filme mon écran": r"(?:film|record|capture)(?: (?:my|the) screen| this| that)|start (?:screen )?recording", "montre la vidéo": r"show (?:me )?the video", "arrête de filmer": r"stop (?:filming|recording|the (?:video|recording))", "qu'est-ce que j'ai raté": r"what did i miss|what have i missed|what happened while i was (?:away|gone|out)", "envoie-le": r"send it|send (?:the|this) (?:e-?mail|message)", "ne l'envoie pas": r"don't send (?:it|the e-?mail)",
            "stop": r"stop|be quiet|shut up|stop talking", "au revoir": r"goodbye|good bye|bye|bye bye|quit|exit",
            "quelle heure est-il": r"what(?:'s| is) the time|what time is it|tell me the time",
            "quel jour sommes-nous": r"what(?:'s| is) (?:the date|today's date|the date today)|what day is it(?: today)?",
            "météo": r"(?:what(?:'s| is|'ll| will) the weather(?: be)?(?: like)?|how(?:'s| is) the weather|weather(?: forecast)?|will it rain)(?: (?:in|for|at) (?P<x>.+?))?",
            "agenda": r"what(?:'s| is| do i have) (?:planned|on my (?:calendar|agenda|schedule)|scheduled|on)|what do i have|show (?:me )?my (?:calendar|agenda|schedule)",
            "rappel": r"remind me(?: to| about| that)? (?P<x>.+)", "minuteur": r"(?:set|start|put on)? ?(?:an? )?timer(?: for| of)?|set an? (?P<n>\d+)[- ](?P<u>{u}) timer",
            "monte le son": r"(?:turn|put) (?:it|the (?:volume|sound)) up|turn up the (?:volume|sound)|(?:increase|raise) the volume|louder|volume up",
            "baisse le son": r"(?:turn|put) (?:it|the (?:volume|sound)) down|turn down the (?:volume|sound)|(?:decrease|lower) the volume|quieter|volume down",
            "coupe le son": r"mute(?: the)?(?: sound| volume| pc| computer)?", "mets le volume à {n} %": r"set (?:the )?volume (?:to|at) (?P<n>\d+)(?: ?%| percent)?|volume (?:to |at )?(?P<n2>\d+)(?: ?%| percent)?",
            "mets la musique en pause": r"pause(?: the)?(?: music| song| video)?", "reprends la musique": r"(?:resume|play)(?: the)? music", "musique suivante": r"next (?:song|track)|skip(?: this)?(?: song| track)?", "musique précédente": r"previous (?:song|track)",
            "affiche les carrés": r"(?:show|display)(?: me)?(?: the)?(?: two)? squares", "montre la tablette": r"(?:show|open|display)(?: me)? (?:the )?(?:hologram )?tablet", "affiche l'hologramme": r"(?:show|open|display)(?: me)? (?:the )?hologram", "ferme l'hologramme": r"(?:hide|close)(?: the)? hologram",
            "affiche le HUD": r"(?:show|open|display)(?: me)? (?:the )?hud", "cache le HUD": r"(?:hide|close)(?: the)? hud",
            "verrouille le PC": r"lock (?:the |my )?(?:pc|computer|screen|session)", "éteins le PC": r"(?:shut ?down|turn off|switch off)(?: the| my)? (?:pc|computer)", "redémarre le PC": r"(?:restart|reboot)(?: the| my)? (?:pc|computer)",
            "prends une capture d'écran": r"take a screenshot|screenshot", "montre le journal des actions": r"(?:show|open)(?: me)? (?:the )?(?:action|activity) (?:log|journal)|what (?:have|did) you (?:done|do) today",
            "fais mon briefing": r"(?:give me )?my briefing|brief me|(?:give me )?(?:the )?daily briefing", "quelles sont mes tâches": r"what are my (?:tasks|to-?dos)|show (?:me )?my (?:tasks|to-?do list)",
            "ajoute {x} à ma liste de tâches": r"add (?P<x>.+?) to my (?:tasks|to-?do list|task list|list)", "crée un projet appelé {x}": r"create (?:a )?(?:new )?project (?:called|named) (?P<x>.+)", "ouvre le projet {x}": r"open (?:the )?project (?P<x>.+)",
            "cherche {x} sur internet": r"(?:search|google)(?: the web| the internet| online)? for (?P<x>.+?)(?: online| on the (?:web|internet))?|look up (?P<x2>.+?)(?: online| on the (?:web|internet))?",
            "mets l'interface en {l}": r"(?:switch|change|go back|speak)(?: the)?(?: language)?(?: to| in)? (?P<l>french|english|spanish|german|japanese)",
            "mode": r"(?:switch (?:to|on)|turn on|activate|enable|start|go (?:in)?to)?(?: the)? ?(?P<mode>{modes}) mode(?: on)?", "ferme {x}": r"close (?P<x>.+)", "ouvre {x}": r"(?:open|launch)(?: up)? (?P<x>.+)"}},
    "es": {
        "poli": r"(?:(?:por favor|oye|vale|puedes|podrias|quiero que|me puedes) )*", "poli_fin": r"(?: por favor| ahora| ya)*",
        "nombres": "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve veinte",
        "dizaines": {"veinticinco": 25, "treinta": 30, "cuarenta y cinco": 45, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "noventa": 90},
        "unites": (("secondes", r"segundos?"), ("minutes", r"minutos?"), ("heures", r"horas?"), ("jours", r"dias?")),
        "un": r"una?", "demi": r"(?:en|dentro de) media hora", "dans": r"(?:en|dentro de) (?P<n>\d+) (?P<u>{u})",
        "heure": r"a las? (?P<h>\d{1,2})(?:[:.](?P<m>\d{2})| y (?P<m2>media|cuarto|\d{1,2}))?(?: de la (?P<ap>manana|tarde|noche)| ?(?P<ap2>am|pm))?", "midi": r"al mediodia", "minuit": r"a medianoche",
        "jours": {"demain matin": r"manana por la manana", "demain": r"manana", "ce soir": r"esta (?:noche|tarde)", "aujourd'hui": r"hoy",
                  "lundi": r"el lunes", "mardi": r"el martes", "mercredi": r"el miercoles", "jeudi": r"el jueves", "vendredi": r"el viernes", "samedi": r"el sabado", "dimanche": r"el domingo"},
        "modes": (r"personal", r"trabajo", r"concentracion", r"silencio|silencioso", r"noche|nocturno"),
        "commandes": {
            "mets le thème sombre": r"(?:pon|activa|usa|cambia al?)?(?: el)? ?(?:modo|tema) oscuro", "mets le thème clair": r"(?:pon|activa|usa|cambia al?)?(?: el)? ?(?:modo|tema) claro", "thème suivant": r"cambia(?: el| de)? tema|(?:el )?(?:siguiente tema|tema siguiente)", "mets le thème {x}": r"(?:pon|usa|cambia al?|activa)(?: el)? tema (?P<x>.+)", "regarde-moi": r"mirame|me ves", "qu'est-ce que je tiens dans la main": r"que tengo en la mano|que estoy sujetando",
            "oui": r"si|claro|de acuerdo|adelante|confirmo|hazlo", "non": r"no|no gracias|cancela(?:lo)?|dejalo",
            "filme mon écran": r"(?:graba|filma)(?: (?:mi|la) pantalla| esto)|empieza a (?:grabar|filmar)", "montre la vidéo": r"muestra(?:me)? el video|ensena(?:me)? el video", "arrête de filmer": r"(?:deja|para) de (?:grabar|filmar)|para la grabacion", "qu'est-ce que j'ai raté": r"que me (?:he perdido|perdi)|que ha pasado (?:mientras no estaba|en mi ausencia)", "envoie-le": r"envial[oa]|envia el (?:correo|mensaje)", "ne l'envoie pas": r"no l[oa] envies|no envies (?:el|este) correo",
            "stop": r"para|callate|silencio|basta|detente", "au revoir": r"adios|hasta luego",
            "quelle heure est-il": r"que hora es|dime la hora", "quel jour sommes-nous": r"que (?:dia|fecha) es(?: hoy)?|a que (?:dia )?estamos",
            "météo": r"(?:que tiempo (?:hace|hara|va a hacer)|como esta el tiempo|el tiempo|va a llover)(?: en (?P<x>.+?))?",
            "agenda": r"que tengo(?: previsto| planeado| en (?:la|mi) agenda)?|que hay(?: previsto)?|ensename mi agenda|muestrame mi agenda|mi agenda",
            "rappel": r"recuerdame(?: que)? (?P<x>.+)", "minuteur": r"(?:pon|ponme|inicia|crea)? ?(?:un )?temporizador(?: de| para)?",
            "monte le son": r"sube(?:le)?(?: el)?(?: volumen| sonido)?|mas alto", "baisse le son": r"baja(?:le)?(?: el)?(?: volumen| sonido)?|mas bajo",
            "coupe le son": r"(?:silencia|quita|apaga)(?: el)? (?:sonido|volumen|pc|ordenador)", "mets le volume à {n} %": r"(?:pon |sube |baja )?(?:el )?volumen (?:al|a) (?P<n>\d+)(?: ?%| por ciento)?",
            "mets la musique en pause": r"(?:pausa|para|deten)(?: la)? (?:musica|cancion)|pausa", "reprends la musique": r"(?:reanuda|sigue con|pon)(?: la)? musica", "musique suivante": r"(?:siguiente|proxima) cancion|pasa (?:la|de) cancion", "musique précédente": r"cancion anterior",
            "affiche les carrés": r"(?:muestra(?:me)?|ensename)(?: los)?(?: dos)? cuadrados", "montre la tablette": r"(?:muestra(?:me)?|abre|ensename)(?: la)? tableta", "affiche l'hologramme": r"(?:muestra(?:me)?|abre|ensename)(?: el)? holograma", "ferme l'hologramme": r"(?:oculta|cierra)(?: el)? holograma",
            "affiche le HUD": r"(?:muestra(?:me)?|abre|ensename)(?: el)? hud", "cache le HUD": r"(?:oculta|cierra)(?: el)? hud",
            "verrouille le PC": r"bloquea(?: el| la| mi)? (?:pc|ordenador|pantalla|sesion)", "éteins le PC": r"apaga(?: el| mi)? (?:pc|ordenador)", "redémarre le PC": r"reinicia(?: el| mi)? (?:pc|ordenador)",
            "prends une capture d'écran": r"(?:haz|toma|saca)(?: una)? captura(?: de pantalla)?", "montre le journal des actions": r"(?:muestra(?:me)?|abre|ensename)(?: el)? (?:registro|diario)(?: de (?:acciones|actividad))?|que has hecho hoy",
            "fais mon briefing": r"(?:dame |hazme )?(?:mi|el) (?:informe|resumen)(?: del dia| diario)?", "quelles sont mes tâches": r"cuales son mis tareas|(?:muestrame |ensename )?mis tareas",
            "ajoute {x} à ma liste de tâches": r"(?:anade|agrega|apunta) (?P<x>.+?) (?:a|en) mi(?:s)? (?:tareas|lista(?: de tareas)?)", "crée un projet appelé {x}": r"crea (?:un )?(?:nuevo )?proyecto (?:llamado|que se llame) (?P<x>.+)", "ouvre le projet {x}": r"abre (?:el )?proyecto (?P<x>.+)",
            "cherche {x} sur internet": r"busca (?P<x>.+?)(?: en (?:internet|google|la web))",
            "mets l'interface en {l}": r"(?:cambia|pasa|habla|vuelve)(?: el idioma)?(?: a| al| en)? (?P<l>frances|ingles|espanol|aleman|japones)",
            "mode": r"(?:activa|pon|pasa a|cambia a|inicia)?(?: el| al)? ?modo (?P<mode>{modes})", "ferme {x}": r"cierra (?P<x>.+)", "ouvre {x}": r"(?:abre|lanza|inicia) (?P<x>.+)"}},
    "de": {
        "poli": r"(?:(?:bitte|hey|okay|ok|kannst du|konntest du|konnen sie|ich mochte dass du) )*", "poli_fin": r"(?: bitte| mal| jetzt)*",
        "nombres": "null eins zwei drei vier funf sechs sieben acht neun zehn elf zwolf dreizehn vierzehn funfzehn sechzehn siebzehn achtzehn neunzehn zwanzig",
        "dizaines": {"dreisig": 30, "funfundvierzig": 45, "vierzig": 40, "funfzig": 50, "sechzig": 60, "neunzig": 90},
        "unites": (("secondes", r"sekunden?"), ("minutes", r"minuten?"), ("heures", r"stunden?"), ("jours", r"tage?n?")),
        "un": r"einer?|einen", "demi": r"in einer halben stunde", "dans": r"in (?P<n>\d+) (?P<u>{u})",
        "heure": r"um (?:(?P<demi>halb) )?(?P<h>\d{1,2})(?:[:.](?P<m>\d{2}))?(?: uhr(?: (?P<m2>\d{1,2}))?)?(?: (?P<ap>morgens|nachmittags|abends))?", "midi": r"mittags|um mittag", "minuit": r"um mitternacht",
        "jours": {"demain matin": r"morgen fruh", "demain": r"morgen", "ce soir": r"heute abend", "aujourd'hui": r"heute",
                  "lundi": r"am montag", "mardi": r"am dienstag", "mercredi": r"am mittwoch", "jeudi": r"am donnerstag", "vendredi": r"am freitag", "samedi": r"am samstag", "dimanche": r"am sonntag"},
        "modes": (r"personlich(?:en|er)?|privat(?:en|er)?", r"arbeits?", r"konzentrations?|fokus", r"ruhe|stille?n?|lautlos(?:en|er)?", r"nacht"),
        "commandes": {
            "mets le thème sombre": r"(?:(?:aktiviere|wechsle zum|nimm)(?: den| das)? )?(?:dunkelmodus|dunkles design|dunkles theme|dark mode)", "mets le thème clair": r"(?:(?:aktiviere|wechsle zum|nimm)(?: den| das)? )?(?:hellmodus|helles design|helles theme)", "thème suivant": r"(?:wechsle|andere)(?: das)? (?:design|theme)|nachstes (?:design|theme)", "mets le thème {x}": r"(?:nimm|aktiviere|wechsle zum)(?: das)? (?:design|theme) (?P<x>.+)|(?:design|theme) (?P<x2>.+)", "regarde-moi": r"sieh mich an|schau mich an|(?:kannst du mich sehen|siehst du mich)", "qu'est-ce que je tiens dans la main": r"was halte ich in der hand|was habe ich in der hand",
            "filme mon écran": r"(?:film|filme|nimm) (?:meinen|den) bildschirm(?: auf)?|nimm das auf|film das|starte die aufnahme", "montre la vidéo": r"zeig(?: mir)? das video", "arrête de filmer": r"hor auf zu filmen|stopp?e? die (?:aufnahme|filmaufnahme)|aufnahme (?:stoppen|beenden)", "qu'est-ce que j'ai raté": r"was habe ich verpasst|was hab ich verpasst|was ist passiert,? (?:wahrend|als) ich weg war", "envoie-le": r"sende (?:sie|es|die mail)|schick (?:sie|es|die mail)(?: ab)?", "ne l'envoie pas": r"(?:sende|schick) (?:sie|es|die mail) nicht(?: ab)?",
            "oui": r"ja|ja gerne|klar|mach das|mach es|bestatigen", "non": r"nein|nein danke|abbrechen|lass es", "stop": r"stopp?|sei still|sei ruhig|ruhe|hor auf", "au revoir": r"auf wiedersehen|tschuss",
            "quelle heure est-il": r"wie spat ist es|wie viel uhr ist es|wieviel uhr ist es|sag mir die uhrzeit", "quel jour sommes-nous": r"(?:welcher|was fur ein) tag ist(?: heute)?|welches datum (?:ist|haben wir)(?: heute)?|den wievielten haben wir(?: heute)?",
            "météo": r"(?:wie (?:ist|wird) das wetter|das wetter|wetter|wird es regnen|regnet es)(?: in (?P<x>.+?))?",
            "agenda": r"was (?:habe ich|steht)(?: vor| an| geplant)?|zeig(?:e)?(?: mir)? mein(?:en)? (?:kalender|terminkalender|termine)|meine termine",
            "rappel": r"erinner(?:e|n sie)? mich(?: daran| an)? (?P<x>.+)", "minuteur": r"(?:stell(?:e)?|starte|setz(?:e)?)?(?: mir)? ?(?:einen )?(?:timer|kurzzeitwecker)(?: auf| fur| von)?",
            "monte le son": r"(?:mach(?:e)?(?: es)? )?lauter|(?:dreh(?:e)?|stell(?:e)?) die lautstarke (?:hoch|hoher)|lautstarke erhohen", "baisse le son": r"(?:mach(?:e)?(?: es)? )?leiser|(?:dreh(?:e)?|stell(?:e)?) die lautstarke (?:runter|niedriger)|lautstarke verringern",
            "coupe le son": r"(?:schalt(?:e)? )?(?:den )?ton (?:aus|stumm)(?:schalten)?|stumm(?:schalten)?", "mets le volume à {n} %": r"(?:stell(?:e)? |setz(?:e)? )?(?:die )?lautstarke auf (?P<n>\d+)(?: ?%| prozent)?",
            "mets la musique en pause": r"(?:die )?musik (?:pausieren|anhalten|pause)|(?:pausiere|stoppe) die musik|pause", "reprends la musique": r"(?:spiel(?:e)? )?(?:die )?musik (?:weiter|fortsetzen|ab)", "musique suivante": r"nachste(?:r|s)? (?:lied|song|titel)", "musique précédente": r"vorherige(?:r|s)? (?:lied|song|titel)",
            "affiche les carrés": r"zeig(?:e)?(?: mir)?(?: die)?(?: zwei)? quadrate", "montre la tablette": r"(?:zeig(?:e)?(?: mir)?|offne)(?: das)? tablet", "affiche l'hologramme": r"(?:zeig(?:e)?(?: mir)?|offne)(?: das)? hologramm", "ferme l'hologramme": r"(?:schliese|verstecke)(?: das)? hologramm",
            "affiche le HUD": r"(?:zeig(?:e)?(?: mir)?|offne)(?: das)? hud", "cache le HUD": r"(?:schliese|verstecke)(?: das)? hud",
            "verrouille le PC": r"sperr(?:e)?(?: den| meinen)? (?:pc|computer|bildschirm)", "éteins le PC": r"(?:schalt(?:e)?|fahr(?:e)?)(?: den| meinen)? (?:pc|computer|rechner) (?:aus|herunter|runter)", "redémarre le PC": r"starte(?: den| meinen)? (?:pc|computer|rechner) neu",
            "prends une capture d'écran": r"(?:mach(?:e)?|erstell(?:e)?)(?: ein(?:en)?)? (?:screenshot|bildschirmfoto)|screenshot", "montre le journal des actions": r"(?:zeig(?:e)?(?: mir)?|offne)(?: das)? (?:aktionsprotokoll|protokoll|aktivitatsprotokoll)|was hast du heute gemacht",
            "fais mon briefing": r"(?:gib mir )?(?:mein|das)(?: tagliches)? briefing|mein tagesuberblick", "quelles sont mes tâches": r"was sind meine aufgaben|(?:zeig(?:e)?(?: mir)? )?meine aufgaben",
            "ajoute {x} à ma liste de tâches": r"(?:fuge|setze|schreib(?:e)?) (?P<x>.+?) (?:zu|auf) meine(?:r|n)? (?:aufgaben|aufgabenliste|liste)(?: hinzu)?", "crée un projet appelé {x}": r"erstell(?:e)? ein(?: neues)? projekt (?:namens|mit dem namen) (?P<x>.+)", "ouvre le projet {x}": r"offne(?: das)? projekt (?P<x>.+)",
            "cherche {x} sur internet": r"such(?:e)?(?: im internet| online| im web) nach (?P<x>.+)|such(?:e)? (?P<x2>.+?) im (?:internet|web)",
            "mets l'interface en {l}": r"(?:wechsle|schalte|sprich|stell(?:e)?)(?: die sprache)?(?: auf| zu| zum)? (?P<l>franzosisch|englisch|spanisch|deutsch|japanisch)(?: um)?",
            "mode": r"(?:aktiviere|wechsle in|schalte|starte)?(?: den| in den)? ?(?P<mode>{modes})[- ]?modus(?: ein| an)?", "ferme {x}": r"schliese (?P<x>.+)|beende (?P<x2>.+)", "ouvre {x}": r"offne (?P<x>.+)|starte (?P<x2>.+)"}},
    "ja": {
        "poli": r"(?:(?:ねえ|すみません|お願い|ちょっと)[、 ]?)*", "poli_fin": r"(?:お願いします|お願い|ください|下さい|くれる|もらえる|ね|よ)*",
        "nombres": "", "dizaines": {}, "unites": (("secondes", r"秒"), ("minutes", r"分"), ("heures", r"時間"), ("jours", r"日")),
        "un": r"(?!)", "demi": r"30分後に?|半時間後に?", "dans": r"(?P<n>\d+)(?P<u>{u})後に?",
        "heure": r"(?P<ap>午前|午後|朝|夜|夕方)?(?:の)?(?P<h>\d{1,2})時(?:(?P<m>\d{1,2})分|(?P<m2>半))?に?", "midi": r"正午に?", "minuit": r"真夜中に?",
        "jours": {"demain matin": r"明日の朝に?", "demain": r"明日(?:の|は|に)?", "ce soir": r"今夜(?:の|は|に)?|今晩(?:の|は|に)?", "aujourd'hui": r"今日(?:の|は)?",
                  "lundi": r"月曜日?に?", "mardi": r"火曜日?に?", "mercredi": r"水曜日?に?", "jeudi": r"木曜日?に?", "vendredi": r"金曜日?に?", "samedi": r"土曜日?に?", "dimanche": r"日曜日?に?"},
        "modes": (r"パーソナル|個人", r"仕事|ワーク", r"集中", r"サイレント|静か", r"夜間?|ナイト"),
        "commandes": {
            "mets le thème sombre": r"(?:ダークモード|暗いテーマ)(?:に(?:して|変えて))?", "mets le thème clair": r"(?:ライトモード|明るいテーマ)(?:に(?:して|変えて))?", "thème suivant": r"(?:次のテーマ|テーマを変えて)", "mets le thème {x}": r"テーマを(?P<x>.+?)に(?:して|変えて)|(?P<x2>.+?)(?:の)?テーマに(?:して|変えて)", "regarde-moi": r"(?:私|僕|俺)(?:を|のこと)?(?:見て|見える)|こっち(?:を)?見て", "qu'est-ce que je tiens dans la main": r"(?:手に)?何(?:を)?持って(?:いる|る)",
            "filme mon écran": r"画面を(?:録画|撮影|撮って)(?:して)?|(?:これを)?録画(?:して|開始)", "montre la vidéo": r"動画を見せて", "arrête de filmer": r"録画を?(?:止めて|停止(?:して)?|やめて|終了)", "qu'est-ce que j'ai raté": r"何か(?:見逃した|あった)|留守の間に何があった|何を見逃した", "envoie-le": r"(?:それ|メール)?を?送って|送信して", "ne l'envoie pas": r"(?:それ|メール)?を?送らないで|送信しないで",
            "oui": r"はい|うん|いいよ|オーケー|ok|実行して", "non": r"いいえ|いや|やめて|キャンセル(?:して)?", "au revoir": r"さようなら|さよなら|バイバイ", "stop": r"ストップ|止めて|止まって|黙って|静かに(?:して)?",
            "quelle heure est-il": r"(?:今|いま)?(?:は)?何時(?:ですか|だ|なの)?|時間(?:を)?教えて", "quel jour sommes-nous": r"何日(?:ですか|だ)?|何曜日(?:ですか|だ)?|日付(?:を|は)?(?:教えて)?",
            "météo": r"(?:(?P<x>.+?)の)?(?:お)?天気(?:は|を)?(?:どう|教えて|何)?(?:ですか|だ)?|雨(?:は|が)?降る(?:かな|の)?",
            "agenda": r"(?:私の)?(?:予定|スケジュール)(?:は|を)?(?:何|教えて|見せて|ある)?(?:ですか|の)?", "rappel": r"(?P<x>.+?)(?:と|って|のを|のことを|を)?(?:リマインドして|思い出させて|知らせて|リマインダー(?:を)?(?:設定|セット)して)",
            "minuteur": r"(?:の)?タイマー(?:を|に)?(?:セット|設定|かけて|開始|スタート)?(?:して)?",
            "monte le son": r"音量?(?:を)?(?:上げて|大きくして)|もっと大きく(?:して)?", "baisse le son": r"音量?(?:を)?(?:下げて|小さくして)|もっと小さく(?:して)?", "coupe le son": r"ミュート(?:して|にして)?|音(?:を)?消して",
            "mets le volume à {n} %": r"音量(?:を)?(?P<n>\d+)(?:%|パーセント)?(?:にして|に設定して)?", "mets la musique en pause": r"(?:音楽|曲)(?:を)?(?:止めて|一時停止(?:して)?)|一時停止", "reprends la musique": r"音楽(?:を)?(?:再生|再開|かけて)(?:して)?", "musique suivante": r"次の曲(?:にして|に)?", "musique précédente": r"前の曲(?:にして|に)?",
            "affiche les carrés": r"四角(?:を)?(?:表示|見せて|出して)(?:して)?", "montre la tablette": r"タブレット(?:を)?(?:表示|見せて|開いて|出して)(?:して)?", "affiche l'hologramme": r"ホログラム(?:を)?(?:表示|見せて|開いて|出して)(?:して)?", "ferme l'hologramme": r"ホログラム(?:を)?(?:閉じて|消して|隠して)", "affiche le HUD": r"hud(?:を)?(?:表示|見せて|開いて|出して)(?:して)?", "cache le HUD": r"hud(?:を)?(?:閉じて|消して|隠して)",
            "verrouille le PC": r"(?:pc|パソコン|画面)(?:を)?ロック(?:して)?", "éteins le PC": r"(?:pc|パソコン)(?:を|の電源を)?(?:切って|消して|シャットダウン(?:して)?)|シャットダウン(?:して)?", "redémarre le PC": r"(?:pc|パソコン)(?:を)?再起動(?:して)?",
            "prends une capture d'écran": r"スクリーンショット(?:を)?(?:撮って|とって)?|スクショ(?:を)?(?:撮って|とって)?", "montre le journal des actions": r"(?:操作|アクション|活動)(?:の)?(?:履歴|ログ|記録)(?:を)?(?:見せて|表示して|開いて)?",
            "fais mon briefing": r"ブリーフィング(?:を)?(?:して|お願い)?", "quelles sont mes tâches": r"(?:私の)?(?:タスク|やること)(?:は|を)?(?:何|教えて|見せて)?(?:ですか)?",
            "ajoute {x} à ma liste de tâches": r"(?P<x>.+?)を(?:タスク|やること)(?:リスト)?に(?:追加|入れて)(?:して)?", "crée un projet appelé {x}": r"(?P<x>.+?)という(?:新しい)?プロジェクトを(?:作って|作成して)", "ouvre le projet {x}": r"プロジェクト(?P<x>.+?)を開いて",
            "cherche {x} sur internet": r"(?P<x>.+?)を(?:ネット|インターネット|web|ウェブ)で(?:検索|調べて)(?:して)?|(?P<x2>.+?)を検索して",
            "mets l'interface en {l}": r"(?:言語を)?(?P<l>フランス語|英語|スペイン語|ドイツ語|日本語)(?:に|で)(?:して|切り替えて|変えて|変更して|話して)",
            "mode": r"(?P<mode>{modes})モード(?:に|を)?(?:して|切り替えて|オン(?:にして)?|開始(?:して)?)?", "ferme {x}": r"(?P<x>.+?)を閉じて", "ouvre {x}": r"(?P<x>.+?)を(?:開いて|起動して|立ち上げて)"}},
}
_REVEIL = r"(?:(?:hey |ok |dis )?(?:happy|jarvis|ハッピー|はっぴー|ハッピ)[ ,、!]*)?"
_AVEC_MOMENT = ("météo", "agenda", "rappel", "minuteur", "mode", "éteins le PC", "redémarre le PC")     # le reste ne se dit pas avec une heure
_pretes = {}


# ------------------------------------------------------------------ préparer la phrase
def _plier(t: str, langue: str) -> str:
    """Minuscules sans accents, caractère pour caractère : ce qu'un motif trouve se recopie du texte d'origine."""
    if langue == "ja":
        return t.lower()
    sortie = []
    for c in t:
        base = [x for x in unicodedata.normalize("NFD", c.lower()) if unicodedata.category(x) != "Mn"]
        sortie.append({"ß": "s", "’": "'"}.get(c, base[0] if base else c))
    return "".join(sortie)


def _nettoyer(texte: str, langue: str) -> str:
    t = unicodedata.normalize("NFKC", str(texte or "")).replace("’", "'")
    t = re.sub(r"[¿¡?!。？！]", " ", t)
    if langue == "ja":
        kanji = {c: i for i, c in enumerate("〇一二三四五六七八九")}

        def nombre(m):
            d, _, u = m.group(1).partition("十")
            return str((kanji.get(d, 1) * 10 + kanji.get(u, 0)) if "十" in m.group(1) else kanji[m.group(1)])
        t = re.sub(r"([一二三四五六七八九]?十[一二三四五六七八九]?|[〇一二三四五六七八九])(?=時間?|分|秒)", nombre, t)
        return re.sub(r"[\s、]+", "", t).strip(" .,")
    return re.sub(r"\s+", " ", re.sub(r",(?!\d)", " ", t)).strip(" .,;:")


def _preparer(langue: str) -> dict:
    if langue in _pretes:
        return _pretes[langue]
    l = _LANGUES[langue]
    unites = "|".join(m for _, m in l["unites"])
    modes = "|".join(l["modes"])
    mots = {m: i for i, m in enumerate(l["nombres"].split())}
    mots.update(l["dizaines"])
    p = {"mots": mots, "unites": l["unites"], "modes": l["modes"],
         "nombres": re.compile(r"\b(" + "|".join(sorted(map(re.escape, mots), key=len, reverse=True)) + r")\b") if mots else None,
         "un": re.compile(rf"\b(?:{l['un']}) (?={unites}\b)"), "tete": re.compile(_REVEIL + l["poli"]), "queue": re.compile(l["poli_fin"] + r"\Z"),
         "duree": re.compile(rf"(?P<n>\d+)[- ]?(?P<u>{unites})"),
         "moments": [("demi", l["demi"]), ("dans", l["dans"].replace("{u}", unites)), ("midi", l["midi"]), ("minuit", l["minuit"]), ("heure", l["heure"])]
         + [(jour, m) for jour, m in l["jours"].items()],
         "commandes": [(fr, re.compile(rf"(?:{m.replace('{u}', unites).replace('{modes}', modes)})\Z")) for fr, m in l["commandes"].items()]}
    bord = ("", "") if langue == "ja" else (r"(?:(?<=\s)|\A)", r"(?=\s|\Z)")
    p["moments"] = [(nom, re.compile(f"{bord[0]}(?:{m}){bord[1]}")) for nom, m in p["moments"]]
    _pretes[langue] = p
    return p


def _duree(n: str, mot: str, p: dict) -> str:
    unite = next((fr for fr, m in p["unites"] if re.fullmatch(m, mot.lower())), "minutes")
    return f"{int(n)} {unite[:-1] if int(n) == 1 else unite}"


def _heure(m) -> str:
    g = {k: v for k, v in m.groupdict().items() if v}
    h, minutes = int(g["h"]), g.get("m") or g.get("m2") or "0"
    minutes = {"media": 30, "cuarto": 15, "半": 30}.get(minutes) or (int(minutes) if minutes.isdigit() else 0)
    if g.get("demi"):                                    # « halb acht » : 7 h 30
        h, minutes = (h - 1) % 24, 30
    ap = (g.get("ap") or g.get("ap2") or "").replace(".", "")
    if ap in ("pm", "tarde", "noche", "nachmittags", "abends", "午後", "夜", "夕方") and h < 12:
        h += 12
    if ap in ("am", "午前") and h == 12:
        h = 0
    return f"à {h}h{minutes:02d}" if minutes else f"à {h}h"


def _moments(t: str, brut: str, p: dict) -> tuple:
    """(« demain à 18h », la phrase sans ces mots, la même telle qu'elle a été dite)."""
    trouves = []
    for nom, motif in p["moments"]:
        m = motif.search(t)
        if not m or any(m.start() < f and d < m.end() for d, f, _, _ in trouves):
            continue
        if nom == "demi":
            fr, rang = "dans 30 minutes", 1
        elif nom == "dans":
            g = m.groupdict()
            fr, rang = f"dans {_duree(g.get('n') or g.get('n2'), g.get('u') or g.get('u2'), p)}", 1
        elif nom in ("midi", "minuit"):
            fr, rang = "à midi" if nom == "midi" else "à minuit", 1
        elif nom == "heure":
            fr, rang = _heure(m), 1
        else:
            fr, rang = nom, 0
        trouves.append((m.start(), m.end(), rang, fr))
    for d, f, _, _ in sorted(trouves, reverse=True):
        t, brut = t[:d] + t[f:], brut[:d] + brut[f:]
    # un espace au bord de deux morceaux recollés : le même dans les deux textes
    i = 0
    while i < len(t):
        if t[i] == " " and (i == 0 or i == len(t) - 1 or t[i + 1] == " "):
            t, brut = t[:i] + t[i + 1:], brut[:i] + brut[i + 1:]
        else:
            i += 1
    return " ".join(fr for *_, fr in sorted(trouves, key=lambda x: x[2])), t, brut


# ------------------------------------------------------------------ traduire la commande
def en_francais(texte: str, langue: str):
    """La commande française que HAPPY connaît, ou None : la phrase part alors à l'IA dans sa langue."""
    if langue not in _LANGUES or not texte or len(texte) > 200:
        return None
    p = _preparer(langue)
    brut = _nettoyer(texte, langue)
    t = _plier(brut, langue)
    if p["nombres"] is not None:                          # « ten minutes » -> « 10 minutes », dans les deux textes à la fois
        for m in reversed(list(p["nombres"].finditer(t))):
            suite = t[m.end():].lstrip(" -")
            avant = t[:m.start()].rstrip()
            if re.match("|".join(x for _, x in p["unites"]), suite) or re.search(r"(?:\bat|\blas?|\bum|\bhalb|\by|uhr|volume (?:to|at)|volumen a?l?|lautstarke auf)$", avant):
                n = str(p["mots"][m.group(1)])
                t, brut = t[:m.start()] + n + t[m.end():], brut[:m.start()] + n + brut[m.end():]
        for m in reversed(list(p["un"].finditer(t))):
            t, brut = t[:m.start()] + "1 " + t[m.end():], brut[:m.start()] + "1 " + brut[m.end():]
    d = p["tete"].match(t).end()
    f = p["queue"].search(t, d)
    f = f.start() if f and f.start() > d else len(t)
    t, brut = t[d:f].strip(), brut[d:f].strip()
    quand, t2, brut2 = _moments(t, brut, p)
    r = (_chercher(t2, brut2, quand, p) if quand else None) or _chercher(t, brut, "", p)
    if r is None:
        m = p["duree"].search(t)                          # « a 10 minute timer », « 10分のタイマー »
        if m:
            reste = re.sub(r"\s+", " ", t[:m.start()] + t[m.end():]).strip()
            motif = dict(p["commandes"])["minuteur"]
            if motif.match(reste):
                return f"mets un minuteur de {_duree(m.group('n'), m.group('u'), p)}"
    return r


def _chercher(t: str, brut: str, quand: str, p: dict):
    for fr, motif in p["commandes"]:
        m = motif.match(t)
        if not m or (quand and fr not in _AVEC_MOMENT):
            continue
        g = {k.rstrip("2"): brut[m.start(k):m.end(k)].strip(" ,") for k, v in m.groupdict().items() if v}
        suite = f" {quand}" if quand else ""
        if fr == "météo":
            return "quel temps fait-il" + (f" à {g['x']}" if g.get("x") else "") + suite
        if fr == "agenda":
            return "qu'est-ce que j'ai de prévu" + (suite or " aujourd'hui")
        if fr == "rappel":
            return f"rappelle-moi de {g['x']}{suite}" if quand else None      # sans heure : l'IA demandera quand
        if fr == "minuteur":
            return f"mets un minuteur de {_duree(g['n'], g['u'], p)}" if g.get("n") else None
        if fr == "mode":
            i = next(i for i, x in enumerate(p["modes"]) if re.fullmatch(x, _plier(g["mode"], "")))
            return f"mode {_MODES[i]}{suite}"
        if g.get("l"):
            g["l"] = next(fr_ for fr_, noms in _NOMS.items() if _plier(g["l"], "") in noms or g["l"] in noms)
        if fr in ("ouvre {x}", "ferme {x}") and len(g["x"].split()) > 4:      # une phrase, pas un nom d'application
            return None
        return fr.format(**g) + suite if "{" in fr else fr + suite
    return None

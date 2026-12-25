"""
H.A.P.P.Y. 10.2 -- L'INTONATION DE LA VOIX
==========================================
Le modèle de voix (happy_supertonic) lit chaque phrase d'un seul souffle, avec ses propres respirations, mais il ne sait pas toujours où la
voix doit monter ou descendre. Ici, on retrouve ces respirations dans le son, et on vérifie la fin de chaque groupe de mots :

    * la phrase continue (virgule)                 la voix monte un peu, et on respire ;
    * la phrase est finie (point)                  elle descend ;
    * question à laquelle on répond oui ou non     elle monte franchement ;
    * question avec un mot interrogatif            elle redescend, ou monte à peine ;
    * points de suspension                         elle reste en suspens ;

Une voix retouchée partout sonne robotique : le modèle lit donc plusieurs fois quand rien ne presse, la lecture la plus juste est gardée, et
seuls sont corrigés une fin de groupe vraiment fausse et les grands écarts : la voix du modèle saute parfois de huit demi-tons en un cinquième
de seconde. Des lecteurs français varient de 13 à 14 % autour de leur hauteur moyenne (Zimmerer et al., 2014), soit un peu plus de deux
demi-tons ; un majordome posé reste un peu en dessous, et c'est la mesure visée ici. Là où il n'y a rien à corriger, le son est celui du modèle, à l'identique.

En anglais, la voix peut aussi descendre un peu à une virgule : c'est naturel.

Ce sont les intonations de base décrites par Pierre Delattre (1966). Aucune voix n'est imitée : seule la mélodie change.
"""
import re

# (genre de fin) -> hauteur voulue sur la dernière syllabe, en demi-tons autour de la hauteur du groupe ; silence qui suit, en secondes
FINS = {"suite": ((1.0, 6.0), 0.20), "comma": ((-2.5, 6.0), 0.20), "fin": ((-7.0, -2.5), 0.42), "oui_non": ((3.0, 6.0), 0.50), "mot": ((-7.0, 3.0), 0.45),
        "exclame": ((-6.0, -2.5), 0.40), "suspens": ((0.0, 2.0), 0.50), "": ((-99.0, 99.0), 0.18)}
_MOT = re.compile(r"^(?:et |mais |alors |bon |dis |happy,? )*(?:(?:à|de|par|pour|avec|chez|sur|en|dans|depuis|jusqu'à) )?(?:qui|que|quoi|où|quand|comment|pourquoi|combien|quel(?:le)?s?|lequel|laquelle|qu')(?=[ '?]|$|(?<='))", re.I)
_VOYELLE = re.compile(r"(?:[aiouyéèêëâàîïôûùü]|[^aeiouy]?(?:er|ez|et|ot|os|op|aud|aut|aux|ais|ait|ois|oit|ous|out|us|ut|is|it)|(?:an|en|in|on|un|ant|ent|ont|int)s?)$", re.I)
_MOT_EN = re.compile(r"^(?:and |but |so |well |ok |happy,? )*(?:(?:to|from|with|for|in|on|at) )?(?:who|what|when|where|why|how|which|whose)\b", re.I)


def phrases(texte: str, limite: int = 260, langue: str = "fr") -> list:
    """[(phrase, genre de fin)] : une phrase à la fois ; les très longues sont coupées à une virgule."""
    r = []
    for phrase in re.split(r"(?<=[.!?…])\s+", texte.strip()):
        coupe = _tailler(phrase, limite)
        r += [(x, genre_de(x, phrase, langue) if k == len(coupe) - 1 else "suite") for k, x in enumerate(coupe)]
    return r


def _tailler(texte: str, limite: int) -> list:
    if len(texte) <= limite:
        return [texte] if texte else []
    debut = texte[:limite + 1]
    ou = max(debut.rfind(x) for x in (", ", "; ", ": "))
    ou = ou + 1 if ou > limite // 3 else debut.rfind(" ")
    ou = ou if ou > 0 else limite
    return [texte[:ou].strip()] + _tailler(texte[ou:].strip(), limite)


SILENCE = 9                    # trames de 10 ms : un silence plus court est celui d'un « p » ou d'un « t », pas une respiration
AISE = 0.9                     # demi-tons : au-delà, la voix s'éloigne trop de sa hauteur habituelle
TOLERANCE = 1.5                # demi-tons : une fin presque juste reste telle quelle


def genre_de(morceau: str, phrase: str, langue: str = "fr") -> str:
    fin = re.sub(r"[\s\"'»)]+$", "", morceau)
    if fin.endswith(("...", "…")):
        return "suspens"
    if fin.endswith("?"):
        return "mot" if (_MOT_EN if langue == "en" else _MOT).match(phrase.strip()) else "oui_non"
    if fin.endswith("!"):
        return "exclame"
    return "suite" if fin.endswith((",", ";", ":")) else "fin"


def silence_apres(genre: str) -> float:
    return FINS[genre][1]


def groupes(suivi, texte: str, genre: str, langue: str = "fr") -> list:
    """Les groupes de mots entendus dans une phrase : [(première trame, dernière trame, genre de fin)]. On respire là où le modèle a laissé un vrai
    silence près d'une virgule ; une virgule sans silence (« Pour toi, Flo ») n'est pas une fin de groupe."""
    import numpy as np
    _note, _voise, energie, _repere = suivi
    fort = np.where(energie > 0.05)[0]
    debut, fin = int(fort[0]), int(fort[-1])
    virgules = [x.start() / max(1, len(texte)) for x in re.finditer(r"[,;:](?=\s)", texte)]
    trous = [(int(a), int(b)) for a, b in zip(fort[:-1], fort[1:]) if b - a > SILENCE]
    r, depart = [], debut
    for a, b in trous:
        if any(abs((a - debut) / max(1, fin - debut) - v) < 0.16 for v in virgules):
            r.append((depart, a, "comma" if langue == "en" else "suite"))
            depart = b
    return r + [(depart, fin, genre)]


def analyser(son, taux: int, texte: str, genre: str, langue: str = "fr"):
    """Ce qu'on entend dans cette lecture : (suivi de la hauteur, [(début, fin, genre, demi-tons qui manquent)]). None : rien d'exploitable."""
    suivi = _hauteur(son, taux)
    if suivi is None:
        return None
    r = []
    for a, b, g in groupes(suivi, texte, genre, langue):
        note, voise = suivi[0][a:b + 1], suivi[1][a:b + 1]
        if voise.sum() >= 12:
            r.append((a, b, g, _manque(_calmer(_ligne(note, voise)[0]), voise, g)))
    return suivi, r


def defaut(vue, reference: float) -> float:
    """Ce qui sonnerait faux dans cette lecture : fins de groupe à corriger, voix trop haute ou trop basse, montagnes russes, monotonie. 0 : rien."""
    import numpy as np
    if vue is None:
        return 99.0
    (note, voise, *_), fins = vue
    ligne, centre = _ligne(note, voise)
    varie = float(np.std(ligne[voise]))
    return (sum(max(0.0, abs(m) - 1.0) for *_, m in fins) + max(0.0, abs(float(centre) - 12 * np.log2(reference)) - 0.5)
            + 2 * max(0.0, varie - 2.1) + max(0.0, 1.5 - varie) + 0.3 * sum(max(0.0, x - 5.0) for x in _virages(ligne[voise])))


def intoner(son, taux: int, texte: str, genre: str, reference: float, vue=None, nettoyer: bool = True):
    """Le même son, avec ses fins de groupe corrigées si elles disent le contraire de la ponctuation, et ramené vers la hauteur habituelle de la voix.
    Hors de ces fins, le son n'est pas recomposé : c'est ce qui le garde naturel."""
    import numpy as np
    vue = vue or analyser(son, taux, texte, genre)
    if vue is None:
        return son
    suivi, fins = vue
    note, voise, energie, repere = suivi
    t = np.arange(len(note))
    ligne, centre = _ligne(note, voise)
    ecart = _calmer(ligne) - ligne
    for a, b, g, manque in fins:
        if abs(manque) < TOLERANCE:
            continue
        dernier = a + int(np.where(voise[a:b + 1])[0][-1])
        duree = min(34 if g == "oui_non" else 28, dernier - a)                                # la dernière syllabe et ce qui y mène : environ 0,3 s
        montee = np.clip((t - (dernier - duree)) / max(1, duree - 6), 0, 1)
        ecart = ecart + float(np.clip(manque * 0.85, -4.0, 5.0)) * montee * montee * (3 - 2 * montee) * (t <= b)
    sortie = son
    if np.abs(ecart[voise]).max() > 0.5:
        lissage = np.hanning(9)[1:-1]
        ecart = np.convolve(np.pad(ecart, 3, "edge"), lissage / lissage.sum(), "valid")
        fort = np.where(voise)[0]
        sortie = _recomposer(son, taux, note, ligne + centre, voise, ecart, repere, max(0, int(fort[0]) - 3), min(len(note) - 1, int(fort[-1]) + 3))
    voyelle = nettoyer and bool(_VOYELLE.search(re.sub(r"\W+$", "", texte)))
    sortie = _bords(sortie, taux, voise, energie, repere, voyelle)
    # une phrase lue trop haut ou trop bas se rapproche de la voix habituelle, comme une bande passée un rien plus vite ou plus lentement
    return decaler(sortie, float(np.clip(0.8 * (12 * np.log2(reference) - centre), -1.5, 1.5)))


def decaler(son, demi_tons: float):
    """Toute la voix plus aiguë ou plus grave, timbre compris, sans rien recomposer : la durée suit."""
    import numpy as np
    vers = 2 ** (demi_tons / 12)
    return son if abs(vers - 1) < 0.01 else np.interp(np.arange(0, len(son) - 1, vers), np.arange(len(son)), son).astype(np.float32)


def _ligne(note, voise):
    """La mélodie lissée, en demi-tons autour de la hauteur moyenne, et cette hauteur."""
    import numpy as np
    centre = np.median(note[voise])
    t = np.arange(len(note))
    ligne = np.interp(t, t[voise], note[voise] - centre)
    ligne = np.array([np.median(ligne[max(0, i - 2):i + 3]) for i in t])
    lissage = np.hanning(9)[1:-1]
    return np.convolve(np.pad(ligne, 3, "edge"), lissage / lissage.sum(), "valid"), centre


def niveler(son, force: float = 0.11):
    """Le volume reste égal d'une phrase à l'autre, et du premier au dernier mot : le modèle laisse souvent retomber la voix de 8 dB en route.
    Le gain suit la voix sur un quart de seconde environ : les syllabes gardent leur relief."""
    import numpy as np
    pas = 441
    n = len(son) // pas
    if not n:
        return son
    e = (son[:n * pas].reshape(-1, pas) ** 2).mean(1)
    parle = e > 0.02 * e.max()
    niveau = float(np.sqrt(e[e > 0.05 * e.max()].mean())) if e.max() > 1e-8 else 0.0
    if niveau <= 1e-4:
        return son
    fenetre = np.hanning(43)[1:-1]
    moyenne = lambda x: np.convolve(np.pad(x, 20), fenetre, "valid")
    local = np.sqrt(moyenne(e * parle) / np.maximum(moyenne(parle.astype(float)), 1e-6))
    gain = np.clip((niveau / np.maximum(local, 1e-6)) ** 0.75, 0.56, 2.0)
    t = np.arange(n)
    gain = np.interp(t, t[parle], gain[parle])                                                # dans un silence, on passe d'un mot à l'autre
    gain = np.convolve(np.pad(gain, 10, "edge"), np.hanning(23)[1:-1] / np.hanning(23).sum(), "valid")
    sortie = son * np.interp(np.arange(len(son)), t * pas + pas / 2, gain) * float(np.clip((force / niveau) ** 0.8, 0.71, 1.41))
    return sortie.astype(np.float32)


def _calmer(ligne):
    """La même mélodie sans ses grands écarts : jusqu'à AISE demi-tons autour de la moyenne, rien ne change ; au-delà, l'écart est réduit."""
    import numpy as np
    return np.sign(ligne) * (np.minimum(np.abs(ligne), AISE) + 0.35 * np.maximum(np.abs(ligne) - AISE, 0))


def _virages(ligne) -> list:
    """L'ampleur de chaque montée et de chaque descente, en demi-tons, sans compter les frémissements de moins d'un demi-ton et demi."""
    r, depart, extreme, sens = [], float(ligne[0]), float(ligne[0]), 0
    for x in map(float, ligne):
        if sens >= 0 and x > extreme or sens <= 0 and x < extreme:
            sens = sens or (1 if x > extreme else -1)
            extreme = x
        elif abs(x - extreme) > 1.5:
            r.append(abs(extreme - depart))
            depart, extreme, sens = extreme, x, 1 if x > extreme else -1
    return r + [abs(extreme - depart)]


def _manque(ligne, voise, genre: str) -> float:
    """Demi-tons à ajouter à la fin du groupe pour qu'elle dise ce que dit la ponctuation. 0 : elle le dit déjà."""
    import numpy as np
    dernier = np.where(voise)[0][-1]
    haut = float(np.median(ligne[max(0, dernier - 7):dernier + 1]))
    bas_voulu, haut_voulu = FINS[genre][0]
    return min(max(haut, bas_voulu), haut_voulu) - haut


def _hauteur(son, taux: int):
    """La hauteur de la voix par autocorrélation : (notes en demi-tons, son voisé ou non, énergie, position du centre d'une trame)."""
    import numpy as np
    pas_bas = max(1, taux // 8000)
    bas = son[:len(son) // pas_bas * pas_bas].reshape(-1, pas_bas).mean(1)
    r = taux / pas_bas
    n, pas, court, long = int(0.045 * r), int(0.01 * r), int(r / 260), int(r / 62)           # hauteurs cherchées : 62 à 260 Hz
    if len(bas) < 4 * n:
        return None
    fenetre = np.hanning(n)
    trames = np.lib.stride_tricks.sliding_window_view(bas, n)[::pas]
    trames = (trames - trames.mean(1, keepdims=True)) * fenetre
    auto = np.fft.irfft(np.abs(np.fft.rfft(trames, 2 * n)) ** 2)[:, :long + 1] / np.fft.irfft(np.abs(np.fft.rfft(fenetre, 2 * n)) ** 2)[:long + 1]
    auto = auto / (auto[:, :1] + 1e-12)
    # la période la plus nette à chaque instant, sans sauter d'une octave : le chemin le moins cher d'un bout à l'autre (Viterbi)
    note_de = 12 * np.log2(r / np.arange(court, long))
    saut = 0.05 * np.minimum(np.abs(note_de[:, None] - note_de[None]), 12)
    vaut = auto[:, court:long] - np.arange(long - court) * 0.0008                            # à égalité, la période la plus courte
    total, origine = vaut[0], np.zeros(vaut.shape, np.int32)
    for i in range(1, len(vaut)):
        vers = total[:, None] - saut
        origine[i] = vers.argmax(0)
        total = vers.max(0) + vaut[i]
    chemin = [int(total.argmax())]
    for i in range(len(vaut) - 1, 0, -1):
        chemin.append(int(origine[i][chemin[-1]]))
    retard = court + np.array(chemin[::-1])
    energie = np.sqrt((trames ** 2).mean(1)) / (np.sqrt((bas ** 2).mean()) + 1e-9)
    voise = (auto[np.arange(len(retard)), retard] > 0.42) & (energie > 0.12)
    if voise.sum() < 12:
        return None
    note = 12 * np.log2(r / retard)
    voise &= np.abs(note - np.median(note[voise])) < 8
    return note, voise, energie, (lambda i: int((i * pas + n / 2) * pas_bas))


def _recomposer(son, taux: int, note, ligne, voise, ecart, repere, premiere: int, derniere: int):
    """TD-PSOLA entre deux trames : les mêmes périodes, reposées plus serrées (plus aigu) ou plus espacées (plus grave). Le reste ne bouge pas."""
    import numpy as np
    voise = np.convolve(voise, np.ones(5), "same") > 1
    zero, pas = repere(0), repere(1) - repere(0)
    fin = min(len(son), repere(derniere) + int(0.03 * taux))
    reperes, periodes, p = [], [], max(0, repere(premiere))
    while p < fin:                                                                           # un repère par période, calé sur la crête du son
        i = min(len(note) - 1, max(0, int((p - zero) / pas + 0.5)))
        periode = taux / 2 ** (ligne[i] / 12) if voise[i] else 0.005 * taux
        if voise[i]:
            marge = int((0.18 if reperes else 0.5) * periode)
            p = max(0, p - marge) + int(son[max(0, p - marge):p + marge + 1].argmax())
            if reperes and p - reperes[-1] < 0.5 * periode:
                p = reperes[-1] + int(periode)
        if p >= fin:
            break
        reperes.append(p)
        periodes.append((periode, 2 ** (ecart[i] / 12) if voise[i] else 1.0))
        p += int(periode)
    if len(reperes) < 4:
        return son
    reperes = np.array(reperes)
    ecarts = np.diff(reperes)                                                                # les vraies distances entre crêtes : sans correction, le son ressort identique
    somme, poids, q = np.zeros(len(son)), np.zeros(len(son)), float(reperes[0])
    while q < reperes[-1] + 1:
        k = int(np.abs(reperes - q).argmin())
        c, o, gauche, droite = int(reperes[k]), int(q + 0.5), int(ecarts[max(0, k - 1)]), int(ecarts[min(k, len(ecarts) - 1)])
        avant, apres = min(gauche, c, o), min(droite, len(son) - c, len(son) - o)
        grain = np.concatenate([np.hanning(2 * gauche + 1)[gauche - avant:gauche], np.hanning(2 * droite + 1)[droite:droite + apres]])
        somme[o - avant:o + apres] += son[c - avant:c + apres] * grain
        poids[o - avant:o + apres] += grain
        q += droite / periodes[k][1]
    refait = somme / np.maximum(poids, 0.35)
    # on entre et on sort de la retouche en fondu, sur une période
    n, a, b = len(son), int(reperes[0]), int(reperes[-1])
    part = np.interp(np.arange(n), [a, a + max(1, int(periodes[0][0])), max(a + 2 * int(periodes[0][0]), b - int(0.005 * taux)), b], [0, 1, 1, 0])
    return (son * (1 - part) + refait * part).astype(np.float32)


def _bords(son, taux: int, voise, energie, repere, voyelle: bool):
    """Enlève le silence autour du morceau : c'est happy_intonation qui décide des respirations. Après une voyelle finale, le modèle laisse
    parfois un souffle qui s'entend comme un « r » (« Flo » devenait « Flor ») : il est éteint."""
    import numpy as np
    fort = np.where(energie > 0.05)[0]
    debut, fin = max(0, repere(fort[0]) - int(0.03 * taux)), min(len(son), repere(fort[-1]) + int(0.05 * taux))
    if voyelle:
        fin = min(fin, repere(np.where(voise)[0][-1]) + int(0.06 * taux))
    r = son[debut:fin].copy()
    n = min(len(r), int((0.06 if voyelle else 0.03) * taux))
    r[-n:] *= np.cos(np.linspace(0, np.pi / 2, n)) ** 2
    m = min(len(r), int(0.008 * taux))
    r[:m] *= np.linspace(0, 1, m)
    return r

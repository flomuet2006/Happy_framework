"""
H.A.P.P.Y. -- TON ACCORD : ce qui compte comme un « oui »
==========================================================
Avant, plusieurs modules acceptaient toute phrase qui COMMENÇAIT par « oui », « ok », « go » ou « lance » : après une
proposition, « ok merci », « lance Spotify » ou « oui mais pas maintenant » valaient un accord. Ici, une seule règle :

  * une réserve (« mais », « attends », « pas », « plus tard »…) ou une question n'est jamais un accord ;
  * « ok », « d'accord », « go », « lance »… ne comptent que si le reste de la phrase ne parle de rien d'autre
    (« ok vas-y », « lance la réparation » : oui ; « ok quelle heure est-il », « lance Spotify » : non) ;
  * « oui » accepte une courte suite (« oui, envoie-le à Paul »), sauf en mode strict (Docteur PC).

Et un « oui » ne vaut que pour la question qui précède (10.4) : `reponse` n'accepte un accord simple qu'au message juste
après. Plus tard, il faut nommer l'action (« publie-le », « lance le plan »). Avant, un « oui » donné à une autre question,
même dix minutes après, publiait ou lançait ce qui attendait encore.

Dans le doute, la réponse est non : redemander coûte une seconde, agir sans accord peut coûter cher.
"""
import re
import unicodedata

_RESERVE = re.compile(r"\b(?:non|pas|mais|attends?|attendez|sauf|jamais|plutot|laisse|annule|arrete|stop|plus tard|tout a l'heure|demain|"
                      r"finalement|avant|d'abord|pourquoi|comment|combien|quand|quelle?s?|quoi|qui|est-ce|c'est quoi)\b")
_FRANC = {"oui", "ouais", "yes", "si", "carrement", "volontiers", "affirmatif"}
_COMMENCE = re.compile(r"^(?:oui|ouais|yes|ok|okay|d'accord|vas y|go|c'est bon|carrement|volontiers|affirmatif|bien sur|je confirme|je valide|"
                       r"confirme|valide|autorise|execute|lance|repare|installe|applique|publie|envoie|poste|fais)\b")
# Mots qui ne changent pas le sens d'un accord : politesse, « ça », « tout », et le geste lui-même.
_NEUTRES = set("oui ouais yes ok okay d accord vas y go c est bon carrement volontiers affirmatif bien sur je confirme valide autorise "
               "execute lance lancer repare reparer reparations reparation installe installer applique appliquer publie publier envoie envoyer poste poster "
               "fais faire le la les l ca cela tout toutes tous toute maintenant s il te plait stp happy jarvis kairo tu peux alors donc et mon ma pc ordi "
               "allez parfait super merci pour moi toujours a chaque fois absolument".split())


_ABANDON = re.compile(r"^(?:non\W+)?(?:annule|laisse tomber|abandonne)(?:\W+(?:tout|ca|cela|la|le))?\W*$")
_NOMME = r"^(?:(?:oui|ouais|ok|d'accord|vas y|go|c'est bon)\W+)?(?:tu peux\W+)?(?:%s)%s(?:\W+(?:maintenant|s'il te plait|stp|merci))*\W*$"


def nommer(verbes: str, objets: str, seul: bool = False):
    """Motif des phrases qui nomment l'action : « lance le plan ». `seul` : le verbe suffit (« publie », « publie-le »)."""
    return re.compile(_NOMME % (verbes, rf"(?:\W+(?:le|la|les|l|ca))?(?:\W+(?:{objets}))?" if seul else rf"\W+(?:le |la |l'|cette |ce |cet )?(?:{objets})"))


def normaliser(texte: str) -> str:
    n = "".join(c for c in unicodedata.normalize("NFD", str(texte or "").lower()) if unicodedata.category(c) != "Mn")
    n = n.replace("’", "'").replace("vas-y", "vas y")
    return re.sub(r"\s+", " ", re.sub(r"^\W*(?:(?:hey |dis )?(?:happy|jarvis|kairo)\W+)?", "", n)).strip()


def est_un_oui(texte: str, strict: bool = False) -> bool:
    """La phrase est-elle un accord clair ? strict : aucune suite étrangère, même après « oui »."""
    n = normaliser(texte)
    if not n or n.endswith("?") or _RESERVE.search(n) or not _COMMENCE.match(n):
        return False
    mots = re.findall(r"[a-z0-9]+", n)
    if n.startswith(("ok", "d'accord", "c'est bon")) and "merci" in mots and not {"vas", "go", "oui", "fais"} & set(mots):
        return False                                   # « ok merci » clôt la conversation, il n'autorise rien
    if all(m in _NEUTRES for m in mots):
        return True
    return not strict and mots[0] in _FRANC and len(mots) <= 10


def reponse(texte: str, ecart: int, nomme=None, non=None) -> str:
    """Ce que `texte` répond à une question posée `ecart` messages plus tôt : "oui", "non" ou "" (il parle d'autre chose).
    `nomme` : motif de `nommer`, la seule façon de dire oui après coup. `non` : motif des refus au message juste après."""
    n = normaliser(texte)
    if not n or ecart < 1:                             # un « oui » dans le message qui a créé la demande ne compte pas
        return ""
    if nomme is not None and not _RESERVE.search(n) and nomme.match(n):
        return "oui"
    if ecart == 1 and est_un_oui(texte):
        return "oui"
    if _ABANDON.match(n) or (ecart == 1 and non is not None and non.match(n)):
        return "non"
    return ""

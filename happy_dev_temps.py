"""
H.A.P.P.Y. -- HAPPY-DEV : COMBIEN DE TEMPS ENCORE
=================================================
Personne ne sait d'avance combien de réponses une IA demandera. HAPPY le calcule donc avec ce qui se mesure : la durée de chaque
réponse et des tests, le nombre de points, où en est le travail, et tes chantiers passés (30 au plus, gardés sur le PC, sans leur texte).
L'estimation se corrige à chaque étape. Les pauses de quota ne comptent pas : l'heure du prochain essai est montrée à la place.

    Minuterie   un chantier en cours : appel(), tests(), pause()… puis estimer() -> {part, bas, haut, etape}
    apprendre   garde ce qu'un chantier terminé a vraiment coûté
"""
import statistics
import time

GARDES = 30
S_CODE, S_LECTURE = 14.0, 12.0                    # secondes par réponse, avant d'avoir mesuré tes IA
TESTS_HAPPY, TESTS_AUTRES = 100.0, 1.0
REGARD_HAPPY, REGARD_AUTRES = 25.0, 8.0
PAR_POINT_HAPPY, PAR_POINT_AUTRES = 1.5, 0.8      # réponses pour écrire le code : PAR_POINT * (2 + points). Mesuré sur de vrais chantiers


def _mediane(valeurs, defaut):
    valeurs = [v for v in valeurs if isinstance(v, (int, float)) and v >= 0]
    return statistics.median(valeurs + [defaut]) if len(valeurs) < 3 else statistics.median(valeurs)


class Minuterie:
    def __init__(self, histoire: list, happy: bool, regarde: bool = False, horloge=time.monotonic):
        semblables = [h for h in histoire if isinstance(h, dict) and h.get("happy") == happy and h.get("fini", True)][-GARDES:]
        self.horloge, self.debut, self.happy, self.regarde = horloge, horloge(), happy, regarde
        self.pauses, self.maximum, self.points, self.ouverts, self.etape = 0.0, 0.0, 1, 1, "liste"
        self.durees = {"code": [], "lecture": []}
        self.relectures = self.depuis = 0                              # `depuis` : réponses de code depuis la dernière relecture
        self.t_tests, self.t_regard, self.tests_part = None, None, None
        self.avant = {
            "code": _mediane([h.get("s_code") for h in semblables], S_CODE), "lecture": _mediane([h.get("s_lecture") for h in semblables], S_LECTURE),
            "tests": _mediane([h.get("tests") for h in semblables], TESTS_HAPPY if happy else TESTS_AUTRES),
            "regard": _mediane([h.get("regard") for h in semblables], REGARD_HAPPY if happy else REGARD_AUTRES),
            "ratio": _mediane([h["code"] / (2 + h.get("points", 1)) for h in semblables if h.get("code")], PAR_POINT_HAPPY if happy else PAR_POINT_AUTRES),
            "reprises": statistics.mean([min(3, h.get("reprises", 0)) for h in semblables] + [0.3])}
        ecarts = sorted(h["total"] / h["prevu"] for h in semblables if h.get("prevu") and h.get("total"))
        self.ecart = (max(0.5, ecarts[len(ecarts) // 5]), min(2.0, ecarts[-1 - len(ecarts) // 5])) if len(ecarts) >= 5 else (0.7, 1.5)
        self.prevu = 0.0

    # ---------------------------------------------------------------- ce qui se passe
    def appel(self, genre: str, secondes: float):
        self.durees[genre].append(secondes)
        self.depuis += genre == "code"

    def tests(self, secondes: float):
        self.t_tests, self.tests_part = secondes, None

    def avance_tests(self, faits: int, total: int, secondes: float):
        if faits and total:
            self.tests_part = max(0.0, secondes / faits * (total - faits))

    def regard(self, secondes: float):
        self.t_regard = secondes

    def pause(self, secondes: float):
        self.pauses += secondes

    def liste(self, points: int, ouverts: int):
        self.points, self.ouverts = max(1, points), ouverts

    def relecture(self, ouverts: int):
        self.relectures, self.depuis, self.ouverts = self.relectures + 1, 0, ouverts

    # ---------------------------------------------------------------- ce qui reste
    def ecoule(self) -> float:
        return max(0.0, self.horloge() - self.debut - self.pauses)

    def _par_appel(self, genre: str) -> float:
        vus = self.durees[genre][-6:]                                  # les IA changent en route : les dernières réponses comptent
        return (sum(vus) + 2 * self.avant[genre]) / (len(vus) + 2)

    def reste(self) -> float:
        code, lecture = self._par_appel("code"), self._par_appel("lecture")
        tests = self.t_tests if self.t_tests is not None else self.avant["tests"]
        regard = (self.t_regard if self.t_regard is not None else self.avant["regard"]) if self.regarde else 0.0
        controle = tests + regard + lecture
        if self.etape == "tests":
            en_cours = self.tests_part if self.tests_part is not None else tests
            return en_cours + regard + lecture + code
        if self.etape == "regard":
            return regard + lecture + code
        if self.etape == "relecture":
            return lecture + code
        if not self.relectures:
            prevues, faites = self.avant["ratio"] * (2 + self.points), len(self.durees["code"])
            encore = prevues - faites if prevues - faites > 1 else max(1.0, 0.35 * faites)      # plus long que d'habitude : plus il a duré, plus il peut durer
            return (2 * lecture if self.etape == "liste" else 0) + encore * code + controle + code + self.avant["reprises"] * (2 * code + controle)
        if self.ouverts:
            prevues = 1.5 * (1 + self.ouverts)
            return max(1.0, prevues - self.depuis, 0.35 * self.depuis) * code + controle + code
        return code

    def estimer(self, etape: str = "") -> dict:
        self.etape = etape or self.etape
        reste, ecoule = max(1.0, self.reste()), self.ecoule()
        if not self.prevu and self.etape != "liste":
            self.prevu = ecoule + reste
        self.maximum = min(0.98, max(self.maximum, ecoule / (ecoule + reste)))       # la barre ne recule jamais
        return {"part": round(self.maximum, 3), "bas": round(reste * self.ecart[0]), "haut": round(reste * self.ecart[1]), "etape": self.etape}

    def bilan(self) -> dict:
        return {"happy": self.happy, "fini": True, "points": self.points, "code": len(self.durees["code"]), "reprises": max(0, self.relectures - 1),
                "s_code": round(statistics.median(self.durees["code"] or [self.avant["code"]]), 1),
                "s_lecture": round(statistics.median(self.durees["lecture"] or [self.avant["lecture"]]), 1),
                "tests": self.t_tests and round(self.t_tests, 1), "regard": self.t_regard and round(self.t_regard, 1),
                "prevu": round(self.prevu), "total": round(self.ecoule())}


def apprendre(histoire: list, m: Minuterie) -> list:
    """L'histoire, avec ce chantier en plus. Seuls les chantiers menés au bout comptent."""
    return ([h for h in histoire if isinstance(h, dict)] + ([m.bilan()] if m.durees["code"] else []))[-2 * GARDES:]

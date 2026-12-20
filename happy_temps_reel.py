"""
H.A.P.P.Y. -- CONVERSATION EN TEMPS RÉEL (réglages ; le mécanisme est dans happy.py)
=====================================================================================
    * fin de phrase plus rapide : HAPPY considère que tu as fini après « fin_de_phrase_s » de silence
      (0,6 s par défaut ; avant : 0,8 s) ; le bruit de fond n'est plus remesuré à chaque tour (60 s) ;
    * couper la parole naturellement : pendant que HAPPY parle, n'importe quelle vraie phrase l'arrête et
      devient ta demande suivante (avant : seulement « stop »). Un filtre écarte ce qui ressemble à sa
      propre voix revenant par les enceintes (la moitié des mots identiques à ce qu'il vient de dire).
      Avec un casque, c'est parfait ; avec des enceintes fortes, baisse le volume ou coupe l'option ;
    * latence : temps entre la fin de ta phrase et le premier son de HAPPY (affiché dans Réglages › Audio).
"""
_core = None


def etat() -> dict:
    mesures = list(_core.LATENCE["mesures"])
    return {"fin_de_phrase_s": float(_core.CONFIG.get("fin_de_phrase_s", 0.6) or 0.6),
            "interruption_naturelle": bool(_core.CONFIG.get("interruption_naturelle", True)),
            "interruption_vocale": bool(_core.CONFIG.get("interruption_vocale", True)),
            "latence_derniere_s": _core.LATENCE["derniere_s"],
            "latence_moyenne_s": round(sum(mesures) / len(mesures), 2) if mesures else None,
            "mesures": len(mesures), "calibrage_reveil": {k: _core.CALIBRAGE_REVEIL[k] for k in ("etape", "message", "resultat")}}


def regler(cle: str, valeur=None) -> dict:
    if cle == "fin_de_phrase_s":
        _core.CONFIG["fin_de_phrase_s"] = round(max(0.3, min(1.5, float(valeur or 0.6))), 2)
    elif cle in ("interruption_naturelle", "interruption_vocale"):
        _core.CONFIG[cle] = bool(valeur)
    elif cle == "calibrer_reveil":
        _core.calibrer_reveil()
        return etat()
    elif cle == "appliquer_seuil_reveil":
        r = _core.CALIBRAGE_REVEIL.get("resultat") or {}
        if r.get("seuil_conseille"):
            _core.CONFIG["reveil_local_seuil"] = r["seuil_conseille"]
    _core.sauvegarder_config()
    return etat()


def enregistrer(core):
    global _core
    _core = core
    core.CONFIG.setdefault("fin_de_phrase_s", 0.6)
    core.CONFIG.setdefault("interruption_naturelle", True)

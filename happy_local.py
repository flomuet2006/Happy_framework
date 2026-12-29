"""
H.A.P.P.Y. -- LE CERVEAU LOCAL (Ollama) + LE ROUTEUR
=======================================================
Inspiré de l'architecture d'OpenJarvis (Stanford, Hazy Research / Scaling
Intelligence Lab, Apache 2.0) : « moteurs » interchangeables + un « routeur »
qui choisit le modèle selon la difficulté de la demande. Les idées sont
reprises, le code est écrit pour HAPPY (français, voix, Windows, Groq).

    * Moteur local : Ollama (https://ollama.com), sur la carte graphique du PC.
      Gratuit, illimité, hors ligne, aucune donnée ne part. Modèle conseillé
      pour une RTX 3050 / 16 Go : qwen3:4b (≈ 2,5 Go, bon français, outils).
    * Moteur en ligne : Groq (plus puissant, mais quota par minute et par jour).
    * Routeur : « quelle heure est-il », « allume la lumière », « merci »
      -> local, instantané ; « explique », « compare », code, actualité,
      rédaction longue -> Groq. Si Groq est saturé : local. Si Ollama est
      éteint : Groq. Sans clé Groq : tout en local.
    * Journal (« traces ») : moteur, durée, jetons de chaque réponse, pour le
      tableau de bord et pour ajuster le routeur.

Ce module renvoie des objets de MÊME FORME que le SDK Groq/OpenAI
(choices[0].message.content / tool_calls, usage, flux de « delta ») : le reste
du cerveau n'a pas besoin de savoir quel moteur a répondu.
"""
import json
import os
import re
import threading
import time
from types import SimpleNamespace as NS

import requests

import happy_disque
import happy_pannes

_core = None
PREFIXE = "local:"                 # « local:qwen3:4b » = modèle servi par Ollama
_etat = {"t": 0.0, "ok": False, "modeles": [], "erreur": "", "version": ""}
_verrou = threading.Lock()
_sans_think = set()                # modèles qui refusent le paramètre « think »
_traces_verrou = threading.Lock()
DUREE_CACHE_S = 20
# Variante SANS réflexion de Qwen3 4B : « qwen3:4b » tout court désigne désormais chez Ollama
# la variante qui réfléchit TOUJOURS (lente pour la voix, et sa réflexion fuit dans la réponse).
MODELE_CONSEILLE = "qwen2.5:3b"            # tient sur une carte graphique de 4 Go (RTX 3050 portable) : ~50 jetons/s
MODELE_PLUS_GROS = "qwen3:4b-instruct-2507-q4_K_M"   # meilleur, pour une carte graphique de 6 Go ou plus
MODELE_PLUS_PETIT = "llama3.2:3b"
_profils = {}                      # modèle -> {"pense_toujours", "gpu_pct", "charge_s", "t", "erreur"}
# Session dédiée : Ollama est sur CE PC, ses requêtes ne doivent jamais passer par un
# proxy système (réseau d'école ou d'entreprise) ni sortir de la machine.
_http = requests.Session()
_http.trust_env = False


# ------------------------------------------------------------------ réglages
def _cfg(cle, defaut):
    return (_core.CONFIG.get(cle, defaut) if _core else defaut)


def _threads_cpu() -> int:
    """Nombre de threads CPU autorisés pour Ollama (limite la contention)."""
    coeurs = max(1, os.cpu_count() or 2)
    defaut = 1
    try:
        demande = int(_cfg("ollama_threads", defaut))
    except (TypeError, ValueError):
        demande = defaut
    return max(1, min(coeurs, demande))


def url() -> str:
    return str(_cfg("ollama_url", "http://127.0.0.1:11434") or "http://127.0.0.1:11434").rstrip("/")


def modele_local() -> str:
    return str(_cfg("modele_local", MODELE_CONSEILLE) or MODELE_CONSEILLE).strip()


MODELE_VISION_CONSEILLE = "qwen2.5vl:3b"     # voit les images, bon en français (~3,2 Go)


def modele_vision() -> str:
    return str(_cfg("modele_vision_local", MODELE_VISION_CONSEILLE) or MODELE_VISION_CONSEILLE).strip()


def vision_disponible() -> bool:
    """Un modèle local capable de voir l'écran est téléchargé (secours de « regarde mon écran »)."""
    e = etat()
    voulu = modele_vision()
    return e["ok"] and any(m == voulu or m.split(":latest")[0] == voulu for m in e["modeles"])


def mode() -> str:
    """auto (routeur) | groq (toujours en ligne) | local (toujours sur le PC)."""
    m = str(_cfg("moteur_ia", "auto") or "auto")
    return m if m in ("auto", "groq", "local") else "auto"


def nom(modele: str = "") -> str:
    """Identifiant à passer à creer_completion pour viser le modèle local."""
    return PREFIXE + (modele or modele_local())


def est_local(modele: str) -> bool:
    return isinstance(modele, str) and modele.startswith(PREFIXE)


# ------------------------------------------------------------------ disponibilité
def etat(frais: bool = False) -> dict:
    """{"ok", "modeles", "erreur", "version", "modele_present"} (mis en cache 20 s)."""
    with _verrou:
        if not frais and time.time() - _etat["t"] < DUREE_CACHE_S:
            return {**_etat, "modele_present": _present(_etat["modeles"])}
    ok, modeles, erreur, version = False, [], "", ""
    try:
        r = _http.get(url() + "/api/tags", timeout=1.5)
        r.raise_for_status()
        modeles = [m.get("name", "") for m in (r.json().get("models") or []) if isinstance(m, dict)]
        ok = True
        try:
            version = _http.get(url() + "/api/version", timeout=1.5).json().get("version", "")
        except Exception:
            pass
    except requests.exceptions.ConnectionError:
        erreur = "Ollama n'est pas lancé (ou pas installé) sur ce PC."
    except Exception as e:
        erreur = f"Ollama ne répond pas correctement : {str(e)[:120]}"
    with _verrou:
        _etat.update(t=time.time(), ok=ok, modeles=modeles, erreur=erreur, version=version)
        return {**_etat, "modele_present": _present(modeles)}


def _present(modeles) -> bool:
    voulu = modele_local()
    return any(m == voulu or m == voulu + ":latest" or m.split(":latest")[0] == voulu for m in modeles)


def disponible() -> bool:
    """Ollama tourne ET le modèle choisi est téléchargé."""
    if mode() == "groq" and _core and getattr(_core, "client_ia", None):
        return False
    e = etat()
    return e["ok"] and e["modele_present"]


def marquer_indisponible(erreur: str):
    with _verrou:
        _etat.update(t=time.time(), ok=False, erreur=erreur[:200])


# ------------------------------------------------------------------ traduction OpenAI <-> Ollama
def _texte(contenu) -> str:
    if isinstance(contenu, str):
        return contenu
    if isinstance(contenu, list):         # message multimodal : on garde le texte
        return "\n".join(p.get("text", "") for p in contenu if isinstance(p, dict) and p.get("type") == "text")
    return "" if contenu is None else str(contenu)


def _images(contenu) -> list:
    """Images d'un message au format OpenAI (data:image/...;base64,...) -> base64 brut pour Ollama."""
    if not isinstance(contenu, list):
        return []
    sortie = []
    for p in contenu:
        if isinstance(p, dict) and p.get("type") == "image_url":
            url = (p.get("image_url") or {}).get("url", "") if isinstance(p.get("image_url"), dict) else str(p.get("image_url", ""))
            if url.startswith("data:") and "," in url:
                sortie.append(url.split(",", 1)[1])
    return sortie


def _messages_ollama(messages) -> list:
    sortie = []
    for m in messages:
        if not isinstance(m, dict):
            m = {"role": getattr(m, "role", "user"), "content": getattr(m, "content", "")}
        role = m.get("role", "user")
        d = {"role": role, "content": _texte(m.get("content"))}
        images = _images(m.get("content"))
        if images:
            d["images"] = images
        if role == "assistant" and m.get("tool_calls"):
            appels = []
            for tc in m["tool_calls"]:
                f = tc.get("function", {}) if isinstance(tc, dict) else {}
                try:
                    args = json.loads(f.get("arguments") or "{}")
                except (TypeError, ValueError):
                    args = {}
                appels.append({"function": {"name": f.get("name", ""), "arguments": args if isinstance(args, dict) else {}}})
            d["tool_calls"] = appels
        if role == "tool":
            d["tool_name"] = m.get("name", "")
        sortie.append(d)
    return sortie


def _appels_openai(tool_calls) -> list:
    out = []
    for i, tc in enumerate(tool_calls or []):
        f = (tc or {}).get("function", {})
        args = f.get("arguments", {})
        out.append(NS(id=f"local_{int(time.time() * 1000) % 100000}_{i}", type="function",
                      function=NS(name=f.get("name", ""),
                                  arguments=args if isinstance(args, str) else json.dumps(args, ensure_ascii=False))))
    return out


def _sans_reflexion(texte: str, pense_toujours: bool = False) -> str:
    """Retire la réflexion. Les modèles « qui pensent toujours » n'écrivent pas la balise
    d'ouverture (le gabarit la place lui-même) : seule « </think> » sépare la réflexion
    de la réponse. Sans cette balise (réponse coupée en pleine réflexion), il n'y a
    pas de réponse exploitable."""
    t = re.sub(r"<think>.*?(</think>|$)", "", texte or "", flags=re.S)
    if "</think>" in t:
        t = t.rsplit("</think>", 1)[1]
    elif pense_toujours:
        return ""
    return t.strip()


def pense_toujours(modele: str) -> bool:
    modele = modele[len(PREFIXE):] if est_local(modele) else modele
    p = _profils.get(modele)
    return bool(p and p.get("pense_toujours")) or "thinking" in modele.lower()


def _noter_pense_toujours(modele: str):
    p = _profils.setdefault(modele, {})
    if not p.get("pense_toujours"):
        p["pense_toujours"] = True
        if _core:
            _core.logger.warning("Modèle local %s : il réfléchit toujours (réponses lentes) ; conseillé : %s.",
                                 modele, MODELE_CONSEILLE)


def _contexte() -> int:
    try:
        return max(2048, min(131072, int(_cfg("ollama_contexte", 4096) or 4096)))
    except (TypeError, ValueError):
        return 4096


def _abreger(texte, n):
    texte = " ".join(str(texte or "").split())
    return texte if len(texte) <= n else texte[:n - 1] + "…"


def _outils_compacts(tools, n_desc=120, n_param=60):
    """Descriptions raccourcies : un petit modèle n'en a pas besoin de longues, et chaque
    jeton du prompt coûte de la mémoire vidéo (contexte) et du temps."""
    sortie = []
    for t in tools or []:
        f = t.get("function", {}) if isinstance(t, dict) else {}
        params = json.loads(json.dumps(f.get("parameters") or {"type": "object", "properties": {}}))
        for p in (params.get("properties") or {}).values():
            if isinstance(p, dict) and "description" in p:
                if n_param:
                    p["description"] = _abreger(p["description"], n_param)
                else:
                    del p["description"]
        sortie.append({"type": "function", "function": {"name": f.get("name", ""),
                                                         "description": _abreger(f.get("description", ""), n_desc),
                                                         "parameters": params}})
    return sortie


JETONS_PAR_IMAGE = 1200            # une capture d'écran redimensionnée pèse ~1 000 à 1 300 jetons


def _estimer(messages, tools) -> int:
    """Estimation des jetons ; une image compte pour JETONS_PAR_IMAGE (et pas la longueur de son base64)."""
    texte, images = 0, 0
    for m in messages:
        contenu = m.get("content") if isinstance(m, dict) else None
        if isinstance(contenu, list):
            images += len(_images(contenu))
            texte += len(json.dumps([p for p in contenu if not (isinstance(p, dict) and p.get("type") == "image_url")],
                                    ensure_ascii=False))
            texte += len(json.dumps({k: v for k, v in m.items() if k != "content"}, ensure_ascii=False))
        else:
            texte += len(json.dumps(m, ensure_ascii=False))
    return int((texte + len(json.dumps(tools or [], ensure_ascii=False))) / 3.2) + 50 + images * JETONS_PAR_IMAGE


def _alleger(messages, tools, max_tokens):
    """Le contexte local est petit (4 096 jetons par défaut, pour tenir dans la mémoire
    d'une carte graphique de 4 Go) : on garde le prompt système, le tour en cours et
    l'historique récent, et on retire le plus ancien si ça ne tient pas."""
    budget = int(_contexte() * 0.9) - int(max_tokens or 400)
    systemes = [m for m in messages if m.get("role") == "system"]
    autres = [m for m in messages if m.get("role") != "system"]
    dernier_user = max((i for i, m in enumerate(autres) if m.get("role") == "user"), default=0)
    garde = 8
    while True:
        debut = max(0, min(dernier_user, len(autres) - garde))
        while debut < dernier_user and autres[debut].get("role") in ("tool", "assistant"):
            debut += 1                         # jamais commencer par une réponse d'outil orpheline
        choisis = systemes + autres[debut:]
        if _estimer(choisis, tools) <= budget or debut >= dernier_user:
            return choisis
        garde = max(0, garde - 2)


def _corps(modele, messages, tools, max_tokens, temperature, stream, think=True):
    options = {"num_ctx": _contexte(), "num_thread": _threads_cpu()}
    if max_tokens:
        options["num_predict"] = int(max_tokens)
    if temperature is not None:
        options["temperature"] = float(temperature)
    msgs = _messages_ollama(messages)
    # Qwen3 hybride : « /no_think » est l'interrupteur officiel (en plus de think=false).
    nom_bas = modele.lower()
    if "qwen3" in nom_bas and "instruct" not in nom_bas and not pense_toujours(modele):
        sys_ = next((m for m in msgs if m["role"] == "system"), None)
        if sys_ is not None:
            sys_["content"] = (sys_["content"] or "") + " /no_think"
        else:
            msgs.insert(0, {"role": "system", "content": "/no_think"})
    corps = {"model": modele, "messages": msgs, "stream": bool(stream),
             "options": options, "keep_alive": str(_cfg("ollama_garder_en_memoire", "5m"))}
    if think:
        corps["think"] = False         # qwen3 & co : pas de longue réflexion cachée (latence, voix)
    if tools:
        corps["tools"] = tools
    return corps


class ErreurLocale(Exception):
    """Erreur du moteur local. `categorie` suit classer_erreur_ia : reseau / modele / contexte / autre."""
    def __init__(self, message, categorie="autre", status_code=0):
        super().__init__(message)
        self.categorie = categorie
        self.status_code = status_code


def _poster(corps, stream):
    try:
        r = _http.post(url() + "/api/chat", json=corps, stream=stream,
                          timeout=(3, float(_cfg("ollama_delai_s", 120) or 120)))
    except requests.exceptions.ConnectionError as e:
        marquer_indisponible("Ollama injoignable.")
        raise ErreurLocale(f"Ollama injoignable : {e}", "reseau") from e
    except requests.exceptions.Timeout as e:
        raise ErreurLocale("Le modèle local met trop de temps à répondre.", "reseau") from e
    if r.status_code >= 400:
        try:
            msg = r.json().get("error", r.text)
        except ValueError:
            msg = r.text
        cat = "modele" if r.status_code == 404 or "not found" in str(msg).lower() else \
              ("contexte" if "context" in str(msg).lower() else "autre")
        raise ErreurLocale(f"Ollama : {str(msg)[:200]}", cat, r.status_code)
    return r


_derniere_util = 0.0


def cloud_revenu():
    """7.1 : un service en ligne répond de nouveau. Si le modèle local a servi depuis, on le décharge de la mémoire
    (le processeur et la RAM sont rendus tout de suite, sans attendre la fin du « keep_alive »)."""
    global _derniere_util
    if not _derniere_util:
        return
    _derniere_util = 0.0
    threading.Thread(target=_decharger, daemon=True, name="happy-ollama-decharge").start()


def _decharger():
    try:
        _http.post(url() + "/api/generate", json={"model": modele_local(), "keep_alive": 0}, timeout=5)
    except Exception:
        pass


def completion(modele: str, messages, tools=None, max_tokens=None, temperature=None, stream=False, **_ignores):
    """Équivalent de client.chat.completions.create pour Ollama (réponse ou flux)."""
    global _derniere_util
    _derniere_util = time.time()
    modele = modele[len(PREFIXE):] if est_local(modele) else modele
    think = modele not in _sans_think
    tools = _outils_compacts(tools) if tools else None
    if pense_toujours(modele) and max_tokens and int(max_tokens) < 1500:
        max_tokens = 1500        # sinon il s'arrête en pleine réflexion, sans jamais répondre
    messages = _alleger([m if isinstance(m, dict) else {"role": getattr(m, "role", "user"),
                                                        "content": getattr(m, "content", "")} for m in messages],
                        tools, max_tokens)
    plafond = int(_contexte() * 0.95) - int(max_tokens or 400)
    if tools and _estimer(messages, tools) > plafond:
        # Ça ne tient pas : descriptions minimales, puis seulement les outils essentiels
        # (le socle d'abord : heure, météo, minuteurs, applications...), autant que la place le permet.
        tools = _outils_compacts(tools, 50, 0)
        socle = getattr(_core, "_OUTILS_SOCLE", set()) if _core else set()
        tools.sort(key=lambda t: t["function"]["name"] not in socle)
        while tools and _estimer(messages, tools) > plafond:
            tools.pop()
        tools = tools or None
    if _estimer(messages, tools) > plafond:
        raise ErreurLocale("Demande trop longue pour le contexte du modèle local.", "contexte")
    try:
        r = _poster(_corps(modele, messages, tools, max_tokens, temperature, stream, think), stream)
    except ErreurLocale as e:
        if think and "think" in str(e).lower():            # ancienne version d'Ollama / modèle sans réflexion
            _sans_think.add(modele)
            r = _poster(_corps(modele, messages, tools, max_tokens, temperature, stream, False), stream)
        else:
            raise
    if stream:
        return _Flux(r, modele)
    d = r.json()
    msg = d.get("message") or {}
    appels = _appels_openai(msg.get("tool_calls"))
    brut = msg.get("content", "") or ""
    if "</think>" in brut and "<think>" not in brut.split("</think>")[0]:
        _noter_pense_toujours(modele)
    contenu = _sans_reflexion(brut, pense_toujours(modele))
    usage = NS(prompt_tokens=int(d.get("prompt_eval_count") or 0), completion_tokens=int(d.get("eval_count") or 0))
    usage.total_tokens = usage.prompt_tokens + usage.completion_tokens
    fin = "tool_calls" if appels else ("length" if d.get("done_reason") == "length" else "stop")
    return NS(model=PREFIXE + modele, usage=usage, choices=[NS(index=0, finish_reason=fin, message=NS(
        role="assistant", content=contenu, tool_calls=appels or None))])


class _Flux:
    """Flux NDJSON d'Ollama présenté comme un flux OpenAI (paquets avec choices[0].delta)."""

    def __init__(self, reponse, modele=""):
        self._r = reponse
        self._modele = modele
        self.usage = None
        # modèle qui pense toujours : tout est réflexion jusqu'à « </think »
        self._dans_think = pense_toujours(modele)
        self._tampon = ""

    def __iter__(self):
        for ligne in self._r.iter_lines():
            if not ligne:
                continue
            try:
                d = json.loads(ligne)
            except ValueError:
                continue
            if d.get("error"):
                raise ErreurLocale(f"Ollama : {d['error']}", "autre")
            msg = d.get("message") or {}
            texte = self._filtrer(msg.get("content", "") or "")
            appels = [NS(index=i, id=a.id, function=a.function) for i, a in enumerate(_appels_openai(msg.get("tool_calls")))]
            if texte or appels:
                yield NS(choices=[NS(index=0, finish_reason=None, delta=NS(content=texte or None, tool_calls=appels or None))])
            if d.get("done"):
                reste = "" if self._dans_think else self._tampon     # fin du flux : on rend ce qui attendait
                self._tampon = ""
                if reste:
                    yield NS(choices=[NS(index=0, finish_reason=None, delta=NS(content=reste, tool_calls=None))])
                self.usage = NS(prompt_tokens=int(d.get("prompt_eval_count") or 0),
                                completion_tokens=int(d.get("eval_count") or 0))
                self.usage.total_tokens = self.usage.prompt_tokens + self.usage.completion_tokens
                return

    def _filtrer(self, morceau: str) -> str:
        """Retire une éventuelle réflexion <think>…</think>, même quand les balises
        arrivent coupées entre deux paquets (« …</thi » puis « nk>… »)."""
        self._tampon += morceau
        sortie = ""
        while True:
            if self._dans_think:
                fin = self._tampon.find("</think>")
                if fin < 0:
                    self._tampon = self._tampon[-7:]          # une balise coupée peut finir au paquet suivant
                    return sortie
                self._tampon, self._dans_think = self._tampon[fin + 8:], False
            else:
                debut = self._tampon.find("<think>")
                if debut >= 0:
                    sortie += self._tampon[:debut]
                    self._tampon, self._dans_think = self._tampon[debut + 7:], True
                    continue
                # on garde la fin si elle peut être le début d'une balise « <think> »
                if "</think>" in self._tampon:     # réflexion sans balise d'ouverture : modèle « qui pense toujours »
                    _noter_pense_toujours(self._modele)
                    self._tampon = self._tampon.rsplit("</think>", 1)[1]
                garde = next((k for k in range(min(7, len(self._tampon)), 0, -1)
                              if "<think>".startswith(self._tampon[-k:]) or "</think>".startswith(self._tampon[-k:])), 0)
                sortie += self._tampon[:len(self._tampon) - garde]
                self._tampon = self._tampon[len(self._tampon) - garde:]
                return sortie

    def close(self):
        try:
            self._r.close()
        except Exception:
            pass


# ------------------------------------------------------------------ sonde du modèle (préchargement)
def part_gpu(modele: str = "") -> int:
    """Part du modèle chargée sur la carte graphique (0-100), ou -1 s'il n'est pas chargé."""
    modele = modele or modele_local()
    try:
        for m in _http.get(url() + "/api/ps", timeout=2).json().get("models") or []:
            if m.get("name") in (modele, modele + ":latest") or m.get("model") in (modele, modele + ":latest"):
                taille, vram = m.get("size") or 0, m.get("size_vram") or 0
                return int(round(100 * vram / taille)) if taille else -1
    except Exception:
        pass
    return -1


def sonder(modele: str = "") -> dict:
    """Charge le modèle en mémoire (le premier appel est lent : 10 à 90 s) et l'examine :
    réfléchit-il toujours ? tient-il entièrement sur la carte graphique ?"""
    modele = modele or modele_local()
    debut = time.time()
    profil = _profils.setdefault(modele, {})
    try:
        r = _poster({"model": modele, "stream": False, "think": False, "keep_alive": str(_cfg("ollama_garder_en_memoire", "5m")),
                     "messages": [{"role": "user", "content": "Réponds seulement : OK"}],
                     "options": {"num_ctx": _contexte(), "num_thread": _threads_cpu(), "num_predict": 300}}, False)
        brut = (r.json().get("message") or {}).get("content", "") or ""
        if ("</think>" in brut and "<think>" not in brut.split("</think>")[0]) or \
                ("</think>" not in brut and len(brut) > 200):
            _noter_pense_toujours(modele)
        profil.update(charge_s=round(time.time() - debut, 1), erreur="")
    except Exception as e:
        profil.update(erreur=str(e)[:160])
    profil["gpu_pct"] = part_gpu(modele)
    profil["t"] = time.time()
    return dict(profil)


def profil(modele: str = "") -> dict:
    modele = modele or modele_local()
    p = dict(_profils.get(modele, {}))
    p["pense_toujours"] = pense_toujours(modele)
    conseils = []
    if p["pense_toujours"]:
        conseils.append(f"Ce modèle réfléchit avant chaque réponse (lent, et peu adapté à la voix). "
                        f"Prends plutôt « {MODELE_CONSEILLE} ».")
    gpu = p.get("gpu_pct", -1)
    if 0 <= gpu < 100:
        plus_petit = MODELE_CONSEILLE if modele != MODELE_CONSEILLE else MODELE_PLUS_PETIT
        conseils.append(f"Seulement {gpu} % du modèle tient sur la carte graphique : le reste tourne sur le processeur, "
                        f"beaucoup plus lentement. Prends un modèle plus petit (« {plus_petit} ») "
                        f"ou baisse « ollama_contexte » (actuellement {_contexte()}).")
    p["conseils"] = conseils
    return p


def _prechauffer():
    time.sleep(12)                                   # laisse HAPPY finir de démarrer
    try:
        if etat(frais=True)["ok"] and etat()["modele_present"]:
            p = sonder()
            if _core:
                _core.logger.info("Modèle local préchargé : %s", p)
    except Exception:
        pass


# ------------------------------------------------------------------ téléchargement du modèle
_telechargement = {"en_cours": False, "pourcent": 0, "message": "", "modele": ""}


def telecharger_modele(modele: str = "") -> dict:
    """Lance `ollama pull` (en arrière-plan) ; l'avancement est dans etat_telechargement()."""
    modele = (modele or modele_local()).strip()
    if not re.fullmatch(r"[A-Za-z0-9._\-/]+(:[A-Za-z0-9._\-]+)?", modele):
        return {"ok": False, "message": "Nom de modèle invalide."}
    if _telechargement["en_cours"]:
        return {"ok": False, "message": "Un téléchargement est déjà en cours."}
    if not etat(frais=True)["ok"]:
        return {"ok": False, "message": "Ollama n'est pas lancé : installe-le depuis ollama.com, puis relance."}

    def tache():
        _telechargement.update(en_cours=True, pourcent=0, message="Démarrage…", modele=modele)
        try:
            with _http.post(url() + "/api/pull", json={"model": modele, "stream": True}, stream=True, timeout=(5, 600)) as r:
                for ligne in r.iter_lines():
                    if not ligne:
                        continue
                    d = json.loads(ligne)
                    if d.get("error"):
                        raise RuntimeError(d["error"])
                    total, fait = d.get("total"), d.get("completed")
                    if total and fait:
                        _telechargement["pourcent"] = int(fait * 100 / total)
                    _telechargement["message"] = str(d.get("status", ""))[:80]
            _telechargement.update(message="Modèle prêt. Chargement en mémoire…", pourcent=100)
            etat(frais=True)
            sonder(modele)
            _telechargement["message"] = "Modèle prêt."
        except Exception as e:
            _telechargement["message"] = f"Échec : {happy_pannes.raison(e, local=True)}"
        finally:
            _telechargement["en_cours"] = False

    threading.Thread(target=tache, daemon=True, name="jarvis-ollama-pull").start()
    return {"ok": True, "message": f"Téléchargement de {modele}…"}


def etat_telechargement() -> dict:
    return dict(_telechargement)


# ------------------------------------------------------------------ routeur
# Signaux en français (même principe que learning/routing/complexity.py d'OpenJarvis).
_RE_CODE = re.compile(r"```|\bdef |\bclass |\bimport |\bfunction\b|=>|#include|\{\s*\}|;\s*$|\bsql\b|\bregex\b|\bscript\b|\bcode\b|\bbug\b|\bpython\b|\bjavascript\b", re.I | re.M)
_RE_RAISONNEMENT = re.compile(
    r"\bexplique|\bpourquoi\b|\bcomment (?:ça|ca) (?:marche|fonctionne)|\bcompar|\banalys|\bavantages?\b|\binconv[ée]nients?\b|"
    r"\bdiff[ée]rence|\br[ée]sume|\bsynth[èe]se|\br[ée]dige|\b[ée]cris(?:-moi)? (?:un|une|des)\b|\btradui|\bcorrige|\bd[ée]montre|"
    r"\bstrat[ée]gie|\bconseill?e|\baide-moi [àa]|\bplan (?:de|pour)|\b[ée]value|\bargument|\bdisserta|\bexercice|\bprobl[èe]me",
    re.I)
_RE_SAVOIR = re.compile(
    r"\bqui (?:est|était|a)\b|\bqu.est-ce qu|\bc.est quoi\b|\bd[ée]finition|\bhistoire d|\bactualit|\bderni[èe]re?s?\b|\br[ée]cent|"
    r"\bprix\b|\bco[ûu]te\b|\bcherche|\btrouve(?:-moi)?\b|\bsource|\bstatistique|\ben quelle ann[ée]e|\bcombien (?:de|d')", re.I)
_RE_ETAPES = re.compile(r"\b(?:puis|ensuite|et aussi|apr[èe]s (?:ça|ca|cela)|d.abord|enfin|en plus)\b", re.I)
_RE_SIMPLE = re.compile(
    r"^\W*(?:merci|bonjour|bonsoir|salut|coucou|ok|d.accord|oui|non|super|parfait|top|cool|ça va|ca va)\b|"
    r"\b(?:allume|[ée]teins|ouvre|ferme|lance|mets|monte|baisse|coupe|r[èe]gle|active|d[ée]sactive|minuteur|rappelle|"
    r"quelle heure|quel jour|m[ée]t[ée]o|volume|luminosit|batterie|pause|suivant|joue|note que|ajoute)\b", re.I)
_RE_SUITE = re.compile(r"^\W*(?:et |mais |pourquoi|du coup|alors|ok mais|et si|tu peux d[ée]velopper|continue|plus de d[ée]tails)", re.I)
_dernier = {"t": 0.0, "moteur": "groq"}

# ---- Routeur qui APPREND de tes réactions (idée « Learning » d'OpenJarvis) ----
# Après une réponse LOCALE : « non c'est faux », la même question reposée, ou une réponse
# vide = échec pour cette famille de demandes ; « merci », « parfait » = réussite ; passer à
# autre chose = demi-réussite. Une famille qui échoue souvent part ensuite sur Groq.
_RE_NEGATIF = re.compile(
    r"^\W*(?:non\W+)?(?:c.est faux|faux\b|n.importe quoi|tu te trompes|t.as tort|tu as tort|pas du tout|"
    r"ce n.est pas (?:[çc]a|vrai|juste)|c.est pas (?:[çc]a|vrai|juste)|mauvaise r[ée]ponse|r[ée]ponse fausse|"
    r"absolument pas|tu dis n.importe quoi|[çc]a n.a (?:aucun|pas de) sens|n.importe nawak|tu racontes)", re.I)
_RE_POSITIF = re.compile(
    r"^\W*(?:merci|parfait|super|g[ée]nial|top|exact|exactement|nickel|bien vu|impeccable|"
    r"c.est (?:[çc]a|juste|bon|vrai)|bonne r[ée]ponse|tr[èe]s bien)\b", re.I)
_RE_FORCER_GROQ = re.compile(
    r"r[ée]fl[ée]chis (?:mieux|bien|plus)|demande [àa] groq|utilise (?:le gros|groq|le meilleur)|"
    r"r[ée]ponds mieux|plus en d[ée]tail|sois plus pr[ée]cis|v[ée]rifie (?:[çc]a|bien)", re.I)
_RE_MAILS = re.compile(r"\b(?:e-?mails?|mails?|courriels?|gmail|bo[iî]te de r[ée]ception)\b", re.I)
# Le modèle local annonce une action (« je vais chercher… ») sans appeler d'outil : promesse vide.
_RE_PROMESSE = re.compile(
    r"\bje (?:vais|m'en vais|vous|te)? ?(?:chercher|v[ée]rifier|regarder|consulter|lire|lancer|ouvrir|ajouter|"
    r"programmer|r[ée]gler|mettre|envoyer|cr[ée]er|noter)\b|\bje (?:cherche|v[ée]rifie|regarde|consulte|lance|ouvre|"
    r"programme|r[ée]gle|note)\b|\bje les lis\b|\bun instant\b|\bpatientez\b", re.I)


def promesse_sans_action(texte: str) -> bool:
    """Réponse courte qui promet une action jamais faite (aucun outil appelé)."""
    t = (texte or "").strip()
    return 0 < len(t) < 300 and bool(_RE_PROMESSE.search(t))


_FAMILLES = (
    ("mails", _RE_MAILS),
    ("conversation", re.compile(r"^\W*(?:[çc]a va|bonjour|bonsoir|salut|coucou|merci|qui es[- ]tu)", re.I)),
    ("heure_date", re.compile(r"\bheure\b|\bdate\b|quel jour|jour sommes", re.I)),
    ("meteo", re.compile(r"m[ée]t[ée]o|pluie|pleuv|temps qu.il|temp[ée]rature|neige|soleil", re.I)),
    ("maison", re.compile(r"lumi[èe]re|lampe|chauffage|volet|store|prise|thermostat|maison", re.I)),
    ("minuteur", re.compile(r"minuteur|rappelle|alarme|chrono", re.I)),
    ("medias", re.compile(r"musique|volume|\bson\b|pause|chanson|spotify|morceau", re.I)),
    ("applis", re.compile(r"\b(?:ouvre|lance|ferme|quitte)\b|application|logiciel|site", re.I)),
    ("calcul", re.compile(r"\d\s*[-+*/x×÷]\s*\d|calcul|combien font|convertis|pourcentage|devise", re.I)),
    ("agenda", re.compile(r"agenda|rendez|r[ée]union|t[âa]che|\bnote\b|planning", re.I)),
    ("code", _RE_CODE),
    ("culture", _RE_SAVOIR),
    ("explication", _RE_RAISONNEMENT),
)
_tour = {"t": 0.0, "famille": "", "moteur": "", "question": "", "correction": False}
_appris = None
_verrou_appris = threading.Lock()
PLAFOND_APPRIS = 20.0          # au-delà, les anciens résultats pèsent moins (on peut réapprendre)


def famille(texte: str) -> str:
    for nom_f, motif in _FAMILLES:
        if motif.search(texte or ""):
            return nom_f
    return "autre"


def _chemin_appris() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, "routeur_appris.json")


def _charger_appris() -> dict:
    global _appris
    if _appris is None:
        try:
            _appris = {k: {"ok": float(v.get("ok", 0)), "ko": float(v.get("ko", 0))}
                       for k, v in happy_disque.lire_json(_chemin_appris(), {}, dict, en_memoire=True).items() if isinstance(v, dict)}
        except (TypeError, ValueError):
            _appris = {}
    return _appris


def _noter(fam: str, resultat: str, poids: float = 1.0):
    global _appris
    with _verrou_appris:
        if _appris is not None and happy_disque.a_relire(_chemin_appris()):
            _appris = None                               # illisible la première fois : on relit avant d'écrire
        d = _charger_appris().setdefault(fam, {"ok": 0.0, "ko": 0.0})
        d[resultat] = d.get(resultat, 0.0) + poids
        total = d["ok"] + d["ko"]
        if total > PLAFOND_APPRIS:                       # on « oublie » doucement le passé
            d["ok"], d["ko"] = d["ok"] * PLAFOND_APPRIS / total, d["ko"] * PLAFOND_APPRIS / total
        try:
            _core._ecrire_json_atomique(_chemin_appris(), _appris)
        except Exception as e:
            _core.logger.warning("L'apprentissage du modèle local n'a pas été enregistré : %s", e)
    if _core:
        _core.logger.info("Routeur : %s pour « %s » (local %s/%s).", resultat, fam,
                          round(d["ok"], 1), round(d["ko"], 1))


def _semblable(a: str, b: str) -> float:
    import difflib
    a, b = re.sub(r"\W+", " ", (a or "").lower()).strip(), re.sub(r"\W+", " ", (b or "").lower()).strip()
    return difflib.SequenceMatcher(None, a, b).ratio() if a and b else 0.0


def observer(question: str):
    """À appeler au début de chaque demande : juge la réponse LOCALE précédente
    d'après ta réaction. Renvoie "ko", "ok", "ok_implicite" ou None."""
    t = _tour
    if not t["t"] or t["moteur"] != "local" or time.time() - t["t"] > 180:
        return None
    t["t"] = 0.0                                         # une réaction par réponse
    if _RE_NEGATIF.search(question or "") or (len(question or "") > 8 and _semblable(question, t["question"]) >= 0.8):
        _noter(t["famille"], "ko")
        t["correction"] = True                           # cette demande-ci part sur Groq
        return "ko"
    if _RE_POSITIF.search(question or ""):
        _noter(t["famille"], "ok")
        return "ok"
    _noter(t["famille"], "ok", 0.5)
    return "ok_implicite"


def noter_reponse_vide():
    """Le modèle local n'a rien conclu (Groq a dû reprendre) : échec pour cette famille."""
    if _tour["famille"]:
        _noter(_tour["famille"], "ko")
        _tour.update(t=0.0, moteur="groq")


def ajustement_appris(fam: str, score: float, seuil: float):
    """(nouveau score, explication ou "")."""
    d = _charger_appris().get(fam)
    if not d:
        return score, ""
    ok, ko = d.get("ok", 0.0), d.get("ko", 0.0)
    if ko >= 2 and ko / max(0.1, ok + ko) >= 0.34:
        return score + 0.4, f"appris : le local se trompe souvent sur « {fam} »"
    if ok >= 5 and ko < 0.5 and score <= seuil + 0.15:
        return score - 0.15, f"appris : le local réussit bien « {fam} »"
    return score, ""


def apprentissage() -> list:
    """Pour Réglages : [{"famille", "ok", "ko", "verdict"}]."""
    sortie = []
    for fam, d in sorted(_charger_appris().items()):
        ok, ko = d.get("ok", 0.0), d.get("ko", 0.0)
        verdict = ("Groq" if ko >= 2 and ko / max(0.1, ok + ko) >= 0.34 else
                   "local" if ok >= 5 and ko < 0.5 else "à l'essai")
        sortie.append({"famille": fam, "ok": round(ok, 1), "ko": round(ko, 1), "verdict": verdict})
    return sortie


def oublier_apprentissage():
    global _appris
    with _verrou_appris:
        _appris = {}
        happy_disque.effacer(_chemin_appris())


def score_complexite(texte: str) -> tuple:
    """(score 0..1, signaux) : 0 = trivial (local), 1 = difficile (Groq)."""
    t = (texte or "").strip()
    signaux = {}
    n = len(t)
    score = 0.0 if n < 40 else 0.15 if n < 120 else 0.3 if n < 300 else 0.45
    if _RE_CODE.search(t):
        score += 0.5; signaux["code"] = True
    if _RE_RAISONNEMENT.search(t):
        score += 0.35; signaux["raisonnement"] = True
    if _RE_SAVOIR.search(t):
        score += 0.4; signaux["connaissances"] = True     # un petit modèle invente plus volontiers
    etapes = len(_RE_ETAPES.findall(t))
    if etapes:
        score += min(0.3, 0.15 * etapes); signaux["etapes"] = etapes
    if t.count("?") > 1:
        score += 0.1
    if _RE_SIMPLE.search(t):
        score -= 0.25; signaux["commande_simple"] = True
    return max(0.0, min(1.0, round(score, 2))), signaux


def choisir(texte: str, images: bool = False) -> tuple:
    """(identifiant du modèle à utiliser, raison). Appelé une fois par demande."""
    groq = bool(_core and getattr(_core, "client_ia", None))
    local = etat()["ok"] and etat()["modele_present"]
    m = mode()
    if not local:
        return _core.MODELE_IA, ("Ollama indisponible" if m != "groq" else "réglage : toujours en ligne")
    pg = getattr(_core, "_passerelle", None)
    if not groq:
        if pg is not None and pg.pret() and m != "local" and _cfg("passerelle_local_en_dernier", True):
            if pg.utilisables():
                return _core._secours.nom(), "pas de clé Groq : services en ligne de la passerelle"
        return nom(), "pas de clé Groq : tout en local"
    if images:
        return _core.MODELE_IA, "image : le modèle en ligne voit"
    if m == "local":
        return nom(), "réglage : toujours en local"
    if m == "groq":
        return _core.MODELE_IA, "réglage : toujours en ligne"
    if pense_toujours(modele_local()):
        # modèle qui réfléchit avant chaque phrase : trop lent pour une conversation
        return _core.MODELE_IA, f"modèle local trop lent (il réfléchit toujours) : prends {MODELE_CONSEILLE}"
    if m == "auto" and _cfg("passerelle_local_en_dernier", True) and pg is not None and pg.pret():
        # 7.1 : dès qu'un service de la passerelle est connecté, les services EN LIGNE d'abord ; le PC (Ollama, gourmand en processeur) seulement quand ils sont tous en pause.
        if hasattr(_core, "groq_sature") and _core.groq_sature():
            if pg is not None and pg.utilisables():
                return _core._secours.nom(), "Groq saturé : services en ligne de la passerelle"
            return nom(), "Groq saturé, services en ligne en pause : le PC prend le relais"
        return _core.MODELE_IA, "services en ligne d'abord (le PC en dernier recours)"
    if hasattr(_core, "groq_sature") and _core.groq_sature():
        if getattr(_core, "secours_pret", lambda: False)() and score_complexite(texte)[0] >= float(_cfg("routeur_seuil", 0.3) or 0.3):
            return _core._secours.nom(), "Groq saturé : cerveau de secours (demande difficile)"
        return nom(), "Groq saturé : réponse locale"
    eco = economie_quota()
    if eco["niveau"] == "reserve":
        return nom(), f"quota Groq du jour presque épuisé ({eco['pourcent']} %) : réponse locale"
    fam = famille(texte)
    if _tour.get("correction"):
        _tour["correction"] = False
        _tour.update(t=time.time(), famille=fam, moteur="groq", question=texte or "")
        return _core.MODELE_IA, "correction demandée : Groq reprend"
    if _RE_FORCER_GROQ.search(texte or ""):
        _tour.update(t=time.time(), famille=fam, moteur="groq", question=texte or "")
        return _core.MODELE_IA, "réponse plus poussée demandée"
    if fam == "mails":
        # lire / chercher des mails = enchaîner des outils : le petit modèle local s'y perd
        _dernier.update(t=time.time(), moteur="groq")
        _tour.update(t=time.time(), famille=fam, moteur="groq", question=texte or "")
        return _core.MODELE_IA, "mails : outils Gmail (modèle en ligne)"
    score, signaux = score_complexite(texte)
    seuil = float(_cfg("routeur_seuil", 0.3) or 0.3)
    score, raison_appris = ajustement_appris(fam, score, seuil)
    if eco["niveau"] == "econome":
        seuil = max(seuil, 0.6)          # au-delà de 70 % du quota du jour : davantage de demandes en local
    # « et le deuxième ? » juste après une réponse en ligne : on garde le même moteur (même niveau de réponse)
    if _RE_SUITE.search(texte or "") and len(texte or "") < 80 and time.time() - _dernier["t"] < 180:
        moteur = _dernier["moteur"]
        raison = f"suite de la conversation ({moteur})"
    elif score <= seuil:
        moteur, raison = "local", f"simple (score {round(score, 2)})"
    else:
        moteur, raison = "groq", f"complexe (score {round(score, 2)} : {', '.join(signaux) or 'longueur'})"
    if raison_appris:
        raison += f" ; {raison_appris}"
    _dernier.update(t=time.time(), moteur=moteur)
    _tour.update(t=time.time(), famille=fam, moteur=moteur, question=texte or "")
    return (nom() if moteur == "local" else _core.MODELE_IA), raison


# ------------------------------------------------------------------ quota JOURNALIER de Groq
def groq_jetons_24h() -> int:
    """Jetons consommés chez Groq sur les dernières 24 h (journal des traces)."""
    limite = time.time() - 86400
    total = 0
    try:
        with open(_chemin_traces(), "r", encoding="utf-8") as f:
            for l in f:
                try:
                    d = json.loads(l)
                except ValueError:
                    continue
                if d.get("moteur") == "groq" and d.get("ok") and d.get("t", 0) >= limite:
                    total += int(d.get("jetons", 0) or 0)
    except OSError:
        pass
    # Groq nous a donné son propre décompte récemment (« Used 499120 ») : il fait foi
    constate = _cfg("groq_jour_constate", None)
    if isinstance(constate, dict) and time.time() - float(constate.get("t", 0)) < 3600:
        total = max(total, int(constate.get("utilise", 0) or 0))
    return total


def economie_quota() -> dict:
    """normal | econome (≥ 70 % du quota du jour : plus de local) | reserve (≥ 90 % :
    Groq gardé pour ce que le PC ne sait pas faire). Sans limite connue : normal."""
    try:
        limite = int(_cfg("groq_jetons_jour", 0) or 0)
    except (TypeError, ValueError):
        limite = 0
    if limite <= 0:
        return {"niveau": "normal", "pourcent": None, "utilise": None, "limite": None}
    utilise = groq_jetons_24h()
    pct = int(round(100 * utilise / limite))
    niveau = "reserve" if pct >= 90 else "econome" if pct >= 70 else "normal"
    return {"niveau": niveau, "pourcent": pct, "utilise": utilise, "limite": limite}


# ------------------------------------------------------------------ journal (« traces »)
def _chemin_traces() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, "traces_ia.jsonl")


def tracer(modele: str, description: str, debut: float, usage=None, ok: bool = True, raison: str = "", erreur: str = ""):
    """Une ligne par appel IA : sert au tableau de bord (part locale, jetons, délais)."""
    if not _core:
        return
    total = int(getattr(usage, "total_tokens", 0) or 0) if usage is not None else 0
    moteur = "local" if est_local(modele) else "secours" if str(modele).startswith("secours:") else "groq"
    ligne = {"t": round(time.time(), 1), "moteur": moteur,
             "modele": modele[len(PREFIXE):] if est_local(modele) else modele, "usage": description[:60],
             "ms": int((time.time() - debut) * 1000), "jetons": total, "ok": ok}
    if raison:
        ligne["raison"] = raison[:80]
    if erreur:
        ligne["erreur"] = erreur[:120]
    try:
        with _traces_verrou:
            chemin = _chemin_traces()
            with open(chemin, "a", encoding="utf-8") as f:
                f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
            if os.path.getsize(chemin) > 3_000_000:            # on garde les ~15 000 dernières lignes
                with open(chemin, "r", encoding="utf-8") as f:
                    lignes = f.readlines()[-15000:]
                with open(chemin, "w", encoding="utf-8") as f:
                    f.writelines(lignes)
    except Exception:
        pass


def statistiques(jours: int = 7) -> dict:
    """Résumé des traces : part locale, jetons Groq, délais moyens, erreurs."""
    limite = time.time() - jours * 86400
    lignes = []
    try:
        with open(_chemin_traces(), "r", encoding="utf-8") as f:
            for l in f:
                try:
                    d = json.loads(l)
                except ValueError:
                    continue
                if d.get("t", 0) >= limite:
                    lignes.append(d)
    except OSError:
        pass
    aujourd_hui = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))

    def resume(sous):
        ok = [d for d in sous if d.get("ok")]
        # délai « typique » : médiane des 30 derniers appels réussis (une moyenne sur 7 jours
        # gardait la trace d'anciens essais très lents, ou du premier chargement du modèle)
        recents = sorted(d.get("ms", 0) for d in ok[-30:])
        return {"appels": len(sous), "erreurs": len(sous) - len(ok),
                "jetons": sum(d.get("jetons", 0) for d in ok),
                "ms_moyen": recents[len(recents) // 2] if recents else 0}
    loc = [d for d in lignes if d.get("moteur") == "local"]
    grq = [d for d in lignes if d.get("moteur") == "groq"]
    sec = [d for d in lignes if d.get("moteur") == "secours"]
    total_ok = len([d for d in lignes if d.get("ok")])
    return {"jours": jours, "local": resume(loc), "groq": resume(grq), "secours": resume(sec),
            "part_locale": round(100 * len([d for d in loc if d.get("ok")]) / total_ok) if total_ok else 0,
            "groq_jetons_aujourdhui": sum(d.get("jetons", 0) for d in grq if d.get("ok") and d.get("t", 0) >= aujourd_hui),
            "local_jetons_aujourdhui": sum(d.get("jetons", 0) for d in loc if d.get("ok") and d.get("t", 0) >= aujourd_hui)}


def enregistrer(core):
    global _core
    _core = core
    for cle, val in (("moteur_ia", "auto"), ("modele_local", MODELE_CONSEILLE), ("ollama_url", "http://127.0.0.1:11434"),
                     ("modele_vision_local", MODELE_VISION_CONSEILLE),
                     ("routeur_seuil", 0.3), ("ollama_contexte", 4096), ("ollama_threads", None),
                     ("ollama_precharger", False)):
        core.CONFIG.setdefault(cle, val)
    # La version précédente mettait deux threads par défaut : sur un petit
    # processeur, cela pouvait saturer deux cœurs pendant chaque réponse.
    # 2 était la valeur par défaut du précédent correctif ; on la ramène à 1.
    if core.CONFIG.get("ollama_threads") in (None, 2):
        core.CONFIG["ollama_threads"] = 1
    # 4.0 réglait 8 192 : trop pour une carte graphique de 4 Go (le modèle débordait sur le processeur)
    if core.CONFIG.get("ollama_contexte_v") != 2:
        if core.CONFIG.get("ollama_contexte") == 8192:
            core.CONFIG["ollama_contexte"] = 4096
        core.CONFIG["ollama_contexte_v"] = 2
    # Évite de charger un grand modèle sur le CPU au démarrage si le cerveau
    # local n'est pas utilisé. Le préchargement reste activable dans config.json.
    if core.CONFIG.get("ollama_precharger", False):
        threading.Thread(target=_prechauffer, daemon=True, name="jarvis-ollama-prechauffage").start()

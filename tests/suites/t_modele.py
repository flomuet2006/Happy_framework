import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
import sys, os, json, time
os.environ["HOME"] = os.path.abspath("home_mo_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import numpy as np
import happy as j
M = j._modele
j._prononcer = lambda a: None
L = j._local_lecteur
print("module branché :", M is not None, "| intercepteur :", M.intercepter in j.INTERCEPTEURS_QUESTION, "| mode par défaut :", M.mode())

print("=== 1) le carnet (vrais crochets de HAPPY)")
def echange(q, outil=None, args=None, resultat="", reponse="D'accord.", prof="openai/gpt-oss-120b"):
    L.debut_echange = time.time(); L.modele_tour = prof; L.par_modele = False
    if outil:
        M.noter_outil(outil, args or {}, resultat, True, 5)
    M.noter_echange(q, reponse)
for n, lib in ((10, "pâtes"), (25, "thé"), (5, "riz"), (40, "four")):
    echange(f"mets un minuteur de {n} minutes pour {lib}", "lancer_minuteur", {"minutes": n, "libelle": lib}, f"Minuteur de {n} minutes lancé : {lib}.")
echange("quel temps fait-il à Nice", "obtenir_meteo", {"ville": "Nice"}, '{"temp": 18}', "Il fait 18 degrés à Nice.")
echange("raconte-moi une blague", reponse="Pourquoi les plongeurs plongent-ils en arrière ? Sinon ils tombent dans le bateau.")
echange("envoie un mail à paul@exemple.fr", "envoyer_mail", {"a": "paul@exemple.fr"}, "Mail envoyé.")
echange("mon mot de passe wifi est truc1234", reponse="Noté.")
echange("mets un minuteur de 3 minutes", "lancer_minuteur", {"minutes": 3}, "ok", prof="qwen2.5:3b")
echange("appelle le 06 12 34 56 78 demain", reponse="Je ne peux pas appeler, mais je peux te le rappeler.")
echange("minuteur 99 minutes pizza", "lancer_minuteur", {"minutes": 9, "libelle": "pizza"}, "Minuteur de 9 minutes lancé : pizza.")
echange("non c'est 99 minutes")
c = M.carnet()
print("  échanges gardés :", len(c), "| questions :", [e["q"] for e in c])
print("  mail / mot de passe / modèle local exclus :", not any("mail" in e["q"] or "passe" in e["q"] or e["prof"] == "qwen2.5:3b" for e in c))
print("  numéro masqué :", [e["q"] for e in c if "appelle" in e["q"]])
print("  réponse gardée en entier :", any(e["reponse"].startswith("Pourquoi les plongeurs") and e["reponse"].endswith("bateau.") for e in c))
print("  masquage :", M.masquer("écris à jean.dupont@exemple.fr ou au +33 6 12 34 56 78, compte FR76 3000 6000 0112 3456 7890 189, lien https://a.fr/x?jeton=abc"))

print("=== 2) exemples, examen, recopie")
ex = M.exemples()
for e in ex:
    print(f"  {e['x']!r:45} -> {e['y']}" + ("   [examen]" if e["examen"] else ""))
print("  la répartition examen ne dépend que de la question :", M._a_l_examen("météo à brest") == M._a_l_examen("météo à brest"))
print("  paramètres recopiés appris :", {k: sorted(v) for k, v in M.arguments_recopies().items()})
print("  outils qui répondent par une phrase :", sorted(M.outils_autonomes()))
for v, q in ((1, "minuteur de 17 minutes"), (17, "minuteur de 17 minutes"), (5, "2,5 minutes"), (30, "volume à 30 %"), ("nice", "météo à nice")):
    print(f"  {v!r} présent dans {q!r} : {M._present(v, q)}")
print("  hallucination refusée :", not M.recopie_fidele("minuteur 5 minutes pâtes", "lancer_minuteur", {"minutes": 5, "libelle": "riz"}))
aug = M.augmenter(ex, fois=2)
print("  augmentation :", len(aug), "variantes, aucune question d'examen :", not any(a["x"] in {e["x"] for e in ex if e["examen"]} for a in aug))
for a in aug[:3]:
    print(f"    {a['x']!r} -> {a['y']}")

print("=== 3) inférence numpy (poids aléatoires) : cache des clés/valeurs exact")
V = len(M.VOCAB) + 4 + 2; D, H, NL, CTX = 32, 4, 2, 64
rng = np.random.default_rng(0)
P = {"tok.weight": rng.normal(0, 0.3, (V, D)), "pos.weight": rng.normal(0, 0.3, (CTX, D)), "ln.weight": np.ones(D), "ln.bias": np.zeros(D)}
for i in range(NL):
    b = f"blocs.{i}."
    P.update({b + "ln1.weight": np.ones(D), b + "ln1.bias": np.zeros(D), b + "ln2.weight": np.ones(D), b + "ln2.bias": np.zeros(D),
              b + "qkv.weight": rng.normal(0, 0.2, (3 * D, D)), b + "qkv.bias": np.zeros(3 * D),
              b + "proj.weight": rng.normal(0, 0.2, (D, D)), b + "proj.bias": np.zeros(D),
              b + "fc1.weight": rng.normal(0, 0.2, (4 * D, D)), b + "fc1.bias": np.zeros(4 * D),
              b + "fc2.weight": rng.normal(0, 0.2, (D, 4 * D)), b + "fc2.bias": np.zeros(D)})
dv = os.path.join(os.environ["HOME"], "v_test"); os.makedirs(dv)
np.savez(os.path.join(dv, "poids.npz"), **P)
json.dump({"vocab": M.VOCAB, "outils": ["aucun", "lancer_minuteur"], "contexte": CTX, "dim": D, "couches": NL, "tetes": H},
          open(os.path.join(dv, "modele.json"), "w"))
m = M.Modele(dv)
ids = m.coder("minuteur 5 min") + [M.SEP]
cache = [None] * NL
pas_a_pas = [m._pas(ids, 0, cache)]
for t in (10, 20, 30):
    pas_a_pas.append(m._pas([t], len(ids) + len(pas_a_pas) - 1, cache))
complet = [m._pas((ids + [10, 20, 30])[:k], 0, [None] * NL) for k in range(len(ids), len(ids) + 4)]
print("  logits identiques avec et sans cache :", all(np.allclose(a, b, atol=1e-4) for a, b in zip(pas_a_pas, complet)))
s1, c1 = m.generer("minuteur 5 min", 20); s2, c2 = m.generer("minuteur 5 min", 20)
print("  génération déterministe :", s1 == s2 and c1 == c2, "| confiance entre 0 et 1 :", 0 <= c1 <= 1)

print("=== 4) observation et action (prédictions imposées)")
vrai_predire = M.predire
def imposer(sortie, conf=0.99):
    M.predire = lambda q, modele=None: {**{"sortie": sortie, "confiance": conf, "outil": "", "arguments": {}},
                                       **({"outil": sortie.split(" ")[0], "arguments": json.loads(sortie.partition(" ")[2] or "{}")}
                                          if sortie != "aucun" else {})}
imposer('lancer_minuteur {"libelle":"thé","minutes":7}')
q = "mets un minuteur de 7 minutes pour thé"
print("  observation -> rien exécuté :", M.intercepter(q) is None, "| prédiction gardée :", bool(L.prediction_modele))
echange(q, "lancer_minuteur", {"minutes": 7, "libelle": "thé"}, "Minuteur de 7 minutes lancé : thé.")
print("  comparée à la réponse de l'API :", M.fiabilite())
j.CONFIG["modele_mode"] = "actif"
print("  actif mais pas encore assez observé -> API :", M.intercepter(q) is None, "|", M.pret_pour_agir())
d = M._lire_etat(); d["observation"] += [[1, 1]] * 25; M._ecrire_etat(d)
j.historique_conversation.clear()
r = M.intercepter(q)
print("  actif et fiable -> exécuté par MON modèle :", r, "| par_modele :", L.par_modele)
print("  le minuteur tourne vraiment :", "thé" in str(j.OUTILS_DISPONIBLES["lister_minuteurs"]()))
L.modele_tour = "openai/gpt-oss-120b"; n_avant = len(M.carnet()); M.noter_echange(q, r)
print("  sa propre réponse n'entre pas au carnet :", len(M.carnet()) == n_avant)
M.intercepter("non c'est pas ça")
print("  correction juste après -> erreur comptée :", M._lire_etat()["actions"])
imposer('lancer_minuteur {"libelle":"riz","minutes":7}')
print("  valeur inventée (riz) -> API :", M.intercepter(q) is None)
imposer('lancer_minuteur {"libelle":"thé","minutes":7}', 0.6)
print("  confiance sous le seuil -> API :", M.intercepter(q) is None)
imposer('envoyer_mail {"a":"x"}')
print("  outil sensible -> API :", M.intercepter("envoie un mail") is None)
imposer('lancer_minuteur {"inventé":1}')
print("  paramètre inventé -> API :", M.intercepter("minuteur") is None)
imposer("aucun")
print("  conversation -> API :", M.intercepter("raconte-moi une blague") is None)
imposer('lancer_minuteur {"libelle":"thé","minutes":7}')
j.historique_conversation.append({"role": "assistant", "content": "Lequel faut-il annuler ?"})
print("  HAPPY vient de poser une question -> API :", M.intercepter(q) is None)
j.historique_conversation.clear()
j.CONFIG["modele_mode"] = "off"
print("  désactivé -> rien :", M.intercepter(q) is None and L.prediction_modele is None)
M.predire = vrai_predire

print("=== 5) état et réglages")
e = M.etat()
print("  clés :", sorted(k for k in e if k != "ollama"))
print("  carnet :", e["carnet"], "| modèle :", e["modele"], "| installation prête :", e["installation"]["prete"])
print("  entraîner sans environnement :", M.entrainer()["message"])
M.regler("mode", "observation"); M.regler("seuil", 2); M.regler("heure", 30)
print("  réglages bornés :", j.CONFIG["modele_mode"], j.CONFIG["modele_seuil"], j.CONFIG["modele_heure"])

print("=== 6) carnet en cache (plus relu à chaque question)")
lectures = []
_open = open
import builtins
def _open_compte(f, *a, **k):
    if str(f).endswith("carnet.jsonl") and not a and "mode" not in k:
        lectures.append(1)
    return _open(f, *a, **k)
builtins.open = _open_compte
M.carnet(); n0 = len(lectures)
for _ in range(20):
    M.carnet(); M.arguments_recopies(); M.outils_autonomes()
print("  20 appels de plus -> aucune relecture :", len(lectures) == n0)
echange("mets un minuteur de 8 minutes pour pain", "lancer_minuteur", {"minutes": 8, "libelle": "pain"}, "Minuteur de 8 minutes lancé : pain.")
M.carnet()
print("  nouvel échange -> relu une fois :", len(lectures) == n0 + 1)
builtins.open = _open

print("=== 7) le nom que tu donnes à ton assistant")
j.NOM_ASSISTANT = "Max"
print("  « Max, mets un minuteur » ->", repr(M.normaliser("Max, mets un minuteur")))
print("  « mets un minuteur, hey happy. » ->", repr(M.normaliser("mets un minuteur, happy.")))

print("=== 8) variantes de formulation (politesse, hésitations)")
ex = M.exemples()
af = M.augmenter_formulations(ex)
exam_x = {e["x"] for e in ex if e["examen"]}
print("  variantes :", len(af) > 0, "| aucune n'est une question d'examen :", not any(a["x"] in exam_x for a in af))
print("  cible inchangée :", all(any(a["y"] == e["y"] and a["x"].find(e["x"]) >= 0 for e in ex if not e["examen"]) for a in af))
print("  jamais trop long :", all(len(a["x"]) <= M.QUESTION_MAX for a in af))
print("  exemples :", sorted({a["x"] for a in af if "minuteur de 10" in a["x"]})[:2])

print("=== 9) fiabilité PAR OUTIL")
j.CONFIG["modele_mode"] = "actif"
d = M._lire_etat(); d["observation"] = [[1, 1]] * 30 + [[1, 0, "lancer_minuteur"]] * 3 + [[1, 1, "lancer_minuteur"]]; M._ecrire_etat(d)
print("  fiabilité générale toujours bonne :", M.pret_pour_agir() == "")
print("  outil raté 3 fois sur 4 -> reste à l'API :", M.pret_pour_agir(None, "lancer_minuteur"))
print("  un autre outil n'est pas touché :", M.pret_pour_agir(None, "obtenir_meteo") == "")
imposer('lancer_minuteur {"libelle":"thé","minutes":7}')
j.historique_conversation.clear()
print("  intercepter -> API pour cet outil :", M.intercepter(q) is None)
d = M._lire_etat(); d["observation"] = [[1, 1]] * 30 + [[1, 1, "lancer_minuteur"]] * 5; M._ecrire_etat(d)
print("  outil refiable -> exécuté :", M.intercepter(q) is not None)
M.intercepter("non c'est pas ça")
obs = M._lire_etat()["observation"]
print("  correction attribuée à l'outil :", obs[-3:] == [[1, 0, "lancer_minuteur"]] * 3)
M.predire = vrai_predire
j.CONFIG["modele_mode"] = "observation"

print("=== 10) reprise de l'entraînement (poids de la version en service)")
d = M._lire_etat(); d["actuel"] = "v_test"; M._ecrire_etat(d)
os.makedirs(os.path.join(M.dossier(), "versions"), exist_ok=True)
import shutil as _sh
_sh.copytree(dv, os.path.join(M.dossier(), "versions", "v_test"))
meta = json.load(open(os.path.join(dv, "modele.json"))); meta["outils"] = ["aucun", "lancer_minuteur"]
json.dump(meta, open(os.path.join(M.dossier(), "versions", "v_test", "modele.json"), "w"))
r = M.preparer_reprise("v_test", ["aucun", "lancer_minuteur", "obtenir_meteo"], 128, os.path.join(M.dossier(), "reprise.npz"))
with np.load(r) as z:
    tok = z["tok.weight"]; pos = z["pos.weight"]
base = 4 + len(M.VOCAB)
print("  fichier de reprise créé :", bool(r), "| lignes :", tok.shape[0] == base + 3, pos.shape[0] == 128)
print("  poids de l'outil conservé :", np.allclose(tok[base + 1], P["tok.weight"][base + 1].astype(np.float32)))
print("  nouvel outil = à initialiser (NaN) :", bool(np.isnan(tok[base + 2]).all()), "| positions en plus :", bool(np.isnan(pos[CTX:]).all()) and not np.isnan(pos[:CTX]).any())
r2 = M.preparer_reprise("v_test", ["lancer_minuteur", "aucun"], CTX, os.path.join(M.dossier(), "reprise2.npz"))
with np.load(r2) as z:
    t2 = z["tok.weight"]
print("  outils dans un autre ordre -> ligne retrouvée par NOM :", np.allclose(t2[base], P["tok.weight"][base + 1].astype(np.float32)))
print("  version inconnue -> repart de zéro :", M.preparer_reprise("nope", [], 64, "x.npz") == "" and M.preparer_reprise("", [], 64, "x.npz") == "")

print("=== 11) l'entraînement n'écrase plus ce qui s'est passé pendant ce temps")
class FauxProcessus:
    def __init__(self, cmd, **k):
        self.cmd = cmd
    def communicate(self, timeout=None):
        sortie = self.cmd[self.cmd.index("--sortie") + 1]
        _sh.copytree(dv, sortie)
        d2 = M._lire_etat(); d2["observation"].append([1, 1, "pendant_l_entrainement"]); d2["actions"]["n"] += 7; M._ecrire_etat(d2)
        return json.dumps({"ok": True, "message": "ok", "parametres": 1, "taille": "petit", "appareil": "cpu", "duree_s": 1, "perte": 0.1}), ""
    def poll(self): return 0
M.python_entrainement = lambda: sys.executable
M._script = lambda: "modele_entrainement.py"
vrai_popen = M.subprocess.Popen
M.subprocess.Popen = FauxProcessus
ex_fake = [{"x": f"minuteur {i}", "y": 'lancer_minuteur {"minutes":%d}' % i, "examen": i % 5 == 0} for i in range(30)]
M._entrainer(ex_fake)
M.subprocess.Popen = vrai_popen
e = M._lire_etat()
print("  observation faite pendant l'entraînement conservée :", ["pendant_l_entrainement"] == [o[2] for o in e["observation"] if len(o) > 2 and o[2] == "pendant_l_entrainement"])
print("  actions comptées pendant l'entraînement conservées :", e["actions"]["n"] >= 7)
print("  version promue et historique écrits :", bool(e["actuel"]) and e["historique"][-1]["ok"])

print("=== 12) exemples synthétiques (l'API invente des commandes, le code les vérifie)")
sy = [n for n, _, _ in M.outils_synthetisables()]
print("  outils sans danger seulement :", "lancer_minuteur" in sy, "| aucun outil sensible :", not any(M._JAMAIS.search(n) for n in sy))
outils_sch = {n: p for n, _, p in M.outils_synthetisables()}
ok1 = M.valider_synthetique({"outil": "lancer_minuteur", "q": "Lance un minuteur de 12 minutes pour les œufs", "args": {"minutes": 12, "libelle": "œufs"}}, outils_sch)
print("  exemple valide :", ok1)
print("  valeur non recopiée refusée :", M.valider_synthetique({"outil": "lancer_minuteur", "q": "mets un minuteur de 12 minutes", "args": {"minutes": 15}}, outils_sch) is None)
print("  paramètre inventé refusé :", M.valider_synthetique({"outil": "lancer_minuteur", "q": "minuteur 5 minutes", "args": {"minutes": 5, "volume": 3}}, outils_sch) is None)
print("  mauvais type refusé :", M.valider_synthetique({"outil": "lancer_minuteur", "q": "minuteur cinq minutes", "args": {"minutes": "cinq"}}, outils_sch) is None)
print("  outil inconnu / sensible refusé :", M.valider_synthetique({"outil": "envoyer_mail", "q": "envoie", "args": {}}, outils_sch) is None)
print("  mot de passe refusé :", M.valider_synthetique({"outil": "lancer_minuteur", "q": "minuteur 5 minutes mot de passe", "args": {"minutes": 5}}, outils_sch) is None)
reponses = iter([
    json.dumps({"exemples": [
        {"outil": "lancer_minuteur", "q": "Allez, un minuteur de 30 minutes pour la lessive", "args": {"minutes": 30, "libelle": "lessive"}},
        {"outil": "lancer_minuteur", "q": "minuteur de 7 minutes", "args": {"minutes": 7}},
        {"outil": "lancer_minuteur", "q": "minuteur de 7 minutes", "args": {"minutes": 7}},
        {"outil": "lancer_minuteur", "q": "fais un truc", "args": {"minutes": 99}}]}, ensure_ascii=False),
    "```json\n" + json.dumps({"exemples": [{"q": "Pourquoi le ciel est bleu ?"}, {"q": "Raconte-moi l'histoire de Rome"}]}, ensure_ascii=False) + "\n```",
])
def faux_completion(modele, messages, **k):
    from types import SimpleNamespace as NS
    return NS(choices=[NS(message=NS(content=next(reponses, "{}")))]), modele
vrai_cc, vrai_dispo = j.creer_completion, j.ia_disponible
j.creer_completion, j.ia_disponible = faux_completion, lambda: True
M.outils_synthetisables_vrai = M.outils_synthetisables
M.outils_synthetisables = lambda: [t for t in M.outils_synthetisables_vrai() if t[0] == "lancer_minuteur"]
r = M.generer_synthetique(max_appels=3)
j.creer_completion, j.ia_disponible = vrai_cc, vrai_dispo
M.outils_synthetisables = M.outils_synthetisables_vrai
print("  bilan :", r)
sy_ex = M.synthetiques()
print("  enregistrés :", sorted((e["x"], e["y"]) for e in sy_ex))
ex = M.exemples()
fin_ex = M.exemples_synthetiques(ex)
print("  prêts pour l'entraînement (jamais à l'examen) :", len(fin_ex), all(not e["examen"] for e in fin_ex))
print("  compté dans l'état :", M.etat()["synthetiques"])

print("=== 13) les outils ratés reçoivent plus d'exemples, en premier")
d = M._lire_etat(); d["observation"] = [[1, 1, "obtenir_meteo"]] * 5 + [[1, 0, "lancer_minuteur"]] * 4 + [[1, 1, "lancer_minuteur"]]; M._ecrire_etat(d)
print("  outils faibles :", sorted(M.outils_faibles()))
invites = []
def faux_cc2(modele, messages, **k):
    from types import SimpleNamespace as NS
    invites.append(messages[-1]["content"])
    return NS(choices=[NS(message=NS(content="{}"))]), modele
j.creer_completion, j.ia_disponible = faux_cc2, lambda: True
M.outils_synthetisables = lambda: [t for t in M.outils_synthetisables_vrai() if t[0] in ("obtenir_meteo", "lancer_minuteur")]
M.generer_synthetique(max_appels=1)
j.creer_completion, j.ia_disponible = vrai_cc, vrai_dispo
M.outils_synthetisables = M.outils_synthetisables_vrai
print("  demande faite à l'API :", len(invites), "| l'outil raté est demandé en premier :", bool(invites) and invites[0].index("lancer_minuteur") < invites[0].index("obtenir_meteo")
      if "obtenir_meteo" in (invites[0] if invites else "") else bool(invites) and "lancer_minuteur" in invites[0])
print("  consigne : tournures ambiguës demandées :", bool(invites) and "ambiguës" in invites[0])

print("=== 14) l'agent IA apprend aussi de ses clics ratés")
import happy_cerveau_agent as LA
obs = {"url": "https://exemple.fr/recherche", "titre": "Résultats", "elements": [{"id": 1, "tag": "a", "texte": "Offre spéciale", "href": "https://exemple.fr/x"}]}
mission = "trouve le prix du produit"
fichier = os.path.join(LA._dossier(), "experiences.jsonl")
LA.noter_transition(mission, obs, {"action": "cliquer", "id": 1}, "échec : le clic n'a rien déclenché", obs, [])
LA.noter_transition(mission, obs, {"action": "cliquer", "id": 1}, "échec : timeout", obs, [])
LA.noter_transition(mission, obs, {"action": "defiler"}, "échec : rien", obs, [])
lignes = [json.loads(l) for l in open(fichier, encoding="utf-8")]
print("  clic raté (non passager) -> 1 exemple négatif :", [(e["y"], e["ok"]) for e in lignes])
neg = LA._exemples()
print("  lu par l'entraînement :", [e["y"] for e in neg])
x_neg = lignes[0]["x"]
with open(fichier, "a", encoding="utf-8") as f:
    f.write(json.dumps({"v": LA._VERSION_RETOURS, "x": x_neg, "y": 'nav_cliquer {"cible":"Offre spéciale"}', "ok": True}) + "\n")
print("  même état réussi plus tard -> le négatif disparaît :", [e["y"] for e in LA._exemples()])
print("  réseau (timeout) et élément introuvable : pas de leçon tirée :", len(lignes) == 1)

print("=== 15) onglet « Happy IA » : état groupé et boutons")
e = M.etat()
print("  état agent :", sorted(e["agent"]) if e["agent"].get("dispo") else e["agent"])
j.ia_disponible = lambda: False
print("  fabriquer sans IA en ligne -> refusé :", M.synthetiser()["ok"] is False)
j.ia_disponible = lambda: True
j.creer_completion = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("hors ligne"))
r = M.synthetiser(); time.sleep(0.5)
print("  fabriquer -> lancé en fond :", r["ok"], "| terminé :", not M._etat.get("synthese"))
print("  entraîner l'agent sans exemples -> message clair :", M.entrainer_agent()["ok"] is False)

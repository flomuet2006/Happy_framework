"""
H.A.P.P.Y. -- ENTRAÎNEMENT DE « MON MODÈLE » (lancé par happy_modele.py, jamais seul)
========================================================================================
Programme séparé, exécuté dans son propre environnement Python (avec PyTorch), pour que
l'exe de HAPPY reste léger. Il entraîne DE ZÉRO un petit transformer (même principe que
GPT : attention causale) : architecture, vocabulaire et poids sont à toi, aucun modèle
d'une entreprise n'est utilisé.

Entrée  : --donnees fichier.json  {"vocab": "...", "outils": [...], "contexte": 256, "exemples": [{"x", "y", "examen"}]}
          y = "nom_outil {json}" ou "aucun" ; chaque outil (et « aucun ») est UN jeton du vocabulaire.
Sortie  : --sortie dossier/  ->  poids.npz (lus par HAPPY avec numpy seul) + modele.json
Reprise : --reprise poids.npz repart des poids de la version en service (au lieu de zéro) quand l'architecture
          est la même ; sinon (taille différente...) l'entraînement repart de zéro, comme avant.
Limites : --duree-min (arrêt propre au bout du temps), --battement (fichier que HAPPY touche
          toutes les 30 s : s'il n'est plus touché, HAPPY est fermé -> l'entraînement s'arrête),
          2 fils de calcul sur processeur, priorité basse (fixée par HAPPY).
La dernière ligne écrite sur la sortie standard est un JSON : {"ok", "message", ...}.
"""
import argparse
import json
import math
import os
import random
import sys
import time

TAILLES = {  # dimension, couches, têtes
    "petit": (128, 4, 4),        # ≈ 0,8 million de paramètres
    "moyen": (256, 6, 8),        # ≈ 4,8 millions
    "grand": (384, 8, 8),        # ≈ 14 millions (pour un PC plus puissant)
}
PAD, SEP, FIN, INC = 0, 1, 2, 3


def fin(ok, message, **extra):
    print(json.dumps({"ok": ok, "message": message, **extra}, ensure_ascii=False), flush=True)
    sys.exit(0 if ok else 1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--donnees", required=True)
    p.add_argument("--sortie", required=True)
    p.add_argument("--duree-min", type=float, default=15)
    p.add_argument("--taille", default="auto")
    p.add_argument("--battement", default="")
    p.add_argument("--graine", type=int, default=1234)
    p.add_argument("--dropout", type=float, default=0.1)
    p.add_argument("--epoques", type=float, default=150)
    p.add_argument("--reprise", default="", help="poids.npz de la version en service (lignes NaN = à initialiser)")
    a = p.parse_args()
    try:
        import numpy as np
        import torch
        import torch.nn as nn
        import torch.nn.functional as F
    except ImportError as e:
        fin(False, f"Bibliothèque manquante dans l'environnement d'entraînement : {e}")

    debut = time.time()
    limite = debut + a.duree_min * 60
    random.seed(a.graine)
    torch.manual_seed(a.graine)
    torch.set_num_threads(2)
    appareil = "cuda" if torch.cuda.is_available() else "cpu"
    with open(a.donnees, encoding="utf-8") as f:
        d = json.load(f)
    vocab = d["vocab"]
    outils = list(d.get("outils") or [])
    index = {c: i + 4 for i, c in enumerate(vocab)}
    index_outils = {n: 4 + len(vocab) + i for i, n in enumerate(outils)}
    ctx = int(d.get("contexte", 256))

    def coder(texte):
        return [index.get(c, INC) for c in texte]

    def coder_cible(y):
        nom, _, reste = y.partition(" ")
        if nom in index_outils:
            return [index_outils[nom]] + coder((" " + reste) if reste else "")
        return coder(y)

    def decoder(t):
        if 4 <= t < 4 + len(vocab):
            return vocab[t - 4]
        if t >= 4 + len(vocab):
            return outils[t - 4 - len(vocab)]
        return ""

    def sequence(x, y):
        entree = coder(x)[-(ctx // 2):]
        cible = coder_cible(y)[:ctx - len(entree) - 2] if y else []
        return entree + [SEP] + cible + [FIN], len(entree) + 1

    exemples = d["exemples"]
    appr = [e for e in exemples if not e.get("examen")]
    exam = [e for e in exemples if e.get("examen")]
    if len(appr) < 10:
        fin(False, f"Trop peu d'exemples pour apprendre ({len(appr)}).")
    taille = a.taille if a.taille in TAILLES else ("petit" if len(appr) < 3000 else "moyen")
    dim, couches, tetes = TAILLES[taille]
    V = len(vocab) + 4 + len(outils)

    class Bloc(nn.Module):
        def __init__(self):
            super().__init__()
            self.ln1, self.ln2 = nn.LayerNorm(dim), nn.LayerNorm(dim)
            self.qkv, self.proj = nn.Linear(dim, 3 * dim), nn.Linear(dim, dim)
            self.fc1, self.fc2 = nn.Linear(dim, 4 * dim), nn.Linear(4 * dim, dim)
            self.drop = nn.Dropout(a.dropout)

        def forward(self, x):
            B, T, C = x.shape
            q, k, v = self.qkv(self.ln1(x)).split(C, dim=2)
            q, k, v = (t.view(B, T, tetes, C // tetes).transpose(1, 2) for t in (q, k, v))
            y = F.scaled_dot_product_attention(q, k, v, is_causal=True, dropout_p=a.dropout if self.training else 0.0)
            x = x + self.drop(self.proj(y.transpose(1, 2).reshape(B, T, C)))
            return x + self.drop(self.fc2(F.gelu(self.fc1(self.ln2(x)), approximate="tanh")))

    class Modele(nn.Module):
        def __init__(self):
            super().__init__()
            self.tok, self.pos = nn.Embedding(V, dim), nn.Embedding(ctx, dim)
            self.blocs = nn.ModuleList(Bloc() for _ in range(couches))
            self.ln = nn.LayerNorm(dim)
            for m in self.modules():
                if isinstance(m, (nn.Linear, nn.Embedding)):
                    nn.init.normal_(m.weight, std=0.02)
                if isinstance(m, nn.Linear) and m.bias is not None:
                    nn.init.zeros_(m.bias)

        def forward(self, idx):
            x = self.tok(idx) + self.pos(torch.arange(idx.shape[1], device=idx.device))
            for b in self.blocs:
                x = b(x)
            return self.ln(x) @ self.tok.weight.T          # sortie liée aux plongements

    modele = Modele().to(appareil)
    nb_params = sum(t.numel() for t in modele.parameters())
    repris = False
    if a.reprise and os.path.isfile(a.reprise):
        try:
            ancien = np.load(a.reprise)
            etat = modele.state_dict()
            if set(ancien.files) == set(etat) and all(
                    ancien[k].shape == tuple(etat[k].shape) for k in etat):
                nouveau = {}
                for k in etat:
                    v = torch.from_numpy(ancien[k].astype("float32"))
                    trous = torch.isnan(v)
                    nouveau[k] = torch.where(trous, etat[k].cpu(), v)      # NaN : on garde l'initialisation neuve
                modele.load_state_dict(nouveau)
                repris = True
        except Exception:
            repris = False                                                  # on repart de zéro, comme avant
    seqs = [sequence(e["x"], e["y"]) for e in appr]
    # Tirage équilibré : « aucun » et les outils très fréquents (minuteur, volume...) ne noient plus les rares.
    freq = {}
    for e in appr:
        freq[e["y"].partition(" ")[0]] = freq.get(e["y"].partition(" ")[0], 0) + 1
    poids_tirage = [1.0 / math.sqrt(freq[e["y"].partition(" ")[0]]) for e in appr]
    lr_max = 1e-3 if repris else 2e-3                                       # reprise : on affine, on ne casse pas
    opt = torch.optim.AdamW(modele.parameters(), lr=lr_max, weight_decay=0.05, betas=(0.9, 0.98))
    lot = 32
    pas_max = max(300, min(8000, int(a.epoques * len(seqs) / lot)))
    pas, perte_moy, arret = 0, None, ""
    modele.train()
    while pas < pas_max:
        if time.time() > limite:
            arret = "durée maximale atteinte"
            break
        if a.battement and pas % 25 == 0:
            try:
                if time.time() - os.path.getmtime(a.battement) > 120:
                    fin(False, "HAPPY ne répond plus : entraînement arrêté.")
            except OSError:
                fin(False, "HAPPY est fermé : entraînement arrêté.")
        choix = random.choices(seqs, weights=poids_tirage, k=min(lot, len(seqs)))
        T = max(len(s) for s, _ in choix)
        x = torch.full((len(choix), T - 1), PAD, dtype=torch.long)
        y = torch.full((len(choix), T - 1), -100, dtype=torch.long)
        for i, (s, debut_cible) in enumerate(choix):
            s = torch.tensor(s)
            x[i, :len(s) - 1] = s[:-1]
            cible = s[1:].clone()
            cible[:debut_cible - 1] = -100                 # on n'apprend que la RÉPONSE
            y[i, :len(s) - 1] = cible
        x, y = x.to(appareil), y.to(appareil)
        lr = lr_max * min(1.0, (pas + 1) / 100) * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * pas / pas_max)))
        for g in opt.param_groups:
            g["lr"] = lr
        perte = F.cross_entropy(modele(x).reshape(-1, V), y.reshape(-1), ignore_index=-100)
        opt.zero_grad(set_to_none=True)
        perte.backward()
        torch.nn.utils.clip_grad_norm_(modele.parameters(), 1.0)
        opt.step()
        perte_moy = perte.item() if perte_moy is None else 0.95 * perte_moy + 0.05 * perte.item()
        pas += 1

    # examen : réponses générées pour des questions jamais vues pendant l'apprentissage
    modele.eval()
    justes = 0
    with torch.no_grad():
        for e in exam:
            s, _ = sequence(e["x"], "")
            idx = torch.tensor([s[:-1]], device=appareil)
            sortie = []
            for _ in range(160):
                if idx.shape[1] >= ctx:
                    break
                t = int(modele(idx)[0, -1].argmax())
                if t == FIN:
                    break
                sortie.append(decoder(t))
                idx = torch.cat([idx, torch.tensor([[t]], device=appareil)], dim=1)
            justes += "".join(sortie) == e["y"]

    os.makedirs(a.sortie, exist_ok=True)
    poids = {k: v.detach().float().cpu().numpy() for k, v in modele.state_dict().items()}
    np.savez(os.path.join(a.sortie, "poids.npz"), **poids)
    meta = {"vocab": vocab, "outils": outils, "contexte": ctx, "dim": dim, "couches": couches, "tetes": tetes, "taille": taille,
            "parametres": nb_params, "pas": pas, "perte": round(perte_moy or 0, 4), "appareil": appareil,
            "exemples": len(appr), "examen": len(exam), "examen_justes": justes,
            "duree_s": int(time.time() - debut), "arret": arret, "reprise": repris}
    with open(os.path.join(a.sortie, "modele.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    message = (f"Entraîné ({taille}, {nb_params:,} paramètres, {pas} pas, {appareil}) : "
               f"{justes}/{len(exam)} à l'examen" + (" (reprise des poids précédents)." if repris else ".")).replace(",", " ")
    fin(True, message, **meta)


if __name__ == "__main__":
    main()

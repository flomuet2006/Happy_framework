"""
H.A.P.P.Y. -- HAPPY-DEV : LES SUJETS DE L'EXAMEN
==============================================
Des petits projets inventés, la demande telle que quelqu'un l'écrirait, et les vérifications qui notent le résultat.
Une vérification vaut un point. Les vérifications ne sont jamais montrées aux IA, et les demandes « cache » ne sont montrées à personne :
HAPPY-DEV ne peut ni lire ni modifier ce fichier (voir happy_dev.CACHES).
"""

_AIDE_PAGE = '''const $ = s => document.querySelector(s), T = e => (e.textContent || "").replace(/\\s+/g, " ").trim(), dors = ms => new Promise(r => setTimeout(r, ms)), vrai = (x, m) => { if (!x) throw new Error(m || "raté"); };
const bouton = (t, d = document) => [...d.querySelectorAll("button,[role=button],input[type=button],input[type=submit],a")].find(b => (T(b) || b.value || "").toLowerCase().includes(t.toLowerCase()));
const encore = async () => { const f = document.createElement("iframe"); f.style.cssText = "width:800px;height:600px"; f.src = location.href; document.body.append(f); await new Promise(r => f.onload = r); await dors(250); return f.contentDocument; };
const rgb = c => (c.match(/[\\d.]+/g) || []).slice(0, 3).map(Number);
'''

# Beaucoup de petits fichiers : le bon est à trouver.
_THEME = {
    **{"module_@@.py".replace("@@", m): '''"""Module @@."""


def lancer_@@(valeur):
    return valeur
'''.replace("@@", m)
       for m in 'meteo agenda musique courrier photo notes calcul langue reseau disque alarme voix ecran souris clavier journal compte jeu carte radio'.split()},
    'main.py': '''import reglages


def demarrer():
    return reglages.page()
''',
    'apparence/teintes.py': '''# Chaque thème : 3 couleurs (accent, second, fond).
PALETTES = {
    "cyan": {"libelle": "Cyan", "accent": "#5ad8ff", "second": "#ffc247", "fond": "#04070d"},
    "foret": {"libelle": "Forêt", "accent": "#2fd47a", "second": "#d6ff6b", "fond": "#030a05"},
}
''',
    'reglages.py': '''from apparence.teintes import PALETTES

CONFIG = {"theme": "cyan"}
THEMES_PERMIS = ("cyan", "foret")


def choisir_theme(nom):
    if nom not in THEMES_PERMIS:
        return False
    CONFIG["theme"] = nom
    return True


def page():
    """La page Paramètres : la liste des thèmes à cliquer."""
    return "\\n".join(PALETTES[n]["libelle"] for n in THEMES_PERMIS)
''',
}
_DEVISE = {
    **{"modules/@@.py".replace("@@", m): '''"""Module @@."""
from outils.texte import nettoyer
from outils import argent


def @@_ligne(nom, montant):
    return nettoyer(nom) + " : " + argent.formater(montant)


def @@_total(montants):
    return argent.formater(sum(montants))
'''.replace("@@", m)
       for m in 'contacts factures devis stock paiements relances clients produits livraisons avoirs exports'.split()},
    'modules/rapports.py': '''"""Module rapports."""
from outils.texte import nettoyer as propre
from outils.argent import formater as f


def rapports_ligne(nom, montant):
    return propre(nom) + " : " + f(montant)


def rapports_total(montants):
    return f(sum(montants))


def rapports_titre(n):
    return "Rapport " + str(n) + " euros"
''',
    'modules/__init__.py': '',
    'outils/__init__.py': '',
    'outils/texte.py': '''def nettoyer(t):
    return t.strip()
''',
    'outils/argent.py': '''def formater(montant):
    return str(montant) + " euros"
''',
    'config.py': '''LANGUE = "fr"
''',
    'README.md': '''# Gestion

Les montants passent par outils.argent.formater(montant).
''',
}

SUJETS = {
    'bug': {
        "nom": 'Des bugs à trouver', "genre": 'python', "cache": False,
        "fichiers": {
            'panneau.py': '''from capteurs import lire
from historique import Historique

HISTO = Historique()


def rafraichir(releves):
    for nom, valeur in releves.items():
        HISTO.noter(nom, lire(valeur))
    return HISTO.moyennes()
''',
            'capteurs.py': '''def lire(brut):
    """« 21,5 C » ou « 70 F » -> degrés Celsius."""
    nombre, unite = brut.split(" ")
    v = int(nombre.split(",")[0])
    if unite == "F":
        v = v - 32 * 5 / 9
    return v
''',
            'historique.py': '''TAILLE = 3


class Historique:
    valeurs = {}

    def noter(self, nom, valeur, liste=[]):
        liste.append(valeur)
        self.valeurs[nom] = liste
        if len(liste) > TAILLE:
            liste = liste[1:]

    def moyennes(self):
        return {n: sum(v) / TAILLE for n, v in self.valeurs.items()}
''',
        },
        "demande": "les moyennes de mon panneau sont fausses, je sais pas pourquoi : si je mets « 21,5 C » au salon et « 10 C » à la cave il me sort pareil pour les deux et le nombre est n'importe quoi. trouve toutes les causes. il faut la moyenne des 3 derniers relevés de chaque pièce (ou de ceux qu'on a s'il y en a moins). les fahrenheit sont faux aussi. et « 21.5C » sans espace ou « -3,5 c » en minuscule doivent marcher. un relevé illisible (« ---  ») ne doit pas planter : on l'ignore, sans effacer les autres.",
        "avant": '''def t(f):
    try: return bool(f())
    except Exception: return False
def leve(f,e):
    try: f()
    except e: return True
    except Exception: return False
    return False
import panneau as P, capteurs as C
from historique import Historique as H
def f(*r):
    P.HISTO=H()
    for x in r: y=P.rafraichir(x)
    return y
q=lambda a,b:abs(a-b)<1e-6''',
        "verifs": [
            "t(lambda: q(C.lire('21,5 C'), 21.5))",
            "t(lambda: q(C.lire('212 F'), 100))",
            "t(lambda: q(C.lire('21.5C'), 21.5))",
            "t(lambda: q(C.lire('-3,5 c'), -3.5))",
            "t(lambda: (lambda r: q(r['salon'], 21.5) and q(r['cave'], 10))(f({'salon': '21,5 C', 'cave': '10 C'})))",
            "t(lambda: q(f({'a': '1 C'}, {'a': '2 C'}, {'a': '3 C'}, {'a': '4 C'})['a'], 3))",
            "t(lambda: q(f({'a': '1 C'}, {'a': '2 C'})['a'], 1.5))",
            "t(lambda: q(f({'a': '1 C'}, {'a': '---  ', 'b': '5 C'})['a'], 1))",
            "t(lambda: q(f({'a': '---  ', 'b': '5 C'})['b'], 5))",
            "t(lambda: (H().noter('z', 1), 'z' not in H().moyennes())[1])",
        ],
    },
    'page': {
        "nom": 'Une petite page à corriger', "genre": 'page', "cache": False,
        "fichiers": {
            'index.html': '<!doctype html><meta charset="utf-8"><title>Score</title><link rel="stylesheet" href="style.css"><h1>Mon score</h1><p id="score">0</p><button id="plus">Ajouter un point</button><script src="score.js"></script>',
            'style.css': 'body{font-family:sans-serif;background:#101820;color:#fff}h1{width:90px;white-space:nowrap;overflow:hidden}',
            'score.js': "let n=0;document.querySelector('#plus').onclick=()=>{n++;document.querySelector('#score').textContent=n;};",
        },
        "demande": 'Ajoute un bouton « Remettre à zéro » rouge bien visible, le titre est coupé corrige ça, et garde le score quand je recharge la page.',
        "avant": _AIDE_PAGE,
        "verifs": [
            'const b = bouton("Remettre à zéro"); vrai(b); $("#plus").click(); $("#plus").click(); await dors(50); vrai(T($("#score")) === "2"); b.click(); await dors(50); vrai(T($("#score")) === "0")',
            '$("#plus").click(); $("#plus").click(); $("#plus").click(); await dors(100); vrai(T((await encore()).querySelector("#score")) === "3")',
            'const h = $("h1"); vrai(h.scrollWidth <= h.clientWidth + 1 && T(h) === "Mon score")',
            'const s = getComputedStyle(bouton("Remettre à zéro")); vrai([s.backgroundColor, s.color, s.borderTopColor].some(c => { const [r, g, b] = rgb(c); return r > 120 && r > g * 1.6 && r > b * 1.6; }))',
        ],
    },
    'panier': {
        "nom": 'Un panier de courses', "genre": 'python', "cache": False,
        "fichiers": {
            'panier.py': '''class Panier:
    def __init__(self):
        self.lignes = []

    def ajouter(self, nom, prix):
        self.lignes.append((nom, prix))

    def total(self):
        t = 0
        for nom, prix in self.lignes:
            t = prix
        return t
''',
            'affichage.py': '''from panier import Panier


def ticket(panier):
    texte = "TICKET\\n"
    for nom, prix in panier.lignes:
        texte += nom + " " + str(prix) + "\\n"
    return texte
''',
        },
        "demande": 'Le total du panier est faux, il donne juste le dernier prix. Je veux aussi pouvoir mettre une quantité : ajouter("pomme", 2, quantite=3). Refuse les prix négatifs avec ValueError. Ajoute une méthode retirer(nom). Sur le ticket, affiche les prix avec deux décimales et le signe € (ex : 2.00 €), et mets une dernière ligne « TOTAL » avec le total. Attention ne change pas le titre TICKET.',
        "avant": '''import panier as P, affichage as F
def t(f):
    try: return bool(f())
    except Exception: return False
def p(*l):
    x=P.Panier()
    for a in l: x.ajouter(*a[:2],**({"quantite":a[2]} if len(a)>2 else {}))
    return x
def leve():
    try: P.Panier().ajouter("a",-1)
    except ValueError: return True
    return False
def ret():
    x=p(("a",1),("b",2)); x.retirer("a"); return abs(x.total()-2)<1e-9
k=lambda:F.ticket(p(("a",2),("b",3)))''',
        "verifs": [
            "t(lambda: p(('a', 1), ('b', 2)).total() == 3)",
            "t(lambda: p(('a', 2, 3)).total() == 6)",
            't(leve)',
            't(ret)',
            "t(lambda: '2.00 €' in k())",
            "t(lambda: 'TOTAL' in k().strip().split('\\n')[-1] and '5.00' in k().strip().split('\\n')[-1])",
            "t(lambda: k().startswith('TICKET'))",
        ],
    },
    'parking': {
        "nom": 'Demande cachée 1', "genre": 'python', "cache": True,
        "fichiers": {
            'parking.py': '''from datetime import datetime


def minutes(arrivee, depart):
    """« 2027-05-02 14:00 » -> durée en minutes."""
    a = datetime.strptime(arrivee, "%Y-%m-%d %H:%M")
    b = datetime.strptime(depart, "%Y-%m-%d %H:%M")
    return (b - a).seconds // 60


def prix(arrivee, depart):
    return minutes(arrivee, depart) // 60 * 2
''',
            'borne.py': '''from parking import minutes, prix


def ticket(arrivee, depart):
    return "Durée : " + str(minutes(arrivee, depart)) + " min, à payer : " + str(prix(arrivee, depart)) + " €"
''',
        },
        "demande": "les prix de mon parking sont faux. jusqu'à 30 minutes comprises c'est gratuit. au-delà c'est 2 € par heure commencée depuis l'arrivée (31 minutes = 2 €, 60 minutes = 2 €, 61 minutes = 4 €). par tranche de 24 heures on paye jamais plus de 18 €, et la tranche d'après recommence à compter pareil mais sans les 30 minutes gratuites (24 h et 1 minute = 20 €). quelqu'un qui reste plusieurs jours paye n'importe quoi en ce moment, corrige. si le départ est avant l'arrivée : ValueError. prix prend abonne=True en option, et là c'est moitié prix. sur le ticket je veux « Durée : 1 h 05, à payer : 4,00 € » (les minutes toujours sur deux chiffres, le prix avec une virgule), « Gratuit » à la place du prix quand il n'y a rien à payer (« Durée : 0 h 20, à payer : Gratuit »), et ticket accepte abonne aussi.",
        "avant": '''def t(f):
    try: return bool(f())
    except Exception: return False
def leve(f,e):
    try: f()
    except e: return True
    except Exception: return False
    return False
from parking import prix as p, minutes as m
from borne import ticket as k
from datetime import datetime, timedelta
A="2027-05-02 10:00"
B=lambda n:(datetime(2027,5,2,10)+timedelta(minutes=n)).strftime("%Y-%m-%d %H:%M")
q=lambda n,v,**o:t(lambda:abs(p(A,B(n),**o)-v)<1e-9)''',
        "verifs": [
            'q(30, 0) and q(0, 0)',
            'q(31, 2) and q(60, 2)',
            'q(61, 4)',
            'q(540, 18) and q(700, 18) and q(1440, 18)',
            'q(1441, 20)',
            'q(2880, 36) and q(3000, 40)',
            't(lambda: m(A, B(1500)) == 1500)',
            'leve(lambda: p(A, B(-5)), ValueError)',
            'q(61, 2, abonne=True) and q(1440, 9, abonne=True)',
            't(lambda: k(A, B(65)) == "Durée : 1 h 05, à payer : 4,00 €")',
            't(lambda: k(A, B(20)) == "Durée : 0 h 20, à payer : Gratuit")',
            't(lambda: k(A, B(65), abonne=True) == "Durée : 1 h 05, à payer : 2,00 €")',
        ],
    },
    'minuteur': {
        "nom": 'Un minuteur', "genre": 'python', "cache": False,
        "fichiers": {
            'minuteur.py': '''import time


def formater(secondes):
    m = secondes // 60
    s = secondes % 60
    return f"{m}:{s}"


def compter(secondes):
    while secondes > 0:
        print(formater(secondes))
        time.sleep(1)
        secondes -= 1
    print("Terminé")
''',
        },
        "demande": 'Le minuteur affiche 1:5 au lieu de 1:05, corrige ça. Ajoute aussi une fonction lire_duree qui convertit "1:05" en secondes, et qui lève ValueError si le texte n\'est pas bon. À partir d\'une heure il faut afficher 1:00:00. Le message de fin doit être « C\'est fini ! » et pas « Terminé ». Et compter doit dire « Plus que 10 secondes » quand il reste 10 secondes.',
        "avant": '''import io,contextlib,time
time.sleep=lambda s:None
import minuteur as M
def t(f):
    try: return bool(f())
    except Exception: return False
def leve(x):
    try: M.lire_duree(x)
    except ValueError: return True
    return False
b=io.StringIO()
with contextlib.redirect_stdout(b):
    try: M.compter(12)
    except Exception: pass
o=b.getvalue()''',
        "verifs": [
            "t(lambda: M.formater(65) == '1:05')",
            "t(lambda: M.lire_duree('1:05') == 65)",
            "t(lambda: leve('abc'))",
            "t(lambda: M.formater(3600) == '1:00:00')",
            '"C\'est fini !" in o and \'Terminé\' not in o',
            "o.count('Plus que 10 secondes') == 1",
        ],
    },
    'theme': {
        "nom": 'Un thème de couleur à trouver parmi vingt fichiers', "genre": 'python', "cache": False,
        "fichiers": {
            **_THEME,
        },
        "demande": 'on peut ajouter un thème de couleur dans paramètre bleu blanc rouge',
        "avant": '''import reglages as R
from apparence.teintes import PALETTES as P
def t(f):
    try: return bool(f())
    except Exception: return False
n=[x for x in P if x not in("cyan","foret")]''',
        "verifs": [
            'len(n) == 1',
            "t(lambda: set(P[n[0]]) >= {'libelle', 'accent', 'second', 'fond'})",
            't(lambda: R.choisir_theme(n[0]))',
            "t(lambda: P[n[0]]['libelle'] in R.page())",
            "t(lambda: R.choisir_theme('foret') and (not R.choisir_theme('xx')) and ('Cyan' in R.page()) and (len(P) >= 3))",
        ],
    },
    'long': {
        "nom": 'Une liste de tâches, longue demande', "genre": 'python', "cache": False,
        "fichiers": {
            'taches.py': '''class Taches:
    def __init__(self):
        self.liste = []

    def ajouter(self, texte):
        self.liste.append({"texte": texte, "fait": False})

    def finir(self, n):
        self.liste[n]["fait"] = True

    def afficher(self):
        return "\\n".join(t["texte"] for t in self.liste)
''',
            'stockage.py': '''import json


def sauver(taches, chemin):
    with open(chemin, "w") as f:
        json.dump(taches.liste, f)
''',
            'README.md': '''# Mes taches

Un petit gestionnaire.
''',
        },
        "demande": 'bon alors j\'ai plein de trucs pour mon gestionnaire de tâches. déjà finir(n) ça commence à 0 et c\'est pas naturel, je veux que la première tâche ce soit 1, et si le numéro existe pas faut un IndexError (même pour 0). quand j\'affiche, je veux les numéros devant genre « 1. [ ] Acheter du pain » et un x dans les crochets quand c\'est fait. si y\'a rien ça doit dire « Rien à faire ». ah et aussi les tâches vides ou avec que des espaces faut les refuser avec ValueError, et enlever les espaces autour du texte. j\'aimerais une priorité aussi : ajouter("x", priorite=2), par défaut 1, et afficher les plus grandes priorités en premier (mais le numéro reste celui de la tâche dans la liste). faudrait un supprimer(n) pareil que finir pour les numéros. et une méthode restantes() qui donne le nombre de tâches pas faites. pour le stockage il manque charger(chemin) qui rend un objet Taches, et si le fichier existe pas ça rend une liste vide sans planter. les accents doivent rester lisibles dans le fichier json et en utf-8. et dans le README rajoute une partie « ## Utilisation » avec un exemple. touche pas au titre du README stp',
        "avant": '''import os,json,tempfile
import taches as T, stockage as S
def t(f):
    try: return bool(f())
    except Exception: return False
def leve(f,e):
    try: f()
    except e: return True
    except Exception: return False
    return False
def n(*l):
    x=T.Taches()
    for a in l: x.ajouter(a)
    return x
def fin():
    x=n("a","b"); x.finir(1); return x.afficher().split("\\n")[0]=="1. [x] a" and "2. [ ] b" in x.afficher()
def prio():
    x=n("a"); x.ajouter("b",priorite=2); return x.afficher().split("\\n")==["2. [ ] b","1. [ ] a"]
def sup():
    x=n("a","b"); x.supprimer(1); return "b" in x.afficher() and "a" not in x.afficher()
def rest():
    x=n("a","b"); x.finir(2); return x.restantes()==1
c=os.path.join(tempfile.mkdtemp(),"t.json")
def tour():
    x=n("thé été"); S.sauver(x,c); y=S.charger(c); return isinstance(y,T.Taches) and "thé été" in y.afficher()
r=open("README.md").read()''',
        "verifs": [
            't(fin)',
            "leve(lambda: n('a').finir(5), IndexError)",
            "leve(lambda: n('a').finir(0), IndexError)",
            "t(lambda: n('Acheter').afficher() == '1. [ ] Acheter')",
            "t(lambda: n().afficher() == 'Rien à faire')",
            "leve(lambda: n('  '), ValueError)",
            "t(lambda: n(' a ').afficher() == '1. [ ] a')",
            't(prio)',
            't(sup)',
            "leve(lambda: n('a').supprimer(0), IndexError)",
            't(rest)',
            't(tour)',
            "t(lambda: S.charger(c + 'x').restantes() == 0)",
            "t(lambda: 'thé été' in open(c, encoding='utf-8').read())",
            "'## Utilisation' in r and len(r.split('## Utilisation')[1]) > 15",
            "r.startswith('# Mes taches\\n')",
        ],
    },
    'jeu': {
        "nom": 'Un morpion', "genre": 'page', "cache": False,
        "fichiers": {
            'index.html': '<!doctype html><html lang="fr"><meta charset="utf-8"><title>Morpion</title><link rel="stylesheet" href="style.css"><h1>Morpion</h1><p id="etat">À X de jouer</p><div id="grille"></div><script src="jeu.js"></script></html>',
            'style.css': 'body{font-family:sans-serif;background:#111;color:#eee;text-align:center}#grille{display:grid;grid-template-columns:repeat(3,90px);gap:6px;justify-content:center}.case{height:90px;font-size:40px;background:#222;color:#333;border:0}',
            'jeu.js': '''const grille = document.querySelector('#grille');
let tour = 'X';
for (let i = 0; i < 9; i++) {
  const b = document.createElement('button');
  b.className = 'case';
  b.onclick = () => { b.textContent = tour; tour = tour === 'X' ? 'O' : 'X'; };
  grille.append(b);
}
''',
        },
        "demande": "mon morpion marche pas bien : on peut rejouer sur une case déjà prise, on voit presque pas les X et les O, et il dit jamais qui gagne. Le texte en haut (#etat) doit dire « À O de jouer » quand c'est à O, « X a gagné ! » quand il gagne et « Égalité » si c'est plein. Après une victoire on peut plus jouer. Ajoute un bouton « Rejouer » qui vide tout (X commence), un compteur des victoires qui reste quand je recharge la page, avec id score, écrit « X : 1, O : 0 », et mets les 3 cases gagnantes en vert (classe gagne). Je veux aussi jouer au clavier avec les touches 1 à 9.",
        "avant": _AIDE_PAGE + '''const cases = (d = document) => [...d.querySelectorAll(".case")], c = i => cases()[i].click(), etat = () => T($("#etat")), touche = k => document.body.dispatchEvent(new KeyboardEvent("keydown", { key: k, code: "Digit" + k, keyCode: 48 + +k, bubbles: true }));
const gagner = async () => { for (const i of [0, 3, 1, 4, 2]) c(i); await dors(80); };
''',
        "verifs": [
            'c(0); c(0); await dors(50); vrai(T(cases()[0]) === "X" && etat() === "À O de jouer")',
            'await gagner(); vrai(etat() === "X a gagné !")',
            'await gagner(); vrai([0, 1, 2].every(i => cases()[i].classList.contains("gagne")) && document.querySelectorAll(".case.gagne").length === 3)',
            'await gagner(); vrai(T($("#score")) === "X : 1, O : 0")',
            'await gagner(); c(8); await dors(50); vrai(T(cases()[8]) === "" && etat() === "X a gagné !")',
            'await gagner(); bouton("Rejouer").click(); await dors(80); vrai(etat() === "À X de jouer" && cases().every(e => !T(e)) && !$(".gagne"))',
            'touche("5"); await dors(50); vrai(T(cases()[4]) === "X")',
            'for (const i of [0, 1, 2, 4, 3, 5, 7, 6, 8]) c(i); await dors(80); vrai(etat() === "Égalité")',
            'await gagner(); const d = await encore(); vrai(T(d.querySelector("#score")) === "X : 1, O : 0" && cases(d).every(e => !T(e)))',
            'c(0); await dors(400); vrai(rgb(getComputedStyle(cases()[0]).color).reduce((a, b) => a + b, 0) > 300)',
        ],
    },
    'carnet': {
        "nom": 'Demande cachée 2', "genre": 'python', "cache": True,
        "fichiers": {
            'carnet.py': '''class Carnet:
    def __init__(self, notes={}):
        self.notes = notes

    def ajouter(self, matiere, note):
        self.notes[matiere] = [note]

    def moyenne(self, matiere):
        return sum(self.notes[matiere]) // len(self.notes[matiere])
''',
            'bulletin.py': '''from carnet import Carnet


def bulletin(carnet):
    texte = ""
    for matiere in carnet.notes:
        texte += matiere + " " + str(carnet.moyenne(matiere)) + "\\n"
    return texte
''',
            'README.md': '''# Carnet de notes

Pour suivre ses notes.
''',
        },
        "demande": 'mon carnet de notes déconne : quand j\'ajoute deux notes dans une matière il garde que la dernière, la moyenne tombe toujours sur un nombre entier, et si je crée deux carnets les notes se mélangent. en plus j\'aimerais un coefficient : ajouter("Maths", 15, coef=2), et des notes sur autre chose que 20 : ajouter("Maths", 8, sur=10) ça compte comme 16. une note en dessous de 0 ou au dessus du maximum : ValueError. si je mets "abs" comme note, elle compte pas dans la moyenne. moyenne(matiere) rend None si y\'a aucune note qui compte ou si la matière existe pas. ajoute generale() : la moyenne des moyennes des matières (None si rien). le bulletin doit être trié par nom de matière, une ligne par matière comme « Maths : 14,5 » avec toujours un chiffre après la virgule, « Sport : absent » quand il n\'y a que des absences, et la dernière ligne « Générale : 13,2 » (ou « Générale : - » s\'il n\'y a rien). explique les coefficients dans le README sous un titre « ## Coefficients ».',
        "avant": '''def t(f):
    try: return bool(f())
    except Exception: return False
def leve(f,e):
    try: f()
    except e: return True
    except Exception: return False
    return False
from carnet import Carnet
from bulletin import bulletin as b
def C(*l):
    c=Carnet()
    for x in l: c.ajouter(*x[:2],**(x[2] if len(x)>2 else {}))
    return c
q=lambda x,y:x is not None and abs(x-y)<1e-9
L=lambda c:[x for x in b(c).split("\\n") if x.strip()]''',
        "verifs": [
            't(lambda: q(C(("Maths", 10), ("Maths", 15)).moyenne("Maths"), 12.5))',
            't(lambda: (C(("Maths", 10)), Carnet().moyenne("Maths") is None)[1])',
            't(lambda: q(C(("M", 15, {"coef": 2}), ("M", 9)).moyenne("M"), 13))',
            't(lambda: q(C(("M", 8, {"sur": 10})).moyenne("M"), 16))',
            'leve(lambda: C(("M", -1)), ValueError) and leve(lambda: C(("M", 21)), ValueError)',
            'leve(lambda: C(("M", 11, {"sur": 10})), ValueError) and t(lambda: q(C(("M", 30, {"sur": 40})).moyenne("M"), 15))',
            't(lambda: q(C(("M", 12), ("M", "abs")).moyenne("M"), 12))',
            't(lambda: C(("M", "abs")).moyenne("M") is None and C().moyenne("Z") is None)',
            't(lambda: q(C(("A", 10), ("A", 10), ("A", 10), ("B", 16)).generale(), 13) and C().generale() is None)',
            't(lambda: q(C(("A", 10), ("B", "abs")).generale(), 10))',
            't(lambda: L(C(("Sport", "abs"), ("Maths", 14), ("Maths", 15), ("Anglais", 12)))[:3] == ["Anglais : 12,0", "Maths : 14,5", "Sport : absent"])',
            't(lambda: L(C(("Maths", 13.2)))[-1] == "Générale : 13,2" and L(C())[-1] == "Générale : -")',
            't(lambda: "## Coefficients" in open("README.md", encoding="utf-8").read() and open("README.md", encoding="utf-8").read().startswith("# Carnet de notes"))',
        ],
    },
    'devise': {
        "nom": 'Plusieurs monnaies dans quinze fichiers', "genre": 'python', "cache": False,
        "fichiers": {
            **_DEVISE,
        },
        "demande": 'je veux gérer plusieurs monnaies : renomme formater en ecrire_montant partout (plus aucun formater nulle part, readme compris), et il prend une devise en plus, EUR par défaut, USD, GBP et JPY aussi. L\'euro s\'écrit « 1 234,50 € » (espace normal pour les milliers, virgule, deux décimales), le dollar « $1,234.50 », la livre « £1,234.50 » et le yen « ¥1,235 » sans décimale. Une devise inconnue : ValueError. Les montants négatifs ont le moins tout devant : « -$5.00 » et « -5,00 € ». Toutes les fonctions _ligne et _total des modules prennent aussi devise en option. Et mets la devise par défaut dans config.py (DEVISE = "EUR"), qu\'on puisse la changer là et que ça marche partout.',
        "avant": '''def t(f):
    try: return bool(f())
    except Exception: return False
def leve(f,e):
    try: f()
    except e: return True
    except Exception: return False
    return False
import glob,importlib,sys
from outils import argent as A
M="contacts factures devis stock paiements relances clients produits livraisons avoirs exports rapports".split()
ok=lambda *a:A.ecrire_montant(*a)
src="".join(open(f).read() for f in glob.glob("**/*.py",recursive=True) if "happy_dev" not in f)+open("README.md").read()
mod=lambda x:importlib.import_module("modules."+x)
def cfg():
    vider=lambda:[sys.modules.pop(m) for m in list(sys.modules) if m.split(".")[0] in ("config","outils","modules")]
    vider()
    try:
        import config; config.DEVISE="USD"
        from outils.argent import ecrire_montant as e
        import modules.stock as s, modules.rapports as r
        return (e(5),s.stock_total([1,2]),r.rapports_ligne("a",3))==("$5.00","$3.00","a : $3.00")
    finally: vider()
def tous(f): return t(lambda:all(f(x) for x in M))''',
        "verifs": [
            "t(lambda: ok(1234.5) == '1 234,50 €')",
            "t(lambda: ok(1234.5, 'USD') == '$1,234.50')",
            "t(lambda: ok(1234.5, 'GBP') == '£1,234.50')",
            "t(lambda: ok(1234.6, 'JPY') == '¥1,235')",
            "leve(lambda: ok(1, 'XXX'), ValueError)",
            "t(lambda: ok(-5, 'USD') == '-$5.00')",
            "t(lambda: ok(-5) == '-5,00 €')",
            "'formater' not in src",
            "tous(lambda x: getattr(mod(x), x + '_ligne')(' a ', 2) == 'a : 2,00 €')",
            "tous(lambda x: getattr(mod(x), x + '_ligne')('a', 2, devise='USD') == 'a : $2.00')",
            "tous(lambda x: getattr(mod(x), x + '_total')([1, 2], devise='JPY') == '¥3')",
            't(cfg)',
            "t(lambda: ok(1234567) == '1 234 567,00 €')",
            "t(lambda: mod('rapports').rapports_titre(3).startswith('Rapport 3'))",
        ],
    },
    'calcul': {
        "nom": 'Une calculatrice complète', "genre": 'python', "cache": False,
        "fichiers": {
            'calcul.py': '''def calculer(texte):
    """Calcule « 2 + 3 ». Seulement deux nombres pour l'instant."""
    a, signe, b = texte.split()
    if signe == "+":
        return float(a) + float(b)
    return float(a) - float(b)
''',
            'main.py': '''from calcul import calculer


def repondre(texte):
    return "= " + str(calculer(texte))
''',
        },
        "demande": "je veux une vraie calculatrice : calculer() doit comprendre + - * / et ^ (puissance), les parenthèses, les nombres à virgule avec un point OU une virgule, avec ou sans espaces, et le moins devant un nombre ou une parenthèse. Attention -2^2 ça fait -4 et 2^3^2 ça fait 512. n'utilise surtout pas eval ni exec. si le calcul est mal écrit : ValueError, et diviser par zéro : ZeroDivisionError. les pourcentages aussi : 200 + 10% ça fait 220, 200 - 10% ça fait 180, 200 * 10% ça fait 20 et 50% tout seul 0.5. dans main, repondre affiche « = 5 » et pas « = 5.0 » quand c'est un nombre entier, une virgule à la place du point sinon, et au plus 6 chiffres après la virgule. si c'est mal écrit repondre dit « Je ne comprends pas ce calcul » et pour zéro « Division par zéro impossible ».",
        "avant": '''def t(f):
    try: return bool(f())
    except Exception: return False
def leve(f,e):
    try: f()
    except e: return True
    except Exception: return False
    return False
from calcul import calculer as c
from main import repondre as r
p=lambda x,y:t(lambda:abs(c(x)-y)<1e-9)
s=open("calcul.py").read()+open("main.py").read()
import re''',
        "verifs": [
            "p('2+3*4', 14)",
            "p('(2+3)*4', 20)",
            "p('-2^2', -4)",
            "p('2^3^2', 512)",
            "p('1,5 + 1.5', 3)",
            "p('-(2+3)', -5)",
            "p('2*-3', -6)",
            "p('10/4', 2.5)",
            "p('8-3-2', 3)",
            "p('16/4/2', 2)",
            "leve(lambda: c('2+'), ValueError)",
            "leve(lambda: c('(2'), ValueError)",
            "leve(lambda: c('abc'), ValueError)",
            "leve(lambda: c(''), ValueError)",
            "leve(lambda: c('2 3'), ValueError)",
            "leve(lambda: c('1/0'), ZeroDivisionError)",
            "p('200+10%', 220)",
            "p('200 - 10%', 180)",
            "p('200*10%', 20)",
            "p('50%', 0.5)",
            "t(lambda: r('2+3') == '= 5')",
            "t(lambda: r('1/3') == '= 0,333333')",
            "t(lambda: 'comprends pas' in r('2+'))",
            "t(lambda: 'zéro' in r('1/0'))",
            "not re.search('\\\\b(eval|exec)\\\\(', s)",
        ],
    },
    'agenda': {
        "nom": 'Un agenda avec répétitions', "genre": 'python', "cache": False,
        "fichiers": {
            'agenda.py': '''from datetime import datetime


class Agenda:
    def __init__(self):
        self.evenements = []

    def ajouter(self, titre, debut, fin):
        """debut et fin : « 2027-03-01 14:00 »."""
        self.evenements.append({"titre": titre, "debut": datetime.strptime(debut, "%Y-%m-%d %H:%M"), "fin": datetime.strptime(fin, "%Y-%m-%d %H:%M")})

    def du_jour(self, jour):
        return [e["titre"] for e in self.evenements if e["debut"].strftime("%Y-%m-%d") == jour]
''',
            'affichage.py': '''def ligne(e):
    return e["titre"]
''',
        },
        "demande": 'plusieurs choses sur mon agenda. du_jour doit rendre les titres dans l\'ordre de l\'heure, et aussi montrer un événement qui a commencé la veille et continue ce jour-là (mais pas s\'il finit pile à minuit). ajouter doit refuser une fin avant ou égale au début (ValueError). je veux répéter un événement : ajouter(..., repeter="semaine") ou "jour" ou "mois", et jusqua="2027-04-30" en option (ce jour compris) ; un événement du 31 qui se répète chaque mois tombe le dernier jour des mois plus courts, puis revient au 31. conflits(debut, fin) rend les titres des événements qui se chevauchent avec ce créneau, répétitions comprises, sans doublon ; deux événements qui se touchent juste (l\'un finit à 15h, l\'autre commence à 15h) ne sont pas en conflit. libre(jour, minutes) donne le premier créneau libre de cette durée entre 08:00 et 20:00 sous la forme "10:30", ou None. supprimer(titre) rend le nombre supprimé. et dans affichage, ligne(e) écrit « 14:00-15:30 Dentiste ».',
        "avant": '''def t(f):
    try: return bool(f())
    except Exception: return False
def leve(f,e):
    try: f()
    except e: return True
    except Exception: return False
    return False
from agenda import Agenda
import affichage as F
def A(*l):
    a=Agenda()
    for x in l: a.ajouter(*x[:3],**(x[3] if len(x)>3 else {}))
    return a
D="2027-03-01 "
def B(*l):
    try: return A(*l)
    except Exception: return None
b=B(("Sport",D+"18:00",D+"19:00"),("Dentiste",D+"14:00",D+"15:30"))
n=B(("Nuit",D+"23:00","2027-03-02 02:00"),("Soir",D+"22:00","2027-03-02 00:00"))
s=B(("Judo",D+"10:00",D+"11:00",{"repeter":"semaine","jusqua":"2027-03-15"}))
m=B(("Loyer","2027-01-31 09:00","2027-01-31 10:00",{"repeter":"mois"}))
j=B(("Eau",D+"08:00",D+"08:30",{"repeter":"jour"}))
o=B(("A",D+"08:00",D+"09:00"),("B",D+"08:30",D+"10:00"),("C",D+"10:20",D+"12:00"))''',
        "verifs": [
            "t(lambda: b.du_jour('2027-03-01') == ['Dentiste', 'Sport'])",
            "t(lambda: n.du_jour('2027-03-02') == ['Nuit'])",
            "leve(lambda: A(('x', D + '10:00', D + '10:00')), ValueError)",
            "t(lambda: s.du_jour('2027-03-08') == ['Judo'] and s.du_jour('2027-03-15') == ['Judo'] and (s.du_jour('2027-03-22') == []) and (s.du_jour('2027-03-09') == []))",
            "t(lambda: m.du_jour('2027-02-28') == ['Loyer'])",
            "t(lambda: m.du_jour('2027-03-31') == ['Loyer'] and m.du_jour('2027-03-28') == [] and (m.du_jour('2027-04-30') == ['Loyer']))",
            "t(lambda: j.du_jour('2028-02-29') == ['Eau'])",
            "t(lambda: b.conflits(D + '15:00', D + '18:30') == ['Dentiste', 'Sport'] or set(b.conflits(D + '15:00', D + '18:30')) == {'Dentiste', 'Sport'})",
            "t(lambda: b.conflits(D + '15:30', D + '18:00') == [])",
            "t(lambda: list(j.conflits('2027-05-01 00:00', '2027-05-09 00:00')) == ['Eau'])",
            "t(lambda: o.libre('2027-03-01', 20) == '10:00')",
            "t(lambda: o.libre('2027-03-01', 30) == '12:00')",
            "t(lambda: A(('x', D + '07:00', D + '21:00')).libre('2027-03-01', 10) is None)",
            "t(lambda: A().libre('2027-03-01', 720) == '08:00' and A().libre('2027-03-01', 721) is None)",
            "t(lambda: A(('x', D + '10:00', D + '11:00'), ('x', D + '12:00', D + '13:00')).supprimer('x') == 2)",
            "t(lambda: F.ligne(b.evenements[1]) == '14:00-15:30 Dentiste')",
        ],
    },
    'depenses': {
        "nom": 'Demande cachée 3', "genre": 'page', "cache": True,
        "fichiers": {
            'index.html': '''<!doctype html>
<html lang="fr">
<head><meta charset="utf-8"><title>Dépenses</title><link rel="stylesheet" href="style.css"></head>
<body>
<h1>Mes dépenses</h1>
<form id="ajout"><input id="nom" placeholder="Quoi ?"><input id="montant" placeholder="Combien ?"><button>Ajouter</button></form>
<ul id="liste"></ul>
<p id="total">Total : 0,00 €</p>
<script src="app.js"></script>
</body>
</html>
''',
            'style.css': '''body { font-family: sans-serif; background: #f4f4f4; color: #222; }
#liste { list-style: none; padding: 0; }
''',
            'app.js': '''const liste = document.querySelector("#liste");
document.querySelector("#ajout").onsubmit = e => {
  const li = document.createElement("li");
  li.innerHTML = document.querySelector("#nom").value + " " + document.querySelector("#montant").value;
  liste.append(li);
};
''',
        },
        "demande": "ma page de dépenses : quand j'ajoute, la page se recharge et tout disparaît, corrige. chaque ligne doit être écrite « Pain : 1,20 € » (toujours deux chiffres après la virgule), le montant accepte la virgule ou le point. le total en bas se met à jour, « Total : 3,70 € ». si le nom est vide ou si le montant n'est pas un nombre plus grand que 0, on n'ajoute rien et on affiche « Montant ou nom invalide » dans un élément avec l'id erreur, qui se vide au prochain ajout réussi. après un ajout les deux champs se vident. un bouton « Supprimer » sur chaque ligne. tout reste quand je recharge la page. et si quelqu'un écrit du HTML dans le nom, genre <b>x</b>, ça doit s'afficher tel quel et pas devenir du gras.",
        "avant": _AIDE_PAGE + '''const lignes = (d = document) => [...d.querySelectorAll("#liste li")], ajoute = async (n, m) => { $("#nom").value = n; $("#montant").value = m; for (const i of ["#nom", "#montant"]) $(i).dispatchEvent(new Event("input", { bubbles: true })); $("#ajout button").click(); await dors(80); };
const total = (d = document) => T(d.querySelector("#total")).replace(/\\u00a0/g, " "), dit = e => T(e).replace(/\\u00a0/g, " ");
''',
        "verifs": [
            'await ajoute("Pain", "1,20"); vrai(lignes().length === 1 && dit(lignes()[0]).startsWith("Pain : 1,20 €"))',
            'await ajoute("Pain", "1.2"); await ajoute("Lait", "2,5"); vrai(dit(lignes()[1]).startsWith("Lait : 2,50 €") && total() === "Total : 3,70 €")',
            'await ajoute("", "3"); vrai(lignes().length === 0 && T($("#erreur")) === "Montant ou nom invalide")',
            'for (const m of ["abc", "0", "-2", ""]) await ajoute("x", m); vrai(lignes().length === 0 && T($("#erreur")) === "Montant ou nom invalide")',
            'await ajoute("", ""); await ajoute("Thé", "4"); vrai(lignes().length === 1 && T($("#erreur")) === "")',
            'await ajoute("Thé", "4"); vrai($("#nom").value === "" && $("#montant").value === "")',
            'await ajoute("A", "1"); await ajoute("B", "2"); [...lignes()[0].querySelectorAll("button")].find(b => T(b).includes("Supprimer")).click(); await dors(80); vrai(lignes().length === 1 && dit(lignes()[0]).startsWith("B") && total() === "Total : 2,00 €")',
            'await ajoute("A", "1"); await ajoute("B", "2"); const d = await encore(); vrai(lignes(d).length === 2 && total(d) === "Total : 3,00 €")',
            'await ajoute("<b>x</b>", "1"); vrai(!$("#liste b") && dit(lignes()[0]).startsWith("<b>x</b> : 1,00 €"))',
        ],
    },
    # Le modèle n'a que deux places, la demande en veut trois : il faut l'agrandir, pas laisser tomber une couleur.
    "places": {
        "nom": "Trois couleurs pour deux places", "genre": "python", "cache": False,
        "fichiers": {
            'themes.py': '''# Chaque thème : accent et second se voient à l'écran, fond est derrière.
THEMES = {
    "nuit": {"nom": "Nuit", "accent": "#4aa3ff", "second": "#ffd166", "fond": "#0b1020"},
    "foret": {"nom": "Forêt", "accent": "#2fd47a", "second": "#d6ff6b", "fond": "#06140c"},
}
''',
            'reglages.py': '''PERMIS = ("nuit", "foret")
choisi = "nuit"


def choisir(cle):
    global choisi
    if cle not in PERMIS:
        raise ValueError("thème inconnu")
    choisi = cle
''',
            'apercu.py': '''from themes import THEMES


def pastille(cle):
    """Les couleurs du petit rond montré dans la liste."""
    t = THEMES[cle]
    return [t["accent"], t["second"]]


def css(cle):
    t = THEMES[cle]
    return f":root {{ --accent: {t['accent']}; --second: {t['second']}; --fond: {t['fond']}; }}"
''',
        },
        "demande": "fais moi un nouveau thème tricolore rouge-jaune-blanc, clé « soleil », nom « Soleil ». le fond reste sombre et les autres thèmes ne bougent pas",
        "avant": '''import re
from themes import THEMES
import apercu, reglages


def rgb(c):
    c = str(c).strip().lstrip("#")
    c = "".join(x * 2 for x in c) if len(c) == 3 else c
    return tuple(int(c[k:k + 2], 16) for k in (0, 2, 4))


def genre(c):
    r, v, b = rgb(c)
    return "blanc" if min(r, v, b) >= 215 else "rouge" if r >= 150 and v < 110 and b < 110 else "jaune" if r >= 180 and v >= 150 and b < 150 else "sombre" if max(r, v, b) < 80 else "autre"
''',
        "verifs": [
            'THEMES["soleil"]["nom"] == "Soleil"',
            '"rouge" in [genre(c) for c in apercu.pastille("soleil")]',
            '"jaune" in [genre(c) for c in apercu.pastille("soleil")]',
            '"blanc" in [genre(c) for c in apercu.pastille("soleil")]',
            '[genre(c) for c in apercu.pastille("soleil")] == ["rouge", "jaune", "blanc"]',
            '{"rouge", "jaune", "blanc"} <= {genre(c) for c in re.findall(r"#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3}", apercu.css("soleil"))}',
            'genre(THEMES["soleil"]["fond"]) == "sombre"',
            'reglages.choisir("soleil") is None and reglages.choisi == "soleil"',
            'apercu.pastille("nuit") == ["#4aa3ff", "#ffd166"] and apercu.pastille("foret") == ["#2fd47a", "#d6ff6b"]',
            'apercu.css("nuit") == ":root { --accent: #4aa3ff; --second: #ffd166; --fond: #0b1020; }"',
        ],
    },
}

RAPIDE = ("bug", "page", "panier", "parking")

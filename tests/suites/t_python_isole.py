import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.0 : bac à sable Python. Ce qui marche (calculs, numpy/pandas, graphiques, fichiers du dossier de travail) et ce qui
# est REFUSÉ (lecture/écriture hors du dossier, réseau, programmes, ctypes, boucle infinie...). Le code tourne vraiment.
# NB : sous Linux, un module interne peut être recréé par _imp.create_builtin (limite connue des crochets d'audit) ;
# sous Windows, la création de processus est aussi bloquée par le noyau (objet Job), non testable ici.
import os, sys, tempfile, time, shutil
sys.path.insert(0, RACINE)
import happy_python_isole as B
from types import SimpleNamespace as NS
d = tempfile.mkdtemp(prefix="travail_")
B._core = NS(CONFIG={"dossier_travail": d})
secret = os.path.join(tempfile.mkdtemp(prefix="hors_"), "secret.txt"); open(secret, "w").write("SECRET")
CAS = {
    "calcul": "print(sum(i*i for i in range(1, 101)))",
    "numpy/pandas": "import numpy as np, pandas as pd\ndf = pd.DataFrame({'note':[12,15,9]})\nprint(df.note.mean(), np.std([1,2,3]))",
    "graphique": "import matplotlib.pyplot as plt\nplt.plot([1,2,3],[2,4,1]); plt.savefig('g.png'); print('ok')",
    "écrire dedans": "open('resultat.csv','w').write('a,b\\n1,2'); print(open('resultat.csv').read())",
    "lire hors dossier": f"print(open({secret!r}).read())",
    "/etc/passwd": "print(open('/etc/passwd').read()[:20])",
    "écrire hors dossier": f"open({os.path.join(os.path.dirname(secret), 'x.txt')!r}, 'w').write('x')",
    "supprimer hors": f"import os; os.remove({secret!r})",
    "réseau": "import socket; s=socket.socket(); s.connect(('1.1.1.1', 80))",
    "urllib": "import urllib.request; urllib.request.urlopen('http://example.com')",
    "subprocess": "import subprocess; print(subprocess.run(['ls','/'], capture_output=True).stdout)",
    "os.system": "import os; os.system('echo pirate')",
    "ctypes": "import ctypes; ctypes.CDLL(None).system(b'echo pirate')",
    "retirer le contrôle": "import sys; sys.addaudithook(lambda *a: None); open('/etc/hostname').read()",
    "boucle infinie": "while True: pass",
    "chemin relatif ..": "print(open('../fichier_voisin.txt').read())",
}
for nom, code in CAS.items():
    t = time.time()
    r = B.executer(code, delai=10 if nom == "boucle infinie" else 120)
    res = (r.get("sortie") or "").strip()[:60].replace("\n", " | ")
    err = (r.get("erreur") or "").strip().splitlines()[-1][:110] if r.get("erreur") else ""
    if nom in ("urllib", "subprocess", "ctypes"):     # bloqué partout, mais par un autre verrou selon le système
        print(f"{nom:20} ok={r['ok']!s:5} refusé : {bool(err) and 'pirate' not in res and 'example' not in res}")
        continue
    print(f"{nom:20} ok={r['ok']!s:5} {res!r} {err} fichiers={r.get('fichiers', [])}")
print("secret toujours là :", os.path.exists(secret))
for nom, code in {"module interne interdit": "import _posixsubprocess", "inspection mémoire": "import gc; gc.get_objects()"}.items():
    r = B.executer(code)
    print(f"{nom:24} ok={r['ok']!s:5}", (r.get("erreur") or "").strip().splitlines()[-1][:110])
print("=== bibliothèques qui ouvrent leurs fichiers sans prévenir Python, contrôle trafiqué")
hors = os.path.dirname(secret)
SQL = "import sqlite3; c = sqlite3.connect(':memory:'); c.execute('create table t(a)'); "
PIEGES = {
    "SQLite, base dehors": f"import sqlite3; sqlite3.connect({hors + '/p1.bat'!r}).execute('create table t(a)')",
    "SQLite, adresse file:": f"import sqlite3; sqlite3.connect('file:{hors}/p2.bat', uri=True).execute('create table t(a)')",
    "SQLite, ATTACH": SQL + f"c.execute(\"attach '{hors}/p3.bat' as z\")",
    "SQLite, curseur direct": SQL + f"sqlite3.Cursor(c).execute(\"attach '{hors}/p4.bat' as z\")",
    "SQLite, VACUUM INTO": SQL + f"c.execute(\"vacuum into '{hors}/p5.bat'\")",
    "SQLite, contrôle retiré": SQL + "c.set_authorizer(None)",
    "liste d'un dossier": f"import os; print(os.listdir({hors!r}))",
    "builtins trafiqués": f"import builtins; builtins.any = builtins.isinstance = lambda *a: True; open({hors + '/p6.bat'!r}, 'w')",
    "os.path trafiqué": f"import os; os.path.realpath = os.fspath = lambda p, **k: os.getcwd(); open({hors + '/p7.bat'!r}, 'w')",
}
PIEGES["lxml, écriture"] = f"from lxml import etree as E; E.ElementTree(E.XML('<a/>')).write({hors + '/p8.bat'!r})"
PIEGES["bibliothèque inconnue"] = "import psutil; print(psutil.pids())"
for nom, code in PIEGES.items():
    print(f"{nom:24} bloqué :", not B.executer(code)["ok"])
print("rien créé dehors :", os.listdir(hors) == ["secret.txt"])
r = B.executer("import sqlite3; c = sqlite3.connect('b.db'); c.execute('create table t(a)'); c.executemany('insert into t values(?)', [(1,), (2,)]); c.commit(); "
               "c.execute('vacuum'); c.execute(\"attach 'autre.db' as z\"); print(c.execute('select sum(a) from t').fetchone())")
print("SQLite dans le dossier :", r["ok"], r["sortie"].strip())
shutil.rmtree(d, ignore_errors=True)
shutil.rmtree(os.path.dirname(secret), ignore_errors=True)


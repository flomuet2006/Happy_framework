import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.2 : une appli écrite par l'IA est essayée dans la vraie page, puis corrigée si elle plante ou n'affiche rien.
# Le modèle est remplacé par des réponses toutes prêtes. Suite ignorée sans playwright ou sans navigateur.
import os, sys, threading, time
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_essai_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import ouvrir, page_prete
import happy as j
import happy_applis_essai as E
import happy_serveur as S

AP, REP, DEMANDES = j._applis, [], []


def modele(**k):
    DEMANDES.append(k["messages"][-1]["content"])
    return NS(choices=[NS(message=NS(content=REP.pop(0), tool_calls=None))], usage=None)


j._local = None
j.client_ia = NS(chat=NS(completions=NS(create=modele)), models=NS(list=lambda: NS(data=[])))
j._REMPLACEMENT["dernier_controle"] = time.time()
AP._attente_groq = lambda *a: 0


def appli(corps, js):
    return ("<!doctype html>\n<html><head><title>T</title>\n<style>body{background:#111;color:#eee}</style></head>\n"
            f"<body>{corps}\n<script>\n{js}\n</script></body></html>")


def bloc(avant, apres):
    return f"<<<<<<< AVANT\n{avant}\n=======\n{apres}\n>>>>>>> APRES"


TOILE = "<h1>Serpent</h1><canvas width=300 height=300></canvas><button>Jouer</button>"
SERPENT = ("const c=document.querySelector('canvas'),x=c.getContext('2d');let s=[5,5];function des(){x.fillStyle='#222';x.fillRect(0,0,300,300);"
           "x.fillStyle='#0f0';x.fillRect(s[0]*15,s[1]*15,15,15);}document.querySelector('button').onclick=()=>setInterval(()=>{s[0]=(s[0]+1)%20;des();},100);")
DESSIN = ("const c=document.querySelector('canvas'),x=c.getContext('2d');let p=0;c.onpointerdown=e=>{p=1;x.beginPath();x.moveTo(e.offsetX,e.offsetY)};"
          "c.onpointermove=e=>{if(p){x.strokeStyle='#fff';x.lineWidth=5;x.lineTo(e.offsetX,e.offsetY);x.stroke()}};c.onpointerup=()=>p=0;")
CUBE = ("const s=new THREE.Scene(),c=new THREE.PerspectiveCamera(50,1,.1,99);c.position.z=4;const r=new THREE.WebGLRenderer();r.setSize(400,400);"
        "document.body.appendChild(r.domElement);s.add(new THREE.Mesh(new THREE.BoxGeometry(),new THREE.MeshBasicMaterial({color:0xff8800})));"
        "(function b(){requestAnimationFrame(b);r.render(s,c)})();")
PLANTE = appli("<h1>X</h1><button>Go</button>", "document.querySelector('button').onclick=()=>zut();")
CAS = [
    ("bon jeu", [appli(TOILE, SERPENT + "des();")]),
    ("dessin libre, toile vide au départ", [appli("<canvas width=500 height=400></canvas><button>Effacer</button>", DESSIN)]),
    ("cube en 3D", [appli("<h2>Cube</h2>", CUBE)]),
    ("« await » hors d'une fonction async", [appli("<h1>Memory</h1><p></p>", "function go(){const r=await jarvis.lire('r');document.querySelector('p').textContent='Record '+r;}\ngo();")]),
    ("« var » inattendu", [appli(TOILE, "let a = \nvar b=2;\n" + SERPENT + "des();"), bloc("let a = \nvar b=2;", "let b=2;")]),
    ("toile jamais dessinée", [appli(TOILE, SERPENT.replace("setInterval(", "void (")), bloc("<script>", "<script>\nsetTimeout(()=>des(),0);")]),
    ("écran vide sans erreur, réécrit", [appli("<div id=jeu></div>", "let n=1;"), bloc("<div id=jeu></div>", "<div id=jeu> </div>"), appli(TOILE, SERPENT + "des();")]),
    ("jeu de serpent jamais effacé", [appli(TOILE, SERPENT.replace("x.fillStyle='#222';x.fillRect(0,0,300,300);", "") + "des();"),
                                               bloc("x.fillStyle='#0f0'", "x.fillStyle='#222';x.fillRect(0,0,300,300);x.fillStyle='#0f0'")]),
    ("jeu de serpent immobile", [appli(TOILE, SERPENT.replace("setInterval(", "void (") + "des();"), bloc("void (", "setInterval(")]),
    ("jeu du morpion, rien ne bouge tout seul", [appli("<canvas width=300 height=300></canvas>", "const x=document.querySelector('canvas').getContext('2d');x.fillStyle='#fff';x.fillRect(100,0,4,300);x.fillRect(200,0,4,300);")]),
    ("clic qui plante, jamais corrigé", [PLANTE, "rien", "rien", PLANTE, PLANTE]),
]

print("=== 1) « async » oublié, sans IA")
for code in ("f=()=>{await x()}", "async function f(){await x()}", "b.onclick=async()=>{await 1}", "function f(){if(a){await 1}}", "class A{m(){await 1}}",
             "f=()=>{x('await {')}"):
    print("  ", code, "->", E.rendre_async(f"<script>{code}</script>")[8:-9])

serveur, url = S.lancer_serveur()
print("\n=== 2) sans page ouverte : l'appli est livrée sans essai")
E.DELAI_PAGE_S = 0.3
REP[:] = [appli("<h1>A</h1>", "")]
print("  ", AP.creer_appli("une page simple"))
AP.supprimer(AP.liste()[0]["id"])
E.DELAI_PAGE_S = 8


def attendre(page, fait, s=60):
    t = time.time()
    while not fait() and time.time() - t < s:
        page.wait_for_timeout(150)


with sync_playwright() as pw:
    page = page_prete(ouvrir(pw), url)
    print("\n=== 3) création : essai, correction, nouvel essai")
    for nom, reponses in CAS:
        REP[:], sortie = reponses, {}
        DEMANDES.clear()
        threading.Thread(target=lambda: sortie.update(AP._creer("un " + nom)), daemon=True).start()
        attendre(page, lambda: sortie)
        constat = [l[2:] for l in "\n".join(DEMANDES[1:2]).split("\n") if l.startswith("- ")]
        print(f"   {nom} | demandes à l'IA : {len(DEMANDES)}" + (f"\n      constaté : {constat[0][:150]}" if constat else ""))
        print("     ", str(sortie.get("message"))[:150])
        if nom != CAS[-1][0]:
            AP.supprimer(sortie.get("id"))
    page.wait_for_timeout(600)
    print("   page Applis ouverte toute seule :", page.is_visible("#ap-cadre"), "| titre :", page.text_content("#ap-titre"))

    print("\n=== 4) appli déjà là qui n'affiche rien : bandeau, puis « Réparer »")
    with open(AP._chemin(AP.liste()[0]["id"]), "w", encoding="utf-8") as f:
        f.write(appli("<div></div>", "let a=1;"))
    page.evaluate("document.querySelector('.ap-item').click()")
    attendre(page, lambda: page.is_visible("#ap-erreur"), 12)
    print("  ", " ".join(page.inner_text("#ap-erreur").split()))
    REP[:] = [appli(TOILE, SERPENT + "des();")]
    page.click("#ap-reparer")
    attendre(page, lambda: page.is_disabled("#ap-reparer"), 5)
    attendre(page, lambda: not page.is_disabled("#ap-reparer"))
    print("  ", page.text_content("#ap-msg"))
    page.wait_for_timeout(4000)
    print("   bandeau encore affiché :", page.is_visible("#ap-erreur"), "| cadre d'essai retiré :", page.locator("#ap-essai").count() == 0)
serveur.shutdown()

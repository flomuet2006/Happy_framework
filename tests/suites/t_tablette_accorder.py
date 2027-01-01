import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# La page de la tablette se met à jour sans tout remplacer : quand une ligne change de forme, les suivantes restent à leur place (« tagName » sur undefined, 10.5).
import os, re, sys
sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from playwright.sync_api import sync_playwright
from page_test import ouvrir

with open(os.path.join(RACINE, "web", "holo-tablette.js"), encoding="utf-8") as f:
    accorder = re.search(r"^function accorder\(a, b\) \{.*?^\}", f.read(), re.M | re.S).group(0)
ESSAI = "([avant, apres]) => { " + accorder + """
  const d = document.body; d.innerHTML = `<section>${avant}</section><section>${apres}</section>`; const [a, b] = d.children, garde = a.querySelector("button");
  try { accorder(a, b); } catch (e) { return String(e); } return [d.children[0].innerHTML.replaceAll(` class="" style=""`, ""), garde && garde === d.children[0].querySelector("button")]; }"""
with sync_playwright() as pw:
    p = ouvrir(pw).new_page()
    for nom, avant, apres in (("un chiffre change, le bouton reste le même", "<p>1</p><button>ok</button>", "<p>2</p><button>ok</button>"),
                              ("la première ligne change de forme", "<p>1</p><p>2</p><p>3</p>", "<div>a</div><p>b</p><p>c</p>"),
                              ("toutes changent de forme", "<p>1</p><p>2</p><p>3</p>", "<div>a</div><div>b</div><div>c</div>"),
                              ("celle du milieu", "<p>1</p><p>2</p><button>ok</button>", "<p>1</p><i>b</i><button>fini</button>")):
        print(nom, ":", p.evaluate(ESSAI, [avant, apres]))
sys.stdout.flush(); os._exit(0)

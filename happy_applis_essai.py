"""
H.A.P.P.Y. 10.2 -- ESSAYER UNE MINI-APPLI AVANT DE LA MONTRER
==============================================================
Une appli écrite par l'IA peut être refusée par le navigateur (« await is only valid in async functions »), ou s'ouvrir
sur un écran vide sans la moindre erreur. HAPPY l'essaie donc d'abord, dans la page, dans le même bac à sable que
d'habitude : il la charge, appuie sur « Jouer », sur les flèches, sur quelques boutons, puis regarde s'il y a une erreur
et si quelque chose est vraiment affiché. happy_applis se sert du compte rendu pour la faire corriger.

    mesure    JS_MESURE  : qu'est-ce qui se voit ? (texte lisible, boutons, images, blocs, dessin dans les <canvas>)
    essai     PONT_ESSAI : la version du pont utilisée pendant l'essai (rien n'est enregistré)
    échange   demander() : envoie l'appli à la page et attend le compte rendu ; rapporter() : le reçoit
    lecture   bilan()    : compte rendu -> liste de défauts, du plus grave au moins grave
    sans IA   rendre_async() : ajoute les « async » oubliés, la faute la plus courante
"""
import re
import secrets
import threading
import time

DELAI_PAGE_S = 4               # la page doit dire « je m'en occupe » dans ce délai, sinon aucun essai possible
DELAI_ESSAI_S = 14
GAMMES = {"vide": 4, "erreur": 3, "dessin": 1}      # gravité de chaque genre de défaut

# Ce qui se voit VRAIMENT à l'écran. Un <canvas> compte s'il n'est pas d'une seule couleur ; un texte, si sa couleur se
# distingue du fond.
JS_MESURE = r"""
const vraiGetContext=HTMLCanvasElement.prototype.getContext;
HTMLCanvasElement.prototype.getContext=function(t,o){return vraiGetContext.call(this,t,/webgl/.test(t)?Object.assign({},o,{preserveDrawingBuffer:true}):o);};
const couleur=s=>{const m=String(s).match(/[\d.]+/g);return m?[+m[0],+m[1],+m[2],m.length>3?+m[3]:1]:[0,0,0,0];};
const fondDe=e=>{for(;e;e=e.parentElement){const s=getComputedStyle(e);if(s.backgroundImage!=="none")return null;const c=couleur(s.backgroundColor);if(c[3]>.1)return c;}return[255,255,255,1];};
const ecart=(a,b)=>Math.abs(a[0]-b[0])+Math.abs(a[1]-b[1])+Math.abs(a[2]-b[2]);
const visible=e=>{const r=e.getBoundingClientRect();if(r.width<3||r.height<3||r.bottom<=0||r.right<=0||r.top>=innerHeight||r.left>=innerWidth)return null;
for(let p=e;p;p=p.parentElement){const s=getComputedStyle(p);if(s.visibility==="hidden"||s.display==="none"||+s.opacity<.05)return null;}return r;};
const uni=c=>{try{const l=Math.min(c.width,900),h=Math.min(c.height,900);if(!l||!h)return true;const k=document.createElement("canvas");k.width=l;k.height=h;
const x=vraiGetContext.call(k,"2d",{willReadFrequently:true});x.drawImage(c,0,0,l,h);const d=x.getImageData(0,0,l,h).data;
for(let i=4;i<d.length;i+=4)if(Math.abs(d[i]-d[0])+Math.abs(d[i+1]-d[1])+Math.abs(d[i+2]-d[2])+Math.abs(d[i+3]-d[3])>12)return false;return true;}catch(e){return false;}};
const mesurer=()=>{const m={textes:0,commandes:0,images:0,blocs:0,toiles:0,toilesVides:0,aireVide:0,sansTaille:0};if(!document.body)return m;
for(const e of document.body.querySelectorAll("*")){const n=e.tagName.toLowerCase();if(n==="script"||n==="style")continue;
if(n==="canvas"){const b=e.getBoundingClientRect();if(!e.width||!e.height||((b.width<3||b.height<3)&&getComputedStyle(e).display!=="none"&&e.offsetParent)){m.sansTaille++;continue;}}
const r=visible(e);if(!r)continue;
if(n==="canvas"){m.toiles++;if(uni(e)){m.toilesVides++;m.aireVide=Math.max(m.aireVide,r.width*r.height/(innerWidth*innerHeight));}continue;}
if(/^(button|input|select|textarea)$/.test(n)){m.commandes++;continue;}
if(n==="img"||n==="svg"||n==="video"){m.images++;continue;}
const f=fondDe(e),s=getComputedStyle(e);
for(const t of e.childNodes)if(t.nodeType===3&&t.data.trim()&&(!f||ecart(couleur(s.color),f)>40)){m.textes+=t.data.trim().length;break;}
const c=couleur(s.backgroundColor);if(e.parentElement&&(s.backgroundImage!=="none"||c[3]>.1)){const g=fondDe(e.parentElement);if(!g||s.backgroundImage!=="none"||ecart(c,g)>20)m.blocs++;}}
m.vide=!m.textes&&!m.commandes&&!m.images&&!m.blocs&&m.toiles===m.toilesVides;return m;};
""".strip()

# Le pont de l'essai : mêmes noms que le vrai (jarvis.sauver…) mais la mémoire reste dans la page, et les boîtes de
# dialogue répondent toutes seules. « ligne » est celle du fichier servi : bilan() la ramène à celle de l'appli.
PONT_ESSAI = "<script>(()=>{" + JS_MESURE + r"""
const memoire={},erreurs=[];let images=0;const suite=()=>{images++;requestAnimationFrame(suite);};requestAnimationFrame(suite);
window.jarvis={sauver:async(c,v)=>{memoire[c]=JSON.stringify(v);return true;},lire:async c=>c in memoire?JSON.parse(memoire[c]??"null"):null,dire:()=>{}};
window.alert=()=>{};window.confirm=()=>true;window.prompt=(q,d)=>d||"1";
const noter=(t,l)=>{if(erreurs.length<4&&!erreurs.some(e=>e.texte===t))erreurs.push({texte:String(t).slice(0,300),ligne:l||0});};
addEventListener("error",e=>{if(e.message&&!/ResizeObserver loop/.test(e.message))noter(e.message,e.lineno);});
addEventListener("unhandledrejection",e=>{const r=e.reason||{},l=/:(\d+):\d+\)?/.exec(String(r.stack||"").split("\n")[1]||"");noter(r.message||String(e.reason),l?+l[1]:0);});
const pause=ms=>new Promise(r=>setTimeout(r,ms));
const touche=k=>{for(const t of["keydown","keyup"])(document.activeElement||document.body).dispatchEvent(new KeyboardEvent(t,{key:k===" "?" ":k,code:k===" "?"Space":k,bubbles:true,cancelable:true}));};
const glisser=c=>{const r=c.getBoundingClientRect(),p=(t,x,y,b)=>{const o={bubbles:true,cancelable:true,clientX:r.left+r.width*x,clientY:r.top+r.height*y,buttons:b,pointerId:1,isPrimary:true};
try{c.dispatchEvent(new PointerEvent("pointer"+t,o));}catch(e){}c.dispatchEvent(new MouseEvent("mouse"+t,o));};p("down",.4,.4,1);p("move",.5,.5,1);p("move",.6,.55,1);p("up",.6,.55,0);};
// Suit le plus grand <canvas> pendant que le jeu tourne : combien de points changent, et combien reviennent à leur couleur d'avant.
const suivre=async()=>{const c=[...document.querySelectorAll("canvas")].filter(visible).sort((a,b)=>b.width*b.height-a.width*a.height)[0];if(!c)return null;
const l=Math.min(200,c.width),h=Math.min(200,c.height),k=document.createElement("canvas");k.width=l;k.height=h;const x=vraiGetContext.call(k,"2d",{willReadFrequently:true});x.imageSmoothingEnabled=false;
const lire=()=>{x.clearRect(0,0,l,h);x.drawImage(c,0,0,l,h);return new Uint32Array(x.getImageData(0,0,l,h).data.buffer.slice(0));};
const debut=lire(),change=new Uint8Array(debut.length);let avant=debut,pas=0,grandit=0,revenus=0;
for(let i=0;i<22;i++){if(i%4===0)touche(i%8?"ArrowDown":"ArrowRight");await pause(110);const a=lire();let bouge=0,neufs=0;
for(let p=0;p<a.length;p++){if(a[p]!==avant[p])bouge++;if(a[p]!==debut[p]){if(!change[p]){change[p]=1;neufs++;}}else if(change[p]===1){change[p]=2;revenus++;}}
if(bouge)pas++;if(neufs)grandit++;avant=a;}
return{pas,grandit,revenus,changes:change.reduce((n,v)=>n+(v?1:0),0)};};
const DEPART=/jouer|jeu|start|play|commenc|d[ée]mar|lancer|nouvelle|go\b|▶/i,RISQUE=/supprim|effac|reset|r[ée]initialis|vider|quitter|pause|stop/i;
const boutons=()=>[...document.querySelectorAll("button,[onclick],input[type=button]")].filter(b=>!b.disabled&&visible(b));
const nom=b=>(b.textContent||b.value||"").trim();
addEventListener("load",async()=>{await pause(700);const avant=mesurer();
const depart=boutons().find(b=>DEPART.test(nom(b))&&!RISQUE.test(nom(b)));if(depart){depart.click();await pause(400);}
let apres=mesurer();
let jeu=null;try{jeu=await suivre();}catch(e){}
if(!jeu){for(const k of["ArrowRight","ArrowDown"]){touche(k);await pause(120);}await pause(500);}
const suivant=mesurer();if(suivant.toilesVides<apres.toilesVides||apres.vide)apres=suivant;
if(apres.toilesVides){for(const c of document.querySelectorAll("canvas"))if(visible(c))glisser(c);touche(" ");touche("Enter");await pause(500);const m=mesurer();if(m.toilesVides<apres.toilesVides||apres.vide)apres=m;}
let n=0;for(const b of boutons()){if(n>=6)break;if(b===depart||RISQUE.test(nom(b)))continue;n++;try{b.click();}catch(e){}await pause(90);}
await pause(400);parent.postMessage({jarvis:"essai",rapport:{erreurs,avant,apres,jeu,depart:depart?nom(depart).slice(0,40):"",images,cachee:document.hidden}},"*");});
})();</script>"""

# Jeux où quelque chose bouge tout seul, et ceux où laisser une trace est voulu.
_RE_ACTION = re.compile(r"serpent|snake|tetris|pong|casse[- ]briques?|breakout|flappy|space|pac-?man|course|asteroid", re.I)
_RE_JEU = re.compile(r"\bjeux?\b|\bgame\b|" + _RE_ACTION.pattern, re.I)
_RE_TRACE = re.compile(r"\btron\b|tra[iî]n[ée]e|dessin|paint|peint|labyrinthe", re.I)

_attentes = {}                 # jeton -> {"html", "vue": Event, "fini": Event, "rapport"}
_verrou = threading.Lock()


def html_essai(jeton: str):
    """Le code de l'appli à l'essai (servi par la même adresse que les autres), ou None."""
    a = _attentes.get(str(jeton or ""))
    return a["html"] if a else None


def rapporter(jeton: str, rapport) -> bool:
    """La page répond : d'abord « je m'en occupe » (rapport vide), puis le compte rendu."""
    a = _attentes.get(str(jeton or ""))
    if not a:
        return False
    if isinstance(rapport, dict) and rapport:
        a["rapport"] = rapport
        a["fini"].set()
    a["vue"].set()
    return True


def demander(html: str, prevenir) -> dict:
    """Fait essayer l'appli par la page ouverte. {} si aucune page n'a pu le faire."""
    jeton = secrets.token_hex(8)
    a = {"html": html, "vue": threading.Event(), "fini": threading.Event(), "rapport": None}
    with _verrou:
        _attentes[jeton] = a
    try:
        prevenir(jeton)
        if not a["vue"].wait(DELAI_PAGE_S):
            return {}
        a["fini"].wait(DELAI_ESSAI_S)
        # la page l'a chargée mais l'appli n'a jamais rendu la main : elle est bloquée
        return a["rapport"] or {"bloquee": True}
    finally:
        with _verrou:
            _attentes.pop(jeton, None)


def _nombre(d, cle) -> float:
    v = d.get(cle) if isinstance(d, dict) else 0
    return float(v) if isinstance(v, (int, float)) else 0.0


def bilan(rapport: dict, html: str = "", lignes_ajoutees: int = 0, demande: str = "") -> list:
    """[{"genre": "vide"|"erreur"|"dessin", "texte": pour l'utilisateur, "detail": pour l'IA}], le plus grave d'abord."""
    defauts = []
    if rapport.get("bloquee"):
        return [{"genre": "erreur", "texte": "l'appli se bloque au démarrage",
                 "detail": "L'appli ne finit jamais de se charger : cherche une boucle sans fin."}]
    source = html.split("\n")
    for e in [x for x in (rapport.get("erreurs") or []) if isinstance(x, dict)][:4]:
        texte = re.sub(r"\s+", " ", str(e.get("texte") or "erreur inconnue"))[:300]
        n = int(_nombre(e, "ligne")) - lignes_ajoutees
        autour = ""
        if 0 < n <= len(source):
            autour = f" Ligne {n} du fichier :\n" + "\n".join(x[:400] for x in source[max(0, n - 3):n + 2])
        defauts.append({"genre": "erreur", "texte": texte, "detail": f"Erreur JavaScript : « {texte} »." + autour})
    apres = rapport.get("apres") if isinstance(rapport.get("apres"), dict) else {}
    if not apres:
        return defauts
    depart = str(rapport.get("depart") or "")
    quand = f"après un clic sur « {depart} »" if depart else "à l'ouverture"
    if apres.get("vide"):
        defauts.insert(0, {"genre": "vide", "texte": "l'écran reste vide",
                           "detail": f"L'écran est entièrement vide {quand} : ni texte lisible, ni bouton, ni dessin. Vérifie que le script "
                                     "s'exécute, que les éléments ont une taille et que leur couleur se distingue du fond."})
    elif _nombre(rapport, "images") >= 5 and not rapport.get("cachee"):
        # sans image dessinée (fenêtre réduite), un <canvas> vide ne prouve rien
        if _nombre(apres, "sansTaille") and not _nombre(apres, "toiles"):
            defauts.append({"genre": "dessin", "texte": "la zone de jeu n'a pas de taille",
                            "detail": f"Le <canvas> a une largeur ou une hauteur nulle {quand} : donne-lui une taille fixe (attributs width et "
                                      "height) et une taille CSS visible."})
        elif _nombre(apres, "toilesVides") and _nombre(apres, "toilesVides") == _nombre(apres, "toiles") and _nombre(apres, "aireVide") > 0.08:
            defauts.append({"genre": "dessin", "texte": "la zone de dessin reste vide",
                            "detail": f"Le <canvas> reste d'une seule couleur {quand}, même après les flèches et un glissement de souris : dessine "
                                      "la première image dès l'ouverture, redessine-la après chaque changement de taille, et vérifie que la boucle démarre."})
        elif _RE_JEU.search(demande) and isinstance(rapport.get("jeu"), dict):
            defauts += _bilan_jeu(rapport["jeu"], demande)
    return defauts


def _bilan_jeu(jeu: dict, demande: str) -> list:
    """Un jeu peut s'afficher sans erreur et rester injouable : image jamais effacée, ou rien qui bouge."""
    changes, revenus = _nombre(jeu, "changes"), _nombre(jeu, "revenus")
    if _nombre(jeu, "grandit") >= 5 and revenus < 0.08 * changes and not _RE_TRACE.search(demande):
        return [{"genre": "dessin", "texte": "le jeu laisse une traînée : l'image d'avant n'est jamais effacée",
                 "detail": "Pendant la partie, rien n'est jamais effacé à l'écran : ce qui bouge laisse une traînée. À CHAQUE pas, repeins d'abord TOUTE la "
                           "zone de jeu avec la couleur du fond, puis dessine l'état actuel. Pour un serpent : ajoute la tête, retire la queue sauf quand il "
                           "mange ; une seule pomme à la fois, replacée seulement quand elle est mangée (case de la tête === case de la pomme, en nombres "
                           "entiers) ; le score augmente à ce moment-là ; mur ou corps touché = fin de partie avec « Rejouer »."}]
    if not _nombre(jeu, "pas") and _RE_ACTION.search(demande):
        return [{"genre": "dessin", "texte": "le jeu ne bouge pas",
                 "detail": "Après un clic sur le bouton de départ et les flèches, rien ne bouge : vérifie que la boucle de jeu démarre et que les touches "
                           "(event.key === 'ArrowRight'…) sont écoutées sur document."}]
    return []


def gravite(defauts: list) -> int:
    return sum(GAMMES.get(d["genre"], 1) for d in defauts)


# ------------------------------------------------------------------ correction sans IA
_RE_A_CACHER = re.compile(r"""//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'""", re.S)
_RE_ENTETE = re.compile(r"(?P<async>\basync\b\s*)?(?:\bfunction\b\s*\*?\s*\w*\s*\([^{}]*\)|\([^(){}]*\)\s*=>|[\w$]+\s*=>|"
                        r"(?<![\w$.])(?!(?:if|for|while|switch|catch|with|function|async)\b)[\w$]+\s*\([^(){}]*\))\s*$")


def rendre_async(html: str) -> str:
    """Ajoute « async » aux fonctions qui utilisent « await » sans le dire. Le texte revient inchangé si tout va bien."""
    def corriger(m):
        code = m.group(2)
        for _ in range(20):
            net = _RE_A_CACHER.sub(lambda x: re.sub(r"[^\n]", " ", x.group(0)), code)
            pile, ajout = [], None
            for x in re.finditer(r"[{}]|\bawait\b", net):
                if x.group(0) == "{":
                    e = _RE_ENTETE.search(net[max(0, x.start() - 300):x.start()])
                    pile.append((max(0, x.start() - 300) + e.start(), bool(e.group("async"))) if e else None)
                elif x.group(0) == "}":
                    if pile:
                        pile.pop()
                else:
                    f = next((p for p in reversed(pile) if p), None)
                    if f and not f[1]:
                        ajout = f[0]
                        break
            if ajout is None:
                return m.group(1) + code + m.group(3)
            code = code[:ajout] + "async " + code[ajout:]
        return m.group(0)
    return re.sub(r"(<script(?![^>]*\bsrc\s*=)[^>]*>)(.*?)(</script>)", corriger, html, flags=re.S | re.I)

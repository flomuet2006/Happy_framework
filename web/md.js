// H.A.P.P.Y. — rendu Markdown sûr + coloration syntaxique minimaliste.
// Tout le texte est échappé AVANT d'être transformé : aucune balise de l'IA n'atteint le DOM.

export const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// ------------------------------------------------------------
// Coloration (4 familles : mot-clé, chaîne, commentaire, nombre)
// ------------------------------------------------------------
const MOTS = {
  python: "False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield match case self cls print len range str int float dict list set tuple bool",
  javascript: "async await break case catch class const continue debugger default delete do else export extends finally for function if import in instanceof let new of return static super switch this throw try typeof var void while with yield true false null undefined console",
  sql: "select from where insert update delete create table alter drop join left right inner outer on group by order having limit offset union distinct as and or not null primary key foreign references index values into set default constraint unique",
  c: "auto break case char const continue default do double else enum extern float for goto if inline int long register return short signed sizeof static struct switch typedef union unsigned void volatile while bool true false NULL include define",
  bash: "if then else elif fi for while do done case esac function return local export source echo cd exit set unset read test",
  powershell: "if else elseif foreach for while do switch function param return try catch finally throw break continue begin process end Write-Host Get-ChildItem Set-Location $true $false $null",
  java: "abstract assert boolean break byte case catch char class const continue default do double else enum extends final finally float for if implements import instanceof int interface long new package private protected public return short static super switch this throw throws try void volatile while true false null var",
  go: "break case chan const continue default defer else fallthrough for func go goto if import interface map package range return select struct switch type var true false nil",
  rust: "as break const continue crate else enum extern false fn for if impl in let loop match mod move mut pub ref return self Self static struct super trait true type unsafe use where while async await dyn",
  php: "abstract and array as break case catch class clone const continue declare default do echo else elseif extends final finally for foreach function global if implements include interface namespace new or private protected public require return static switch throw trait try use var while true false null",
  ruby: "alias and begin break case class def defined do else elsif end ensure false for if in module next nil not or redo rescue retry return self super then true undef unless until when while yield puts",
  yaml: "true false null yes no on off",
  json: "true false null",
  css: "important inherit initial none auto",
  csharp: "abstract as base bool break byte case catch char checked class const continue decimal default delegate do double else enum event explicit extern false finally fixed float for foreach goto if implicit in int interface internal is lock long namespace new null object operator out override params private protected public readonly ref return sbyte sealed short sizeof static string struct switch this throw true try typeof uint ulong unchecked unsafe ushort using var virtual void volatile while async await",
};
MOTS.typescript = MOTS.javascript + " interface type enum implements private public protected readonly namespace declare abstract";
MOTS.cpp = MOTS.c + " class namespace template public private protected virtual new delete try catch throw using nullptr";
const MOTS_SET = Object.fromEntries(Object.entries(MOTS).map(([k, v]) => [k, new Set(v.split(" "))]));
const ALIAS = { py: "python", js: "javascript", jsx: "javascript", mjs: "javascript", node: "javascript", ts: "typescript", tsx: "typescript", sh: "bash", shell: "bash", zsh: "bash",
  ps1: "powershell", ps: "powershell", "c++": "cpp", cc: "cpp", cs: "csharp", "c#": "csharp", yml: "yaml", rs: "rust", rb: "ruby", golang: "go", htm: "html", jsonc: "json", scss: "css", text: "", txt: "", auto: "" };
const COM_HASH = new Set(["python", "bash", "powershell", "yaml", "ruby"]);
const COM_SLASH = new Set(["javascript", "typescript", "c", "cpp", "csharp", "java", "go", "rust", "php", "css"]);
const CHAINES = String.raw`"""[\s\S]*?(?:"""|$)|'''[\s\S]*?(?:'''|$)|"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?|` + "`(?:\\\\.|[^`\\\\])*`?";

const regexCache = {};
function regexPour(l) {
  if (regexCache[l]) return regexCache[l];
  let com = "";
  if (COM_HASH.has(l)) com = String.raw`#[^\n]*`;
  if (COM_SLASH.has(l) || l === "php") com = (com ? com + "|" : "") + String.raw`//[^\n]*|/\*[\s\S]*?(?:\*/|$)`;
  if (l === "sql") com = String.raw`--[^\n]*|/\*[\s\S]*?(?:\*/|$)`;
  if (l === "html") com = String.raw`<!--[\s\S]*?(?:-->|$)`;
  const parties = [];
  if (com) parties.push(`(?<c>${com})`);
  if (l === "html") parties.push(String.raw`(?<k></?[A-Za-z][^>\n]*>?)`);
  parties.push(`(?<s>${CHAINES})`, String.raw`(?<n>\b\d[\d_.]*(?:[eE][+-]?\d+)?\b|\b0x[0-9a-fA-F]+\b)`, String.raw`(?<w>[A-Za-z_$][\w$-]*)`);
  return (regexCache[l] = new RegExp(parties.join("|"), "g"));
}

export function normaliserLangage(l) { l = String(l || "").trim().toLowerCase(); return l in ALIAS ? ALIAS[l] : l; }

export function colorier(code, langage) {
  const l = normaliserLangage(langage);
  if (!l || (!MOTS_SET[l] && l !== "html")) return esc(code);
  const mots = MOTS_SET[l] || new Set(), re = regexPour(l), sql = l === "sql";
  let sortie = "", i = 0, m;
  re.lastIndex = 0;
  while ((m = re.exec(code))) {
    if (m[0] === "") { re.lastIndex++; continue; }
    sortie += esc(code.slice(i, m.index)); i = m.index + m[0].length;
    const g = m.groups; let cl = "";
    if (g.c) cl = "tc"; else if (g.k) cl = "tk"; else if (g.s) cl = "ts"; else if (g.n) cl = "tn";
    else if (g.w) {
      const mot = sql ? g.w.toLowerCase() : g.w;
      if (mots.has(mot)) cl = "tk";
      else if (code[i] === "(" && l !== "json") cl = "tf";
    }
    sortie += cl ? `<span class="${cl}">${esc(m[0])}</span>` : esc(m[0]);
  }
  return sortie + esc(code.slice(i));
}

// ------------------------------------------------------------
// Markdown
// ------------------------------------------------------------
const lienSur = u => /^(https?:\/\/|mailto:)/i.test(u);

function inline(t) {
  const codes = [];
  t = t.replace(/`([^`\n]+)`/g, (_, c) => { codes.push(c); return `\u0000${codes.length - 1}\u0000`; });
  t = esc(t);
  // images générées par HAPPY seulement (jamais une image venue d'Internet) ; le jeton est ajouté par code.js
  t = t.replace(/!\[([^\]\n]*)\]\((\/api\/images\/[A-Za-z0-9-]+\.(?:png|jpg|jpeg|webp))\)/g, (_, alt, url) => `<img class="img-ia" alt="${alt}" data-src="${url}">`);
  t = t.replace(/\[([^\]\n]+)\]\(([^)\s]+)\)/g, (m, txt, url) => {
    const u = url.replace(/&amp;/g, "&");
    return lienSur(u) ? `<a href="${esc(u)}" data-externe="1">${txt}</a>` : m;
  });
  t = t.replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, (m, av, u) => `${av}<a href="${u}" data-externe="1">${u}</a>`);
  t = t.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>").replace(/__([^_\n]+)__/g, "<strong>$1</strong>");
  t = t.replace(/(^|[^*\w])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>").replace(/(^|[^_\w])_([^_\n]+)_(?!\w)/g, "$1<em>$2</em>");
  t = t.replace(/~~([^~\n]+)~~/g, "<del>$1</del>");
  return t.replace(/\u0000(\d+)\u0000/g, (_, i) => `<code>${esc(codes[+i])}</code>`);
}

function bloc(code, lang) {
  const l = normaliserLangage(lang);
  if (String(lang || "").toLowerCase() === "mermaid")                // diagramme : dessiné après la réponse (code.js)
    return `<div class="bloc diag"><div class="bloc-t"><span translate="yes">diagramme</span><span><button type="button" data-copier translate="yes">⧉ Code</button><button type="button" data-diag-svg translate="yes">⤓ Enregistrer</button></span></div><div class="diag-zone"></div><pre class="diag-code"><code>${esc(code)}</code></pre></div>`;
  return `<div class="bloc"><div class="bloc-t"><span>${esc(lang || "code")}</span><button type="button" data-copier translate="yes">⧉ Copier</button></div><pre><code>${colorier(code, l)}</code></pre></div>`;
}

/** Une liste et ses sous-listes. Des puces sous un numéro lui appartiennent, même sans retrait, et une ligne vide ne remet pas le compte à un. */
const PUCE = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/;
function liste(lignes, i) {
  const [, retrait, marque] = lignes[i].match(PUCE), base = retrait.length, ordonne = /\d/.test(marque), items = [];
  while (i < lignes.length) {
    let j = i; while (j < lignes.length && !lignes[j].trim()) j++;              // des éléments séparés par une ligne vide
    const m = lignes[j]?.match(PUCE); if (!m || m[1].length < base) break;
    const chiffre = /\d/.test(m[2]);
    if (items.length && (m[1].length >= base + 2 || ordonne && !chiffre)) { const [html, suite] = liste(lignes, j); items[items.length - 1].dessous += html; i = suite; continue; }
    if (chiffre !== ordonne) break;
    const item = { texte: m[3], dessous: "" }; items.push(item); i = j + 1;
    while (i < lignes.length && /^\s{2,}\S/.test(lignes[i]) && !PUCE.test(lignes[i])) item.texte += " " + lignes[i++].trim();
  }
  const debut = ordonne && parseInt(marque) > 1 ? ` start="${parseInt(marque)}"` : "", b = ordonne ? "ol" : "ul";
  return [`<${b}${debut}>${items.map(x => `<li>${inline(x.texte)}${x.dessous}</li>`).join("")}</${b}>`, i];
}

export function rendreMarkdown(md) {
  const lignes = String(md ?? "").replace(/\r\n?/g, "\n").split("\n");
  const out = []; let i = 0, para = [];
  const fermerPara = () => { if (para.length) { out.push(`<p>${para.map(inline).join("<br>")}</p>`); para = []; } };
  while (i < lignes.length) {
    const l = lignes[i];
    let m;
    if ((m = l.match(/^\s*```\s*([\w+#.-]*)\s*$/))) {                // bloc de code (fermé ou non : utile en streaming)
      fermerPara(); const corps = []; i++;
      while (i < lignes.length && !/^\s*```\s*$/.test(lignes[i])) corps.push(lignes[i++]);
      i++; out.push(bloc(corps.join("\n"), m[1])); continue;
    }
    if (/^\s*$/.test(l)) { fermerPara(); i++; continue; }
    if ((m = l.match(/^(#{1,6})\s+(.*)$/))) { fermerPara(); const n = Math.min(m[1].length + 1, 6); out.push(`<h${n}>${inline(m[2])}</h${n}>`); i++; continue; }
    if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(l)) { fermerPara(); out.push("<hr>"); i++; continue; }
    if (/^\s*>/.test(l)) {
      fermerPara(); const q = [];
      while (i < lignes.length && /^\s*>/.test(lignes[i])) q.push(lignes[i++].replace(/^\s*>\s?/, ""));
      out.push(`<blockquote>${rendreMarkdown(q.join("\n"))}</blockquote>`); continue;
    }
    if (/^\s*\|.*\|\s*$/.test(l) && i + 1 < lignes.length && /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/.test(lignes[i + 1])) {
      fermerPara();
      const cellules = r => r.trim().replace(/^\||\|$/g, "").split("|").map(c => c.trim());
      const tete = cellules(l); i += 2; const lg = [];
      while (i < lignes.length && /^\s*\|.*\|\s*$/.test(lignes[i])) lg.push(cellules(lignes[i++]));
      out.push(`<div class="tabmd"><table><thead><tr>${tete.map(c => `<th>${inline(c)}</th>`).join("")}</tr></thead><tbody>${lg.map(r => `<tr>${r.map(c => `<td>${inline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`); continue;
    }
    if ((m = l.match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/))) {
      fermerPara(); [m, i] = liste(lignes, i); out.push(m); continue;
    }
    para.push(l.replace(/\s+$/, "")); i++;
  }
  fermerPara();
  return out.join("");
}

// ------------------------------------------------------------
// Différences ligne à ligne (plus longue sous-séquence commune)
// ------------------------------------------------------------
export function diffLignes(avant, apres) {
  const a = String(avant).replace(/\r\n/g, "\n").split("\n"), b = String(apres).replace(/\r\n/g, "\n").split("\n");
  let deb = 0; while (deb < a.length && deb < b.length && a[deb] === b[deb]) deb++;
  let fa = a.length, fb = b.length; while (fa > deb && fb > deb && a[fa - 1] === b[fb - 1]) { fa--; fb--; }
  const A = a.slice(deb, fa), B = b.slice(deb, fb), n = A.length, m = B.length, ops = [];
  if (n * m > 4e6) {                                        // trop gros : on affiche tout le milieu comme remplacé
    A.forEach(t => ops.push(["-", t])); B.forEach(t => ops.push(["+", t]));
  } else {
    const L = Array.from({ length: n + 1 }, () => new Uint32Array(m + 1));
    for (let x = n - 1; x >= 0; x--) for (let y = m - 1; y >= 0; y--) L[x][y] = A[x] === B[y] ? L[x + 1][y + 1] + 1 : Math.max(L[x + 1][y], L[x][y + 1]);
    let x = 0, y = 0;
    while (x < n && y < m) { if (A[x] === B[y]) { ops.push([" ", A[x]]); x++; y++; } else if (L[x + 1][y] >= L[x][y + 1]) ops.push(["-", A[x++]]); else ops.push(["+", B[y++]]); }
    while (x < n) ops.push(["-", A[x++]]); while (y < m) ops.push(["+", B[y++]]);
  }
  const tout = [...a.slice(0, deb).map(t => [" ", t]), ...ops, ...a.slice(fa).map(t => [" ", t])];
  // on ne garde que 3 lignes de contexte autour des changements
  const garde = new Uint8Array(tout.length);
  tout.forEach((o, k) => { if (o[0] !== " ") for (let j = Math.max(0, k - 3); j <= Math.min(tout.length - 1, k + 3); j++) garde[j] = 1; });
  const res = []; let saut = false;
  tout.forEach((o, k) => { if (garde[k]) { if (saut && res.length) res.push(["@", "…"]); saut = false; res.push(o); } else saut = true; });
  return { lignes: res, ajouts: tout.filter(o => o[0] === "+").length, retraits: tout.filter(o => o[0] === "-").length };
}

// extrait le contenu du premier bloc ``` d'une réponse
export function premierBloc(md) { const m = /```[a-zA-Z0-9_+#-]*\n([\s\S]*?)```/.exec(md || ""); return m ? m[1].replace(/\s+$/, "") : ""; }

/* H.A.P.P.Y. 10.2 — LES LANGUES DE L'INTERFACE (PC et téléphone).

   Le français est écrit dans le code ; les autres langues sont dans web/langues/<code>.json, avec le français pour clé :
       "Rien de prévu": "Nothing planned",
       "{0} souvenir{1}": "{0} {0|memory|memories}"
   En français, ce fichier ne fait rien du tout. Dans une autre langue, il traduit chaque texte au moment où il arrive dans
   la page (titres, boutons, bulles d'aide, messages du serveur...), avant qu'il ne soit dessiné : aucun écran n'a besoin
   d'être réécrit, et un texte sans traduction reste en français. Changer de langue se fait sans redémarrer.

   Ce que TU écris n'est jamais traduit : voir PERSO, plus bas, et l'attribut standard translate="no".
   Pour un texte dessiné (canvas), appeler HappyLangue.t("...") ; pour une date ou un nombre, HappyLangue.locale().
   happy_langue.py fait la même chose côté serveur (voix, notifications) : tests/suites/t_langue.py vérifie qu'ils s'accordent. */
(function (racine) {
  "use strict";
  const LETTRE = /[\p{L}\p{N}]/u, DEBUT = "{(«\"'[@#$_~<+-/\\“‘", FIN = "})»\"']%$€°+_”’*/";
  const ATTRIBUTS = ["title", "placeholder", "aria-label", "alt", "label", "aria-description", "data-titre"];
  // Ce que tu as écrit, dit, reçu ou créé : jamais traduit (les réponses de HAPPY arrivent déjà dans la bonne langue).
  const PERSO = ["[translate=no]", "script", "style", "code", "pre", "textarea", "svg", "[contenteditable=true]",
    ".md", ".bulle.toi .corps", ".bulle.jarvis .corps", ".cq-msg.toi", ".cq-msg.jarvis > :first-child",                    // la conversation
    "#st-q", "#st-r", ".st-echange", "#conv-toi", "#conv-jarvis", "#hb-live-texte", ".ar-ech .q", ".ar-ech .r",
    ".ag-ligne .tx > span", ".tache-texte", "#hb-courses-liste span", ".cs-item .t", "#pub-texte", "#ch-liste .disc b",       // tâches, notes, consignes
    ".souv .tx > span", ".souv-proposition .tx > span", ".cq-ciel-texte", ".rv-carte .q", ".rv-carte .r"].join(",");          // souvenirs, révisions
  let langue = "fr", cat = null, observateur = null;
  const memo = new Map(), origine = new WeakMap(), attributs = new WeakMap(), ecouteurs = [], manques = new Set();

  // ------------------------------------------------------------------ le texte sans ce qui l'entoure
  /** « ⚠ Rien de prévu. » -> ["⚠ ", "Rien de prévu", "."] : la clé du catalogue est au milieu. */
  function noyau(t) {
    const c = [...t]; let a = 0, b = c.length;
    while (a < b && !LETTRE.test(c[a]) && !DEBUT.includes(c[a])) a++;
    while (b > a && !LETTRE.test(c[b - 1]) && !FIN.includes(c[b - 1])) b--;
    if (c[a] === "(" && c[b - 1] === ")" && !c.slice(a + 1, b - 1).includes("(")) { const m = noyau(c.slice(a + 1, b - 1).join("")); return [c.slice(0, a + 1).join("") + m[0], m[1], m[2] + c.slice(b - 1).join("")]; }
    return [c.slice(0, a).join(""), c.slice(a, b).join(""), c.slice(b).join("")];
  }
  const serrer = t => t.replace(/[\s\u00a0\u202f]+/g, " ").trim();

  // ------------------------------------------------------------------ dates, heures et nombres écrits en français
  const JOURS = "lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche", MOIS = "janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre";
  const RE_DATE = new RegExp(`^(?:(le |ce )?(${JOURS}) )?(?:(le )?(\\d{1,2})(?:er)? (${MOIS})(?: (\\d{4}))?)?$`, "i");
  const RE_HEURE = /^(\d{1,2})(?:h|:)(\d{2})?$/;
  function date(t) {
    const m = RE_DATE.exec(t); if (!m || (!m[2] && !m[5])) return null;
    const M = cat.meta, maj = x => x[0].toUpperCase() + x.slice(1);
    const jour = m[2] ? M.jours[JOURS.split("|").indexOf(m[2].toLowerCase())] : "", mois = m[5] ? M.mois[MOIS.split("|").indexOf(m[5].toLowerCase())] : "";
    if (!mois) return jour && maj(jour);
    return M.date.replace("{jour}", jour).replace("{j}", m[4]).replace("{mois}", mois).replace("{a}", m[6] || "").replace(/^[\s,]+|[\s,]+$/g, "").replace(/\s+,/g, ",");
  }
  function heure(t) { const m = RE_HEURE.exec(t); return m && +m[1] < 25 ? m[1] + ":" + (m[2] || "00") : null; }
  /** « demain à 8h30 », « mercredi 23 décembre », « 14:05 » : null si ce n'est pas un moment. */
  function moment(t) {
    if (/^à \d/.test(t)) { const h = heure(t.slice(2)); return h && `${cat.meta.a} ${h}`; }
    const i = t.indexOf(" à "); if (i < 0) return date(t) ?? (/h/.test(t) ? heure(t) : null);
    const h = heure(t.slice(i + 3)); if (!h) return null;
    const j = t.slice(0, i), d = date(j) ?? cat.textes[j]; return d == null ? null : `${d} ${cat.meta.a} ${h}`;
  }
  /** Les nombres et les unités : « 3,5 Go » -> « 3.5 GB », « 12 800 » -> « 12,800 », « 40 % » -> « 40% ». */
  function nombres(t) {
    const M = cat.meta; if (!/\d/.test(t)) return t;
    t = t.replace(/(\d)[\u00a0\u202f ](?=\d{3}(?!\d))/g, "$1\u0001").replace(/(\d),(?=\d{1,2}(?!\d))/g, "$1" + M.decimale).replace(/\u0001/g, M.milliers);
    return t.replace(/(\d)([\u00a0\u202f ]?)(Ko|Mo|Go|To|ko|octets?|jetons|o(?=\/s))\b/g, (_, n, e, u) => n + e + (M.unites[u] || u)).replace(/(\d)[\u00a0\u202f ]%/g, "$1" + M.pourcent);
  }

  // ------------------------------------------------------------------ le catalogue
  const echapper = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const mots = s => s.toLowerCase().match(/\p{L}{3,}/gu) || [], motsCourts = s => s.toLowerCase().match(/\p{L}{2,}/gu) || [];
  const COLLE = /\p{L}*(\{\d+\})\p{L}*/gu;
  /** Le mot qui retrouve un motif : le plus long qui ne touche pas un trou ; sinon (« {0} problème{1} ») le mot et ses pluriels. */
  function ancres(cle) {
    const long = m => m.reduce((a, b) => b.length > a.length ? b : a, "");
    const libre = long(motsCourts(cle.replace(COLLE, " "))); if (libre) return [libre];
    const m = long(motsCourts(cle.replace(/\{\d+\}/g, " "))); return m ? [m, m + "s", m + "x", m + "e", m + "es"] : [];
  }
  function preparer(c) {
    const index = new Map(), textes = c.textes;
    for (const cle in textes) {
      if (!/\{\d+\}/.test(cle)) continue;
      const p = { cle, poids: cle.replace(/\{\d+\}/g, "").length - cle.split(/\{\d+\}/).length / 100, re: null };        // à mots égaux, le moins de trous
      for (const a of ancres(cle)) index.has(a) ? index.get(a).push(p) : index.set(a, [p]);
    }
    return { ...c, index };
  }
  /** « {0} mails. {1} » -> /^(...) mails(?:\. (...))?$/ : un trou vide au bord emporte la ponctuation qui le précède ou le suit.
      Le « s » du pluriel (le trou que la traduction n'a pas) ne prend que des lettres, jamais la suite de la phrase. */
  function patron(cle, vers) {
    const trou = i => new RegExp(`\\{${i}[|}]`).test(vers) ? "([\\s\\S]*?)" : "(\\p{L}{0,4})";
    const m = cle.split(/\{\d+\}/), f = m.length - 2; let avant = "^", apres = "$", premier = 0;
    if (!m[0]) { const [a, n] = noyau(m[1]); if (a && n) { avant = `^(?:${trou(0)}${echapper(a)})?`; m.shift(); m[0] = m[0].slice(a.length); premier = 1; } }
    const d = m.length - 1;
    if (!m[d] && d) { const [, n, z] = noyau(m[d - 1]); if (z && n) { apres = `(?:${echapper(z)}${trou(f)})?$`; m.pop(); m[d - 1] = m[d - 1].slice(0, -z.length); } }
    return avant + m.map((x, i) => echapper(x) + (i < m.length - 1 ? trou(premier + i) : "")).join("") + apres;
  }
  /** « {0} {0|minute|minutes} » : ce qui se compte doit être un nombre. */
  const NOMBRE = /^(?:\p{L}+ ){0,2}[-+]?\d[\d\s.,]*$/u, compte = (vers, v) => [...vers.matchAll(/\{(\d+)\|/g)].every(m => !v[m[1]] || NOMBRE.test(v[m[1]]));
  /** Le motif du catalogue qui colle au texte avec le plus de mots fixes : [clé, valeurs des trous]. */
  function motif(t) {
    let mieux = null, valeurs = null;
    for (const m of new Set(motsCourts(t))) for (const p of cat.index.get(m) || []) {
      if (mieux && p.poids <= mieux.poids) continue;
      p.re ??= new RegExp(patron(p.cle, cat.textes[p.cle]), "u");
      const r = p.re.exec(t); if (r && compte(cat.textes[p.cle], r.slice(1))) { mieux = p; valeurs = r.slice(1); }
    }
    return mieux && [mieux.cle, valeurs];
  }
  /** « {0} {0|memory|memories} » : le pluriel suit le nombre du trou. */
  function remplir(modele, bruts, traduits) {
    return modele.replace(/\{(\d+)(?:\|([^|}]*)\|([^}]*))?\}/g, (_, i, un, plusieurs) => {
      if (un === undefined) return traduits[i] ?? "";
      const n = parseFloat(String(bruts[i] ?? "").replace(/[\s\u00a0\u202f]/g, "").replace(",", ".")); return Math.abs(n) === 1 || (n === 0 && cat.meta.zero_singulier) ? un : plusieurs;
    });
  }

  // ------------------------------------------------------------------ traduire un texte
  /** « Autres usages » quand le catalogue connaît « autres usages » (et l'inverse) : seule la première lettre change. */
  const enTete = (t, maj) => (maj ? t[0].toUpperCase() : t[0].toLowerCase()) + t.slice(1), majuscule = t => t[0] !== t[0].toLowerCase();
  function autreCasse(t, chercher) {
    const m = majuscule(t), autre = enTete(t, !m); if (autre === t) return null;
    const r = chercher(autre); return r ? enTete(r, m) : null;
  }
  /** « Paris demain », « 25 minutes sur « UML » » : dans « {0}{1} », rien ne dit où finit la première valeur. La coupe est là où commence
      un bout connu ; avant lui, un texte connu, un nombre ou un nom propre. */
  function deuxBouts(t, prof) {
    for (const m of t.matchAll(/(?<=[^\s,])(?=,? )/g)) {
      const tete = t.slice(0, m.index), queue = t.slice(m.index);
      const fin = mots(queue).length && tete.split("«").length === tete.split("»").length ? traduireBrut(queue, prof) : null; if (fin == null) continue;
      const debut = traduireBrut(tete, prof);
      if (debut != null || !mots(tete).length || tete.trim().split(/\s+/).every(x => /^\p{Lu}/u.test(x))) return (debut ?? nombres(tete)) + fin;
    }
    return null;
  }
  /** « Il reste 3 min » avec le motif « Il reste {0} » : ce qui remplit les trous est traduit à son tour, sauf ce qui est cité entre « ». */
  function parMotif(t, prof) {
    const r = motif(t); if (!r) return null;
    const morceaux = r[0].split(/\{\d+\}/), colles = i => (i && !morceaux[i]) || (i + 1 < r[1].length && !morceaux[i + 1]);
    const faits = r[1].map((v, i) => !v ? "" : /«\s*$/.test(morceaux[i]) ? v : traduireBrut(v, prof + 1) ?? (colles(i) ? deuxBouts(v, prof + 1) : null));
    if (faits[0] === null && !morceaux[0] && morceaux.join("").length < 14 && (r[1][0].match(/(?<!\p{L})\p{Ll}+/gu) || []).length > 1) return null;        // un petit motif après une phrase inconnue : pas de mélange
    const x = remplir(cat.textes[r[0]], r[1], faits.map((v, i) => v ?? nombres(r[1][i])));
    return r[1].includes(undefined) ? noyau(x)[1] : x;
  }
  function phrase(t, prof) {
    const exact = cat.textes[t] ?? autreCasse(t, x => cat.textes[x]); if (exact != null) return exact;
    const mo = moment(t); if (mo != null) return mo;
    if (prof < 5) {
      const coupes = new Map();
      for (const s of ["\n", ". ", " · ", " — "]) {        // chaque morceau est connu : plus sûr qu'un motif à trous
        if (!t.includes(s)) continue;
        const r = couper(t, s, prof); if (r.every(x => x != null)) return r.join(s);
        coupes.set(s, r);
      }
      const r = parMotif(t, prof) ?? autreCasse(t, x => parMotif(x, prof)); if (r != null) return r;
      const pr = /^([^()]+) \(([^()]+)\)$/.exec(t), tete = pr && mots(pr[1]).length ? traduireBrut(pr[1], prof + 1) : null;      // « Tes IA (3) »
      if (tete != null) return `${tete} (${traduireBrut(pr[2], prof + 1) ?? nombres(pr[2])})`;
      for (const s of ["\n", " · ", " — ", " : ", " ; ", ", "]) {
        if (!t.includes(s)) continue;
        const p = t.split(s), r = coupes.get(s) || couper(t, s, prof), traduit = i => r[i] != null && r[i] !== nombres(p[i]);
        if (r.every(x => x != null) || ([" · ", " — ", "\n"].includes(s) && p.some((x, i) => traduit(i))) || (s === " : " && traduit(0)) || (s === ", " && p.some(x => moment(noyau(x)[1]) != null)))
          return r.map((x, i) => x ?? nombres(p[i])).join(s === " : " ? cat.meta.deux_points : s === " ; " ? "; " : s);
      }
    }
    return null;
  }
  /** Chaque morceau traduit ; null pour un morceau inconnu (un nombre, une adresse, un sigle passent tels quels). */
  const couper = (t, s, prof) => t.split(s).map(x => traduireBrut(x, prof + 1) ?? (mots(x).length ? null : nombres(x)));
  function traduireBrut(s, prof) {
    const t = serrer(s); if (!t) return s;
    const [a, n, z] = noyau(t); if (!n) return s;
    const r = phrase(n, prof); if (r == null) return null;
    const colle = x => cat.meta.ponctuation_collee ? x.replace(/^ (?=[:;?!])/, "") : x;
    return colle(s.match(/^\s*/)[0] + a) + r + colle(z) + s.match(/\s*$/)[0];
  }
  /** Le texte dans la langue choisie (inchangé en français, ou s'il n'a pas de traduction). */
  function t(s) {
    if (!cat || typeof s !== "string" || !s) return s;
    let r = memo.get(s); if (r !== undefined) return r;
    if (!/\p{L}{2}|\d,\d|\d[\u00a0\u202f ]?(?:[%\dh]|o\/s)|^\s*à(?: \d|\s*$)/u.test(s)) return s;
    r = traduireBrut(s, 0);
    if (r == null) { if (mots(s).length) manques.add(serrer(s)); r = nombres(s); }
    if (cat.meta.point) r = r.replace(/(?<=[\u3040-\u30ff\u4e00-\u9fff」）)])\.(?=\s|$) ?/g, cat.meta.point);      // le point final du japonais
    if (memo.size > 6000) memo.clear();
    memo.set(s, r); return r;
  }

  // ------------------------------------------------------------------ la page
  function noeud(n) {
    const deja = origine.get(n); if (deja && n.data === deja.vers) return;
    const parent = n.parentElement, perso = parent && parent.closest(PERSO + ",[translate=yes]"); if (!parent || (perso && perso.getAttribute("translate") !== "yes")) return;
    const vers = t(n.data); if (vers === n.data) { origine.delete(n); return; }
    if (parent.tagName === "OPTION" && !parent.hasAttribute("value")) parent.setAttribute("value", n.data.trim());   // sa valeur, c'était son texte
    origine.set(n, { fr: n.data, vers }); n.data = vers;
  }
  function attribut(e, a) {
    const v = e.getAttribute(a); if (!v || e.closest("[translate=no]")) return;
    let m = attributs.get(e); if (m && m[a] && m[a].vers === v) return;
    const vers = t(v); if (vers === v) return;
    if (!m) attributs.set(e, m = {});
    m[a] = { fr: v, vers }; e.setAttribute(a, vers);
  }
  function parcourir(n) {
    if (n.nodeType === 3) return noeud(n);
    if (n.nodeType !== 1 && n.nodeType !== 9) return;
    const w = document.createTreeWalker(n, 5); let x = w.currentNode;      // 5 : éléments et textes
    while (x) { if (x.nodeType === 3) noeud(x); else if (x.nodeType === 1) for (const a of ATTRIBUTS) if (x.hasAttribute(a)) attribut(x, a); x = w.nextNode(); }
  }
  function rendre() {        // revient au français d'origine
    const w = document.createTreeWalker(document, 5); let x = w.nextNode();
    while (x) {
      if (x.nodeType === 3) { const o = origine.get(x); if (o && x.data === o.vers) x.data = o.fr; origine.delete(x); }
      else { const m = attributs.get(x); if (m) { for (const a in m) if (x.getAttribute(a) === m[a].vers) x.setAttribute(a, m[a].fr); attributs.delete(x); } }
      x = w.nextNode();
    }
  }
  /** Les textes écrits dans les feuilles de style : content: "Échap pour revenir". */
  const styles = new Map();
  function feuilles() {
    for (const [r, c] of styles) r.style.setProperty("content", c, r.style.getPropertyPriority("content"));
    styles.clear(); if (!cat) return;
    const voir = regles => { for (const r of regles) {
      if (r.cssRules && r.cssRules.length) voir(r.cssRules);
      const c = r.style && r.style.content, m = c && /^"([^"\\]*\p{L}{2}[^"\\]*)"$/u.exec(c), vers = m && t(m[1]);
      if (m && vers !== m[1]) { styles.set(r, c); r.style.setProperty("content", JSON.stringify(vers), r.style.getPropertyPriority("content")); }
    } };
    for (const f of document.styleSheets) { try { voir(f.cssRules); } catch { } }        // une feuille d'un autre site ne se lit pas
  }
  function observer() {
    observateur = new MutationObserver(l => { for (const m of l) {
      if (m.type === "childList") m.addedNodes.forEach(parcourir); else if (m.type === "characterData") noeud(m.target); else attribut(m.target, m.attributeName);
    } });
    observateur.observe(document, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRIBUTS });
  }

  // ------------------------------------------------------------------ choisir la langue
  const NOMS = { fr: "Français", en: "English", es: "Español", de: "Deutsch", ja: "日本語" };
  const base = (document.currentScript && document.currentScript.src || "").replace(/[^/]*$/, "") + "langues/";
  /** Change de langue tout de suite, sans recharger la page. Renvoie la langue réellement affichée. */
  async function changer(code) {
    code = NOMS[code] ? code : "fr"; if (code === langue) return langue;
    let neuf = null;
    if (code !== "fr") { try { const r = await fetch(base + code + ".json"); if (!r.ok) throw new Error(r.status); neuf = preparer(await r.json()); } catch (e) { console.warn("Langue", code, "indisponible :", e); return langue; } }
    if (observateur) { observateur.disconnect(); observateur = null; }
    if (cat) rendre();
    memo.clear(); manques.clear(); cat = neuf; langue = code;
    document.documentElement.lang = code;
    if (cat) { parcourir(document); observer(); }
    feuilles();
    try { localStorage.setItem("happy_langue", code); } catch { }
    ecouteurs.forEach(f => { try { f(code); } catch (e) { console.error(e); } });
    return langue;
  }
  const systeme = dispo => { for (const l of navigator.languages || [navigator.language || "fr"]) { const c = l.slice(0, 2).toLowerCase(); if ((dispo || Object.keys(NOMS)).includes(c)) return c; } return "fr"; };
  for (const f of ["confirm", "alert", "prompt"]) { const d = racine[f]; if (d) racine[f] = (m, ...r) => d.call(racine, t(m), ...r); }

  racine.HappyLangue = {
    t, changer, systeme, NOMS, code: () => langue, quand: f => ecouteurs.push(f), manques: () => [...manques],
    locale: () => langue === "fr" ? "fr-FR" : (navigator.languages || []).find(l => l.toLowerCase().startsWith(langue + "-")) || cat.meta.locale,
  };
  let depart = document.documentElement.dataset.langue || "fr"; try { depart = localStorage.getItem("happy_langue") || depart; } catch { }
  if (depart !== "fr") changer(depart);                                      // dès l'ouverture : la dernière langue vue ici, sinon celle du PC qui a servi la page
  // Pages du PC (interface, petit panneau, hologramme) : la langue est rangée dans HAPPY, et suit les autres fenêtres ouvertes.
  const jeton = document.querySelector('meta[name="jarvis-jeton"]')?.content;
  if (jeton && jeton !== "__JETON__") fetch("/api/langue", { headers: { "X-Jarvis-Token": jeton } }).then(r => r.json()).then(r => r.langue && changer(r.langue)).catch(() => { });
  addEventListener("load", () => { if (cat) feuilles(); });                  // les styles arrivés après le premier passage
  addEventListener("storage", e => { if (e.key === "happy_langue" && e.newValue) changer(e.newValue); });
})(window);

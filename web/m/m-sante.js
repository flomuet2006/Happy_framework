/* HAPPY — téléphone : son propre diagnostic. Le téléphone se mesure lui-même, ici, sans rien envoyer à personne ; le PC n'est interrogé
   que pour chronométrer la liaison. Un iPhone ne montre à une appli web ni sa batterie, ni sa place libre, ni sa température : on ne
   les invente pas. Un contrôle impossible n'est pas affiché.
   API : HAPPY_SANTE.mesurer(chaque) → promesse de { t, controles: [{ nom, etat: "ok" | "voir", detail, dit, aide }] } · derniere() */
(() => {
  "use strict";
  const M = () => window.HAPPY_M, CLE = "happy.m.sante", attendre = ms => new Promise(ok => setTimeout(ok, ms));
  const limite = (p, ms, sinon = null) => Promise.race([p, attendre(ms).then(() => sinon)]), milieu = l => [...l].sort((a, b) => a - b)[l.length >> 1];
  const appli = () => navigator.standalone === true || matchMedia("(display-mode: standalone)").matches;
  const iphone = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const bon = (nom, detail) => ({ nom, etat: "ok", detail, dit: "", aide: "" }), voir = (nom, detail, dit, aide = "") => ({ nom, etat: "voir", detail, dit, aide });

  /** Images par seconde : en mode économie d'énergie, l'iPhone bride les animations à 30 (choix d'Apple, WebKit 215745). */
  const ecran = () => limite(new Promise(ok => {
    const l = []; let avant = 0;
    const pas = t => { if (avant) l.push(t - avant); avant = t; if (l.length < 50) requestAnimationFrame(pas); else ok(Math.round(1000 / milieu(l))); }; requestAnimationFrame(pas);
  }), 4000);
  /** La liaison avec le PC : le temps d'un aller-retour (le milieu de cinq), puis un vrai fichier chronométré. */
  async function liaison() {
    const temps = [];
    for (let k = 0; k < 6; k++) { const t = performance.now(), r = await M().api("push/cle", undefined, 6000); if (r.reseau || !r.statut || r.statut >= 500) return null; if (k) temps.push(performance.now() - t); }
    const ms = Math.max(1, Math.round(milieu(temps))); let debit = 0;
    try { const t = performance.now(), r = await limite(fetch("/vendor/three.module.min.js", { cache: "no-store" }).then(x => x.ok ? x.arrayBuffer() : null), 9000); if (r) debit = r.byteLength * 8 / 1000 / Math.max(1, performance.now() - t - ms); } catch {}
    return { ms, debit: Math.round(debit * 10) / 10 };
  }
  async function version() {
    if (!window.caches) return null;
    const ici = (await caches.keys()).find(k => /^happy-m-\d+$/.test(k)), t = await limite(fetch("/sw.js", { cache: "no-store" }).then(r => r.ok ? r.text() : ""), 5000, ""), la = /"(happy-m-\d+)"/.exec(t || "")?.[1];
    return ici && la ? ici === la : null;
  }
  function graphique() { try { const c = document.createElement("canvas"), g = c.getContext("webgl2"); if (!g) return false; g.getExtension("WEBGL_lose_context")?.loseContext(); return true; } catch { return false; } }

  /** iPhone : le dernier niveau envoyé par le raccourci (Réglages › Batterie), avec son heure. Trop vieux, il ne dit plus rien. */
  async function raccourci() {
    const r = await M().api("batterie", undefined, 6000), d = r.ok && r.derniere, age = d ? Date.now() / 1000 - d.t : Infinity; if (age > 86400) return null;
    const h = new Date(d.t * 1000).toLocaleTimeString(window.HappyLangue?.locale() || "fr-FR", { hour: "2-digit", minute: "2-digit" }), t = d.charge ? `${d.niveau} %, en charge, relevé à ${h}` : `${d.niveau} %, relevé à ${h}`;
    return d.niveau <= 20 && !d.charge && age < 5400 ? voir("Batterie", t, `Il te reste ${d.niveau} pour cent de batterie.`, "Branche ton téléphone") : bon("Batterie", t);
  }

  const CONTROLES = [
    async () => { const n = await ecran(); return !n || document.hidden ? null : n <= 34 ? voir("Écran", `${n} images par seconde`, `Ton écran est bridé à ${n} images par seconde : le mode économie d'énergie est sans doute allumé.`, "Réglages › Batterie") : bon("Écran", `${n} images par seconde`); },
    async () => {
      const l = await liaison(); if (!l) return voir("Liaison avec le PC", "Ton PC ne répond pas", "Je n'arrive pas à joindre ton PC.", "Vérifie qu'il est allumé et que Tailscale est connecté");
      return l.ms > 400 ? voir("Liaison avec le PC", `${l.ms} ms`, `La liaison avec ton PC est lente : ${l.ms} millisecondes par échange.`, "Rapproche-toi du Wi-Fi ou change de réseau") : bon("Liaison avec le PC", l.debit ? `${l.ms} ms · ${l.debit > 100 ? "plus de 100" : String(l.debit).replace(".", ",")} Mbit/s` : `${l.ms} ms`);
    },
    async () => {
      if (!("Notification" in window)) return iphone && !appli() ? null : voir("Notifications", "Indisponibles", "Les notifications ne marchent pas sur ce téléphone.");
      const p = Notification.permission; if (p === "denied") return voir("Notifications", "Refusées", "Les notifications sont refusées : tu ne recevras ni rappels ni alertes.", "Réglages › Notifications › HAPPY");
      const r = await limite(navigator.serviceWorker?.ready || Promise.resolve(null), 2500), s = await limite(r?.pushManager?.getSubscription() || Promise.resolve(null), 2500);
      return p === "granted" && s ? bon("Notifications", "Actives") : voir("Notifications", "Désactivées", "Les notifications sont désactivées : tu ne recevras ni rappels ni alertes.", "Dans HAPPY : Réglages › Alertes");
    },
    async () => { let e = ""; try { e = (await limite(navigator.permissions.query({ name: "microphone" }), 1500))?.state || ""; } catch {} return e === "denied" ? voir("Micro", "Refusé", "Le micro est refusé : je ne peux pas t'entendre.", "Réglages › Applications › Safari › Micro") : e === "granted" ? bon("Micro", "Autorisé") : null; },
    async () => { const v = await version(); return v === null ? null : v ? bon("Version de HAPPY", "À jour") : voir("Version de HAPPY", "Ancienne", "Ton téléphone garde une ancienne version de HAPPY.", "Ferme complètement l'appli, puis rouvre-la"); },
    async () => { let b = null; try { b = await limite(navigator.getBattery(), 1500); } catch {} if (!b) return raccourci(); const n = Math.round(b.level * 100); return n <= 20 && !b.charging ? voir("Batterie", `${n} %`, `Il te reste ${n} pour cent de batterie.`, "Branche ton téléphone") : bon("Batterie", b.charging ? `${n} %, en charge` : `${n} %`); },      // Android ; sur iPhone, le raccourci
    async () => { const e = await limite(navigator.storage?.estimate?.() || Promise.resolve(null), 2000); if (!e || !e.quota) return null; const mo = Math.max(1, Math.round((e.usage || 0) / 1e6)); return e.quota - e.usage < 5e7 ? voir("Place pour HAPPY", `${mo} Mo utilisés`, "Ton téléphone n'a presque plus de place pour HAPPY.", "Réglages › Général › Stockage") : bon("Place pour HAPPY", `${mo} Mo utilisés`); },
    async () => graphique() ? bon("Moteur 3D", "Disponible") : voir("Moteur 3D", "Indisponible", "La 3D ne marche pas sur ce téléphone."),
    async () => appli() ? bon("Appli", "Sur l'écran d'accueil") : null,
    async () => window.HAPPY_VERROU?.actif() ? bon("Verrou", "Actif") : null,
  ];
  let enCours = null;
  /** `chaque(controle)` est appelé dès qu'un résultat tombe : l'écran les montre un par un. */
  function mesurer(chaque = () => {}) {
    return enCours ||= (async () => {
      const controles = [];
      for (const c of CONTROLES) { let r = null; try { r = await c(); } catch (x) { console.warn("Diagnostic du téléphone :", x?.message); } if (r) { controles.push(r); chaque(r); await attendre(120); } }
      const bilan = { t: Date.now(), controles }; try { localStorage.setItem(CLE, JSON.stringify(bilan)); } catch {} return bilan;
    })().finally(() => { enCours = null; });
  }
  const derniere = () => { try { const b = JSON.parse(localStorage.getItem(CLE)); return Array.isArray(b?.controles) ? b : null; } catch { return null; } };
  window.HAPPY_SANTE = { mesurer, derniere, iphone };
})();

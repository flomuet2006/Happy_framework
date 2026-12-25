// H.A.P.P.Y. -- les vidéos explicatives (Réglages › Système) : les choix, l'aperçu scène par scène, puis « Oui, exporter ».
const esc = x => String(x ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const LANGUES = [["fr", "Français"], ["en", "English"], ["es", "Español"], ["de", "Deutsch"], ["ja", "日本語"]];
const NOM_VOIX = { auto: "Voix automatique", homme: "Voix naturelle", piper: "Piper", kokoro: "Kokoro", windows: "Voix de Windows", muette: "Sans voix (sous-titres)" };
const CHOIX = [
  ["format", "Type de vidéo", [["auto", "Type automatique"], ["cours", "Cours expliqué"], ["accroche", "Accroche choc"], ["raisons", "3 raisons"], ["avant_apres", "Avant / après"], ["tuto", "Tuto express"], ["saviez_vous", "Le saviez-vous"]]],
  ["duree", "Durée de la vidéo", [["courte", "Courte (≈ 40 s)"], ["moyenne", "Moyenne (≈ 1 min 30, 4 chapitres)"], ["longue", "Longue (≈ 3 min, 6 chapitres)"]]],
  ["cadre", "Format de l'image", [["vertical", "Vertical 9:16 (TikTok, Reels)"], ["paysage", "Paysage 16:9 (présentation)"]]],
  ["style", "Style de la vidéo", [["hologramme", "Style hologramme"], ["clair", "Style clair"], ["tableau", "Style tableau noir"]]],
  ["langue", "Langue de la vidéo", LANGUES],
  ["voix", "Voix de la vidéo", [["auto", NOM_VOIX.auto], ["muette", NOM_VOIX.muette]]]];
const options = l => l.map(([v, t]) => `<option value="${v}">${esc(t)}</option>`).join("");

const lecteur = new Audio();
let H, zone, vu = "", initial = true;
const $ = s => zone.querySelector(s);
const regler = (cle, valeur) => H.api("explication", { action: "regler", cle, valeur });
const dire = r => { if (r && r.message) H.toast(r.message, r.ok ? "info" : "erreur"); return !!(r && r.ok); };

export function monterVideo(happy, ou) {
  H = happy; zone = ou;
  zone.innerHTML = `<div class="rangee vx-l"><input class="champ" id="ex-sujet" maxlength="200" aria-label="Sujet de la vidéo" placeholder="Sujet : « la photosynthèse », « le Docteur PC »… (vide = présentation de HAPPY)" spellcheck="false">
      <button class="btn primaire" id="ex-lancer">Préparer l'aperçu</button></div>
    <div class="rangee vx-l">${CHOIX.map(([n, t, l]) => `<select class="champ court" data-c="${n}" title="${esc(t)}" aria-label="${esc(t)}">${options(l)}</select>`).join("")}<button class="btn" id="ex-ecouter" type="button">Écouter la voix</button></div>
    <p class="sous" id="ex-homme" hidden><span></span> <button class="btn pt" type="button">Installer</button></p>
    <details class="vx-cours"><summary>Partir d'un cours (colle ton texte)</summary>
      <textarea class="champ" id="ex-source" maxlength="12000" rows="6" aria-label="Texte du cours" placeholder="Colle ici un extrait de cours : la vidéo ne dira rien qui n'y soit pas."></textarea></details>
    <p class="sous" id="ex-etat" role="status">HAPPY écrit le scénario, le relit, puis te montre chaque scène. La vidéo n'est fabriquée qu'après ton « oui », sur ton PC, avec la mention « générée par IA ». Rien n'est publié.</p>
    <div class="vx-jauge" id="ex-jauge" hidden><i id="ex-barre"></i></div>
    <div id="ex-apercu" hidden></div><p class="sous" id="ex-dernier"></p>`;
  $("#ex-lancer").onclick = async () => {
    const valeur = { sujet: $("#ex-sujet").value.trim(), source: $("#ex-source").value.trim() };
    zone.querySelectorAll("[data-c]").forEach(s => valeur[s.dataset.c] = s.value);
    const r = await regler("lancer", valeur);
    if (dire(r)) majVideo({ en_cours: true, progression: 0, message: r.message });
  };
  $('[data-c="langue"]').onchange = voixDispo;
  $("#ex-ecouter").onclick = async e => {
    const b = e.target; b.disabled = true;
    const r = await regler("ecouter", { langue: $('[data-c="langue"]').value, voix: $('[data-c="voix"]').value });
    if (dire(r)) { lecteur.pause(); lecteur.src = r.son; lecteur.play().catch(() => {}); }
    b.disabled = false;
  };
  $("#ex-homme button").onclick = async () => { if (dire(await regler("voix_homme", $('[data-c="langue"]').value))) voixDispo(); };
  $("#ex-apercu").addEventListener("click", clic);
  $("#ex-apercu").addEventListener("change", async e => {
    const c = e.target.dataset.champ;
    if (c) montrer(await regler("modifier", { scene: +e.target.closest("[data-i]").dataset.i, [c]: e.target.value }));
  });
}

async function voixDispo() {
  const s = $('[data-c="voix"]'), choisie = s.value, r = await regler("voix", $('[data-c="langue"]').value);
  if (!r || !r.ok) return;
  const h = r.homme, z = $("#ex-homme"); z.hidden = !h || h.modele;           // la voix naturelle s'installe à la demande
  if (h && !h.modele) {
    z.querySelector("span").textContent = h.telechargement ? `Téléchargement de la voix naturelle : ${h.pourcent} %` : h.message || "Une voix plus naturelle est disponible pour cette langue (gratuite, 130 Mo sur ton PC, sans Internet ensuite).";
    z.querySelector("button").hidden = h.telechargement;
    if (h.telechargement) setTimeout(voixDispo, 2000);
  }
  s.innerHTML = options([["auto", r.voix.length ? NOM_VOIX.auto : "Aucune voix installée (sous-titres)"], ...r.voix.map(v => [v, NOM_VOIX[v]]), ["muette", NOM_VOIX.muette]]);
  s.value = [...s.options].some(o => o.value === choisie) ? choisie : "auto";
}

async function clic(e) {
  const b = e.target.closest("[data-a]");
  if (!b) return;
  if (b.dataset.a === "retirer") return montrer(await regler("modifier", { scene: +b.closest("[data-i]").dataset.i, retirer: true }));
  b.disabled = true;
  if (!dire(await regler(b.dataset.a, vu))) b.disabled = false;
}

function montrer(r) {
  const z = $("#ex-apercu");
  if (!r || !r.ok) { dire(r); return; }
  vu = r.id;
  const notes = [r.verifier && "Ce scénario vient de l'IA, sans source : vérifie les faits avant d'exporter.",
    r.voix === "" && "Aucune voix de cette langue n'est installée : la vidéo aura des sous-titres et la musique, sans voix."].filter(Boolean);
  z.innerHTML = `<h4>Aperçu à valider</h4>${notes.map(n => `<p class="vx-note">${n}</p>`).join("")}${r.problemes.length ? `<p class="vx-note">À relire : ${esc(r.problemes.join(" · "))}</p>` : ""}
    <ol class="vx-scenes ${r.options.format}">${r.scenes.map((s, i) => `<li data-i="${i}"><img src="${s.image}" alt="Scène ${i + 1}">
      <div><input class="champ" data-champ="titre" maxlength="60" aria-label="Titre de la scène ${i + 1}" value="${esc(s.titre)}">
      <textarea class="champ" data-champ="voix" maxlength="260" rows="4" aria-label="Voix de la scène ${i + 1}">${esc(s.voix)}</textarea>
      <button type="button" class="btn" data-a="retirer">Retirer la scène</button></div></li>`).join("")}</ol>
    <div class="rangee vx-l"><button class="btn primaire" data-a="exporter">Oui, exporter la vidéo</button><button class="btn" data-a="annuler">Non, abandonner</button></div>`;
  z.hidden = false;
}

export async function majVideo(r) {
  if (!r || !zone) return;
  $("#ex-jauge").hidden = !r.en_cours;
  $("#ex-lancer").disabled = !!r.en_cours;
  if (r.en_cours) $("#ex-barre").style.width = Math.round((r.progression || 0) * 100) + "%";
  if (r.message) $("#ex-etat").textContent = r.message;
  if (r.dernier) $("#ex-dernier").textContent = "Dernière : " + r.dernier;
  if (initial && r.options) {                                  // les derniers choix, une seule fois
    initial = false;
    for (const [c, k] of [["cadre", "format"], ["style", "style"], ["langue", "langue"]]) if (r.options[k]) $(`[data-c="${c}"]`).value = r.options[k];
    await voixDispo();
    const v = $('[data-c="voix"]'); if ([...v.options].some(o => o.value === r.options.voix)) v.value = r.options.voix;
  }
  if (r.apercu === undefined) return;
  if (!r.apercu) { vu = ""; $("#ex-apercu").hidden = true; $("#ex-apercu").innerHTML = ""; } else if (r.apercu !== vu) montrer(await regler("apercu"));
}

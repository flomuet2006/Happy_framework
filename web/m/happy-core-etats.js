// HAPPY CORE · états et communication.
// Le reste de l'appli ne parle jamais au moteur graphique : il publie sur un canal ce que HAPPY fait vraiment
// (HappyCore.publier("app", "reflexion")), et chaque noyau abonné à ce canal suit, avec des transitions douces.
//
// États : repos · reflexion · traitement · ecoute · parole · erreur · hors
// Signaux facultatifs : charge (0-1, activité réelle mesurée), audio (fonction qui renvoie le niveau 0-1 du son réel, ou null).
(function () {
  "use strict";
  const HC = window.HappyCore = window.HappyCore || {};

  // ---------- canaux : dernière valeur connue + abonnés ----------
  const canaux = new Map();
  function canal(nom) {
    let c = canaux.get(nom);
    if (!c) canaux.set(nom, c = { etat: "repos", details: {}, abonnes: new Set() });
    return c;
  }
  HC.ETATS = ["repos", "reflexion", "traitement", "ecoute", "parole", "erreur", "hors"];
  HC.publier = function (nom, etat, details) {
    if (!HC.ETATS.includes(etat)) etat = "repos";
    const c = canal(nom), d = Object.assign({}, details || {});
    if (c.etat === etat && JSON.stringify(c.details) === JSON.stringify(d)) return;
    c.etat = etat; c.details = d;
    c.abonnes.forEach(f => { try { f(etat, d); } catch (e) { console.warn("HAPPY CORE :", e); } });
  };
  HC.abonner = function (nom, f) { const c = canal(nom); c.abonnes.add(f); f(c.etat, c.details); return () => c.abonnes.delete(f); };
  HC.lire = nom => { const c = canal(nom); return { etat: c.etat, details: c.details }; };

  // ---------- comportement visé par état ----------
  // vitesse : multiplicateur des rotations · activite : particules, circuits · pouls : fréquence du cœur (Hz)
  // lumiere : intensité générale · onde : ondulations · alerte : signal d'erreur (teinte et intensité irrégulière)
  const PROFILS = {
    repos:      { vitesse: 1,    activite: .1,  pouls: .16, lumiere: .9,  onde: 0,   alerte: 0 },
    reflexion:  { vitesse: 2.1,  activite: .55, pouls: .55, lumiere: 1,   onde: .1,  alerte: 0 },
    traitement: { vitesse: 2.8,  activite: .8,  pouls: .85, lumiere: 1.08, onde: .15, alerte: 0 },
    ecoute:     { vitesse: 1.15, activite: .3,  pouls: .3,  lumiere: 1,   onde: .55, alerte: 0 },
    parole:     { vitesse: 1.35, activite: .45, pouls: .22, lumiere: 1.04, onde: .7,  alerte: 0 },
    erreur:     { vitesse: .7,   activite: .35, pouls: 1.1, lumiere: .85, onde: 0,   alerte: 1 },
    hors:       { vitesse: .25,  activite: 0,   pouls: .08, lumiere: .35, onde: 0,   alerte: 0 },
  };
  HC.PROFILS = PROFILS;
  const CLES = Object.keys(PROFILS.repos);

  // ---------- le pilote d'un noyau : interpole vers l'état visé, intègre les horloges ----------
  // Les horloges sont intégrées (et non calculées à partir de l'heure) : changer de vitesse ne fait jamais sauter l'image.
  HC.Pilote = class {
    constructor(nomCanal, options) {
      this.o = Object.assign({ audio: null }, options || {});
      this.v = Object.assign({}, PROFILS.repos); this.etat = "repos"; this.details = {};
      this.horloge = Math.random() * 60000; this.phasePouls = 0; this.vague = 0; this.audio = 0; this.charge = 0;
      this.dernier = null; this.P = {};
      this.detacher = HC.abonner(nomCanal, (e, d) => { this.etat = e; this.details = d || {}; });
    }
    avancer(maintenant) {
      const dt = this.dernier == null ? 16 : Math.max(0, Math.min(120, maintenant - this.dernier)); this.dernier = maintenant;
      const cible = PROFILS[this.etat] || PROFILS.repos, k = 1 - Math.exp(-dt / 650);         // transitions d'environ une seconde
      const charge = typeof this.details.charge === "number" ? Math.max(0, Math.min(1, this.details.charge)) : null;
      this.charge += ((charge == null ? 0 : charge) - this.charge) * (1 - Math.exp(-dt / 400));
      for (const c of CLES) this.v[c] += (cible[c] - this.v[c]) * k;
      // l'activité réelle (charge) pousse le traitement au-delà du profil, proportionnellement
      const activite = Math.min(1, this.v.activite + (this.etat === "traitement" ? .25 * this.charge : 0));
      // le son réel : attaque rapide, relâchement plus lent ; pas de son disponible = pas de faux son
      let brut = null; try { brut = this.o.audio ? this.o.audio() : null; } catch { brut = null; }
      const viseAudio = (this.etat === "parole" || this.etat === "ecoute") && typeof brut === "number" ? Math.max(0, Math.min(1, brut)) : 0;
      this.audio += (viseAudio - this.audio) * (1 - Math.exp(-dt / (viseAudio > this.audio ? 45 : 220)));
      this.horloge += dt * this.v.vitesse * (1 + this.charge * .4 * (this.etat === "traitement"));
      this.phasePouls += dt / 1000 * this.v.pouls * Math.PI * 2;
      this.vague += dt / 1000 * (1.4 + this.audio * 3);
      const battement = .5 + .5 * Math.sin(this.phasePouls);
      const P = this.P;
      P.etat = this.etat; P.horloge = this.horloge; P.temps = maintenant; P.activite = activite; P.lumiere = this.v.lumiere;
      P.onde = this.v.onde * (.45 + .55 * Math.min(1, this.audio * 1.6)); P.vague = this.vague; P.alerte = this.v.alerte;
      P.audio = this.audio; P.charge = this.charge;
      P.pouls = Math.min(1.3, battement * (.55 + .45 * activite) + this.audio * .9);        // la voix fait battre le cœur
      return P;
    }
    actif() { return this.etat !== "repos" && this.etat !== "hors"; }
    fermer() { if (this.detacher) this.detacher(); }
  };
})();

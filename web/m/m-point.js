// HAPPY — téléphone : la 3D du point. C'est le moteur du PC (point-scene.js, point-formes.js) : les mêmes points de lumière passent
// d'une forme à l'autre. Ici, on ajoute seulement le doigt : on fait tourner la forme, elle garde son élan, puis revient se placer.
import { ScenePoint } from "/point-scene.js";

export class PointMobile extends ScenePoint {
  constructor(toile) {
    super(toile);
    this.doigt = this.penche = this.lance = 0; let x = 0, y = 0, t = 0;
    toile.addEventListener("pointerdown", e => { this.tient = true; x = e.clientX; y = e.clientY; t = e.timeStamp; this.lance = 0; try { toile.setPointerCapture(e.pointerId); } catch {} });
    toile.addEventListener("pointermove", e => {
      if (!this.tient) return; const dx = (e.clientX - x) * .011, dt = Math.max(8, e.timeStamp - t);
      this.doigt += dx; this.lance = this.lance * .6 + dx / dt * 400; this.penche = Math.max(-.5, Math.min(.7, this.penche + (e.clientY - y) * .006)); x = e.clientX; y = e.clientY; t = e.timeStamp;
    });
    for (const n of ["pointerup", "pointercancel"]) toile.addEventListener(n, () => { this.tient = false; });
  }
  /** L'image est redessinée aussitôt : la toile ne clignote pas quand sa taille change. */
  taille() { super.taille(); if (this.actif) this.dessiner(); }
  /** Une même forme peut revenir avec d'autres mesures (le bouclier attend la note du PC). */
  oublier(nom) { this.pretes.delete(nom); }
  devenir(nom, donnees, souci) { super.devenir(nom, donnees, souci); this.doigt = this.lance = 0; }
  avancer(dt) {
    super.avancer(dt); if (this.doigt === undefined) return;
    if (!this.tient) { this.doigt += this.lance * dt; this.lance *= Math.exp(-dt * 2.2); if (Math.abs(this.lance) < .3) { this.doigt = Math.atan2(Math.sin(this.doigt), Math.cos(this.doigt)) * Math.exp(-dt * .9); this.penche *= Math.exp(-dt * 1.5); } }
    this.corps.rotation.y += this.doigt; this.scene.rotation.x = this.penche;
  }
}

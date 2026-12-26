// HAPPY CORE · moteur de rendu WebGL.
// Deux appels de dessin pour la scène (tous les tracés en un seul drawElements, toutes les particules en un seul
// drawArrays), animés entièrement dans les shaders, puis une lueur (bloom) en deux niveaux sur des textures réduites
// et une composition finale (halo, cœur qui pulse, tonalité douce qui évite la surexposition).
// WebGL 1 « nu » plutôt que Three.js : la scène n'a besoin que de deux shaders et de quelques passes, et l'iPhone
// n'a pas à télécharger 670 Ko de bibliothèque à travers Tailscale.
(function () {
  "use strict";
  const HC = window.HappyCore = window.HappyCore || {};

  const COMMUN = `
    vec3 tourner(vec3 p, float ang, vec2 incl) {
      float c = cos(ang), s = sin(ang); p = vec3(c * p.x + s * p.z, p.y, -s * p.x + c * p.z);
      c = cos(incl.x); s = sin(incl.x); p = vec3(p.x, c * p.y - s * p.z, s * p.y + c * p.z);
      c = cos(incl.y); s = sin(incl.y); return vec3(c * p.x - s * p.y, s * p.x + c * p.y, p.z);
    }
    float hash(float n) { return fract(sin(n) * 43758.5453); }
    uniform float u_horloge, u_temps, u_activite, u_lumiere, u_onde, u_vague, u_alerte, u_pouls, u_px, u_S;
    uniform vec2 u_res; uniform mat3 u_cam;
  `;
  const VS_TRAITS = `precision highp float;
    attribute vec3 a_a, a_b; attribute vec2 a_coin; attribute vec4 a_rot, a_style, a_anim;
    varying float v_alpha, v_teinte, v_cote, v_bord, v_al;
    ${COMMUN}
    void main() {
      float genre = a_style.w, ang = a_rot.x * u_horloge + a_rot.w;
      vec3 A = tourner(a_a, ang, a_rot.yz), B = tourner(a_b, ang, a_rot.yz);
      if (genre < 3.5) { A = u_cam * A; B = u_cam * B; }
      vec2 pA = A.xy / (1.0 - A.z * .24) * u_S, pB = B.xy / (1.0 - B.z * .24) * u_S;
      vec2 dPx = (pB - pA) * u_res * .5; float L = length(dPx);
      vec2 dir = L > 1e-4 ? dPx / L : vec2(1.0, 0.0), nrm = vec2(-dir.y, dir.x);
      float prof = clamp((mix(A.z, B.z, a_coin.x) + 1.0) * .5, 0.0, 1.0);
      float larg = a_style.x * u_px * (.55 + .75 * prof), largT = larg + 1.5;
      // seuls les fragments isolés sont allongés d'une demi-largeur ; les tracés en chaîne ne se chevauchent pas (pas de pointillés)
      vec2 off = nrm * a_coin.y * largT * .5 + dir * (a_coin.x * 2.0 - 1.0) * larg * .5 * step(genre, .5);
      gl_Position = vec4(mix(pA, pB, a_coin.x) + off * 2.0 / u_res, 0.0, 1.0);
      v_cote = a_coin.y; v_bord = larg / largT;

      float alpha = a_style.y, teinte = a_style.z;
      if (genre < .5) {                                   // fragments : chacun s'allume et s'éteint à son rythme
        float vie = .55 + .45 * sin(a_anim.x + u_horloge / a_anim.y);
        alpha *= vie * (.15 + .95 * prof) * (.9 + .5 * u_activite);
        teinte = clamp(prof * .75 + teinte * .45 - .1, 0.0, 1.25);
      } else if (genre < 1.5) {                           // circuits : une onde de lumière les parcourt
        float v = (.5 + fract(a_anim.x * 7.13) * .9) * (1.0 + 1.6 * u_activite);
        float d = fract(u_horloge / 2600.0 * v + a_anim.w) * 1.8 - a_anim.z;
        float onde = (d >= 0.0 && d < .4) ? 1.0 - d / .4 : 0.0;
        alpha = alpha * (.15 + .6 * prof) + onde * .75 * (.4 + .6 * prof) * (.55 + .9 * u_activite);
        teinte = teinte * prof + .25 + onde * .7;
      } else if (genre < 2.5) {                           // arcs
        alpha *= (.3 + .7 * prof) * (.85 + .4 * u_activite); teinte += .2 * prof;
      } else if (genre < 3.5) {                           // cœur : bat avec le pouls (et la voix)
        alpha *= .5 + .5 * u_pouls; teinte += .12 * u_pouls;
      }
      if (genre < 3.5) {                                  // ondulations qui partent du centre (écoute, parole)
        float w = sin(length(a_a) * 16.0 - u_vague * 6.2832);
        alpha *= 1.0 + u_onde * 1.1 * pow(max(w, 0.0), 3.0);
      }
      alpha *= mix(1.0, .3 + .95 * hash(floor(u_temps / 110.0) + a_anim.x * 13.0), u_alerte);   // erreur : intensité irrégulière
      alpha *= u_lumiere * min(1.0, larg) * .5;          // stockée à demi-intensité : pas de saturation qui jaunirait                // un trait plus fin qu'un pixel devient plus pâle, pas plus net
      v_alpha = alpha; v_teinte = teinte; v_al = u_alerte;
    }`;
  const FS_COULEUR = `precision mediump float;
    varying float v_al;                                   // u_alerte passe par le sommet (précisions différentes VS/FS)
    vec3 palette(float t) {                               // #8F4318 → #D97724 → #FF8C32 → #FFAA45 → point chaud
      vec3 c0 = vec3(.561, .263, .094), c1 = vec3(.851, .467, .141), c2 = vec3(1.0, .549, .196), c3 = vec3(1.0, .667, .271), c4 = vec3(1.0, .80, .58);
      t = clamp(t, 0.0, 1.25) * 3.2;
      if (t < 1.0) return mix(c0, c1, t); if (t < 2.0) return mix(c1, c2, t - 1.0); if (t < 3.0) return mix(c2, c3, t - 2.0); return mix(c3, c4, min(t - 3.0, 1.0));
    }
    vec3 teinter(float t) { return mix(palette(t), vec3(1.0, .33, .16), v_al * .55); }
  `;
  const FS_TRAITS = FS_COULEUR + `
    varying float v_alpha, v_teinte, v_cote, v_bord;
    void main() { float a = v_alpha * (1.0 - smoothstep(v_bord, 1.0, abs(v_cote))); gl_FragColor = vec4(teinter(v_teinte) * a, a); }`;
  const VS_POINTS = `precision highp float;
    attribute vec3 a_p; attribute vec4 a_q, a_r;
    varying float v_alpha, v_teinte, v_al;
    ${COMMUN}
    void main() {
      vec3 p = a_p * (1.0 + a_r.w * sin(u_horloge / 1500.0 + a_r.y));      // dérive légère, organique
      p = u_cam * tourner(p, a_q.x * u_horloge + a_q.w, a_q.yz);
      float prof = clamp((p.z + 1.0) * .5, 0.0, 1.0);
      gl_Position = vec4(p.xy / (1.0 - p.z * .24) * u_S, 0.0, 1.0);
      gl_PointSize = a_r.x * u_px * (.5 + .8 * prof) + 1.5;
      v_alpha = (.15 + .75 * prof) * (.55 + .45 * sin(a_r.y + u_horloge / 1300.0)) * (.7 + .6 * u_activite) * u_lumiere
              * mix(1.0, .3 + .95 * hash(floor(u_temps / 110.0) + a_r.y), u_alerte) * .5;
      v_teinte = .35 + .55 * prof + .25 * a_r.z; v_al = u_alerte;
    }`;
  const FS_POINTS = FS_COULEUR + `
    varying float v_alpha, v_teinte;
    void main() { float d = length(gl_PointCoord - .5) * 2.0, a = v_alpha * (1.0 - smoothstep(.15, 1.0, d)); gl_FragColor = vec4(teinter(v_teinte) * a, a); }`;
  const VS_ECRAN = `attribute vec2 a_xy; varying vec2 v_uv; void main() { v_uv = a_xy * .5 + .5; gl_Position = vec4(a_xy, 0.0, 1.0); }`;
  const FS_COPIE = `precision mediump float; uniform sampler2D u_tex; varying vec2 v_uv; void main() { gl_FragColor = texture2D(u_tex, v_uv); }`;
  const FS_FLOU = `precision mediump float; uniform sampler2D u_tex; uniform vec2 u_pas; varying vec2 v_uv;
    void main() {                                         // gaussienne à 9 points en 5 lectures (filtrage linéaire)
      vec4 c = texture2D(u_tex, v_uv) * .2270270;
      c += (texture2D(u_tex, v_uv + u_pas * 1.3846154) + texture2D(u_tex, v_uv - u_pas * 1.3846154)) * .3162162;
      c += (texture2D(u_tex, v_uv + u_pas * 3.2307692) + texture2D(u_tex, v_uv - u_pas * 3.2307692)) * .0702703;
      gl_FragColor = c;
    }`;
  const FS_COMPO = `precision mediump float;
    uniform sampler2D u_scene, u_b1, u_b2; uniform float u_pouls, u_lumiere, u_alerte, u_bloom, u_clair, u_film; uniform vec4 u_teinte; varying vec2 v_uv;
    void main() {
      vec3 s = texture2D(u_scene, v_uv).rgb;
      if (u_film > .5) { s = min(s, vec3(6.0)); vec3 s2 = s * s; s /= sqrt(sqrt(1.0 + s2 * s2)); }      // le cœur blanchit en douceur, sans bord net
      vec3 c = (s + (texture2D(u_b1, v_uv).rgb * .55 + texture2D(u_b2, v_uv).rgb * .75) * u_bloom) * 3.2;
      vec2 q = (v_uv - .5) * 2.0; float r2 = dot(q, q);
      vec3 halo = vec3(.851, .467, .141) * exp(-r2 * 3.5) * .12 + vec3(1.0, .549, .196) * exp(-r2 * 70.0) * (.22 + .3 * u_pouls)
                + vec3(1.0, .70, .42) * exp(-r2 * 700.0) * (.3 + .4 * u_pouls);
      c += mix(halo, halo * vec3(1.0, .55, .45), u_alerte * .6) * u_lumiere * u_lumiere;
      c += u_film * vec3(1.0, .84, .62) * (exp(-r2 * 420.0) * (.9 + .9 * u_pouls) + exp(-r2 * 90.0) * .28) * u_lumiere;                  // un cœur incandescent : c'est lui qu'on regarde
      // tonalité qui garde la teinte : on compresse la luminance, pas chaque canal (sinon l'orange vire au jaune puis au blanc)
      float m = max(c.r, max(c.g, c.b)); c *= m > 0.0 ? (1.0 - exp(-m * 1.5)) / m : 0.0;
      c = mix(c, vec3(1.0, .97, .90), u_film * .85 * (1.0 - smoothstep(0.0, .10, sqrt(r2))) * smoothstep(1.2, 4.0, m));
      c *= smoothstep(1.0, .975, sqrt(r2));                 // rien ne touche les bords de la toile
      // mode de vie : même lumière, autre couleur ; le centre reste un peu blanc, et une erreur reste rouge
      float l = max(c.r, max(c.g, c.b));
      c = mix(c, l * mix(u_teinte.rgb, vec3(1.0), smoothstep(.8, 1.0, l) * .35), u_teinte.a * (1.0 - u_alerte));
      // fond clair : même dessin, plus couvrant et plus foncé (ajouter de la lumière à du clair ne se verrait pas)
      float a = clamp(max(c.r, max(c.g, c.b)), 0.0, 1.0), k = a > 0.0 ? mix(1.0, pow(a, .72) / a, u_clair) : 1.0;
      gl_FragColor = vec4(c * k * mix(vec3(1.0), vec3(.70, .60, .55), u_clair), a * k);
    }`;

  function compiler(gl, vs, fs, attributs) {
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error("shader : " + gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    }
    attributs.forEach((a, i) => gl.bindAttribLocation(p, i, a));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error("programme : " + gl.getProgramInfoLog(p));
    const u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const info = gl.getActiveUniform(p, i); u[info.name] = gl.getUniformLocation(p, info.name); }
    return { p, u };
  }

  HC.RenduGL = class {
    static contexte(cv) {
      const o = { alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false, preserveDrawingBuffer: false, powerPreference: "low-power" };
      try { return cv.getContext("webgl", o) || cv.getContext("experimental-webgl", o); } catch { return null; }
    }
    // film : la scène en virgule flottante (le cœur ne sature plus en taches) et la lueur à taille constante, quelle que soit la toile
    constructor(cv, densite, film) {
      const gl = this.gl = HC.RenduGL.contexte(cv); if (!gl) throw new Error("WebGL indisponible");
      this.cv = cv; this.G = HC.geometrie(densite); this.W = this.H = 0; this.cibles = null; this.film = !!film; this.type = gl.UNSIGNED_BYTE;
      if (film) {
        const demi = gl.getExtension("OES_texture_half_float");
        if (demi && gl.getExtension("OES_texture_half_float_linear") && gl.getExtension("EXT_color_buffer_half_float")) this.type = demi.HALF_FLOAT_OES;
      }
      this.traits = compiler(gl, VS_TRAITS, FS_TRAITS, ["a_a", "a_b", "a_coin", "a_rot", "a_style", "a_anim"]);
      this.points = compiler(gl, VS_POINTS, FS_POINTS, ["a_p", "a_q", "a_r"]);
      this.copie = compiler(gl, VS_ECRAN, FS_COPIE, ["a_xy"]);
      this.flou = compiler(gl, VS_ECRAN, FS_FLOU, ["a_xy"]);
      this.compo = compiler(gl, VS_ECRAN, FS_COMPO, ["a_xy"]);
      const tampon = (cible, donnees) => { const b = gl.createBuffer(); gl.bindBuffer(cible, b); gl.bufferData(cible, donnees, gl.STATIC_DRAW); return b; };
      this.vbo = tampon(gl.ARRAY_BUFFER, this.G.sommets); this.ibo = tampon(gl.ELEMENT_ARRAY_BUFFER, this.G.index);
      this.pbo = tampon(gl.ARRAY_BUFFER, this.G.particules); this.quad = tampon(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]));
      this.cam = new Float32Array(9);
    }
    cible(w, h) {
      const gl = this.gl, t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, this.type, null);
      for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
      const f = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
      return { t, f, w, h };
    }
    taille(w, h) {
      if (w === this.W && h === this.H) return;
      const gl = this.gl; this.W = w; this.H = h;
      if (this.cibles) for (const c of Object.values(this.cibles)) { gl.deleteTexture(c.t); gl.deleteFramebuffer(c.f); }
      const d = k => [Math.max(1, Math.round(w / k)), Math.max(1, Math.round(h / k))];
      if (this.film) {
        const c = n => this.cible(n, n);
        this.cibles = { scene: c(w), m1: c(Math.round(w / 2)), m2: c(480), q1: c(240), q2: c(240), h1: c(120), h2: c(120) }; return;
      }
      this.cibles = { scene: this.cible(w, h), m2: this.cible(...d(2)), q1: this.cible(...d(4)), q2: this.cible(...d(4)), h1: this.cible(...d(8)), h2: this.cible(...d(8)) };
    }
    uniformes(prog, P) {
      const gl = this.gl, u = prog.u, f = (n, v) => { if (u[n] != null) gl.uniform1f(u[n], v); };
      f("u_horloge", P.horloge); f("u_temps", P.temps % 1e6); f("u_activite", P.activite); f("u_lumiere", P.lumiere); f("u_onde", P.onde);
      f("u_vague", P.vague % 1000); f("u_alerte", P.alerte); f("u_pouls", P.pouls); f("u_px", this.W / 200); f("u_S", .86);
      if (u.u_res) gl.uniform2f(u.u_res, this.W, this.H); if (u.u_cam) gl.uniformMatrix3fv(u.u_cam, false, this.cam);
    }
    ecran(prog, cible, source, regler) {
      const gl = this.gl; gl.bindFramebuffer(gl.FRAMEBUFFER, cible ? cible.f : null); gl.viewport(0, 0, cible ? cible.w : this.W, cible ? cible.h : this.H);
      gl.useProgram(prog.p); gl.bindBuffer(gl.ARRAY_BUFFER, this.quad); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
      for (let i = 1; i < 6; i++) gl.disableVertexAttribArray(i);
      if (source) { gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, source.t); if (prog.u.u_tex) gl.uniform1i(prog.u.u_tex, 0); }
      if (regler) regler(prog.u);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
    // fraction : part des fragments et particules dessinés (qualité adaptative)
    dessiner(P, fraction) {
      const gl = this.gl, C = this.cibles; if (!C || gl.isContextLost()) return;
      // caméra : inclinaison qui respire et léger balancement (mouvements de profondeur)
      const inc = -.36 + .07 * Math.sin(P.horloge / 7300), bal = .06 * Math.sin(P.horloge / 11000);
      const ci = Math.cos(inc), si = Math.sin(inc), cb = Math.cos(bal), sb = Math.sin(bal), m = this.cam;   // Rx(inc) · Ry(bal), colonnes
      m[0] = cb; m[1] = si * sb; m[2] = -ci * sb; m[3] = 0; m[4] = ci; m[5] = si; m[6] = sb; m[7] = -si * cb; m[8] = ci * cb;

      gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
      gl.bindFramebuffer(gl.FRAMEBUFFER, C.scene.f); gl.viewport(0, 0, this.W, this.H); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
      // tous les tracés en un appel
      gl.useProgram(this.traits.p); this.uniformes(this.traits, P);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.ibo);
      [3, 3, 2, 4, 4, 4].reduce((o, n, i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, 80, o * 4); return o + n; }, 0);
      const G = this.G, nFrag = Math.floor((G.nIndex - G.nIndexEssentiels) / 6 * fraction) * 6;
      gl.drawElements(gl.TRIANGLES, G.nIndexEssentiels + nFrag, gl.UNSIGNED_SHORT, 0);
      // toutes les particules en un appel
      gl.useProgram(this.points.p); this.uniformes(this.points, P);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.pbo);
      [3, 4, 4].reduce((o, n, i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, 44, o * 4); return o + n; }, 0);
      for (let i = 3; i < 6; i++) gl.disableVertexAttribArray(i);
      gl.drawArrays(gl.POINTS, 0, Math.max(1, Math.floor(G.nParticules * fraction)));

      // lueur : réduction 1/2 → 1/4, flou ; 1/4 → 1/8, flou plus large
      gl.disable(gl.BLEND);
      const flou = (src, tmp, px, py) => {
        this.ecran(this.flou, tmp, src, u => gl.uniform2f(u.u_pas, px / src.w, 0));
        this.ecran(this.flou, src, tmp, u => gl.uniform2f(u.u_pas, 0, py / src.h));
      };
      if (C.m1) this.ecran(this.copie, C.m1, C.scene);
      this.ecran(this.copie, C.m2, C.m1 || C.scene); this.ecran(this.copie, C.q1, C.m2); flou(C.q1, C.q2, 1, 1);
      this.ecran(this.copie, C.h1, C.q1); flou(C.h1, C.h2, 1.4, 1.4);
      // composition finale sur la toile (fond transparent : la grille hexagonale reste visible)
      this.ecran(this.compo, null, null, u => {
        gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, C.scene.t); gl.uniform1i(u.u_scene, 0);
        gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, C.q1.t); gl.uniform1i(u.u_b1, 1);
        gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, C.h1.t); gl.uniform1i(u.u_b2, 2);
        gl.uniform1f(u.u_pouls, P.pouls); gl.uniform1f(u.u_lumiere, P.lumiere); gl.uniform1f(u.u_alerte, P.alerte); gl.uniform1f(u.u_clair, P.clair || 0); gl.uniform1f(u.u_film, this.film ? 1 : 0); gl.uniform1f(u.u_bloom, .9 + .3 * P.activite);
        const T = P.teinte || [1, 1, 1]; gl.uniform4f(u.u_teinte, T[0], T[1], T[2], P.teinte ? 1 : 0);
      });
      gl.activeTexture(gl.TEXTURE0);
    }
    liberer() { const e = this.gl.getExtension("WEBGL_lose_context"); if (e) e.loseContext(); }
  };
})();

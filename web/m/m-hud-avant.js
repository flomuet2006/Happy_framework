// HAPPY — téléphone : choisit l'interface HUD avant le premier affichage (Réglages › Apparence ; mémorisé sur ce téléphone).
(() => { let hud = true; try { hud = localStorage.getItem("happy.m.hud") !== "off"; } catch (e) {} if (hud) document.documentElement.classList.add("hud"); })();

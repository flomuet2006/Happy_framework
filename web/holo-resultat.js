// Résultat MediaPipe -> mêmes données que celles envoyées par le PC : { cote, points: [[x, y, z]×21], monde: [[x, y, z]×21] }
// (points : 0..1 de l'image NON miroir ; monde : mètres, origine au centre de la main).
export function mainsDepuisResultat(res) {
  return (res.landmarks || []).map((pts, i) => ({
    cote: (res.handedness && res.handedness[i] && res.handedness[i][0] && res.handedness[i][0].categoryName) || "",
    points: pts.map(p => [p.x, p.y, p.z]),
    monde: res.worldLandmarks && res.worldLandmarks[i] ? res.worldLandmarks[i].map(p => [p.x, p.y, p.z]) : null,
  }));
}

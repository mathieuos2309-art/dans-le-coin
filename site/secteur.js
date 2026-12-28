// Calculs de secteur : distances, recherche de commune, filtre par rayon.

export function distanceKm(a, b) {
  const rad = Math.PI / 180;
  const x = Math.sin(((b.lat - a.lat) * rad) / 2) ** 2
    + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(((b.lon - a.lon) * rad) / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(x));
}

export const cleNom = (t) => t.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase()
  .replace(/[^a-z0-9]+/g, " ").replace(/\bst(e?)\b/g, "saint$1").trim();

// Les 8 meilleures communes pour un nom ou un code postal, même incomplet.
export function chercherCommunes(communes, saisie) {
  const q = cleNom(saisie);
  if (q.length < 2) return [];
  if (/^\d+$/.test(q)) {
    return communes.filter((c) => c.cp.some((cp) => cp.startsWith(q)))
      .sort((a, b) => a.cp.length - b.cp.length).slice(0, 8);
  }
  const rang = (c) => {
    const nom = cleNom(c.nom);
    return nom === q ? 0 : nom.startsWith(q) ? 1 : ` ${nom}`.includes(` ${q}`) ? 2 : 3;
  };
  return communes.map((c) => ({ c, r: rang(c) })).filter(({ r }) => r < 3)
    .sort((a, b) => a.r - b.r).slice(0, 8).map(({ c }) => c);
}

// Position de l'activité, à défaut le centre de sa commune (approche), à défaut null.
export function situer(activite, communes) {
  if (activite.lat !== null) return { lat: activite.lat, lon: activite.lon, approche: false };
  const possibles = communes.filter((c) => c.cp.includes(activite.cp)).sort((a, b) => a.cp.length - b.cp.length);
  const seule = possibles[0]?.cp.length === 1 && possibles[1]?.cp.length !== 1 ? possibles[0] : null;
  const commune = possibles.find((c) => c.nom !== "Paris" && cleNom(c.nom) === cleNom(activite.ville ?? "")) ?? seule;
  return commune ? { lat: commune.lat, lon: commune.lon, approche: true } : null;
}

// secteur null = toute la région. Renvoie les activités gardées, leurs distances et le nombre d'insituables.
export function filtrerSecteur(activites, secteur, communes) {
  if (!secteur) return { gardees: activites, distances: new Map(), insituables: 0 };
  const distances = new Map();
  let insituables = 0;
  const gardees = activites.filter((a) => {
    const position = situer(a, communes);
    if (!position) insituables++;
    const km = position ? distanceKm(secteur, position) : Infinity;
    if (km > secteur.rayon) return false;
    distances.set(a.id, { km, approche: position.approche });
    return true;
  });
  return { gardees, distances, insituables };
}

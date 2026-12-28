// Calculs de dates. Tout est en heure de Paris, au format "2026-12-30T20:45", qui se compare comme du texte.

export function maintenantParis(instant = new Date()) {
  return instant.toLocaleString("sv-SE", { timeZone: "Europe/Paris" }).replace(" ", "T").slice(0, 16);
}

export function plusJours(jour, n) {
  const d = new Date(`${jour}T12:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

export const heureConnue = ([debut, fin]) => !(debut.endsWith("T00:00") && fin.endsWith("T23:59"));

function seanceCeJour([debut, fin], jour) {
  if (debut.slice(0, 10) === jour) return true;
  // Une soirée qui finit à 2 h du matin n'est pas une activité du lendemain.
  return debut.slice(0, 10) < jour && (fin.slice(0, 10) > jour || (fin.slice(0, 10) === jour && fin.slice(11) > "06:00"));
}

// Première séance non terminée ce jour-là, ou undefined.
export function seanceDuJour(activite, jour, maintenant) {
  return activite.seances.find((s) => s[1] >= maintenant && seanceCeJour(s, jour));
}

export const estPermanent = (activite) => activite.fin === null;
export const estTerminee = (activite, maintenant) => !estPermanent(activite) && activite.fin < maintenant;

// Range les activités : 7 prochains jours, périodes en cours sans horaires, plus tard, et lieux permanents.
export function classer(activites, maintenant) {
  const aujourdhui = maintenant.slice(0, 10);
  const jours = Array.from({ length: 7 }, (_, i) => ({ jour: plusJours(aujourdhui, i), entrees: [] }));
  const enCours = [];
  const plusTard = [];
  const permanents = [];
  for (const activite of activites) {
    if (estPermanent(activite)) {
      permanents.push({ activite });
      continue;
    }
    if (estTerminee(activite, maintenant)) continue;
    let place = false;
    for (const { jour, entrees } of jours) {
      const seance = seanceDuJour(activite, jour, maintenant);
      if (seance) {
        entrees.push({ activite, seance });
        place = true;
      }
    }
    if (place) continue;
    const prochaine = activite.seances.find((s) => s[1] >= maintenant);
    const debut = (prochaine?.[0] ?? activite.debut).slice(0, 10);
    const jourDebut = jours.find((j) => j.jour === debut);
    const unSeulJour = activite.fin.slice(0, 10) === debut;
    if (!prochaine && jourDebut && (unSeulJour || debut > aujourdhui)) jourDebut.entrees.push({ activite });
    else if (debut <= aujourdhui) enCours.push({ activite });
    else plusTard.push({ activite, seance: prochaine, debut });
  }
  // Sans horaire connu : en fin de journée.
  const heure = (e) => (e.seance && heureConnue(e.seance) ? e.seance[0] : "9999");
  for (const j of jours) j.entrees.sort((a, b) => heure(a).localeCompare(heure(b)));
  enCours.sort((a, b) => a.activite.fin.localeCompare(b.activite.fin));
  plusTard.sort((a, b) => a.debut.localeCompare(b.debut));
  return { jours, enCours, plusTard, permanents };
}

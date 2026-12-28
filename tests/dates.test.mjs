import assert from "node:assert/strict";
import test from "node:test";
import { classer, maintenantParis, plusJours, seanceDuJour } from "../site/dates.js";

const M = "2026-12-28T18:00";
const act = (titre, seances, debut = seances[0]?.[0], fin = seances.at(-1)?.[1]) => ({ titre, seances, debut, fin });
const noms = (entrees) => entrees.map((e) => e.activite.titre);

test("heure de Paris, été comme hiver", () => {
  assert.equal(maintenantParis(new Date("2026-12-28T23:30:00Z")), "2026-12-29T00:30");
  assert.equal(maintenantParis(new Date("2026-07-01T12:00:00Z")), "2026-07-01T14:00");
});

test("changement de mois et d'année", () => assert.equal(plusJours("2026-12-31", 1), "2027-01-01"));

test("une soirée après minuit reste sur son jour", () => {
  const a = act("Soirée", [["2026-12-28T22:00", "2026-12-29T02:00"]]);
  assert.ok(seanceDuJour(a, "2026-12-28", M));
  assert.equal(seanceDuJour(a, "2026-12-29", M), undefined);
});

test("classement par jour", () => {
  const { jours, enCours, plusTard, permanents } = classer([
    act("Tard", [["2026-12-28T21:00", "2026-12-28T23:00"]]),
    act("Tôt", [["2026-12-28T19:00", "2026-12-28T20:00"]]),
    act("Finie", [["2026-12-28T10:00", "2026-12-28T11:00"]]),
    act("Deux jours", [["2026-12-28T10:00", "2026-12-28T11:00"], ["2026-12-29T10:00", "2026-12-29T11:00"]]),
    act("Expo sans horaires", [], "2026-12-01T00:00", "2027-02-01T23:59"),
    act("Journée sans horaires", [], "2026-12-28T00:00", "2026-12-28T23:59"),
    act("Expo qui ouvre", [], "2026-12-30T00:00", "2027-02-01T23:59"),
    act("Musée", [], null, null),
    act("Mars", [["2027-03-01T10:00", "2027-03-01T11:00"]]),
  ], M);
  assert.deepEqual(noms(jours[0].entrees), ["Tôt", "Tard", "Journée sans horaires"]);
  assert.deepEqual(noms(jours[1].entrees), ["Deux jours"]);
  assert.deepEqual(noms(jours[2].entrees), ["Expo qui ouvre"]);
  assert.deepEqual(noms(enCours), ["Expo sans horaires"]);
  assert.deepEqual(noms(plusTard), ["Mars"]);
  assert.deepEqual(noms(permanents), ["Musée"]);
});

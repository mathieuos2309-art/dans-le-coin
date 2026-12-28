import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { chercherCommunes, distanceKm, filtrerSecteur, situer } from "../site/secteur.js";

const communes = JSON.parse(readFileSync(new URL("../site/communes/ile-de-france.json", import.meta.url)));
const noms = (saisie) => chercherCommunes(communes, saisie).map((c) => c.nom);

test("distance Notre-Dame - château de Versailles : environ 17 km", () => {
  const km = distanceKm({ lat: 48.853, lon: 2.3499 }, { lat: 48.8049, lon: 2.1204 });
  assert.ok(km > 17 && km < 18, String(km));
});

test("recherche par nom, sans accents, et par code postal", () => {
  assert.equal(noms("montreuil")[0], "Montreuil");
  assert.equal(noms("montr")[0], "Montreuil"); // la plus peuplée d'abord
  assert.equal(noms("SAINT OUEN sur s")[0], "Saint-Ouen-sur-Seine");
  assert.equal(noms("st denis")[0], "Saint-Denis");
  assert.equal(noms("75011")[0], "Paris 11e");
  assert.ok(noms("94300").includes("Vincennes"));
  assert.deepEqual(noms("zzzz"), []);
  assert.deepEqual(noms(""), []);
});

test("rayon, position approchée et activités insituables", () => {
  const act = (id, champs) => ({ id, lat: null, lon: null, cp: null, ville: null, ...champs });
  const secteur = { lat: 48.8472, lon: 2.4393, rayon: 5 }; // Vincennes
  const { gardees, distances, insituables } = filtrerSecteur([
    act("pres", { lat: 48.85, lon: 2.44 }),
    act("loin", { lat: 48.8049, lon: 2.1204 }),
    act("commune", { cp: "94300", ville: "Vincennes" }),
    act("nulle-part"),
  ], secteur, communes);
  assert.deepEqual(gardees.map((a) => a.id), ["pres", "commune"]);
  assert.deepEqual([distances.get("pres").approche, distances.get("commune").approche], [false, true]);
  assert.equal(insituables, 1);
});

test("code postal partagé : on ne choisit pas une commune au hasard", () => {
  const cp = communes.map((c) => c.cp[0]).find((p) => communes.filter((c) => c.cp[0] === p && c.cp.length === 1).length > 1);
  assert.equal(situer({ lat: null, cp, ville: null }, communes), null);
});

test("sans secteur, tout est gardé", () => assert.equal(filtrerSecteur([{ id: 1 }], null, []).gardees.length, 1));

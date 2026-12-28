"""Régénère site/communes/<région>.json (communes, codes postaux, centre). À relancer une fois par an environ.

Source : geo.api.gouv.fr (Licence Ouverte 2.0).
"""
import json
import sys
from pathlib import Path

from commun import lire_json

RACINE = Path(__file__).resolve().parent.parent
API = "https://geo.api.gouv.fr/communes?codeRegion={}&fields=nom,codesPostaux,centre,population&type={}"


def main(region):
    code = json.loads((RACINE / "regions" / f"{region}.json").read_text(encoding="utf-8"))["code_insee"]
    brutes = [c for t in ("commune-actuelle", "arrondissement-municipal") for c in lire_json(API.format(code, t))]
    # Les plus peuplées d'abord : ce sont les premières proposées à la recherche.
    brutes.sort(key=lambda c: c.get("population") or 0, reverse=True)
    communes = []
    for c in brutes:
        lon, lat = c["centre"]["coordinates"]
        nom = c["nom"].replace(" Arrondissement", "")
        communes.append({"nom": nom, "cp": c["codesPostaux"], "lat": round(lat, 4), "lon": round(lon, 4)})
    sortie = RACINE / "site" / "communes" / f"{region}.json"
    sortie.write_text(json.dumps(communes, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(communes)} communes")


if __name__ == "__main__":
    main(*sys.argv[1:] or ["ile-de-france"])

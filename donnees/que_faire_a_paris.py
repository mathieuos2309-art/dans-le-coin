"""Source « Que faire à Paris » (Ville de Paris, licence ODbL), sans clé."""
import re
from datetime import datetime, timedelta

from commun import dans_region, lien, lire_json, texte

INFOS = {
    "id": "paris",
    "nom": "Que faire à Paris (Ville de Paris)",
    "page": "https://opendata.paris.fr/explore/dataset/que-faire-a-paris-/",
    "licence": "ODbL",
    "licence_url": "https://opendatacommons.org/licenses/odbl/1-0/",
}
URL = "https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/que-faire-a-paris-/exports/json"

# Point que la source attribue aux adresses qu'elle n'a pas su localiser (Hôtel de Ville).
POINT_PAR_DEFAUT = (48.856578, 2.351828)


def telecharger():
    return lire_json(URL)


def _heure(valeur):
    # Les fuseaux de la source sont faux (+02:00 même en hiver) : l'heure écrite est déjà celle de Paris.
    return valeur[:16]


def _seances(brut):
    seances = set()
    for morceau in (brut or "").split(";"):
        if "_" not in morceau:
            continue
        debut, fin = map(_heure, morceau.split("_"))
        if fin < debut:
            if fin[:10] == debut[:10]:  # se termine après minuit
                fin = (datetime.fromisoformat(fin) + timedelta(days=1)).isoformat(timespec="minutes")
            else:
                fin = debut
        seances.add((debut, fin))
    return [list(s) for s in sorted(seances)]


def _position(brut, limites):
    p = brut.get("lat_lon")
    if not p:
        return None, None
    lat, lon = p["lat"], p["lon"]
    par_defaut = all(abs(a - b) < 1e-5 for a, b in zip((lat, lon), POINT_PAR_DEFAUT))
    if par_defaut or not dans_region(lat, lon, limites):
        return None, None
    return round(lat, 6), round(lon, 6)


def _ville(brut):
    ville, cp = texte(brut.get("address_city")), brut.get("address_zipcode") or ""
    if cp.startswith("75"):
        return "Paris"
    return None if (ville or "").lower() == "à venir" else ville


def convertir(brut, limites):
    """Une fiche de la source -> une activité, ou None si elle est inutilisable (sans titre ou sans date)."""
    seances = _seances(brut.get("occurrences"))
    if seances:
        debut, fin = seances[0][0], max(s[1] for s in seances)
    elif brut.get("date_start") and brut.get("date_end"):
        debut, fin = _heure(brut["date_start"]), _heure(brut["date_end"])
    else:
        return None
    titre = texte(brut.get("title"))
    if not titre:
        return None
    lat, lon = _position(brut, limites)
    return {
        "id": f"paris-{brut['id']}",
        "source": "paris",
        "titre": titre,
        "description": texte(brut.get("lead_text")),
        "lieu": texte(brut.get("address_name")),
        "adresse": texte(brut.get("address_street")),
        "cp": cp if re.fullmatch(r"\d{5}", cp := (brut.get("address_zipcode") or "").strip()) else None,
        "ville": _ville(brut),
        "lat": lat,
        "lon": lon,
        "debut": debut,
        "fin": fin,
        "seances": seances,
        "prix": texte(brut.get("price_type")),
        "prix_detail": texte(brut.get("price_detail")),
        "public": texte(brut.get("audience")),
        "tags": [t for t in (brut.get("qfap_tags") or "").split(";") if t],
        "lien": lien(brut.get("contact_url")) or lien(brut.get("access_link")),
        "lien_source": lien(brut.get("url")),
        "maj": brut.get("updated_at") or "",
    }

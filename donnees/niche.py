"""Activités de niche saisies à la main dans regions/<région>-niche.csv. Mode d'emploi dans le README."""
import csv
import hashlib
import io
import re
import urllib.parse
from datetime import datetime
from pathlib import Path

from commun import cle, code_postal, dans_region, lien, lire_json, texte

INFOS = {
    "id": "niche",
    "nom": "Sélection « Dans le coin »",
    "page": "https://github.com/mathieuos2309-art/dans-le-coin/blob/main/regions/ile-de-france-niche.csv",
    "licence": "ODbL",
    "licence_url": "https://opendatacommons.org/licenses/odbl/1-0/",
}
PEUT_ETRE_VIDE = True
DOSSIER = Path(__file__).resolve().parent.parent / "regions"
GEOCODAGE = "https://data.geopf.fr/geocodage/search?limit=1&q="


def telecharger(region):
    octets = (DOSSIER / region["niche"]).read_bytes()
    try:
        contenu = octets.decode("utf-8-sig")
    except UnicodeDecodeError:  # fichier enregistré par un ancien Excel
        contenu = octets.decode("cp1252")
    separateur = ";" if ";" in contenu.partition("\n")[0] else ","
    lignes = []
    for numero, brute in enumerate(csv.DictReader(io.StringIO(contenu), delimiter=separateur), start=2):
        ligne = {k.strip(): (v or "").strip() for k, v in brute.items() if k and not isinstance(v, list)}
        if any(ligne.values()):
            lignes.append({**ligne, "numero": numero})
    return lignes


def _date(valeur):
    """« 31/01/2027 » ou « 2027-01-31 » -> « 2027-01-31 »."""
    if not valeur:
        return None
    for modele in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(valeur, modele).strftime("%Y-%m-%d")
        except ValueError:
            pass
    raise ValueError(f"date « {valeur} » illisible, écrire JJ/MM/AAAA")


def _position(ligne, limites):
    if ligne.get("latitude") and ligne.get("longitude"):
        lat, lon = (float(ligne[k].replace(",", ".")) for k in ("latitude", "longitude"))
        if not dans_region(lat, lon, limites):
            raise ValueError("latitude et longitude hors de la région")
        return round(lat, 6), round(lon, 6)
    if not ligne.get("adresse"):
        return None, None
    recherche = " ".join(filter(None, (ligne.get(k) for k in ("adresse", "code_postal", "ville"))))
    try:
        trouves = lire_json(GEOCODAGE + urllib.parse.quote(recherche))["features"]
    except (OSError, ValueError, KeyError) as erreur:
        print(f"::warning::Géocodage indisponible, ligne {ligne['numero']} : {erreur}")
        return None, None
    if not trouves or trouves[0]["properties"]["score"] < 0.6:
        print(f"::warning::Fichier de niche, ligne {ligne['numero']} : adresse introuvable, activité absente de la carte")
        return None, None
    lon, lat = trouves[0]["geometry"]["coordinates"]
    return (round(lat, 6), round(lon, 6)) if dans_region(lat, lon, limites) else (None, None)


def _prix(valeur):
    if not valeur:
        return None, None
    if re.fullmatch(r"gratuite?|payante?", valeur, re.I):
        return valeur.lower().removesuffix("e"), None
    return ("gratuit" if valeur.lower().startswith("gratuit") else "payant"), valeur


def _activite(ligne, limites):
    titre, url = texte(ligne.get("titre")), lien(ligne.get("lien"))
    if not titre or not url:
        raise ValueError("le titre et un lien commençant par https:// sont obligatoires")
    if not ligne.get("ville") and not ligne.get("code_postal"):
        raise ValueError("indiquer la ville ou le code postal")
    debut, fin = _date(ligne.get("debut")), _date(ligne.get("fin"))
    debut, fin = debut or fin, fin or debut
    if debut and fin < debut:
        raise ValueError("la date de fin est avant la date de début")
    lat, lon = _position(ligne, limites)
    prix, detail = _prix(ligne.get("prix"))
    return {
        "id": "niche-" + hashlib.sha1(cle(f"{titre} {ligne.get('ville')} {debut}").encode()).hexdigest()[:10],
        "source": "niche",
        "titre": titre,
        "description": texte(ligne.get("description")),
        "lieu": None,
        "adresse": texte(ligne.get("adresse")),
        "cp": code_postal(ligne.get("code_postal")),
        "ville": texte(ligne.get("ville")),
        "lat": lat,
        "lon": lon,
        "debut": debut and f"{debut}T00:00",
        "fin": fin and f"{fin}T23:59",
        "seances": [[f"{debut}T00:00", f"{fin}T23:59"]] if debut and debut == fin else [],
        "horaires": texte(ligne.get("horaires")),
        "prix": prix,
        "prix_detail": detail,
        "public": texte(ligne.get("public")),
        "tags": [t.strip() for t in ligne.get("themes", "").split(",") if t.strip()],
        "lien": url,
        "lien_source": None,
        "maj": _date(ligne.get("verifie_le")) or "",
    }


def convertir(ligne, limites):
    try:
        return _activite(ligne, limites)
    except ValueError as erreur:  # une ligne fautive ne doit pas bloquer les autres
        print(f"::warning::Fichier de niche, ligne {ligne['numero']} ignorée : {erreur}")
        return None

"""Source DATAtourisme (offices de tourisme), fichier régional quotidien de data.gouv.fr, sans clé.

Surtout des lieux permanents. Ni prix ni horaires dans ce fichier : ils restent « non renseignés ».
"""
import csv
import io
import re
from collections import defaultdict
from datetime import date

from commun import code_postal, dans_region, lien, lire_octets, texte

INFOS = {
    "id": "datatourisme",
    "nom": "DATAtourisme (offices de tourisme)",
    "page": "https://www.data.gouv.fr/datasets/datatourisme-la-plateforme-nationale-des-donnees-touristiques",
    "licence": "Licence Ouverte 2.0",
    "licence_url": "https://www.etalab.gouv.fr/licence-ouverte-open-licence/",
}
URL = "https://www.data.gouv.fr/api/1/datasets/r/{}"

GARDES = {"Event", "CulturalSite", "SportsAndLeisurePlace", "NaturalHeritage", "Visit", "Tour", "CraftsmanShop",
          "TastingProvider", "ActivityProvider", "Hammam", "EquipmentRental"}
ECARTES = {"Accommodation", "NonHousingRealEstateRental", "ConventionCentre", "BusinessPlace", "BusinessEvent",
           "TouristInformationCenter", "LocalTouristOffice", "IceCreamShop", "MedicalPlace"}
# Un restaurant ou un bar n'est gardé que s'il est aussi l'un de ces lieux.
PLUS_QU_UN_RESTAURANT = {"Event", "CulturalSite", "NightClub", "Cabaret", "Theater", "TastingProvider", "NaturalHeritage"}

# Du plus précis au plus général : les deux premiers trouvés sont affichés.
THEMES = {
    "BricABrac": "Brocante", "Market": "Marché", "CoveredMarket": "Marché", "Museum": "Musée", "Castle": "Château",
    "ParkAndGarden": "Parc ou jardin", "ZooAnimalPark": "Zoo", "TeachingFarm": "Ferme pédagogique", "Library": "Bibliothèque",
    "ArtGalleryOrExhibitionGallery": "Galerie", "Cabaret": "Cabaret", "Theater": "Théâtre", "Cinema": "Cinéma",
    "NightClub": "Boîte de nuit", "Casino": "Casino", "ReligiousSite": "Lieu de culte", "ArcheologicalSite": "Archéologie",
    "InterpretationCentre": "Centre d’interprétation", "RemembranceSite": "Lieu de mémoire", "DefenceSite": "Lieu de mémoire",
    "Mill": "Moulin", "IndustrialSite": "Patrimoine industriel", "EquestrianCenter": "Équitation", "SwimmingPool": "Piscine",
    "GolfCourse": "Golf", "MiniGolf": "Mini-golf", "ClimbingWall": "Escalade", "BowlingAlley": "Bowling", "TennisComplex": "Tennis",
    "TrackRollerOrSkateBoard": "Roller et skate", "Stadium": "Stade", "FitnessCenter": "Remise en forme", "Hammam": "Hammam",
    "ThemePark": "Parc de loisirs", "SightseeingBoat": "Bateau", "Beach": "Baignade", "CyclingTour": "Balade à vélo",
    "HorseTour": "Balade à cheval", "WalkingTour": "Balade à pied", "CraftsmanShop": "Artisan", "TastingProvider": "Producteur",
    "Concert": "Concert", "Festival": "Festival", "TheaterEvent": "Théâtre", "ExhibitionEvent": "Expo", "ShowEvent": "Spectacle",
    "SportsEvent": "Sport", "Visit": "Visite", "RemarkableBuilding": "Patrimoine", "CityHeritage": "Patrimoine",
    "NaturalHeritage": "Nature", "Tour": "Balade", "ActivityProvider": "Loisirs", "EquipmentRental": "Location de matériel", "CulturalEvent": "Culture",
    "CulturalSite": "Culture", "SportsAndLeisurePlace": "Sport et loisirs",
}


def _types(brut):
    return {t.split("/")[-1].split("#")[-1] for t in brut["Categories_de_POI"].split("|")}


def _commune(brut):
    cp, _, ville = brut["Code_postal_et_commune"].partition("#")
    ville = re.sub(r"^Paris .*Arrondissement$", "Paris", ville.strip())
    return code_postal(cp), ville or None


def _adresse(brut):
    adresse = texte(brut["Adresse_postale"])
    return None if adresse in (None, "NC") else adresse


def telecharger(region):
    lignes = csv.DictReader(io.StringIO(lire_octets(URL.format(region["datatourisme"])).decode("utf-8-sig")))
    return marquer_positions(list(lignes))


def marquer_positions(brutes):
    """Un point partagé par 3 codes postaux, ou par 3 fiches sans adresse, est une position par défaut."""
    points = defaultdict(list)
    for b in brutes:
        points[b["Latitude"][:9], b["Longitude"][:8]].append(b)
    for groupe in points.values():
        douteux = len({b["Code_postal_et_commune"] for b in groupe}) >= 3 or sum(not _adresse(b) for b in groupe) >= 3
        for b in groupe:
            b["position_douteuse"] = douteux
    return brutes


def _dates(brut, types):
    """(début, fin, séances). Tout à None ou vide pour un lieu permanent."""
    if "Event" not in types or "Market" in types:  # les marchés sont saisis « du 1er janvier au 31 décembre »
        return None, None, []
    periodes = sorted(p.split("<->") for p in brut["Periodes_regroupees"].split("|") if "<->" in p)
    if not periodes:
        raise ValueError("événement sans date")
    debut, fin = f"{periodes[0][0]}T00:00", f"{max(p[1] for p in periodes)}T23:59"
    # Une longue période ne dit pas quels jours c'est ouvert : pas de séance inventée.
    courtes = all((date.fromisoformat(b) - date.fromisoformat(a)).days < 7 for a, b in periodes)
    return debut, fin, [[f"{a}T00:00", f"{b}T23:59"] for a, b in periodes] if courtes else []


def _lien(brut):
    liens = [u for u in (lien(v) for v in re.split(r"#|<>", brut["Contacts_du_POI"])) if u]
    reseaux = re.compile(r"facebook|instagram|twitter|youtube|tiktok|linkedin|//x\.com", re.I)
    return next((u for u in liens if not reseaux.search(u)), liens[0] if liens else None)


def _resume(brut, taille=500):
    t = texte(brut["Description"])
    return t if not t or len(t) <= taille else t[:taille].rsplit(" ", 1)[0] + "…"


def convertir(brut, limites):
    types, titre = _types(brut), texte(brut["Nom_du_POI"])
    if not types & GARDES or types & ECARTES or not titre or titre.lower().startswith("monument aux morts"):
        return None
    if "FoodEstablishment" in types and not types & PLUS_QU_UN_RESTAURANT:
        return None
    try:
        debut, fin, seances = _dates(brut, types)
    except ValueError:
        return None
    lat, lon = float(brut["Latitude"]), float(brut["Longitude"])
    if brut.get("position_douteuse") or not dans_region(lat, lon, limites):
        lat = lon = None
    cp, ville = _commune(brut)
    return {
        "id": "dt-" + brut["URI_ID_du_POI"].split("/")[-1],
        "source": "datatourisme",
        "titre": titre,
        "description": _resume(brut),
        "lieu": None,
        "adresse": _adresse(brut),
        "cp": cp,
        "ville": ville,
        "lat": lat and round(lat, 6),
        "lon": lon and round(lon, 6),
        "debut": debut,
        "fin": fin,
        "seances": seances,
        "prix": None,
        "prix_detail": None,
        "public": None,
        "tags": list(dict.fromkeys(nom for t, nom in THEMES.items() if t in types))[:2],
        "lien": _lien(brut),
        "lien_source": None,
        "maj": brut["Date_de_mise_a_jour"],
    }

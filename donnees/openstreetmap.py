"""Source OpenStreetMap : lieux permanents, extrait régional d'OpenStreetMap France (licence ODbL), sans clé."""
import re
import shutil
import tempfile
import urllib.request
from pathlib import Path

from commun import code_postal, lien, lire_json, texte
from doublons import metres

INFOS = {
    "id": "osm",
    "nom": "OpenStreetMap (© ses contributeurs)",
    "page": "https://www.openstreetmap.org/copyright",
    "licence": "ODbL",
    "licence_url": "https://opendatacommons.org/licenses/odbl/1-0/",
}
URL = "https://download.openstreetmap.fr/extracts/europe/france/{}-latest.osm.pbf"
CONTOURS = "https://geo.api.gouv.fr/communes?codeRegion={}&fields=nom,codesPostaux,contour&type=commune-actuelle,arrondissement-municipal"

# (étiquette, valeur) -> thème. Le premier trouvé gagne : du plus précis au plus général.
THEMES = {
    ("amenity", "public_bookcase"): "Boîte à livres", ("amenity", "give_box"): "Don et partage", ("amenity", "food_sharing"): "Don et partage",
    ("amenity", "planetarium"): "Planétarium", ("man_made", "observatory"): "Astronomie", ("amenity", "toy_library"): "Ludothèque",
    ("amenity", "theatre"): "Théâtre", ("amenity", "cinema"): "Cinéma", ("amenity", "music_venue"): "Salle de concert",
    ("amenity", "nightclub"): "Boîte de nuit", ("amenity", "arts_centre"): "Culture", ("amenity", "library"): "Bibliothèque",
    ("amenity", "marketplace"): "Marché", ("amenity", "public_bath"): "Bains", ("amenity", "lavoir"): "Lavoir", ("historic", "lavoir"): "Lavoir",
    ("amenity", "social_centre"): "Vie associative", ("amenity", "community_centre"): "Vie associative",
    ("social_facility", "food_bank"): "Solidarité", ("social_facility", "soup_kitchen"): "Solidarité",
    ("leisure", "nature_reserve"): "Réserve naturelle", ("leisure", "bird_hide"): "Observation des oiseaux", ("leisure", "wildlife_hide"): "Observation des animaux",
    ("leisure", "escape_game"): "Escape game", ("leisure", "hackerspace"): "Atelier partagé", ("leisure", "amusement_arcade"): "Salle de jeux",
    ("leisure", "indoor_play"): "Jeux pour enfants", ("leisure", "miniature_golf"): "Mini-golf", ("leisure", "sauna"): "Sauna",
    ("leisure", "turkish_bath"): "Hammam", ("leisure", "spa"): "Bien-être", ("leisure", "bowling_alley"): "Bowling",
    ("leisure", "water_park"): "Piscine", ("leisure", "ice_rink"): "Patinoire", ("leisure", "trampoline_park"): "Trampoline",
    ("leisure", "high_ropes_course"): "Accrobranche", ("leisure", "barefoot"): "Sentier pieds nus", ("leisure", "axe_throwing"): "Lancer de hache",
    ("sport", "table_tennis"): "Ping-pong", ("sport", "chess"): "Échecs", ("sport", "boules"): "Pétanque", ("sport", "skateboard"): "Roller et skate",
    ("sport", "climbing_adventure"): "Accrobranche", ("sport", "laser_tag"): "Laser game", ("sport", "karting"): "Karting", ("sport", "paintball"): "Paintball",
    ("sport", "wakeboarding"): "Sports nautiques", ("sport", "canoe"): "Sports nautiques", ("sport", "sailing"): "Sports nautiques", ("sport", "rowing"): "Sports nautiques",
    ("climbing", "crag"): "Escalade", ("leisure", "fitness_station"): "Sport en plein air",
    ("leisure", "horse_riding"): "Équitation", ("leisure", "golf_course"): "Golf", ("leisure", "dance"): "Danse",
    ("tourism", "museum"): "Musée", ("tourism", "aquarium"): "Aquarium", ("tourism", "zoo"): "Zoo", ("tourism", "theme_park"): "Parc de loisirs",
    ("tourism", "gallery"): "Galerie", ("tourism", "viewpoint"): "Point de vue", ("tourism", "picnic_site"): "Pique-nique",
    ("artwork_type", "mural"): "Street art", ("artwork_type", "graffiti"): "Street art", ("artwork_type", "mosaic"): "Street art",
    ("artwork_type", "installation"): "Art en plein air", ("artwork_type", "painting"): "Street art",
    ("historic", "archaeological_site"): "Archéologie", ("historic", "castle"): "Château", ("historic", "manor"): "Patrimoine", ("historic", "fort"): "Patrimoine",
    ("historic", "ruins"): "Ruines", ("historic", "monastery"): "Patrimoine", ("historic", "city_gate"): "Patrimoine", ("historic", "aqueduct"): "Patrimoine",
    ("historic", "monument"): "Patrimoine", ("historic", "heritage"): "Patrimoine", ("historic", "tower"): "Patrimoine", ("historic", "industrial"): "Patrimoine industriel",
    ("man_made", "windmill"): "Moulin", ("man_made", "watermill"): "Moulin", ("denotation", "natural_monument"): "Arbre remarquable", ("denotation", "landmark"): "Arbre remarquable",
    ("shop", "farm"): "Vente à la ferme", ("shop", "antiques"): "Antiquités", ("shop", "second_hand"): "Seconde main", ("shop", "charity"): "Seconde main",
    ("shop", "games"): "Jeux de société", ("club", "board_games"): "Jeux de société", ("club", "chess"): "Échecs", ("club", "nature"): "Nature", ("club", "photography"): "Photo",
    ("shop", "pottery"): "Artisan", ("craft", "brewery"): "Brasserie artisanale", ("craft", "beekeeper"): "Apiculture", ("craft", "winery"): "Producteur", ("craft", "distillery"): "Producteur",
    **{("craft", c): "Artisan" for c in ("pottery", "handicraft", "bookbinder", "sculptor", "stained_glass", "luthier", "blacksmith", "glassblower", "engraver", "printmaker", "atelier")},
    ("tourism", "attraction"): "Curiosité", ("leisure", "garden"): "Parc ou jardin", ("leisure", "park"): "Parc ou jardin",
    ("leisure", "playground"): "Aire de jeux", ("leisure", "sports_centre"): "Sport et loisirs",
}
CLES = sorted({cle for cle, _ in THEMES})

# Intéressants même sans nom : on leur donne un titre qui dit ce qu'ils sont.
SANS_NOM = {
    "Boîte à livres": "Boîte à livres", "Ping-pong": "Table de ping-pong", "Échecs": "Table d’échecs", "Pétanque": "Terrain de pétanque",
    "Roller et skate": "Skatepark", "Point de vue": "Point de vue", "Observation des oiseaux": "Observatoire à oiseaux",
    "Observation des animaux": "Observatoire de la faune", "Lavoir": "Lavoir", "Pique-nique": "Aire de pique-nique",
    "Sport en plein air": "Agrès de plein air", "Mini-golf": "Mini-golf", "Don et partage": "Boîte à dons",
}
NOM_ECARTE = re.compile(r"^\W*\w{0,2}\W*$|^[A-Z]{2,4}[_-]?\d+|^\d|sans titre|résidence|\bprivée?\b|cash ?(express|converters)|easy ?cash|disney|^gymnase\b", re.I)
VIE_ASSOCIATIVE = re.compile(r"quartier|mjc|jeunes|soci(o|al)|culturel|associati|foyer rural|écologie|citoyen", re.I)

_JOURS = {"Mo": "lun.", "Tu": "mar.", "We": "mer.", "Th": "jeu.", "Fr": "ven.", "Sa": "sam.", "Su": "dim.", "PH": "jours fériés", "SH": "vacances scolaires"}
_MOIS = dict(zip("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
                 "janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.".split()))
_AUTRES = {"off": "fermé", "closed": "fermé", "open": "ouvert", "sunrise": "lever du soleil", "sunset": "coucher du soleil"}
_MOTS = _JOURS | _MOIS | _AUTRES


def horaires(brut):
    """« Mo-Fr 09:00-18:00; Su off » -> texte français. None si le format n'est pas compris."""
    brut = (brut or "").strip()
    if brut == "24/7":
        return "Tous les jours, 24 h/24"
    if not brut or '"' in brut or len(brut) > 300:
        return None
    if any(mot not in _MOTS for mot in re.findall(r"[A-Za-zÀ-ÿ]+", brut)) or re.search(r"[^\w\s:;,.+/-]", brut):
        return None

    def heure(m):
        h, minutes = int(m[1]) % 24, m[2]
        return f"{h} h" + (f" {minutes}" if minutes != "00" else "")

    t = re.sub(r"\b(\d{1,2}):(\d{2})\b", heure, brut)
    t = re.sub(r"[A-Za-z]+", lambda m: "h" if m[0] == "h" else _MOTS[m[0]], t)
    t = re.sub(r"\s*,\s*", ", ", re.sub(r"\s*-\s*", " à ", t))
    return "\n".join(p.strip() for p in t.split(";") if p.strip())


def _theme(tags):
    for (cle, valeur), theme in THEMES.items():
        if valeur in tags.get(cle, "").split(";"):
            return theme
    return None


def _retenir(tags):
    """Thème et titre, ou None si l'objet n'est pas une activité accessible."""
    if tags.get("access") in ("private", "no", "permit") or tags.get("garden:type") in ("private", "residential") or "attraction" in tags:
        return None
    theme, nom = _theme(tags), texte(tags.get("name:fr") or tags.get("name"))
    if not theme or nom and NOM_ECARTE.search(nom):
        return None
    if theme == "Vie associative" and not VIE_ASSOCIATIVE.search(nom or ""):
        return None
    titre = nom or SANS_NOM.get(theme)
    return (theme, titre) if titre else None


def _dans(lon, lat, anneau):
    dedans = False
    for (x1, y1), (x2, y2) in zip(anneau, anneau[1:]):
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            dedans = not dedans
    return dedans


class Communes:
    """Retrouve la commune d'un point grâce aux contours officiels."""

    def __init__(self, brutes):
        self.zones = []
        for c in brutes:
            if c["nom"] == "Paris":  # les arrondissements sont plus précis
                continue
            g = c["contour"]
            for polygone in g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]:
                xs, ys = zip(*polygone[0])
                self.zones.append((min(xs), max(xs), min(ys), max(ys), polygone, c))

    def trouver(self, lat, lon):
        for x1, x2, y1, y2, polygone, c in self.zones:
            if x1 <= lon <= x2 and y1 <= lat <= y2 and _dans(lon, lat, polygone[0]) and not any(_dans(lon, lat, t) for t in polygone[1:]):
                return c
        return None


def _objets(chemin):
    """Objets étiquetés du fichier, avec un point : le nœud, ou le milieu du contour extérieur."""
    import osmium

    filtre = osmium.filter.KeyFilter(*CLES)
    lecture = osmium.FileProcessor(str(chemin)).with_areas(filtre).with_filter(filtre)
    for o in lecture:
        if o.is_node():
            identifiant, lat, lon = f"node/{o.id}", o.location.lat, o.location.lon
        elif o.is_area():
            points = [(n.lat, n.lon) for anneau in o.outer_rings() for n in anneau]
            if not points:  # contour incomplet dans l'extrait
                continue
            lat, lon = ((min(v) + max(v)) / 2 for v in zip(*points))
            identifiant = f"{'way' if o.from_way() else 'relation'}/{o.orig_id()}"
        else:
            continue
        yield {"id": identifiant, "lat": lat, "lon": lon, "tags": dict(o.tags), "maj": o.timestamp.strftime("%Y-%m-%d") if o.timestamp.year > 2000 else ""}


def telecharger(region):
    communes = Communes(lire_json(CONTOURS.format(region["code_insee"])))
    with tempfile.TemporaryDirectory() as dossier:
        chemin = Path(dossier) / "region.osm.pbf"
        with urllib.request.urlopen(URL.format(region["osm"]), timeout=120) as reponse, chemin.open("wb") as fichier:
            shutil.copyfileobj(reponse, fichier)
        return preparer(_objets(chemin), communes)


def preparer(objets, communes):
    parcs, retenus = [], []
    for o in objets:
        if o["tags"].get("tourism") in ("theme_park", "zoo"):
            parcs.append(o)
        if choix := _retenir(o["tags"]):
            retenus.append({**o, "theme": choix[0], "titre": choix[1]})
    # Les « attractions » à l'intérieur d'un parc de loisirs ou d'un zoo ne se visitent pas seules.
    retenus = [o for o in retenus if o["theme"] != "Curiosité" or all(metres(o, p) > 1000 for p in parcs)]
    for o in retenus:
        o["commune"] = communes.trouver(o["lat"], o["lon"])
    return retenus


def convertir(o, limites):
    commune, t = o["commune"], o["tags"]
    if not commune:  # hors de la région
        return None
    cps = commune["codesPostaux"]
    adresse = " ".join(filter(None, (t.get("addr:housenumber"), t.get("addr:street")))) if t.get("addr:street") else None
    artiste = texte(t.get("artist_name"))
    return {
        "id": "osm-" + o["id"].replace("/", "-"),
        "source": "osm",
        "titre": o["titre"],
        "description": texte(t.get("description:fr") or t.get("description")) or (f"Œuvre de {artiste}." if artiste else None),
        "lieu": None,
        "adresse": texte(adresse),
        "cp": code_postal(t.get("addr:postcode")) or (cps[0] if len(cps) == 1 else None),
        "ville": "Paris" if commune["nom"].startswith("Paris ") else commune["nom"],
        "lat": round(o["lat"], 6),
        "lon": round(o["lon"], 6),
        "debut": None,
        "fin": None,
        "seances": [],
        "horaires": horaires(t.get("opening_hours")),
        "prix": {"yes": "payant", "no": "gratuit"}.get(t.get("fee")),
        "prix_detail": texte(t.get("charge")),
        "public": None,
        "tags": [o["theme"]],
        "lien": lien(t.get("website") or t.get("contact:website")),
        "lien_source": f"https://www.openstreetmap.org/{o['id']}",
        "maj": o["maj"],
    }

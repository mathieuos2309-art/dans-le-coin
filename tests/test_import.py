import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "donnees"))
import datatourisme as dt
import importer
import niche
import openstreetmap as osm
import que_faire_a_paris as paris
from commun import lien, texte
from doublons import rapprocher

LIMITES = {"sud": 48.1, "nord": 49.25, "ouest": 1.44, "est": 3.57}
REGION = {"limites": LIMITES}
MAINTENANT = "2026-12-28T18:00"


def brute(**champs):
    base = {"id": "1", "title": "Concert", "address_street": "3 rue A", "address_zipcode": "75006",
            "lat_lon": {"lat": 48.85, "lon": 2.33}, "price_type": "payant", "updated_at": "2026-12-01",
            "occurrences": "2026-12-30T20:45:00+02:00_2026-12-30T22:00:00+02:00"}
    return {**base, **champs}


def activite(**champs):
    return paris.convertir(brute(**champs), LIMITES)


class Conversion(unittest.TestCase):
    def test_heure_affichee_conservee_malgre_le_faux_fuseau(self):
        self.assertEqual(activite()["seances"], [["2026-12-30T20:45", "2026-12-30T22:00"]])

    def test_fin_apres_minuit(self):
        a = activite(occurrences="2026-12-31T22:00:00+02:00_2026-12-31T02:00:00+02:00")
        self.assertEqual(a["fin"], "2027-01-01T02:00")

    def test_sans_seance_on_prend_la_periode(self):
        a = activite(occurrences=None, date_start="2026-12-17T00:00:00+00:00", date_end="2027-03-31T23:59:59+00:00")
        self.assertEqual((a["debut"], a["fin"], a["seances"]), ("2026-12-17T00:00", "2027-03-31T23:59", []))

    def test_sans_date_exclue(self):
        self.assertIsNone(activite(occurrences=None))

    def test_positions_douteuses_ecartees(self):
        for lat, lon in ((48.856578, 2.351828), (0.0, 0.0), (45.76, -72.29)):
            self.assertIsNone(activite(lat_lon={"lat": lat, "lon": lon})["lat"])
        self.assertEqual(activite()["lat"], 48.85)

    def test_information_vide_reste_absente(self):
        self.assertIsNone(activite(price_detail='<p class="text"></p>')["prix_detail"])

    def test_code_postal_fantaisiste_ecarte(self):
        self.assertIsNone(activite(address_zipcode="à venir")["cp"])
        self.assertEqual(activite()["cp"], "75006")

    def test_texte_et_liens(self):
        self.assertEqual(texte("<p>L&rsquo;été</p><p>à Paris</p>"), "L’été\nà Paris")
        self.assertIsNone(lien("javascript:alert(1)"))
        self.assertEqual(lien("https://paris.fr"), "https://paris.fr")


class Nettoyage(unittest.TestCase):
    def test_evenements_et_seances_passes_retires(self):
        finie = activite(occurrences="2026-12-28T14:00:00+02:00_2026-12-28T16:00:00+02:00")
        serie = activite(occurrences="2026-12-27T14:00:00+02:00_2026-12-27T16:00:00+02:00;"
                                     "2026-12-28T17:00:00+02:00_2026-12-28T19:00:00+02:00")
        gardees = importer.sans_passe([finie, serie], MAINTENANT)
        self.assertEqual([a["seances"] for a in gardees], [[["2026-12-28T17:00", "2026-12-28T19:00"]]])

    def test_seance_lointaine_conservee(self):
        loin = activite(occurrences="2027-06-12T17:00:00+02:00_2027-06-12T18:00:00+02:00")
        self.assertEqual(len(importer.sans_passe([loin], MAINTENANT)[0]["seances"]), 1)

    def test_doublons(self):
        a = activite()
        b = activite(id="2", title="CONCERT !", address_street="3, Rue A", updated_at="2026-12-20")
        self.assertEqual([x["id"] for x in importer.sans_doublons([a, b])], ["paris-2"])

    def test_faux_doublons_gardes(self):
        autre_date = activite(id="2", occurrences="2026-12-31T20:45:00+02:00_2026-12-31T22:00:00+02:00")
        autre_lieu = activite(id="3", address_street="9 rue B")
        sans_lieu = [activite(id=i, address_street=None) for i in ("4", "5")]
        self.assertEqual(len(importer.sans_doublons([activite(), autre_date, autre_lieu, *sans_lieu])), 5)


def poi(types="CulturalSite|Museum", periodes="", **champs):
    base = {"Nom_du_POI": "Musée Zadkine", "Categories_de_POI": types, "Latitude": "48.8431", "Longitude": "2.3339",
            "Adresse_postale": "100 bis rue d'Assas", "Code_postal_et_commune": "75006#Paris 6e Arrondissement",
            "Periodes_regroupees": periodes, "Contacts_du_POI": "#https://www.facebook.com/z<>https://zadkine.paris.fr",
            "Description": "Un musée.", "Date_de_mise_a_jour": "2026-10-01", "URI_ID_du_POI": "https://x/13/abc"}
    return {**base, **champs}


def lieu(**champs):
    return dt.convertir(poi(**champs), LIMITES)


class Datatourisme(unittest.TestCase):
    def test_lieu_permanent(self):
        a = lieu()
        self.assertEqual((a["fin"], a["ville"], a["tags"][0], a["lien"]), (None, "Paris", "Musée", "https://zadkine.paris.fr"))
        self.assertEqual(len(importer.sans_passe([a], MAINTENANT)), 1)

    def test_hors_sujet_ecarte(self):
        for types in ("Accommodation|Hotel", "FoodEstablishment|Restaurant", "Store",
                      "FoodEstablishment|SportsAndLeisurePlace|Winery", "Event|BusinessEvent"):
            self.assertIsNone(lieu(types=types, periodes="2027-01-30<->2027-01-30"), types)

    def test_marche_annuel_est_permanent(self):
        self.assertIsNone(lieu(types="Event|SaleEvent|Market", periodes="2026-01-01<->2026-12-31")["fin"])

    def test_dates(self):
        jours = lieu(types="Event", periodes="2027-03-14<->2027-03-14|2027-01-10<->2027-01-10")
        self.assertEqual(jours["seances"], [["2027-01-10T00:00", "2027-01-10T23:59"], ["2027-03-14T00:00", "2027-03-14T23:59"]])
        longue = lieu(types="Event", periodes="2026-10-10<->2027-01-25")
        self.assertEqual((longue["fin"], longue["seances"]), ("2027-01-25T23:59", []))
        self.assertIsNone(lieu(types="Event"))

    def test_position_partagee_par_plusieurs_communes(self):
        brutes = dt.marquer_positions([poi(Code_postal_et_commune=c) for c in ("75008#Paris", "75009#Paris", "92130#Issy")])
        self.assertIsNone(dt.convertir(brutes[0], LIMITES)["lat"])
        brutes = dt.marquer_positions([poi() for _ in range(5)])  # même théâtre, même adresse : normal
        self.assertIsNotNone(dt.convertir(brutes[0], LIMITES)["lat"])


class EntreSources(unittest.TestCase):
    def expo(self, titre="Exposition « Eva Gonzalès. Parcours d'une artiste libre »", **champs):
        return activite(title=titre, occurrences=None, date_start="2026-09-15T00:00", date_end="2027-01-24T23:59",
                        lat_lon={"lat": 48.8431, "lon": 2.3339}, **champs)

    def expo_dt(self, titre="Eva Gonzalès. Parcours d’une artiste libre", periodes="2026-09-15<->2027-01-24", **champs):
        return lieu(types="Event|CulturalEvent", periodes=periodes, Nom_du_POI=titre, **champs)

    def test_meme_expo_fusionnee_et_completee(self):
        [a] = rapprocher([self.expo(), self.expo_dt()])
        self.assertEqual((a["source"], a["aussi"], a["prix"], a["lien"]), ("paris", ["datatourisme"], "payant", "https://zadkine.paris.fr"))

    def test_evenements_distincts_gardes(self):
        for autre in (self.expo_dt(periodes="2027-01-07<->2027-01-07"),  # visite guidée d'un jour
                      self.expo_dt(titre="Eva Gonzalès au cinéma"),
                      self.expo_dt(Latitude="48.40", Longitude="2.70")):  # autre ville
            self.assertEqual(len(rapprocher([self.expo(), autre])), 2)

    def test_lieux(self):
        eglise = lieu(Nom_du_POI="Église Saint-Martin")
        self.assertEqual(len(rapprocher([eglise, lieu(Nom_du_POI="Eglise St Martin".replace("St", "Saint"))])), 1)
        self.assertEqual(len(rapprocher([eglise, lieu(Nom_du_POI="Eglise Saint-Martin", Latitude="48.40")])), 2)
        tombes = [lieu(Nom_du_POI=f"Tombe de {n} au cimetière Nord") for n in ("Pierre Grach", "René Duval")]
        self.assertEqual(len(rapprocher(tombes)), 2)


CARRE = {"nom": "Vincennes", "codesPostaux": ["94300"],
         "contour": {"type": "Polygon", "coordinates": [[[2.4, 48.8], [2.5, 48.8], [2.5, 48.9], [2.4, 48.9], [2.4, 48.8]]]}}


def objets(*etiquettes, lat=48.85, lon=2.45):
    bruts = [{"id": f"node/{i}", "lat": lat, "lon": lon, "tags": t, "maj": "2026-01-01"} for i, t in enumerate(etiquettes)]
    return [a for o in osm.preparer(bruts, osm.Communes([CARRE])) if (a := osm.convertir(o, LIMITES))]


class OpenStreetMap(unittest.TestCase):
    def test_horaires_traduits(self):
        self.assertEqual(osm.horaires("Mo-Fr 09:00-18:30; Sa,Su 10:00-26:00; PH off"),
                         "lun. à ven. 9 h à 18 h 30\nsam., dim. 10 h à 2 h\njours fériés fermé")
        self.assertEqual(osm.horaires("24/7"), "Tous les jours, 24 h/24")
        for incompris in (None, "", "sur rendez-vous", 'Mo "voir site"', "week 1-10 Mo 09:00-10:00"):
            self.assertIsNone(osm.horaires(incompris), incompris)

    def test_conversion(self):
        [a] = objets({"tourism": "museum", "name": "Musée A", "fee": "no", "opening_hours": "Sa 10:00-12:00"})
        self.assertEqual((a["ville"], a["cp"], a["prix"], a["horaires"], a["tags"], a["fin"]),
                         ("Vincennes", "94300", "gratuit", "sam. 10 h à 12 h", ["Musée"], None))

    def test_tri(self):
        self.assertEqual([a["titre"] for a in objets({"amenity": "public_bookcase"})], ["Boîte à livres"])
        for ecarte in ({"tourism": "museum"}, {"leisure": "park", "name": "Parc", "access": "private"},
                       {"tourism": "attraction", "name": "Lion", "attraction": "animal"},
                       {"amenity": "community_centre", "name": "Salle des fêtes"}, {"amenity": "bench", "name": "Banc"}):
            self.assertEqual(objets(ecarte), [], ecarte)
        self.assertEqual(objets({"tourism": "museum", "name": "Hors région"}, lat=47.0), [])

    def test_attraction_dans_un_parc_de_loisirs(self):
        titres = [a["titre"] for a in objets({"tourism": "theme_park", "name": "Le parc"}, {"tourism": "attraction", "name": "Conques"})]
        self.assertEqual(titres, ["Le parc"])

    def test_horaires_ajoutes_a_la_fiche_datatourisme(self):
        [o] = objets({"tourism": "museum", "name": "Musée Zadkine", "opening_hours": "Sa 10:00-12:00"})
        [a] = rapprocher([lieu(), {**o, "lat": 48.8432, "lon": 2.3339}])
        self.assertEqual((a["source"], a["horaires"], a["aussi"], a["lien_source"]), ("datatourisme", "sam. 10 h à 12 h", ["osm"], None))


class Niche(unittest.TestCase):
    ligne = {"numero": 2, "titre": "Atelier vélo", "lien": "https://exemple.fr", "ville": "Vincennes", "latitude": "48,8472", "longitude": "2,4393"}

    def test_ligne_minimale(self):
        a = niche.convertir(self.ligne, LIMITES)
        self.assertEqual((a["fin"], a["lat"], a["prix"], a["horaires"]), (None, 48.8472, None, None))

    def test_dates_et_prix(self):
        a = niche.convertir({**self.ligne, "debut": "31/01/2027", "prix": "5 €"}, LIMITES)
        self.assertEqual((a["seances"], a["prix"], a["prix_detail"]), ([["2027-01-31T00:00", "2027-01-31T23:59"]], "payant", "5 €"))
        self.assertEqual(niche.convertir({**self.ligne, "prix": "Gratuit"}, LIMITES)["prix"], "gratuit")

    def test_lignes_fautives_ignorees(self):
        for faute in ({"titre": ""}, {"lien": "exemple.fr"}, {"ville": ""}, {"debut": "bientôt"},
                      {"debut": "02/02/2027", "fin": "01/02/2027"}, {"latitude": "abc"}, {"latitude": "43.3"}):
            with mock.patch("builtins.print") as avertir:
                self.assertIsNone(niche.convertir({**self.ligne, **faute}, LIMITES), faute)
            self.assertIn("ligne 2", avertir.call_args[0][0])

    def test_fichier_reel_lisible(self):
        import json
        region = json.loads((niche.DOSSIER / "ile-de-france.json").read_text(encoding="utf-8"))
        for ligne in niche.telecharger(region):
            self.assertNotIn(None, ligne)

    def test_fichier_vide_accepte(self):
        with mock.patch.object(niche, "telecharger", return_value=[]), mock.patch("builtins.print"):
            self.assertEqual(importer.importer(niche, REGION, MAINTENANT)[1], [])


class Panne(unittest.TestCase):
    def test_reprise_de_la_version_en_ligne(self):
        publie = {"sources": [{"id": "paris", "maj": "hier"}], "activites": [activite()]}
        for panne in ({"side_effect": OSError("coupure")}, {"return_value": []}):
            with mock.patch.object(paris, "telecharger", **panne), \
                 mock.patch.object(importer, "charger_publie", return_value=publie), mock.patch("builtins.print"):
                infos, activites = importer.importer(paris, REGION, MAINTENANT)
            self.assertEqual((infos["maj"], len(activites)), ("hier", 1))


if __name__ == "__main__":
    unittest.main()

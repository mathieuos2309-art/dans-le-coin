"""Télécharge les sources, nettoie, et écrit site/donnees/<région>.json.

Usage : python donnees/importer.py
Variable facultative URL_PUBLIEE : adresse du fichier déjà en ligne, repris si une source est en panne.
"""
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import datatourisme
import niche
import openstreetmap
import que_faire_a_paris
from commun import cle, lire_json
from doublons import rapprocher

RACINE = Path(__file__).resolve().parent.parent
REGION = "ile-de-france"
SOURCES = [niche, que_faire_a_paris, datatourisme, openstreetmap]  # par priorité : en cas de doublon, la première est gardée
JOURS_DETAILLES = 60  # séances publiées au-delà : seulement la prochaine, pour alléger le fichier


def sans_passe(activites, maintenant):
    """Retire les activités terminées et les séances passées."""
    limite = (datetime.fromisoformat(maintenant) + timedelta(days=JOURS_DETAILLES)).isoformat(timespec="minutes")
    gardees = []
    for a in activites:
        if a["fin"] and a["fin"] < maintenant:  # sans date de fin = lieu permanent
            continue
        a_venir = [s for s in a["seances"] if s[1] >= maintenant]
        proches = [s for s in a_venir if s[0] <= limite]
        gardees.append({**a, "seances": proches or a_venir[:1]})
    return gardees


def sans_doublons(activites):
    """Même titre, même lieu et mêmes dates = même activité. On garde la fiche la plus récente."""
    uniques = {}
    for a in sorted(activites, key=lambda a: a["maj"], reverse=True):
        lieu = cle(a["adresse"]) or cle(a["lieu"])
        dates = (a["debut"], a["fin"], tuple(map(tuple, a["seances"])))
        # Sans lieu connu, impossible d'affirmer que c'est un doublon.
        uniques.setdefault((cle(a["titre"]), lieu, dates) if lieu else a["id"], a)
    return list(uniques.values())


# Champs absents du fichier publié quand ils sont vides, pour l'alléger. Même liste dans site/app.js.
VIDES = {**dict.fromkeys(("description", "lieu", "adresse", "cp", "ville", "lat", "lon", "debut", "fin", "horaires",
                          "prix", "prix_detail", "public", "lien", "lien_source")), "seances": [], "tags": []}


def charger_publie(url):
    if not url:
        return {"sources": [], "activites": []}
    try:
        publie = lire_json(url)
        return {**publie, "activites": [{**VIDES, **a} for a in publie["activites"]]}
    except (OSError, ValueError) as erreur:
        print(f"::warning::Version en ligne illisible : {erreur}")
        return {"sources": [], "activites": []}


def importer(source, region, maintenant, url_publiee=None):
    """Renvoie (infos de la source, activités). En cas de panne, reprend la dernière version en ligne."""
    identifiant = source.INFOS["id"]
    try:
        brutes = source.telecharger(region)
        activites = [a for b in brutes if (a := source.convertir(b, region["limites"]))]
        if not activites and not getattr(source, "PEUT_ETRE_VIDE", False):
            raise ValueError("aucune activité reçue")
        print(f"{identifiant} : {len(brutes)} fiches reçues, {len(activites)} retenues")
        return {**source.INFOS, "maj": maintenant}, activites
    except Exception as erreur:  # une source en panne ne doit pas bloquer les autres
        print(f"::warning::{identifiant} en panne ({type(erreur).__name__}: {erreur}), reprise de la version en ligne")
        publie = charger_publie(url_publiee)
        anciennes = [a for a in publie["activites"] if a["source"] == identifiant]
        infos = next((s for s in publie["sources"] if s["id"] == identifiant), {**source.INFOS, "maj": None})
        return infos, anciennes


def main():
    maintenant = datetime.now(ZoneInfo("Europe/Paris")).strftime("%Y-%m-%dT%H:%M")
    region = json.loads((RACINE / "regions" / f"{REGION}.json").read_text(encoding="utf-8"))
    sources, activites = [], []
    for source in SOURCES:
        infos, trouvees = importer(source, region, maintenant, os.environ.get("URL_PUBLIEE"))
        sources.append(infos)
        activites += trouvees
    a_venir = sans_passe(activites, maintenant)
    uniques = sans_doublons(a_venir)
    rang = {s.INFOS["id"]: i for i, s in enumerate(SOURCES)}
    finales = rapprocher(sorted(uniques, key=lambda a: rang[a["source"]]))
    if not finales:
        sys.exit("Aucune activité : rien n'est publié, le site garde sa version actuelle.")
    print(f"{len(activites) - len(a_venir)} terminées, {len(a_venir) - len(finales)} doublons, {len(finales)} publiées, "
          f"dont {sum(not a['fin'] for a in finales)} lieux permanents, {sum('aussi' in a for a in finales)} fiches communes à deux sources "
          f"et {sum(a['lat'] is None for a in finales)} sans position fiable")
    sortie = RACINE / "site" / "donnees" / f"{REGION}.json"
    sortie.parent.mkdir(exist_ok=True)
    contenu = {"region": region, "maj": maintenant, "sources": sources, "activites": [{k: v for k, v in a.items() if v not in (None, [], "")} for a in finales]}
    sortie.write_text(json.dumps(contenu, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()

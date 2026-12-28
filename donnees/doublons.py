"""Repère une même activité décrite deux fois, et fusionne les fiches."""
import math
from collections import defaultdict
from datetime import date

from commun import cle

MOTS_VIDES = set("a au aux d de des du en et l la le les un une sur paris expo exposition".split())


def mots(titre):
    tous = set(cle(titre).split())
    return tous - MOTS_VIDES or tous


def metres(a, b):
    """Distance, ou None si une position manque. Approximation plane, suffisante à cette échelle."""
    if a["lat"] is None or b["lat"] is None:
        return None
    return math.hypot((a["lat"] - b["lat"]) * 111_200, (a["lon"] - b["lon"]) * 73_200)


def _ecart_jours(a, b):
    return abs((date.fromisoformat(a[:10]) - date.fromisoformat(b[:10])).days)


def _dure(a):
    return a["debut"][:10] != a["fin"][:10]


def meme_lieu(a, b):
    """Deux fiches de lieux permanents dont les titres ont déjà les mêmes mots."""
    distance = metres(a, b)
    return a["cp"] is not None and a["cp"] == b["cp"] if distance is None else distance <= 500


def meme_evenement(a, b):
    """Deux fiches datées venant de sources différentes."""
    ma, mb = mots(a["titre"]), mots(b["titre"])
    if not (ma <= mb or mb <= ma):
        return False
    distance, communs = metres(a, b), len(ma & mb)
    memes_dates = _ecart_jours(a["debut"], b["debut"]) <= 3 and _ecart_jours(a["fin"], b["fin"]) <= 3
    if memes_dates and (communs >= 2 or ma == mb):
        # Un titre long et identique tolère une adresse différente (siège du musée, autre entrée).
        return a["cp"] == b["cp"] if distance is None else distance <= (5000 if communs >= 3 else 1000)
    # Même titre au même endroit : une source peut avoir prolongé les dates de fin avant l'autre.
    return ma == mb and _ecart_jours(a["debut"], b["debut"]) <= 7 and _dure(a) and _dure(b) and distance is not None and distance <= 300


def fusionner(garde, autre):
    """Complète la fiche gardée avec ce que l'autre sait en plus, et cite les deux sources."""
    fiche = {k: autre.get(k) if v is None else v for k, v in garde.items()
             if k not in ("lat", "lon", "debut", "fin", "seances")}
    position = garde if garde["lat"] is not None else autre
    fiche |= {"lat": position["lat"], "lon": position["lon"], "tags": garde["tags"] or autre["tags"]}
    fiche |= {k: garde[k] for k in ("debut", "fin", "seances")}
    if autre["source"] != garde["source"]:
        fiche["aussi"] = sorted({*garde.get("aussi", []), autre["source"]})
    return fiche


def _grouper_lieux(lieux):
    groupes = defaultdict(list)
    for a in lieux:
        candidats = groupes[frozenset(mots(a["titre"]))]
        for i, b in enumerate(candidats):
            if meme_lieu(a, b):
                candidats[i] = fusionner(b, a)
                break
        else:
            candidats.append(a)
    return [a for g in groupes.values() for a in g]


def _grouper_evenements(evenements):
    gardes, par_mot = [], defaultdict(set)  # on ne compare que des titres ayant au moins un mot commun
    for a in evenements:
        for i in sorted(set().union(*(par_mot[m] for m in mots(a["titre"])))):
            b = gardes[i]
            if a["source"] not in (b["source"], *b.get("aussi", [])) and meme_evenement(a, b):
                gardes[i] = fusionner(b, a)
                break
        else:
            for m in mots(a["titre"]):
                par_mot[m].add(len(gardes))
            gardes.append(a)
    return gardes


def rapprocher(activites):
    """L'ordre des activités fixe la priorité : la première fiche rencontrée est gardée."""
    return (_grouper_evenements([a for a in activites if a["fin"]])
            + _grouper_lieux([a for a in activites if not a["fin"]]))

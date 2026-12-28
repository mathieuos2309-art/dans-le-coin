"""Outils partagés par toutes les sources."""
import gzip
import html
import json
import re
import unicodedata
import urllib.request


def lire_octets(url):
    with urllib.request.urlopen(url, timeout=120) as reponse:
        octets = reponse.read()
    # Certains serveurs compressent même sans qu'on le demande.
    return gzip.decompress(octets) if octets[:2] == b"\x1f\x8b" else octets


def lire_json(url):
    return json.loads(lire_octets(url))


def code_postal(valeur):
    v = (valeur or "").strip()
    return v if re.fullmatch(r"\d{5}", v) else None


def texte(valeur):
    """HTML ou texte brut -> texte propre, ou None s'il ne reste rien."""
    t = re.sub(r"(?i)<br\s*/?>|</(p|li|h\d|div)>", "\n", valeur or "")
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
    lignes = (re.sub(r"\s+", " ", ligne).strip() for ligne in t.splitlines())
    return "\n".join(ligne for ligne in lignes if ligne) or None


def lien(valeur):
    """N'accepte que les liens web (pas de javascript:, etc.)."""
    v = (valeur or "").strip()
    return v if re.match(r"https?://\S+$", v, re.I) else None


def cle(valeur):
    """Forme comparable : sans accents, casse ni ponctuation."""
    t = unicodedata.normalize("NFKD", valeur or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def dans_region(lat, lon, limites):
    return limites["sud"] < lat < limites["nord"] and limites["ouest"] < lon < limites["est"]

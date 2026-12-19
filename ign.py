"""IGN Géoplateforme. CRS:84 uses longitude first for both services."""
from functools import lru_cache
from io import BytesIO
from math import cos, radians

import requests
from PIL import Image, ImageFilter

HEADERS = {"User-Agent": "LegoMaps/1.0 (local brick model designer)"}


def bbox(lat, lon, size):
    dy = size / 222640
    dx = dy / cos(radians(lat))
    return f"{lon-dx:.8f},{lat-dy:.8f},{lon+dx:.8f},{lat+dy:.8f}"


def footprints(data):
    def ring(coords):
        return [{"lon": p[0], "lat": p[1]} for p in coords]

    ways = []
    for feature in data["features"]:
        props = feature["properties"]
        geom = feature["geometry"]
        if not geom or props.get("etat_de_l_objet") in ("Détruit", "En projet"):
            continue
        homes = props.get("nombre_de_logements") or 0
        residential = props.get("usage_1") == "Résidentiel"
        height = props.get("hauteur") or 0
        levels = props.get("nombre_d_etages") or 0
        material = str(props.get("materiaux_de_la_toiture") or "")[:1]
        kind = "yes"
        if residential:
            kind = "apartments" if homes > 2 or levels > 3 else "house"
        elif 0 < height <= 3.2 and not homes:
            kind = "shed"
        tags = {"building": kind, "ign": "yes"}
        if height > 0:
            tags["eaves"] = str(height)
        if levels > 0:
            tags["building:levels"] = str(levels)
        if material in ("1","2","3","4"):
            tags["roof:colour"] = {"1":"red","2":"black","3":"grey","4":"grey"}[material]
            tags["roof:shape"] = "gabled" if material in ("1","2") else "flat"
        polygons = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        for poly in polygons:
            if poly and len(poly[0]) >= 4:
                ways.append(dict(tags=tags, geometry=ring(poly[0]), holes=[ring(h) for h in poly[1:]]))
    return ways


@lru_cache(maxsize=10)
def buildings(lat, lon, size):
    response = requests.get("https://data.geopf.fr/wfs/ows", headers=HEADERS, timeout=(4,12),
        params=dict(service="WFS", version="2.0.0", request="GetFeature",
                    typeNames="BDTOPO_V3:batiment", srsName="CRS:84",
                    bbox=bbox(lat,lon,size)+",CRS:84", outputFormat="application/json", count=3000))
    response.raise_for_status()
    data = response.json()
    if len(data["features"]) >= 3000 or str(data.get("numberMatched","")).isdigit() and int(data["numberMatched"]) > len(data["features"]):
        raise ValueError("Réponse IGN tronquée")
    return footprints(data)


@lru_cache(maxsize=8)
def photo(lat, lon, size):
    response = requests.get("https://data.geopf.fr/wms-r/wms", headers=HEADERS, timeout=(4,12),
        params=dict(SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap",
                    LAYERS="ORTHOIMAGERY.ORTHOPHOTOS", STYLES="", CRS="CRS:84",
                    BBOX=bbox(lat,lon,size), WIDTH=512, HEIGHT=512, FORMAT="image/jpeg"))
    response.raise_for_status()
    image = Image.open(BytesIO(response.content))
    if image.size != (512,512):
        raise ValueError("Format IGN inattendu")
    return image.convert("RGB")


def classify(image, owners, models, n):
    pixels = image.resize((n,n), Image.Resampling.BOX)
    grass = Image.new("L",(n,n))
    samples = {}
    for (x,y), owner in owners.items():
        r,g,b = pixels.getpixel((x,y))
        if g > r*1.04 and g > b*1.02 and g > 35:
            grass.putpixel((x,y),255)
        elif owner and max(r,g,b)>55:
            samples.setdefault(owner,[]).append(r-b)
    for owner, values in samples.items():
        model = models[owner]
        if len(values)>=5 and "roof:colour" not in model.tags:
            median = sorted(values)[len(values)//2]
            model.roof = "Rouge foncé" if median>20 else "Gris foncé" if median<0 else "Gris clair"
    return grass.filter(ImageFilter.MedianFilter(3))

@lru_cache(maxsize=12)
def lidar(lat, lon, size, n):
    """Fetch above-ground heights in metres on the same grid as the studs."""
    response = requests.get("https://data.geopf.fr/wms-r", headers=HEADERS, timeout=(4,15),
        params=dict(SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap",
                    LAYERS="IGNF_LIDAR-HD_MNH_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93",
                    FORMAT="image/geotiff", STYLES="", CRS="CRS:84",
                    BBOX=bbox(lat,lon,size), WIDTH=n, HEIGHT=n))
    response.raise_for_status()
    image = Image.open(BytesIO(response.content))
    if image.size != (n,n) or image.mode != "F" or image.format != "TIFF":
        raise ValueError("Grille de hauteurs IGN invalide")
    image.load()
    return image

import math
import ign
import alignment
from lidar import roof_courses
from concurrent.futures import ThreadPoolExecutor
from buildings import Building
import json
from pathlib import Path
import os
import re

import webbrowser
from collections import Counter
from functools import lru_cache

import requests
from flask import Flask, render_template, request
from PIL import Image, ImageDraw

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4096
N = 32
COLORS = {
    "Marron": "#77432d",
    "Beige": "#e6ce9e", "Vert": "#65a546", "Bleu": "#249bd1",
    "Gris foncé": "#465264", "Gris clair": "#a3adba", "Blanc": "#fff7e5",
    "Rouge foncé": "#a44533", "Bleu foncé": "#294769"
}
PARTS = [(2, 4, 3001), (2, 3, 3002), (2, 2, 3003),
         (1, 4, 3010), (1, 3, 3622), (1, 2, 3004), (1, 1, 3005)]


def center(value):
    pair = r"(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)"
    match = re.fullmatch(pair, value.strip()) or re.search("@"+pair, value)
    if not match:
        raise ValueError("Collez les coordonnées du clic droit ou une URL Google Maps contenant @latitude,longitude.")
    lat, lon = map(float, match.groups())
    if not (-85 <= lat <= 85 and -179.9 <= lon <= 179.9):
        raise ValueError("Centre hors limites.")
    return lat, lon


def rings(paths):
    """Join OSM member ways in either direction, ignoring incomplete rings."""
    paths = [list(path) for path in paths if len(path) >= 2]
    while paths:
        ring = paths.pop()
        while ring[0] != ring[-1]:
            for i, path in enumerate(paths):
                if ring[-1] in (path[0], path[-1]):
                    if ring[-1] == path[-1]:
                        path.reverse()
                    ring.extend(path[1:])
                    paths.pop(i)
                    break
            else:
                break
        if ring[0] == ring[-1]:
            yield ring


def features(elements):
    nodes = {e["id"]: e for e in elements if e["type"] == "node"}
    paths = {e["id"]: e["nodes"] for e in elements if e["type"] == "way"}
    result = []
    def geometry(ids):
        return [nodes[i] for i in ids]

    for e in elements:
        t = e.get("tags", {})
        if not ("building:part" in t or "building" in t or "highway" in t
                or t.get("natural") in ("water", "wood", "grassland")
                or t.get("landuse") in ("forest", "grass", "meadow", "recreation_ground")
                or t.get("leisure") in ("park", "garden")
                or t.get("waterway") in ("river", "canal", "stream")):
            continue
        if e["type"] == "way":
            result.append(dict(tags=t, geometry=geometry(e["nodes"])))
        elif t.get("type") == "multipolygon":
            def contours(role):
                return [geometry(r) for r in rings(paths.get(m["ref"], [])
                        for m in e["members"] if m["role"] == role)]
            for outer in contours("outer"):
                result.append(dict(tags=t, geometry=outer, holes=contours("inner")))
    return result


@lru_cache(maxsize=12)
def fetch(lat, lon, size):
    radius = max(size, 100) * .5 / 111320
    dx = radius / math.cos(math.radians(lat))
    headers = {"User-Agent": "LegoMaps/1.0 (local brick model designer)"}
    if size <= 400:
        bbox = f"{lon-dx:.6f},{lat-radius:.6f},{lon+dx:.6f},{lat+radius:.6f}"
        try:
            response = requests.get("https://api.openstreetmap.org/api/0.6/map.json",
                                    params={"bbox": bbox}, headers=headers, timeout=(6, 20))
            response.raise_for_status()
            elements = response.json()["elements"]
            # The bounding box may contain only one bank of a river.
            paths = {e["id"] for e in elements if e["type"] == "way"}
            missing = [e["id"] for e in elements if e["type"] == "relation"
                       and e.get("tags", {}).get("natural") == "water"
                       and len(e["members"]) <= 80
                       and any(m["ref"] not in paths for m in e["members"])]
            for ident in missing[:2]:
                try:
                    full = requests.get(f"https://api.openstreetmap.org/api/0.6/relation/{ident}/full.json",
                                        headers=headers, timeout=(5, 10))
                    full.raise_for_status()
                    elements.extend(e for e in full.json()["elements"]
                                    if e["type"] == "node" or
                                    (e["type"] == "way" and e["id"] not in paths))
                except (requests.RequestException, KeyError):
                    continue
            return features(elements)
        except (requests.RequestException, KeyError):
            pass
    box = f"({lat-radius},{lon-dx},{lat+radius},{lon+dx})"
    query = "[out:json][timeout:25];(" + "".join(
        f"way[{tag}]{box};" for tag in (
            "building", '"building:part"', "highway", 'natural~"^(water|wood|grassland)$"',
            'landuse~"^(forest|grass|meadow|recreation_ground)$"',
            'leisure~"^(park|garden)$"', 'waterway~"^(river|canal|stream)$"'
        )) + ");out geom;"
    response = requests.post("https://overpass-api.de/api/interpreter",
                             headers=headers, data={"data": query}, timeout=(6, 35))
    response.raise_for_status()
    data = response.json()
    if data.get("remark"):
        raise ValueError("Réponse cartographique incomplète. Réessayez avec une zone plus petite.")
    return data["elements"]


def map_plan(lat, lon, size, n, source, use_lidar=True, align=True, walk=False):
    use_ign = source == "ign" or (source == "auto" and 41 <= lat <= 51.2 and -5.3 <= lon <= 9.7)
    pixels = math.ceil(n*math.sqrt(2)) if align else n
    extent = size*pixels/n
    sources = []
    photo = heights = None
    ways = []
    errors = (requests.RequestException, OSError, ValueError, KeyError)
    if use_ign:
        with ThreadPoolExecutor(max_workers=4) as pool:
            measure = use_lidar and 41 <= lat <= 51.2 and -5.3 <= lon <= 9.7
            if measure:
                elevation = pool.submit(ign.lidar,lat,lon,extent,pixels)
            osm = pool.submit(fetch, lat, lon, extent)
            structures = pool.submit(ign.buildings, lat, lon, extent)
            aerial = pool.submit(ign.photo, lat, lon, extent)
            try:
                ways = osm.result()
                sources.append("OpenStreetMap")
            except errors:
                sources.append("OpenStreetMap indisponible")
            try:
                buildings = structures.result()
            except errors:
                buildings = []
            if buildings:
                ways = [w for w in ways if not {"building","building:part"} & w.get("tags",{}).keys()] + buildings
                sources.append("© IGN BD TOPO")
            else:
                sources.append("BD TOPO indisponible pour cette zone")
            try:
                photo = aerial.result()
                sources.append("© IGN ORTHO")
            except errors:
                sources.append("Photo IGN indisponible")
            if measure:
                try:
                    heights = elevation.result()
                except errors:
                    sources.append("LiDAR indisponible · hauteurs estimées")
            elif use_lidar:
                sources.append("LiDAR hors zone métropolitaine")
        if not ways and photo is None:
            raise ValueError("Aucune source disponible. Réessayez dans quelques instants.")
    else:
        ways = fetch(lat,lon,size)
        sources.append("OpenStreetMap")
    angle = alignment.direction(ways,lat,lon,size) if align else 0.0
    photo = alignment.rotate_raster(photo,angle,pixels/n,512)
    heights = alignment.rotate_raster(heights,angle,pixels/n,n)
    grid = terrain(ways,lat,lon,size,n,photo,heights,sources,angle,align,walk)
    if walk:
        # Keep each column as palette indices, without calculating a parts list.
        codes = {color: str(i) for i,color in enumerate(COLORS)}
        return {"palette": list(COLORS), "cells": ["".join(codes[v] for v in cell) for row in grid for cell in row],
                "sources": " · ".join(sources)}
    plan = assemble(grid)
    plan["rotation"] = round(math.degrees(angle),2)
    plan["sources"] = " · ".join(sources)
    return plan


def terrain(ways, lat, lon, size, n=N, photo=None, heights=None, sources=None, angle=0, align=False, walk=False):
    scale = n * 6
    layers = [Image.new("L", (scale, scale)) for _ in range(3)]
    ids = Image.new("I", (scale,scale))
    buildings = [None]
    pens = [ImageDraw.Draw(im) for im in layers]

    c,s = math.cos(angle)*scale/size,math.sin(angle)*scale/size

    def project(points):
        coords = (alignment.local(p,lat,lon) for p in points)
        return [(round(scale/2+c*x+s*y),round(scale/2-s*x+c*y)) for x,y in coords]

    for way in sorted(ways, key=lambda w: "building:part" in w.get("tags", {})):
        t = way.get("tags", {})
        points = project(way["geometry"])
        if len(points) < 2 or t.get("tunnel") == "yes" or t.get("location") == "underground":
            continue
        if t.get("building:part") not in (None,"no") or t.get("building") not in (None,"no"):
            if points[0] != points[-1] or len(points)<4 or t.get("building:part") == "roof":
                continue
            if align:
                points = alignment.straighten(points)
            buildings.append(Building(t,points,size/n))
            mask = Image.new("1", (scale,scale))
            pen = ImageDraw.Draw(mask)
            pen.polygon(points, fill=1)
            for hole in way.get("holes", []):
                pen.polygon(project(hole), fill=0)
            ids.paste(len(buildings)-1, (0,0,scale,scale), mask)
        elif "highway" in t:
            kind = t["highway"]
            if kind not in ("path","footway","cycleway","steps","construction","platform","pedestrian","corridor","elevator","proposed"):
                width = 4 if kind == "service" else 11 if kind in ("primary","secondary","trunk","motorway") else 7
                pens[2].line(points, fill=1, width=max(8, round(width*scale/size)), joint="curve")
        elif t.get("natural") == "water":
            pens[1].polygon(points, fill=1)
            for hole in way.get("holes", []):
                pens[1].polygon(project(hole), fill=0)
        elif "waterway" in t:
            pens[1].line(points, fill=1, width=max(8, round(12*scale/size)))
        elif points[0] == points[-1]:
            pens[0].polygon(points, fill=1)

    # Keep separate footprints so windows stay on the exterior walls.
    owners = {(x,y): ids.getpixel((6*x+3,6*y+3)) for y in range(n) for x in range(n)}
    # Drop tiny slivers cut by the frame, keeping complete small outbuildings.
    counts = Counter(owners.values())
    fragments = set()
    for owner,count in counts.items():
        if not owner:
            continue
        model = buildings[owner]
        clipped = any(x < 0 or y < 0 or x > scale or y > scale for x,y in model.points)
        if not walk and clipped and count*(size/n)**2 < .22*model.area():
            fragments.add(owner)
    if fragments:
        owners = {xy: 0 if owner in fragments else owner for xy,owner in owners.items()}
    grass = ign.classify(photo,owners,buildings,n) if photo is not None else None
    measured = {}
    if heights is not None:
        measured, used, total = roof_courses(heights,owners,buildings)
        if sources is not None:
            sources.append(f"© IGN LiDAR HD · {used}/{total} bâtiments mesurés" if used
                           else "LiDAR sans mesure exploitable · hauteurs estimées")
    boundary = {}
    for (x,y), owner in owners.items():
        if owner and any(owners.get((x+dx,y+dy)) != owner
                         for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))):
            boundary.setdefault(owner, set()).add((x,y))
    for owner, outline in boundary.items():
        if len(outline) >= 10:
            cx = sum(x for x,y in outline)/len(outline)
            buildings[owner].door = max(outline, key=lambda xy: xy[1]-abs(xy[0]-cx))

    grid = []
    for y in range(n):
        row = []
        for x in range(n):
            green, water, road = [im.getpixel((6*x+3, 6*y+3)) for im in layers]
            if grass and grass.getpixel((x,y)):
                green = True
            owner = owners[x,y]
            base = "Gris foncé" if road and not owner else "Bleu" if water else "Vert" if green else "Beige"
            cell = [base]
            if owner:
                cell += buildings[owner].column(x,y,(x,y) in boundary[owner],measured.get((x,y)))
            row.append(cell)
        grid.append(row)
    if not walk and all(cell == ["Beige"] for row in grid for cell in row):
        raise ValueError("Aucun détail visible à cette échelle. Changez de centre ou de largeur.")
    return grid


def assemble(grid):
    inventory = Counter()
    steps = []
    for z in range(max(len(c) for row in grid for c in row)):
        free = {(x, y): cell[z] for y, row in enumerate(grid)
                for x, cell in enumerate(row) if len(cell) > z}
        layer = []
        for x, y in list(free):
            if (x, y) not in free:
                continue
            color = free[x, y]
            for a, b, part in PARTS:
                options = [(a, b), (b, a)]
                for w, h in options if z % 2 else reversed(options):
                    cells = [(x+i, y+j) for i in range(w) for j in range(h)]
                    if all(free.get(c) == color for c in cells):
                        for c in cells:
                            del free[c]
                        layer.append(dict(x=x, y=y, w=w, h=h, color=color, part=part))
                        inventory[color, a, b, part] += 1
                        break
                else:
                    continue
                break
        steps.append(layer)
    return dict(studs=len(grid), steps=steps, inventory=[[*k, v] for k, v in sorted(inventory.items())])


def demo():
    # Paris, Hôtel de Ville, 400 m. © Contributeurs OpenStreetMap (ODbL).
    rows = json.loads(Path(__file__).with_name("paris.json").read_text())
    palette = ("Beige", "Vert", "Bleu", "Gris foncé", "Gris clair", "Blanc",
               "Rouge foncé", "Bleu foncé")
    return [[[palette[int(v)] for v in cell] for cell in row] for row in rows]

@app.get("/")
def index():
    return render_template("index.html", colors=COLORS, key=os.getenv("GOOGLE_MAPS_API_KEY"), script_version=max(path.stat().st_mtime_ns for path in Path(app.static_folder).glob("*.js")))


@lru_cache(maxsize=24)
def walk_tile(lat, lon, source, lidar):
    return map_plan(lat, lon, 192, 192, source, lidar, align=False, walk=True)


@app.post("/walk")
def walk():
    try:
        lat,lon = center(request.form.get("center",""))
        source = request.form.get("source","auto")
        if source not in ("auto","osm","ign"):
            raise ValueError("Source invalide")
        return walk_tile(round(lat,7),round(lon,7),source,request.form.get("relief")!="estimated")
    except (ValueError, KeyError, requests.RequestException):
        return {"error": "Zone indisponible"}, 502


@app.post("/plan")
def plan():
    try:
        n = int(request.form.get("studs", "32"))
        if n not in (32, 64, 96, 128):
            raise ValueError("Format invalide.")
        if request.form.get("demo") == "versailles":
            filename = "versailles.json" if request.form.get("relief") == "estimated" else "versailles_lidar.json"
            if request.form.get("alignment") != "north":
                filename = filename.replace("versailles","aligned")
            sample = json.loads(Path(__file__).with_name(filename).read_text())
            grid = [[[sample["palette"][int(v)] for v in cell] for cell in row] for row in sample["rows"]]
            return dict(assemble(grid), sources=sample["sources"], rotation=sample.get("rotation",0))
        if request.form.get("demo") == "house":
            def outline(points, **tags):
                return dict(tags=tags, geometry=[dict(lat=y/111320, lon=x/111320)
                                                  for x,y in points])
            ways = [
                outline([(-20,-20),(20,-20),(20,20),(-20,20),(-20,-20)], leisure="garden"),
                outline([(-20,-14),(20,-14)], highway="residential"),
                outline([(9,-14),(9,-3)], highway="service"),
                outline([(-9,-5),(6,-5),(6,6),(-9,6),(-9,-5)], building="house"),
                outline([(6,-4),(12,-4),(12,4),(6,4),(6,-4)], building="garage",
                        **{"roof:shape":"hipped","roof:colour":"red","height":"4.5"})]
            return assemble(terrain(ways,0,0,40,n))
        if request.form.get("demo"):
            return assemble(demo())
        lat, lon = center(request.form.get("center", ""))
        size = int(request.form.get("size", "0"))
        if size not in (40, 80, 120, 200, 400, 800, 1200):
            raise ValueError("Largeur invalide.")
        return map_plan(lat, lon, size, n, request.form.get("source","auto"),
                        request.form.get("relief") != "estimated",
                        request.form.get("alignment") != "north")
    except (requests.RequestException, KeyError):
        return {"error": "Service OpenStreetMap indisponible. Réessayez plus tard ou ouvrez la démo."}, 502
    except ValueError as exc:
        return {"error": str(exc)}, 400


if __name__ == "__main__":
    from werkzeug.serving import make_server

    # Let the OS reserve a free port before opening the browser.
    with make_server("127.0.0.1", 0, app, threaded=True) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"LegoMaps ouvert sur {url}  (Ctrl+C pour quitter)", flush=True)
        webbrowser.open(url)
        server.serve_forever()




"""Build the one-kilometre north-up terrain from OSM and the N33E126 Skadi tile."""
import argparse
import gzip
import json
import math
import random
import statistics
import struct
from pathlib import Path

import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
DATUM = 1660  # Keeps the mesh in local metres. The cut edge sits below the lowest sample.


def build(tile):
    plot = json.loads((HERE / 'plot.json').read_text())
    kx = 111320 * math.cos(math.radians(plot['lat']))
    ky = 110574
    half = plot['size'] / 2
    bounds = box(-half, -half, half, half)

    def xy(node):
        return ((node['lon'] - plot['lon']) * kx, (node['lat'] - plot['lat']) * ky)

    def dem(x, y):
        u = (plot['lon'] + x / kx - 126) * 3600
        v = (34 - plot['lat'] - y / ky) * 3600
        i, j = int(u), int(v)
        def row(j):
            a, b = struct.unpack_from('>hh', tile, 2 * (3601 * j + i))
            return a + (b - a) * (u - i)
        return row(j) + (row(j + 1) - row(j)) * (v - j) - DATUM

    elements = json.loads((HERE / 'osm.json').read_text())['elements']
    ways = [e for e in elements if e['type'] == 'way' and len(e.get('geometry', [])) > 1]
    lake_way = next(w for w in ways if w['tags'].get('name') == '백록담' and w['tags'].get('water') == 'lake')
    lake = Polygon([xy(p) for p in lake_way['geometry']])
    bare = unary_union([Polygon([xy(p) for p in w['geometry']]).buffer(0)
                        for w in ways if w['tags'].get('natural') == 'bare_rock'])
    station = next(e for e in elements if e.get('tags', {}).get('name') == '백록담정상석')
    stone = xy(station)
    shore = lake.boundary
    water = statistics.median(dem(x, y) for x, y in lake.exterior.coords)

    def height(x, y):
        p = Point(x, y)
        if lake.covers(p):
            return water
        distance = shore.distance(p)
        weight = min(1, distance / 22)
        return water + (dem(x, y) - water) * weight

    # Radiating profiles locate the summit crest on the elevation surface.
    rim = []
    for bearing in range(0, 360, 3):
        theta = math.radians(bearing)
        dx, dy = math.cos(theta), math.sin(theta)
        estimate = 1 / math.hypot(dx / 300, dy / 200)
        radius = max(range(int(estimate * .57), int(estimate * 1.38), 3),
                     key=lambda r: dem(r * dx, r * dy) - .035 * abs(r - estimate))
        rim.append((radius * dx, radius * dy))
    crater = Polygon(rim)
    points, faces, indices = [], [], {}

    def vertex(x, y):
        key = round(x, 2), round(y, 2)
        if key not in indices:
            z = height(x, y)
            dx = (dem(x + 10, y) - dem(x - 10, y)) / 20
            dy = (dem(x, y + 10) - dem(x, y - 10)) / 20
            light = (.67 * dx - .47 * dy + .67) / math.sqrt(1 + dx*dx + dy*dy)
            p = Point(x, y)
            rock_edge = bare.boundary.distance(p) * (1 if bare.covers(p) else -1)
            rim_edge = crater.boundary.distance(p) * (1 if crater.covers(p) else -1)
            slope = math.hypot(dx, dy)
            exposure = max((rock_edge + 15)/32, (slope - .49)/.52)
            shade = (light - .65) * 55
            for reach in (25, 55, 100):
                blocker = dem(x-reach*.82,y+reach*.57) - z - reach*.36
                shade -= min(5, max(0, blocker)*.35)
            indices[key] = len(points)
            points.append([*key, round(z, 2), round(max(-42,min(18,shade))),
                           round(100*max(0,min(1,exposure))), round(max(-80,min(100,rim_edge)))])
        return indices[key]

    def triangle(coords, wet=False):
        x = sum(p[0] for p in coords) / 3
        y = sum(p[1] for p in coords) / 3
        p = Point(x, y)
        slope = math.hypot(dem(x+8,y)-dem(x-8,y), dem(x,y+8)-dem(x,y-8)) / 16
        if wet:
            kind = 'water'
        elif bare.covers(p) or slope > .91:
            kind = 'rock'
        elif crater.covers(p):
            kind = 'meadow' if dem(x,y) < water + 32 else 'rim'
        else:
            kind = 'scrub'
        faces.append([kind, *(vertex(*v) for v in coords)])

    # Split shoreline cells at the surveyed outline so the water meets the ground exactly.
    rng = random.Random(3601)
    side = 72
    rows = []
    for j in range(side + 1):
        row = []
        for i in range(side + 1):
            x, y = -half + 2*half*i/side, -half + 2*half*j/side
            row.append((x if i in (0,side) else x+rng.uniform(-4,4),
                        y if j in (0,side) else y+rng.uniform(-4,4)))
        rows.append(row)
    for south, north in zip(rows, rows[1:]):
        for i in range(side):
            for tri in [(south[i], south[i+1], north[i]), (north[i], south[i+1], north[i+1])]:
                poly = Polygon(tri)
                if not poly.intersects(shore):
                    triangle(tri, lake.covers(poly.representative_point()))
                    continue
                for wet, shape in [(True,poly.intersection(lake)), (False,poly.difference(lake))]:
                    for piece in shapely.constrained_delaunay_triangles(shape).geoms:
                        if piece.area > .001:
                            triangle(list(piece.exterior.coords)[:3], wet)
    trails = []
    for way in ways:
        tags = way['tags']
        if tags.get('highway') not in ('path', 'steps') or tags.get('access') in ('no', 'private'):
            continue
        line = LineString([xy(p) for p in way['geometry']]).intersection(bounds)
        for part in shapely.get_parts(line):
            if part.geom_type == 'LineString' and part.length > 1:
                samples = shapely.segmentize(part, 3.5).coords
                trails.append([tags['highway'], [[round(x,2),round(y,2)] for x,y in samples]])
    boundary = rows[0] + [r[-1] for r in rows[1:]] + rows[-1][-2::-1] + [r[0] for r in rows[-2:0:-1]]
    # Beyond the cut edge, just the standing viewpoint needs Jeju's distant slopes.
    horizon = []
    for angle in range(0, 360, 4):
        dx, dy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        edge = min((math.copysign(half, d)-s)/d for d,s in zip((dx,dy),stone) if abs(d)>1e-6)
        ray = []
        for extra in (0, 100, 300, 600, 1100, 1900, 3200, 5500, 9000, 15000, 25000, 36000):
            x, y = stone[0]+(edge+extra)*dx, stone[1]+(edge+extra)*dy
            ray.append([round(x), round(y), round(max(-DATUM, dem(x,y))-2)])
        horizon.append(ray)
    result = dict(points=points, faces=faces, edge=[vertex(*p) for p in boundary],
                  trails=trails, stone=[round(v,2) for v in stone], water=round(water,2),
                  rim=[[round(x,1),round(y,1)] for x,y in rim],
                  shore=[[round(x,2),round(y,2)] for x,y in lake.exterior.coords], horizon=horizon)
    (HERE / 'terrain.json').write_text(json.dumps(result,separators=(',', ':'))+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('skadi', type=Path)
    with gzip.open(parser.parse_args().skadi, 'rb') as stream:
        build(stream.read())

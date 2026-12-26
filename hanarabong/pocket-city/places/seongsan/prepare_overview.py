"""Build the wide, north-up Seongsan relief from the site's OSM extract and Skadi N33E126.

Pass the same gzipped elevation tile as pocket-city/prepare_relief.py. The summit
detail and the wide view share metre coordinates and an elevation datum.
"""
import argparse
import gzip
import json
import math
import random
import struct
from pathlib import Path

import shapely
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import nearest_points, split, unary_union

WORK = Path(__file__).resolve().parent
PLATE = box(-378, -665, 702, 415)
DATUM = 83


def parts(shape, kind):
    if shape.is_empty:
        return
    if shape.geom_type == kind:
        yield shape
    elif hasattr(shape, 'geoms'):
        for part in shape.geoms:
            yield from parts(part, kind)


def build(tile):
    meta = json.loads((WORK / 'scene.json').read_text())['meta']
    kx = 111320 * math.cos(math.radians(meta['lat']))
    ky = 110574

    def dem(x, y):
        u = (meta['lon'] + x/kx - 126)*3600
        v = (34 - meta['lat'] - y/ky)*3600
        i, j = int(u), int(v)
        def row(j):
            a, b = struct.unpack_from('>hh', tile, 2*(j*3601 + i))
            return a + (b-a)*(u-i)
        return row(j)*(1-v+j) + row(j+1)*(v-j)

    ways = []
    for e in json.loads((WORK / 'osm.json').read_text())['elements']:
        if e['type'] == 'way' and len(e.get('geometry', [])) > 1:
            coords = [((p['lon']-meta['lon'])*kx, (p['lat']-meta['lat'])*ky)
                      for p in e['geometry']]
            ways.append((e['tags'], LineString(coords)))
    coast = next(line for tags, line in ways if tags.get('natural') == 'coastline')
    land = next(p for p in split(PLATE.buffer(140).envelope, coast).geoms
                if p.covers(Point(0, 0)))
    bare = unary_union([Polygon(line) for tags, line in ways
                        if tags.get('natural') == 'bare_rock' and line.is_ring])
    # Bare-rock polygons include the wave-cut platforms at the foot of the cliffs.
    upland = land.difference(bare).buffer(-16, quad_segs=2).simplify(2)
    edge = upland.boundary
    rim = LineString([
        (-15,-4), (12,48), (58,106), (109,139), (158,150), (206,144),
        (272,165), (325,139), (404,84), (462,23), (458,-65), (449,-149),
        (466,-209), (503,-242), (447,-311), (409,-353), (344,-392),
        (273,-410), (204,-423), (146,-407), (79,-369), (30,-316), (-13,-247),
        (-48,-179), (-52,-112), (-39,-61), (-15,-4)])
    # The aerial rim outline bounds the search. Follow the actual local elevation
    # maxima inside it, particularly along the eastern cliff above the rock apron.
    outline = rim
    radial = []
    cx, cy = 211, -125
    for bearing in range(0,360,3):
        angle = math.radians(bearing)
        vx, vy = math.cos(angle), math.sin(angle)
        ray = LineString([(cx,cy),(cx+600*vx,cy+600*vy)])
        limit = ray.project(ray.intersection(outline))
        candidates = [(dem(cx+r*vx,cy+r*vy) + .018*r, r)
                      for r in range(int(limit*.67),int(limit+13),4)
                      if upland.covers(Point(cx+r*vx,cy+r*vy))]
        radial.append(max(candidates)[1] if candidates else limit*.80)
    coords = []
    for i,r in enumerate(radial):
        radius = .42*r + .22*(radial[i-1]+radial[(i+1)%120]) + .07*(radial[i-2]+radial[(i+2)%120])
        a = math.radians(i*3)
        coords.append((cx+radius*math.cos(a),cy+radius*math.sin(a)))
    rim = LineString(coords+[coords[0]])
    bowl = Polygon(rim)
    def summit(x, y):
        d = rim.distance(Point(x,y))
        west = min(1, max(0, (160-x)/160))
        broken = .67 + .17*math.sin(y*.070+x*.021) + .16*math.cos(y*.12-x*.08)
        return (6+west*13)*math.exp(-(d/19)**2) + (3+west*12)*broken*math.exp(-(d/7)**2)

    def inland(x, y):
        p = Point(x, y)
        z = dem(x, y)
        d = edge.distance(p)
        if d < 42:
            q = edge.interpolate(edge.project(p)) if edge.geom_type == 'LineString' else nearest_points(edge, p)[0]
            # Look inland to undo the 30 m elevation grid's smoothing across the sea cliff.
            nx, ny = x-q.x, y-q.y
            length = math.hypot(nx, ny)
            if length < .12:
                nx = (1 if upland.contains(Point(x+1,y)) else 0) - (1 if upland.contains(Point(x-1,y)) else 0)
                ny = (1 if upland.contains(Point(x,y+1)) else 0) - (1 if upland.contains(Point(x,y-1)) else 0)
                length = math.hypot(nx, ny)
            if length:
                step = 30*(1-d/42)
                z = max(z, dem(x+nx/length*step, y+ny/length*step))
        return max(2, z) + summit(x,y)

    rng = random.Random(4607)
    def shelf(x, y):
        d = coast.distance(Point(x,y))
        return .8 + min(1,d/15)*(4+3*math.sin(x*.103+y*.052)) + min(15,d*.18)

    pts, ids, faces = [], {}, []
    def vertex(x, y, z, kind):
        # Evening-out the DEM terraces and adding directional shadows at survey
        # vertices preserves a continuous grassy bowl as the reader turns the camera.
        if kind == 'top':
            dx = (dem(x+11,y)-dem(x-11,y) + summit(x+11,y)-summit(x-11,y))/22
            dy = (dem(x,y+11)-dem(x,y-11) + summit(x,y+11)-summit(x,y-11))/22
            length = math.sqrt(1+dx*dx+dy*dy)
            sun = (.67*dx + .39*dy + .63) / length
            shade = (sun-.63)*43
            for distance in (16,35,65,100):
                ax,ay=x-distance*.86,y-distance*.5
                blocker=dem(ax,ay)+summit(ax,ay)-z-distance*.32
                shade -= min(4,max(0,blocker)*.65)
            shade += 2.8*math.sin(x*.032+y*.044)+2*math.cos(y*.036-x*.025)
        else:
            shade = 6*math.cos(x*.10+y*.07)+min(11,z*.5)
        key = (round(x,1),round(y,1),round(z-DATUM,1),round(max(-35,min(23,shade))))
        if key not in ids:
            ids[key] = len(pts)
            pts.append(key)
        return ids[key]

    # The slightly irregular survey grid avoids visible diagonal rows on the grassy bowl.
    survey = [(x+rng.uniform(-5,5), y+rng.uniform(-5,5))
              for x in range(-410,747,18) for y in range(-696,452,18)]
    for distance in range(0, int(rim.length), 7):
        a,b = rim.interpolate(distance),rim.interpolate(distance+1)
        for offset in (-15,-5,0,6,15):
            survey.append((a.x+(b.y-a.y)*offset, a.y-(b.x-a.x)*offset))
    cells = shapely.delaunay_triangles(MultiPoint(survey)).geoms
    upper = PLATE.intersection(upland)
    shelf_zone = PLATE.intersection(land.difference(upland))
    zones = [('top', upper, inland), ('rock', shelf_zone, shelf)]
    for cell in cells:
        for kind, zone, height in zones:
            if not cell.intersects(zone):
                continue
            for fragment in parts(cell.intersection(zone), 'Polygon'):
                for tri in parts(shapely.constrained_delaunay_triangles(fragment), 'Polygon'):
                    x, y = tri.centroid.coords[0]
                    if kind == 'rock':
                        cover = 'rock'
                    elif rim.distance(Point(x,y)) < 6:
                        cover = 'rim'
                    elif bowl.covers(Point(x,y)):
                        cover = 'bowl'
                    else:
                        cover = 'slope'
                    faces.append([cover, *[vertex(a,b,height(a,b),kind) for a,b in list(tri.exterior.coords)[:3]]])

    def sample(line, step):
        n = max(1, math.ceil(line.length/step))
        return [line.interpolate(i/n, normalized=True).coords[0] for i in range(n+1)]

    walls = []
    for patch in parts(upland, 'Polygon'):
        for line in parts(orient(patch, sign=1).exterior.intersection(PLATE), 'LineString'):
            if line.length < 2:
                continue
            # Densify without skipping headlands or sharp corners.
            coords = list(shapely.segmentize(line, 8).coords)
            chain = []
            for i,(x,y) in enumerate(coords):
                a,b = coords[max(0,i-1)],coords[min(len(coords)-1,i+1)]
                dx,dy=b[0]-a[0],b[1]-a[1]
                length=math.hypot(dx,dy) or 1
                foot=min(12,coast.distance(Point(x,y))*.72)
                bx,by=x+dy/length*foot,y-dx/length*foot
                chain.append([round(v,1) for v in (x,y,inland(x,y)-DATUM,bx,by,shelf(bx,by)-DATUM-.5)])
            walls.append(chain)

    cuts = []
    for kind, zone, height in zones:
        for line in parts(PLATE.boundary.intersection(zone), 'LineString'):
            cuts.append([[round(x,1),round(y,1),round(height(x,y)-DATUM,1)] for x,y in sample(line,10)])
    shore = [[[round(x,1),round(y,1)] for x,y in shapely.segmentize(line, 9).coords]
             for line in parts(coast.intersection(PLATE), 'LineString')]
    paths = []
    for tags,line in ways:
        if tags.get('highway') in ('steps','footway','path'):
            for path in parts(line.intersection(upper), 'LineString'):
                if path.length > 3:
                    paths.append([[round(x,1),round(y,1),round(inland(x,y)-DATUM+.8,1)]
                                  for x,y in sample(path,4)])

    crest = []
    for x,y in sample(rim, 5):
        crest.append([round(x,1),round(y,1),round(inland(x,y)-DATUM,1)])
    overview = dict(bounds=list(PLATE.bounds), points=pts, faces=faces, cliffs=walls,
                    shore=shore, cuts=cuts, paths=paths, crest=crest)
    (WORK/'overview.json').write_text(json.dumps(overview, separators=(',', ':'))+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('skadi', type=Path)
    args = parser.parse_args()
    with gzip.open(args.skadi, 'rb') as source:
        build(source.read())

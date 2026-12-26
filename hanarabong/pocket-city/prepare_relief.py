"""Prepare the three north-up 200 m terrain plates from the Pocket City OSM extracts.

Run with Shapely 2.1+ and the N33E126 Mapzen/USGS Skadi HGT tile (gzip).
The saved relief meshes are build inputs; the viewer requires no map or elevation service.
"""
import argparse
import gzip
import json
import math
import struct
from pathlib import Path

import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import split

PLACES = Path(__file__).resolve().parent / 'places'
PLOT = box(-100, -100, 100, 100)


def polygons(geometry):
    if geometry.geom_type == 'Polygon' and not geometry.is_empty:
        yield geometry
    elif hasattr(geometry, 'geoms'):
        for part in geometry.geoms:
            yield from polygons(part)


def lines(geometry):
    if geometry.geom_type == 'LineString' and geometry.length > .15:
        yield geometry
    elif hasattr(geometry, 'geoms'):
        for part in geometry.geoms:
            yield from lines(part)


def xy(point):
    return [round(v, 2) for v in point[:2]]


def samples(line, step):
    pts = list(line.coords)
    result = [xy(pts[0])]
    for a, b in zip(pts, pts[1:]):
        n = max(1, math.ceil(math.dist(a, b) / step))
        result.extend(xy([a[0] + (b[0]-a[0])*i/n, a[1] + (b[1]-a[1])*i/n]) for i in range(1, n+1))
    return result


def prepare(key, tile):
    work = PLACES / key
    scene = json.loads((work / 'scene.json').read_text())
    raw = json.loads((work / 'osm.json').read_text())
    lat, lon = scene['meta']['lat'], scene['meta']['lon']
    kx, ky = 111320*math.cos(math.radians(lat)), 110574
    ways = {e['id']: (LineString([((p['lon']-lon)*kx, (p['lat']-lat)*ky) for p in e['geometry']]), e['tags'])
            for e in raw['elements'] if e['type'] == 'way' and len(e.get('geometry', [])) >= 2}

    def dem(x,y):
        u = (lon+x/kx-126)*3600
        v = (34-lat-y/ky)*3600
        i,j = int(u),int(v)
        def h(a,b):
            return struct.unpack_from('>h', tile, 2*((j+b)*3601+i+a))[0]
        fu,fv = u-i,v-j
        return ((1-fu)*h(0,0)+fu*h(1,0))*(1-fv) + ((1-fu)*h(0,1)+fu*h(1,1))*fv

    zones, walls, trails = [], [], []
    sea = Polygon()
    if key == 'seongsan':
        zones.append(('grass', PLOT))
        def height(x,y,kind):
            return max(1.0,dem(x,y)-83)
    else:
        coast = ways[22784451 if key=='jeongbang' else 105258640][0]
        # Clip only after insetting the rock shelves, so they continue across the cut edge.
        wide = box(-220,-220,220,210)
        pieces = list(polygons(split(wide, coast)))
        land = next(g for g in pieces if g.covers(Point(0,55)))
        sea = PLOT.difference(land)
        if key == 'jeongbang':
            cliff = ways[369223092][0]
            plateau = next(g for g in polygons(split(PLOT,cliff)) if g.covers(Point(0,70)))
            spring = ways[103409179][0]
            river = spring.buffer(4.2, cap_style='flat').intersection(plateau)
            zones.extend([('grass',plateau.difference(river)),('stream',river),('shingle',land.intersection(PLOT).difference(plateau))])
            sea = sea.difference(plateau)
            for line in lines(cliff.intersection(PLOT)):
                walls.append(('basalt',samples(line,2.8),'shingle','grass'))
            def height(x,y,kind):
                if kind=='shingle': return .9+.32*math.sin(x*.12+y*.03)
                if kind=='sea': return 0
                return 23.9+.027*(y-7)+.6*math.sin((x+8)*.039)
        else:
            # The rock path follows an exposed low shelf around the higher tuff headland.
            low=land.buffer(-5,join_style='round',quad_segs=2)
            high=land.buffer(-17,join_style='round',quad_segs=3)
            zones.extend([('wetrock',land.difference(low)),('shelf',low.difference(high)),('tufftop',high)])
            for label,shape,bottom,top in [('tuff',high,'shelf','tufftop'),('ledge',low,'wetrock','shelf'),('ledge',land,'sea','wetrock')]:
                for line in lines(shape.boundary.intersection(PLOT)):
                    walls.append((label,samples(line,4),bottom,top))
            def height(x,y,kind):
                wav=.46*math.sin(x*.095+y*.037)+.25*math.cos(y*.13)
                if kind=='sea': return 0
                if kind=='wetrock': return 1.0+wav*.48
                if kind=='shelf': return 3.0+wav
                return 21+4*math.sin(y*.041+x*.038)+2*math.cos(x*.09)+.035*y + min(9,coast.distance(Point(x,y))*.12)
    zones=[(kind,g.intersection(PLOT)) for kind,g in zones]
    def zone_at(x,y):
        p=Point(x,y)
        return next((kind for kind,g in zones if g.covers(p)),'sea')

    vertices, vertex_ids, faces = [], {}, []
    def vertex(x,y,z):
        v=(round(x,2),round(y,2),round(z,2))
        if v not in vertex_ids:
            vertex_ids[v]=len(vertices);vertices.append(v)
        return vertex_ids[v]

    for kind,g in zones:
        for x in range(-100,100,10):
            for y in range(-100,100,10):
                for patch in polygons(g.intersection(box(x,y,x+10,y+10))):
                    for triangle in polygons(shapely.constrained_delaunay_triangles(patch)):
                        pts=list(triangle.exterior.coords)[:3]
                        faces.append([kind,*[vertex(a,b,height(a,b,kind)) for a,b in pts]])
    # Close the four cut sides independently of the natural cliff faces.
    for kind,g in zones:
        for line in lines(PLOT.boundary.intersection(g)):
            walls.append(('cut',samples(line,8),'bottom',kind))
    relief_walls=[]
    for kind,coords,lower,upper in walls:
        chain=[[a,b,round(-3.9 if lower=='bottom' else height(a,b,lower),2),round(height(a,b,upper),2)] for a,b in coords]
        relief_walls.append([kind,chain])
    for line,tags in ways.values():
        typ=tags.get('highway')
        if typ not in ('steps','path','footway','service','tertiary','residential','unclassified'):continue
        for clipped in lines(line.intersection(PLOT)):
            coords=samples(clipped,2.1)
            path=[]
            for x,y in coords:
                kind=zone_at(x,y)
                if kind in ('sea','stream'):
                    if len(path)>1:trails.append([typ,path])
                    path=[]
                else:path.append([x,y,round(height(x,y,kind),2)])
            if len(path)>1:trails.append([typ,path])
    buildings=[]
    for b in scene['buildings']:
        x,y=b['obb']['c']
        buildings.append({'ring':b['ring'],'z':round(height(x,y,zone_at(x,y)),2),'axis':b['obb']['ax'],'center':[x,y]})
    # Height queries for small props use the same surface as the displayed geometry.
    out={'points':vertices,'faces':faces,'walls':relief_walls,'trails':trails,'buildings':buildings,
         'sea':[[xy(p) for p in g.exterior.coords[:-1]] for g in polygons(sea)]}
    if key == 'seongsan':
        # Profile of the far crater rim as seen from the summit lookout. In the low
        # eastward view the illustration continues behind the 200 m foreground.
        eye = dem(-6, 7.5) + 2
        profile = []
        for bearing in range(360):
            angle = math.radians(bearing)
            points = [(distance, dem(-6+distance*math.cos(angle), 7.5+distance*math.sin(angle)))
                      for distance in range(155, 751, 10)]
            profile.append(round(max(math.degrees(math.atan2(z-eye, d)) for d,z in points), 2))
        out['horizon'] = profile
    (work/'terrain.json').write_text(json.dumps(out,separators=(',',':')))
    print(key,len(vertices),'vertices',len(faces),'faces',len(trails),'paths')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tile',type=Path)
    args=parser.parse_args()
    tile=gzip.decompress(args.tile.read_bytes())
    for key in ('jeongbang','seongsan','yongmeori'):
        prepare(key,tile)

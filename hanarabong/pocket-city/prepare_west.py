"""Build the three west-coast relief plates. Inputs are the saved OSM extracts
and, for the distant outline of Biyangdo, the Mapzen/USGS N33E126 HGT tile.
All positions are in metres east and north of each Pocket City plot centre.
"""
import argparse
import gzip
import json
import math
import struct
from pathlib import Path

import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import linemerge, split, unary_union

from prepare_relief import PLACES, PLOT, polygons, lines, samples


def side_of_line(line, point):
    return next(p for p in polygons(split(PLOT, line)) if p.covers(Point(*point)))


def prepare(key, tile):
    work = PLACES / key
    scene = json.loads((work/'scene.json').read_text())
    raw = json.loads((work/'osm.json').read_text())
    lat, lon = scene['meta']['lat'], scene['meta']['lon']
    kx, ky = 111320*math.cos(math.radians(lat)), 110574
    def local(p):
        return ((p['lon']-lon)*kx,(p['lat']-lat)*ky)
    coasts = [LineString([local(p) for p in e['geometry']]) for e in raw['elements']
              if e['type']=='way' and e['tags'].get('natural')=='coastline']
    extras, zones, walls = {}, [], []
    paths = []
    if key == 'handam':
        coast = linemerge(coasts)
        land = side_of_line(coast, (80,68))
        # High-water promenade and terrace lip, traced separately from the OSM tidal shore.
        lip = LineString([(-58,115),(-60,93),(-67,76),(-73,65),(-76,46),(-75,34),
                          (-65,24),(-53,16),(-46,5),(-35,1),(-23,-1),(-16,-12),
                          (-16,-17),(0,-20),(14,-21),(23,-28),(39,-39),(50,-43),
                          (68,-45),(76,-50),(68,-58),(71,-67),(69,-79),(67,-115)])
        roads=unary_union([Polygon(r[0],r[1:]).buffer(0) for r in scene['roads']])
        high=side_of_line(lip,(85,55)).union(roads.intersection(land))
        ledge=land.intersection(lip.buffer(17)).difference(high)
        sea=PLOT.difference(high.union(ledge))
        high_edge=lip.intersection(PLOT)
        zones=[('ground',high.difference(roads)),('road',high.intersection(roads)),('basalt',ledge),('water',sea)]
        def height(x,y,kind):
            if kind=='water':return 0
            if kind=='basalt':return max(.25,1.45+math.sin(x*.20+y*.12)*.58)
            return 3.7+.025*(x+50)+.013*(y+30)
        walls=[('basalt',high.boundary.intersection(ledge.boundary),'basalt','ground'),
               ('basalt',high.boundary.intersection(sea.boundary),'water','ground'),
               ('basalt',ledge.boundary.intersection(sea.boundary),'water','basalt')]
        paths=[p['p'] for p in scene['routes'] if p['kind']=='ped' and len(p['p'])>=3]
        extras['lip']=samples(high_edge,2.1)
    elif key == 'hyeopjae':
        coast=coasts[0]
        land=side_of_line(coast,(45,-65))
        # Mapped rock fingers interrupt the continuous shell-sand beach.
        rocks=Polygon([(-115,3),(-92,13),(-75,19),(-62,24),(-45,32),(-41,55),
                       (-17,60),(-11,43),(-16,31),(-12,15),(-3,-3),(-9,-6),
                       (-22,10),(-33,15),(-48,8),(-65,3),(-75,-6),(-93,-13),(-115,-13)])
        dune_edge=LineString([(-110,-66),(-91,-68),(-76,-85),(-53,-96),(-29,-105),
                              (-10,-110),(22,-67),(52,-46),(82,-23),(115,-5)])
        back=side_of_line(dune_edge,(85,-90)).intersection(land)
        rocks=land.intersection(rocks)
        sea=PLOT.difference(land)
        zones=[('basalt',rocks),('sand',land.difference(rocks.union(back))),('dune',back),('water',sea)]
        def height(x,y,kind):
            dist=coast.distance(Point(x,y))
            if kind=='water':return 0
            if kind=='basalt':return .4+min(1.6,dist*.09)+.36*math.sin(x*.3-y*.13)
            return .16+min(4.2,dist*.047)
        walls.append(('basalt',rocks.boundary.intersection(sea.boundary),'water','basalt'))
        extras['shore']=[samples(l,2.4) for l in lines(coast.intersection(PLOT))]
        extras['island']=island_profile(tile,lat,lon,kx,ky)
    else:
        # The visitor entrance and hydrangea garden are mapped as POIs. Trace surface
        # paths from aerial photography. The cave aperture is an illustrative section.
        mouth=Polygon([(-58,-53),(-54,-57),(-47,-56),(-44,-51),(-44,-36),
                       (-47,-31),(-53,-30),(-58,-34),(-60,-42)])
        zones=[('garden',PLOT.difference(mouth)),('cave',mouth)]
        def height(x,y,kind):
            return -3.6 if kind=='cave' else 2.25+.009*x+.008*y+.36*math.sin(x*.04+y*.018)
        walls=[('basalt',mouth.boundary,'cave','garden')]
        paths=[[(-104,-28),(-82,-24),(-68,-29),(-64,-40),(-64,-49),(-59,-56),(-51,-58)], [(-103,-72),(-79,-61),(-66,-58),(-51,-58)],
               [(-51,-58),(-44,-65),(-25,-63),(-11,-49),(3,-39),(17,-32),(31,-15),(44,1),(51,18),(61,13),(73,20),(82,36),(85,50),(102,47)],
               [(-51,-58),(-43,-55),(-40,-47),(-28,-38),(-11,-42),(3,-39)],[(20,-29),(37,-31),(49,-20),(48,-7),(44,1)],
               [(51,18),(38,27),(34,41),(43,54),(60,60),(76,52),(82,36),(73,20),(61,13),(51,18)],
               [(-104,46),(-82,48),(-69,57),(-64,72),(-66,100)],[(43,54),(32,68),(21,80),(14,100)]]
    points, ids, faces = [], {}, []
    def vertex(x,y,z):
        p=(round(x,2),round(y,2),round(z,2))
        if p not in ids:
            ids[p]=len(points);points.append(p)
        return ids[p]
    for kind,shape in zones:
        for x in range(-100,100,10):
            for y in range(-100,100,10):
                for patch in polygons(shape.intersection(box(x,y,x+10,y+10))):
                    for tri in polygons(shapely.constrained_delaunay_triangles(patch)):
                        faces.append([kind,*[vertex(a,b,height(a,b,kind)) for a,b in list(tri.exterior.coords)[:3]]])
        for line in lines(shape.boundary.intersection(PLOT.boundary)):
            walls.append(('cut',line,'under',kind))
    chains=[]
    for kind,line,lo,hi in walls:
        for piece in lines(line):
            chains.append([kind,[[x,y,round(-5 if lo=='under' else height(x,y,lo),2),
                                   round(height(x,y,hi),2)] for x,y in samples(piece,3)]])
    trails=[]
    for path in paths:
        for line in lines(LineString(path).intersection(PLOT)):
            pts=samples(line,1.5)
            trails.append([[x,y,round(height(x,y,zones[0][0]),2)] for x,y in pts])
    data=dict(points=points,faces=faces,walls=chains,trails=trails,**extras)
    (work/'terrain.json').write_text(json.dumps(data,separators=(',',':'))+'\n')


def island_profile(tile,lat,lon,kx,ky):
    # Apparent height at each geographic bearing from the beach, in degrees.
    profile=[]
    for i in range(161):
        angle=math.radians(90+i*.5)
        slope=0
        for d in range(1300,3600,20):
            a=lat+math.sin(angle)*d/ky;b=lon+math.cos(angle)*d/kx
            if not (33.3997<a<33.4178 and 126.2150<b<126.2348):continue
            row=round((34-a)*3600);col=round((b-126)*3600)
            z=struct.unpack_from('>h',tile,2*(row*3601+col))[0]
            slope=max(slope,(z-3)/d)
        profile.append(round(math.degrees(math.atan(slope)),3))
    return profile


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('skadi',type=Path)
    args=parser.parse_args()
    with gzip.open(args.skadi,'rb') as src:
        tile=src.read()
    for place in ('handam','hyeopjae','hallim'):
        prepare(place,tile)
